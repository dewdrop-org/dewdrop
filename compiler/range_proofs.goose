struct RangeTest { value: i64 = -1, op: i64 = Equal, bound: u64 = 0 }
fn hash(test: RangeTest) -> u64 {
    return hash_combine(hash_combine(hash(test.value), hash(test.op)), hash(test.bound));
}
struct RangeProofKey { test: RangeTest, block_id: i64, index: i64 }
fn hash(key: RangeProofKey) -> u64 {
    return hash_combine(hash_combine(hash(key.test), hash(key.block_id)), hash(key.index));
}
var range_assertions: CheckSite[>..<] = [];
var block_assertions: i64[>..<] = [];
var range_proof_cache = dictionary<RangeProofKey, i64> {};

fn index_range_assertions() {
    range_assertions.resize(0);
    block_assertions.resize(0);
    range_proof_cache.clear();
    block_assertions.resize(blocks.len, -1);
    for item, block_id in blocks {
        if item.first < 0 { continue; }
        for row in item.first..item.end {
            if tape[row].op != CheckTrue { continue; }
            range_assertions.push(CheckSite { block_id, row, block_assertions[block_id] });
            block_assertions[block_id] = range_assertions.len - 1;
        }
    }
}

fn reverse_comparison(op: i64) -> i64 {
    return match op {
        Less => Greater, LessEqual => GreaterEqual, Greater => Less, GreaterEqual => LessEqual, _ => op
    };
}

fn negate_comparison(op: i64) -> i64 {
    return match op {
        Equal => NotEqual, NotEqual => Equal, Less => GreaterEqual, LessEqual => Greater,
        Greater => LessEqual, _ => Less
    };
}

fn ordered_integer(ty: i64, bits: u64) -> u64 {
    return if signed_type(ty) { bits ^ signed_minimum(ty) } else { bits };
}

fn range_comparison(node: InstructionNode, truth: bool) -> RangeTest {
    if node.op < Equal || node.op > GreaterEqual { return RangeTest {}; }
    let left = operand(node, 0);
    let right = operand(node, 1);
    let ty = values[left].ty;
    if !integer_type(ty) { return RangeTest {}; }
    // Legacy signed_less compares U32 bit patterns in signed order.
    // Only the type's ordinary ordering shares these interval coordinates.
    if node.op != Equal && node.op != NotEqual &&
       (node.a == 1) != signed_type(ty) { return RangeTest {}; }
    let op = if truth { node.op as i64 } else { negate_comparison(node.op) };
    let a, left_known = known_bits(left);
    let b, right_known = known_bits(right);
    if left_known == right_known { return RangeTest {}; }
    return if right_known { RangeTest { left, op, ordered_integer(ty, b) } }
           else { RangeTest { right, reverse_comparison(op), ordered_integer(ty, a) } };
}

fn restrict_integer_range(test: RangeTest, low: u64, high: u64) -> u64, u64 {
    let bound = test.bound;
    if test.op == Less && bound != 0 { return low, min(high, bound - 1); }
    if test.op == LessEqual { return low, min(high, bound); }
    if test.op == Greater && bound != 0xffffffffffffffff { return max(low, bound + 1), high; }
    if test.op == GreaterEqual { return max(low, bound), high; }
    if test.op == Equal { return max(low, bound), min(high, bound); }
    if test.op == NotEqual {
        if bound == low && low < high { return low + 1, high; }
        if bound == high && low < high { return low, high - 1; }
    }
    return low, high;
}

fn range_implies(test: RangeTest, low: u64, high: u64) -> bool {
    if low > high { return true; }
    return match test.op {
        Equal => low == high && low == test.bound,
        NotEqual => test.bound < low || test.bound > high,
        Less => high < test.bound, LessEqual => high <= test.bound,
        Greater => low > test.bound, _ => low >= test.bound
    };
}

fn scan_range_proof(test: RangeTest, block_id: i64, index: i64) -> bool {
    let maximum = integer_mask(values[test.value].ty);
    if range_implies(test, 0, maximum) { return true; }
    if block_assertions[block_id] < 0 && (block_id == 0 || values[test.value].block_id == block_id) { return false; }
    var seen: bool[>..<] = [];
    seen.resize(blocks.len, false);
    var pending: i64[>..<] = [block_id];
    seen[block_id] = true;
    var cursor = 0;
    while cursor < pending.len {
        let target = pending[cursor];
        cursor++;
        var low: u64 = 0;
        var high = maximum;
        var covered = false;
        let stop = if target == block_id { index } else { blocks[target].end };
        var assertion = block_assertions[target];
        while assertion >= 0 {
            let row = range_assertions[assertion].index;
            assertion = range_assertions[assertion].next;
            if row >= stop { continue; }
            let assumption = range_comparison(definition(operand(tape[row], 0)), true);
            if assumption.value != test.value { continue; }
            if assumption == test { covered = true; break; }
            low, high = restrict_integer_range(assumption, low, high);
        }
        if covered || range_implies(test, low, high) { continue; }
        if target == 0 || values[test.value].block_id == target { return false; }
        var edge = dominators[target].first_predecessor;
        while edge >= 0 {
            let source = predecessors[edge].block_id;
            edge = predecessors[edge].next;
            let tail = tape[blocks[source].end - 1];
            if tail.op == Branch && tail.a != tail.b {
                let assumption = range_comparison(definition(operand(tail, 0)), tail.a == target);
                if assumption.value == test.value {
                    let lower, upper = restrict_integer_range(assumption, low, high);
                    if assumption == test || range_implies(test, lower, upper) { continue; }
                }
            }
            if !seen[source] { seen[source] = true; pending.push(source); }
        }
    }
    return true;
}

fn range_proven(test: RangeTest, block_id: i64, index: i64) -> bool {
    let key = RangeProofKey { test: test, block_id: block_id, index: index };
    let known = range_proof_cache.get(key);
    if known { return known == 1; }
    let proven = scan_range_proof(test, block_id, index);
    range_proof_cache.insert(key, if proven { 1 } else { 2 });
    return proven;
}

fn range_flow(node: InstructionNode, block_id: i64, index: i64) -> FlowFact {
    if node.op == ShiftRight && node.a == 1 {
        let value = operand(node, 0);
        let ty = values[value].ty;
        let shift, known = known_bits(operand(node, 1));
        let top: u64 = if wide_scalar(ty) { 63 } else { 31 };
        if known && shift == top && range_proven(RangeTest { value, GreaterEqual, signed_minimum(ty) }, block_id, index) {
            return FlowFact { kind: FlowConstant, bits: 0 };
        }
    }
    let test = range_comparison(node, true);
    if test.value < 0 { return FlowFact {}; }
    if range_proven(test, block_id, index) { return FlowFact { kind: FlowConstant, bits: 1 }; }
    let inverse = RangeTest { test.value, negate_comparison(test.op), test.bound };
    if range_proven(inverse, block_id, index) { return FlowFact { kind: FlowConstant, bits: 0 }; }
    return FlowFact {};
}
