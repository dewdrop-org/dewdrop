import os;
import bytes;
import x86_encoder;
import riscv_encoder;
import aarch64_encoder;
import wasm_encoder;

fn expect_encoding(ok: bool, context: const u8[:]) {
    if !ok {
        print("encoder check failed: ", context);
        exit(1);
    }
}

fn save(directory: const u8[:], name: const u8[:], data: const u8[:]) {
    var path: u8[>..] = [];
    path.append(directory);
    path.push('/');
    path.append(name);
    expect_encoding(write_file(path, data), path);
}

fn test_x86(directory: const u8[:]) {
    var output: u8[>..] = [];
    expect_encoding(x86::mov_register(output, 12, 9, true), "movq");
    expect_encoding(x86::mov_imm(output, 15, 0x1122334455667788, true), "movabs");
    expect_encoding(x86::mov_imm(output, 10, 0xffffffff), "movl");
    expect_encoding(x86::memory(output, 4, 12, 8, 1, true), "movb spl + SIB");
    expect_encoding(x86::memory(output, 8, 13, 0, 2, false), "movzwl r13");
    expect_encoding(x86::memory(output, 9, 4, -129, 8, false), "movq negative disp32");
    expect_encoding(x86::extend_byte(output, 10, 4), "movzbl spl");
    expect_encoding(x86::setcc(output, 5, 6), "setne sil");
    expect_encoding(x86::alu(output, x86::IntegerOp.Multiply, 15, 8, true), "imulq");
    expect_encoding(x86::alu(output, x86::IntegerOp.Xor, 9, 12), "xorl");
    expect_encoding(x86::shift_cl(output, x86::ShiftOp.ArithmeticRight, 14, true), "sarq");
    expect_encoding(x86::stack_register(output, 12, false), "pushq");
    expect_encoding(x86::stack_register(output, 12, true), "popq");
    expect_encoding(x86::adjust_rsp(output, 256, true), "subq stack");
    expect_encoding(x86::adjust_rsp(output, 256, false), "addq stack");
    x86::xmm_bits(output, 9, 11, false, true);
    x86::xmm_bits(output, 10, 8, true, false);
    x86::float_binary(output, 0x58, false);
    x86::float_binary(output, 0x5e, true);
    x86::float_compare(output, false);
    x86::float_compare(output, true);
    x86::divide_accumulator(output, true, true);
    x86::divide_accumulator(output, false, false);
    x86::negate(output, true);
    x86::shift_imm(output, 9, 32, true, true);
    let branch = output.len;
    expect_encoding(x86::jump_rel32(output, 0, 5), "jne");
    expect_encoding(x86::patch_rel32(output, branch + 2, branch + 4096), "patch jne");
    expect_encoding(x86::call_rel32(output, -4101), "callq");
    expect_encoding(x86::jump_rel32(output, -261), "jmp");
    x86::ud2(output);
    x86::nop(output);
    x86::ret(output);
    expect_encoding(x86::vector_memory(output, 11, 12, -129, false), "movdqu load with REX and SIB");
    expect_encoding(x86::vector_memory(output, 9, 13, 0, true), "movdqu store at r13");
    expect_encoding(x86::vector_memory(output, 0, 4, 0, true), "movdqu stack");
    x86::packed(output, 0xfe, 10, 9);
    x86::packed(output, 0xf6, 0, 1);
    x86::vector_shuffle(output, 9, 11, 0x4e);
    x86::arith_imm8(output, 5, 9, 16, true);
    let finished = output.len;
    expect_encoding(!x86::mov_register(output, 16, 0), "reject register 16");
    expect_encoding(!x86::mov_imm(output, 0, 4294967296), "reject imm32 overflow");
    expect_encoding(!x86::memory(output, 0, 1, -2147483649, 4, false), "reject disp32 overflow");
    expect_encoding(!x86::vector_memory(output, 16, 4, 0, true), "reject vector register 16");
    expect_encoding(!x86::vector_memory(output, 0, 4, -2147483649, false), "reject vector disp32 overflow");
    expect_encoding(!x86::jump_rel32(output, 0, 16), "reject invalid condition");
    expect_encoding(!x86::patch_rel32(output, branch + 2, 1 << 40), "reject overflowing fixup");
    expect_encoding(!x86::patch_rel32(output, output.len - 3, 0), "reject truncated fixup");
    expect_encoding(output.len == finished, "x86 failed encodings preserved output");
    save(directory, "x86.bin", output);
}

