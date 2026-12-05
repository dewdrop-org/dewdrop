#include "bench_common.h"

// ============================================================================
// 1. Dijkstra Shortest Paths (V = 8,000, E = 48,000 directed weighted graph)
// ============================================================================
#define DIJK_V 8000
#define DIJK_DEG 6
#define DIJK_E (DIJK_V * DIJK_DEG)
#define DIJK_INF 0x3FFFFFFFFFFFFFFFULL

static uint32_t g_dijk_to[DIJK_E];
static uint32_t g_dijk_wt[DIJK_E];

static void dijk_init(void) {
    uint64_t st = 1311768467463790320ULL; // 0x123456789ABCDEF0
    for (uint32_t u = 0; u < DIJK_V; u++) {
        uint32_t base = u * DIJK_DEG;
        g_dijk_to[base] = (u + 1) % DIJK_V;
        g_dijk_wt[base] = (uint32_t)((splitmix64_next(&st) % 500ULL) + 1ULL);
        for (uint32_t k = 1; k < DIJK_DEG; k++) {
            uint64_t r = splitmix64_next(&st);
            g_dijk_to[base + k] = (uint32_t)(r % DIJK_V);
            g_dijk_wt[base + k] = (uint32_t)(((r >> 20) % 1000ULL) + 1ULL);
        }
    }
}

typedef struct { uint64_t dist; uint32_t node; } HeapNode;

static uint64_t bench_dijkstra_idiomatic(void) {
    uint32_t V = (uint32_t)bench_black_box_u64(DIJK_V);
    uint64_t *dist = (uint64_t *)malloc((size_t)V * sizeof(uint64_t));
    HeapNode *heap = (HeapNode *)malloc((size_t)(DIJK_E + 64) * sizeof(HeapNode));
    for (uint32_t i = 0; i < V; i++) dist[i] = DIJK_INF;
    dist[0] = 0;
    size_t hlen = 0;
    heap[hlen++] = (HeapNode){0, 0};

    while (hlen > 0) {
        HeapNode top = heap[0];
        HeapNode last = heap[--hlen];
        if (hlen > 0) {
            size_t pos = 0;
            while (1) {
                size_t l = (pos << 1) + 1;
                if (l >= hlen) break;
                size_t r = l + 1;
                size_t sm = (r < hlen && heap[r].dist < heap[l].dist) ? r : l;
                if (last.dist <= heap[sm].dist) break;
                heap[pos] = heap[sm];
                pos = sm;
            }
            heap[pos] = last;
        }
        if (top.dist > dist[top.node]) continue;
        uint32_t base = top.node * DIJK_DEG;
        for (uint32_t k = 0; k < DIJK_DEG; k++) {
            uint32_t v = g_dijk_to[base + k];
            uint64_t nd = top.dist + g_dijk_wt[base + k];
            if (nd < dist[v]) {
                dist[v] = nd;
                size_t p = hlen++;
                while (p > 0) {
                    size_t par = (p - 1) >> 1;
                    if (heap[par].dist <= nd) break;
                    heap[p] = heap[par];
                    p = par;
                }
                heap[p] = (HeapNode){nd, v};
            }
        }
    }
    uint64_t sum = 0, reach = 0;
    for (uint32_t i = 0; i < V; i++) {
        if (dist[i] < DIJK_INF) { sum += dist[i]; reach++; }
    }
    free(dist);
    free(heap);
    return sum + reach * 1000000007ULL;
}

// Optimized Dijkstra: 4-ary d-heap with packed 64-bit (dist << 16 | node) keys
static uint64_t g_dijk_dist[DIJK_V];
static uint64_t g_dijk_heap[DIJK_E + 64];

