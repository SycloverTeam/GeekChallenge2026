import random


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1

    def check(a):
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            return True
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                return True
        return False

    for a in [2, 3, 5, 7, 11, 13, 17, 19, 23, 29]:
        if a >= n:
            continue
        if not check(a):
            return False
    return True


def gen_prime(bit: int) -> int:
    while True:
        x = random.getrandbits(bit)
        x |= (1 << (bit - 1)) | 1
        if is_prime(x):
            return x


def gen_instance():
    q = 40961
    n_s = 16
    m = 26


    support_cnt = random.choice([3, 4])
    noise_cnt = random.choice([1, 2])
    shard_bit = 32

    support = random.sample(range(n_s), support_cnt)
    shards = [random.getrandbits(shard_bit) for _ in range(support)]
    shards.sort()

    p = 0
    for v in shards:
        p = (p << shard_bit) | v
    while True:
        q_prime = gen_prime(p.bit_length())
        if q_prime != p:
            break
    N = p * q_prime
    e = 65537

    s = [0] * n_s
    for idx, val in zip(support, shards):
        s[idx] = val

    A = [[random.randrange(q) for _ in range(n_s)] for _ in range(m)]
    e_vec = [0] * m
    for pos in random.sample(range(m), noise_cnt):
        e_vec[pos] = random.randrange(1, 128)

    b = []
    for i in range(m):
        total = 0
        for j in range(n_s):
            total += A[i][j] * s[j]
        total += e_vec[i]
        b.append(total % q)

    flag_plain = b"ctf{sparse_lwe_rsa_placeholder}"
    c = pow(int.from_bytes(flag_plain, "big"), e, N)

    return q, n_s, m, A, b, N, e, c


def recover_secret(shards_sorted):
    raise NotImplementedError("implement reconstruction yourself")


def main():
    q, n_s, m, A, b, N, e, c = gen_instance()

    print("=" * 60)
    print("=" * 60)
    print("q  =", q)
    print("len(s) =", n_s)
    print("m  =", m)
    print("A  =", A)
    print("b  =", b)
    print("N  =", N)
    print("e  =", e)
    print("c  =", c)
    print("-" * 60)
    print("Description Rule:")
    print("    The secret vector is sparse. Its non-zero entries sorted by index")
    print("    are equal-length fragments of prime factor p.")
    print("    Combine these fragments from high bits to low bits to reconstruct p.")
    print("    A small number of equations contain extra offset noise.")
    print("=" * 60)



if __name__ == "__main__":
    main()

#data
'''
N_DIM = 16
M_ROWS = 7
Q = 4294967311
A = [[985427921, 1096935631, 3338653571, 848689720, 2080364693, 1223386894, 3966285846, 390879493, 1121590780, 2221520771, 3842076953, 1292618950, 3286800574, 1862947397, 3351967594, 1985439335], [774807661, 1081056481, 950192262, 2094604490, 3641291183, 3376640601, 2313091024, 2367275891, 986160658, 2464207519, 1135719666, 3113776016, 2702103791, 2131785616, 2460670763, 1120764353], [2247638876, 3241739380, 1542427707, 127880778, 3678531516, 4248791272, 2373004619, 2692013093, 2614822057, 3841869421, 2204043908, 3153716650, 3863831247, 52278450, 2727727424, 2135747070], [2337649749, 700965838, 1211626290, 2461436200, 3539994327, 3067521959, 203311068, 3426512240, 2077742770, 557950738, 1358037764, 447422275, 4239946981, 1754139849, 2807144006, 3271530778], [4180275093, 1900944992, 3632258727, 3430829807, 4062829110, 2801336240, 1852375956, 3606003511, 2663836891, 2317159890, 3759958340, 3101988323, 1264635132, 4128944174, 4144861102, 2253867607], [1596354425, 2455481535, 1625331303, 3088186384, 3248969297, 252205874, 3268728259, 3428370684, 1358077249, 2416821186, 3475690726, 2107614218, 1148545611, 735904180, 557785137, 2833434925], [2669522192, 210667858, 3374290759, 688716272, 3415890860, 3793027949, 4262418375, 26410739, 109175035, 2223579723, 873601891, 649875416, 41980801, 3664732832, 1181427416, 1407996976]]
b = [950728175, 3562233626, 2422955472, 302695515, 2358338953, 1497612130, 1197260588]
N = 59687101575836970719695948763881182507943385867465062198791690342241754792723
E = 65537
C = 42230734248516484992123304851920596405068327486421060864593678058884529378384'''
