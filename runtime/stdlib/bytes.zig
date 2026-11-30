const std = @import("std");
const mem = @import("memory.zig");
const checked = @import("../checked.zig");

export fn ds_bytes_reserve(output: u64, capacity: u32) callconv(mem.abi) bool {
    return checked.reserveByteView(output, capacity);
}

export fn ds_utf8_valid(input: u64) callconv(mem.abi) bool {
    const buffer = mem.Buffer.snapshot(input) orelse return false;
    defer buffer.deinit();
    return std.unicode.utf8ValidateSlice(buffer.bytes);
}
