from fractions import Fraction
from hashlib import sha256

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

leak = 
p = 
hint = 
iv = 
ct = 

B, A = Fraction(leak).limit_denominator(1 << 256).as_integer_ratio()

s = pow(hint * pow(A * B, -1, p) % p, (p + 1) // 4, p)
s = min(s, p - s)

a, b = A * s, B * s
key = sha256(f'{a}:{b}'.encode()).digest()
print(unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(ct), 16).decode())
