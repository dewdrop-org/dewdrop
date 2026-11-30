// Desktop worker bindings live in the platform objects linked by link_native.
const Handle = *anyopaque;
const Entry = *const fn (usize) callconv(.c) u8;
extern fn dd_os_task_start(index: usize) ?Handle;
extern fn dd_os_task_join(worker: Handle) bool;
extern fn dd_os_task_wait(address: *const u32, expected: u32) void;
extern fn dd_os_task_wake() void;
extern fn dd_os_task_option(name: [*:0]const u8, buffer: [*]u8, capacity: usize) usize;

pub const Worker = struct {
    handle: ?Handle = null,

    pub fn start(worker: *Worker, _: Entry, index: usize) bool {
        worker.handle = dd_os_task_start(index);
        return worker.handle != null;
    }

    pub fn join(worker: *Worker) bool {
        return dd_os_task_join(worker.handle.?);
    }
};

pub fn wait(address: *const u32, expected: u32) void {
    dd_os_task_wait(address, expected);
}

pub fn wake(_: *const u32, _: bool) void {
    // Desktop waiters share a condition variable and recheck their own word.
    dd_os_task_wake();
}

pub fn environmentOption(name: [:0]const u8, buffer: []u8) []const u8 {
    const count = dd_os_task_option(name.ptr, buffer.ptr, buffer.len);
    return buffer[0..count];
}
