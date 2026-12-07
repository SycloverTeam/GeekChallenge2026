# Fractured World

首先看附件里的三个文件：`vault.enc` 直接说了就是 AES-256-GCM 密文，最后用；

`state.json` 里有两个地址，余额都是 0，大概是合约或 EOA 的地址。其中有第二个 `storageRoot` 是 0，在题目遵循 Ethereum 原生 Account 编码的情况下基本不应该出现。

> 注：正常 EOA 的空存储根是 `Keccak256(RLP("")) = 0x56e81f17…63b421`，不是 0；
>
> 有经验的话可以发现：`0xc5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470` = `keccak256("")`，由于第二个地址不会是 EOA，因此它只可能是被销毁的合约，`storageRoot` 是 0 是 geth 自己的定义。

#### 1. 从 `chain.dat` 解析出完整的区块信息

`chain.dat` 是一个普通的 data file，用 WinHex 打开或用 `xxd` 看：

```
$ xxd attachment/chain.dat | head
00000000: f902 71f9 026c a000 0000 0000 0000 0000  ..q..l..........
00000010: 0000 0000 0000 0000 0000 0000 0000 0000  ................
00000020: 0000 0000 0000 00a0 1dcc 4de8 dec7 5d7a  ..........M...]z
00000030: ab85 b567 b6cc d41a d312 451b 948a 7413  ...g......E...t.
00000040: f0a1 42fd 40d4 9347 9400 0000 0000 0000  ..B.@..G........
00000050: 0000 0000 0000 0000 0000 0000 00a0 0312  ................
00000060: d0f2 4b05 89d4 0c5b c42d 21ed 1d83 4f5a  ..K....[.-!...OZ
00000070: a0c9 0ec6 008c da37 0410 278a b294 a056  .......7..'....V
00000080: e81f 171b cc55 a6ff 8345 e692 c0f8 6e5b  .....U...E....n[
00000090: 48e0 1b99 6cad c001 622f b5e3 63b4 21a0  H...l...b/..c.!.
```

很明显是 RLP 编码，直接解析。区块头是 16 个字段，说明它还是 London/Paris 的格式；当前链的 genesis 也只配置到 `londonBlock: 0`。

```python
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

```

得到区块头形如：

```json
{
  "parentHash": "0x0000000000000000000000000000000000000000000000000000000000000000",
  "ommersHash": "0x1dcc4de8dec75d7aab85b567b6ccd41ad312451b948a7413f0a142fd40d49347",
  "beneficiary": "0x0000000000000000000000000000000000000000",
  "stateRoot": "0x0312d0f24b0589d40c5bc42d21ed1d834f5aa0c90ec6008cda370410278ab294",
  "transactionsRoot": "0x56e81f171bcc55a6ff8345e692c0f86e5b48e01b996cadc001622fb5e363b421",
  "receiptsRoot": "0x56e81f171bcc55a6ff8345e692c0f86e5b48e01b996cadc001622fb5e363b421",
  "logsBloom": "0x00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000",
  "difficulty": "0x01",
  "number": "0x",
  "gasLimit": "0x01c9c380",
  "gasUsed": "0x",
  "timestamp": "0x",
  "extraData": "0x00000000000000000000000000000000000000000000000000000000000000004ff03888d47e042d994f6eb8559f41fd3517acff0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000",
  "mixHash": "0x0000000000000000000000000000000000000000000000000000000000000000",
  "nonce": "0x0000000000000000",
  "baseFeePerGas": "0x3b9aca00"
}
```

观察创世区块区块头：

- block 0 是 117 字节，中间有 20 字节像是地址；
- 后续块是 97 字节。

这是很典型的 Clique PoA 布局。因此 block 0 的部署者就是 `0x4ff03888d47e042d994f6eb8559f41fd3517acff`，这个地址也在后面的交易中频繁出现。

#### 2. 分析区块内部的交易 

再来看第三个块内的一笔交易：

