extern "host" fn root_commit(root: u32, pages: u32) bool;
extern "host" fn root_clear(root: u32, offset: u32, stride: u32) void;
extern "host" fn root_copy(root: u32, offset: u32, dest: [*]u8, stride: u32) void;
extern "host" fn entry_is_run() bool;
extern "host" fn entry_invoke(mode: u32) u32;
extern "host" fn entry_event(level: u32) u32;

const Iovec = extern struct { pointer: [*]const u8, length: u32 };
extern "os" fn write_chunk(fd: u32, vector: *const Iovec, written: *u32) i32;
extern "os" fn process_exit(status: u32) void;

pub const commitRoot = root_commit;
pub const clearRoot = root_clear;
pub const copyRoot = root_copy;
pub const hasRun = entry_is_run;
pub const invoke = entry_invoke;
pub const event = entry_event;

pub fn threadKey() usize {
    return 1;
}

pub fn write(fd: u32, bytes: []const u8) bool {
    var offset: usize = 0;
    while (offset < bytes.len) {
        const vector: Iovec = .{ .pointer = bytes[offset..].ptr, .length = bytes.len - offset };
        var written: u32 = 0;
        const result = write_chunk(fd, &vector, &written);
        if (result == 1) continue;
        if (result != 0 or written == 0 or written > vector.length) return false;
        offset += written;
    }
    return true;
}

pub fn exit(status: u32) noreturn {
    process_exit(status);
    unreachable;
}

// Freed blocks are reusable. Linear memory itself can grow but cannot shrink.
var free_scratch: [16]?[*]u8 = @splat(null);
const scratch_page = 65536;

fn scratchBin(size: usize) usize {
    return @intCast(@ctz(size / scratch_page));
}

pub fn allocateScratch(size: usize) ?[*]u8 {
    const bin = scratchBin(size);
    if (free_scratch[bin]) |buffer| {
        const next: *?[*]u8 = @ptrCast(@alignCast(buffer));
        free_scratch[bin] = next.*;
        return buffer;
    }
    const old = @wasmMemoryGrow(0, size / scratch_page);
    if (old < 0) return null;
    return @ptrFromInt(@as(usize, @intCast(old)) * scratch_page);
}

pub fn freeScratch(buffer: [*]u8, size: usize) void {
    const bin = scratchBin(size);
    const next: *?[*]u8 = @ptrCast(@alignCast(buffer));
    next.* = free_scratch[bin];
    free_scratch[bin] = buffer;
}
