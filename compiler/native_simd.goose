fn vector_home_disp(slot: i64) -> i64 {
    invariant(slot >= FirstStackSlot);
    return -24 - x64_extra_saved_bytes() - 8 * (slot - FirstStackSlot + 1);
}

fn read_vector(reg: i64, input: i64) {
    let value = canonical_value(input);
    invariant(x86::vector_memory(native_text, reg, 5, vector_home_disp(machine_location(value)), false));
}

fn write_vector(value: i64, reg: i64) {
    invariant(x86::vector_memory(native_text, reg, 5, vector_home_disp(machine_location(value)), true));
}

fn native_mask(reg: i64, mask: i64) {
    invariant(x86::mov_imm(native_text, 2, mask));
    invariant(x86::alu(native_text, x86::IntegerOp.And, reg, 2));
}

fn native_half_to_float() {
    if native_fp16 {
        x86::xmm_bits(native_text, 0, 0, false, true);
        x86::convert_half(native_text, false);
        x86::xmm_bits(native_text, 0, 0, false, false);
        return;
    }
    // The input word is in EAX. Convert by integer bit manipulation,
    // with exact single-precision scaling for subnormals.
    invariant(x86::mov_register(native_text, 1, 0));
    native_mask(1, 0x8000);
    x86::shift_imm(native_text, 1, 16, false, false);
    native_mask(0, 0x7fff);
    invariant(x86::mov_imm(native_text, 2, 0x400));
    invariant(x86::alu(native_text, x86::IntegerOp.Compare, 0, 2));
    let normal = jump_over(3); // jae
    native_text.append([0xf3, 0x0f, 0x2a, 0xc0]); // cvtsi2ss xmm0,eax
    invariant(x86::mov_imm(native_text, 2, 0x33800000)); // 2^-24
    x86::xmm_bits(native_text, 1, 2, false, true);
    x86::float_binary(native_text, 0x59, false);
    x86::xmm_bits(native_text, 0, 0, false, false);
    let subnormal_done = jump_over(-1);
    close_jump(normal);
    invariant(x86::mov_imm(native_text, 2, 0x7c00));
    invariant(x86::alu(native_text, x86::IntegerOp.Compare, 0, 2));
    let special = jump_over(3);
    x86::shift_imm(native_text, 0, 13, false, false);
    invariant(x86::mov_imm(native_text, 2, 0x38000000));
    invariant(x86::alu(native_text, x86::IntegerOp.Add, 0, 2));
    let normal_done = jump_over(-1);
    close_jump(special);
    let infinity = jump_over(4); // equal to 0x7c00
    invariant(x86::mov_imm(native_text, 2, 0x200)); // quiet NaN payload
    invariant(x86::alu(native_text, x86::IntegerOp.Or, 0, 2));
    close_jump(infinity);
    x86::shift_imm(native_text, 0, 13, false, false);
    invariant(x86::mov_imm(native_text, 2, 0x70000000));
    invariant(x86::alu(native_text, x86::IntegerOp.Add, 0, 2));
    close_jump(normal_done);
    close_jump(subnormal_done);
    invariant(x86::alu(native_text, x86::IntegerOp.Or, 0, 1));
}

fn native_vector_mul(width: i64) {
    if width == 2 {
        x86::packed(native_text, 0xd5, 0, 1); // pmullw
        return;
    }
    x86::vector_shuffle(native_text, 2, 0, 0xf5);
    x86::vector_shuffle(native_text, 3, 1, 0xf5);
    if width == 8 {
        // The low 64 bits contain low*low and both cross products
        // shifted by 32. The high*high product is outside that width.
        x86::packed(native_text, 0xf4, 2, 1);
        x86::packed(native_text, 0xf4, 3, 0);
        x86::packed(native_text, 0xd4, 2, 3);
        native_text.append([0x66, 0x0f, 0x73, 0xf2, 32]); // psllq xmm2,32
        x86::packed(native_text, 0xf4, 0, 1);
        x86::packed(native_text, 0xd4, 0, 2);
        return;
    }
    invariant(width == 4);
    // SSE2 multiplies even dwords to qwords. Multiply the shuffled odd
    // dwords separately and interleave the low halves.
    x86::packed(native_text, 0xf4, 0, 1);
    x86::packed(native_text, 0xf4, 2, 3);
    x86::vector_shuffle(native_text, 0, 0, 0x88);
    x86::vector_shuffle(native_text, 2, 2, 0x88);
    x86::packed(native_text, 0x62, 0, 2);
}