static uint64_t bench_dijkstra_optimized(void) {
    uint32_t V = (uint32_t)bench_black_box_u64(DIJK_V);
    uint64_t *dist = g_dijk_dist;
    uint64_t *heap = g_dijk_heap;
    for (uint32_t i = 0; i < V; i++) dist[i] = DIJK_INF;
    dist[0] = 0;
    size_t hlen = 1;
    heap[0] = 0;

    while (hlen > 0) {
        uint64_t top = heap[0];
        uint64_t last = heap[--hlen];
        if (hlen > 0) {
            size_t pos = 0;
            while (1) {
                size_t c = (pos << 2) + 1;
                if (c >= hlen) break;
                size_t best = c;
                uint64_t best_v = heap[c];
                size_t end = c + 4;
                if (end > hlen) end = hlen;
                for (size_t j = c + 1; j < end; j++) {
                    if (heap[j] < best_v) { best_v = heap[j]; best = j; }
                }
                if (last <= best_v) break;
                heap[pos] = best_v;
                pos = best;
            }
            heap[pos] = last;
        }
        uint32_t u = (uint32_t)(top & 65535ULL);
        uint64_t d = top >> 16;
        if (d > dist[u]) continue;
        uint32_t base = u * DIJK_DEG;
        for (uint32_t k = 0; k < DIJK_DEG; k++) {
            uint32_t v = g_dijk_to[base + k];
            uint64_t nd = d + g_dijk_wt[base + k];
            if (nd < dist[v]) {
                dist[v] = nd;
                uint64_t key = (nd << 16) | (uint64_t)v;
                size_t p = hlen++;
                while (p > 0) {
                    size_t par = (p - 1) >> 2;
                    if (heap[par] <= key) break;
                    heap[p] = heap[par];
                    p = par;
                }
                heap[p] = key;
            }
        }
    }
    uint64_t sum = 0, reach = 0;
    for (uint32_t i = 0; i < V; i++) {
        if (dist[i] < DIJK_INF) { sum += dist[i]; reach++; }
    }
    return sum + reach * 1000000007ULL;
}

// ============================================================================
// 2. Kruskal MST (V = 10,000, E = 60,000 weighted undirected edges)
// ============================================================================
#define MST_V 10000
#define MST_E 60000

static uint64_t g_mst_edges[MST_E];
static uint64_t g_mst_work[MST_E];
static uint64_t g_mst_tmp[MST_E];

static void mst_init(void) {
    uint64_t st = 9876543210987654321ULL;
    for (uint32_t i = 0; i < MST_E; i++) {
        uint64_t r = splitmix64_next(&st);
        uint32_t u = (i < MST_V - 1) ? i : (uint32_t)(r % MST_V);
        uint32_t v = (i < MST_V - 1) ? (i + 1) : (uint32_t)((r >> 16) % MST_V);
        uint32_t w = (uint32_t)(((r >> 32) % 65535ULL) + 1ULL);
        g_mst_edges[i] = ((uint64_t)w << 32) | ((uint64_t)u << 16) | (uint64_t)v;
    }
}

static inline void insertion_sort_u64(uint64_t *a, size_t n) {
    for (size_t i = 1; i < n; i++) {
        uint64_t key = a[i];
        size_t j = i;
        while (j > 0 && a[j - 1] > key) {
            a[j] = a[j - 1];
            j--;
        }
        a[j] = key;
    }
}

static void sift_down_u64(uint64_t *a, size_t start, size_t end) {
    size_t root = start;
    uint64_t val = a[root];
    while (2 * root + 1 < end) {
        size_t child = 2 * root + 1;
        if (child + 1 < end && a[child] < a[child + 1]) child++;
        if (val >= a[child]) break;
        a[root] = a[child];
        root = child;
    }
    a[root] = val;
}

static void heapsort_u64(uint64_t *a, size_t n) {
    for (size_t i = n / 2; i > 0; i--) sift_down_u64(a, i - 1, n);
    for (size_t end = n; end > 1; end--) {
        uint64_t t = a[0]; a[0] = a[end - 1]; a[end - 1] = t;
        sift_down_u64(a, 0, end - 1);
    }
}

