// Match a single-entry, single-latch while loop while its SSA region is
// still the last region in the function. Replacements reuse the entry block.
let UnrollLimit = 8;
let LoopValueLimit = 96;
let LoopPhiLimit = 32;
let LoopBodyLimit = 24;
let LoopHoistSlots = 5;

struct LoopPrefix {
    entry: i64, instructions: i64, values_count: i64, blocks_count: i64,
    operands: i64, edges: i64, phis: i64,
    debug_event_count: i64, debug_binding_count: i64, debug_scope_count: i64
}

fn loop_prefix() -> LoopPrefix {
    return LoopPrefix {
        entry: current, instructions: tape.len, values_count: values.len,
        blocks_count: blocks.len, operands: inputs.len, edges: edge_values.len, phis: phi_values.len,
        debug_event_count: debug_events.len, debug_binding_count: debug_bindings.len, debug_scope_count: debug_scopes.len
    };
}

fn replace_loop(prefix: LoopPrefix) {
    tape.resize(prefix.instructions);
    instruction_info.resize(prefix.instructions);
    values.resize(prefix.values_count);
    blocks.resize(prefix.blocks_count);
    inputs.resize(prefix.operands);
    edge_values.resize(prefix.edges);
    phi_values.resize(prefix.phis);
    phi_bindings.resize(prefix.phis);
    if debug_recording {
        for index in prefix.debug_event_count..debug_events.len { debug_events[index].retired = true; }
        for index in prefix.debug_binding_count..debug_bindings.len { debug_bindings[index].retired = true; }
        for index in prefix.debug_scope_count..debug_scopes.len { debug_scopes[index].retired = true; }
    }
    current = prefix.entry;
    blocks[current].end = -1;
}

struct CountedLoop {
    prefix: LoopPrefix, head: BasicBlock, body: BasicBlock, entry_jump: InstructionNode,
    backedge: InstructionNode, index: i64, index_slot: i64, limit: i64
}

fn loop_slot(head: BasicBlock, value: i64) -> i64 {
    for slot in head.phi_count {
        if phi_values[head.phi_first + slot] == value { return slot; }
    }
    return -1;
}

fn induction_step(update: i64, index: i64, body: BasicBlock) -> u64 {
    let at = values[update].definition;
    if at < body.first || at >= body.end - 1 || tape[at].op != Add { return 0; }
    let add = tape[at];
    let left = operand(add, 0);
    let right = operand(add, 1);
    if left != index && right != index { return 0; }
    let bits, known = known_bits(if left == index { right } else { left });
    return if known { bits } else { 0 };
}

fn same_loop_index(value: i64, index: i64) -> bool {
    if value == index { return true; }
    let phi = values[value];
    if phi.definition >= 0 || phi.block_id <= values[index].block_id { return false; }
    let slot = loop_slot(blocks[phi.block_id], value);
    if slot < 0 || blocks[phi.block_id].inbound == 0 { return false; }
    for item in blocks {
        if item.end <= item.first { continue; }
        let tail = tape[item.end - 1];
        if tail.op == Jump && tail.a == phi.block_id && edge_values[tail.b + slot] != index { return false; }
        if tail.op == Branch && (tail.a == phi.block_id || tail.b == phi.block_id) { return false; }
    }
    return true;
}

fn version_advances_index(update: i64, index: i64) -> bool {
    let add = definition(update);
    if add.op != Add { return false; }
    let left = operand(add, 0);
    let right = operand(add, 1);
    let step = if same_loop_index(left, index) { right } else if same_loop_index(right, index) { left } else { -1 };
    if step < 0 { return false; }
    let bits, known = known_bits(step);
    return known && bits == 1;
}

