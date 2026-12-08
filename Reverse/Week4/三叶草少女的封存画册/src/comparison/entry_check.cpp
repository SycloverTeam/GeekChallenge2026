#define WIN32_LEAN_AND_MEAN
#include <Windows.h>
#include <cstdint>

template<class T> T api(unsigned char* base, unsigned rva) {
    return *reinterpret_cast<T*>(base + rva);
}

// The IAT RVAs belong to the supplied PakUnpacker.exe (SHA-256 in manifest).
// 0 = unchanged entry, 1 = modified entry, 2 = unable to check.
extern "C" __declspec(dllexport) __declspec(noinline)
unsigned InspectQueryEntry(unsigned char* base) {
    const auto module_handle = api<decltype(&GetModuleHandleW)>(base, 0x31060);
    const auto proc_address = api<decltype(&GetProcAddress)>(base, 0x31068);
    const auto module_filename = api<decltype(&GetModuleFileNameW)>(base, 0x311A8);
    const auto create_file = api<decltype(&CreateFileW)>(base, 0x312C0);
    const auto set_pointer = api<decltype(&SetFilePointerEx)>(base, 0x31270);
    const auto read_file = api<decltype(&ReadFile)>(base, 0x31260);
    const auto close_handle = api<decltype(&CloseHandle)>(base, 0x31028);
    const auto module = module_handle(L"ntdll.dll");
    const auto entry = reinterpret_cast<const volatile unsigned char*>(
        module ? proc_address(module, "NtQueryInformationProcess") : nullptr);
    if (!entry) return 2;
    wchar_t filename[260];
    const DWORD length = module_filename(module, filename, 260);
    if (!length || length >= 260) return 2;
    const auto* image = reinterpret_cast<const unsigned char*>(module);
    const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(image);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return 2;
    const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(image + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return 2;
    const auto* section = IMAGE_FIRST_SECTION(nt);
    const auto rva = reinterpret_cast<std::uintptr_t>(entry) -
        reinterpret_cast<std::uintptr_t>(image);
    DWORD raw = 0;
    for (unsigned i = 0; i < nt->FileHeader.NumberOfSections; ++i) {
        if (rva >= section[i].VirtualAddress &&
            rva - section[i].VirtualAddress + 16 <= section[i].SizeOfRawData) {
            raw = section[i].PointerToRawData + static_cast<DWORD>(rva - section[i].VirtualAddress);
            break;
        }
    }
    if (!raw) return 2;
    const auto file = create_file(filename, GENERIC_READ,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return 2;
    LARGE_INTEGER position;
    position.QuadPart = raw;
    unsigned char disk[16];
    DWORD read = 0;
    const BOOL ok = set_pointer(file, position, nullptr, FILE_BEGIN) &&
        read_file(file, disk, 16, &read, nullptr);
    close_handle(file);
    if (!ok || read != 16) return 2;
    for (unsigned i = 0; i < 16; ++i) {
        if (entry[i] != disk[i]) return 1;
    }
    return 0;
}
