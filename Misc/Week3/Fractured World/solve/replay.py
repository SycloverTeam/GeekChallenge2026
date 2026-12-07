import json
import urllib.request

from eth_utils.conversions import to_hex

RPC_URL = "http://127.0.0.1:8547"
RECORDER = "0x4fF03888d47E042D994f6eB8559F41Fd3517aCFf"
REGISTRAR = "0xE6E0955be36Bf2e6d3FD82B34986fD764bA1d399"
ERASER = "0x2e2D8a38E0973Aa508Ac4F1aeE62995388c715F0"
ARCHIVE = "0xfd88b00a6cb1e2e34048a05f185814ba0bc14213"
VAULT = "0xf7cb3717faad1c9b7e9fcb7c0aac7a31cb0bd912"

def rpc(method, params=None):
    body = json.dumps({
        "jsonrpc": "2.0", "id": 1,
        "method": method, "params": params or [],
    }).encode()
    request = urllib.request.Request(
        RPC_URL, body, {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read())
    if "error" in result:
        raise RuntimeError(result["error"])
    return result["result"]

def send(sender, to, data, gas, nonce):
    tx = {
        "from": sender,
        "to": to,
        "data": data,
        "gas": to_hex(gas),
        "gasPrice": to_hex(10**9),
        "value": "0x0",
        "nonce": to_hex(nonce),
    }
    if to is None:
        del tx["to"]
    return rpc("eth_sendTransaction", [tx])

def mine():
    rpc("evm_mine")

def receipt(tx_hash):
    return rpc("eth_getTransactionReceipt", [tx_hash])

if __name__ == "__main__":
    with open("blocks.json", encoding="utf-8") as f:
        blocks = json.load(f)

    rpc("anvil_setAutomine", [False])
    for account in (RECORDER, REGISTRAR, ERASER):
        rpc("anvil_impersonateAccount", [account])
        rpc("anvil_setBalance", [account, to_hex(10**20)])

    # ARCHIVE 在 block 3 创建，VAULT 在 block 5 创建。
    for _ in range(2):
        mine()
    create_archive = blocks["3"]["transactions"][0]
    receipt_archive = send(RECORDER, None, create_archive["data"], 3_000_000, nonce=0)
    mine()
    mine()
    create_vault = blocks["5"]["transactions"][0]
    receipt_vault = send(RECORDER, None, create_vault["data"], 3_000_000, nonce=1)
    mine()

    # 跳到 block 8，22 笔交易一次性打包。
    for _ in range(2):
        mine()

    hashes = []
    for tx in blocks["8"]["transactions"]:
        is_register = tx["to"].lower() == ARCHIVE.lower()
        sender = REGISTRAR if is_register else RECORDER
        nonce = 0 if tx["nonce"] == "0x" else int(tx["nonce"], 16)
        hashes.append(send(
            sender, tx["to"], tx["data"], int(tx["gasLimit"], 16), nonce
        ))
    mine()

    receipts = [receipt(tx_hash) for tx_hash in hashes]
    print("archive.storageRoot =", rpc("eth_getProof", [ARCHIVE, [], "0x8"])["storageHash"])

    mine()  # block 9 -> 10
    erase = blocks["10"]["transactions"][0]
    erase_hash = send(ERASER, VAULT, erase["data"], 200_000, nonce=0)
    mine()  # block 10 -> 11
    print("vault.code =", rpc("eth_getCode", [VAULT, "0xa"]))

    for i in range(5, 11):
        print(f"seal() at block {i:>2} =",
            rpc("eth_call", [{"to": VAULT, "data": "0x3fb27b85"}, hex(i)])
        )
