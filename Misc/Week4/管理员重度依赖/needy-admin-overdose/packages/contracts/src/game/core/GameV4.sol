// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {NxData, NxPayload} from "contracts/game/NxPayload.sol";

interface IWETHV4O {
    function balanceOf(address who) external view returns (uint256);
}

interface IProductTokenV4O {
    function mint(address to, uint256 amount) external;
    function balanceOf(address who) external view returns (uint256);
}

interface IHouseGateV4O {
    function setTrading(bool open) external;
}

interface IRewardVerifierV4O {
    function verifyProof(
        uint256[2] calldata,
        uint256[2][2] calldata,
        uint256[2] calldata,
        uint256[8] calldata
    ) external view returns (bool);
}

/// 官方 v4 core 版的 V4 合约：四个 Phase、词条产量、按固定参考价估值；交易闸门交给 house hook。
contract GameV4 {
    enum Phase {
        Setup,
        Production,
        Trading,
        Settlement
    }

    uint64 public playerId;
    address public player;
    uint8 public phase;
    uint64 public cycleId;
    uint64 public phaseStart;
    uint8 public selectedMods;
    bool public modsLocked;
    uint64 public phaseDuration;
    uint256 public productionSnapshot;
    uint256 public tradeSnapshot;
    uint256 public entryValue;
    uint256 public finalValue;
    uint256 public profitWeth;
    uint256 public settlementNonce;
    mapping(uint64 => bool) public cycleSettled;
    /// 已领取的词条 bps + 1；0 表示从未领取。跨周期保留，防止回到 Setup 反复铸币。
    mapping(address => uint16) public claimedBps;

    address public driver;
    IWETHV4O public immutable weth;
    IProductTokenV4O public immutable productToken;
    IHouseGateV4O public immutable gate;
    uint256 public immutable referencePrice; // WETH per token, 1e18 定点
    IRewardVerifierV4O public immutable verifier;
    uint256 public immutable productionBase;

    event PhaseAdvanced(uint64 indexed cycleId, uint8 phase);
    event ProductionRecorded(uint64 indexed cycleId, uint256 amount);
    event ModsSelected(uint64 indexed cycleId, uint8 mods);
    event Settled(uint64 indexed cycleId, uint256 entryValue, uint256 finalValue, uint256 profit);

    constructor(
        address weth_,
        address productToken_,
        address gate_,
        uint256 reference_,
        address verifier_,
        uint256 productionBase_
    ) {
        weth = IWETHV4O(weth_);
        productToken = IProductTokenV4O(productToken_);
        gate = IHouseGateV4O(gate_);
        referencePrice = reference_;
        verifier = IRewardVerifierV4O(verifier_);
        productionBase = productionBase_;
    }

    function initialize(uint64 playerId_, address player_, uint64 phaseDuration_, address driver_) external {
        require(playerId == 0, "initialized");
        require(playerId_ != 0 && player_ != address(0) && phaseDuration_ != 0, "bad init");
        require(driver_ != address(0), "zero driver");
        playerId = playerId_;
        player = player_;
        phaseDuration = phaseDuration_;
        driver = driver_;
        phaseStart = uint64(block.timestamp);
        phase = uint8(Phase.Setup);
    }

    function setDriver(address next) external {
        require(msg.sender == driver, "not driver");
        require(next != address(0), "zero driver");
        driver = next;
    }

    /// 阶段可任意跳转（0..3）；回到 Setup 会开启新 cycle。
    function setPhase(uint8 next) external {
        require(msg.sender == player || msg.sender == driver, "not player/driver");
        require(next <= uint8(Phase.Settlement), "bad phase");
        if (phase != uint8(Phase.Setup) && next == uint8(Phase.Setup)) {
            cycleId += 1;
            productionSnapshot = 0;
            tradeSnapshot = 0;
            entryValue = 0;
            finalValue = 0;
            profitWeth = 0;
            settlementNonce = 0;
            selectedMods = 0;
            modsLocked = false;
            cycleSettled[cycleId] = false;
        } else if (next != uint8(Phase.Setup)) {
            modsLocked = true;
        }
        phase = next;
        phaseStart = uint64(block.timestamp);
        if (next == uint8(Phase.Trading)) {
            entryValue = _value();
            gate.setTrading(true);
        } else {
            gate.setTrading(false);
        }
        emit PhaseAdvanced(cycleId, phase);
    }

    function setMods(uint8 mods) external {
        require(msg.sender == player, "not player");
        require(phase == uint8(Phase.Setup), "not setup");
        require(!modsLocked, "mods locked");
        require(mods < 128, "mods range");
        selectedMods = mods;
        emit ModsSelected(cycleId, mods);
    }

    /// 生产领取：reward zk 证明可行计划，按所选词条放大固定产量。
    /// 用 claimedBps 记录已领取的 bps 档位，只补差额；跳回 Setup/Production 也不会重复铸币。
    function produce(
        bytes calldata payload,
        uint256[2] calldata a,
        uint256[2][2] calldata b,
        uint256[2] calldata c,
        uint256[8] calldata signals
    ) external {
        require(msg.sender == player, "not player");
        require(phase == uint8(Phase.Production), "not production");

        NxData memory d = NxPayload.parse(payload);
        require(d.playerId == playerId, "wrong player");
        require(d.cycleId == cycleId, "wrong cycle");
        // 不给“首条/末条 MODS 不同”留任何缝隙。
        require(d.firstMods == selectedMods && d.lastMods == selectedMods, "mods mismatch");
        require(signals[4] != 0, "empty plan");
        require(signals[6] == selectedMods, "proof mods");
        require(signals[7] == playerId, "proof player");
        require(verifier.verifyProof(a, b, c, signals), "bad proof");

        uint256 full = (productionBase * (10_000 + rewardBps(selectedMods))) / 10_000;
        uint16 previousStored = claimedBps[player];
        uint256 already = previousStored == 0
            ? 0
            : (productionBase * (10_000 + uint256(previousStored - 1))) / 10_000;
        if (full > already) {
            // 存 bps+1：0 表示从未领取，避免 0 奖励与“未领取”混淆。
            claimedBps[player] = uint16(rewardBps(selectedMods) + 1);
            uint256 minted = full - already;
            productionSnapshot += minted;
            productToken.mint(player, minted);
            emit ProductionRecorded(cycleId, minted);
        }
    }

    function trade(uint256 amountIn, uint256) external returns (bool) {
        require(msg.sender == player, "not player");
        require(phase == uint8(Phase.Trading), "not trading");
        tradeSnapshot += amountIn;
        return true;
    }

    function settle() external {
        require(msg.sender == player, "not player");
        require(phase == uint8(Phase.Settlement), "not settlement");
        require(!cycleSettled[cycleId], "settled");
        finalValue = _value();
        profitWeth = finalValue > entryValue ? finalValue - entryValue : 0;
        cycleSettled[cycleId] = true;
        settlementNonce += 1;
        emit Settled(cycleId, entryValue, finalValue, profitWeth);
    }

    function rewardBps(uint8 mods) public pure returns (uint256 total) {
        uint16[7] memory xi = [uint16(5000), 8000, 3000, 3000, 6000, 3000, 8000];
        for (uint256 k = 0; k < 7; k++) {
            if (((mods >> k) & 1) == 1) total += xi[k];
        }
    }

    function valueOf(address who) external view returns (uint256) {
        return _valueOf(who);
    }

    function _value() internal view returns (uint256) {
        return _valueOf(player);
    }

    function _valueOf(address who) internal view returns (uint256) {
        return weth.balanceOf(who) + (productToken.balanceOf(who) * referencePrice) / 1e18;
    }
}
