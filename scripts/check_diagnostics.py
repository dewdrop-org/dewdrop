"""Verify self-hosted compiler diagnostics: line:col, single source line, ASCII arrows, and bounded RSS."""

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


def expected_snippet(header, location, line_no, source_line, pointer_prefix):
    gutter = " " * len(str(line_no))
    return (
        f"{header}\n"
        f"{gutter}--> {location}\n"
        f"{gutter} |\n"
        f"{line_no} | {source_line}\n"
        f"{gutter} | {pointer_prefix}^\n"
    ).encode("utf-8")


def check_cases(compiler, work):
    # 1. Single-file error displays only the single offending line and ASCII arrow.
    single = work / "single.dew"
    single.write_text(
        "fn helper(a: U32) -> U32 { a + 1 }\n"
        "pub fn main() -> U32 {\n"
        "    let x = missing_ident\n"
        "    helper(x)\n"
        "}\n",
        encoding="utf-8",
    )
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", single)
    want = expected_snippet(
        "dewdrop: unsupported or invalid source",
        f"{single}:3:13",
        3,
        "    let x = missing_ident",
        "            ",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"single-file mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")
    if b"fn helper" in res.stderr or b"helper(x)" in res.stderr:
        raise AssertionError("diagnostic displayed more than one source line")

    # 2. Multi-file error resolves to the exact file, line, and column.
    file_a = work / "part_a.dew"
    file_b = work / "part_b.dew"
    file_a.write_text("fn ok() -> U32 { 7 }\n", encoding="utf-8")
    file_b.write_text("pub fn main() -> U32 {\n    ok() + nope\n}\n", encoding="utf-8")
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", file_a, file_b)
    want = expected_snippet(
        "dewdrop: unsupported or invalid source",
        f"{file_b}:2:12",
        2,
        "    ok() + nope",
        "           ",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"multi-file mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 3. Seekable stdin uses <stdin> as the location path.
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", stdin_path=single)
    want = expected_snippet(
        "dewdrop: unsupported or invalid source",
        "<stdin>:3:13",
        3,
        "    let x = missing_ident",
        "            ",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"stdin mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 4. CRLF line endings, leading tab, and multibyte UTF-8 scalar column alignment.
    tricky = work / "tricky.dew"
    tricky.write_bytes(b"pub fn main() -> U32 {\r\n\tlet s = \"h\xc3\xa9llo\"; bad_name\r\n}\r\n")
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", tricky)
    want = expected_snippet(
        "dewdrop: unsupported or invalid source",
        f"{tricky}:2:19",
        2,
        '\tlet s = "héllo"; bad_name',
        "\t                 ",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"CRLF/tab/UTF-8 mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")
    if b"\r" in res.stderr:
        raise AssertionError(f"CR leaked into diagnostic output: {res.stderr!r}")

    # 5. Bare CR line endings.
    bare_cr = work / "bare_cr.dew"
    bare_cr.write_bytes(b"fn a() -> U32 { 1 }\rpub fn main() -> U32 { nope }\r")
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", bare_cr)
    want = expected_snippet(
        "dewdrop: unsupported or invalid source",
        f"{bare_cr}:2:24",
        2,
        "pub fn main() -> U32 { nope }",
        "                       ",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"bare-CR mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 6. EOF without trailing newline and empty file.
    eof_file = work / "eof.dew"
    eof_file.write_text("pub fn main() -> U32 {", encoding="utf-8")
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", eof_file)
    want = expected_snippet(
        "dewdrop: unsupported or invalid source",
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
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", large)
    want = expected_snippet(
        "dewdrop: unsupported or invalid source",
        f"{large}:3202:17",
        3202,
        "    let value = unknown_large",
        "                ",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"large-file mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 8. Long single line (> 2500 bytes, spanning multiple 2048-byte padding chunks).
    long_line_file = work / "long_line.dew"
    prefix = "pub fn main() -> U32 { /* " + ("a" * 2400) + " */ "
    long_line = prefix + "bad_long }"
    long_line_file.write_text(long_line + "\n", encoding="utf-8")
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", long_line_file)
    want = expected_snippet(
        "dewdrop: unsupported or invalid source",
        f"{long_line_file}:1:{len(prefix) + 1}",
        1,
        long_line,
        " " * len(prefix),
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
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", freestanding)
    want = expected_snippet(
        "dewdrop: implicit checked-runtime dependency: numeric_trap",
        f"{freestanding}:2:41",
        2,
        "export fn entry(n: U32, d: U32) -> U32 { n / d }",
        "                                        ",
    )
    if res.returncode != 1 or res.stdout or res.stderr != want:
        raise AssertionError(f"freestanding mismatch:\ngot:  {res.stderr!r}\nwant: {want!r}")

    # 10. Non-fatal warning still compiles cleanly after reopening and invalidating window.
    warn_file = work / "warn.dew"
    warn_file.write_text(
        "export fn many(a: U32, b: U32, c: U32, d: U32, e: U32, f: U32, g: U32) -> U32 {\n"
        "    a + b + c + d + e + f + g\n"
        "}\n",
        encoding="utf-8",
    )
    res = run_compiler(compiler, "-Dtarget=x86_64", "-Dos=linux", warn_file)
    want = expected_snippet(
        "dewdrop: warning: Too many arguments for your chosen target will cause function arguments to spill. "
        "Please consider using up to 6 parameters for this function",
        f"{warn_file}:1:11",
        1,
        "export fn many(a: U32, b: U32, c: U32, d: U32, e: U32, f: U32, g: U32) -> U32 {",
        "          ",
    )
    if res.returncode != 0 or not res.stdout.startswith(b"\x7fELF") or res.stderr != want:
        raise AssertionError(
            f"warning mismatch (rc={res.returncode}, elf={res.stdout.startswith(b'\\x7fELF')}):\n"
            f"got:  {res.stderr!r}\nwant: {want!r}"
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
        (measure, compiler, "-Dtarget=x86_64", "-Dos=linux", big),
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
    print("Diagnostic line:col, single-line snippet, ASCII arrow, and RSS checks passed")


if __name__ == "__main__":
    main()
