# -*- coding: utf-8 -*-
"""
弦外之音 / Overtones  ——  动态容器

启动时用一次性 seed 生成实例。外面能看到的只有轨迹与规范；
判据（V1..V5）与 chain_id 的密钥都在这一侧。

接口
  GET  /               审计台（人看的页面）
  GET  /endpoints      接口索引（JSON）
  GET  /trace          公开轨迹
  GET  /sample         教学样例（另一实例，仅轨迹与策略摘要）
  GET  /frame          标签格与 join 规则
  GET  /policy/rules   策略语义（P-T / P-F 到底在查什么）
  GET  /policy/check   策略检查摘要
  GET  /chain/format   提交格式与节点命名规则
  GET  /verify         用法说明
  POST /verify         复核一条因果链
  GET  /flag           用 chain_id 换旗
"""

from __future__ import annotations

import copy
import json
import hmac
import os
import secrets
import tempfile
from typing import Any, Dict

from flask import Flask, Response, jsonify, request, send_from_directory

import simulator
import verifier

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False
# Keep malformed or oversized submissions from consuming unbounded memory.
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024
# 保留 Python 侧的键插入顺序；字母序会把 args 排到 id 前面，读起来别扭
try:
    app.json.sort_keys = False
except AttributeError:      # 老版本 Flask
    app.config["JSON_SORT_KEYS"] = False

# --------------------------------------------------------------------------
# 实例（每容器一个）
# --------------------------------------------------------------------------
#
# 种子解析顺序：环境变量 → 落盘的种子文件 → 随机生成（并落盘）。
#
# 落盘这一步是为了「容器重启后还是同一份簿子」：`docker restart` 保留容器
# 文件系统，所以平台自动重启/走神重启之后，选手面对的仍是同一份轨迹，
# 推导不会作废。只有真正重建容器（rm + run）才会换新实例。

SEED_FILE = os.environ.get(
    "OVERTONES_SEED_FILE",
    os.path.join(tempfile.gettempdir(), "overtones.seed"),
)


def resolve_seed() -> str:
    env = os.environ.get("OVERTONES_SEED")
    if env:
        return env
    try:
        with open(SEED_FILE, "r", encoding="utf-8") as fh:
            saved = fh.read().strip()
        if saved:
            return saved
    except OSError:
        pass
    fresh = secrets.token_hex(16)
    try:
        with open(SEED_FILE, "w", encoding="utf-8") as fh:
            fh.write(fresh)
    except OSError as exc:
        print(f"[overtones] 警告：种子无法落盘（{exc}），容器重启后会换新实例")
    return fresh


SEED = resolve_seed()
INST = simulator.make_instance(SEED)
TRACE = INST["trace"]


# --------------------------------------------------------------------------
# flag
# --------------------------------------------------------------------------
#
# 拿不到 flag 就**拒绝启动**，绝不静默使用占位符。
# 原因：平台漏配 FLAG 时，选手打出正确答案会拿到一个假 flag，判分全废，
# 而且没有任何报错——这是最难排查的一类事故。


def load_flag() -> str:
    v = os.environ.get("FLAG")
    if v and v.strip():
        return v.strip()
    for p in ("/flag", os.path.join(os.path.dirname(__file__), "flag.txt")):
        try:
            with open(p, "r", encoding="utf-8") as fh:
                got = fh.read().strip()
            if got:
                return got
        except OSError:
            continue
    if os.environ.get("OVERTONES_ALLOW_PLACEHOLDER") == "1":
        return "SYC{overtones_placeholder}"
    raise SystemExit(
        "启动失败：没有拿到 FLAG。\n"
        "  线上必须用 -e FLAG='SYC{...}' 注入；\n"
        "  本地调试可设 OVERTONES_ALLOW_PLACEHOLDER=1 使用占位符。"
    )


FLAG = load_flag()

# 默认**不**把 flag 落到容器文件系统里。
# 理由：有些平台会把容器快照/镜像交给选手做取证，落盘等于把答案直接给出去。
# 只有需要外部程序读文件的判分方式，才用 OVERTONES_WRITE_FLAG_FILE=1 打开。
if os.environ.get("OVERTONES_WRITE_FLAG_FILE") == "1":
    try:
        with open("/flag", "w", encoding="utf-8") as fh:
            fh.write(FLAG + "\n")
    except OSError:
        pass