fn loop_version_inputs(prefix: LoopPrefix, head_id: i64, body_id: i64, done: i64) -> i64, i64 {
    let head = blocks[head_id];
    let body = blocks[body_id];
    if head.inbound != 2 || blocks[done].inbound != 1 || head.end - head.first < 2 ||
       tape.len - prefix.instructions > 96 ||
       2 * blocks.len - prefix.blocks_count + 4 > MaxFunctionBlocks { return -1, -1; }
    let branch = tape[head.end - 1];
    if branch.op != Branch || branch.a != body_id || operand(branch, 0) != instruction_info[head.end - 2].result {
        return -1, -1;
    }
    let test = tape[head.end - 2];
    if test.op != Less || test.a != 0 { return -1, -1; }
    let index = operand(test, 0);
    let limit = operand(test, 1);
    let slot = loop_slot(head, index);
    if slot < 0 || values[index].ty != Int || definition(limit).op != Parameter { return -1, -1; }
    let entry = tape[prefix.instructions];
    if !zero_value(edge_values[entry.b + slot]) { return -1, -1; }
    let back = tape[tape.len - 1];
    if back.op != Jump || back.a != head_id { return -1, -1; }
    let update = edge_values[back.b + slot];
    if !version_advances_index(update, index) { return -1, -1; }
    for row in head.first..(head.end - 2) { if tape[row].op != Constant { return -1, -1; } }
    var owner = -1;
    var checks = 0;
    for row in body.first..tape.len {
        let node = tape[row];
        if node.op == Jump && row + 1 != tape.len && blocks[node.a].first <= row { return -1, -1; }
        let key = predicate(node);
        if key.kind != CheckBounds || key.left != index || key.right >= 0 || key.offset > 1 { continue; }
        let bytes = -1 - key.right;
        if definition(bytes).op != Parameter || (owner >= 0 && bytes != owner) { return -1, -1; }
        owner = bytes;
        checks++;
    }
    return if checks < 2 { -1 } else { owner }, limit;
}

fn optimize_while(prefix: LoopPrefix, head_id: i64, body_id: i64, done: i64, token: i64) -> bool {
    if current >= 0 { return false; }
    if blocks.len != prefix.blocks_count + 4 {
        return blocks.len == prefix.blocks_count + 7 &&
               vectorize_byte_count(prefix, head_id, body_id, done, token);
    }
    let head = blocks[head_id];
    let body = blocks[body_id];
    if head.inbound != 2 || body.end <= body.first || blocks[done].inbound != 1 ||
       head.phi_count > LoopPhiLimit || body.end - body.first > LoopBodyLimit ||
       values.len - prefix.values_count > LoopValueLimit { return false; }
    let entry = tape[prefix.instructions];
    let back = tape[body.end - 1];
    if back.op != Jump || back.a != head_id { return false; }
    let branch = tape[head.end - 1];
    if branch.op != Branch || branch.a != body_id { return false; }
    let compare_index = values[operand(branch, 0)].definition;
    if compare_index != head.end - 2 || compare_index < head.first { return false; }
    let compare = tape[compare_index];
    if compare.op != Less && compare.op != LessEqual { return false; }
    let index = operand(compare, 0);
    let slot = loop_slot(head, index);
    let ty = values[index].ty;
    if slot < 0 || !integer_type(ty) || compare.a != (if signed_type(ty) { 1 } else { 0 }) {
        return false;
    }
    let step = induction_step(edge_values[back.b + slot], index, body);
    let shape = CountedLoop {
        prefix: prefix, head: head, body: body, entry_jump: entry, backedge: back,
        index: index, index_slot: slot, limit: operand(compare, 1)
    };
    if step != 0 && remove_empty_loop(shape, step, compare.op == LessEqual, token) { return true; }
    if step == 1 && compare.op == Less && reduce_scaled_index(shape, head_id, body_id, token) { return false; }
    if step != 1 || compare.op != Less || (ty != Int && ty != Signed) { return false; }
    if ty == Int && vectorize_byte_loop(shape, token) { return true; }
    return unroll_loop(shape, done, token);
}

