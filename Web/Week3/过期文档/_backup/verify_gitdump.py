import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

SRC = r"D:\2026极客web出题\git泄露打redis"
WORK = r"C:\Users\destiny\AppData\Local\Temp\gitredis_sim"
PORT = 18003
BASE = "http://127.0.0.1:%d" % PORT


def sh(args, cwd=None, check=True):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        print("CMD FAILED:", args, "\n", r.stdout, r.stderr)
        sys.exit(1)
    return r.stdout


if os.path.isdir(WORK):
    shutil.rmtree(WORK, ignore_errors=True)
os.makedirs(WORK)

# 复刻 Dockerfile 的 COPY 与 git 步骤
shutil.copy(os.path.join(SRC, "app.py"), WORK)
shutil.copy(os.path.join(SRC, ".env"), WORK)
shutil.copytree(os.path.join(SRC, "templates"), os.path.join(WORK, "templates"))
shutil.copytree(os.path.join(SRC, "static"), os.path.join(WORK, "static"))

sh(["git", "init", "-b", "main"], cwd=WORK)
sh(["git", "add", "-A"], cwd=WORK)
sh(["git", "-c", "user.email=dev@ctf.local", "-c", "user.name=dev", "commit", "-m", "init project"], cwd=WORK)
os.remove(os.path.join(WORK, ".env"))
with open(os.path.join(WORK, ".gitignore"), "w", encoding="utf-8") as f:
    f.write("*.env\n")
sh(["git", "add", "-A"], cwd=WORK)
sh(["git", "-c", "user.email=dev@ctf.local", "-c", "user.name=dev", "commit", "-m", "fix: remove .env, load secret from env"], cwd=WORK)

shutil.copy(os.path.join(SRC, "gen_flag.py"), WORK)
shutil.copy(os.path.join(SRC, "entrypoint.sh"), WORK)

# 起服务（cwd=WORK，复刻 os.getcwd() 泄露 .git 的真实行为）
env = dict(os.environ)
env["JWT_SECRET"] = "Syc_g1t_hist0ry_2026"
srv = subprocess.Popen(
    [sys.executable, "-m", "flask", "--app", "app", "run", "--port", str(PORT), "--no-reload"],
    cwd=WORK, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
time.sleep(4)
try:
    for _ in range(20):
        try:
            urllib.request.urlopen(BASE + "/login", timeout=1)
            break
        except Exception:
            time.sleep(0.5)

    dump = os.path.join(WORK, "_gitdump")
    sh(["git-dumper", BASE + "/", dump])

    log = sh(["git", "-C", dump, "log", "-p", "--all"])
    m = re.search(r"JWT_SECRET=(\S+)", log)
    print("[1] secret in git history:", m.group(1) if m else "NOT FOUND")

    admin = open(os.path.join(dump, "templates", "admin.html"), encoding="utf-8").read()
    print("[2] dumped admin.html contains 'gopher':", "gopher" in admin.lower())
    print("[3] dumped admin.html input line:", [l.strip() for l in admin.splitlines() if 'id="url"' in l])

    appdc = open(os.path.join(dump, "app.py"), encoding="utf-8").read()
    print("[4] dumped app.py has 'only gopher':", "only gopher" in appdc)
    print("[5] dumped app.py has 'unsupported resource':", "unsupported resource" in appdc)
    print("[6] dumped app.py has 'gopher error':", "gopher error" in appdc)

    full = sh(["git", "-C", dump, "log", "-p", "--all"]) + "".join(
        open(os.path.join(dump, p), encoding="utf-8", errors="replace").read()
        for p in ("app.py", "templates/admin.html")
    )
    print("[7] ANY 'gopher://...' placeholder anywhere in dump:", "gopher://..." in full)
finally:
    srv.terminate()
    try:
        srv.wait(timeout=5)
    except Exception:
        srv.kill()
