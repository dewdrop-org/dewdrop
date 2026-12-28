extern fn ws_core__hidden_triple(x: i64) i64;
extern fn ws_core__cfg_flag_val() i64;

export fn zig_call_ws(x: i64) i64 {
    return ws_core__hidden_triple(x) + ws_core__cfg_flag_val();
}
