#include <assert.h>
#include <string.h>
#include <strings.h>
#include <stdlib.h>
int main(void) {
    char buf[64];
    strcpy(buf, "hello");
    strcat(buf, " world");
    assert(strcmp(buf, "hello world") == 0);
    assert(strlen(buf) == 11 && strnlen(buf, 5) == 5);
    assert(strcasecmp(buf, "HELLO WORLD") == 0);
    assert(strncasecmp(buf, "HeLlO_X", 5) == 0);
    // Overlapping memmove both directions
    memmove(buf + 2, buf, 11);
    buf[13] = '\0';
    assert(strcmp(buf, "hehello world") == 0);
    memmove(buf, buf + 2, 12);
    assert(strcmp(buf, "hello world") == 0);
    assert(strchr(buf, 'o') == buf + 4);
    assert(strrchr(buf, 'o') == buf + 7);
    assert(strstr(buf, "wor") == buf + 6);
    assert(strspn("abc123", "cba") == 3);
    assert(strcspn("abc123", "321") == 3);
    assert(*strpbrk("abc123", "21") == '1');
    assert(memchr(buf, 'w', 11) == buf + 6);
    char *dup = strdup("clone");
    assert(dup != NULL && strcmp(dup, "clone") == 0);
    free(dup);
    char *ndup = strndup("abcdef", 3);
    assert(ndup != NULL && strcmp(ndup, "abc") == 0);
    free(ndup);
    char tokbuf[32];
    strcpy(tokbuf, "a,b,,c");
    char *save = NULL;
    assert(strcmp(strtok_r(tokbuf, ",", &save), "a") == 0);
    assert(strcmp(strtok_r(NULL, ",", &save), "b") == 0);
    assert(strcmp(strtok_r(NULL, ",", &save), "c") == 0);
    assert(strtok_r(NULL, ",", &save) == NULL);
    return 0;
}
