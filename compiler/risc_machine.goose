// Machine selection shared by the two fixed-width native targets.
struct RvBranch {
    start: i64, target: i64 = -1, conditional: bool = false,
    predicate: riscv::BranchOp = riscv::BranchOp.Equal, left: i64 = 0, right: i64 = 0,
    size: i64 = 8, removed: i64 = 0
}
var rv_branches: RvBranch[>..<] = [];
var rv_branch_lookup = dictionary<i64, i64> {};

fn arm_machine() -> bool { return native_arch == NativeAArch64; }
fn risc_sp() -> i64 { return if arm_machine() { 31 } else { 2 }; }
fn risc_link() -> i64 { return if arm_machine() { 30 } else { 1 }; }
fn risc_arg(index: i64) -> i64 { return if arm_machine() { index } else { 10 + index }; }
fn risc_fp_arg(index: i64) -> i64 { return if arm_machine() { index } else { 10 + index }; }
fn risc_vec_arg(index: i64) -> i64 { return if arm_machine() { index } else { 8 + index }; }
fn risc_work(index: i64) -> i64 {
    return if arm_machine() { 9 + index } else { [5, 6, 7, 28][index] };
}
fn risc_address_reg() -> i64 { return if arm_machine() { 17 } else { 29 }; }
fn risc_word(word: i64) { little(native_text, word, 4); }

fn risc_move(dst: i64, src: i64, wide: bool = true) {
    if dst == src { return; }
    if arm_machine() { invariant(aarch64::logical(native_text, aarch64::LogicalOp.Or, dst, 31, src, wide)); }
    else { invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, dst, src, 0)); }
}

fn rv_sign32(dst: i64, src: i64) {
    invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, dst, src, 0, true));
}

fn risc_const(dst: i64, raw: u64, wide: bool = false) {
    if arm_machine() {
        let count = if wide { 4 } else { 2 };
        var first = true;
        for part in count {
            let word = (raw >> (16 * part)) & 65535;
            if word == 0 && (part != count - 1 || !first) { continue; }
            invariant(aarch64::move_wide(native_text, if first { aarch64::WideMove.Zero }
                      else { aarch64::WideMove.Keep }, dst, word as i64, part * 16, wide));
            first = false;
        }
        return;
    }
    var value = if wide { raw as! i64 } else { raw as! i32 as i64 };
    var digits: i64[..6] = [];
    while !fits_signed(value, 32) {
        let bits = value & 4095;
        digits.push(if bits >= 2048 { bits - 4096 } else { bits });
        value = (value >> 12) + (if bits >= 2048 { 1 } else { 0 });
    }
    if fits_signed(value, 12) {
        invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, dst, 0, value));
    } else {
        let hi = (value + 2048) >> 12;
        invariant(riscv::upper(native_text, dst, hi & 0xfffff, false));
        let lo = value - (hi << 12);
        if lo != 0 { invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, dst, dst, lo, true)); }
    }
    while digits.len > 0 {
        let lo = digits[digits.len - 1];
        digits.pop();
        invariant(riscv::shift_imm(native_text, riscv::ShiftOp.Left, dst, dst, 12));
        if lo != 0 { invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, dst, dst, lo)); }
    }
}

fn risc_adjust_stack(amount: i64) {
    if amount == 0 { return; }
    let reg = risc_sp();
    if arm_machine() {
        let magnitude = if amount < 0 { -amount } else { amount };
        let high = magnitude >> 12;
        let low = magnitude & 4095;
        // Immediate SP adjustments retain 16-byte alignment.
        var remaining = high;
        while remaining > 0 {
            let part = min(remaining, 4095);
            invariant(aarch64::add_imm(native_text, reg, reg, part, true, amount < 0, false, true));
            remaining -= part;
        }
        if low != 0 { invariant(aarch64::add_imm(native_text, reg, reg, low, true, amount < 0)); }
    } else if fits_signed(amount, 12) {
        invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, reg, reg, amount));
    } else {
        let work = risc_address_reg();
        risc_const(work, amount as! u64, true);
        invariant(riscv::alu(native_text, riscv::IntegerOp.Add, reg, reg, work));
    }
}

