"""Build and audit a freestanding Linux Dew runtime."""

from pathlib import Path
import re


C_FLAGS = ("-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fno-stack-protector")
LINK_FLAGS = ("-nostdlib", "-static", "-no-pie", "-Wl,--build-id=none")
CALLBACK_HOST = ("scripts/native_callback_host.c", "scripts/native_probe.S")
REGISTER_HOST = "scripts/native_register_host.c"


def runtime_commands(zig, cc, target, work, *, omit_frame_pointer=False, section_gc=False, tasks=True):
    cpu = ("-mcpu=baseline_rv64",) if target == "riscv64" else ()
    frame_flags = ("-fomit-frame-pointer",) if omit_frame_pointer else ()
    section_flags = ("-ffunction-sections", "-fdata-sections") if section_gc else ()
    runtime = work / f"{target}-runtime.o"
    checked = "runtime/checked.zig" if tasks else "runtime/checked_serial.zig"
    yield runtime, (zig, "build-obj", checked, "-O", "ReleaseFast",
                    "-target", target + "-linux-gnu", *cpu, "-fno-stack-check",
                    "-fno-stack-protector", *frame_flags, *section_flags, f"-femit-bin={runtime}")
    for source in (f"runtime/linux/{target}.S", "runtime/linux/entries.S", "runtime/bridge.S"):
        obj = work / f"{target}-{Path(source).stem}.o"
        yield obj, (*cc, "-c", source, "-o", obj)


def check_freestanding(elf_headers, symbols):
    if re.search(rb"\b(?:INTERP|DYNAMIC|NEEDED)\b", elf_headers):
        raise AssertionError("Native fixture has a program interpreter or dynamic dependencies")
    if not re.search(rb"\b_start$", symbols, re.M):
        raise AssertionError("Native fixture does not contain the runtime's entry point")
    optional_entries = {
        b"dw_run", b"dw_main", b"dw_on_event", b"dw_bridge_entry", b"dh_before_run", b"dh_options",
    }
    undefined = [
        name for binding, name in re.findall(rb"\b(\w+)[ \t]+\w+[ \t]+UND[ \t]+(\S+)$", symbols, re.M)
        if binding != b"WEAK" or name not in optional_entries
    ]
    if undefined:
        raise AssertionError(f"Native fixture has unresolved symbols: {undefined}")
