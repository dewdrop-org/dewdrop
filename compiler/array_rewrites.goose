let ArrayLengthRead = 1;
let ArrayElementRead = 2;
let ArrayElementWrite = 3;
let ArrayGrow = 4;
let ArrayExpose = 5;
let ArrayAllocate = 6;
let ArrayReferenceRead = 7;
let ArrayReferenceWrite = 8;

var array_rewrites: i32[>..<] = [];

fn array_action(node: InstructionNode) -> i64 {
    if node.op != Call { return 0; }
    let callee = node.a;
    if callee == rt_array { return ArrayAllocate; }
    if callee == rt_borrow_array || callee == rt_open_array || callee == rt_array_ref { return ArrayExpose; }
    if callee == rt_ref_get || callee == rt_ref_get64 { return ArrayReferenceRead; }
    if callee == rt_ref_set || callee == rt_ref_set64 { return ArrayReferenceWrite; }
    if node.count < 1 || node.count > 3 { return 0; }
    let ty = values[operand(node, 0)].ty;
    let element = receiver_element(ty);
    if element == 0 { return 0; }
    let view = borrowed_array(ty);
    if node.count == 1 && node.a == array_length(element, view) { return ArrayLengthRead; }
    if node.count == 2 && node.a == array_get(element, view) { return ArrayElementRead; }
    if node.count == 3 && node.a == array_set(element, view) { return ArrayElementWrite; }
    if node.count == 2 && (callee == rt_push || callee == rt_push64 ||
                          callee == rt_view_push || callee == rt_view_push64) { return ArrayGrow; }
    return 0;
}

fn fresh_array_origin(value: i64) -> i64 {
    var owner = canonical_value(value);
    for step in 4 {
        let row = values[owner].definition;
        if row < 0 { break; }
        let node = optimized_tape[row];
        let action = array_action(node);
        if action == ArrayAllocate { return owner; }
        if action != ArrayExpose { break; }
        owner = canonical_value(operand(node, 0));
    }
    return -1;
}

fn array_effect_barrier(node: InstructionNode, action: i64, witness: i64, length: bool) -> bool {
    if node.op != Call { return node.op == SlotStore || memory_store(node.op); }
    if total_leaf(node.a) { return false; }
    if action == 0 { return true; }
    if action != ArrayElementWrite && action != ArrayGrow && action != ArrayReferenceWrite { return false; }
    if length && action == ArrayReferenceWrite { return false; }
    let changed = canonical_value(operand(node, 0));
    let tracked = canonical_value(operand(optimized_tape[witness], 0));
    if changed == tracked { return true; }
    let changed_origin = fresh_array_origin(changed);
    let tracked_origin = fresh_array_origin(tracked);
    return changed_origin < 0 || tracked_origin < 0 || changed_origin == tracked_origin;
}

fn array_source(index: i64, prior: i64, action: i64) -> i64 {
    if prior < 0 { return -1; }
    let node = optimized_tape[index];
    let earlier = optimized_tape[prior];
    if canonical_value(operand(node, 0)) != canonical_value(operand(earlier, 0)) { return -1; }
    if action == ArrayLengthRead && node.a == earlier.a { return instruction_info[prior].result; }
    if action == ArrayElementRead && canonical_value(operand(node, 1)) == canonical_value(operand(earlier, 1)) {
        let value = operand(earlier, 2);
        if values[value].ty == values[instruction_info[index].result].ty { return value; }
    }
    return -1;
}

fn plan_array_rewrites() {
    array_rewrites.resize(0);
    if debug_optimization() { return; }
    for block_id in lowered_blocks {
        let body = blocks[block_id];
        var lengths = [-1; 2];
        var stores = [-1; 2];
        for index in body.first..body.end {
            let node = optimized_tape[index];
            let action = array_action(node);
            if action == ArrayLengthRead || action == ArrayElementRead {
                let candidates = if action == ArrayLengthRead { lengths } else { stores };
                var witness = candidates[0];
                var source = array_source(index, witness, action);
                if source < 0 {
                    witness = candidates[1];
                    source = array_source(index, witness, action);
                }
                if source >= 0 {
                    if array_rewrites.len == 0 { array_rewrites.resize(tape.len, -1); }
                    array_rewrites[index] = witness as i32;
                    value_aliases[instruction_info[index].result] = canonical_value(source) as i32;
                } else if action == ArrayLengthRead {
                    lengths[1] = if lengths[0] >= 0 { lengths[0] } else { lengths[1] };
                    lengths[0] = index;
                }
            } else {
                for slot in 2 {
                    if lengths[slot] >= 0 && array_effect_barrier(node, action, lengths[slot], true) { lengths[slot] = -1; }
                    if stores[slot] >= 0 && array_effect_barrier(node, action, stores[slot], false) { stores[slot] = -1; }
                }
                if action == ArrayElementWrite {
                    stores[1] = if stores[0] >= 0 { stores[0] } else { stores[1] };
                    stores[0] = index;
                }
            }
        }
    }
}

fn rewritten_array_read(index: i64) -> bool {
    return array_rewrites.len != 0 && array_rewrites[index] >= 0;
}

fn verify_array_rewrite(index: i64, block_id: i64) {
    let prior = array_rewrites[index];
    invariant(prior >= blocks[block_id].first && prior < index && !dead_nodes[prior]);
    let action = array_action(optimized_tape[index]);
    let proof = array_action(optimized_tape[prior]);
    invariant((action == ArrayLengthRead && proof == ArrayLengthRead) ||
              (action == ArrayElementRead && proof == ArrayElementWrite));
    let source = array_source(index, prior, action);
    invariant(source >= 0 && canonical_value(source) == canonical_value(instruction_info[index].result));
    for row in (prior + 1)..index {
        let node = optimized_tape[row];
        let effect = array_action(node);
        invariant(!array_effect_barrier(node, effect, prior, action == ArrayLengthRead));
    }
}
