#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// ============================================================================
// 1. HashMap<U64, U64> (50k inserts, 100k lookups, 25k deletes, 50k lookups)
// ============================================================================
#define HM_N 50000
static uint64_t g_hm_keys[HM_N];
static uint64_t g_hm_q1[HM_N * 2];

static void hm_init(void) {
    uint64_t st = 1311768467463790320ULL;
    for (int i = 0; i < HM_N; i++) g_hm_keys[i] = splitmix64_next(&st) | 1ULL; // nonzero keys
    uint64_t qst = 9876543210123456789ULL;
    for (int i = 0; i < HM_N * 2; i++) {
        uint64_t r = splitmix64_next(&qst);
        g_hm_q1[i] = ((i & 1) == 0) ? g_hm_keys[r % HM_N] : (r | 1ULL);
    }
}

// Idiomatic C: dynamically growing open-addressed hash table (starts at cap 64, doubles on rehash)
static uint64_t bench_hashmap_u64_idiomatic(void) {
    int n = (int)bench_black_box_u64(HM_N);
    size_t cap = 64, mask = cap - 1, len = 0;
    uint32_t shift = 58; // 64 - 6
    uint64_t *keys = (uint64_t *)calloc(cap, sizeof(uint64_t));
    uint64_t *vals = (uint64_t *)malloc(cap * sizeof(uint64_t));

    for (int i = 0; i < n; i++) {
        if (len * 4 >= cap * 3) {
            size_t ncap = cap * 2, nmask = ncap - 1;
            uint32_t nshift = shift - 1;
            uint64_t *nk = (uint64_t *)calloc(ncap, sizeof(uint64_t));
            uint64_t *nv = (uint64_t *)malloc(ncap * sizeof(uint64_t));
            for (size_t s = 0; s < cap; s++) {
                uint64_t ck = keys[s];
                if (ck != 0) {
                    size_t ns = (size_t)((ck * 11400714819323198485ULL) >> nshift);
                    while (nk[ns] != 0) ns = (ns + 1) & nmask;
                    nk[ns] = ck;
                    nv[ns] = vals[s];
                }
            }
            free(keys); free(vals);
            keys = nk; vals = nv; cap = ncap; mask = nmask; shift = nshift;
        }
        uint64_t k = g_hm_keys[i];
        uint64_t v = (uint64_t)i * 7ULL + 1ULL;
        size_t slot = (size_t)((k * 11400714819323198485ULL) >> shift);
        while (keys[slot] != 0 && keys[slot] != k) slot = (slot + 1) & mask;
        if (keys[slot] == 0) len++;
        keys[slot] = k;
        vals[slot] = v;
    }
    uint64_t sum = 0;
    for (int i = 0; i < n * 2; i++) {
        uint64_t k = g_hm_q1[i];
        size_t slot = (size_t)((k * 11400714819323198485ULL) >> shift);
        while (keys[slot] != 0) {
            if (keys[slot] == k) { sum += vals[slot]; break; }
            slot = (slot + 1) & mask;
        }
    }
    for (int i = 0; i < n / 2; i++) {
        uint64_t k = g_hm_keys[i * 2];
        size_t slot = (size_t)((k * 11400714819323198485ULL) >> shift);
        while (keys[slot] != 0 && keys[slot] != k) slot = (slot + 1) & mask;
        if (keys[slot] == k) {
            len--;
            size_t hole = slot;
            size_t cur = (hole + 1) & mask;
            while (keys[cur] != 0) {
                size_t home = (size_t)((keys[cur] * 11400714819323198485ULL) >> shift);
                if (((cur - home) & mask) >= ((cur - hole) & mask)) {
                    keys[hole] = keys[cur]; vals[hole] = vals[cur];
                    hole = cur;
                }
                cur = (cur + 1) & mask;
            }
            keys[hole] = 0;
        }
    }
    for (int i = 0; i < n; i++) {
        uint64_t k = g_hm_keys[i];
        size_t slot = (size_t)((k * 11400714819323198485ULL) >> shift);
        while (keys[slot] != 0) {
            if (keys[slot] == k) { sum += vals[slot]; break; }
            slot = (slot + 1) & mask;
        }
    }
    free(keys); free(vals);
    return sum + (uint64_t)len * 1000003ULL;
}

