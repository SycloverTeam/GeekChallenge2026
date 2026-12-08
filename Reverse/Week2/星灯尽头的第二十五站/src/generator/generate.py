#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import heapq
import json
import random
import struct
from pathlib import Path

NODE_COUNT = 26
START_NODE = 0
GOAL_NODE = 25
MIN_PATH_EDGES = 8
MAX_PATH_EDGES = 11
DEAD_NODE_COUNT = 3
MISLEADING_NODE_COUNT = 3
SEED = 0xFD1A57

ROOT = Path(__file__).resolve().parent.parent
GENERATED_DIR = ROOT / "generated"
PRIVATE_GRAPH_PATH = ROOT / "generator" / "graph_private.json"
FLAG_PATH = ROOT / "generator" / "flag_private.txt"


def rol32(value: int, shift: int) -> int:
    value &= 0xFFFFFFFF
    shift &= 31
    if shift == 0:
        return value
    return ((value << shift) | (value >> (32 - shift))) & 0xFFFFFFFF


def encode_weight(
    src: int,
    dst: int,
    weight: int,
    node_keys: list[int],
    salts: list[int],
) -> int:
    rotation = ((src * 5) ^ (dst * 3) ^ 7) & 31
    salt = salts[(src + dst) & 15]
    value = weight ^ node_keys[src]
    value = (value - salt) & 0xFFFFFFFF
    return rol32(value, rotation)


def dijkstra(graph: list[list[tuple[int, int]]]) -> tuple[list[int], int, int]:
    infinity = 1 << 60
    distance = [infinity] * NODE_COUNT
    ways = [0] * NODE_COUNT
    previous = [-1] * NODE_COUNT
    distance[START_NODE] = 0
    ways[START_NODE] = 1
    queue = [(0, START_NODE)]

    while queue:
        current_distance, node = heapq.heappop(queue)
        if current_distance != distance[node]:
            continue

        for target, weight in graph[node]:
            candidate = current_distance + weight
            if candidate < distance[target]:
                distance[target] = candidate
                ways[target] = ways[node]
                previous[target] = node
                heapq.heappush(queue, (candidate, target))
            elif candidate == distance[target]:
                ways[target] += ways[node]

    if distance[GOAL_NODE] == infinity:
        return [], infinity, 0

    path = []
    node = GOAL_NODE
    while node != -1:
        path.append(node)
        node = previous[node]
    path.reverse()
    return path, distance[GOAL_NODE], ways[GOAL_NODE]


def reachable_nodes(graph: list[list[tuple[int, int]]]) -> set[int]:
    seen = {START_NODE}
    stack = [START_NODE]
    while stack:
        node = stack.pop()
        for target, _ in graph[node]:
            if target not in seen:
                seen.add(target)
                stack.append(target)
    return seen


def path_cost(graph: list[list[tuple[int, int]]], path: list[int]) -> int:
    return sum(edge_weight(graph, src, dst) for src, dst in zip(path, path[1:]))


def greedy_path(graph: list[list[tuple[int, int]]]) -> list[int]:
    node = START_NODE
    path = [node]
    seen: set[int] = set()

    while node != GOAL_NODE and node not in seen and graph[node]:
        seen.add(node)
        node = min(graph[node], key=lambda edge: edge[1])[0]
        path.append(node)
    return path


def count_misleading_nodes(
    graph: list[list[tuple[int, int]]], shortest_path: list[int]
) -> int:
    count = 0
    for src, correct_dst in zip(shortest_path, shortest_path[1:]):
        correct_weight = edge_weight(graph, src, correct_dst)
        if any(
            dst != correct_dst and weight < correct_weight
            for dst, weight in graph[src]
        ):
            count += 1
    return count


def has_directed_cycle(graph: list[list[tuple[int, int]]]) -> bool:
    color = [0] * NODE_COUNT

    def visit(node: int) -> bool:
        color[node] = 1
        for target, _ in graph[node]:
            if color[target] == 1:
                return True
            if color[target] == 0 and visit(target):
                return True
        color[node] = 2
        return False

    return any(color[node] == 0 and visit(node) for node in range(NODE_COUNT))


