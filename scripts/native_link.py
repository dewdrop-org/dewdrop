"""Build and audit a freestanding Linux Dew runtime."""

from pathlib import Path
import re
import subprocess

from checked_runtime import ROOT, compile_checked, native_storage
from debug_runtime_layout import MUTATION_ENTRIES, assembly_constants, write_mutation_wrappers
from dwarf_elf import materialize_dwarf


C_FLAGS = ("-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fno-stack-protector")
# Static ET_EXEC is required while runtime/linux/entries.S and x86_64.S emit
# absolute .quad relocations without a -nostdlib self-relocator (and
# check_freestanding forbids PT_INTERP/PT_DYNAMIC); enforce NX stack explicitly.
LINK_FLAGS = ("-nostdlib", "-static", "-no-pie", "-Wl,--build-id=none", "-Wl,-z,noexecstack")
CALLBACK_HOST = ("scripts/native_callback_host.c", "scripts/native_probe.S")
REGISTER_HOST = "scripts/native_register_host.c"
COMPILER_HOT_PATHS = (
    "dd_view_get", "dd_view_set", "dd_view_len", "dd_view_push", "dd_view_probe",
    "dd_mark", "dd_mark_impl", "dd_restore", "dd_enter", "dd_leave",
    "ds_compiler_append_tape_row", "ds_compiler_append_code", "ds_compiler_word_pair",
    "ds_compiler_row_mask", "ds_compiler_load_tape", "ds_compiler_save_tape",
    "ds_compiler_reset_words", "ds_compiler_unalias", "ds_compiler_clean_tape",
    "dh_source_byte", "dh_source_digit_end", "dh_source_word_end", "dh_source_layout_end",
    "dh_source_scan_token", "dh_source_short_key", "dh_source_name_hash64", "dh_source_brace_special",
)


def compiler_hot_paths(args, target, tasks):
    return (args.compiler_host and target in ("x86_64", "riscv64") and not tasks
            and not getattr(args, "native_debug_inspect", False))


def assemble_linux(clang, target, work, sources, *, flags=()):
    compiler = (clang, f"--target={target}-linux-gnu", *flags)
    if target == "riscv64":
        compiler += ("-march=rv64imafd", "-mabi=lp64d")
    objects = []
    for source in sources:
        obj = work / f"{target}-{Path(source).stem}.o"
        subprocess.run((*compiler, *C_FLAGS, "-c", source, "-o", obj), cwd=ROOT, check=True)
        objects.append(obj)
    return objects


def linux_objects(args, work, target, *, tasks=False, host_tls=False, host_libc=False):
    rt_target = getattr(args, "runtime_target", None) or target
    runtime = compile_checked(args, work, rt_target, "linux", host_tls=host_tls, tasks=tasks)
    inspect = getattr(args, "native_debug_inspect", False)
    uses_libc = host_libc or host_tls
    if getattr(args, "native_debug_info", "none") != "none":
        output = work / "runtime-debug.o"
        output.write_bytes(materialize_dwarf(runtime.read_bytes(), wrap=MUTATION_ENTRIES if inspect else ()))
        runtime = output
    sources = [f"runtime/linux/{target}.S", "runtime/linux/entries.S", "runtime/bridge.S",
               "runtime/checked/native_entry.S", "runtime/foundation/linux_syscalls.S",
               native_storage(work, "linux", compiler_host=args.compiler_host, tasks=tasks, inspect=inspect)]
    if not args.compiler_host:
        sources.extend(("runtime/checked/stdlib_io_linux.S", "runtime/checked/stdlib_proc_linux.S",
                        "runtime/checked/net_linux.S"))
    if uses_libc:
        sources.append("runtime/linux/host_libc_main.c")
    if args.compiler_host:
        sources.append("runtime/linux/compiler_io.S")
    if getattr(args, "debugger_host", False):
        sources.append("dewbug/native/linux_ptrace.S")
    if compiler_hot_paths(args, target, tasks):
        sources.append("runtime/linux/compiler_hot_paths.S" if target == "x86_64" else f"runtime/linux/compiler_hot_paths_{target}.S")
    if tasks:
        sources.extend(("runtime/checked/task_options.S", "runtime/foundation/linux_thread.S"))
    flags = ("-DDEW_DEBUG_UNWIND",) if getattr(args, "native_debug_info", "none") != "none" else ()
    if uses_libc:
        flags += ("-DDEW_HOST_LIBC",)
    if inspect:
        write_mutation_wrappers(work)
        flags += ("-DDEW_DEBUG_INSPECT", f"-I{work}", *assembly_constants())
        inspection = "debug_inspect" if target == "x86_64" else f"debug_inspect_{target}"
        sources.append(f"runtime/linux/{inspection}.S")
    objs = [runtime, *assemble_linux(args.clang, target, work, sources, flags=flags)]
    if host_tls:
        tls_obj = work / f"{target}-tls_linux_openssl.o"
        tls_cmd = [args.clang, f"--target={target}-linux-gnu"]
        if target == "riscv64":
            tls_cmd.extend(("-march=rv64imafd", "-mabi=lp64d"))
        tls_cmd.extend(("-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-c",
                        "runtime/checked/tls_linux_openssl.c", "-o", tls_obj))
        subprocess.run(tls_cmd, cwd=ROOT, check=True)
        objs.append(tls_obj)
    return objs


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
