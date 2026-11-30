// macOS bindings are confined to libSystem. arm64 MAP_JIT switches the
// owning thread from write access to execute access at publication.
const map_private_anonymous = 0x1002;
const map_jit = 0x800;
const read_write = 3;
const read_exec = 5;
const read_write_exec = 7;

const c = @import("std").c;
const worker_stack_size = 1024 * 1024;
extern fn dd_task_worker_main(index: usize) u8;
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
extern "System" fn pthread_attr_init(attributes: *c.pthread_attr_t) c_int;
extern "System" fn pthread_attr_setstacksize(attributes: *c.pthread_attr_t, size: usize) c_int;
extern "System" fn pthread_attr_destroy(attributes: *c.pthread_attr_t) c_int;
extern "System" fn pthread_mutex_lock(mutex: *c.pthread_mutex_t) c_int;
extern "System" fn pthread_mutex_unlock(mutex: *c.pthread_mutex_t) c_int;
extern "System" fn pthread_cond_wait(condition: *c.pthread_cond_t, mutex: *c.pthread_mutex_t) c_int;
extern "System" fn pthread_cond_broadcast(condition: *c.pthread_cond_t) c_int;
extern "System" fn getenv(name: [*:0]const u8) ?[*:0]const u8;
var task_wait_mutex: c.pthread_mutex_t = .{};
var task_condition: c.pthread_cond_t = .{};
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

fn taskEntry(argument: *anyopaque) callconv(.c) ?*anyopaque {
    _ = dd_task_worker_main(@intFromPtr(argument) - 1);
    return null;
}

export fn dd_os_task_start(index: usize) ?Thread {
    var attributes: c.pthread_attr_t = undefined;
    if (pthread_attr_init(&attributes) != 0) return null;
    defer if (pthread_attr_destroy(&attributes) != 0) dd_os_exit(70);
    if (pthread_attr_setstacksize(&attributes, worker_stack_size) != 0) return null;
    var thread: Thread = undefined;
    if (pthread_create(&thread, &attributes, taskEntry, @ptrFromInt(index + 1)) != 0) return null;
    return thread;
}

export fn dd_os_task_join(worker: Thread) bool {
    return pthread_join(worker, null) == 0;
}

export fn dd_os_task_wait(address: *const u32, expected: u32) void {
    if (pthread_mutex_lock(&task_wait_mutex) != 0) dd_os_exit(70);
    if (@atomicLoad(u32, address, .acquire) == expected and
        pthread_cond_wait(&task_condition, &task_wait_mutex) != 0) dd_os_exit(70);
    if (pthread_mutex_unlock(&task_wait_mutex) != 0) dd_os_exit(70);
}

export fn dd_os_task_wake() void {
    if (pthread_mutex_lock(&task_wait_mutex) != 0) dd_os_exit(70);
    if (pthread_cond_broadcast(&task_condition) != 0) dd_os_exit(70);
    if (pthread_mutex_unlock(&task_wait_mutex) != 0) dd_os_exit(70);
}

export fn dd_os_task_option(name: [*:0]const u8, buffer: [*]u8, capacity: usize) usize {
    const value = getenv(name) orelse return 0;
    for (0..capacity) |i| {
        if (value[i] == 0) return i;
        buffer[i] = value[i];
    }
    return 0;
}

export fn main(argc: c_int, argv: [*]const [*:0]const u8) c_int {
    return @intCast(dd_main(@intCast(argc), argv));
}
