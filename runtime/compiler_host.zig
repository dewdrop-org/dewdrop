const std = @import("std");
const target = @import("builtin").target;
const wasm = target.cpu.arch == .wasm32;
const windows = target.os.tag == .windows;
const abi: std.lang.CallingConvention = if (windows) .{ .x86_64_sysv = .{} } else .c;
const options = @import("compiler_options.zig");
const io = if (wasm) @import("wasm/platform.zig") else @import("platform.zig");
const native = struct {
    extern fn dd_compiler_stdin() isize;
    extern fn dd_compiler_open(path: [*:0]const u8, length: usize) isize;
    extern fn dd_compiler_close(file: isize) void;
    extern fn dd_compiler_size(file: isize) i64;
    extern fn dd_compiler_read_at(file: isize, data: [*]u8, size: usize, offset: u64) isize;
    const stdin = dd_compiler_stdin;
    const close = dd_compiler_close;
    const size = dd_compiler_size;
    const readAt = dd_compiler_read_at;

    fn open(path: [:0]const u8) isize {
        return dd_compiler_open(path.ptr, path.len);
    }
};
const input = if (wasm) @import("wasm/compiler_input.zig") else native;

const source_buffer_min_bytes = 65536;
// Keep the source working set bounded while alternating between the current
// token and declarations elsewhere in the input.
const source_window_size = 32768;
const small_source_window_size = 4096;
const source_window_count = 4;
const invalid = 0xffffffff;
const prelude = [_][]const u8{
    "enum Option<t> {\n  None\n  Some(t)\n}\n",
    "enum Result<t, e> {\n  Ok(t)\n  Err(e)\n}\n",
};
const modules = @import("stdlib").modules;
const SourceFile = struct {
    file: isize,
    begin: u32,
    end: u32,
    project: u32 = 0,
    name_offset: usize = 0,
    name_length: usize = 0,
};

const SourceWindow = struct {
    first: u32 = 0,
    extent: u32 = 0,
    bytes: [source_window_size]u8 = undefined,

    fn contains(self: *const SourceWindow, offset: u32) bool {
        return offset -% self.first < self.extent;
    }
};

fn SourceBuffer(comptime T: type) type {
    return struct {
        data: []T = &.{},
        bytes: usize = 0,

        fn free(self: @This()) void {
            if (self.bytes == 0) return;
            const address: [*]u8 = @ptrCast(self.data.ptr);
            if (wasm) io.freeScratch(address, self.bytes) else _ = io.release(address, self.bytes);
        }

        fn grow(self: *@This(), used_slots: usize, needed: usize) bool {
            if (needed <= self.data.len) return true;
            var bytes = @max(source_buffer_min_bytes, self.bytes);
            while (needed > bytes / @sizeOf(T)) {
                if (bytes > std.math.maxInt(usize) / 2) return false;
                bytes *= 2;
            }
            const address = if (wasm) io.allocateScratch(bytes) orelse return false else address: {
                const reservation = io.reserve(bytes, false) orelse return false;
                if (!io.commit(reservation, bytes, false)) {
                    _ = io.release(reservation, bytes);
                    return false;
                }
                break :address reservation;
            };
            const typed: [*]T = @ptrCast(@alignCast(address));
            @memcpy(typed[0..used_slots], self.data[0..used_slots]);
            self.free();
            self.* = .{ .data = typed[0 .. bytes / @sizeOf(T)], .bytes = bytes };
            return true;
        }
    };
}

var root: SourceFile = undefined;
var root_path: [options.path_capacity]u8 = undefined;
var import_path: [options.path_capacity]u8 = undefined;
var root_name: []const u8 = "";
var sources: SourceBuffer(SourceFile) = .{};
var paths: SourceBuffer(u8) = .{};
var sources_len: usize = 0;
var paths_used: usize = 0;
var source_windows: [source_window_count]SourceWindow = @splat(.{});
// Most recently used first. Only a change of window needs to adjust the order.
var source_recent: [source_window_count]*SourceWindow = recent: {
    var order: [source_window_count]*SourceWindow = undefined;
    for (&order, 0..) |*entry, i| entry.* = &source_windows[i];
    break :recent order;
};
var artifact: [4096]u8 = undefined;
var used: usize = 0;
var write_failed = false;
export var dh_options: options.Options = .{};