fn risc_address(dst: i64, base: i64, offset: i64) {
    if arm_machine() && offset >= 0 && offset <= 4095 {
        invariant(aarch64::add_imm(native_text, dst, base, offset, true));
    } else if !arm_machine() && fits_signed(offset, 12) {
        invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, dst, base, offset));
    } else {
        invariant(dst != base);
        risc_const(dst, offset as! u64, true);
        if arm_machine() {
            // ADD (extended register) accepts SP as its first operand.
            risc_word(0x8b206000 | (dst << 16) | (base << 5) | dst);
        } else { invariant(riscv::alu(native_text, riscv::IntegerOp.Add, dst, base, dst)); }
    }
}

fn risc_mem(reg: i64, base: i64, offset: i64, width: i64, load: bool) {
    if arm_machine() {
        if offset >= 0 && offset % width == 0 && offset / width < 4096 {
            invariant(aarch64::memory(native_text, reg, base, offset, width, load));
        } else if fits_signed(offset, 9) {
            invariant(aarch64::memory(native_text, reg, base, offset, width, load, true));
        } else {
            let address = risc_address_reg();
            risc_address(address, base, offset);
            invariant(aarch64::memory(native_text, reg, address, 0, width, load));
        }
    } else {
        var address = base;
        var disp = offset;
        if !fits_signed(offset, 12) { address = risc_address_reg(); risc_address(address, base, offset); disp = 0; }
        if load { invariant(riscv::load(native_text, reg, address, disp, width, width < 4)); }
        else { invariant(riscv::store(native_text, reg, address, disp, width)); }
    }
}

fn arm_condition(op: i64, signed: bool) -> i64 {
    return match op {
        Equal => 0, NotEqual => 1, Less => if signed { 11 } else { 3 },
        LessEqual => if signed { 13 } else { 9 }, Greater => if signed { 12 } else { 8 },
        _ => if signed { 10 } else { 2 }
    };
}

fn arm_set(dst: i64, condition: i64) {
    risc_word(0x1a9f07e0 | ((condition ^ 1) << 12) | dst);
}

fn risc_jump_placeholder() -> i64 {
    let site = native_text.len;
    if arm_machine() { invariant(aarch64::branch(native_text, 0)); }
    else {
        rv_branch_lookup.insert(site, rv_branches.len);
        rv_branches.push(RvBranch { start: site });
        let scratch = risc_address_reg();
        invariant(riscv::upper(native_text, scratch, 0, true));
        invariant(riscv::jalr(native_text, 0, scratch, 0));
    }
    return site;
}

fn risc_patch_pair(at: i64, target: i64, rd: i64, jump: bool) {
    let delta = target - at;
    let upper = (delta + 2048) >> 12;
    let lower = delta - (upper << 12);
    invariant(fits_signed(upper, 20) && fits_signed(lower, 12));
    patch32(native_text, at, ((upper & 0xfffff) << 12) | rd << 7 | 0x17);
    let tail = ((lower & 4095) << 20) | rd << 15;
    patch32(native_text, at + 4, tail | (if jump { 0x67 } else { rd << 7 | 0x13 }));
}

fn risc_patch_jump(site: i64, target: i64) {
    let delta = target - site;
    if arm_machine() {
        invariant(delta & 3 == 0 && fits_signed(delta >> 2, 26));
        patch32(native_text, site, 0x14000000 | ((delta >> 2) & 0x3ffffff));
    } else {
        let branch = rv_branch_lookup.get(site);
        if branch { rv_branches[branch].target = target; }
        else { invariant(false); }
    }
}

fn risc_jump_to(target: i64) { risc_patch_jump(risc_jump_placeholder(), target); }

fn risc_cond_jump(op: i64, left: i64, right: i64, wide: bool = false, signed: bool = false) -> i64 {
    if arm_machine() {
        invariant(aarch64::add_reg(native_text, 31, left, right, wide, true, true));
        invariant(aarch64::branch_cond(native_text, 8, arm_condition(op, signed) ^ 1));
    } else {
        let swap = op == LessEqual || op == Greater;
        let inverted = match op {
            Equal => riscv::BranchOp.NotEqual, NotEqual => riscv::BranchOp.Equal,
            Less, Greater => if signed { riscv::BranchOp.GreaterEqual } else { riscv::BranchOp.GreaterEqualUnsigned },
            _ => if signed { riscv::BranchOp.Less } else { riscv::BranchOp.LessUnsigned }
        };
        let lhs = if swap { right } else { left };
        let rhs = if swap { left } else { right };
        invariant(riscv::branch(native_text, inverted, lhs, rhs, 12));
        let site = risc_jump_placeholder();
        rv_branches[rv_branches.len - 1] = RvBranch {
            start: site - 4, conditional: true, predicate: inverted, left: lhs, right: rhs, size: 12
        };
        return site;
    }
    return risc_jump_placeholder();
}

