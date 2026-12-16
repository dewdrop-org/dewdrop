#ifndef BENCH_COMMON_H
#define BENCH_COMMON_H

#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>

static inline uint64_t bench_now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

#ifdef __DEWDROP__
static volatile uint64_t dew_bench_bb_u64_sink = 0;
static volatile double dew_bench_bb_f64_sink = 0.0;

static inline uint64_t bench_black_box_u64(uint64_t x) {
    dew_bench_bb_u64_sink = x;
    return dew_bench_bb_u64_sink;
}

static inline double bench_black_box_f64(double x) {
    dew_bench_bb_f64_sink = x;
    return dew_bench_bb_f64_sink;
}

#define __builtin_expect(x, v) (x)

static inline long long llround(double x) {
    return (long long)(x >= 0.0 ? x + 0.5 : x - 0.5);
}

static inline uint32_t __builtin_bswap32(uint32_t x) {
    return ((x & 0x000000FFu) << 24) |
           ((x & 0x0000FF00u) << 8)  |
           ((x & 0x00FF0000u) >> 8)  |
           ((x & 0xFF000000u) >> 24);
}

static inline int __builtin_ctzll(unsigned long long x) {
    static const int debruijn64[64] = {
         0,  1, 48,  2, 57, 49, 28,  3,
        61, 58, 50, 42, 38, 29, 17,  4,
        62, 55, 59, 36, 53, 51, 43, 22,
        45, 39, 33, 30, 24, 18, 12,  5,
        63, 47, 56, 27, 60, 41, 37, 16,
        54, 35, 52, 21, 44, 32, 23, 11,
        46, 26, 40, 15, 34, 20, 31, 10,
        25, 14, 19,  9, 13,  8,  7,  6
    };
    return debruijn64[((uint64_t)(x & (0ULL - x)) * 0x03F79D71B4CB0A89ULL) >> 58];
}

static inline int __builtin_ctz(unsigned int x) {
    return __builtin_ctzll((unsigned long long)x);
}

static inline int __builtin_clzll(unsigned long long x) {
    int n = 0;
    if ((x >> 32) == 0) { n += 32; x <<= 32; }
    if ((x >> 48) == 0) { n += 16; x <<= 16; }
    if ((x >> 56) == 0) { n += 8;  x <<= 8;  }
    if ((x >> 60) == 0) { n += 4;  x <<= 4;  }
    if ((x >> 62) == 0) { n += 2;  x <<= 2;  }
    if ((x >> 63) == 0) { n += 1; }
    return n;
}

static inline int __builtin_popcount(unsigned int x) {
    x = x - ((x >> 1) & 0x55555555u);
    x = (x & 0x33333333u) + ((x >> 2) & 0x33333333u);
    x = (x + (x >> 4)) & 0x0F0F0F0Fu;
    return (int)((x * 0x01010101u) >> 24);
}
#else
static inline uint64_t bench_black_box_u64(uint64_t x) {
    __asm__ volatile("" : "+r"(x) : : "memory");
    return x;
}

static inline double bench_black_box_f64(double x) {
#ifdef __x86_64__
    __asm__ volatile("" : "+x"(x) : : "memory");
#elif defined(__riscv)
    __asm__ volatile("" : "+f"(x) : : "memory");
#elif defined(__aarch64__)
    __asm__ volatile("" : "+w"(x) : : "memory");
#else
    __asm__ volatile("" : "+m"(x) : : "memory");
#endif
    return x;
}
#endif

static inline uint64_t splitmix64_next(uint64_t *state) {
    uint64_t z = (*state += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static inline uint64_t f64_to_bits(double x) {
    uint64_t u;
    memcpy(&u, &x, sizeof(u));
    return u;
}

static inline double bits_to_f64(uint64_t u) {
    double x;
    memcpy(&x, &u, sizeof(x));
    return x;
}

static void bench_sort_u64(uint64_t *a, size_t n) {
    for (size_t i = 1; i < n; i++) {
        uint64_t key = a[i];
        size_t j = i;
        while (j > 0 && a[j - 1] > key) {
            a[j] = a[j - 1];
            j--;
        }
        a[j] = key;
    }
}

typedef uint64_t (*bench_fn_t)(void);

static void bench_run(const char *name, const char *variant, bench_fn_t fn, uint64_t min_sample_ns, int num_samples) {
    // Warmup & auto-calibrate batch size
    uint64_t t0 = bench_now_ns();
    uint64_t chk = bench_black_box_u64(fn());
    uint64_t dt = bench_now_ns() - t0;
    uint64_t batch = 1;
    if (dt < min_sample_ns) {
        if (dt == 0) dt = 1;
        batch = min_sample_ns / dt;
        if (batch < 1) batch = 1;
        if (batch > 1000000ULL) batch = 1000000ULL;
    }
    // Extra warmup
    for (uint64_t w = 0; w < 2; w++) {
        chk = bench_black_box_u64(fn());
    }

    uint64_t samples[64];
    if (num_samples > 64) num_samples = 64;
    if (num_samples < 3) num_samples = 3;

    for (int s = 0; s < num_samples; s++) {
        uint64_t start = bench_now_ns();
        uint64_t acc = 0;
        for (uint64_t i = 0; i < batch; i++) {
            acc = bench_black_box_u64(fn());
        }
        uint64_t elapsed = bench_now_ns() - start;
        chk = acc;
        samples[s] = elapsed / batch;
    }

    bench_sort_u64(samples, (size_t)num_samples);
    uint64_t med = samples[num_samples / 2];
    uint64_t min_v = samples[0];
    int p95_idx = (int)((num_samples - 1) * 95 / 100);
    uint64_t p95 = samples[p95_idx];

    printf("RESULT %s %s %llu %llu %llu %llu %llu\n",
           name, variant,
           (unsigned long long)chk,
           (unsigned long long)batch,
           (unsigned long long)med,
           (unsigned long long)min_v,
           (unsigned long long)p95);
    fflush(stdout);
}

#endif
