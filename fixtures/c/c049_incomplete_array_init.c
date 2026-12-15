#include <assert.h>
int main(void) {
    int a[] = {10, 20, 30, 40};
    char s[] = "hello";
    assert(sizeof(a) == 16);
    assert(sizeof(s) == 6);
    assert(a[0] + a[3] == 50);
    assert(s[4] == 'o' && s[5] == '\0');
    return 0;
}
