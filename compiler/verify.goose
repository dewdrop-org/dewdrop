struct BlockDominance { first_predecessor: i64 = -1 }
struct Predecessor { block_id: i64, next: i64 }

var dominators: BlockDominance[>..<] = [];
var dominator_words: u64[>..<] = [];
var dominator_stride = 0;
var predecessors: Predecessor[>..<] = [];

fn init_dominators(sets: BlockDominance[>..<]&, words: u64[>..<]&, count: i64) -> i64 {
    let stride = (count + 63) >> 6;
    sets.resize(0);
    sets.resize(count, BlockDominance {});
    words.resize(0);
    words.resize(count * stride, 0xffffffffffffffff);
    if count > 0 {
        for word in stride { words[word] = 0; }
        words[0] = 1;
    }
    return stride;
}

fn dom_bit(words: const u64[:], stride: i64, target: i64, origin: i64) -> bool {
    return words[target * stride + (origin >> 6)] & ((1 as u64) << (origin & 63)) != 0;
}

struct CallDependencies { first_caller: i64 = -1, pending_callees: i64 = 0 }
struct Caller { routine: i64, next: i64 }
var dependencies: CallDependencies[>..] = [];
var callers: Caller[>..] = [];

fn needs_recursion_check(id: i64) -> bool {
    return functions[id].kind >= Private && !functions[id].recursive_entry;
}

fn record_call(caller: i64, callee: i64) {
    dependencies[caller].pending_callees++;
    let first = dependencies[callee].first_caller;
    dependencies[callee].first_caller = callers.len;
    callers.push(Caller { routine: caller, next: first });
}

fn verify_use(id: i64, block_id: i64, instruction: i64) {
    invariant(id >= 0 && id < values.len);
    let value = values[id];
    if value.block_id == block_id { invariant(value.definition < instruction); }
    else {
        let producer = value.block_id;
        invariant(dom_bit(dominator_words[..], dominator_stride, block_id, producer));
    }
}

fn verify_edge(source_block: i64, target: i64, arity: i64) {
    invariant(target > 0 && target < blocks.len);
    invariant(blocks[target].first >= 0 && blocks[target].phi_count == arity);
    let first = dominators[target].first_predecessor;
    dominators[target].first_predecessor = predecessors.len;
    predecessors.push(Predecessor { block_id: source_block, next: first });
}

fn close_dominators(sets: BlockDominance[>..<]&, words: u64[>..<]&, stride: i64, links: const Predecessor[:]) {
    let n = sets.len;
    var succ_heads: i64[>..<] = [];
    succ_heads.resize(n, -1);
    var succ_target: i64[>..<] = [];
    var succ_next: i64[>..<] = [];
    for row in 1..n {
        var edge = sets[row].first_predecessor;
        while edge >= 0 {
            let pred = links[edge].block_id;
            succ_target.push(row);
            succ_next.push(succ_heads[pred]);
            succ_heads[pred] = succ_target.len - 1;
            edge = links[edge].next;
        }
    }
    var queued: bool[>..<] = [];
    queued.resize(n, false);
    var queue: i64[>..<] = [];
    for row in 1..n {
        if sets[row].first_predecessor >= 0 {
            queued[row] = true;
            queue.push(row);
        }
    }
    var intersection: u64[>..<] = [];
    intersection.resize(stride, 0);
    var cursor = 0;
    while cursor < queue.len {
        let row = queue[cursor];
        cursor++;
        queued[row] = false;
        var edge = sets[row].first_predecessor;
        if edge < 0 { continue; }
        let first_pred = links[edge].block_id * stride;
        for word in stride { intersection[word] = words[first_pred + word]; }
        edge = links[edge].next;
        while edge >= 0 {
            let predecessor = links[edge];
            let pred_base = predecessor.block_id * stride;
            for word in stride { intersection[word] &= words[pred_base + word]; }
            edge = predecessor.next;
        }
        intersection[row >> 6] |= (1 as u64) << (row & 63);
        var changed = false;
        let row_base = row * stride;
        for word in stride {
            if words[row_base + word] != intersection[word] {
                words[row_base + word] = intersection[word];
                changed = true;
            }
        }
        if changed {
            var se = succ_heads[row];
            while se >= 0 {
                let target = succ_target[se];
                if !queued[target] {
                    queued[target] = true;
                    queue.push(target);
                }
                se = succ_next[se];
            }
        }
    }
}

