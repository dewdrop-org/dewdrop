#include "bench_common.h"

// Suite 13: Automata, Suffix Arrays, Regex NFA & 3-SAT
// 1. aho_corasick (500 patterns, 8-letter alphabet, 131072-byte text: classic fail-walk trie vs collapsed complete DFA + 4x scan)
// 2. suffix_array (N=16384 repetitive text + Kasai LCP: 2-pass counting sort vs 1-pass sa-reuse + padded rank + compressed sigma)
// 3. regex_nfa    (4096 x 64-byte log lines, 29-state Thompson NFA: state-set simulation vs 16-bit table-driven bitmask NFA)
// 4. sat_dpll     (32 random 3-SAT instances, 36 vars / 153 clauses, iterative DPLL: clause-scanning UP vs two-watched-literals)

// ============================================================================
// 1. Aho-Corasick Multi-Pattern Matching
// ============================================================================
#define AC_LETTERS 8u
#define AC_PATTERNS 500u
#define AC_MAX_NODES 6144u
#define AC_TEXT_LEN 131072u
#define AC_MAX_PAT_BYTES (AC_PATTERNS * 12u)

static uint32_t g_ac_pat_off[AC_PATTERNS + 1u];
static uint8_t  g_ac_pat_bytes[AC_MAX_PAT_BYTES];
static uint8_t  g_ac_text[AC_TEXT_LEN];

static uint32_t g_ac_next[AC_MAX_NODES * AC_LETTERS];
static uint32_t g_ac_fail[AC_MAX_NODES];
static uint32_t g_ac_queue[AC_MAX_NODES];
static uint32_t g_ac_ending[AC_PATTERNS];
static uint32_t g_ac_outputs[AC_MAX_NODES];
static uint32_t g_ac_visits[AC_MAX_NODES];

static void ac_init(void) {
    uint64_t seed = 0x1122334455667788ULL;
    uint32_t off = 0;
    for (uint32_t p = 0; p < AC_PATTERNS; p++) {
        g_ac_pat_off[p] = off;
        uint32_t len = 4u + (uint32_t)(splitmix64_next(&seed) & 7ULL);
        for (uint32_t i = 0; i < len; i++) {
            g_ac_pat_bytes[off++] = (uint8_t)(splitmix64_next(&seed) & 7ULL);
        }
    }
    g_ac_pat_off[AC_PATTERNS] = off;

    for (uint32_t at = 0; at < AC_TEXT_LEN; at += 8u) {
        uint64_t r = splitmix64_next(&seed);
        for (uint32_t i = 0; i < 8u; i++) {
            g_ac_text[at + i] = (uint8_t)((r >> (8u * i)) & 7ULL);
        }
    }
}

static uint64_t bench_aho_corasick_idiomatic(void) {
    uint32_t *next = (uint32_t *)calloc(AC_MAX_NODES * AC_LETTERS, sizeof(uint32_t));
    uint32_t *fail = (uint32_t *)calloc(AC_MAX_NODES, sizeof(uint32_t));
    uint32_t *queue = (uint32_t *)malloc(AC_MAX_NODES * sizeof(uint32_t));
    uint32_t *ending = (uint32_t *)malloc(AC_PATTERNS * sizeof(uint32_t));
    uint32_t *outputs = (uint32_t *)calloc(AC_MAX_NODES, sizeof(uint32_t));
    uint32_t *visits = (uint32_t *)calloc(AC_MAX_NODES, sizeof(uint32_t));

    uint32_t nodes = 1u;
    for (uint32_t p = 0; p < AC_PATTERNS; p++) {
        uint32_t start = g_ac_pat_off[p];
        uint32_t end = g_ac_pat_off[p + 1u];
        uint32_t node = 0u;
        for (uint32_t i = start; i < end; i++) {
            uint32_t c = g_ac_pat_bytes[i];
            uint32_t slot = node * AC_LETTERS + c;
            if (next[slot] == 0u) {
                next[slot] = nodes++;
            }
            node = next[slot];
        }
        ending[p] = node;
        outputs[node]++;
    }

    uint32_t head = 0u, tail = 0u;
    for (uint32_t c = 0; c < AC_LETTERS; c++) {
        if (next[c] != 0u) {
            fail[next[c]] = 0u;
            queue[tail++] = next[c];
        }
    }
    while (head < tail) {
        uint32_t node = queue[head++];
        outputs[node] += outputs[fail[node]];
        for (uint32_t c = 0; c < AC_LETTERS; c++) {
            uint32_t child = next[node * AC_LETTERS + c];
            if (child != 0u) {
                uint32_t f = fail[node];
                while (f != 0u && next[f * AC_LETTERS + c] == 0u) {
                    f = fail[f];
                }
                fail[child] = next[f * AC_LETTERS + c];
                queue[tail++] = child;
            }
        }
    }

    uint64_t matches = 0ULL;
    uint32_t node = 0u;
    for (uint32_t i = 0; i < AC_TEXT_LEN; i++) {
        uint32_t c = g_ac_text[i];
        while (node != 0u && next[node * AC_LETTERS + c] == 0u) {
            node = fail[node];
        }
        node = next[node * AC_LETTERS + c];
        matches += (uint64_t)outputs[node];
        visits[node]++;
    }

    for (uint32_t i = tail; i > 0u; ) {
        i--;
        uint32_t qn = queue[i];
        visits[fail[qn]] += visits[qn];
    }

    uint64_t chk = 0ULL;
    for (uint32_t p = 0; p < AC_PATTERNS; p++) {
        chk = chk * 31ULL + (uint64_t)visits[ending[p]];
    }

    free(next);
    free(fail);
    free(queue);
    free(ending);
    free(outputs);
    free(visits);
    return chk ^ (matches * 0x9e3779b97f4a7c15ULL);
}

