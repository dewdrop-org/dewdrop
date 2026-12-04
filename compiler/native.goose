import x86_encoder;

struct Relocation { offset: i64, routine: i64, kind: i64 = 0, anchor: i64 = 0 }
struct Fixup { displacement: i64, target: i64, register: i64 = 0 }
struct MachineValue {
    last_use: i64 = -1, crosses_edge: bool = false, location: i64 = -1,
    uses: u8 = 0, across_call: bool = false
}
struct NativeSymbol { name: i64 = 0, index: i64 = 0, start: i64 = 0, size: i64 = 0, referenced: bool = false }

let Invoke = 4;
let Ret = 11;
let InvalidInstruction = 12;

var machine_values: MachineValue[>..<] = [];
struct SpillInterval { end: i64, slot: i64 }

fn spill_heap_push(heap: SpillInterval[>..<]&, item: SpillInterval) {
    heap.push(item);
    var child = heap.len - 1;
    while child != 0 {
        let parent = (child - 1) >> 1;
        if heap[parent].end <= heap[child].end { break; }
        let swap = heap[parent]; heap[parent] = heap[child]; heap[child] = swap;
        child = parent;
    }
}

fn spill_heap_pop(heap: SpillInterval[>..<]&) -> SpillInterval {
    let result = heap[0];
    let tail = heap.pop();
    if heap.len != 0 {
        heap[0] = tail;
        var parent = 0;
        while true {
            let left = parent * 2 + 1;
            if left >= heap.len { break; }
            let right = left + 1;
            let child = if right < heap.len && heap[right].end < heap[left].end { right } else { left };
            if heap[parent].end <= heap[child].end { break; }
            let swap = heap[parent]; heap[parent] = heap[child]; heap[child] = swap;
            parent = child;
        }
    }
    result
}

fn assign_spill_slot(active: SpillInterval[>..<]&, free: i64[>..<]&, count: i64&,
                     first: i64, end: i64) -> i64 {
    while active.len != 0 && active[0].end < first { free.push(spill_heap_pop(active).slot); }
    let slot = if free.len != 0 { free.pop() } else { let value = count; count++; value };
    spill_heap_push(active, SpillInterval { end: end, slot: slot });
    slot
}
var native_text: u8[>..<] = [];
var native_rela: u8[>..] = [];
var native_symtab: u8[>..] = [];
var native_strings: u8[>..] = [];
var native_sections: u8[>..] = [];
var native_relocations: Relocation[>..] = [];
var native_fixups: Fixup[>..<] = [];
var native_data_fixups: Fixup[>..] = [];
var native_labels: i64[>..<] = [];
var native_symbols: NativeSymbol[>..] = [];
var machine_branch_compare: i64[>..<] = [];
var machine_fused_compare: bool[>..<] = [];
struct X64MemoryAddress { base: i64 = -1, displacement: i64 = 0 }
var x64_memory_addresses: X64MemoryAddress[>..<] = [];
var x64_fused_address: bool[>..<] = [];

let abi_arguments = [7, 6, 2, 1, 8, 9];  // edi, esi, edx, ecx, r8d, r9d
let saved_registers = [3, 12, 13, 14];   // rbx, r12–r14
let FirstStackSlot = 16;

let MachineCopyTemp = -3;
struct MachineLocation { home: i64, vector: bool, floating: bool }
fn hash(location: MachineLocation) -> u64 {
    return hash_combine(hash_combine(hash(location.home), hash(location.vector)), hash(location.floating));
}
struct MachineCopy {
    value: i64, source: i64, destination: i64, vector: bool,
    floating: bool = false, pending: bool = true, next_source: i64 = -1
}
var machine_copies: MachineCopy[>..<] = [];

fn emit_machine_copy(destination: i64, source: i64, vector: bool, floating: bool, value: i64) {
    if native_arch == NativeX64 { x64_copy_location(destination, source, vector, floating, value); }
    else { risc_copy_location(destination, source, vector, floating, value); }
}

fn resolve_machine_copies() {
    var source_counts = dictionary<MachineLocation, i64> {};
    var source_heads = dictionary<MachineLocation, i64> {};
    var destinations = dictionary<MachineLocation, i64> {};
    var ready: i64[>..<] = [];
    for copy, index in machine_copies {
        let source = MachineLocation { home: copy.source, vector: copy.vector, floating: copy.floating };
        let previous = source_heads.get(source);
        machine_copies[index].next_source = if previous { previous - 1 } else { -1 };
        source_heads.insert(source, index + 1);
        let count = source_counts.get(source);
        source_counts.insert(source, if count { count + 1 } else { 1 });
        let destination = MachineLocation { home: copy.destination, vector: copy.vector, floating: copy.floating };
        invariant(!destinations.get(destination));
        destinations.insert(destination, index + 1);
    }
    for copy, index in machine_copies {
        let destination = MachineLocation { home: copy.destination, vector: copy.vector, floating: copy.floating };
        if !source_counts.get(destination) { ready.push(index); }
    }
    var left = machine_copies.len;
    var cycle = 0;
    while left != 0 {
        if ready.len == 0 {
            while !machine_copies[cycle].pending { cycle++; }
            let copy = machine_copies[cycle];
            let source = MachineLocation { home: copy.source, vector: copy.vector, floating: copy.floating };
            let temporary = MachineLocation { home: MachineCopyTemp, vector: copy.vector, floating: copy.floating };
            emit_machine_copy(MachineCopyTemp, copy.source, copy.vector, copy.floating, copy.value);
            var moved = 0;
            let first = source_heads.get(source);
            var index = -1;
            if first { index = first - 1; } else { invariant(false); }
            while index >= 0 {
                let next = machine_copies[index].next_source;
                if machine_copies[index].pending {
                    machine_copies[index].source = MachineCopyTemp;
                    moved++;
                }
                index = next;
            }
            source_counts.insert(source, 0);
            let temporary_count = source_counts.get(temporary);
            source_counts.insert(temporary, (if temporary_count { temporary_count } else { 0 }) + moved);
            let unblocked = destinations.get(source);
            if unblocked { ready.push(unblocked - 1); } else { invariant(false); }
        }
        let index = ready.pop();
        let copy = machine_copies[index];
        if !copy.pending { continue; }
        emit_machine_copy(copy.destination, copy.source, copy.vector, copy.floating, copy.value);
        machine_copies[index].pending = false;
        left--;
        let source = MachineLocation { home: copy.source, vector: copy.vector, floating: copy.floating };
        let count = source_counts.get(source);
        var remaining = -1;
        if count { remaining = count - 1; } else { invariant(false); }
        invariant(remaining >= 0);
        source_counts.insert(source, remaining);
        if remaining == 0 {
            let unblocked = destinations.get(source);
            if unblocked { ready.push(unblocked - 1); }
        }
    }
}

