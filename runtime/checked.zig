const platform_target = @import("builtin").target;
const wasm = platform_target.cpu.arch == .wasm32;
pub const dew_abi: @import("std").lang.CallingConvention =
    if (platform_target.os.tag == .windows and platform_target.cpu.arch == .x86_64) .{ .x86_64_sysv = .{} } else .c;
const platform = if (wasm) @import("wasm/platform.zig") else @import("platform.zig");

const page = 65536;
const linux = platform_target.os.tag == .linux;
pub const dew_tasks = true;
const root_module = @import("root");
const task_support = if (@hasDecl(root_module, "dew_tasks")) root_module.dew_tasks else true;
const native_tasks = task_support and switch (platform_target.cpu.arch) {
    .x86_64, .aarch64 => true,
    else => false,
};
const parallel_tasks = native_tasks and switch (platform_target.os.tag) {
    .linux, .windows, .macos => true,
    else => false,
};
const task_pool = @import("tasks.zig");
const items = 256;
const arrays = 80;
const fixed_arrays = 64;
const overflow_items = 8;
const scratch_bits = 7;
const scratch_mask = (1 << scratch_bits) - 1;
const arena_handle = 1 << 31;

// Keep two Linux scratch mappings for routines that build a tape and encode
// its body in the same frame. A spare from a large array releases its pages.
var spare_scratch: [2][*]u8 = undefined;
var spare_count: usize = 0;

fn recycleScratch(buffer: [*]u8, extent: usize, words: u32) bool {
    if ((parallel_tasks and !isOwner()) or extent != page or spare_count == spare_scratch.len) return false;
    if (words > 1024 and !platform.discardScratch(buffer, extent)) return false;
    spare_scratch[spare_count] = buffer;
    spare_count += 1;
    return true;
}

fn takeScratch(extent: usize) ?[*]u8 {
    if (linux and (!parallel_tasks or isOwner()) and extent == page and spare_count != 0) {
        spare_count -= 1;
        return spare_scratch[spare_count];
    }
    return platform.allocateScratch(extent);
}

const Slot = struct {
    length: u32 = 0,
    serial: u32 = 0,
    has_references: bool = false,
    growable: bool = false,
    storage: ?[*]u32 = null,
    extent: usize = 0,
    inline_capacity: u32 = items,

    fn data(slot: *Slot) [*]u32 {
        return slot.storage.?;
    }

    fn invalidateReferences(slot: *Slot) void {
        if (!slot.has_references) return;
        if (slot.serial == 0x01ffffff) trap("array reference identity exhausted");
        slot.serial += 1;
        slot.has_references = false;
    }

    fn release(slot: *Slot) void {
        if (slot.extent != 0) {
            const buffer: [*]u8 = @ptrCast(slot.storage.?);
            if (wasm) {
                platform.freeScratch(buffer, slot.extent);
            } else if (!(linux and recycleScratch(buffer, slot.extent, slot.length)) and !platform.release(buffer, slot.extent)) {
                trap("array reclamation failed");
            }
            slot.storage = null;
            slot.extent = 0;
        }
    }

    inline fn grow(slot: *Slot, length: u32) void {
        if (length <= slot.inline_capacity or @as(u64, length) * 4 <= slot.extent) return;
        slot.expand(length);
    }

    noinline fn expand(slot: *Slot, length: u32) void {
        if (!slot.growable) trap("fixed aggregate storage cannot grow");
        const bytes = @as(u64, length) * 4;
        var extent: usize = @max(page, slot.extent);
        while (extent < bytes) {
            if (extent > ~@as(usize, 0) / 2) trap("array storage exhausted");
            extent *= 2;
        }
        if (linux) {
            if (slot.extent != 0) {
                // Array references identify the slot and element, so the mapping may move.
                const old: [*]u8 = @ptrCast(slot.storage.?);
                if (platform.resizeScratch(old, slot.extent, extent)) |resized| {
                    slot.storage = @ptrCast(@alignCast(resized));
                    slot.extent = extent;
                    return;
                }
            }
        }
        const buffer = if (wasm or linux)
            takeScratch(extent) orelse trap("array storage exhausted")
        else buffer: {
            const reservation = platform.reserve(extent, false) orelse trap("array storage exhausted");
            if (!platform.commit(reservation, extent, false)) trap("array commit failed");
            break :buffer reservation;
        };
        const aligned: [*]align(@alignOf(u32)) u8 = @alignCast(buffer);
        const words: [*]u32 = @ptrCast(aligned);
        @memcpy(words[0..slot.length], slot.data()[0..slot.length]);
        slot.release();
        slot.storage = words;
        slot.extent = extent;
    }
};
const Root = struct {
    data: ?[*]u8 = null,
    count: u32 = 0,
    stride: u32 = 0,
    capacity: u32 = 0,
    committed: usize = 0,
    reserved: usize = 0,
};
const CodePage = struct {
    data: ?[*]u8 = null,
    ready: bool = false,
    published: bool = false,
    leased: bool = false,
};
const Context = struct {
    code: CodePage = .{},
    code_serial: u32 = 0,
    roots: [8]Root = @splat(.{}),
    armed: [32]bool = @splat(false),
    depth: u32 = 0,
    top: u32 = 0,
    arena_top: u32 = 0,
    recursion: u32 = 0,
    scratch: [arrays]Slot = @splat(.{}),
    arena: [256]Slot = @splat(.{}),
    // Keep slot metadata compact. Active slots point to their fixed backing
    // here until a growable array needs a separate mapping.
    scratch_words: [fixed_arrays][items]u32 = @splat(@splat(0)),
    overflow_words: [arrays - fixed_arrays][overflow_items]u32 = @splat(@splat(0)),
    arena_words: [256][items]u32 = @splat(@splat(0)),
    output: ?[*]u8 = null,
    written: usize = 0,
};

