import random
import hashlib

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad


FLAG = b"ctf{placeholder_flag_here}"

Q  = 2053
N  = 5
MM = 9


def gen_instance():
    s = [random.randrange(Q) for _ in range(N)]
    A = [[random.randrange(Q) for _ in range(N)] for _ in range(MM)]
    e = [0] * MM
    k = random.choice([1, 2, 3])
    for pos in random.sample(range(MM), k):
        e[pos] = random.randrange(1, 40)
    b = [(sum(A[i][j] * s[j] for j in range(N)) + e[i]) % Q
         for i in range(MM)]
    return s, A, b


def derive_key(s):
    raise NotImplementedError("implement the KDF yourself")


def main():
    s, A, b = gen_instance()

    iv = bytes(random.randrange(256) for _ in range(16))
    key = derive_key(s)
    ct = AES.new(key, AES.MODE_CBC, iv).encrypt(pad(FLAG, 16))

    print("=" * 60)
    print("=" * 60)
    print("q  =", Q)
    print("n  =", N)
    print("m  =", MM)
    print("A  =", A)
    print("b  =", b)
    print("iv =", iv.hex())
    print("ct =", ct.hex())
    print("-" * 60)
    print("KDF rule:")
    print("    Each component of the secret vector modulo 256, converted to one big-endian byte, concatenate all.")
    print("    Append the bytes of string ::lwe-aes-week3::, compute SHA-256 hash.")
    print("    Take the first 16 bytes of the hash result as the cipher key.")


if __name__ == "__main__":
    main()

#data
'''
q  = 2053
m  = 9
A  = [[1234, 254, 1175, 1061, 782], [1643, 1087, 684, 1015, 1696], [1801, 1602, 281, 597, 916], [810, 791, 882, 284, 1594], [1096, 729, 1264, 61, 4], [1060, 1345, 608, 5, 693], [1055, 1350, 730, 639, 391], [140, 79, 1053, 921, 1477], [560, 1997, 311, 1127, 940]]
b  = [141, 742, 214, 2041, 376, 612, 893, 1730, 483]
iv = 02056c394a20a557c87b2b506a4db760
ct = b4cc7dac2c563aa7ff8001bf2958473e00ebcf2cb190378a9c145e42fe252c774b36539ca64beceed0a0077c9b446c59d06c6b8382385af5eb4153a4c9d04200'''
