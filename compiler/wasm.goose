import wasm_encoder;

var wasm_types: u8[>..] = [];
var wasm_imports: u8[>..] = [];
var wasm_functions: u8[>..] = [];
var wasm_memories: u8[>..] = [];
var wasm_exports: u8[>..] = [];
var wasm_code: u8[>..] = [];
struct WasmBodyRecord { start: i64 = 0, size: i64 = 0, calls: i64 = 0, call_end: i64 = 0 }
struct WasmCallSite { offset: i64, routine: i64 }
var wasm_records: WasmBodyRecord[>..] = [];
var wasm_unlinked_body: u8[>..<] = [];
var wasm_calls: WasmCallSite[>..<] = [];
var wasm_data: u8[>..] = [];
var wasm_body: u8[>..<] = [];
var wasm_map: i64[>..] = [];
var wasm_byte_memory = false;
var wasm_value_locals: i64[>..<] = [];
var wasm_local_types: u8[>..<] = [];

fn initialize_wasm_indices() {
    var next_definition = 0;
    for routine, id in functions {
        if retained_routines[id] && routine.kind < Private { next_definition++; }
    }
    var next_import = 0;
    for routine, id in functions {
        if !retained_routines[id] { wasm_map.push(-1); }
        else if routine.kind < Private {
            wasm_map.push(next_import);
            next_import++;
        } else {
            wasm_map.push(next_definition);
            next_definition++;
        }
    }
}

fn w(byte_value: i64) { byte(wasm_body, byte_value); }
fn w_index(value: i64) { invariant(uleb(wasm_body, value)); }

fn w_const(value: i64) {
    invariant(wasm_encode::i32_const(wasm_body, value));
}

fn local_get(index: i64) { w(0x20); w_index(index); }
fn local_set(index: i64) { w(0x21); w_index(index); }

fn wasm_type(ty: i64) -> u8 {
    let eff = repr_type(ty);
    return if eff == Float32 { 0x7d } else if eff == Float64 { 0x7c } else if vector_type(eff) { 0x7b }
           else if wide_scalar(eff) { 0x7e } else { 0x7f };
}

fn w_scalar_constant(ty: i64, bits: u64) {
    let eff = repr_type(ty);
    if eff == Float32 { wasm_encode::f32_const_bits(wasm_body, bits as! u32); }
    else if eff == Float64 { wasm_encode::f64_const_bits(wasm_body, bits); }
    else if wide_scalar(eff) { wasm_encode::i64_const(wasm_body, bits as! i64); }
    else { w_const((bits & 0xffffffff) as i64); }
}

fn w_op(node: InstructionNode, ty: i64) -> i64 {
    if float_type(ty) {
        let base = if ty == Float64 { 0xa0 } else { 0x92 };
        if node.op == Add { return base; }
        if node.op == Subtract { return base + 1; }
        if node.op == Multiply { return base + 2; }
        if node.op == Divide { return base + 3; }
        invariant(node.op >= Equal && node.op <= GreaterEqual);
        let comparison_offset = if node.op == LessEqual { 4 } else if node.op == Greater { 3 } else { node.op - Equal };
        return (if ty == Float64 { 0x61 } else { 0x5b }) + comparison_offset;
    }
    let op = w_integer_op(node);
    return if wide_scalar(ty) { op + (if node.op >= Equal && node.op <= GreaterEqual { 11 } else { 18 }) } else { op };
}

fn w_integer_op(node: InstructionNode) -> i64 {
    if node.op == Add { return 0x6a; }
    if node.op == Subtract { return 0x6b; }
    if node.op == Multiply { return 0x6c; }
    if node.op == Divide { return if node.a == 1 { 0x6d } else { 0x6e }; }
    if node.op == Remainder { return if node.a == 1 { 0x6f } else { 0x70 }; }
    if node.op == BitAnd { return 0x71; }
    if node.op == BitOr { return 0x72; }
    if node.op == BitXor { return 0x73; }
    if node.op == ShiftLeft { return 0x74; }
    if node.op == ShiftRight { return if node.a == 1 { 0x75 } else { 0x76 }; }
    if node.op == Equal { return 0x46; }
    if node.op == NotEqual { return 0x47; }
    if node.op == Less { return if node.a == 1 { 0x48 } else { 0x49 }; }
    if node.op == LessEqual { return if node.a == 1 { 0x4c } else { 0x4d }; }
    if node.op == Greater { return if node.a == 1 { 0x4a } else { 0x4b }; }
    invariant(node.op == GreaterEqual);
    return if node.a == 1 { 0x4e } else { 0x4f };
}

