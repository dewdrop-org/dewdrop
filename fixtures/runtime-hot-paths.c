#include <stddef.h>
#include <stdint.h>

extern uint8_t dh_options[];
extern uint8_t *dd_os_reserve(uint64_t size, uint32_t code);
extern uint8_t dd_os_commit(uint8_t *base, uint64_t size, uint32_t code);
extern uint8_t dd_os_release(uint8_t *base, uint64_t size);
extern uint64_t dd_os_write(uint32_t fd, const void *base, uint64_t count);
extern _Noreturn void dd_os_exit(uint32_t status);

extern uint32_t dd_mark_impl(void);
extern uint32_t dd_restore(uint32_t mark);
extern uint32_t dd_array(void);
extern uint32_t __real_dd_array(void);
extern uint32_t dd_array_u8(void);
extern uint32_t dd_object(uint32_t words, uint32_t arena);
extern uint32_t dd_push(uint32_t handle, uint32_t value);
extern uint32_t dd_get(uint32_t handle, uint32_t index);
extern uint32_t dd_set(uint32_t handle, uint32_t index, uint32_t value);
extern uint32_t dd_array_reserve(uint32_t handle, uint32_t capacity, uint32_t stride);
extern uint64_t dd_slot_probe(uint32_t handle);

extern uint32_t dh_source_brace_special(uint32_t start, uint32_t limit);
extern uint32_t __real_dh_source_brace_special(uint32_t start, uint32_t limit);
extern uint32_t probe_call_brace_special(uint32_t start, uint32_t limit, uint32_t *bad);

/* Offsets match runtime/checked/layout.md and runtime/driver/layout.md. */
#define PAGE 4096u
#define WINDOW_BYTES 32768u
#define SOURCE_END 76u
#define WINDOWS 96u
#define RECENT 128u

#define SCRATCH_SLOTS_OFF 512u
#define ARENA_SLOTS_OFF 8704u
#define LARGE_DATA_OFF 16896u
#define SMALL_DATA_OFF 82432u
#define ARENA_DATA_OFF 107008u
#define CONTEXT_BYTES 369152u
#define SLOT_BYTES_FLAG 0x20000000u

#define SLAB_16K 16384u
#define SLAB_128K 131072u
#define SLAB_256K 262144u
#define SLAB_CLASS4_BASE 42u
#define SLAB_COUNTS_OFF 352u
#define SLAB_PJIT_BYTES_OFF 372u
#define SLAB_PJIT_PAGE_OFF 376u

struct window {
    uint32_t start;
    uint32_t count;
    const uint8_t *bytes;
};

_Static_assert(sizeof(struct window) == 16, "window descriptor size");
_Static_assert(offsetof(struct window, bytes) == 8, "window pointer offset");

static volatile uint32_t dd_array_fallbacks;
static volatile uint32_t intercept_dd_array_fallback;
static volatile uint32_t brace_fallbacks;
static volatile uint32_t brace_fallback_start;

uint32_t probe_dd_array_fallback(void) {
    ++dd_array_fallbacks;
    if (intercept_dd_array_fallback) return UINT32_MAX;
    return __real_dd_array();
}

uint32_t probe_brace_fallback(uint32_t start, uint32_t limit) {
    ++brace_fallbacks;
    brace_fallback_start = start;
    return __real_dh_source_brace_special(start, limit);
}

static uint32_t load_u32(const uint8_t *p) {
    uint32_t v;
    __builtin_memcpy(&v, p, sizeof(v));
    return v;
}

static uint64_t load_u64(const uint8_t *p) {
    uint64_t v;
    __builtin_memcpy(&v, p, sizeof(v));
    return v;
}

static void store_u32(uint8_t *p, uint32_t v) {
    __builtin_memcpy(p, &v, sizeof(v));
}

static void store_u64(uint8_t *p, uint64_t v) {
    __builtin_memcpy(p, &v, sizeof(v));
}

static int bytes_eq(const uint8_t *a, const uint8_t *b, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        if (a[i] != b[i]) return 0;
    }
    return 1;
}

static int all_zero(const uint8_t *p, size_t n) {
    uint32_t acc = 0;
    for (size_t i = 0; i < n; ++i) acc |= p[i];
    return acc == 0;
}

static _Noreturn void fail_at(uint32_t code, const char *msg) {
    size_t len = 0;
    while (msg[len] != '\0') ++len;
    (void)dd_os_write(2, msg, (uint64_t)len);
    (void)dd_os_write(2, "\n", 1);
    dd_os_exit(code);
}

