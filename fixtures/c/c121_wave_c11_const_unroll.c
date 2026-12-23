// Wave C11 regression:
// 1. Constant-folding loads from immutable `static const` arrays + SROA (`B3_PERM`-style).
// 2. Multi-block small constant loop unrolling with signed negative start (`k = -2..2`).
// 3. Safety: mutable `static` arrays and `static const int *ptrs[2]` (mutable pointer elements)
//    must NOT be folded across writes.

static const unsigned int PERM4[4] = { 2u, 0u, 3u, 1u };
static const double WEIGHTS[5] = { 1.0, 4.0, 6.0, 4.0, 1.0 };
static const signed char SBYTES[4] = { -128, -1, 0, 127 };

static unsigned int g_mut_table[4] = { 10u, 20u, 30u, 40u };
static const int g_a = 11;
static const int g_b = 29;
static const int *g_ptrs[2] = { &g_a, &g_b };

static unsigned int permute_sroa(unsigned int x0, unsigned int x1, unsigned int x2, unsigned int x3) {
    unsigned int m[4];
    m[0] = x0; m[1] = x1; m[2] = x2; m[3] = x3;
    for (unsigned int r = 0u; r < 3u; r++) {
        unsigned int p[4];
        for (unsigned int i = 0u; i < 4u; i++) {
            p[i] = m[PERM4[i]] + (i + 1u);
        }
        for (unsigned int i = 0u; i < 4u; i++) {
            m[i] = p[i];
        }
    }
    return m[0] + m[1] * 3u + m[2] * 5u + m[3] * 7u;
}

static int stencil_unroll(void) {
    double a[8] = { 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0 };
    double out[8];
    for (int i = 0; i < 8; i++) {
        double sum = 0.0;
        for (int k = -2; k <= 2; k++) {
            if (i + k >= 0 && i + k < 8) {
                sum += WEIGHTS[k + 2] * a[i + k];
            }
        }
        out[i] = sum;
    }
    // out[0] = 6*1 + 4*2 + 1*3 = 17
    // out[3] = 1*2 + 4*3 + 6*4 + 4*5 + 1*6 = 64
    // out[7] = 1*6 + 4*7 + 6*8 = 82
    return (int)out[0] + (int)out[3] + (int)out[7];
}

int main(void) {
    // 1. permute_sroa(1, 2, 3, 4):
    // r=0: p = [3+1, 1+2, 4+3, 2+4] = [4, 3, 7, 6]
    // r=1: p = [7+1, 4+2, 6+3, 3+4] = [8, 6, 9, 7]
    // r=2: p = [9+1, 8+2, 7+3, 6+4] = [10, 10, 10, 10] -> 10*(1+3+5+7) = 160
    unsigned int p = permute_sroa(1u, 2u, 3u, 4u);
    if (p != 160u) return 1;

    // 2. stencil_unroll: 17 + 64 + 82 = 163
    int st = stencil_unroll();
    if (st != 163) return 2;

    // 3. Signed 1-byte constant folding: -128 + -1 + 0 + 127 = -2
    int sb = (int)SBYTES[0] + (int)SBYTES[1] + (int)SBYTES[2] + (int)SBYTES[3];
    if (sb != -2) return 3;

    // 4. Mutable static table MUST reflect runtime mutation (never constant-folded!)
    g_mut_table[1] = 77u;
    if (g_mut_table[1] != 77u) return 4;

    // 5. Array of mutable pointers to const int MUST reflect pointer swap!
    g_ptrs[0] = &g_b;
    if (*g_ptrs[0] != 29) return 5;

    return 0;
}
