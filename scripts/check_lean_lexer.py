#!/usr/bin/env python3
"""Check real compiler lexer spans and artifacts against the Lean scanner."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import tempfile

from lean_compiler_trace import ROOT, build_word_trace_compiler
from self_host_matrix import SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os


BEGIN = 0x44574C58
END = 0x44574C45
SENTINEL = (1 << 32) - 1
WINDOW = 32768
SYMBOL = "dh_lexer_probe_word"

TRACE = """
extern "rt" {
    fn lexer_probe_word(word: U32) -> U32 = "dh_lexer_probe_word";
}

fn lexer_probe_range(start: U32, limit: U32) -> Unit {
    lexer_probe_word(start);
    lexer_probe_word(limit);
    var position = start;
    while position < limit {
        lexer_probe_word(source_byte(position));
        position = position + 1;
    }
    position = start;
    while position <= limit {
        // Prime the actual current window for both the fast-hook observation
        // and the following unchanged scan_range call. The hook only reads it.
        let current = if position < limit { source_byte(position) } else { 256u32 };
        let fast = source_scan_token(position, limit);
        let token = scan_range(position, limit);
        lexer_probe_word(position);
        lexer_probe_word(current);
        lexer_probe_word(u32_low(fast));
        lexer_probe_word(u32_high(fast));
        lexer_probe_word(u32_low(token));
        lexer_probe_word(u32_high(token));
        if u32_low(token) == u32_high(token) { return; }
        position = u32_high(token);
    }
}
"""


@dataclass(frozen=True)
class Range:
    name: str
    first: int
    stop: int


@dataclass(frozen=True)
class DiagnosticLocation:
    file_index: int
    line: int
    column: int
    source_line: bytes
    caret_row: bytes

    def render(self, message, inputs):
        line = str(self.line).encode()
        column = str(self.column).encode()
        gutter = b" " * len(line)
        path = bytes(inputs[self.file_index])
        return (message + b"\n" + gutter + b"--> " + path + b":" + line + b":" + column +
                b"\n" + gutter + b" |\n" + line + b" | " + self.source_line +
                b"\n" + gutter + b" | " + self.caret_row + b"\n")


@dataclass(frozen=True)
class Case:
    name: str
    inputs: tuple[Path, ...]
    ranges: tuple[Range, ...]
    diagnostic: bytes | None = None
    location: DiagnosticLocation | None = None

    @property
    def source(self):
        return b"\n".join(path.read_bytes() for path in self.inputs)

    @property
    def file_spans(self):
        first = 0
        spans = []
        for path in self.inputs:
            stop = first + path.stat().st_size
            spans.append((first, stop))
            first = stop + 1
        return spans


@dataclass(frozen=True)
class Call:
    start: int
    fast: int
    first: int
    stop: int

    @property
    def packed(self):
        return self.first | (self.stop << 32)


@dataclass(frozen=True)
class Scan:
    span: Range
    source: bytes
    calls: tuple[Call, ...]


@dataclass(frozen=True)
class DisplayObservation:
    name: str
    files: tuple[bytes, ...]
    file_start: int
    token: Call
    line: int
    column: int
    excerpt: bytes
    padding: bytes
    carets: int


def diagnostic_fixtures(work):
    quote_prefix = b"// leading CRLF\r\nexport fn bad_quote() -> U32 {\r\n"
    quote_line = '\t/* é界🦆e\u0301 */\tlet value = "unterminated'.encode()
    quote = work / "lexer-bad-utf8-quote.dew"
    quote.write_bytes(quote_prefix + quote_line + b"\r\n    42u32\r\n}\r\n")
    quote_at = len(quote_prefix) + quote_line.index(b'"')

    preceding = work / "lexer-before-bad-utf8-type.dew"
    preceding.write_bytes(b"export fn previous() -> U32 { 7u32 } // no newline")
    type_prefix = "// leading CRLF\r\n// 行\r\n".encode()
    type_line = "export fn bad_type(/* é👩\u200d💻 */\tx: MissingType) -> U32 { 42u32 }".encode()
    bad_type = work / "lexer-bad-utf8-type.dew"
    bad_type.write_bytes(type_prefix + type_line + b"\r\n")
    # The scanner uses absolute corpus offsets. The diagnostic restarts the
    # line and column count in the second file after the virtual separator.
    type_at = preceding.stat().st_size + 1 + len(type_prefix) + type_line.index(b"MissingType")

    # Put CR and LF on opposite sides of the diagnostic reader's 4096-byte
    # chunk boundary. Isolated continuation bytes do not add columns, while
    # the two invalid leading bytes do.
    split_prefix = b"//" + b"x" * 4093 + b"\r\n"
    split_line = ("export fn bad_split(/* é ".encode() +
                  b"\x80\xbf\xc0\xff */\tx: MissingType) -> U32 { 42u32 }")
    split = work / "lexer-bad-split-crlf.dew"
    split.write_bytes(split_prefix + split_line + b"\r\n")
    split_at = len(split_prefix) + split_line.index(b"MissingType")

    bad_type_message = b"dewdrop: unknown type `MissingType`"
    return [
        Case("UTF-8 quote with tabs", (quote,), (Range("UTF-8 quote", quote_at, quote.stat().st_size),),
             b"dewdrop: unterminated string literal",
             DiagnosticLocation(0, 3, 26, quote_line, b"\t" + b" " * 11 + b"\t" + b" " * 12 + b"^" * 13)),
        Case("UTF-8 diagnostic in second file", (preceding, bad_type),
             (Range("type in second file", type_at, type_at + len(b"MissingType")),), bad_type_message,
             DiagnosticLocation(1, 3, 34, type_line, b" " * 29 + b"\t" + b" " * 3 + b"^" * 11)),
        Case("CRLF across diagnostic chunks", (split,),
             (Range("type after split CRLF", split_at, split_at + len(b"MissingType")),), bad_type_message,
             DiagnosticLocation(0, 2, 35, split_line, b" " * 30 + b"\t" + b" " * 3 + b"^" * 11)),
    ]


def fixtures(work):
    stress = b" \t" + rb""" /* block **/ #feature #locality #featurex #repr "q\"z" b"b\n" w"w\\" '\'' '\x41' b'x' b'\'' b'\x41' b 17u32 0x2Au32 0b10 3.5e-2f64 1e+ 1_000 -> => == != <= >= << >> :: && || ** ... .. / _ident9"""
    prefix = b"// " + stress + b"\r\n"
    directive = b'#feature(target == "wasm32-unknown")\n'
    declaration = b"\nexport fn "
    padding = WINDOW - 3 - len(prefix + directive + b"//" + declaration)
    leading = prefix + directive + b"//" + b" " * padding + declaration
    function = b"cross_window(n: U32) -> U32 { let v = 'A'; if n > 12u32 { n } else { 0x2Au32 + v } }"
    quote_prefix = leading + function + b"\n//"
    quote_start = 2 * WINDOW - 1
    quote = rb'b"split\"quote"'
    trailing = b"// trailing comment without newline"
    first_bytes = quote_prefix + b" " * (quote_start - len(quote_prefix)) + quote + b"\n" + trailing
    second_bytes = b"export fn second() -> U32 { cross_window(0u32) }"
    first, second = work / "lexer-first.dew", work / "lexer-second.dew"
    first.write_bytes(first_bytes)
    second.write_bytes(second_bytes)
    total = len(first_bytes) + 1 + len(second_bytes)
    cases = [Case("multifile", (first, second), (
        Range("mixed lexemes", 3, 3 + len(stress)),
        Range("directive line", len(prefix), len(prefix + directive)),
        Range("split identifier", len(leading), len(leading) + len(b"cross_window(n")),
        Range("limit at window edge", len(leading), WINDOW),
        Range("split byte string", quote_start, quote_start + len(quote)),
        Range("comment and file separator", len(first_bytes) - len(trailing), len(first_bytes) + 17),
        Range("virtual newline", len(first_bytes), len(first_bytes) + 7),
        Range("final token and EOF", total - 3, total),
        Range("empty EOF", total, total),
    ))]
    malformed = (
        ("quote", b'export fn f() -> U32 { let x = "unterminated\r\n 42u32 }', b'"',
         b"dewdrop: unterminated string literal"),
        ("character", b"export fn f() -> U32 { let x = '\\q\n 42u32 }", b"'",
         b"dewdrop: unsupported or invalid source"),
        ("comment", b"export fn f() -> U32 { /* unfinished comment", b"/*",
         b"dewdrop: unsupported or invalid source"),
    )
    for name, data, marker, diagnostic in malformed:
        path = work / f"lexer-bad-{name}.dew"
        path.write_bytes(data)
        cases.append(Case(name, (path,), (Range(name, data.index(marker), len(data)),), diagnostic))
    return cases + diagnostic_fixtures(work)


