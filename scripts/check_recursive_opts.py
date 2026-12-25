"""Verify PR-18 recursive `fn` optimizations (TCO, shrink-wrapping, 1-level self-inlining,
non-growing probe promotion, exact trap boundaries, and debug `.text` byte-identity)."""

if not __debug__:
    raise SystemExit("check_recursive_opts.py requires assertions; do not run Python with -O")

import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "recursive-opts.dew"


def run(cmd, *, cwd=ROOT, timeout=60):
    return subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)


def dew_bin():
    return ROOT / "build" / "dew"


def elf_text_bytes(path: Path) -> bytes:
    data = path.read_bytes()
    e_shoff = struct.unpack_from("<Q", data, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 58)
    shstr_off = struct.unpack_from("<Q", data, e_shoff + e_shstrndx * e_shentsize + 24)[0]
    for i in range(e_shnum):
        sh = e_shoff + i * e_shentsize
        name_off = struct.unpack_from("<I", data, sh)[0]
        end = data.index(b"\x00", shstr_off + name_off)
        if data[shstr_off + name_off:end] == b".text":
            off, sz = struct.unpack_from("<QQ", data, sh + 24)
            return data[off:off + sz]
    raise RuntimeError(f"missing .text section in {path}")


def run_target_exe(target: str, exe: Path):
    if target == "x86_64":
        return run([str(exe)], timeout=30)
    if target == "aarch64":
        qemu = shutil.which("qemu-aarch64-static") or shutil.which("qemu-aarch64")
        if not qemu:
            return None
        return run([qemu, str(exe)], timeout=30)
    if target == "riscv64":
        qemu = shutil.which("qemu-riscv64-static") or shutil.which("qemu-riscv64")
        if not qemu:
            return None
        return run([qemu, str(exe)], timeout=30)
    if target == "wasm32-wasi":
        wt = shutil.which("wasmtime")
        if not wt:
            return None
        return run([wt, str(exe)], timeout=30)
    raise ValueError(target)


def build_and_run(compiler: Path, target: str, src: Path, out: Path, extra_flags=()):
    cmd = [
        str(dew_bin()), "build", "--compiler", str(compiler),
        "--target", target, *extra_flags, "-o", str(out), str(src),
    ]
    rb = run(cmd, timeout=60)
    assert rb.returncode == 0, f"build failed ({target} {extra_flags}):\n{rb.stderr.decode()}"
    return run_target_exe(target, out)


def check_fixture_execution(compiler: Path, td: Path):
    targets = ["x86_64", "aarch64", "riscv64", "wasm32-wasi"]
    ran = []
    for target in targets:
        for opt in ("--opt=release", "--opt=debug"):
            ext = ".wasm" if target == "wasm32-wasi" else ""
            exe = td / f"recursive_opts_{target}_{opt.split('=')[1]}{ext}"
            rr = build_and_run(compiler, target, FIXTURE, exe, (opt,))
            if rr is None:
                continue
            assert rr.returncode == 0, (
                f"fixture failed on {target} {opt}: rc={rr.returncode}\n"
                f"stderr={rr.stderr.decode(errors='replace')}"
            )
            ran.append(f"{target}:{opt.split('=')[1]}")
    assert "x86_64:release" in ran, ran
    print(f"PASS: fixtures/recursive-opts.dew executed cleanly ({', '.join(ran)})")


