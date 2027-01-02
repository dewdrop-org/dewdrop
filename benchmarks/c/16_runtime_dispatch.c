#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// Suite 16: Schedulers, Loop Nesting, Conjugate Gradient & Factorization
// 1. richards           (OS task scheduler simulation: struct+linked-list dispatch vs flat SoA+bitmask scheduler)
// 2. havlak             (CFG loop-nesting forest finder: adj-list+2-pass UF vs flat CSR+path-halving UF+stamp array)
// 3. conjugate_gradient (Sparse SPD Conjugate Gradient, N=8192, 30 iters: separate passes vs fused SpMV/dot + AVX2)
// 4. factor_rho         (Factor 2000 31-bit odd ints: trial+MR+Floyd rho vs prime-wheel+Montgomery MR+Brent batched rho)

// ============================================================================
// 1. Richards (OS task scheduler simulation)
// ============================================================================
#define RICHARDS_COUNT 40000

enum {
    R_IDLER = 0,
    R_WORKER = 1,
    R_HANDLER_A = 2,
    R_HANDLER_B = 3,
    R_DEVICE_A = 4,
    R_DEVICE_B = 5,
    R_TASKS = 6
};

typedef struct RPacket {
    struct RPacket *next;
    int task;
    bool is_work;
    int datum;
    uint8_t data[4];
} RPacket;

typedef struct {
    bool waiting;
    bool holding;
    RPacket *input;
    int control;
    int count;
    int destination;
    RPacket *work_queue;
    RPacket *device_queue;
    RPacket *pending;
} RTask;

typedef struct {
    RTask tasks[R_TASKS];
    int current;
    uint64_t queued;
    uint64_t held;
    uint64_t datum_sum;
} RSystem;

static RPacket *r_append(RPacket *queue, RPacket *packet) {
    packet->next = NULL;
    if (!queue) return packet;
    RPacket *last = queue;
    while (last->next) last = last->next;
    last->next = packet;
    return queue;
}

static int r_wait(RSystem *sys) {
    sys->tasks[sys->current].waiting = true;
    return sys->current;
}

static int r_hold(RSystem *sys) {
    sys->held++;
    sys->tasks[sys->current].holding = true;
    return sys->current - 1;
}

static int r_release(RSystem *sys, int task) {
    sys->tasks[task].holding = false;
    return task > sys->current ? task : sys->current;
}

static int r_send(RSystem *sys, RPacket *packet) {
    int task = packet->task;
    sys->queued++;
    packet->task = sys->current;
    bool had_none = (sys->tasks[task].input == NULL);
    sys->tasks[task].input = r_append(sys->tasks[task].input, packet);
    return (had_none && task > sys->current) ? task : sys->current;
}

static int r_idler(RSystem *sys, RTask *t) {
    t->count--;
    if (t->count == 0) return r_hold(sys);
    if ((t->control & 1) == 0) {
        t->control >>= 1;
        return r_release(sys, R_DEVICE_A);
    }
    t->control = (t->control >> 1) ^ 53256;
    return r_release(sys, R_DEVICE_B);
}

static int r_worker(RSystem *sys, RTask *t, RPacket *work) {
    if (!work) return r_wait(sys);
    t->destination = (t->destination == R_HANDLER_A) ? R_HANDLER_B : R_HANDLER_A;
    work->task = t->destination;
    work->datum = 0;
    for (int i = 0; i < 4; i++) {
        t->count = (t->count % 26) + 1;
        work->data[i] = (uint8_t)('A' + t->count - 1);
    }
    return r_send(sys, work);
}

static int r_handler(RSystem *sys, RTask *t, RPacket *packet) {
    if (packet) {
        if (packet->is_work)
            t->work_queue = r_append(t->work_queue, packet);
        else
            t->device_queue = r_append(t->device_queue, packet);
    }
    RPacket *work = t->work_queue;
    if (!work) return r_wait(sys);
    if (work->datum == 4) {
        t->work_queue = work->next;
        return r_send(sys, work);
    }
    RPacket *device = t->device_queue;
    if (!device) return r_wait(sys);
    t->device_queue = device->next;
    device->datum = (int)work->data[work->datum];
    work->datum++;
    return r_send(sys, device);
}

static int r_device(RSystem *sys, RTask *t, RPacket *packet) {
    if (packet) {
        t->pending = packet;
        return r_hold(sys);
    }
    if (!t->pending) return r_wait(sys);
    packet = t->pending;
    t->pending = NULL;
    sys->datum_sum += (uint64_t)packet->datum;
    return r_send(sys, packet);
}

static int r_run(RSystem *sys, int task) {
    RTask *t = &sys->tasks[task];
    RPacket *packet = NULL;
    if (t->waiting && t->input) {
        packet = t->input;
        t->input = packet->next;
        t->waiting = false;
    }
    sys->current = task;
    switch (task) {
        case R_IDLER: return r_idler(sys, t);
        case R_WORKER: return r_worker(sys, t, packet);
        case R_HANDLER_A:
        case R_HANDLER_B: return r_handler(sys, t, packet);
        default: return r_device(sys, t, packet);
    }
}

static uint64_t bench_richards_idiomatic(void) {
    RSystem sys;
    memset(&sys, 0, sizeof(sys));
    RPacket *pool[8];
    for (int i = 0; i < 8; i++) {
        pool[i] = (RPacket *)calloc(1, sizeof(RPacket));
    }

    sys.tasks[R_IDLER].control = 1;
    sys.tasks[R_IDLER].count = RICHARDS_COUNT;

    sys.tasks[R_WORKER].waiting = true;
    sys.tasks[R_WORKER].destination = R_HANDLER_A;
    for (int i = 0; i < 2; i++) {
        pool[i]->task = R_WORKER;
        pool[i]->is_work = true;
        sys.tasks[R_WORKER].input = r_append(sys.tasks[R_WORKER].input, pool[i]);
    }

    sys.tasks[R_HANDLER_A].waiting = true;
    for (int i = 2; i < 5; i++) {
        pool[i]->task = R_DEVICE_A;
        pool[i]->is_work = false;
        sys.tasks[R_HANDLER_A].input = r_append(sys.tasks[R_HANDLER_A].input, pool[i]);
    }

    sys.tasks[R_HANDLER_B].waiting = true;
    for (int i = 5; i < 8; i++) {
        pool[i]->task = R_DEVICE_B;
        pool[i]->is_work = false;
        sys.tasks[R_HANDLER_B].input = r_append(sys.tasks[R_HANDLER_B].input, pool[i]);
    }

    sys.tasks[R_DEVICE_A].waiting = true;
    sys.tasks[R_DEVICE_B].waiting = true;

    int task = R_DEVICE_B;
    while (task >= 0) {
        RTask *t = &sys.tasks[task];
        if (t->holding || (t->waiting && !t->input)) {
            task--;
        } else {
            task = r_run(&sys, task);
        }
    }

    uint64_t chk = (sys.queued << 32)
                 ^ (sys.held * 2654435761ULL)
                 ^ (sys.datum_sum * 0x9e3779b97f4a7c15ULL)
                 ^ (uint64_t)(uint32_t)sys.tasks[R_IDLER].control;
    for (int i = 0; i < 8; i++) free(pool[i]);
    return chk;
}

static const int g_msb6[64] = {
    -1, 0, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3,
     4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4,
     5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
     5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5
};