fn reduce_scaled_index(shape: CountedLoop, head_id: i64, body_id: i64, token: i64) -> bool {
    let head = shape.head;
    let body = shape.body;
    let initial = edge_values[shape.entry_jump.b + shape.index_slot];
    let initial_bits, known_initial = known_bits(initial);
    let _, fixed_trips = known_bits(shape.limit);
    if head.phi_count >= 8 || !known_initial || initial_bits != 0 || fixed_trips ||
       shape.limit >= shape.prefix.values_count { return false; }
    for row in head.first..(head.end - 2) { if tape[row].op != Constant { return false; } }
    let ty = values[shape.index].ty;
    for row in body.first..(body.end - 1) {
        let node = tape[row];
        if node.op != Multiply { continue; }
        let left = operand(node, 0);
        let right = operand(node, 1);
        let scale = if left == shape.index { right } else if right == shape.index { left } else { -1 };
        if scale < 0 { continue; }
        let stride, known_stride = known_bits(scale);
        if !known_stride || stride <= 1 || stride & (stride - 1) == 0 { continue; }

        let scaled = add_value(ty, head_id, -1);
        blocks[head_id].phi_first = phi_values.len;
        blocks[head_id].phi_count++;
        for slot in head.phi_count {
            phi_values.push(phi_values[head.phi_first + slot]);
            phi_bindings.push(phi_bindings[head.phi_first + slot]);
        }
        phi_values.push(scaled);
        phi_bindings.push(-1);
        tape[row] = copy_node(scaled);

        let entry = shape.prefix.instructions;
        tape[entry].b = edge_values.len as u32;
        tape[entry].c++;
        for slot in head.phi_count { edge_values.push(edge_values[shape.entry_jump.b + slot]); }
        edge_values.push(initial);

        invariant(tape.len == body.end);
        tape.resize(body.end - 1);
        instruction_info.resize(body.end - 1);
        blocks[head_id].inbound--;
        blocks[body_id].end = -1;
        current = body_id;
        let next = append_instruction(Add, ty, [scaled, scale], 0, 0, token);
        let start = edge_values.len;
        for slot in head.phi_count { edge_values.push(edge_values[shape.backedge.b + slot]); }
        edge_values.push(next);
        append_instruction(Jump, 0, [], head_id, start, token, head.phi_count + 1);
        return true;
    }
    return false;
}

fn remove_empty_loop(shape: CountedLoop, step: u64, inclusive: bool, token: i64) -> bool {
    let ty = values[shape.index].ty;
    let start_bits, known_start = known_bits(edge_values[shape.entry_jump.b + shape.index_slot]);
    if !known_start || (signed_type(ty) && step >= signed_minimum(ty)) { return false; }
    let start = ordered_integer(ty, start_bits);
    let limit_bits, known_limit = known_bits(shape.limit);
    let use_bound = start == 0 && step == 1 && !inclusive && shape.limit < shape.prefix.values_count;
    if !use_bound && !known_limit { return false; }
    var exit = start;
    if !use_bound {
        let limit = ordered_integer(ty, limit_bits);
        let ceiling = integer_mask(ty);
        if inclusive && limit == ceiling { return false; }
        let target = limit + (if inclusive { 1 as u64 } else { 0 });
        if start < target {
            let remainder = (target - start) % step;
            let extra = if remainder == 0 { 0 as u64 } else { step - remainder };
            if extra > ceiling - target { return false; }
            exit = target + extra;
        }
    }
    for row in shape.head.first..(shape.head.end - 2) {
        if tape[row].op != Constant { return false; }
    }
    let update = values[edge_values[shape.backedge.b + shape.index_slot]].definition;
    for row in shape.body.first..(shape.body.end - 1) {
        if row != update && tape[row].op != Constant { return false; }
    }
    var entry_values = [-1; LoopPhiLimit];
    var labels = [-1; LoopPhiLimit];
    for slot in shape.head.phi_count {
        let phi = shape.head.phi_first + slot;
        if slot != shape.index_slot && edge_values[shape.backedge.b + slot] != phi_values[phi] { return false; }
        labels[slot] = phi_bindings[phi];
        entry_values[slot] = edge_values[shape.entry_jump.b + slot];
    }
    replace_loop(shape.prefix);
    entry_values[shape.index_slot] = if use_bound { shape.limit } else { scalar_constant(ty, ordered_integer(ty, exit), token) };
    for slot in shape.head.phi_count { bindings[labels[slot]].value = entry_values[slot]; }
    true
}

struct LoopInstruction {
    node: InstructionNode, args: i64[6], result: i64, ty: i64, source: i64
}

fn unrollable(op: i64) -> bool {
    return op == Constant || (op >= Add && op <= GreaterEqual) || op == Negate ||
           op == BitAnd || op == BitOr || op == BitXor || op == ShiftLeft || op == ShiftRight ||
           op == Divide || op == Remainder || op == CheckNonZero || op == CheckDivisionOverflow ||
           op == CheckTrue || op == CheckNull || op == CheckBounds || op == ByteAddress ||
           op == Load8 || op == Load32 || op == IsNull || op == DataAddress || vector_instruction(op);
}

