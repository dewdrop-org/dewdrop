"""Check execution and COFF unwind data for a Windows AArch64 debug frame."""

import argparse
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from link_native import translated_assembly


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = {
    "windows-arm-frame.dew": (("dw_pressure", (192,), 0),),
    "windows-arm-probed-frame.dew": (
        ("dw_pressure_large", (8192, 144), 7),
        ("dw_pressure_page", (4096,), 5),
    ),
}
CALLER = """
.text
.global _start
_start:
    mov x19, #19
    mov x20, #20
    mov x21, #21
    mov x22, #22
    mov x23, #23
    mov x24, sp
    mov x0, #1
    mov x1, #2
    mov x2, #3
    mov x3, #4
    mov x4, #5
    mov x5, #6
    mov x6, #7
    mov x7, #8
    bl dw_pressure
    cmp x0, #16
    b.ne bad_result
    cmp x19, #19
    ccmp x20, #20, #0, eq
    ccmp x21, #21, #0, eq
    ccmp x22, #22, #0, eq
    ccmp x23, #23, #0, eq
    b.ne bad_saved
    cmp sp, x24
    b.ne bad_stack
    mov x0, #0
    b exit
bad_result:
    mov x0, #1
    b exit
bad_saved:
    mov x0, #2
    b exit
bad_stack:
    mov x0, #3
exit:
    mov x8, #93
    svc #0

.global dh_touch, dh_opaque_word, dd_mark, dd_restore, dd_enter, dd_leave
dh_touch:
    ldrb w2, [x0]
    sub x1, x1, #1
    ldrb w3, [x0, x1]
    orr w2, w2, w3
    cmp w2, #0
    mov x0, #16
    csel x0, x0, xzr, eq
    ret
dh_opaque_word:
dd_restore:
dd_enter:
dd_leave:
    ret
dd_mark:
    mov x0, #42
    ret
"""


def check_unwind_record(unwind, symbol, adjustments, probe_nops):
    function = re.search(rf"^[ \t]*Function: {re.escape(symbol)}[ \t]+\(", unwind, re.MULTILINE)
    if function is None:
        raise AssertionError(f"missing {symbol} unwind record:\n{unwind}")
    record = unwind[function.end():].split("RuntimeFunction {", 1)[0]
    saves = [f"str x{reg}, [sp, #{8 * (reg - 19)}]" for reg in range(23, 18, -1)]
    restores = [f"ldr x{reg}, [sp, #{8 * (reg - 19)}]" for reg in range(19, 24)]
    prologue_allocation = (["nop"] * probe_nops if probe_nops else
                           [f"sub sp, #{amount}" for amount in reversed(adjustments)])
    prologue = saves + prologue_allocation + ["mov fp, sp", "stp x29, x30, [sp, #-16]!", "end"]
    epilogue = restores + [f"add sp, #{amount}" for amount in adjustments] + [
        "ldp x29, x30, [sp], #16", "end",
    ]
    for section, expected in (("Prologue", prologue), ("Epilogue", epilogue)):
        match = re.search(rf"^[ \t]*{section} \[\n(.*?)^[ \t]*\]", record,
                          re.MULTILINE | re.DOTALL)
        if match is None:
            raise AssertionError(f"missing {symbol} {section.lower()} unwind operations:\n{unwind}")
        operations = [line.partition(";")[2].strip() for line in match[1].splitlines()]
        if operations != expected:
            raise AssertionError(f"{symbol} {section.lower()} expected {expected}, got {operations}")


def check_coff_unwind(args, obj, frames):
    assembly = obj.with_suffix(".S")
    assembly.write_text("\n".join(translated_assembly(
        obj.read_bytes(), 183, "windows", runtime_unit=True,
    )) + "\n", encoding="utf-8")
    coff = obj.with_suffix(".obj")
    subprocess.run([args.clang, "--target=aarch64-windows-gnu", "-c",
                    assembly, "-o", coff], check=True)
    unwind = subprocess.run([args.readobj, "--unwind", coff], check=True,
                            capture_output=True, text=True).stdout
    if "Format: COFF-ARM64" not in unwind:
        raise AssertionError(f"expected ARM64 COFF unwind data:\n{unwind}")
    for symbol, adjustments, probe_nops in frames:
        check_unwind_record(unwind, symbol, adjustments, probe_nops)


def check_malformed_probe(obj):
    original = obj.read_bytes()
    # A different backedge or a missing final page touch invalidates the
    # complete probe sequence that permits the frame-pointer unwind.
    mutations = (
        ((0x71000610, 0x54FFFFA1), (0x71000610, 0x54FFFF81), "stack probe at"),
        ((0xD10243FF, 0xF90003FF), (0xD10243FF, 0xD503201F), "stack probe tail at"),
    )
    for good, bad, diagnostic in mutations:
        good_bytes, bad_bytes = struct.pack("<II", *good), struct.pack("<II", *bad)
        if good_bytes not in original:
            raise AssertionError(f"missing the original {diagnostic} fixture instructions")
        mutated = original.replace(good_bytes, bad_bytes, 1)
        try:
            list(translated_assembly(mutated, 183, "windows", runtime_unit=True))
        except ValueError as error:
            if f"AArch64 PE {diagnostic} pressure_large+" not in str(error):
                raise
        else:
            raise AssertionError(f"translated altered AArch64 {diagnostic} pressure_large")


def run_body(args, work, obj, symbol):
    caller = work / "caller.S"
    caller.write_text(CALLER.replace("bl dw_pressure", f"bl {symbol}"), encoding="ascii")
    exe = work / symbol
    caller_obj = work / "caller.o"
    subprocess.run([args.clang, "--target=aarch64-linux-gnu", "-c", caller, "-o", caller_obj], check=True)
    subprocess.run([args.lld, "-flavor", "gnu", "-static", "-e", "_start",
                    caller_obj, obj, "-o", exe], check=True)
    result = subprocess.run([args.qemu, str(exe)], check=False)
    if result.returncode:
        failure = {1: "wrong function result", 2: "callee-saved register changed",
                   3: "stack pointer changed"}
        raise SystemExit(f"{symbol}: {failure.get(result.returncode, f'QEMU exited {result.returncode}')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--readobj", default="llvm-readobj")
    parser.add_argument("--qemu", default=shutil.which("qemu-aarch64") or "qemu-aarch64-static")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="arm-saved-frame-") as directory:
        work = Path(directory)
        for filename, frames in FIXTURES.items():
            # Use the actual Windows-mode body. Only process exit uses the Linux ABI.
            obj = work / Path(filename).with_suffix(".o")
            with obj.open("wb") as output:
                subprocess.run([args.compiler.resolve(), "--target", "aarch64", "--os", "windows", "-g",
                                ROOT / "fixtures/proofs" / filename], stdout=output, check=True)
            check_coff_unwind(args, obj, frames)
            for symbol, adjustments, _ in frames:
                run_body(args, work, obj, symbol)
                print(f"{symbol}: QEMU preserved the result, x19–x23 and SP. "
                      f"ARM64 COFF unwind matched {sum(adjustments)} bytes of stack allocation")
            if filename == "windows-arm-probed-frame.dew":
                check_malformed_probe(obj)


if __name__ == "__main__":
    main()
