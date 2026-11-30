const std = @import("std");
const target = @import("builtin").target;
const wasm = target.cpu.arch == .wasm32;
const linux = target.os.tag == .linux;
const platform = if (wasm) @import("../wasm/platform.zig") else @import("../platform.zig");
const checked = @import("../checked.zig");

pub const abi = checked.dew_abi;
pub const invalid: u32 = std.math.maxInt(u32);
pub const max_bytes = 64 * 1024 * 1024;

pub const length = checked.dd_view_len;
pub const get = checked.dd_view_get;
pub const push = checked.dd_view_push;

const small_size = 4096;
const small_count = 3;
var small_buffers: [small_count][small_size]u8 = undefined;
var small_used: u8 = 0;

pub const Buffer = struct {
    bytes: []u8,
    extent: usize,
    small: u8 = std.math.maxInt(u8),

    pub fn init(size: usize) ?Buffer {
        if (size > max_bytes) return null;
        if (!wasm and size <= small_size) {
            for (&small_buffers, 0..) |*storage, index| {
                const bit = @as(u8, 1) << @intCast(index);
                if ((small_used & bit) == 0) {
                    small_used |= bit;
                    return .{ .bytes = storage[0..size], .extent = 0, .small = @intCast(index) };
                }
            }
        }
        var extent: usize = 65536;
        while (extent < size) extent *= 2;
        const p = if (wasm or linux)
            platform.allocateScratch(extent) orelse return null
        else address: {
            const reservation = platform.reserve(extent, false) orelse return null;
            if (!platform.commit(reservation, extent, false)) {
                _ = platform.release(reservation, extent);
                return null;
            }
            break :address reservation;
        };
        return .{ .bytes = p[0..size], .extent = extent };
    }

    pub fn deinit(self: Buffer) void {
        if (self.small != std.math.maxInt(u8)) {
            small_used &= ~(@as(u8, 1) << @intCast(self.small));
        } else if (wasm) {
            platform.freeScratch(self.bytes.ptr, self.extent);
        } else {
            _ = platform.release(self.bytes.ptr, self.extent);
        }
    }

    pub fn snapshot(reference: u64) ?Buffer {
        const buffer = init(length(reference)) orelse return null;
        for (buffer.bytes, 0..) |*byte, i| byte.* = @truncate(get(reference, @intCast(i)));
        return buffer;
    }
};

pub fn append(reference: u64, bytes: []const u8) void {
    for (bytes) |byte| _ = push(reference, byte);
}
