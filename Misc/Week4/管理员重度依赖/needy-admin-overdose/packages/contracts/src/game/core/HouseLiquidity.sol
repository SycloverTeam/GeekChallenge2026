// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {IPoolManager} from "v4-official/interfaces/IPoolManager.sol";
import {IUnlockCallback} from "v4-official/interfaces/callback/IUnlockCallback.sol";
import {PoolKey} from "v4-official/types/PoolKey.sol";
import {Currency} from "v4-official/types/Currency.sol";
import {BalanceDelta} from "v4-official/types/BalanceDelta.sol";
import {ModifyLiquidityParams} from "v4-official/types/PoolOperation.sol";
import {TickMath} from "v4-official/libraries/TickMath.sol";
import {IERC20Minimal} from "v4-official/interfaces/external/IERC20Minimal.sol";
import {IHooks} from "v4-official/interfaces/IHooks.sol";

/// 部署期给 house pool 注入全范围流动性；同时提供 sqrtPrice 计算。
contract HouseLiquidity is IUnlockCallback {
    IPoolManager public immutable manager;
    address public immutable owner;
    PoolKey internal key;

    constructor(IPoolManager manager_, address c0, address c1, uint24 fee_, int24 tickSpacing_, address hooks_) {
        manager = manager_;
        owner = msg.sender;
        key = PoolKey({
            currency0: Currency.wrap(c0),
            currency1: Currency.wrap(c1),
            fee: fee_,
            tickSpacing: tickSpacing_,
            hooks: IHooks(hooks_)
        });
    }

    function sqrtAt(int24 tick) external pure returns (uint160) {
        return TickMath.getSqrtPriceAtTick(tick);
    }

    function add(int128 liquidity) external {
        require(msg.sender == owner, "not owner");
        manager.unlock(abi.encode(liquidity));
    }

    function unlockCallback(bytes calldata data) external returns (bytes memory) {
        require(msg.sender == address(manager), "not manager");
        int128 liquidity = abi.decode(data, (int128));
        (BalanceDelta d,) = manager.modifyLiquidity(
            key, ModifyLiquidityParams(-887220, 887220, liquidity, bytes32(0)), ""
        );
        _settle(key.currency0, _negative(d.amount0()));
        _settle(key.currency1, _negative(d.amount1()));
        return "";
    }

    function _negative(int128 v) internal pure returns (uint256) {
        return v < 0 ? uint256(uint128(-v)) : 0;
    }

    function _settle(Currency currency, uint256 amount) internal {
        if (amount == 0) return;
        manager.sync(currency);
        IERC20Minimal(Currency.unwrap(currency)).transfer(address(manager), amount);
        manager.settle();
    }
}
