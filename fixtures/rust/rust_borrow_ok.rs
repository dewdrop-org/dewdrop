// Positive SSA-Tape NLL Borrow-Checking Fixture:
// Verifies valid Rust ownership & NLL patterns pass `borrow_check.dew`:
//   1. Non-lexical lifetime expiration (shared borrow ends after last use)
//   2. Disjoint struct field mutable borrows (`&mut s.a` and `&mut s.b` live simultaneously)
//   3. Reborrowing (`&mut *m`)
//   4. Move followed by re-initialization before reuse
//   5. `unsafe` raw pointer aliasing (`BORROW_FLAG_RAW`)

struct Pair {
    a: i32,
    b: i32,
}

struct Owned {
    v: i32,
}

fn consume(o: Owned) -> i32 {
    o.v
}

fn bump_ref(p: &mut i32, delta: i32) {
    *p += delta;
}

fn main() -> i32 {
    // 1. NLL expiration: `r` ends at `v1`, freeing `x` for mutation
    let mut x: i32 = 10;
    let r = &x;
    let v1 = *r;
    x = 25;
    bump_ref(&mut x, 5);
    if v1 != 10 || x != 30 { return 1; }

    // 2. Disjoint field mutable borrows
    let mut pr = Pair { a: 3, b: 7 };
    let pa = &mut pr.a;
    let pb = &mut pr.b;
    *pa += 10;
    *pb += 20;
    if pr.a != 13 || pr.b != 27 { return 2; }

    // 3. Reborrow
    let mut y: i32 = 1;
    let m1 = &mut y;
    {
        let m2 = &mut *m1;
        *m2 += 4;
    }
    *m1 += 5;
    if y != 10 { return 3; }

    // 4. Move then re-initialize
    let mut o = Owned { v: 7 };
    let c1 = consume(o);
    o = Owned { v: 35 };
    let c2 = o.v;
    if c1 + c2 != 42 { return 4; }

    // 5. Unsafe raw pointers bypass borrow exclusivity
    let mut z: i32 = 100;
    unsafe {
        let p1 = &raw mut z;
        let p2 = &raw mut z;
        *p1 = 111;
        *p2 = *p1 + 11;
    }
    if z != 122 { return 5; }

    0
}
