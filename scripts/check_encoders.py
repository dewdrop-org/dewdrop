"""Standalone self-hosted Dewdrop x86-64 encoder verification suite."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "encoders" / "tables"
ARTIFACTS = ROOT / "build" / "encoders"

RUNNER_SOURCES = (
    "stdlib/types.dew",
    "stdlib/bytes.dew",
    "stdlib/arrays.dew",
    "stdlib/crypto.dew",
    "stdlib/strlist.dew",
    "stdlib/math.dew",
    "stdlib/numbers.dew",
    "stdlib/io.dew",
    "stdlib/fs.dew",
    "stdlib/files.dew",
    "stdlib/args.dew",
    "stdlib/env.dew",
    "stdlib/path.dew",
    "stdlib/process.dew",
    "stdlib/platform.dew",
    "stdlib/compress.dew",
    "tooling/cli/cli_util.dew",
    "self_host/ir_opcodes.dew",
    "self_host/native_bytes.dew",
    "self_host/x86.dew",
    "scripts/dew/check_x86_encoder.dew",
)


def run(*args, stdin=None, require_empty_stderr=False):
    result = subprocess.run(args, cwd=ROOT, input=stdin, capture_output=True)
    if result.returncode:
        raise RuntimeError(
            f"{args}: {result.stderr.decode(errors='replace')}\n"
            f"{result.stdout.decode(errors='replace')}"
        )
    if require_empty_stderr and result.stderr:
        raise AssertionError(
            f"{args}: unexpected stderr output:\n{result.stderr.decode(errors='replace')}"
        )
    return result.stdout


def build_runner(compiler, directory):
    obj = directory / "check_x86_encoder.o"
    exe = directory / "check_x86_encoder"
    data = run(str(compiler), "-Dtarget=x86_64", "-Dos=linux", *RUNNER_SOURCES)
    obj.write_bytes(data)
    run(
        sys.executable,
        str(ROOT / "scripts" / "link_native.py"),
        "linux-x86_64",
        str(obj),
        str(exe),
        "--runtime-dew",
        str(compiler),
    )
    return exe


def compile_assembly(args, directory, name, assembly):
    obj = directory / (name + ".o")
    binary = directory / (name + ".bin")
    run(args.llvm_mc, "-triple=x86_64", "-filetype=obj", str(assembly), "-o", str(obj))
    run(args.llvm_objcopy, "--only-section=.text", "-O", "binary", str(obj), str(binary))
    return binary.read_bytes()


def verify_matrix(args, directory):
    got = (directory / "matrix.bin").read_bytes()
    expected = compile_assembly(args, directory, "llvm-matrix", directory / "matrix.s")
    lens_lines = (directory / "matrix.lens").read_text().splitlines()
    if not lens_lines:
        raise AssertionError("matrix.lens is empty")
    entries = []
    total_len = 0
    for index, entry in enumerate(lens_lines, 1):
        length_str, asm_line = entry.split("\t", 1)
        length = int(length_str)
        if length <= 0:
            raise AssertionError(
                f"matrix instruction #{index} (`{asm_line}`) emitted {length} bytes in self_host/x86.dew"
            )
        entries.append((length, asm_line))
        total_len += length
    if total_len != len(got):
        raise AssertionError(
            f"matrix.lens byte total ({total_len}) != matrix.bin length ({len(got)})"
        )
    if got != expected:
        offset = 0
        for index, (length, asm_line) in enumerate(entries, 1):
            got_slice = got[offset : offset + length]
            exp_slice = expected[offset : offset + length]
            if got_slice != exp_slice:
                # Re-assemble the single failing instruction so the exact expected bytes are clear.
                single_s = directory / "single.s"
                single_s.write_text(f".text\n{asm_line}\n")
                single_exp = compile_assembly(args, directory, "single", single_s)
                raise AssertionError(
                    f"matrix instruction #{index} mismatch (`{asm_line}`): "
                    f"self_host/x86.dew={got_slice.hex().upper()} vs llvm-mc={single_exp.hex().upper()}"
                )
            offset += length
        raise AssertionError(
            f"matrix length mismatch: self_host/x86.dew={len(got)} bytes vs llvm-mc={len(expected)} bytes"
        )
    return len(entries), len(got)


def verify_alu_rr_disasm(args, directory):
    raw = (directory / "alu_rr.bin").read_bytes()
    expected_lines = (directory / "alu_rr.expected").read_text().splitlines()
    hex_input = " ".join(f"0x{b:02x}" for b in raw) + "\n"
    dis = run(
        args.llvm_mc,
        "--disassemble",
        "--show-encoding",
        "-triple=x86_64",
        stdin=hex_input.encode(),
        require_empty_stderr=True,
    ).decode()
    actual_lines = []
    decoded_bytes = 0
    for line in dis.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(".text"):
            continue
        if "# encoding: [" not in stripped:
            raise AssertionError(f"alu_rr disassembly missing encoding comment: {stripped!r}")
        inst_part, enc_part = stripped.split("# encoding: [", 1)
        enc_bytes = enc_part.split("]", 1)[0].split(",")
        decoded_bytes += len([b for b in enc_bytes if b.strip()])
        actual_lines.append(inst_part.strip())
    if decoded_bytes != len(raw):
        raise AssertionError(
            f"alu_rr decoded byte count ({decoded_bytes}) != alu_rr.bin length ({len(raw)})"
        )
    if len(actual_lines) != len(expected_lines):
        raise AssertionError(
            f"alu_rr disassembly count mismatch: got {len(actual_lines)}, expected {len(expected_lines)}"
        )
    for index, (actual, expected) in enumerate(zip(actual_lines, expected_lines), 1):
        if actual != expected:
            raise AssertionError(
                f"alu_rr instruction #{index} mismatch: llvm-mc disassembled {actual!r}, expected {expected!r}"
            )
    return len(actual_lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--llvm-mc", default="llvm-mc")
    parser.add_argument("--llvm-objcopy", default="llvm-objcopy")
    args = parser.parse_args()

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    report = []
    with tempfile.TemporaryDirectory(prefix="dew-encoders-", dir=ARTIFACTS) as path:
        directory = Path(path)
        runner = build_runner(args.compiler, directory)

        unit_out = run(str(runner), "--unit").decode().strip()
        report.extend(unit_out.splitlines())

        run(str(runner), "--emit-matrix", str(directory))
        matrix_count, matrix_bytes = verify_matrix(args, directory)
        alu_count = verify_alu_rr_disasm(args, directory)
        report.append(
            f"x86-64 LLVM MC matrix: {matrix_count} byte-identical instructions ({matrix_bytes} bytes) "
            f"+ {alu_count} r,rm ALU instructions verified via llvm-mc disassembly "
            f"({matrix_count + alu_count} total from self_host/x86.dew)"
        )

        ka_out = run(str(runner), "--known-answers", str(TABLES / "x86-known-answers.csv.gz")).decode().strip()
        report.extend(ka_out.splitlines())

    elapsed = time.monotonic() - t0
    version_lines = [line.strip() for line in run(args.llvm_mc, "--version").decode().splitlines() if line.strip()]
    assembler = next((line for line in version_lines if "LLVM version" in line), version_lines[0])
    result = "\n".join([assembler, "", *report, f"elapsed: {elapsed:.3f}s"]) + "\n"
    (ARTIFACTS / "encoder-report.txt").write_text(result)
    print(result, end="")


if __name__ == "__main__":
    main()