fn verify_control_flow(name: i64) {
    let count = blocks.len;
    predecessors.resize(0);
    dominator_stride = init_dominators(dominators, dominator_words, count);
    for item, block_id in blocks {
        if item.first < 0 { continue; } // Both arms returned before this join.
        invariant(item.end > item.first);
        let tail = tape[item.end - 1];
        if tail.op == Jump { verify_edge(block_id, tail.a, tail.c); }
        else if tail.op == Branch {
            verify_edge(block_id, tail.a, 0);
            verify_edge(block_id, tail.b, 0);
        } else { invariant(tail.op == Return || tail.op == Unreachable); }
    }
    for row in 1..count {
        invariant(blocks[row].first < 0 || dominators[row].first_predecessor >= 0);
    }
    close_dominators(dominators, dominator_words, dominator_stride, predecessors[..]);
}

fn extent_owner(value: i64) -> i64 {
    let index = values[value].definition;
    if index < 0 { return -1; }
    let load = tape[index];
    if load.op == Load32 && load.a == 0 && load.b == roots.len + 1 { return operand(load, 0); }
    return -1;
}

fn extent_of(value: i64, owner: i64) -> bool {
    return extent_owner(value) == owner;
}

fn check_matches(node: InstructionNode, op: i64, left: i64, right: i64) -> bool {
    if node.op != op || operand(node, 0) != left { return false; }
    if op == CheckBounds { return extent_of(operand(node, 1), right); }
    return right < 0 || operand(node, 1) == right;
}

struct CheckKey { op: i64, left: i64, right: i64 }
fn hash(key: CheckKey) -> u64 {
    return hash_combine(hash_combine(hash(key.op), hash(key.left)), hash(key.right));
}

struct BlockCheckKey { block_id: i64, op: i64, left: i64, right: i64 }
fn hash(key: BlockCheckKey) -> u64 {
    return hash_combine(hash_combine(hash(key.block_id), hash(key.op)),
                        hash_combine(hash(key.left), hash(key.right)));
}

var block_check_first = dictionary<BlockCheckKey, i64> {};
var dom_active_checks = dictionary<CheckKey, i64> {};
var check_proof_cache = dictionary<BlockCheckKey, i64> {};
var check_seen_stamp: i64[>..<] = [];
var check_stamp = 0;

fn instruction_check_key(node: InstructionNode) -> CheckKey {
    if node.op == CheckNull || node.op == CheckNonZero {
        return CheckKey { op: node.op, left: operand(node, 0), right: -1 };
    }
    if node.op == CheckDivisionOverflow {
        return CheckKey { op: CheckDivisionOverflow, left: operand(node, 0), right: operand(node, 1) };
    }
    if node.op == CheckBounds {
        let owner = extent_owner(operand(node, 1));
        if owner >= 0 { return CheckKey { op: CheckBounds, left: operand(node, 0), right: owner }; }
    }
    return CheckKey { op: -1, left: -1, right: -1 };
}

