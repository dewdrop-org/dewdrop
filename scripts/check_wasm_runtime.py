"""Exercise the linked WASI and Facet command profiles under Wasmtime."""

if not __debug__:
    raise SystemExit("check_wasm_runtime.py requires assertions; do not run Python with -O")

import argparse
import os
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
TRAP_REASON_ASSERT = 38
TRAP_REASON_DIV = 34
TRAP_FAULT_MAGIC = 0x54574544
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


def read_fault_record(store, exports):
    memory = exports["memory"]
    raw = bytes(memory.read(store, 256, 288))
    fields = tuple(int.from_bytes(raw[i:i + 4], "little") for i in range(0, 32, 4))
    magic, reason, status, msg_addr, msg_len, context_addr, trap_count, first_reason = fields
    msg = b""
    if magic == TRAP_FAULT_MAGIC and msg_len and msg_addr + msg_len <= memory.data_len(store):
        msg = bytes(memory.read(store, msg_addr, msg_addr + msg_len))
    return {
        "magic": magic,
        "reason": reason,
        "status": status,
        "msg_addr": msg_addr,
        "msg_len": msg_len,
        "context_addr": context_addr,
        "trap_count": trap_count,
        "first_reason": first_reason,
        "msg": msg,
    }


def run_facet(engine, module, mode=0, *, return_fault=False):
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
    if return_fault:
        return result, bytes(streams[12]), bytes(streams[34]), read_fault_record(store, exports)
    return result, bytes(streams[12]), bytes(streams[34])