static void introsort_u64_rec(uint64_t *a, size_t n, int depth) {
    while (n > 24) {
        if (depth == 0) {
            heapsort_u64(a, n);
            return;
        }
        depth--;
        size_t mid = n >> 1;
        if (a[mid] < a[0]) { uint64_t t = a[0]; a[0] = a[mid]; a[mid] = t; }
        if (a[n - 1] < a[0]) { uint64_t t = a[0]; a[0] = a[n - 1]; a[n - 1] = t; }
        if (a[n - 1] < a[mid]) { uint64_t t = a[mid]; a[mid] = a[n - 1]; a[n - 1] = t; }
        uint64_t pivot = a[mid];
        size_t i = 0, j = n - 1;
        for (;;) {
            while (a[i] < pivot) i++;
            while (a[j] > pivot) j--;
            if (i >= j) break;
            uint64_t t = a[i]; a[i] = a[j]; a[j] = t;
            i++; j--;
        }
        size_t left = j + 1;
        size_t right = n - left;
        if (left < right) {
            introsort_u64_rec(a, left, depth);
            a += left;
            n = right;
        } else {
            introsort_u64_rec(a + left, right, depth);
            n = left;
        }
    }
    insertion_sort_u64(a, n);
}

static void sort_u64_idiomatic(uint64_t *a, size_t n) {
    if (n < 2) return;
    int depth = 2 * (63 - __builtin_clzll((unsigned long long)n));
    introsort_u64_rec(a, n, depth);
}

static uint32_t dsu_find_rec(uint32_t *par, uint32_t x) {
    while (par[x] != x) {
        par[x] = par[par[x]];
        x = par[x];
    }
    return x;
}

static uint64_t bench_kruskal_idiomatic(void) {
    uint32_t E = (uint32_t)bench_black_box_u64(MST_E);
    memcpy(g_mst_work, g_mst_edges, (size_t)E * sizeof(uint64_t));
    sort_u64_idiomatic(g_mst_work, E);
    uint32_t par[MST_V], sz[MST_V];
    for (uint32_t i = 0; i < MST_V; i++) { par[i] = i; sz[i] = 1; }
    uint64_t total_w = 0, added = 0;
    for (uint32_t i = 0; i < E; i++) {
        uint64_t e = g_mst_work[i];
        uint32_t u = (uint32_t)((e >> 16) & 65535ULL);
        uint32_t v = (uint32_t)(e & 65535ULL);
        uint32_t ru = dsu_find_rec(par, u), rv = dsu_find_rec(par, v);
        if (ru != rv) {
            if (sz[ru] < sz[rv]) { uint32_t t = ru; ru = rv; rv = t; }
            par[rv] = ru; sz[ru] += sz[rv];
            total_w += (e >> 32);
            added++;
            if (added == MST_V - 1) break;
        }
    }
    return total_w * 1000003ULL + added;
}

static uint64_t bench_kruskal_optimized(void) {
    uint32_t E = (uint32_t)bench_black_box_u64(MST_E);
    // 2-pass 8-bit LSD radix sort on the 16-bit weight in bits 32..47 + path-halving DSU.
    uint32_t c0[256] = {0}, c1[256] = {0};
    for (uint32_t i = 0; i < E; i++) {
        uint64_t e = g_mst_edges[i];
        c0[(e >> 32) & 255]++;
        c1[(e >> 40) & 255]++;
    }
    uint32_t s0 = 0, s1 = 0;
    for (int b = 0; b < 256; b++) {
        uint32_t t0 = c0[b]; c0[b] = s0; s0 += t0;
        uint32_t t1 = c1[b]; c1[b] = s1; s1 += t1;
    }
    for (uint32_t i = 0; i < E; i++) {
        uint64_t e = g_mst_edges[i];
        g_mst_tmp[c0[(e >> 32) & 255]++] = e;
    }
    for (uint32_t i = 0; i < E; i++) {
        uint64_t e = g_mst_tmp[i];
        g_mst_work[c1[(e >> 40) & 255]++] = e;
    }
    uint32_t par[MST_V], sz[MST_V];
    for (uint32_t i = 0; i < MST_V; i++) { par[i] = i; sz[i] = 1; }
    uint64_t total_w = 0, added = 0;
    for (uint32_t i = 0; i < E; i++) {
        uint64_t e = g_mst_work[i];
        uint32_t u = (uint32_t)((e >> 16) & 65535ULL);
        uint32_t v = (uint32_t)(e & 65535ULL);
        while (par[u] != u) { par[u] = par[par[u]]; u = par[u]; }
        while (par[v] != v) { par[v] = par[par[v]]; v = par[v]; }
        if (u != v) {
            if (sz[u] < sz[v]) { uint32_t t = u; u = v; v = t; }
            par[v] = u; sz[u] += sz[v];
            total_w += (e >> 32);
            added++;
            if (added == MST_V - 1) break;
        }
    }
    return total_w * 1000003ULL + added;
}

