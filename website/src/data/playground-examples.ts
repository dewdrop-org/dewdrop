export interface PlaygroundExample {
  id: string;
  label: string;
  filename: string;
  code: string;
}

export const PLAYGROUND_EXAMPLES: PlaygroundExample[] = [
  {
    id: 'hello',
    label: 'Hello, World',
    filename: 'hello.dew',
    code: `pub fn main() -> U32 {
    write_ln("Hello, world!")
    0
}
`,
  },
  {
    id: 'borrows',
    label: 'Borrows & Arrays',
    filename: 'borrows.dew',
    code: `fn push_copy(items: Array<U32>, value: U32) -> U32 {
    items.push(value)
}

fn fill_squares(dst: Ref<Array<U32>>, count: U32) -> U32 {
    guard count == 0 return 0
    var i: U32 = 1
    var sum: U32 = 0
    while i <= count {
        let sq = i * i
        dst.push(sq)
        sum = sum + sq
        i = i + 1
    }
    sum
}

pub fn main() -> U32 {
    let nums: Array<U32> = []
    let sum = fill_squares(&nums, 6)
    let copy_len = push_copy(nums, 999)

    write("borrowed len = "); log_u32(nums.len)
    write("by-value len = "); log_u32(copy_len)
    write("sum of squares = "); log_u32(sum)
    0
}
`,
  },
  {
    id: 'guards',
    label: 'Guards & Structs',
    filename: 'guards.dew',
    code: `struct Vec2 {
    mut x: U32
    y: U32
}

fn divide_or_zero(a: U32, b: U32) -> U32 {
    guard b == 0 return 0
    a / b
}

pub fn main() -> U32 {
    let p = Vec2::{ x: 20; y: 22 }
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
    label: 'Enums & Match',
    filename: 'shapes.dew',
    code: `enum Shape {
    Empty
    Circle(U32)
    Rect { width: U32; height: U32 }
}

fn area(s: Shape) -> U32 {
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
    let a = area(Shape::Circle(5))
    let b = area(Shape::Rect::{ width: 6; height: 7 })
    let avg = match safe_div(a + b, 3) {
        Some(v) => v
        None => 0
    }

    write("circle ~ "); log_u32(a)
    write("rect   = "); log_u32(b)
    write("ratio  = "); log_u32(avg)
    0
}
`,
  },
  {
    id: 'dot-calls',
    label: 'Generics & Dot Chains',
    filename: 'chains.dew',
    code: `struct Vec2 {
    x: U32
    y: U32
}

fn translate(v: Vec2, dx: U32, dy: U32) -> Vec2 {
    Vec2::{ x: v.x + dx; y: v.y + dy }
}

fn scale(v: Vec2, k: U32) -> Vec2 {
    Vec2::{ x: v.x * k; y: v.y * k }
}

fn manhattan(v: Vec2) -> U32 {
    v.x + v.y
}

fn identity<t>(x: t) -> t {
    x
}

pub fn main() -> U32 {
    let dist = Vec2::{ x: 3; y: 4 }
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
    label: 'Element Refs',
    filename: 'element_refs.dew',
    code: `fn bump(slot: Ref<U32>, delta: U32) -> U32 {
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
