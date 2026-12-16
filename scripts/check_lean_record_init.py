"""Check the production source-order record initializer witness."""

import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/proofs/record-initialization.dew"
PROVIDER = """
.bss
.p2align 2
trace:
    .zero 4
.text
.global divisor, observe
divisor:
    mov $DIVISOR, %eax
    ret
observe:
    imul $10, trace(%rip), %r8d
    add %edi, %r8d
    mov %r8d, trace(%rip)
    add $48, %dil
    push %rdi
    mov %rsp, %rsi
    mov $1, %eax
    mov $1, %edi
    mov $1, %edx
    syscall
    pop %rdi
    mov %r8d, %eax
    ret
.section .note.GNU-stack,"",@progbits
"""


def check_tape(ir):
    entry = ir.split("\nfunc main:\n", 1)[1].split("\nblock-1:", 1)[0]
    constants = dict(re.findall(r"(?m)^  (\$\d+) = u32.const (\d+)$", entry))
    calls = list(re.finditer(r'(?m)^  (\$\d+) = call\.direct "order"\."observe", (\$\d+)$', entry))
    assert [constants.get(call[2]) for call in calls] == ["3", "1", "2"], entry
    divisor = re.search(r'(?m)^  (\$\d+) = call\.direct "order"\."divisor"$', entry)
    divide = re.search(r"(?m)^  (\$\d+) = u32.div_u (\$\d+), (\$\d+)$", entry)
    alloc = re.search(r"(?m)^  (\$\d+) = object.alloc Result words 3$", entry)
    assert divisor and divide and alloc, entry
    guard = re.search(rf"(?m)^  guard\.zero {re.escape(divisor[1])}$", entry)
    assert guard and divide[2] == calls[1][1] and divide[3] == divisor[1], entry
    stores = list(re.finditer(
        rf"(?m)^  object.store {re.escape(alloc[1])}, (\$\d+), offset (\d+)$", entry,
    ))
    assert [(store[1], store[2]) for store in stores] == [
        (divide[1], "0"), (calls[2][1], "1"), (calls[0][1], "2"),
    ], entry
    assert calls[1].start() < guard.start() < divide.start() < calls[2].start() < stores[0].start(), entry


def run_fixture(args, runner, work, divisor, expected):
    provider = work / f"provider-{divisor}.o"
    executable = work / f"record-{divisor}"
    subprocess.run([args.clang, "--target=x86_64-linux-gnu", f"-DDIVISOR={divisor}",
                    "-c", work / "provider.S", "-o", provider], check=True)
    subprocess.run([ROOT / "build" / "dew", "build", "--compiler", args.compiler, "--no-optimize",
                    "--target", "x86_64", "--os", "linux", "--link-provider", "order", provider,
                    "-o", executable, FIXTURE], check=True)
    result = subprocess.run([*runner, executable], capture_output=True)
    assert (result.returncode, result.stdout) == expected, result
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    args = parser.parse_args()
    args.compiler = args.compiler.resolve()
    runner = ()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        qemu = shutil.which("qemu-x86_64") or shutil.which("qemu-x86_64-static")
        if qemu is None:
            parser.error("qemu-x86_64 or qemu-x86_64-static is required to run the Linux x86-64 fixture")
        runner = (qemu, "-cpu", "max")
    dump = [args.compiler, "--target", "x86_64", "--os", "linux", "--no-optimize", "--dump-ir"]
    check_tape(subprocess.run([*dump, FIXTURE], capture_output=True, text=True, check=True).stdout)
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="record-initialization-") as directory:
        work = Path(directory)
        (work / "provider.S").write_text(PROVIDER, encoding="ascii")
        ok = run_fixture(args, runner, work, 1, (42, b"312"))
        assert ok.stderr == b"", ok.stderr
        failure = run_fixture(args, runner, work, 0, (70, b"31"))
        assert b"division by zero" in failure.stderr, failure.stderr
        text = FIXTURE.read_text(encoding="utf-8")
        for label, altered in (
            ("duplicate", text.replace("a: observe", "c: observe", 1)),
            ("missing", text.replace("        b: observe(2u32)\n", "", 1)),
        ):
            invalid = work / f"{label}.dew"
            invalid.write_text(altered, encoding="utf-8")
            rejected = subprocess.run([*dump, invalid], capture_output=True)
            assert rejected.returncode != 0 and not rejected.stdout, (label, rejected)
    print("Named record IR stores the captured values in declaration order.")
    print("Native execution observed 312 on success and 31 before the trap. Duplicate and missing fields were rejected.")


if __name__ == "__main__":
    main()