fn wasm_trap_if(reason: i64) {
    w(0x04); w(0x40);
    w_const(reason);
    wasm_call(rt_numeric_trap);
    w(0x1a); w(0x00); w(0x0b);
}

fn wasm_call(id: i64) {
    invariant(retained_routines[id]);
    w(0x10);
    wasm_calls.push(WasmCallSite { offset: wasm_body.len, routine: id });
    w(0);
}

fn wasm_value(input: i64) {
    let value = canonical_value(input);
    if wasm_stackified[value] || value == wasm_pending_tee {
        var at = 0;
        while at < wasm_pending_values.len && wasm_pending_values[at] != value { at++; }
        invariant(at < wasm_pending_values.len);
        for index in at..(wasm_pending_values.len - 1) { wasm_pending_values[index] = wasm_pending_values[index + 1]; }
        wasm_pending_values.pop();
        if value == wasm_pending_tee { wasm_pending_tee = -1; }
        return;
    }
    if immediate_value(value) {
        w_scalar_constant(values[value].ty, flow_facts[value].bits);
        return;
    }
    invariant(live_values[value]);
    if wasm_direct(value) {
        let node = optimized_tape[values[value].definition];
        if node.op == Parameter { local_get(node.a); }
        else { w_scalar_constant(values[value].ty, constant_bits(node)); }
        return;
    }
    invariant(wasm_value_locals[value] >= 0);
    local_get(wasm_value_locals[value]);
}

fn wasm_literal_zero(input: i64) -> bool {
    let index = values[canonical_value(input)].definition;
    return index >= 0 && optimized_tape[index].op == Constant && constant_bits(optimized_tape[index]) == 0;
}

fn wasm_store_edge(jump: InstructionNode) {
    let target = blocks[jump.a];
    var remaining = jump.c;
    while remaining > 0 {
        remaining--;
        if !live_edge_argument(jump, remaining) { continue; }
        local_set(wasm_value_locals[phi_values[target.phi_first + remaining]]);
    }
}

fn wasm_dense_match(node: InstructionNode) {
    let table = dense_match_tables[node.a];
    w(0x02); w(0x7f);
    for label in table.count + 1 { w(0x02); w(0x40); }
    wasm_value(operand(node, 0));
    w(0x0e); w_index(table.count);
    for label in table.count + 1 { w_index(label); }
    for label in table.count {
        w(0x0b); w_const(table.cases[label]);
        w(0x0c); w_index(table.count - label);
    }
    w(0x0b); w_const(table.fallback); w(0x0b);
}

