// Wave 1 fixture: full zero-AST multi-arm `macro_rules!` (item, stmt, expr,
// repetitions, nested delimiters, recursion) and unified deep pattern matching
// (nested struct/tuple/enum/Option/Result/slice patterns, `@` bindings,
// or-patterns, range patterns, match guards, `if let`, `while let`, `let..else`,
// and destructuring `let`).

macro_rules! define_getters {
    ($($fn_name:ident => $val:expr),+ $(,)?) => {
        $(
            pub fn $fn_name() -> i64 {
                $val
            }
        )+
    };
}

define_getters!(
    macro_ten => 10,
    macro_twenty => 20,
    macro_answer => 42,
);

macro_rules! make_pair_struct {
    ($name:ident, $t1:ty, $t2:ty) => {
        pub struct $name {
            pub a: $t1,
            pub b: $t2,
        }
    };
}

make_pair_struct!(GenPair, i64, i64);

macro_rules! sum_all {
    () => { 0i64 };
    ($x:expr) => { $x };
    ($first:expr, $($rest:expr),+) => {
        $first + sum_all!($($rest),+)
    };
}

macro_rules! calc_op {
    ([add] ($a:expr, $b:expr)) => { $a + $b };
    ([mul] ($a:expr, $b:expr)) => { $a * $b };
    ([sub] ($a:expr, $b:expr)) => { $a - $b };
}

macro_rules! accum_stmt {
    ($acc:ident; $($v:expr),+) => {
        $(
            $acc = $acc + $v;
        )+
    };
}

#[derive(Copy, Clone)]
pub struct Point {
    pub x: i64,
    pub y: i64,
}

#[derive(Copy, Clone)]
pub struct Pair(pub i64, pub i64);

#[derive(Copy, Clone)]
pub enum Event {
    Empty,
    Click(i64),
    Move(Point),
    Tagged(i64, Point),
}

fn classify_event(ev: Event) -> i64 {
    match ev {
        Event::Empty => 0,
        Event::Click(n @ 1..=5) => n * 10,
        Event::Click(6 | 7 | 8) => 77,
        Event::Click(n) if n % 2 == 0 => n / 2,
        Event::Click(n) => n + 1000,
        Event::Move(Point { x: 0, y }) => y * 3,
        Event::Move(Point { x, y }) if x + y > 100 => x * 10 + y,
        Event::Move(Point { x, y }) => x + y,
        Event::Tagged(tag @ 1..=3, Point { x, y }) => tag * 100 + x + y,
        Event::Tagged(_, Point { x, .. }) => x,
    }
}

fn classify_slice(xs: &[i64]) -> i64 {
    match xs {
        [] => 0,
        [only] => only * 2,
        [a, b] => a + b * 10,
        [first, mid @ .., last] => first + last + (mid.len() as i64) * 100,
    }
}

fn extract_or_default(opt: Option<Point>) -> i64 {
    let Some(Point { x, y }) = opt else {
        return -99;
    };
    x * 10 + y
}

fn next_countdown(n: &mut i64) -> Option<i64> {
    if *n <= 0 {
        None
    } else {
        let cur = *n;
        *n = cur - 1;
        Some(cur)
    }
}

fn test_macros() -> bool {
    if macro_ten() != 10 || macro_twenty() != 20 || macro_answer() != 42 {
        return false;
    }
    let gp = GenPair { a: 7, b: 8 };
    if gp.a + gp.b != 15 {
        return false;
    }
    if sum_all!() != 0 {
        return false;
    }
    if sum_all!(9) != 9 {
        return false;
    }
    if sum_all!(1, 2, 3, 4, 5) != 15 {
        return false;
    }
    if calc_op!([add] (11, 13)) != 24 {
        return false;
    }
    if calc_op!([mul] (6, 7)) != 42 {
        return false;
    }
    if calc_op!([sub] (50, 8)) != 42 {
        return false;
    }
    let mut acc: i64 = 100;
    accum_stmt!(acc; 3, 5, 7, 11);
    acc == 126
}

fn test_patterns() -> bool {
    // 1. Destructuring `let` on structs, tuple structs, and nested tuples
    let p = Point { x: 4, y: 9 };
    let Point { x, y } = p;
    let Point { x: only_x, .. } = p;
    let Pair(pa, pb) = Pair(12, 30);
    let ((u, v), w) = ((3i64, 4i64), 5i64);
    if x + y != 13 || only_x != 4 || pa + pb != 42 || u + v + w != 12 {
        return false;
    }

    // 2. `let ... else`
    if extract_or_default(Some(Point { x: 3, y: 7 })) != 37 {
        return false;
    }
    if extract_or_default(None) != -99 {
        return false;
    }

    // 3. `if let` / `else if let` / `else`
    let o1: Option<Point> = None;
    let o2: Option<Point> = Some(Point { x: 5, y: 6 });
    let picked = if let Some(Point { x, y }) = o1 {
        x + y
    } else if let Some(Point { x, y }) = o2 {
        x * y
    } else {
        -1
    };
    if picked != 30 {
        return false;
    }

    // 4. `while let`
    let mut cur: i64 = 5;
    let mut total: i64 = 0;
    while let Some(v) = next_countdown(&mut cur) {
        total = total + v;
    }
    if total != 15 {
        return false;
    }

    // 5. Deep match + `@` + ranges + or-patterns + guards
    if classify_event(Event::Empty) != 0 { return false; }
    if classify_event(Event::Click(4)) != 40 { return false; }
    if classify_event(Event::Click(7)) != 77 { return false; }
    if classify_event(Event::Click(20)) != 10 { return false; }
    if classify_event(Event::Click(13)) != 1013 { return false; }
    if classify_event(Event::Move(Point { x: 0, y: 9 })) != 27 { return false; }
    if classify_event(Event::Move(Point { x: 60, y: 50 })) != 650 { return false; }
    if classify_event(Event::Move(Point { x: 6, y: 7 })) != 13 { return false; }
    if classify_event(Event::Tagged(2, Point { x: 10, y: 5 })) != 215 { return false; }
    if classify_event(Event::Tagged(9, Point { x: 88, y: 1 })) != 88 { return false; }

    // 6. Slice patterns including `mid @ ..` subslice binding
    let empty_arr: [i64; 0] = [];
    let one_arr: [i64; 1] = [21];
    let two_arr: [i64; 2] = [3, 4];
    let five_arr: [i64; 5] = [10, 20, 30, 40, 50];
    if classify_slice(&empty_arr) != 0 { return false; }
    if classify_slice(&one_arr) != 42 { return false; }
    if classify_slice(&two_arr) != 43 { return false; }
    if classify_slice(&five_arr) != 360 { return false; }

    true
}

pub fn main() -> i32 {
    if !test_macros() {
        return 1;
    }
    if !test_patterns() {
        return 2;
    }
    0
}