fn native_vector_binary(op: i64, shape: i64) {
    if vector_bitwise(op) {
        x86::packed(native_text, if op == VectorAnd { 0xdb } else if op == VectorOr { 0xeb } else { 0xef }, 0, 1);
    } else if shape == F16Vector {
        invariant(native_fp16);
        let half = match op {
            VectorAdd => x86::PackedHalf.Add, VectorSub => x86::PackedHalf.Subtract,
            VectorMul => x86::PackedHalf.Multiply, _ => x86::PackedHalf.Divide
        };
        x86::packed_half(native_text, half);
    } else if float_vector(shape) {
        invariant(shape == F32Vector || shape == F64Vector);
        if shape == F64Vector { byte(native_text, 0x66); }
        let opcode = match op { VectorAdd => 0x58, VectorSub => 0x5c, VectorMul => 0x59, _ => 0x5e };
        native_text.append([0x0f, opcode as u8, 0xc1]);
    } else {
        let width = lane_width(shape);
        if op == VectorMul { native_vector_mul(width); }
        else {
            let opcode = if op == VectorAdd {
                match width { 1 => 0xfc, 2 => 0xfd, 4 => 0xfe, _ => 0xd4 }
            } else { match width { 1 => 0xf8, 2 => 0xf9, 4 => 0xfa, _ => 0xfb } };
            x86::packed(native_text, opcode, 0, 1);
        }
    }
}

fn native_vector(node: InstructionNode, result: i64) {
    let op = node.op;
    let shape = if op == VectorPack || op == VectorSplat { values[result].ty } else { values[operand(node, 0)].ty };
    let width = lane_width(shape);
    if op == VectorPack {
        for lane in node.count {
            read_native(0, operand(node, lane));
            invariant(x86::memory(native_text, 0, 5, vector_home_disp(machine_location(result)) + lane * width, width, true));
        }
        return;
    }
    if op == VectorExtract {
        let vector = canonical_value(operand(node, 0));
        invariant(x86::memory(native_text, 0, 5, vector_home_disp(machine_location(vector)) + node.a * width, width, false));
        if shape == I8Vector { native_text.append([0x0f, 0xbe, 0xc0]); } // movsx eax,al
        if shape == I16Vector { native_text.append([0x0f, 0xbf, 0xc0]); } // movsx eax,ax
        if shape == F16Vector { native_half_to_float(); }
        if live_values[result] { write_native(result, 0); }
        return;
    }
    if op == VectorSplat {
        read_native(0, operand(node, 0));
        x86::xmm_bits(native_text, 0, 0, width == 8, true);
        if shape == F16Vector { x86::convert_half(native_text, true); }
        if width == 1 { x86::packed(native_text, 0x60, 0, 0); }
        if width <= 2 { x86::packed(native_text, 0x61, 0, 0); }
        x86::vector_shuffle(native_text, 0, 0, if width == 8 { 0x44 } else { 0 });
    } else {
        read_vector(0, operand(node, 0));
        if op == VectorSum {
            x86::vector_shuffle(native_text, 1, 0, 0x4e);
            x86::packed(native_text, 0xfe, 0, 1);
            x86::vector_shuffle(native_text, 1, 0, 0xb1);
            x86::packed(native_text, 0xfe, 0, 1);
            x86::xmm_bits(native_text, 0, 0, false, false);
            write_native(result, 0);
            return;
        }
        if op == VectorReplace {
            if live_values[result] { write_vector(result, 0); }
            read_native(0, operand(node, 1));
            if shape == F16Vector {
                x86::xmm_bits(native_text, 0, 0, false, true);
                x86::convert_half(native_text, true);
                x86::xmm_bits(native_text, 0, 0, false, false);
            }
            if live_values[result] {
                invariant(x86::memory(native_text, 0, 5, vector_home_disp(machine_location(result)) + node.a * width, width, true));
            }
            return;
        }
        if op != VectorReinterpret {
            read_vector(1, operand(node, 1));
            native_vector_binary(op, shape);
        }
    }
    if live_values[result] { write_vector(result, 0); }
}

