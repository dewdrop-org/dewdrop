let ScratchJoinLimit = 8;

struct JoinedScratchFields {
    slots: i64[ScratchJoinLimit] = [-1; ScratchJoinLimit],
    types: i64[ScratchJoinLimit] = [0; ScratchJoinLimit],
    count: i64 = 0
}
struct ScratchFieldUse { index: i64, input: i64, next: i64 }
var scratch_field_use_heads: i64[>..<] = [];
var scratch_field_uses: ScratchFieldUse[>..<] = [];

fn index_scratch_field_uses() {
    scratch_field_use_heads.resize(0);
    scratch_field_use_heads.resize(values.len, -1);
    scratch_field_uses.resize(0);
    for node, index in tape {
        for input in node.count {
            let value = operand(node, input);
            scratch_field_uses.push(ScratchFieldUse { index: index, input: input,
                                                     next: scratch_field_use_heads[value] });
            scratch_field_use_heads[value] = scratch_field_uses.len - 1;
        }
        if node.op == Jump {
            for position in node.c {
                let value = edge_values[node.b + position];
                scratch_field_uses.push(ScratchFieldUse { index: index, input: -(position as i64) - 1,
                                                         next: scratch_field_use_heads[value] });
                scratch_field_use_heads[value] = scratch_field_uses.len - 1;
            }
        }
    }
}

fn joined_scratch_field(plan: JoinedScratchFields&, slot: i64) -> i64 {
    for field in plan.count {
        if plan.slots[field] == slot { return field; }
    }
    return -1;
}