fn rv_invert_branch(op: riscv::BranchOp) -> riscv::BranchOp {
    return match op {
        Equal => riscv::BranchOp.NotEqual, NotEqual => riscv::BranchOp.Equal,
        Less => riscv::BranchOp.GreaterEqual, GreaterEqual => riscv::BranchOp.Less,
        LessUnsigned => riscv::BranchOp.GreaterEqualUnsigned, _ => riscv::BranchOp.LessUnsigned
    };
}

fn rv_branch_extent(branch: RvBranch) -> i64 { return if branch.conditional { 12 } else { 8 }; }

fn rv_compact_position(position: i64) -> i64 {
    var lo = 0;
    var hi = rv_branches.len;
    while lo < hi {
        let middle = lo + (hi - lo) / 2;
        let branch = rv_branches[middle];
        if branch.start + rv_branch_extent(branch) <= position { lo = middle + 1; }
        else { hi = middle; }
    }
    return position - (if lo > 0 { rv_branches[lo - 1].removed } else { 0 });
}

fn rv_emit_relaxed_branch(branch: RvBranch, position: i64) {
    let target = rv_compact_position(branch.target);
    var words: u8[..12] = [];
    if branch.conditional {
        let direct = branch.size == 4;
        let op = if direct { rv_invert_branch(branch.predicate) } else { branch.predicate };
        invariant(riscv::branch(words, op, branch.left, branch.right, if direct { target - position } else { branch.size }));
    }
    var tail = branch.size - words.len;
    if tail == 4 {
        invariant(riscv::jal(words, 0, target - (position + words.len)));
        tail = 0;
    }
    for value, index in words { native_text[position + index] = value; }
    if tail != 0 {
        invariant(tail == 8);
        risc_patch_pair(position + words.len, target, risc_address_reg(), true);
    }
}

fn rv_relax_branches(start: i64, relocations: i64, literals: i64) {
    var removed = 0;
    // Compaction only decreases the distance between endpoints, so short
    // forms selected at the original positions are safe after compaction.
    for branch, index in rv_branches {
        invariant(branch.target >= start);
        let original = rv_branch_extent(branch);
        let jump = branch.start + (if branch.conditional { 4 } else { 0 });
        // Debug frames and source events already refer to emitted positions.
        let size = if native_debug_enabled() && debug_optimization() { original }
                   else if branch.conditional && fits_signed(branch.target - branch.start, 13) { 4 }
                   else if fits_signed(branch.target - jump, 21) { original - 4 }
                   else { original };
        removed += original - size;
        rv_branches[index].size = size;
        rv_branches[index].removed = removed;
    }
    var read = start;
    var out = start;
    for branch in rv_branches {
        while read < branch.start {
            native_text[out] = native_text[read];
            out++;
            read++;
        }
        rv_emit_relaxed_branch(branch, out);
        out += branch.size;
        read += rv_branch_extent(branch);
    }
    while read < native_text.len {
        native_text[out] = native_text[read];
        out++;
        read++;
    }
    native_text.resize(out);
    for index in relocations..native_relocations.len {
        native_relocations[index].offset = rv_compact_position(native_relocations[index].offset);
    }
    for index in literals..native_data_fixups.len {
        native_data_fixups[index].displacement = rv_compact_position(native_data_fixups[index].displacement);
    }
}

fn risc_compare(dst: i64, op: i64, left: i64, right: i64, wide: bool, signed: bool) {
    if arm_machine() {
        invariant(aarch64::add_reg(native_text, 31, left, right, wide, true, true));
        arm_set(dst, arm_condition(op, signed));
    } else if op == Equal || op == NotEqual {
        invariant(riscv::alu(native_text, riscv::IntegerOp.Xor, dst, left, right));
        if op == Equal { invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.LessUnsigned, dst, dst, 1)); }
        else { invariant(riscv::alu(native_text, riscv::IntegerOp.LessUnsigned, dst, 0, dst)); }
    } else {
        let swap = op == Greater || op == LessEqual;
        invariant(riscv::alu(native_text, if signed { riscv::IntegerOp.Less } else { riscv::IntegerOp.LessUnsigned },
                            dst, if swap { right } else { left }, if swap { left } else { right }));
        if op == GreaterEqual || op == LessEqual {
            invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Xor, dst, dst, 1));
        }
    }
}

