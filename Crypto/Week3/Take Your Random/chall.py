import os
from hashlib import sha256
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from Crypto.Util.number import *
from secret import flag

m = getPrime(160)
a = getRandomRange(2,m - 1)
b = getRandomRange(1,1 << 88)
shift,noise,low_bits,n = 128,1 << 10,72,14

x = getRandomRange(1,m)
low = x % (1 << low_bits)
states = [x]
for _ in range(n - 1):
    states.append((a * states[-1] + b) % m)

ys = [(s >> shift) + getRandomRange(-noise,noise + 1) for s in states]

key = sha256(long_to_bytes(states[-1])).digest()
iv = os.urandom(16)
ct = AES.new(key,AES.MODE_CBC,iv=iv).encrypt(pad(flag,16))

print(f'{m = }')
print(f'{a = }')
print(f'{b = }')
print(f'{shift = }')
print(f'{noise = }')
print(f'{low_bits = }')
print(f'{low = }')
print(f'{ys = }')
print(f'{iv = }')
print(f'{ct = }')
