// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

interface IVerifier {
    function verifyProof(
        uint256[2] calldata _pA,
        uint256[2][2] calldata _pB,
        uint256[2] calldata _pC,
        uint256[6] calldata _pubSignals
    ) external view returns (bool);
}

interface IERC721Receiver {
    function onERC721Received(address, address, uint256, bytes calldata) external returns (bytes4);
}

/// 生产收据：只验证 ZK 生产证明 + 基础要求表。
///
/// Merkle 许可、payload 布局、角色来源与铸币回调都已移除；
/// 赛季制的奖励、交易与升级在 `SeasonProxy` 一侧。
contract ProductionReceipt {
    uint256 public constant SIGNAL_COUNT = 4;

    IVerifier public immutable verifier;
    address public immutable endmin;
    uint32[] public requirementProduct; // 仅元数据：第 i 路信号对应哪个产物
    uint32[] public requiredRate;
    bool[] public hasRequirement;
    mapping(uint64 => bool) public approved;

    event Approved(uint64 indexed playerId);
    event RequirementsUpdated(uint256 count);

    error NotEndmin();
    error BadLength();

    // ---------- 收据：真 ERC-721，每个玩家只保留最新一张 ----------
    string public name = "Geek2026 Production Receipt";
    string public symbol = "GRCPT";
    uint256 public nextTokenId = 1;
    mapping(uint256 => address) internal _owners;
    mapping(address => uint256) public balanceOf;
    mapping(uint256 => address) public getApproved;
    mapping(address => mapping(address => bool)) public isApprovedForAll;
    mapping(uint256 => uint64) public receiptPlayer;
    mapping(uint256 => bool) public receiptApproved;
    mapping(uint64 => uint256) public latestToken;

    event Transfer(address indexed from, address indexed to, uint256 indexed tokenId);
    event Approval(address indexed owner, address indexed approved, uint256 indexed tokenId);
    event ApprovalForAll(address indexed owner, address indexed operator, bool approved);
    event ReceiptMinted(uint64 indexed playerId, uint256 indexed tokenId);

    constructor(address verifier_) {
        verifier = IVerifier(verifier_);
        endmin = msg.sender;
    }

    function setRequirements(
        uint32[] calldata products,
        uint32[] calldata rates,
        bool[] calldata required
    ) external {
        if (msg.sender != endmin) revert NotEndmin();
        if (products.length != SIGNAL_COUNT || rates.length != SIGNAL_COUNT || required.length != SIGNAL_COUNT) {
            revert BadLength();
        }
        requirementProduct = products;
        requiredRate = rates;
        hasRequirement = required;
        emit RequirementsUpdated(required.length);
    }

    function submit(
        uint256[2] calldata a,
        uint256[2][2] calldata b,
        uint256[2] calldata c,
        uint256[6] calldata signals,
        uint64 playerId
    ) external returns (bool) {
        require(playerId != 0, "zero player");
        require(requiredRate.length == SIGNAL_COUNT, "requirements unset");
        require(verifier.verifyProof(a, b, c, signals), "zk failed");

        bool ok = true;
        for (uint256 i = 0; i < SIGNAL_COUNT; i++) {
            if (hasRequirement[i] && uint32(signals[i]) != requiredRate[i]) ok = false;
        }

        _issueReceipt(playerId, ok);
        if (ok) emit Approved(playerId);
        return ok;
    }

    /// 每次受理都换一张收据：旧的作废、新的记录这次是否达标。
    function _issueReceipt(uint64 pid, bool ok) internal {
        uint256 old = latestToken[pid];
        if (old != 0) {
            address holder = _owners[old];
            delete _owners[old];
            delete getApproved[old];
            balanceOf[holder] -= 1;
            emit Transfer(holder, address(0), old);
        }
        uint256 tokenId = nextTokenId++;
        latestToken[pid] = tokenId;
        approved[pid] = ok;
        _mint(msg.sender, tokenId);
        receiptPlayer[tokenId] = pid;
        receiptApproved[tokenId] = ok;
        emit ReceiptMinted(pid, tokenId);
    }

    function _mint(address to, uint256 tokenId) internal {
        require(to != address(0), "mint to zero");
        require(_owners[tokenId] == address(0), "exists");
        _owners[tokenId] = to;
        balanceOf[to] += 1;
        emit Transfer(address(0), to, tokenId);
    }

    function ownerOf(uint256 tokenId) public view returns (address) {
        address holder = _owners[tokenId];
        require(holder != address(0), "nonexistent");
        return holder;
    }

    function transferFrom(address from, address to, uint256 tokenId) public {
        require(ownerOf(tokenId) == from, "wrong from");
        require(
            msg.sender == from || msg.sender == getApproved[tokenId] || isApprovedForAll[from][msg.sender],
            "not approved"
        );
        require(to != address(0), "transfer to zero");
        delete getApproved[tokenId];
        _owners[tokenId] = to;
        balanceOf[from] -= 1;
        balanceOf[to] += 1;
        emit Transfer(from, to, tokenId);
    }

    function safeTransferFrom(address from, address to, uint256 tokenId) external {
        safeTransferFrom(from, to, tokenId, "");
    }

    function safeTransferFrom(address from, address to, uint256 tokenId, bytes memory data) public {
        transferFrom(from, to, tokenId);
        _checkOnERC721Received(from, to, tokenId, data);
    }

    function approve(address to, uint256 tokenId) external {
        address holder = ownerOf(tokenId);
        require(msg.sender == holder || isApprovedForAll[holder][msg.sender], "not approved");
        getApproved[tokenId] = to;
        emit Approval(holder, to, tokenId);
    }

    function setApprovalForAll(address operator, bool ok) external {
        isApprovedForAll[msg.sender][operator] = ok;
        emit ApprovalForAll(msg.sender, operator, ok);
    }

    /// ERC-165：支持 ERC165 / ERC721 / ERC721Metadata 接口。
    function supportsInterface(bytes4 interfaceId) external pure returns (bool) {
        return interfaceId == 0x01ffc9a7 || interfaceId == 0x80ac58cd || interfaceId == 0x5b5e139f;
    }

    /// 本收据不提供链上元数据。
    function tokenURI(uint256) external pure returns (string memory) {
        return "";
    }

    function _checkOnERC721Received(address from, address to, uint256 tokenId, bytes memory data) internal {
        if (to.code.length > 0) {
            require(
                IERC721Receiver(to).onERC721Received(msg.sender, from, tokenId, data)
                    == IERC721Receiver.onERC721Received.selector,
                "unsafe recipient"
            );
        }
    }
}