var state: Context = .{};
var owner_key: usize = 0;
var command_started = false;

const TaskActivation = struct {
    context: Context,
    next: ?*TaskActivation,
};
const task_activation_extent = ((@sizeOf(TaskActivation) + page - 1) / page) * page;
var owner_task_local: task_pool.Local = .{};

fn taskLocal() ?*task_pool.Local {
    if (isOwner()) return &owner_task_local;
    return task_pool.local(platform.threadKey());
}

const Entry = *const fn (u32) callconv(dew_abi) u32;
const Main = *const fn () callconv(dew_abi) u32;
extern const dd_run_entry: ?Entry;
extern const dd_main_entry: ?Main;
extern const dd_event_entry: ?Entry;
extern const dd_bridge_entry: ?Entry;
extern const dd_before_run: ?*const fn () callconv(.c) void;
const compiler_options = @import("compiler_options.zig");
extern const dd_compiler_options: ?*compiler_options.Options;
extern fn dd_bridge(entry: Entry, value: u32) callconv(dew_abi) u32;
extern const dd_stub_start: u8;
extern const dd_stub_target: u8;
extern const dd_stub_bias: u8;
extern const dd_stub_end: u8;

fn trap(reason: []const u8) noreturn {
    var message: [128]u8 = undefined;
    @memcpy(message[0..6], "trap: ");
    @memcpy(message[6..][0..reason.len], reason);
    message[6 + reason.len] = '\n';
    _ = platform.write(2, message[0 .. 7 + reason.len]);
    platform.exit(70);
}

export fn dd_alignment_trap() callconv(dew_abi) noreturn {
    trap("misaligned stack at native call");
}

fn isOwner() bool {
    const key = if (wasm) owner_key else @atomicLoad(usize, &owner_key, .acquire);
    return key != 0 and key == platform.threadKey();
}

fn context() *Context {
    if (parallel_tasks) {
        if (taskLocal()) |local| {
            if (local.active) |active| {
                const activation: *TaskActivation = @ptrCast(@alignCast(active));
                return &activation.context;
            }
            if (local == &owner_task_local) return &state;
        }
    } else if (isOwner()) return &state;
    trap("no active context on this thread");
}

fn taskExecute(entry: usize, argument: u32, arity: u32, recursion: u32) callconv(.c) u32 {
    const local = taskLocal() orelse trap("no active task thread");
    const previous = local.active;
    const activation: *TaskActivation = if (local.spare) |spare| reuse: {
        const saved: *TaskActivation = @ptrCast(@alignCast(spare));
        local.spare = saved.next;
        break :reuse saved;
    } else allocate: {
        // Anonymous mappings start zeroed, which is the empty checked context.
        const mapping = if (linux) platform.allocateScratch(task_activation_extent) orelse trap("task context exhausted") else mapping: {
            const reserved = platform.reserve(task_activation_extent, false) orelse trap("task context exhausted");
            if (!platform.commit(reserved, task_activation_extent, false)) {
                _ = platform.release(reserved, task_activation_extent);
                trap("task context commit failed");
            }
            break :mapping reserved;
        };
        break :allocate @ptrCast(@alignCast(mapping));
    };
    local.active = activation;
    const ctx = &activation.context;
    ctx.recursion = recursion;
    const result = (task_pool.Call{ .entry = entry, .argument = argument, .arity = arity, .recursion = recursion }).invoke();
    if (ctx.top != 0 or ctx.depth != 0 or ctx.recursion != recursion)
        trap("task activation leaked storage");
    while (ctx.arena_top != 0) {
        ctx.arena_top -= 1;
        ctx.arena[ctx.arena_top].release();
    }
    local.active = previous;
    activation.next = if (local.spare) |spare| @ptrCast(@alignCast(spare)) else null;
    local.spare = activation;
    return result;
}

