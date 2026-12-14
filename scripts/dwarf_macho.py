"""Relocate the Dew native source model into the Mach-O assembly converter."""

from bisect import bisect_right
from collections import defaultdict

from dwarf_elf import DebugElf, DebugRecords, object_debug_sections


def debug_model(data):
    elf = DebugElf(data)
    records = DebugRecords(elf.contents(elf.by_name[".dew.debug"]))
    return object_debug_sections(elf, records, address_base=True)


def unwind_directives(functions):
    points = defaultdict(list)
    for function in functions:
        points[function.first].append(".cfi_startproc")
        for rule in function.unwind:
            if rule.operation == 0x0C:
                directive = f".cfi_def_cfa {rule.reg}, {rule.value}"
            elif rule.operation == 0x80:
                directive = f".cfi_offset {rule.reg}, {-rule.value}"
            elif rule.operation == 0xC0:
                directive = f".cfi_restore {rule.reg}"
            elif rule.operation == 0x0A:
                directive = ".cfi_remember_state"
            elif rule.operation == 0x0B:
                directive = ".cfi_restore_state"
            else:
                raise ValueError("unsupported Mach-O call frame rule")
            points[rule.pc].append(directive)
        points[function.end].append(".cfi_endproc")
    return points


def assembly_sections(sections, function_labels, assembly_bytes):
    starts = sorted(function_labels)
    for name, section in sections.items():
        if name == ".debug_dew_types":
            sectname = "__dew_debug_type"
            directive = f".section __DATA_CONST,{sectname}"
        elif name == ".debug_dew_sources":
            sectname = "__dew_sources"
            directive = f".section __DWARF,{sectname},regular,debug"
        else:
            sectname = f"_{name.replace('.', '_')}"
            directive = f".section __DWARF,{sectname},regular,debug"
        assert len(sectname.encode("utf-8")) <= 16, (
            f"Mach-O section name exceeds 16 bytes: {sectname!r} (from {name!r})"
        )
        yield directive
        position = 0
        for fixup in section.fixups:
            yield from assembly_bytes(section.data[position:fixup.offset])
            if fixup.section == ".text":
                ordinal = bisect_right(starts, fixup.value) - 1
                if ordinal < 0 or fixup.width != 8:
                    raise ValueError("invalid Mach-O debug text relocation")
                first = starts[ordinal]
                yield f".quad {function_labels[first]}+{fixup.value - first}"
            else:
                if fixup.width != 4 or fixup.section not in sections:
                    raise ValueError("invalid Mach-O debug section offset")
                yield f".long {fixup.value}"
            position = fixup.offset + fixup.width
        yield from assembly_bytes(section.data[position:])
