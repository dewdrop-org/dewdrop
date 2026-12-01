// The ELF writer carries this compiler model separately from .text. The
// Linux debug link path converts it to standard relocatable DWARF.
struct NativeDebugBinding {
    first: i64 = -1,
    end: i64 = -1,
    displacement: i64 = 0
}

var native_debug_payload: u8[>..] = [];
var native_debug_records: u8[>..<] = [];
var native_debug_bindings: NativeDebugBinding[>..<] = [];
var native_debug_heads: i64[>..<] = [];
var native_debug_next: i64[>..<] = [];
var native_debug_entered_source = false;
var native_debug_last_position = -1;
var native_debug_last_pc = -1;

fn native_debug_enabled() -> bool { return (debug_profile & 3) != 0 && debug_optimization(); }
fn native_debug_full() -> bool { return (debug_profile & 3) == DebugInfoFull; }

fn native_debug_layout() {
    // Parser order keeps lexical blocks together, including the body before
    // a loop exit. Block IDs can be reserved well before their source is read.
    lowered_blocks.resize(0);
    for block_id, index in flow_block {
        if blocks[block_id].first == index && block_numbers[block_id] >= 0 {
            block_numbers[block_id] = lowered_blocks.len;
            lowered_blocks.push(block_id);
        }
    }
}

fn native_debug_string(output: u8[>..]&, value: const u8[:]) {
    little(output, value.len, 4);
    output.append(value);
}

fn native_debug_header() {
    native_debug_payload.append("DEWDBG01");
    byte(native_debug_payload, debug_profile & 3);
    for source in debug_sources {
        byte(native_debug_payload, 1);
        let path = debug_source_paths[source.display.first..(source.display.first + source.display.length)];
        native_debug_string(native_debug_payload, path);
        little(native_debug_payload, source.fingerprint as! i64, 8);
    }
}

fn native_debug_type(ty: i64) -> const u8[:], i64, i64 {
    if ty == Int { return "U32", 4, 7; }
    if ty == Signed { return "I32", 4, 5; }
    if ty == UInt64 { return "U64", 8, 7; }
    if ty == Int64 { return "I64", 8, 5; }
    if ty == Bool { return "Bool", 1, 2; }
    if ty == ByteType { return "U8", 1, 7; }
    if ty == Float32 { return "F32", 4, 4; }
    if ty == Float64 { return "F64", 8, 4; }
    return "", 0, 0;
}

fn plan_native_debug_events() {
    native_debug_heads.resize(0);
    native_debug_heads.resize(tape.len + 1, -1);
    native_debug_next.resize(0);
    let function = debug_functions[debug_functions.len - 1];
    native_debug_next.resize(debug_events.len - function.first_event, -1);
    var index = debug_events.len;
    while index > function.first_event {
        index--;
        let event = debug_events[index];
        let local = index - function.first_event;
        native_debug_next[local] = native_debug_heads[event.instruction];
        native_debug_heads[event.instruction] = local;
        if !native_debug_full() || event.value < 0 || event.binding < 0 || event.block_id < 0 ||
           block_numbers[event.block_id] < 0 || !integer_type(values[event.value].ty) &&
           !float_type(values[event.value].ty) && values[event.value].ty != Bool { continue; }
        let value = canonical_value(event.value);
        let definition = values[value].definition;
        if definition >= 0 && emitted_node(definition).op == Removed && !x64_machine_immediate(value) { continue; }
        note_use(value, event.block_id, event.instruction);
    }
}

fn native_debug_begin(frame: i64) -> i64 {
    native_debug_records.resize(0);
    native_debug_bindings.resize(0);
    native_debug_entered_source = false;
    if !native_debug_full() { return frame; }
    let function = debug_functions[debug_functions.len - 1];
    var homes = 0;
    for id in function.first_binding..debug_bindings.len {
        let _, width, _ = native_debug_type(debug_bindings[id].ty);
        if width == 0 {
            native_debug_bindings.push(NativeDebugBinding {});
        } else {
            homes++;
            native_debug_bindings.push(NativeDebugBinding {
                displacement: -16 - x64_extra_saved_bytes() - frame - homes * 8
            });
        }
    }
    return frame + ((homes * 8 + 15) & -16);
}

