// The emitter folds only pure operations and guards proven to succeed.
// Definitions and value IDs remain stable for the checked block graph.
let Removed = 0;
var optimized_tape: InstructionNode[>..<] = [];
var dead_nodes: bool[>..<] = [];
var live_values: bool[>..<] = [];
var phi_positions: i64[>..<] = [];
var pending_values: i64[>..<] = [];

struct ObjectSlots { eligible: bool = true, cross_block: bool = false, read: u64[4] = [0; 4] }
var object_plans: ObjectSlots[>..<] = [];
var object_plan_index: i64[>..<] = [];
var slot_definitions = dictionary<i64, i64> {};
var forwarded_loads: i32[>..<] = [];
var elided_copies: bool[>..<] = [];
var overwritten_stores: bool[>..<] = [];

recursive fn overwrites_slot(index: i64, owner: i64, slot: i64, budget: i64&) -> bool {
    var row = index;
    while row < tape.len && budget > 0 {
        budget--;
        let node = tape[row];
        if node.op == Call || node.op == Return || node.op == Unreachable { return false; }
        if node.op == Branch {
            let yes = blocks[node.a].first;
            let no = blocks[node.b].first;
            return yes > row && no > row && overwrites_slot(yes, owner, slot, budget) &&
                   overwrites_slot(no, owner, slot, budget);
        }
        if node.op == Jump {
            let next = blocks[node.a].first;
            if next <= row { return false; }
            for arg in node.c { if edge_values[node.b + arg] == owner { return false; } }
            row = next;
            continue;
        }
        for operand_index in node.count {
            if operand(node, operand_index) != owner { continue; }
            if operand_index != 0 || (node.op != SlotLoad && node.op != SlotStore) { return false; }
            if node.a == slot {
                return node.op == SlotStore && operand(node, 1) != owner;
            }
        }
        row++;
    }
    return false;
}

fn overwritten_slot_store(node: InstructionNode, index: i64) -> bool {
    let owner = operand(node, 0);
    let object = values[owner];
    if object.definition < 0 || index >= blocks[object.block_id].end { return false; }
    let allocation = tape[object.definition];
    if allocation.op != ObjectAlloc || allocation.b != 0 || allocation.c != 0 { return false; }
    for row in (object.definition + 1)..index {
        let earlier = tape[row];
        if earlier.op == Call { return false; }
        for arg in earlier.count {
            if operand(earlier, arg) == owner && (arg != 0 || (earlier.op != SlotLoad && earlier.op != SlotStore)) { return false; }
        }
    }
    var budget = 128;
    return operand(node, 1) != owner && overwrites_slot(index + 1, owner, node.a, budget);
}

recursive fn copied_word(owner: i64, slot: i64, block_id: i64, before: i64, depth: i64, forward_cfg: bool) -> i64 {
    let allocation = values[owner].definition;
    if depth == 4 || allocation < 0 || before <= allocation || before - allocation > 256 { return -1; }
    let home = values[owner].block_id;
    if home != block_id && (depth == 0 || !forward_cfg || home != 0) { return -1; }
    let fresh = tape[allocation];
    if fresh.op != ObjectAlloc || fresh.b != 0 || fresh.c != 0 || slot >= fresh.a { return -1; }
    var index = before;
    var result = -1;
    var reached_write = false;
    while index > allocation + 1 {
        index--;
        let node = tape[index];
        if node.op == Call && node.a != rt_region { return -1; }
        for input in node.count {
            if operand(node, input) != owner { continue; }
            if node.op == SlotStore && input == 0 {
                if !reached_write && node.a == slot {
                    if index >= blocks[home].end { return -1; }
                    result = if depth != 0 { operand(node, 1) } else { -1 };
                    reached_write = true;
                }
            } else if node.op == Call && node.a == rt_region && (input == 0 || input == 2) {
                if !reached_write && input == 0 {
                    let start, start_known = known_bits(operand(node, 1));
                    let words, words_known = known_bits(operand(node, 4));
                    if !start_known || !words_known { return -1; }
                    if start <= slot as u64 && (slot as u64) - start < words {
                        if index >= blocks[home].end { return -1; }
                        let origin, origin_known = known_bits(operand(node, 3));
                        if !origin_known || origin > 255 { return -1; }
                        result = copied_word(operand(node, 2), (origin + (slot as u64) - start) as i64,
                                             home, index, depth + 1, forward_cfg);
                        reached_write = true;
                    }
                }
            } else if node.op != SlotLoad || input != 0 { return -1; }
        }
    }
    return result;
}

fn forward_edges_only() -> bool {
    for node, index in tape {
        if (node.op == Jump || node.op == Branch) && blocks[node.a].first <= index { return false; }
        if node.op == Branch && blocks[node.b].first <= index { return false; }
    }
    return true;
}

struct RegionExtent { offset: u64 = 0, origin: u64 = 0, words: u64 = 0, valid: bool = false }

