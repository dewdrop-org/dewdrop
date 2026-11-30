"""Drive every typed machine-encoder family with assembler-backed operands."""

from itertools import product
import random
import struct


def x86_vectors(rng):
    q = ("rax", "rcx", "rdx", "rbx", "rsp", "rbp", "rsi", "rdi", *[f"r{n}" for n in range(8, 16)])
    d = ("eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi", *[f"r{n}d" for n in range(8, 16)])
    b = ("al", "cl", "dl", "bl", "spl", "bpl", "sil", "dil", *[f"r{n}b" for n in range(8, 16)])
    w = ("ax", "cx", "dx", "bx", "sp", "bp", "si", "di", *[f"r{n}w" for n in range(8, 16)])
    conditions = ("o", "no", "b", "ae", "e", "ne", "be", "a", "s", "ns", "p", "np", "l", "ge", "le", "g")
    for wide, dst, src in product(range(2), range(16), range(16)):
        regs, size = (q, "q") if wide else (d, "l")
        operands = f"%{regs[src]}, %{regs[dst]}"
        yield 0, (dst, src, wide), f"mov{size} {operands}"
        for op, mnemonic in enumerate(("add", "sub", "imul", "and", "or", "xor", "cmp", "test")):
            yield 2, (op, dst, src, wide), f"{mnemonic}{size} {operands}"
    for reg in range(16):
        for wide, values in [(0, (-2147483648, -1, 0, 127, 128, 0xFFFFFFFF)),
                             (1, (-(1 << 63), -1, 0, 0x100000000, (1 << 63) - 1))]:
            for immediate in values:
                if not wide or 0 <= immediate <= 0xFFFFFFFF:
                    assembly = f"movl ${immediate}, %{d[reg]}"
                elif -(1 << 31) <= immediate < 0:
                    assembly = f"movq ${immediate}, %{q[reg]}"
                else:
                    assembly = f"movabsq ${immediate}, %{q[reg]}"
                yield 1, (reg, immediate, wide), assembly
        for (wide, (regs, suffix)), (op, mnemonic) in product(
            enumerate(((d, "l"), (q, "q"))), enumerate(("shl", "shr", "sar"))
        ):
            yield 3, (op, reg, wide), f"{mnemonic}{suffix} %cl, %{regs[reg]}"
        for code, condition in enumerate(conditions):
            yield 4, (code, reg), f"set{condition} %{b[reg]}"
        for src in range(16):
            yield 5, (reg, src), f"movzbl %{b[src]}, %{d[reg]}"
        for width, (regs, suffix) in zip((1, 2, 4, 8), ((b, "b"), (w, "w"), (d, "l"), (q, "q"))):
            for displacement in (-(1 << 31), -129, -128, -1, 0, 1, 127, 128, (1 << 31) - 1):
                base = rng.randrange(16)
                address = f"{displacement}(%{q[base]})"
                yield 6, (reg, base, displacement, width, 1, 0), f"mov{suffix} %{regs[reg]}, {address}"
                load, dest = {1: ("movzbl", d), 2: ("movzwl", d), 4: ("movl", d), 8: ("movq", q)}[width]
                yield 6, (reg, base, displacement, width, 0, 0), f"{load} {address}, %{dest[reg]}"
        yield 7, (reg, 0), f"pushq %{q[reg]}"
        yield 7, (reg, 1), f"popq %{q[reg]}"
    for amount in (128, 255, 256, 65535, (1 << 31) - 1):
        yield 8, (amount, 1), f"subq ${amount}, %rsp"
        yield 8, (amount, 0), f"addq ${amount}, %rsp"
    for distance in (-1048576, -4096, -256, 256, 4096, 1048576):
        yield 9, (distance - 5,), f"callq .{distance:+}"
        yield 10, (distance - 5, -1), f"jmp .{distance:+}"
        for index, condition in enumerate(conditions):
            yield 10, (distance - 6, index), f"j{condition} .{distance:+}"
    for op, arguments in (
        (0, (16, 0, 0)), (1, (0, 1 << 32, 0)), (2, (0, 16, 0, 0)),
        (3, (0, -1, 0)), (4, (16, 0)), (5, (0, 16)),
        (6, (0, 0, -(1 << 31) - 1, 4, 0, 0)), (6, (0, 0, 0, 3, 0, 0)),
        (7, (16, 1)), (8, (-1, 0)), (9, (1 << 31,)), (10, (0, -2)),
    ):
        yield op, arguments, None