/* Exit status 42 is reserved for success; all failure codes stay != 42. */
#define CHECK(cond, code, msg) do { if (!(cond)) fail_at((code), (msg)); } while (0)

static uint32_t arena_word(uint32_t i) {
    return 0xA0000000u ^ (i * 0x01030507u + 0x13579BDFu);
}

static uint32_t slot_word(uint32_t h, uint32_t k) {
    return (h << 24) ^ (k * 0x0013579Bu + 0x005A3C11u);
}

static uint32_t dirty_word(uint32_t tag, uint32_t i) {
    /* Bit 7 set in every byte guarantees zero 0x00 bytes across the slab. */
    return 0x80808080u | ((i + tag) * 2654435761u);
}

static void check_slot_neighbors(const uint32_t *neighbors, unsigned count,
                                 uint32_t arena0, const uint8_t *sa0,
                                 const uint8_t *sa0_snap, uint32_t code_base) {
    for (unsigned n = 0; n < count; ++n) {
        const uint8_t *sn = (const uint8_t *)(uintptr_t)dd_slot_probe(neighbors[n]);
        CHECK(load_u32(sn) == 32u && load_u64(sn + 24) == 0, code_base, "slot255: neighbor spilled");
        for (uint32_t k = 0; k < 32u; ++k) {
            CHECK(dd_get(neighbors[n], k) == slot_word(neighbors[n], k),
                  code_base + 1u, "slot255: neighbor corrupted");
        }
    }
    CHECK(bytes_eq(sa0, sa0_snap, 32), code_base + 2u, "slot255: arena0 descriptor corrupted");
    for (uint32_t i = 0; i < 256u; ++i) {
        CHECK(dd_get(arena0, i) == arena_word(i), code_base + 3u, "slot255: arena0 data corrupted");
    }
}

