#include "anti_debug.h"
#include "crt_init.h"

#define WIN32_LEAN_AND_MEAN
#include <Windows.h>
#include <TlHelp32.h>
#include <intrin.h>

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cwchar>
#include <cwctype>
#include <string>
#include <string_view>

namespace {

using NtQueryInformationProcessFn = LONG(NTAPI*)(
    HANDLE, ULONG, PVOID, ULONG, PULONG);
using check_fn = void (*)();

volatile LONG g_exception_seen = 0;

// Each probe owns one encoded 8-byte lane. Only lane 1 is written through a
// named global by its probe; the other lanes are reached through the encoded
// target table initialized after CRT startup.
constexpr std::uint8_t kPart1Encoded[8] = {
    0xC6, 0x7A, 0x1E, 0xA4, 0x32, 0x16, 0x11, 0x7C,
};
constexpr std::uint8_t kPart2Encoded[8] = {
    0x7E, 0xA5, 0xA5, 0xF5, 0x6F, 0x9D, 0x65, 0x0E,
};
constexpr std::uint8_t kPart3Encoded[8] = {
    0x48, 0x76, 0x13, 0xCF, 0x09, 0x64, 0xCC, 0xE4,
};
constexpr std::uint8_t kPart4Encoded[8] = {
    0xFD, 0x28, 0x3F, 0x73, 0x70, 0x10, 0x6C, 0x58,
};

constexpr std::uintptr_t kDispatchCookie =
    static_cast<std::uintptr_t>(0x6D4A3B2917C5E081ULL);
constexpr std::uintptr_t kPartTargetCookie =
    static_cast<std::uintptr_t>(0xD3A17C5924E8B607ULL);

constexpr std::uint8_t kNormalRoundMask = 0x3D;
constexpr std::uint8_t kNormalScheduleMask = 0xA6;
constexpr std::uint8_t kDebugRoundDelta = 0x91;
constexpr std::uint8_t kDebugScheduleDelta = 0x57;

std::uint8_t rotl8(std::uint8_t value, unsigned int shift) {
    shift &= 7U;
    if (shift == 0U) {
        return value;
    }
    return static_cast<std::uint8_t>((value << shift) | (value >> (8U - shift)));
}

std::uint8_t rotr8(std::uint8_t value, unsigned int shift) {
    shift &= 7U;
    if (shift == 0U) {
        return value;
    }
    return static_cast<std::uint8_t>((value >> shift) | (value << (8U - shift)));
}

bool query_process_flag(ULONG info_class, ULONG* value) {
    HMODULE ntdll = GetModuleHandleW(L"ntdll.dll");
    auto query = reinterpret_cast<NtQueryInformationProcessFn>(
        ntdll == nullptr ? nullptr : GetProcAddress(ntdll, "NtQueryInformationProcess"));
    if (query == nullptr) {
        return false;
    }
    return query(GetCurrentProcess(), info_class, value,
                 static_cast<ULONG>(sizeof(*value)), nullptr) >= 0;
}

bool contains_frida_marker(std::wstring_view text) {
    for (const std::wstring_view token : {
             L"frida", L"frida-agent", L"frida-gadget", L"frida-server",
             L"re.frida", L"gum-js-loop", L"gum-js", L"gmain", L"gdbus",
             L"frida-helper", L"frida-inject"}) {
        if (text.find(token) != std::wstring_view::npos) {
            return true;
        }
    }
    return false;
}

bool has_forbidden_module() {
    const HANDLE snapshot = CreateToolhelp32Snapshot(
        TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, GetCurrentProcessId());
    if (snapshot == INVALID_HANDLE_VALUE) {
        return false;
    }

    MODULEENTRY32W entry{};
    entry.dwSize = sizeof(entry);
    bool found = false;
    if (Module32FirstW(snapshot, &entry) != FALSE) {
        do {
            std::wstring name(entry.szModule);
            std::transform(name.begin(), name.end(), name.begin(),
                           [](wchar_t ch) { return static_cast<wchar_t>(towlower(ch)); });
            found = contains_frida_marker(name);
        } while (!found && Module32NextW(snapshot, &entry) != FALSE);
    }
    CloseHandle(snapshot);
    return found;
}

bool has_forbidden_process_text() {
    const wchar_t* command_line = GetCommandLineW();
    if (command_line != nullptr) {
        std::wstring command(command_line);
        std::transform(command.begin(), command.end(), command.begin(),
                       [](wchar_t ch) { return static_cast<wchar_t>(towlower(ch)); });
        if (contains_frida_marker(command)) {
            return true;
        }
    }

    LPWCH environment = GetEnvironmentStringsW();
    if (environment == nullptr) {
        return false;
    }
    bool found = false;
    for (const wchar_t* cursor = environment; *cursor != L'\0';
         cursor += std::wcslen(cursor) + 1U) {
        std::wstring value(cursor);
        std::transform(value.begin(), value.end(), value.begin(),
                       [](wchar_t ch) { return static_cast<wchar_t>(towlower(ch)); });
        if (contains_frida_marker(value)) {
            found = true;
            break;
        }
    }
    FreeEnvironmentStringsW(environment);
    return found;
}

bool frida_present() {
    return has_forbidden_module() || has_forbidden_process_text();
}

bool exception_probe_clean() {
    g_exception_seen = 0;
    const PVOID handler = AddVectoredExceptionHandler(
        1, [](PEXCEPTION_POINTERS info) -> LONG {
            if (info != nullptr && info->ExceptionRecord != nullptr &&
                info->ExceptionRecord->ExceptionCode == EXCEPTION_BREAKPOINT) {
                g_exception_seen = 1;
                return EXCEPTION_CONTINUE_EXECUTION;
            }
            return EXCEPTION_CONTINUE_SEARCH;
        });
    __try {
        RaiseException(EXCEPTION_BREAKPOINT, 0, 0, nullptr);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    if (handler != nullptr) {
        RemoveVectoredExceptionHandler(handler);
    }
    return g_exception_seen != 0;
}

bool timing_probe_slow() {
    const unsigned __int64 begin = __rdtsc();
    volatile std::uint32_t state = 0x13579BDFU;
    for (std::uint32_t i = 0; i < 256U; ++i) {
        state = (state * 1664525U) + 1013904223U;
    }
    const unsigned __int64 elapsed = __rdtsc() - begin;
    (void)state;
    return elapsed > 5'000'000ULL;
}

std::uint8_t dynamic_fault(std::size_t lane, std::uint8_t marker) {
    // The wrong-key perturbation is derived from live process state. There is
    // no second plaintext key in the image to recover or cross-reference.
    unsigned __int64 state = __rdtsc();
    state ^= static_cast<unsigned __int64>(GetCurrentProcessId()) << 17U;
    state ^= reinterpret_cast<std::uintptr_t>(&g_deferred_checks[lane & 3U]);
    state ^= static_cast<unsigned __int64>(marker) * 0x9E3779B1ULL;
    auto fault = static_cast<std::uint8_t>(state >> ((lane & 7U) * 8U));
    fault ^= rotl8(static_cast<std::uint8_t>(state >> 29U),
                   static_cast<unsigned int>((lane + marker) & 7U));
    return static_cast<std::uint8_t>(fault | 1U);
}

void decode_part(volatile std::uint8_t* destination,
                 const std::uint8_t encoded[8], std::size_t lane,
                 bool debugged, std::uint8_t marker) {
    const auto fault = debugged ? dynamic_fault(lane, marker) : 0U;
    for (std::size_t i = 0; i < 8U; ++i) {
        auto value = static_cast<std::uint8_t>(
            encoded[i] ^ static_cast<std::uint8_t>(
                0x5BU + lane * 0x23U + i * 0x17U));
        value = rotl8(value, static_cast<unsigned int>((lane + i * 3U) & 7U));
        value ^= static_cast<std::uint8_t>(0x19U + i * 0x2DU + lane * 0x11U);
        if (fault != 0U) {
            value ^= rotl8(static_cast<std::uint8_t>(
                fault + static_cast<std::uint8_t>(i * 0x27U)),
                static_cast<unsigned int>((i + lane) & 7U));
        }
        destination[i] = value;
    }
    _ReadWriteBarrier();
}

std::uintptr_t encode_part_target(volatile std::uint8_t* address,
                                  std::size_t slot) {
    return reinterpret_cast<std::uintptr_t>(address) ^
           (kPartTargetCookie + static_cast<std::uintptr_t>(slot) * 0x2468ACE1U);
}

volatile std::uint8_t* part_target(std::size_t slot) {
    if (slot >= 4U) {
        return nullptr;
    }
    const auto encoded = g_key_part_targets[slot];
    if (encoded == 0U) {
        return nullptr;
    }
    return reinterpret_cast<volatile std::uint8_t*>(encoded ^
        (kPartTargetCookie + static_cast<std::uintptr_t>(slot) * 0x2468ACE1U));
}

std::uintptr_t encode_check(check_fn fn, std::size_t slot) {
    return reinterpret_cast<std::uintptr_t>(fn) ^
           (kDispatchCookie + static_cast<std::uintptr_t>(slot) * 0x13579BDFU);
}

void run_deferred_checks() {
    for (std::size_t slot = 0; slot < 4U; ++slot) {
        const auto encoded = g_deferred_checks[slot];
        if (encoded == 0) {
            continue;
        }
        const auto address = encoded ^
            (kDispatchCookie + static_cast<std::uintptr_t>(slot) * 0x13579BDFU);
        const auto fn = reinterpret_cast<check_fn>(address);
        if (fn != nullptr) {
            fn();
        }
    }
}

}  // namespace

#pragma section(".data$k", read, write)
extern "C" __declspec(allocate(".data$k")) volatile std::uint8_t g_key_part1[8]{};
extern "C" __declspec(allocate(".data$k")) volatile std::uint8_t g_key_part2[8]{};
extern "C" __declspec(allocate(".data$k")) volatile std::uint8_t g_key_part3[8]{};
extern "C" __declspec(allocate(".data$k")) volatile std::uint8_t g_key_part4[8]{};
extern "C" __declspec(allocate(".data$k")) volatile std::uintptr_t g_deferred_checks[4]{};
extern "C" __declspec(allocate(".data$k")) volatile std::uintptr_t g_key_part_targets[4]{};

extern "C" __declspec(noinline) void anti_debug_crt_tripwire() {
    auto* peb = reinterpret_cast<std::uint8_t*>(__readgsqword(0x60));
    const bool peb_debugged = peb != nullptr &&
        *reinterpret_cast<volatile std::uint8_t*>(peb + 0x02) != 0;
    const BOOL local_debugger = IsDebuggerPresent();
    BOOL remote_debugger = FALSE;
    const BOOL remote_query = CheckRemoteDebuggerPresent(
        GetCurrentProcess(), &remote_debugger);
    ULONG debug_port = 0;
    const bool port_query = query_process_flag(7U, &debug_port);
    const bool debugged = peb_debugged || local_debugger != FALSE ||
        (remote_query != FALSE && remote_debugger != FALSE) ||
        (port_query && debug_port != 0);
    if (debugged) {
        // This is intentionally a debugger stop, not a silent bad-key path.
        __debugbreak();
        ExitProcess(0xD3U);
    }
}

extern "C" __declspec(noinline) void anti_debug_environment() {
    auto* peb = reinterpret_cast<std::uint8_t*>(__readgsqword(0x60));
    const bool peb_debugged = *reinterpret_cast<volatile std::uint8_t*>(peb + 0x02) != 0;
    const auto nt_global_flag = *reinterpret_cast<volatile std::uint32_t*>(peb + 0xBC);
    auto* heap = *reinterpret_cast<std::uint8_t* volatile*>(peb + 0x30);
    const auto heap_flags = heap == nullptr
        ? 0xFFFFFFFFU
        : *reinterpret_cast<volatile std::uint32_t*>(heap + 0x70);
    const bool debugged = peb_debugged || ((nt_global_flag & 0x70U) != 0) ||
                          heap_flags != 0x02U;
    anti_frida_guard();
    decode_part(g_key_part1, kPart1Encoded, 0, debugged, 0x4DU);
}

extern "C" __declspec(noinline) void anti_frida_guard() {
    if (frida_present()) {
        ExitProcess(0xF1U);
    }
}

extern "C" __declspec(noinline) void anti_debug_port() {
    ULONG_PTR debug_port = 0;
    HMODULE ntdll = GetModuleHandleW(L"ntdll.dll");
    auto query = reinterpret_cast<NtQueryInformationProcessFn>(
        ntdll == nullptr ? nullptr : GetProcAddress(ntdll, "NtQueryInformationProcess"));
    LONG status = static_cast<LONG>(0xC0000001UL);
    if (query != nullptr) {
        status = query(GetCurrentProcess(), 7U, &debug_port,
                       static_cast<ULONG>(sizeof(debug_port)), nullptr);
    }
    const bool debugged = status >= 0 && debug_port != 0;
    auto* destination = part_target(1);
    if (destination != nullptr) {
        decode_part(destination, kPart2Encoded, 1, debugged, 0x72U);
    }
}

extern "C" __declspec(noinline) void anti_debug_exception() {
    const bool debugged = !exception_probe_clean();
    volatile std::uint32_t opaque = 0xA53C91E7U;
    opaque ^= (opaque << 7U) | (opaque >> 25U);
    if ((opaque & 0U) != 0U) {
        return;
    }
    auto* destination = part_target(2);
    if (destination != nullptr) {
        decode_part(destination, kPart3Encoded, 2, debugged, 0xA1U);
    }
}

extern "C" __declspec(noinline) void anti_debug_timing() {
    const bool debugged = timing_probe_slow();
    volatile std::uint64_t opaque = __rdtsc() ^ 0xB16B00B5ULL;
    opaque = (opaque ^ (opaque >> 11U)) * 0x9E3779B185EBCA87ULL;
    auto* destination = part_target(3);
    if ((opaque & 0x10U) == 0U) {
        destination = part_target(3);
    }
    if (destination != nullptr) {
        decode_part(destination, kPart4Encoded, 3, debugged, 0xC7U);
    }
}

extern "C" __declspec(noinline) std::uint16_t runtime_cipher_mix() {
    // Clean execution intentionally uses a non-standard AES profile. The
    // probes only switch the two values when a debugger changes state.
    const auto shared_state = *reinterpret_cast<const volatile std::uint8_t*>(0x7FFE02D4ULL);
    ULONG process_flags = 1;
    const bool queried = query_process_flag(31U, &process_flags);
    std::uint8_t round_mask = kNormalRoundMask;
    std::uint8_t schedule_mask = kNormalScheduleMask;
    if (shared_state != 0) {
        round_mask ^= kDebugRoundDelta;
    }
    if (queried && process_flags == 0) {
        schedule_mask ^= kDebugScheduleDelta;
    }
    return static_cast<std::uint16_t>(round_mask) |
           static_cast<std::uint16_t>(schedule_mask) << 8U;
}

extern KeyDelegate g_key_delegate;

extern "C" __declspec(noinline) void key_callback_core(std::uint8_t out_key[32]) {
    run_deferred_checks();

    // Volatile MBA identities keep the delegate reads visible in a release build.
    volatile std::uint32_t poison = 0xDEADBEEFU;
    volatile std::uint32_t zero = poison & ~poison;
    volatile std::uint32_t all = zero | ~zero;
    for (std::size_t lane = 0; lane < 4U; ++lane) {
        const auto* source = part_target(lane);
        if (source == nullptr) {
            continue;
        }
        for (std::size_t i = 0; i < 8U; ++i) {
            const auto index = lane * 8U + i;
            out_key[index] = static_cast<std::uint8_t>(
                source[i] ^ static_cast<std::uint8_t>(
                    (index & 1U) != 0 ? (all + 1U) : zero));
        }
    }
    _ReadWriteBarrier();
}

extern "C" __declspec(noinline) void register_key_callback() {
    // Only environment and callback registration are in .CRT$XCU. The
    // remaining probes are reached through this encoded deferred table.
    g_deferred_checks[0] = encode_check(thunk_port, 0);
    g_deferred_checks[1] = encode_check(thunk_exception, 1);
    g_deferred_checks[2] = encode_check(thunk_timing, 2);
    g_deferred_checks[3] = 0;
    // The four parts are contiguous in .data$k. Keep the named reference to
    // part1 here; derive the remaining targets by offset so their decoders do
    // not acquire direct data xrefs in IDA.
    auto* first_part = g_key_part1;
    for (std::size_t slot = 0; slot < 4U; ++slot) {
        g_key_part_targets[slot] = encode_part_target(
            first_part + slot * 8U, slot);
    }
    g_key_delegate.callback = key_callback_core;
}
