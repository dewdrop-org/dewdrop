// Wave 7 regression fixture: CFG-sensitive NLL borrow checking, early-return loan release,
// implicit `&mut T` reborrows, RFC 2005 match ergonomics, parenthesized field chains,
// safe `unsafe { &*p }` raw pointer reborrow, and `Arc`/`Rc` operations.

struct SynType {
    tag: i64,
    elem: Box<i64>,
}

struct Inner(i64);
struct Mid(Inner);
struct Outer(Mid);

struct OwnedPair {
    a: Box<i64>,
    b: Box<i64>,
}

fn bump(p: &mut i64) {
    *p += 1;
}

fn bump_by(p: &mut i64, delta: i64) -> i64 {
    *p += delta;
    *p
}

fn test_cfg_exclusive_branch_loans(take_ref: bool) -> i64 {
    let mut x: i64 = 10;
    if take_ref {
        let r = &mut x;
        *r += 5;
    } else {
        x = 99;
    }
    x
}

// Mirrors the `syn` `first_ty = *ty.elem` pattern across mutually exclusive branches.
fn test_syn_first_ty_pattern(use_elem: bool) -> i64 {
    let ty = SynType {
        tag: 1,
        elem: Box::new(42i64),
    };
    let mut first_ty: i64 = 7;
    if use_elem {
        first_ty = *ty.elem;
    } else {
        let r = &mut first_ty;
        *r += ty.tag;
    }
    first_ty
}

fn step_result(mut res: Result<(), i64>) -> Result<(), i64> {
    match &mut res {
        Ok(()) => res = Err(1),
        Err(e) => *e += 1,
    }
    res
}

fn test_match_mut_res() -> bool {
    let r1 = step_result(Ok(()));
    let ok1 = match r1 {
        Err(v) => v == 1,
        Ok(()) => false,
    };
    if !ok1 {
        return false;
    }
    let r2 = step_result(Err(41));
    match r2 {
        Err(v) => v == 42,
        Ok(()) => false,
    }
}

fn early_return_releases_borrow(cond: bool) -> OwnedPair {
    let mut owner = OwnedPair {
        a: Box::new(10i64),
        b: Box::new(20i64),
    };
    if cond {
        let r = &owner;
        if *r.a == 10 {
            return OwnedPair {
                a: Box::new(*r.a + 1),
                b: Box::new(*r.b + 2),
            };
        }
    }
    // The borrow `r` was only active in the early-return path; `owner` can be mutated and moved here.
    let updated: i64 = 30;
    *owner.a = updated;
    owner
}

fn early_return_mut_borrow(cond: bool) -> Box<i64> {
    let mut b = Box::new(5i64);
    let r = &mut b;
    if cond {
        **r = 55;
        return Box::new(**r);
    }
    // `r` is not used on the fallthrough path, so moving `b` succeeds under NLL.
    b
}

fn test_early_return_borrows() -> bool {
    let p1 = early_return_releases_borrow(true);
    if *p1.a != 11 || *p1.b != 22 {
        return false;
    }
    let p2 = early_return_releases_borrow(false);
    if *p2.a != 30 || *p2.b != 20 {
        return false;
    }
    let b1 = early_return_mut_borrow(true);
    let b2 = early_return_mut_borrow(false);
    *b1 == 55 && *b2 == 5
}

fn test_implicit_mut_reborrows() -> bool {
    let mut n: i64 = 10;
    let r: &mut i64 = &mut n;
    bump(r);
    bump(r);
    let after = bump_by(r, 5);
    *r += 3;
    after == 17 && *r == 20 && n == 20
}

fn test_match_ergonomics_and_paren_fields() -> bool {
    let opt: Option<i64> = Some(30);
    let v1: i64 = match &opt {
        Some(v) => *v + 12,
        None => 0,
    };
    if v1 != 42 {
        return false;
    }

    let mut mopt: Option<i64> = Some(15);
    match &mut mopt {
        Some(v) => {
            *v += 27;
        }
        None => {}
    }
    let v2: i64 = match mopt {
        Some(ref v) => *v,
        None => 0,
    };
    if v2 != 42 {
        return false;
    }

    let mut mopt2: Option<i64> = Some(10);
    match mopt2 {
        Some(ref mut v) => {
            *v *= 4;
        }
        None => {}
    }
    let v3: i64 = match mopt2 {
        Some(v) => v,
        None => 0,
    };
    if v3 != 40 {
        return false;
    }

    // Parenthesized nested tuple-struct field chain `((w.0).0).0`
    let mut w = Outer(Mid(Inner(70)));
    let cur = ((w.0).0).0;
    ((w.0).0).0 = cur + 7;
    ((w.0).0).0 == 77
}

fn test_raw_reborrow_and_arc_rc() -> bool {
    // Safe `unsafe { &*p }` raw pointer reborrow
    let val: i64 = 1234;
    let p: *const i64 = &val as *const i64;
    let r: &i64 = unsafe { &*p };
    if *r != 1234 {
        return false;
    }

    // `Arc::new`, `Arc::clone`, `Arc::strong_count`
    let a1 = Arc::new(42i64);
    let a2 = Arc::clone(&a1);
    let ac = Arc::strong_count(&a1);
    if *a1 != 42 || *a2 != 42 || ac < 1 {
        return false;
    }

    // `Rc::new`, `Rc::clone`, `Rc::strong_count`
    let rc1 = Rc::new(84i64);
    let rc2 = Rc::clone(&rc1);
    let rcc = Rc::strong_count(&rc1);
    *rc1 == 84 && *rc2 == 84 && rcc >= 1
}

pub fn main() -> i32 {
    if test_cfg_exclusive_branch_loans(true) != 15 { return 1; }
    if test_cfg_exclusive_branch_loans(false) != 99 { return 2; }
    if test_syn_first_ty_pattern(true) != 42 { return 3; }
    if test_syn_first_ty_pattern(false) != 8 { return 4; }
    if !test_match_mut_res() { return 5; }
    if !test_early_return_borrows() { return 6; }
    if !test_implicit_mut_reborrows() { return 7; }
    if !test_match_ergonomics_and_paren_fields() { return 8; }
    if !test_raw_reborrow_and_arc_rc() { return 9; }
    0
}