fn taskReleaseLocal() callconv(.c) void {
    const local = taskLocal() orelse trap("no active task thread");
    var next = local.spare;
    local.spare = null;
    while (next) |spare| {
        const activation: *TaskActivation = @ptrCast(@alignCast(spare));
        next = activation.next;
        if (!platform.release(@ptrCast(activation), task_activation_extent)) trap("task context reclamation failed");
    }
}

fn taskFault(reason: task_pool.Fault) callconv(.c) noreturn {
    trap(switch (reason) {
        .invalid_handle => "invalid task handle",
        .missing_task => "task has no outstanding execution",
        .leaked_tasks => "top-level activation leaked tasks",
        .worker_reclamation => "worker reclamation failed",
    });
}

fn taskSpawn(argument: u32, entry: usize, arity: u32) callconv(dew_abi) u64 {
    const recursion = if (parallel_tasks) context().recursion else 0;
    const call = task_pool.Call{ .entry = entry, .argument = argument, .arity = arity, .recursion = recursion };
    if (parallel_tasks) return task_pool.spawn(call, isOwner());
    return task_pool.completed(call.invoke());
}

fn taskJoin(handle: u64, outstanding: u32) callconv(dew_abi) u32 {
    if (outstanding == 0) return 0;
    if (parallel_tasks) return task_pool.join(handle);
    return @truncate(handle >> 1);
}

comptime {
    if (native_tasks) {
        @export(&taskSpawn, .{ .name = "dd_task_spawn" });
        @export(&taskJoin, .{ .name = "dd_task_join" });
    }
    if (parallel_tasks) {
        @export(&taskExecute, .{ .name = "dd_task_execute" });
        @export(&taskReleaseLocal, .{ .name = "dd_task_release_local" });
        @export(&taskFault, .{ .name = "dd_task_fault" });
        if (!linux) @export(&task_pool.workerMain, .{ .name = "dd_task_worker_main" });
    }
}

fn rootAt(index: u32) *Root {
    const ctx = context();
    if (index >= ctx.roots.len) trap("invalid root");
    return &ctx.roots[index];
}

fn pageRound(bytes: usize) usize {
    return (bytes + page - 1) & ~@as(usize, page - 1);
}

export fn dd_reserve(root: u32, stride: u32, capacity: u32) callconv(dew_abi) u32 {
    const tape = rootAt(root);
    const bytes = @as(u64, stride) * capacity;
    if (stride == 0 or capacity == 0 or bytes > 32 * page) trap("root extent overflow");
    if (tape.stride == 0) {
        const reserved = pageRound(@intCast(bytes));
        const mapping = if (wasm) null else platform.reserve(reserved, false) orelse trap("root reservation failed");
        tape.* = .{ .data = mapping, .stride = stride, .capacity = capacity, .reserved = reserved };
    }
    if (tape.stride != stride or tape.capacity != capacity) trap("root layout changed");
    if (tape.count >= capacity) trap("root capacity exhausted");
    const offset = @as(usize, tape.count) * stride;
    const next = pageRound(offset + stride);
    if (next > tape.committed) {
        const committed = if (wasm) platform.commitRoot(root, @intCast(next / page)) else platform.commit(tape.data.? + tape.committed, next - tape.committed, false);
        if (!committed) trap("root commit failed");
        tape.committed = next;
    }
    if (wasm) {
        platform.clearRoot(root, @intCast(offset), stride);
    } else {
        @memset(tape.data.?[offset..][0..stride], 0);
    }
    const id = tape.count;
    tape.count += 1;
    return id;
}

export fn dd_check(root: u32, id: u32) callconv(dew_abi) u32 {
    if (id >= rootAt(root).count) trap("invalid record ID");
    return id;
}

fn recordOffset(root: u32, id: u32, stride: u32) usize {
    const tape = rootAt(root);
    if (id >= tape.count) trap("invalid record ID");
    if (stride != tape.stride) trap("root stride mismatch");
    return @as(usize, id) * stride;
}

export fn dd_field_address(root: u32, id: u32, stride: u32, offset: u32, width: u32) callconv(dew_abi) [*]u8 {
    if ((width != 1 and width != 2 and width != 4) or width > stride or offset > stride - width)
        trap("invalid field extent");
    if (wasm) trap("native addresses are unavailable");
    const base = recordOffset(root, id, stride);
    return rootAt(root).data.? + base + offset;
}

export fn dd_length(root: u32) callconv(dew_abi) u32 {
    return rootAt(root).count;
}

export fn dd_emit(root: u32, id: u32, stride: u32) callconv(dew_abi) u32 {
    const ctx = context();
    const offset = recordOffset(root, id, stride);
    if (stride > page - ctx.written) trap("output capacity exhausted");
    if (ctx.output == null) {
        ctx.output = if (wasm or linux)
            platform.allocateScratch(page) orelse trap("output storage exhausted")
        else output: {
            const reservation = platform.reserve(page, false) orelse trap("output storage exhausted");
            if (!platform.commit(reservation, page, false)) trap("output storage exhausted");
            break :output reservation;
        };
    }
    const output = ctx.output.?[ctx.written..][0..stride];
    if (wasm) {
        platform.copyRoot(root, @intCast(offset), output.ptr, stride);
    } else {
        @memcpy(output, rootAt(root).data.?[offset..][0..stride]);
    }
    ctx.written += stride;
    return 0;
}

