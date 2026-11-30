const target = @import("builtin").target;
const mem = @import("memory.zig");
const wasi = target.cpu.arch == .wasm32;
pub const supported = wasi or target.os.tag == .linux;
const native = @import("linux_tcp.zig");
pub const tcp = if (wasi) @import("wasi_tcp.zig") else native;

const Slot = struct { socket: ?tcp.Socket = null, serial: u32 = 0 };
var sockets: [64]Slot = @splat(.{});

fn save(socket: tcp.Socket) u32 {
    for (&sockets, 0..) |*slot, i| {
        if (slot.socket == null and slot.serial < 0x03ffffff) {
            slot.serial += 1;
            slot.socket = socket;
            return (slot.serial << 6) | @as(u32, @intCast(i));
        }
    }
    _ = tcp.close(socket);
    return 0;
}

fn lookup(handle: u32) ?*Slot {
    const slot = &sockets[handle & 63];
    return if (slot.serial == handle >> 6 and slot.socket != null) slot else null;
}

pub fn resolveHost(host: []const u8) ?u32 {
    if (host.len == 0 or host.len > 253) return null;
    return native.ipv4(host) orelse tcp.resolve(host);
}

pub fn writeAll(socket: tcp.Socket, bytes: []const u8) bool {
    var rest = bytes;
    while (rest.len != 0) {
        const count = tcp.write(socket, rest) orelse return false;
        if (count == 0 or count > rest.len) return false;
        rest = rest[count..];
    }
    return true;
}

export fn ds_tcp_resolve(name: u64) callconv(mem.abi) u64 {
    if (!supported) return 0;
    const length = mem.length(name);
    if (length == 0 or length > 253) return 0;
    var buffer: [253]u8 = undefined;
    for (buffer[0..length], 0..) |*byte, i| byte.* = @truncate(mem.get(name, @intCast(i)));
    const host = buffer[0..length];
    const ip = resolveHost(host) orelse return 0;
    return (@as(u64, 1) << 32) | ip;
}

export fn ds_tcp_connect(ip: u32, port: u32) callconv(mem.abi) u32 {
    if (!supported or port == 0 or port > 65535) return 0;
    return save(tcp.connect(ip, @intCast(port)) orelse return 0);
}

export fn ds_tcp_listen(ip: u32, port: u32, backlog: u32) callconv(mem.abi) u32 {
    if (!supported or port > 65535 or backlog == 0 or backlog > 65535) return 0;
    return save(tcp.listen(ip, @intCast(port), backlog) orelse return 0);
}

export fn ds_tcp_accept(handle: u32) callconv(mem.abi) u32 {
    if (!supported) return 0;
    const slot = lookup(handle) orelse return 0;
    return save(tcp.accept(slot.socket.?) orelse return 0);
}

export fn ds_tcp_port(handle: u32) callconv(mem.abi) u32 {
    if (!supported) return 0;
    const slot = lookup(handle) orelse return 0;
    return tcp.port(slot.socket.?) orelse 0;
}

export fn ds_tcp_read(handle: u32, output: u64, limit: u32) callconv(mem.abi) i32 {
    if (!supported) return -1;
    const slot = lookup(handle) orelse return -1;
    if (limit == 0) return 0;
    var storage: [8192]u8 = undefined;
    const count = tcp.read(slot.socket.?, storage[0..@min(storage.len, limit)]) orelse return -1;
    mem.append(output, storage[0..count]);
    return @intCast(count);
}

export fn ds_tcp_write(handle: u32, input: u64) callconv(mem.abi) bool {
    if (!supported) return false;
    const slot = lookup(handle) orelse return false;
    var storage: [4096]u8 = undefined;
    const length = mem.length(input);
    var at: u32 = 0;
    while (at < length) {
        const chunk = storage[0..@min(storage.len, length - at)];
        for (chunk, 0..) |*byte, i| byte.* = @truncate(mem.get(input, at + @as(u32, @intCast(i))));
        if (!writeAll(slot.socket.?, chunk)) return false;
        at += @intCast(chunk.len);
    }
    return true;
}

export fn ds_tcp_close(handle: u32) callconv(mem.abi) bool {
    if (!supported) return false;
    const slot = lookup(handle) orelse return false;
    const socket = slot.socket.?;
    slot.socket = null;
    return tcp.close(socket);
}
