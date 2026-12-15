#include <assert.h>
#define A 10
#define B 20
#if (A + B) * 2 == 60 && (1ULL << 40) > 1000000000ULL
#define OK1 1
#else
#define OK1 0
#endif

#if defined(A) && !defined(MISSING_XYZ) && defined B
#define OK2 1
#else
#define OK2 0
#endif

#if 0
#define OK3 0
#elif (5 > 3 ? 7 : 9) == 7 && ((0xFF & 0x0F) | 0x10) == 0x1F
#define OK3 1
#else
#define OK3 0
#endif

#if UNKNOWN_IDENT_ZERO == 0 && (100 >> 2) == 25 && (17 % 5) == 2
#define OK4 1
#else
#define OK4 0
#endif

int main(void) {
    assert(OK1 == 1 && OK2 == 1 && OK3 == 1 && OK4 == 1);
    return 0;
}
