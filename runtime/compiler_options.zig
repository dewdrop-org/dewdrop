const std = @import("std");
pub const path_capacity = 4096;

pub fn argument(value: [*:0]const u8) ?[:0]const u8 {
    var length: usize = 0;
    while (length < path_capacity) : (length += 1) {
        if (value[length] == 0) return value[0..length :0];
    }
    return null;
}

pub const Os = enum(u32) { unknown, linux, macos, windows, wasi, facet };

pub const Target = enum(u32) {
    @"wasm32-unknown",
    @"wasm32-wasi",
    x86_64,
    aarch64,
    @"wasm32-unknown-fp16",
    @"wasm32-wasi-fp16",
    @"x86_64-fp16",
    @"aarch64-fp16",

    // The Dew emitters use bits 0–1 for the architecture and bit 2 for FP16.
    pub fn emitter(self: Target) u32 {
        return switch (self) {
            .@"wasm32-unknown", .@"wasm32-wasi" => 0,
            .x86_64 => 1,
            .aarch64 => 2,
            .@"wasm32-unknown-fp16", .@"wasm32-wasi-fp16" => 4,
            .@"x86_64-fp16" => 5,
            .@"aarch64-fp16" => 6,
        };
    }

    pub fn wasmOs(self: Target) ?Os {
        return switch (self) {
            .@"wasm32-unknown", .@"wasm32-unknown-fp16" => .unknown,
            .@"wasm32-wasi", .@"wasm32-wasi-fp16" => .wasi,
            else => null,
        };
    }
};

pub const Options = extern struct {
    target: Target = .@"wasm32-unknown",
    os: Os = .unknown,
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
