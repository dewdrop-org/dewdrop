// Negative borrow-check test: overlapping `&mut s.a` and `&mut s` simultaneously live.
struct Pair { a: i64, b: i64 }

pub fn main() -> i32 {
    let mut s = Pair { a: 1, b: 2 };
    let ra = &mut s.a;
    let rs = &mut s;
    *ra = 10;
    rs.b = 20;
    0
}
