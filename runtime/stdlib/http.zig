const std = @import("std");
const checked = @import("../checked.zig");
const mem = @import("memory.zig");
const net = @import("net.zig");
const tcp = net.tcp;
const url = @import("url.zig");

const Reader = struct {
    socket: tcp.Socket,
    bytes: [8192]u8 = undefined,
    start: usize = 0,
    end: usize = 0,

    fn available(self: *Reader) ?[]const u8 {
        if (self.start == self.end) {
            self.end = tcp.read(self.socket, &self.bytes) orelse return null;
            self.start = 0;
        }
        return self.bytes[self.start..self.end];
    }

    fn line(self: *Reader, storage: []u8) ?[]const u8 {
        var used: usize = 0;
        while (used < storage.len) {
            const bytes = self.available() orelse return null;
            if (bytes.len == 0) return null;
            const newline = std.mem.indexOfScalar(u8, bytes, '\n');
            const count = if (newline) |at| at + 1 else bytes.len;
            if (count > storage.len - used) return null;
            @memcpy(storage[used..][0..count], bytes[0..count]);
            self.start += count;
            used += count;
            if (newline != null) {
                if (used < 2 or storage[used - 2] != '\r') return null;
                return storage[0 .. used - 2];
            }
        }
        return null;
    }

    fn body(self: *Reader, output: u64, limit: usize, exact: bool) bool {
        var remaining = limit;
        while (remaining != 0 or !exact) {
            const bytes = self.available() orelse return false;
            if (bytes.len == 0) return !exact;
            if (!exact and bytes.len > remaining) return false;
            const count = @min(remaining, bytes.len);
            mem.append(output, bytes[0..count]);
            self.start += count;
            remaining -= count;
        }
        return true;
    }
};

const Headers = struct {
    status: u32,
    length: ?u64 = null,
    chunked: bool = false,
};

fn token(byte: u8) bool {
    return std.ascii.isAlphanumeric(byte) or std.mem.indexOfScalar(u8, "!#$%&'*+-.^_`|~", byte) != null;
}

fn headerValue(bytes: []const u8) bool {
    for (bytes) |byte| {
        if ((byte < 32 and byte != '\t') or byte == 127) return false;
    }
    return true;
}

fn statusHeaders(reader: *Reader, output: u64) ?Headers {
    var storage: [8192]u8 = undefined;
    const line = reader.line(&storage) orelse return null;
    if (line.len < 12 or (!std.mem.startsWith(u8, line, "HTTP/1.1 ") and !std.mem.startsWith(u8, line, "HTTP/1.0 "))) return null;
    if (line[9] < '1' or line[9] > '5' or !std.ascii.isDigit(line[10]) or !std.ascii.isDigit(line[11])) return null;
    if (line.len > 12 and (line[12] != ' ' or !headerValue(line[13..]))) return null;
    const status = std.fmt.parseInt(u32, line[9..12], 10) catch return null;
    var headers: Headers = .{ .status = status };
    var budget: usize = 65536;
    while (true) {
        const header = reader.line(&storage) orelse return null;
        if (header.len + 2 > budget) return null;
        budget -= header.len + 2;
        if (header.len == 0) break;
        const colon = std.mem.indexOfScalar(u8, header, ':') orelse return null;
        if (colon == 0) return null;
        const name = header[0..colon];
        for (name) |byte| if (!token(byte)) return null;
        const value = std.mem.trim(u8, header[colon + 1 ..], " \t");
        if (!headerValue(value)) return null;
        if (std.ascii.eqlIgnoreCase(name, "content-length")) {
            if (value.len == 0) return null;
            for (value) |byte| if (!std.ascii.isDigit(byte)) return null;
            const length = std.fmt.parseInt(u64, value, 10) catch return null;
            if (headers.length) |previous| if (previous != length) return null;
            headers.length = length;
        } else if (std.ascii.eqlIgnoreCase(name, "transfer-encoding")) {
            if (headers.chunked or !std.ascii.eqlIgnoreCase(value, "chunked")) return null;
            headers.chunked = true;
        }
        if (status >= 200) {
            mem.append(output, header);
            mem.append(output, "\r\n");
        }
    }
    if (headers.chunked and headers.length != null) return null;
    return headers;
}

