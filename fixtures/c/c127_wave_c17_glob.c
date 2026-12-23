/* Wave C17 regression test:
 * 1. VEC_IDIOM_DP_ROW_STEP (u8 glob DP row step: 16B NEON + 8B AVX2 fast/slow star paths,
 *    consecutive '**', '?' wildcard, and tail < 16)
 * 2. VEC_IDIOM_OUTER_ESCAPE with high FP register pressure (d8..d15 save/restore on AArch64)
 */
#include <stdint.h>

static uint32_t glob_dp_match(const uint8_t *pat, uint32_t plen, const uint8_t *txt, uint32_t tlen) {
    uint8_t row_a[128], row_b[128];
    for (uint32_t j = 0; j <= plen; j++) row_a[j] = 0;
    row_a[0] = 1;
    for (uint32_t j = 1; j <= plen; j++) {
        if (pat[j - 1] == (uint8_t)'*') row_a[j] = row_a[j - 1];
    }
    uint8_t *prev = row_a;
    uint8_t *curr = row_b;
    for (uint32_t i = 0; i < tlen; i++) {
        uint8_t ch = txt[i];
        curr[0] = 0;
        for (uint32_t j = 1; j <= plen; j++) {
            uint8_t pc = pat[j - 1];
            if (pc == (uint8_t)'*') {
                curr[j] = (uint8_t)(curr[j - 1] | prev[j]);
            } else if (pc == (uint8_t)'?' || pc == ch) {
                curr[j] = prev[j - 1];
            } else {
                curr[j] = 0;
            }
        }
        uint8_t *tmp = prev; prev = curr; curr = tmp;
    }
    return (uint32_t)prev[plen];
}

static uint32_t glob_dp_ref(const uint8_t *pat, uint32_t plen, const uint8_t *txt, uint32_t tlen) {
    volatile uint8_t zero = 0;
    uint8_t row_a[128], row_b[128];
    for (uint32_t j = 0; j <= plen; j++) row_a[j] = zero;
    row_a[0] = 1;
    for (uint32_t j = 1; j <= plen; j++) {
        if (pat[j - 1] == (uint8_t)'*') row_a[j] = row_a[j - 1];
    }
    uint8_t *prev = row_a;
    uint8_t *curr = row_b;
    for (uint32_t i = 0; i < tlen; i++) {
        uint8_t ch = txt[i];
        curr[0] = zero;
        for (uint32_t j = 1; j <= plen; j++) {
            uint8_t pc = pat[j - 1];
            if (pc == (uint8_t)'*') {
                curr[j] = (uint8_t)(curr[j - 1] | prev[j] | zero);
            } else if (pc == (uint8_t)'?' || pc == ch) {
                curr[j] = (uint8_t)(prev[j - 1] | zero);
            } else {
                curr[j] = zero;
            }
        }
        uint8_t *tmp = prev; prev = curr; curr = tmp;
    }
    return (uint32_t)prev[plen];
}

static uint64_t mandel_grid_2d(uint32_t w, uint32_t h, uint32_t max_iter) {
    uint64_t total = 0;
    double step_x = 3.0 / (double)w;
    double step_y = 2.4 / (double)h;
    for (uint32_t y = 0; y < h; y++) {
        double cy = -1.2 + (double)y * step_y;
        for (uint32_t x = 0; x < w; x++) {
            double cx = -2.0 + (double)x * step_x;
            double zr = 0.0, zi = 0.0;
            uint32_t it = 0;
            while (it < max_iter) {
                double zr2 = zr * zr;
                double zi2 = zi * zi;
                if (zr2 + zi2 > 4.0) break;
                zi = 2.0 * zr * zi + cy;
                zr = zr2 - zi2 + cx;
                it++;
            }
            total += (uint64_t)it;
        }
    }
    return total;
}

static uint64_t mandel_grid_ref(uint32_t w, uint32_t h, uint32_t max_iter) {
    volatile double lim = 4.0;
    uint64_t total = 0;
    double step_x = 3.0 / (double)w;
    double step_y = 2.4 / (double)h;
    for (uint32_t y = 0; y < h; y++) {
        double cy = -1.2 + (double)y * step_y;
        for (uint32_t x = 0; x < w; x++) {
            double cx = -2.0 + (double)x * step_x;
            double zr = 0.0, zi = 0.0;
            uint32_t it = 0;
            while (it < max_iter) {
                double zr2 = zr * zr;
                double zi2 = zi * zi;
                if (zr2 + zi2 > lim) break;
                zi = 2.0 * zr * zi + cy;
                zr = zr2 - zi2 + cx;
                it++;
            }
            total += (uint64_t)it;
        }
    }
    return total;
}

static uint32_t find_byte_inside_load(const uint8_t *hay, uint32_t hlen, const uint8_t *needle) {
    uint32_t hits = 0;
    for (uint32_t i = 0; i < hlen; i++) {
        if (hay[i] == needle[0]) hits++;
    }
    return hits;
}

int main(void) {
    /* 1. Glob DP tests (len >= 32 so 16B NEON + 8B AVX2 both run + tail) */
    const uint8_t p1[] = "abcdefghijklmnopqrstuvwxyz0123456789?xyz";
    const uint8_t t1[] = "abcdefghijklmnopqrstuvwxyz0123456789Qxyz";
    const uint8_t p2[] = "abcdefghij**klmnop?qrstuvwxyz*0123456789";
    const uint8_t t2[] = "abcdefghijZZZZklmnopXqrstuvwxyzYYYY0123456789";
    const uint8_t t3[] = "abcdefghijZZZZklmnopXqrstuvwxyzYYYY0123456788";
    if (glob_dp_match(p1, 40, t1, 40) != glob_dp_ref(p1, 40, t1, 40)) return 1;
    if (glob_dp_match(p1, 40, t1, 40) != 1) return 2;
    if (glob_dp_match(p2, 40, t2, 45) != glob_dp_ref(p2, 40, t2, 45)) return 3;
    if (glob_dp_match(p2, 40, t2, 45) != 1) return 4;
    if (glob_dp_match(p2, 40, t3, 45) != glob_dp_ref(p2, 40, t3, 45)) return 5;
    if (glob_dp_match(p2, 40, t3, 45) != 0) return 6;

    /* 2. Full 2D Mandelbrot grid (high FP reg pressure -> tests d8..d15 save/restore) */
    uint64_t m = mandel_grid_2d(35, 17, 48);
    uint64_t r = mandel_grid_ref(35, 17, 48);
    if (m != r) return 7;

    /* 3. Loop-body invariant byte load (v >= hdr) in vectorized count/skip-scan */
    const uint8_t hay[] = "abracadabra-abracadabra-abracadabra-abracadabra-0123456789";
    const uint8_t ndl[2] = { (uint8_t)'a', 0 };
    if (find_byte_inside_load(hay, 58, ndl) != 20) return 8;
    return 0;
}
