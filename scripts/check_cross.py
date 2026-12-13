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
    "checked/utf8.dew", "checked/codec-ranges.dew", "checked/json_edges.dew",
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
    data, _ = run(compiler, f"-Dtarget={profile}", "-Dos=linux", *extra_flags, source)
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
        extra_compile = ("-Drvv=true",) if (not arm and fixture == "simd-loops.dew") else ()
        compile_dew(args.compiler, profile, ROOT / "fixtures" / fixture, obj, extra_compile)
        if not arm and fixture == "simd-loops.dew":
            # Verify default RV64GC (-Drvv=false) does NOT leak RVV instructions into byte reductions.
            gc_sl_obj = work / f"{target}-gc-{tag}.o"
            compile_dew(args.compiler, profile, ROOT / "fixtures" / fixture, gc_sl_obj)
            gc_sum_asm = body(args, gc_sl_obj, "sum_bytes", extra_objdump)
            if b"vsetvli" in gc_sum_asm or b"vsetivli" in gc_sum_asm or b"vwredsumu.vs" in gc_sum_asm:
                raise AssertionError(f"default RV64GC (-Drvv=false) leaked RVV into sum_bytes in {gc_sl_obj}")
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
                        ("--opt=release", "--debug-info=full"))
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
        # Pure RV64GC (-Dzba=false -Dzbb=false): zero Zba/Zbb insns, debug-info .text identity, and runtime parity
        gc_obj = work / "riscv64-rv64gc-zba-zbb.o"
        gc_dbg_obj = work / "riscv64-rv64gc-zba-zbb-dbg.o"
        gc_exe = work / "riscv64-rv64gc-zba-zbb"
        compile_dew(args.compiler, target, bm_fixture, gc_obj, ("-Dzba=false", "-Dzbb=false"))
        compile_dew(args.compiler, target, bm_fixture, gc_dbg_obj, ("-Dzba=false", "-Dzbb=false", "--opt=release", "--debug-info=full"))
        gc_asm, _ = run(args.objdump, "-d", *extra_objdump, gc_obj)
        if RV64_ZBA_RE.search(gc_asm) or RV64_ZBB_RE.search(gc_asm):
            raise AssertionError("pure RV64GC (-Dzba=false -Dzbb=false) leaked Zba/Zbb instructions")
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
        # Independent -Dzba=false and -Dzbb=false toggles
        nozba_obj = work / "riscv64-nozba-zba-zbb.o"
        nozba_exe = work / "riscv64-nozba-zba-zbb"
        compile_dew(args.compiler, target, bm_fixture, nozba_obj, ("-Dzba=false",))
        nozba_asm, _ = run(args.objdump, "-d", *extra_objdump, nozba_obj)
        if RV64_ZBA_RE.search(nozba_asm):
            raise AssertionError("RV64 -Dzba=false leaked Zba instructions")
        link_program(args, work, target, shared, nozba_obj, nozba_exe)
        run(qemu, "-cpu", "rv64,v=false", nozba_exe, status=42)
        nozbb_obj = work / "riscv64-nozbb-zba-zbb.o"
        nozbb_exe = work / "riscv64-nozbb-zba-zbb"
        compile_dew(args.compiler, target, bm_fixture, nozbb_obj, ("-Dzbb=false",))
        nozbb_asm, _ = run(args.objdump, "-d", *extra_objdump, nozbb_obj)
        if RV64_ZBB_RE.search(nozbb_asm):
            raise AssertionError("RV64 -Dzbb=false leaked Zbb instructions")
        link_program(args, work, target, shared, nozbb_obj, nozbb_exe)
        run(qemu, "-cpu", "rv64,v=false", nozbb_exe, status=42)
        # Verify -Dzbb=false does not corrupt RV64 SIMD functions (no x86_v3 bit-31 collision)
        simd_nozbb_obj = work / "riscv64-nozbb-simd-lanes.o"
        simd_nozbb_exe = work / "riscv64-nozbb-simd-lanes"
        compile_dew(args.compiler, target, ROOT / "fixtures/simd-lanes.dew", simd_nozbb_obj, ("-Dzbb=false",))
        simd_nozbb_asm, _ = run(args.objdump, "-d", *extra_objdump, simd_nozbb_obj)
        if b"<unknown>" in simd_nozbb_asm or RV64_ZBB_RE.search(simd_nozbb_asm):
            raise AssertionError("RV64 -Dzbb=false corrupted or leaked Zbb in simd-lanes.dew")
        link_program(args, work, target, shared, simd_nozbb_obj, simd_nozbb_exe)
        run(qemu, "-cpu", f"{RVV_CPU},vlen=128", simd_nozbb_exe, status=42)
        # Verify -Drvv=true -Dzba=false preserves RVV byte reductions in simd-loops.dew (no RV_FLAG_NO_SIMD collision)
        sl_nozba_obj = work / "riscv64-nozba-simd-loops.o"
        sl_nozba_exe = work / "riscv64-nozba-simd-loops"
        compile_dew(args.compiler, target, ROOT / "fixtures/simd-loops.dew", sl_nozba_obj, ("-Drvv=true", "-Dzba=false"))
        sl_nozba_asm, _ = run(args.objdump, "-d", *extra_objdump, sl_nozba_obj)
        if RV64_ZBA_RE.search(sl_nozba_asm):
            raise AssertionError("RV64 -Dzba=false leaked Zba in simd-loops.dew")
        if b"vwredsumu.vs" not in body(args, sl_nozba_obj, "sum_bytes", extra_objdump):
            raise AssertionError("RV64 -Dzba=false accidentally disabled RVV byte reduction in simd-loops.dew")
        link_program(args, work, target, shared, sl_nozba_obj, sl_nozba_exe)
        run(qemu, "-cpu", f"{RVV_CPU},vlen=128", sl_nozba_exe, status=42)
        # Verify -Drvv=true -Dzba=false emits zero Zba instructions in auto-vec-loops.dew
        rvv_nozba_obj = work / "riscv64-rvv-nozba-auto-vec.o"
        rvv_nozba_exe = work / "riscv64-rvv-nozba-auto-vec"
        compile_dew(args.compiler, target, ROOT / "fixtures/auto-vec-loops.dew", rvv_nozba_obj, ("-Drvv=true", "-Dzba=false"))
        rvv_nozba_asm, _ = run(args.objdump, "-d", *extra_objdump, rvv_nozba_obj)
        if RV64_ZBA_RE.search(rvv_nozba_asm):
            raise AssertionError("RV64 -Drvv=true -Dzba=false leaked Zba in auto-vec-loops.dew")
        link_program(args, work, target, shared, rvv_nozba_obj, rvv_nozba_exe)
        run(qemu, "-cpu", f"{RVV_CPU},vlen=128", rvv_nozba_exe, status=42)
        check_rv64_backward(args, work, shared, qemu, extra_objdump)
    print(f"{target}: {len(FIXTURES)} fixtures passed")


