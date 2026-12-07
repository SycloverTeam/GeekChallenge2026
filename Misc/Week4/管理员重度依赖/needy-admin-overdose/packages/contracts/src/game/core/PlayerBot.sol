// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {IPoolManager} from "v4-official/interfaces/IPoolManager.sol";
import {IUnlockCallback} from "v4-official/interfaces/callback/IUnlockCallback.sol";
import {PoolKey} from "v4-official/types/PoolKey.sol";
import {Currency} from "v4-official/types/Currency.sol";
import {BalanceDelta} from "v4-official/types/BalanceDelta.sol";
import {IHooks} from "v4-official/interfaces/IHooks.sol";
import {ModifyLiquidityParams, SwapParams} from "v4-official/types/PoolOperation.sol";
import {TickMath} from "v4-official/libraries/TickMath.sol";
import {IERC20Minimal} from "v4-official/interfaces/external/IERC20Minimal.sol";

/// 官方 v4 池上的玩家辅助合约：存取、买卖、LP；owner-only。
contract PlayerBot is IUnlockCallback {
    IPoolManager public immutable manager;
    PoolKey internal key;
    address public immutable weth;
    address public immutable token;
    address public immutable owner;

    constructor(
        IPoolManager manager_,
        address c0,
        address c1,
        uint24 fee_,
        int24 tickSpacing_,
        address hooks_,
        address weth_,
        address token_
    ) {
        manager = manager_;
        weth = weth_;
        token = token_;
        owner = msg.sender;
        key = PoolKey({
            currency0: Currency.wrap(c0),
            currency1: Currency.wrap(c1),
            fee: fee_,
            tickSpacing: tickSpacing_,
            hooks: IHooks(hooks_)
        });
    }

    modifier onlyOwner() {
        require(msg.sender == owner, "not owner");
        _;
    }

    function deposit(address asset, uint256 amount) external onlyOwner {
        require(IERC20Minimal(asset).transferFrom(owner, address(this), amount), "deposit");
    }

    function withdraw(address asset) external onlyOwner {
        require(IERC20Minimal(asset).transfer(owner, IERC20Minimal(asset).balanceOf(address(this))), "withdraw");
    }

    function sell(uint256 amountIn, uint256 minOut) external onlyOwner returns (uint256) {
        bool tokenIs0 = Currency.unwrap(key.currency0) == token;
        return _run(tokenIs0, amountIn, minOut); // token in -> WETH out
    }

    function buy(uint256 amountIn, uint256 minOut) external onlyOwner returns (uint256) {
        bool tokenIs0 = Currency.unwrap(key.currency0) == token;
        return _run(!tokenIs0, amountIn, minOut); // WETH in -> token out
    }

    function lp(uint256 liquidity) external onlyOwner {
        manager.unlock(abi.encode(uint8(0), liquidity));
    }

    function removeLp(uint256 liquidity) external onlyOwner {
        manager.unlock(abi.encode(uint8(1), liquidity));
    }

    function _run(bool zeroForOne, uint256 amountIn, uint256 minOut) internal returns (uint256) {
        return abi.decode(manager.unlock(abi.encode(uint8(2), amountIn, zeroForOne, minOut)), (uint256));
    }

    function unlockCallback(bytes calldata data) external returns (bytes memory) {
        require(msg.sender == address(manager), "not manager");
        uint8 kind = abi.decode(data, (uint8));
        if (kind == 2) {
            (, uint256 amountIn, bool zeroForOne, uint256 minOut) =
                abi.decode(data, (uint8, uint256, bool, uint256));
            Currency inC = zeroForOne ? key.currency0 : key.currency1;
            Currency outC = zeroForOne ? key.currency1 : key.currency0;
            uint160 limit = zeroForOne ? TickMath.MIN_SQRT_PRICE + 1 : TickMath.MAX_SQRT_PRICE - 1;
            BalanceDelta d = manager.swap(key, SwapParams(zeroForOne, -int256(amountIn), limit), "");
            uint256 actualIn = zeroForOne ? _negative(d.amount0()) : _negative(d.amount1());
            _settle(inC, actualIn);
            uint256 outAmt = zeroForOne ? _positive(d.amount1()) : _positive(d.amount0());
            require(outAmt >= minOut, "slippage");
            if (outAmt > 0) manager.take(outC, address(this), outAmt);
            return abi.encode(outAmt);
        }
        (uint8 kind2, uint256 liquidity) = abi.decode(data, (uint8, uint256));
        int128 delta = kind2 == 0 ? int128(uint128(liquidity)) : -int128(uint128(liquidity));
        (BalanceDelta dl,) = manager.modifyLiquidity(
            key, ModifyLiquidityParams(-60, 60, delta, bytes32(0)), ""
        );
        _settle(key.currency0, _negative(dl.amount0()));
        _settle(key.currency1, _negative(dl.amount1()));
        uint256 out0 = _positive(dl.amount0());
        uint256 out1 = _positive(dl.amount1());
        if (out0 > 0) manager.take(key.currency0, address(this), out0);
        if (out1 > 0) manager.take(key.currency1, address(this), out1);
        return "";
    }

    function _negative(int128 v) internal pure returns (uint256) {
        return v < 0 ? uint256(uint128(-v)) : 0;
    }

    function _positive(int128 v) internal pure returns (uint256) {
        return v > 0 ? uint256(uint128(v)) : 0;
    }

    function _settle(Currency currency, uint256 amount) internal {
        if (amount == 0) return;
        manager.sync(currency);
        IERC20Minimal(Currency.unwrap(currency)).transfer(address(manager), amount);
        manager.settle();
    }
}
