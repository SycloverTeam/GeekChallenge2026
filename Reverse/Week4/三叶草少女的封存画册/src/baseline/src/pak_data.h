#pragma once

#include <cstddef>
#include <cstdint>

// Generated from assets/flag.png by scripts/generate_asset.py and
// scripts/generate_pak.py.  The plaintext image is never shipped in the
// player executable.
extern const std::uint8_t kPakCiphertext[];
extern const std::size_t kPakCiphertextSize;
extern const std::uint8_t kExpectedSha1[20];
