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

EXPECTED = bytes.fromhex((ROOT / "fixtures" / "hard_slice.hex").read_text())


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
    assert isinstance(result, int) and calls > 1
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

    def build(fixture, facet=False, fixture_host=False):
        source = ROOT / "fixtures" / fixture
        raw = directory / f"{fixture}.wasm"
        final = directory / f"{fixture}.command.wasm"
        target = "wasm32-unknown" if facet else "wasm32-wasi"
        subprocess.run((args.compiler, f"-Dtarget={target}", source, raw), check=True, stdout=subprocess.DEVNULL)
        command = [sys.executable, ROOT / "scripts" / "link_wasm.py", "--zig", args.zig, raw, final]
        if facet:
            command.append("--facet")
        if fixture_host:
            command.append("--fixture-host")
        subprocess.run(command, check=True)
        return wasmtime.Module.from_file(engine, final)

    wasi = build("hard_slice.dw", fixture_host=True)
    facet = build("hard_slice.dw", facet=True, fixture_host=True)
    for run, module in ((lambda mod, mode: run_wasi(engine, mod, directory, mode), wasi),
                        (lambda mod, mode: run_facet(engine, mod, mode), facet)):
        assert run(module, 0) == (0, EXPECTED, b"")
        for mode in (1, 2):
            code, out, err = run(module, mode)
            assert (code, out, err) == (70, b"", b"trap: assertion failed\n")
    for fixture in ("review-regressions.dew", "simd-loops.dew", "growable-arrays.dew"):
        module = build(fixture)
        assert run_wasi(engine, module, directory) == (42, b"", b"")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=ROOT / "build" / "dewdrop")
    parser.add_argument("--zig", default="zig")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-wasm-check-") as temporary:
        check(args, Path(temporary))
    print("WASI and Facet commands passed under Wasmtime")


if __name__ == "__main__":
    main()
