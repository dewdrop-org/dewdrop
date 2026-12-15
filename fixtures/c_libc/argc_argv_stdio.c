// Wave 4 CLI + stdio + FILE* + argc/argv test.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>

int main(int argc, char **argv) {
    assert(argc == 4);
    assert(strcmp(argv[1], "alpha") == 0);
    assert(strcmp(argv[2], "42") == 0);
    const char *path = argv[3];

    FILE *w = fopen(path, "w");
    assert(w != NULL);
    fprintf(w, "%s:%d\n", argv[1], atoi(argv[2]));
    assert(fclose(w) == 0);

    FILE *r = fopen(path, "r");
    assert(r != NULL);
    char line[64];
    assert(fgets(line, sizeof(line), r) != NULL);
    assert(strcmp(line, "alpha:42\n") == 0);
    assert(fclose(r) == 0);
    assert(remove(path) == 0);

    // Verify buffered stdout flushes automatically on return from main even without trailing '\n'!
    printf("argc=%d:%s", argc, argv[1]);
    return 0;
}
