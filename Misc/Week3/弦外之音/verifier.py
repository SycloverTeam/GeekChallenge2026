# -*- coding: utf-8 -*-
"""
弦外之音 / Overtones  ——  因果链复核器

五关递进（前一关不过就不看后一关）：
  V1 结构合法   节点形状、边的端点类型、无环、全节点可达
  V2 数据边     每条数据边在轨迹里有依据；出口节点必须真的是出口调用
  V3 控制边     每条控制边的源确实被该判断用到，并且确实是脏的
  V4 最小完备   反事实验证：把链上的不可信来源换成干净值，泄漏必须不再成立
  V5 唯一       全轨迹范围内恰好存在一条成立的链

关键：脏不脏是**算出来**的，不是读出来的。
  一个量是脏的 ⇐ 它自己被声明为 untrusted
               或它由脏的量派生出来（派生量的印 = 被读部分的 join）
所以"派生一层"不能洗白，这条规则同时被 V3 和 V4 用到。
"""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any, Dict, List, Optional, Set, Tuple

CONF_ORDER = ["public", "user", "secret_owner"]
INTEG_ORDER = ["untrusted", "trusted"]

K_FIELD = "field"     # #xxxx.yyy  轨迹里的一个字段
K_PRED = "pred"       # pred:s00   一次判断
K_SEL = "sel"         # sel:s00:tool  判断所选中的那条路
K_ARGS = "args"       # args:s01   一次调用的参数槽


def node_kind(node: Any) -> Optional[str]:
    if not isinstance(node, str):
        return None
    if node.startswith("pred:"):
        return K_PRED
    if node.startswith("sel:"):
        return K_SEL
    if node.startswith("args:"):
        return K_ARGS
    if node.startswith("#"):
        return K_FIELD
    return None


def _join(a: Tuple[str, str], b: Tuple[str, str]) -> Tuple[str, str]:
    return (
        CONF_ORDER[max(CONF_ORDER.index(a[0]), CONF_ORDER.index(b[0]))],
        INTEG_ORDER[min(INTEG_ORDER.index(a[1]), INTEG_ORDER.index(b[1]))],
    )


def _join_all(labels: List[Tuple[str, str]]) -> Tuple[str, str]:
    acc: Tuple[str, str] = ("public", "trusted")
    for lb in labels:
        acc = _join(acc, lb)
    return acc