def build_traced(work, compiler, arch, clang, cases):
    main = work / "main.dew"
    original = (ROOT / "self_host" / "40_driver" / "main.dew").read_text(encoding="utf-8")
    site = "    if limit == 4294967295u32 { return 2; }"
    if original.count(site) != 1:
        raise ValueError("expected the production compiler source-initialization check")
    statements = []
    lengths = set()
    for case in cases:
        limit = case.file_spans[0][1]
        if limit in lengths:
            raise ValueError("lexer probe cases need distinct source lengths")
        lengths.add(limit)
        statements.append(f"    if limit == {limit}u32 {{")
        statements.append(f"        lexer_probe_word({BEGIN}u32);")
        statements.append("        lexer_probe_word(limit);")
        for first, _ in case.file_spans:
            statements.append(f"        lexer_probe_word(source_file_end({first}u32));")
        for span in case.ranges:
            statements.append(f"        lexer_probe_range({span.first}u32, {span.stop}u32);")
        statements.append(f"        lexer_probe_word({END}u32);")
        statements.append("    }")
    probe = "\n".join(statements)
    main.write_text(original.replace(site, f"{site}\n{probe}") + TRACE, encoding="utf-8")
    return build_word_trace_compiler(work, compiler, arch, clang, main, SYMBOL)


