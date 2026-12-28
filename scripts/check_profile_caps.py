"""Verify profile-configurable bounded capacities (generic specializations, scratch slots, recursion depth)."""

if not __debug__:
    raise SystemExit("check_profile_caps.py requires assertions; do not run Python with -O")

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from checked_runtime import checked_state_bytes
from wasm_host import Host
import wasmtime


def run(cmd, *, cwd=ROOT, timeout=60, stdout=subprocess.PIPE, stderr=subprocess.PIPE):
    return subprocess.run(cmd, cwd=cwd, stdout=stdout, stderr=stderr, timeout=timeout)


def compile_to(compiler, src, out, flags=(), timeout=60):
    out.unlink(missing_ok=True)
    with out.open("wb") as fh:
        res = run([str(compiler), *flags, str(src)], stdout=fh, stderr=subprocess.PIPE, timeout=timeout)
    return res


def dewlink_bin():
    return ROOT / "build" / "dewlink"


def dew_bin():
    return ROOT / "build" / "dew"


def check_invalid_overrides(compiler, td):
    src = td / "trivial.dew"
    src.write_text("pub fn main() -> U32 { 0 }\n", encoding="utf-8")
    out = td / "trivial.o"

    bad_cases = (
        ("--max-specializations=0", "invalid max_specializations"),
        ("--max-specializations=-1", "invalid max_specializations"),
        ("--max-specializations=+4", "invalid max_specializations"),
        ("--max-specializations=abc", "invalid max_specializations"),
        ("--max-specializations=", "invalid max_specializations"),
        ("--max-specializations=65537", "invalid max_specializations"),
        ("--max-specializations=99999999999", "invalid max_specializations"),
        ("--max-scratch-slots=0", "invalid max_scratch_slots"),
        ("--max-scratch-slots=-4", "invalid max_scratch_slots"),
        ("--max-scratch-slots=abc", "invalid max_scratch_slots"),
        ("--max-scratch-slots=", "invalid max_scratch_slots"),
        ("--max-scratch-slots=4097", "invalid max_scratch_slots"),
        ("--max-recursion-depth=0", "invalid max_recursion_depth"),
        ("--max-recursion-depth=-8", "invalid max_recursion_depth"),
        ("--max-recursion-depth=xyz", "invalid max_recursion_depth"),
        ("--max-recursion-depth=", "invalid max_recursion_depth"),
        ("--max-recursion-depth=65537", "invalid max_recursion_depth"),
        ("--profile=bogus", "unknown profile"),
        ("--profile=", "unknown profile"),
    )
    for flag, expected_msg in bad_cases:
        res = compile_to(compiler, src, out, (flag,))
        err = res.stderr.decode("utf-8", errors="replace")
        assert res.returncode == 2, (flag, res.returncode, err)
        assert expected_msg in err, (flag, err)
        assert not out.exists() or out.stat().st_size == 0, flag

    # Duplicate cap flags fail with exit 2
    for dup in (
        ("--max-specializations=16", "--max-specializations=16"),
        ("--max-scratch-slots=64", "--max-scratch-slots=128"),
        ("--max-recursion-depth=32", "--max-recursion-depth=32"),
    ):
        res = compile_to(compiler, src, out, dup)
        assert res.returncode == 2, (dup, res.returncode, res.stderr.decode())
        assert not out.exists() or out.stat().st_size == 0, dup
    print("PASS: invalid cap/profile override diagnostics")


def gen_specialization_source(count):
    lines = ["fn id<t>(x: t) -> U32 { 1u32 }"]
    for i in range(count):
        lines.append(f"enum T{i} {{ V(U32) }}")
    lines.append("pub fn main() -> U32 {")
    lines.append("    var sum = 0u32;")
    for i in range(count):
        lines.append(f"    sum = sum + id::<T{i}>(T{i}::V({i}u32));")
    lines.append("    sum")
    lines.append("}")
    return "\n".join(lines) + "\n"


