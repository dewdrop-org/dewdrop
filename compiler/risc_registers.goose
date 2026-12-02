// An SSA value keeps one home. If pressure wins, lower its definition into
// the spill slot directly instead of emitting a late evacuation move.
let RiscSlot = 32;
let RiscSpill = -2;
struct RiscUse { block_id: i64, index: i64, next: i64 }
struct RiscPredecessor { block_id: i64, next: i64 }
struct RiscRange { first: i64, last: i64, across_call: bool = false, next: i64 = -1 }
struct RiscPathKey { definition: i64, use: i64 }
fn hash(key: RiscPathKey) -> u64 { hash_combine(hash(key.definition), hash(key.use)) }
struct RiscPathSummary { last: i64 = -1, across_call: bool = false, reaches_definition: bool = false }
var risc_ranges: RiscRange[>..<] = [];
var risc_range_heads: i64[>..<] = [];
var risc_block_fp: u64[>..<] = [];
var risc_block_gpr: u64[>..<] = [];
var risc_block_vector: u64[>..<] = [];
var risc_values: MachineValue[>..<] = [];
var risc_use_heads: i64[>..<] = [];
var risc_uses: RiscUse[>..<] = [];
var risc_predecessor_heads: i64[>..<] = [];
var risc_predecessors: RiscPredecessor[>..<] = [];
var risc_first_call: i64[>..<] = [];
var risc_last_call: i64[>..<] = [];
var risc_call_prefix: i64[>..<] = [];
var risc_path_cache = dictionary<RiscPathKey, i64> {};
var risc_path_summaries: RiscPathSummary[>..<] = [];
var risc_idom: i64[>..<] = [];
var risc_dom_depth: i64[>..<] = [];
var risc_step_summary: RiscPathSummary[>..<] = [];
var risc_lift_up: i64[>..<] = [];
var risc_lift_agg: RiscPathSummary[>..<] = [];
var risc_lift_levels = 0;
var risc_saved_fp: i64[>..<] = [];
var risc_saved: i64[>..<] = [];
var risc_frame = 0;
var risc_save_base = 0;
var risc_save_prefix = 0;

fn risc_home(value: i64) -> i64 { return risc_values[value].location; }
fn risc_slot(home: i64) -> i64 { return risc_save_prefix + (home - RiscSlot) * 16; }
fn risc_callee_saved(reg: i64) -> bool {
    return if arm_machine() { reg >= 19 && reg <= 28 } else { reg == 9 || (reg >= 18 && reg <= 27) };
}
fn risc_caller_saved(reg: i64) -> bool {
    return if arm_machine() { reg >= 13 && reg <= 16 } else { reg >= 30 };
}
fn risc_returns_from_call(node: InstructionNode) -> bool {
    // A raw indirect call clobbers caller-saved registers without referencing
    // a symbol that needs to appear in the output object.
    if node.op == Call && functions[node.a].raw_op == RawCallU32 { return true; }
    let callee = lowering_callee(node);
    return callee >= 0 && callee != rt_numeric_trap;
}

fn risc_rematerialize(value: i64) -> bool {
    let definition = values[value].definition;
    return immediate_value(value) || (definition >= 0 && optimized_tape[definition].op == Constant);
}
fn risc_materialize(value: i64, reg: i64) {
    let bits = if immediate_value(value) { flow_facts[value].bits }
               else { constant_bits(optimized_tape[values[value].definition]) };
    risc_const(reg, bits, native_wide(values[value].ty));
}
fn risc_note_use(input: i64, block_id: i64, index: i64) {
    let value = canonical_value(input);
    if risc_rematerialize(value) { return; }
    if values[value].block_id != block_id { risc_values[value].crosses_edge = true; }
    risc_values[value].last_use = max(risc_values[value].last_use, index);
    if risc_values[value].uses < 2 { risc_values[value].uses++; }
    let head = risc_use_heads[value];
    if head >= 0 && risc_uses[head].block_id == block_id { risc_uses[head].index = index; }
    else {
        risc_use_heads[value] = risc_uses.len;
        risc_uses.push(RiscUse { block_id: block_id, index: index, next: head });
    }
}