fn writeOutput() bool {
    if (state.written == 0) return true;
    const output = state.output.?;
    const ok = platform.write(1, output[0..state.written]);
    if (wasm) platform.freeScratch(output, page) else _ = platform.release(output, page);
    state.output = null;
    state.written = 0;
    return ok;
}

export fn dd_recur_enter() callconv(dew_abi) u32 {
    const ctx = context();
    if (ctx.recursion == 256) trap("recursion limit exhausted");
    ctx.recursion += 1;
    return ctx.recursion;
}

export fn dd_recur_leave() callconv(dew_abi) u32 {
    const ctx = context();
    if (ctx.recursion == 0) trap("unmatched recursive frame");
    ctx.recursion -= 1;
    return ctx.recursion;
}

export fn dd_mark_impl() callconv(dew_abi) u32 {
    return context().top;
}

export fn dd_restore(mark: u32) callconv(dew_abi) u32 {
    const ctx = context();
    if (mark > ctx.top) trap("invalid scratch mark");
    while (ctx.top != mark) {
        ctx.top -= 1;
        ctx.scratch[ctx.top].release();
    }
    return 0;
}

export fn dd_array() callconv(dew_abi) u32 {
    const ctx = context();
    if (ctx.top == arrays) trap("scratch capacity exhausted");
    const handle = ctx.top;
    const slot = &ctx.scratch[handle];
    if (handle < fixed_arrays) {
        slot.storage = &ctx.scratch_words[handle];
        slot.inline_capacity = items;
    } else {
        slot.storage = &ctx.overflow_words[handle - fixed_arrays];
        slot.inline_capacity = overflow_items;
    }
    slot.invalidateReferences();
    slot.growable = true;
    slot.length = 0;
    ctx.top += 1;
    return handle;
}

fn slotAt(handle: u32) *Slot {
    const ctx = context();
    if (handle & arena_handle != 0) {
        const index = handle & ~@as(u32, arena_handle);
        if (index >= ctx.arena_top) trap("expired aggregate handle");
        return &ctx.arena[index];
    }
    if (handle >= ctx.top) trap("expired array handle");
    return &ctx.scratch[handle];
}

export fn dd_object(words: u32, arena: u32) callconv(dew_abi) u32 {
    if (words > items) trap("aggregate is too large");
    const handle = if (arena != 0) handle: {
        const ctx = context();
        if (ctx.arena_top == ctx.arena.len) trap("recursive aggregate arena exhausted");
        const index = ctx.arena_top;
        const handle = arena_handle | index;
        ctx.arena[index].storage = &ctx.arena_words[index];
        ctx.arena_top += 1;
        break :handle handle;
    } else dd_array();
    const slot = slotAt(handle);
    slot.grow(words);
    slot.growable = false;
    @memset(slot.data()[0..words], 0);
    slot.length = words;
    return handle;
}

export fn dd_array_length(handle: u32) callconv(dew_abi) u32 {
    return slotAt(handle).length;
}

export fn dd_replace(to: u32, from: u32) callconv(dew_abi) u32 {
    const target = slotAt(to);
    const source = slotAt(from);
    if (target != source) {
        target.grow(source.length);
        if (target.growable) target.invalidateReferences();
        @memcpy(target.data()[0..source.length], source.data()[0..source.length]);
        target.length = source.length;
    }
    return to;
}

export fn dd_copy(from: u32) callconv(dew_abi) u32 {
    const source = slotAt(from);
    const dest = if (source.growable) dd_array() else dd_object(source.length, @intFromBool(from & arena_handle != 0));
    return dd_replace(dest, from);
}

export fn dd_region(to: u32, offset: u32, from: u32, origin: u32, words: u32) callconv(dew_abi) u32 {
    const target = slotAt(to);
    const source = slotAt(from);
    if (offset > target.length or origin > source.length or
        words > target.length - offset or words > source.length - origin)
        trap("invalid aggregate field extent");
    const dest = target.data()[offset..][0..words];
    const input = source.data()[origin..][0..words];
    @memmove(dest, input);
    return 0;
}

fn signed32(value: u32) i64 {
    return @as(i32, @bitCast(value));
}

export fn dd_div(left: u32, right: u32, signed: u32) callconv(dew_abi) u32 {
    if (right == 0) trap("division by zero");
    if (signed == 0) return left / right;
    const quotient = @divTrunc(signed32(left), signed32(right));
    if (quotient > 2147483647) trap("signed division overflow");
    return @bitCast(@as(i32, @intCast(quotient)));
}

