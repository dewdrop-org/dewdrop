// Wave 3 C99 Frontend Test 6c (C file 2): SAME `static` helper name with different value!

int dew_add_ten(int x);

static int file_private_helper(void) {
    return 22;
}

int c_file_b_entry(int x) {
    return file_private_helper() + dew_add_ten(x);
}
