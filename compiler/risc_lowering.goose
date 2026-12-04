fn risc_bank(ty: i64) -> i64 {
    let eff = repr_type(ty);
    if float_type(eff) || (arm_machine() && vector_type(eff)) { return 1; }
    return if vector_type(eff) { 2 } else { 0 };
}

fn risc_abi_register(routine: Signature, ordinal: i64) -> i64 {
    let ty = repr_type(routine.parameter_types[ordinal]);
    let bank = risc_bank(ty);
    var offset = 0;
    for index in ordinal {
        if risc_bank(routine.parameter_types[index]) == bank { offset++; }
    }
    return if vector_type(ty) { risc_vec_arg(offset) }
           else if float_type(ty) { risc_fp_arg(offset) }
           else { risc_arg(offset) };
}

fn risc_to_abi(reg: i64, input: i64) {
    let ty = values[input].ty;
    if vector_type(ty) { risc_vec_copy(reg, risc_read_vector(input, reg)); }
    else if float_type(ty) { risc_fp_copy(reg, risc_read_fp(input, reg, risc_work(0)), wide_scalar(ty)); }
    else { risc_move(reg, risc_read(input, risc_work(0)), native_wide(ty)); }
}

fn risc_keep_bits(dst: i64, src: i64, bits: i64, wide: bool = false) {
    if arm_machine() {
        risc_word((if wide { 0xd3400000 } else { 0x53000000 }) | (bits - 1) << 10 | src << 5 | dst);
    } else if bits < 12 {
        let mask = (1 << bits) - 1;
        invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.And, dst, src, mask));
    } else {
        let shift = (if wide { 64 } else { 32 }) - bits;
        risc_shift(dst, src, shift, true, wide);
        risc_shift(dst, dst, shift, false, wide);
    }
}

fn risc_trap(reason: i64) {
    let width = rv_vector_width;
    risc_const(risc_arg(0), reason as u64);
    risc_call(rt_numeric_trap);
    risc_break();
    // The only path that reaches the continuation bypasses this call.
    rv_vector_width = width;
}

fn risc_guard(node: InstructionNode) {
    let left = operand(node, 0);
    let a = risc_read(left, risc_work(0));
    let wide = native_wide(values[left].ty);
    if node.op == CheckDivisionOverflow {
        let cmp = risc_work(2);
        risc_const(cmp, if wide { 9223372036854775808 } else { 2147483648 as u64 }, wide);
        let not_min = risc_cond_jump(NotEqual, a, cmp, wide);
        let b = risc_read(operand(node, 1), risc_work(1));
        risc_const(cmp, 18446744073709551615, wide);
        let not_negative_one = risc_cond_jump(NotEqual, b, cmp, wide);
        risc_trap(1);
        risc_patch_jump(not_min, native_text.len);
        risc_patch_jump(not_negative_one, native_text.len);
    } else {
        let bounds = node.op == CheckBounds;
        let b = if bounds { risc_read(operand(node, 1), risc_work(1)) } else { risc_zero() };
        let ok = risc_cond_jump(if bounds { Less } else { NotEqual }, a, b, wide);
        let reason = match node.op { CheckNull => 2, CheckBounds => 3, CheckTrue => 4, _ => 0 };
        risc_trap(reason);
        risc_patch_jump(ok, native_text.len);
    }
}

fn risc_debug_frame_header() -> i64 {
    return if arm_machine() && native_debug_enabled() && debug_optimization() { 16 } else { 0 };
}

fn risc_debug_saved_register(load: bool, reg: i64, offset: i64) {
    if load { native_debug_rule(0xc0, reg); }
    else { native_debug_rule(0x80, reg, risc_debug_frame_header() + risc_frame - offset); }
}

