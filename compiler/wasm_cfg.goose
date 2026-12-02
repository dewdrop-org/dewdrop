// An eligible diamond can use select after evaluating a small, total arm.
var wasm_blocks: i64[>..<] = [];
var wasm_block_numbers: i64[>..<] = [];
var wasm_diamond_joins: i64[>..<] = [];
var wasm_speculative_owner: i64[>..<] = [];
struct WasmEdge { source: i64, target: i64 }
var wasm_edges: WasmEdge[>..<] = [];
var wasm_loop_ends: i64[>..<] = [];
var wasm_forward_labels: bool[>..<] = [];
var wasm_active_labels: i64[>..<] = [];
var wasm_scope_units: i64[>..<] = [];
var wasm_structured = false;

fn diamond_arm(block_id: i64, branch_id: i64) -> i64 {
    let incoming = lowered_incoming[block_id];
    if incoming < 0 || lowered_predecessors[incoming].block_id != branch_id ||
       lowered_predecessors[incoming].next >= 0 || live_block_arguments(block_id) { return -1; }
    let item = blocks[block_id];
    var cost = 0;
    for index in item.first..(item.end - 1) {
        let node = emitted_node(index);
        if node.op == Removed || node.op == Constant { continue; }
        if node.count != 2 || !cse_operation(node.op) || !integer_type(values[operand(node, 0)].ty) {
            return -1;
        }
        cost++;
        if cost > 2 { return -1; }
    }
    return if emitted_node(item.end - 1).op == Jump { cost } else { -1 };
}

fn plan_wasm_cfg() {
    wasm_blocks.resize(0);
    wasm_diamond_joins.resize(blocks.len, -1);
    wasm_block_numbers.resize(blocks.len, -1);
    wasm_speculative_owner.resize(0);
    wasm_speculative_owner.resize(blocks.len, -1);
    for block_id in lowered_blocks {
        wasm_diamond_joins[block_id] = -1;
        wasm_block_numbers[block_id] = 0;
    }
    for block_id in lowered_blocks {
        if wasm_source_debug() { continue; }
        let branch = emitted_node(blocks[block_id].end - 1);
        if branch.op != Branch || branch.a == branch.b { continue; }
        let yes_cost = diamond_arm(branch.a, block_id);
        let no_cost = diamond_arm(branch.b, block_id);
        if yes_cost < 0 || no_cost < 0 { continue; }
        let left = emitted_node(blocks[branch.a].end - 1);
        let right = emitted_node(blocks[branch.b].end - 1);
        if left.a != right.a || left.c != right.c || left.a == block_id || left.a == branch.a || left.a == branch.b {
            continue;
        }
        if yes_cost + no_cost > 0 {
            if left.c != 1 || branch.a >= branch.b || blocks[branch.a].first >= blocks[branch.b].first { continue; }
            wasm_speculative_owner[branch.a] = block_id;
            wasm_speculative_owner[branch.b] = block_id;
        }
        wasm_diamond_joins[block_id] = left.a;
        wasm_block_numbers[branch.a] = -1;
        wasm_block_numbers[branch.b] = -1;
    }
    for item, block_id in blocks {
        if item.first < 0 { continue; }
        if block_numbers[block_id] < 0 { wasm_block_numbers[block_id] = -1; }
    }
    for block_id, index in flow_block {
        if block_id < 0 || blocks[block_id].first != index { continue; }
        if wasm_block_numbers[block_id] < 0 { continue; }
        wasm_block_numbers[block_id] = wasm_blocks.len;
        wasm_blocks.push(block_id);
    }
}

fn wasm_add_edge(source: i64, block_id: i64) {
    let target = wasm_block_numbers[block_id];
    invariant(target >= 0);
    wasm_edges.push(WasmEdge { source: source, target: target });
}

