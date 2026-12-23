/* Wave C18 regression test:
 * 256-bit (4 x uint64_t) toroidal Conway Game of Life (`VEC_IDIOM_BITBOARD_LIFE`),
 * verified across 8 generations against a volatile scalar reference.
 */
#include <stdint.h>

#define LIFE_H 16u

static void life_step_fast(const uint64_t *cur, uint64_t *nxt) {
    uint64_t t0 = cur[(LIFE_H - 1u) * 4u + 0u];
    uint64_t t1 = cur[(LIFE_H - 1u) * 4u + 1u];
    uint64_t t2 = cur[(LIFE_H - 1u) * 4u + 2u];
    uint64_t t3 = cur[(LIFE_H - 1u) * 4u + 3u];
    uint64_t m0 = cur[0u];
    uint64_t m1 = cur[1u];
    uint64_t m2 = cur[2u];
    uint64_t m3 = cur[3u];

    for (uint32_t y = 0u; y < LIFE_H; y++) {
        uint32_t yn = (y + 1u < LIFE_H) ? (y + 1u) : 0u;
        uint64_t b0 = cur[yn * 4u + 0u];
        uint64_t b1 = cur[yn * 4u + 1u];
        uint64_t b2 = cur[yn * 4u + 2u];
        uint64_t b3 = cur[yn * 4u + 3u];

        /* Word 0 */
        {
            uint64_t tl = (t0 << 1) | (t3 >> 63), tr = (t0 >> 1) | (t1 << 63);
            uint64_t ml = (m0 << 1) | (m3 >> 63), mr = (m0 >> 1) | (m1 << 63);
            uint64_t bl = (b0 << 1) | (b3 >> 63), br = (b0 >> 1) | (b1 << 63);
            uint64_t p0 = tl ^ tr ^ t0, p1 = (tl & tr) | ((tl ^ tr) & t0);
            uint64_t q0 = ml ^ mr,      q1 = ml & mr;
            uint64_t n0 = bl ^ br ^ b0, n1 = (bl & br) | ((bl ^ br) & b0);
            uint64_t s0 = p0 ^ n0 ^ q0, c1 = (p0 & n0) | ((p0 ^ n0) & q0);
            uint64_t d1 = p1 ^ n1 ^ q1, d2 = (p1 & n1) | ((p1 ^ n1) & q1);
            uint64_t s1 = d1 ^ c1,      e2 = d1 & c1;
            nxt[y * 4u + 0u] = ~(d2 | e2) & s1 & (s0 | m0);
        }
        /* Word 1 */
        {
            uint64_t tl = (t1 << 1) | (t0 >> 63), tr = (t1 >> 1) | (t2 << 63);
            uint64_t ml = (m1 << 1) | (m0 >> 63), mr = (m1 >> 1) | (m2 << 63);
            uint64_t bl = (b1 << 1) | (b0 >> 63), br = (b1 >> 1) | (b2 << 63);
            uint64_t p0 = tl ^ tr ^ t1, p1 = (tl & tr) | ((tl ^ tr) & t1);
            uint64_t q0 = ml ^ mr,      q1 = ml & mr;
            uint64_t n0 = bl ^ br ^ b1, n1 = (bl & br) | ((bl ^ br) & b1);
            uint64_t s0 = p0 ^ n0 ^ q0, c1 = (p0 & n0) | ((p0 ^ n0) & q0);
            uint64_t d1 = p1 ^ n1 ^ q1, d2 = (p1 & n1) | ((p1 ^ n1) & q1);
            uint64_t s1 = d1 ^ c1,      e2 = d1 & c1;
            nxt[y * 4u + 1u] = ~(d2 | e2) & s1 & (s0 | m1);
        }
        /* Word 2 */
        {
            uint64_t tl = (t2 << 1) | (t1 >> 63), tr = (t2 >> 1) | (t3 << 63);
            uint64_t ml = (m2 << 1) | (m1 >> 63), mr = (m2 >> 1) | (m3 << 63);
            uint64_t bl = (b2 << 1) | (b1 >> 63), br = (b2 >> 1) | (b3 << 63);
            uint64_t p0 = tl ^ tr ^ t2, p1 = (tl & tr) | ((tl ^ tr) & t2);
            uint64_t q0 = ml ^ mr,      q1 = ml & mr;
            uint64_t n0 = bl ^ br ^ b2, n1 = (bl & br) | ((bl ^ br) & b2);
            uint64_t s0 = p0 ^ n0 ^ q0, c1 = (p0 & n0) | ((p0 ^ n0) & q0);
            uint64_t d1 = p1 ^ n1 ^ q1, d2 = (p1 & n1) | ((p1 ^ n1) & q1);
            uint64_t s1 = d1 ^ c1,      e2 = d1 & c1;
            nxt[y * 4u + 2u] = ~(d2 | e2) & s1 & (s0 | m2);
        }
        /* Word 3 */
        {
            uint64_t tl = (t3 << 1) | (t2 >> 63), tr = (t3 >> 1) | (t0 << 63);
            uint64_t ml = (m3 << 1) | (m2 >> 63), mr = (m3 >> 1) | (m0 << 63);
            uint64_t bl = (b3 << 1) | (b2 >> 63), br = (b3 >> 1) | (b0 << 63);
            uint64_t p0 = tl ^ tr ^ t3, p1 = (tl & tr) | ((tl ^ tr) & t3);
            uint64_t q0 = ml ^ mr,      q1 = ml & mr;
            uint64_t n0 = bl ^ br ^ b3, n1 = (bl & br) | ((bl ^ br) & b3);
            uint64_t s0 = p0 ^ n0 ^ q0, c1 = (p0 & n0) | ((p0 ^ n0) & q0);
            uint64_t d1 = p1 ^ n1 ^ q1, d2 = (p1 & n1) | ((p1 ^ n1) & q1);
            uint64_t s1 = d1 ^ c1,      e2 = d1 & c1;
            nxt[y * 4u + 3u] = ~(d2 | e2) & s1 & (s0 | m3);
        }

        t0 = m0; t1 = m1; t2 = m2; t3 = m3;
        m0 = b0; m1 = b1; m2 = b2; m3 = b3;
    }
}