fn edge_check_key(source: i64, target: i64) -> CheckKey {
    let branch = tape[blocks[source].end - 1];
    if branch.op != Branch || branch.a == branch.b { return CheckKey { op: -1, left: -1, right: -1 }; }
    let test = definition(operand(branch, 0));
    let taken = branch.a == target;
    if !taken && test.op == IsNull {
        return CheckKey { op: CheckNull, left: operand(test, 0), right: -1 };
    }
    let bounds_cmp = if taken { Less } else { GreaterEqual };
    if test.op == bounds_cmp && test.a == 0 {
        let owner = extent_owner(operand(test, 1));
        if owner >= 0 { return CheckKey { op: CheckBounds, left: operand(test, 0), right: owner }; }
    }
    let nz_cmp = if taken { NotEqual } else { Equal };
    if test.op == nz_cmp {
        let a = operand(test, 0);
        let b = operand(test, 1);
        if zero_value(b) { return CheckKey { op: CheckNonZero, left: a, right: -1 }; }
        if zero_value(a) { return CheckKey { op: CheckNonZero, left: b, right: -1 }; }
    }
    return CheckKey { op: -1, left: -1, right: -1 };
}

fn index_block_checks() {
    block_check_first.clear();
    dom_active_checks.clear();
    check_proof_cache.clear();
    check_seen_stamp.resize(0);
    check_seen_stamp.resize(blocks.len, 0);
    check_stamp = 0;
    for block_id in blocks.len {
        let item = blocks[block_id];
        if item.first < 0 { continue; }
        for row in item.first..item.end {
            let key = instruction_check_key(tape[row]);
            if key.op < 0 { continue; }
            let bkey = BlockCheckKey { block_id: block_id, op: key.op, left: key.left, right: key.right };
            if !block_check_first.get(bkey) {
                block_check_first.insert(bkey, row + 1);
            }
        }
    }
}

fn checked_edge(source: i64, target: i64, op: i64, left: i64, right: i64) -> bool {
    let branch = tape[blocks[source].end - 1];
    if branch.op != Branch || branch.a == branch.b { return false; }
    let test = definition(operand(branch, 0));
    let taken = branch.a == target;
    if op == CheckNull { return !taken && test.op == IsNull && operand(test, 0) == left; }
    if op == CheckBounds {
        let comparison = if taken { Less } else { GreaterEqual };
        return test.op == comparison && test.a == 0 && operand(test, 0) == left && extent_of(operand(test, 1), right);
    }
    if op != CheckNonZero || test.op != (if taken { NotEqual } else { Equal }) { return false; }
    let a = operand(test, 0);
    let b = operand(test, 1);
    return (a == left && zero_value(b)) || (b == left && zero_value(a));
}

fn has_check_before(op: i64, left: i64, right: i64, block_id: i64, end: i64) -> bool {
    let first = block_check_first.get(BlockCheckKey { block_id: block_id, op: op, left: left, right: right });
    if first { return first - 1 < end; }
    return false;
}

fn has_dominating_check(op: i64, left: i64, right: i64, block_id: i64, index: i64) -> bool {
    if dom_active_checks.get(CheckKey { op: op, left: left, right: right }) { return true; }
    let item = blocks[block_id];
    if index > item.first && check_matches(tape[index - 1], op, left, right) { return true; }
    if has_check_before(op, left, right, block_id, index) { return true; }

    let cache_key = BlockCheckKey { block_id: block_id, op: op, left: left, right: right };
    let cached = check_proof_cache.get(cache_key);
    if cached { return cached == 2; }

    let left_definition = values[left].block_id;
    let right_definition = if right >= 0 { values[right].block_id } else { -1 };
    check_stamp++;
    let stamp = check_stamp;
    var pending: i64[>..<] = [block_id];
    check_seen_stamp[block_id] = stamp;
    var cursor = 0;
    while cursor < pending.len {
        let target = pending[cursor];
        cursor++;
        // Every path must reach a matching guard before entry or a new value instance.
        if target == 0 || target == left_definition || target == right_definition {
            check_proof_cache.insert(cache_key, 1);
            return false;
        }
        var edge = dominators[target].first_predecessor;
        while edge >= 0 {
            let predecessor = predecessors[edge];
            let source = predecessor.block_id;
            if check_seen_stamp[source] != stamp && !checked_edge(source, target, op, left, right) {
                check_seen_stamp[source] = stamp;
                if !has_check_before(op, left, right, source, blocks[source].end) {
                    pending.push(source);
                }
            }
            edge = predecessor.next;
        }
    }
    check_proof_cache.insert(cache_key, 2);
    return true;
}

