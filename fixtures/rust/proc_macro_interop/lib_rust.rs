// Rust consumer invoking all 4 proc-macro kinds from Cargo crate `my-macros`
// (executed inside `FeCtVm`) in the same compilation unit as Dew/C/Zig/K1/Lean.
use my_macros::{SumFields, export_doubled, make_scale_fn, comptime_sum};

#[repr(Rust)]
#[derive(SumFields)]
pub struct Widget {
    pub a: u8,
    pub b: i64,
    pub c: u16,
    pub d: u8,
}

#[export_doubled]
pub fn compute_base(x: i64) -> i64 {
    x + 15i64
}

make_scale_fn!(scale_by_7, 7);

#[no_mangle]
pub extern "C" fn rust_pm_check(a: u8, b: i64, c: u16, d: u8) -> i64 {
    let w = Widget { a: a, b: b, c: c, d: d };
    let s = w.sum_fields();
    let dbl = compute_base_doubled(10i64);
    let sc = scale_by_7(6i64);
    let ct = comptime_sum!(10, 20, 12);
    s + dbl + sc + ct
}
