#include <assert.h>
int main(void) {
    assert('A' == 65);
    assert('\0' == 0);
    assert('\n' == 10);
    assert('\r' == 13);
    assert('\t' == 9);
    assert('\\' == 92);
    assert('\'' == 39);
    assert('\"' == 34);
    assert('\x41' == 'A');
    assert('\101' == 'A');
    assert('\a' == 7);
    assert('\b' == 8);
    assert('\f' == 12);
    assert('\v' == 11);
    return 0;
}
