### 未尽之言

解压之后是一个\.zip文件，直接解压需要密码，将后缀改为\.png，然后查看属性的详细信息可以获得提示

```Plain Text
十三步，照镜子，穿过六十四格；余下的答案在蓝色月面的最浅一层。| =RrLG6W8fHrCzM1aDan4igad38D1jTQRoNN8eKV/bKbl
```

\|前对应了操作提示，\|后是密文

ROT13 → 反转 → Base64

```Python
ca85e8fc85ebf0001b1031b0d50f37aa7b6fe1a9d09f56663de52cf09e9361e1
```

密文长度 32 字节，正好是 AES 两个分组，说明还差一个密钥，操作提示还有一句没用到。

蓝色月面最浅一层，对应LSB隐写，蓝色通道，提取后可以得到

```Python
UWLSB|MODE=AES-256-CBC|PADDING=PKCS7|KEY=83b19244bd7fb7ef416417a240fa62833b80ec35d2c49ebd4882e0fddf33acd1|IV=7a41c3d95e286fb20c8d3186a529e407|END
```

```Python
from Crypto.Cipher import AES

key = bytes.fromhex("83b19244bd7fb7ef416417a240fa62833b80ec35d2c49ebd4882e0fddf33acd1")
iv  = bytes.fromhex("7a41c3d95e286fb20c8d3186a529e407")
ct  = bytes.fromhex("ca85e8fc85ebf0001b1031b0d50f37aa7b6fe1a9d09f56663de52cf09e9361e1")

pt = AES.new(key, AES.MODE_CBC, iv).decrypt(ct)
print(pt) 
print(pt[:-pt[-1]]) 
```

由此可以得到`InkBeneath_Moon_2026`，正是解压密码

后缀换回\.zip，输入密码，得到pdf，每段的末尾都有隐藏字符，拼接起来后解码即可获得flag

```Python
U1lDe1kwdV9GaW5EX1RoZV9zM0NyMzd9
->
SYC{Y0u_FinD_The_s3Cr37}
```

