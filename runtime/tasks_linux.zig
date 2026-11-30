// The libc-free Linux runtime supplies its own guarded worker stacks.
const std = @import("std");
const linux = std.os.linux;
const platform = @import("platform.zig");

const guard_size = 65536;
const stack_size = 1024 * 1024;
const Entry = *const fn (usize) callconv(.c) u8;
var environment: ?[*:null]const ?[*:0]const u8 = null;

pub const Worker = extern struct {
    key: usize = 0, // The TLS base points to this field, which holds its own address on x86-64.
    tid: i32 = 0,
    mapping: ?[*]u8 = null,

    pub fn start(worker: *Worker, entry: Entry, index: usize) bool {
        const mapping = platform.reserve(guard_size + stack_size, false) orelse return false;
        if (!platform.commit(mapping + guard_size, stack_size, false)) {
            _ = platform.release(mapping, guard_size + stack_size);
            return false;
        }
        const key = @intFromPtr(worker);
        worker.* = .{ .key = key, .mapping = mapping };
        const flags = linux.CLONE.VM | linux.CLONE.FS | linux.CLONE.FILES | linux.CLONE.SIGHAND |
            linux.CLONE.THREAD | linux.CLONE.SYSVSEM | linux.CLONE.SETTLS |
            linux.CLONE.PARENT_SETTID | linux.CLONE.CHILD_CLEARTID;
        const result = linux.clone(entry, @intFromPtr(mapping + guard_size + stack_size), flags, index, &worker.tid, key, &worker.tid);
        if (linux.errno(result) == .SUCCESS) return true;
        _ = platform.release(mapping, guard_size + stack_size);
        worker.* = .{};
        return false;
    }

    pub fn join(worker: *Worker) bool {
        while (true) {
            const tid = @atomicLoad(i32, &worker.tid, .acquire);
            if (tid == 0) break;
            // The kernel clears CHILD_CLEARTID and wakes a shared futex.
            _ = linux.futex_3arg(&worker.tid, .{ .cmd = .WAIT, .private = false }, @bitCast(tid));
        }
        return platform.release(worker.mapping.?, guard_size + stack_size);
    }
};

pub fn wait(address: *const u32, expected: u32) void {
    _ = linux.futex_3arg(address, .{ .cmd = .WAIT, .private = true }, expected);
}

pub fn wake(address: *const u32, all: bool) void {
    _ = linux.futex_3arg(address, .{ .cmd = .WAKE, .private = true }, if (all) std.math.maxInt(i32) else 1);
}

pub fn setEnvironment(entries: [*:null]const ?[*:0]const u8) void {
    environment = entries;
}

pub fn environmentOption(name: [:0]const u8, buffer: []u8) []const u8 {
    const entries = environment orelse return "";
    var index: usize = 0;
    while (entries[index]) |entry| : (index += 1) {
        for (name, 0..) |byte, i| {
            if (entry[i] != byte) break;
        } else {
            if (entry[name.len] != '=') continue;
            const value = entry + name.len + 1;
            for (0..buffer.len) |length| {
                if (value[length] == 0) return value[0..length];
            }
            return "";
        }
    }
    return "";
}
