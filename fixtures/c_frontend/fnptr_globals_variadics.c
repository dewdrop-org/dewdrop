// Wave 3 C99 Frontend Test 5: Function pointers, complex declarators, relocatable globals, variadics.
#include <stdarg.h>
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

typedef int (*binop_t)(int, int);

static int op_add(int a, int b) { return a + b; }
static int op_mul(int a, int b) { return a * b; }

struct Entry {
    const char *name;
    binop_t fn;
    int weight;
};

// Tentative global definition merged with initialized definition
int g_shared;
int g_shared = 100;

// Zero-initialized .bss global
int g_bss[4];

// Relocatable composite global with string pointers, function pointers, and &global + offset
static int g_arr[4] = { 10, 20, 30, 40 };
static int *g_ptr_to_elem = &g_arr[2];

static struct Entry g_table[2] = {
    { "add", op_add, 3 },
    { "mul", op_mul, 4 }
};

int apply_all(binop_t ops[], int n, int a, int b) {
    int acc = 0;
    for (int i = 0; i < n; i++) {
        acc += ops[i](a, b);
    }
    return acc;
}

int sum_va(int count, ...) {
    va_list ap, ap2;
    va_start(ap, count);
    va_copy(ap2, ap);
    int s = 0;
    for (int i = 0; i < count; i++) {
        s += va_arg(ap, int);
    }
    int first_again = count > 0 ? va_arg(ap2, int) : 0;
    va_end(ap2);
    va_end(ap);
    return s * 10 + first_again;
}

int main(void) {
    if (g_shared != 100) return 1;
    if (g_bss[0] != 0 || g_bss[3] != 0) return 2;
    g_bss[2] = 77;
    if (g_bss[2] != 77) return 3;

    if (*g_ptr_to_elem != 30) return 4;
    if (g_table[0].name[0] != 'a' || g_table[1].name[0] != 'm') return 5;
    if (g_table[0].fn(6, 7) != 13 || g_table[1].fn(6, 7) != 42) return 6;

    binop_t ops[2] = { op_add, op_mul };
    if (apply_all(ops, 2, 5, 4) != 29) return 7; // 9 + 20

    int vr = sum_va(5, 3, 4, 5, 6, 7); // sum=25, first=3 -> 253
    if (vr != 253) return 8;

    int64_t big = INT64_C(1000000000000);
    bool ok = (big > 0) && (sizeof(size_t) >= 4);
    if (!ok) return 9;

    return 42;
}