def check_max_specializations(compiler, td):
    src4 = td / "spec4.dew"
    src5 = td / "spec5.dew"
    src270 = td / "spec270.dew"
    src4.write_text(gen_specialization_source(4), encoding="utf-8")
    src5.write_text(gen_specialization_source(5), encoding="utf-8")
    src270.write_text(gen_specialization_source(270), encoding="utf-8")

    out = td / "spec.wasm"
    # Lowered to 4: 4 passes, 5 fails with exact limit diagnostic
    r4 = compile_to(compiler, src4, out, ("--target=wasm32-unknown", "--max-specializations=4"))
    assert r4.returncode == 0, r4.stderr.decode()
    h4 = Host(out)
    assert h4.instance.exports(h4.store)["main"](h4.store) == 4

    r5 = compile_to(compiler, src5, out, ("--target=wasm32-unknown", "--max-specializations=4"))
    err5 = r5.stderr.decode("utf-8", errors="replace")
    assert r5.returncode == 1, (r5.returncode, err5)
    assert "generic routine specializations limit (4) reached" in err5, err5

    # Default 256 rejects 270
    r270_def = compile_to(compiler, src270, out, ("--target=wasm32-unknown",))
    err270 = r270_def.stderr.decode("utf-8", errors="replace")
    assert r270_def.returncode == 1, (r270_def.returncode, err270)
    assert "generic routine specializations limit (256) reached" in err270, err270

    # Raised to 300 compiles and runs cleanly on Wasm and native x86-64
    r270_hi = compile_to(compiler, src270, out, ("--target=wasm32-unknown", "--max-specializations=300"))
    assert r270_hi.returncode == 0, r270_hi.stderr.decode()
    h270 = Host(out)
    assert h270.instance.exports(h270.store)["main"](h270.store) == 270

    # Raised via --profile=large (1024 specializations) on native x86-64
    exe270 = td / "spec270_native"
    r_build = run([str(dew_bin()), "build", "--compiler", str(compiler), "--profile=large",
                   "-o", str(exe270), str(src270)], timeout=60)
    assert r_build.returncode == 0, r_build.stderr.decode()
    r_run = run([str(exe270)], timeout=30)
    assert r_run.returncode == (270 & 255), r_run.returncode
    print("PASS: max_specializations lower (4) & raise (270 via --max-specializations=300 and --profile=large)")


def check_default_byte_identical(compiler, td):
    src = td / "default_check.dew"
    src.write_text(
        "recursive fn count(n: U32) -> U32 { if n == 0u32 { 0u32 } else { 1u32 + count(n - 1u32) } }\n"
        "pub fn main() -> U32 { let a: Array<U32> = [1u32, 2u32]; count(10u32) + a.length }\n",
        encoding="utf-8",
    )
    o_def = td / "def.o"
    o_exp = td / "exp256.o"
    o_prof = td / "prof_checked.o"
    assert compile_to(compiler, src, o_def, ("--target=x86_64",)).returncode == 0
    assert compile_to(compiler, src, o_exp, ("--target=x86_64", "--max-specializations=256",
                                             "--max-scratch-slots=256", "--max-recursion-depth=256")).returncode == 0
    assert compile_to(compiler, src, o_prof, ("--target=x86_64", "--profile=checked")).returncode == 0
    b_def = o_def.read_bytes()
    assert b_def == o_exp.read_bytes(), "explicit 256 differed from default ELF"
    assert b_def == o_prof.read_bytes(), "--profile=checked differed from default ELF"
    assert b".dew.caps" not in b_def, "default ELF unexpectedly emitted .dew.caps"

    w_def = td / "def.wasm"
    w_exp = td / "exp256.wasm"
    assert compile_to(compiler, src, w_def, ("--target=wasm32-wasi",)).returncode == 0
    assert compile_to(compiler, src, w_exp, ("--target=wasm32-wasi", "--max-scratch-slots=256",
                                             "--max-recursion-depth=256")).returncode == 0
    assert w_def.read_bytes() == w_exp.read_bytes(), "explicit 256 differed from default Wasm"
    assert b"dew.caps" not in w_def.read_bytes(), "default Wasm unexpectedly emitted dew.caps"
    print("PASS: default 256 byte-identical with zero .dew.caps/dew.caps overhead")


def make_recur_source(depth):
    return (
        "recursive fn sink(n: U32) -> U32 {\n"
        "    if n <= 1u32 { 1u32 } else { 1u32 + sink(n - 1u32) }\n"
        "}\n"
        f"pub fn main() -> U32 {{ let v = sink({depth}u32); if v == {depth}u32 {{ 0u32 }} else {{ 1u32 }} }}\n"
    )


