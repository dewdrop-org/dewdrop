"""Build and audit a freestanding Linux Dew runtime, ELF inspection, and dewlink helpers."""

import argparse
import os
from pathlib import Path
import platform as host_platform
import plistlib
import re
import shutil
import struct
import subprocess
import tempfile
from types import SimpleNamespace

from checked_runtime import COMPILER_HOT_PATHS, ROOT, compile_checked, native_storage
from debug_runtime_layout import MUTATION_ENTRIES, assembly_constants, write_mutation_wrappers
from dwarf_elf import materialize_dwarf


FORMATS = {
    "linux-x86_64": (62, "x86_64-linux-gnu"),
    "linux-aarch64": (183, "aarch64-linux-gnu"),
    "linux-riscv64": (243, "riscv64-linux-gnu"),
    "macos-x86_64": (62, "x86_64-macos.12.0"),
    "macos-aarch64": (183, "aarch64-macos.12.0"),
    "windows-x86_64": (62, "x86_64-windows-gnu"),
    "windows-aarch64": (183, "aarch64-windows-gnu"),
}
# Clang 22+ emits a driver-level -Wgcc-install-dir-libstdcxx warning on Linux
# hosts with multiple GCC installations even for C/assembly inputs, turning
# -Werror builds fatal. Silence only that driver warning while preserving
# -Wall -Wextra -Werror (and tolerating older Clang/GCC that lack the option).
CLANG_LINUX_WARN_FLAGS = ("-Wno-unknown-warning-option", "-Wno-gcc-install-dir-libstdcxx")
WARN_FLAGS = ("-Wall", "-Wextra", "-Werror", *CLANG_LINUX_WARN_FLAGS)
C_FLAGS = ("-std=c11", "-O2", *WARN_FLAGS, "-ffreestanding", "-fno-stack-protector")
# Static ET_EXEC is required while runtime/linux/entries.S and x86_64.S emit
# absolute .quad relocations without a -nostdlib self-relocator (and
# check_freestanding forbids PT_INTERP/PT_DYNAMIC); enforce NX stack explicitly.
LINK_FLAGS = ("-nostdlib", "-static", "-no-pie", "-Wl,--build-id=none", "-Wl,-z,noexecstack")
CALLBACK_HOST = ("scripts/native_callback_host.c", "scripts/native_probe.S")
REGISTER_HOST = "scripts/native_register_host.c"


def find_dewlink(root=ROOT):
    """Locate the native `dewlink` binary (build/dewlink, packaged sibling, seed, ~/.dewdrop, PATH)."""
    override = os.environ.get("DEWLINK")
    if override:
        cand = Path(override)
        if cand.is_file():
            return cand.resolve()
    name = "dewlink.exe" if os.name == "nt" else "dewlink"
    for cand in (
        root / "build" / name,
        root / name,
        root / "build" / "seed" / name,
        Path.home() / ".dewdrop" / name,
    ):
        if cand.is_file() and (os.name == "nt" or os.access(cand, os.X_OK)):
            return cand.resolve()
    found = shutil.which(name) or shutil.which("dewlink")
    if found:
        return Path(found).resolve()
    raise FileNotFoundError("native `dewlink` binary not found; run `just dewlink` first")


def dewlink_command(platform, obj, output, *extra, root=ROOT):
    """Build a `dewlink` CLI command matching the old `link_native.py` invocation signature."""
    os_name, arch = platform.split("-", 1)
    return [
        str(find_dewlink(root)),
        str(obj),
        "-o", str(output),
        "--os", os_name,
        "--target", arch,
        *(str(arg) for arg in extra),
    ]


