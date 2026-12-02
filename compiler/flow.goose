// Sparse conditional propagation over the checked tape. A fact describes
// every value that can arrive along the executable edges seen so far.
let FlowBottom = 0;
let FlowConstant = 1;
let FlowLiteral = 2;
let FlowNonNull = 3;
let FlowVarying = 4;

struct FlowFact { kind: u8 = 0, bits: u64 = 0 }
struct FlowUse { action: i32, next: i32 }

var flow_facts: FlowFact[>..<] = [];
var flow_users: i32[>..<] = [];
var flow_uses: FlowUse[>..<] = [];
var flow_queue: i32[>..<] = [];
var flow_block: i32[>..<] = [];
var executable_edges: u8[>..<] = [];
var executable_blocks: bool[>..<] = [];
var first_failing_guard: i32[>..<] = [];

fn block_guard_failure(id: i64) -> i64 {
    return if first_failing_guard.len == 0 { -1 } else { first_failing_guard[id] };
}

fn join_flow(left: FlowFact, right: FlowFact) -> FlowFact {
    if left == right || right.kind == FlowBottom { return left; }
    if left.kind == FlowBottom { return right; }
    if (left.kind == FlowLiteral || left.kind == FlowNonNull) &&
       (right.kind == FlowLiteral || right.kind == FlowNonNull) { return FlowFact { kind: FlowNonNull }; }
    return FlowFact { kind: FlowVarying };
}

fn add_flow_use(value: i64, action: i64) {
    flow_uses.push(FlowUse { action: action as i32, next: flow_users[value] });
    flow_users[value] = (flow_uses.len - 1) as i32;
}

fn update_flow(value: i64, fact: FlowFact) {
    let next = join_flow(flow_facts[value], fact);
    if next == flow_facts[value] { return; }
    flow_facts[value] = next;
    var use = flow_users[value];
    while use >= 0 {
        let user = flow_uses[use];
        flow_queue.push(user.action);
        use = user.next;
    }
}

fn activate_block(id: i64) {
    let item = blocks[id];
    if !executable_blocks[id] {
        executable_blocks[id] = true;
        let failure = block_guard_failure(id);
        let limit = if failure < 0 { item.end - 1 } else { failure };
        for index in item.first..limit {
            if instruction_info[index].result >= 0 { flow_queue.push(index as i32); }
        }
        if failure < 0 { flow_queue.push((item.end - 1) as i32); }
    }
    // Every newly executable predecessor can change the join.
    for slot in item.phi_count { flow_queue.push((-1 - phi_values[item.phi_first + slot]) as i32); }
}

fn activate_edge(block_id: i64, target: i64, edge: u8) {
    if executable_edges[block_id] & edge != 0 { return; }
    executable_edges[block_id] |= edge;
    activate_block(target);
}

fn executable_edge(source: i64, target: i64) -> bool {
    let mask = executable_edges[source];
    let tail = tape[blocks[source].end - 1];
    if tail.op == Jump { return mask != 0 && tail.a == target; }
    invariant(tail.op == Branch);
    return (mask & 1 != 0 && tail.a == target) || (mask & 2 != 0 && tail.b == target);
}

fn phi_fact(value: i64) -> FlowFact {
    var fact = FlowFact {};
    var edge = dominators[values[value].block_id].first_predecessor;
    while edge >= 0 {
        let predecessor = predecessors[edge];
        if executable_edges[predecessor.block_id] != 0 {
            let jump = tape[blocks[predecessor.block_id].end - 1];
            invariant(jump.op == Jump);
            fact = join_flow(fact, flow_facts[edge_values[jump.b + phi_positions[value]]]);
        }
        edge = predecessor.next;
    }
    return fact;
}

fn flow_literal(value: i64) -> i64 {
    let fact = flow_facts[value];
    return if fact.kind == FlowLiteral { fact.bits as i64 } else { -1 };
}

fn flow_non_null(value: i64) -> bool {
    let kind = flow_facts[value].kind;
    return kind == FlowLiteral || kind == FlowNonNull;
}

fn transfer_flow(node: InstructionNode) -> FlowFact {
    if node.op == Constant { return FlowFact { kind: FlowConstant, bits: constant_bits(node) }; }
    if node.op == DataAddress { return FlowFact { kind: FlowLiteral, bits: node.a }; }
    if node.op == Rebrand { return flow_facts[operand(node, 0)]; }
    let bits, known = folded_bits(node);
    if known { return FlowFact { kind: FlowConstant, bits: bits }; }
    let simplified = bit_fact_rewrite(integer_peephole(node));
    if simplified.op == Constant { return FlowFact { kind: FlowConstant, bits: constant_bits(simplified) }; }
    if simplified.op == Rebrand { return flow_facts[operand(simplified, 0)]; }
    for input in node.count {
        if flow_facts[operand(node, input)].kind == FlowBottom { return FlowFact {}; }
    }
    return FlowFact { kind: FlowVarying };
}

