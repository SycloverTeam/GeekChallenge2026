from Crypto.Util.number import *
from secret import flag
import random

bits = 1024
alpha = 430
t = 496
k_share = 8
k_decoy = 2

c = getRandomNBitInteger(t) | 1

P = []
while len(P) < k_share:
    p = c + (getRandomNBitInteger(bits - alpha - t) << t)
    if p.bit_length() == bits - alpha and isPrime(p) and p not in P:
        P.append(p)

D = [getPrime(bits - alpha) for _ in range(k_decoy)]

Q = [getPrime(alpha) for _ in range(k_share + k_decoy)]

N_true = [P[i] * Q[i] for i in range(k_share)]
N_fake = [D[i] * Q[k_share + i] for i in range(k_decoy)]

random.shuffle(N_true)
N = N_true[:1] + random.sample(N_true[1:] + N_fake, k_share - 1 + k_decoy)

e = 65537
c0 = pow(bytes_to_long(flag), e, N[0])

print(f'{N = }')
print(f'{e = }')
print(f'{c0 = }')
print(f'{t = }')
