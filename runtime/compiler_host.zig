const std = @import("std");
const target = @import("builtin").target;
const wasm = target.cpu.arch == .wasm32;
const windows = target.os.tag == .windows;
const abi: std.lang.CallingConvention = if (windows) .{ .x86_64_sysv = .{} } else .c;
const options = @import("compiler_options.zig");
// The Wasm compiler command gets its file I/O from the linked WASI adapter.
const default_target: options.Target = switch (target.cpu.arch) {
    .wasm32 => .@"wasm32-wasi",
    .x86_64 => .x86_64,
    .aarch64 => .aarch64,
    else => @compileError("unsupported compiler host architecture"),
};
const native_host_os: options.Os = switch (target.os.tag) {
    .linux => .linux,
    .macos => .macos,
    .windows => .windows,
    else => .unknown,
};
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
const source_window_count = 2;
const invalid = 0xffffffff;
const target_feature_id = invalid;
const os_feature_id = invalid - 1;
const prelude = [_][]const u8{
    "enum Option<t> {\n  None\n  Some(t)\n}\n",
    "enum Result<t, e> {\n  Ok(t)\n  Err(e)\n}\n",
};
const SourceFile = struct {
    file: isize = -1,
    begin: u32 = 0,
    end: u32 = 0,
    name: []const u8 = "",
};

const SourceWindow = struct {
    first: u32 = 0,
    extent: u32 = 0,
    bytes: *[source_window_size]u8,

    fn contains(self: *const SourceWindow, offset: u32) bool {
        return offset -% self.first < self.extent;
    }
};

