fn copy_node(value: i64) -> InstructionNode {
    return InstructionNode { op: Rebrand, count: 1, a: 0, b: 0, c: value as u32 };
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
