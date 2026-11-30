import dictionary;
import lexer;
import source;
import host_io;

fn fail(token: i64, message: u8[:]) {
    let line, column = token_location(token);
    report_diagnostic(line, column, message, spelling(token), []);
}

fn main() {
    if arg_count() != 2 { exit(2); }
    var path: u8[>..] = [];
    arg(1, path);
    if !open_source(path) { exit(2); }
    start_lexer(0, source_length());
    while true {
        let token = lexer.current;
        print(token.start, " ", token.end, " ", token.kind, " ", if token.line_break { 1 } else { 0 });
        if token.kind == End { break; }
        advance_token();
    }
    dewdrop_close_source();
}