static uint64_t bench_richards_optimized(void) {
    // Flat SoA packet pool (8 packets, -1 = none)
    int pkt_next[8]      = {1, -1, 3, 4, -1, 6, 7, -1};
    int pkt_task[8]      = {R_WORKER, R_WORKER, R_DEVICE_A, R_DEVICE_A, R_DEVICE_A, R_DEVICE_B, R_DEVICE_B, R_DEVICE_B};
    uint32_t pkt_work[8] = {1u, 1u, 0u, 0u, 0u, 0u, 0u, 0u};
    uint32_t pkt_datum[8]= {0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u};
    uint32_t pkt_data[8] = {0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u};

    // Flat O(1) head/tail input queues for 6 tasks
    int in_head[6] = {-1, 0, 2, 5, -1, -1};
    int in_tail[6] = {-1, 1, 4, 7, -1, -1};

    // Handler work/device queues (indexed by task - 2)
    int wk_head[2] = {-1, -1};
    int wk_tail[2] = {-1, -1};
    int dv_head[2] = {-1, -1};
    int dv_tail[2] = {-1, -1};

    // Device pending packet (indexed by task - 4)
    int dev_pending[2] = {-1, -1};

    // Bitmasks over 6 tasks
    uint32_t waiting_mask  = (1u << R_WORKER) | (1u << R_HANDLER_A) | (1u << R_HANDLER_B) | (1u << R_DEVICE_A) | (1u << R_DEVICE_B);
    uint32_t holding_mask  = 0u;
    uint32_t runnable_mask = (1u << R_IDLER) | (1u << R_WORKER) | (1u << R_HANDLER_A) | (1u << R_HANDLER_B);

    int idler_control = 1;
    int idler_count = (int)bench_black_box_u64((uint64_t)RICHARDS_COUNT);
    int worker_dest = R_HANDLER_A;
    int worker_count = 0;

    uint64_t queued = 0;
    uint64_t held = 0;
    uint64_t datum_sum = 0;

    while (runnable_mask != 0u) {
        int cur = g_msb6[runnable_mask];
        uint32_t bit = 1u << (uint32_t)cur;
        int pkt = -1;
        if ((waiting_mask & bit) != 0u && in_head[cur] >= 0) {
            pkt = in_head[cur];
            int nxt = pkt_next[pkt];
            in_head[cur] = nxt;
            if (nxt < 0) in_tail[cur] = -1;
            waiting_mask &= ~bit;
        }

        int send_pkt = -1;
        if (cur == R_IDLER) {
            idler_count--;
            if (idler_count == 0) {
                held++;
                holding_mask |= bit;
                runnable_mask &= ~bit;
            } else {
                int rel;
                if ((idler_control & 1) == 0) {
                    idler_control >>= 1;
                    rel = R_DEVICE_A;
                } else {
                    idler_control = (idler_control >> 1) ^ 53256;
                    rel = R_DEVICE_B;
                }
                uint32_t rbit = 1u << (uint32_t)rel;
                holding_mask &= ~rbit;
                if ((waiting_mask & rbit) == 0u || in_head[rel] >= 0) {
                    runnable_mask |= rbit;
                }
            }
        } else if (cur == R_WORKER) {
            if (pkt < 0) {
                waiting_mask |= bit;
                if (in_head[cur] < 0) runnable_mask &= ~bit;
            } else {
                worker_dest = (worker_dest == R_HANDLER_A) ? R_HANDLER_B : R_HANDLER_A;
                pkt_task[pkt] = worker_dest;
                pkt_datum[pkt] = 0u;
                uint32_t packed = 0u;
                int c = worker_count;
                c = (c == 26) ? 1 : (c + 1); packed |= (uint32_t)('A' + c - 1);
                c = (c == 26) ? 1 : (c + 1); packed |= (uint32_t)('A' + c - 1) << 8;
                c = (c == 26) ? 1 : (c + 1); packed |= (uint32_t)('A' + c - 1) << 16;
                c = (c == 26) ? 1 : (c + 1); packed |= (uint32_t)('A' + c - 1) << 24;
                worker_count = c;
                pkt_data[pkt] = packed;
                send_pkt = pkt;
            }
        } else if (cur <= R_HANDLER_B) {
            int h = cur - R_HANDLER_A;
            if (pkt >= 0) {
                pkt_next[pkt] = -1;
                if (pkt_work[pkt] != 0u) {
                    if (wk_head[h] < 0) { wk_head[h] = pkt; wk_tail[h] = pkt; }
                    else { pkt_next[wk_tail[h]] = pkt; wk_tail[h] = pkt; }
                } else {
                    if (dv_head[h] < 0) { dv_head[h] = pkt; dv_tail[h] = pkt; }
                    else { pkt_next[dv_tail[h]] = pkt; dv_tail[h] = pkt; }
                }
            }
            int wk = wk_head[h];
            if (wk < 0) {
                waiting_mask |= bit;
                if (in_head[cur] < 0) runnable_mask &= ~bit;
            } else if (pkt_datum[wk] == 4u) {
                int wn = pkt_next[wk];
                wk_head[h] = wn;
                if (wn < 0) wk_tail[h] = -1;
                send_pkt = wk;
            } else {
                int dv = dv_head[h];
                if (dv < 0) {
                    waiting_mask |= bit;
                    if (in_head[cur] < 0) runnable_mask &= ~bit;
                } else {
                    int dn = pkt_next[dv];
                    dv_head[h] = dn;
                    if (dn < 0) dv_tail[h] = -1;
                    uint32_t d = pkt_datum[wk];
                    pkt_datum[dv] = (pkt_data[wk] >> (d << 3)) & 255u;
                    pkt_datum[wk] = d + 1u;
                    send_pkt = dv;
                }
            }
        } else {
            int d = cur - R_DEVICE_A;
            if (pkt >= 0) {
                dev_pending[d] = pkt;
                held++;
                holding_mask |= bit;
                runnable_mask &= ~bit;
            } else if (dev_pending[d] < 0) {
                waiting_mask |= bit;
                if (in_head[cur] < 0) runnable_mask &= ~bit;
            } else {
                send_pkt = dev_pending[d];
                dev_pending[d] = -1;
                datum_sum += (uint64_t)pkt_datum[send_pkt];
            }
        }

        if (send_pkt >= 0) {
            int dst = pkt_task[send_pkt];
            queued++;
            pkt_task[send_pkt] = cur;
            pkt_next[send_pkt] = -1;
            if (in_head[dst] < 0) {
                in_head[dst] = send_pkt;
                in_tail[dst] = send_pkt;
                uint32_t dbit = 1u << (uint32_t)dst;
                if ((holding_mask & dbit) == 0u) runnable_mask |= dbit;
            } else {
                pkt_next[in_tail[dst]] = send_pkt;
                in_tail[dst] = send_pkt;
            }
        }
    }

    return (queued << 32)
         ^ (held * 2654435761ULL)
         ^ (datum_sum * 0x9e3779b97f4a7c15ULL)
         ^ (uint64_t)(uint32_t)idler_control;
}

// ============================================================================
// 2. Havlak (CFG loop-nesting forest finder)
// ============================================================================
#define HAVLAK_OUTER_LOOPS 30
#define HAVLAK_GRAPHS 6

static const int g_base_loop[15][2] = {
    {0, 1}, {1, 2}, {1, 3}, {2, 4}, {3, 4}, {4, 5}, {5, 6}, {5, 7},
    {6, 8}, {7, 8}, {8, 9}, {8, 5}, {4, 1}, {9, 0}, {9, 10},
};

typedef struct {
    int *items;
    int count;
    int capacity;
} HList;

static void hlist_push(HList *list, int item) {
    if (list->count == list->capacity) {
        int nc = list->capacity ? list->capacity * 2 : 4;
        list->items = (int *)realloc(list->items, (size_t)nc * sizeof(int));
        list->capacity = nc;
    }
    list->items[list->count++] = item;
}

