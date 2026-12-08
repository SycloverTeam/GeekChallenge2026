#!/usr/bin/env python3
import argparse
from pathlib import Path


# This packer is intentionally fixed to the one final challenge build. The
# generated loader's vault starts at RVA 0x5020 and its ciphertext starts after
# the compact 24-byte header. The challenge is not intended for repacking.
VAULT_RVA = 0x5020
VAULT_HEADER_SIZE = 24
FAULT_STATE = 0xC17F3A29
FAULT_MUL = 0x3D
FAULT_ADD = 0xA7

ANCHOR = '    addLoader(ih.entry || !ilinker ? "PEDOJUMP" : "PERETURN");'
PATCH_MARKER = "FAULTLINE_RUNTIME_REPAIR_V5"


def le32(value: int) -> bytes:
    return int(value & 0xFFFFFFFF).to_bytes(4, "little")


class StubBuilder:
    def __init__(self) -> None:
        self.data = bytearray()
        self.labels = {}
        self.fixups = []

    def emit(self, *values: int) -> None:
        self.data.extend(value & 0xFF for value in values)

    def emit_bytes(self, values: bytes) -> None:
        self.data.extend(values)

    def label(self, name: str) -> None:
        self.labels[name] = len(self.data)

    def jcc8(self, opcode: int, target: str) -> None:
        self.emit(opcode, 0)
        self.fixups.append((len(self.data) - 1, target))

    def resolve(self) -> bytes:
        for at, target in self.fixups:
            rel = self.labels[target] - (at + 1)
            if not -128 <= rel <= 127:
                raise ValueError(f"short branch to {target} is out of range")
            self.data[at] = rel & 0xFF
        return bytes(self.data)


def build_runtime_stub() -> bytes:
    """Build the pre-OEP inverse for the whole transformed ciphertext."""
    b = StubBuilder()

    b.emit(0x9C)                       # pushfd
    b.emit(0x60)                       # pushad
    b.emit(0x64, 0xA1, 0x30, 0, 0, 0) # mov eax, fs:[0x30] (PEB)
    b.emit(0x8B, 0x78, 0x08)           # mov edi, [eax + 8] (image base)
    b.emit(0x8B, 0x8F); b.emit_bytes(le32(VAULT_RVA))
                                      # mov ecx, [edi + vault] (cipher size)
    b.emit(0x8D, 0xB7); b.emit_bytes(le32(VAULT_RVA + VAULT_HEADER_SIZE))
                                      # lea esi, [edi + ciphertext]
    b.emit(0xBD); b.emit_bytes(le32(FAULT_STATE))
                                      # mov ebp, fault state

    b.label("loop")
    b.emit(0x8B, 0xC5)                 # mov eax, ebp
    b.emit(0x69, 0xC0); b.emit_bytes(le32(FAULT_MUL))
                                      # imul eax, eax, FAULT_MUL
    b.emit(0x05); b.emit_bytes(le32(FAULT_ADD))
                                      # add eax, FAULT_ADD
    b.emit(0x89, 0xC5)                 # mov ebp, eax
    b.emit(0x0C, 0x01)                 # or al, 1; mask is never zero
    b.emit(0x30, 0x06)                 # xor byte ptr [esi], al
    b.emit(0x46)                       # inc esi
    b.emit(0x49)                       # dec ecx
    b.jcc8(0x75, "loop")              # jnz
    b.emit(0x61)                       # popad
    b.emit(0x9D)                       # popfd; fall through to OEP jump

    return b.resolve()


def c_array_literal(data: bytes) -> str:
    lines = []
    for offset in range(0, len(data), 12):
        chunk = data[offset:offset + 12]
        lines.append("        " + ", ".join(f"0x{x:02x}" for x in chunk) + ",")
    return "\n".join(lines)


def make_insertion() -> str:
    stub = build_runtime_stub()
    return f'''    // {PATCH_MARKER}: pre-OEP state differs from offline unpack output.
    byte pe_tail[] = {{
{c_array_literal(stub)}
    }};
    linker->addSection("PEMAIN22", pe_tail, sizeof(pe_tail), 0);
    addLoader("PEMAIN22");
'''


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Add the FaultLine runtime repair chunk to an UPX source tree."
    )
    parser.add_argument("upx_source", type=Path)
    args = parser.parse_args()

    target = args.upx_source / "src" / "p_w32pe_i386.cpp"
    source = target.read_text(encoding="utf-8")
    if PATCH_MARKER in source:
        print(f"already patched: {target}")
        return
    if "FAULTLINE_RUNTIME_REPAIR" in source:
        raise SystemExit(f"stale FaultLine patch in source tree: {target}")
    if source.count(ANCHOR) != 1:
        raise SystemExit(f"unsupported UPX source layout: {target}")

    source = source.replace(ANCHOR, make_insertion() + ANCHOR, 1)
    target.write_text(source, encoding="utf-8", newline="\n")
    print(f"patched: {target}")


if __name__ == "__main__":
    main()