fn x64_copy_location(home: i64, source: i64, vector: bool, floating: bool, input: i64) {
    let temp = if vector { 5 } else if floating { 4 } else { 11 };
    let dest = if home == MachineCopyTemp { temp } else { home };
    let src = if source == MachineCopyTemp { temp } else { source };
    if vector || floating {
        let width = if vector { 16 } else if wide_scalar(values[input].ty) { 8 } else { 4 };
        var reg = if dest < FirstStackSlot { dest } else { 0 };
        if src < 0 {
            invariant(floating);
            read_native(0, input);
            x86::xmm_bits(native_text, reg, 0, width == 8, true);
        } else if src >= FirstStackSlot {
            invariant(x86::xmm_memory(native_text, reg, 5, x64_slot_disp(src, width), false, width));
        } else { reg = src; }
        if dest >= FirstStackSlot {
            invariant(x86::xmm_memory(native_text, reg, 5, x64_slot_disp(dest, width), true, width));
        } else if reg != dest { x86::packed(native_text, 0x6f, dest, reg); }
        return;
    }
    let wide = native_wide(values[input].ty);
    if src < 0 {
        let reg = if dest < FirstStackSlot { dest } else { 0 };
        read_native(reg, input);
        move_location(dest, reg, wide);
    } else if src >= FirstStackSlot && dest >= FirstStackSlot {
        move_location(0, src, wide);
        move_location(dest, 0, wide);
    } else { move_location(dest, src, wide); }
}

fn x64_edge_moves(node: InstructionNode) {
    machine_copies.resize(0);
    for edge in node.c {
        if !live_edge_argument(node, edge) { continue; }
        let input = canonical_value(edge_values[node.b + edge]);
        let phi = phi_values[blocks[node.a].phi_first + edge];
        if x64_machine_immediate(phi) { continue; }
        let source = if x64_machine_immediate(input) { -1 } else { machine_location(input) };
        let dest = machine_location(phi);
        invariant(dest >= 0);
        if source != dest {
            machine_copies.push(MachineCopy { value: input, source: source, destination: dest, vector: vector_type(values[phi].ty), floating: float_type(values[phi].ty) });
        }
    }
    resolve_machine_copies();
}

fn x64_machine_immediate(value: i64) -> bool {
    if immediate_value(value) { return true; }
    if !freestanding || native_arch != NativeX64 || flow_facts[value].kind != FlowConstant ||
        float_type(values[value].ty) || vector_type(values[value].ty) { return false; }
    let index = values[value].definition;
    return index >= 0 && emitted_node(index).op == Constant;
}

fn note_use(input: i64, block_id: i64, index: i64) {
    let value = canonical_value(input);
    if x64_machine_immediate(value) { return; }
    if values[value].block_id != block_id { machine_values[value].crosses_edge = true; }
    if index > machine_values[value].last_use { machine_values[value].last_use = index; }
    if machine_values[value].uses < 2 { machine_values[value].uses++; }
}

fn machine_location(value: i64) -> i64 {
    return machine_values[value].location;
}

fn plan_machine_branches(homes: const MachineValue[:]) {
    machine_branch_compare.resize(0);
    machine_branch_compare.resize(tape.len, -1);
    machine_fused_compare.resize(0);
    machine_fused_compare.resize(tape.len, false);
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        let index = item.end - 1;
        let branch = emitted_node(index);
        if branch.op != Branch { continue; }
        let condition = canonical_value(operand(branch, 0));
        let def = values[condition].definition;
        if def < item.first || homes[condition].uses != 1 { continue; }
        var previous = index - 1;
        while previous > def && emitted_node(previous).op == Removed { previous--; }
        if previous != def { continue; }
        let compare = emitted_node(def);
        if compare.op < Equal || compare.op > GreaterEqual || float_type(values[operand(compare, 0)].ty) { continue; }
        machine_branch_compare[index] = def;
        machine_fused_compare[def] = true;
    }
}

fn x64_raw_memory_width(op: i64) -> i64 {
    return if op == 264 || op == 265 || op == 267 || op == 268 { 4 }
        else if op == 266 || op == 269 { 8 } else { raw_memory_width(op) };
}

fn plan_x64_raw_addresses() {
    x64_memory_addresses.resize(0);
    x64_fused_address.resize(0);
    x64_fused_address.resize(tape.len, false);
    if !freestanding { return; }
    x64_memory_addresses.resize(tape.len, X64MemoryAddress {});
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        for index in item.first..item.end {
            let node = emitted_node(index);
            if node.op != Call || x64_raw_memory_width(functions[node.a].raw_op) == 0 { continue; }
            let address = canonical_value(operand(node, 0));
            x64_memory_addresses[index].base = address;
            let def = values[address].definition;
            if def < item.first || machine_values[address].uses != 1 { continue; }
            let add = emitted_node(def);
            if add.op != Add { continue; }
            let left = canonical_value(operand(add, 0));
            let right = canonical_value(operand(add, 1));
            let constant = if x64_machine_immediate(right) { right } else if x64_machine_immediate(left) { left } else { -1 };
            if constant < 0 { continue; }
            let displacement = flow_facts[constant].bits as! i64;
            if !fits_signed(displacement, 32) { continue; }
            let base = if constant == right { left } else { right };
            x64_memory_addresses[index] = X64MemoryAddress { base: base, displacement: displacement };
            x64_fused_address[def] = true;
            note_use(base, block_id, index);
        }
    }
}

