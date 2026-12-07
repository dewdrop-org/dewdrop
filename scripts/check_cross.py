"""Run the native AArch64 and RV64 regression fixtures under Linux QEMU user mode."""

import argparse
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import subprocess
import tempfile

from checked_runtime import add_runtime_selection
from native_link import CALLBACK_HOST, REGISTER_HOST, assemble_linux, check_freestanding, linux_objects
from self_host_matrix import BOOTSTRAP_NATIVE_TARGETS


ROOT = Path(__file__).resolve().parents[1]
RVV_CPU = "rv64,v=true,vext_spec=v1.0,elen=64"
RVV_FIXTURES = frozenset({
    "simd-lanes.dew", "simd-loops.dew", "native-registers.dew",
    "simd-fp16.dew", "simd-encoder-gaps.dew", "rvv-variant-pressure.dew",
})
FIXTURES = (
    "hard_slice.dw", "reference.dew", "scalars.dew", "ir-proofs.dew", "ir-pruning.dew",
    "ssa-followups.dew", "simd-lanes.dew", "simd-loops.dew", "native-registers.dew",
    "review-regressions.dew", "simd-fp16.dew", "simd-encoder-gaps.dew", "growable-arrays.dew",
    "rvv-variant-pressure.dew",
)


def run(*args, status=0):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=120)
    if result.returncode != status:
        raise AssertionError(
            f"{' '.join(map(str, args))} exited {result.returncode}; expected {status}\n"
            f"{result.stdout.decode(errors='replace')}{result.stderr.decode(errors='replace')}"
        )
    return result.stdout, result.stderr


def body(args, obj, function):
    name = f"dw_{function}"
    symbols, _ = run(args.readelf, "-Ws", obj)
    for line in symbols.splitlines():
        fields = line.split()
        if len(fields) >= 8 and fields[3] == b"FUNC" and fields[-1] == name.encode():
            start = int(fields[1], 16)
            size = int(fields[2])
            if size:
                break
    else:
        raise AssertionError(f"{obj}: missing function extent for {name}")
    # Older LLVM decodes trailing constant data even with --disassemble-symbols.
    out, _ = run(args.objdump, "-d", f"--disassemble-symbols={name}",
                 f"--stop-address={start + size:#x}", obj)
    if f"<{name}>:".encode() not in out or b"<unknown>" in out:
        raise AssertionError(out.decode())
    return out


def link_program(args, work, target, shared, obj, exe, extra=()):
    probes = assemble_linux(args.clang, target, work, extra)
    run(args.lld, "-flavor", "gnu", "-static", "--build-id=none", *shared, *probes, obj, "-o", exe)


def x86_simd_oracle(args, work):
    target = "x86_64"
    shared = linux_objects(args, work, target)
    source = ROOT / "fixtures/simd-encoder-gaps.dew"
    obj = work / "x86_64-simd-encoder-gaps.o"
    exe = work / "x86_64-simd-encoder-gaps"
    run(args.compiler, f"-Dtarget={target}", source, obj)
    link_program(args, work, target, shared, obj, exe)
    native = platform.system() == "Linux" and platform.machine().lower() in ("x86_64", "amd64")
    command = (exe,) if native else (args.qemu_x86_64, "-cpu", "max", exe)
    out, err = run(*command)
    if len(out) != 22 * 16 or err:
        raise AssertionError(f"x86_64 SIMD oracle produced {len(out)} bytes and {err!r}")
    return out