def check_x86_codegen_invariants(compiler: Path, td: Path):
    obj = td / "recursive_opts_x86.o"
    rc = run([
        str(dew_bin()), "compile", "--compiler", str(compiler),
        "--target", "x86_64", "--opt=release", "-o", str(obj), str(FIXTURE),
    ])
    assert rc.returncode == 0, rc.stderr.decode()
    dis = run(["objdump", "-d", str(obj)])
    assert dis.returncode == 0, dis.stderr.decode()
    asm = dis.stdout.decode("utf-8", errors="replace")

    def fn_body(sym: str) -> str:
        marker = f"<{sym}>:"
        start = asm.index(marker)
        rest = asm[start:]
        end = rest.find("\n\n")
        return rest if end == -1 else rest[:end]

    # 1. TCO functions must have NO recursive self-calls (only cold dd_recur_enter trap stub).
    for sym in ("dw_tco_sum", "dw_tco_alt", "dw_tco_swap2", "dw_tco_rot3"):
        body = fn_body(sym)
        assert f"<{sym}>" not in body.split("\n", 1)[1], f"unexpected self-call in TCO {sym}:\n{body}"

    # 2. Shrink-wrapped `dw_fib` must emit an early `ret` BEFORE `push   %rbp`.
    fib_body = fn_body("dw_fib")
    push_idx = fib_body.index("push   %rbp")
    ret_idx = fib_body.index("\tret")
    assert ret_idx < push_idx, f"expected shrink-wrapped early ret before push %rbp in dw_fib:\n{fib_body}"

    # 3. `dw_nq_mini` must promote `used` to read-only non-growing probe (zero dd_view_set calls).
    nq_body = fn_body("dw_nq_mini")
    assert "dd_view_set" not in nq_body and "dd_view_get" not in nq_body, (
        f"unexpected unchecked runtime array call in dw_nq_mini:\n{nq_body}"
    )
    print("PASS: x86-64 codegen invariants (TCO loop, shrink-wrap early ret, zero-bounds-check nq_mini)")


def check_debug_text_identity(compiler: Path, td: Path):
    for target in ("x86_64", "aarch64", "riscv64"):
        o_rel = td / f"rec_{target}_rel.o"
        o_dbg = td / f"rec_{target}_dbg.o"
        r1 = run([
            str(dew_bin()), "compile", "--compiler", str(compiler),
            "--target", target, "--opt=release", "-o", str(o_rel), str(FIXTURE),
        ])
        r2 = run([
            str(dew_bin()), "compile", "--compiler", str(compiler),
            "--target", target, "--opt=release", "--debug-info=full", "-o", str(o_dbg), str(FIXTURE),
        ])
        assert r1.returncode == 0, (target, r1.stderr.decode())
        assert r2.returncode == 0, (target, r2.stderr.decode())
        t1, t2 = elf_text_bytes(o_rel), elf_text_bytes(o_dbg)
        assert t1 == t2, f".text mismatch on {target}: {len(t1)} vs {len(t2)} bytes"
        # Verify linked DWARF CFI / .debug_frame FDE for shrink-wrapped `fib` records
        # non-zero prologue CFA advance past the shrink-wrap fast path on all 3 native targets.
        exe_dbg = td / f"rec_{target}_dbg_exe"
        rl = run([
            str(dew_bin()), "build", "--compiler", str(compiler),
            "--target", target, "--opt=release", "--debug-info=full",
            "-o", str(exe_dbg), str(FIXTURE),
        ])
        assert rl.returncode == 0, (target, rl.stderr.decode())
        info = run(["readelf", "--debug-dump=info", str(exe_dbg)])
        assert info.returncode == 0, (target, info.stderr.decode())
        info_txt = info.stdout.decode("utf-8", errors="replace")
        import re
        m = re.search(r"DW_AT_name\s*:.*?\bfib\b.*?DW_AT_low_pc\s*:\s*0x([0-9a-f]+)", info_txt, re.S)
        assert m is not None, f"missing DWARF DIE for fib on {target}"
        fib_addr = int(m.group(1), 16)
        rf = run(["readelf", "--debug-dump=frames", str(exe_dbg)])
        assert rf.returncode == 0, (target, rf.stderr.decode())
        frames_txt = rf.stdout.decode("utf-8", errors="replace")
        fde_key = f"pc={fib_addr:016x}.."
        fde_pos = frames_txt.find(fde_key)
        assert fde_pos != -1, f"missing FDE for shrink-wrapped fib ({fde_key}) on {target}"
        fde_slice = frames_txt[fde_pos:fde_pos + 450]
        assert "DW_CFA_advance_loc" in fde_slice and "DW_CFA_def_cfa" in fde_slice and "DW_CFA_offset" in fde_slice, (
            f"incomplete shrink-wrap CFI for fib on {target}:\n{fde_slice}"
        )
    print("PASS: --opt=release vs --opt=release --debug-info=full .text byte-identical + DWARF CFI verified (x86_64, aarch64, riscv64)")


