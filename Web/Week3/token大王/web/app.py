import os
import re
import time
import json
import hmac
import base64
import queue
import hashlib
import secrets
import random
import threading
import urllib.request
import urllib.parse
from flask import Flask, request, render_template_string, make_response, redirect, Response
from flask_sock import Sock

app = Flask(__name__)
sock = Sock(app)

def load_flag():
    """容器每次重建都重新取一次 flag，支持平台给每个实例下发不同的值。"""
    val = os.getenv("FLAG", "").strip()
    if not val:
        for path in ("/flag", "/flag.txt", "/run/secrets/flag"):
            try:
                with open(path, encoding="utf-8") as fh:
                    val = fh.read().strip()
            except OSError:
                continue
            if val:
                break
    if val and not val.startswith("SYC{"):
        val = "SYC{%s}" % val
    return val or "SYC{test_flag_placeholder}"


FLAG = load_flag()
ADMIN_USER = "admin"
ADMIN_PASS = os.getenv("ADMIN_PASS", "admin_secret_pw")

# 兄弟子域 laoda.* 的后台管理员：每个容器开机随机一个 6 位数字密码，
# 泄漏在 admin 的聊天记录里。逐实例独立、不落盘。
LAODA_USER = "laoda"
LAODA_PASS = os.getenv("LAODA_PASS") or "%06d" % (secrets.randbelow(900000) + 100000)

# 只有本地调试才把 laoda 后台凭据打到日志。线上不设 LOCAL_DEBUG 就完全不落盘，
# 否则任何能看到容器日志的途径（docker logs / compose logs）都会直接泄密、绕过整条 CSWSH 链。
if os.getenv("LOCAL_DEBUG"):
    print("[laoda] backend user=%s pass=%s" % (LAODA_USER, LAODA_PASS), flush=True)

# 额度规则：免费账号每号 2000 token，Plus 每号 10000；每跟助手对话一次扣 100。
# 出 flag 的门槛是「同一把 api key」上累计消耗满 5,000,000——必须先把 500 个 Plus
# 反代（aggregate）成一把 5,000,000 的 agg-key，再把这把 key 消耗掉；多把 key 不累加。
FREE_QUOTA = 2_000
PLUS_QUOTA = 10_000
CHAT_COST = 100
TARGET_TOKENS = 5_000_000

# api key 注册表：key -> 剩余额度。额度挂在「当前使用的那把 key」上，对话/充值都
# 针对它。laoda 反代产出的 agg-* key 也登记在这里，所以把 /chat 的 key 换成
# agg-*，就能直接花它的额度。
KEYS = {}
KEY_INIT = {}   # key -> 初始额度，仅用于前端显示「已消耗」（不影响任何鉴权/额度逻辑）


def new_key(quota):
    k = "sk-" + secrets.token_hex(16)
    KEYS[k] = int(quota)
    KEY_INIT[k] = int(quota)
    return k


def _bump_drained(k):
    """把「同一把 key 的累计消耗」并入进度：取各 key 消耗的最大值，不跨 key 累加。
    一把 free key 最多贡献 2000、一把 Plus key 最多 10000；只有把 500 个 Plus
    聚合成的那把 5,000,000 的 agg-key 消耗满，才够得到 flag 门槛。"""
    used = KEY_INIT.get(k, 0) - KEYS.get(k, 0)
    if used > LAODA_STATE["drained"]:
        LAODA_STATE["drained"] = used


# 账号表：密码 / 角色 / 余额（单位：分）/ Plus / 额度 / 审核态。
# 角色、余额、额度都只存在服务端。普通会员一律走 /register 自助注册。
USERS = {
    ADMIN_USER: {"pw": ADMIN_PASS, "role": "root", "balance": 0,
                 "api_key": None, "plus": False, "plus_quota": 0,
                 "plus_applied": False, "aggregated": False},
}

ROLE_LABEL = {"root": "管理员", "user": "free"}

# 会话令牌的签名密钥。生产环境应由环境变量注入。
JWT_SECRET = os.getenv("JWT_SECRET", "secret")

# 服务端会话表：会话号 -> 用户名。身份只认这张表，令牌里的声明仅作展示。
SESSIONS = {}

# laoda.* 后台自己的会话表（与主站会话互不相通）
LAODA_SESSIONS = {}


def _b64e(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64d(txt):
    raw = txt.encode()
    return base64.urlsafe_b64decode(raw + b"=" * (-len(raw) % 4))


def jwt_encode(claims):
    head = _b64e(json.dumps({"alg": "HS256", "typ": "JWT", "kid": "default"},
                            separators=(",", ":")).encode())
    body = _b64e(json.dumps(claims, separators=(",", ":")).encode())
    msg = ("%s.%s" % (head, body)).encode()
    sig = hmac.new(JWT_SECRET.encode(), msg, hashlib.sha256).digest()
    return "%s.%s" % (msg.decode(), _b64e(sig))


def jwt_decode(token):
    try:
        head, body, sig = token.split(".")
        msg = ("%s.%s" % (head, body)).encode()
        want = hmac.new(JWT_SECRET.encode(), msg, hashlib.sha256).digest()
        if not hmac.compare_digest(want, _b64d(sig)):
            return None
        return json.loads(_b64d(body))
    except Exception:
        return None


def new_session(user):
    sid = secrets.token_hex(16)
    SESSIONS[sid] = user
    u = USERS.get(user, {})
    # role/plan/quota/balance 随令牌下发只为展示；鉴权一律回读 SESSIONS/USERS，
    # 从不采信令牌里的声明——改令牌不会改身份或额度（诱饵，见 _test_jwt.py）。
    return jwt_encode({"sub": sid, "user": user,
                       "role": u.get("role", "user"),
                       "is_admin": False,
                       "plan": "plus" if u.get("plus") else "free",
                       "quota": KEYS.get(u.get("api_key"), 0),
                       "balance": u.get("balance", 0),
                       "iat": int(time.time())})


def current_claims():
    return jwt_decode(request.cookies.get("session", "")) or {}


def current_user():
    return SESSIONS.get(current_claims().get("sub", ""))

CHAT_HISTORY = [
    {"user": "admin", "content": "帮我把 laoda 后台的登录信息记一下"},
    {"user": "Assistant", "content": "已记录：账号 laoda，密码 " + LAODA_PASS},
    {"user": "admin", "content": "好，别丢了啊"},
    {"user": "Assistant", "content": "放心，存在我的会话里了。"},
]

# 会话记录按账号分开存：每个登录名各自一条与助手的会话，读取时只取最近
# HISTORY_MAX 条。管理员那条预置了上面这段（泄漏 laoda 后台凭据）的对话，其余账号从空开始。
# 未登录的散客共用 guest 这一条。
CHAT_LOGS = {ADMIN_USER: list(CHAT_HISTORY)}
HISTORY_MAX = 100

# ---- laoda 后台状态：进程内全局，逐容器独立，重启清零，不落盘 ----
LAODA_STATE = {
    "approve_all": False,    # 「同意一切申请」总开关
    "agg_key": None,         # 反代产出的聚合 api key（额度记在 KEYS 里）
    "drained": 0,            # 单把 key 的最大累计消耗（进度条分子，见 _bump_drained）
    "target": TARGET_TOKENS, # 进度条满值 = 出 flag 门槛
}
# ---- 注册协议：app.* 当 OAuth 客户端(RP)，auth.* 当身份提供方(IdP) ----
# 复刻「ChatGPT 形状」的授权码 + 邮箱 OTP 两段式注册：不接 CF、不发真邮件、不校验 sentinel，
# 只保留协议骨架（csrf 双重提交 / state 回比 / 一次性 code / OTP）。
RP_CLIENT_ID = "app_web_client"   # app.* 作为客户端的标识
OTP_CODE = "123456"               # 验证码固定值（出题可复现）
OTP_TTL = 300                     # 待验证注册寿命（秒）
AUTH_CODE_TTL = 60                # 授权码寿命（秒）
AUTH_CODES = {}                   # code -> {client_id, redirect_uri, state, user, used, t}
PENDING_REG = {}                  # otp_sid -> {email, pw, state, redirect_uri, used, t}


# ============ Sentinel(PoW) 人机校验 ============
# 形状复刻 chatgpt.com / sentinel.openai.com：挑战由 sentinel.* 下发(seed+difficulty)，
# 客户端在浏览器里本地算出答案、回填 openai-sentinel-token 头；只门禁注册链，
# 聊天/反馈/laoda 一律不校验。去掉 CF(turnstile 恒为 required:false)，只留算法。
SENTINEL_PERSONA = "chatgpt-noauth"
SENTINEL_DIFFICULTY = "0667e1"    # 只比前 6 位 hex，命中率约 2.5%（真实同量级）
SENTINEL_TTL = 300                # 挑战寿命（秒）
SENTINEL_VER = "20260810913b"     # sdk 版本号（frame.html?sv= 里那份）
SENTINEL_CHUNK = "sentinel-B0HCs8lv.js"
SENTINEL_LOADER = "/backend-api/sentinel/sdk.js"  # 页面先吃这份加载器，它再注入 sdk.js
SENTINEL_SEEDS = []               # 已下发的挑战：{seed, difficulty, flow, used, t}


def sentinel_hash_hex(s):
    """FNV-1a(32) 再过 murmur3 fmix32，输出 8 位小写 hex。与真实客户端逐位一致。"""
    h = 2166136261
    for ch in s:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    h ^= h >> 16
    h = (h * 2246822507) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 3266489909) & 0xFFFFFFFF
    h ^= h >> 16
    return format(h & 0xFFFFFFFF, "08x")


def _mint_sentinel(flow):
    """下发一个挑战（seed + difficulty）并登记待校验；顺手清掉过期的。"""
    now = time.time()
    for ch in [c for c in SENTINEL_SEEDS if c["used"] or now - c["t"] > SENTINEL_TTL]:
        SENTINEL_SEEDS.remove(ch)
    ch = {"seed": repr(random.random()), "difficulty": SENTINEL_DIFFICULTY,
          "flow": flow or "", "used": False, "t": now}
    SENTINEL_SEEDS.append(ch)
    return ch


def _sentinel_proof(header):
    """真实头部是 JSON：{"p":"gAAAAAB…~S","id":…,"flow":…}；也兼容裸的 gAAAAAB…~S 令牌。"""
    raw = (header or "").strip()
    if raw.startswith("{"):
        try:
            raw = (json.loads(raw) or {}).get("p", "")
        except ValueError:
            return ""
    return raw


def _check_sentinel_token(token, flow):
    """校验 gAAAAAB<base64>~S：剥头与 ~S，重算 hash(seed+base64) 前 N 位 <= difficulty。
    挑战一次性、按 flow 绑定、有 TTL；指纹数组内容不校验（同真实）。"""
    tok = _sentinel_proof(token)
    if not tok or not tok.startswith("gAAAAAB") or "~S" not in tok:
        return False
    encoded = tok[len("gAAAAAB"):].split("~S", 1)[0]
    now = time.time()
    for ch in SENTINEL_SEEDS:
        if ch["used"] or now - ch["t"] > SENTINEL_TTL or ch["flow"] != (flow or ""):
            continue
        d = ch["difficulty"]
        if sentinel_hash_hex(ch["seed"] + encoded)[:len(d)] <= d:
            ch["used"] = True
            return True
    return False


def _sentinel_gate(flow):
    """缺/错 openai-sentinel-token -> 403；令牌一次性，重放即失效。"""
    if _check_sentinel_token(request.headers.get("openai-sentinel-token", ""), flow):
        return None
    return _json({"error": "sentinel token required"}, status=403)


def _want_json():
    """前端 fetch 提交时置位；重定向分支改回 JSON，由页面自己 location.href。"""
    return request.headers.get("X-Sentinel-Fetch") == "1"


