#ifndef KANDAO_H
#define KANDAO_H
#include <stdint.h>
#include <stddef.h>
#include <wchar.h>

#define KD_CODE_KEY 0x13572468u
#define KD_MAX_ACCOUNTS 4096u
#define KD_CODE_SIZE 12
#define KD_PATH_SIZE 32768
enum { KD_CLAIM = 1, KD_AWARDED, KD_VERIFY, KD_READY, KD_DONE };

#pragma pack(push, 1)
typedef struct {
    uint32_t serial;
    char name[49], pin[13], invite_code[KD_CODE_SIZE];
    uint32_t phase, remaining, gap;
    char lucky_code[KD_CODE_SIZE], special_code[KD_CODE_SIZE];
} KdAccount;
#pragma pack(pop)
typedef struct {
    uint32_t last_serial, count;
    KdAccount accounts[KD_MAX_ACCOUNTS];
} KdStore;
typedef struct { uint32_t before, after; int cleared; } KdAssist;

extern char kd_error[256];
int kd_fail(const char *message);
int kd_encode(uint32_t serial, char *code);
int kd_decode(const char *code, uint32_t *serial);
int kd_register(KdStore *store, const char *name, const char *pin);
int kd_assist(KdAccount *account, const char *code, KdAssist *result);
int kd_load(const wchar_t *path, KdStore *store);
int kd_save(const wchar_t *path, const KdStore *store);
int kd_connect_instance(const char *address);
int kd_request_flag(const char *address, const char *lucky, const char *special, char flag[513]);
#endif
