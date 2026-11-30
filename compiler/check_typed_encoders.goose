import os;
import x86_encoder;
import aarch64_encoder;
import riscv_encoder;

fn x86_case<A>(output: A&, op: i64, args: i64[8]) -> bool {
    let a = args[0];
    let b = args[1];
    let c = args[2];
    let d = args[3];
    let e = args[4];
    let f = args[5];
    if op == 0 { return x86::mov_register(output, a, b, c != 0); }
    if op == 1 { return x86::mov_imm(output, a, b, c != 0); }
    if op == 2 {
        let operations = [x86::IntegerOp.Add, x86::IntegerOp.Subtract, x86::IntegerOp.Multiply,
                          x86::IntegerOp.And, x86::IntegerOp.Or, x86::IntegerOp.Xor,
                          x86::IntegerOp.Compare, x86::IntegerOp.Test];
        return x86::alu(output, operations[a], b, c, d != 0);
    }
    if op == 3 {
        let shifts = [x86::ShiftOp.Left, x86::ShiftOp.LogicalRight, x86::ShiftOp.ArithmeticRight];
        return x86::shift_cl(output, shifts[a], b, c != 0);
    }
    if op == 4 { return x86::setcc(output, a, b); }
    if op == 5 { return x86::extend_byte(output, a, b); }
    if op == 6 { return x86::memory(output, a, b, c, d, e != 0, f != 0); }
    if op == 7 { return x86::stack_register(output, a, b != 0); }
    if op == 8 { return x86::adjust_rsp(output, a, b != 0); }
    if op == 9 { return x86::call_rel32(output, a); }
    if op == 10 { return x86::jump_rel32(output, a, b); }
    return false;
}

fn arm_case<A>(output: A&, op: i64, args: i64[8]) -> bool {
    let a = args[0];
    let b = args[1];
    let c = args[2];
    let d = args[3];
    let e = args[4];
    let f = args[5];
    let g = args[6];
    let h = args[7];
    let shifts = [aarch64::Shift.Left, aarch64::Shift.LogicalRight,
                  aarch64::Shift.ArithmeticRight, aarch64::Shift.RotateRight];
    if op == 0 { return aarch64::add_imm(output, a, b, c, d != 0, e != 0, f != 0, g != 0); }
    if op == 1 { return aarch64::add_reg(output, a, b, c, d != 0, e != 0, f != 0, shifts[g], h); }
    if op == 2 {
        let operations = [aarch64::LogicalOp.And, aarch64::LogicalOp.Or,
                          aarch64::LogicalOp.Xor, aarch64::LogicalOp.AndFlags];
        return aarch64::logical(output, operations[a], b, c, d, e != 0, shifts[f], g);
    }
    if op == 3 { return aarch64::multiply(output, a, b, c, d != 0); }
    if op == 4 {
        let operations = [aarch64::WideMove.Zero, aarch64::WideMove.Keep, aarch64::WideMove.Invert];
        return aarch64::move_wide(output, operations[a], b, c, d, e != 0);
    }
    if op == 5 { return aarch64::memory(output, a, b, c, d, e != 0, f != 0); }
    if op == 6 {
        let modes = [aarch64::PairMode.Offset, aarch64::PairMode.PreIndex, aarch64::PairMode.PostIndex];
        return aarch64::pair(output, a, b, c, d, e != 0, f != 0, modes[g]);
    }
    if op == 7 { return aarch64::branch(output, a, b != 0); }
    if op == 8 { return aarch64::branch_cond(output, a, b); }
    if op == 9 { return aarch64::branch_zero(output, a, b, c != 0, d != 0); }
    if op == 10 {
        let operations = [aarch64::Indirect.Jump, aarch64::Indirect.Call, aarch64::Indirect.Return];
        return aarch64::branch_reg(output, operations[a], b);
    }
    if op == 11 { return aarch64::breakpoint(output, a); }
    if op == 12 {
        let operations = [aarch64::VectorIntegerOp.Add, aarch64::VectorIntegerOp.Subtract,
                          aarch64::VectorIntegerOp.Multiply];
        return aarch64::vector_integer(output, operations[a], b, c, d, e);
    }
    if op == 13 {
        let operations = [aarch64::VectorBitwiseOp.And, aarch64::VectorBitwiseOp.Or,
                          aarch64::VectorBitwiseOp.Xor];
        return aarch64::vector_bitwise(output, operations[a], b, c, d);
    }
    if op == 14 {
        let operations = [aarch64::VectorFloatOp.Add, aarch64::VectorFloatOp.Subtract,
                          aarch64::VectorFloatOp.Multiply, aarch64::VectorFloatOp.Divide];
        return aarch64::vector_float(output, operations[a], b, c, d, e);
    }
    return false;
}

