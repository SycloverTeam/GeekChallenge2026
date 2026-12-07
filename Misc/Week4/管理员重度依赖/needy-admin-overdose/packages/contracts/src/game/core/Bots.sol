// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {IPoolManager} from "v4-official/interfaces/IPoolManager.sol";
import {IUnlockCallback} from "v4-official/interfaces/callback/IUnlockCallback.sol";
import {PoolKey} from "v4-official/types/PoolKey.sol";
import {PoolIdLibrary} from "v4-official/types/PoolId.sol";
import {Currency} from "v4-official/types/Currency.sol";
import {BalanceDelta} from "v4-official/types/BalanceDelta.sol";
import {ModifyLiquidityParams, SwapParams} from "v4-official/types/PoolOperation.sol";
import {TickMath} from "v4-official/libraries/TickMath.sol";
import {StateLibrary} from "v4-official/libraries/StateLibrary.sol";
import {FullMath} from "v4-official/libraries/FullMath.sol";
import {IERC20Minimal} from "v4-official/interfaces/external/IERC20Minimal.sol";
import {IHooks} from "v4-official/interfaces/IHooks.sol";

/// 官方 v4 池上的确定性 house bot 基类；driver = 部署它的 BotDriver。
abstract contract BotBase is IUnlockCallback {
    IPoolManager public immutable manager;
    address public immutable weth;
    address public immutable token;
    address public immutable driver;
    PoolKey internal key;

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
        driver = msg.sender;
        key = PoolKey({
            currency0: Currency.wrap(c0),
            currency1: Currency.wrap(c1),
            fee: fee_,
            tickSpacing: tickSpacing_,
            hooks: IHooks(hooks_)
        });
    }

    modifier onlyDriver() {
        require(msg.sender == driver, "not driver");
        _;
    }

    function poolPrice() public view returns (uint256) {
        (uint160 sqrtP,,,) = StateLibrary.getSlot0(manager, PoolIdLibrary.toId(key));
        return FullMath.mulDiv(sqrtP, uint256(sqrtP) * 1e18, 1 << 192);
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

    function _swap(uint256 amountIn, bool zeroForOne, uint256 minOut) internal returns (uint256) {
        return abi.decode(manager.unlock(abi.encode(amountIn, zeroForOne, minOut)), (uint256));
    }

    function unlockCallback(bytes calldata data) external virtual returns (bytes memory) {
        require(msg.sender == address(manager), "not manager");
        (uint256 amountIn, bool zeroForOne, uint256 minOut) = abi.decode(data, (uint256, bool, uint256));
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
}

contract ArbBot is BotBase {
    uint256 public immutable referencePrice;
    uint256 public constant SIZE = 1e18;

    constructor(
        IPoolManager manager_,
        address c0,
        address c1,
        uint24 fee_,
        int24 tickSpacing_,
        address hooks_,
        address weth_,
        address token_,
        uint256 reference_
    ) BotBase(manager_, c0, c1, fee_, tickSpacing_, hooks_, weth_, token_) {
        referencePrice = reference_;
    }

    function step() external onlyDriver {
        uint256 price = poolPrice();
        if (price < referencePrice) {
            if (IERC20Minimal(Currency.unwrap(key.currency0)).balanceOf(address(this)) < SIZE) return;
            _swap(SIZE, true, 0);
        } else if (price > referencePrice) {
            if (IERC20Minimal(Currency.unwrap(key.currency1)).balanceOf(address(this)) < SIZE) return;
            _swap(SIZE, false, 0);
        }
    }
}

contract SandwichBot is BotBase {
    uint256 public constant SIZE = 1e18;

    constructor(
        IPoolManager manager_,
        address c0,
        address c1,
        uint24 fee_,
        int24 tickSpacing_,
        address hooks_,
        address weth_,
        address token_
    ) BotBase(manager_, c0, c1, fee_, tickSpacing_, hooks_, weth_, token_) {}

    function step() external onlyDriver {
        if (IERC20Minimal(Currency.unwrap(key.currency0)).balanceOf(address(this)) < SIZE) return;
        uint256 bought = _swap(SIZE, true, 0);
        if (bought > 0) _swap(bought, false, 0);
    }
}

contract LpBot is BotBase {
    uint256 public constant LIQUIDITY = 1e18;
    bool public lpAdded;

    constructor(
        IPoolManager manager_,
        address c0,
        address c1,
        uint24 fee_,
        int24 tickSpacing_,
        address hooks_,
        address weth_,
        address token_
    ) BotBase(manager_, c0, c1, fee_, tickSpacing_, hooks_, weth_, token_) {}

    function step() external onlyDriver {
        if (lpAdded) return;
        lpAdded = true;
        manager.unlock("");
    }

    function unlockCallback(bytes calldata) external override returns (bytes memory) {
        require(msg.sender == address(manager), "not manager");
        (BalanceDelta d,) = manager.modifyLiquidity(
            key, ModifyLiquidityParams(-887220, 887220, int128(uint128(LIQUIDITY)), bytes32(0)), ""
        );
        _settle(key.currency0, _negative(d.amount0()));
        _settle(key.currency1, _negative(d.amount1()));
        return "";
    }
}

contract BotDriver {
    ArbBot public immutable arb;
    SandwichBot public immutable sandwich;
    LpBot public immutable lp;
    uint256 public constant MAX_STEPS = 2;
    uint256 public steps;

    constructor(
        IPoolManager manager_,
        address c0,
        address c1,
        uint24 fee_,
        int24 tickSpacing_,
        address hooks_,
        address weth_,
        address token_,
        uint256 reference_
    ) {
        arb = new ArbBot(manager_, c0, c1, fee_, tickSpacing_, hooks_, weth_, token_, reference_);
        sandwich = new SandwichBot(manager_, c0, c1, fee_, tickSpacing_, hooks_, weth_, token_);
        lp = new LpBot(manager_, c0, c1, fee_, tickSpacing_, hooks_, weth_, token_);
    }

    modifier withStep() {
        require(steps < MAX_STEPS, "step cap");
        steps += 1;
        _;
    }

    function step() external withStep {
        arb.step();
        sandwich.step();
        lp.step();
    }

    function stepArb() external withStep { arb.step(); }
    function stepSandwich() external withStep { sandwich.step(); }
    function stepLp() external withStep { lp.step(); }
}