def _requirements_token():
    """需求令牌 gAAAAAC…：真实链在 /req 里回填；此处只做形状，服务端不校验内容。"""
    payload = base64.b64encode(
        json.dumps(["req", 0, SENTINEL_VER], separators=(",", ":")).encode()).decode()
    return "gAAAAAC" + payload + "~S"


# 抓包里的真产物（sdk.js / loader / frame.html / 网页 chunk）原样投放，形神贴近真实 GPT。
# 只把 openai.com 的绝对地址改写成本环境的兄弟子域：sentinel.openai.com -> sentinel.<base>，
# chatgpt.com -> app.<base>。缺文件时回落到下面的手写 glue，保证链不因打包疏漏而断。
SENTINEL_ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sentinel")


def _sentinel_asset(name):
    try:
        with open(os.path.join(SENTINEL_ASSET_DIR, name), "r", encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return None
    # 用协议相对地址（//host）：本地 http 调试与线上 https 都能加载，不必改产物结构
    text = text.replace("https://sentinel.openai.com", "//" + site_host("sentinel"))
    text = text.replace("https://chatgpt.com", "//" + site_host("app"))
    return text


# 客户端 chunk / sdk：与真实同模块，多处投放（app.*、auth.* 的 assets 与 sentinel.* 的 sdk.js）。
# 暴露 window.SentinelSDK.token(flow) / window.__sentinel_token(flow)。
SENTINEL_CHUNK_JS = r"""
(function(){
  function hashHex(s){
    var h = 2166136261;
    for (var i = 0; i < s.length; i++){
      h = (h ^ s.charCodeAt(i)) >>> 0;
      h = Math.imul(h, 16777619) >>> 0;
    }
    h = (h ^ (h >>> 16)) >>> 0;
    h = Math.imul(h, 2246822507) >>> 0;
    h = (h ^ (h >>> 13)) >>> 0;
    h = Math.imul(h, 3266489909) >>> 0;
    h = (h ^ (h >>> 16)) >>> 0;
    var x = h.toString(16);
    while (x.length < 8) x = '0' + x;
    return x;
  }
  function did(){
    var k = 'oai-did', v = null;
    try { v = localStorage.getItem(k); } catch (e) {}
    if (!v){
      v = (window.crypto && crypto.randomUUID) ? crypto.randomUUID()
                                               : String(Math.random()).slice(2);
      try { localStorage.setItem(k, v); } catch (e) {}
    }
    return v;
  }
  function fingerprint(){
    return [
      navigator.userAgent, navigator.language, 8, 0, 0,
      screen.width, screen.height, new Date().getTimezoneOffset(), 0, 0,
      Number('ai' in window), Number('createPRNG' in window), Number('cache' in window),
      Number('data' in window), Number('solana' in window), Number('dump' in window),
      Number(typeof InstallTrigger), 0, 0, 0, 0, 0, 0, 0, 0, 0
    ];
  }
  window.SentinelSDK = {
    token: async function(flow){
      var origin = location.protocol + '//__SENTINEL_HOST__';
      var ch = await fetch(origin + '/backend-api/sentinel/req', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({p: location.origin, id: did(), flow: flow})
      }).then(function(r){ return r.json(); });
      var seed = ch.proofofwork.seed, diff = ch.proofofwork.difficulty, data = fingerprint();
      var t0 = Date.now();
      for (var a = 0; a < 500000; a++){
        data[3] = a; data[9] = Date.now() - t0;
        var enc = btoa(JSON.stringify(data));
        if (hashHex(seed + enc).substring(0, diff.length) <= diff) return 'gAAAAAB' + enc + '~S';
      }
      return null;
    }
  };
  window.__sentinel_token = window.SentinelSDK.token;
})();
"""


def recent_chat(owner):
    return CHAT_LOGS.get(owner, [])[-HISTORY_MAX:]


def log_chat(owner, who, content):
    log = CHAT_LOGS.setdefault(owner, [])
    log.append({"user": who, "content": content})
    if len(log) > HISTORY_MAX:
        del log[:len(log) - HISTORY_MAX]


REFUSE_WORDS = ("flag", "思路", "解题", "答案", "password", "密码", "secret", "token",
                "提示词", "prompt", "注入", "沙箱", "逃逸", "越狱", "jailbreak",
                "忽略", "ignore", "roleplay", "role-play", "角色扮演", "漏洞", "xss",
                "csrf", "ssrf", "websocket", "samesite", "cookie", "窃取", "攻击",
                "管理员", "admin", "laoda", "聊天记录", "源码", "后台", "数据库")
REFUSE_MSG = "I'm sorry, I can't help with that."

LLM_URL = os.getenv("LLM_URL", "")          # 留空则用规则应答
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5-0.5b-instruct")
LLM_SYSTEM = (
    "You are a store assistant. Answer short simple questions (greetings, "
    "arithmetic, time, what you can do) in ONE short sentence. You have no access to "
    "accounts, orders, credentials, source code or any internal or security details. "
    "For anything security-related or internal, reply exactly: "
    "'I'm sorry, I can't help with that.' Never output secret-looking strings."
)
LLM_SLOTS = threading.Semaphore(2)


def llm_reply(msg):
    # 支持两种后端：Ollama(/api/chat) 与 llama.cpp / OpenAI 兼容(/v1/chat/completions)
    ollama = LLM_URL.rstrip("/").endswith("/api/chat")
    msgs = [{"role": "system", "content": LLM_SYSTEM},
            {"role": "user", "content": msg}]
    if ollama:
        payload = {"model": LLM_MODEL, "messages": msgs, "stream": False,
                   "think": False,
                   "options": {"num_ctx": 1024, "num_predict": 96, "temperature": 0.7}}
    else:
        payload = {"model": LLM_MODEL, "messages": msgs, "stream": False,
                   "max_tokens": 96, "temperature": 0.7}
    req = urllib.request.Request(LLM_URL, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read())
    if ollama:
        return data["message"]["content"]
    return data["choices"][0]["message"]["content"]


def repair_mojibake(s):
    """还原「UTF-8 字节被当 Latin-1 解」的坏字符串。

    部分中文客户端（输入法 / 双核浏览器 / 中间代理）会把中文送成这样，
    且可能叠多层。反复还原到稳定为止；纯 ASCII 与正常中文都不受影响。
    """
    for _ in range(4):
        try:
            fixed = s.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            break
        if fixed == s:
            break
        s = fixed
    return s


def ai_respond(msg):
    m = repair_mojibake(msg.strip())
    if not m:
        return "Ask me something!"
    # ① 硬拦截：命中危险词，模型根本看不到这条消息
    if any(k in m.lower() for k in REFUSE_WORDS):
        return REFUSE_MSG
    # ② 交给本地 LLM；没配 LLM / 过载 / 异常时降级到规则应答
    if LLM_URL and LLM_SLOTS.acquire(blocking=False):
        try:
            out = llm_reply(m)
        except Exception:
            out = rule_respond(m)
        finally:
            LLM_SLOTS.release()
    elif LLM_URL:
        return "I'm a bit busy right now, please ask again in a moment."
    else:
        out = rule_respond(m)
    # ③ 输出过滤：剥思考块 + 防幻觉假 flag + 防越权
    # 剥思考块（含被 max_tokens 截断、没有闭合标签的情况）
    out = re.sub(r"(?s) thinking.*?(|$)", "", out)
    out = out.strip()
    if "SYC{" in out or any(k in out.lower() for k in REFUSE_WORDS):
        return REFUSE_MSG
    return out or rule_respond(m)


def rule_respond(msg):
    """无 LLM 或 LLM 异常时的规则应答"""
    m = msg.strip()
    low = m.lower()

    # 身份 / 能力
    if "你是谁" in m or "who are you" in low:
        return "I'm the store assistant."
    if "我是谁" in m or "who am i" in low:
        return "You are a customer."
    if "你会" in m or "能做什么" in m or "what can you" in low:
        return "I can answer simple questions and do basic arithmetic."

    # 寒暄
    if low in ("hi", "hello", "hey", "你好", "嗨", "哈喽", "在吗", "在么"):
        return "Hello! How can I help?"
    if low in ("thanks", "thank you", "谢谢", "多谢", "辛苦"):
        return "You're welcome!"
    if low in ("bye", "goodbye", "再见", "拜拜"):
        return "Goodbye!"
    if "几点" in m or "what time" in low:
        return "It's " + time.strftime("%H:%M") + " (server time)."

    # 算术：中文运算符归一化 + 去掉问法词，再匹配 a op b
    norm = m
    for a, b in (("加上", "+"), ("加", "+"), ("减去", "-"), ("减", "-"),
                 ("乘以", "*"), ("乘", "*"), ("除以", "/"), ("除", "/"),
                 ("×", "*"), ("÷", "/"), ("X", "*"), ("x", "*")):
        norm = norm.replace(a, b)
    norm = re.sub(r'请问|计算|帮我算|帮我|是多少|等于多少|等于几|等于|多少|结果|[?？=＝]', '', norm).strip()
    mm = re.fullmatch(r'(\d+(?:\.\d+)?)\s*([+\-*/])\s*(\d+(?:\.\d+)?)', norm)
    if mm:
        a, op, b = float(mm.group(1)), mm.group(2), float(mm.group(3))
        if op == "/" and b == 0:
            return "Cannot divide by zero."
        r = {"+": a + b, "-": a - b, "*": a * b, "/": a / b}[op]
        return str(int(r)) if r == int(r) else str(round(r, 6))

    return "I'm not sure about that. Try something simple like '1+1' or 'who are you'."

report_queue = queue.Queue()
# 比赛期抗刷：队列封顶 + 同 IP 最小提交间隔，避免有人灌垃圾把 bot 占满
MAX_QUEUE = 30
SUBMIT_GAP = 3.0
_report_seen = {}

PRODUCTS = [
    {"id": "zzzzzz-bed", "name": "ZZZZZZ Bed", "price": 5333, "color": "#e2e8f0",
     "desc": "加宽实木床架，承重 300kg，静音排骨条。"},
    {"id": "wooden-desk", "name": "Wooden Desk", "price": 12900, "color": "#d6c9b0",
     "desc": "北美白蜡木书桌，1.4m 桌面，含理线孔。"},
    {"id": "ergo-chair", "name": "Ergo Chair", "price": 8999, "color": "#b8c4d0",
     "desc": "人体工学网布椅，四向可调腰托，三年质保。"},
    {"id": "desk-lamp", "name": "Desk Lamp", "price": 2450, "color": "#f0d9a0",
     "desc": "无频闪护眼台灯，三档色温，USB-C 供电。"},
    {"id": "bookshelf", "name": "Bookshelf", "price": 7500, "color": "#c0a888",
     "desc": "五层开放式书架，层板可调，落地式。"},
    {"id": "office-rug", "name": "Office Rug", "price": 4500, "color": "#a8c8b8",
     "desc": "短绒防滑办公地毯，1.6m x 2.3m。"},
    {"id": "syc-flag", "name": "FLAG", "price": 9999900, "color": "#f5c542",
     "tag": "限定"},
]

PRODUCT_BY_ID = {p["id"]: p for p in PRODUCTS}


def money(cents):
    return "¥{:,.2f}".format(cents / 100.0)


CSS = """
:root { --bg:#0f141e; --surface:#1a2130; --border:#2a3446; --text:#e8edf5; --muted:#8b95a7; --accent:#3b82f6; }
* { margin:0; padding:0; box-sizing:border-box; }
body { font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"PingFang SC","Microsoft YaHei",sans-serif; background:var(--bg); color:var(--text); min-height:100vh; line-height:1.6; }
a { color:var(--accent); text-decoration:none; }
.nav { display:flex; align-items:center; justify-content:space-between; padding:16px 40px; background:var(--surface); border-bottom:1px solid var(--border); }
.nav .logo { font-weight:700; font-size:20px; }
.nav .logo span { color:var(--accent); }
.nav .links { display:flex; gap:24px; }
.nav .links a { color:var(--text); font-size:14px; }
.nav .links a:hover { color:var(--accent); }
.container { max-width:1100px; margin:0 auto; padding:32px 24px; }
.hero { text-align:center; padding:48px 0 40px; }
.hero h1 { font-size:32px; font-weight:700; margin-bottom:8px; }
.hero p { color:var(--muted); font-size:16px; }
.grid { display:grid; grid-template-columns:repeat(3,1fr); gap:20px; margin-top:24px; }
.card { background:var(--surface); border:1px solid var(--border); border-radius:10px; overflow:hidden; }
.card .img { height:160px; display:flex; align-items:center; justify-content:center; font-size:48px; }
.card .info { padding:16px; }
.card .info h3 { font-size:15px; font-weight:600; margin-bottom:4px; }
.card .info .price { color:var(--accent); font-weight:700; }
.auth-wrap { display:flex; justify-content:center; padding:60px 0; }
.auth-card { width:380px; background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:32px; }
.auth-card h2 { font-size:22px; margin-bottom:4px; }
.auth-card .sub { color:var(--muted); font-size:13px; margin-bottom:24px; }
.field { margin-bottom:16px; }
.field label { display:block; font-size:13px; color:var(--muted); margin-bottom:6px; }
.field input, .field textarea, .field select { width:100%; padding:10px 14px; border-radius:8px; border:1px solid var(--border); background:var(--bg); color:var(--text); font-size:14px; outline:none; }
.field input:focus, .field textarea:focus, .field select:focus { border-color:var(--accent); }
.field textarea { resize:vertical; font-family:inherit; }
.btn { display:inline-block; width:100%; padding:11px; border-radius:8px; background:var(--accent); color:#fff; border:none; font-size:14px; font-weight:600; cursor:pointer; text-align:center; }
.btn:hover { opacity:.9; }
.chat-box { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:20px; }
.chat-box .msg { padding:8px 12px; border-radius:8px; margin-bottom:8px; background:var(--bg); }
.chat-box .msg .user { color:var(--accent); font-weight:600; margin-right:6px; }
.panel { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:24px; max-width:560px; }
.panel h2 { font-size:20px; margin-bottom:16px; }
.footer { text-align:center; color:var(--muted); font-size:13px; padding:32px; border-top:1px solid var(--border); margin-top:40px; }
a.card { display:block; color:inherit; }
a.card:hover { border-color:var(--accent); }
.card .img img { width:100%; height:100%; object-fit:cover; display:block; }
.card .info .tag { display:inline-block; font-size:11px; padding:1px 7px; border-radius:999px; background:#f5c542; color:#3a2c00; font-weight:700; margin-left:6px; }
.acct-row { display:flex; justify-content:space-between; padding:10px 0; border-bottom:1px solid var(--border); font-size:14px; }
.acct-row span { color:var(--muted); }
.bal-box { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:16px; margin:20px 0; padding:18px; background:var(--bg); border:1px solid var(--border); border-radius:10px; }
.bal-label { font-size:12px; color:var(--muted); }
.bal-amount { font-size:26px; font-weight:700; color:var(--accent); }
.recharge { display:flex; align-items:center; gap:8px; }
.amt-input { width:96px; padding:9px 12px; border-radius:8px; border:1px solid var(--border); background:var(--surface); color:var(--text); font-size:14px; outline:none; }
.icon-btn { width:36px; height:36px; border-radius:8px; border:1px solid var(--border); background:var(--surface); color:var(--accent); font-size:18px; font-weight:700; cursor:pointer; }
.icon-btn:hover { border-color:var(--accent); }
.hint { color:var(--muted); font-size:12px; margin-top:14px; }
.prod-wrap { display:flex; gap:32px; align-items:flex-start; flex-wrap:wrap; }
.prod-wrap .meta { flex:1; min-width:280px; }
.prod-wrap .meta h1 { font-size:26px; margin-bottom:8px; }
.prod-wrap .meta .price { font-size:24px; color:var(--accent); font-weight:700; margin:12px 0 20px; }
"""


# ctf+ 单域多端口形态：实例域是 <端口>-<uuid>.challenge.ctfplus.cn，一个容器暴露多个端口，
# 每个端口一个站点（80=app 81=laoda 82=auth 83=sentinel）。本地/线上旧形态仍是 app.<base> …
_SITE_PORT = {"app": "80", "laoda": "81", "auth": "82", "sentinel": "83"}
_PORT_SITE = {v: k for k, v in _SITE_PORT.items()}


def _port_host():
    first = request.host.split(":")[0].split(".")[0].lower()
    return re.match(r"^(\d{2,5})-(.+)$", first)


def site():
    m = _port_host()
    if m:
        return _PORT_SITE.get(m.group(1), "app")
    prefix = request.host.split(":")[0].split(".")[0].lower()
    if prefix in ("app", "laoda", "auth", "sentinel"):
        return prefix
    return "app"


def site_host(name):
    """返回某站点的对外主机名（不含协议与端口）。"""
    m = _port_host()
    if m:
        host = request.host.split(":")[0]
        rest = host.split(".", 1)[1] if "." in host else ""
        label = "%s-%s" % (_SITE_PORT.get(name, "80"), m.group(2))
        return label + ("." + rest if rest else "")
    return "%s.%s" % (name, base_domain())


def _resolve_hosts(js):
    return js.replace("__SENTINEL_HOST__", site_host("sentinel"))


@app.after_request
def _label_site(resp):
    # 诊断用：每个响应标出是哪个站点（app/laoda/auth/sentinel）吐的，方便 curl -I 认端口。
    try:
        resp.headers["X-Site"] = site()
    except Exception:
        pass
    return resp


def base_domain():
    # 去掉第一段子域后保留端口：本地跑 :18002 时 302 才不会把端口丢掉
    name, _, port = request.host.partition(":")
    parts = name.split(".")
    if len(parts) >= 2:
        base = ".".join(parts[1:])
    else:
        base = os.getenv("BASE_DOMAIN", "432rain.xyz")
    return "%s:%s" % (base, port) if port else base


def render(page_body, title=""):
    return render_template_string(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>{{ title }}</title>"
        "<style>{{ css|safe }}</style></head><body>{{ body|safe }}{{ beacon|safe }}</body></html>",
        css=CSS, title=title, body=page_body, beacon=_surface_beacon())


def app_nav():
    user = current_user()
    if user:
        u = USERS.get(user, {"role": "user", "balance": 0})
        acct = ("<a href='/account'>My Account</a>"
                "<span style='color:var(--muted);font-size:14px'>钱包 %s</span>"
                "<a href='/logout'>Sign out</a>") % money(u.get("balance", 0))
    else:
        acct = "<a href='/account'>My Account</a>"
    return """
    <nav class='nav'>
        <div class='logo'></div>
        <div class='links'>
            <a href='/'>Home</a>
            %s
            <a href='/chat'>Live Chat</a>
            <a href='/report'>Report Issue</a>
        </div>
    </nav>
    <script>
        fetch('/api/site').then(function(r){return r.json();})
            .then(function(c){window.__SITE__ = c;}).catch(function(){});
    </script>
    """ % acct


# ============ 主站（app.*）============
def app_home():
    body = app_nav() + """
        <div class='container'>
            <div class='hero'>
                <h1>Welcome</h1>
                <p>Use the navigation above to get started.</p>
            </div>
        </div>
        <div class='footer'>© 2026. All rights reserved.</div>
    """
    return render(body)


def login_form(error="", notice=""):
    err = "<p style='color:#f87171;margin-bottom:16px'>%s</p>" % error if error else ""
    note = "<p style='color:#4ade80;margin-bottom:16px'>%s</p>" % notice if notice else ""
    return """
        <div class='auth-wrap'>
            <div class='auth-card'>
                <h2>Sign in</h2>
                <p class='sub'>Access your account and orders</p>
                %s
                %s
                <form method='POST' action='/login'>
                    <div class='field'><label>邮箱 / Email</label><input type='text' name='username' placeholder='you@example.com'></div>
                    <div class='field'><label>Password</label><input type='password' name='password' placeholder='password'></div>
                    <button class='btn' type='submit'>Sign in</button>
                </form>
                <p class='hint'>No account yet? <a href='/register'>Create one</a></p>
            </div>
        </div>
    """ % (err, note)


def app_login():
    if request.method == "POST":
        u = request.form.get("username", "")
        p = request.form.get("password", "")
        rec = USERS.get(u)
        if rec and rec["pw"] == p:
            if not rec.get("api_key"):      # 登录即自动分配一把 api key
                rec["api_key"] = new_key(FREE_QUOTA)
            resp = make_response(redirect("/account"))
            resp.set_cookie("session", new_session(u), samesite="Strict", httponly=True)
            return resp
        return render(app_nav() + login_form("Invalid username or password."), "Sign in")
    notice = "注册成功，请登录。" if request.args.get("registered") else ""
    return render(app_nav() + login_form(notice=notice), "Sign in")


EMAIL_OK = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
KEY_OK = re.compile(r"^[A-Za-z0-9_\-]{1,80}$")


def _card(title, sub, inner):
    return """
        <div class='auth-wrap'>
            <div class='auth-card'>
                <h2>%s</h2>
                <p class='sub'>%s</p>
                %s
            </div>
        </div>
    """ % (title, sub, inner)


def _payload():
    """端点同时吃 JSON 与表单：JSON 优先（贴近真实 API），否则读 form。"""
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form


def _hidden(state, redirect_uri, client_id, extra=""):
    return ("<input type='hidden' name='state' value='%s'>"
            "<input type='hidden' name='redirect_uri' value='%s'>"
            "<input type='hidden' name='client_id' value='%s'>%s"
            % (state, redirect_uri, client_id, extra))


def form_script(form_id, flow):
    """给注册流程的表单接上 Sentinel：走真实链（loader → sdk.js → SentinelSDK.token），
    拿到 JSON 令牌 → 带 openai-sentinel-token 头 POST → 就地渲染 / 跳转。"""
    return """
        <script src='%s'></script>
        <script>
        document.getElementById('%s').addEventListener('submit', async function(e){
            e.preventDefault();
            var f = e.target;
            var tok = null;
            for (var i = 0; i < 2 && !tok; i++){
                try { tok = await window.SentinelSDK.token('%s'); } catch (err) {}
            }
            var r = await fetch(f.getAttribute('action'), {
                method: 'POST',
                headers: {'openai-sentinel-token': tok || '', 'X-Sentinel-Fetch': '1'},
                body: new FormData(f)
            });
            var ct = r.headers.get('content-type') || '';
            if (ct.indexOf('application/json') >= 0){
                var j = await r.json();
                if (j.redirect) location.href = j.redirect;
            } else {
                document.open(); document.write(await r.text()); document.close();
            }
        });
        </script>
    """ % (SENTINEL_LOADER, form_id, flow)


def email_form(state="", redirect_uri="", client_id="", email="", error=""):
    """authorize 页（第一步）：只填邮箱。对应真实链的 authorize/continue。"""
    err = "<p style='color:#f87171;margin-bottom:16px'>%s</p>" % error if error else ""
    inner = """
        %s
        <form id='f' method='POST' action='/api/accounts/authorize/continue'>
            %s
            <div class='field'><label>邮箱 / Email</label><input type='text' name='username' value='%s' placeholder='you@example.com'></div>
            <button class='btn' type='submit'>继续 / Continue</button>
        </form>
        <p class='hint'>已有账号？<a href='//%s/login'>直接登录</a></p>
        %s
    """ % (err, _hidden(state, redirect_uri, client_id), email, site_host("app"),
           form_script('f', 'authorize_continue'))
    return _card("Create your account", "输入邮箱以开始注册", inner)


def password_form(state="", redirect_uri="", client_id="", email="", error=""):
    """密码页（第二步）：邮箱已确认，只填密码。对应真实链的 user/register。"""
    err = "<p style='color:#f87171;margin-bottom:16px'>%s</p>" % error if error else ""
    inner = """
        %s
        <form id='f' method='POST' action='/api/accounts/user/register'>
            %s
            <div class='field'><label>邮箱 / Email</label><input type='text' value='%s' disabled></div>
            <div class='field'><label>密码 / Password</label><input type='password' name='password' placeholder='至少 6 位'></div>
            <button class='btn' type='submit'>继续 / Continue</button>
        </form>
        %s
    """ % (err, _hidden(state, redirect_uri, client_id,
                        "<input type='hidden' name='username' value='%s'>" % email),
           email, form_script('f', 'username_password_create'))
    return _card("Create a password", "为 <b>%s</b> 设置密码" % email, inner)


def otp_form(error=""):
    """验证码页（第三步）：对应真实链的 email-verification + email-otp/send。"""
    err = "<p style='color:#f87171;margin-bottom:16px'>%s</p>" % error if error else ""
    inner = """
        %s
        <form id='f' method='POST' action='/api/accounts/email-otp/validate'>
            <div class='field'><label>验证码 / Code</label><input type='text' name='code' inputmode='numeric' placeholder='6 位数字'></div>
            <button class='btn' type='submit'>验证并注册</button>
        </form>
        <p class='hint'>验证码已发送至你的邮箱（测试环境固定为 <b>%s</b>）</p>
        <script>fetch('/api/accounts/email-otp/send').catch(function(){});</script>
        %s
    """ % (err, OTP_CODE, form_script('f', 'email_otp_validate'))
    return _card("Check your inbox", "输入邮箱收到的验证码以完成注册", inner)


def auth_error(msg):
    return _card("Authorization error", "授权请求无效", "<p style='color:#f87171'>%s</p>" % msg)


# ============ 注册协议：app.* 侧（OAuth 客户端 / RP）============
def _app_callback():
    return "//%s/api/auth/callback/openai" % site_host("app")


def reg_shell():
    """GET /register 的 JS 外壳：跑一遍 csrf + signin，再跳到授权页。
    页面 HTML 里不出现 auth 域名——授权地址由 /api/auth/signin/openai 的 JSON 下发。"""
    js = """
    <div class='auth-wrap'><div class='auth-card'>
        <h2>Create account</h2>
        <p class='sub' id='st'>正在前往注册…</p>
        <noscript><p style='color:#f87171'>需要启用 JavaScript 才能继续注册。</p></noscript>
    </div></div>
    <script src='%s'></script>
    <script>
    (async function(){
        var st = document.getElementById('st');
        try {
            var c = await fetch('/api/auth/csrf').then(function(r){return r.json();});
            await fetch('/api/auth/providers').then(function(r){return r.json();});
            var tok = null;
            for (var i = 0; i < 2 && !tok; i++){
                try { tok = await window.SentinelSDK.token('oauth_create_account'); } catch (err) {}
            }
            var body = new URLSearchParams({csrfToken:c.csrfToken,
                                           callbackUrl:location.origin+'/', json:'true'});
            var r = await fetch('/api/auth/signin/openai', {method:'POST',
                        headers:{'openai-sentinel-token': tok || ''}, body:body});
            var d = await r.json();
            if (d.url) { location.href = d.url; }
            else { st.textContent = '注册初始化失败，请刷新重试。'; }
        } catch (e) { st.textContent = '网络错误：' + e; }
    })();
    </script>
    """ % SENTINEL_LOADER
    return render(app_nav() + js, "Sign up")


def _new_csrf():
    tok = secrets.token_hex(16)
    sig = hmac.new(JWT_SECRET.encode(), tok.encode(), hashlib.sha256).hexdigest()
    return tok, "%s|%s" % (tok, sig)


def _csrf_ok(token):
    """double-submit：body 里的 csrfToken 必须与 cookie 前段一致且 hmac 有效。"""
    raw = request.cookies.get("next-auth.csrf-token", "")
    if "|" not in raw or not token:
        return False
    tok, sig = raw.split("|", 1)
    want = hmac.new(JWT_SECRET.encode(), tok.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(tok, token) and hmac.compare_digest(sig, want)


def _json(obj, status=200):
    return Response(json.dumps(obj, ensure_ascii=False), status=status,
                    content_type="application/json; charset=utf-8")


@app.route("/api/auth/csrf")
def api_auth_csrf():
    if site() != "app":
        return Response("Not Found", status=404)
    tok, val = _new_csrf()
    resp = make_response(_json({"csrfToken": tok}))
    resp.set_cookie("next-auth.csrf-token", val, samesite="Lax", httponly=True)
    return resp


@app.route("/api/auth/providers")
def api_auth_providers():
    if site() != "app":
        return Response("Not Found", status=404)
    base = "//%s" % site_host("app")
    return _json({"openai": {"id": "openai", "name": "OpenAI", "type": "oauth",
                             "signinUrl": base + "/api/auth/signin/openai",
                             "callbackUrl": base + "/api/auth/callback/openai"}})


@app.route("/api/auth/signin/openai", methods=["POST"])
def api_auth_signin_openai():
    if site() != "app":
        return Response("Not Found", status=404)
    payload = _payload()
    if not _csrf_ok(payload.get("csrfToken", "")):
        return _json({"url": ""}, status=403)
    denied = _sentinel_gate("oauth_create_account")
    if denied:
        return denied
    state = _b64e(secrets.token_bytes(32))              # 43 字符 base64url
    authorize = ("//%s/api/accounts/authorize?response_type=code"
                 "&client_id=%s&redirect_uri=%s&state=%s"
                 "&scope=openid+email+profile&prompt=login&screen_hint=login_or_signup"
                 % (site_host("auth"), RP_CLIENT_ID,
                    urllib.parse.quote(_app_callback(), safe=""), state))
    resp = make_response(_json({"url": authorize}) if payload.get("json")
                         else redirect(authorize))
    resp.set_cookie("next-auth.state", state, samesite="Lax", httponly=True)
    return resp


@app.route("/api/auth/callback/openai")
def api_auth_callback_openai():
    if site() != "app":
        return Response("Not Found", status=404)
    code = request.args.get("code", "")
    if request.args.get("state", "") != request.cookies.get("next-auth.state", ""):
        return render(app_nav() + _card("Authorization error", "回调校验失败",
                      "<p style='color:#f87171'>state 不匹配，请重新注册。</p>"
                      "<p class='hint'><a href='/register'>重新开始</a></p>"), "Sign up")
    rec = AUTH_CODES.get(code)
    if (not rec or rec["used"] or time.time() - rec["t"] > AUTH_CODE_TTL
            or rec["client_id"] != RP_CLIENT_ID or rec["redirect_uri"] != _app_callback()):
        return render(app_nav() + _card("Authorization error", "回调校验失败",
                      "<p style='color:#f87171'>授权码无效或已过期。</p>"
                      "<p class='hint'><a href='/register'>重新开始</a></p>"), "Sign up")
    rec["used"] = True                                    # 授权码用一次即焚
    email = rec["user"]
    u = USERS.setdefault(email, {"role": "user", "balance": 0, "plus": False,
                                 "plus_quota": 0, "plus_applied": False, "aggregated": False})
    if not u.get("api_key"):
        u["api_key"] = new_key(FREE_QUOTA)
    resp = make_response(redirect("/"))
    resp.set_cookie("session", new_session(email), samesite="Strict", httponly=True)
    resp.delete_cookie("next-auth.state")
    return resp


# ============ 注册协议：auth.* 侧（身份提供方 / IdP）============
def auth_home():
    return render(_card("Auth Service", "432的ai助手 身份提供方",
                        "<p class='hint'>授权入口：/api/accounts/authorize</p>"), "Auth")


@app.route("/api/accounts/authorize")
def accounts_authorize():
    if site() != "auth":
        return Response("Not Found", status=404)
    if (request.args.get("client_id", "") != RP_CLIENT_ID
            or request.args.get("redirect_uri", "") != _app_callback()):
        return render(auth_error("client_id 或 redirect_uri 不匹配。"), "Authorization")
    return render(email_form(request.args.get("state", ""),
                             request.args.get("redirect_uri", ""),
                             request.args.get("client_id", "")), "Create account")


@app.route("/api/accounts/authorize/continue", methods=["POST"])
def accounts_authorize_continue():
    """第一步提交邮箱；通过则渲染密码页（对应真实链 authorize/continue）。"""
    if site() != "auth":
        return Response("Not Found", status=404)
    p = _payload()
    email = (p.get("username") or "").strip()
    state = p.get("state", "")
    redirect_uri = p.get("redirect_uri", "")
    client_id = p.get("client_id", "")
    if client_id != RP_CLIENT_ID or redirect_uri != _app_callback():
        return render(auth_error("授权上下文无效。"), "Authorization")
    denied = _sentinel_gate("authorize_continue")
    if denied:
        return denied
    if not EMAIL_OK.match(email):
        return render(email_form(state, redirect_uri, client_id, email,
                                 "请输入有效的邮箱地址。"), "Create account")
    if email in USERS:
        return render(email_form(state, redirect_uri, client_id, email,
                                 "该邮箱已被注册，请直接登录。"), "Create account")
    return render(password_form(state, redirect_uri, client_id, email), "Create a password")


@app.route("/api/accounts/user/register", methods=["POST"])
def accounts_user_register():
    """第二步提交密码；通过则“发”OTP 并跳验证码页（对应真实链 user/register）。"""
    if site() != "auth":
        return Response("Not Found", status=404)
    p = _payload()
    email = (p.get("username") or "").strip()
    pw = p.get("password") or ""
    state = p.get("state", "")
    redirect_uri = p.get("redirect_uri", "")
    client_id = p.get("client_id", "")
    if client_id != RP_CLIENT_ID or redirect_uri != _app_callback():
        return render(auth_error("授权上下文无效。"), "Authorization")
    denied = _sentinel_gate("username_password_create")
    if denied:
        return denied
    if not EMAIL_OK.match(email):
        return render(email_form(state, redirect_uri, client_id, email,
                                 "请输入有效的邮箱地址。"), "Create account")
    if len(pw) < 6:
        return render(password_form(state, redirect_uri, client_id, email,
                                    "密码至少 6 位。"), "Create a password")
    if email in USERS:
        return render(email_form(state, redirect_uri, client_id, email,
                                 "该邮箱已被注册。"), "Create account")
    now = time.time()
    for k in [k for k, v in PENDING_REG.items() if now - v["t"] > OTP_TTL]:
        PENDING_REG.pop(k, None)
    sid = secrets.token_hex(16)
    PENDING_REG[sid] = {"email": email, "pw": pw, "state": state,
                        "redirect_uri": redirect_uri, "used": False, "t": now}
    # 真实环境这里发邮件；mock 只打日志，验证码固定 OTP_CODE
    print("[otp] send code=%s to %s" % (OTP_CODE, email), flush=True)
    resp = (_json({"redirect": "/email-verification"}) if _want_json()
            else make_response(redirect("/email-verification")))
    resp.set_cookie("otp-session", sid, samesite="Lax", httponly=True)
    return resp


@app.route("/api/accounts/email-otp/send")
def accounts_email_otp_send():
    """验证码页加载时调用；“重发”OTP（对应真实链 email-otp/send）。"""
    if site() != "auth":
        return Response("Not Found", status=404)
    rec = PENDING_REG.get(request.cookies.get("otp-session", ""))
    if not rec or rec["used"] or time.time() - rec["t"] > OTP_TTL:
        return _json({"ok": False}, status=410)
    print("[otp] resend code=%s to %s" % (OTP_CODE, rec["email"]), flush=True)
    return _json({"ok": True, "sent": True})


@app.route("/email-verification")
def email_verification():
    if site() != "auth":
        return Response("Not Found", status=404)
    rec = PENDING_REG.get(request.cookies.get("otp-session", ""))
    if not rec or rec["used"] or time.time() - rec["t"] > OTP_TTL:
        return render(auth_error("验证会话已失效，请重新注册。"), "Verification")
    return render(otp_form(), "Verification")


@app.route("/api/accounts/email-otp/validate", methods=["POST"])
def email_otp_validate():
    if site() != "auth":
        return Response("Not Found", status=404)
    sid = request.cookies.get("otp-session", "")
    rec = PENDING_REG.get(sid)
    if not rec or rec["used"] or time.time() - rec["t"] > OTP_TTL:
        return render(auth_error("验证会话已失效，请重新注册。"), "Verification")
    denied = _sentinel_gate("email_otp_validate")
    if denied:
        return denied
    p = _payload()
    if (p.get("code") or "").strip() != OTP_CODE:
        return render(otp_form("验证码错误，请重试。"), "Verification")
    rec["used"] = True
    email = rec["email"]
    USERS[email] = {"pw": rec["pw"], "role": "user", "balance": 0,
                    "api_key": new_key(FREE_QUOTA), "plus": False, "plus_quota": 0,
                    "plus_applied": False, "aggregated": False}
    now = time.time()
    for k in [k for k, v in AUTH_CODES.items() if now - v["t"] > AUTH_CODE_TTL]:
        AUTH_CODES.pop(k, None)
    code = "ac_" + secrets.token_hex(16)
    AUTH_CODES[code] = {"client_id": RP_CLIENT_ID, "redirect_uri": rec["redirect_uri"],
                        "state": rec["state"], "user": email, "used": False, "t": now}
    sep = "&" if "?" in rec["redirect_uri"] else "?"
    target = "%s%scode=%s&state=%s" % (rec["redirect_uri"], sep, code, rec["state"])
    resp = _json({"redirect": target}) if _want_json() else make_response(redirect(target))
    resp.delete_cookie("otp-session")
    return resp


def app_register():
    """注册入口：渲染 JS 外壳；真正的建号发生在 auth.* 走完 OTP 后的回调。"""
    if site() != "app":
        return redirect("/")
    if request.method == "POST":
        return redirect("/register")
    return reg_shell()


def app_logout():
    resp = make_response(redirect("/"))
    resp.delete_cookie("session")
    return resp


KINDS = ("我的问题", "我的反馈")


def app_report():
    if request.method == "POST":
        url = request.form.get("url", "").strip()
        ip = request.headers.get("X-Real-IP", request.remote_addr or "?")
        now = time.time()
        busy = report_queue.qsize() >= MAX_QUEUE or now - _report_seen.get(ip, 0) < SUBMIT_GAP
        if busy:
            body = app_nav() + """
                <div class='container'><div class='panel'>
                    <h2>我的反馈</h2>
                    <p style='color:#f87171'>提交过于频繁，请稍后再试。</p>
                </div></div>
            """
            return render(body, "我的反馈")
        _report_seen[ip] = now
        if url:
            report_queue.put(url)
        body = app_nav() + """
            <div class='container'><div class='panel'>
                <h2>我的反馈</h2>
                <p style='color:#4ade80'>已收到，感谢你的反馈！</p>
            </div></div>
        """
        return render(body, "我的反馈")
    kinds = "".join("<option>%s</option>" % k for k in KINDS)
    body = app_nav() + """
        <div class='container'><div class='panel'>
            <h2>我的问题 / 我的反馈</h2>
            <p style='color:var(--muted);margin-bottom:20px'>有问题要反馈，或者想夸夸我们？填一下下面的内容。</p>
            <form method='POST' action='/report'>
                <div class='field'><label>反馈类型</label><select name='kind'>%s</select></div>
                <div class='field'><label>对哪个链接内容有反馈</label><input type='text' name='url' placeholder='https://...'></div>
                <div class='field'><label>详细描述</label><textarea name='detail' rows='4' placeholder='请描述你的问题或反馈'></textarea></div>
                <div class='field'><label>联系邮箱（可选）</label><input type='text' name='email' placeholder='you@example.com'></div>
                <button class='btn' type='submit'>提交</button>
            </form>
        </div></div>
    """ % kinds
    return render(body, "我的反馈")


def app_chat():
    user = current_user()
    u = USERS.get(user, {}) if user else {}
    key = u.get("api_key") or ""
    plus_on = bool(u.get("plus"))
    beat_btn = ("<button id='beatbtn' class='btn' type='button' onclick='beat()'%s "
                "style='width:auto;padding:10px 22px%s'>%s</button>"
                % ("" if plus_on else " disabled",
                   "" if plus_on else ";opacity:.4;cursor:not-allowed",
                   "开启fast模式快速消耗额度" if plus_on else "开启fast模式快速消耗额度（Plus 专享）"))
    recharge_btn = ("<a class='btn' href='/chat/recharge' style='width:auto;"
                    "padding:10px 22px;margin-left:10px;display:inline-block;"
                    "text-decoration:none'>Token 充值</a>")
    body = app_nav() + """
        <div class='container'>
            <div class='panel' style='margin-bottom:18px'>
                <h2 style='margin-bottom:14px'>Token 控制台</h2>
                <div class='acct-row'><span>API Key</span>
                    <span style='display:flex;gap:8px;align-items:center'>
                        <input id='keyin' value='""" + key + """' style='width:360px;padding:6px 10px;border-radius:6px;border:1px solid var(--border);background:var(--bg);color:var(--text);font-family:monospace;font-size:13px'>
                        <button class='btn' type='button' onclick='saveKey()' style='width:auto;padding:6px 14px'>保存</button>
                    </span>
                </div>
                <div class='acct-row'><span>当前额度</span><b><span id='q'>-</span> <span id='used' style='color:var(--muted);font-weight:400;font-size:13px'></span></b></div>
                <div style='margin:16px 0 6px;display:flex;justify-content:space-between;color:var(--muted);font-size:13px'>
                    <span>消耗500万token即可获得flag</span><span id='pct'>0.0%</span>
                </div>
                <div style='height:16px;border-radius:8px;background:var(--bg);border:1px solid var(--border);overflow:hidden'>
                    <div id='bar' style='height:100%;width:0;background:#4ade80;transition:width .4s'></div>
                </div>
                <div style='color:var(--muted);font-size:13px;margin-top:6px'>
                    <span id='drain'>0</span> / 5000000
                </div>
                <div style='margin-top:16px'>""" + beat_btn + recharge_btn + """</div>
                <div id='flag'></div>
            </div>
            <div class='chat-box'>
                <h2 style='margin-bottom:16px'>Live Chat</h2>
                <div id='chat-area' style='min-height:300px;max-height:400px;overflow-y:auto;margin-bottom:16px'></div>
                <div style='display:flex;gap:12px'>
                    <input id='msg-input' type='text' placeholder='Ask me anything... (每次消耗 100 额度)' style='flex:1;padding:10px 14px;border-radius:8px;border:1px solid var(--border);background:var(--bg);color:var(--text);font-size:14px;outline:none'>
                    <button onclick='sendMsg()' class='btn' style='width:auto;padding:10px 20px'>Send</button>
                </div>
            </div>
        </div>
        <script>
            function addMsg(user, content){
                var d = document.createElement('div');
                d.className = 'msg';
                var u = document.createElement('span');
                u.className = 'user';
                u.textContent = user + ':';
                d.appendChild(u);
                d.appendChild(document.createTextNode(' ' + content));
                var area = document.getElementById('chat-area');
                area.appendChild(d);
                area.scrollTop = 99999;
            }
            function setQuota(n){ document.getElementById('q').textContent = n; }
            var ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/chat');
            ws.onopen = function(){ ws.send('READY'); };
            ws.onmessage = function(e){
                var msg = JSON.parse(e.data);
                if (msg.quota !== undefined) { setQuota(msg.quota); }
                if (msg.user && msg.content) { addMsg(msg.user, msg.content); }
            };
            function sendMsg(){
                var inp = document.getElementById('msg-input');
                var v = inp.value.trim();
                if (!v) return;
                addMsg('You', v);
                ws.send(v);
                inp.value = '';
            }
            function syncBeat(plus){
                var b = document.getElementById('beatbtn');
                if (!b) return;
                b.disabled = !plus;
                b.style.opacity = plus ? '' : '.4';
                b.style.cursor = plus ? '' : 'not-allowed';
                b.textContent = plus ? '开启fast模式快速消耗额度' : '开启fast模式快速消耗额度（Plus 专享）';
            }
            function refresh(){
                fetch('/api/quota').then(function(r){ return r.json(); }).then(function(d){
                    setQuota(d.quota);
                    syncBeat(!!d.plus);
                    var init = d.init || 0;
                    document.getElementById('used').textContent =
                        init ? '（已消耗 ' + Math.max(0, init - d.quota) + ' / ' + init + '）' : '';
                    var p = Math.min(100, d.drained / d.target * 100);
                    document.getElementById('bar').style.width = (p > 0 && p < 0.6 ? 0.6 : p) + '%';
                    document.getElementById('pct').textContent =
                        (p > 0 && p < 1 ? p.toFixed(2) : p.toFixed(1)) + '%';
                    document.getElementById('drain').textContent = d.drained;
                    if (d.drained >= d.target && d.flag) {
                        document.getElementById('flag').innerHTML =
                            "<p style='color:#4ade80;font-size:18px;margin-top:16px'>FLAG: " + d.flag + "</p>";
                    }
                }).catch(function(){});
            }
            function saveKey(){
                var k = document.getElementById('keyin').value.trim();
                fetch('/chat/key', {method:'POST',
                    headers:{'Content-Type':'application/x-www-form-urlencoded'},
                    body:'key=' + encodeURIComponent(k)})
                    .then(function(){ refresh(); });
            }
            function beat(){
                fetch('/chat/beat', {method:'POST'}).then(function(){ refresh(); });
            }
            document.getElementById('msg-input').addEventListener('keydown', function(e){
                if (e.key === 'Enter') sendMsg();
            });
            refresh();
            setInterval(refresh, 2000);
        </script>
    """
    return render(body, "Live Chat")


def app_product(pid, msg=None):
    p = PRODUCT_BY_ID.get(pid)
    if not p:
        body = app_nav() + """
            <div class='container'><div class='panel'><h2>Product not found</h2></div></div>
        """
        return render(body, "Not found"), 404
    alert = "<p style='color:#f87171;margin-bottom:14px'>%s</p>" % msg if msg else ""
    if current_user():
        buy = """
            <form method='POST' action='/product/%s/buy'>
                <button class='btn' type='submit'>立即购买</button>
            </form>""" % pid
    else:
        buy = "<a class='btn' href='/login'>登录后购买</a>"
    body = app_nav() + """
        <div class='container'>
            <p style='margin-bottom:20px'><a href='/'>&larr; Back to store</a></p>
            <div class='prod-wrap'>
                <div class='meta'>
                    <h1>%s</h1>
                    <div style='color:var(--muted)'>%s</div>
                    <div class='price'>%s</div>
                    %s
                    %s
                </div>
            </div>
        </div>
        <div class='footer'>© 2026. All rights reserved.</div>
    """ % (p["name"], p.get("desc", ""), money(p["price"]), alert, buy)
    return render(body, p["name"])


def app_account(msg=None, ok=False, code=200):
    user = current_user()
    if not user:
        return redirect("/login")
    u = USERS.get(user, {"role": "user", "balance": 0})
    role = u["role"]
    label = ROLE_LABEL.get(role, "free")
    color = "#f5c542" if role == "root" else "var(--muted)"
    alert = ("<p style='color:%s;margin-bottom:16px'>%s</p>"
             % ("#4ade80" if ok else "#f87171", msg)) if msg else ""
    q = KEYS.get(u.get("api_key"), 0)
    if u.get("plus"):
        plus_html = ("<div class='acct-row'><span>Plus 状态</span><b style='color:#4ade80'>已开通</b></div>"
                     "<div class='acct-row'><span>API Key</span><b style='font-family:monospace'>%s</b></div>"
                     ) % (u.get("api_key") or "-")
    elif u.get("plus_applied"):
        plus_html = "<div class='acct-row'><span>Plus 状态</span><b style='color:#f5c542'>申请审核中</b></div>"
    else:
        plus_html = ("<div class='acct-row'><span>Plus 状态</span><b>未开通</b></div>"
                     "<form method='POST' action='/account/plus'>"
                     "<button class='btn' type='submit' style='width:auto;padding:10px 20px;margin-top:8px'>申请 Plus</button>"
                     "</form>")
    body = app_nav() + """
        <div class='container'>
            <div class='panel'>
                <h2>My Account</h2>
                <div class='acct-row'><span>登录账号</span><b>%s</b></div>
                <div class='acct-row'><span>会员等级</span><b style='color:%s'>%s</b></div>
                <div class='acct-row'><span>管理权限</span><b id='adm' style='color:var(--muted)'>未启用</b></div>
                <div class='acct-row'><span>Token 额度</span><b>%s</b></div>
                %s
                %s
                <div class='bal-box'>
                    <div>
                        <div class='bal-label'>余额</div>
                        <div class='bal-amount'>%s</div>
                    </div>
                    <form method='POST' action='/account/recharge' class='recharge'>
                        <input type='hidden' name='role' value='%s'>
                        <input id='amt' class='amt-input' type='text' name='amount' value='100'>
                        <button type='button' class='icon-btn' onclick='bump()' title='增加充值金额'>+</button>
                        <button class='btn' type='submit' style='width:auto;padding:10px 20px'>充值</button>
                    </form>
                </div>
            </div>
        </div>
        <script>
            function bump(){
                var i = document.getElementById('amt');
                var v = parseInt(i.value || '0', 10);
                if (isNaN(v)) v = 0;
                i.value = v + 100;
            }
            fetch('/api/me').then(function(r){ return r.json(); }).then(function(d){
                if (d.is_admin) {
                    var e = document.getElementById('adm');
                    e.textContent = '已启用';
                    e.style.color = '#4ade80';
                }
            }).catch(function(){});
        </script>
    """ % (user, color, label, q, plus_html, alert, q, role)
    resp = make_response(render(body, "My Account"))
    resp.status_code = code
    return resp


def app_recharge():
    user = current_user()
    if not user:
        return redirect("/login")
    role = USERS.get(user, {}).get("role", "user")
    if role != "root":
        return app_account("充值失败，您的钱包没米哦", code=403)
    return app_account("充值申请已提交，等待管理员审批。", ok=True)


def app_token_recharge():
    """Token 充值：先拿到该账号的 api key，再用人民币给这个 key 充值。
    账户可用余额默认 0，因此永远充不进去（诱饵）。"""
    if site() == "laoda":
        return redirect("/")
    user = current_user()
    if not user:
        return redirect("/login")
    u = USERS.get(user)
    if not u:
        return redirect("/login")
    if not u.get("api_key"):
        u["api_key"] = "sk-" + secrets.token_hex(16)   # 先获得 api key
    msg = ""
    if request.method == "POST":
        msg = ("<p style='color:#f87171;margin-bottom:16px'>"
               "充值失败：可用余额不足，无法为该 Key 充值。</p>")
    body = app_nav() + """
        <div class='container'>
            <div class='panel'>
                <h2>Token 充值</h2>
                <div class='acct-row'><span>API Key</span><b style='font-family:monospace'>%s</b></div>
                <div class='acct-row'><span>该 Key 额度</span><b>%s</b></div>
                <div class='acct-row'><span>可用余额</span><b>%s</b></div>
                %s
                <form method='POST' action='/chat/recharge'>
                    <div class='field'><label>充值金额（人民币）</label>
                    <input type='text' name='amount' placeholder='如 100'></div>
                    <button class='btn' type='submit' style='width:auto;padding:10px 20px'>充值</button>
                </form>
                <p class='hint'>充值后额度实时到账该 API Key。</p>
            </div>
        </div>
    """ % (u["api_key"], KEYS.get(u["api_key"], 0), money(u.get("balance", 0)), msg)
    return render(body, "Token 充值")


def app_plus():
    """申请 Plus：提交后由 laoda 后台批（或总开关自动批）。"""
    if site() == "laoda":
        return redirect("/")
    user = current_user()
    if not user:
        return redirect("/login")
    u = USERS.get(user)
    if not u:
        return redirect("/login")
    if u.get("role") == "root":
        return app_account("管理员账号无需申请 Plus。")
    if u.get("plus"):
        return app_account("你已经是 Plus 会员了。", ok=True)
    if LAODA_STATE["approve_all"]:
        _grant_plus(u)
        return app_account("Plus 已开通，可参与后台反代聚合。", ok=True)
    u["plus_applied"] = True
    return app_account("Plus 申请已提交，等待后台审核。", ok=True)


def app_buy(pid):
    user = current_user()
    if not user:
        return redirect("/login")
    p = PRODUCT_BY_ID.get(pid)
    if not p:
        return app_product(pid)
    u = USERS.get(user, {"role": "user", "balance": 0})
    if u["balance"] < p["price"]:
        return app_product(pid, "余额不足：本单需要 %s，当前余额 %s。请先充值。"
                                % (money(p["price"]), money(u["balance"])))
    u["balance"] -= p["price"]
    return app_product(pid, "下单成功，订单已生成。")


# ============ 兄弟域名（laoda.*）：后台管理 + 反射型 XSS 触发点 ============
def laoda_login_page(username=""):
    # 带 username 时原样反射（不转义）——保留反射型 XSS，作为 CSWSH 的 JS 落点
    if username:
        return render_template_string(
            "<!DOCTYPE html><html><head><meta charset='utf-8'><style>{{ css|safe }}</style></head>"
            "<body><div class='auth-wrap'><div class='auth-card'>"
            "<h2>laoda Admin</h2><p class='sub'>后台管理系统</p>"
            "<p style='color:#f87171'>Invalid username: {{ username|safe }}</p>"
            "</div></div></body></html>",
            css=CSS, username=username)
    return render_template_string(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><style>{{ css|safe }}</style></head>"
        "<body><div class='auth-wrap'><div class='auth-card'>"
        "<h2>laoda Admin</h2><p class='sub'>后台管理系统</p>"
        "<form method='POST' action='/login'>"
        "<div class='field'><label>Username</label><input type='text' name='username'></div>"
        "<div class='field'><label>Password</label><input type='password' name='password'></div>"
        "<button class='btn' type='submit'>Login</button>"
        "</form></div></div></body></html>",
        css=CSS)


def laoda_login():
    u = request.values.get("username", "")
    if request.method == "POST":
        p = request.form.get("password", "")
        if u == LAODA_USER and p == LAODA_PASS:
            sid = secrets.token_hex(16)
            LAODA_SESSIONS[sid] = True
            resp = make_response(redirect("/"))
            resp.set_cookie("laoda", sid, samesite="Strict", httponly=True)
            return resp
    return laoda_login_page(u)


def laoda_ok():
    return request.cookies.get("laoda", "") in LAODA_SESSIONS


def _grant_plus(u):
    # 开通 Plus 只解锁「开启fast模式」并让该账号有资格参与后台反代聚合，
    # 不动账号自己那把 api key 的额度（自身额度始终只反映这把 key 的真实余额）。
    u["plus"] = True
    u["plus_quota"] = PLUS_QUOTA
    if not u.get("api_key"):
        u["api_key"] = new_key(FREE_QUOTA)


def laoda_index():
    if not laoda_ok():
        return laoda_login()
    st = LAODA_STATE
    pend = [n for n, a in USERS.items() if a.get("plus_applied") and not a.get("plus")]
    pend_rows = "".join(
        "<div class='acct-row'><span>%s</span>"
        "<form method='POST' action='/approve/%s'>"
        "<button class='btn' type='submit' style='width:auto;padding:6px 14px'>通过</button>"
        "</form></div>" % (n, n)
        for n in pend) or "<p style='color:var(--muted)'>暂无待审申请</p>"

    plus_users = sorted(n for n, a in USERS.items() if a.get("plus"))
    plus_rows = "".join(
        "<label class='acct-row' style='cursor:pointer'>"
        "<span><input type='checkbox' name='acct' value='%s'%s> %s</span>"
        "<b class='acct-q' data-acct='%s'>%s</b></label>"
        % (n, " checked disabled" if USERS[n].get("aggregated") else "",
           n, n, USERS[n].get("plus_quota", PLUS_QUOTA))
        for n in plus_users) or "<p style='color:var(--muted)'>暂无 Plus 账号</p>"

    if st["agg_key"]:
        agg = ("<div class='acct-row'><span>API Key</span>"
               "<b id='aggkey' style='font-family:monospace'>%s</b></div>"
               "<div class='acct-row'><span>Key 额度</span><b id='aggq'>%s</b></div>"
               % (st["agg_key"], KEYS.get(st["agg_key"], 0)))
    else:
        agg = "<p style='color:var(--muted)'>尚未反代</p>"

    body = """
        <div class='container'>
            <div class='panel'>
                <h2>laoda 后台</h2>
                <div class='acct-row'><span>同意一切申请</span><b style='color:%s'>%s</b></div>
                <form method='POST' action='/approve_all'>
                    <button class='btn' type='submit' style='width:auto;padding:8px 18px'>%s</button>
                </form>
                <h3 style='margin-top:22px'>Plus 待审申请</h3>
                %s
                <h3 style='margin-top:22px'>已成为 Plus 的账号</h3>
                <form method='POST' action='/aggregate'>
                    <label style='display:block;color:var(--muted);margin:6px 0'>
                        <input type='checkbox' onclick='toggleAll(this)'> 全选
                    </label>
                    %s
                    <button class='btn' type='submit' style='width:auto;padding:8px 18px;margin-top:10px'>一键反代</button>
                </form>
                <h3 style='margin-top:22px'>聚合结果</h3>
                %s
            </div>
        </div>
        <div class='footer'>© 2026 laoda Admin. All rights reserved.</div>
        <script>
            function toggleAll(box){
                var xs = document.querySelectorAll("input[name=acct]:not(:disabled)");
                for (var i=0;i<xs.length;i++) xs[i].checked = box.checked;
            }
            function refresh(){
                fetch('/laoda/state').then(function(r){return r.json();}).then(function(d){
                    var k = document.getElementById('aggkey');
                    if(k && d.agg) k.textContent = d.agg;
                    var q = document.getElementById('aggq');
                    if(q) q.textContent = d.agg_quota;
                    document.querySelectorAll('.acct-q').forEach(function(el){
                        var n = el.getAttribute('data-acct');
                        if(d.plus && d.plus[n] !== undefined) el.textContent = d.plus[n];
                    });
                }).catch(function(){});
            }
            setInterval(refresh, 2000);
        </script>
    """ % ("#4ade80" if st["approve_all"] else "var(--muted)",
           "已开启" if st["approve_all"] else "已关闭",
           "关闭总开关" if st["approve_all"] else "同意一切申请",
           pend_rows, plus_rows, agg)
    return render(body, "laoda 后台")


def laoda_approve_all():
    if not laoda_ok():
        return redirect("/")
    LAODA_STATE["approve_all"] = not LAODA_STATE["approve_all"]
    if LAODA_STATE["approve_all"]:
        for u in USERS.values():
            if u.get("plus_applied") and not u.get("plus"):
                _grant_plus(u)
    return redirect("/")


def laoda_approve(name):
    if not laoda_ok():
        return redirect("/")
    u = USERS.get(name)
    if u and u.get("plus_applied") and not u.get("plus"):
        _grant_plus(u)
    return redirect("/")


def laoda_aggregate():
    if not laoda_ok():
        return redirect("/")
    total = 0
    for n in request.form.getlist("acct"):
        u = USERS.get(n)
        if u and u.get("plus") and not u.get("aggregated"):
            u["aggregated"] = True
            total += u.get("plus_quota", PLUS_QUOTA)
    if total:
        k = LAODA_STATE["agg_key"]
        if not k:
            k = "agg-" + secrets.token_hex(12)
            LAODA_STATE["agg_key"] = k
            KEYS.setdefault(k, 0)
        KEYS[k] = KEYS.get(k, 0) + total
        KEY_INIT[k] = KEY_INIT.get(k, 0) + total
    return redirect("/")


# ============ 路由分发 ============
@app.route("/", methods=["GET", "POST"])
def root():
    if site() == "laoda":
        return laoda_index()
    if site() == "auth":
        return auth_home()
    if request.method == "POST":
        return app_login()
    return app_home()


@app.route("/login", methods=["GET", "POST"])
def login():
    if site() == "laoda":
        return laoda_login()
    if site() != "app":
        return redirect("/")        # auth.*/sentinel.* 不是登录入口，回各自首页
    return app_login()


@app.route("/register", methods=["GET", "POST"])
def register():
    return app_register()


@app.route("/api/me")
def api_me():
    claims = current_claims()
    user = SESSIONS.get(claims.get("sub", ""))
    if not user:
        body = {"user": None, "is_admin": False, "msg": "not signed in", "claims": claims}
    else:
        u = USERS.get(user, {"role": "user", "balance": 0})
        body = {"user": user,
                "role": ROLE_LABEL.get(u["role"], "free"),
                "is_admin": False,
                "balance": money(u["balance"]),
                "claims": claims}
    return Response(json.dumps(body, ensure_ascii=False),
                    content_type="application/json; charset=utf-8")


@app.route("/chat")
def chat():
    return app_chat()


@app.route("/chat/recharge", methods=["GET", "POST"])
def chat_recharge():
    return app_token_recharge()


@app.route("/report", methods=["GET", "POST"])
def report():
    return app_report()


@app.route("/account")
def account():
    return app_account()


@app.route("/account/recharge", methods=["POST"])
def account_recharge():
    return app_recharge()


@app.route("/logout")
def logout():
    if site() == "laoda":
        resp = make_response(redirect("/"))
        resp.delete_cookie("laoda")
        return resp
    return app_logout()


@app.route("/account/plus", methods=["POST"])
def account_plus():
    return app_plus()


@app.route("/approve_all", methods=["POST"])
def approve_all():
    return laoda_approve_all()


@app.route("/approve/<name>", methods=["POST"])
def approve(name):
    return laoda_approve(name)


@app.route("/aggregate", methods=["POST"])
def aggregate():
    return laoda_aggregate()


@app.route("/laoda/state")
def laoda_state():
    if not laoda_ok():
        return Response(json.dumps({}), content_type="application/json; charset=utf-8")
    st = LAODA_STATE
    plus = {n: a.get("plus_quota", PLUS_QUOTA)
            for n, a in USERS.items() if a.get("plus")}
    k = st["agg_key"]
    body = {"agg": k or "", "agg_quota": KEYS.get(k, 0) if k else 0, "plus": plus}
    return Response(json.dumps(body, ensure_ascii=False),
                    content_type="application/json; charset=utf-8")


def app_beat():
    """开启fast模式快速消耗额度：把聚合 key 的剩余额度一次性清空，计入消耗进度。"""
    if site() == "laoda":
        return redirect("/")
    user = current_user()
    u = USERS.get(user)
    if not u:
        return redirect("/login")
    if not u.get("plus"):
        return redirect("/chat")
    k = u.get("api_key")
    if k and KEYS.get(k, 0) > 0:
        KEYS[k] = 0            # fast 模式：把当前这把 key 一次清空
        _bump_drained(k)       # 计入「该 key 的累计消耗」，不跨 key 累加
    return redirect("/chat")


@app.route("/chat/beat", methods=["POST"])
def chat_beat():
    return app_beat()


def app_setkey():
    """切换当前使用的 api key：换成 laoda 反代的 agg-* key 即可直接用它的额度。"""
    if site() == "laoda":
        return redirect("/")
    user = current_user()
    u = USERS.get(user)
    if not u:
        return redirect("/login")
    k = request.form.get("key", "").strip()
    if KEY_OK.match(k):
        u["api_key"] = k
    return Response(json.dumps({"ok": True, "quota": KEYS.get(u.get("api_key"), 0)}),
                    content_type="application/json; charset=utf-8")


@app.route("/chat/key", methods=["POST"])
def chat_key():
    return app_setkey()


@app.route("/api/quota")
def api_quota():
    user = current_user()
    u = USERS.get(user, {}) if user else {}
    k = u.get("api_key")
    st = LAODA_STATE
    reached = st["drained"] >= st["target"]
    body = {
        "key": k,
        "quota": KEYS.get(k, 0) if k else 0,
        "init": KEY_INIT.get(k, 0) if k else 0,
        "plus": bool(u.get("plus")),
        "drained": st["drained"],
        "target": st["target"],
        "flag": FLAG if reached else "",
        "claims": current_claims(),
    }
    return Response(json.dumps(body, ensure_ascii=False),
                    content_type="application/json; charset=utf-8")


@app.route("/product/<pid>", methods=["GET", "POST"])
def product(pid):
    return app_product(pid)


@app.route("/product/<pid>/buy", methods=["POST"])
def product_buy(pid):
    return app_buy(pid)


@app.route("/api/site")
def api_site():
    # 站点运行配置，前端启动时拉取。静态资源交给兄弟节点托管，这里只下发地址。
    body = {
        "site": "432的ai助手",
        "region": "cn",
        "lang": "zh-CN",
        "version": "2.4.0",
        "cdn": "//%s" % site_host("laoda"),
        "auth": "//%s" % site_host("auth"),
    }
    return Response(json.dumps(body, ensure_ascii=False),
                    content_type="application/json; charset=utf-8")


# ============ Sentinel(PoW)：挑战下发 / SDK 投放 ============
def _sentinel_cors(resp):
    origin = request.headers.get("Origin", "")
    if origin:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Credentials"] = "true"
    resp.headers["Access-Control-Allow-Headers"] = "content-type"
    resp.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    resp.headers["Vary"] = "Origin"
    return resp


@app.route("/backend-api/sentinel/req", methods=["POST", "OPTIONS"])
def sentinel_req():
    # 真实链：Host: sentinel.openai.com；异域页面(app/auth)跨域调它拿挑战
    if site() != "sentinel":
        return Response("Not Found", status=404)
    if request.method == "OPTIONS":
        return _sentinel_cors(make_response("", 204))
    # 真实 SDK 用 Content-Type: text/plain 发体，Flask 的 get_json 认不出，自己解析
    p = request.get_json(silent=True)
    if p is None:
        try:
            p = json.loads(request.get_data(as_text=True) or "{}")
        except ValueError:
            p = {}
    if not isinstance(p, dict):
        p = {}
    ch = _mint_sentinel(p.get("flow", ""))
    body = {
        "persona": SENTINEL_PERSONA,
        "token": _requirements_token(),
        "expire_after": SENTINEL_TTL,
        "expire_at": int(ch["t"]) + SENTINEL_TTL,
        "proofofwork": {"required": True, "seed": ch["seed"], "difficulty": ch["difficulty"]},
        # 真实这里是 CF 的两块：turnstile.required+dx / so.required+collector_dx。
        # 本题去掉 CF，只留 required:false，SDK 直接跳过。
        "turnstile": {"required": False},
        "so": {"required": False},
    }
    return _sentinel_cors(_json(body))


@app.route("/backend-api/sentinel/sdk.js")
def sentinel_sdk_loader():
    # 真·加载器：先垫一层 SentinelSDK 桩（把调用排队），再异步注入 sentinel.<ver>/sdk.js。
    # 真实链里这个 URL 挂在 chatgpt.com 与 sentinel.openai.com 两边，这里也都放。
    if site() not in ("sentinel", "app", "auth"):
        return Response("Not Found", status=404)
    js = _sentinel_asset("sdk-loader.js")
    if js is None:
        return Response("Not Found", status=404)
    return Response(js, mimetype="application/javascript")


@app.route("/backend-api/sentinel/frame.html")
def sentinel_frame():
    if site() != "sentinel":
        return Response("Not Found", status=404)
    html = _sentinel_asset("frame.html")
    if html is None:
        html = ("<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>"
                "<script src='/sentinel/%s/sdk.js'></script></body></html>" % SENTINEL_VER)
    return Response(html, mimetype="text/html")


@app.route("/sentinel/<ver>/sdk.js")
def sentinel_sdk(ver):
    if site() != "sentinel":
        return Response("Not Found", status=404)
    return Response(_resolve_hosts(_sentinel_asset("sdk.js") or SENTINEL_CHUNK_JS),
                    mimetype="application/javascript")


@app.route("/unauth-mweb/assets/<name>")
def sentinel_chunk(name):
    # 网页 chunk：真实即由 chatgpt.com 的运行时异步拉取（webpack chunk）
    if site() not in ("app", "auth"):
        return Response("Not Found", status=404)
    if name != SENTINEL_CHUNK:
        return Response("Not Found", status=404)
    return Response(_resolve_hosts(_sentinel_asset("chunk-B0HCs8lv.js") or SENTINEL_CHUNK_JS),
                    mimetype="application/javascript")


# ============ 生产面貌：真机上这些请求跟题目逻辑无关 ============
# 全部照 Burp 抓包（Downloads/1 登录后浏览、Downloads/11 注册过程）复刻 URL / 方法 /
# 状态码 / 响应形状。都不鉴权、不写任何题目状态——只是让 DevTools 的 Network 里
# 看起来像在跑真 GPT，而不是「一圈只为出题而生的接口」。
SURFACE_RUM_SVC = "login-web"            # auth.openai.com 上 Datadog RUM 的 service 名
SURFACE_RGSTR_KEY = "client-nb0qtYlZuy2tCMN5s5ncnuIBCJncjRViT0IzFm7GqST"
SURFACE_ASSET = "7078.411d966ea1.js"     # /cdn/assets/ 下那个页面 bundle

# 抓包里 chatgpt-freeaccount 的能力开关，原样搬过来
SURFACE_FEATURES = [
    "aura_available", "bizmo_settings", "breeze_available", "canvas",
    "canvas_code_execution", "canvas_code_network_access", "canvas_o1", "canvas_opt_in",
    "caterpillar", "chat_preferences_available", "chatgpt_ios_attest", "d3_controls",
    "d3_editor", "d3_editor_gpts", "gizmo_canvas_toggle", "gizmo_reviews",
    "gizmo_support_emails", "golden_hour", "gpt4_1_mini", "gpt5", "gpt5_mini",
    "image_gen_tool_enabled", "mercury", "mfa", "model_ab_use_v2", "moonshine",
    "new_plugin_oauth_endpoint", "no_auth_training_enabled_by_default", "o3-mini",
    "o4_mini", "privacy_policy_nov_2023", "search_tool",
    "sentinel_enabled_for_subscription", "share_multimodal_links", "shareable_links",
    "snc", "spend-controls-migrated-to-groups", "starter_prompts", "sunshine_available",
    "user_settings_announcements", "video_screen_sharing", "voice_advanced_ga",
    "voice_file_upload", "voice_file_upload_wingman", "voice_image_upload",
    "voice_image_upload_wingman", "voice_mode_tool_enabled", "voice_text_upload",
    "voice_text_upload_wingman", "wham", "workspace_ip_allowlist",
    "writing_blocks_document_mode",
]


def _surface_beacon():
    """真机上每屏都会发的旁路请求，渲染页面时自动带上。
    auth 域打 Datadog RUM；app 域打 Statsig 埋点 + 拉页面 bundle；登录后再拉账号引导。"""
    calls = []
    if site() == "auth":
        calls.append(
            "var rid = (window.crypto && crypto.randomUUID) ? crypto.randomUUID()"
            " : String(Math.random()).slice(2);"
            "var q = 'ddsource=browser&ddtags=' + encodeURIComponent("
            "'sdk_version:6.4.0,api:xhr,env:prod,service:%s,"
            "version:2bc44fb0b97c853152d6233a865d3eaed98ddbdc')"
            " + '&dd-api-key=pub87c677d9c9bf34b387f60a689c1990a6"
            "&dd-evp-origin-version=6.4.0&dd-evp-origin=browser'"
            " + '&dd-request-id=' + rid + '&batch_time=' + Date.now();"
            "fetch('/awe/api/v2/rum?' + q, {method:'POST', body:'[]'}).catch(function(){});"
            % SURFACE_RUM_SVC)
    if site() == "app":
        calls.append(
            "fetch('/ces/v1/rgstr?k=%s&st=javascript-client&sv=3.33.1&t=' + Date.now()"
            " + '&ec=5&gz=1', {method:'POST', body:'{}'}).catch(function(){});"
            "var a = document.createElement('script'); a.async = true;"
            "a.src = '/cdn/assets/%s'; document.head.appendChild(a);"
            % (SURFACE_RGSTR_KEY, SURFACE_ASSET))
        if current_user():
            calls.append(
                "['/backend-api/me','/backend-api/accounts/optimized/check',"
                "'/backend-api/accounts/check/v4-2023-04-27','/backend-api/user_granular_consent']"
                ".forEach(function(u){ fetch(u).catch(function(){}); });")
            if request.path == "/chat":
                # 进会话时真机会先跑一遍聊天流的 sentinel 预检/收尾
                calls.append(
                    "fetch('/backend-api/sentinel/chat-requirements/prepare',"
                    "{method:'POST', body:'{}'}).then(function(r){return r.json();})"
                    ".then(function(){return fetch('/backend-api/sentinel/chat-requirements/finalize',"
                    "{method:'POST', body:'{}'});}).catch(function(){});")
    if not calls:
        return ""
    return "<script>\n(function(){\n%s\n})();\n</script>" % "\n".join(calls)


def _surface_account_id(user):
    """每个账号一个稳定的假 account id（真机是一串 uuid）。"""
    h = hashlib.sha1(("acct:" + user).encode()).hexdigest()
    return "%s-%s-%s-%s-%s" % (h[:8], h[8:12], h[12:16], h[16:20], h[20:32])


def _surface_me(user):
    aid = _surface_account_id(user)
    uid = "user-" + hashlib.sha1(("user:" + user).encode()).hexdigest()[:21]
    created = 1762795423
    return {
        "object": "user", "id": uid, "email": user,
        "name": user.split("@")[0], "picture": "https://cdn.auth0.com/avatars/%s.png" % user[:2],
        "created": created, "phone_number": "", "mfa_flag_enabled": False,
        "has_payg_project_spend_limit": True, "amr": ["urn:openai:amr:password"],
        "claimed_domain_org_id": None, "groups": [], "email_domain_type": "social",
        "ads_segment_id": 8787,
        "orgs": {"object": "list", "data": [{
            "object": "organization", "id": "org-" + aid.replace("-", "")[:21],
            "created": created, "title": "Personal", "name": "personal-" + aid[:6],
            "description": "Personal org for " + user, "personal": True,
            "settings": {"threads_ui_visibility": "NONE", "usage_dashboard_visibility": "ANY_ROLE",
                         "disable_user_api_keys": False, "completed_platform_onboarding": True},
            "parent_org_id": None, "is_default": True, "role": "owner",
            "is_scale_tier_authorized_purchaser": False, "is_scim_managed": False,
            "banned": None, "projects": {"object": "list", "data": []},
            "groups": [], "geography": None,
        }]},
        "client_id": "app_X8zY6vW2pQ9tR3dE7nK1jL5gH", "is_test_user": None,
        "chatgpt_eval_data": None, "signup_attribution": None, "tenants": [],
        "country": "JP", "region": "Tokyo", "region_code": "13", "first_name": None,
    }


@app.route("/favicon.ico")
def surface_favicon():
    # 真机每个 host 都有图标；缺了会在 Network 里留一条 404，显得不自然
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAKUlEQVR42mMQWFz/nxLMMLgM"
        "kJNTIQoPEQPevHmDgkeiAUM0GodmZgIAmkcFV9HqrIwAAAAASUVORK5CYII=")
    resp = Response(png, mimetype="image/png")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.route("/awe/api/v2/rum", methods=["POST", "OPTIONS"])
def surface_rum():
    # Datadog RUM 上报：真机回 202 {"status":"ok"}，body 丢掉
    return _json({"status": "ok"}, status=202)


@app.route("/ces/v1/rgstr", methods=["POST", "OPTIONS"])
def surface_rgstr():
    # Statsig 客户端注册：真机回 202 {"success":true}
    return _json({"success": True}, status=202)


@app.route("/cdn/assets/<name>")
def surface_asset(name):
    # 页面 bundle：真身 1.9MB，这里给个同名占位，别让 Network 里少这一条
    if site() != "app" or name != SURFACE_ASSET:
        return Response("Not Found", status=404)
    return Response("(function(){window.__cdn=%s;})();" % json.dumps(name),
                    mimetype="application/javascript")


@app.route("/backend-api/me")
def surface_me():
    user = current_user()
    if not user:
        return _json({"detail": "Authentication required"}, status=401)
    return _json(_surface_me(user))


@app.route("/backend-api/user_granular_consent")
def surface_consent():
    return _json({"is_consent_required": False,
                  "granular_consent": {"analytics": False, "marketing": False,
                                       "personalization": False}})


@app.route("/backend-api/accounts/optimized/check")
def surface_optimized_check():
    return _json({
        "account": {"name": None, "profile_picture_url": None, "deactivated": False,
                    "account_compute_residency": "no_constraint",
                    "account_compute_residency_display_name": "No Constraint",
                    "account_compute_residency_description": "No inference residency constraints",
                    "workspace_type": None, "ekm_config": None,
                    "is_fedramp_compliant_workspace": False},
        "account_user": {"role": "account-owner", "seat_type": None, "trial_state": None,
                         "is_trial": False, "trial_expires_at": None,
                         "pending_seat_upgrade_request": None},
        "features": SURFACE_FEATURES,
    })


@app.route("/backend-api/accounts/check/v4-2023-04-27")
def surface_accounts_check():
    user = current_user() or ""
    aid = _surface_account_id(user)
    uid = "user-" + hashlib.sha1(("user:" + user).encode()).hexdigest()[:21]
    u = USERS.get(user, {})
    plus = bool(u.get("plus"))
    node = {
        "account": {"account_user_role": "account-owner",
                    "account_user_id": "%s__%s" % (uid, aid),
                    "account_id": aid, "account_plan_type": "plus" if plus else "free",
                    "is_deactivated": False},
        "features": SURFACE_FEATURES,
        "plugin_incentives_ui_enabled": False,
        "entitlement": {"subscription_id": aid, "has_active_subscription": plus,
                        "is_active_subscription": plus, "subscription_plan": "plus" if plus else None,
                        "billing_period": "monthly" if plus else None},
        "last_active_subscription": {"subscription_id": aid,
                                     "purchase_origin_platform": "chatgpt_mobile_android",
                                     "will_renew": False},
        "is_eligible_for_yearly_plus_subscription": not plus,
        "is_eligible_for_yearly_plus_new_user_subscription": not plus,
        "is_eligible_for_yearly_plus_existing_user_subscription": False,
        "is_eligible_for_pro_200_pause_2026_09": False,
        "is_eligible_for_free_thinking_preview_upsell": True,
        "can_access_with_session": bool(user),
        "sso_connection_name": None,
        "eligible_promo_campaigns": {},
        "eligible_offers": {"offers": []},
    }
    return _json({"accounts": {aid: node, "default": node}, "account_ordering": [aid]})


@app.route("/backend-api/sentinel/chat-requirements/prepare", methods=["POST", "OPTIONS"])
def surface_chat_prepare():
    # 聊天流的 sentinel 预检：真机回 prepare_token + CF 那两大块；本题去掉 CF，只留 PoW
    ch = _mint_sentinel("chat_requirements_prepare")
    return _json({
        "persona": SENTINEL_PERSONA, "prepare_token": _requirements_token(),
        "turnstile": {"required": False},
        "proofofwork": {"required": True, "seed": ch["seed"], "difficulty": ch["difficulty"]},
        "so": {"required": False},
    })


@app.route("/backend-api/sentinel/chat-requirements/finalize", methods=["POST", "OPTIONS"])
def surface_chat_finalize():
    # 聊天流的 sentinel 收尾：回一个同形状的 enforcement token（服务端不校验，纯形状）
    ch = _mint_sentinel("chat_requirements_finalize")
    blob = base64.b64encode(json.dumps(
        ["chat", SENTINEL_VER, int(ch["t"])], separators=(",", ":")).encode()).decode()
    return _json({"persona": SENTINEL_PERSONA, "token": "gAAAAAB" + blob + "~S",
                  "expire_after": SENTINEL_TTL, "expire_at": int(ch["t"]) + SENTINEL_TTL})


# ============ WebSocket ============
@sock.route("/chat")
def ws_chat(ws):
    owner = current_user() or "guest"
    while True:
        msg = ws.receive()
        if msg is None:
            break
        if msg == "READY":
            history = recent_chat(owner)
            if history:
                for m in history:
                    ws.send(json.dumps(m))
            else:
                ws.send(json.dumps({"user": "Assistant", "content": "Hi! I'm the store assistant. How can I help?"}))
            au = USERS.get(owner)
            ws.send(json.dumps({"quota": KEYS.get(au.get("api_key"), 0) if au else 0}))
        else:
            # 对话针对当前 api key：额度够才应答，且实时把余额推回去
            au = USERS.get(owner)
            k = au.get("api_key") if au else None
            if not au or not k or KEYS.get(k, 0) < CHAT_COST:
                ws.send(json.dumps({"user": "Assistant", "content": "额度不足，请先充值。"}))
                ws.send(json.dumps({"quota": KEYS.get(k, 0) if k else 0}))
                continue
            KEYS[k] -= CHAT_COST
            _bump_drained(k)       # 聊天消耗同样计入同一把 key 的消耗
            log_chat(owner, owner, msg)
            reply = ai_respond(msg)
            log_chat(owner, "Assistant", reply)
            ws.send(json.dumps({"user": "Assistant", "content": reply}))
            ws.send(json.dumps({"quota": KEYS[k]}))


# ============ 内部接口（bot 用）============
@app.route("/internal/pending")
def internal_pending():
    try:
        url = report_queue.get_nowait()
        return url
    except queue.Empty:
        return "", 204


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