fn plan_wasm_structure() -> bool {
    wasm_edges.resize(0);
    wasm_loop_ends.resize(0);
    wasm_loop_ends.resize(wasm_blocks.len, -1);
    wasm_forward_labels.resize(0);
    wasm_forward_labels.resize(wasm_blocks.len, false);
    for id, ordinal in wasm_blocks {
        let tail = emitted_node(blocks[id].end - 1);
        if tail.op == Jump { wasm_add_edge(ordinal, tail.a); }
        else if tail.op == Branch {
            let join = wasm_diamond_joins[id];
            if join >= 0 { wasm_add_edge(ordinal, join); }
            else { wasm_add_edge(ordinal, tail.a); wasm_add_edge(ordinal, tail.b); }
        }
    }
    for edge in wasm_edges {
        if edge.target <= edge.source {
            if !dominates(wasm_blocks[edge.target], wasm_blocks[edge.source]) { return false; }
            wasm_loop_ends[edge.target] = max(wasm_loop_ends[edge.target], edge.source);
        } else if edge.target > edge.source + 1 {
            wasm_forward_labels[edge.target] = true;
        }
    }
    // Source layout must keep loop regions nested, with outside edges
    // entering only at the header. Other layouts use the dispatcher.
    var enclosing: i64[>..<] = [];
    enclosing.resize(wasm_blocks.len, -1);
    var loops: i64[>..<] = [];
    for end, ordinal in wasm_loop_ends {
        while loops.len != 0 && wasm_loop_ends[loops[loops.len - 1]] < ordinal { loops.pop(); }
        if loops.len != 0 { enclosing[ordinal] = loops[loops.len - 1]; }
        if end >= 0 {
            if loops.len != 0 && end > wasm_loop_ends[loops[loops.len - 1]] { return false; }
            loops.push(ordinal);
        }
    }
    for edge in wasm_edges {
        let header = enclosing[edge.target];
        if header >= 0 && (edge.source < header || edge.source > wasm_loop_ends[header]) { return false; }
    }
    wasm_active_labels.resize(0);
    wasm_scope_units.resize(0);
    return true;
}

fn wasm_label_depth(block_id: i64) -> i64 {
    let target = wasm_block_numbers[block_id];
    for depth in wasm_active_labels.len {
        if wasm_active_labels[wasm_active_labels.len - depth - 1] == target { return depth; }
    }
    invariant(false);
    return 0;
}

recursive fn emit_wasm_scope(first: i64, end: i64, header: i64) {
    let mark = wasm_scope_units.len;
    var ordinal = first;
    while ordinal <= end {
        wasm_scope_units.push(ordinal);
        let loop_end = wasm_loop_ends[ordinal];
        ordinal = if ordinal != header && loop_end >= 0 { loop_end + 1 } else { ordinal + 1 };
    }
    let units_end = wasm_scope_units.len;
    var index = units_end - 1;
    while index > mark {
        let target = wasm_scope_units[index];
        if wasm_forward_labels[target] { w(0x02); w(0x40); wasm_active_labels.push(target); }
        index--;
    }
    for cursor in mark..units_end {
        let unit = wasm_scope_units[cursor];
        if cursor > mark && wasm_forward_labels[unit] {
            invariant(wasm_active_labels.pop() == unit);
            w(0x0b);
        }
        let loop_end = wasm_loop_ends[unit];
        if unit != header && loop_end >= 0 {
            w(0x03); w(0x40);
            wasm_active_labels.push(unit);
            emit_wasm_scope(unit, loop_end, unit);
            invariant(wasm_active_labels.pop() == unit);
            w(0x0b);
        } else { emit_wasm_block(unit, 0, 0); }
    }
    wasm_scope_units.resize(mark);
}

fn wasm_jump(target: i64, next_block: i64, branch_depth: i64, pc: i64) {
    if target == next_block { return; }
    if wasm_structured { w(0x0c); w_index(wasm_label_depth(target)); return; }
    invariant(wasm_block_numbers[target] >= 0);
    w_const(wasm_block_numbers[target]);
    local_set(pc);
    w(0x0c);
    w_index(branch_depth);
}

recursive fn wasm_diamond(branch: InstructionNode, join: i64, next_block: i64, branch_depth: i64, pc: i64) {
    let left = emitted_node(blocks[branch.a].end - 1);
    let right = emitted_node(blocks[branch.b].end - 1);
    if wasm_speculative_owner[branch.a] >= 0 {
        for arm in [branch.a, branch.b] {
            for index in blocks[arm].first..(blocks[arm].end - 1) {
                wasm_instruction(index, branch_depth, pc, next_block);
            }
            invariant(wasm_pending_values.len == 0 && wasm_pending_tee < 0);
        }
    }
    for slot in left.c {
        if !live_edge_argument(left, slot) { continue; }
        let a = edge_values[left.b + slot];
        let b = edge_values[right.b + slot];
        wasm_value(a);
        if canonical_value(a) != canonical_value(b) {
            wasm_value(b);
            wasm_value(operand(branch, 0));
            w(0x1b);
        }
    }
    wasm_store_edge(left);
    wasm_jump(join, next_block, branch_depth, pc);
}
