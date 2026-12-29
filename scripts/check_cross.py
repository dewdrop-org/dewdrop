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
    "simd-lanes.dew", "simd-loops.dew", "simd-first-class-ops.dew",
    "simd-fp16.dew", "rvv-variant-pressure.dew",
    "shared-mid-end-simd.dew",
})
RV64_NON_RVV_SIMD_FIXTURES = frozenset({
    "simd-lanes.dew", "simd-loops.dew", "simd-first-class-ops.dew",
    "shared-mid-end-simd.dew",
})
FIXTURES = (
    "self-host-native.dew", "ir-pruning.dew",
    "ssa-followups.dew", "scalar-bitmanip-wide-ops.dew", "simd-lanes.dew", "simd-loops.dew",
    "simd-first-class-ops.dew",
    "simd-fp16.dew", "growable-arrays.dew",
    "rvv-variant-pressure.dew", "loop-carried-branches.dew",
    "auto-vec-loops.dew",
    "shared-mid-end-opts.dew", "shared-mid-end-simd.dew",
    "checked/utf8.dew", "checked/codec-ranges.dew", "checked/json_edges.dew",
)

RV64_ZBA_RE = re.compile(rb"\b(sh[123]add(\.uw)?|add\.uw|slli\.uw|zext\.w)\b")
RV64_ZBB_RE = re.compile(rb"\b(andn|orn|xnor|clzw?|ctzw?|cpopw?|rev8|minu?|maxu?|roriw?|rorw?|rolw?|sext\.[bh]|zext\.h|orc\.b)\b")


def run(*args, status=0):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=120)
    if result.returncode != status:
        raise AssertionError(
            f"{' '.join(map(str, args))} exited {result.returncode}; expected {status}\n"
            f"{result.stdout.decode(errors='replace')}{result.stderr.decode(errors='replace')}"
        )
    return result.stdout, result.stderr


def compile_dew(compiler, profile, source, output, extra_flags=()):
    data, _ = run(compiler, f"--target={profile}", "--os=linux", *extra_flags, source)
    output.write_bytes(data)


