fn copy_node(value: i64) -> InstructionNode {
    return InstructionNode { op: Rebrand, count: 1, a: 0, b: 0, c: value as u32 };
}

fn signed_power_division(left: i64, right: i64, remainder: bool, token: i64) -> i64 {
    let ty = values[left].ty;
    let bits, known = known_bits(right);
    if !known { return -1; }
    let negative = bits & signed_minimum(ty) != 0;
    let magnitude = if negative { (0 - bits) & integer_mask(ty) } else { bits };
    if magnitude <= 1 || (magnitude & (magnitude - 1)) != 0 { return -1; }
    let width: u64 = if wide_scalar(ty) { 64 } else { 32 };
    let last_bit = scalar_constant(ty, width - 1, token);
    let sign = append_instruction(ShiftRight, ty, [left, last_bit], 1, 0, token);
    let bias = append_instruction(BitAnd, ty, [sign, scalar_constant(ty, magnitude - 1, token)], 1, 0, token);
    let biased = append_instruction(Add, ty, [left, bias], 1, 0, token);
    let shift = scalar_constant(ty, (63 - clz(magnitude)) as u64, token);
    let quotient = append_instruction(ShiftRight, ty, [biased, shift], 1, 0, token);
    if remainder {
        let product = append_instruction(ShiftLeft, ty, [quotient, shift], 1, 0, token);
        return append_instruction(Subtract, ty, [left, product], 1, 0, token);
    }
    return if negative { append_instruction(Negate, ty, [quotient], 0, 0, token) } else { quotient };
}

fn cancel_wrapping_pair(value: i64, repeated: i64, op: i64, start: i64) -> i64 {
    if values[value].definition < start { return -1; }
    let inner = definition(value);
    if inner.op != op { return -1; }
    if operand(inner, 0) == repeated { return operand(inner, 1); }
    return if operand(inner, 1) == repeated { operand(inner, 0) } else { -1 };
}

fn reassociate_wrapping(op: i64, left: i64, right: i64, token: i64, start: i64) -> i64 {
    if op == Subtract { return cancel_wrapping_pair(left, right, Add, start); }
    if op == BitXor {
        let cancelled = cancel_wrapping_pair(left, right, BitXor, start);
        if cancelled >= 0 { return cancelled; }
        let reversed = cancel_wrapping_pair(right, left, BitXor, start);
        if reversed >= 0 { return reversed; }
    }
    if op != Add && op != Multiply && op != BitAnd && op != BitOr && op != BitXor { return -1; }
    let right_bits, right_known = known_bits(right);
    let left_bits, left_known = known_bits(left);
    if right_known == left_known { return -1; }
    let outer = if right_known { right_bits } else { left_bits };
    let nested = if right_known { left } else { right };
    if values[nested].definition < start { return -1; }
    let inner = definition(nested);
    if inner.op != op { return -1; }
    let first = operand(inner, 0);
    let second = operand(inner, 1);
    let first_bits, first_known = known_bits(first);
    let second_bits, second_known = known_bits(second);
    if first_known == second_known { return -1; }
    let ty = values[left].ty;
    let merged, exact = fold_integer(op, ty, false, outer, if first_known { first_bits } else { second_bits });
    invariant(exact);
    let base = if first_known { second } else { first };
    let value = scalar_constant(ty, merged, token);
    return append_instruction(op, ty, [base, value], if signed_type(ty) { 1 } else { 0 }, 0, token);
}

fn integer_peephole(node: InstructionNode) -> InstructionNode {
    if node.count != 2 || node.op == Call || memory_store(node.op) { return node; }
    let op = node.op;
    let left = operand(node, 0);
    let right = operand(node, 1);
    let ty = values[left].ty;
    if !integer_type(ty) || ty != values[right].ty { return node; }
    if left == right {
        if op == BitAnd || op == BitOr { return copy_node(left); }
        if op == Subtract || op == BitXor || op == NotEqual || op == Less || op == Greater { return constant_node(0); }
        if op == Equal || op == LessEqual || op == GreaterEqual { return constant_node(1); }
    }
    let l, known_left = known_folded_bits(left);
    let r, known_right = known_folded_bits(right);
    if op == Add || op == BitOr || op == BitXor || op == Multiply || op == BitAnd {
        let identity = if op == Multiply { 1 as u64 } else if op == BitAnd { integer_mask(ty) } else { 0 as u64 };
        if known_left && l == identity { return copy_node(right); }
        if known_right && r == identity { return copy_node(left); }
        if (op == Multiply || op == BitAnd) && ((known_left && l == 0) || (known_right && r == 0)) {
            return constant_node(0);
        }
    }
    if known_right {
        if op == Subtract && r == 0 { return copy_node(left); }
        if op == ShiftLeft || op == ShiftRight {
            let count_mask = if wide_scalar(ty) { 63 } else if ty == ByteType { 7 } else { 31 };
            if r & (count_mask as u64) == 0 { return copy_node(left); }
        }
        if (op == Divide || op == Remainder) && r == 1 {
            return if op == Divide { copy_node(left) } else { constant_node(0) };
        }
        if (op == Divide || op == Remainder) && node.a == 0 && r > 1 && r & (r - 1) == 0 {
            let shift = 63 - clz(r);
            let immediate = if op == Divide { ShiftRightImmediate } else { KeepLowBits };
            return InstructionNode { op: immediate as u8, count: 1, a: shift as u32, b: 0, c: left as u32 };
        }
    }
    return node;
}

fn low_bits_mask(width: i64) -> u64 { return (1 as u64 << width) - 1; }