fn test_riscv(directory: const u8[:]) {
    var output: u8[>..] = [];
    expect_encoding(riscv::alu_imm(output, riscv::ImmediateOp.Add, 5, 6, -2048), "addi");
    expect_encoding(riscv::alu_imm(output, riscv::ImmediateOp.Add, 31, 0, 2047, true), "addiw");
    expect_encoding(riscv::alu_imm(output, riscv::ImmediateOp.Xor, 23, 3, -1), "xori");
    expect_encoding(riscv::alu(output, riscv::IntegerOp.Subtract, 14, 15, 16), "sub");
    expect_encoding(riscv::alu(output, riscv::IntegerOp.LessUnsigned, 5, 6, 7), "sltu");
    expect_encoding(riscv::alu(output, riscv::IntegerOp.ShiftArithmetic, 24, 25, 26, true), "sraw");
    expect_encoding(riscv::alu(output, riscv::IntegerOp.MultiplyHighSignedUnsigned, 29, 30, 31), "mulhsu");
    expect_encoding(riscv::alu(output, riscv::IntegerOp.DivideUnsigned, 18, 19, 20, true), "divuw");
    expect_encoding(riscv::alu(output, riscv::IntegerOp.RemainderUnsigned, 6, 7, 8), "remu");
    expect_encoding(riscv::shift_imm(output, riscv::ShiftOp.ArithmeticRight, 9, 10, 63), "srai");
    expect_encoding(riscv::shift_imm(output, riscv::ShiftOp.Left, 11, 12, 31, true), "slliw");
    expect_encoding(riscv::load(output, 13, 14, -2048, 4, true), "lwu");
    expect_encoding(riscv::load(output, 15, 16, 2047, 8), "ld");
    expect_encoding(riscv::store(output, 18, 19, -2048, 2), "sh");
    expect_encoding(riscv::store(output, 20, 21, 2047, 8), "sd");
    expect_encoding(riscv::branch(output, riscv::BranchOp.Equal, 5, 6, 4094), "beq");
    expect_encoding(riscv::branch(output, riscv::BranchOp.LessUnsigned, 8, 9, -4096), "bltu");
    expect_encoding(riscv::jal(output, 1, 1048574), "jal forward");
    expect_encoding(riscv::jal(output, 0, -1048576), "jal backward");
    expect_encoding(riscv::jalr(output, 2, 3, 127), "jalr");
    expect_encoding(riscv::upper(output, 4, 0xfffff, false), "lui");
    expect_encoding(riscv::upper(output, 7, 0x12345, true), "auipc");
    expect_encoding(riscv::fence(output, 3, 2), "fence");
    riscv::ecall(output);
    riscv::ebreak(output);
    let finished = output.len;
    expect_encoding(!riscv::load(output, 32, 0, 0, 8), "reject x32");
    expect_encoding(!riscv::store(output, 0, 0, 2048, 4), "reject imm12 overflow");
    expect_encoding(!riscv::branch(output, riscv::BranchOp.Equal, 0, 0, 3), "reject odd branch");
    expect_encoding(!riscv::jal(output, 0, 1048576), "reject jal overflow");
    expect_encoding(!riscv::shift_imm(output, riscv::ShiftOp.Left, 0, 0, 32, true), "reject word shift overflow");
    expect_encoding(!riscv::alu(output, riscv::IntegerOp.MultiplyHigh, 0, 0, 0, true), "reject absent word op");
    expect_encoding(output.len == finished, "RISC-V failed encodings preserved output");
    save(directory, "riscv.bin", output);
}

