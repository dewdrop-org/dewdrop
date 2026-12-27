"""Exercise ordinary checked applications linked to the Dew serial runtime."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import wasmtime

from check_foundation import verify_process
from check_wasm_runtime import TRAP_ASSERT, TRAP_DIV, WASM_COMMAND_PROBE, run_facet, run_wasi
from native_link import assemble_linux, check_freestanding
from self_host_matrix import native_host_arch


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
LINUX_PROBES = ("self-host-native.dew", "growable-arrays.dew")
BYTE_PROBES = ("checked/utf8.dew", "checked/codec-ranges.dew", "checked/json_edges.dew", "checked/general_arrays_and_structs.dew", "checked/ref_hoist_soundness.dew", "checked/copy_elision.dew", "checked/ro_agg_copy_elision.dew", "checked/borrow_fold_rt_guard.dew")
GENERAL_ARRAYS_PROBE = "checked/general_arrays_and_structs.dew"
REF_HOIST_PROBE = "checked/ref_hoist_soundness.dew"
COPY_ELISION_PROBE = "checked/copy_elision.dew"
RO_AGG_COPY_ELISION_PROBE = "checked/ro_agg_copy_elision.dew"
REFERENCE_PROBE = "checked/reference-lifetime.dew"
DIV_ZERO_TRAP = b"trap: division by zero\n"
SIGNED_OVERFLOW_TRAP = b"trap: signed division overflow\n"
OOB_TRAP = b"trap: array index out of bounds\n"
SCRATCH_EXHAUSTED_TRAP = b"trap: scratch capacity exhausted\n"
EXPIRED = b"trap: expired array reference\n"
NEGATIVE_ARRAY_STRUCT_CASES = (
    ("nested-array", "fn f(xs: Array<Array<U32>>) -> U32 { xs.length }\n"),
    ("array-of-array-struct", "struct G { a: Array<U32>; } fn f(xs: Array<G>) -> U32 { xs.length }\n"),
    ("array-of-array-view", "fn f(xs: Array<&Array<U32>>) -> U32 { xs.length }\n"),
    ("array-of-native-struct", "#repr(C)\nstruct N { x: U32; }\nfn f(xs: Array<N>) -> U32 { xs.length }\n"),
    ("array-of-v128", "fn f(xs: Array<V128>) -> U32 { xs.length }\n"),
    ("native-struct-with-array", "#repr(C)\nstruct BadNative { xs: Array<U32>; }\nfn f() -> U32 { 0u32 }\n"),
    ("enum-with-array", "enum BadEnum { A(Array<U32>); B; }\nfn f() -> U32 { 0u32 }\n"),
    ("tuple-with-array", "fn f(t: (Array<U32>, U32)) -> U32 { 0u32 }\n"),
    ("borrow-tuple-array-elem", "fn f() -> U32 { let pts: Array<(U32, U32)> = [(1u32, 2u32)]; let _ = &pts[0u32]; 0u32 }\n"),
    ("assign-immut-array-field", "struct G { edges: Array<U32>; }\nfn f() -> U32 { let g = G::{ edges: [1u32] }; g.edges = [2u32]; 0u32 }\n"),
    ("array-of-newtype-array-struct", "struct Bag { xs: Array<U32>; }\nenum BagWrap { Wrap(Bag); }\nstruct Outer { w: BagWrap; }\nfn f(xs: Array<Outer>) -> U32 { xs.length }\n"),
    ("enum-of-newtype-array-struct", "struct Bag { xs: Array<U32>; }\nenum BagWrap { Wrap(Bag); }\nenum BadE { A(BagWrap); B; }\nfn f() -> U32 { 0u32 }\n"),
    ("native-of-newtype-array-struct", "struct Bag { xs: Array<U32>; }\nenum BagWrap { Wrap(Bag); }\n#repr(C)\nstruct BadN { w: BagWrap; }\nfn f() -> U32 { 0u32 }\n"),
)


def execute(*args, capture=False):
    return subprocess.run(args, check=True, cwd=ROOT, capture_output=capture, timeout=120).stdout


def compile_application(args, fixture, target, output):
    source = fixture if isinstance(fixture, Path) else FIXTURES / fixture
    with output.open("wb") as stream:
        subprocess.run((args.dew, f"--target={target}", source),
                       check=True, cwd=ROOT, stdout=stream, timeout=120)


def verify_ref_hoist_and_cold_traps(args, target, obj, subdir):
    objdump = shutil.which("llvm-objdump")
    if not objdump and os.environ.get("CI"):
        raise RuntimeError(f"{target}: llvm-objdump is required in CI")
    if objdump:
        dis = execute(objdump, "-dr", obj, capture=True).decode("utf-8", errors="replace")

        def fn_lines(symbol):
            marker = f"<{symbol}>:"
            start = dis.find(marker)
            assert start != -1, f"{target}: missing symbol {symbol}"
            rest = dis[start:].splitlines()
            out = []
            for line in rest[1:]:
                if not line.strip():
                    break
                out.append(line)
            return out

        def split_at_ret(lines, symbol):
            ret_idx = None
            for idx, line in enumerate(lines):
                parts = line.split("\t")
                mnem = parts[-1].strip().split()[0] if parts else ""
                if mnem in ("ret", "retq"):
                    ret_idx = idx
                    break
            assert ret_idx is not None, f"{target}: no ret in {symbol}"
            return "\n".join(lines[:ret_idx]), "\n".join(lines[ret_idx + 1:])

        for sym in ("dw_ref_loop_u32", "dw_ref_straight_u32", "dw_ref_loop_u64", "dw_ref_straight_u64", "dw_ref_loop_u8"):
            hot, cold = split_at_ret(fn_lines(sym), sym)
            assert hot.count("dd_ref_probe") == 1, f"{target}/{sym}: expected 1 dd_ref_probe in hot path:\n{hot}"
            assert "dd_ref_get" not in hot and "dd_ref_set" not in hot, f"{target}/{sym}: unexpected dd_ref_get/set in hot path:\n{hot}"
            assert "dd_ref_get" in cold, f"{target}/{sym}: expected cold dd_ref_get slow stub after ret:\n{cold}"

        for sym in ("dw_div_and_trap", "dw_packed_unhoisted"):
            hot, cold = split_at_ret(fn_lines(sym), sym)
            assert "dd_numeric_trap" not in hot and "dd_trap" not in hot, f"{target}/{sym}: inline trap in hot path:\n{hot}"
            assert "dd_numeric_trap" in cold or "dd_trap" in cold, f"{target}/{sym}: expected outlined trap in cold tail:\n{cold}"

    objcopy = shutil.which("llvm-objcopy") or (shutil.which("objcopy") if target == "x86_64" else None)
    if not objcopy and os.environ.get("CI"):
        raise RuntimeError(f"{target}: llvm-objcopy is required in CI")
    if objcopy:
        rel_o = subdir / "ref_hoist_rel.o"
        dbg_o = subdir / "ref_hoist_dbg.o"
        with rel_o.open("wb") as stream:
            subprocess.run((args.dew, f"--target={target}", "--opt=release", FIXTURES / REF_HOIST_PROBE),
                           check=True, cwd=ROOT, stdout=stream, timeout=120)
        with dbg_o.open("wb") as stream:
            subprocess.run((args.dew, f"--target={target}", "--opt=release", "--debug-info=full", FIXTURES / REF_HOIST_PROBE),
                           check=True, cwd=ROOT, stdout=stream, timeout=120)
        rel_txt = subdir / "ref_hoist_rel.text"
        dbg_txt = subdir / "ref_hoist_dbg.text"
        execute(objcopy, "-O", "binary", "-j", ".text", rel_o, rel_txt)
        execute(objcopy, "-O", "binary", "-j", ".text", dbg_o, dbg_txt)
        assert rel_txt.read_bytes() == dbg_txt.read_bytes(), f"{target}: OP_DEBUG drift: --opt=release --debug-info=full .text differs from --opt=release"


def verify_copy_elision(args, target, obj, subdir):
    elided_fns = (
        "elide_last_use_u32",
        "elide_last_use_u8",
        "elide_param_forward",
        "elide_recursive_param",
        "elide_mutually_exclusive_branches",
        "elide_loop_local_alloc",
        "elide_dead_borrow_before_move",
        "elide_callee_returns_param",
        "elide_struct_field_init",
        "elide_from_callee_return",
        "elide_refresh_late_caller",
    )
    kept_fns = (
        "keep_non_last_use",
        "keep_same_call_alias",
        "keep_loop_carried_use",
        "keep_nested_loop_outer_use",
        "keep_live_array_borrow",
        "keep_same_call_borrow_alias",
        "keep_live_elem_ref",
        "keep_escaped_borrow_return",
        "keep_borrow_in_struct",
        "keep_struct_field_load",
        "keep_branch_phi_alias",
        "keep_refresh_late_caller",
    )

    ir = execute(args.dew, f"--target={target}", "--dump-ir", FIXTURES / COPY_ELISION_PROBE, capture=True).decode("utf-8", errors="replace")

    def ir_section(name):
        marker = f"func {name}:"
        start = ir.find(marker)
        assert start != -1, f"{target}: missing IR section {name}"
        nxt = ir.find("\nfunc ", start + len(marker))
        return ir[start:] if nxt == -1 else ir[start:nxt]

    for fn in elided_fns:
        sec = ir_section(fn)
        assert "object.copy" not in sec, f"{target}/{fn}: expected 0 object.copy in IR:\n{sec}"
    for fn in kept_fns:
        sec = ir_section(fn)
        assert "object.copy" in sec, f"{target}/{fn}: expected preserved object.copy in IR:\n{sec}"

    objdump = shutil.which("llvm-objdump")
    if not objdump and os.environ.get("CI"):
        raise RuntimeError(f"{target}: llvm-objdump is required in CI")
    if objdump:
        dis = execute(objdump, "-dr", obj, capture=True).decode("utf-8", errors="replace")

        def dis_fn(sym):
            marker = f"<{sym}>:"
            start = dis.find(marker)
            assert start != -1, f"{target}: missing symbol {sym}"
            lines = []
            for line in dis[start:].splitlines()[1:]:
                if not line.strip():
                    break
                lines.append(line)
            return "\n".join(lines)

        for fn in elided_fns:
            body = dis_fn(f"dw_{fn}")
            assert "dd_copy" not in body, f"{target}/dw_{fn}: unexpected dd_copy in disassembly:\n{body}"
        for fn in kept_fns:
            body = dis_fn(f"dw_{fn}")
            assert "dd_copy" in body, f"{target}/dw_{fn}: expected dd_copy in disassembly:\n{body}"

    objcopy = shutil.which("llvm-objcopy") or (shutil.which("objcopy") if target == "x86_64" else None)
    if not objcopy and os.environ.get("CI"):
        raise RuntimeError(f"{target}: llvm-objcopy is required in CI")
    if objcopy:
        rel_o = subdir / "copy_elision_rel.o"
        dbg_o = subdir / "copy_elision_dbg.o"
        with rel_o.open("wb") as stream:
            subprocess.run((args.dew, f"--target={target}", "--opt=release", "--verify-after-each-pass", FIXTURES / COPY_ELISION_PROBE),
                           check=True, cwd=ROOT, stdout=stream, timeout=120)
        with dbg_o.open("wb") as stream:
            subprocess.run((args.dew, f"--target={target}", "--opt=release", "--debug-info=full", "--verify-after-each-pass", FIXTURES / COPY_ELISION_PROBE),
                           check=True, cwd=ROOT, stdout=stream, timeout=120)
        rel_txt = subdir / "copy_elision_rel.text"
        dbg_txt = subdir / "copy_elision_dbg.text"
        execute(objcopy, "-O", "binary", "-j", ".text", rel_o, rel_txt)
        execute(objcopy, "-O", "binary", "-j", ".text", dbg_o, dbg_txt)
        assert rel_txt.read_bytes() == dbg_txt.read_bytes(), f"{target}: OP_DEBUG drift on copy_elision.dew"


def verify_ro_agg_copy_elision(args, target, subdir):
    ro_fns = ("ro_topdown_caller", "ro_topdown_callee", "ro_self_rec", "ro_mutual_a", "ro_mutual_b")
    kept_fns = ("mut_arr_caller", "mut_mutual_caller", "alias_arr_and_holder_caller")
    ir = execute(args.dew, f"--target={target}", "--dump-ir", FIXTURES / RO_AGG_COPY_ELISION_PROBE, capture=True).decode("utf-8", errors="replace")

    def ir_section(name):
        marker = f"func {name}:"
        start = ir.find(marker)
        assert start != -1, f"{target}: missing IR section {name}"
        nxt = ir.find("\nfunc ", start + len(marker))
        return ir[start:] if nxt == -1 else ir[start:nxt]

    for fn in ro_fns:
        sec = ir_section(fn)
        assert "object.copy" not in sec, f"{target}/{fn}: expected 0 object.copy in IR:\n{sec}"
    for fn in kept_fns:
        sec = ir_section(fn)
        assert "object.copy" in sec, f"{target}/{fn}: expected preserved object.copy in IR:\n{sec}"

    objcopy = shutil.which("llvm-objcopy") or (shutil.which("objcopy") if target == "x86_64" else None)
    if not objcopy and os.environ.get("CI"):
        raise RuntimeError(f"{target}: llvm-objcopy is required in CI")
    if objcopy:
        rel_o = subdir / "ro_agg_rel.o"
        dbg_o = subdir / "ro_agg_dbg.o"
        with rel_o.open("wb") as stream:
            subprocess.run((args.dew, f"--target={target}", "--opt=release", "--verify-after-each-pass", FIXTURES / RO_AGG_COPY_ELISION_PROBE),
                           check=True, cwd=ROOT, stdout=stream, timeout=120)
        with dbg_o.open("wb") as stream:
            subprocess.run((args.dew, f"--target={target}", "--opt=release", "--debug-info=full", "--verify-after-each-pass", FIXTURES / RO_AGG_COPY_ELISION_PROBE),
                           check=True, cwd=ROOT, stdout=stream, timeout=120)
        rel_txt = subdir / "ro_agg_rel.text"
        dbg_txt = subdir / "ro_agg_dbg.text"
        execute(objcopy, "-O", "binary", "-j", ".text", rel_o, rel_txt)
        execute(objcopy, "-O", "binary", "-j", ".text", dbg_o, dbg_txt)
        assert rel_txt.read_bytes() == dbg_txt.read_bytes(), f"{target}: ro_agg_copy_elision --opt=release vs --debug-info=full .text mismatch"


def check_native_target(args, work, runtime, target):
    emulator = ()
    if target != native_host_arch():
        qemu = shutil.which(f"qemu-{target}") or shutil.which(f"qemu-{target}-static")
        if not qemu and args.require_emulators:
            raise RuntimeError(f"missing QEMU for {target}")
        emulator = None if not qemu else ((qemu, "-cpu", "max") if target == "x86_64" else (qemu,))
    for fixture in (*LINUX_PROBES, *BYTE_PROBES, REFERENCE_PROBE):
        name = Path(fixture).stem
        subdir = work / f"{target}-{name}"
        subdir.mkdir()
        obj = subdir / "application.o"
        compile_application(args, fixture, target, obj)
        if fixture == REF_HOIST_PROBE:
            verify_ref_hoist_and_cold_traps(args, target, obj, subdir)
        if fixture == COPY_ELISION_PROBE:
            verify_copy_elision(args, target, obj, subdir)
        if fixture == RO_AGG_COPY_ELISION_PROBE:
            verify_ro_agg_copy_elision(args, target, subdir)
        is_native_probe = fixture == "self-host-native.dew"
        variants = ((), ("--no-vectors",)) if name == "utf8" else ((),)
        for number, variant in enumerate(variants):
            executable = subdir / f"program-{number}"
            options = ()
            if fixture == REFERENCE_PROBE:
                (host,) = assemble_linux(args.clang, target, subdir, (FIXTURES / "checked/reference-lifetime.c",))
                options += ("--link-object", host)
            from native_link import dewlink_command
            execute(*dewlink_command(f"linux-{target}", obj, executable,
                                     "--clang", args.clang, "--lld", args.lld, *runtime, *options, *variant))
            check_freestanding(execute(args.readelf, "-lWd", executable, capture=True),
                               execute(args.readelf, "-Ws", executable, capture=True))
            if emulator is None:
                continue
            launcher = emulator
            if target == "riscv64" and not variant:
                launcher += ("-cpu", "rv64,v=true,vlen=128,vext_spec=v1.0")
            command = (*launcher, executable)
            verify_process(command, 0 if is_native_probe or fixture in (REFERENCE_PROBE, GENERAL_ARRAYS_PROBE, REF_HOIST_PROBE, COPY_ELISION_PROBE) else 42, b"")
            if is_native_probe:
                verify_process((*command, "trap"), 70, stderr=DIV_ZERO_TRAP)
                verify_process((*command, "callback-trap"), 70, stderr=SIGNED_OVERFLOW_TRAP)
            if fixture == REFERENCE_PROBE:
                for mode in ("trap", "callback-trap"):
                    verify_process((*command, mode), 70, stderr=EXPIRED)
            if fixture == GENERAL_ARRAYS_PROBE:
                for mode in ("trap", "callback-trap"):
                    verify_process((*command, mode), 70, stderr=OOB_TRAP)
            if fixture == COPY_ELISION_PROBE:
                verify_process((*command, "trap"), 70, stderr=EXPIRED)
                verify_process((*command, "callback-trap"), 70, stderr=OOB_TRAP)
            if fixture == REF_HOIST_PROBE:
                for mode in ("trap", "callback-trap"):
                    verify_process((*command, mode), 70, stderr=EXPIRED)
                # Also verify native straight-line stale &U64 and &U8 deterministic traps.
                straight_src = subdir / "stale_straight.dew"
                straight_src.write_text(
                    "fn stale64() -> &U64 { let a: Array<U64> = [1u64, 2u64]; &a[0u32] }\n"
                    "fn stale8() -> &U8 { let a: Array<U8> = [1u8, 2u8]; &a[0u32] }\n"
                    "fn use64(r: &U64) -> U64 { let a = ref_get(r); let b = ref_get(r); let _ = ref_set(r, a + b); ref_get(r) }\n"
                    "fn use8(r: &U8) -> U8 { let a = ref_get(r); let b = ref_get(r); let _ = ref_set(r, a + b); ref_get(r) }\n"
                    "pub fn run(mode: U32) -> U32 {\n"
                    "    if mode == 1u32 { let r = stale64(); let _ = use64(r); return 0u32; }\n"
                    "    if mode == 2u32 { let r = stale8(); let _ = use8(r); return 0u32; }\n"
                    "    let a64: Array<U64> = [3u64]; let a8: Array<U8> = [4u8];\n"
                    "    assert(use64(&a64[0u32]) == 6u64 && use8(&a8[0u32]) == 8u8); 0u32\n"
                    "}\n",
                    encoding="utf-8",
                )
                straight_o = subdir / "stale_straight.o"
                straight_bin = subdir / "stale_straight"
                compile_application(args, straight_src, target, straight_o)
                execute(*dewlink_command(f"linux-{target}", straight_o, straight_bin,
                                         "--clang", args.clang, "--lld", args.lld, *runtime))
                s_cmd = (*launcher, straight_bin)
                verify_process(s_cmd, 0, b"")
                for mode in ("trap", "callback-trap"):
                    verify_process((*s_cmd, mode), 70, stderr=EXPIRED)
    return f"linux-{target}: compiled and linked" + (", executed" if emulator is not None else "")


def check_wasm(args, work, runtime):
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    config.memory_reservation = 64 * 1024 * 1024
    config.memory_guard_size = 0
    engine = wasmtime.Engine(config)

    def build(fixture, *options, target="wasm32-wasi", engine=engine):
        name = Path(fixture).stem
        tag = f"{name}-{'facet' if '--facet' in options else 'wasi'}"
        raw = work / f"{tag}.wasm"
        linked = work / f"{tag}-command.wasm"
        compile_application(args, fixture, target, raw)
        execute(sys.executable, ROOT / "scripts/link_wasm.py", raw, linked, *runtime, *options)
        return wasmtime.Module.from_file(engine, linked)

    probe_source = work / "command-probe.dew"
    probe_source.write_text(WASM_COMMAND_PROBE, encoding="utf-8")
    wasi_probe = build(probe_source, "--fixture-host")
    facet_probe = build(probe_source, "--fixture-host", "--facet", target="wasm32-unknown")
    for run, module in ((lambda mod, mode: run_wasi(engine, mod, work, mode), wasi_probe),
                        (lambda mod, mode: run_facet(engine, mod, mode), facet_probe)):
        assert run(module, 0) == (0, b"", b"")
        assert run(module, 1) == (70, b"", TRAP_ASSERT)
        assert run(module, 2) == (70, b"", TRAP_DIV)
    assert run_wasi(engine, build("self-host-native.dew"), work) == (0, b"", b"")
    for fixture in ("growable-arrays.dew", *BYTE_PROBES):
        mod = build(fixture, "--fixture-host") if fixture in (GENERAL_ARRAYS_PROBE, REF_HOIST_PROBE, COPY_ELISION_PROBE) else build(fixture)
        expected_status = 0 if fixture in (GENERAL_ARRAYS_PROBE, REF_HOIST_PROBE, COPY_ELISION_PROBE) else 42
        assert run_wasi(engine, mod, work) == (expected_status, b"", b"")
        if fixture == COPY_ELISION_PROBE:
            wasm_ir = execute(args.dew, "--target=wasm32-wasi", "--dump-ir", FIXTURES / COPY_ELISION_PROBE, capture=True).decode("utf-8", errors="replace")
            for fn in ("elide_last_use_u32", "elide_last_use_u8", "elide_param_forward", "elide_recursive_param",
                       "elide_mutually_exclusive_branches", "elide_loop_local_alloc", "elide_dead_borrow_before_move",
                       "elide_callee_returns_param", "elide_struct_field_init", "elide_from_callee_return"):
                start = wasm_ir.find(f"func {fn}:")
                assert start != -1, f"wasm32/{fn}: missing in IR"
                nxt = wasm_ir.find("\nfunc ", start + 1)
                sec = wasm_ir[start:] if nxt == -1 else wasm_ir[start:nxt]
                assert "object.copy" not in sec, f"wasm32/{fn}: expected 0 object.copy:\n{sec}"
            assert run_wasi(engine, mod, work, 1) == (70, b"", EXPIRED)
            assert run_wasi(engine, mod, work, 2) == (70, b"", OOB_TRAP)
        if fixture == GENERAL_ARRAYS_PROBE:
            assert run_wasi(engine, mod, work, 1) == (70, b"", OOB_TRAP)
            assert run_wasi(engine, mod, work, 2) == (70, b"", OOB_TRAP)
            assert run_wasi(engine, mod, work, 3) == (70, b"", EXPIRED)
            assert run_wasi(engine, mod, work, 4) == (70, b"", SCRATCH_EXHAUSTED_TRAP)
        if fixture == REF_HOIST_PROBE:
            assert run_wasi(engine, mod, work, 1) == (70, b"", EXPIRED)
            assert run_wasi(engine, mod, work, 2) == (70, b"", EXPIRED)
            assert run_wasi(engine, mod, work, 3) == (70, b"", EXPIRED)
    scalar_config = wasmtime.Config()
    scalar_config.wasm_multi_memory = True
    scalar_config.wasm_relaxed_simd = False
    scalar_config.wasm_simd = False
    scalar_config.memory_reservation = 64 * 1024 * 1024
    scalar_config.memory_guard_size = 0
    scalar_engine = wasmtime.Engine(scalar_config)
    scalar_fixture = build("checked/utf8.dew", "--no-vectors", engine=scalar_engine)
    assert run_wasi(scalar_engine, scalar_fixture, work) == (42, b"", b"")
    try:
        build("checked/utf8.dew", engine=scalar_engine)
    except wasmtime.WasmtimeError as error:
        if "simd" not in str(error).lower():
            raise
    else:
        raise AssertionError("default UTF-8 runtime did not require SIMD")
    print("WASI Preview 1 and Facet: compiled, linked and executed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dew", type=lambda path: Path(path).resolve(),
                        default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--readelf", default=os.environ.get("READELF", "readelf"))
    parser.add_argument("--require-emulators", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-serial-") as directory:
        work = Path(directory)
        neg_work = work / "negative"
        neg_work.mkdir()
        for name, source in NEGATIVE_ARRAY_STRUCT_CASES:
            src_path = neg_work / f"{name}.dew"
            src_path.write_text(source, encoding="utf-8")
            res = subprocess.run((args.dew, src_path), cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)
            if res.returncode == 0:
                raise AssertionError(f"expected compiler rejection for negative case {name!r}")
            if res.returncode < 0 or res.returncode == 70 or res.returncode >= 128:
                raise AssertionError(
                    f"negative case {name!r} crashed/trapped with rc={res.returncode}:\n{res.stderr.decode('utf-8', 'replace')}"
                )
            if not res.stderr.strip():
                raise AssertionError(f"negative case {name!r} failed without diagnostic stderr (rc={res.returncode})")
        wasm_work = work / "wasm"
        wasm_work.mkdir()
        runtime = ("--runtime-dew", args.dew)
        targets = ("x86_64", "aarch64", "riscv64")
        workers = min(len(targets) + 1, max(1, os.cpu_count() or 4))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            native_futures = [pool.submit(check_native_target, args, work, runtime, target) for target in targets]
            wasm_future = pool.submit(check_wasm, args, wasm_work, runtime)
            for future in native_futures:
                print(future.result(), flush=True)
            wasm_future.result()


if __name__ == "__main__":
    main()
