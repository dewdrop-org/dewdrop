const std = @import("std");
const mem = @import("memory.zig");

fn whitespace(byte: u8) bool {
    return switch (byte) {
        ' ', '\t', '\n', '\r' => true,
        else => false,
    };
}

fn scan(bytes: []const u8, tokens: ?u64) u32 {
    // A bounded scanner stack makes excessively nested input a reported error.
    var stack: [1024]u8 = undefined;
    var allocator = std.heap.FixedBufferAllocator.init(&stack);
    var scanner = std.json.Scanner.initCompleteInput(allocator.allocator(), bytes);
    defer scanner.deinit();

    while (true) {
        var first = scanner.cursor;
        while (first < bytes.len and (whitespace(bytes[first]) or bytes[first] == ',' or bytes[first] == ':')) first += 1;
        const kind: u32 = while (true) {
            const token = scanner.next() catch return @as(u32, @intCast(scanner.cursor)) + 1;
            break switch (token) {
                .end_of_document => return 0,
                .object_begin => 1,
                .object_end => 2,
                .array_begin => 3,
                .array_end => 4,
                .string => 5,
                .number => 6,
                .true => 7,
                .false => 8,
                .null => 9,
                else => continue,
            };
        };
        if (tokens) |out| {
            _ = mem.push(out, kind);
            _ = mem.push(out, @intCast(first));
            _ = mem.push(out, @intCast(scanner.cursor));
        }
    }
}

export fn ds_json_scan(input: u64, tokens: u64) callconv(mem.abi) u32 {
    const buffer = mem.Buffer.snapshot(input) orelse return mem.invalid;
    defer buffer.deinit();
    const status = scan(buffer.bytes, null);
    if (status != 0) return status;
    return scan(buffer.bytes, tokens);
}

export fn ds_json_compact(input: u64, output: u64) callconv(mem.abi) u32 {
    const buffer = mem.Buffer.snapshot(input) orelse return mem.invalid;
    defer buffer.deinit();
    const status = scan(buffer.bytes, null);
    if (status != 0) return status;

    var in_string = false;
    var escaped = false;
    for (buffer.bytes) |byte| {
        if (in_string or !whitespace(byte)) _ = mem.push(output, byte);
        if (escaped) {
            escaped = false;
        } else if (in_string and byte == '\\') {
            escaped = true;
        } else if (byte == '"') {
            in_string = !in_string;
        }
    }
    return 0;
}

export fn ds_json_string(input: u64, first: u32, end: u32, output: u64) callconv(mem.abi) bool {
    const buffer = mem.Buffer.snapshot(input) orelse return false;
    defer buffer.deinit();
    if (first >= end or end > buffer.bytes.len or buffer.bytes[first] != '"') return false;
    const bytes = buffer.bytes[first..end];
    if (bytes[bytes.len - 1] != '"' or scan(bytes, null) != 0) return false;

    // The validated top-level string needs no nesting allocations.
    var allocator = std.heap.FixedBufferAllocator.init(&.{});
    var scanner = std.json.Scanner.initCompleteInput(allocator.allocator(), bytes);
    defer scanner.deinit();
    while (true) {
        switch (scanner.next() catch unreachable) {
            .string => |value| {
                mem.append(output, value);
                return true;
            },
            .partial_string => |value| mem.append(output, value),
            .partial_string_escaped_1 => |value| mem.append(output, &value),
            .partial_string_escaped_2 => |value| mem.append(output, &value),
            .partial_string_escaped_3 => |value| mem.append(output, &value),
            .partial_string_escaped_4 => |value| mem.append(output, &value),
            else => unreachable,
        }
    }
}

export fn ds_json_quote(input: u64, output: u64) callconv(mem.abi) bool {
    const buffer = mem.Buffer.snapshot(input) orelse return false;
    defer buffer.deinit();
    if (!std.unicode.utf8ValidateSlice(buffer.bytes)) return false;
    const digits = "0123456789abcdef";
    _ = mem.push(output, '"');
    for (buffer.bytes) |byte| switch (byte) {
        '"', '\\' => mem.append(output, &.{ '\\', byte }),
        0...31 => mem.append(output, &.{ '\\', 'u', '0', '0', digits[byte >> 4], digits[byte & 15] }),
        else => _ = mem.push(output, byte),
    };
    _ = mem.push(output, '"');
    return true;
}