fn plan_frame() -> i64 {
    machine_values.resize(0);
    machine_values.resize(values.len, MachineValue {});
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        if item.first < 0 { continue; }
        for index in item.first..item.end {
            let inst = emitted_node(index);
            for input_index in inst.count { note_use(operand(inst, input_index), block_id, index); }
            if inst.op == Jump {
                for edge in inst.c {
                    if live_edge_argument(inst, edge) { note_use(edge_values[inst.b + edge], block_id, index); }
                }
            }
        }
    }
    if native_debug_enabled() { plan_native_debug_events(); }
    plan_machine_branches(machine_values);
    plan_x64_raw_addresses();
    let saved_count = if freestanding { 4 } else { 2 };
    var fixed_registers = 0;
    var fixed_slots = 0;
    for id in values.len {
        if freestanding && x64_machine_immediate(id) { continue; }
        if ((values[id].definition < 0 || vector_type(values[id].ty)) && live_values[id]) || machine_values[id].crosses_edge {
            if freestanding && fixed_registers < 2 && live_values[id] &&
                !float_type(values[id].ty) && !vector_type(values[id].ty) {
                machine_values[id].location = saved_registers[2 + fixed_registers];
                fixed_registers++;
                continue;
            }
            machine_values[id].location = FirstStackSlot + fixed_slots;
            fixed_slots += if vector_type(values[id].ty) { 2 } else { 1 };
        }
    }
    var peak_spills = 0;
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        if item.first < 0 { continue; }
        var register_ends = [-1, -1, -1, -1];
        var caller_end = -1;
        var float_ends = [-1; 16];
        var next_call = item.first;
        var active_spills: SpillInterval[>..<] = [];
        var free_spills: i64[>..<] = [];
        var spill_count = 0;
        for index in item.first..item.end {
            if next_call <= index {
                next_call = index + 1;
                while next_call < item.end && !risc_returns_from_call(emitted_node(next_call)) { next_call++; }
            }
            if emitted_node(index).op == Removed || machine_fused_compare[index] || x64_fused_address[index] { continue; }
            let id = instruction_info[index].result as i64;
            if id < 0 || !live_values[id] || machine_location(id) >= 0 ||
                (freestanding && x64_machine_immediate(id)) { continue; }
            let last = machine_values[id].last_use;
            machine_values[id].across_call = last > next_call;
            if float_type(values[id].ty) {
                if last <= next_call {
                    for reg in 6..16 {
                        if float_ends[reg] >= index { continue; }
                        machine_values[id].location = reg;
                        float_ends[reg] = last;
                        break;
                    }
                }
            } else {
                if freestanding && last <= next_call && caller_end < index {
                    machine_values[id].location = 10;
                    caller_end = last;
                    continue;
                }
                for reg in saved_count {
                    if reg >= 2 && reg < 2 + fixed_registers { continue; }
                    if register_ends[reg] >= index { continue; }
                    machine_values[id].location = saved_registers[reg];
                    register_ends[reg] = last;
                    break;
                }
            }
            if machine_location(id) >= 0 { continue; }
            let spill = assign_spill_slot(active_spills, free_spills, spill_count, index, last);
            machine_values[id].location = FirstStackSlot + fixed_slots + spill;
        }
        if spill_count > peak_spills { peak_spills = spill_count; }
    }
    return ((fixed_slots + peak_spills) * 8 + 15) & -16;
}

fn x64_extra_saved_bytes() -> i64 { return if freestanding { 16 } else { 0 }; }

fn x64_slot_disp(home: i64, width: i64) -> i64 {
    return if width == 16 { vector_home_disp(home) } else { -24 - x64_extra_saved_bytes() - 8 * (home - FirstStackSlot) };
}

fn move_location(dst: i64, src: i64, wide: bool = false) {
    if src == dst { return; }
    let width = if wide { 8 } else { 4 };
    if src >= FirstStackSlot {
        invariant(x86::memory(native_text, dst, 5, x64_slot_disp(src, width), width, false));
    } else if dst >= FirstStackSlot {
        invariant(x86::memory(native_text, src, 5, x64_slot_disp(dst, width), width, true));
    } else { invariant(x86::mov_register(native_text, dst, src, wide)); }
}

fn native_wide(ty: i64) -> bool { return wide_scalar(ty) || rodata_sequence(ty) || ty == ByteAddressType || ty == RecordAddressType; }

fn machine_storage_width(ty: i64) -> i64 {
    return if vector_type(ty) { 16 } else if native_wide(ty) { 8 } else { 4 };
}

fn verify_x64_homes(frame: i64) {
    for value, id in values {
        if !live_values[id] || x64_machine_immediate(id) ||
           (value.definition >= 0 && (machine_fused_compare[value.definition] || x64_fused_address[value.definition])) { continue; }
        let home = machine_location(id);
        invariant(home >= 0);
        if home >= FirstStackSlot {
            let width = machine_storage_width(value.ty);
            invariant((home - FirstStackSlot) * 8 + width <= frame);
        } else if float_type(value.ty) {
            // The outgoing XMM0–XMM5 bank and all scratch registers
            // remain free while calls and copies are being lowered.
            invariant(home >= 6 && !machine_values[id].across_call);
        } else {
            invariant(!vector_type(value.ty));
            invariant(home == 3 || home == 12 || (freestanding && (home == 13 || home == 14 ||
                (home == 10 && !machine_values[id].across_call && !machine_values[id].crosses_edge))));
        }
    }
}

fn read_native(reg: i64, input: i64) {
    let value = canonical_value(input);
    let wide = native_wide(values[value].ty);
    if x64_machine_immediate(value) { invariant(x86::mov_imm(native_text, reg, flow_facts[value].bits as! i64, wide)); }
    else {
        let home = machine_location(value);
        if float_type(values[value].ty) && home < FirstStackSlot {
            x86::xmm_bits(native_text, home, reg, wide, false);
        } else { move_location(reg, home, wide); }
    }
}

fn x64_input_register(input: i64, scratch: i64) -> i64 {
    let value = canonical_value(input);
    let home = machine_location(value);
    if !x64_machine_immediate(value) && home >= 0 && home < FirstStackSlot { return home; }
    read_native(scratch, value);
    return scratch;
}

fn write_native(value: i64, reg: i64) {
    if freestanding && x64_machine_immediate(value) { return; }
    let home = machine_location(value);
    let ty = values[value].ty;
    var bits = reg;
    if ty == ByteType {
        bits = if home < FirstStackSlot { home } else { 0 };
        invariant(x86::extend_byte(native_text, bits, reg));
    }
    if float_type(ty) && home < FirstStackSlot { x86::xmm_bits(native_text, home, bits, wide_scalar(ty), true); }
    else { move_location(home, bits, native_wide(ty)); }
}

fn x64_read_fp(input: i64, scratch: i64) -> i64 {
    let value = canonical_value(input);
    let wide = wide_scalar(values[value].ty);
    let width = if wide { 8 } else { 4 };
    let home = machine_location(value);
    if immediate_value(value) {
        read_native(0, input);
        x86::xmm_bits(native_text, scratch, 0, wide, true);
    } else if home >= FirstStackSlot {
        invariant(x86::xmm_memory(native_text, scratch, 5, x64_slot_disp(home, width), false, width));
    } else { return home; }
    return scratch;
}

fn x64_fp_argument(reg: i64, input: i64) {
    let src = x64_read_fp(input, reg);
    if src != reg { x86::packed(native_text, 0x6f, reg, src); }
}

fn x64_write_fp(result: i64, reg: i64) {
    if result < 0 || !live_values[result] || immediate_value(result) { return; }
    let home = machine_location(result);
    if home >= FirstStackSlot {
        let width = if wide_scalar(values[result].ty) { 8 } else { 4 };
        invariant(x86::xmm_memory(native_text, reg, 5, x64_slot_disp(home, width), true, width));
    } else if reg != home { x86::packed(native_text, 0x6f, home, reg); }
}

fn xmm_abi(ty: i64) -> bool {
    let eff = repr_type(ty);
    return float_type(eff) || vector_type(eff);
}

fn abi_register(routine: Signature, ordinal: i64) -> i64, bool {
    let floating = ordinal < routine.parameter_count && xmm_abi(routine.parameter_types[ordinal]);
    var offset = 0;
    for index in ordinal {
        if xmm_abi(routine.parameter_types[index]) == floating { offset++; }
    }
    return if floating { offset } else { abi_arguments[offset] }, floating;
}

