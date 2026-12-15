#include <assert.h>
struct SplitBF {
    unsigned int a : 5;
    unsigned int : 0;
    unsigned int b : 6;
};
int main(void) {
    assert(sizeof(struct SplitBF) >= 8);
    struct SplitBF s = { 0 };
    s.a = 21;
    s.b = 42;
    assert(s.a == 21 && s.b == 42);
    return 0;
}
