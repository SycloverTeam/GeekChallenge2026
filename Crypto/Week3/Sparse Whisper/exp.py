
import itertools
import hashlib

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

from w3a_lwe_aes_data import Q, N, MM, TE, A, b, iv, ct

SALT = b"::lwe-aes-week3::"



def solve_linear_mod(Mx, y, mod):
    n = len(y)
    aug = [list(Mx[i]) + [y[i] % mod] for i in range(n)]
    for col in range(n):
        piv = None
        for r in range(col, n):
            if aug[r][col] % mod:
                piv = r
                break
        if piv is None:
            return None
        aug[col], aug[piv] = aug[piv], aug[col]
        inv = pow(aug[col][col], -1, mod)
        aug[col] = [v * inv % mod for v in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] % mod:
                f = aug[r][col]
                aug[r] = [(aug[r][c] - f * aug[col][c]) % mod
                          for c in range(n + 1)]
    return [aug[i][n] % mod for i in range(n)]


def residual_good(s):
    good = 0
    for i in range(MM):
        val = sum(A[i][j] * s[j] for j in range(N)) % Q
        if val == b[i] % Q:
            good += 1
    return good


def main():
    found = None
    for comb in itertools.combinations(range(MM), N):
        sub = [A[i] for i in comb]
        yy = [b[i] for i in comb]
        s = solve_linear_mod(sub, yy, Q)
        if s is None:
            continue
        good = residual_good(s)
        if good >= MM - TE:
            found = s
            break

    if found is None:
        print(" no sparse solution found")
        return

    s = found
    print("recovered s =", s)

    raw = b"".join((int(x) % 256).to_bytes(1, "big") for x in s)
    key = hashlib.sha256(raw + SALT).digest()[:16]

    pt = AES.new(key, AES.MODE_CBC, iv).decrypt(ct)
    pt = unpad(pt, 16)
    print("FLAG =", pt.decode())


if __name__ == "__main__":
    main()
