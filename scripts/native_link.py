"""Build and audit a freestanding Linux Dew runtime."""

from pathlib import Path
import re
import subprocess

from checked_runtime import COMPILER_HOT_PATHS, ROOT, compile_checked, native_storage
from debug_runtime_layout import MUTATION_ENTRIES, assembly_constants, write_mutation_wrappers
from dwarf_elf import materialize_dwarf


C_FLAGS = ("-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fno-stack-protector")
# Static ET_EXEC is required while runtime/linux/entries.S and x86_64.S emit
# absolute .quad relocations without a -nostdlib self-relocator (and
# check_freestanding forbids PT_INTERP/PT_DYNAMIC); enforce NX stack explicitly.
LINK_FLAGS = ("-nostdlib", "-static", "-no-pie", "-Wl,--build-id=none", "-Wl,-z,noexecstack")
CALLBACK_HOST = ("scripts/native_callback_host.c", "scripts/native_probe.S")
REGISTER_HOST = "scripts/native_register_host.c"


def compiler_hot_paths(args, target, tasks):
    return (args.compiler_host
            and (target == "x86_64" or (target == "riscv64" and not tasks))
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


def linux_objects(args, work, target, *, tasks=False, host_tls=False, host_libc=False, demand_groups=None):
    rt_target = getattr(args, "runtime_target", None) or target
    uses_libc = host_libc or host_tls
    runtime = compile_checked(args, work, rt_target, "linux", host_tls=host_tls, host_libc=uses_libc, tasks=tasks, demand_groups=demand_groups)
    inspect = getattr(args, "native_debug_inspect", False)
    if getattr(args, "native_debug_info", "none") != "none":
        output = work / "runtime-debug.o"
        output.write_bytes(materialize_dwarf(runtime.read_bytes(), wrap=MUTATION_ENTRIES if inspect else ()))
        runtime = output
    sources = [f"runtime/linux/{target}.S", "runtime/linux/entries.S", "runtime/bridge.S",
               "runtime/checked/native_entry.S", "runtime/foundation/linux_syscalls.S",
               native_storage(work, "linux", compiler_host=args.compiler_host, tasks=tasks, inspect=inspect)]
    if not args.compiler_host:
        if demand_groups is None:
            sources.extend(("runtime/checked/stdlib_io_linux.S", "runtime/checked/stdlib_proc_linux.S",
                            "runtime/checked/net_linux.S"))
        else:
            if "io_files" in demand_groups:
                sources.append("runtime/checked/stdlib_io_linux.S")
            if "proc" in demand_groups:
                sources.append("runtime/checked/stdlib_proc_linux.S")
            if "fs_net_streams_tls" in demand_groups:
                sources.append("runtime/checked/net_linux.S")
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
        b"dw_emit_parallel_worker",
    }
    undefined = [
        name for binding, name in re.findall(rb"\b(\w+)[ \t]+\w+[ \t]+UND[ \t]+(\S+)$", symbols, re.M)
        if binding != b"WEAK" or name not in optional_entries
    ]
    if undefined:
        raise AssertionError(f"Native fixture has unresolved symbols: {undefined}")
