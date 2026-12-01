namespace x86;
import bytes;

enum IntegerOp { Add, Subtract, Multiply, And, Or, Xor, Compare, Test }
enum ShiftOp { Left, LogicalRight, ArithmeticRight }

fn gpr(register: i64) -> bool { return fits_unsigned(register, 4); }

fn rex<A>(output: A&, reg: i64, rm: i64, wide: bool, force: bool = false) {
    let prefix = 0x40 | (if wide { 8 } else { 0 }) | ((reg >> 3) << 2) | (rm >> 3);
    if prefix != 0x40 || force { byte(output, prefix); }
}

fn modrm(mode: i64, reg: i64, rm: i64) -> i64 {
    return (mode << 6) | ((reg & 7) << 3) | (rm & 7);
}

fn mov_register<A>(output: A&, dst: i64, src: i64, wide: bool = false) -> bool {
    if !gpr(dst) || !gpr(src) { return false; }
    rex(output, src, dst, wide);
    byte(output, 0x89);
    byte(output, modrm(3, src, dst));
    true
}

fn mov_imm<A>(output: A&, dst: i64, value: i64, wide: bool = false) -> bool {
    if !gpr(dst) || (!wide && !fits_signed(value, 32) && !fits_unsigned(value, 32)) {
        return false;
    }
    if wide && fits_unsigned(value, 32) {
        // A 32-bit register write clears the upper half and is shorter than
        // movabs for every zero-extended 32-bit constant.
        rex(output, 0, dst, false);
        byte(output, 0xb8 | (dst & 7));
        little(output, value, 4);
        return true;
    }
    if wide && fits_signed(value, 32) {
        // C7 /0 sign-extends imm32 to the 64-bit destination.
        rex(output, 0, dst, true);
        byte(output, 0xc7);
        byte(output, modrm(3, 0, dst));
        little(output, value, 4);
        return true;
    }
    rex(output, 0, dst, wide);
    byte(output, 0xb8 | (dst & 7));
    little(output, value, if wide { 8 } else { 4 });
    true
}

fn alu<A>(output: A&, op: IntegerOp, dst: i64, src: i64, wide: bool = false) -> bool {
    if !gpr(dst) || !gpr(src) { return false; }
    let opcode = match op {
        Add => 0x01, Subtract => 0x29, And => 0x21,
        Or => 0x09, Xor => 0x31, Compare => 0x39, Test => 0x85, Multiply => 0xaf
    };
    let multiply = op == IntegerOp.Multiply;
    let reg = if multiply { dst } else { src };
    let rm = if multiply { src } else { dst };
    rex(output, reg, rm, wide);
    if multiply { byte(output, 0x0f); }
    byte(output, opcode);
    byte(output, modrm(3, reg, rm));
    true
}

fn alu_immediate<A>(output: A&, op: IntegerOp, dst: i64, value: i64, wide: bool) -> bool {
    if !gpr(dst) || !fits_signed(value, 32) { return false; }
    let group = match op {
        Add => 0, Or => 1, And => 4, Subtract => 5, Xor => 6, Compare => 7, _ => -1
    };
    if group < 0 { return false; }
    if fits_signed(value, 8) { arith_imm8(output, group, dst, value, wide); }
    else {
        rex(output, 0, dst, wide);
        byte(output, 0x81);
        byte(output, modrm(3, group, dst));
        little(output, value, 4);
    }
    true
}

fn xmm_bits<A>(output: A&, xmm: i64, reg: i64, wide: bool, to_xmm: bool) {
    byte(output, 0x66);
    rex(output, xmm, reg, wide);
    output.append([0x0f, if to_xmm { 0x6e } else { 0x7e }]);
    byte(output, modrm(3, xmm, reg));
}

fn float_binary<A>(output: A&, opcode: i64, wide: bool, dst: i64 = 0, src: i64 = 1) {
    byte(output, if wide { 0xf2 } else { 0xf3 });
    rex(output, dst, src, false);
    byte(output, 0x0f);
    byte(output, opcode);
    byte(output, modrm(3, dst, src));
}