fn loop_value(value: i64, prefix: i64, mapped: const i64[LoopValueLimit]&) -> i64 {
    if value < prefix { return value; }
    let translated = mapped[value - prefix];
    invariant(translated >= 0);
    return translated;
}

fn clone_loop_iteration(prefix: i64, clones: const LoopInstruction[:], carried: const i64[:], mapped: i64[LoopValueLimit]&) {
    for instruction in clones {
        var args = [0; 6];
        let node = instruction.node;
        for ordinal in node.count { args[ordinal] = loop_value(instruction.args[ordinal], prefix, mapped); }
        let result = append_instruction(node.op, instruction.ty, args[..node.count], node.a, node.b, instruction.source);
        if result >= 0 { mapped[instruction.result - prefix] = result; }
    }
    var next = [-1; LoopPhiLimit];
    for value, slot in carried { next[slot] = loop_value(value, prefix, mapped); }
    for slot in carried.len { mapped[slot] = next[slot]; }
}

fn peel_unrolled_tail(shape: CountedLoop, done: i64, clones: const LoopInstruction[:], carried: const i64[:],
                     labels: const i64[:], runtime_bound: bool, token: i64) {
    begin_block(done);
    use_phis(done);
    var mapped = [-1; LoopValueLimit];
    for label, slot in labels { mapped[slot] = bindings[label].value; }
    if !runtime_bound {
        clone_loop_iteration(shape.prefix.values_count, clones, carried, mapped);
        for label, slot in labels { bindings[label].value = mapped[slot]; }
        return;
    }

    let odd = append_instruction(BitAnd, Int, [shape.limit, constant(1, token)], 0, 0, token);
    let test = append_instruction(NotEqual, Bool, [odd, constant(0, token)], 0, 0, token);
    let yes = new_block();
    let no = new_block();
    let join = new_block();
    let state = snapshot(bindings.len);
    snapshot_phis(join, state);
    branch(test, yes, no, token);
    begin_block(yes);
    clone_loop_iteration(shape.prefix.values_count, clones, carried, mapped);
    for label, slot in labels { bindings[label].value = mapped[slot]; }
    connect(join, snapshot(state.count), token);
    begin_block(no);
    connect(join, state, token);
    saved_values.resize(state.first);
    begin_block(join);
    use_phis(join);
}

