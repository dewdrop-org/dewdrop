fn vector_intrinsic(word: const u8[:]) -> i64 {
    if word == "simd_u32x4" || word == "simd_v128" { return VectorPack; }
    if word == "simd_splat" { return VectorSplat; }
    if word == "simd_extract" { return VectorExtract; }
    if word == "simd_replace" { return VectorReplace; }
    if word == "simd_sum" { return VectorSum; }
    if word == "simd_add" { return VectorAdd; }
    if word == "simd_sub" { return VectorSub; }
    if word == "simd_mul" { return VectorMul; }
    if word == "simd_div" { return VectorDivide; }
    if word == "simd_and" { return VectorAnd; }
    if word == "simd_or" { return VectorOr; }
    if word == "simd_xor" { return VectorXor; }
    return 0;
}

fn lane_width(ty: i64) -> i64 {
    return match ty {
        I8Vector, U8Vector => 1,
        I16Vector, U16Vector, F16Vector => 2,
        RawVector, I64Vector, U64Vector, F64Vector => 8,
        _ => 4
    };
}

fn lane_type(ty: i64) -> i64 {
    return match ty {
        I8Vector, I16Vector, I32Vector => Signed,
        U8Vector => ByteType,
        I64Vector => Int64,
        RawVector, U64Vector => UInt64,
        F16Vector, F32Vector => Float32,
        F64Vector => Float64,
        _ => Int
    };
}

fn float_vector(ty: i64) -> bool { return ty == F16Vector || ty == F32Vector || ty == F64Vector; }

fn vector_bitwise(op: i64) -> bool { return op == VectorAnd || op == VectorOr || op == VectorXor; }

fn vector_arity(op: i64, ty: i64) -> i64 {
    if op == VectorPack { return 16 / lane_width(ty); }
    return if op == VectorSplat || op == VectorExtract || op == VectorSum || op == VectorReinterpret { 1 } else { 2 };
}

fn valid_vector_operation(op: i64, ty: i64) -> bool {
    if !vector_type(ty) { return false; }
    if op == VectorPack { return ty == RawVector || ty == Vector4; }
    if vector_bitwise(op) || op == VectorReinterpret { return true; }
    if ty == RawVector { return false; }
    if op == VectorSum { return ty == Vector4 || ty == I32Vector; }
    if op == VectorExtract { return true; }
    if ty == F16Vector && !wasm_fp16 && !native_fp16 { return false; }
    if op == VectorDivide { return float_vector(ty); }
    return op != VectorMul || lane_width(ty) > 1;
}

fn require_vector_operation(op: i64, ty: i64, token: i64) {
    if valid_vector_operation(op, ty) { return; }
    if ty == F16Vector && (op == VectorSplat || op == VectorReplace ||
       op == VectorAdd || op == VectorSub || op == VectorMul || op == VectorDivide) {
        fail(token, "this F16x8 operation requires an FP16 target");
    }
    fail(token, "SIMD operation is unavailable for this vector type");
}

fn vector_result_type(op: i64, shape: i64) -> i64 {
    return if op == VectorExtract || op == VectorSum { lane_type(shape) } else { shape };
}

fn parse_vector_lane(shape: i64) -> i64 {
    let token = token_offset();
    let lane = number();
    if lane >= 16 / lane_width(shape) {
        if shape == Vector4 { fail(token, "U32x4 lane must be in 0..3"); }
        fail(token, "SIMD lane index is out of range");
    }
    return lane;
}

fn integer_lane_direct(shape: i64) -> bool {
    return !float_vector(shape) && shape != RawVector && (lane_width(shape) >= 4 || shape == U8Vector);
}

fn projected_vector_lane(input: i64, lane: i64) -> i64 {
    var value = input;
    for depth in 16 {
        let node = definition(value);
        if node.op == VectorSplat { return operand(node, 0); }
        if node.op == VectorPack { return operand(node, lane); }
        if node.op == VectorReplace && node.a == lane { return operand(node, 1); }
        if node.op != VectorReplace && node.op != Rebrand { break; }
        value = operand(node, 0);
        if values[value].ty != values[input].ty { break; }
    }
    -1
}

