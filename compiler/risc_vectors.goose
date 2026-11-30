var rv_vector_width = 0;
var rv_uses_vectors = false;
fn lane_size(width: i64) -> i64 { return match width { 1 => 0, 2 => 1, 4 => 2, _ => 3 }; }
fn risc_vector_work(index: i64) -> i64 { return if arm_machine() { index } else { [1, 2, 4][index] }; }

fn rv_shape(width: i64) {
    if rv_vector_width == width { return; }
    // Fixed 128-bit Dewdrop vectors use only the low lanes of RVV m1.
    invariant(riscv::vector_shape(native_text, width));
    rv_vector_width = width;
    rv_uses_vectors = true;
}

fn rv_vop(op: i64, kind: i64, dst: i64, vs2: i64, vs1: i64, masked: bool = false) {
    risc_word(op << 26 | (if masked { 0 } else { 1 << 25 }) |
              vs2 << 20 | vs1 << 15 | kind << 12 | dst << 7 | 0x57);
}

fn risc_vec_copy(dst: i64, src: i64) {
    if dst == src { return; }
    if arm_machine() { risc_word(0x4ea01c00 | src << 16 | src << 5 | dst); }
    else {
        if rv_vector_width == 0 { rv_shape(1); }
        rv_vop(23, 0, dst, 0, src);
    }
}

fn risc_vec_mem(reg: i64, base: i64, offset: i64, load: bool) {
    var address = base;
    if arm_machine() {
        var disp = offset;
        if disp < 0 || disp % 16 != 0 || disp / 16 >= 4096 {
            address = risc_address_reg();
            risc_address(address, base, offset);
            disp = 0;
        }
        risc_word((if load { 0x3dc00000 } else { 0x3d800000 }) | (disp / 16) << 10 | address << 5 | reg);
    } else {
        if offset != 0 {
            address = risc_address_reg();
            risc_address(address, base, offset);
        }
        rv_shape(1);
        risc_word((if load { 0x02000007 } else { 0x02000027 }) | address << 15 | reg << 7);
    }
}

fn risc_read_vector(input: i64, work: i64) -> i64 {
    let home = risc_home(canonical_value(input));
    invariant(home >= 0);
    if home < RiscSlot { return home; }
    risc_vec_mem(work, risc_sp(), risc_slot(home), true);
    return work;
}

fn risc_write_vector(value: i64, reg: i64) {
    if !live_values[value] { return; }
    let home = risc_home(value);
    invariant(home >= 0);
    if home >= RiscSlot { risc_vec_mem(reg, risc_sp(), risc_slot(home), false); }
    else { risc_vec_copy(home, reg); }
}

fn risc_vec_splat(dst: i64, src: i64, width: i64) {
    if arm_machine() { risc_word(0x4e000c00 | width << 16 | src << 5 | dst); }
    else { rv_shape(width); rv_vop(23, 4, dst, 0, src); }
}

fn risc_vec_insert(dst: i64, src: i64, scalar: i64, width: i64, lane: i64) {
    if arm_machine() {
        risc_vec_copy(dst, src);
        risc_word(0x4e001c00 | (width * (2 * lane + 1)) << 16 | scalar << 5 | dst);
    } else {
        rv_shape(width);
        rv_vop(20, 2, 3, 0, 17);                // vid.v v3
        rv_vop(24, 3, 0, 3, lane);             // vmseq.vi v0,v3,lane
        rv_vop(23, 4, dst, src, scalar, true);  // vmerge.vxm dst,src,scalar,v0
    }
}

fn risc_vec_extract(dst: i64, src: i64, width: i64, lane: i64, signed: bool) {
    if arm_machine() {
        let code = if signed && width < 4 { 0x0e002c00 } else { 0x0e003c00 };
        risc_word(code | (if width == 8 { 0x40000000 } else { 0 }) |
                  (width * (2 * lane + 1)) << 16 | src << 5 | dst);
    } else {
        rv_shape(width);
        var low = src;
        if lane != 0 {
            low = risc_vector_work(2);
            rv_vop(15, 3, low, src, lane);
        }
        rv_vop(16, 2, dst, low, 0);
        if !signed && width < 4 {
            let shift = 64 - width * 8;
            risc_shift(dst, dst, shift, true, true);
            risc_shift(dst, dst, shift, false, true);
        }
    }
}

