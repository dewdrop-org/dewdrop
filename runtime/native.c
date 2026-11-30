#define _GNU_SOURCE
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <sys/mman.h>
#include <unistd.h>

enum { ROOTS = 8, PAGE = 65536, ARRAYS = 64, ITEMS = 256, MAX_DEPTH = 32,
       ARENA_SLOTS = 256, RECURSION_LIMIT = 64 };
#define ARENA_HANDLE (UINT32_C(1) << 31)
typedef struct { uint32_t length, data[ITEMS]; } Slot;

typedef uint32_t (*entry_fn)(uint32_t);
typedef struct {
    uint8_t *data;
    uint32_t count, stride, capacity;
    size_t committed, reserved;
} Root;
typedef struct {
    uint8_t *data;
    size_t size;
    bool ready, published, leased;
} CodePage;
typedef struct {
    CodePage code;
    uint32_t code_serial;
    Root roots[ROOTS];
    bool armed[MAX_DEPTH];
    uint32_t depth, top, arena_top, recursion;
    Slot scratch[ARRAYS], arena[ARENA_SLOTS];
    uint8_t output[PAGE];
    size_t written;
} Context;

static _Thread_local Context *active;

extern uint32_t dw_run(uint32_t) __attribute__((weak));
extern uint32_t dw_main(void) __attribute__((weak));
extern uint32_t dw_on_event(uint32_t) __attribute__((weak));
extern uint32_t dw_bridge_entry(uint32_t) __attribute__((weak));
extern uint32_t dd_bridge(entry_fn, uint32_t);
_Noreturn void dd_alignment_trap(void);

static _Noreturn void trap(const char *reason) {
    fprintf(stderr, "trap: %s\n", reason);
    // The profile has no nonlocal unwinding or reuse after a native trap.
    exit(70);
}

_Noreturn void dd_alignment_trap(void) { trap("misaligned stack at native call"); }

static Context *context(void) {
    if (!active) trap("no active context on this thread");
    return active;
}

static Root *root_at(uint32_t root) {
    if (root >= ROOTS) trap("invalid root");
    return &context()->roots[root];
}