fn relative_branch(target: i64, condition: i64 = -1) {
    invariant(x86::jump_rel32(native_text, 0, condition));
    native_fixups.push(Fixup { displacement: native_text.len - 4, target: target });
}

fn comparison(op: i64, signed: bool) -> i64 {
    if op == Equal { return 0x94; }
    if op == NotEqual { return 0x95; }
    if op == Less { return if signed { 0x9c } else { 0x92 }; }
    if op == LessEqual { return if signed { 0x9e } else { 0x96 }; }
    if op == Greater { return if signed { 0x9f } else { 0x97 }; }
    invariant(op == GreaterEqual);
    return if signed { 0x9d } else { 0x93 };
}

fn x64_integer_operation(op: i64) -> x86::IntegerOp {
    return if op == Add { x86::IntegerOp.Add }
        else if op == Subtract { x86::IntegerOp.Subtract }
        else if op == Multiply { x86::IntegerOp.Multiply }
        else if op == BitAnd { x86::IntegerOp.And }
        else if op == BitOr { x86::IntegerOp.Or }
        else if op == BitXor { x86::IntegerOp.Xor }
        else { x86::IntegerOp.Compare };
}

fn x64_integer_rhs(op: x86::IntegerOp, dst: i64, input: i64, wide: bool) {
    let value = canonical_value(input);
    if x64_machine_immediate(value) {
        let bits = flow_facts[value].bits;
        let immediate = if wide { bits as! i64 } else { (bits as! i32) as i64 };
        if op == x86::IntegerOp.Compare && immediate == 0 {
            invariant(x86::alu(native_text, x86::IntegerOp.Test, dst, dst, wide));
            return;
        }
        if x86::alu_immediate(native_text, op, dst, immediate, wide) { return; }
    }
    let right = x64_input_register(input, 1);
    invariant(x86::alu(native_text, op, dst, right, wide));
}

fn native_arithmetic(op: i64, signed: bool, wide: bool = false) {
    if op == ShiftLeft || op == ShiftRight {
        let shift = if op == ShiftLeft { x86::ShiftOp.Left }
                    else if signed { x86::ShiftOp.ArithmeticRight }
                    else { x86::ShiftOp.LogicalRight };
        invariant(x86::shift_cl(native_text, shift, 0, wide));
        return;
    }
    let operation = x64_integer_operation(op);
    invariant(x86::alu(native_text, operation, 0, 1, wide));
    if operation == x86::IntegerOp.Compare {
        invariant(x86::setcc(native_text, comparison(op, signed) & 15, 0));
        invariant(x86::extend_byte(native_text, 0, 0));
    }
}

fn x64_freestanding_arithmetic(node: InstructionNode, result: i64) {
    let left = operand(node, 0);
    let right = canonical_value(operand(node, 1));
    let ty = values[left].ty;
    let wide = wide_scalar(ty);
    let signed = node.a == 1;
    let op = node.op;
    let home = machine_location(result);
    let dest = if home >= 0 && home < FirstStackSlot &&
        (home != machine_location(right) || canonical_value(left) == right) { home } else { 0 };
    if op == ShiftLeft || op == ShiftRight {
        read_native(dest, left);
        if x64_machine_immediate(right) {
            let mask = if ty == ByteType { 7 } else if wide { 63 } else { 31 };
            x86::shift_imm(native_text, dest, (flow_facts[right].bits as! i64) & mask, op == ShiftRight, wide, signed);
        } else {
            read_native(1, right);
            if ty == ByteType { x86::arith_imm8(native_text, 4, 1, 7); }
            let shift = if op == ShiftLeft { x86::ShiftOp.Left }
                else if signed { x86::ShiftOp.ArithmeticRight } else { x86::ShiftOp.LogicalRight };
            invariant(x86::shift_cl(native_text, shift, dest, wide));
        }
    } else {
        let operation = x64_integer_operation(op);
        if operation == x86::IntegerOp.Compare {
            let reg = x64_input_register(left, 0);
            x64_integer_rhs(operation, reg, right, wide);
            invariant(x86::setcc(native_text, comparison(op, signed) & 15, dest));
            invariant(x86::extend_byte(native_text, dest, dest));
        } else {
            read_native(dest, left);
            x64_integer_rhs(operation, dest, right, wide);
        }
    }
    if live_values[result] { write_native(result, dest); }
}

fn native_call(id: i64) {
    invariant(retained_routines[id]);
    invariant(x86::call_rel32(native_text));
    native_relocations.push(Relocation { offset: native_text.len - 4, routine: id });
}

fn jump_over(condition: i64) -> i64 {
    invariant(x86::jump_rel32(native_text, 0, condition));
    return native_text.len - 4;
}

fn close_jump(displacement: i64) {
    invariant(x86::patch_rel32(native_text, displacement, native_text.len));
}

fn native_trap(reason: i64) {
    invariant(x86::mov_imm(native_text, abi_arguments[0], reason));
    native_call(rt_numeric_trap);
    x86::ud2(native_text);
}

fn native_float(node: InstructionNode, result: i64, wide: bool) {
    let op = node.op;
    let left = x64_read_fp(operand(node, 0), 0);
    let right = x64_read_fp(operand(node, 1), 1);
    if op < Equal || op > GreaterEqual {
        let opcode = if op == Add { 0x58 } else if op == Subtract { 0x5c }
                     else if op == Multiply { 0x59 } else { 0x5e };
        let home = machine_location(result);
        let dest = if home >= 0 && home < FirstStackSlot { home } else { 0 };
        invariant(dest != right || dest == left);
        if dest != left { x86::packed(native_text, 0x6f, dest, left); }
        x86::float_binary(native_text, opcode, wide, dest, right);
        x64_write_fp(result, dest);
        return;
    }
    x86::float_compare(native_text, wide, left, right);
    let cc = if op == Greater { 7 } else if op == GreaterEqual { 3 } else { comparison(op, false) & 15 };
    invariant(x86::setcc(native_text, cc, 0));
    if op != Greater && op != GreaterEqual {
        invariant(x86::setcc(native_text, if op == NotEqual { 10 } else { 11 }, 1));
        invariant(x86::extend_byte(native_text, 1, 1));
        invariant(x86::extend_byte(native_text, 0, 0));
        invariant(x86::alu(native_text, if op == NotEqual { x86::IntegerOp.Or } else { x86::IntegerOp.And }, 0, 1));
    } else { invariant(x86::extend_byte(native_text, 0, 0)); }
    if live_values[result] { write_native(result, 0); }
}

fn native_integer_division(op: i64, signed: bool, wide: bool) {
    if op == Remainder && signed {
        invariant(x86::mov_imm(native_text, 2, -1, wide));
        invariant(x86::alu(native_text, x86::IntegerOp.Compare, 1, 2, wide));
        let actual = jump_over(5);
        invariant(x86::alu(native_text, x86::IntegerOp.Xor, 0, 0));
        let done = jump_over(-1);
        close_jump(actual);
        x86::divide_accumulator(native_text, true, wide);
        move_location(0, 2, wide);
        close_jump(done);
    } else {
        x86::divide_accumulator(native_text, signed, wide);
        if op == Remainder { move_location(0, 2, wide); }
    }
}

