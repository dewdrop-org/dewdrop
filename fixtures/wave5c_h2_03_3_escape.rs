// Regression test for H2-03-3: merging `out_param` with a local alloca must NOT suppress
// `is_param_ptr` and bypass `BORROW_ERR_ESCAPE_LOCAL`.
fn escape_merged<'a>(cond: bool, out_p: &mut &'a i32) {
    let mut local_slot: &i32 = &0;
    let x: i32 = 42;
    let dst = if cond { out_p } else { &mut local_slot };
    *dst = &x;
}

pub fn main() -> i32 {
    let mut r: &i32 = &1;
    escape_merged(true, &mut r);
    *r
}
