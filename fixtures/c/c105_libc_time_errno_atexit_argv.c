// ARGS: hello 42
#include <assert.h>
#include <errno.h>
#include <time.h>
#include <stdlib.h>
#include <string.h>
static void on_done(void) { }
int main(int argc, char **argv) {
    assert(argc == 3);
    assert(strcmp(argv[1], "hello") == 0);
    assert(atoi(argv[2]) == 42);
    errno = EINVAL;
    assert(errno == EINVAL);
    assert(abs(-42) == 42 && labs(-42L) == 42L && llabs(-42LL) == 42LL);
    srand(12345u);
    int r1 = rand();
    srand(12345u);
    assert(rand() == r1);
    time_t t0 = 0;
    struct tm tm0;
    assert(gmtime_r(&t0, &tm0) != NULL);
    assert(tm0.tm_year == 70 && tm0.tm_mon == 0 && tm0.tm_mday == 1);
    assert(mktime(&tm0) == 0);
    assert(difftime(100, 58) == 42.0);
    assert(atexit(on_done) == 0);
    return 0;
}