def check_target(args, work, target, qemu, simd_expected):
    arm = target == "aarch64"
    machine = b"AArch64" if arm else b"RISC-V"
    relocation = b"R_AARCH64_CALL26" if arm else b"R_RISCV_CALL_PLT"
    shared = linux_objects(args, work, target)

    for fixture in FIXTURES:
        obj = work / f"{target}-{fixture}.o"
        exe = work / f"{target}-{fixture}"
        half = fixture == "simd-fp16.dew"
        profile = target + "-fp16" if half else target
        run(args.compiler, f"-Dtarget={profile}", ROOT / "fixtures" / fixture, obj)
        header, _ = run(args.readelf, "-hrW", obj)
        if not re.search(rb"Machine:\s+" + machine + rb"\b", header):
            raise AssertionError(f"wrong ELF machine in {obj}")
        if fixture == "hard_slice.dw" and relocation not in header:
            raise AssertionError(f"missing native call relocation in {obj}")
        if fixture == "simd-loops.dew":
            asm = body(args, obj, "sum_bytes")
            if (b"uaddlv" if arm else b"vwredsumu.vs") not in asm:
                raise AssertionError(f"missing SIMD byte reduction in {obj}")
            count = body(args, obj, "count_x")
            if (b"cmeq" if arm else b"vcpop.m") not in count:
                raise AssertionError(f"missing SIMD predicate reduction in {obj}")
            vector_loop = body(args, obj, "vector_loop")
            if re.search(rb"\b(?:ldr|str)\s+q\d+\b|\bv[ls]e8\.v\b", vector_loop):
                raise AssertionError(f"vector phi loop spilled in {obj}")
        if half:
            assembly = body(args, obj, "half_math")
            if arm and not re.search(rb"\bfadd\s+v\d+\.8h", assembly):
                raise AssertionError(f"missing AArch64 FP16 arithmetic in {obj}")
            if not arm:
                attrs, _ = run(args.readelf, "-A", obj)
                if b"_zvfh1p0" not in attrs or b"vfadd.vv" not in assembly:
                    raise AssertionError(f"missing RVV FP16 arithmetic or attributes in {obj}")
        if fixture == "simd-encoder-gaps.dew":
            assembly, _ = run(args.objdump, "-d", obj)
            required = (
                (b"add\t", b"sub\t", b"mul\t", b"and\t", b"orr\t", b"eor\t",
                 b"fadd\t", b"fsub\t", b"fmul\t", b"fdiv\t") if arm else
                (b"vadd.vv", b"vsub.vv", b"vmul.vv", b"vand.vv", b"vor.vv", b"vxor.vv",
                 b"vfadd.vv", b"vfsub.vv", b"vfmul.vv", b"vfdiv.vv")
            )
            missing = [mnemonic.decode() for mnemonic in required if mnemonic not in assembly]
            if missing:
                raise AssertionError(f"{target} SIMD fixture omitted operations: {missing}")
        if not arm and fixture in ("simd-lanes.dew", "simd-loops.dew", "native-registers.dew",
                                   "simd-fp16.dew", "simd-encoder-gaps.dew"):
            assembly, _ = run(args.objdump, "-d", obj)
            if re.search(rb"\bv(?:2[4-9]|3[01])\b", assembly):
                raise AssertionError(f"RV64 variant-CC function clobbers v24-v31 in {obj}")
        if not arm and fixture == "rvv-variant-pressure.dew":
            assembly = body(args, obj, "clobber_vec")
            if re.search(rb"\bv(?:2[4-9]|3[01])\b", assembly):
                raise AssertionError(f"RV64 variant-CC pressure function clobbers v24-v31 in {obj}")
            if b"vse8.v" not in assembly or b"vle8.v" not in assembly:
                raise AssertionError(f"RV64 variant-CC pressure fixture did not exercise vector spills in {obj}")

        extra = []
        if fixture == "native-registers.dew":
            extra.append(REGISTER_HOST)
            if re.search(rb"\bsp\b", body(args, obj, "leaf")):
                raise AssertionError(f"scalar leaf allocated a stack frame in {obj}")
            pressure = body(args, obj, "pressure")
            stack_store = rb"\bstr\s+x\d+, \[sp," if arm else rb"\bsd\s+\w+, 0x[\da-f]+\(sp\)"
            vec_store, vec_load = (b"str\tq", b"ldr\tq") if arm else (b"vse8.v", b"vle8.v")
            if not re.search(stack_store, pressure) or vec_store not in pressure or vec_load not in pressure:
                raise AssertionError(f"register-pressure fixture failed to exercise spills in {obj}")

        if fixture == "hard_slice.dw":
            extra.extend(CALLBACK_HOST)
        link_program(args, work, target, shared, obj, exe, extra)
        headers, _ = run(args.readelf, "-ldW", exe)
        symbols, _ = run(args.readelf, "-sW", exe)
        check_freestanding(headers, symbols)
        features = ",zvfh=true,zfhmin=true" if half else ""
        uses_rvv = (not arm) and (fixture in RVV_FIXTURES)
        if arm:
            command = (qemu, "-cpu", "max", exe) if half else (qemu, exe)
        elif uses_rvv:
            command = (qemu, "-cpu", f"{RVV_CPU},vlen=128{features}", exe)
        else:
            attrs, _ = run(args.readelf, "-A", obj)
            if b"_v1p0" in attrs or b"Tag_RISCV_arch" not in attrs:
                raise AssertionError(f"scalar RV64 object {fixture} emitted unexpected ISA attributes: {attrs!r}")
            command = (qemu, "-cpu", "rv64,v=false", exe)
        hard = fixture == "hard_slice.dw"
        simd = fixture == "simd-encoder-gaps.dew"
        expected = (bytes.fromhex((ROOT / "fixtures/hard_slice.hex").read_text()) if hard else
                    simd_expected if simd else b"")
        out, err = run(*command, status=0 if hard or simd else 42)
        if out != expected or err:
            raise AssertionError(f"{target} {fixture} produced {out!r} {err!r}")
        if hard:
            for mode in ("trap", "callback-trap"):
                out, err = run(*command, mode, status=70)
                if out or b"assertion failed" not in err:
                    raise AssertionError(f"{target} {mode} produced {out!r} {err!r}")
        if not arm and fixture in ("simd-lanes.dew", "simd-loops.dew", "native-registers.dew",
                                   "simd-fp16.dew", "simd-encoder-gaps.dew"):
            status = 0 if simd else 42
            out, err = run(qemu, "-cpu", f"{RVV_CPU},vlen=256{features}", exe, status=status)
            if out != expected or err:
                raise AssertionError(f"{fixture} at RVV VLEN=256 produced {out!r} {err!r}")
    print(f"{target}: {len(FIXTURES)} fixtures passed")


