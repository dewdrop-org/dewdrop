// ARGS: c103_io.tmp c103_io2.tmp
#include <assert.h>
#include <stdio.h>
#include <string.h>
int main(int argc, char **argv) {
    const char *p1 = argc > 1 ? argv[1] : "c103_io.tmp";
    const char *p2 = argc > 2 ? argv[2] : "c103_io2.tmp";
    FILE *f = fopen(p1, "w");
    assert(f != NULL);
    fputs("line1\nline2\n", f);
    fflush(f);
    assert(ftell(f) == 12);
    assert(fclose(f) == 0);
    assert(rename(p1, p2) == 0);
    FILE *r = fopen(p2, "r");
    assert(r != NULL);
    int c0 = fgetc(r);
    assert(c0 == 'l');
    assert(ungetc('X', r) == 'X');
    char line[32];
    assert(fgets(line, sizeof(line), r) != NULL);
    assert(strcmp(line, "Xine1\n") == 0);
    assert(fseek(r, 6, SEEK_SET) == 0);
    assert(fgets(line, sizeof(line), r) != NULL);
    assert(strcmp(line, "line2\n") == 0);
    assert(fgetc(r) == EOF && feof(r));
    rewind(r);
    assert(ftell(r) == 0);
    assert(fclose(r) == 0);
    assert(remove(p2) == 0);
    return 0;
}
