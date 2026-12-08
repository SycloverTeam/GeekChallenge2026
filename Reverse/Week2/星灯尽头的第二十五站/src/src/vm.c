#define _GNU_SOURCE

#include "vm.h"

#include "sha256.h"

#include <ctype.h>
#include <errno.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/epoll.h>
#include <sys/eventfd.h>
#include <unistd.h>

typedef void (*NodeHandler)(Context *, uint64_t);

static void enter_node(
    Context *ctx,
    uint32_t node,
    uint64_t incoming,
    const EncEdge *edges,
    size_t edge_count
);
static void dead_node(Context *ctx, uint32_t node, uint64_t incoming);
static void finish_node(Context *ctx, uint32_t node, uint64_t incoming);

#include "secret_data.inc"
#include "node_handlers.inc"

static void set_failure(Context *ctx, VmStatus status, const char *message) {
    ctx->status = status;
    ctx->message = message;
    ctx->active_edges = NULL;
    ctx->active_edge_count = 0u;
}

static bool write_event(int fd, uint64_t value) {
    for (;;) {
        ssize_t written = write(fd, &value, sizeof(value));
        if (written == (ssize_t)sizeof(value))
            return true;
        if (written < 0 && errno == EINTR)
            continue;
        return false;
    }
}

static bool read_event(int fd, uint64_t *value) {
    for (;;) {
        ssize_t received = read(fd, value, sizeof(*value));
        if (received == (ssize_t)sizeof(*value))
            return true;
        if (received < 0 && errno == EINTR)
            continue;
        return false;
    }
}

static uint32_t ror32(uint32_t value, uint32_t shift) {
    shift &= 31u;
    if (shift == 0u)
        return value;
    return (value >> shift) | (value << (32u - shift));
}

static uint32_t rol32(uint32_t value, uint32_t shift) {
    shift &= 31u;
    if (shift == 0u)
        return value;
    return (value << shift) | (value >> (32u - shift));
}

__attribute__((noinline))
static uint32_t decode_weight(uint32_t from, uint32_t to, uint32_t encoded) {
    uint32_t rotation = ((from * 5u) ^ (to * 3u) ^ 7u) & 31u;
    uint32_t salt = SALTS[(from + to) & 15u];
    uint32_t value = ror32(encoded, rotation);
    value += salt;
    value ^= NODE_KEYS[from];
    return value;
}

static bool record_arrival(Context *ctx, uint32_t node, uint64_t incoming) {
    if (node == START_NODE && !ctx->started) {
        if (incoming != 1u || ctx->path_length != 0u)
            return false;
        ctx->started = true;
        ctx->current = START_NODE;
        return true;
    }

    if (!ctx->started || ctx->pending_to != node || incoming != 1u)
        return false;
    if (ctx->path_length >= MAX_PATH_LENGTH)
        return false;

    uint32_t weight = decode_weight(
        ctx->pending_from,
        ctx->pending_to,
        ctx->pending_encoded_weight
    );
    if (weight == 0u || weight > MAX_EDGE_WEIGHT)
        return false;

    PathEdge *edge = &ctx->path[ctx->path_length++];
    edge->from = ctx->pending_from;
    edge->to = (uint8_t)node;
    edge->weight = (uint16_t)weight;
    ctx->total_cost += weight;
    ctx->current = (uint8_t)node;
    ctx->pending_from = UINT8_MAX;
    ctx->pending_to = UINT8_MAX;
    ctx->pending_encoded_weight = 0u;
    return true;
}

static void enter_node(
    Context *ctx,
    uint32_t node,
    uint64_t incoming,
    const EncEdge *edges,
    size_t edge_count
) {
    if (node >= NODE_COUNT || edge_count == 0u || edge_count > MAX_EDGES) {
        set_failure(ctx, VM_ERROR, "corrupted node");
        return;
    }
    if (!record_arrival(ctx, node, incoming)) {
        set_failure(ctx, VM_ERROR, "invalid transition");
        return;
    }

    ctx->active_edges = edges;
    ctx->active_edge_count = edge_count;
    ctx->view.current = (uint8_t)node;
    ctx->view.exit_count = (uint8_t)edge_count;
    memset(ctx->view.exits, 0, sizeof(ctx->view.exits));
    for (size_t i = 0; i < edge_count; ++i)
        ctx->view.exits[i] = edges[i].to;
    ctx->status = VM_NEEDS_INPUT;
    ctx->message = "choose an exit";
}

