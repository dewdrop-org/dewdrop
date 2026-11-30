namespace riscv;
import bytes;

enum IntegerOp {
    Add, Subtract, ShiftLeft, Less, LessUnsigned, Xor, ShiftRight, ShiftArithmetic, Or, And,
    Multiply, MultiplyHigh, MultiplyHighSignedUnsigned, MultiplyHighUnsigned,
    Divide, DivideUnsigned, Remainder, RemainderUnsigned
}
enum ImmediateOp { Add, Less, LessUnsigned, Xor, Or, And }
enum ShiftOp { Left, LogicalRight, ArithmeticRight }
enum BranchOp { Equal, NotEqual, Less, GreaterEqual, LessUnsigned, GreaterEqualUnsigned }
enum VectorIntegerOp { Add, Subtract, Multiply }
enum VectorBitwiseOp { And, Or, Xor }
enum VectorFloatOp { Add, Subtract, Multiply, Divide }

fn gpr(reg: i64) -> bool { return fits_unsigned(reg, 5); }

fn rd_bits(rd: i64) -> i64 { return rd << 7; }
fn rs1_bits(rs1: i64) -> i64 { return rs1 << 15; }
fn rs2_bits(rs2: i64) -> i64 { return rs2 << 20; }

fn i_type<A>(output: A&, opcode: i64, funct3: i64, rd: i64, rs1: i64, bits: i64) {
    little(output, (bits << 20) | rs1_bits(rs1) | (funct3 << 12) | rd_bits(rd) | opcode, 4);
}

fn alu<A>(output: A&, op: IntegerOp, rd: i64, rs1: i64, rs2: i64, word: bool = false) -> bool {
    if !gpr(rd) || !gpr(rs1) || !gpr(rs2) { return false; }
    if word && (op == IntegerOp.Less || op == IntegerOp.LessUnsigned ||
                op == IntegerOp.Xor || op == IntegerOp.Or || op == IntegerOp.And ||
                op == IntegerOp.MultiplyHigh || op == IntegerOp.MultiplyHighSignedUnsigned ||
                op == IntegerOp.MultiplyHighUnsigned) { return false; }
    let funct3 = match op {
        Add => 0, Subtract => 0, ShiftLeft => 1, Less => 2, LessUnsigned => 3, Xor => 4,
        ShiftRight => 5, ShiftArithmetic => 5, Or => 6, And => 7,
        Multiply => 0, MultiplyHigh => 1, MultiplyHighSignedUnsigned => 2, MultiplyHighUnsigned => 3,
        Divide => 4, DivideUnsigned => 5, Remainder => 6, RemainderUnsigned => 7
    };
    let funct7 = match op {
        Subtract => 0x20, ShiftArithmetic => 0x20, Multiply => 1, MultiplyHigh => 1,
        MultiplyHighSignedUnsigned => 1, MultiplyHighUnsigned => 1, Divide => 1,
        DivideUnsigned => 1, Remainder => 1, RemainderUnsigned => 1, _ => 0
    };
    let opcode = if word { 0x3b } else { 0x33 };
    little(output, (funct7 << 25) | rs2_bits(rs2) | rs1_bits(rs1) |
                   (funct3 << 12) | rd_bits(rd) | opcode, 4);
    true
}

fn alu_imm<A>(output: A&, op: ImmediateOp, rd: i64, rs1: i64, imm: i64, word: bool = false) -> bool {
    if !gpr(rd) || !gpr(rs1) || !fits_signed(imm, 12) || (word && op != ImmediateOp.Add) {
        return false;
    }
    let funct3 = match op { Add => 0, Less => 2, LessUnsigned => 3, Xor => 4, Or => 6, And => 7 };
    i_type(output, if word { 0x1b } else { 0x13 }, funct3, rd, rs1, imm & 0xfff);
    true
}

fn shift_imm<A>(output: A&, op: ShiftOp, rd: i64, rs1: i64, amount: i64, word: bool = false) -> bool {
    if !gpr(rd) || !gpr(rs1) || !fits_unsigned(amount, if word { 5 } else { 6 }) {
        return false;
    }
    let funct3 = if op == ShiftOp.Left { 1 } else { 5 };
    let high = if op == ShiftOp.ArithmeticRight { 0x400 } else { 0 };
    i_type(output, if word { 0x1b } else { 0x13 }, funct3, rd, rs1, amount | high);
    true
}

fn load<A>(output: A&, rd: i64, base: i64, offset: i64, width: i64, unsigned_load: bool = false) -> bool {
    let size = match width { 1 => 0, 2 => 1, 4 => 2, 8 => 3, _ => -1 };
    if !gpr(rd) || !gpr(base) || !fits_signed(offset, 12) || size < 0 ||
       (size == 3 && unsigned_load) { return false; }
    i_type(output, 0x03, size | (if unsigned_load { 4 } else { 0 }), rd, base, offset & 0xfff);
    true
}