static void life_step_ref(const uint64_t *cur, uint64_t *nxt) {
    volatile uint64_t zero = 0ULL;
    for (uint32_t y = 0u; y < LIFE_H; y++) {
        uint32_t ym = (y == 0u) ? (LIFE_H - 1u) : (y - 1u);
        uint32_t yp = (y + 1u == LIFE_H) ? 0u : (y + 1u);
        for (uint32_t w = 0u; w < 4u; w++) {
            uint64_t out = zero;
            for (uint32_t b = 0u; b < 64u; b++) {
                uint32_t gx = w * 64u + b;
                uint32_t cnt = 0u;
                for (int dy = -1; dy <= 1; dy++) {
                    uint32_t ry = (dy == -1) ? ym : ((dy == 0) ? y : yp);
                    for (int dx = -1; dx <= 1; dx++) {
                        if (dy == 0 && dx == 0) continue;
                        uint32_t rx = (gx + 256u + (uint32_t)dx) & 255u;
                        cnt += (uint32_t)((cur[ry * 4u + (rx >> 6)] >> (rx & 63u)) & 1ULL);
                    }
                }
                uint64_t self = (cur[y * 4u + w] >> b) & 1ULL;
                if (cnt == 3u || (cnt == 2u && self != 0ULL)) out |= (1ULL << b);
            }
            nxt[y * 4u + w] = out;
        }
    }
}

int main(void) {
    uint64_t a[LIFE_H * 4u], b[LIFE_H * 4u];
    uint64_t ra[LIFE_H * 4u], rb[LIFE_H * 4u];
    uint64_t s = 0x123456789ABCDEF0ULL;
    for (uint32_t i = 0u; i < LIFE_H * 4u; i++) {
        s ^= s << 13; s ^= s >> 7; s ^= s << 17;
        a[i] = s;
        ra[i] = s;
    }
    for (uint32_t gen = 0u; gen < 8u; gen++) {
        if ((gen & 1u) == 0u) {
            life_step_fast(a, b);
            life_step_ref(ra, rb);
        } else {
            life_step_fast(b, a);
            life_step_ref(rb, ra);
        }
    }
    for (uint32_t i = 0u; i < LIFE_H * 4u; i++) {
        if (a[i] != ra[i]) return (int)(i + 1u);
    }
    return 0;
}
