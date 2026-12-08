#ifndef FDIJKSTRA_VM_H
#define FDIJKSTRA_VM_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define NODE_COUNT 26u
#define MAX_EDGES 4u
#define MAX_PATH_LENGTH 64u
#define START_NODE 0u
#define GOAL_NODE 25u
#define MAX_EDGE_WEIGHT 70u

typedef struct {
    uint8_t to;
    uint32_t encoded_weight;
} EncEdge;

typedef struct {
    uint8_t from;
    uint8_t to;
    uint16_t weight;
} PathEdge;

typedef struct {
    uint8_t current;
    uint8_t exit_count;
    uint8_t exits[MAX_EDGES];
} NodeView;

typedef enum {
    VM_NEEDS_INPUT,
    VM_SUCCESS,
    VM_FAILURE,
    VM_ERROR,
} VmStatus;

typedef struct Context Context;

struct Context {
    int epfd;
    int node_fd[NODE_COUNT];
    VmStatus status;
    bool started;
    uint8_t current;
    uint8_t pending_from;
    uint8_t pending_to;
    uint8_t path_length;
    uint32_t pending_encoded_weight;
    uint32_t total_cost;
    PathEdge path[MAX_PATH_LENGTH];
    const EncEdge *active_edges;
    size_t active_edge_count;
    NodeView view;
    uint8_t plaintext[33];
    size_t plaintext_length;
    const char *message;
};

bool vm_init(Context *ctx);
VmStatus vm_start(Context *ctx, NodeView *view);
VmStatus vm_select(Context *ctx, uint8_t next, NodeView *view);
const char *vm_message(const Context *ctx);
const char *vm_plaintext(const Context *ctx);
void vm_destroy(Context *ctx);

#endif
