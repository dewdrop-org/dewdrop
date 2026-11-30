namespace aarch64;
import bytes;

enum Shift { Left, LogicalRight, ArithmeticRight, RotateRight }
enum LogicalOp { And, Or, Xor, AndFlags }
enum VectorIntegerOp { Add, Subtract, Multiply }
enum VectorBitwiseOp { And, Or, Xor }
enum VectorFloatOp { Add, Subtract, Multiply, Divide }
enum WideMove { Zero, Keep, Invert }
enum PairMode { Offset, PreIndex, PostIndex }
enum Indirect { Jump, Call, Return }

fn gpr(reg: i64) -> bool { return fits_unsigned(reg, 5); }
fn sf(wide: bool) -> i64 { return if wide { 0x80000000 } else { 0 }; }

fn shift_bits(shift: Shift) -> i64 {
    return match shift { Left => 0, LogicalRight => 1, ArithmeticRight => 2, RotateRight => 3 };
}

fn add_imm<A>(output: A&, dst: i64, src: i64, immediate: i64,
              wide: bool, subtract: bool = false, flags: bool = false, high: bool = false) -> bool {
    if !gpr(dst) || !gpr(src) || !fits_unsigned(immediate, 12) { return false; }
    let word = sf(wide) | 0x11000000 | (if subtract { 0x40000000 } else { 0 }) |
               (if flags { 0x20000000 } else { 0 }) | (if high { 0x400000 } else { 0 }) |
               (immediate << 10) | (src << 5) | dst;
    little(output, word, 4);
    true
}

fn add_reg<A>(output: A&, dst: i64, lhs: i64, rhs: i64, wide: bool,
              subtract: bool = false, flags: bool = false,
              shift: Shift = Shift.Left, amount: i64 = 0) -> bool {
    if !gpr(dst) || !gpr(lhs) || !gpr(rhs) || shift == Shift.RotateRight ||
       !fits_unsigned(amount, if wide { 6 } else { 5 }) { return false; }
    let word = sf(wide) | 0x0b000000 | (if subtract { 0x40000000 } else { 0 }) |
               (if flags { 0x20000000 } else { 0 }) | (shift_bits(shift) << 22) |
               (rhs << 16) | (amount << 10) | (lhs << 5) | dst;
    little(output, word, 4);
    true
}

fn logical<A>(output: A&, op: LogicalOp, dst: i64, lhs: i64, rhs: i64,
              wide: bool, shift: Shift = Shift.Left, amount: i64 = 0) -> bool {
    if !gpr(dst) || !gpr(lhs) || !gpr(rhs) || !fits_unsigned(amount, if wide { 6 } else { 5 }) {
        return false;
    }
    let opcode = match op { And => 0, Or => 1, Xor => 2, AndFlags => 3 };
    little(output, sf(wide) | 0x0a000000 | (opcode << 29) | (shift_bits(shift) << 22) |
                   (rhs << 16) | (amount << 10) | (lhs << 5) | dst, 4);
    true
}

fn multiply<A>(output: A&, dst: i64, lhs: i64, rhs: i64, wide: bool) -> bool {
    if !gpr(dst) || !gpr(lhs) || !gpr(rhs) { return false; }
    little(output, sf(wide) | 0x1b007c00 | (rhs << 16) | (lhs << 5) | dst, 4);
    true
}

// Encode a full-width 128-bit Advanced SIMD integer operation. Multiply is
// deliberately limited to the 16- and 32-bit lane widths shared with the
// baseline x86-64 SIMD encoder; AArch64 has no 64-bit integer vector multiply.
fn vector_integer<A>(output: A&, op: VectorIntegerOp, dst: i64, lhs: i64,
                     rhs: i64, width: i64) -> bool {
    if !gpr(dst) || !gpr(lhs) || !gpr(rhs) ||
       (width != 1 && width != 2 && width != 4 && width != 8) ||
       (op == VectorIntegerOp.Multiply && width != 2 && width != 4) { return false; }
    let size = match width { 1 => 0, 2 => 1, 4 => 2, _ => 3 };
    let opcode = match op { Add => 0x4e208400, Subtract => 0x6e208400, Multiply => 0x4e209c00 };
    little(output, opcode | (size << 22) | (rhs << 16) | (lhs << 5) | dst, 4);
    true
}

fn vector_bitwise<A>(output: A&, op: VectorBitwiseOp, dst: i64, lhs: i64, rhs: i64) -> bool {
    if !gpr(dst) || !gpr(lhs) || !gpr(rhs) { return false; }
    let opcode = match op { And => 0x4e201c00, Or => 0x4ea01c00, Xor => 0x6e201c00 };
    little(output, opcode | (rhs << 16) | (lhs << 5) | dst, 4);
    true
}