def check_max_recursion_depth(compiler, td):
    # 1. Native x86-64: lowered (8), compact (64), raised (300), and >4095 (5000)
    for label, flags, ok_depth, trap_depth in (
        ("x86_low8", ("--max-recursion-depth=8",), 8, 9),
        ("x86_compact", ("--profile=compact",), 64, 65),
        ("x86_high300", ("--max-recursion-depth=300",), 300, 301),
        ("x86_high5000", ("--max-recursion-depth=5000",), 4500, 5001),
    ):
        for depth, should_trap in ((ok_depth, False), (trap_depth, True)):
            src = td / f"rec_{label}_{depth}.dew"
            exe = td / f"rec_{label}_{depth}"
            src.write_text(make_recur_source(depth), encoding="utf-8")
            rb = run([str(dew_bin()), "build", "--compiler", str(compiler), *flags,
                      "-o", str(exe), str(src)], timeout=60)
            assert rb.returncode == 0, (label, depth, rb.stderr.decode())
            rr = run([str(exe)], timeout=30)
            if should_trap:
                assert rr.returncode == 70, (label, depth, rr.returncode, rr.stderr.decode())
                assert b"recursion limit exhausted" in rr.stderr, (label, rr.stderr)
            else:
                assert rr.returncode == 0, (label, depth, rr.returncode, rr.stderr.decode())

    # 2. Cross-arch native (AArch64 & RV64 under QEMU if available): exercises 12-bit imm AND >4095/2047 imm paths!
    for arch, qemu_names in (("aarch64", ("qemu-aarch64", "qemu-aarch64-static")),
                             ("riscv64", ("qemu-riscv64", "qemu-riscv64-static"))):
        qemu = next((shutil.which(q) for q in qemu_names if shutil.which(q)), None)
        if not qemu:
            continue
        for label, flags, ok_depth, trap_depth in (
            (f"{arch}_low8", ("--max-recursion-depth=8",), 8, 9),
            (f"{arch}_high5000", ("--max-recursion-depth=5000",), 2500, 5001),
        ):
            for depth, should_trap in ((ok_depth, False), (trap_depth, True)):
                src = td / f"rec_{label}_{depth}.dew"
                exe = td / f"rec_{label}_{depth}"
                src.write_text(make_recur_source(depth), encoding="utf-8")
                rb = run([str(dew_bin()), "build", "--compiler", str(compiler),
                          "--target", arch, "--os", "linux", *flags, "-o", str(exe), str(src)], timeout=90)
                assert rb.returncode == 0, (label, depth, rb.stderr.decode())
                rr = run([qemu, str(exe)], timeout=30)
                if should_trap:
                    assert rr.returncode == 70, (label, depth, rr.returncode, rr.stderr.decode())
                    assert b"recursion limit exhausted" in rr.stderr, (label, rr.stderr)
                else:
                    assert rr.returncode == 0, (label, depth, rr.returncode, rr.stderr.decode())

    # 3. Wasm32-WASI (via dewlink AND scripts/link_wasm.py) + bare wasm32-unknown (via wasm_host.py)
    wt = shutil.which("wasmtime")
    for label, flags, ok_depth, trap_depth in (
        ("wasm_low8", ("--max-recursion-depth=8",), 8, 9),
        ("wasm_high300", ("--max-recursion-depth=300",), 300, 301),
    ):
        for depth, should_trap in ((ok_depth, False), (trap_depth, True)):
            src = td / f"rec_{label}_{depth}.dew"
            src.write_text(make_recur_source(depth), encoding="utf-8")
            # Bare wasm32-unknown via Host
            raw_unk = td / f"rec_{label}_{depth}_unk.wasm"
            assert compile_to(compiler, src, raw_unk, ("--target=wasm32-unknown", *flags)).returncode == 0
            h = Host(raw_unk)
            if should_trap:
                try:
                    h.run()
                    raise AssertionError(f"expected trap for {label} depth={depth}")
                except wasmtime.Trap as exc:
                    assert "recursion limit exhausted" in str(exc), str(exc)
            else:
                h.run()
                assert h.exit_code == 0

            # Linked WASI via dew build (dewlink)
            if wt:
                wasi_out = td / f"rec_{label}_{depth}_wasi.wasm"
                rb = run([str(dew_bin()), "build", "--compiler", str(compiler),
                          "--target", "wasm32-wasi", *flags, "-o", str(wasi_out), str(src)], timeout=60)
                assert rb.returncode == 0, (label, depth, rb.stderr.decode())
                rr = run([wt, "-O", "memory-reservation=67108864", "-O", "memory-guard-size=0", str(wasi_out)], timeout=30)
                if should_trap:
                    assert rr.returncode == 70, (label, depth, rr.returncode, rr.stderr.decode())
                    assert b"recursion limit exhausted" in rr.stderr, (label, rr.stderr)
                else:
                    assert rr.returncode == 0, (label, depth, rr.returncode, rr.stderr.decode())

                # Also verify scripts/link_wasm.py auto-adopts dew.caps!
                raw_wasi = td / f"rec_{label}_{depth}_raw.wasm"
                py_wasi = td / f"rec_{label}_{depth}_py.wasm"
                assert compile_to(compiler, src, raw_wasi, ("--target=wasm32-wasi", *flags)).returncode == 0
                rpl = run([sys.executable, str(ROOT / "scripts/link_wasm.py"),
                           "--runtime-dew", str(compiler), str(raw_wasi), str(py_wasi)], timeout=60)
                assert rpl.returncode == 0, rpl.stderr.decode()
                rr2 = run([wt, "-O", "memory-reservation=67108864", "-O", "memory-guard-size=0", str(py_wasi)], timeout=30)
                if should_trap:
                    assert rr2.returncode == 70, (label, depth, rr2.returncode, rr2.stderr.decode())
                else:
                    assert rr2.returncode == 0, (label, depth, rr2.returncode, rr2.stderr.decode())

    print("PASS: max_recursion_depth lowered & raised across native (x86-64/AArch64/RV64) and Wasm/WASI")


