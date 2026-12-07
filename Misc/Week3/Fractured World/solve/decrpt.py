from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEYS = [
    bytes.fromhex("b19ccc045f7ef31a417bf3c15489a2ab48f9cc956b258ac9ce03418cac5e47f2"),
    bytes.fromhex("b68a392eb128f9e7e8d8c3f49b7c6024060281f31258ae2e014f83c303a05411")
]

if __name__ == "__main__":
    with open("./attachment/vault.enc", "rb") as f:
        enc = f.read()

    for i in range(8, len(enc) - 16):
        nonce, ct, tag = enc[:i], enc[i:-16], enc[-16:]
        for key in KEYS:
            try:
                flag = AESGCM(key).decrypt(nonce, ct + tag, None).decode()
                print(f"key  = 0x{key.hex()}")
                print(f"flag = {flag}")
            except Exception:
                continue