fn test_aarch64(directory: const u8[:]) {
    var output: u8[>..] = [];
    expect_encoding(aarch64::add_imm(output, 31, 31, 4095, true, false, false, true), "add sp");
    expect_encoding(aarch64::add_imm(output, 31, 2, 4095, false, true, true), "subs");
    expect_encoding(aarch64::add_reg(output, 27, 28, 29, true, false, false, aarch64::Shift.LogicalRight, 63), "add shifted");
    expect_encoding(aarch64::add_reg(output, 13, 14, 15, false, true, false, aarch64::Shift.ArithmeticRight, 31), "sub shifted");
    expect_encoding(aarch64::logical(output, aarch64::LogicalOp.Xor, 17, 18, 19, true, aarch64::Shift.RotateRight, 63), "eor");
    expect_encoding(aarch64::multiply(output, 28, 29, 30, false), "mul");
    expect_encoding(aarch64::move_wide(output, aarch64::WideMove.Zero, 5, 0xbeef, 48, true), "movz");
    expect_encoding(aarch64::move_wide(output, aarch64::WideMove.Keep, 6, 0xfedc, 16, false), "movk");
    expect_encoding(aarch64::move_wide(output, aarch64::WideMove.Invert, 7, 0xabcd, 32, true), "movn");
    expect_encoding(aarch64::memory(output, 8, 31, 4095, 1, false), "strb");
    expect_encoding(aarch64::memory(output, 9, 10, 32760, 8, true), "ldr");
    expect_encoding(aarch64::memory(output, 11, 12, -256, 2, false, true), "sturh");
    expect_encoding(aarch64::memory(output, 13, 14, 255, 4, true, true), "ldur");
    expect_encoding(aarch64::pair(output, 29, 30, 31, -16, true, false, aarch64::PairMode.PreIndex), "stp");
    expect_encoding(aarch64::pair(output, 29, 30, 31, 16, true, true, aarch64::PairMode.PostIndex), "ldp");
    expect_encoding(aarch64::pair(output, 3, 4, 5, 252, false, true, aarch64::PairMode.Offset), "ldp word");
    expect_encoding(aarch64::branch(output, -134217728), "b");
    expect_encoding(aarch64::branch(output, 134217724, true), "bl");
    expect_encoding(aarch64::branch_cond(output, -1048576, 1), "b.ne");
    expect_encoding(aarch64::branch_zero(output, 30, 1048572, true), "cbz");
    expect_encoding(aarch64::branch_zero(output, 4, -1048576, false, true), "cbnz");
    expect_encoding(aarch64::branch_reg(output, aarch64::Indirect.Jump, 20), "br");
    expect_encoding(aarch64::branch_reg(output, aarch64::Indirect.Call, 21), "blr");
    expect_encoding(aarch64::branch_reg(output, aarch64::Indirect.Return, 30), "ret");
    expect_encoding(aarch64::breakpoint(output, 65535), "brk");
    aarch64::nop(output);
    let finished = output.len;
    expect_encoding(!aarch64::memory(output, 0, 0, 1, 8, true), "reject unaligned scaled memory operand");
    expect_encoding(!aarch64::pair(output, 1, 2, 1, -16, true, true, aarch64::PairMode.PreIndex), "reject overlap with writeback");
    expect_encoding(!aarch64::branch(output, 134217728), "reject overflowing branch");
    expect_encoding(!aarch64::branch_cond(output, 2, 1), "reject unaligned conditional branch");
    expect_encoding(!aarch64::move_wide(output, aarch64::WideMove.Keep, 0, 0, 32, false), "reject word lane above 16");
    expect_encoding(output.len == finished, "AArch64 failed encodings preserved output");
    save(directory, "aarch64.bin", output);
}

fn test_wasm(directory: const u8[:]) {
    var module = wasm_encode::Module {};
    var output: u8[>..] = [];
    var types: u8[>..] = [1];
    var functions: u8[>..] = [1];
    var memories: u8[>..] = [1];
    var exports: u8[>..] = [2];
    var code: u8[>..] = [1];
    var data_segments: u8[>..] = [1];
    var expression: u8[>..] = [0]; // empty local groups
    var custom: u8[>..] = [];
    expect_encoding(!wasm_encode::section(module, output, wasm_encode::Type, [0]), "require Wasm header");
    expect_encoding(output.len == 0, "pre-header failure preserved output");
    expect_encoding(wasm_encode::start(module, output), "Wasm header");
    expect_encoding(!wasm_encode::start(module, output), "reject duplicate header");
    expect_encoding(!wasm_encode::function_type(types, [0x63, 0x70], []), "reject noncompact value type");
    expect_encoding(wasm_encode::function_type(types, [], [0x7f]), "function type");
    expect_encoding(wasm_encode::function_definition(functions, 0), "function type index");
    expect_encoding(wasm_encode::memory32(memories, 1, 2), "memory limits");
    expect_encoding(!wasm_encode::memory32(memories, 1, -1, true), "reject unbounded shared memory");
    expect_encoding(wasm_encode::export_entry(exports, "answer", 0, 0), "answer export");
    expect_encoding(wasm_encode::export_entry(exports, "memory", 2, 0), "memory export");
    expect_encoding(!wasm_encode::export_entry(exports, "bad", 0, -1), "reject negative index");
    expect_encoding(wasm_encode::i32_const(expression, 0xffffffff), "i32.const wrapped bit pattern");
    expect_encoding(wasm_encode::i32_const(expression, 43), "i32.const positive");
    expression.append([0x6a, 0x0b]); // i32.add, end
    expect_encoding(!wasm_encode::body(code, [0, 0x00]), "reject body without end");
    expect_encoding(wasm_encode::body(code, expression), "code body");
    wasm_encode::name(custom, "dewdrop");
    custom.append([0xfe, 0xcd]);
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Type, types), "type section");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Function, functions), "function section");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Custom, custom), "custom section");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Memory, memories), "memory section");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Export, exports), "export section");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::DataCount, [1]), "data count section");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Code, code), "code follows data count");
    expect_encoding(wasm_encode::data_segment32(data_segments, "dewdrop", 0, 127), "active data segment");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Data, data_segments), "data section");
    let finished = output.len;
    expect_encoding(!wasm_encode::section(module, output, wasm_encode::Type, types), "reject out of order section");
    expect_encoding(!wasm_encode::section(module, output, wasm_encode::Code, code), "reject duplicate section");
    expect_encoding(output.len == finished, "Wasm failed sections preserved output");
    save(directory, "encoder.wasm", output);
}

