#include <assert.h>
int main(void) {
    const char s[] = "A\0B\x43\104\n";
    assert(sizeof(s) == 7);
    assert(s[0] == 'A');
    assert(s[1] == 0);
    assert(s[2] == 'B');
    assert(s[3] == 'C');
    assert(s[4] == 'D');
    assert(s[5] == 10);
    assert(s[6] == 0);
    return 0;
}
