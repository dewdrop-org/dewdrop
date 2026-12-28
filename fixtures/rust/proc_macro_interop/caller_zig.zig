// 6-Language Proc-Macro Interop — Zig Side
const ZigWidget = extern "rust" struct {
    a: u8,
    b: i64,
    c: u16,
    d: u8,
};

extern fn pm_field_count_Widget() u32;
extern fn pm_sum_fields_Widget(w: *const ZigWidget) i64;
extern fn compute_base_doubled(x: i64) i64;
extern fn scale_by_7(x: i64) i64;

pub export fn zig_pm_check(a: u8, b: i64, c: u16, d: u8) i64 {
    const w = ZigWidget{ .a = a, .b = b, .c = c, .d = d };
    return @as(i64, @intCast(pm_field_count_Widget())) + pm_sum_fields_Widget(&w) +
        compute_base_doubled(10) + scale_by_7(6);
}
