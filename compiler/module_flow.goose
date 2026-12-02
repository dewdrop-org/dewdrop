// The module retains scalar locations and bounded expression summaries.
// A function tape is released as soon as its constraints are collected.
let ReturnLocation = 6;
let MaxSummaryValues = 1024;
let InlineBudget = 4;
let InlineRowBudget = 16;
let InlineDepthLimit = 16;
struct ModuleCell { fact: FlowFact = FlowFact {}, first_user: i32 = -1, expression: i32 = -1 }
struct ModuleExpression { op: u8, signed: bool, ty: i64, left: i32, right: i32 }
var module_cells: ModuleCell[>..] = [];
var module_locations: i32[>..] = [];
var module_uses: FlowUse[>..] = [];
var module_expressions: ModuleExpression[>..] = [];
var summary_values: i32[>..<] = [];
var summary_queue: i64[>..<] = [];
var total_leaves: bool[>..<] = [];
var total_dependencies: ScratchDependency[>..<] = [];
var total_leaves_ready = false;
struct InlineLeaf { op: u8 = 0, left: u8 = 0, right: u8 = 0 }
var inline_leaves: InlineLeaf[>..<] = [];
struct InlineStep { node: InstructionNode, ty: i64, left: i64 = -1, right: i64 = -1, call_token: i64 = -1 }
struct InlineBody { first: i64 = 0, count: i64 = 0, result: i64 = -1, cost: i64 = 0, depth: i64 = 0 }
var inline_steps: InlineStep[>..<] = [];
var inline_bodies: InlineBody[>..<] = [];

fn scalar_flow_type(ty: i64) -> bool { return integer_type(ty) || ty == Bool; }

fn total_leaf(id: i64) -> bool {
    return total_leaves_ready && id < total_leaves.len && total_leaves[id];
}

fn collect_inline_leaf(id: i64) {
    let value = definition(operand(tape[tape.len - 1], 0));
    if (value.op < Add || value.op > Multiply) && value.op != BitAnd && value.op != BitOr &&
       value.op != BitXor { return; }
    let left = definition(operand(value, 0));
    let right = definition(operand(value, 1));
    if left.op != Parameter || right.op != Parameter { return; }
    if inline_leaves.len <= id { inline_leaves.resize(id + 1, InlineLeaf {}); }
    inline_leaves[id] = InlineLeaf { value.op, left.a as u8, right.a as u8 };
}

fn inline_leaf_call(call: InstructionNode) -> InstructionNode {
    if !total_leaf(call.a) || call.a >= inline_leaves.len { return call; }
    let leaf = inline_leaves[call.a];
    if leaf.op == 0 { return call; }
    return InstructionNode { op: leaf.op, count: 2, a: 0,
        b: operand(call, leaf.right) as u32, c: operand(call, leaf.left) as u32 };
}

fn collect_inline_body(id: i64) {
    if values.len > InlineRowBudget || (id < inline_leaves.len && inline_leaves[id].op != 0) { return; }
    var mapped = [-1; InlineRowBudget];
    let first = inline_steps.len;
    var result = -1;
    var cost = 0;
    for node, index in tape {
        let op = node.op;
        if op == Removed || scratch_call(node, index) { continue; }
        if op == Return { result = mapped[operand(node, 0)]; continue; }
        if op != Constant && op != Parameter {
            if (op != Call && (op < Add || op > Multiply) && op != BitAnd && op != BitOr && op != BitXor) ||
               node.count > 2 || cost == InlineBudget {
                inline_steps.resize(first);
                return;
            }
            cost++;
        }
        let value = instruction_info[index].result;
        invariant(value >= 0);
        mapped[value] = inline_steps.len - first;
        inline_steps.push(InlineStep { node: node, ty: values[value].ty,
            left: if node.count > 0 { mapped[operand(node, 0)] } else { -1 },
            right: if node.count > 1 { mapped[operand(node, 1)] } else { -1 },
            call_token: instruction_info[index].source
        });
    }
    if cost == 0 || result < 0 { inline_steps.resize(first); return; }
    if inline_bodies.len <= id { inline_bodies.resize(id + 1, InlineBody {}); }
    inline_bodies[id] = InlineBody { first: first, count: inline_steps.len - first, result: result };
}

