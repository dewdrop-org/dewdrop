// The ELF writer carries this compiler model separately from .text. The
// Linux debug link path converts it to standard relocatable DWARF.
struct NativeDebugBinding {
    first: i64 = -1,
    displacement: i64 = 0,
    constant: bool = false,
    bits: u64 = 0
}

struct NativeDebugPiece {
    kind: i64 = 0,
    size: i64 = 0,
    lo: u64 = 0,
    hi: u64 = 0,
    watch: i64 = 0,
    caller_saved: bool = false
}

struct NativeDebugOptLoc {
    binding: i64 = -1,
    begin_pc: i64 = 0,
    end_pc: i64 = -1,
    count: i64 = 0,
    p0: NativeDebugPiece = NativeDebugPiece {},
    p1: NativeDebugPiece = NativeDebugPiece {}
}

struct NativeDebugInline {
    parent: i64 = -1,
    begin_pc: i64 = 0,
    end_pc: i64 = -1,
    call_token: i64 = -1,
    callee: i64 = -1
}

var native_debug_payload: u8[>..] = [];
var native_debug_records: u8[>..<] = [];
var native_debug_bindings: NativeDebugBinding[>..<] = [];
var native_debug_opt_locs: NativeDebugOptLoc[>..<] = [];
var native_debug_opt_by_binding = dictionary<i64, i64> {};
var native_debug_opt_by_watch = dictionary<i64, i64> {};
var native_debug_opt_watch_next0: i64[>..<] = [];
var native_debug_opt_watch_next1: i64[>..<] = [];
var native_debug_opt_caller_saved: i64[>..<] = [];
var native_debug_opt_shared: i64[>..<] = [];
var native_debug_inlines: NativeDebugInline[>..<] = [];
var native_debug_watch_seen = dictionary<i64, bool> {};
var native_debug_watch_shared = dictionary<i64, bool> {};
var native_debug_heads: i64[>..<] = [];
var native_debug_next: i64[>..<] = [];
var native_debug_layouts = dictionary<i64, bool> {};
var native_debug_entered_source = false;
var native_debug_last_position = -1;
var native_debug_last_pc = -1;

fn native_debug_enabled() -> bool { return (debug_profile & 3) != 0; }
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
    native_debug_payload.append("DEWDBG02");
    byte(native_debug_payload, (debug_profile & (3 | DebugRuntimeInspect)) |
         (if native_debug_enabled() && !debug_optimization() { 16 } else { 0 }));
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
    if ty == Unit { return "Unit", 1, 128; }
    if ty == ByteType { return "U8", 1, 7; }
    if ty == Float32 { return "F32", 4, 4; }
    if ty == Float64 { return "F64", 8, 4; }
    if ty == RawVector { return "V128", 16, 0; }
    if ty == I8Vector { return "I8x16", 16, 0; }
    if ty == U8Vector { return "U8x16", 16, 0; }
    if ty == I16Vector { return "I16x8", 16, 0; }
    if ty == U16Vector { return "U16x8", 16, 0; }
    if ty == I32Vector { return "I32x4", 16, 0; }
    if ty == Vector4 { return "U32x4", 16, 0; }
    if ty == I64Vector { return "I64x2", 16, 0; }
    if ty == U64Vector { return "U64x2", 16, 0; }
    if ty == F16Vector { return "F16x8", 16, 0; }
    if ty == F32Vector { return "F32x4", 16, 0; }
    if ty == F64Vector { return "F64x2", 16, 0; }
    if array_reference(ty) { return "", 8, 256; }
    if array_element(ty) != 0 { return "", 4, 256; }
    if owner_reference(ty) || ty == CodePage || ty == CodeLease { return "", 4, 256; }
    if shape_type(ty) && !shapes[ty - CompositeBase].array_wrapper { return "", 4, 256; }
    return "", 0, 0;
}

fn native_debug_name(token: i64) {
    native_debug_string(native_debug_payload, if token < 0 { "" } else { spelling(token) });
}

fn native_debug_layout_id(ty: i64) -> i64 {
    return if borrowed_array(ty) { 0x40000000 | reference_target(ty) } else { ty };
}