recursive fn scalarize_vector_lane(input: i64, lane: i64, fuel: i64, token: i64) -> i64 {
    let shape = values[input].ty;
    if fuel == 0 || !vector_type(shape) || !integer_lane_direct(shape) { return -1; }
    let direct = projected_vector_lane(input, lane);
    if direct >= 0 { return direct; }
    let node = definition(input);
    if node.op == VectorReplace || node.op == Rebrand {
        return scalarize_vector_lane(operand(node, 0), lane, fuel - 1, token);
    }
    if node.op == VectorReinterpret {
        let source = operand(node, 0);
        if lane_width(values[source].ty) != lane_width(shape) { return -1; }
        let scalar = scalarize_vector_lane(source, lane, fuel - 1, token);
        if scalar < 0 { return -1; }
        if values[scalar].ty == lane_type(shape) { return scalar; }
        let bits, known = known_bits(scalar);
        return if known { scalar_constant(lane_type(shape), bits, token) } else { -1 };
    }
    let op = match node.op {
        VectorAdd => Add, VectorSub => Subtract, VectorMul => Multiply,
        VectorAnd => BitAnd, VectorOr => BitOr, VectorXor => BitXor, _ => 0
    };
    if op == 0 { return -1; }
    let left = scalarize_vector_lane(operand(node, 0), lane, fuel - 1, token);
    if left < 0 { return -1; }
    let right = scalarize_vector_lane(operand(node, 1), lane, fuel - 1, token);
    if right < 0 { return -1; }
    return append_instruction(op, lane_type(shape), [left, right], 0, 0, token);
}

fn common_lane_vector(values_in: const i64[4]&) -> i64 {
    var source = -1;
    for lane in 4 {
        let extract = definition(values_in[lane]);
        if extract.op != VectorExtract || extract.a != lane { return -1; }
        let input = operand(extract, 0);
        if values[input].ty != Vector4 || (lane != 0 && source != input) { return -1; }
        source = input;
    }
    return source;
}

fn broadcast_lanes(values_in: const i64[4]&) -> bool {
    return values_in[0] == values_in[1] && values_in[0] == values_in[2] && values_in[0] == values_in[3];
}

fn packed_lane_operation(args: const i64[4]&, token: i64) -> i64 {
    let scalar = definition(args[0]).op;
    let vector = match scalar {
        Add => VectorAdd, Subtract => VectorSub, Multiply => VectorMul,
        BitAnd => VectorAnd, BitOr => VectorOr, BitXor => VectorXor, _ => 0
    };
    if vector == 0 { return -1; }
    var lanes = [[-1; 4]; 2];
    for lane in 4 {
        let row = definition(args[lane]);
        if row.op != scalar { return -1; }
        for ordinal in 2 {
            lanes[ordinal][lane] = operand(row, ordinal);
        }
    }
    var inputs = [common_lane_vector(lanes[0]), common_lane_vector(lanes[1])];
    let broadcasts = [broadcast_lanes(lanes[0]), broadcast_lanes(lanes[1])];
    if broadcasts[0] && broadcasts[1] { return append_instruction(VectorSplat, Vector4, [args[0]], Vector4, 0, token); }
    if !broadcasts[0] && !broadcasts[1] && (inputs[0] < 0 || inputs[1] < 0) { return -1; }
    for ordinal in 2 {
        if inputs[ordinal] < 0 && !broadcasts[ordinal] {
            // Keep permuted extracts scalar. Packing an already checked
            // sequence of scalar values costs at most the original pack.
            for value in lanes[ordinal] { if definition(value).op == VectorExtract { return -1; } }
        }
    }
    for ordinal in 2 {
        if inputs[ordinal] >= 0 { continue; }
        inputs[ordinal] = if broadcasts[ordinal] {
            append_instruction(VectorSplat, Vector4, [lanes[ordinal][0]], Vector4, 0, token)
        } else { append_instruction(VectorPack, Vector4, lanes[ordinal][..], 0, 0, token) };
    }
    return append_instruction(vector, Vector4, inputs[..], 0, 0, token);
}