fn risc_zero() -> i64 { return if arm_machine() { 31 } else { 0 }; }

fn risc_shift(dst: i64, src: i64, shift: i64, left: bool, wide: bool) {
    if arm_machine() {
        let mask = if wide { 63 } else { 31 };
        let imm_r = if left { -shift & mask } else { shift };
        let imm_s = if left { mask - shift } else { mask };
        risc_word((if wide { 0xd3400000 } else { 0x53000000 }) | imm_r << 16 | imm_s << 10 | src << 5 | dst);
    } else {
        invariant(riscv::shift_imm(native_text, if left { riscv::ShiftOp.Left } else { riscv::ShiftOp.LogicalRight },
                                  dst, src, shift, !wide));
    }
}

fn risc_binary(dst: i64, op: i64, lhs: i64, rhs: i64, wide: bool, signed: bool = false) {
    if op >= Equal && op <= GreaterEqual { risc_compare(dst, op, lhs, rhs, wide, signed); return; }
    if arm_machine() {
        if op == Add || op == Subtract {
            invariant(aarch64::add_reg(native_text, dst, lhs, rhs, wide, op == Subtract));
        } else if op == Multiply {
            invariant(aarch64::multiply(native_text, dst, lhs, rhs, wide));
        } else if op == BitAnd || op == BitOr || op == BitXor {
            let kind = if op == BitAnd { aarch64::LogicalOp.And }
                       else if op == BitOr { aarch64::LogicalOp.Or } else { aarch64::LogicalOp.Xor };
            invariant(aarch64::logical(native_text, kind, dst, lhs, rhs, wide));
        } else {
            let kind = match op {
                ShiftLeft => 0x1ac02000, ShiftRight => if signed { 0x1ac02800 } else { 0x1ac02400 },
                _ => if signed { 0x1ac00c00 } else { 0x1ac00800 }
            };
            let quotient = if op == Remainder { risc_address_reg() } else { dst };
            risc_word(aarch64::sf(wide) | kind | rhs << 16 | lhs << 5 | quotient);
            if op == Remainder {
                risc_word(aarch64::sf(wide) | 0x1b008000 | rhs << 16 | lhs << 10 | quotient << 5 | dst);
            }
        }
    } else {
        let kind = match op {
            Add => riscv::IntegerOp.Add, Subtract => riscv::IntegerOp.Subtract, Multiply => riscv::IntegerOp.Multiply,
            BitAnd => riscv::IntegerOp.And, BitOr => riscv::IntegerOp.Or, BitXor => riscv::IntegerOp.Xor,
            ShiftLeft => riscv::IntegerOp.ShiftLeft,
            ShiftRight => if signed { riscv::IntegerOp.ShiftArithmetic } else { riscv::IntegerOp.ShiftRight },
            Divide => if signed { riscv::IntegerOp.Divide } else { riscv::IntegerOp.DivideUnsigned },
            _ => if signed { riscv::IntegerOp.Remainder } else { riscv::IntegerOp.RemainderUnsigned }
        };
        invariant(riscv::alu(native_text, kind, dst, lhs, rhs, !wide && op != BitAnd && op != BitOr && op != BitXor));
    }
}

fn risc_fp_move(dst: i64, src: i64, wide: bool, into_fp: bool) {
    if arm_machine() {
        let word = if into_fp { 0x1e270000 } else { 0x1e260000 };
        risc_word(word | (if wide { 0x80400000 } else { 0 }) | src << 5 | dst);
    } else {
        let word = if into_fp { 0xf0000053 } else { 0xe0000053 };
        risc_word(word | (if wide { 0x02000000 } else { 0 }) | src << 15 | dst << 7);
    }
}

fn risc_fp_copy(dst: i64, src: i64, wide: bool) {
    if dst == src { return; }
    if arm_machine() {
        risc_word(0x1e204000 | (if wide { 0x00400000 } else { 0 }) | src << 5 | dst);
    } else {
        risc_word(0x20000053 | (if wide { 0x02000000 } else { 0 }) | src << 20 | src << 15 | dst << 7);
    }
}

