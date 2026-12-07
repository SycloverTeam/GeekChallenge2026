from sage.all import inverse_mod, Mod, ZZ, gcd, discrete_log

p = 1000000007
g = 5
c = 211171726
m1 = 100000300000000000000000000000000000000000000000000000000000000000000000000012345037035
m2 = 100000300000000000000000000000000000000000000000000000000000000000000000000067891203673
delta = 27705573256515921690950186937425403680629707699767411504237043669144368553912561863644
r2 = 27705573256515921690950186937425403680629707699767411504237018353433624995459708909535



k = discrete_log(Mod(c, p), Mod(g, p))
print("k =", k)


r1 = (ZZ(k) + ZZ(delta)) % ZZ(m1)

d = gcd(m1, m2)
print("gcd(m1, m2) =", d)

if (r1 - r2) % d != 0:
    raise ValueError("CRT system has no solution")


m1d = ZZ(m1) // d
m2d = ZZ(m2) // d
rhs = (ZZ(r2) - ZZ(r1)) // d

t = (rhs * inverse_mod(m1d, m2d)) % m2d

lcm = ZZ(m1) // d * ZZ(m2)
x = (ZZ(r1) + ZZ(m1) * t) % lcm

assert x % m1 == r1
assert x % m2 == r2
assert pow(g, k, p) == c

flag = int(x).to_bytes((int(x).bit_length() + 7) // 8, "big")
print("x =", x)
print("flag =", flag.decode())