fn chunkedBody(reader: *Reader, output: u64, limit: usize) bool {
    var storage: [8192]u8 = undefined;
    var remaining = limit;
    while (true) {
        const line = reader.line(&storage) orelse return false;
        if (!headerValue(line)) return false;
        const end = std.mem.indexOfScalar(u8, line, ';') orelse line.len;
        if (end == 0) return false;
        for (line[0..end]) |byte| if (!std.ascii.isHex(byte)) return false;
        const count = std.fmt.parseInt(usize, line[0..end], 16) catch return false;
        if (count == 0) break;
        if (count > remaining or !reader.body(output, count, true)) return false;
        remaining -= count;
        const separator = reader.line(&storage) orelse return false;
        if (separator.len != 0) return false;
    }
    var budget: usize = 65536;
    while (true) {
        const trailer = reader.line(&storage) orelse return false;
        if (trailer.len + 2 > budget or !headerValue(trailer)) return false;
        budget -= trailer.len + 2;
        if (trailer.len == 0) return true;
        const colon = std.mem.indexOfScalar(u8, trailer, ':') orelse return false;
        if (colon == 0) return false;
        for (trailer[0..colon]) |byte| if (!token(byte)) return false;
    }
}

fn send(socket: tcp.Socket, method: []const u8, address: []const u8, parts: url.Url, body: []const u8) bool {
    var storage: [512]u8 = undefined;
    const header = std.fmt.bufPrint(&storage, " HTTP/1.1\r\nHost: {s}\r\nConnection: close\r\nContent-Length: {d}\r\n\r\n", .{ parts.authority.slice(address), body.len }) catch return false;
    const target = address[parts.path.first..if (parts.query) |query| query.end else parts.path.end];
    return net.writeAll(socket, method) and net.writeAll(socket, " ") and
        (parts.path.first != parts.path.end or net.writeAll(socket, "/")) and
        net.writeAll(socket, target) and net.writeAll(socket, header) and net.writeAll(socket, body);
}

export fn ds_http_request(address: u64, method: u64, input: u64, headers: u64, output: u64, limit: u32) callconv(mem.abi) u32 {
    if (!net.supported or headers == output or mem.length(address) > 8192 or mem.length(method) == 0 or mem.length(method) > 32) return 0;
    const uri = mem.Buffer.snapshot(address) orelse return 0;
    defer uri.deinit();
    const parts = url.parse(uri.bytes) orelse return 0;
    if (!std.ascii.eqlIgnoreCase(parts.scheme.slice(uri.bytes), "http")) return 0;
    const verb = mem.Buffer.snapshot(method) orelse return 0;
    defer verb.deinit();
    for (verb.bytes) |byte| if (!token(byte)) return 0;
    const body = mem.Buffer.snapshot(input) orelse return 0;
    defer body.deinit();
    const host = net.resolveHost(parts.host.slice(uri.bytes)) orelse return 0;
    const port = parts.port orelse 80;
    if (port == 0) return 0;
    const socket = tcp.connect(host, port) orelse return 0;
    defer _ = tcp.close(socket);
    if (!send(socket, verb.bytes, uri.bytes, parts, body.bytes)) return 0;

    const header_start = mem.length(headers);
    const body_start = mem.length(output);
    var complete = false;
    defer if (!complete) {
        checked.truncateByteView(headers, header_start);
        checked.truncateByteView(output, body_start);
    };

    var reader: Reader = .{ .socket = socket };
    var response = statusHeaders(&reader, headers) orelse return 0;
    var interim: usize = 0;
    while (response.status < 200) {
        if (response.status == 101 or interim == 8) return 0;
        interim += 1;
        response = statusHeaders(&reader, headers) orelse return 0;
    }
    if (!std.mem.eql(u8, verb.bytes, "HEAD") and response.status != 204 and response.status != 304) {
        if (response.chunked) {
            if (!chunkedBody(&reader, output, limit)) return 0;
        } else if (response.length) |length| {
            if (length > limit or !reader.body(output, @intCast(length), true)) return 0;
        } else if (!reader.body(output, limit, false)) return 0;
    }
    complete = true;
    return response.status;
}