fn propagate_flow(id: i64, use_module_facts: bool) {
    flow_facts.resize(0);
    flow_facts.resize(values.len, FlowFact {});
    flow_users.resize(0);
    flow_users.resize(values.len, -1);
    flow_uses.resize(0);
    flow_queue.resize(0);
    flow_block.resize(tape.len, -1);
    executable_edges.resize(0);
    executable_edges.resize(blocks.len, 0);
    executable_blocks.resize(0);
    executable_blocks.resize(blocks.len, false);
    first_failing_guard.resize(0);
    for item, id in blocks {
        if item.first < 0 { continue; }
        for index in item.first..item.end {
            let node = tape[index];
            flow_block[index] = id as i32;
            if block_guard_failure(id) >= 0 { continue; }
            if failing_guard_reason(node) >= 0 {
                if first_failing_guard.len == 0 { first_failing_guard.resize(blocks.len, -1); }
                first_failing_guard[id] = index as i32;
                continue;
            }
            if instruction_info[index].result >= 0 || node.op == Branch {
                for input in node.count { add_flow_use(operand(node, input), index); }
            }
            let stored = slot_definition(index);
            if stored >= 0 { add_flow_use(stored, index); }
            if node.op == Load8 {
                let address = definition(operand(node, 0));
                if address.op == ByteAddress {
                    for input in address.count { add_flow_use(operand(address, input), index); }
                }
            }
            if node.op == Jump {
                let target = blocks[node.a];
                for slot in node.c {
                    add_flow_use(edge_values[node.b + slot], -1 - phi_values[target.phi_first + slot]);
                }
            }
        }
    }
    activate_block(0);
    var head = 0;
    while head < flow_queue.len {
        let action = flow_queue[head] as i64;
        head++;
        if action < 0 {
            let value = -1 - action;
            if executable_blocks[values[value].block_id] { update_flow(value, phi_fact(value)); }
            continue;
        }
        let block_id = flow_block[action];
        if !executable_blocks[block_id] { continue; }
        let node = tape[action];
        if node.op == Jump { activate_edge(block_id, node.a, 1); }
        else if node.op == Branch {
            let cond = flow_facts[operand(node, 0)];
            if cond.kind != FlowBottom {
                if cond.kind != FlowConstant || cond.bits != 0 { activate_edge(block_id, node.a, 1); }
                if cond.kind != FlowConstant || cond.bits == 0 { activate_edge(block_id, node.b, 2); }
            }
        } else {
            let value = instruction_info[action].result;
            if value >= 0 {
                let stored = slot_definition(action);
                var fact = if use_module_facts { module_fact(id, node) } else { FlowFact {} };
                if fact.kind == FlowBottom { fact = range_flow(node, block_id, action); }
                update_flow(value, if fact.kind != FlowBottom { fact }
                                   else if stored >= 0 { flow_facts[stored] } else { transfer_flow(node) });
            }
        }
    }
    for item, block_id in blocks {
        if !executable_blocks[block_id] || block_guard_failure(block_id) >= 0 { continue; }
        let tail = tape[item.end - 1];
        if tail.op == Branch {
            let fact = flow_facts[operand(tail, 0)];
            invariant(fact.kind != FlowBottom);
            let expected = if fact.kind == FlowConstant { if fact.bits != 0 { 1 } else { 2 } } else { 3 };
            invariant(executable_edges[block_id] == expected);
        }
    }
}

var lowered_blocks: i64[>..<] = [];
var block_numbers: i64[>..<] = [];
var lowered_incoming: i64[>..<] = [];
var lowered_predecessors: Predecessor[>..<] = [];
var jump_targets: i64[>..<] = [];
var threaded_joins: i64[>..<] = [];

fn jump_to(block_id: i64) -> InstructionNode {
    return InstructionNode { op: Jump, count: 0, a: block_id as u32, b: 0, c: 0 };
}

fn live_block_arguments(block_id: i64) -> bool {
    let item = blocks[block_id];
    for slot in item.phi_count {
        if live_values[phi_values[item.phi_first + slot]] { return true; }
    }
    return false;
}

