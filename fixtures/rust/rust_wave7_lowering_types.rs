// Wave 7 regression fixture: inline-memory sret Option/Result, unit enums, indirect fn pointers,
// static 1D/2D array initializers, const-eval array lengths, mem::size_of, const {}, 'static rvalue
// promotion, repeat arrays, verify-ir op 13 & op 69 regressions, raw byte strings, type aliases,
// enum #[default], labeled loops, inclusive u8..=255 range, array pattern for-loops, and for+continue.

use core::mem;

type Bytes = [u8; 4];

static LUT: [u32; 4] = [0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00];
static MAT: [[u32; 2]; 2] = [[10, 20], [30, 40]];

#[derive(Copy, Clone, PartialEq)]
struct Wrap<T>(T);

#[derive(Copy, Clone, PartialEq, Default)]
enum Mode {
    Alpha,
    #[default]
    Beta,
    Gamma,
}

#[derive(Copy, Clone, PartialEq)]
enum Event {
    Keep,
    Skip,
    Stop,
}

// Helper that exercises stack/sret frames to catch any dangling sret pointer bugs.
fn clobber_stack(seed: i64) -> (i64, i64, i64, i64) {
    let mut scratch: [u8; 32] = [0xAA; 32];
    scratch[0] = (seed & 0xFF) as u8;
    scratch[31] = ((seed + 13) & 0xFF) as u8;
    (seed + 1, seed + 2, scratch[0] as i64, scratch[31] as i64)
}

fn make_opt_pair(ok: bool, a: i64, b: usize) -> Option<(i64, usize)> {
    if ok {
        Some((a, b))
    } else {
        None
    }
}

fn make_res_bytes(ok: bool, base: u8) -> Result<[u8; 6], i32> {
    if ok {
        Ok([base, base + 1, base + 2, base + 3, base + 4, base + 5])
    } else {
        Err(-7)
    }
}

fn make_res_string(ok: bool) -> Result<String, i32> {
    if ok {
        Ok(String::from("wave7-sret"))
    } else {
        Err(-9)
    }
}

fn test_sret_option_result() -> bool {
    let o1 = make_opt_pair(true, 111, 222);
    let o2 = make_opt_pair(false, 0, 0);
    // Call intervening functions that allocate stack/sret frames before unwrapping!
    let c1 = clobber_stack(999);
    let _o_noise = make_opt_pair(true, 888, 777);
    if c1.0 != 1000 { return false; }
    if o2.is_some() { return false; }
    let (pa, pb) = o1.unwrap();
    if pa != 111 || pb != 222 { return false; }

    let r1 = make_res_bytes(true, 10);
    let r1_err = make_res_bytes(false, 0);
    let _c2 = clobber_stack(12345);
    let _r_noise = make_res_bytes(true, 99);
    let arr = r1.unwrap();
    if arr[0] != 10 || arr[3] != 13 || arr[5] != 15 { return false; }
    match r1_err {
        Ok(_) => return false,
        Err(code) => {
            if code != -7 { return false; }
        }
    }

    let rs1 = make_res_string(true);
    let rs2 = make_res_string(false);
    let _c3 = clobber_stack(54321);
    let _rs_noise = make_res_string(true);
    let s = rs1.unwrap();
    if s != "wave7-sret" { return false; }
    match rs2 {
        Ok(_) => return false,
        Err(e) => e == -9,
    }
}

fn check_unit_opt(ok: bool) -> Option<()> {
    if ok { Some(()) } else { None }
}

fn check_unit_res(ok: bool) -> Result<(), ()> {
    if ok { Ok(()) } else { Err(()) }
}

fn opt_double(x: i64) -> Option<i64> {
    if x >= 0 { Some(x * 2) } else { None }
}

fn opt_pair_fn(x: i64) -> Option<(i64, i64)> {
    if x >= 0 { Some((x, x * x)) } else { None }
}

fn call_ind_opt(f: fn(i64) -> Option<i64>, x: i64) -> Option<i64> {
    f(x)
}

fn call_ind_pair(f: fn(i64) -> Option<(i64, i64)>, x: i64) -> Option<(i64, i64)> {
    f(x)
}

fn test_unit_enums_and_fnptrs() -> bool {
    if !check_unit_opt(true).is_some() { return false; }
    if check_unit_opt(false).is_some() { return false; }
    if !check_unit_res(true).is_ok() { return false; }
    if !check_unit_res(false).is_err() { return false; }

    let f1: fn(i64) -> Option<i64> = opt_double;
    let f2: fn(i64) -> Option<(i64, i64)> = opt_pair_fn;
    if call_ind_opt(f1, 21) != Some(42) { return false; }
    if call_ind_opt(f1, -1).is_some() { return false; }

    let p = call_ind_pair(f2, 7);
    let _ = clobber_stack(42);
    let (a, b) = p.unwrap();
    if a != 7 || b != 49 { return false; }
    !call_ind_pair(f2, -3).is_some()
}

fn read_lut(idx: usize) -> u32 {
    LUT[idx]
}

fn read_mat(r: usize, c: usize) -> u32 {
    MAT[r][c]
}

fn static_slice() -> &'static [u32] {
    &[10u32, 20, 30]
}

fn static_none() -> &'static Option<i64> {
    &None
}