// ============================================================================
// 3. Tarjan SCC + BFS (V = 16,000, E = 48,000 directed graph)
// ============================================================================
#define SCC_V 16000
#define SCC_DEG 3
#define SCC_E (SCC_V * SCC_DEG)

static uint32_t g_scc_to[SCC_E];

static void scc_init(void) {
    uint64_t st = 246813579246813579ULL;
    for (uint32_t u = 0; u < SCC_V; u++) {
        uint32_t base = u * SCC_DEG;
        for (uint32_t k = 0; k < SCC_DEG; k++) {
            uint64_t r = splitmix64_next(&st);
            if ((r & 3ULL) == 0) {
                g_scc_to[base + k] = (uint32_t)(r % SCC_V);
            } else {
                uint32_t cluster = (u >> 4) << 4;
                g_scc_to[base + k] = (cluster + (uint32_t)(r & 15ULL)) % SCC_V;
            }
        }
    }
}

static uint64_t bench_scc_bfs_idiomatic(void) {
    uint32_t V = (uint32_t)bench_black_box_u64(SCC_V);
    uint32_t *disc = (uint32_t *)calloc(V, sizeof(uint32_t));
    uint32_t *low  = (uint32_t *)calloc(V, sizeof(uint32_t));
    uint8_t  *onst = (uint8_t  *)calloc(V, 1);
    uint32_t *st   = (uint32_t *)malloc(V * sizeof(uint32_t));
    uint32_t *dfs_u = (uint32_t *)malloc(V * sizeof(uint32_t));
    uint32_t *dfs_k = (uint32_t *)malloc(V * sizeof(uint32_t));
    uint32_t timer = 0, st_top = 0, num_scc = 0, max_scc = 0;

    for (uint32_t start = 0; start < V; start++) {
        if (disc[start] != 0) continue;
        uint32_t sp = 0;
        dfs_u[sp] = start; dfs_k[sp] = 0; sp++;
        disc[start] = low[start] = ++timer;
        st[st_top++] = start; onst[start] = 1;

        while (sp > 0) {
            uint32_t u = dfs_u[sp - 1];
            uint32_t k = dfs_k[sp - 1];
            if (k < SCC_DEG) {
                dfs_k[sp - 1] = k + 1;
                uint32_t v = g_scc_to[u * SCC_DEG + k];
                if (disc[v] == 0) {
                    disc[v] = low[v] = ++timer;
                    st[st_top++] = v; onst[v] = 1;
                    dfs_u[sp] = v; dfs_k[sp] = 0; sp++;
                } else if (onst[v] && disc[v] < low[u]) {
                    low[u] = disc[v];
                }
            } else {
                sp--;
                if (sp > 0) {
                    uint32_t p = dfs_u[sp - 1];
                    if (low[u] < low[p]) low[p] = low[u];
                }
                if (low[u] == disc[u]) {
                    uint32_t sz = 0;
                    while (1) {
                        uint32_t w = st[--st_top];
                        onst[w] = 0;
                        sz++;
                        if (w == u) break;
                    }
                    num_scc++;
                    if (sz > max_scc) max_scc = sz;
                }
            }
        }
    }

    uint32_t *q = (uint32_t *)malloc(V * sizeof(uint32_t));
    int32_t *bdist = (int32_t *)malloc(V * sizeof(int32_t));
    for (uint32_t i = 0; i < V; i++) bdist[i] = -1;
    uint32_t qh = 0, qt = 0;
    bdist[0] = 0; q[qt++] = 0;
    uint64_t bfs_sum = 0;
    while (qh < qt) {
        uint32_t u = q[qh++];
        int32_t du = bdist[u];
        bfs_sum += (uint64_t)du;
        uint32_t base = u * SCC_DEG;
        for (uint32_t k = 0; k < SCC_DEG; k++) {
            uint32_t v = g_scc_to[base + k];
            if (bdist[v] < 0) {
                bdist[v] = du + 1;
                q[qt++] = v;
            }
        }
    }
    free(disc); free(low); free(onst); free(st); free(dfs_u); free(dfs_k); free(q); free(bdist);
    return (uint64_t)num_scc * 1000003ULL + (uint64_t)max_scc * 1009ULL + bfs_sum;
}