```json
{
  "nonce": "0x",
  "gasPrice": "0x3b9aca00",
  "gasLimit": "0x2dc6c0",
  "to": "0x",
  "value": "0x",
  "data": "0x60a060405234801561001057600080fd5b5060405161048f38038061048f83398101604081905261002f91610040565b6001600160a01b0316608052610070565b60006020828403121561005257600080fd5b81516001600160a01b038116811461006957600080fd5b9392505050565b6080516103f6610099600039600081816101150152818161014c01526102b501526103f66000f3fe608060405234801561001057600080fd5b50600436106100625760003560e01c806301ac42931461006757806315243c561461009a5780633dd8a007146100af57806399386144146100cf578063aced166114610110578063b75c7dc614610137575b600080fd5b610087610075366004610339565b60016020526000908152604090205481565b6040519081526020015b60405180910390f35b6100ad6100a8366004610352565b61014a565b005b6100876100bd366004610339565b60026020526000908152604090205481565b6100f86100dd366004610339565b6000602081905290815260409020546001600160a01b031681565b6040516001600160a01b039091168152602001610091565b6100f87f000000000000000000000000000000000000000000000000000000000000000081565b6100ad610145366004610339565b6102aa565b7f00000000000000000000000000000000000000000000000000000000000000006001600160a01b03166001878760405160200161019b9291909182526001600160a01b0316602082015260400190565b60408051601f198184030181528282528051602091820120600084529083018083525260ff871690820152606081018590526080810184905260a0016020604051602081039080840390855afa1580156101f9573d6000803e3d6000fd5b505050602060405103516001600160a01b03161461022a57604051635cd5d23360e01b815260040160405180910390fd5b60008681526020818152604080832080546001600160a01b0319166001600160a01b038a16908117909155600183528184208890556002835292819020439055805192835290820186905287917fd92db819e1489b1bc4fbd34e0f9138db597a142b11bcfa8b1e5c473505c02553910160405180910390a2505050505050565b336001600160a01b037f000000000000000000000000000000000000000000000000000000000000000016146102f357604051631ea2564f60e31b815260040160405180910390fd5b60008181526020819052604080822080546001600160a01b03191690555182917fe5af7daed5ab2a2dc5f98d53619f05089c0c14d11a6621f6b906a2366c9a7ab391a250565b60006020828403121561034b57600080fd5b5035919050565b60008060008060008060c0878903121561036b57600080fd5b8635955060208701356001600160a01b038116811461038957600080fd5b945060408701359350606087013560ff811681146103a657600080fd5b9598949750929560808101359460a090910135935091505056fea26469706673582212204b692d09a54588557230af2bff666af94bfbae0afb1e4cec93edad4c8acf52f864736f6c634300081400330000000000000000000000004ff03888d47e042d994f6eb8559f41fd3517acff",
  "v": "0x0ff8",
  "r": "0x716f6326abab8047af4f41105064e5077ab4f8e0ebb7fe0643772cbe6e6fee76",
  "s": "0x20b1ab1beef62283c15b15421bc44403971d2a73e676d47dad9efaf1bcf0dd59"
}
```

假设这笔交易遵循 EIP-155 而非新的 EIP-2718，则：
$$
v = 35 + 2 \times \text{chainID} + \{0, 1\}
$$
代入计算可以发现，在 yParity 取 1 时，chainID 是 2026。此时消息哈希的计算方式为：
$$
\text{msgHash} = 
	\begin{cases}
		\text{keccak256(nonce, gasprice, startgas, to, value, data)} & v=27, 28 \\
		\text{keccak256(nonce, gasprice, startgas, to, value, data, chainid, 0, 0)} & v\ge 35
		
	\end{cases}
$$
用如下脚本计算（基于上一次得到的 `blocks.json`）并观察合约创建的情况（`to` 为 `0x00`）：

```python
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
    # JSON hex -> Python integers / bytes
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

```

先看地址，发现有：

- `0x4fF03888d47E042D994f6eB8559F41Fd3517aCFf`：30 笔交易（block3, 5, 12, 14, 16, ..., 30 各 1 笔；block8 18笔）
- `0xE6E0955be36Bf2e6d3FD82B34986fD764bA1d399`：4 笔交易（block8 后 4 笔）
- `0x2e2D8a38E0973Aa508Ac4F1aeE62995388c715F0`：1 笔交易（block 10）

看 block 3 和 5 的交易尾部元数据，转 UTF-8 可以看见 `solc` 和 `Letmeforgeteevth&leavenotraceofu`：