def make_scratch_source(count, *, use_borrows=True):
    # Allocate `count` simultaneous live scratch slots via recursion so each frame holds one live Array<U32>
    # (and optionally borrows it via &Array<U32> to exercise handle/generation packing >256!).
    return f"""
fn touch(r: &Array<U32>, v: U32) -> U32 {{
    r.push(v);
    r[0u32] + r[r.length - 1u32]
}}

recursive fn alloc_live(rem: U32, acc: U32) -> U32 {{
    if rem == 0u32 {{ return acc; }}
    let a: Array<U32> = [rem];
    let b: Array<U8> = [u8_from_u32_trunc(rem & 255u32)];
    let got = {"touch(&a, rem + 1u32)" if use_borrows else "a[0u32]"} + u32_from_u8(b[0u32]);
    if rem == 1u32 {{ return acc + got; }}
    alloc_live(rem - 1u32, acc + got)
}}

pub fn main() -> U32 {{
    // Each call allocates 2 scratch slots (a + b), so rem = {count // 2} allocates {count} slots.
    let res = alloc_live({count // 2}u32, 0u32);
    if res != 0u32 {{ 0u32 }} else {{ 1u32 }}
}}
"""


def make_scratch_exact_source(count):
    # Each recursive frame holds 2 live arrays when rem >= 2 (1 when rem == 1),
    # keeping recursion depth at ceil(count / 2) so compact (64/64) hits scratch cap first.
    return f"""
fn touch(r: &Array<U32>, v: U32) -> U32 {{
    r.push(v);
    r[r.length - 1u32]
}}

recursive fn alloc_exact(rem: U32, acc: U32) -> U32 {{
    if rem == 0u32 {{ return acc; }}
    let a: Array<U32> = [rem];
    let v1 = touch(&a, rem + 7u32);
    if rem == 1u32 {{ return acc + v1; }}
    let b: Array<U32> = [rem + 1u32];
    let v2 = touch(&b, rem + 9u32);
    if rem == 2u32 {{ return acc + v1 + v2; }}
    alloc_exact(rem - 2u32, acc + v1 + v2)
}}

pub fn main() -> U32 {{
    let res = alloc_exact({count}u32, 0u32);
    if res != 0u32 {{ 0u32 }} else {{ 1u32 }}
}}
"""


def read_elf_checked_state_span(binary):
    res = run(["readelf", "-sW", str(binary)], timeout=30)
    assert res.returncode == 0, res.stderr.decode()
    addrs = {}
    for line in res.stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[-1] in ("dd_checked_state", "dd_checked_stats_buffer"):
            addrs[parts[-1]] = int(parts[1], 16)
    if "dd_checked_state" in addrs and "dd_checked_stats_buffer" in addrs:
        return addrs["dd_checked_stats_buffer"] - addrs["dd_checked_state"]
    return None