fn inline_body_cost(id: i64) -> i64 {
    if !total_leaf(id) { return 0; }
    if id < inline_leaves.len && inline_leaves[id].op != 0 { return 1; }
    return if id < inline_bodies.len { inline_bodies[id].cost } else { 0 };
}

fn inline_body_depth(id: i64) -> i64 {
    if !total_leaf(id) { return InlineDepthLimit + 1; }
    if id < inline_leaves.len && inline_leaves[id].op != 0 { return 1; }
    return if id < inline_bodies.len && inline_bodies[id].cost != 0 { inline_bodies[id].depth } else { InlineDepthLimit + 1 };
}

fn solve_inline_bodies() {
    let n = functions.len;
    var rev_heads: i64[>..<] = [];
    rev_heads.resize(n, -1);
    var rev_caller: i64[>..<] = [];
    var rev_next: i64[>..<] = [];
    var queued: bool[>..<] = [];
    queued.resize(inline_bodies.len, false);
    var queue: i64[>..<] = [];

    for body, id in inline_bodies {
        if body.count == 0 || body.cost != 0 || !total_leaf(id) { continue; }
        var needs_unresolved = false;
        for row in body.first..(body.first + body.count) {
            let node = inline_steps[row].node;
            if node.op == Call {
                let callee = node.a as i64;
                if callee < n {
                    rev_caller.push(id);
                    rev_next.push(rev_heads[callee]);
                    rev_heads[callee] = rev_caller.len - 1;
                }
                if inline_body_cost(callee) == 0 { needs_unresolved = true; }
            }
        }
        if !needs_unresolved {
            queued[id] = true;
            queue.push(id);
        }
    }

    var cursor = 0;
    while cursor < queue.len {
        let id = queue[cursor];
        cursor++;
        queued[id] = false;
        let body = inline_bodies[id];
        if body.count == 0 || body.cost != 0 || !total_leaf(id) { continue; }
        var cost = 0;
        var depth = 1;
        for row in body.first..(body.first + body.count) {
            let node = inline_steps[row].node;
            if node.op == Parameter || node.op == Constant { continue; }
            if node.op == Call {
                let callee = node.a as i64;
                let extra = inline_body_cost(callee);
                let callee_depth = inline_body_depth(callee);
                if extra == 0 || callee_depth + 1 > InlineDepthLimit {
                    cost = InlineBudget + 1;
                    break;
                }
                cost += extra;
                depth = max(depth, callee_depth + 1);
            } else {
                cost += 1;
            }
        }
        if cost <= InlineBudget && depth <= InlineDepthLimit {
            inline_bodies[id].cost = cost;
            inline_bodies[id].depth = depth;
            var edge = rev_heads[id];
            while edge >= 0 {
                let caller = rev_caller[edge];
                if inline_bodies[caller].cost == 0 && !queued[caller] {
                    queued[caller] = true;
                    queue.push(caller);
                }
                edge = rev_next[edge];
            }
        }
    }
}

recursive fn emit_inline_body(id: i64, arguments: const i64[6]&, token: i64) -> i64 {
    let track_inline = debug_recording && !debug_optimization() && token >= 0;
    if track_inline { debug_inline_event(DebugInlineEnter, token, id); }
    if id < inline_leaves.len && inline_leaves[id].op != 0 {
        let leaf = inline_leaves[id];
        let result = append_instruction(leaf.op, functions[id].result, [arguments[leaf.left], arguments[leaf.right]], 0, 0, token);
        if track_inline { debug_inline_event(DebugInlineExit, token, id); }
        return result;
    }
    let body = inline_bodies[id];
    var mapped = [-1; InlineRowBudget];
    for offset in body.count {
        let step = inline_steps[body.first + offset];
        let node = step.node;
        if node.op == Parameter { mapped[offset] = arguments[node.a]; }
        else if node.op == Constant { mapped[offset] = scalar_constant(step.ty, constant_bits(node), token); }
        else {
            var args = [0; 6];
            if node.count > 0 { args[0] = mapped[step.left]; }
            if node.count > 1 { args[1] = mapped[step.right]; }
            let nested_token = if step.call_token >= 0 { step.call_token } else { token };
            mapped[offset] = if node.op == Call { emit_inline_body(node.a, args, nested_token) }
                             else { append_instruction(node.op, step.ty, args[..node.count], node.a, 0, token) };
        }
    }
    if track_inline { debug_inline_event(DebugInlineExit, token, id); }
    return mapped[body.result];
}

