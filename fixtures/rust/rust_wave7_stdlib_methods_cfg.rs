// Wave 7 regression fixture: `#[cfg(...)]` + trailing `#[cfg(false)]` tail preservation,
// primitive associated constants, `core::cmp::{min, max}`, integer & `u8` methods, `u128` compound
// assignment, `Option`/`Result` combinators, iterator pipelines, slice/str/UTF-8 methods,
// `format!` specifiers, `Vec::resize`, `String::as_mut_vec`, and `HashMap::entry().or_insert()`.

#[cfg(all(true, not(false)))]
fn cfg_all_active() -> i64 {
    10
}

#[cfg(false)]
fn cfg_all_active() -> i64 {
    -999
}

fn cfg_trailing_false_preserves_tail(x: i64) -> i64 {
    #[cfg(true)]
    {
        x + 32
    }
    #[cfg(false)]
    {
        x - 100
    }
}

fn test_cfg_and_primitives() -> bool {
    if cfg_all_active() != 10 { return false; }
    if cfg_trailing_false_preserves_tail(10) != 42 { return false; }

    // Primitive associated constants
    if u8::MAX != 255u8 { return false; }
    if u32::BITS != 32u32 { return false; }
    if i64::MIN != (-9223372036854775807i64 - 1i64) { return false; }

    // `core::cmp::min` / `core::cmp::max`
    if core::cmp::min(15i64, 9i64) != 9 { return false; }
    if core::cmp::max(15i64, 9i64) != 15 { return false; }

    // Integer methods: `pow`, `wrapping_neg`, `count_ones`, `leading_ones`, `to_le_bytes`, `from_le_bytes`
    if 3u32.pow(4) != 81u32 { return false; }
    if 5i32.wrapping_neg() != -5i32 { return false; }
    if 0b1011_0101u32.count_ones() != 5u32 { return false; }
    if 0xF000_0000u32.leading_ones() != 4u32 { return false; }

    let le: [u8; 4] = 0x1234_5678u32.to_le_bytes();
    if le[0] != 0x78 || le[1] != 0x56 || le[2] != 0x34 || le[3] != 0x12 { return false; }
    if u32::from_le_bytes(le) != 0x1234_5678u32 { return false; }

    // `u8::is_ascii_digit`, `to_ascii_lowercase`
    if !b'7'.is_ascii_digit() || b'a'.is_ascii_digit() { return false; }
    if b'Z'.to_ascii_lowercase() != b'z' || b'm'.to_ascii_lowercase() != b'm' { return false; }

    // `u128` compound assignment (`<<=`, `^=`, `+=`)
    let mut big: u128 = 1u128;
    big <<= 8;
    big ^= 0x55u128;
    big += 11u128;
    // 256 ^ 85 = 341; 341 + 11 = 352
    big == 352u128
}

fn test_option_result_methods() -> bool {
    let mut o: Option<i64> = Some(20);
    if !o.is_some_and(|v| v == 20) { return false; }
    if o.is_some_and(|v| v == 99) { return false; }

    let r = o.as_ref();
    let Some(rv) = r else { return false; };
    if *rv != 20 { return false; }

    let taken = o.take();
    if o.is_some() { return false; }
    if taken.unwrap_or(0) != 20 { return false; }
    if o.unwrap_or(77) != 77 { return false; }
    if o.unwrap_or_default() != 0 { return false; }

    let mapped = Some(6i64).map(|x| x * 7);
    if mapped != Some(42) { return false; }

    let ok_r: Result<i64, i32> = Ok(10);
    let err_r: Result<i64, i32> = Err(5);
    if ok_r.unwrap_or(0) != 10 || err_r.unwrap_or(99) != 99 { return false; }

    let m1 = ok_r.map(|x| x + 5);
    if m1.unwrap_or(0) != 15 { return false; }
    let chained = m1.and_then(|x| if x > 10 { Ok(x * 2) } else { Err(-1) });
    if chained.ok() != Some(30) { return false; }
    if err_r.ok().is_some() { return false; }
    err_r.err() == Some(5)
}