static uint8_t *check_slot_255(void) {
    uint32_t mark0 = dd_mark_impl();
    CHECK(mark0 == 0, 10, "slot255: expected empty scratch stack");

    /* Arena slot 0 sits immediately after scratch slot 255 in both the
     * descriptor table (+8704) and inline buffer region (+107008). */
    uint32_t arena0 = dd_object(256, 1);
    CHECK(arena0 == 0x80000000u, 11, "slot255: unexpected arena0 handle");
    for (uint32_t i = 0; i < 256u; ++i) (void)dd_set(arena0, i, arena_word(i));

    dd_array_fallbacks = 0;
    for (uint32_t i = 0; i < 256u; ++i) {
        CHECK(dd_array() == i, 12, "slot255: unexpected scratch handle");
    }
    CHECK(dd_array_fallbacks == 0, 13, "slot255: __wrap_dd_array fell back");

    /* Positive trigger: handle 256 must reach the redirected __real_dd_array tail. */
    intercept_dd_array_fallback = 1;
    CHECK(dd_array() == UINT32_MAX && dd_array_fallbacks == 1,
          14, "slot255: __wrap_dd_array overflow did not hit fallback");
    intercept_dd_array_fallback = 0;

    uint8_t *ctx = (uint8_t *)(uintptr_t)dd_slot_probe(0) - SCRATCH_SLOTS_OFF;
    CHECK(((uintptr_t)ctx & 63u) == 0, 15, "slot255: context not 64-byte aligned");
    CHECK(load_u32(ctx) == 256u && load_u32(ctx + 4) == 1u, 16, "slot255: bad context header");

    const uint8_t *s63 = (const uint8_t *)(uintptr_t)dd_slot_probe(63);
    const uint8_t *s64 = (const uint8_t *)(uintptr_t)dd_slot_probe(64);
    const uint8_t *s254 = (const uint8_t *)(uintptr_t)dd_slot_probe(254);
    const uint8_t *s255 = (const uint8_t *)(uintptr_t)dd_slot_probe(255);
    const uint8_t *sa0 = (const uint8_t *)(uintptr_t)dd_slot_probe(arena0);
    const uint8_t *inline255 = ctx + SMALL_DATA_OFF + 191u * 128u;

    CHECK(s255 + 32 == sa0 && sa0 == ctx + ARENA_SLOTS_OFF, 17, "slot255: descriptor adjacency");
    CHECK(load_u32(s63 + 12) == 256u &&
          load_u64(s63 + 16) == (uintptr_t)(ctx + LARGE_DATA_OFF + 63u * 1024u),
          18, "slot255: slot 63 layout");
    CHECK(load_u32(s64 + 12) == 32u && load_u64(s64 + 16) == (uintptr_t)(ctx + SMALL_DATA_OFF),
          19, "slot255: slot 64 cap != 32");
    CHECK(load_u32(s254 + 12) == 32u && load_u64(s254 + 16) == (uintptr_t)(inline255 - 128u),
          20, "slot255: slot 254 layout");
    CHECK(load_u32(s255 + 12) == 32u && load_u64(s255 + 16) == (uintptr_t)inline255 &&
          load_u64(s255 + 24) == 0 && ((uintptr_t)inline255 & 63u) == 0,
          21, "slot255: slot 255 inline layout/alignment");
    CHECK(inline255 + 128u == ctx + ARENA_DATA_OFF &&
          load_u64(sa0 + 16) == (uintptr_t)(ctx + ARENA_DATA_OFF) &&
          load_u32(sa0) == 256u && load_u32(sa0 + 12) == 256u && load_u64(sa0 + 24) == 0,
          22, "slot255: arena0 adjacency");

    uint8_t sa0_snap[32];
    __builtin_memcpy(sa0_snap, sa0, 32);

    const uint32_t neighbors[3] = {64u, 253u, 254u};
    for (unsigned n = 0; n < 3u; ++n) {
        for (uint32_t k = 0; k < 32u; ++k) (void)dd_push(neighbors[n], slot_word(neighbors[n], k));
    }
    for (uint32_t k = 0; k < 32u; ++k) (void)dd_push(255, slot_word(255, k));

    CHECK(load_u32(s255) == 32u && load_u32(s255 + 12) == 32u &&
          load_u64(s255 + 16) == (uintptr_t)inline255 && load_u64(s255 + 24) == 0,
          23, "slot255: spilled before word 33");
    for (uint32_t k = 0; k < 32u; ++k) {
        CHECK(dd_get(255, k) == slot_word(255, k), 24, "slot255: inline word mismatch");
    }
    check_slot_neighbors(neighbors, 3u, arena0, sa0, sa0_snap, 25u);

    /* Word 33 must migrate slot 255 to a mapped 16 KiB slab without disturbing neighbors. */
    (void)dd_push(255, slot_word(255, 32));
    uint64_t grown = load_u64(s255 + 16);
    CHECK(load_u32(s255) == 33u && load_u64(s255 + 24) == SLAB_16K &&
          load_u32(s255 + 12) == SLAB_16K / 4u &&
          grown != (uintptr_t)inline255 && (grown & 63u) == 0,
          29, "slot255: word 33 did not grow into aligned 16 KiB slab");
    for (uint32_t k = 0; k < 33u; ++k) {
        CHECK(dd_get(255, k) == slot_word(255, k), 30, "slot255: grown word mismatch");
    }
    check_slot_neighbors(neighbors, 3u, arena0, sa0, sa0_snap, 31u);
    CHECK(load_u32(ctx) == 256u && load_u32(ctx + 4) == 1u,
          35, "slot255: context header corrupted after grow");

    /* Reusing slot 255 as Array<U8> after dirty inline words must zero all 128 inline bytes. */
    (void)dd_restore(255);
    uint32_t b255 = dd_array_u8();
    CHECK(b255 == 255u && load_u64(s255 + 16) == (uintptr_t)inline255 &&
          load_u32(s255 + 12) == 64u && load_u64(s255 + 24) == 0 &&
          all_zero(inline255, 128),
          36, "slot255: inline byte reuse not zeroed");
    CHECK(dd_get(254, 31) == slot_word(254, 31) && dd_get(arena0, 0) == arena_word(0),
          37, "slot255: inline byte zeroing clobbered neighbor");

    (void)dd_restore(mark0);
    CHECK(load_u32(ctx) == 0, 38, "slot255: scratch stack not restored");
    return ctx;
}

static uint64_t alloc_dirty_256k_words(uint32_t tag) {
    uint32_t w = dd_array();
    CHECK(dd_array_reserve(w, SLAB_256K / 4u, 1) == 1u, 40, "slab256k: word reserve failed");
    for (uint32_t i = 0; i < SLAB_256K / 4u; ++i) (void)dd_push(w, dirty_word(tag, i));
    const uint8_t *sw = (const uint8_t *)(uintptr_t)dd_slot_probe(w);
    uint64_t base = load_u64(sw + 16);
    CHECK(load_u32(sw) == SLAB_256K / 4u && load_u64(sw + 24) == SLAB_256K && (base & 63u) == 0,
          41, "slab256k: unexpected word slab geometry");
    return base;
}

