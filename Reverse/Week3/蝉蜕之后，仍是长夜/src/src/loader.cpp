#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "payload_blob.h"

#pragma pack(push, 1)
struct VaultHeader {
    uint32_t plain_size;
    uint32_t nonce;
    uint32_t plain_crc32;
    uint32_t reserved[3];
};
#pragma pack(pop)

struct MappedImage {
    uint8_t *base;
    size_t size;
    BOOL(WINAPI *entry)(HINSTANCE, DWORD, LPVOID);
};

static uint32_t crc32(const uint8_t *data, size_t size) {
    uint32_t crc = 0xffffffffu;
    size_t i;
    for (i = 0; i < size; ++i) {
        unsigned bit;
        crc ^= data[i];
        for (bit = 0; bit < 8; ++bit)
            crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

static void secure_zero(void *data, size_t size) {
    volatile uint8_t *bytes = (volatile uint8_t *)data;
    while (size--)
        *bytes++ = 0;
}

static uint32_t xorshift32(uint32_t *state) {
    uint32_t x = *state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *state = x;
    return x;
}

static bool parse_stage_key(const char *text, uint16_t *value) {
    unsigned i;
    uint16_t result = 0;

    if (!text || strlen(text) != 4)
        return false;
    for (i = 0; i < 4; ++i) {
        unsigned digit;
        if (text[i] >= '0' && text[i] <= '9')
            digit = (unsigned)(text[i] - '0');
        else if (text[i] >= 'a' && text[i] <= 'f')
            digit = (unsigned)(text[i] - 'a' + 10);
        else if (text[i] >= 'A' && text[i] <= 'F')
            digit = (unsigned)(text[i] - 'A' + 10);
        else
            return false;
        result = (uint16_t)((result << 4) | digit);
    }
    *value = result;
    return true;
}

static uint32_t derive_seed(uint32_t nonce, uint16_t stage_key) {
    volatile uint32_t left = 0x6d5a56dau;
    volatile uint32_t right = 0x10293847u;
    uint32_t seed = ((left ^ 0xa5c31f27u) + (right ^ 0x5f16c7b9u)) ^ nonce;
    seed ^= (uint32_t)stage_key * 0x045d9f3bu;
    seed ^= ((uint32_t)stage_key << 16) | stage_key;
    return (seed << 7) | (seed >> 25);
}

static bool validate_range(size_t offset, size_t length, size_t total) {
    return offset <= total && length <= total - offset;
}

static uint8_t *decrypt_stage(const char *key_text, size_t *out_size) {
    VaultHeader *header;
    uint8_t *ciphertext;
    uint8_t *plain;
    uint16_t stage_key;
    uint32_t state;
    size_t i;

    *out_size = 0;
    if (g_vault_blob_size < sizeof(VaultHeader))
        return NULL;

    header = (VaultHeader *)g_vault_blob;
    if (!validate_range(sizeof(VaultHeader), header->plain_size, g_vault_blob_size))
        return NULL;

    ciphertext = g_vault_blob + sizeof(VaultHeader);
    if (!parse_stage_key(key_text, &stage_key)) {
        return NULL;
    }

    plain = (uint8_t *)VirtualAlloc(NULL, header->plain_size, MEM_COMMIT | MEM_RESERVE,
                                    PAGE_READWRITE);
    if (!plain)
        return NULL;

    state = derive_seed(header->nonce, stage_key);
    for (i = 0; i < header->plain_size; ++i) {
        uint8_t key;
        if ((i & 3u) == 0)
            xorshift32(&state);
        key = (uint8_t)(state >> ((i & 3u) * 8u));
        plain[i] = (uint8_t)(ciphertext[i] ^ key ^ (uint8_t)(i * 0x3du + 0x17u));
    }

    if (crc32(plain, header->plain_size) != header->plain_crc32) {
        secure_zero(plain, header->plain_size);
        VirtualFree(plain, 0, MEM_RELEASE);
        return NULL;
    }

    *out_size = header->plain_size;
    return plain;
}

static DWORD section_protection(DWORD characteristics) {
    const bool executable = (characteristics & IMAGE_SCN_MEM_EXECUTE) != 0;
    const bool readable = (characteristics & IMAGE_SCN_MEM_READ) != 0;
    const bool writable = (characteristics & IMAGE_SCN_MEM_WRITE) != 0;

    if (executable)
        return writable ? PAGE_EXECUTE_READWRITE : readable ? PAGE_EXECUTE_READ : PAGE_EXECUTE;
    return writable ? PAGE_READWRITE : readable ? PAGE_READONLY : PAGE_NOACCESS;
}

static bool apply_relocations(uint8_t *image, const IMAGE_NT_HEADERS32 *nt) {
    intptr_t delta = (intptr_t)image - (intptr_t)nt->OptionalHeader.ImageBase;
    IMAGE_DATA_DIRECTORY directory;
    size_t consumed = 0;

    if (delta == 0)
        return true;

    directory = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_BASERELOC];
    if (!directory.VirtualAddress || !directory.Size)
        return false;

    while (consumed + sizeof(IMAGE_BASE_RELOCATION) <= directory.Size) {
        IMAGE_BASE_RELOCATION *block =
            (IMAGE_BASE_RELOCATION *)(image + directory.VirtualAddress + consumed);
        size_t count;
        WORD *entries;
        size_t i;

        if (block->SizeOfBlock < sizeof(*block) || consumed + block->SizeOfBlock > directory.Size)
            return false;
        count = (block->SizeOfBlock - sizeof(*block)) / sizeof(WORD);
        entries = (WORD *)(block + 1);
        for (i = 0; i < count; ++i) {
            WORD type = entries[i] >> 12;
            WORD offset = entries[i] & 0x0fffu;
            if (type == IMAGE_REL_BASED_HIGHLOW) {
                uint32_t *target = (uint32_t *)(image + block->VirtualAddress + offset);
                *target += (uint32_t)delta;
            } else if (type != IMAGE_REL_BASED_ABSOLUTE) {
                return false;
            }
        }
        consumed += block->SizeOfBlock;
    }
    return true;
}

static bool resolve_imports(uint8_t *image, const IMAGE_NT_HEADERS32 *nt) {
    IMAGE_DATA_DIRECTORY directory =
        nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    IMAGE_IMPORT_DESCRIPTOR *descriptor;

    if (!directory.VirtualAddress || !directory.Size)
        return true;

    descriptor = (IMAGE_IMPORT_DESCRIPTOR *)(image + directory.VirtualAddress);
    while (descriptor->Name) {
        HMODULE module = LoadLibraryA((const char *)(image + descriptor->Name));
        IMAGE_THUNK_DATA32 *lookup;
        IMAGE_THUNK_DATA32 *iat;

        if (!module)
            return false;
        lookup = (IMAGE_THUNK_DATA32 *)(image +
            (descriptor->OriginalFirstThunk ? descriptor->OriginalFirstThunk
                                            : descriptor->FirstThunk));
        iat = (IMAGE_THUNK_DATA32 *)(image + descriptor->FirstThunk);
        while (lookup->u1.AddressOfData) {
            FARPROC proc;
            if (IMAGE_SNAP_BY_ORDINAL32(lookup->u1.Ordinal)) {
                proc = GetProcAddress(module, (LPCSTR)IMAGE_ORDINAL32(lookup->u1.Ordinal));
            } else {
                IMAGE_IMPORT_BY_NAME *name =
                    (IMAGE_IMPORT_BY_NAME *)(image + lookup->u1.AddressOfData);
                proc = GetProcAddress(module, (const char *)name->Name);
            }
            if (!proc)
                return false;
            iat->u1.Function = (DWORD)(uintptr_t)proc;
            ++lookup;
            ++iat;
        }
        ++descriptor;
    }
    return true;
}

static bool protect_sections(uint8_t *image, const IMAGE_NT_HEADERS32 *nt) {
    const IMAGE_SECTION_HEADER *section = IMAGE_FIRST_SECTION(nt);
    unsigned i;
    DWORD old_protect;

    for (i = 0; i < nt->FileHeader.NumberOfSections; ++i) {
        SIZE_T size = section[i].Misc.VirtualSize;
        if (!size)
            continue;
        if (!VirtualProtect(image + section[i].VirtualAddress, size,
                            section_protection(section[i].Characteristics), &old_protect))
            return false;
    }
    FlushInstructionCache(GetCurrentProcess(), image, nt->OptionalHeader.SizeOfImage);
    return true;
}

static bool map_image(const uint8_t *file, size_t file_size, MappedImage *mapped) {
    const IMAGE_DOS_HEADER *dos;
    const IMAGE_NT_HEADERS32 *source_nt;
    const IMAGE_SECTION_HEADER *section;
    uint8_t *image;
    unsigned i;

    memset(mapped, 0, sizeof(*mapped));
    if (file_size < sizeof(IMAGE_DOS_HEADER))
        return false;
    dos = (const IMAGE_DOS_HEADER *)file;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew <= 0 ||
        (size_t)dos->e_lfanew > file_size - sizeof(IMAGE_NT_HEADERS32))
        return false;
    source_nt = (const IMAGE_NT_HEADERS32 *)(file + dos->e_lfanew);
    if (source_nt->Signature != IMAGE_NT_SIGNATURE ||
        source_nt->FileHeader.Machine != IMAGE_FILE_MACHINE_I386 ||
        source_nt->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR32_MAGIC ||
        !(source_nt->FileHeader.Characteristics & IMAGE_FILE_DLL))
        return false;

    image = (uint8_t *)VirtualAlloc((LPVOID)(uintptr_t)source_nt->OptionalHeader.ImageBase,
                                    source_nt->OptionalHeader.SizeOfImage,
                                    MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    if (!image)
        image = (uint8_t *)VirtualAlloc(NULL, source_nt->OptionalHeader.SizeOfImage,
                                       MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    if (!image)
        return false;

    if (source_nt->OptionalHeader.SizeOfHeaders > file_size)
        goto fail;
    memcpy(image, file, source_nt->OptionalHeader.SizeOfHeaders);

    section = IMAGE_FIRST_SECTION(source_nt);
    for (i = 0; i < source_nt->FileHeader.NumberOfSections; ++i) {
        size_t raw_size = section[i].SizeOfRawData;
        if (!raw_size)
            continue;
        if (!validate_range(section[i].PointerToRawData, raw_size, file_size) ||
            section[i].VirtualAddress > source_nt->OptionalHeader.SizeOfImage ||
            raw_size > source_nt->OptionalHeader.SizeOfImage - section[i].VirtualAddress)
            goto fail;
        memcpy(image + section[i].VirtualAddress, file + section[i].PointerToRawData, raw_size);
    }

    if (!apply_relocations(image, source_nt) || !resolve_imports(image, source_nt) ||
        !protect_sections(image, source_nt))
        goto fail;

    mapped->base = image;
    mapped->size = source_nt->OptionalHeader.SizeOfImage;
    mapped->entry = source_nt->OptionalHeader.AddressOfEntryPoint
        ? (BOOL(WINAPI *)(HINSTANCE, DWORD, LPVOID))
              (image + source_nt->OptionalHeader.AddressOfEntryPoint)
        : NULL;
    if (mapped->entry && !mapped->entry((HINSTANCE)image, DLL_PROCESS_ATTACH, NULL))
        goto fail;
    return true;

fail:
    VirtualFree(image, 0, MEM_RELEASE);
    memset(mapped, 0, sizeof(*mapped));
    return false;
}

static FARPROC find_export(const MappedImage *mapped, const char *wanted) {
    const IMAGE_DOS_HEADER *dos = (const IMAGE_DOS_HEADER *)mapped->base;
    const IMAGE_NT_HEADERS32 *nt =
        (const IMAGE_NT_HEADERS32 *)(mapped->base + dos->e_lfanew);
    IMAGE_DATA_DIRECTORY directory =
        nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_EXPORT];
    IMAGE_EXPORT_DIRECTORY *exports;
    DWORD *names;
    WORD *ordinals;
    DWORD *functions;
    DWORD i;

    if (!directory.VirtualAddress || !directory.Size)
        return NULL;
    exports = (IMAGE_EXPORT_DIRECTORY *)(mapped->base + directory.VirtualAddress);
    names = (DWORD *)(mapped->base + exports->AddressOfNames);
    ordinals = (WORD *)(mapped->base + exports->AddressOfNameOrdinals);
    functions = (DWORD *)(mapped->base + exports->AddressOfFunctions);
    for (i = 0; i < exports->NumberOfNames; ++i) {
        const char *name = (const char *)(mapped->base + names[i]);
        if (strcmp(name, wanted) == 0) {
            WORD ordinal = ordinals[i];
            if (ordinal >= exports->NumberOfFunctions)
                return NULL;
            return (FARPROC)(mapped->base + functions[ordinal]);
        }
    }
    return NULL;
}

int main(int argc, char **argv) {
    typedef int(__cdecl *CheckFlag)(const char *);
    char key_input[32];
    char input[128];
    const char *key_candidate;
    const char *candidate;
    uint8_t *stage;
    size_t stage_size;
    MappedImage mapped;
    CheckFlag check;
    int accepted;

    puts("FaultLine validation console");
    if (argc >= 3) {
        key_candidate = argv[1];
        candidate = argv[2];
    } else {
        fputs("stage-key (4 hex)> ", stdout);
        if (!fgets(key_input, sizeof(key_input), stdin))
            return 1;
        key_input[strcspn(key_input, "\r\n")] = 0;
        key_candidate = key_input;
        fputs("flag> ", stdout);
        if (!fgets(input, sizeof(input), stdin))
            return 1;
        input[strcspn(input, "\r\n")] = 0;
        candidate = input;
    }

    stage = decrypt_stage(key_candidate, &stage_size);
    if (!stage) {
        puts("validation failed");
        return 2;
    }
    if (!map_image(stage, stage_size, &mapped)) {
        puts("validation failed");
        secure_zero(stage, stage_size);
        VirtualFree(stage, 0, MEM_RELEASE);
        return 2;
    }

    check = (CheckFlag)find_export(&mapped, "check_flag");
    if (!check) {
        puts("validation failed");
        if (mapped.entry)
            mapped.entry((HINSTANCE)mapped.base, DLL_PROCESS_DETACH, NULL);
        VirtualFree(mapped.base, 0, MEM_RELEASE);
        secure_zero(stage, stage_size);
        VirtualFree(stage, 0, MEM_RELEASE);
        return 2;
    }

    accepted = check(candidate);
    puts(accepted ? "accepted" : "rejected");

    if (mapped.entry)
        mapped.entry((HINSTANCE)mapped.base, DLL_PROCESS_DETACH, NULL);
    VirtualFree(mapped.base, 0, MEM_RELEASE);
    secure_zero(stage, stage_size);
    VirtualFree(stage, 0, MEM_RELEASE);
    return accepted ? 0 : 5;
}
