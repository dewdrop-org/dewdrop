const std = @import("std");
const os = std.os.linux;

pub const Socket = struct { fd: i32, connected: bool };

fn address(ip: u32, service: u16) os.sockaddr.in {
    return .{ .port = std.mem.nativeToBig(u16, service), .addr = std.mem.nativeToBig(u32, ip) };
}

fn socket(kind: u32) ?i32 {
    const result = os.socket(os.AF.INET, kind | os.SOCK.CLOEXEC, 0);
    return if (os.errno(result) == .SUCCESS) @intCast(result) else null;
}

pub fn connect(ip: u32, service: u16) ?Socket {
    const fd = socket(os.SOCK.STREAM) orelse return null;
    const addr = address(ip, service);
    const result = os.connect(fd, &addr, @sizeOf(os.sockaddr.in));
    if (os.errno(result) == .SUCCESS) return .{ .fd = fd, .connected = true };
    if (os.errno(result) == .INTR) {
        var ready = [1]os.pollfd{.{ .fd = fd, .events = os.POLL.OUT, .revents = 0 }};
        var completed = false;
        while (true) {
            const count = os.poll(&ready, 1, -1);
            switch (os.errno(count)) {
                .SUCCESS => if (count == 1) {
                    completed = true;
                    break;
                } else continue,
                .INTR => continue,
                else => break,
            }
        }
        var status: i32 = 0;
        var length: os.socklen_t = @sizeOf(i32);
        if (completed and os.errno(os.getsockopt(fd, os.SOL.SOCKET, os.SO.ERROR, std.mem.asBytes(&status).ptr, &length)) == .SUCCESS and
            length == @sizeOf(i32) and status == 0) return .{ .fd = fd, .connected = true };
    }
    _ = os.close(fd);
    return null;
}

pub fn listen(ip: u32, service: u16, backlog: u32) ?Socket {
    const fd = socket(os.SOCK.STREAM) orelse return null;
    const addr = address(ip, service);
    if (os.errno(os.bind(fd, @ptrCast(&addr), @sizeOf(os.sockaddr.in))) == .SUCCESS and
        os.errno(os.listen(fd, backlog)) == .SUCCESS) return .{ .fd = fd, .connected = false };
    _ = os.close(fd);
    return null;
}

pub fn accept(listener: Socket) ?Socket {
    if (listener.connected) return null;
    while (true) {
        const result = os.accept4(listener.fd, null, null, os.SOCK.CLOEXEC);
        switch (os.errno(result)) {
            .SUCCESS => return .{ .fd = @intCast(result), .connected = true },
            .INTR => continue,
            else => return null,
        }
    }
}

pub fn port(sock: Socket) ?u16 {
    var addr: os.sockaddr.in = undefined;
    var len: os.socklen_t = @sizeOf(os.sockaddr.in);
    if (os.errno(os.getsockname(sock.fd, @ptrCast(&addr), &len)) != .SUCCESS) return null;
    return std.mem.bigToNative(u16, addr.port);
}

pub fn read(sock: Socket, bytes: []u8) ?usize {
    if (!sock.connected) return null;
    while (true) {
        const result = os.read(sock.fd, bytes.ptr, bytes.len);
        switch (os.errno(result)) {
            .SUCCESS => return result,
            .INTR => continue,
            else => return null,
        }
    }
}

pub fn write(sock: Socket, bytes: []const u8) ?usize {
    if (!sock.connected) return null;
    while (true) {
        const result = os.sendto(sock.fd, bytes.ptr, bytes.len, os.MSG.NOSIGNAL, null, 0);
        switch (os.errno(result)) {
            .SUCCESS => return result,
            .INTR => continue,
            else => return null,
        }
    }
}

pub fn close(sock: Socket) bool {
    return os.errno(os.close(sock.fd)) == .SUCCESS;
}

pub fn ipv4(name: []const u8) ?u32 {
    var fields = std.mem.splitScalar(u8, name, '.');
    var ip: u32 = 0;
    for (0..4) |_| {
        const text = fields.next() orelse return null;
        if (text.len == 0 or text.len > 3) return null;
        for (text) |byte| if (!std.ascii.isDigit(byte)) return null;
        ip = (ip << 8) | (std.fmt.parseInt(u8, text, 10) catch return null);
    }
    if (fields.next() != null) return null;
    return ip;
}

fn config(path: [:0]const u8, output: []u8) []const u8 {
    const result = os.openat(os.AT.FDCWD, path, .{ .CLOEXEC = true }, 0);
    if (os.errno(result) != .SUCCESS) return "";
    const fd: i32 = @intCast(result);
    defer _ = os.close(fd);
    var length: usize = 0;
    while (length < output.len) {
        const rest = output[length..];
        const used = os.read(fd, rest.ptr, rest.len);
        switch (os.errno(used)) {
            .SUCCESS => if (used == 0) break else {
                length += used;
            },
            .INTR => continue,
            else => return "",
        }
    }
    return output[0..length];
}

fn dnsNameEnd(bytes: []const u8, start: usize) ?usize {
    var i = start;
    while (i < bytes.len) {
        const length = bytes[i];
        i += 1;
        if (length == 0) return i;
        if (length >= 192) return if (i < bytes.len) i + 1 else null;
        if (length > 63 or length > bytes.len - i) return null;
        i += length;
    }
    return null;
}

fn readExact(sock: Socket, bytes: []u8) bool {
    var used: usize = 0;
    while (used < bytes.len) {
        const count = read(sock, bytes[used..]) orelse return false;
        if (count == 0 or count > bytes.len - used) return false;
        used += count;
    }
    return true;
}

