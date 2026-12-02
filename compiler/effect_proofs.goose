// Proofs refer to the checked, unmodified tape and the verifier's CFG.
struct Predicate { kind: i64, left: i64, right: i64, offset: u64 = 0 }
struct CheckSite { block_id: i64, index: i64, next: i64 }

var check_sites: CheckSite[>..<] = [];
var first_check = dictionary<Predicate, i64> {};
struct PathProofKey { block_id: i64, index: i64, predicate: Predicate, substitute_phi: bool }
fn hash(key: PathProofKey) -> u64 {
    return hash_combine(hash(key.block_id), hash_combine(hash(key.index),
           hash_combine(hash(key.predicate), hash(key.substitute_phi))));
}
var path_proof_cache = dictionary<PathProofKey, i64> {};
struct ByteLimitKey { source: i64, bound: i64, right: i64, offset: u64 }
fn hash(key: ByteLimitKey) -> u64 {
    return hash_combine(hash(key.source), hash_combine(hash(key.bound),
                        hash_combine(hash(key.right), hash(key.offset))));
}
var byte_limit_cache = dictionary<ByteLimitKey, i64> {};
// Each entry names a retained guard in the same checked tape, or requests an
// all-path proof against the final lowering view.
let NoGuardProof = -1;
let IncomingGuardProof = -2;
var guard_proofs: i32[>..<] = [];

fn guard_covered_on_entry(index: i64, key: Predicate) -> bool {
    let target = flow_block[index];
    let left_origin = values[key.left].block_id;
    let right_origin = if key.kind == CheckBounds || key.kind == CheckDivisionOverflow {
        values[key.right].block_id
    } else { -1 };
    if target == 0 || target == left_origin || target == right_origin { return false; }
    var seen: bool[>..<] = [];
    seen.resize(blocks.len, false);
    var pending: i64[>..<] = [target];
    seen[target] = true;
    var cursor = 0;
    while cursor < pending.len {
        let block_id = pending[cursor];
        cursor++;
        var edge = lowered_incoming[block_id];
        while edge >= 0 {
            let predecessor = lowered_predecessors[edge];
            edge = predecessor.next;
            let source = predecessor.block_id;
            if seen[source] { continue; }
            seen[source] = true;
            let item = blocks[source];
            var covered = false;
            // Only earlier retained rows can be witnesses. In particular,
            // the proof cannot rely on itself through a loop backedge.
            for row in item.first..min(item.end, index) {
                if canonical_guard(emitted_node(row)) == key { covered = true; break; }
            }
            if covered { continue; }
            if source == 0 || source == left_origin || source == right_origin { return false; }
            pending.push(source);
        }
    }
    return true;
}

fn hash(key: Predicate) -> u64 {
    return hash_combine(hash(key.kind), hash_combine(hash(key.left), hash_combine(hash(key.right), hash(key.offset))));
}

fn definition(value: i64) -> InstructionNode {
    let index = values[value].definition;
    if index >= 0 { return tape[index]; }
    return InstructionNode { op: Removed, count: 0, a: 0, b: 0, c: 0 };
}

fn literal_offset(value: i64) -> i64 {
    let node = definition(value);
    return if node.op == DataAddress { node.a } else { -1 };
}

fn literal_length(offset: i64) -> i64 {
    let length, ok = binary::read_u32le(literal_data, offset);
    invariant(ok && offset + 4 + length <= literal_data.len);
    return length;
}

fn guard_constant(value: i64) -> u64, bool {
    let node = definition(value);
    if node.op == Constant { return constant_bits(node), true; }
    if node.op == Load32 && node.a == 0 && node.b == roots.len + 1 {
        let offset = literal_offset(operand(node, 0));
        if offset >= 0 { return literal_length(offset) as u64, true; }
    }
    return 0, false;
}

