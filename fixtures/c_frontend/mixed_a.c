// Wave 3 C99 Frontend Test 6b (C file 1): private `static` helper + calls Dew + deep C recursion (>256).

int dew_add_ten(int x);

static int file_private_helper(void) {
    return 11;
}

int c_file_a_entry(int x) {
    return file_private_helper() + dew_add_ten(x);
}

int c_deep_sum(int n) {
    if (n <= 0) return 0;
    return n + c_deep_sum(n - 1);
}
