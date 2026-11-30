const target = @import("builtin").target;
const wasm = target.cpu.arch == .wasm32;
const abi: @import("std").lang.CallingConvention =
    if (target.os.tag == .windows) .{ .x86_64_sysv = .{} } else .c;
const io = if (wasm) @import("wasm/platform.zig") else @import("platform.zig");
const input = if (wasm) @import("wasm/compiler_input.zig") else struct {
    extern fn dd_compiler_size() i64;
    extern fn dd_compiler_read_at(data: [*]u8, size: usize, offset: u64) isize;
    const size = dd_compiler_size;
    const readAt = dd_compiler_read_at;
};

const window_size = 65536;
const invalid = 0xffffffff;
var source_size: u32 = 0;
var window: [window_size]u8 = undefined;
var first: u32 = 0;
var extent: usize = 0;
var artifact: [16384]u8 = undefined;
var used: usize = 0;
var write_failed = false;
export var dh_requested_target: u32 = 0;

export fn dh_compiler_target() callconv(abi) u32 {
    return if (wasm) input.target() else dh_requested_target;
}

fn diagnostic(message: []const u8) void {
    _ = io.write(2, message);
}

export fn dh_source_length() callconv(abi) u32 {
    const size = input.size();
    if (size < 0 or size >= invalid) {
        diagnostic(if (wasm) "dewdrop: expected a source path in the preopened directory and a file smaller than 4 GiB\n" else "dewdrop: expected a seekable input smaller than 4 GiB on stdin\n");
        return invalid;
    }
    source_size = @intCast(size);
    return source_size;
}

fn refill(offset: u32) void {
    if (offset >= source_size) {
        diagnostic("dewdrop: source offset out of range\n");
        io.exit(2);
    }
    first = offset & ~@as(u32, window_size - 1);
    const limit = @min(window_size, source_size - first);
    extent = 0;
    while (extent < limit) {
        const count = input.readAt(window[extent..].ptr, limit - extent, @as(u64, first) + extent);
        if (count == -4) continue;
        if (count <= 0 or count > limit - extent) {
            diagnostic("dewdrop: could not read the input window\n");
            io.exit(2);
        }
        extent += @intCast(count);
    }
}

fn sourceWindow(offset: u32) []const u8 {
    if (offset < first or offset - first >= extent) refill(offset);
    return window[offset - first .. extent];
}

export fn dh_source_byte(offset: u32) callconv(abi) u32 {
    return sourceWindow(offset)[0];
}

export fn dh_source_line_end(start: u32, limit: u32) callconv(abi) u32 {
    return sourceUntil(start, limit, false);
}

export fn dh_source_quote_special(start: u32, limit: u32) callconv(abi) u32 {
    return sourceUntil(start, limit, true);
}

fn sourceUntil(start: u32, limit: u32, comptime quoted: bool) u32 {
    var offset = start;
    while (offset < limit) {
        const view = sourceWindow(offset);
        const bytes = view[0..@min(view.len, limit - offset)];
        // Eight bytes at a time. Verify the first candidate word bytewise
        // so subtraction borrows between lanes cannot affect the answer.
        var index: usize = 0;
        while (index + 8 <= bytes.len) : (index += 8) {
            const packed_bytes = @as(*align(1) const u64, @ptrCast(bytes.ptr + index)).*;
            if (hasZero(packed_bytes ^ 0x0a0a0a0a0a0a0a0a) or hasZero(packed_bytes ^ 0x0d0d0d0d0d0d0d0d) or
                (quoted and (hasZero(packed_bytes ^ 0x2222222222222222) or hasZero(packed_bytes ^ 0x5c5c5c5c5c5c5c5c))))
                break;
        }
        while (index < bytes.len) : (index += 1) {
            const ch = bytes[index];
            if (ch == '\n' or ch == '\r' or (quoted and (ch == '"' or ch == '\\')))
                return offset + @as(u32, @intCast(index));
        }
        offset += @intCast(bytes.len);
    }
    return offset;
}

fn hasZero(value: u64) bool {
    return ((value -% 0x0101010101010101) & ~value & 0x8080808080808080) != 0;
}

fn flush() void {
    if (used != 0 and !write_failed) write_failed = !io.write(1, artifact[0..used]);
    used = 0;
}

export fn dh_artifact_word(byte: u32) callconv(abi) u32 {
    if (used == artifact.len) flush();
    artifact[used] = @truncate(byte);
    used += 1;
    return 0;
}

export fn dh_artifact_byte(byte: u32) callconv(abi) u32 {
    return dh_artifact_word(byte);
}

fn appendArtifact(bytes: []const u8) void {
    var rest = bytes;
    while (rest.len != 0) {
        if (used == artifact.len) flush();
        const count = @min(rest.len, artifact.len - used);
        @memcpy(artifact[used..][0..count], rest[0..count]);
        used += count;
        rest = rest[count..];
    }
}

export fn dh_artifact_source(first_byte: u32, count: u32) callconv(abi) u32 {
    var offset = first_byte;
    var remaining = count;
    while (remaining != 0) {
        const view = sourceWindow(offset);
        const amount = @min(view.len, remaining);
        appendArtifact(view[0..amount]);
        offset += @intCast(amount);
        remaining -= @intCast(amount);
    }
    return 0;
}

export fn dh_artifact_chunk(value: u64, count: u32) callconv(abi) u32 {
    var chunk: [8]u8 = undefined;
    @import("std").mem.writeInt(u64, &chunk, value, .little);
    appendArtifact(chunk[0..count]);
    return 0;
}

export fn dh_artifact_finish() callconv(abi) u32 {
    if (wasm) input.close();
    flush();
    if (write_failed) {
        diagnostic("dewdrop: could not write the artifact\n");
        return 2;
    }
    return 0;
}

export fn dh_compile_error(position: u32) callconv(abi) u32 {
    var digits: [10]u8 = undefined;
    var begin = digits.len;
    var value = position;
    while (true) {
        begin -= 1;
        digits[begin] = '0' + @as(u8, @intCast(value % 10));
        value /= 10;
        if (value == 0) break;
    }
    diagnostic("dewdrop: unsupported or invalid source at byte ");
    diagnostic(digits[begin..]);
    diagnostic("\n");
    return 1;
}