fn risc_save_registers(load: bool) {
    let debugging = native_debug_enabled();
    var index = 0;
    while index < risc_saved.len {
        let offset = risc_save_base + index * 8;
        let reg = risc_saved[index];
        if arm_machine() && index + 1 < risc_saved.len && offset <= 504 &&
           (!debug_windows_output || risc_saved[index + 1] == reg + 1) {
            invariant(aarch64::pair(native_text, reg, risc_saved[index + 1], risc_sp(), offset,
                                    true, load, aarch64::PairMode.Offset));
            if debugging { risc_debug_saved_register(load, risc_saved[index + 1], offset + 8); }
            index += 2;
        } else {
            risc_mem(reg, risc_sp(), offset, 8, load);
            index++;
        }
        if debugging { risc_debug_saved_register(load, reg, offset); }
    }
    for reg, ordinal in risc_saved_fp {
        let offset = risc_save_base + (risc_saved.len + ordinal) * 8;
        if debug_windows_output && arm_machine() && offset < 32768 {
            let instruction = if load { 0xfd400000 } else { 0xfd000000 };
            risc_word(instruction | ((offset / 8) << 10) | (31 << 5) | reg);
        } else {
            let bits = risc_work(0);
            if !load { risc_fp_move(bits, reg, true, false); }
            risc_mem(bits, risc_sp(), offset, 8, load);
            if load { risc_fp_move(reg, bits, true, true); }
        }
        if debugging { risc_debug_saved_register(load, reg + (if arm_machine() { 64 } else { 32 }), offset); }
    }
}

fn risc_return(input: i64) {
    let ty = values[input].ty;
    let reg = if vector_type(ty) { risc_vec_arg(0) }
              else if float_type(ty) { risc_fp_arg(0) }
              else { risc_arg(0) };
    risc_to_abi(reg, input);
    let debugging = native_debug_enabled();
    if debugging { native_debug_epilogue(); native_debug_rule(0x0a); }
    risc_save_registers(true);
    risc_adjust_stack(risc_frame);
    if risc_debug_frame_header() != 0 {
        invariant(aarch64::pair(native_text, 29, 30, 31, 16, true, true, aarch64::PairMode.PostIndex));
        native_debug_rule(0xc0, 29);
        native_debug_rule(0xc0, 30);
    }
    if debugging { native_debug_rule(0x0c, risc_sp(), 0); }
    if arm_machine() { invariant(aarch64::branch_reg(native_text, aarch64::Indirect.Return, 30)); }
    else { invariant(riscv::jalr(native_text, 0, 1, 0)); }
    if debugging { native_debug_rule(0x0b); }
}

fn risc_call_node(node: InstructionNode, result: i64) {
    let callee = abi_signature(functions[node.a]);
    for index in node.count { risc_to_abi(risc_abi_register(callee, index), operand(node, index)); }
    if callee.raw_op == RawSymbolAddress { risc_symbol_address(node.a); }
    else if callee.raw_op != 0 { emit_risc_raw(callee.raw_op); }
    else { risc_call(node.a); }
    if result < 0 || !live_values[result] || risc_rematerialize(result) { return; }
    let cres = repr_type(callee.result);
    if vector_type(cres) { risc_write_vector(result, risc_vec_arg(0)); }
    else if float_type(cres) { risc_write_fp(result, risc_fp_arg(0)); }
    else {
        let foreign = callee.kind == Host || callee.kind == HostCallback;
        let ret = risc_arg(0);
        if foreign && cres == Bool { risc_keep_bits(ret, ret, 8); }
        risc_write(result, ret);
    }
}

fn risc_runtime_node(node: InstructionNode) {
    let a = risc_arg(0);
    let b = risc_arg(1);
    if node.op == ObjectAlloc {
        risc_const(a, node.a);
        risc_const(b, node.b);
    } else if node.op == SlotLoad || node.op == SlotStore {
        risc_to_abi(a, operand(node, 0));
        risc_const(b, node.a);
        if node.op == SlotStore { risc_to_abi(risc_arg(2), operand(node, 1)); }
    } else {
        risc_const(a, node.a);
        risc_to_abi(b, operand(node, 0));
        if node.op == RecordAddress {
            risc_const(risc_arg(2), layouts[roots[node.a].layout].size as u64);
            risc_const(risc_arg(3), 0);
            risc_const(risc_arg(4), 1);
        }
    }
    risc_call(lowering_callee(node));
}