static void check_dirty_256k_slab_reuse(uint8_t *ctx) {
    uint8_t *spare = ctx + CONTEXT_BYTES;
    const uint8_t *cls4_slots = spare + SLAB_CLASS4_BASE * 8u;
    const uint8_t *cls4_cnt = spare + SLAB_COUNTS_OFF + 4u * 4u;
    CHECK(load_u32(cls4_cnt) == 0, 43, "slab256k: expected empty class 4");
    CHECK(load_u32(spare + SLAB_PJIT_BYTES_OFF) == 0 && load_u64(spare + SLAB_PJIT_PAGE_OFF) == 0,
          44, "slab256k: unexpected initial PJIT metadata");

    /* Guard both counts[0..1] (+352..+359, full 8-byte slot-44 overrun span)
     * and adjacent PJIT fields (+372..+383) against overrun. */
    const uint32_t pjit_bytes_guard = 0x5A5A5A5Au;
    const uint64_t pjit_page_guard = UINT64_C(0x0102030405060708);
    store_u32(spare + SLAB_PJIT_BYTES_OFF, pjit_bytes_guard);
    store_u64(spare + SLAB_PJIT_PAGE_OFF, pjit_page_guard);
    uint64_t c01_before = load_u64(spare + SLAB_COUNTS_OFF);

    /* Path A: direct inline -> 256 KiB byte reserve reuses dirty class-4 word slab. */
    uint32_t m = dd_mark_impl();
    uint64_t slab_a = alloc_dirty_256k_words(1);
    (void)dd_restore(m);
    CHECK(load_u32(cls4_cnt) == 1u && load_u64(cls4_slots) == (slab_a | 1u),
          45, "slab256k: dirty word slab not cached in class 4 with dirty bit");

    m = dd_mark_impl();
    uint32_t b = dd_array_u8();
    const uint8_t prefix[5] = {0x11, 0x22, 0x33, 0x44, 0x55};
    for (uint32_t i = 0; i < 5u; ++i) (void)dd_push(b, prefix[i]);
    CHECK(dd_array_reserve(b, SLAB_256K - 64u, 1) == 1u, 46, "slab256k: byte reserve failed");
    const uint8_t *sb = (const uint8_t *)(uintptr_t)dd_slot_probe(b);
    const uint8_t *bdata = (const uint8_t *)(uintptr_t)load_u64(sb + 16);
    CHECK((uint64_t)(uintptr_t)bdata == slab_a && load_u64(sb + 24) == SLAB_256K &&
          load_u32(sb + 12) == SLAB_256K - 64u && load_u32(sb) == 5u &&
          (load_u32(sb + 4) & SLOT_BYTES_FLAG) != 0 && load_u32(cls4_cnt) == 0,
          47, "slab256k: direct byte reserve did not reuse warm class-4 slab");
    for (uint32_t i = 0; i < 5u; ++i) {
        CHECK(dd_get(b, i) == prefix[i] && bdata[i] == prefix[i], 48, "slab256k: prefix mismatch");
    }
    CHECK(all_zero(bdata + 5, SLAB_256K - 5u), 49, "slab256k: stale word bytes leaked on direct reuse");
    (void)dd_restore(m);
    CHECK(load_u32(cls4_cnt) == 1u && load_u64(cls4_slots) == slab_a,
          50, "slab256k: released byte slab should be cached clean (bit 0 clear)");
    CHECK(all_zero((const uint8_t *)(uintptr_t)slab_a, 5),
          51, "slab256k: released byte slab prefix not zeroed");

    /* Path B: fill 3 dirty 256 KiB word slabs (verify cap == 2), then grow a
     * mapped 128 KiB Array<U8> into 256 KiB through expand_slot's warm swap. */
    m = dd_mark_impl();
    uint64_t w1 = alloc_dirty_256k_words(10);
    uint64_t w2 = alloc_dirty_256k_words(20);
    uint64_t w3 = alloc_dirty_256k_words(30);
    CHECK(w1 == slab_a && w2 != w1 && w3 != w1 && w3 != w2, 52, "slab256k: unexpected slab addresses");
    (void)dd_restore(m);
    CHECK(load_u32(cls4_cnt) == 2u &&
          load_u64(cls4_slots) == (w3 | 1u) &&
          load_u64(cls4_slots + 8) == (w2 | 1u),
          53, "slab256k: class-4 cap=2 LIFO mismatch");
    CHECK(load_u64(spare + SLAB_COUNTS_OFF) == c01_before, 54, "slab256k: counts[0..1] corrupted");

    m = dd_mark_impl();
    uint32_t b2 = dd_array_u8();
    const uint32_t cap128 = SLAB_128K - 64u;
    CHECK(dd_array_reserve(b2, cap128, 1) == 1u, 55, "slab256k: 128 KiB byte reserve failed");
    const uint8_t *sb2 = (const uint8_t *)(uintptr_t)dd_slot_probe(b2);
    CHECK(load_u64(sb2 + 24) == SLAB_128K && load_u32(sb2 + 12) == cap128,
          56, "slab256k: expected 128 KiB byte slab");
    for (uint32_t i = 0; i <= cap128; ++i) (void)dd_push(b2, (i & 0x7fu) + 1u);
    const uint8_t *b2data = (const uint8_t *)(uintptr_t)load_u64(sb2 + 16);
    CHECK((uint64_t)(uintptr_t)b2data == w2 && load_u64(sb2 + 24) == SLAB_256K &&
          load_u32(sb2 + 12) == SLAB_256K - 64u && load_u32(sb2) == cap128 + 1u &&
          load_u32(cls4_cnt) == 1u,
          57, "slab256k: 128->256 KiB expand_slot did not reuse warm class-4 slab");
    for (uint32_t i = 0; i <= cap128; ++i) {
        CHECK(b2data[i] == (uint8_t)((i & 0x7fu) + 1u), 58, "slab256k: live byte mismatch after swap");
    }
    CHECK(dd_get(b2, 0) == 1u && dd_get(b2, cap128) == ((cap128 & 0x7fu) + 1u),
          59, "slab256k: dd_get mismatch after swap");
    CHECK(all_zero(b2data + cap128 + 1u, SLAB_256K - (cap128 + 1u)),
          60, "slab256k: stale word bytes leaked on 128->256 KiB swap");
    (void)dd_restore(m);

    CHECK(load_u64(spare + SLAB_COUNTS_OFF) == c01_before, 61, "slab256k: counts[0..1] corrupted after swap");
    CHECK(load_u32(spare + SLAB_PJIT_BYTES_OFF) == pjit_bytes_guard &&
          load_u64(spare + SLAB_PJIT_PAGE_OFF) == pjit_page_guard,
          62, "slab256k: PJIT metadata corrupted");
    /* Restore zero so checked_finish_scratch does not release the sentinel. */
    store_u32(spare + SLAB_PJIT_BYTES_OFF, 0);
    store_u64(spare + SLAB_PJIT_PAGE_OFF, 0);
}

