// Wave 3 C99 Frontend Test 4: Loops, switch/fallthrough, Duff's device, goto/labels, static locals.

int counter(int delta) {
    static int total = 10;
    total += delta;
    return total;
}

int duff_sum(const int *src, int count) {
    int sum = 0;
    int n = (count + 3) / 4;
    switch (count % 4) {
        case 0: do { sum += *src++;
        case 3:      sum += *src++;
        case 2:      sum += *src++;
        case 1:      sum += *src++;
                } while (--n > 0);
    }
    return sum;
}

int switch_test(int x) {
    int r = 0;
    switch (x) {
        case 1:
        case 2:
            r += 10;
            // intentional fallthrough
        case 3:
            r += 5;
            break;
        default:
            r = 99;
            break;
        case 4:
            r = 40;
            break;
    }
    return r;
}

int goto_test(int n) {
    int acc = 0;
    int i = 0;
    if (n <= 0) goto done;
loop:
    acc += i;
    i++;
    if (i <= n) goto loop;
done:
    return acc;
}

// Regression: outer loop with an inner loop in the `else` arm whose body block
// is emitted after the outer loop's backedge. Hoisted static addresses used in
// the `then` arm must stay live across the inner loop via laminar loop closure.
static unsigned char laminar_buf[2048];
static unsigned int laminar_loop_liveness_test(void) {
    unsigned long long state = 0x2233445566778899ULL;
    unsigned int at = 0u;
    while (at < 2048u) {
        unsigned long long r = (state += 0x9e3779b97f4a7c15ULL);
        if (at < 64u || (r & 3ULL) == 0ULL) {
            laminar_buf[at++] = (unsigned char)('a' + ((r >> 2) & 3ULL));
        } else {
            unsigned int count = 8u + (unsigned int)((r >> 4) % 56ULL);
            unsigned int from = (unsigned int)((r >> 32) % (unsigned long long)at);
            for (unsigned int i = 0u; i < count && at < 2048u; i++) {
                laminar_buf[at++] = laminar_buf[from + i];
            }
        }
    }
    unsigned int hash = 0u;
    for (unsigned int i = 0u; i < 2048u; i++) {
        hash = hash * 131u + (unsigned int)laminar_buf[i];
    }
    return hash;
}

int main(void) {
    // Static local persistence across calls
    if (counter(5) != 15) return 1;
    if (counter(7) != 22) return 2;
    if (counter(-2) != 20) return 3;

    // Switch fallthrough & middle default
    if (switch_test(1) != 15 || switch_test(2) != 15 || switch_test(3) != 5) return 4;
    if (switch_test(4) != 40 || switch_test(99) != 99) return 5;

    // Duff's device
    int nums[10] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 };
    if (duff_sum(nums, 10) != 55) return 6;
    if (duff_sum(nums, 8) != 36) return 7;
    if (duff_sum(nums, 1) != 1) return 8;

    // Forward & backward goto
    if (goto_test(0) != 0 || goto_test(10) != 55) return 9;

    // Break, continue, nested block shadowing
    int sum = 0;
    for (int i = 0; i < 20; i++) {
        if (i % 2 == 0) continue;
        if (i > 11) break;
        {
            int tmp = i * 2;
            sum += tmp;
        }
    }
    // odd numbers 1,3,5,7,9,11 -> sum=36 -> *2 = 72
    if (sum != 72) return 10;

    // Laminar loop closure regression (must not clobber outer-loop hoisted static addr)
    if (laminar_loop_liveness_test() == 0u) return 11;

    return 42;
}