static uint64_t bench_aho_corasick_optimized(void) {
    uint32_t *restrict next = g_ac_next;
    uint32_t *restrict fail = g_ac_fail;
    uint32_t *restrict queue = g_ac_queue;
    uint32_t *restrict ending = g_ac_ending;
    uint32_t *restrict outputs = g_ac_outputs;
    uint32_t *restrict visits = g_ac_visits;

    // Only zero root row initially; zero each newly allocated node on demand
    memset(next, 0, AC_LETTERS * sizeof(uint32_t));
    outputs[0] = 0u;
    uint32_t nodes = 1u;

    for (uint32_t p = 0; p < AC_PATTERNS; p++) {
        uint32_t start = g_ac_pat_off[p];
        uint32_t end = g_ac_pat_off[p + 1u];
        uint32_t node = 0u;
        for (uint32_t i = start; i < end; i++) {
            uint32_t slot = (node << 3) | (uint32_t)g_ac_pat_bytes[i];
            uint32_t child = next[slot];
            if (child == 0u) {
                child = nodes++;
                uint32_t cbase = child << 3;
                next[cbase] = 0u; next[cbase + 1u] = 0u; next[cbase + 2u] = 0u; next[cbase + 3u] = 0u;
                next[cbase + 4u] = 0u; next[cbase + 5u] = 0u; next[cbase + 6u] = 0u; next[cbase + 7u] = 0u;
                outputs[child] = 0u;
                next[slot] = child;
            }
            node = child;
        }
        ending[p] = node;
        outputs[node]++;
    }

    fail[0] = 0u;
    uint32_t head = 0u, tail = 0u;
    for (uint32_t c = 0; c < AC_LETTERS; c++) {
        uint32_t child = next[c];
        if (child != 0u) {
            fail[child] = 0u;
            queue[tail++] = child;
        }
    }
    while (head < tail) {
        uint32_t node = queue[head++];
        uint32_t fn = fail[node];
        outputs[node] += outputs[fn];
        uint32_t nbase = node << 3;
        uint32_t fbase = fn << 3;
        for (uint32_t c = 0; c < AC_LETTERS; c++) {
            uint32_t child = next[nbase + c];
            uint32_t by_fail = next[fbase + c];
            if (child == 0u) {
                next[nbase + c] = by_fail;
            } else {
                fail[child] = by_fail;
                queue[tail++] = child;
            }
        }
    }

    memset(visits, 0, nodes * sizeof(uint32_t));
    uint64_t matches = 0ULL;
    uint32_t node = 0u;
    const uint8_t *restrict text = g_ac_text;
    for (uint32_t i = 0; i < AC_TEXT_LEN; i += 4u) {
        node = next[(node << 3) | (uint32_t)text[i]];
        matches += (uint64_t)outputs[node];
        visits[node]++;

        node = next[(node << 3) | (uint32_t)text[i + 1u]];
        matches += (uint64_t)outputs[node];
        visits[node]++;

        node = next[(node << 3) | (uint32_t)text[i + 2u]];
        matches += (uint64_t)outputs[node];
        visits[node]++;

        node = next[(node << 3) | (uint32_t)text[i + 3u]];
        matches += (uint64_t)outputs[node];
        visits[node]++;
    }

    for (uint32_t i = tail; i > 0u; ) {
        i--;
        uint32_t qn = queue[i];
        visits[fail[qn]] += visits[qn];
    }

    uint64_t chk = 0ULL;
    for (uint32_t p = 0; p < AC_PATTERNS; p++) {
        chk = chk * 31ULL + (uint64_t)visits[ending[p]];
    }
    return chk ^ (matches * 0x9e3779b97f4a7c15ULL);
}

// ============================================================================
// 2. Suffix Array Construction (Prefix Doubling) + Kasai LCP
// ============================================================================
#define SA_N 16384u

static uint8_t  g_sa_text[SA_N];
static uint32_t g_sa_sa[SA_N];
static uint32_t g_sa_order[SA_N];
static uint32_t g_sa_rank_a[SA_N * 2u];
static uint32_t g_sa_rank_b[SA_N * 2u];
static uint32_t g_sa_count[SA_N + 1u];

