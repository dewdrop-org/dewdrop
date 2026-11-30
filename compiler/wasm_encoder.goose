namespace wasm_encode;
import bytes;

struct Module { last_section: i64 = 0, started: bool = false }

let Custom = 0;
let Type = 1;
let Import = 2;
let Function = 3;
let Table = 4;
let Memory = 5;
let Global = 6;
let Export = 7;
let Start = 8;
let Element = 9;
let Code = 10;
let Data = 11;
let DataCount = 12;
let Tag = 13;

fn start<A>(module: Module&, output: A&) -> bool {
    if module.started || output.len != 0 { return false; }
    output.append([0, 97, 115, 109, 1, 0, 0, 0]);
    module.started = true;
    true
}

fn rank(id: i64) -> i64 {
    // Tags precede globals, and the data count precedes the code section.
    return if id <= Memory { id } else if id == Tag { 6 }
           else if id <= Element { id + 1 } else if id == DataCount { 11 }
           else { id + 2 };
}

fn section<A>(module: Module&, output: A&, id: i64, payload: const u8[:], tail: const u8[:] = []) -> bool {
    let size = payload.len + tail.len;
    if !module.started || id < Custom || id > Tag || !fits_unsigned(size, 32) {
        return false;
    }
    if id != Custom {
        let order = rank(id);
        if order <= module.last_section { return false; }
        module.last_section = order;
    }
    byte(output, id);
    uleb(output, size);
    output.append(payload);
    output.append(tail);
    true
}

fn name<A>(output: A&, value: const u8[:]) {
    uleb(output, value.len);
    output.append(value);
}

fn compact_types(types: const u8[:]) -> bool {
    for code in types {
        if (code < 0x7b || code > 0x7f) && code != 0x70 && code != 0x6f { return false; }
    }
    true
}

fn function_type<A>(output: A&, params: const u8[:], results: const u8[:]) -> bool {
    if !compact_types(params) || !compact_types(results) { return false; }
    byte(output, 0x60);
    uleb(output, params.len);
    output.append(params);
    uleb(output, results.len);
    output.append(results);
    true
}

fn function_import<A>(output: A&, module: const u8[:], field: const u8[:], type_id: i64) -> bool {
    if !fits_unsigned(type_id, 32) { return false; }
    name(output, module);
    name(output, field);
    byte(output, 0);
    uleb(output, type_id);
    true
}

fn function_definition<A>(output: A&, type_id: i64) -> bool {
    if !fits_unsigned(type_id, 32) { return false; }
    uleb(output, type_id);
    true
}

fn memory32<A>(output: A&, minimum: i64, maximum: i64 = -1, shared: bool = false) -> bool {
    if minimum < 0 || minimum > 65536 || maximum < -1 || maximum > 65536 ||
       (maximum >= 0 && maximum < minimum) || (shared && maximum < 0) { return false; }
    byte(output, if shared { 3 } else if maximum >= 0 { 1 } else { 0 });
    uleb(output, minimum);
    if maximum >= 0 { uleb(output, maximum); }
    true
}

fn export_entry<A>(output: A&, field: const u8[:], kind: i64, index: i64) -> bool {
    if kind < 0 || kind > 4 || !fits_unsigned(index, 32) { return false; }
    name(output, field);
    byte(output, kind);
    uleb(output, index);
    true
}

fn body<A>(output: A&, code: const u8[:]) -> bool {
    if code.len == 0 || !fits_unsigned(code.len, 32) || code[code.len - 1] != 0x0b {
        return false;
    }
    uleb(output, code.len);
    output.append(code);
    true
}

fn i32_const<A>(output: A&, value: i64) -> bool {
    if !fits_signed(value, 32) && !fits_unsigned(value, 32) { return false; }
    byte(output, 0x41);
    sleb(output, if value > 2147483647 { value - 4294967296 } else { value });
    true
}

fn memarg32<A>(output: A&, memory: i64, offset: i64, alignment_log2: i64) -> bool {
    if !fits_unsigned(memory, 32) || !fits_unsigned(offset, 32) ||
       !fits_unsigned(alignment_log2, 6) { return false; }
    uleb(output, alignment_log2 | (if memory == 0 { 0 } else { 64 }));
    if memory != 0 { uleb(output, memory); }
    uleb(output, offset);
    true
}

fn u64_leb<A>(output: A&, value: u64) {
    uleb64(output, value);
}

fn i64_const<A>(output: A&, value: i64) {
    byte(output, 0x42);
    sleb(output, value);
}

fn f32_const_bits<A>(output: A&, bits: u32) {
    byte(output, 0x43);
    little(output, bits as i64, 4);
}

fn f64_const_bits<A>(output: A&, bits: u64) {
    byte(output, 0x44);
    little(output, bits as! i64, 8);
}

fn memarg64<A>(output: A&, memory: i64, offset: u64, alignment_log2: i64) -> bool {
    if !fits_unsigned(memory, 32) || !fits_unsigned(alignment_log2, 6) { return false; }
    uleb(output, alignment_log2 | (if memory == 0 { 0 } else { 64 }));
    if memory != 0 { uleb(output, memory); }
    u64_leb(output, offset);
    true
}

fn heap_type<A>(output: A&, type_index_or_abstract_code: i64) -> bool {
    if !fits_signed(type_index_or_abstract_code, 33) { return false; }
    sleb(output, type_index_or_abstract_code);
    true
}

fn simd_bytes<A>(output: A&, bits: const u8[:]) -> bool {
    if bits.len != 16 { return false; }
    output.append(bits);
    true
}

fn shuffle_lanes<A>(output: A&, lanes: const u8[:]) -> bool {
    if lanes.len != 16 { return false; }
    for lane in lanes {
        if lane >= 32 { return false; }
    }
    output.append(lanes);
    true
}

fn data_segment32<A>(output: A&, content: const u8[:], memory: i64 = -1, offset: i64 = 0) -> bool {
    if !fits_unsigned(content.len, 32) || (memory != -1 && !fits_unsigned(memory, 32)) ||
       !fits_unsigned(offset, 32) {
        return false;
    }
    if memory < 0 {
        byte(output, 1); // passive
    } else {
        byte(output, if memory == 0 { 0 } else { 2 });
        if memory != 0 { uleb(output, memory); }
        i32_const(output, offset);
        byte(output, 0x0b);
    }
    uleb(output, content.len);
    output.append(content);
    true
}
