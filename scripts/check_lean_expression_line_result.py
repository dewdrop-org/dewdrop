"""Certify the emitted Wasm and native ELF results for an outer minus across a line break."""

import argparse
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

from check_lean_wasm import ROOT, byte_array


SAME = b"freestanding;\nexport fn value() -> I32 { 99i32 - 57i32 }\n"
SPLIT = b"freestanding;\nexport fn value() -> I32 {\n    99i32\n    -57i32\n}\n"
SPELLINGS = b"freestanding ; export fn value ( ) -> I32 { 99i32 - 57i32 }".split()

NATIVE_TARGETS = (
    ("x86_64", "X86", "ExpressionLineX86"),
    ("aarch64", "AArch64", "ExpressionLineAArch64"),
    ("riscv64", "RV64", "ExpressionLineRV64"),
)

NATIVE_START = {
    "x86_64": (
        "call value\n"
        "cmpl ${expected}, %eax\n"
        "setne %dil\n"
        "movzbl %dil, %edi\n"
        "mov $60, %eax\n"
        "syscall\n"
    ),
    "aarch64": (
        "bl value\n"
        "mov w1, #{expected}\n"
        "cmp w0, w1\n"
        "cset w0, ne\n"
        "mov x8, #93\n"
        "svc #0\n"
    ),
    "riscv64": (
        "call value\n"
        "sext.w a0, a0\n"
        "li a1, {expected}\n"
        "sub a0, a0, a1\n"
        "snez a0, a0\n"
        "li a7, 93\n"
        "ecall\n"
    ),
}


def compile_target(compiler, target, source, output, extra=()):
    emitted = subprocess.run(
        [compiler, f"-Dtarget={target}", *extra, source],
        check=True, capture_output=True, timeout=60,
    ).stdout
    output.write_bytes(emitted)
    return emitted


def layout_proof(name, cursor, stop):
    step = f"LexerLayout.layoutStep (sourceBytes {name})"
    bound = f"{name}.size"
    finish = f"(LexerLayout.layoutEnd_stops (show {step} {stop} {bound} = none by decide +kernel))"
    for position in reversed(range(cursor, stop)):
        skip = f"(LexerLayout.layoutEnd_step (show {step} {position} {bound} ="
        skip += f" some {position + 1} by decide +kernel))"
        finish = f"({skip}.trans {finish})"
    return finish


def source_evidence(name, source):
    spans = []
    cursor = 0
    for spelling in SPELLINGS:
        start = source.index(spelling, cursor)
        cursor = start + len(spelling)
        spans.append((start, cursor))
    encoded_spans = ", ".join(f"⟨{start}, {stop}⟩" for start, stop in spans)
    lines = [
        f"private def {name} : ByteArray := {byte_array(source)}",
        f"private def {name}Spans : List Lexer.Span := [{encoded_spans}]",
        f"private theorem {name}Scanned : sourceTokens {name} = {name}Spans := by",
        f"  apply (LexerComplete.tokens_cover (sourceBytes {name}) 0 {name}.size (by simp)).unique",
        f"  unfold {name}Spans",
    ]
    cursor = 0
    for start, stop in spans:
        lines += [
            "  refine .next (by decide +kernel) ?_ (by decide +kernel) ?_",
            f"  · rw [LexerComplete.scanRange, {layout_proof(name, cursor, start)}]",
            "    decide +kernel",
        ]
        cursor = stop
    lines += [
        "  refine .done (by decide +kernel) ?_",
        f"  exact {layout_proof(name, cursor, len(source))}",
    ]
    return lines