def body(args, obj, function, extra_objdump=()):
    candidates = (f"dw_{function}", function)
    symbols, _ = run(args.readelf, "-Ws", obj)
    name = None
    for line in symbols.splitlines():
        fields = line.split()
        if len(fields) >= 8 and fields[3] == b"FUNC":
            sym = fields[-1].decode()
            if sym in candidates:
                start = int(fields[1], 16)
                size = int(fields[2])
                if size:
                    name = sym
                    break
    if name is None:
        raise AssertionError(f"{obj}: missing function extent for {candidates[0]}")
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

    extra_objdump = () if arm else ("--mattr=+m,+a,+f,+d,+v,+zvfh,+zba,+zbb",)
    for fixture in FIXTURES:
        tag = fixture.replace("/", "-")
        obj = work / f"{target}-{tag}.o"
        exe = work / f"{target}-{tag}"
        half = fixture == "simd-fp16.dew"
        profile = target + "-fp16" if half else target
        extra_compile = ("--rvv",) if (not arm and fixture in RVV_FIXTURES) else ()
        compile_dew(args.compiler, profile, ROOT / "fixtures" / fixture, obj, extra_compile)
        if not arm and fixture in RV64_NON_RVV_SIMD_FIXTURES:
            # Verify default RV64GC (-Drvv=false) emits zero RVV instructions and passes under rv64,v=false.
            gc_sl_obj = work / f"{target}-gc-{tag}.o"
            gc_sl_exe = work / f"{target}-gc-{tag}"
            compile_dew(args.compiler, profile, ROOT / "fixtures" / fixture, gc_sl_obj)
            gc_asm, _ = run(args.objdump, "-d", *extra_objdump, gc_sl_obj)
            if b"vsetvli" in gc_asm or b"vsetivli" in gc_asm or b"vwredsumu.vs" in gc_asm or b"vrgather.vv" in gc_asm:
                raise AssertionError(f"default RV64GC (-Drvv=false) leaked RVV into {fixture} ({gc_sl_obj})")
            link_program(args, work, target, shared, gc_sl_obj, gc_sl_exe)
            gc_out, gc_err = run(qemu, "-cpu", "rv64,v=false", gc_sl_exe, status=42)
            if gc_out or gc_err:
                raise AssertionError(f"default RV64GC (-Drvv=false) {fixture} produced {gc_out!r} {gc_err!r}")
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
        if fixture in ("shared-mid-end-opts.dew", "shared-mid-end-simd.dew"):
            # Verify --opt=release --debug-info=full emits byte-identical .text to --opt=release.
            dbg_obj = work / f"{target}-{tag}-dbgfull.o"
            compile_dew(args.compiler, profile, ROOT / "fixtures" / fixture, dbg_obj,
                        (*extra_compile, "--opt=release", "--debug-info=full"))
            rel_text, _ = run(args.readelf, "-x", ".text", obj)
            dbg_text, _ = run(args.readelf, "-x", ".text", dbg_obj)
            if rel_text != dbg_text:
                raise AssertionError(f"{target} {fixture}: --debug-info=full changed .text bytes")
        if fixture == "shared-mid-end-opts.dew" and arm:
            for sym in ("ifconv_single_phi", "ifconv_two_phi_swap"):
                fn_asm = body(args, obj, sym, extra_objdump)
                if b"csel" not in fn_asm:
                    raise AssertionError(f"missing AArch64 csel in {fixture} {sym}:\n{fn_asm.decode()}")
            fp_asm = body(args, obj, "ifconv_fp_empty_arm", extra_objdump)
            if b"fcsel" not in fp_asm:
                raise AssertionError(f"missing AArch64 fcsel in {fixture} ifconv_fp_empty_arm:\n{fp_asm.decode()}")
        if fixture == "simd-first-class-ops.dew":
            asm_all, _ = run(args.objdump, "-d", *extra_objdump, obj)
            if arm:
                for pat in (b"\ttbl\t", b"\tbsl\t", b"\tldr\tq", b"\tstr\tq"):
                    if pat not in asm_all:
                        raise AssertionError(f"missing AArch64 NEON {pat.decode()!r} in {obj}")
            else:
                for pat in (b"vrgather.vv", b"vmsleu.vi", b"vmerge.vvm", b"vand.vv", b"vle8.v", b"vse8.v"):
                    if pat not in asm_all:
                        raise AssertionError(f"missing RVV {pat.decode()!r} in {obj}")
            # Verify 128-bit packed bounds checks trap (including U32 wraparound) on AArch64 and RV64.
            for oob_name, oob_body in (
                ("u32x4-oob", "let a: Array<U32> = [1u32, 2u32, 3u32, 4u32]; let v = simd_load_u32x4(a, black_box(1u32)); if simd_extract(v, 0) == 0u32 { 1 } else { 0 }"),
                ("u8x16-wrap", "let a: Array<U8> = [0u8,1u8,2u8,3u8,4u8,5u8,6u8,7u8,8u8,9u8,10u8,11u8,12u8,13u8,14u8,15u8,16u8,17u8]; simd_store_u8x16(a, black_box(0xFFFFFFF0u32), simd_splat<U8x16>(9u8)); 0"),
            ):
                oob_src = work / f"{target}-{oob_name}.dew"
                oob_obj = work / f"{target}-{oob_name}.o"
                oob_exe = work / f"{target}-{oob_name}"
                oob_src.write_text(f"pub fn main() -> I32 {{ {oob_body} }}\n", encoding="utf-8")
                compile_dew(args.compiler, profile, oob_src, oob_obj)
                link_program(args, work, target, shared, oob_obj, oob_exe)
                oob_cmd = (qemu, oob_exe) if arm else (qemu, "-cpu", f"{RVV_CPU},vlen=128", oob_exe)
                oob_out, oob_err = run(*oob_cmd, status=70)
                if oob_out or b"bounds" not in oob_err:
                    raise AssertionError(f"{target} {oob_name} expected bounds trap, got {oob_out!r} {oob_err!r}")
        if not arm and fixture in ("simd-lanes.dew", "simd-loops.dew", "simd-first-class-ops.dew", "simd-fp16.dew", "rvv-variant-pressure.dew"):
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
        if not arm and fixture in ("simd-lanes.dew", "simd-loops.dew", "simd-first-class-ops.dew",
                                   "simd-fp16.dew", "rvv-variant-pressure.dew", "loop-carried-branches.dew"):
            out, err = run(qemu, "-cpu", f"{RVV_CPU},vlen=256{features}", exe, status=42)
            if out or err:
                raise AssertionError(f"{fixture} at RVV VLEN=256 produced {out!r} {err!r}")
        if not arm and fixture == "auto-vec-loops.dew":
            rvv_obj = work / f"{target}-rvv-{tag}.o"
            rvv_exe = work / f"{target}-rvv-{tag}"
            compile_dew(args.compiler, profile, ROOT / "fixtures" / fixture, rvv_obj, ("--rvv",))
            rvv_asm, _ = run(args.objdump, "-d", *extra_objdump, rvv_obj)
            if re.search(rb"\bv(?:2[4-9]|3[01])\b", rvv_asm):
                raise AssertionError(f"RV64 --rvv auto-vec-loops.dew clobbers v24-v31")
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
                    raise AssertionError(f"missing RVV {pat.decode()} in --rvv {sym}:\n{fn_asm.decode()}")
                if b"vsetvli\tzero, zero," in fn_asm:
                    raise AssertionError(f"illegal vsetvli zero, zero in --rvv {sym}:\n{fn_asm.decode()}")
            link_program(args, work, target, shared, rvv_obj, rvv_exe)
            for vlen in (128, 256):
                out, err = run(qemu, "-cpu", f"{RVV_CPU},vlen={vlen}", rvv_exe, status=42)
                if out or err:
                    raise AssertionError(f"auto-vec-loops.dew --rvv at VLEN={vlen} produced {out!r} {err!r}")
            # Verify guard traps inside counted loops are NOT bypassed by RV64 RVV vectorization.
            gt_obj = work / f"{target}-rvv-auto-vec-guard-trap.o"
            gt_exe = work / f"{target}-rvv-auto-vec-guard-trap"
            compile_dew(args.compiler, profile, ROOT / "fixtures/auto-vec-guard-trap.dew", gt_obj, ("--rvv",))
            link_program(args, work, target, shared, gt_obj, gt_exe)
            for vlen in (128, 256):
                gt_out, gt_err = run(qemu, "-cpu", f"{RVV_CPU},vlen={vlen}", gt_exe, status=70)
                if gt_out or b"assertion failed" not in gt_err:
                    raise AssertionError(f"rv64 --rvv VLEN={vlen} auto-vec-guard-trap.dew expected assertion trap, got {gt_out!r} {gt_err!r}")
    if not arm:
        bm_fixture = ROOT / "fixtures/rv64-zba-zbb.dew"
        bm_obj = work / "riscv64-rv64-zba-zbb.o"
        bm_dbg_obj = work / "riscv64-rv64-zba-zbb-dbg.o"
        bm_exe = work / "riscv64-rv64-zba-zbb"
        compile_dew(args.compiler, target, bm_fixture, bm_obj)
        compile_dew(args.compiler, target, bm_fixture, bm_dbg_obj, ("--opt=release", "--debug-info=full"))
        for sym, pat in (
            ("zba_sh1add", b"sh1add"),
            ("zba_sh2add", b"sh2add"),
            ("zba_sh3add", b"sh3add"),
            ("zba_add_uw", b"add.uw"),
            ("zba_sh1add_uw", b"sh1add.uw"),
            ("zba_sh2add_uw", b"sh2add.uw"),
            ("zba_sh3add_uw", b"sh3add.uw"),
            ("zba_slli_uw", b"slli.uw"),
            ("zbb_andn64", b"andn"),
            ("zbb_orn64", b"orn"),
            ("zbb_xnor64", b"xnor"),
            ("zbb_rori64", b"rori\t"),
            ("zbb_roriw32", b"roriw\t"),
            ("zbb_rol64", b"rol\t"),
            ("zbb_ror64", b"ror\t"),
            ("zbb_rol32", b"rolw\t"),
            ("zbb_ror32", b"rorw\t"),
            ("zbb_rol64_u32shift", b"rol\t"),
            ("zbb_cpop32", b"cpopw\t"),
            ("zbb_cpop64", b"cpop\t"),
            ("zbb_ctz32", b"ctzw\t"),
            ("zbb_ctz64", b"ctz\t"),
            ("zbb_clz32", b"clzw\t"),
            ("zbb_clz64", b"clz\t"),
            ("zbb_bswap32", b"rev8\t"),
            ("zbb_bswap64", b"rev8\t"),
            ("zbb_min_s64", b"min\t"),
            ("zbb_max_s64", b"max\t"),
            ("zbb_min_u64", b"minu\t"),
            ("zbb_max_u64", b"maxu\t"),
            ("zbb_sext_b", b"sext.b\t"),
            ("zbb_sext_h", b"sext.h\t"),
            ("zbb_zext_h_cast", b"zext.h\t"),
            ("zbb_zext_h_mask32", b"zext.h\t"),
            ("zbb_zext_h_mask64", b"zext.h\t"),
        ):
            fn_asm = body(args, bm_obj, sym, extra_objdump)
            if pat not in fn_asm:
                raise AssertionError(f"missing RV64 Zba/Zbb {pat.decode()} in {sym}:\n{fn_asm.decode()}")
        rel_bin = work / "riscv64-bm-rel.bin"
        dbg_bin = work / "riscv64-bm-dbg.bin"
        run(args.objcopy, "--only-section=.text", "-O", "binary", bm_obj, rel_bin)
        run(args.objcopy, "--only-section=.text", "-O", "binary", bm_dbg_obj, dbg_bin)
        if rel_bin.read_bytes() != dbg_bin.read_bytes():
            raise AssertionError("RV64 Zba/Zbb .text mismatch under --opt=release --debug-info=full")
        link_program(args, work, target, shared, bm_obj, bm_exe)
        bm_out, bm_err = run(qemu, "-cpu", "rv64,v=false", bm_exe, status=42)
        if bm_out or bm_err:
            raise AssertionError(f"rv64 rv64-zba-zbb.dew produced {bm_out!r} {bm_err!r}")
        # Pure RV64GC (--no-zba --no-zbb): zero Zba/Zbb insns, debug-info .text identity, and runtime parity
        gc_obj = work / "riscv64-rv64gc-zba-zbb.o"
        gc_dbg_obj = work / "riscv64-rv64gc-zba-zbb-dbg.o"
        gc_exe = work / "riscv64-rv64gc-zba-zbb"
        compile_dew(args.compiler, target, bm_fixture, gc_obj, ("--no-zba", "--no-zbb"))
        compile_dew(args.compiler, target, bm_fixture, gc_dbg_obj, ("--no-zba", "--no-zbb", "--opt=release", "--debug-info=full"))
        gc_asm, _ = run(args.objdump, "-d", *extra_objdump, gc_obj)
        if RV64_ZBA_RE.search(gc_asm) or RV64_ZBB_RE.search(gc_asm):
            raise AssertionError("pure RV64GC (--no-zba --no-zbb) leaked Zba/Zbb instructions")
        gc_rel_bin = work / "riscv64-gc-rel.bin"
        gc_dbg_bin = work / "riscv64-gc-dbg.bin"
        run(args.objcopy, "--only-section=.text", "-O", "binary", gc_obj, gc_rel_bin)
        run(args.objcopy, "--only-section=.text", "-O", "binary", gc_dbg_obj, gc_dbg_bin)
        if gc_rel_bin.read_bytes() != gc_dbg_bin.read_bytes():
            raise AssertionError("pure RV64GC .text mismatch under --opt=release --debug-info=full")
        link_program(args, work, target, shared, gc_obj, gc_exe)
        gc_out, gc_err = run(qemu, "-cpu", "rv64,v=false", gc_exe, status=42)
        if gc_out or gc_err:
            raise AssertionError(f"pure RV64GC rv64-zba-zbb.dew produced {gc_out!r} {gc_err!r}")
        # Independent --no-zba and --no-zbb toggles
        nozba_obj = work / "riscv64-nozba-zba-zbb.o"
        nozba_exe = work / "riscv64-nozba-zba-zbb"
        compile_dew(args.compiler, target, bm_fixture, nozba_obj, ("--no-zba",))
        nozba_asm, _ = run(args.objdump, "-d", *extra_objdump, nozba_obj)
        if RV64_ZBA_RE.search(nozba_asm):
            raise AssertionError("RV64 --no-zba leaked Zba instructions")
        link_program(args, work, target, shared, nozba_obj, nozba_exe)
        run(qemu, "-cpu", "rv64,v=false", nozba_exe, status=42)
        nozbb_obj = work / "riscv64-nozbb-zba-zbb.o"
        nozbb_exe = work / "riscv64-nozbb-zba-zbb"
        compile_dew(args.compiler, target, bm_fixture, nozbb_obj, ("--no-zbb",))
        nozbb_asm, _ = run(args.objdump, "-d", *extra_objdump, nozbb_obj)
        if RV64_ZBB_RE.search(nozbb_asm):
            raise AssertionError("RV64 --no-zbb leaked Zbb instructions")
        link_program(args, work, target, shared, nozbb_obj, nozbb_exe)
        run(qemu, "-cpu", "rv64,v=false", nozbb_exe, status=42)
        # Verify --no-zbb does not corrupt RV64 SIMD functions (no x86_v3 bit-31 collision)
        simd_nozbb_obj = work / "riscv64-nozbb-simd-lanes.o"
        simd_nozbb_exe = work / "riscv64-nozbb-simd-lanes"
        compile_dew(args.compiler, target, ROOT / "fixtures/simd-lanes.dew", simd_nozbb_obj, ("--no-zbb",))
        simd_nozbb_asm, _ = run(args.objdump, "-d", *extra_objdump, simd_nozbb_obj)
        if b"<unknown>" in simd_nozbb_asm or RV64_ZBB_RE.search(simd_nozbb_asm):
            raise AssertionError("RV64 --no-zbb corrupted or leaked Zbb in simd-lanes.dew")
        link_program(args, work, target, shared, simd_nozbb_obj, simd_nozbb_exe)
        run(qemu, "-cpu", f"{RVV_CPU},vlen=128", simd_nozbb_exe, status=42)
        # Verify --rvv --no-zba preserves RVV byte reductions in simd-loops.dew (no RV_FLAG_NO_SIMD collision)
        sl_nozba_obj = work / "riscv64-nozba-simd-loops.o"
        sl_nozba_exe = work / "riscv64-nozba-simd-loops"
        compile_dew(args.compiler, target, ROOT / "fixtures/simd-loops.dew", sl_nozba_obj, ("--rvv", "--no-zba"))
        sl_nozba_asm, _ = run(args.objdump, "-d", *extra_objdump, sl_nozba_obj)
        if RV64_ZBA_RE.search(sl_nozba_asm):
            raise AssertionError("RV64 --no-zba leaked Zba in simd-loops.dew")
        if b"vwredsumu.vs" not in body(args, sl_nozba_obj, "sum_bytes", extra_objdump):
            raise AssertionError("RV64 --no-zba accidentally disabled RVV byte reduction in simd-loops.dew")
        link_program(args, work, target, shared, sl_nozba_obj, sl_nozba_exe)
        run(qemu, "-cpu", f"{RVV_CPU},vlen=128", sl_nozba_exe, status=42)
        # Verify --rvv --no-zba emits zero Zba instructions in auto-vec-loops.dew
        rvv_nozba_obj = work / "riscv64-rvv-nozba-auto-vec.o"
        rvv_nozba_exe = work / "riscv64-rvv-nozba-auto-vec"
        compile_dew(args.compiler, target, ROOT / "fixtures/auto-vec-loops.dew", rvv_nozba_obj, ("--rvv", "--no-zba"))
        rvv_nozba_asm, _ = run(args.objdump, "-d", *extra_objdump, rvv_nozba_obj)
        if RV64_ZBA_RE.search(rvv_nozba_asm):
            raise AssertionError("RV64 --rvv --no-zba leaked Zba in auto-vec-loops.dew")
        link_program(args, work, target, shared, rvv_nozba_obj, rvv_nozba_exe)
        run(qemu, "-cpu", f"{RVV_CPU},vlen=128", rvv_nozba_exe, status=42)
        check_rv64_backward(args, work, shared, qemu, extra_objdump)
    if arm:
        check_aarch64_backward_emitter(args, work, shared, qemu)
    check_sweep3_cross_parity(args, work, target, qemu, shared)
    print(f"{target}: {len(FIXTURES)} fixtures passed")