fn add_lowered_edge(source: i64, target: i64, arity: i64, allow_dead_arguments: bool) {
    invariant(target > 0 && target < blocks.len && blocks[target].first >= 0);
    invariant(blocks[target].phi_count == arity || (allow_dead_arguments && arity == 0 && !live_block_arguments(target)));
    let first = lowered_incoming[target];
    if first < 0 { lowered_blocks.push(target); }
    lowered_incoming[target] = lowered_predecessors.len;
    lowered_predecessors.push(Predecessor { block_id: source, next: first });
}

fn rebuild_lowered_cfg(allow_dead_arguments: bool = false) {
    lowered_blocks.resize(0);
    lowered_blocks.push(0);
    lowered_predecessors.resize(0);
    lowered_incoming.resize(0);
    lowered_incoming.resize(blocks.len, -1);
    var head = 0;
    while head < lowered_blocks.len {
        let block_id = lowered_blocks[head];
        head++;
        let node = optimized_tape[blocks[block_id].end - 1];
        if node.op == Jump { add_lowered_edge(block_id, node.a, node.c, allow_dead_arguments); }
        else if node.op == Branch {
            add_lowered_edge(block_id, node.a, 0, allow_dead_arguments);
            add_lowered_edge(block_id, node.b, 0, allow_dead_arguments);
        } else { invariant(node.op == Return || node.op == Unreachable); }
    }
    // Keep source block ordering for native layout and Wasm dispatcher labels.
    lowered_blocks.resize(1);
    block_numbers.resize(0);
    block_numbers.resize(blocks.len, -1);
    block_numbers[0] = 0;
    for block_id in 1..blocks.len {
        if lowered_incoming[block_id] < 0 { continue; }
        block_numbers[block_id] = lowered_blocks.len;
        lowered_blocks.push(block_id);
    }
}

fn forwarded_block(block_id: i64) -> i64 {
    let item = blocks[block_id];
    if live_block_arguments(block_id) { return block_id; }
    let tail = emitted_node(item.end - 1);
    if tail.op != Jump || tail.a == block_id || live_block_arguments(tail.a) { return block_id; }
    for index in item.first..(item.end - 1) {
        if emitted_node(index).op != Removed { return block_id; }
    }
    return tail.a;
}

fn threaded_node(node: InstructionNode) -> InstructionNode {
    var result = node;
    if node.op == Jump && jump_targets[node.a] != node.a { return jump_to(jump_targets[node.a]); }
    if node.op == Branch {
        result.a = jump_targets[node.a] as u32;
        result.b = jump_targets[node.b] as u32;
        if result.a == result.b { return jump_to(result.a); }
    }
    return result;
}

fn join_value_escapes(block_id: i64) -> bool {
    for node, index in optimized_tape {
        if flow_block[index] == block_id { continue; }
        for input in node.count {
            let value = operand(node, input);
            if values[value].block_id == block_id || values[canonical_value(value)].block_id == block_id { return true; }
        }
        if node.op == Jump {
            for slot in node.c {
                let value = edge_values[node.b + slot];
                if values[value].block_id == block_id || values[canonical_value(value)].block_id == block_id { return true; }
            }
        }
    }
    return false;
}

fn incoming_branch_node(node: InstructionNode, index: i64) -> InstructionNode {
    if tape.len > 64 || node.op != Jump || node.c != 1 { return node; }
    let join_id = node.a as i64;
    let join = blocks[join_id];
    if join.first <= index || join.phi_count != 1 || join.end - join.first > 4 { return node; }
    let branch = tape[join.end - 1];
    if branch.op != Branch { return node; }
    let comparison = operand(branch, 0);
    let test = values[comparison].definition;
    if test < join.first || test >= join.end - 1 { return node; }
    let condition = tape[test];
    if condition.op != Equal && condition.op != NotEqual { return node; }
    var left = operand(condition, 0);
    var right = operand(condition, 1);
    let phi = phi_values[join.phi_first];
    if right == phi { left = right; right = operand(condition, 0); }
    if left != phi || (!integer_type(values[phi].ty) && values[phi].ty != Bool) { return node; }
    for step in join.first..(join.end - 1) {
        if step != test && tape[step].op != Constant { return node; }
    }
    let input, exact = known_bits(edge_values[node.b]);
    let expected, literal = known_bits(right);
    if !exact || !literal { return node; }
    let mask = integer_mask(values[phi].ty);
    let taken = ((input & mask) == (expected & mask)) == (condition.op == Equal);
    let destination = if taken { branch.a } else { branch.b };
    if blocks[destination].first <= join.end - 1 || blocks[destination].phi_count != 0 ||
       join_value_escapes(join_id) { return node; }
    return jump_to(destination);
}

