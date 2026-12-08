#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "kandao.h"

static int endpoint(const char *address, char host[254], char port[6]) {
    char input[301], first[301], extra[301], *colon;
    int count;
    size_t length;
    if (strlen(address) > 300) return kd_fail("实例地址过长");
    strcpy(input, address);
    if (sscanf(input, "%300s", first) != 1) return kd_fail("请先设置比赛实例地址");
    if (strcmp(first, "nc") == 0 || strcmp(first, "ncat") == 0) {
        count = sscanf(input, "%300s %253s %5s %300s", first, host, port, extra);
        if (count != 3) return kd_fail("请填写 nc 域名 端口，或 域名:端口");
    } else {
        if (sscanf(input, "%300s %300s", first, extra) != 1) return kd_fail("地址中存在多余内容");
        colon = strrchr(first, ':');
        if (!colon || strlen(colon + 1) > 5) return kd_fail("请填写 域名:端口，例如 127.0.0.1:8888");
        strcpy(port, colon + 1);
        *colon = 0;
        length = strlen(first);
        if (length >= 2 && first[0] == '[' && first[length - 1] == ']') {
            first[length - 1] = 0;
            memmove(first, first + 1, length - 1);
        }
        if (strlen(first) > 253) return kd_fail("服务器域名过长");
        strcpy(host, first);
    }
    if (!host[0] || !port[0] || strspn(port, "0123456789") != strlen(port) || atoi(port) < 1 || atoi(port) > 65535)
        return kd_fail("服务器地址或端口无效");
    return 1;
}

static void whitespace(const char **p) {
    while (**p == ' ' || **p == '\r' || **p == '\t' || **p == '\n') ++*p;
}

static int expect(const char **p, char wanted) {
    whitespace(p);
    if (**p != wanted) return 0;
    ++*p;
    return 1;
}

