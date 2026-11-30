import os;

extern fn dewdrop_open_source(path: const u8&) -> i64;
extern fn dewdrop_read_source(offset: i64, out: u8&, bytes: i64) -> i64;
extern fn dewdrop_output_is_source(path: const u8&) -> i64;
extern fn dewdrop_close_source();

fn open_source(path: const u8[:]) -> bool {
    for index in source_chars.len { source_chars[index] = index as u8; }
    var name: u8[>..] = [];
    name.append(path);
    name.push(0);
    source_file_size = dewdrop_open_source(name[0]);
    return source_file_size >= 0 || read_file(path, source_suffix);
}

fn output_is_source(path: const u8[:]) -> bool {
    var name: u8[>..] = [];
    name.append(path);
    name.push(0);
    return dewdrop_output_is_source(name[0]) != 0;
}

fn read_source_window(offset: i64, first_byte: u8&, bytes: i64) {
    if dewdrop_read_source(offset, first_byte, bytes) != bytes {
        print("cannot read source range at byte ", offset);
        exit(1);
    }
}

fn report_diagnostic(line: i64, column: i64, message: const u8[:], word: const u8[:], expected: const u8[:]) {
    if expected.len != 0 { print("expected `", expected, "`"); }
    print("line ", line, ":", column, ": ", message, " (at `", word, "`)");
    exit(1);
}

fn internal_error() {
    print("internal error: invalid checked tape");
    exit(1);
}