typedef struct {
    int count;
    int edge_count;
    // Idiomatic adjacency lists
    HList *succ;
    HList *pred;
    // Optimized flat CSR
    int *succ_off;
    int *succ_adj;
    int *pred_off;
    int *pred_adj;
} HGraph;

static HGraph g_havlak_graphs[HAVLAK_GRAPHS];
static int g_havlak_max_nodes = 0;
static int g_havlak_max_edges = 0;

// Pre-allocated scratch for Havlak optimized
static int *g_hav_number;
static int *g_hav_order;
static int *g_hav_last;
static int *g_hav_stk_node;
static int *g_hav_stk_idx;
static int *g_hav_back_cnt;
static int *g_hav_other_cnt;
static int *g_hav_back_off;
static int *g_hav_other_off;
static int *g_hav_back_adj;
static int *g_hav_other_adj;
static int *g_hav_parent;
static int *g_hav_header;
static uint32_t *g_hav_pooled_stamp;
static uint32_t *g_hav_is_hdr_stamp;
static int *g_hav_pool;
static int *g_hav_depth;
static uint32_t g_hav_stamp = 1;

static int havlak_nest(HList *links, uint64_t *rng, int at, int depth) {
    int top = at++;
    hlist_push(links, top);
    hlist_push(links, at);
    int children = 1 + (int)(splitmix64_next(rng) % 6ULL);
    for (int c = 0; c < children; c++) {
        if ((splitmix64_next(rng) % 4ULL) == 0ULL && depth < 5) {
            at = havlak_nest(links, rng, at, depth + 1);
        } else {
            for (int i = 0; i < 15; i++) {
                hlist_push(links, at + g_base_loop[i][0]);
                hlist_push(links, at + g_base_loop[i][1]);
            }
            at += 10;
        }
    }
    hlist_push(links, at);
    hlist_push(links, at + 1);
    hlist_push(links, at);
    hlist_push(links, top);
    return at + 1;
}

static void havlak_init(void) {
    uint64_t rng = 0ULL;
    HList links = {NULL, 0, 0};
    for (int g = 0; g < HAVLAK_GRAPHS; g++) {
        links.count = 0;
        hlist_push(&links, 0);
        hlist_push(&links, 2);
        int at = 2;
        for (int i = 0; i < HAVLAK_OUTER_LOOPS; i++) {
            at = havlak_nest(&links, &rng, at, 1);
        }
        hlist_push(&links, at);
        hlist_push(&links, 1);

        int n = at + 1;
        int m = links.count / 2;
        if (n > g_havlak_max_nodes) g_havlak_max_nodes = n;
        if (m > g_havlak_max_edges) g_havlak_max_edges = m;

        HGraph *gr = &g_havlak_graphs[g];
        gr->count = n;
        gr->edge_count = m;
        gr->succ = (HList *)calloc((size_t)n, sizeof(HList));
        gr->pred = (HList *)calloc((size_t)n, sizeof(HList));
        for (int i = 0; i < links.count; i += 2) {
            int u = links.items[i];
            int v = links.items[i + 1];
            hlist_push(&gr->succ[u], v);
            hlist_push(&gr->pred[v], u);
        }

        // Build flat CSR
        gr->succ_off = (int *)calloc((size_t)(n + 1), sizeof(int));
        gr->pred_off = (int *)calloc((size_t)(n + 1), sizeof(int));
        for (int u = 0; u < n; u++) {
            gr->succ_off[u + 1] = gr->succ_off[u] + gr->succ[u].count;
            gr->pred_off[u + 1] = gr->pred_off[u] + gr->pred[u].count;
        }
        gr->succ_adj = (int *)malloc((size_t)m * sizeof(int));
        gr->pred_adj = (int *)malloc((size_t)m * sizeof(int));
        for (int u = 0; u < n; u++) {
            int so = gr->succ_off[u];
            for (int k = 0; k < gr->succ[u].count; k++) gr->succ_adj[so + k] = gr->succ[u].items[k];
            int po = gr->pred_off[u];
            for (int k = 0; k < gr->pred[u].count; k++) gr->pred_adj[po + k] = gr->pred[u].items[k];
        }
    }
    free(links.items);

    size_t mn = (size_t)g_havlak_max_nodes;
    size_t me = (size_t)g_havlak_max_edges;
    g_hav_number = (int *)malloc(mn * sizeof(int));
    g_hav_order = (int *)malloc(mn * sizeof(int));
    g_hav_last = (int *)malloc(mn * sizeof(int));
    g_hav_stk_node = (int *)malloc(mn * sizeof(int));
    g_hav_stk_idx = (int *)malloc(mn * sizeof(int));
    g_hav_back_cnt = (int *)malloc(mn * sizeof(int));
    g_hav_other_cnt = (int *)malloc(mn * sizeof(int));
    g_hav_back_off = (int *)malloc((mn + 1) * sizeof(int));
    g_hav_other_off = (int *)malloc((mn + 1) * sizeof(int));
    g_hav_back_adj = (int *)malloc(me * sizeof(int));
    g_hav_other_adj = (int *)malloc(me * sizeof(int));
    g_hav_parent = (int *)malloc(mn * sizeof(int));
    g_hav_header = (int *)malloc(mn * sizeof(int));
    g_hav_pooled_stamp = (uint32_t *)calloc(mn, sizeof(uint32_t));
    g_hav_is_hdr_stamp = (uint32_t *)calloc(mn, sizeof(uint32_t));
    g_hav_pool = (int *)malloc(mn * sizeof(int));
    g_hav_depth = (int *)malloc(mn * sizeof(int));
}

static int havlak_find_2pass(int *parent, int x) {
    int r = x;
    while (parent[r] != r) r = parent[r];
    while (parent[x] != r) {
        int nxt = parent[x];
        parent[x] = r;
        x = nxt;
    }
    return r;
}

