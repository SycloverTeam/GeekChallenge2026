#include "vm.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

static bool read_choice(uint8_t *choice) {
    char line[64];
    if (fgets(line, sizeof(line), stdin) == NULL)
        return false;

    errno = 0;
    char *end = NULL;
    unsigned long value = strtoul(line, &end, 10);
    if (errno != 0 || end == line || value >= NODE_COUNT)
        return false;
    while (*end == ' ' || *end == '\t')
        ++end;
    if (*end != '\n' && *end != '\0')
        return false;

    *choice = (uint8_t)value;
    return true;
}

static void print_view(const NodeView *view) {
    printf("\ncurrent node: %u\n", (unsigned)view->current);
    printf("exits:");
    for (size_t i = 0; i < view->exit_count; ++i)
        printf(" %u", (unsigned)view->exits[i]);
    printf("\nnext> ");
    fflush(stdout);
}

int main(void) {
    Context ctx;
    if (!vm_init(&ctx)) {
        fputs("failed to initialize fd maze\n", stderr);
        return 1;
    }

    puts("fdijkstra");
    NodeView view;
    VmStatus status = vm_start(&ctx, &view);

    while (status == VM_NEEDS_INPUT) {
        print_view(&view);
        uint8_t next;
        if (!read_choice(&next)) {
            puts("invalid input");
            vm_destroy(&ctx);
            return 0;
        }
        status = vm_select(&ctx, next, &view);
    }

    if (status == VM_SUCCESS) {
        puts(vm_message(&ctx));
        puts(vm_plaintext(&ctx));
    } else if (status == VM_FAILURE || status == VM_ERROR) {
        puts(vm_message(&ctx));
    }

    vm_destroy(&ctx);
    return status == VM_ERROR ? 1 : 0;
}