fn float_compare<A>(output: A&, wide: bool, left: i64 = 0, right: i64 = 1) {
    if wide { byte(output, 0x66); }
    rex(output, left, right, false);
    output.append([0x0f, 0x2e]); // ucomiss/ucomisd
    byte(output, modrm(3, left, right));
}

enum PackedHalf { Add, Subtract, Multiply, Divide }

fn packed_half<A>(output: A&, op: PackedHalf) {
    let opcode = match op { Add => 0x58, Subtract => 0x5c, Multiply => 0x59, Divide => 0x5e };
    output.append([0x62, 0xf5, 0x7c, 0x08, opcode as u8, 0xc1]); // xmm0, xmm0, xmm1
}

fn convert_half<A>(output: A&, narrow: bool) {
    // vcvtss2sh or vcvtsh2ss, operating on the low lane of xmm0.
    if narrow { output.append([0x62, 0xf5, 0x7c, 0x08, 0x1d, 0xc0]); }
    else { output.append([0x62, 0xf6, 0x7c, 0x08, 0x13, 0xc0]); }
}

fn divide_accumulator<A>(output: A&, signed: bool, wide: bool) {
    if signed {
        if wide { byte(output, 0x48); }
        byte(output, 0x99); // cdq/cqo
    } else { alu(output, IntegerOp.Xor, 2, 2); }
    rex(output, 0, 1, wide);
    output.append([0xf7, if signed { 0xf9 } else { 0xf1 }]); // idiv/div rcx or ecx
}

fn negate<A>(output: A&, wide: bool) {
    rex(output, 0, 0, wide);
    output.append([0xf7, 0xd8]);
}

fn shift_imm<A>(output: A&, dst: i64, amount: i64, right: bool, wide: bool, signed: bool = false) {
    rex(output, 0, dst, wide);
    byte(output, 0xc1);
    byte(output, modrm(3, if !right { 4 } else if signed { 7 } else { 5 }, dst));
    byte(output, amount);
}

fn shift_cl<A>(output: A&, op: ShiftOp, dst: i64, wide: bool = false) -> bool {
    if !gpr(dst) { return false; }
    let group = match op { Left => 4, LogicalRight => 5, ArithmeticRight => 7 };
    rex(output, 0, dst, wide);
    byte(output, 0xd3);
    byte(output, modrm(3, group, dst));
    true
}

fn setcc<A>(output: A&, condition: i64, dst: i64) -> bool {
    if !fits_unsigned(condition, 4) || !gpr(dst) { return false; }
    rex(output, 0, dst, false, dst >= 4);
    byte(output, 0x0f);
    byte(output, 0x90 | condition);
    byte(output, modrm(3, 0, dst));
    true
}

fn extend_byte<A>(output: A&, dst: i64, src: i64) -> bool {
    if !gpr(dst) || !gpr(src) { return false; }
    rex(output, dst, src, false, src >= 4);
    byte(output, 0x0f);
    byte(output, 0xb6);
    byte(output, modrm(3, dst, src));
    true
}

// Addressing uses a 64-bit base plus a signed byte displacement.
// Narrow loads zero-extend to a 32-bit destination.
fn memory<A>(output: A&, reg: i64, base: i64, disp: i64, width: i64,
             store: bool, force_disp32: bool = false) -> bool {
    if !gpr(reg) || !gpr(base) || !fits_signed(disp, 32) ||
       (width != 1 && width != 2 && width != 4 && width != 8) { return false; }
    let low_base = base & 7;
    let mode = if force_disp32 { 2 }
               else if disp == 0 && low_base != 5 { 0 }
               else if fits_signed(disp, 8) { 1 }
               else { 2 };
    if store && width == 2 { byte(output, 0x66); }
    rex(output, reg, base, width == 8, store && width == 1 && reg >= 4);
    if !store && width <= 2 {
        byte(output, 0x0f);
        byte(output, if width == 1 { 0xb6 } else { 0xb7 });
    } else { byte(output, if !store { 0x8b } else if width == 1 { 0x88 } else { 0x89 }); }
    byte(output, modrm(mode, reg, base));
    if low_base == 4 { byte(output, 0x24); } // SIB with no index
    if mode != 0 { little(output, disp, if mode == 1 { 1 } else { 4 }); }
    true
}

