// Regression fixture for GitHub issue #276:
// 1. `.map(|_| { c += 1; c }).collect()` as function return value across integer widths & untyped collect
// 2. `.parse()` on `String`, `&String`, `&str`, `&&str` (ints, bool, floats, signed/unsigned, errors)
// 3. `std::env::var` and `std::env::var_os` at runtime (set, empty, unset)
// 4. `BTreeMap` iteration (`for _ in &m`, `for (k, v) in &m`, `&mut m`, `m`, `.iter()`, `.keys()`, `.values()`, `.into_iter()`, AVL rotations & removals)
// 5. `<`, `<=`, `>`, `>=` (and `min`/`max`) on `#[derive(PartialOrd, Ord)]` structs, tuple structs, nested/generic structs, String/float fields, and enums

use std::collections::BTreeMap;
use std::env;

fn count_u8(n: u8) -> Vec<u8> {
    let mut c = n;
    (0..4).map(|_| { c += 1; c }).collect()
}

fn count_u64(n: u64) -> Vec<u64> {
    let mut c = n;
    (0..4).map(|_| { c += 10; c }).collect()
}

fn count_i8(n: i8) -> Vec<i8> {
    let mut c = n;
    (0..4).map(|_| { c -= 1; c }).collect()
}

fn count_i16(n: i16) -> Vec<i16> {
    let mut c = n;
    c += 1;
    (0..4).map(|_| { c -= 2; c }).collect()
}

fn count_u16(n: u16) -> Vec<u16> {
    let mut c = n;
    (0..4).map(|_| { c += 100; c }).collect()
}

fn count_i32(n: i32) -> Vec<i32> {
    let mut c = n;
    (0..4).map(|_| { c += 5; c }).collect()
}

fn count_u32(n: u32) -> Vec<u32> {
    let mut c = n;
    (0..4).map(|_| { c += 3; c }).collect()
}