recursive fn wasm_instruction(index: i64, branch_depth: i64, pc: i64, next_block: i64) {
    let node = emitted_node(index);
    if node.op == Removed { return; }
    let result = instruction_info[index].result as i64;
    if (node.op == Constant || node.op == Parameter) && wasm_direct(result) { return; }
    if node.op == Parameter { local_get(node.a); }
    else if vector_instruction(node.op) { wasm_vector(node, values[result].ty); }
    else if node.op == ReduceBytes { wasm_reduce_bytes(node); }
    else if node.op == DenseMatch { wasm_dense_match(node); }
    else if node.op == Unreachable { w(0x00); }
    else if node.op == FailGuard { w_const(node.a); wasm_call(rt_numeric_trap); w(0x1a); }
    else if node.op == ShiftRightImmediate || node.op == KeepLowBits {
        let value = operand(node, 0);
        let ty = values[value].ty;
        wasm_value(value);
        w_scalar_constant(ty, if node.op == ShiftRightImmediate { node.a as u64 } else { low_bits_mask(node.a) });
        w(if node.op == ShiftRightImmediate { if wide_scalar(ty) { 0x88 } else { 0x76 } }
          else { if wide_scalar(ty) { 0x83 } else { 0x71 } });
    }
    else if node.op == ObjectAlloc {
        w_const(node.a);
        w_const(node.b);
        wasm_call(rt_object);
    } else if node.op == SlotLoad || node.op == SlotStore {
        wasm_value(operand(node, 0));
        w_const(node.a);
        if node.op == SlotStore { wasm_value(operand(node, 1)); }
        wasm_call(if node.op == SlotLoad { rt_get } else { rt_set });
        if node.op == SlotStore { w(0x1a); }
    } else if node.op == RootCheck {
        w_const(node.a);
        wasm_value(operand(node, 0));
        wasm_call(rt_check);
    } else if node.op == RecordAddress {
        wasm_value(operand(node, 0));
        w_const(layouts[roots[node.a].layout].size);
        w(0x6c);
    } else if node.op == ExtractLow32 || node.op == ExtractHigh32 {
        let input = operand(node, 0);
        let ty = values[input].ty;
        if byte_sequence(ty) && node.op == ExtractHigh32 { w_const(0); }
        else {
            wasm_value(input);
            if ty == Float32 { w(0xbc); }
            else if wide_scalar(ty) {
                if ty == Float64 { w(0xbd); }
                if node.op == ExtractHigh32 {
                    wasm_encode::i64_const(wasm_body, 32);
                    w(0x88); // i64.shr_u
                }
                w(0xa7); // i32.wrap_i64
            }
        }
    } else if node.op == Join64 {
        let ty = values[result].ty;
        wasm_value(operand(node, 0));
        if !byte_sequence(ty) {
            w(0xad);
            let high = operand(node, 1);
            if !wasm_literal_zero(high) {
                wasm_value(high);
                w(0xad);
                wasm_encode::i64_const(wasm_body, 32);
                w(0x86); w(0x84);
            }
            if ty == Float64 { w(0xbf); }
        }
    } else if node.op == Float32FromBits {
        wasm_value(operand(node, 0));
        w(0xbe);
    }
    else if node.op == Negate {
        let ty = values[result].ty;
        if !float_type(ty) { w_scalar_constant(ty, 0); }
        wasm_value(operand(node, 0));
        w(if ty == Float32 { 0x8c } else if ty == Float64 { 0x9a } else if wide_scalar(ty) { 0x7d } else { 0x6b });
    } else if node.op == DataAddress {
        wasm_byte_memory = true;
        w_const(node.a + 4);
    } else if memory_load(node.op) || memory_store(node.op) {
        if node.b == roots.len + 1 { wasm_byte_memory = true; }
        wasm_value(operand(node, 0));
        if memory_store(node.op) { wasm_value(operand(node, 1)); }
        let load_ty = if result >= 0 { values[result].ty } else { 0 };
        w(match node.op {
            Load8 => 0x2d, Load16 => 0x2f,
            Load32 => if load_ty == Float32 { 0x2a } else { 0x28 },
            Load64 => if load_ty == Float64 { 0x2b } else { 0x29 },
            Store8 => 0x3a, Store16 => 0x3b, Store32 => 0x36, _ => 0x37
        });
        invariant(wasm_encode::memarg32(wasm_body, node.b, node.a, 0));
    } else if node.op == ByteAddress {
        wasm_value(operand(node, 0));
        wasm_value(operand(node, 1));
        w(0x6a);
    } else if node.op == CheckBounds {
        wasm_value(operand(node, 0));
        wasm_value(operand(node, 1));
        w(0x4f); // i32.ge_u
        wasm_trap_if(3);
    } else if node.op == IsNull {
        wasm_value(operand(node, 0));
        w(0x45);
    } else if node.op == CheckNonZero || node.op == CheckNull || node.op == CheckTrue {
        let value = operand(node, 0);
        wasm_value(value);
        w(if wide_scalar(values[value].ty) { 0x50 } else { 0x45 });
        wasm_trap_if(if node.op == CheckNull { 2 } else if node.op == CheckTrue { 4 } else { 0 });
    } else if node.op == CheckDivisionOverflow {
        let left = operand(node, 0);
        let ty = values[left].ty;
        let wide = wide_scalar(ty);
        wasm_value(left);
        w_scalar_constant(ty, if wide { 9223372036854775808 } else { 2147483648 as u64 });
        w(if wide { 0x51 } else { 0x46 });
        wasm_value(operand(node, 1));
        w_scalar_constant(ty, if wide { 18446744073709551615 } else { 4294967295 as u64 });
        w(if wide { 0x51 } else { 0x46 });
        w(0x71);
        wasm_trap_if(1);
    }
    else if node.op == Jump {
        // Read all sources before writing any phi slot.
        for index in node.c {
            if !live_edge_argument(node, index) { continue; }
            wasm_value(edge_values[node.b + index]);
        }
        wasm_store_edge(node);
        wasm_jump(node.a, next_block, branch_depth, pc);
    } else if node.op == Branch {
        let join = wasm_diamond_joins[flow_block[index]];
        if join >= 0 { wasm_diamond(node, join, next_block, branch_depth, pc); }
        else if wasm_structured {
            let invert = node.a == next_block;
            wasm_value(operand(node, 0));
            if invert { w(0x45); }
            w(0x0d);
            w_index(wasm_label_depth(if invert { node.b } else { node.a }));
            if !invert { wasm_jump(node.b, next_block, branch_depth, pc); }
        }
        else {
            w_const(wasm_block_numbers[node.a]);
            w_const(wasm_block_numbers[node.b]);
            wasm_value(operand(node, 0));
            w(0x1b);
            local_set(pc);
            w(0x0c);
            w_index(branch_depth);
        }
    } else if node.op == Equal && !float_type(values[operand(node, 0)].ty) &&
              (wasm_literal_zero(operand(node, 0)) || wasm_literal_zero(operand(node, 1))) {
        let left = operand(node, 0);
        wasm_value(if wasm_literal_zero(left) { operand(node, 1) } else { left });
        w(if wide_scalar(values[left].ty) { 0x50 } else { 0x45 });
    } else {
        for index in node.count { wasm_value(operand(node, index)); }
        if node.op == Call {
            let raw = functions[node.a].raw_op;
            if raw != 0 { emit_wasm_raw(raw); }
            else { wasm_call(node.a); }
            if result < 0 && !foreign_void(functions[node.a]) { w(0x1a); }
        } else if node.op == Return { w(0x0f); }
        else if node.op != Rebrand {
            let ty = values[operand(node, 0)].ty;
            if ty == ByteType && (node.op == ShiftLeft || node.op == ShiftRight) { w_const(7); w(0x71); }
            w(w_op(node, ty));
        }
    }
    if result >= 0 {
        if live_values[result] {
            if values[result].ty == ByteType && node.op != BitAnd && node.op != BitOr &&
               node.op != BitXor && node.op != KeepLowBits && node.op != ShiftRightImmediate &&
               (node.op != ShiftRight || node.a != 0) {
                w_const(255); w(0x71);
            }
            if wasm_stackified[result] { wasm_pending_values.push(result); }
            else if wasm_teed[result] {
                invariant(wasm_pending_values.len == 0 && wasm_pending_tee < 0);
                w(0x22); w_index(wasm_value_locals[result]);
                wasm_pending_values.push(result);
                wasm_pending_tee = result;
            } else { local_set(wasm_value_locals[result]); }
        } else { w(0x1a); }
    }
}

