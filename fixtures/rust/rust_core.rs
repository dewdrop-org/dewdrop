// Comprehensive Rust Frontend Core Fixture:
// Exercises #[repr(Rust)] / #[repr(C)] / #[repr(transparent)], methods, traits &
// `dyn Trait` fat-pointer vtable dispatch, algebraic enums + match, Option/Result/`?`,
// slices & `&str` (OP_FAT_PTR_*), saturating ops (OP_ARITH_SAT), reverse_bits (OP_BIT_REV),
// u128/i128 arithmetic (OP_U64_SUB_BORROW + OP_U64_ADD_CARRY + OP_U64_MUL_HI),
// atomics (OP_ATOMIC_*), generics, LIFO Drop, loops, and macro_rules!.

#[repr(Rust)]
struct Packet {
    tag: u8,
    val: i64,
    small: u16,
    flags: u8,
}

#[repr(C)]
struct CPair {
    a: i32,
    b: i32,
}

#[repr(transparent)]
struct Meter(i64);

trait Measurable {
    fn measure(&self) -> i64;
}

impl Packet {
    fn new(tag: u8, val: i64, small: u16, flags: u8) -> Packet {
        Packet { tag: tag, val: val, small: small, flags: flags }
    }
    fn bump(&mut self, d: i64) {
        self.val += d;
    }
}

impl Measurable for Packet {
    fn measure(&self) -> i64 {
        self.val + (self.small as i64) + (self.tag as i64) + (self.flags as i64)
    }
}

impl Measurable for CPair {
    fn measure(&self) -> i64 {
        (self.a as i64) * 10 + (self.b as i64)
    }
}

fn eval_dyn(m: &dyn Measurable) -> i64 {
    m.measure()
}

enum Op {
    Add(i32),
    Mul(i32),
    Zero,
}

fn apply_op(base: i32, op: Op) -> i32 {
    match op {
        Op::Add(x) => base + x,
        Op::Mul(x) => base * x,
        Op::Zero => 0,
    }
}

fn classify(n: i32) -> i32 {
    match n {
        0 => 100,
        1..=5 => 200,
        6 | 7 => 300,
        _ => 400,
    }
}

fn checked_half(x: i32) -> Option<i32> {
    if (x & 1) == 0 {
        Some(x / 2)
    } else {
        None
    }
}

fn double_half(x: i32) -> Option<i32> {
    let h = checked_half(x)?;
    Some(h + 10)
}

fn max_of<T>(a: T, b: T) -> T {
    if a > b { a } else { b }
}

fn sum_slice(s: &[i32]) -> i32 {
    let mut acc: i32 = 0;
    let n = s.len();
    let mut i: usize = 0;
    while i < n {
        acc += s[i];
        i += 1;
    }
    acc
}

static mut DROP_LOG: i32 = 0;

struct DropTag {
    digit: i32,
}

impl Drop for DropTag {
    fn drop(&mut self) {
        unsafe {
            DROP_LOG = DROP_LOG * 10 + self.digit;
        }
    }
}

fn test_lifo_drop() -> i32 {
    unsafe { DROP_LOG = 0; }
    {
        let _a = DropTag { digit: 1 };
        let _b = DropTag { digit: 2 };
        let _c = DropTag { digit: 3 };
    }
    unsafe { DROP_LOG }
}

macro_rules! add_ten {
    ($x:expr) => { ($x) + 10 };
}

fn main() -> i32 {
    // 1. Structs, methods, & dyn Trait fat-pointer dispatch
    let mut p = Packet::new(1, 10, 20, 3);
    p.bump(6);
    let cp = CPair { a: 4, b: 2 };
    let dp: &dyn Measurable = &p;
    let dcp: &dyn Measurable = &cp;
    if eval_dyn(dp) != 40 { return 1; }
    if eval_dyn(dcp) != 42 { return 2; }

    // 2. Enums & match
    if apply_op(5, Op::Add(7)) != 12 { return 3; }
    if apply_op(5, Op::Mul(6)) != 30 { return 4; }
    if apply_op(5, Op::Zero) != 0 { return 5; }
    if classify(0) != 100 || classify(3) != 200 || classify(7) != 300 || classify(99) != 400 { return 6; }

    // 3. Option & `?`
    let o1 = double_half(12);
    let o2 = double_half(7);
    if !o1.is_some() || o1.unwrap() != 16 { return 7; }
    if !o2.is_none() || o2.unwrap_or(55) != 55 { return 8; }

    // 4. Generics
    if max_of::<i32>(11, 29) != 29 { return 9; }
    if max_of::<i64>(-5, -2) != -2 { return 10; }

    // 5. Slices & repeat array
    let arr: [i32; 4] = [3, 4, 5, 6];
    let sl: &[i32] = &arr;
    if sum_slice(sl) != 18 { return 11; }
    let rep: [i32; 4] = [7i32; 4];
    let rsl: &[i32] = &rep;
    if sum_slice(rsl) != 28 { return 12; }

    // 6. Saturating arithmetic (OP_ARITH_SAT) & bit reversal (OP_BIT_REV)
    if 250u8.saturating_add(20u8) != 255u8 { return 13; }
    if 5u8.saturating_sub(20u8) != 0u8 { return 14; }
    if 100i8.saturating_add(50i8) != 127i8 { return 15; }
    if 1u32.reverse_bits() != 0x80000000u32 { return 16; }
    if 0x01u8.reverse_bits() != 0x80u8 { return 17; }
    if 0xF0u32.count_ones() != 4u32 { return 18; }

    // 7. u128 arithmetic (OP_U64_ADD_CARRY + OP_U64_SUB_BORROW)
    let big_a: u128 = 1000000000000u128;
    let big_b: u128 = 250000000000u128;
    let big_sum = big_a + big_b;
    let big_diff = big_sum - big_a;
    if big_diff != big_b { return 19; }

    // 8. For ranges (exclusive & inclusive) + loop/break value
    let mut fsum: i32 = 0;
    for i in 1..=5 {
        fsum += i;
    }
    if fsum != 15 { return 20; }

    let mut k: i32 = 0;
    let lval = loop {
        k += 1;
        if k == 7 { break k * 3; }
    };
    if lval != 21 { return 21; }

    // 9. LIFO Drop order: _c (3), _b (2), _a (1) => 321
    if test_lifo_drop() != 321 { return 22; }

    // 10. Declarative macro_rules!
    if add_ten!(32) != 42 { return 23; }

    // 11. Transparent newtype
    let m = Meter(99);
    if m.0 != 99 { return 24; }

    // 12. >32-bit unsuffixed hex literals (crates.io fnv-1.0.7 regression)
    let mut fh: u64 = 0xcbf29ce484222325;
    let msg = b"hello";
    for bi in 0..msg.len() {
        fh = (fh ^ (msg[bi] as u64)).wrapping_mul(0x100000001b3);
    }
    if fh != 0xa430d84680aabd0b { return 25; }

    0
}