fn verify_memory(node: InstructionNode, index: i64, block_id: i64, result: i64) {
    let block_start = blocks[block_id].first;
    let address = operand(node, 0);
    let base = values[address];
    let width = memory_width(node.op);
    if base.ty == RecordAddressType {
        invariant(index > block_start);
        invariant(base.definition == index - 1);
        let record_address = tape[base.definition];
        invariant(record_address.op == RecordAddress && record_address.a == node.b);
        let field = fields[record_address.b];
        invariant(node.a == field.offset && width == field.width);
        let id = values[operand(record_address, 0)];
        let ty = if width == 8 { UInt64 } else { Int };
        if memory_store(node.op) {
            invariant(node.count == 2 && values[operand(node, 1)].ty == ty);
            invariant(id.ty == Int && id.definition >= block_start);
            let reserve = tape[id.definition];
            invariant(reserve.op == Call && reserve.a == rt_reserve);
            let root_constant = tape[values[operand(reserve, 0)].definition];
            invariant(root_constant.op == Constant && root_constant.a == node.b);
            let first_field = layouts[roots[node.b].layout].first;
            invariant(index - id.definition == 2 * (record_address.b - first_field + 1));
            for before in (id.definition + 1)..(index - 1) {
                if (before - id.definition) & 1 != 0 {
                    let earlier = tape[before];
                    invariant(earlier.op == RecordAddress && earlier.a == node.b &&
                              operand(earlier, 0) == operand(record_address, 0));
                } else { invariant(memory_store(tape[before].op)); }
            }
        } else {
            invariant(node.count == 1 && id.ty == ReferenceBase + node.b && values[result].ty == ty);
        }
    } else {
        invariant(node.count == 1 && node.b == roots.len + 1);
        if base.ty == ByteAddressType {
            invariant(base.definition >= 0 && tape[base.definition].op == ByteAddress);
            let rty = values[result].ty;
            let ok_load = (node.op == Load8 && node.a == 4 && (rty == ByteType || rty == Bool)) ||
                          (node.op == Load32 && node.a == 4 && (rty == Int || rty == Signed || rty == Float32)) ||
                          (node.op == Load64 && node.a == 8 && (rty == UInt64 || rty == Int64 || rty == Float64));
            invariant(ok_load);
        } else {
            invariant(byte_sequence(base.ty) && node.op == Load32 && node.a == 0 && values[result].ty == Int);
            invariant(has_dominating_check(CheckNull, address, -1, block_id, index));
        }
    }
}

fn verify_byte_address(node: InstructionNode, index: i64, block_id: i64) {
    invariant(node.count == 2);
    let bytes = operand(node, 0);
    invariant(rodata_sequence(values[bytes].ty));
    if byte_sequence(values[bytes].ty) {
        invariant(has_dominating_check(CheckBounds, operand(node, 1), bytes, block_id, index));
    }
}

fn verify_division(node: InstructionNode, index: i64, block_id: i64) {
    invariant(node.count == 2);
    let left = operand(node, 0);
    let right = operand(node, 1);
    let ty = values[left].ty;
    invariant(ty == values[right].ty);
    invariant(node.a == (if signed_type(ty) { 1 } else { 0 }));
    if float_type(ty) { invariant(node.op == Divide); return; }
    invariant(integer_type(ty));
    let signed_division = node.op == Divide && signed_type(ty);
    let first = blocks[block_id].first;
    let zero_before = if signed_division && index > first && check_matches(tape[index - 1], CheckDivisionOverflow, left, right) {
        index - 1
    } else { index };
    invariant(has_dominating_check(CheckNonZero, right, -1, block_id, zero_before));
    if signed_division {
        invariant(has_dominating_check(CheckDivisionOverflow, left, right, block_id, index));
    }
}