fn native_loop_back(target: i64, condition: i64 = -1) {
    let displacement = jump_over(condition);
    invariant(x86::patch_rel32(native_text, displacement, target));
}

fn native_reduce_bytes(node: InstructionNode) {
    let counting = byte_count_reduction(node.a);
    let sum = node.a == Add || counting || node.a == WideByteSum;
    let packed = if sum { 0xd4 } else { match node.a { BitAnd => 0xdb, BitOr => 0xeb, _ => 0xef } };
    let scalar_op = if sum { x86::IntegerOp.Add } else { match node.a {
        BitAnd => x86::IntegerOp.And, BitOr => x86::IntegerOp.Or, _ => x86::IntegerOp.Xor
    } };
    let needle = node.a as i64 - ByteCountBase;
    read_native(0, operand(node, 0)); // rax: address of byte header
    read_native(1, operand(node, 1)); // ecx: number of bytes remaining
    if node.b != 0 {
        invariant(x86::mov_imm(native_text, 6, node.b, false));
        invariant(x86::alu(native_text, x86::IntegerOp.Add, 0, 6, true));
        invariant(x86::alu(native_text, x86::IntegerOp.Subtract, 1, 6));
        let positive = jump_over(3); // jae: no unsigned borrow
        invariant(x86::alu(native_text, x86::IntegerOp.Xor, 1, 1));
        close_jump(positive);
    }
    if counting {
        invariant(x86::mov_imm(native_text, 6, needle * 0x01010101, false));
        x86::xmm_bits(native_text, 3, 6, false, true);
        x86::vector_shuffle(native_text, 3, 3, 0);
        invariant(x86::mov_imm(native_text, 6, 0x01010101, false));
        x86::xmm_bits(native_text, 4, 6, false, true);
        x86::vector_shuffle(native_text, 4, 4, 0);
    }
    if sum { x86::packed(native_text, 0xef, 1, 1); }
    x86::packed(native_text, if node.a == BitAnd { 0x76 } else { 0xef }, 2, 2);
    let vectors = native_text.len;
    x86::arith_imm8(native_text, 7, 1, 16); // cmp ecx,16
    let tail = jump_over(2); // jb
    invariant(x86::vector_memory(native_text, 0, 0, 4, false));
    if counting {
        x86::packed(native_text, 0x74, 0, 3); // pcmpeqb
        x86::packed(native_text, 0xdb, 0, 4); // pand maps matched bytes to one
    }
    if sum { x86::packed(native_text, 0xf6, 0, 1); } // psadbw against zero
    x86::packed(native_text, packed, 2, 0);
    x86::arith_imm8(native_text, 0, 0, 16, true);
    x86::arith_imm8(native_text, 5, 1, 16);
    native_loop_back(vectors);
    close_jump(tail);
    x86::vector_shuffle(native_text, 0, 2, 0x4e);
    x86::packed(native_text, packed, 2, 0);
    if !sum {
        x86::vector_shuffle(native_text, 0, 2, 0xb1);
        x86::packed(native_text, packed, 2, 0);
    }
    x86::xmm_bits(native_text, 2, 2, false, false); // edx: total
    if !sum {
        for shift in [16, 8] {
            invariant(x86::mov_register(native_text, 6, 2));
            x86::shift_imm(native_text, 6, shift, true, false);
            invariant(x86::alu(native_text, scalar_op, 2, 6));
        }
    }
    invariant(x86::alu(native_text, x86::IntegerOp.Test, 1, 1));
    let done = jump_over(4);
    let scalar = native_text.len;
    invariant(x86::memory(native_text, 6, 0, 4, 1, false)); // movzx esi, byte [rax+4]
    if counting {
        native_text.append([0x40, 0x80, 0xfe, needle as u8]); // cmp sil,imm8
        invariant(x86::setcc(native_text, 4, 6));          // upper bits of esi are zero
    }
    invariant(x86::alu(native_text, scalar_op, 2, 6));
    x86::arith_imm8(native_text, 0, 0, 1, true);
    x86::arith_imm8(native_text, 5, 1, 1);
    native_loop_back(scalar, 5);
    close_jump(done);
    invariant(x86::mov_register(native_text, 0, 2));
}
