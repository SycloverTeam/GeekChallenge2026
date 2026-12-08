# RE

[返回官方 Writeup 目录](README.md) · [返回仓库首页](../../README.md)


<a id="week-1"></a>

## WEEK1

<a id="challenge-2"></a>

### 拼刀刀

先开环境把 KanYiDao\.exe 跑起来体验一下，非常经典的“拼刀刀砍一刀”套路：启动先填靶机地址（客户端会发一次 \{"op":"ping"\} 测试连通性），接着让你本地注册账号、登录、输好友邀请码帮忙砍价。

自己随便注册几个小号互相助力试一下，很快就能发现猫腻：

- **第一阶段（砍价）**：从 9999 分开始，普通好友每助力一次砍掉剩余值的一半（向上取整），最后死活卡在 **1 分**；

- **第二阶段（确认提取）**：从 90\.00% 开始，普通助力同样死活卡在 **99\.99%**。

靠正常好友助力永远差最后一点点，直接把 KanYiDao\.exe（Windows x86，无壳无混淆）拖进 IDA 看逻辑。

在 IDA 的字符串窗口搜一下“输入好友邀请码”和“确认提取 / 领取奖励”，交叉引用过去直接就能定位到菜单分发函数 sub\_40B3CC：

![ida\-client\-ui\.png](assets/ida-client-ui.png)

顺着选项 \[2\]（输入好友邀请码）跟进助力逻辑，再点进里面的邀请码编解码函数 sub\_40AA90 和 sub\_40AB48，整道题的规则一眼就看穿了：

**1\. 邀请码怎么生成的（sub\_40AA90 / sub\_40AB48）**

本地注册账号时，序号 serial 从 1 开始递增，邀请码直接拿序号和一个固定常量 0x13572468 做异或再转成 8 位十六进制：

```C
sprintf(code, "KD-%08X", serial ^ 0x13572468);
```

解码的时候反过来，检查长度是不是 11、前缀是不是 KD\-、后面是不是 8 位十六进制，转成整数再异或 0x13572468 就能还原出 serial：

![ida\-invite\-format\.png](assets/ida-invite-format.png)

**2\. 两个阶段到底怎么过**

助力函数里先把输入的邀请码解码出 serial，只要不等于当前账号自己的序号（不能自助力），就会做下面这个判断：

- **第一阶段**：普通助力执行 \(\*v8 \+ 1\) \>\> 1（也就是折半向上取整），所以停在 1 永远清不了零；但如果 **serial == 6**，直接暴击清零，完成第一阶段并记录这个邀请码；

- **第二阶段**：同理，普通助力停在 99\.99%；但如果 **serial == 1000**，直接完成确认，进入可领奖状态。

![ida\-normal\-assist\-progress\.png](assets/ida-normal-assist-progress.png)

直接算一下这两个特殊序号对应的邀请码：

- 序号 6：6 ^ 0x13572468 = 0x1357246E \-\> **KD\-1357246E**

- 序号 1000：1000 ^ 0x13572468 = 0x13572780 \-\> **KD\-13572780**

而且很关键的一点是：**客户端在校验助力邀请码时，根本不会去查本地存档 save\.dat 里有没有注册过 6 号或 1000 号账号**，只认解码出来的 serial。

**3\. 最后怎么向服务端领奖（sub\_40B074）**

再顺着选项 \[3\]（确认提取 / 领取奖励）追进网络发包函数 sub\_40B074，可以看到客户端只是往靶机 TCP 端口发了一行以 \\n 结尾的 JSON：

```JSON
{"op":"redeem","lucky_code":"KD-1357246E","special_code":"KD-13572780"}
```

发过去的内容里没有用户名、没有 PIN、也没有本地存档和进度，服务端无状态只校验这两个邀请码对应的序号是不是 6 和 1000，对了就直接返回当前实例的动态 flag。

搞清楚这些之后，这题有两种非常省事的解法：

**方法一：直接在客户端里输算好的邀请码**

打开客户端连上靶机，随便注册登录一个主账号（序号 1）：

- 选 \[2\] 输入 **KD\-1357246E**，直接暴击过第一阶段；

- 选 \[3\] 进入确认提取阶段，再选 \[2\] 输入 **KD\-13572780**，直接过第二阶段；

- 最后再选一次 \[3\] 领取奖励，客户端就会自动发包把 flag 领回来。

（如果不想自己算异或，也可以关掉客户端改 %LOCALAPPDATA%\\KanYiDao\\save\.dat 文件头偏移 0x0C 的最后注册序号为 5 和 999，让程序自己注册出 6 号和 1000 号账号，不过直接输算好的码明显快得多。）

**方法二：直接用脚本发 JSON 领奖**

连客户端流程都不用点，直接连靶机端口发这一行 JSON 就能拿到 flag：

```Python
import json
import socket

HOST = "nc1.ctfplus.cn"  # 换成你当前的靶机地址
PORT = 8888              # 换成你当前的靶机端口

def make_code(serial: int) -> str:
    return f"KD-{serial ^ 0x13572468:08X}"

payload = {
    "op": "redeem",
    "lucky_code": make_code(6),       # KD-1357246E
    "special_code": make_code(1000),  # KD-13572780
}

with socket.create_connection((HOST, PORT), timeout=10) as s:
    s.sendall((json.dumps(payload, separators=(",", ":")) + "\n").encode())
    resp = s.makefile("rb").readline(4097).decode().strip()

print("server:", resp)
data = json.loads(resp)
if data.get("ok"):
    print("flag:", data["flag"])
```

运行脚本即可直接拿到当前靶机实例的动态 flag。

<a id="challenge-3"></a>

### O与0的夏日密语

这一题看大部分选手都选择硬吃混淆，优化源码来写的，这里就不在说了。但是其实如果是人来做的话我认为还是选择合适的优化，先编译再反编译来做更快一点。

这题的混淆主要就是把**标识符混淆**，把**常量都变二进制**，把一些**运算变成简单等价**

这些在编译的时候基本都会被优化，实测下来开o1优化效果最好

```C
int __fastcall main(int argc, const char **argv, const char **envp)
{
  __int64 i; // rax
  char *v5; // rcx
  int v6; // edi
  int j; // edx
  char v8; // si
  char *v9; // rax
  __int64 k; // rax
  int v11; // edi
  int v12; // esi
  int v13; // ecx
  char *v14; // rdx
  char v15; // r8
  char *v16; // rax
  char *v17; // rdi
  char v18; // r8
  char *v19; // rdx
  char v20; // bl
  char *v21; // rax
  __int64 v22; // rax
  const char *v23; // rdi
  char v24[8]; // [rsp+0h] [rbp-1B8h] BYREF
  _BYTE v25[8]; // [rsp+8h] [rbp-1B0h]
  char s[64]; // [rsp+10h] [rbp-1A8h] BYREF
  _BYTE v27[40]; // [rsp+50h] [rbp-168h] BYREF
  char v28; // [rsp+78h] [rbp-140h] BYREF
  _BYTE v29[264]; // [rsp+90h] [rbp-128h] BYREF
  unsigned __int64 v30; // [rsp+198h] [rbp-20h]

  v30 = __readfsqword(0x28u);
  strcpy(v24, "%63s");
  fwrite(ptr: "Input your flag: ", size: 1u, n: 0x11u, s: stdout);
  fflush(stream: stdout);
  if ( (unsigned int)__isoc99_scanf(a1: v24, a2: s) == 1 && (unsigned int)strlen(s) == 40 )
  {
    v25[0] = 19;
    v25[1] = 55;
    v25[2] = -34;
    v25[3] = -83;
    v25[4] = -66;
    v25[5] = -17;
    v25[6] = -64;
    v25[7] = -34;
    for ( i = 0; i != 256; ++i )
      v29[i] = i;
    v5 = v29;
    LOBYTE(v6) = 66;
    for ( j = 0; j != 256; ++j )
    {
      v8 = *v5;
      v6 = (unsigned __int8)(v25[j & 7] + v6 + *v5 - 98);
      v9 = &v29[v6];
      *v5 = *v9;
      *v9 = v8;
      ++v5;
    }
    for ( k = 0; k != 40; ++k )
      v27[k] = s[k];
    v11 = 8;
    LOBYTE(v12) = 29;
    LOBYTE(v13) = 0;
    do
    {
      v13 = (unsigned __int8)(v13 + 1);
      v14 = &v29[v13];
      v15 = *v14;
      v12 = (unsigned __int8)(v13 + v12 + *v14);
      v16 = &v29[v12];
      *v14 = *v16;
      *v16 = v15;
      --v11;
    }
    while ( v11 != 0 );
    v17 = v27;
    do
    {
      v18 = *v17;
      v13 = (unsigned __int8)(v13 + 1);
      v19 = &v29[v13];
      v20 = *v19;
      v12 = (unsigned __int8)(v13 + v12 + *v19);
      v21 = &v29[v12];
      *v19 = *v21;
      *v21 = v20;
      *v17++ = v29[(unsigned __int8)(v20 + *v19 + 55)] ^ v18;
    }
    while ( v17 != &v28 );
    v22 = 0;
    while ( v27[v22] == OOOOOO0O00O0000OO00O00O0OOO00O0000OO_0[v22] )
    {
      if ( ++v22 == 40 )
      {
        v23 = "correct";
        goto LABEL_21;
      }
    }
    v23 = "wrong";
LABEL_21:
    puts(s: v23);
  }
  else
  {
    puts(s: "wrong");
  }
  return 0;
}
```

这里一眼看出是rc4。而且最终还是用明文异或一串密钥流来得到密文，所以不用管有没有魔改直接动调，随便输入一个长度够的字符串，断下来之后把这个字符串修改为密文。然后在加密完之后断下来，就可以得到flag了

![flag\.png](assets/flag.png)

<a id="challenge-4"></a>

### 第六十四枚星符

先读题目就可以大概猜测和base64有关系，然后开环境nc交互一下

![1\.jpg](assets/1.jpg)

发现给的是加密后的flag。加密结合这个密文形式和题目基本确定是base64，然后看交互是输入一个字符串返回加密之后的结果。

可以先试着接一下发现不是标准的表，说明服务端的表是不标准的。

所以这题就是要通过构造输入来得到base64的实际表内容

具体原理不多解释。

这题有两种构造思路：

**1\. 可见字符构造（可以直接nc交互）**

Base64 每 3 字节编码成 4 个字符，其中第 4 个字符只取决于第 3 个字节的低 6 位。 所以可以固定前两个字节为 AA，第 3 个字节依次填入低 6 位为 0\~63 的可见字符（@\~ 对应 0\~62，? 对应 63），拼出 192 字节的全可见字符串

```Plain Text
AA@AAAAABAACAADAAEAAFAAGAAHAAIAAJAAKAALAAMAANAAOAAPAAQAARAASAATAAUAAVAAWAAXAAYAAZAA[AA\AA]AA^AA_AA`AAaAAbAAcAAdAAeAAfAAgAAhAAiAAjAAkAAlAAmAAnAAoAApAAqAArAAsAAtAAuAAvAAwAAxAAyAAzAA{AA|AA}AA~AA?
```

发送给服务端

![2\.jpg](assets/2.jpg)

把返回结果按 out\[3::4\]（每 4 个取第 4 个）切片，直接就能拼出完整的 64 位变表

```Python
import base64

std_table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
srv_out = "Qs5IQs5fQs5aQs5CQs5VQs55Qs5ZQs5TQs5zQs5qQs5gQs5YQs5RQs5hQs5BQs5WQs5QQs5xQs5dQs5XQs5sQs5mQs51Qs54Qs57Qs5bQs5nQs53Qs5wQs56Qs5vQs5EQs5KQs5yQs5PQs5OQs5lQs5LQs5+Qs5NQs5jQs5rQs50Qs5iQs52Qs5FQs5cQs5pQs5oQs5MQs5tQs5eQs58Qs5uQs5HQs5GQs59Qs5kQs5DQs5/Qs5SQs5AQs5JQsVU"
custom_table = srv_out[3::4]
print("变表:", custom_table)
```

运行脚本可以得到IfaCV5ZTzqgYRhBWQxdXsm147bn3w6vEKyPOlL\+Njr0i2FcpoMte8uHG9kD/SAJU

然后就解密即可

![3\.jpg](assets/3.jpg)

**2\. 原始字节逆推构造**

直接把标准 Base64 码表（`"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"`）做一次标准 Base64 解码，反推出 48 字节的原始数据（正好对应 `0~63` 共 64 个 6\-bit 索引，且不含 `\r`/`\n` 不会截断输入）。通过脚本把这 48 字节发给服务端，返回的 64 个字符**直接就是完整的变表**。

```Python
import base64
import socket

HOST = "nc1.ctfplus.cn"
PORT =   # 换成你当前的靶机端口

std_table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
payload = base64.b64decode(std_table)  # 反推出 48 字节，对应索引 0~63

with socket.create_connection((HOST, PORT)) as s:
    f = s.makefile("rwb", buffering=0)

    # 1. 读取 flag 密文和提示行
    flag_line = f.readline().decode().strip()
    f.readline()  # 跳过 "Send text to encode (empty line to quit):"
    flag_enc = flag_line.split("flag: ")[1]
    print("flag 密文:", flag_enc)

    # 2. 发送 48 字节原始数据，返回的 64 字符直接就是变表
    f.write(payload + b"\n")
    custom_table = f.readline().decode().strip()
    print("变表:", custom_table)

# 3. 变表映射回标准表并解码
trans = str.maketrans(custom_table, std_table)
flag = base64.b64decode(flag_enc.translate(trans)).decode()
print("flag:", flag)
```

<a id="challenge-8"></a>

### rose

先运行程序看一下，输入后会返回成功或者失败。把 `rose` 拖进 IDA，f12看到 `petal gate online` 或者 `the roses part and the exit opens`，按 `X` 跟交叉引用，就能找到输入和结果判断的位置。

成功提示在 `0x4015D5`，往上看，`0x4015CC` 调用的 `sub_40132F` 就是校验函数。不过这时候直接按 F5，会发现 main 被拆成了两个函数，校验里面也有 `JUMPOUT`，还有栈指针不对的提示。这些地方先别急着照伪代码分析，回汇编看一下。

比如 `0x40135A` 附近，前面先保存寄存器，然后 call 到紧挨着的位置，再用 pop 把返回地址弹掉。后面的 `xor eax, eax` 一定会把 ZF 置 1，所以 `jz 0x401373` 一定跳转，中间那段长跳转和 `ud2` 根本不会执行。另一处 `cmp eax, eax` 也是一样，两个相同的值比较，后面的 `jne` 不可能成立。

修复的时候先给 IDB 留一个副本，在汇编视图确认真实分支。对于这几个已经确认没有后续有效作用、保存和恢复也能配平的块，可以用 Edit → Patch Program → Change Byte 改成 NOP。下面的范围都是左闭右开，不要多盖掉最后一条正常指令。

|起点|终点|需要看清的地方|
|---|---|---|
|`0x40123C`|`0x40125D`|保存、恢复寄存器，xor 后 jz 恒成立|
|`0x40126C`|`0x40128B`|两个常量比较，真实路径到 `0x401289`|
|`0x40135A`|`0x401375`|call 压栈被 pop 消耗，随后 jz 恒成立|
|`0x401386`|`0x40139C`|常量比较后跳过垃圾字节|
|`0x4013A9`|`0x4013C7`|eax 为 1，jz 不成立，跳过伪 call|
|`0x401510`|`0x40152B`|call/pop 后比较自身，jne 不成立|
|`0x401573`|`0x40158C`|eax 为 0，bt 后 CF 为 0|
|`0x4015A6`|`0x4015BD`|sub 后 eax 为 0，jne 不成立|

例如 `[0x40135A, 0x401375)` 是 `0x1B` 个字节。改完后，对错误定义的地方按 `U`，从真正入口按 `C` 重新转代码，删除错误识别出的 `sub_4013BD`、`sub_401518` 等函数，再从 `0x40132F`、`0x4014F1` 按 `P` 重建函数。等自动分析结束后重新 F5，就能看清比较循环了。补丁留在分析数据库里就行，不需要应用回原文件。

这里也不能看到 call/pop 就全删，有些程序会拿返回地址计算数据位置；必须先看栈效果，以及被改动的寄存器后面还用不用。

修完能看到，main 用 `%127s` 读入输入，再调用 `sub_40132F(input, 0x30)`。校验函数不是把输入加密，而是从 `0x402040` 取固定密文，每次取两个 DWORD，调用 `sub_401292` 解密后逐字节比较。解密结果遇到零字节时，还会检查输入是不是也正好结束。

跟进 `sub_401292`，总共 24 轮，初始 sum 是 `0xC9041061`。`sub_401196` 和 `sub_4011C7` 是两个轮函数，一个用右移 6、左移 3，另一个用右移 4、左移 5。每轮先更新右半，再用更新后的右半更新左半，最后 sum 减 `0x61C88647`。所有运算都按 32 位截断。

密钥在 `0x402020`，16 字节；密文在 `0x402040`，48 字节。都按小端 DWORD 读出来，照着解密循环写脚本，最后去掉零结束符即可。

```Python
import struct
import sys
from pathlib import Path