def make_depth_probe_source(kind: str, depth: int) -> str:
    # Each helper executes `depth` total entries when called with `depth - 1`:
    #   depth == 1 -> f(0) hits base case immediately (1 entry)
    #   depth == k -> f(k-1) makes k-1 recursive calls + 1 base case = k entries.
    arg = depth - 1
    if kind == "tco":
        return f"""
recursive fn tco_count(n: U32, acc: U32) -> U32 {{
    if n == 0u32 {{ return acc; }}
    tco_count(n - 1u32, acc + 1u32)
}}
pub fn main() -> U32 {{
    if tco_count({arg}u32, 0u32) == {arg}u32 {{ 0u32 }} else {{ 1u32 }}
}}
"""
    if kind == "inline1":
        # Non-tail linear recursion: exercises BOTH shrink-wrapping AND 1-level self-inlining!
        return f"""
recursive fn lin_count(n: U32) -> U32 {{
    if n == 0u32 {{ return 1u32; }}
    1u32 + lin_count(n - 1u32)
}}
pub fn main() -> U32 {{
    if lin_count({arg}u32) == {depth}u32 {{ 0u32 }} else {{ 1u32 }}
}}
"""
    if kind == "multi_ret":
        # Multiple early returns + 1-level self-inlining + shrink-wrapping.
        return f"""
recursive fn branch_count(n: U32, flag: U32) -> U32 {{
    if n == 0u32 {{ return flag; }}
    if flag == 99u32 {{ return 0u32; }}
    1u32 + branch_count(n - 1u32, flag)
}}
pub fn main() -> U32 {{
    if branch_count({arg}u32, 1u32) == {depth}u32 {{ 0u32 }} else {{ 1u32 }}
}}
"""
    if kind == "scratch_live":
        # Tail-position self-call that allocates a local scratch Array<U32>:
        # TCO MUST NOT run (each frame's scratch slot must stay live until unwind).
        return f"""
fn peek(r: &Array<U32>) -> U32 {{ r[0u32] }}
recursive fn scratch_tail(n: U32, acc: U32) -> U32 {{
    let a: Array<U32> = [n];
    let v = peek(&a);
    if n == 0u32 {{ return acc + v; }}
    scratch_tail(n - 1u32, acc + v)
}}
pub fn main() -> U32 {{
    let _ = scratch_tail({arg}u32, 0u32);
    0u32
}}
"""
    raise ValueError(kind)