export fn dh_compiler_target() callconv(abi) u32 {
    return dh_options.target;
}

fn diagnostic(message: []const u8) void {
    _ = io.write(2, message);
}

export fn dh_source_length() callconv(abi) u32 {
    if (wasm) dh_options = input.configure() orelse {
        diagnostic("dewdrop: expected a source path in the preopened directory\n");
        return invalid;
    };
    const file = if (dh_options.source) |path| open_root: {
        const name = options.argument(path) orelse {
            diagnostic("dewdrop: invalid source path length\n");
            return invalid;
        };
        if (name.len == 0) {
            diagnostic("dewdrop: empty source path\n");
            return invalid;
        }
        @memcpy(root_path[0..name.len], name);
        const normalized = normalizePath(root_path[0..name.len]);
        root_name = normalized;
        root_path[normalized.len] = 0;
        break :open_root input.open(root_path[0..normalized.len :0]);
    } else if (wasm) unreachable else input.stdin();
    const size = if (file >= 0) input.size(file) else -1;
    if (size < 0 or size >= invalid) {
        if (file >= 0 and dh_options.source != null) input.close(file);
        if (dh_options.source != null) {
            diagnostic("dewdrop: could not open seekable source ");
            diagnostic(root_name);
            diagnostic("\n");
        } else diagnostic("dewdrop: expected a seekable input smaller than 4 GiB on stdin\n");
        return invalid;
    }
    root = .{ .file = file, .begin = 0, .end = @intCast(size) };
    return root.end;
}

// Each file has its own lexical bounds. A virtual newline separates its
// offsets from the next file, including when this file is empty.
fn fileAt(offset: u32) SourceFile {
    if (offset <= root.end or sources_len == 0) return root;
    var lo: usize = 0;
    var hi = sources_len;
    while (lo < hi) {
        const mid = lo + (hi - lo) / 2;
        if (sources.data[mid].end < offset) lo = mid + 1 else hi = mid;
    }
    return sources.data[@min(lo, sources_len - 1)];
}

fn fileName(file: SourceFile) []const u8 {
    if (file.begin == 0) return root_name;
    if (file.file < 0) {
        const index: usize = @intCast(-1 - file.file);
        return if (index < prelude.len) "<prelude>" else modules[index - prelude.len].name;
    }
    return paths.data[file.name_offset..][0..file.name_length];
}

export fn dh_source_file_end(start: u32) callconv(abi) u32 {
    const found = fileAt(start);
    return if (start == found.begin) found.end else invalid;
}

export fn dh_source_project(position: u32) callconv(abi) u32 {
    return fileAt(position).project;
}

export fn dh_source_prelude(index: u32) callconv(abi) u32 {
    if (index >= prelude.len) return 0;
    return installEmbedded(index, prelude[index].len, true);
}

fn installEmbedded(index: usize, length: usize, shared: bool) u32 {
    const previous = if (sources_len == 0) root.end else sources.data[sources_len - 1].end;
    const size: u32 = @intCast(length);
    if (previous >= invalid - size - 1 or !sources.grow(sources_len, sources_len + 1)) return 0;
    const first = previous + 1;
    sources.data[sources_len] = .{
        .file = -1 - @as(isize, @intCast(index)),
        .begin = first,
        .end = first + size,
        .project = if (shared) invalid else first,
    };
    sources_len += 1;
    return first;
}

fn importEmbedded(name: []const u8, package: u32) u32 {
    if (package == 0) return importError("expected a selective standard library import ", name);
    for (modules, 0..) |module, index| {
        if (!std.mem.eql(u8, module.name, name)) continue;
        const id = prelude.len + index;
        const key = -1 - @as(isize, @intCast(id));
        for (sources.data[0..sources_len]) |file| {
            if (file.file == key) return file.project;
        }
        const project = installEmbedded(id, module.source.len, false);
        if (project == 0) return importError("could not store standard library import ", name);
        return project;
    }
    return importError("unknown standard library module ", name);
}

