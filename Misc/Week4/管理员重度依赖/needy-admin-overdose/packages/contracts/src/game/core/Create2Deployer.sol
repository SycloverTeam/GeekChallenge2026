// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

/// 用于部署地址低 14 位带 hook 权限位的合约（HouseHook）。
contract Create2Deployer {
    function deploy(bytes memory code, bytes32 salt) external returns (address addr) {
        assembly ("memory-safe") {
            addr := create2(0, add(code, 0x20), mload(code), salt)
        }
        require(addr != address(0), "create2 failed");
    }
}