static uint64_t bench_havlak_idiomatic(void) {
    uint64_t total_loops = 0;
    uint64_t total_depths = 0;
    for (int g = 0; g < HAVLAK_GRAPHS; g++) {
        const HGraph *gr = &g_havlak_graphs[g];
        int count = gr->count;
        int *number = (int *)malloc((size_t)count * sizeof(int));
        int *order = (int *)malloc((size_t)count * sizeof(int));
        int *last = (int *)malloc((size_t)count * sizeof(int));
        int *stk_node = (int *)malloc((size_t)count * sizeof(int));
        int *stk_idx = (int *)malloc((size_t)count * sizeof(int));
        for (int i = 0; i < count; i++) number[i] = -1;

        // Iterative DFS numbering
        int numbered = 0;
        number[0] = 0;
        order[0] = 0;
        numbered = 1;
        stk_node[0] = 0;
        stk_idx[0] = 0;
        int sp = 1;
        while (sp > 0) {
            int u = stk_node[sp - 1];
            int ei = stk_idx[sp - 1];
            if (ei < gr->succ[u].count) {
                stk_idx[sp - 1] = ei + 1;
                int nxt = gr->succ[u].items[ei];
                if (number[nxt] < 0) {
                    int here = numbered++;
                    number[nxt] = here;
                    order[here] = nxt;
                    stk_node[sp] = nxt;
                    stk_idx[sp] = 0;
                    sp++;
                }
            } else {
                last[number[u]] = numbered - 1;
                sp--;
            }
        }

        HList *back = (HList *)calloc((size_t)count, sizeof(HList));
        HList *other = (HList *)calloc((size_t)count, sizeof(HList));
        for (int w = 0; w < count; w++) {
            HList pw = gr->pred[order[w]];
            int lw = last[w];
            for (int i = 0; i < pw.count; i++) {
                int v = number[pw.items[i]];
                if (w <= v && v <= lw) hlist_push(&back[w], v);
                else hlist_push(&other[w], v);
            }
        }

        int *parent = (int *)malloc((size_t)count * sizeof(int));
        int *header = (int *)malloc((size_t)count * sizeof(int));
        uint8_t *pooled = (uint8_t *)calloc((size_t)count, sizeof(uint8_t));
        uint8_t *is_header = (uint8_t *)calloc((size_t)count, sizeof(uint8_t));
        for (int w = 0; w < count; w++) {
            parent[w] = w;
            header[w] = w;
        }

        for (int w = count - 1; w >= 0; w--) {
            HList pool = {NULL, 0, 0};
            int lw = last[w];
            for (int i = 0; i < back[w].count; i++) {
                int v = back[w].items[i];
                if (v == w) {
                    is_header[w] = 1;
                    continue;
                }
                int x = havlak_find_2pass(parent, v);
                if (!pooled[x]) {
                    pooled[x] = 1;
                    hlist_push(&pool, x);
                }
            }
            for (int i = 0; i < pool.count; i++) {
                HList ox = other[pool.items[i]];
                for (int j = 0; j < ox.count; j++) {
                    int y = havlak_find_2pass(parent, ox.items[j]);
                    if (y != w && w <= y && y <= lw && !pooled[y]) {
                        pooled[y] = 1;
                        hlist_push(&pool, y);
                    }
                }
            }
            if (pool.count > 0) is_header[w] = 1;
            for (int i = 0; i < pool.count; i++) {
                int x = pool.items[i];
                parent[x] = w;
                header[x] = w;
            }
            free(pool.items);
        }

        int *depth = (int *)malloc((size_t)count * sizeof(int));
        for (int w = 0; w < count; w++) {
            depth[w] = (header[w] == w) ? 1 : (depth[header[w]] + 1);
            if (is_header[w]) {
                total_loops += 1;
                total_depths += (uint64_t)depth[w];
            }
        }

        for (int w = 0; w < count; w++) {
            free(back[w].items);
            free(other[w].items);
        }
        free(back);
        free(other);
        free(number);
        free(order);
        free(last);
        free(stk_node);
        free(stk_idx);
        free(parent);
        free(header);
        free(pooled);
        free(is_header);
        free(depth);
    }
    return (total_loops << 32) ^ (total_depths * 2654435761ULL);
}

static inline int havlak_find_halving(int *restrict parent, int x) {
    while (parent[x] != x) {
        int p = parent[x];
        parent[x] = parent[p];
        x = parent[x];
    }
    return x;
}

static uint64_t bench_havlak_optimized(void) {
    uint64_t total_loops = 0;
    uint64_t total_depths = 0;

    int *restrict number = g_hav_number;
    int *restrict order = g_hav_order;
    int *restrict last = g_hav_last;
    int *restrict stk_node = g_hav_stk_node;
    int *restrict stk_idx = g_hav_stk_idx;
    int *restrict back_cnt = g_hav_back_cnt;
    int *restrict other_cnt = g_hav_other_cnt;
    int *restrict back_off = g_hav_back_off;
    int *restrict other_off = g_hav_other_off;
    int *restrict back_adj = g_hav_back_adj;
    int *restrict other_adj = g_hav_other_adj;
    int *restrict parent = g_hav_parent;
    int *restrict header = g_hav_header;
    uint32_t *restrict pooled_stamp = g_hav_pooled_stamp;
    uint32_t *restrict is_hdr_stamp = g_hav_is_hdr_stamp;
    int *restrict pool = g_hav_pool;
    int *restrict depth = g_hav_depth;

    for (int g = 0; g < HAVLAK_GRAPHS; g++) {
        const HGraph *gr = &g_havlak_graphs[g];
        int count = gr->count;
        const int *restrict succ_off = gr->succ_off;
        const int *restrict succ_adj = gr->succ_adj;
        const int *restrict pred_off = gr->pred_off;
        const int *restrict pred_adj = gr->pred_adj;

        uint32_t stamp = ++g_hav_stamp;
        if (stamp == 0u) {
            memset(pooled_stamp, 0, (size_t)g_havlak_max_nodes * sizeof(uint32_t));
            memset(is_hdr_stamp, 0, (size_t)g_havlak_max_nodes * sizeof(uint32_t));
            stamp = ++g_hav_stamp;
        }

        for (int i = 0; i < count; i++) number[i] = -1;

        // Iterative DFS using CSR succ_off / succ_adj
        number[0] = 0;
        order[0] = 0;
        int numbered = 1;
        stk_node[0] = 0;
        stk_idx[0] = succ_off[0];
        int sp = 1;
        while (sp > 0) {
            int u = stk_node[sp - 1];
            int ei = stk_idx[sp - 1];
            int end = succ_off[u + 1];
            if (ei < end) {
                stk_idx[sp - 1] = ei + 1;
                int nxt = succ_adj[ei];
                if (number[nxt] < 0) {
                    int here = numbered++;
                    number[nxt] = here;
                    order[here] = nxt;
                    stk_node[sp] = nxt;
                    stk_idx[sp] = succ_off[nxt];
                    sp++;
                }
            } else {
                last[number[u]] = numbered - 1;
                sp--;
            }
        }

        // Pass 1: count back and other predecessors per DFS node w
        int b_sum = 0;
        int o_sum = 0;
        for (int w = 0; w < count; w++) {
            back_off[w] = b_sum;
            other_off[w] = o_sum;
            int u = order[w];
            int ps = pred_off[u];
            int pe = pred_off[u + 1];
            int lw = last[w];
            int bc = 0;
            int oc = 0;
            for (int k = ps; k < pe; k++) {
                int v = number[pred_adj[k]];
                if (v >= w && v <= lw) bc++;
                else oc++;
            }
            back_cnt[w] = b_sum;
            other_cnt[w] = o_sum;
            b_sum += bc;
            o_sum += oc;
        }
        back_off[count] = b_sum;
        other_off[count] = o_sum;

        // Pass 2: scatter into flat CSR back_adj and other_adj
        for (int w = 0; w < count; w++) {
            int u = order[w];
            int ps = pred_off[u];
            int pe = pred_off[u + 1];
            int lw = last[w];
            int bi = back_cnt[w];
            int oi = other_cnt[w];
            for (int k = ps; k < pe; k++) {
                int v = number[pred_adj[k]];
                if (v >= w && v <= lw) back_adj[bi++] = v;
                else other_adj[oi++] = v;
            }
        }

        for (int w = 0; w < count; w++) {
            parent[w] = w;
            header[w] = w;
        }

        for (int w = count - 1; w >= 0; w--) {
            int bs = back_off[w];
            int be = back_off[w + 1];
            if (bs == be) continue;

            int lw = last[w];
            int pool_len = 0;
            for (int k = bs; k < be; k++) {
                int v = back_adj[k];
                if (v == w) {
                    is_hdr_stamp[w] = stamp;
                    continue;
                }
                int x = havlak_find_halving(parent, v);
                if (pooled_stamp[x] != stamp) {
                    pooled_stamp[x] = stamp;
                    pool[pool_len++] = x;
                }
            }
            for (int i = 0; i < pool_len; i++) {
                int px = pool[i];
                int os = other_off[px];
                int oe = other_off[px + 1];
                for (int k = os; k < oe; k++) {
                    int y = havlak_find_halving(parent, other_adj[k]);
                    if (y != w && y >= w && y <= lw && pooled_stamp[y] != stamp) {
                        pooled_stamp[y] = stamp;
                        pool[pool_len++] = y;
                    }
                }
            }
            if (pool_len > 0) is_hdr_stamp[w] = stamp;
            for (int i = 0; i < pool_len; i++) {
                int x = pool[i];
                parent[x] = w;
                header[x] = w;
            }
        }

        for (int w = 0; w < count; w++) {
            int hw = header[w];
            int dw = (hw == w) ? 1 : (depth[hw] + 1);
            depth[w] = dw;
            if (is_hdr_stamp[w] == stamp) {
                total_loops += 1;
                total_depths += (uint64_t)dw;
            }
        }
    }
    return (total_loops << 32) ^ (total_depths * 2654435761ULL);
}