fn risc_lower_memory(node: InstructionNode, reg: i64, base: i64) {
    let width = memory_width(node.op);
    let load = memory_load(node.op);
    var part = width;
    if !arm_machine() && node.b < roots.len {
        let stride = layouts[roots[node.b].layout].size;
        while stride % part != 0 || node.a % part != 0 { part /= 2; }
    }
    risc_memory_parts(reg, base, node.a, width, part, load);
}

fn risc_memory_parts(reg: i64, base: i64, displacement: i64, width: i64, part: i64, load: bool) {
    if part == width {
        risc_mem(reg, base, displacement, width, load);
        return;
    }
    // Exact-layout records may be packed. Use naturally aligned chunks
    // so RV64 can run on systems that trap misaligned scalar accesses.
    let accum = risc_work(2);
    let scratch = risc_work(3);
    if load {
        risc_mem(accum, base, displacement, part, true);
        if part == 4 { risc_keep_bits(accum, accum, 32, true); }
        for index in 1..(width / part) {
            let offset = index * part;
            risc_mem(scratch, base, displacement + offset, part, true);
            risc_shift(scratch, scratch, offset * 8, true, true);
            risc_binary(accum, BitOr, accum, scratch, true);
        }
        if width == 4 { rv_sign32(reg, accum); }
        else { risc_move(reg, accum); }
    } else {
        risc_mem(reg, base, displacement, part, false);
        for index in 1..(width / part) {
            let offset = index * part;
            risc_shift(scratch, reg, offset * 8, false, true);
            risc_mem(scratch, base, displacement + offset, part, false);
        }
    }
}

fn risc_add_fixup(site: i64, target: i64) {
    native_fixups.push(Fixup { displacement: site, target: target });
}

fn lower_risc_float(node: InstructionNode, result: i64, wide: bool) {
    let fp = if arm_machine() { 0 } else { 30 };
    let a = risc_read_fp(operand(node, 0), fp, risc_work(0));
    let b = risc_read_fp(operand(node, 1), fp + 1, risc_work(1));
    if node.op >= Equal && node.op <= GreaterEqual {
        let dest = risc_destination(result, risc_work(0));
        risc_float(dest, node.op, a, b, wide);
        risc_write(result, dest);
    } else {
        let dest = risc_fp_destination(result, fp);
        risc_float(dest, node.op, a, b, wide);
        risc_write_fp(result, dest);
    }
}

fn invert_comparison(op: i64) -> i64 {
    return match op {
        Equal => NotEqual, NotEqual => Equal, Less => GreaterEqual, GreaterEqual => Less,
        LessEqual => Greater, _ => LessEqual
    };
}