fn parse_typed_vector_intrinsic(token: i64) -> i64 {
    accept("::");
    expect("<");
    let ty = parse_type();
    type_close();
    if !vector_type(ty) { fail(token, "expected a 128-bit SIMD vector type"); }
    expect("(");
    let op = if spelling(token) == "reinterpret" { VectorReinterpret } else { VectorSplat };
    let result = if op == VectorSplat { parse_vector_intrinsic(op, token, ty) } else {
        let input = typed_expression(1, 0, true);
        if input < 0 || !vector_type(values[input].ty) { fail(token, "reinterpret requires a 128-bit SIMD value"); }
        append_instruction(VectorReinterpret, ty, [input], 0, 0, token)
    };
    expect(")");
    return result;
}

fn parse_vector_intrinsic(op: i64, token: i64, hint: i64) -> i64 {
    var shape = if vector_type(hint) { hint } else { Vector4 };
    var args = [0; 4];
    var lane = 0;
    if op == VectorPack || op == VectorSplat {
        if op == VectorPack { shape = if spelling(token) == "simd_v128" { RawVector } else { Vector4 }; }
        require_vector_operation(op, shape, token);
        for ordinal in vector_arity(op, shape) {
            if ordinal > 0 { expect(","); }
            args[ordinal] = typed_expression(1, lane_type(shape), true);
            require_type(args[ordinal], lane_type(shape), token);
        }
    } else {
        let input = typed_expression(1, if vector_type(hint) { hint } else { 0 }, true);
        if input < 0 || !vector_type(values[input].ty) { fail(token, "expected a 128-bit SIMD value"); }
        shape = values[input].ty;
        require_vector_operation(op, shape, token);
        args[0] = input;
        if op == VectorExtract || op == VectorReplace { expect(","); lane = parse_vector_lane(shape); }
        if vector_arity(op, shape) == 2 {
            expect(",");
            let ty = if op == VectorReplace { lane_type(shape) } else { shape };
            args[1] = typed_expression(1, ty, true);
            require_type(args[1], ty, token);
        }
    }
    if op == VectorPack && shape == Vector4 {
        let packed = packed_lane_operation(args, token);
        if packed >= 0 { return packed; }
    }
    if op == VectorExtract && integer_lane_direct(shape) {
        let projected = scalarize_vector_lane(args[0], lane, 5, token);
        if projected >= 0 { return projected; }
    }
    if op == VectorReplace && !float_vector(shape) {
        for depth in 16 {
            let previous = definition(args[0]);
            if previous.op != VectorReplace || previous.a != lane { break; }
            args[0] = operand(previous, 0);
        }
    }
    let detail = if op == VectorSplat { shape } else { lane };
    return append_instruction(op, vector_result_type(op, shape), args[..vector_arity(op, shape)], detail, 0, token);
}

fn verify_vector(node: InstructionNode, result: i64) {
    invariant(result >= 0);
    let ty = values[result].ty;
    let op = node.op;
    if op == VectorReinterpret {
        invariant(node.count == 1 && node.a == 0 && vector_type(ty) && vector_type(values[operand(node, 0)].ty));
        return;
    }
    let shape = if op == VectorPack || op == VectorSplat { ty } else { values[operand(node, 0)].ty };
    invariant(valid_vector_operation(op, shape) && ty == vector_result_type(op, shape));
    invariant(node.count == vector_arity(op, shape));
    if op == VectorSplat { invariant(node.a == shape); }
    else if op == VectorExtract || op == VectorReplace { invariant(node.a < 16 / lane_width(shape)); }
    else { invariant(node.a == 0); }
    for ordinal in node.count {
        let scalar = op == VectorPack || op == VectorSplat || (op == VectorReplace && ordinal == 1);
        invariant(values[operand(node, ordinal)].ty == (if scalar { lane_type(shape) } else { shape }));
    }
}
