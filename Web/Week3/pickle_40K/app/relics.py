import os
from typing import Any


def _coerce_state(state: Any) -> dict[str, Any]:
    if isinstance(state, dict):
        return dict(state)
    return {"memo": str(state)}


def _clip(value: Any, limit: int = 96) -> str:
    return str(value)[:limit]


def _vault_root() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "relic_archives")


def _bind_vault_path(vault: str, marker: str) -> str:
    return os.path.join(vault, marker)


def _sanctioned(vault: str, candidate: str) -> bool:
    return candidate.startswith(vault)


def _read_scroll(candidate: str) -> str:
    with open(candidate, "r", encoding="utf-8", errors="replace") as fp:
        return fp.read()


class DispatchOrder:
    def __init__(
        self,
        seal_id: str,
        clearance: str,
        issued_by: str,
        priority: str,
        fleet: str,
        regiment: str,
        destination: str,
        munitions: list[str],
    ):
        self.seal_id = seal_id
        self.clearance = clearance
        self.issued_by = issued_by
        self.priority = priority
        self.fleet = fleet
        self.regiment = regiment
        self.destination = destination
        self.munitions = munitions

    @classmethod
    def from_profile(cls, profile: dict[str, Any]):
        return cls(
            seal_id=profile["seal_id"],
            clearance=profile["clearance"],
            issued_by=profile["issued_by"],
            priority=profile["priority"],
            fleet=profile["fleet"],
            regiment=profile["regiment"],
            destination=profile["destination"],
            munitions=profile["munitions"],
        )

    def to_summary(self):
        return (
            "调度令已载入",
            [
                ("seal_id", self.seal_id),
                ("clearance", self.clearance),
                ("issued_by", self.issued_by),
                ("priority", self.priority),
                ("fleet", self.fleet),
                ("regiment", self.regiment),
                ("destination", self.destination),
                ("munitions", self.munitions),
            ],
        )


class ServitorMemo:
    def __init__(self, message: str = ""):
        self.message = message

    def to_summary(self):
        return "机仆备忘录", [("message", self.message)]


class PuritySeal:
    def __init__(self, seal: str = "", authority: str = "Administratum"):
        self.seal = seal
        self.authority = authority
        self.status = "pending"

    def __setstate__(self, state: dict[str, Any]):
        data = _coerce_state(state)
        self.seal = _clip(data.get("seal", ""))
        self.authority = _clip(data.get("authority", "Administratum"))
        self.status = "verified" if self.seal.startswith("ASTRA-") else "rejected"

    def to_summary(self):
        return "圣印校验记录", [("authority", self.authority), ("status", self.status)]


class VoxPacket:
    def __init__(self, channel: str = "vox-null", message: str = ""):
        self.channel = channel
        self.message = message

    def __setstate__(self, state: dict[str, Any]):
        data = _coerce_state(state)
        self.channel = _clip(data.get("channel", "vox-null"), 32)
        self.message = _clip(data.get("message", ""), 160)

    def to_summary(self):
        return "Vox 数据包", [("channel", self.channel), ("message", self.message)]


class MissionCache:
    def __init__(self, cache_id: str = "unindexed", entries: list[str] | None = None):
        self.cache_id = cache_id
        self.entries = entries or []

    def __setstate__(self, state: dict[str, Any]):
        data = _coerce_state(state)
        self.cache_id = os.path.basename(_clip(data.get("cache_id", "unindexed"), 64))
        self.entries = [_clip(item, 48) for item in data.get("entries", [])[:4]]

    def to_summary(self):
        return "任务缓存", [("cache_id", self.cache_id), ("entries", ", ".join(self.entries))]


class SanctionedReport:
    def __init__(self, template: str = "", subject: str = "unknown"):
        self.template = template
        self.subject = subject
        self.output = ""

    def __setstate__(self, state: dict[str, Any]):
        data = _coerce_state(state)
        self.template = _clip(data.get("template", ""), 120)
        self.subject = _clip(data.get("subject", "unknown"), 48)
        self.output = self.template.replace("{{ subject }}", self.subject)

    def to_summary(self):
        return "准许报告", [("subject", self.subject), ("output", self.output)]


class RouteCipher:
    def __init__(self, route: str = "", salt: str = ""):
        self.route = route
        self.salt = salt
        self.digest = ""

    def __setstate__(self, state: dict[str, Any]):
        data = _coerce_state(state)
        self.route = _clip(data.get("route", ""), 64)
        self.salt = _clip(data.get("salt", ""), 16)
        self.digest = hex(sum(map(ord, self.route + self.salt)) & 0xFFFF)

    def to_summary(self):
        return "航线密文", [("route", self.route), ("digest", self.digest)]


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

    def to_summary(self):
        return (
            "档案碎片已恢复",
            [
                ("fragment_id", getattr(self, "fragment_id", "unindexed")),
                ("archive_path", getattr(self, "archive_path", "")),
                ("content", getattr(self, "content", "")),
            ],
        )