// Optimized C: pre-sized flat open-addressed Fibonacci hash table with backward-shift delete
static uint64_t bench_hashmap_u64_optimized(void) {
    int n = (int)bench_black_box_u64(HM_N);
    const size_t CAP = 131072; // 2^17
    const size_t MASK = CAP - 1;
    static uint64_t keys[131072];
    static uint64_t vals[131072];
    memset(keys, 0, sizeof(keys));
    size_t len = 0;

    for (int i = 0; i < n; i++) {
        uint64_t k = g_hm_keys[i];
        uint64_t v = (uint64_t)i * 7ULL + 1ULL;
        size_t slot = (size_t)((k * 11400714819323198485ULL) >> 47);
        while (keys[slot] != 0 && keys[slot] != k) slot = (slot + 1) & MASK;
        if (keys[slot] == 0) len++;
        keys[slot] = k; vals[slot] = v;
    }
    uint64_t sum = 0;
    for (int i = 0; i < n * 2; i++) {
        uint64_t k = g_hm_q1[i];
        size_t slot = (size_t)((k * 11400714819323198485ULL) >> 47);
        while (keys[slot] != 0) {
            if (keys[slot] == k) { sum += vals[slot]; break; }
            slot = (slot + 1) & MASK;
        }
    }
    for (int i = 0; i < n / 2; i++) {
        uint64_t k = g_hm_keys[i * 2];
        size_t slot = (size_t)((k * 11400714819323198485ULL) >> 47);
        while (keys[slot] != 0 && keys[slot] != k) slot = (slot + 1) & MASK;
        if (keys[slot] == k) {
            len--;
            size_t hole = slot;
            size_t cur = (hole + 1) & MASK;
            while (keys[cur] != 0) {
                size_t home = (size_t)((keys[cur] * 11400714819323198485ULL) >> 47);
                if (((cur - home) & MASK) >= ((cur - hole) & MASK)) {
                    keys[hole] = keys[cur]; vals[hole] = vals[cur];
                    hole = cur;
                }
                cur = (cur + 1) & MASK;
            }
            keys[hole] = 0;
        }
    }
    for (int i = 0; i < n; i++) {
        uint64_t k = g_hm_keys[i];
        size_t slot = (size_t)((k * 11400714819323198485ULL) >> 47);
        while (keys[slot] != 0) {
            if (keys[slot] == k) { sum += vals[slot]; break; }
            slot = (slot + 1) & MASK;
        }
    }
    return sum + (uint64_t)len * 1000003ULL;
}

// ============================================================================
// 2. String HashMap (Word Frequency on 80,000 tokens from 1,024 8-byte keys)
// ============================================================================
#define STR_KEYS 1024
#define STR_TOKS 80000
static uint8_t g_str_pool[STR_KEYS * 8];
static uint32_t g_str_seq[STR_TOKS];

static void str_init(void) {
    for (int i = 0; i < STR_KEYS; i++) {
        char tmp[16];
        snprintf(tmp, sizeof(tmp), "key_%04d", i);
        memcpy(g_str_pool + i * 8, tmp, 8);
    }
    uint64_t st = 777777777777777777ULL;
    for (int i = 0; i < STR_TOKS; i++) {
        uint64_t r = splitmix64_next(&st);
        g_str_seq[i] = (uint32_t)((r & 1023ULL) & ((r >> 10) & 1023ULL));
    }
}

static inline uint64_t fnv_slice(const uint8_t *p, size_t len) {
    uint64_t h = 14695981039346656037ULL;
    for (size_t i = 0; i < len; i++) h = (h ^ p[i]) * 1099511628211ULL;
    return h;
}

typedef struct {
    const uint8_t *ptr;
    size_t len;
    uint64_t val;
} StrSliceSlot;

static uint64_t bench_hashmap_str_idiomatic(void) {
    int n = (int)bench_black_box_u64(STR_TOKS);
    size_t cap = 16, mask = cap - 1, len = 0;
    StrSliceSlot *slots = (StrSliceSlot *)calloc(cap, sizeof(StrSliceSlot));

    for (int i = 0; i < n; i++) {
        if (len * 10 >= cap * 7) {
            size_t ncap = cap * 2, nmask = ncap - 1;
            StrSliceSlot *nslots = (StrSliceSlot *)calloc(ncap, sizeof(StrSliceSlot));
            for (size_t s = 0; s < cap; s++) {
                if (slots[s].ptr != NULL) {
                    size_t ns = (size_t)fnv_slice(slots[s].ptr, slots[s].len) & nmask;
                    while (nslots[ns].ptr != NULL) ns = (ns + 1) & nmask;
                    nslots[ns] = slots[s];
                }
            }
            free(slots);
            slots = nslots; cap = ncap; mask = nmask;
        }
        const uint8_t *k = g_str_pool + g_str_seq[i] * 8;
        size_t klen = 8;
        size_t slot = (size_t)fnv_slice(k, klen) & mask;
        while (slots[slot].ptr != NULL &&
               (slots[slot].len != klen || memcmp(slots[slot].ptr, k, klen) != 0)) {
            slot = (slot + 1) & mask;
        }
        if (slots[slot].ptr == NULL) {
            slots[slot].ptr = k;
            slots[slot].len = klen;
            slots[slot].val = 1;
            len++;
        } else {
            slots[slot].val++;
        }
    }
    uint64_t chk = 0;
    for (int i = 0; i < STR_KEYS; i++) {
        const uint8_t *k = g_str_pool + i * 8;
        size_t klen = 8;
        size_t slot = (size_t)fnv_slice(k, klen) & mask;
        while (slots[slot].ptr != NULL &&
               (slots[slot].len != klen || memcmp(slots[slot].ptr, k, klen) != 0)) {
            slot = (slot + 1) & mask;
        }
        if (slots[slot].ptr != NULL) chk += slots[slot].val * (uint64_t)(i + 1);
    }
    free(slots);
    return chk;
}