fn native_debug_list_type(ty: i64) -> i64, i64 {
    if element_reference(ty) { return 6, reference_target(ty); }
    if borrowed_array(ty) { return 5, receiver_element(ty); }
    let element = array_element(ty);
    if element == 0 { return 0, 0; }
    return 4, element;
}

fn native_debug_layout_header(ty: i64, kind: i64, size_bytes: i64, name: i64, forms: i64) {
    byte(native_debug_payload, 8);
    little(native_debug_payload, native_debug_layout_id(ty), 4);
    little(native_debug_payload, kind, 4);
    little(native_debug_payload, size_bytes, 4);
    native_debug_name(name);
    little(native_debug_payload, forms, 4);
}

fn native_debug_root(ty: i64) {
    let index = ty - ReferenceBase;
    let root = roots[index];
    let layout = layouts[root.layout];
    native_debug_layout_header(ty, 8, layout.size, root.name, 1);
    little(native_debug_payload, index, 4);
    native_debug_name(-1);
    little(native_debug_payload, layout.count, 4);
    for field_index in layout.first..(layout.first + layout.count) {
        let field = fields[field_index];
        native_debug_name(field.name);
        little(native_debug_payload, field.offset, 4);
        little(native_debug_payload, 7, 4);
        little(native_debug_payload, field.width, 4);
        little(native_debug_payload, 0, 4);
        little(native_debug_payload, 0, 4);
    }
}

recursive fn native_debug_shape(ty: i64) {
    let _, _, format = native_debug_type(ty);
    if format != 256 || native_debug_layouts.contains(ty) { return; }
    native_debug_layouts.insert(ty, true);
    if owner_reference(ty) { native_debug_root(ty); return; }
    if ty == CodePage || ty == CodeLease {
        native_debug_layout_header(ty, 7, 0, -1, 1);
        little(native_debug_payload, if ty == CodeLease { 1 } else { 0 }, 4);
        native_debug_name(-1);
        little(native_debug_payload, 0, 4);
        return;
    }
    let list_kind, element = native_debug_list_type(ty);
    if list_kind != 0 {
        let _, element_width, encoding = native_debug_type(element);
        let typed = encoding == 256;
        native_debug_layout_header(ty, list_kind, max(4, element_width), -1, 1);
        native_debug_name(-1);
        little(native_debug_payload, 1, 4);
        native_debug_name(-1);
        little(native_debug_payload, 0, 4);
        little(native_debug_payload, if typed { 258 } else { encoding }, 4);
        little(native_debug_payload, element_width, 4);
        little(native_debug_payload, if typed { native_debug_layout_id(element) } else { 0 }, 4);
        little(native_debug_payload, 0, 4);
        if typed { native_debug_shape(element); }
        return;
    }
    let shape = shapes[ty - CompositeBase];
    let declaration = shape.declaration;
    let kind = if declaration < 0 { 3 } else if aggregate_decls[declaration].kind == Enumeration { 2 } else { 1 };
    native_debug_layout_header(ty, kind, shape.words * 4,
                               if declaration < 0 { -1 } else { aggregate_decls[declaration].name }, shape.count);
    for index in shape.first..(shape.first + shape.count) {
        let form = shape_forms[index];
        native_debug_name(if kind == 2 { form.name } else { -1 });
        little(native_debug_payload, form.count, 4);
        for field_index in form.first..(form.first + form.count) {
            let field = shape_fields[field_index];
            let _, width, encoding = native_debug_type(field.ty);
            let checked = encoding == 256;
            let nested = checked && shape_type(field.ty) && array_element(field.ty) == 0;
            native_debug_name(field.name);
            little(native_debug_payload, field.offset * 4, 4);
            little(native_debug_payload, if nested { 0 } else if checked { 258 } else if width == 0 { 257 } else { encoding }, 4);
            little(native_debug_payload, if field.indirect { 4 } else if nested || width == 0 { shape_words(field.ty) * 4 } else { width }, 4);
            little(native_debug_payload, if checked { native_debug_layout_id(field.ty) } else { 0 }, 4);
            little(native_debug_payload, if field.indirect { 1 } else { 0 }, 4);
        }
    }
    for index in shape.first..(shape.first + shape.count) {
        let form = shape_forms[index];
        for field_index in form.first..(form.first + form.count) {
            native_debug_shape(shape_fields[field_index].ty);
        }
    }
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
        if event.retired { continue; }
        let local = index - function.first_event;
        native_debug_next[local] = native_debug_heads[event.instruction];
        native_debug_heads[event.instruction] = local;
        if native_arch != NativeX64 || !native_debug_full() || !debug_optimization() ||
           event.value < 0 || event.binding < 0 || event.block_id < 0 ||
           block_numbers[event.block_id] < 0 { continue; }
        let _, width, _ = native_debug_type(values[event.value].ty);
        if width == 0 || values[event.value].ty == Unit { continue; }
        let value = canonical_value(event.value);
        let definition = values[value].definition;
        if definition >= 0 && emitted_node(definition).op == Removed && !x64_machine_immediate(value) { continue; }
        note_use(value, event.block_id, event.instruction);
    }
}

