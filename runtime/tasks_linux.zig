// The Linux x86-64 runtime starts without libc. The clone trampoline sets FS
// to the worker's key, leaves a guarded stack, and exits only the calling thread.
const std = @import("std");
const linux = std.os.linux;
const platform = @import("platform.zig");
const target = @import("builtin").target;
const entry_abi: std.lang.CallingConvention =
    if (target.os.tag == .windows) .{ .x86_64_sysv = .{} } else .c;

const max_workers = 2;
const max_queue = 16;
const task_count = 64;
const guard_size = 65536;
const stack_size = 1024 * 1024;
const wait_private: linux.FUTEX_OP = .{ .cmd = .WAIT, .private = true };
const wake_private: linux.FUTEX_OP = .{ .cmd = .WAKE, .private = true };

pub const Call = struct {
    entry: usize,
    argument: u32,
    arity: u32,
    recursion: u32,

    pub fn invoke(call: Call) u32 {
        if (call.arity == 0) {
            const entry: *const fn () callconv(entry_abi) u32 = @ptrFromInt(call.entry);
            return entry();
        }
        const entry: *const fn (u32) callconv(entry_abi) u32 = @ptrFromInt(call.entry);
        return entry(call.argument);
    }
};

pub const Local = struct {
    active: ?*anyopaque = null,
    spare: ?*anyopaque = null,
};

const Worker = extern struct {
    key: usize = 0, // FS:0 holds this address, as it does on the owner.
    tid: i32 = 0,
    mapping: ?[*]u8 = null,
};

pub const Fault = enum(u32) { invalid_handle, missing_task, leaked_tasks, stack_reclamation };

const Phase = enum(u32) { free, queued, running, complete };
const Task = struct {
    phase: u32 = @backingInt(Phase.free),
    call: Call = undefined,
    result: u32 = undefined,

    fn get(task: *Task) Phase {
        return @fromBackingInt(@intCast(@atomicLoad(u32, &task.phase, .acquire)));
    }

    fn set(task: *Task, phase: Phase) void {
        @atomicStore(u32, &task.phase, @backingInt(phase), .release);
    }
};

extern fn dd_task_execute(entry: usize, argument: u32, arity: u32, recursion: u32) u32;
extern fn dd_task_release_local() void;
extern fn dd_task_fault(reason: Fault) noreturn;

var workers: [max_workers]Worker = @splat(.{});
var locals: [max_workers]Local = @splat(.{});
var environment: ?[*:null]const ?[*:0]const u8 = null;
var worker_limit: usize = max_workers;
var queue_limit: usize = max_queue;
// Initialization and shutdown are called only by the process owner.
var started = false;
var worker_count: usize = 0;
var stopping = false;

var mutex: u32 = 0;
var pending: u32 = 0;
var sleepers: usize = 0;
var queue: [max_queue]usize = undefined;
var tasks: [task_count]Task = @splat(.{});
var free_slots: u64 = std.math.maxInt(u64);

fn lock() void {
    if (@cmpxchgStrong(u32, &mutex, 0, 1, .acquire, .monotonic) == null) return;
    while (@atomicRmw(u32, &mutex, .Xchg, 2, .acquire) != 0) {
        _ = linux.futex_3arg(&mutex, wait_private, 2);
    }
}

fn unlock() void {
    if (@atomicRmw(u32, &mutex, .Xchg, 0, .release) == 2)
        _ = linux.futex_3arg(&mutex, wake_private, 1);
}

pub fn local(key: usize) ?*Local {
    for (&workers, &locals) |*worker, *storage| {
        if (key == @intFromPtr(worker)) return storage;
    }
    return null;
}

pub fn setEnvironment(entries: [*:null]const ?[*:0]const u8) void {
    environment = entries;
}

fn option(entry: [*:0]const u8, prefix: []const u8, limit: usize) ?usize {
    for (prefix, 0..) |byte, index| {
        if (entry[index] != byte) return null;
    }
    var index = prefix.len;
    if (entry[index] == 0) return null;
    var value: usize = 0;
    while (entry[index] != 0) : (index += 1) {
        const digit = entry[index];
        if (digit < '0' or digit > '9') return null;
        value = value * 10 + digit - '0';
        if (value > limit) return null;
    }
    return value;
}

fn configure() void {
    const entries = environment orelse return;
    var index: usize = 0;
    while (entries[index]) |entry| : (index += 1) {
        if (option(entry, "DEW_TASK_WORKERS=", max_workers)) |count| worker_limit = count;
        if (option(entry, "DEW_TASK_QUEUE=", max_queue)) |count| {
            if (count != 0) queue_limit = count;
        }
    }
}

