import rlp
import json
from eth_keys.datatypes import Signature
from eth_utils.crypto import keccak
from eth_utils.conversions import to_int, to_bytes
from rlp.sedes import big_endian_int


def hex_bytes(x):
    if not x:
        return b""
    return to_bytes(hexstr=x)


def hex_int(x):
    if not x or x == "0x":
        return 0
    return to_int(hexstr=x)


def sender(tx):
    # JSON hex → Python integers / bytes
    nonce = hex_int(tx["nonce"])
    gas_price = hex_int(tx["gasPrice"])
    gas = hex_int(tx["gasLimit"])
    to = hex_bytes(tx["to"])
    value = hex_int(tx["value"])
    data = hex_bytes(tx["data"])

    v = hex_int(tx["v"])
    r = hex_int(tx["r"])
    s = hex_int(tx["s"])

    fields = [
        big_endian_int.serialize(nonce),
        big_endian_int.serialize(gas_price),
        big_endian_int.serialize(gas),
        to,
        big_endian_int.serialize(value),
        data,
    ]

    if v >= 35:
        chain_id = (v - 35) // 2
        parity = (v - 35) % 2

        signing_fields = fields + [
            big_endian_int.serialize(chain_id),
            b"",
            b"",
        ]

    elif v in (27, 28):
        parity = v - 27
        signing_fields = fields

    else:
        raise ValueError(f"Unsupported v: {v}")

    msg_hash = keccak(rlp.encode(signing_fields))
    signature = Signature(vrs=(parity, r, s))
    public_key = signature.recover_public_key_from_msg_hash(msg_hash)

    origin = public_key.to_checksum_address()
    contract = None
    if to == b"":
        contract = "0x" + keccak(
            rlp.encode([
                bytes.fromhex(origin[2:]),
                big_endian_int.serialize(nonce)
            ])
        )[-20:].hex()

    return origin, contract

if __name__ == "__main__":
    with open("blocks.json", "r", encoding="utf-8") as f:
        blocks = json.load(f)
    for block_number, block in blocks.items():
        for tx_index, tx in enumerate(block.get("transactions", [])):
            address, contract_addr = sender(tx)
            print(f"Block {block_number:<2}, Tx {tx_index:<2} from {address}")
            if contract_addr is not None:
                print(f"\t Deployed contract: {contract_addr}")