// ============================================================================
// 3. Conjugate Gradient (Sparse SPD system, N=8192, 30 iterations)
// ============================================================================
#define CG_N 8192u
#define CG_MASK 8191u
#define CG_EDGES_GEN (4u * CG_N)
#define CG_ITERS 30u

static uint32_t g_cg_starts[CG_N + 1u];
static uint32_t *g_cg_cols;
static double *g_cg_vals;
static double g_cg_b[CG_N];

static double g_cg_x[CG_N];
static double g_cg_r[CG_N];
static double g_cg_p[CG_N];
static double g_cg_q[CG_N];

static void cg_init(void) {
    uint64_t seed = 0ULL;
    uint32_t *ef = (uint32_t *)malloc(CG_EDGES_GEN * sizeof(uint32_t));
    uint32_t *et = (uint32_t *)malloc(CG_EDGES_GEN * sizeof(uint32_t));
    double *ew = (double *)malloc(CG_EDGES_GEN * sizeof(double));
    uint32_t count = 0;
    const double inv2_52 = 1.0 / 4503599627370496.0;

    for (uint32_t k = 0; k < CG_EDGES_GEN; k++) {
        uint32_t i = (uint32_t)(splitmix64_next(&seed) & (uint64_t)CG_MASK);
        uint32_t j = (uint32_t)(splitmix64_next(&seed) & (uint64_t)CG_MASK);
        double w = (double)(splitmix64_next(&seed) >> 12) * inv2_52;
        if (i != j) {
            ef[count] = i;
            et[count] = j;
            ew[count] = w;
            count++;
        }
    }

    g_cg_starts[0] = 0;
    for (uint32_t i = 0; i < CG_N; i++) g_cg_starts[i + 1u] = 1u;
    for (uint32_t k = 0; k < count; k++) {
        g_cg_starts[ef[k] + 1u]++;
        g_cg_starts[et[k] + 1u]++;
    }
    for (uint32_t i = 0; i < CG_N; i++) g_cg_starts[i + 1u] += g_cg_starts[i];

    uint32_t nnz = g_cg_starts[CG_N];
    g_cg_cols = (uint32_t *)malloc((size_t)nnz * sizeof(uint32_t));
    g_cg_vals = (double *)malloc((size_t)nnz * sizeof(double));
    uint32_t *filled = (uint32_t *)malloc(CG_N * sizeof(uint32_t));
    for (uint32_t i = 0; i < CG_N; i++) filled[i] = g_cg_starts[i] + 1u;

    for (uint32_t k = 0; k < count; k++) {
        uint32_t u = ef[k];
        uint32_t v = et[k];
        double w = ew[k];
        g_cg_cols[filled[u]] = v;
        g_cg_vals[filled[u]++] = -w;
        g_cg_cols[filled[v]] = u;
        g_cg_vals[filled[v]++] = -w;
    }

    for (uint32_t i = 0; i < CG_N; i++) {
        double sum = 0.0;
        for (uint32_t k = g_cg_starts[i] + 1u; k < g_cg_starts[i + 1u]; k++) {
            sum -= g_cg_vals[k];
        }
        g_cg_cols[g_cg_starts[i]] = i;
        g_cg_vals[g_cg_starts[i]] = 1.0 + sum;
    }

    for (uint32_t i = 0; i < CG_N; i++) {
        g_cg_b[i] = (double)(splitmix64_next(&seed) >> 12) * inv2_52;
    }

    free(filled);
    free(ef);
    free(et);
    free(ew);
}

static void cg_spmv(const double *p, double *q) {
    for (uint32_t i = 0; i < CG_N; i++) {
        uint32_t s = g_cg_starts[i];
        uint32_t e = g_cg_starts[i + 1u];
        double sum = 0.0;
        for (uint32_t k = s; k < e; k++) {
            sum += g_cg_vals[k] * p[g_cg_cols[k]];
        }
        q[i] = sum;
    }
}

static double cg_dot(const double *u, const double *v) {
    double sum = 0.0;
    for (uint32_t i = 0; i < CG_N; i++) {
        sum += u[i] * v[i];
    }
    return sum;
}

static uint64_t bench_cg_idiomatic(void) {
    double *x = (double *)calloc(CG_N, sizeof(double));
    double *r = (double *)malloc(CG_N * sizeof(double));
    double *p = (double *)malloc(CG_N * sizeof(double));
    double *q = (double *)malloc(CG_N * sizeof(double));
    for (uint32_t i = 0; i < CG_N; i++) {
        r[i] = g_cg_b[i];
        p[i] = g_cg_b[i];
    }

    double rr = cg_dot(r, r);
    for (uint32_t iter = 0; iter < CG_ITERS; iter++) {
        cg_spmv(p, q);
        double pq = cg_dot(p, q);
        double alpha = rr / pq;
        for (uint32_t i = 0; i < CG_N; i++) {
            x[i] += alpha * p[i];
        }
        for (uint32_t i = 0; i < CG_N; i++) {
            r[i] -= alpha * q[i];
        }
        double next_rr = cg_dot(r, r);
        double beta = next_rr / rr;
        for (uint32_t i = 0; i < CG_N; i++) {
            p[i] = r[i] + beta * p[i];
        }
        rr = next_rr;
    }

    double sum_x = 0.0;
    for (uint32_t i = 0; i < CG_N; i++) sum_x += x[i];
    uint64_t r_chk = (uint64_t)llround(sqrt(rr) * 1000000.0);
    uint64_t s_chk = (uint64_t)llround(fabs(sum_x) * 1000000.0);
    free(x);
    free(r);
    free(p);
    free(q);
    return (r_chk << 32) ^ (s_chk * 2654435761ULL);
}

#ifdef __x86_64__
static inline double cg_hsum256(__m256d v) {
    __m128d lo = _mm256_castpd256_pd128(v);
    __m128d hi = _mm256_extractf128_pd(v, 1);
    __m128d s = _mm_add_pd(lo, hi);
    return _mm_cvtsd_f64(_mm_add_sd(s, _mm_unpackhi_pd(s, s)));
}
#endif

