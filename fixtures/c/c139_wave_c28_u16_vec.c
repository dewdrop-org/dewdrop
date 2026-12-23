#include <stdint.h>

static inline int iabs32(int x) { return x < 0 ? -x : x; }
static inline int iavg32(int a, int b) { return (a + b + 1) >> 1; }

static void u16_green_row(
    const uint16_t *restrict gb_m,
    const uint16_t *restrict gb_0,
    const uint16_t *restrict gr_0,
    const uint16_t *restrict gr_p,
    uint16_t *restrict g_r,
    uint16_t *restrict g_b,
    int n
) {
    for (int x = 1; x < n - 1; x++) {
        int a0 = (int)gb_m[x], a1 = (int)gb_0[x];
        int b0 = (int)gr_0[x + 1], b1 = (int)gr_0[x];
        int res_r = (iabs32(b0 - b1) < iabs32(a0 - a1)) ? iavg32(b0, b1) : iavg32(a0, a1);
        g_r[x] = (uint16_t)res_r;

        int c0 = (int)gr_p[x], c1 = (int)gr_0[x];
        int d0 = (int)gb_0[x - 1], d1 = (int)gb_0[x];
        int res_b = (iabs32(d0 - d1) < iabs32(c0 - c1)) ? iavg32(d0, d1) : iavg32(c0, c1);
        g_b[x] = (uint16_t)res_b;
    }
}

// Verify exact modulo-65536 truncation including values > 32767, > 65535, and negative ints!
static void u16_wrap_trunc(const uint16_t *restrict src, uint16_t *restrict dst, int n) {
    for (int i = 0; i < n; i++) {
        int v = (int)src[i] * 3 - 40000;
        dst[i] = (uint16_t)v;
    }
}

int main(void) {
    const int N = 131; // non-multiple of 8/4 to test both vector body and scalar tail
    uint16_t gb_m[131], gb_0[131], gr_0[131], gr_p[131];
    uint16_t g_r[131], g_b[131], wrap[131];
    for (int i = 0; i < N; i++) {
        gb_m[i] = (uint16_t)((i * 731 + 17) & 65535);
        gb_0[i] = (uint16_t)((i * 1009 + 32700) & 65535);
        gr_0[i] = (uint16_t)((i * 521 + 65000) & 65535);
        gr_p[i] = (uint16_t)((i * 997 + 12345) & 65535);
        g_r[i] = 0;
        g_b[i] = 0;
        wrap[i] = 0;
    }
    u16_green_row(gb_m, gb_0, gr_0, gr_p, g_r, g_b, N);
    u16_wrap_trunc(gb_0, wrap, N);

    for (int x = 1; x < N - 1; x++) {
        int a0 = (int)gb_m[x], a1 = (int)gb_0[x];
        int b0 = (int)gr_0[x + 1], b1 = (int)gr_0[x];
        int d1 = b0 - b1; if (d1 < 0) d1 = -d1;
        int d2 = a0 - a1; if (d2 < 0) d2 = -d2;
        uint16_t er = (uint16_t)(d1 < d2 ? ((b0 + b1 + 1) >> 1) : ((a0 + a1 + 1) >> 1));
        if (g_r[x] != er) return 1;

        int c0 = (int)gr_p[x], c1 = (int)gr_0[x];
        int e0 = (int)gb_0[x - 1], e1 = (int)gb_0[x];
        int d3 = e0 - e1; if (d3 < 0) d3 = -d3;
        int d4 = c0 - c1; if (d4 < 0) d4 = -d4;
        uint16_t eb = (uint16_t)(d3 < d4 ? ((e0 + e1 + 1) >> 1) : ((c0 + c1 + 1) >> 1));
        if (g_b[x] != eb) return 2;
    }
    for (int i = 0; i < N; i++) {
        uint16_t ew = (uint16_t)(((int)gb_0[i] * 3 - 40000) & 65535);
        if (wrap[i] != ew) return 3;
    }
    return 0;
}
