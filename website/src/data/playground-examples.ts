export interface PlaygroundExample {
  id: string;
  label: string;
  filename: string;
  description: string;
  code: string;
}

export const PLAYGROUND_EXAMPLES: PlaygroundExample[] = [
  {
    id: 'guards',
    label: 'Function Guards & Structs',
    filename: 'guards.dew',
    description: 'Check inputs at the top of a function with guard, update a struct field, and log results.',
    code: `extern "env" { fn log_u32(val: U32) -> Unit = "log_u32"; }

struct Point {
    mut x: U32
    y: U32
}

fn divide_or_zero(a: U32, b: U32) -> U32 {
    guard b == 0 return 0
    a / b
}

pub fn main() -> U32 {
    let p = Point::{ x: 20; y: 22 }
    let safe_zero = divide_or_zero(100, 0)
    let quotient = divide_or_zero(126, 3)

    p.x = p.x + quotient
    log_u32(safe_zero)
    log_u32(quotient)
    log_u32(p.x + p.y)
    quotient
}
`,
  },
  {
    id: 'borrows',
    label: 'Checked Arrays & Borrowing',
    filename: 'borrows.dew',
    description: 'Compare passing an array by value against borrowing it in place with Ref<Array<U32>>.',
    code: `extern "env" { fn log_u32(val: U32) -> Unit = "log_u32"; }

fn push_copy(items: Array<U32>, value: U32) -> U32 {
    items.push(value)
}

fn push_scaled(dst: Ref<Array<U32>>, count: U32) -> U32 {
    guard count == 0 return 0
    var i: U32 = 0
    var total: U32 = 0
    while i < count {
        let v = i * 2
        dst.push(v)
        total = total + v
        i = i + 1
    }
    total
}

pub fn main() -> U32 {
    let items: Array<U32> = []
    let sum = push_scaled(&items, 16)
    let copy_len = push_copy(items, 999)

    // Original array is untouched by by-value copy (len stays 16)
    log_u32(items.len)
    log_u32(copy_len)
    log_u32(sum)
    sum
}
`,
  },
  {
    id: 'enums',
    label: 'Algebraic Enums & Match',
    filename: 'shapes.dew',
    description: 'Define tagged enum variants, return Option<U32>, and handle every case with match.',
    code: `extern "env" { fn log_u32(val: U32) -> Unit = "log_u32"; }

enum Shape {
    Empty
    Circle(U32)
    Rect { width: U32; height: U32 }
}

fn area_approx(s: Shape) -> U32 {
    match s {
        Empty => 0
        Circle(r) => r * r * 3
        Rect { width; height } => width * height
    }
}

fn safe_div(a: U32, b: U32) -> Option<U32> {
    if b == 0 {
        None
    } else {
        Some(a / b)
    }
}

pub fn main() -> U32 {
    let a = area_approx(Shape::Circle(5))
    let b = area_approx(Shape::Rect::{ width: 6; height: 7 })
    let ratio = match safe_div(a + b, 3) {
        Some(v) => v
        None => 0
    }

    log_u32(a)
    log_u32(b)
    log_u32(ratio)
    ratio
}
`,
  },
  {
    id: 'recursion',
    label: 'Explicit Recursion & Depth Guards',
    filename: 'recursion.dew',
    description: 'Opt into recursion with recursive fn, guarded by a bounded 256-frame depth limit.',
    code: `extern "env" { fn log_u32(val: U32) -> Unit = "log_u32"; }

recursive fn fib(n: U32) -> U32 {
    if n <= 1 {
        n
    } else {
        fib(n - 1) + fib(n - 2)
    }
}

recursive fn gcd(a: U32, b: U32) -> U32 {
    if b == 0 {
        a
    } else {
        gcd(b, a % b)
    }
}

pub fn main() -> U32 {
    let f12 = fib(12)
    let g = gcd(1071, 462)
    log_u32(f12)
    log_u32(g)
    f12 + g
}
`,
  },
  {
    id: 'refs',
    label: 'Generational Element Refs',
    filename: 'element_refs.dew',
    description: 'Mutate a single array element in place through a generational Ref<U32> handle.',
    code: `extern "env" { fn log_u32(val: U32) -> Unit = "log_u32"; }

fn add_to_ref(slot: Ref<U32>, delta: U32) -> U32 {
    let next = ref_get(slot) + delta
    ref_set(slot, next)
    next
}

pub fn main() -> U32 {
    let scores: Array<U32> = [10, 20, 30]
    let updated = add_to_ref(&scores[1], 22)

    log_u32(scores[0])
    log_u32(scores[1])
    log_u32(scores[2])
    updated
}
`,
  },
  {
    id: 'traps',
    label: 'Deterministic Safety Trap (Exit 70)',
    filename: 'safety_trap.dew',
    description: 'Trigger a guard panic and see how Dewdrop stops cleanly with exit code 70.',
    code: `extern "env" { fn log_u32(val: U32) -> Unit = "log_u32"; }

fn checked_ratio(total: U32, buckets: U32) -> U32 {
    guard buckets == 0 panic
    total / buckets
}

pub fn main() -> U32 {
    let ok = checked_ratio(100, 4)
    log_u32(ok)

    // Change 0 -> 5 to let the program finish cleanly!
    checked_ratio(100, 0)
}
`,
  },
  {
    id: 'dot-calls',
    label: 'First-Parameter Method Calls',
    filename: 'dot_calls.dew',
    description: 'Chain free functions with dot syntax across structs, generics, and checked borrows.',
    code: `extern "env" { fn log_u32(val: U32) -> Unit = "log_u32"; }

struct Vec2 {
    x: U32
    y: U32
}

fn translate(v: Vec2, dx: U32, dy: U32) -> Vec2 {
    Vec2::{ x: v.x + dx; y: v.y + dy }
}

fn manhattan(v: Vec2) -> U32 {
    v.x + v.y
}

fn identity<t>(x: t) -> t {
    x
}

fn append_val(items: Ref<Array<U32>>, value: U32) -> U32 {
    items.push(value)
}

pub fn main() -> U32 {
    let dist = Vec2::{ x: 10; y: 12 }
        .translate(8, 12)
        .manhattan()
        .identity::<U32>()

    let log: Array<U32> = []
    let view = &log
    let count = view.append_val(dist)

    log_u32(dist)
    log_u32(count)
    dist
}
`,
  },
];

export function getPlaygroundExample(id: string | null | undefined): PlaygroundExample {
  return PLAYGROUND_EXAMPLES.find((ex) => ex.id === id) ?? PLAYGROUND_EXAMPLES[0];
}
