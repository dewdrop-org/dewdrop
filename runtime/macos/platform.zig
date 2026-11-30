// macOS bindings are confined to libSystem. arm64 MAP_JIT switches the
// owning thread from write access to execute access at publication.
const map_private_anonymous = 0x1002;
const map_jit = 0x800;
const read_write = 3;
const read_exec = 5;
const read_write_exec = 7;

const Thread = *anyopaque;
const Probe = *const fn (*anyopaque) callconv(.c) void;
const ProbeTask = struct { call: Probe, argument: *anyopaque };

extern "System" fn mmap(address: ?*anyopaque, size: usize, prot: c_int, flags: c_int, fd: c_int, offset: i64) [*]u8;
extern "System" fn mprotect(address: [*]u8, size: usize, protection: c_int) c_int;
extern "System" fn munmap(address: [*]u8, size: usize) c_int;
extern "System" fn write(fd: c_int, data: [*]const u8, size: usize) isize;
extern "System" fn _exit(status: c_int) noreturn;
extern "System" fn __error() *c_int;
extern "System" fn pthread_self() Thread;
extern "System" fn pthread_create(thread: *Thread, attributes: ?*anyopaque, routine: *const fn (*anyopaque) callconv(.c) ?*anyopaque, argument: *anyopaque) c_int;
extern "System" fn pthread_join(thread: Thread, result: ?*?*anyopaque) c_int;
extern "System" fn pthread_jit_write_protect_supported_np() c_int;
extern "System" fn pthread_jit_write_protect_np(enabled: c_int) void;
extern "System" fn sys_icache_invalidate(address: [*]u8, size: usize) void;
extern fn dd_main(argc: usize, argv: [*]const [*:0]const u8) u32;

export fn dd_os_reserve(size: usize, code: bool) ?[*]u8 {
    const flags: c_int = map_private_anonymous | if (code) @as(c_int, map_jit) else 0;
    const protection: c_int = if (code) read_write_exec else 0;
    const address = mmap(null, size, protection, flags, -1, 0);
    return if (@intFromPtr(address) == ~@as(usize, 0)) null else address;
}

export fn dd_os_commit(address: [*]u8, size: usize, code: bool) bool {
    if (code and pthread_jit_write_protect_supported_np() != 0) {
        pthread_jit_write_protect_np(0);
        return true;
    }
    return mprotect(address, size, read_write) == 0;
}

export fn dd_os_publish(address: [*]u8, size: usize) bool {
    if (pthread_jit_write_protect_supported_np() != 0) {
        pthread_jit_write_protect_np(1);
        sys_icache_invalidate(address, size);
        return true;
    }
    if (mprotect(address, size, read_exec) != 0) return false;
    sys_icache_invalidate(address, size);
    return true;
}

export fn dd_os_release(address: [*]u8, size: usize) bool {
    return munmap(address, size) == 0;
}

export fn dd_os_write(fd: u32, data: [*]const u8, size: usize) isize {
    const result = write(@intCast(fd), data, size);
    return if (result < 0 and __error().* == 4) -4 else result;
}

export fn dd_os_exit(status: u32) noreturn {
    _exit(@intCast(status));
}

export fn dd_os_thread_key() usize {
    return @intFromPtr(pthread_self());
}

fn probeEntry(argument: *anyopaque) callconv(.c) ?*anyopaque {
    const task: *const ProbeTask = @ptrCast(@alignCast(argument));
    task.call(task.argument);
    return null;
}

export fn dd_os_spawn_probe(call: Probe, argument: *anyopaque) c_int {
    var task: ProbeTask = .{ .call = call, .argument = argument };
    var thread: Thread = undefined;
    if (pthread_create(&thread, null, probeEntry, &task) != 0) return 0;
    if (pthread_join(thread, null) != 0) dd_os_exit(70);
    return 1;
}

export fn main(argc: c_int, argv: [*]const [*:0]const u8) c_int {
    return @intCast(dd_main(@intCast(argc), argv));
}