BINARY = Path(sys.argv[1] if len(sys.argv) > 1 else 'rose')
import io
from elftools.elf.elffile import ELFFile

_data = BINARY.read_bytes()
_elf = ELFFile(io.BytesIO(_data))

def mem(sample, va, size):
    for segment in _elf.iter_segments():
        if (segment["p_type"] == "PT_LOAD"
                and segment["p_vaddr"] <= va
                and va + size <= segment["p_vaddr"] + segment["p_filesz"]):
            offset = segment["p_offset"] + va - segment["p_vaddr"]
            return _data[offset:offset + size]
    raise ValueError(f"Address is not backed by file data: {va:#x}")

MASK = 0xffffffff

def rose():
    key = struct.unpack("<4I", mem("rose", 0x402020, 16))
    cipher = mem("rose", 0x402040, 48)
    plain = b""
    for a, b in struct.iter_unpack("<II", cipher):
        s = 0xc9041061
        for r in range(23, -1, -1):
            b = (b - (((((a >> 4) ^ (a << 5)) + a) & MASK) ^ ((s + key[(r+1)&3]) & MASK))) & MASK
            a = (a - (((((b >> 6) ^ (b << 3)) + b) & MASK) ^ ((s + key[r&3]) & MASK))) & MASK
            s = (s - 0x61c88647) & MASK
        plain += struct.pack("<II", a, b)
    return plain.split(b"\0")[0]

print(rose().decode("ascii"))
```

flag：`syc{r3turn_t0_m1_f1n3_me_h4l5m41l1lL1!}`

<a id="challenge-13"></a>

### 神农鲜血

附件是 CPython 3\.11 的 `.pyc`。先用与文件 magic 匹配的反编译器查看模块常量和函数，再用 `dis.dis(check)` 核对关键操作数。模块常量给出 25\-byte target：

```Plain Text
30 52 54 82 28 E8 7F 9E BB 2C 2C 30 A5 1A CD 7C
02 C9 1B C8 6C 49 C3 59 C6
```

`check` 先将输入 UTF\-8 编码并检查长度为 25。随后状态从 `0x5A` 开始，按原字节顺序执行：

```Plain Text
v = x XOR ((49 + 23*i) & 0xff)
v = (v + state + ((i*i + 9) & 0xff)) & 0xff
v = ROL8(v, i%7 + 1)
v = v XOR ROL8(state, 3)
state = (state*29 + v + 17*i) & 0xff
```

检查函数收集所有 `v` 后，先交换索引 `(0,1)、(2,3)...(22,23)`，再整体反转，与 target 比较。逆向按相反顺序处理：先反转 target，再撤销相邻交换；对每个中间 byte，依次撤销 `XOR ROL8(state,3)`、循环左移、模 256 加法、首个 XOR。状态仍按前向顺序更新，因为每轮 state 使用的是该位置正向生成的 `v`。

求得 `SYC{1ife_fibe3_rebellio2}`。把候选重新送入正向变换后，25 字节全部等于 `.pyc` 的 target。

```Python
TARGET = bytes((48,82,84,130,40,232,127,158,187,44,44,48,165,
                26,205,124,2,201,27,200,108,73,195,89,198))
mask = 0xff

def rol8(x, n):
    n &= 7
    return ((x << n) | (x >> ((8 - n) & 7))) & mask

def ror8(x, n):
    return rol8(x, -n)

def check(raw):
    if len(raw) != len(TARGET):
        return False
    state = 0x5a
    result = []
    for i, x in enumerate(raw):
        v = x ^ ((49 + 23*i) & mask)
        v = (v + state + ((i*i + 9) & mask)) & mask
        v = rol8(v, i % 7 + 1) ^ rol8(state, 3)
        result.append(v)
        state = (state * 29 + v + 17*i) & mask
    for i in range(0, len(result)-1, 2):
        result[i], result[i+1] = result[i+1], result[i]
    return bytes(result[::-1]) == TARGET

middle = bytearray(TARGET[::-1])
for i in range(0, len(middle)-1, 2):
    middle[i], middle[i+1] = middle[i+1], middle[i]

state = 0x5a
plain = bytearray()
for i, v in enumerate(middle):
    v ^= rol8(state, 3)
    v = ror8(v, i % 7 + 1)
    v = (v - state - ((i*i + 9) & mask)) & mask
    plain.append(v ^ ((49 + 23*i) & mask))
    state = (state * 29 + middle[i] + 17*i) & mask

flag = bytes(plain).decode("utf-8")
assert check(flag.encode("utf-8"))
print(flag)
```



<a id="challenge-24"></a>

### 秘笈壹·飞九宫

#### 0x01

拿到附件 `九飞宫.exe`，查一下信息是个 32 位的 Windows PE 文件（默认加载基址 `0x400000`）。

直接运行可以看到说进了竹阵迷域，让输入“步法口诀”。随便敲一串回车，提示：

> 口诀稍有差池，行步错乱，你困于迷阵之中，终究气力耗尽，葬身竹林。
> 
> 

接下来拖进IDA，看 `main` 函数（`0x4019a0`）：读入 47 字节输入，标准RC4换了个自定义 key

- **Key**（`0x41738c`，9 字节）：`wh4t1sRC4`

- **密文**（`0x417398`，47 字节）

丢进CyberChef一把出flag：`fake{Didnt_1_te11_u_n0t_to_t4ke_the_Main_RoaD?}`

细看 `main` 里的判断分支，这段RC4就算比对相等，最后走的也是失败逻辑。

#### 0x02

顺着 `main` 看后面控制流，在 `0x401740` 附近能看到一个间接调用 `call eax`。静态看的话，控制流到这里就断了，不能直接点进目标函数。

期望做法是直接动调：

1. 在 `call eax` 的位置下断点

2. 输字节占位输入

3. 单步步入

or：`call eax` 前面就是把 `0x41f000` 和 `0x41f004` 处的两个 `DWORD` 异或得到 RVA `0x1700`，再加上模块基址，算出来就是 `0x401700`（默认基址下）。在 IDA 里 `G` 跳过去按 `P` 建个函数就能看

#### 0x03

核心逻辑分为两大块：

##### 数据初始化（`0x401120`）

校验正式开始前，会先调用 `0x401120` 解密三组常量，分别是迷宫地图、输入掩码和循环 key。

> 动调的时候可以直接让 `0x401120` 跑完，直接从内存里把解密好的三张表 dump 出来
> 
> 

静态看代码还原，前两组用了一个标准的 `xorshift32`：

```Python
def xorshift32(x):
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFFreturn x & 0xFFFFFFFF
```

三组数据的恢复方式如下：

1. **迷宫墙表 ****`maze`****（256 字节，密文在 ****`0x4173d8`****）**
初态种子 `x = 0x6a09e667`。每取一个字节前先更新一次 `x = xorshift32(x)`，然后算：

```Python
maze[i] = ror8(encoded[i] ^ (x & 0xFF), 3) & 0x0F
```

1. 只留低 4 位，刚好对应每个格子的四个方向。

2. **输入掩码 ****`mask`****（47 字节，密文在 ****`0x4174d8`****）**
重新用种子 `x = 0xbb67ae85` 跑 `xorshift32`，注意这里取的是次低字节 `(x >> 8) & 0xFF`：

```Python
mask[i] = encoded_mask[i] ^ ((x >> 8) & 0xFF)
```

1. **循环密钥 ****`key`****（16 字节，密文在 ****`0x4173c8`****）**
不走 `xorshift32`，直接按索引异或再循环右移：

```Python
key[i] = ror8(encoded_key[i] ^ ((19 * i + 165) & 0xFF), i % 7 + 1)
```

##### 迷宫规则与字节转方向

往后看校验主体，就是非常标准的**字节拆方向 \+ 16×16 迷宫**：

- **坐标表示**：总共 256 格，按 16×16 排布，当前位置用 `pos = row * 16 + col` 表示。

- **起终点**：起点 `0xee` 即 `(14, 14)`，终点 `0x04` 即 `(0, 4)`。

- **方向与墙位**：`maze[pos]` 的低 4 位表示 4 个方向有没有墙（对应 bit 为 1 就不能走），同时还带边界检查和 `visited` 标记（不能走回头路）：

- **输入怎么映射成步法**：
对第 `i` 个输入字节 `x = flag[i]`，程序先做了一步可逆的异或 \+ 循环左移：

```Python
t = x ^ key[i % 16] ^ ((61 * i) & 0xFF)
packed = rol8(t, i % 7 + 1) ^ mask[i]
```

- 然后把 `packed` 的 8 个 bit **从低位到高位**，每 2 bit 拆成一步方向（`0~3`）：

```Python
dir[j] = (packed >> (2 * j)) & 3   *# j = 0, 1, 2, 3*
```

一个字节 4 步，输入一共 47 字节，也就是说从起点走到终点正好要走 `47 × 4 = 188` 步。

---

#### 0x04

##### BFS找路逆推输入

把数据从 PE 里抠出来，对 16×16 地图从 `0xee` 到 `0x04` 跑一遍 BFS

拿到 188 步的方向序列 `path` 后，反着还原每个字节即可：

1. 每 4 步按低位到高位拼回 `packed`；

2. 异或 `mask[i]`，再循环右移 `i % 7 + 1` 位；

3. 最后异或回 `key[i % 16]` 和 `(61 * i) & 0xFF`。

求解脚本：

```Python
from collections import deque
import pefile

IMAGE_BASE = 0x400000
pe = pefile.PE("九飞宫.exe")


def read_va(va, size):
    return pe.get_data(va - IMAGE_BASE, size)


def xorshift32(x):
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFFreturn x & 0xFFFFFFFFdef ror8(val, shift):
    return ((val >> shift) | (val << (8 - shift))) & 0xFF*# 1. 恢复 maze / mask / key*
x = 0x6A09E667
maze = []
for b in read_va(0x4173D8, 256):
    x = xorshift32(x)
    maze.append(ror8(b ^ (x & 0xFF), 3) & 0x0F)

x = 0xBB67AE85
mask = []
for b in read_va(0x4174D8, 47):
    x = xorshift32(x)
    mask.append(b ^ ((x >> 8) & 0xFF))

key = [
    ror8(b ^ ((19 * i + 165) & 0xFF), i % 7 + 1)
    for i, b in enumerate(read_va(0x4173C8, 16))
]

*# 2. BFS 搜索从 0xee (14, 14) 到 0x04 (0, 4) 的路径*
start, target = 0xEE, 0x04
dirs = [(-16, 0), (1, 1), (16, 2), (-1, 3)]

q = deque([(start, [])])
visited = {start}
path = Nonewhile q:
    pos, steps = q.popleft()
    if pos == target:
        path = steps
        break

    row, col = divmod(pos, 16)
    for delta, d in dirs:
        if maze[pos] & (1 << d):
            continueif (d == 0 and row == 0) or (d == 1 and col == 15) or (d == 2 and row == 15) or (d == 3 and col == 0):
            continue
        nxt = pos + delta
        if nxt not in visited:
            visited.add(nxt)
            q.append((nxt, steps + [d]))

assert path is not None and len(path) == 47 * 4, f"unexpected path length: {len(path)}"*# 3. 每 4 步打包回 1 字节并逆向变换*
flag_bytes = bytearray()
for i in range(47):
    packed = 0for j in range(4):
        packed |= path[4 * i + j] << (2 * j)
    val = ror8(packed ^ mask[i], i % 7 + 1)
    val ^= key[i % 16] ^ ((61 * i) & 0xFF)
    flag_bytes.append(val)

