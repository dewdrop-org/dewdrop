"""Build and exercise freestanding Dew runtime units without Zig."""

import argparse
import os
import platform as host_platform
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

from link_wasm import check_command, exports, imports, replace_exports, sections
from native_link import check_freestanding, object_sections, translated_assembly, undefined_symbols
from self_host_matrix import native_host_arch

ROOT = Path(__file__).resolve().parents[1]
FOUNDATION = ROOT / "runtime" / "foundation"
FIXTURES = ROOT / "fixtures" / "foundation"
MACHINES = {"x86_64": 62, "aarch64": 183, "riscv64": 243}
DESKTOP_TARGETS = ("macos-x86_64", "macos-aarch64", "windows-x86_64", "windows-aarch64")
LINUX_IMPORTS = {
    "dd_os_reserve", "dd_os_commit", "dd_os_publish", "dd_os_release", "dd_os_write",
    "dd_os_exit", "dd_compiler_open", "dd_compiler_close", "dd_compiler_read_at",
    "ddf_context", "ddf_code", "ddf_success", "ddf_message", "ddf_environment_key",
    "ddf_clock_gettime", "ddf_getrandom", "ddf_madvise", "ddf_socket", "ddf_bind", "ddf_getsockname",
    "ddf_listen", "ddf_connect", "ddf_accept4", "ddf_sendto", "ddf_recvfrom", "ddf_close",
}
WORKER_IMPORTS = {"dd_os_thread_key", "ddf_clone", "ddf_futex_word", "ddf_worker"}


def run(*command, **kwargs):
    return subprocess.run(command, cwd=ROOT, check=True, timeout=120, **kwargs)


def verify_process(command, status, stdout=b"", stderr=b"", env=None):
    result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=30, env=env)
    actual = (result.returncode, result.stdout, result.stderr)
    if actual != (status, stdout, stderr):
        raise AssertionError(f"{command}: expected {(status, stdout, stderr)!r}, got {actual!r}")


def compile_unit(compiler, self_hosted, options, sources, output, *, check=True):
    if self_hosted:
        command = (compiler, *options, *sources)
        with output.open("wb") as stream:
            result = subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.PIPE, timeout=120)
    else:
        source = output.with_suffix(".dew")
        source.write_bytes(b"\n".join(path.read_bytes() for path in sources))
        command = (compiler, *options, source, output)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=120)
    if check and result.returncode != 0:
        diagnostic = (result.stdout or b"") + result.stderr
        raise RuntimeError(f"{output}: compilation failed\n{diagnostic.decode(errors='replace')}")
    return result