def check_max_scratch_slots(compiler, td):
    wt = shutil.which("wasmtime")
    # Test lowered (16), odd lowered (17), compact (64), raised >256 (300 -> 12-bit handle!), and large (1024)
    cases = (
        ("low16", ("--max-scratch-slots=16", "--max-recursion-depth=64"), 16, 16, 17),
        ("odd17", ("--max-scratch-slots=17", "--max-recursion-depth=64"), 17, 17, 18),
        ("compact64", ("--profile=compact",), 64, 64, 65),
        ("high300", ("--max-scratch-slots=300", "--max-recursion-depth=400"), 300, 300, 301),
    )
    for label, flags, cap_slots, ok_slots, trap_slots in cases:
        for count, should_trap in ((ok_slots, False), (trap_slots, True)):
            src = td / f"scr_{label}_{count}.dew"
            exe = td / f"scr_{label}_{count}"
            src.write_text(make_scratch_exact_source(count), encoding="utf-8")

            # Native x86-64 via dew build
            rb = run([str(dew_bin()), "build", "--compiler", str(compiler), *flags,
                      "-o", str(exe), str(src)], timeout=60)
            assert rb.returncode == 0, (label, count, rb.stderr.decode())
            # Verify dd_checked_state BSS backing storage matches exact formula!
            sym_span = read_elf_checked_state_span(exe)
            if sym_span is not None:
                expected_bss = (checked_state_bytes(cap_slots) + 320 + 63) & ~63
                assert sym_span == expected_bss, (label, sym_span, expected_bss)
            rr = run([str(exe)], timeout=30)
            if should_trap:
                assert rr.returncode == 70, (label, count, rr.returncode, rr.stderr.decode())
                assert b"scratch capacity exhausted" in rr.stderr, (label, rr.stderr)
            else:
                assert rr.returncode == 0, (label, count, rr.returncode, rr.stderr.decode())

            # Bare wasm32-unknown via Host
            raw_unk = td / f"scr_{label}_{count}_unk.wasm"
            assert compile_to(compiler, src, raw_unk, ("--target=wasm32-unknown", *flags)).returncode == 0
            h = Host(raw_unk)
            if should_trap:
                try:
                    h.run()
                    raise AssertionError(f"expected scratch trap for {label} count={count}")
                except wasmtime.Trap as exc:
                    assert "scratch capacity exhausted" in str(exc), str(exc)
            else:
                h.run()
                assert h.exit_code == 0

            # Linked WASI via dew build (dewlink)
            if wt:
                wasi_out = td / f"scr_{label}_{count}_wasi.wasm"
                rbw = run([str(dew_bin()), "build", "--compiler", str(compiler),
                           "--target", "wasm32-wasi", *flags, "-o", str(wasi_out), str(src)], timeout=60)
                assert rbw.returncode == 0, (label, count, rbw.stderr.decode())
                rrw = run([wt, "-O", "memory-reservation=67108864", "-O", "memory-guard-size=0", str(wasi_out)], timeout=30)
                if should_trap:
                    assert rrw.returncode == 70, (label, count, rrw.returncode, rrw.stderr.decode())
                    assert b"scratch capacity exhausted" in rrw.stderr, (label, rrw.stderr)
                else:
                    assert rrw.returncode == 0, (label, count, rrw.returncode, rrw.stderr.decode())

    # Scoped tasks with raised max_scratch_slots=300 (exercises tasks.dew checked_task_alloc_bytes & spare list!)
    task_src = td / "task_scratch300.dew"
    task_exe = td / "task_scratch300"
    task_src.write_text(
        """
fn touch(r: &Array<U32>, v: U32) -> U32 { r.push(v); r[r.length - 1u32] }
recursive fn alloc_one(rem: U32, acc: U32) -> U32 {
    if rem == 0u32 { return acc; }
    let a: Array<U32> = [rem];
    let v = touch(&a, rem + 3u32);
    if rem == 1u32 { return acc + v; }
    alloc_one(rem - 1u32, acc + v)
}
fn worker(n: U32) -> U32 { alloc_one(n, 0u32) }
pub fn main() -> U32 {
    let t1 = spawn worker(280u32);
    let t2 = spawn worker(280u32);
    let r1 = join t1;
    let r2 = join t2;
    if r1 == r2 && r1 != 0u32 { 0u32 } else { 1u32 }
}
""",
        encoding="utf-8",
    )
    rbt = run([str(dew_bin()), "build", "--compiler", str(compiler),
               "--max-scratch-slots=300", "--max-recursion-depth=400",
               "-o", str(task_exe), str(task_src)], timeout=60)
    assert rbt.returncode == 0, rbt.stderr.decode()
    rrt = run([str(task_exe)], timeout=30)
    assert rrt.returncode == 0, (rrt.returncode, rrt.stderr.decode())

    # Regression: under --profile=large (1024), checked_task_alloc_bytes() == 524288 (512 KiB slab class).
    # Grow & drop a non-zero 512 KiB Array<U32> slab on owner thread before spawn/join (incl. DEW_WORKERS=0).
    dirty_src = td / "task_large_dirty_slab.dew"
    dirty_exe = td / "task_large_dirty_slab"
    dirty_src.write_text(
        """
fn dirty_512k() -> U32 {
    let a: Array<U32> = [];
    var i = 0u32;
    while i < 100000u32 {
        a.push(305419896u32 ^ i);
        i = i + 1u32;
    }
    a[99999u32]
}
fn worker(n: U32) -> U32 {
    let local_arr: Array<U32> = [n, n + 1u32, n + 2u32];
    local_arr[0u32] + local_arr[1u32] + local_arr[2u32]
}
pub fn main() -> U32 {
    let junk = dirty_512k();
    let t1 = spawn worker(10u32);
    let t2 = spawn worker(20u32);
    let r1 = join t1;
    let r2 = join t2;
    if junk != 0u32 && r1 == 33u32 && r2 == 63u32 { 0u32 } else { 1u32 }
}
""",
        encoding="utf-8",
    )
    rbd = run([str(dew_bin()), "build", "--compiler", str(compiler),
               "--profile=large", "-o", str(dirty_exe), str(dirty_src)], timeout=60)
    assert rbd.returncode == 0, rbd.stderr.decode()
    rrd1 = run([str(dirty_exe)], timeout=30)
    assert rrd1.returncode == 0, (rrd1.returncode, rrd1.stderr.decode())
    env0 = dict(os.environ, DEW_WORKERS="0")
    rrd0 = subprocess.run([str(dirty_exe)], cwd=ROOT, capture_output=True, timeout=30, env=env0)
    assert rrd0.returncode == 0, (rrd0.returncode, rrd0.stderr.decode())
    print("PASS: max_scratch_slots lowered (16/17/64) & raised (300 + large 512K dirty-slab tasks + 12-bit handles) on native & Wasm")


