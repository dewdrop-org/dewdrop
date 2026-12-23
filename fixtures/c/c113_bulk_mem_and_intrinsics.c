#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#if defined(__x86_64__) && defined(__AVX2__)
#include <immintrin.h>
#endif

static void *run_var_memset(void *dst, int val, size_t n) {
    return memset(dst, val, n);
}

static void *run_var_memcpy(void *dst, const void *src, size_t n) {
    return memcpy(dst, src, n);
}

static void *run_var_memmove(void *dst, const void *src, size_t n) {
    return memmove(dst, src, n);
}

int main(void) {
    uint8_t a[160];
    uint8_t b[160];

    /* Variable-length memset with low-byte masking and return value check */
    if (run_var_memset(a, 0x15A, 160) != a) return 1;
    for (size_t i = 0; i < 160; i++) {
        if (a[i] != 0x5A) return 2;
    }

    /* Aligned and unaligned slices (0, 1, 7, 8, 15, 64, 137 bytes) */
    size_t lens[7] = {0, 1, 7, 8, 15, 64, 137};
    for (size_t k = 0; k < 7; k++) {
        size_t n = lens[k];
        for (size_t i = 0; i < 160; i++) {
            a[i] = (uint8_t)((i * 17u + k * 31u + 3u) & 0xFFu);
            b[i] = 0xCCu;
        }
        size_t off = k & 3u;
        if (run_var_memcpy(b + off, a + off, n) != b + off) return 3;
        for (size_t i = 0; i < 160; i++) {
            uint8_t exp = (i >= off && i < off + n) ? a[i] : 0xCCu;
            if (b[i] != exp) return 4;
        }
        if (run_var_memset(b + off, (int)(0x300u + k + 1u), n) != b + off) return 5;
        for (size_t i = 0; i < 160; i++) {
            uint8_t exp = (i >= off && i < off + n) ? (uint8_t)(k + 1u) : 0xCCu;
            if (b[i] != exp) return 6;
        }
    }

    /* Overlapping memmove: dst > src (backward copy required) */
    for (size_t i = 0; i < 160; i++) a[i] = (uint8_t)i;
    if (run_var_memmove(a + 13, a + 5, 100) != a + 13) return 7;
    for (size_t i = 0; i < 100; i++) {
        if (a[13 + i] != (uint8_t)(5 + i)) return 8;
    }

    /* Overlapping memmove: dst < src (forward copy required) */
    for (size_t i = 0; i < 160; i++) a[i] = (uint8_t)(200u - i);
    if (run_var_memmove(a + 3, a + 11, 95) != a + 3) return 9;
    for (size_t i = 0; i < 95; i++) {
        if (a[3 + i] != (uint8_t)(200u - (11 + i))) return 10;
    }

#if defined(__x86_64__) && defined(__AVX2__)
    /* Regression: 3-arg AVX2 intrinsic must not collide with 3-arg mem* lowering */
    double dx[4] = {1.0, 2.0, 3.0, 4.0};
    double dy[4] = {5.0, 6.0, 7.0, 8.0};
    double dz[4] = {0.5, 0.5, 0.5, 0.5};
    double dout[4] = {0.0, 0.0, 0.0, 0.0};
    __m256d vx = _mm256_loadu_pd(dx);
    __m256d vy = _mm256_loadu_pd(dy);
    __m256d vz = _mm256_loadu_pd(dz);
    __m256d vr = _mm256_fmadd_pd(vx, vy, vz);
    __m256d vm = _mm256_cmp_pd(vr, _mm256_set1_pd(15.0), _CMP_GT_OQ);
    _mm256_storeu_pd(dout, _mm256_and_pd(vr, vm));
    if (dout[0] != 0.0 || dout[1] != 0.0 || dout[2] != 21.5 || dout[3] != 32.5) return 11;
#endif

    puts("ok");
    return 0;
}