static void sa_init(void) {
    uint64_t state = 0x2233445566778899ULL;
    uint32_t at = 0u;
    while (at < SA_N) {
        uint64_t r = splitmix64_next(&state);
        if (at < 64u || (r & 3ULL) == 0ULL) {
            g_sa_text[at++] = (uint8_t)('a' + ((r >> 2) & 3ULL));
        } else {
            uint32_t count = 8u + (uint32_t)((r >> 4) % 56ULL);
            uint32_t from = (uint32_t)((r >> 32) % (uint64_t)at);
            for (uint32_t i = 0; i < count && at < SA_N; i++) {
                g_sa_text[at++] = g_sa_text[from + i];
            }
        }
    }
}

static uint64_t sa_kasai_checksum(const uint8_t *restrict text, const uint32_t *restrict sa, uint32_t *restrict inv) {
    for (uint32_t r = 0; r < SA_N; r++) {
        inv[sa[r]] = r;
    }
    uint64_t lcp_sum = 0ULL;
    uint64_t lcp_max = 0ULL;
    uint32_t h = 0u;
    for (uint32_t i = 0; i < SA_N; i++) {
        uint32_t r = inv[i];
        if (r == 0u) {
            h = 0u;
            continue;
        }
        uint32_t j = sa[r - 1u];
        while (i + h < SA_N && j + h < SA_N && text[i + h] == text[j + h]) {
            h++;
        }
        lcp_sum += (uint64_t)h;
        if ((uint64_t)h > lcp_max) lcp_max = (uint64_t)h;
        if (h > 0u) h--;
    }
    uint64_t fnv = 0xcbf29ce484222325ULL;
    for (uint32_t r = 0; r < SA_N; r++) {
        fnv = (fnv ^ (uint64_t)sa[r]) * 0x100000001b3ULL;
    }
    return fnv ^ (lcp_sum * 0x9e3779b97f4a7c15ULL) ^ (lcp_max << 32);
}

static uint64_t bench_suffix_array_idiomatic(void) {
    uint32_t *sa = (uint32_t *)malloc(SA_N * sizeof(uint32_t));
    uint32_t *order = (uint32_t *)malloc(SA_N * sizeof(uint32_t));
    uint32_t *rank = (uint32_t *)malloc(SA_N * sizeof(uint32_t));
    uint32_t *next_rank = (uint32_t *)malloc(SA_N * sizeof(uint32_t));
    uint32_t *count = (uint32_t *)malloc((SA_N + 1u) * sizeof(uint32_t));

    for (uint32_t i = 0; i < SA_N; i++) {
        sa[i] = i;
        rank[i] = (uint32_t)g_sa_text[i];
    }
    uint32_t classes = 256u;
    for (uint32_t k = 1u; k < SA_N; k <<= 1) {
        // Pass 1: counting sort by second key rank[i + k]
        memset(count, 0, classes * sizeof(uint32_t));
        for (uint32_t i = 0; i < SA_N; i++) {
            uint32_t key2 = (i + k < SA_N) ? rank[i + k] : 0u;
            count[key2]++;
        }
        for (uint32_t c = 1u; c < classes; c++) count[c] += count[c - 1u];
        for (uint32_t i = SA_N; i > 0u; ) {
            i--;
            uint32_t key2 = (i + k < SA_N) ? rank[i + k] : 0u;
            order[--count[key2]] = i;
        }

        // Pass 2: counting sort order[] by first key rank[i]
        memset(count, 0, classes * sizeof(uint32_t));
        for (uint32_t i = 0; i < SA_N; i++) {
            count[rank[order[i]]]++;
        }
        for (uint32_t c = 1u; c < classes; c++) count[c] += count[c - 1u];
        for (uint32_t j = SA_N; j > 0u; ) {
            j--;
            uint32_t idx = order[j];
            sa[--count[rank[idx]]] = idx;
        }

        // Re-rank
        next_rank[sa[0]] = 1u;
        uint32_t rnum = 1u;
        for (uint32_t j = 1u; j < SA_N; j++) {
            uint32_t a = sa[j - 1u];
            uint32_t b = sa[j];
            uint32_t a2 = (a + k < SA_N) ? rank[a + k] : 0u;
            uint32_t b2 = (b + k < SA_N) ? rank[b + k] : 0u;
            if (rank[a] != rank[b] || a2 != b2) rnum++;
            next_rank[b] = rnum;
        }
        memcpy(rank, next_rank, SA_N * sizeof(uint32_t));
        classes = rnum + 1u;
        if (rnum == SA_N) break;
    }

    uint64_t chk = sa_kasai_checksum(g_sa_text, sa, rank);
    free(sa);
    free(order);
    free(rank);
    free(next_rank);
    free(count);
    return chk;
}