def check_rv64_emitters(args, work):
    """Compare execution, not object bytes or bootstrap-specific instruction selection."""
    shared = linux_objects(args, work, "riscv64")
    for name in ("rvv-variant-pressure", "loop-carried-branches"):
        source = ROOT / "fixtures" / f"{name}.dew"
        for kind in ("bootstrap", "self-host"):
            obj = work / f"{name}-{kind}.o"
            exe = obj.with_suffix("")
            if kind == "bootstrap":
                run(args.compiler, "-Dtarget=riscv64", source, obj)
            else:
                data, _ = run(args.self_host, "-Dtarget=riscv64", source)
                obj.write_bytes(data)
            link_program(args, work, "riscv64", shared, obj, exe)
            for vlen in (128, 256):
                output = run(args.qemu_riscv64, "-cpu", f"{RVV_CPU},vlen={vlen}", exe, status=42)
                if output != (b"", b""):
                    raise AssertionError(f"{kind} {name} at VLEN={vlen}: {output!r}")
        print(f"rv64: bootstrap and self-host agree on {name} (VLEN=128,256)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=ROOT / "build/dewdrop")
    parser.add_argument("--self-host", type=Path, help="also execute the shared RV64 emitter fixtures")
    add_runtime_selection(parser)
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--objdump", default="llvm-objdump")
    parser.add_argument("--readelf", default="readelf")
    parser.add_argument("--qemu-x86-64", default=shutil.which("qemu-x86_64") or
                        shutil.which("qemu-x86_64-static") or "qemu-x86_64-static")
    parser.add_argument("--qemu-aarch64", default=shutil.which("qemu-aarch64") or "qemu-aarch64-static")
    parser.add_argument("--qemu-riscv64", default=shutil.which("qemu-riscv64") or "qemu-riscv64-static")
    args = parser.parse_args()
    args.compiler_host = False
    if args.runtime_bootstrap is None and args.runtime_dew is None:
        args.runtime_bootstrap = Path(args.compiler)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryDirectory(prefix="dewdrop-cross-") as directory:
        work = Path(directory)
        if args.self_host:
            check_rv64_emitters(args, work)
        simd_expected = x86_simd_oracle(args, work)
        launchers = {"aarch64": args.qemu_aarch64, "riscv64": args.qemu_riscv64}
        for target in BOOTSTRAP_NATIVE_TARGETS:
            if target != "x86_64":
                check_target(args, work, target, launchers[target], simd_expected)


if __name__ == "__main__":
    main()