def check_rv64_backward(args, work, shared, qemu, extra_objdump):
    # 1. Exact Phase-3 >4 KiB B-type relaxation (forward branch, loop backedge, and array bounds stub)
    #    plus --opt=release --debug-info=full .text byte-identity and --no-zba --no-zbb zero-leak.
    lines = [
        "fn long_relaxed(flag: Bool, arr: &Array<U64>, idx: U32, trips: U32) -> U64 {",
        "    var acc: U64 = arr[idx];",
        "    var i: U32 = 0u32;",
        "    while i < trips {",
        "        var v: U64 = acc ^ u64_from_u32(i);",
        "        if flag {",
    ]
    for k in range(180):
        c1 = ((k * 2654435761) + 0x9E3779B9) & 0xFFFFFFFF
        c2 = ((k * 2246822519) + 0x85EBCA6B) & 0xFFFFFFFF
        lines.append(f"            v = (v ^ 0x{c1:08x}{c2:08x}u64) + u64_from_u32({k + 1}u32);")
    lines.extend([
        "        }",
        "        acc = acc + (v & 255u64);",
        "        i = i + 1u32;",
        "    }",
        "    acc",
        "}",
        "fn zba_u32_low_chain(base: U64, x: U64) -> U64 {",
        "    let lo = u32_low(x);",
        "    let sh = u64_from_u32(lo) << 3u64;",
        "    base + sh",
        "}",
        "fn sign_branch_u32_low(x: U64) -> U32 {",
        "    if (u32_low(x) >> 31u32) == 0u32 { 11u32 } else { 22u32 }",
        "}",
    ])
    lb_body = "\n".join(lines) + "\n"
    lb_src = work / "rv64-bw-long-branch.dew"
    lb_src.write_text(
        lb_body
        + "pub fn main() -> I32 {\n"
        + "    let arr: Array<U64> = [10u64, 20u64, 30u64, 40u64];\n"
        + "    let a = long_relaxed(true, &arr, black_box(1u32), black_box(3u32));\n"
        + "    let b = long_relaxed(false, &arr, black_box(2u32), black_box(3u32));\n"
        + "    let c = zba_u32_low_chain(black_box(100u64), black_box(0x1_0000_0005u64));\n"
        + "    let d1 = sign_branch_u32_low(black_box(0x1_0000_0001u64));\n"
        + "    let d2 = sign_branch_u32_low(black_box(0x0_8000_0001u64));\n"
        + "    if a != b && b == 244u64 && c == 140u64 && d1 == 11u32 && d2 == 22u32 { 42 } else { 1 }\n"
        + "}\n",
        encoding="utf-8",
    )
    lb_oob_src = work / "rv64-bw-long-branch-oob.dew"
    lb_oob_src.write_text(
        lb_body
        + "pub fn main() -> I32 {\n"
        + "    let arr: Array<U64> = [10u64, 20u64, 30u64, 40u64];\n"
        + "    let _ = long_relaxed(false, &arr, black_box(9u32), black_box(1u32));\n"
        + "    1\n"
        + "}\n",
        encoding="utf-8",
    )
    lb_obj = work / "rv64-bw-long-branch.o"
    lb_dbg = work / "rv64-bw-long-branch-dbg.o"
    lb_gc = work / "rv64-bw-long-branch-gc.o"
    lb_exe = work / "rv64-bw-long-branch"
    lb_oob_obj = work / "rv64-bw-long-branch-oob.o"
    lb_oob_exe = work / "rv64-bw-long-branch-oob"
    compile_dew(args.compiler, "riscv64", lb_src, lb_obj)
    compile_dew(args.compiler, "riscv64", lb_src, lb_dbg, ("--opt=release", "--debug-info=full"))
    compile_dew(args.compiler, "riscv64", lb_src, lb_gc, ("--no-zba", "--no-zbb"))
    compile_dew(args.compiler, "riscv64", lb_oob_src, lb_oob_obj)
    # Confirm long_relaxed exceeds RV64 +/-4 KiB B-type range so Phase-3 relaxation actually ran.
    syms, _ = run(args.readelf, "-Ws", lb_obj)
    lr_size = 0
    for line in syms.splitlines():
        fields = line.split()
        if len(fields) >= 8 and fields[3] == b"FUNC" and fields[-1] == b"dw_long_relaxed":
            lr_size = int(fields[2])
            break
    if lr_size <= 4096:
        raise AssertionError(f"rv64 long_relaxed unexpectedly small ({lr_size}B <= 4096B)")
    rel_bin = work / "rv64-lb-rel.bin"
    dbg_bin = work / "rv64-lb-dbg.bin"
    run(args.objcopy, "--only-section=.text", "-O", "binary", lb_obj, rel_bin)
    run(args.objcopy, "--only-section=.text", "-O", "binary", lb_dbg, dbg_bin)
    if rel_bin.read_bytes() != dbg_bin.read_bytes():
        raise AssertionError("RV64 long-branch .text mismatch under --opt=release --debug-info=full")
    gc_asm, _ = run(args.objdump, "-d", *extra_objdump, lb_gc)
    if b"<unknown>" in gc_asm or RV64_ZBA_RE.search(gc_asm) or RV64_ZBB_RE.search(gc_asm):
        raise AssertionError("RV64 long-branch --no-zba --no-zbb leaked Zba/Zbb or bad encoding")
    link_program(args, work, "riscv64", shared, lb_obj, lb_exe)
    out, err = run(qemu, "-cpu", "rv64,v=false", lb_exe, status=42)
    if out or err:
        raise AssertionError(f"rv64 long-branch normal run produced {out!r} {err!r}")
    link_program(args, work, "riscv64", shared, lb_oob_obj, lb_oob_exe)
    out, err = run(qemu, "-cpu", "rv64,v=false", lb_oob_exe, status=70)
    if out or b"bounds" not in err:
        raise AssertionError(f"rv64 long-branch OOB stub expected bounds trap, got {out!r} {err!r}")

    # 2. Verify RV64 backward emitter spill-count reduction bound on benchmarks/dew/01_float_sci.dew
    #    (pre-backward baseline: 667 spills [529L/138S]; backward emitter: <= 580 spills).
    sci_srcs = [
        ROOT / "stdlib/time.dew",
        ROOT / "stdlib/types.dew",
        ROOT / "stdlib/bytes.dew",
        ROOT / "stdlib/io.dew",
        ROOT / "benchmarks/dew/bench_common.dew",
        ROOT / "benchmarks/dew/01_float_sci.dew",
    ]
    for p in sci_srcs:
        if not p.exists():
            raise AssertionError(f"missing RV64 spill benchmark source: {p}")
    _, spill_err = run(args.compiler, "--target=riscv64", "--os=linux", "--warn-spills", *sci_srcs)
    total_spills = 0
    for m in re.finditer(rb"(\d+) stack-home loads, (\d+) stack-home stores", spill_err):
        total_spills += int(m.group(1)) + int(m.group(2))
    if total_spills == 0 or total_spills > 580:
        raise AssertionError(
            f"rv64 backward spill bound regressed on 01_float_sci.dew: {total_spills} (expected 1..580)\n"
            f"{spill_err.decode(errors='replace')}"
        )

    # 3. Regression: x86_all_uses_disp_folded must not pass OP_BYTES_LITERAL byte-pool offsets
    #    to unalias() when scanning between an OP_I32_ADD (`pos + 11u32`) and its call use.
    lit_pad = "x" * 4096
    lit_src = work / "rv64_disp_fold_bytes_lit.dew"
    lit_src.write_text(
        f'pub fn find_str(hay: &Array<U8>, start: U32, needle: String) -> U32 {{\n'
        f'    let nlen = needle.len;\n'
        f'    let hlen = hay.length;\n'
        f'    if nlen == 0u32 || hlen < nlen {{ return 4294967295u32; }}\n'
        f'    let last = hlen - nlen;\n'
        f'    if start > last {{ return 4294967295u32; }}\n'
        f'    var i = start;\n'
        f'    while i <= last {{\n'
        f'        var j = 0u32;\n'
        f'        while j < nlen {{\n'
        f'            if hay[i + j] != needle[j] {{ break; }}\n'
        f'            j = j + 1u32;\n'
        f'        }}\n'
        f'        if j == nlen {{ return i; }}\n'
        f'        i = i + 1u32;\n'
        f'    }}\n'
        f'    4294967295u32\n'
        f'}}\n'
        f'pub fn scan_with_bytes_lit(buf: &Array<U8>) -> U32 {{\n'
        f'    let mlen = buf.length;\n'
        f'    if mlen == 0u32 {{ return 42u32; }}\n'
        f'    let first = find_str(buf, 0u32, "{lit_pad}");\n'
        f'    if first == 4294967295u32 || first > mlen {{ return 42u32; }}\n'
        f'    var pos = first;\n'
        f'    var acc = 0u32;\n'
        f'    while pos < mlen {{\n'
        f'        if mlen - pos < 11u32 {{ break; }}\n'
        f'        let close = find_str(buf, pos + 11u32, "hello_world_needle");\n'
        f'        if close == 4294967295u32 {{ break; }}\n'
        f'        let next_end = close + 6u32;\n'
        f'        if next_end <= pos {{ break; }}\n'
        f'        acc = acc + next_end;\n'
        f'        pos = next_end;\n'
        f'        if pos < mlen && buf[pos] == b\',\' {{ pos = pos + 1u32; }}\n'
        f'    }}\n'
        f'    acc\n'
        f'}}\n'
        f'pub fn main() -> U32 {{\n'
        f'    let b: Array<U8> = [65u8, 66u8, 67u8, 68u8, 69u8, 70u8, 71u8, 72u8, 73u8, 74u8, 75u8, 76u8, 77u8, 78u8, 79u8, 80u8, 81u8, 44u8];\n'
        f'    scan_with_bytes_lit(&b)\n'
        f'}}\n',
        encoding="utf-8",
    )
    lit_obj = work / "rv64_disp_fold_bytes_lit.o"
    lit_exe = work / "rv64_disp_fold_bytes_lit"
    compile_dew(args.compiler, "riscv64", lit_src, lit_obj, ("--verify-ir",))
    link_program(args, work, "riscv64", shared, lit_obj, lit_exe)
    out, err = run(qemu, "-cpu", "rv64,v=false", lit_exe, status=42)
    if out or err:
        raise AssertionError(f"rv64 disp-fold bytes literal regression produced {out!r} {err!r}")

    # Regression: rv_try_cmov_diamond / rv_try_empty_trampoline_branch must not
    # consume a skipped native_fused_bool_branch (`(a == c1) || (a == c2)`) or
    # unforwarded predicate row, and RV_BW_PLAN_BRANCH_COLD must mark fused-bool
    # operands escaping.
    fbool_src = work / "rv64_fused_bool_cmov_diamond.dew"
    fbool_src.write_text(
        "fn classify_svc(svc: U32) -> U32 {\n"
        "    if svc == 9u32 || svc == 13u32 { return 10u32; }\n"
        "    if svc == 10u32 || svc == 14u32 { return 11u32; }\n"
        "    if svc == 22u32 || svc == 24u32 { return 20u32; }\n"
        "    0u32\n"
        "}\n"
        "fn eval_fused_bool(arr: &Array<U32>, n: U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        let v = arr[i];\n"
        "        let a = if v == 22u32 || v == 24u32 { 20u32 } else { 0u32 };\n"
        "        let b = if v >= 10u32 && v <= 14u32 { 7u32 } else { 3u32 };\n"
        "        let c = classify_svc(v);\n"
        "        if v == 999u32 || v == 1000u32 {\n"
        "            return 99u32;\n"
        "        }\n"
        "        acc = acc + a + b + c;\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let arr: Array<U32> = [0u32, 8u32, 9u32, 10u32, 13u32, 14u32, 22u32, 24u32, 25u32];\n"
        "    let got = eval_fused_bool(&arr, arr.length);\n"
        "    if got == 161u32 { 42u32 } else { got }\n"
        "}\n",
        encoding="utf-8",
    )
    fbool_obj = work / "rv64_fused_bool_cmov_diamond.o"
    fbool_dbg = work / "rv64_fused_bool_cmov_diamond_dbg.o"
    fbool_exe = work / "rv64_fused_bool_cmov_diamond"
    compile_dew(args.compiler, "riscv64", fbool_src, fbool_obj, ("--opt=release", "--verify-ir"))
    compile_dew(args.compiler, "riscv64", fbool_src, fbool_dbg, ("--opt=release", "--debug-info=full"))
    fbool_rel_bin = work / "rv64_fused_bool_rel.bin"
    fbool_dbg_bin = work / "rv64_fused_bool_dbg.bin"
    run(args.objcopy, "--only-section=.text", "-O", "binary", fbool_obj, fbool_rel_bin)
    run(args.objcopy, "--only-section=.text", "-O", "binary", fbool_dbg, fbool_dbg_bin)
    if fbool_rel_bin.read_bytes() != fbool_dbg_bin.read_bytes():
        raise AssertionError("rv64 fused-bool cmov-diamond .text mismatch under --opt=release --debug-info=full")
    link_program(args, work, "riscv64", shared, fbool_obj, fbool_exe)
    out, err = run(qemu, "-cpu", "rv64,v=false", fbool_exe, status=42)
    if out or err:
        raise AssertionError(f"rv64 fused-bool cmov-diamond regression produced {out!r} {err!r}")


