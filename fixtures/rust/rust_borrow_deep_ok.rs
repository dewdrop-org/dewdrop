// Positive deep SSA-tape NLL borrow-checker + unsafe enforcement fixture.

struct TwoFields {
    a: i64,
    b: i64,
}

struct Holder {
    a: Box<i64>,
    b: Box<i64>,
}

struct RefWrap<'a> {
    tag: i64,
    r: &'a i64,
}

static mut COUNTER: i64 = 0;

unsafe fn bump_raw(p: *mut i64, delta: i64) -> i64 {
    *p = *p + delta;
    *p
}

fn pass_ref<'a>(r: &'a i64) -> &'a i64 {
    &*r
}

fn wrap_param_ref<'a>(r: &'a i64) -> RefWrap<'a> {
    RefWrap { tag: 7, r: r }
}

fn consume_holder(h: Holder) -> i64 {
    *h.a + *h.b
}

fn test_disjoint_field_borrows() -> bool {
    let mut s = TwoFields { a: 10, b: 20 };
    let ra = &mut s.a;
    let rb = &mut s.b;
    *ra += 5;
    *rb += 7;
    *ra += 1;
    if s.a != 16 || s.b != 27 { return false; }

    let mut t: (i64, i64) = (100, 200);
    let r0 = &mut t.0;
    let r1 = &mut t.1;
    *r0 += 11;
    *r1 += 22;
    t.0 == 111 && t.1 == 222
}

fn test_partial_move_and_reinit() -> bool {
    let mut h = Holder {
        a: Box::new(10),
        b: Box::new(20),
    };
    let taken_a = h.a;
    // Sibling field `h.b` is still initialized and usable!
    if *h.b != 20 || *taken_a != 10 { return false; }
    // Reinitialize `h.a` -> whole `h` is initialized again and can be moved!
    h.a = Box::new(30);
    consume_holder(h) == 50
}

fn test_reborrow_nll() -> bool {
    let mut x: i64 = 1;
    let r = &mut x;
    {
        let r2 = &mut *r;
        *r2 = 40;
    }
    // `r2` is dead (NLL), so `r` is active again!
    *r = *r + 2;
    x == 42
}

fn test_loop_move_reinit() -> bool {
    let mut b = Box::new(1i64);
    let mut sum: i64 = 0;
    let mut i: i64 = 1;
    while i <= 4 {
        let cur = b;
        sum += *cur;
        // Reinitialize `b` before backedge!
        b = Box::new(i + 1);
        // Fresh non-Copy local inside loop body:
        let tmp = Box::new(i * 10);
        let moved_tmp = tmp;
        sum += *moved_tmp;
        i += 1;
    }
    // sum = (1+2+3+4) + (10+20+30+40) = 10 + 100 = 110; final *b = 5
    sum == 110 && *b == 5
}

fn test_param_ref_returns_and_unsafe() -> bool {
    let v: i64 = 77;
    let p = pass_ref(&v);
    let w = wrap_param_ref(&v);
    if *p != 77 || w.tag != 7 || *w.r != 77 { return false; }

    let mut m: i64 = 10;
    let res = unsafe {
        COUNTER = 5;
        let ptr = &mut m as *mut i64;
        bump_raw(ptr, COUNTER)
    };
    res == 15 && m == 15
}

pub fn main() -> i32 {
    if !test_disjoint_field_borrows() { return 1; }
    if !test_partial_move_and_reinit() { return 2; }
    if !test_reborrow_nll() { return 3; }
    if !test_loop_move_reinit() { return 4; }
    if !test_param_ref_returns_and_unsafe() { return 5; }
    0
}