fn risc_add_predecessor(block_id: i64, target: i64) {
    let head = risc_predecessor_heads[target];
    risc_predecessor_heads[target] = risc_predecessors.len;
    risc_predecessors.push(RiscPredecessor { block_id: block_id, next: head });
}

fn risc_prepare_path_index() {
    let n = blocks.len;
    risc_idom.resize(0);
    risc_idom.resize(n, -1);
    risc_dom_depth.resize(0);
    risc_dom_depth.resize(n, 0);
    risc_step_summary.resize(0);
    risc_step_summary.resize(n, RiscPathSummary {});
    risc_lift_up.resize(0);
    risc_lift_agg.resize(0);
    risc_lift_levels = 0;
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
                let tail = emitted_node(item.end - 1);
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

    risc_idom[0] = 0;
    var changed = true;
    while changed {
        changed = false;
        for pos in 1..rpo_order.len {
            let b = rpo_order[pos];
            var new_idom = -1;
            var edge = risc_predecessor_heads[b];
            while edge >= 0 {
                let p = risc_predecessors[edge].block_id;
                edge = risc_predecessors[edge].next;
                if risc_idom[p] < 0 { continue; }
                if new_idom < 0 { new_idom = p; }
                else {
                    var f1 = p;
                    var f2 = new_idom;
                    while f1 != f2 {
                        while rpo_num[f1] > rpo_num[f2] { f1 = risc_idom[f1]; }
                        while rpo_num[f2] > rpo_num[f1] { f2 = risc_idom[f2]; }
                    }
                    new_idom = f1;
                }
            }
            if new_idom >= 0 && risc_idom[b] != new_idom {
                risc_idom[b] = new_idom;
                changed = true;
            }
        }
    }

    for pos in 1..rpo_order.len {
        let b = rpo_order[pos];
        if risc_idom[b] >= 0 { risc_dom_depth[b] = risc_dom_depth[risc_idom[b]] + 1; }
    }

    var seen_stamp: i64[>..<] = [];
    seen_stamp.resize(n, 0);
    var stamp = 0;
    var pending: i64[>..<] = [];
    var step_ready: bool[>..<] = [];
    step_ready.resize(n, false);
    let inner_count = if rpo_order.len > 1 { rpo_order.len - 1 } else { 0 };
    for rev in inner_count {
        let u = rpo_order[rpo_order.len - 1 - rev];
        let idom_u = risc_idom[u];
        if idom_u < 0 { continue; }
        var result = RiscPathSummary {};
        stamp++;
        pending.resize(0);
        var edge = risc_predecessor_heads[u];
        while edge >= 0 {
            let source = risc_predecessors[edge].block_id;
            if seen_stamp[source] != stamp {
                seen_stamp[source] = stamp;
                pending.push(source);
            }
            edge = risc_predecessors[edge].next;
        }
        var cursor = 0;
        while cursor < pending.len {
            let w = pending[cursor];
            cursor++;
            if w == idom_u { result.reaches_definition = true; continue; }
            result.last = max(result.last, blocks[w].end - 1);
            if risc_first_call[w] >= 0 { result.across_call = true; }
            if w == u { continue; }
            let idom_w = risc_idom[w];
            if idom_w >= 0 && idom_w != idom_u && step_ready[w] {
                let sub = risc_step_summary[w];
                result.last = max(result.last, sub.last);
                if sub.across_call { result.across_call = true; }
                if seen_stamp[idom_w] != stamp {
                    seen_stamp[idom_w] = stamp;
                    pending.push(idom_w);
                }
            } else {
                edge = risc_predecessor_heads[w];
                while edge >= 0 {
                    let source = risc_predecessors[edge].block_id;
                    if seen_stamp[source] != stamp {
                        seen_stamp[source] = stamp;
                        pending.push(source);
                    }
                    edge = risc_predecessors[edge].next;
                }
            }
        }
        risc_step_summary[u] = result;
        step_ready[u] = true;
    }

    var levels = 1;
    while (1 << levels) <= n { levels++; }
    risc_lift_levels = levels;
    risc_lift_up.resize(levels * n, 0);
    risc_lift_agg.resize(levels * n, RiscPathSummary {});
    for b in rpo_order {
        risc_lift_up[b] = if risc_idom[b] >= 0 { risc_idom[b] } else { 0 };
        risc_lift_agg[b] = risc_step_summary[b];
    }
    for k in 1..levels {
        let prev_row = (k - 1) * n;
        let cur_row = k * n;
        for b in rpo_order {
            let mid = risc_lift_up[prev_row + b];
            let top = risc_lift_up[prev_row + mid];
            risc_lift_up[cur_row + b] = top;
            if b == 0 || mid == 0 {
                risc_lift_agg[cur_row + b] = risc_lift_agg[prev_row + b];
            } else {
                let a = risc_lift_agg[prev_row + b];
                let c = risc_lift_agg[prev_row + mid];
                risc_lift_agg[cur_row + b] = RiscPathSummary {
                    last: max(max(a.last, c.last), blocks[mid].end - 1),
                    across_call: a.across_call || c.across_call || risc_first_call[mid] >= 0,
                    reaches_definition: a.reaches_definition && c.reaches_definition
                };
            }
        }
    }
}