fn fixed_region_extent(copy: InstructionNode, index: i64) -> RegionExtent {
    let dest = operand(copy, 0);
    let source = operand(copy, 2);
    let target = values[dest];
    let origin = values[source];
    if instruction_info[index].result >= 0 || target.definition < 0 || origin.definition < 0 ||
       target.block_id != origin.block_id || index >= blocks[target.block_id].end { return RegionExtent {}; }
    let dest_alloc = tape[target.definition];
    let source_alloc = tape[origin.definition];
    if dest_alloc.op != ObjectAlloc || dest_alloc.b != 0 || dest_alloc.c != 0 ||
       source_alloc.op != ObjectAlloc || source_alloc.b != 0 || source_alloc.c != 0 { return RegionExtent {}; }
    let offset, offset_known = known_bits(operand(copy, 1));
    let start, start_known = known_bits(operand(copy, 3));
    let words, words_known = known_bits(operand(copy, 4));
    if !offset_known || !start_known || !words_known || offset > dest_alloc.a || start > source_alloc.a ||
       words > dest_alloc.a - offset || words > source_alloc.a - start { return RegionExtent {}; }
    // Both handles remain valid and keep their original extents in this
    // interval. The allocation checks stay even when the copy is dropped.
    for row in (min(target.definition, origin.definition) + 1)..index {
        let node = tape[row];
        if node.op == Call && node.a != rt_region { return RegionExtent {}; }
    }
    return RegionExtent { offset: offset, origin: start, words: words, valid: true };
}

fn trim_region_copies() -> bool {
    if tape.len > 256 { return false; }
    var changed = false;
    for copy, index in tape {
        if copy.op != Call || copy.a != rt_region || operand(copy, 0) == operand(copy, 2) { continue; }
        let extent = fixed_region_extent(copy, index);
        if !extent.valid || extent.words < 2 { continue; }
        let dest = operand(copy, 0);
        let offset = operand(copy, 1);
        let origin = operand(copy, 3);
        let words = operand(copy, 4);
        if offset == origin || offset == words || origin == words || definition(offset).op != Constant ||
           definition(origin).op != Constant || definition(words).op != Constant { continue; }
        var first = extent.words;
        var end = 0 as u64;
        var safe = true;
        for node, row in tape {
            if row == index { continue; }
            for input in node.count {
                let value = operand(node, input);
                if value == offset || value == origin || value == words { safe = false; break; }
                if value != dest { continue; }
                if input != 0 || (node.op != SlotLoad && node.op != SlotStore) { safe = false; break; }
                if node.op == SlotLoad && node.a >= extent.offset && node.a - extent.offset < extent.words {
                    let slot = node.a - extent.offset;
                    first = min(first, slot);
                    end = max(end, slot + 1);
                }
            }
            if !safe { break; }
        }
        if !safe || end <= first || end - first == extent.words { continue; }
        for value in edge_values {
            if value == dest || value == offset || value == origin || value == words { safe = false; break; }
        }
        if !safe { continue; }
        tape[values[offset].definition] = constant_node(extent.offset + first);
        tape[values[origin].definition] = constant_node(extent.origin + first);
        tape[values[words].definition] = constant_node(end - first);
        changed = true;
    }
    return changed;
}

fn unused_region_copy(copy: InstructionNode, index: i64) -> bool {
    if !fixed_region_extent(copy, index).valid { return false; }
    let dest = operand(copy, 0);
    for node, row in tape {
        if row == index || elided_copies[row] { continue; }
        for input in node.count {
            if operand(node, input) != dest { continue; }
            if input != 0 || (node.op != SlotStore && (node.op != SlotLoad || forwarded_loads[row] < 0)) {
                return false;
            }
        }
    }
    for value in edge_values { if value == dest { return false; } }
    return true;
}

fn plan_unused_region_copies() {
    if tape.len > 256 { return; }
    elided_copies.resize(tape.len, false);
    var index = tape.len;
    while index > 0 {
        index--;
        let node = tape[index];
        if node.op == Call && node.a == rt_region { elided_copies[index] = unused_region_copy(node, index); }
    }
}

fn plan_object_slots() {
    object_plans.resize(0);
    object_plan_index.resize(0);
    forwarded_loads.resize(0);
    elided_copies.resize(0);
    overwritten_stores.resize(0);
    for node, index in tape {
        if node.op == ObjectAlloc && node.b == 0 && node.c == 0 {
            if object_plans.len == 0 { object_plan_index.resize(values.len, -1); }
            object_plan_index[instruction_info[index].result] = object_plans.len;
            object_plans.push(ObjectSlots {});
        }
    }
    if object_plans.len == 0 { return; }
    if tape.len <= 256 {
        overwritten_stores.resize(tape.len, false);
        for node, row in tape {
            if node.op == SlotStore { overwritten_stores[row] = overwritten_slot_store(node, row); }
        }
    }
    var has_call = false;
    var has_region = false;
    for node, index in tape {
        if node.op == Call && !scratch_call(node, index) {
            has_call = true;
            if node.a == rt_region { has_region = true; break; }
        }
    }
    for item, block_id in blocks {
        if item.first < 0 { continue; }
        var last_call = item.first - 1;
        for index in item.first..item.end {
            let node = tape[index];
            if node.op == Call { last_call = index; }
            for input_index in node.count {
                let owner = operand(node, input_index);
                let plan = object_plan_index[owner];
                if plan < 0 { continue; }
                let original_block = values[owner].block_id == block_id;
                // A call may change the allocation's lifetime. Cross-block
                // forwarding only uses writes from the dominating owner block.
                if input_index != 0 || (node.op != SlotLoad && node.op != SlotStore) ||
                   (original_block && values[owner].definition <= last_call) ||
                   (!original_block && (node.op != SlotLoad || has_call)) {
                    object_plans[plan].eligible = false;
                } else if !original_block { object_plans[plan].cross_block = true; }
            }
        }
    }
    for owner in edge_values {
        let plan = object_plan_index[owner];
        if plan >= 0 { object_plans[plan].eligible = false; }
    }
    // Each eligible allocation has its own slot definitions. Connecting a
    // load to its reaching store also lets DCE remove unobserved storage.
    let forward_cfg = has_region && forward_edges_only();
    slot_definitions.clear();
    forwarded_loads.resize(tape.len, -1);
    for node, index in tape {
        if node.op != SlotLoad && node.op != SlotStore { continue; }
        let owner = operand(node, 0);
        let plan = object_plan_index[owner];
        if plan < 0 { continue; }
        if !object_plans[plan].eligible {
            if has_region && node.op == SlotLoad {
                let stored = copied_word(owner, node.a, values[instruction_info[index].result].block_id, index, 0, forward_cfg);
                if stored >= 0 && values[stored].ty == values[instruction_info[index].result].ty {
                    forwarded_loads[index] = stored as i32;
                }
            }
            continue;
        }
        let slot = owner * 256 + node.a;
        if node.op == SlotStore {
            slot_definitions.insert(slot, operand(node, 1));
        } else {
            let stored = slot_definitions.get(slot);
            if stored && values[stored].ty == values[instruction_info[index].result].ty {
                forwarded_loads[index] = stored as i32;
            } else {
                object_plans[plan].read[node.a >> 6] |= (1 as u64) << (node.a & 63);
            }
        }
    }
    if has_region { plan_unused_region_copies(); }
}

