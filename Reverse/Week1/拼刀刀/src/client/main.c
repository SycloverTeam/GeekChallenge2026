#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <objbase.h>
#include <shellapi.h>
#include <shlobj.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "kandao.h"

static KdStore store;
static wchar_t save_path[KD_PATH_SIZE];
static char address[301], received_flag[513];
static int current = -1, running = 1, ui_console;
static HANDLE ui_output;
static WORD ui_base = 7;
#define UI_RED 12
#define UI_YELLOW 14
#define UI_GREEN 10
#define UI_CYAN 11
#define UI_DIM 7

static void ui_init(void) {
    CONSOLE_SCREEN_BUFFER_INFO info;
    ui_output = GetStdHandle(STD_OUTPUT_HANDLE);
    ui_console = GetConsoleScreenBufferInfo(ui_output, &info);
    if (ui_console) ui_base = info.wAttributes;
}
static void ui_color(WORD color) {
    if (ui_console) SetConsoleTextAttribute(ui_output, (ui_base & 0xfff0) | color);
}
static void ui_reset(void) {
    if (ui_console) SetConsoleTextAttribute(ui_output, ui_base);
}
static void ui_rule(int strong) {
    ui_color(strong ? UI_RED : UI_DIM);
    puts(strong ? "============================================================" : "------------------------------------------------------------");
    ui_reset();
}
static void ui_header(const char *subtitle) {
    ui_rule(1);
    ui_color(UI_RED); printf("  拼刀刀");
    ui_color(UI_YELLOW); puts("  ·  FLAG 新人礼包");
    ui_reset(); printf("  %s\n", subtitle);
    ui_rule(1);
}
static void ui_menu_item(const char *key, const char *label) {
    printf("  ["); ui_color(UI_YELLOW); printf("%s", key);
    ui_reset(); printf("] %s\n", label);
}
static void ui_progress(uint32_t progress) {
    unsigned i;
    printf("  进度  [");
    for (i = 0; i < 30; ++i) {
        int filled = i < progress * 30 / 10000;
        ui_color(filled ? UI_RED : UI_DIM); putchar(filled ? '#' : '-');
    }
    ui_reset(); printf("] %u.%02u%%\n", (unsigned)(progress / 100), (unsigned)(progress % 100));
}
static void ui_message(const char *tag, const char *message, WORD color) {
    ui_color(color); printf("[%s] ", tag); ui_reset(); puts(message);
}
static void refresh_screen(void) {
    CONSOLE_SCREEN_BUFFER_INFO info;
    COORD origin = {0, 0};
    DWORD written, cells;
    if (!ui_console || !GetConsoleScreenBufferInfo(ui_output, &info)) return;
    cells = (DWORD)info.dwSize.X * info.dwSize.Y;
    FillConsoleOutputCharacterW(ui_output, L' ', cells, origin, &written);
    FillConsoleOutputAttribute(ui_output, ui_base, cells, origin, &written);
    SetConsoleCursorPosition(ui_output, origin);
}
static int read_line(const char *prompt, char *out, size_t capacity, int secret) {
    char line[512];
    HANDLE input = GetStdHandle(STD_INPUT_HANDLE);
    DWORD mode;
    int console = GetConsoleMode(input, &mode), c;
    size_t length;
    printf("%s", prompt); fflush(stdout);
    if (secret && console) SetConsoleMode(input, mode & ~ENABLE_ECHO_INPUT);
    if (!fgets(line, sizeof(line), stdin)) running = 0;
    if (secret && console) { SetConsoleMode(input, mode); puts(""); }
    if (!running) return 0;
    length = strcspn(line, "\r\n");
    if (length == sizeof(line) - 1 && line[length - 1] != '\n') {
        do { c = getchar(); } while (c != '\n' && c != EOF);
    }
    if (length >= capacity) { puts("输入过长，请重试。"); return 0; }
    memcpy(out, line, length); out[length] = 0;
    return 1;
}
static void show_error(void) { ui_message("提示", kd_error, UI_RED); }
static int persist(void) {
    if (kd_save(save_path, &store)) return 1;
    show_error(); running = 0;
    return 0;
}
static int connect_instance(void) {
    while (running) {
        refresh_screen();
        ui_header("活动入口 · 连接比赛实例");
        puts("  请先在比赛平台开启实例，连接成功后进入活动。\n  输入 0 退出。");
        if (!read_line("实例地址（host:port 或 nc host port）：", address, sizeof(address), 0)) continue;
        if (!strcmp(address, "0")) return 0;
        puts("正在连接……");
        if (kd_connect_instance(address)) {
            ui_message("连接成功", "欢迎进入拼刀刀活动。", UI_GREEN);
            return 1;
        }
        show_error();
        if (ui_console) {
            char pause[16];
            read_line("按回车重新连接...", pause, sizeof(pause), 0);
        }
    }
    return 0;
}
static void register_account(void) {
    char name[49], pin[13];
    if (!read_line("用户名：", name, sizeof(name), 0) || !read_line("本地 PIN（4～12 位数字）：", pin, sizeof(pin), 1)) return;
    if (!kd_register(&store, name, pin)) { show_error(); return; }
    if (persist()) {
        current = (int)store.count - 1; received_flag[0] = 0;
        ui_message("注册成功", "你的新人礼包已准备好。", UI_GREEN);
    }
}
static void login_account(void) {
    char name[49], pin[13];
    uint32_t i;
    if (!read_line("用户名：", name, sizeof(name), 0) || !read_line("本地 PIN：", pin, sizeof(pin), 1)) return;
    for (i = 0; i < store.count; ++i)
        if (!strcmp(store.accounts[i].name, name) && !strcmp(store.accounts[i].pin, pin)) {
            current = (int)i; received_flag[0] = 0;
            ui_message("登录成功", "欢迎继续领取奖励。", UI_GREEN); return;
        }
    puts("用户名或本地 PIN 不正确。");
}
static void show_status(const KdAccount *a) {
    ui_header("就差你这一刀 · 好友助力中心");
    printf("  账号  %s\n", a->name);
    ui_rule(0);
    if (a->phase == KD_CLAIM) {
        printf("  当前还差  ￥%u.%02u\n", (unsigned)(a->remaining / 100), (unsigned)(a->remaining % 100));
        ui_progress((9999 - a->remaining) * 10000 / 9999);
        puts("  好友助力可享暴击，再邀请一位试试！");
    } else if (a->phase == KD_AWARDED) {
        ui_progress(10000); puts("  FLAG 礼包已到账！请选择确认提取。");
    } else if (a->phase == KD_VERIFY) {
        ui_progress(10000 - a->gap); puts("  提取资格确认中……离到账只差一点点！");
    } else {
        ui_progress(10000);
        if (received_flag[0]) ui_message("提取成功", received_flag, UI_GREEN);
        else puts("  提取资格已确认，可以领取奖励。");
    }
    ui_rule(0);
}
static void assist_account(KdAccount *a) {
    char code[KD_CODE_SIZE];
    KdAssist result;
    uint32_t phase = a->phase;
    if (!read_line("好友邀请码：", code, sizeof(code), 0)) return;
    if (!kd_assist(a, code, &result)) { show_error(); return; }
    if (!persist()) return;
    if (result.cleared)
        ui_message("惊喜暴击", phase == KD_CLAIM ? "FLAG 礼包已到账，等待确认提取。" : "提取确认完成，奖励即将发放。", UI_GREEN);
    else if (result.before == result.after) puts("获得幸运值！再邀请一位好友试试。");
    else if (phase == KD_CLAIM)
        printf("好友帮你砍掉 ￥%u.%02u！\n", (unsigned)((result.before - result.after) / 100), (unsigned)((result.before - result.after) % 100));
    else puts("好友协助成功，确认进度提升！");
}
static void extract_reward(KdAccount *a) {
    if (a->phase == KD_AWARDED) {
        a->phase = KD_VERIFY;
        if (persist()) puts("正在确认提取资格……已完成 90%，请好友协助最后一步。");
    } else if (a->phase >= KD_READY) {
        if (!kd_request_flag(address, a->lucky_code, a->special_code, received_flag)) { show_error(); return; }
        a->phase = KD_DONE;
        ui_message("提取成功", received_flag, UI_GREEN); persist();
    } else puts("离奖励还差一点点，请继续邀请好友助力。");
}
static int configure_path(void) {
    wchar_t directory[KD_PATH_SIZE], absolute[KD_PATH_SIZE];
    DWORD length;
    int argc;
    wchar_t **args = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!args) return kd_fail("无法读取启动参数");
    if (argc == 3 && !wcscmp(args[1], L"--data-dir") && wcslen(args[2]) < KD_PATH_SIZE - 32)
        wcscpy(directory, args[2]);
    else if (argc == 1 && SUCCEEDED(SHGetFolderPathW(NULL, CSIDL_LOCAL_APPDATA, NULL, 0, directory)))
        wcscat(directory, L"\\KanYiDao");
    else { LocalFree(args); return kd_fail("支持的启动参数：--data-dir 独立存档目录"); }
    LocalFree(args);
    length = GetFullPathNameW(directory, KD_PATH_SIZE, absolute, NULL);
    if (!length || length >= KD_PATH_SIZE - 32) return kd_fail("存档路径过长或无效");
    wcscpy(directory, absolute);
    SHCreateDirectoryExW(NULL, directory, NULL);
    if (GetFileAttributesW(directory) == INVALID_FILE_ATTRIBUTES) return kd_fail("无法创建存档目录");
    wcscpy(save_path, directory);
    wcscat(save_path, L"\\save.dat");
    return 1;
}
int main(void) {
    char choice[16];
    SetConsoleOutputCP(CP_UTF8); SetConsoleCP(CP_UTF8);
    SetConsoleTitleW(L"拼刀刀 · 就差你这一刀"); ui_init();
    if (!connect_instance()) return 0;
    if (!configure_path() || !kd_load(save_path, &store)) { show_error(); return 1; }
    while (running) {
        refresh_screen();
        if (current < 0) {
            ui_header("新人专享 · 本地账号中心");
            puts("  本地模拟活动，请使用临时 PIN，勿使用真实密码。");
            ui_menu_item("1", "注册账号"); ui_menu_item("2", "登录账号");
        } else {
            show_status(&store.accounts[current]);
            ui_menu_item("1", "查看我的邀请码"); ui_menu_item("2", "输入好友邀请码");
            ui_menu_item("3", "确认提取 / 领取奖励"); ui_menu_item("4", "切换账号");
        }
        ui_menu_item("0", "退出"); ui_rule(0);
        if (!read_line("  请选择 > ", choice, sizeof(choice), 0)) continue;
        if (!strcmp(choice, "0")) break;
        if (current < 0) {
            if (!strcmp(choice, "1")) register_account();
            else if (!strcmp(choice, "2")) login_account();
            else puts("请输入菜单中的数字。");
        } else {
            KdAccount *a = &store.accounts[current];
            if (!strcmp(choice, "1")) ui_message("我的邀请码", a->invite_code, UI_CYAN);
            else if (!strcmp(choice, "2")) assist_account(a);
            else if (!strcmp(choice, "3")) extract_reward(a);
            else if (!strcmp(choice, "4")) { current = -1; received_flag[0] = 0; continue; }
            else puts("请输入菜单中的数字。");
        }
        if (running && ui_console) read_line("\n按回车继续...", choice, sizeof(choice), 0);
    }
    ui_reset(); return 0;
}
