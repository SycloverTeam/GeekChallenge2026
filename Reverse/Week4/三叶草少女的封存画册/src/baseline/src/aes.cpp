#include "aes.h"
#include "anti_debug.h"

#define WIN32_LEAN_AND_MEAN
#include <Windows.h>

#include <cstring>
#include <limits>

namespace {

constexpr std::uint8_t kSbox[256] = {
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
};

constexpr std::uint8_t kRcon[15] = {
    0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40,
    0x80, 0x1b, 0x36, 0x6c, 0xd8, 0xab, 0x4d,
};

using State = std::uint8_t[4][4];

void secure_zero(void* memory, std::size_t length) {
    auto* cursor = static_cast<volatile std::uint8_t*>(memory);
    while (length-- != 0) {
        *cursor++ = 0;
    }
}

std::uint8_t multiply(std::uint8_t x, std::uint8_t y) {
    std::uint8_t result = 0;
    while (y != 0) {
        if ((y & 1U) != 0) {
            result ^= x;
        }
        x = static_cast<std::uint8_t>((x << 1U) ^ ((x & 0x80U) ? 0x1bU : 0U));
        y >>= 1U;
    }
    return result;
}

void expand_key(const std::uint8_t key[32], std::uint8_t round_key[240],
                std::uint8_t schedule_tweak) {
    std::memcpy(round_key, key, 32);

    std::uint32_t bytes = 32;
    std::uint32_t rcon_index = 1;
    std::uint8_t temp[4]{};
    while (bytes < 240) {
        for (std::uint32_t i = 0; i < 4; ++i) {
            temp[i] = round_key[bytes - 4U + i];
        }

        if ((bytes % 32U) == 0U) {
            const std::uint8_t first = temp[0];
            temp[0] = kSbox[temp[1]];
            temp[1] = kSbox[temp[2]];
            temp[2] = kSbox[temp[3]];
            temp[3] = kSbox[first];
            temp[0] ^= static_cast<std::uint8_t>(kRcon[rcon_index++] ^ schedule_tweak);
        } else if ((bytes % 32U) == 16U) {
            temp[0] = kSbox[temp[0]];
            temp[1] = kSbox[temp[1]];
            temp[2] = kSbox[temp[2]];
            temp[3] = kSbox[temp[3]];
        }

        for (std::uint32_t i = 0; i < 4; ++i) {
            round_key[bytes] = static_cast<std::uint8_t>(
                round_key[bytes - 32U] ^ temp[i]);
            ++bytes;
        }
    }
}

void add_round_key(std::uint8_t round, State* state,
                   const std::uint8_t round_key[240], std::uint8_t round_tweak) {
    for (std::uint32_t column = 0; column < 4; ++column) {
        for (std::uint32_t row = 0; row < 4; ++row) {
            (*state)[column][row] ^= static_cast<std::uint8_t>(
                round_key[round * 16U + column * 4U + row] ^ round_tweak);
        }
    }
}

void sub_bytes(State* state) {
    for (auto& column : *state) {
        for (auto& value : column) {
            value = kSbox[value];
        }
    }
}

void shift_rows(State* state) {
    std::uint8_t temp = (*state)[0][1];
    (*state)[0][1] = (*state)[1][1];
    (*state)[1][1] = (*state)[2][1];
    (*state)[2][1] = (*state)[3][1];
    (*state)[3][1] = temp;

    temp = (*state)[0][2];
    (*state)[0][2] = (*state)[2][2];
    (*state)[2][2] = temp;
    temp = (*state)[1][2];
    (*state)[1][2] = (*state)[3][2];
    (*state)[3][2] = temp;

    temp = (*state)[3][3];
    (*state)[3][3] = (*state)[2][3];
    (*state)[2][3] = (*state)[1][3];
    (*state)[1][3] = (*state)[0][3];
    (*state)[0][3] = temp;
}

void mix_columns(State* state) {
    for (std::uint32_t column = 0; column < 4; ++column) {
        const std::uint8_t a = (*state)[column][0];
        const std::uint8_t b = (*state)[column][1];
        const std::uint8_t c = (*state)[column][2];
        const std::uint8_t d = (*state)[column][3];
        (*state)[column][0] = multiply(a, 0x02) ^ multiply(b, 0x03) ^ c ^ d;
        (*state)[column][1] = a ^ multiply(b, 0x02) ^ multiply(c, 0x03) ^ d;
        (*state)[column][2] = a ^ b ^ multiply(c, 0x02) ^ multiply(d, 0x03);
        (*state)[column][3] = multiply(a, 0x03) ^ b ^ c ^ multiply(d, 0x02);
    }
}

void encrypt_block(std::uint8_t block[16], const std::uint8_t round_key[240],
                   std::uint8_t round_tweak) {
    auto* state = reinterpret_cast<State*>(block);
    add_round_key(0, state, round_key, round_tweak);
    for (std::uint8_t round = 1; round < 14; ++round) {
        sub_bytes(state);
        shift_rows(state);
        mix_columns(state);
        add_round_key(round, state, round_key, round_tweak);
    }
    sub_bytes(state);
    shift_rows(state);
    add_round_key(14, state, round_key, round_tweak);
}

}  // namespace

bool aes256_ecb_encrypt_pkcs7(
    const std::uint8_t* plaintext,
    std::size_t plaintext_length,
    const std::uint8_t key[32],
    std::uint8_t* ciphertext,
    std::size_t ciphertext_capacity,
    std::size_t* ciphertext_length) {
    if (key == nullptr || ciphertext == nullptr || ciphertext_length == nullptr ||
        (plaintext == nullptr && plaintext_length != 0) ||
        plaintext_length > (std::numeric_limits<std::size_t>::max)() - 16U) {
        return false;
    }
    const std::size_t padded_length = (plaintext_length / 16U + 1U) * 16U;
    if (ciphertext_capacity < padded_length) {
        return false;
    }

    const std::uint16_t profile = runtime_cipher_mix();
    const std::uint8_t round_tweak = static_cast<std::uint8_t>(profile);
    const std::uint8_t schedule_tweak = static_cast<std::uint8_t>(profile >> 8U);
    std::uint8_t round_key[240]{};
    expand_key(key, round_key, schedule_tweak);
    if (plaintext_length != 0) {
        std::memcpy(ciphertext, plaintext, plaintext_length);
    }
    const auto padding = static_cast<std::uint8_t>(padded_length - plaintext_length);
    for (std::size_t i = plaintext_length; i < padded_length; ++i) {
        ciphertext[i] = padding;
    }
    for (std::size_t offset = 0; offset < padded_length; offset += 16U) {
        encrypt_block(ciphertext + offset, round_key, round_tweak);
    }
    *ciphertext_length = padded_length;
    secure_zero(round_key, sizeof(round_key));
    return true;
}
