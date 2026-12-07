"""一次性 nonce 的发放与消费。"""

import secrets
import time

NONCES = {}


def issue(cfg):
    now = time.time()
    for key, expiry in list(NONCES.items()):
        if expiry < now:
            del NONCES[key]
    nonce = secrets.token_hex(16)
    NONCES[nonce] = now + cfg.nonce_ttl
    return {"nonce": nonce, "message": f"{cfg.instance}:{nonce}", "ttl": cfg.nonce_ttl}


def consume(nonce):
    return NONCES.pop(nonce, None)


def handle(handler, cfg):
    handler.reply_json(issue(cfg))
