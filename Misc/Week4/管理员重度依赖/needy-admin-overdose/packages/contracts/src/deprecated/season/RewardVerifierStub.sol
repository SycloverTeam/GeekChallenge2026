// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

/// 本切片用的占位验证器；Phase 2 替换为真实 RewardVerifier。
contract RewardVerifierStub {
    bool public result;

    constructor(bool result_) {
        result = result_;
    }

    function setResult(bool next) external {
        result = next;
    }

    function verifyProof(
        uint256[2] calldata,
        uint256[2][2] calldata,
        uint256[2] calldata,
        uint256[8] calldata
    ) external view returns (bool) {
        return result;
    }
}