static void set_window(unsigned index, struct window w) {
    __builtin_memcpy(dh_options + WINDOWS + index * sizeof(w), &w, sizeof(w));
}

static void setup_windows(struct window cur, struct window prev, unsigned recent, uint32_t eof) {
    set_window(recent, cur);
    set_window(recent ^ 1u, prev);
    store_u32(dh_options + RECENT, recent);
    store_u32(dh_options + SOURCE_END, eof);
}

static int is_brace_special(uint8_t b) {
    return b == 123 || b == 125 || b == 34 || b == 47 || b == 39;
}

static void expect_brace(struct window cur, struct window prev, unsigned recent,
                         uint32_t start, uint32_t limit, uint32_t expected,
                         uint32_t expected_slow, int check_abi, const char *msg) {
    uint32_t eof = limit > start ? limit : start;
    setup_windows(cur, prev, recent, eof);
    brace_fallbacks = 0;
    brace_fallback_start = 0;
    uint32_t bad = 0;
    uint32_t got = check_abi ? probe_call_brace_special(start, limit, &bad)
                             : dh_source_brace_special(start, limit);
    CHECK(bad == 0, 71, "brace: callee-saved register clobbered");
    CHECK(got == expected && brace_fallbacks == expected_slow, 72, msg);
    setup_windows(cur, prev, recent, eof);
    uint32_t ref = __real_dh_source_brace_special(start, limit);
    CHECK(ref == expected, 73, "brace: portable mismatch");
}

