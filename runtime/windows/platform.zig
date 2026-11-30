// The process uses only kernel32. Dew functions retain the compiler's
// documented native ABI; these bindings use the Windows system ABI.
const Handle = *anyopaque;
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

fn space(value: u16) bool {
    return value == ' ' or value == '\t';
}

export fn mainCRTStartup() noreturn {
    const line = GetCommandLineW();
    var index: usize = 0;
    var quoted = false;
    // argv[0] may be quoted and is otherwise irrelevant to the runtime.
    while (line[index] != 0 and (quoted or !space(line[index]))) : (index += 1) {
        if (line[index] == '"') quoted = !quoted;
    }
    while (space(line[index])) : (index += 1) {}
    var argv: [2][*:0]const u8 = .{ "", "" };
    if (line[index] == 0) ExitProcess(dd_main(1, &argv));

    var option: [32]u8 = undefined;
    quoted = line[index] == '"';
    if (quoted) index += 1;
    var count: usize = 0;
    while (line[index] != 0 and (if (quoted) line[index] != '"' else !space(line[index]))) : (index += 1) {
        if (line[index] > 127 or count == option.len - 1) ExitProcess(2);
        option[count] = @intCast(line[index]);
        count += 1;
    }
    if (quoted) {
        if (line[index] != '"') ExitProcess(2);
        index += 1;
    }
    while (space(line[index])) : (index += 1) {}
    if (line[index] != 0) ExitProcess(2);
    option[count] = 0;
    argv[1] = option[0..count :0].ptr;
    ExitProcess(dd_main(2, &argv));
}