static uint64_t bench_suffix_array_optimized(void) {
    uint32_t *restrict sa = g_sa_sa;
    uint32_t *restrict order = g_sa_order;
    uint32_t *restrict rank = g_sa_rank_a;
    uint32_t *restrict next_rank = g_sa_rank_b;
    uint32_t *restrict count = g_sa_count;
    const uint8_t *restrict text = g_sa_text;

    // Zero upper padding halves so rank[i + k] is always branchless
    memset(rank + SA_N, 0, SA_N * sizeof(uint32_t));
    memset(next_rank + SA_N, 0, SA_N * sizeof(uint32_t));

    // Initial counting sort over 256 bytes + compress initial classes
    memset(count, 0, 256u * sizeof(uint32_t));
    for (uint32_t i = 0; i < SA_N; i++) count[text[i]]++;
    for (uint32_t c = 1u; c < 256u; c++) count[c] += count[c - 1u];
    for (uint32_t i = SA_N; i > 0u; ) {
        i--;
        sa[--count[text[i]]] = i;
    }
    uint32_t rnum = 1u;
    rank[sa[0]] = 1u;
    uint8_t prev_ch = text[sa[0]];
    for (uint32_t j = 1u; j < SA_N; j++) {
        uint32_t idx = sa[j];
        uint8_t ch = text[idx];
        if (ch != prev_ch) {
            rnum++;
            prev_ch = ch;
        }
        rank[idx] = rnum;
    }

    for (uint32_t k = 1u; k < SA_N && rnum < SA_N; k <<= 1) {
        // Order by second key directly from previous sa[] (zero counting sort pass!)
        uint32_t m = 0u;
        for (uint32_t i = SA_N - k; i < SA_N; i++) order[m++] = i;
        for (uint32_t j = 0; j < SA_N; j++) {
            uint32_t s = sa[j];
            if (s >= k) order[m++] = s - k;
        }

        // Single counting sort by first key rank[order[j]]
        uint32_t classes = rnum + 1u;
        memset(count, 0, classes * sizeof(uint32_t));
        for (uint32_t i = 0; i < SA_N; i++) count[rank[i]]++;
        for (uint32_t c = 1u; c < classes; c++) count[c] += count[c - 1u];
        for (uint32_t j = SA_N; j > 0u; ) {
            j--;
            uint32_t idx = order[j];
            sa[--count[rank[idx]]] = idx;
        }

        // Branchless re-rank using zero-padded rank[] + cached prev pair
        uint32_t p0 = sa[0];
        uint32_t prev1 = rank[p0];
        uint32_t prev2 = rank[p0 + k];
        rnum = 1u;
        next_rank[p0] = 1u;
        for (uint32_t j = 1u; j < SA_N; j++) {
            uint32_t idx = sa[j];
            uint32_t cur1 = rank[idx];
            uint32_t cur2 = rank[idx + k];
            if (cur1 != prev1 || cur2 != prev2) {
                rnum++;
                prev1 = cur1;
                prev2 = cur2;
            }
            next_rank[idx] = rnum;
        }
        uint32_t *tmp = rank;
        rank = next_rank;
        next_rank = tmp;
    }

    return sa_kasai_checksum(text, sa, order);
}

// ============================================================================
// 3. Regex NFA Matching (Thompson NFA vs 16-bit Table-Driven Bitmask NFA)
// ============================================================================
#define REGEX_LINES 4096u
#define REGEX_LINE_LEN 64u
#define REGEX_STATES 29u

enum { RX_RANGE = 0, RX_SPLIT = 1, RX_JUMP = 2, RX_MATCH = 3 };

typedef struct {
    uint32_t op;
    uint32_t a;
    uint32_t b;
} RxInst;

// .*(err|warn)[0-9]+:[a-z]+(dx|vk)[0-9a-f]+
static const RxInst g_rx_prog[REGEX_STATES] = {
    {RX_SPLIT, 1u, 3u}, {RX_RANGE, 0u, 255u}, {RX_JUMP, 0u, 0u},
    {RX_SPLIT, 4u, 8u}, {RX_RANGE, 'e', 'e'}, {RX_RANGE, 'r', 'r'}, {RX_RANGE, 'r', 'r'}, {RX_JUMP, 12u, 0u},
    {RX_RANGE, 'w', 'w'}, {RX_RANGE, 'a', 'a'}, {RX_RANGE, 'r', 'r'}, {RX_RANGE, 'n', 'n'},
    {RX_RANGE, '0', '9'}, {RX_SPLIT, 12u, 14u},
    {RX_RANGE, ':', ':'},
    {RX_RANGE, 'a', 'z'}, {RX_SPLIT, 15u, 17u},
    {RX_SPLIT, 18u, 21u}, {RX_RANGE, 'd', 'd'}, {RX_RANGE, 'x', 'x'}, {RX_JUMP, 23u, 0u},
    {RX_RANGE, 'v', 'v'}, {RX_RANGE, 'k', 'k'},
    {RX_SPLIT, 24u, 26u}, {RX_RANGE, '0', '9'}, {RX_JUMP, 27u, 0u}, {RX_RANGE, 'a', 'f'}, {RX_SPLIT, 23u, 28u},
    {RX_MATCH, 0u, 0u},
};