export fn dh_source_is_stdlib(position: u32) callconv(abi) u32 {
    return @intFromBool(fileAt(position).file < -@as(isize, prelude.len));
}

export fn dh_source_can_import(project: u32, first: u32, end: u32) callconv(abi) u32 {
    const file = fileAt(project);
    if (file.file >= 0) return 1;
    const index: usize = @intCast(-1 - file.file);
    if (index < prelude.len) return 1;
    var names = std.mem.tokenizeScalar(u8, modules[index - prelude.len].exports, ' ');
    while (names.next()) |name| {
        if (end - first != name.len) continue;
        for (name, 0..) |byte, offset| {
            if (sourceWindow(first + @as(u32, @intCast(offset)))[0] != byte) break;
        } else return 1;
    }
    return 0;
}

fn normalizePath(bytes: []u8) []u8 {
    if (windows) for (bytes) |*byte| {
        if (byte.* == '\\') byte.* = '/';
    };
    const volume = if (windows) std.fs.path.diskDesignatorWindows(bytes).len else 0;
    const absolute = volume < bytes.len and bytes[volume] == '/';
    const prefix = volume + @as(usize, @intFromBool(absolute));
    var out = prefix;
    var floor = prefix;
    var parts = std.mem.tokenizeScalar(u8, bytes[prefix..], '/');
    while (parts.next()) |part| {
        if (std.mem.eql(u8, part, ".")) continue;
        const parent = std.mem.eql(u8, part, "..");
        if (parent and out > floor) {
            out = if (std.mem.lastIndexOfScalar(u8, bytes[floor..out], '/')) |separator| floor + separator else floor;
            continue;
        }
        if (parent and absolute) continue;
        if (out > prefix) {
            bytes[out] = '/';
            out += 1;
        }
        @memmove(bytes[out..][0..part.len], part);
        out += part.len;
        if (parent) floor = out;
    }
    if (out == 0) {
        bytes[0] = '.';
        return bytes[0..1];
    }
    return bytes[0..out];
}

fn importError(message: []const u8, name: []const u8) u32 {
    diagnostic("dewdrop: ");
    diagnostic(message);
    diagnostic(name);
    diagnostic("\n");
    return invalid;
}

export fn dh_source_import(start: u32, end: u32, package: u32) callconv(abi) u32 {
    const parent = fileAt(start);
    const parent_name = fileName(parent);
    const parent_end = if (std.mem.lastIndexOfScalar(u8, parent_name, '/')) |slash| slash + 1 else if (windows) std.fs.path.diskDesignatorWindows(parent_name).len else 0;
    const path = &import_path;
    const length = end - start;
    if (length == 0 or length >= path.len - parent_end)
        return importError("invalid import path length", "");
    @memcpy(path[0..parent_end], parent_name[0..parent_end]);
    var copied: usize = 0;
    while (copied < length) {
        const view = sourceWindow(start + @as(u32, @intCast(copied)));
        const count = @min(view.len, length - copied);
        @memcpy(path[parent_end + copied ..][0..count], view[0..count]);
        copied += count;
    }
    const relative = path[parent_end..][0..length];
    if (std.mem.startsWith(u8, relative, "std:")) return importEmbedded(relative, package);
    if (parent.file < 0) return importError("expected a standard library dependency ", relative);
    if (relative[0] == '/' or std.mem.indexOfAny(u8, relative, "\\:\"\x00\r\n") != null)
        return importError("expected a relative import path with forward slashes", "");
    const name = normalizePath(path[0 .. parent_end + length]);
    if ((package != 0 or parent.project == 0) and std.mem.eql(u8, root_name, name)) return 0;
    for (sources.data[0..sources_len]) |file| {
        const candidate = if (package != 0) file.begin == file.project else file.project == parent.project;
        if (candidate and std.mem.eql(u8, fileName(file), name)) return file.project;
    }

    path[name.len] = 0;
    const file = input.open(path[0..name.len :0]);
    if (file < 0) return importError("could not open import ", name);
    const size = input.size(file);
    const previous = if (sources_len == 0) root.end else sources.data[sources_len - 1].end;
    if (size < 0 or size >= invalid - @as(u64, previous) - 1) {
        input.close(file);
        return importError("invalid input size for import ", name);
    }
    if (!sources.grow(sources_len, sources_len + 1) or paths_used > std.math.maxInt(usize) - name.len or
        !paths.grow(paths_used, paths_used + name.len))
    {
        input.close(file);
        return importError("could not store import ", name);
    }
    @memcpy(paths.data[paths_used..][0..name.len], name);
    sources.data[sources_len] = .{
        .file = file,
        .begin = previous + 1,
        .end = previous + 1 + @as(u32, @intCast(size)),
        .project = if (package != 0) previous + 1 else parent.project,
        .name_offset = paths_used,
        .name_length = name.len,
    };
    sources_len += 1;
    paths_used += name.len;
    return sources.data[sources_len - 1].project;
}