fn collect_joined_scratch_fields(owner: i64, id: i64, opcode: i64, plan: JoinedScratchFields&) -> bool {
    let join = blocks[id];
    var use = scratch_field_use_heads[owner];
    while use >= 0 {
        let item = scratch_field_uses[use];
        if item.input != 0 { return false; }
        let node = tape[item.index];
        if node.op != opcode || item.index < join.first || item.index >= join.end { return false; }
        let ty = values[instruction_info[item.index].result].ty;
        let field = joined_scratch_field(plan, node.a);
        if field >= 0 {
            if plan.types[field] != ty { return false; }
        } else {
            if plan.count == ScratchJoinLimit { return false; }
            plan.slots[plan.count] = node.a;
            plan.types[plan.count] = ty;
            plan.count++;
        }
        use = item.next;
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
    var use = scratch_field_use_heads[owner];
    while use >= 0 {
        let item = scratch_field_uses[use];
        let index = item.index;
        let node = tape[index];
        if item.input >= 0 {
            if item.input != 0 || node.op != SlotStore || index <= def || index >= tail { return -1; }
            let field = joined_scratch_field(plan, node.a);
            // Uses are indexed newest first. Keep the first store seen for a
            // field so promotion transports its final value, not its initializer.
            if field >= 0 && fields[field] < 0 { fields[field] = operand(node, 1); }
        } else if index != tail || -item.input - 1 != slot { return -1; }
        use = item.next;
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
    if allocation >= 0 {
        let owner = instruction_info[allocation].result;
        tape[allocation].c = 1; // Preserve the original capacity check.
        for index in (allocation + 1)..tail {
            let node = tape[index];
            if node.op == SlotStore && operand(node, 0) == owner { tape[index] = removed_node(); }
        }
    }
    tape[tail].b = edge_values.len as u32;
    for position in jump.c {
        if position != slot { edge_values.push(edge_values[jump.b + position]); }
    }
    for value in fields { edge_values.push(value); }
    tape[tail].c = (jump.c - 1 + fields.len) as u32;
}

fn collect_incoming_vector_lanes(source: i64, slot: i64, plan: JoinedScratchFields&,
                                 fields: i64[ScratchJoinLimit]&) -> bool {
    let edge = tape[blocks[source].end - 1];
    let vector = edge_values[edge.b + slot];
    for field in plan.count {
        let value = projected_vector_lane(vector, plan.slots[field]);
        if value < 0 || values[value].ty != plan.types[field] { return false; }
        fields[field] = value;
    }
    return true;
}

fn promote_scratch_join(id: i64, slot: i64, left: i64, right: i64) -> bool {
    let join = blocks[id];
    let owner = phi_values[join.phi_first + slot];
    let ty = values[owner].ty;
    let vector = vector_type(ty) && integer_lane_direct(ty);
    if !shape_type(ty) && !vector { return false; }
    let opcode = if vector { VectorExtract } else { SlotLoad };
    var plan = JoinedScratchFields {};
    if !collect_joined_scratch_fields(owner, id, opcode, plan) { return false; }
    var left_values = [-1; ScratchJoinLimit];
    var right_values = [-1; ScratchJoinLimit];
    var a = -1;
    var b = -1;
    if vector {
        if !collect_incoming_vector_lanes(left, slot, plan, left_values) ||
           !collect_incoming_vector_lanes(right, slot, plan, right_values) { return false; }
    } else {
        a = collect_incoming_scratch_fields(left, slot, plan, left_values);
        b = collect_incoming_scratch_fields(right, slot, plan, right_values);
        if a < 0 || b < 0 { return false; }
    }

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
        if node.op == opcode && operand(node, 0) == owner {
            let field = joined_scratch_field(plan, node.a);
            invariant(field >= 0);
            tape[index] = copy_node(scalar_phis[field]);
        }
    }
    return true;
}

fn promote_scratch_joins() -> bool {
    var changed = false;
    index_scratch_field_uses();
    for item, id in blocks {
        if item.phi_count == 0 || item.first < 0 { continue; }
        let first = dominators[id].first_predecessor;
        let second = predecessors[first].next;
        if second < 0 || predecessors[second].next >= 0 { continue; }
        let left = predecessors[first].block_id;
        let right = predecessors[second].block_id;
        if left == right || blocks[left].end > item.first || blocks[right].end > item.first { continue; }
        for slot in item.phi_count {
            if promote_scratch_join(id, slot, left, right) {
                changed = true;
                index_scratch_field_uses();
                break;
            }
        }
    }
    return changed;
}

fn demanded_parameter_region(owner: i64, words: i64) -> u32 {
    var first = words;
    var end = 0;
    var fields = 0 as u32;
    for node in tape {
        for input in node.count {
            if operand(node, input) != owner { continue; }
            if input != 0 || (node.op != SlotLoad && node.op != SlotStore) { return 0; }
            if node.op == SlotLoad {
                first = min(first, node.a);
                end = max(end, node.a + 1);
                fields |= (1 as u32) << node.a;
            }
        }
    }
    for value in edge_values { if value == owner { return 0; } }
    if first >= end || end - first >= words { return 0; }
    let interval = fields >> first;
    if interval & (interval + 1) != 0 { return 0; }
    return (first | ((end - first) << 9)) as u32;
}

fn collect_parameter_regions(id: i64) {
    let routine = functions[id];
    if routine.kind != Private || routine.receiver || routine.recursive_entry { return; }
    for ordinal in routine.parameter_count {
        let ty = routine.parameter_types[ordinal];
        if !shape_type(ty) || shapes[ty - CompositeBase].array_wrapper { continue; }
        let words = shape_words(ty);
        if words <= 1 || words > 32 { continue; }
        let input = instruction_info[ordinal].result;
        invariant(tape[ordinal].op == Parameter && tape[ordinal].a == ordinal);
        functions[id].parameter_regions[ordinal] = demanded_parameter_region(input, words);
    }
}

fn copy_parameter_region(source: i64, region: u32, token: i64) -> i64 {
    let value = values[source];
    let definition = value.definition;
    if definition < 0 || value.block_id != current || tape[definition].op != ObjectAlloc || tape[definition].b != 0 {
        return call(rt_copy, value.ty, [source], token);
    }
    let dest = append_instruction(ObjectAlloc, value.ty, [], shape_words(value.ty), 0, token);
    let offset = constant(region & 511, token);
    let words = constant(region >> 9, token);
    call(rt_region, 0, [dest, offset, source, offset, words], token);
    return dest;
}
