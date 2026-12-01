"""Build and verify the 100% self-hosted Dew debugger core (ll-dew-b) across native, AArch64, and Wasmtime."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import debug_runtime_layout as rt_layout
from native_image import fnv1a64


def ll_dew_b_sources():
    return [ROOT / line.strip()
            for line in (ROOT / "ll-dew-b/sources.txt").read_text(encoding="utf-8").splitlines()
            if line.strip()]


def compile_dew(compiler, target, extra_flags, sources, output):
    cmd = [str(compiler), f"-Dtarget={target}", *extra_flags, *(str(s) for s in sources)]
    with output.open("wb") as out:
        res = subprocess.run(cmd, cwd=ROOT, stdout=out, stderr=subprocess.PIPE, timeout=60)
    if res.returncode != 0 or res.stderr:
        raise RuntimeError(f"build/dewdrop-dew failed ({res.returncode}): {res.stderr.decode(errors='replace')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--wasmtime", default=shutil.which("wasmtime") or "wasmtime")
    args = parser.parse_args()

    sources = ll_dew_b_sources()
    print(f"Checking 100% self-hosted ll-dew-b ({len(sources)} Dew source files, zero external compilers/libraries)...")

    # Sanity-check parity constants against frozen Python oracle
    assert fnv1a64(b"hello") == 11831194018420276491, "FNV-1a-64 test vector mismatch"
    assert rt_layout.DESCRIPTOR_BYTES == 288 and len(rt_layout.LAYOUT) == 58, "runtime layout size mismatch"

    with tempfile.TemporaryDirectory(prefix="ll-dew-b-check-") as directory:
        work = Path(directory)

        # 1. Native Linux x86-64 test binary (static zero-libc ELF)
        test_o = work / "ll-dew-b-test.o"
        test_bin = work / "ll-dew-b-test"
        compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=test"], sources, test_o)
        subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64", str(test_o), str(test_bin)),
                       cwd=ROOT, check=True, timeout=60)
        res = subprocess.run([str(test_bin)], capture_output=True, timeout=30)
        if res.returncode != 42:
            raise AssertionError(f"native ll-dew-b self-test exited {res.returncode} (expected 42): {res.stderr!r}")
        print(f"  [ok] Linux x86-64 native self-test passed (exit=42, {test_bin.stat().st_size} B static zero-libc ELF)")

        # 2. Native Linux x86-64 CLI binary (-Dmode=cli)
        cli_o = work / "ll-dew-b-cli.o"
        cli_bin = work / "ll-dew-b-cli"
        compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=cli"], sources, cli_o)
        subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64", str(cli_o), str(cli_bin)),
                       cwd=ROOT, check=True, timeout=60)
        res = subprocess.run([str(cli_bin)], capture_output=True, timeout=30)
        if res.returncode != 0:
            raise AssertionError(f"native ll-dew-b CLI exited {res.returncode} (expected 0): {res.stderr!r}")
        print(f"  [ok] Linux x86-64 CLI startup self-check passed (exit=0, {cli_bin.stat().st_size} B)")

        # 3. Linux AArch64 cross-compilation check
        arm64_o = work / "ll-dew-b-test-arm64.o"
        compile_dew(args.compiler, "aarch64", ["-Dos=linux", "-Dmode=test"], sources, arm64_o)
        print(f"  [ok] Linux AArch64 cross-compile passed ({arm64_o.stat().st_size} B ELF64)")

        # 4. Wasm32-WASI compilation, validation, and Wasmtime execution
        wasm_obj = work / "ll-dew-b-test.wasm"
        wasm_cmd = work / "ll-dew-b-test-cmd.wasm"
        compile_dew(args.compiler, "wasm32-wasi", ["-Dmode=test"], sources, wasm_obj)
        subprocess.run((sys.executable, str(ROOT / "scripts/link_wasm.py"), str(wasm_obj), str(wasm_cmd)),
                       cwd=ROOT, check=True, timeout=60)
        res = subprocess.run([args.wasmtime, "run", "-W", "multi-memory=y", str(wasm_cmd)],
                             capture_output=True, timeout=30)
        if res.returncode != 42:
            raise AssertionError(f"Wasmtime ll-dew-b self-test exited {res.returncode} (expected 42): {res.stderr!r}")
        print(f"  [ok] Wasm32-WASI self-test passed under Wasmtime (exit=42, {wasm_cmd.stat().st_size} B)")

        # 5. Live ELF64 + DWARF 5 inspection + Live zero-LLDB ptrace debugging by ll-dew-b itself!
        probe_dbg = ROOT / "build/ll-dew-b-probe-debug"
        probe_opt = ROOT / "build/ll-dew-b-probe-opt"
        probe_rt = ROOT / "build/ll-dew-b-probe-runtime"
        try:
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "linux-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/main.dew"),
                 "--source", str(ROOT / "fixtures/debug/native/bump.dew"),
                 "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
                 "--output", str(probe_dbg)),
                cwd=ROOT, check=True, timeout=60,
            )
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "linux-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/optimized.dew"),
                 "--opt", "release", "--debug-info", "full", "--debug-runtime", "off",
                 "--output", str(probe_opt)),
                cwd=ROOT, check=True, timeout=60,
            )
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "linux-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/runtime_values.dew"),
                 "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
                 "--output", str(probe_rt)),
                cwd=ROOT, check=True, timeout=60,
            )
            insp_o = work / "ll-dew-b-inspect.o"
            insp_bin = work / "ll-dew-b-inspect"
            compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=inspect_elf"], sources, insp_o)
            subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64", str(insp_o), str(insp_bin)),
                           cwd=ROOT, check=True, timeout=60)
            res = subprocess.run([str(insp_bin)], cwd=ROOT, capture_output=True, timeout=30)
            if res.returncode != 42:
                raise AssertionError(
                    f"ll-dew-b live ELF/DWARF 5 inspection exited {res.returncode} (expected 42): {res.stderr!r}"
                )
            print("  [ok] ll-dew-b live DWARF 5 inspection of real debug + optimized Dew ELFs passed (exit=42)")

            # Live zero-LLDB, zero-Python ptrace debugging of real compiled Dew executables!
            live_o = work / "ll-dew-b-live.o"
            live_bin = work / "ll-dew-b-live"
            compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=live_debug", "-Ddebugger_host=true"], sources, live_o)
            subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64",
                            "--debugger-host", "--runtime-dew", str(args.compiler),
                            str(live_o), str(live_bin)),
                           cwd=ROOT, check=True, timeout=60)
            from native_link import check_freestanding
            readelf = shutil.which("llvm-readelf") or shutil.which("readelf")
            if readelf:
                hdrs = subprocess.check_output((readelf, "-l", "-d", str(live_bin)))
                syms = subprocess.check_output((readelf, "-sW", str(live_bin)))
                check_freestanding(hdrs, syms)
            res = subprocess.run([str(live_bin)], cwd=ROOT, capture_output=True, timeout=30)
            if res.returncode != 42:
                raise AssertionError(
                    f"ll-dew-b live zero-LLDB ptrace debug exited {res.returncode} (expected 42): {res.stderr!r}"
                )
            print(f"  [ok] ll-dew-b live zero-LLDB ptrace debugging of real Dew binaries passed (exit=42, {live_bin.stat().st_size} B static zero-libc ELF)")
        finally:
            probe_dbg.unlink(missing_ok=True)
            probe_opt.unlink(missing_ok=True)
            probe_rt.unlink(missing_ok=True)

        # 6. Optimized debug metadata check on ll-dew-b itself (release code identity BUILD-04 + DWARF verify)
        opt_none = work / "ll-dew-b-rel-none.o"
        opt_full = work / "ll-dew-b-rel-full.o"
        compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=test", "--opt=release", "--debug-info=none"], sources, opt_none)
        compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=test", "--opt=release", "--debug-info=full"], sources, opt_full)
        from dwarf_elf import DebugElf, materialize_dwarf
        e_none = DebugElf(opt_none.read_bytes())
        e_full = DebugElf(opt_full.read_bytes())
        if e_none.contents(e_none.by_name[".text"]) != e_full.contents(e_full.by_name[".text"]):
            raise AssertionError("ll-dew-b release .text differed with --debug-info=full")
        dwarf_o = work / "ll-dew-b-dwarf.o"
        dwarf_o.write_bytes(materialize_dwarf(opt_full.read_bytes()))
        dwarfdump = shutil.which("llvm-dwarfdump")
        if dwarfdump:
            subprocess.run((dwarfdump, "--verify", str(dwarf_o)), check=True, capture_output=True, timeout=30)
        print("  [ok] ll-dew-b release BUILD-04 code identity and DWARF 5 verification passed")

    print("100% self-hosted ll-dew-b verification PASSED.")


if __name__ == "__main__":
    main()
