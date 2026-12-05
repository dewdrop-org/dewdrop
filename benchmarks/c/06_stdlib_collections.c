#include "bench_common.h"
#include <immintrin.h>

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

// Idiomatic C: dynamic chaining hash table (starts small, grows)
typedef struct HmNode { uint64_t k, v; struct HmNode *next; } HmNode;

static uint64_t bench_hashmap_u64_idiomatic(void) {
    int n = (int)bench_black_box_u64(HM_N);
    size_t cap = 64, len = 0;
    HmNode **buckets = (HmNode **)calloc(cap, sizeof(HmNode *));
    HmNode *pool = (HmNode *)malloc((size_t)n * sizeof(HmNode));
    size_t pool_i = 0;

    for (int i = 0; i < n; i++) {
        if (len * 4 >= cap * 3) {
            size_t ncap = cap * 2;
            HmNode **nb = (HmNode **)calloc(ncap, sizeof(HmNode *));
            for (size_t b = 0; b < cap; b++) {
                HmNode *cur = buckets[b];
                while (cur) {
                    HmNode *nxt = cur->next;
                    size_t idx = (size_t)((cur->k * 11400714819323198485ULL) >> 40) & (ncap - 1);
                    cur->next = nb[idx];
                    nb[idx] = cur;
                    cur = nxt;
                }
            }
            free(buckets); buckets = nb; cap = ncap;
        }
        uint64_t k = g_hm_keys[i];
        uint64_t v = (uint64_t)i * 7ULL + 1ULL;
        size_t idx = (size_t)((k * 11400714819323198485ULL) >> 40) & (cap - 1);
        HmNode *cur = buckets[idx];
        while (cur && cur->k != k) cur = cur->next;
        if (cur) cur->v = v;
        else {
            HmNode *nd = &pool[pool_i++];
            nd->k = k; nd->v = v; nd->next = buckets[idx];
            buckets[idx] = nd;
            len++;
        }
    }
    uint64_t sum = 0;
    for (int i = 0; i < n * 2; i++) {
        uint64_t k = g_hm_q1[i];
        size_t idx = (size_t)((k * 11400714819323198485ULL) >> 40) & (cap - 1);
        HmNode *cur = buckets[idx];
        while (cur && cur->k != k) cur = cur->next;
        if (cur) sum += cur->v;
    }
    for (int i = 0; i < n / 2; i++) {
        uint64_t k = g_hm_keys[i * 2];
        size_t idx = (size_t)((k * 11400714819323198485ULL) >> 40) & (cap - 1);
        HmNode **pp = &buckets[idx];
        while (*pp && (*pp)->k != k) pp = &(*pp)->next;
        if (*pp) { *pp = (*pp)->next; len--; }
    }
    for (int i = 0; i < n; i++) {
        uint64_t k = g_hm_keys[i];
        size_t idx = (size_t)((k * 11400714819323198485ULL) >> 40) & (cap - 1);
        HmNode *cur = buckets[idx];
        while (cur && cur->k != k) cur = cur->next;
        if (cur) sum += cur->v;
    }
    free(buckets); free(pool);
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

static inline uint64_t fnv8(const uint8_t *p) {
    uint64_t h = 14695981039346656037ULL;
    for (int i = 0; i < 8; i++) h = (h ^ p[i]) * 1099511628211ULL;
    return h;
}

static uint64_t bench_hashmap_str_idiomatic(void) {
    int n = (int)bench_black_box_u64(STR_TOKS);
    size_t cap = 16, mask = cap - 1, len = 0;
    uint8_t *used = (uint8_t *)calloc(cap, 1);
    uint8_t (*kbuf)[8] = (uint8_t (*)[8])malloc(cap * 8);
    uint64_t *vals = (uint64_t *)calloc(cap, sizeof(uint64_t));

    for (int i = 0; i < n; i++) {
        if (len * 10 >= cap * 7) {
            size_t ncap = cap * 2, nmask = ncap - 1;
            uint8_t *nused = (uint8_t *)calloc(ncap, 1);
            uint8_t (*nkbuf)[8] = (uint8_t (*)[8])malloc(ncap * 8);
            uint64_t *nvals = (uint64_t *)calloc(ncap, sizeof(uint64_t));
            for (size_t s = 0; s < cap; s++) {
                if (used[s]) {
                    size_t ns = (size_t)fnv8(kbuf[s]) & nmask;
                    while (nused[ns]) ns = (ns + 1) & nmask;
                    nused[ns] = 1;
                    memcpy(nkbuf[ns], kbuf[s], 8);
                    nvals[ns] = vals[s];
                }
            }
            free(used); free(kbuf); free(vals);
            used = nused; kbuf = nkbuf; vals = nvals; cap = ncap; mask = nmask;
        }
        const uint8_t *k = g_str_pool + g_str_seq[i] * 8;
        size_t slot = (size_t)fnv8(k) & mask;
        while (used[slot] && memcmp(kbuf[slot], k, 8) != 0) slot = (slot + 1) & mask;
        if (!used[slot]) { used[slot] = 1; memcpy(kbuf[slot], k, 8); vals[slot] = 1; len++; }
        else vals[slot]++;
    }
    uint64_t chk = 0;
    for (int i = 0; i < STR_KEYS; i++) {
        const uint8_t *k = g_str_pool + i * 8;
        size_t slot = (size_t)fnv8(k) & mask;
        while (used[slot] && memcmp(kbuf[slot], k, 8) != 0) slot = (slot + 1) & mask;
        if (used[slot]) chk += vals[slot] * (uint64_t)(i + 1);
    }
    free(used); free(kbuf); free(vals);
    return chk;
}

static uint64_t bench_hashmap_str_optimized(void) {
    int n = (int)bench_black_box_u64(STR_TOKS);
    const size_t CAP = 2048, MASK = CAP - 1;
    uint64_t keys[2048];
    uint64_t vals[2048];
    memset(keys, 0, sizeof(keys));

    for (int i = 0; i < n; i++) {
        uint64_t kw;
        memcpy(&kw, g_str_pool + g_str_seq[i] * 8, 8);
        size_t slot = (size_t)((kw * 11400714819323198485ULL) >> 53);
        while (keys[slot] != 0 && keys[slot] != kw) slot = (slot + 1) & MASK;
        if (keys[slot] == 0) { keys[slot] = kw; vals[slot] = 1; }
        else vals[slot]++;
    }
    uint64_t chk = 0;
    for (int i = 0; i < STR_KEYS; i++) {
        uint64_t kw;
        memcpy(&kw, g_str_pool + i * 8, 8);
        size_t slot = (size_t)((kw * 11400714819323198485ULL) >> 53);
        while (keys[slot] != 0 && keys[slot] != kw) slot = (slot + 1) & MASK;
        if (keys[slot] == kw) chk += vals[slot] * (uint64_t)(i + 1);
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

static BtNode g_bt_pool[8192];
static int32_t g_bt_alloc = 0;
static int32_t g_bt_root = -1;

static int32_t bt_new_node(uint8_t leaf) {
    int32_t id = g_bt_alloc++;
    g_bt_pool[id].n = 0;
    g_bt_pool[id].leaf = leaf;
    return id;
}

static void bt_split_child(int32_t x, int i) {
    int32_t y = g_bt_pool[x].child[i];
    int32_t z = bt_new_node(g_bt_pool[y].leaf);
    g_bt_pool[z].n = BT_T - 1;
    for (int j = 0; j < BT_T - 1; j++) {
        g_bt_pool[z].keys[j] = g_bt_pool[y].keys[j + BT_T];
        g_bt_pool[z].vals[j] = g_bt_pool[y].vals[j + BT_T];
    }
    if (!g_bt_pool[y].leaf) {
        for (int j = 0; j < BT_T; j++) g_bt_pool[z].child[j] = g_bt_pool[y].child[j + BT_T];
    }
    g_bt_pool[y].n = BT_T - 1;
    for (int j = g_bt_pool[x].n; j >= i + 1; j--) g_bt_pool[x].child[j + 1] = g_bt_pool[x].child[j];
    g_bt_pool[x].child[i + 1] = z;
    for (int j = g_bt_pool[x].n - 1; j >= i; j--) {
        g_bt_pool[x].keys[j + 1] = g_bt_pool[x].keys[j];
        g_bt_pool[x].vals[j + 1] = g_bt_pool[x].vals[j];
    }
    g_bt_pool[x].keys[i] = g_bt_pool[y].keys[BT_T - 1];
    g_bt_pool[x].vals[i] = g_bt_pool[y].vals[BT_T - 1];
    g_bt_pool[x].n++;
}

static void bt_insert_nonfull(int32_t x, uint64_t k, uint64_t v) {
    while (1) {
        BtNode *nx = &g_bt_pool[x];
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
            if (g_bt_pool[nx->child[cidx]].n == BT_MAX_K) {
                bt_split_child(x, cidx);
                nx = &g_bt_pool[x];
                if (k == nx->keys[cidx]) { nx->vals[cidx] = v; return; }
                if (k > nx->keys[cidx]) cidx++;
            }
            x = nx->child[cidx];
        }
    }
}

static void bt_insert(uint64_t k, uint64_t v) {
    if (g_bt_pool[g_bt_root].n == BT_MAX_K) {
        int32_t s = bt_new_node(0);
        g_bt_pool[s].child[0] = g_bt_root;
        g_bt_root = s;
        bt_split_child(s, 0);
    }
    bt_insert_nonfull(g_bt_root, k, v);
}

static uint64_t bt_get(uint64_t k) {
    int32_t x = g_bt_root;
    while (1) {
        const BtNode *nx = &g_bt_pool[x];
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

static void bt_delete(int32_t x, uint64_t k);
static void bt_merge(int32_t x, int idx) {
    int32_t c = g_bt_pool[x].child[idx];
    int32_t s = g_bt_pool[x].child[idx + 1];
    g_bt_pool[c].keys[BT_T - 1] = g_bt_pool[x].keys[idx];
    g_bt_pool[c].vals[BT_T - 1] = g_bt_pool[x].vals[idx];
    for (int i = 0; i < g_bt_pool[s].n; i++) {
        g_bt_pool[c].keys[i + BT_T] = g_bt_pool[s].keys[i];
        g_bt_pool[c].vals[i + BT_T] = g_bt_pool[s].vals[i];
    }
    if (!g_bt_pool[c].leaf) {
        for (int i = 0; i <= g_bt_pool[s].n; i++) g_bt_pool[c].child[i + BT_T] = g_bt_pool[s].child[i];
    }
    for (int i = idx + 1; i < g_bt_pool[x].n; i++) {
        g_bt_pool[x].keys[i - 1] = g_bt_pool[x].keys[i];
        g_bt_pool[x].vals[i - 1] = g_bt_pool[x].vals[i];
    }
    for (int i = idx + 2; i <= g_bt_pool[x].n; i++) g_bt_pool[x].child[i - 1] = g_bt_pool[x].child[i];
    g_bt_pool[c].n += g_bt_pool[s].n + 1;
    g_bt_pool[x].n--;
}

static void bt_fill(int32_t x, int idx) {
    if (idx != 0 && g_bt_pool[g_bt_pool[x].child[idx - 1]].n >= BT_T) {
        int32_t c = g_bt_pool[x].child[idx], s = g_bt_pool[x].child[idx - 1];
        for (int i = g_bt_pool[c].n - 1; i >= 0; i--) {
            g_bt_pool[c].keys[i + 1] = g_bt_pool[c].keys[i]; g_bt_pool[c].vals[i + 1] = g_bt_pool[c].vals[i];
        }
        if (!g_bt_pool[c].leaf) {
            for (int i = g_bt_pool[c].n; i >= 0; i--) g_bt_pool[c].child[i + 1] = g_bt_pool[c].child[i];
            g_bt_pool[c].child[0] = g_bt_pool[s].child[g_bt_pool[s].n];
        }
        g_bt_pool[c].keys[0] = g_bt_pool[x].keys[idx - 1]; g_bt_pool[c].vals[0] = g_bt_pool[x].vals[idx - 1];
        g_bt_pool[x].keys[idx - 1] = g_bt_pool[s].keys[g_bt_pool[s].n - 1];
        g_bt_pool[x].vals[idx - 1] = g_bt_pool[s].vals[g_bt_pool[s].n - 1];
        g_bt_pool[c].n++; g_bt_pool[s].n--;
    } else if (idx != g_bt_pool[x].n && g_bt_pool[g_bt_pool[x].child[idx + 1]].n >= BT_T) {
        int32_t c = g_bt_pool[x].child[idx], s = g_bt_pool[x].child[idx + 1];
        g_bt_pool[c].keys[g_bt_pool[c].n] = g_bt_pool[x].keys[idx];
        g_bt_pool[c].vals[g_bt_pool[c].n] = g_bt_pool[x].vals[idx];
        if (!g_bt_pool[c].leaf) g_bt_pool[c].child[g_bt_pool[c].n + 1] = g_bt_pool[s].child[0];
        g_bt_pool[x].keys[idx] = g_bt_pool[s].keys[0]; g_bt_pool[x].vals[idx] = g_bt_pool[s].vals[0];
        for (int i = 1; i < g_bt_pool[s].n; i++) {
            g_bt_pool[s].keys[i - 1] = g_bt_pool[s].keys[i]; g_bt_pool[s].vals[i - 1] = g_bt_pool[s].vals[i];
        }
        if (!g_bt_pool[s].leaf) {
            for (int i = 1; i <= g_bt_pool[s].n; i++) g_bt_pool[s].child[i - 1] = g_bt_pool[s].child[i];
        }
        g_bt_pool[c].n++; g_bt_pool[s].n--;
    } else {
        if (idx != g_bt_pool[x].n) bt_merge(x, idx);
        else bt_merge(x, idx - 1);
    }
}

static void bt_delete(int32_t x, uint64_t k) {
    int idx = 0;
    while (idx < g_bt_pool[x].n && g_bt_pool[x].keys[idx] < k) idx++;
    if (idx < g_bt_pool[x].n && g_bt_pool[x].keys[idx] == k) {
        if (g_bt_pool[x].leaf) {
            for (int i = idx + 1; i < g_bt_pool[x].n; i++) {
                g_bt_pool[x].keys[i - 1] = g_bt_pool[x].keys[i];
                g_bt_pool[x].vals[i - 1] = g_bt_pool[x].vals[i];
            }
            g_bt_pool[x].n--;
        } else {
            int32_t lc = g_bt_pool[x].child[idx], rc = g_bt_pool[x].child[idx + 1];
            if (g_bt_pool[lc].n >= BT_T) {
                int32_t cur = lc;
                while (!g_bt_pool[cur].leaf) cur = g_bt_pool[cur].child[g_bt_pool[cur].n];
                uint64_t pk = g_bt_pool[cur].keys[g_bt_pool[cur].n - 1];
                uint64_t pv = g_bt_pool[cur].vals[g_bt_pool[cur].n - 1];
                g_bt_pool[x].keys[idx] = pk; g_bt_pool[x].vals[idx] = pv;
                bt_delete(lc, pk);
            } else if (g_bt_pool[rc].n >= BT_T) {
                int32_t cur = rc;
                while (!g_bt_pool[cur].leaf) cur = g_bt_pool[cur].child[0];
                uint64_t sk = g_bt_pool[cur].keys[0], sv = g_bt_pool[cur].vals[0];
                g_bt_pool[x].keys[idx] = sk; g_bt_pool[x].vals[idx] = sv;
                bt_delete(rc, sk);
            } else {
                bt_merge(x, idx);
                bt_delete(lc, k);
            }
        }
    } else {
        if (g_bt_pool[x].leaf) return;
        int flag = (idx == g_bt_pool[x].n);
        if (g_bt_pool[g_bt_pool[x].child[idx]].n < BT_T) bt_fill(x, idx);
        if (flag && idx > g_bt_pool[x].n) bt_delete(g_bt_pool[x].child[idx - 1], k);
        else bt_delete(g_bt_pool[x].child[idx], k);
    }
}

static uint64_t bt_pop_min(void) {
    int32_t cur = g_bt_root;
    while (!g_bt_pool[cur].leaf) cur = g_bt_pool[cur].child[0];
    uint64_t k = g_bt_pool[cur].keys[0];
    bt_delete(g_bt_root, k);
    if (g_bt_pool[g_bt_root].n == 0 && !g_bt_pool[g_bt_root].leaf) g_bt_root = g_bt_pool[g_bt_root].child[0];
    return k;
}

static uint64_t bt_pop_max(void) {
    int32_t cur = g_bt_root;
    while (!g_bt_pool[cur].leaf) cur = g_bt_pool[cur].child[g_bt_pool[cur].n];
    uint64_t k = g_bt_pool[cur].keys[g_bt_pool[cur].n - 1];
    bt_delete(g_bt_root, k);
    if (g_bt_pool[g_bt_root].n == 0 && !g_bt_pool[g_bt_root].leaf) g_bt_root = g_bt_pool[g_bt_root].child[0];
    return k;
}

static void bt_init_keys(void) {
    uint64_t st = 314159265358979323ULL;
    for (int i = 0; i < BT_N; i++) g_bt_keys[i] = splitmix64_next(&st);
}

static uint64_t bench_btree_stdlib(void) {
    int n = (int)bench_black_box_u64(BT_N);
    g_bt_alloc = 0;
    g_bt_root = bt_new_node(1);
    for (int i = 0; i < n; i++) bt_insert(g_bt_keys[i], (uint64_t)i * 3ULL + 1ULL);
    uint64_t lsum = 0;
    for (int i = 0; i < n; i++) lsum += bt_get(g_bt_keys[(i * 17) % n]);
    uint64_t pmin = 0, pmax = 0;
    for (int i = 0; i < 2000; i++) {
        pmin ^= bt_pop_min();
        pmax ^= bt_pop_max();
    }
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
        for (int w = 0; w < BS_WORDS; w++) c[w] = g_bs_a[w] | g_bs_b[w];
        for (int w = 0; w < BS_WORDS; w++) c[w] ^= g_bs_a[w];
        for (int w = 0; w < BS_WORDS; w++) c[w] &= g_bs_b[w];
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
    uint64_t pop_sum = 0, idx_sum = 0;
    for (int r = 0; r < rounds; r++) {
        for (int w = 0; w < BS_WORDS; w += 4) {
            __m256i va = _mm256_loadu_si256((const __m256i *)(g_bs_a + w));
            __m256i vb = _mm256_loadu_si256((const __m256i *)(g_bs_b + w));
            __m256i vc = _mm256_and_si256(_mm256_xor_si256(_mm256_or_si256(va, vb), va), vb);
            _mm256_store_si256((__m256i *)(c + w), vc);
        }
        for (int w = 0; w < BS_WORDS; w++) {
            uint64_t x = c[w];
            pop_sum += (uint64_t)__builtin_popcountll(x);
            uint64_t base = (uint64_t)w * 64ULL;
            while (x) {
                idx_sum += base + (uint64_t)__builtin_ctzll(x);
                x &= x - 1;
            }
        }
    }
    return pop_sum * 1000003ULL + idx_sum;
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
    // General arbitrary-U64 hash-indexed LRU cache (4096 buckets, backward-shift delete) + intrusive DLL
    const uint32_t HCAP = 4096, HMASK = HCAP - 1;
    uint64_t hkey[4096];
    int32_t hnode[4096];
    // Bucket occupancy lives in the node index so every uint64_t key is usable.
    for (uint32_t i = 0; i < HCAP; ++i) hnode[i] = -1;
    uint64_t nkey[LRU_CAP], nval[LRU_CAP];
    int32_t prev[LRU_CAP], next[LRU_CAP];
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
                // Re-probe insertion bucket since backward-shift may have moved buckets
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
    static int64_t bit[FW_N + 1];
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
