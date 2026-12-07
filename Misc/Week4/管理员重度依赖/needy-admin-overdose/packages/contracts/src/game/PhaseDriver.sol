// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

interface IPhaseDriverTarget {
    function setPhase(uint8 next) external;
    function phase() external view returns (uint8);
}

/// 固定策略的 house 驱动：阶段只能单向推进。
/// 生产不再由 driver 发放——玩家必须提交 reward zk 证明在 Season 里领取。
contract PhaseDriver {
    IPhaseDriverTarget public immutable season;
    uint8 public constant LAST_PHASE = 3;

    constructor(address season_) {
        season = IPhaseDriverTarget(season_);
    }

    function advance() external {
        uint8 current = season.phase();
        require(current < LAST_PHASE, "done");
        season.setPhase(current + 1);
    }
}
