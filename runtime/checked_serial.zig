// Programs without spawn/join relocations do not need the native task pool.
pub const dew_tasks = false;

comptime {
    _ = @import("checked.zig");
}
