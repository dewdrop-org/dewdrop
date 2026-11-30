// Canonical ABI shims for the WASI 0.2 interfaces in wasm/sockets-wit.
const std = @import("std");

extern "wasi:sockets/instance-network@0.2.0" fn @"instance-network"() u32;
extern "wasi:sockets/network@0.2.0" fn @"[resource-drop]network"(u32) void;
extern "wasi:sockets/tcp-create-socket@0.2.0" fn @"create-tcp-socket"(u32, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[resource-drop]tcp-socket"(u32) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.start-connect"(u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.start-bind"(u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, u32, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.finish-connect"(u32, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.finish-bind"(u32, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.start-listen"(u32, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.finish-listen"(u32, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.set-listen-backlog-size"(u32, u64, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.accept"(u32, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.local-address"(u32, [*]u8) void;
extern "wasi:sockets/tcp@0.2.0" fn @"[method]tcp-socket.subscribe"(u32) u32;
extern "wasi:io/poll@0.2.0" fn @"[method]pollable.block"(u32) void;
extern "wasi:io/poll@0.2.0" fn @"[resource-drop]pollable"(u32) void;
extern "wasi:io/streams@0.2.0" fn @"[method]input-stream.blocking-read"(u32, u64, [*]u8) void;
extern "wasi:io/streams@0.2.0" fn @"[method]output-stream.blocking-write-and-flush"(u32, [*]const u8, usize, [*]u8) void;
extern "wasi:io/streams@0.2.0" fn @"[resource-drop]input-stream"(u32) void;
extern "wasi:io/streams@0.2.0" fn @"[resource-drop]output-stream"(u32) void;
extern "wasi:io/error@0.2.0" fn @"[resource-drop]error"(u32) void;
extern "wasi:sockets/ip-name-lookup@0.2.0" fn @"resolve-addresses"(u32, [*]const u8, usize, [*]u8) void;
extern "wasi:sockets/ip-name-lookup@0.2.0" fn @"[method]resolve-address-stream.resolve-next-address"(u32, [*]u8) void;
extern "wasi:sockets/ip-name-lookup@0.2.0" fn @"[method]resolve-address-stream.subscribe"(u32) u32;
extern "wasi:sockets/ip-name-lookup@0.2.0" fn @"[resource-drop]resolve-address-stream"(u32) void;

const would_block = 8;
const Pair = struct { input: u32, output: u32 };
pub const Socket = struct { handle: u32, streams: ?Pair = null };

fn word(ret: []const u8, at: usize) u32 {
    return std.mem.readInt(u32, ret[at..][0..4], .little);
}

fn wait(pollable: u32) void {
    defer @"[resource-drop]pollable"(pollable);
    @"[method]pollable.block"(pollable);
}

fn finish(socket: u32, comptime call: fn (u32, [*]u8) callconv(.c) void, ret: []u8, error_offset: usize) bool {
    while (true) {
        call(socket, ret.ptr);
        if (ret[0] == 0) return true;
        if (ret[error_offset] != would_block) return false;
        wait(@"[method]tcp-socket.subscribe"(socket));
    }
}

fn open(ip: u32, service: u16, connecting: bool, backlog: u32) ?Socket {
    var ret: [12]u8 align(4) = undefined;
    @"create-tcp-socket"(0, &ret);
    if (ret[0] != 0) return null;
    const handle = word(&ret, 4);
    var kept = false;
    defer if (!kept) @"[resource-drop]tcp-socket"(handle);
    const network = @"instance-network"();
    defer @"[resource-drop]network"(network);
    const ip0 = ip >> 24;
    const ip1 = (ip >> 16) & 255;
    const ip2 = (ip >> 8) & 255;
    const ip3 = ip & 255;
    if (connecting) {
        @"[method]tcp-socket.start-connect"(handle, network, 0, service, ip0, ip1, ip2, ip3, 0, 0, 0, 0, 0, 0, &ret);
        if (ret[0] != 0 or !finish(handle, @"[method]tcp-socket.finish-connect", &ret, 4)) return null;
        kept = true;
        return .{ .handle = handle, .streams = .{ .input = word(&ret, 4), .output = word(&ret, 8) } };
    }
    @"[method]tcp-socket.start-bind"(handle, network, 0, service, ip0, ip1, ip2, ip3, 0, 0, 0, 0, 0, 0, &ret);
    if (ret[0] != 0 or !finish(handle, @"[method]tcp-socket.finish-bind", &ret, 1)) return null;
    @"[method]tcp-socket.set-listen-backlog-size"(handle, backlog, &ret);
    if (ret[0] != 0) return null;
    @"[method]tcp-socket.start-listen"(handle, &ret);
    if (ret[0] != 0 or !finish(handle, @"[method]tcp-socket.finish-listen", &ret, 1)) return null;
    kept = true;
    return .{ .handle = handle };
}

pub fn connect(ip: u32, service: u16) ?Socket {
    return open(ip, service, true, 0);
}
pub fn listen(ip: u32, service: u16, backlog: u32) ?Socket {
    return open(ip, service, false, backlog);
}

pub fn accept(socket: Socket) ?Socket {
    var ret: [16]u8 align(4) = undefined;
    if (!finish(socket.handle, @"[method]tcp-socket.accept", &ret, 4)) return null;
    return .{ .handle = word(&ret, 4), .streams = .{ .input = word(&ret, 8), .output = word(&ret, 12) } };
}

pub fn port(socket: Socket) ?u16 {
    var ret: [36]u8 align(4) = undefined;
    @"[method]tcp-socket.local-address"(socket.handle, &ret);
    if (ret[0] != 0 or ret[4] != 0) return null;
    return std.mem.readInt(u16, ret[8..10], .little);
}

var read_buffer: ?[]u8 = null;

// A lowered blocking-read only allocates its result list. The caller lends
// the exact destination for that allocation for the duration of the call.
export fn cabi_realloc(old: usize, old_size: usize, alignment: usize, size: usize) usize {
    if (size == 0) return 0;
    const buffer = read_buffer orelse unreachable;
    if (old != 0 or old_size != 0 or alignment != 1 or size > buffer.len) unreachable;
    return @intFromPtr(buffer.ptr);
}

pub fn read(socket: Socket, buffer: []u8) ?usize {
    const streams = socket.streams orelse return null;
    var ret: [12]u8 align(4) = undefined;
    read_buffer = buffer;
    defer read_buffer = null;
    while (true) {
        @"[method]input-stream.blocking-read"(streams.input, buffer.len, &ret);
        if (ret[0] != 0) {
            if (ret[4] == 1) return 0;
            @"[resource-drop]error"(word(&ret, 8));
            return null;
        }
        const count = word(&ret, 8);
        if (count > buffer.len) return null;
        if (count != 0) {
            if (word(&ret, 4) != @intFromPtr(buffer.ptr)) return null;
            return count;
        }
    }
}

pub fn write(socket: Socket, bytes: []const u8) ?usize {
    const streams = socket.streams orelse return null;
    // blocking-write-and-flush has a 4096-byte limit.
    const count = @min(bytes.len, 4096);
    var ret: [12]u8 align(4) = undefined;
    @"[method]output-stream.blocking-write-and-flush"(streams.output, bytes.ptr, count, &ret);
    if (ret[0] == 0) return count;
    if (ret[4] == 0) @"[resource-drop]error"(word(&ret, 8));
    return null;
}

pub fn close(socket: Socket) bool {
    if (socket.streams) |streams| {
        @"[resource-drop]output-stream"(streams.output);
        @"[resource-drop]input-stream"(streams.input);
    }
    @"[resource-drop]tcp-socket"(socket.handle);
    return true;
}

pub fn resolve(name: []const u8) ?u32 {
    if (!std.unicode.utf8ValidateSlice(name)) return null;
    const network = @"instance-network"();
    defer @"[resource-drop]network"(network);
    var ret: [24]u8 align(4) = undefined;
    @"resolve-addresses"(network, name.ptr, name.len, &ret);
    if (ret[0] != 0) return null;
    const handle = word(&ret, 4);
    defer @"[resource-drop]resolve-address-stream"(handle);
    while (true) {
        @"[method]resolve-address-stream.resolve-next-address"(handle, &ret);
        if (ret[0] != 0) {
            if (ret[2] != would_block) return null;
            wait(@"[method]resolve-address-stream.subscribe"(handle));
            continue;
        }
        if (ret[2] == 0) return null;
        if (ret[4] == 0) return std.mem.readInt(u32, ret[6..10], .big);
    }
}