export fn dd_rem(left: u32, right: u32, signed: u32) callconv(dew_abi) u32 {
    if (right == 0) trap("division by zero");
    if (signed == 0) return left % right;
    return @bitCast(@as(i32, @intCast(@rem(signed32(left), signed32(right)))));
}

fn power(comptime Word: type, base: Word, exponent: Word, signed: u32) Word {
    if (signed != 0 and exponent >> (@bitSizeOf(Word) - 1) != 0) trap("negative integer exponent");
    var remaining = exponent;
    var factor = base;
    var result: Word = 1;
    while (remaining != 0) : (remaining >>= 1) {
        if (remaining & 1 != 0) result *%= factor;
        factor *%= factor;
    }
    return result;
}

export fn dd_power(base: u32, exponent: u32, signed: u32) callconv(dew_abi) u32 {
    return power(u32, base, exponent, signed);
}

export fn dd_power64(base: u64, exponent: u64, signed: u32) callconv(dew_abi) u64 {
    return power(u64, base, exponent, signed);
}

export fn dd_numeric_trap(reason: u32) callconv(dew_abi) u32 {
    trap(switch (reason) {
        0 => "division by zero",
        1 => "signed division overflow",
        2 => "null reference",
        3 => "byte index out of bounds",
        4 => "assertion failed",
        else => "invalid check failure",
    });
}

fn wordOffset(slot: *Slot, index: u32, comptime width: u32) u32 {
    if (index >= slot.length / width) trap("array index out of bounds");
    return index * width;
}

fn readElement(slot: *Slot, offset: u32, comptime Word: type) Word {
    const data = slot.data();
    if (Word == u32) return data[offset];
    return @as(u64, data[offset]) | (@as(u64, data[offset + 1]) << 32);
}

fn writeElement(slot: *Slot, offset: u32, value: anytype) void {
    const data = slot.data();
    data[offset] = @truncate(value);
    if (@TypeOf(value) == u64) data[offset + 1] = @truncate(value >> 32);
}

fn pushElement(slot: *Slot, value: anytype) u32 {
    const width = @sizeOf(@TypeOf(value)) / 4;
    const offset = slot.length;
    if (!slot.growable or offset > 0xffffffff - width) trap("array storage exhausted");
    slot.grow(offset + width);
    writeElement(slot, offset, value);
    slot.length += width;
    return offset / width;
}

export fn dd_get(handle: u32, index: u32) callconv(dew_abi) u32 {
    const slot = slotAt(handle);
    return readElement(slot, wordOffset(slot, index, 1), u32);
}

fn setElement(slot: *Slot, index: u32, value: anytype) @TypeOf(value) {
    const width = @sizeOf(@TypeOf(value)) / 4;
    if (slot.growable and index == slot.length / width) {
        _ = pushElement(slot, value);
    } else {
        writeElement(slot, wordOffset(slot, index, width), value);
    }
    return value;
}

export fn dd_set(handle: u32, index: u32, value: u32) callconv(dew_abi) u32 {
    return setElement(slotAt(handle), index, value);
}

export fn dd_push(handle: u32, value: u32) callconv(dew_abi) u32 {
    return pushElement(slotAt(handle), value);
}

export fn dd_array_length64(handle: u32) callconv(dew_abi) u32 {
    return slotAt(handle).length / 2;
}

export fn dd_get64(handle: u32, index: u32) callconv(dew_abi) u64 {
    const slot = slotAt(handle);
    return readElement(slot, wordOffset(slot, index, 2), u64);
}

export fn dd_set64(handle: u32, index: u32, value: u64) callconv(dew_abi) u64 {
    return setElement(slotAt(handle), index, value);
}

export fn dd_push64(handle: u32, value: u64) callconv(dew_abi) u32 {
    return pushElement(slotAt(handle), value);
}

fn arrayIdentity(slot: *Slot, handle: u32) u64 {
    if (slot.serial == 0) slot.serial = 1;
    slot.has_references = true;
    return @as(u64, (slot.serial << scratch_bits) | handle) << 32;
}

export fn dd_borrow_array(handle: u32) callconv(dew_abi) u64 {
    const slot = slotAt(handle);
    if (!slot.growable) trap("invalid array reference");
    // A full-array borrow uses the index that no element can occupy.
    return arrayIdentity(slot, handle) | 0xffffffff;
}

inline fn borrowedSlot(reference: u64) *Slot {
    if (@as(u32, @truncate(reference)) != 0xffffffff) trap("expected an array borrow");
    return referenceSlot(reference);
}

export fn dd_open_array(reference: u64) callconv(dew_abi) u32 {
    _ = borrowedSlot(reference);
    return @as(u32, @truncate(reference >> 32)) & scratch_mask;
}

pub export fn dd_view_len(reference: u64) callconv(dew_abi) u32 {
    return borrowedSlot(reference).length;
}

