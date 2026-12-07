// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

/// 最小 ERC721：FlagVault 铸出，玩家可持有/转卖。
contract FlagNFT {
    string public constant name = "Geek2026 Clearance";
    string public constant symbol = "GCLR";
    address public minter;
    uint256 public nextTokenId = 1;

    mapping(uint256 => address) internal _owners;
    mapping(address => uint256) public balanceOf;

    event Transfer(address indexed from, address indexed to, uint256 indexed tokenId);

    constructor() {
        minter = msg.sender;
    }

    function setMinter(address next) external {
        require(msg.sender == minter, "not minter");
        minter = next;
    }

    function mint(address to, uint256 tokenId) external {
        require(msg.sender == minter, "not minter");
        require(to != address(0), "mint to zero");
        require(_owners[tokenId] == address(0), "exists");
        _owners[tokenId] = to;
        balanceOf[to] += 1;
        emit Transfer(address(0), to, tokenId);
    }

    function ownerOf(uint256 tokenId) public view returns (address) {
        address owner = _owners[tokenId];
        require(owner != address(0), "nonexistent");
        return owner;
    }

    function transferFrom(address from, address to, uint256 tokenId) external {
        require(ownerOf(tokenId) == from, "wrong from");
        require(msg.sender == from, "not owner");
        require(to != address(0), "transfer to zero");
        _owners[tokenId] = to;
        balanceOf[from] -= 1;
        balanceOf[to] += 1;
        emit Transfer(from, to, tokenId);
    }

    function supportsInterface(bytes4 interfaceId) external pure returns (bool) {
        return interfaceId == 0x01ffc9a7 || interfaceId == 0x80ac58cd;
    }
}