def check_linker_sync_and_mismatch(compiler, td):
    src = td / "sync_rec.dew"
    src.write_text(make_recur_source(10), encoding="utf-8")
    obj = td / "sync_rec.o"
    exe = td / "sync_rec"

    # Compile with --max-recursion-depth=8, link WITHOUT repeating -D flag -> dewlink adopts .dew.caps!
    assert compile_to(compiler, src, obj, ("--target=x86_64", "--max-recursion-depth=8")).returncode == 0
    rl = run([str(dewlink_bin()), "--compiler", str(compiler), str(obj), "-o", str(exe)], timeout=60)
    assert rl.returncode == 0, rl.stderr.decode()
    rr = run([str(exe)], timeout=30)
    assert rr.returncode == 70 and b"recursion limit exhausted" in rr.stderr, (rr.returncode, rr.stderr)

    # Mismatch between object .dew.caps (8) and explicit dewlink flag (16) -> MUST FAIL at link time!
    exe_bad = td / "sync_rec_bad"
    rl_bad = run([str(dewlink_bin()), "--compiler", str(compiler), "--max-recursion-depth=16",
                  str(obj), "-o", str(exe_bad)], timeout=60)
    assert rl_bad.returncode == 2, (rl_bad.returncode, rl_bad.stderr.decode())
    assert b"mismatch" in rl_bad.stderr, rl_bad.stderr

    # Same mismatch rejection on Wasm (dewlink AND scripts/link_wasm.py)
    wobj = td / "sync_rec.wasm"
    wout = td / "sync_rec_linked.wasm"
    assert compile_to(compiler, src, wobj, ("--target=wasm32-wasi", "--max-scratch-slots=32")).returncode == 0
    rw_bad = run([str(dewlink_bin()), "--compiler", str(compiler), "--target", "wasm32-wasi",
                  "--max-scratch-slots=64", str(wobj), "-o", str(wout)], timeout=60)
    assert rw_bad.returncode == 2 and b"mismatch" in rw_bad.stderr, (rw_bad.returncode, rw_bad.stderr)

    rpy_bad = run([sys.executable, str(ROOT / "scripts/link_wasm.py"),
                   "--runtime-dew", str(compiler), "--max-scratch-slots=64",
                   str(wobj), str(wout)], timeout=60)
    assert rpy_bad.returncode != 0 and b"mismatch" in rpy_bad.stderr, (rpy_bad.returncode, rpy_bad.stderr)

    # Default-256 primary object (no .dew.caps / dew.caps) MUST reject conflicting linker -D flags,
    # while accepting matching --profile=checked / --max-recursion-depth=256.
    def_obj = td / "sync_def.o"
    def_exe = td / "sync_def"
    assert compile_to(compiler, src, def_obj, ("--target=x86_64",)).returncode == 0
    rdef_bad = run([str(dewlink_bin()), "--compiler", str(compiler), "--max-recursion-depth=64",
                    str(def_obj), "-o", str(def_exe)], timeout=60)
    assert rdef_bad.returncode == 2 and b"mismatch" in rdef_bad.stderr, (rdef_bad.returncode, rdef_bad.stderr)
    rdef_ok = run([str(dewlink_bin()), "--compiler", str(compiler), "--profile=checked",
                   str(def_obj), "-o", str(def_exe)], timeout=60)
    assert rdef_ok.returncode == 0, (rdef_ok.returncode, rdef_ok.stderr.decode())

    def_wobj = td / "sync_def.wasm"
    def_wout = td / "sync_def_linked.wasm"
    assert compile_to(compiler, src, def_wobj, ("--target=wasm32-wasi",)).returncode == 0
    rwdef_bad = run([str(dewlink_bin()), "--compiler", str(compiler), "--target", "wasm32-wasi",
                     "--profile=compact", str(def_wobj), "-o", str(def_wout)], timeout=60)
    assert rwdef_bad.returncode == 2 and b"mismatch" in rwdef_bad.stderr, (rwdef_bad.returncode, rwdef_bad.stderr)
    print("PASS: .dew.caps / dew.caps auto-adoption & strict mismatch rejection")