export fn dd_view_len64(reference: u64) callconv(dew_abi) u32 {
    return borrowedSlot(reference).length / 2;
}

pub export fn dd_view_get(reference: u64, index: u32) callconv(dew_abi) u32 {
    const slot = borrowedSlot(reference);
    return readElement(slot, wordOffset(slot, index, 1), u32);
}

export fn dd_view_get64(reference: u64, index: u32) callconv(dew_abi) u64 {
    const slot = borrowedSlot(reference);
    return readElement(slot, wordOffset(slot, index, 2), u64);
}

export fn dd_view_set(reference: u64, index: u32, value: u32) callconv(dew_abi) u32 {
    return setElement(borrowedSlot(reference), index, value);
}

export fn dd_view_set64(reference: u64, index: u32, value: u64) callconv(dew_abi) u64 {
    return setElement(borrowedSlot(reference), index, value);
}

pub export fn dd_view_push(reference: u64, value: u32) callconv(dew_abi) u32 {
    return pushElement(borrowedSlot(reference), value);
}

export fn dd_view_push64(reference: u64, value: u64) callconv(dew_abi) u32 {
    return pushElement(borrowedSlot(reference), value);
}

export fn ds_compiler_append_code(reference: u64, bits: u32, count: u32) callconv(dew_abi) u32 {
    const slot = borrowedSlot(reference);
    if (slot.length < 2 or count == 0 or count > 4) trap("invalid packed code buffer");
    const extent = slot.data()[0];
    if (extent > 0xffffffff - count or slot.length != 2 + (extent >> 2) + @as(u32, @intFromBool(extent & 3 != 0)))
        trap("invalid packed code buffer");
    const end = extent + count;
    const length = 2 + (end >> 2) + @as(u32, @intFromBool(end & 3 != 0));
    slot.grow(length);
    const data = slot.data();
    const word = 2 + (extent >> 2);
    const lane = extent & 3;
    if (lane == 0) {
        data[word] = bits;
    } else {
        const shift: u5 = @intCast(lane * 8);
        data[word] |= bits << shift;
        if (length > slot.length) data[word + 1] = bits >> @as(u5, @intCast(32 - @as(u32, shift)));
    }
    data[0] = end;
    slot.length = length;
    return extent;
}

export fn ds_compiler_copy_words(dest: u64, first: u32, src: u64, start: u32, count: u32) callconv(dew_abi) u32 {
    const output = borrowedSlot(dest);
    const input = borrowedSlot(src);
    if (first > output.length or count > 0xffffffff - first or start > input.length or count > input.length - start)
        trap("invalid compiler copy range");
    const length = @max(output.length, first + count);
    output.grow(length);
    @memmove(output.data()[first..][0..count], input.data()[start..][0..count]);
    output.length = length;
    return 0;
}

// Internal to the compiler runtime. The artifact writer consumes the range
// immediately, before an array can grow or a checked borrow can expire.
export fn dewdrop_compiler_packed_words(reference: u64, first: u32, count: u32) callconv(dew_abi) [*]const u32 {
    const slot = borrowedSlot(reference);
    if (first > slot.length or count > slot.length - first) trap("invalid compiler output range");
    return slot.data() + first;
}

export fn dd_array_ref(handle: u32, index: u32, width: u32) callconv(dew_abi) u64 {
    const slot = slotAt(handle);
    if (!slot.growable or (width != 1 and width != 2)) trap("invalid array reference");
    if (index >= slot.length / width) trap("array index out of bounds");
    return arrayIdentity(slot, handle) | index;
}

fn referenceSlot(reference: u64) *Slot {
    const identity: u32 = @truncate(reference >> 32);
    const handle = identity & scratch_mask;
    const ctx = context();
    if (handle >= ctx.top) trap("expired array reference");
    const slot = &ctx.scratch[handle];
    if (!slot.growable or !slot.has_references or slot.serial != identity >> scratch_bits) trap("expired array reference");
    return slot;
}

export fn dd_ref_get(reference: u64) callconv(dew_abi) u32 {
    const slot = referenceSlot(reference);
    return readElement(slot, wordOffset(slot, @truncate(reference), 1), u32);
}

export fn dd_ref_set(reference: u64, value: u32) callconv(dew_abi) u32 {
    const slot = referenceSlot(reference);
    writeElement(slot, wordOffset(slot, @truncate(reference), 1), value);
    return value;
}

export fn dd_ref_get64(reference: u64) callconv(dew_abi) u64 {
    const slot = referenceSlot(reference);
    return readElement(slot, wordOffset(slot, @truncate(reference), 2), u64);
}

export fn dd_ref_set64(reference: u64, value: u64) callconv(dew_abi) u64 {
    const slot = referenceSlot(reference);
    writeElement(slot, wordOffset(slot, @truncate(reference), 2), value);
    return value;
}

export fn dd_assert(ok: u32) callconv(dew_abi) u32 {
    if (ok == 0) trap("assertion failed");
    return ok;
}