uint32_t dd_reserve(uint32_t root, uint32_t stride, uint32_t capacity) {
    Root *tape = root_at(root);
    uint64_t bytes = (uint64_t)stride * capacity;
    if (!stride || !capacity || bytes > 32 * PAGE)
        trap("root extent overflow");
    if (!tape->data) {
        size_t reserved = (size_t)((bytes + PAGE - 1) / PAGE * PAGE);
        void *mapping = mmap(NULL, reserved, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (mapping == MAP_FAILED) trap("root reservation failed");
        *tape = (Root){.data = mapping, .stride = stride, .capacity = capacity,
                       .reserved = reserved};
    }
    if (tape->stride != stride || tape->capacity != capacity)
        trap("root layout changed");
    if (tape->count >= capacity) trap("root capacity exhausted");
    size_t offset = (size_t)tape->count * stride;
    size_t next = (offset + stride + PAGE - 1) / PAGE * PAGE;
    if (next > tape->committed) {
        if (mprotect(tape->data + tape->committed, next - tape->committed,
                     PROT_READ | PROT_WRITE) != 0)
            trap("root commit failed");
        tape->committed = next;
    }
    memset(tape->data + offset, 0, stride);
    return tape->count++;
}

uint32_t dd_check(uint32_t root, uint32_t id) {
    if (id >= root_at(root)->count) trap("invalid record ID");
    return id;
}

static uint8_t *record_at(uint32_t root, uint32_t id, uint32_t stride) {
    dd_check(root, id);
    Root *tape = root_at(root);
    if (stride != tape->stride) trap("root stride mismatch");
    return tape->data + (size_t)id * stride;
}

uint8_t *dd_field_address(uint32_t root, uint32_t id, uint32_t stride,
                         uint32_t offset, uint32_t width) {
    if ((width != 1 && width != 2 && width != 4) || width > stride ||
        offset > stride - width)
        trap("invalid field extent");
    return record_at(root, id, stride) + offset;
}

uint32_t dd_length(uint32_t root) { return root_at(root)->count; }

uint32_t dd_emit(uint32_t root, uint32_t id, uint32_t stride) {
    Context *ctx = context();
    const uint8_t *record = record_at(root, id, stride);
    if (stride > sizeof(ctx->output) - ctx->written) trap("output capacity exhausted");
    memcpy(ctx->output + ctx->written, record, stride);
    ctx->written += stride;
    return 0;
}

uint32_t dd_recur_enter(void) {
    Context *ctx = context();
    if (ctx->recursion == RECURSION_LIMIT) trap("recursion limit exhausted");
    return ++ctx->recursion;
}

uint32_t dd_recur_leave(void) {
    Context *ctx = context();
    if (!ctx->recursion) trap("unmatched recursive frame");
    return --ctx->recursion;
}

uint32_t dd_mark_impl(void) { return context()->top; }

uint32_t dd_restore(uint32_t mark) {
    Context *ctx = context();
    if (mark > ctx->top) trap("invalid scratch mark");
    ctx->top = mark;
    return 0;
}

uint32_t dd_array(void) {
    Context *ctx = context();
    if (ctx->top == ARRAYS) trap("scratch capacity exhausted");
    ctx->scratch[ctx->top].length = 0;
    return ctx->top++;
}

static Slot *slot_at(uint32_t handle) {
    Context *ctx = context();
    if (handle & ARENA_HANDLE) {
        uint32_t index = handle & ~ARENA_HANDLE;
        if (index >= ctx->arena_top) trap("expired aggregate handle");
        return &ctx->arena[index];
    }
    if (handle >= ctx->top) trap("expired array handle");
    return &ctx->scratch[handle];
}

uint32_t dd_object(uint32_t words, uint32_t arena) {
    if (words > ITEMS) trap("aggregate is too large");
    uint32_t handle;
    if (arena) {
        Context *ctx = context();
        if (ctx->arena_top == ARENA_SLOTS) trap("recursive aggregate arena exhausted");
        handle = ARENA_HANDLE | ctx->arena_top++;
    } else {
        handle = dd_array();
    }
    Slot *slot = slot_at(handle);
    memset(slot->data, 0, words * sizeof(uint32_t));
    slot->length = words;
    return handle;
}

uint32_t dd_array_length(uint32_t id) { return slot_at(id)->length; }

uint32_t dd_replace(uint32_t to, uint32_t from) {
    Slot *target = slot_at(to);
    const Slot *source = slot_at(from);
    if (target != source) memcpy(target->data, source->data, source->length * sizeof(uint32_t));
    target->length = source->length;
    return to;
}

uint32_t dd_copy(uint32_t from) {
    uint32_t words = slot_at(from)->length;
    uint32_t dest = from & ARENA_HANDLE ? dd_object(words, 1) : dd_array();
    return dd_replace(dest, from);
}

uint32_t dd_region(uint32_t to, uint32_t offset, uint32_t from, uint32_t origin, uint32_t words) {
    Slot *target = slot_at(to);
    const Slot *source = slot_at(from);
    if (offset > target->length || origin > source->length || words > target->length - offset ||
        words > source->length - origin)
        trap("invalid aggregate field extent");
    memmove(target->data + offset, source->data + origin, words * sizeof(uint32_t));
    return 0;
}

uint32_t dd_div(uint32_t left, uint32_t right, uint32_t is_signed) {
    if (!right) trap("division by zero");
    if (!is_signed) return left / right;
    int64_t quotient = (int64_t)(int32_t)left / (int32_t)right;
    if (quotient > INT32_MAX) trap("signed division overflow");
    return (uint32_t)quotient;
}

uint32_t dd_rem(uint32_t left, uint32_t right, uint32_t is_signed) {
    if (!right) trap("division by zero");
    if (!is_signed) return left % right;
    return (uint32_t)((int64_t)(int32_t)left % (int32_t)right);
}

uint32_t dd_power(uint32_t base, uint32_t exponent, uint32_t is_signed) {
    if (is_signed && exponent > INT32_MAX) trap("negative integer exponent");
    uint32_t result = 1;
    while (exponent) {
        if (exponent & 1) result *= base;
        exponent >>= 1;
        base *= base;
    }
    return result;
}

uint64_t dd_power64(uint64_t base, uint64_t exponent, uint32_t is_signed) {
    if (is_signed && exponent > INT64_MAX) trap("negative integer exponent");
    uint64_t result = 1;
    while (exponent) {
        if (exponent & 1) result *= base;
        exponent >>= 1;
        base *= base;
    }
    return result;
}

uint32_t dd_numeric_trap(uint32_t reason) {
    if (reason == 0) trap("division by zero");
    if (reason == 1) trap("signed division overflow");
    if (reason == 2) trap("null reference");
    if (reason == 3) trap("byte index out of bounds");
    if (reason == 4) trap("assertion failed");
    trap("invalid check failure");
}

uint32_t dd_get(uint32_t id, uint32_t index) {
    const Slot *slot = slot_at(id);
    if (index >= slot->length) trap("array index out of bounds");
    return slot->data[index];
}

uint32_t dd_set(uint32_t id, uint32_t index, uint32_t value) {
    Slot *slot = slot_at(id);
    if (index >= slot->length) trap("array index out of bounds");
    return slot->data[index] = value;
}

uint32_t dd_push(uint32_t id, uint32_t value) {
    Slot *slot = slot_at(id);
    if (slot->length == ITEMS) trap("array capacity exhausted");
    uint32_t index = slot->length++;
    slot->data[index] = value;
    return index;
}

uint32_t dd_assert(uint32_t ok) {
    if (!ok) trap("assertion failed");
    return ok;
}

uint32_t dd_enter(uint32_t permit) {
    Context *ctx = context();
    if (ctx->depth == MAX_DEPTH) trap("callback depth exhausted");
    ctx->armed[ctx->depth++] = permit != 0;
    return 0;
}

uint32_t dd_leave(void) {
    Context *ctx = context();
    if (!ctx->depth) trap("unmatched host return");
    ctx->armed[--ctx->depth] = false;
    return 0;
}

uint32_t dd_callback(void) {
    if (!active || !active->depth || !active->armed[active->depth - 1]) return 0;
    active->armed[active->depth - 1] = false;
    return 1;
}

uint32_t dd_depth(void) { return context()->depth; }

static void *foreign_thread_probe(void *result) {
    *(uint32_t *)result = dw_on_event(99);
    return NULL;
}

uint32_t dh_host_event(uint32_t level) {
    if (!dw_on_event) trap("missing callback export");
    if (level == 1) {
        pthread_t thread;
        uint32_t rejected = 0;
        if (pthread_create(&thread, NULL, foreign_thread_probe, &rejected) ||
            pthread_join(thread, NULL) || rejected != UINT32_MAX)
            trap("wrong-thread callback gate failed");
    }
    uint32_t before = dd_mark_impl();
    uint32_t depth = dd_depth();
    uint32_t result = dw_on_event(level);
    if (before != dd_mark_impl() || depth != dd_depth()) trap("callback leaked scratch or entry state");
    if (dw_on_event(99) != UINT32_MAX) trap("host entry permit reused");
    return result;
}

uint32_t dh_denied_probe(uint32_t level) {
    if (!dw_on_event) trap("missing callback export");
    return dw_on_event(level);
}

uint32_t dh_host_abi(uint32_t a, uint32_t b, uint32_t c, uint32_t d, uint32_t e, uint32_t f) {
    return a + 10 * b + 100 * c + 1000 * d + 10000 * e + 100000 * f;
}

static CodePage *code_page(uint32_t handle) {
    Context *ctx = context();
    if (!ctx->code.data || handle != ctx->code_serial) trap("invalid code capability");
    return &ctx->code;
}

uint32_t dd_code_alloc(void) {
    Context *ctx = context();
    if (ctx->code.data || ctx->code_serial == UINT32_MAX) trap("code page capacity exhausted");
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) trap("cannot determine page size");
    CodePage page = {.size = (size_t)page_size};
    void *mapping = mmap(NULL, page.size, PROT_READ | PROT_WRITE,
                         MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (mapping == MAP_FAILED) trap("code page allocation failed");
    page.data = mapping;
    ctx->code = page;
    return ++ctx->code_serial;
}

extern const uint8_t dd_stub_start[], dd_stub_target[], dd_stub_bias[], dd_stub_end[];

uint32_t dd_code_write_stub(uint32_t handle, uint32_t bias) {
    CodePage *page = code_page(handle);
    if (page->published || page->leased) return 0;
    if (!dw_bridge_entry) trap("missing typed code entry");

    uintptr_t start = (uintptr_t)dd_stub_start;
    size_t size = (uintptr_t)dd_stub_end - start;
    uintptr_t target = (uintptr_t)dw_bridge_entry;
    if (size > page->size) trap("code stub exceeds page");
    memcpy(page->data, dd_stub_start, size);
    memcpy(page->data + ((uintptr_t)dd_stub_target - start), &target, sizeof(target));
    memcpy(page->data + ((uintptr_t)dd_stub_bias - start), &bias, sizeof(bias));
    page->ready = true;
    return 1;
}

uint32_t dd_code_publish(uint32_t handle) {
    CodePage *page = code_page(handle);
    if (!page->ready || page->published || page->leased) trap("invalid code publication state");
    __builtin___clear_cache((char *)page->data, (char *)page->data + page->size);
    if (mprotect(page->data, page->size, PROT_READ | PROT_EXEC) != 0)
        trap("code publication failed");
    page->published = true;
    page->leased = true;
    return handle;
}

uint32_t dd_code_call(uint32_t lease, uint32_t value) {
    CodePage *page = code_page(lease);
    if (!page->leased) trap("execution lease is closed");
    return dd_bridge((entry_fn)page->data, value);
}

uint32_t dd_code_unlease(uint32_t lease) {
    CodePage *page = code_page(lease);
    if (!page->leased) return 0;
    page->leased = false;
    return 1;
}

uint32_t dd_code_release(uint32_t handle) {
    CodePage *page = code_page(handle);
    if (page->leased) return 0;
    if (munmap(page->data, page->size) != 0) trap("code page reclamation failed");
    *page = (CodePage){0};
    return 1;
}

int main(int argc, char **argv) {
    static Context ctx;
    if (dw_on_event && dw_on_event(99) != UINT32_MAX) trap("idle callback gate failed");
    active = &ctx;
    uint32_t mode = 0;
    bool stats = false;
    if (argc == 2) {
        if (strcmp(argv[1], "trap") == 0) mode = 1;
        else if (strcmp(argv[1], "callback-trap") == 0) mode = 2;
        else if (strcmp(argv[1], "--stats") == 0) stats = true;
        else return 2;
    } else if (argc != 1) return 2;
    if (!dw_run && (!dw_main || mode)) trap("missing executable entry");
    uint32_t result = dw_run ? dw_run(mode) : dw_main();
    if (ctx.top || ctx.depth || ctx.code.data || ctx.recursion) trap("top-level activation leaked storage");
    active = NULL;
    if (stats) {
        size_t live = 0, committed = 0, reserved = 0;
        for (size_t i = 0; i < ROOTS; ++i) {
            const Root *root = &ctx.roots[i];
            live += (size_t)root->count * root->stride;
            committed += root->committed;
            reserved += root->reserved;
        }
        fprintf(stderr, "root live %zu B, committed %zu B, reserved %zu B, scratch extents %zu B\n",
                live, committed, reserved, (size_t)ARRAYS * ITEMS * sizeof(uint32_t));
    }
    for (size_t i = 0; i < ROOTS; ++i) {
        Root *root = &ctx.roots[i];
        if (root->data && munmap(root->data, root->reserved) != 0) trap("root reclamation failed");
    }
    if (dw_run && result != 0) return 1;
    if (fwrite(ctx.output, 1, ctx.written, stdout) != ctx.written) return 1;
    return (int)(result & 255);
}
