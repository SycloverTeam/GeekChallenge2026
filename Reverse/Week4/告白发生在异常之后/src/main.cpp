#include <windows.h>
#include <bcrypt.h>

#include <cstdint>
#include <cstdio>
#include <cstring>

#pragma comment(lib, "bcrypt.lib")

extern "C" void anti_ida_decoy();
extern "C" void stage_touch(unsigned char* buffer, unsigned selector);
extern "C" unsigned flower_identity(unsigned value);

// Keep the analysis decoy even though normal execution never calls it.
#pragma comment(linker, "/include:anti_ida_decoy")

namespace {

struct PrepareAES {
    unsigned step;
};

struct EncryptInput {
    unsigned step;
};

struct CompareCipher {
    unsigned step;
};

struct CheckContext {
    BCRYPT_ALG_HANDLE algorithm;
    BCRYPT_KEY_HANDLE key;
    PUCHAR key_object;
    DWORD key_object_size;
    unsigned char ciphertext[128];
    ULONG ciphertext_size;
    unsigned phase;
    bool accepted;
};

volatile unsigned g_exception_trace = 0;

bool bcrypt_ok(NTSTATUS status) {
    return status >= 0;
}

void close_context(CheckContext& context) {
    if (context.key != nullptr) {
        BCryptDestroyKey(context.key);
    }
    if (context.key_object != nullptr) {
        HeapFree(GetProcessHeap(), 0, context.key_object);
    }
    if (context.algorithm != nullptr) {
        BCryptCloseAlgorithmProvider(context.algorithm, 0);
    }
}

// IDA 9.4 can recover these three catch funclets after the poisoned analysis
// range is removed.  The AES work is deliberately ordinary and readable.
__declspec(noinline)
bool check_flag_by_exceptions(const unsigned char* input, ULONG input_size) {
    static const unsigned char expected_ciphertext[32] = {
        0xF4, 0xE6, 0xE5, 0xCA, 0x41, 0xC8, 0x49, 0xCE,
        0x56, 0x4B, 0x2D, 0x6B, 0x78, 0x87, 0x6B, 0xD1,
        0x66, 0x21, 0x0E, 0x89, 0x26, 0x49, 0xAD, 0xCF,
        0x22, 0x5E, 0xA9, 0x62, 0x68, 0xD1, 0xF0, 0xAF
    };

    CheckContext context{};

    while (context.phase < 3U) {
        try {
            if (context.phase == 0U) {
                throw PrepareAES{context.phase};
            }
            if (context.phase == 1U) {
                throw EncryptInput{context.phase};
            }
            throw CompareCipher{context.phase};
        } catch (const PrepareAES& operation) {
            unsigned char aes_key[16] = {
                'g', 'e', 'e', 'k', '2', '0', '2', '6',
                'g', 'r', 'e', 'a', 't', '!', '!', '!'
            };
            stage_touch(aes_key, 0U);
            ULONG result_size = 0;

            NTSTATUS status = BCryptOpenAlgorithmProvider(
                &context.algorithm, BCRYPT_AES_ALGORITHM, nullptr, 0);
            if (bcrypt_ok(status)) {
                status = BCryptSetProperty(
                    context.algorithm,
                    BCRYPT_CHAINING_MODE,
                    reinterpret_cast<PUCHAR>(const_cast<wchar_t*>(BCRYPT_CHAIN_MODE_CBC)),
                    sizeof(BCRYPT_CHAIN_MODE_CBC),
                    0);
            }
            if (bcrypt_ok(status)) {
                status = BCryptGetProperty(
                    context.algorithm,
                    BCRYPT_OBJECT_LENGTH,
                    reinterpret_cast<PUCHAR>(&context.key_object_size),
                    sizeof(context.key_object_size),
                    &result_size,
                    0);
            }
            if (bcrypt_ok(status)) {
                context.key_object = static_cast<PUCHAR>(
                    HeapAlloc(GetProcessHeap(), 0, context.key_object_size));
                if (context.key_object == nullptr) {
                    status = static_cast<NTSTATUS>(0xC0000017L);
                }
            }
            if (bcrypt_ok(status)) {
                status = BCryptGenerateSymmetricKey(
                    context.algorithm,
                    &context.key,
                    context.key_object,
                    context.key_object_size,
                    aes_key,
                    sizeof(aes_key),
                    0);
            }

            g_exception_trace ^= operation.step + 0x11U;
            context.phase = bcrypt_ok(status) ? flower_identity(1U) : 3U;
        } catch (const EncryptInput& operation) {
            unsigned char iv[16] = {
                'S', 'y', 'c', 'l', 'o', 'v', 'e', 'r',
                'G', 'e', 'e', 'k', '2', '0', '2', '6'
            };
            stage_touch(iv, 1U);

            NTSTATUS status = BCryptEncrypt(
                context.key,
                const_cast<PUCHAR>(input),
                input_size,
                nullptr,
                iv,
                sizeof(iv),
                context.ciphertext,
                sizeof(context.ciphertext),
                &context.ciphertext_size,
                BCRYPT_BLOCK_PADDING);

            g_exception_trace ^= operation.step + 0x22U;
            context.phase = bcrypt_ok(status) ? flower_identity(2U) : 3U;
        } catch (const CompareCipher& operation) {
            context.accepted =
                context.ciphertext_size == sizeof(expected_ciphertext)
                && std::memcmp(
                    context.ciphertext,
                    expected_ciphertext,
                    sizeof(expected_ciphertext)) == 0;

            g_exception_trace ^= operation.step + 0x44U;
            context.phase = flower_identity(3U);
        }
    }

    const bool accepted = context.accepted;
    close_context(context);
    return accepted;
}

} // namespace

int main() {
    char input[112]{};

    std::puts("Does your IDA feel a little off?");
    std::fputs("Please input your flag: ", stdout);
    if (std::fgets(input, sizeof(input), stdin) == nullptr) {
        return 1;
    }

    input[std::strcspn(input, "\r\n")] = '\0';
    const std::size_t input_size = std::strlen(input);
    if (input_size == 0U || input_size > 96U) {
        std::puts("Wrong.");
        return 1;
    }

    if (check_flag_by_exceptions(
            reinterpret_cast<const unsigned char*>(input),
            static_cast<ULONG>(input_size))) {
        std::puts("Correct!");
        return 0;
    }

    std::puts("Wrong.");
    return 1;
}