fn risc_float(dst: i64, op: i64, a: i64, b: i64, wide: bool) {
    let compare = op >= Equal && op <= GreaterEqual;
    if arm_machine() {
        let size = if wide { 0x00400000 } else { 0 };
        if compare {
            risc_word(0x1e202000 | size | b << 16 | a << 5);
            let condition = match op { Equal => 0, NotEqual => 1, Less => 4, LessEqual => 9, Greater => 12, _ => 10 };
            arm_set(dst, condition);
        } else {
            let base = match op { Add => 0x1e202800, Subtract => 0x1e203800, Multiply => 0x1e200800, _ => 0x1e201800 };
            risc_word(base | size | b << 16 | a << 5 | dst);
        }
    } else {
        let size = if wide { 0x02000000 } else { 0 };
        if compare {
            let reverse = op == Greater || op == GreaterEqual;
            let ordered = op != Equal && op != NotEqual;
            var unordered_exit = -1;
            if ordered {
                // FEQ with each operand itself detects NaNs and signals only
                // for signaling NaNs. FLT/FLE would also signal for quiet NaNs.
                let first = risc_work(2);
                let second = risc_work(3);
                risc_word(0xa0002053 | size | a << 20 | a << 15 | first << 7);
                risc_word(0xa0002053 | size | b << 20 | b << 15 | second << 7);
                risc_binary(first, BitAnd, first, second, false);
                risc_const(dst, 0);
                unordered_exit = risc_cond_jump(Equal, first, risc_zero());
            }
            let predicate = if !ordered { 2 } else if op == Less || op == Greater { 1 } else { 0 };
            risc_word(0xa0000053 | size | (if reverse { a } else { b }) << 20 |
                      (if reverse { b } else { a }) << 15 | predicate << 12 | dst << 7);
            if unordered_exit >= 0 { risc_patch_jump(unordered_exit, native_text.len); }
            if op == NotEqual { invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Xor, dst, dst, 1)); }
        } else {
            let base = match op { Add => 0, Subtract => 1, Multiply => 2, _ => 3 };
            risc_word(base << 27 | size | b << 20 | a << 15 | 7 << 12 | dst << 7 | 0x53);
        }
    }
}

fn risc_symbol_address(id: i64) {
    if arm_machine() {
        native_relocations.push(Relocation { offset: native_text.len, routine: id, kind: 275 });
        risc_word(0x90000000); // adrp x0, symbol@PAGE
        native_relocations.push(Relocation { offset: native_text.len, routine: id, kind: 277 });
        risc_word(0x91000000); // add x0, x0, symbol@PAGEOFF
    } else {
        // LO12 names the local instruction carrying PCREL_HI20.
        native_relocations.push(Relocation { offset: native_text.len, routine: id, kind: 23 });
        invariant(riscv::upper(native_text, 10, 0, true));
        native_relocations.push(Relocation { offset: native_text.len, routine: id, kind: 24 });
        invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, 10, 10, 0));
    }
}

fn risc_call(id: i64) {
    invariant(retained_routines[id]);
    native_relocations.push(Relocation { offset: native_text.len, routine: id });
    if arm_machine() { invariant(aarch64::branch(native_text, 0, true)); }
    else {
        invariant(riscv::upper(native_text, 1, 0, true));
        invariant(riscv::jalr(native_text, 1, 1, 0));
    }
    rv_vector_width = 0;
}

fn risc_break() {
    if arm_machine() { invariant(aarch64::breakpoint(native_text, 0)); }
    else { riscv::ebreak(native_text); }
}

fn risc_literal(dst: i64, offset: i64) {
    native_data_fixups.push(Fixup { displacement: native_text.len, target: offset, register: dst });
    if arm_machine() {
        risc_word(0x10000000 | dst);
        let scratch = risc_address_reg();
        invariant(aarch64::move_wide(native_text, aarch64::WideMove.Zero, scratch, 0, 0, true));
        invariant(aarch64::move_wide(native_text, aarch64::WideMove.Keep, scratch, 0, 16, true));
        invariant(aarch64::add_reg(native_text, dst, dst, scratch, true));
    } else {
        invariant(riscv::upper(native_text, dst, 0, true));
        invariant(riscv::alu_imm(native_text, riscv::ImmediateOp.Add, dst, dst, 0));
    }
}

fn risc_patch_address(fixup: Fixup, target: i64) {
    let at = fixup.displacement;
    if arm_machine() {
        let delta = target - at;
        let scratch = risc_address_reg();
        invariant(fits_unsigned(delta, 32));
        patch32(native_text, at + 4, 0xd2800000 | (delta & 65535) << 5 | scratch);
        patch32(native_text, at + 8, 0xf2a00000 | (delta >> 16) << 5 | scratch);
    } else { risc_patch_pair(at, target, fixup.register, false); }
}
