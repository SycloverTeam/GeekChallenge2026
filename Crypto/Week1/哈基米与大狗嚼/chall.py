import os
from Crypto.Cipher import AES
from secret import romio, juliet

key = os.urandom(16)
nonce = b"dormitory"

c1 = AES.new(key, AES.MODE_CTR, nonce=nonce).encrypt(romio)
c2 = AES.new(key, AES.MODE_CTR, nonce=nonce).encrypt(juliet)
print("c1 =", c1.hex())
print("c2 =", c2.hex())
