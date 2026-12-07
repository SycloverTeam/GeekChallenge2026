import itertools

from w3b_lwe_rsa_data import (N_DIM, SPARSE, M_ROWS, TE,
                              Q, A, b, N, E, C)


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


def residual_count(vals, support):
    good = 0
    for i in range(M_ROWS):
        acc = 0
        for k, j in enumerate(support):
            acc += A[i][j] * vals[k]
        if acc % Q == b[i] % Q:
            good += 1
    return good


def try_p(p):
    if p <= 1 or p >= N:
        return None
    if N % p == 0:
        return p
    return None


def main():
    found_p = None

    for support in itertools.combinations(range(N_DIM), SPARSE):
        sol = None
        for rows in itertools.combinations(range(M_ROWS), SPARSE):
            Mm = [[A[r][j] for j in support] for r in rows]
            yy = [b[r] for r in rows]
            vals = solve_linear_mod(Mm, yy, Q)
            if vals is None:
                continue
            if residual_count(vals, support) >= M_ROWS - TE:
                raw = b"".join(int(v % (2 ** 32)).to_bytes(4, "big")
                               for v in vals)
                cand = int.from_bytes(raw, "big")
                if try_p(cand):
                    sol = (support, vals, cand)
                    break
        if sol:
            found_p = sol
            break

    if not found_p:
        print(" failed to recover p")
        return

    support, vals, p = found_p
    print("support =", support, " vals =", vals)
    print(" p =", p)

    q0 = N // p
    phi = (p - 1) * (q0 - 1)
    d = pow(E, -1, phi)
    m = pow(C, d, N)
    flag = m.to_bytes((m.bit_length() + 7) // 8, "big")
    print("FLAG =", flag.decode(errors="replace"))


if __name__ == "__main__":
    main()
