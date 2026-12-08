#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include "kandao.h"

FILE *_wfopen(const wchar_t *path, const wchar_t *mode);

typedef struct { char magic[4]; uint32_t version, count, last_serial; } Header;
_Static_assert(sizeof(Header) == 16 && sizeof(KdAccount) == 114, "Unexpected save layout");

int kd_load(const wchar_t *path, KdStore *store) {
    Header header;
    FILE *file;
    uint32_t i, serial;
    int good;
    memset(store, 0, sizeof(*store));
    file = _wfopen(path, L"rb");
    if (!file) return errno == ENOENT ? 1 : kd_fail("无法读取存档");
    good = fread(&header, sizeof(header), 1, file) == 1 && !memcmp(header.magic, "KDD3", 4) &&
        header.version == 3 && header.count <= KD_MAX_ACCOUNTS && header.last_serial <= 0x7fffffffu;
    if (good) {
        good = fread(store->accounts, sizeof(KdAccount), header.count, file) == header.count && fgetc(file) == EOF && !ferror(file);
        store->count = header.count;
        store->last_serial = header.last_serial;
    }
    fclose(file);
    for (i = 0; good && i < store->count; ++i) {
        KdAccount *a = &store->accounts[i];
        good = memchr(a->name, 0, sizeof(a->name)) && a->name[0] &&
            memchr(a->pin, 0, sizeof(a->pin)) && memchr(a->invite_code, 0, KD_CODE_SIZE) &&
            memchr(a->lucky_code, 0, KD_CODE_SIZE) && memchr(a->special_code, 0, KD_CODE_SIZE) &&
            a->phase >= KD_CLAIM && a->phase <= KD_DONE && a->remaining <= 9999 && a->gap <= 1000;
        if (good) good = kd_decode(a->invite_code, &serial) && serial == a->serial;
    }
    if (!good) memset(store, 0, sizeof(*store));
    return good ? 1 : kd_fail("存档格式异常，请恢复备份或使用独立存档目录");
}

int kd_save(const wchar_t *path, const KdStore *store) {
    Header header = {{'K', 'D', 'D', '3'}, 3, store->count, store->last_serial};
    wchar_t temp[KD_PATH_SIZE];
    FILE *file;
    int good;
    if (wcslen(path) + 5 >= KD_PATH_SIZE) return kd_fail("存档路径过长");
    wcscpy(temp, path);
    wcscat(temp, L".tmp");
    file = _wfopen(temp, L"wb");
    if (!file) return kd_fail("无法写入存档，请检查目录权限");
    good = fwrite(&header, sizeof(header), 1, file) == 1 &&
        fwrite(store->accounts, sizeof(KdAccount), store->count, file) == store->count;
    if (fflush(file)) good = 0;
    if (fclose(file)) good = 0;
    if (good) good = MoveFileExW(temp, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != 0;
    return good ? 1 : kd_fail("存档保存失败，请检查目录权限");
}