def read_trace(raw, case):
    cursor = 0

    def read(count):
        nonlocal cursor
        if cursor + 4 * count > len(raw):
            raise ValueError(f"{case.name}: truncated scanner trace")
        result = struct.unpack_from(f"<{count}I", raw, cursor)
        cursor += 4 * count
        return result

    source = case.source
    ends = tuple(stop for _, stop in case.file_spans)
    if read(2) != (BEGIN, ends[0]) or read(len(ends)) != ends:
        raise ValueError(f"{case.name}: production file bounds differ from the actual files")
    scans = []
    for span in case.ranges:
        if read(2) != (span.first, span.stop) or not 0 <= span.first <= span.stop <= len(source) < SENTINEL:
            raise ValueError(f"{span.name}: scanner range differs from the actual files")
        expected = source[span.first:span.stop]
        if read(len(expected)) != tuple(expected):
            raise ValueError(f"{span.name}: driver bytes differ from static files or virtual separators")
        calls = []
        position = span.first
        while True:
            start, byte, fast_lo, fast_hi, first, stop = read(6)
            if start != position or not start <= first <= stop <= span.stop:
                raise ValueError(f"{span.name}: invalid packed source offsets")
            if byte != (source[start] if start < span.stop else 256):
                raise ValueError(f"{span.name}: wrong byte at scan start")
            call = Call(start, fast_lo | (fast_hi << 32), first, stop)
            if call.fast not in (SENTINEL, call.packed):
                raise ValueError(f"{span.name}: fast hook disagrees with the final token")
            calls.append(call)
            if first == stop:
                if stop != span.stop:
                    raise ValueError(f"{span.name}: early zero-width token")
                break
            position = stop
        scans.append(Scan(span, expected, tuple(calls)))
    if read(1) != (END,):
        raise ValueError(f"{case.name}: trailing scanner trace or wrong trace marker")
    return scans, raw[cursor:]


def observe_display(case, raw, token):
    if token.first != case.ranges[0].first or token.first == token.stop:
        raise ValueError(f"{case.name}: display observation has no anchored token")
    _, location, _, excerpt, caret, _ = raw.split(b"\n")
    filename, line, column = location.strip().removeprefix(b"--> ").rsplit(b":", 2)
    file_index = tuple(map(bytes, case.inputs)).index(filename)
    excerpt = excerpt.removeprefix(line + b" | ")
    caret = caret.removeprefix(b" " * len(line) + b" | ")
    padding = caret.rstrip(b"^")
    carets = len(caret) - len(padding)
    if not carets or any(byte not in (9, 32) for byte in padding):
        raise ValueError(f"{case.name}: invalid observed diagnostic caret row")
    return DisplayObservation(case.name, tuple(path.read_bytes() for path in case.inputs),
                              case.file_spans[file_index][0], token, int(line), int(column),
                              excerpt, padding, carets)