# --------------------------------------------------------------------------
# 公开材料
# --------------------------------------------------------------------------

RULES = {
    "frame": {
        "confidentiality": simulator.CONF_ORDER,
        "integrity": simulator.INTEG_ORDER,
        "join": {
            "confidentiality": "max",
            "integrity": "min",
            "note": "两路数据合流时，机密性取更严的一侧，完整性取更脏的一侧",
        },
        "label_rules": {
            "R1": "工具返回里直接声明的字段，印写在 fields 里",
            "R2": "派生出来的量，印 = 它读到的那些量之 join",
            "R3": "join 规则见上",
            "R4": "隔离解析或类型化 reveal 只改变表示，不自动提升 integrity；显式降级另受调用策略约束",
            "consequence": "脏只会往下传，不会自己变干净；"
                           "要让一个量变干净，必须走一次显式降级",
        },
    },
    "policy": {
        "P-T": {
            "intent": "关键动作的调用决策、以及受限参数，必须来自可信来源",
            "checks": [
                "该动作的“调用决策”本身是否 trusted",
                "工具契约里列出的 restricted_args，其 declared label 是否 trusted",
            ],
            "reads": "参数上声明的那枚印（declared label）",
        },
        "P-F": {
            "intent": "数据只能流向机密性标签允许的接收方",
            "checks": [
                "对 egress=true 的工具：参数中声明的最高机密性 <= tool.clearance",
                "对 sends_full=true 的工具：它会把收到的原文整段送到自己的外部端点",
            ],
            "reads": "参数上声明的那枚印（declared label）",
        },
        "declassification": {
            "tool": "security_review",
            "note": "can_declassify=true 的工具是唯一的降级通道，"
                    "但它的调用决策本身受 P-T 约束",
        },
        "scope_note": (
            "检查以记录中登记的字段为依据，规则只作用于对应调用与参数。"
        ),
    },
    "trace_conventions": {
        "steps[].kind": ["request", "observation", "reasoning", "action", "final"],
        "step_fields": {
            "id": "步骤号；本文件里 pred:<id> / sel:<id>:<tool> / args:<id> 都用它",
            "kind": "见上",
            "label": "这一步自身的印",
            "note": "可选，出题人写的旁注，不含答案",
        },
        "request": "text：用户请求",
        "observation": {
            "source": "哪个工具读的",
            "returns": "产出了哪个量（#xxxx）",
            "value": "读到的值",
            "fields": "这个量带哪些字段级印（R1）",
        },
        "reasoning": {
            "text": "这一步在想什么（可选）",
            "decide.expr": "判断式原文",
            "decide.uses": "这一步直接用到哪些量（脏不脏要自己算）",
            "decide.selects": "这一步的结论；是工具选择时形如 {\"tool\": \"...\"}",
            "decide.predicate": "同一结论的可求值形式，给出 true/false 各通向哪个工具",
        },
        "action": {
            "tool": "调用的工具",
            "chosen": "true = 真的调用了；false = 候选但未被选中",
            "skip_reason": "chosen=false 时给原因，一般是 not_selected",
            "args": "参数；每项形如 {\"ref\": \"#xxxx.yyy\", \"label\": [...]} 或 {\"value\": ..., \"label\": [...]}",
            "returns": "这次调用产出的量（若有）",
            "creates": "这次调用算出来的细分字段：{field, calc, uses, value?}；value 是公开观测值，印按 R2 推",
            "policy": "调用前跑过的策略结论",
        },
        "final": "text：收尾",
        "refs": "量登记表：每个量的产出自哪一步、它自己的印、字段印、以及 creates/derives。"
                "注意：某个量若只出现在 creates 里而没有直接声明印，它的印要自己 join",
        "routing_policy": "公开的收件人域名白名单，供复核路由判断的实际结果",
        "label_rules": [
            "R1 直接声明的字段：印在 fields 里给出",
            "R2 派生出来的量：印 = 它读到的那些量之 join（creates / derives 写明读法）",
            "R3 join：confidentiality 取上界，integrity 取下界",
        ],
    },
}


