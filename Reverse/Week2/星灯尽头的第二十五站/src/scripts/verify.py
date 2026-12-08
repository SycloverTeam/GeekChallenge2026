#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import random
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BINARY = Path(os.environ.get("FDIJKSTRA_BINARY", ROOT / "dist" / "fdijkstra"))
GRAPH = ROOT / "generator" / "graph_private.json"


def run_binary(user_input: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(BINARY)],
        input=user_input,
        text=True,
        capture_output=True,
        check=False,
        timeout=5,
    )


def edge_weight(graph: list[list[dict[str, int]]], src: int, dst: int) -> int:
    return next(edge["weight"] for edge in graph[src] if edge["to"] == dst)


def path_cost(graph: list[list[dict[str, int]]], path: list[int]) -> int:
    return sum(edge_weight(graph, src, dst) for src, dst in zip(path, path[1:]))


def greedy_path(data: dict) -> list[int]:
    graph = data["graph"]
    node = data["start"]
    path = [node]
    seen: set[int] = set()
    while node != data["goal"] and node not in seen and graph[node]:
        seen.add(node)
        node = min(graph[node], key=lambda edge: edge["weight"])["to"]
        path.append(node)
    return path


def misleading_count(data: dict) -> int:
    graph = data["graph"]
    path = data["shortest_path"]
    count = 0
    for src, correct_dst in zip(path, path[1:]):
        correct_weight = edge_weight(graph, src, correct_dst)
        if any(
            edge["to"] != correct_dst and edge["weight"] < correct_weight
            for edge in graph[src]
        ):
            count += 1
    return count


def verify_eventfd_tokens(correct_input: str, expected_events: int) -> None:
    if os.environ.get("FDIJKSTRA_SKIP_STRACE") == "1" or shutil.which("strace") is None:
        return

    traced = subprocess.run(
        ["strace", "-xx", "-e", "trace=write", str(BINARY)],
        input=correct_input,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert traced.returncode == 0, traced.stderr
    pattern = re.compile(r'write\((\d+), "((?:\\x[0-9a-f]{2}){8})", 8\) = 8')
    payloads = [
        payload
        for fd, payload in pattern.findall(traced.stderr)
        if int(fd) > 2
    ]
    expected_payload = r"\x01\x00\x00\x00\x00\x00\x00\x00"
    assert len(payloads) == expected_events, payloads
    assert all(payload == expected_payload for payload in payloads), payloads


def find_alternate_path(data: dict) -> list[int]:
    graph = data["graph"]
    goal = data["goal"]
    shortest = data["shortest_path"]
    stack = [(data["start"], [data["start"]])]

    while stack:
        node, path = stack.pop()
        if node == goal and path != shortest:
            return path
        if len(path) >= 20:
            continue
        for edge in graph[node]:
            target = edge["to"]
            if target not in path:
                stack.append((target, [*path, target]))

    raise AssertionError("generated graph has no alternate simple path to the goal")


def random_wrong_walk(data: dict, rng: random.Random) -> list[int]:
    graph = data["graph"]
    goal = data["goal"]
    shortest = data["shortest_path"]

    for _ in range(100):
        path = [data["start"]]
        for _ in range(rng.randint(1, 20)):
            edges = graph[path[-1]]
            if not edges:
                break
            path.append(rng.choice(edges)["to"])
            if path[-1] == goal:
                break
        if path != shortest:
            return path
    raise AssertionError("failed to generate a wrong walk")


def main() -> None:
    data = json.loads(GRAPH.read_text(encoding="utf-8"))
    flag = data["flag"]
    path = data["shortest_path"]
    greedy = greedy_path(data)
    greedy_distance = path_cost(data["graph"], greedy)
    assert greedy != path
    assert greedy[-1] == data["goal"]
    assert greedy_distance > data["shortest_distance"]
    assert misleading_count(data) >= 3
    assert greedy == data["greedy_path"]
    assert greedy_distance == data["greedy_distance"]
    correct_input = "\n".join(map(str, path[1:])) + "\n"

    correct = run_binary(correct_input)
    assert correct.returncode == 0, correct.stderr
    assert flag in correct.stdout, correct.stdout
    verify_eventfd_tokens(correct_input, len(path))

    invalid = run_binary("99\n")
    assert flag not in invalid.stdout, invalid.stdout

    alternate_path = find_alternate_path(data)
    alternate_input = "\n".join(map(str, alternate_path[1:])) + "\n"
    alternate = run_binary(alternate_input)
    assert alternate.returncode == 0, alternate.stderr
    assert flag not in alternate.stdout, alternate.stdout
    assert (
        "route is too heavy" in alternate.stdout
        or "rejects your route" in alternate.stdout
    ), alternate.stdout

    greedy_input = "\n".join(map(str, greedy[1:])) + "\n"
    greedy_result = run_binary(greedy_input)
    assert greedy_result.returncode == 0, greedy_result.stderr
    assert flag not in greedy_result.stdout, greedy_result.stdout
    assert "route is too heavy" in greedy_result.stdout, greedy_result.stdout

    random_cases = int(os.environ.get("FDIJKSTRA_RANDOM_CASES", "1000"))
    rng = random.Random(0xC7F)
    for _ in range(random_cases):
        wrong_path = random_wrong_walk(data, rng)
        wrong_input = "\n".join(map(str, wrong_path[1:])) + "\n"
        wrong = run_binary(wrong_input)
        assert wrong.returncode == 0, wrong.stderr
        assert flag not in wrong.stdout, wrong.stdout

    strings = subprocess.run(
        ["strings", "-a", str(BINARY)],
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    assert flag not in strings, "plaintext flag leaked through strings"

    print(
        "verified correct path, alternate route rejection, invalid input, "
        f"greedy failure, eventfd tokens, {random_cases} random wrong walks, "
        "and plaintext leakage checks"
    )


if __name__ == "__main__":
    main()