def check_rejections(compiler, self_hosted, work):
    examples = [
        ('extern "dew.raw" { fn get_word(p: U64) -> U32 = "load32"; }\n', b"requires freestanding"),
        ('freestanding;\nextern fn hidden() -> U32;\nexport fn entry() -> U32 { hidden() }\n', b"explicit platform"),
        ('freestanding;\nextern "dew.raw" { fn get_word(p: U32) -> U32 = "load32"; }\n', b"invalid raw operand"),
        ('freestanding;\nextern "dew.raw" { fn grow(p: U32) -> U32 = "memory_grow"; }\n', b"unsupported"),
        ('freestanding;\nextern "dew.raw" { fn atomic(p: U64) -> U32 = "atomic_load32_release"; }\n', b"unsupported"),
        ('freestanding;\nextern "dew.address" { fn storage(p: U32) -> U64 = "buffer"; }\n', b"address"),
        ('freestanding;\nexport fn entry(n: U32, d: U32) -> U32 { n / d }\n', b"numeric_trap"),
        ('freestanding;\nfn helper() -> U32 { let a: Array<U32> = [2]; a[0] }\n'
         'export fn entry() -> U32 { helper() }\n', b"implicit checked-runtime"),
        ('freestanding;\nrecursive fn helper() -> U32 { helper() }\n'
         'export fn entry() -> U32 { helper() }\n', b"recursion"),
        ('freestanding;\nfn helper() -> U32 { entry() }\n'
         'export fn entry() -> U32 { helper() }\n', b"cycle"),
        ('freestanding;\nextern "dew.platform" { fn alias() -> U32 = "entry"; }\n'
         'export fn entry() -> U32 { alias() }\n', b"resolves back"),
        ('freestanding;\nextern "dew.raw" { fn key() -> U32 = "linux_thread_key"; }\n', b"invalid raw"),
        ('freestanding;\nextern "dew.raw" { fn g() -> U32 = "per_hart_gs_get"; }\n', b"invalid raw"),
        ('freestanding;\nextern "dew.raw" { fn g(x: U64) -> U64 = "per_hart_gs_get"; }\n', b"invalid raw"),
        ('freestanding;\nextern "dew.raw" { fn s(v: U32) -> Unit = "per_hart_gs_set"; }\n', b"invalid raw"),
        ('freestanding;\nextern "dew.raw" { fn s(v: U64) -> U64 = "per_hart_gs_set"; }\n', b"invalid raw"),
        ('freestanding;\nextern "dew.raw" { fn s() -> Unit = "per_hart_fs_set"; }\n', b"invalid raw"),
    ]
    linux_options = ("--target=x86_64", "--os=linux")
    cases = [(example, reason, linux_options) for example, reason in examples]
    thread_key = 'freestanding;\nextern "dew.raw" { fn key() -> U64 = "linux_thread_key"; }\n'
    cases.extend((thread_key, b"unsupported", options) for options in (
        ("--target=x86_64", "--os=windows"), ("--target=wasm32-wasi",),
    ))
    cases.extend((
        ('freestanding;\nextern "dew.raw" { fn g() -> U64 = "per_hart_tp_get"; }\n', b"unsupported", ("--target=x86_64", "--os=none")),
        ('freestanding;\nextern "dew.raw" { fn g() -> U64 = "per_hart_sscratch_get"; }\n', b"unsupported", ("--target=x86_64", "--os=none")),
        ('freestanding;\nextern "dew.raw" { fn g() -> U64 = "per_hart_gs_get"; }\n', b"unsupported", ("--target=riscv64", "--os=none")),
        ('freestanding;\nextern "dew.raw" { fn g() -> U64 = "per_hart_fs_get"; }\n', b"unsupported", ("--target=aarch64", "--os=none")),
        ('freestanding;\nextern "dew.raw" { fn g() -> U64 = "per_hart_tpidr_el0_get"; }\n', b"unsupported", ("--target=x86_64", "--os=none")),
        ('freestanding;\nextern "dew.raw" { fn g() -> U64 = "per_hart_tp_get"; }\n', b"unsupported", ("--target=wasm32-wasi",)),
        ('freestanding;\nextern "dew.raw" { fn g() -> U64 = "per_hart_gs_get"; }\n', b"unsupported", ("--target=wasm32-wasi",)),
    ))
    for index, (example, reason, options) in enumerate(cases):
        source = work / f"reject-{index}.input.dew"
        source.write_text(example, encoding="utf-8")
        output = work / f"reject-{index}.o"
        result = compile_unit(compiler, self_hosted, options, [source], output, check=False)
        diagnostic = (result.stdout or b"") + result.stderr
        if result.returncode == 0 or output.exists() and output.stat().st_size != 0:
            raise AssertionError(f"{source}: invalid unit was accepted")
        if self_hosted:
            if b"--> " not in diagnostic or b"^\n" not in diagnostic:
                raise AssertionError(f"{source}: no source location in {diagnostic!r}")
        elif b"line" not in diagnostic:
            raise AssertionError(f"{source}: no source location in {diagnostic!r}")
        if (not self_hosted or reason not in (b"cycle", b"address")) and reason not in diagnostic:
            raise AssertionError(f"{source}: missing dependency in {diagnostic!r}")