fn risc_debug_note_uses(instruction: i64, block_id: i64) {
    let function = debug_functions[debug_functions.len - 1];
    var local = native_debug_heads[instruction];
    while local >= 0 {
        let event = debug_events[function.first_event + local];
        local = native_debug_next[local];
        if event.block_id != block_id || event.value < 0 || event.binding < 0 { continue; }
        let value = canonical_value(event.value);
        let ty = values[value].ty;
        let _, width, _ = native_debug_type(ty);
        let definition = values[value].definition;
        if ty == Unit || width == 0 || (definition >= 0 && emitted_node(definition).op == Removed) { continue; }
        risc_note_use(value, block_id, instruction);
    }
}

fn native_debug_x64_dwarf_reg(reg: i64) -> i64 {
    if reg == 0 { return 0; }
    if reg == 1 { return 2; }
    if reg == 2 { return 1; }
    if reg == 3 { return 3; }
    if reg == 4 { return 7; }
    if reg == 5 { return 6; }
    if reg == 6 { return 4; }
    if reg == 7 { return 5; }
    return reg;
}

fn native_debug_x64_caller_saved(reg: i64) -> bool {
    return reg == 0 || reg == 1 || reg == 2 || reg == 6 || reg == 7 || (reg >= 8 && reg <= 11);
}

fn native_debug_value_watch(value: i64) -> i64 {
    let ty = values[value].ty;
    if native_arch == NativeX64 {
        let home = machine_location(value);
        if home < 0 { return 0; }
        if home < FirstStackSlot {
            let fp = float_type(ty) || vector_type(ty);
            return (if fp { 256 } else { 0 }) + home + 1;
        }
        return 512 + home;
    }
    let home = risc_home(value);
    if home < 0 { return 0; }
    if home < RiscSlot {
        return risc_storage_class(ty) * 256 + home + 1;
    }
    return 1024 + home;
}

fn native_debug_count_opt_writes() {
    native_debug_watch_seen.clear();
    native_debug_watch_shared.clear();
    for id in values.len {
        let watch = native_debug_value_watch(id);
        if watch != 0 {
            if native_debug_watch_seen.contains(watch) { native_debug_watch_shared.insert(watch, true); }
            else { native_debug_watch_seen.insert(watch, true); }
        }
    }
}

fn native_debug_resolve_piece(raw: i64, size: i64) -> NativeDebugPiece {
    let value = canonical_value(raw);
    let ty = values[value].ty;
    if ty == Unit {
        return NativeDebugPiece { kind: 1, size: size, lo: 0, hi: 0 };
    }
    if size <= 8 && flow_facts[value].kind == FlowConstant {
        let bits = flow_facts[value].bits;
        return NativeDebugPiece { kind: 1, size: size, lo: bits & 0xffffffff, hi: bits >> 32 };
    }
    let def = values[value].definition;
    if block_numbers[values[value].block_id] < 0 ||
       (def >= 0 && emitted_node(def).op == Removed) {
        return NativeDebugPiece {};
    }
    let watch = native_debug_value_watch(value);
    if watch == 0 { return NativeDebugPiece {}; }
    if native_arch == NativeX64 {
        let home = machine_location(value);
        if home < FirstStackSlot {
            let fp = float_type(ty) || vector_type(ty);
            let reg = if fp { 17 + home } else { native_debug_x64_dwarf_reg(home) };
            return NativeDebugPiece {
                kind: 2, size: size, lo: reg as u64, watch: watch,
                caller_saved: fp || native_debug_x64_caller_saved(home)
            };
        }
        let disp = x64_slot_disp(home, size);
        return NativeDebugPiece { kind: 3, size: size, lo: (disp as! u64) & 0xffffffff, watch: watch };
    }
    let home = risc_home(value);
    if home < RiscSlot {
        let bank = risc_storage_class(ty);
        let reg = if bank == 0 { home } else if arm_machine() { 64 + home } else { 32 + home };
        let saved = bank == 0 && risc_callee_saved(home);
        return NativeDebugPiece { kind: 2, size: size, lo: reg as u64, watch: watch, caller_saved: !saved };
    }
    let disp = risc_slot(home) - risc_frame - risc_debug_frame_header();
    return NativeDebugPiece { kind: 3, size: size, lo: (disp as! u64) & 0xffffffff, watch: watch };
}

