#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <pthread.h>
#include <semaphore.h>
#include <signal.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/random.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

static const char STANDARD[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
static const int MAX_LINE = 4096;
static const int MAX_CONNECTIONS = 64;
static const int CLIENT_TIMEOUT = 30;
static const int MAX_QUERIES = 3;
static const char LIMIT_MESSAGE[] = "The starry sky will not answer you endlessly.\n";
static sem_t slots;
static char *g_flag;

static void die(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fputc('\n', stderr);
    exit(1);
}

static void fill_random(unsigned char *buf, size_t len) {
    size_t done = 0;
    while (done < len) {
        ssize_t n = getrandom(buf + done, len - done, 0);
        if (n > 0) {
            done += (size_t)n;
            continue;
        }
        if (errno == EINTR) {
            continue;
        }
        die("getrandom failed");
    }
}

static void shuffle_table(char out[65]) {
    memcpy(out, STANDARD, 64);
    out[64] = '\0';
    for (int i = 63; i > 0; --i) {
        unsigned char b[4];
        fill_random(b, sizeof(b));
        uint32_t r = ((uint32_t)b[0] << 24) | ((uint32_t)b[1] << 16) | ((uint32_t)b[2] << 8) | b[3];
        int j = (int)(r % (uint32_t)(i + 1));
        char tmp = out[i];
        out[i] = out[j];
        out[j] = tmp;
    }
}

static char *custom_b64encode(const unsigned char *data, size_t len, const char table[65]) {
    size_t out_len = ((len + 2) / 3) * 4;
    char *out = malloc(out_len + 1);
    if (!out) {
        return NULL;
    }
    size_t ip = 0;
    size_t op = 0;
    while (ip < len) {
        uint32_t a = data[ip++];
        bool have_b = ip < len;
        uint32_t b = have_b ? data[ip++] : 0;
        bool have_c = ip < len;
        uint32_t c = have_c ? data[ip++] : 0;
        uint32_t triple = (a << 16) | (b << 8) | c;
        out[op++] = table[(triple >> 18) & 0x3f];
        out[op++] = table[(triple >> 12) & 0x3f];
        out[op++] = have_b ? table[(triple >> 6) & 0x3f] : '=';
        out[op++] = have_c ? table[triple & 0x3f] : '=';
    }
    out[op] = '\0';
    return out;
}

static int send_all(int fd, const char *buf, size_t len) {
    size_t sent = 0;
    while (sent < len) {
        ssize_t n = send(fd, buf + sent, len - sent, MSG_NOSIGNAL);
        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }
            return -1;
        }
        if (n == 0) {
            return -1;
        }
        sent += (size_t)n;
    }
    return 0;
}

static int send_fmt(int fd, const char *fmt, const char *value) {
    size_t need = (size_t)snprintf(NULL, 0, fmt, value) + 1;
    char *buf = malloc(need);
    if (!buf) {
        return -1;
    }
    snprintf(buf, need, fmt, value);
    int rc = send_all(fd, buf, strlen(buf));
    free(buf);
    return rc;
}

static ssize_t read_line(int fd, unsigned char *buf, size_t cap, bool *too_long) {
    size_t n = 0;
    *too_long = false;
    while (1) {
        unsigned char c;
        ssize_t r = recv(fd, &c, 1, 0);
        if (r == 0) {
            return n == 0 ? 0 : (ssize_t)n;
        }
        if (r < 0) {
            if (errno == EINTR) {
                continue;
            }
            return -1;
        }
        if (c == '\n') {
            return (ssize_t)n;
        }
        if (n < cap) {
            buf[n++] = c;
        } else {
            *too_long = true;
            return (ssize_t)n;
        }
    }
}