static uint8_t g_rx_lines[REGEX_LINES * REGEX_LINE_LEN];
static uint32_t g_rx_char_mask[256];
static uint32_t g_rx_trans_lo[256];
static uint32_t g_rx_trans_hi[256];

static void regex_init(void) {
    static const char *entries[8] = {
        "err42:shddx3f", "warn7:qvk0a", "err:shddx3f", "note42:shddx3f",
        "warn13_shddx3f", "err5:shdgl3f", "warn99:vk", "err1:abvkf",
    };
    static const uint32_t entry_lens[8] = { 13u, 11u, 11u, 14u, 14u, 12u, 9u, 10u };

    uint64_t state = 0x33445566778899aaULL;
    for (uint32_t n = 0; n < REGEX_LINES; n++) {
        uint64_t r = splitmix64_next(&state);
        uint8_t *line = g_rx_lines + n * REGEX_LINE_LEN;
        for (uint32_t i = 0; i < REGEX_LINE_LEN; i++) {
            line[i] = (uint8_t)('a' + (uint32_t)((r + (uint64_t)(7u * i)) % 26ULL));
        }
        uint32_t ei = (uint32_t)((r >> 8) & 7ULL);
        uint32_t at = (uint32_t)((r >> 16) % 32ULL);
        uint32_t elen = entry_lens[ei];
        const char *entry = entries[ei];
        for (uint32_t i = 0; i < elen; i++) {
            line[at + i] = (uint8_t)entry[i];
        }
    }
}

static void rx_add_state(uint32_t *set, uint32_t *count, uint32_t *seen, uint32_t gen, uint32_t start) {
    uint32_t stk[16];
    uint32_t sp = 0u;
    stk[sp++] = start;
    while (sp > 0u) {
        uint32_t s = stk[--sp];
        RxInst inst = g_rx_prog[s];
        if (inst.op == RX_SPLIT) {
            stk[sp++] = inst.b;
            stk[sp++] = inst.a;
        } else if (inst.op == RX_JUMP) {
            stk[sp++] = inst.a;
        } else {
            if (seen[s] != gen) {
                seen[s] = gen;
                set[(*count)++] = s;
            }
        }
    }
}

static uint64_t bench_regex_nfa_idiomatic(void) {
    uint32_t cur[REGEX_STATES];
    uint32_t nxt[REGEX_STATES];
    uint32_t seen[REGEX_STATES];
    memset(seen, 0, sizeof(seen));
    uint32_t gen = 1u;

    uint64_t matched = 0ULL;
    uint64_t sum = 0ULL;
    for (uint32_t n = 0; n < REGEX_LINES; n++) {
        const uint8_t *line = g_rx_lines + n * REGEX_LINE_LEN;
        uint32_t count = 0u;
        gen++;
        rx_add_state(cur, &count, seen, gen, 0u);
        bool is_match = false;
        for (uint32_t i = 0; i < REGEX_LINE_LEN; i++) {
            uint32_t ch = (uint32_t)line[i];
            uint32_t nxt_count = 0u;
            gen++;
            for (uint32_t k = 0; k < count; k++) {
                uint32_t s = cur[k];
                RxInst inst = g_rx_prog[s];
                if (inst.op == RX_MATCH) {
                    is_match = true;
                    break;
                }
                if (ch >= inst.a && ch <= inst.b) {
                    rx_add_state(nxt, &nxt_count, seen, gen, s + 1u);
                }
            }
            if (is_match) break;
            for (uint32_t k = 0; k < nxt_count; k++) cur[k] = nxt[k];
            count = nxt_count;
        }
        if (!is_match) {
            for (uint32_t k = 0; k < count; k++) {
                if (g_rx_prog[cur[k]].op == RX_MATCH) {
                    is_match = true;
                    break;
                }
            }
        }
        if (is_match) {
            matched++;
            sum += (uint64_t)n;
        }
    }
    return (matched << 32) ^ sum;
}

static uint32_t rx_eps_mask_compact(uint32_t start, const int32_t *state_to_bit) {
    uint32_t stk[16];
    uint32_t sp = 0u;
    uint32_t mask = 0u;
    stk[sp++] = start;
    while (sp > 0u) {
        uint32_t s = stk[--sp];
        RxInst inst = g_rx_prog[s];
        if (inst.op == RX_SPLIT) {
            stk[sp++] = inst.b;
            stk[sp++] = inst.a;
        } else if (inst.op == RX_JUMP) {
            stk[sp++] = inst.a;
        } else {
            int32_t b = state_to_bit[s];
            if (b >= 0) mask |= (1u << (uint32_t)b);
        }
    }
    return mask;
}