fn native_debug_opt_track(idx: i64) {
    let loc = native_debug_opt_locs[idx];
    native_debug_opt_by_binding.insert(loc.binding, idx + 1);
    native_debug_opt_watch_next0.push(-1);
    native_debug_opt_watch_next1.push(-1);
    let w0 = loc.p0.watch;
    let w1 = loc.p1.watch;
    if w0 != 0 {
        let prev = native_debug_opt_by_watch.get(w0);
        native_debug_opt_watch_next0[idx] = if prev { prev - 1 } else { -1 };
        native_debug_opt_by_watch.insert(w0, idx + 1);
    }
    if w1 != 0 && w1 != w0 {
        let prev = native_debug_opt_by_watch.get(w1);
        native_debug_opt_watch_next1[idx] = if prev { prev - 1 } else { -1 };
        native_debug_opt_by_watch.insert(w1, idx + 1);
    }
    if loc.p0.caller_saved || loc.p1.caller_saved {
        native_debug_opt_caller_saved.push(idx);
    }
    let shared0 = w0 != 0 && native_debug_watch_shared.contains(w0);
    let shared1 = w1 != 0 && native_debug_watch_shared.contains(w1);
    if shared0 || shared1 {
        native_debug_opt_shared.push(idx);
    }
}

fn native_debug_opt_close_binding(binding: i64) {
    let entry = native_debug_opt_by_binding.get(binding);
    if entry && entry > 0 {
        let index = entry - 1;
        if native_debug_opt_locs[index].end_pc < 0 {
            native_debug_opt_locs[index].end_pc = native_text.len;
        }
        native_debug_opt_by_binding.insert(binding, 0);
    }
}

fn native_debug_opt_clobber_watch(watch: i64) {
    if watch == 0 { return; }
    let head = native_debug_opt_by_watch.get(watch);
    var cur = if head { head - 1 } else { -1 };
    if cur < 0 { return; }
    native_debug_opt_by_watch.insert(watch, 0);
    while cur >= 0 {
        let loc = native_debug_opt_locs[cur];
        let next = if loc.p0.watch == watch { native_debug_opt_watch_next0[cur] }
                   else { native_debug_opt_watch_next1[cur] };
        if loc.end_pc < 0 { native_debug_opt_locs[cur].end_pc = native_text.len; }
        cur = next;
    }
}

fn native_debug_opt_clobber_call() {
    for index in native_debug_opt_caller_saved {
        if native_debug_opt_locs[index].end_pc < 0 {
            native_debug_opt_locs[index].end_pc = native_text.len;
        }
    }
    native_debug_opt_caller_saved.resize(0);
}

fn native_debug_opt_join() {
    for index in native_debug_opt_shared {
        if native_debug_opt_locs[index].end_pc < 0 {
            native_debug_opt_locs[index].end_pc = native_text.len;
        }
    }
    native_debug_opt_shared.resize(0);
}

fn native_debug_opt_instruction(index: i64) {
    if debug_optimization() || !native_debug_full() { return; }
    let node = emitted_node(index);
    if node.op == Removed { return; }
    let is_call = if native_arch == NativeX64 { node.op == Call } else { risc_returns_from_call(node) };
    if is_call { native_debug_opt_clobber_call(); }
    let result = instruction_info[index].result as i64;
    if result >= 0 { native_debug_opt_clobber_watch(native_debug_value_watch(result)); }
}