fn slot_definition(index: i64) -> i64 {
    return if forwarded_loads.len != 0 { forwarded_loads[index] } else { -1 };
}

fn constant_node(bits: u64) -> InstructionNode {
    return InstructionNode { op: Constant, count: 0, a: bits as! u32, b: (bits >> 32) as u32, c: 0 };
}

fn rank_slots(slots: ObjectSlots, end: i64) -> u32 {
    var count: u32 = 0;
    for word in (end + 63) >> 6 {
        let remaining = end - word * 64;
        var bits = slots.read[word];
        if remaining < 64 { bits &= ((1 as u64) << remaining) - 1; }
        while bits != 0 { bits &= bits - 1; count++; }
    }
    return count;
}

fn compact_object_access(node: InstructionNode, result: i64) -> InstructionNode {
    if object_plans.len == 0 { return node; }
    let owner = if node.op == ObjectAlloc { result } else { operand(node, 0) };
    let index = object_plan_index[owner];
    if index < 0 { return node; }
    let plan = object_plans[index];
    if !plan.eligible { return node; }
    // Keep the original capacity check and storage for cross-block owners.
    if plan.cross_block { return node; }
    // Keep the allocation, even for zero words, to preserve capacity traps.
    if node.op == SlotStore && plan.read[node.a >> 6] & (1 as u64) << (node.a & 63) == 0 {
        return removed_node();
    }
    var rewritten = node;
    rewritten.a = rank_slots(plan, node.a);
    return rewritten;
}

fn known_bits(value: i64) -> u64, bool {
    let definition = values[value].definition;
    if definition < 0 || tape[definition].op != Constant { return 0, false; }
    return constant_bits(tape[definition]), true;
}

fn known_folded_bits(value: i64) -> u64, bool {
    let fact = flow_facts[value];
    return fact.bits, fact.kind == FlowConstant;
}

fn emitted_node(index: i64) -> InstructionNode {
    if dead_nodes[index] { return removed_node(); }
    return optimized_tape[index];
}

fn removed_node() -> InstructionNode {
    return InstructionNode { op: Removed, count: 0, a: 0, b: 0, c: 0 };
}

fn integer_mask(ty: i64) -> u64 {
    if wide_scalar(ty) { return 18446744073709551615; }
    return if ty == ByteType { 255 } else { 4294967295 };
}

fn signed_bits(ty: i64, bits: u64) -> i64 {
    return if wide_scalar(ty) { bits as! i64 } else { bits as! i32 };
}

fn signed_minimum(ty: i64) -> u64 {
    return if wide_scalar(ty) { 1 as u64 << 63 } else { 1 as u64 << 31 };
}

fn compare_values<T>(op: i64, left: T, right: T) -> bool {
    return match op {
        Equal => left == right, NotEqual => left != right,
        Less => left < right, LessEqual => left <= right,
        Greater => left > right, _ => left >= right
    };
}

fn float_math<T>(op: i64, left: T, right: T) -> T {
    return match op { Add => left + right, Subtract => left - right, Multiply => left * right, _ => left / right };
}

fn fp_fraction_bits(ty: i64) -> i64 { return if ty == Float32 { 23 } else { 52 }; }
fn fp_max_exponent(ty: i64) -> u64 { return if ty == Float32 { 255 } else { 2047 }; }

fn fp_exponent(ty: i64, bits: u64) -> u64 {
    return (bits >> fp_fraction_bits(ty)) & fp_max_exponent(ty);
}

fn fp_comparable(ty: i64, bits: u64) -> bool {
    let exponent = fp_exponent(ty, bits);
    let fraction = bits & ((1 as u64 << fp_fraction_bits(ty)) - 1);
    return (exponent != 0 && exponent != fp_max_exponent(ty)) || fraction == 0;
}

// Represent a small normal value exactly as integer units of 1/256. This
// conservative proof avoids depending on the caller's MXCSR rounding, DAZ,
// FTZ, or exception flags. All accepted exact results are normal and nonzero.
fn fp_units(ty: i64, bits: u64) -> i64, bool {
    let fraction_bits = fp_fraction_bits(ty);
    let exponent = fp_exponent(ty, bits);
    if exponent == 0 || exponent == fp_max_exponent(ty) { return 0, false; }
    let bias = (fp_max_exponent(ty) >> 1) as i64;
    let shift = (exponent as i64) - bias - fraction_bits + 8;
    if shift > 0 || shift < -fraction_bits { return 0, false; }
    let significand = (bits & ((1 as u64 << fraction_bits) - 1)) | (1 as u64 << fraction_bits);
    let units = significand >> -shift;
    if units > 16777216 || (units << -shift) != significand { return 0, false; }
    let negative = bits & signed_minimum(ty) != 0;
    return if negative { -(units as i64) } else { units as i64 }, true;
}

