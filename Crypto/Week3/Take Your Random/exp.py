from hashlib import sha256

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from Crypto.Util.number import long_to_bytes
from sage.all import Matrix, ZZ

m = 
a = 
b = 
shift, noise, low_bits =
low = 
ys = 
iv = 
ct =
n = len(ys)
A, C = [1], [0]
for _ in range(n - 1):
    A.append(A[-1] * a % m)
    C.append((C[-1] * a + b) % m)

K = 1 << (shift + 10 + low_bits - m.bit_length())      # 2^50
CC = 1 << (shift + 10)                                 # 2^138
D = [((y << shift) - A[i] * low - C[i]) % m for i, y in enumerate(ys)]

B = [[m if i == j else 0 for j in range(n + 2)] for i in range(n)]
B.append([A[i] * (1 << low_bits) % m for i in range(n)] + [K, 0])
B.append(D + [0, CC])

for row in Matrix(ZZ, B).LLL():
    if abs(row[-1]) == CC and row[n] % K == 0:
        s0 = low + (1 << low_bits) * (abs(int(row[n])) // K)
        break

st = [s0]
for _ in range(n - 1):
    st.append((a * st[-1] + b) % m)
print(unpad(AES.new(sha256(long_to_bytes(st[-1])).digest(), AES.MODE_CBC, iv=iv).decrypt(ct), 16).decode())