fn failing_guard_reason(node: InstructionNode) -> i64 {
    let op = node.op;
    if op != CheckNonZero && op != CheckNull && op != CheckTrue &&
       op != CheckBounds && op != CheckDivisionOverflow { return -1; }
    let left, known = guard_constant(operand(node, 0));
    if !known { return -1; }
    if op == CheckNonZero || op == CheckNull || op == CheckTrue {
        return if left != 0 { -1 } else if op == CheckNonZero { 0 } else if op == CheckNull { 2 } else { 4 };
    }
    let right, right_known = guard_constant(operand(node, 1));
    if !right_known { return -1; }
    if op == CheckBounds { return if left >= right { 3 } else { -1 }; }
    let ty = values[operand(node, 0)].ty;
    return if left == signed_minimum(ty) && right == integer_mask(ty) { 1 } else { -1 };
}

// Loads of the header of the same immutable sequence yield the same length.
fn bounds_extent(value: i64) -> i64 {
    let producer = definition(value);
    if producer.op == Load32 && producer.a == 0 && producer.b == roots.len + 1 {
        let base = operand(producer, 0);
        if byte_sequence(values[base].ty) { return -1 - base; }
    }
    return value;
}

fn predicate(node: InstructionNode) -> Predicate {
    if node.op == CheckNonZero { return Predicate { CheckNonZero, operand(node, 0), 0 }; }
    if node.op == CheckTrue {
        let value = operand(node, 0);
        let compare = definition(value);
        if compare.op == NotEqual {
            let left = operand(compare, 0);
            let right = operand(compare, 1);
            if integer_type(values[left].ty) {
                if zero_value(right) { return Predicate { CheckNonZero, left, 0 }; }
                if zero_value(left) { return Predicate { CheckNonZero, right, 0 }; }
            }
        }
        return Predicate { CheckNonZero, value, 0 };
    }
    if node.op == CheckNull { return Predicate { CheckNull, operand(node, 0), 0 }; }
    if node.op == CheckBounds {
        let index = operand(node, 0);
        let extent = bounds_extent(operand(node, 1));
        let add = definition(index);
        if add.op == Add && values[index].ty == Int {
            let left = operand(add, 0);
            let right = operand(add, 1);
            let r, known_right = known_bits(right);
            if known_right { return Predicate { CheckBounds, left, extent, r }; }
            let l, known_left = known_bits(left);
            if known_left { return Predicate { CheckBounds, right, extent, l }; }
        }
        return Predicate { CheckBounds, index, extent };
    }
    if node.op == CheckDivisionOverflow { return Predicate { CheckDivisionOverflow, operand(node, 0), operand(node, 1) }; }
    if node.op == RootCheck { return Predicate { RootCheck, operand(node, 0), node.a }; }
    return Predicate { Removed, 0, 0 };
}

fn canonical_guard(node: InstructionNode) -> Predicate {
    let op = node.op;
    if op != CheckNonZero && op != CheckDivisionOverflow && op != CheckNull && op != CheckBounds && op != CheckTrue {
        return Predicate { Removed, 0, 0 };
    }
    return Predicate { op, canonical_value(operand(node, 0)),
                       if node.count == 2 { canonical_value(operand(node, 1)) } else { 0 } };
}

fn plan_guard_proofs() {
    guard_proofs.resize(0);
    guard_proofs.resize(tape.len, NoGuardProof);
    if debug_optimization() { return; }
    var available = dictionary<Predicate, i64> {};
    for node, index in optimized_tape {
        let key = canonical_guard(node);
        if key.kind == Removed || block_numbers[flow_block[index]] < 0 { continue; }
        let earlier = available.get(key);
        if earlier && dominates(flow_block[earlier], flow_block[index]) {
            guard_proofs[index] = earlier as i32;
            optimized_tape[index] = removed_node();
        } else if earlier && guard_covered_on_entry(index, key) {
            guard_proofs[index] = IncomingGuardProof;
            optimized_tape[index] = removed_node();
        } else { available.insert(key, index); }
    }
}