fn start() void {
    if (started) return;
    started = true;
    configure();
    for (workers[0..worker_limit]) |*worker| {
        const mapping = platform.reserve(guard_size + stack_size, false) orelse break;
        if (!platform.commit(mapping + guard_size, stack_size, false)) {
            _ = platform.release(mapping, guard_size + stack_size);
            break;
        }
        const key = @intFromPtr(worker);
        worker.* = .{ .key = key, .mapping = mapping };
        const flags = linux.CLONE.VM | linux.CLONE.FS | linux.CLONE.FILES | linux.CLONE.SIGHAND |
            linux.CLONE.THREAD | linux.CLONE.SYSVSEM | linux.CLONE.SETTLS |
            linux.CLONE.PARENT_SETTID | linux.CLONE.CHILD_CLEARTID;
        const result = linux.clone(workerMain, @intFromPtr(mapping + guard_size + stack_size), flags, 0, &worker.tid, key, &worker.tid);
        if (linux.errno(result) != .SUCCESS) {
            _ = platform.release(mapping, guard_size + stack_size);
            worker.* = .{};
            break;
        }
        worker_count += 1;
    }
}

fn removeQueued(position: usize, count: u32) *Task {
    const task = &tasks[queue[position]];
    queue[position] = queue[count - 1];
    @atomicStore(u32, &pending, count - 1, .monotonic);
    task.set(.running);
    return task;
}

fn execute(call: Call) u32 {
    return dd_task_execute(call.entry, call.argument, call.arity, call.recursion);
}

fn finish(task: *Task) void {
    task.result = execute(task.call);
    task.set(.complete);
    _ = linux.futex_3arg(&task.phase, wake_private, 1);
}

fn workerMain(_: usize) callconv(.c) u8 {
    while (true) {
        lock();
        if (stopping) {
            unlock();
            dd_task_release_local();
            return 0;
        }
        const count = @atomicLoad(u32, &pending, .monotonic);
        if (count != 0) {
            const task = removeQueued(count - 1, count);
            unlock();
            finish(task);
        } else {
            sleepers += 1;
            unlock();
            _ = linux.futex_3arg(&pending, wait_private, 0);
            lock();
            sleepers -= 1;
            unlock();
        }
    }
}

pub fn spawn(call: Call, owner: bool) u64 {
    if (owner) start();
    lock();
    const count = @atomicLoad(u32, &pending, .monotonic);
    if (worker_count == 0 or count >= queue_limit or free_slots == 0) {
        unlock();
        return completed(execute(call));
    }
    const index = @ctz(free_slots);
    free_slots &= free_slots - 1;
    const task = &tasks[index];
    task.call = call;
    task.set(.queued);
    queue[count] = index;
    @atomicStore(u32, &pending, count + 1, .monotonic);
    const wake = sleepers != 0;
    unlock();
    if (wake) _ = linux.futex_3arg(&pending, wake_private, 1);
    return (@as(u64, index) + 1) << 1;
}

pub fn completed(result: u32) u64 {
    return (@as(u64, result) << 1) | 1;
}

pub fn join(handle: u64) u32 {
    if ((handle & 1) != 0) return @truncate(handle >> 1);
    if (handle == 0 or handle > task_count * 2) dd_task_fault(.invalid_handle);
    const index: usize = @intCast((handle >> 1) - 1);
    const task = &tasks[index];
    if (task.get() == .queued) {
        lock();
        const count = @atomicLoad(u32, &pending, .monotonic);
        for (queue[0..count], 0..) |queued, position| {
            if (queued != index) continue;
            _ = removeQueued(position, count);
            unlock();
            finish(task);
            return collect(task, index);
        }
        unlock();
    }
    while (true) switch (task.get()) {
        .running => _ = linux.futex_3arg(&task.phase, wait_private, @backingInt(Phase.running)),
        .complete => return collect(task, index),
        else => dd_task_fault(.missing_task),
    };
}

fn collect(task: *Task, index: usize) u32 {
    const result = task.result;
    lock();
    task.set(.free);
    free_slots |= @as(u64, 1) << @intCast(index);
    unlock();
    return result;
}

pub fn shutdown() void {
    if (worker_count == 0) return;
    lock();
    if (free_slots != std.math.maxInt(u64)) dd_task_fault(.leaked_tasks);
    stopping = true;
    // Change the futex word so a worker between unlock and wait cannot sleep.
    @atomicStore(u32, &pending, std.math.maxInt(u32), .monotonic);
    unlock();
    _ = linux.futex_3arg(&pending, wake_private, std.math.maxInt(i32));
    for (workers[0..worker_count]) |*worker| {
        while (true) {
            const tid = @atomicLoad(i32, &worker.tid, .acquire);
            if (tid == 0) break;
            // The kernel clears CHILD_CLEARTID and wakes a shared futex.
            _ = linux.futex_3arg(&worker.tid, .{ .cmd = .WAIT, .private = false }, @bitCast(tid));
        }
        if (!platform.release(worker.mapping.?, guard_size + stack_size)) dd_task_fault(.stack_reclamation);
    }
}
