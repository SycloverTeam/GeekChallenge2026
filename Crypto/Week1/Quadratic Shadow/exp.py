from sage.all import power_mod
from hashlib import sha256

p = 115792089237316195423570985008687907853269984665640564039457584007913129639319
c = 115099552378053773561600805027724127595796638481650476626999444767493861143197

ct = bytes.fromhex("a37cc37e731f166ebcfaf0e005858cb90c443de1cdc5c22ea390adc358dedc96c07ac56471130a")

if power_mod(c, (p - 1) // 2, p) != 1:
    raise ValueError("c is not a quadratic residue")

print("Euler criterion: quadratic residue")

assert p % 4 == 3
r1 = power_mod(c, (p + 1) // 4, p)
r2 = (-r1) % p

assert power_mod(r1, 2, p) == c
assert power_mod(r2, 2, p) == c

print("root 1 =", r1)
print("root 2 =", r2)

def decrypt(x):
    key = sha256(str(x).encode()).digest()
    return bytes(
        ct[i] ^ key[i % len(key)]
        for i in range(len(ct))
    )


for x in [r1, r2]:
    plaintext = decrypt(x)

    print("x =", x)
    print("plaintext =", plaintext)

    if plaintext.startswith(b"SYC{") and plaintext.endswith(b"}"):
        try:
            plaintext.decode("ascii")
            print("FLAG =", plaintext.decode())
        except UnicodeDecodeError:
            pass