def object_sections(data, machine, *, kind=1):
    if not data.startswith(b"\x7fELF\x02\x01\x01"):
        raise ValueError("expected a Dew ELF64 little-endian object")
    fields = struct.unpack_from("<HHIQQQIHHHHHH", data, 16)
    actual_kind, actual = fields[:2]
    table = fields[5]
    size, count, string_index = fields[10:]
    if actual_kind != kind or actual != machine or size != 64 or count <= string_index:
        raise ValueError("ELF object does not match the selected architecture")
    headers = [struct.unpack_from("<IIQQQQIIQQ", data, table + size * index) for index in range(count)]
    strings = headers[string_index]
    names = data[strings[4]:strings[4] + strings[5]]
    return {read_string(names, header[0]): (index, data[header[4]:header[4] + header[5]])
            for index, header in enumerate(headers)}


def read_string(table, offset):
    end = table.index(0, offset)
    return table[offset:end].decode()


def undefined_symbols(parts):
    _, names = parts[".strtab"]
    _, raw_symbols = parts[".symtab"]
    return {
        read_string(names, name_offset)
        for name_offset, _, _, section, _, _ in struct.iter_unpack("<IBBHQQ", raw_symbols)
        if name_offset != 0 and section == 0
    }


def text_section_names(parts):
    names = []
    if ".text" in parts:
        names.append(".text")
    names.extend(sorted(name for name in parts if name.startswith(".text.locality.")))
    return names


def global_functions(parts):
    text_indices = {parts[name][0] for name in text_section_names(parts)}
    _, names = parts[".strtab"]
    _, raw_symbols = parts[".symtab"]
    return {
        read_string(names, name_offset)
        for name_offset, info, _, section, _, _ in struct.iter_unpack("<IBBHQQ", raw_symbols)
        if info == 18 and section in text_indices
    }


def assembly_bytes(data):
    for offset in range(0, len(data), 32):
        yield ".byte " + ",".join(map(str, data[offset:offset + 32]))


def translated_assembly(data, machine, platform, fixture=False, compiler_host=False, *,
                        runtime_unit=False, test_entry=None, root=ROOT):
    """Translate a Dew ELF64 object to Mach-O/COFF assembly via `dewlink --translate-asm`."""
    arch = "x86_64" if machine == 62 else "aarch64" if machine == 183 else None
    if arch is None:
        raise ValueError(f"unsupported translation architecture {machine}")
    with tempfile.TemporaryDirectory(prefix="dew-translate-") as tmp:
        work = Path(tmp)
        in_obj = work / "in.o"
        out_asm = work / "out.S"
        in_obj.write_bytes(data)
        cmd = [str(find_dewlink(root)), "--translate-asm", str(in_obj), "-o", str(out_asm),
               "--os", platform, "--target", arch]
        if fixture:
            cmd.append("--fixture-host")
        if compiler_host:
            cmd.append("--compiler-host")
        if runtime_unit:
            cmd.append("--runtime-unit")
        if test_entry:
            cmd.extend(("--test-entry", test_entry))
        res = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        if res.returncode != 0:
            raise ValueError((res.stderr or res.stdout or "dewlink --translate-asm failed").strip())
        return out_asm.read_text(encoding="utf-8").splitlines()


def add_desktop_options(parser):
    parser.add_argument("--macos-sdk", type=Path, help="use this macOS SDK for a Dew desktop link")
    parser.add_argument("--dsymutil", default="dsymutil", help="build the macOS debug symbol bundle")
    parser.add_argument("--llvm-dlltool", default="llvm-dlltool", help="build the kernel32 import library")


def macos_sdk(path):
    if path is not None:
        return path.resolve(strict=True)
    if host_platform.system() != "Darwin":
        raise ValueError("macOS linking requires --macos-sdk outside a native Darwin host")
    result = subprocess.run(("xcrun", "--sdk", "macosx", "--show-sdk-path"),
                            cwd=ROOT, check=True, capture_output=True, text=True)
    return Path(result.stdout.strip())


