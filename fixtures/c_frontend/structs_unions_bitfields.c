// Wave 3 C99 Frontend Test 3: Structs, unions, bitfields, designated inits, compound literals, by-value ABI.

struct Small {
    short a;
    short b;
    int c;
};

struct Big {
    long long x;
    long long y;
    long long z;
};

union Bits {
    unsigned int u;
    unsigned char b[4];
};

struct Packed {
    unsigned int lo : 4;
    signed int mid : 5;
    unsigned int hi : 7;
};

struct Outer {
    struct Small pt;
    int arr[4];
    union {
        int iv;
        unsigned int uv;
    };
};

struct Small add_small(struct Small s1, struct Small s2) {
    struct Small r = { .a = (short)(s1.a + s2.a), .b = (short)(s1.b + s2.b), .c = s1.c + s2.c };
    return r;
}

struct Big make_big(long long a, long long b, long long c) {
    struct Big r = { a, b, c };
    return r;
}

long long sum_big(struct Big b) {
    b.x += 1; // verify pass-by-value copy does not mutate caller
    return b.x + b.y + b.z;
}

int main(void) {
    // Small struct (<= 8B) by-value arg & return
    struct Small s1 = { .c = 30, .a = 10, .b = 20 };
    struct Small s2 = add_small(s1, (struct Small){ .a = 1, .b = 2, .c = 3 });
    if (s2.a != 11 || s2.b != 22 || s2.c != 33) return 1;

    // Big struct (> 8B) sret return & by-value copy arg
    struct Big bg = make_big(100, 200, 300);
    long long sb = sum_big(bg);
    if (sb != 601 || bg.x != 100) return 2;

    // Union layout & aliasing
    union Bits u;
    u.u = 0x04030201u;
    if (u.b[0] != 1 || u.b[1] != 2 || u.b[2] != 3 || u.b[3] != 4) return 3;

    // Bitfields (unsigned & signed sign-extension)
    struct Packed pk = { 0 };
    pk.lo = 13;
    pk.mid = -7;
    pk.hi = 99;
    if (pk.lo != 13 || pk.mid != -7 || pk.hi != 99) return 4;
    pk.lo += 2; // 15
    if (pk.lo != 15 || pk.mid != -7 || pk.hi != 99) return 5;

    // Nested designated initializers + zero-fill + anonymous union member
    struct Outer o = {
        .pt.b = 9,
        .arr = { [2] = 77, 88 },
        .iv = -42
    };
    if (o.pt.a != 0 || o.pt.b != 9 || o.pt.c != 0) return 6;
    if (o.arr[0] != 0 || o.arr[1] != 0 || o.arr[2] != 77 || o.arr[3] != 88) return 7;
    if (o.iv != -42) return 8;

    return 42;
}