```
64 736f6c63 43 000814 0033 000000000000000000000000000000 4ff03888d47e042d994f6eb8559f41fd3517acff

64 736f6c63 43 000814 0033 4c65746d65666f726765746565767468266c656176656e6f74726163656f6675000000000000000000000000 4ff03888d47e042d994f6eb8559f41fd3517acff
```

`solc` 后的 `00814` 是字面意思，指编译器版本是 0.8.20。说明该链中的交易涉及的两个合约，都是在 0.8.20 下编译，遵循 EIP-155 签名方案的。

再来看合约的部署。发现 `0x4fF03888d47E042D994f6eB8559F41Fd3517aCFf` 分别在第 3 和 5 个块中部署了两个合约：

- `0xfd88b00a6cb1e2e34048a05f185814ba0bc14213`：`state.json` 的第一个地址
- `0xf7cb3717faad1c9b7e9fcb7c0aac7a31cb0bd912`：第二个地址，其存储根为 0，再结合 EVM 版本，不难推断出此时 `selfdestruct` 还未被废弃，应该是在后面的某次交易中被销毁了。

从 block 12 开始的所有交易，data 都是 0，纯转账，没有额外信息，直接忽略。一笔笔来看剩下的 calldata：

1. `block=3 nonce=0x0 from=0x4fF03888d47E042D994f6eB8559F41Fd3517aCFf to=0x` 是 init code，不反编译的话暂时不管

2. `block=5 nonce=0x1 from=0x4fF03888d47E042D994f6eB8559F41Fd3517aCFf to=0x` 同上