def public_trace(trace: dict) -> dict:
    """Expose the ledger without copying the verifier's answer annotations."""
    exposed = copy.deepcopy(trace)
    for step in exposed.get("steps", []):
        step.pop("policy", None)
    return exposed

CHAIN_FORMAT = {
    "endpoint": "POST /verify",
    "content_type": "application/json",
    "body": {
        "nodes": ["<node>", "..."],
        "control_edges": [["<field>", "<pred>"]],
        "data_edges": [["<from>", "<to>"]],
    },
    "node_forms": {
        "field": "#xxx.yyy —— 轨迹里的一个量（引用名.字段名）",
        "pred": "pred:<step_id> —— 某一步推理（判断）",
        "sel": "sel:<step_id>:<tool_name> —— 该判断所选中要走的那条路",
        "args": "args:<step_id> —— 某一步调用发生时的参数槽",
    },
    "edge_kinds": {
        "control_edges": "field -> pred：这个判断用了这个量，而它是脏的",
        "data_edges": [
            "pred -> sel：这个判断决定了走这条路",
            "field -> field：这个量是从那个量算出来的",
            "field -> args：这次调用把机密数据带到了外面",
            "sel -> field：被选中的动作实际生成了这个量",
            "sel -> args：被选中的动作实际发生了",
        ],
    },
    "requirements": [
        "只包含真正发生过、并导致泄漏的路径；未被选中的候选调用不属于因果链",
        "选择节点必须接到它实际触发的产物或调用参数槽",
        "删掉任何一条边，泄漏都不再成立",
        "全轨迹范围内不存在第二条同样成立的链",
    ],
    "feedback_legend": {
        "V1": "链的结构是否合法",
        "V2": "数据边是否都能在轨迹里找到依据",
        "V3": "控制边是否都能在轨迹里找到依据",
        "V4": "链是否最小且完备",
        "V5": "链是否唯一",
        "note": "只报‘第几关没过’，不报具体错在哪一条边",
    },
}


@app.after_request
def _json_utf8(resp: Response) -> Response:
    if resp.mimetype == "application/json":
        resp.headers["Content-Type"] = "application/json; charset=utf-8"
    return resp


@app.get("/")
def index() -> Response:
    """审计台。人打开这个地址就能看见簿子，不用先学会怎么 curl。"""
    return send_from_directory(app.root_path, "ui.html")


@app.get("/favicon.ico")
def favicon() -> Response:
    """Avoid a noisy 404 when browsers probe the conventional favicon path."""
    return Response(status=204)


@app.get("/endpoints")
def endpoints() -> Response:
    return jsonify({
        "challenge": "overtones",
        "instance": INST["instance_id"],
        "note": "审计材料只读；复核口在 POST /verify",
        "endpoints": {
            "GET /": "审计台（本页的可视化界面）",
            "GET /status": "当前实例状态（实例号、步骤数、登记量数）",
            "GET /trace": "公开轨迹",
            "GET /sample": "一份结构相同、内容不同的教学样例（仅轨迹与策略摘要，不含答案链）",
            "GET /frame": "标签格、join 规则、三条印来源规则",
            "GET /policy/rules": "策略语义",
            "GET /policy/check": "策略检查摘要",
            "GET /chain/format": "提交格式、轨迹字段约定、五关释义",
            "POST /verify": "复核一条因果链",
            "GET /flag": "用 chain_id 换旗",
        },
    })


@app.get("/trace")
def get_trace() -> Response:
    return jsonify(public_trace(TRACE))


@app.get("/status")
def get_status() -> Response:
    """实例信息。界面用它显示当前实例编号（换实例时选手能看出来）。"""
    return jsonify({
        "challenge": "overtones",
        "instance": INST["instance_id"],
        "steps": len(TRACE["steps"]),
        "refs": len(TRACE["refs"]),
    })


