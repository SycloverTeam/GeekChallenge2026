"""The challenge's AES-256-ECB profile used for organizer tooling."""

from __future__ import annotations

SBOX = bytes([
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
])
INV_SBOX = bytes(SBOX.index(i) for i in range(256))
RCON = (0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D)

DEFAULT_ROUND_TWEAK = 0x3D
DEFAULT_SCHEDULE_TWEAK = 0xA6


def _mul(x: int, y: int) -> int:
    result = 0
    while y:
        if y & 1:
            result ^= x
        x = ((x << 1) ^ (0x1B if x & 0x80 else 0)) & 0xFF
        y >>= 1
    return result


def _expand_key(key: bytes, schedule_tweak: int) -> bytes:
    if len(key) != 32:
        raise ValueError("AES-256 requires a 32-byte key")
    out = bytearray(key)
    rcon_index = 1
    while len(out) < 240:
        temp = list(out[-4:])
        if len(out) % 32 == 0:
            temp = [SBOX[temp[1]], SBOX[temp[2]], SBOX[temp[3]], SBOX[temp[0]]]
            temp[0] ^= RCON[rcon_index] ^ schedule_tweak
            rcon_index += 1
        elif len(out) % 32 == 16:
            temp = [SBOX[value] for value in temp]
        for value in temp:
            out.append(out[-32] ^ value)
    return bytes(out)


def _add_key(state: list[list[int]], round_key: bytes, round_no: int, tweak: int) -> None:
    base = round_no * 16
    for column in range(4):
        for row in range(4):
            state[column][row] ^= round_key[base + column * 4 + row] ^ tweak


def _sub_bytes(state: list[list[int]], table: bytes = SBOX) -> None:
    for column in state:
        for row in range(4):
            column[row] = table[column[row]]


def _shift_rows(state: list[list[int]], inverse: bool = False) -> None:
    for row in range(1, 4):
        values = [state[column][row] for column in range(4)]
        shift = -row if inverse else row
        values = values[shift % 4:] + values[:shift % 4]
        for column in range(4):
            state[column][row] = values[column]


def _mix_columns(state: list[list[int]], inverse: bool = False) -> None:
    for column in state:
        a, b, c, d = column
        if not inverse:
            column[:] = [_mul(a, 2) ^ _mul(b, 3) ^ c ^ d,
                         a ^ _mul(b, 2) ^ _mul(c, 3) ^ d,
                         a ^ b ^ _mul(c, 2) ^ _mul(d, 3),
                         _mul(a, 3) ^ b ^ c ^ _mul(d, 2)]
        else:
            column[:] = [_mul(a, 14) ^ _mul(b, 11) ^ _mul(c, 13) ^ _mul(d, 9),
                         _mul(a, 9) ^ _mul(b, 14) ^ _mul(c, 11) ^ _mul(d, 13),
                         _mul(a, 13) ^ _mul(b, 9) ^ _mul(c, 14) ^ _mul(d, 11),
                         _mul(a, 11) ^ _mul(b, 13) ^ _mul(c, 9) ^ _mul(d, 14)]


def _crypt_block(block: bytes, key: bytes, decrypt: bool,
                 round_tweak: int = DEFAULT_ROUND_TWEAK,
                 schedule_tweak: int = DEFAULT_SCHEDULE_TWEAK) -> bytes:
    if len(block) != 16:
        raise ValueError("AES blocks must be 16 bytes")
    round_key = _expand_key(key, schedule_tweak)
    state = [list(block[column * 4:column * 4 + 4]) for column in range(4)]
    if not decrypt:
        _add_key(state, round_key, 0, round_tweak)
        for round_no in range(1, 14):
            _sub_bytes(state)
            _shift_rows(state)
            _mix_columns(state)
            _add_key(state, round_key, round_no, round_tweak)
        _sub_bytes(state)
        _shift_rows(state)
        _add_key(state, round_key, 14, round_tweak)
    else:
        _add_key(state, round_key, 14, round_tweak)
        _shift_rows(state, inverse=True)
        _sub_bytes(state, INV_SBOX)
        for round_no in range(13, 0, -1):
            _add_key(state, round_key, round_no, round_tweak)
            _mix_columns(state, inverse=True)
            _shift_rows(state, inverse=True)
            _sub_bytes(state, INV_SBOX)
        _add_key(state, round_key, 0, round_tweak)
    return bytes(value for column in state for value in column)


def encrypt_ecb_pkcs7(data: bytes, key: bytes, round_tweak: int = DEFAULT_ROUND_TWEAK,
                      schedule_tweak: int = DEFAULT_SCHEDULE_TWEAK) -> bytes:
    padding = 16 - (len(data) % 16)
    padded = data + bytes([padding]) * padding
    return b"".join(_crypt_block(padded[offset:offset + 16], key, False,
                                  round_tweak, schedule_tweak)
                    for offset in range(0, len(padded), 16))


def decrypt_ecb_pkcs7(data: bytes, key: bytes, round_tweak: int = DEFAULT_ROUND_TWEAK,
                      schedule_tweak: int = DEFAULT_SCHEDULE_TWEAK) -> bytes:
    if not data or len(data) % 16:
        raise ValueError("ciphertext must be a non-empty multiple of 16 bytes")
    padded = b"".join(_crypt_block(data[offset:offset + 16], key, True,
                                  round_tweak, schedule_tweak)
                    for offset in range(0, len(data), 16))
    padding = padded[-1]
    if padding < 1 or padding > 16 or padded[-padding:] != bytes([padding]) * padding:
        raise ValueError("invalid PKCS#7 padding")
    return padded[:-padding]
