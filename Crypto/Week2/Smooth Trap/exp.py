from math import gcd, isqrt
from Crypto.Util.number import long_to_bytes
def sieve(n):
    s = bytearray([1]) * (n + 1)
    s[0] = s[1] = 0
    for i in range(2, int(n ** 0.5) + 1):
        if s[i]:
            s[i * i::i] = bytearray(len(s[i * i::i]))
    return [i for i in range(n + 1) if s[i]]
n = 
e = 
c = 
L = 
for alpha in range(3, 10):
    for k in range(7000, 9001):
        h = (1 << k) + alpha * k ** 6
        u = L % h
        rt = isqrt(u)
        if rt * rt == u and u.bit_length() > 2000:
            break
    else:
        continue
    break

Q = L // h

B = 10 ** 5
a = 2
for q in sieve(B):
    nq = 1
    while q ** (nq + 1) <= B:
        nq += 1
    a = pow(a, q ** nq, n)
a = pow(a, Q, n)

p = gcd(a - 1, n)
q = n // p
print(long_to_bytes(pow(c, pow(e, -1, (p - 1) * (q - 1)), n)).decode())