fn risc_half_to_float(value: i64) {
    if native_fp16 {
        let fp = if arm_machine() { 5 } else { 30 };
        if arm_machine() {
            risc_word(0x1ee70000 | value << 5 | fp); // fmov hD,wN
            risc_word(0x1ee24000 | fp << 5 | fp);    // fcvt sD,hN
        } else {
            risc_word(0xf4000053 | value << 15 | fp << 7);         // fmv.h.x
            risc_word(0x40200053 | fp << 15 | fp << 7);            // fcvt.s.h
        }
        risc_fp_move(value, fp, false, false);
        return;
    }
    // Integer widening also handles denormals on targets without FP16.
    let sign = risc_work(1);
    let limit = risc_work(2);
    let exponent = risc_work(3);
    risc_shift(sign, value, 15, false, false);
    risc_shift(sign, sign, 31, true, false);
    risc_shift(value, value, 17, true, false);
    risc_shift(value, value, 17, false, false);
    let zero = risc_cond_jump(Equal, value, risc_zero());
    risc_const(limit, 0x400);
    let normal = risc_cond_jump(GreaterEqual, value, limit);
    risc_const(exponent, 113);
    let normalize = native_text.len;
    risc_shift(value, value, 1, true, false);
    if arm_machine() { invariant(aarch64::add_imm(native_text, exponent, exponent, 1, false, true)); }
    else { invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, exponent, exponent, -1, true)); }
    risc_patch_jump(risc_cond_jump(Less, value, limit), normalize);
    risc_binary(value, Subtract, value, limit, false);
    risc_shift(value, value, 13, true, false);
    risc_shift(exponent, exponent, 23, true, false);
    risc_binary(value, BitOr, value, exponent, false);
    let subnormal_done = risc_jump_placeholder();
    risc_patch_jump(normal, native_text.len);
    risc_const(limit, 0x7c00);
    let special = risc_cond_jump(GreaterEqual, value, limit);
    risc_shift(value, value, 13, true, false);
    risc_const(limit, 0x38000000);
    risc_binary(value, Add, value, limit, false);
    let normal_done = risc_jump_placeholder();
    risc_patch_jump(special, native_text.len);
    let infinity = risc_cond_jump(Equal, value, limit);
    risc_const(limit, 0x200);
    risc_binary(value, BitOr, value, limit, false);
    risc_patch_jump(infinity, native_text.len);
    risc_shift(value, value, 13, true, false);
    risc_const(limit, 0x70000000);
    risc_binary(value, Add, value, limit, false);
    risc_patch_jump(zero, native_text.len);
    risc_patch_jump(subnormal_done, native_text.len);
    risc_patch_jump(normal_done, native_text.len);
    risc_binary(value, BitOr, value, sign, false);
}

fn risc_float_to_half(dst: i64, src: i64) {
    invariant(native_fp16);
    let fp = if arm_machine() { 5 } else { 30 };
    risc_fp_move(fp, src, false, true);
    if arm_machine() {
        risc_word(0x1e23c000 | fp << 5 | fp);  // fcvt hD,sN
        risc_word(0x1ee60000 | fp << 5 | dst); // fmov wD,hN
    } else {
        risc_word(0x44007053 | fp << 15 | fp << 7);  // fcvt.h.s, dynamic rounding
        risc_word(0xe4000053 | fp << 15 | dst << 7); // fmv.x.h
    }
}

