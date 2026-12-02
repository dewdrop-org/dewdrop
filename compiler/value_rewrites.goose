// Aliases preserve the checked value IDs and are resolved only in the
// lowering view. Every alias has the same type and dominates the old value.
var value_aliases: i32[>..<] = [];

struct ExpressionKey { op: u8, mode: u32, ty: i64, left: i64, right: i64 }

fn hash(key: ExpressionKey) -> u64 {
    return hash_combine(hash_combine(hash(key.op as i64), hash(key.mode as i64)),
                        hash_combine(hash(key.ty), hash_combine(hash(key.left), hash(key.right))));
}

fn canonical_value(value: i64) -> i64 {
    var root = value;
    while value_aliases[root] >= 0 { root = value_aliases[root]; }
    var current_value = value;
    while value_aliases[current_value] >= 0 && value_aliases[current_value] != root {
        let next = value_aliases[current_value];
        value_aliases[current_value] = root as i32;
        current_value = next;
    }
    return root;
}

fn immediate_value(value: i64) -> bool {
    if flow_facts[value].kind != FlowConstant { return false; }
    let index = values[value].definition;
    // Keep an effectful call in the tape while substituting its exact result.
    return index < 0 || optimized_tape[index].op == Call;
}

fn cse_operation(op: i64) -> bool {
    return (op >= Add && op <= GreaterEqual) || op == BitAnd || op == BitOr || op == BitXor ||
           op == ShiftLeft || op == ShiftRight || op == Negate || op == ShiftRightImmediate || op == KeepLowBits;
}

fn commutative_operation(op: i64) -> bool {
    return op == Add || op == Multiply || op == Equal || op == NotEqual || op == BitAnd || op == BitOr || op == BitXor;
}

fn reuse_expression(expressions: dictionary<ExpressionKey, i64>&, added: ExpressionKey[>..<]&,
                    result: i64, key: ExpressionKey) {
    let available = expressions.get(key);
    if available { value_aliases[result] = available as i32; }
    else { expressions.insert(key, result); added.push(key); }
}

fn dominates(origin: i64, target: i64) -> bool {
    return dom_bit(dominator_words[..], dominator_stride, target, origin);
}

fn immutable_byte_read(node: InstructionNode) -> bool {
    if node.op != Load8 && node.op != Load32 { return false; }
    if node.count != 1 || node.b != roots.len + 1 { return false; }
    let ty = values[operand(node, 0)].ty;
    return (node.op == Load32 && node.a == 0 && byte_sequence(ty)) ||
           (node.op == Load8 && node.a == 4 && ty == ByteAddressType);
}

fn redundant_byte_read(node: InstructionNode, index: i64) -> bool {
    return immutable_byte_read(node) && value_aliases[instruction_info[index].result] >= 0;
}

fn verify_byte_read_alias(node: InstructionNode, index: i64, block_id: i64) {
    let representative = canonical_value(instruction_info[index].result);
    let earlier = values[representative].definition;
    invariant(earlier >= 0);
    let read = optimized_tape[earlier];
    invariant(immutable_byte_read(read) && read.op == node.op);
    invariant(canonical_value(operand(read, 0)) == canonical_value(operand(node, 0)));
    verify_use(representative, block_id, index);
}

fn lowered_definition(value: i64) -> InstructionNode {
    let index = values[canonical_value(value)].definition;
    return if index >= 0 { optimized_tape[index] } else { removed_node() };
}

fn word_alias(node: InstructionNode) -> i64 {
    let left = lowered_definition(operand(node, 0));
    if node.op != Join64 {
        if left.op != Join64 { return -1; }
        return canonical_value(operand(left, if node.op == ExtractLow32 { 0 } else { 1 }));
    }
    if left.op != ExtractLow32 { return -1; }
    let right = lowered_definition(operand(node, 1));
    if right.op != ExtractHigh32 { return -1; }
    let original = canonical_value(operand(left, 0));
    return if original == canonical_value(operand(right, 0)) { original } else { -1 };
}