fn exact_native_float(op: i64, ty: i64, left: u64, right: u64) -> bool {
    if op >= Equal && op <= GreaterEqual { return fp_comparable(ty, left) && fp_comparable(ty, right); }
    let l, valid_left = fp_units(ty, left);
    let r, valid_right = fp_units(ty, right);
    if !valid_left || !valid_right { return false; }
    var numerator = 0;
    if op == Add { numerator = l + r; }
    else if op == Subtract { numerator = l - r; }
    else if op == Multiply { numerator = l * r; }
    else {
        let scaled = l * 256;
        numerator = scaled / r;
        if numerator * r != scaled { return false; }
    }
    if numerator == 0 { return false; } // Cancellation can change the sign of zero.
    while numerator & 1 == 0 { numerator >>= 1; }
    let max_significand = 1 << (fp_fraction_bits(ty) + 1);
    return numerator > -max_significand && numerator < max_significand;
}

fn fold_float(op: i64, ty: i64, left: u64, right: u64) -> u64 {
    let comparing = op >= Equal && op <= GreaterEqual;
    if ty == Float32 {
        let l = binary::f32_of_bits(left as! u32);
        let r = binary::f32_of_bits(right as! u32);
        if comparing { return if compare_values(op, l, r) { 1 } else { 0 }; }
        return binary::bits_of_f32(float_math(op, l, r));
    }
    let l = binary::f64_of_bits(left);
    let r = binary::f64_of_bits(right);
    if comparing { return if compare_values(op, l, r) { 1 } else { 0 }; }
    return binary::bits_of_f64(float_math(op, l, r));
}

fn fold_integer(op: i64, ty: i64, signed: bool, left: u64, right: u64) -> u64, bool {
    let mask = integer_mask(ty);
    let shift = (right & (if wide_scalar(ty) { 63 } else if ty == ByteType { 7 } else { 31 })) as i64;
    if op == Divide || op == Remainder {
        if right == 0 { return 0, false; }
        if signed && left == signed_minimum(ty) && right == mask { return 0, op == Remainder; }
        if signed {
            let l = signed_bits(ty, left);
            let r = signed_bits(ty, right);
            // Goose's % is Euclidean. The emitted remainder truncates toward zero.
            let quotient = l / r;
            return ((if op == Divide { quotient } else { l - quotient * r }) as! u64) & mask, true;
        }
        return if op == Divide { left / right } else { left % right }, true;
    }
    let result = match op {
        Add => left + right,
        Subtract => left - right,
        Multiply => left * right,
        BitAnd => left & right,
        BitOr => left | right,
        BitXor => left ^ right,
        ShiftLeft => left << shift,
        ShiftRight => if signed { (signed_bits(ty, left) >> shift) as! u64 } else { left >> shift },
        _ => block {
            let test = if signed { compare_values(op, signed_bits(ty, left), signed_bits(ty, right)) }
                       else { compare_values(op, left, right) };
            if test { 1 as u64 } else { 0 as u64 }
        }
    };
    return result & mask, true;
}

fn fold_power(node: InstructionNode) -> u64, bool {
    let base, base_known = known_folded_bits(operand(node, 0));
    let exponent, exponent_known = known_folded_bits(operand(node, 1));
    let mode, mode_known = known_folded_bits(operand(node, 2));
    if !base_known || !exponent_known || !mode_known { return 0, false; }
    let ty = values[operand(node, 0)].ty;
    if mode != 0 && signed_bits(ty, exponent) < 0 { return 0, false; }
    var power = base;
    var count = exponent;
    var result: u64 = 1;
    while count != 0 {
        if count & 1 != 0 { result *= power; }
        power *= power;
        count >>= 1;
    }
    return result & integer_mask(ty), true;
}

fn folded_memory(node: InstructionNode) -> u64, bool {
    let input = operand(node, 0);
    if node.op == Load32 && node.a == 0 && node.b == roots.len + 1 && byte_sequence(values[input].ty) {
        let offset = flow_literal(input);
        if offset >= 0 { return literal_length(offset) as u64, true; }
        let ty = values[input].ty;
        // The original null check remains required unless separately proven.
        if byte_array(ty) { return (ty - ByteArrayBase) as u64, true; }
    } else if node.op == Load8 && node.a == 4 && node.b == roots.len + 1 {
        let address = definition(input);
        if address.op == ByteAddress {
            let offset = flow_literal(operand(address, 0));
            let index, known = known_folded_bits(operand(address, 1));
            if offset >= 0 && known && index < (literal_length(offset) as u64) {
                return literal_data[offset + 4 + (index as i64)], true;
            }
        }
    }
    return 0, false;
}