fn test_iterator_pipeline() -> bool {
    let data: [i64; 6] = [1, 2, 3, 4, 5, 6];

    // `.iter()`, `.enumerate()`, `.rev()`, `.take()`, `.sum()`
    // rev: 6, 5, 4, 3, 2, 1 -> take(3): 6, 5, 4 -> sum = 15
    let s_rev: i64 = data.iter().rev().take(3).cloned().sum();
    if s_rev != 15 { return false; }

    let mut enum_acc: i64 = 0;
    for (i, v) in data.iter().enumerate() {
        enum_acc += (i as i64) * (*v);
    }
    // 0*1 + 1*2 + 2*3 + 3*4 + 4*5 + 5*6 = 70
    if enum_acc != 70 { return false; }

    // `.take_while()` + `.cloned()` + `.collect::<Vec<_>>()`
    let small: Vec<i64> = data.iter().cloned().take_while(|x| *x < 5).collect::<Vec<_>>();
    if small.len() != 4 || small[0] != 1 || small[3] != 4 { return false; }

    // `.filter_map()` + `.collect::<Vec<_>>()`
    let doubled_evens: Vec<i64> = data
        .iter()
        .filter_map(|x| if *x % 2 == 0 { Some(*x * 10) } else { None })
        .collect::<Vec<_>>();
    if doubled_evens.len() != 3 || doubled_evens[0] != 20 || doubled_evens[2] != 60 {
        return false;
    }

    // `.find()`
    let found = data.iter().cloned().find(|x| *x > 3);
    if found != Some(4) { return false; }

    // `.collect::<String>()`
    let chars_src = "AbC";
    let lowered: String = chars_src.chars().collect::<String>();
    lowered == "AbC"
}

fn test_slice_str_utf8_format_collections() -> bool {
    // `slice::split_first()`
    let arr: [i64; 4] = [10, 20, 30, 40];
    let sl_arr: &[i64] = &arr;
    let Some((first, rest)) = sl_arr.split_first() else { return false; };
    if *first != 10 || rest.len() != 3 || rest[0] != 20 || rest[2] != 40 {
        return false;
    }

    // `str::bytes()`, `str::chars()`, `str::split()`
    let mut bsum: u32 = 0;
    for b in "ABC".bytes() {
        bsum += b as u32;
    }
    if bsum != (65 + 66 + 67) { return false; }

    let mut ccount: usize = 0;
    for _c in "dew!".chars() {
        ccount += 1;
    }
    if ccount != 4 { return false; }

    let parts: Vec<&str> = "a,bb,ccc".split(',').collect::<Vec<_>>();
    if parts.len() != 3 || parts[0] != "a" || parts[1] != "bb" || parts[2] != "ccc" {
        return false;
    }

    // `str::from_utf8()` + `Utf8Error::{valid_up_to, error_len}`
    let valid_bytes: [u8; 3] = [b'o', b'k', b'!'];
    match core::str::from_utf8(&valid_bytes) {
        Ok(s) => {
            if s != "ok!" { return false; }
        }
        Err(_) => return false,
    }

    let bad_bytes: [u8; 4] = [b'a', b'b', 0xFF, b'c'];
    match core::str::from_utf8(&bad_bytes) {
        Ok(_) => return false,
        Err(e) => {
            if e.valid_up_to() != 2 { return false; }
            if e.error_len() != Some(1) { return false; }
        }
    }

    let trunc_bytes: [u8; 3] = [b'x', 0xE2, 0x82];
    match core::str::from_utf8(&trunc_bytes) {
        Ok(_) => return false,
        Err(e) => {
            if e.valid_up_to() != 1 { return false; }
            if e.error_len().is_some() { return false; }
        }
    }

    // `format!` with `{:02X}`, `{:08b}`, `{name}`
    let name = "dew";
    let formatted = format!("{:02X}-{:08b}-{name}", 10u8, 5u8);
    if formatted != "0A-00000101-dew" { return false; }

    // `Vec::resize()`
    let mut v = vec![1i64, 2];
    v.resize(5, 9);
    if v.len() != 5 || v[1] != 2 || v[2] != 9 || v[4] != 9 { return false; }
    v.resize(3, 0);
    if v.len() != 3 || v[2] != 9 { return false; }

    // `String::as_mut_vec()`
    let mut s = String::from("abc");
    unsafe {
        let bytes = s.as_mut_vec();
        bytes[0] = b'X';
        bytes.push(b'!');
    }
    if s != "Xbc!" { return false; }

    // `HashMap::entry().or_insert()`
    let mut hm: HashMap<i64, i64> = HashMap::new();
    let e1 = hm.entry(7).or_insert(100);
    *e1 += 5;
    let e2 = hm.entry(7).or_insert(999);
    *hm.entry(8).or_insert(42) += 1;
    if *e2 != 105 { return false; }
    let Some(v7) = hm.get(&7) else { return false; };
    let Some(v8) = hm.get(&8) else { return false; };
    v7 == 105 && v8 == 43
}

pub fn main() -> i32 {
    if !test_cfg_and_primitives() { return 1; }
    if !test_option_result_methods() { return 2; }
    if !test_iterator_pipeline() { return 3; }
    if !test_slice_str_utf8_format_collections() { return 4; }
    0
}
