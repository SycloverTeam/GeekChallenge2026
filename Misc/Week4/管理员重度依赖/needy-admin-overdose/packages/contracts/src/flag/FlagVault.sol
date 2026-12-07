// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

interface IWETHVault {
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

interface IFlagNFT {
    function balanceOf(address who) external view returns (uint256);
    function mint(address to, uint256 tokenId) external;
}

/// 固定价格出售 FlagNFT；每个买家只能买一张。
contract FlagVault {
    IWETHVault public immutable weth;
    IFlagNFT public immutable nft;
    uint256 public immutable price;

    constructor(address weth_, address nft_, uint256 price_) {
        weth = IWETHVault(weth_);
        nft = IFlagNFT(nft_);
        price = price_;
    }

    function buyFlag() external {
        require(nft.balanceOf(msg.sender) == 0, "already owned");
        require(weth.transferFrom(msg.sender, address(this), price), "payment failed");
        nft.mint(msg.sender, 1);
    }
}