typedef struct { uint64_t key, val; } StrPair;

static uint64_t bench_hashmap_str_optimized(void) {
    int n = (int)bench_black_box_u64(STR_TOKS);
    const size_t CAP = 2048, MASK = CAP - 1;
    StrPair tab[2048];
    memset(tab, 0, sizeof(tab));

    for (int i = 0; i < n; i++) {
        uint64_t kw;
        memcpy(&kw, g_str_pool + g_str_seq[i] * 8, 8);
        size_t slot = (size_t)((kw * 11400714819323198485ULL) >> 53);
        while (tab[slot].key != 0 && tab[slot].key != kw) slot = (slot + 1) & MASK;
        if (tab[slot].key == 0) { tab[slot].key = kw; tab[slot].val = 1; }
        else tab[slot].val++;
    }
    uint64_t chk = 0;
    for (int i = 0; i < STR_KEYS; i++) {
        uint64_t kw;
        memcpy(&kw, g_str_pool + i * 8, 8);
        size_t slot = (size_t)((kw * 11400714819323198485ULL) >> 53);
        while (tab[slot].key != 0 && tab[slot].key != kw) slot = (slot + 1) & MASK;
        if (tab[slot].key == kw) chk += tab[slot].val * (uint64_t)(i + 1);
    }
    return chk;
}

// ============================================================================
// 3. B-Tree Ordered Map (Order 16: 30k inserts, 30k lookups, 2k pop_min, 2k pop_max)
// ============================================================================
#define BT_N 30000
#define BT_T 8
#define BT_MAX_K (2 * BT_T - 1)
static uint64_t g_bt_keys[BT_N];

typedef struct {
    uint64_t keys[BT_MAX_K];
    uint64_t vals[BT_MAX_K];
    int32_t child[BT_MAX_K + 1];
    uint16_t n;
    uint8_t leaf;
} BtNode;

typedef struct {
    BtNode *pool;
    int32_t alloc;
    int32_t cap;
    int32_t root;
} BTree;

static int32_t bt_new_node(BTree *t, uint8_t leaf) {
    if (t->alloc == t->cap) {
        t->cap *= 2;
        t->pool = (BtNode *)realloc(t->pool, (size_t)t->cap * sizeof(BtNode));
    }
    int32_t id = t->alloc++;
    t->pool[id].n = 0;
    t->pool[id].leaf = leaf;
    return id;
}

static void bt_split_child(BTree *t, int32_t x, int i) {
    int32_t y = t->pool[x].child[i];
    uint8_t y_leaf = t->pool[y].leaf;
    int32_t z = bt_new_node(t, y_leaf);
    t->pool[z].n = BT_T - 1;
    for (int j = 0; j < BT_T - 1; j++) {
        t->pool[z].keys[j] = t->pool[y].keys[j + BT_T];
        t->pool[z].vals[j] = t->pool[y].vals[j + BT_T];
    }
    if (!y_leaf) {
        for (int j = 0; j < BT_T; j++) t->pool[z].child[j] = t->pool[y].child[j + BT_T];
    }
    t->pool[y].n = BT_T - 1;
    for (int j = t->pool[x].n; j >= i + 1; j--) t->pool[x].child[j + 1] = t->pool[x].child[j];
    t->pool[x].child[i + 1] = z;
    for (int j = t->pool[x].n - 1; j >= i; j--) {
        t->pool[x].keys[j + 1] = t->pool[x].keys[j];
        t->pool[x].vals[j + 1] = t->pool[x].vals[j];
    }
    t->pool[x].keys[i] = t->pool[y].keys[BT_T - 1];
    t->pool[x].vals[i] = t->pool[y].vals[BT_T - 1];
    t->pool[x].n++;
}