fn wasm_locals() {
    let count = wasm_local_types.len;
    var groups = 0;
    var previous: u8 = 0;
    for index in count {
        let ty = wasm_local_types[index];
        if ty != previous { groups++; previous = ty; }
    }
    w_index(groups);
    var start = 0;
    while start < count {
        let ty = wasm_local_types[start];
        var end = start + 1;
        while end < count && wasm_local_types[end] == ty { end++; }
        w_index(end - start);
        w(ty);
        start = end;
    }
}

fn emit_wasm_block(ordinal: i64, branch_depth: i64, pc: i64) {
    let block_id = wasm_blocks[ordinal];
    let item = blocks[block_id];
    let next_block = if ordinal + 1 < wasm_blocks.len { wasm_blocks[ordinal + 1] } else { -1 };
    let debugging = wasm_source_debug();
    for index in item.first..item.end {
        if debugging { wasm_source_at(index, block_id); }
        wasm_instruction(index, branch_depth, pc, next_block);
    }
    invariant(wasm_pending_values.len == 0 && wasm_pending_tee < 0);
}

fn wasm_function(id: i64) {
    let debugging = wasm_source_debug();
    if debugging { wasm_source_begin(id); }
    let calls = wasm_calls.len;
    let routine = abi_signature(functions[id]);
    plan_wasm_cfg();
    let count = wasm_blocks.len;
    var dispatch = false;
    for block_id, ordinal in wasm_blocks {
        let tail = emitted_node(blocks[block_id].end - 1);
        let join = wasm_diamond_joins[block_id];
        if (tail.op == Branch && (join < 0 || wasm_block_numbers[join] != ordinal + 1)) ||
           (tail.op == Jump && wasm_block_numbers[tail.a] != ordinal + 1) {
            dispatch = true;
            break;
        }
    }
    wasm_structured = dispatch && plan_wasm_structure();
    if wasm_structured { dispatch = false; }
    let params = routine.parameter_count + (if is_dynamic(routine.result) { 1 } else { 0 });
    let pc = plan_wasm_locals(params);
    if dispatch { wasm_local_types.push(0x7f); }
    plan_wasm_vector_locals(params);
    if wasm_value_debug() { wasm_source_plan_homes(id, params); }
    wasm_body.resize(0);
    wasm_pending_values.resize(0);
    wasm_pending_tee = -1;
    wasm_locals();
    if dispatch {
        // A structured dispatcher maps arbitrary checked edges to Wasm blocks.
        w(0x03); w(0x40);
        for index in count + 1 { w(0x02); w(0x40); }
        local_get(pc);
        w(0x0e); w_index(count);
        for index in count + 1 { w_index(index); }
    }
    if wasm_structured {
        emit_wasm_scope(0, count - 1, -1);
        invariant(wasm_active_labels.len == 0);
        w(0x00);
    } else {
        for ordinal in count {
            if dispatch { w(0x0b); }
            emit_wasm_block(ordinal, count - ordinal, pc);
        }
    }
    if dispatch {
        w(0x0b); // default
        w(0x00);
        w(0x0b); // loop
        w(0x00);
    }
    w(0x0b);
    while wasm_records.len <= id { wasm_records.push(WasmBodyRecord {}); }
    wasm_records[id] = WasmBodyRecord { start: wasm_unlinked_body.len, size: wasm_body.len,
                                       calls: calls, call_end: wasm_calls.len };
    wasm_unlinked_body.append(wasm_body);
    if debugging { wasm_source_routines[id].end = wasm_source_rows.len; }
}

