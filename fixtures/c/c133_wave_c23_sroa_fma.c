// Wave C23 regression test:
// 1. Unaligned scalar `memcpy(&tmp32, p, 4)` and `memcpy(&tmp64, p, 8)` SROA promotion.
// 2. Cross-branch structural address equivalence (`buf[i] != ',' && buf[i] != '\n'` + `buf[i] - '0'`).
// 3. Direct vector FMA contraction (`a[i*n + j] -= factor * a[k*n + j]`, `a[j] += f * b[j]`).

#include <stdint.h>
#include <string.h>

static uint32_t bswap32_t(uint32_t x) {
    return ((x & 0xffu) << 24) | ((x & 0xff00u) << 8) | ((x >> 8) & 0xff00u) | (x >> 24);
}

static uint32_t load_bswap_sum(const uint8_t *buf, int n) {
    uint32_t acc = 0;
    for (int i = 0; i < n; i++) {
        uint32_t tmp;
        memcpy(&tmp, buf + i * 4 + 1, sizeof(tmp));
        acc ^= bswap32_t(tmp);
    }
    return acc;
}

static uint64_t match_u64_len(const uint8_t *src, size_t ref, size_t pos, size_t max_ml) {
    size_t ml = 0;
    while (ml + 8 <= max_ml) {
        uint64_t a, b;
        memcpy(&a, src + ref + ml, 8);
        memcpy(&b, src + pos + ml, 8);
        if (a != b) {
            uint64_t d = a ^ b;
            while ((d & 0xffULL) == 0ULL) { d >>= 8; ml++; }
            return ml;
        }
        ml += 8;
    }
    return ml;
}

static uint64_t parse_csv_digits(const uint8_t *buf, size_t n) {
    uint64_t sum = 0;
    size_t i = 0;
    while (i < n) {
        uint64_t val = 0;
        while (i < n && buf[i] != ',' && buf[i] != '\n') {
            val = val * 10ULL + (uint64_t)(buf[i] - '0');
            i++;
        }
        sum += val;
        if (i < n) i++;
    }
    return sum;
}

static double daxpy_fma_check(double *a, int n, int k, int row_i, double factor) {
    for (int j = k + 1; j < n; j++) {
        a[row_i * n + j] -= factor * a[k * n + j];
    }
    double s = 0.0;
    for (int j = k + 1; j < n; j++) s += a[row_i * n + j];
    return s;
}

int main(void) {
    // 1. Unaligned memcpy(&tmp32, ..., 4) + bswap
    uint8_t raw[40];
    for (int i = 0; i < 40; i++) raw[i] = (uint8_t)(i * 7 + 3);
    uint32_t exp_b = 0;
    for (int i = 0; i < 8; i++) {
        uint32_t w = ((uint32_t)raw[i * 4 + 1] << 24) |
                     ((uint32_t)raw[i * 4 + 2] << 16) |
                     ((uint32_t)raw[i * 4 + 3] << 8)  |
                     (uint32_t)raw[i * 4 + 4];
        exp_b ^= w;
    }
    if (load_bswap_sum(raw, 8) != exp_b) return 1;

    // 2. Unaligned memcpy(&a, ..., 8) match extension
    uint8_t txt[48];
    for (int i = 0; i < 48; i++) txt[i] = (uint8_t)('a' + (i & 7));
    txt[29] = 'Z'; // mismatch at pos=16+13 vs ref=0+13
    if (match_u64_len(txt, 0, 16, 24) != 13) return 2;

    // 3. Cross-branch structural address CSE
    const uint8_t csv[] = "123,456\n7890,12\n";
    if (parse_csv_digits(csv, sizeof(csv) - 1) != (123ULL + 456ULL + 7890ULL + 12ULL)) return 3;

    // 4. Vector FMA DAXPY check (exact integer-valued doubles)
    double mat[64];
    for (int i = 0; i < 64; i++) mat[i] = (double)(i + 1);
    // n=16, k=0, row_i=2, factor=2.0: j=1..15: mat[32+j] -= 2.0 * mat[j]
    // sum_{j=1}^{15} ((33+j) - 2*(1+j)) = sum_{j=1}^{15} (31 - j) = 15*31 - 120 = 465 - 120 = 345.0
    double s = daxpy_fma_check(mat, 16, 0, 2, 2.0);
    if (s < 344.999 || s > 345.001) return 4;

    return 0;
}