fn unroll_loop(shape: CountedLoop, done: i64, token: i64) -> bool {
    let prefix = shape.prefix;
    let head = shape.head;
    let body = shape.body;
    let start, known_start = known_bits(edge_values[shape.entry_jump.b + shape.index_slot]);
    let end, known_end = known_bits(shape.limit);
    let runtime_bound = !known_end;
    let ty = values[shape.index].ty;
    if !known_start || (runtime_bound && (start != 0 || ty != Int || shape.limit >= prefix.values_count)) ||
       (ty == Signed && (start > 2147483647 || end > 2147483647)) {
        return false;
    }
    let trips = if start < end { end - start } else { 0 };
    let partial = runtime_bound || trips > UnrollLimit;
    let peel = runtime_bound || (partial && trips & 1 != 0);
    if partial && head.phi_count > (if runtime_bound { 4 } else { 8 }) { return false; }
    for index in head.first..(head.end - 2) {
        if tape[index].op != Constant { return false; }
    }
    var clones = [LoopInstruction { node: removed_node(), args: [0; 6], result: -1, ty: 0, source: 0 }; LoopBodyLimit];
    var mapped = [-1; LoopValueLimit];
    var available = [false; LoopValueLimit];
    var carried = [-1; LoopPhiLimit];
    var labels = [-1; LoopPhiLimit];
    for slot in head.phi_count {
        let phi = phi_values[head.phi_first + slot] - prefix.values_count;
        invariant(phi == slot);
        mapped[slot] = edge_values[shape.entry_jump.b + slot];
        carried[slot] = edge_values[shape.backedge.b + slot];
        labels[slot] = phi_bindings[head.phi_first + slot];
        available[slot] = true;
    }
    let count = body.end - body.first - 1;
    var operations = 0;
    var simple_prefix = true;
    for offset in count {
        let index = body.first + offset;
        let node = tape[index];
        if !unrollable(node.op) { return false; }
        if node.op != Constant {
            operations++;
            if (node.op < Add || node.op > Multiply) || !integer_type(values[operand(node, 0)].ty) { simple_prefix = false; }
        }
        let info = instruction_info[index];
        let result = info.result as i64;
        var args = [0; 6];
        for ordinal in node.count {
            let value = operand(node, ordinal);
            if value >= prefix.values_count && !available[value - prefix.values_count] { return false; }
            args[ordinal] = value;
        }
        clones[offset] = LoopInstruction {
            node: node, args: args, result: result, ty: if result >= 0 { values[result].ty } else { 0 }, source: info.source
        };
        if result >= 0 { available[result - prefix.values_count] = true; }
    }
    for slot in head.phi_count {
        let value = carried[slot];
        if value >= prefix.values_count && !available[value - prefix.values_count] { return false; }
    }
    let prefix_peel = peel && !runtime_bound && simple_prefix && count <= LoopHoistSlots;
    if partial {
        // Leave tiny runtime loops alone when the remainder branch costs
        // more than the loop control saved on short inputs.
        if runtime_bound && operations < 3 { return false; }
        if operations > (if runtime_bound { 8 } else { 12 }) { return false; }
        // The doubled body runs up to an even trip count. Its original
        // iteration supplies the cloned iteration's input values.
        let tail = body.end - 1;
        let update = edge_values[shape.backedge.b + shape.index_slot];
        let body_id = values[update].block_id;
        invariant(tail + 1 == tape.len && shape.backedge.b + shape.backedge.c == edge_values.len);
        tape.resize(tail);
        instruction_info.resize(tail);
        edge_values.resize(shape.backedge.b);
        blocks[shape.backedge.a].inbound--;
        blocks[body_id].end = -1;
        current = body_id;
        if prefix_peel {
            let first_new = tape.len;
            clone_loop_iteration(prefix.values_count, clones[..count], carried[..head.phi_count], mapped);
            for row in tape.len - first_new {
                move_instruction_before(first_new + row, prefix.instructions + row, prefix.entry);
            }
            let arguments = tape[blocks[prefix.entry].end - 1].b;
            for slot in head.phi_count { edge_values[arguments + slot] = mapped[slot]; }
        } else if peel {
            let first_new = tape.len;
            let limit = if runtime_bound {
                let mask = constant(4294967294, token);
                append_instruction(BitAnd, Int, [shape.limit, mask], 0, 0, token)
            } else { scalar_constant(ty, end - 1, token) };
            tape[head.end - 2].b = limit as u32;
            for row in (if runtime_bound { 2 } else { 1 }) {
                move_instruction_before(first_new + row, prefix.instructions + row, prefix.entry);
            }
        }
        for slot in head.phi_count { mapped[slot] = carried[slot]; }
    } else { replace_loop(prefix); }
    let copies = if partial { 1 as u64 } else { trips };
    for iteration in copies {
        clone_loop_iteration(prefix.values_count, clones[..count], carried[..head.phi_count], mapped);
    }
    if partial {
        let first = edge_values.len;
        for slot in head.phi_count { edge_values.push(mapped[slot]); }
        append_instruction(Jump, 0, [], shape.backedge.a, first, clones[0].source, head.phi_count);
        if peel && !prefix_peel {
            peel_unrolled_tail(shape, done, clones[..count], carried[..head.phi_count], labels[..head.phi_count],
                               runtime_bound, token);
            return true;
        }
        return false; // Keep the loop and its original exit.
    }
    for slot in head.phi_count { bindings[labels[slot]].value = mapped[slot]; }
    return true;
}

fn byte_loop_length(value: i64, memory: i64) -> i64 {
    let index = values[value].definition;
    if index < 1 { return -1; }
    let load = tape[index];
    let check = tape[index - 1];
    if load.op != Load32 || load.a != 0 || load.b != memory || check.op != CheckNull { return -1; }
    let base = operand(load, 0);
    return if operand(check, 0) == base && byte_sequence(values[base].ty) { base } else { -1 };
}