def arm_vectors(rng):
    shifts = ("lsl", "lsr", "asr", "ror")
    conditions = ("eq", "ne", "hs", "lo", "mi", "pl", "vs", "vc", "hi", "ls", "ge", "lt", "gt", "le", "al", "nv")
    for wide, sub, flags in product(range(2), range(2), range(2)):
        mnemonic = ("sub" if sub else "add") + ("s" if flags else "")
        letter = "x" if wide else "w"
        for high, imm, _ in product(range(2), (0, 1, 63, 127, 128, 4094, 4095), range(8)):
            dest, lhs = rng.sample(range(31), 2)
            yield 0, (dest, lhs, imm, wide, sub, flags, high), (
                f"{mnemonic} {letter}{dest}, {letter}{lhs}, #{imm}, lsl #{12 * high}"
            )
        for shift, amount, _ in product(range(3), (0, 1, 31 + 32 * wide), range(8)):
            dest, lhs, rhs = rng.sample(range(31), 3)
            yield 1, (dest, lhs, rhs, wide, sub, flags, shift, amount), (
                f"{mnemonic} {letter}{dest}, {letter}{lhs}, {letter}{rhs}, {shifts[shift]} #{amount}"
            )
    for wide, operation, shift, _, high in product(range(2), range(4), range(4), range(12), range(2)):
        letter = "x" if wide else "w"
        dest, lhs, rhs = rng.sample(range(31), 3)
        amount = (31 + 32 * wide) if high else rng.randrange(32 + 32 * wide)
        mnemonic = ("and", "orr", "eor", "ands")[operation]
        yield 2, (operation, dest, lhs, rhs, wide, shift, amount), (
            f"{mnemonic} {letter}{dest}, {letter}{lhs}, {letter}{rhs}, {shifts[shift]} #{amount}"
        )
    for wide, _ in product(range(2), range(128)):
        letter = "x" if wide else "w"
        dest, lhs, rhs = rng.sample(range(31), 3)
        yield 3, (dest, lhs, rhs, wide), f"mul {letter}{dest}, {letter}{lhs}, {letter}{rhs}"
    for wide, opname, imm in product(range(2), range(3), (0, 1, 0x7FFF, 0x8000, 0xFFFF)):
        for lane, _ in product(range(2 + 2 * wide), range(8)):
            dst = rng.randrange(31)
            mnemonic = ("movz", "movk", "movn")[opname]
            shift = lane * 16
            letter = "x" if wide else "w"
            yield 4, (opname, dst, imm, shift, wide), f"{mnemonic} {letter}{dst}, #{imm}, lsl #{shift}"
    for width, load, unscaled, _ in product((1, 2, 4, 8), range(2), range(2), range(48)):
        rt, base = rng.sample(range(31), 2)
        offset = rng.choice((-256, -1, 0, 1, 255)) if unscaled else width * rng.choice((0, 1, 63, 2048, 4095))
        mnemonic = (("ldur" if load else "stur") if unscaled else ("ldr" if load else "str"))
        mnemonic += {1: "b", 2: "h"}.get(width, "")
        target = f"{'x' if width == 8 else 'w'}{rt}"
        yield 5, (rt, base, offset, width, load, unscaled), f"{mnemonic} {target}, [x{base}, #{offset}]"
    for wide, load, mode, _ in product(range(2), range(2), range(3), range(48)):
        first, second, base = rng.sample(range(31), 3)
        offset = (8 if wide else 4) * rng.choice((-64, -1, 0, 1, 63))
        letter = "x" if wide else "w"
        address = f"[x{base}], #{offset}" if mode == 2 else f"[x{base}, #{offset}]" + ("!" if mode else "")
        mnemonic = "ldp" if load else "stp"
        yield 6, (first, second, base, offset, wide, load, mode), (
            f"{mnemonic} {letter}{first}, {letter}{second}, {address}"
        )
    for offset, link in product((-134217728, -4, 0, 4, 134217724), range(2)):
        yield 7, (offset, link), f"{'bl' if link else 'b'} #{offset}"
    for offset in (-1048576, -4, 0, 4, 1048572):
        for code, condition in enumerate(conditions):
            yield 8, (offset, code), f"b.{condition} #{offset}"
        for reg, wide, not_zero in product((0, 15, 30, 31), range(2), range(2)):
            target = ("xzr" if wide else "wzr") if reg == 31 else f"{'x' if wide else 'w'}{reg}"
            yield 9, (reg, offset, wide, not_zero), f"{'cbnz' if not_zero else 'cbz'} {target}, #{offset}"
    for reg, (op, mnemonic) in product(range(31), enumerate(("br", "blr", "ret"))):
        yield 10, (op, reg), f"{mnemonic} x{reg}"
    for immediate in (0, 1, 0x7FFF, 0x8000, 0xFFFF):
        yield 11, (immediate,), f"brk #{immediate}"
    lanes = {1: "16b", 2: "8h", 4: "4s", 8: "2d"}
    for operation, mnemonic in enumerate(("add", "sub", "mul")):
        widths = (2, 4) if mnemonic == "mul" else (1, 2, 4, 8)
        for width, _ in product(widths, range(32)):
            dest, lhs, rhs = rng.sample(range(32), 3)
            shape = lanes[width]
            yield 12, (operation, dest, lhs, rhs, width), (
                f"{mnemonic} v{dest}.{shape}, v{lhs}.{shape}, v{rhs}.{shape}"
            )
    for operation, mnemonic in enumerate(("and", "orr", "eor")):
        for _ in range(48):
            dest, lhs, rhs = rng.sample(range(32), 3)
            yield 13, (operation, dest, lhs, rhs), (
                f"{mnemonic} v{dest}.16b, v{lhs}.16b, v{rhs}.16b"
            )
    for operation, mnemonic in enumerate(("fadd", "fsub", "fmul", "fdiv")):
        for width, _ in product((4, 8), range(32)):
            dest, lhs, rhs = rng.sample(range(32), 3)
            shape = "4s" if width == 4 else "2d"
            yield 14, (operation, dest, lhs, rhs, width), (
                f"{mnemonic} v{dest}.{shape}, v{lhs}.{shape}, v{rhs}.{shape}"
            )
    for op, arguments in (
        (0, (0, 0, 4096, 0, 0, 0, 0)), (1, (0, 0, 0, 0, 0, 0, 3, 0)),
        (2, (0, 0, 0, 0, 0, 0, 32)), (3, (32, 0, 0, 0)),
        (4, (0, 0, 0, 32, 0)), (5, (0, 0, 256, 4, 0, 1)),
        (6, (0, 0, 1, 0, 1, 1, 0)), (6, (0, 1, 0, 8, 1, 1, 2)),
        (7, (134217728, 0)), (8, (1048576, 0)), (9, (0, 2, 0, 0)),
        (10, (0, 32)), (11, (65536,)),
        (12, (0, 32, 0, 0, 4)), (12, (2, 0, 1, 2, 8)),
        (13, (0, 0, 1, 32)), (14, (0, 0, 1, 2, 2)),
    ):
        yield op, arguments, None