fn rv_case<A>(output: A&, op: i64, args: i64[8]) -> bool {
    let a = args[0];
    let b = args[1];
    let c = args[2];
    let d = args[3];
    let e = args[4];
    if op == 0 {
        let operations = [riscv::IntegerOp.Add, riscv::IntegerOp.Subtract, riscv::IntegerOp.ShiftLeft,
                          riscv::IntegerOp.Less, riscv::IntegerOp.LessUnsigned, riscv::IntegerOp.Xor,
                          riscv::IntegerOp.ShiftRight, riscv::IntegerOp.ShiftArithmetic,
                          riscv::IntegerOp.Or, riscv::IntegerOp.And, riscv::IntegerOp.Multiply,
                          riscv::IntegerOp.MultiplyHigh, riscv::IntegerOp.MultiplyHighSignedUnsigned,
                          riscv::IntegerOp.MultiplyHighUnsigned, riscv::IntegerOp.Divide,
                          riscv::IntegerOp.DivideUnsigned, riscv::IntegerOp.Remainder,
                          riscv::IntegerOp.RemainderUnsigned];
        return riscv::alu(output, operations[a], b, c, d, e != 0);
    }
    if op == 1 {
        let operations = [riscv::ImmediateOp.Add, riscv::ImmediateOp.Less, riscv::ImmediateOp.LessUnsigned,
                          riscv::ImmediateOp.Xor, riscv::ImmediateOp.Or, riscv::ImmediateOp.And];
        return riscv::alu_imm(output, operations[a], b, c, d, e != 0);
    }
    if op == 2 {
        let shifts = [riscv::ShiftOp.Left, riscv::ShiftOp.LogicalRight, riscv::ShiftOp.ArithmeticRight];
        return riscv::shift_imm(output, shifts[a], b, c, d, e != 0);
    }
    if op == 3 { return riscv::load(output, a, b, c, d, e != 0); }
    if op == 4 { return riscv::store(output, a, b, c, d); }
    if op == 5 {
        let branches = [riscv::BranchOp.Equal, riscv::BranchOp.NotEqual, riscv::BranchOp.Less,
                        riscv::BranchOp.GreaterEqual, riscv::BranchOp.LessUnsigned,
                        riscv::BranchOp.GreaterEqualUnsigned];
        return riscv::branch(output, branches[a], b, c, d);
    }
    if op == 6 { return riscv::jal(output, a, b); }
    if op == 7 { return riscv::jalr(output, a, b, c); }
    if op == 8 { return riscv::upper(output, a, b, c != 0); }
    if op == 9 { return riscv::fence(output, a, b); }
    if op == 10 { return riscv::vector_shape(output, a); }
    if op == 11 {
        let operations = [riscv::VectorIntegerOp.Add, riscv::VectorIntegerOp.Subtract,
                          riscv::VectorIntegerOp.Multiply];
        return riscv::vector_integer(output, operations[a], b, c, d);
    }
    if op == 12 {
        let operations = [riscv::VectorBitwiseOp.And, riscv::VectorBitwiseOp.Or,
                          riscv::VectorBitwiseOp.Xor];
        return riscv::vector_bitwise(output, operations[a], b, c, d);
    }
    if op == 13 {
        let operations = [riscv::VectorFloatOp.Add, riscv::VectorFloatOp.Subtract,
                          riscv::VectorFloatOp.Multiply, riscv::VectorFloatOp.Divide];
        return riscv::vector_float(output, operations[a], b, c, d);
    }
    return false;
}

fn main() {
    if arg_count() != 4 { exit(2); }
    var arch: u8[>..] = [];
    var path: u8[>..] = [];
    var destination: u8[>..] = [];
    var input: u8[>..] = [];
    var output: u8[>..] = [];
    arg(1, arch);
    arg(2, path);
    arg(3, destination);
    if !read_file(path, input) || input.len % 66 != 0 { exit(2); }
    for index in input.len / 66 {
        let start = index * 66;
        let op = input[start] as i64;
        let expected = input[start + 1] != 0;
        var args = [0; 8];
        for arg in 8 {
            var value: u64 = 0;
            for offset in 8 {
                value |= (input[start + 2 + arg * 8 + offset] as u64) << (offset * 8);
            }
            args[arg] = value as! i64;
        }
        let before = output.len;
        let ok = if arch == "x86" { x86_case(output, op, args) }
                 else if arch == "aarch64" { arm_case(output, op, args) }
                 else if arch == "riscv" { rv_case(output, op, args) }
                 else { false };
        if ok != expected || (!ok && before != output.len) {
            print(arch, " typed case ", index, " (API ", op, ") behaved unexpectedly");
            exit(1);
        }
    }
    if !write_file(destination, output) { exit(2); }
}