static uint64_t bench_regex_nfa_optimized(void) {
    // Compile the 29-state Thompson NFA into a 16-bit active-state bitmask + 2x256 transition tables
    // (state 1 is the universal '.*' loop; its epsilon closure init_mask is always active).
    int32_t state_to_bit[REGEX_STATES];
    uint32_t bit_to_state[17];
    uint32_t nbits = 0u;
    uint32_t match_bit_idx = 16u;
    for (uint32_t s = 0; s < REGEX_STATES; s++) state_to_bit[s] = -1;
    for (uint32_t s = 0; s < REGEX_STATES; s++) {
        if (g_rx_prog[s].op == RX_RANGE && s != 1u) {
            state_to_bit[s] = (int32_t)nbits;
            bit_to_state[nbits] = s;
            nbits++;
        } else if (g_rx_prog[s].op == RX_MATCH) {
            state_to_bit[s] = (int32_t)match_bit_idx;
        }
    }

    uint32_t init_mask = rx_eps_mask_compact(0u, state_to_bit);
    uint32_t match_bit = 1u << match_bit_idx;
    uint32_t step_mask[16];
    for (uint32_t k = 0; k < 16u; k++) {
        step_mask[k] = rx_eps_mask_compact(bit_to_state[k] + 1u, state_to_bit);
    }

    for (uint32_t ch = 0; ch < 256u; ch++) {
        uint32_t cm = 0u;
        for (uint32_t k = 0; k < 16u; k++) {
            RxInst inst = g_rx_prog[bit_to_state[k]];
            if (ch >= inst.a && ch <= inst.b) cm |= (1u << k);
        }
        g_rx_char_mask[ch] = cm;
    }

    g_rx_trans_lo[0] = 0u;
    g_rx_trans_hi[0] = 0u;
    for (uint32_t m = 1u; m < 256u; m++) {
        uint32_t lsb = (uint32_t)__builtin_ctz(m);
        uint32_t prev = m & (m - 1u);
        g_rx_trans_lo[m] = g_rx_trans_lo[prev] | step_mask[lsb];
        g_rx_trans_hi[m] = g_rx_trans_hi[prev] | step_mask[8u + lsb];
    }

    const uint32_t *restrict cmask = g_rx_char_mask;
    const uint32_t *restrict tlo = g_rx_trans_lo;
    const uint32_t *restrict thi = g_rx_trans_hi;

    uint64_t matched = 0ULL;
    uint64_t sum = 0ULL;
    for (uint32_t n = 0; n < REGEX_LINES; n++) {
        const uint8_t *restrict line = g_rx_lines + n * REGEX_LINE_LEN;
        uint32_t st = init_mask;
        for (uint32_t i = 0; i < REGEX_LINE_LEN; i += 4u) {
            uint32_t m0 = st & cmask[line[i]];
            st = (st & match_bit) | init_mask | tlo[m0 & 255u] | thi[m0 >> 8];
            uint32_t m1 = st & cmask[line[i + 1u]];
            st = (st & match_bit) | init_mask | tlo[m1 & 255u] | thi[m1 >> 8];
            uint32_t m2 = st & cmask[line[i + 2u]];
            st = (st & match_bit) | init_mask | tlo[m2 & 255u] | thi[m2 >> 8];
            uint32_t m3 = st & cmask[line[i + 3u]];
            st = (st & match_bit) | init_mask | tlo[m3 & 255u] | thi[m3 >> 8];
        }
        if ((st & match_bit) != 0u) {
            matched++;
            sum += (uint64_t)n;
        }
    }
    return (matched << 32) ^ sum;
}

// ============================================================================
// 4. Random 3-SAT DPLL Solver (36 vars, 153 clauses, 32 instances)
// ============================================================================
#define SAT_VARS 36u
#define SAT_LITS (SAT_VARS * 2u)
#define SAT_CLAUSES 153u
#define SAT_INSTANCES 32u

static uint32_t g_sat_clauses[SAT_INSTANCES * SAT_CLAUSES * 3u];
static uint32_t g_sat_work_clauses[SAT_CLAUSES * 3u];
static uint32_t g_sat_watch_buf[SAT_LITS * SAT_CLAUSES];
static uint32_t g_sat_watch_len[SAT_LITS];

static void sat_init(void) {
    uint64_t state = 0x445566778899aabbULL;
    for (uint32_t inst = 0; inst < SAT_INSTANCES; inst++) {
        uint32_t *base = g_sat_clauses + inst * SAT_CLAUSES * 3u;
        for (uint32_t c = 0; c < SAT_CLAUSES; c++) {
            uint32_t *cl = base + c * 3u;
            for (uint32_t k = 0; k < 3u; k++) {
                uint64_t r;
                uint32_t v;
                while (1) {
                    r = splitmix64_next(&state);
                    v = (uint32_t)(r % (uint64_t)SAT_VARS);
                    bool dup = false;
                    for (uint32_t j = 0; j < k; j++) {
                        if ((cl[j] >> 1) == v) { dup = true; break; }
                    }
                    if (!dup) break;
                }
                cl[k] = (v << 1) | (uint32_t)(r >> 63);
            }
        }
    }
}

