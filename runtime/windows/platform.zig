// The process uses only kernel32. Dew functions retain the compiler's
// documented native ABI; these bindings use the Windows system ABI.
const Handle = *anyopaque;
const std = @import("std");
const windows = std.os.windows;
const worker_stack_size = 1024 * 1024;
extern fn dd_task_worker_main(index: usize) u8;
const Probe = *const fn (*anyopaque) callconv(.c) void;
const ProbeTask = struct { call: Probe, argument: *anyopaque };

extern "kernel32" fn VirtualAlloc(address: ?[*]u8, size: usize, kind: u32, protect: u32) ?[*]u8;
extern "kernel32" fn VirtualProtect(address: [*]u8, size: usize, protect: u32, previous: *u32) c_int;
extern "kernel32" fn VirtualFree(address: [*]u8, size: usize, kind: u32) c_int;
extern "kernel32" fn FlushInstructionCache(process: Handle, address: [*]const u8, size: usize) c_int;
extern "kernel32" fn GetCurrentProcess() Handle;
extern "kernel32" fn GetCurrentThreadId() u32;
extern "kernel32" fn GetStdHandle(id: u32) ?Handle;
extern "kernel32" fn WriteFile(handle: Handle, data: [*]const u8, size: u32, written: *u32, overlapped: ?*anyopaque) c_int;
extern "kernel32" fn ExitProcess(status: u32) noreturn;
extern "kernel32" fn CreateThread(attributes: ?*anyopaque, stack_size: usize, routine: *const fn (*anyopaque) callconv(.c) u32, argument: *anyopaque, flags: u32, id: ?*u32) ?Handle;
extern "kernel32" fn WaitForSingleObject(handle: Handle, milliseconds: u32) u32;
extern "kernel32" fn CloseHandle(handle: Handle) c_int;
extern "kernel32" fn GetCommandLineW() [*:0]const u16;
extern "kernel32" fn AcquireSRWLockExclusive(lock: *windows.SRWLOCK) void;
extern "kernel32" fn ReleaseSRWLockExclusive(lock: *windows.SRWLOCK) void;
extern "kernel32" fn SleepConditionVariableSRW(condition: *windows.CONDITION_VARIABLE, lock: *windows.SRWLOCK, milliseconds: u32, flags: u32) c_int;
extern "kernel32" fn WakeAllConditionVariable(condition: *windows.CONDITION_VARIABLE) void;
extern "kernel32" fn GetEnvironmentVariableA(name: [*:0]const u8, buffer: [*]u8, capacity: u32) u32;
var task_wait_lock = windows.SRWLOCK_INIT;
var task_condition = windows.CONDITION_VARIABLE_INIT;
extern fn dd_main(argc: usize, argv: [*]const [*:0]const u8) u32;

export fn dd_os_reserve(size: usize, _: bool) ?[*]u8 {
    return VirtualAlloc(null, size, 0x2000, 1); // MEM_RESERVE, PAGE_NOACCESS
}

export fn dd_os_commit(address: [*]u8, size: usize, _: bool) bool {
    return VirtualAlloc(address, size, 0x1000, 4) == address; // MEM_COMMIT, PAGE_READWRITE
}

export fn dd_os_publish(address: [*]u8, size: usize) bool {
    var previous: u32 = undefined;
    if (VirtualProtect(address, size, 0x20, &previous) == 0) return false; // PAGE_EXECUTE_READ
    return FlushInstructionCache(GetCurrentProcess(), address, size) != 0;
}

export fn dd_os_release(address: [*]u8, _: usize) bool {
    return VirtualFree(address, 0, 0x8000) != 0; // MEM_RELEASE
}

export fn dd_os_write(fd: u32, data: [*]const u8, size: usize) isize {
    const id: i32 = if (fd == 1) -11 else -12; // STD_OUTPUT_HANDLE, STD_ERROR_HANDLE
    const handle = GetStdHandle(@bitCast(id)) orelse return -1;
    if (@intFromPtr(handle) == ~@as(usize, 0)) return -1;
    var written: u32 = 0;
    if (WriteFile(handle, data, @intCast(@min(size, 0xffffffff)), &written, null) == 0) return -1;
    return @intCast(written);
}

export fn dd_os_exit(status: u32) noreturn {
    ExitProcess(status);
}

export fn dd_os_thread_key() usize {
    return GetCurrentThreadId();
}

fn probeEntry(argument: *anyopaque) callconv(.c) u32 {
    const task: *const ProbeTask = @ptrCast(@alignCast(argument));
    task.call(task.argument);
    return 0;
}

export fn dd_os_spawn_probe(call: Probe, argument: *anyopaque) c_int {
    var task: ProbeTask = .{ .call = call, .argument = argument };
    const thread = CreateThread(null, 0, probeEntry, &task, 0, null) orelse return 0;
    if (WaitForSingleObject(thread, 0xffffffff) != 0) ExitProcess(70);
    return @intFromBool(CloseHandle(thread) != 0);
}

fn taskEntry(argument: *anyopaque) callconv(.c) u32 {
    return dd_task_worker_main(@intFromPtr(argument) - 1);
}

export fn dd_os_task_start(index: usize) ?Handle {
    // STACK_SIZE_PARAM_IS_A_RESERVATION leaves stack growth and its guard to Windows.
    return CreateThread(null, worker_stack_size, taskEntry, @ptrFromInt(index + 1), 0x10000, null);
}

export fn dd_os_task_join(worker: Handle) bool {
    const waited = WaitForSingleObject(worker, 0xffffffff) == 0;
    return CloseHandle(worker) != 0 and waited;
}

export fn dd_os_task_wait(address: *const u32, expected: u32) void {
    AcquireSRWLockExclusive(&task_wait_lock);
    if (@atomicLoad(u32, address, .acquire) == expected and
        SleepConditionVariableSRW(&task_condition, &task_wait_lock, 0xffffffff, 0) == 0) ExitProcess(70);
    ReleaseSRWLockExclusive(&task_wait_lock);
}

export fn dd_os_task_wake() void {
    AcquireSRWLockExclusive(&task_wait_lock);
    WakeAllConditionVariable(&task_condition);
    ReleaseSRWLockExclusive(&task_wait_lock);
}

export fn dd_os_task_option(name: [*:0]const u8, buffer: [*]u8, capacity: usize) usize {
    const length = GetEnvironmentVariableA(name, buffer, @intCast(capacity));
    return if (length < capacity) length else 0;
}

export fn mainCRTStartup() noreturn {
    const line = std.mem.span(GetCommandLineW());
    // Each argument needs at least one code unit plus a separator, and each
    // code unit needs at most three bytes in the parser's UTF-8 buffer.
    const argument_capacity = line.len / 2 + 2;
    const bytes = argument_capacity * @sizeOf([*:0]const u8) + 3 * line.len + 1;
    // MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE. The OS frees this on exit.
    const storage = VirtualAlloc(null, bytes, 0x3000, 4) orelse ExitProcess(2);
    var buffer = std.heap.FixedBufferAllocator.init(storage[0..bytes]);
    const allocator = buffer.allocator();
    const argv = allocator.alloc([*:0]const u8, argument_capacity) catch ExitProcess(2);
    var arguments = std.process.Args.Iterator.Windows.init(allocator, line) catch ExitProcess(2);
    _ = arguments.skip(); // The runtime ignores argv[0].
    argv[0] = "";
    var argc: usize = 1;
    while (arguments.next()) |argument| {
        argv[argc] = argument.ptr;
        argc += 1;
    }
    ExitProcess(dd_main(argc, argv.ptr));
}