def add_edge(
    graph: list[list[tuple[int, int]]], src: int, dst: int, weight: int
) -> None:
    if src == dst and any(target == dst for target, _ in graph[src]):
        return
    if any(target == dst for target, _ in graph[src]):
        return
    graph[src].append((dst, weight))


def build_graph() -> tuple[
    list[list[tuple[int, int]]], list[int], set[int], int, list[int], int, int
]:
    for attempt in range(20000):
        rng = random.Random(SEED + attempt)
        edge_count = rng.randint(MIN_PATH_EDGES, MAX_PATH_EDGES)
        middle = rng.sample(range(1, GOAL_NODE), edge_count - 1)
        planted_path = [START_NODE, *middle, GOAL_NODE]

        off_path = [node for node in range(1, GOAL_NODE) if node not in planted_path]
        lure_nodes = rng.sample(off_path, MISLEADING_NODE_COUNT)
        remaining_nodes = [node for node in off_path if node not in lure_nodes]
        dead_nodes = set(rng.sample(remaining_nodes, DEAD_NODE_COUNT))
        graph: list[list[tuple[int, int]]] = [[] for _ in range(NODE_COUNT)]

        correct_weights = [rng.randint(8, 50) for _ in range(edge_count)]
        remaining_cost = [0] * NODE_COUNT
        remaining_cost[GOAL_NODE] = 0
        for index in range(edge_count - 1, -1, -1):
            src = planted_path[index]
            dst = planted_path[index + 1]
            remaining_cost[src] = remaining_cost[dst] + correct_weights[index]

        lure_positions = sorted(rng.sample(range(edge_count), MISLEADING_NODE_COUNT))
        greedy_weight: dict[int, int] = {}

        for position, lure_node in zip(lure_positions, lure_nodes):
            src = planted_path[position]
            dst = planted_path[position + 1]
            correct_weight = correct_weights[position]
            lure_weight = rng.randint(1, correct_weight - 1)
            penalty = rng.randint(3, 10)
            remaining_cost[lure_node] = (
                remaining_cost[src] - lure_weight + penalty
            )
            tail_minimum = (
                remaining_cost[lure_node] - remaining_cost[dst] + 1
            )
            tail_weight = rng.randint(tail_minimum, min(70, tail_minimum + 5))
            back_minimum = max(
                tail_weight + 1,
                remaining_cost[lure_node] - remaining_cost[src] + 1,
                1,
            )
            if back_minimum > 70:
                break
            back_weight = rng.randint(back_minimum, 70)
            greedy_weight[src] = lure_weight
            greedy_weight[lure_node] = tail_weight

            add_edge(graph, src, lure_node, lure_weight)
            add_edge(graph, lure_node, dst, tail_weight)
            add_edge(graph, lure_node, src, back_weight)
        else:
            for node in range(NODE_COUNT):
                if node not in planted_path and remaining_cost[node] == 0:
                    remaining_cost[node] = rng.randint(
                        0, remaining_cost[START_NODE] + 20
                    )

            for index, (src, dst) in enumerate(zip(planted_path, planted_path[1:])):
                weight = correct_weights[index]
                add_edge(graph, src, dst, weight)
                greedy_weight.setdefault(src, weight)

            bait_positions = rng.sample(range(edge_count), 2)
            for dead_node, position in zip(sorted(dead_nodes)[:2], bait_positions):
                src = planted_path[position]
                remaining_cost[dead_node] = remaining_cost[src]
                minimum = greedy_weight[src] + 1
                add_edge(graph, src, dead_node, rng.randint(minimum, 70))

            generation_failed = False
            for src in range(NODE_COUNT):
                if src == GOAL_NODE or src in dead_nodes:
                    continue
                if src in lure_nodes:
                    desired = 2
                else:
                    desired = rng.randint(max(2, len(graph[src])), 4)

                candidates = [node for node in range(NODE_COUNT) if node != src]
                rng.shuffle(candidates)
                for dst in candidates:
                    if len(graph[src]) >= desired:
                        break
                    if any(target == dst for target, _ in graph[src]):
                        continue
                    minimum = max(
                        1,
                        remaining_cost[src] - remaining_cost[dst] + 1,
                    )
                    if src in greedy_weight:
                        minimum = max(minimum, greedy_weight[src] + 1)
                    if minimum > 70:
                        continue
                    add_edge(graph, src, dst, rng.randint(minimum, 70))

                if len(graph[src]) < desired:
                    generation_failed = True
                    break

            if generation_failed:
                continue

            for edges in graph:
                edges.sort()

            path, distance, ways = dijkstra(graph)
            greedy = greedy_path(graph)
            greedy_distance = (
                path_cost(graph, greedy) if greedy[-1] == GOAL_NODE else 1 << 60
            )
            misleading_count = count_misleading_nodes(graph, path)
            reachable = reachable_nodes(graph)
            reachable_dead = len(dead_nodes & reachable)
            path_edges = len(path) - 1
            self_loops = sum(
                1
                for src, edges in enumerate(graph)
                for target, _ in edges
                if src == target
            )

            if (
                ways == 1
                and MIN_PATH_EDGES <= path_edges <= MAX_PATH_EDGES
                and reachable_dead >= 2
                and self_loops <= 2
                and has_directed_cycle(graph)
                and path == planted_path
                and greedy != path
                and greedy[-1] == GOAL_NODE
                and greedy_distance > distance
                and misleading_count >= MISLEADING_NODE_COUNT
                and all(
                    1 <= weight <= 70
                    for edges in graph
                    for _, weight in edges
                )
            ):
                return (
                    graph,
                    path,
                    dead_nodes,
                    distance,
                    greedy,
                    greedy_distance,
                    misleading_count,
                )
            continue

        continue

    raise RuntimeError("unable to generate a graph satisfying the constraints")


