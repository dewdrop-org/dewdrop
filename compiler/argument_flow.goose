// An argument used only to compute another private call's argument depends
// on that callee keeping its slot. Propagate demand through those edges.
struct ArgumentUse { routine: i32, mask: i64, next: i32 }
var argument_heads: i32[>..] = [];
var argument_uses: ArgumentUse[>..] = [];
var argument_walk: i64[>..<] = [];
var argument_seen: i64[>..<] = [];
var argument_stamp = 0;

fn parameter_dependencies(input: i64) -> i64 {
    argument_stamp++;
    argument_walk.resize(0);
    argument_walk.push(input);
    var mask = 0;
    var head = 0;
    while head < argument_walk.len {
        let value = canonical_value(argument_walk[head]);
        head++;
        if argument_seen[value] == argument_stamp || live_values[value] || immediate_value(value) { continue; }
        if head > MaxSummaryValues { return 63; }
        argument_seen[value] = argument_stamp;
        let definition = values[value].definition;
        if definition >= 0 {
            let node = optimized_tape[definition];
            if node.op == Parameter { mask |= 1 << node.a; }
            else if can_discard(node) {
                for ordinal in node.count { argument_walk.push(operand(node, ordinal)); }
            }
            // Other producers already execute. A call's own conditional
            // operand requirements are collected at its own call site.
        } else {
            var edge = lowered_incoming[values[value].block_id];
            while edge >= 0 {
                let predecessor = lowered_predecessors[edge];
                let jump = optimized_tape[blocks[predecessor.block_id].end - 1];
                argument_walk.push(edge_values[jump.b + phi_positions[value]]);
                edge = predecessor.next;
            }
        }
    }
    return mask;
}

fn collect_argument_flow(id: i64) {
    let arity = functions[id].parameter_count;
    let slots = (1 << arity) - 1;
    var mask = 63 & ~slots;
    for node, index in tape {
        if node.op == Parameter && live_values[instruction_info[index].result] { mask |= 1 << node.a; }
    }
    functions[id].parameter_mask = mask;
    argument_heads.resize(functions.len * 6, -1);
    argument_seen.resize(values.len, 0);
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        for index in item.first..item.end {
            let node = optimized_tape[index];
            if node.op != Call || !can_trim_parameters(functions[node.a]) { continue; }
            for ordinal in node.count {
                let needs = parameter_dependencies(operand(node, ordinal)) & slots & ~mask;
                if needs == 0 { continue; }
                let source = node.a * 6 + ordinal;
                argument_uses.push(ArgumentUse {
                    routine: id as i32, mask: needs, next: argument_heads[source]
                });
                argument_heads[source] = (argument_uses.len - 1) as i32;
            }
        }
    }
}

fn solve_argument_flow() {
    var queue: i64[>..] = [];
    for routine, id in functions {
        if !can_trim_parameters(routine) { continue; }
        for ordinal in routine.parameter_count {
            if parameter_kept(routine.parameter_mask, ordinal) { queue.push(id * 6 + ordinal); }
        }
    }
    var head = 0;
    while head < queue.len {
        let source = queue[head];
        head++;
        if source >= argument_heads.len { continue; }
        var edge = argument_heads[source];
        while edge >= 0 {
            let use = argument_uses[edge];
            let added = use.mask & ~functions[use.routine].parameter_mask;
            if added != 0 {
                functions[use.routine].parameter_mask |= added;
                for ordinal in functions[use.routine].parameter_count {
                    if parameter_kept(added, ordinal) { queue.push(use.routine * 6 + ordinal); }
                }
            }
            edge = use.next;
        }
    }
}