static void bt_insert_nonfull(BTree *t, int32_t x, uint64_t k, uint64_t v) {
    while (1) {
        BtNode *nx = &t->pool[x];
        int i = nx->n - 1;
        if (nx->leaf) {
            while (i >= 0 && k < nx->keys[i]) i--;
            if (i >= 0 && nx->keys[i] == k) { nx->vals[i] = v; return; }
            int pos = i + 1;
            for (int j = nx->n - 1; j >= pos; j--) {
                nx->keys[j + 1] = nx->keys[j];
                nx->vals[j + 1] = nx->vals[j];
            }
            nx->keys[pos] = k; nx->vals[pos] = v; nx->n++;
            return;
        } else {
            while (i >= 0 && k < nx->keys[i]) i--;
            if (i >= 0 && nx->keys[i] == k) { nx->vals[i] = v; return; }
            int cidx = i + 1;
            if (t->pool[nx->child[cidx]].n == BT_MAX_K) {
                bt_split_child(t, x, cidx);
                nx = &t->pool[x];
                if (k == nx->keys[cidx]) { nx->vals[cidx] = v; return; }
                if (k > nx->keys[cidx]) cidx++;
            }
            x = nx->child[cidx];
        }
    }
}

static void bt_insert(BTree *t, uint64_t k, uint64_t v) {
    if (t->pool[t->root].n == BT_MAX_K) {
        int32_t s = bt_new_node(t, 0);
        t->pool[s].child[0] = t->root;
        t->root = s;
        bt_split_child(t, s, 0);
    }
    bt_insert_nonfull(t, t->root, k, v);
}

static uint64_t bt_get(const BTree *t, uint64_t k) {
    int32_t x = t->root;
    while (1) {
        const BtNode *nx = &t->pool[x];
        int lo = 0, hi = nx->n;
        while (lo < hi) {
            int m = (lo + hi) >> 1;
            if (nx->keys[m] < k) lo = m + 1; else hi = m;
        }
        if (lo < nx->n && nx->keys[lo] == k) return nx->vals[lo];
        if (nx->leaf) return 0;
        x = nx->child[lo];
    }
}

static void bt_delete(BTree *t, int32_t x, uint64_t k);
static void bt_merge(BTree *t, int32_t x, int idx) {
    int32_t c = t->pool[x].child[idx];
    int32_t s = t->pool[x].child[idx + 1];
    t->pool[c].keys[BT_T - 1] = t->pool[x].keys[idx];
    t->pool[c].vals[BT_T - 1] = t->pool[x].vals[idx];
    for (int i = 0; i < t->pool[s].n; i++) {
        t->pool[c].keys[i + BT_T] = t->pool[s].keys[i];
        t->pool[c].vals[i + BT_T] = t->pool[s].vals[i];
    }
    if (!t->pool[c].leaf) {
        for (int i = 0; i <= t->pool[s].n; i++) t->pool[c].child[i + BT_T] = t->pool[s].child[i];
    }
    for (int i = idx + 1; i < t->pool[x].n; i++) {
        t->pool[x].keys[i - 1] = t->pool[x].keys[i];
        t->pool[x].vals[i - 1] = t->pool[x].vals[i];
    }
    for (int i = idx + 2; i <= t->pool[x].n; i++) t->pool[x].child[i - 1] = t->pool[x].child[i];
    t->pool[c].n += t->pool[s].n + 1;
    t->pool[x].n--;
}

