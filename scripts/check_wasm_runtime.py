"""Exercise the linked WASI and Facet command profiles under Wasmtime."""

if not __debug__:
    raise SystemExit("check_wasm_runtime.py requires assertions; do not run Python with -O")

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

import wasmtime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))
from wasm_host import Host

TRAP_ASSERT = b"trap: assertion failed\n"
TRAP_DIV = b"trap: division by zero\n"
WASM_COMMAND_PROBE = """\
export fn run(mode: U32) -> U32 {
    if mode == 1u32 { assert(false); }
    if mode == 2u32 { return 10u32 / (mode - 2u32); }
    let xs: Array<U32> = [10u32, 32u32];
    assert(xs[0] + xs[1] == 42u32);
    0u32
}
"""


class FacetExit(Exception):
    def __init__(self, status):
        self.status = status


def run_facet(engine, module, mode=0):
    store = wasmtime.Store(engine)
    linker = wasmtime.Linker(engine)
    streams = {12: bytearray(), 34: bytearray()}
    calls = 0
    i32 = wasmtime.ValType.i32()
    i64 = wasmtime.ValType.i64()

    def write(caller, handle, memory_index, offset, length):
        nonlocal calls
        assert memory_index == 0 and handle in streams
        memory = caller["memory"]
        assert 0 <= offset <= memory.data_len(caller) and 0 < length <= memory.data_len(caller) - offset
        size = min(length, 5)
        streams[handle].extend(memory.read(caller, offset, offset + size))
        calls += 1
        return size, 0

    def finish(status):
        raise FacetExit(status)

    for name, handle in (("stdio_stdout", 12), ("stdio_stderr", 34)):
        linker.define_func("facet", name, wasmtime.FuncType([], [i32, i32]),
                           lambda fd=handle: (fd, 0))
    linker.define_func("facet", "fd_write_mem32", wasmtime.FuncType([i32] * 4, [i64, i32]),
                       write, access_caller=True)
    linker.define_func("facet", "proc_exit", wasmtime.FuncType([i32], []), finish)
    exports = linker.instantiate(store, module).exports(store)
    try:
        result = exports["$call"](store, mode) if mode else exports["_start"](store)
    except FacetExit as exit_call:
        result = exit_call.status
    assert isinstance(result, int)
    if streams[12] or streams[34]:
        assert calls > 1
    return result, bytes(streams[12]), bytes(streams[34])


def run_wasi(engine, module, directory, mode=0):
    store = wasmtime.Store(engine)
    stdout, stderr = directory / "stdout", directory / "stderr"
    wasi = wasmtime.WasiConfig()
    wasi.stdout_file = str(stdout)
    wasi.stderr_file = str(stderr)
    store.set_wasi(wasi)
    linker = wasmtime.Linker(engine)
    linker.define_wasi()
    exports = linker.instantiate(store, module).exports(store)
    try:
        result = exports["$call"](store, mode) if mode else exports["_start"](store)
    except wasmtime.ExitTrap as exit_call:
        result = exit_call.code
    return result, stdout.read_bytes(), stderr.read_bytes()


def check(args, directory):
    void_signature = wasmtime.FuncType([wasmtime.ValType.i32()], [])
    wrapped_void = Host.wrap(lambda _caller, _value: None, void_signature)
    assert wrapped_void(None, 7) is None
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    engine = wasmtime.Engine(config)
    compiler = Path(args.compiler).resolve()

    def build(source, name, facet=False, fixture_host=False):
        stem = name + ("-facet" if facet else "-wasi")
        raw = directory / f"{stem}.wasm"
        final = directory / f"{stem}.command.wasm"
        target = "wasm32-unknown" if facet else "wasm32-wasi"
        with raw.open("wb") as stream:
            subprocess.run((compiler, f"-Dtarget={target}", source), check=True, stdout=stream)
        command = [sys.executable, ROOT / "scripts" / "link_wasm.py", raw, final, "--runtime-dew", compiler]
        if facet:
            command.append("--facet")
        if fixture_host:
            command.append("--fixture-host")
        subprocess.run(command, check=True)
        return wasmtime.Module.from_file(engine, final)

    probe_source = directory / "command-probe.dew"
    probe_source.write_text(WASM_COMMAND_PROBE, encoding="utf-8")
    wasi = build(probe_source, "command-probe", fixture_host=True)
    facet = build(probe_source, "command-probe", facet=True, fixture_host=True)
    for run, module in ((lambda mod, mode: run_wasi(engine, mod, directory, mode), wasi),
                        (lambda mod, mode: run_facet(engine, mod, mode), facet)):
        assert run(module, 0) == (0, b"", b"")
        assert run(module, 1) == (70, b"", TRAP_ASSERT)
        assert run(module, 2) == (70, b"", TRAP_DIV)
    assert run_wasi(engine, build(ROOT / "fixtures" / "self-host-native.dew", "self-host-native"), directory) == (0, b"", b"")
    for fixture in ("simd-loops.dew", "growable-arrays.dew", "checked/utf8.dew"):
        module = build(ROOT / "fixtures" / fixture, Path(fixture).stem)
        assert run_wasi(engine, module, directory) == (42, b"", b"")

    # Audit #22: ds_proc_exit must forward code & 255 on WASI and Facet instead of hardcoding 1.
    for code in (0, 42):
        exit_src = directory / f"proc-exit-{code}.dew"
        exit_src.write_text(
            'extern "rt" {\n'
            '    fn proc_exit(code: I32) -> Unit = "ds_proc_exit";\n'
            '}\n'
            'pub fn main() -> I32 {\n'
            f'    proc_exit({code});\n'
            '    99\n'
            '}\n',
            encoding="utf-8",
        )
        assert run_wasi(engine, build(exit_src, f"proc-exit-{code}"), directory) == (code, b"", b"")
        assert run_facet(engine, build(exit_src, f"proc-exit-{code}", facet=True)) == (code, b"", b"")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-wasm-check-") as temporary:
        check(args, Path(temporary))
    print("WASI and Facet commands passed under Wasmtime")


if __name__ == "__main__":
    main()
