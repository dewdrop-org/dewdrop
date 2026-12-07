#include <stddef.h>
#include <stdint.h>

extern uint8_t dh_options[];
extern uint8_t *dd_os_reserve(uint64_t size, uint32_t code);
extern uint8_t dd_os_commit(uint8_t *base, uint64_t size, uint32_t code);
extern uint8_t dd_os_release(uint8_t *base, uint64_t size);
extern uint64_t dh_source_short_key(uint32_t start, uint32_t stop);
extern uint64_t __real_dh_source_short_key_portable(uint32_t start, uint32_t stop);

enum {
    PAGE = 4096,
    WINDOW_BYTES = 32768,
    SOURCE_END = 76,
    WINDOWS = 96,
    RECENT = 128,
};

struct window {
    uint32_t start;
    uint32_t count;
    const uint8_t *bytes;
};

_Static_assert(sizeof(struct window) == 16, "compiler-host window descriptor");
_Static_assert(offsetof(struct window, bytes) == 8, "compiler-host pointer offset");

static volatile uint32_t fallbacks;

uint64_t __wrap_dh_source_short_key_portable(uint32_t start, uint32_t stop) {
    ++fallbacks;
    return __real_dh_source_short_key_portable(start, stop);
}

static void word_at(size_t offset, uint32_t word) {
    __builtin_memcpy(dh_options + offset, &word, sizeof(word));
}

static void set_window(unsigned index, uint32_t start, uint32_t count, const uint8_t *bytes) {
    const struct window descriptor = {start, count, bytes};
    __builtin_memcpy(dh_options + WINDOWS + index * sizeof(descriptor), &descriptor, sizeof(descriptor));
}

static void setup(struct window current, struct window previous, unsigned recent, uint32_t eof) {
    set_window(recent, current.start, current.count, current.bytes);
    set_window(recent ^ 1, previous.start, previous.count, previous.bytes);
    word_at(RECENT, recent);
    word_at(SOURCE_END, eof);
}

static int exact(uint32_t start, uint32_t stop, uint64_t expected, uint32_t slow) {
    fallbacks = 0;
    const uint64_t wrapped = dh_source_short_key(start, stop);
    if (wrapped != expected || fallbacks != slow) return 0;
    const uint64_t portable = __real_dh_source_short_key_portable(start, stop);
    return portable == expected && fallbacks == slow;
}

uint32_t dw_main(void) {
    uint8_t *a = dd_os_reserve(WINDOW_BYTES + PAGE, 0);
    uint8_t *b = dd_os_reserve(WINDOW_BYTES + PAGE, 0);
    if (!a || !b || !dd_os_commit(a, WINDOW_BYTES, 0) || !dd_os_commit(b, WINDOW_BYTES, 0)) return 1;
    const uint32_t start = WINDOW_BYTES - 8;
    const uint8_t name[8] = {'A', 'z', '0', '_', 'B', 'y', '9', 'X'};
    const struct window empty = {0, 0, NULL};
    uint64_t wanted = 0;
    for (unsigned count = 1; count <= 8; ++count) {
        wanted |= (uint64_t)name[count - 1] << (8 * (count - 1));
        for (unsigned i = 0; i < 8; ++i) a[start + i] = i < count ? name[i] : (uint8_t)(0xf0 + i);

        // Exactly eight readable bytes remain, ending at the guard page.
        const struct window full = {0, WINDOW_BYTES, a};
        setup(full, empty, count % 2, start + 8);
        if ((wanted >> 63) != 0 || !exact(start, start + count, wanted, 0)) return 10 + count;
        setup(empty, full, count % 2, start + 8);
        if (!exact(start, start + count, wanted, 1)) return 20 + count;

        // A short final token ends exactly at EOF and the protected page.
        for (unsigned i = 0; i < count; ++i) a[WINDOW_BYTES - count + i] = name[i];
        const struct window eof = {0, start + count, a + 8 - count};
        setup(eof, empty, count % 2, start + count);
        if (!exact(start, start + count, wanted, count < 8)) return 30 + count;

        // Even an eight-byte spelling takes the byte loop if split between
        // the two windows. Both fragments end at a protected page.
        if (count > 1) {
            const unsigned left = count / 2;
            const unsigned right = count - left;
            const uint32_t first = WINDOW_BYTES - left;
            for (unsigned i = 0; i < left; ++i) a[first + i] = name[i];
            for (unsigned i = 0; i < right; ++i) b[WINDOW_BYTES - right + i] = name[left + i];
            const struct window tail = {WINDOW_BYTES, right, b + WINDOW_BYTES - right};
            setup(full, tail, count % 2, first + count);
            if (!exact(first, first + count, wanted, 1)) return 40 + count;
        }
    }

    // The raw eight-byte accessor keeps bit 63 when the last byte has it.
    // For identifiers the lexical byte invariant makes that bit clear.
    for (unsigned i = 0; i < 8; ++i) a[start + i] = name[i];
    a[WINDOW_BYTES - 1] |= 0x80;
    const struct window arbitrary = {0, WINDOW_BYTES, a};
    setup(arbitrary, empty, 0, start + 8);
    if (!exact(start, start + 8, wanted | (UINT64_C(1) << 63), 0)) return 60;

    setup(empty, empty, 0, 0);
    if (!exact(start, start, 0, 0) || !exact(start, start - 1, 0, 0) ||
        !exact(start, start + 9, 0, 0) || !exact(UINT32_MAX, 0, 0, 0)) return 61;

    if (!dd_os_release(a, WINDOW_BYTES + PAGE) || !dd_os_release(b, WINDOW_BYTES + PAGE)) return 62;
    return 42;
}