fn risc_vec_binary(dst: i64, left: i64, right: i64, op: i64, shape: i64) {
    let width = lane_width(shape);
    if arm_machine() {
        if vector_bitwise(op) {
            let encoded = match op {
                VectorAnd => aarch64::vector_bitwise(native_text, aarch64::VectorBitwiseOp.And, dst, left, right),
                VectorOr => aarch64::vector_bitwise(native_text, aarch64::VectorBitwiseOp.Or, dst, left, right),
                _ => aarch64::vector_bitwise(native_text, aarch64::VectorBitwiseOp.Xor, dst, left, right)
            };
            invariant(encoded);
        } else if float_vector(shape) {
            if shape == F16Vector {
                let code = match op { VectorAdd => 0x4e401400, VectorSub => 0x4ec01400, VectorMul => 0x6e401c00, _ => 0x6e403c00 };
                risc_word(code | right << 16 | left << 5 | dst);
            } else {
                let encoded = match op {
                    VectorAdd => aarch64::vector_float(native_text, aarch64::VectorFloatOp.Add, dst, left, right, width),
                    VectorSub => aarch64::vector_float(native_text, aarch64::VectorFloatOp.Subtract, dst, left, right, width),
                    VectorMul => aarch64::vector_float(native_text, aarch64::VectorFloatOp.Multiply, dst, left, right, width),
                    _ => aarch64::vector_float(native_text, aarch64::VectorFloatOp.Divide, dst, left, right, width)
                };
                invariant(encoded);
            }
        } else if op == VectorMul && width == 8 {
            // NEON has no two-lane 64-bit integer multiply.
            for lane in 2 {
                let a = risc_work(0);
                let b = risc_work(1);
                risc_vec_extract(a, left, 8, lane, false);
                risc_vec_extract(b, right, 8, lane, false);
                risc_binary(a, Multiply, a, b, true);
                risc_vec_insert(dst, dst, a, 8, lane);
            }
        } else {
            let encoded = match op {
                VectorAdd => aarch64::vector_integer(native_text, aarch64::VectorIntegerOp.Add, dst, left, right, width),
                VectorSub => aarch64::vector_integer(native_text, aarch64::VectorIntegerOp.Subtract, dst, left, right, width),
                _ => aarch64::vector_integer(native_text, aarch64::VectorIntegerOp.Multiply, dst, left, right, width)
            };
            invariant(encoded);
        }
    } else {
        rv_shape(if vector_bitwise(op) { 1 } else { width });
        if vector_bitwise(op) {
            let encoded = match op {
                VectorAnd => riscv::vector_bitwise(native_text, riscv::VectorBitwiseOp.And, dst, left, right),
                VectorOr => riscv::vector_bitwise(native_text, riscv::VectorBitwiseOp.Or, dst, left, right),
                _ => riscv::vector_bitwise(native_text, riscv::VectorBitwiseOp.Xor, dst, left, right)
            };
            invariant(encoded);
        } else if float_vector(shape) {
            let encoded = match op {
                VectorAdd => riscv::vector_float(native_text, riscv::VectorFloatOp.Add, dst, left, right),
                VectorSub => riscv::vector_float(native_text, riscv::VectorFloatOp.Subtract, dst, left, right),
                VectorMul => riscv::vector_float(native_text, riscv::VectorFloatOp.Multiply, dst, left, right),
                _ => riscv::vector_float(native_text, riscv::VectorFloatOp.Divide, dst, left, right)
            };
            invariant(encoded);
        } else {
            let encoded = match op {
                VectorAdd => riscv::vector_integer(native_text, riscv::VectorIntegerOp.Add, dst, left, right),
                VectorSub => riscv::vector_integer(native_text, riscv::VectorIntegerOp.Subtract, dst, left, right),
                _ => riscv::vector_integer(native_text, riscv::VectorIntegerOp.Multiply, dst, left, right)
            };
            invariant(encoded);
        }
    }
}

fn risc_vector(node: InstructionNode, result: i64) {
    let op = node.op;
    let shape = if op == VectorPack || op == VectorSplat { values[result].ty } else { values[operand(node, 0)].ty };
    let width = lane_width(shape);
    let scratch = risc_vector_work(2);
    let work = risc_work(0);
    let dest = risc_destination(result, scratch);
    if op == VectorPack {
        risc_vec_splat(dest, risc_read(operand(node, 0), work), width);
        for lane in 1..node.count { risc_vec_insert(dest, dest, risc_read(operand(node, lane), work), width, lane); }
        risc_write_vector(result, dest);
        return;
    }
    if op == VectorSplat {
        var scalar = risc_read(operand(node, 0), work);
        if shape == F16Vector { risc_float_to_half(work, scalar); scalar = work; }
        risc_vec_splat(dest, scalar, width);
        risc_write_vector(result, dest);
        return;
    }
    let left = risc_read_vector(operand(node, 0), risc_vector_work(0));
    if op == VectorExtract {
        let dst = if shape == F16Vector { work } else { risc_destination(result, work) };
        risc_vec_extract(dst, left, width, node.a, shape == I8Vector || shape == I16Vector);
        if shape == F16Vector { risc_half_to_float(dst); }
        risc_write(result, dst);
    } else if op == VectorSum {
        if arm_machine() {
            risc_word(0x4eb1b800 | left << 5 | scratch);  // addv sD,vN.4s
            risc_vec_extract(work, scratch, 4, 0, false);
        } else {
            rv_shape(4);
            rv_vop(23, 4, scratch, 0, 0);                 // vmv.v.x scratch,zero
            rv_vop(0, 2, scratch, left, scratch);        // vredsum.vs
            risc_vec_extract(work, scratch, 4, 0, false);
        }
        risc_write(result, work);
    } else if op == VectorReplace {
        var scalar = risc_read(operand(node, 1), work);
        if shape == F16Vector { risc_float_to_half(work, scalar); scalar = work; }
        risc_vec_insert(dest, left, scalar, width, node.a);
        risc_write_vector(result, dest);
    } else if op == VectorReinterpret { risc_write_vector(result, left); }
    else {
        let right = risc_read_vector(operand(node, 1), risc_vector_work(1));
        let out = if arm_machine() && op == VectorMul && width == 8 && !float_vector(shape) { scratch } else { dest };
        risc_vec_binary(out, left, right, op, shape);
        risc_write_vector(result, out);
    }
}