def witness_case(name, source, wasm, natives, result, split):
    lines = [
        *source_evidence(name, source),
        f"private def {name}Wasm : ByteArray := {byte_array(wasm)}",
        f"theorem {name}Break : (recognize {name}).map Form.split = some {str(split).lower()} := by",
        f"  rw [recognize_with_spans {name}Scanned]",
        "  decide +kernel",
        f"theorem {name}Source : (recognize {name}).map Form.eval = some ({result} : Int) := by",
        f"  rw [recognize_with_spans {name}Scanned]",
        "  decide +kernel",
        f"theorem {name}Accepted : accepts {name} {name}Wasm = true := by",
        f"  rw [accepts, recognize_with_spans {name}Scanned]",
        "  decide +kernel",
        f"theorem {name}Result : observed {name}Wasm = some ({result} : Int) := by",
        f"  obtain ⟨form, _, recognized, _, _, loaded⟩ := accepts_sound {name}Accepted",
        f"  have signed : form.eval = {result} := by simpa [recognized] using {name}Source",
        "  exact loaded.trans (congrArg some signed)",
    ]
    for target, suffix, module in NATIVE_TARGETS:
        elf = natives[target]
        lines += [
            f"private def {name}{suffix} : ByteArray := {byte_array(elf)}",
            f"theorem {name}{suffix}Accepted : {module}.accepts {name} {name}{suffix} = true := by",
            f"  rw [{module}.accepts, recognize_with_spans {name}Scanned]",
            "  decide +kernel",
        ]
        if target == "x86_64":
            lines += [
                f"theorem {name}{suffix}Result : {module}.observed {name}{suffix} = some ({result} : Int) := by",
                f"  obtain ⟨form, recognized, loaded⟩ := {module}.accepts_sound {name}{suffix}Accepted",
                f"  have signed : form.eval = {result} := by simpa [recognized] using {name}Source",
                "  exact loaded.trans (congrArg some signed)",
                f"theorem {name}{suffix}Loaded :",
                f"    ∃ selected : {module}.Selected {name}{suffix}.data.toList,",
                f"      {module}.selectValue {name}{suffix}.data.toList = some selected ∧",
                f"      ∀ (initial : X86Scalar.State) (memory : X86Scalar.Memory) (entry caller : UInt64),",
                f"        X86Scalar.fetchRegion memory entry selected.body.size = some selected.body.bytes →",
                f"        X86Scalar.stackReturnAddress memory (initial.regs 4#4) = some caller →",
                f"        memory.executable caller = true →",
                f"        ({module}.runLoaded initial memory entry selected.body.size).map {module}.returnI32 = some ({result} : Int) := by",
                f"  obtain ⟨form, selected, recognized, located, runs⟩ := {module}.accepts_loaded_sound {name}{suffix}Accepted",
                f"  have signed : form.eval = {result} := by simpa [recognized] using {name}Source",
                "  refine ⟨selected, located, fun initial memory entry caller loaded slot exec => ?_⟩",
                "  exact (runs initial memory entry caller loaded slot exec).2.trans (congrArg some signed)",
            ]
        elif target == "aarch64":
            lines += [
                f"theorem {name}{suffix}Result : {module}.observed {name}{suffix} = some ({result} : Int) := by",
                f"  obtain ⟨form, recognized, loaded, _⟩ := {module}.accepts_sound {name}{suffix}Accepted",
                f"  have signed : form.eval = {result} := by simpa [recognized] using {name}Source",
                "  exact loaded.trans (congrArg some signed)",
                f"theorem {name}{suffix}Returns (state : AArch64.Registers)",
                f"    (aligned : NativeLeaf.aligned (AArch64.read state 30#5)) :",
                f"    ({module}.runObject {name}{suffix} state).map (fun r => (r.1, (r.2.truncate 32).toInt)) =",
                f"      some (AArch64.read state 30#5, ({result} : Int)) := by",
                f"  obtain ⟨form, recognized, _, verified⟩ := {module}.accepts_sound {name}{suffix}Accepted",
                f"  have signed : form.eval = {result} := by simpa [recognized] using {name}Source",
                "  have truncated : (form.word.toBitVec.zeroExtend 64).truncate 32 = form.word.toBitVec := by",
                "    apply BitVec.eq_of_getLsbD_eq_iff.mpr",
                "    intro i bound",
                "    simp only [BitVec.truncate, BitVec.zeroExtend, BitVec.getLsbD_setWidth, bound,",
                "      show i < 64 by omega, decide_true, Bool.true_and]",
                "  rw [verified.returns state aligned, Option.map_some, truncated, form.word_signed, signed]",
            ]
        else:
            lines += [
                f"theorem {name}{suffix}Result : {module}.observed {name}{suffix} = some ({result} : Int) := by",
                f"  obtain ⟨form, recognized, loaded, _⟩ := {module}.accepts_sound {name}{suffix}Accepted",
                f"  have signed : form.eval = {result} := by simpa [recognized] using {name}Source",
                "  exact loaded.trans (congrArg some signed)",
                f"theorem {name}{suffix}Returns (state : RV64.Registers)",
                f"    (aligned : NativeLeaf.aligned (RV64.read state 1#5)) :",
                f"    ({module}.runObject {name}{suffix} state).map (fun r => (r.1, r.2.toInt)) =",
                f"      some (RV64.read state 1#5, ({result} : Int)) := by",
                f"  obtain ⟨form, recognized, _, verified⟩ := {module}.accepts_sound {name}{suffix}Accepted",
                f"  have signed : form.eval = {result} := by simpa [recognized] using {name}Source",
                "  rw [verified.returns state aligned]",
                "  simp [BitVec.toInt_signExtend_of_le (by decide : 32 ≤ 64), form.word_signed, signed]",
            ]
    return lines


