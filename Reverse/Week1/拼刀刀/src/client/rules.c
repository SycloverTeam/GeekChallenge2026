#include <stdio.h>
#include <string.h>
#include "kandao.h"

char kd_error[256];
int kd_fail(const char *message) {
    snprintf(kd_error, sizeof(kd_error), "%s", message);
    return 0;
}

int kd_encode(uint32_t serial, char *code) {
    if (!serial || serial > 0x7fffffffu) return kd_fail("注册序号无效");
    sprintf(code, "KD-%08X", (unsigned)(serial ^ KD_CODE_KEY));
    return 1;
}

int kd_decode(const char *code, uint32_t *serial) {
    unsigned encoded;
    if (strlen(code) != 11 || strncmp(code, "KD-", 3) ||
        strspn(code + 3, "0123456789abcdefABCDEF") != 8 || sscanf(code + 3, "%x", &encoded) != 1)
        return kd_fail("邀请码格式不正确");
    *serial = encoded ^ KD_CODE_KEY;
    return (*serial && *serial <= 0x7fffffffu) ? 1 : kd_fail("邀请码无效");
}

int kd_register(KdStore *store, const char *name, const char *pin) {
    KdAccount *account;
    uint32_t i;
    if (store->count >= KD_MAX_ACCOUNTS || store->last_serial >= 0x7fffffffu)
        return kd_fail("本地账号数量或序号已达上限");
    if (!name[0] || strlen(name) > 48) return kd_fail("用户名需要 1～48 个 UTF-8 字节");
    if (strlen(pin) < 4 || strlen(pin) > 12 || strspn(pin, "0123456789") != strlen(pin))
        return kd_fail("本地 PIN 需要 4～12 位数字");
    for (i = 0; i < store->count; ++i)
        if (!strcmp(store->accounts[i].name, name)) return kd_fail("用户名已存在，请直接登录");
    account = &store->accounts[store->count];
    memset(account, 0, sizeof(*account));
    account->serial = store->last_serial + 1;
    strcpy(account->name, name);
    strcpy(account->pin, pin);
    kd_encode(account->serial, account->invite_code);
    account->phase = KD_CLAIM;
    account->remaining = 9999;
    account->gap = 1000;
    store->last_serial = account->serial;
    ++store->count;
    return 1;
}

int kd_assist(KdAccount *account, const char *code, KdAssist *result) {
    uint32_t serial, *value;
    if (!kd_decode(code, &serial)) return 0;
    if (serial == account->serial) return kd_fail("不能给自己助力，试试邀请其他好友");
    if (account->phase != KD_CLAIM && account->phase != KD_VERIFY)
        return kd_fail("当前阶段无需助力，请确认提取");
    value = account->phase == KD_CLAIM ? &account->remaining : &account->gap;
    result->cleared = account->phase == KD_CLAIM ? serial == 6 : serial == 1000;
    result->before = *value;
    *value = result->cleared ? 0 : (*value + 1) / 2;
    result->after = *value;
    if (result->cleared) {
        if (account->phase == KD_CLAIM) {
            kd_encode(serial, account->lucky_code);
            account->phase = KD_AWARDED;
        } else {
            kd_encode(serial, account->special_code);
            account->phase = KD_READY;
        }
    }
    return 1;
}
