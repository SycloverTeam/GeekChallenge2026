// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {IHooks} from "v4-official/interfaces/IHooks.sol";
import {PoolKey} from "v4-official/types/PoolKey.sol";
import {Currency} from "v4-official/types/Currency.sol";
import {BalanceDelta} from "v4-official/types/BalanceDelta.sol";
import {BeforeSwapDelta, BeforeSwapDeltaLibrary} from "v4-official/types/BeforeSwapDelta.sol";
import {ModifyLiquidityParams, SwapParams} from "v4-official/types/PoolOperation.sol";

interface IHouseGate {
    function setTrading(bool open) external;
}

/// 官方 v4 house pool 的固定 hook：交易阶段闸门 + 参考价记录。
/// 地址低 14 位必须是 0xC0（BEFORE_SWAP | AFTER_SWAP）。
contract HouseHook is IHooks, IHouseGate {
    address public immutable deployer;
    address public season;
    bool public tradingOpen;
    uint256 public swaps;
    uint256 public lastAmountIn;
    uint256 public lastAmountOut;

    constructor(address deployer_) {
        deployer = deployer_;
    }

    function setSeason(address season_) external {
        require(msg.sender == deployer, "not deployer");
        require(season == address(0), "season set");
        season = season_;
    }

    function setTrading(bool open) external {
        require(msg.sender == season, "not season");
        tradingOpen = open;
    }

    function beforeSwap(address, PoolKey calldata, SwapParams calldata, bytes calldata)
        external
        view
        returns (bytes4, BeforeSwapDelta, uint24)
    {
        require(tradingOpen, "trading closed");
        return (IHooks.beforeSwap.selector, BeforeSwapDeltaLibrary.ZERO_DELTA, 0);
    }

    function afterSwap(address, PoolKey calldata, SwapParams calldata params, BalanceDelta, bytes calldata)
        external
        returns (bytes4, int128)
    {
        swaps += 1;
        lastAmountIn = uint256(params.amountSpecified < 0 ? -params.amountSpecified : params.amountSpecified);
        lastAmountOut = lastAmountIn;
        return (IHooks.afterSwap.selector, 0);
    }

    function beforeInitialize(address, PoolKey calldata, uint160) external pure returns (bytes4) {
        revert("unused");
    }
    function afterInitialize(address, PoolKey calldata, uint160, int24) external pure returns (bytes4) {
        revert("unused");
    }
    function beforeAddLiquidity(address, PoolKey calldata, ModifyLiquidityParams calldata, bytes calldata)
        external pure returns (bytes4) { revert("unused"); }
    function afterAddLiquidity(address, PoolKey calldata, ModifyLiquidityParams calldata, BalanceDelta, BalanceDelta, bytes calldata)
        external pure returns (bytes4, BalanceDelta) { revert("unused"); }
    function beforeRemoveLiquidity(address, PoolKey calldata, ModifyLiquidityParams calldata, bytes calldata)
        external pure returns (bytes4) { revert("unused"); }
    function afterRemoveLiquidity(address, PoolKey calldata, ModifyLiquidityParams calldata, BalanceDelta, BalanceDelta, bytes calldata)
        external pure returns (bytes4, BalanceDelta) { revert("unused"); }
    function beforeDonate(address, PoolKey calldata, uint256, uint256, bytes calldata)
        external pure returns (bytes4) { revert("unused"); }
    function afterDonate(address, PoolKey calldata, uint256, uint256, bytes calldata)
        external pure returns (bytes4) { revert("unused"); }
}