// Optimized Tarjan SCC (sentinel disc[w]=65535, eliminating onst[] completely) + level-synchronous BFS
static uint64_t bench_scc_bfs_optimized(void) {
    uint32_t V = (uint32_t)bench_black_box_u64(SCC_V);
    uint32_t disc[SCC_V];
    uint32_t st[SCC_V];
    uint32_t dfs[SCC_V];
    uint64_t vis_bits[SCC_V / 64 + 1];

    memset(disc, 0, V * sizeof(uint32_t));
    uint32_t timer = 0, num_scc = 0, max_scc = 0;
    const uint32_t *to = g_scc_to;

    for (uint32_t start = 0; start < V; start++) {
        if (disc[start] != 0) continue;
        timer++;
        disc[start] = timer;
        st[0] = start;
        uint32_t st_top = 1;
        uint32_t depth = 0;
        uint32_t u = start;
        uint32_t k = 0;
        uint32_t low = timer;

        for (;;) {
            if (k < SCC_DEG) {
                uint32_t v = to[u * SCC_DEG + k];
                k++;
                uint32_t dv = disc[v];
                if (dv == 0) {
                    dfs[depth++] = u | (k << 14) | (low << 16);
                    u = v;
                    k = 0;
                    timer++;
                    low = timer;
                    disc[v] = timer;
                    st[st_top++] = v;
                    continue;
                }
                if (dv < low) low = dv;
                continue;
            }
            if (low == disc[u]) {
                uint32_t sz = 0;
                for (;;) {
                    uint32_t w = st[--st_top];
                    disc[w] = 65535u;
                    sz++;
                    if (w == u) break;
                }
                num_scc++;
                if (sz > max_scc) max_scc = sz;
            }
            if (depth == 0) break;
            uint32_t frame = dfs[--depth];
            u = frame & 16383u;
            k = (frame >> 14) & 3u;
            uint32_t parent_low = frame >> 16;
            if (parent_low < low) low = parent_low;
        }
    }

    // Level-synchronous BFS reusing stack buffer `st` as queue and 2 KiB L1 `vis_bits`.
    memset(vis_bits, 0, sizeof(vis_bits));
    vis_bits[0] = 1ULL;
    uint32_t qh = 0, qt = 1;
    st[0] = 0;
    uint64_t bfs_sum = 0, depth = 0;
    while (qh < qt) {
        uint32_t level_end = qt;
        bfs_sum += depth * (uint64_t)(level_end - qh);
        while (qh < level_end) {
            uint32_t base = st[qh++] * SCC_DEG;
            for (uint32_t k = 0; k < SCC_DEG; k++) {
                uint32_t v = to[base + k];
                uint64_t mask = 1ULL << (v & 63);
                if ((vis_bits[v >> 6] & mask) == 0) {
                    vis_bits[v >> 6] |= mask;
                    st[qt++] = v;
                }
            }
        }
        depth++;
    }
    return (uint64_t)num_scc * 1000003ULL + (uint64_t)max_scc * 1009ULL + bfs_sum;
}

int main(void) {
    dijk_init();
    mst_init();
    scc_init();
    bench_run("dijkstra", "idiomatic", bench_dijkstra_idiomatic, 15000000ULL, 15);
    bench_run("dijkstra", "optimized", bench_dijkstra_optimized, 15000000ULL, 15);
    bench_run("kruskal_mst", "idiomatic", bench_kruskal_idiomatic, 15000000ULL, 15);
    bench_run("kruskal_mst", "optimized", bench_kruskal_optimized, 15000000ULL, 15);
    bench_run("graph_scc_bfs", "idiomatic", bench_scc_bfs_idiomatic, 15000000ULL, 15);
    bench_run("graph_scc_bfs", "optimized", bench_scc_bfs_optimized, 15000000ULL, 15);
    return 0;
}