def expect_runtime(runner, wasm, expected):
    result = subprocess.run(
        [runner, "run", "--invoke", "value", wasm],
        check=True, capture_output=True, timeout=60,
    )
    if result.stdout.strip() != str(expected).encode("ascii"):
        raise AssertionError(f"{wasm.name}: expected {expected}, got {result.stdout!r}")


def native_emulator(target):
    machine = platform.machine().lower()
    if target == "x86_64" and platform.system() == "Linux" and machine in ("x86_64", "amd64"):
        return []
    candidates = {
        "x86_64": ("qemu-x86_64", "qemu-x86_64-static"),
        "aarch64": ("qemu-aarch64", "qemu-aarch64-static"),
        "riscv64": ("qemu-riscv64", "qemu-riscv64-static"),
    }[target]
    for name in candidates:
        found = shutil.which(name)
        if found:
            return [found]
    raise RuntimeError(f"missing emulator for {target}: tried {', '.join(candidates)}")


def default_clang():
    system = Path("/usr/bin/clang")
    if system.exists():
        return str(system)
    return shutil.which("clang")


def expect_native_runtime(target, obj, expected, want_equal, work, label, clang, lld):
    if not clang or not lld:
        raise RuntimeError("native execution requires clang and lld")
    emulator = native_emulator(target)
    stem = f"{label}-{target}-{expected}"
    start = work / f"{stem}.S"
    start.write_text(".text\n.globl _start\n_start:\n" + NATIVE_START[target].format(expected=expected),
                     encoding="utf-8")
    start_obj = work / f"{stem}-start.o"
    exe = work / stem
    subprocess.run([clang, f"--target={target}-linux-gnu", "-c", start, "-o", start_obj], check=True)
    link_cmd = [lld, "-flavor", "gnu"] if Path(lld).name == "lld" else [lld]
    subprocess.run([*link_cmd, "-static", "-e", "_start", "--build-id=none", start_obj, obj, "-o", exe],
                   check=True)
    status = subprocess.run([*emulator, exe], timeout=15).returncode
    want_status = 0 if want_equal else 1
    if status != want_status:
        raise AssertionError(f"{stem}: expected exit {want_status}, got {status}")