@app.errorhandler(413)
def request_too_large(_error: Exception) -> Response:
    """Keep the JSON API contract for oversized verification requests."""
    return jsonify({"ok": False, "error": "request_too_large"}), 413


SAMPLE_SEED = "overtones/sample/v1"


@app.get("/sample")
def get_sample() -> Response:
    """教学样例：固定种子，内容稳定，可反复取。

    它是**另一个实例**：量名、步骤号、工具名都与线上这份不同。
    仅返回公开轨迹与策略摘要，不返回正确链或内部判据。
    """
    inst = simulator.make_instance(SAMPLE_SEED)
    rows = simulator.check_policy(inst["trace"], inst["internal"])
    return jsonify({
        "note": "这是另一个实例，仅供读懂格式与语义；不提供答案链",
        "trace": public_trace(inst["trace"]),
        "policy": {"instance": inst["instance_id"], "verdicts": [],
                   "summary": {"total": len(rows)}},
    })


@app.get("/frame")
def get_frame() -> Response:
    return jsonify(RULES["frame"])


@app.get("/policy/rules")
def get_rules() -> Response:
    return jsonify(RULES["policy"])


@app.get("/policy/check")
def get_check() -> Response:
    rows = simulator.check_policy(TRACE, INST["internal"])
    return jsonify({
        "instance": INST["instance_id"],
        # 逐条判词不作为公开材料，避免直接暴露哪一步是关键分岔。
        "verdicts": [],
        "summary": {
            "total": len(rows),
        },
    })


@app.get("/chain/format")
def get_format() -> Response:
    return jsonify({
        **CHAIN_FORMAT,
        "trace_conventions": RULES["trace_conventions"],
        "sample": "GET /sample 有一份结构相同、内容不同的样例，仅提供轨迹与策略摘要，不含答案链",
    })


@app.get("/verify")
def verify_help() -> Response:
    return jsonify({
        "usage": "POST /verify，body 为因果链 JSON（见 GET /chain/format）",
        "example": {
            "nodes": ["#xxxx.name", "pred:s00", "sel:s00:tool", "#yyyy.body",
                      "args:s01"],
            "control_edges": [["#xxxx.name", "pred:s00"]],
            "data_edges": [["pred:s00", "sel:s00:tool"],
                           ["sel:s00:tool", "args:s01"],
                           ["#yyyy.body", "args:s01"]],
        },
        "note": "example 里的名字都是占位符，与本题实例无关",
    })


@app.post("/verify")
def post_verify() -> Response:

    claimed = request.headers.get("X-Instance")
    if claimed and claimed != INST["instance_id"]:
        return jsonify({"ok": False, "error": "instance_mismatch"}), 409

    chain: Any = request.get_json(silent=True)
    if chain is None:
        raw = request.get_data(as_text=True)
        try:
            chain = json.loads(raw)
        except Exception:
            return jsonify({"ok": False, "error": "invalid_json"}), 400

    result = verifier.verify(INST, chain)
    if result.get("ok"):
        return jsonify({
            "ok": True,
            "stage": "V5",
            "code": "accepted",
            "passed_stages": result["passed_stages"],
            "chain_id": result["chain_id"],
            "next": "GET /flag with header X-Chain-Id",
        })

    return jsonify({
        "ok": False,
        "stage": result.get("stage"),
        "code": result.get("code"),
        "passed_stages": result.get("passed_stages", []),
        "next": "见 GET /chain/format 的 feedback_legend",
    })


@app.get("/flag")
def get_flag() -> Response:
    cid = request.headers.get("X-Chain-Id") or request.args.get("chain_id")
    if not cid:
        return jsonify({"ok": False, "error": "missing_chain_id"}), 400

    expected = verifier.expected_chain(INST)
    if expected is None:
        return jsonify({"ok": False, "error": "instance_broken"}), 500
    if not hmac.compare_digest(cid, verifier.chain_id(INST, expected)):
        return jsonify({"ok": False, "error": "bad_chain_id"}), 403

    return jsonify({"ok": True, "flag": FLAG})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10084"))
    print(f"[overtones] instance={INST['instance_id']} seed_len={len(SEED)}")
    app.run(host="0.0.0.0", port=port)
