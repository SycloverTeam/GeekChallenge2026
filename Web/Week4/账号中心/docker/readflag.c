#include <stdio.h>
#include <unistd.h>

/* 唯一能读 /flag 的入口：setuid root */
int main(void)
{
    if (setgid(0) != 0 || setuid(0) != 0) {
        return 1;
    }
    FILE *fp = fopen("/flag", "r");
    if (fp == NULL) {
        perror("flag");
        return 1;
    }
    char buf[512];
    while (fgets(buf, sizeof(buf), fp) != NULL) {
        fputs(buf, stdout);
    }
    fclose(fp);
    return 0;
}
