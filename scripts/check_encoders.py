"""Standalone encoder reference table checks (Rust x86-64 corpus vs LLVM)."""

import argparse
import gzip
import os
from pathlib import Path
import subprocess
import tempfile

from check_native_encoder_corpus import load_corpus


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "encoders" / "tables"
ARTIFACTS = ROOT / "build" / "encoders"


def run(*args, env=None, stdin=None):
    result = subprocess.run(args, cwd=ROOT, input=stdin, env=env, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"{args}: {result.stderr.decode()}\n{result.stdout.decode()}")
    return result.stdout


def compile_assembly(args, directory, triple, name, text, features=()):
    assembly = directory / (name + ".s")
    obj = directory / (name + ".o")
    binary = directory / (name + ".bin")
    assembly.write_text(text)
    run(args.llvm_mc, f"-triple={triple}", *features, "-filetype=obj", assembly, "-o", obj)
    run(args.llvm_objcopy, "--only-section=.text", "-O", "binary", obj, binary)
    return binary


def x86_assembly():
    names64 = ("rax", "rcx", "rdx", "rbx", "rsp", "rbp", "rsi", "rdi", *[f"r{i}" for i in range(8, 16)])
    names32 = ("eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi", *[f"r{i}d" for i in range(8, 16)])
    yield ".text"
    for left in range(16):
        for right in range(16):
            for suffix, registers in (("l", names32), ("q", names64)):
                for mnemonic in ("add", "sub", "and", "or", "xor", "cmp", "imul", "mov", "adc", "sbb"):
                    yield f"{mnemonic}{suffix} %{registers[left]}, %{registers[right]}"
                for mnemonic in ("cmovne", "bt", "bsf", "bsr", "xadd"):
                    yield f"{mnemonic}{suffix} %{registers[left]}, %{registers[right]}"
            for mnemonic in ("paddd", "pxor", "psubb", "pcmpeqd", "addps", "addsd", "sqrtsd", "movaps"):
                yield f"{mnemonic} %xmm{left}, %xmm{right}"
            yield f"vpaddd %ymm{left}, %ymm{right}, %ymm{(left + right) % 16}"
            yield f"vpxord %zmm{left + 16}, %zmm{right}, %zmm{(left + right) % 32} {{%k3}}{{z}}"
            yield f"movq -129(%{names64[left]},%r10,4), %{names64[right]}"
            yield f"movq %{names64[right]}, 127(%{names64[left]},%r11,2)"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--llvm-mc", default="llvm-mc")
    parser.add_argument("--llvm-objcopy", default="llvm-objcopy")
    parser.add_argument("--wasm-tools", default="wasm-tools")
    parser.add_argument("--cargo", default="cargo")
    args = parser.parse_args()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    report = []
    native_corpus = load_corpus(TABLES / "native-llvm-known-answers.json.gz")
    with tempfile.TemporaryDirectory(prefix="dew-encoders-", dir=ARTIFACTS) as path:
        directory = Path(path)
        oracle_path = compile_assembly(args, directory, "x86_64", "x86-matrix", "\n".join(x86_assembly()) + "\n")
        corpus = directory / "x86.csv"
        corpus.write_bytes(gzip.decompress((TABLES / "x86-known-answers.csv.gz").read_bytes()))
        x64_corpus = directory / "llvm-x64.tsv"
        x64_corpus.write_text("".join(
            f"{hexadecimal}\t{mnemonic}\t{source}\n"
            for mnemonic, hexadecimal, source in native_corpus["vectors"]["x86_64"]
        ))
        env = dict(os.environ, CARGO_TARGET_DIR=str(ARTIFACTS / "cargo"),
                   DEWDROP_X64_LLVM_CORPUS=str(x64_corpus),
                   DEWDROP_X64_LLVM_GAPS=str(ARTIFACTS / "x86-64-unverified-llvm-vectors.tsv"),
                   DEWDROP_X86_CORPUS=str(corpus), DEWDROP_X86_ORACLE=str(oracle_path))
        cargo = Path(args.cargo)
        if cargo.is_absolute() and (cargo.parent / "rustc").is_file():
            env["PATH"] = str(cargo.parent) + os.pathsep + env.get("PATH", "")
        rust = run(args.cargo, "test", "--locked", "--manifest-path", "encoders/x86_full/Cargo.toml", "--",
                   "--nocapture", env=env)
        report += [line for line in rust.decode().splitlines() if line.startswith(("x86:", "x86-64:", "x86-64 LLVM corpus:"))]
    assembler = run(args.llvm_mc, "--version").decode().splitlines()[1].strip()
    wasm_tools = run(args.wasm_tools, "--version").decode().strip()
    result = "\n".join([assembler, wasm_tools, "", *report]) + "\n"
    (ARTIFACTS / "encoder-report.txt").write_text(result)
    print(result, end="")


if __name__ == "__main__":
    main()
