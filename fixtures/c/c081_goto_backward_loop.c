#include <assert.h>
int main(void) {
    int i = 0, sum = 0;
loop:
    if (i >= 10) goto done;
    sum += i;
    i++;
    goto loop;
done:
L1:
L2:
    sum += 1;
    assert(sum == 46);
    return 0;
}