static void check_brace_special(uint8_t *a, uint8_t *b) {
    static const uint8_t specials[5] = {'{', '}', '"', '/', '\''};
    const struct window empty = {0, 0, NULL};

    /* 1. Every byte value 0..255 in SSE2 lanes and scalar tails. */
    static const uint32_t probe_lens[3] = {48u, 33u, 7u};
    static const uint32_t probe_offs[7] = {0u, 7u, 15u, 16u, 31u, 32u, 3u};
    for (unsigned p = 0; p < 7u; ++p) {
        uint32_t len = p < 5u ? probe_lens[0] : (p == 5u ? probe_lens[1] : probe_lens[2]);
        uint32_t off = probe_offs[p];
        uint8_t *buf = a + WINDOW_BYTES - len;
        for (uint32_t i = 0; i < len; ++i) buf[i] = 'a';
        for (unsigned v = 0; v < 256u; ++v) {
            buf[off] = (uint8_t)v;
            struct window w = {100u, len, buf};
            uint32_t exp = 100u + (is_brace_special((uint8_t)v) ? off : len);
            expect_brace(w, empty, v & 1u, 100u, 100u + len, exp, 0, 0,
                         "brace: 256-byte classification mismatch");
        }
    }

    /* 2. All lengths 0..64 right-aligned at the PROT_NONE guard page (covers
     *    all 16 pointer alignments, 0..15 tail lengths, and exact multiples of 16). */
    static const uint8_t filler[8] = {'\n', '\r', '\\', 0x00, 0x79, 0x7f, 0x26, 0xfe};
    for (uint32_t len = 0; len <= 64u; ++len) {
        uint8_t *buf = a + WINDOW_BYTES - len;
        for (uint32_t i = 0; i < len; ++i) buf[i] = filler[i & 7u];
        uint32_t base = (len & 1u) ? 1000u : 0u;
        struct window w = {base, len, buf};
        expect_brace(w, empty, len & 1u, base, base + len, base + len,
                     len == 0 ? 1u : 0u, 1, "brace: no-match guard-page mismatch");
        for (unsigned s = 0; s < 5u; ++s) {
            for (uint32_t pos = 0; pos < len; ++pos) {
                uint8_t saved = buf[pos];
                buf[pos] = specials[s];
                int abi = (pos == 0 || pos == 15u || pos == 16u || pos + 1u == len);
                expect_brace(w, empty, (len + s) & 1u, base, base + len, base + pos,
                             0, abi, "brace: single-hit guard-page mismatch");
                buf[pos] = saved;
            }
        }
        /* Multiple hits in the same and next chunk must pick the lowest index. */
        if (len >= 2u) {
            for (uint32_t pos = 0; pos + 1u < len && pos < 32u; ++pos) {
                uint8_t s0 = buf[pos], s1 = buf[pos + 1u], sl = buf[len - 1u];
                buf[pos] = specials[pos % 5u];
                buf[pos + 1u] = specials[(pos + 1u) % 5u];
                buf[len - 1u] = '}';
                expect_brace(w, empty, 0, base, base + len, base + pos,
                             0, 0, "brace: earliest-hit mismatch");
                buf[pos] = s0;
                buf[pos + 1u] = s1;
                buf[len - 1u] = sl;
            }
        }
    }

    /* 3. Special bytes at and just past `limit` inside a larger window must be
     *    ignored (checking `len + 1` catches scanning past `limit`). */
    uint8_t *buf64 = a + WINDOW_BYTES - 64u;
    for (uint32_t i = 0; i < 64u; ++i) buf64[i] = 'z';
    for (uint32_t len = 1u; len <= 48u; ++len) {
        struct window w = {500u, 64u, buf64};
        buf64[len] = specials[len % 5u];
        expect_brace(w, empty, 0, 500u, 500u + len, 500u + len, 0, 0,
                     "brace: mismatch with special at limit");
        buf64[len] = 'z';
        buf64[len + 1u] = specials[len % 5u];
        expect_brace(w, empty, 0, 500u, 500u + len, 500u + len, 0, 0,
                     "brace: matched byte past limit");
        buf64[len + 1u] = 'z';
    }

    /* 4. Unaligned start offsets inside a window, start >= limit, and U32_MAX edge. */
    for (uint32_t off = 0; off < 16u; ++off) {
        buf64[off + 31u] = '\'';
        struct window w = {0u, 64u, buf64};
        expect_brace(w, empty, 1, off, 64u, off + 31u, 0, 0, "brace: unaligned start mismatch");
        buf64[off + 31u] = 'z';
    }
    expect_brace(empty, empty, 0, 10u, 9u, 10u, 1, 1, "brace: start > limit");
    expect_brace(empty, empty, 0, UINT32_MAX, 0u, UINT32_MAX, 1, 1, "brace: U32_MAX > 0");
    static const uint32_t edge_lens[9] = {1u, 15u, 16u, 17u, 31u, 32u, 33u, 48u, 64u};
    for (unsigned i = 0; i < 9u; ++i) {
        uint32_t len = edge_lens[i];
        uint32_t start = UINT32_MAX - len;
        uint8_t *buf = a + WINDOW_BYTES - len;
        for (uint32_t k = 0; k < len; ++k) buf[k] = 'm';
        struct window w = {start, len, buf};
        expect_brace(w, empty, 0, start, UINT32_MAX, UINT32_MAX, 0, 1,
                     "brace: U32_MAX no-match");
        buf[len - 1u] = '/';
        expect_brace(w, empty, 0, start, UINT32_MAX, UINT32_MAX - 1u, 0, 1,
                     "brace: U32_MAX last-byte match");
    }
    /* Window whose start + count wraps U32 to 0 (with start >= win.start) falls back cleanly. */
    {
        uint8_t *buf = a + WINDOW_BYTES - 16u;
        for (uint32_t k = 0; k < 16u; ++k) buf[k] = 'q';
        buf[14] = '{';
        struct window w = {0xfffffff0u, 16u, buf};
        expect_brace(w, empty, 0, 0xfffffff0u, UINT32_MAX, 0xfffffffeu, 1, 1,
                     "brace: wrapped window end");
    }

    /* 5. Split across two windows, both ending at PROT_NONE guard pages. */
    static const uint32_t left_lens[7] = {1u, 15u, 16u, 17u, 31u, 32u, 33u};
    const uint32_t rlen = 17u;
    uint8_t *rbuf = b + WINDOW_BYTES - rlen;
    for (unsigned i = 0; i < 7u; ++i) {
        uint32_t llen = left_lens[i];
        uint8_t *lbuf = a + WINDOW_BYTES - llen;
        for (uint32_t k = 0; k < llen; ++k) lbuf[k] = 'L';
        for (uint32_t k = 0; k < rlen; ++k) rbuf[k] = 'R';
        struct window lw = {WINDOW_BYTES - llen, llen, lbuf};
        struct window rw = {WINDOW_BYTES, rlen, rbuf};
        uint32_t start = WINDOW_BYTES - llen;
        uint32_t limit = WINDOW_BYTES + rlen;

        expect_brace(lw, rw, i & 1u, start, limit, limit, 1, 1, "brace: split no-match");
        CHECK(brace_fallback_start == WINDOW_BYTES, 74, "brace: split fallback start != window end");

        lbuf[llen - 1u] = '{';
        expect_brace(lw, rw, i & 1u, start, limit, WINDOW_BYTES - 1u, 0, 1,
                     "brace: split left-last hit");
        lbuf[llen - 1u] = 'L';

        rbuf[0] = '}';
        rbuf[16] = '"';
        expect_brace(lw, rw, i & 1u, start, limit, WINDOW_BYTES, 1, 1,
                     "brace: split right-first hit");
        CHECK(brace_fallback_start == WINDOW_BYTES, 75, "brace: split right-first start != window end");

        rbuf[0] = 'R';
        expect_brace(lw, rw, i & 1u, start, limit, WINDOW_BYTES + 16u, 1, 1,
                     "brace: split right-last hit");
    }
    setup_windows(empty, empty, 0, 0);
}

uint32_t dw_main(void) {
    uint8_t *ctx = check_slot_255();
    check_dirty_256k_slab_reuse(ctx);

    uint8_t *a = dd_os_reserve(WINDOW_BYTES + PAGE, 0);
    uint8_t *b = dd_os_reserve(WINDOW_BYTES + PAGE, 0);
    CHECK(a && b && dd_os_commit(a, WINDOW_BYTES, 0) && dd_os_commit(b, WINDOW_BYTES, 0),
          70, "probe: guard-page allocation failed");
    check_brace_special(a, b);
    CHECK(dd_os_release(a, WINDOW_BYTES + PAGE) && dd_os_release(b, WINDOW_BYTES + PAGE),
          90, "probe: guard-page release failed");
    return 42;
}
