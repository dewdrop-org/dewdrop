export type PlaygroundExampleGroup = 'polyglot' | 'languages' | 'tutorials' | 'proofs' | 'showcase';

export interface PlaygroundExampleGroupInfo {
  id: PlaygroundExampleGroup;
  label: string;
}

export const PLAYGROUND_EXAMPLE_GROUPS: PlaygroundExampleGroupInfo[] = [
  { id: 'polyglot', label: 'Polyglot Multi-Language Projects' },
  { id: 'languages', label: 'C99, Rust, Zig, Lean 4 & K1' },
  { id: 'tutorials', label: 'Dew Tutorials — Data Types' },
  { id: 'proofs', label: 'Formal Verification (--prove / --prove-strict)' },
  { id: 'showcase', label: 'Dew Language & Systems Showcase' },
];

export interface PlaygroundExample {
  id: string;
  group: PlaygroundExampleGroup;
  label: string;
  filename: string;
  description: string;
  defaultProve?: 'prove' | 'strict';
  code?: string;
  files?: Record<string, string>;
}

export function getExampleFiles(ex: PlaygroundExample): Record<string, string> {
  if (ex.files && Object.keys(ex.files).length > 0) {
    return { ...ex.files };
  }
  return { [ex.filename]: ex.code ?? '' };
}

