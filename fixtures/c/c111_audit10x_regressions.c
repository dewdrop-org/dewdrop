#include <stdint.h>
#include <stdio.h>
#include <string.h>

// #2: ternary and logical-or/and in global pointer add chains (6-word st_term)
const char *p_tern = "abcdef" + (1 ? 2 : 0) + (0 || 1) + (1 && 1);
int g_arr[6] = {10, 20, 30, 40, 50, 60};
int *p_arr = g_arr + (0 ? 5 : 2) + (1 && 1);

// #3: unsigned uint64 -> double/float global init + round-to-nearest-even
double g_u64_max = 18446744073709551615ULL;
double g_u64_hi = 0x8000000000000000ULL;
float g_f32_tie = 16777219; // 2^24 + 3 -> rounds to nearest even (16777220.0f)

// #16: tentative explicit-size array merged with unsized initialized definition
int g_tentative[10];
int g_tentative[] = {7, 8, 9};

// #18: SysV ABI mixed-type bitfield packing (on non-Windows)
struct MixedBf {
    unsigned char a : 4;
    unsigned int b : 4;
};

// #4: Duff's device with pre-do case/default statements
static int duff_test(int x, int n) {
    int hits = 0;
    switch (x) {
    case 0:
        hits += 100;
        do {
            hits += 1;
        case 1:
            hits += 10;
        } while (--n > 0);
    }
    return hits;
}

int main(void) {
    // #2
    if (p_tern[0] != 'e') return 1;
    if (*p_arr != 40) return 2;

    // #3
    if (!(g_u64_max > 1.8e19 && g_u64_max < 1.9e19)) return 3;
    if (!(g_u64_hi > 9.0e18 && g_u64_hi < 9.3e18)) return 4;
    if (g_f32_tie != 16777220.0f) return 5;

    // #16
    if (sizeof(g_tentative) != 10 * sizeof(int)) return 6;
    if (g_tentative[0] != 7 || g_tentative[2] != 9 || g_tentative[3] != 0 || g_tentative[9] != 0) return 7;

    // #18 (SysV ABI on Linux/macOS/Wasm)
#ifndef _WIN32
    if (sizeof(struct MixedBf) != 4) return 8;
#endif
    struct MixedBf bf;
    bf.a = 5;
    bf.b = 9;
    if (bf.a != 5 || bf.b != 9) return 9;

    // #4
    if (duff_test(1, 1) != 10) return 10;
    if (duff_test(0, 2) != 122) return 11;
    if (duff_test(99, 2) != 0) return 12;

    // #17: fread/fwrite size * nmemb overflow guard
    char dummy[4] = {0, 0, 0, 0};
    size_t big_n = ((size_t)-1) / 16 + 1;
    if (fwrite(dummy, 16, big_n, stdout) != 0) return 13;

    // #20: sscanf >127-char leading-zero integer and float tokens
    char long_int[180];
    memset(long_int, '0', 140);
    strcpy(long_int + 140, "123 456");
    int a = 0, b = 0;
    if (sscanf(long_int, "%d %d", &a, &b) != 2 || a != 123 || b != 456) return 14;

    char long_flt[180];
    memset(long_flt, '0', 140);
    strcpy(long_flt + 140, "3.5 7");
    double dv = 0.0;
    int iv = 0;
    if (sscanf(long_flt, "%lf %d", &dv, &iv) != 2 || dv != 3.5 || iv != 7) return 15;

    // #44: huge float -> int64 does not wrap shift count mod 64 (hardware saturating / indefinite sentinel)
    volatile double huge = 1e35;
    int64_t conv = (int64_t)huge;
#ifdef __x86_64__
    if (conv != INT64_MIN) return 16;
#else
    if (conv != INT64_MAX) return 16;
#endif

    return 0;
}