static void bt_fill(BTree *t, int32_t x, int idx) {
    if (idx != 0 && t->pool[t->pool[x].child[idx - 1]].n >= BT_T) {
        int32_t c = t->pool[x].child[idx], s = t->pool[x].child[idx - 1];
        for (int i = t->pool[c].n - 1; i >= 0; i--) {
            t->pool[c].keys[i + 1] = t->pool[c].keys[i]; t->pool[c].vals[i + 1] = t->pool[c].vals[i];
        }
        if (!t->pool[c].leaf) {
            for (int i = t->pool[c].n; i >= 0; i--) t->pool[c].child[i + 1] = t->pool[c].child[i];
            t->pool[c].child[0] = t->pool[s].child[t->pool[s].n];
        }
        t->pool[c].keys[0] = t->pool[x].keys[idx - 1]; t->pool[c].vals[0] = t->pool[x].vals[idx - 1];
        t->pool[x].keys[idx - 1] = t->pool[s].keys[t->pool[s].n - 1];
        t->pool[x].vals[idx - 1] = t->pool[s].vals[t->pool[s].n - 1];
        t->pool[c].n++; t->pool[s].n--;
    } else if (idx != t->pool[x].n && t->pool[t->pool[x].child[idx + 1]].n >= BT_T) {
        int32_t c = t->pool[x].child[idx], s = t->pool[x].child[idx + 1];
        t->pool[c].keys[t->pool[c].n] = t->pool[x].keys[idx];
        t->pool[c].vals[t->pool[c].n] = t->pool[x].vals[idx];
        if (!t->pool[c].leaf) t->pool[c].child[t->pool[c].n + 1] = t->pool[s].child[0];
        t->pool[x].keys[idx] = t->pool[s].keys[0]; t->pool[x].vals[idx] = t->pool[s].vals[0];
        for (int i = 1; i < t->pool[s].n; i++) {
            t->pool[s].keys[i - 1] = t->pool[s].keys[i]; t->pool[s].vals[i - 1] = t->pool[s].vals[i];
        }
        if (!t->pool[s].leaf) {
            for (int i = 1; i <= t->pool[s].n; i++) t->pool[s].child[i - 1] = t->pool[s].child[i];
        }
        t->pool[c].n++; t->pool[s].n--;
    } else {
        if (idx != t->pool[x].n) bt_merge(t, x, idx);
        else bt_merge(t, x, idx - 1);
    }
}

static void bt_delete(BTree *t, int32_t x, uint64_t k) {
    int idx = 0;
    while (idx < t->pool[x].n && t->pool[x].keys[idx] < k) idx++;
    if (idx < t->pool[x].n && t->pool[x].keys[idx] == k) {
        if (t->pool[x].leaf) {
            for (int i = idx + 1; i < t->pool[x].n; i++) {
                t->pool[x].keys[i - 1] = t->pool[x].keys[i];
                t->pool[x].vals[i - 1] = t->pool[x].vals[i];
            }
            t->pool[x].n--;
        } else {
            int32_t lc = t->pool[x].child[idx], rc = t->pool[x].child[idx + 1];
            if (t->pool[lc].n >= BT_T) {
                int32_t cur = lc;
                while (!t->pool[cur].leaf) cur = t->pool[cur].child[t->pool[cur].n];
                uint64_t pk = t->pool[cur].keys[t->pool[cur].n - 1];
                uint64_t pv = t->pool[cur].vals[t->pool[cur].n - 1];
                t->pool[x].keys[idx] = pk; t->pool[x].vals[idx] = pv;
                bt_delete(t, lc, pk);
            } else if (t->pool[rc].n >= BT_T) {
                int32_t cur = rc;
                while (!t->pool[cur].leaf) cur = t->pool[cur].child[0];
                uint64_t sk = t->pool[cur].keys[0], sv = t->pool[cur].vals[0];
                t->pool[x].keys[idx] = sk; t->pool[x].vals[idx] = sv;
                bt_delete(t, rc, sk);
            } else {
                bt_merge(t, x, idx);
                bt_delete(t, lc, k);
            }
        }
    } else {
        if (t->pool[x].leaf) return;
        int flag = (idx == t->pool[x].n);
        if (t->pool[t->pool[x].child[idx]].n < BT_T) bt_fill(t, x, idx);
        if (flag && idx > t->pool[x].n) bt_delete(t, t->pool[x].child[idx - 1], k);
        else bt_delete(t, t->pool[x].child[idx], k);
    }
}

static uint64_t bt_pop_min(BTree *t) {
    int32_t cur = t->root;
    while (!t->pool[cur].leaf) cur = t->pool[cur].child[0];
    uint64_t k = t->pool[cur].keys[0];
    bt_delete(t, t->root, k);
    if (t->pool[t->root].n == 0 && !t->pool[t->root].leaf) t->root = t->pool[t->root].child[0];
    return k;
}

static uint64_t bt_pop_max(BTree *t) {
    int32_t cur = t->root;
    while (!t->pool[cur].leaf) cur = t->pool[cur].child[t->pool[cur].n];
    uint64_t k = t->pool[cur].keys[t->pool[cur].n - 1];
    bt_delete(t, t->root, k);
    if (t->pool[t->root].n == 0 && !t->pool[t->root].leaf) t->root = t->pool[t->root].child[0];
    return k;
}

static void bt_init_keys(void) {
    uint64_t st = 314159265358979323ULL;
    for (int i = 0; i < BT_N; i++) g_bt_keys[i] = splitmix64_next(&st);
}

