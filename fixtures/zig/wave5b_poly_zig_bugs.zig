// Wave 5B-Polyglot regression test for Zig frontend fixes:
// H2-02-4 (@atomicRmw on f80/f128 with .Add/.Sub/.Min/.Max/.Xchg)
// H2-02-12 (std.fmt.parseInt(i0, ...) without bits_pi - 1 underflow)

const std = @import("std");

pub fn main() u8 {
    var x: f80 = 10.0;
    const old_add80 = @atomicRmw(f80, &x, .Add, 2.5, .seq_cst);
    if (old_add80 != 10.0 or x != 12.5) return 1;
    const old_sub80 = @atomicRmw(f80, &x, .Sub, 4.5, .seq_cst);
    if (old_sub80 != 12.5 or x != 8.0) return 2;
    const old_max80 = @atomicRmw(f80, &x, .Max, 20.0, .seq_cst);
    if (old_max80 != 8.0 or x != 20.0) return 3;
    const old_min80 = @atomicRmw(f80, &x, .Min, 3.0, .seq_cst);
    if (old_min80 != 20.0 or x != 3.0) return 4;

    var y: f128 = 100.0;
    const old_add128 = @atomicRmw(f128, &y, .Add, 25.5, .seq_cst);
    if (old_add128 != 100.0 or y != 125.5) return 5;
    const old_sub128 = @atomicRmw(f128, &y, .Sub, 0.5, .seq_cst);
    if (old_sub128 != 125.5 or y != 125.0) return 6;
    const old_min128 = @atomicRmw(f128, &y, .Min, 50.0, .seq_cst);
    if (old_min128 != 125.0 or y != 50.0) return 7;
    const old_max128 = @atomicRmw(f128, &y, .Max, 90.0, .seq_cst);
    if (old_max128 != 50.0 or y != 90.0) return 8;

    const p0 = std.fmt.parseInt(i0, "0", 10) catch return 9;
    if (p0 != 0) return 10;
    const p1_err = if (std.fmt.parseInt(i0, "1", 10)) |_| false else |_| true;
    if (!p1_err) return 11;
    return 0;
}
