"""Standalone self-hosted Dewdrop x86-64 encoder verification suite."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

import check_native_encoder_corpus as native_corpus


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "encoders" / "tables"
ARTIFACTS = ROOT / "build" / "encoders"

RV64_PRIV_RUNNER_SOURCES = (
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
    "tooling/cli/cli_util.dew",
    "self_host/00_schema/ir_opcodes.dew",
    "self_host/00_schema/native_bytes.dew",
    "self_host/30_backends/riscv64.dew",
    "scripts/dew/check_rv64_priv_encoder.dew",
)

RV64_PRIV_FORM_KINDS = {
    "rv_zicsr:csrrw": 0,
    "rv_zicsr:csrrs": 1,
    "rv_zicsr:csrrc": 2,
    "rv_zicsr:csrrwi": 3,
    "rv_zicsr:csrrsi": 4,
    "rv_zicsr:csrrci": 5,
    "rv_s:sfence.vma": 6,
    "rv_zifencei:fence.i": 7,
    "rv_system:wfi": 8,
    "rv_s:sret": 9,
    "rv_i:ecall": 10,
    "rv_i:ebreak": 11,
}

RV64_BITMANIP_RUNNER_SOURCES = (
    *RV64_PRIV_RUNNER_SOURCES[:-1],
    "scripts/dew/check_rv64_bitmanip_encoder.dew",
)

ARM64_PRIV_RUNNER_SOURCES = (
    *RV64_PRIV_RUNNER_SOURCES[:-2],
    "self_host/30_backends/aarch64.dew",
    "scripts/dew/check_arm64_priv_encoder.dew",
)

RV64_BITMANIP_FORM_KINDS = {
    "rv_zba:sh1add": 0,
    "rv_zba:sh2add": 1,
    "rv_zba:sh3add": 2,
    "rv64_zba:add.uw": 3,
    "rv64_zba:sh1add.uw": 4,
    "rv64_zba:sh2add.uw": 5,
    "rv64_zba:sh3add.uw": 6,
    "rv64_zba:slli.uw": 7,
    "rv_zbb:andn": 9,
    "rv_zbb:orn": 10,
    "rv_zbb:xnor": 11,
    "rv_zbb:clz": 12,
    "rv64_zbb:clzw": 13,
    "rv_zbb:ctz": 14,
    "rv64_zbb:ctzw": 15,
    "rv_zbb:cpop": 16,
    "rv64_zbb:cpopw": 17,
    "rv_zbb:min": 18,
    "rv_zbb:minu": 19,
    "rv_zbb:max": 20,
    "rv_zbb:maxu": 21,
    "rv_zbb:sext.b": 22,
    "rv_zbb:sext.h": 23,
    "rv64_zbb:zext.h": 24,
    "rv_zbb:rol": 25,
    "rv64_zbb:rolw": 26,
    "rv_zbb:ror": 27,
    "rv64_zbb:rorw": 28,
    "rv64_zbb:rori": 29,
    "rv64_zbb:roriw": 30,
    "rv64_zbb:rev8": 31,
    "rv_zbb:orc.b": 32,
}


@dataclass(frozen=True)
class DecField:
    name: str
    mask: int
    forbidden: int | None


@dataclass(frozen=True)
class DecForm:
    name: str
    width: int
    value: int
    fixed: int
    fields: tuple[DecField, ...]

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
    "self_host/00_schema/ir_opcodes.dew",
    "self_host/00_schema/native_bytes.dew",
    "self_host/30_backends/x86.dew",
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


def build_dew_runner(compiler, directory, name, sources):
    obj = directory / f"{name}.o"
    exe = directory / name
    data = run(str(compiler), "--target=x86_64", "--os=linux", *sources)
    obj.write_bytes(data)
    from native_link import dewlink_command
    run(*dewlink_command("linux-x86_64", obj, exe, "--compiler", compiler))
    return exe


def build_runner(compiler, directory):
    return build_dew_runner(compiler, directory, "check_x86_encoder", RUNNER_SOURCES)


def load_dec_forms(path):
    raw = path.read_bytes()
    magic, count = struct.unpack_from("<4sI", raw, 0)
    if magic != b"DEC\x01":
        raise AssertionError(f"{path}: unexpected catalog magic {magic!r}")
    offsets = struct.unpack_from(f"<{count}I", raw, 8)
    forms = []
    for off in offsets:
        name_len, width, nfields, value, fixed = struct.unpack_from("<HBBII", raw, off)
        pos = off + 12
        name = raw[pos : pos + name_len].decode("utf-8")
        pos += name_len
        fields = []
        for _ in range(nfields):
            flen, has_forb, mask, forb = struct.unpack_from("<BBII", raw, pos)
            pos += 10
            fname = raw[pos : pos + flen].decode("utf-8")
            pos += flen
            fields.append(DecField(fname, mask, forb if has_forb else None))
        forms.append(DecForm(name, width, value, fixed, tuple(fields)))
    return forms


def verify_arm64_priv_matrix(args, directory):
    got = (directory / "arm64_priv_matrix.bin").read_bytes()
    obj = directory / "arm64-priv-matrix.o"
    expected_bin = directory / "arm64-priv-matrix-llvm.bin"
    run(
        args.llvm_mc,
        "-triple=aarch64",
        "-filetype=obj",
        str(directory / "arm64_priv_matrix.s"),
        "-o",
        str(obj),
    )
    run(args.llvm_objcopy, "--only-section=.text", "-O", "binary", str(obj), str(expected_bin))
    expected = expected_bin.read_bytes()
    if got != expected:
        n = min(len(got), len(expected)) // 4
        asm_lines = [
            line for line in (directory / "arm64_priv_matrix.s").read_text().splitlines()
            if line.strip() and not line.strip().startswith(".")
        ]
        for idx in range(n):
            g = got[idx * 4 : idx * 4 + 4]
            e = expected[idx * 4 : idx * 4 + 4]
            if g != e:
                ins = asm_lines[idx] if idx < len(asm_lines) else f"#{idx}"
                raise AssertionError(
                    f"AArch64 privileged matrix mismatch at #{idx + 1} (`{ins}`): "
                    f"self_host/30_backends/aarch64.dew={g.hex().upper()} vs llvm-mc={e.hex().upper()}"
                )
        raise AssertionError(
            f"AArch64 privileged matrix byte length mismatch: {len(got)} vs {len(expected)}"
        )
    return len(got) // 4, len(got)


def verify_rv64_priv_matrix(args, directory):
    got = (directory / "rv64_priv_matrix.bin").read_bytes()
    obj = directory / "rv64-priv-matrix.o"
    expected_bin = directory / "rv64-priv-matrix-llvm.bin"
    run(
        args.llvm_mc,
        "-triple=riscv64",
        "-mattr=+zicsr,+zifencei",
        "-filetype=obj",
        str(directory / "rv64_priv_matrix.s"),
        "-o",
        str(obj),
    )
    run(args.llvm_objcopy, "--only-section=.text", "-O", "binary", str(obj), str(expected_bin))
    expected = expected_bin.read_bytes()
    if got != expected:
        n = min(len(got), len(expected)) // 4
        asm_lines = [
            line for line in (directory / "rv64_priv_matrix.s").read_text().splitlines()
            if line.strip() and not line.strip().startswith(".")
        ]
        for idx in range(n):
            g = got[idx * 4 : idx * 4 + 4]
            e = expected[idx * 4 : idx * 4 + 4]
            if g != e:
                ins = asm_lines[idx] if idx < len(asm_lines) else f"#{idx}"
                raise AssertionError(
                    f"RV64 privileged matrix mismatch at #{idx + 1} (`{ins}`): "
                    f"self_host/30_backends/riscv64.dew={g.hex().upper()} vs llvm-mc={e.hex().upper()}"
                )
        raise AssertionError(
            f"RV64 privileged matrix byte length mismatch: {len(got)} vs {len(expected)}"
        )
    return len(got) // 4, len(got)


def verify_rv64_priv_corpus(runner, directory):
    all_forms = load_dec_forms(TABLES / "riscv.dec")
    priv_forms = [form for form in all_forms if form.name in RV64_PRIV_FORM_KINDS]
    found_names = {form.name for form in priv_forms}
    missing = sorted(set(RV64_PRIV_FORM_KINDS) - found_names)
    if missing:
        raise AssertionError(f"encoders/tables/riscv.dec missing RV64 privileged forms: {missing}")

    corpus = native_corpus.load_corpus(TABLES / "native-llvm-known-answers.json.gz")
    priv_mnemonics = {form.name.split(":", 1)[-1].split("#", 1)[0] for form in priv_forms}
    filtered = {
        "arm_mnemonics": corpus.get("arm_mnemonics", {}),
        "vectors": {
            "riscv": [v for v in corpus["vectors"]["riscv"] if v[0] in priv_mnemonics]
        },
    }
    cases_path = directory / "rv64_priv_corpus_cases.tsv"

    def encode_case(index, case_args, expected):
        form = priv_forms[index]
        kind = RV64_PRIV_FORM_KINDS[form.name]
        by_name = {field.name: value for field, value in zip(form.fields, case_args)}
        a0 = a1 = a2 = 0
        if kind <= 2:
            a0, a1, a2 = by_name["rd"], by_name["csr"], by_name["rs1"]
        elif kind <= 5:
            a0, a1, a2 = by_name["rd"], by_name["csr"], by_name["zimm5"]
        elif kind == 6:
            a0, a1 = by_name["rs1"], by_name["rs2"]
        elif kind == 7:
            # Canonical fence.i has zero reserved fields (imm12=rs1=rd=0).
            if by_name.get("imm12", 0) or by_name.get("rs1", 0) or by_name.get("rd", 0):
                return ""
        word = int.from_bytes(expected, "little")
        return f"{kind}\t{a0}\t{a1}\t{a2}\t{word}\n"

    with cases_path.open("w", encoding="utf-8") as stream:
        summary, identified, matched = native_corpus.match_known_answers(
            "riscv",
            filtered,
            priv_forms,
            stream,
            encode_case,
            set(),
            directory,
        )
    if identified != len(RV64_PRIV_FORM_KINDS) or matched == 0:
        raise AssertionError(f"unexpected RV64 privileged corpus coverage: {summary}")
    out = run(str(runner), "--verify-cases", str(cases_path)).decode().strip()
    return [summary, *out.splitlines()]


def verify_rv64_bitmanip_matrix(args, directory):
    got = (directory / "rv64_bitmanip_matrix.bin").read_bytes()
    obj = directory / "rv64-bitmanip-matrix.o"
    expected_bin = directory / "rv64-bitmanip-matrix-llvm.bin"
    run(
        args.llvm_mc,
        "-triple=riscv64",
        "-mattr=+zba,+zbb",
        "-filetype=obj",
        str(directory / "rv64_bitmanip_matrix.s"),
        "-o",
        str(obj),
    )
    run(args.llvm_objcopy, "--only-section=.text", "-O", "binary", str(obj), str(expected_bin))
    expected = expected_bin.read_bytes()
    if got != expected:
        n = min(len(got), len(expected)) // 4
        asm_lines = [
            line for line in (directory / "rv64_bitmanip_matrix.s").read_text().splitlines()
            if line.strip() and not line.strip().startswith(".")
        ]
        for idx in range(n):
            g = got[idx * 4 : idx * 4 + 4]
            e = expected[idx * 4 : idx * 4 + 4]
            if g != e:
                ins = asm_lines[idx] if idx < len(asm_lines) else f"#{idx}"
                raise AssertionError(
                    f"RV64 Zba/Zbb matrix mismatch at #{idx + 1} (`{ins}`): "
                    f"self_host/30_backends/riscv64.dew={g.hex().upper()} vs llvm-mc={e.hex().upper()}"
                )
        raise AssertionError(
            f"RV64 Zba/Zbb matrix byte length mismatch: {len(got)} vs {len(expected)}"
        )
    return len(got) // 4, len(got)


def verify_rv64_bitmanip_corpus(runner, directory):
    all_forms = load_dec_forms(TABLES / "riscv.dec")
    bm_forms = [form for form in all_forms if form.name in RV64_BITMANIP_FORM_KINDS]
    found_names = {form.name for form in bm_forms}
    missing = sorted(set(RV64_BITMANIP_FORM_KINDS) - found_names)
    if missing:
        raise AssertionError(f"encoders/tables/riscv.dec missing RV64 Zba/Zbb forms: {missing}")

    corpus = native_corpus.load_corpus(TABLES / "native-llvm-known-answers.json.gz")
    bm_mnemonics = {form.name.split(":", 1)[-1].split("#", 1)[0] for form in bm_forms}
    filtered = {
        "arm_mnemonics": corpus.get("arm_mnemonics", {}),
        "vectors": {
            "riscv": [v for v in corpus["vectors"]["riscv"] if v[0] in bm_mnemonics]
        },
    }
    cases_path = directory / "rv64_bitmanip_corpus_cases.tsv"

    def encode_case(index, case_args, expected):
        form = bm_forms[index]
        kind = RV64_BITMANIP_FORM_KINDS[form.name]
        by_name = {field.name: value for field, value in zip(form.fields, case_args)}
        a0 = by_name["rd"]
        a1 = by_name["rs1"]
        a2 = by_name.get("rs2", by_name.get("shamtd", by_name.get("shamtw", 0)))
        word = int.from_bytes(expected, "little")
        return f"{kind}\t{a0}\t{a1}\t{a2}\t{word}\n"

    with cases_path.open("w", encoding="utf-8") as stream:
        summary, identified, matched = native_corpus.match_known_answers(
            "riscv",
            filtered,
            bm_forms,
            stream,
            encode_case,
            set(),
            directory,
        )
    if identified != len(RV64_BITMANIP_FORM_KINDS) or matched == 0:
        raise AssertionError(f"unexpected RV64 Zba/Zbb corpus coverage: {summary}")
    out = run(str(runner), "--verify-cases", str(cases_path)).decode().strip()
    return [summary, *out.splitlines()]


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
                f"matrix instruction #{index} (`{asm_line}`) emitted {length} bytes in self_host/30_backends/x86.dew"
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
                    f"self_host/30_backends/x86.dew={got_slice.hex().upper()} vs llvm-mc={single_exp.hex().upper()}"
                )
            offset += length
        raise AssertionError(
            f"matrix length mismatch: self_host/30_backends/x86.dew={len(got)} bytes vs llvm-mc={len(expected)} bytes"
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
            f"({matrix_count + alu_count} total from self_host/30_backends/x86.dew)"
        )

        ka_out = run(str(runner), "--known-answers", str(TABLES / "x86-known-answers.csv.gz")).decode().strip()
        report.extend(ka_out.splitlines())

        rv_runner = build_dew_runner(
            args.compiler, directory, "check_rv64_priv_encoder", RV64_PRIV_RUNNER_SOURCES
        )
        rv_unit_out = run(str(rv_runner), "--unit").decode().strip()
        report.extend(rv_unit_out.splitlines())

        run(str(rv_runner), "--emit-matrix", str(directory))
        rv_matrix_count, rv_matrix_bytes = verify_rv64_priv_matrix(args, directory)
        report.append(
            f"RV64 privileged LLVM MC matrix: {rv_matrix_count} byte-identical instructions "
            f"({rv_matrix_bytes} bytes, all 12 encoders in self_host/30_backends/riscv64.dew)"
        )
        report.extend(verify_rv64_priv_corpus(rv_runner, directory))

        rv_bm_runner = build_dew_runner(
            args.compiler, directory, "check_rv64_bitmanip_encoder", RV64_BITMANIP_RUNNER_SOURCES
        )
        rv_bm_unit_out = run(str(rv_bm_runner), "--unit").decode().strip()
        report.extend(rv_bm_unit_out.splitlines())

        run(str(rv_bm_runner), "--emit-matrix", str(directory))
        rv_bm_matrix_count, rv_bm_matrix_bytes = verify_rv64_bitmanip_matrix(args, directory)
        report.append(
            f"RV64 Zba/Zbb LLVM MC matrix: {rv_bm_matrix_count} byte-identical instructions "
            f"({rv_bm_matrix_bytes} bytes, all 33 Zba/Zbb forms in self_host/30_backends/riscv64.dew)"
        )
        report.extend(verify_rv64_bitmanip_corpus(rv_bm_runner, directory))

        arm_runner = build_dew_runner(
            args.compiler, directory, "check_arm64_priv_encoder", ARM64_PRIV_RUNNER_SOURCES
        )
        arm_unit_out = run(str(arm_runner), "--unit").decode().strip()
        report.extend(arm_unit_out.splitlines())

        run(str(arm_runner), "--emit-matrix", str(directory))
        arm_matrix_count, arm_matrix_bytes = verify_arm64_priv_matrix(args, directory)
        report.append(
            f"AArch64 privileged LLVM MC matrix: {arm_matrix_count} byte-identical instructions "
            f"({arm_matrix_bytes} bytes, all 12 encoders in self_host/30_backends/aarch64.dew)"
        )

    elapsed = time.monotonic() - t0
    version_lines = [line.strip() for line in run(args.llvm_mc, "--version").decode().splitlines() if line.strip()]
    assembler = next((line for line in version_lines if "LLVM version" in line), version_lines[0])
    result = "\n".join([assembler, "", *report, f"elapsed: {elapsed:.3f}s"]) + "\n"
    (ARTIFACTS / "encoder-report.txt").write_text(result)
    print(result, end="")


if __name__ == "__main__":
    main()
