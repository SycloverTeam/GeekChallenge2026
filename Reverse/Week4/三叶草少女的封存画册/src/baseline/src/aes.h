#pragma once

#include <cstddef>
#include <cstdint>

// AES-256-ECB with PKCS#7 padding. The challenge uses a fixed non-standard
// profile in clean execution; debugger probes switch the two internal tweaks.
bool aes256_ecb_encrypt_pkcs7(
    const std::uint8_t* plaintext,
    std::size_t plaintext_length,
    const std::uint8_t key[32],
    std::uint8_t* ciphertext,
    std::size_t ciphertext_capacity,
    std::size_t* ciphertext_length);
