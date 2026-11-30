fn w_vector(op: i64) {
    w(0xfd);
    w_index(op);
}

fn w_vector_extract(lane: i64) {
    w_vector(27); // i32x4.extract_lane
    w(lane);
}

fn wasm_lane_opcode(op: i64, shape: i64) -> i64 {
    if shape == F16Vector { return if op == VectorSplat { 0x120 } else if op == VectorExtract { 0x121 } else { 0x122 }; }
    if op == VectorSplat {
        return match shape {
            I8Vector, U8Vector => 15, I16Vector, U16Vector => 16,
            RawVector, I64Vector, U64Vector => 18, F32Vector => 19, F64Vector => 20, _ => 17
        };
    }
    if op == VectorReplace {
        return match shape {
            I8Vector, U8Vector => 23, I16Vector, U16Vector => 26,
            RawVector, I64Vector, U64Vector => 30, F32Vector => 32, F64Vector => 34, _ => 28
        };
    }
    invariant(op == VectorExtract);
    return match shape {
        I8Vector => 21, U8Vector => 22, I16Vector => 24, U16Vector => 25,
        I64Vector, U64Vector => 29, F32Vector => 31, F64Vector => 33, _ => 27
    };
}

fn wasm_vector_binary(op: i64, shape: i64) -> i64 {
    if vector_bitwise(op) { return if op == VectorAnd { 78 } else if op == VectorOr { 80 } else { 81 }; }
    let width = lane_width(shape);
    if float_vector(shape) {
        let base = if shape == F16Vector { 0x13d } else if shape == F32Vector { 228 } else { 240 };
        return base + (if op == VectorAdd { 0 } else if op == VectorSub { 1 } else if op == VectorMul { 2 } else { 3 });
    }
    let base = match width { 1 => 110, 2 => 142, 4 => 174, _ => 206 };
    return base + (if op == VectorAdd { 0 } else if op == VectorSub { 3 } else { 7 });
}

var wasm_half_word = -1;
var wasm_byte_sum_locals = -1;

fn wasm_half_magnitude() {
    local_get(wasm_half_word); w_const(0x7fff); w(0x71);
}

fn wasm_widen_half(lane: i64) {
    invariant(wasm_half_word >= 0);
    w_vector(25); w(lane); // i16x8.extract_lane_u
    local_set(wasm_half_word);
    wasm_half_magnitude(); w_const(0x400); w(0x49);
    w(0x04); w(0x7f); // if (result i32)
    wasm_half_magnitude(); w(0xb3); // f32.convert_i32_u
    w_scalar_constant(Float32, 0x33800000); w(0x94); w(0xbc); // * 2^-24, reinterpret
    w(0x05);
    wasm_half_magnitude(); w_const(0x7c00); w(0x4f);
    w(0x04); w(0x7f);
    wasm_half_magnitude();
    wasm_half_magnitude(); w_const(0x7c00); w(0x4b); // quiet any NaN
    w_const(9); w(0x74); w(0x72);
    w_const(13); w(0x74); w_const(0x70000000); w(0x6a);
    w(0x05);
    wasm_half_magnitude(); w_const(13); w(0x74); w_const(0x38000000); w(0x6a);
    w(0x0b); w(0x0b);
    local_get(wasm_half_word); w_const(0x8000); w(0x71); w_const(16); w(0x74);
    w(0x72); w(0xbe); // insert sign, f32.reinterpret_i32
}

fn wasm_vector(node: InstructionNode, ty: i64) {
    let op = node.op;
    let shape = if op == VectorPack || op == VectorSplat { ty } else { values[operand(node, 0)].ty };
    if op == VectorPack {
        wasm_value(operand(node, 0));
        w_vector(wasm_lane_opcode(VectorSplat, shape));
        for lane in 1..node.count {
            wasm_value(operand(node, lane));
            w_vector(wasm_lane_opcode(VectorReplace, shape));
            w(lane);
        }
    } else if op == VectorSum {
        for lane in 4 {
            wasm_value(operand(node, 0));
            w_vector_extract(lane);
            if lane > 0 { w(0x6a); }
        }
    } else {
        for input in node.count { wasm_value(operand(node, input)); }
        if op == VectorExtract && shape == F16Vector && !wasm_fp16 { wasm_widen_half(node.a); }
        else if op == VectorExtract || op == VectorReplace {
            w_vector(wasm_lane_opcode(op, shape)); w(node.a);
        } else if op == VectorSplat { w_vector(wasm_lane_opcode(op, shape)); }
        else if op != VectorReinterpret { w_vector(wasm_vector_binary(op, shape)); }
    }
}