fn risc_path_summary(definition: i64, use: i64) -> RiscPathSummary {
    let n = blocks.len;
    if risc_lift_levels > 0 && risc_idom[use] >= 0 && risc_idom[definition] >= 0 &&
       risc_dom_depth[use] > risc_dom_depth[definition] {
        var cur = use;
        let diff = risc_dom_depth[use] - risc_dom_depth[definition];
        var merged = RiscPathSummary {};
        var first_jump = true;
        for k in risc_lift_levels {
            if (diff & (1 << k)) != 0 {
                let seg = risc_lift_agg[k * n + cur];
                if !first_jump {
                    merged.last = max(merged.last, blocks[cur].end - 1);
                    if risc_first_call[cur] >= 0 { merged.across_call = true; }
                }
                merged.last = max(merged.last, seg.last);
                if seg.across_call { merged.across_call = true; }
                merged.reaches_definition = if first_jump { seg.reaches_definition } else { merged.reaches_definition && seg.reaches_definition };
                first_jump = false;
                cur = risc_lift_up[k * n + cur];
            }
        }
        if cur == definition { return merged; }
    }
    let key = RiscPathKey { definition: definition, use: use };
    let known = risc_path_cache.get(key);
    if known { return risc_path_summaries[known - 1]; }
    var result = RiscPathSummary {};
    var seen: bool[>..<] = [];
    seen.resize(n, false);
    var pending: i64[>..<] = [];
    var edge = risc_predecessor_heads[use];
    while edge >= 0 {
        let source = risc_predecessors[edge].block_id;
        if !seen[source] { seen[source] = true; pending.push(source); }
        edge = risc_predecessors[edge].next;
    }
    var cursor = 0;
    while cursor < pending.len {
        let block_id = pending[cursor];
        cursor++;
        if block_id == definition { result.reaches_definition = true; continue; }
        result.last = max(result.last, blocks[block_id].end - 1);
        if risc_first_call[block_id] >= 0 { result.across_call = true; }
        edge = risc_predecessor_heads[block_id];
        while edge >= 0 {
            let source = risc_predecessors[edge].block_id;
            if !seen[source] { seen[source] = true; pending.push(source); }
            edge = risc_predecessors[edge].next;
        }
    }
    risc_path_summaries.push(result);
    risc_path_cache.insert(key, risc_path_summaries.len);
    result
}

fn risc_extend_range(range: RiscRange&, first: i64, last: i64) {
    range.first = min(range.first, first);
    range.last = max(range.last, last);
}