fn test_statics_const_eval_and_promotion() -> bool {
    if read_lut(0) != 0x11223344 || read_lut(1) != 0x55667788 { return false; }
    if read_lut(2) != 0x99AABBCC || read_lut(3) != 0xDDEEFF00 { return false; }
    if read_mat(0, 0) != 10 || read_mat(0, 1) != 20 { return false; }
    if read_mat(1, 0) != 30 || read_mat(1, 1) != 40 { return false; }

    // Const-eval `if`/`else` & comparisons in array length: 64 / 7 = 9, 64 % 7 != 0 => 9 + 1 = 10
    let buf: [u8; (64 / 7) + if 64 % 7 == 0 { 0 } else { 1 }] = [3u8; 10];
    if buf.len() != 10 || buf[0] != 3 || buf[9] != 3 { return false; }

    // `mem::size_of::<T>()`
    if mem::size_of::<u8>() != 1 { return false; }
    if mem::size_of::<u32>() != 4 { return false; }
    if mem::size_of::<i64>() != 8 { return false; }
    if mem::size_of::<Bytes>() != 4 { return false; }

    // `const { ... }`
    let cval: i64 = const { 6 * 7 };
    if cval != 42 { return false; }

    // `'static` rvalue promotion (`&[10u32, 20, 30]`, `&None`)
    let sl = static_slice();
    if sl.len() != 3 || sl[0] != 10 || sl[1] != 20 || sl[2] != 30 { return false; }
    let sn = static_none();
    if sn.is_some() { return false; }

    // Repeat arrays `[val; N]` (const and runtime values)
    let base: u32 = read_mat(0, 1);
    let rep_rt: [u32; 4] = [base; 4];
    if rep_rt[0] != 20 || rep_rt[3] != 20 { return false; }

    // Type alias `Bytes`
    let b: Bytes = [1, 2, 3, 4];
    b[0] == 1 && b[3] == 4
}

// Regression for `verify-ir op 13`: `if match e { ... => false, _ => true }` inside Result-returning loop.
fn scan_events(events: &[Event]) -> Result<i64, i32> {
    let mut i: usize = 0;
    let mut kept: i64 = 0;
    loop {
        if i >= events.len() {
            return Ok(kept);
        }
        let e = events[i];
        i += 1;
        if match e { Event::Skip => false, _ => true } {
            if match e { Event::Stop => true, _ => false } {
                return Ok(kept);
            }
            kept += 1;
        }
    }
}

fn test_regressions_and_loops() -> bool {
    let evs: [Event; 5] = [Event::Keep, Event::Skip, Event::Keep, Event::Stop, Event::Keep];
    match scan_events(&evs) {
        Ok(n) => {
            if n != 2 { return false; }
        }
        Err(_) => return false,
    }

    // Regression for `verify-ir op 69`: generic `struct Wrap<T>(T)` with `==` / `!=`
    let w1 = Wrap(42i64);
    let w2 = Wrap(42i64);
    let w3 = Wrap(99i64);
    if !(w1 == w2) || (w1 != w2) { return false; }
    if (w1 == w3) || !(w1 != w3) { return false; }

    // Raw byte string `br"raw\nbytes"` (backslash + 'n' are literal, length 10)
    let raw = br"raw\nbytes";
    if raw.len() != 10 || raw[0] != b'r' || raw[3] != b'\\' || raw[4] != b'n' || raw[9] != b's' {
        return false;
    }

    // `enum Mode { Alpha, #[default] Beta, Gamma }`
    let dm: Mode = Mode::default();
    if dm != Mode::Beta { return false; }

    // Labeled loops `'outer: for ... { break 'outer; }`
    let mut hit: i64 = 0;
    'outer: for r in 0i64..5 {
        for c in 0i64..5 {
            hit += 1;
            if r == 2 && c == 3 {
                break 'outer;
            }
        }
    }
    // r=0: 5, r=1: 5, r=2: c=0,1,2,3 -> 4 => total 14
    if hit != 14 { return false; }

    // `for i in 0u8..=255u8` inclusive range without u8 overflow wrap
    let mut cnt: u32 = 0;
    let mut sum_u8: u32 = 0;
    for i in 0u8..=255u8 {
        cnt += 1;
        sum_u8 += i as u32;
    }
    if cnt != 256 || sum_u8 != 32640 { return false; }

    // `for [a, b] in pairs` destructuring
    let pairs: [[i64; 2]; 3] = [[1, 10], [2, 20], [3, 30]];
    let mut psum: i64 = 0;
    for [a, b] in pairs {
        psum += a * b;
    }
    // 10 + 40 + 90 = 140
    if psum != 140 { return false; }

    // `for` + `continue` incrementing index properly
    let vals: [i64; 6] = [1, 2, 3, 4, 5, 6];
    let mut odd_sum: i64 = 0;
    for v in vals {
        if v % 2 == 0 {
            continue;
        }
        odd_sum += v;
    }
    odd_sum == 9
}

pub fn main() -> i32 {
    if !test_sret_option_result() { return 1; }
    if !test_unit_enums_and_fnptrs() { return 2; }
    if !test_statics_const_eval_and_promotion() { return 3; }
    if !test_regressions_and_loops() { return 4; }
    0
}
