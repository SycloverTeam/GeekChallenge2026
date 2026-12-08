"""Solve challenge.exe and inspect its C++ EH4 catch metadata.

pip install pefile capstone pycryptodome
python solve.py --verify
"""
import argparse
import struct
import subprocess
from pathlib import Path

import capstone
import pefile
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

EXE = Path(__file__).resolve().parent.parent / "challenge.exe"
PE = pefile.PE(str(EXE))
DIS = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
DIS.detail = True


def stack_string(start, size, offset):
    result = bytearray(16)
    seen = set()
    for ins in DIS.disasm(PE.get_data(start, size), start):
        if ins.mnemonic != "mov" or len(ins.operands) != 2:
            continue
        dst, src = ins.operands
        if (dst.type == capstone.CS_OP_MEM and dst.size == 1
                and dst.mem.base == capstone.x86.X86_REG_RBP
                and src.type == capstone.CS_OP_IMM
                and offset <= dst.mem.disp < offset + 16):
            index = dst.mem.disp - offset
            result[index] = src.imm & 255
            seen.add(index)
    assert len(seen) == 16
    return bytes(result)


def xor_mask(start):
    mask = b""
    for ins in DIS.disasm(PE.get_data(start, 28), start):
        if ins.mnemonic == "movabs":
            mask += struct.pack("<Q", ins.operands[1].imm & ((1 << 64) - 1))
    assert len(mask) == 16
    return mask


class Reader:
    """Read Microsoft's compressed EH4 integers from image RVAs."""
    def __init__(self, rva):
        self.rva = rva

    def take(self, size):
        data = PE.get_data(self.rva, size)
        self.rva += size
        return data

    def dword(self):
        return int.from_bytes(self.take(4), "little")

    def uint(self):
        first = PE.get_data(self.rva, 1)[0]
        size = 1
        while size <= 4 and first & ((1 << size) - 1) == (1 << size) - 1:
            size += 1
        data = self.take(size)
        return (int.from_bytes(data, "little") >> size if size <= 4
                else int.from_bytes(data[1:], "little"))


def inspect_catches():
    info = Reader(0x20EB00)
    assert info.take(1) == b"\x38"
    unwind, tries, ip_map = info.dword(), info.dword(), info.dword()
    print(f"EH4: unwind={unwind:#x}, try_map={tries:#x}, ip_map={ip_map:#x}")
    table = Reader(tries)
    assert table.uint() == 1
    states = [table.uint() for _ in range(3)]
    handlers = Reader(table.dword())
    assert handlers.uint() == 3
    print(f"Try states: {states}")
    for _ in range(3):
        address = handlers.rva
        assert handlers.take(1) == b"\x07"
        adjectives = handlers.uint()
        type_rva = handlers.dword()
        frame_offset = handlers.uint()
        catch_rva = handlers.dword()
        name = PE.get_string_at_rva(type_rva + 16).decode("ascii")
        print(f"Catch entry {address:#x}: {name} -> {catch_rva:#x}; "
              f"frame={frame_offset:#x}, adjectives={adjectives}")


def solve():
    key_initial = stack_string(0x261D, 0x70, 0x150)
    iv_initial = stack_string(0x2838, 0x70, 0x160)
    key = bytes(a ^ b for a, b in zip(key_initial, xor_mask(0x20DD30)))
    iv = bytes(a ^ b for a, b in zip(iv_initial, xor_mask(0x20DD53)))
    ciphertext = PE.get_data(0x20E390, 32)
    plaintext = AES.new(key, AES.MODE_CBC, iv).decrypt(ciphertext)
    flag = unpad(plaintext, 16)
    assert AES.new(key, AES.MODE_CBC, iv).encrypt(pad(flag, 16)) == ciphertext
    print(f"Key: {key.decode('ascii')}")
    print(f"IV:  {iv.decode('ascii')}")
    print(f"Ciphertext: {ciphertext.hex()}")
    print(f"Flag: {flag.decode('ascii')}")
    return flag


def verify_native(flag):
    transcript = []
    for name, value, code, message in [
        ("correct", flag, 0, b"Correct!"),
        ("one_byte_wrong", b"X" + flag[1:], 1, b"Wrong.")
    ]:
        result = subprocess.run([str(EXE)], input=value + b"\n",
                                capture_output=True, timeout=20, cwd=EXE.parent)
        assert result.returncode == code and message in result.stdout
        assert not result.stderr
        transcript.append(f"{name}: exit={result.returncode}\n"
                          + result.stdout.decode("utf-8"))
        print(f"Native {name}: {message.decode('ascii')} (exit={code})")
    Path(__file__).with_name("verification.txt").write_text(
        "\n".join(transcript), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true", help="Run original executable")
    args = parser.parse_args()
    inspect_catches()
    flag = solve()
    if args.verify:
        verify_native(flag)
