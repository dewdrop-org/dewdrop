// Share one linear memory between the checked runtime and the compiler's I/O.
comptime {
    _ = @import("checked.zig");
    _ = @import("compiler_host.zig");
}