def run_wasi(engine, module, directory, mode=0, *, return_fault=False):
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
    if return_fault:
        return result, stdout.read_bytes(), stderr.read_bytes(), read_fault_record(store, exports)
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
            subprocess.run((compiler, f"--target={target}", source), check=True, stdout=stream)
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
    for run, module in ((lambda mod, mode: run_wasi(engine, mod, directory, mode, return_fault=True), wasi),
                        (lambda mod, mode: run_facet(engine, mod, mode, return_fault=True), facet)):
        rc0, out0, err0, fault0 = run(module, 0)
        assert (rc0, out0, err0) == (0, b"", b"")
        assert fault0["magic"] == 0 and fault0["trap_count"] == 0

        rc1, out1, err1, fault1 = run(module, 1)
        assert (rc1, out1, err1) == (70, b"", TRAP_ASSERT)
        assert (fault1["magic"] == TRAP_FAULT_MAGIC and fault1["reason"] == TRAP_REASON_ASSERT and
                fault1["first_reason"] == TRAP_REASON_ASSERT and fault1["status"] == 70 and
                fault1["trap_count"] == 1 and fault1["context_addr"] != 0 and fault1["msg"] == TRAP_ASSERT), fault1

        rc2, out2, err2, fault2 = run(module, 2)
        assert (rc2, out2, err2) == (70, b"", TRAP_DIV)
        assert (fault2["magic"] == TRAP_FAULT_MAGIC and fault2["reason"] == TRAP_REASON_DIV and
                fault2["first_reason"] == TRAP_REASON_DIV and fault2["status"] == 70 and
                fault2["trap_count"] == 1 and fault2["context_addr"] != 0 and fault2["msg"] == TRAP_DIV), fault2
    assert run_wasi(engine, build(ROOT / "fixtures" / "self-host-native.dew", "self-host-native"), directory) == (0, b"", b"")
    for fixture in ("simd-loops.dew", "simd-first-class-ops.dew", "growable-arrays.dew",
                    "shared-mid-end-opts.dew", "shared-mid-end-simd.dew", "checked/utf8.dew",
                    "sweep3-cross-parity.dew"):
        module = build(ROOT / "fixtures" / fixture, Path(fixture).stem)
        assert run_wasi(engine, module, directory) == (42, b"", b"")

    # Sweep #3 Mandatory Bug #3: checked Wasm OP_STACK_ALLOCA (stdlib/crypto.dew SHA-256 + BLAKE3)
    # must compile, link cleanly with wasm-merge, restore $__host_sp across iterations, and compute exact digests.
    crypto_src = directory / "sweep3-wasm-crypto.dew"
    crypto_src.write_text(
        'pub fn main() -> U32 {\n'
        '    let data: Array<U8> = [97u8, 98u8, 99u8];\n'
        '    var iter = 0u32;\n'
        '    while iter < 32u32 {\n'
        '        let hex: Array<U8> = [];\n'
        '        sha256_hex(&data, &hex);\n'
        '        if !bytes_buf_eq_str(&hex, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad") { return 1u32; }\n'
        '        let digest: Array<U8> = [];\n'
        '        blake3(&data, &digest);\n'
        '        if digest.length != 32u32 || digest[0u32] != 0x64u8 { return 2u32; }\n'
        '        iter = iter + 1u32;\n'
        '    }\n'
        '    42u32\n'
        '}\n',
        encoding="utf-8",
    )
    crypto_out = directory / "sweep3-wasm-crypto.wasm"
    subprocess.run(
        [sys.executable, str(ROOT / "dew"), "build", "--target=wasm32-wasi",
         "-o", str(crypto_out), str(crypto_src)],
        check=True,
        env={**os.environ, "DEW_COMPILER": str(args.compiler.resolve()), "DEW_USE_PYTHON_CLI": "1"},
    )
    assert run_wasi(engine, wasmtime.Module.from_file(engine, str(crypto_out)), directory) == (42, b"", b"")

    # Sweep #3 [A5-2]: erase_newtypes must erase OP_DEBUG kind 8 type IDs so --opt=debug --debug-info=full
    # validates cleanly on Wasm for U64/F64 thin newtypes.
    nt_dbg_src = directory / "sweep3-newtype-debug.dew"
    nt_dbg_src.write_text(
        'enum Hash64 { Hash64(U64) }\n'
        'pub fn main() -> U32 {\n'
        '    let h = Hash64::Hash64(42u64);\n'
        '    let v = match h { Hash64(x) => x };\n'
        '    u32_low(v)\n'
        '}\n',
        encoding="utf-8",
    )
    nt_dbg_raw = directory / "sweep3-newtype-debug.raw.wasm"
    nt_dbg_raw.write_bytes(subprocess.run(
        [str(args.compiler), "--target=wasm32-wasi", "--opt=debug", "--debug-info=full", str(nt_dbg_src)],
        check=True, capture_output=True,
    ).stdout)
    nt_dbg_linked = directory / "sweep3-newtype-debug.wasm"
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "link_wasm.py"),
         str(nt_dbg_raw), str(nt_dbg_linked), "--runtime-dew", str(args.compiler)],
        check=True,
    )
    assert run_wasi(engine, wasmtime.Module.from_file(engine, str(nt_dbg_linked)), directory) == (42, b"", b"")

    # First-class 128-bit packed loads/stores must trap cleanly on OOB and U32 wraparound under WASI.
    packed_oob_src = directory / "simd-packed-oob.dew"
    packed_oob_src.write_text(
        "export fn run(mode: U32) -> U32 {\n"
        "  if mode == 1u32 { let a: Array<F64> = [1.0, 2.0]; let _ = simd_load_f64x2(a, black_box(1u32)); return 0u32; }\n"
        "  if mode == 2u32 { let a: Array<U32> = [1u32, 2u32, 3u32]; simd_store_u32x4(a, black_box(0u32), simd_splat<U32x4>(9u32)); return 0u32; }\n"
        "  if mode == 3u32 { let a: Array<U8> = [0u8,1u8,2u8,3u8,4u8,5u8,6u8,7u8,8u8,9u8,10u8,11u8,12u8,13u8,14u8,15u8,16u8]; let _ = simd_load_u8x16(a, black_box(0xFFFFFFF0u32)); return 0u32; }\n"
        "  42u32\n"
        "}\n",
        encoding="utf-8",
    )
    packed_oob_mod = build(packed_oob_src, "simd-packed-oob", fixture_host=True)
    for oob_mode in (1, 2, 3):
        rc_oob, out_oob, err_oob = run_wasi(engine, packed_oob_mod, directory, oob_mode)
        assert rc_oob == 70 and not out_oob and b"bounds" in err_oob, (oob_mode, rc_oob, out_oob, err_oob)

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