fn test_wasm_immediates(directory: const u8[:]) {
    var output: u8[>..] = [];
    wasm_encode::i64_const(output, -9223372036854775807 - 1);
    wasm_encode::f32_const_bits(output, 0x3fc00000);
    wasm_encode::f64_const_bits(output, (1 as u64) << 63);
    output.push(0xd0);
    expect_encoding(wasm_encode::heap_type(output, -19), "abstract eq heap type");
    output.push(0x29);
    expect_encoding(wasm_encode::memarg64(output, 1, 0x100000000, 3), "64-bit multi-memory operand");
    output.append([0xfd, 12]);
    expect_encoding(wasm_encode::simd_bytes(output, [0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0, 3, 0, 0, 0]), "v128 literal");
    output.append([0xfd, 13]);
    expect_encoding(wasm_encode::shuffle_lanes(output, [31, 15, 30, 14, 29, 13, 28, 12, 27, 11, 26, 10, 25, 9, 24, 8]), "shuffle bytes");
    let finished = output.len;
    expect_encoding(!wasm_encode::heap_type(output, 4294967296), "reject signed-33 overflow");
    expect_encoding(!wasm_encode::memarg64(output, -1, 0, 3), "reject negative memory index");
    expect_encoding(!wasm_encode::shuffle_lanes(output, [32; 16]), "reject lane 32");
    expect_encoding(output.len == finished, "failed immediates preserve output");
    save(directory, "wasm-immediates.bin", output);
}

fn test_wasm_section_order(directory: const u8[:]) {
    var module = wasm_encode::Module {};
    var output: u8[>..] = [];
    var payload: u8[>..] = [];
    expect_encoding(wasm_encode::start(module, output), "all-sections header");
    wasm_encode::name(payload, "pre");
    payload.append([0xfe, 0xcd]);
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Custom, payload), "leading custom section");
    payload = [2];
    expect_encoding(wasm_encode::function_type(payload, [0x7f], [0x7e]), "i32 to i64 function type");
    expect_encoding(wasm_encode::function_type(payload, [], []), "empty function type");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Type, payload), "all-sections types");
    payload = [1];
    expect_encoding(wasm_encode::function_import(payload, "env", "log", 1), "import function");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Import, payload), "import section");
    payload = [1];
    expect_encoding(wasm_encode::function_definition(payload, 1), "define start function");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Function, payload), "all-sections functions");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Table, [1, 0x70, 0, 1]), "table section");
    payload = [1];
    expect_encoding(wasm_encode::memory32(payload, 1, 2), "all-sections memory limits");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Memory, payload), "all-sections memory");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Tag, [1, 0, 1]), "tag section");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Global, [1, 0x7f, 0, 0x41, 0x7f, 0x0b]), "global section");
    payload = [1];
    expect_encoding(wasm_encode::export_entry(payload, "boot", 0, 1), "export start function");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Export, payload), "all-sections exports");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Start, [1]), "start section");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Element, [1, 0, 0x41, 0, 0x0b, 1, 1]), "element section");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::DataCount, [1]), "all-sections data count");
    var expression: u8[>..] = [0];
    expect_encoding(wasm_encode::i32_const(expression, 0), "memory.init destination");
    expect_encoding(wasm_encode::i32_const(expression, 0), "memory.init source");
    expect_encoding(wasm_encode::i32_const(expression, 1), "memory.init size");
    expression.append([0xfc, 8, 0, 0, 0xfc, 9, 0, 0x0b]); // memory.init, data.drop, end
    payload = [1];
    expect_encoding(wasm_encode::body(payload, expression), "start body");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Code, payload), "all-sections code");
    payload = [1];
    expect_encoding(wasm_encode::data_segment32(payload, "abc"), "passive data segment");
    expect_encoding(wasm_encode::section(module, output, wasm_encode::Data, payload), "all-sections data");
    for size in [127, 128, 16383, 16384] {
        payload = [];
        wasm_encode::name(payload, "post");
        for _ in size - payload.len { payload.push(0x61); }
        expect_encoding(wasm_encode::section(module, output, wasm_encode::Custom, payload), "trailing custom section");
    }
    save(directory, "wasm-sections.wasm", output);
}

fn main() {
    if arg_count() != 2 { exit(2); }
    var directory: u8[>..] = [];
    arg(1, directory);
    test_x86(directory);
    test_riscv(directory);
    test_aarch64(directory);
    test_wasm(directory);
    test_wasm_immediates(directory);
    test_wasm_section_order(directory);
}