fn risc_value_range(value: i64) -> RiscRange {
    let definition = values[value];
    let def_block = definition.block_id;
    let def_index = max(definition.definition, blocks[def_block].first - 1);
    let first = max(def_index, blocks[def_block].first);
    var range = RiscRange { first: first, last: first };
    if definition.definition < 0 {
        var edge = risc_predecessor_heads[def_block];
        while edge >= 0 {
            let pred = risc_predecessors[edge];
            let write = blocks[pred.block_id].end - 1;
            risc_extend_range(range, write, write);
            edge = pred.next;
        }
    }
    var use = risc_use_heads[value];
    while use >= 0 {
        let item = risc_uses[use];
        if item.block_id == def_block {
            risc_extend_range(range, first, item.index);
            if !range.across_call && item.index > def_index + 1 &&
               risc_call_prefix[item.index] > risc_call_prefix[def_index + 1] {
                range.across_call = true;
            }
        } else {
            risc_extend_range(range, blocks[item.block_id].first, item.index);
            let call = risc_first_call[item.block_id];
            if call >= 0 && call < item.index { range.across_call = true; }
            let path = risc_path_summary(def_block, item.block_id);
            if path.last >= 0 { risc_extend_range(range, first, path.last); }
            if path.across_call { range.across_call = true; }
            if path.reaches_definition {
                risc_extend_range(range, first, blocks[def_block].end - 1);
                if risc_last_call[def_block] > def_index { range.across_call = true; }
            }
        }
        use = item.next;
    }
    return range;
}

fn risc_storage_class(ty: i64) -> i64 {
    return if vector_type(ty) { 2 } else if float_type(ty) { 1 } else { 0 };
}

fn risc_fp_saved(reg: i64) -> bool {
    return if arm_machine() { reg >= 8 && reg <= 15 } else { risc_callee_saved(reg) || reg == 8 };
}

fn risc_register_eligible(reg: i64, bank: i64, across_call: bool, tier: i64) -> bool {
    // RVV's variant calling convention makes v24-v31 callee-saved. Until the
    // frame planner saves full vector registers, keep vector homes in the
    // volatile v16-v23 bank. ARM's vector bank remains v16-v31.
    if bank == 2 { return tier == 0 && !across_call && reg >= 16 && (arm_machine() || reg < 24); }
    if bank == 1 {
        // ARM SIMD and scalar FP share physical registers. Keep the
        // scalar bank below the full-width vector homes.
        let volatile = if arm_machine() { reg == 6 || reg == 7 }
                       else { reg <= 7 || reg == 28 || reg == 29 };
        return if tier == 0 { !across_call && volatile } else { risc_fp_saved(reg) };
    }
    return if tier == 0 { !across_call && risc_caller_saved(reg) } else { risc_callee_saved(reg) };
}

fn risc_assign_fixed(value: i64, ends: i64[32]&, bank: i64) -> bool {
    let range = risc_ranges[value];
    risc_values[value].across_call = range.across_call;
    for tier in 2 {
        for reg in 32 {
            if ends[reg] >= range.first || !risc_register_eligible(reg, bank, range.across_call, tier) { continue; }
            ends[reg] = range.last;
            risc_values[value].location = reg;
            let bit = (1 as u64) << reg;
            var position = range.first;
            while position <= range.last {
                let block_id = flow_block[position];
                if bank == 2 { risc_block_vector[block_id] |= bit; }
                else if bank == 1 { risc_block_fp[block_id] |= bit; }
                else { risc_block_gpr[block_id] |= bit; }
                position = blocks[block_id].end;
            }
            return true;
        }
    }
    return false;
}

fn risc_plan_fixed() -> i64 {
    risc_ranges.resize(0);
    risc_ranges.resize(values.len, RiscRange { first: -1, last: -1 });
    risc_call_prefix.resize(0);
    risc_call_prefix.resize(tape.len + 1, 0);
    var running_calls = 0;
    for index in tape.len {
        risc_call_prefix[index] = running_calls;
        if risc_returns_from_call(emitted_node(index)) { running_calls++; }
    }
    risc_call_prefix[tape.len] = running_calls;
    risc_range_heads.resize(0);
    risc_range_heads.resize(tape.len, -1);
    risc_block_gpr.resize(0);
    risc_block_gpr.resize(blocks.len, 0);
    risc_block_fp.resize(0);
    risc_block_fp.resize(blocks.len, 0);
    risc_block_vector.resize(0);
    risc_block_vector.resize(blocks.len, 0);
    risc_prepare_path_index();
    for id in values.len {
        if !live_values[id] || risc_rematerialize(id) { continue; }
        if values[id].definition >= 0 && !risc_values[id].crosses_edge { continue; }
        var range = risc_value_range(id);
        range.next = risc_range_heads[range.first];
        risc_ranges[id] = range;
        risc_range_heads[range.first] = id;
    }
    var gpr = [-1; 32];
    var vr = [-1; 32];
    var fp = [-1; 32];
    var active_spills: SpillInterval[>..<] = [];
    var free_spills: i64[>..<] = [];
    var spill_count = 0;
    for first in tape.len {
        var id = risc_range_heads[first];
        while id >= 0 {
            let bank = risc_storage_class(values[id].ty);
            let allocated = if bank == 2 { risc_assign_fixed(id, vr, bank) }
                            else if bank == 1 { risc_assign_fixed(id, fp, bank) }
                            else { risc_assign_fixed(id, gpr, bank) };
            if !allocated {
                let slot = assign_spill_slot(active_spills, free_spills, spill_count,
                                             first, risc_ranges[id].last);
                risc_values[id].location = RiscSlot + slot;
            }
            id = risc_ranges[id].next;
        }
    }
    return spill_count;
}

