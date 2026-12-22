export type PlaygroundExampleGroup = 'tutorials' | 'proofs' | 'showcase';

export interface PlaygroundExampleGroupInfo {
  id: PlaygroundExampleGroup;
  label: string;
}

export const PLAYGROUND_EXAMPLE_GROUPS: PlaygroundExampleGroupInfo[] = [
  { id: 'tutorials', label: 'Tutorials — Data Types' },
  { id: 'proofs', label: 'Formal Verification (--prove / --prove-strict)' },
  { id: 'showcase', label: 'Language & Systems Showcase' },
];

export interface PlaygroundExample {
  id: string;
  group: PlaygroundExampleGroup;
  label: string;
  filename: string;
  description: string;
  defaultProve?: 'prove' | 'strict';
  code: string;
}

export const PLAYGROUND_EXAMPLES: PlaygroundExample[] = [
  // ── Tutorials — Data Types ────────────────────────────────────────────────
  {
    id: 'hello',
    group: 'tutorials',
    label: 'Hello, World',
    filename: 'hello.dew',
    description: 'Minimal entry point using the built-in playground write_ln helper.',
    code: `pub fn main() -> U32 {
    write_ln("Hello, world!")
    0
}
`,
  },
  {
    id: 'tut-scalars',
    group: 'tutorials',
    label: 'Tutorial 1: Scalars, Bits & Casts',
    filename: 'tutorial_scalars.dew',
    description: 'Signed/unsigned integers (U8..I64), F32/F64 floats, Bool, char/byte literals, and explicit zero-promotion casts.',
    code: `pub fn main() -> U32 {
    // Explicit fixed-width integers (no implicit numeric promotions in Dew)
    let byte: U8 = b'A'
    let signed_small: I8 = -12i8
    let port: U16 = 8080u16
    let count: U32 = 0x2Au32
    let mask: U32 = 0b1101_0011u32
    let wide: U64 = u64_from_u32(count) * 1_000_000u64

    // Explicit widening & bit packing
    let ascii_u32: U32 = u32_from_u8(byte)
    let signed_i32: I32 = i32_from_i8(signed_small)
    let packed: U64 = u32_pair(u32_from_u16(port), count)

    // IEEE-754 floats & booleans
    let pi: F64 = 3.14159265
    let radius: F64 = 2.0
    let area: F64 = pi * radius * radius
    let is_ok: Bool = ascii_u32 == 65u32 && (mask & 1u32) == 1u32

    write("b'A' as U32   = "); log_u32(ascii_u32)
    write("i8 -> i32     = "); log_i32(signed_i32)
    write("packed low/hi = "); write_u32(u32_low(packed)); write(" / "); log_u32(u32_high(packed))
    write("wide U64      = "); log_u64(wide)
    write("circle area   = "); log_f64(area)
    write("is_ok         = "); log_bool(is_ok)
    0
}
`,
  },
  {
    id: 'tut-strings',
    group: 'tutorials',
    label: 'Tutorial 2: String, StrView & Fixed Arrays',
    filename: 'tutorial_strings.dew',
    description: 'Immutable UTF-8 String, zero-copy StrView slicing, b"..." byte strings, and fixed-size [T; N] stack arrays.',
    code: `fn count_byte(view: StrView, needle: U8) -> U32 {
    var hits: U32 = 0u32
    var i: U32 = 0u32
    while i < view.len {
        if view[i] == needle {
            hits = hits + 1u32
        }
        i = i + 1u32
    }
    hits
}

fn sum_bytes(view: StrView) -> U32 {
    var acc: U32 = 0u32
    var i: U32 = 0u32
    while i < view.len {
        acc = acc + u32_from_u8(view[i])
        i = i + 1u32
    }
    acc
}

pub fn main() -> U32 {
    // String implicitly coerces to zero-copy StrView (ptr, len)
    let greeting: String = "dewdrop-lang"
    let prefix: StrView = greeting.slice(0u32, 7u32)
    let d_count = count_byte(prefix, b'd')

    // Fixed-size [U8; N] stack byte array (implicitly coerces to StrView!)
    let magic: [U8; 4] = b"DEW\x01"
    let magic_sum = sum_bytes(magic)

    write("greeting.len  = "); log_u32(greeting.len)
    write("'d' in prefix = "); log_u32(d_count)
    write("magic[3]      = "); log_u32(u32_from_u8(magic[3]))
    write("sum(magic)    = "); log_u32(magic_sum)
    0
}
`,
  },
  {
    id: 'tut-tuples-structs',
    group: 'tutorials',
    label: 'Tutorial 3: Tuples, Structs & Methods',
    filename: 'tutorial_structs.dew',
    description: 'Tuple destructuring, structs with newline/semicolon fields and mutability, named constructors, and Type::methods.',
    code: `struct Rect {
    mut width: U32
    mut height: U32
}

fn Rect::new(w: U32, h: U32) -> Rect {
    Rect::{ width: w; height: h }
}

fn Rect::area(r: &Rect) -> U32 {
    r.width * r.height
}

fn Rect::scale(r: &Rect, k: U32) -> Unit {
    r.width = r.width * k
    r.height = r.height * k
}

// Tuples group multiple return values without declaring a struct
fn divmod(a: U32, b: U32) -> (U32, U32) {
    guard b == 0u32 return (0u32, a)
    (a / b, a % b)
}

pub fn main() -> U32 {
    let box1 = Rect::new(6u32, 7u32)
    let before = box1.area()

    // Automatic Struct <-> &Struct dot-call receiver borrowing
    box1.scale(2u32)
    let after = box1.area()

    let (quot, rem) = divmod(after, 10u32)

    write("area before = "); log_u32(before)
    write("area after  = "); log_u32(after)
    write("after / 10  = "); write_u32(quot); write(" rem "); log_u32(rem)
    0
}
`,
  },
  {
    id: 'tut-enums-option',
    group: 'tutorials',
    label: 'Tutorial 4: Enums, Option & Result',
    filename: 'tutorial_enums.dew',
    description: 'Algebraic enums (unit, tuple, and named-field variants), built-in Option<T>/Result<T, E>, match, and `is` tests.',
    code: `enum Event {
    Tick
    Click(U32, U32)
    Resize { width: U32; height: U32 }
}

fn Event::weight(ev: Event) -> U32 {
    match ev {
        Tick => 1u32
        Click(x, y) => x + y
        Resize { width; height } => width * height
    }
}

fn parse_digit(ch: U8) -> Result<U32, U32> {
    if ch >= b'0' && ch <= b'9' {
        Ok(u32_from_u8(ch - b'0'))
    } else {
        Err(u32_from_u8(ch))
    }
}

fn find_first_even(xs: &Array<U32>) -> Option<U32> {
    for x in xs {
        if (x & 1u32) == 0u32 { return Some(x) }
    }
    None
}

pub fn main() -> U32 {
    let ev1 = Event::Click(12u32, 30u32)
    let ev2 = Event::Resize::{ width: 8u32; height: 5u32 }

    let nums: Array<U32> = [3u32, 7u32, 14u32, 21u32]
    let found = find_first_even(&nums)
    let has_even = found is Some(_)

    let parsed = match parse_digit(b'7') {
        Ok(d) => d
        Err(_) => 0u32
    }

    write("click weight  = "); log_u32(ev1.weight())
    write("resize weight = "); log_u32(ev2.weight())
    write("has_even      = "); log_bool(has_even)
    write("parsed '7'    = "); log_u32(parsed)
    0
}
`,
  },
  {
    id: 'tut-arrays-borrows',
    group: 'tutorials',
    label: 'Tutorial 5: Arrays, &T Borrows & Newtypes',
    filename: 'tutorial_arrays.dew',
    description: 'Growable Array<T>, zero-copy &Array<T> borrows, generational &T element refs, and opaque single-value newtypes.',
    code: `opaque enum Score {
    Score(U32)
}

fn Score::new(v: U32) -> Score { Score::Score(v) }
fn Score::get(s: Score) -> U32 {
    match s { Score(v) => v }
}

fn double_all(xs: &Array<U32>) -> Unit {
    var i: U32 = 0u32
    while i < xs.len {
        xs[i] = xs[i] * 2u32
        i = i + 1u32
    }
}

pub fn main() -> U32 {
    // Growable checked arrays (backed by O(1)-reclaimed activation scratch slots)
    let values: Array<U32> = [5u32, 10u32, 15u32]
    values.push(20u32)

    // Borrow element 1 with a generational checked handle &U32
    let second_ref: &U32 = &values[1]
    ref_set(second_ref, 12u32)

    // Zero-copy &Array<U32> mutation via dot-call auto-borrow
    values.double_all()

    var total: U32 = 0u32
    for v in values {
        total = total + v
    }

    let final_score = Score::new(total)
    write("values.len   = "); log_u32(values.len)
    write("values[1]    = "); log_u32(ref_get(second_ref))
    write("final_score  = "); log_u32(final_score.get())
    0
}
`,
  },

  // ── Formal Verification (--prove / --prove-strict) ────────────────────────
  {
    id: 'formal-proof',
    group: 'proofs',
    label: 'Proof 1 (Simple): Clamp & Safe Division',
    filename: 'proof_01_clamp.dew',
    description: 'First-class requires/returns contracts, K_CORE guard.zero elision in safe_div, spec fn, lemma by bmc, and proof blocks.',
    defaultProve: 'strict',
    code: `spec fn doubled(x: U32) -> U32 {
    x + x
}

// K_CORE proves b > 0 at every call site and elides guard.zero in SSA IR
fn safe_div(a: U32, b: U32) -> U32 {
    requires b > 0u32
    returns(q => q <= a)
    a / b
}

fn clamp_u32(x: U32, lo: U32, hi: U32) -> U32 {
    requires lo <= hi
    returns(res => res >= lo && res <= hi)
    if x < lo { return lo; }
    if x > hi { return hi; }
    x
}

lemma doubled_bound(k: U32) {
    requires k < 64u32
    prove doubled(k) <= 126u32
    by bmc(64)
}

proof "clamp, safe_div, and doubled hold" {
    let v = clamp_u32(100u32, 10u32, 50u32)
    prove v >= 10u32 && v <= 50u32
    prove safe_div(100u32, 4u32) == 25u32
    prove doubled(21u32) == 42u32
}

pub fn main() -> U32 {
    returns(r => r == 0u32)
    let c = clamp_u32(100u32, 10u32, 50u32)
    let q = safe_div(c, 5u32)
    write("clamp(100, 10, 50) = "); log_u32(c)
    write("safe_div(c, 5)     = "); log_u32(q)
    0u32
}
`,
  },
  {
    id: 'proof-loops',
    group: 'proofs',
    label: 'Proof 2 (Loops): Verified Array Sum & Bounds Elision',
    filename: 'proof_02_loops.dew',
    description: 'Loop invariants and decreasing termination measures enabling K_CORE bounds-check elision on array indexing (inspect SSA IR!).',
    defaultProve: 'strict',
    code: `// Toggle 'prove' ON vs OFF and inspect the SSA IR tab to see bounds checks vanish!
fn sum_array(xs: &Array<U32>) -> U32 {
    let n = xs.len
    var i: U32 = 0u32
    var acc: U32 = 0u32
    while i < n {
        invariant i <= n
        decreases n - i
        acc = acc + xs[i]
        i = i + 1u32
    }
    acc
}

fn count_above(xs: &Array<U32>, threshold: U32) -> U32 {
    returns(cnt => cnt <= xs.len)
    let n = xs.len
    var i: U32 = 0u32
    var hits: U32 = 0u32
    while i < n {
        invariant i <= n
        invariant hits <= i
        decreases n - i
        if xs[i] > threshold {
            hits = hits + 1u32
        }
        i = i + 1u32
    }
    hits
}

fn bounded_prefix_sum(xs: &Array<U32>, limit: U32) -> U32 {
    let n = xs.len
    let lim = if limit < n { limit } else { n }
    var i: U32 = 0u32
    var acc: U32 = 0u32
    while i < lim {
        invariant i <= lim
        decreases lim - i
        acc = acc + xs[i]
        i = i + 1u32
    }
    acc
}

pub fn main() -> U32 {
    returns(r => r == 0u32)
    let data: Array<U32> = [4u32, 12u32, 7u32, 25u32, 3u32, 18u32]
    let total = sum_array(&data)
    let above10 = count_above(&data, 10u32)
    let first3 = bounded_prefix_sum(&data, 3u32)

    write("sum(data)        = "); log_u32(total)
    write("count(> 10)      = "); log_u32(above10)
    write("prefix_sum(3)    = "); log_u32(first3)
    0u32
}
`,
  },
  {
    id: 'proof-recursion',
    group: 'proofs',
    label: 'Proof 3 (Recursion): Verified GCD & Binary Power',
    filename: 'proof_03_recursion.dew',
    description: 'Well-founded recursive termination proofs (`decreases`), modular arithmetic, and exhaustive BMC algebraic laws.',
    defaultProve: 'strict',
    code: `// Euclidean GCD: b strictly decreases on every recursive call (a % b < b)
recursive fn gcd(a: U32, b: U32) -> U32 {
    decreases b
    if b == 0u32 { return a; }
    gcd(b, a % b)
}

// Binary exponentiation modulo m: exp strictly halves each call
recursive fn pow_mod(base: U32, exp: U32, m: U32) -> U32 {
    requires m > 0u32
    requires m <= 4096u32
    decreases exp
    if exp == 0u32 { return 1u32 % m; }
    let half = pow_mod(base, exp >> 1u32, m)
    let sq = (half * half) % m
    if (exp & 1u32) == 1u32 {
        (sq * (base % m)) % m
    } else {
        sq
    }
}

lemma gcd_idempotent(n: U32) {
    requires n < 64u32
    prove gcd(n, n) == n
    by bmc(64)
}

lemma gcd_commutative_small(a: U32) {
    requires a < 32u32
    prove gcd(a, 12u32) == gcd(12u32, a)
    by bmc(32)
}

lemma pow_mod_fermat_p17(a: U32) {
    requires a >= 1u32 && a < 17u32
    prove pow_mod(a, 16u32, 17u32) == 1u32
    by bmc(17)
}

proof "concrete GCD and modular exponentiation" {
    prove gcd(1071u32, 462u32) == 21u32
    prove pow_mod(3u32, 10u32, 1000u32) == 49u32
}

pub fn main() -> U32 {
    returns(r => r == 0u32)
    let g = gcd(1071u32, 462u32)
    let p = pow_mod(3u32, 10u32, 1000u32)
    write("gcd(1071, 462)      = "); log_u32(g)
    write("3^10 mod 1000       = "); log_u32(p)
    0u32
}
`,
  },
  {
    id: 'proof-enum-contracts',
    group: 'proofs',
    label: 'Proof 4 (Advanced): Verified Enum Payload Contracts',
    filename: 'proof_04_enum_contracts.dew',
    description: 'Interprocedural K_CORE conditional enum payload facts: returning a verified index inside Hit(idx) elides caller bounds checks.',
    defaultProve: 'strict',
    code: `enum Lookup {
    Hit(U32)
    Miss
}

// K_CORE exports a conditional payload summary: when tag == Hit, payload < xs.len
fn find_key(xs: &Array<U32>, target: U32) -> Lookup {
    let n = xs.len
    var i: U32 = 0u32
    while i < n {
        invariant i <= n
        decreases n - i
        if xs[i] == target {
            return Lookup::Hit(i)
        }
        i = i + 1u32
    }
    Lookup::Miss
}

// Caller imports the K_CORE conditional fact via PF_IMPORT_CALL_FACT:
// inside the Hit(idx) branch, xs[idx] is statically proven in-bounds!
fn read_or_default(xs: &Array<U32>, target: U32, fallback: U32) -> U32 {
    prove xs.len == xs.len
    match find_key(xs, target) {
        Hit(idx) => xs[idx]
        Miss => fallback
    }
}

fn find_min_index(xs: &Array<U32>) -> Lookup {
    let n = xs.len
    if n == 0u32 {
        prove n == 0u32
        return Lookup::Miss
    }
    var best_idx: U32 = 0u32
    var best_val: U32 = xs[0]
    var i: U32 = 1u32
    while i < n {
        invariant i <= n
        invariant best_idx < n
        decreases n - i
        let cur = xs[i]
        if cur < best_val {
            best_val = cur
            best_idx = i
        }
        i = i + 1u32
    }
    Lookup::Hit(best_idx)
}

pub fn main() -> U32 {
    returns(r => r == 0u32)
    let table: Array<U32> = [42u32, 17u32, 99u32, 8u32, 55u32]
    let got = read_or_default(&table, 99u32, 0u32)
    let miss = read_or_default(&table, 123u32, 777u32)
    let min_val = match find_min_index(&table) {
        Hit(idx) => table[idx]
        Miss => 0u32
    }

    write("lookup 99   = "); log_u32(got)
    write("lookup 123  = "); log_u32(miss)
    write("min element = "); log_u32(min_val)
    0u32
}
`,
  },
  {
    id: 'proof-bitmask-codec',
    group: 'proofs',
    label: 'Proof 5 (Advanced): Bitset & Hex Codec Exhaustive BMC',
    filename: 'proof_05_bitmask_codec.dew',
    description: 'Exhaustive bounded model checking over all 64 bit positions and 128 ASCII bytes: bitset orthogonality, case-folding, and hex round-trips.',
    defaultProve: 'strict',
    code: `// 64-bit bitset primitives with exact shift preconditions
fn bit64(pos: U32) -> U64 {
    requires pos < 64u32
    prove pos < 64u32
    1u64 << u64_from_u32(pos)
}

fn test64(mask: U64, pos: U32) -> Bool {
    requires pos < 64u32
    prove pos < 64u32
    (mask & bit64(pos)) != 0u64
}

fn set64(mask: U64, pos: U32) -> U64 {
    requires pos < 64u32
    prove pos < 64u32
    mask | bit64(pos)
}

fn clear64(mask: U64, pos: U32) -> U64 {
    requires pos < 64u32
    prove pos < 64u32
    mask & (18446744073709551615u64 ^ bit64(pos))
}

// ASCII case folding & hexadecimal nibble codec
fn ascii_lower(b: U32) -> U32 {
    if b >= 65u32 && b <= 90u32 {
        let lo = b + 32u32
        prove lo >= 97u32 && lo <= 122u32
        lo
    } else {
        prove b == b
        b
    }
}

fn hex_encode_nibble(nibble: U32) -> U32 {
    requires nibble < 16u32
    returns(ch => (ch >= 48u32 && ch <= 57u32) || (ch >= 97u32 && ch <= 102u32))
    if nibble < 10u32 { 48u32 + nibble } else { 87u32 + nibble }
}

fn hex_decode_char(ch: U32) -> U32 {
    returns(v => v <= 15u32 || v == 255u32)
    let lo = ascii_lower(ch)
    if lo >= 48u32 && lo <= 57u32 { return lo - 48u32; }
    if lo >= 97u32 && lo <= 102u32 { return lo - 87u32; }
    255u32
}

// Exhaustive BMC proofs over the entire domain!
lemma bit64_nonzero(pos: U32) {
    requires pos < 64u32
    prove bit64(pos) != 0u64
    by bmc(64)
}

lemma bit64_set_exact(pos: U32) {
    requires pos < 64u32
    prove test64(set64(0u64, pos), pos)
    by bmc(64)
}

lemma bit64_clear_exact(pos: U32) {
    requires pos < 64u32
    prove !test64(18446744073709551615u64 ^ bit64(pos), pos)
    by bmc(64)
}

lemma ascii_lower_idempotent_all(b: U32) {
    requires b < 128u32
    prove ascii_lower(ascii_lower(b)) == ascii_lower(b)
    by bmc(128)
}

lemma hex_roundtrip_all_nibbles(n: U32) {
    requires n < 16u32
    prove hex_decode_char(hex_encode_nibble(n)) == n
    by bmc(16)
}

lemma hex_uppercase_matches_lowercase(n: U32) {
    requires n >= 10u32 && n < 16u32
    prove hex_decode_char(55u32 + n) == n
    by bmc(16)
}

proof "bitset and hex codec concrete sanity" {
    let m = set64(set64(0u64, 5u32), 63u32)
    prove test64(m, 5u32) && test64(m, 63u32) && !test64(m, 6u32)
    prove hex_encode_nibble(10u32) == 97u32
    prove hex_decode_char(65u32) == 10u32
}

pub fn main() -> U32 {
    returns(r => r == 0u32)
    var mask: U64 = 0u64
    mask = set64(mask, 3u32)
    mask = set64(mask, 12u32)
    mask = clear64(mask, 3u32)

    write("bit 12 set?  = "); log_bool(test64(mask, 12u32))
    write("bit 3 set?   = "); log_bool(test64(mask, 3u32))
    write("hex('F')     = "); log_u32(hex_decode_char(70u32))
    0u32
}
`,
  },
  {
    id: 'proof-vm-soundness',
    group: 'proofs',
    label: 'Proof 6 (Expert): Verified Ring Buffer & Mini-VM Soundness',
    filename: 'proof_06_vm_soundness.dew',
    description: 'Verified power-of-two ring buffer indexing plus a mini-VM type soundness & trap-law proof (Progress + Preservation, mirroring Dewdrop T1).',
    defaultProve: 'strict',
    code: `// ── Part A: Verified Power-of-Two Ring Buffer Indexing ────────────────────
const RING_CAP: U32 = 8u32
const RING_MASK: U32 = 7u32

spec fn ring_slot(head: U32, offset: U32) -> U32 {
    (head + offset) & RING_MASK
}

fn ring_push(buf: &Array<U32>, head: U32, count: U32, val: U32) -> U32 {
    requires count < RING_CAP
    returns(next_count => next_count <= RING_CAP)
    if buf.len < RING_CAP { return count; }
    let slot = (head + count) & RING_MASK
    prove slot < RING_CAP
    buf[slot] = val
    count + 1u32
}

fn ring_peek(buf: &Array<U32>, head: U32, count: U32) -> U32 {
    requires count > 0u32
    if buf.len < RING_CAP { return 0u32; }
    let slot = head & RING_MASK
    prove slot < RING_CAP
    buf[slot]
}

// ── Part B: Mini-VM Operational Semantics & T1-Style Soundness ────────────
// Opcodes: 0=Add, 1=Sub(saturating), 2=Div, 3=Mod
// Outcomes: err==0 normal value, err==10 div/rem-by-zero trap, err==99 stuck
// Part 2: Mini-VM step semantics with zero-allocation packed outcome (err << 8) | val
// opcodes: 0=ADD, 1=SUB_SAT, 2=DIV, 3=MOD
// err:     0=OK, 10=TRAP_DIV0, 99=STUCK_BAD_OP
fn vm_pack(err: U32, val: U32) -> U32 {
    requires err <= 99u32
    returns(code => code <= 25599u32)
    (err << 8u32) | (val & 255u32)
}

fn vm_err(code: U32) -> U32 {
    returns(e => e <= 16777215u32)
    code >> 8u32
}

fn vm_val(code: U32) -> U32 {
    returns(v => v <= 255u32)
    code & 255u32
}

spec fn vm_must_trap(op: U32, rhs: U32) -> Bool {
    (op == 2u32 || op == 3u32) && rhs == 0u32
}

spec fn vm_is_runtime_trap(err: U32) -> Bool {
    err == 10u32
}

spec fn vm_is_stuck(err: U32) -> Bool {
    err != 0u32 && !vm_is_runtime_trap(err)
}

fn vm_eval_step(op: U32, lhs: U32, rhs: U32) -> U32 {
    returns(code => code <= 25599u32)
    if op == 0u32 {
        return vm_pack(0u32, (lhs + rhs) & 255u32)
    }
    if op == 1u32 {
        let d = if lhs >= rhs { lhs - rhs } else { 0u32 }
        return vm_pack(0u32, d & 255u32)
    }
    if op == 2u32 {
        if rhs == 0u32 { return vm_pack(10u32, 0u32) }
        return vm_pack(0u32, (lhs / rhs) & 255u32)
    }
    if op == 3u32 {
        if rhs == 0u32 { return vm_pack(10u32, 0u32) }
        return vm_pack(0u32, (lhs % rhs) & 255u32)
    }
    vm_pack(99u32, 0u32)
}

// Theorem 1: Ring wrap-around always lands in [0, RING_CAP) and stays distinct for adjacent offsets
lemma ring_wrap_and_distinct(head: U32) {
    requires head < 64u32
    prove ring_slot(head, 0u32) < RING_CAP && ring_slot(head, 1u32) < RING_CAP && ring_slot(head, 0u32) != ring_slot(head, 1u32)
    by bmc(64)
}

// Theorem 2 (Progress & Exact Trap Law): Well-typed VM instructions NEVER get stuck;
// they trap (err==10) iff vm_must_trap(op, rhs), and otherwise preserve canonical 8-bit values!
lemma vm_progress_and_preservation_div_zero(op: U32) {
    requires op <= 3u32
    let r0 = vm_eval_step(op, 42u32, 0u32)
    let e0 = vm_err(r0)
    prove !vm_is_stuck(e0) && (vm_is_runtime_trap(e0) == vm_must_trap(op, 0u32)) && (e0 != 0u32 || vm_val(r0) <= 255u32)
    by bmc(4)
}

lemma vm_progress_and_preservation_rhs(rhs: U32) {
    requires rhs < 32u32
    let r_add = vm_eval_step(0u32, 200u32, rhs)
    let r_sub = vm_eval_step(1u32, 10u32, rhs)
    let r_div = vm_eval_step(2u32, 200u32, rhs)
    let r_mod = vm_eval_step(3u32, 200u32, rhs)
    let ok_add = !vm_is_stuck(vm_err(r_add)) && vm_err(r_add) == 0u32 && vm_val(r_add) <= 255u32
    let ok_sub = !vm_is_stuck(vm_err(r_sub)) && vm_err(r_sub) == 0u32 && vm_val(r_sub) <= 255u32
    let ok_div = !vm_is_stuck(vm_err(r_div)) && (vm_is_runtime_trap(vm_err(r_div)) == vm_must_trap(2u32, rhs))
    let ok_mod = !vm_is_stuck(vm_err(r_mod)) && (vm_is_runtime_trap(vm_err(r_mod)) == vm_must_trap(3u32, rhs))
    prove ok_add && ok_sub && ok_div && ok_mod
    by bmc(32)
}

// Theorem 3: Invalid opcodes are deterministically rejected as stuck (err == 99)
lemma vm_invalid_opcode_rejected(op: U32) {
    requires op >= 4u32 && op < 32u32
    let r = vm_eval_step(op, 10u32, 2u32)
    prove vm_is_stuck(vm_err(r)) && vm_err(r) == 99u32
    by bmc(32)
}

proof "end-to-end VM concrete checks" {
    let q = vm_eval_step(2u32, 100u32, 4u32)
    let t = vm_eval_step(2u32, 100u32, 0u32)
    prove vm_err(q) == 0u32 && vm_val(q) == 25u32
    prove vm_err(t) == 10u32
}

pub fn main() -> U32 {
    returns(r => r == 0u32)
    let ring: Array<U32> = [0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32]
    let r: &Array<U32> = &ring
    let head: U32 = 6u32
    var count: U32 = 0u32
    var pushed: U32 = 0u32
    while pushed < 3u32 {
        invariant pushed <= 3u32
        decreases 3u32 - pushed
        if r.len >= RING_CAP {
            if count < RING_CAP {
                count = ring_push(r, head, count, (pushed + 1u32) * 111u32)
            }
        }
        pushed = pushed + 1u32
    }
    if r.len >= RING_CAP {
        if count > 0u32 {
            let front = ring_peek(r, head, count)
            let step = vm_eval_step(2u32, front, 3u32)
            write("ring count  = "); log_u32(count)
            write("ring front  = "); log_u32(front)
            write("vm 111 / 3  = "); log_u32(vm_val(step))
        }
    }
    0u32
}
`,
  },

  // ── Language & Systems Showcase ───────────────────────────────────────────
  {
    id: 'borrows',
    group: 'showcase',
    label: '&T Borrows, Arrays & for',
    filename: 'borrows.dew',
    description: 'Checked &T references, zero-copy dot-call auto-borrowing, and top-of-function guards.',
    code: `fn push_copy(items: Array<U32>, value: U32) -> U32 {
    items.push(value)
}

// &Array<U32> borrows the caller's array with zero copy
fn fill_squares(dst: &Array<U32>, count: U32) -> U32 {
    guard count == 0 return 0
    var i: U32 = 1
    while i <= count {
        dst.push(i * i)
        i = i + 1
    }
    dst.len
}

pub fn main() -> U32 {
    let nums: Array<U32> = []
    // Dot-call auto-borrows owned Array<U32> -> &Array<U32> (zero copy)
    let filled = nums.fill_squares(6)
    let copy_len = push_copy(nums, 999)

    var sum: U32 = 0
    for sq in nums {
        sum = sum + sq
    }

    write("borrowed len = "); log_u32(filled)
    write("by-value len = "); log_u32(copy_len)
    write("sum of squares = "); log_u32(sum)
    0
}
`,
  },
  {
    id: 'float-arrays',
    group: 'showcase',
    label: 'Array<F64> Numeric Loops',
    filename: 'dot_f64.dew',
    description: 'Native Array<F64> storage, &Array<F64> borrows, and file-private local helpers.',
    code: `local fn scale_in_place(xs: &Array<F64>, factor: F64) -> Unit {
    guard xs.len == 0 return ()
    var i: U32 = 0
    while i < xs.len {
        xs[i] = xs[i] * factor
        i = i + 1
    }
}

local fn dot_f64(a: &Array<F64>, b: &Array<F64>) -> F64 {
    guard a.len != b.len return 0.0
    var acc: F64 = 0.0
    var i: U32 = 0
    while i < a.len {
        acc = acc + a[i] * b[i]
        i = i + 1
    }
    acc
}

pub fn main() -> U32 {
    let weights: Array<F64> = [0.5, 1.25, 2.0, 0.75]
    let samples: Array<F64> = [4.0, 8.0, 6.0, 12.0]

    weights.scale_in_place(2.0)
    let score = dot_f64(&weights, &samples)

    write("len   = "); log_u32(weights.len)
    write("dot64 = "); log_f64(score)
    0
}
`,
  },
  {
    id: 'local-newtypes',
    group: 'showcase',
    label: 'local & Opaque Newtypes',
    filename: 'units.dew',
    description: 'Zero-overhead thin opaque newtypes, file-private local helpers, and character literals.',
    code: `local const MAX_SPEED_MPS: U32 = 340

opaque enum Meters {
    Meters(U32)
}

local fn clamp_speed(v: U32) -> U32 {
    guard v > MAX_SPEED_MPS return MAX_SPEED_MPS
    v
}

fn Meters::new(raw: U32) -> Meters {
    Meters::Meters(clamp_speed(raw))
}

fn Meters::raw(m: Meters) -> U32 {
    match m {
        Meters(v) => v
    }
}

fn Meters::add(a: Meters, b: Meters) -> Meters {
    Meters::new(a.raw() + b.raw())
}

pub fn main() -> U32 {
    let leg1 = Meters::new(120)
    let leg2 = Meters::new(260)
    let total = leg1.add(leg2)
    let unit_code: U32 = 'm'

    write("clamped meters = "); log_u32(total.raw())
    write("ASCII 'm'      = "); log_u32(unit_code)
    0
}
`,
  },
  {
    id: 'struct-arrays',
    group: 'showcase',
    label: 'Struct Arrays & Methods',
    filename: 'points.dew',
    description: 'Structs owning growable Array<Point>, type-namespaced methods, and &Array<Point> borrows.',
    code: `struct Point {
    x: U32
    y: U32
}

struct Path {
    points: Array<Point>
    mut scale: U32
}

fn Point::new(x: U32, y: U32) -> Point {
    Point::{ x: x; y: y }
}

fn Point::manhattan(p: Point) -> U32 {
    p.x + p.y
}

fn sum_distances(points: &Array<Point>) -> U32 {
    guard points.len == 0 return 0
    var total: U32 = 0
    for p in points {
        total = total + p.manhattan()
    }
    total
}

fn Path::total_score(path: Path) -> U32 {
    path.points.sum_distances() * path.scale
}

pub fn main() -> U32 {
    let route = Path::{
        points: [Point::new(3, 4), Point::new(5, 12)]
        scale: 1
    }
    route.points.push(Point::new(8, 10))

    let dist = route.points.sum_distances()
    let score = route.total_score()
    write("points = "); log_u32(route.points.len)
    write("dist   = "); log_u32(dist)
    write("score  = "); log_u32(score)
    0
}
`,
  },
  {
    id: 'impl-sort',
    group: 'showcase',
    label: '#impl & Generic Sort',
    filename: 'impl_sort.dew',
    description: 'Zero-vtable #impl(ord|eq|and|or) type methods, <T: ord> generic Array::sort, and &T comparisons.',
    code: `struct Task {
    priority: I32
    id: I32
}

#impl(ord)
pub fn Task::cmp(a: &Task, b: &Task) -> I32 {
    if a.priority < b.priority { return -1 }
    if a.priority > b.priority { return 1 }
    if a.id < b.id { -1 } else if a.id > b.id { 1 } else { 0 }
}

#impl(eq)
pub fn Task::eq(a: &Task, b: &Task) -> Bool {
    a.priority == b.priority && a.id == b.id
}

struct Perms {
    bits: U32
}

#impl(and)
pub fn Perms::and(a: &Perms, b: &Perms) -> Perms {
    Perms::{ bits: a.bits & b.bits }
}

#impl(or)
pub fn Perms::or(a: &Perms, b: &Perms) -> Perms {
    Perms::{ bits: a.bits | b.bits }
}

fn Array::sort<T: ord>(items: &Array<T>) -> U32 {
    var i: U32 = 1
    while i < items.len {
        let key = items[i]
        var j = i
        while j > 0 {
            let prev = items[j - 1]
            if Ord::cmp(key, prev) >= 0 { break }
            items[j] = prev
            j = j - 1
        }
        items[j] = key
        i = i + 1
    }
    items.len
}

fn mask_both<T: and + or>(a: T, b: T, mask: T) -> T {
    (a | b) & mask
}

pub fn main() -> U32 {
    let tasks: Array<Task> = [
        Task::{ priority: 3; id: 10 },
        Task::{ priority: 1; id: 22 },
        Task::{ priority: 1; id: 5 },
        Task::{ priority: 2; id: 7 }
    ]
    let _ = tasks.sort()

    // Works on built-in scalars too, plus direct &T reference comparisons
    let nums: Array<I32> = [42, -3, 19, 0]
    let _ = nums.sort()
    let t0 = tasks[0]
    let t1 = tasks[1]

    let read = Perms::{ bits: 0b0100 }
    let write_p = Perms::{ bits: 0b0010 }
    let allowed = mask_both(read, write_p, Perms::{ bits: 0b0101 })

    write("first task id = "); log_i32(t0.id)
    write("&t0 < &t1     = "); log_bool(&t0 < &t1)
    write("min num       = "); log_i32(nums[0])
    write("masked perms  = "); log_u32(allowed.bits)
    0
}
`,
  },
  {
    id: 'guards',
    group: 'showcase',
    label: 'Guards & Structs',
    filename: 'guards.dew',
    description: 'Top-of-function guard preconditions paired with mutable struct fields.',
    code: `struct Vec2 {
    mut x: U32
    y: U32
}

fn Vec2::new(x: U32, y: U32) -> Vec2 {
    Vec2::{ x: x; y: y }
}

fn divide_or_zero(a: U32, b: U32) -> U32 {
    guard b == 0 return 0
    a / b
}

pub fn main() -> U32 {
    let p = Vec2::new(20, 22)
    let safe_zero = divide_or_zero(100, 0)
    let quotient = divide_or_zero(126, 3)

    p.x = p.x + quotient
    write("100 / 0 = "); log_u32(safe_zero)
    write("126 / 3 = "); log_u32(quotient)
    write("Vec2("); write_u32(p.x); write(", "); write_u32(p.y); write_ln(")")
    0
}
`,
  },
  {
    id: 'enums',
    group: 'showcase',
    label: 'Enums, Match & Array<Enum>',
    filename: 'shapes.dew',
    description: 'Exhaustive pattern matching over tagged enums stored inline in Array<Shape>.',
    code: `enum Shape {
    Empty
    Circle(U32)
    Rect { width: U32; height: U32 }
}

fn Shape::area(s: Shape) -> U32 {
    match s {
        Empty => 0
        Circle(r) => r * r * 3
        Rect { width; height } => width * height
    }
}

fn safe_div(a: U32, b: U32) -> Option<U32> {
    guard b == 0 return None
    Some(a / b)
}

pub fn main() -> U32 {
    let shapes: Array<Shape> = [
        Shape::Circle(5),
        Shape::Rect::{ width: 6; height: 7 },
        Shape::Empty,
    ]
    var total: U32 = 0
    for s in shapes {
        total = total + s.area()
    }
    let avg = match safe_div(total, 3) {
        Some(v) => v
        None => 0
    }

    write("shapes = "); log_u32(shapes.len)
    write("total  = "); log_u32(total)
    write("ratio  = "); log_u32(avg)
    0
}
`,
  },
  {
    id: 'dot-calls',
    group: 'showcase',
    label: 'Type Methods & Dot Chains',
    filename: 'chains.dew',
    description: 'Type-namespaced methods chained across multiple lines with generic turbofish calls.',
    code: `struct Vec2 {
    x: U32
    y: U32
}

fn Vec2::new(x: U32, y: U32) -> Vec2 {
    Vec2::{ x: x; y: y }
}

fn Vec2::translate(v: Vec2, dx: U32, dy: U32) -> Vec2 {
    Vec2::{ x: v.x + dx; y: v.y + dy }
}

fn Vec2::scale(v: Vec2, k: U32) -> Vec2 {
    Vec2::{ x: v.x * k; y: v.y * k }
}

fn Vec2::manhattan(v: Vec2) -> U32 {
    v.x + v.y
}

fn identity<t>(x: t) -> t {
    x
}

pub fn main() -> U32 {
    let dist = Vec2::new(3, 4)
        .translate(2, 1)
        .scale(4)
        .manhattan()
        .identity::<U32>()

    write("manhattan = "); log_u32(dist)
    0
}
`,
  },
  {
    id: 'simd',
    group: 'showcase',
    label: '128-bit SIMD',
    filename: 'simd.dew',
    description: 'Portable 128-bit SIMD intrinsics lowering to AVX2, NEON, RVV, and Wasm SIMD.',
    code: `fn make_vec4(a: U32, b: U32, c: U32, d: U32) -> U32x4 {
    let v0 = simd_splat::<U32x4>(a)
    let v1 = simd_replace(v0, 1, b)
    let v2 = simd_replace(v1, 2, c)
    simd_replace(v2, 3, d)
}

fn dot4(a: U32x4, b: U32x4) -> U32 {
    simd_sum(simd_mul(a, b))
}

pub fn main() -> U32 {
    let lhs = make_vec4(2, 4, 6, 8)
    let rhs = make_vec4(1, 3, 5, 7)
    let sum = simd_add(lhs, rhs)
    let dp = dot4(lhs, rhs)

    write("lane 2 = "); log_u32(simd_extract(sum, 2))
    write("dot4   = "); log_u32(dp)
    0
}
`,
  },
  {
    id: 'recursion',
    group: 'showcase',
    label: 'Recursion & Depth Guard',
    filename: 'recursion.dew',
    description: 'Opt-in recursive fn with 256-frame depth safety, tail-call optimization, and guards.',
    code: `recursive fn fib(n: U32) -> U32 {
    guard n <= 1 return n
    fib(n - 1) + fib(n - 2)
}

recursive fn gcd(a: U32, b: U32) -> U32 {
    guard b == 0 return a
    gcd(b, a % b)
}

pub fn main() -> U32 {
    write("fib(12)        = "); log_u32(fib(12))
    write("gcd(1071, 462) = "); log_u32(gcd(1071, 462))
    0
}
`,
  },
  {
    id: 'refs',
    group: 'showcase',
    label: 'Generational &T Element Refs',
    filename: 'element_refs.dew',
    description: 'Checked element references (&U32) that survive array reallocation safely.',
    code: `fn bump(slot: &U32, delta: U32) -> U32 {
    let next = ref_get(slot) + delta
    ref_set(slot, next)
    next
}

pub fn main() -> U32 {
    let scores: Array<U32> = [10, 20, 30]
    let second = &scores[1]

    scores.push(40)
    scores.push(50)
    let updated = bump(second, 22)

    write("scores[1] = "); log_u32(updated)
    write("len       = "); log_u32(scores.len)
    0
}
`,
  },
  {
    id: 'traps',
    group: 'showcase',
    label: 'Safety Trap (Exit 70)',
    filename: 'safety_trap.dew',
    description: 'Deterministic trap exit code 70 on guard panic or bounds violation.',
    code: `fn checked_ratio(total: U32, buckets: U32) -> U32 {
    guard buckets == 0 panic
    total / buckets
}

pub fn main() -> U32 {
    write("100 / 4 = "); log_u32(checked_ratio(100, 4))

    // Change 0 -> 5 to finish cleanly
    checked_ratio(100, 0)
}
`,
  },
];

export function getPlaygroundExample(id: string | null | undefined): PlaygroundExample {
  return PLAYGROUND_EXAMPLES.find((ex) => ex.id === id) ?? PLAYGROUND_EXAMPLES[0];
}