fn plan_wasm_vector_locals(params: i64) {
    wasm_byte_sum_locals = -1;
    wasm_half_word = -1;
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        for index in item.first..item.end {
            let node = emitted_node(index);
            if node.op == ReduceBytes && wasm_byte_sum_locals < 0 {
                wasm_byte_sum_locals = params + wasm_local_types.len;
                wasm_local_types.append([0x7f, 0x7f, 0x7b, 0x7f]);
            }
            if node.op == VectorExtract && !wasm_fp16 && wasm_half_word < 0 && values[operand(node, 0)].ty == F16Vector {
                wasm_half_word = params + wasm_local_types.len;
                wasm_local_types.push(0x7f);
            }
        }
    }
}

fn wasm_sum_loop() {
    w(0x02); w(0x40); // block
    w(0x03); w(0x40); // loop
}

fn wasm_sum_advance(cursor: i64, remaining: i64, count: i64) {
    local_get(cursor); w_const(count); w(0x6a); local_set(cursor);
    local_get(remaining); w_const(count); w(0x6b); local_set(remaining);
    w(0x0c); w_index(0);
    w(0x0b); w(0x0b);
}

fn wasm_reduce_bytes(node: InstructionNode) {
    let count = byte_count_reduction(node.a);
    let sum = node.a == Add || count || node.a == WideByteSum;
    let opcode = if sum { 0x6a } else { match node.a { BitAnd => 0x71, BitOr => 0x72, _ => 0x73 } };
    let cursor = wasm_byte_sum_locals;
    invariant(cursor >= 0);
    let remaining = cursor + 1;
    let packed = cursor + 2;
    let total = cursor + 3;
    wasm_byte_memory = true;
    wasm_value(operand(node, 0)); local_set(cursor);
    wasm_value(operand(node, 1)); local_set(remaining);
    if node.b != 0 {
        let start = node.b as! i32 as i64;
        local_get(cursor); w_const(start); w(0x6a); local_set(cursor);
        local_get(remaining); w_const(start); w(0x4b); // i32.gt_u
        w(0x04); w(0x7f);
        local_get(remaining); w_const(start); w(0x6b);
        w(0x05); w_const(0); w(0x0b); local_set(remaining);
    }
    w_const(if node.a == BitAnd { -1 } else { 0 });
    w_vector(17); local_set(packed);
    wasm_sum_loop();
    local_get(remaining); w_const(16); w(0x49); // i32.lt_u
    w(0x0d); w_index(1);
    local_get(packed);
    local_get(cursor); w_vector(0); // v128.load
    invariant(wasm_encode::memarg32(wasm_body, roots.len + 1, 4, 0));
    if count {
        w_const(node.a - ByteCountBase); w_vector(15); // i8x16.splat
        w_vector(35); w_vector(97); // i8x16.eq, i8x16.neg maps -1 to 1
    }
    if sum {
        w_vector(125); // i16x8.extadd_pairwise_i8x16_u
        w_vector(127); // i32x4.extadd_pairwise_i16x8_u
        w_vector(174);
    } else { w_vector(wasm_vector_binary(byte_reduction_vector(node.a), RawVector)); }
    local_set(packed);
    wasm_sum_advance(cursor, remaining, 16);
    for lane in 4 {
        local_get(packed); w_vector_extract(lane);
        if lane > 0 { w(opcode); }
    }
    local_set(total);
    if !sum {
        for shift in [16, 8] {
            local_get(total);
            local_get(total); w_const(shift); w(0x76);
            w(opcode); local_set(total);
        }
    }
    wasm_sum_loop();
    local_get(remaining); w(0x45); // i32.eqz
    w(0x0d); w_index(1);
    local_get(total);
    local_get(cursor); w(0x2d); // i32.load8_u
    invariant(wasm_encode::memarg32(wasm_body, roots.len + 1, 4, 0));
    if count { w_const(node.a - ByteCountBase); w(0x46); } // i32.eq
    w(opcode); local_set(total);
    wasm_sum_advance(cursor, remaining, 1);
    local_get(total);
}
