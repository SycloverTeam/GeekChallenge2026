from sage.all import ZZ, is_prime
from hashlib import sha256

flag = b"?"
m = bytes(flag)

p = 115792089237316195423570985008687907853269984665640564039457584007913129639319


x = ZZ(int.from_bytes(
    sha256(b"quadratic-shadow-secret").digest(),
    "big"
) % (p - 1) + 1)


c = (x * x) % p


key = sha256(str(x).encode()).digest()
ct = bytes(
    m[i] ^ key[i % len(key)]
    for i in range(len(m))
)

print("p =", p)
print("c =", c)
print("ct =", ct.hex())



assert is_prime(p)
assert p % 4 == 3
assert pow(int(x), 2, int(p)) == int(c)


#data
"""p = 115792089237316195423570985008687907853269984665640564039457584007913129639319
c = 115099552378053773561600805027724127595796638481650476626999444767493861143197
ct = a37cc37e731f166ebcfaf0e005858cb90c443de1cdc5c22ea390adc358dedc96c07ac56471130a"""