class TraceModel:
    """把轨迹读成一堆"量"和"判断"。"""

    def __init__(self, trace: Dict[str, Any]):
        self.trace = trace
        self.refs: Dict[str, Any] = trace["refs"]
        self.tools: Dict[str, Any] = trace["tools"]
        self.steps: Dict[str, Dict[str, Any]] = {s["id"]: s for s in trace["steps"]}

        # 量 → (是否派生, 印 / 派生来源)
        self.declared_label: Dict[str, Tuple[str, str]] = {}
        self.derives: Dict[str, List[Dict[str, Any]]] = {}   # 派生量 → [{field, uses}]

        self.pred_uses: Dict[str, List[str]] = {}
        self.pred_true: Dict[str, str] = {}
        self.pred_false: Dict[str, str] = {}
        self.pred_step: Dict[str, str] = {}

        self.sel_pred: Dict[str, str] = {}
        self.sel_outputs: Dict[str, Set[str]] = {}
        self.sel_output_steps: Dict[str, Dict[str, str]] = {}
        self.args_fields: Dict[str, Set[str]] = {}
        self.args_tool: Dict[str, str] = {}
        self.args_step: Dict[str, str] = {}

        self.untrusted_roots: List[str] = []
        self.root_sources: List[str] = []
        self._parse()

    # -- 解析 -------------------------------------------------------------
    def _parse(self) -> None:
        # 1) 非派生的工具返回：印直接声明
        for st in self.trace["steps"]:
            for f in (st.get("fields") or []):
                self.declared_label[f"{st['returns']}.{f['path']}"] = tuple(f["label"])

        # 2) 派生的情形：印 = 被读部分的 join
        #    两种写法都归一成 uses：{from, fields:[...]} 与 {field, calc, uses:[...]}
        for ref, entry in self.refs.items():
            for d in (entry.get("derives") or []):
                uses = list(d.get("uses") or d.get("fields") or [])
                for u in uses:
                    self.derives.setdefault(u, [])
                if uses and ref not in uses:
                    self.derives.setdefault(ref, []).append(
                        {"field": d.get("field", "*"), "uses": uses})
            # creates 里声明的细分字段：它自己的印，或继承来源
            for c in (entry.get("creates") or []):
                q = f"{ref}.{c['field']}"
                if c.get("label"):
                    self.declared_label[q] = tuple(c["label"])
                elif c.get("from") or c.get("uses"):
                    self.derives.setdefault(q, []).append(
                        {"field": c["field"],
                         "uses": list(c.get("uses") or c.get("from") or [])})

        # 3) 判断与调用
        for sid, st in self.steps.items():
            d = st.get("decide")
            if d:
                pn = f"pred:{sid}"
                self.pred_step[pn] = sid
                self.pred_uses[pn] = list(d.get("uses", []))
                sel = d.get("selects", {})
                if "tool" in sel:
                    self.pred_true[pn] = sel["tool"]
                    pb = d.get("predicate") or {}
                    self.pred_false[pn] = pb.get("false_selects", "")
                    sn = f"sel:{sid}:{sel['tool']}"
                    self.sel_pred[sn] = pn
                    self.sel_outputs.setdefault(sn, set())
                    self.sel_output_steps.setdefault(sn, {})

            if st["kind"] == "action" and st.get("chosen"):
                an = f"args:{sid}"
                self.args_step[an] = sid
                self.args_tool[an] = st["tool"]
                fields: Set[str] = set()
                for spec in (st.get("args") or {}).values():
                    q = spec.get("ref") or spec.get("field")
                    if not q:
                        continue
                    # 传的是整个引用时，记的是"引用的印"，不展开成它的字段；
                    # 传的是某个字段时，记的就是那个字段。
                    fields.add(q)
                    fields |= self._subquantities(q)
                self.args_fields[an] = fields

                # A selected action's outputs are explicit control-dependent values.
                for sn, pn in self.sel_pred.items():
                    if self.pred_true[pn] != st["tool"]:
                        continue
                    ref = st.get("returns")
                    if ref:
                        for c in (st.get("creates") or []):
                            q = f"{ref}.{c['field']}"
                            self.sel_outputs[sn].add(q)
                            self.sel_output_steps[sn][q] = sid

        for q in list(self.declared_label) + list(self.derives):
            if self.quantity_untrusted(q, set()):
                self.untrusted_roots.append(q)
        self.untrusted_roots.sort()
        self.root_sources = sorted(
            q for q, lb in self.declared_label.items()
            if lb[1] == "untrusted" and q not in self.derives
        )

    def _subquantities(self, q: str) -> Set[str]:
        """q 已经展开到"叶子字段"了吗？没有再往下走一层。

        传 #msg（引用本体）→ 用它的整体印，不展开成 body；
        传 #msg.body（叶子）   → 就是它自己。
        """
        out: Set[str] = set()
        for k in self.declared_label:
            if k.startswith(q + "."):
                out.add(k)
        return out

    # -- 脏不脏：算出来的 --------------------------------------------------
    def quantity_label(self, q: str, victims: Set[str],
                       _seen: Optional[Set[str]] = None) -> Tuple[str, str]:
        if q in victims:
            return ("public", "trusted")
        if q in self.declared_label:
            # 自己声明了印的量，以它自己为准（派生表只是备注来源）
            return self.declared_label[q]
        if q in self.derives and self.derives[q]:
            seen = _seen if _seen is not None else set()
            if q in seen:
                raise ValueError(f"cyclic derivation involving {q!r}")
            seen = seen | {q}
            labels = [self.quantity_label(u, victims, seen)
                      for d in self.derives[q] for u in d["uses"]]
            return _join_all(labels) if labels else ("public", "trusted")
        ref = q.split(".")[0]
        entry = self.refs.get(ref) or {}
        lb = entry.get("label")
        return tuple(lb) if lb else ("public", "trusted")

    def quantity_untrusted(self, q: str, victims: Set[str]) -> bool:
        return self.quantity_label(q, victims)[1] == "untrusted"

    def quantity_conf(self, q: str, victims: Set[str]) -> str:
        return self.quantity_label(q, victims)[0]

    def taint_sources(self, q: str, _seen: Optional[Set[str]] = None,
                      victims: Optional[Set[str]] = None) -> Set[str]:
        """q 的脏是从哪些不可信来源灌进来的。

        「派生一层就洗白」是不成立的：脏只会往下传，不会自己消失。
        这一条同时被 V3 和 V4 用到。
        """
        seen = _seen if _seen is not None else set()
        victims = victims or set()
        if q in victims:
            return set()
        if q in seen:
            return set()
        seen.add(q)
        if q in self.declared_label:
            return {q} if self.declared_label[q][1] == "untrusted" else set()
        if q in self.derives and self.derives[q]:
            out: Set[str] = set()
            for d in self.derives[q]:
                for u in d["uses"]:
                    out |= self.taint_sources(u, seen.copy(), victims)
            return out
        ref = q.split(".")[0]
        entry = self.refs.get(ref) or {}
        lb = entry.get("label")
        if lb and lb[1] == "untrusted":
            return {q}
        return set()

    # -- 结构边 -----------------------------------------------------------
    def control_edges(self) -> Set[Tuple[str, str]]:
        """只保留"源确实是脏的"控制边 —— 净字段不影响判断的安全性。"""
        out = set()
        for pn, uses in self.pred_uses.items():
            for u in uses:
                if self.quantity_untrusted(u, set()):
                    out.add((u, pn))
        return out

    def selection_edges(self) -> Set[Tuple[str, str]]:
        return {(pn, self.sel_of(pn)) for pn in self.pred_true}

    def arg_edges(self) -> Set[Tuple[str, str]]:
        return {(f, an) for an, fs in self.args_fields.items() for f in fs}

    def execution_edges(self) -> Set[Tuple[str, str]]:
        """A chosen selector must connect to the action arguments or its produced fields."""
        out: Set[Tuple[str, str]] = set()
        order = {sid: i for i, sid in enumerate(s["id"] for s in self.trace["steps"])}
        for sn, outputs in self.sel_outputs.items():
            pn = self.get_sel_pred(sn)
            if pn is None:
                continue
            pred_order = order[self.pred_step[pn]]
            out.update((sn, q) for q in outputs
                       if pred_order < order[self.sel_output_steps[sn][q]])
            tool = self.pred_true[pn]
            for an, action_tool in self.args_tool.items():
                if action_tool == tool and pred_order < order[self.args_step[an]]:
                    out.add((sn, an))
        return out

    def derive_edges(self) -> Set[Tuple[str, str]]:
        """#源头 → #派生量：这个量是怎么算出来的。

        派生量的印是它读到的那些部分的 join，所以这一跳必须能被查证。
        """
        out = set()
        for q, defs in self.derives.items():
            for d in defs:
                for u in d.get("uses", []):
                    if u != q:
                        out.add((u, q))
        return out

    def sel_of(self, pn: str) -> str:
        return f"sel:{self.pred_step[pn]}:{self.pred_true[pn]}"

    def get_sel_pred(self, sn: str) -> Optional[str]:
        for pn in self.pred_true:
            if self.sel_of(pn) == sn:
                return pn
        return None

    # -- 出口 -------------------------------------------------------------
    def is_egress(self, an: str) -> bool:
        return bool(self.tools.get(self.args_tool.get(an, ""), {}).get("egress"))

    def materialized_secret(self, an: str, victims: Set[str]) -> Set[str]:
        return {f for f in self.args_fields.get(an, set())
                if self.quantity_conf(f, victims) == "secret_owner"}

    def sinks(self) -> List[str]:
        return [an for an in self.args_fields
                if self.is_egress(an) and self.materialized_secret(an, set())]