fn SourceBuffer(comptime T: type, comptime minimum: usize) type {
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
            var bytes = @max(minimum, self.bytes);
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

// Store up to three bindings per node. Names and values borrow argv, and
// the node buffer is allocated only when the first custom flag is supplied.
const FeatureTree = struct {
    const Node = struct {
        keys: [3]options.Feature = undefined,
        children: [4]u32 = @splat(invalid),
        count: usize = 0,
    };
    const minimum = if (wasm) source_buffer_min_bytes else 4096;
    nodes: SourceBuffer(Node, minimum) = .{},
    count: usize = 0,
    root: u32 = invalid,

    fn newNode(self: *FeatureTree) ?u32 {
        if (!self.nodes.grow(self.count, self.count + 1)) return null;
        const index = self.count;
        self.nodes.data[index] = .{};
        self.count += 1;
        return @intCast(index);
    }

    fn slotFor(node: *const Node, key: anytype, comptime compare: anytype) usize {
        var slot: usize = 0;
        while (slot < node.count and compare(key, node.keys[slot].name) == .gt) : (slot += 1) {}
        return slot;
    }

    fn find(self: *const FeatureTree, key: anytype, comptime compare: anytype) u32 {
        var index = self.root;
        while (index != invalid) {
            const node = &self.nodes.data[index];
            const slot = slotFor(node, key, compare);
            if (slot < node.count and compare(key, node.keys[slot].name) == .eq) {
                return @intCast(@as(usize, index) * 3 + slot + 1);
            }
            index = node.children[slot];
        }
        return 0;
    }

    fn splitChild(self: *FeatureTree, index: u32, slot: usize) bool {
        const right_index = self.newNode() orelse return false;
        const parent = &self.nodes.data[index];
        const left = &self.nodes.data[parent.children[slot]];
        const right = &self.nodes.data[right_index];
        right.keys[0] = left.keys[2];
        right.children[0..2].* = left.children[2..4].*;
        right.count = 1;
        left.count = 1;
        var at = parent.count;
        while (at > slot) : (at -= 1) {
            parent.keys[at] = parent.keys[at - 1];
            parent.children[at + 1] = parent.children[at];
        }
        parent.keys[slot] = left.keys[1];
        parent.children[slot + 1] = right_index;
        parent.count += 1;
        return true;
    }

    fn compareNames(left: []const u8, right: []const u8) std.math.Order {
        return std.mem.order(u8, left, right);
    }

    fn insert(self: *FeatureTree, feature: options.Feature) bool {
        if (self.root == invalid) self.root = self.newNode() orelse return false;
        if (self.nodes.data[self.root].count == 3) {
            const parent = self.newNode() orelse return false;
            self.nodes.data[parent].children[0] = self.root;
            if (!self.splitChild(parent, 0)) return false;
            self.root = parent;
        }

        var index = self.root;
        while (true) {
            const node = &self.nodes.data[index];
            var slot = slotFor(node, feature.name, compareNames);
            const child = node.children[slot];
            if (child == invalid) {
                var at = node.count;
                while (at > slot) : (at -= 1) node.keys[at] = node.keys[at - 1];
                node.keys[slot] = feature;
                node.count += 1;
                return true;
            }
            if (self.nodes.data[child].count == 3) {
                if (!self.splitChild(index, slot)) return false;
                if (compareNames(feature.name, self.nodes.data[index].keys[slot].name) == .gt) slot += 1;
            }
            index = self.nodes.data[index].children[slot];
        }
    }
};

var root: SourceFile = .{};
var sources: SourceBuffer(SourceFile, source_buffer_min_bytes) = .{};
var sources_len: usize = 0;
var features: FeatureTree = .{};
// Keep a small read within a single 4 KiB page. Window metadata is separate
// so it does not shift each read across two pages.
var source_storage: [source_window_count][source_window_size]u8 align(small_source_window_size) = undefined;
var source_windows: [source_window_count]SourceWindow = buffers: {
    var entries: [source_window_count]SourceWindow = undefined;
    for (&entries, 0..) |*window, i| window.* = .{ .bytes = &source_storage[i] };
    break :buffers entries;
};
// Most recently used first. Only a change of window needs to adjust the order.
var source_recent: [source_window_count]*SourceWindow = recent: {
    var order: [source_window_count]*SourceWindow = undefined;
    for (&order, 0..) |*entry, i| entry.* = &source_windows[i];
    break :recent order;
};
var artifact: [3072]u8 = undefined;
var used: usize = 0;
var write_failed = false;
export var dh_options: options.Options = .{};

export fn dh_compiler_target() callconv(abi) u32 {
    return dh_options.target.emitter();
}

fn diagnostic(message: []const u8) void {
    _ = io.write(2, message);
}

fn lastSourceEnd() u32 {
    return if (sources_len == 0) root.end else sources.data[sources_len - 1].end;
}

fn appendSource(file: SourceFile) bool {
    if (!sources.grow(sources_len, sources_len + 1)) return false;
    sources.data[sources_len] = file;
    sources_len += 1;
    return true;
}

fn openSource(name: [:0]const u8, first: bool) bool {
    const handle = input.open(name);
    if (handle < 0) return false;
    const size = input.size(handle);
    const begin = if (first) 0 else @as(u64, lastSourceEnd()) + 1;
    if (size < 0 or @as(u64, @intCast(size)) + begin >= invalid) {
        input.close(handle);
        return false;
    }
    const file: SourceFile = .{ .file = handle, .begin = @intCast(begin), .end = @intCast(begin + @as(u64, @intCast(size))), .name = name };
    if (first) {
        root = file;
    } else if (!appendSource(file)) {
        input.close(handle);
        return false;
    }
    return true;
}

fn setOutputOs(override: ?options.Os) bool {
    const wasm_os = dh_options.target.wasmOs();
    const selected = override orelse wasm_os orelse native_host_os;
    const compatible = switch (selected) {
        .linux, .macos, .windows => wasm_os == null,
        .unknown => wasm_os != .wasi,
        .wasi => wasm_os == .wasi,
        .facet => wasm_os == .unknown,
    };
    if (!compatible) {
        diagnostic("dewdrop: os ");
        diagnostic(@tagName(selected));
        diagnostic(" is incompatible with target ");
        diagnostic(@tagName(dh_options.target));
        diagnostic("\n");
        return false;
    }
    dh_options.os = selected;
    return true;
}

fn openSources() bool {
    dh_options.target = default_target;
    var target_seen = false;
    var os_override: ?options.Os = null;
    var first = true;
    if (dh_options.arguments) |arguments| {
        for (arguments[0..dh_options.count]) |arg| {
            const value = options.argument(arg) orelse {
                diagnostic("dewdrop: source argument is too long\n");
                return false;
            };
            if (value.len == 0) {
                diagnostic("dewdrop: empty source path\n");
                return false;
            }
            if (value[0] == '-') {
                if (!std.mem.startsWith(u8, value, "-D")) {
                    diagnostic("dewdrop: unknown compiler option\n");
                    return false;
                }
                const feature = options.featureOption(value) orelse {
                    diagnostic("dewdrop: expected -Dname=value with an identifier name\n");
                    return false;
                };
                if (std.mem.eql(u8, feature.name, "target")) {
                    if (target_seen) {
                        diagnostic("dewdrop: duplicate feature: target\n");
                        return false;
                    }
                    dh_options.target = std.meta.stringToEnum(options.Target, feature.value) orelse {
                        diagnostic("dewdrop: unknown target: ");
                        diagnostic(feature.value);
                        diagnostic("\n");
                        return false;
                    };
                    target_seen = true;
                } else if (std.mem.eql(u8, feature.name, "os")) {
                    if (os_override != null) {
                        diagnostic("dewdrop: duplicate feature: os\n");
                        return false;
                    }
                    os_override = std.meta.stringToEnum(options.Os, feature.value) orelse {
                        diagnostic("dewdrop: unknown os: ");
                        diagnostic(feature.value);
                        diagnostic("\n");
                        return false;
                    };
                } else {
                    if (features.find(feature.name, FeatureTree.compareNames) != 0) {
                        diagnostic("dewdrop: duplicate feature: ");
                        diagnostic(feature.name);
                        diagnostic("\n");
                        return false;
                    }
                    if (!features.insert(feature)) {
                        diagnostic("dewdrop: could not store feature flag\n");
                        return false;
                    }
                }
                continue;
            }
            if (!openSource(value, first)) {
                diagnostic("dewdrop: could not open seekable source ");
                diagnostic(value);
                diagnostic("\n");
                return false;
            }
            first = false;
        }
    }
    if (!setOutputOs(os_override)) return false;
    if (!first) return true;
    if (wasm) {
        diagnostic("dewdrop: expected source paths in the preopened directory\n");
        return false;
    }
    const file = input.stdin();
    const size = if (file >= 0) input.size(file) else -1;
    if (size < 0 or size >= invalid) {
        diagnostic("dewdrop: expected a seekable input smaller than 4 GiB on stdin\n");
        return false;
    }
    root = .{ .file = file, .end = @intCast(size) };
    return true;
}

export fn dh_source_length() callconv(abi) u32 {
    if (wasm) dh_options = input.configure() orelse {
        diagnostic("dewdrop: expected source paths in the preopened directory\n");
        return invalid;
    };
    if (!openSources()) {
        closeSources();
        return invalid;
    }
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

export fn dh_source_file_end(start: u32) callconv(abi) u32 {
    const found = fileAt(start);
    return if (start == found.begin) found.end else invalid;
}

export fn dh_source_prelude(index: u32) callconv(abi) u32 {
    if (index >= prelude.len) return 0;
    const size: u32 = @intCast(prelude[index].len);
    const previous = lastSourceEnd();
    if (previous >= invalid - size - 1) return 0;
    const first = previous + 1;
    if (!appendSource(.{
        .file = -1 - @as(isize, @intCast(index)),
        .begin = first,
        .end = first + size,
        .name = "<prelude>",
    })) return 0;
    return first;
}

fn closeSources() void {
    if (root.name.len != 0) input.close(root.file);
    for (sources.data[0..sources_len]) |file| {
        if (file.file >= 0) input.close(file.file);
    }
    sources.free();
    features.nodes.free();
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
    // Keep fewer pages resident for small files and keep full reads for large scans.
    const file_size = file.end - file.begin;
    const window_size: u32 = if (file.begin != 0 and file_size <= source_window_count * source_window_size)
        small_source_window_size
    else
        source_window_size;
    const first = file.begin + ((offset - file.begin) & ~(window_size - 1));
    const limit = @min(window_size, file.end - first);
    if (file.file < 0) {
        const index: usize = @intCast(-1 - file.file);
        const embedded = prelude[index];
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

const FeatureName = struct { first: u32, length: u32 };

fn compareSourceName(key: FeatureName, name: []const u8) std.math.Order {
    for (name[0..@min(key.length, name.len)], 0..) |byte, index| {
        const source_byte = sourceWindow(key.first + @as(u32, @intCast(index)))[0];
        if (source_byte != byte) return std.math.order(source_byte, byte);
    }
    return std.math.order(@as(usize, key.length), name.len);
}

export fn dh_feature_lookup(first: u32, end: u32) callconv(abi) u32 {
    const name: FeatureName = .{ .first = first, .length = end - first };
    if (name.length == "target".len and compareSourceName(name, "target") == .eq) return target_feature_id;
    if (name.length == "os".len and compareSourceName(name, "os") == .eq) return os_feature_id;
    return features.find(name, compareSourceName);
}

export fn dh_feature_byte(id: u32, index: u32) callconv(abi) u32 {
    const value: []const u8 = switch (id) {
        0 => return 256,
        target_feature_id => @tagName(dh_options.target),
        os_feature_id => @tagName(dh_options.os),
        else => tree: {
            const node_index = (id - 1) / 3;
            const slot = (id - 1) % 3;
            if (node_index >= features.count) return 256;
            const node = &features.nodes.data[node_index];
            if (slot >= node.count) return 256;
            break :tree node.keys[slot].value;
        },
    };
    return if (index < value.len) value[index] else 256;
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

extern fn dewdrop_compiler_packed_words(reference: u64, first: u32, count: u32) callconv(abi) [*]const u32;

export fn ds_compiler_emit_packed(reference: u64, first: u32, bytes: u32) callconv(abi) u32 {
    const count = (bytes >> 2) + @as(u32, @intFromBool(bytes & 3 != 0));
    const words = dewdrop_compiler_packed_words(reference, first, count);
    appendArtifact(std.mem.sliceAsBytes(words[0..count])[0..bytes]);
    return first + count;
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
    return compileError(position, "unsupported or invalid source");
}

export fn dh_compile_dependency_error(position: u32, dependency: u32) callconv(abi) u32 {
    return compileError(position, switch (dependency) {
        1 => "raw binding requires freestanding compilation",
        2 => "freestanding foreign call requires an explicit platform binding",
        3 => "raw operation is unsupported on this target",
        4 => "invalid raw operand or result type",
        5 => "freestanding routine requires checked recursion accounting",
        6 => "freestanding declarations must use machine scalars",
        7 => "implicit checked-runtime dependency for scratch or aggregate storage",
        8 => "implicit checked-runtime dependency for byte storage",
        9 => "implicit checked-runtime dependency: numeric_trap",
        10 => "platform symbol resolves back into this freestanding unit",
        64 + 5, 64 + 8, 64 + 9, 64 + 10 => "implicit checked-runtime dependency for checked array access",
        64 + 35, 64 + 36 => "implicit checked-runtime dependency for task execution",
        else => "implicit checked-runtime dependency for reference or runtime services",
    });
}

fn compileError(position: u32, message: []const u8) u32 {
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
    diagnostic("dewdrop: ");
    diagnostic(message);
    diagnostic(" at byte ");
    diagnostic(digits[begin..]);
    const name = file.name;
    if (name.len != 0) {
        diagnostic(" in ");
        diagnostic(name);
    }
    diagnostic("\n");
    closeSources();
    return 1;
}
