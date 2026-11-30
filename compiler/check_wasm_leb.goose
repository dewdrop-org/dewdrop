import os;
import bytes;
import wasm_encoder;

fn need(ok: bool) {
    if !ok { print("LEB audit failed"); exit(1); }
}

fn main() {
    var input_path: u8[>..] = [];
    var output_path: u8[>..] = [];
    var source: u8[>..] = [];
    var output: u8[>..] = [];
    arg(1, input_path);
    arg(2, output_path);
    need(read_file(input_path, source) && source.len % 9 == 0);
    for index in source.len / 9 {
        let at = index * 9;
        let kind = source[at];
        var word: u64 = 0;
        for shift in 8 {
            word |= (source[at + 1 + shift] as u64) << (shift * 8);
        }
        let signed = word as! i64;
        if kind == 0 {
            output.push(0x20);
            need(uleb(output, signed));
        } else if kind == 1 {
            need(wasm_encode::i32_const(output, signed));
        } else if kind == 2 {
            wasm_encode::i64_const(output, signed);
        } else if kind == 3 {
            output.push(0xd0);
            need(wasm_encode::heap_type(output, signed));
        } else if kind == 4 {
            output.push(0x29);
            need(wasm_encode::memarg64(output, 0, word, 3));
        } else if kind == 5 {
            output.push(0x28);
            need(wasm_encode::memarg32(output, 1, signed, 2));
        } else {
            need(false);
        }
    }
    let finished = output.len;
    need(!uleb(output, -1));
    need(!wasm_encode::i32_const(output, -2147483649));
    need(!wasm_encode::i32_const(output, 4294967296));
    need(!wasm_encode::heap_type(output, -4294967297));
    need(!wasm_encode::heap_type(output, 4294967296));
    need(!wasm_encode::memarg32(output, 0, -1, 3));
    need(!wasm_encode::memarg32(output, 0, 4294967296, 3));
    need(!wasm_encode::memarg64(output, -1, 0, 3));
    need(!wasm_encode::memarg64(output, 0, 0, 64));
    need(output.len == finished);
    need(write_file(output_path, output));
}
