#ifndef FDIJKSTRA_SHA256_H
#define FDIJKSTRA_SHA256_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint8_t block[64];
    uint32_t state[8];
    uint64_t bit_length;
    size_t block_length;
} Sha256Context;

void sha256_init(Sha256Context *ctx);
void sha256_update(Sha256Context *ctx, const uint8_t *data, size_t length);
void sha256_final(Sha256Context *ctx, uint8_t digest[32]);
void sha256_digest(const uint8_t *data, size_t length, uint8_t digest[32]);

#endif