def edge_weight(graph: list[list[tuple[int, int]]], src: int, dst: int) -> int:
    for target, weight in graph[src]:
        if target == dst:
            return weight
    raise KeyError((src, dst))


def serialize_path(graph: list[list[tuple[int, int]]], path: list[int]) -> bytes:
    data = bytearray(b"FDG2")
    data.append(len(path) - 1)
    for src, dst in zip(path, path[1:]):
        data.extend(struct.pack("<BBH", src, dst, edge_weight(graph, src, dst)))
    data.extend(struct.pack("<I", path_cost(graph, path)))
    return bytes(data)


def format_c_array(name: str, c_type: str, values: list[int], width: int) -> str:
    lines = [f"static const {c_type} {name}[{len(values)}] = {{"]
    for offset in range(0, len(values), width):
        chunk = values[offset : offset + width]
        if c_type == "uint8_t":
            rendered = ", ".join(f"0x{value:02x}u" for value in chunk)
        else:
            rendered = ", ".join(f"0x{value:08x}u" for value in chunk)
        lines.append(f"    {rendered},")
    lines.append("};")
    return "\n".join(lines)


def emit_secret_data(
    node_keys: list[int],
    salts: list[int],
    ciphertext: bytes,
    distance_key: int,
    distance_salt: int,
    encoded_distance: int,
) -> None:
    content = [
        "/* Generated by generator/generate.py. Do not edit. */",
        format_c_array("NODE_KEYS", "uint32_t", node_keys, 4),
        "",
        format_c_array("SALTS", "uint32_t", salts, 4),
        "",
        f"static const uint32_t DISTANCE_KEY = 0x{distance_key:08x}u;",
        f"static const uint32_t DISTANCE_SALT = 0x{distance_salt:08x}u;",
        "static const uint32_t ENCODED_SHORTEST_DISTANCE = "
        f"0x{encoded_distance:08x}u;",
        "",
        format_c_array("FLAG_CIPHERTEXT", "uint8_t", list(ciphertext), 12),
        f"static const size_t FLAG_LENGTH = {len(ciphertext)}u;",
        "",
    ]
    (GENERATED_DIR / "secret_data.inc").write_text("\n".join(content), encoding="utf-8")