fn folded_bits(node: InstructionNode) -> u64, bool {
    if node.op == Load8 || node.op == Load32 { return folded_memory(node); }
    if node.op == Call && (node.a == rt_power || node.a == rt_power64) { return fold_power(node); }
    let binary_op = (node.op >= Add && node.op <= GreaterEqual) ||
                    node.op == BitAnd || node.op == BitOr || node.op == BitXor ||
                    node.op == ShiftLeft || node.op == ShiftRight || node.op == Divide || node.op == Remainder;
    if !binary_op && node.op != Negate && node.op != ExtractLow32 && node.op != ExtractHigh32 &&
       node.op != Float32FromBits && node.op != Join64 && node.op != IsNull { return 0, false; }
    let input = operand(node, 0);
    let ty = values[input].ty;
    if node.op == IsNull && flow_non_null(input) { return 0, true; }
    let left, known_left = known_folded_bits(input);
    if !known_left { return 0, false; }
    if node.op == IsNull { return if left == 0 { 1 } else { 0 }, true; }
    if node.op == ExtractLow32 || node.op == Float32FromBits { return left & 0xffffffff, true; }
    if node.op == ExtractHigh32 { return left >> 32, true; }
    if node.op == Negate {
        if float_type(ty) { return left ^ signed_minimum(ty), true; }
        return (0 - left) & integer_mask(ty), true;
    }
    let right, known_right = known_folded_bits(operand(node, 1));
    if !known_right { return 0, false; }
    if node.op == Join64 { return left | right << 32, true; }
    if float_type(ty) {
        if native_target && !exact_native_float(node.op, ty, left, right) { return 0, false; }
        return fold_float(node.op, ty, left, right), true;
    }
    return fold_integer(node.op, ty, node.a == 1, left, right);
}

struct KnownBits { zero: u64, one: u64 }
var known_bits_facts: KnownBits[>..<] = [];

fn join_bits(left: KnownBits, right: KnownBits) -> KnownBits {
    return KnownBits { zero: left.zero & right.zero, one: left.one & right.one };
}

fn analysis_bits(value: i64, use_flow: bool) -> u64, bool {
    if use_flow { return known_folded_bits(value); }
    return known_bits(value);
}

fn node_known_bits(node: InstructionNode, ty: i64, use_flow: bool) -> KnownBits {
    let mask = integer_mask(ty);
    if node.op == Load8 { return KnownBits { zero: ~(255 as u64), one: 0 }; }
    if node.op == Load16 { return KnownBits { zero: ~(65535 as u64), one: 0 }; }
    if node.op == Rebrand {
        let input = known_bits_facts[operand(node, 0)];
        return KnownBits { zero: input.zero | ~mask, one: input.one & mask };
    }
    if node.op == BitAnd || node.op == BitOr || node.op == BitXor {
        let left = known_bits_facts[operand(node, 0)];
        let right = known_bits_facts[operand(node, 1)];
        if node.op == BitAnd { return KnownBits { zero: left.zero | right.zero, one: left.one & right.one }; }
        if node.op == BitOr { return KnownBits { zero: left.zero & right.zero, one: left.one | right.one }; }
        return KnownBits {
            zero: (left.zero & right.zero) | (left.one & right.one),
            one: (left.zero & right.one) | (left.one & right.zero)
        };
    }
    if node.op == ShiftLeft || node.op == ShiftRight {
        let left = known_bits_facts[operand(node, 0)];
        let bits, known = analysis_bits(operand(node, 1), use_flow);
        if known {
            let width = if wide_scalar(ty) { 64 } else if ty == ByteType { 8 } else { 32 };
            let shift = bits & ((width - 1) as u64);
            if node.op == ShiftLeft {
                return KnownBits { zero: (left.zero << shift) | ((1 as u64 << shift) - 1) | ~mask,
                                   one: (left.one << shift) & mask };
            }
            let sign = signed_minimum(ty);
            let high = mask & ~(mask >> shift);
            let zero_fill = if node.a == 0 || left.zero & sign != 0 { high } else { 0 as u64 };
            let one_fill = if node.a != 0 && left.one & sign != 0 { high } else { 0 as u64 };
            return KnownBits { zero: ((left.zero & mask) >> shift) | zero_fill | ~mask,
                               one: (left.one >> shift) | one_fill };
        }
    }
    return KnownBits { zero: ~mask, one: 0 };
}

fn estimate_known_bits(use_flow: bool) {
    known_bits_facts.resize(values.len, KnownBits { zero: 0, one: 0 });
    for value, index in values {
        let bits, known = analysis_bits(index, use_flow);
        known_bits_facts[index] = if known { KnownBits { zero: ~bits, one: bits } }
                                 else { KnownBits { zero: ~integer_mask(value.ty), one: 0 } };
    }
    // Unknown backedge inputs initially contribute no facts. Bound the
    // analysis cost by accepting only information established in four visits.
    for pass in 4 {
        var changing = false;
        for item, block_id in blocks {
            if item.first < 0 || (use_flow && !executable_blocks[block_id]) { continue; }
            for slot in item.phi_count {
                let value = phi_values[item.phi_first + slot];
                if !integer_type(values[value].ty) || (use_flow && flow_facts[value].kind == FlowConstant) { continue; }
                var merged = KnownBits { zero: ~(0 as u64), one: ~(0 as u64) };
                var edge = dominators[block_id].first_predecessor;
                var has_input = false;
                while edge >= 0 {
                    let source = predecessors[edge].block_id;
                    if !use_flow || executable_edge(source, block_id) {
                        let jump = tape[blocks[source].end - 1];
                        merged = join_bits(merged, known_bits_facts[edge_values[jump.b + slot]]);
                        has_input = true;
                    }
                    edge = predecessors[edge].next;
                }
                if has_input && merged != known_bits_facts[value] { known_bits_facts[value] = merged; changing = true; }
            }
            for index in item.first..item.end {
                let value = instruction_info[index].result;
                if value < 0 || !integer_type(values[value].ty) ||
                   (use_flow && flow_facts[value].kind == FlowConstant) || tape[index].op == Constant { continue; }
                let next = node_known_bits(tape[index], values[value].ty, use_flow);
                if next != known_bits_facts[value] { known_bits_facts[value] = next; changing = true; }
            }
        }
        if !changing { break; }
    }
}