fn native_debug_inline_enter(token: i64, callee: i64) {
    var parent = -1;
    var scan = native_debug_inlines.len;
    while scan > 0 {
        scan--;
        if native_debug_inlines[scan].end_pc < 0 { parent = scan; break; }
    }
    native_debug_inlines.push(NativeDebugInline {
        parent: parent, begin_pc: native_text.len, end_pc: -1, call_token: token, callee: callee
    });
}

fn native_debug_inline_exit() {
    var scan = native_debug_inlines.len;
    while scan > 0 {
        scan--;
        if native_debug_inlines[scan].end_pc < 0 {
            native_debug_inlines[scan].end_pc = native_text.len;
            break;
        }
    }
}

fn native_debug_opt_record(id: i64, event: DebugEvent) {
    native_debug_opt_close_binding(id);
    if event.kind == DebugLifetimeEnd || event.value < 0 { return; }
    let source = debug_bindings[event.binding];
    let _, width, _ = native_debug_type(source.ty);
    if width == 0 { return; }
    let value = canonical_value(event.value);
    let p0 = native_debug_resolve_piece(value, width);
    if p0.kind != 0 {
        native_debug_opt_locs.push(NativeDebugOptLoc {
            binding: id, begin_pc: native_text.len, end_pc: -1, count: 1, p0: p0
        });
        native_debug_opt_track(native_debug_opt_locs.len - 1);
        return;
    }
    let def = values[value].definition;
    if width == 8 && def >= 0 && tape[def].op == Join64 {
        let lo_piece = native_debug_resolve_piece(operand(tape[def], 0), 4);
        let hi_piece = native_debug_resolve_piece(operand(tape[def], 1), 4);
        if lo_piece.kind != 0 && hi_piece.kind != 0 {
            native_debug_opt_locs.push(NativeDebugOptLoc {
                binding: id, begin_pc: native_text.len, end_pc: -1, count: 2, p0: lo_piece, p1: hi_piece
            });
            native_debug_opt_track(native_debug_opt_locs.len - 1);
        }
    }
}