fn risc_allocate(value: i64, index: i64, next_call: i64, owners: i64[32]&,
                 fixed: u64, bank: i64) {
    let last = risc_values[value].last_use;
    let across_call = last > next_call;
    risc_values[value].across_call = across_call;
    var chosen = -1;
    var victim = -1;
    var farthest = last;
    // Prefer volatile registers so leaf functions can often omit their frame.
    for tier in 2 {
        for reg in 32 {
            if fixed & ((1 as u64) << reg) != 0 || !risc_register_eligible(reg, bank, across_call, tier) { continue; }
            let owner = owners[reg];
            if owner < 0 || risc_values[owner].last_use <= index { chosen = reg; break; }
            if risc_values[owner].last_use > farthest {
                farthest = risc_values[owner].last_use;
                victim = reg;
            }
        }
        if chosen >= 0 { break; }
    }
    if chosen < 0 && victim >= 0 {
        risc_values[owners[victim]].location = RiscSpill;
        chosen = victim;
    }
    risc_values[value].location = if chosen < 0 { RiscSpill } else { chosen };
    if chosen >= 0 { owners[chosen] = value; }
}

fn risc_plan_frame() {
    risc_values.resize(0);
    risc_values.resize(values.len, MachineValue {});
    risc_use_heads.resize(0);
    risc_use_heads.resize(values.len, -1);
    risc_uses.resize(0);
    risc_predecessor_heads.resize(0);
    risc_predecessor_heads.resize(blocks.len, -1);
    risc_predecessors.resize(0);
    risc_first_call.resize(0);
    risc_first_call.resize(blocks.len, -1);
    risc_last_call.resize(0);
    risc_last_call.resize(blocks.len, -1);
    risc_path_cache.clear();
    risc_path_summaries.resize(0);
    risc_saved.resize(0);
    risc_saved_fp.resize(0);
    let debug_values = native_debug_enabled() && native_debug_full() && debug_optimization();
    var has_call = false;
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        for index in item.first..item.end {
            if debug_values { risc_debug_note_uses(index, block_id); }
            let node = emitted_node(index);
            if risc_returns_from_call(node) {
                if risc_first_call[block_id] < 0 { risc_first_call[block_id] = index; }
                risc_last_call[block_id] = index;
                has_call = true;
            }
            for input in node.count { risc_note_use(operand(node, input), block_id, index); }
            if node.op == Jump {
                risc_add_predecessor(block_id, node.a);
                for edge in node.c {
                    if live_edge_argument(node, edge) { risc_note_use(edge_values[node.b + edge], block_id, index); }
                }
            } else if node.op == Branch {
                risc_add_predecessor(block_id, node.a);
                risc_add_predecessor(block_id, node.b);
            }
        }
        if debug_values { risc_debug_note_uses(item.end, block_id); }
    }
    plan_machine_branches(risc_values);
    let fixed_slots = risc_plan_fixed();
    var peak = 0;
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        var gpr = [-1; 32];
        var vr = [-1; 32];
        var fp = [-1; 32];
        var next_call = item.first;
        for index in item.first..item.end {
            if next_call <= index {
                next_call = index + 1;
                while next_call < item.end && !risc_returns_from_call(emitted_node(next_call)) { next_call++; }
            }
            let id = instruction_info[index].result as i64;
            if emitted_node(index).op == Removed || machine_fused_compare[index] || id < 0 || !live_values[id] ||
               risc_home(id) >= 0 || risc_rematerialize(id) { continue; }
            let bank = risc_storage_class(values[id].ty);
            if bank == 2 { risc_allocate(id, index, next_call, vr, risc_block_vector[block_id], bank); }
            else if bank == 1 { risc_allocate(id, index, next_call, fp, risc_block_fp[block_id], bank); }
            else { risc_allocate(id, index, next_call, gpr, risc_block_gpr[block_id], bank); }
        }
        var active_spills: SpillInterval[>..<] = [];
        var free_spills: i64[>..<] = [];
        var spill_count = 0;
        for index in item.first..item.end {
            let id = instruction_info[index].result as i64;
            if emitted_node(index).op == Removed || id < 0 || risc_home(id) != RiscSpill { continue; }
            let slot = assign_spill_slot(active_spills, free_spills, spill_count,
                                         index, risc_values[id].last_use);
            risc_values[id].location = RiscSlot + fixed_slots + slot;
        }
        peak = max(peak, spill_count);
    }
    var touched = [false; 32];
    var touched_fp = [false; 32];
    for id in values.len {
        let home = risc_home(id);
        if home < 0 || home >= RiscSlot { continue; }
        let bank = risc_storage_class(values[id].ty);
        if bank == 0 { touched[home] = true; }
        else if bank == 1 { touched_fp[home] = true; }
    }
    for reg in 32 {
        if touched[reg] && risc_callee_saved(reg) { risc_saved.push(reg); }
        if touched_fp[reg] && risc_fp_saved(reg) { risc_saved_fp.push(reg); }
    }
    if has_call && risc_debug_frame_header() == 0 { risc_saved.push(risc_link()); }
    let slots = (fixed_slots + peak) * 16;
    let saves = ((risc_saved.len + risc_saved_fp.len) * 8 + 15) & -16;
    // Windows ARM64 unwind codes require the saved registers near final SP.
    let windows_arm = arm_machine() && debug_windows_output;
    risc_save_prefix = if windows_arm { saves } else { 0 };
    risc_save_base = if windows_arm { 0 } else { slots };
    risc_frame = slots + saves;
}

