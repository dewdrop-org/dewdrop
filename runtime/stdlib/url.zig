const std = @import("std");

pub const Range = struct {
    first: usize,
    end: usize,

    pub fn slice(self: Range, input: []const u8) []const u8 {
        return input[self.first..self.end];
    }
};

pub const Url = struct {
    scheme: Range,
    authority: Range,
    host: Range,
    port: ?u16,
    path: Range,
    query: ?Range,
    fragment: ?Range,
};

fn uriCharacter(byte: u8) bool {
    return std.ascii.isAlphanumeric(byte) or std.mem.indexOfScalar(u8, "-._~!$&'()*+,;=%", byte) != null;
}

fn validTail(bytes: []const u8, question: bool) bool {
    for (bytes) |byte| {
        if (!uriCharacter(byte) and byte != ':' and byte != '@' and byte != '/' and !(question and byte == '?')) return false;
    }
    return true;
}

pub fn parse(input: []const u8) ?Url {
    if (input.len == 0 or !std.ascii.isAlphabetic(input[0])) return null;
    for (input, 0..) |byte, i| {
        if (byte <= 32 or byte >= 127 or byte == '\\') return null;
        if (byte == '%' and (input.len - i < 3 or !std.ascii.isHex(input[i + 1]) or !std.ascii.isHex(input[i + 2]))) return null;
    }
    const scheme_end = std.mem.indexOf(u8, input, "://") orelse return null;
    for (input[0..scheme_end]) |byte| {
        if (!std.ascii.isAlphanumeric(byte) and byte != '+' and byte != '-' and byte != '.') return null;
    }

    const authority_first = scheme_end + 3;
    const authority_end = authority_first + (std.mem.indexOfAny(u8, input[authority_first..], "/?#") orelse input.len - authority_first);
    const authority = input[authority_first..authority_end];
    if (authority.len == 0 or std.mem.indexOfScalar(u8, authority, '@') != null) return null;

    const host_end = if (authority[0] == '[') bracket: {
        const end = std.mem.indexOfScalar(u8, authority, ']') orelse return null;
        _ = std.Io.net.Ip6Address.parse(authority[1..end], 0) catch return null;
        break :bracket end + 1;
    } else std.mem.indexOfScalar(u8, authority, ':') orelse authority.len;
    if (host_end == 0) return null;
    if (authority[0] != '[') {
        for (authority[0..host_end]) |byte| if (!uriCharacter(byte)) return null;
    }
    const port = if (host_end < authority.len) number: {
        if (authority[host_end] != ':') return null;
        const digits = authority[host_end + 1 ..];
        if (digits.len == 0) return null;
        for (digits) |byte| if (!std.ascii.isDigit(byte)) return null;
        break :number std.fmt.parseInt(u16, digits, 10) catch return null;
    } else null;

    const fragment_at = std.mem.indexOfScalarPos(u8, input, authority_end, '#');
    const before_fragment = fragment_at orelse input.len;
    const query_at = std.mem.indexOfScalarPos(u8, input[0..before_fragment], authority_end, '?');
    const path_end = query_at orelse before_fragment;
    if (!validTail(input[authority_end..path_end], false)) return null;
    if (query_at) |i| if (!validTail(input[i + 1 .. before_fragment], true)) return null;
    if (fragment_at) |i| if (!validTail(input[i + 1 ..], true)) return null;
    return .{
        .scheme = .{ .first = 0, .end = scheme_end },
        .authority = .{ .first = authority_first, .end = authority_end },
        .host = .{ .first = authority_first, .end = authority_first + host_end },
        .port = port,
        .path = .{ .first = authority_end, .end = path_end },
        .query = if (query_at) |i| .{ .first = i + 1, .end = before_fragment } else null,
        .fragment = if (fragment_at) |i| .{ .first = i + 1, .end = input.len } else null,
    };
}

const mem = @import("memory.zig");

fn appendRange(output: u64, range: ?Range) void {
    _ = mem.push(output, if (range) |r| @intCast(r.first) else mem.invalid);
    _ = mem.push(output, if (range) |r| @intCast(r.end) else mem.invalid);
}

export fn ds_url_parse(input: u64, output: u64) callconv(mem.abi) bool {
    const address = mem.Buffer.snapshot(input) orelse return false;
    defer address.deinit();
    const parts = parse(address.bytes) orelse return false;
    appendRange(output, parts.scheme);
    appendRange(output, parts.authority);
    appendRange(output, parts.host);
    appendRange(output, parts.path);
    appendRange(output, parts.query);
    appendRange(output, parts.fragment);
    _ = mem.push(output, if (parts.port) |port| port else mem.invalid);
    return true;
}