fn native_debug_begin(frame: i64) -> i64 {
    native_debug_records.resize(0);
    native_debug_bindings.resize(0);
    native_debug_opt_locs.resize(0);
    native_debug_opt_by_binding.clear();
    native_debug_opt_by_watch.clear();
    native_debug_opt_watch_next0.resize(0);
    native_debug_opt_watch_next1.resize(0);
    native_debug_opt_caller_saved.resize(0);
    native_debug_opt_shared.resize(0);
    native_debug_inlines.resize(0);
    native_debug_entered_source = false;
    if !debug_optimization() && native_debug_full() { native_debug_count_opt_writes(); }
    if !native_debug_full() { return frame; }
    let function = debug_functions[debug_functions.len - 1];
    var homes = 0;
    for id in function.first_binding..debug_bindings.len {
        let _, width, _ = native_debug_type(debug_bindings[id].ty);
        if width == 0 || !debug_optimization() || debug_bindings[id].retired {
            native_debug_bindings.push(NativeDebugBinding {});
        } else {
            homes += if width == 16 { 2 } else { 1 };
            native_debug_bindings.push(NativeDebugBinding {
                displacement: if native_arch == NativeX64 { -16 - x64_extra_saved_bytes() - frame - homes * 8 }
                              else { -risc_debug_frame_header() - homes * 8 }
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

fn native_debug_point(position: i64) {
    byte(native_debug_records, 6);
    little(native_debug_records, native_text.len, 4);
    little(native_debug_records, position, 4);
}

fn native_debug_write(binding: i64) {
    byte(native_debug_records, 7);
    little(native_debug_records, native_text.len, 4);
    little(native_debug_records, binding, 4);
}

fn native_debug_rule(operation: i64, reg: i64 = 0, value: i64 = 0) {
    byte(native_debug_records, 5);
    little(native_debug_records, native_text.len, 4);
    little(native_debug_records, operation, 4);
    little(native_debug_records, reg, 4);
    little(native_debug_records, value, 4);
}

fn native_debug_relocate_rv() {
    var offset = 0;
    while offset < native_debug_records.len {
        let kind = native_debug_records[offset];
        var position = 0;
        for index in 4 { position |= (native_debug_records[offset + 1 + index] as i64) << (index * 8); }
        let relocated = rv_compact_position(position);
        for index in 4 {
            native_debug_records[offset + 1 + index] = ((relocated >> (index * 8)) & 255) as u8;
        }
        invariant(kind == 3 || (kind >= 5 && kind <= 7));
        offset += if kind == 3 { 21 } else if kind == 5 { 17 } else { 9 };
    }
    for binding, index in native_debug_bindings {
        if binding.first >= 0 { native_debug_bindings[index].first = rv_compact_position(binding.first); }
    }
    for loc, index in native_debug_opt_locs {
        native_debug_opt_locs[index].begin_pc = rv_compact_position(loc.begin_pc);
        if loc.end_pc >= 0 { native_debug_opt_locs[index].end_pc = rv_compact_position(loc.end_pc); }
    }
    for site, index in native_debug_inlines {
        native_debug_inlines[index].begin_pc = rv_compact_position(site.begin_pc);
        if site.end_pc >= 0 { native_debug_inlines[index].end_pc = rv_compact_position(site.end_pc); }
    }
}

fn risc_debug_home(value: i64, ty: i64, width: i64, displacement: i64) {
    let offset = risc_frame + risc_debug_frame_header() + displacement;
    if width == 16 {
        let reg = risc_read_vector(value, risc_vector_work(0));
        risc_vec_mem(reg, risc_sp(), offset, false);
    } else {
        let reg = if ty == Unit { risc_zero() } else { risc_read(value, risc_work(0)) };
        risc_mem(reg, risc_sp(), offset, if width == 8 { 8 } else { 4 }, false);
    }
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
            if native_debug_full() { native_debug_point(event.first); }
            native_debug_entered_source = true;
            if debug_optimization() {
                if native_arch == NativeX64 { x86::nop(native_text); }
                else { risc_word(if arm_machine() { 0xd503201f } else { 0x13 }); }
            }
        } else if !debug_optimization() && (event.kind == DebugInlineEnter || event.kind == DebugInlineExit) {
            if event.kind == DebugInlineEnter { native_debug_inline_enter(event.first, event.callee); }
            else { native_debug_inline_exit(); }
        } else if native_debug_full() && event.binding >= 0 {
            let id = event.binding - function.first_binding;
            if event.kind == DebugLifetimeEnd {
                if !debug_optimization() { native_debug_opt_close_binding(id); }
                native_debug_point(event.first);
                continue;
            }
            let binding = native_debug_bindings[id];
            if !debug_optimization() {
                if event.kind == DebugInitialize {
                    let source = debug_bindings[event.binding];
                    native_debug_bindings[id].first = native_text.len;
                    if !source.parameter { native_debug_point(event.first); }
                }
                native_debug_opt_record(id, event);
                continue;
            }
            if binding.displacement == 0 { continue; }
            let ty = debug_bindings[event.binding].ty;
            let value = canonical_value(event.value);
            let definition = values[value].definition;
            let immediate = if native_arch == NativeX64 { x64_machine_immediate(value) } else { risc_rematerialize(value) };
            if ty != Unit && (block_numbers[values[value].block_id] < 0 ||
               (definition >= 0 && emitted_node(definition).op == Removed && !immediate)) {
                continue;
            }
            let _, width, _ = native_debug_type(ty);
            if native_arch != NativeX64 {
                risc_debug_home(value, ty, width, binding.displacement);
            } else if width == 16 {
                read_vector(0, value);
                invariant(x86::vector_memory(native_text, 0, 5, binding.displacement, true));
            } else {
                if ty == Unit { invariant(x86::mov_imm(native_text, 0, 0)); }
                else { read_native(0, value); }
                invariant(x86::memory(native_text, 0, 5, binding.displacement, if width == 8 { 8 } else { 4 }, true));
            }
            if event.kind == DebugInitialize {
                native_debug_bindings[id].first = native_text.len;
                if !debug_bindings[event.binding].parameter { native_debug_point(event.first); }
            } else { native_debug_write(id); }
        }
    }
}

fn native_debug_u32(output: u8[>..]&, value: i64, token: i64) {
    if value < 0 || value > 0xffffffff { fail(token, "debug information exceeds 32-bit format limits"); }
    little(output, value, 4);
}

fn native_debug_finish(start: i64) {
    let function = debug_functions[debug_functions.len - 1];
    let source = debug_source_location(function.declaration);
    byte(native_debug_payload, 2);
    native_debug_u32(native_debug_payload, start, function.declaration);
    native_debug_u32(native_debug_payload, native_text.len, function.declaration);
    native_debug_u32(native_debug_payload, source.file, function.declaration);
    native_debug_u32(native_debug_payload, source.line, function.declaration);
    native_debug_string(native_debug_payload, spelling(function.declaration));
    native_debug_payload.append(native_debug_records[..]);
    for slot, index in native_debug_bindings {
        if debug_optimization() && slot.displacement == 0 { continue; }
        let item = debug_bindings[function.first_binding + index];
        if item.retired { continue; }
        let location = debug_source_location(item.first);
        let type_name, width, encoding = native_debug_type(item.ty);
        if width == 0 { continue; }
        byte(native_debug_payload, 4);
        native_debug_string(native_debug_payload, spelling(item.first));
        native_debug_string(native_debug_payload, type_name);
        little(native_debug_payload, width, 4);
        little(native_debug_payload, encoding, 4);
        little(native_debug_payload, location.file, 4);
        little(native_debug_payload, location.line, 4);
        little(native_debug_payload, slot.first, 4);
        little(native_debug_payload, item.initialized_at, 4);
        little(native_debug_payload, debug_scopes[item.scope].end, 4);
        little(native_debug_payload, slot.displacement, 4);
        little(native_debug_payload, if item.parameter { 1 } else { 0 }, 4);
        little(native_debug_payload, index, 4);
        little(native_debug_payload, if encoding == 256 { native_debug_layout_id(item.ty) } else { 0 }, 4);
        if encoding == 256 { native_debug_shape(item.ty); }
        if slot.constant {
            byte(native_debug_payload, 9);
            little(native_debug_payload, index, 4);
            little(native_debug_payload, slot.bits as! i64, 8);
        }
    }
    if !debug_optimization() {
        for loc in native_debug_opt_locs {
            let stop_pc = if loc.end_pc < 0 { native_text.len } else { loc.end_pc };
            if stop_pc <= loc.begin_pc { continue; }
            byte(native_debug_payload, 10);
            little(native_debug_payload, loc.binding, 4);
            little(native_debug_payload, loc.begin_pc, 4);
            little(native_debug_payload, stop_pc, 4);
            byte(native_debug_payload, loc.count);
            byte(native_debug_payload, loc.p0.kind);
            byte(native_debug_payload, loc.p0.size);
            little(native_debug_payload, loc.p0.lo as! i64, 4);
            little(native_debug_payload, loc.p0.hi as! i64, 4);
            if loc.count > 1 {
                byte(native_debug_payload, loc.p1.kind);
                byte(native_debug_payload, loc.p1.size);
                little(native_debug_payload, loc.p1.lo as! i64, 4);
                little(native_debug_payload, loc.p1.hi as! i64, 4);
            }
        }
        var remap: i64[>..<] = [];
        var emitted = 0;
        for site in native_debug_inlines {
            let stop_pc = if site.end_pc < 0 { native_text.len } else { site.end_pc };
            var parent = site.parent;
            while parent >= 0 && remap[parent] < 0 { parent = native_debug_inlines[parent].parent; }
            let mapped_parent = if parent < 0 { -1 } else { remap[parent] };
            if stop_pc > site.begin_pc && site.call_token >= 0 && site.callee >= 0 && site.callee < functions.len {
                remap.push(emitted);
                emitted++;
                let call_loc = debug_source_location(site.call_token);
                let callee_decl = functions[site.callee].name;
                let callee_loc = debug_source_location(callee_decl);
                byte(native_debug_payload, 11);
                little(native_debug_payload, mapped_parent, 4);
                little(native_debug_payload, site.begin_pc, 4);
                little(native_debug_payload, stop_pc, 4);
                little(native_debug_payload, call_loc.file, 4);
                little(native_debug_payload, call_loc.line, 4);
                little(native_debug_payload, callee_loc.file, 4);
                little(native_debug_payload, callee_loc.line, 4);
                native_debug_string(native_debug_payload, spelling(callee_decl));
            } else {
                remap.push(-1);
            }
        }
    }
}