fn verify_risc_homes() {
    for value, id in values {
        if !live_values[id] || risc_rematerialize(id) ||
           (value.definition >= 0 && machine_fused_compare[value.definition]) { continue; }
        let home = risc_home(id);
        invariant(home >= 0);
        if home >= RiscSlot {
            let locals_end = if arm_machine() && debug_windows_output { risc_frame } else { risc_save_base };
            invariant(risc_slot(home) + machine_storage_width(value.ty) <= locals_end);
        } else {
            let bank = risc_storage_class(value.ty);
            let across = risc_values[id].across_call;
            invariant(risc_register_eligible(home, bank, across, 0) ||
                      risc_register_eligible(home, bank, across, 1));
        }
    }
}

fn risc_read(input: i64, work: i64) -> i64 {
    let value = canonical_value(input);
    if risc_rematerialize(value) { risc_materialize(value, work); return work; }
    let home = risc_home(value);
    invariant(home >= 0);
    if home < RiscSlot {
        if !float_type(values[value].ty) { return home; }
        risc_fp_move(work, home, wide_scalar(values[value].ty), false);
    } else { risc_mem(work, risc_sp(), risc_slot(home), 8, true); }
    return work;
}

fn risc_write(value: i64, reg: i64) {
    if value < 0 || !live_values[value] || risc_rematerialize(value) { return; }
    let home = risc_home(value);
    invariant(home >= 0);
    let ty = values[value].ty;
    var bits = reg;
    if ty == ByteType {
        // All U8 producers, including SIMD reductions, write a narrowed
        // result without modifying an input that may still be live.
        bits = if home < RiscSlot { home } else { risc_work(0) };
        risc_keep_bits(bits, reg, 8);
    }
    if home >= RiscSlot { risc_mem(bits, risc_sp(), risc_slot(home), 8, false); }
    else if float_type(ty) { risc_fp_move(home, bits, wide_scalar(ty), true); }
    else { risc_move(home, bits, native_wide(ty)); }
}