fn verify_guard_proof(index: i64, block_id: i64, proof: i64) {
    invariant(proof < index && emitted_node(index).op == Removed);
    let wanted = canonical_guard(tape[index]);
    invariant(wanted.kind != Removed);
    if proof == IncomingGuardProof { invariant(guard_covered_on_entry(index, wanted)); }
    else {
        invariant(proof >= 0);
        let origin = flow_block[proof];
        invariant(block_numbers[origin] >= 0 && lowered_dominates(origin, block_id));
        invariant(canonical_guard(emitted_node(proof)) == wanted);
    }
    // Dominance includes the loop's entry edges. The witness must check
    // this canonical value instance before the original guard could execute.
    let original = tape[index];
    for input in original.count { verify_emitted_value(operand(original, input), block_id, index); }
}

fn index_checks() {
    first_check.clear();
    path_proof_cache.clear();
    byte_limit_cache.clear();
    check_sites.resize(0);
    for item, block_id in blocks {
        if item.first < 0 { continue; }
        for index in item.first..item.end {
            let key = predicate(tape[index]);
            if key.kind == Removed { continue; }
            let previous = first_check.get(key);
            var next = -1;
            if previous {
                next = previous;
                if check_sites[next].block_id == block_id { continue; }
            }
            first_check.insert(key, check_sites.len);
            check_sites.push(CheckSite { block_id: block_id, index: index, next: next });
        }
    }
}

fn zero_value(value: i64) -> bool {
    let bits, known = known_bits(value);
    return known && bits == 0;
}

fn fixed_bounds_extent(key: Predicate) -> i64 {
    if key.kind != CheckBounds || key.right >= 0 { return -1; }
    let owner = -1 - key.right;
    let literal = literal_offset(owner);
    if literal >= 0 { return literal_length(literal); }
    let ty = values[owner].ty;
    return if byte_array(ty) { ty - ByteArrayBase } else { -1 };
}

fn offset_bound(left: i64, right: i64, key: Predicate) -> bool {
    if key.left != left { return false; }
    let quotient = definition(right);
    if quotient.op == ShiftRight && values[right].ty == Int && quotient.a == 0 &&
       bounds_extent(operand(quotient, 0)) == key.right {
        let shift, known = known_folded_bits(operand(quotient, 1));
        // If i < length / d for d >= 2, there is at least one whole
        // group of d bytes and i + (d - 1) is below length without wrapping.
        if known && shift > 0 && shift < 32 && key.offset < (1 as u64) << shift { return true; }
    }
    let bound, known_bound = known_folded_bits(right);
    if !known_bound || bound == 0 { return false; }
    if key.right >= 0 {
        let limit, known_limit = known_folded_bits(key.right);
        return known_limit && bound <= limit && key.offset <= limit - bound;
    }
    let size = fixed_bounds_extent(key);
    if size < 0 { return false; }
    let limit = size as u64;
    return bound <= limit && key.offset <= limit - bound;
}

fn scan_enclosing_byte_limit(source: i64, bound: i64, key: Predicate) -> bool {
    // Using entry SSA values keeps the outer test valid on every revisit of
    // the inner loop. One incoming edge makes its taken arm a witness.
    if blocks.len > 128 || key.right >= 0 || key.offset > 1 || values[bound].block_id != 0 ||
       values[-1 - key.right].block_id != 0 { return false; }
    for candidate, id in blocks {
        if candidate.first < 0 || id == source || !dominates(id, source) { continue; }
        let branch = tape[candidate.end - 1];
        if branch.op != Branch || branch.a == branch.b { continue; }
        let compare = definition(operand(branch, 0));
        if compare.op != Less || compare.a != 0 || operand(compare, 0) != bound ||
           bounds_extent(operand(compare, 1)) != key.right || !dominates(branch.a, source) { continue; }
        let edge = dominators[branch.a].first_predecessor;
        if edge >= 0 && predecessors[edge].block_id == id && predecessors[edge].next < 0 { return true; }
    }
    return false;
}