fn verify_block_instructions(fn_id: i64, routine: Signature, check_calls: bool, block_id: i64,
                             added_checks: CheckKey[>..<]&, track_dom: bool) {
    let item = blocks[block_id];
    if item.first < 0 { return; }
    for index in item.first..item.end {
        let node = tape[index];
        let info = instruction_info[index];
        invariant(info.source >= 0 && info.source < source_length());
        let result = info.result as i64;
        let a = node.a as i64;
        let b = node.b as i64;
        if result >= 0 {
            invariant(values[result].block_id == block_id && values[result].definition == index);
        }
        for input_index in node.count { verify_use(operand(node, input_index), block_id, index); }
        if node.op == Call {
            invariant(a >= 0 && a < functions.len);
            let callee = functions[a];
            if check_calls && needs_recursion_check(a) { record_call(fn_id, a); }
            let hidden = if is_dynamic(callee.result) { 1 } else { 0 };
            invariant(node.count == callee.parameter_count + hidden);
            if callee.kind != Runtime {
                for arg in callee.parameter_count {
                    invariant(repr_type(values[operand(node, arg)].ty) == repr_type(callee.parameter_types[arg]));
                }
                if hidden == 1 {
                    invariant(repr_type(values[operand(node, callee.parameter_count)].ty) == repr_type(callee.result));
                }
                invariant(callee.kind != Callback);
                if foreign_void(callee) { invariant(result < 0); }
                else { invariant(result >= 0 && repr_type(values[result].ty) == repr_type(callee.result)); }
            } else {
                for arg in node.count {
                    let actual = values[operand(node, arg)].ty;
                    let expected = callee.parameter_types[arg];
                    invariant(!byte_sequence(actual) && wasm_type(actual) == wasm_type(expected));
                }
                if result >= 0 {
                    let actual = values[result].ty;
                    invariant(!byte_sequence(actual) && wasm_type(actual) == wasm_type(callee.result));
                }
                if a == rt_borrow_array {
                    let ty = values[operand(node, 0)].ty;
                    invariant(array_element(ty) > 0 && result >= 0 && values[result].ty == ArrayBorrowBase + ty);
                } else if a == rt_open_array {
                    let ty = values[operand(node, 0)].ty;
                    invariant(borrowed_array(ty) && result >= 0 && values[result].ty == reference_target(ty));
                } else if a == rt_view_len || a == rt_view_len64 || a == rt_view_get || a == rt_view_get64 ||
                          a == rt_view_set || a == rt_view_set64 || a == rt_view_push || a == rt_view_push64 {
                    let ty = values[operand(node, 0)].ty;
                    invariant(borrowed_array(ty));
                    let element = receiver_element(ty);
                    if a == rt_view_get || a == rt_view_get64 || a == rt_view_set || a == rt_view_set64 {
                        invariant(result < 0 || values[result].ty == element);
                    }
                    if a == rt_view_set || a == rt_view_set64 { invariant(values[operand(node, 2)].ty == element); }
                    if a == rt_view_push || a == rt_view_push64 { invariant(values[operand(node, 1)].ty == element); }
                } else if a == rt_array_ref {
                    let element = array_element(values[operand(node, 0)].ty);
                    let width, known = known_bits(operand(node, 2));
                    invariant(scalar_array_element(element) && known && width == array_width(element) as u64);
                    invariant(result >= 0 && values[result].ty == ArrayRefBase + element);
                } else if a == rt_ref_get || a == rt_ref_get64 || a == rt_ref_set || a == rt_ref_set64 {
                    let reference = values[operand(node, 0)].ty;
                    let element = reference - ArrayRefBase;
                    invariant(element_reference(reference) && scalar_array_element(element));
                    invariant(wide_scalar(element) == (a == rt_ref_get64 || a == rt_ref_set64));
                    if result >= 0 { invariant(values[result].ty == element); }
                    if a == rt_ref_set || a == rt_ref_set64 {
                        invariant(values[operand(node, 1)].ty == element);
                    }
                }
                if a == rt_power || a == rt_power64 {
                    let ty = values[operand(node, 0)].ty;
                    let mode, known = known_bits(operand(node, 2));
                    invariant(integer_type(ty) && ty == values[operand(node, 1)].ty && result >= 0 && values[result].ty == ty);
                    invariant(known && mode == (if signed_type(ty) { 1 } else { 0 }));
                }
            }
        } else if vector_instruction(node.op) {
            verify_vector(node, result);
        } else if node.op == DenseMatch {
            invariant(!native_target && node.count == 1 && a < dense_match_tables.len &&
                      values[operand(node, 0)].ty == Int && result >= 0 && values[result].ty == Int);
            let table = dense_match_tables[a];
            invariant(table.count >= 3 && table.count <= table.cases.len);
        } else if node.op == ReduceBytes {
            invariant(node.count == 2 && result >= 0);
            if byte_count_reduction(a) || a == WideByteSum { invariant(values[result].ty == Int); }
            else { invariant(values[result].ty == ByteType && byte_reduction(a)); }
            let base = operand(node, 0);
            let length = operand(node, 1);
            invariant(byte_sequence(values[base].ty) && values[length].ty == Int);
            invariant(byte_loop_length(length, roots.len + 1) == base);
        } else if node.op == Parameter {
            invariant(block_id == 0 && node.count == 0 && result >= 0);
            if a == routine.parameter_count {
                invariant(is_dynamic(routine.result) && repr_type(values[result].ty) == repr_type(routine.result));
            } else { invariant(a < routine.parameter_count && repr_type(values[result].ty) == repr_type(routine.parameter_types[a])); }
        } else if node.op == ObjectAlloc {
            invariant(node.count == 0 && result >= 0);
            let ty = values[result].ty;
            invariant(shape_type(ty));
            let shape = shapes[ty - CompositeBase];
            invariant(!shape.array_wrapper && a == shape_words(ty) && (b == 0 || (b == 1 && shape.arena)));
            invariant(node.c == 0 || (node.c == 1 && b == 0));
        } else if node.op == SlotLoad || node.op == SlotStore {
            invariant(node.count == (if node.op == SlotLoad { 1 } else { 2 }));
            let owner = values[operand(node, 0)].ty;
            invariant(shape_type(owner) && !shapes[owner - CompositeBase].array_wrapper && a < shape_words(owner));
            let value = if node.op == SlotLoad { result } else { operand(node, 1) };
            invariant(value >= 0 && (node.op == SlotLoad || result < 0));
            let ty = values[value].ty;
            invariant(wasm_type(ty) == 0x7f && !byte_sequence(ty));
        } else if node.op == RootCheck {
            invariant(a < roots.len && node.count == 1);
            invariant(values[operand(node, 0)].ty == Int && values[result].ty == ReferenceBase + a);
        } else if node.op == RecordAddress {
            invariant(a < roots.len && node.count == 1 && values[result].ty == RecordAddressType);
            let layout = layouts[roots[a].layout];
            invariant(b >= layout.first && b < layout.first + layout.count);
            let record = values[operand(node, 0)];
            invariant(record.ty == Int || record.ty == ReferenceBase + a);
        } else if memory_load(node.op) || memory_store(node.op) {
            verify_memory(node, index, block_id, result);
        } else if node.op == DataAddress {
            invariant(a % 4 == 0 && a + 4 <= literal_data.len && rodata_sequence(values[result].ty));
            if byte_sequence(values[result].ty) {
                let length, ok = binary::read_u32le(literal_data, a);
                invariant(ok && a + 4 + length <= literal_data.len);
                if byte_array(values[result].ty) { invariant(length == values[result].ty - ByteArrayBase); }
            }
        } else if node.op == CheckNull || node.op == IsNull {
            invariant(node.count == 1 && byte_sequence(values[operand(node, 0)].ty));
            invariant(if node.op == CheckNull { result < 0 } else { result >= 0 && values[result].ty == Bool });
        } else if node.op == CheckTrue {
            invariant(node.count == 1 && values[operand(node, 0)].ty == Bool);
        } else if node.op == CheckBounds {
            invariant(node.count == 2 && values[operand(node, 1)].ty == Int);
            let index_type = values[operand(node, 0)].ty;
            invariant(index_type == Int || index_type == Signed);
        } else if node.op == ByteAddress {
            verify_byte_address(node, index, block_id);
        } else if node.op == Divide || node.op == Remainder {
            verify_division(node, index, block_id);
        } else if node.op == Branch {
            invariant(node.count == 1 && values[operand(node, 0)].ty == Bool);
        } else if node.op == Jump {
            let target = blocks[a];
            invariant(b + node.c <= edge_values.len);
            for index_in_edge in node.c {
                let from = edge_values[b + index_in_edge];
                let to = phi_values[target.phi_first + index_in_edge];
                verify_use(from, block_id, index);
                invariant(values[to].ty == values[from].ty && values[to].block_id == a);
            }
        } else if node.op == Return {
            invariant(node.count == 1);
            let value = values[operand(node, 0)];
            invariant(repr_type(value.ty) == repr_type(routine.result) || (routine.kind == Callback && value.ty == Int));
        }
        if track_dom {
            let ckey = instruction_check_key(node);
            if ckey.op >= 0 && !dom_active_checks.get(ckey) {
                dom_active_checks.insert(ckey, 1);
                added_checks.push(ckey);
            }
        }
    }
}