fn collect_total_leaf(id: i64) {
    let routine = functions[id];
    if routine.kind != Private || routine.recursive_entry || !scalar_flow_type(routine.result) { return; }
    for ordinal in routine.parameter_count {
        if !scalar_flow_type(routine.parameter_types[ordinal]) { return; }
    }
    for node, index in tape {
        let op = node.op;
        if op == Removed || op == Constant || op == Parameter || op == Return || scratch_call(node, index) { continue; }
        if op == Branch || op == Jump {
            if blocks[node.a].first <= index || (op == Branch && blocks[node.b].first <= index) { return; }
            continue;
        }
        if op == Call {
            if functions[node.a].kind != Private || functions[node.a].recursive_entry { return; }
            total_dependencies.push(ScratchDependency { id, node.a });
            continue;
        }
        if op != Rebrand && op != ExtractLow32 && op != ExtractHigh32 && op != Join64 && !cse_operation(op) {
            return;
        }
        if !scalar_flow_type(values[operand(node, 0)].ty) { return; }
    }
    if total_leaves.len <= id { total_leaves.resize(id + 1, false); }
    total_leaves[id] = true;
    if blocks.len == 1 { collect_inline_leaf(id); collect_inline_body(id); }
}

fn solve_total_leaves() {
    total_leaves.resize(functions.len, false);
    var heads: i32[>..<] = [];
    heads.resize(functions.len, -1);
    var uses: ScratchDependency[>..] = [];
    for edge in total_dependencies {
        uses.push(ScratchDependency { caller: edge.caller, callee: heads[edge.callee] });
        heads[edge.callee] = (uses.len - 1) as i32;
    }
    var queue: i64[>..] = [];
    for candidate, id in total_leaves {
        if !candidate { queue.push(id); }
    }
    var head = 0;
    while head < queue.len {
        let callee = queue[head];
        head++;
        var use = heads[callee];
        while use >= 0 {
            let caller = uses[use].caller;
            if total_leaves[caller] {
                total_leaves[caller] = false;
                queue.push(caller);
            }
            use = uses[use].callee as i32;
        }
    }
    total_leaves_ready = true;
    solve_inline_bodies();
}

fn private_result_flow(routine: Signature) -> bool {
    return routine.kind == Private && scalar_flow_type(routine.result);
}

fn private_parameter_flow(routine: Signature, ordinal: i64) -> bool {
    return routine.kind == Private && ordinal < routine.parameter_count && scalar_flow_type(routine.parameter_types[ordinal]);
}

fn new_module_cell() -> i32 {
    let id = module_cells.len;
    module_cells.push(ModuleCell {});
    return id as i32;
}

fn module_location(routine: i64, ordinal: i64) -> i32 {
    return module_locations[routine * 7 + ordinal];
}

fn seed_location(location: i64, fact: FlowFact) {
    module_cells[location].fact = join_flow(module_cells[location].fact, fact);
}

fn link_locations(source: i64, target: i64) {
    if source == target { return; }
    module_uses.push(FlowUse { action: target as i32, next: module_cells[source].first_user });
    module_cells[source].first_user = (module_uses.len - 1) as i32;
}

fn summary_location(value: i64) -> i32 {
    if summary_values[value] >= 0 { return summary_values[value]; }
    if summary_queue.len == MaxSummaryValues { return 0; } // Unknown cell.
    let loc = new_module_cell();
    summary_values[value] = loc;
    summary_queue.push(value);
    return loc;
}

