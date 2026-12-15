#include <assert.h>
#include <ctype.h>
int main(void) {
    for (int c = 0; c < 128; c++) {
        int up = (c >= 'A' && c <= 'Z');
        int lo = (c >= 'a' && c <= 'z');
        int dg = (c >= '0' && c <= '9');
        int xd = dg || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F');
        int sp = (c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f');
        int bl = (c == ' ' || c == '\t');
        assert(!!isupper(c) == up);
        assert(!!islower(c) == lo);
        assert(!!isalpha(c) == (up || lo));
        assert(!!isdigit(c) == dg);
        assert(!!isalnum(c) == (up || lo || dg));
        assert(!!isxdigit(c) == xd);
        assert(!!isspace(c) == sp);
        assert(!!isblank(c) == bl);
        assert(!!isprint(c) == (c >= 0x20 && c <= 0x7e));
        assert(!!iscntrl(c) == (c < 0x20 || c == 0x7f));
        assert(tolower(c) == (up ? c + 32 : c));
        assert(toupper(c) == (lo ? c - 32 : c));
    }
    return 0;
}
