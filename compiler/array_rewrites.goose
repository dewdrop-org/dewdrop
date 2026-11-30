let ArrayLengthRead = 1;
let ArrayElementRead = 2;
let ArrayElementWrite = 3;

var array_rewrites: i32[>..<] = [];

fn array_action(node: InstructionNode) -> i64 {
    if node.op != Call || node.count < 1 || node.count > 3 { return 0; }
    let ty = values[operand(node, 0)].ty;
    let element = receiver_element(ty);
    if element == 0 { return 0; }
    let view = borrowed_array(ty);
    if node.count == 1 && node.a == array_length(element, view) { return ArrayLengthRead; }
    if node.count == 2 && node.a == array_get(element, view) { return ArrayElementRead; }
    if node.count == 3 && node.a == array_set(element, view) { return ArrayElementWrite; }
    return 0;
}

fn array_effect_barrier(node: InstructionNode) -> bool {
    return node.op == Call || node.op == SlotStore || memory_store(node.op);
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
    for block_id in lowered_blocks {
        let body = blocks[block_id];
        var length = -1;
        var store = -1;
        for index in body.first..body.end {
            let node = optimized_tape[index];
            let action = array_action(node);
            if action == ArrayLengthRead || action == ArrayElementRead {
                let witness = if action == ArrayLengthRead { length } else { store };
                let source = array_source(index, witness, action);
                if source >= 0 {
                    if array_rewrites.len == 0 { array_rewrites.resize(tape.len, -1); }
                    array_rewrites[index] = witness as i32;
                    value_aliases[instruction_info[index].result] = canonical_value(source) as i32;
                } else if action == ArrayLengthRead { length = index; }
            } else if array_effect_barrier(node) {
                length = -1;
                store = if action == ArrayElementWrite { index } else { -1 };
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
        invariant(!array_effect_barrier(node) || effect == ArrayLengthRead || effect == ArrayElementRead);
    }
}