fn risc_step(reg: i64, amount: i64, wide: bool) {
    if arm_machine() {
        invariant(aarch64::add_imm(native_text, reg, reg, if amount < 0 { -amount } else { amount }, wide, amount < 0));
    } else { invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, reg, reg, amount, !wide)); }
}

fn risc_reduce_bytes(node: InstructionNode, result: i64) {
    let counting = byte_count_reduction(node.a);
    let sum = node.a == Add || counting || node.a == WideByteSum;
    let ptr = risc_work(0);
    let count = risc_work(1);
    let acc = risc_work(2);
    let work = risc_work(3);
    let data = risc_vector_work(0);
    let packed = risc_vector_work(1);
    let needle = risc_vector_work(2);
    risc_move(ptr, risc_read(operand(node, 0), ptr));
    risc_move(count, risc_read(operand(node, 1), count), false);
    if node.b != 0 {
        // Pointer arithmetic needs an XLEN-wide zero-extended U32. Reload the
        // canonical narrow value afterwards for the existing U32 comparison.
        risc_const(work, node.b, !arm_machine());
        risc_binary(ptr, Add, ptr, work, true);
        if !arm_machine() { risc_const(work, node.b); }
        let short = risc_cond_jump(Less, count, work);
        risc_binary(count, Subtract, count, work, false);
        let ready = risc_jump_placeholder();
        risc_patch_jump(short, native_text.len);
        risc_const(count, 0);
        risc_patch_jump(ready, native_text.len);
    }
    risc_const(acc, 0);
    if counting {
        risc_const(work, node.a - ByteCountBase);
        risc_vec_splat(needle, work, 1);
    } else if !sum {
        risc_const(work, if node.a == BitAnd { 255 as u64 } else { 0 as u64 });
        risc_vec_splat(packed, work, 1);
    }
    let vectors = native_text.len;
    risc_const(work, 16);
    let tail = risc_cond_jump(Less, count, work);
    // The sum loop can re-enter after switching from e8 to e16.
    if sum { rv_vector_width = 0; }
    risc_vec_mem(data, ptr, 4, true);
    if counting && !arm_machine() {
        rv_vop(24, 0, 0, data, needle); // vmseq.vv v0,data,needle
        rv_vop(16, 2, work, 0, 16);    // vcpop.m work,v0
        risc_binary(acc, Add, acc, work, false);
    } else if sum {
        if counting {
            risc_word(0x6e208c00 | needle << 16 | data << 5 | data); // cmeq
            risc_word(0x6e20b800 | data << 5 | data);                // neg
        }
        if arm_machine() { risc_word(0x6e303800 | data << 5 | packed); }
        else {
            rv_vop(23, 4, packed, 0, 0);
            rv_vop(48, 0, packed, data, packed); // vwredsumu.vs
        }
        // A sum of sixteen bytes fits in a signed 16-bit lane.
        risc_vec_extract(work, packed, 2, 0, true);
        risc_binary(acc, Add, acc, work, false);
    } else { risc_vec_binary(packed, packed, data, byte_reduction_vector(node.a), RawVector); }
    risc_step(ptr, 16, true);
    risc_step(count, -16, false);
    risc_jump_to(vectors);
    risc_patch_jump(tail, native_text.len);
    rv_vector_width = 0;
    if !sum {
        risc_vec_extract(acc, packed, 8, 0, false);
        risc_vec_extract(work, packed, 8, 1, false);
        risc_binary(acc, node.a, acc, work, true);
        for shift in [32, 16, 8] {
            risc_shift(work, acc, shift, false, true);
            risc_binary(acc, node.a, acc, work, true);
        }
    }
    let done = risc_cond_jump(Equal, count, risc_zero());
    let scalar = native_text.len;
    risc_mem(work, ptr, 4, 1, true);
    if counting {
        let literal = risc_address_reg();
        risc_const(literal, node.a - ByteCountBase);
        risc_compare(work, Equal, work, literal, false, false);
    }
    risc_binary(acc, if sum { Add } else { node.a }, acc, work, false);
    risc_step(ptr, 1, true);
    risc_step(count, -1, false);
    risc_patch_jump(risc_cond_jump(NotEqual, count, risc_zero()), scalar);
    risc_patch_jump(done, native_text.len);
    risc_write(result, acc);
}
