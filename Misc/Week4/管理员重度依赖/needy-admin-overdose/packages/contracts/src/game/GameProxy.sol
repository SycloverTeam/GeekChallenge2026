// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

/// 最小 EIP-1967 代理：实现地址在固定槽，只有代理自身可以升级。
contract GameProxy {
    bytes32 internal constant IMPLEMENTATION_SLOT =
        0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc;

    event Upgraded(address indexed implementation);

    constructor(address implementation_, bytes memory initData) {
        _setImplementation(implementation_);
        (bool ok, bytes memory ret) = implementation_.delegatecall(initData);
        if (!ok) {
            assembly {
                revert(add(ret, 32), mload(ret))
            }
        }
    }

    function implementation() external view returns (address impl) {
        assembly {
            impl := sload(IMPLEMENTATION_SLOT)
        }
    }

    /// 只允许代理自身（即实现合约在 delegatecall 上下文里）调用。
    function upgradeTo(address next) external {
        require(msg.sender == address(this), "only self");
        _setImplementation(next);
        emit Upgraded(next);
    }

    function _setImplementation(address next) internal {
        require(next.code.length > 0, "no code");
        assembly {
            sstore(IMPLEMENTATION_SLOT, next)
        }
    }

    fallback() external payable {
        _delegate();
    }

    receive() external payable {
        _delegate();
    }

    function _delegate() internal {
        assembly {
            let impl := sload(IMPLEMENTATION_SLOT)
            calldatacopy(0, 0, calldatasize())
            let result := delegatecall(gas(), impl, 0, calldatasize(), 0, 0)
            returndatacopy(0, 0, returndatasize())
            switch result
            case 0 {
                revert(0, returndatasize())
            }
            default {
                return(0, returndatasize())
            }
        }
    }
}