static void dead_node(Context *ctx, uint32_t node, uint64_t incoming) {
    if (!record_arrival(ctx, node, incoming)) {
        set_failure(ctx, VM_ERROR, "invalid transition");
        return;
    }
    set_failure(ctx, VM_FAILURE, "There is no way forward.");
}

static bool valid_plaintext(const uint8_t *plain, size_t length) {
    static const uint8_t prefix_mask[4] = {
        0xa7u, 0x31u, 0xd2u, 0x4cu,
    };
    static const uint8_t encoded_prefix[4] = {
        0xf4u, 0x68u, 0x91u, 0x37u,
    };

    if (length < 5u || length > 32u)
        return false;
    for (size_t i = 0; i < 4u; ++i) {
        if ((plain[i] ^ prefix_mask[i]) != encoded_prefix[i])
            return false;
    }
    if (plain[length - 1u] != (uint8_t)'}')
        return false;
    for (size_t i = 0; i < length; ++i) {
        if (!isprint((unsigned char)plain[i]))
            return false;
    }
    return true;
}

static void finish_node(Context *ctx, uint32_t node, uint64_t incoming) {
    if (!record_arrival(ctx, node, incoming)) {
        set_failure(ctx, VM_ERROR, "invalid final transition");
        return;
    }

    uint32_t distance_check = rol32(
        ctx->total_cost ^ DISTANCE_KEY,
        ctx->path_length
    ) + DISTANCE_SALT;
    if (distance_check != ENCODED_SHORTEST_DISTANCE) {
        set_failure(ctx, VM_FAILURE, "The route is too heavy.");
        return;
    }

    uint8_t serialized[9u + MAX_PATH_LENGTH * 4u];
    size_t length = 0u;
    serialized[length++] = (uint8_t)'F';
    serialized[length++] = (uint8_t)'D';
    serialized[length++] = (uint8_t)'G';
    serialized[length++] = (uint8_t)'2';
    serialized[length++] = ctx->path_length;

    for (size_t i = 0; i < ctx->path_length; ++i) {
        const PathEdge *edge = &ctx->path[i];
        serialized[length++] = edge->from;
        serialized[length++] = edge->to;
        serialized[length++] = (uint8_t)(edge->weight & 0xffu);
        serialized[length++] = (uint8_t)(edge->weight >> 8u);
    }
    serialized[length++] = (uint8_t)(ctx->total_cost & 0xffu);
    serialized[length++] = (uint8_t)((ctx->total_cost >> 8u) & 0xffu);
    serialized[length++] = (uint8_t)((ctx->total_cost >> 16u) & 0xffu);
    serialized[length++] = (uint8_t)(ctx->total_cost >> 24u);

    uint8_t digest[32];
    sha256_digest(serialized, length, digest);
    for (size_t i = 0; i < FLAG_LENGTH; ++i)
        ctx->plaintext[i] = FLAG_CIPHERTEXT[i] ^ digest[i];
    ctx->plaintext[FLAG_LENGTH] = 0u;
    ctx->plaintext_length = FLAG_LENGTH;
    memset(digest, 0, sizeof(digest));
    memset(serialized, 0, sizeof(serialized));

    if (!valid_plaintext(ctx->plaintext, ctx->plaintext_length)) {
        memset(ctx->plaintext, 0, sizeof(ctx->plaintext));
        ctx->plaintext_length = 0u;
        set_failure(ctx, VM_FAILURE, "The exit rejects your route.");
        return;
    }

    ctx->status = VM_SUCCESS;
    ctx->message = "The lightest route opens the exit.";
    ctx->active_edges = NULL;
    ctx->active_edge_count = 0u;
}