fn hoist_byte_bound(prefix: LoopPrefix, head_id: i64) {
    let entry = prefix.instructions;
    let head = blocks[head_id];
    if head.first != entry + 1 || head.end - head.first < 3 { return; }
    let length = instruction_info[head.first + 1].result;
    if length < 0 { return; }
    let base = byte_loop_length(length, roots.len + 1);
    if base < 0 || base >= prefix.values_count { return; }
    var count = 2;
    let check = tape[head.first + 2];
    if check.op == CheckBounds && operand(check, 1) == length {
        // A checked byte address and its load travel with the guards. A
        // loop-carried index cannot be checked before the loop header.
        if head.end - head.first < 6 || operand(check, 0) >= prefix.values_count { return; }
        let address = tape[head.first + 3];
        let load = tape[head.first + 4];
        if address.op != ByteAddress || operand(address, 0) != base || operand(address, 1) != operand(check, 0) ||
           load.op != Load8 || values[operand(load, 0)].definition != head.first + 3 { return; }
        count = LoopHoistSlots;
    }
    // The entry jump always reaches this header, before any other effect.
    // Moving the checked prefix preserves even a zero-trip loop's checks.
    for row in count { move_instruction_before(entry + row + 1, entry + row, prefix.entry); }
}

fn hoist_loop_arithmetic(prefix: LoopPrefix, body_id: i64) {
    let body = blocks[body_id];
    let budget = min(4, LoopHoistSlots - (blocks[prefix.entry].end - prefix.instructions - 1));
    if body.first < 0 || tape.len - blocks[prefix.entry].end > 96 || budget <= 0 { return; }
    var moved = 0;
    for index in body.first..tape.len {
        let node = tape[index];
        let op = node.op;
        if (op < Add || op > Multiply) && op != BitAnd && op != BitOr && op != BitXor &&
           op != ShiftLeft && op != ShiftRight { continue; }
        let left = operand(node, 0);
        let right = operand(node, 1);
        if !integer_type(values[left].ty) ||
           (left >= prefix.values_count && values[left].block_id != prefix.entry) ||
           (right >= prefix.values_count && values[right].block_id != prefix.entry) { continue; }

        // Rotate the pure row just before the preheader jump. Operands and
        // edge arguments use stable value IDs, so only row offsets move.
        let entry = blocks[prefix.entry].end - 1;
        move_instruction_before(index, entry, prefix.entry);
        moved++;
        if moved == budget { break; }
    }
}

let WideByteSum = 512;

fn byte_loop_final_index(start: u64, length: i64, token: i64) -> i64 {
    if start == 0 { return length; }
    let initial = scalar_constant(Int, start, token);
    let shorter = append_instruction(Less, Bool, [length, initial], 0, 0, token);
    let state = snapshot(0);
    let empty = new_block();
    let nonempty = new_block();
    let join = value_join(state);
    branch(shorter, empty, nonempty, token);
    begin_block(empty);
    join_current(join, state, initial, token);
    begin_block(nonempty);
    join_current(join, state, length, token);
    begin_block(join);
    return result_phi(join);
}