static bool sat_idiom_propagate(
    const uint32_t *clauses,
    uint32_t *lit_val,
    uint32_t *trail,
    uint32_t *assigned
) {
    bool changed = true;
    while (changed) {
        changed = false;
        for (uint32_t c = 0; c < SAT_CLAUSES; c++) {
            uint32_t l0 = clauses[c * 3u];
            uint32_t l1 = clauses[c * 3u + 1u];
            uint32_t l2 = clauses[c * 3u + 2u];
            uint32_t v0 = lit_val[l0];
            uint32_t v1 = lit_val[l1];
            uint32_t v2 = lit_val[l2];
            if (v0 == 1u || v1 == 1u || v2 == 1u) continue;
            uint32_t free_cnt = 0u;
            uint32_t unit_lit = 0u;
            if (v0 == 0u) { free_cnt++; unit_lit = l0; }
            if (v1 == 0u) { free_cnt++; unit_lit = l1; }
            if (v2 == 0u) { free_cnt++; unit_lit = l2; }
            if (free_cnt == 0u) return false;
            if (free_cnt == 1u) {
                lit_val[unit_lit] = 1u;
                lit_val[unit_lit ^ 1u] = 2u;
                trail[(*assigned)++] = unit_lit;
                changed = true;
            }
        }
    }
    return true;
}

static uint64_t bench_sat_dpll_idiomatic(void) {
    uint32_t lit_val[SAT_LITS];
    uint32_t trail[SAT_VARS];
    uint32_t dec_var[SAT_VARS];
    uint32_t dec_branch[SAT_VARS];
    uint32_t dec_mark[SAT_VARS];

    uint64_t sat_count = 0ULL;
    uint64_t decisions = 0ULL;
    uint64_t sat_hash = 0ULL;

    for (uint32_t inst = 0; inst < SAT_INSTANCES; inst++) {
        const uint32_t *clauses = g_sat_clauses + inst * SAT_CLAUSES * 3u;
        memset(lit_val, 0, sizeof(lit_val));
        uint32_t assigned = 0u;
        uint32_t depth = 0u;
        bool is_sat = false;

        while (1) {
            if (sat_idiom_propagate(clauses, lit_val, trail, &assigned)) {
                uint32_t v = 0u;
                while (v < SAT_VARS && lit_val[v << 1] != 0u) v++;
                if (v == SAT_VARS) {
                    is_sat = true;
                    break;
                }
                decisions++;
                dec_var[depth] = v;
                dec_branch[depth] = 0u;
                dec_mark[depth] = assigned;
                depth++;
                uint32_t lit = v << 1;
                lit_val[lit] = 1u;
                lit_val[lit ^ 1u] = 2u;
                trail[assigned++] = lit;
            } else {
                bool ok = false;
                while (depth > 0u) {
                    depth--;
                    uint32_t mark = dec_mark[depth];
                    while (assigned > mark) {
                        uint32_t u = trail[--assigned];
                        lit_val[u] = 0u;
                        lit_val[u ^ 1u] = 0u;
                    }
                    if (dec_branch[depth] == 0u) {
                        uint32_t v = dec_var[depth];
                        dec_branch[depth] = 1u;
                        depth++;
                        uint32_t lit = (v << 1) | 1u;
                        lit_val[lit] = 1u;
                        lit_val[lit ^ 1u] = 2u;
                        trail[assigned++] = lit;
                        ok = true;
                        break;
                    }
                }
                if (!ok) break;
            }
        }

        if (is_sat) {
            sat_count++;
            sat_hash = sat_hash * 31ULL + (uint64_t)(inst + 1u);
        }
    }
    return (sat_count << 48) ^ (decisions * 2654435761ULL) ^ sat_hash;
}

static bool sat_opt_propagate(
    uint32_t *restrict clauses,
    uint32_t *restrict watch_buf,
    uint32_t *restrict watch_len,
    uint32_t *restrict lit_val,
    uint32_t *restrict trail,
    uint32_t *restrict assigned,
    uint32_t *restrict propagated
) {
    while (*propagated < *assigned) {
        uint32_t falsified = trail[(*propagated)++] ^ 1u;
        uint32_t *wl = watch_buf + falsified * SAT_CLAUSES;
        uint32_t cnt = watch_len[falsified];
        uint32_t kept = 0u;
        for (uint32_t i = 0; i < cnt; i++) {
            uint32_t c = wl[i];
            uint32_t *cl = clauses + c * 3u;
            if (cl[0] == falsified) {
                cl[0] = cl[1];
                cl[1] = falsified;
            }
            uint32_t l0 = cl[0];
            uint32_t v0 = lit_val[l0];
            if (v0 == 1u) {
                wl[kept++] = c;
            } else {
                uint32_t l2 = cl[2];
                if (lit_val[l2] <= 1u) {
                    cl[1] = l2;
                    cl[2] = falsified;
                    watch_buf[l2 * SAT_CLAUSES + watch_len[l2]++] = c;
                } else if (v0 == 0u) {
                    wl[kept++] = c;
                    lit_val[l0] = 1u;
                    lit_val[l0 ^ 1u] = 2u;
                    trail[(*assigned)++] = l0;
                } else {
                    while (i < cnt) wl[kept++] = wl[i++];
                    watch_len[falsified] = kept;
                    return false;
                }
            }
        }
        watch_len[falsified] = kept;
    }
    return true;
}

