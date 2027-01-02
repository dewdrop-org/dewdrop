#!/usr/bin/env python3
"""Standalone regression checks for Issue #295 B09 (strict debug Lean builds) and B11 (unknown standard-prefix imports)."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def run_cmd(cmd: list[str], *, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=120,
    )


def expect_ok(label: str, cmd: list[str]) -> None:
    res = run_cmd(cmd)
    if res.returncode != 0:
        raise AssertionError(
            f"FAIL [{label}]: expected rc=0, got rc={res.returncode}\n"
            f"cmd: {cmd}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )


def expect_fail(label: str, cmd: list[str], must_contain: str) -> None:
    res = run_cmd(cmd)
    combined = res.stdout + "\n" + res.stderr
    if res.returncode == 0 or must_contain not in combined:
        raise AssertionError(
            f"FAIL [{label}]: expected non-zero rc with {must_contain!r}, got rc={res.returncode}\n"
            f"cmd: {cmd}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Verify Issue #295 B09 and B11 Lean regressions.")
    parser.add_argument("--compiler", default="build/dewdrop-dew")
    parser.add_argument("--dew", default="build/dew")
    args = parser.parse_args(argv)

    compiler = str((ROOT / args.compiler).resolve())
    dew = str((ROOT / args.dew).resolve())
    wasmtime = shutil.which("wasmtime")

    with tempfile.TemporaryDirectory(prefix="lean_b09_b11_") as td:
        tmp = Path(td)

        # --- B09: strict debug & release builds across trivial and stdlib Lean fixtures ---
        for fix in (
            "fixtures/lean/b09_strict_debug_trivial.lean",
            "fixtures/lean/b09_strict_debug_stdlib.lean",
        ):
            stem = Path(fix).stem
            for opt in ("debug", "release"):
                out_bin = str(tmp / f"{stem}_{opt}")
                expect_ok(
                    f"B09 dew build --opt={opt} --prove-strict {stem}",
                    [dew, "build", f"--compiler={compiler}", f"--opt={opt}", "--prove-strict", "-o", out_bin, fix],
                )
                expect_ok(f"B09 run {stem} ({opt})", [out_bin])

                out_lean = str(tmp / f"{stem}_lean_{opt}")
                expect_ok(
                    f"B09 dew lean --opt={opt} --prove-strict {stem}",
                    [dew, "lean", f"--compiler={compiler}", f"--opt={opt}", "--prove-strict", "-o", out_lean, fix],
                )
                expect_ok(f"B09 run dew lean {stem} ({opt})", [out_lean])

                expect_ok(
                    f"B09 dew prove --opt={opt} --prove-strict {stem}",
                    [dew, "prove", f"--compiler={compiler}", f"--opt={opt}", "--prove-strict", fix],
                )

                out_wasm = str(tmp / f"{stem}_{opt}.wasm")
                expect_ok(
                    f"B09 wasm32-wasi --opt={opt} --prove-strict {stem}",
                    [
                        dew, "build", f"--compiler={compiler}",
                        "--target=wasm32-wasi", f"--opt={opt}", "--prove-strict",
                        "-o", out_wasm, fix,
                    ],
                )
                if wasmtime:
                    expect_ok(f"B09 wasmtime run {stem} ({opt})", [wasmtime, out_wasm])

            out_obj = str(tmp / f"{stem}_dbg.o")
            expect_ok(
                f"B09 dew compile --opt=debug --prove-strict {stem}",
                [dew, "compile", f"--compiler={compiler}", "--opt=debug", "--prove-strict", "-o", out_obj, fix],
            )

        # --- B11 positive: valid shipped Init / Init.Prelude / Std / Std.Data.HashMap / Lean imports ---
        valid_fix = "fixtures/lean/b11_valid_std_imports.lean"
        out_valid = str(tmp / "b11_valid")
        expect_ok(
            "B11 dew lean --prove-strict valid std imports",
            [dew, "lean", f"--compiler={compiler}", "--prove-strict", "-o", out_valid, valid_fix],
        )
        expect_ok("B11 run valid std imports", [out_valid])
        expect_ok(
            "B11 dew build --opt=debug --prove-strict valid std imports",
            [dew, "build", f"--compiler={compiler}", "--opt=debug", "--prove-strict", "-o", out_valid + "_dbg", valid_fix],
        )
        expect_ok(
            "B11 direct dewdrop-dew --prove-only --prove-strict valid std imports",
            [compiler, "--prove-only", "--prove-strict", valid_fix],
        )

        # --- B11 negative: unknown imports under Init.*, Std.*, Lean.*, Std.Data.*, and unknown top-level ---
        neg_cases = [
            ("fixtures/lean/b11_neg_init_unknown.lean", "Init.DoesNotExist"),
            ("fixtures/lean/b11_neg_std_unknown.lean", "Std.NotARealModule"),
            ("fixtures/lean/b11_neg_lean_unknown.lean", "Lean.FakeThing"),
            ("fixtures/lean/b11_neg_std_data_unknown.lean", "Std.Data.NonexistentMap"),
            ("fixtures/lean/b11_neg_unknown_mod.lean", "TotallyUnknownMod"),
        ]
        for fix, mod_name in neg_cases:
            expect_fail(
                f"B11 dew lean rejects {mod_name}",
                [dew, "lean", f"--compiler={compiler}", "--check", fix],
                f"lean import not found: '{mod_name}'",
            )
            expect_fail(
                f"B11 dew lean --prove-strict rejects {mod_name}",
                [dew, "lean", f"--compiler={compiler}", "--prove-strict", "--check", fix],
                f"lean import not found: '{mod_name}'",
            )
            expect_fail(
                f"B11 dew build rejects {mod_name}",
                [dew, "build", f"--compiler={compiler}", "-o", str(tmp / "should_not_exist"), fix],
                f"lean import not found: '{mod_name}'",
            )
            expect_fail(
                f"B11 direct dewdrop-dew rejects {mod_name}",
                [compiler, "--prove-only", "--prove-strict", fix],
                f"lean import not found: '{mod_name}'",
            )

        # --- B11 review item 1 (P1): --module Lean files must undergo Lean import resolution ---
        expect_fail(
            "B11 --module rejects unknown std import under dew prove --prove-strict",
            [
                dew, "prove", f"--compiler={compiler}", "--prove-strict",
                "fixtures/lean/cp14_doppio_soundness.lean",
                "--module", "bad", "fixtures/lean/b11_neg_std_unknown.lean",
            ],
            "lean import not found: 'Std.NotARealModule'",
        )
        expect_fail(
            "B11 --module rejects unknown std import under dew build",
            [
                dew, "build", f"--compiler={compiler}", "-o", str(tmp / "mod_should_not_exist"),
                "fixtures/lean/cp14_doppio_soundness.lean",
                "--module", "bad", "fixtures/lean/b11_neg_std_unknown.lean",
            ],
            "lean import not found: 'Std.NotARealModule'",
        )
        # --module Lean file importing a dependency with a false theorem must fail proof verification
        mod_dir = tmp / "mod_dep_test"
        mod_dir.mkdir()
        (mod_dir / "BadDep.lean").write_text(
            "theorem unsound_dep : 1 = 2 := by rfl\n",
            encoding="utf-8",
        )
        (mod_dir / "UseBadDep.lean").write_text(
            "import BadDep\ndef useBadDep : UInt32 := 0\n",
            encoding="utf-8",
        )
        res_bad_dep = run_cmd([
            dew, "prove", f"--compiler={compiler}", "--prove-strict",
            "fixtures/lean/cp14_doppio_soundness.lean",
            "--module", "baddep", str(mod_dir / "UseBadDep.lean"),
        ])
        if res_bad_dep.returncode == 0:
            raise AssertionError(
                "FAIL [B11 --module transitive unsound dep]: expected non-zero rc, got 0\n"
                f"stdout:\n{res_bad_dep.stdout}\nstderr:\n{res_bad_dep.stderr}"
            )

        # --- B11 review item 2 (P2): exact feature key check (-Fdew_lake_resolved_other=1) ---
        lp_dir = tmp / "ext_lean_lib"
        lp_dir.mkdir()
        (lp_dir / "ExtHelper.lean").write_text(
            "theorem ext_helper_ok : 2 + 2 = 4 := by rfl\n",
            encoding="utf-8",
        )
        ext_main = tmp / "use_ext_helper.lean"
        ext_main.write_text(
            "import ExtHelper\ndef main : UInt32 := 0\n",
            encoding="utf-8",
        )
        expect_ok(
            "B11 -Fdew_lake_resolved_other=1 does not break --lean-path resolution",
            [
                dew, "lean", f"--compiler={compiler}", "--prove-strict", "--check",
                "-Fdew_lake_resolved_other=1",
                "--lean-path", str(lp_dir),
                str(ext_main),
            ],
        )

        # --- B11 review item 3a (P2): block comments between `import` / `all` and module name ---
        for cname, src_text in (
            ("block_comment", "import /- note -/ Std.NoSuch\ndef main : UInt32 := 0\n"),
            ("nested_comment_all", "import /- a /- b -/ c -/ all /- d -/ Std.NoSuch\ndef main : UInt32 := 0\n"),
        ):
            cf = tmp / f"b11_{cname}.lean"
            cf.write_text(src_text, encoding="utf-8")
            expect_fail(
                f"B11 dew lean rejects {cname}",
                [dew, "lean", f"--compiler={compiler}", "--check", str(cf)],
                "lean import not found: 'Std.NoSuch'",
            )
            expect_fail(
                f"B11 direct dewdrop-dew rejects {cname}",
                [compiler, "--prove-only", "--prove-strict", str(cf)],
                "lean import not found: 'Std.NoSuch'",
            )

        # --- B11 review item 3b (P2): imports past/straddling the 4 KiB buffer boundary ---
        pad_comment = "-- " + ("x" * 76) + "\n"
        pad_5k = pad_comment * 70  # > 5.5 KiB of leading comments
        f_past_4k_neg = tmp / "b11_past_4k_neg.lean"
        f_past_4k_neg.write_text(pad_5k + "import Std.NoSuch\ndef main : UInt32 := 0\n", encoding="utf-8")
        expect_fail(
            "B11 dew lean rejects import past 4 KiB",
            [dew, "lean", f"--compiler={compiler}", "--check", str(f_past_4k_neg)],
            "lean import not found: 'Std.NoSuch'",
        )
        expect_fail(
            "B11 direct dewdrop-dew rejects import past 4 KiB",
            [compiler, "--prove-only", "--prove-strict", str(f_past_4k_neg)],
            "lean import not found: 'Std.NoSuch'",
        )

        # Straddle both 4080 and 4096 boundaries right inside `import Std.NotARealModule`
        for target_off in (4074, 4088):
            pad_len = target_off - 6
            straddle_src = "/-" + ("a" * pad_len) + "-/\nimport Std.NotARealModule\ndef main : UInt32 := 0\n"
            sf = tmp / f"b11_straddle_{target_off}.lean"
            sf.write_text(straddle_src, encoding="utf-8")
            expect_fail(
                f"B11 direct dewdrop-dew rejects import straddling {target_off}",
                [compiler, "--prove-only", "--prove-strict", str(sf)],
                "lean import not found: 'Std.NotARealModule'",
            )

        # Valid import past 4 KiB of leading comments must succeed under both dew and direct dewdrop-dew
        f_past_4k_pos = tmp / "b11_past_4k_pos.lean"
        f_past_4k_pos.write_text(
            pad_5k + "import Init.Prelude\ntheorem past_4k_ok : 1 + 1 = 2 := by rfl\ndef main : UInt32 := 0\n",
            encoding="utf-8",
        )
        expect_ok(
            "B11 dew lean accepts valid import past 4 KiB",
            [dew, "lean", f"--compiler={compiler}", "--prove-strict", "--check", str(f_past_4k_pos)],
        )
        expect_ok(
            "B11 direct dewdrop-dew accepts valid import past 4 KiB",
            [compiler, "--prove-only", "--prove-strict", str(f_past_4k_pos)],
        )

        # --- B11 re-review P1 #1a: fail closed on import name buffer exhaustion (64 x 127B + trailing import) ---
        buf_dir = tmp / "imp_buf_overflow"
        buf_dir.mkdir()
        long_mod = "M" + ("a" * 126)  # 127 bytes (+ NUL = 128 bytes; 64 x 128 = 8192 bytes)
        (buf_dir / f"{long_mod}.lean").write_text("theorem ok_long : 1 = 1 := rfl\n", encoding="utf-8")
        (buf_dir / "BadDep.lean").write_text("theorem bad_dep_unsound : 1 = 2 := by rfl\n", encoding="utf-8")
        prefix_64 = f"import {long_mod}\n" * 64

        f_ovf_missing = buf_dir / "ovf_missing.lean"
        f_ovf_missing.write_text(prefix_64 + "import Std.NotARealModule\ndef main : UInt32 := 0\n", encoding="utf-8")
        expect_fail(
            "B11 direct dewdrop-dew fails closed on 8 KiB import buffer overflow (+ unknown std import)",
            [compiler, "--prove-only", "--prove-strict", str(f_ovf_missing)],
            "lean import resolution limit exceeded",
        )
        expect_fail(
            "B11 dew lean rejects unknown std import after 64x127B imports",
            [dew, "lean", f"--compiler={compiler}", "--prove-strict", "--check", str(f_ovf_missing)],
            "lean import not found: 'Std.NotARealModule'",
        )

        f_ovf_baddep = buf_dir / "ovf_baddep.lean"
        f_ovf_baddep.write_text(prefix_64 + "import BadDep\ndef main : UInt32 := 0\n", encoding="utf-8")
        expect_fail(
            "B11 direct dewdrop-dew fails closed on 8 KiB import buffer overflow (+ unsound BadDep)",
            [compiler, "--prove-only", "--prove-strict", str(f_ovf_baddep)],
            "lean import resolution limit exceeded",
        )
        res_ovf_dew = run_cmd([dew, "lean", f"--compiler={compiler}", "--prove-strict", "--check", str(f_ovf_baddep)])
        if res_ovf_dew.returncode == 0:
            raise AssertionError(
                "FAIL [B11 dew lean unsound BadDep after 64x127B imports]: expected non-zero rc, got 0\n"
                f"stdout:\n{res_ovf_dew.stdout}\nstderr:\n{res_ovf_dew.stderr}"
            )

        # --- B11 re-review P1 #1b: unterminated block comment after `import` / `import all` fails closed ---
        for ut_name, ut_src in (
            ("unterm_after_import", "import /- unterminated comment\ndef main : UInt32 := 0\n"),
            ("unterm_after_import_all", "import all /- unterminated comment\ndef main : UInt32 := 0\n"),
        ):
            uf = tmp / f"b11_{ut_name}.lean"
            uf.write_text(ut_src, encoding="utf-8")
            expect_fail(
                f"B11 direct dewdrop-dew fails closed on {ut_name}",
                [compiler, "--prove-only", "--prove-strict", str(uf)],
                "unterminated block comment after 'import'",
            )
            res_ut_dew = run_cmd([dew, "lean", f"--compiler={compiler}", "--prove-strict", "--check", str(uf)])
            if res_ut_dew.returncode == 0:
                raise AssertionError(
                    f"FAIL [B11 dew lean {ut_name}]: expected non-zero rc, got 0\n"
                    f"stdout:\n{res_ut_dew.stdout}\nstderr:\n{res_ut_dew.stderr}"
                )

        # --- B11 re-review P1 #2: --module-only Lean invocations in prove, build, run, lean ---
        mod_ok_fix = "fixtures/lean/b09_strict_debug_trivial.lean"
        expect_ok(
            "B11 --module-only dew prove --prove-strict",
            [dew, "prove", f"--compiler={compiler}", "--prove-strict", "--module", "modok", mod_ok_fix],
        )
        mod_bin = str(tmp / "mod_only_bin")
        expect_ok(
            "B11 --module-only dew build --prove-strict",
            [dew, "build", f"--compiler={compiler}", "--prove-strict", "-o", mod_bin, "--module", "modok", mod_ok_fix],
        )
        expect_ok("B11 --module-only built binary runs", [mod_bin])
        expect_ok(
            "B11 --module-only dew run --prove-strict",
            [dew, "run", f"--compiler={compiler}", "--prove-strict", "--module", "modok", mod_ok_fix],
        )
        expect_ok(
            "B11 --module-only dew lean --prove-strict --check",
            [dew, "lean", f"--compiler={compiler}", "--prove-strict", "--check", "--module", "modok", mod_ok_fix],
        )
        expect_fail(
            "B11 --module-only dew prove rejects unknown std import",
            [dew, "prove", f"--compiler={compiler}", "--prove-strict", "--module", "bad", "fixtures/lean/b11_neg_std_unknown.lean"],
            "lean import not found: 'Std.NotARealModule'",
        )
        expect_fail(
            "B11 --module-only dew build rejects unknown std import",
            [dew, "build", f"--compiler={compiler}", "-o", str(tmp / "mod_bad_bin"), "--module", "bad", "fixtures/lean/b11_neg_std_unknown.lean"],
            "lean import not found: 'Std.NotARealModule'",
        )
        expect_fail(
            "B11 --module-only dew run rejects unknown std import",
            [dew, "run", f"--compiler={compiler}", "--module", "bad", "fixtures/lean/b11_neg_std_unknown.lean"],
            "lean import not found: 'Std.NotARealModule'",
        )

        # --- B11 re-review spot 1: overlong dotted import (>4080B) exceeding scan window fails closed ---
        overlong_dir = tmp / "overlong_dotted"
        overlong_dir.mkdir()
        (overlong_dir / "BadDep.lean").write_text("theorem bad_overlong : 1 = 2 := by rfl\n", encoding="utf-8")
        f_overlong_dot = overlong_dir / "overlong_dot.lean"
        f_overlong_dot.write_text(
            "import " + ("Std." * 1020) + "NotARealModule\nimport BadDep\ndef main : UInt32 := 0\n",
            encoding="utf-8",
        )
        expect_fail(
            "B11 direct dewdrop-dew fails closed on >4080B dotted import ending window on dot",
            [compiler, "--prove-only", "--prove-strict", str(f_overlong_dot)],
            "lean import resolution limit exceeded",
        )
        f_overlong_ident = overlong_dir / "overlong_ident.lean"
        f_overlong_ident.write_text(
            "import " + ("A" * 4100) + "\nimport BadDep\ndef main : UInt32 := 0\n",
            encoding="utf-8",
        )
        expect_fail(
            "B11 direct dewdrop-dew fails closed on >4080B single-segment import",
            [compiler, "--prove-only", "--prove-strict", str(f_overlong_ident)],
            "lean import resolution limit exceeded",
        )

        # --- B11 re-review spot 2: implicit Init.Control.* import buffer exhaustion after 64x127B explicit imports ---
        f_impl_ovf = buf_dir / "impl_ctrl_ovf.lean"
        f_impl_ovf.write_text(prefix_64 + "def main : UInt32 := 0\n", encoding="utf-8")
        expect_fail(
            "B11 direct dewdrop-dew fails closed when implicit Init.Control.* overflows 8 KiB mods buffer",
            [compiler, "--prove-only", "--prove-strict", str(f_impl_ovf)],
            "lean import resolution limit exceeded",
        )

        # --- B11 re-review spot 3: companion lean_core.dew fails closed when 512 Lean nodes fill LI_MAX_NODES ---
        n512_dir = tmp / "nodes_512"
        n512_dir.mkdir()
        # 1 Root + 5 stdlib Lean (Init.Prelude + 4 Init.Control.*) + 8 groups + 498 leaves = 512 Lean nodes
        leaf_idx = 0
        group_names: list[str] = []
        for g in range(8):
            gname = f"G{g}"
            group_names.append(gname)
            g_count = 63 if g < 2 else 62  # 2*63 + 6*62 = 126 + 372 = 498 leaves
            g_lines = ["prelude"]
            for _ in range(g_count):
                lname = f"L{leaf_idx:03d}"
                (n512_dir / f"{lname}.lean").write_text(
                    f"prelude\ndef f_{lname} : UInt32 := 0\n",
                    encoding="utf-8",
                )
                g_lines.append(f"import {lname}")
                leaf_idx += 1
            g_lines.append(f"def g_{gname} : UInt32 := 0")
            (n512_dir / f"{gname}.lean").write_text("\n".join(g_lines) + "\n", encoding="utf-8")
        assert leaf_idx == 498
        root_lines = ["import Init.Prelude"] + [f"import {gn}" for gn in group_names] + ["def main : UInt32 := 0"]
        f_root_512 = n512_dir / "Root512.lean"
        f_root_512.write_text("\n".join(root_lines) + "\n", encoding="utf-8")
        expect_fail(
            "B11 direct dewdrop-dew fails closed when companion lean_core.dew exceeds LI_MAX_NODES=512",
            [compiler, "--prove-only", "--prove-strict", str(f_root_512)],
            "lean import resolution limit exceeded",
        )

    print("check_lean_b09_b11: PASSED (all B09 strict-debug + B11 import checks passed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