fn lower_native(index: i64, frame_bytes: i64, routine: Signature, next_block: i64) {
    let node = emitted_node(index);
    if node.op == Removed || machine_fused_compare[index] || x64_fused_address[index] { return; }
    let result = instruction_info[index].result as i64;
    if freestanding && node.op == Constant && x64_machine_immediate(result) { return; }
    if vector_instruction(node.op) {
        native_vector(node, result);
        return;
    }
    if (node.op >= Add && node.op <= GreaterEqual) || node.op == Divide {
        let ty = values[operand(node, 0)].ty;
        if float_type(ty) { native_float(node, result, wide_scalar(ty)); return; }
    }
    if node.op == ReduceBytes {
        native_reduce_bytes(node);
    } else if node.op == Constant {
        invariant(x86::mov_imm(native_text, 0, constant_bits(node) as! i64, native_wide(values[result].ty)));
    } else if node.op == Parameter {
        let reg, floating = abi_register(routine, node.a);
        if vector_type(values[result].ty) { write_vector(result, reg); return; }
        if floating { x64_write_fp(result, reg); return; }
        else { move_location(0, reg, native_wide(values[result].ty)); }
    } else if node.op == Rebrand {
        if vector_type(values[result].ty) {
            read_vector(0, operand(node, 0)); write_vector(result, 0); return;
        }
        if float_type(values[result].ty) {
            x64_fp_argument(0, operand(node, 0)); x64_write_fp(result, 0); return;
        }
        read_native(0, operand(node, 0));
    } else if node.op == ShiftRightImmediate || node.op == KeepLowBits {
        let value = operand(node, 0);
        let wide = wide_scalar(values[value].ty);
        read_native(0, value);
        if node.op == ShiftRightImmediate { x86::shift_imm(native_text, 0, node.a, true, wide); }
        else {
            invariant(x86::mov_imm(native_text, 1, low_bits_mask(node.a) as! i64, wide));
            invariant(x86::alu(native_text, x86::IntegerOp.And, 0, 1, wide));
        }
    } else if node.op == ExtractLow32 || node.op == ExtractHigh32 || node.op == Float32FromBits {
        read_native(0, operand(node, 0));
        if node.op == ExtractHigh32 { x86::shift_imm(native_text, 0, 32, true, true); }
    } else if node.op == Join64 {
        read_native(0, operand(node, 0));
        let high = canonical_value(operand(node, 1));
        if !freestanding || !x64_machine_immediate(high) || flow_facts[high].bits != 0 {
            read_native(1, high);
            x86::shift_imm(native_text, 1, 32, false, true);
            invariant(x86::alu(native_text, x86::IntegerOp.Or, 0, 1, true));
        }
    } else if node.op == Call {
        let callee = abi_signature(functions[node.a]);
        if freestanding && x64_memory_addresses[index].base >= 0 {
            let address = x64_memory_addresses[index];
            let base = x64_input_register(address.base, 0);
            let store = node.count == 2;
            let home = if result >= 0 { machine_location(result) } else { -1 };
            let reg = if store { x64_input_register(operand(node, 1), 1) }
                else if home >= 0 && home < FirstStackSlot { home } else { 0 };
            invariant(x86::memory(native_text, reg, base, address.displacement,
                                  x64_raw_memory_width(callee.raw_op), store));
            if !store && result >= 0 && live_values[result] { write_native(result, reg); }
            return;
        }
        for index in node.count {
            let value = operand(node, index);
            let reg, floating = abi_register(callee, index);
            if vector_type(values[value].ty) { read_vector(reg, value); }
            else if floating { x64_fp_argument(reg, value); }
            else { read_native(reg, value); }
        }
        if callee.raw_op == RawSymbolAddress {
            native_text.append([0x48, 0x8d, 0x05]); // lea rax, [rip+disp32]
            native_relocations.push(Relocation { offset: native_text.len, routine: node.a, kind: 2 });
            little(native_text, 0, 4);
        } else if callee.raw_op != 0 { emit_x64_raw(callee.raw_op); }
        else { machine(Invoke, node.a, 0); }
        let callee_result = repr_type(callee.result);
        if vector_type(callee_result) {
            if result >= 0 && live_values[result] { write_vector(result, 0); }
            return;
        }
        if float_type(callee_result) { x64_write_fp(result, 0); return; }
    } else if node.op == ObjectAlloc {
        invariant(x86::mov_imm(native_text, abi_arguments[0], node.a));
        invariant(x86::mov_imm(native_text, abi_arguments[1], node.b));
        native_call(rt_object);
    } else if node.op == SlotLoad || node.op == SlotStore {
        read_native(abi_arguments[0], operand(node, 0));
        invariant(x86::mov_imm(native_text, abi_arguments[1], node.a));
        if node.op == SlotStore { read_native(abi_arguments[2], operand(node, 1)); }
        native_call(if node.op == SlotLoad { rt_get } else { rt_set });
    } else if node.op == RootCheck {
        invariant(x86::mov_imm(native_text, abi_arguments[0], node.a));
        read_native(abi_arguments[1], operand(node, 0));
        native_call(rt_check);
    } else if node.op == RecordAddress {
        invariant(x86::mov_imm(native_text, abi_arguments[0], node.a));
        read_native(abi_arguments[1], operand(node, 0));
        invariant(x86::mov_imm(native_text, abi_arguments[2], layouts[roots[node.a].layout].size));
        invariant(x86::mov_imm(native_text, abi_arguments[3], 0));
        invariant(x86::mov_imm(native_text, abi_arguments[4], 1));
        native_call(rt_field_address);
    } else if node.op == FailGuard {
        native_trap(node.a);
    } else if node.op == Unreachable {
        machine(InvalidInstruction, 0, 0);
    } else if node.op == Return {
        let value = operand(node, 0);
        if vector_type(values[value].ty) { read_vector(0, value); }
        else if float_type(values[value].ty) { x64_fp_argument(0, value); }
        else { read_native(0, value); }
        machine(Ret, frame_bytes, 0);
    } else if node.op == Jump {
        x64_edge_moves(node);
        if node.a != next_block { relative_branch(node.a); }
    } else if node.op == Branch {
        var condition = 5;
        let fused = machine_branch_compare[index];
        if fused >= 0 {
            let compare = emitted_node(fused);
            let left = operand(compare, 0);
            let wide = native_wide(values[left].ty);
            if freestanding {
                let reg = x64_input_register(left, 0);
                x64_integer_rhs(x86::IntegerOp.Compare, reg, operand(compare, 1), wide);
            } else {
                read_native(0, left);
                read_native(1, operand(compare, 1));
                invariant(x86::alu(native_text, x86::IntegerOp.Compare, 0, 1, wide));
            }
            condition = comparison(compare.op, compare.a == 1) & 15;
        } else {
            read_native(0, operand(node, 0));
            invariant(x86::alu(native_text, x86::IntegerOp.Test, 0, 0));
        }
        if node.a == next_block { relative_branch(node.b, condition ^ 1); }
        else {
            relative_branch(node.a, condition);
            if node.b != next_block { relative_branch(node.b); }
        }
    } else if node.op == Negate {
        let ty = values[result].ty;
        read_native(0, operand(node, 0));
        if float_type(ty) {
            let wide = wide_scalar(ty);
            invariant(x86::mov_imm(native_text, 1, if wide { -9223372036854775807 - 1 } else { 2147483648 }, wide));
            invariant(x86::alu(native_text, x86::IntegerOp.Xor, 0, 1, wide));
        } else { x86::negate(native_text, wide_scalar(ty)); }
    } else if node.op == DataAddress {
        native_text.append([0x48, 0x8d, 0x05]); // lea rax, [rip + disp32]
        native_data_fixups.push(Fixup { displacement: native_text.len, target: node.a });
        little(native_text, 0, 4);
    } else if memory_load(node.op) || memory_store(node.op) {
        let store = memory_store(node.op);
        read_native(0, operand(node, 0));
        if store { read_native(1, operand(node, 1)); }
        invariant(x86::memory(native_text, if store { 1 } else { 0 }, 0, node.a, memory_width(node.op), store));
    } else if node.op == ByteAddress {
        read_native(0, operand(node, 0));
        read_native(1, operand(node, 1));
        invariant(x86::alu(native_text, x86::IntegerOp.Add, 0, 1, true));
    } else if node.op == CheckBounds {
        read_native(0, operand(node, 0));
        read_native(1, operand(node, 1));
        invariant(x86::alu(native_text, x86::IntegerOp.Compare, 0, 1));
        let ok = jump_over(2); // index < length (unsigned)
        native_trap(3);
        close_jump(ok);
    } else if node.op == IsNull {
        read_native(0, operand(node, 0));
        invariant(x86::alu(native_text, x86::IntegerOp.Test, 0, 0, true));
        invariant(x86::setcc(native_text, 4, 0));
        invariant(x86::extend_byte(native_text, 0, 0));
    } else if node.op == CheckNonZero || node.op == CheckNull || node.op == CheckTrue {
        let value = operand(node, 0);
        read_native(0, value);
        invariant(x86::alu(native_text, x86::IntegerOp.Test, 0, 0, native_wide(values[value].ty)));
        let ok = jump_over(5);
        native_trap(if node.op == CheckNull { 2 } else if node.op == CheckTrue { 4 } else { 0 });
        close_jump(ok);
    } else if node.op == CheckDivisionOverflow {
        let left = operand(node, 0);
        let wide = wide_scalar(values[left].ty);
        read_native(0, left);
        invariant(x86::mov_imm(native_text, 2, if wide { -9223372036854775807 - 1 } else { 2147483648 }, wide));
        invariant(x86::alu(native_text, x86::IntegerOp.Compare, 0, 2, wide));
        let not_minimum = jump_over(5);
        read_native(1, operand(node, 1));
        invariant(x86::mov_imm(native_text, 2, -1, wide));
        invariant(x86::alu(native_text, x86::IntegerOp.Compare, 1, 2, wide));
        let not_negative_one = jump_over(5);
        native_trap(1);
        close_jump(not_minimum);
        close_jump(not_negative_one);
    } else if freestanding && node.op != Divide && node.op != Remainder {
        x64_freestanding_arithmetic(node, result);
        return;
    } else {
        let left = operand(node, 0);
        let ty = values[left].ty;
        read_native(0, left);
        read_native(1, operand(node, 1));
        if ty == ByteType && (node.op == ShiftLeft || node.op == ShiftRight) {
            invariant(x86::mov_imm(native_text, 2, 7));
            invariant(x86::alu(native_text, x86::IntegerOp.And, 1, 2));
        }
        if node.op == Divide || node.op == Remainder { native_integer_division(node.op, node.a == 1, wide_scalar(ty)); }
        else { native_arithmetic(node.op, node.a == 1, wide_scalar(ty)); }
    }
    if result >= 0 && live_values[result] {
        let ty = values[result].ty;
        let foreign_bool = ty == Bool &&
            ((node.op == Parameter && exposed(routine)) ||
             (node.op == Call && (functions[node.a].kind == Host || functions[node.a].kind == HostCallback)));
        if foreign_bool { invariant(x86::extend_byte(native_text, 0, 0)); }
        write_native(result, 0);
    }
}

