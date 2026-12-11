"""Run the native AArch64 and RV64 regression fixtures under Linux QEMU user mode."""

import argparse
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import tempfile

from checked_runtime import add_runtime_selection
from native_link import assemble_linux, check_freestanding, linux_objects
from self_host_matrix import SELF_HOST_NATIVE_TARGETS


ROOT = Path(__file__).resolve().parents[1]
RVV_CPU = "rv64,v=true,vext_spec=v1.0,elen=64"
RVV_FIXTURES = frozenset({
    "simd-lanes.dew", "simd-loops.dew",
    "simd-fp16.dew", "rvv-variant-pressure.dew",
    "checked/utf8.dew", "checked/codec-ranges.dew", "checked/json_edges.dew",
})
FIXTURES = (
    "self-host-native.dew", "ir-pruning.dew",
    "ssa-followups.dew", "simd-lanes.dew", "simd-loops.dew",
    "simd-fp16.dew", "growable-arrays.dew",
    "rvv-variant-pressure.dew", "loop-carried-branches.dew",
    "auto-vec-loops.dew",
    "checked/utf8.dew", "checked/codec-ranges.dew", "checked/json_edges.dew",
)


def run(*args, status=0):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=120)
    if result.returncode != status:
        raise AssertionError(
            f"{' '.join(map(str, args))} exited {result.returncode}; expected {status}\n"
            f"{result.stdout.decode(errors='replace')}{result.stderr.decode(errors='replace')}"
        )
    return result.stdout, result.stderr


def compile_dew(compiler, profile, source, output, extra_flags=()):
    data, _ = run(compiler, f"-Dtarget={profile}", "-Dos=linux", *extra_flags, source)
    output.write_bytes(data)


def body(args, obj, function, extra_objdump=()):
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
    out, _ = run(args.objdump, "-d", *extra_objdump, f"--disassemble-symbols={name}",
                 f"--stop-address={start + size:#x}", obj)
    if f"<{name}>:".encode() not in out or b"<unknown>" in out:
        raise AssertionError(out.decode())
    return out


def link_program(args, work, target, shared, obj, exe, extra=()):
    probes = assemble_linux(args.clang, target, work, extra)
    run(args.lld, "-flavor", "gnu", "-static", "--build-id=none", *shared, *probes, obj, "-o", exe)