static uint64_t bench_cg_optimized(void) {
    double *restrict x = g_cg_x;
    double *restrict r = g_cg_r;
    double *restrict p = g_cg_p;
    double *restrict q = g_cg_q;
    const uint32_t *restrict starts = g_cg_starts;
    const uint32_t *restrict cols = g_cg_cols;
    const double *restrict vals = g_cg_vals;
    const double *restrict b = g_cg_b;

    double rr = 0.0;
#ifdef __x86_64__
    __m256d vrr = _mm256_setzero_pd();
    __m256d vzero = _mm256_setzero_pd();
    for (uint32_t i = 0; i < CG_N; i += 4u) {
        __m256d vb = _mm256_loadu_pd(b + i);
        _mm256_storeu_pd(x + i, vzero);
        _mm256_storeu_pd(r + i, vb);
        _mm256_storeu_pd(p + i, vb);
        vrr = _mm256_fmadd_pd(vb, vb, vrr);
    }
    rr = cg_hsum256(vrr);
#elif defined(__aarch64__) && defined(__ARM_NEON)
    float64x2_t vrr0 = vdupq_n_f64(0.0);
    float64x2_t vrr1 = vdupq_n_f64(0.0);
    float64x2_t vzero = vdupq_n_f64(0.0);
    for (uint32_t i = 0; i < CG_N; i += 4u) {
        float64x2_t vb0 = vld1q_f64(b + i);
        float64x2_t vb1 = vld1q_f64(b + i + 2u);
        vst1q_f64(x + i, vzero);
        vst1q_f64(x + i + 2u, vzero);
        vst1q_f64(r + i, vb0);
        vst1q_f64(r + i + 2u, vb1);
        vst1q_f64(p + i, vb0);
        vst1q_f64(p + i + 2u, vb1);
        vrr0 = vfmaq_f64(vrr0, vb0, vb0);
        vrr1 = vfmaq_f64(vrr1, vb1, vb1);
    }
    rr = vaddvq_f64(vaddq_f64(vrr0, vrr1));
#else
    double rr0 = 0.0, rr1 = 0.0, rr2 = 0.0, rr3 = 0.0;
    for (uint32_t i = 0; i < CG_N; i += 4u) {
        double b0 = b[i], b1 = b[i + 1u], b2 = b[i + 2u], b3 = b[i + 3u];
        x[i] = 0.0; x[i + 1u] = 0.0; x[i + 2u] = 0.0; x[i + 3u] = 0.0;
        r[i] = b0;  r[i + 1u] = b1;  r[i + 2u] = b2;  r[i + 3u] = b3;
        p[i] = b0;  p[i + 1u] = b1;  p[i + 2u] = b2;  p[i + 3u] = b3;
        rr0 += b0 * b0; rr1 += b1 * b1; rr2 += b2 * b2; rr3 += b3 * b3;
    }
    rr = (rr0 + rr1) + (rr2 + rr3);
#endif

    for (uint32_t iter = 0; iter < CG_ITERS; iter++) {
        // Fused SpMV + dot(p, q)
        double pq0 = 0.0, pq1 = 0.0;
        uint32_t row_start = starts[0];
        for (uint32_t i = 0; i < CG_N; i++) {
            uint32_t k = row_start;
            uint32_t end = starts[i + 1u];
            row_start = end;
            double s0 = 0.0;
            double s1 = 0.0;
            while (k + 1u < end) {
                s0 += vals[k] * p[cols[k]];
                s1 += vals[k + 1u] * p[cols[k + 1u]];
                k += 2u;
            }
            if (k < end) s0 += vals[k] * p[cols[k]];
            double qi = s0 + s1;
            q[i] = qi;
            if ((i & 1u) == 0u) pq0 += p[i] * qi;
            else pq1 += p[i] * qi;
        }
        double alpha = rr / (pq0 + pq1);

        // Fused axpy(x, p, alpha) + axpy(r, q, -alpha) + dot(r, r)
        double next_rr;
#ifdef __x86_64__
        __m256d va = _mm256_set1_pd(alpha);
        __m256d vna = _mm256_set1_pd(-alpha);
        __m256d vnrr0 = _mm256_setzero_pd();
        __m256d vnrr1 = _mm256_setzero_pd();
        for (uint32_t i = 0; i < CG_N; i += 8u) {
            __m256d vx0 = _mm256_loadu_pd(x + i);
            __m256d vp0 = _mm256_loadu_pd(p + i);
            __m256d vr0 = _mm256_loadu_pd(r + i);
            __m256d vq0 = _mm256_loadu_pd(q + i);
            vx0 = _mm256_fmadd_pd(va, vp0, vx0);
            vr0 = _mm256_fmadd_pd(vna, vq0, vr0);
            _mm256_storeu_pd(x + i, vx0);
            _mm256_storeu_pd(r + i, vr0);
            vnrr0 = _mm256_fmadd_pd(vr0, vr0, vnrr0);

            __m256d vx1 = _mm256_loadu_pd(x + i + 4u);
            __m256d vp1 = _mm256_loadu_pd(p + i + 4u);
            __m256d vr1 = _mm256_loadu_pd(r + i + 4u);
            __m256d vq1 = _mm256_loadu_pd(q + i + 4u);
            vx1 = _mm256_fmadd_pd(va, vp1, vx1);
            vr1 = _mm256_fmadd_pd(vna, vq1, vr1);
            _mm256_storeu_pd(x + i + 4u, vx1);
            _mm256_storeu_pd(r + i + 4u, vr1);
            vnrr1 = _mm256_fmadd_pd(vr1, vr1, vnrr1);
        }
        next_rr = cg_hsum256(_mm256_add_pd(vnrr0, vnrr1));
#elif defined(__aarch64__) && defined(__ARM_NEON)
        float64x2_t va = vdupq_n_f64(alpha);
        float64x2_t vnrr0 = vdupq_n_f64(0.0);
        float64x2_t vnrr1 = vdupq_n_f64(0.0);
        float64x2_t vnrr2 = vdupq_n_f64(0.0);
        float64x2_t vnrr3 = vdupq_n_f64(0.0);
        for (uint32_t i = 0; i < CG_N; i += 8u) {
            float64x2_t vx0 = vfmaq_f64(vld1q_f64(x + i), va, vld1q_f64(p + i));
            float64x2_t vr0 = vfmsq_f64(vld1q_f64(r + i), va, vld1q_f64(q + i));
            vst1q_f64(x + i, vx0);
            vst1q_f64(r + i, vr0);
            vnrr0 = vfmaq_f64(vnrr0, vr0, vr0);

            float64x2_t vx1 = vfmaq_f64(vld1q_f64(x + i + 2u), va, vld1q_f64(p + i + 2u));
            float64x2_t vr1 = vfmsq_f64(vld1q_f64(r + i + 2u), va, vld1q_f64(q + i + 2u));
            vst1q_f64(x + i + 2u, vx1);
            vst1q_f64(r + i + 2u, vr1);
            vnrr1 = vfmaq_f64(vnrr1, vr1, vr1);

            float64x2_t vx2 = vfmaq_f64(vld1q_f64(x + i + 4u), va, vld1q_f64(p + i + 4u));
            float64x2_t vr2 = vfmsq_f64(vld1q_f64(r + i + 4u), va, vld1q_f64(q + i + 4u));
            vst1q_f64(x + i + 4u, vx2);
            vst1q_f64(r + i + 4u, vr2);
            vnrr2 = vfmaq_f64(vnrr2, vr2, vr2);

            float64x2_t vx3 = vfmaq_f64(vld1q_f64(x + i + 6u), va, vld1q_f64(p + i + 6u));
            float64x2_t vr3 = vfmsq_f64(vld1q_f64(r + i + 6u), va, vld1q_f64(q + i + 6u));
            vst1q_f64(x + i + 6u, vx3);
            vst1q_f64(r + i + 6u, vr3);
            vnrr3 = vfmaq_f64(vnrr3, vr3, vr3);
        }
        next_rr = vaddvq_f64(vaddq_f64(vaddq_f64(vnrr0, vnrr1), vaddq_f64(vnrr2, vnrr3)));
#else
        double nr0 = 0.0, nr1 = 0.0, nr2 = 0.0, nr3 = 0.0;
        for (uint32_t i = 0; i < CG_N; i += 4u) {
            double r0 = r[i] - alpha * q[i];
            double r1 = r[i + 1u] - alpha * q[i + 1u];
            double r2 = r[i + 2u] - alpha * q[i + 2u];
            double r3 = r[i + 3u] - alpha * q[i + 3u];
            x[i]      += alpha * p[i];
            x[i + 1u] += alpha * p[i + 1u];
            x[i + 2u] += alpha * p[i + 2u];
            x[i + 3u] += alpha * p[i + 3u];
            r[i] = r0; r[i + 1u] = r1; r[i + 2u] = r2; r[i + 3u] = r3;
            nr0 += r0 * r0; nr1 += r1 * r1; nr2 += r2 * r2; nr3 += r3 * r3;
        }
        next_rr = (nr0 + nr1) + (nr2 + nr3);
#endif

        double beta = next_rr / rr;
#ifdef __x86_64__
        __m256d vb = _mm256_set1_pd(beta);
        for (uint32_t i = 0; i < CG_N; i += 8u) {
            __m256d vp0 = _mm256_loadu_pd(p + i);
            __m256d vr0 = _mm256_loadu_pd(r + i);
            _mm256_storeu_pd(p + i, _mm256_fmadd_pd(vb, vp0, vr0));
            __m256d vp1 = _mm256_loadu_pd(p + i + 4u);
            __m256d vr1 = _mm256_loadu_pd(r + i + 4u);
            _mm256_storeu_pd(p + i + 4u, _mm256_fmadd_pd(vb, vp1, vr1));
        }
#elif defined(__aarch64__) && defined(__ARM_NEON)
        float64x2_t vb = vdupq_n_f64(beta);
        for (uint32_t i = 0; i < CG_N; i += 8u) {
            vst1q_f64(p + i, vfmaq_f64(vld1q_f64(r + i), vb, vld1q_f64(p + i)));
            vst1q_f64(p + i + 2u, vfmaq_f64(vld1q_f64(r + i + 2u), vb, vld1q_f64(p + i + 2u)));
            vst1q_f64(p + i + 4u, vfmaq_f64(vld1q_f64(r + i + 4u), vb, vld1q_f64(p + i + 4u)));
            vst1q_f64(p + i + 6u, vfmaq_f64(vld1q_f64(r + i + 6u), vb, vld1q_f64(p + i + 6u)));
        }
#else
        for (uint32_t i = 0; i < CG_N; i += 4u) {
            p[i]      = r[i]      + beta * p[i];
            p[i + 1u] = r[i + 1u] + beta * p[i + 1u];
            p[i + 2u] = r[i + 2u] + beta * p[i + 2u];
            p[i + 3u] = r[i + 3u] + beta * p[i + 3u];
        }
#endif
        rr = next_rr;
    }

    double s0 = 0.0, s1 = 0.0, s2 = 0.0, s3 = 0.0;
    for (uint32_t i = 0; i < CG_N; i += 4u) {
        s0 += x[i]; s1 += x[i + 1u]; s2 += x[i + 2u]; s3 += x[i + 3u];
    }
    double sum_x = (s0 + s1) + (s2 + s3);
    uint64_t r_chk = (uint64_t)llround(sqrt(rr) * 1000000.0);
    uint64_t s_chk = (uint64_t)llround(fabs(sum_x) * 1000000.0);
    return (r_chk << 32) ^ (s_chk * 2654435761ULL);
}