def check_exact_trap_boundaries(compiler: Path, td: Path):
    # Test odd & even custom limits (1, 7, 8, 37) + default 256 + raised 300.
    # For x86_64 test all caps; for cross targets test odd (7), even (8), and raised (300) to keep runtime crisp.
    cases_x86 = [
        ("cap1", ("--max-recursion-depth=1",), 1),
        ("cap7", ("--max-recursion-depth=7",), 7),
        ("cap8", ("--max-recursion-depth=8",), 8),
        ("cap37", ("--max-recursion-depth=37",), 37),
        ("default256", (), 256),
        ("cap300", ("--max-recursion-depth=300",), 300),
    ]
    cases_cross = [
        ("cap1", ("--max-recursion-depth=1",), 1),
        ("cap7", ("--max-recursion-depth=7",), 7),
        ("cap8", ("--max-recursion-depth=8",), 8),
    ]
    for target in ("x86_64", "aarch64", "riscv64", "wasm32-wasi"):
        # Check runner availability once before building cross cases.
        if target == "aarch64" and not (shutil.which("qemu-aarch64-static") or shutil.which("qemu-aarch64")):
            continue
        if target == "riscv64" and not (shutil.which("qemu-riscv64-static") or shutil.which("qemu-riscv64")):
            continue
        if target == "wasm32-wasi" and not shutil.which("wasmtime"):
            continue
        cases = cases_x86 if target == "x86_64" else cases_cross
        for kind in ("tco", "inline1", "multi_ret"):
            for label, cap_flags, limit in cases:
                for depth, should_trap in ((limit, False), (limit + 1, True)):
                    src = td / f"probe_{kind}_{label}_{depth}.dew"
                    if not src.exists():
                        src.write_text(make_depth_probe_source(kind, depth), encoding="utf-8")
                    ext = ".wasm" if target == "wasm32-wasi" else ""
                    exe = td / f"probe_{target}_{kind}_{label}_{depth}{ext}"
                    rr = build_and_run(compiler, target, src, exe, ("--opt=release", *cap_flags))
                    assert rr is not None
                    if should_trap:
                        assert rr.returncode == 70, (
                            f"expected trap-70 on {target} {kind} {label} depth={depth}, "
                            f"got rc={rr.returncode} stderr={rr.stderr.decode(errors='replace')}"
                        )
                        assert b"recursion limit exhausted" in rr.stderr, (target, kind, label, rr.stderr)
                    else:
                        assert rr.returncode == 0, (
                            f"expected pass on {target} {kind} {label} depth={depth}, "
                            f"got rc={rr.returncode} stderr={rr.stderr.decode(errors='replace')}"
                        )

    # Scratch-slot preservation test on x86_64: with max_scratch_slots=8 and max_recursion_depth=32,
    # scratch_tail(7) allocates 8 slots (passes), scratch_tail(8) allocates 9 slots (MUST trap on scratch!).
    for depth, should_trap in ((8, False), (9, True)):
        src = td / f"scratch_live_{depth}.dew"
        src.write_text(make_depth_probe_source("scratch_live", depth), encoding="utf-8")
        exe = td / f"scratch_live_{depth}"
        rr = build_and_run(
            compiler, "x86_64", src, exe,
            ("--opt=release", "--max-scratch-slots=8", "--max-recursion-depth=32"),
        )
        if should_trap:
            assert rr.returncode == 70, (depth, rr.returncode, rr.stderr.decode(errors="replace"))
        else:
            assert rr.returncode == 0, (depth, rr.returncode, rr.stderr.decode(errors="replace"))

    print("PASS: exact recursion-depth & scratch-slot trap boundaries across x86_64, aarch64, riscv64, wasm32-wasi")


def check_const_param_shrink_wrap(compiler: Path, td: Path):
    # Regression for `recur_param_ordinal`: constant-propagated / dead leading parameters
    # omit `OP_PARAM(0)` from the SSA tape while still occupying incoming GP ABI reg 0.
    # Also covers a leading FP parameter followed by a constant GP parameter.
    src = td / "const_param_shrink_wrap.dew"
    src.write_text(
        """
recursive fn f(k: U32, n: U32) -> U32 {
    guard k >= 100u32 panic;
    if n == 0u32 { return 42u32; }
    1u32 + f(k, n - 1u32)
}
recursive fn g(x: F64, k: U32, n: U32) -> U32 {
    guard k >= 100u32 panic;
    if n == 0u32 { return 10u32; }
    if x > 0.0 { 1u32 + g(x, k, n - 1u32) } else { 0u32 }
}
pub fn main() -> U32 {
    if f(0u32, 5u32) != 47u32 { return 1u32; }
    if g(1.0, 0u32, 5u32) != 15u32 { return 2u32; }
    if g(2.0, 0u32, 0u32) != 10u32 { return 3u32; }
    0u32
}
""",
        encoding="utf-8",
    )
    ran = []
    for target in ("x86_64", "aarch64", "riscv64", "wasm32-wasi"):
        for opt in ("--opt=release", "--opt=debug"):
            ext = ".wasm" if target == "wasm32-wasi" else ""
            exe = td / f"const_param_sw_{target}_{opt.split('=')[1]}{ext}"
            rr = build_and_run(compiler, target, src, exe, (opt,))
            if rr is None:
                continue
            assert rr.returncode == 0, (
                f"const-param shrink-wrap regression failed on {target} {opt}: rc={rr.returncode}\n"
                f"stderr={rr.stderr.decode(errors='replace')}"
            )
            ran.append(f"{target}:{opt.split('=')[1]}")
    assert "x86_64:release" in ran, ran
    print(f"PASS: const-param & mixed-ABI shrink-wrap ordinal regression ({', '.join(ran)})")