fn risc_destination(value: i64, work: i64) -> i64 {
    if value < 0 { return work; }
    let home = risc_home(value);
    return if home >= 0 && home < RiscSlot && !float_type(values[value].ty) { home } else { work };
}

fn risc_read_fp(input: i64, work: i64, bits: i64) -> i64 {
    let value = canonical_value(input);
    let home = risc_home(value);
    if home >= 0 && home < RiscSlot { return home; }
    let reg = risc_read(input, bits);
    risc_fp_move(work, reg, wide_scalar(values[value].ty), true);
    return work;
}

fn risc_fp_destination(value: i64, work: i64) -> i64 {
    let home = risc_home(value);
    return if home >= 0 && home < RiscSlot { home } else { work };
}

fn risc_write_fp(value: i64, src: i64) {
    if value < 0 || !live_values[value] || risc_rematerialize(value) { return; }
    let home = risc_home(value);
    invariant(home >= 0);
    let wide = wide_scalar(values[value].ty);
    if home < RiscSlot { risc_fp_copy(home, src, wide); }
    else {
        let bits = risc_work(0);
        risc_fp_move(bits, src, wide, false);
        risc_mem(bits, risc_sp(), risc_slot(home), 8, false);
    }
}

fn risc_copy_fp(home: i64, source: i64, input: i64) {
    let temp = if arm_machine() { 5 } else { 31 };
    let dest = if home == MachineCopyTemp { temp } else { home };
    let src = if source == MachineCopyTemp { temp } else { source };
    let bits = risc_work(0);
    let wide = wide_scalar(values[input].ty);
    if src < 0 {
        invariant(input >= 0);
        risc_materialize(input, bits);
    } else if src >= RiscSlot { risc_mem(bits, risc_sp(), risc_slot(src), 8, true); }
    if dest >= RiscSlot {
        if src >= 0 && src < RiscSlot { risc_fp_move(bits, src, wide, false); }
        risc_mem(bits, risc_sp(), risc_slot(dest), 8, false);
    } else if src >= 0 && src < RiscSlot { risc_fp_copy(dest, src, wide); }
    else { risc_fp_move(dest, bits, wide, true); }
}

fn risc_copy_location(home: i64, src: i64, vector: bool, floating: bool, input: i64) {
    if floating { risc_copy_fp(home, src, input); return; }
    let temp = if vector { 3 } else { risc_work(3) };
    let dest = if home == MachineCopyTemp { temp } else { home };
    let scratch = if vector { risc_vector_work(0) } else { risc_work(0) };
    var reg = src;
    if src == MachineCopyTemp { reg = temp; }
    else if src >= RiscSlot {
        reg = if dest < RiscSlot { dest } else { scratch };
        if vector { risc_vec_mem(reg, risc_sp(), risc_slot(src), true); }
        else { risc_mem(reg, risc_sp(), risc_slot(src), 8, true); }
    } else if src < 0 {
        invariant(!vector && input >= 0);
        reg = if dest < RiscSlot { dest } else { scratch };
        risc_materialize(input, reg);
    }
    if dest >= RiscSlot {
        if vector { risc_vec_mem(reg, risc_sp(), risc_slot(dest), false); }
        else { risc_mem(reg, risc_sp(), risc_slot(dest), 8, false); }
    } else if vector { risc_vec_copy(dest, reg); }
    else { risc_move(dest, reg); }
}

fn risc_edge_moves(node: InstructionNode) {
    machine_copies.resize(0);
    for edge in node.c {
        if !live_edge_argument(node, edge) { continue; }
        let input = canonical_value(edge_values[node.b + edge]);
        let phi = phi_values[blocks[node.a].phi_first + edge];
        if risc_rematerialize(phi) { continue; }
        let source = if risc_rematerialize(input) { -1 } else { risc_home(input) };
        let dest = risc_home(phi);
        invariant(dest >= 0);
        if source != dest {
            machine_copies.push(MachineCopy { value: input, source: source, destination: dest, vector: vector_type(values[phi].ty), floating: float_type(values[phi].ty) });
        }
    }
    resolve_machine_copies();
}