export fn dd_enter(permit: u32) callconv(dew_abi) u32 {
    const ctx = context();
    if (ctx.depth == ctx.armed.len) trap("callback depth exhausted");
    ctx.armed[ctx.depth] = permit != 0;
    ctx.depth += 1;
    return 0;
}

export fn dd_leave() callconv(dew_abi) u32 {
    const ctx = context();
    if (ctx.depth == 0) trap("unmatched host return");
    ctx.depth -= 1;
    ctx.armed[ctx.depth] = false;
    return 0;
}

export fn dd_callback() callconv(dew_abi) u32 {
    if (!isOwner() or state.depth == 0 or !state.armed[state.depth - 1]) return 0;
    state.armed[state.depth - 1] = false;
    return 1;
}

export fn dd_depth() callconv(dew_abi) u32 {
    return context().depth;
}

fn codePage(handle: u32) *CodePage {
    const ctx = context();
    if (ctx.code.data == null or handle != ctx.code_serial) trap("invalid code capability");
    return &ctx.code;
}

export fn dd_code_alloc() callconv(dew_abi) u32 {
    if (wasm) trap("native code publication is unavailable");
    const ctx = context();
    if (ctx.code.data != null or ctx.code_serial == 0xffffffff) trap("code page capacity exhausted");
    const data = platform.reserve(page, true) orelse trap("code page allocation failed");
    if (!platform.commit(data, page, true)) trap("code page commit failed");
    ctx.code = .{ .data = data };
    ctx.code_serial += 1;
    return ctx.code_serial;
}

export fn dd_code_write_stub(handle: u32, bias: u32) callconv(dew_abi) u32 {
    if (wasm) trap("native code publication is unavailable");
    const code = codePage(handle);
    if (code.published or code.leased) return 0;
    const address = @intFromPtr(dd_bridge_entry orelse trap("missing typed code entry"));
    const start = @intFromPtr(&dd_stub_start);
    const size = @intFromPtr(&dd_stub_end) - start;
    const bytes: [*]const u8 = @ptrCast(&dd_stub_start);
    if (size > page) trap("code stub exceeds page");
    const data = code.data.?;
    @memcpy(data[0..size], bytes[0..size]);
    const target_offset = @intFromPtr(&dd_stub_target) - start;
    const bias_offset = @intFromPtr(&dd_stub_bias) - start;
    @memcpy(data[target_offset..][0..@sizeOf(usize)], @as(*const [@sizeOf(usize)]u8, @ptrCast(&address)));
    @memcpy(data[bias_offset..][0..@sizeOf(u32)], @as(*const [@sizeOf(u32)]u8, @ptrCast(&bias)));
    code.ready = true;
    return 1;
}

export fn dd_code_publish(handle: u32) callconv(dew_abi) u32 {
    if (wasm) trap("native code publication is unavailable");
    const code = codePage(handle);
    if (!code.ready or code.published or code.leased) trap("invalid code publication state");
    if (!platform.publish(code.data.?, page)) trap("code publication failed");
    code.published = true;
    code.leased = true;
    return handle;
}

export fn dd_code_call(lease: u32, value: u32) callconv(dew_abi) u32 {
    if (wasm) trap("native code publication is unavailable");
    const code = codePage(lease);
    if (!code.leased) trap("execution lease is closed");
    const entry: Entry = @ptrFromInt(@intFromPtr(code.data.?));
    return dd_bridge(entry, value);
}

export fn dd_code_unlease(lease: u32) callconv(dew_abi) u32 {
    if (wasm) trap("native code publication is unavailable");
    const code = codePage(lease);
    if (!code.leased) return 0;
    code.leased = false;
    return 1;
}

export fn dd_code_release(handle: u32) callconv(dew_abi) u32 {
    if (wasm) trap("native code publication is unavailable");
    const code = codePage(handle);
    if (code.leased) return 0;
    if (!platform.release(code.data.?, page)) trap("code page reclamation failed");
    code.* = .{};
    return 1;
}

fn argumentEquals(argument: [*:0]const u8, expected: []const u8) bool {
    for (expected, 0..) |byte, index| {
        if (argument[index] != byte) return false;
    }
    return argument[expected.len] == 0;
}

fn statistic(out: []u8, start: usize, label: []const u8, value: usize) usize {
    @memcpy(out[start..][0..label.len], label);
    const first = start + label.len;
    var end = first;
    var remaining = value;
    while (true) {
        out[end] = '0' + @as(u8, @intCast(remaining % 10));
        end += 1;
        remaining /= 10;
        if (remaining == 0) break;
    }
    var left = first;
    var right = end - 1;
    while (left < right) {
        const byte = out[left];
        out[left] = out[right];
        out[right] = byte;
        left += 1;
        right -= 1;
    }
    return end;
}

