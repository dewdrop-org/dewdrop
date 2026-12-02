#include <dlfcn.h>

/* The fixture links a single scalar Dew function. These two runtime hooks
 * delimit its scratch scope, which this function leaves empty. */
unsigned dd_mark(void) { return 0; }
unsigned dd_restore(unsigned mark) { return mark; }

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    void *module = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!module) return 3;
    unsigned (*loaded)(unsigned) = (unsigned (*)(unsigned))dlsym(module, "dw_loaded");
    int status = loaded && loaded(4) == 9 ? 42 : 4;
    dlclose(module);
    return status;
}
