// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

struct NxData {
    uint64 playerId;
    uint32 cycleId;
    uint8 firstMods;
    uint8 lastMods;
    uint256 settleSnapshot;
    bytes32 salt;
}

/// NX 载荷：header | TLV... | checksum。
///
/// 注意：checksum 只覆盖 `declaredManifestLen * 32` 字节，
/// 但 TLV 扫描一直做到 checksum 前；这是本切片有意保留的解析不一致。
library NxPayload {
    uint256 internal constant HEADER_LEN = 24;
    uint256 internal constant CHECKSUM_LEN = 4;

    function readU64(bytes memory data, uint256 start) internal pure returns (uint64 out) {
        for (uint256 i = 0; i < 8; i++) {
            out = (out << 8) | uint8(data[start + i]);
        }
    }

    function readU32BE(bytes memory data, uint256 start) internal pure returns (uint32 out) {
        for (uint256 i = 0; i < 4; i++) {
            out = (out << 8) | uint8(data[start + i]);
        }
    }

    function readU32LE(bytes memory data, uint256 start) internal pure returns (uint32 out) {
        for (uint256 i = 0; i < 4; i++) {
            out |= uint32(uint8(data[start + i])) << uint32(8 * i);
        }
    }

    function verifyChecksum(bytes memory payload, uint256 checksumEnd) internal pure {
        bytes memory head = new bytes(checksumEnd);
        for (uint256 i = 0; i < checksumEnd; i++) head[i] = payload[i];

        uint32 stored;
        for (uint256 i = 0; i < CHECKSUM_LEN; i++) {
            stored = (stored << 8) | uint8(payload[payload.length - CHECKSUM_LEN + i]);
        }
        require(bytes4(stored) == bytes4(keccak256(head)), "bad checksum");
    }

    function scan(bytes memory payload, uint256 cursor, uint256 end, NxData memory d)
        internal
        pure
        returns (bool firstSet)
    {
        bool sawSettle;
        bool sawSalt;
        while (cursor + 2 <= end) {
            uint8 tag = uint8(payload[cursor]);
            uint8 len = uint8(payload[cursor + 1]);
            if (cursor + 2 + len > end) revert("bad section");
            if (tag == 0x01) {
                require(len == 1, "bad mods len");
                uint8 level = uint8(payload[cursor + 2]);
                if (!firstSet) {
                    d.firstMods = level;
                    firstSet = true;
                }
                d.lastMods = level;
            } else if (tag == 0x02) {
                require(!sawSettle, "duplicate settle");
                require(len == 1, "bad settle len");
                sawSettle = true;
                d.settleSnapshot = uint8(payload[cursor + 2]);
            } else if (tag == 0x03) {
                require(!sawSalt, "duplicate salt");
                require(len <= 32, "bad salt len");
                sawSalt = true;
                for (uint256 i = 0; i < len; i++) {
                    d.salt = bytes32(uint256(d.salt) | (uint256(uint8(payload[cursor + 2 + i])) << (8 * i)));
                }
            } else if (tag != 0x04) {
                revert("unknown tag");
            }
            cursor += 2 + len;
        }
    }

    function parse(bytes memory payload) internal pure returns (NxData memory d) {
        require(payload.length >= HEADER_LEN + CHECKSUM_LEN, "short payload");
        require(payload[0] == 0x4e && payload[1] == 0x58, "bad magic"); // "NX"
        require(uint8(payload[2]) == 3, "bad version");

        uint256 declared = uint8(payload[3]);
        require(uint8(payload[5]) <= 32, "too many sections");

        uint256 checksumEnd = HEADER_LEN + declared * 32;
        require(payload.length >= checksumEnd + CHECKSUM_LEN, "bad declared length");
        verifyChecksum(payload, checksumEnd);

        d.playerId = readU64(payload, 8);
        d.cycleId = readU32LE(payload, 16);
        uint32 headerMods = readU32BE(payload, 20);
        require(headerMods <= 255, "bad header mods");

        bool firstSet = scan(payload, HEADER_LEN, payload.length - CHECKSUM_LEN, d);
        if (!firstSet) {
            d.firstMods = uint8(headerMods);
            d.lastMods = d.firstMods;
        }
    }
}