fn closeSources() void {
    if (dh_options.source != null) input.close(root.file);
    for (sources.data[0..sources_len]) |file| {
        if (file.file >= 0) input.close(file.file);
    }
    paths.free();
    sources.free();
}

fn refill(window: *SourceWindow, offset: u32) void {
    const file = fileAt(offset);
    if (offset >= file.end) {
        if (offset == file.end and sources_len != 0 and offset < sources.data[sources_len - 1].end) {
            window.first = offset;
            window.extent = 1;
            window.bytes[0] = '\n';
            return;
        }
        diagnostic("dewdrop: source offset out of range\n");
        io.exit(2);
    }
    // Keep fewer pages resident for small imports and keep full reads for large scans.
    const file_size = file.end - file.begin;
    const window_size: u32 = if (file.begin != 0 and file_size <= source_window_count * source_window_size)
        small_source_window_size
    else
        source_window_size;
    const first = file.begin + ((offset - file.begin) & ~(window_size - 1));
    const limit = @min(window_size, file.end - first);
    if (file.file < 0) {
        const index: usize = @intCast(-1 - file.file);
        const embedded = if (index < prelude.len) prelude[index] else modules[index - prelude.len].source;
        @memcpy(window.bytes[0..limit], embedded[first - file.begin ..][0..limit]);
        window.first = first;
        window.extent = limit;
        return;
    }
    var extent: u32 = 0;
    while (extent < limit) {
        const count = input.readAt(file.file, window.bytes[extent..].ptr, limit - extent, @as(u64, first - file.begin) + extent);
        if (count == -4) continue;
        if (count <= 0 or count > limit - extent) {
            diagnostic("dewdrop: could not read the input window\n");
            io.exit(2);
        }
        extent += @intCast(count);
    }
    window.first = first;
    window.extent = extent;
}

noinline fn selectSourceWindow(offset: u32) *SourceWindow {
    var i: usize = 1;
    while (i < source_recent.len and !source_recent[i].contains(offset)) : (i += 1) {}
    if (i == source_recent.len) {
        i -= 1;
        refill(source_recent[i], offset);
    }
    const selected = source_recent[i];
    while (i > 0) : (i -= 1) source_recent[i] = source_recent[i - 1];
    source_recent[0] = selected;
    return selected;
}

inline fn sourceWindow(offset: u32) []const u8 {
    const current = source_recent[0];
    const window = if (current.contains(offset)) current else selectSourceWindow(offset);
    return window.bytes[offset - window.first .. window.extent];
}

export fn dh_source_byte(offset: u32) callconv(abi) u32 {
    return sourceWindow(offset)[0];
}

fn sourceWordEnd(start: u32, limit: u32, comptime letters: bool) u32 {
    var offset = start;
    while (offset < limit) {
        const view = sourceWindow(offset);
        const bytes = view[0..@min(view.len, limit - offset)];
        for (bytes, 0..) |byte, i| {
            const digit = byte >= '0' and byte <= '9';
            const letter = letters and ((byte | 32) -% 'a') <= 'z' - 'a';
            if (!digit and !letter and byte != '_') return offset + @as(u32, @intCast(i));
        }
        offset += @intCast(bytes.len);
    }
    return offset;
}

