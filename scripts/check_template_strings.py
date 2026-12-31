#!/usr/bin/env python3
"""Verify f"..." template strings, #impl(fmt), opaque Fmt, :? compact debug, and :! pretty debug."""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/checked/template_strings_test.dew"


def run(cmd: list[str], *, check: bool = True, cwd: pathlib.Path = ROOT) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, check=False, timeout=60)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"command failed ({proc.returncode}): {cmd}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc


def check_negative(
    compiler: pathlib.Path,
    tmp: pathlib.Path,
    name: str,
    files: dict[str, str],
    expected_substr: str,
    *,
    extra_args: list[str] | None = None,
) -> None:
    case_dir = tmp / name
    case_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for fname, src in files.items():
        p = case_dir / fname
        p.write_text(src, encoding="utf-8")
        paths.append(str(p))
    cmd = [str(compiler), "--target=x86_64", "--os=linux", *(extra_args or []), *paths]
    proc = run(cmd, check=False)
    stderr = proc.stderr.decode("utf-8", "replace")
    if proc.returncode == 0:
        raise AssertionError(f"[{name}] expected compile failure, but succeeded")
    if expected_substr and expected_substr not in stderr:
        raise AssertionError(
            f"[{name}] expected stderr to contain {expected_substr!r}, got:\n{stderr}"
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=pathlib.Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--dew", type=pathlib.Path, default=ROOT / "build/dew")
    parser.add_argument("--dewtest", type=pathlib.Path, default=ROOT / "build/dewtest")
    parser.add_argument("--dewfmt", type=pathlib.Path, default=ROOT / "build/dewfmt")
    args = parser.parse_args()

    compiler = args.compiler.resolve()
    dew = args.dew.resolve()
    dewtest = args.dewtest.resolve()
    dewfmt = args.dewfmt.resolve()

    # 1. Verify SSA IR on the full fixture for both native x86-64 and Wasm32
    run([str(compiler), "--test", "--target=x86_64", "--os=linux", "--verify-ir", "--verify-after-each-pass", str(FIXTURE)])
    run([str(compiler), "--test", "--target=wasm32-wasi", "--verify-ir", str(FIXTURE)])

    # 2. Execute the full Dew test suite natively and under Wasmtime
    run([str(dewtest), str(FIXTURE)])
    run([str(dewtest), "--target=wasm32-wasi", str(FIXTURE)])

    with tempfile.TemporaryDirectory(prefix="dew-fstr-check-") as td:
        tmp = pathlib.Path(td)

        # 3. Verify `dew run` auto-stdlib inside f"..." expressions + `stdlib/fmt.dew` (`Fmt::bytes`) coexistence
        auto_src = tmp / "auto_fstr.dew"
        auto_src.write_text(
            'pub fn main() -> I32 {\n'
            '    let out: Array<U8> = [];\n'
            '    let _ = Fmt::bytes(1536u64, &out);\n'
            '    let s = f"size={out}";\n'
            '    let _ = write_ln_bytes(&s);\n'
            '    0\n'
            '}\n',
            encoding="utf-8",
        )
        res = run([str(dew), "run", str(auto_src)], cwd=tmp)
        stdout = res.stdout.decode("utf-8", "replace")
        if stdout != "size=1.50 KiB\n":
            raise AssertionError(f"unexpected auto_fstr stdout: {stdout!r}")

        # 4. Verify `dewfmt` preserves f"..." literals with nested quotes cleanly
        fmt_src = tmp / "fmt_check.dew"
        fmt_src.write_text(
            'fn demo(x: I32) -> Array<U8> {\n'
            '    f"hello {x} and {f\\"nested {x + 1}\\"}"\n'
            '}\n',
            encoding="utf-8",
        )
        fmt_res = run([str(dewfmt), "--stdout", str(fmt_src)], cwd=tmp)
        formatted = fmt_res.stdout.decode("utf-8", "replace")
        if 'f"hello {x} and {f\\"nested {x + 1}\\"}"' not in formatted:
            raise AssertionError(f"dewfmt mangled f-string:\n{formatted}")

        # 5. Negative compile-time diagnostics
        check_negative(
            compiler,
            tmp,
            "missing_impl_fmt_display",
            {
                "main.dew": (
                    "struct Plain { x: I32 }\n"
                    'pub fn main() -> I32 { let p = Plain::{ x: 1 }; let _ = f"{p}"; 0 }\n'
                )
            },
            "does not satisfy required #impl(...) constraint",
        )

        # Foreign opaque test (explicit --module separation)
        op_dir = tmp / "foreign_opaque"
        op_dir.mkdir()
        (op_dir / "secret.dew").write_text(
            "pub opaque struct Secret { key: U64 }\n"
            "pub fn make_secret() -> Secret { Secret::{ key: 42u64 } }\n",
            encoding="utf-8",
        )
        (op_dir / "main.dew").write_text(
            'pub fn main() -> I32 { let s = make_secret(); let _ = f"{s:?}"; 0 }\n',
            encoding="utf-8",
        )
        op_proc = run(
            [
                str(compiler),
                "--target=x86_64",
                "--os=linux",
                "--module=secret",
                str(op_dir / "secret.dew"),
                "--module=main",
                str(op_dir / "main.dew"),
            ],
            check=False,
        )
        if op_proc.returncode == 0:
            raise AssertionError("[foreign_opaque] expected compile failure on {s:?}, but succeeded")

        check_negative(
            compiler,
            tmp,
            "opaque_fmt_construct_rejected",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let buf: Array<U8> = [];\n"
                    "    let _ = Fmt::{ out: &buf; flags: 0u32; indent: 0u32 };\n"
                    "    0\n"
                    "}\n"
                )
            },
            "opaque",
        )

        check_negative(
            compiler,
            tmp,
            "opaque_fmt_field_rejected",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let buf: Array<U8> = [];\n"
                    "    let f = Fmt::into(&buf);\n"
                    "    let _ = f.flags;\n"
                    "    0\n"
                    "}\n"
                )
            },
            "",
        )

        check_negative(
            compiler,
            tmp,
            "impl_fmt_free_fn_rejected",
            {
                "main.dew": (
                    "struct A { v: I32 }\n"
                    "#impl(fmt)\n"
                    "pub fn bad_fmt(a: &A, f: &Fmt) -> Unit { f.write_str(\"a\"); }\n"
                    "pub fn main() -> I32 { 0 }\n"
                )
            },
            "",
        )

        check_negative(
            compiler,
            tmp,
            "impl_fmt_bad_sig_rejected",
            {
                "main.dew": (
                    "struct A { v: I32 }\n"
                    "#impl(fmt)\n"
                    "pub fn A::bad_fmt(a: &A) -> Unit { let _ = a; }\n"
                    "pub fn main() -> I32 { 0 }\n"
                )
            },
            "",
        )

        check_negative(
            compiler,
            tmp,
            "impl_fmt_duplicate_rejected",
            {
                "main.dew": (
                    "struct A { v: I32 }\n"
                    "#impl(fmt)\n"
                    "pub fn A::f1(a: &A, f: &Fmt) -> Unit { let _ = a; f.write_str(\"1\"); }\n"
                    "#impl(fmt)\n"
                    "pub fn A::f2(a: &A, f: &Fmt) -> Unit { let _ = a; f.write_str(\"2\"); }\n"
                    "pub fn main() -> I32 { 0 }\n"
                )
            },
            "",
        )

        check_negative(
            compiler,
            tmp,
            "impl_fmt_builtin_override_rejected",
            {
                "main.dew": (
                    "#impl(fmt)\n"
                    "pub fn String::custom(s: String, f: &Fmt) -> Unit { f.write_str(s); }\n"
                    "pub fn main() -> I32 { 0 }\n"
                )
            },
            "",
        )

        check_negative(
            compiler,
            tmp,
            "generic_fmt_bound_unsatisfied",
            {
                "main.dew": (
                    "struct NoFmt { v: I32 }\n"
                    "fn show<T: fmt>(x: &T) -> Array<U8> { f\"{x}\" }\n"
                    "pub fn main() -> I32 { let n = NoFmt::{ v: 1 }; let _ = show(&n); 0 }\n"
                )
            },
            "does not satisfy required #impl(...) constraint",
        )

        check_negative(
            compiler,
            tmp,
            "stray_close_brace",
            {
                "main.dew": 'pub fn main() -> I32 { let _ = f"bad }"; 0 }\n'
            },
            "",
        )

        check_negative(
            compiler,
            tmp,
            "unclosed_open_brace",
            {
                "main.dew": 'pub fn main() -> I32 { let x = 1; let _ = f"bad {x"; 0 }\n'
            },
            "",
        )

        check_negative(
            compiler,
            tmp,
            "empty_hole",
            {
                "main.dew": 'pub fn main() -> I32 { let _ = f"bad {}"; 0 }\n'
            },
            "",
        )

        check_negative(
            compiler,
            tmp,
            "freestanding_fstring_rejected",
            {
                "main.dew": 'freestanding;\npub fn main() -> I32 { let _ = f"hi"; 0 }\n'
            },
            "",
        )

    print("template_strings checks passed (native x86-64, wasm32-wasi, --verify-ir, dew run auto-stdlib, dewfmt, and 12 negative diagnostics)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
