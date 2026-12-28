// Wave 3 fixture: zero-AST closures (capturing, FnMut, move, fn-ptr coercion),
// fused zero-allocation chained iterator combinators, and zero-libc
// `Vec<T>`, `String`, `Box<T>`, `HashMap<K, V>`, `format!`, `core::mem`, `core::ptr`.

#[derive(Copy, Clone, PartialEq)]
pub struct Pair {
    pub a: i64,
    pub b: i64,
}

fn apply_fn(f: fn(i64) -> i64, x: i64) -> i64 {
    f(x)
}

fn test_closures() -> bool {
    // 1. Non-capturing & capturing closures
    let dbl = |x: i64| x * 2;
    if dbl(21) != 42 { return false; }

    let factor: i64 = 7;
    let mul_f = |x: i64| x * factor;
    if mul_f(6) != 42 { return false; }

    // 2. Mutating `FnMut` capture
    let mut acc: i64 = 10;
    let mut add_to = |v: i64| {
        acc = acc + v;
        acc
    };
    if add_to(5) != 15 { return false; }
    if add_to(27) != 42 { return false; }
    if acc != 42 { return false; }

    // 3. `move` closure captures value snapshot independent of subsequent outer mutation
    let mut base: i64 = 100;
    let snap = move |x: i64| x + base;
    base = 999;
    if snap(23) != 123 { return false; }
    if base != 999 { return false; }

    // 4. Non-capturing closure coerced to `fn(i64) -> i64` function pointer
    let fp: fn(i64) -> i64 = |x: i64| -> i64 { x * 3 + 1 };
    if apply_fn(fp, 10) != 31 { return false; }

    true
}

fn test_iterators() -> bool {
    // 1. Full chained range pipeline: (0..20).rev().step_by(2).filter(...).map(...).take(5).sum()
    // rev of 0..20: 19, 18, 17, ...
    // step_by(2): 19, 17, 15, 13, 11, 9, 7, ...
    // filter(% 3 != 0): 19, 17, 13, 11, 7, ...
    // map(* 2): 38, 34, 26, 22, 14
    // take(5).sum() = 38 + 34 + 26 + 22 + 14 = 134
    let s1: i64 = (0i64..20).rev().step_by(2).filter(|x| x % 3 != 0).map(|x| x * 2).take(5).sum();
    if s1 != 134 { return false; }

    // 2. Inclusive range + skip + take + fold
    // 1..=10 -> skip(2) -> 3, 4, 5, 6, ... -> take(4) -> 3, 4, 5, 6 -> sum of squares = 9+16+25+36 = 86
    let s2 = (1i64..=10).skip(2).take(4).fold(0i64, |acc, x| acc + x * x);
    if s2 != 86 { return false; }

    // 3. count, any, all, find
    if (1i64..=5).count() != 5 { return false; }
    if !(1i64..=10).any(|x| x == 7) { return false; }
    if (1i64..=10).any(|x| x == 99) { return false; }
    if !(2i64..=10).step_by(2).all(|x| x % 2 == 0) { return false; }
    if (1i64..=5).all(|x| x < 4) { return false; }

    let found = (1i64..=10).find(|x| x * x > 40);
    let Some(fv) = found else { return false; };
    if fv != 7 { return false; }

    // 4. `for (i, v) in arr.iter().enumerate()` & `for (a, b) in xs.iter().zip(ys.iter())`
    let xs: [i64; 4] = [10, 20, 30, 40];
    let ys: [i64; 3] = [1, 2, 3];
    let mut enum_sum: i64 = 0;
    for (idx, val) in xs.iter().enumerate() {
        enum_sum = enum_sum + (idx as i64) * (*val);
    }
    // 0*10 + 1*20 + 2*30 + 3*40 = 200
    if enum_sum != 200 { return false; }

    let mut dot: i64 = 0;
    for (a, b) in xs.iter().zip(ys.iter()) {
        dot = dot + (*a) * (*b);
    }
    // 10*1 + 20*2 + 30*3 = 140
    if dot != 140 { return false; }

    // 5. `.collect()` into `Vec<i64>`
    let evens: Vec<i64> = (1i64..=6).filter(|x| x % 2 == 0).map(|x| x * 10).collect();
    if evens.len() != 3 { return false; }
    if evens[0] != 20 || evens[1] != 40 || evens[2] != 60 { return false; }

    true
}

