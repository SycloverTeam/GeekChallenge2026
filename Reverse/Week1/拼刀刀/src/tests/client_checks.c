#include "../client/kandao.h"
#include <stdio.h>
#include <string.h>
#include <windows.h>

FILE *_wfopen(const wchar_t *path, const wchar_t *mode);

static KdStore store, loaded;
static int failures;
#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "FAIL line %d: %s (%s)\n", __LINE__, #expr, kd_error); ++failures; } } while (0)

int main(int argc, char **argv) {
    char first[KD_CODE_SIZE], second[KD_CODE_SIZE], normal[KD_CODE_SIZE];
    wchar_t directory[MAX_PATH], path[MAX_PATH];
    uint32_t serial;
    KdAssist result;
    KdAccount *owner;
    unsigned i;
    for (i = 1; i <= 1000; ++i) {
        CHECK(kd_encode(i, first)); CHECK(kd_decode(first, &serial)); CHECK(serial == i);
    }
    CHECK(!kd_decode("KD-13572468", &serial));
    CHECK(!kd_decode("KD-1357246G", &serial));
    CHECK(!kd_decode("KD-1357246Eextra", &serial));
    CHECK(!kd_decode("KD-+357246E", &serial));
    CHECK(kd_register(&store, "owner", "1234"));
    CHECK(!kd_register(&store, "owner", "1234"));
    CHECK(!kd_register(&store, "bad-pin", "abcd"));
    owner = &store.accounts[0];
    CHECK(!strcmp(owner->pin, "1234"));
    CHECK(kd_decode(owner->invite_code, &serial) && serial == 1);
    CHECK(!kd_assist(owner, owner->invite_code, &result));
    kd_encode(2, normal);
    for (i = 0; i < 100; ++i) CHECK(kd_assist(owner, normal, &result));
    CHECK(owner->remaining == 1 && owner->phase == KD_CLAIM);
    kd_encode(9, normal);
    CHECK(kd_assist(owner, normal, &result));
    CHECK(!result.cleared && owner->phase == KD_CLAIM && owner->remaining == 1);
    store.last_serial = 5;
    CHECK(kd_register(&store, "friend-six", "1234"));
    strcpy(first, store.accounts[1].invite_code);
    CHECK(store.accounts[1].serial == 6);
    CHECK(kd_assist(owner, first, &result));
    CHECK(result.cleared && owner->remaining == 0 && owner->phase == KD_AWARDED);
    CHECK(!kd_assist(owner, first, &result));
    owner->phase = KD_VERIFY;
    for (i = 0; i < 100; ++i) CHECK(kd_assist(owner, normal, &result));
    CHECK(owner->gap == 1 && owner->phase == KD_VERIFY);
    store.last_serial = 999;
    CHECK(kd_register(&store, "friend-thousand", "1234"));
    strcpy(second, store.accounts[2].invite_code);
    CHECK(kd_assist(owner, second, &result));
    CHECK(result.cleared && owner->gap == 0 && owner->phase == KD_READY);
    CHECK(sizeof(KdAccount) == 114);
    CHECK(GetTempPathW(MAX_PATH, directory));
    wsprintfW(path, L"%lskandao-v3-check-%lu.dat", directory, GetCurrentProcessId());
    CHECK(kd_save(path, &store));
    CHECK(kd_load(path, &loaded));
    CHECK(loaded.count == 3 && loaded.last_serial == 1000);
    CHECK(!memcmp(&loaded.accounts[0], owner, sizeof(*owner)));
    {
        FILE *file = _wfopen(path, L"r+b");
        uint32_t last = 5;
        CHECK(file != NULL);
        if (file) { fseek(file, 12, SEEK_SET); fwrite(&last, 4, 1, file); fclose(file); }
        CHECK(kd_load(path, &loaded));
        CHECK(kd_register(&loaded, "patched", "1234") && loaded.accounts[3].serial == 6);
        file = _wfopen(path, L"ab");
        if (file) { fputc(0, file); fclose(file); }
        CHECK(!kd_load(path, &loaded));
    }
    DeleteFileW(path);
    printf("VECTOR 6 %s\nVECTOR 1000 %s\n", first, second);
    if (argc == 2) {
        char flag[513];
        CHECK(kd_connect_instance(argv[1]));
        CHECK(kd_request_flag(argv[1], first, second, flag));
        CHECK(!strncmp(flag, "flag{", 5));
    }
    if (failures) return 1;
    puts("all client checks passed");
    return 0;
}
