#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <uchar.h>

extern uint32_t ddf_windows_argv(const char16_t *, const char **, char *, char16_t *);

static int probe(const char16_t *line, size_t argc, const char *const *expected) {
    const char *argv[128];
    char text[512];
    char16_t scratch[128];
    uint32_t seen = ddf_windows_argv(line, argv, text, scratch);
    if (seen != argc || argv[seen] != NULL)
        return 1;
    for (size_t at = 0; at < argc; ++at)
        if (strcmp(argv[at], expected[at]) != 0)
            return 1;
    return 0;
}

int main(void) {
    const char16_t unmatched[] = { 'p', ' ', 0xD801, 0 };
    const char *quoted[] = { "C:\\Program Files\\dew.exe", "space file", "", "x\"y", "a\\", "z" };
    const char *unicode[] = { "dew", "\xF0\x9F\x99\x82", "caf\xC3\xA9" };
    const char *surrogate[] = { "p", "\xED\xA0\x81" };
    const char *echo_roundtrip[] = { "D:\\a\\app.exe", "--child-echo", "a b \"c\" d\\e\\" };
    return probe(u"\"C:\\Program Files\\dew.exe\" \"space file\" \"\" x\\\"y a\\ z", 6, quoted) ||
        probe(u"dew \U0001F642 caf\u00e9", 3, unicode) ||
        probe(unmatched, 2, surrogate) ||
        probe(u"D:\\a\\app.exe --child-echo \"a b \\\"c\\\" d\\e\\\\\"", 3, echo_roundtrip) ||
        probe(u"", 0, NULL);
}