def check_relocations(parts, arch):
    expected = {"x86_64": {2, 4}, "aarch64": {275, 277, 283}, "riscv64": {19, 23, 24}}[arch]
    actual = {symbol_and_kind & 0xffffffff
              for _, symbol_and_kind, _ in struct.iter_unpack("<QQq", parts[".rela.text"][1])}
    if actual != expected:
        raise AssertionError(f"{arch}: unexpected relocation types {actual ^ expected}")

def check_linux(args, compiler, self_hosted, work, arch):
    has_worker = True
    sources = [FOUNDATION / name for name in ("unit.dew", "native_memory.dew", "linux.dew", "linux_services.dew", "native_scratch.dew")]
    if has_worker:
        sources.append(FOUNDATION / "linux_worker.dew")
    sources.extend((FIXTURES / "scalar_bits.dew", FIXTURES / "native_indirect.dew", FIXTURES / "linux.dew"))
    obj = work / f"linux-{arch}.o"
    compile_unit(compiler, self_hosted, (f"--target={arch}", "--os=linux"), sources, obj)
    parts = object_sections(obj.read_bytes(), MACHINES[arch])
    expected = LINUX_IMPORTS | (WORKER_IMPORTS if has_worker else set())
    actual = undefined_symbols(parts)
    if actual != expected or ".dew.extern" in parts:
        raise AssertionError(f"{obj}: unexpected dependency difference {actual ^ expected}")
    check_relocations(parts, arch)

    linux = ROOT / "runtime" / "linux"
    adapters = [linux / f"{arch}.S", linux / "compiler_io.S",
                FOUNDATION / "native_storage.S", FOUNDATION / "linux_syscalls.S"]
    if has_worker:
        adapters.append(FOUNDATION / "linux_thread.S")
    objects = [obj]
    arch_flags = ("-march=rv64imafd", "-mabi=lp64d") if arch == "riscv64" else ()
    for adapter in adapters:
        adapter_obj = work / f"{arch}-{adapter.stem}.o"
        run(args.clang, f"--target={arch}-linux-gnu", *arch_flags, "-c", adapter, "-o", adapter_obj)
        objects.append(adapter_obj)
    binary = work / f"linux-{arch}"
    run(args.lld, "-flavor", "gnu", "-static", "-o", binary, *objects)
    headers = run(args.readelf, "-lWd", binary, capture_output=True).stdout
    symbols = run(args.readelf, "-Ws", binary, capture_output=True).stdout
    check_freestanding(headers, symbols)
    if host_platform.system() == "Linux" and arch == native_host_arch():
        launcher = ()
    else:
        emulator = shutil.which(f"qemu-{arch}-static") or shutil.which(f"qemu-{arch}")
        if emulator is None:
            if args.require_emulators:
                raise RuntimeError(f"qemu-{arch} is required to execute {binary}")
            print(f"linux-{arch}: compiled and linked, execution unavailable")
            return
        launcher = (emulator, "-cpu", "max") if arch == "x86_64" else (emulator,)
    source = work / "input.dew"
    command = (*launcher, binary)
    environment = {**os.environ, "DEW_FOUNDATION_VERIFY": "1"}
    verify_process((*command, source), 0, b"foundation ok\n", env=environment)
    verify_process((*command, source, "trap"), 70, stderr=b"trap: assertion failed\n")
    verify_process((*command, work / "missing.dew"), 11, env=environment)
    short = work / "short.dew"
    short.write_bytes(b"abc")
    verify_process((*command, short), 12, env=environment)
    del environment["DEW_FOUNDATION_VERIFY"]
    verify_process((*command, source), 19, env=environment)
    print(f"linux-{arch}: compiled, linked and executed ({'QEMU' if launcher else 'native'})")