fn upper_bound(value: i64) -> u64 { return ~known_bits_facts[value].zero; }

fn bit_fact_rewrite(node: InstructionNode) -> InstructionNode {
    let op = node.op;
    if op != BitAnd && (op < Equal || op > GreaterEqual) { return node; }
    let left = operand(node, 0);
    let right = operand(node, 1);
    let ty = values[left].ty;
    if !integer_type(ty) { return node; }
    let a = known_bits_facts[left];
    let b = known_bits_facts[right];
    if op == Equal || op == NotEqual {
        if (a.one & b.zero) != 0 || (a.zero & b.one) != 0 {
            return constant_node(if op == Equal { 0 } else { 1 });
        }
    } else if op == BitAnd {
        if ~a.zero & ~b.one == 0 { return copy_node(left); }
        if ~b.zero & ~a.one == 0 { return copy_node(right); }
    } else if node.a == 1 {
        let sign = signed_minimum(ty);
        if ((a.zero & b.zero) | (a.one & b.one)) & sign != 0 {
            var unsigned = node;
            unsigned.a = 0;
            return unsigned;
        }
    }
    return node;
}

fn proven_guard(node: InstructionNode, block_id: i64, index: i64) -> bool {
    let key = predicate(node);
    if key.kind == Removed || key.kind == RootCheck { return false; }
    let left, left_known = known_folded_bits(operand(node, 0));
    if node.op == CheckNonZero || node.op == CheckTrue {
        if left_known && left != 0 { return true; }
        if node.op == CheckNonZero {
            let value = operand(node, 0);
            let ty = values[value].ty;
            let test = RangeTest { value, NotEqual, ordered_integer(ty, 0) };
            if range_proven(test, block_id, index) { return true; }
        }
        if node.op == CheckTrue {
            let compare = definition(operand(node, 0));
            if compare.op == LessEqual && compare.a == 0 && integer_type(values[operand(compare, 0)].ty) {
                let limit, known = known_folded_bits(operand(compare, 1));
                if known && upper_bound(operand(compare, 0)) <= limit { return true; }
            }
        }
    } else if node.op == CheckNull {
        if flow_non_null(key.left) { return true; }
    } else if node.op == CheckBounds {
        let length, known = known_folded_bits(operand(node, 1));
        if known && ((left_known && left < length) || upper_bound(operand(node, 0)) < length) { return true; }
        let value = operand(node, 0);
        if known && !signed_type(values[value].ty) && range_proven(RangeTest { value, Less, length }, block_id, index) {
            return true;
        }
    } else {
        let ty = values[key.left].ty;
        let right, right_known = known_folded_bits(operand(node, 1));
        if (left_known && left != signed_minimum(ty)) || (right_known && right != integer_mask(ty)) { return true; }
    }
    return paths_checked(block_id, index, key);
}

fn scratch_call(node: InstructionNode, index: i64) -> bool {
    if node.op != Call { return false; }
    if node.a == rt_mark { return index == values[scratch_mark].definition; }
    return node.a == rt_restore && operand(node, 0) == scratch_mark;
}

fn candidate_rewrite(index: i64, block_id: i64, erase_frame: bool) -> InstructionNode {
    let node = tape[index];
    let failure = block_guard_failure(block_id);
    if failure >= 0 && index >= failure {
        if index == failure {
            let reason = failing_guard_reason(node);
            invariant(reason >= 0);
            return InstructionNode { op: FailGuard, count: 0, a: reason as u32, b: 0, c: 0 };
        }
        if index + 1 == blocks[block_id].end {
            return InstructionNode { op: Unreachable, count: 0, a: 0, b: 0, c: 0 };
        }
        return removed_node();
    }
    if node.op == Parameter {
        let bits, known = known_folded_bits(instruction_info[index].result);
        if known { return constant_node(bits); }
    }
    if node.op == Branch && executable_blocks[block_id] {
        let condition, known = known_folded_bits(operand(node, 0));
        if known { return jump_to(if condition != 0 { node.a } else { node.b }); }
    }
    if debug_optimization() { return node; }
    if node.op == ObjectAlloc || node.op == SlotLoad || node.op == SlotStore {
        if overwritten_stores.len != 0 && overwritten_stores[index] { return removed_node(); }
        let stored = slot_definition(index);
        if stored >= 0 {
            let bits, known = known_folded_bits(stored);
            if known { return constant_node(bits); }
            return InstructionNode { op: Rebrand, count: 1, a: 0, b: 0, c: stored as u32 };
        }
        return compact_object_access(node, instruction_info[index].result);
    }
    if (elided_copies.len != 0 && elided_copies[index]) || (erase_frame && scratch_call(node, index)) ||
       proven_guard(node, block_id, index) { return removed_node(); }
    if node.op == RootCheck && root_already_checked(node, block_id, index) {
        // The checked record ID is unchanged. Keep its reference type and ID.
        return InstructionNode { op: Rebrand, count: 1, a: 0, b: 0, c: node.c };
    }
    if node.op == RecordAddress {
        let base = preceding_record_base(node, block_id, index);
        if base >= 0 { return InstructionNode { op: Rebrand, count: 1, a: 0, b: 0, c: base as u32 }; }
    }
    let initialized = initialized_root_field(node, block_id, index);
    if initialized >= 0 { return copy_node(initialized); }
    if instruction_info[index].result >= 0 {
        let candidate = if node.op == Call { inline_leaf_call(node) } else { node };
        let bits, known = folded_bits(candidate);
        if known { return constant_node(bits); }
        return bit_fact_rewrite(integer_peephole(candidate));
    }
    return node;
}

