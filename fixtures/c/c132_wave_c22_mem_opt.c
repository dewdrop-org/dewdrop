// Wave C22 regression test:
// 1. Cross-branch single-pred load forwarding (camera_pipe gradient diamond pattern).
// 2. Negative DSE-across-branch test: pre-branch store overwritten in `if` arm MUST
//    remain intact when `else` arm is taken.
// 3. Strided AoS field disjointness (nbody Body[5] pattern) + negative same-field alias test.
// 4. Unaligned 8-byte load/store across ALL 8 byte offsets 0..7 (RV64 shift-merge + store fast-path).

#include <stdint.h>
#include <string.h>

static int cp_abs_t(int a) { return a < 0 ? -a : a; }
static int cp_avg_t(int a, int b) { return (a + b + 1) >> 1; }

static int camera_diamond_step(
    const uint16_t *gr, const uint16_t *rr, const uint16_t *gb,
    int i, int stride
) {
    int r_gr = (int)gr[i] - cp_avg_t((int)gr[i], (int)gr[i - 1]) + cp_avg_t((int)rr[i - 1], (int)rr[i]);
    int r_gb = (int)gb[i] - cp_avg_t((int)gr[i], (int)gr[i + stride]) + cp_avg_t((int)rr[i], (int)rr[i + stride]);
    int dl = i + stride - 1;
    int r_b = (int)gb[i] - cp_avg_t((int)gr[i], (int)gr[dl]) + cp_avg_t((int)rr[i], (int)rr[dl]);
    if (cp_abs_t((int)rr[i] - (int)rr[dl]) >= cp_abs_t((int)rr[i - 1] - (int)rr[i + stride])) {
        r_b = (int)gb[i] - cp_avg_t((int)gr[i - 1], (int)gr[i + stride]) + cp_avg_t((int)rr[i - 1], (int)rr[i + stride]);
    }
    return r_gr + r_gb + r_b;
}

static int no_cross_branch_dse(int *slot, int cond) {
    *slot = 111;
    if (cond) {
        *slot = 222;
        return *slot + 1;
    }
    return *slot;
}

typedef struct {
    double x;
    double y;
    double z;
    double vx;
    double vy;
    double vz;
    double mass;
} Body56;

static double aos_disjoint_update(Body56 *b, int n) {
    double sum = 0.0;
    for (int i = 0; i < n; i++) {
        double xi = b[i].x;
        for (int j = 0; j < n; j++) {
            b[j].vx += b[i].x * 0.25 + b[i].mass * 0.5;
        }
        sum += xi + b[i].x;
    }
    return sum + b[0].vx + b[n - 1].vx;
}

static double aos_same_field_alias(Body56 *b, int i, int j) {
    double v0 = b[i].vx;
    b[j].vx = v0 + 7.0;
    // When i == j, must observe updated value v0 + 7.0, NOT stale v0!
    return b[i].vx;
}

static uint64_t unaligned_copy_all_offsets(void) {
    uint8_t src[48];
    uint8_t dst[48];
    for (int i = 0; i < 48; i++) src[i] = (uint8_t)(i * 13 + 5);
    uint64_t acc = 0;
    for (int so = 0; so < 8; so++) {
        for (int doff = 0; doff < 8; doff++) {
            memset(dst, 0xA5, sizeof(dst));
            memcpy(dst + doff, src + so, 32);
            // Verify sentinel bytes before and after are untouched.
            for (int k = 0; k < doff; k++) {
                if (dst[k] != 0xA5) return 0;
            }
            for (int k = doff + 32; k < 48; k++) {
                if (dst[k] != 0xA5) return 0;
            }
            for (int k = 0; k < 32; k++) {
                if (dst[doff + k] != src[so + k]) return 0;
                acc = acc * 131ULL + (uint64_t)dst[doff + k];
            }
        }
    }
    return acc;
}

int main(void) {
    // 1. Cross-branch load forwarding + 8-op diamond if-conversion.
    uint16_t gr[32], rr[32], gb[32];
    for (int k = 0; k < 32; k++) {
        gr[k] = (uint16_t)(100 + k * 7);
        rr[k] = (uint16_t)(200 + ((k * 37) & 63));
        gb[k] = (uint16_t)(150 + k * 5);
    }
    int d1 = camera_diamond_step(gr, rr, gb, 8, 6);
    int d2 = camera_diamond_step(gr, rr, gb, 11, 6);
    if (d1 == 0 || d2 == 0) return 1;
    // Verify exact arithmetic against direct formula for i=8, stride=6:
    {
        int i = 8, s = 6, dl = 13;
        int e_r_gr = (int)gr[i] - cp_avg_t((int)gr[i], (int)gr[i - 1]) + cp_avg_t((int)rr[i - 1], (int)rr[i]);
        int e_r_gb = (int)gb[i] - cp_avg_t((int)gr[i], (int)gr[i + s]) + cp_avg_t((int)rr[i], (int)rr[i + s]);
        int e_r_b = (int)gb[i] - cp_avg_t((int)gr[i], (int)gr[dl]) + cp_avg_t((int)rr[i], (int)rr[dl]);
        if (cp_abs_t((int)rr[i] - (int)rr[dl]) >= cp_abs_t((int)rr[i - 1] - (int)rr[i + s])) {
            e_r_b = (int)gb[i] - cp_avg_t((int)gr[i - 1], (int)gr[i + s]) + cp_avg_t((int)rr[i - 1], (int)rr[i + s]);
        }
        if (d1 != e_r_gr + e_r_gb + e_r_b) return 2;
    }

    // 2. Negative cross-branch DSE test.
    int cell = 0;
    if (no_cross_branch_dse(&cell, 0) != 111 || cell != 111) return 3;
    if (no_cross_branch_dse(&cell, 1) != 223 || cell != 222) return 4;

    // 3. Strided AoS field disjointness + same-field alias check.
    Body56 bodies[5];
    for (int i = 0; i < 5; i++) {
        bodies[i].x = (double)(i + 1);
        bodies[i].y = 0.0;
        bodies[i].z = 0.0;
        bodies[i].vx = 1.0;
        bodies[i].vy = 0.0;
        bodies[i].vz = 0.0;
        bodies[i].mass = 2.0;
    }
    // sum(xi + xi) = 2*(1+2+3+4+5) = 30.0
    // each body.vx += sum_i (0.25*(i+1) + 1.0) = 0.25*15 + 5.0 = 8.75 -> vx = 9.75
    // total = 30.0 + 9.75 + 9.75 = 49.5
    double r_aos = aos_disjoint_update(bodies, 5);
    if (r_aos < 49.49 || r_aos > 49.51) return 5;
    double r_alias_same = aos_same_field_alias(bodies, 2, 2);
    if (r_alias_same < 16.74 || r_alias_same > 16.76) return 6;
    double r_alias_diff = aos_same_field_alias(bodies, 1, 3);
    if (r_alias_diff < 9.74 || r_alias_diff > 9.76) return 7;

    // 4. Unaligned 8-byte load/store across all 8x8 offset pairs.
    if (unaligned_copy_all_offsets() == 0) return 8;

    return 0;
}
