// Each entry is one Dew project. Only names in its export list are selectable.
pub const Module = struct { name: []const u8, source: []const u8, exports: []const u8 };

pub const modules = [_]Module{
    .{ .name = "std:json", .source = @embedFile("json.dew"), .exports = "json_parse json_print" },
    .{ .name = "std:hash", .source = @embedFile("hash.dew"), .exports = "HashMap HashSet StringMap StringSet map_new map_put map_get map_contains map_remove map_len set_new set_add set_contains set_remove set_len string_map_new string_map_put string_map_get string_map_contains string_map_remove string_map_len string_set_new string_set_add string_set_contains string_set_remove string_set_len" },
};