fn vector_float<A>(output: A&, op: VectorFloatOp, dst: i64, lhs: i64,
                   rhs: i64, width: i64) -> bool {
    if !gpr(dst) || !gpr(lhs) || !gpr(rhs) || (width != 4 && width != 8) { return false; }
    let opcode = match op {
        Add => 0x4e20d400, Subtract => 0x4ea0d400,
        Multiply => 0x6e20dc00, Divide => 0x6e20fc00
    };
    little(output, opcode | (if width == 8 { 0x400000 } else { 0 }) |
                   (rhs << 16) | (lhs << 5) | dst, 4);
    true
}

fn move_wide<A>(output: A&, op: WideMove, dst: i64, immediate: i64, shift: i64, wide: bool) -> bool {
    if !gpr(dst) || !fits_unsigned(immediate, 16) || (shift & 15) != 0 ||
       shift < 0 || shift > (if wide { 48 } else { 16 }) { return false; }
    let opcode = match op { Invert => 0, Zero => 2, Keep => 3 };
    little(output, sf(wide) | 0x12800000 | (opcode << 29) | ((shift >> 4) << 21) |
                   (immediate << 5) | dst, 4);
    true
}

// The scaled form accepts unsigned, naturally aligned offsets. The unscaled
// form accepts signed byte offsets. Loads of byte and halfword zero-extend.
fn memory<A>(output: A&, reg: i64, base: i64, offset: i64,
             width: i64, load: bool, unscaled: bool = false) -> bool {
    let size = match width { 1 => 0, 2 => 1, 4 => 2, 8 => 3, _ => -1 };
    if !gpr(reg) || !gpr(base) || size < 0 { return false; }
    var immediate = 0;
    if unscaled {
        if !fits_signed(offset, 9) { return false; }
        immediate = (offset & 0x1ff) << 12;
    } else {
        if offset % width != 0 || !fits_unsigned(offset / width, 12) { return false; }
        immediate = (offset / width) << 10;
    }
    little(output, (size << 30) | (if unscaled { 0x38000000 } else { 0x39000000 }) |
                   (if load { 0x400000 } else { 0 }) | immediate | (base << 5) | reg, 4);
    true
}

fn pair<A>(output: A&, first: i64, second: i64, base: i64, offset: i64,
           wide: bool, load: bool, mode: PairMode) -> bool {
    let scale = if wide { 8 } else { 4 };
    if !gpr(first) || !gpr(second) || !gpr(base) || offset % scale != 0 ||
       !fits_signed(offset / scale, 7) || (load && first == second) ||
       (mode != PairMode.Offset && base != 31 && (base == first || base == second)) {
        return false;
    }
    let opcode = match mode { Offset => 0x29000000, PreIndex => 0x29800000, PostIndex => 0x28800000 };
    little(output, sf(wide) | opcode | (if load { 0x400000 } else { 0 }) |
                   (((offset / scale) & 127) << 15) | (second << 10) | (base << 5) | first, 4);
    true
}

fn branch<A>(output: A&, offset: i64, link: bool = false) -> bool {
    if (offset & 3) != 0 || !fits_signed(offset >> 2, 26) { return false; }
    little(output, (if link { 0x94000000 } else { 0x14000000 }) | ((offset >> 2) & 0x3ffffff), 4);
    true
}

fn branch_cond<A>(output: A&, offset: i64, condition: i64) -> bool {
    if (offset & 3) != 0 || !fits_signed(offset >> 2, 19) || !fits_unsigned(condition, 4) {
        return false;
    }
    little(output, 0x54000000 | (((offset >> 2) & 0x7ffff) << 5) | condition, 4);
    true
}

fn branch_zero<A>(output: A&, reg: i64, offset: i64, wide: bool, nonzero: bool = false) -> bool {
    if !gpr(reg) || (offset & 3) != 0 || !fits_signed(offset >> 2, 19) { return false; }
    little(output, sf(wide) | 0x34000000 | (if nonzero { 0x1000000 } else { 0 }) |
                   (((offset >> 2) & 0x7ffff) << 5) | reg, 4);
    true
}

fn branch_reg<A>(output: A&, op: Indirect, reg: i64) -> bool {
    if !gpr(reg) { return false; }
    let opcode = match op { Jump => 0xd61f0000, Call => 0xd63f0000, Return => 0xd65f0000 };
    little(output, opcode | (reg << 5), 4);
    true
}

fn nop<A>(output: A&) { little(output, 0xd503201f, 4); }

fn breakpoint<A>(output: A&, immediate: i64) -> bool {
    if !fits_unsigned(immediate, 16) { return false; }
    little(output, 0xd4200000 | (immediate << 5), 4);
    true
}