fn native_debug_line(position: i64, flags: i64) {
    let source = debug_source_location(position);
    invariant(source.file >= 0 && source.line > 0);
    byte(native_debug_records, 3);
    little(native_debug_records, native_text.len, 4);
    little(native_debug_records, source.file, 4);
    little(native_debug_records, source.line, 4);
    little(native_debug_records, source.column, 4);
    little(native_debug_records, flags, 4);
    native_debug_last_position = position;
    native_debug_last_pc = native_text.len;
}

fn native_debug_epilogue() {
    if native_debug_last_pc < native_text.len {
        native_debug_line(native_debug_last_position, 4);
    }
}

fn native_debug_rule(operation: i64, reg: i64 = 0, value: i64 = 0) {
    byte(native_debug_records, 5);
    little(native_debug_records, native_text.len, 4);
    little(native_debug_records, operation, 4);
    little(native_debug_records, reg, 4);
    little(native_debug_records, value, 4);
}

fn native_debug_at(instruction: i64, block_id: i64) {
    let function = debug_functions[debug_functions.len - 1];
    var local = native_debug_heads[instruction];
    while local >= 0 {
        let event = debug_events[function.first_event + local];
        local = native_debug_next[local];
        if event.block_id != block_id { continue; }
        if event.kind == DebugStatement {
            native_debug_line(event.first, if native_debug_entered_source { 1 } else { 3 });
            native_debug_entered_source = true;
            x86::nop(native_text);
        } else if native_debug_full() && event.binding >= 0 {
            let id = event.binding - function.first_binding;
            let binding = native_debug_bindings[id];
            if binding.displacement == 0 { continue; }
            if event.kind == DebugLifetimeEnd {
                native_debug_bindings[id].end = native_text.len;
                continue;
            }
            let value = canonical_value(event.value);
            let definition = values[value].definition;
            if block_numbers[values[value].block_id] < 0 ||
               (definition >= 0 && emitted_node(definition).op == Removed && !x64_machine_immediate(value)) {
                continue;
            }
            read_native(0, value);
            let _, width, _ = native_debug_type(values[value].ty);
            invariant(x86::memory(native_text, 0, 5, binding.displacement, if width == 8 { 8 } else { 4 }, true));
            if event.kind == DebugInitialize { native_debug_bindings[id].first = native_text.len; }
        }
    }
}

fn native_debug_finish(start: i64) {
    let function = debug_functions[debug_functions.len - 1];
    let source = debug_source_location(function.declaration);
    byte(native_debug_payload, 2);
    little(native_debug_payload, start, 4);
    little(native_debug_payload, native_text.len, 4);
    little(native_debug_payload, source.file, 4);
    little(native_debug_payload, source.line, 4);
    native_debug_string(native_debug_payload, spelling(function.declaration));
    native_debug_payload.append(native_debug_records[..]);
    for slot, index in native_debug_bindings {
        let end = if slot.end < 0 { native_text.len } else { slot.end };
        if slot.first < 0 || slot.first >= end { continue; }
        let item = debug_bindings[function.first_binding + index];
        let location = debug_source_location(item.first);
        let type_name, width, encoding = native_debug_type(item.ty);
        byte(native_debug_payload, 4);
        native_debug_string(native_debug_payload, spelling(item.first));
        native_debug_string(native_debug_payload, type_name);
        little(native_debug_payload, width, 4);
        little(native_debug_payload, encoding, 4);
        little(native_debug_payload, location.file, 4);
        little(native_debug_payload, location.line, 4);
        little(native_debug_payload, slot.first, 4);
        little(native_debug_payload, end, 4);
        little(native_debug_payload, slot.displacement, 4);
        little(native_debug_payload, if item.parameter { 1 } else { 0 }, 4);
    }
}
