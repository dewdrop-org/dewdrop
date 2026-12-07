"""Check the production recursion boundary and public runtime diagnostics."""

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "fixtures/proofs/recursion-runtime.dew"
CASES = {
    "bounded": (42, b""),
    "overflow": (70, b"trap: recursion limit exhausted\n"),
    "unmatched": (70, b"trap: unmatched recursive frame\n"),
    "leaked": (70, b"trap: top-level activation leaked storage\n"),
    "no-context": (70, b"trap: no active context on this thread\n"),
}


def expect(command, status, stderr, *, env=None):
    result = subprocess.run(command, capture_output=True, env=env, timeout=15)
    assert (result.returncode, result.stdout, result.stderr) == (status, b"", stderr), result


def ctx_provider(clang, work):
    source = work / "context.S"
    obj = work / "context.o"
    source.write_text("""
.text
.global recursion_without_context
recursion_without_context:
    movq $0, dd_checked_state+48(%rip)
    jmp dd_recur_enter
.section .note.GNU-stack,"",@progbits
""", encoding="ascii")
    subprocess.run([clang, "--target=x86_64-linux-gnu", "-c", source, "-o", obj], check=True)
    return obj


def check_native(args, runner, work):
    build = [ROOT / "dew", "build", "--compiler", args.compiler, "--target", "x86_64", "--os", "linux"]
    for case, (status, stderr) in CASES.items():
        executable = work / case
        link = []
        if case in ("unmatched", "leaked"):
            link = ["--allow-extern", "recursion_probe"]
        elif case == "no-context":
            link = ["--link-provider", "recursion_probe", ctx_provider(args.clang, work)]
        subprocess.run([*build, f"-Drecursion_probe={case}", *link, "-o", executable, SOURCE], check=True)
        expect([*runner, executable], status, stderr)

    for case in ("bounded", "overflow"):
        executable = work / f"task-{case}"
        subprocess.run([*build, f"-Drecursion_probe=task-{case}", "-o", executable, SOURCE], check=True)
        for workers in ("0", "1"):
            expect([*runner, executable], *CASES[case],
                   env={**os.environ, "DEW_TASK_WORKERS": workers, "DEW_TASK_QUEUE": "1"})

    dump = [args.compiler, "--target", "x86_64", "--os", "linux", "-Drecursion_probe=bounded"]
    ir = subprocess.run([*dump, "--dump-ir", "--guards", SOURCE],
                        check=True, capture_output=True, text=True).stdout
    descend, main = ir.split("\nfunc descend:\n", 1)[1].split("\nfunc main:\n", 1)
    assert descend.count("guard.recursion ;; prologue") == 1 and "guard.recursion" not in main, ir

    unmarked = work / "unmarked.dew"
    unmarked.write_text(SOURCE.read_text(encoding="utf-8").replace(
        "recursive fn descend", "fn descend", 1), encoding="utf-8")
    rejected = subprocess.run([*dump, unmarked], capture_output=True)
    assert rejected.returncode != 0 and not rejected.stdout, rejected
    assert b"must be declared with `recursive fn`" in rejected.stderr, rejected.stderr


def check_wasi(args, work):
    for case in ("bounded", "overflow"):
        output = work / f"{case}.wasm"
        subprocess.run([ROOT / "dew", "build", "--compiler", args.compiler, "--target", "wasm32-wasi",
                        f"-Drecursion_probe={case}", "-o", output, SOURCE], check=True)
        expect([args.wasmtime, output], *CASES[case])


def check_bootstrap(args, runner, work):
    original = ROOT / "fixtures/recursion-limits.dew"
    overflow = work / "bootstrap-overflow.dew"
    text = original.read_text(encoding="utf-8")
    changed = text.replace("descend(255, 0)", "descend(256, 0)", 1)
    assert changed != text
    overflow.write_text(changed, encoding="utf-8")
    for case, source in (("bounded", original), ("overflow", overflow)):
        obj = work / f"bootstrap-{case}.o"
        executable = work / f"bootstrap-{case}"
        subprocess.run([args.bootstrap, "-Dtarget=x86_64", "-Dos=linux", source, obj], check=True,
                       capture_output=True)
        subprocess.run([sys.executable, ROOT / "scripts/link_native.py", "linux-x86_64", obj, executable,
                        "--runtime-dew", args.compiler], check=True)
        expect([*runner, executable], *CASES[case])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--bootstrap", type=Path, help="also compare a Goose bootstrap executable")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--wasmtime", default=os.environ.get("WASMTIME", "wasmtime"))
    args = parser.parse_args()
    args.compiler = args.compiler.resolve()
    if args.bootstrap:
        args.bootstrap = args.bootstrap.resolve()
    runner = ()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        qemu = shutil.which("qemu-x86_64") or shutil.which("qemu-x86_64-static")
        if not qemu:
            parser.error("qemu-x86_64 or qemu-x86_64-static is required to run the Linux x86-64 fixtures")
        runner = (qemu, "-cpu", "max")
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="recursion-runtime-") as directory:
        work = Path(directory)
        check_native(args, runner, work)
        check_wasi(args, work)
        if args.bootstrap:
            check_bootstrap(args, runner, work)
    print("Native and WASI accepted 256 recursive entries and trapped on the 257th.")
    print("Native diagnostics matched for unmatched leave, leaked depth, and missing context.")
    print("Child tasks inherited the depth boundary with zero and one configured workers.")
    if args.bootstrap:
        print("The bootstrap linked against the same checked runtime matched both depth boundaries.")


if __name__ == "__main__":
    main()