fn vectorize_byte_loop(shape: CountedLoop, token: i64) -> bool {
    let prefix = shape.prefix;
    let head = shape.head;
    let body = shape.body;
    let start, known = known_bits(edge_values[shape.entry_jump.b + shape.index_slot]);
    if !known || (start != 0 && blocks.len + 3 > MaxFunctionBlocks) { return false; }
    let memory = roots.len + 1;
    let bytes = byte_loop_length(shape.limit, memory);
    if bytes < 0 || bytes >= prefix.values_count { return false; }
    let limit_index = values[shape.limit].definition;
    let hoisted = shape.limit < prefix.values_count;
    // The bound is either captured before entry or read from the same
    // immutable bytes by the loop header on every visit.
    for index in head.first..(head.end - 2) {
        if !hoisted && (index == limit_index || index == limit_index - 1) { continue; }
        if tape[index].op != Constant { return false; }
    }
    if !hoisted && (limit_index <= head.first || limit_index >= head.end - 2) { return false; }
    var modes = [0; LoopPhiLimit];
    var covered = [false; LoopBodyLimit];
    var reductions = 0;
    for slot in head.phi_count {
        let phi = phi_values[head.phi_first + slot];
        let ty = values[phi].ty;
        if ty != ByteType && ty != Int { continue; }
        let definition = values[edge_values[shape.backedge.b + slot]].definition;
        if definition < body.first || definition >= body.end - 1 { continue; }
        let add = tape[definition];
        if !byte_reduction(add.op) || (ty == Int && add.op != Add) { continue; }
        let left = operand(add, 0);
        let right = operand(add, 1);
        if left != phi && right != phi { continue; }
        let input = if left == phi { right } else { left };
        var read = values[input].definition;
        if ty == Int {
            if read < body.first || read >= definition || tape[read].op != ExtractLow32 ||
               values[operand(tape[read], 0)].ty != ByteType { continue; }
            covered[read - body.first] = true;
            read = values[operand(tape[read], 0)].definition;
        }
        if read < body.first || read >= definition || tape[read].op != Load8 { continue; }
        let load = tape[read];
        let address_index = values[operand(load, 0)].definition;
        if load.a != 4 || load.b != memory || address_index <= body.first || address_index >= read { return false; }
        let address = tape[address_index];
        let bounds = tape[address_index - 1];
        if address.op != ByteAddress || operand(address, 0) != bytes || operand(address, 1) != shape.index ||
           bounds.op != CheckBounds || operand(bounds, 0) != shape.index { return false; }
        let checked_length = operand(bounds, 1);
        if byte_loop_length(checked_length, memory) != bytes { return false; }
        let check_index = values[checked_length].definition;
        for row in [definition, read, address_index, address_index - 1, check_index, check_index - 1] {
            if row >= body.first { covered[row - body.first] = true; }
        }
        if reductions == 2 { return false; }
        reductions++;
        modes[slot] = if ty == Int { WideByteSum } else { add.op };
    }
    if reductions == 0 { return false; }
    let update_index = values[edge_values[shape.backedge.b + shape.index_slot]].definition;
    for index in body.first..(body.end - 1) {
        if covered[index - body.first] || index == update_index || tape[index].op == Constant { continue; }
        return false;
    }
    var initial = [-1; LoopPhiLimit];
    var labels = [-1; LoopPhiLimit];
    for slot in head.phi_count {
        if slot != shape.index_slot && modes[slot] == 0 &&
           edge_values[shape.backedge.b + slot] != phi_values[head.phi_first + slot] { return false; }
        initial[slot] = edge_values[shape.entry_jump.b + slot];
        labels[slot] = phi_bindings[head.phi_first + slot];
    }
    // The header's length check executes even on zero iterations. Inside
    // the loop, bytes are immutable and i is below that checked length.
    replace_loop(prefix);
    let limit = if hoisted { shape.limit } else { byte_length(bytes, token) };
    for slot in head.phi_count {
        let mode = modes[slot];
        if mode == 0 { continue; }
        let ty = if mode == WideByteSum { Int } else { ByteType };
        let reduction = append_instruction(ReduceBytes, ty, [bytes, limit], mode, start as i64, token);
        initial[slot] = append_instruction(if mode == WideByteSum { Add } else { mode }, ty,
                                           [initial[slot], reduction], 0, 0, token);
    }
    initial[shape.index_slot] = byte_loop_final_index(start, limit, token);
    for slot in head.phi_count { bindings[labels[slot]].value = initial[slot]; }
    return true;
}

let ByteCountBase = 256;
fn byte_count_reduction(mode: i64) -> bool { return mode >= ByteCountBase && mode < ByteCountBase + 256; }

fn constant_rows_except(item: BasicBlock, output: i64) -> bool {
    for row in item.first..(item.end - 1) {
        if row != output && tape[row].op != Constant { return false; }
    }
    return true;
}