def riscv_vectors(rng):
    integers = ("add", "sub", "sll", "slt", "sltu", "xor", "srl", "sra", "or", "and",
                "mul", "mulh", "mulhsu", "mulhu", "div", "divu", "rem", "remu")
    for (op, mnemonic), _ in product(enumerate(integers), range(128)):
        dest, lhs, rhs = rng.sample(range(32), 3)
        yield 0, (op, dest, lhs, rhs, 0), f"{mnemonic} x{dest}, x{lhs}, x{rhs}"
        if mnemonic in ("add", "sub", "sll", "srl", "sra", "mul", "div", "divu", "rem", "remu"):
            yield 0, (op, dest, lhs, rhs, 1), f"{mnemonic}w x{dest}, x{lhs}, x{rhs}"
    for op, mnemonic in enumerate(("addi", "slti", "sltiu", "xori", "ori", "andi")):
        for imm, _ in product((-2048, -129, -128, -1, 0, 1, 127, 128, 2047), range(16)):
            dest, lhs = rng.sample(range(32), 2)
            yield 1, (op, dest, lhs, imm, 0), f"{mnemonic} x{dest}, x{lhs}, {imm}"
            if op == 0:
                yield 1, (op, dest, lhs, imm, 1), f"addiw x{dest}, x{lhs}, {imm}"
    for op, mnemonic in enumerate(("slli", "srli", "srai")):
        for limit, word in ((64, 0), (32, 1)):
            for amount in range(limit):
                dest, lhs = rng.sample(range(32), 2)
                yield 2, (op, dest, lhs, amount, word), (
                    f"{mnemonic}{'w' if word else ''} x{dest}, x{lhs}, {amount}"
                )
    for width, mnemonic in ((1, "b"), (2, "h"), (4, "w"), (8, "d")):
        for offset, _ in product((-2048, -1, 0, 1, 2047), range(24)):
            register, base = rng.sample(range(32), 2)
            yield 3, (register, base, offset, width, 0), f"l{mnemonic} x{register}, {offset}(x{base})"
            if width != 8:
                yield 3, (register, base, offset, width, 1), f"l{mnemonic}u x{register}, {offset}(x{base})"
            yield 4, (register, base, offset, width), f"s{mnemonic} x{register}, {offset}(x{base})"
    for (op, mnemonic), offset, _ in product(
        enumerate(("beq", "bne", "blt", "bge", "bltu", "bgeu")),
        (-4096, -2048, -256, -2, 0, 2, 256, 2048, 4094), range(12),
    ):
        lhs, rhs = rng.sample(range(32), 2)
        yield 5, (op, lhs, rhs, offset), f"{mnemonic} x{lhs}, x{rhs}, {offset}"
    for offset, _ in product((-1048576, -4096, -2, 0, 2, 4096, 1048574), range(16)):
        dest = rng.randrange(32)
        yield 6, (dest, offset), f"jal x{dest}, {offset}"
    for offset, _ in product((-2048, -1, 0, 1, 2047), range(32)):
        dest, base = rng.sample(range(32), 2)
        yield 7, (dest, base, offset), f"jalr x{dest}, {offset}(x{base})"
    for pcrel, value, _ in product(range(2), (0, 1, 0x7FFFF, 0x80000, 0xFFFFF), range(16)):
        dest = rng.randrange(32)
        yield 8, (dest, value, pcrel), f"{'auipc' if pcrel else 'lui'} x{dest}, {value}"
    def fence_mask(mask):
        return "".join(letter for index, letter in enumerate("iorw") if mask & (8 >> index))
    for pred, succ in product(range(1, 16), repeat=2):
        yield 9, (pred, succ), f"fence {fence_mask(pred)}, {fence_mask(succ)}"
    for width, shape in ((1, "e8"), (2, "e16"), (4, "e32"), (8, "e64")):
        yield 10, (width,), f"vsetivli zero, {16 // width}, {shape}, m1, ta, ma"
    for operation, mnemonic in enumerate(("vadd.vv", "vsub.vv", "vmul.vv")):
        for _ in range(64):
            dest, lhs, rhs = rng.sample(range(32), 3)
            yield 11, (operation, dest, lhs, rhs), f"{mnemonic} v{dest}, v{lhs}, v{rhs}"
    for operation, mnemonic in enumerate(("vand.vv", "vor.vv", "vxor.vv")):
        for _ in range(64):
            dest, lhs, rhs = rng.sample(range(32), 3)
            yield 12, (operation, dest, lhs, rhs), f"{mnemonic} v{dest}, v{lhs}, v{rhs}"
    for operation, mnemonic in enumerate(("vfadd.vv", "vfsub.vv", "vfmul.vv", "vfdiv.vv")):
        for _ in range(64):
            dest, lhs, rhs = rng.sample(range(32), 3)
            yield 13, (operation, dest, lhs, rhs), f"{mnemonic} v{dest}, v{lhs}, v{rhs}"
    for op, arguments in (
        (0, (4, 0, 0, 0, 1)), (1, (0, 0, 0, 2048, 0)), (2, (0, 0, 0, 64, 0)),
        (3, (0, 0, 0, 8, 1)), (4, (0, 0, -2049, 4)), (5, (0, 0, 0, 1)),
        (6, (0, 1048576)), (7, (32, 0, 0)), (8, (0, 0x100000, 0)), (9, (0, 16)),
        (10, (3,)), (11, (0, 32, 0, 0)), (12, (0, 0, 32, 0)), (13, (0, 0, 0, 32)),
    ):
        yield op, arguments, None