fn build_verify_dom_tree(first_child: i64[>..<]&, next_sibling: i64[>..<]&) {
    let n = blocks.len;
    first_child.resize(0);
    first_child.resize(n, -1);
    next_sibling.resize(0);
    next_sibling.resize(n, -1);
    if n == 0 { return; }

    var rpo_num: i64[>..<] = [];
    rpo_num.resize(n, -1);
    var rpo_order: i64[>..<] = [];
    var visit: i64[>..<] = [];
    visit.resize(n, 0);
    var stack: i64[>..<] = [0];
    var postorder: i64[>..<] = [];
    while stack.len > 0 {
        let u = stack[stack.len - 1];
        if visit[u] == 0 {
            visit[u] = 1;
            let item = blocks[u];
            if item.first >= 0 && item.end > item.first {
                let tail = tape[item.end - 1];
                if tail.op == Jump {
                    if visit[tail.a] == 0 { stack.push(tail.a); }
                } else if tail.op == Branch {
                    if visit[tail.b] == 0 { stack.push(tail.b); }
                    if visit[tail.a] == 0 { stack.push(tail.a); }
                }
            }
        } else {
            stack.pop();
            if visit[u] == 1 {
                visit[u] = 2;
                postorder.push(u);
            }
        }
    }
    for idx in postorder.len {
        let b = postorder[postorder.len - 1 - idx];
        rpo_num[b] = idx;
        rpo_order.push(b);
    }
    if rpo_order.len == 0 { return; }

    var idom: i64[>..<] = [];
    idom.resize(n, -1);
    idom[0] = 0;
    var changed = true;
    while changed {
        changed = false;
        for pos in 1..rpo_order.len {
            let b = rpo_order[pos];
            var new_idom = -1;
            var edge = dominators[b].first_predecessor;
            while edge >= 0 {
                let p = predecessors[edge].block_id;
                edge = predecessors[edge].next;
                if idom[p] < 0 { continue; }
                if new_idom < 0 { new_idom = p; }
                else {
                    var f1 = p;
                    var f2 = new_idom;
                    while f1 != f2 {
                        while rpo_num[f1] > rpo_num[f2] { f1 = idom[f1]; }
                        while rpo_num[f2] > rpo_num[f1] { f2 = idom[f2]; }
                    }
                    new_idom = f1;
                }
            }
            if new_idom >= 0 && idom[b] != new_idom {
                idom[b] = new_idom;
                changed = true;
            }
        }
    }
    for pos in 1..rpo_order.len {
        let b = rpo_order[pos];
        let parent = idom[b];
        if parent >= 0 && parent != b {
            next_sibling[b] = first_child[parent];
            first_child[parent] = b;
        }
    }
}