fn lower_risc(index: i64, routine: Signature, next_block: i64) {
    let node = emitted_node(index);
    let op = node.op;
    if op == Removed || op == Constant || machine_fused_compare[index] { return; }
    let result = instruction_info[index].result as i64;
    if vector_instruction(op) { risc_vector(node, result); return; }
    if op == ReduceBytes { risc_reduce_bytes(node, result); return; }
    if op == Call { risc_call_node(node, result); return; }
    if op == FailGuard { risc_trap(node.a); return; }
    if op == Unreachable { risc_break(); return; }
    if op == Return { risc_return(operand(node, 0)); return; }
    if op == Jump {
        risc_edge_moves(node);
        if node.a != next_block { risc_add_fixup(risc_jump_placeholder(), node.a); }
        return;
    }
    let work = risc_work(0);
    let tmp = risc_work(1);
    if op == Branch {
        let invert = node.a == next_block;
        let target = if invert { node.b } else { node.a };
        let fused = machine_branch_compare[index];
        if fused >= 0 {
            let compare = emitted_node(fused);
            let left = operand(compare, 0);
            let a = risc_read(left, work);
            let b = risc_read(operand(compare, 1), tmp);
            let test = if invert { invert_comparison(compare.op) } else { compare.op as i64 };
            risc_add_fixup(risc_cond_jump(test, a, b, native_wide(values[left].ty), compare.a == 1), target);
        } else {
            let condition = risc_read(operand(node, 0), work);
            let test = if invert { Equal } else { NotEqual };
            risc_add_fixup(risc_cond_jump(test, condition, risc_zero()), target);
        }
        if node.a != next_block && node.b != next_block { risc_add_fixup(risc_jump_placeholder(), node.b); }
        return;
    }
    if op == CheckBounds || op == CheckTrue || op == CheckNull || op == CheckNonZero || op == CheckDivisionOverflow {
        risc_guard(node);
        return;
    }
    if (op >= Add && op <= GreaterEqual) || op == Divide {
        let ty = values[operand(node, 0)].ty;
        if float_type(ty) { lower_risc_float(node, result, wide_scalar(ty)); return; }
    }
    var dst = risc_destination(result, work);
    if op == Parameter {
        let ty = values[result].ty;
        let arg = risc_abi_register(routine, node.a);
        if vector_type(ty) { risc_write_vector(result, arg); return; }
        if float_type(ty) { risc_write_fp(result, arg); return; }
        if ty == Bool && exposed(routine) { risc_keep_bits(dst, arg, 8); }
        else if !arm_machine() && !native_wide(ty) { rv_sign32(dst, arg); }
        else { dst = arg; }
    } else if op == ObjectAlloc || op == SlotLoad || op == SlotStore || op == RootCheck || op == RecordAddress {
        risc_runtime_node(node);
        dst = risc_arg(0);
    } else if op == DataAddress {
        risc_literal(dst, node.a);
    } else if op == Rebrand && vector_type(values[result].ty) {
        risc_write_vector(result, risc_read_vector(operand(node, 0), risc_vector_work(0)));
        return;
    } else if op == Rebrand && float_type(values[result].ty) {
        let fp = if arm_machine() { 0 } else { 30 };
        risc_write_fp(result, risc_read_fp(operand(node, 0), fp, work));
        return;
    } else {
        let left = operand(node, 0);
        let a = risc_read(left, work);
        let ty = values[left].ty;
        let wide = native_wide(ty);
        if memory_load(op) { risc_lower_memory(node, dst, a); }
        else if memory_store(op) {
            risc_lower_memory(node, risc_read(operand(node, 1), tmp), a);
            return;
        } else if op == Rebrand { dst = a; }
        else if op == IsNull { risc_compare(dst, Equal, a, risc_zero(), wide, false); }
        else if op == ShiftRightImmediate { risc_shift(dst, a, node.a, false, wide); }
        else if op == KeepLowBits { risc_keep_bits(dst, a, node.a, wide); }
        else if op == Negate {
            if float_type(ty) {
                let bits = risc_work(2);
                risc_const(bits, if wide { 9223372036854775808 } else { 2147483648 as u64 }, wide);
                risc_binary(dst, BitXor, a, bits, wide);
            } else { risc_binary(dst, Subtract, risc_zero(), a, wide); }
        } else if op == ExtractHigh32 || op == ExtractLow32 || op == Float32FromBits {
            if op == ExtractHigh32 { risc_shift(dst, a, 32, false, true); }
            else if arm_machine() { risc_keep_bits(dst, a, 32, true); }
            if !arm_machine() { rv_sign32(dst, if op == ExtractHigh32 { dst } else { a }); }
        } else {
            var b = risc_read(operand(node, 1), tmp);
            if op == Join64 {
                let high = risc_work(2);
                risc_shift(high, b, 32, true, true);
                if arm_machine() { risc_move(risc_address_reg(), a, false); }
                else {
                    risc_shift(risc_address_reg(), a, 32, true, true);
                    risc_shift(risc_address_reg(), risc_address_reg(), 32, false, true);
                }
                risc_binary(dst, BitOr, risc_address_reg(), high, true);
            } else if op == ByteAddress {
                if arm_machine() { risc_word(0x8b204000 | b << 16 | a << 5 | dst); } // add Xd,Xn,Wm,uxtw
                else {
                    risc_keep_bits(tmp, b, 32, true);
                    risc_binary(dst, Add, a, tmp, true);
                }
            } else {
                if ty == ByteType && (op == ShiftLeft || op == ShiftRight) { risc_keep_bits(tmp, b, 3); b = tmp; }
                risc_binary(dst, op, a, b, wide, node.a == 1);
            }
        }
    }
    risc_write(result, dst);
}

