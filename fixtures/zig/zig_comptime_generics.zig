// Zig Frontend Comptime & Generics Fixture:
// Covers generic type constructors (`Pair(A, B)`, `Stack(T, N)`), comptime blocks
// evaluated through `fe_comptime.dew`'s DewIR SSA VM, `inline for` unrolling,
// type reflection (`@typeInfo`, `@hasField`, `@hasDecl`, `@field`), and generic
// functions (`fn max(comptime T: type, a: T, b: T) T`).

fn Pair(comptime A: type, comptime B: type) type {
    return struct {
        first: A,
        second: B,

        pub fn sumAsI64(self: *const @This()) i64 {
            return @as(i64, self.first) + @as(i64, self.second);
        }
    };
}

fn Stack(comptime T: type, comptime N: usize) type {
    return struct {
        items: [N]T,
        len: usize,

        pub fn init() @This() {
            return @This(){
                .items = undefined,
                .len = 0,
            };
        }

        pub fn push(self: *@This(), val: T) void {
            if (self.len < N) {
                self.items[self.len] = val;
                self.len += 1;
            }
        }

        pub fn pop(self: *@This()) ?T {
            if (self.len == 0) return null;
            self.len -= 1;
            return self.items[self.len];
        }
    };
}

fn max(comptime T: type, a: T, b: T) T {
    return if (a > b) a else b;
}

const IntPair = Pair(i32, i64);
const SmallStack = Stack(i64, 8);

pub fn main() i32 {
    // 1. Generic type constructor Pair(i32, i64) + reflection
    if (!@hasField(IntPair, "first")) return 1;
    if (!@hasField(IntPair, "second")) return 2;
    if (@hasField(IntPair, "missing")) return 3;
    if (!@hasDecl(IntPair, "sumAsI64")) return 4;
    if (@typeInfo(IntPair).@"struct".fields.len != 2) return 5;

    const p = IntPair{ .first = 12, .second = 30 };
    if (@field(p, "first") != 12 or @field(p, "second") != 30) return 6;
    if (p.sumAsI64() != 42) return 7;

    // 2. Generic container Stack(i64, 8)
    var st = SmallStack{ .items = undefined, .len = 0 };
    st.push(10);
    st.push(20);
    st.push(30);
    const v1 = st.pop() orelse 0;
    const v2 = st.pop() orelse 0;
    if (v1 != 30 or v2 != 20 or st.len != 1) return 8;

    // 3. Comptime block evaluated via `fe_comptime.dew` SSA VM
    const fact6: i64 = comptime {
        var acc: i64 = 1;
        var k: i64 = 2;
        while (k <= 6) : (k += 1) {
            acc *= k;
        }
        acc
    };
    if (fact6 != 720) return 9;

    // 4. `inline for` compile-time unrolling
    var unrolled_sum: i64 = 0;
    inline for (.{ 1, 2, 4, 8, 16 }) |item| {
        unrolled_sum += item;
    }
    if (unrolled_sum != 31) return 10;

    // 5. Generic comptime function monomorphization
    const m1 = max(i32, 17, 42);
    const m2 = max(i64, 1000, 250);
    if (m1 != 42 or m2 != 1000) return 11;

    return 0;
}
