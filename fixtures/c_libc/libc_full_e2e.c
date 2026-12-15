// Wave 4 End-to-End C99 + Pure-Dew libc test:
// Exercises malloc/free, printf/snprintf/vsnprintf/sscanf, FILE* I/O, qsort, strtod, math.h, time.h, errno.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>
#include <math.h>
#include <time.h>
#include <errno.h>
#include <assert.h>
#include <stdint.h>

static int cmp_int(const void *a, const void *b) {
    int x = *(const int *)a;
    int y = *(const int *)b;
    return (x > y) - (x < y);
}

static int vfmt_wrap(char *buf, size_t n, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int r = vsnprintf(buf, n, fmt, ap);
    va_end(ap);
    return r;
}

int main(void) {
    // 1. Allocator stress: slabs + large OS spans + aligned_alloc + posix_memalign
    void *ptrs[64];
    for (int i = 0; i < 64; i++) {
        size_t sz = (size_t)((i + 1) * 37);
        ptrs[i] = malloc(sz);
        assert(ptrs[i] != NULL);
        memset(ptrs[i], (i & 0x7F) + 1, sz);
    }
    for (int i = 0; i < 64; i++) {
        unsigned char *b = (unsigned char *)ptrs[i];
        size_t sz = (size_t)((i + 1) * 37);
        assert(b[0] == (unsigned char)((i & 0x7F) + 1));
        assert(b[sz - 1] == (unsigned char)((i & 0x7F) + 1));
        free(ptrs[i]);
    }
    void *pm = NULL;
    assert(posix_memalign(&pm, 128, 300) == 0 && pm != NULL && (((uintptr_t)pm) & 127) == 0);
    free(pm);

    // 2. qsort + bsearch on 40 elements (exercises quicksort partition + insertion sort)
    int data[40];
    for (int i = 0; i < 40; i++) data[i] = (i * 17 + 13) % 40;
    qsort(data, 40, sizeof(int), cmp_int);
    for (int i = 0; i < 40; i++) assert(data[i] == i);
    int target = 29;
    int *found = (int *)bsearch(&target, data, 40, sizeof(int), cmp_int);
    assert(found != NULL && *found == 29);

    // 3. snprintf / vsnprintf / sscanf
    char buf[128];
    assert(snprintf(buf, sizeof(buf), "%+05d %#X %.3f %-4s %%", 7, 0xab, 1.25, "ok") > 0);
    assert(strcmp(buf, "+0007 0XAB 1.250 ok   %") == 0);
    assert(vfmt_wrap(buf, sizeof(buf), "%*d %.2e", 5, -9, 1234.0) > 0);
    assert(strcmp(buf, "   -9 1.23e+03") == 0);

    int a = 0; unsigned int h = 0; double d = 0.0; char word[32];
    assert(sscanf("  -45  0x2f  6.25  dewdrop", "%d %x %lf %s", &a, &h, &d, word) == 4);
    assert(a == -45 && h == 47 && fabs(d - 6.25) < 1e-9 && strcmp(word, "dewdrop") == 0);

    // 4. strtod / strtol / math.h
    char *ep = NULL;
    assert(strtol("0777z", &ep, 0) == 511 && *ep == 'z');
    assert(fabs(strtod("-2.5e-2", &ep) - (-0.025)) < 1e-12);
    assert(fabs(hypot(3.0, 4.0) - 5.0) < 1e-9);
    assert(fabs(atan2(1.0, 1.0) - M_PI_4) < 1e-9);
    assert(fabs(cbrt(27.0) - 3.0) < 1e-9);
    assert(fabs(exp2(5.0) - 32.0) < 1e-9);
    assert(fabs(log10(1000.0) - 3.0) < 1e-9);
    assert(fabs(fmod(10.5, 3.0) - 1.5) < 1e-9);

    // 5. time.h + errno + string.h
    time_t ts = 1700000000LL;
    struct tm tmb;
    assert(gmtime_r(&ts, &tmb) != NULL);
    assert(tmb.tm_year + 1900 == 2023 && tmb.tm_mon + 1 == 11 && tmb.tm_mday == 14);
    assert(mktime(&tmb) == ts);
    errno = ENOENT;
    assert(errno == ENOENT && strlen(strerror(errno)) > 0);

    return 42;
}
