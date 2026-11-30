// Each entry is one Dew project. Only names in its export list are selectable.
pub const Module = struct { name: []const u8, source: []const u8, exports: []const u8 };

pub const modules = [_]Module{
    .{ .name = "std:wasi", .source = @embedFile("wasi.dew"), .exports = "args_get args_sizes_get environ_get environ_sizes_get clock_res_get clock_time_get poll_oneoff proc_exit proc_raise sched_yield random_get fd_advise fd_allocate fd_close fd_datasync fd_fdstat_get fd_fdstat_set_flags fd_fdstat_set_rights fd_filestat_get fd_filestat_set_size fd_filestat_set_times fd_pread fd_prestat_dir_name fd_prestat_get fd_pwrite fd_read fd_readdir fd_renumber fd_seek fd_sync fd_tell fd_write path_create_directory path_filestat_get path_readlink path_remove_directory path_rename path_symlink path_unlink_file sock_accept sock_recv sock_send sock_shutdown" },
    .{ .name = "std:facet", .source = @embedFile("facet.dew"), .exports = "abi_version handle_close proc_exit proc_yield sleep_for sleep_until fd_set_flags fd_set_size fd_sync fd_datasync dir_iter_rewind path_create_dir_mem32_i8 path_create_dir_mem64_i8 path_create_dir_mem32_i16 path_create_dir_mem64_i16 path_create_dir_mem32_i32 path_create_dir_mem64_i32 path_remove_mem32_i8 path_remove_mem64_i8 path_remove_mem32_i16 path_remove_mem64_i16 path_remove_mem32_i32 path_remove_mem64_i32 socket_bind socket_connect socket_listen socket_shutdown poll_add_fd poll_update_fd poll_remove_fd poll_remove_timer" },
    .{ .name = "std:time", .source = @embedFile("time.dew"), .exports = "epoch_seconds monotonic_nanos time_iso_utc duration_between duration_add duration_seconds duration_subsecond_nanos" },
    .{ .name = "std:heap", .source = @embedFile("heap.dew"), .exports = "BinaryHeap heap_new heap_len heap_push heap_peek heap_pop" },
    .{ .name = "std:url", .source = @embedFile("url.dew"), .exports = "url_parse url_parse_bytes" },
    .{ .name = "std:base64", .source = @embedFile("base64.dew"), .exports = "base64_encode base64_decode" },
    .{ .name = "std:hex", .source = @embedFile("hex.dew"), .exports = "hex_encode hex_decode" },
    .{ .name = "std:random", .source = @embedFile("random.dew"), .exports = "random_seed random_next_u64 random_next_u32 random_bounded" },
    .{ .name = "std:http", .source = @embedFile("http.dew"), .exports = "http_request" },
    .{ .name = "std:net", .source = @embedFile("net.dew"), .exports = "tcp_resolve tcp_resolve_bytes tcp_connect tcp_listen tcp_accept tcp_port tcp_read tcp_write tcp_close" },
    .{ .name = "std:deque", .source = @embedFile("deque.dew"), .exports = "Deque deque_new deque_len deque_push_back deque_push_front deque_pop_front deque_pop_back deque_peek_front deque_peek_back" },
    .{ .name = "std:fs", .source = @embedFile("files.dew"), .exports = "read_file write_file file_line" },
    .{ .name = "std:bytes", .source = @embedFile("bytes.dew") ++ @embedFile("buffers.dew"), .exports = "ByteBuffer StringBuilder buffer_new buffer_len buffer_reserve buffer_push buffer_append builder_new builder_append builder_finish bytes_equal bytes_compare bytes_starts_with bytes_ends_with bytes_find_from bytes_find bytes_contains bytes_append_string bytes_append ascii_lower ascii_upper bytes_append_ascii_lower" },
    .{ .name = "std:arrays", .source = @embedFile("arrays.dew"), .exports = "array_extend array_repeat array_copy array_copy_range array_reverse array_index_u32 array_contains_u32" },
    .{ .name = "std:numbers", .source = @embedFile("numbers.dew"), .exports = "parse_u32_decimal parse_i32_decimal parse_u64_decimal parse_i64_decimal append_u32_decimal append_i32_decimal append_u64_decimal append_i64_decimal" },
    .{ .name = "std:json", .source = @embedFile("json.dew"), .exports = "json_parse json_print json_string_value json_quote" },
    .{ .name = "std:hash", .source = @embedFile("hash.dew"), .exports = "HashMap HashSet StringMap StringSet map_new map_put map_get map_contains map_remove map_len set_new set_add set_contains set_remove set_len string_map_new string_map_put string_map_get string_map_contains string_map_remove string_map_len string_set_new string_set_add string_set_contains string_set_remove string_set_len" },
};
