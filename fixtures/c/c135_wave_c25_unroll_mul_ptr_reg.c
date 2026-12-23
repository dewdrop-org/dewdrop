#include <stdint.h>

/* Exercises unrolled 0*x, 1*x, 2*x, 4*x, 6*x algebraic folding + RV64 pow2 mul->slli */
static uint64_t bloom_like_hash(const uint64_t *keys, uint64_t *bits, int n) {
    uint64_t acc = 0;
    for (int i = 0; i < n; i++) {
        uint64_t h1 = keys[i] ^ (keys[i] >> 30);
        uint64_t h2 = (keys[i] * 0x9e3779b97f4a7c15ULL) | 1ULL;
        for (int k = 0; k < 7; k++) {
            uint64_t pos = (h1 + (uint64_t)k * h2) & 1023ULL;
            bits[pos >> 6] |= (1ULL << (pos & 63ULL));
            acc ^= pos;
        }
        /* Also test 32-bit pow2 / zero / one / two identities */
        uint32_t v = (uint32_t)h1;
        uint32_t s = 0u * v + 1u * v + 2u * v + 4u * v + 8u * v + (0u & v);
        acc += (uint64_t)s;
    }
    return acc;
}

/* Exercises nested-loop C99 pointer base register allocation priority */
static uint32_t nested_ptr_walk(const uint32_t *adj, uint32_t *mark, int n) {
    uint32_t outer_cnt = 0;
    for (int s = 0; s < n; s++) {
        if (mark[s] != 0u) continue;
        uint32_t cur = (uint32_t)s;
        for (int step = 0; step < 8; step++) {
            uint32_t nxt = adj[cur * 3u + (uint32_t)(step & 1)];
            if (mark[nxt] == 0u) {
                mark[nxt] = (uint32_t)(step + 1);
                cur = nxt;
            }
        }
        outer_cnt++;
    }
    return outer_cnt;
}

int main(void) {
    uint64_t keys[16];
    uint64_t bits[16];
    for (int i = 0; i < 16; i++) {
        keys[i] = 0x123456789abcdef0ULL + (uint64_t)i * 0x1111111111111111ULL;
        bits[i] = 0ULL;
    }
    uint64_t got = bloom_like_hash(keys, bits, 16);
    uint64_t exp = 0;
    uint64_t ebits[16];
    for (int i = 0; i < 16; i++) ebits[i] = 0ULL;
    for (int i = 0; i < 16; i++) {
        uint64_t h1 = keys[i] ^ (keys[i] >> 30);
        uint64_t h2 = (keys[i] * 0x9e3779b97f4a7c15ULL) | 1ULL;
        uint64_t cur = h1;
        for (int k = 0; k < 7; k++) {
            uint64_t pos = cur & 1023ULL;
            ebits[pos >> 6] |= (1ULL << (pos & 63ULL));
            exp ^= pos;
            cur += h2;
        }
        uint32_t v = (uint32_t)h1;
        exp += (uint64_t)(v * 15u);
    }
    if (got != exp) return 1;
    for (int i = 0; i < 16; i++) if (bits[i] != ebits[i]) return 2;

    uint32_t adj[96];
    uint32_t mark[32];
    for (int i = 0; i < 32; i++) {
        mark[i] = 0u;
        adj[i * 3 + 0] = (uint32_t)((i * 7 + 3) & 31);
        adj[i * 3 + 1] = (uint32_t)((i * 11 + 5) & 31);
        adj[i * 3 + 2] = (uint32_t)((i * 13 + 1) & 31);
    }
    uint32_t oc = nested_ptr_walk(adj, mark, 32);
    if (oc == 0u) return 3;
    return 0;
}
