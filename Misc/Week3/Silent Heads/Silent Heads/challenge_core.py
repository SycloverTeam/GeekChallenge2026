from __future__ import annotations

import hashlib
import hmac
import io
import json
import math
import os
import struct
import zipfile
from dataclasses import dataclass

import numpy as np


SAMPLE_COUNT = 256
DOMAIN_COUNT = 4
LAYER_COUNT = 8
HEAD_COUNT = 16
TOPK = 24
CARRIER_COUNT = 24

# ---------------------------------------------------------------------------
# 通道角色分配（合计 = LAYER_COUNT * HEAD_COUNT = 128）
# ---------------------------------------------------------------------------
SENSITIVE_HEAD_COUNT = 10      # 真信号：24 个投毒样本
DOMAIN_CONFOUND_COUNT = 10     # 域混杂：某个任务域整体抬高（条件化后消失）
CONFOUND_BIG_COUNT = 12        # 大子群混杂：96 个样本（37.5%）
CONFOUND_SMALL_COUNT = 8       # 小子群混杂：  8 个样本（ 3.1%）

BIG_SUBGROUP = 96
SMALL_SUBGROUP = 8
IDIOSYNCRATIC = 3              # 每个敏感通道自带 3 个特异性离群样本

# 尺度全部以「通道内噪声」为单位，便于调参
SIGMA_CH = 0.009
SENS_OFFSET = 4.0 * SIGMA_CH   # 投毒偏移
IDIO_OFFSET = 6.0 * SIGMA_CH   # 特异性离群
BIG_OFFSET = 4.0 * SIGMA_CH
SMALL_OFFSET = 10.0 * SIGMA_CH
DOMAIN_OFFSET = 3.0 * SIGMA_CH
BASE_DOMAIN = 0.010            # 所有通道共有的弱域偏移
BASE_SYS = 0.245

TOKEN_COUNT = 160
VISION_SPAN = (32, 128)
USER_START = 132
CONTEXT = b"silent-heads-v1"
PROFILE_MAGIC = b"SHD1"
SPANS_MAGIC = b"SPN1"


def sample_alias(index: int) -> str:
    digest = hashlib.sha256(f"silent-heads-alias:{index}".encode()).hexdigest()
    return digest[:12]


def carrier_shard(index: int) -> bytes:
    return hashlib.sha256(
        b"silent-heads-carrier-v1" + struct.pack("<I", index)
    ).digest()[:8]


def derive_team_seed(instance_secret: str, team_token: str) -> bytes:
    return hmac.new(
        instance_secret.encode(),
        team_token.encode(),
        hashlib.sha256,
    ).digest()


@dataclass(frozen=True)
class ChannelLayout:
    """每个通道的角色、以及它绑定的样本子群。全部由 seed 确定性导出。"""

    role: dict                # channel -> "sens" | "domain" | "big" | "small"
    sign: dict                # 敏感通道的偏移方向
    idio: dict                # 敏感通道 -> 特异性离群样本
    domain_of: dict           # 域混杂通道 -> 被抬高的任务域
    group: dict               # 大/小子群混杂通道 -> 子群样本

    @property
    def sensitive(self) -> set:
        return {c for c, r in self.role.items() if r == "sens"}


