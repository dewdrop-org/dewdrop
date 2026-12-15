// Wave 3 C99 Frontend Test 2: Pointers, arrays, strings, escapes, sizeof/alignof, __func__.

_Static_assert(sizeof(int) == 4, "int must be 4 bytes");
_Static_assert(sizeof(char) == 1, "char must be 1 byte");
_Static_assert(_Alignof(long long) >= 4, "long long align");

int my_strlen(const char *s) {
    const char *p = s;
    while (*p != '\0') p++;
    return (int)(p - s);
}

int check_func_name(void) {
    const char *fn = __func__;
    if (fn[0] != 'c' || fn[6] != 'f' || my_strlen(fn) != 15) return 20;
    return 0;
}

int main(void) {
    // Adjacent string literal concatenation & escapes
    const char *s = "hel" "lo\n\x41";
    if (my_strlen(s) != 7) return 1;
    if (s[0] != 'h' || s[4] != 'o' || s[5] != '\n' || s[6] != 'A' || s[7] != 0) return 2;

    // Char array initialized from string literal (inferred length)
    char buf[] = "dewdrop";
    if (sizeof(buf) != 8) return 3;
    buf[0] = 'D';
    if (buf[0] != 'D' || buf[6] != 'p' || buf[7] != '\0') return 4;

    // Multi-dimensional array & pointer arithmetic
    int grid[3][4] = {
        { 1, 2, 3, 4 },
        { 5, 6, 7, 8 },
        { 9, 10, 11, 12 }
    };
    int *p = &grid[1][1]; // points to 6
    if (*p != 6 || p[2] != 8 || *(p - 1) != 5) return 5;
    int diff = (int)(&grid[2][3] - &grid[0][0]);
    if (diff != 11) return 6;

    // sizeof(expr) MUST NOT evaluate its operand!
    int untouched = 7;
    int sz1 = (int)sizeof(++untouched);
    int sz2 = (int)sizeof(grid);
    if (untouched != 7 || sz1 != 4 || sz2 != 48) return 7;

    int r = check_func_name();
    if (r != 0) return r;
    return 42;
}