fn can_discard(node: InstructionNode) -> bool {
    let op = node.op;
    if op == Call && !debug_optimization() && total_leaf(node.a) { return true; }
    // Immutable reads have explicit, separately observable null and bounds checks.
    if immutable_byte_read(node) { return true; }
    if native_target && (op == VectorAdd || op == VectorSub || op == VectorMul || op == VectorDivide) &&
       float_vector(values[operand(node, 0)].ty) { return false; }
    if native_fp16 {
        if op == VectorSplat && node.a == F16Vector { return false; }
        if (op == VectorExtract || op == VectorReplace) && values[operand(node, 0)].ty == F16Vector { return false; }
    }
    if op == Call {
        if node.a != rt_power && node.a != rt_power64 { return false; }
        let mode, mode_known = known_bits(operand(node, 2));
        if !mode_known { return false; }
        if mode == 0 { return true; }
        let exponent = operand(node, 1);
        let bits, known = known_folded_bits(exponent);
        return (known && signed_bits(values[exponent].ty, bits) >= 0) ||
               upper_bound(exponent) < signed_minimum(values[exponent].ty);
    }
    // Explicit integer guards stay live when the division result is dead.
    if (op >= Add && op <= GreaterEqual) || op == Divide || op == Remainder {
        return !native_target || !float_type(values[operand(node, 0)].ty);
    }
    return op == Constant || op == DataAddress || op == ByteAddress || op == Parameter ||
           op == Rebrand || op == IsNull || op == Negate || op == BitAnd || op == BitOr || op == BitXor ||
           op == ShiftLeft || op == ShiftRight || op == ExtractLow32 || op == ExtractHigh32 ||
           op == Join64 || op == Float32FromBits || op == ShiftRightImmediate || op == KeepLowBits ||
           vector_instruction(op) || op == ReduceBytes || op == DenseMatch;
}

fn demand_value(input: i64) {
    let value = canonical_value(input);
    if immediate_value(value) || live_values[value] { return; }
    live_values[value] = true;
    pending_values.push(value);
}

fn live_edge_argument(jump: InstructionNode, index: i64) -> bool {
    return live_values[phi_values[blocks[jump.a].phi_first + index]];
}

fn remove_unused_values(collect_arguments: bool = false) {
    live_values.resize(0);
    live_values.resize(values.len, false);
    pending_values.resize(0);
    for node, index in optimized_tape {
        if block_numbers[flow_block[index]] < 0 { continue; }
        if can_discard(node) || rewritten_array_read(index) { continue; }
        if collect_arguments && node.op == Call && can_trim_parameters(functions[node.a]) { continue; }
        for input in node.count { demand_value(operand(node, input)); }
    }
    if debug_recording && debug_optimization() && !collect_arguments {
        let function = debug_functions[debug_functions.len - 1];
        for index in function.first_event..debug_events.len {
            let value = debug_events[index].value;
            if value < 0 || block_numbers[values[value].block_id] < 0 { continue; }
            let definition = values[value].definition;
            if definition < 0 || optimized_tape[definition].op != Removed { demand_value(value); }
        }
    }
    // Seed from effects and terminators. This also drops cycles of block
    // arguments and pure producers that have no path to an observable use.
    var cursor = 0;
    while cursor < pending_values.len {
        let value = pending_values[cursor];
        cursor++;
        let definition = values[value].definition;
        if definition >= 0 {
            let node = optimized_tape[definition];
            if collect_arguments && node.op == Call && can_trim_parameters(functions[node.a]) { continue; }
            for input in node.count { demand_value(operand(node, input)); }
        } else {
            var edge = lowered_incoming[values[value].block_id];
            while edge >= 0 {
                let predecessor = lowered_predecessors[edge];
                let jump = optimized_tape[blocks[predecessor.block_id].end - 1];
                invariant(jump.op == Jump && phi_positions[value] < jump.c);
                demand_value(edge_values[jump.b + phi_positions[value]]);
                edge = predecessor.next;
            }
        }
    }
    for node, index in optimized_tape {
        let result = instruction_info[index].result;
        dead_nodes[index] = block_numbers[flow_block[index]] < 0 ||
                            (result >= 0 && !live_values[result] && (can_discard(node) || rewritten_array_read(index)));
    }
}

fn rewrite_call_arguments(node: InstructionNode) -> InstructionNode {
    let mask = functions[node.a].parameter_mask;
    if mask == 63 { return node; }
    var call = node;
    call.count = 0;
    call.c = inputs.len as u32;
    for ordinal in node.count {
        if parameter_kept(mask, ordinal) {
            inputs.push(operand(node, ordinal) as u32);
            call.count++;
        }
    }
    return call;
}

fn rewrite_parameter(node: InstructionNode, mask: i64) -> InstructionNode {
    if mask == 63 { return node; }
    if !parameter_kept(mask, node.a) { return removed_node(); }
    var parameter = node;
    parameter.a = 0;
    for ordinal in node.a {
        if parameter_kept(mask, ordinal) { parameter.a++; }
    }
    return parameter;
}

fn verify_call_arguments(original: InstructionNode, node: InstructionNode) {
    invariant(node.op == Call && node.a == original.a && node.b == original.b);
    let routine = functions[node.a];
    invariant(can_trim_parameters(routine) && node.count == abi_signature(routine).parameter_count);
    var argument = 0;
    for ordinal in original.count {
        if parameter_kept(routine.parameter_mask, ordinal) {
            invariant(argument < node.count && operand(original, ordinal) == operand(node, argument));
            argument++;
        }
    }
    invariant(argument == node.count);
}

