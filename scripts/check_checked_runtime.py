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
from check_wasm_runtime import EXPECTED, run_facet, run_wasi
from native_link import assemble_linux, check_freestanding
from self_host_matrix import native_host_arch


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
LINUX_PROBES = ("hard_slice.dw", "growable-arrays.dew", "review-regressions.dew")
BYTE_PROBES = ("checked/utf8.dew", "checked/codec-ranges.dew", "checked/json_edges.dew")
REFERENCE_PROBE = "checked/reference-lifetime.dew"
TRAP = b"trap: assertion failed\n"
EXPIRED = b"trap: expired array reference\n"


def execute(*args, capture=False):
    return subprocess.run(args, check=True, cwd=ROOT, capture_output=capture, timeout=120).stdout


def compile_application(args, fixture, target, output):
    execute(args.bootstrap, f"-Dtarget={target}", FIXTURES / fixture, output)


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
        hard = name == "hard_slice"
        variants = ((), ("-Dvectors_enabled=false",)) if name == "utf8" else ((),)
        for number, variant in enumerate(variants):
            executable = subdir / f"program-{number}"
            options = ("--fixture-host",) if hard else ()
            if fixture == REFERENCE_PROBE:
                (host,) = assemble_linux(args.clang, target, subdir, (FIXTURES / "checked/reference-lifetime.c",))
                options += ("--link-object", host)
            execute(sys.executable, ROOT / "scripts/link_native.py", f"linux-{target}", obj,
                    executable, "--clang", args.clang, "--lld", args.lld, *runtime, *options, *variant)
            check_freestanding(execute(args.readelf, "-lWd", executable, capture=True),
                               execute(args.readelf, "-Ws", executable, capture=True))
            if emulator is None:
                continue
            launcher = emulator
            if target == "riscv64" and not variant:
                launcher += ("-cpu", "rv64,v=true,vlen=128,vext_spec=v1.0")
            command = (*launcher, executable)
            verify_process(command, 0 if hard or fixture == REFERENCE_PROBE else 42, EXPECTED if hard else b"")
            if hard:
                for mode in ("trap", "callback-trap"):
                    verify_process((*command, mode), 70, stderr=TRAP)
                verify_process((*command, "--stats"), 0, EXPECTED,
                               b"root live 196672 B, committed 327680 B, reserved 327680 B, scratch extents 66048 B\n")
            if fixture == REFERENCE_PROBE:
                for mode in ("trap", "callback-trap"):
                    verify_process((*command, mode), 70, stderr=EXPIRED)
    return f"linux-{target}: compiled and linked" + (", executed" if emulator is not None else "")


def check_native(args, work, runtime):
    for target in ("x86_64", "aarch64", "riscv64"):
        print(check_native_target(args, work, runtime, target), flush=True)


def check_wasm(args, work, runtime):
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    engine = wasmtime.Engine(config)

    def build(fixture, *options, engine=engine):
        name = Path(fixture).stem
        raw = work / f"{name}.wasm"
        linked = work / f"{name}-command.wasm"
        compile_application(args, fixture, "wasm32-wasi", raw)
        execute(sys.executable, ROOT / "scripts/link_wasm.py", raw, linked, *runtime, *options)
        return wasmtime.Module.from_file(engine, linked)

    wasi = build("hard_slice.dw", "--fixture-host")
    facet = build("hard_slice.dw", "--fixture-host", "--facet")
    for run, module in ((lambda mod, mode: run_wasi(engine, mod, work, mode), wasi),
                        (lambda mod, mode: run_facet(engine, mod, mode), facet)):
        assert run(module, 0) == (0, EXPECTED, b"")
        for mode in (1, 2):
            assert run(module, mode) == (70, b"", TRAP)
    for fixture in ("growable-arrays.dew", *BYTE_PROBES):
        assert run_wasi(engine, build(fixture), work) == (42, b"", b"")
    references = build(REFERENCE_PROBE, "--fixture-host")
    assert run_wasi(engine, references, work) == (0, b"", b"")
    for mode in (1, 2):
        assert run_wasi(engine, references, work, mode) == (70, b"", EXPIRED)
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
    parser.add_argument("--bootstrap", type=lambda path: Path(path).resolve(), required=True)
    parser.add_argument("--dew", type=lambda path: Path(path).resolve())
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--readelf", default=os.environ.get("READELF", "readelf"))
    parser.add_argument("--require-emulators", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-serial-") as directory:
        work = Path(directory)
        wasm_work = work / "wasm"
        wasm_work.mkdir()
        runtime = ("--runtime-dew", args.dew) if args.dew else ("--runtime-bootstrap", args.bootstrap)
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
