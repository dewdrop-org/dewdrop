"""Verify self-hosted compiler diagnostics: clear messages, line:col, single source line, ASCII arrows, and bounded RSS."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def run_compiler(compiler, *args, stdin_path=None):
    if stdin_path is not None:
        with stdin_path.open("rb") as stream:
            return subprocess.run((compiler, *args), stdin=stream, capture_output=True, cwd=ROOT, timeout=30)
    return subprocess.run((compiler, *args), capture_output=True, cwd=ROOT, timeout=30)


def expected_snippet(header, location, line_no, source_line, pointer_prefix, carets="^"):
    gutter = " " * len(str(line_no))
    return (
        f"{header}\n"
        f"{gutter}--> {location}\n"
        f"{gutter} |\n"
        f"{line_no} | {source_line}\n"
        f"{gutter} | {pointer_prefix}{carets}\n"
    ).encode("utf-8")


def check_cases(compiler, work):
    # 1. Single-file undefined variable displays symbol name, single offending line, and full token carets.
    single = work / "single.dew"
    single.write_text(
        "fn helper(a: U32) -> U32 { a + 1 }\n"
        "pub fn main() -> U32 {\n"
        "    let x = missing_ident\n"
        "    helper(x)\n"
        "}\n",
        encoding="utf-8",
    )
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", single)
    want = expected_snippet(
        "dewdrop: `missing_ident` is not defined",
        f"{single}:3:13",
        3,
        "    let x = missing_ident",
        "            ",
        "^" * len("missing_ident"),
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"single-file mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")
    if b"fn helper" in res.stderr or b"helper(x)" in res.stderr:
        raise AssertionError("diagnostic displayed more than one source line")

    # 2. Multi-file error resolves to the exact file, line, column, and symbol.
    file_a = work / "part_a.dew"
    file_b = work / "part_b.dew"
    file_a.write_text("fn ok() -> U32 { 7 }\n", encoding="utf-8")
    file_b.write_text("pub fn main() -> U32 {\n    ok() + nope\n}\n", encoding="utf-8")
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", file_a, file_b)
    want = expected_snippet(
        "dewdrop: `nope` is not defined",
        f"{file_b}:2:12",
        2,
        "    ok() + nope",
        "           ",
        "^^^^",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"multi-file mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 3. Seekable stdin uses <stdin> as the location path.
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", stdin_path=single)
    want = expected_snippet(
        "dewdrop: `missing_ident` is not defined",
        "<stdin>:3:13",
        3,
        "    let x = missing_ident",
        "            ",
        "^" * len("missing_ident"),
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"stdin mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 4. CRLF line endings, leading tab, and multibyte UTF-8 scalar column alignment.
    tricky = work / "tricky.dew"
    tricky.write_bytes(b"pub fn main() -> U32 {\r\n\tlet s = \"h\xc3\xa9llo\"; bad_name\r\n}\r\n")
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", tricky)
    want = expected_snippet(
        "dewdrop: `bad_name` is not defined",
        f"{tricky}:2:19",
        2,
        '\tlet s = "héllo"; bad_name',
        "\t                 ",
        "^" * len("bad_name"),
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"CRLF/tab/UTF-8 mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")
    if b"\r" in res.stderr:
        raise AssertionError(f"CR leaked into diagnostic output: {res.stderr!r}")

    # 5. Bare CR line endings.
    bare_cr = work / "bare_cr.dew"
    bare_cr.write_bytes(b"fn a() -> U32 { 1 }\rpub fn main() -> U32 { nope }\r")
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", bare_cr)
    want = expected_snippet(
        "dewdrop: `nope` is not defined",
        f"{bare_cr}:2:24",
        2,
        "pub fn main() -> U32 { nope }",
        "                       ",
        "^^^^",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"bare-CR mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 6. EOF without trailing newline (unclosed '{').
    eof_file = work / "eof.dew"
    eof_file.write_text("pub fn main() -> U32 {", encoding="utf-8")
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", eof_file)
    want = expected_snippet(
        "dewdrop: unclosed '{'",
        f"{eof_file}:1:23",
        1,
        "pub fn main() -> U32 {",
        "                      ",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"EOF mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 7. Large file (> 256 KiB, 4-digit line number) spanning multiple read chunks & windows.
    large = work / "large.dew"
    large.write_text(
        ("// " + "x" * 76 + "\n") * 3200
        + "pub fn main() -> U32 {\n"
        + "    let value = unknown_large\n"
        + "    value\n"
        + "}\n",
        encoding="utf-8",
    )
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", large)
    want = expected_snippet(
        "dewdrop: `unknown_large` is not defined",
        f"{large}:3202:17",
        3202,
        "    let value = unknown_large",
        "                ",
        "^" * len("unknown_large"),
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"large-file mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 8. Long single line (> 2500 bytes, spanning multiple 2048-byte padding chunks).
    long_line_file = work / "long_line.dew"
    prefix = "pub fn main() -> U32 { /* " + ("a" * 2400) + " */ "
    long_line = prefix + "bad_long }"
    long_line_file.write_text(long_line + "\n", encoding="utf-8")
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", long_line_file)
    want = expected_snippet(
        "dewdrop: `bad_long` is not defined",
        f"{long_line_file}:1:{len(prefix) + 1}",
        1,
        long_line,
        " " * len(prefix),
        "^" * len("bad_long"),
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"long-line mismatch (len got={len(res.stderr)}, want={len(want)})")

    # 9. Freestanding dependency error preserves message + snippet.
    freestanding = work / "freestanding.dew"
    freestanding.write_text(
        "freestanding;\n"
        "export fn entry(n: U32, d: U32) -> U32 { n / d }\n",
        encoding="utf-8",
    )
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", freestanding)
    want = expected_snippet(
        "dewdrop: implicit checked-runtime dependency: numeric_trap",
        f"{freestanding}:2:41",
        2,
        "export fn entry(n: U32, d: U32) -> U32 { n / d }",
        "                                        ",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"freestanding mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 10. Non-fatal wide-parameter warning points at the excess parameter(s) and still compiles cleanly.
    warn_file = work / "warn.dew"
    warn_file.write_text(
        "export fn many(a: U32, b: U32, c: U32, d: U32, e: U32, f: U32, g: U32, h: U32) -> U32 {\n"
        "    a + b + c + d + e + f + g + h\n"
        "}\n",
        encoding="utf-8",
    )
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", warn_file)
    want = expected_snippet(
        "dewdrop: warning: Too many arguments for your chosen target will cause function arguments to spill. "
        "Please consider using up to 6 parameters for this function",
        f"{warn_file}:1:64",
        1,
        "export fn many(a: U32, b: U32, c: U32, d: U32, e: U32, f: U32, g: U32, h: U32) -> U32 {",
        "                                                               ",
        "^" * len("g: U32, h: U32"),
    )
    if res.returncode != 0 or not res.stdout.startswith(b"\x7fELF") or res.stderr != want:
        raise AssertionError(
            f"warning mismatch (rc={res.returncode}, elf={res.stdout.startswith(b'\\x7fELF')}):\n"
            f"got:  {res.stderr!r}\nwant: {want!r}"
        )

    # 11. Additional descriptive error messages: immutable variable, unknown type, duplicate decl,
    #     unknown field, binary type mismatch, unannotated recursion, import, break outside loop.
    extra_cases = (
        (
            "immut.dew",
            "pub fn main() -> U32 {\n    let count = 1u32\n    count = 2u32\n    count\n}\n",
            "dewdrop: cannot assign to immutable variable `count`",
            3, 5, "    count = 2u32", "    ", "^^^^^",
        ),
        (
            "unknown_type.dew",
            "export fn f(x: MissingType) -> U32 { 0 }\n",
            "dewdrop: unknown type `MissingType`",
            1, 16, "export fn f(x: MissingType) -> U32 { 0 }", "               ", "^" * 11,
        ),
        (
            "dup_decl.dew",
            "fn foo() -> U32 { 1 }\nfn foo() -> U32 { 2 }\npub fn main() -> U32 { foo() }\n",
            "dewdrop: duplicate declaration `foo`",
            2, 4, "fn foo() -> U32 { 2 }", "   ", "^^^",
        ),
        (
            "unknown_field.dew",
            "struct Point { x: U32; y: U32 }\npub fn main() -> U32 {\n    let p = Point::{ x: 1u32; y: 2u32 }\n    p.z\n}\n",
            "dewdrop: unknown field `z`",
            4, 7, "    p.z", "      ", "^",
        ),
        (
            "binop_mismatch.dew",
            "export fn add(a: U32, b: U64) -> U32 {\n    a + b\n}\n",
            "dewdrop: type mismatch in binary expression (`U32` vs `U64`)",
            2, 7, "    a + b", "      ", "^",
        ),
        (
            "recursion.dew",
            "fn fact(n: U32) -> U32 { if n == 0u32 { 1u32 } else { n * fact(n - 1u32) } }\npub fn main() -> U32 { fact(5u32) }\n",
            "dewdrop: recursive function `fact` must be declared with `recursive fn`",
            1, 4, "fn fact(n: U32) -> U32 { if n == 0u32 { 1u32 } else { n * fact(n - 1u32) } }", "   ", "^^^^",
        ),
        (
            "import_stmt.dew",
            'import "other.dew"\npub fn main() -> U32 { 0 }\n',
            "dewdrop: import statements are not supported in Dew",
            1, 1, 'import "other.dew"', "", "^^^^^^",
        ),
        (
            "break_outside.dew",
            "pub fn main() -> U32 {\n    break\n    0\n}\n",
            "dewdrop: break or continue outside of loop",
            2, 5, "    break", "    ", "^^^^^",
        ),
        (
            "pub_local_conflict.dew",
            "pub local fn f() -> U32 { 1 }\n",
            "dewdrop: conflicting visibility modifier",
            1, 5, "pub local fn f() -> U32 { 1 }", "    ", "^^^^^",
        ),
        (
            "local_pub_conflict.dew",
            "local pub fn f() -> U32 { 1 }\n",
            "dewdrop: conflicting visibility modifier",
            1, 7, "local pub fn f() -> U32 { 1 }", "      ", "^^^",
        ),
        (
            "c_dot_on_ptr.c",
            "struct S { int x; };\nint f(struct S *p) { return p.x; }\n",
            "dewdrop: member base is a pointer; did you mean '->'?",
            2, 30, "int f(struct S *p) { return p.x; }", "                             ", "^",
        ),
        (
            "c_deref_int.c",
            "int f(int x) { return *x; }\n",
            "dewdrop: indirection requires pointer operand (found `int`)",
            1, 23, "int f(int x) { return *x; }", "                      ", "^",
        ),
        (
            "c_static_assert.c",
            '_Static_assert(0, "bad size");\nint main(void) { return 0; }\n',
            'dewdrop: static assertion failed: "bad size"',
            1, 1, '_Static_assert(0, "bad size");', "", "^" * 14,
        ),
        (
            "wrong_arg_few.dew",
            "fn g(a: U32, b: U32) -> U32 { a + b }\nexport fn f() -> U32 { g(1u32) }\n",
            "dewdrop: wrong number of arguments (expected 2, found 1)",
            2, 30, "export fn f() -> U32 { g(1u32) }", "                             ", "^",
        ),
    )
    for name, src, header, line_no, col_no, line_text, pad, carets in extra_cases:
        p = work / name
        p.write_text(src, encoding="utf-8")
        res = run_compiler(compiler, "--target=x86_64", "--os=linux", p)
        want = expected_snippet(header, f"{p}:{line_no}:{col_no}", line_no, line_text, pad, carets)
        if res.returncode != 1 or res.stdout or res.stderr != want:
            raise AssertionError(f"{name} mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 11b. Multi-file cross-file access to a `local` declaration reports exact file:line:col and caret span.
    loc_a = work / "local_a.dew"
    loc_b = work / "local_b.dew"
    loc_a.write_text("local fn hidden() -> U32 { 7 }\n", encoding="utf-8")
    loc_b.write_text("pub fn main() -> U32 {\n    hidden()\n}\n", encoding="utf-8")
    res = run_compiler(compiler, "--target=x86_64", "--os=linux", loc_a, loc_b)
    want = expected_snippet(
        "dewdrop: `hidden` is local to another file",
        f"{loc_b}:2:5",
        2,
        "    hidden()",
        "    ",
        "^^^^^^",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"cross-file local mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 12. Unsupported SIMD operand/type combinations must be rejected rather than silently miscompiled.
    invalid_simd_cases = (
        ("f16_cmpeq.dew", "--target=x86_64", "export fn f(a: F16x8, b: F16x8) -> F16x8 { simd_cmpeq(a, b) }\n"),
        ("f16_lt.dew", "--target=x86_64", "export fn f(a: F16x8, b: F16x8) -> F16x8 { simd_lt(a, b) }\n"),
        ("f16_le.dew", "--target=x86_64", "export fn f(a: F16x8, b: F16x8) -> F16x8 { simd_le(a, b) }\n"),
        ("f16_cmpeq_fp16.dew", "--target=x86_64-fp16", "export fn f(a: F16x8, b: F16x8) -> F16x8 { simd_cmpeq(a, b) }\n"),
        ("v128_cmpeq.dew", "--target=x86_64", "export fn f(a: V128, b: V128) -> V128 { simd_cmpeq(a, b) }\n"),
        ("v128_lt.dew", "--target=x86_64", "export fn f(a: V128, b: V128) -> V128 { simd_lt(a, b) }\n"),
        ("v128_le.dew", "--target=x86_64", "export fn f(a: V128, b: V128) -> V128 { simd_le(a, b) }\n"),
        ("v128_movemask.dew", "--target=x86_64", "export fn f(a: V128) -> U32 { simd_movemask(a) }\n"),
        ("f32x4_shl.dew", "--target=x86_64", "export fn f(a: F32x4) -> F32x4 { simd_shl(a, 1) }\n"),
        ("f64x2_shr.dew", "--target=x86_64", "export fn f(a: F64x2) -> F64x2 { simd_shr(a, 1) }\n"),
        ("f64x4_rotl.dew", "--target=x86_64", "export fn f(a: F64x4) -> F64x4 { simd_rotl(a, 1) }\n"),
        ("tuple_unit_first.dew", "--target=x86_64", "fn f(x: U32) -> (U32, U32) { var y = x; (if x > 0u32 { y = 1u32; }, y) }\npub fn main() -> U32 { let (a, b) = f(1u32); a + b }\n"),
        ("tuple_unit_second.dew", "--target=x86_64", "fn f(x: U32) -> (U32, U32) { var y = x; (y, if x > 0u32 { y = 1u32; }) }\npub fn main() -> U32 { let (a, b) = f(1u32); a + b }\n"),
    )
    for name, target_flag, src in invalid_simd_cases:
        p = work / name
        p.write_text(src, encoding="utf-8")
        res = run_compiler(compiler, target_flag, "--os=linux", p)
        if res.returncode != 1 or res.stdout or not res.stderr:
            raise AssertionError(
                f"{name} ({target_flag}) should fail cleanly, got rc={res.returncode}, "
                f"stdout={len(res.stdout)}B, stderr={res.stderr!r}"
            )


def check_rss(compiler, work):
    if sys.platform != "linux":
        return
    measure = work / "measure"
    subprocess.run(("gcc", "-O2", ROOT / "scripts" / "measure_process.c", "-o", measure), check=True)
    big = work / "rss_probe.dew"
    big.write_text(
        ("// " + "y" * 76 + "\n") * 6400
        + "pub fn main() -> U32 {\n    let x = nope\n    x\n}\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        (measure, compiler, "--target=x86_64", "--os=linux", big),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        cwd=ROOT,
        timeout=30,
    )
    match = re.search(rb"\nmeasured (\d+) (\d+)\n$", proc.stderr)
    if match is None:
        raise AssertionError(f"missing measurement footer: {proc.stderr!r}")
    rss_bytes = int(match.group(2))
    # 512 KiB source file error should stay well under 2 MiB peak RSS.
    if rss_bytes > 2 * 1024 * 1024:
        raise AssertionError(f"diagnostic peak RSS exceeded 2 MiB: {rss_bytes} B")
    print(f"512 KiB error diagnostic peak RSS: {rss_bytes} B ({rss_bytes / 1024:.1f} KiB)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix="diag-check-", dir=ROOT / "build") as directory:
        work = Path(directory)
        check_cases(compiler, work)
        check_rss(compiler, work)
    print("Diagnostic message, line:col, single-line snippet, ASCII arrow, and RSS checks passed")


if __name__ == "__main__":
    main()
