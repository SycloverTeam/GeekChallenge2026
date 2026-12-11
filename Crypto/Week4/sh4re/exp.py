from itertools import combinations
from math import gcd
from Crypto.Util.number import long_to_bytes
from sage.all import *
N = 
e = 
c0 = 
t = 
def recover(idx):
    m = 1 << t
    r = [N[i] * pow(N[idx[0]], -1, m) % m for i in idx]
    n = len(idx)
    B = [[1] + r[1:]] + [[m * (i == j) for j in range(n)] for i in range(1, n)]
    for v in Matrix(ZZ, B).LLL():
        qs = [gcd(N[i], abs(v[j])) for j, i in enumerate(idx)]
        if all(1 < q < N[i] for q, i in zip(qs, idx)):
            return qs
for k in (10, 9, 8):
    for idx in combinations(range(len(N)), k):
        qs = recover(idx) if 0 in idx else None
        if qs:
            break
    if qs:
        break
q = qs[idx.index(0)]
p = N[0] // q
print(long_to_bytes(pow(c0, pow(e, -1, (p - 1) * (q - 1)), N[0])).decode())