def check_rv64_backward(args, work, shared, qemu, extra_objdump):
    # 1. Exact Phase-3 >4 KiB B-type relaxation (forward branch, loop backedge, and array bounds stub)
    #    plus --opt=release --debug-info=full .text byte-identity and -Dzba=false -Dzbb=false zero-leak.
    lines = [
        "fn long_relaxed(flag: Bool, arr: Ref<Array<U64>>, idx: U32, trips: U32) -> U64 {",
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
    compile_dew(args.compiler, "riscv64", lb_src, lb_gc, ("-Dzba=false", "-Dzbb=false"))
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
        raise AssertionError("RV64 long-branch -Dzba=false -Dzbb=false leaked Zba/Zbb or bad encoding")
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
    _, spill_err = run(args.compiler, "-Dtarget=riscv64", "-Dos=linux", "-Dspills=true", *sci_srcs)
    total_spills = 0
    for m in re.finditer(rb"(\d+) stack-home loads, (\d+) stack-home stores", spill_err):
        total_spills += int(m.group(1)) + int(m.group(2))
    if total_spills == 0 or total_spills > 580:
        raise AssertionError(
            f"rv64 backward spill bound regressed on 01_float_sci.dew: {total_spills} (expected 1..580)\n"
            f"{spill_err.decode(errors='replace')}"
        )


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