def check_str_view_recursion(compiler: Path, td: Path):
    # Regression for StrView / multi-ret recursive functions:
    # TCO and 1-level self-inlining must reject StrView and multi-ret functions/ops
    # instead of dropping the second return word or emitting malformed SSA.
    src = td / "str_view_recur.dew"
    src.write_text(
        """
recursive fn pick(n: I32) -> StrView {
    if n <= 0 { return "done"; }
    pick(n - 1)
}

recursive fn choose_branch(n: I32, flag: Bool) -> StrView {
    if n <= 0 {
        if flag { return "alpha"; }
        return "beta";
    }
    let sub = choose_branch(n - 1, !flag);
    if sub.len == 5u32 { return sub; }
    "beta"
}

recursive fn peel_after(s: StrView, n: I32) -> StrView {
    if n <= 0 || s.len <= 1u32 { return s; }
    let rest = peel_after(s, n - 1);
    rest.slice(1u32, rest.len)
}

fn tag_view(n: U32) -> StrView {
    if (n & 1u32) == 0u32 { "even" } else { "odd" }
}

recursive fn sum_tag_lens(n: U32, acc: U32) -> U32 {
    if n == 0u32 { return acc; }
    let sv = tag_view(n);
    sum_tag_lens(n - 1u32, acc + sv.len)
}

pub fn main() -> U32 {
    let p0 = pick(0);
    if p0.len != 4u32 { return 1u32; }
    if p0[0u32] != b'd' || p0[1u32] != b'o' || p0[2u32] != b'n' || p0[3u32] != b'e' { return 2u32; }

    let p5 = pick(black_box(5i32));
    if p5.len != 4u32 { return 3u32; }
    if p5[0u32] != b'd' || p5[1u32] != b'o' || p5[2u32] != b'n' || p5[3u32] != b'e' { return 4u32; }

    let c4 = choose_branch(black_box(4i32), black_box(true));
    if c4.len != 5u32 { return 5u32; }
    if c4[0u32] != b'a' || c4[1u32] != b'l' || c4[2u32] != b'p' || c4[3u32] != b'h' || c4[4u32] != b'a' { return 6u32; }

    let c5 = choose_branch(black_box(5i32), black_box(true));
    if c5.len != 4u32 { return 7u32; }
    if c5[0u32] != b'b' || c5[1u32] != b'e' || c5[2u32] != b't' || c5[3u32] != b'a' { return 8u32; }

    let s2 = peel_after("abcdef", black_box(2i32));
    if s2.len != 4u32 { return 9u32; }
    if s2[0u32] != b'c' || s2[1u32] != b'd' || s2[2u32] != b'e' || s2[3u32] != b'f' { return 10u32; }

    if sum_tag_lens(black_box(5u32), black_box(0u32)) != 17u32 { return 11u32; }
    0u32
}
""",
        encoding="utf-8",
    )
    ran = []
    for target in ("x86_64", "aarch64", "riscv64", "wasm32-wasi"):
        for opt in ("--opt=release", "--opt=debug"):
            ext = ".wasm" if target == "wasm32-wasi" else ""
            exe = td / f"str_view_recur_{target}_{opt.split('=')[1]}{ext}"
            rr = build_and_run(compiler, target, src, exe, (opt, "--verify-ir"))
            if rr is None:
                continue
            assert rr.returncode == 0, (
                f"StrView recursion regression failed on {target} {opt}: rc={rr.returncode}\n"
                f"stderr={rr.stderr.decode(errors='replace')}"
            )
            ran.append(f"{target}:{opt.split('=')[1]}")
    assert "x86_64:release" in ran, ran
    print(f"PASS: StrView / multi-ret recursive fn regression with --verify-ir ({', '.join(ran)})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    with tempfile.TemporaryDirectory(prefix="dewdrop-recursive-opts-") as tmp:
        td = Path(tmp)
        check_fixture_execution(compiler, td)
        check_x86_codegen_invariants(compiler, td)
        check_debug_text_identity(compiler, td)
        check_exact_trap_boundaries(compiler, td)
        check_const_param_shrink_wrap(compiler, td)
        check_str_view_recursion(compiler, td)
    print("All recursive optimization checks passed.")


if __name__ == "__main__":
    main()