fn test_vec_string_box_map() -> bool {
    // 1. `Vec<T>` & `vec![]`
    let mut v = vec![10i64, 20, 30];
    v.push(40);
    if v.len() != 4 || v[0] != 10 || v[3] != 40 { return false; }
    v[1] = 25;
    if v[1] != 25 { return false; }
    let Some(popped) = v.pop() else { return false; };
    if popped != 40 || v.len() != 3 { return false; }
    let extra: [i64; 2] = [50, 60];
    v.extend_from_slice(&extra);
    if v.len() != 5 || v[4] != 60 { return false; }

    let mut vsum: i64 = 0;
    for x in &v {
        vsum = vsum + *x;
    }
    // 10 + 25 + 30 + 50 + 60 = 175
    if vsum != 175 { return false; }

    let rep = vec![7i64; 4];
    if rep.len() != 4 || rep[0] + rep[3] != 14 { return false; }

    // 2. `String` & `format!`
    let mut s = String::from("hello");
    s.push(' ');
    s.push_str("dew");
    if s.len() != 9 || s != "hello dew" { return false; }
    let s2 = "hello dew".to_string();
    if s != s2 { return false; }

    let f = format!("n={} ok={} tag={}", -42i64, true, "rs");
    if f != "n=-42 ok=true tag=rs" { return false; }

    // 3. `Box<T>`
    let b = Box::new(Pair { a: 11, b: 31 });
    if b.a + b.b != 42 { return false; }
    let raw = Box::into_raw(b);
    let b2 = unsafe { Box::from_raw(raw) };
    if (*b2).a != 11 || (*b2).b != 31 { return false; }

    // 4. `HashMap<K, V>` (with > 20 entries to exercise automatic table growth!)
    let mut m: HashMap<i64, i64> = HashMap::new();
    for k in 1i64..=24 {
        m.insert(k, k * k);
    }
    if m.len() != 24 { return false; }
    if !m.contains_key(&12) || m.contains_key(&99) { return false; }
    let Some(v12) = m.get(&12) else { return false; };
    if v12 != 144 { return false; }
    m.insert(12, 999);
    let Some(v12b) = m.get(&12) else { return false; };
    if v12b != 999 || m.len() != 24 { return false; }
    let Some(rem) = m.remove(&12) else { return false; };
    if rem != 999 || m.len() != 23 || m.contains_key(&12) { return false; }
    m.clear();
    if !m.is_empty() { return false; }

    true
}

fn test_core_mem_ptr() -> bool {
    // `core::mem::{swap, replace, take, transmute}`
    let mut a: i64 = 10;
    let mut b: i64 = 20;
    core::mem::swap(&mut a, &mut b);
    if a != 20 || b != 10 { return false; }

    let old = core::mem::replace(&mut a, 99);
    if old != 20 || a != 99 { return false; }

    let taken = core::mem::take(&mut a);
    if taken != 99 || a != 0 { return false; }

    let bits: u64 = unsafe { core::mem::transmute::<f64, u64>(1.0f64) };
    if bits != 0x3FF0_0000_0000_0000u64 { return false; }

    // `core::ptr::{read, write, copy, copy_nonoverlapping, null}`
    let mut buf: [i64; 5] = [1, 2, 3, 4, 5];
    unsafe {
        let p = &mut buf[0] as *mut i64;
        core::ptr::write(p.add(4), 50);
        if core::ptr::read(p.add(4)) != 50 { return false; }
        // Overlapping forward shift: [1, 2, 3] -> indices [1, 2, 3] => [1, 1, 2, 3, 50]
        core::ptr::copy(p, p.add(1), 3);
    }
    if buf[0] != 1 || buf[1] != 1 || buf[2] != 2 || buf[3] != 3 || buf[4] != 50 {
        return false;
    }

    let np: *const u8 = core::ptr::null::<u8>();
    if (np as usize) != 0 { return false; }

    true
}

pub fn main() -> i32 {
    if !test_closures() { return 1; }
    if !test_iterators() { return 2; }
    if !test_vec_string_box_map() { return 3; }
    if !test_core_mem_ptr() { return 4; }
    0
}