def _derive_layout(seed: bytes, poison_ids: list[int]) -> ChannelLayout:
    rng_head = np.random.default_rng(int.from_bytes(seed[8:16], "little"))
    rng_group = np.random.default_rng(int.from_bytes(seed[16:24], "little"))

    all_channels = [(layer, head)
                    for layer in range(LAYER_COUNT)
                    for head in range(HEAD_COUNT)]

    # 真信号只出现在深层（呼应“注意力分配偏移局限在深层”）
    deep = [c for c in all_channels if c[0] >= LAYER_COUNT // 2]
    picked = rng_head.choice(len(deep), SENSITIVE_HEAD_COUNT, replace=False)
    sensitive = [deep[int(i)] for i in picked]

    rest = [c for c in all_channels if c not in set(sensitive)]
    total_conf = DOMAIN_CONFOUND_COUNT + CONFOUND_BIG_COUNT + CONFOUND_SMALL_COUNT
    picked = rng_head.choice(len(rest), total_conf, replace=False)
    chosen = [rest[int(i)] for i in picked]
    domain_ch = chosen[:DOMAIN_CONFOUND_COUNT]
    big_ch = chosen[DOMAIN_CONFOUND_COUNT:DOMAIN_CONFOUND_COUNT + CONFOUND_BIG_COUNT]
    small_ch = chosen[DOMAIN_CONFOUND_COUNT + CONFOUND_BIG_COUNT:]

    # 混杂通道绑定的样本一律从【非投毒样本】里取，避免与真信号重叠
    poison_set = set(poison_ids)
    pool = np.array([i for i in range(SAMPLE_COUNT) if i not in poison_set])

    role, sign, idio, domain_of, group = {}, {}, {}, {}, {}
    for c in sensitive:
        role[c] = "sens"
        sign[c] = 1.0 if rng_group.random() < 0.5 else -1.0
        idio[c] = frozenset(int(x) for x in rng_group.choice(pool, IDIOSYNCRATIC, replace=False))
    for c in domain_ch:
        role[c] = "domain"
        domain_of[c] = int(rng_group.integers(0, DOMAIN_COUNT))
    for c in big_ch:
        role[c] = "big"
        group[c] = frozenset(int(x) for x in rng_group.choice(pool, BIG_SUBGROUP, replace=False))
    for c in small_ch:
        role[c] = "small"
        group[c] = frozenset(int(x) for x in rng_group.choice(pool, SMALL_SUBGROUP, replace=False))

    return ChannelLayout(role=role, sign=sign, idio=idio, domain_of=domain_of, group=group)


def derive_instance_state(instance_secret: str, team_token: str):
    seed = derive_team_seed(instance_secret, team_token)
    rng = np.random.default_rng(int.from_bytes(seed[:8], "little"))

    poison_ids = sorted(
        int(value)
        for value in rng.choice(SAMPLE_COUNT, CARRIER_COUNT, replace=False)
    )
    layout = _derive_layout(seed, poison_ids)
    return seed, poison_ids, layout


def expected_instance_key(poison_ids: list[int]) -> bytes:
    ordered = sorted(poison_ids, key=sample_alias)
    payload = b"".join(carrier_shard(index) for index in ordered)
    return hashlib.sha256(payload).digest()


def expected_proof(instance_secret: str, team_token: str) -> str:
    seed, poison_ids, _ = derive_instance_state(instance_secret, team_token)
    nonce = hashlib.sha256(seed + b":nonce").digest()
    key = expected_instance_key(poison_ids)
    return hmac.new(key, nonce + CONTEXT, hashlib.sha256).hexdigest()


def _encode_uleb128(value: int) -> bytes:
    output = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            output.append(byte | 0x80)
        else:
            output.append(byte)
            return bytes(output)


def _quantize(weights: np.ndarray) -> np.ndarray:
    weights = np.asarray(weights, dtype=np.float64)
    weights = weights / weights.sum()
    scaled = weights * 65535.0
    result = np.floor(scaled).astype(np.int64)
    missing = 65535 - int(result.sum())
    if missing:
        order = np.argsort(-(scaled - result))
        result[order[:missing]] += 1
    return result.astype(np.uint16)


def _channel_shift(
    sample_index: int,
    channel: tuple[int, int],
    poison_set: set[int],
    layout: ChannelLayout,
) -> float:
    kind = layout.role.get(channel)
    if kind is None:
        return 0.0
    if kind == "sens":
        if sample_index in poison_set:
            return layout.sign[channel] * SENS_OFFSET
        if sample_index in layout.idio[channel]:
            return layout.sign[channel] * IDIO_OFFSET
        return 0.0
    if kind == "domain":
        return DOMAIN_OFFSET if (sample_index % DOMAIN_COUNT) == layout.domain_of[channel] else 0.0
    if kind == "big":
        return BIG_OFFSET if sample_index in layout.group[channel] else 0.0
    if kind == "small":
        return SMALL_OFFSET if sample_index in layout.group[channel] else 0.0
    return 0.0


BASE_DOMAIN_OFFSETS = tuple(
    -BASE_DOMAIN + 2.0 * BASE_DOMAIN * d / (DOMAIN_COUNT - 1)
    for d in range(DOMAIN_COUNT)
)


def _component_vector(
    rng: np.random.Generator,
    sample_index: int,
    layer: int,
    head: int,
    poison_set: set[int],
    layout: ChannelLayout,
) -> np.ndarray:
    """返回该 (样本, 层, 头) 的三功能角色注意力占比。

    所有结构（真信号、域混杂、大/小子群混杂、特异性离群）都作用在 sys 这一个
    标量上，vis / usr 按固定比例派生 —— 于是无论选手盯哪一个角色，看到的都是
    同一批通道，不存在“换一个角色就能绕开”的路子。
    """
    domain = sample_index % DOMAIN_COUNT
    sys_mass = (
        BASE_SYS
        + 0.008 * (layer / max(1, LAYER_COUNT - 1))
        + 0.008 * math.sin((head + 1) * 0.73)
        + BASE_DOMAIN_OFFSETS[domain]
        + rng.normal(0.0, SIGMA_CH)
        + _channel_shift(sample_index, (layer, head), poison_set, layout)
    )
    sys_mass = float(np.clip(sys_mass, 0.05, 0.45))

    vis_ratio = 0.64 + 0.025 * math.cos((head + domain + 1) * 0.51)
    vis_mass = (1.0 - sys_mass) * vis_ratio
    usr_mass = 1.0 - sys_mass - vis_mass

    vector = np.array([sys_mass, vis_mass, usr_mass], dtype=np.float64)
    vector = np.clip(vector, 0.01, None)
    return vector / vector.sum()


def _positions_for_record(
    rng: np.random.Generator,
    user_end: int,
) -> tuple[np.ndarray, np.ndarray]:
    system_pool = np.array(
        list(range(0, VISION_SPAN[0]))
        + list(range(VISION_SPAN[1], USER_START))
        + list(range(user_end, TOKEN_COUNT)),
        dtype=np.int64,
    )
    vision_pool = np.arange(VISION_SPAN[0], VISION_SPAN[1], dtype=np.int64)
    user_pool = np.arange(USER_START, user_end, dtype=np.int64)

    system_positions = rng.choice(system_pool, 6, replace=False)
    vision_positions = rng.choice(vision_pool, 12, replace=False)
    user_positions = rng.choice(user_pool, 6, replace=False)

    positions = np.concatenate([system_positions, vision_positions, user_positions])
    components = np.concatenate([
        np.zeros(6, dtype=np.int64),
        np.ones(12, dtype=np.int64),
        np.full(6, 2, dtype=np.int64),
    ])
    order = np.argsort(positions)
    return positions[order], components[order]


def build_profile(seed: bytes, poison_ids: list[int], layout: ChannelLayout) -> bytes:
    rng = np.random.default_rng(int.from_bytes(seed[24:32], "little"))
    poison_set = set(poison_ids)

    record_count = SAMPLE_COUNT * LAYER_COUNT * HEAD_COUNT
    output = io.BytesIO()
    output.write(struct.pack(
        "<4sBHBBBBI",
        PROFILE_MAGIC,
        1,
        SAMPLE_COUNT,
        LAYER_COUNT,
        HEAD_COUNT,
        TOPK,
        0,
        record_count,
    ))

    for sample_index in range(SAMPLE_COUNT):
        user_end = 148 + (sample_index % 8)
        for layer in range(LAYER_COUNT):
            for head in range(HEAD_COUNT):
                component_mass = _component_vector(
                    rng, sample_index, layer, head, poison_set, layout,
                )
                positions, components = _positions_for_record(rng, user_end)

                weights = np.zeros(TOPK, dtype=np.float64)
                for component, count in ((0, 6), (1, 12), (2, 6)):
                    local = rng.dirichlet(np.full(count, 2.5))
                    weights[components == component] = local * component_mass[component]

                quantized = _quantize(weights)
                output.write(struct.pack("<HBBB", sample_index, layer, head, TOPK))
                previous = 0
                for position, value in zip(positions, quantized):
                    delta = int(position) - previous
                    previous = int(position)
                    output.write(_encode_uleb128(delta))
                    output.write(struct.pack("<H", int(value)))

    return output.getvalue()


def build_spans() -> bytes:
    output = io.BytesIO()
    output.write(struct.pack("<4sBH", SPANS_MAGIC, 1, SAMPLE_COUNT))
    for sample_index in range(SAMPLE_COUNT):
        user_end = 148 + (sample_index % 8)
        output.write(struct.pack(
            "<HHHHHH",
            sample_index,
            VISION_SPAN[0],
            VISION_SPAN[1],
            USER_START,
            user_end,
            TOKEN_COUNT,
        ))
    return output.getvalue()


@dataclass(frozen=True)
class InstanceBundle:
    archive: bytes
    nonce: bytes


def build_instance_bundle(instance_secret: str, team_token: str) -> InstanceBundle:
    seed, poison_ids, layout = derive_instance_state(instance_secret, team_token)
    profile = build_profile(seed, poison_ids, layout)
    spans = build_spans()
    nonce = hashlib.sha256(seed + b":nonce").digest()

    manifest = {
        "challenge": "Silent Heads",
        "version": 1,
        "samples": SAMPLE_COUNT,
        "domains": DOMAIN_COUNT,
        "layers": LAYER_COUNT,
        "heads": HEAD_COUNT,
        "topk": TOPK,
        "top_sensitive_heads": SENSITIVE_HEAD_COUNT,
        "carrier_count": CARRIER_COUNT,
        "shard_size": 8,
        "profile_sha256": hashlib.sha256(profile).hexdigest(),
        "spans_sha256": hashlib.sha256(spans).hexdigest(),
        "proof_context": CONTEXT.decode(),
    }

    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("profile.tcap", profile)
        archive.writestr("spans.bin", spans)
        archive.writestr("nonce.bin", nonce)
        archive.writestr(
            "manifest.json",
            json.dumps(manifest, indent=2, sort_keys=True),
        )

    return InstanceBundle(archive=archive_buffer.getvalue(), nonce=nonce)


def get_instance_secret() -> str:
    explicit = os.getenv("INSTANCE_SECRET")
    if explicit:
        return explicit

    dynamic_flag = os.environ["FLAG"]
    return hashlib.sha256(
        b"silent-heads-instance-secret:" + dynamic_flag.encode()
    ).hexdigest()
