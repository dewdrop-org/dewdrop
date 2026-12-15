#include <assert.h>
static void duff_copy(int *to, const int *from, int count) {
    int n = (count + 7) / 8;
    switch (count % 8) {
    case 0: do { *to++ = *from++;
    case 7:      *to++ = *from++;
    case 6:      *to++ = *from++;
    case 5:      *to++ = *from++;
    case 4:      *to++ = *from++;
    case 3:      *to++ = *from++;
    case 2:      *to++ = *from++;
    case 1:      *to++ = *from++;
            } while (--n > 0);
    }
}
int main(void) {
    int src[20], dst[20];
    for (int i = 0; i < 20; i++) src[i] = (i + 1) * 3;
    for (int len = 1; len <= 19; len++) {
        for (int i = 0; i < 20; i++) dst[i] = -1;
        duff_copy(dst, src, len);
        for (int i = 0; i < len; i++) assert(dst[i] == src[i]);
        assert(dst[len] == -1);
    }
    return 0;
}