static VmStatus dispatch(Context *ctx, NodeView *view) {
    struct epoll_event event;
    int count;
    do {
        count = epoll_wait(ctx->epfd, &event, 1, -1);
    } while (count < 0 && errno == EINTR);

    if (count != 1) {
        set_failure(ctx, VM_ERROR, "epoll dispatch failed");
        return ctx->status;
    }

    uint32_t node = event.data.u32;
    if (node >= NODE_COUNT) {
        set_failure(ctx, VM_ERROR, "invalid event id");
        return ctx->status;
    }

    uint64_t incoming;
    if (!read_event(ctx->node_fd[node], &incoming)) {
        set_failure(ctx, VM_ERROR, "event read failed");
        return ctx->status;
    }

    HANDLERS[node](ctx, incoming);
    if (ctx->status == VM_NEEDS_INPUT && view != NULL)
        *view = ctx->view;
    return ctx->status;
}

bool vm_init(Context *ctx) {
    memset(ctx, 0, sizeof(*ctx));
    ctx->epfd = -1;
    ctx->pending_from = UINT8_MAX;
    ctx->pending_to = UINT8_MAX;
    for (size_t i = 0; i < NODE_COUNT; ++i)
        ctx->node_fd[i] = -1;

    ctx->epfd = epoll_create1(EPOLL_CLOEXEC);
    if (ctx->epfd < 0)
        return false;

    for (uint32_t node = 0; node < NODE_COUNT; ++node) {
        int fd = eventfd(0u, EFD_NONBLOCK | EFD_CLOEXEC);
        if (fd < 0) {
            vm_destroy(ctx);
            return false;
        }
        ctx->node_fd[node] = fd;

        struct epoll_event event;
        memset(&event, 0, sizeof(event));
        event.events = EPOLLIN;
        event.data.u32 = node;
        if (epoll_ctl(ctx->epfd, EPOLL_CTL_ADD, fd, &event) != 0) {
            vm_destroy(ctx);
            return false;
        }
    }

    ctx->status = VM_NEEDS_INPUT;
    ctx->message = "ready";
    return true;
}

VmStatus vm_start(Context *ctx, NodeView *view) {
    if (ctx == NULL || ctx->epfd < 0 || ctx->started) {
        if (ctx != NULL)
            set_failure(ctx, VM_ERROR, "invalid start state");
        return VM_ERROR;
    }
    if (!write_event(ctx->node_fd[START_NODE], 1u)) {
        set_failure(ctx, VM_ERROR, "failed to start vm");
        return ctx->status;
    }
    return dispatch(ctx, view);
}

VmStatus vm_select(Context *ctx, uint8_t next, NodeView *view) {
    if (ctx == NULL || ctx->status != VM_NEEDS_INPUT || ctx->active_edges == NULL) {
        if (ctx != NULL)
            set_failure(ctx, VM_ERROR, "vm is not waiting for input");
        return VM_ERROR;
    }

    const EncEdge *selected = NULL;
    for (size_t i = 0; i < ctx->active_edge_count; ++i) {
        if (ctx->active_edges[i].to == next) {
            selected = &ctx->active_edges[i];
            break;
        }
    }
    if (selected == NULL) {
        set_failure(ctx, VM_FAILURE, "There is no such edge.");
        return ctx->status;
    }

    ctx->pending_from = ctx->current;
    ctx->pending_to = next;
    ctx->pending_encoded_weight = selected->encoded_weight;
    ctx->active_edges = NULL;
    ctx->active_edge_count = 0u;
    if (!write_event(ctx->node_fd[next], 1u)) {
        set_failure(ctx, VM_ERROR, "event write failed");
        return ctx->status;
    }
    return dispatch(ctx, view);
}

const char *vm_message(const Context *ctx) {
    return ctx != NULL && ctx->message != NULL ? ctx->message : "vm error";
}

const char *vm_plaintext(const Context *ctx) {
    if (ctx == NULL || ctx->status != VM_SUCCESS)
        return "";
    return (const char *)ctx->plaintext;
}

void vm_destroy(Context *ctx) {
    if (ctx == NULL)
        return;
    for (size_t i = 0; i < NODE_COUNT; ++i) {
        if (ctx->node_fd[i] >= 0) {
            close(ctx->node_fd[i]);
            ctx->node_fd[i] = -1;
        }
    }
    if (ctx->epfd >= 0) {
        close(ctx->epfd);
        ctx->epfd = -1;
    }
    memset(ctx->plaintext, 0, sizeof(ctx->plaintext));
    ctx->plaintext_length = 0u;
}
