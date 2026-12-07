"""Translate Dew debug frames to PE unwind directives at actual instruction offsets."""

from collections import defaultdict
from itertools import groupby, takewhile


X64_REGISTERS = {
    3: ("%rbx", b"\x53"),
    6: ("%rbp", b"\x55"),
    12: ("%r12", b"\x41\x54"),
    13: ("%r13", b"\x41\x55"),
    14: ("%r14", b"\x41\x56"),
    15: ("%r15", b"\x41\x57"),
}


def x64_allocation(text, offset):
    prefix = text[offset:offset + 3]
    if prefix == b"\x48\x83\xec":
        return offset + 4, text[offset + 3]
    if prefix == b"\x48\x81\xec":
        return offset + 7, int.from_bytes(text[offset + 3:offset + 7], "little")
    return offset, 0


def x64_prologue(points, text, function, rules):
    saves = [rule for rule in rules if rule.operation == 0x80]
    pushes, stores = [], []
    for rule in saves:
        name, encoding = X64_REGISTERS[rule.reg]
        if text[rule.pc - len(encoding):rule.pc] == encoding:
            pushes.append((rule, name))
        else:
            stores.append((rule, name))
    if not pushes or pushes[0][0].reg != 6:
        raise ValueError(f"missing x64 frame-pointer push in {function.name}")
    last_push = max(pushes[-1][0].pc, function.first + 4)
    allocation_end, amount = x64_allocation(text, last_push)
    for rule, name in pushes:
        points[rule.pc].append(f".seh_pushreg {name}")
    if amount:
        points[allocation_end].append(f".seh_stackalloc {amount}")
    extent = 8 + len(pushes) * 8 + amount
    for rule, name in stores:
        offset = extent - rule.value
        if offset < 0 or offset % 8:
            raise ValueError(f"invalid x64 saved-register extent in {function.name}")
        points[rule.pc].append(f".seh_savereg {name}, {offset}")
    end = max(allocation_end, *[rule.pc for rule in saves])
    points[end].append(".seh_endprologue")


def arm_word(text, offset):
    return int.from_bytes(text[offset:offset + 4], "little")


def arm_stack_adjust(instruction, *, restore):
    expected = 0x910003FF if restore else 0xD10003FF
    if instruction & 0xFF8003FF != expected:
        return 0
    units = (instruction >> 10) & 4095
    return units << (12 if instruction & (1 << 22) else 0)


def arm_stack_probe(text, pc, function):
    """Recognize the complete page-probe loop emitted by arm_stack_probe."""
    start = pc
    end = function.end
    if pc + 4 > end:
        return None
    movz = arm_word(text, pc)
    if movz & 0xFFE0001F != 0x52800010:  # movz w16, #pages_low
        return None
    pages = (movz >> 5) & 0xFFFF
    pc += 4
    movk = arm_word(text, pc)
    if movk & 0xFFE0001F == 0x72A00010:  # movk w16, #pages_high, lsl #16
        high = (movk >> 5) & 0xFFFF
        if not 0 < high < 16:
            raise ValueError(f"invalid AArch64 PE stack probe page count in {function.name}")
        pages |= high << 16
        pc += 4
    loop = (0xD14007FF, 0xF90003FF, 0x71000610, 0x54FFFFA1)
    # sub sp,sp,#4096; str xzr,[sp]; subs w16,w16,#1; b.ne to sub
    if (pages == 0 or pc + 16 > end
            or tuple(arm_word(text, at) for at in range(pc, pc + 16, 4)) != loop):
        raise ValueError(f"unsupported AArch64 PE stack probe at {function.name}+{start - function.first}")
    pc += 16
    remainder = arm_stack_adjust(arm_word(text, pc), restore=False) if pc + 4 <= end else 0
    if remainder:
        if (remainder >= 4096 or remainder % 16 or pc + 8 > end
                or arm_word(text, pc + 4) != 0xF90003FF):
            raise ValueError(f"unsupported AArch64 PE stack probe tail at {function.name}+{pc - function.first}")
        pc += 8
    return pc, (pages << 12) + remainder