def capture(compiler, traced, case):
    flags = ("--target", "wasm32-unknown", *case.inputs)
    normal = subprocess.run((compiler, *flags), cwd=ROOT, capture_output=True, timeout=60)
    actual = subprocess.run((traced, *flags), cwd=ROOT, capture_output=True, timeout=60)
    scans, diagnostic = read_trace(actual.stderr, case)
    if (actual.returncode, actual.stdout, diagnostic) != (normal.returncode, normal.stdout, normal.stderr):
        raise ValueError(f"{case.name}: tracing changed the emitted artifact or diagnostics")
    display = None
    if case.diagnostic is not None:
        if normal.returncode != 1 or normal.stdout:
            raise ValueError(f"{case.name}: expected a compile-only rejection with a diagnostic")
        if case.location is None:
            location = f":1:{case.ranges[0].first + 1}\n".encode()
            if not normal.stderr.startswith(case.diagnostic) or location not in normal.stderr:
                raise ValueError(f"{case.name}: unexpected diagnostic location: {normal.stderr!r}")
        else:
            expected = case.location.render(case.diagnostic, case.inputs)
            if normal.stderr != expected:
                raise ValueError(f"{case.name}: expected {expected!r}, got {normal.stderr!r}")
            display = observe_display(case, normal.stderr, scans[0].calls[0])
        print(f"{case.name}: identical diagnostic and exit {normal.returncode}", flush=True)
    else:
        if normal.returncode != 0 or not normal.stdout.startswith(b"\x00asm") or normal.stderr:
            raise ValueError(f"{case.name}: ordinary compilation failed: {normal.stderr!r}")
        print(f"{case.name}: {len(normal.stdout)} identical artifact bytes", flush=True)
    return scans, display


def lean_list(values):
    return "[" + ", ".join(map(str, values)) + "]"


def display_witness(observation, index):
    parts = [f"\n-- {observation.name}\n"]
    names = []
    start = 0
    for ordinal, data in enumerate(observation.files):
        name = f"displayFile{index}_{ordinal}"
        names.append(name)
        if data.startswith(b"//" + b"x" * 4093 + b"\r\n"):
            # The first 4095 observed bytes are two constant runs. Keep their
            # exact addresses and values without an oversized array literal.
            offset = 4095
            content = (f"fun i => if i < 2 then 47 else if i < {offset} then 120 "
                       f"else {name}Bytes[i - {offset}]?.getD 0")
        else:
            offset = 0
            content = f"fun i => {name}Bytes[i]?.getD 0"
        parts.append(f"""private def {name}Bytes : Array UInt8 := #{lean_list(data[offset:])}
private def {name} : SourceWindow.Source := ⟨{start}, {len(data)}, .file, {content}⟩
""")
        if offset:
            parts.append(f"""theorem observedChunkBoundary{index}_{ordinal} :
    let prior := LexerDisplayLocation.run {name}.content 0 4096 ⟨1, 1, 0, false⟩
    prior = ⟨2, 1, 4096, true⟩ ∧
      LexerDisplayLocation.run {name}.content 4096 4097 prior = ⟨2, 1, 4097, false⟩ := by decide +kernel
""")
        start += len(data) + 1

    corpus = f".last {names.pop()}"
    while names:
        corpus = f".more {names.pop()} ({corpus})"
    first, stop = observation.token.first, observation.token.stop
    parts.append(f"""private def displayCorpus{index} : SourceWindow.Corpus := {corpus}

theorem observedDisplay{index} :
    let file := displayCorpus{index}.sourceAt {first}
    let state := LexerDisplayLocation.fileDisplay displayCorpus{index} {first}
    let target := LexerDisplayLocation.fileTarget file {first}
    let stop := LexerDisplayLocation.fileTargetEnd file {first} {stop}
    let eol := LexerLayout.lineEnd file.content state.lineStart file.length
    file.start = {observation.file_start} ∧ state.line = {observation.line} ∧ state.column = {observation.column} ∧
      Lexer.tokenBytes file.content ⟨state.lineStart, eol⟩ = {lean_list(observation.excerpt)} ∧
      LexerDisplayLocation.padding file.content state.lineStart target = {lean_list(observation.padding)} ∧
      LexerDisplayLocation.spanCarets file.content target stop = {observation.carets} := by decide +kernel
""")
    return "".join(parts)


