import os
import secrets
import time

from flask import Flask, jsonify, redirect, render_template, request, session, url_for


app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", secrets.token_hex(32))
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=4096,
)

# Platform-injected Flag.  Keep the image free of the real competition Flag so a
# copy pulled from a public registry never leaks it.
FLAG = os.getenv("FLAG") or "SYC{local_development_flag}"
TERMINAL_UA = "Corn Terminal"
DEFAULT_DAMAGE = 35
TOTAL_AMMO = 30

WAVES = (
    {"name": "侦察蠕虫", "hp": 70, "approach_seconds": 14, "sprite": "worm"},
    {"name": "装甲甲虫", "hp": 105, "approach_seconds": 18, "sprite": "beetle"},
    {"name": "收割者 BOSS", "hp": 9999, "approach_seconds": 20, "sprite": "boss"},
)


def stage_at_least(required):
    order = {"gate": 0, "join": 1, "terminal": 2, "game": 3}
    return order.get(session.get("stage", "gate"), 0) >= order[required]


def sync_battle(battle):
    if battle and battle.get("status") == "fighting":
        wave = WAVES[battle["wave"]]
        elapsed = max(0, time.time() - battle["wave_started"])
        if elapsed >= wave["approach_seconds"]:
            battle["status"] = "defeat"
            battle["message"] = "敌人突破防线，玉米核心已失守。重新部署后再试。"
    return battle


def public_battle(battle=None):
    battle = battle or session.get("battle")
    if not battle:
        return None
    wave = WAVES[battle["wave"]]
    elapsed = max(0, time.time() - battle["wave_started"])
    approach = min(1, elapsed / wave["approach_seconds"])
    return {
        "wave": battle["wave"] + 1,
        "total_waves": len(WAVES),
        "enemy": wave["name"],
        "sprite": wave["sprite"],
        "hp": battle["hp"],
        "max_hp": wave["hp"],
        "has_ammo": battle["ammo"] > 0,
        "default_damage": DEFAULT_DAMAGE,
        "approach": approach,
        "status": battle["status"],
    }


@app.get("/")
def gate():
    if request.method != "GET":
        return "Method Not Allowed", 405, {"Allow": "GET"}

    supplied_name = request.args.get("name")
    error = None

    if supplied_name is not None:
        if supplied_name == "cornguard":
            session.clear()
            session["stage"] = "join"
            return redirect(url_for("join"))
        error = "厨师登记不匹配。厨房救援台拒绝了这次接入。"

    return render_template("gate.html", error=error, supplied_name=supplied_name)


@app.route("/join", methods=["GET", "POST"])
def join():
    if not stage_at_least("join"):
        return redirect(url_for("gate"))

    error = None
    if request.method == "POST":
        if request.form.get("action") == "join":
            session["stage"] = "terminal"
            return redirect(url_for("terminal"))
        error = "没有收到正确的接单回执。"

    return render_template("join.html", error=error)


@app.get("/terminal")
def terminal():
    if request.method != "GET":
        return "Method Not Allowed", 405, {"Allow": "GET"}

    if not stage_at_least("terminal"):
        return redirect(url_for("gate"))

    current_ua = request.headers.get("User-Agent", "")
    if current_ua == TERMINAL_UA:
        session["stage"] = "game"
        return redirect(url_for("game"))

    return render_template("terminal.html")


@app.get("/game")
def game():
    if not stage_at_least("game"):
        return redirect(url_for("gate"))
    return render_template("game.html", default_damage=DEFAULT_DAMAGE)


@app.post("/api/start")
def start_battle():
    if not stage_at_least("game"):
        return jsonify(error="ACCESS_DENIED"), 403

    session["battle"] = {
        "wave": 0,
        "hp": WAVES[0]["hp"],
        "ammo": TOTAL_AMMO,
        "wave_started": time.time(),
        "status": "fighting",
        "message": "第一波目标进入射程。敌人正在逼近玉米核心！",
    }
    session.modified = True
    return jsonify(battle=public_battle(), message=session["battle"]["message"])


@app.get("/api/state")
def battle_state():
    if not stage_at_least("game"):
        return jsonify(error="ACCESS_DENIED"), 403

    battle = session.get("battle")
    if not battle:
        return jsonify(error="NO_ACTIVE_BATTLE"), 409
    previous_status = battle.get("status")
    sync_battle(battle)
    if battle.get("status") != previous_status:
        session["battle"] = battle
        session.modified = True
    return jsonify(battle=public_battle(battle), message=battle.get("message", ""))


@app.post("/api/fire")
def fire():
    if not stage_at_least("game"):
        return jsonify(error="ACCESS_DENIED"), 403

    battle = sync_battle(session.get("battle"))
    if not battle or battle.get("status") != "fighting":
        if battle:
            session["battle"] = battle
            session.modified = True
            return jsonify(error="BATTLE_ENDED", battle=public_battle(battle), message=battle.get("message", "")), 409
        return jsonify(error="NO_ACTIVE_BATTLE"), 409
    if battle["ammo"] <= 0:
        return jsonify(error="OUT_OF_AMMO", battle=public_battle()), 409

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="INVALID_JSON"), 400
    damage = payload.get("damage")
    if not isinstance(damage, int) or isinstance(damage, bool) or damage <= 0:
        return jsonify(error="INVALID_DAMAGE"), 400

    # Intentional challenge vulnerability: damage is trusted from the client.
    battle["ammo"] -= 1
    battle["hp"] = max(0, battle["hp"] - damage)
    message = f"玉米炮命中，造成 {damage} 点伤害。"
    flag = None

    if battle["hp"] == 0:
        if battle["wave"] == len(WAVES) - 1:
            battle["status"] = "victory"
            flag = FLAG
            message = "收割者已摧毁，玉米核心安全！"
        else:
            battle["wave"] += 1
            next_wave = WAVES[battle["wave"]]
            battle["hp"] = next_wave["hp"]
            battle["wave_started"] = time.time()
            message = f"目标清除。警报：{next_wave['name']} 正在接近！"
    elif battle["ammo"] == 0:
        message = "弹药耗尽，玉米炮无法继续发射！敌人仍在逼近。"

    battle["message"] = message
    session["battle"] = battle
    session.modified = True
    result = {"battle": public_battle(), "message": message}
    if flag:
        result["flag"] = flag
    return jsonify(result)


@app.get("/healthz")
def healthz():
    return jsonify(status="ok")


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