fn risc_function(id: i64) {
    while native_symbols.len < functions.len { native_symbols.push(NativeSymbol {}); }
    let debugging = native_debug_enabled();
    if debugging {
        if debug_optimization() { native_debug_layout(); }
        plan_native_debug_events();
    }
    risc_plan_frame();
    verify_risc_homes();
    if debugging { risc_frame = native_debug_begin(risc_frame); }
    let routine = abi_signature(functions[id]);
    while native_text.len % 16 != 0 { risc_word(if arm_machine() { 0xd503201f } else { 0x13 }); }
    let start = native_text.len;
    let relocations = native_relocations.len;
    let literals = native_data_fixups.len;
    rv_branches.resize(0);
    rv_branch_lookup.clear();
    native_fixups.resize(0);
    native_labels.resize(0);
    native_labels.resize(blocks.len, -1);
    if debugging && (arm_machine() || risc_frame != 0) { native_debug_line(functions[id].name, 0); }
    if risc_debug_frame_header() != 0 {
        invariant(aarch64::pair(native_text, 29, 30, 31, -16, true, false, aarch64::PairMode.PreIndex));
        native_debug_rule(0x0c, 31, 16);
        native_debug_rule(0x80, 29, 16);
        native_debug_rule(0x80, 30, 8);
        risc_word(0x910003fd); // mov x29, sp
        native_debug_rule(0x0c, 29, 16);
    }
    risc_adjust_stack(-risc_frame);
    if debugging && risc_debug_frame_header() == 0 { native_debug_rule(0x0c, risc_sp(), risc_frame); }
    risc_save_registers(false);
    for block_id, ordinal in lowered_blocks {
        let item = blocks[block_id];
        native_labels[block_id] = native_text.len;
        if debugging && !debug_optimization() && ordinal > 0 { native_debug_opt_join(); }
        let next = if ordinal + 1 < lowered_blocks.len { lowered_blocks[ordinal + 1] } else { -1 };
        rv_vector_width = 0;
        for index in item.first..item.end {
            if debugging { native_debug_at(index, block_id); }
            let inlined_leaf = debugging && !debug_optimization() && tape[index].op == Call &&
                               emitted_node(index).op != Call && emitted_node(index).op != Removed &&
                               instruction_info[index].source >= 0;
            if inlined_leaf { native_debug_inline_enter(instruction_info[index].source, tape[index].a); }
            if debugging { native_debug_opt_instruction(index); }
            lower_risc(index, routine, next);
            if inlined_leaf { native_debug_inline_exit(); }
        }
        if debugging { native_debug_at(item.end, block_id); }
    }
    for fixup in native_fixups {
        let target = native_labels[fixup.target];
        invariant(target >= 0);
        risc_patch_jump(fixup.displacement, target);
    }
    if !arm_machine() {
        rv_relax_branches(start, relocations, literals);
        if debugging && !debug_optimization() { native_debug_relocate_rv(); }
    }
    if debugging { native_debug_finish(start); }
    native_symbols[id].start = start;
    native_symbols[id].size = native_text.len - start;
}
