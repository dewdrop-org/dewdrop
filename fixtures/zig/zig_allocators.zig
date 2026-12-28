const std = @import("std");
const expect = std.testing.expect;
const expectEqual = std.testing.expectEqual;

fn allocAndFill(allocator: std.mem.Allocator, n: usize) !u64 {
    const buf = try allocator.alloc(u64, n);
    defer allocator.free(buf);
    var sum: u64 = 0;
    var i: usize = 0;
    while (i < n) : (i += 1) {
        buf[i] = i * 3 + 1;
        sum += buf[i];
    }
    return sum;
}

test "FixedBufferAllocator sits strictly in caller buffer with OOM" {
    var backing: [64]u8 = undefined;
    var fba = std.heap.FixedBufferAllocator.init(&backing);
    const alloc = fba.allocator();

    const s1 = try alloc.alloc(u8, 40);
    try expect(@intFromPtr(s1.ptr) >= @intFromPtr(&backing));
    try expect(@intFromPtr(s1.ptr) < @intFromPtr(&backing) + 64);

    // Overflowing the caller's buffer MUST return error.OutOfMemory, never spill to global heap
    const oom = alloc.alloc(u8, 40);
    try std.testing.expectError(error.OutOfMemory, oom);

    fba.reset();
    const s2 = try alloc.alloc(u8, 40);
    try expect(@intFromPtr(s2.ptr) == @intFromPtr(&backing));
}

test "Two ArenaAllocators sit in strictly isolated stacks" {
    var arena1 = std.heap.ArenaAllocator.init(std.heap.page_allocator);
    defer arena1.deinit();
    var arena2 = std.heap.ArenaAllocator.init(std.heap.page_allocator);
    defer arena2.deinit();

    const a1 = arena1.allocator();
    const a2 = arena2.allocator();

    const p1 = try a1.create(u64);
    const p2 = try a2.create(u64);
    try expect(@intFromPtr(p1) != @intFromPtr(p2));
    p1.* = 0x1111_2222_3333_4444;
    p2.* = 0xAAAA_BBBB_CCCC_DDDD;

    // Resetting arena1 must not disturb arena2's isolated stack
    _ = arena1.reset(.retain_capacity);
    try expectEqual(@as(u64, 0xAAAA_BBBB_CCCC_DDDD), p2.*);

    const sum = try allocAndFill(a1, 10);
    try expectEqual(@as(u64, 145), sum);
}

test "GeneralPurposeAllocator tracks leaks in its own isolated stack" {
    var gpa = std.heap.GeneralPurposeAllocator(.{}){};
    const alloc = gpa.allocator();
    const s = try alloc.alloc(u32, 8);
    s[0] = 42;
    s[7] = 99;
    try expectEqual(@as(u32, 42), s[0]);
    try expectEqual(@as(u32, 99), s[7]);
    alloc.free(s);
    try expect(gpa.deinit() == .ok);

    // Leak detection in a separate GPA instance
    var gpa2 = std.heap.GeneralPurposeAllocator(.{}){};
    const alloc2 = gpa2.allocator();
    _ = try alloc2.alloc(u8, 16);
    try expect(gpa2.deinit() == .leak);
}

test "asm volatile syscall lowers to zero-libc Linux syscall" {
    if (@import("builtin").os.tag == .linux) {
        const pid = asm volatile ("syscall"
            : [ret] "={rax}" (-> u64),
            : [number] "{rax}" (@as(u64, 39)),
            : .{ .rcx = true, .r11 = true, .memory = true });
        try expect(pid > 0);
    }
}
