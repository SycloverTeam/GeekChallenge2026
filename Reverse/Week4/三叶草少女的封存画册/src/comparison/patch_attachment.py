"""Attach the query-entry check to a copy of the exact supplied PE."""
from pathlib import Path
import hashlib, json, struct
import pefile

ROOT = Path(__file__).resolve().parent
source = ROOT.parent/'PakUnpacker_player'/'PakUnpacker.exe'
data = bytearray(source.read_bytes())
assert hashlib.sha256(data).hexdigest() == '7f68e39ddc7d9edb82741c30630a0b5a0f6696956cb76d86a1d5877709fd0ac0'
pe = pefile.PE(data=bytes(data))
helper = pefile.PE(str(ROOT/'entry_check.dll'))
assert not hasattr(helper,'DIRECTORY_ENTRY_IMPORT')
assert not hasattr(helper,'DIRECTORY_ENTRY_BASERELOC')
align = lambda n, a: (n+a-1)//a*a
new_rva = align(pe.OPTIONAL_HEADER.SizeOfImage,pe.OPTIONAL_HEADER.SectionAlignment)
helper_origin = min(s.VirtualAddress for s in helper.sections)
payload = bytearray(helper.OPTIONAL_HEADER.SizeOfImage-helper_origin)
for section in helper.sections:
    start = section.VirtualAddress-helper_origin
    payload[start:start+section.SizeOfRawData] = section.get_data()
entry = next(x.address for x in helper.DIRECTORY_ENTRY_EXPORT.symbols if x.name==b'InspectQueryEntry')
entry_rva = new_rva + entry-helper_origin
trampoline_offset = align(len(payload),16)
payload.extend(bytes(trampoline_offset-len(payload)))
trampoline_rva = new_rva+trampoline_offset
code = bytearray()
def rel(op, target):
    code.extend(op)
    code.extend(struct.pack('<i',target-(trampoline_rva+len(code)+4)))
code += bytes.fromhex('4883ec30')              # sub rsp,30h
code += bytes.fromhex('4c894c2420')            # mov [rsp+20h],r9
rel(bytes.fromhex('488d0d'),0)                 # lea rcx, imagebase
rel(b'\xe8',entry_rva)                        # call InspectQueryEntry
check_return_offset = len(code)
code += bytes.fromhex('83f802')                # cmp eax,2
code += b'\x74\x00'                           # je unavailable
error_jump = len(code)-1
code += bytes.fromhex('4c8b4c2420')            # restore prior query flag
code += bytes.fromhex('85c00f95c04108c1')      # r9b |= (eax!=0)
code += bytes.fromhex('4883c430b901000000')    # restore stack; original mov ecx,1
rel(b'\xe9',0x2869)                           # resume part_target call
error_offset = len(code)
code[error_jump] = error_offset-(error_jump+1)
code += bytes.fromhex('b9e2000000')            # separate failure status
rel(bytes.fromhex('ff15'),0x31058)             # call [ExitProcess IAT]
code += b'\xcc'
payload += code

# Preserve original unwind entries and add the relocated helper entry.
exception = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
unwind = bytearray(pe.get_data(exception.VirtualAddress,exception.Size))
for item in helper.DIRECTORY_ENTRY_EXCEPTION:
    fn = item.struct
    unwind += struct.pack('<III',new_rva+fn.BeginAddress-helper_origin,
        new_rva+fn.EndAddress-helper_origin,new_rva+fn.UnwindData-helper_origin)
table_offset = align(len(payload),4)
payload.extend(bytes(table_offset-len(payload)))
payload.extend(unwind)
exception_rva = new_rva+table_offset

raw_offset = align(len(data),pe.OPTIONAL_HEADER.FileAlignment)
raw_size = align(len(payload),pe.OPTIONAL_HEADER.FileAlignment)
new_header = pe.sections[-1].get_file_offset()+40
assert new_header+40 <= pe.OPTIONAL_HEADER.SizeOfHeaders
section_header = struct.pack('<8sIIIIIIHHI',b'.qcheck\0',len(payload),new_rva,
    raw_size,raw_offset,0,0,0,0,0x60000020)
data[new_header:new_header+40] = section_header
def write_field(record,name,fmt,value):
    struct.pack_into(fmt,data,record.get_field_absolute_offset(name),value)
write_field(pe.FILE_HEADER,'NumberOfSections','<H',pe.FILE_HEADER.NumberOfSections+1)
write_field(pe.OPTIONAL_HEADER,'SizeOfImage','<I',align(new_rva+len(payload),pe.OPTIONAL_HEADER.SectionAlignment))
write_field(pe.OPTIONAL_HEADER,'SizeOfCode','<I',pe.OPTIONAL_HEADER.SizeOfCode+raw_size)
write_field(exception,'VirtualAddress','<I',exception_rva)
write_field(exception,'Size','<I',len(unwind))
patch_offset = pe.get_offset_from_rva(0x2864)
assert data[patch_offset:patch_offset+5] == bytes.fromhex('b901000000')
data[patch_offset:patch_offset+5] = b'\xe9'+struct.pack('<i',trampoline_rva-(0x2864+5))
data.extend(bytes(raw_offset-len(data)))
data.extend(payload)
data.extend(bytes(raw_size-len(payload)))
patched = pefile.PE(data=bytes(data))
write_field(pe.OPTIONAL_HEADER,'CheckSum','<I',patched.generate_checksum())
for name, content in [('original',source.read_bytes()),('modified',bytes(data))]:
    folder = ROOT/name
    folder.mkdir(exist_ok=True)
    (folder/'PakUnpacker.exe').write_bytes(content)
    (folder/'flag.png.pak').write_bytes((source.parent/'flag.png.pak').read_bytes())
manifest = dict(original_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    modified_sha256=hashlib.sha256(data).hexdigest(),
    changed_original_instruction_rva='0x2864',entry_check_rva=hex(entry_rva),
    trampoline_rva=hex(trampoline_rva),check_return_rva=hex(trampoline_rva+check_return_offset),
    original_key_ready_rva='0x79ea',original_stage2_rva='0x27f0',
    note='Same supplied PE; stage2 detour plus new code section and PE metadata.')
(ROOT/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(manifest,indent=2))