static uint64_t bench_btree_stdlib(void) {
    int n = (int)bench_black_box_u64(BT_N);
    BTree t;
    t.cap = 64;
    t.alloc = 0;
    t.pool = (BtNode *)malloc((size_t)t.cap * sizeof(BtNode));
    t.root = bt_new_node(&t, 1);
    for (int i = 0; i < n; i++) bt_insert(&t, g_bt_keys[i], (uint64_t)i * 3ULL + 1ULL);
    uint64_t lsum = 0;
    for (int i = 0; i < n; i++) lsum += bt_get(&t, g_bt_keys[(i * 17) % n]);
    uint64_t pmin = 0, pmax = 0;
    for (int i = 0; i < 2000; i++) {
        pmin ^= bt_pop_min(&t);
        pmax ^= bt_pop_max(&t);
    }
    free(t.pool);
    return lsum ^ (pmin * 31ULL) ^ (pmax * 131ULL);
}

// ============================================================================
// 4. BitSet Bulk Ops + Popcount + Sparse Iteration (262,144 bits = 4,096 words)
// ============================================================================
#define BS_WORDS 4096
#define BS_BITS (BS_WORDS * 64)
static uint64_t g_bs_a[BS_WORDS], g_bs_b[BS_WORDS];

static void bs_init(void) {
    memset(g_bs_a, 0, sizeof(g_bs_a));
    memset(g_bs_b, 0, sizeof(g_bs_b));
    uint64_t st = 555555555555555555ULL;
    for (int i = 0; i < 4000; i++) {
        uint32_t bit_a = (uint32_t)(splitmix64_next(&st) % BS_BITS);
        uint32_t bit_b = (uint32_t)(splitmix64_next(&st) % BS_BITS);
        g_bs_a[bit_a >> 6] |= 1ULL << (bit_a & 63);
        g_bs_b[bit_b >> 6] |= 1ULL << (bit_b & 63);
    }
}

static uint64_t bench_bitset_idiomatic(void) {
    int rounds = (int)bench_black_box_u64(40);
    uint64_t c[BS_WORDS];
    uint64_t pop_sum = 0, idx_sum = 0;
    for (int r = 0; r < rounds; r++) {
        uint64_t rmask = (uint64_t)(r + 1) * 0x9e3779b97f4a7c15ULL;
        for (int w = 0; w < BS_WORDS; w++) c[w] = g_bs_a[w] | g_bs_b[w];
        for (int w = 0; w < BS_WORDS; w++) c[w] ^= g_bs_a[w];
        for (int w = 0; w < BS_WORDS; w++) c[w] &= (g_bs_b[w] & rmask);
        for (int w = 0; w < BS_WORDS; w++) {
            uint64_t x = c[w];
            if (x) {
                for (int b = 0; b < 64; b++) {
                    if ((x >> b) & 1ULL) { pop_sum++; idx_sum += (uint64_t)(w * 64 + b); }
                }
            }
        }
    }
    return pop_sum * 1000003ULL + idx_sum;
}