def check_typed_encoders(args, directory, run, assemble):
    executable = directory / "typed-instruction-check"
    run(args.goose, "build", "compiler/check_typed_encoders.goose", "-O2", "-o", executable)
    reports = []
    for arch, triple, generator, directives, flags in (
        ("x86", "x86_64", x86_vectors, ".text", ()),
        ("aarch64", "aarch64", arm_vectors, ".text", ()),
        ("riscv", "riscv64", riscv_vectors, ".text\n.option norvc\n.option norelax",
         ("-mattr=+m,+f,+d,+v,-c",)),
    ):
        cases = list(dict.fromkeys(generator(random.Random(0xF0))))
        vector = directory / (arch + ".typed")
        output = directory / (arch + "-typed-output.bin")
        vector.write_bytes(b"".join(
            struct.pack("<BB8q", opcode, instruction is not None, *values, *([0] * (8 - len(values))))
            for opcode, values, instruction in cases
        ))
        instructions = [instruction for _, _, instruction in cases if instruction is not None]
        assembly = directives + "\n" + "\n".join(instructions) + "\n"
        expected = assemble(args, directory, triple, arch + "-typed-oracle", assembly, flags).read_bytes()
        run(executable, arch, vector, output)
        actual = output.read_bytes()
        if actual != expected:
            index = next((i for i, (left, right) in enumerate(zip(actual, expected)) if left != right),
                         min(len(actual), len(expected)))
            raise AssertionError(f"{arch} typed encoding differs at byte {index}: "
                                 f"expected {expected[index:index+12].hex()} got {actual[index:index+12].hex()}")
        reports.append(f"{arch} typed APIs: {len(instructions)} exact LLVM byte checks and "
                       f"{len(cases) - len(instructions)} invalid-operand/no-write checks")
    return reports
