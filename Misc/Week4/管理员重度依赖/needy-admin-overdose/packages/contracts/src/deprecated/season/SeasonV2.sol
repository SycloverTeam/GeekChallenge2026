// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {NxData, NxPayload} from "contracts/game/NxPayload.sol";

interface IWETHSeasonV2 {
    function transfer(address to, uint256 amount) external returns (bool);
}

interface IRewardVerifierV2 {
    function verifyProof(
        uint256[2] calldata,
        uint256[2][2] calldata,
        uint256[2] calldata,
        uint256[8] calldata
    ) external view returns (bool);
}

interface IProductTokenV2 {
    function mint(address to, uint256 amount) external;
}

/// 赛季 V2：在 claimedBps 与 cycleSettled 之间插入 seasonBonus，只让 cycleSettled 位移。
contract SeasonV2 {
    enum Phase {
        Setup,
        Production,
        Trading,
        Settlement
    }

    // V1 前缀一致；slot 0 含 selectedMods/modsLocked；slot 6 claimedBps 不变，slot 7 seasonBonus，slot 8 cycleSettled。
    uint64 public playerId;
    uint8 public phase;
    uint8 public version;
    uint64 public cycleId;
    uint64 public phaseStart;
    uint8 public selectedMods;
    bool public modsLocked;
    uint64 public phaseDuration;
    uint256 public productionSnapshot;
    uint256 public tradeSnapshot;
    uint256 public settlementNonce;
    uint256 public settlementPaid;

    mapping(uint64 => uint16) public claimedBps;

    uint16 public seasonBonus;

    mapping(uint64 => bool) public cycleSettled;

    IRewardVerifierV2 public immutable verifier;
    IProductTokenV2 public immutable productToken;
    IWETHSeasonV2 public immutable weth;

    uint256 public constant D1 = 1000e18;
    uint256 public constant S = 4 ether;
    uint256 public constant SETTLE_CAP = 8 ether;

    event PhaseAdvanced(uint64 indexed cycleId, uint8 phase);
    event ProductionRecorded(uint64 indexed cycleId, uint256 amount);
    event ModsSelected(uint64 indexed cycleId, uint8 mods);
    event Settled(uint64 indexed cycleId, uint256 amount, uint8 mods, uint256 minted);

    constructor(address, address verifier_, address productToken_, address weth_) {
        verifier = IRewardVerifierV2(verifier_);
        productToken = IProductTokenV2(productToken_);
        weth = IWETHSeasonV2(weth_);
    }

    function setPhase(uint8 next) external {
        require(next <= uint8(Phase.Settlement), "bad phase");
        if (phase != uint8(Phase.Setup) && next == uint8(Phase.Setup)) {
            cycleId += 1;
            productionSnapshot = 0;
            tradeSnapshot = 0;
            settlementNonce = 0;
            selectedMods = 0;
            modsLocked = false;
            cycleSettled[cycleId] = false;
        } else if (next != uint8(Phase.Setup)) {
            modsLocked = true;
        }
        phase = next;
        phaseStart = uint64(block.timestamp);
        emit PhaseAdvanced(cycleId, phase);
    }

    function setMods(uint8 mods) external {
        require(phase == uint8(Phase.Setup), "not setup");
        require(!modsLocked, "mods locked");
        require(mods < 128, "mods range");
        selectedMods = mods;
        emit ModsSelected(cycleId, mods);
    }

    function recordProduction(uint256 amount) external {
        require(phase == uint8(Phase.Production), "not production");
        productionSnapshot += amount;
        emit ProductionRecorded(cycleId, amount);
    }

    function trade(uint256 amountIn, uint256) external returns (bool) {
        require(phase == uint8(Phase.Trading), "not trading");
        tradeSnapshot += amountIn;
        return true;
    }

    /// 7 位词条的加成；与 data/modifiers.json 的 xi 一致。
    function rewardBps(uint8 mods) public pure returns (uint256 total) {
        uint16[7] memory xi = [
            uint16(5000),
            8000,
            3000,
            3000,
            6000,
            3000,
            8000
        ];
        for (uint256 k = 0; k < 7; k++) {
            if (((mods >> k) & 1) == 1) total += xi[k];
        }
    }

    function settle(
        bytes memory payload,
        uint256[2] calldata a,
        uint256[2][2] calldata b,
        uint256[2] calldata c,
        uint256[8] calldata signals
    ) external {
        require(phase == uint8(Phase.Settlement), "not settlement");
        require(!cycleSettled[cycleId], "settled");
        require(settlementPaid + S <= SETTLE_CAP, "settle cap");

        NxData memory d = NxPayload.parse(payload);
        require(d.playerId == playerId, "wrong player");
        require(d.cycleId == cycleId, "wrong cycle");
        require(d.firstMods == selectedMods, "mods mismatch");
        require(signals[7] == playerId, "wrong proof player");
        require(signals[6] == d.firstMods, "proof mods mismatch");
        require(signals[4] != 0, "empty plan");
        require(verifier.verifyProof(a, b, c, signals), "bad proof");

        uint8 mods = d.lastMods;
        uint16 previousStored = claimedBps[playerId];
        uint16 previousBps = previousStored == 0 ? 0 : previousStored - 1;
        uint256 full = D1 * (10000 + rewardBps(mods)) / 10000;
        uint256 already = previousStored == 0
            ? 0
            : D1 * (10000 + uint256(previousBps)) / 10000;
        uint256 minted = 0;
        if (full > already) {
            // 存 bps+1：0 表示从未领取，避免 0 奖励与“未领取”混淆。
            claimedBps[playerId] = uint16(rewardBps(mods) + 1);
            minted = full - already;
            productToken.mint(msg.sender, minted);
        }

        cycleSettled[cycleId] = true;
        settlementNonce += 1;
        settlementPaid += S;
        require(weth.transfer(msg.sender, S), "pay failed");
        emit Settled(cycleId, S, mods, minted);
    }
}
