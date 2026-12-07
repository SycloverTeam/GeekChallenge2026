"""
# blocks[i]:   London / Paris / Shanghai
#   [0] list(len=16)      => header
#     (0) bytes(len=32)         -> parentHash
#     (1) bytes(len=32)         -> ommersHash
#     (2) bytes(len=20)         -> beneficiary / miner
#     (3) bytes(len=32)         -> stateRoot
#     (4) bytes(len=32)         -> transactionsRoot
#     (5) bytes(len=32)         -> receiptsRoot
#     (6) bytes(len=256)        -> logsBloom
#     (7) bytes(len=1)          -> difficulty
#     (8) bytes(len=0/1/1)      -> number
#     (9) bytes(len=4)          -> gasLimit
#     (10) bytes(len=0/3/3)     -> gasUsed
#     (11) bytes(len=0/4/4)     -> timestamp
#     (12) bytes(len=97)        -> extraData
#     (13) bytes(len=32)        -> mixHash
#     (14) bytes(len=8)         -> nonce
#     (15) bytes(len=4)         -> baseFeePerGas
#   [1] list(len=0/1/22)  => tx
#   [2] list(len=0)       => uncles 
"""

import json
from rlp.codec import consume_item

def rlp_decode() -> dict[int, dict[str, dict | list]]:
    tx_names = [
        "nonce",
        "gasPrice",
        "gasLimit",
        "to",
        "value",
        "data",
        "v",
        "r",
        "s"
    ]

    header_names = [
        "parentHash",
        "ommersHash",
        "beneficiary",
        "stateRoot",
        "transactionsRoot",
        "receiptsRoot",
        "logsBloom",
        "difficulty",
        "number",
        "gasLimit",
        "gasUsed",
        "timestamp",
        "extraData",
        "mixHash",
        "nonce",
        "baseFeePerGas",
    ]

    def to_hex(value):
        if isinstance(value, bytes):
            return "0x" + value.hex()
        if isinstance(value, list):
            return [to_hex(x) for x in value]
        return value

    def parse(data, names) -> dict:
        return {
            name: to_hex(value) for name, value in zip(names, data)
        }

    with open("./attachment/chain.dat", "rb") as f:
        chain_data = f.read()
        blocks = []
        pos = 0
        while pos < len(chain_data):
            item, _, end = consume_item(chain_data, pos)
            blocks.append(item)
            pos = end

    block_dict = {}
    for i, item in enumerate(blocks):
        block_dict[i] = {
            "header": parse(item[0], header_names),
            "transactions": [parse(tx, tx_names) for tx in item[1]],
            "uncles": [x.hex() for x in item[2]]
    }

    with open("blocks.json", "w", encoding="utf-8") as f:
        json.dump(rlp_decode(), f, indent=2, ensure_ascii=False)
    return block_dict

if __name__ == "__main__":
    rlp_decode()
