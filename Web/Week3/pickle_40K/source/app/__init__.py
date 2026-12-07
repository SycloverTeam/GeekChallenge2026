import base64
import binascii
import os
import pickle
import secrets
from typing import Any

from flask import Flask, Response, abort, jsonify, render_template, request

from .edict_unpickler import load_relic
from .relics import DispatchOrder


app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("APP_SECRET", secrets.token_hex(16))

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
PUBLIC_ARCHIVE_ROOT = os.path.join(APP_ROOT, "public_archives")


def make_profile() -> dict[str, Any]:
    fleets = [
        {
            "fleet": "Indomitus Crusade Fleet Quintus",
            "regiment": "Cadian 8th Shock Troops",
            "destination": "Segmentum Obscurus / Mandeville Point IX",
            "munitions": ["lasgun cell crate", "promethium ration", "void-sealed medicae kit"],
        },
        {
            "fleet": "Adeptus Administratum Tithe Convoy 73",
            "regiment": "Armageddon Steel Legion Detachment",
            "destination": "Ultima Segmentum / Vigilus relay orbit",
            "munitions": ["chimera track assembly", "plasma coil", "corpse-starch pack"],
        },
        {
            "fleet": "Rogue Trader Charter Auxilia",
            "regiment": "Mordian Iron Guard Honor Cohort",
            "destination": "Segmentum Solar / Pharos beacon corridor",
            "munitions": ["vox cipher wafer", "storm bolter magazine", "stasis-sealed orders"],
        },
    ]
    selected = secrets.choice(fleets)
    return {
        "seal_id": f"ASTRA-{secrets.token_hex(3).upper()}",
        "clearance": "Administratum logistic-grade",
        "issued_by": "Magos Logisticae Hestaphon-9",
        "priority": secrets.choice(["tithe-normal", "crusade-urgent", "inquisitorial-shadow"]),
        **selected,
    }


def export_token(profile: dict[str, Any]) -> str:
    order = DispatchOrder.from_profile(profile)
    raw = pickle.dumps(order, protocol=4)
    return base64.b64encode(raw).decode("ascii")


def decode_token(token: str) -> bytes:
    compact = "".join(token.split())
    if not compact:
        raise ValueError("empty dispatch edict")
    try:
        return base64.b64decode(compact, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("invalid dispatch edict") from exc


def stringify(value: Any, depth: int = 0) -> str:
    if depth >= 4:
        return f"<{type(value).__name__} depth limit>"
    if hasattr(value, "to_summary"):
        title, rows = value.to_summary()
        details = "; ".join(
            f"{key}={stringify(item, depth + 1)}" for key, item in rows
        )
        return f"{title} ({details})"
    if isinstance(value, (list, tuple, set)):
        return ", ".join(stringify(item, depth + 1) for item in value)
    if isinstance(value, dict):
        return ", ".join(
            f"{key}={stringify(item, depth + 1)}" for key, item in value.items()
        )
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    return str(value)


def summarize_object(obj: Any) -> tuple[str, list[tuple[str, str]]]:
    if hasattr(obj, "to_summary"):
        title, rows = obj.to_summary()
        return title, [(str(key), stringify(value)) for key, value in rows]
    if isinstance(obj, dict):
        return "调度令已载入", [(str(k), stringify(v)) for k, v in obj.items()]
    if isinstance(obj, (bytes, bytearray)):
        return "机仆返回了一段 Vox 转录", [("transcript", stringify(obj))]
    return f"未知圣物类型: {type(obj).__name__}", [("repr", repr(obj))]


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/export")
def export():
    profile = make_profile()
    token = export_token(profile)
    return render_template("export.html", profile=profile, token=token)


@app.get("/api/export")
def api_export():
    profile = make_profile()
    return jsonify(
        {
            "profile": profile,
            "sealed_dispatch": export_token(profile),
            "archive_hint": "/archive?name=public/edict_format.txt",
        }
    )


@app.get("/archive")
def archive():
    name = request.args.get("name", "public/edict_format.txt")
    archive_root = os.path.realpath(PUBLIC_ARCHIVE_ROOT)
    target = os.path.realpath(os.path.join(archive_root, name))

    try:
        inside_archive = os.path.commonpath((archive_root, target)) == archive_root
    except ValueError:
        inside_archive = False
    if not inside_archive:
        abort(403)
    if not os.path.isfile(target):
        abort(404)

    with open(target, "r", encoding="utf-8", errors="replace") as fp:
        return Response(fp.read(), content_type="text/plain; charset=utf-8")


@app.route("/import", methods=["GET", "POST"])
def import_profile():
    error = None
    result_title = None
    result_rows = None

    if request.method == "POST":
        token = request.form.get("profile", "")
        try:
            raw = decode_token(token)
            loaded = load_relic(raw)
            if not isinstance(loaded, DispatchOrder):
                raise ValueError("dispatch edict must contain a DispatchOrder")
            result_title, result_rows = summarize_object(loaded)
        except ValueError as exc:
            error = str(exc)
        except Exception as exc:  # Keep challenge feedback useful without dumping a traceback.
            error = f"machine spirit rejected the edict: {type(exc).__name__}"

    return render_template(
        "import.html",
        error=error,
        result_title=result_title,
        result_rows=result_rows,
    )


@app.get("/healthz")
def healthz():
    return "ok\n"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "10083")))
