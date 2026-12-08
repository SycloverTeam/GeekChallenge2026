先读题目就可以大概猜测和base64有关系，然后开环境nc交互一下

![1](images/1.jpg)

发现给的是加密后的flag。加密结合这个密文形式和题目基本确定是base64，然后看交互是输入一个字符串返回加密之后的结果。

可以先试着接一下发现不是标准的表，说明服务端的表是不标准的。

所以这题就是要通过构造输入来得到base64的实际表内容

具体原理不多解释。

这题有两种构造思路，一种是这题有两种构造思路：

1. **可见字符构造（可以直接nc交互）**
   Base64 每 3 字节编码成 4 个字符，其中第 4 个字符只取决于第 3 个字节的低 6 位。
   所以可以固定前两个字节为 `AA`，第 3 个字节依次填入低 6 位为 `0~63` 的可见字符（`@`~`~` 对应 `0~62`，`?` 对应 `63`），拼出 192 字节的全可见字符串

   ````
   AA@AAAAABAACAADAAEAAFAAGAAHAAIAAJAAKAALAAMAANAAOAAPAAQAARAASAATAAUAAVAAWAAXAAYAAZAA[AA\AA]AA^AA_AA`AAaAAbAAcAAdAAeAAfAAgAAhAAiAAjAAkAAlAAmAAnAAoAApAAqAArAAsAAtAAuAAvAAwAAxAAyAAzAA{AA|AA}AA~AA?
   ````

   发送给服务端

   ![2](images/2.jpg)

   把返回结果按 `out[3::4]`（每 4 个取第 4 个）切片，直接就能拼出完整的 64 位变表

   ````python
   import base64
   
   std_table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
   srv_out = "Qs5IQs5fQs5aQs5CQs5VQs55Qs5ZQs5TQs5zQs5qQs5gQs5YQs5RQs5hQs5BQs5WQs5QQs5xQs5dQs5XQs5sQs5mQs51Qs54Qs57Qs5bQs5nQs53Qs5wQs56Qs5vQs5EQs5KQs5yQs5PQs5OQs5lQs5LQs5+Qs5NQs5jQs5rQs50Qs5iQs52Qs5FQs5cQs5pQs5oQs5MQs5tQs5eQs58Qs5uQs5HQs5GQs59Qs5kQs5DQs5/Qs5SQs5AQs5JQsVU"
   custom_table = srv_out[3::4]
   print("变表:", custom_table)
   ````

   运行脚本可以得到IfaCV5ZTzqgYRhBWQxdXsm147bn3w6vEKyPOlL+Njr0i2FcpoMte8uHG9kD/SAJU

   然后就解密即可

   ![3](images/3.jpg)

2. **原始字节逆推构造（）**
   直接把标准 Base64 码表（`"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"`）做一次标准 Base64 解码，反推出 48 字节的原始数据（正好对应 `0~63` 共 64 个 6-bit 索引，且不含 `\r`/`\n` 不会截断输入）。通过脚本把这 48 字节发给服务端，返回的 64 个字符**直接就是完整的变表**。

   ````python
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
   ````

   