fn wasm_link_functions() {
    let debugging = wasm_source_debug();
    if debugging { wasm_source_header(); }
    for signature, id in functions {
        if signature.kind < Private || !retained_routines[id] { continue; }
        let body = wasm_records[id];
        invariant(body.size > 0);
        let bytes = wasm_unlinked_body[body.start..(body.start + body.size)];
        var from = 0;
        wasm_body.resize(0);
        for index in body.calls..body.call_end {
            let site = wasm_calls[index];
            wasm_body.append(bytes[from..site.offset]);
            w_index(wasm_map[site.routine]);
            from = site.offset + 1;
        }
        wasm_body.append(bytes[from..]);
        invariant(wasm_encode::body(wasm_code, wasm_body));
        if debugging { wasm_source_function(id, body); }
    }
    wasm_unlinked_body.resize(0);
    wasm_calls.resize(0);
}

fn wasm_module() {
    wasm_link_functions();
    var imports = 0;
    var definitions = 0;
    let arena = uses_recursive_arena();
    let visible_memories = if freestanding { 2 } else { roots.len + (if arena { 2 } else { 1 }) };
    let memory_count = visible_memories + (if wasm_byte_memory { 1 } else { 0 });
    var exports = visible_memories;
    for routine, id in functions {
        if !retained_routines[id] { continue; }
        if routine.kind < Private { imports++; }
        else { definitions++; }
        if exposed(routine) { exports++; }
    }
    uleb(wasm_imports, imports);
    uleb(wasm_functions, definitions);
    uleb(wasm_memories, memory_count);
    uleb(wasm_exports, exports);
    var signatures = dictionary<u64, i64> {};
    var type_count = 0;
    for signature, id in functions {
        if !retained_routines[id] { continue; }
        let routine = abi_signature(signature);
        let parameters = routine.parameter_count + (if is_dynamic(routine.result) { 1 } else { 0 });
        var parameter_types: u8[6] = [0x7f; 6];
        for param in routine.parameter_count { parameter_types[param] = wasm_type(routine.parameter_types[param]); }
        let result = if foreign_void(routine) { 0 as u8 } else { wasm_type(routine.result) };
        var key = (result as u64) << 48;
        for param in parameters { key |= (parameter_types[param] as u64) << (param * 8); }
        let existing = signatures.get(key);
        var type_index = 0;
        if existing { type_index = existing; }
        else {
            type_index = type_count;
            signatures.insert(key, type_index);
            type_count++;
            let results = [result];
            let count = if result == 0 { 0 } else { 1 };
            invariant(wasm_encode::function_type(wasm_types, parameter_types[..parameters], results[..count]));
        }
        if routine.kind < Private {
            if routine.kind == Runtime {
                invariant(wasm_encode::function_import(wasm_imports, "rt", routine.runtime_name, type_index));
            } else {
                let binding = routine.import_module;
                let module_name = if binding.len == 0 { "host" }
                    else if binding == "std:wasi" { "wasi_snapshot_preview1" }
                    else if binding == "std:facet" { "facet" }
                    else { binding };
                let field_name = if routine.import_module.len != 0 { routine.import_field } else { spelling(routine.name) };
                invariant(wasm_encode::function_import(wasm_imports, module_name, field_name, type_index));
            }
        } else {
            invariant(wasm_encode::function_definition(wasm_functions, type_index));
            if exposed(routine) {
                invariant(wasm_encode::export_entry(wasm_exports, spelling(routine.name), 0, wasm_map[id]));
            }
        }
    }
    for root, id in roots {
        let pages = (root.capacity * layouts[root.layout].size + 65535) / 65536;
        invariant(wasm_encode::memory32(wasm_memories, 0, pages));
        invariant(wasm_encode::export_entry(wasm_exports, spelling(root.name), 2, id));
    }
    if freestanding {
        invariant(wasm_encode::memory32(wasm_memories, 1));
        invariant(wasm_encode::memory32(wasm_memories, 1));
        invariant(wasm_encode::export_entry(wasm_exports, "memory", 2, 0));
        invariant(wasm_encode::export_entry(wasm_exports, "$application", 2, 1));
    } else {
        invariant(wasm_encode::memory32(wasm_memories, 1, 1));
        invariant(wasm_encode::export_entry(wasm_exports, "$scratch", 2, roots.len));
    }
    if wasm_byte_memory {
        let pages = (literal_data.len + 4 + 65535) / 65536;
        invariant(wasm_encode::memory32(wasm_memories, pages, pages));
    }
    if arena {
        invariant(wasm_encode::memory32(wasm_memories, 4, 4));
        invariant(wasm_encode::export_entry(wasm_exports, "$arena", 2, roots.len + (if wasm_byte_memory { 2 } else { 1 })));
    }
    var code_count: u8[..5] = [];
    invariant(fits_unsigned(definitions, 32) && uleb(code_count, definitions));
    var module = wasm_encode::Module {};
    invariant(wasm_encode::start(module, artifact));
    var type_header: u8[..5] = [];
    invariant(uleb(type_header, type_count));
    invariant(wasm_encode::section(module, artifact, wasm_encode::Type, type_header, wasm_types));
    invariant(wasm_encode::section(module, artifact, wasm_encode::Import, wasm_imports));
    invariant(wasm_encode::section(module, artifact, wasm_encode::Function, wasm_functions));
    invariant(wasm_encode::section(module, artifact, wasm_encode::Memory, wasm_memories));
    invariant(wasm_encode::section(module, artifact, wasm_encode::Export, wasm_exports));
    invariant(wasm_encode::section(module, artifact, wasm_encode::Code, code_count, wasm_code));
    if wasm_byte_memory && literal_data.len != 0 {
        wasm_data.push(1);
        invariant(wasm_encode::data_segment32(wasm_data, literal_data, roots.len + 1, 4));
        invariant(wasm_encode::section(module, artifact, wasm_encode::Data, wasm_data));
    }
    if wasm_source_debug() {
        invariant(wasm_encode::section(module, artifact, wasm_encode::Custom, wasm_source_payload));
    }
}