export const PLAYGROUND_EXAMPLES: PlaygroundExample[] = [
  // ── Polyglot Multi-Language Projects ──────────────────────────────────────
  {
    id: 'polyglot-6lang',
    group: 'polyglot',
    label: '6-Language Interop (Dew + Rust + C99 + Zig + K1 + Lean 4)',
    filename: 'main.dew',
    description:
      'Compiles Dew, Rust, C99, Zig, K1, and Lean 4 in one flat DewIR unit sharing a single 16-byte #repr(rust) struct with zero marshaling.',
    files: {
      'main.dew': `// 6-Language #repr(rust) Compile-Time Interop Driver — Dew Side
// Links Dew + Rust + C99 + Zig + K1 + Lean 4 into ONE WebAssembly module!

#repr(rust)
struct SharedPacket {
    tag: U8;
    val: I64;
    small: U16;
    flags: U8;
}

pub fn main() -> I32 {
    write_ln("=== Dewdrop 6-Language #repr(rust) Interop ===");

    // Verify every frontend agrees on Rust's reordered 16-byte layout
    let dew_sz = sizeof::<SharedPacket>();
    let c_sz = c_sizeof_rust_packet();
    let zig_sz = zig_sizeof_rust_packet();
    let lean_sz = sizeof::<LeanRustPacket>();
    write("Layout sizes (Dew / C99 / Zig / Lean): ");
    write_u64(u64_from_usize(dew_sz)); write(" / ");
    write_i64(c_sz); write(" / ");
    write_u64(zig_sz); write(" / ");
    log_u64(u64_from_usize(lean_sz));

    // Allocate one SharedPacket and mutate it across all 6 languages!
    var pkt: SharedPacket = SharedPacket::{ tag: 0u8; val: 0i64; small: 0u16; flags: 0u8 };
    let ptr = addr_of_mut(pkt);

    // 1. Rust initializes: tag=1, val=10, small=20, flags=3 -> sum = 34
    rs_init_packet(ptr, 1u8, 10i64, 20u16, 3u8);
    let r_sum = rs_sum_packet(ptr);
    write("[Rust]   init & sum            = "); log_i64(r_sum);

    // 2. C99 reads via Rust, mutates via __attribute__((repr_rust)): sum = 147
    let c_before = c_inspect_and_bump_rust_packet(ptr);
    write("[C99]    before bump -> val    = "); write_i64(c_before); write(" -> "); log_i64(pkt.val);

    // 3. Zig calls Rust rs_bump_packet(p, 50) + mutates via extern "rust" struct: sum = 205
    let z_sum = zig_mutate_rust_packet(ptr);
    write("[Zig]    after extern mutate   = "); log_i64(z_sum);

    // 4. K1 reads all 4 fields via @repr(rust) and cross-checks against Rust
    let k_sum = k1_read_rust_packet(ptr);
    write("[K1]     @repr(rust) verified  = "); log_i64(k_sum);

    // 5. Lean 4 combines the result + Rust saturating u32 add
    let lean_v = lean_combine_with_rust(k_sum, 10i64);
    let sat = rs_sat_add_u32(4294967290u32, 100u32);
    write("[Lean 4] lean_combine(205, 10) = "); log_i64(lean_v);
    write("[Rust]   saturating_add u32    = "); log_u32(sat);

    if dew_sz != 16usize || c_sz != 16i64 || zig_sz != 16u64 || lean_sz != 16usize { return 1i32; }
    if r_sum != 34i64 || c_before != 34i64 || z_sum != 205i64 || k_sum != 205i64 || lean_v != 222i64 || sat != 4294967295u32 { return 2i32; }
    write_ln("All 6 frontends verified in 1 Wasm binary!");
    0i32
}
`,
      'src/packet.rs': `// Rust Side — #[repr(Rust)] reorders fields: val@0, small@8, tag@10, flags@11 (16 bytes)

#[repr(Rust)]
pub struct SharedPacket {
    pub tag: u8,
    pub val: i64,
    pub small: u16,
    pub flags: u8,
}

#[no_mangle]
pub extern "C" fn rs_init_packet(p: &mut SharedPacket, tag: u8, val: i64, small: u16, flags: u8) {
    p.tag = tag;
    p.val = val;
    p.small = small;
    p.flags = flags;
}

#[no_mangle]
pub extern "C" fn rs_sum_packet(p: &SharedPacket) -> i64 {
    p.val + (p.small as i64) + (p.tag as i64) + (p.flags as i64)
}

#[no_mangle]
pub extern "C" fn rs_bump_packet(p: &mut SharedPacket, delta: i64) {
    p.val += delta;
}

#[no_mangle]
pub extern "C" fn rs_sat_add_u32(a: u32, b: u32) -> u32 {
    a.saturating_add(b)
}
`,
      'src/inspect.c': `// C99 Side — __attribute__((repr_rust)) matches Rust's exact field layout

struct __attribute__((repr_rust)) SharedPacket {
    unsigned char tag;
    long long val;
    unsigned short small;
    unsigned char flags;
};

extern long long rs_sum_packet(const struct SharedPacket *p);

long long c_sizeof_rust_packet(void) {
    return (long long)sizeof(struct SharedPacket);
}

long long c_inspect_and_bump_rust_packet(struct SharedPacket *p) {
    long long before = rs_sum_packet(p);
    p->val += 100;
    p->small = (unsigned short)(p->small + 10);
    p->tag = (unsigned char)(p->tag + 1);
    p->flags = (unsigned char)(p->flags + 2);
    return before;
}
`,
      'src/mutate.zig': `// Zig 0.17.1 Side — extern "rust" struct matches Rust layout & calls into Rust

pub const SharedPacket = extern "rust" struct {
    tag: u8,
    val: i64,
    small: u16,
    flags: u8,
};

extern "c" fn rs_bump_packet(p: *SharedPacket, delta: i64) void;

export fn zig_sizeof_rust_packet() u64 {
    return @sizeOf(SharedPacket);
}

export fn zig_mutate_rust_packet(p: *SharedPacket) i64 {
    rs_bump_packet(p, 50);
    p.small = p.small +% 5;
    p.flags = p.flags +% 3;
    return p.val + @as(i64, p.small) + @as(i64, p.tag) + @as(i64, p.flags);
}
`,
      'src/verify.k1': `// K1 Side — @repr(rust) struct layout and compile-time extern call into Rust

@repr(rust)
type SharedPacket = {
  tag: u8,
  val: i64,
  small: u16,
  flags: u8
}

@extern("rs_sum_packet")
fn rs_sum_packet(p: *SharedPacket): i64

@export("k1_read_rust_packet")
fn k1_read_rust_packet(p: *SharedPacket): i64 {
  let s = rs_sum_packet(p)
  let v = p.val
  let sm = p.small.as[i64]()
  let t = p.tag.as[i64]()
  let fl = p.flags.as[i64]()
  if (v + sm + t + fl) == s { s } else { -1 }
}
`,
      'src/combine.lean': `-- Lean 4 Side — @[repr(rust)] structure and pure executable helper

@[repr(rust)]
structure LeanRustPacket where
  tag : UInt8
  val : Int64
  small : UInt16
  flags : UInt8

def lean_combine_with_rust (a : Int64) (b : Int64) : Int64 :=
  a + b + 7
`,
    },
  },
  {
    id: 'polyglot-lean-dew',
    group: 'polyglot',
    label: 'Lean 4 Proofs + Dew Consumer (--prove-strict)',
    filename: 'main.dew',
    description:
      'Proves arithmetic and bitvector theorems in Lean 4 (omega, bv_decide) and consumes both theorems and executable defs directly inside Dew.',
    defaultProve: 'strict',
    files: {
      'main.dew': `// Dew consumer of Lean 4 definitions and K_CORE-verified theorems.
// Hover or Ctrl+Click lean_add_one / lean_double_ge / lean_u32_xor_cancel!

lemma dew_uses_lean_double_ge(n: MathNat) {
    lean_double_ge(n)
    prove n + n >= n by linear
}

lemma dew_uses_lean_u32_xor_cancel(a: U32, b: U32) {
    lean_u32_xor_cancel(a, b)
    prove ((a ^ b) ^ b) == a by bitvec
}

proof "lean_add_one concrete check" {
    prove lean_add_one(41u64) == 42u64
}

pub fn main() -> U32 {
    returns(r => r == 0u32)
    let v = lean_add_one(41u64);
    let masked = (42u32 ^ 0x5A5A_A5A5u32) ^ 0x5A5A_A5A5u32;
    proof {
        lean_double_ge(MathNat::from(21u32))
        lean_u32_xor_cancel(42u32, 0x5A5A_A5A5u32)
        prove ((42u32 ^ 0x5A5A_A5A5u32) ^ 0x5A5A_A5A5u32) == 42u32 by bitvec
    }
    write("lean_add_one(41)   = "); log_u64(v);
    write("xor roundtrip(42)  = "); log_u32(masked);
    write_ln("K_CORE verified all Lean 4 + Dew obligations!");
    0u32
}
`,
      'proofs.lean': `-- Lean 4 provider module compiled in the same DewIR unit as main.dew.

def lean_add_one (x : UInt64) : UInt64 :=
  x + 1

theorem lean_double_ge (n : Nat) : n + n >= n := by
  omega

theorem lean_u32_xor_cancel (a : UInt32) (b : UInt32) : (a ^^^ b) ^^^ b = a := by
  bv_decide
`,
    },
  },
  {
    id: 'polyglot-c-rust-dew',
    group: 'polyglot',
    label: 'C99 + Rust + Dew Shared Header Project',
    filename: 'main.dew',
    description:
      'Declares struct Metrics once in include/metrics.h — Dew, C99, and Rust automatically share its exact #repr(C) type and byte layout with zero duplicate definitions.',
    files: {
      'main.dew': `// Polyglot C99 + Rust + Dew project: struct Metrics is declared ONLY ONCE
// in include/metrics.h — Dewdrop shares its type and #repr(C) layout automatically!

pub fn main() -> I32 {
    var m: Metrics = Metrics::{ count: 0i32; sum: 0i64 };
    let ptr = addr_of_mut(m);

    // C99 kernel accumulates scaled samples using include/metrics.h
    c_record_sample(ptr, 10i64);
    c_record_sample(ptr, 25i64);
    c_record_sample(ptr, 7i64);

    // Rust computes a saturating weighted score from the exact same struct
    let score = rs_weighted_score(ptr, 3i64);

    write("sizeof(Metrics) [auto C] = "); log_u64(u64_from_usize(sizeof::<Metrics>()));
    write("offsetof(sum)            = "); log_u64(u64_from_usize(offsetof::<Metrics>("sum")));
    write("samples recorded (C99)   = "); log_i32(m.count);
    write("scaled sum (C99)         = "); log_i64(m.sum);
    write("weighted score (Rust)    = "); log_i64(score);

    if sizeof::<Metrics>() != 16usize || offsetof::<Metrics>("sum") != 8usize { return 1i32; }
    if m.count != 3i32 || m.sum != 84i64 || score != 255i64 { return 2i32; }
    0i32
}
`,
      'include/metrics.h': `#pragma once
#include <stdint.h>

#define SAMPLE_SCALE 2

// Shared across C99, Dew, and Rust with automatic #repr(C) layout.
struct Metrics {
    int32_t count;
    int64_t sum;
};

void c_record_sample(struct Metrics *m, int64_t value);
`,
      'src/accumulate.c': `#include "metrics.h"

void c_record_sample(struct Metrics *m, int64_t value) {
    m->count += 1;
    m->sum += value * SAMPLE_SCALE;
}
`,
      'src/score.rs': `// Uses struct Metrics directly from include/metrics.h — no duplicate definition needed!

#[no_mangle]
pub extern "C" fn rs_weighted_score(m: &Metrics, weight: i64) -> i64 {
    m.sum.saturating_mul(weight).saturating_add(m.count as i64)
}
`,
    },
  },
  {
    id: 'polyglot-zig-dew',
    group: 'polyglot',
    label: 'Zig 0.17.1 + Dew Bidirectional Interop',
    filename: 'main.dew',
    description:
      'Bidirectional Zig <-> Dew interop: Dew calls Zig export functions, Zig calls back into Dew, and both share #repr(C) and #repr(zig) layouts.',
    files: {
      'main.dew': `// Bidirectional Zig <-> Dew Interop Driver

#repr(C)
struct Vec2 {
    x: I64;
    y: I64;
}

#repr(zig)
struct DewZigHeader {
    tag: U8;
    value: I64;
    flags: U8;
}

pub fn dew_scale_and_bias(val: I64, scale: I64, bias: I64) -> I64 {
    val * scale + bias
}

pub fn main() -> I32 {
    var a: Vec2 = Vec2::{ x: 3i64; y: 4i64 };
    var b: Vec2 = Vec2::{ x: 10i64; y: 20i64 };

    let dot = zig_dot_vec2(addr_of_mut(a), addr_of_mut(b));
    let rt = zig_roundtrip_dew(10i64);
    let zig_sz = zig_header_size();
    let dew_sz = sizeof::<DewZigHeader>();

    write("zig_dot_vec2((3,4),(10,20)) = "); log_i64(dot);
    write("zig_roundtrip_dew(10)       = "); log_i64(rt);
    write("#repr(zig) size (Dew / Zig) = "); write_u64(u64_from_usize(dew_sz)); write(" / "); log_u64(zig_sz);

    if dot != 110i64 || rt != 42i64 || dew_sz != 16usize || zig_sz != 16u64 { return 1i32; }
    0i32
}
`,
      'src/vector_math.zig': `// Zig 0.17.1 Library — exports functions to Dew & calls back into Dew

pub const Vec2 = extern struct {
    x: i64,
    y: i64,
};

pub const ZigPackedHeader = struct {
    tag: u8,
    value: i64,
    flags: u8,
};

extern "c" fn dew_scale_and_bias(val: i64, scale: i64, bias: i64) i64;

export fn zig_dot_vec2(a: *const Vec2, b: *const Vec2) i64 {
    return a.x * b.x + a.y * b.y;
}

export fn zig_roundtrip_dew(x: i64) i64 {
    const scaled = dew_scale_and_bias(x, 3, 7);
    return scaled +% 5;
}

export fn zig_header_size() u64 {
    return @sizeOf(ZigPackedHeader);
}
`,
    },
  },
  {
    id: 'polyglot-multifile-dew',
    group: 'polyglot',
    label: 'Multi-File Dew Package (Cross-File LSP)',
    filename: 'src/main.dew',
    description:
      'Flat multi-file Dew package demonstrating cross-file Go to Definition (F12 / Ctrl+Click), Hover, References, and Rename across files.',
    files: {
      'src/main.dew': `// Try F12 / Ctrl+Click or F2 Rename on Rect, area, or stats_sum!

pub fn main() -> U32 {
    let boxes: Array<Rect> = [
        Rect::new(4u32, 5u32),
        Rect::new(6u32, 7u32),
        Rect::new(3u32, 9u32),
    ]
    boxes[0].scale(2u32)

    let areas: Array<U32> = []
    for r in boxes {
        areas.push(r.area())
    }

    let total = stats_sum(&areas)
    let peak = stats_max(&areas)

    write("boxes       = "); log_u32(boxes.len)
    write("total area  = "); log_u32(total)
    write("largest box = "); log_u32(peak)
    0u32
}
`,
      'src/geometry.dew': `struct Rect {
    mut width: U32
    mut height: U32
}

fn Rect::new(w: U32, h: U32) -> Rect {
    Rect::{ width: w; height: h }
}

fn Rect::area(r: &Rect) -> U32 {
    r.width * r.height
}

fn Rect::scale(r: &Rect, factor: U32) -> Unit {
    r.width = r.width * factor
    r.height = r.height * factor
}
`,
      'src/stats.dew': `fn stats_sum(xs: &Array<U32>) -> U32 {
    var acc: U32 = 0u32
    for x in xs {
        acc = acc + x
    }
    acc
}

fn stats_max(xs: &Array<U32>) -> U32 {
    guard xs.len == 0u32 return 0u32
    var best = xs[0]
    var i: U32 = 1u32
    while i < xs.len {
        if xs[i] > best { best = xs[i] }
        i = i + 1u32
    }
    best
}
`,
    },
  },

  // ── Cross-language type sharing (verified with `dew run`) ──
  {
    id: 'polyglot-rust-enum-dew',
    group: 'polyglot',
    label: 'Rust Enums (C-like + Data-Carrying) Used Directly in Dew',
    filename: 'main.dew',
    description:
      'Color and Shape are declared only in Rust. Dew constructs them (including named-field variants), pattern-matches them, passes them into Rust by value, and lets Rust write a variant into Dew-owned storage.',
    files: {
      'main.dew': `// Rust enums used directly from Dew: \`Color\` and \`Shape\` are declared ONLY in
// src/shapes.rs. Dewdrop's cross-language type bridge shares their tags and
// payload layouts, so Dew can construct, match, and pass them with zero glue.

// A Dew function that pattern-matches a Rust-defined data-carrying enum.
fn perimeter(s: Shape) -> I64 {
    match s {
        Shape::Circle { r } => 6i64 * r
        Shape::Rect { w; h } => 2i64 * (w + h)
        Shape::Empty => 0i64
    }
}

fn color_code(c: Color) -> I64 {
    match c {
        Color::Red => 1i64
        Color::Green => 2i64
        Color::Blue => 3i64
    }
}

pub fn main() -> I32 {
    // 1. C-like enum: built in Dew, transformed in Rust, matched back in Dew
    let next = rs_next_color(Color::Blue);
    write("rs_next_color(Blue)  = Red, code "); log_i64(color_code(next));

    // 2. Data-carrying enum: built in Dew with named fields, consumed by Rust
    let rect = Shape::Rect::{ w: 6i64; h: 7i64 };
    let circle = Shape::Circle::{ r: 2i64 };
    let rect_area = rs_area(rect);
    let circle_area = rs_area(circle);
    write("rs_area(Rect 6x7)    = "); log_i64(rect_area);
    write("rs_area(Circle r=2)  = "); log_i64(circle_area);
    write("perimeter(Rect 6x7)  = "); log_i64(perimeter(rect));

    // 3. Rust writes a Rust variant into Dew-owned storage through a pointer
    var sq = Shape::Empty;
    rs_make_square(addr_of_mut(sq), 5i64);
    write("rs_make_square(5)    -> perimeter "); log_i64(perimeter(sq));

    if color_code(next) != 1i64 { return 1i32; }
    if rect_area != 42i64 || circle_area != 12i64 || perimeter(rect) != 26i64 { return 2i32; }
    if perimeter(sq) != 20i64 || rs_area(Shape::Empty) != 0i64 { return 3i32; }
    write_ln("Rust enums round-tripped through Dew!");
    0i32
}
`,
      'src/shapes.rs': `// The ONLY declarations of Color and Shape in this project.

pub enum Color {
    Red,
    Green,
    Blue,
}

pub enum Shape {
    Circle { r: i64 },
    Rect { w: i64, h: i64 },
    Empty,
}

#[no_mangle]
pub extern "C" fn rs_next_color(c: Color) -> Color {
    match c {
        Color::Red => Color::Green,
        Color::Green => Color::Blue,
        Color::Blue => Color::Red,
    }
}

#[no_mangle]
pub extern "C" fn rs_area(s: Shape) -> i64 {
    match s {
        Shape::Circle { r } => 3 * r * r,
        Shape::Rect { w, h } => w * h,
        Shape::Empty => 0,
    }
}

#[no_mangle]
pub extern "C" fn rs_make_square(out: &mut Shape, side: i64) {
    *out = Shape::Rect { w: side, h: side };
}
`,
    },
  },
  {
    id: 'polyglot-c-struct-zig',
    group: 'polyglot',
    label: 'C Struct from a Header Used Seamlessly in Zig',
    filename: 'main.c',
    description:
      'struct Rect is declared once in rect.h. Zig mutates its fields, passes the pointer back into C, and agrees on @sizeOf / @offsetOf with no Zig-side redeclaration.',
    files: {
      'main.c': `// A C99 program that hands its own struct to Zig code, which never
// redeclares it: src/grow.zig sees \`Rect\` straight from rect.h.
#include <stddef.h>
#include <stdio.h>
#include "rect.h"

// Implemented in src/grow.zig on top of the very same struct Rect.
void zig_grow(struct Rect *r, int32_t dw, int32_t dh);
int64_t zig_area_via_c(const struct Rect *r);
uint64_t zig_sizeof_rect(void);
uint64_t zig_offsetof_id(void);

int64_t c_rect_area(const struct Rect *r) {
    return (int64_t)r->w * (int64_t)r->h;
}

int main(void) {
    struct Rect r = { 4, 5, 99 };
    zig_grow(&r, 2, 2);  // Zig mutates fields of the C struct in place

    printf("after zig_grow       = %d x %d (id %lld)\\n", r.w, r.h, (long long)r.id);
    printf("zig_area_via_c       = %lld\\n", (long long)zig_area_via_c(&r));
    printf("sizeof   (C / Zig)   = %llu / %llu\\n",
           (unsigned long long)sizeof(struct Rect), (unsigned long long)zig_sizeof_rect());
    printf("offsetof id (C / Zig)= %llu / %llu\\n",
           (unsigned long long)offsetof(struct Rect, id), (unsigned long long)zig_offsetof_id());

    if (r.w != 6 || r.h != 7 || r.id != 99) return 1;
    if (zig_area_via_c(&r) != 42) return 2;
    if (zig_sizeof_rect() != sizeof(struct Rect) || zig_offsetof_id() != 8) return 3;
    printf("C struct shared with Zig, zero redeclarations!\\n");
    return 0;
}
`,
      'rect.h': `#pragma once
#include <stdint.h>

// Declared ONCE here. Zig uses \`Rect\` directly with this exact C layout.
struct Rect {
    int32_t w;
    int32_t h;
    int64_t id;
};

int64_t c_rect_area(const struct Rect *r);
`,
      'src/grow.zig': `// No \`Rect\` declaration here: Zig uses the C struct from rect.h directly.

extern "c" fn c_rect_area(r: *const Rect) i64;

export fn zig_grow(r: *Rect, dw: i32, dh: i32) void {
    r.w += dw;
    r.h += dh;
}

export fn zig_area_via_c(r: *const Rect) i64 {
    return c_rect_area(r); // pass the pointer straight back into C
}

export fn zig_sizeof_rect() u64 {
    return @sizeOf(Rect);
}

export fn zig_offsetof_id() u64 {
    return @offsetOf(Rect, "id");
}
`,
    },
  },
  {
    id: 'polyglot-zig-union-dew-rust',
    group: 'polyglot',
    label: 'Zig Enum + Tagged Union Consumed in Dew and Rust',
    filename: 'main.dew',
    description:
      'Op (enum(u8)) and Token (union(enum)) are declared only in Zig. Dew builds and matches Token values, and Rust switches over the same union and calls back into Zig.',
    files: {
      'main.dew': `// Zig's \`Op\` enum and \`Token\` tagged union are declared ONLY in src/token.zig.
// Dew builds and matches them natively; Rust (src/cost.rs) consumes them too.

// Dew pattern-matches the Zig tagged union, including its Zig-enum payload.
fn num_of(t: Token) -> I64 {
    match t {
        Token::num(n) => n
        Token::op(_) => 0i64
        Token::end => 0i64
    }
}

fn eval3(lhs: Token, op: Token, rhs: Token) -> I64 {
    match op {
        Token::op(o) => zig_apply(o, num_of(lhs), num_of(rhs))
        Token::num(_) => -1i64
        Token::end => -1i64
    }
}

pub fn main() -> I32 {
    // A Zig enum used as a plain Dew value
    let prod = zig_apply(Op::mul, 6i64, 7i64);
    write("zig_apply(mul, 6, 7)   = "); log_i64(prod);

    // Zig tagged-union values constructed in Dew: [50] [sub] [8]
    let diff = eval3(Token::num(50i64), Token::op(Op::sub), Token::num(8i64));
    write("eval3([50] [sub] [8])  = "); log_i64(diff);

    // Rust matches on the very same Zig union
    let c1 = rs_token_cost(Token::num(5i64));
    let c2 = rs_token_cost(Token::op(Op::mul));
    let c3 = rs_token_cost(Token::end);
    write("rs_token_cost(num 5)   = "); log_i64(c1);
    write("rs_token_cost(op mul)  = "); log_i64(c2);
    write("rs_token_cost(end)     = "); log_i64(c3);

    if prod != 42i64 || diff != 42i64 { return 1i32; }
    if c1 != 5i64 || c2 != 30i64 || c3 != -1i64 { return 2i32; }
    write_ln("Zig enum + tagged union shared by Dew and Rust!");
    0i32
}
`,
      'src/token.zig': `// The ONLY declarations of Op and Token in this project.

pub const Op = enum(u8) { add, sub, mul };

pub const Token = union(enum) {
    num: i64,
    op: Op,
    end,
};

export fn zig_apply(op: Op, a: i64, b: i64) i64 {
    return switch (op) {
        .add => a + b,
        .sub => a - b,
        .mul => a * b,
    };
}
`,
      'src/cost.rs': `// Rust consumes Zig's tagged union \`Token\` and enum \`Op\` with no redeclaration.

#[no_mangle]
pub extern "C" fn rs_token_cost(t: Token) -> i64 {
    match t {
        Token::num(n) => n,
        Token::op(o) => zig_apply(o, 10, 3),
        Token::end => -1,
    }
}
`,
    },
  },
  {
    id: 'polyglot-dew-struct-c-rust',
    group: 'polyglot',
    label: 'Dew #repr(C) Struct + Method Shared with C99 and Rust',
    filename: 'main.dew',
    description:
      'Account and its type-namespaced method live only in Dew. C99 mutates it through struct Account *, Rust through &mut Account, and sizeof agrees across all three.',
    files: {
      'main.dew': `// A Dew struct and its type-namespaced method, shared with C99 and Rust.
// \`Account\` is declared ONLY here: src/fee.c and src/interest.rs use it directly.

#repr(C)
struct Account {
    id: I64
    balance: I64
}

// Type-namespaced method, callable with dot syntax: \`acct.deposit(20i64)\`
fn Account::deposit(acct: Account, amount: I64) -> Account {
    Account::{ id: acct.id; balance: acct.balance + amount }
}

pub fn main() -> I32 {
    var acct: Account = Account::{ id: 7i64; balance: 100i64 };
    acct = acct.deposit(20i64);
    write("Dew  deposit(20)     = "); log_i64(acct.balance);

    // C99 mutates the Dew struct through \`struct Account *\`
    let after_fee = c_apply_fee(addr_of_mut(acct), 5i64);
    write("C99  apply_fee(5)    = "); log_i64(after_fee);

    // Rust mutates the same struct through \`&mut Account\`
    let interest = rs_add_interest(addr_of_mut(acct), 10i64);
    write("Rust add_interest    = +"); write_i64(interest); write(" -> "); log_i64(acct.balance);

    write("sizeof (Dew / C99)   = "); write_u64(u64_from_usize(sizeof::<Account>())); write(" / "); log_i64(c_account_size());

    if acct.id != 7i64 || after_fee != 115i64 || interest != 11i64 || acct.balance != 126i64 { return 1i32; }
    if sizeof::<Account>() != 16usize || c_account_size() != 16i64 { return 2i32; }
    write_ln("One Dew struct, three languages!");
    0i32
}
`,
      'src/fee.c': `// \`struct Account\` comes from main.dew: no header or redeclaration needed.
#include <stdint.h>

int64_t c_apply_fee(struct Account *a, int64_t fee) {
    a->balance -= fee;
    return a->balance;
}

int64_t c_account_size(void) {
    return (int64_t)sizeof(struct Account);
}
`,
      'src/interest.rs': `// \`Account\` comes from main.dew: no redeclaration needed.

#[no_mangle]
pub extern "C" fn rs_add_interest(a: &mut Account, percent: i64) -> i64 {
    let interest = a.balance * percent / 100;
    a.balance += interest;
    interest
}
`,
    },
  },
  {
    id: 'polyglot-lean-struct-dew',
    group: 'polyglot',
    label: 'Lean 4 Structure + Defs Consumed in Dew',
    filename: 'main.dew',
    description:
      'A Lean 4 structure Point is built with Dew named-field syntax and passed to Lean defs (manhattan, area, clampSub) compiled in the same unit.',
    files: {
      'main.dew': `// Lean 4 structures and defs consumed directly from Dew.
// \`Point\`, \`manhattan\`, \`area\`, and \`clampSub\` live ONLY in src/geometry.lean.

pub fn main() -> I32 {
    // Construct a Lean structure with Dew named-field syntax
    let p = Point::{ x: 3i64; y: 4i64 };
    let m = manhattan(p);
    let a = area(6i64, 7i64);
    let c1 = clampSub(10u32, 3u32);
    let c2 = clampSub(3u32, 10u32);

    write("manhattan {3, 4} = "); log_i64(m);
    write("area 6 7         = "); log_i64(a);
    write("clampSub 10 3    = "); log_u32(c1);
    write("clampSub 3 10    = "); log_u32(c2);
    write("sizeof Point     = "); log_u64(u64_from_usize(sizeof::<Point>()));

    if m != 7i64 || a != 42i64 || c1 != 7u32 || c2 != 0u32 { return 1i32; }
    if sizeof::<Point>() != 16usize { return 2i32; }
    write_ln("Lean 4 definitions running inside Dew!");
    0i32
}
`,
      'src/geometry.lean': `-- Lean 4 provider compiled in the same unit as main.dew.

structure Point where
  x : Int64
  y : Int64

def manhattan (p : Point) : Int64 :=
  p.x + p.y

def area (w : Int64) (h : Int64) : Int64 :=
  w * h

def clampSub (a b : UInt32) : UInt32 :=
  if a >= b then a - b else 0
`,
    },
  },
  {
    id: 'polyglot-c-union-rust-zig',
    group: 'polyglot',
    label: 'C Union Shared Between Rust (Writer) and Zig (Reader)',
    filename: 'main.c',
    description:
      'union Bits and struct Tagged are declared once in value.h. Rust stores a u64 through the union, Zig reads back the low 32-bit half, and C checks the high half.',
    files: {
      'main.c': `// Rust writes a C union, Zig reads it back: both see \`union Bits\` and
// \`struct Tagged\` straight from value.h.
#include <stdio.h>
#include "value.h"

void rs_store_u64(struct Tagged *t, uint64_t v);   // src/writer.rs
uint32_t zig_low_half(const struct Tagged *t);     // src/reader.zig
uint64_t zig_sizeof_tagged(void);                  // src/reader.zig

int main(void) {
    struct Tagged t = {0};
    rs_store_u64(&t, 0x000000010000002AULL);  // high word 1, low word 42

    printf("kind (set by Rust)     = %u\\n", t.kind);
    printf("low half (read by Zig) = %u\\n", zig_low_half(&t));
    printf("high half (read by C)  = %u\\n", t.bits.half[1]);
    printf("sizeof Tagged (C / Zig)= %llu / %llu\\n",
           (unsigned long long)sizeof(struct Tagged), (unsigned long long)zig_sizeof_tagged());

    if (t.kind != 1 || zig_low_half(&t) != 42 || t.bits.half[1] != 1) return 1;
    if (zig_sizeof_tagged() != sizeof(struct Tagged)) return 2;
    printf("C union shared by Rust and Zig!\\n");
    return 0;
}
`,
      'value.h': `#pragma once
#include <stdint.h>

// One C union, shared by Rust (writer) and Zig (reader) with no redeclaration.
union Bits {
    double f;
    uint64_t u;
    uint32_t half[2];
};

struct Tagged {
    uint32_t kind;
    union Bits bits;
};
`,
      'src/writer.rs': `// \`Tagged\` and its union field come from value.h: no redeclaration.

#[no_mangle]
pub extern "C" fn rs_store_u64(t: &mut Tagged, v: u64) {
    t.kind = 1;
    t.bits.u = v;
}
`,
      'src/reader.zig': `// \`Tagged\` and \`Bits\` come from value.h: no redeclaration.

export fn zig_low_half(t: *const Tagged) u32 {
    return t.bits.half[0];
}

export fn zig_sizeof_tagged() u64 {
    return @sizeOf(Tagged);
}
`,
    },
  },
  {
    id: 'polyglot-rust-c-zig-relay',
    group: 'polyglot',
    label: 'Rust Struct Relayed Through C99 into Zig',
    filename: 'main.dew',
    description:
      'Order is declared only in Rust. Rust fills it, C99 bumps a field and forwards the same pointer to Zig, and Dew drives the whole relay.',
    files: {
      'main.dew': `// A Rust struct relayed through C99 into Zig, driven from Dew.
// \`Order\` is declared ONLY in src/order.rs; C, Zig, and Dew all reuse it.

pub fn main() -> I32 {
    var order: Order = Order::{ qty: 0i32; price: 0i64 };

    // Rust fills the struct it owns the definition of
    rs_new_order(addr_of_mut(order), 5i32, 7i64);
    write("Rust new_order       = qty "); write_i32(order.qty); write(", price "); log_i64(order.price);

    // C bumps the quantity, then forwards the same pointer to Zig
    let total = c_relay_to_zig(addr_of_mut(order));
    write("C bump -> Zig total  = "); log_i64(total);
    write("qty seen by Dew      = "); log_i32(order.qty);

    if order.qty != 6i32 || order.price != 7i64 || total != 42i64 { return 1i32; }
    write_ln("Rust -> C99 -> Zig relay complete!");
    0i32
}
`,
      'src/order.rs': `// The ONLY declaration of Order in this project.

#[repr(C)]
pub struct Order {
    pub qty: i32,
    pub price: i64,
}

#[no_mangle]
pub extern "C" fn rs_new_order(o: &mut Order, qty: i32, price: i64) {
    o.qty = qty;
    o.price = price;
}
`,
      'src/relay.c': `// \`struct Order\` comes from src/order.rs: no header needed.
#include <stdint.h>

int64_t zig_total(const struct Order *o);  // src/total.zig

int64_t c_relay_to_zig(struct Order *o) {
    o->qty += 1;
    return zig_total(o);
}
`,
      'src/total.zig': `// \`Order\` comes from src/order.rs: no redeclaration.

export fn zig_total(o: *const Order) i64 {
    return @as(i64, o.qty) * o.price;
}
`,
    },
  },

  // ── C99, Rust, Zig, Lean 4 & K1 ───────────────────────────────────────────
  {
    id: 'lang-c99',
    group: 'languages',
    label: 'C99: Multi-File #include <stdio.h> & Pure-Dew libc',
    filename: 'main.c',
    description:
      'Compiles multi-file C99 with #include <stdio.h>, local headers, structs, and Dewdrop’s pure-Dew libc directly to WebAssembly.',
    files: {
      'main.c': `#include <stdio.h>
#include <stdint.h>
#include "vec.h"

int main(void) {
    struct Vec3 a = { 3, 4, 12 };
    struct Vec3 b = { 2, 5, 1 };

    int64_t dp = vec3_dot(&a, &b);
    int64_t n2 = vec3_norm_sq(&a);

    puts("=== C99 on Dewdrop (Pure-Dew libc) ===");
    printf("a = (%d, %d, %d)\\n", a.x, a.y, a.z);
    printf("b = (%d, %d, %d)\\n", b.x, b.y, b.z);
    printf("dot(a, b) = %lld\\n", (long long)dp);
    printf("|a|^2     = %lld (expected %d)\\n", (long long)n2, EXPECTED_NORM_SQ);
    return 0;
}
`,
      'include/vec.h': `#pragma once
#include <stdint.h>

#define EXPECTED_NORM_SQ 169

struct Vec3 {
    int32_t x;
    int32_t y;
    int32_t z;
};

int64_t vec3_dot(const struct Vec3 *a, const struct Vec3 *b);
int64_t vec3_norm_sq(const struct Vec3 *v);
`,
      'src/vec.c': `#include "vec.h"

int64_t vec3_dot(const struct Vec3 *a, const struct Vec3 *b) {
    return (int64_t)a->x * (int64_t)b->x
         + (int64_t)a->y * (int64_t)b->y
         + (int64_t)a->z * (int64_t)b->z;
}

int64_t vec3_norm_sq(const struct Vec3 *v) {
    return vec3_dot(v, v);
}
`,
    },
  },
  {
    id: 'lang-rust',
    group: 'languages',
    label: 'Rust: Vec, Structs, Borrow Checker & println!',
    filename: 'main.rs',
    description:
      'Zero-AST Rust frontend with SSA-tape NLL borrow checking, Vec, structs, impl methods, and println! compiled to WebAssembly.',
    files: {
      'main.rs': `// Compiled directly by Dewdrop's zero-AST Rust frontend + SSA-tape NLL borrow checker.

struct Stats {
    count: i64,
    sum: i64,
    max_val: i64,
}

impl Stats {
    fn from_slice(nums: &Vec<i64>) -> Stats {
        let mut sum: i64 = 0;
        let mut max_val: i64 = 0;
        let mut count: i64 = 0;
        for x in nums {
            let v = *x;
            sum += v;
            if count == 0 || v > max_val {
                max_val = v;
            }
            count += 1;
        }
        Stats { count, sum, max_val }
    }
}

fn main() {
    let mut values: Vec<i64> = Vec::new();
    values.push(14);
    values.push(27);
    values.push(9);
    values.push(42);
    values.push(18);

    let s = Stats::from_slice(&values);
    println!("=== Rust on Dewdrop Wasm ===");
    println!("count = {}", s.count);
    println!("sum   = {}", s.sum);
    println!("max   = {}", s.max_val);
}
`,
    },
  },
  {
    id: 'lang-zig',
    group: 'languages',
    label: 'Zig 0.17.1: Comptime Generics, Structs & Wrapping Math',
    filename: 'main.zig',
    description:
      'Zero-AST Zig 0.17.1 frontend with FeCtVm comptime type constructors, structs, switch, and wrapping arithmetic.',
    files: {
      'main.zig': `// Compiled directly by Dewdrop's zero-AST Zig 0.17.1 frontend & FeCtVm comptime engine.

extern "c" fn log_line_i64(tag: i32, value: i64) void;

fn Pair(comptime T: type) type {
    return struct {
        first: T,
        second: T,

        pub fn sum(self: @This()) T {
            return self.first +% self.second;
        }
    };
}

fn fib(n: i64) i64 {
    var a: i64 = 0;
    var b: i64 = 1;
    var i: i64 = 0;
    while (i < n) : (i += 1) {
        const next = a +% b;
        a = b;
        b = next;
    }
    return a;
}

pub fn main() i32 {
    const P = Pair(i64);
    const p = P{ .first = 19, .second = 23 };
    const f12 = fib(12);

    log_line_i64(1, p.sum());
    log_line_i64(2, f12);
    log_line_i64(3, @sizeOf(P));
    return 0;
}
`,
      'output.dew': `// Tiny Dew output bridge called from Zig via extern "c"
pub fn log_line_i64(tag: I32, value: I64) -> Unit {
    if tag == 1i32 {
        write("Pair(i64).sum() = "); log_i64(value);
    } else if tag == 2i32 {
        write("fib(12)         = "); log_i64(value);
    } else {
        write("@sizeOf(Pair)   = "); log_i64(value);
    }
}
`,
    },
  },
  {
    id: 'lang-lean',
    group: 'languages',
    label: 'Lean 4: Verified Executables (omega, bv_decide, ring)',
    filename: 'main.lean',
    description:
      'Standalone Lean 4 file verified strictly by Dewdrop’s K_CORE kernel (omega, bv_decide, ring) with zero external Lean binary.',
    defaultProve: 'strict',
    files: {
      'main.lean': `-- Standalone Lean 4 executable & proofs compiled directly by Dewdrop.

def add_scaled (x y : UInt32) : UInt32 :=
  x * 3 + y

def clamp_sub_u32 (a b : UInt32) : UInt32 :=
  if a >= b then a - b else 0

theorem add_scaled_linear (x y : Nat) : x * 3 + y = x + x + x + y := by
  omega

theorem xor_roundtrip_u32 (v k : UInt32) : (v ^^^ k) ^^^ k = v := by
  bv_decide

theorem diff_squares_check (a b : Int) : (a + b) * (a - b) = a * a - b * b := by
  ring

def main : UInt32 :=
  let base := add_scaled 12 10
  let adjusted := clamp_sub_u32 base 4
  adjusted
`,
    },
  },
  {
    id: 'lang-k1',
    group: 'languages',
    label: 'K1: Namespaces, Tagged Unions (either) & println',
    filename: 'main.k1',
    description:
      'Native zero-AST K1 frontend with namespaces, ns for T methods, compact tagged either unions, exhaustive pattern matching, and string interpolation.',
    files: {
      'main.k1': `// Compiled directly by Dewdrop's zero-AST K1 frontend to WebAssembly.

ns geom {
  type point = { x: int, y: int }

  ns for point {
    fn manhattan(self: point): int {
      let ax = if self.x < 0 { -self.x } else { self.x }
      let ay = if self.y < 0 { -self.y } else { self.y }
      ax + ay
    }
    fn translate(self: point, dx: int, dy: int): point {
      self | .{ x = self.x + dx, y = self.y + dy }
    }
  }
}

type shape = either {
  circle(f64),
  rect({ w: f64, h: f64 })
}

fn shape-area-x10(s: shape): int {
  let a = if s is {
    :circle(r) -> 3.0 * r * r,
    :rect(rc) -> rc.w * rc.h
  }
  (a * 10.0).to-int()
}

fn main(): i32 {
  let p = geom/point.{ x = -3, y = 4 }
  let p2 = p.translate(6, -1)

  let a1 = shape-area-x10(:circle 2.0)
  let a2 = shape-area-x10(:rect .{ w = 3.5, h = 2.0 })

  println("=== K1 on Dewdrop Wasm ===")
  println("manhattan(p)  = \${p.manhattan()}")
  println("manhattan(p2) = \${p2.manhattan()}")
  println("circle area*10 = $a1, rect area*10 = $a2")
  0
}
`,
    },
  },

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