def verify_desktop_process(command, work):
    source = work / "source café 🙂.dew"
    source.write_bytes(b"freestanding;\n")
    short = work / "short.dew"
    short.write_bytes(b"abc")
    environment = {**os.environ, "DEW_FOUNDATION_VERIFY": "1"}
    verify_process((*command, source), 0, b"foundation ok\n", env=environment)
    verify_process((*command, work / "missing.dew"), 7, env=environment)
    verify_process((*command, short), 7, env=environment)
    verify_process(command, 2, env=environment)
    verify_process((*command, source, "extra"), 2, env=environment)
    del environment["DEW_FOUNDATION_VERIFY"]
    verify_process((*command, source), 19, env=environment)


def link_macos(clang, triple, sdk, objects, output):
    run(*clang, f"--target={triple}", "-isysroot", sdk, "-fsyntax-only",
        FIXTURES / "macos_layout_probe.c")
    run(*clang, f"--target={triple}", "-isysroot", sdk, "-nostdlib",
        "-lSystem", *objects, "-o", output)


def verify_desktop_artifacts(platform, artifacts, work):
    host, arch = platform.split("-")
    native_system = "Darwin" if host == "macos" else "Windows"
    if host_platform.system() != native_system or arch != native_host_arch():
        raise RuntimeError(f"{platform} requires its matching native runner")
    if host == "macos":
        sdk = run("xcrun", "--sdk", "macosx", "--show-sdk-path", capture_output=True, text=True).stdout.strip()
        objects = [artifacts / f"{platform}-{tag}.obj" for tag in ("program", "abi", "storage")]
        binary = work / platform
        link_macos(("xcrun", "--sdk", "macosx", "clang"), f"{arch}-apple-macos12", sdk, objects, binary)
    else:
        binary = artifacts / f"{platform}.exe"
    verify_desktop_process((binary,), work)
    print(f"{platform}: native platform checks passed")


def check_desktop(args, compiler, self_hosted, work, platform):
    host, arch = platform.split("-")
    macho = host == "macos"
    triple = f"{arch}-apple-macos12" if macho else f"{arch}-windows-gnu"
    sources = [FOUNDATION / name for name in ("unit.dew", "native_memory.dew", f"{host}_platform.dew",
                                               f"{host}.dew", "native_scratch.dew")]
    if not macho:
        sources.append(FOUNDATION / "windows_arguments.dew")
    sources.extend((FIXTURES / "scalar_bits.dew", FIXTURES / "native_indirect.dew", FIXTURES / "desktop.dew"))
    elf = work / f"{platform}.o"
    compile_unit(compiler, self_hosted, (f"--target={arch}", f"--os={host}"), sources, elf)
    data = elf.read_bytes()
    parts = object_sections(data, MACHINES[arch])
    if ".dew.extern" in parts or undefined_symbols(parts) & {"dd_mark", "dd_restore", "dd_enter", "dd_leave"}:
        raise AssertionError(f"{elf}: runtime or package dependencies leaked into the foundation")
    check_relocations(parts, arch)
    asm = work / f"{platform}.s"
    asm.write_text("\n".join(translated_assembly(data, MACHINES[arch], host, runtime_unit=True)) + "\n")
    adapter = FOUNDATION / ("macos_entry.S" if macho else "windows_abi.S")
    objects = []
    for source, tag in ((asm, "program"), (adapter, "abi"), (FOUNDATION / "native_storage.S", "storage")):
        obj = work / f"{platform}-{tag}.obj"
        run(args.clang, f"--target={triple}", "-c", source, "-o", obj)
        objects.append(obj)
    if macho:
        if args.macos_sdk is None:
            print(f"{platform}: compiled and translated to Mach-O, SDK link and execution unavailable")
            return
        binary = work / platform
        link_macos((args.clang,), triple, args.macos_sdk, objects, binary)
        if host_platform.system() == "Darwin" and arch == native_host_arch():
            verify_desktop_process((binary,), work)
            print(f"{platform}: compiled, linked and executed")
        else:
            print(f"{platform}: compiled and linked, execution unavailable")
        return

    library = work / f"{platform}-kernel32.lib"
    run(args.llvm_dlltool, "-m", "arm64" if arch == "aarch64" else "i386:x86-64",
        "-d", FOUNDATION / "kernel32.def", "-l", library)
    binary = work / f"{platform}.exe"
    run(args.lld, "-flavor", "link", "/entry:mainCRTStartup", "/subsystem:console",
        "/nodefaultlib", f"/out:{binary}", *objects, library)
    image = run(args.llvm_readobj, "--coff-imports", binary, capture_output=True, text=True).stdout
    names = [line.split(": ", 1)[1].lower() for line in image.splitlines() if line.strip().startswith("Name: ")]
    if names != ["kernel32.dll"]:
        raise AssertionError(f"{binary}: unexpected DLL imports {names}")
    if args.wine and arch == "x86_64":
        verify_desktop_process((args.wine, binary), work)
        print(f"{platform}: compiled, linked and executed (Wine)")
    else:
        print(f"{platform}: compiled and linked, execution unavailable")

