#include "aes.h"
#include "anti_debug.h"

#include <Windows.h>

#include <cctype>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <vector>

extern "C" void PakUnpacker_KeyReady(const std::uint8_t* key);

namespace {

int hex_value(char value) {
    if (value >= '0' && value <= '9') {
        return value - '0';
    }
    value = static_cast<char>(std::tolower(static_cast<unsigned char>(value)));
    if (value >= 'a' && value <= 'f') {
        return value - 'a' + 10;
    }
    return -1;
}

bool parse_key(const char* text, std::uint8_t key[32]) {
    if (text == nullptr || std::strlen(text) != 64U) {
        return false;
    }
    for (std::size_t i = 0; i < 32U; ++i) {
        const int high = hex_value(text[i * 2U]);
        const int low = hex_value(text[i * 2U + 1U]);
        if (high < 0 || low < 0) {
            return false;
        }
        key[i] = static_cast<std::uint8_t>((high << 4) | low);
    }
    return true;
}

void wipe(void* data, std::size_t length) {
    auto* cursor = static_cast<volatile std::uint8_t*>(data);
    while (length-- != 0U) {
        *cursor++ = 0;
    }
}

bool read_file(const std::filesystem::path& path, std::vector<std::uint8_t>* data) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    if (!input) {
        return false;
    }
    const std::streamoff size = input.tellg();
    if (size < 0 || size > 16 * 1024 * 1024) {
        return false;
    }
    data->resize(static_cast<std::size_t>(size));
    input.seekg(0, std::ios::beg);
    if (size != 0) {
        input.read(reinterpret_cast<char*>(data->data()), size);
    }
    return static_cast<bool>(input) || size == 0;
}

}  // namespace

int main(int argc, char** argv) {
    std::puts("=== Pak Encryptor v2.0 ===");
    if (argc != 4 || std::strcmp(argv[1], "--encrypt") != 0) {
        std::puts("Usage: PakUnpacker.exe --encrypt <input_file> <output_file>");
        return 2;
    }

    std::printf("Enter AES Key (64 hex chars): ");
    anti_frida_guard();
    char input_hex[65]{};
    if (std::scanf("%64s", input_hex) != 1) {
        std::puts("Encryption failed!");
        return 1;
    }

    std::uint8_t input_key[32]{};
    if (!parse_key(input_hex, input_key)) {
        std::puts("Encryption failed!");
        return 1;
    }

    std::uint8_t derived_key[32]{};
    g_key_delegate.Execute(derived_key);
    PakUnpacker_KeyReady(derived_key);
    anti_frida_guard();
    if (std::memcmp(input_key, derived_key, sizeof(input_key)) != 0) {
        wipe(input_key, sizeof(input_key));
        wipe(derived_key, sizeof(derived_key));
        std::puts("Encryption failed!");
        return 1;
    }

    const std::filesystem::path input_path(argv[2]);
    const std::filesystem::path output_path(argv[3]);
    std::vector<std::uint8_t> plaintext;
    if (!read_file(input_path, &plaintext)) {
        wipe(input_key, sizeof(input_key));
        wipe(derived_key, sizeof(derived_key));
        std::puts("Input file missing or too large.");
        return 1;
    }

    std::vector<std::uint8_t> ciphertext(plaintext.size() + 16U);
    std::size_t ciphertext_length = 0;
    const bool encrypted = aes256_ecb_encrypt_pkcs7(
        plaintext.data(), plaintext.size(), derived_key,
        ciphertext.data(), ciphertext.size(), &ciphertext_length);
    if (!encrypted) {
        wipe(input_key, sizeof(input_key));
        wipe(derived_key, sizeof(derived_key));
        wipe(plaintext.data(), plaintext.size());
        wipe(ciphertext.data(), ciphertext.size());
        std::puts("Encryption failed!");
        return 1;
    }

    std::ofstream output(output_path, std::ios::binary | std::ios::trunc);
    if (!output) {
        wipe(input_key, sizeof(input_key));
        wipe(derived_key, sizeof(derived_key));
        wipe(plaintext.data(), plaintext.size());
        wipe(ciphertext.data(), ciphertext.size());
        std::puts("Output file cannot be opened.");
        return 1;
    }
    output.write(reinterpret_cast<const char*>(ciphertext.data()),
                 static_cast<std::streamsize>(ciphertext_length));
    output.close();
    if (!output) {
        wipe(input_key, sizeof(input_key));
        wipe(derived_key, sizeof(derived_key));
        wipe(plaintext.data(), plaintext.size());
        wipe(ciphertext.data(), ciphertext.size());
        std::puts("Encryption failed!");
        return 1;
    }

    wipe(input_key, sizeof(input_key));
    wipe(derived_key, sizeof(derived_key));
    wipe(plaintext.data(), plaintext.size());
    wipe(ciphertext.data(), ciphertext.size());
    std::puts("Encryption successful!");
    return 0;
}