def check_per_hart_freestanding_caps(compiler, td, *, require_tools=False):
    clang = shutil.which("clang") or shutil.which("gcc")
    lld = shutil.which("ld.lld") or shutil.which("lld")
    if not clang or not lld:
        if require_tools:
            missing = []
            if not clang:
                missing.append("clang/gcc")
            if not lld:
                missing.append("ld.lld/lld")
            raise AssertionError(
                f"per-hart freestanding cap execution requires {' and '.join(missing)} "
                f"(--require-tools was passed)"
            )
        print("SKIP: per-hart freestanding cap execution (clang/lld unavailable)")
        return
    lld_cmd = [lld, "-flavor", "gnu"] if Path(lld).name == "lld" else [lld]
    per_hart_mod = ROOT / "runtime/foundation/per_hart_scratch.dew"

    # Stub that installs %gs:0 TLS area on Linux x86-64 via arch_prctl(ARCH_SET_GS) and runs run_probe()
    stub_s = td / "hart_stub.S"
    stub_s.write_text(
        """
.section .bss
.balign 64
gs_slot: .zero 64
.section .text
.globl _start
_start:
    mov $158, %eax          # SYS_arch_prctl
    mov $0x1001, %edi       # ARCH_SET_GS
    lea gs_slot(%rip), %rsi
    syscall
    call run_probe
    mov %eax, %edi
    mov $231, %eax          # SYS_exit_group
    syscall
""",
        encoding="utf-8",
    )
    stub_o = td / "hart_stub.o"
    assert run([clang, "-target", "x86_64-linux-gnu", "-c", str(stub_s), "-o", str(stub_o)]).returncode == 0

    def build_and_run_hart(name, flags, body, buf_bytes):
        psrc = td / f"{name}.dew"
        pobj = td / f"{name}.o"
        pexe = td / name
        psrc.write_text(
            f"#align(64)\n"
            f"static mut HART_BUF: [U8; {buf_bytes}] = zeroed\n"
            f"export fn run_probe() -> U32 {{\n{body}\n}}\n",
            encoding="utf-8",
        )
        rc = run([str(compiler), "--target=x86_64", "--os=none", "--profile=kernel",
                  "--per-hart=gs", *flags, str(per_hart_mod), str(psrc)],
                 stdout=open(pobj, "wb"), stderr=subprocess.PIPE, timeout=60)
        assert rc.returncode == 0, (name, rc.stderr.decode())
        rl = run([*lld_cmd, "-static", "-o", str(pexe), str(stub_o), str(pobj)], timeout=30)
        assert rl.returncode == 0, (name, rl.stderr.decode())
        return run([str(pexe)], timeout=15)

    # 1. Lowered recursion depth = 8: 8 enters ok, 9th traps with SIGILL (ud2 -> negative signal)
    r_ok = build_and_run_hart(
        "hart_rec8_ok", ("--max-recursion-depth=8",),
        "let h = u64_from_usize(addr_of_mut(HART_BUF));\n"
        "if !ddf_hart_context_init(h, 4096u64, 1u64) { return 1u32; }\n"
        "let _ = ddf_hart_context_bind(h);\n"
        "if ddf_hart_recur_limit() != 8u32 { return 2u32; }\n"
        "var i = 0u32; while i < 8u32 { if ddf_hart_recur_enter() != i + 1u32 { return 3u32; }; i = i + 1u32; }\n"
        "while i > 0u32 { let _ = ddf_hart_recur_leave(); i = i - 1u32; }\n"
        "if !ddf_hart_check_balanced() { return 4u32; }\n"
        "0u32", 4096,
    )
    assert r_ok.returncode == 0, r_ok.returncode

    r_trap = build_and_run_hart(
        "hart_rec8_trap", ("--max-recursion-depth=8",),
        "let h = u64_from_usize(addr_of_mut(HART_BUF));\n"
        "let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h);\n"
        "var i = 0u32; while i < 9u32 { let _ = ddf_hart_recur_enter(); i = i + 1u32; }\n"
        "0u32", 4096,
    )
    assert r_trap.returncode < 0, f"expected hardware trap signal, got {r_trap.returncode}"

    # 2. Raised recursion depth = 300: 300 enters ok, 301st traps
    r300_ok = build_and_run_hart(
        "hart_rec300_ok", ("--max-recursion-depth=300",),
        "let h = u64_from_usize(addr_of_mut(HART_BUF));\n"
        "let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h);\n"
        "if ddf_hart_recur_limit() != 300u32 { return 2u32; }\n"
        "var i = 0u32; while i < 300u32 { let _ = ddf_hart_recur_enter(); i = i + 1u32; }\n"
        "while i > 0u32 { let _ = ddf_hart_recur_leave(); i = i - 1u32; }\n"
        "0u32", 4096,
    )
    assert r300_ok.returncode == 0, r300_ok.returncode

    r300_trap = build_and_run_hart(
        "hart_rec300_trap", ("--max-recursion-depth=300",),
        "let h = u64_from_usize(addr_of_mut(HART_BUF));\n"
        "let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h);\n"
        "var i = 0u32; while i < 301u32 { let _ = ddf_hart_recur_enter(); i = i + 1u32; }\n"
        "0u32", 4096,
    )
    assert r300_trap.returncode < 0, r300_trap.returncode

    # 3. Lowered max_scratch_slots = 16 (compact 4096B -> capped at 16!)
    r_s16_ok = build_and_run_hart(
        "hart_s16_ok", ("--max-scratch-slots=16",),
        "let h = u64_from_usize(addr_of_mut(HART_BUF));\n"
        "if !ddf_hart_context_init(h, 4096u64, 1u64) { return 1u32; }\n"
        "let _ = ddf_hart_context_bind(h);\n"
        "if ddf_hart_slot_limit() != 16u32 { return 2u32; }\n"
        "var i = 0u32; while i < 16u32 { let s = ddf_hart_scratch_alloc(); let _ = ddf_hart_scratch_push32(s, i); i = i + 1u32; }\n"
        "let _ = ddf_hart_restore(0u32);\n"
        "0u32", 4096,
    )
    assert r_s16_ok.returncode == 0, r_s16_ok.returncode

    r_s16_trap = build_and_run_hart(
        "hart_s16_trap", ("--max-scratch-slots=16",),
        "let h = u64_from_usize(addr_of_mut(HART_BUF));\n"
        "let _ = ddf_hart_context_init(h, 4096u64, 1u64); let _ = ddf_hart_context_bind(h);\n"
        "var i = 0u32; while i < 17u32 { let _ = ddf_hart_scratch_alloc(); i = i + 1u32; }\n"
        "0u32", 4096,
    )
    assert r_s16_trap.returncode < 0, r_s16_trap.returncode

    # 4. Raised max_scratch_slots = 300 (full tier: 512 + 300*32 + 8192 = 18304, + 64*1024 + 236*128 = 114048 bytes!)
    full300 = 114048
    r_s300_ok = build_and_run_hart(
        "hart_s300_ok", ("--max-scratch-slots=300",),
        f"let h = u64_from_usize(addr_of_mut(HART_BUF));\n"
        f"if ddf_hart_full_context_bytes() != {full300}u64 {{ return 1u32; }}\n"
        f"if !ddf_hart_context_init(h, {full300}u64, 2u64) {{ return 2u32; }}\n"
        f"let _ = ddf_hart_context_bind(h);\n"
        f"if ddf_hart_slot_limit() != 300u32 {{ return 3u32; }}\n"
        f"var i = 0u32; while i < 300u32 {{ let s = ddf_hart_scratch_alloc(); let _ = ddf_hart_scratch_push32(s, i + 10u32); i = i + 1u32; }}\n"
        f"if ddf_hart_scratch_get32(299u32, 0u32) != 309u32 {{ return 4u32; }}\n"
        f"let _ = ddf_hart_restore(0u32);\n"
        f"0u32", full300,
    )
    assert r_s300_ok.returncode == 0, r_s300_ok.returncode

    r_s300_trap = build_and_run_hart(
        "hart_s300_trap", ("--max-scratch-slots=300",),
        f"let h = u64_from_usize(addr_of_mut(HART_BUF));\n"
        f"let _ = ddf_hart_context_init(h, {full300}u64, 2u64); let _ = ddf_hart_context_bind(h);\n"
        f"var i = 0u32; while i < 301u32 {{ let _ = ddf_hart_scratch_alloc(); i = i + 1u32; }}\n"
        f"0u32", full300,
    )
    assert r_s300_trap.returncode < 0, r_s300_trap.returncode
    print("PASS: freestanding per_hart_scratch.dew lowered & raised recursion depth and scratch slots")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument(
        "--require-tools",
        action="store_true",
        help="fail loudly if clang/gcc or ld.lld/lld is unavailable instead of skipping per-hart freestanding checks",
    )
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    with tempfile.TemporaryDirectory(prefix="dewdrop-profile-caps-") as tmp:
        td = Path(tmp)
        check_invalid_overrides(compiler, td)
        check_default_byte_identical(compiler, td)
        check_max_specializations(compiler, td)
        check_max_recursion_depth(compiler, td)
        check_max_scratch_slots(compiler, td)
        check_linker_sync_and_mismatch(compiler, td)
        check_per_hart_freestanding_caps(compiler, td, require_tools=args.require_tools)
    print("All profile-configurable cap checks passed.")


if __name__ == "__main__":
    main()
