struct WasmUse { first: i64 = -1, last: i64 = -1, count: u8 = 0, cross_block: bool = false, released: bool = false }
var wasm_uses: WasmUse[>..<] = [];
var wasm_stackified: bool[>..<] = [];
var wasm_teed: bool[>..<] = [];
var wasm_free_next: i64[>..<] = [];
var wasm_pending_values: i64[..4] = [];
var wasm_pending_tee = -1;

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
    if wasm_value_region(values[value].block_id) != wasm_value_region(block_id) { wasm_uses[value].cross_block = true; }
    if wasm_uses[value].first < 0 || index < wasm_uses[value].first { wasm_uses[value].first = index; }
    wasm_uses[value].last = max(wasm_uses[value].last, index);
    if wasm_uses[value].count < 2 { wasm_uses[value].count++; }
}

fn wasm_value_region(block_id: i64) -> i64 {
    let owner = wasm_speculative_owner[block_id];
    return if owner >= 0 { owner } else { block_id };
}

fn wasm_select_boundary(block_id: i64, index: i64, node: InstructionNode) -> i64 {
    if node.op == Branch && wasm_speculative_owner[node.a] == block_id { return blocks[node.b].end - 1; }
    let owner = wasm_speculative_owner[block_id];
    if node.op == Jump && owner >= 0 {
        let branch = emitted_node(blocks[owner].end - 1);
        return blocks[branch.b].end - 1;
    }
    return index;
}

fn stack_first_operand(node: InstructionNode) -> bool {
    let op = node.op;
    return node.count > 0 &&
           (op == Return || op == Call || op == Rebrand || op == Divide || op == Remainder ||
            (cse_operation(op) && op != Negate && !(values[operand(node, 0)].ty == ByteType &&
              (op == ShiftLeft || op == ShiftRight))));
}

fn stackable_integer_binary(node: InstructionNode) -> bool {
    if node.op == ShiftLeft || node.op == ShiftRight {
        return values[operand(node, 0)].ty != ByteType;
    }
    if (node.op < Add || node.op > Multiply) && node.op != BitAnd && node.op != BitOr && node.op != BitXor {
        return false;
    }
    return integer_type(values[operand(node, 0)].ty);
}

fn direct_stack_gap(first: i64, last: i64) -> bool {
    if first >= last || last - first > 4 { return false; }
    for row in (first + 1)..last {
        let node = emitted_node(row);
        if node.op != Removed && node.op != Constant &&
           (node.op != Parameter || !wasm_direct(instruction_info[row].result)) { return false; }
    }
    return true;
}

fn stackifies_for(value: i64, block_id: i64, consumer: i64) -> bool {
    let usage = wasm_uses[value];
    let row = values[value].definition;
    return row >= 0 && values[value].block_id == block_id && usage.count == 1 && usage.last == consumer &&
           stackable_integer_binary(emitted_node(row));
}

fn stackify_nested_right(value: i64, block_id: i64, consumer: i64) {
    let root = emitted_node(consumer);
    if !stackable_integer_binary(root) { return; }
    let right = canonical_value(operand(root, 1));
    if !stackifies_for(right, block_id, consumer) { return; }
    let branch = values[right].definition;
    let subtree = emitted_node(branch);
    let left_child = canonical_value(operand(subtree, 0));
    let right_child = canonical_value(operand(subtree, 1));
    if !stackifies_for(left_child, block_id, branch) || !stackifies_for(right_child, block_id, branch) { return; }
    let left_row = values[left_child].definition;
    let right_row = values[right_child].definition;
    if !direct_stack_gap(values[value].definition, left_row) || !direct_stack_gap(left_row, right_row) ||
       !direct_stack_gap(right_row, branch) || !direct_stack_gap(branch, consumer) { return; }
    wasm_stackified[left_child] = true;
    wasm_stackified[right_child] = true;
    wasm_stackified[right] = true;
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
    wasm_teed.resize(0);
    wasm_teed.resize(values.len, false);
    let debug_homes = wasm_value_debug();
    if debug_homes { wasm_source_note_uses(); }
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        for index in item.first..item.end {
            let node = emitted_node(index);
            let boundary = wasm_select_boundary(block_id, index, node);
            for input in node.count { note_wasm_use(operand(node, input), block_id, boundary); }
            if node.op == Jump {
                for slot in node.c {
                    if live_edge_argument(node, slot) { note_wasm_use(edge_values[node.b + slot], block_id, boundary); }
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
        var pending_until = -1;
        for index in item.first..item.end {
            let node = emitted_node(index);
            if node.op == Removed { continue; }
            if pending >= 0 && pending_until == index { pending = -1; }
            for input in node.count { free_wasm_local(operand(node, input), index, params, free); }
            if node.op == Jump {
                for slot in node.c {
                    if live_edge_argument(node, slot) { free_wasm_local(edge_values[node.b + slot], index, params, free); }
                }
                let owner = wasm_speculative_owner[block_id];
                if owner >= 0 {
                    let branch = emitted_node(blocks[owner].end - 1);
                    if block_id == branch.b {
                        let left = emitted_node(blocks[branch.a].end - 1);
                        if live_edge_argument(left, 0) { free_wasm_local(edge_values[left.b], index, params, free); }
                        free_wasm_local(operand(branch, 0), index, params, free);
                    }
                }
            }
            let value = instruction_info[index].result;
            if value < 0 || !live_values[value] || wasm_direct(value) || wasm_uses[value].cross_block { continue; }
            if wasm_stackified[value] { continue; }
            let use = wasm_uses[value];
            if !debug_homes && pending < 0 && use.count == 1 && use.last > index && can_discard(node) && !immutable_byte_read(node) {
                let consumer = emitted_node(use.last);
                if stack_first_operand(consumer) && canonical_value(operand(consumer, 0)) == value {
                    wasm_stackified[value] = true;
                    pending = value;
                    pending_until = use.last;
                    if stackable_integer_binary(node) { stackify_nested_right(value, block_id, use.last); }
                    continue;
                }
            }
            if pending >= 0 && wasm_stackified[pending] && use.count == 1 && use.last == pending_until &&
               stackable_integer_binary(node) && direct_stack_gap(values[pending].definition, index) &&
               direct_stack_gap(index, use.last) {
                let consumer = emitted_node(use.last);
                if stackable_integer_binary(consumer) && canonical_value(operand(consumer, 1)) == value {
                    wasm_stackified[value] = true;
                    continue;
                }
            }
            if !debug_homes && pending < 0 && use.count == 2 && use.first < use.last && direct_stack_gap(index, use.first) &&
               stackable_integer_binary(node) {
                let consumer = emitted_node(use.first);
                if stackable_integer_binary(consumer) && canonical_value(operand(consumer, 0)) == value {
                    wasm_teed[value] = true;
                    pending = value;
                    pending_until = use.first;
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