fn reportStatistics() void {
    var live: usize = 0;
    var committed: usize = 0;
    var reserved: usize = 0;
    for (state.roots) |root| {
        live += @as(usize, root.count) * root.stride;
        committed += root.committed;
        reserved += root.reserved;
    }
    var message: [160]u8 = undefined;
    var end = statistic(&message, 0, "root live ", live);
    end = statistic(&message, end, " B, committed ", committed);
    end = statistic(&message, end, " B, reserved ", reserved);
    const inline_scratch_bytes =
        (fixed_arrays * items + (arrays - fixed_arrays) * overflow_items) * @sizeOf(u32);
    end = statistic(&message, end, " B, scratch extents ", inline_scratch_bytes);
    @memcpy(message[end..][0..3], " B\n");
    _ = platform.write(2, message[0 .. end + 3]);
}

export fn dd_main(argc: usize, argv: [*]const [*:0]const u8) u32 {
    if (wasm) return 2;
    if (dd_event_entry) |event| {
        if (event(99) != 0xffffffff) trap("idle callback gate failed");
    }
    var mode: u32 = 0;
    var stats = false;
    if (dd_compiler_options) |options| {
        if (argc == 0) return 2;
        options.* = .{ .arguments = argv + 1, .count = argc - 1 };
    } else if (argc == 2) {
        if (argumentEquals(argv[1], "trap")) mode = 1 else if (argumentEquals(argv[1], "callback-trap")) mode = 2 else if (argumentEquals(argv[1], "--stats")) stats = true else return 2;
    } else if (argc != 1) return 2;
    if (parallel_tasks and linux) task_pool.setEnvironment(@ptrCast(argv + argc + 1));
    if (dd_before_run) |setup| setup();
    @atomicStore(usize, &owner_key, platform.threadKey(), .release);
    const result = if (dd_run_entry) |run| run(mode) else result: {
        if (mode != 0) trap("missing executable entry");
        const main = dd_main_entry orelse trap("missing executable entry");
        break :result main();
    };
    if (state.top != 0 or state.depth != 0 or state.code.data != null or state.recursion != 0)
        trap("top-level activation leaked storage");
    if (parallel_tasks) {
        task_pool.shutdown();
        taskReleaseLocal();
    }
    @atomicStore(usize, &owner_key, 0, .release);
    if (stats) reportStatistics();
    for (state.roots) |root| {
        if (root.data) |data| {
            if (!platform.release(data, root.reserved)) trap("root reclamation failed");
        }
    }
    if (dd_run_entry != null and result != 0) return 1;
    if (!writeOutput()) return 1;
    return result & 255;
}

export fn dd_wasm_run(mode: u32) u32 {
    if (!wasm) return 2;
    if (command_started) trap("command already invoked");
    command_started = true;
    if (platform.event(99) != 0xffffffff) trap("idle callback gate failed");
    owner_key = platform.threadKey();
    const run = platform.hasRun();
    const result = platform.invoke(mode);
    if (state.top != 0 or state.depth != 0 or state.recursion != 0)
        trap("top-level activation leaked storage");
    owner_key = 0;
    if (run and result != 0) trap("top-level activation failed");
    if (!writeOutput()) return 1;
    return result & 255;
}

// LLVM may lower bulk operations to these symbols. Volatile accesses keep the
// implementations from being recognized as calls to the same symbols.
export fn memcpy(destination: [*]u8, source: [*]const u8, size: usize) [*]u8 {
    const out: [*]volatile u8 = destination;
    for (0..size) |index| out[index] = source[index];
    return destination;
}

export fn memset(destination: [*]u8, byte: c_int, size: usize) [*]u8 {
    const out: [*]volatile u8 = destination;
    for (0..size) |index| out[index] = @truncate(@as(c_uint, @bitCast(byte)));
    return destination;
}

export fn memmove(destination: [*]u8, source: [*]const u8, size: usize) [*]u8 {
    if (@intFromPtr(destination) <= @intFromPtr(source)) return memcpy(destination, source, size);
    const out: [*]volatile u8 = destination;
    var index = size;
    while (index != 0) {
        index -= 1;
        out[index] = source[index];
    }
    return destination;
}

comptime {
    _ = @import("stdlib/json.zig");
    _ = @import("stdlib/bytes.zig");
    _ = @import("stdlib/files.zig");
    _ = @import("stdlib/net.zig");
    _ = @import("stdlib/http.zig");
    _ = @import("stdlib/url.zig");
    _ = @import("stdlib/codecs.zig");
    _ = @import("stdlib/time.zig");
}

pub fn reserveByteView(reference: u64, capacity: u32) bool {
    const slot = borrowedSlot(reference);
    if (capacity > 64 * 1024 * 1024) return false;
    slot.grow(capacity);
    return true;
}

pub fn truncateByteView(reference: u64, length: u32) void {
    const slot = borrowedSlot(reference);
    if (length > slot.length) trap("invalid byte array truncation");
    slot.length = length;
}