static int hex(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static int json_string(const char **p, char *out, size_t capacity) {
    size_t used = 0;
    if (!expect(p, '"')) return 0;
    while (**p && **p != '"') {
        unsigned char c = (unsigned char)*(*p)++;
        if (c < 32 || c > 126) return 0;
        if (c == '\\') {
            c = (unsigned char)*(*p)++;
            if (c == 'u') {
                unsigned value = 0, i;
                for (i = 0; i < 4; ++i) {
                    int n = hex(**p);
                    if (n < 0) return 0;
                    ++*p;
                    value = value * 16 + (unsigned)n;
                }
                if (value < 32 || value > 126) return 0;
                c = (unsigned char)value;
            } else if (c != '"' && c != '\\' && c != '/') return 0;
        }
        if (used + 1 >= capacity) return 0;
        out[used++] = (char)c;
    }
    if (**p != '"') return 0;
    ++*p;
    out[used] = 0;
    return 1;
}

static int parse_response(const char *text, char flag[513], int probe) {
    const char *p = text;
    char key[32], value[513], error[64] = "";
    unsigned seen = 0;
    int ok = -1;
    if (!expect(&p, '{')) return kd_fail("服务端响应格式异常");
    for (;;) {
        unsigned bit;
        if (!json_string(&p, key, sizeof(key)) || !expect(&p, ':')) return kd_fail("服务端响应格式异常");
        whitespace(&p);
        if (strcmp(key, "ok") == 0) {
            bit = 1;
            if (strncmp(p, "true", 4) == 0) { ok = 1; p += 4; }
            else if (strncmp(p, "false", 5) == 0) { ok = 0; p += 5; }
            else return kd_fail("服务端响应状态异常");
        } else {
            if (!json_string(&p, value, sizeof(value))) return kd_fail("服务端响应文本异常");
            if (strcmp(key, "flag") == 0) { bit = 2; strcpy(flag, value); }
            else if (strcmp(key, "error") == 0 && strlen(value) < sizeof(error)) { bit = 4; strcpy(error, value); }
            else return kd_fail("服务端响应字段异常");
        }
        if (seen & bit) return kd_fail("服务端响应字段重复");
        seen |= bit;
        whitespace(&p);
        if (*p == '}') { ++p; break; }
        if (!expect(&p, ',')) return kd_fail("服务端响应格式异常");
    }
    whitespace(&p);
    if (*p) return kd_fail("服务端响应尾部异常");
    if (probe && ok == 1 && seen == 1) return 1;
    if (!probe && ok == 1 && (seen & 2) && flag[0]) return 1;
    if (ok == 0 && strcmp(error, "NOT_ELIGIBLE") == 0) return kd_fail("提取资格校验未通过，请检查两个阶段的助力凭证");
    return kd_fail(probe ? "实例响应不匹配，请检查地址和服务端版本" : "邀请码无效或服务端协议不匹配");
}

static int exchange(const char *address, const char *request, char flag[513], int probe) {
    char host[254], port[6], response[4097];
    WSADATA data;
    struct addrinfo hints = {0}, *addresses = NULL, *a;
    SOCKET connection = INVALID_SOCKET;
    DWORD started, timeout;
    size_t size, sent = 0, used = 0;
    int result = 0;
    flag[0] = 0;
    if (!endpoint(address, host, port)) return 0;
    if (WSAStartup(MAKEWORD(2, 2), &data)) return kd_fail("网络服务启动失败");
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    if (getaddrinfo(host, port, &hints, &addresses)) {
        WSACleanup();
        return kd_fail("无法解析服务器地址，请检查域名");
    }
    started = GetTickCount();
    for (a = addresses; a; a = a->ai_next) {
        SOCKET candidate;
        u_long nonblock = 1;
        int connected;
        DWORD elapsed = GetTickCount() - started;
        if (elapsed >= 5000) break;
        candidate = socket(a->ai_family, a->ai_socktype, a->ai_protocol);
        if (candidate == INVALID_SOCKET) continue;
        ioctlsocket(candidate, FIONBIO, &nonblock);
        connected = connect(candidate, a->ai_addr, (int)a->ai_addrlen) == 0;
        if (!connected && WSAGetLastError() == WSAEWOULDBLOCK) {
            fd_set writes, errors;
            struct timeval wait;
            DWORD available = 5000 - elapsed;
            FD_ZERO(&writes); FD_ZERO(&errors);
            FD_SET(candidate, &writes); FD_SET(candidate, &errors);
            wait.tv_sec = available / 1000;
            wait.tv_usec = (available % 1000) * 1000;
            if (select(0, NULL, &writes, &errors, &wait) > 0) {
                int error = 0, length = sizeof(error);
                connected = getsockopt(candidate, SOL_SOCKET, SO_ERROR, (char *)&error, &length) == 0 && error == 0;
            }
        }
        if (connected) {
            nonblock = 0;
            ioctlsocket(candidate, FIONBIO, &nonblock);
            connection = candidate;
            break;
        }
        closesocket(candidate);
    }
    freeaddrinfo(addresses);
    if (connection == INVALID_SOCKET) {
        WSACleanup();
        return kd_fail("连接失败，请确认实例已开启，地址和端口正确");
    }
    timeout = 10000;
    setsockopt(connection, SOL_SOCKET, SO_SNDTIMEO, (const char *)&timeout, sizeof(timeout));
    setsockopt(connection, SOL_SOCKET, SO_RCVTIMEO, (const char *)&timeout, sizeof(timeout));
    size = strlen(request);
    while (sent < size) {
        int n = send(connection, request + sent, (int)(size - sent), 0);
        if (n <= 0) { kd_fail("请求发送失败，请重试"); goto finished; }
        sent += (size_t)n;
    }
    started = GetTickCount();
    while (used < sizeof(response) - 1) {
        int n;
        char *newline;
        DWORD elapsed = GetTickCount() - started;
        if (elapsed >= 10000) { kd_fail("服务端响应超时，请重试"); goto finished; }
        timeout = 10000 - elapsed;
        setsockopt(connection, SOL_SOCKET, SO_RCVTIMEO, (const char *)&timeout, sizeof(timeout));
        n = recv(connection, response + used, (int)(sizeof(response) - 1 - used), 0);
        if (n <= 0) { kd_fail("服务端未返回完整结果，请重试"); goto finished; }
        if (memchr(response + used, 0, (size_t)n)) { kd_fail("服务端响应包含无效字符"); goto finished; }
        used += (size_t)n;
        response[used] = 0;
        newline = strchr(response, '\n');
        if (newline) {
            *newline = 0;
            result = parse_response(response, flag, probe);
            goto finished;
        }
    }
    kd_fail("服务端响应过长");
finished:
    closesocket(connection);
    WSACleanup();
    return result;
}

int kd_connect_instance(const char *address) {
    char unused[513];
    return exchange(address, "{\"op\":\"ping\"}\n", unused, 1);
}

int kd_request_flag(const char *address, const char *lucky, const char *special, char flag[513]) {
    char first[KD_CODE_SIZE], second[KD_CODE_SIZE], request[256];
    uint32_t identity;
    flag[0] = 0;
    if (!kd_decode(lucky, &identity) || !kd_encode(identity, first) ||
        !kd_decode(special, &identity) || !kd_encode(identity, second)) return 0;
    sprintf(request, "{\"op\":\"redeem\",\"lucky_code\":\"%s\",\"special_code\":\"%s\"}\n", first, second);
    return exchange(address, request, flag, 0);
}
