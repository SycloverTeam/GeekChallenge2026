import os
import socket
import jwt
import urllib.parse
import urllib.request
from urllib.parse import urlparse
from flask import Flask, request, jsonify, render_template, redirect, send_from_directory, abort

app = Flask(__name__)
SECRET_KEY = os.getenv("JWT_SECRET", "dev_default_change_me")

users = {}


@app.route("/")
def index():
    return redirect("/login")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")
    u = request.form.get("username", "").strip()
    p = request.form.get("password", "")
    if not u or not p:
        return render_template("register.html", error="用户名和密码不能为空"), 400
    if u in users:
        return render_template("register.html", error="用户名已存在"), 400
    users[u] = p
    return redirect("/login?registered=1")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        registered = request.args.get("registered") == "1"
        return render_template("login.html", registered=registered)
    u = request.form.get("username", "").strip()
    p = request.form.get("password", "")
    if u in users and users[u] == p:
        token = jwt.encode({"sub": u, "role": "user"}, SECRET_KEY, algorithm="HS256")
        resp = redirect("/home")
        resp.set_cookie("token", token)
        return resp
    return render_template("login.html", error="用户名或密码错误"), 401


def get_payload():
    token = request.headers.get("Authorization", "")
    if token.startswith("Bearer "):
        token = token[7:]
    if not token:
        token = request.cookies.get("token", "")
    if not token:
        return None
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    except Exception:
        return None


@app.route("/home")
def home():
    p = get_payload()
    if not p:
        return redirect("/login")
    return render_template("home.html", username=p.get("sub"), role=p.get("role"))


@app.route("/admin")
def admin():
    p = get_payload()
    if not p or p.get("role") != "root":
        return render_template("error.html", msg="who are you?"), 403
    return render_template("admin.html")


@app.route("/admin/fetch")
def fetch():
    p = get_payload()
    if not p or p.get("role") != "root":
        return "who are you?", 403
    url = request.args.get("url", "")
    if not url:
        return "url?"
    u = urlparse(url)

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

    if u.scheme != "gopher":
        return "unsupported resource", 400

    data = urllib.parse.unquote_to_bytes(u.path[2:])
    try:
        s = socket.create_connection((u.hostname, u.port or 70), timeout=5)
        s.sendall(data)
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
        return resp
    except Exception:
        return "request failed", 502


@app.route("/<path:path>")
def static_files(path):
    if path.startswith(".git"):
        return send_from_directory(os.getcwd(), path)
    abort(404)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
