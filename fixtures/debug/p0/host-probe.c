typedef struct Pair { unsigned left, right; } Pair;

__attribute__((noinline)) unsigned bump(unsigned input) {
    Pair pair = {input, input * 2};
    return pair.left + pair.right;
}

#if defined(__wasm__)
unsigned entry(void) { return bump(7); }
#else
int main(void) { return bump(7); }
#endif
