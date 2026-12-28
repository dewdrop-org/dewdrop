const std = @import("std");

fn expect(ok: bool) void {
    if (!ok) unreachable;
}

const ComptimeFieldStruct = struct {
    a: i32,
    comptime b: i32 = 1234,
    comptime cap: fn () u64 = capImpl,

    fn capImpl() u64 {
        return 64;
    }
};

fn testGenericFnPtr() void {
    const S = struct {
        var ok = false;
        fn foo(x: anytype) void {
            ok = x;
        }
    };
    const fp = &S.foo;
    fp(true);
    expect(S.ok);
}

fn testEmptyBodySiblingFn() void {
    const S = struct {
        fn run() void {
            const bar: fn (anytype, anytype) void = emptyFn;
            _ = bar;
        }
        fn emptyFn(_: anytype, _: void) void {}
    };
    S.run();
}

fn testArgsTuple() void {
    const S = struct {
        fn Wrap(comptime F: type) type {
            const Args = std.meta.ArgsTuple(F);
            return struct {
                t: Args,
            };
        }
        const Inner = Wrap(fn (bool) void);
        const Outer = Wrap(fn (?Inner) void);
    };
    var c: S.Outer = undefined;
    c.t[0] = null;
    expect(c.t[0] == null);
}

fn bareTypeParamVec(Float: type, int: anytype) void {
    const float: Float = int;
    expect(float[0] == 123.0);
    expect(float[1] == 123.0);
}

fn testVectorOps() void {
    const vb: @Vector(4, bool) = .{ true, false, true, false };
    const inv = !vb;
    expect(inv[0] == false);
    expect(inv[1] == true);
    expect(inv[2] == false);
    expect(inv[3] == true);

    const bits: @Vector(3, u1) = @intFromBool(@Vector(3, bool){ true, false, true });
    expect(bits[0] == 1);
    expect(bits[1] == 0);
    expect(bits[2] == 1);

    const iv: @Vector(2, u24) = @splat(123);
    const fv: @Vector(2, f32) = iv;
    expect(fv[0] == 123.0);
    expect(fv[1] == 123.0);
    bareTypeParamVec(@Vector(2, f32), iv);

    var signed: @Vector(8, i32) = .{ -100, -1, 0, 1, 2, 3, 4, 100 };
    _ = &signed;
    const from_signed: @Vector(8, f32) = @floatFromInt(signed);
    expect(from_signed[0] == -100.0);
    expect(from_signed[7] == 100.0);
}

fn testComptimeFieldsAndOptParam() void {
    const S = struct {
        fn optParam(comptime x: ?comptime_int) comptime_int {
            return x.?;
        }
    };
    expect(S.optParam(42) == 42);

    var t: ComptimeFieldStruct = .{ .a = 7 };
    expect(t.a == 7);
    expect(t.b == 1234);
    expect(t.cap() == 64);
}

fn testInlineForBraceless() void {
    var acc: i32 = 0;
    inline for (0..4) |i| acc += @as(i32, i);
    expect(acc == 6);
}

pub fn main() void {
    testGenericFnPtr();
    testEmptyBodySiblingFn();
    testArgsTuple();
    testVectorOps();
    testComptimeFieldsAndOptParam();
    testInlineForBraceless();
}
