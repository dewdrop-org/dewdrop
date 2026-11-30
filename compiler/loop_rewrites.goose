// Match a single-entry, single-latch while loop while its SSA region is
// still the last region in the function. Replacements reuse the entry block.
let UnrollLimit = 8;
let LoopValueLimit = 96;
let LoopPhiLimit = 32;
let LoopBodyLimit = 24;

struct LoopPrefix {
    entry: i64, instructions: i64, values_count: i64, blocks_count: i64,
    operands: i64, edges: i64, phis: i64
}

fn loop_prefix() -> LoopPrefix {
    return LoopPrefix {
        entry: current, instructions: tape.len, values_count: values.len,
        blocks_count: blocks.len, operands: inputs.len, edges: edge_values.len, phis: phi_values.len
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

fn optimize_while(prefix: LoopPrefix, head_id: i64, body_id: i64, done: i64, token: i64) -> bool {
    if current >= 0 || blocks.len != prefix.blocks_count + 4 { return false; }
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
    if slot < 0 || (ty != Int && ty != Signed) || compare.a != (if ty == Signed { 1 } else { 0 }) {
        return false;
    }
    let step = induction_step(edge_values[back.b + slot], index, body);
    let shape = CountedLoop {
        prefix: prefix, head: head, body: body, entry_jump: entry, backedge: back,
        index: index, index_slot: slot, limit: operand(compare, 1)
    };
    if ty == Int && step != 0 && remove_empty_loop(shape, step, compare.op == LessEqual, token) { return true; }
    if step != 1 || compare.op != Less { return false; }
    if ty == Int && vectorize_byte_loop(shape, token) { return true; }
    return unroll_loop(shape);
}

fn remove_empty_loop(shape: CountedLoop, step: u64, inclusive: bool, token: i64) -> bool {
    let start, known_start = known_bits(edge_values[shape.entry_jump.b + shape.index_slot]);
    if !known_start { return false; }
    let limit, known_limit = known_bits(shape.limit);
    let use_bound = start == 0 && step == 1 && !inclusive && shape.limit < shape.prefix.values_count;
    if !use_bound && !known_limit { return false; }
    var exit = start;
    if !use_bound {
        let target = limit + (if inclusive { 1 as u64 } else { 0 });
        if start < target { exit += ((target - start + step - 1) / step) * step; }
        if exit > 4294967295 { return false; }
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
    entry_values[shape.index_slot] = if use_bound { shape.limit } else { scalar_constant(Int, exit, token) };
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

fn unroll_loop(shape: CountedLoop) -> bool {
    let prefix = shape.prefix;
    let head = shape.head;
    let body = shape.body;
    let start, known_start = known_bits(edge_values[shape.entry_jump.b + shape.index_slot]);
    let end, known_end = known_bits(shape.limit);
    if !known_start || !known_end || (values[shape.index].ty == Signed && (start > 2147483647 || end > 2147483647)) {
        return false;
    }
    let trips = if start < end { end - start } else { 0 };
    let partial = trips > UnrollLimit;
    if partial && (trips & 1 != 0 || head.phi_count > 8) { return false; }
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
    for offset in count {
        let index = body.first + offset;
        let node = tape[index];
        if !unrollable(node.op) { return false; }
        if node.op != Constant { operations++; }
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
    if partial {
        if operations > 12 { return false; }
        // An even number of trips makes every second copy executable. The
        // original body runs first and supplies the cloned body's inputs.
        for slot in head.phi_count { mapped[slot] = carried[slot]; }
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
    } else { replace_loop(prefix); }
    var next = [-1; LoopPhiLimit];
    let copies = if partial { 1 as u64 } else { trips };
    for iteration in copies {
        for offset in count {
            let instruction = clones[offset];
            var args = [0; 6];
            let node = instruction.node;
            for ordinal in node.count { args[ordinal] = loop_value(instruction.args[ordinal], prefix.values_count, mapped); }
            let result = append_instruction(node.op, instruction.ty, args[..node.count], node.a, node.b, instruction.source);
            if result >= 0 { mapped[instruction.result - prefix.values_count] = result; }
        }
        for slot in head.phi_count { next[slot] = loop_value(carried[slot], prefix.values_count, mapped); }
        for slot in head.phi_count { mapped[slot] = next[slot]; }
    }
    if partial {
        let first = edge_values.len;
        for slot in head.phi_count { edge_values.push(mapped[slot]); }
        append_instruction(Jump, 0, [], shape.backedge.a, first, clones[0].source, head.phi_count);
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
    // The null check was the header's first effect. Preserve its position
    // relative to the entry and run it once even when the body never runs.
    let entry_jump = tape[entry];
    let entry_info = instruction_info[entry];
    tape[entry] = tape[entry + 1];
    tape[entry + 1] = tape[entry + 2];
    tape[entry + 2] = entry_jump;
    instruction_info[entry] = instruction_info[entry + 1];
    instruction_info[entry + 1] = instruction_info[entry + 2];
    instruction_info[entry + 2] = entry_info;
    values[length].definition = entry + 1;
    values[length].block_id = prefix.entry;
    blocks[prefix.entry].end += 2;
    blocks[head_id].first += 2;
}

fn hoist_loop_arithmetic(prefix: LoopPrefix, body_id: i64) {
    if blocks.len != prefix.blocks_count + 4 || blocks[prefix.entry].end != prefix.instructions + 1 { return; }
    let body = blocks[body_id];
    if body.end <= body.first || body.end - blocks[prefix.entry].end > 96 { return; }
    var moved = 0;
    for index in body.first..(body.end - 1) {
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
        let info = instruction_info[index];
        var cursor = index;
        while cursor > entry {
            tape[cursor] = tape[cursor - 1];
            let previous = instruction_info[cursor - 1];
            instruction_info[cursor] = previous;
            if previous.result >= 0 { values[previous.result].definition = cursor; }
            cursor--;
        }
        tape[entry] = node;
        instruction_info[entry] = info;
        values[info.result].definition = entry;
        values[info.result].block_id = prefix.entry;
        for id in prefix.entry..blocks.len {
            let item = blocks[id];
            if item.first > entry && item.first <= index { blocks[id].first++; }
            if item.end > entry && item.end <= index { blocks[id].end++; }
        }
        moved++;
        if moved == 2 { break; }
    }
}

fn vectorize_byte_loop(shape: CountedLoop, token: i64) -> bool {
    let prefix = shape.prefix;
    let head = shape.head;
    let body = shape.body;
    let start, known = known_bits(edge_values[shape.entry_jump.b + shape.index_slot]);
    if !known || start != 0 { return false; }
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
    var sum_slot = -1;
    var sum_index = -1;
    var load_index = -1;
    for slot in head.phi_count {
        let phi = phi_values[head.phi_first + slot];
        if values[phi].ty != ByteType { continue; }
        let definition = values[edge_values[shape.backedge.b + slot]].definition;
        if definition < body.first || definition >= body.end - 1 { continue; }
        let add = tape[definition];
        if !byte_reduction(add.op) { continue; }
        let left = operand(add, 0);
        let right = operand(add, 1);
        if left != phi && right != phi { continue; }
        let read = values[if left == phi { right } else { left }].definition;
        if read < body.first || read >= definition || tape[read].op != Load8 { continue; }
        if sum_slot >= 0 { return false; }
        sum_slot = slot;
        sum_index = definition;
        load_index = read;
    }
    if sum_slot < 0 { return false; }
    let load = tape[load_index];
    let address_index = values[operand(load, 0)].definition;
    if load.a != 4 || load.b != memory || address_index <= body.first || address_index >= load_index { return false; }
    let address = tape[address_index];
    let bounds = tape[address_index - 1];
    if address.op != ByteAddress || operand(address, 0) != bytes || operand(address, 1) != shape.index ||
       bounds.op != CheckBounds || operand(bounds, 0) != shape.index { return false; }
    let checked_length = operand(bounds, 1);
    if byte_loop_length(checked_length, memory) != bytes { return false; }
    let check_index = values[checked_length].definition;
    let update_index = values[edge_values[shape.backedge.b + shape.index_slot]].definition;
    for index in body.first..(body.end - 1) {
        if index == sum_index || index == load_index || index == address_index || index == address_index - 1 ||
           index == check_index || index == check_index - 1 || index == update_index ||
           tape[index].op == Constant { continue; }
        return false;
    }
    var initial = [-1; LoopPhiLimit];
    var labels = [-1; LoopPhiLimit];
    for slot in head.phi_count {
        if slot != shape.index_slot && slot != sum_slot &&
           edge_values[shape.backedge.b + slot] != phi_values[head.phi_first + slot] { return false; }
        initial[slot] = edge_values[shape.entry_jump.b + slot];
        labels[slot] = phi_bindings[head.phi_first + slot];
    }
    // The header's length check executes even on zero iterations. Inside
    // the loop, bytes are immutable and i is below that checked length.
    let operation = tape[sum_index].op;
    replace_loop(prefix);
    let limit = if hoisted { shape.limit } else { byte_length(bytes, token) };
    let reduction = append_instruction(ReduceBytes, ByteType, [bytes, limit], operation, 0, token);
    let total = append_instruction(operation, ByteType, [initial[sum_slot], reduction], 0, 0, token);
    initial[shape.index_slot] = limit;
    initial[sum_slot] = total;
    for slot in head.phi_count { bindings[labels[slot]].value = initial[slot]; }
    return true;
}