def arm_save_directive(registers, offset):
    if offset < 0 or offset > 504 or offset % 8:
        raise ValueError("AArch64 PE unwind save is outside its encodable stack range")
    first = registers[0]
    if len(registers) == 2 and 19 <= first <= 27 and registers[1] == first + 1:
        return f".seh_save_regp x{first}, {offset}"
    if len(registers) == 1 and 19 <= first <= 28:
        return f".seh_save_reg x{first}, {offset}"
    if len(registers) == 1 and 72 <= first <= 79:
        return f".seh_save_freg d{first - 64}, {offset}"
    raise ValueError(f"unsupported AArch64 PE unwind registers {registers}")


def arm_prologue(points, text, function, rules):
    start = function.first
    if (arm_word(text, start), arm_word(text, start + 4)) != (0xA9BF7BFD, 0x910003FD):
        raise ValueError(f"missing AArch64 frame record in {function.name}")
    points[start + 4].append(".seh_save_fplr_x 16")
    points[start + 8].append(".seh_set_fp")
    pc = start + 8
    amount = 0
    if probe := arm_stack_probe(text, pc, function):
        probe_end, amount = probe
        # Windows prologue unwind selects operations by instruction address.
        # Each probe instruction needs a slot even if the loop repeats. The
        # preceding set_fp unwinds SP := x29 regardless of how far the probe
        # got. The saved GP spills follow the loop, so an unwind during it
        # skips them. Once a spill has executed, SP is at its final offset.
        # https://learn.microsoft.com/en-us/cpp/build/arm64-exception-handling
        for after in range(pc + 4, probe_end + 1, 4):
            points[after].append(".seh_nop")
        pc = probe_end
    else:
        while part := arm_stack_adjust(arm_word(text, pc), restore=False):
            amount += part
            pc += 4
            points[pc].append(f".seh_stackalloc {part}")
    spills = {}
    saves = (rule for rule in rules if rule.operation == 0x80 and rule.pc > start + 8)
    for address, registers in groupby(saves, key=lambda rule: rule.pc):
        group = sorted(registers, key=lambda rule: -rule.value)
        if address != pc + 4:
            raise ValueError(f"unsupported AArch64 PE prologue at {function.name}+{address - start}")
        pc = address
        offset = 16 + amount - group[0].value
        directive = arm_save_directive([rule.reg for rule in group], offset)
        points[pc].append(directive)
        for rule in group:
            spills[rule.reg] = 16 + amount - rule.value
    points[pc].append(".seh_endprologue")
    return spills


def arm_epilogue(points, text, function, rules, spills):
    for start, end, restores in rules:
        points[start].append(".seh_startepilogue")
        restored = {address: sorted(regs, key=spills.__getitem__) for address, regs in restores.items()}
        for pc in range(start, end - 4, 4):
            after = pc + 4
            opcode = arm_word(text, pc)
            if opcode == 0x910003BF:  # mov sp, x29
                directive = ".seh_set_fp"
            elif opcode == 0xA8C17BFD:  # ldp x29, x30, [sp], #16
                directive = ".seh_save_fplr_x 16"
            elif amount := arm_stack_adjust(opcode, restore=True):
                directive = f".seh_stackalloc {amount}"
            elif registers := restored.get(after):
                directive = arm_save_directive(registers, spills[registers[0]])
            else:
                raise ValueError(f"unsupported AArch64 PE epilogue at {function.name}+{pc - function.first}")
            points[after].append(directive)
        points[end - 4].append(".seh_endepilogue")


def epilogues(function):
    start = None
    restores = {}
    for rule in function.unwind:
        if rule.operation == 0x0A:
            start = rule.pc
            restores = defaultdict(list)
        elif start is not None and rule.operation == 0xC0 and rule.reg not in (29, 30):
            restores[rule.pc].append(rule.reg)
        elif rule.operation == 0x0B:
            yield start, rule.pc, restores
            start = None
    if start is not None:
        yield start, function.end, restores


def unwind_directives(functions, text, machine, point):
    points = defaultdict(list)
    for fn in functions:
        points[fn.first].append(f".seh_proc {point(fn.first)}")
        rules = tuple(takewhile(lambda item: item.operation != 0x0A, fn.unwind))
        if machine == 62:
            x64_prologue(points, text, fn, rules)
        elif machine == 183:
            spills = arm_prologue(points, text, fn, rules)
            arm_epilogue(points, text, fn, epilogues(fn), spills)
        else:
            raise ValueError("unsupported PE unwind architecture")
        points[fn.end].append(".seh_endproc")
    return points
