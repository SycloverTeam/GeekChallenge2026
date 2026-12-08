#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/random.h>
#include <unistd.h>

static void fill_random(unsigned char *buf, size_t len) {
    size_t done = 0;
    while (done < len) {
        ssize_t n = getrandom(buf + done, len - done, 0);
        if (n > 0) {
            done += (size_t)n;
        } else if (errno != EINTR) {
            perror("getrandom");
            exit(1);
        }
    }
}

int main(int argc, char **argv) {
    const char *env_name = getenv("FLAG_ENV_NAME");
    if (!env_name || !env_name[0]) {
        env_name = "SYC_FLAG";
        setenv("FLAG_ENV_NAME", env_name, 1);
    }
    const char *wrap = getenv("FLAG_WRAP");
    if (!wrap) {
        setenv("FLAG_WRAP", "SYC", 1);
    }
    const char *generate = getenv("GENERATE_DYNAMIC_FLAG");
    if (!generate || !generate[0]) {
        generate = "1";
        setenv("GENERATE_DYNAMIC_FLAG", generate, 1);
    }
    const char *full = getenv("FLAG");
    const char *token = getenv(env_name);
    if ((!full || !full[0]) && (!token || !token[0]) && strcmp(generate, "1") == 0) {
        unsigned char rnd[16];
        char hex[33];
        fill_random(rnd, sizeof(rnd));
        for (size_t i = 0; i < sizeof(rnd); ++i) {
            snprintf(hex + i * 2, 3, "%02x", rnd[i]);
        }
        setenv(env_name, hex, 1);
    }
    char **next_argv = calloc((size_t)argc + 2, sizeof(char *));
    if (!next_argv) {
        perror("calloc");
        return 1;
    }
    next_argv[0] = "/server";
    for (int i = 1; i < argc; ++i) {
        next_argv[i] = argv[i];
    }
    execv("/server", next_argv);
    perror("execv");
    return 1;
}