def link_macos_objects(args, arch, sdk, inputs, output, *, order_file=None,
                       link_dirs=(), link_libs=(), link_args=()):
    order_flags = ("-Wl,-order_file", f"-Wl,{order_file}") if (order_file and host_platform.system() == "Darwin") else (
        ("-order_file", order_file) if order_file else ()
    )
    dir_flags = tuple(f"-L{path}" for path in link_dirs)
    lib_flags = tuple(f"-l{lib}" for lib in link_libs)
    if host_platform.system() == "Darwin":
        subprocess.run((args.clang, f"--target={arch}-apple-macos12", "-isysroot", sdk, "-nostdlib",
                        *order_flags, *inputs, *dir_flags, *lib_flags, *link_args, "-lSystem", "-o", output),
                       cwd=ROOT, check=True)
    else:
        subprocess.run((args.lld, "-flavor", "darwin", "-arch", "arm64" if arch == "aarch64" else arch,
                        "-platform_version", "macos", "12.0", "12.0", "-syslibroot", sdk,
                        *order_flags, *inputs, *dir_flags, *lib_flags, *link_args, "-lSystem", "-o", output),
                       cwd=ROOT, check=True)


def sign_macos_debug_target(program, work, codesign="codesign"):
    entitlements = work / "debug.entitlements"
    entitlements.write_bytes(plistlib.dumps({"com.apple.security.get-task-allow": True}))
    subprocess.run((codesign, "--force", "--sign", "-", "--entitlements", entitlements, program), cwd=ROOT, check=True)
    subprocess.run((codesign, "--verify", "--strict", program), cwd=ROOT, check=True)


def desktop_symbols(output, host):
    return output.with_name(output.name + ".dSYM") if host == "macos" else output.with_suffix(".pdb")


def compiler_hot_paths(args, target, tasks, *, uses_libc=False):
    return (args.compiler_host
            and not uses_libc
            and getattr(args, "max_scratch_slots", 256) == 256
            and getattr(args, "max_recursion_depth", 256) == 256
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
    if compiler_hot_paths(args, target, tasks, uses_libc=uses_libc):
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
        tls_cmd.extend(("-std=c11", "-O2", *WARN_FLAGS, "-c",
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


def bootstrap_link_linux(arch, obj, output, compiler, *, compiler_host=False, clang="clang", lld="lld"):
    """Minimal Linux static ELF bootstrap link used only before `build/dewlink` exists."""
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    compiler_path = Path(compiler).resolve()
    args = SimpleNamespace(
        compiler=compiler_path,
        runtime_dew=compiler_path,
        compiler_host=compiler_host,
        debugger_host=False,
        clang=os.environ.get("CLANG") or clang,
        lld=os.environ.get("LLD") or lld,
        runtime_target=None,
        vectors_enabled="true",
        native_debug_info="none",
        native_debug_inspect=False,
        native_debug_optimized=False,
        bench_stats=False,
        debug_prefix_map=(),
    )
    machine = FORMATS[f"linux-{arch}"][0]
    undef = undefined_symbols(object_sections(Path(obj).read_bytes(), machine))
    tasks = "dd_task_spawn" in undef or "dd_task_join" in undef
    with tempfile.TemporaryDirectory(prefix="dew-boot-link-") as work_str:
        work = Path(work_str)
        rt_objs = linux_objects(args, work, arch, tasks=tasks)
        wraps = []
        if compiler_hot_paths(args, arch, tasks):
            wraps = [f"--wrap={name}" for name in COMPILER_HOT_PATHS]
        lld_bin = args.lld
        flavor = () if Path(lld_bin).name.startswith("ld.lld") else ("-flavor", "gnu")
        pending = work / output.name
        subprocess.run(
            (lld_bin, *flavor, "-static", "-z", "noexecstack", "--build-id=none",
             *wraps, *(str(p) for p in rt_objs), str(Path(obj).resolve()), "-o", str(pending)),
            cwd=ROOT,
            check=True,
        )
        shutil.copy2(pending, output)
        output.chmod(0o755)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bootstrap Linux link helper before build/dewlink exists.")
    parser.add_argument("--bootstrap-linux", required=True, help="Linux arch (x86_64, aarch64, riscv64)")
    parser.add_argument("object", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--compiler-host", action="store_true")
    cli = parser.parse_args()
    bootstrap_link_linux(cli.bootstrap_linux, cli.object, cli.output, cli.compiler, compiler_host=cli.compiler_host)