def check_aarch64_backward_emitter(args, work, shared, qemu):
    """Verify AArch64 backward emitter invariants: volatile-pool spill drop, >1 MiB branch relaxation,
    macOS/Windows x18 non-clobber, DWARF CFI, and --opt=release --debug-info=full .text byte-identity."""
    # 1. High-pressure GP + FP kernel (tests x0..x15 + v0..v7/v16..v31 volatile pools, Belady's MIN,
    #    1-step forwarding, low spills, macOS/Windows x18 non-clobber, DWARF CFI, and debug .text identity).
    hp_src = work / "aarch64-bw-pressure.dew"
    hp_src.write_text(
        "fn mix_gp_fp(n: U32, a0: U64, b0: U64, f0: F64, f1: F64) -> U64 {\n"
        "    var i = 0u32;\n"
        "    var x0 = a0; var x1 = b0; var x2 = a0 ^ b0; var x3 = a0 + b0;\n"
        "    var y0 = f0; var y1 = f1; var y2 = f0 + f1; var y3 = f0 - f1;\n"
        "    while i < n {\n"
        "        let t0 = (x0 + x1) ^ (x2 * 3u64);\n"
        "        let t1 = (x1 + x2) ^ (x3 * 5u64);\n"
        "        let t2 = (x2 + x3) ^ (t0 >> 7u64);\n"
        "        let t3 = (x3 + t0) ^ (t1 << 3u64);\n"
        "        x0 = t0 ^ t2; x1 = t1 + t3; x2 = t2 ^ (t0 + 1u64); x3 = t3 + (t1 ^ 7u64);\n"
        "        let g0 = y0 * 0.5 + y1;\n"
        "        let g1 = y1 * 0.25 + y2;\n"
        "        let g2 = y2 * 0.75 - y3;\n"
        "        let g3 = y3 * 0.5 + g0;\n"
        "        y0 = g0 + g2 * 0.125; y1 = g1 - g3 * 0.125; y2 = g2 + 0.0625; y3 = g3 - 0.0625;\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    let fsum = if (y0 + y1 + y2 + y3) > 0.0 { 0x55aau64 } else { 0xaa55u64 };\n"
        "    x0 ^ x1 ^ x2 ^ x3 ^ fsum\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let r = mix_gp_fp(64u32, 0x123456789abcdef0u64, 0xfedcba9876543210u64, 1.5, 2.25);\n"
        "    if r != 0u64 { 42u32 } else { 1u32 }\n"
        "}\n"
    )
    hp_obj = work / "aarch64-bw-hp.o"
    hp_dbg = work / "aarch64-bw-hp-dbg.o"
    hp_exe = work / "aarch64-bw-hp"
    hp_bytes, hp_spills = run(args.compiler, "--target=aarch64", "--os=linux", "--opt=release", "--warn-spills", hp_src)
    hp_obj.write_bytes(hp_bytes)
    if b"excessive register spilling" in hp_spills:
        raise AssertionError(f"aarch64 backward emitter triggered excessive spilling on mix_gp_fp:\n{hp_spills.decode()}")
    compile_dew(args.compiler, "aarch64", hp_src, hp_dbg, ("--opt=release", "--debug-info=full"))
    hp_rel_bin = work / "aarch64-bw-hp-rel.bin"
    hp_dbg_bin = work / "aarch64-bw-hp-dbg.bin"
    run(args.objcopy, "--only-section=.text", "-O", "binary", hp_obj, hp_rel_bin)
    run(args.objcopy, "--only-section=.text", "-O", "binary", hp_dbg, hp_dbg_bin)
    if hp_rel_bin.read_bytes() != hp_dbg_bin.read_bytes():
        raise AssertionError("aarch64 backward emitter .text mismatch under --opt=release --debug-info=full")
    dewlink = ROOT / "build/dewlink"
    if dewlink.exists():
        hp_dbg_exe = work / "aarch64-bw-hp-dbg"
        run(dewlink, hp_dbg, "-o", hp_dbg_exe, "--target", "aarch64", "--os", "linux", "--compiler", args.compiler)
        cfi_out, _ = run(args.readelf, "--debug-dump=frames", hp_dbg_exe)
        if b"FDE" not in cfi_out or b"DW_CFA_def_cfa" not in cfi_out or b"DW_CFA_offset" not in cfi_out:
            raise AssertionError("aarch64 backward emitter --debug-info=full missing DWARF CFI FDEs")
    else:
        sec_out, _ = run(args.readelf, "-SW", hp_dbg)
        if b".dew.debug" not in sec_out:
            raise AssertionError("aarch64 backward emitter --debug-info=full missing .dew.debug section")
    link_program(args, work, "aarch64", shared, hp_obj, hp_exe)
    hp_out, hp_err = run(qemu, hp_exe, status=42)
    if hp_out or hp_err:
        raise AssertionError(f"aarch64 bw pressure produced {hp_out!r} {hp_err!r}")

    # 2. macOS and Windows AArch64 x18 platform-register non-clobber verification.
    x18_re = re.compile(rb"\b[xw]18\b")
    for os_name in ("macos", "windows"):
        os_obj = work / f"aarch64-bw-{os_name}.o"
        out_bytes, _ = run(args.compiler, "--target=aarch64", f"--os={os_name}", str(hp_src))
        os_obj.write_bytes(out_bytes)
        os_asm, _ = run(args.objdump, "-d", os_obj)
        if x18_re.search(os_asm):
            raise AssertionError(f"aarch64-{os_name} backward emitter referenced reserved platform register x18/w18")

    # 3. Exact >1 MiB conditional branch relaxation (tbz/cbz/b.cond -> inv_branch .+8; b target)
    #    + post-relaxation --opt=release --debug-info=full .text byte-identity + QEMU execution.
    lb_lines = [
        "pub fn long_br(flag: U32, x0: U64) -> U64 {",
        "    var x = x0;",
        "    if flag != 0u32 {",
        "        if flag < 10u32 {",
        "            if (flag & 1u32) != 0u32 {",
    ]
    for i in range(1, 56001):
        c = ((i * 0x9E3779B97F4A7C15 + 0x123456789ABCDEF1) & ((1 << 64) - 1)) | (1 << 62) | (1 << 46) | (1 << 30) | (1 << 14)
        lb_lines.append(f"                x = x ^ {c}u64;")
    lb_lines += [
        "            }",
        "        }",
        "    }",
        "    if flag == 0u32 { x = x + 10u64; }",
        "    x",
        "}",
        "pub fn main() -> U32 {",
        "    let a = long_br(0u32, 32u64);",
        "    let b = long_br(2u32, 40u64);",
        "    let c = long_br(11u32, 50u64);",
        "    let d = long_br(1u32, 32u64);",
        "    if a == 42u64 && b == 40u64 && c == 50u64 && d != 32u64 { 42u32 } else { 1u32 }",
        "}",
    ]
    lb_src = work / "aarch64-bw-long-br.dew"
    lb_src.write_text("\n".join(lb_lines) + "\n")
    lb_obj = work / "aarch64-bw-long-br.o"
    lb_dbg = work / "aarch64-bw-long-br-dbg.o"
    lb_exe = work / "aarch64-bw-long-br"
    compile_dew(args.compiler, "aarch64", lb_src, lb_obj, ("--opt=release",))
    compile_dew(args.compiler, "aarch64", lb_src, lb_dbg, ("--opt=release", "--debug-info=full"))
    lb_rel_bin = work / "aarch64-bw-lb-rel.bin"
    lb_dbg_bin = work / "aarch64-bw-lb-dbg.bin"
    run(args.objcopy, "--only-section=.text", "-O", "binary", lb_obj, lb_rel_bin)
    run(args.objcopy, "--only-section=.text", "-O", "binary", lb_dbg, lb_dbg_bin)
    if len(lb_rel_bin.read_bytes()) <= (1 << 20):
        raise AssertionError(f"long-branch test .text unexpectedly <= 1 MiB ({len(lb_rel_bin.read_bytes())} B)")
    if lb_rel_bin.read_bytes() != lb_dbg_bin.read_bytes():
        raise AssertionError("aarch64 >1 MiB relaxed branch .text mismatch under --opt=release --debug-info=full")
    lb_asm, _ = run(args.objdump, "-d", lb_obj)
    if x18_re.search(lb_asm):
        raise AssertionError("aarch64 long-branch object referenced reserved x18/w18")
    link_program(args, work, "aarch64", shared, lb_obj, lb_exe)
    lb_out, lb_err = run(qemu, lb_exe, status=42)
    if lb_out or lb_err:
        raise AssertionError(f"aarch64 long-branch executable produced {lb_out!r} {lb_err!r}")

    # 4. Forwarded x0/d0 operand collision + folded-constant call + narrow-int call return regression.
    fwd_src = work / "aarch64-bw-fwd-x0-d0.dew"
    fwd_src.write_text(
        "fn step_gp(v: U64) -> U64 { black_box(v + 7u64) }\n"
        "fn step_fp(v: F64) -> F64 { black_box(v + 0.5) }\n"
        "fn ret_const_u64() -> U64 { 0x123456789u64 }\n"
        "fn ret_neg_i8(v: I8) -> I8 { black_box(v - 10i8) }\n"
        "fn test_gp_fwd(a: U64) -> U64 {\n"
        "    let v0 = a + 1u64; let v1 = a + 2u64; let v2 = a + 3u64; let v3 = a + 4u64;\n"
        "    let v4 = a + 5u64; let v5 = a + 6u64; let v6 = a + 7u64; let v7 = a + 8u64;\n"
        "    let v8 = a + 9u64; let v9 = a + 10u64; let v10 = a + 11u64; let v11 = a + 12u64;\n"
        "    let v12 = a + 13u64; let v13 = a + 14u64; let v14 = a + 15u64; let v15 = a + 16u64;\n"
        "    let v16 = a + 17u64; let v17 = a + 18u64; let v18 = a + 19u64; let v19 = a + 20u64;\n"
        "    let d0 = v19 - step_gp(a);\n"
        "    let d1 = v18 - step_gp(v0);\n"
        "    let c = ret_const_u64();\n"
        "    let n = ret_neg_i8(5i8);\n"
        "    let sum = v0 + v1 + v2 + v3 + v4 + v5 + v6 + v7 + v8 + v9 + v10 + v11 + v12 + v13 + v14 + v15 + v16 + v17 + v18 + v19;\n"
        "    if n < 0i8 { sum + d0 + d1 + c } else { 0u64 }\n"
        "}\n"
        "fn test_fp_fwd(a: F64) -> F64 {\n"
        "    let f0 = a + 1.0; let f1 = a + 2.0; let f2 = a + 3.0; let f3 = a + 4.0;\n"
        "    let f4 = a + 5.0; let f5 = a + 6.0; let f6 = a + 7.0; let f7 = a + 8.0;\n"
        "    let f8 = a + 9.0; let f9 = a + 10.0; let f10 = a + 11.0; let f11 = a + 12.0;\n"
        "    let f12 = a + 13.0; let f13 = a + 14.0; let f14 = a + 15.0; let f15 = a + 16.0;\n"
        "    let f16 = a + 17.0; let f17 = a + 18.0; let f18 = a + 19.0; let f19 = a + 20.0;\n"
        "    let f20 = a + 21.0; let f21 = a + 22.0; let f22 = a + 23.0; let f23 = a + 24.0;\n"
        "    let f24 = a + 25.0; let f25 = a + 26.0;\n"
        "    let d0 = f25 - step_fp(a);\n"
        "    let d1 = f24 - step_fp(f0);\n"
        "    f0 + f1 + f2 + f3 + f4 + f5 + f6 + f7 + f8 + f9 + f10 + f11 + f12 + f13 + f14 + f15 + f16 + f17 + f18 + f19 + f20 + f21 + f22 + f23 + f24 + f25 + d0 + d1\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let g = test_gp_fwd(100u64);\n"
        "    let f = test_fp_fwd(10.0);\n"
        "    // v0..v19 = 20*100 + 210 = 2210; d0 = 120 - 107 = 13; d1 = 119 - 108 = 11; sum+d0+d1 = 2234\n"
        "    // f0..f25 = 26*10 + 351 = 611; d0 = 36 - 10.5 = 25.5; d1 = 35 - 11.5 = 23.5; total = 660.0\n"
        "    if g == 2234u64 + 0x123456789u64 && f == 660.0 { 42u32 } else { 1u32 }\n"
        "}\n"
    )
    fwd_obj = work / "aarch64-bw-fwd.o"
    fwd_exe = work / "aarch64-bw-fwd"
    compile_dew(args.compiler, "aarch64", fwd_src, fwd_obj, ("--opt=release",))
    link_program(args, work, "aarch64", shared, fwd_obj, fwd_exe)
    fwd_out, fwd_err = run(qemu, fwd_exe, status=42)
    if fwd_out or fwd_err:
        raise AssertionError(f"aarch64 bw fwd-x0-d0 produced {fwd_out!r} {fwd_err!r}")

    # 5. Freestanding dead raw_load* with folded [base + disp] / [base + idx * 4] regression
    #    (exact macOS/Windows desktop runtime release_slot_storage / dd_finish pattern) +
    #    macos-aarch64 & windows-aarch64 disassembly/relocation integrity audit.
    raw_src = work / "aarch64-bw-dead-raw-load.dew"
    raw_src.write_text(
        "freestanding;\n"
        "type Address = U64;\n"
        'extern "dew.raw" {\n'
        '    fn raw_load32(address: Address) -> U32 = "load32";\n'
        '    fn raw_load64(address: Address) -> U64 = "load64";\n'
        '    fn raw_store64(address: Address, value: U64) -> Unit = "store64";\n'
        "}\n"
        "fn ignore_args(base: Address, ext: U64, a: U32, b: U32) -> Bool {\n"
        "    let _ = ext; let _ = a; let _ = b;\n"
        "    base != 0u64\n"
        "}\n"
        "export fn release_like(slot: Address, idx: U32) -> U32 {\n"
        "    let ext = raw_load64(slot + 24u64);\n"
        "    if ext != 0u64 {\n"
        "        let dead_disp = raw_load32(slot + 4u64);\n"
        "        let dead_idx = raw_load32(slot + (u32_pair(idx, 0u32) << 2u64));\n"
        "        if ignore_args(raw_load64(slot + 16u64), ext, dead_disp, dead_idx) {\n"
        "            raw_store64(slot + 16u64, 0u64);\n"
        "            return 1u32;\n"
        "        }\n"
        "    }\n"
        "    0u32\n"
        "}\n"
    )
    sp_adj_re = re.compile(rb"\b(?:add|sub)\tsp,\s*sp,\s*#(0x[0-9a-f]+|\d+)")
    raw_x0_re = re.compile(rb"\b(?:ldr|ldrb|ldrh)\s+[wx]0,\s*\[x0\]")
    audit_cases = [
        ("linux", raw_src, True),
        ("macos", raw_src, True),
        ("windows", raw_src, True),
        ("macos", ROOT / "fixtures/growable-arrays.dew", False),
        ("windows", ROOT / "fixtures/self-host-native.dew", False),
    ]
    for os_name, src_path, check_dead_raw in audit_cases:
        aobj = work / f"aarch64-bw-audit-{os_name}-{src_path.stem}.o"
        adata, _ = run(args.compiler, "--target=aarch64", f"--os={os_name}", "--opt=release", src_path)
        aobj.write_bytes(adata)
        aasm, _ = run(args.objdump, "-d", "-r", aobj)
        if x18_re.search(aasm):
            raise AssertionError(f"aarch64-{os_name} {src_path.name} referenced reserved x18/w18")
        for m in sp_adj_re.finditer(aasm):
            if int(m.group(1), 0) % 16 != 0:
                raise AssertionError(f"aarch64-{os_name} {src_path.name} unaligned SP adjust: {m.group(0)!r}")
        alines = aasm.splitlines()
        for idx_l, ln in enumerate(alines):
            if check_dead_raw and raw_x0_re.search(ln):
                raise AssertionError(f"aarch64-{os_name} dead raw_load emitted uninitialized [x0] load: {ln!r}")
            if b"R_AARCH64_" in ln and idx_l > 0:
                prev = alines[idx_l - 1]
                if (b"CALL26" in ln or b"JUMP26" in ln) and b"\tbl\t" not in prev and b"\tb\t" not in prev:
                    raise AssertionError(f"aarch64-{os_name} mismatched CALL26/JUMP26 reloc: {prev!r} || {ln!r}")
                if b"ADR_PREL_PG_HI21" in ln and b"\tadrp\t" not in prev:
                    raise AssertionError(f"aarch64-{os_name} mismatched ADRP reloc: {prev!r} || {ln!r}")
                if b"ADD_ABS_LO12" in ln and b"\tadd\t" not in prev and b"\tldr" not in prev and b"\tstr" not in prev:
                    raise AssertionError(f"aarch64-{os_name} mismatched LO12 reloc: {prev!r} || {ln!r}")

    # 6. >4 GiB String pointer width preservation (macOS/Windows >4 GiB .rodata) +
    #    arm_fused_u32_low in FUSED_ALU + (a >> k) & 1 == 0 (ubfx/tbz conflict) regression.
    hi_src = work / "aarch64-bw-hiaddr-fusion.dew"
    hi_src.write_text(
        "fn str_sum(s: String, salt: U32) -> U32 {\n"
        "    if s == null { return 0u32; }\n"
        "    var acc = salt;\n"
        "    var i = 0u32;\n"
        "    while i < s.len {\n"
        "        acc = acc + u32_from_u8(s[i]);\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "fn choose_str(flag: Bool) -> String {\n"
        '    let a = "alpha-hi-str";\n'
        '    let b = "beta-hi-str!";\n'
        "    if flag { a } else { b }\n"
        "}\n"
        "fn spill_strings(n: U32) -> U32 {\n"
        '    let s0 = "one-111"; let s1 = "two-222"; let s2 = "thr-333"; let s3 = "fou-444";\n'
        '    let s4 = "fiv-555"; let s5 = "six-666"; let s6 = "sev-777"; let s7 = "eig-888";\n'
        '    let s8 = "nin-999"; let s9 = "ten-000"; let s10 = "elv-aaa"; let s11 = "twv-bbb";\n'
        "    var cur = choose_str(n > 0u32);\n"
        "    let c0 = black_box(str_sum(s0, n));\n"
        "    let c1 = black_box(str_sum(s1, c0));\n"
        "    let c2 = black_box(str_sum(s2, c1));\n"
        "    let c3 = black_box(str_sum(s3, c2));\n"
        "    let c4 = black_box(str_sum(s4, c3));\n"
        "    let c5 = black_box(str_sum(s5, c4));\n"
        "    let c6 = black_box(str_sum(s6, c5));\n"
        "    let c7 = black_box(str_sum(s7, c6));\n"
        "    let c8 = black_box(str_sum(s8, c7));\n"
        "    let c9 = black_box(str_sum(s9, c8));\n"
        "    let c10 = black_box(str_sum(s10, c9));\n"
        "    let c11 = black_box(str_sum(s11, c10));\n"
        '    if c11 == 0u32 { cur = "fallback"; }\n'
        "    str_sum(cur, c11)\n"
        "}\n"
        "fn test_fused_u32_low_and_tbz(x: U64, base: U32, flags: U32) -> U32 {\n"
        "    let packed = base | (u32_low(x) << 6u32);\n"
        "    let bit16 = if ((flags >> 16u32) & 1u32) == 0u32 { 10u32 } else { 20u32 };\n"
        "    packed + bit16\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let h = spill_strings(1u32);\n"
        "    let f0 = test_fused_u32_low_and_tbz(0x1234567800000005u64, 3u32, 0x00000000u32);\n"
        "    let f1 = test_fused_u32_low_and_tbz(0xdeadbeef00000007u64, 1u32, 0x00010000u32);\n"
        "    // f0 = (3 | (5 << 6)) + 10 = 323 + 10 = 333\n"
        "    // f1 = (1 | (7 << 6)) + 20 = 449 + 20 = 469\n"
        "    if h > 1000u32 && f0 == 333u32 && f1 == 469u32 { 42u32 } else { 1u32 }\n"
        "}\n"
    )
    hi_obj = work / "aarch64-bw-hiaddr-fusion.o"
    hi_exe = work / "aarch64-bw-hiaddr-fusion"
    compile_dew(args.compiler, "aarch64", hi_src, hi_obj, ("--opt=release",))
    run(args.lld, "-flavor", "gnu", "-static", "--build-id=none", "--image-base=0x140000000",
        *shared, hi_obj, "-o", hi_exe)
    hi_out, hi_err = run(qemu, hi_exe, status=42)
    if hi_out or hi_err:
        raise AssertionError(f"aarch64 hiaddr-fusion produced {hi_out!r} {hi_err!r}")

    # 7. Non-simple (cyclic/overlapping phi homes) OP_EDGE backedge to a non-fallthrough loop body:
    #    ensure the backward emitter suppresses forward-PC `arm_try_backedge_test` / `arm_short_backedge`
    #    inside `native_edge` (which otherwise encodes a self-loop back to `ins` offset 0).
    be_src = work / "aarch64-bw-cyclic-backedge.dew"
    be_src.write_text(
        "fn check_extra(x: U32) -> Bool {\n"
        "    if black_box(x) == 0u32 { return false; }\n"
        "    black_box(x) > 100u32\n"
        "}\n"
        "fn non_leaf_backedge(n: U32, extra: U32, a0: U32, b0: U32, c0: U32) -> U32 {\n"
        "    var i = 0u32;\n"
        "    var a = a0;\n"
        "    var b = b0;\n"
        "    var c = c0;\n"
        "    while i < n || check_extra(extra) {\n"
        "        let oa = a;\n"
        "        let ob = b;\n"
        "        let oc = c;\n"
        "        if (i & 1u32) == 0u32 {\n"
        "            a = ob;\n"
        "            b = oc;\n"
        "            c = oa + 1u32;\n"
        "            i = i + 1u32;\n"
        "            continue;\n"
        "        }\n"
        "        a = oc;\n"
        "        b = oa;\n"
        "        c = ob + 2u32;\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    a + b * 3u32 + c * 7u32\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let s = non_leaf_backedge(black_box(12u32), black_box(0u32), black_box(1u32), black_box(2u32), black_box(3u32));\n"
        "    if s == 118u32 { 42u32 } else { 1u32 }\n"
        "}\n",
        encoding="utf-8",
    )
    be_obj = work / "aarch64-bw-cyclic-backedge.o"
    be_dbg = work / "aarch64-bw-cyclic-backedge-dbg.o"
    be_exe = work / "aarch64-bw-cyclic-backedge"
    compile_dew(args.compiler, "aarch64", be_src, be_obj, ("--opt=release", "--verify-clobber"))
    compile_dew(args.compiler, "aarch64", be_src, be_dbg, ("--opt=release", "--debug-info=full"))
    be_rel_bin = work / "aarch64-bw-be-rel.bin"
    be_dbg_bin = work / "aarch64-bw-be-dbg.bin"
    run(args.objcopy, "--only-section=.text", "-O", "binary", be_obj, be_rel_bin)
    run(args.objcopy, "--only-section=.text", "-O", "binary", be_dbg, be_dbg_bin)
    if be_rel_bin.read_bytes() != be_dbg_bin.read_bytes():
        raise AssertionError("aarch64 cyclic-backedge .text mismatch under --opt=release --debug-info=full")
    link_program(args, work, "aarch64", shared, be_obj, be_exe)
    be_out, be_err = run(qemu, be_exe, status=42)
    if be_out or be_err:
        raise AssertionError(f"aarch64 cyclic-backedge produced {be_out!r} {be_err!r}")


def check_sweep3_cross_parity(args, work, target, qemu, shared):
    src = ROOT / "fixtures/sweep3-cross-parity.dew"
    obj = work / f"{target}-sweep3-cross-parity.o"
    exe = work / f"{target}-sweep3-cross-parity"
    compile_dew(args.compiler, target, src, obj, ("--opt=release", "--verify-clobber"))
    link_program(args, work, target, shared, obj, exe)
    out, err = run(qemu, exe, status=42)
    if out or err:
        raise AssertionError(f"{target} sweep3-cross-parity produced {out!r} {err!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    add_runtime_selection(parser)
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--objdump", default="llvm-objdump")
    parser.add_argument("--objcopy", default="llvm-objcopy")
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
