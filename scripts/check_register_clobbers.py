"""Exercise the self-hosted x86-64 register clobber checks."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from build_self_host import ROOT, source_files


PROLOGUE = "    native_prologue(code, arity, homes, function, module, if has_vectors"
LOOP_FAULT = """fn inject_loop_clobber(code: Words, tape: Words) -> Unit {
    var parameter = 7u32;
    while parameter < tape.length {
        if tape[parameter] == 1 && tape[parameter + 1] != 0 {
            let home = tape[parameter + 1];
            let reg = x86_home_reg(code, home);
            let last = tape[parameter + 4];
            var edge = last + 7;
            while reg < 16 && edge < tape.length {
                let header = tape[edge + 2];
                if tape[edge] == 23 && parameter < header && header <= last {
                    var value = last + 7;
                    while value < edge {
                        let target = x86_clobber_home(code, tape, value);
                        if is_instruction(tape[value]) && target < 16 && target != reg {
                            // Reassign the register after its textual use, before the backedge.
                            tape[value + 5] = home;
                            return;
                        }
                        value = value + 7;
                    }
                }
                edge = edge + 7;
            }
        }
        parameter = parameter + 7;
    }
}
"""
FAULT = """    var first_parameter = 0u32;
    var parameter = 7u32;
    while parameter < tape.length {
        if tape[parameter] == 1 {
            let home = tape[parameter + 1];
            while pmap.length < arity { pmap.push(pmap.length); }
            if vector_type(tape[parameter + 6]) {
                // Keep the vector in a volatile register through a foreign call.
                pmap[home] = 2147483652u32;
                tape[parameter + 5] = pmap[home];
                break;
            }
            if first_parameter != 0 {
                // Copy both incoming parameters into the first parameter's register.
                pmap[home] = tape[first_parameter + 1];
                tape[parameter + 1] = pmap[home];
                break;
            }
            first_parameter = parameter;
        }
        parameter = parameter + 7;
    }
"""


def compile_object(compiler, sources, flag=None):
    options = ("-Dtarget=x86_64", "-Dos=linux")
    if flag is not None:
        options += (f"-Dclobber={flag}",)
    return subprocess.run((compiler, *options, *sources), cwd=ROOT, capture_output=True)


def require_object(result, label):
    if result.returncode or result.stderr or not result.stdout.startswith(b"\x7fELF"):
        raise AssertionError(f"{label}: status {result.returncode}, stderr {result.stderr!r}")
    return result.stdout


def check_parity(compiler, sources):
    cases = (
        (ROOT / "fixtures" / "guarded-patterns.dew",),
        (ROOT / "fixtures" / "simd-loops.dew",),
        sources,
    )
    for inputs in cases:
        expected = require_object(compile_object(compiler, inputs), inputs[0].name)
        for flag in ("false", "true"):
            actual = require_object(compile_object(compiler, inputs, flag), inputs[0].name)
            if actual != expected:
                raise AssertionError(f"{inputs[0].name}: -Dclobber={flag} changed object bytes")


def build_fault_compiler(compiler, platform, sources, work):
    emitter = next(path for path in sources if path.name == "native_tape.dew")
    implementation = emitter.read_text(encoding="utf-8")
    if implementation.count(PROLOGUE) != 1:
        raise AssertionError("expected one point to inject a bad register plan")
    mutated = work / emitter.name
    loop_guard = (
        '    if feature_word(u32_pair(module[function], module[function + 1]), "loop_overlap") {\n'
        '        inject_loop_clobber(code, tape);\n'
        '    } else {\n'
    )
    injection = loop_guard + "".join("    " + line for line in FAULT.splitlines(keepends=True)) + "    }\n"
    mutated.write_text(implementation.replace(PROLOGUE, injection + PROLOGUE) + LOOP_FAULT, encoding="utf-8")
    inputs = tuple(mutated if path == emitter else path for path in sources)
    os, arch = platform.split("-", 1)
    obj = work / "injected.o"
    binary = work / ("injected.exe" if os == "windows" else "injected")
    with obj.open("wb") as output:
        subprocess.run((compiler, f"-Dtarget={arch}", f"-Dos={os}", *inputs),
                       cwd=ROOT, stdout=output, check=True)
    subprocess.run((sys.executable, ROOT / "scripts" / "link_native.py", platform, obj,
                    binary, "--compiler-host", "--runtime-dew", compiler), cwd=ROOT, check=True)
    return binary


def check_injected_faults(compiler, platform, sources):
    with tempfile.TemporaryDirectory(prefix="clobber-check-", dir=ROOT / "build") as directory:
        work = Path(directory)
        faulty = build_fault_compiler(compiler, platform, sources, work)
        cases = (
            ("overlap", "export fn add(a: U32, b: U32) -> U32 { a + b }\n",
             b"r8 has overlapping live values"),
            ("call", "extern fn touch() -> Unit;\n"
             "export fn keep(v: U32x4) -> U32 { touch(); simd_extract(v, 0) }\n",
             b"xmm4 is live across a call"),
            ("backedge", """export fn loop_overlap(v: U32, n: U32) -> U32 {
    let mut i = 0u32
    let mut s = 0u32
    while i < n {
        s = s + v
        let t = i * 3u32 + 1u32
        s = s + t
        i = i + 1u32
    }
    s
}
""", b"has overlapping live values"),
        )
        for name, text, diagnostic in cases:
            fixture = work / f"{name}.dew"
            fixture.write_text(text, encoding="utf-8")
            original = require_object(compile_object(compiler, (fixture,), "true"), name)
            expected = require_object(compile_object(faulty, (fixture,)), name)
            if expected == original:
                raise AssertionError(f"{name}: the injected register fault did not change the object")
            actual = require_object(compile_object(faulty, (fixture,), "false"), name)
            if actual != expected:
                raise AssertionError(f"{name}: disabling verification changed the object")
            result = compile_object(faulty, (fixture,), "true")
            if result.returncode != 1 or result.stdout or diagnostic not in result.stderr:
                raise AssertionError(f"{name}: status {result.returncode}, "
                                     f"{len(result.stdout)} output bytes, stderr {result.stderr!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform")
    parser.add_argument("compiler", type=Path)
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    sources = tuple(source_files(executable=True))
    check_parity(compiler, sources)
    check_injected_faults(compiler, args.platform, sources)
    print("Clobber flag output parity and injected register faults passed")


if __name__ == "__main__":
    main()
