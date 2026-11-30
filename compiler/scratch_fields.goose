let ScratchJoinLimit = 8;

struct JoinedScratchFields {
    slots: i64[ScratchJoinLimit] = [-1; ScratchJoinLimit],
    types: i64[ScratchJoinLimit] = [0; ScratchJoinLimit],
    count: i64 = 0
}

fn joined_scratch_field(plan: JoinedScratchFields&, slot: i64) -> i64 {
    for field in plan.count {
        if plan.slots[field] == slot { return field; }
    }
    return -1;
}

fn collect_joined_scratch_fields(owner: i64, id: i64, plan: JoinedScratchFields&) -> bool {
    let join = blocks[id];
    for node, index in tape {
        for input in node.count {
            if operand(node, input) != owner { continue; }
            if input != 0 || node.op != SlotLoad || index < join.first || index >= join.end { return false; }
            let ty = values[instruction_info[index].result].ty;
            let field = joined_scratch_field(plan, node.a);
            if field >= 0 {
                if plan.types[field] != ty { return false; }
            } else {
                if plan.count == ScratchJoinLimit { return false; }
                plan.slots[plan.count] = node.a;
                plan.types[plan.count] = ty;
                plan.count++;
            }
        }
        if node.op == Jump {
            for slot in node.c {
                if edge_values[node.b + slot] == owner { return false; }
            }
        }
    }
    return plan.count != 0;
}

fn collect_incoming_scratch_fields(source: i64, slot: i64, plan: JoinedScratchFields&,
                                   fields: i64[ScratchJoinLimit]&) -> i64 {
    let tail = blocks[source].end - 1;
    let jump = tape[tail];
    let owner = edge_values[jump.b + slot];
    let def = values[owner].definition;
    if def < 0 || values[owner].block_id != source || tape[def].op != ObjectAlloc ||
       tape[def].b != 0 || tape[def].c != 0 { return -1; }
    for index in (def + 1)..tape.len {
        let node = tape[index];
        for input in node.count {
            if operand(node, input) != owner { continue; }
            if input != 0 || node.op != SlotStore || index >= tail { return -1; }
            let field = joined_scratch_field(plan, node.a);
            if field >= 0 { fields[field] = operand(node, 1); }
        }
        if node.op == Jump {
            for position in node.c {
                if edge_values[node.b + position] == owner && (index != tail || position != slot) { return -1; }
            }
        }
    }
    for field in plan.count {
        let value = fields[field];
        if value < 0 || values[value].ty != plan.types[field] { return -1; }
    }
    return def;
}

fn replace_scratch_edge(source: i64, slot: i64, allocation: i64, fields: i64[:]) {
    let tail = blocks[source].end - 1;
    let jump = tape[tail];
    let owner = instruction_info[allocation].result;
    tape[allocation].c = 1; // Preserve the original capacity check.
    for index in (allocation + 1)..tail {
        let node = tape[index];
        if node.op == SlotStore && operand(node, 0) == owner { tape[index] = removed_node(); }
    }
    tape[tail].b = edge_values.len as u32;
    for position in jump.c {
        if position != slot { edge_values.push(edge_values[jump.b + position]); }
    }
    for value in fields { edge_values.push(value); }
    tape[tail].c = (jump.c - 1 + fields.len) as u32;
}

fn promote_scratch_join(id: i64, slot: i64, left: i64, right: i64) -> bool {
    let join = blocks[id];
    let owner = phi_values[join.phi_first + slot];
    if !shape_type(values[owner].ty) { return false; }
    var plan = JoinedScratchFields {};
    if !collect_joined_scratch_fields(owner, id, plan) { return false; }
    var left_values = [-1; ScratchJoinLimit];
    var right_values = [-1; ScratchJoinLimit];
    let a = collect_incoming_scratch_fields(left, slot, plan, left_values);
    let b = collect_incoming_scratch_fields(right, slot, plan, right_values);
    if a < 0 || b < 0 { return false; }

    blocks[id].phi_first = phi_values.len;
    blocks[id].phi_count = join.phi_count - 1 + plan.count;
    for position in join.phi_count {
        if position != slot {
            phi_values.push(phi_values[join.phi_first + position]);
            phi_bindings.push(phi_bindings[join.phi_first + position]);
        }
    }
    var scalar_phis = [-1; ScratchJoinLimit];
    for field in plan.count {
        scalar_phis[field] = add_value(plan.types[field], id, -1);
        phi_values.push(scalar_phis[field]);
        phi_bindings.push(-1);
    }
    replace_scratch_edge(left, slot, a, left_values[..plan.count]);
    replace_scratch_edge(right, slot, b, right_values[..plan.count]);
    for index in join.first..join.end {
        let node = tape[index];
        if node.op == SlotLoad && operand(node, 0) == owner {
            let field = joined_scratch_field(plan, node.a);
            invariant(field >= 0);
            tape[index] = copy_node(scalar_phis[field]);
        }
    }
    return true;
}

fn promote_scratch_joins() -> bool {
    var changed = false;
    for item, id in blocks {
        if item.phi_count == 0 || item.first < 0 { continue; }
        let first = dominators[id].first_predecessor;
        let second = predecessors[first].next;
        if second < 0 || predecessors[second].next >= 0 { continue; }
        let left = predecessors[first].block_id;
        let right = predecessors[second].block_id;
        if left == right || blocks[left].end > item.first || blocks[right].end > item.first { continue; }
        for slot in item.phi_count {
            if promote_scratch_join(id, slot, left, right) { changed = true; break; }
        }
    }
    return changed;
}