fn verify_function(fn_id: i64, record_calls: bool, prepare: bool = true) {
    let routine = functions[fn_id];
    let check_calls = record_calls && !routine.recursive_entry;
    // Parsing this body may have appended signatures for generic callees.
    if record_calls {
        while dependencies.len < functions.len { dependencies.push(CallDependencies {}); }
    }
    verify_control_flow(routine.name);
    if prepare { hoist_partially_redundant_products(); }
    index_block_checks();

    let n = blocks.len;
    var first_child: i64[>..<] = [];
    var next_sibling: i64[>..<] = [];
    build_verify_dom_tree(first_child, next_sibling);

    var verified_block: bool[>..<] = [];
    verified_block.resize(n, false);
    var added_checks: CheckKey[>..<] = [];
    var starts: i64[>..<] = [];
    starts.resize(n, 0);
    var pending: i64[>..<] = [];
    if n > 0 { pending.push(0); }
    while pending.len > 0 {
        let event = pending[pending.len - 1];
        pending.pop();
        if event < 0 {
            let start = starts[-1 - event];
            for idx in start..added_checks.len { dom_active_checks.remove(added_checks[idx]); }
            added_checks.resize(start);
            continue;
        }
        let block_id = event;
        verified_block[block_id] = true;
        starts[block_id] = added_checks.len;
        pending.push(-1 - block_id);
        if block_id != 0 {
            let first_edge = dominators[block_id].first_predecessor;
            if first_edge >= 0 && predecessors[first_edge].next < 0 {
                let ekey = edge_check_key(predecessors[first_edge].block_id, block_id);
                if ekey.op >= 0 && !dom_active_checks.get(ekey) {
                    dom_active_checks.insert(ekey, 1);
                    added_checks.push(ekey);
                }
            }
        }
        verify_block_instructions(fn_id, routine, check_calls, block_id, added_checks, true);
        var child = first_child[block_id];
        while child >= 0 {
            pending.push(child);
            child = next_sibling[child];
        }
    }
    for block_id in n {
        if !verified_block[block_id] && blocks[block_id].first >= 0 {
            verify_block_instructions(fn_id, routine, check_calls, block_id, added_checks, false);
        }
    }
}

fn verify_recursion() {
    var ready: i64[>..] = [];
    // A cycle must cross a checked recursion entry. Count only edges between
    // unchecked routines and work back from routines with no such callees.
    for entry, id in dependencies {
        if entry.pending_callees == 0 && entry.first_caller >= 0 { ready.push(id); }
    }
    var head = 0;
    while head < ready.len {
        var edge = dependencies[ready[head]].first_caller;
        head++;
        while edge >= 0 {
            let caller = callers[edge];
            dependencies[caller.routine].pending_callees--;
            if dependencies[caller.routine].pending_callees == 0 &&
               dependencies[caller.routine].first_caller >= 0 { ready.push(caller.routine); }
            edge = caller.next;
        }
    }
    for entry, id in dependencies {
        if entry.pending_callees > 0 { fail(functions[id].name, "recursive call cycle requires a recursive fn"); }
    }
}