// ============================================================================
// 4. Factor Rho (Factor 2000 deterministic 31-bit odd integers)
// ============================================================================
#define FACTOR_N 2000u

static uint32_t g_factor_nums[FACTOR_N];

static void factor_init(void) {
    uint64_t seed = 0ULL;
    for (uint32_t i = 0; i < FACTOR_N; i++) {
        uint64_t r = splitmix64_next(&seed);
        g_factor_nums[i] = (uint32_t)((r >> 33) | (1ULL << 30) | 1ULL);
    }
}

static uint64_t factor_pow_mod(uint64_t base, uint64_t exp, uint64_t m) {
    uint64_t res = 1ULL;
    base %= m;
    while (exp > 0ULL) {
        if (exp & 1ULL) res = (res * base) % m;
        base = (base * base) % m;
        exp >>= 1;
    }
    return res;
}

static uint64_t factor_gcd_euclid(uint64_t a, uint64_t b) {
    while (b != 0ULL) {
        uint64_t r = a % b;
        a = b;
        b = r;
    }
    return a;
}

static bool factor_is_prime_idiom(uint64_t m) {
    if (m < 2ULL) return false;
    uint64_t d = m - 1ULL;
    uint64_t s = 0ULL;
    while ((d & 1ULL) == 0ULL) {
        d >>= 1;
        s++;
    }
    static const uint64_t bases[3] = {2ULL, 7ULL, 61ULL};
    for (int i = 0; i < 3; i++) {
        uint64_t a = bases[i];
        if (a >= m) continue;
        uint64_t x = factor_pow_mod(a, d, m);
        if (x == 1ULL || x == m - 1ULL) continue;
        bool comp = true;
        for (uint64_t r = 1ULL; r < s; r++) {
            x = (x * x) % m;
            if (x == m - 1ULL) {
                comp = false;
                break;
            }
        }
        if (comp) return false;
    }
    return true;
}

static uint64_t factor_rho_floyd(uint64_t m) {
    for (uint64_t c = 1ULL;; c++) {
        uint64_t x = 2ULL;
        uint64_t y = 2ULL;
        uint64_t d = 1ULL;
        while (d == 1ULL) {
            x = (x * x + c) % m;
            y = (y * y + c) % m;
            y = (y * y + c) % m;
            uint64_t diff = x > y ? (x - y) : (y - x);
            d = factor_gcd_euclid(diff, m);
        }
        if (d != m) return d;
    }
}

static uint64_t bench_factor_rho_idiomatic(void) {
    static const uint64_t small[3] = {3ULL, 5ULL, 7ULL};
    uint64_t total_count = 0;
    uint64_t total_largest = 0;
    uint64_t total_smallest = 0;
    uint64_t total_sum = 0;
    uint64_t stack[64];

    for (uint32_t i = 0; i < FACTOR_N; i++) {
        uint64_t m = (uint64_t)g_factor_nums[i];
        uint64_t f_cnt = 0;
        uint64_t f_min = 0;
        uint64_t f_max = 0;
        for (int j = 0; j < 3; j++) {
            uint64_t p = small[j];
            while (m % p == 0ULL) {
                f_cnt++;
                if (f_min == 0ULL || p < f_min) f_min = p;
                if (p > f_max) f_max = p;
                total_sum += p;
                m /= p;
            }
        }
        int sp = 0;
        if (m > 1ULL) stack[sp++] = m;
        while (sp > 0) {
            uint64_t cur = stack[--sp];
            if (cur == 1ULL) continue;
            if (factor_is_prime_idiom(cur)) {
                f_cnt++;
                if (f_min == 0ULL || cur < f_min) f_min = cur;
                if (cur > f_max) f_max = cur;
                total_sum += cur;
            } else {
                uint64_t d = factor_rho_floyd(cur);
                stack[sp++] = d;
                stack[sp++] = cur / d;
            }
        }
        total_count += f_cnt;
        total_largest += f_max;
        total_smallest += f_min;
    }
    return (total_count << 40)
         ^ (total_largest * 2654435761ULL)
         ^ (total_smallest * 0x9e3779b97f4a7c15ULL)
         ^ total_sum;
}

