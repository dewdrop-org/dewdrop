const std = @import("std");
pub const path_capacity = 4096;

pub fn argument(value: [*:0]const u8) ?[:0]const u8 {
    var length: usize = 0;
    while (length < path_capacity) : (length += 1) {
        if (value[length] == 0) return value[0..length :0];
    }
    return null;
}

pub const Options = extern struct {
    target: u32 = 0,
    arguments: ?[*]const [*:0]const u8 = null,
    count: usize = 0,
};

pub const Feature = struct { name: []const u8, value: []const u8 };

fn identifierByte(byte: u8) bool {
    return std.ascii.isAlphabetic(byte) or byte == '_';
}

pub fn featureOption(option: []const u8) ?Feature {
    if (!std.mem.startsWith(u8, option, "-D")) return null;
    const separator = std.mem.indexOfScalar(u8, option, '=') orelse return null;
    const name = option[2..separator];
    if (name.len == 0 or !identifierByte(name[0])) return null;
    for (name[1..]) |byte| {
        if (!identifierByte(byte) and !std.ascii.isDigit(byte)) return null;
    }
    return .{ .name = name, .value = option[(separator + 1)..] };
}

pub fn targetOption(option: []const u8) ?u32 {
    const prefix = "--target=";
    if (!std.mem.startsWith(u8, option, prefix)) return null;
    const name = option[prefix.len..];
    const targets = [_][]const u8{ "wasm32", "x86_64", "aarch64", "", "wasm32-fp16", "x86_64-fp16", "aarch64-fp16" };
    for (targets, 0..) |candidate, index| {
        if (candidate.len != 0 and std.mem.eql(u8, candidate, name)) return @intCast(index);
    }
    return null;
}