static uint64_t bench_bitset_optimized(void) {
    int rounds = (int)bench_black_box_u64(40);
    __attribute__((aligned(32))) uint64_t c[BS_WORDS];
    uint64_t acc = 0;
    for (int r = 0; r < rounds; r++) {
        uint64_t rmask = (uint64_t)(r + 1) * 0x9e3779b97f4a7c15ULL;
#ifdef __x86_64__
        __m256i vrmask = _mm256_set1_epi64x((long long)rmask);
        for (int w = 0; w < BS_WORDS; w += 4) {
            __m256i va = _mm256_loadu_si256((const __m256i *)(g_bs_a + w));
            __m256i vb = _mm256_loadu_si256((const __m256i *)(g_bs_b + w));
            __m256i vc = _mm256_andnot_si256(va, _mm256_and_si256(vb, vrmask));
            _mm256_store_si256((__m256i *)(c + w), vc);
            uint64_t x0 = c[w], x1 = c[w + 1], x2 = c[w + 2], x3 = c[w + 3];
            if ((x0 | x1 | x2 | x3) != 0) {
                uint64_t base0 = 1000003ULL + (uint64_t)w * 64ULL;
                while (x0) { acc += base0 + (uint64_t)__builtin_ctzll(x0); x0 &= x0 - 1; }
                while (x1) { acc += base0 + 64ULL + (uint64_t)__builtin_ctzll(x1); x1 &= x1 - 1; }
                while (x2) { acc += base0 + 128ULL + (uint64_t)__builtin_ctzll(x2); x2 &= x2 - 1; }
                while (x3) { acc += base0 + 192ULL + (uint64_t)__builtin_ctzll(x3); x3 &= x3 - 1; }
            }
        }
#elif defined(__aarch64__) && defined(__ARM_NEON)
        uint64x2_t vrmask = vdupq_n_u64(rmask);
        for (int w = 0; w < BS_WORDS; w += 4) {
            uint64x2_t va0 = vld1q_u64(g_bs_a + w);
            uint64x2_t va1 = vld1q_u64(g_bs_a + w + 2);
            uint64x2_t vb0 = vld1q_u64(g_bs_b + w);
            uint64x2_t vb1 = vld1q_u64(g_bs_b + w + 2);
            uint64x2_t vc0 = vbicq_u64(vandq_u64(vb0, vrmask), va0);
            uint64x2_t vc1 = vbicq_u64(vandq_u64(vb1, vrmask), va1);
            vst1q_u64(c + w, vc0);
            vst1q_u64(c + w + 2, vc1);
            uint64x2_t vor = vorrq_u64(vc0, vc1);
            if (vmaxvq_u32(vreinterpretq_u32_u64(vor)) != 0u) {
                uint64_t x0 = vgetq_lane_u64(vc0, 0);
                uint64_t x1 = vgetq_lane_u64(vc0, 1);
                uint64_t x2 = vgetq_lane_u64(vc1, 0);
                uint64_t x3 = vgetq_lane_u64(vc1, 1);
                uint64_t base0 = 1000003ULL + (uint64_t)w * 64ULL;
                while (x0) { acc += base0 + (uint64_t)__builtin_ctzll(x0); x0 &= x0 - 1; }
                while (x1) { acc += base0 + 64ULL + (uint64_t)__builtin_ctzll(x1); x1 &= x1 - 1; }
                while (x2) { acc += base0 + 128ULL + (uint64_t)__builtin_ctzll(x2); x2 &= x2 - 1; }
                while (x3) { acc += base0 + 192ULL + (uint64_t)__builtin_ctzll(x3); x3 &= x3 - 1; }
            }
        }
#else
        for (int w = 0; w < BS_WORDS; w++) {
            uint64_t x = (g_bs_b[w] & rmask) & ~g_bs_a[w];
            c[w] = x;
            if (x) {
                uint64_t base0 = 1000003ULL + (uint64_t)w * 64ULL;
                while (x) { acc += base0 + (uint64_t)__builtin_ctzll(x); x &= x - 1; }
            }
        }
#endif
    }
    return acc;
}

// ============================================================================
// 5. LRU Cache (Capacity 2,048, 100,000 hot/cold accesses)
// ============================================================================
#define LRU_CAP 2048
#define LRU_OPS 100000
static uint64_t g_lru_ops[LRU_OPS];

static void lru_init_ops(void) {
    uint64_t st = 111222333444555666ULL;
    for (int i = 0; i < LRU_OPS; i++) {
        uint64_t r = splitmix64_next(&st);
        if ((r % 10ULL) < 8ULL) g_lru_ops[i] = (r >> 8) % 512ULL + 1ULL;
        else g_lru_ops[i] = (r >> 8) % 8192ULL + 1ULL;
    }
}