var lowered_dominators: BlockDominance[>..<] = [];
var lowered_dominator_words: u64[>..<] = [];
var lowered_dominator_stride = 0;

fn verify_lowered_dominance(threaded: bool) {
    lowered_dominators.resize(0);
    lowered_dominator_words.resize(0);
    lowered_dominator_stride = 0;
    // Taking an original edge out of the graph cannot weaken dominance.
    // Threading adds edges, so verify with the final predecessor lists.
    if !threaded { return; }
    lowered_dominator_stride = init_dominators(lowered_dominators, lowered_dominator_words, blocks.len);
    for id in lowered_blocks { lowered_dominators[id].first_predecessor = lowered_incoming[id]; }
    close_dominators(lowered_dominators, lowered_dominator_words, lowered_dominator_stride, lowered_predecessors[..]);
}

fn lowered_dominates(origin: i64, target: i64) -> bool {
    if lowered_dominators.len == 0 { return dominates(origin, target); }
    return dom_bit(lowered_dominator_words[..], lowered_dominator_stride, target, origin);
}

fn verify_rewrites(id: i64, trim: bool, threaded: bool) {
    verify_lowered_dominance(threaded);
    plan_object_slots();
    let erase_frame = scratch_frame_is_noop(id);
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        for index in item.first..item.end {
            let node = optimized_tape[index];
            let original = tape[index];
            let proof = guard_proofs[index];
            if proof != NoGuardProof { verify_guard_proof(index, block_id, proof); }
            else if node != original {
                let expected = candidate_rewrite(index, block_id, erase_frame);
                if debug_optimization() { invariant(node == expected); }
                else if trim && expected.op == Call { verify_call_arguments(expected, node); }
                else if trim && expected.op == Parameter {
                    invariant(node == rewrite_parameter(expected, functions[id].parameter_mask));
                } else if node != threaded_node(expected) && node != threaded_node(incoming_branch_node(expected, index)) &&
                          !verified_forwarding_edge(expected, node, index) {
                    invariant(node.op == Constant && node == fold_alias_user(expected));
                }
            }
            if dead_nodes[index] {
                if rewritten_array_read(index) { verify_array_rewrite(index, block_id); }
                else if redundant_byte_read(node, index) { verify_byte_read_alias(node, index, block_id); }
                else { invariant(can_discard(node)); }
                continue;
            }
            for input in node.count { verify_emitted_value(operand(node, input), block_id, index); }
            if node.op == Jump {
                let target = blocks[node.a];
                invariant(node.b + node.c <= edge_values.len);
                for edge in node.c {
                    let from = edge_values[node.b + edge];
                    let to = phi_values[target.phi_first + edge];
                    invariant(from >= 0 && from < values.len &&
                              values[to].block_id == node.a && values[from].ty == values[to].ty);
                    if live_edge_argument(node, edge) { verify_emitted_value(from, block_id, index); }
                }
            }
        }
    }
}

fn verify_emitted_value(input: i64, block_id: i64, index: i64) {
    let value = canonical_value(input);
    invariant(same_value_storage(values[value].ty, values[input].ty));
    verify_use(value, block_id, index);
    invariant(lowered_dominates(values[value].block_id, block_id));
    if immediate_value(value) { return; }
    let producer = values[value].definition;
    if producer >= 0 { invariant(emitted_node(producer).op != Removed); }
    else { invariant(live_values[value]); }
}

fn analyze_function_flow(id: i64, use_module_facts: bool) {
    plan_object_slots();
    phi_positions.resize(values.len, 0);
    for item in blocks {
        for index in item.phi_count { phi_positions[phi_values[item.phi_first + index]] = index; }
    }
    estimate_known_bits(false);
    index_range_assertions();
    propagate_flow(id, use_module_facts);
}

fn fold_function(id: i64, trim: bool, collect_arguments: bool = false) {
    index_checks();
    analyze_function_flow(id, trim);
    estimate_known_bits(true);
    optimized_tape.resize(0);
    optimized_tape.append(tape[..]);
    dead_nodes.resize(0);
    dead_nodes.resize(tape.len, false);
    let erase_frame = scratch_frame_is_noop(id);
    for item, block_id in blocks {
        if item.first < 0 { continue; }
        for index in item.first..item.end {
            var node = candidate_rewrite(index, block_id, erase_frame);
            if trim {
                if node.op == Call { node = rewrite_call_arguments(node); }
                else if node.op == Parameter { node = rewrite_parameter(node, functions[id].parameter_mask); }
            }
            optimized_tape[index] = node;
        }
    }
    rebuild_lowered_cfg();
    plan_value_rewrites();
    plan_array_rewrites();
    if !collect_arguments {
        if !debug_optimization() { plan_alias_user_folds(); }
        plan_guard_proofs();
    }
    remove_unused_values(collect_arguments);
    if collect_arguments { return; }
    if debug_optimization() {
        verify_rewrites(id, trim, false);
        return;
    }
    let incoming_threaded = thread_incoming_branches();
    let forwarding_threaded = thread_forwarding_edges();
    let threaded = thread_empty_blocks() || incoming_threaded || forwarding_threaded;
    if threaded {
        rebuild_lowered_cfg(true);
        for block_id in threaded_joins {
            if lowered_incoming[block_id] < 0 { continue; }
            let phi = phi_values[blocks[block_id].phi_first];
            if !live_values[phi] || value_aliases[phi] >= 0 || immediate_value(phi) { continue; }
            let input = common_phi_input(phi, 0, block_id);
            if input >= 0 { value_aliases[phi] = input as i32; }
        }
        remove_unused_values();
    }
    verify_rewrites(id, trim, threaded);
}


