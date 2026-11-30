struct WasmUse { last: i64 = -1, count: u8 = 0, cross_block: bool = false, released: bool = false }
var wasm_uses: WasmUse[>..<] = [];
var wasm_stackified: bool[>..<] = [];
var wasm_free_next: i64[>..<] = [];
var wasm_pending_value = -1;

fn wasm_direct(value: i64) -> bool {
    if immediate_value(value) { return true; }
    let definition = values[value].definition;
    if definition < 0 { return false; }
    let op = optimized_tape[definition].op;
    return op == Constant || (op == Parameter && values[value].ty != ByteType);
}

fn note_wasm_use(input: i64, block_id: i64, index: i64) {
    let value = canonical_value(input);
    if wasm_direct(value) { return; }
    if values[value].block_id != block_id { wasm_uses[value].cross_block = true; }
    wasm_uses[value].last = max(wasm_uses[value].last, index);
    if wasm_uses[value].count < 2 { wasm_uses[value].count++; }
}

fn stack_first_operand(node: InstructionNode) -> bool {
    let op = node.op;
    return node.count > 0 &&
           (op == Return || op == Call || op == Rebrand || op == Divide || op == Remainder ||
            (cse_operation(op) && op != Negate && !(values[operand(node, 0)].ty == ByteType &&
              (op == ShiftLeft || op == ShiftRight))));
}

fn add_wasm_local(ty: u8) -> i64 {
    let slot = wasm_local_types.len;
    wasm_local_types.push(ty);
    wasm_free_next.push(-1);
    return slot;
}

fn free_wasm_local(input: i64, index: i64, params: i64, free: i64[5]&) {
    let value = canonical_value(input);
    let usage = wasm_uses[value];
    let slot = wasm_value_locals[value] - params;
    if slot < 0 || usage.cross_block || usage.released || usage.last != index || values[value].definition < 0 { return; }
    let group = 0x7f - wasm_type(values[value].ty);
    wasm_free_next[slot] = free[group];
    free[group] = slot;
    wasm_uses[value].released = true;
}

fn plan_wasm_locals(params: i64) -> i64 {
    wasm_value_locals.resize(0);
    wasm_value_locals.resize(values.len, -1);
    wasm_local_types.resize(0);
    wasm_free_next.resize(0);
    wasm_uses.resize(0);
    wasm_uses.resize(values.len, WasmUse {});
    wasm_stackified.resize(0);
    wasm_stackified.resize(values.len, false);
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        for index in item.first..item.end {
            let node = emitted_node(index);
            for input in node.count { note_wasm_use(operand(node, input), block_id, index); }
            if node.op == Jump {
                for slot in node.c {
                    if live_edge_argument(node, slot) { note_wasm_use(edge_values[node.b + slot], block_id, index); }
                }
            }
        }
    }
    for value, index in values {
        if live_values[index] && !wasm_direct(index) && (value.definition < 0 || wasm_uses[index].cross_block) {
            wasm_value_locals[index] = params + add_wasm_local(wasm_type(value.ty));
        }
    }
    var free = [-1; 5];
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        var pending = -1;
        for index in item.first..item.end {
            let node = emitted_node(index);
            if node.op == Removed { continue; }
            if pending >= 0 && wasm_uses[pending].last == index { pending = -1; }
            for input in node.count { free_wasm_local(operand(node, input), index, params, free); }
            if node.op == Jump {
                for slot in node.c {
                    if live_edge_argument(node, slot) { free_wasm_local(edge_values[node.b + slot], index, params, free); }
                }
            }
            let value = instruction_info[index].result;
            if value < 0 || !live_values[value] || wasm_direct(value) || wasm_uses[value].cross_block { continue; }
            let use = wasm_uses[value];
            if pending < 0 && use.count == 1 && use.last > index && can_discard(node) {
                let consumer = emitted_node(use.last);
                if stack_first_operand(consumer) && canonical_value(operand(consumer, 0)) == value {
                    wasm_stackified[value] = true;
                    pending = value;
                    continue;
                }
            }
            let ty = wasm_type(values[value].ty);
            let group = 0x7f - ty;
            var slot = free[group];
            if slot >= 0 { free[group] = wasm_free_next[slot]; }
            else { slot = add_wasm_local(ty); }
            wasm_value_locals[value] = params + slot;
        }
        invariant(pending < 0);
    }
    return params + wasm_local_types.len;
}