fn machine(op: i64, a: i64, b: i64) {
    if op == Invoke { native_call(a); }
    else if op == InvalidInstruction {
        x86::ud2(native_text);
    } else if op == Ret {
        let debugging = native_debug_enabled();
        if debugging {
            native_debug_epilogue();
            native_debug_rule(0x0a);
        }
        if a != 0 { invariant(x86::adjust_rsp(native_text, a, false)); }
        if freestanding {
            invariant(x86::stack_register(native_text, 14, true));
            if debugging { native_debug_rule(0xc0, 14); }
            invariant(x86::stack_register(native_text, 13, true));
            if debugging { native_debug_rule(0xc0, 13); }
        }
        invariant(x86::stack_register(native_text, 12, true));
        if debugging { native_debug_rule(0xc0, 12); }
        invariant(x86::stack_register(native_text, 3, true));
        if debugging { native_debug_rule(0xc0, 3); }
        invariant(x86::stack_register(native_text, 5, true));
        if debugging {
            native_debug_rule(0xc0, 6);
            native_debug_rule(0x0c, 7, 8);
        }
        x86::ret(native_text);
        if debugging { native_debug_rule(0x0b); }
    } else { invariant(false); }
}

fn native_function(id: i64) {
    while native_symbols.len < functions.len { native_symbols.push(NativeSymbol {}); }
    let debugging = native_debug_enabled();
    if debugging && debug_optimization() { native_debug_layout(); }
    let body_frame = plan_frame();
    verify_x64_homes(body_frame);
    let frame_bytes = if debugging { native_debug_begin(body_frame) } else { body_frame };
    let routine = abi_signature(functions[id]);
    while native_text.len % 16 != 0 { x86::nop(native_text); }
    let start = native_text.len;
    native_fixups.resize(0);
    native_labels.resize(0);
    if debugging { native_debug_line(functions[id].name, 0); }
    invariant(x86::stack_register(native_text, 5, false));
    if debugging {
        native_debug_rule(0x0c, 7, 16);
        native_debug_rule(0x80, 6, 16);
    }
    invariant(x86::mov_register(native_text, 5, 4, true));
    if debugging { native_debug_rule(0x0c, 6, 16); }
    invariant(x86::stack_register(native_text, 3, false));
    if debugging { native_debug_rule(0x80, 3, 24); }
    invariant(x86::stack_register(native_text, 12, false));
    if debugging { native_debug_rule(0x80, 12, 32); }
    if freestanding {
        invariant(x86::stack_register(native_text, 13, false));
        if debugging { native_debug_rule(0x80, 13, 40); }
        invariant(x86::stack_register(native_text, 14, false));
        if debugging { native_debug_rule(0x80, 14, 48); }
    }
    if frame_bytes != 0 { invariant(x86::adjust_rsp(native_text, frame_bytes, true)); }
    native_labels.resize(blocks.len, -1);
    for block_id, ordinal in lowered_blocks {
        let item = blocks[block_id];
        native_labels[block_id] = native_text.len;
        if debugging && !debug_optimization() && ordinal > 0 { native_debug_opt_join(); }
        let next_block = if ordinal + 1 < lowered_blocks.len { lowered_blocks[ordinal + 1] } else { -1 };
        for index in item.first..item.end {
            if debugging { native_debug_at(index, block_id); }
            let inlined_leaf = debugging && !debug_optimization() && tape[index].op == Call &&
                               emitted_node(index).op != Call && emitted_node(index).op != Removed &&
                               instruction_info[index].source >= 0;
            if inlined_leaf { native_debug_inline_enter(instruction_info[index].source, tape[index].a); }
            if debugging { native_debug_opt_instruction(index); }
            lower_native(index, frame_bytes, routine, next_block);
            if inlined_leaf { native_debug_inline_exit(); }
        }
        if debugging { native_debug_at(item.end, block_id); }
    }
    for fixup in native_fixups {
        let target = native_labels[fixup.target];
        invariant(target >= 0);
        invariant(x86::patch_rel32(native_text, fixup.displacement, target));
    }
    native_symbols[id].start = start;
    native_symbols[id].size = native_text.len - start;
    if debugging { native_debug_finish(start); }
}

