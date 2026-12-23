#include <stdint.h>
#include <stdio.h>

static inline int test_clamp(int i, int n) {
    return i < 0 ? 0 : (i >= n ? n - 1 : i);
}

static inline uint8_t test_hex_val(uint8_t c) {
    if (c >= '0' && c <= '9') return (uint8_t)(c - '0');
    if (c >= 'a' && c <= 'f') return (uint8_t)(c - 'a' + 10);
    if (c >= 'A' && c <= 'F') return (uint8_t)(c - 'A' + 10);
    return 0;
}

typedef struct {
    double x, y, z, vx, vy, vz, mass;
} Body7;

static double step_bodies(Body7 *b, int n) {
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            double dx = b[i].x - b[j].x;
            double dy = b[i].y - b[j].y;
            double dz = b[i].z - b[j].z;
            double m = b[j].mass * 0.01;
            b[i].vx -= dx * m;
            b[i].vy -= dy * m;
            b[i].vz -= dz * m;
            b[j].vx += dx * b[i].mass * 0.01;
            b[j].vy += dy * b[i].mass * 0.01;
            b[j].vz += dz * b[i].mass * 0.01;
        }
    }
    double s = 0.0;
    for (int i = 0; i < n; i++) {
        s += b[i].vx + b[i].vy + b[i].vz;
    }
    return s;
}

int main(void) {
    /* 1. Multi-level clamp (dead-trap cleanup + nested OP_SELECT) */
    int xs[9] = {-1000, -1, 0, 1, 47, 95, 96, 97, 1000};
    int ex[9] = {0, 0, 0, 1, 47, 95, 95, 95, 95};
    for (int k = 0; k < 9; k++) {
        if (test_clamp(xs[k], 96) != ex[k]) return 1;
    }

    /* 2. Exhaustive 256-byte range-check folding + cascaded OP_SELECT */
    uint32_t hsum = 0;
    for (int c = 0; c < 256; c++) {
        uint8_t got = test_hex_val((uint8_t)c);
        uint8_t want = 0;
        if (c >= 48 && c <= 57) want = (uint8_t)(c - 48);
        else if (c >= 97 && c <= 102) want = (uint8_t)(c - 87);
        else if (c >= 65 && c <= 70) want = (uint8_t)(c - 55);
        if (got != want) return 2;
        hsum += got;
    }
    if (hsum != 195u) return 3;

    /* 3. Multi-use hoisted struct offsets & read-modify-write folding */
    Body7 bodies[4];
    for (int i = 0; i < 4; i++) {
        bodies[i].x = (double)(i + 1);
        bodies[i].y = (double)(i * 2 + 1);
        bodies[i].z = (double)(i * 3 + 1);
        bodies[i].vx = 0.0;
        bodies[i].vy = 0.0;
        bodies[i].vz = 0.0;
        bodies[i].mass = (double)(i + 1);
    }
    double total = step_bodies(bodies, 4);
    /* Momentum conservation: sum(m_i * dv_i) == 0, while sum(dv_i) != 0 */
    double mom = 0.0;
    for (int i = 0; i < 4; i++) {
        mom += bodies[i].mass * (bodies[i].vx + bodies[i].vy + bodies[i].vz);
    }
    if (mom < -1e-9 || mom > 1e-9) return 4;
    if (total > -1e-9 && total < 1e-9) return 5;

    /* 4. Multi-use stack array RMW (disc[v] pattern) */
    uint32_t arr[32];
    for (uint32_t i = 0; i < 32; i++) arr[i] = 0;
    for (uint32_t i = 0; i < 64; i++) {
        uint32_t idx = (i * 7u + 3u) & 31u;
        uint32_t cur = arr[idx];
        if (cur == 0u) arr[idx] = i + 1u;
        else arr[idx] = cur + 10u;
    }
    uint32_t asum = 0;
    for (uint32_t i = 0; i < 32; i++) asum += arr[i];
    if (asum == 0u) return 6;

    puts("ok");
    return 0;
}