def check(compiler, baseline, wasmtime, run_native, clang, lld, work):
    lines = [
        "import Dewdrop.ExpressionLineResult",
        "import Dewdrop.ExpressionLineX86",
        "import Dewdrop.ExpressionLineAArch64",
        "import Dewdrop.ExpressionLineRV64",
        "import Dewdrop.AxiomAudit",
        "namespace Dewdrop.ExpressionLineResultWitness",
        "open Dewdrop.ExpressionLineResult",
        "set_option maxRecDepth 4096",
        "set_option maxHeartbeats 1000000",
    ]
    for name, source, expected, split in (("same", SAME, 42, False), ("split", SPLIT, -57, True)):
        path = work / f"{name}.dew"
        path.write_bytes(source)
        output = path.with_suffix(".wasm")
        wasm = compile_target(compiler, "wasm32-unknown", path, output)
        natives = {}
        for target, _, _ in NATIVE_TARGETS:
            obj = work / f"{name}-{target}.o"
            natives[target] = compile_target(compiler, target, path, obj, ("-Dos=linux",))
            if run_native:
                expect_native_runtime(target, obj, expected, True, work, name, clang, lld)
        lines += witness_case(name, source, wasm, natives, expected, split)
        if wasmtime:
            expect_runtime(wasmtime, output, expected)
    lines += [
        "theorem wrongGroupingRejected : accepts split sameWasm = false := by",
        "  rw [accepts, recognize_with_spans splitScanned]",
        "  decide +kernel",
    ]
    for _, suffix, module in NATIVE_TARGETS:
        lines += [
            f"theorem wrongGrouping{suffix}Rejected : {module}.accepts split same{suffix} = false := by",
            f"  rw [{module}.accepts, recognize_with_spans splitScanned]",
            "  decide +kernel",
        ]
    if baseline:
        prior = work / "old-split.wasm"
        old = compile_target(baseline, "wasm32-unknown", work / "split.dew", prior)
        lines += [
            f"private def oldSplitWasm : ByteArray := {byte_array(old)}",
            "theorem oldResult : observed oldSplitWasm = some (42 : Int) := by decide +kernel",
            "theorem oldCompilerRejected : accepts split oldSplitWasm = false := by",
            "  rw [accepts, recognize_with_spans splitScanned]",
            "  decide +kernel",
        ]
        if wasmtime:
            expect_runtime(wasmtime, prior, 42)
        for target, suffix, module in NATIVE_TARGETS:
            old_obj = work / f"old-split-{target}.o"
            old_elf = compile_target(baseline, target, work / "split.dew", old_obj, ("-Dos=linux",))
            lines += [
                f"private def oldSplit{suffix} : ByteArray := {byte_array(old_elf)}",
                f"theorem old{suffix}Result : {module}.observed oldSplit{suffix} = some (42 : Int) := by decide +kernel",
                f"theorem old{suffix}CompilerRejected : {module}.accepts split oldSplit{suffix} = false := by",
                f"  rw [{module}.accepts, recognize_with_spans splitScanned]",
                "  decide +kernel",
            ]
            if run_native:
                expect_native_runtime(target, old_obj, 42, True, work, "old-split", clang, lld)
                expect_native_runtime(target, old_obj, -57, False, work, "old-split-ne", clang, lld)
    lines += ["end Dewdrop.ExpressionLineResultWitness",
              "#audit_dewdrop_proofs Dewdrop.ExpressionLineResultWitness"]
    witness = work / "ExpressionLineResultWitness.lean"
    witness.write_text("\n".join(lines) + "\n", encoding="utf-8")
    subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", witness], cwd=ROOT / "proofs", check=True,
    )
    print("Wasm/x86-64/AArch64/RV64 value: same line 42, split line -57; subtraction result rejected for split source")
    if baseline:
        print("Stale compiler: fresh split-line Wasm/x86-64/AArch64/RV64 returned 42 and were rejected by the certificate")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--baseline", type=Path, help="compiler from before the line-break correction")
    parser.add_argument("--wasmtime", help="also execute the emitted modules with this Wasmtime command")
    parser.add_argument("--run-native", action="store_true",
                        help="also link and execute the emitted x86-64, AArch64, and RV64 objects")
    parser.add_argument("--clang", default=default_clang(),
                        help="clang binary used to assemble the native test harness")
    parser.add_argument("--lld", default=shutil.which("lld") or shutil.which("ld.lld"),
                        help="lld binary used to link the native test harness")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    subprocess.run(
        [
            "lake", "build",
            "Dewdrop.ExpressionLineResult",
            "Dewdrop.ExpressionLineX86",
            "Dewdrop.ExpressionLineAArch64",
            "Dewdrop.ExpressionLineRV64",
        ],
        cwd=ROOT / "proofs",
        check=True,
    )
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-expression-line-") as directory:
        check(
            args.compiler.resolve(),
            args.baseline.resolve() if args.baseline else None,
            args.wasmtime,
            args.run_native,
            args.clang,
            args.lld,
            Path(directory),
        )


if __name__ == "__main__":
    main()
