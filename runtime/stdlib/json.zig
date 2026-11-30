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