// --- Optimized: small-prime wheel + 32-bit Montgomery MR + Brent batched-GCD rho ---

static inline uint32_t mont_neg_inv(uint32_t n) {
    uint32_t inv = n;
    inv *= 2u - n * inv;
    inv *= 2u - n * inv;
    inv *= 2u - n * inv;
    inv *= 2u - n * inv;
    return 0u - inv;
}

// Valid for odd n < 2^31 and a, b < n: a*b + u*n < 2^62 + 2^63 < 2^64 (no overflow).
static inline uint32_t mont_mul(uint32_t a, uint32_t b, uint32_t n, uint32_t neg_inv) {
    uint64_t t = (uint64_t)a * (uint64_t)b;
    uint32_t u = (uint32_t)t * neg_inv;
    uint32_t res = (uint32_t)((t + (uint64_t)u * (uint64_t)n) >> 32);
    if (res >= n) res -= n;
    return res;
}

static inline uint32_t gcd_binary32(uint32_t a, uint32_t b) {
    if (a == 0u) return b;
    if (b == 0u) return a;
    int shift = __builtin_ctz(a | b);
    a >>= __builtin_ctz(a);
    do {
        b >>= __builtin_ctz(b);
        if (a > b) { uint32_t t = a; a = b; b = t; }
        b -= a;
    } while (b != 0u);
    return a << shift;
}

static bool factor_is_prime_mont(uint32_t n) {
    if (n < 2u) return false;
    uint32_t neg_inv = mont_neg_inv(n);
    uint32_t r2 = (uint32_t)((0ULL - (uint64_t)n) % (uint64_t)n);
    uint32_t one = mont_mul(1u, r2, n, neg_inv);
    uint32_t minus_one = n - one;

    uint32_t d = n - 1u;
    int s = __builtin_ctz(d);
    d >>= s;

    static const uint32_t bases[3] = {2u, 7u, 61u};
    for (int i = 0; i < 3; i++) {
        uint32_t a = bases[i];
        if (a >= n) continue;
        uint32_t base = mont_mul(a, r2, n, neg_inv);
        uint32_t x = one;
        uint32_t e = d;
        while (e > 0u) {
            if (e & 1u) x = mont_mul(x, base, n, neg_inv);
            base = mont_mul(base, base, n, neg_inv);
            e >>= 1;
        }
        if (x == one || x == minus_one) continue;
        bool comp = true;
        for (int r = 1; r < s; r++) {
            x = mont_mul(x, x, n, neg_inv);
            if (x == minus_one) {
                comp = false;
                break;
            }
        }
        if (comp) return false;
    }
    return true;
}

static uint32_t factor_rho_brent_mont(uint32_t n) {
    uint32_t neg_inv = mont_neg_inv(n);
    uint32_t r2 = (uint32_t)((0ULL - (uint64_t)n) % (uint64_t)n);
    uint32_t one = mont_mul(1u, r2, n, neg_inv);

    for (uint32_t c_raw = 1u;; c_raw++) {
        uint32_t c = mont_mul(c_raw, r2, n, neg_inv);
        uint32_t y = mont_mul(2u, r2, n, neg_inv);
        uint32_t x = y;
        uint32_t ys = y;
        uint32_t q = one;
        uint32_t r = 1u;
        uint32_t g = 1u;
        while (g == 1u) {
            x = y;
            for (uint32_t i = 0; i < r; i++) {
                y = mont_mul(y, y, n, neg_inv) + c;
                if (y >= n) y -= n;
            }
            uint32_t k = 0u;
            while (k < r && g == 1u) {
                ys = y;
                uint32_t lim = r - k;
                if (lim > 64u) lim = 64u;
                for (uint32_t i = 0; i < lim; i++) {
                    y = mont_mul(y, y, n, neg_inv) + c;
                    if (y >= n) y -= n;
                    uint32_t diff = (x > y) ? (x - y) : (y - x);
                    q = mont_mul(q, diff, n, neg_inv);
                }
                g = gcd_binary32(q, n);
                k += lim;
            }
            r <<= 1;
        }
        if (g == n) {
            do {
                ys = mont_mul(ys, ys, n, neg_inv) + c;
                if (ys >= n) ys -= n;
                uint32_t diff = (x > ys) ? (x - ys) : (ys - x);
                g = gcd_binary32(diff, n);
            } while (g == 1u);
        }
        if (g != n) return g;
    }
}

static uint64_t bench_factor_rho_optimized(void) {
    static const uint32_t small[24] = {
        3u, 5u, 7u, 11u, 13u, 17u, 19u, 23u, 29u, 31u, 37u, 41u,
        43u, 47u, 53u, 59u, 61u, 67u, 71u, 73u, 79u, 83u, 89u, 97u
    };
    uint64_t total_count = 0;
    uint64_t total_largest = 0;
    uint64_t total_smallest = 0;
    uint64_t total_sum = 0;
    uint32_t stack[64];

    for (uint32_t i = 0; i < FACTOR_N; i++) {
        uint32_t m = g_factor_nums[i];
        uint64_t f_cnt = 0;
        uint32_t f_min = 0u;
        uint32_t f_max = 0u;
        for (int j = 0; j < 24; j++) {
            uint32_t p = small[j];
            if (p * p > m) break;
            if (m % p == 0u) {
                do {
                    f_cnt++;
                    if (f_min == 0u) f_min = p;
                    if (p > f_max) f_max = p;
                    total_sum += (uint64_t)p;
                    m /= p;
                } while (m % p == 0u);
            }
        }
        int sp = 0;
        if (m > 1u) {
            if (m < 10201u) { // < 101^2, guaranteed prime after trial div up to 97
                f_cnt++;
                if (f_min == 0u || m < f_min) f_min = m;
                if (m > f_max) f_max = m;
                total_sum += (uint64_t)m;
            } else {
                stack[sp++] = m;
            }
        }
        while (sp > 0) {
            uint32_t cur = stack[--sp];
            if (cur == 1u) continue;
            if (cur < 10201u || factor_is_prime_mont(cur)) {
                f_cnt++;
                if (f_min == 0u || cur < f_min) f_min = cur;
                if (cur > f_max) f_max = cur;
                total_sum += (uint64_t)cur;
            } else {
                uint32_t d = factor_rho_brent_mont(cur);
                stack[sp++] = d;
                stack[sp++] = cur / d;
            }
        }
        total_count += f_cnt;
        total_largest += (uint64_t)f_max;
        total_smallest += (uint64_t)f_min;
    }
    return (total_count << 40)
         ^ (total_largest * 2654435761ULL)
         ^ (total_smallest * 0x9e3779b97f4a7c15ULL)
         ^ total_sum;
}

int main(void) {
    havlak_init();
    cg_init();
    factor_init();

    bench_run("richards", "idiomatic", bench_richards_idiomatic, 15000000ULL, 15);
    bench_run("richards", "optimized", bench_richards_optimized, 15000000ULL, 15);
    bench_run("havlak", "idiomatic", bench_havlak_idiomatic, 15000000ULL, 15);
    bench_run("havlak", "optimized", bench_havlak_optimized, 15000000ULL, 15);
    bench_run("conjugate_gradient", "idiomatic", bench_cg_idiomatic, 15000000ULL, 15);
    bench_run("conjugate_gradient", "optimized", bench_cg_optimized, 15000000ULL, 15);
    bench_run("factor_rho", "idiomatic", bench_factor_rho_idiomatic, 15000000ULL, 15);
    bench_run("factor_rho", "optimized", bench_factor_rho_optimized, 15000000ULL, 15);
    return 0;
}