fn count_i64(n: i64) -> Vec<i64> {
    let mut c = n;
    (0..4).map(|_| { c -= 7; c }).collect()
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
struct PatternID(u32);

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
struct Span {
    start: usize,
    end: usize,
}

#[derive(Clone, Copy, Debug, PartialEq, PartialOrd)]
struct Nested {
    pat: PatternID,
    span: Span,
    score: f64,
}

#[derive(PartialEq, PartialOrd)]
struct Named {
    key: String,
    id: u32,
}

#[derive(Clone, Copy, PartialEq, PartialOrd)]
struct GenPair<T> {
    a: T,
    b: T,
}

#[derive(PartialEq, PartialOrd)]
enum OrdEnum {
    First,
    Second(i32),
    Third(i32),
}

fn main() {
    // 1. collect() as return value & untyped / turbofish collect with mutating closure
    let v8 = count_u8(7);
    assert_eq!(v8.len(), 4);
    assert_eq!(v8[0], 8);
    assert_eq!(v8[1], 9);
    assert_eq!(v8[2], 10);
    assert_eq!(v8[3], 11);

    let v64 = count_u64(100);
    assert_eq!(v64[0], 110);
    assert_eq!(v64[1], 120);
    assert_eq!(v64[2], 130);
    assert_eq!(v64[3], 140);

    let vi8 = count_i8(0);
    assert_eq!(vi8[0], -1);
    assert_eq!(vi8[3], -4);

    let vi16 = count_i16(0);
    assert_eq!(vi16[0], -1);
    assert_eq!(vi16[1], -3);
    assert_eq!(vi16[2], -5);
    assert_eq!(vi16[3], -7);

    let vu16 = count_u16(50);
    assert_eq!(vu16[0], 150);
    assert_eq!(vu16[3], 450);

    let vi32 = count_i32(-10);
    assert_eq!(vi32[0], -5);
    assert_eq!(vi32[3], 10);

    let vu32 = count_u32(1);
    assert_eq!(vu32[0], 4);
    assert_eq!(vu32[3], 13);

    let vi64 = count_i64(10);
    assert_eq!(vi64[0], 3);
    assert_eq!(vi64[3], -18);

    let mut u: u8 = 20;
    let vu = (0..3).map(|_| { u += 1; u }).collect::<Vec<_>>();
    assert_eq!(vu.len(), 3);
    assert_eq!(vu[0], 21);
    assert_eq!(vu[1], 22);
    assert_eq!(vu[2], 23);

    let mut u2: u64 = 500;
    let vu2: Vec<u64> = (0..3).map(|_| { u2 += 2; u2 }).collect();
    assert_eq!(vu2[0], 502);
    assert_eq!(vu2[2], 506);

    // 2. .parse() on String, &String, &str, &&str across numeric/bool/float types
    let n_u64: u64 = String::from("9").parse().unwrap();
    assert_eq!(n_u64, 9);
    let s_neg = String::from("-42");
    let n_i32: i32 = s_neg.parse().unwrap();
    assert_eq!(n_i32, -42);
    let r_neg = &s_neg;
    assert_eq!(r_neg.parse::<i64>().unwrap(), -42);
    assert_eq!(String::from("+77").parse::<u64>().unwrap(), 77);
    assert_eq!(String::from("255").parse::<u8>().unwrap(), 255);
    assert_eq!(String::from("-128").parse::<i8>().unwrap(), -128);
    assert_eq!(String::from("65535").parse::<u16>().unwrap(), 65535);
    assert_eq!(String::from("-300").parse::<i16>().unwrap(), -300);
    assert!(String::from("-1").parse::<u64>().is_err());
    assert!(String::from("abc").parse::<u64>().is_err());
    assert!(String::from("").parse::<u64>().is_err());
    assert_eq!(String::from("true").parse::<bool>().unwrap(), true);
    assert_eq!(String::from("false").parse::<bool>().unwrap(), false);
    assert!(String::from("nope").parse::<bool>().is_err());
    let f64_v: f64 = String::from("3.5").parse().unwrap();
    assert!(f64_v > 3.49 && f64_v < 3.51);
    let f32_v: f32 = String::from("-1.25").parse().unwrap();
    assert!(f32_v < -1.24 && f32_v > -1.26);
    let sr: &str = "123";
    let rr: &&str = &sr;
    assert_eq!(rr.parse::<u16>().unwrap(), 123);

    // 3. std::env::var and std::env::var_os
    assert!(std::env::var("DEW_ISSUE_276_DEFINITELY_UNSET").is_err());
    assert!(env::var_os("DEW_ISSUE_276_DEFINITELY_UNSET").is_none());
    println!("env_unset_ok=1");
    match std::env::var("DEW_ISSUE_276_SET") {
        Ok(val) => {
            let parsed: u64 = val.parse().unwrap();
            assert_eq!(parsed, 9);
            println!("env_var_ok={}", parsed);
        }
        Err(_) => {}
    }
    if let Some(val_os) = env::var_os("DEW_ISSUE_276_SET") {
        assert_eq!(val_os, String::from("9"));
        println!("env_var_os_ok={}", val_os);
    }
    if let Ok(empty_v) = env::var("DEW_ISSUE_276_EMPTY") {
        assert_eq!(empty_v.len(), 0);
        println!("env_empty_ok={}", empty_v.len());
    }

    // 4. BTreeMap iteration (empty, sorted order with negative keys, AVL rotations, mutating, removal)
    let mut m: BTreeMap<i64, u64> = BTreeMap::new();
    let mut empty_steps = 0usize;
    for _ in &m {
        empty_steps += 1;
    }
    assert_eq!(empty_steps, 0);
    assert_eq!(m.iter().count(), 0);
    assert_eq!(m.keys().count(), 0);
    assert_eq!(m.values().count(), 0);

    m.insert(10, 100);
    m.insert(-5, 50);
    m.insert(0, 0);
    m.insert(3, 30);
    m.insert(-100, 1);
    m.insert(2, 20);
    m.insert(1, 10);
    assert_eq!(m.len(), 7);

    let mut steps = 0usize;
    for _ in &m {
        steps += 1;
    }
    assert_eq!(steps, 7);

    let mut ks: Vec<i64> = Vec::new();
    let mut vs: Vec<u64> = Vec::new();
    for (k, v) in &m {
        ks.push(*k);
        vs.push(*v);
    }
    assert_eq!(ks.len(), 7);
    assert_eq!(ks[0], -100);
    assert_eq!(ks[1], -5);
    assert_eq!(ks[2], 0);
    assert_eq!(ks[3], 1);
    assert_eq!(ks[4], 2);
    assert_eq!(ks[5], 3);
    assert_eq!(ks[6], 10);
    assert_eq!(vs[0], 1);
    assert_eq!(vs[1], 50);
    assert_eq!(vs[2], 0);
    assert_eq!(vs[6], 100);

    for (_, v) in &mut m {
        *v += 1;
    }
    let val_sum: u64 = m.values().copied().sum();
    assert_eq!(val_sum, 1 + 50 + 0 + 10 + 20 + 30 + 100 + 7);

    let pos_keys: Vec<i64> = m.keys().copied().filter(|&k| k > 0).collect();
    assert_eq!(pos_keys.len(), 4);
    assert_eq!(pos_keys[0], 1);
    assert_eq!(pos_keys[1], 2);
    assert_eq!(pos_keys[2], 3);
    assert_eq!(pos_keys[3], 10);

    m.remove(&0);
    m.remove(&2);
    let mut by_val_steps = 0usize;
    let mut prev_k = -9999i64;
    for (k, _v) in m {
        assert!(k > prev_k);
        prev_k = k;
        by_val_steps += 1;
    }
    assert_eq!(by_val_steps, 5);

    // 5. PartialOrd / Ord (<, <=, >, >=, min, max) on derived structs & enums
    let n_a = Nested { pat: PatternID(1), span: Span { start: 2, end: 5 }, score: 1.0 };
    let n_b = Nested { pat: PatternID(1), span: Span { start: 2, end: 6 }, score: 0.0 };
    let n_c = Nested { pat: PatternID(2), span: Span { start: 0, end: 0 }, score: -10.0 };
    let n_nan = Nested { pat: PatternID(1), span: Span { start: 2, end: 5 }, score: 0.0 / 0.0 };
    assert!(n_a < n_b);
    assert!(n_a <= n_b);
    assert!(n_b > n_a);
    assert!(n_b >= n_a);
    assert!(n_b < n_c);
    assert!(&n_a < &n_b);
    assert!(n_a <= n_a && n_a >= n_a && !(n_a < n_a) && !(n_a > n_a));
    assert!(!(n_a < n_nan) && !(n_a <= n_nan) && !(n_a > n_nan) && !(n_a >= n_nan));

    let nm1 = Named { key: String::from("abc"), id: 10 };
    let nm2 = Named { key: String::from("abd"), id: 1 };
    let nm3 = Named { key: String::from("abc"), id: 20 };
    assert!(nm1 < nm2);
    assert!(nm1 < nm3);
    assert!(nm3 < nm2);
    assert!(nm2 > nm3);

    let g1 = GenPair { a: 1i32, b: 2i32 };
    let g2 = GenPair { a: 1i32, b: 3i32 };
    assert!(g1 < g2);
    assert!(std::cmp::min(g1, g2) == g1);
    assert!(std::cmp::max(g1, g2) == g2);

    assert!(OrdEnum::First < OrdEnum::Second(-10));
    assert!(OrdEnum::Second(-10) < OrdEnum::Second(5));
    assert!(OrdEnum::Second(5) < OrdEnum::Third(-100));
    assert!(OrdEnum::Second(5) <= OrdEnum::Second(5));
    assert!(OrdEnum::Third(0) >= OrdEnum::First);
}