fn writeAll(sock: Socket, bytes: []const u8) bool {
    var used: usize = 0;
    while (used < bytes.len) {
        const count = write(sock, bytes[used..]) orelse return false;
        if (count == 0 or count > bytes.len - used) return false;
        used += count;
    }
    return true;
}

fn dnsAnswer(query: []const u8, response: []const u8, entropy: *const [2]u8) ?u32 {
    const end = query.len;
    if (response.len < end or response.len < 12) return null;
    if (!std.mem.eql(u8, entropy, response[0..2]) or (response[2] & 0x80) == 0 or
        (response[2] & 0x78) != 0 or (response[2] & 2) != 0 or
        (response[3] & 15) != 0 or response[4] != 0 or response[5] != 1 or
        !std.ascii.eqlIgnoreCase(query[12..end], response[12..end])) return null;
    const answers = std.mem.readInt(u16, response[6..8], .big);
    var at = end;
    for (0..answers) |_| {
        at = dnsNameEnd(response, at) orelse return null;
        if (response.len - at < 10) return null;
        const kind = std.mem.readInt(u16, response[at..][0..2], .big);
        const class = std.mem.readInt(u16, response[at + 2 ..][0..2], .big);
        const size = std.mem.readInt(u16, response[at + 8 ..][0..2], .big);
        at += 10;
        if (size > response.len - at) return null;
        if (kind == 1 and class == 1 and size == 4) return std.mem.readInt(u32, response[at..][0..4], .big);
        at += size;
    }
    return null;
}

fn dnsTcp(query: []const u8, server: u32, entropy: *const [2]u8) ?u32 {
    const sock = connect(server, 53) orelse return null;
    defer _ = close(sock);
    var prefix: [2]u8 = undefined;
    std.mem.writeInt(u16, &prefix, @intCast(query.len), .big);
    if (!writeAll(sock, &prefix) or !writeAll(sock, query)) return null;
    if (!readExact(sock, &prefix)) return null;
    const size = std.mem.readInt(u16, &prefix, .big);
    if (size < query.len) return null;
    var response: [65535]u8 = undefined;
    if (!readExact(sock, response[0..size])) return null;
    return dnsAnswer(query, response[0..size], entropy);
}

fn dnsQuery(name: []const u8, server: u32) ?u32 {
    var query: [272]u8 = @splat(0);
    if (name.len == 0 or name.len > 253) return null;
    const fd = socket(os.SOCK.DGRAM) orelse return null;
    defer _ = os.close(fd);
    var entropy: [2]u8 = undefined;
    if (os.getrandom(&entropy, 2, 0) != 2) return null;
    query[0..2].* = entropy;
    query[2] = 1; // recursion desired
    query[5] = 1; // one question
    var labels = std.mem.splitScalar(u8, name, '.');
    var end: usize = 12;
    while (labels.next()) |label| {
        if (label.len == 0 or label.len > 63) return null;
        for (label) |byte| {
            if (!std.ascii.isAlphanumeric(byte) and byte != '-') return null;
        }
        query[end] = @intCast(label.len);
        @memcpy(query[end + 1 ..][0..label.len], label);
        end += label.len + 1;
    }
    query[end..][0..5].* = .{ 0, 0, 1, 0, 1 }; // root, type A, class IN
    end += 5;
    const addr = address(server, 53);
    if (os.errno(os.connect(fd, &addr, @sizeOf(os.sockaddr.in))) != .SUCCESS) return null;
    if (os.sendto(fd, &query, end, os.MSG.NOSIGNAL, null, 0) != end) return null;
    var ready = [1]os.pollfd{.{ .fd = fd, .events = os.POLL.IN, .revents = 0 }};
    if (os.poll(&ready, 1, 1500) != 1 or (ready[0].revents & os.POLL.IN) == 0) return null;
    var response: [512]u8 = undefined;
    const received = os.read(fd, &response, response.len);
    if (os.errno(received) != .SUCCESS) return null;
    const count: usize = received;
    if (count < end or count > response.len) return null;
    if ((response[2] & 2) != 0) return dnsTcp(query[0..end], server, &entropy);
    return dnsAnswer(query[0..end], response[0..count], &entropy);
}

pub fn resolve(name: []const u8) ?u32 {
    var storage: [8192]u8 = undefined;
    var lines = std.mem.splitScalar(u8, config("/etc/hosts", &storage), '\n');
    while (lines.next()) |line| {
        const entry = line[0 .. std.mem.indexOfScalar(u8, line, '#') orelse line.len];
        var fields = std.mem.tokenizeAny(u8, entry, " \t\r");
        const ip = ipv4(fields.next() orelse continue) orelse continue;
        while (fields.next()) |alias| if (std.ascii.eqlIgnoreCase(alias, name)) return ip;
    }
    if (std.ascii.eqlIgnoreCase("localhost", name)) return 0x7f000001;
    lines = std.mem.splitScalar(u8, config("/etc/resolv.conf", &storage), '\n');
    var attempts: usize = 0;
    while (lines.next()) |line| {
        var fields = std.mem.tokenizeAny(u8, line, " \t\r");
        if (!std.mem.eql(u8, fields.next() orelse continue, "nameserver")) continue;
        const server = ipv4(fields.next() orelse continue) orelse continue;
        if (attempts == 3) break;
        attempts += 1;
        const absolute = if (std.mem.endsWith(u8, name, ".")) name[0 .. name.len - 1] else name;
        if (dnsQuery(absolute, server)) |ip| return ip;
    }
    return null;
}