fn thread_incoming_branches() -> bool {
    threaded_joins.resize(0);
    if tape.len > 64 { return false; }
    for block_id in lowered_blocks {
        let index = blocks[block_id].end - 1;
        let node = optimized_tape[index];
        let threaded = incoming_branch_node(node, index);
        if threaded != node {
            optimized_tape[index] = threaded;
            threaded_joins.push(node.a);
        }
    }
    return threaded_joins.len != 0;
}

let ForwardingArgumentLimit = 16;

// Read outgoing arguments from the original forwarding block. Substituting
// against the entire incoming vector preserves parallel moves such as swaps.
fn forwarding_arguments(node: InstructionNode, index: i64, arguments: i64[ForwardingArgumentLimit]&) -> InstructionNode {
    if node.op != Jump || node.c == 0 { return node; }
    let forwarder = blocks[node.a];
    if forwarder.first <= index || forwarder.end != forwarder.first + 1 { return node; }
    let outgoing = tape[forwarder.first];
    if outgoing.op != Jump || outgoing.a == node.a || outgoing.c == 0 ||
       outgoing.c > ForwardingArgumentLimit { return node; }
    let source = flow_block[index];
    if blocks[outgoing.a].first <= index && !dominates(outgoing.a, source) { return node; }
    var substituted = false;
    for slot in outgoing.c {
        let input = edge_values[outgoing.b + slot];
        let value = values[input];
        if value.block_id == node.a {
            let ordinal = phi_positions[input];
            if value.definition >= 0 || ordinal >= node.c { return node; }
            arguments[slot] = edge_values[node.b + ordinal];
            substituted = true;
        } else {
            if value.block_id == source {
                if value.definition >= index { return node; }
            } else if !dominates(value.block_id, source) { return node; }
            arguments[slot] = input;
        }
    }
    return if substituted && !join_value_escapes(node.a) { outgoing } else { node };
}

fn thread_forwarding_edges() -> bool {
    if tape.len > 128 { return false; }
    var changed = false;
    for block_id in lowered_blocks {
        let index = blocks[block_id].end - 1;
        let node = optimized_tape[index];
        var arguments = [0; ForwardingArgumentLimit];
        var forwarded = forwarding_arguments(node, index, arguments);
        if forwarded != node {
            forwarded.b = edge_values.len as u32;
            edge_values.append(arguments[..forwarded.c]);
            optimized_tape[index] = forwarded;
            changed = true;
        }
    }
    return changed;
}

fn verified_forwarding_edge(original: InstructionNode, node: InstructionNode, index: i64) -> bool {
    if tape.len > 128 || original.op != Jump || node.op != Jump { return false; }
    var arguments = [0; ForwardingArgumentLimit];
    let forwarded = forwarding_arguments(original, index, arguments);
    if forwarded == original { return false; }
    let expected = threaded_node(forwarded);
    if expected != forwarded { return node == expected; }
    if node.a != expected.a || node.c != expected.c || node.count != 0 || node.b + node.c > edge_values.len { return false; }
    for slot in node.c {
        let value = edge_values[node.b + slot];
        if value != arguments[slot] { return false; }
        let phi = phi_values[blocks[node.a].phi_first + slot];
        invariant(values[phi].ty == values[value].ty);
    }
    return true;
}

fn thread_empty_blocks() -> bool {
    jump_targets.resize(blocks.len, 0);
    for block_id in blocks.len { jump_targets[block_id] = block_id; }
    var direct: i64[>..<] = [];
    direct.resize(blocks.len, 0);
    for block_id in lowered_blocks {
        direct[block_id] = if block_id != 0 { forwarded_block(block_id) } else { 0 };
        if direct[block_id] != block_id { jump_targets[block_id] = -1; }
    }
    var visited: i64[>..<] = [];
    visited.resize(blocks.len, -1);
    var path: i64[>..<] = [];
    path.resize(blocks.len, 0);
    for block_id in lowered_blocks {
        var length = 0;
        var target = block_id;
        while jump_targets[target] < 0 && visited[target] != block_id {
            visited[target] = block_id;
            path[length] = target;
            length++;
            target = direct[target];
        }
        // Leave unresolved cycles intact, including empty infinite loops.
        let resolved = jump_targets[target];
        for step in path[..length] { jump_targets[step] = if resolved >= 0 { resolved } else { step }; }
    }
    var changed = false;
    for block_id in lowered_blocks {
        let index = blocks[block_id].end - 1;
        let node = optimized_tape[index];
        let threaded = threaded_node(node);
        if threaded != node {
            optimized_tape[index] = threaded;
            changed = true;
        }
    }
    return changed;
}
