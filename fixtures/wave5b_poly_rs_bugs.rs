// Wave 5B-Polyglot regression tests for Rust frontend fixes:
// H2-02-1 (Atomic Ordering + 1B/2B AtomicBool/AtomicU8/AtomicI8/AtomicU16/AtomicI16),
// H2-02-5 (const eval unary ! width + block/associated const signedness),
// H2-02-6 (i128/u128 <-> f32/f64 coercions),
// H2-02-9 (leading `::` enum patterns).

use std::sync::atomic::{
    AtomicBool, AtomicI16, AtomicI8, AtomicU16, AtomicU32, AtomicU64, AtomicU8, Ordering, fence,
};

const NOT_U8: bool = !0u8 == 255;
const NOT_U16: bool = !0u16 == 65535;
const NEG_BLK_LT0: bool = { -1i64 } < 0;

struct SignedHolder;
impl SignedHolder {
    const NEG: i64 = -5;
}
const ASSOC_NEG_LT0: bool = SignedHolder::NEG < 0;

#[repr(C)]
struct BytePack {
    lo: u8,
    mid: AtomicU8,
    hi: u8,
    top: u8,
}

#[repr(C)]
struct ShortPack {
    lo: u16,
    mid: AtomicU16,
    hi: u16,
}

enum Color {
    Red,
    Rgb(i32, i32, i32),
}

fn check_atomics() -> i32 {
    let bp = BytePack {
        lo: 0xAA,
        mid: AtomicU8::new(10),
        hi: 0xBB,
        top: 0xCC,
    };
    let old1 = bp.mid.fetch_add(5, Ordering::AcqRel);
    if old1 != 10 { return 1; }
    if bp.mid.load(Ordering::Acquire) != 15 { return 2; }
    if bp.lo != 0xAA || bp.hi != 0xBB || bp.top != 0xCC { return 3; }

    let old2 = bp.mid.swap(42, Ordering::SeqCst);
    if old2 != 15 || bp.mid.load(Ordering::Relaxed) != 42 { return 4; }
    if bp.lo != 0xAA || bp.hi != 0xBB || bp.top != 0xCC { return 5; }

    let cas_ok = bp.mid.compare_exchange(42, 99, Ordering::AcqRel, Ordering::Acquire);
    if cas_ok.is_err() || bp.mid.load(Ordering::SeqCst) != 99 { return 6; }
    let cas_fail = bp.mid.compare_exchange(42, 100, Ordering::Release, Ordering::Relaxed);
    if cas_fail.is_ok() || bp.mid.load(Ordering::SeqCst) != 99 { return 7; }
    if bp.lo != 0xAA || bp.hi != 0xBB || bp.top != 0xCC { return 8; }

    let sp = ShortPack {
        lo: 0x1111,
        mid: AtomicU16::new(300),
        hi: 0x2222,
    };
    let old_s = sp.mid.fetch_sub(50, Ordering::SeqCst);
    if old_s != 300 || sp.mid.load(Ordering::Acquire) != 250 { return 9; }
    if sp.lo != 0x1111 || sp.hi != 0x2222 { return 10; }

    let ab = AtomicBool::new(false);
    let prev_b = ab.swap(true, Ordering::SeqCst);
    if prev_b || !ab.load(Ordering::Acquire) { return 11; }

    let ai8 = AtomicI8::new(-10);
    if ai8.fetch_add(4, Ordering::SeqCst) != -10 || ai8.load(Ordering::Acquire) != -6 { return 12; }

    let ai16 = AtomicI16::new(-1000);
    if ai16.fetch_add(250, Ordering::SeqCst) != -1000 || ai16.load(Ordering::Acquire) != -750 { return 13; }

    let a32 = AtomicU32::new(7);
    a32.store(12, Ordering::Release);
    fence(Ordering::SeqCst);
    if a32.load(Ordering::Acquire) != 12 { return 14; }

    let a64 = AtomicU64::new(100);
    if a64.fetch_or(5, Ordering::AcqRel) != 100 || a64.load(Ordering::SeqCst) != 101 { return 15; }
    0
}

fn check_128_float() -> i32 {
    let m1: i128 = -1;
    let f_m1: f64 = m1 as f64;
    if f_m1 != -1.0 { return 20; }
    let f32_m1: f32 = m1 as f32;
    if f32_m1 != -1.0f32 { return 21; }

    let big_u: u128 = 1u128 << 80;
    let f_big: f64 = big_u as f64;
    if f_big < 1.2e24 || f_big > 1.21e24 { return 22; }

    let from_f: u128 = 1e20f64 as u128;
    if (from_f >> 64) == 0 { return 23; }
    if from_f < 99999999999999990000u128 || from_f > 100000000000000010000u128 { return 24; }

    let neg_f: i128 = -1e20f64 as i128;
    if neg_f >= 0 { return 25; }
    if neg_f > -99999999999999990000i128 { return 26; }

    let sat_neg: u128 = -5.0f64 as u128;
    if sat_neg != 0 { return 27; }
    0
}

fn check_enum_leading_colon2(c: Color) -> i32 {
    match c {
        ::Color::Red => 10,
        ::Color::Rgb(r, g, b) => r + g + b,
    }
}

fn main() -> i32 {
    if !NOT_U8 { return 100; }
    if !NOT_U16 { return 101; }
    if !NEG_BLK_LT0 { return 102; }
    if !ASSOC_NEG_LT0 { return 103; }
    let rc1 = check_atomics();
    if rc1 != 0 { return rc1; }
    let rc2 = check_128_float();
    if rc2 != 0 { return rc2; }
    if check_enum_leading_colon2(Color::Red) != 10 { return 30; }
    if check_enum_leading_colon2(Color::Rgb(1, 2, 3)) != 6 { return 31; }
    0
}