fn store<A>(output: A&, src: i64, base: i64, offset: i64, width: i64) -> bool {
    let size = match width { 1 => 0, 2 => 1, 4 => 2, 8 => 3, _ => -1 };
    if !gpr(src) || !gpr(base) || !fits_signed(offset, 12) || size < 0 { return false; }
    let immediate = offset & 0xfff;
    little(output, ((immediate >> 5) << 25) | rs2_bits(src) | rs1_bits(base) |
                   (size << 12) | ((immediate & 31) << 7) | 0x23, 4);
    true
}

fn branch<A>(output: A&, op: BranchOp, rs1: i64, rs2: i64, offset: i64) -> bool {
    if !gpr(rs1) || !gpr(rs2) || !fits_signed(offset, 13) || (offset & 1) != 0 {
        return false;
    }
    let funct3 = match op {
        Equal => 0, NotEqual => 1, Less => 4, GreaterEqual => 5,
        LessUnsigned => 6, GreaterEqualUnsigned => 7
    };
    let immediate = ((offset & 0x1000) << 19) | ((offset & 0x7e0) << 20) |
                    ((offset & 0x1e) << 7) | ((offset & 0x800) >> 4);
    little(output, immediate | rs2_bits(rs2) | rs1_bits(rs1) | (funct3 << 12) | 0x63, 4);
    true
}

fn jal<A>(output: A&, rd: i64, offset: i64) -> bool {
    if !gpr(rd) || !fits_signed(offset, 21) || (offset & 1) != 0 { return false; }
    let immediate = ((offset & 0x100000) << 11) | ((offset & 0x7fe) << 20) |
                    ((offset & 0x800) << 9) | (offset & 0xff000);
    little(output, immediate | rd_bits(rd) | 0x6f, 4);
    true
}

fn jalr<A>(output: A&, rd: i64, base: i64, offset: i64) -> bool {
    if !gpr(rd) || !gpr(base) || !fits_signed(offset, 12) { return false; }
    i_type(output, 0x67, 0, rd, base, offset & 0xfff);
    true
}

// The caller supplies the encoded high 20-bit field, without the low 12 zeros.
fn upper<A>(output: A&, rd: i64, high: i64, pc_relative: bool) -> bool {
    if !gpr(rd) || !fits_unsigned(high, 20) { return false; }
    little(output, (high << 12) | rd_bits(rd) | (if pc_relative { 0x17 } else { 0x37 }), 4);
    true
}

fn fence<A>(output: A&, predecessor: i64, successor: i64) -> bool {
    if !fits_unsigned(predecessor, 4) || !fits_unsigned(successor, 4) { return false; }
    little(output, (predecessor << 24) | (successor << 20) | 0x0f, 4);
    true
}

fn vector_word<A>(output: A&, operation: i64, kind: i64,
                  dst: i64, lhs: i64, rhs: i64) -> bool {
    if !gpr(dst) || !gpr(lhs) || !gpr(rhs) { return false; }
    little(output, (operation << 26) | (1 << 25) | (lhs << 20) |
                   (rhs << 15) | (kind << 12) | (dst << 7) | 0x57, 4);
    true
}

// Select exactly the low 128 bits of an RVV m1 register. The resulting code is
// independent of VLEN as long as the implementation provides at least 128 bits.
fn vector_shape<A>(output: A&, width: i64) -> bool {
    if width != 1 && width != 2 && width != 4 && width != 8 { return false; }
    let size = match width { 1 => 0, 2 => 1, 4 => 2, _ => 3 };
    little(output, 0xcc007057 | (size << 23) | ((16 / width) << 15), 4);
    true
}

fn vector_integer<A>(output: A&, op: VectorIntegerOp, dst: i64, lhs: i64, rhs: i64) -> bool {
    let operation = match op { Add => 0, Subtract => 2, Multiply => 37 };
    return vector_word(output, operation, if op == VectorIntegerOp.Multiply { 2 } else { 0 },
                       dst, lhs, rhs);
}

fn vector_bitwise<A>(output: A&, op: VectorBitwiseOp, dst: i64, lhs: i64, rhs: i64) -> bool {
    let operation = match op { And => 9, Or => 10, Xor => 11 };
    return vector_word(output, operation, 0, dst, lhs, rhs);
}

fn vector_float<A>(output: A&, op: VectorFloatOp, dst: i64, lhs: i64, rhs: i64) -> bool {
    let operation = match op { Add => 0, Subtract => 2, Multiply => 36, Divide => 32 };
    return vector_word(output, operation, 1, dst, lhs, rhs);
}

fn ecall<A>(output: A&) { little(output, 0x00000073, 4); }
fn ebreak<A>(output: A&) { little(output, 0x00100073, 4); }