fn enclosing_byte_limit(source: i64, bound: i64, key: Predicate) -> bool {
    let cache_key = ByteLimitKey { source: source, bound: bound, right: key.right, offset: key.offset };
    let known = byte_limit_cache.get(cache_key);
    if known { return known == 1; }
    let result = scan_enclosing_byte_limit(source, bound, key);
    byte_limit_cache.insert(cache_key, if result { 1 } else { 2 });
    result
}

fn branch_proves(source: i64, target: i64, key: Predicate) -> bool {
    let branch = tape[blocks[source].end - 1];
    if branch.op != Branch || branch.a == branch.b { return false; }
    let taken = branch.a == target;
    let condition = operand(branch, 0);
    let compare = definition(condition);
    if key.kind == CheckNull {
        if compare.op == IsNull { return !taken && operand(compare, 0) == key.left; }
        if compare.op == Equal && zero_value(operand(compare, 1)) {
            let null_test = definition(operand(compare, 0));
            return taken && null_test.op == IsNull && operand(null_test, 0) == key.left;
        }
    } else if key.kind == CheckNonZero {
        if taken && condition == key.left { return true; }
        if (compare.op == Equal && !taken) || (compare.op == NotEqual && taken) {
            return (operand(compare, 0) == key.left && zero_value(operand(compare, 1))) ||
                   (operand(compare, 1) == key.left && zero_value(operand(compare, 0)));
        }
    } else if key.kind == CheckBounds {
        if compare.a == 0 && ((compare.op == Less && taken) || (compare.op == GreaterEqual && !taken)) {
            let left = operand(compare, 0);
            let right = operand(compare, 1);
            return left == key.left && ((key.offset == 0 && bounds_extent(right) == key.right) ||
                   offset_bound(left, right, key) || enclosing_byte_limit(source, right, key));
        }
    }
    return false;
}

fn starts_value_instance(key: Predicate, block_id: i64) -> bool {
    if values[key.left].block_id == block_id { return true; }
    if key.kind != CheckBounds && key.kind != CheckDivisionOverflow { return false; }
    if fixed_bounds_extent(key) >= 0 { return false; }
    let right = if key.right < 0 { -1 - key.right } else { key.right };
    return values[right].block_id == block_id;
}

fn value_on_edge(value: i64, source: i64, target: i64) -> i64 {
    if values[value].block_id != target { return value; }
    if values[value].definition >= 0 { return -1; }
    let jump = tape[blocks[source].end - 1];
    let block_params = blocks[target];
    if jump.op != Jump || jump.a != target { return -1; }
    for slot in block_params.phi_count {
        if phi_values[block_params.phi_first + slot] == value { return edge_values[jump.b + slot]; }
    }
    return -1;
}

fn predicate_on_edge(key: Predicate, source: i64, target: i64) -> Predicate {
    let left = value_on_edge(key.left, source, target);
    if left < 0 { return Predicate { Removed, 0, 0 }; }
    var right = key.right;
    if (key.kind == CheckBounds || key.kind == CheckDivisionOverflow) && fixed_bounds_extent(key) < 0 {
        let header = right < 0;
        right = value_on_edge(if header { -1 - right } else { right }, source, target);
        if right < 0 { return Predicate { Removed, 0, 0 }; }
        if header { right = -1 - right; }
    }
    return Predicate { key.kind, left, right, key.offset };
}

fn phi_edges_checked(block_id: i64, key: Predicate) -> bool {
    var edge = dominators[block_id].first_predecessor;
    var has_edge = false;
    while edge >= 0 {
        let predecessor = predecessors[edge];
        let source = predecessor.block_id;
        edge = predecessor.next;
        if !executable_edge(source, block_id) { continue; }
        has_edge = true;
        let incoming = predicate_on_edge(key, source, block_id);
        if incoming.kind == Removed { return false; }
        let bits, known = known_bits(incoming.left);
        let obvious = (incoming.kind == CheckNonZero && known && bits != 0) ||
                      (incoming.kind == CheckNull && literal_offset(incoming.left) >= 0) ||
                      (incoming.kind == RootCheck && reservation_row(incoming.left, incoming.right) >= 0);
        if !obvious && !paths_checked(source, blocks[source].end, incoming, false) { return false; }
    }
    return has_edge;
}

