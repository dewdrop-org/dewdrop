const std = @import("std");
const mem = @import("memory.zig");

export fn ds_base64_encode(input: u64, output: u64) callconv(mem.abi) bool {
    const source = mem.Buffer.snapshot(input) orelse return false;
    defer source.deinit();
    const encoder = std.base64.standard.Encoder;
    const result = mem.Buffer.init(encoder.calcSize(source.bytes.len)) orelse return false;
    defer result.deinit();
    mem.append(output, encoder.encode(result.bytes, source.bytes));
    return true;
}

export fn ds_base64_decode(input: u64, output: u64) callconv(mem.abi) bool {
    const source = mem.Buffer.snapshot(input) orelse return false;
    defer source.deinit();
    const decoder = std.base64.standard.Decoder;
    const size = decoder.calcSizeForSlice(source.bytes) catch return false;
    const result = mem.Buffer.init(size) orelse return false;
    defer result.deinit();
    decoder.decode(result.bytes, source.bytes) catch return false;
    mem.append(output, result.bytes);
    return true;
}

export fn ds_hex_encode(input: u64, output: u64) callconv(mem.abi) bool {
    const source = mem.Buffer.snapshot(input) orelse return false;
    defer source.deinit();
    const digits = "0123456789abcdef";
    for (source.bytes) |byte| {
        _ = mem.push(output, digits[byte >> 4]);
        _ = mem.push(output, digits[byte & 15]);
    }
    return true;
}

export fn ds_hex_decode(input: u64, output: u64) callconv(mem.abi) bool {
    const source = mem.Buffer.snapshot(input) orelse return false;
    defer source.deinit();
    if (source.bytes.len % 2 != 0) return false;
    for (source.bytes) |byte| if (!std.ascii.isHex(byte)) return false;
    var i: usize = 0;
    while (i < source.bytes.len) : (i += 2) {
        const hi = std.fmt.charToDigit(source.bytes[i], 16) catch unreachable;
        const lo = std.fmt.charToDigit(source.bytes[i + 1], 16) catch unreachable;
        _ = mem.push(output, (hi << 4) | lo);
    }
    return true;
}