fn stack_register<A>(output: A&, reg: i64, pop: bool) -> bool {
    if !gpr(reg) { return false; }
    rex(output, 0, reg, false);
    byte(output, (if pop { 0x58 } else { 0x50 }) | (reg & 7));
    true
}

fn xmm_memory<A>(output: A&, reg: i64, base: i64, disp: i64, store: bool, width: i64) -> bool {
    if !gpr(reg) || !gpr(base) || !fits_signed(disp, 32) { return false; }
    if width != 4 && width != 8 && width != 16 { return false; }
    let mode = if disp == 0 && (base & 7) != 5 { 0 } else if fits_signed(disp, 8) { 1 } else { 2 };
    byte(output, if width == 8 { 0xf2 } else { 0xf3 });
    rex(output, reg, base, false);
    byte(output, 0x0f);
    byte(output, if width == 16 { if store { 0x7f } else { 0x6f } } else { if store { 0x11 } else { 0x10 } });
    byte(output, modrm(mode, reg, base));
    if base & 7 == 4 { byte(output, 0x24); }
    if mode != 0 { little(output, disp, if mode == 1 { 1 } else { 4 }); }
    return true;
}

fn vector_memory<A>(output: A&, reg: i64, base: i64, disp: i64, store: bool) -> bool {
    return xmm_memory(output, reg, base, disp, store, 16);
}
fn packed<A>(output: A&, opcode: i64, dst: i64, src: i64) {
    byte(output, 0x66);
    rex(output, dst, src, false);
    output.append([0x0f, opcode as u8]);
    byte(output, modrm(3, dst, src));
}

fn vector_shuffle<A>(output: A&, dst: i64, src: i64, lanes: i64) {
    packed(output, 0x70, dst, src); // pshufd
    byte(output, lanes);
}

fn arith_imm8<A>(output: A&, group: i64, dst: i64, value: i64, wide: bool = false) {
    rex(output, 0, dst, wide);
    output.append([0x83, modrm(3, group, dst) as u8, value as! u8]);
}

fn adjust_rsp<A>(output: A&, amount: i64, subtract: bool) -> bool {
    if amount < 0 || !fits_signed(amount, 32) { return false; }
    byte(output, 0x48);
    byte(output, 0x81);
    byte(output, if subtract { 0xec } else { 0xc4 });
    little(output, amount, 4);
    true
}

fn call_rel32<A>(output: A&, displacement: i64 = 0) -> bool {
    if !fits_signed(displacement, 32) { return false; }
    byte(output, 0xe8);
    little(output, displacement, 4);
    true
}

// A condition of -1 selects JMP. Otherwise use the Jcc condition nibble.
fn jump_rel32<A>(output: A&, displacement: i64 = 0, condition: i64 = -1) -> bool {
    if !fits_signed(displacement, 32) || (condition != -1 && !fits_unsigned(condition, 4)) {
        return false;
    }
    if condition < 0 { byte(output, 0xe9); }
    else { byte(output, 0x0f); byte(output, 0x80 | condition); }
    little(output, displacement, 4);
    true
}

fn patch_rel32(output: u8[:], displacement_at: i64, target: i64) -> bool {
    if displacement_at < 0 || displacement_at > output.len - 4 || target < 0 { return false; }
    let displacement = target - (displacement_at + 4);
    if !fits_signed(displacement, 32) { return false; }
    patch32(output, displacement_at, displacement);
    true
}

fn ret<A>(output: A&) { byte(output, 0xc3); }
fn nop<A>(output: A&) { byte(output, 0x90); }

fn ud2<A>(output: A&) {
    byte(output, 0x0f);
    byte(output, 0x0b);
}
