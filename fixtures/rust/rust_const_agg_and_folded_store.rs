// Regression test for:
// 1. Cross-segment folded indexed OP_MEM_STORE preserving static VGP live ranges
//    (havlak `last[number[u] as usize] = numbered - 1` AArch64 register clobber).
// 2. `const` aggregate array indexing inside hot loops doing zero `rust_rt_alloc`
//    heap allocations, while `&CONST_ARR` still promotes to `'static`.
// 3. `OP_REBRAND` emission & GP home remapping across x86-64/AArch64/RV64
//    (non-constant `usize::saturating_sub`/`saturating_add`/`isize::saturating_sub`).

#[derive(Copy, Clone)]
struct Entry {
    op: u32,
    a: u32,
    b: u32,
}

const TABLE: [Entry; 16] = [
    Entry { op: 1, a: 3, b: 7 },
    Entry { op: 2, a: 5, b: 11 },
    Entry { op: 3, a: 13, b: 17 },
    Entry { op: 1, a: 19, b: 23 },
    Entry { op: 2, a: 29, b: 31 },
    Entry { op: 3, a: 37, b: 41 },
    Entry { op: 1, a: 43, b: 47 },
    Entry { op: 2, a: 53, b: 59 },
    Entry { op: 3, a: 61, b: 67 },
    Entry { op: 1, a: 71, b: 73 },
    Entry { op: 2, a: 79, b: 83 },
    Entry { op: 3, a: 89, b: 97 },
    Entry { op: 1, a: 101, b: 103 },
    Entry { op: 2, a: 107, b: 109 },
    Entry { op: 3, a: 113, b: 127 },
    Entry { op: 0, a: 131, b: 137 },
];

#[inline(never)]
fn sum_const_table_hot(iters: usize) -> u64 {
    let mut acc = 0u64;
    for i in 0..iters {
        let e = TABLE[i & 15];
        acc = acc.wrapping_add((e.op as u64) * (e.a as u64) + (e.b as u64));
    }
    acc
}

#[inline(never)]
fn static_const_ref() -> &'static [Entry; 16] {
    &TABLE
}

// Reproduces the high-register-pressure DFS loop with bounds-checked
// `last[number[u] as usize] = numbered - 1` where `number[u]` (i32 -> sxtw)
// crosses the bounds-check branch into the folded indexed store.
#[inline(never)]
fn dfs_folded_store_check(n: usize) -> u64 {
    let mut number = vec![-1i32; n];
    let mut order = vec![0usize; n];
    let mut last = vec![0usize; n];
    let mut stk_node = vec![0usize; n];
    let mut stk_idx = vec![0usize; n];
    let mut extra0 = vec![1usize; n];
    let mut extra1 = vec![2usize; n];
    let mut extra2 = vec![3usize; n];

    number[0] = 0;
    order[0] = 0;
    let mut numbered = 1usize;
    stk_node[0] = 0;
    stk_idx[0] = 0;
    let mut sp = 1usize;
    let mut mix = 0u64;

    while sp > 0 {
        let u = stk_node[sp - 1];
        let ei = stk_idx[sp - 1];
        let deg = if u * 2 + 1 < n { 2usize } else if u * 2 + 1 == n { 1usize } else { 0usize };
        if ei < deg {
            stk_idx[sp - 1] = ei + 1;
            let nxt = u * 2 + 1 + ei;
            if nxt < n && number[nxt] < 0 {
                let here = numbered;
                numbered += 1;
                number[nxt] = here as i32;
                order[here] = nxt;
                stk_node[sp] = nxt;
                stk_idx[sp] = 0;
                extra0[here] = u;
                extra1[here] = nxt;
                extra2[here] = sp;
                sp += 1;
            }
        } else {
            last[number[u] as usize] = numbered - 1;
            mix = mix.wrapping_add((extra0[u] + extra1[u] + extra2[u]) as u64);
            sp -= 1;
        }
    }

    let mut chk = mix;
    for i in 0..n {
        chk = chk.wrapping_mul(31).wrapping_add(last[i] as u64).wrapping_add(order[i] as u64);
    }
    chk
}

#[inline(never)]
fn usize_sat_ops(x: usize, y: usize) -> (usize, usize) {
    (x.saturating_sub(y), x.saturating_add(y))
}

#[inline(never)]
fn isize_sat_sub(a: isize, b: isize) -> isize {
    a.saturating_sub(b)
}

fn main() {
    let hot = sum_const_table_hot(100_000);
    let r = static_const_ref();
    let mut exp_one = 0u64;
    for i in 0..16 {
        exp_one += (r[i].op as u64) * (r[i].a as u64) + (r[i].b as u64);
    }
    assert!(hot == exp_one * (100_000 / 16));
    assert!(r[0].op == 1 && r[15].b == 137);

    let (s0, a0) = usize_sat_ops(0, 1);
    let (s1, a1) = usize_sat_ops(1, 1);
    let (s2, a2) = usize_sat_ops(2, 1);
    let (s3, a3) = usize_sat_ops(usize::MAX, 5);
    assert!(s0 == 0 && a0 == 1);
    assert!(s1 == 0 && a1 == 2);
    assert!(s2 == 1 && a2 == 3);
    assert!(s3 == usize::MAX - 5 && a3 == usize::MAX);
    assert!(isize_sat_sub(isize::MIN, 1) == isize::MIN);
    assert!(isize_sat_sub(5, 8) == -3);

    let chk1 = dfs_folded_store_check(511);
    let chk2 = dfs_folded_store_check(511);
    assert!(chk1 == chk2 && chk1 != 0);
}