def check_wasm(args, compiler, self_hosted, work, facet):
    # Only verification uses the Python engine. WASI itself runs under the CLI.
    import wasmtime

    profile = "facet" if facet else "wasi"
    target = "wasm32-unknown" if facet else "wasm32-wasi"
    core = work / f"{profile}-core.wasm"
    sources = [FOUNDATION / "unit.dew", FOUNDATION / "wasm.dew"]
    if not facet:
        sources.append(FOUNDATION / "wasi.dew")
    sources.extend((FIXTURES / "scalar_bits.dew", FIXTURES / "wasm.dew"))
    compile_unit(compiler, self_hosted, (f"--target={target}", f"--os={profile}"), sources, core)
    raw_imports = set(imports(core.read_bytes()))
    expected = {("os", "write_chunk", 0)}
    if not facet:
        wasi_fields = {
            "args_sizes_get", "args_get", "fd_prestat_get", "fd_filestat_get",
            "fd_pread", "fd_close", "clock_time_get", "random_get",
        }
        expected |= {("source", "open_read", 0)}
        expected |= {("wasi_snapshot_preview1", field, 0) for field in wasi_fields}
    if raw_imports != expected:
        raise AssertionError(f"{core}: unexpected imports {raw_imports ^ expected}")

    wiring = [(ROOT / "runtime" / "wasm" / f"{profile}.wat", "os"),
              (FOUNDATION / "wasm_command.wat", "command")]
    if not facet:
        wiring.append((FOUNDATION / "wasi_input.wat", "source"))
    command = [args.wasm_merge, core, "rt"]
    for source, namespace in wiring:
        adapter = work / f"{profile}-{namespace}.wasm"
        run(args.wat2wasm, source, "-o", adapter)
        command.extend((adapter, namespace))
    linked = work / f"{profile}.wasm"
    run(*command, "--enable-multimemory", "--enable-bulk-memory", "--enable-multivalue", "-o", linked)
    data = linked.read_bytes()
    check_command(data, {})
    public = next(exports(payload) for number, payload in sections(data) if number == 7)
    if ("$application", 2, 1) not in set(public):
        raise AssertionError("application memory must remain distinct from host I/O memory 0")
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    engine = wasmtime.Engine(config)
    module = wasmtime.Module(engine, data)
    if facet:
        from check_wasm_runtime import run_facet
        if run_facet(engine, module) != (0, b"foundation ok\n", b""):
            raise AssertionError("Facet command failed")
    else:
        verify_process((args.wasmtime, "run", "--dir", work, linked, "input.dew"), 0, b"foundation ok\n")

    # Check that an unused raw load still faults. Also script an interrupted
    # write followed by short progress without relying on host timing.
    core_module = wasmtime.Module.from_file(engine, str(core))
    store = wasmtime.Store(engine)
    linker = wasmtime.Linker(engine)
    i32 = wasmtime.ValType.i32()
    chunks = []
    stalled = False

    def write(caller, fd, vector, written):
        assert fd == 1
        memory = caller["memory"]
        record = memory.read(caller, vector, vector + 8)
        start = int.from_bytes(record[:4], "little")
        count = int.from_bytes(record[4:], "little")
        if stalled:
            return 0
        if not chunks:
            chunks.append(b"")
            return 1
        count = min(3, count)
        chunks.append(bytes(memory.read(caller, start, start + count)))
        memory.write(caller, count.to_bytes(4, "little"), written)
        return 0

    linker.define_func("os", "write_chunk", wasmtime.FuncType([i32] * 3, [i32]), write, access_caller=True)
    if not facet:
        for binding in core_module.imports:
            if binding.module != "os":
                linker.define_func(binding.module, binding.name, binding.type, lambda *_: 44)
    instance = linker.instantiate(store, core_module).exports(store)
    if instance["foundation_constant"](store, 7) != -(1 << 63):
        raise AssertionError("freestanding constant export failed")
    for entry, message in (("foundation_oob", "out of bounds memory access"),
                           ("foundation_hardware", "unreachable")):
        try:
            instance[entry](store)
        except wasmtime.Trap as error:
            if message not in str(error):
                raise
        else:
            raise AssertionError(f"{entry} did not trap")
    if facet:
        if instance["foundation_command"](store) != 0 or b"".join(chunks) != b"foundation ok\n":
            raise AssertionError(f"write retry failed: {chunks}")
        stalled = True
        fresh = linker.instantiate(store, core_module).exports(store)
        if fresh["foundation_command"](store) != 7:
            raise AssertionError("write with zero progress did not fail")
    print(f"wasm32-{profile}: compiled, linked and executed")