fn string_entry(out: u8[>..]&, name: const u8[:]) -> i64 {
    let offset = out.len;
    out.append(name);
    byte(out, 0);
    offset
}

fn elf_symbol(id: i64, global_symbol: bool) {
    let symbol = native_symbols[id];
    let routine = functions[id];
    var variant = false;
    if native_arch == NativeRV64 && routine.kind == Private {
        let abi = abi_signature(routine);
        variant = vector_type(repr_type(abi.result));
        for index in abi.parameter_count { variant = variant || vector_type(repr_type(abi.parameter_types[index])); }
    }
    native_symbols[id].index = native_symtab.len / 24;
    little(native_symtab, symbol.name, 4);
    byte(native_symtab, if routine.raw_op == RawSymbolAddress { 0x10 } else if global_symbol { 0x12 } else { 0x02 });
    byte(native_symtab, if variant { 0x80 } else { 0 }); // STO_RISCV_VARIANT_CC
    little(native_symtab, if routine.kind >= Private { 1 } else { 0 }, 2);
    little(native_symtab, symbol.start, 8);
    little(native_symtab, symbol.size, 8);
}

fn elf_mapping_symbol(name: const u8[:], offset: i64) {
    little(native_symtab, string_entry(native_strings, name), 4);
    little(native_symtab, 0, 2); // STB_LOCAL, STT_NOTYPE
    little(native_symtab, 1, 2); // .text
    little(native_symtab, offset, 8);
    little(native_symtab, 0, 8);
}

fn riscv_attributes() {
    let arch = if rv_uses_vectors && native_fp16 {
        if rv_raw_atomic_extension { "rv64i2p1_m2p0_a2p1_f2p2_d2p2_v1p0_zfhmin1p0_zicsr2p0_zmmul1p0_zve32f1p0_zve32x1p0_zve64d1p0_zve64f1p0_zve64x1p0_zvfh1p0_zvfhmin1p0_zvl128b1p0_zvl32b1p0_zvl64b1p0" }
        else { "rv64i2p1_m2p0_f2p2_d2p2_v1p0_zfhmin1p0_zicsr2p0_zmmul1p0_zve32f1p0_zve32x1p0_zve64d1p0_zve64f1p0_zve64x1p0_zvfh1p0_zvfhmin1p0_zvl128b1p0_zvl32b1p0_zvl64b1p0" }
    } else if rv_uses_vectors {
        if rv_raw_atomic_extension { "rv64i2p1_m2p0_a2p1_f2p2_d2p2_v1p0_zicsr2p0_zmmul1p0_zve32f1p0_zve32x1p0_zve64d1p0_zve64f1p0_zve64x1p0_zvl128b1p0_zvl32b1p0_zvl64b1p0" }
        else { "rv64i2p1_m2p0_f2p2_d2p2_v1p0_zicsr2p0_zmmul1p0_zve32f1p0_zve32x1p0_zve64d1p0_zve64f1p0_zve64x1p0_zvl128b1p0_zvl32b1p0_zvl64b1p0" }
    } else if rv_raw_atomic_extension {
        "rv64i2p1_m2p0_a2p1_f2p2_d2p2_zicsr2p0_zmmul1p0"
    } else { "rv64i2p1_m2p0_f2p2_d2p2_zicsr2p0_zmmul1p0" };
    let file_size = 5 + 2 + 1 + arch.len + 1;
    byte(artifact, 65); // attributes format A
    little(artifact, 10 + file_size, 4);
    artifact.append("riscv");
    byte(artifact, 0);
    byte(artifact, 1); // Tag_File
    little(artifact, file_size, 4);
    artifact.append([4, 16, 5]); // stack alignment, then architecture string
    artifact.append(arch);
    byte(artifact, 0);
}

fn elf_section(name: i64, kind: i64, flags: i64, offset: i64, size: i64,
               link: i64, info: i64, alignment: i64, entry_size: i64) {
    little(artifact, name, 4);
    little(artifact, kind, 4);
    little(artifact, flags, 8);
    little(artifact, 0, 8);
    little(artifact, offset, 8);
    little(artifact, size, 8);
    little(artifact, link, 4);
    little(artifact, info, 4);
    little(artifact, alignment, 8);
    little(artifact, entry_size, 8);
}