fn plan_dominating_aliases() {
    let n = blocks.len;
    var first_child: i64[>..<] = [];
    first_child.resize(n, -1);
    var next_sibling: i64[>..<] = [];
    next_sibling.resize(n, -1);
    for block_id in lowered_blocks {
        if block_id == 0 { continue; }
        var parent = 0;
        let row_base = block_id * dominator_stride;
        for word in dominator_stride {
            var ancestors = dominator_words[row_base + word];
            while ancestors != 0 {
                let candidate = word * 64 + ctz(ancestors);
                ancestors &= ancestors - 1;
                if candidate != block_id && block_numbers[candidate] >= 0 && dominates(parent, candidate) {
                    parent = candidate;
                }
            }
        }
        next_sibling[block_id] = first_child[parent];
        first_child[parent] = block_id;
    }
    var expressions = dictionary<ExpressionKey, i64> {};
    var added: ExpressionKey[>..<] = [];
    var starts: i64[>..<] = [];
    starts.resize(n, 0);
    var pending: i64[>..<] = [0];
    while pending.len > 0 {
        let event = pending[pending.len - 1];
        pending.pop();
        if event < 0 {
            let start = starts[-1 - event];
            for index in start..added.len { expressions.remove(added[index]); }
            added.resize(start);
            continue;
        }
        let block_id = event;
        starts[block_id] = added.len;
        pending.push(-1 - block_id);
        var child = first_child[block_id];
        while child >= 0 { pending.push(child); child = next_sibling[child]; }
        let item = blocks[block_id];
        for index in item.first..item.end {
            let node = optimized_tape[index];
            let result = instruction_info[index].result;
            if result < 0 { continue; }
            if node.op == Constant {
                reuse_expression(expressions, added, result, ExpressionKey {
                    op: node.op, mode: node.a, ty: values[result].ty, left: node.b, right: -1
                });
            } else if node.op == Rebrand || node.op == VectorReinterpret {
                let input = canonical_value(operand(node, 0));
                if same_value_storage(values[input].ty, values[result].ty) { value_aliases[result] = input as i32; }
            } else if node.op == ExtractLow32 || node.op == ExtractHigh32 || node.op == Join64 {
                let input = word_alias(node);
                if input >= 0 && values[input].ty == values[result].ty { value_aliases[result] = input as i32; }
            } else if node.op == ByteAddress || immutable_byte_read(node) {
                reuse_expression(expressions, added, result, ExpressionKey {
                    op: node.op, mode: node.a, ty: values[result].ty,
                    left: canonical_value(operand(node, 0)),
                    right: if node.op == ByteAddress { canonical_value(operand(node, 1)) } else { -1 }
                });
            } else if node.op == Call && node.count <= 2 && total_leaf(node.a) {
                reuse_expression(expressions, added, result, ExpressionKey {
                    op: Call, mode: node.a, ty: values[result].ty,
                    left: if node.count > 0 { canonical_value(operand(node, 0)) } else { -1 },
                    right: if node.count > 1 { canonical_value(operand(node, 1)) } else { -1 }
                });
            } else if cse_operation(node.op) && integer_type(values[operand(node, 0)].ty) {
                var left = canonical_value(operand(node, 0));
                var right = if node.count == 2 { canonical_value(operand(node, 1)) } else { -1 };
                if commutative_operation(node.op) && left > right {
                    let swap = left;
                    left = right;
                    right = swap;
                }
                reuse_expression(expressions, added, result, ExpressionKey {
                    op: node.op, mode: node.a, ty: values[result].ty, left: left, right: right
                });
            }
        }
    }
}

fn common_phi_input(value: i64, slot: i64, block_id: i64) -> i64 {
    var representative = -1;
    var edge = lowered_incoming[block_id];
    while edge >= 0 {
        let predecessor = lowered_predecessors[edge];
        let jump = optimized_tape[blocks[predecessor.block_id].end - 1];
        invariant(jump.op == Jump && slot < jump.c);
        let input = canonical_value(edge_values[jump.b + slot]);
        edge = predecessor.next;
        if input == value { continue; }
        if representative >= 0 && representative != input { return -1; }
        representative = input;
    }
    if representative >= 0 {
        let origin = values[representative].block_id;
        invariant(same_value_storage(values[representative].ty, values[value].ty));
        if origin != block_id && dominates(origin, block_id) {
            return representative;
        }
    }
    return -1;
}

fn plan_value_rewrites() {
    value_aliases.resize(0);
    value_aliases.resize(values.len, -1);
    if debug_optimization() { return; }
    plan_dominating_aliases();
    var changed = true;
    while changed {
        changed = false;
        for block_id in lowered_blocks {
            let item = blocks[block_id];
            for slot in item.phi_count {
                let value = phi_values[item.phi_first + slot];
                if value_aliases[value] >= 0 || immediate_value(value) { continue; }
                let input = common_phi_input(value, slot, block_id);
                if input >= 0 {
                    value_aliases[value] = input as i32;
                    changed = true;
                }
            }
        }
    }
}

fn alias_foldable(node: InstructionNode) -> bool {
    let op = node.op;
    return node.count == 2 &&
           ((op >= Add && op <= GreaterEqual) || op == BitAnd || op == BitOr || op == BitXor ||
            op == ShiftLeft || op == ShiftRight) &&
           integer_type(values[operand(node, 0)].ty);
}

fn fold_alias_user(node: InstructionNode) -> InstructionNode {
    if !alias_foldable(node) { return node; }
    let left = canonical_value(operand(node, 0));
    let right = canonical_value(operand(node, 1));
    let op = node.op;
    if left == right {
        if op == BitXor || op == Subtract || op == NotEqual || op == Less || op == Greater {
            return constant_node(0);
        }
        if op == Equal || op == LessEqual || op == GreaterEqual { return constant_node(1); }
    }
    let a = lowered_definition(left);
    if a.op != Constant { return node; }
    let b = lowered_definition(right);
    if b.op != Constant { return node; }
    let ty = values[operand(node, 0)].ty;
    let bits, exact = fold_integer(op, ty, node.a == 1, constant_bits(a), constant_bits(b));
    invariant(exact);
    return constant_node(bits);
}

fn plan_alias_user_folds() {
    // The original executable-edge analysis has finished. Reuse its
    // worklist storage, with use lists keyed by the final alias roots.
    flow_users.resize(0);
    flow_users.resize(values.len, -1);
    flow_uses.resize(0);
    flow_queue.resize(0);
    for node, index in optimized_tape {
        if !alias_foldable(node) || block_numbers[flow_block[index]] < 0 { continue; }
        let left = operand(node, 0);
        let right = operand(node, 1);
        let a = canonical_value(left);
        let b = canonical_value(right);
        add_flow_use(a, index);
        if b != a { add_flow_use(b, index); }
        if a != left || b != right { flow_queue.push(index as i32); }
    }
    var head = 0;
    // Each producer becomes a constant at most once, so each use edge
    // can enqueue its instruction at most once after the initial seeds.
    while head < flow_queue.len {
        let index = flow_queue[head];
        head++;
        let node = optimized_tape[index];
        let folded = fold_alias_user(node);
        if folded == node { continue; }
        optimized_tape[index] = folded;
        var use = flow_users[instruction_info[index].result];
        while use >= 0 {
            let user = flow_uses[use];
            flow_queue.push(user.action);
            use = user.next;
        }
    }
}