export fn dh_source_digit_end(start: u32, limit: u32) callconv(abi) u32 {
    return sourceWordEnd(start, limit, false);
}

export fn dh_source_word_end(start: u32, limit: u32) callconv(abi) u32 {
    return sourceWordEnd(start, limit, true);
}

export fn dh_source_layout_end(start: u32, limit: u32) callconv(abi) u32 {
    var offset = start;
    while (offset < limit) {
        const view = sourceWindow(offset);
        const bytes = view[0..@min(view.len, limit - offset)];
        var index: usize = 0;
        while (index < bytes.len) : (index += 1) {
            const byte = bytes[index];
            if (byte != '\n' and byte != '\r' and byte != ' ' and byte != '\t') break;
        }
        offset += @intCast(index);
        if (index == bytes.len) continue;
        if (bytes[index] != '/' or offset + 1 >= limit or sourceWindow(offset + 1)[0] != '/') return offset;
        offset = sourceUntil(offset + 2, limit, "\n\r");
    }
    return offset;
}

export fn dh_source_name_hash(start: u32, limit: u32) callconv(abi) u32 {
    var hash: u32 = 2166136261;
    var offset = start;
    while (offset < limit) {
        const view = sourceWindow(offset);
        const bytes = view[0..@min(view.len, limit - offset)];
        for (bytes) |byte| hash = (hash ^ byte) *% 16777619;
        offset += @intCast(bytes.len);
    }
    return hash;
}

export fn dh_source_name_equal(first: u32, other: u32, length: u32) callconv(abi) u32 {
    comptime std.debug.assert(source_window_count >= 2);
    var compared: u32 = 0;
    while (compared < length) {
        // The first window is most recent and stays live during the second lookup.
        const left = sourceWindow(first + compared);
        const right = sourceWindow(other + compared);
        const count = @min(left.len, right.len, length - compared);
        if (!std.mem.eql(u8, left[0..count], right[0..count])) return 0;
        compared += @intCast(count);
    }
    return 1;
}

fn sourceUntil(start: u32, limit: u32, comptime stops: []const u8) u32 {
    var offset = start;
    while (offset < limit) {
        const view = sourceWindow(offset);
        const bytes = view[0..@min(view.len, limit - offset)];
        // Eight bytes at a time. Verify the first candidate word bytewise
        // so subtraction borrows between lanes cannot affect the answer.
        var index: usize = 0;
        scan: while (index + 8 <= bytes.len) : (index += 8) {
            const packed_bytes = @as(*align(1) const u64, @ptrCast(bytes.ptr + index)).*;
            inline for (stops) |stop| {
                if (hasZero(packed_bytes ^ (@as(u64, stop) * 0x0101010101010101))) break :scan;
            }
        }
        while (index < bytes.len) : (index += 1) {
            inline for (stops) |stop| {
                if (bytes[index] == stop) return offset + @as(u32, @intCast(index));
            }
        }
        offset += @intCast(bytes.len);
    }
    return offset;
}

export fn dh_source_line_end(start: u32, limit: u32) callconv(abi) u32 {
    return sourceUntil(start, limit, "\n\r");
}

export fn dh_source_quote_special(start: u32, limit: u32) callconv(abi) u32 {
    return sourceUntil(start, limit, "\n\r\"\\");
}

export fn dh_source_brace_special(start: u32, limit: u32) callconv(abi) u32 {
    return sourceUntil(start, limit, "{}\"/");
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
    closeSources();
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
    const file = fileAt(position);
    var value = position - file.begin;
    while (true) {
        begin -= 1;
        digits[begin] = '0' + @as(u8, @intCast(value % 10));
        value /= 10;
        if (value == 0) break;
    }
    diagnostic("dewdrop: unsupported or invalid source at byte ");
    diagnostic(digits[begin..]);
    const name = fileName(file);
    if (name.len != 0) {
        diagnostic(" in ");
        diagnostic(name);
    }
    diagnostic("\n");
    closeSources();
    return 1;
}
