use ws_core::{reexported_add, hidden_triple, bs_generated_scale};

pub fn app_pipeline(x: i64) -> i64 {
    let a = reexported_add(x, 5);
    let b = hidden_triple(a);
    bs_generated_scale(b)
}
