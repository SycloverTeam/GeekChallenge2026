// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

interface IERC20Market {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function balanceOf(address who) external view returns (uint256);
}

/// 最小恒定乘积池：只支持产物 → WETH。
contract Market {
    IERC20Market public immutable token;
    IERC20Market public immutable weth;

    uint256 public reserveToken;
    uint256 public reserveWeth;

    event Swap(address indexed trader, uint256 amountIn, uint256 amountOut);

    constructor(address token_, address weth_) {
        token = IERC20Market(token_);
        weth = IERC20Market(weth_);
    }

    /// 部署后把池内余额登记为初始储备。
    function sync() external {
        reserveToken = token.balanceOf(address(this));
        reserveWeth = weth.balanceOf(address(this));
    }

    function swap(uint256 amountIn, uint256 minOut) external returns (uint256 amountOut) {
        require(amountIn > 0, "zero input");
        require(reserveToken > 0 && reserveWeth > 0, "empty pool");
        require(token.transferFrom(msg.sender, address(this), amountIn), "transfer in");

        uint256 amountInWithFee = amountIn * 997;
        amountOut = (reserveWeth * amountInWithFee) / (reserveToken * 1000 + amountInWithFee);
        require(amountOut > 0 && amountOut >= minOut, "slippage");
        require(amountOut < reserveWeth, "not enough liquidity");

        reserveToken += amountIn;
        reserveWeth -= amountOut;
        require(weth.transfer(msg.sender, amountOut), "transfer out");
        emit Swap(msg.sender, amountIn, amountOut);
    }
}
