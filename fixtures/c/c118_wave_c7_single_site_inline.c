// Wave C7 regression test:
// 1. Single-call-site C helper inlining for multi-return helpers containing loops
// 2. Debug-side-table `anchor_remap` invariance on void + value inlined calls
#include <stdint.h>
#include <stdio.h>

static uint32_t c7_dispatch_step(uint32_t *st, uint32_t *q, uint32_t cur, uint64_t *acc) {
    uint32_t kind = cur & 3u;
    if (kind == 0u) {
        uint32_t v = st[cur];
        if (v == 0u) return 255u;
        st[cur] = v - 1u;
        acc[0] += (uint64_t)v;
        return (cur + 1u) & 7u;
    }
    if (kind == 1u) {
        uint32_t head = st[8u + cur];
        uint32_t steps = 0u;
        while (head < 16u && steps < 4u) {
            acc[1] += (uint64_t)(q[head] ^ cur);
            head = q[head] & 31u;
            steps++;
        }
        st[8u + cur] = head & 15u;
        return (cur + 3u) & 7u;
    }
    uint32_t sum = 0u;
    for (uint32_t i = 0u; i < 4u; i++) {
        sum += q[(cur + i) & 15u];
    }
    st[cur] = (st[cur] + sum) & 63u;
    acc[2] += (uint64_t)sum;
    return (cur + 1u) & 7u;
}

static void c7_void_update(uint32_t *q, uint32_t idx, uint32_t val) {
    q[idx & 15u] ^= val;
}

int main(void) {
    uint32_t st[16];
    uint32_t q[16];
    uint64_t acc[3] = {0u, 0u, 0u};
    for (uint32_t i = 0u; i < 16u; i++) {
        st[i] = (i * 7u + 3u) & 15u;
        q[i] = (i * 5u + 1u) & 31u;
    }
    uint32_t cur = 0u;
    for (uint32_t it = 0u; it < 200u && cur < 8u; it++) {
        c7_void_update(q, cur + it, st[cur]);
        cur = c7_dispatch_step(st, q, cur, acc);
    }

    // Reference check (volatile call prevents inlining).
    uint32_t rst[16];
    uint32_t rq[16];
    uint64_t racc[3] = {0u, 0u, 0u};
    for (uint32_t i = 0u; i < 16u; i++) {
        rst[i] = (i * 7u + 3u) & 15u;
        rq[i] = (i * 5u + 1u) & 31u;
    }
    uint32_t (*volatile fn_step)(uint32_t *, uint32_t *, uint32_t, uint64_t *) = c7_dispatch_step;
    void (*volatile fn_void)(uint32_t *, uint32_t, uint32_t) = c7_void_update;
    uint32_t rcur = 0u;
    for (uint32_t it = 0u; it < 200u && rcur < 8u; it++) {
        fn_void(rq, rcur + it, rst[rcur]);
        rcur = fn_step(rst, rq, rcur, racc);
    }

    if (cur != rcur || acc[0] != racc[0] || acc[1] != racc[1] || acc[2] != racc[2]) {
        printf("FAIL cur=%u/%u acc=%llu/%llu\n", cur, rcur,
               (unsigned long long)acc[0], (unsigned long long)racc[0]);
        return 1;
    }
    printf("PASS %llu\n", (unsigned long long)(acc[0] ^ acc[1] ^ acc[2]));
    return 0;
}
