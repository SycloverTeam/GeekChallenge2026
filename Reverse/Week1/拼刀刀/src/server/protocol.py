"""Week 1 invitation codes: registration serial XOR a fixed constant."""
KEY = 0x13572468


def encode_invite(serial: int) -> str:
    if type(serial) is not int or not 1 <= serial <= 0x7FFFFFFF:
        raise ValueError("invalid serial")
    return f"KD-{serial ^ KEY:08X}"


def decode_invite(code: str) -> int:
    if not isinstance(code, str) or len(code) != 11 or not code.startswith("KD-"):
        raise ValueError("invalid code")
    if any(c not in "0123456789abcdefABCDEF" for c in code[3:]):
        raise ValueError("invalid code")
    serial = int(code[3:], 16) ^ KEY
    if not 1 <= serial <= 0x7FFFFFFF:
        raise ValueError("invalid serial")
    return serial


def redeem(request: object, flag: str) -> dict:
    if not isinstance(request, dict):
        return {"ok": False, "error": "BAD_REQUEST"}
    if request.get("op") == "ping":
        return {"ok": True}
    if request.get("op") != "redeem":
        return {"ok": False, "error": "BAD_REQUEST"}
    try:
        first = decode_invite(request.get("lucky_code"))
        second = decode_invite(request.get("special_code"))
    except ValueError:
        return {"ok": False, "error": "INVALID_CODE"}
    if first != 6 or second != 1000:
        return {"ok": False, "error": "NOT_ELIGIBLE"}
    return {"ok": True, "flag": flag}