static void *handle_client(void *arg) {
    int fd = *(int *)arg;
    free(arg);
    struct timeval tv;
    tv.tv_sec = CLIENT_TIMEOUT;
    tv.tv_usec = 0;
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    char table[65];
    shuffle_table(table);
    char *encoded_flag = custom_b64encode((const unsigned char *)g_flag, strlen(g_flag), table);
    if (!encoded_flag) {
        close(fd);
        sem_post(&slots);
        return NULL;
    }
    if (send_fmt(fd, "flag: %s\n", encoded_flag) == 0) {
        const char *prompt = "Send text to encode (empty line to quit):\n";
        send_all(fd, prompt, strlen(prompt));
    }
    free(encoded_flag);
    int queries = 0;
    while (queries < MAX_QUERIES) {
        unsigned char line[MAX_LINE + 1];
        bool too_long = false;
        ssize_t n = read_line(fd, line, MAX_LINE, &too_long);
        if (n <= 0) {
            break;
        }
        if (n > 0 && line[n - 1] == '\r') {
            --n;
        }
        if (too_long) {
            const char *msg = "error: input too long\n";
            send_all(fd, msg, strlen(msg));
            break;
        }
        if (n == 0) {
            break;
        }
        char *encoded = custom_b64encode(line, (size_t)n, table);
        if (!encoded) {
            break;
        }
        if (send_fmt(fd, "%s\n", encoded) != 0) {
            free(encoded);
            break;
        }
        free(encoded);
        ++queries;
    }
    if (queries >= MAX_QUERIES) {
        send_all(fd, LIMIT_MESSAGE, strlen(LIMIT_MESSAGE));
    }
    close(fd);
    sem_post(&slots);
    return NULL;
}

static char *load_flag(void) {
    const char *full = getenv("FLAG");
    if (full && full[0]) {
        return strdup(full);
    }
    const char *env_name = getenv("FLAG_ENV_NAME");
    if (!env_name || !env_name[0]) {
        env_name = "SYC_FLAG";
    }
    const char *token = getenv(env_name);
    if (!token || !token[0]) {
        die("FLAG or %s environment variable is required", env_name);
    }
    const char *wrap = getenv("FLAG_WRAP");
    if (!wrap) {
        wrap = "SYC";
    }
    size_t wrap_len = strlen(wrap);
    size_t token_len = strlen(token);
    if (token_len > wrap_len + 2 && strncmp(token, wrap, wrap_len) == 0 && token[wrap_len] == '{' && token[token_len - 1] == '}') {
        return strdup(token);
    }
    size_t need = wrap_len + token_len + 3;
    char *flag = malloc(need);
    if (!flag) {
        die("malloc failed");
    }
    snprintf(flag, need, "%s{%s}", wrap, token);
    return flag;
}

int main(int argc, char **argv) {
    const char *host = getenv("HOST");
    const char *port_s = getenv("PORT");
    int port = port_s && port_s[0] ? atoi(port_s) : 12345;
    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--host") == 0 && i + 1 < argc) {
            host = argv[++i];
        } else if (strcmp(argv[i], "--port") == 0 && i + 1 < argc) {
            port = atoi(argv[++i]);
        }
    }
    if (!host || !host[0]) {
        host = "0.0.0.0";
    }
    signal(SIGPIPE, SIG_IGN);
    g_flag = load_flag();
    if (strchr(g_flag, '\n') || strchr(g_flag, '\r')) {
        die("FLAG must be a single line");
    }
    int server = socket(AF_INET, SOCK_STREAM, 0);
    if (server < 0) {
        die("socket failed");
    }
    int opt = 1;
    setsockopt(server, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons((uint16_t)port);
    if (inet_pton(AF_INET, host, &addr.sin_addr) != 1) {
        die("bad host");
    }
    if (bind(server, (struct sockaddr *)&addr, sizeof(addr)) != 0) {
        die("bind failed");
    }
    if (listen(server, 64) != 0) {
        die("listen failed");
    }
    if (sem_init(&slots, 0, MAX_CONNECTIONS) != 0) {
        die("sem_init failed");
    }
    printf("Listening on %s:%d\n", host, port);
    fflush(stdout);
    while (1) {
        int client = accept(server, NULL, NULL);
        if (client < 0) {
            if (errno == EINTR) {
                continue;
            }
            break;
        }
        if (sem_trywait(&slots) != 0) {
            close(client);
            continue;
        }
        int *arg = malloc(sizeof(*arg));
        if (!arg) {
            close(client);
            sem_post(&slots);
            continue;
        }
        *arg = client;
        pthread_t tid;
        if (pthread_create(&tid, NULL, handle_client, arg) != 0) {
            close(client);
            free(arg);
            sem_post(&slots);
            continue;
        }
        pthread_detach(tid);
    }
    close(server);
    return 0;
}
