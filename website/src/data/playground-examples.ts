export interface PlaygroundExample {
  id: string;
  label: string;
  filename: string;
  description: string;
  code: string;
}

export const PLAYGROUND_EXAMPLES: PlaygroundExample[] = [
  {
    id: 'hello',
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
    id: 'formal-proof',
    label: 'Formal Proofs (--prove)',
    filename: 'verified_bounds.dew',
    description: 'First-class requires, returns, invariant, decreases, spec fn, lemma by bmc, and proof blocks (100% --prove-strict clean).',
    code: `spec fn doubled(x: U32) -> U32 {
    x + x
}

fn clamp_u32(x: U32, lo: U32, hi: U32) -> U32 {
    requires lo <= hi
    returns(res => res >= lo && res <= hi)
    if x < lo { return lo; }
    if x > hi { return hi; }
    x
}

fn count_to(n: U32) -> U32 {
    requires n <= 64u32
    returns(r => r <= 64u32)
    var i: U32 = 0u32
    while i < n {
        invariant i <= n
        decreases n - i
        i = i + 1u32
    }
    i
}

lemma doubled_bound(k: U32) {
    requires k < 64u32
    prove doubled(k) <= 126u32
    by bmc(64)
}

proof "clamp and doubled bounds hold" {
    let v = clamp_u32(100u32, 10u32, 50u32)
    prove v >= 10u32 && v <= 50u32
    prove doubled(21u32) == 42u32
}

pub fn main() -> U32 {
    returns(r => r == 0u32)
    let c = clamp_u32(100u32, 10u32, 50u32)
    let s = count_to(10u32)
    write("clamp(100, 10, 50) = "); log_u32(c)
    write("count_to(10)       = "); log_u32(s)
    0u32
}
`,
  },
  {
    id: 'borrows',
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