3. `block=8 nonce=0x2 from=0x4fF03888d47E042D994f6eB8559F41Fd3517aCFf to=0xf7cb3717faad1c9b7e9fcb7c0aac7a31cb0bd912`

   ```        
   b5c645bd
   353e7edb5e0b599ad38eb4bedfa987808b67cac2342ed9c76158b55d00c72039 -> 一个 bytes32 / uint256 的参数
   ```

   把函数选择器拿到 [sourcify.eth](https://4byte.sourcify.dev/) 里查，可以发现是 `record(bytes32)`。往后一直到 `nonce=0x12` 都是这个格式。

4. `block=8 nonce=0x13 from=0x4fF03888d47E042D994f6eB8559F41Fd3517aCFf to=0xf7cb3717faad1c9b7e9fcb7c0aac7a31cb0bd912`

   ```
   f435e55e
   0000000000000000000000000000000000000000000000000000000000000020 -> offset
   0000000000000000000000000000000000000000000000000000000000000003 -> length=3
   51ada74d792a79626da056d1934594cb97acf7d87a27ef35aac9f40d8bc50c8f -> param[0]
   05cb6bdd9375ff22cb334c10ad28706d6505b3d629207fff8c1972582633c4ef -> param[1]
   dc891bdffd9d90de8f87ccd487a6bd8a9bdc7dcb59cc988adc8166bad588dc85 -> param[2]
   ```

   可以查到是 `recordMany(bytes32[])`。经典的可变长数组参数的编码方式，没什么特别的

5. `block=8 nonce=0x0 from=0xE6E0955be36Bf2e6d3FD82B34986fD764bA1d399 to=0xfd88b00a6cb1e2e34048a05f185814ba0bc14213`

   ```
   15243c56
   446f726d616e74204563686f6573000000000000000000000000000000000000
   000000000000000000000000f7cb3717faad1c9b7e9fcb7c0aac7a31cb0bd912
   5734f6f8420775e98eeeb932f30009f9c1ea7a062a7ab22f88db1f1deb46eba9
   000000000000000000000000000000000000000000000000000000000000001c
   fd9094a4e73e5ee684280828eb09fa985d6299c8c02eb9d3d11adc1159e6eab5
   47947c9508fdd7cf8c24afe2c824ad2cadbdaf680252c93a9daae774021b4101
   ```

   可以查到是 `register(bytes32,address,bytes32,uint8,bytes32,bytes32)`。最后的 4 笔交易都是一个格式，其中第一笔交易第一个参数转 ASCII 可以发现是 `Dormant Echoes`，其余都是无意义的 32 bytes。第二个参数都是右对齐的 20 bytes，是已经被销毁合约的地址。重点是最后三个参数，都是 `0x1c`（28） 与两个大数字。这是很明显的 ECDSA 签名需要的 `v,r,s`。

6. `block=10 nonce=0x from=0x2e2D8a38E0973Aa508Ac4F1aeE62995388c715F0 to=0xf7cb3717faad1c9b7e9fcb7c0aac7a31cb0bd912`

   ```
   094df146
   446f726d616e74204563686f6573000000000000000000000000000000000000
   000000000000000000000000f7cb3717faad1c9b7e9fcb7c0aac7a31cb0bd912
   000000000000000000000000000000000000000000000000000000000000001c
   fd9094a4e73e5ee684280828eb09fa985d6299c8c02eb9d3d11adc1159e6eab5
   47947c9508fdd7cf8c24afe2c824ad2cadbdaf680252c93a9daae774021b4101
   ```

   可以查到是 `erase(bytes32,address,uint8,bytes32,bytes32)`。这是最后一个有意义的交易。可以发现，除了少了一个 32 bytes 的无意义数据，它和上面的交易参数完全一样，但却是由另一个地址调用了另一个函数。很显然，合约明显没有遵守 EIP-712 在签名中加入合约地址、函数名、链 ID 等信息，从而导致签名被跨操作复用，使得第二个合约被销毁。

#### 3. 重放交易

现在我们已经完全清楚链上发生了什么：两个合约被创建，其中一个被利用签名重放销毁。根据题目，我们应该要在销毁的合约中寻找一个 `seal()` 函数，从而获得密钥。接下来就有两条路：

-  反汇编。从 init code 里剥出 runtime（`CODECOPY` 之后的那个 blob），用 `evm disasm` 或 `pyevmasm` 看。要找到三样东西：

  - `record(bytes32)` 的状态转移：`state = keccak256(abi.encodePacked(state, value, block.number))`，并且维护一个 `seen` 映射；
  - `recordMany(bytes32[])`：循环调用同一段逻辑，任一重复会导致整个交易回滚；
  - `seal()`：`keccak256(abi.encodePacked(state, records, address(this)))`。
- 本地重放。直接用 EVM 回放 block 5 的 CREATE 和 block 8 的调用，然后读 storage。（`seal()` 的返回值事实上会随 `record` 变化，因此必须重放到销毁前）这也是合法解，而且更省事。

使用重放。A 在 block 8 后的 `storageRoot` 为 `0x2ac212d652a7532b04ed977a02a3cee6f07bf4c98c4dd26e4c3469c063e255c3`，它可以用来校验重放是否成功。16 个字段的区块头对应 London/Paris，因此本地节点直接按 London 运行。

先启动节点。不要默认用最新 hardfork 验证最后的 `selfdestruct`，因为 Cancun/EIP-6780 改过它的删除语义。

```bash
anvil --chain-id 2026 --hardfork london --port 8547
```

另开一个终端，用脚本按先前分析的链上发生的交易，在 block 3 创建 `archive` 合约，block 5 创建 `vault` 合约，block 8 发 22 笔交易，block 10 erase。逐个打包发送或直接 mine（注意每次重跑下面的代码都需要关掉原来的 anvil 新开一个来刷新链的状态）。

```python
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

```

输出：

```text
archive.storageRoot = 0x2ac212d652a7532b04ed977a02a3cee6f07bf4c98c4dd26e4c3469c063e255c3
vault.code = 0x
seal() at block  5 = 0xb68a392eb128f9e7e8d8c3f49b7c6024060281f31258ae2e014f83c303a05411
seal() at block  6 = 0xb68a392eb128f9e7e8d8c3f49b7c6024060281f31258ae2e014f83c303a05411
seal() at block  7 = 0xb68a392eb128f9e7e8d8c3f49b7c6024060281f31258ae2e014f83c303a05411
seal() at block  8 = 0xb19ccc045f7ef31a417bf3c15489a2ab48f9cc956b258ac9ce03418cac5e47f2
seal() at block  9 = 0xb19ccc045f7ef31a417bf3c15489a2ab48f9cc956b258ac9ce03418cac5e47f2
seal() at block 10 = 0x
```

`archive.storage` 与 `state.json` 中第一个地址的 `storageRoot` 完全一致，erase 后的 code 也确实是 `0x`，说明重放正确。`seal` 函数在不同 block 的返回值不同也应证了 `seal()` 的返回值确实会变化。

另外，观察 anvil 的输出可以注意到，在 block 8 的交易中有两次是 `Error: reverted with: custom error 0x103b4afe`，说明交易被合约代码 revert 了。由于我们是直接用 EVM 进行重放的，因此不重要。 

#### 4. 用 `seal()` 返回值解密

直接用 `seal()` 的两个返回值去 decrpt，虽然没说 nonce 的长度，但可以直接爆破尝试一下：

```python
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
```

输出：
```
key  = 0xb19ccc045f7ef31a417bf3c15489a2ab48f9cc956b258ac9ce03418cac5e47f2
flag = SYC{mem0ries_0f_me10dy_in_a_5hatterecl_5ekai}
```

说明确实是用的最后的 `seal()` 返回值。得到 flag：`SYC{mem0ries_0f_me10dy_in_a_5hatterecl_5ekai}`

#### 合约

1. `MemoryArchive.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract MemoryArchive {
    address public immutable keeper;
    mapping(bytes32 => address) public holders;
    mapping(bytes32 => bytes32) public digests;
    mapping(bytes32 => uint256) public registeredAt;

    event Registered(bytes32 indexed chapter, address holder, bytes32 digest);
    event Revoked(bytes32 indexed chapter);

    error BadSignature();
    error NotKeeper();

    constructor(address keeper_) {
        keeper = keeper_;
    }

    // Meta-transaction: anyone may relay, as long as the keeper signed it.
    function register(bytes32 chapter, address holder, bytes32 digest, uint8 v, bytes32 r, bytes32 s) external {
        if (ecrecover(keccak256(abi.encode(chapter, holder)), v, r, s) != keeper) revert BadSignature();
        holders[chapter] = holder;
        digests[chapter] = digest;
        registeredAt[chapter] = block.number;
        emit Registered(chapter, holder, digest);
    }

    function revoke(bytes32 chapter) external {
        if (msg.sender != keeper) revert NotKeeper();
        delete holders[chapter];
        emit Revoked(chapter);
    }
}

```

2. `MemoryVault.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract MemoryVault {
    address public immutable keeper;
    bytes32 public immutable origin;
    bytes32 public state;
    uint256 public records;
    uint256 public erasedAt;
    mapping(bytes32 => bool) public seen;
    mapping(bytes32 => uint256) public stamps;

    event Recorded(bytes32 indexed value, bytes32 next, uint256 at);
    event Sealed(bytes32 sealValue);

    error NotKeeper();
    error AlreadyRecorded();
    error EmptyBatch();
    error NotSealed();
    error BadSignature();

    modifier onlyKeeper() {
        if (msg.sender != keeper) revert NotKeeper();
        _;
    }

    constructor(bytes32 genesis_, address keeper_) {
        keeper = keeper_;
        origin = genesis_;
        state = genesis_;
    }

    function record(bytes32 value) external onlyKeeper {
        _record(value);
    }

    function recordMany(bytes32[] calldata values) external onlyKeeper {
        if (values.length == 0) revert EmptyBatch();
        for (uint256 i = 0; i < values.length; i++) {
            _record(values[i]);
        }
    }

    function _record(bytes32 value) internal {
        if (seen[value]) revert AlreadyRecorded();
        seen[value] = true;
        stamps[value] = records;
        state = keccak256(abi.encodePacked(state, value, block.number));
        records += 1;
        emit Recorded(value, state, block.number);
    }

    function peek(bytes32 value) external view returns (bytes32) {
        return keccak256(abi.encodePacked(state, value));
    }

    function legacySeal() external view returns (bytes32) {
        return keccak256(abi.encodePacked(state, records));
    }

    function seal() external view returns (bytes32) {
        return keccak256(abi.encodePacked(state, records, address(this)));
    }

    // Same digest as MemoryArchive.register, but bound to neither address(this),
    // a function selector, nor a chain id: a registration signature is also an
    // erase signature.
    function erase(bytes32 chapter, address holder, uint8 v, bytes32 r, bytes32 s) external {
        if (ecrecover(keccak256(abi.encode(chapter, holder)), v, r, s) != keeper) revert BadSignature();
        selfdestruct(payable(msg.sender));
    }
}
```