recursive fn paths_checked(block_id: i64, index: i64, key: Predicate, substitute_phi: bool = true) -> bool {
    let cache_key = PathProofKey { block_id: block_id, index: index,
                                  predicate: key, substitute_phi: substitute_phi };
    let known = path_proof_cache.get(cache_key);
    if known { return known == 1; }
    let result = paths_checked_uncached(block_id, index, key, substitute_phi);
    path_proof_cache.insert(cache_key, if result { 1 } else { 2 });
    result
}

var phi_check_queue: i64[>..<] = [];

fn paths_checked_uncached(block_id: i64, index: i64, key: Predicate, substitute_phi: bool) -> bool {
    if !executable_blocks[block_id] { return false; }
    let head = first_check.get(key);
    var site = -1;
    if head { site = head; }
    while site >= 0 {
        let occurrence = check_sites[site];
        if occurrence.block_id == block_id && occurrence.index < index { return true; }
        site = occurrence.next;
    }
    if block_id == 0 { return false; }
    if starts_value_instance(key, block_id) { return substitute_phi && phi_edges_checked(block_id, key); }
    let phi_start = phi_check_queue.len;
    {
        var covered: bool[>..<] = [];
        covered.resize(blocks.len, false);
        site = if head { head } else { -1 };
        while site >= 0 {
            let occurrence = check_sites[site];
            let origin = occurrence.block_id;
            if origin != block_id { covered[origin] = true; }
            site = occurrence.next;
        }
        // Walk backward looking for an unchecked entry path. A backedge alone
        // cannot establish a fact for the loop's first visit.
        var seen: bool[>..<] = [];
        seen.resize(blocks.len, false);
        var pending: i64[>..<] = [block_id];
        seen[block_id] = true;
        var cursor = 0;
        while cursor < pending.len {
            let target = pending[cursor];
            cursor++;
            var edge = dominators[target].first_predecessor;
            while edge >= 0 {
                let predecessor = predecessors[edge];
                let source = predecessor.block_id;
                if executable_edge(source, target) && !covered[source] && !seen[source] && !branch_proves(source, target, key) {
                    if source == 0 { phi_check_queue.resize(phi_start); return false; }
                    seen[source] = true;
                    if starts_value_instance(key, source) {
                        if !substitute_phi { phi_check_queue.resize(phi_start); return false; }
                        phi_check_queue.push(source);
                    } else { pending.push(source); }
                }
                edge = predecessor.next;
            }
        }
    }
    while phi_check_queue.len > phi_start {
        let source = phi_check_queue[phi_check_queue.len - 1];
        phi_check_queue.pop();
        if !phi_edges_checked(source, key) {
            phi_check_queue.resize(phi_start);
            return false;
        }
    }
    return true;
}

fn reservation_row(input: i64, root: i64) -> i64 {
    var value = input;
    for hop in 8 {
        let node = definition(value);
        if node.op == Rebrand || (node.op == RootCheck && node.a == root) {
            value = operand(node, 0);
            continue;
        }
        if node.op == Call && node.a == rt_reserve {
            let owner, known = known_bits(operand(node, 0));
            if known && owner == (root as u64) { return values[value].definition; }
        }
        break;
    }
    return -1;
}

fn root_already_checked(node: InstructionNode, block_id: i64, index: i64) -> bool {
    if reservation_row(operand(node, 0), node.a) >= 0 { return true; }
    return paths_checked(block_id, index, predicate(node));
}

