"""Exercise ordinary checked applications linked to the Dew serial runtime."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import wasmtime

from check_foundation import verify_process
from check_wasm_runtime import TRAP_ASSERT, TRAP_DIV, WASM_COMMAND_PROBE, run_facet, run_wasi
from native_link import assemble_linux, check_freestanding
from self_host_matrix import native_host_arch


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
LINUX_PROBES = ("self-host-native.dew", "growable-arrays.dew")
BYTE_PROBES = ("checked/utf8.dew", "checked/codec-ranges.dew", "checked/json_edges.dew", "checked/general_arrays_and_structs.dew")
GENERAL_ARRAYS_PROBE = "checked/general_arrays_and_structs.dew"
REFERENCE_PROBE = "checked/reference-lifetime.dew"
DIV_ZERO_TRAP = b"trap: division by zero\n"
SIGNED_OVERFLOW_TRAP = b"trap: signed division overflow\n"
OOB_TRAP = b"trap: array index out of bounds\n"
SCRATCH_EXHAUSTED_TRAP = b"trap: scratch capacity exhausted\n"
EXPIRED = b"trap: expired array reference\n"
NEGATIVE_ARRAY_STRUCT_CASES = (
    ("nested-array", "fn f(xs: Array<Array<U32>>) -> U32 { xs.length }\n"),
    ("array-of-array-struct", "struct G { a: Array<U32>; } fn f(xs: Array<G>) -> U32 { xs.length }\n"),
    ("array-of-array-view", "fn f(xs: Array<Ref<Array<U32>>>) -> U32 { xs.length }\n"),
    ("array-of-native-struct", "#repr(C)\nstruct N { x: U32; }\nfn f(xs: Array<N>) -> U32 { xs.length }\n"),
    ("array-of-v128", "fn f(xs: Array<V128>) -> U32 { xs.length }\n"),
    ("native-struct-with-array", "#repr(C)\nstruct BadNative { xs: Array<U32>; }\nfn f() -> U32 { 0u32 }\n"),
    ("enum-with-array", "enum BadEnum { A(Array<U32>); B; }\nfn f() -> U32 { 0u32 }\n"),
    ("tuple-with-array", "fn f(t: (Array<U32>, U32)) -> U32 { 0u32 }\n"),
    ("borrow-agg-array-elem", "struct P { x: U32; }\nfn f() -> U32 { let pts: Array<P> = [P::{ x: 1u32 }]; let _ = &pts[0u32]; 0u32 }\n"),
    ("assign-immut-array-field", "struct G { edges: Array<U32>; }\nfn f() -> U32 { let g = G::{ edges: [1u32] }; g.edges = [2u32]; 0u32 }\n"),
    ("array-of-newtype-array-struct", "struct Bag { xs: Array<U32>; }\nenum BagWrap { Wrap(Bag); }\nstruct Outer { w: BagWrap; }\nfn f(xs: Array<Outer>) -> U32 { xs.length }\n"),
    ("enum-of-newtype-array-struct", "struct Bag { xs: Array<U32>; }\nenum BagWrap { Wrap(Bag); }\nenum BadE { A(BagWrap); B; }\nfn f() -> U32 { 0u32 }\n"),
    ("native-of-newtype-array-struct", "struct Bag { xs: Array<U32>; }\nenum BagWrap { Wrap(Bag); }\n#repr(C)\nstruct BadN { w: BagWrap; }\nfn f() -> U32 { 0u32 }\n"),
)


def execute(*args, capture=False):
    return subprocess.run(args, check=True, cwd=ROOT, capture_output=capture, timeout=120).stdout


def compile_application(args, fixture, target, output):
    source = fixture if isinstance(fixture, Path) else FIXTURES / fixture
    with output.open("wb") as stream:
        subprocess.run((args.dew, f"-Dtarget={target}", source),
                       check=True, cwd=ROOT, stdout=stream, timeout=120)


def check_native_target(args, work, runtime, target):
    emulator = ()
    if target != native_host_arch():
        qemu = shutil.which(f"qemu-{target}") or shutil.which(f"qemu-{target}-static")
        if not qemu and args.require_emulators:
            raise RuntimeError(f"missing QEMU for {target}")
        emulator = None if not qemu else ((qemu, "-cpu", "max") if target == "x86_64" else (qemu,))
    for fixture in (*LINUX_PROBES, *BYTE_PROBES, REFERENCE_PROBE):
        name = Path(fixture).stem
        subdir = work / f"{target}-{name}"
        subdir.mkdir()
        obj = subdir / "application.o"
        compile_application(args, fixture, target, obj)
        is_native_probe = fixture == "self-host-native.dew"
        variants = ((), ("-Dvectors_enabled=false",)) if name == "utf8" else ((),)
        for number, variant in enumerate(variants):
            executable = subdir / f"program-{number}"
            options = ()
            if fixture == REFERENCE_PROBE:
                (host,) = assemble_linux(args.clang, target, subdir, (FIXTURES / "checked/reference-lifetime.c",))
                options += ("--link-object", host)
            from native_link import dewlink_command
            execute(*dewlink_command(f"linux-{target}", obj, executable,
                                     "--clang", args.clang, "--lld", args.lld, *runtime, *options, *variant))
            check_freestanding(execute(args.readelf, "-lWd", executable, capture=True),
                               execute(args.readelf, "-Ws", executable, capture=True))
            if emulator is None:
                continue
            launcher = emulator
            if target == "riscv64" and not variant:
                launcher += ("-cpu", "rv64,v=true,vlen=128,vext_spec=v1.0")
            command = (*launcher, executable)
            verify_process(command, 0 if is_native_probe or fixture in (REFERENCE_PROBE, GENERAL_ARRAYS_PROBE) else 42, b"")
            if is_native_probe:
                verify_process((*command, "trap"), 70, stderr=DIV_ZERO_TRAP)
                verify_process((*command, "callback-trap"), 70, stderr=SIGNED_OVERFLOW_TRAP)
            if fixture == REFERENCE_PROBE:
                for mode in ("trap", "callback-trap"):
                    verify_process((*command, mode), 70, stderr=EXPIRED)
            if fixture == GENERAL_ARRAYS_PROBE:
                for mode in ("trap", "callback-trap"):
                    verify_process((*command, mode), 70, stderr=OOB_TRAP)
    return f"linux-{target}: compiled and linked" + (", executed" if emulator is not None else "")


def check_native(args, work, runtime):
    for target in ("x86_64", "aarch64", "riscv64"):
        print(check_native_target(args, work, runtime, target), flush=True)


def check_wasm(args, work, runtime):
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    engine = wasmtime.Engine(config)

    def build(fixture, *options, target="wasm32-wasi", engine=engine):
        name = Path(fixture).stem
        tag = f"{name}-{'facet' if '--facet' in options else 'wasi'}"
        raw = work / f"{tag}.wasm"
        linked = work / f"{tag}-command.wasm"
        compile_application(args, fixture, target, raw)
        execute(sys.executable, ROOT / "scripts/link_wasm.py", raw, linked, *runtime, *options)
        return wasmtime.Module.from_file(engine, linked)

    probe_source = work / "command-probe.dew"
    probe_source.write_text(WASM_COMMAND_PROBE, encoding="utf-8")
    wasi_probe = build(probe_source, "--fixture-host")
    facet_probe = build(probe_source, "--fixture-host", "--facet", target="wasm32-unknown")
    for run, module in ((lambda mod, mode: run_wasi(engine, mod, work, mode), wasi_probe),
                        (lambda mod, mode: run_facet(engine, mod, mode), facet_probe)):
        assert run(module, 0) == (0, b"", b"")
        assert run(module, 1) == (70, b"", TRAP_ASSERT)
        assert run(module, 2) == (70, b"", TRAP_DIV)
    assert run_wasi(engine, build("self-host-native.dew"), work) == (0, b"", b"")
    for fixture in ("growable-arrays.dew", *BYTE_PROBES):
        mod = build(fixture, "--fixture-host") if fixture == GENERAL_ARRAYS_PROBE else build(fixture)
        expected_status = 0 if fixture == GENERAL_ARRAYS_PROBE else 42
        assert run_wasi(engine, mod, work) == (expected_status, b"", b"")
        if fixture == GENERAL_ARRAYS_PROBE:
            assert run_wasi(engine, mod, work, 1) == (70, b"", OOB_TRAP)
            assert run_wasi(engine, mod, work, 2) == (70, b"", OOB_TRAP)
            assert run_wasi(engine, mod, work, 3) == (70, b"", EXPIRED)
            assert run_wasi(engine, mod, work, 4) == (70, b"", SCRATCH_EXHAUSTED_TRAP)
    scalar_config = wasmtime.Config()
    scalar_config.wasm_multi_memory = True
    scalar_config.wasm_relaxed_simd = False
    scalar_config.wasm_simd = False
    scalar_engine = wasmtime.Engine(scalar_config)
    scalar_fixture = build("checked/utf8.dew", "-Dvectors_enabled=false", engine=scalar_engine)
    assert run_wasi(scalar_engine, scalar_fixture, work) == (42, b"", b"")
    try:
        build("checked/utf8.dew", engine=scalar_engine)
    except wasmtime.WasmtimeError as error:
        if "simd" not in str(error).lower():
            raise
    else:
        raise AssertionError("default UTF-8 runtime did not require SIMD")
    print("WASI Preview 1 and Facet: compiled, linked and executed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dew", type=lambda path: Path(path).resolve(),
                        default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--readelf", default=os.environ.get("READELF", "readelf"))
    parser.add_argument("--require-emulators", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-serial-") as directory:
        work = Path(directory)
        neg_work = work / "negative"
        neg_work.mkdir()
        for name, source in NEGATIVE_ARRAY_STRUCT_CASES:
            src_path = neg_work / f"{name}.dew"
            src_path.write_text(source, encoding="utf-8")
            res = subprocess.run((args.dew, src_path), cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            if res.returncode == 0:
                raise AssertionError(f"expected compiler rejection for negative case {name!r}")
        wasm_work = work / "wasm"
        wasm_work.mkdir()
        runtime = ("--runtime-dew", args.dew)
        targets = ("x86_64", "aarch64", "riscv64")
        workers = min(len(targets) + 1, max(1, os.cpu_count() or 4))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            native_futures = [pool.submit(check_native_target, args, work, runtime, target) for target in targets]
            wasm_future = pool.submit(check_wasm, args, wasm_work, runtime)
            for future in native_futures:
                print(future.result(), flush=True)
            wasm_future.result()


if __name__ == "__main__":
    main()