fn vectorize_byte_count(prefix: LoopPrefix, head_id: i64, body_id: i64, done: i64, token: i64) -> bool {
    let head = blocks[head_id];
    let body = blocks[body_id];
    if head.phi_count != 2 || head.inbound != 2 || blocks[done].inbound != 1 ||
       head.end - head.first < 2 || body.end <= body.first { return false; }
    let branch = tape[head.end - 1];
    let test = tape[head.end - 2];
    if branch.op != Branch || branch.a != body_id || test.op != Less || test.a != 0 ||
       operand(branch, 0) != instruction_info[head.end - 2].result { return false; }
    let index = operand(test, 0);
    let index_slot = loop_slot(head, index);
    if index_slot < 0 || values[index].ty != Int { return false; }
    let sum_slot = 1 - index_slot;
    let sum = phi_values[head.phi_first + sum_slot];
    if values[sum].ty != Int { return false; }
    let entry = tape[prefix.instructions];
    let start, starts_at_constant = known_bits(edge_values[entry.b + index_slot]);
    if !starts_at_constant || (start != 0 && blocks.len + 3 > MaxFunctionBlocks) { return false; }
    let limit = operand(test, 1);
    let memory = roots.len + 1;
    let bytes = byte_loop_length(limit, memory);
    if bytes < 0 || bytes >= prefix.values_count { return false; }
    let length_row = values[limit].definition;
    let local_length = limit >= prefix.values_count;
    if local_length && (length_row <= head.first || length_row >= head.end - 2) { return false; }
    for row in head.first..(head.end - 2) {
        if tape[row].op != Constant && !(local_length && (row == length_row || row + 1 == length_row)) { return false; }
    }

    let predicate = tape[body.end - 1];
    if predicate.op != Branch || predicate.a == predicate.b { return false; }
    let equal_row = values[operand(predicate, 0)].definition;
    if equal_row < body.first || equal_row >= body.end - 1 { return false; }
    let equal = tape[equal_row];
    if equal.op != Equal { return false; }
    let left = operand(equal, 0);
    let right = operand(equal, 1);
    let needle_value = if definition(left).op == Constant { left } else { right };
    let needle, known = known_bits(needle_value);
    let read = values[if needle_value == left { right } else { left }].definition;
    if !known || needle > 255 || read < body.first || read >= equal_row { return false; }
    let load = tape[read];
    if load.op != Load8 || load.a != 4 || load.b != memory { return false; }
    let address = values[operand(load, 0)].definition;
    if address <= body.first || address >= read || tape[address].op != ByteAddress || tape[address - 1].op != CheckBounds ||
       operand(tape[address], 0) != bytes || operand(tape[address], 1) != index ||
       operand(tape[address - 1], 0) != index { return false; }
    let checked_length = operand(tape[address - 1], 1);
    if byte_loop_length(checked_length, memory) != bytes { return false; }
    let check = values[checked_length].definition;
    for row in body.first..(body.end - 1) {
        if tape[row].op != Constant && row != equal_row && row != read && row != address && row + 1 != address &&
           row != check && row + 1 != check { return false; }
    }

    let yes = blocks[predicate.a];
    let no = blocks[predicate.b];
    let hit = tape[yes.end - 1];
    let miss = tape[no.end - 1];
    if hit.op != Jump || miss.op != Jump || hit.a != miss.a { return false; }
    let latch = blocks[hit.a];
    let back = tape[latch.end - 1];
    if back.op != Jump || back.a != head_id || latch.inbound != 2 { return false; }
    let increment = edge_values[back.b + index_slot];
    let step = definition(increment);
    if step.op != Add || values[increment].block_id != hit.a { return false; }
    let old_index = if definition(operand(step, 0)).op == Constant { operand(step, 1) } else { operand(step, 0) };
    let index_input = loop_slot(latch, old_index);
    let sum_input = loop_slot(latch, edge_values[back.b + sum_slot]);
    if index_input < 0 || sum_input < 0 || induction_step(increment, old_index, latch) != 1 ||
       edge_values[hit.b + index_input] != index || edge_values[miss.b + index_input] != index ||
       edge_values[miss.b + sum_input] != sum { return false; }
    let update = edge_values[hit.b + sum_input];
    if induction_step(update, sum, yes) != 1 || !constant_rows_except(yes, values[update].definition) ||
       !constant_rows_except(no, -1) || !constant_rows_except(latch, values[increment].definition) { return false; }

    let initial = edge_values[entry.b + sum_slot];
    let index_binding = phi_bindings[head.phi_first + index_slot];
    let sum_binding = phi_bindings[head.phi_first + sum_slot];
    replace_loop(prefix);
    let length = if local_length { byte_length(bytes, token) } else { limit };
    let count = append_instruction(ReduceBytes, Int, [bytes, length], ByteCountBase + needle as i64, start as i64, token);
    bindings[sum_binding].value = append_instruction(Add, Int, [initial, count], 0, 0, token);
    bindings[index_binding].value = byte_loop_final_index(start, length, token);
    return true;
}
