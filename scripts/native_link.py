"""Build and audit a freestanding Linux Dew runtime."""

from pathlib import Path
import re
import subprocess

from checked_runtime import ROOT, compile_checked, native_storage


C_FLAGS = ("-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fno-stack-protector")
LINK_FLAGS = ("-nostdlib", "-static", "-no-pie", "-Wl,--build-id=none")
CALLBACK_HOST = ("scripts/native_callback_host.c", "scripts/native_probe.S")
REGISTER_HOST = "scripts/native_register_host.c"
COMPILER_HOT_PATHS = (
    "dd_view_get", "dd_view_set", "dd_view_len", "dd_view_push",
    "dd_mark_impl", "dd_restore", "dd_enter", "dd_leave",
    "ds_compiler_append_tape_row", "ds_compiler_append_code",
    "dh_source_byte", "dh_source_digit_end", "dh_source_word_end", "dh_source_layout_end",
)


def compiler_hot_paths(args, target, tasks):
    return args.compiler_host and target == "x86_64" and not tasks


def assemble_linux(clang, target, work, sources):
    compiler = (clang, f"--target={target}-linux-gnu")
    if target == "riscv64":
        compiler += ("-march=rv64imafd", "-mabi=lp64d")
    objects = []
    for source in sources:
        obj = work / f"{target}-{Path(source).stem}.o"
        subprocess.run((*compiler, *C_FLAGS, "-c", source, "-o", obj), cwd=ROOT, check=True)
        objects.append(obj)
    return objects


def linux_objects(args, work, target, *, tasks=False):
    runtime = compile_checked(args, work, target, "linux", tasks=tasks)
    sources = [f"runtime/linux/{target}.S", "runtime/linux/entries.S", "runtime/bridge.S",
               "runtime/checked/native_entry.S", "runtime/foundation/linux_syscalls.S",
               "runtime/checked/stdlib_io_linux.S", "runtime/checked/net_linux.S",
               native_storage(work, "linux", compiler_host=args.compiler_host, tasks=tasks)]
    if args.compiler_host:
        sources.append("runtime/linux/compiler_io.S")
    if compiler_hot_paths(args, target, tasks):
        sources.append("runtime/linux/compiler_hot_paths.S")
    if tasks:
        sources.extend(("runtime/checked/task_options.S", "runtime/foundation/linux_thread.S"))
    return [runtime, *assemble_linux(args.clang, target, work, sources)]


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
