#include <assert.h>
int main(void) {
    int sum = 0;
    for (int i = 0; i < 6; i++) {
        if (i == 2) continue;
        for (int j = 0; j < 6; j++) {
            if (j == 3) break;
            if (j == 1) continue;
            sum += i * 10 + j;
        }
    }
    // i in {0,1,3,4,5}, j in {0,2}: sum(i)=13 -> 2*130 + 5*2 = 270
    assert(sum == 270);
    return 0;
}
