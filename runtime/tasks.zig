const std = @import("std");
const platform = @import("platform.zig");
const target = @import("builtin").target;
const linux = target.os.tag == .linux;
const backend = if (linux) @import("tasks_linux.zig") else @import("tasks_desktop.zig");
const entry_abi: std.lang.CallingConvention =
    if (target.os.tag == .windows and target.cpu.arch == .x86_64) .{ .x86_64_sysv = .{} } else .c;

const max_workers = 2;
const max_queue = 16;
const task_count = 64;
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

pub const Fault = enum(u32) { invalid_handle, missing_task, leaked_tasks, worker_reclamation };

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

var workers: [max_workers]backend.Worker = @splat(.{});
var worker_keys: [max_workers]usize = @splat(0);
var locals: [max_workers]Local = @splat(.{});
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
        backend.wait(&mutex, 2);
    }
}

fn unlock() void {
    if (@atomicRmw(u32, &mutex, .Xchg, 0, .release) == 2)
        backend.wake(&mutex, false);
}

pub fn local(key: usize) ?*Local {
    if (key == 0) return null;
    for (&worker_keys, &locals) |*registered, *storage| {
        if (key == @atomicLoad(usize, registered, .acquire)) return storage;
    }
    return null;
}

pub fn setEnvironment(entries: [*:null]const ?[*:0]const u8) void {
    backend.setEnvironment(entries);
}

fn option(name: [:0]const u8, limit: usize) ?usize {
    var buffer: [16]u8 = undefined;
    const value = backend.environmentOption(name, &buffer);
    if (value.len == 0) return null;
    var count: usize = 0;
    for (value) |digit| {
        if (digit < '0' or digit > '9') return null;
        count = count * 10 + digit - '0';
        if (count > limit) return null;
    }
    return count;
}

fn start() void {
    if (started) return;
    started = true;
    if (option("DEW_TASK_WORKERS", max_workers)) |count| worker_limit = count;
    if (option("DEW_TASK_QUEUE", max_queue)) |count| {
        if (count != 0) queue_limit = count;
    }
    for (workers[0..worker_limit], 0..) |*worker, index| {
        if (!worker.start(workerMain, index)) break;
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
    backend.wake(&task.phase, false);
}

pub fn workerMain(index: usize) callconv(.c) u8 {
    @atomicStore(usize, &worker_keys[index], platform.threadKey(), .release);
    while (true) {
        lock();
        if (stopping) {
            unlock();
            dd_task_release_local();
            @atomicStore(usize, &worker_keys[index], 0, .release);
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
            backend.wait(&pending, 0);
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
    if (wake) backend.wake(&pending, false);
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
        .running => backend.wait(&task.phase, @backingInt(Phase.running)),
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
    backend.wake(&pending, true);
    for (workers[0..worker_count]) |*worker| {
        if (!worker.join()) dd_task_fault(.worker_reclamation);
    }
}