static uint64_t bench_lru_stdlib(void) {
    int ops = (int)bench_black_box_u64(LRU_OPS);
    const uint32_t HCAP = 4096, HMASK = HCAP - 1;
    uint64_t *hkey = (uint64_t *)malloc(HCAP * sizeof(uint64_t));
    int32_t *hnode = (int32_t *)malloc(HCAP * sizeof(int32_t));
    for (uint32_t i = 0; i < HCAP; ++i) hnode[i] = -1;
    uint64_t *nkey = (uint64_t *)malloc(LRU_CAP * sizeof(uint64_t));
    uint64_t *nval = (uint64_t *)malloc(LRU_CAP * sizeof(uint64_t));
    int32_t *prev = (int32_t *)malloc(LRU_CAP * sizeof(int32_t));
    int32_t *next = (int32_t *)malloc(LRU_CAP * sizeof(int32_t));
    int32_t head = -1, tail = -1, used = 0;
    uint64_t hit_sum = 0, hits = 0, misses = 0;

    for (int i = 0; i < ops; i++) {
        uint64_t k = g_lru_ops[i];
        uint32_t b = (uint32_t)((k * 11400714819323198485ULL) >> 52);
        while (hnode[b] >= 0 && hkey[b] != k) b = (b + 1) & HMASK;
        if (hnode[b] >= 0) {
            int32_t idx = hnode[b];
            hits++;
            hit_sum += nval[idx];
            if (idx != head) {
                int32_t p = prev[idx], nx = next[idx];
                if (p >= 0) next[p] = nx;
                if (nx >= 0) prev[nx] = p; else tail = p;
                prev[idx] = -1; next[idx] = head;
                if (head >= 0) prev[head] = idx;
                head = idx;
            }
        } else {
            misses++;
            int32_t slot;
            if (used < LRU_CAP) {
                slot = used++;
            } else {
                slot = tail;
                uint64_t ek = nkey[slot];
                uint32_t eb = (uint32_t)((ek * 11400714819323198485ULL) >> 52);
                while (hnode[eb] >= 0 && hkey[eb] != ek) eb = (eb + 1) & HMASK;
                if (hnode[eb] >= 0) {
                    uint32_t hole = eb;
                    uint32_t cur = (hole + 1) & HMASK;
                    while (hnode[cur] >= 0) {
                        uint32_t home = (uint32_t)((hkey[cur] * 11400714819323198485ULL) >> 52);
                        if (((cur - home) & HMASK) >= ((cur - hole) & HMASK)) {
                            hkey[hole] = hkey[cur];
                            hnode[hole] = hnode[cur];
                            hole = cur;
                        }
                        cur = (cur + 1) & HMASK;
                    }
                    hnode[hole] = -1;
                }
                tail = prev[slot];
                if (tail >= 0) next[tail] = -1;
                b = (uint32_t)((k * 11400714819323198485ULL) >> 52);
                while (hnode[b] >= 0) b = (b + 1) & HMASK;
            }
            nkey[slot] = k;
            nval[slot] = k * 13ULL + 7ULL;
            hkey[b] = k;
            hnode[b] = slot;
            prev[slot] = -1; next[slot] = head;
            if (head >= 0) prev[head] = slot; else tail = slot;
            head = slot;
        }
    }
    free(hkey); free(hnode); free(nkey); free(nval); free(prev); free(next);
    return hit_sum ^ (hits * 1000003ULL) ^ (misses * 131ULL);
}

// ============================================================================
// 6. Fenwick Tree (N = 65,536, 100k updates + 100k prefix sums)
// ============================================================================
#define FW_N 65536
#define FW_OPS 100000
static uint32_t g_fw_idx[FW_OPS];
static int64_t  g_fw_val[FW_OPS];
static uint32_t g_fw_q[FW_OPS];

static void fw_init_ops(void) {
    uint64_t st = 999888777666555444ULL;
    for (int i = 0; i < FW_OPS; i++) {
        uint64_t r = splitmix64_next(&st);
        g_fw_idx[i] = (uint32_t)(r & (FW_N - 1));
        g_fw_val[i] = (int64_t)(((r >> 16) % 100ULL) + 1ULL);
        g_fw_q[i]   = (uint32_t)(((r >> 32) & (FW_N - 1)) + 1);
    }
}

static uint64_t bench_fenwick_stdlib(void) {
    int ops = (int)bench_black_box_u64(FW_OPS);
    int64_t bit[FW_N + 1];
    memset(bit, 0, sizeof(bit));
    int64_t total = 0;
    for (int i = 0; i < ops; i++) {
        uint32_t idx = g_fw_idx[i] + 1;
        int64_t delta = g_fw_val[i];
        while (idx <= FW_N) { bit[idx] += delta; idx += idx & (~idx + 1); }
        uint32_t q = g_fw_q[i];
        int64_t s = 0;
        while (q > 0) { s += bit[q]; q -= q & (~q + 1); }
        total += s;
    }
    return (uint64_t)total;
}

int main(void) {
    hm_init();
    str_init();
    bt_init_keys();
    bs_init();
    lru_init_ops();
    fw_init_ops();

    bench_run("hashmap_u64", "idiomatic", bench_hashmap_u64_idiomatic, 15000000ULL, 15);
    bench_run("hashmap_u64", "optimized", bench_hashmap_u64_optimized, 15000000ULL, 15);
    bench_run("hashmap_str", "idiomatic", bench_hashmap_str_idiomatic, 15000000ULL, 15);
    bench_run("hashmap_str", "optimized", bench_hashmap_str_optimized, 15000000ULL, 15);
    bench_run("btree_ordered", "stdlib", bench_btree_stdlib, 15000000ULL, 15);
    bench_run("bitset_ops", "idiomatic", bench_bitset_idiomatic, 15000000ULL, 15);
    bench_run("bitset_ops", "optimized", bench_bitset_optimized, 15000000ULL, 15);
    bench_run("lru_cache", "stdlib", bench_lru_stdlib, 15000000ULL, 15);
    bench_run("fenwick_tree", "stdlib", bench_fenwick_stdlib, 15000000ULL, 15);
    return 0;
}