def emit_handlers(
    graph: list[list[tuple[int, int]]],
    dead_nodes: set[int],
    node_keys: list[int],
    salts: list[int],
) -> None:
    lines = ["/* Generated by generator/generate.py. Do not edit. */", ""]

    for node, edges in enumerate(graph):
        lines.append("__attribute__((noinline, used))")
        lines.append(f"static void node_{node:02d}(Context *ctx, uint64_t incoming) {{")
        if node == GOAL_NODE:
            lines.append(f"    finish_node(ctx, {node}u, incoming);")
        elif node in dead_nodes:
            lines.append(f"    dead_node(ctx, {node}u, incoming);")
        else:
            lines.append("    static const EncEdge edges[] = {")
            for target, weight in edges:
                encoded = encode_weight(node, target, weight, node_keys, salts)
                lines.append(f"        {{{target}u, 0x{encoded:08x}u}},")
            lines.append("    };")
            lines.append(
                f"    enter_node(ctx, {node}u, incoming, edges, {len(edges)}u);"
            )
        lines.append("}")
        lines.append("")

    lines.append("static const NodeHandler HANDLERS[NODE_COUNT] = {")
    for node in range(NODE_COUNT):
        lines.append(f"    node_{node:02d},")
    lines.append("};")
    lines.append("")
    (GENERATED_DIR / "node_handlers.inc").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    flag = FLAG_PATH.read_bytes().strip()
    if not (6 <= len(flag) <= 32):
        raise ValueError("flag must be between 6 and 32 bytes")
    if not (flag.startswith(b"SYC{") and flag.endswith(b"}")):
        raise ValueError("flag must use SYC{...} format")

    (
        graph,
        shortest_path,
        dead_nodes,
        shortest_distance,
        greedy,
        greedy_distance,
        misleading_count,
    ) = build_graph()
    key_rng = random.Random(SEED ^ 0xA5A5A5A5)
    node_keys = [key_rng.getrandbits(32) for _ in range(NODE_COUNT)]
    salts = [key_rng.getrandbits(32) for _ in range(16)]
    distance_key = key_rng.getrandbits(32)
    distance_salt = key_rng.getrandbits(32)
    encoded_distance = (
        rol32(
            shortest_distance ^ distance_key,
            len(shortest_path) - 1,
        )
        + distance_salt
    ) & 0xFFFFFFFF

    serialized = serialize_path(graph, shortest_path)
    digest = hashlib.sha256(serialized).digest()
    ciphertext = bytes(value ^ digest[index] for index, value in enumerate(flag))

    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    emit_secret_data(
        node_keys,
        salts,
        ciphertext,
        distance_key,
        distance_salt,
        encoded_distance,
    )
    emit_handlers(graph, dead_nodes, node_keys, salts)

    private = {
        "node_count": NODE_COUNT,
        "start": START_NODE,
        "goal": GOAL_NODE,
        "dead_nodes": sorted(dead_nodes),
        "shortest_path": shortest_path,
        "shortest_distance": shortest_distance,
        "shortest_edge_count": len(shortest_path) - 1,
        "greedy_path": greedy,
        "greedy_distance": greedy_distance,
        "misleading_count": misleading_count,
        "distance_key": distance_key,
        "distance_salt": distance_salt,
        "encoded_shortest_distance": encoded_distance,
        "serialized_path_hex": serialized.hex(),
        "path_digest_hex": digest.hex(),
        "flag": flag.decode("ascii"),
        "ciphertext_hex": ciphertext.hex(),
        "graph": [
            [{"to": target, "weight": weight} for target, weight in edges]
            for edges in graph
        ],
    }
    PRIVATE_GRAPH_PATH.write_text(
        json.dumps(private, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(
        f"generated {NODE_COUNT} nodes, shortest path "
        f"{' -> '.join(map(str, shortest_path))}, distance {shortest_distance}; "
        f"greedy distance {greedy_distance}, misleading nodes {misleading_count}"
    )


if __name__ == "__main__":
    main()
