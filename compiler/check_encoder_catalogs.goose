import os;
import encoding_catalog;

fn failed(message: const u8[:], case_number: i64) {
    print("catalog case ", case_number, ": ", message);
    exit(1);
}

fn main() {
    if arg_count() != 3 { exit(2); }
    var path: u8[>..] = [];
    var case_path: u8[>..] = [];
    var catalog_bytes: u8[>..] = [];
    var cases: u8[>..] = [];
    arg(1, path);
    arg(2, case_path);
    if !read_file(path, catalog_bytes) || !read_file(case_path, cases) {
        failed("cannot read test inputs", 0);
    }
    let _, truncated = encoding_catalog::open(catalog_bytes[..(catalog_bytes.len - 1)]);
    let _, missing = encoding_catalog::open(catalog_bytes[..7]);
    if truncated || missing { failed("accepted truncated catalog", 0); }
    let saved = catalog_bytes[8];
    catalog_bytes[8] = saved ^ 1;
    let _, bad_offset = encoding_catalog::open(catalog_bytes);
    if bad_offset { failed("accepted corrupt first record offset", 0); }
    catalog_bytes[8] = saved;
    let catalog, ok = encoding_catalog::open(catalog_bytes);
    if !ok { failed("cannot validate catalog", 0); }
    if encoding_catalog::find(catalog, "missing.opcode.$") != -1 {
        failed("lookup returned an unknown opcode", 0);
    }
    for index in catalog.count {
        let form = encoding_catalog::form(catalog, index);
        if encoding_catalog::find(catalog, form.name) != index { failed(form.name, index); }
    }
    var cursor = 0;
    var case_number = 0;
    var output: u8[>..<] = [];
    if encoding_catalog::machine_named(output, catalog, "missing.opcode.$", []) ||
       encoding_catalog::wasm_named(output, catalog, "missing.opcode.$", []) || output.len != 0 {
        failed("name-based entry accepted unknown opcode", 0);
    }
    while cursor < cases.len {
        let index = encoding_catalog::read32(cases, cursor);
        let size = cases[cursor + 4] as i64;
        let count = cases[cursor + 5] as i64;
        let imm_size = cases[cursor + 6] as i64;
        cursor += 7;
        var args = [0; 32];
        for field in count {
            args[field] = encoding_catalog::read32(cases, cursor) |
                          (encoding_catalog::read32(cases, cursor + 4) << 32);
            cursor += 8;
        }
        let immediates = cases[cursor..(cursor + imm_size)];
        cursor += imm_size;
        let expected = cases[cursor..(cursor + size)];
        cursor += size;
        let inst = encoding_catalog::form(catalog, index);
        output.resize(0);
        let encoded = if inst.width == 0 && size != 0 {
            encoding_catalog::wasm_named(output, catalog, inst.name, immediates)
        } else { encoding_catalog::machine_named(output, catalog, inst.name, args[..count]) };
        if encoded != (size > 0) || output != expected {
            print("opcode ", inst.name);
            failed("incorrect encoding or failure modified the output", case_number);
        }
        case_number++;
    }
    print(catalog.count, " catalog forms, ", case_number, " cases");
}