def check_component(args, compiler, self_hosted, work):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(15)
        port = listener.getsockname()[1]
        source = work / "socket-input.dew"
        source.write_text((FIXTURES / "socket.dew").read_text().replace("FOUNDATION_TEST_PORT", str(port)))
        sources = [FOUNDATION / name for name in ("unit.dew", "wasm.dew", "wasm_socket.dew")] + [source]
        raw = work / "socket-core.wasm"
        compile_unit(compiler, self_hosted, ("--target=wasm32-wasi",), sources, raw)
        wiring = [(ROOT / "runtime" / "wasm" / "wasi.wat", "os"),
                  (FOUNDATION / "wasm_command.wat", "command"),
                  (FOUNDATION / "socket_abi.wat", "socket_abi")]
        command = [args.wasm_merge, raw, "rt"]
        for adapter, namespace in wiring:
            binary = work / f"socket-{namespace}.wasm"
            run(args.wat2wasm, adapter, "-o", binary)
            command.extend((binary, namespace))
        linked = work / "socket-linked.wasm"
        run(*command, "--enable-multimemory", "--enable-bulk-memory", "-o", linked)
        data = linked.read_bytes()
        check_command(data, {})
        host_imports = set(imports(data))
        for service in ("start-connect", "start-bind"):
            if ("wasi:sockets/tcp@0.2.0", f"[method]tcp-socket.{service}", 0) not in host_imports:
                raise AssertionError(f"missing canonical ABI import {service}")
        if any(namespace == "socket_abi" for namespace, _, _ in host_imports):
            raise AssertionError("socket adapter was not resolved")
        keep = {"_start", "memory", "cabi_realloc"}
        linked.write_bytes(replace_exports(data, lambda name, _: name if name in keep else None))
        embedded = work / "socket-embedded.wasm"
        run(args.wasm_tools, "component", "embed", ROOT / "runtime" / "wasm" / "sockets-wit",
            linked, "-o", embedded)
        component = work / "socket-component.wasm"
        run(args.wasm_tools, "component", "new", embedded, "--adapt",
            f"wasi_snapshot_preview1={args.wasi_adapter}", "--realloc-via-memory-grow", "-o", component)
        run(args.wasm_tools, "validate", component)

        def serve():
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(10)
                connection.sendall(b"*")
                return connection.recv(1)

        with ThreadPoolExecutor(max_workers=1) as pool:
            echoed = pool.submit(serve)
            verify_process((args.wasmtime, "run", "-W", "multi-memory=y",
                            "-S", "inherit-network=y", component), 0)
            if echoed.result() != b"*":
                raise AssertionError("component did not send the byte back through its output stream")
        print("wasm32-wasi component: linked, validated and exchanged bytes over a WASI 0.2 socket")

