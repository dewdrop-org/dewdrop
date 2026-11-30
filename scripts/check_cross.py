"""Run the native AArch64 and RV64 regression fixtures under Linux QEMU user mode."""

import argparse
from pathlib import Path
import re
import resource
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = (
    "hard_slice.dw", "reference.dew", "scalars.dew", "ir-proofs.dew", "ir-pruning.dew",
    "ssa-followups.dew", "simd-lanes.dew", "simd-loops.dew", "native-registers.dew",
    "review-regressions.dew", "simd-fp16.dew",
)
HOST = """\
#include <fenv.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
extern uint32_t dw_clobber(uint32_t);
uint32_t dh_tick(uint32_t a) {
    return dw_clobber(a) == 5u * a + 6u ? a + 7u : 0u;
}
double dh_mix(float a, uint64_t b, double c, int64_t d) {
    return b == UINT64_MAX && d == -9 ? a + c : 0.0;
}
float dh_nan(bool signaling) {
    uint32_t bits = signaling ? 0x7f800001u : 0x7fc00001u;
    float value;
    memcpy(&value, &bits, sizeof(value));
    return value;
}
uint32_t dh_clear_fp_flags(void) { return feclearexcept(FE_ALL_EXCEPT); }
bool dh_invalid_fp(void) { return fetestexcept(FE_INVALID) != 0; }
"""


def run(*args, status=0):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=120)
    if result.returncode != status:
        raise AssertionError(
            f"{' '.join(map(str, args))} exited {result.returncode}; expected {status}\n"
            f"{result.stdout.decode(errors='replace')}{result.stderr.decode(errors='replace')}"
        )
    return result.stdout, result.stderr


def body(args, obj, function):
    out, _ = run(args.objdump, "-d", f"--disassemble-symbols=dw_{function}", obj)
    if f"<dw_{function}>:".encode() not in out or b"<unknown>" in out:
        raise AssertionError(out.decode())
    return out


def check_target(args, work, target, qemu):
    arm = target == "aarch64"
    machine = b"AArch64" if arm else b"RISC-V"
    relocation = b"R_AARCH64_CALL26" if arm else b"R_RISCV_CALL_PLT"
    cc = [args.zig, "cc", "-target", f"{target}-linux-musl"]
    if not arm:
        cc += ["-mcpu=baseline_rv64"]
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pthread"]
    host = work / "host.c"
    host.write_text(HOST)
    shared = []
    for source in ("runtime/native.c", "runtime/bridge.S"):
        output = work / f"{target}-{Path(source).stem}.o"
        run(*cc, *flags, "-c", source, "-o", output)
        shared.append(output)

    for fixture in FIXTURES:
        obj = work / f"{target}-{fixture}.o"
        exe = work / f"{target}-{fixture}"
        half = fixture == "simd-fp16.dew"
        run(args.compiler, target + "-fp16" if half else target, ROOT / "fixtures" / fixture, obj)
        header, _ = run(args.readelf, "-hrW", obj)
        if not re.search(rb"Machine:\s+" + machine + rb"\b", header):
            raise AssertionError(f"wrong ELF machine in {obj}")
        if fixture == "hard_slice.dw" and relocation not in header:
            raise AssertionError(f"missing native call relocation in {obj}")
        if fixture == "simd-loops.dew":
            asm = body(args, obj, "sum_bytes")
            if (b"uaddlv" if arm else b"vwredsumu.vs") not in asm:
                raise AssertionError(f"missing SIMD byte reduction in {obj}")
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

        extra = []
        if fixture == "native-registers.dew":
            extra.append(host)
            if re.search(rb"\bsp\b", body(args, obj, "leaf")):
                raise AssertionError(f"scalar leaf allocated a stack frame in {obj}")
            pressure = body(args, obj, "pressure")
            stack_store = rb"\bstr\s+x\d+, \[sp," if arm else rb"\bsd\s+\w+, 0x[\da-f]+\(sp\)"
            vec_store, vec_load = (b"str\tq", b"ldr\tq") if arm else (b"vse8.v", b"vle8.v")
            if not re.search(stack_store, pressure) or vec_store not in pressure or vec_load not in pressure:
                raise AssertionError(f"register-pressure fixture failed to exercise spills in {obj}")

        run(*cc, *flags, "-static", *shared, *extra, obj, "-lm", "-o", exe)
        features = ",zvfh=true,zfhmin=true" if half else ""
        if arm:
            command = (qemu, "-cpu", "max", exe) if half else (qemu, exe)
        else:
            command = (qemu, "-cpu", "rv64,v=true,vlen=128,elen=64" + features, exe)
        hard = fixture == "hard_slice.dw"
        expected = bytes.fromhex((ROOT / "fixtures/hard_slice.hex").read_text()) if hard else b""
        out, err = run(*command, status=0 if hard else 42)
        if out != expected or err:
            raise AssertionError(f"{target} {fixture} produced {out!r} {err!r}")
        if hard:
            for mode in ("trap", "callback-trap"):
                out, err = run(*command, mode, status=70)
                if out or b"assertion failed" not in err:
                    raise AssertionError(f"{target} {mode} produced {out!r} {err!r}")
        if not arm and fixture in ("simd-lanes.dew", "simd-loops.dew", "native-registers.dew", "simd-fp16.dew"):
            out, err = run(qemu, "-cpu", "rv64,v=true,vlen=256,elen=64" + features, exe, status=42)
            if out or err:
                raise AssertionError(f"{fixture} at RVV VLEN=256 produced {out!r} {err!r}")
        if not arm and fixture == "scalars.dew":
            attrs, _ = run(args.readelf, "-A", obj)
            if b"_v1p0" in attrs or b"Tag_RISCV_arch" not in attrs:
                raise AssertionError(f"scalar object has incorrect ISA attributes: {attrs!r}")
            run(qemu, "-cpu", "rv64,v=false", exe, status=42)
    print(f"{target}: {len(FIXTURES)} fixtures passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=ROOT / "build/dewdrop")
    parser.add_argument("--zig", default="zig")
    parser.add_argument("--objdump", default="llvm-objdump")
    parser.add_argument("--readelf", default="readelf")
    parser.add_argument("--qemu-aarch64", default=shutil.which("qemu-aarch64") or "qemu-aarch64-static")
    parser.add_argument("--qemu-riscv64", default=shutil.which("qemu-riscv64") or "qemu-riscv64-static")
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryDirectory(prefix="dewdrop-cross-") as directory:
        work = Path(directory)
        check_target(args, work, "aarch64", args.qemu_aarch64)
        check_target(args, work, "riscv64", args.qemu_riscv64)


if __name__ == "__main__":
    main()
