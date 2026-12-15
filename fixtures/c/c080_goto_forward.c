#include <assert.h>
static int run_cleanup(int fail_at) {
    int stage = 0;
    stage = 1;
    if (fail_at == 1) goto out;
    {
        int inner = 10;
        stage += inner;
        if (fail_at == 2) goto out;
    }
    stage += 31;
out:
    return stage;
}
int main(void) {
    assert(run_cleanup(1) == 1);
    assert(run_cleanup(2) == 11);
    assert(run_cleanup(0) == 42);
    return 0;
}