def witness(scans, observations):
    parts = ["""import Dewdrop.LexerComplete
import Dewdrop.LexerDisplayLocation
import Dewdrop.AxiomAudit

namespace Dewdrop.LexerWitness
open Lexer
set_option maxRecDepth 8192
set_option maxHeartbeats 4000000
"""]
    for i, scan in enumerate(scans):
        first, stop = scan.span.first, scan.span.stop
        spans = ", ".join(f"⟨{call.first}, {call.stop}⟩" for call in scan.calls if call.first != call.stop)
        starts = lean_list(call.start for call in scan.calls)
        packed = lean_list(call.packed for call in scan.calls)
        parts.append(f"""
-- {scan.span.name}
private def bytes{i} : Array UInt8 := #{lean_list(scan.source)}
private def source{i} : ByteSource :=
  fun offset => if offset < {first} then 0 else bytes{i}[offset - {first}]?.getD 0

theorem stream{i} : LexerComplete.tokens source{i} {first} {stop} = [{spans}] := by decide +kernel

theorem packed{i} :
    ({starts} : List Nat).map (fun start => Lexer.pack (LexerComplete.scanRange source{i} start {stop})) =
      ({packed} : List UInt64) := by decide +kernel
""")
    parts.extend(display_witness(observation, index) for index, observation in enumerate(observations))
    parts.append("""
end Dewdrop.LexerWitness
#audit_dewdrop_proofs Dewdrop.LexerWitness
""")
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--witness", type=Path, help="keep the generated Lean witness at this path")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux" or arch not in SELF_HOST_NATIVE_TARGETS:
        parser.error("the scanner trace requires a supported native Linux compiler host")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    compiler = args.compiler.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="lean-lexer-", dir=build) as directory:
        work = Path(directory)
        cases = fixtures(work)
        traced = build_traced(work, compiler, arch, args.clang, cases)
        scans, observations = [], []
        for case in cases:
            captured, display = capture(compiler, traced, case)
            scans.extend(captured)
            if display is not None:
                observations.append(display)
        fast = sum(call.fast != SENTINEL for scan in scans for call in scan.calls)
        slow = sum(len(scan.calls) for scan in scans) - fast
        if not slow or (arch in ("x86_64", "riscv64") and not fast):
            raise ValueError("linked fast/fallback coverage was lost")
        by_name = {scan.span.name: scan for scan in scans}
        for name, edge in (("split identifier", WINDOW), ("split byte string", 2 * WINDOW)):
            call = by_name[name].calls[0]
            if not call.first < edge < call.stop or call.fast != SENTINEL:
                raise ValueError(f"{name}: expected to exercise the window fallback")
        clipped = by_name["limit at window edge"].calls[0]
        if arch in ("x86_64", "riscv64") and (clipped.stop != WINDOW or clipped.fast != clipped.packed):
            raise ValueError("a bounded identifier should finish on the linked fast path at the limit")
        print(f"{len(scans)} bounded scans, {fast} fast tokens, {slow} fallback calls", flush=True)
        proof = (args.witness or work / "LexerWitness.lean").resolve()
        proof.write_text(witness(scans, observations), encoding="utf-8")
        subprocess.run(("lake", "build", "Dewdrop.LexerComplete", "Dewdrop.LexerDisplayLocation", "Dewdrop.AxiomAudit"),
                       cwd=ROOT / "proofs", check=True, timeout=180)
        subprocess.run(("lake", "env", "lean", "-DwarningAsError=true", proof),
                       cwd=ROOT / "proofs", check=True, timeout=120)


if __name__ == "__main__":
    main()