def check_target(args, work, target, qemu):
    arm = target == "aarch64"
    machine = b"AArch64" if arm else b"RISC-V"
    relocation = b"R_AARCH64_CALL26" if arm else b"R_RISCV_CALL_PLT"
    shared = linux_objects(args, work, target)

    extra_objdump = () if arm else ("--mattr=+v,+zvfh,+zba,+zbb",)
    for fixture in FIXTURES:
        tag = fixture.replace("/", "-")
        obj = work / f"{target}-{tag}.o"
        exe = work / f"{target}-{tag}"
        half = fixture == "simd-fp16.dew"
        profile = target + "-fp16" if half else target
        compile_dew(args.compiler, profile, ROOT / "fixtures" / fixture, obj)
        header, _ = run(args.readelf, "-hrW", obj)
        if not re.search(rb"Machine:\s+" + machine + rb"\b", header):
            raise AssertionError(f"wrong ELF machine in {obj}")
        if fixture == "self-host-native.dew" and relocation not in header:
            raise AssertionError(f"missing native call relocation in {obj}")
        if fixture == "simd-loops.dew":
            asm = body(args, obj, "sum_bytes", extra_objdump)
            if arm:
                if b"uaddlv" not in asm and not re.search(rb"\badd\tv\d+\.16b", asm):
                    raise AssertionError(f"missing SIMD byte reduction in {obj}")
            elif b"vwredsumu.vs" not in asm:
                raise AssertionError(f"missing SIMD byte reduction in {obj}")
            count = body(args, obj, "count_x", extra_objdump)
            if (b"cmeq" if arm else b"vcpop.m") not in count:
                raise AssertionError(f"missing SIMD predicate reduction in {obj}")
            vector_loop = body(args, obj, "vector_loop", extra_objdump)
            if re.search(rb"\b(?:ldr|str)\s+q\d+\b|\bv[ls]e8\.v\b", vector_loop):
                raise AssertionError(f"vector phi loop spilled in {obj}")
        if half:
            assembly = body(args, obj, "half_math", extra_objdump)
            if arm and not re.search(rb"\bfadd\s+v\d+\.8h", assembly):
                raise AssertionError(f"missing AArch64 FP16 arithmetic in {obj}")
            if not arm and b"vfadd.vv" not in assembly:
                raise AssertionError(f"missing RVV FP16 arithmetic in {obj}")
        if fixture == "auto-vec-loops.dew" and arm:
            daxpy_add = body(args, obj, "daxpy_add_f64", extra_objdump)
            if b"fmla" not in daxpy_add:
                raise AssertionError(f"missing AArch64 NEON fmla in auto-vec-loops.dew daxpy_add_f64:\n{daxpy_add.decode()}")
            daxpy_sub = body(args, obj, "daxpy_sub_f64", extra_objdump)
            if b"fmls" not in daxpy_sub:
                raise AssertionError(f"missing AArch64 NEON fmls in auto-vec-loops.dew daxpy_sub_f64:\n{daxpy_sub.decode()}")
            map_add = body(args, obj, "map_add_u32", extra_objdump)
            if not re.search(rb"\badd\tv\d+\.4s", map_add):
                raise AssertionError(f"missing AArch64 NEON add.4s in auto-vec-loops.dew map_add_u32:\n{map_add.decode()}")
            cnt_u8 = body(args, obj, "count_u8_diamond", extra_objdump)
            if b"cmeq" not in cnt_u8:
                raise AssertionError(f"missing AArch64 NEON cmeq in auto-vec-loops.dew count_u8_diamond:\n{cnt_u8.decode()}")
            cnt_ne = body(args, obj, "count_u8_ne_diamond", extra_objdump)
            if b"cmeq" not in cnt_ne or b"bic" not in cnt_ne:
                raise AssertionError(f"missing AArch64 NEON cmeq+bic in auto-vec-loops.dew count_u8_ne_diamond:\n{cnt_ne.decode()}")
            # Verify guard traps inside counted loops are NOT bypassed by AArch64 NEON vectorization.
            gt_obj = work / f"{target}-auto-vec-guard-trap.o"
            gt_exe = work / f"{target}-auto-vec-guard-trap"
            compile_dew(args.compiler, profile, ROOT / "fixtures/auto-vec-guard-trap.dew", gt_obj)
            link_program(args, work, target, shared, gt_obj, gt_exe)
            gt_out, gt_err = run(qemu, gt_exe, status=70)
            if gt_out or b"assertion failed" not in gt_err:
                raise AssertionError(f"aarch64 auto-vec-guard-trap.dew expected assertion trap, got {gt_out!r} {gt_err!r}")
        if not arm and fixture in ("simd-lanes.dew", "simd-loops.dew", "simd-fp16.dew", "rvv-variant-pressure.dew"):
            assembly, _ = run(args.objdump, "-d", *extra_objdump, obj)
            if re.search(rb"\bv(?:2[4-9]|3[01])\b", assembly):
                raise AssertionError(f"RV64 variant-CC function clobbers v24-v31 in {obj}")

        link_program(args, work, target, shared, obj, exe)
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
            assembly, _ = run(args.objdump, "-d", *extra_objdump, obj)
            if b"vsetvli" in assembly or b"vsetivli" in assembly:
                raise AssertionError(f"scalar RV64 object {fixture} emitted unexpected RVV instructions")
            command = (qemu, "-cpu", "rv64,v=false", exe)
        is_native_probe = fixture == "self-host-native.dew"
        out, err = run(*command, status=0 if is_native_probe else 42)
        if out or err:
            raise AssertionError(f"{target} {fixture} produced {out!r} {err!r}")
        if is_native_probe:
            for mode, trap_msg in (("trap", b"division by zero"), ("callback-trap", b"signed division overflow")):
                out, err = run(*command, mode, status=70)
                if out or trap_msg not in err:
                    raise AssertionError(f"{target} {mode} produced {out!r} {err!r}")
        if not arm and fixture in ("simd-lanes.dew", "simd-loops.dew", "simd-fp16.dew",
                                   "rvv-variant-pressure.dew", "loop-carried-branches.dew"):
            out, err = run(qemu, "-cpu", f"{RVV_CPU},vlen=256{features}", exe, status=42)
            if out or err:
                raise AssertionError(f"{fixture} at RVV VLEN=256 produced {out!r} {err!r}")
        if not arm and fixture == "auto-vec-loops.dew":
            rvv_obj = work / f"{target}-rvv-{tag}.o"
            rvv_exe = work / f"{target}-rvv-{tag}"
            compile_dew(args.compiler, profile, ROOT / "fixtures" / fixture, rvv_obj, ("-Drvv=true",))
            rvv_asm, _ = run(args.objdump, "-d", *extra_objdump, rvv_obj)
            if re.search(rb"\bv(?:2[4-9]|3[01])\b", rvv_asm):
                raise AssertionError(f"RV64 -Drvv=true auto-vec-loops.dew clobbers v24-v31")
            for sym, pat in (
                ("daxpy_add_f64", b"vfmacc.vf"),
                ("daxpy_sub_f64", b"vfnmsac.vf"),
                ("sum_f64", b"vfredosum.vs"),
                ("sum_u32", b"vredsum.vs"),
                ("sum_u8", b"vwredsumu.vs"),
                ("count_u8_diamond", b"vcpop.m"),
                ("count_u8_ne_diamond", b"vmsne.vx"),
            ):
                fn_asm = body(args, rvv_obj, sym, extra_objdump)
                if pat not in fn_asm:
                    raise AssertionError(f"missing RVV {pat.decode()} in -Drvv=true {sym}:\n{fn_asm.decode()}")
                if b"vsetvli\tzero, zero," in fn_asm:
                    raise AssertionError(f"illegal vsetvli zero, zero in -Drvv=true {sym}:\n{fn_asm.decode()}")
            link_program(args, work, target, shared, rvv_obj, rvv_exe)
            for vlen in (128, 256):
                out, err = run(qemu, "-cpu", f"{RVV_CPU},vlen={vlen}", rvv_exe, status=42)
                if out or err:
                    raise AssertionError(f"auto-vec-loops.dew -Drvv=true at VLEN={vlen} produced {out!r} {err!r}")
            # Verify guard traps inside counted loops are NOT bypassed by RV64 RVV vectorization.
            gt_obj = work / f"{target}-rvv-auto-vec-guard-trap.o"
            gt_exe = work / f"{target}-rvv-auto-vec-guard-trap"
            compile_dew(args.compiler, profile, ROOT / "fixtures/auto-vec-guard-trap.dew", gt_obj, ("-Drvv=true",))
            link_program(args, work, target, shared, gt_obj, gt_exe)
            for vlen in (128, 256):
                gt_out, gt_err = run(qemu, "-cpu", f"{RVV_CPU},vlen={vlen}", gt_exe, status=70)
                if gt_out or b"assertion failed" not in gt_err:
                    raise AssertionError(f"rv64 -Drvv=true VLEN={vlen} auto-vec-guard-trap.dew expected assertion trap, got {gt_out!r} {gt_err!r}")
    print(f"{target}: {len(FIXTURES)} fixtures passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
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
    args.compiler = args.compiler.resolve()
    args.compiler_host = False
    if args.runtime_dew is None:
        args.runtime_dew = args.compiler
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryDirectory(prefix="dewdrop-cross-") as directory:
        work = Path(directory)
        launchers = {"aarch64": args.qemu_aarch64, "riscv64": args.qemu_riscv64}
        for target in SELF_HOST_NATIVE_TARGETS:
            if target != "x86_64":
                check_target(args, work, target, launchers[target])


if __name__ == "__main__":
    main()