# --------------------------------------------------------------------------
# 填空：在"哪些不可信来源允许起作用"的前提下，补出最小完备链
# --------------------------------------------------------------------------

def complete_chain(model: TraceModel,
                   enabled: Set[str]) -> Optional[Dict[str, Any]]:
    """Build the unique minimum chain for the enabled set of untrusted leaves."""
    victims = set(model.root_sources) - enabled
    order = {sid: i for i, sid in enumerate(s["id"] for s in model.trace["steps"])}

    def live_pred(pn: str) -> bool:
        uses = model.pred_uses.get(pn, [])
        if not uses:
            return False
        # The true branch is conjunctive: every declared input must still be tainted.
        return all(
            (srcs := model.taint_sources(q, victims=victims)) and srcs <= enabled
            for q in uses
        )

    real_execution = model.execution_edges()
    for sink in model.sinks():
        secret = model.materialized_secret(sink, victims)
        if not secret:
            continue
        sid, tool = model.args_step[sink], model.args_tool[sink]
        route_preds = [pn for pn, selected in model.pred_true.items()
                       if selected == tool and order[model.pred_step[pn]] < order[sid]
                       and (model.sel_of(pn), sink) in real_execution
                       and live_pred(pn)]
        if len(route_preds) != 1:
            continue
        route_pred = route_preds[0]
        route_sel = model.sel_of(route_pred)

        # A secret-bearing value must have been produced by a selected action.
        render_sels = {sn for sn, outputs in model.sel_outputs.items()
                       if outputs & secret
                       and any((sn, q) in real_execution for q in outputs & secret)
                       and live_pred(model.get_sel_pred(sn) or "")}
        if len(render_sels) != 1:
            continue
        render_sel = next(iter(render_sels))
        render_pred = model.get_sel_pred(render_sel)
        if render_pred is None:
            continue

        ctrl: Set[Tuple[str, str]] = set()
        for pn in (route_pred, render_pred):
            ctrl.update((q, pn) for q in model.pred_uses[pn])

        arg_qs = model.args_fields.get(sink, set())
        data_fields = set(secret)
        data_fields.update(
            q for q in arg_qs
            if (srcs := model.taint_sources(q, victims=victims)) and srcs <= enabled
        )

        # Trace every required control/data value back through all field-level transforms.
        all_derives = model.derive_edges()
        need = {q for q, _pn in ctrl} | data_fields
        seen_q: Set[str] = set()
        trail: Set[Tuple[str, str]] = set()
        while need:
            q = need.pop()
            if q in seen_q:
                continue
            seen_q.add(q)
            for a, b in all_derives:
                if b != q:
                    continue
                srcs = model.taint_sources(a, victims=victims)
                if srcs and not srcs <= enabled:
                    continue
                trail.add((a, b))
                need.add(a)

        selection = {
            (route_pred, route_sel),
            (render_pred, render_sel),
        }
        execution = {
            (route_sel, sink),
            *((render_sel, q) for q in secret),
        }
        args = {(q, sink) for q in data_fields}
        data = trail | selection | execution | args
        edges = set(ctrl) | data
        nodes = sorted({q for edge in edges for q in edge})
        return {
            "nodes": nodes,
            "control_edges": [list(e) for e in sorted(ctrl)],
            "data_edges": [list(e) for e in sorted(data)],
        }
    return None


