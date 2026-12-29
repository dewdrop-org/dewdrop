// Wave 5B-Polyglot negative regression test for H2-02-10:
// Reject `$( ... )` without `*`/`+`/`?` repetition operator in macro_rules! transcriber.

macro_rules! bad_rep {
    ($($x:expr),*) => {
        0 $( + $x )
    };
}

fn main() -> i32 {
    let v: i32 = bad_rep!(1, 2, 3);
    if v == 6 { return 1; }
    0
}