static uint64_t bench_sat_dpll_optimized(void) {
    uint32_t *restrict clauses = g_sat_work_clauses;
    uint32_t *restrict watch_buf = g_sat_watch_buf;
    uint32_t *restrict watch_len = g_sat_watch_len;
    uint32_t lit_val[SAT_LITS];
    uint32_t trail[SAT_VARS];
    uint32_t dec_var[SAT_VARS];
    uint32_t dec_branch[SAT_VARS];
    uint32_t dec_mark[SAT_VARS];

    uint64_t sat_count = 0ULL;
    uint64_t decisions = 0ULL;
    uint64_t sat_hash = 0ULL;

    for (uint32_t inst = 0; inst < SAT_INSTANCES; inst++) {
        memcpy(clauses, g_sat_clauses + inst * SAT_CLAUSES * 3u, SAT_CLAUSES * 3u * sizeof(uint32_t));
        memset(watch_len, 0, SAT_LITS * sizeof(uint32_t));
        for (uint32_t c = 0; c < SAT_CLAUSES; c++) {
            uint32_t l0 = clauses[c * 3u];
            uint32_t l1 = clauses[c * 3u + 1u];
            watch_buf[l0 * SAT_CLAUSES + watch_len[l0]++] = c;
            watch_buf[l1 * SAT_CLAUSES + watch_len[l1]++] = c;
        }
        memset(lit_val, 0, sizeof(lit_val));
        uint32_t assigned = 0u;
        uint32_t propagated = 0u;
        uint32_t depth = 0u;
        bool is_sat = false;

        while (1) {
            if (sat_opt_propagate(clauses, watch_buf, watch_len, lit_val, trail, &assigned, &propagated)) {
                uint32_t v = (depth == 0u) ? 0u : (dec_var[depth - 1u] + 1u);
                while (v < SAT_VARS && lit_val[v << 1] != 0u) v++;
                if (v == SAT_VARS) {
                    is_sat = true;
                    break;
                }
                decisions++;
                dec_var[depth] = v;
                dec_branch[depth] = 0u;
                dec_mark[depth] = assigned;
                depth++;
                uint32_t lit = v << 1;
                lit_val[lit] = 1u;
                lit_val[lit ^ 1u] = 2u;
                trail[assigned++] = lit;
            } else {
                bool ok = false;
                while (depth > 0u) {
                    depth--;
                    uint32_t mark = dec_mark[depth];
                    while (assigned > mark) {
                        uint32_t u = trail[--assigned];
                        lit_val[u] = 0u;
                        lit_val[u ^ 1u] = 0u;
                    }
                    propagated = mark;
                    if (dec_branch[depth] == 0u) {
                        uint32_t v = dec_var[depth];
                        dec_branch[depth] = 1u;
                        depth++;
                        uint32_t lit = (v << 1) | 1u;
                        lit_val[lit] = 1u;
                        lit_val[lit ^ 1u] = 2u;
                        trail[assigned++] = lit;
                        ok = true;
                        break;
                    }
                }
                if (!ok) break;
            }
        }

        if (is_sat) {
            sat_count++;
            sat_hash = sat_hash * 31ULL + (uint64_t)(inst + 1u);
        }
    }
    return (sat_count << 48) ^ (decisions * 2654435761ULL) ^ sat_hash;
}

int main(void) {
    ac_init();
    sa_init();
    regex_init();
    sat_init();

    bench_run("aho_corasick", "idiomatic", bench_aho_corasick_idiomatic, 15000000ULL, 15);
    bench_run("aho_corasick", "optimized", bench_aho_corasick_optimized, 15000000ULL, 15);
    bench_run("suffix_array", "idiomatic", bench_suffix_array_idiomatic, 15000000ULL, 15);
    bench_run("suffix_array", "optimized", bench_suffix_array_optimized, 15000000ULL, 15);
    bench_run("regex_nfa", "idiomatic", bench_regex_nfa_idiomatic, 15000000ULL, 15);
    bench_run("regex_nfa", "optimized", bench_regex_nfa_optimized, 15000000ULL, 15);
    bench_run("sat_dpll", "idiomatic", bench_sat_dpll_idiomatic, 15000000ULL, 15);
    bench_run("sat_dpll", "optimized", bench_sat_dpll_optimized, 15000000ULL, 15);
    return 0;
}