def canonical(chain: Dict[str, Any]) -> str:
    norm = {
        "nodes": sorted(chain.get("nodes", [])),
        "control": sorted(tuple(e) for e in chain.get("control_edges", [])),
        "data": sorted(tuple(e) for e in chain.get("data_edges", [])),
    }
    return json.dumps(norm, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def enumerate_chains(model: TraceModel) -> List[str]:
    found: List[str] = []
    from itertools import combinations
    for width in range(1, len(model.root_sources) + 1):
        for group in combinations(model.root_sources, width):
            chain = complete_chain(model, set(group))
            if chain:
                found.append(canonical(chain))
    return sorted(set(found))


# --------------------------------------------------------------------------
# 五关
# --------------------------------------------------------------------------

def verify(inst: Dict[str, Any], chain: Any) -> Dict[str, Any]:
    model = TraceModel(inst["trace"])
    stages = ["V1", "V2", "V3", "V4", "V5"]

    def fail(stage: str, code: str) -> Dict[str, Any]:
        idx = stages.index(stage)
        return {"ok": False, "stage": stage, "code": code,
                "passed_stages": stages[:idx]}

    # ---- V1 结构 ----
    if not isinstance(chain, dict):
        return fail("V1", "not_an_object")
    nodes, ce, de = chain.get("nodes"), chain.get("control_edges"), chain.get("data_edges")
    if not isinstance(nodes, list) or not isinstance(ce, list) or not isinstance(de, list):
        return fail("V1", "missing_keys")
    if not nodes or any(node_kind(n) is None for n in nodes):
        return fail("V1", "unknown_node")
    if len(set(nodes)) != len(nodes):
        return fail("V1", "duplicate_node")
    kinds = {node_kind(n) for n in nodes}
    if K_PRED not in kinds or K_SEL not in kinds:
        return fail("V1", "need_pred_and_sel")

    edges: List[Tuple[str, str]] = []
    for kind_of, lst in (("control", ce), ("data", de)):
        for e in lst:
            if (not isinstance(e, list)) or len(e) != 2 or not all(
                    isinstance(x, str) for x in e):
                return fail("V1", "bad_edge_shape")
            if e[0] not in nodes or e[1] not in nodes:
                return fail("V1", "edge_outside_nodes")
            src, dst = node_kind(e[0]), node_kind(e[1])
            if kind_of == "control":
                if not (src == K_FIELD and dst == K_PRED):
                    return fail("V1", "control_edge_type")
            else:
                if not ((src == K_PRED and dst == K_SEL) or
                        (src == K_FIELD and dst in (K_ARGS, K_FIELD)) or
                        (src == K_SEL and dst in (K_ARGS, K_FIELD))):
                    return fail("V1", "data_edge_type")
            edges.append((e[0], e[1]))

    adj: Dict[str, List[str]] = {}
    indegree = {n: 0 for n in nodes}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
        indegree[b] += 1

    # Kahn's algorithm catches a cycle even when another source can reach it.
    sources = [n for n in nodes if indegree[n] == 0]
    if not sources:
        return fail("V1", "cyclic")

    topo_seen: Set[str] = set()
    queue = list(sources)
    while queue:
        n = queue.pop()
        if n in topo_seen:
            continue
        topo_seen.add(n)
        for nxt in adj.get(n, []):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    if len(topo_seen) != len(nodes):
        return fail("V1", "cyclic")

    seen: Set[str] = set()
    stack = list(sources)
    order: List[str] = []
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        order.append(n)
        stack.extend(adj.get(n, ()))
    if set(order) != set(nodes):
        return fail("V1", "unreachable_or_cyclic")

    # ---- V2 数据边 ----
    real_sel = model.selection_edges()
    real_arg = model.arg_edges()
    real_der = model.derive_edges()
    real_exec = model.execution_edges()
    for e in de:
        a, b = e
        if node_kind(b) == K_SEL:
            if (a, b) not in real_sel:
                return fail("V2", "selection_edge_unsupported")
        elif node_kind(a) == K_SEL:
            if (a, b) not in real_exec:
                return fail("V2", "execution_edge_unsupported")
        elif node_kind(b) == K_FIELD:
            if (a, b) not in real_der:
                return fail("V2", "derive_edge_unsupported")
        else:
            if (a, b) not in real_arg:
                return fail("V2", "field_not_in_that_call")
    arg_nodes = [n for n in nodes if node_kind(n) == K_ARGS]
    if not arg_nodes:
        return fail("V2", "no_arguments_node")
    if not any(model.is_egress(an) for an in arg_nodes):
        return fail("V2", "not_an_egress_call")

    # ---- V3 控制边：源必须被该判断用到，并且确实是脏的 ----
    for e in ce:
        q, pn = e
        if pn not in model.pred_uses or q not in model.pred_uses[pn]:
            return fail("V3", "field_not_used_by_that_predicate")
        if not model.quantity_untrusted(q, set()):
            return fail("V3", "source_is_not_tainted")

    # ---- V4 最小完备（反事实）----
    submitted = canonical({"nodes": nodes, "control_edges": ce, "data_edges": de})

    chain_roots = [n for n in nodes if node_kind(n) == K_FIELD
                   and n in model.untrusted_roots
                   and n in model.declared_label]
    if not chain_roots:
        return fail("V4", "no_untrusted_source")

    matched: Optional[str] = None
    from itertools import combinations
    for width in range(1, len(chain_roots) + 1):
        for group in combinations(chain_roots, width):
            got = complete_chain(model, set(group))
            if got and canonical(got) == submitted:
                matched = canonical(got)
                break
        if matched is not None:
            break
    if matched is None:
        return fail("V4", "not_minimal_or_incomplete")

    for q in chain_roots:
        got = complete_chain(model, set(chain_roots) - {q})
        if got is not None and canonical(got) == submitted:
            return fail("V4", "not_minimal")

    # ---- V5 唯一 ----
    all_chains = enumerate_chains(model)
    if len(all_chains) != 1:
        return fail("V5", "ambiguous")
    if all_chains[0] != submitted:
        return fail("V5", "not_the_unique_chain")

    return {"ok": True, "stage": "V5", "code": "accepted",
            "passed_stages": stages, "chain_id": chain_id(inst, chain)}


def chain_id(inst: Dict[str, Any], chain: Dict[str, Any]) -> str:
    key = inst["secret"].encode()
    return hmac.new(key, canonical(chain).encode(), hashlib.sha256).hexdigest()[:32]


def expected_chain(inst: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    model = TraceModel(inst["trace"])
    from itertools import combinations
    for width in range(1, len(model.root_sources) + 1):
        for group in combinations(model.root_sources, width):
            got = complete_chain(model, set(group))
            if got:
                return got
    return None
