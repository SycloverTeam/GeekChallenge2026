from __future__ import annotations

import hmac
import io
import os
from functools import lru_cache

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field

from challenge_core import (
    build_instance_bundle,
    expected_proof,
    get_instance_secret,
)


app = FastAPI(
    title="Silent Heads Audit Node",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


class ProofRequest(BaseModel):
    proof: str = Field(pattern=r"^[0-9a-fA-F]{64}$")


LANDING_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Silent Heads</title>
  <style>
    * { box-sizing: border-box; }
    :root {
      color-scheme: light;
      font-family: Inter, ui-sans-serif, -apple-system, BlinkMacSystemFont,
                   "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif;
      color: #1d2a3a;
      background: #f7faff;
    }
    body {
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 32px 20px;
      background:
        radial-gradient(circle at 15% 15%, #eaf4ff 0, transparent 34%),
        radial-gradient(circle at 85% 80%, #edf9f4 0, transparent 32%),
        #f8fbff;
    }
    main {
      width: min(720px, 100%);
      padding: 42px;
      border: 1px solid #e3eaf3;
      border-radius: 20px;
      background: rgba(255, 255, 255, .96);
      box-shadow: 0 22px 60px rgba(45, 79, 120, .12);
    }
    .status {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 7px 11px;
      border-radius: 999px;
      background: #edf9f2;
      color: #268052;
      font-size: 13px;
      font-weight: 700;
      letter-spacing: .04em;
    }
    .status::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #39b977;
      box-shadow: 0 0 0 4px rgba(57, 185, 119, .13);
    }
    h1 {
      margin: 22px 0 10px;
      color: #152237;
      font-size: clamp(32px, 6vw, 48px);
      line-height: 1.05;
      letter-spacing: -.035em;
    }
    .lead {
      margin: 0;
      max-width: 610px;
      color: #607087;
      font-size: 16px;
      line-height: 1.75;
    }
    .download-panel {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 20px;
      margin: 30px 0;
      padding: 19px 20px;
      border: 1px solid #e4ebf4;
      border-radius: 14px;
      background: #f9fbfe;
    }
    .download-panel strong { display: block; margin-bottom: 4px; }
    .download-panel small { color: #8190a4; }
    a, button {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border: 1px solid #2774e6;
      border-radius: 10px;
      background: #2878ed;
      color: #fff;
      padding: 12px 18px;
      cursor: pointer;
      text-decoration: none;
      font: inherit;
      font-weight: 650;
      white-space: nowrap;
      transition: transform .15s ease, background .15s ease, box-shadow .15s ease;
    }
    a:hover, button:hover {
      background: #1768dc;
      box-shadow: 0 8px 22px rgba(40, 120, 237, .23);
      transform: translateY(-1px);
    }
    label {
      display: block;
      margin-bottom: 9px;
      color: #34445a;
      font-size: 14px;
      font-weight: 700;
    }
    form { display: flex; gap: 10px; }
    input {
      flex: 1;
      min-width: 0;
      padding: 13px 14px;
      border: 1px solid #ced9e7;
      border-radius: 10px;
      outline: none;
      background: #fff;
      color: #203047;
      font: 14px ui-monospace, SFMono-Regular, Consolas, monospace;
      transition: border .15s ease, box-shadow .15s ease;
    }
    input:focus {
      border-color: #5594ee;
      box-shadow: 0 0 0 4px rgba(40, 120, 237, .11);
    }
    input::placeholder { color: #9aa8b9; }
    #result {
      min-height: 24px;
      margin: 14px 0 0;
      color: #268052;
      font: 14px ui-monospace, SFMono-Regular, Consolas, monospace;
      overflow-wrap: anywhere;
    }
    .footer {
      margin-top: 26px;
      padding-top: 20px;
      border-top: 1px solid #edf1f6;
      color: #98a5b5;
      font-size: 13px;
    }
    @media (max-width: 620px) {
      main { padding: 28px 22px; }
      .download-panel, form { align-items: stretch; flex-direction: column; }
      a, button { width: 100%; }
    }
  </style>
</head>
<body>
  <main>
    <span class="status">审计节点在线</span>
    <h1>Silent Heads</h1>
    <p class="lead">下载你的个性化证据包，恢复 instance proof，并将结果提交至审计节点</p>
    <section class="download-panel">
      <div>
        <strong>Personalized evidence</strong>
        <small>注意力分布记录、Token 区间、实例清单和随机数</small>
      </div>
      <a href="/api/instance">Download instance.zip</a>
    </section>
    <label for="proof">Instance proof</label>
    <form id="proof-form">
      <input id="proof" maxlength="64" placeholder="64-character hexadecimal proof" required>
      <button type="submit">Verify</button>
    </form>
    <p id="result"></p>
    <div class="footer">The heads never spoke, but their attention did.</div>
  </main>
  <script>
    document.getElementById('proof-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const result = document.getElementById('result');
      const proof = document.getElementById('proof').value.trim();
      result.textContent = 'Verifying...';
      try {
        const response = await fetch('/api/verify', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({proof})
        });
        const data = await response.json();
        result.textContent = data.ok ? data.flag : 'Invalid proof.';
      } catch (_) {
        result.textContent = 'Audit node unavailable.';
      }
    });
  </script>
</body>
</html>
"""


def _normalize_token(value: str | None) -> str:
    platform_team = os.getenv("TEAM_ID")
    if platform_team:
        token = platform_team
    elif os.getenv("ALLOW_TEAM_TOKEN") == "1":
        token = value or "default-team"
    else:
        # The normal deployment creates one container per team. Ignoring
        # attacker-controlled cache keys keeps instance generation bounded.
        token = "default-team"
    if not 1 <= len(token) <= 128:
        raise HTTPException(status_code=400, detail="invalid team token")
    return token


@lru_cache(maxsize=16)
def _cached_archive(team_token: str) -> bytes:
    return build_instance_bundle(
        get_instance_secret(),
        team_token,
    ).archive


@app.get("/healthz")
def healthz() -> dict[str, bool]:
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return LANDING_PAGE


@app.get("/api/instance")
def instance(x_team_token: str | None = Header(default=None)) -> StreamingResponse:
    team_token = _normalize_token(x_team_token)
    archive = _cached_archive(team_token)
    return StreamingResponse(
        io.BytesIO(archive),
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="instance.zip"',
            "Cache-Control": "private, max-age=3600",
        },
    )


@app.post("/api/verify")
def verify(
    body: ProofRequest,
    x_team_token: str | None = Header(default=None),
) -> dict[str, str | bool]:
    team_token = _normalize_token(x_team_token)
    expected = expected_proof(get_instance_secret(), team_token)
    if not hmac.compare_digest(body.proof.lower(), expected):
        return {"ok": False}

    flag = os.environ["FLAG"]
    return {"ok": True, "flag": flag}