print("Flag:", flag_bytes.decode())
```

其实是想让新生学一下angr的

这题真实校验里既没有花指令也没有复杂反调，本质上就是一段非常规整的迷宫状态机。可以直接angr：

- 动调确认真实校验入口 `0x401450` 后，把 `0x401120` 跑完、或者直接从 `0x401450`（传入符号化的 47 字节 buffer）起状态；

- 给输入的 47 个字节加上可见 ASCII 约束（或者顺手加上 `SYC{` 前缀约束加速）；

- 把校验返回成功的地址设成 `find`，撞墙/越界/重复踩格子的提前返回分支设成 `avoid`，让 `angr` 自动连着迷宫路径和字节异或/移位一起解掉即可。

---

#### 0x05

flag：`SYC{P0in7_Me_Sh0w_me_Where_my_F33t_sh0u1d_1eaN}`

> 口诀运转精妙，气机顺达，不多时便已踏出这迷雾缭绕的竹海，总算未负玉米大侠当年悉心指点。
> 
> 

<a id="week-2"></a>

## WEEK2

<a id="challenge-33"></a>

### NOGAMENOLIFE\!

程序提示 `one promise, two lives>`，随便输入会被拒绝。拖进 IDA 搜这句提示，交叉引用能找到 main `0x1330`。这里是 PIE，文中的地址都按静态相对地址看，调试时需要加模块基址。

main 前面先检查 TLS 中的一个标记，说明准备工作发生在入口之前。去看 preinit 和 init 数组，能追到 `0x1FF0` 和 `0x1260`。前者初始化种子，并读 TracerPid；后者再混合 12 轮。如果程序从外部调试器下启动，种子还会被额外扰动，所以只从 main 开始看很容易漏掉这一层。

输入必须正好 32 字节。按八个小端 DWORD 读入后，先与 seed 异或、循环左移，再加另一个 seed 字，形成 Q\[8\]。之后程序 fork，父子进程分别取 Q 的前四字和后四字作为自己的 state，原始输入和中间缓存会被清掉。

把 `FS:[0]-0xB0` 当作 TLS 结构起点，前 32 字节是 seed，偏移 `0x40` 是当前角色 state，`0x50` 是 key，`0x60` 是 whitening，`0x70` 是 round，`0x74` 是 role，`0x80` 是轮函数指针，`0x88` 起则是 32 字节 mailbox。

这题的父进程本身会 ptrace 子进程。子进程执行 `0x1FE0` 的 `ud2` 后，父进程收到 SIGILL，检查指令确实是 `0F 0B`，再从子进程 TLS 中读请求。处理完后写回响应，设置 RIP 加二，再继续子线程。因此这条 `ud2` 是通信协议，不能当花指令删掉。

IDA 会把这个 trap 标成不返回，导致 main 的伪代码在调用后断掉。按 G 跳到 `0x1A94` 继续看汇编，后面还有回包检查、`0x1AA1` 对 `0x2410` 的调用以及 64 轮循环。可以调整函数的 no\-return 属性帮助分析，但原程序的 trap 仍要保留。

接下来先把 key 更新单独拿出来。`0x1DF0` 更新 key，只依赖 seed、role、round 和旧 key，不依赖输入。这样就能提前算出父子两边的全部轮密钥，不用把它们和 32 字节输入一起求解。

真正的 state 更新有明确顺序：子进程用 C*r 生成请求，父进程在 **`0x21F0`** 更新 P\_r 得到 P*\(r\+1\)，再生成响应；子进程收到后在 `0x2410` 更新 C*r 得到 C*\(r\+1\)。两个角色用的轮函数分别为 `0x1C10`、`0x1C90`，whitening 和旋转参数也不一样。

核心是加法、异或、循环移位组成的 ARX。逆向时倒着做：循环左移换成循环右移，加法换减法，异或仍然异或。父进程的输入 state 做了一次左轮换后与轮函数结果相加；子进程则换了另一种排列并异或。子进程尾部还要加旧 key，这里不要和 whitening 混淆。

最终目标在 `0x30A8`，八个字按 `P0,C0,P1,C1,P2,C2,P3,C3` 交错存放。要从最后一轮往前倒推，顺序是：先用已知 P\_\(r\+1\) 生成父响应，逆子轮得到 C\_r，再生成子请求，逆父轮得到 P\_r。这样两边的依赖就解开了。

完成 64 轮逆推后，把 P0、C0 拼回 Q，逆掉输入最开始的异或、循环移位和加法，就能得到原来的 32 字节输入。

```Python
import struct
import sys
from pathlib import Path

BINARY = Path(sys.argv[1] if len(sys.argv) > 1 else 'nogamenolife')
import io
from elftools.elf.elffile import ELFFile

_data = BINARY.read_bytes()
_elf = ELFFile(io.BytesIO(_data))

def mem(sample, va, size):
    for segment in _elf.iter_segments():
        if (segment["p_type"] == "PT_LOAD"
                and segment["p_vaddr"] <= va
                and va + size <= segment["p_vaddr"] + segment["p_filesz"]):
            offset = segment["p_offset"] + va - segment["p_vaddr"]
            return _data[offset:offset + size]
    raise ValueError(f"Address is not backed by file data: {va:#x}")

M = 0xffffffff
D = 0x9e3779b9

def rol(x,n):
    n%=32;x&=M
    return ((x<<n)|(x>>((-n)%32)))&M

def words(b):return list(struct.unpack("<%dI"%(len(b)//4),b))

def add(a,b):return (a+b)&M

def sub(a,b):return (a-b)&M

def seeds():
    raw=words(mem("nogame",0x30e0,32));s=[0x091043cd]
    for i in range(1,8):s.append(raw[(i+3)&7]^rol(raw[i]+D*(i+1),3*i+3))
    for r in range(12):
        for i in range(8):s[i]=s[(i+5)&7]^rol(s[(i+1)&7]+D*(r+1)+s[i],r+i+5)
    return s

def keys(s,role):
    constants=words(mem("nogame",0x3100,16))
    k=[s[1+3*role+i]^constants[i]^(0xa341316c if role==0 else 0xc8013ea4) for i in range(4)]
    history=[]
    for r in range(65):
        history.append(k)
        k=[(0xa341316c*(role+1)&M)^k[(i+1)&3]^rol(s[(2*role+r+i)&7]+D*(r+1)+k[i],(role+r+4*i)%23+5) for i in range(4)]
    return history

def msg_child(s,c,k,r):
    return [s[(r+i)&7]^rol(k[i]+c[(i+1)&3],(r+7*i)%27+3) for i in range(4)]

def msg_parent(s,p,k,r):
    return [add(s[(r+2+i)&7],rol(k[i]^p[(i+3)&3],(3*r+5*i)%29+2)) for i in range(4)]

def whitening(s,msg,k,r,child):
    if child:return [rol(k[i]+s[(r+i+1)&7]+msg[(i+1)&3],(r+3+5*i)%27+3)^add(msg[(i+3)&3],0xb7e15163*(r+1)) for i in range(4)]
    return [rol(s[(r+i)&7]+msg[(i+1)&3]+k[i],(r+5*i)%27+3)^add(msg[(i+3)&3],0x8aed2a6b*(r+1)) for i in range(4)]

def f(msg,w,r,child):
    if child:return [(rol(((D*(r+1)&M)^msg[(i+2)&3])+(msg[i]^w[(i+1)&3]),5*i+7)^rol(D*(r+1)+w[(i+2)&3],4*i+3)^((0x846ca68b*(msg[(i+3)&3]+w[i]))&M)) for i in range(4)]
    return [add(w[(i+3)&3]^((0x7feb352d*(msg[(i+3)&3]+w[(i+1)&3]))&M),rol((add(D*(r+1),msg[i]+w[i]))^rol(msg[(i+1)&3]^w[(i+2)&3],3*i+9),4*i+5)) for i in range(4)]

def quarter(v,w,child,inverse=False):
    a,b,c,d=v
    r1,r2,r3,r4=(13,9,18,5) if child else (16,12,8,7)
    if not inverse:
        a=add(a,b^w[0]);d=rol(a^d,r1);c=add(c,d^w[1]);b=rol(c^b,r2)
        a=add(a,b^w[2]);d=rol(a^d,r3);c=add(c,d^w[3]);b=rol(c^b,r4)
    else:
        b=rol(b,-r4)^c;c=sub(c,d^w[3]);d=rol(d,-r3)^a;a=sub(a,b^w[2])
        b=rol(b,-r2)^c;c=sub(c,d^w[1]);d=rol(d,-r1)^a;a=sub(a,b^w[0])
    return [a,b,c,d]

def update(s,state,msg,k,r,child,inverse=False):
    w=whitening(s,msg,k,r,child);fv=f(msg,w,r,child)
    if not inverse:
        v=[state[(i+3)&3]^fv[i] for i in range(4)] if child else [add(state[(i+1)&3],fv[i]) for i in range(4)]
        v=quarter(v,w,child)
        return [add(rol(v[i],(2*r+5*i)%21+7),k[(i+2)&3]) for i in range(4)] if child else [rol(v[i],(r+3*i)%23+5) for i in range(4)]
    v=[rol(sub(state[i],k[(i+2)&3]),-((2*r+5*i)%21+7)) for i in range(4)] if child else [rol(state[i],-((r+3*i)%23+5)) for i in range(4)]
    v=quarter(v,w,child,True)
    out=[0]*4
    for i in range(4):out[(i+3 if child else i+1)&3]=v[i]^fv[i] if child else sub(v[i],fv[i])
    return out

def solve():
    s=seeds();kp=keys(s,0);kc=keys(s,1)
    target=words(mem("nogame",0x30a8,32));p=target[::2];c=target[1::2]
    for r in range(63,-1,-1):
        mp=msg_parent(s,p,kp[r],r)
        c=update(s,c,mp,kc[r],r,True,True)
        mc=msg_child(s,c,kc[r],r)
        p=update(s,p,mc,kp[r],r,False,True)
    q=p+c
    plain=struct.pack("<8I",*[rol(sub(q[i],s[(i+3)&7]),-(i+7))^s[i] for i in range(8)])
    print(plain.decode("ascii"))
    # 从恢复的初态正向算回比较目标，检查逆变换。
    pp=q[:4];cc=q[4:]
    for r in range(64):
        mc=msg_child(s,cc,kc[r],r);pp=update(s,pp,mc,kp[r],r,False)
        mp=msg_parent(s,pp,kp[r],r);cc=update(s,cc,mp,kc[r],r,True)
    assert pp==target[::2] and cc==target[1::2]
    return plain

solve()
```

flag：`syc{Kam1ya_Y3u_Hi1r2gi_Mashir0!}`

<a id="challenge-34"></a>

### 星灯尽头的第二十五站

先把附件改名 fdijkstra 放到 Linux 里跑一下，从节点 0 出发一步步选出口往节点 25 走，要求找到**最优路线**。但交互时程序只给出口编号不给边权，盲走很容易撞死路（虽然但是还是有人直接几步就试出来了）

所以这题就是要拖进 IDA 把整张带权图还原出来，跑一遍 **Dijkstra** 找最短路。

程序是 strip 过的 ELF64，打开 IDA 顺着 "epoll dispatch failed" 这类字符串很快就能看到主分发逻辑：程序初始化建了 26 个 eventfd 注册到 epoll 里，每次移动往目标节点的 eventfd 写个 1，然后分发函数里 epoll\_wait 收到节点编号，查 \.data\.rel\.ro（0x5C80）里的 26 项函数指针表跳过去执行。

![ida\-event\-dispatch\.png](assets/ida-event-dispatch.png)

普通节点的处理函数里各自带了一组 8 字节的出边数组（在 \.rodata 的 0x41F0 \~ 0x4428，存着 to 和编码后的边权），进入节点时会调一个边权解码函数把真实边权算出来：

![ida\-decode\-weight\.png](assets/ida-decode-weight.png)

这里一行就能看清全部运算：根据起终点算出循环右移位数 \(5 \* from\) ^ \(3 \* to\) ^ 7，右移完加上 0x4460 处表里的 salt\[\(from \+ to\) \& 0xF\]，再异或 0x44A0 处表里的 key\[from\]（两张常量表都在 \.rodata 中，解出来的合法边权在 1 \~ 70 之间）。

走到 25 号终点后顺着 "The route is too heavy\." 就能定位到终点校验函数：

![ida\-finish\-node\.png](assets/ida-finish-node.png)

先校验一下总权值和边数，过了之后把整条路径按 "FDG2"（小端 0x32474446）\+ 1 字节边数 \+ 每条边 \(from, to, weight\) \+ 4 字节小端总权值拼起来，算一次 **SHA\-256**，直接和 \.rodata 里 0x4430 处的 26 字节密文逐字节异或就是 flag。

直接写个脚本从二进制里把 26 个处理函数、出边和常量表全抽出来，跑一遍 Dijkstra 再按终点格式异或解密即可：

```Python
import struct
import heapq
import hashlib

with open("fdijkstra", "rb") as f:
    data = f.read()

# 1. 从 .rodata 读取两张常量表和 flag 密文
NODE_KEYS = struct.unpack_from("<26I", data, 0x44A0)
SALTS = struct.unpack_from("<16I", data, 0x4460)
FLAG_CT = data[0x4430 : 0x4430 + 26]


def ror32(val: int, shift: int) -> int:
    shift &= 31
    return ((val >> shift) | (val << (32 - shift))) & 0xFFFFFFFF


def decode_weight(u: int, v: int, enc: int) -> int:
    rot = ((u * 5) ^ (v * 3) ^ 7) & 31
    salt = SALTS[(u + v) & 15]
    return ((ror32(enc, rot) + salt) & 0xFFFFFFFF) ^ NODE_KEYS[u]


# 2. 解析 .rela.dyn，拿到 .data.rel.ro (0x5c80) 处 26 个节点处理函数的地址
e_shoff = struct.unpack_from("<Q", data, 40)[0]
e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 58)
shstr_off = struct.unpack_from("<Q", data, e_shoff + e_shstrndx * e_shentsize + 24)[0]

handlers = {}
for i in range(e_shnum):
    off = e_shoff + i * e_shentsize
    sh_name, _, _, _, sh_offset, sh_size = struct.unpack_from("<IIQQQQ", data, off)
    name = data[shstr_off + sh_name : data.find(b"\x00", shstr_off + sh_name)].decode()
    if name == ".rela.dyn":
        for r in range(0, sh_size, 24):
            r_offset, _, r_addend = struct.unpack_from("<QQq", data, sh_offset + r)
            if 0x5C80 <= r_offset < 0x5C80 + 26 * 8:
                handlers[(r_offset - 0x5C80) // 8] = r_addend

# 3. 扫描每个处理函数引用的出边数组地址并解码出边
edge_addrs = {}
for u in range(26):
    addr = handlers[u]
    code = data[addr : addr + 256]
    for pos in range(len(code) - 7):
        if code[pos] in (0x48, 0x4C) and code[pos + 1] == 0x8D and (code[pos + 2] & 0xC7) == 0x05:
            disp = struct.unpack_from("<i", code, pos + 3)[0]
            target = addr + pos + 7 + disp
            if 0x41F0 <= target < 0x4430:
                edge_addrs[u] = target
                break

sorted_addrs = sorted(edge_addrs.values()) + [0x4428]
graph = {u: [] for u in range(26)}
for u, start in edge_addrs.items():
    end = sorted_addrs[sorted_addrs.index(start) + 1]
    for off in range(start, end, 8):
        to, enc = struct.unpack_from("<B3xI", data, off)
        if to == 0 and enc == 0:
            break
        w = decode_weight(u, to, enc)
        if 1 <= w <= 70:
            graph[u].append((to, w))

# 4. Dijkstra 求 0 -> 25 最短路径
pq = [(0, 0, [0])]
dist = {}
best_cost, best_path = None, None
while pq:
    cost, u, path = heapq.heappop(pq)
    if u in dist:
        continue
    dist[u] = cost
    if u == 25:
        best_cost, best_path = cost, path
        break
    for v, w in graph[u]:
        if v not in dist:
            heapq.heappush(pq, (cost + w, v, path + [v]))

print("shortest path:", " -> ".join(map(str, best_path)))
print("total cost:", best_cost)

# 5. 按终点格式序列化并 SHA-256 异或解密 flag
buf = bytearray(b"FDG2")
buf.append(len(best_path) - 1)
for u, v in zip(best_path, best_path[1:]):
    w = next(w for to, w in graph[u] if to == v)
    buf += struct.pack("<BBH", u, v, w)
buf += struct.pack("<I", best_cost)

digest = hashlib.sha256(buf).digest()
flag = bytes(c ^ d for c, d in zip(FLAG_CT, digest)).decode()
print("flag:", flag)
```

运行脚本可以得到最短路线 0 \-\> 13 \-\> 20 \-\> 17 \-\> 6 \-\> 9 \-\> 2 \-\> 8 \-\> 4 \-\> 25（总权值 222），flag 为 SYC\{3fd\_5h0r7357\_p47h\_k3y\}。直接把路线里的节点编号逐行喂给原程序也能直接吐出 flag。

<a id="challenge-36"></a>

### 秘笈贰·乾坤小挪移

先看 `app.js` 里的 JS → WASM 调用边界：前端把输入编码为字节，通过 `input_ptr()` 获取线性内存偏移写入 `wasm.memory.buffer`，再调用 `verify(ptr, len, seed)`：

```JavaScript
const bytes = new TextEncoder().encode(text);
const seed = ((points.length << 1) ^ 0x1a) & 0xff;
const ptr = wasm.input_ptr();
new Uint8Array(wasm.memory.buffer).set(bytes, ptr);
const accepted = wasm.verify(ptr, bytes.length, seed);
```

页面中 `.meridian-point` 共 32 个，算出 `seed = (32 << 1) ^ 0x1a = 0x5a`。

#### 0x02

直接用 `wasm2wat checker.wasm -o checker.wat`看 WASM 模块：

- **Export**：`memory`、`input_ptr`、`verify`

- **Data**：`0x1300` 处为 8 字节 `base_key`，`0x1400` 处为 27 字节目标数组

- **Table / Element**：存放 `call_indirect` 间接调用的目标函数

`verify` 先检查输入长度是否为 32 字节以及 `SYC{...}` 格式，随后只对中间 27 字节做校验。

#### 0x03

校验逻辑分为三步：

##### Key 派生

Data 段 `0x1300` 的 `base_key` 为 `13 37 42 66 21 09 88 5a`，结合 `seed` 派生最终 key：

```Python
key[i] = base_key[i] ^ rol8((seed + 7 * i) & 0xFF, i & 3)
```

代入 `seed = 0x5a` 得到：`49 f5 e3 1d 57 f3 9a 06`。

##### 魔改 RC4（KSA \+ Drop 768 \+ PRGA）

- **KSA**：在标准 RC4 上多了 `seed + 3 * i`：

```Python
j = (j + S[i] + key[i & 7] + seed + 3 * i) & 0xFF
```

- **Drop 768**：KSA 结束后重置 `i = j = 0`，先执行 768 轮（`3 * 256`）PRGA 并丢弃输出。

- **PRGA**：状态更新不变，取流索引加上 `seed`：

```Python
v = S[(S[i] + S[j] + seed) & 0xFF]
```

##### Table \+ `call_indirect` 分发

Element 段把两个循环移位函数放进 Table：

- `table[0]`：`ROR8`（右循环移位）

- `table[1]`：`ROL8`（左循环移位）

每轮根据 `seed` 和轮次 `n` 计算方向与移位位数，通过 `call_indirect` 分发处理密钥流字节：

```Python
mode = ((seed >> (n & 7)) ^ n) & 1
shift = (n & 3) + 1
k = table[mode](v, shift)
```

最后将 27 字节正文与密钥流逐字节异或，与 Data 段 `0x1400` 的目标数组比较：

```Plain Text
5da8acb992f7513baba625218ef4ff6bec1b2c336e8f4203c19a1e
```

#### 0x04 求解脚本

流密码直接用目标数组再异或一次相同密钥流即可：

```Python
SEED = 0x5A
BASE_KEY = bytes([0x13, 0x37, 0x42, 0x66, 0x21, 0x09, 0x88, 0x5A])
TARGET = bytes.fromhex("5da8acb992f7513baba625218ef4ff6bec1b2c336e8f4203c19a1e")


def rol8(val, shift):
    shift &= 7return ((val << shift) | (val >> ((8 - shift) & 7))) & 0xFFdef ror8(val, shift):
    shift &= 7return ((val >> shift) | (val << ((8 - shift) & 7))) & 0xFFdef derive_key(seed):
    return bytes(
        b ^ rol8((seed + i * 7) & 0xFF, i & 3)
        for i, b in enumerate(BASE_KEY)
    )


def crypt(data, seed):
    key = derive_key(seed)
    s = list(range(256))
    j = 0for i in range(256):
        j = (j + s[i] + key[i & 7] + seed + i * 3) & 0xFF
        s[i], s[j] = s[j], s[i]

    i = j = 0def next_byte(n):
        nonlocal i, j
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]
        v = s[(s[i] + s[j] + seed) & 0xFF]
        shift = (n & 3) + 1
        mode = ((seed >> (n & 7)) ^ n) & 1return ror8(v, shift) if mode == 0 else rol8(v, shift)

    for n in range(768):
        next_byte(n)

    return bytes(b ^ next_byte(768 + n) for n, b in enumerate(data))


print((b"SYC{" + crypt(TARGET, SEED) + b"}").decode())
```

#### 动调

`verify` 把 27 字节加密结果直接写在线性内存 `0x1100` 处且结束后未清零（输入在 `0x1000`，目标数组在 `0x1400`）。由于本质是流密码（`enc = plain ^ keystream`），可以直接跳过魔改 RC4 和 `call_indirect` 分析：

- **方式一（已知明文 dump）**：在网页输入任意 32 字节格式串（如 `SYC{AAAAAAAAAAAAAAAAAAAAAAAAAAA}`）触发一次校验，在浏览器 DevTools 中从 `wasm.memory.buffer` 的 `0x1100` dump 出 27 字节密文 `enc`，计算 `enc ^ plain ^ target` 即得正文（输入全 `0x00` 时 `0x1100` 直接就是裸 `keystream`）。

- **方式二（利用流密码自反性）**：直接把 `0x1400` 的 27 字节 `target` 拼成 `SYC{` \+ `target` \+ `}` 写回 `0x1000` 并调用一次 `verify(0x1000, 32, 0x5a)`，结束后直接从 `0x1100` dump 出来的就是 flag 明文正文：

```JavaScript
const mem = new Uint8Array(wasm.memory.buffer);
const target = mem.slice(0x1400, 0x1400 + 27);
const buf = new Uint8Array([0x53, 0x59, 0x43, 0x7b, ...target, 0x7d]);
mem.set(buf, 0x1000);
wasm.verify(0x1000, 32, 0x5a);
console.log("SYC{" + new TextDecoder().decode(mem.slice(0x1100, 0x1100 + 27)) + "}");
```

#### 0x05

flag：`SYC{Q1_Fl0ws_Thru_WasM_M3r1di4n}`

<a id="challenge-39"></a>

### needy\_streamer

打开附件 `needy_streamer.exe`，在 IDA 的 Strings 窗口搜索 `Enter the recovered ending label:` 并按 `X`，回到 `main` `0x140001000`。main 去掉 CR/LF 后检查输入长度为 44，调用 `sub_140002710(input,44)`，再与 `0x140019350` 的 44\-byte 数据比较。字符串 `P-chan_live_love` 位于 `0x140019380`，长度正好 16；后面紧接的 `[` 是提示字符串开头，不是 key 的末字符。

`sub_140002710` 的伪代码被状态分发和 MBA 表达式淹没。先把反复出现的 `(x*(x-1))&1` 判为恒零，回汇编沿 S 盒初始化、索引更新、swap helper 和输入缓冲区写回点整理变量。`sub_140008820` 的有效路径交换两个 byte。还原出的 KSA 是：S 初始化为 0\.\.255，循环 768 次，`i=t&255`，`j=((30*j+S[i]) XOR key[t&15])&255`，交换 `S[i]` 与 `S[j]`。

PRGA 每字节先令 `i=(i-1)&255`，再用 `j=((S[i]+30*j) XOR key[i&15])&255` 更新并交换。令 `t=(S[i]^S[j]^0x5A)&255` 后，实际变换不是 XOR：

```Plain Text
buf[p] = (buf[p] + p + S[t]) & 0xff
plain[p] = (target[p] - p - S[t]) & 0xff
```

按这套魔改 RC4 逆算得到 `syc{4hen_y0u_g3t_th0_l4st_ending_but_real1?}`。正向执行同一 KSA/PRGA 后，44 个输出字节与 `0x140019350` 全部一致。

```Python
from pathlib import Path
import pefile

pe = pefile.PE(str(Path("needy_streamer.exe")))
key = pe.get_data(0x19380, 16)
target = pe.get_data(0x19350, 44)
assert key == b"P-chan_live_love"

S = list(range(256))
j = 0
for r in range(768):
    i = r & 0xff
    j = ((30 * j + S[i]) ^ key[r & 15]) & 0xff
    S[i], S[j] = S[j], S[i]

i = j = 0
stream = bytearray()
for p in range(44):
    i = (i - 1) & 0xff
    j = ((S[i] + 30 * j) ^ key[i & 15]) & 0xff
    S[i], S[j] = S[j], S[i]
    t = (S[i] ^ S[j] ^ 0x5a) & 0xff
    stream.append((p + S[t]) & 0xff)

flag = bytes((c - k) & 0xff for c, k in zip(target, stream))
assert bytes((c + k) & 0xff for c, k in zip(flag, stream)) == target
print(flag.decode("ascii"))
```

```Python
import struct
import sys
from pathlib import Path

BINARY = Path(sys.argv[1] if len(sys.argv) > 1 else 'needy_streamer_overload_asym_ollvm23.exe')
import pefile

_pe = pefile.PE(str(BINARY))

def mem(sample, va, size):
    return _pe.get_data(va - _pe.OPTIONAL_HEADER.ImageBase, size)

import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import *
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE

class Emulator:
    def __init__(self, filename):
        self.pe = pefile.PE(str(filename))
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.u = Uc(UC_ARCH_X86, UC_MODE_64)
        size = (self.pe.OPTIONAL_HEADER.SizeOfImage + 0xfff) & ~0xfff
        self.u.mem_map(self.base, size)
        self.u.mem_write(self.base, self.pe.get_memory_mapped_image())
        self.stack = 0x70000000
        self.scratch = 0x71000000
        self.stop = 0x72000000
        self.u.mem_map(self.stack, 0x400000)
        self.u.mem_map(self.scratch, 0x200000)
        self.u.mem_map(self.stop, 0x1000)
        self.u.mem_map(0, 0x1000)
        self.u.mem_write(0x10, struct.pack("<Q", self.stack))

    def call(self, addr, args=(), count=20000000):
        for reg in [UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_RBP, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11, UC_X86_REG_R12, UC_X86_REG_R13, UC_X86_REG_R14, UC_X86_REG_R15]:
            self.u.reg_write(reg, 0)
        sp = self.stack + 0x300008
        self.u.reg_write(UC_X86_REG_RSP, sp)
        self.u.mem_write(sp, struct.pack("<Q", self.stop))
        for reg, arg in zip([UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9],args):
            self.u.reg_write(reg,arg)
        try:
            self.u.emu_start(addr, self.stop, count=count)
        except Exception:
            print("emulation RIP", hex(self.u.reg_read(UC_X86_REG_RIP)))
            raise
        if self.u.reg_read(UC_X86_REG_RIP) != self.stop:
            raise RuntimeError("instruction limit exceeded")
        return self.u.reg_read(UC_X86_REG_RAX)

em=Emulator(BINARY)

u=em.u

target=mem("asym",0x14001b350,44)

u.mem_write(em.scratch,bytes(44))

sp=em.stack+0x300008

u.reg_write(UC_X86_REG_RSP,sp)

u.mem_write(sp,struct.pack("<Q",em.stop))

u.reg_write(UC_X86_REG_RCX,em.scratch)

u.reg_write(UC_X86_REG_RDX,44)

state={"phase":"read","index":0,"value":None}

def hook(uc,access,addr,size,value,user):
    if addr!=em.scratch+state["index"]:return
    if access==16 and state["phase"]=="read":
        state["read_pc"]=uc.reg_read(UC_X86_REG_RIP);uc.emu_stop()
    elif access==17 and state["phase"]=="write":
        state["value"]=value&255;uc.emu_stop()

u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,hook,begin=em.scratch,end=em.scratch+43)

start=0x1400029b0

plain=bytearray()

for i in range(44):
    state.update(phase="read",index=i,value=None)
    u.emu_start(start,em.stop,count=20000000)
    readpc=u.reg_read(UC_X86_REG_RIP)
    ctx=u.context_save()
    bottom=u.reg_read(UC_X86_REG_RSP)&~4095
    saved=bytes(u.mem_read(bottom,sp+0x100-bottom))
    for c in range(256):
        u.context_restore(ctx);u.mem_write(bottom,saved);u.mem_write(em.scratch+i,bytes([c]))
        state.update(phase="write",value=None)
        u.emu_start(readpc,em.stop,count=2000000)
        if state["value"]==target[i]:break
    else:raise RuntimeError((i,"no preimage"))
    plain.append(c)
    # Finish the successful store instruction, then continue until the next input read.
    state["phase"]="ignore"
    writepc=u.reg_read(UC_X86_REG_RIP)
    u.emu_start(writepc,em.stop,count=1)
    start=u.reg_read(UC_X86_REG_RIP)


check=Emulator(BINARY)

check.u.mem_write(check.scratch,bytes(plain))

check.call(0x1400029b0,(check.scratch,44))

assert bytes(check.u.mem_read(check.scratch,44)) == target

print(bytes(plain).decode("ascii"))
```

flag：`syc{4hen_y0u_g3t_th0_l4st_ending_but_real1?}`

<a id="week-3"></a>

## WEEK3

<a id="challenge-32"></a>

### sword\_vm

先看程序输入，提示要说出剑的真名。把 `sword_vm.exe` 拖进 IDA，定位到 `0x140001000` 的 main。这里不少提示字符串也被编码了，字符串窗口里看不到完整文本，可以顺着输入函数的交叉引用找回来。

main 去掉输入末尾的换行后，先要求长度为 9，再调用 `sub_140001270`。成功之后没有直接结束，而是用这个函数带回来的 DWORD 再解密一段数据，所以这里只改返回值还不够，后面的 seed 也得正确。

跟进 `sub_140001270`，开头先复制 9 个输入字节，然后用 xorshift32 解密 `0x140012320` 开始的 `0x133` 字节。种子是 `0x8F3A9D21`，每轮先更新状态，再拿最高字节与密文字节异或。解出来后第一条指令是 `69 40`。

后面出现 switch，明显是在解释刚才解出来的字节码。把栈变量按访问偏移整理一下，可以分出四个 byte 寄存器、9 字节输出、32 位 state、32 位 acc 和写出计数。

其中 state 初值为 `0xC0DEC0DE`，acc 初值为 `0x13572468`，16 字节查表数据在 `0x140012488`。byte 的运算按 8 位截断，state、acc 按 32 位截断，不能全部拿 Python 整数直接算。

`5A` 要求写出次数为 9，state 为 `0x045B8E0F`，acc 非零。输出数组还会先与按位置计算的两个掩码异或，再与 `0x140012458` 的 9 字节比较。把这个比较反过来，就能得到期望的输出数组。

这时候用 Z3 很方便：输入建成 9 个 8\-bit BitVec，寄存器也保持 8 位，state 和 acc 用 32 位。按指令表解释字节码，遇到符号查表就用 16 路 If，最后加上 state、acc 和输出的约束。解出来的名字是 `Siegfried`，输出数组是 `8a8507dc48138282b9`。

继续回到 main，看它怎样用返回的 seed。初值 `0x6970F7FA`，每轮异或输入字节、输出字节乘 `0x045D9F3B`，再按位置循环左移。得到最终 seed 后连续做 xorshift32，拿最高字节异或 `0x140012468` 起的 30 字节，就是 flag。

```Python
import struct
import sys
from pathlib import Path

BINARY = Path(sys.argv[1] if len(sys.argv) > 1 else 'sword_vm.exe')
import pefile

_pe = pefile.PE(str(BINARY))

def mem(sample, va, size):
    return _pe.get_data(va - _pe.OPTIONAL_HEADER.ImageBase, size)

MASK = 0xffffffff

def rol(x, n, bits=32):
    n %= bits
    mask = (1 << bits) - 1
    return ((x << n) | ((x & mask) >> ((bits-n) % bits))) & mask

def xs(x):
    x ^= (x << 13) & MASK
    x ^= x >> 17
    return (x ^ (x << 5)) & MASK

def sword():
    import z3 as z
    st = 0x8f3a9d21
    code = bytearray()
    for c in mem("sword", 0x140012320, 0x133):
        st = xs(st)
        code.append(c ^ (st >> 24))
    target = mem("sword", 0x140012320+312, 9)
    tab = mem("sword", 0x140012468+32, 16)
    inputs = [z.BitVec("c%d"%i, 8) for i in range(9)]
    reg = [z.BitVecVal(0, 8) for _ in range(4)]
    outputs = [None]*9
    state = z.BitVecVal(0xc0dec0de, 32)
    acc = z.BitVecVal(324478056, 32)
    pc = 0
    solver = z.Solver()
    for v in inputs: solver.add(v >= 0x21, v <= 0x7e)
    def ext(x): return z.ZeroExt(24, x)
    trace = []
    while pc < len(code):
        start = pc
        op = code[pc]; pc += 1
        if op == 0x5a: break
        if op == 0x69:
            imm = code[pc]; pc += 1
            acc = z.RotateLeft(acc + imm + (state ^ 0xa5a55a5a) + ext(reg[0]), 7)
        elif op == 0x87:
            idx, r = code[pc:pc+2]; pc += 2
            outputs[idx^0x71] = reg[r]
        elif op == 0x98:
            a,b,c,d,e = code[pc:pc+5]; pc += 5
            state = z.RotateLeft(state ^ ((c^0x8f)<<16) ^ (0x45d9f3b*ext(reg[a])) ^ (ext(reg[b])<<((3*(e^0x55))&0x18)), ((d^0x34)+(e^0x55)+3)&31)
        elif op == 0xa1:
            a,b=code[pc:pc+2];pc+=2;reg[a]=inputs[b^0xa9]
        elif op == 0xb2:
            a,b=code[pc:pc+2];pc+=2;reg[a]^=b^0x3c
        elif op == 0xc3:
            a,b=code[pc:pc+2];pc+=2;reg[a]+=z.Extract(7,0,state)+(b^0x56)
        elif op == 0xd4:
            a,b=code[pc:pc+2];pc+=2;reg[a]=z.RotateLeft(reg[a],(b^1)&7)
        elif op == 0xe5:
            a,b,c=code[pc:pc+3];pc+=3
            idx=z.Extract(3,0,state+ext(reg[b])+(c^0x22))
            val=z.BitVecVal(tab[15],8)
            for k in range(14,-1,-1): val=z.If(idx==k,z.BitVecVal(tab[k],8),val)
            reg[a]^=17*val
        elif op == 0xf6:
            a,b,c=code[pc:pc+3];pc+=3;reg[a]=reg[a]*(b^0x9b)+(c^0x2e)
        else: raise ValueError((start,hex(op)))
        trace.append(f"{start:03x}: {code[start:pc].hex()}")
    solver.add(state==73109007,acc!=0)
    for i,v in enumerate(outputs): solver.add(v == (target[i]^rol(15,i&7,8)^((49*i-89)&255)))
    assert solver.check()==z.sat
    model=solver.model()
    pw=bytes(model.eval(x).as_long() for x in inputs)
    outs=bytes(model.eval(x).as_long() for x in outputs)
    seed=0x6970f7fa
    for i,(a,b) in enumerate(zip(pw,outs)):
        seed=rol(seed ^ (a<<(8*(i&3))) ^ ((0x45d9f3b*b)&MASK),5*i+7)
    flag=bytearray()
    for c in mem("sword",0x140012468,30):
        seed=xs(seed); flag.append(c^(seed>>24))
    print("password:", pw.decode("ascii"))
    return bytes(flag)

print(sword().decode("ascii"))
```

flag：`syc{1e3end_0f_4he_r0se_g4r6en}`

<a id="challenge-65"></a>

### 秘笈叁·太玄经

#### 0x01

附件 `tai_xuan_jing.exe` 是 Windows x64 PE 文件。

输入检查在 RVA `0x18c0`：总长 37 字节，要求 `SYC{...}` 格式，中间 32 字节正文按小端序拆成 8 个 `uint32`。

先看导入表和导出表，线索很直接：

- **导入表**：出现 `VirtualAlloc`、`VirtualProtect`、`FlushInstructionCache`，典型的运行时生成/修改可执行代码（SMC）。

- **导出表**：直接暴露了 `yumi`（RVA `0x1e70`，编排三阶段执行）和 `xiexie`（RVA `0x1e18`，解出动态代码入口并尾调用）。

外围带有不透明谓词和算术混淆，不需要硬看静态 loader，直接动调抓运行时代码即可。

#### 0x02

本题是多阶段 SMC，同一块可执行内存会被连续调用三次，调用之间原地修改机器码：

```Plain Text
生成代码 → 第一代调用 → 原地修改 → 第二代调用 → 再修改 → 第三代调用 → 比较
```

> ![11\_yumi三次执行与两次原地修改\.png](assets/11_yumi三次执行与两次原地修改.png)
> 
> 

只 dump 一次只能拿到其中一个阶段，需要把三次执行前的机器码分别截下来：

1. **断在动态入口（最直接）**：在 RVA `0x1e18`（导出函数 `xiexie`）下断，每次命中读取上下文 `+0x30` 指向的缓冲区（长度在 `+0x38`），共拿到三份 225 字节快照（16 字节头 \+ 209 字节机器码）。

2. **or 断在系统 API**：对 `FlushInstructionCache`（`RDX` 为地址、`R8` 为长度）或 `VirtualProtect` 下断，筛选题目模块的调用并按阶段分别 dump。

> ![05\_动调\_第三代同址代码再次变化\.png](assets/05_动调_第三代同址代码再次变化.png)
> 
> 

#### 0x03

把三份 209 字节机器码拖进 IDA 反汇编，结构都是 8 字类 XXTEA，外层 `MX` 骨架一致：

```Python
left = op1(z, s1) ^ op2(y, s2)
right = op3(y, s3) ^ op4(z, s4)
MX = ((left + right) ^ ((sum ^ y) + (key[idx] ^ z))) & 0xFFFFFFFF
```

三代在轮数、`delta`、移位方式和回写操作上各不相同：

> ![10\_第三代\_8轮旋转与减法回写\.png](assets/10_第三代_8轮旋转与减法回写.png)
> 
> 

两个固定常量：

- **Key**（RVA `0x13370`，16 字节）：ASCII `"xxT34"` 后补零，小端 4 个 `uint32` 为 `[0x33547878, 0x00000034, 0, 0]`。

- **目标数组**（RVA `0x13390` 与 `0x133a0` 两组 DWORD 按最终比较逻辑交错排列，共 8 个 `uint32`）：

```Plain Text
D8825F08 0C4ABFA3 0895A93E 1AA0F0D9
029E5C28 77AD0D59 0C3302DE A8ACBD60
```

#### 0x04 

正向流程为 `T3(T2(T1(body))) = target`，逆推按 **第三代 → 第二代 → 第一代** 撤销；每代内 `sum` 从 `delta * rounds` 倒减，每轮按 `p = 7..0` 倒序恢复（三代逆操作分别为 `+= MX`、`^= MX`、`-= MX`）：

```Python
import struct

MASK = 0xFFFFFFFF
KEY = list(struct.unpack("<4I", b"xxT34".ljust(16, b"\0")))
TARGET = [
    0xD8825F08, 0x0C4ABFA3, 0x0895A93E, 0x1AA0F0D9,
    0x029E5C28, 0x77AD0D59, 0x0C3302DE, 0xA8ACBD60,
]

GENERATIONS = (
    {
        "rounds": 12,
        "delta": 0x9E3779B9,
        "e_shift": 2,
        "shifts": (5, 2, 3, 4),
        "rotate": False,
        "update": "add",
        "key_op": "xor",
    },
    {
        "rounds": 10,
        "delta": 0x7F4A7C15,
        "e_shift": 3,
        "shifts": (4, 3, 2, 5),
        "rotate": False,
        "update": "xor",
        "key_op": "xor",
    },
    {
        "rounds": 8,
        "delta": 0x6A09E667,
        "e_shift": 5,
        "shifts": (4, 3, 2, 5),
        "rotate": True,
        "update": "sub",
        "key_op": "add",
    },
)


def rol32(val, shift):
    return ((val << shift) | (val >> (32 - shift))) & MASK


def ror32(val, shift):
    return ((val >> shift) | (val << (32 - shift))) & MASK


def mx_value(z, y, total, p, cfg):
    s1, s2, s3, s4 = cfg["shifts"]
    if cfg["rotate"]:
        left = ror32(z, s1) ^ rol32(y, s2)
        right = ror32(y, s3) ^ rol32(z, s4)
    else:
        left = (z >> s1) ^ ((y << s2) & MASK)
        right = (y >> s3) ^ ((z << s4) & MASK)

    e = (total >> cfg["e_shift"]) & 3
    idx = ((p & 3) ^ e) & 3 if cfg["key_op"] == "xor" else ((p & 3) + e) & 3return ((left + right) ^ ((total ^ y) + (KEY[idx] ^ z))) & MASK


def decrypt_gen(words, cfg):
    total = (cfg["delta"] * cfg["rounds"]) & MASK
    for _ in range(cfg["rounds"]):
        y = words[0]
        for p in range(7, -1, -1):
            z = words[p - 1] if p else words[-1]
            mx = mx_value(z, y, total, p, cfg)
            if cfg["update"] == "add":
                words[p] = (words[p] - mx) & MASK
            elif cfg["update"] == "xor":
                words[p] ^= mx
            else:
                words[p] = (words[p] + mx) & MASK
            y = words[p]
        total = (total - cfg["delta"]) & MASK


words = TARGET.copy()
for gen in reversed(GENERATIONS):
    decrypt_gen(words, gen)

body = struct.pack("<8I", *words)
print((b"SYC{" + body + b"}").decode())
```

#### 0x05

flag：`SYC{!Scripture_of_the_Great_Mystery!}`

<a id="challenge-66"></a>

### 蝉蜕之后，仍是长夜

先用 DIE 查一下壳，一眼看出是 UPX。

![die\-upx\-detection\.png](assets/die-upx-detection.png)

直接 upx \-d 能正常脱壳不报错，但拿脱出来的程序去跑或者拿里面的密文去爆破，会发现怎么都过不了。题目本身也在暗示“外衣脱下以后看到的未必是真的”，所以直接上 x32dbg 手动脱壳，下硬件断点停在真正的 OEP 0x4012E0。

![x32dbg\-oep\.png](assets/x32dbg-oep.png)

把内存里停在 OEP 的程序 dump 出来，和直接 upx \-d 脱壳的文件丢进 IDA 左右对比一下，一眼就能看出 byte\_405038 这块 12288 字节的数据完全不一样：

![ida\-runtime\-payload\-comparison\.png](assets/ida-runtime-payload-comparison.png)

往回看壳在跳回 OEP 之前（0x4112A7 \~ 0x4112DC），藏了一段运行时修复逻辑：从 image\_base \+ 0x5020 读出长度 0x3000，拿初始状态 0xC17F3A29 对 0x5038 处的密文逐字节跑了个 LCG 异或：

```Python
state = (state * 0x3D + 0xA7) & 0xFFFFFFFF
ciphertext[i] ^= (state & 0xFF) | 1
```

官方 upx \-d 只是离线解压不会跑这段 stub，所以要么从 OEP 直接 dump，要么自己把这几行修复补一遍。

修复完数据之后看外层 loader，逻辑也不复杂：从 0x5020 读出长度、nonce 和预期 CRC32（0x365EB72E），把输入的 4 位十六进制通行码混进去跑 xorshift32 解密这 12288 字节，校验完 CRC32 就直接在内存里加载成一个 DLL 并调用导出函数 check\_flag。

通行码只有 16 位（0 \~ 65535），直接爆破就行。注意光靠 MZ 头会撞出 0721 和 7e01 两个，加上 PE\\0\\0 和 CRC32 校验，唯一解是 **0721**。

把解出来的内层 DLL 拖进 IDA 看导出函数 check\_flag（RVA 0x12D0）：

![ida\-stage\-dll\-check\-flag\.png](assets/ida-stage-dll-check-flag.png)

这里一眼看出是标准 **DES\-ECB**：要求输入 28 字节，末尾补 4 个 0x04（PKCS\#7），密钥直接就是 RVA 0x40A0 处的 **GEEK2026**，加密完和 RVA 0x4080 的 32 字节密文比对。

直接先 upx \-d challenge\.exe \-o unpacked\.exe，然后跑下面脚本一步把补修、爆破通行码、提 DLL 和 DES 解密全干完：

```Python
import struct
import zlib
import pefile
from Crypto.Cipher import DES

# 1. 补齐魔改 UPX stub 的运行时修复
pe = pefile.PE("unpacked.exe")
raw = bytes(pe.__data__)

size, nonce, expected_crc = struct.unpack_from("<III", raw, pe.get_offset_from_rva(0x5020))
cipher_off = pe.get_offset_from_rva(0x5038)
repaired = bytearray(raw[cipher_off : cipher_off + size])

state = 0xC17F3A29
for i in range(size):
    state = (state * 0x3D + 0xA7) & 0xFFFFFFFF
    repaired[i] ^= (state & 0xFF) | 1

# 2. 外层 loader 的 xorshift32 解密
MIX = ((0x6D5A56DA ^ 0xA5C31F27) + (0x10293847 ^ 0x5F16C7B9)) & 0xFFFFFFFF


def decrypt_stage(data: bytes, key: int, length: int | None = None) -> bytes:
    n = len(data) if length is None else length
    s = (MIX ^ nonce ^ ((key * 0x045D9F3B) & 0xFFFFFFFF) ^ ((key << 16) | key)) & 0xFFFFFFFF
    s = ((s << 7) | (s >> 25)) & 0xFFFFFFFF
    out = bytearray(n)
    for i in range(n):
        if i % 4 == 0:
            s ^= (s << 13) & 0xFFFFFFFF
            s ^= s >> 17
            s ^= (s << 5) & 0xFFFFFFFF
        out[i] = data[i] ^ ((s >> (8 * (i % 4))) & 0xFF) ^ ((i * 0x3D + 0x17) & 0xFF)
    return bytes(out)


# 3. 爆破 16 位通行码，提取内层 DLL
stage_dll = None
stage_key = None
for key in range(65536):
    if decrypt_stage(repaired, key, 2) != b"MZ":
        continue
    cand = decrypt_stage(repaired, key)
    if (zlib.crc32(cand) & 0xFFFFFFFF) != expected_crc:
        continue
    nt_off = struct.unpack_from("<I", cand, 0x3C)[0]
    if cand[nt_off : nt_off + 4] == b"PE\0\0":
        stage_key, stage_dll = key, cand
        break

print(f"passcode: {stage_key:04x}")

# 4. 读取 DES 密钥和目标密文直接解密
dll_pe = pefile.PE(data=stage_dll)
des_key = dll_pe.get_data(0x40A0, 8)
target_ct = dll_pe.get_data(0x4080, 32)

plain = DES.new(des_key, DES.MODE_ECB).decrypt(target_ct)
print("flag:", plain[: -plain[-1]].decode("ascii"))
```

运行脚本可以得到通行码 0721 和最终 flag：SYC\{UPX\_St4g3\_F4ult\_L1n3\_32\}。

<a id="challenge-67"></a>

### Game of Flags

#### 0x01

解压 `game_of_flags.apk`，核心文件如下：

- `classes.dex`：Android `MethodChannel` 与 `:worker` 独立进程服务

- `lib/arm64-v8a/libapp.so`：Flutter / Dart AOT 逻辑

- `lib/arm64-v8a/libbridge.so`、`libworker.so`：原生校验库

- `assets/flutter_assets/assets/.final.dat`：第三个原生库

JADX 看 `MainActivity`，收到 `verifyFlag(data, seed, version)` 后校验 `len(data) == 32` 且 `version == 3`，再拉起 `:worker` 服务。

用 Blutter 还原 `libapp.so` 中的 `verifier_bridge.dart`：输入要求总长 37 字节、`SYC{...}` 格式，对中间 32 字节正文做置换、异或、循环左移得到原生输入 `data`：

```Python
data[i] = rol8(body[perm[i]] ^ masks[i], i % 8)
```

同时用 32 位 FNV\-1a 算出一致性校验值 `seed = FNV1a32(data) ^ 0xa17e5eed`。

#### 0x02

32 字节 `data` 拆成两个 16 字节块，依次经过三个 ARM64 库，共 10 轮可逆变换（含 R0 初始轮密钥异或）：

```Plain Text
Dart 预处理 ──► libbridge.so (R0~R3) ──► libworker.so (R4~R7) ──► final.so (R8~R10) ──► 比对目标
```

运行时 `bridge` 和 `worker` 通过共享文件、文件锁与信号同步，但加密状态本身不依赖设备或进程环境，可以直接离线串起纯运算函数。

先解密 `assets/flutter_assets/assets/.final.dat` 拿到隐藏的 `final.so`（6336 字节 ARM64 ELF，导出 `final_check`）：

```Python
plain = bytes(v ^ ((0x6D + 17 * i) & 0xFF) for i, v in enumerate(cipher))
```

三段库的关键偏移（基址 0）：

`final.so` 中 `final_check` 在 `0x81c`，256 字节双射 S\-box 在 `0x540`，32 字节目标密文在 `0x4c0`：

```Plain Text
21ca0a27eeb4bdf1f9f6c93108c11897
8142b20131e86e039e7bb8f5d5b27367
```

#### 0x03

对每个 16 字节块（块号 `j ∈ {0, 1}`），R1–R10 结构统一为：

```Plain Text
T = SBOX[input ^ mask(r, j, i)]
output = Linear_r(T) ^ round_key[r]
```

其中 `mask(r, j, i) = (r * (24 + (1 << (i % 4)) - 1) + 61 * i + 90 * j) & 0xFF`。

线性层带 ARM64/NEON 指令，懒得手工翻译的话直接用 **Unicorn** 映射各库 `PT_LOAD` 段当成黑盒 oracle：

1. 直接调三个库的轮密钥函数拿齐 `keys[0..10]`；

2. 线性层是 GF\(2\) 上的 128×128 满秩线性变换（R1–R9 共用一组矩阵，末轮 R10 另一组）。先构造使 S\-box 输出全 0 的 `base[i] = inv_sbox[0] ^ mask(r, j, i)` 测出基线输出，再逐个翻转 S\-box 输出的 128 个基向量、异或基线即得矩阵的 128 列；

3. 对两个矩阵在 GF\(2\) 上高斯消元求逆，从目标密文倒推 10 轮再异或 `keys[0]`，恢复出 32 字节 `data`：

```Plain Text
8a080a9a53bcf0f634f3d3b8667d68da
fb7fc50b9ce718b8398c509fcd46e57c
```

1. 逆 Dart 变换 `body[perm[i]] = ror8(data[i], i % 8) ^ masks[i]` 得 flag 正文。

#### 0x04

```Python
import io
from zipfile import ZipFile
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import (
    UC_ARM64_REG_LR,
    UC_ARM64_REG_SP,
    UC_ARM64_REG_TPIDR_EL0,
    UC_ARM64_REG_X0,
)

PERM = [
    22, 25, 14, 6, 20, 16, 13, 30, 3, 26, 18, 15, 27, 24, 12, 7,
    11, 31, 23, 0, 29, 21, 8, 5, 4, 10, 28, 9, 17, 1, 19, 2,
]
MASKS = [
    225, 66, 182, 33, 84, 128, 156, 159, 107, 166, 182, 101, 46, 219, 210, 212,
    149, 158, 46, 32, 248, 92, 52, 16, 123, 118, 117, 155, 131, 3, 166, 201,
]


class Emu:
    def __init__(self, elf_bytes):
        self.u = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.u.mem_map(0, 0x100000)
        elf = ELFFile(io.BytesIO(elf_bytes))
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD":
                self.u.mem_write(seg["p_vaddr"], seg.data())
        self.u.mem_map(0x1000000, 0x200000)
        self.u.reg_write(UC_ARM64_REG_TPIDR_EL0, 0x1100000)

    def call(self, addr, *args):
        self.u.reg_write(UC_ARM64_REG_SP, 0x11F0000)
        self.u.reg_write(UC_ARM64_REG_LR, 0xF0000)
        for i, v in enumerate(args):
            self.u.reg_write(UC_ARM64_REG_X0 + i, v)
        self.u.emu_start(addr, 0xF0000, count=1_000_000)
        return self.u.reg_read(UC_ARM64_REG_X0)

    def read(self, addr, size):
        return bytes(self.u.mem_read(addr, size))

    def key(self, addr, r):
        self.call(addr, r, 0x1000000)
        return self.read(0x1000000, 16)

    def transform(self, addr, key_addr, data, lo, hi):
        self.u.mem_write(0x1000000, bytes(data))
        self.call(addr, 0x1000000, lo, hi, key_addr)
        return self.read(0x1000000, 32)


def mask(r, j, i):
    return (r * (24 + (1 << (i % 4)) - 1) + 61 * i + 90 * j) & 0xFFwith ZipFile("game_of_flags.apk") as z:
    bridge = Emu(z.read("lib/arm64-v8a/libbridge.so"))
    worker = Emu(z.read("lib/arm64-v8a/libworker.so"))
    enc_final = z.read("assets/flutter_assets/assets/.final.dat")
    final = Emu(bytes(v ^ ((0x6D + 17 * i) & 0xFF) for i, v in enumerate(enc_final)))

keys = (
    [bridge.key(0x25528, r) for r in range(4)]
    + [worker.key(0x24C80, r) for r in range(4, 8)]
    + [final.key(0x8A0, r) for r in range(8, 11)]
)
sbox = final.read(0x540, 256)
inv_sbox = [sbox.index(i) for i in range(256)]


def oracle(data, r):
    if r < 4:
        return bridge.transform(0x245BC, 0x25528, data, r, r)
    if r < 8:
        return worker.transform(0x2425C, 0x24C80, data, r, r)
    return final.transform(0x914, 0x8A0, data, r, r)


def recover_inv_matrix(r):
    base = bytes(inv_sbox[0] ^ mask(r, j, i) for j in range(2) for i in range(16))
    zero = oracle(base, r)[:16]
    cols = []
    for k in range(128):
        buf = bytearray(base)
        buf[k // 8] = inv_sbox[1 << (k % 8)] ^ mask(r, 0, k // 8)
        out = oracle(buf, r)[:16]
        cols.append(int.from_bytes(bytes(a ^ b for a, b in zip(out, zero)), "little"))

    rows = [
        sum(((cols[j] >> i) & 1) << j for j in range(128)) | (1 << (128 + i))
        for i in range(128)
    ]
    for i in range(128):
        pivot = next(j for j in range(i, 128) if (rows[j] >> i) & 1)
        rows[i], rows[pivot] = rows[pivot], rows[i]
        for j in range(128):
            if j != i and ((rows[j] >> i) & 1):
                rows[j] ^= rows[i]
    return [row >> 128 for row in rows]


inv_mat = recover_inv_matrix(1)
inv_last = recover_inv_matrix(10)

target = final.read(0x4C0, 32)
raw = bytearray()
for j in range(2):
    state = target[16 * j : 16 * j + 16]
    for r in range(10, 0, -1):
        v = int.from_bytes(bytes(a ^ b for a, b in zip(state, keys[r])), "little")
        mat = inv_last if r == 10 else inv_mat
        val = sum((bin(row & v).count("1") % 2) << i for i, row in enumerate(mat))
        state = bytes(inv_sbox[x] ^ mask(r, j, i) for i, x in enumerate(val.to_bytes(16, "little")))
    raw.extend(a ^ b for a, b in zip(state, keys[0]))

body = bytearray(32)
for i, v in enumerate(raw):
    n = i % 8
    body[PERM[i]] = (((v >> n) | (v << (8 - n))) & 0xFF) ^ MASKS[i]

print(f"SYC{{{body.decode()}}}")
```

Flutter → MethodChannel → JNI → 动态加载 ELF，离线直接用 Unicorn 仿真单函数加 GF\(2\) 求逆可以省掉真机双进程调试。

#### 0x05

flag：`SYC{A11_BaraTh0ns_4re_B1ack_0F_Ha1r!}`

<a id="challenge-72"></a>

### 王座之间

题面让运行 `kingdom.exe`，同包还有 `prisoner.exe`。先把 kingdom 放进 IDA，在导入表里找到 CreateProcessW、VirtualAllocEx、WriteProcessMemory 和 ResumeThread，跟交叉引用就能进入 main。

main 在 `0x1400016E0`。它启动 `prisoner.exe --body`，创建标志是 4，也就是先挂起子进程。接着在子进程里申请一块可读写私有内存，把 48 字节数据写进去，再恢复线程。写入的数据来自 `0x14001B350` 起的三个 16\-byte 块。

继续看 prisoner，搜 `The body remembers the King.`，能定位 main `0x1400016A0`。不带参数会直接返回，带参数才会读输入。后面用 VirtualQuery 遍历进程地址空间，挑选已提交、私有、PAGE\_READWRITE 且长度至少 48 的区域，和父进程刚才申请的区域正好对应。找到后，连续三次调用 `sub_140001000`，每次解密 16 字节。

解密函数按四个小端 DWORD 处理。key 显示成 `DeadCell-King`，但函数实际取了 16 字节，零结束符和后面的 `17 29` 也参与计算。seed 为 `0x43454C4C`。

先把四个 key 字与 seed 以及 ASCII 的 K、I、N、G 分别异或，再扩展成 32 个轮密钥。后续每个轮密钥由前三个轮密钥循环左移 7 位，再异或 `0x1021*i` 和 `0x9E3779B9` 得到。

解密按 r 从 31 到 0，取 `i = r & 3`。将其余三个 state 字与本轮 key 异或后，逐 byte 做 `((29*x+99)&255) ^ rol8(x,1)`，重新拼成 DWORD。然后把它与自身右旋 5、13、21、29 位的结果以及 `19*r` 一起异或到 state\[i\]。

三组数据解完后还不是最终内容，调用方对前 39 字节又做了一次固定掩码异或。把这些立即数按 byte 顺序抄下来，与解密结果异或，就得到完整的命令。

最后的输入条件是长度 39，FNV\-1a32 为 `0x3823C792`。因此恢复完还可以照着这两个条件检查，避免把解密中间值当答案。

```Python
import struct
import sys
from pathlib import Path

BINARY = Path(sys.argv[1] if len(sys.argv) > 1 else 'kingdom.exe')
import pefile

_pe = pefile.PE(str(BINARY))

def mem(sample, va, size):
    return _pe.get_data(va - _pe.OPTIONAL_HEADER.ImageBase, size)

MASK = 0xffffffff
ADVANCED = False

def rol(x, n, bits=32):
    n %= bits
    mask = (1 << bits) - 1
    return ((x << n) | ((x & mask) >> ((bits-n) % bits))) & mask

def fnv(data):
    s=0x811c9dc5
    for c in data: s=((s^c)*16777619)&MASK
    return s

def decrypt(block, key, seed):
    keys=[x^seed^c for x,c in zip(struct.unpack("<4I",key),b"KING")]
    for i in range(4,32):
        keys.append((rol(keys[i-3]^keys[i-2]^keys[i-1],7)^4129*i^0x9e3779b9)&MASK)
    v=list(struct.unpack("<4I",block))
    for r in range(31,-1,-1):
        i=r&3; x=keys[r]
        for j in range(4):
            if j!=i: x^=v[j]
        t=sum(((((29*((x>>(8*j))&255)+99)&255)^rol((x>>(8*j))&255,1,8))<<(8*j)) for j in range(4))
        v[i]=(v[i]^t^rol(t,-5)^rol(t,-13)^rol(t,-21)^rol(t,-29)^(19*r))&MASK
    return struct.pack("<4I",*v)

def solve(advanced=False):
    ct=mem("king_advanced",0x14001a3a0,48) if advanced else mem("kingdom",0x14001b350,48)
    # The binary consumes 16 bytes, including bytes following the string terminator.
    key=bytes.fromhex("4465616443656c6c2d4b696e67001729")
    plain=b"".join(decrypt(ct[i:i+16],key,0x43454c4c) for i in range(0,48,16))
    mask=bytes.fromhex("2154356be55714b4b9ecad834dff6c2c1104453bd587c484e99cfd53bd2f5c7c413495cb05b7b4")
    flag=bytes(a^b for a,b in zip(plain,mask))
    assert len(flag)==39 and fnv(flag)==0x3823c792
    print(flag.decode("ascii"))
    return flag

solve(ADVANCED)
```

flag：`syc{4he_saviour?f0get_but_4he_1mmortal}`

<a id="week-4"></a>

## WEEK4

<a id="challenge-71"></a>

### Guertena Gallery

附件是 Linux ELF 和 `rose_seal.bin`。先运行一下，程序让输入 32 位十六进制 ritual。放进 IDA，搜 `ritual:` 或者 `rose_seal.bin`，交叉引用进 main `0x13A0`。

输入每两个十六进制字符解析成一个 byte，总共 16 字节。接着读取 seal，并拿输入做一轮置换、加法、循环移位和异或。置换表在 `0x30A0`，每一位都可以反过来算，所以先恢复 ritual：`dcb6f7e8e86e95c9436597294b52f384`。

继续向下看，main 创建了三个线程，后面反复调用 pthread\_kill，线程内部用 sigwaitinfo 收信号。这三个线程分别对应 Ib、Garry、Mary，不能只看一份线程数据。

先整理结构。线程状态起始于 `0x5220`，每组 24 字节，依次是 role、16 字节数组和 tag。ritual 在 `0x5160`，事件环在 `0x50E0`。`0x1E90` 是反复用到的 byte hash，`0x2210` 是 worker，`0x20B0` 是时间检查。

worker 的三条分支由 SIGRTMIN、SIGRTMIN\+1、SIGRTMIN\+2 区分。第一条从前往后更新数组，第二条从后往前，第三条按跳跃下标遍历。第二条会读到同一个数组里已经更新的内容，所以一定要保留执行顺序，不能把 16 个位置同时计算。

main 每次只给一个线程发信号，等待它确认后才进入下一轮。这意味着虽然程序用了多线程，状态变化仍可以按确定顺序离线模拟。event 算出来是 0 到 3，但 3 和 2 走同一条信号分支；这里别多模拟一个不存在的第四分支。

48 次处理结束后，三个线程的数组、tag 和事件环一起生成 32 字节 key。F5 在 `0x18BB` 附近会出现几个看起来没初始化的变量，回汇编看调用返回寄存器即可：这些值实际上是三个数组的 hash 与对应 tag 异或，不是真未初始化。

最后得到的 key 是 `af6ef3ab7d3df964d6e907e310b4b6b892cf2d4807cedbd99c70669da7d25fdc`，与固定 40\-byte 密文一起算出的最终校验值为 `0xAD707ED4`。这也能用来检查前面的线程调度有没有还原错。

再看 `0x1EF0`，里面有一段 XXTEA 形状的循环，但外面包着 `if (!getpid())`，正常执行到不了。所以不能把这段直接当成程序实际解密并输出 flag 的路径。它提供了分组算法的线索，真正用到的 key 仍要从刚才三线程流程里算出来。

取 key 的前后两半，按大端 DWORD 配对异或，再混入常量，得到四个分组密钥 `45F7B1B5 EDF265FD 6356303F B5A38171`。固定密文在 `0x30C0`，十个 DWORD 按小端读入。sum 从 `0x446A1600` 开始，每个 sum 做 32 次逆向扫描，之后减 `0x0F462900`，到 `0xD97EF700` 停止。

最后输出时把每个明文字按大端拼回去，否则会看到每四个字符反过来的文本。完整的 ritual、线程调度、key 派生和分组还原脚本都放在末尾。

```Python
import struct
import sys
from pathlib import Path

BINARY = Path(sys.argv[1] if len(sys.argv) > 1 else 'main')
import io
from elftools.elf.elffile import ELFFile

_data = BINARY.read_bytes()
_elf = ELFFile(io.BytesIO(_data))

def mem(sample, va, size):
    for segment in _elf.iter_segments():
        if (segment["p_type"] == "PT_LOAD"
                and segment["p_vaddr"] <= va
                and va + size <= segment["p_vaddr"] + segment["p_filesz"]):
            offset = segment["p_offset"] + va - segment["p_vaddr"]
            return _data[offset:offset + size]
    raise ValueError(f"Address is not backed by file data: {va:#x}")

M = 0xffffffff

def rol(x, n, bits=32):
    n %= bits
    mask = (1 << bits) - 1
    return ((x << n) | ((x & mask) >> ((bits-n) % bits))) & mask

def mix(x):
    x&=M; x=((x^(x>>16))*0x7feb352d)&M
    x=((x^(x>>15))*0x846ca68b)&M
    return x^(x>>16)

def h(data):
    s=0x9e3779b9
    for i,c in enumerate(data): s=mix(rol(((s^(c<<(8*(i&3))))+i+0x85ebca6b)&M,7))
    return s

def solve():
    seal=Path("rose_seal.bin").read_bytes()
    perm=mem("gallery",0x30a0,16)
    ritual=bytearray(16)
    for i,c in enumerate(seal): ritual[perm[i]]=(rol(c^((0xa7+41*i)&255),-(1+3*i),8)-(57+29*i))&255
    print("ritual",ritual.hex())
    states=[]
    for r in range(3):
        b=bytearray(ritual[(3*r+i)&15] ^ rol(ritual[(r+5*i)&15],(r+i)&7,8) ^ ((65+23*r+11*i)&255) for i in range(16))
        tag=mix(h(b)^(ritual[r]<<24)^(ritual[15-r]<<8)^(38177486*r+324508639))
        states.append([b,tag])
    schedule=[]; ring=[0]*32
    s=mix(h(ritual)^0x31415926)
    role=(rol(s,7)^s^ritual[5])%3
    for t in range(48):
        b,tag=states[role]
        event=(t^h(b)^tag^s)&3
        event=min(event,2)
        schedule.append([t,role,event])
        if event==0:
            q=tag^0xa5a5a5a5
            for i in range(16):
                old=b[i];q=mix(q^(old^ritual[(role+1+i)&15]))
                b[i]=rol((q+old)&255,(role+i)&7,8)^ritual[(3+7*i)&15]^((93+9*i)&255)
            tag=mix(h(b)^q)
        elif event==1:
            q=tag^0x3c6ef372
            for i in range(15,-1,-1):
                old=b[i];r=ritual[(role+15-i)&15];v=b[(role+5+i)&15]
                q=mix(q+(r<<16)+v+(old<<8))
                b[i]=(rol(((q>>(8*(i&3)))^r^old^v)&255,(role+3)&7,8)+200-11*(15-i))&255
            tag=mix((h(b)+q)&M)
        else:
            q=tag^0x6d2b79f5
            for i in range(16):
                pos=(7*role+3+5*i)&15;old=b[pos];r=ritual[(9+3*i)&15]
                q=mix(q^r^(old<<(8*(i&3))))
                b[pos]=(((old+rol(q&255,(i+2)&7,8))&255)^((145+13*i)&255))
            tag=mix(h(b)^q^0x4d415259)
        states[role]=[b,tag]
        token=mix(h(b)^(34+event)^((0x45d9f3b*t)&M)^tag)
        ring[t&31]^=token
        s=mix(token^s^((0x9e3779b9*role)&M))
        if t<47:
            nxt=(rol(s,7)^s^ritual[(3*(t+1)+5)&15])%3
            if nxt==role:nxt=(role+((s>>11)&1)+1)%3
            role=nxt
    hashes=[h(b)^tag for b,tag in states]
    d=h(struct.pack("<32I",*ring));a,b,c=hashes
    key=bytearray()
    for i in range(32):
        a=mix(a^i^d);b=mix(b^(17*i)^rol(d,7));c=mix(c^(29*i)^rol(d,13))
        key.append(((c>>((8*i+16)&24))^(a>>(8*(i&3)))^states[i%3][0][i&15]^((49+17*i)&255)^rol(states[(i+1)%3][0][(5*i+3)&15],i&7,8)^(b>>(8*((i+1)&3))))&255)
    ct=mem("gallery",0x30c0,40)
    checksum=mix(h(ct)^h(key)^0xc7a4e9f1)
    assert checksum == 0xad707ed4, "Signal schedule or key derivation does not match the binary"
    k=[mix(int.from_bytes(key[4*i:4*i+4],"big")^int.from_bytes(key[16+4*i:20+4*i],"big")^(109+305*i)) for i in range(4)]
    v=list(struct.unpack("<10I",ct));s=1147803136;y=v[0]
    sums=[]
    while s!=((-645990656)&M):
        sums.append(s)
        for _ in range(32):
            for p in range(9,0,-1):
                z=v[p-1]
                mx=(((s^y)+(k[p&3]^z)) ^ (((z<<4)^(y>>3))+((y<<2)^(z>>5))))&M
                v[p]=(v[p]-mx)&M;y=v[p]
            z=v[9]
            mx=(((s^y)+(k[0]^z)) ^ (((z<<4)^(y>>3))+((y<<2)^(z>>5))))&M
            v[0]=(v[0]-mx)&M;y=v[0]
        s=(s-256256256)&M
    plain=struct.pack(">10I",*v)
    check=v[:]
    for s in reversed(sums):
        for _ in range(32):
            for p in range(10):
                y=check[(p+1)%10];z=check[(p-1)%10]
                mx=(((s^y)+(k[p&3]^z)) ^ (((z<<4)^(y>>3))+((y<<2)^(z>>5))))&M
                check[p]=(check[p]+mx)&M
    assert struct.pack("<10I",*check)==ct, "Ciphertext round trip failed"
    print(plain.decode("ascii"))
    return ritual,key,plain

solve()
```

flag：`syc{c7n_t4ey_f1ee_t6e_g4ertena_g2l1ery?}`

<a id="challenge-88"></a>

### Breaking Back

#### 0x01

附件 `breaking_back.apk` 包含 `arm64-v8a` 与 `x86_64` 原生库。界面输入 27 字节正文，程序会自动包成 32 字节的 `SYC{...}` 参与校验。

用 JADX 跟 `Verifier.verify()`，它不是线性调用 A→E，而是创建 `SessionReducer` 跑 suspend 事件循环，从 `NativeEventInbox` 读取 JNI 异步回调 `(session, epoch, task, result)`。

JNI 任务会乱序完成，但 Kotlin 层用 `session` 隔离请求、用 `epoch` 分阶段，并按 `task_id` 填到固定槽位，只有凑齐 `fullMask` 才会按规范顺序推进状态：

```Plain Text
S0 ──► [A(0x31), B(0x57)] ──(按 A→B 归约)──► S1
   ──► [C(0xa4)]          ──(归约)─────────► S2
   ──► [D(0xc2), E(0xe9)] ──(按 D→E 归约)──► S3 ──► 派生轮密钥 ──► 逆 ARX
```

#### 0x02

状态固定 32 字节。每个阶段的并发任务都使用进入该阶段时的状态快照 `S`，先按以下规则生成 `payload`：

```Python
P[i] = rol8(S[(7 * i + t) & 31] ^ ((t + 0x29 * e + 0x13 * i) & 0xFF), (i + e) & 7)
```

native handler 按 `[0x31, 0x57, 0xa4, 0xc2, 0xe9]` 映射到 `lane = 0..4`，各配一组 32 字节任务常量，逐字节产出 `result`：

```Python
pi = (9 * c + 3 * lane + epoch) & 31
si = (31 - c + 3 * lane) & 31
ti = (5 * c + epoch) & 31
v = (P[pi] + S[si] + task_const[lane][c]) & 0xFF
result[c] = rol8(v, task_id + epoch + c) ^ S[ti]
```

本阶段任务收齐后，按规范顺序依次调用 `advance` **原地**更新状态（注意 `left` 读的是正在更新的 `output`）：

```Python
left = output[(i + 11 + (task_id & 7)) & 31]
right = result[(5 * i + 3 * epoch) & 31]
salt = (task_id + 0x3D * i + 0x57 * epoch) & 0xFF
output[i] = rol8(left ^ right ^ salt, task_id ^ i ^ epoch)
```

三阶段推演出的状态值：

```Plain Text
S0 = 4f7dd8b1f26cdf0c689072cdbcac5126cd7de7db66079a640fd63ae2b2da07be
S1 = 3bb3e7b1052a894b9b3c4416b984bb3bc689ac343b3fdae2e106a77622fb543a
S2 = aae3fd30cb009df9994723e94de54ec67d7320db7d2b2de137f2d0e1ce454e0e
S3 = 60c5368a974e0e495521b99ddf962f51e789dd2f2bb30ae798c7733dd585b438
```

#### 0x03

把 `S3` 按小端拆成 4 个 `uint64`（`w0..w3`），取 `k0 = w0 ^ w2`、`l0 = w1 ^ w3`，按 SPECK 风格展开 8 个轮密钥：

```Python
keys[0] = k0
for i in range(7):
    left = ((ror64(left, 8) + keys[i]) & MASK64) ^ i
    keys[i + 1] = rol64(keys[i], 3) ^ left
```

32 字节目标密文分两组独立 16 字节块：

```Plain Text
09b83c79724affcd675b68dcfa4728a0
d5edae5fb3e8d8692dd8f7d1961acc73
```

每块拆成小端 `(x, y)`，正向 8 轮 ARX 与逆轮分别为：

```Python
*# 正向*
x1 = ((ror64(x, 8) + y) & MASK64) ^ k
y1 = rol64(y, 3) ^ x1

*# 逆向*
y = ror64(y1 ^ x1, 3)
x = rol64(((x1 ^ k) - y) & MASK64, 8)
```

#### 0x04

```Python
import struct

MASK64 = (1 << 64) - 1
TASKS = ((0x31, 0x57), (0xA4,), (0xC2, 0xE9))
TASK_INDEX = {t: i for i, t in enumerate((0x31, 0x57, 0xA4, 0xC2, 0xE9))}

S0 = bytes.fromhex("4f7dd8b1f26cdf0c689072cdbcac5126cd7de7db66079a640fd63ae2b2da07be")
TASK_CONSTS = [
    bytes.fromhex("d93e3469e023e06035ea7eca8f3a0d815511516ab166fd7df8ea5bd42e982fd5"),
    bytes.fromhex("3384de0d1173d52c0f74bff0927aa569876d1c991157196cacccef14ffbe14fd"),
    bytes.fromhex("181fe97252efdaad7ee9a4074d084900fa4df64f034c1bf8371ea7448ded34db"),
    bytes.fromhex("7a6d092ee410364267d55d07428f803fd4f20aaa646faada8d4be177dd9b04c8"),
    bytes.fromhex("0a07156dc2d04cff8edfdd4643ade1cda12c43f7738d341bf07e1273263fefbc"),
]
TARGET = bytes.fromhex(
    "09b83c79724affcd675b68dcfa4728a0d5edae5fb3e8d8692dd8f7d1961acc73"
)


def rol8(v, c):
    c &= 7
    v &= 0xFFreturn ((v << c) | (v >> (8 - c))) & 0xFFdef rol64(v, c):
    c &= 63return ((v << c) | (v >> (64 - c))) & MASK64


def ror64(v, c):
    c &= 63return ((v >> c) | (v << (64 - c))) & MASK64


def payload_for(state, epoch, tid):
    return bytes(
        rol8(state[(7 * i + tid) & 31] ^ ((tid + 0x29 * epoch + 0x13 * i) & 0xFF), (i + epoch) & 7)
        for i in range(32)
    )


def run_handler(state, epoch, tid, payload):
    lane = TASK_INDEX[tid]
    out = bytearray(32)
    for c in range(32):
        pi = (9 * c + 3 * lane + epoch) & 31
        si = (31 - c + 3 * lane) & 31
        ti = (5 * c + epoch) & 31
        v = (payload[pi] + state[si] + TASK_CONSTS[lane][c]) & 0xFF
        out[c] = rol8(v, tid + epoch + c) ^ state[ti]
    return bytes(out)


def advance(state, result, tid, epoch):
    out = bytearray(state)
    for i in range(32):
        left = out[(i + 11 + (tid & 7)) & 31]
        right = result[(5 * i + 3 * epoch) & 31]
        salt = (tid + 0x3D * i + 0x57 * epoch) & 0xFF
        out[i] = rol8(left ^ right ^ salt, tid ^ i ^ epoch)
    return bytes(out)


def derive_keys(state):
    w0, w1, w2, w3 = struct.unpack("<4Q", state)
    keys = [w0 ^ w2]
    left = w1 ^ w3
    for i in range(7):
        left = ((ror64(left, 8) + keys[i]) & MASK64) ^ i
        keys.append(rol64(keys[i], 3) ^ left)
    return keys


def decrypt_block(block, keys):
    x, y = struct.unpack("<2Q", block)
    for k in reversed(keys):
        y = ror64(y ^ x, 3)
        x = rol64(((x ^ k) - y) & MASK64, 8)
    return struct.pack("<2Q", x, y)


state = S0
for epoch, tasks in enumerate(TASKS):
    results = [run_handler(state, epoch, t, payload_for(state, epoch, t)) for t in tasks]
    for t, r in zip(tasks, results):
        state = advance(state, r, t, epoch)

keys = derive_keys(state)
flag = decrypt_block(TARGET[:16], keys) + decrypt_block(TARGET[16:], keys)
print(flag.decode())
```

#### 动态解

状态机的推演过程不依赖用户输入，随便输入 27 位字符也会驱动到末尾密钥派生。在真机或模拟器上可以直接 Frida Hook `ReducerMath.deriveMaterial()` 截出 8 个轮密钥，配合 `TargetData.decode()` 的目标密文直接逆 ARX，能绕过前面整套异步状态机分析。

其实本来还做了动态附件，可惜平台不支持半动态flag又太想保留Heisenberg，就放弃了。

#### 0x05

flag：`SYC{Heisenberg_F9452C3C14C92F8B}`

<a id="challenge-94"></a>

### 告白发生在异常之后

先读题目“告白发生在异常之后”大概就能猜到是用异常处理藏了控制流。把 challenge\.exe 拖进 IDA 之后，会发现一个很明显的现象：左下角的自动分析一直在疯狂跑，半天出不来 finish，点进校验函数 sub\_1400010C0（RVA 0x10C0）一看，里面只能看到三个 throw（PrepareAES、EncryptInput、CompareCipher），对应的处理块根本没恢复出来：

![ida\-before\-undefine\.png](assets/ida-before-undefine.png)

这里其实是这题专门设计的一个知识点：**IDA 对 64 位的 C\+\+ 异常（EH4）其实是可以自动分析并直接恢复 try/catch 执行流的\( 32 位的不行\)**。为了不让 IDA 一打开就把 64 位异常直接白给出来，程序在 ANTICODE 段塞了一大段约 2MB 的重复垃圾代码，故意把 IDA 的自动分析拖死在那里，让它一直跑不到分析异常元数据那一步。

所以这题主要有两种做法：

**1\. 预期解法：把垃圾代码 U 掉让 IDA 完成异常分析\(或者\)**

直接跳到 ANTICODE 段那片一直在被反复分析的垃圾代码，选中按 **U**（Undefine）取消定义，别让 IDA 继续死磕它。

等 IDA 跑完自动分析（出现 finish）并完成 64 位 EH4 异常处理识别后，再回去看 sub\_1400010C0 按 F5，就能直接看到完整的 try/catch 状态机和三个处理块：

![ida\-after\-undefine\-try\-catch\.png](assets/ida-after-undefine-try-catch.png)

- **PrepareAES（RVA 0x2610）**：准备密钥并初始化 BCrypt AES\-CBC；

- **EncryptInput（RVA 0x282B）**：准备 IV 并用 BCryptEncrypt（PKCS\#7 填充）加密输入；

- **CompareCipher（RVA 0x296D）**：和 RVA 0x20E390 处的 32 字节密文 memcmp。

（如果个别 IDA 版本或配置下取消定义并重分析后仍只显示 throw，直接用下面的方法 2 顺着异常表跳过去就行。）

**2\. 手动顺着 EH4 异常表硬找**

如果不想等 IDA 自动恢复，也可以直接顺着 \.pdata（0x211018）手动把三个 catch 扒出来：

![ida\-exception\-table\.png](assets/ida-exception-table.png)

顺着 stru\_14020EAE8 \-\> FuncInfo4（0x20EB00）\-\> TryBlockMap4 \-\> HandlerMap4，一样能直接拿到上面三个 catch 的入口 RVA（0x2610、0x282B、0x296D），按 G 跳过去看就行。

拿到执行流之后，具体逻辑就非常简单了。先看 PrepareAES 对应的处理块 sub\_140002610（RVA 0x2610）的反编译：

![ida\-eh4\-prepare\-aes\.png](assets/ida-eh4-prepare-aes.png)

先拷贝初始密钥 "geek2026great\!\!\!"，再调 sub\_140003000\(buf, 0\)，然后设置 AES 和 ChainingModeCBC。EncryptInput（0x282B）也是一样的套路，拷贝初始 IV "SycloverGeek2026"，调 sub\_140003000\(buf, 1\)。

至于 RVA 0x1300 的恒真跳转花指令和 ANTICODE 那片垃圾代码都不用管，sub\_140003000 自己直接用 call/pop 跳过整片诱饵，按第二参数 0 / 1 分别跳到了 0x14020DD30 和 0x14020DD53：

![ida\-key\-iv\-xor\-masks\.png](assets/ida-key-iv-xor-masks.png)

一眼就能看出就是各做两组 64 位 XOR：

- Key 异或后是 **CxxEHFlow2026\!\!\!**

- IV 异或后是 **IDA94UnwindMask\!**

最后拿 RVA 0x20E390 的 32 字节密文直接 AES\-128\-CBC 解密即可：

```Python
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

key_init = b"geek2026great!!!"
key_mask = (0x595E767A2E1D1D24).to_bytes(8, "little") + (0x0000004253554010).to_bytes(8, "little")
key = bytes(a ^ b for a, b in zip(key_init, key_mask))

iv_init = b"SycloverGeek2026"
iv_mask = (0x050B235B55223D1A).to_bytes(8, "little") + (0x1759435326010B2E).to_bytes(8, "little")
iv = bytes(a ^ b for a, b in zip(iv_init, iv_mask))

ct = bytes.fromhex(
    "f4e6e5ca41c849ce564b2d6b78876bd1"
    "66210e892649adcf225ea96268d1f0af"
)

flag = unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(ct), 16).decode("ascii")
print("flag:", flag)
```

运行脚本可以得到 SYC\{unw1nd\_th3\_h1dd3n\_p4th\}。

<a id="challenge-95"></a>

### 三叶草少女的封存画册

先看附件给了 PakUnpacker\.exe 和 flag\.png\.pak，跑一下发现程序只带 \-\-encrypt 加密功能，没有解密。所以这题的思路很直接：把里面的 key 和加密逻辑逆出来，自己写个脚本把 flag\.png\.pak 解密还原成图片即可。

把程序拖进 IDA，从 main 往里看，在调 PakUnpacker\_KeyReady 之前，程序从一个全局对象偏移 0x48 处取出一个回调函数指针直接调用，用来生成 32 字节的 key。

对这个全局对象按 X 查交叉引用，就能摸到给它赋回调指针的初始化函数；再对这个初始化函数往上追一层交叉引用，就能直接定位到 **\.CRT$XCU 节**（CRT 全局初始化表，程序在进 main 之前就会按顺序先跑一遍）。

在 \.CRT$XCU 里可以看到 3 个入口：

- 第一个是单纯的调试器拦截（查 IsDebuggerPresent、CheckRemoteDebuggerPresent、PEB 和 DebugPort，命中直接断下退出）；

- 第二个进到环境检查（查 PEB、NtGlobalFlag、进程堆标志，顺带扫了一圈模块和环境变量防 Frida），正常分支解出**第一段** 8 字节 key；

- 第三个就是刚才追到的回调注册函数：它除了把真正拼 key 的回调函数挂到全局对象上，还把另外 3 个检测函数的地址做异或编码塞进了一张延迟表，同时把 4 段 key 的写入地址也异或编码存了起来。

![ida\-register\-key\-callback\.png](assets/ida-register-key-callback.png)

等 main 真正调到那个回调时，它会先把延迟表里的 3 个函数依次解码跑一遍，再把四段 8 字节拼成 32 字节 key（或者更省事一点：只要顺着任意一段找到那个公共的 8 字节解码函数，直接对它按 X 查交叉引用，就能把全部 4 处反调试和对应的 4 组编码数据一网打尽）：

**1\. 第一段（\.CRT$XCU 环境检查）：PEB、堆标志 \+ 反 Frida。**

**2\. 第二段（延迟表第 1 项）：调 NtQueryInformationProcess 查 ProcessDebugPort（信息类 7），同时调 InspectQueryEntry 检查查询例程入口，把检测结果传给解码函数。**

![ida\-key\-stage\.png](assets/ida-key-stage.png)

**3\. 第三段（延迟表第 2 项）：注册 VEH 触发断点异常的 VEH / SEH 异常探针。**

**4\. 第四段（延迟表第 3 项）：RDTSC 计时探针加花指令。**

这里反调试原理不多解释，直接按正常分支把四段解码逻辑静态逆出来（或者过掉反调试在 PakUnpacker\_KeyReady 处直接 dump），拼出来的 32 字节 key 是：

```Plain Text
840696A89596F4442A540069686753219CB1498BD2FC372585853D7428B11EBA
```

拿到 key 之后直接套标准 AES\-256\-ECB 去解会发现解出来的不是 PNG，说明算法动过手脚。回去看加密函数，S 盒、ShiftRows、MixColumns 全是标准的，唯独密钥扩展和轮密钥加各多传了一个字节，往上追来源就到了 sub\_140002A80：

![ida\-aes\-tweaks\.png](assets/ida-aes-tweaks.png)

这里一眼能看出埋了个暗桩：读 0x7FFE02D4（用户态共享页的调试标志）和查 ProcessDebugFlags（0x1F）。正常跑的时候拿到的是 **0xA6** 和 **0x3D**，一旦被调试就会切成 0xF1 和 0xAC。具体改动就两处：

- 密钥扩展里每 32 字节异或 Rcon 的时候多异或一个 0xA6；

- 轮密钥加里每个字节多异或一个 0x3D。

剩下的直接按正常分支的参数写个离线 AES\-256\-ECB 解密脚本，去一下 PKCS\#7 padding 即可：

```Python
SBOX = bytes.fromhex(
    "637c777bf26b6fc53001672bfed7ab76ca82c97dfa5947f0add4a2af9ca472c0"
    "b7fd9326363ff7cc34a5e5f171d8311504c723c31896059a071280e2eb27b275"
    "09832c1a1b6e5aa0523bd6b329e32f8453d100ed20fcb15b6acbbe394a4c58cf"
    "d0efaafb434d338545f9027f503c9fa851a3408f929d38f5bcb6da2110fff3d2"
    "cd0c13ec5f974417c4a77e3d645d197360814fdc222a908846eeb814de5e0bdb"
    "e0323a0a4906245cc2d3ac629195e479e7c8376d8dd54ea96c56f4ea657aae08"
    "ba78252e1ca6b4c6e8dd741f4bbd8b8a703eb5664803f60e613557b986c11d9e"
    "e1f8981169d98e949b1e87e9ce5528df8ca1890dbfe6426841992d0fb054bb16"
)
INV_SBOX = bytes(SBOX.index(i) for i in range(256))
RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D]


def gmul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


MUL = {b: bytes(gmul(a, b) for a in range(256)) for b in (9, 0xB, 0xD, 0xE)}


def expand_key(key: bytes, schedule_tweak: int = 0xA6) -> bytes:
    w = bytearray(key)
    rcon_idx = 0
    while len(w) < 240:
        t = list(w[-4:])
        if len(w) % 32 == 0:
            t = [SBOX[t[1]], SBOX[t[2]], SBOX[t[3]], SBOX[t[0]]]
            t[0] ^= RCON[rcon_idx] ^ schedule_tweak
            rcon_idx += 1
        elif len(w) % 32 == 16:
            t = [SBOX[b] for b in t]
        for b in t:
            w.append(w[-32] ^ b)
    return bytes(w)


def inv_shift_rows(b: list[int]) -> list[int]:
    b[1], b[5], b[9], b[13] = b[13], b[1], b[5], b[9]
    b[2], b[6], b[10], b[14] = b[10], b[14], b[2], b[6]
    b[3], b[7], b[11], b[15] = b[7], b[11], b[15], b[3]
    return b


def inv_mix_columns(b: list[int]) -> list[int]:
    out = [0] * 16
    t9, tb, td, te = MUL[9], MUL[0xB], MUL[0xD], MUL[0xE]
    for c in range(4):
        i = c * 4
        a0, a1, a2, a3 = b[i : i + 4]
        out[i] = te[a0] ^ tb[a1] ^ td[a2] ^ t9[a3]
        out[i + 1] = t9[a0] ^ te[a1] ^ tb[a2] ^ td[a3]
        out[i + 2] = td[a0] ^ t9[a1] ^ te[a2] ^ tb[a3]
        out[i + 3] = tb[a0] ^ td[a1] ^ t9[a2] ^ te[a3]
    return out


def decrypt_block(block: bytes, rk: bytes, round_tweak: int = 0x3D) -> bytes:
    state = [block[i] ^ rk[14 * 16 + i] ^ round_tweak for i in range(16)]
    for rnd in range(13, 0, -1):
        state = inv_shift_rows(state)
        state = [INV_SBOX[x] for x in state]
        state = [state[i] ^ rk[rnd * 16 + i] ^ round_tweak for i in range(16)]
        state = inv_mix_columns(state)
    state = inv_shift_rows(state)
    state = [INV_SBOX[x] for x in state]
    state = [state[i] ^ rk[i] ^ round_tweak for i in range(16)]
    return bytes(state)


key = bytes.fromhex("840696A89596F4442A540069686753219CB1498BD2FC372585853D7428B11EBA")
rk = expand_key(key)

with open("flag.png.pak", "rb") as f:
    cipher = f.read()

plain = bytearray()
for i in range(0, len(cipher), 16):
    plain.extend(decrypt_block(cipher[i : i + 16], rk))

pad = plain[-1]
plain = bytes(plain[:-pad])
assert plain[:8] == b"\x89PNG\r\n\x1a\n"

with open("flag.png", "wb") as f:
    f.write(plain)
```

运行脚本解出 flag\.png，打开看画板就是 flag：SYC\{R4k\_UNP4CK3R\_m4sT3r\}。

![recovered\-album\.png](assets/recovered-album.png)

<a id="challenge-98"></a>

### 终末少女

这是 Unity Mono 程序。先在 `Assembly-CSharp.dll` 的 IL 中跟 `FsxGame.Choose`：选择项的 `Flag` 以 `fragment:` 开头时，游戏取冒号后的名字交给 `NativeFlagCipher.Generate`，并把结果放进 `_cipherFragments`。`Generate` 的三个分支分别调用 `qx_d1`、`qx_d2`，以及先初始化再调用 `qx_d3`。因此 managed 层负责按剧情选择触发 native cipher，真正的状态和变换都在 `HarmonyAudio.dll`。

在 IDA 中从导出表进入 `qx_f0`、`qx_d1`、`qx_d2`、`qx_d3`。`qx_f0` 不是简单置一个 ready 标记：它从当前进程映像起始处按 17 字节步长读取至 `0x400`，以 `0x13579BDF` 为初值滚动计算 32 位指纹。每步先令 `x = h XOR image[i]`，再令 `h = ROR32(x, 27) + i - 0x61C88647`。随后用这个 h 经多轮常量异或、加法和循环右移导出第二个状态值；当两个状态的低 12 位碰撞时初始化失败，否则把 `dword_180028C40` 设为 7 并保存状态。`qx_d3` 以 `(dword_180028C40 & 7) == 7` 为门条件，所以初始化前调用它会走静态诱饵路径。

共享上下文由 `sub_180007440` 延迟构造，起点是 `base+0x28000`，由四个连续的 MSVC x64 `std::string` 组成，每个对象 32 字节。`sub_18000A730` 先把四段十六进制常量转成字节，再逐字节执行 `b[i] ^= (13*i+90) & 0xff`。第二、第三、第四段分别再按 `(5*i+3)%n`、`(4*i+2)%n`、`(7*i+1)%n` 的下标顺序重排；随后上下文构造继续利用初始化状态和这些材料生成运行时字符串。关键点是这一步产生四个不同用途的状态字符串，不能把十六进制常量直接当成最终 flag 片段。

三个导出函数取上下文中的不同字符串，并调用不同的变换器。`qx_d1` 取第二个对象（`v0+4`，即偏移 `0x20`），送入 `sub_180002430`；该变换器在门状态有效时按 ChaCha 常量族初始化 16 个 32 位字，执行 ARX 轮混合，再将结果编码为十六进制文本。`qx_d2` 取第三个对象（`v0+8`，偏移 `0x40`），送入 `sub_180006820`；它使用由 `sub_1800073C0` 构造的查找表和分组状态逐轮替换、混合后同样输出十六进制文本。`qx_d3` 的门打开时通过 `sub_180004190` 基于运行时上下文生成 C 分支结果；门未打开时则将字符串 `spring_decoy_arc:` 后的十六进制数据解码并与同一字节掩码异或，产出诱饵。故 `qx_d3` 初始化前的返回值不能用于拼 flag。

这些导出函数的返回值是各分支的显示/剧情密文，不是直接可拼接的明文。要复现玩家实际拿到的 flag，继续看共享上下文中四个 `std::string` 的来源和布局：对象偏移 `0x10` 是长度，`0x18` 是容量；容量大于 15 时首 QWORD 是堆指针，否则字符串内联保存。第一个对象是假flag诱饵，其后三个对象是分段保存的真实 flag。按 `qx_d1`、`qx_d2`、`qx_d3`（此时仍锁定）、`qx_f0`、`qx_d3` 的顺序执行后，读 `base+0x28020`、`base+0x28040`、`base+0x28060` 的真实字节，依次为 `SYC{w3_`、`need_1_ti`、`me_to_sle3p}`，拼成 `SYC{w3_need_1_time_to_sle3p}`。

实际分析时可在 x64 Python 进程中加载 DLL，并在首次导出调用前附加 IDA；在 `base+0xC180` 下断点，跟进 `sub_180007440` 与 `sub_18000A730`，再检查四个 32 字节字符串对象。末尾的 EXP 按剧情顺序调用导出并解析 `std::string` 的 inline/heap 两种布局，最后拼接上下文片段。

```Python
import ctypes
import struct
from pathlib import Path

dll = ctypes.CDLL(str(Path("HarmonyAudio.dll").resolve()))

def exported(name):
    function = getattr(dll, name)
    function.restype = ctypes.c_char_p
    return function()

exported("qx_d1")
exported("qx_d2")
dll.qx_f0.restype = ctypes.c_int
if not dll.qx_f0():
    raise RuntimeError("Cipher context initialization failed")
exported("qx_d3")

def read_string(rva):
    address = dll._handle + rva
    raw = ctypes.string_at(address, 32)
    pointer, length, capacity = struct.unpack("<Q8xQQ", raw)
    if not (length <= capacity and length < 256):
        raise ValueError("Unexpected std::string layout")
    return ctypes.string_at(pointer if capacity > 15 else address, length)

fragments = [read_string(rva) for rva in (0x28020, 0x28040, 0x28060)]
print(b"".join(fragments).decode("ascii"))
```

flag：`SYC{w3_need_1_time_to_sle3p}`

