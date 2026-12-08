#pragma once

#include <cstdint>

extern "C" {
extern volatile std::uint8_t g_key_part1[8];
extern volatile std::uint8_t g_key_part2[8];
extern volatile std::uint8_t g_key_part3[8];
extern volatile std::uint8_t g_key_part4[8];
extern volatile std::uintptr_t g_deferred_checks[4];
extern volatile std::uintptr_t g_key_part_targets[4];
void anti_debug_crt_tripwire();
void anti_debug_environment();
void anti_debug_port();
void anti_debug_exception();
void anti_debug_timing();
void anti_frida_guard();
void register_key_callback();
void key_callback_core(std::uint8_t out_key[32]);

// The cipher consumes this opaque runtime profile; the probes live outside
// the AES implementation so the perturbation is found by tracing data.
std::uint16_t runtime_cipher_mix();
}

struct KeyDelegate {
    using callback_t = void (*)(std::uint8_t*);

    std::uint8_t opaque[0x48]{};
    callback_t callback = nullptr;

    __declspec(noinline) void Execute(std::uint8_t* out_key) const {
        auto base = reinterpret_cast<const std::uint8_t*>(this);
        auto slot = reinterpret_cast<const callback_t*>(base + 0x48);
        const callback_t fn = *slot;
        if (fn != nullptr) {
            fn(out_key);
        }
    }
};

extern KeyDelegate g_key_delegate;