fn native_object() {
    while native_symbols.len < functions.len { native_symbols.push(NativeSymbol {}); }
    byte(native_strings, 0);
    for routine, id in functions {
        if !retained_routines[id] { continue; }
        let name_start = native_strings.len;
        if routine.kind == Runtime {
            native_strings.append("dd_");
            string_entry(native_strings, routine.runtime_name);
        } else if routine.kind < Private && routine.import_module.len != 0 {
            string_entry(native_strings, routine.import_field);
        } else {
            if !freestanding || !exposed(routine) {
                native_strings.append(if routine.kind >= Private { "dw_" } else { "dh_" });
            }
            if routine.specialization < 0 && routine.owner < 0 {
                string_entry(native_strings, spelling(routine.name));
            } else {
                native_strings.append(spelling(routine.name));
                native_strings.append(".$");
                let digits = "0123456789abcdef";
                for digit in 8 { byte(native_strings, digits[(id >> ((7 - digit) * 4)) & 15]); }
                byte(native_strings, 0);
            }
        }
        native_symbols[id].name = name_start;
    }
    for relocation in native_relocations { native_symbols[relocation.routine].referenced = true; }
    var data_start = -1;
    if native_data_fixups.len != 0 {
        zero_align(native_text, 4);
        let base = native_text.len;
        data_start = base;
        native_text.append(literal_data);
        for fixup in native_data_fixups {
            if native_arch == NativeX64 {
                invariant(x86::patch_rel32(native_text, fixup.displacement, base + fixup.target));
            } else { risc_patch_address(fixup, base + fixup.target); }
        }
    }
    for index in 24 { byte(native_symtab, 0); }
    // A stable STT_FILE prevents BFD from inventing one from the input path.
    little(native_symtab, string_entry(native_strings, "dewdrop"), 4);
    byte(native_symtab, 4);
    byte(native_symtab, 0);
    little(native_symtab, 0xfff1, 2); // SHN_ABS
    little(native_symtab, 0, 8);
    little(native_symtab, 0, 8);
    if native_arch != NativeX64 && native_text.len > 0 {
        elf_mapping_symbol("$x", 0);
        if data_start >= 0 { elf_mapping_symbol("$d", data_start); }
    }
    for routine, id in functions {
        if retained_routines[id] && routine.kind >= Private && !exposed(routine) { elf_symbol(id, false); }
    }
    if native_arch == NativeRV64 {
        for relocation, index in native_relocations {
            if relocation.kind != 24 { continue; } // R_RISCV_PCREL_LO12_I
            native_relocations[index].anchor = native_symtab.len / 24;
            little(native_symtab, 0, 4); // unnamed STB_LOCAL, STT_NOTYPE
            little(native_symtab, 0, 2);
            little(native_symtab, 1, 2); // .text
            little(native_symtab, relocation.offset - 4, 8);
            little(native_symtab, 0, 8);
        }
    }
    let first_global = native_symtab.len / 24;
    for routine, id in functions {
        if !retained_routines[id] { continue; }
        if routine.kind >= Private && !exposed(routine) { continue; }
        if routine.kind < Private && !native_symbols[id].referenced { continue; }
        elf_symbol(id, true);
    }
    for relocation in native_relocations {
        little(native_rela, relocation.offset, 8);
        let kind = if relocation.kind != 0 { relocation.kind }
                   else if native_arch == NativeAArch64 { 283 } else if native_arch == NativeRV64 { 19 } else { 4 };
        let symbol = if relocation.anchor != 0 { relocation.anchor } else { native_symbols[relocation.routine].index };
        little(native_rela, (symbol << 32) | kind, 8);
        little(native_rela, if native_arch == NativeX64 { -4 } else { 0 }, 8);
    }

    byte(native_sections, 0);
    let text_name = string_entry(native_sections, ".text");
    let rela_name = string_entry(native_sections, ".rela.text");
    let sym_name = string_entry(native_sections, ".symtab");
    let str_name = string_entry(native_sections, ".strtab");
    let names_name = string_entry(native_sections, ".shstrtab");
    let stack_name = string_entry(native_sections, ".note.GNU-stack");
    let attributes_name = if native_arch == NativeRV64 { string_entry(native_sections, ".riscv.attributes") } else { 0 };
    var imports: u8[>..] = [];
    for routine, id in functions {
        if !freestanding && retained_routines[id] && native_symbols[id].referenced && routine.kind < Private && routine.import_module.len != 0 {
            string_entry(imports, routine.import_module);
            string_entry(imports, routine.import_field);
        }
    }
    let imports_name = if imports.len != 0 { string_entry(native_sections, ".dew.extern") } else { 0 };
    let debug_name = if native_debug_payload.len != 0 { string_entry(native_sections, ".dew.debug") } else { 0 };

    // ELF64 little-endian relocatable object.
    artifact.append([127, 69, 76, 70, 2, 1, 1]);
    for index in 9 { byte(artifact, 0); }
    little(artifact, 1, 2);
    little(artifact, if native_arch == NativeAArch64 { 183 } else if native_arch == NativeRV64 { 243 } else { 62 }, 2);
    little(artifact, 1, 4);
    little(artifact, 0, 8);
    little(artifact, 0, 8);
    let shoff = artifact.len;
    little(artifact, 0, 8);
    little(artifact, if native_arch == NativeRV64 { 4 } else { 0 }, 4); // RV64 LP64D
    little(artifact, 64, 2);
    little(artifact, 0, 2);
    little(artifact, 0, 2);
    little(artifact, 64, 2);
    let base_sections = if native_arch == NativeRV64 { 8 } else { 7 };
    little(artifact, base_sections + (if imports.len != 0 { 1 } else { 0 }) + (if debug_name != 0 { 1 } else { 0 }), 2);
    little(artifact, 5, 2);

    let text_at = artifact.len;
    artifact.append(native_text);
    zero_align(artifact, 8);
    let rela_at = artifact.len;
    artifact.append(native_rela);
    let sym_at = artifact.len;
    artifact.append(native_symtab);
    let str_at = artifact.len;
    artifact.append(native_strings);
    let names_at = artifact.len;
    artifact.append(native_sections);
    let attributes_at = artifact.len;
    if native_arch == NativeRV64 { riscv_attributes(); }
    let attributes_size = artifact.len - attributes_at;
    let imports_at = artifact.len;
    artifact.append(imports);
    let debug_at = artifact.len;
    if debug_name != 0 { artifact.append(native_debug_payload); }
    zero_align(artifact, 8);
    patch32(artifact, shoff, artifact.len);

    elf_section(0, 0, 0, 0, 0, 0, 0, 0, 0);
    elf_section(text_name, 1, 6, text_at, native_text.len, 0, 0, 16, 0);
    elf_section(rela_name, 4, 0x40, rela_at, native_rela.len, 3, 1, 8, 24);
    elf_section(sym_name, 2, 0, sym_at, native_symtab.len, 4, first_global, 8, 24);
    elf_section(str_name, 3, 0, str_at, native_strings.len, 0, 0, 1, 0);
    elf_section(names_name, 3, 0, names_at, native_sections.len, 0, 0, 1, 0);
    elf_section(stack_name, 1, 0, 0, 0, 0, 0, 1, 0);
    if native_arch == NativeRV64 {
        elf_section(attributes_name, 0x70000003, 0, attributes_at, attributes_size, 0, 0, 1, 0);
    }
    if imports.len != 0 { elf_section(imports_name, 1, 0, imports_at, imports.len, 0, 0, 1, 0); }
    if debug_name != 0 { elf_section(debug_name, 1, 0, debug_at, native_debug_payload.len, 0, 0, 1, 0); }
}
