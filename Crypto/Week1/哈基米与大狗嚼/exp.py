from pathlib import Path

known = "今晚宵禁后，老地方的喷泉边，我有话想跟你说。别让白猫的人发现，我会甩开黑犬的人".encode()
c1, c2 = [bytes.fromhex(l.split(" = ")[1]) for l in Path("attachment/output.txt").read_text().splitlines()]
print(bytes(a ^ b ^ c for a, b, c in zip(c1, c2, known)).decode())