fn initialized_root_field(node: InstructionNode, block_id: i64, index: i64) -> i64 {
    if (node.op != Load32 && node.op != Load64) || node.b >= roots.len { return -1; }
    let address = definition(operand(node, 0));
    if address.op != RecordAddress || address.a != node.b { return -1; }
    let reservation = reservation_row(operand(address, 0), node.b);
    if reservation < blocks[block_id].first { return -1; }
    let first = layouts[roots[node.b].layout].first;
    // The original verifier checks each initialization store's position,
    // root identity, width, and offset relative to the successful reserve.
    let store = reservation + 2 * (address.b - first + 1);
    if store >= index { return -1; }
    let write = tape[store];
    if !memory_store(write.op) || write.a != node.a || write.b != node.b ||
       memory_width(write.op) != memory_width(node.op) { return -1; }
    let destination = tape[store - 1];
    if destination.op != RecordAddress || destination.b != address.b ||
        values[operand(destination, 0)].definition != reservation { return -1; }
    for row in (store + 1)..index {
        if tape[row].op == Call && tape[row].a != rt_reserve { return -1; }
    }
    return operand(write, 1);
}

fn preceding_record_base(node: InstructionNode, block_id: i64, index: i64) -> i64 {
    if index < blocks[block_id].first + 2 || !memory_store(tape[index - 1].op) { return -1; }
    let previous = tape[index - 2];
    // The raw store cannot change the root, its layout, or the reserved ID.
    if previous.op == RecordAddress && previous.a == node.a && operand(previous, 0) == operand(node, 0) {
        return instruction_info[index - 2].result;
    }
    return -1;
}

struct ScratchDependency { caller: i64, callee: i64 }
var scratch_neutral: bool[>..<] = [];
var scratch_dependencies: ScratchDependency[>..<] = [];
var scratch_summaries_ready = false;

fn scratch_neutral_call(node: InstructionNode, index: i64) -> bool {
    let callee = node.a;
    if scratch_call(node, index) || (callee >= rt_view_len && callee <= rt_view_push64) { return true; }
    return callee == rt_get || callee == rt_set || callee == rt_push || callee == rt_array_length ||
           callee == rt_length || callee == rt_emit || callee == rt_reserve ||
           callee == rt_power || callee == rt_power64 || callee == rt_depth ||
           callee == rt_recur_enter || callee == rt_recur_leave;
}

fn collect_scratch_dependencies(id: i64) {
    if functions[id].kind != Private || functions[id].recursive_entry { return; }
    for node, index in tape {
        if node.op == ObjectAlloc { return; }
        if node.op != Call || scratch_neutral_call(node, index) { continue; }
        let callee = node.a;
        if functions[callee].kind != Private { return; }
        scratch_dependencies.push(ScratchDependency { id, callee });
    }
    if scratch_neutral.len <= id { scratch_neutral.resize(id + 1, false); }
    scratch_neutral[id] = true;
}

fn solve_scratch_dependencies() {
    let n = functions.len;
    scratch_neutral.resize(n, false);
    var rev_heads: i64[>..<] = [];
    rev_heads.resize(n, -1);
    var rev_caller: i64[>..<] = [];
    var rev_next: i64[>..<] = [];
    for edge in scratch_dependencies {
        if edge.callee < n {
            rev_caller.push(edge.caller);
            rev_next.push(rev_heads[edge.callee]);
            rev_heads[edge.callee] = rev_caller.len - 1;
        }
    }
    var queue: i64[>..<] = [];
    for id in n {
        if !scratch_neutral[id] && rev_heads[id] >= 0 { queue.push(id); }
    }
    var cursor = 0;
    while cursor < queue.len {
        let callee = queue[cursor];
        cursor++;
        var e = rev_heads[callee];
        while e >= 0 {
            let caller = rev_caller[e];
            if scratch_neutral[caller] {
                scratch_neutral[caller] = false;
                queue.push(caller);
            }
            e = rev_next[e];
        }
    }
    scratch_summaries_ready = true;
}

fn scratch_frame_is_noop(id: i64) -> bool {
    // Private callees inherit an active context from their caller.
    if functions[id].kind != Private { return false; }
    if scratch_summaries_ready && scratch_neutral[id] { return true; }
    for node, index in tape {
        if node.op == ObjectAlloc { return false; }
        if node.op != Call || scratch_neutral_call(node, index) { continue; }
        if total_leaf(node.a) || (scratch_summaries_ready && scratch_neutral[node.a]) { continue; }
        return false;
    }
    return true;
}