fn collect_summary_value(id: i64, value: i64) {
    let target = summary_values[value];
    let fact = flow_facts[value];
    if fact.kind == FlowConstant { seed_location(target, fact); return; }
    let index = values[value].definition;
    if index < 0 {
        let block_id = values[value].block_id;
        var edge = dominators[block_id].first_predecessor;
        while edge >= 0 {
            let predecessor = predecessors[edge];
            if executable_edge(predecessor.block_id, block_id) {
                let jump = tape[blocks[predecessor.block_id].end - 1];
                invariant(jump.op == Jump && phi_positions[value] < jump.c);
                link_locations(summary_location(edge_values[jump.b + phi_positions[value]]), target);
            }
            edge = predecessor.next;
        }
        return;
    }
    let node = tape[index];
    let stored = slot_definition(index);
    if stored >= 0 { link_locations(summary_location(stored), target); }
    else if node.op == Rebrand && scalar_flow_type(values[operand(node, 0)].ty) {
        link_locations(summary_location(operand(node, 0)), target);
    } else if node.op == Parameter && private_parameter_flow(functions[id], node.a) {
        link_locations(module_location(id, node.a), target);
    } else if node.op == Call && private_result_flow(functions[node.a]) {
        link_locations(module_location(node.a, ReturnLocation), target);
    } else if cse_operation(node.op) && scalar_flow_type(values[operand(node, 0)].ty) {
        let left = summary_location(operand(node, 0));
        let right = if node.count == 2 { summary_location(operand(node, 1)) } else { -1 };
        module_cells[target].expression = module_expressions.len as i32;
        module_expressions.push(ModuleExpression {
            op: node.op, signed: node.a == 1, ty: values[operand(node, 0)].ty, left: left, right: right
        });
        link_locations(left, target);
        if right >= 0 && right != left { link_locations(right, target); }
    } else { seed_location(target, FlowFact { kind: FlowVarying }); }
}

fn collect_module_flow(id: i64) {
    if module_cells.len == 0 {
        module_cells.push(ModuleCell { fact: FlowFact { kind: FlowVarying } });
    }
    while module_locations.len < functions.len * 7 { module_locations.push(new_module_cell()); }
    summary_values.resize(0);
    summary_values.resize(values.len, -1);
    summary_queue.resize(0);
    for node_block, index in flow_block {
        if !executable_blocks[node_block] { continue; }
        let failure = block_guard_failure(node_block);
        if failure >= 0 && index >= failure { continue; }
        let node = tape[index];
        if node.op == Call && functions[node.a].kind == Private {
            for ordinal in functions[node.a].parameter_count {
                if private_parameter_flow(functions[node.a], ordinal) {
                    link_locations(summary_location(operand(node, ordinal)), module_location(node.a, ordinal));
                }
            }
        } else if node.op == Return && private_result_flow(functions[id]) {
            link_locations(summary_location(operand(node, 0)), module_location(id, ReturnLocation));
        }
    }
    var head = 0;
    while head < summary_queue.len {
        collect_summary_value(id, summary_queue[head]);
        head++;
    }
}

fn module_expression_fact(expression: ModuleExpression) -> FlowFact {
    let left = module_cells[expression.left].fact;
    let right = if expression.right < 0 { FlowFact { kind: FlowConstant } } else { module_cells[expression.right].fact };
    if left.kind == FlowBottom || right.kind == FlowBottom { return FlowFact {}; }
    if left.kind != FlowConstant || right.kind != FlowConstant { return FlowFact { kind: FlowVarying }; }
    if expression.op == Negate {
        return FlowFact { kind: FlowConstant, bits: (0 - left.bits) & integer_mask(expression.ty) };
    }
    let bits, known = fold_integer(expression.op, expression.ty, expression.signed, left.bits, right.bits);
    return FlowFact { kind: if known { FlowConstant } else { FlowVarying }, bits: bits };
}

fn solve_module_flow() {
    var queue: i32[>..] = [];
    for cell, location in module_cells {
        if cell.fact.kind != FlowBottom { queue.push(location as i32); }
    }
    var head = 0;
    while head < queue.len {
        let location = queue[head];
        head++;
        var edge = module_cells[location].first_user;
        while edge >= 0 {
            let link = module_uses[edge];
            let target = module_cells[link.action];
            let fact = if target.expression < 0 { module_cells[location].fact }
                       else { module_expression_fact(module_expressions[target.expression]) };
            let next = join_flow(target.fact, fact);
            if next != target.fact { module_cells[link.action].fact = next; queue.push(link.action); }
            edge = link.next;
        }
    }
}

fn module_fact(id: i64, node: InstructionNode) -> FlowFact {
    var location: i32 = -1;
    if node.op == Parameter && private_parameter_flow(functions[id], node.a) {
        location = module_location(id, node.a);
    } else if node.op == Call && private_result_flow(functions[node.a]) {
        location = module_location(node.a, ReturnLocation);
    }
    if location >= 0 && module_cells[location].fact.kind == FlowConstant { return module_cells[location].fact; }
    return FlowFact {};
}