def verify(args, work):
    entry = work / "input.dew"
    entry.write_bytes(b"freestanding;\n")
    compiler = args.dew_compiler
    check_rejections(compiler, True, work)
    for arch in MACHINES:
        check_linux(args, compiler, True, work, arch)
    check_wasm(args, compiler, True, work, False)
    check_wasm(args, compiler, True, work, True)
    if args.wasi_adapter:
        check_component(args, compiler, True, work)
    for platform in args.desktop:
        check_desktop(args, compiler, True, work, platform)
    if "windows-x86_64" in args.desktop and native_host_arch() == "x86_64" and host_platform.system() == "Linux":
        binary = work / "windows-x86_64-abi"
        run(args.clang, "-O2", "-Wall", "-Wextra", "-Werror", "-Wl,--gc-sections", "-o", binary,
            FIXTURES / "windows_abi_probe.c", FIXTURES / "windows_abi_probe.S", FOUNDATION / "windows_abi.S")
        verify_process((binary,), 0)
        print("windows-x86_64: stack arguments and callback preservation passed with a local ABI probe")
        arguments = work / "windows-argv.o"
        sources = [FOUNDATION / name for name in ("unit.dew", "native_memory.dew", "windows_arguments.dew")]
        compile_unit(compiler, True, ("--target=x86_64", "--os=windows"), sources, arguments)
        parser = work / "windows-argv"
        run(args.clang, "-O2", "-Wall", "-Wextra", "-Werror", "-o", parser,
            FIXTURES / "windows_arguments_probe.c", arguments)
        verify_process((parser,), 0)
        print("windows-x86_64: Windows quoting, UTF-8 and unpaired UTF-16 surrogate probes passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dew-compiler", type=lambda name: Path(name).resolve(),
                        default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--output", type=lambda name: Path(name).resolve())
    parser.add_argument("--require-no-zig", action="store_true")
    parser.add_argument("--require-emulators", action="store_true")
    parser.add_argument("--desktop", nargs="+", default=[], choices=DESKTOP_TARGETS)
    parser.add_argument("--verify-desktop", nargs=2, metavar=("TARGET", "ARTIFACTS"),
                        help="link macOS objects if applicable and run existing artifacts on their native host")
    parser.add_argument("--macos-sdk", type=Path)
    parser.add_argument("--wine")
    parser.add_argument("--wasi-adapter", type=lambda name: Path(name).resolve(),
                        help="WASI Preview 1 command adapter for the socket component test")
    for name, default in (("clang", "clang"), ("lld", "lld"),
                          ("readelf", "readelf"), ("wat2wasm", "wat2wasm"),
                          ("wasm-merge", "wasm-merge"), ("wasmtime", "wasmtime"),
                          ("llvm-dlltool", "llvm-dlltool"), ("llvm-readobj", "llvm-readobj"),
                          ("wasm-tools", "wasm-tools")):
        parser.add_argument(f"--{name}", default=os.environ.get(name.upper().replace("-", "_"), default))
    args = parser.parse_args()
    if args.verify_desktop:
        target, artifacts = args.verify_desktop
        if target not in DESKTOP_TARGETS:
            parser.error(f"unknown desktop target: {target}")
        with tempfile.TemporaryDirectory(prefix="dewdrop-desktop-") as directory:
            verify_desktop_artifacts(target, Path(artifacts).resolve(), Path(directory))
        return
    if args.require_no_zig and shutil.which("zig"):
        parser.error("--require-no-zig requires Zig absent from PATH")
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
        verify(args, args.output)
    else:
        with tempfile.TemporaryDirectory(prefix="dewdrop-foundation-") as directory:
            verify(args, Path(directory))


if __name__ == "__main__":
    main()
