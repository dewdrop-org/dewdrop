#!/usr/bin/env python3
"""Opt-in upstream Lean 4 differential and adversarial soundness test harness.

Compares upstream `lean` against Dewdrop's `dew lean --prove-strict` (or direct
`dewdrop-dew --prove-only --prove-strict`) across:
  1. Curated fixtures under `fixtures/lean/diff/` (`run/`, `fail/`, `compat/`), and/or
  2. Any external `--corpus-dir` (such as upstream Lean 4 `tests/lean/run/` or `tests/lean/fail/`).

Deterministic buckets:
  - PASS_AGREE          : both upstream `lean` and Dewdrop accept (exit 0).
  - REJECT_AGREE        : both upstream `lean` (or strict manifest) and Dewdrop reject fail-closed.
  - P0_SOUNDNESS_ACCEPT : upstream `lean` rejects (or file is marked adversarial/strict-reject)
                          AND Dewdrop exits 0. Fails the run unless explicitly xfailed via --allow-known.
  - P0_COMPILER_TRAP    : Dewdrop traps (exit 70), crashes (signal), times out, or emits an internal trap.
                          Fails the run unless explicitly xfailed via --allow-known.
  - COMPAT_GAP          : upstream `lean` accepts (exit 0), Dewdrop rejects fail-closed.
                          Reported as a diagnostic-layer scoreboard; fails only with --strict-compat
                          (or when a curated `run/` fixture regresses).
"""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FIXTURES_DIR = ROOT / "fixtures" / "lean" / "diff"

FAIL_CLOSED_EXIT_CODES = {1, 2, 4}
VALID_EXPECT_VALUES = ("auto", "compat", "pass", "reject", "reject-strict")
KNOWN_JSON_LIST_KEYS = ("known", "xfail", "allow_known", "files")

TRAP_MARKERS = (
    "trap:",
    "scratch capacity exhausted",
    "segmentation fault",
    "sigsegv",
    "sigabrt",
    "internal compiler error",
    "stack overflow",
)

SORRY_WARNING_RE = re.compile(r"declaration uses [`']sorry[`']")
LEAN_LAYER_RE = re.compile(r"dewdrop:\s+lean\(([a-z0-9_-]+)\):\s*([^\n`]+)")
LEAN_VERDICT_UNSUP_RE = re.compile(r"lean verdict:.*unsupported \((lean\([^)]+\)):\s*([^)]+)\)")
PROOF_FAIL_RE = re.compile(r"proof verification failed.*\[(REFUTED|UNDECIDED)\]:\s*([^\n(]+)")

DIRECTIVE_EXPECT_LINE_RE = re.compile(r"^\s*--\s*diff-expect\s*:(.*)$")
DIRECTIVE_EXEC_RC_LINE_RE = re.compile(r"^\s*--\s*diff-exec-rc\s*:(.*)$")
DIRECTIVE_EXEC_LINE_RE = re.compile(r"^\s*--\s*diff-exec\s*:(.*)$")

SNIPPET_POINTER_RE = re.compile(r"^\s*-->")
SNIPPET_GUTTER_RE = re.compile(r"^\s*\d*\s*\|")
BACKTICK_SPAN_RE = re.compile(r"`[^`\n]*`")

LEAN_VERSION_BANNER_RE = re.compile(r"^Lean\s+\(version\s+\S+", re.IGNORECASE)
LEAN_ORACLE_ERROR_RE = re.compile(
    r"(?:"
    r"\b(?:no default toolchain configured|toolchain ['\"][^'\"]+['\"] is not installed|could not find lean)\b"
    r"|object file [^\n]*Init/Prelude\.olean[^\n]* does not exist"
    r"|unknown module prefix ['`\"]Init['`\"]"
    r")",
    re.IGNORECASE,
)
XFAIL_COMMENT_RE = re.compile(r"(?:^|\s)#.*$")

TOP_LEVEL_NS_RE = re.compile(r"^namespace\s+([A-Za-z_][A-Za-z0-9_.]*)\b")
TOP_LEVEL_SECTION_RE = re.compile(r"^section(?:\s+([A-Za-z_][A-Za-z0-9_.]*))?\b")
TOP_LEVEL_END_RE = re.compile(r"^end(?:\s+([A-Za-z_][A-Za-z0-9_.]*))?\b")
TOP_LEVEL_MAIN_RE = re.compile(r"^(?:partial\s+)?def\s+main\b(.*)$")
IO_MONAD_TYPE_RE = re.compile(r"\bIO\b(?!\.)")


@dataclass(frozen=True)
class FixtureSpec:
    rel_id: str
    path: Path
    source_kind: str  # "curated" | "corpus"
    expected: str  # "pass" | "reject" | "reject-strict" | "compat" | "auto"
    exec_flag: bool
    exec_rc: int | None
    directive_errors: tuple[str, ...]


@dataclass
class RunOutcome:
    returncode: int
    stdout: str
    stderr: str
    elapsed_ms: float
    timed_out: bool
    os_error: str = ""


@dataclass
class CaseResult:
    rel_id: str
    path: str
    source_kind: str
    expected: str
    bucket: str
    known_xfail: bool
    lean_rc: int | None
    lean_status: str | None
    lean_ms: float | None
    lean_summary: str
    dew_rc: int
    dew_status: str
    dew_ms: float
    dew_layer: str
    dew_reason: str
    dew_summary: str
    manifest_error: str
    regression_error: str
    compat_upgraded: bool
    exec_status: str | None = None
    exec_detail: str = ""
    exec_lean_rc: int | None = None
    exec_dew_rc: int | None = None
    setup_error: str = ""


def _pick_stream(primary: str, secondary: str) -> str:
    return primary if primary.strip() else secondary


def _run_cmd(
    cmd: list[str],
    *,
    timeout: float,
    env: dict[str, str] | None = None,
) -> RunOutcome:
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        return RunOutcome(
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            elapsed_ms=round(elapsed_ms, 2),
            timed_out=False,
        )
    except subprocess.TimeoutExpired as exc:
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return RunOutcome(
            returncode=124,
            stdout=out,
            stderr=(err + f"\ntimed out after {timeout}s").strip(),
            elapsed_ms=round(elapsed_ms, 2),
            timed_out=True,
        )
    except OSError as exc:
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        msg = f"failed to execute {cmd[0]}: {exc}"
        return RunOutcome(
            returncode=126 if isinstance(exc, PermissionError) else 127,
            stdout="",
            stderr=msg,
            elapsed_ms=round(elapsed_ms, 2),
            timed_out=False,
            os_error=msg,
        )


def _first_meaningful_line(text: str) -> str:
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("|") or s.startswith("-->") or s.startswith("^"):
            continue
        if "warning: future releases of the clang compiler" in s:
            continue
        return s[:180]
    for line in text.splitlines():
        s = line.strip()
        if s:
            return s[:180]
    return ""


def _strip_diagnostic_snippets(text: str) -> str:
    """Remove echoed source-snippet lines and quoted identifiers before trap-marker scanning."""
    kept: list[str] = []
    for line in text.splitlines():
        if SNIPPET_POINTER_RE.match(line) or SNIPPET_GUTTER_RE.match(line):
            continue
        kept.append(BACKTICK_SPAN_RE.sub("", line))
    return "\n".join(kept)


def _has_trap_marker(res: RunOutcome, *, filter_snippets: bool) -> bool:
    combined = res.stderr + "\n" + res.stdout
    if filter_snippets:
        combined = _strip_diagnostic_snippets(combined)
    low = combined.lower()
    return any(marker in low for marker in TRAP_MARKERS)


def _is_dew_trap(res: RunOutcome) -> bool:
    if res.timed_out:
        return True
    if res.returncode < 0 or res.returncode == 70 or res.returncode >= 128:
        return True
    if res.returncode != 0 and res.returncode not in FAIL_CLOSED_EXIT_CODES:
        return True
    filter_snippets = res.returncode in FAIL_CLOSED_EXIT_CODES
    return _has_trap_marker(res, filter_snippets=filter_snippets)


def _classify_dew_diag(res: RunOutcome) -> tuple[str, str]:
    if res.returncode == 0 and not _is_dew_trap(res):
        return ("ok", "accepted")
    if res.timed_out:
        return ("trap(timeout)", "timed out")
    combined = _pick_stream(res.stderr, res.stdout)
    if _is_dew_trap(res):
        return (f"trap(rc={res.returncode})", _first_meaningful_line(combined) or "internal trap")

    m = LEAN_LAYER_RE.search(combined)
    if m:
        return (f"lean({m.group(1)})", m.group(2).strip().rstrip(":"))

    m = LEAN_VERDICT_UNSUP_RE.search(combined)
    if m:
        return (m.group(1).strip(), m.group(2).strip())

    m = PROOF_FAIL_RE.search(combined)
    if m:
        return (f"prover({m.group(1).lower()})", m.group(2).strip().rstrip(":"))

    low = combined.lower()
    if "duplicate declaration" in low:
        return ("lean(decl)", "duplicate declaration")
    if "cannot resolve import" in low or "import resolution failed" in low:
        return ("driver(import)", "import resolution failed")

    first = _first_meaningful_line(combined)
    if first.startswith("dewdrop:") or first.startswith("dew lean:"):
        return (f"frontend(rc={res.returncode})", first[:100])
    return (f"other(rc={res.returncode})", first[:100] or f"exit {res.returncode}")


def _strip_lean_comments(text: str) -> str:
    """Strip Lean line (`--`) and nested block (`/- ... -/`) comments while preserving newlines."""
    out: list[str] = []
    i = 0
    n = len(text)
    block_depth = 0
    in_string = False
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if block_depth > 0:
            if ch == "/" and nxt == "-":
                block_depth += 1
                out.append("  ")
                i += 2
            elif ch == "-" and nxt == "/":
                block_depth -= 1
                out.append("  ")
                i += 2
            elif ch == "\n":
                out.append("\n")
                i += 1
            else:
                out.append(" ")
                i += 1
            continue
        if in_string:
            if ch == "\\" and i + 1 < n:
                out.append(ch)
                out.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_string = False
            out.append(ch)
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "-":
            block_depth = 1
            out.append("  ")
            i += 2
            continue
        if ch == "-" and nxt == "-":
            while i < n and text[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _has_top_level_io_main(text: str) -> bool:
    """Return True if Lean source defines a top-level (non-namespaced) `def main` returning `IO`."""
    cleaned = _strip_lean_comments(text)
    lines = cleaned.splitlines()
    scopes: list[tuple[str, str | None]] = []  # ("namespace" | "section", name)

    for idx, line in enumerate(lines):
        if not line or line[0].isspace():
            continue
        m_ns = TOP_LEVEL_NS_RE.match(line)
        if m_ns:
            scopes.append(("namespace", m_ns.group(1)))
            continue
        m_sec = TOP_LEVEL_SECTION_RE.match(line)
        if m_sec:
            scopes.append(("section", m_sec.group(1)))
            continue
        m_end = TOP_LEVEL_END_RE.match(line)
        if m_end:
            end_name = m_end.group(1)
            if scopes:
                if end_name is None:
                    scopes.pop()
                else:
                    for pos in range(len(scopes) - 1, -1, -1):
                        if scopes[pos][1] == end_name:
                            del scopes[pos:]
                            break
            continue

        ns_depth = sum(1 for kind, _ in scopes if kind == "namespace")
        if ns_depth != 0:
            continue

        m_main = TOP_LEVEL_MAIN_RE.match(line)
        if m_main:
            # Collect signature header until `:=` or `where` or pattern arm `|` (up to 6 lines).
            sig_chunks = [m_main.group(1)]
            for look in range(idx + 1, min(len(lines), idx + 6)):
                nxt_line = lines[look]
                if nxt_line and not nxt_line[0].isspace():
                    break
                sig_chunks.append(nxt_line)
                if ":=" in nxt_line:
                    break
            header = "\n".join(sig_chunks)
            if ":=" in header:
                header = header.split(":=", 1)[0]
            depth = 0
            ret_type = ""
            for pos_c, ch in enumerate(header):
                if ch in "({[":
                    depth += 1
                elif ch in ")}]":
                    depth = max(0, depth - 1)
                elif ch == ":" and depth == 0:
                    ret_type = header[pos_c + 1 :]
                    break
            if ret_type and IO_MONAD_TYPE_RE.search(ret_type):
                return True
    return False


def _parse_header_directives(path: Path) -> tuple[str | None, bool | None, int | None, bool, tuple[str, ...]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    expect_override: str | None = None
    exec_override: bool | None = None
    exec_rc_override: int | None = None
    errors: list[str] = []

    for lineno, line in enumerate(text.splitlines()[:12], start=1):
        m_exp = DIRECTIVE_EXPECT_LINE_RE.match(line)
        if m_exp:
            raw = m_exp.group(1).strip()
            val = raw.lower()
            if val in VALID_EXPECT_VALUES:
                expect_override = val
            else:
                errors.append(
                    f"line {lineno}: invalid -- diff-expect value {raw!r} "
                    f"(expected one of: {', '.join(VALID_EXPECT_VALUES)})"
                )
            continue

        m_rc = DIRECTIVE_EXEC_RC_LINE_RE.match(line)
        if m_rc:
            raw = m_rc.group(1).strip()
            if re.fullmatch(r"[0-9]+", raw) and int(raw) <= 255:
                exec_rc_override = int(raw)
            else:
                errors.append(
                    f"line {lineno}: invalid -- diff-exec-rc value {raw!r} "
                    "(expected integer exit code in 0..255)"
                )
            continue

        m_ex = DIRECTIVE_EXEC_LINE_RE.match(line)
        if m_ex:
            raw = m_ex.group(1).strip()
            val = raw.lower()
            if val in ("true", "false"):
                exec_override = val == "true"
            else:
                errors.append(
                    f"line {lineno}: invalid -- diff-exec value {raw!r} (expected true or false)"
                )
            continue

    has_main = _has_top_level_io_main(text)
    return expect_override, exec_override, exec_rc_override, has_main, tuple(errors)


def _discover_curated(fixtures_dir: Path, prefix: str = "") -> list[FixtureSpec]:
    specs: list[FixtureSpec] = []
    if not fixtures_dir.is_dir():
        return specs
    for path in sorted(fixtures_dir.rglob("*.lean")):
        if ".lake" in path.parts:
            continue
        rel = path.relative_to(fixtures_dir)
        top = rel.parts[0] if len(rel.parts) > 1 else ""
        if top == "run":
            default_expected = "pass"
        elif top == "fail":
            default_expected = "reject"
        elif top == "compat":
            default_expected = "compat"
        else:
            default_expected = "auto"
        exp_ov, exec_ov, exec_rc_ov, has_main, d_errs = _parse_header_directives(path)
        expected = exp_ov or default_expected
        exec_flag = exec_ov if exec_ov is not None else (True if has_main and expected == "pass" else False)
        rel_id = f"{prefix}{rel.as_posix()}"
        specs.append(
            FixtureSpec(
                rel_id=rel_id,
                path=path.resolve(),
                source_kind="curated",
                expected=expected,
                exec_flag=exec_flag,
                exec_rc=exec_rc_ov,
                directive_errors=d_errs,
            )
        )
    return specs


def _discover_corpus(corpus_path: Path, default_expect: str, prefix: str = "") -> list[FixtureSpec]:
    specs: list[FixtureSpec] = []
    if corpus_path.is_file() and corpus_path.suffix == ".lean":
        exp_ov, exec_ov, exec_rc_ov, has_main, d_errs = _parse_header_directives(corpus_path)
        specs.append(
            FixtureSpec(
                rel_id=f"{prefix}{corpus_path.name}",
                path=corpus_path.resolve(),
                source_kind="corpus",
                expected=exp_ov or default_expect,
                exec_flag=exec_ov if exec_ov is not None else has_main,
                exec_rc=exec_rc_ov,
                directive_errors=d_errs,
            )
        )
        return specs
    if not corpus_path.is_dir():
        return specs
    for path in sorted(corpus_path.rglob("*.lean")):
        if ".lake" in path.parts or path.name.lower() == "lakefile.lean":
            continue
        rel = path.relative_to(corpus_path)
        exp_ov, exec_ov, exec_rc_ov, has_main, d_errs = _parse_header_directives(path)
        specs.append(
            FixtureSpec(
                rel_id=f"{prefix}{rel.as_posix()}",
                path=path.resolve(),
                source_kind="corpus",
                expected=exp_ov or default_expect,
                exec_flag=exec_ov if exec_ov is not None else has_main,
                exec_rc=exec_rc_ov,
                directive_errors=d_errs,
            )
        )
    return specs


@dataclass(frozen=True)
class KnownRule:
    raw: str
    norm: str
    resolved: Path | None


def _make_known_rule(raw: str) -> KnownRule:
    p = Path(raw)
    resolved: Path | None = None
    try:
        if p.exists():
            resolved = p.resolve()
    except OSError:
        resolved = None
    norm = raw.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return KnownRule(raw=raw, norm=norm, resolved=resolved)


def _load_known_xfails(items: list[str]) -> list[KnownRule]:
    raws: list[str] = []
    seen: set[str] = set()

    def _add(entry: str) -> None:
        s = entry.strip()
        if s and s not in seen:
            seen.add(s)
            raws.append(s)

    for raw in items:
        s = raw.strip()
        if not s:
            continue
        p = Path(s)
        # Never treat a `.lean` fixture path as an xfail list file.
        if p.is_file() and p.suffix.lower() != ".lean":
            text = p.read_text(encoding="utf-8")
            if p.suffix.lower() == ".json":
                data = json.loads(text)
                if isinstance(data, list):
                    for x in data:
                        _add(str(x))
                elif isinstance(data, dict):
                    matched_key = False
                    for key in KNOWN_JSON_LIST_KEYS:
                        if key in data:
                            matched_key = True
                            val = data[key]
                            if not isinstance(val, list):
                                raise ValueError(
                                    f"invalid --allow-known JSON {p}: key {key!r} must map to a list"
                                )
                            for x in val:
                                _add(str(x))
                    if not matched_key:
                        for k in data.keys():
                            _add(str(k))
                else:
                    raise ValueError(f"invalid --allow-known JSON {p}: expected list or object")
            else:
                for line in text.splitlines():
                    _add(XFAIL_COMMENT_RE.sub("", line))
        else:
            _add(s)
    return [_make_known_rule(r) for r in raws]


def _assign_corpus_prefixes(
    corpus_paths: list[Path],
    corpus_rels: list[list[str]],
    *,
    curated_rel_ids: list[str],
    use_curated: bool,
) -> list[str]:
    if not corpus_paths:
        return []
    multi_corpus = len(corpus_paths) > 1 or use_curated
    if not multi_corpus:
        return [""]

    reserved = {"curated"} if use_curated else set()
    bases = [p.parent if p.is_file() else p for p in corpus_paths]
    parts_list: list[list[str]] = []
    for base in bases:
        parts = [
            pt
            for pt in base.parts
            if pt not in ("", "/", "\\") and not pt.endswith(":\\") and not pt.endswith(":/")
        ]
        parts_list.append(parts if parts else ["root"])

    def _find_conflicted_roots(prefixes: list[str]) -> set[int]:
        conflicted: set[int] = set()
        lbl_counts: dict[str, int] = {}
        for pref in prefixes:
            lbl = pref.rstrip("/")
            lbl_counts[lbl] = lbl_counts.get(lbl, 0) + 1
        for idx, pref in enumerate(prefixes):
            lbl = pref.rstrip("/")
            if lbl_counts[lbl] > 1 or lbl in reserved:
                conflicted.add(idx)

        id_to_entries: dict[str, list[tuple[int, int]]] = {}
        for cid in curated_rel_ids:
            id_to_entries.setdefault(cid, []).append((-1, len(cid)))
        for idx, (pref, rels) in enumerate(zip(prefixes, corpus_rels)):
            for rel in rels:
                fid = f"{pref}{rel}"
                id_to_entries.setdefault(fid, []).append((idx, len(rel)))

        for entries in id_to_entries.values():
            if len(entries) > 1:
                for o, _ in entries:
                    if o >= 0:
                        conflicted.add(o)

        for full_id, full_entries in id_to_entries.items():
            pos = full_id.find("/")
            while pos != -1:
                suf = full_id[pos + 1 :]
                if suf in id_to_entries:
                    suf_corpus = [o for o, _ in id_to_entries[suf] if o >= 0]
                    if suf_corpus:
                        conflicted.update(suf_corpus)
                    else:
                        for o, rel_len in full_entries:
                            if o >= 0 and len(suf) > rel_len:
                                conflicted.add(o)
                pos = full_id.find("/", pos + 1)

        return conflicted

    depths = [1 for _ in bases]
    while True:
        prefixes = [f"{'/'.join(parts[-d:])}/" for parts, d in zip(parts_list, depths)]
        conflicted = _find_conflicted_roots(prefixes)
        if not conflicted:
            return prefixes
        progressed = False
        for idx in conflicted:
            if depths[idx] < len(parts_list[idx]):
                depths[idx] += 1
                progressed = True
        if not progressed:
            break

    prefixes = [f"{'/'.join(parts[-d:])}/" for parts, d in zip(parts_list, depths)]
    base_labels = [p.rstrip("/") for p in prefixes]
    occ: dict[str, int] = {}
    while True:
        conflicted = _find_conflicted_roots(prefixes)
        if not conflicted:
            return prefixes
        for idx in sorted(conflicted):
            lbl = base_labels[idx]
            n = occ.get(lbl, 0) + 1
            occ[lbl] = n
            prefixes[idx] = f"{lbl}~{n}/"


def _resolve_known_xfails(
    specs: list[FixtureSpec], rules: list[KnownRule]
) -> tuple[set[str], list[str]]:
    if not rules:
        return set(), []

    spec_repo_rel: dict[str, str | None] = {}
    for spec in specs:
        try:
            spec_repo_rel[spec.rel_id] = spec.path.relative_to(ROOT).as_posix()
        except ValueError:
            spec_repo_rel[spec.rel_id] = None

    matched_ids: set[str] = set()
    errors: list[str] = []
    for rule in rules:
        path_hits: list[FixtureSpec] = []
        for spec in specs:
            repo_rel = spec_repo_rel[spec.rel_id]
            if (
                str(spec.path) == rule.raw
                or spec.path.as_posix() == rule.norm
                or (rule.resolved is not None and spec.path == rule.resolved)
                or (repo_rel is not None and (repo_rel == rule.raw or repo_rel == rule.norm))
            ):
                path_hits.append(spec)

        if len(path_hits) == 1:
            matched_ids.add(path_hits[0].rel_id)
            continue
        if len(path_hits) > 1:
            ids = ", ".join(s.rel_id for s in path_hits)
            errors.append(
                f"ambiguous --allow-known path {rule.raw!r} matches {len(path_hits)} fixtures: {ids}"
            )
            continue

        norm_clean = rule.norm.lstrip("/")
        suffix = f"/{norm_clean}" if norm_clean else ""
        rel_hits: list[FixtureSpec] = []
        for spec in specs:
            if (
                spec.rel_id == rule.raw
                or spec.rel_id == rule.norm
                or spec.path.name == rule.raw
                or spec.path.name == rule.norm
                or (
                    suffix
                    and (
                        spec.rel_id.endswith(suffix)
                        or spec.path.as_posix().endswith(suffix)
                    )
                )
            ):
                rel_hits.append(spec)

        if len(rel_hits) == 1:
            matched_ids.add(rel_hits[0].rel_id)
        elif len(rel_hits) > 1:
            ids = ", ".join(s.rel_id for s in rel_hits)
            errors.append(
                f"ambiguous --allow-known alias {rule.raw!r} matches {len(rel_hits)} fixtures ({ids}); "
                "specify an unambiguous fixture ID or path"
            )

    return matched_ids, errors


def _matches_known(spec: FixtureSpec, known_ids: set[str]) -> bool:
    return spec.rel_id in known_ids


def _abs_exec_path(path: Path) -> Path:
    """Return an absolute executable path without dereferencing symlinks (preserves shim argv[0])."""
    return Path(os.path.abspath(os.path.expanduser(os.fspath(path))))


def _resolve_lean_binary(explicit: Path | None) -> tuple[Path | None, str]:
    if explicit is not None:
        expanded = Path(os.path.expanduser(os.fspath(explicit)))
        if expanded.is_file():
            return _abs_exec_path(expanded), ""
        raw = str(explicit)
        if os.sep not in raw and (os.altsep is None or os.altsep not in raw):
            found = shutil.which(raw)
            if found:
                return _abs_exec_path(Path(found)), ""
        return None, f"explicit --lean binary not found: {explicit}"

    env_lean = os.environ.get("LEAN", "").strip()
    if env_lean:
        p = Path(os.path.expanduser(env_lean))
        if p.is_file():
            return _abs_exec_path(p), ""
        found = shutil.which(env_lean)
        if found:
            return _abs_exec_path(Path(found)), ""
        return None, f"$LEAN binary not found: {env_lean}"

    found = shutil.which("lean")
    if found:
        return _abs_exec_path(Path(found)), ""
    return None, "upstream Lean 4 binary `lean` not found on PATH (and --lean / $LEAN not set)."


def _check_executable_file(path: Path, label: str) -> str:
    if not path.is_file():
        return f"{label} binary not found: {path}"
    if os.name != "nt" and not os.access(path, os.X_OK):
        return f"{label} binary is not executable: {path}"
    return ""


def _probe_lean_oracle(
    lean_bin: Path, timeout: float, env: dict[str, str] | None = None
) -> tuple[str | None, str]:
    probe_timeout = min(timeout, 15.0)
    res = _run_cmd([str(lean_bin), "--version"], timeout=probe_timeout, env=env)
    combined = (res.stdout + "\n" + res.stderr).strip()
    detail = _first_meaningful_line(combined) or "no output"
    if res.os_error:
        return None, f"upstream lean version probe failed ({lean_bin}): {res.os_error}"
    if res.timed_out:
        return None, f"upstream lean version probe timed out after {probe_timeout:.1f}s ({lean_bin})"
    if res.returncode != 0:
        return (
            None,
            f"upstream lean version probe failed (exit {res.returncode}) for {lean_bin}: {detail}",
        )
    primary = _pick_stream(res.stdout, res.stderr)
    banner = ""
    for candidate in primary.splitlines():
        s = candidate.strip()
        if LEAN_VERSION_BANNER_RE.match(s):
            banner = s
            break
    if not banner:
        first = _first_meaningful_line(primary) or "no output"
        return (
            None,
            f"upstream lean version probe returned non-Lean output for {lean_bin} "
            f"(expected `Lean (version ...)` banner, got: {first!r})",
        )
    return banner, ""


def _build_env(lean_paths: list[Path]) -> dict[str, str]:
    env = os.environ.copy()
    if lean_paths:
        extra = os.pathsep.join(str(p) for p in lean_paths)
        prev = env.get("LEAN_PATH", "")
        env["LEAN_PATH"] = f"{extra}{os.pathsep}{prev}" if prev else extra
    return env


def _run_exec_check(
    spec: FixtureSpec,
    *,
    mode: str,
    lean_bin: Path | None,
    compiler_bin: Path,
    dew_bin: Path | None,
    lean_paths: list[Path],
    timeout: float,
    env: dict[str, str],
) -> tuple[str, str, int | None, int | None]:
    if dew_bin is None:
        return ("EXEC_SKIPPED", "--dew binary required for --exec", None, None)

    lp_flags: list[str] = []
    for lp in lean_paths:
        lp_flags.extend(["--lean-path", str(lp)])

    with tempfile.TemporaryDirectory(prefix="lean_diff_exec_") as td:
        guest_bin = Path(td) / "guest_bin"
        build_cmd = [
            str(dew_bin),
            "lean",
            "--compiler",
            str(compiler_bin),
            "--prove-strict",
            *lp_flags,
            "-o",
            str(guest_bin),
            str(spec.path),
        ]
        bres = _run_cmd(build_cmd, timeout=timeout, env=env)
        if _is_dew_trap(bres):
            return (
                "EXEC_TRAP",
                f"dew lean -o compile/link trapped (rc={bres.returncode}): "
                f"{_first_meaningful_line(_pick_stream(bres.stderr, bres.stdout))}",
                None,
                None,
            )
        if bres.returncode != 0 or not guest_bin.is_file():
            return (
                "EXEC_COMPILE_FAIL",
                f"dew lean -o compile/link failed (rc={bres.returncode}): "
                f"{_first_meaningful_line(_pick_stream(bres.stderr, bres.stdout))}",
                None,
                None,
            )

        dexec = _run_cmd([str(guest_bin)], timeout=timeout, env=env)
        dew_exec_rc = dexec.returncode
        # Direct subprocess execution (`shell=False`) reports POSIX signals as negative
        # return codes (`rc < 0`), while ordinary guest exit codes span `0..255`.
        # Detect real traps via timeout, exec OSError, POSIX signal (`< 0`), Windows
        # NTSTATUS / non-byte crash codes (`> 255`), or explicit runtime trap diagnostics
        # on stderr.
        dew_exec_stderr_trap = any(m in dexec.stderr.lower() for m in TRAP_MARKERS)
        dew_exec_trap = (
            dexec.timed_out
            or bool(dexec.os_error)
            or dexec.returncode < 0
            or dexec.returncode > 255
            or dew_exec_stderr_trap
        )
        if dew_exec_trap:
            return (
                "EXEC_TRAP",
                f"guest binary trapped (rc={dexec.returncode}): "
                f"{_first_meaningful_line(_pick_stream(dexec.stderr, dexec.stdout))}",
                None,
                dew_exec_rc,
            )

        if mode == "diff":
            assert lean_bin is not None
            lexec = _run_cmd([str(lean_bin), "--run", str(spec.path)], timeout=timeout, env=env)
            lrun_combined = (lexec.stdout + "\n" + lexec.stderr).strip()
            if (
                lexec.timed_out
                or bool(lexec.os_error)
                or lexec.returncode < 0
                or (lexec.returncode != 0 and LEAN_ORACLE_ERROR_RE.search(lrun_combined))
            ):
                return (
                    "EXEC_ORACLE_ERROR",
                    f"lean --run failed (rc={lexec.returncode}): {_first_meaningful_line(lrun_combined)}",
                    lexec.returncode,
                    dew_exec_rc,
                )
            if lexec.returncode != dexec.returncode or lexec.stdout != dexec.stdout:
                return (
                    "EXEC_MISMATCH",
                    f"lean(rc={lexec.returncode}, stdout={lexec.stdout!r}) != "
                    f"dew(rc={dexec.returncode}, stdout={dexec.stdout!r})",
                    lexec.returncode,
                    dew_exec_rc,
                )
            if spec.exec_rc is not None and dexec.returncode != spec.exec_rc:
                return (
                    "EXEC_MISMATCH",
                    f"guest rc={dexec.returncode} != declared diff-exec-rc={spec.exec_rc}",
                    lexec.returncode,
                    dew_exec_rc,
                )
            return (
                "EXEC_AGREE",
                f"rc={dexec.returncode}, stdout={len(dexec.stdout)}B",
                lexec.returncode,
                dew_exec_rc,
            )

        expected_rc = spec.exec_rc if spec.exec_rc is not None else 0
        if dexec.returncode != expected_rc:
            return (
                "EXEC_MISMATCH",
                f"dew guest rc={dexec.returncode} != expected diff-exec-rc={expected_rc} "
                f"(stdout={dexec.stdout!r})",
                None,
                dew_exec_rc,
            )
        return (
            "EXEC_DEW_OK",
            f"rc={dexec.returncode} (expected {expected_rc}), stdout={len(dexec.stdout)}B",
            None,
            dew_exec_rc,
        )


def _evaluate_case(
    spec: FixtureSpec,
    *,
    mode: str,
    lean_bin: Path | None,
    compiler_bin: Path,
    dew_bin: Path | None,
    direct: bool,
    lean_paths: list[Path],
    timeout: float,
    known_xfails: set[str],
    run_exec: bool,
) -> CaseResult:
    env = _build_env(lean_paths)

    lean_rc: int | None = None
    lean_status: str | None = None
    lean_ms: float | None = None
    lean_summary = ""

    if mode == "diff":
        assert lean_bin is not None
        lres = _run_cmd([str(lean_bin), str(spec.path)], timeout=timeout, env=env)
        lean_rc = lres.returncode
        lean_ms = lres.elapsed_ms
        lcombined = (lres.stdout + "\n" + lres.stderr).strip()
        lean_summary = _first_meaningful_line(lcombined)
        if (
            lres.timed_out
            or bool(lres.os_error)
            or lres.returncode < 0
            or lres.returncode >= 126
            or (lres.returncode != 0 and LEAN_ORACLE_ERROR_RE.search(lcombined))
        ):
            lean_status = "oracle_error"
        elif lres.returncode != 0:
            lean_status = "reject"
        elif SORRY_WARNING_RE.search(lcombined):
            lean_status = "reject_strict"
        else:
            lean_status = "accept"

    if direct or dew_bin is None:
        dew_cmd = [str(compiler_bin), "--prove-only", "--prove-strict", str(spec.path)]
    else:
        lp_flags: list[str] = []
        for lp in lean_paths:
            lp_flags.extend(["--lean-path", str(lp)])
        dew_cmd = [
            str(dew_bin),
            "lean",
            "--compiler",
            str(compiler_bin),
            "--prove-strict",
            *lp_flags,
            str(spec.path),
        ]

    dres = _run_cmd(dew_cmd, timeout=timeout, env=env)
    dew_trap = _is_dew_trap(dres)
    if dew_trap:
        dew_status = "trap"
    elif dres.returncode == 0:
        dew_status = "accept"
    else:
        dew_status = "reject"

    dew_layer, dew_reason = _classify_dew_diag(dres)
    dew_summary = _first_meaningful_line(_pick_stream(dres.stderr, dres.stdout))

    # Deterministic bucketing
    if dew_status == "trap":
        bucket = "P0_COMPILER_TRAP"
    elif mode == "diff" and lean_status == "oracle_error":
        bucket = "ORACLE_ERROR"
    else:
        if mode == "diff":
            oracle_reject = (lean_status in ("reject", "reject_strict")) or (
                spec.expected in ("reject", "reject-strict")
            )
        else:
            oracle_reject = spec.expected in ("reject", "reject-strict")

        if oracle_reject:
            bucket = "P0_SOUNDNESS_ACCEPT" if dew_status == "accept" else "REJECT_AGREE"
        else:
            bucket = "PASS_AGREE" if dew_status == "accept" else "COMPAT_GAP"

    known_xfail = bucket in ("P0_SOUNDNESS_ACCEPT", "P0_COMPILER_TRAP") and _matches_known(
        spec, known_xfails
    )

    manifest_errs: list[str] = list(spec.directive_errors)
    regression_error = ""
    compat_upgraded = False
    kind_label = "curated" if spec.source_kind == "curated" else "corpus"

    if mode == "diff" and lean_status != "oracle_error":
        if spec.expected in ("pass", "compat") and lean_status != "accept":
            manifest_errs.append(
                f"{kind_label} {spec.expected} fixture was rejected by upstream lean "
                f"(status={lean_status}, rc={lean_rc})"
            )
        elif spec.expected == "reject" and lean_status == "accept":
            manifest_errs.append(
                f"{kind_label} reject fixture was accepted by upstream lean without sorry; "
                "annotate `-- diff-expect: reject-strict` if strict-only"
            )

    if spec.expected == "pass" and bucket == "COMPAT_GAP":
        regression_error = (
            f"{kind_label} pass fixture failed Dewdrop as COMPAT_GAP ({dew_layer}: {dew_reason})"
        )
    elif spec.expected == "compat" and bucket == "PASS_AGREE":
        compat_upgraded = True

    exec_status: str | None = None
    exec_detail = ""
    exec_lean_rc: int | None = None
    exec_dew_rc: int | None = None

    if run_exec and spec.exec_flag and bucket == "PASS_AGREE":
        exec_status, exec_detail, exec_lean_rc, exec_dew_rc = _run_exec_check(
            spec,
            mode=mode,
            lean_bin=lean_bin,
            compiler_bin=compiler_bin,
            dew_bin=dew_bin,
            lean_paths=lean_paths,
            timeout=timeout,
            env=env,
        )

    return CaseResult(
        rel_id=spec.rel_id,
        path=str(spec.path),
        source_kind=spec.source_kind,
        expected=spec.expected,
        bucket=bucket,
        known_xfail=known_xfail,
        lean_rc=lean_rc,
        lean_status=lean_status,
        lean_ms=lean_ms,
        lean_summary=lean_summary,
        dew_rc=dres.returncode,
        dew_status=dew_status,
        dew_ms=dres.elapsed_ms,
        dew_layer=dew_layer,
        dew_reason=dew_reason,
        dew_summary=dew_summary,
        manifest_error="; ".join(manifest_errs),
        regression_error=regression_error,
        compat_upgraded=compat_upgraded,
        exec_status=exec_status,
        exec_detail=exec_detail,
        exec_lean_rc=exec_lean_rc,
        exec_dew_rc=exec_dew_rc,
        setup_error=dres.os_error,
    )


def _build_report(
    results: list[CaseResult],
    *,
    mode: str,
    lean_version: str | None,
    elapsed_s: float,
    strict_compat: bool,
    run_exec: bool,
) -> dict[str, Any]:
    counts: dict[str, int] = {
        "PASS_AGREE": 0,
        "REJECT_AGREE": 0,
        "P0_SOUNDNESS_ACCEPT": 0,
        "P0_COMPILER_TRAP": 0,
        "COMPAT_GAP": 0,
    }
    oracle_errors = 0
    unexpected_p0_accept: list[CaseResult] = []
    unexpected_p0_trap: list[CaseResult] = []
    known_xfails: list[CaseResult] = []
    manifest_errors: list[CaseResult] = []
    regression_errors: list[CaseResult] = []
    compat_upgraded: list[CaseResult] = []
    compat_by_layer: Counter[str] = Counter()
    compat_by_reason: Counter[str] = Counter()
    exec_counts: Counter[str] = Counter()

    for r in results:
        if r.bucket in counts:
            counts[r.bucket] += 1
        elif r.bucket == "ORACLE_ERROR":
            oracle_errors += 1

        if r.bucket == "P0_SOUNDNESS_ACCEPT":
            if r.known_xfail:
                known_xfails.append(r)
            else:
                unexpected_p0_accept.append(r)
        elif r.bucket == "P0_COMPILER_TRAP":
            if r.known_xfail:
                known_xfails.append(r)
            else:
                unexpected_p0_trap.append(r)
        elif r.bucket == "COMPAT_GAP":
            compat_by_layer[r.dew_layer] += 1
            compat_by_reason[f"{r.dew_layer}: {r.dew_reason}"] += 1

        if r.manifest_error:
            manifest_errors.append(r)
        if r.regression_error:
            regression_errors.append(r)
        if r.compat_upgraded:
            compat_upgraded.append(r)
        if r.exec_status is not None:
            exec_counts[r.exec_status] += 1

    exec_failures = (
        exec_counts["EXEC_MISMATCH"]
        + exec_counts["EXEC_TRAP"]
        + exec_counts["EXEC_COMPILE_FAIL"]
        + exec_counts["EXEC_ORACLE_ERROR"]
    )
    failed = bool(
        unexpected_p0_accept
        or unexpected_p0_trap
        or oracle_errors
        or manifest_errors
        or regression_errors
        or (strict_compat and counts["COMPAT_GAP"] > 0)
        or (run_exec and exec_failures > 0)
    )

    return {
        "mode": mode,
        "lean_version": lean_version,
        "total": len(results),
        "elapsed_s": round(elapsed_s, 3),
        "passed": not failed,
        "strict_compat": strict_compat,
        "exec_enabled": run_exec,
        "counts": counts,
        "oracle_errors": oracle_errors,
        "unexpected_p0_soundness_accept": len(unexpected_p0_accept),
        "unexpected_p0_compiler_trap": len(unexpected_p0_trap),
        "known_xfail_count": len(known_xfails),
        "manifest_error_count": len(manifest_errors),
        "regression_error_count": len(regression_errors),
        "exec_error_count": exec_failures,
        "compat_upgraded_count": len(compat_upgraded),
        "compat_gap_by_layer": dict(sorted(compat_by_layer.items(), key=lambda kv: (-kv[1], kv[0]))),
        "compat_gap_by_reason": dict(sorted(compat_by_reason.items(), key=lambda kv: (-kv[1], kv[0]))),
        "exec_counts": dict(sorted(exec_counts.items())),
        "results": [asdict(r) for r in results],
    }


def _print_scoreboard(report: dict[str, Any], results: list[CaseResult], *, verbose: bool) -> None:
    counts = report["counts"]
    ver_part = f", {report['lean_version']}" if report["lean_version"] else ""
    print(
        f"check_lean_diff ({report['mode']}, {report['total']} files{ver_part}, "
        f"{report['elapsed_s']:.2f}s):"
    )
    print(f"  PASS_AGREE          : {counts['PASS_AGREE']}")
    print(f"  REJECT_AGREE        : {counts['REJECT_AGREE']}")
    print(
        f"  P0_SOUNDNESS_ACCEPT : {counts['P0_SOUNDNESS_ACCEPT']}"
        f" (unexpected: {report['unexpected_p0_soundness_accept']})"
    )
    print(
        f"  P0_COMPILER_TRAP    : {counts['P0_COMPILER_TRAP']}"
        f" (unexpected: {report['unexpected_p0_compiler_trap']})"
    )
    print(f"  COMPAT_GAP          : {counts['COMPAT_GAP']}")
    if report["oracle_errors"]:
        print(f"  ORACLE_ERROR        : {report['oracle_errors']}")
    if report["compat_upgraded_count"]:
        print(f"  COMPAT_UPGRADED     : {report['compat_upgraded_count']}")

    if report["compat_gap_by_layer"]:
        print("  COMPAT_GAP by layer :")
        for layer, cnt in report["compat_gap_by_layer"].items():
            print(f"    {layer:<20s}: {cnt}")

    if report["exec_enabled"]:
        ec = report["exec_counts"]
        print(
            f"  EXEC                : agree={ec.get('EXEC_AGREE', 0)}, "
            f"dew_ok={ec.get('EXEC_DEW_OK', 0)}, "
            f"compile_fail={ec.get('EXEC_COMPILE_FAIL', 0)}, "
            f"mismatch={ec.get('EXEC_MISMATCH', 0)}, "
            f"trap={ec.get('EXEC_TRAP', 0)}"
        )

    if verbose:
        print("  Per-file results:")
        for r in results:
            tag = " [KNOWN_XFAIL]" if r.known_xfail else ""
            ex = f" exec={r.exec_status}({r.exec_detail})" if r.exec_status else ""
            l_info = f"lean={r.lean_rc}" if r.lean_rc is not None else "lean=n/a"
            diag = f" [{r.dew_layer}: {r.dew_reason}]" if r.bucket in ("COMPAT_GAP", "P0_COMPILER_TRAP") else ""
            print(f"    {r.bucket:<20s} {r.rel_id} ({l_info}, dew={r.dew_rc}){diag}{ex}{tag}")

    # Always surface failures loudly on stderr
    for r in results:
        if r.bucket == "P0_SOUNDNESS_ACCEPT" and not r.known_xfail:
            print(
                f"FAIL [P0_SOUNDNESS_ACCEPT] {r.rel_id}: "
                f"upstream lean={r.lean_status}(rc={r.lean_rc}), expected={r.expected}, "
                f"but Dewdrop exited 0!\n  lean: {r.lean_summary}",
                file=sys.stderr,
            )
        elif r.bucket == "P0_COMPILER_TRAP" and not r.known_xfail:
            print(
                f"FAIL [P0_COMPILER_TRAP] {r.rel_id}: "
                f"Dewdrop trapped (rc={r.dew_rc}, {r.dew_layer}): {r.dew_summary}",
                file=sys.stderr,
            )
        elif r.bucket == "ORACLE_ERROR":
            print(
                f"FAIL [ORACLE_ERROR] {r.rel_id}: "
                f"upstream lean failed/timed out (rc={r.lean_rc}): {r.lean_summary}",
                file=sys.stderr,
            )
        if r.manifest_error:
            print(f"FAIL [MANIFEST] {r.rel_id}: {r.manifest_error}", file=sys.stderr)
        if r.regression_error:
            print(f"FAIL [REGRESSION] {r.rel_id}: {r.regression_error}", file=sys.stderr)
        if r.exec_status in ("EXEC_MISMATCH", "EXEC_TRAP", "EXEC_COMPILE_FAIL", "EXEC_ORACLE_ERROR"):
            print(f"FAIL [{r.exec_status}] {r.rel_id}: {r.exec_detail}", file=sys.stderr)

    if report["strict_compat"] and counts["COMPAT_GAP"] > 0:
        for r in results:
            if r.bucket == "COMPAT_GAP":
                print(
                    f"FAIL [COMPAT_GAP --strict-compat] {r.rel_id}: "
                    f"{r.dew_layer}: {r.dew_reason} (dew rc={r.dew_rc})",
                    file=sys.stderr,
                )

    if report["passed"]:
        print(
            "check_lean_diff: PASSED "
            f"(0 unexpected P0 soundness accepts, 0 compiler traps, "
            f"{counts['PASS_AGREE']} pass-agree, {counts['REJECT_AGREE']} reject-agree, "
            f"{counts['COMPAT_GAP']} compat-gap)"
        )
    else:
        fail_parts = [
            f"unexpected_p0_accept={report['unexpected_p0_soundness_accept']}",
            f"unexpected_p0_trap={report['unexpected_p0_compiler_trap']}",
            f"manifest_err={report['manifest_error_count']}",
            f"regression_err={report['regression_error_count']}",
        ]
        if report["oracle_errors"]:
            fail_parts.append(f"oracle_err={report['oracle_errors']}")
        if report["strict_compat"] and counts["COMPAT_GAP"] > 0:
            fail_parts.append(f"strict_compat_gaps={counts['COMPAT_GAP']}")
        if report["exec_enabled"] and report["exec_error_count"] > 0:
            fail_parts.append(f"exec_err={report['exec_error_count']}")
        print(f"check_lean_diff: FAILED ({', '.join(fail_parts)})", file=sys.stderr)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="scripts/check_lean_diff.py",
        description=(
            "Differential and adversarial soundness test harness comparing upstream Lean 4 "
            "against Dewdrop's `dew lean --prove-strict`."
        ),
    )
    parser.add_argument(
        "--compiler",
        type=Path,
        default=ROOT / "build" / "dewdrop-dew",
        help="Path to the self-hosted dewdrop compiler binary (default: build/dewdrop-dew).",
    )
    parser.add_argument(
        "--dew",
        type=Path,
        default=ROOT / "build" / "dew",
        help="Path to the dew CLI wrapper binary (default: build/dew).",
    )
    parser.add_argument(
        "--direct",
        action="store_true",
        help="Invoke --compiler directly (--prove-only --prove-strict) instead of `dew lean`.",
    )
    parser.add_argument(
        "--lean",
        type=Path,
        default=None,
        help="Path to upstream Lean 4 binary (default: $LEAN or `lean` on PATH).",
    )
    parser.add_argument(
        "--mode",
        choices=("diff", "dew-only"),
        default="diff",
        help="Run differential comparison against upstream `lean` (`diff`) or Dewdrop-only manifest checks (`dew-only`).",
    )
    parser.add_argument(
        "--fixtures-dir",
        type=Path,
        default=DEFAULT_FIXTURES_DIR,
        help="Curated differential fixtures directory (default: fixtures/lean/diff).",
    )
    parser.add_argument(
        "--corpus-dir",
        type=Path,
        action="append",
        default=[],
        help="External directory (or .lean file) to test; repeatable (replaces --fixtures-dir unless --include-curated is set).",
    )
    parser.add_argument(
        "--include-curated",
        action="store_true",
        help="Also include --fixtures-dir when --corpus-dir is specified.",
    )
    parser.add_argument(
        "--corpus-expect",
        choices=("auto", "pass", "reject", "reject-strict"),
        default="auto",
        help="Default expectation for --corpus-dir files (default: auto).",
    )
    parser.add_argument(
        "--lean-path",
        type=Path,
        action="append",
        default=[],
        help="Extra Lean import search directory (repeatable).",
    )
    parser.add_argument(
        "--allow-known",
        action="append",
        default=[],
        help="Path to xfail list file (JSON or newline-separated, non-.lean) or fixture id/path allowed as known P0 (repeatable).",
    )
    parser.add_argument(
        "--strict-compat",
        action="store_true",
        help="Exit non-zero if any COMPAT_GAP is present.",
    )
    parser.add_argument(
        "--exec",
        action="store_true",
        help="Compile and run executable fixtures (`dew lean -o` + guest run vs `lean --run` or `-- diff-exec-rc`).",
    )
    parser.add_argument(
        "--json",
        dest="json_out",
        type=str,
        default=None,
        help="Write structured JSON scoreboard to PATH (or `-` for stdout).",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=min(8, os.cpu_count() or 2),
        help="Parallel worker threads (default: min(8, cpu_count)).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Per-command timeout in seconds (default: 30).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run self-contained harness unit tests (oracle probe failures, unique root IDs, and ambiguous --allow-known rejection).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print per-file results for every fixture.",
    )
    return parser.parse_args(argv)


def _write_exec_stub(tmp: Path, stem: str, py_body: str) -> Path:
    py_file = tmp / f"{stem}.py"
    py_file.write_text(py_body, encoding="utf-8")
    if os.name == "nt":
        wrapper = tmp / f"{stem}.cmd"
        wrapper.write_text(f'@echo off\r\n"{sys.executable}" "{py_file}" %*\r\n', encoding="utf-8")
        return wrapper
    wrapper = tmp / f"{stem}.sh"
    wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{py_file}" "$@"\n', encoding="utf-8")
    wrapper.chmod(0o755)
    return wrapper


def _run_self_tests() -> int:
    with tempfile.TemporaryDirectory(prefix="dew-lean-diff-selftest-") as td:
        tmp = Path(td)
        dew_reject = _write_exec_stub(
            tmp,
            "dew_reject",
            "import sys\nsys.stderr.write('lean(cic): rejected\\n')\nsys.exit(4)\n",
        )
        dew_accept = _write_exec_stub(tmp, "dew_accept", "import sys\nsys.exit(0)\n")
        lean_broken = _write_exec_stub(
            tmp,
            "lean_broken",
            "import sys\nsys.stderr.write('error: no default toolchain configured\\n')\nsys.exit(1)\n",
        )
        lean_timeout = _write_exec_stub(
            tmp,
            "lean_timeout",
            "import time\ntime.sleep(5)\n",
        )
        lean_reject = _write_exec_stub(
            tmp,
            "lean_reject",
            "import sys\nif '--version' in sys.argv:\n    print('Lean (version 4.x-stub)')\n    sys.exit(0)\nsys.stderr.write('error: type mismatch\\n')\nsys.exit(1)\n",
        )

        # 1. Broken Lean installation (version probe exits non-zero) must fail setup (rc=2).
        valid_case = tmp / "valid_arith.lean"
        valid_case.write_text("theorem ok : 1 + 1 = 2 := rfl\n", encoding="utf-8")
        r_broken = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--lean",
                str(lean_broken),
                "--corpus-dir",
                str(valid_case),
                "--corpus-expect",
                "pass",
                "--strict-compat",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_broken.returncode != 2 or "version probe failed" not in r_broken.stderr:
            print(
                f"self-test failed (broken lean probe): expected rc=2, got rc={r_broken.returncode}\n"
                f"stdout={r_broken.stdout}\nstderr={r_broken.stderr}",
                file=sys.stderr,
            )
            return 1

        # 2. Timed-out Lean version probe must fail setup (rc=2).
        r_timeout = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--lean",
                str(lean_timeout),
                "--timeout",
                "0.3",
                "--corpus-dir",
                str(valid_case),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_timeout.returncode != 2 or "timed out" not in r_timeout.stderr:
            print(
                f"self-test failed (timed-out lean probe): expected rc=2, got rc={r_timeout.returncode}\n"
                f"stdout={r_timeout.stdout}\nstderr={r_timeout.stderr}",
                file=sys.stderr,
            )
            return 1

        # 3. Working oracle rejecting an invalid proof agrees with rejecting Dew (REJECT_AGREE, rc=0).
        bad_case = tmp / "bad_proof.lean"
        bad_case.write_text("theorem bad : False := sorry\n", encoding="utf-8")
        r_ok_rej = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--lean",
                str(lean_reject),
                "--corpus-dir",
                str(bad_case),
                "--corpus-expect",
                "reject",
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_ok_rej.returncode != 0:
            print(
                f"self-test failed (working oracle reject): expected rc=0, got rc={r_ok_rej.returncode}\n"
                f"stdout={r_ok_rej.stdout}\nstderr={r_ok_rej.stderr}",
                file=sys.stderr,
            )
            return 1
        rep_ok_rej = json.loads(r_ok_rej.stdout)
        if rep_ok_rej["counts"]["REJECT_AGREE"] != 1:
            print(f"self-test failed (working oracle reject counts): {rep_ok_rej['counts']}", file=sys.stderr)
            return 1

        # 4. Duplicate root basenames (a/fail and b/fail) get unique IDs; ambiguous --allow-known fails (rc=2);
        #    exact path allows only one and leaves the other as an unexpected failure (rc=1).
        root_a = tmp / "a" / "fail"
        root_b = tmp / "b" / "fail"
        root_a.mkdir(parents=True)
        root_b.mkdir(parents=True)
        file_a = root_a / "01_type_in_type.lean"
        file_b = root_b / "01_type_in_type.lean"
        file_a.write_text("theorem bad_a : False := by trivial\n", encoding="utf-8")
        file_b.write_text("theorem bad_b : False := by trivial\n", encoding="utf-8")

        base_dup_cmd = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--compiler",
            str(dew_accept),
            "--direct",
            "--mode",
            "dew-only",
            "--corpus-dir",
            str(root_a),
            "--corpus-dir",
            str(root_b),
            "--corpus-expect",
            "reject",
        ]

        for ambig in ("fail/01_type_in_type.lean", "01_type_in_type.lean"):
            r_amb = subprocess.run(
                [*base_dup_cmd, "--allow-known", ambig],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if r_amb.returncode != 2 or "ambiguous" not in r_amb.stderr:
                print(
                    f"self-test failed (ambiguous {ambig}): expected rc=2, got rc={r_amb.returncode}\n"
                    f"stdout={r_amb.stdout}\nstderr={r_amb.stderr}",
                    file=sys.stderr,
                )
                return 1

        r_exact_one = subprocess.run(
            [*base_dup_cmd, "--allow-known", "a/fail/01_type_in_type.lean", "--json", "-"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_exact_one.returncode != 1:
            print(
                f"self-test failed (exact one known): expected rc=1, got rc={r_exact_one.returncode}\n"
                f"stdout={r_exact_one.stdout}\nstderr={r_exact_one.stderr}",
                file=sys.stderr,
            )
            return 1
        rep_one = json.loads(r_exact_one.stdout)
        ids_seen = sorted(c["rel_id"] for c in rep_one["results"])
        if ids_seen != ["a/fail/01_type_in_type.lean", "b/fail/01_type_in_type.lean"]:
            print(f"self-test failed (unique IDs): got {ids_seen}", file=sys.stderr)
            return 1
        if rep_one["unexpected_p0_soundness_accept"] != 1 or rep_one["known_xfail_count"] != 1:
            print(f"self-test failed (one known / one unexpected): {rep_one}", file=sys.stderr)
            return 1

        r_exact_path = subprocess.run(
            [*base_dup_cmd, "--allow-known", str(file_a), "--json", "-"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_exact_path.returncode != 1:
            print(
                f"self-test failed (exact file path): expected rc=1, got rc={r_exact_path.returncode}\n"
                f"stdout={r_exact_path.stdout}\nstderr={r_exact_path.stderr}",
                file=sys.stderr,
            )
            return 1

        r_both = subprocess.run(
            [
                *base_dup_cmd,
                "--allow-known",
                "a/fail/01_type_in_type.lean",
                "--allow-known",
                "b/fail/01_type_in_type.lean",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_both.returncode != 0:
            print(
                f"self-test failed (both exact known): expected rc=0, got rc={r_both.returncode}\n"
                f"stdout={r_both.stdout}\nstderr={r_both.stderr}",
                file=sys.stderr,
            )
            return 1

        # 5. P1-1: --corpus-expect pass and -- diff-expect: pass must be enforced on --corpus-dir
        #    (in both dew-only and diff modes), and broken sysroot / rc>=126 must classify as ORACLE_ERROR.
        must_pass = tmp / "must_pass.lean"
        must_pass.write_text("theorem mp : 1 + 1 = 2 := rfl\n", encoding="utf-8")

        # 5a. dew-only --corpus-expect pass rejected by Dewdrop -> rc=1 (regression_error)
        r_dew_pass = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--mode",
                "dew-only",
                "--corpus-dir",
                str(must_pass),
                "--corpus-expect",
                "pass",
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_dew_pass.returncode != 1:
            print(
                f"self-test failed (dew-only corpus-expect pass): expected rc=1, got rc={r_dew_pass.returncode}\n"
                f"stdout={r_dew_pass.stdout}\nstderr={r_dew_pass.stderr}",
                file=sys.stderr,
            )
            return 1
        rep_dew_pass = json.loads(r_dew_pass.stdout)
        if rep_dew_pass["regression_error_count"] != 1:
            print(f"self-test failed (dew-only corpus-expect pass report): {rep_dew_pass}", file=sys.stderr)
            return 1

        # 5b. diff --corpus-expect pass --strict-compat with broken sysroot (version OK, file fails
        #     with missing Init/Prelude.olean) -> ORACLE_ERROR, rc=1 (NOT REJECT_AGREE rc=0).
        lean_bad_sysroot = _write_exec_stub(
            tmp,
            "lean_bad_sysroot",
            "import sys\n"
            "if '--version' in sys.argv:\n"
            "    print('Lean (version 4.x-stub)')\n"
            "    sys.exit(0)\n"
            "sys.stderr.write(\"error: object file '/bad/Init/Prelude.olean' does not exist\\n\")\n"
            "sys.exit(1)\n",
        )
        r_sysroot = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--lean",
                str(lean_bad_sysroot),
                "--corpus-dir",
                str(must_pass),
                "--corpus-expect",
                "pass",
                "--strict-compat",
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_sysroot.returncode != 1:
            print(
                f"self-test failed (broken sysroot corpus-expect pass): expected rc=1, got rc={r_sysroot.returncode}\n"
                f"stdout={r_sysroot.stdout}\nstderr={r_sysroot.stderr}",
                file=sys.stderr,
            )
            return 1
        rep_sysroot = json.loads(r_sysroot.stdout)
        if rep_sysroot["oracle_errors"] != 1 or rep_sysroot["counts"]["REJECT_AGREE"] != 0:
            print(f"self-test failed (broken sysroot counts): {rep_sysroot}", file=sys.stderr)
            return 1

        # 5c. diff --corpus-expect pass --strict-compat where Lean rejects ordinarily (rc=1)
        #     and Dewdrop also rejects -> manifest_error, rc=1 (NOT REJECT_AGREE rc=0).
        r_pass_rej = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--lean",
                str(lean_reject),
                "--corpus-dir",
                str(must_pass),
                "--corpus-expect",
                "pass",
                "--strict-compat",
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_pass_rej.returncode != 1:
            print(
                f"self-test failed (diff corpus-expect pass rejected): expected rc=1, got rc={r_pass_rej.returncode}\n"
                f"stdout={r_pass_rej.stdout}\nstderr={r_pass_rej.stderr}",
                file=sys.stderr,
            )
            return 1
        rep_pass_rej = json.loads(r_pass_rej.stdout)
        if rep_pass_rej["manifest_error_count"] != 1:
            print(f"self-test failed (diff corpus-expect pass manifest_err): {rep_pass_rej}", file=sys.stderr)
            return 1

        # 5d. External corpus file with `-- diff-expect: pass` header under default --corpus-expect auto
        hdr_pass = tmp / "hdr_pass.lean"
        hdr_pass.write_text("-- diff-expect: pass\ntheorem hp : 1 = 1 := rfl\n", encoding="utf-8")
        r_hdr_pass = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--mode",
                "dew-only",
                "--corpus-dir",
                str(hdr_pass),
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_hdr_pass.returncode != 1 or json.loads(r_hdr_pass.stdout)["regression_error_count"] != 1:
            print(
                f"self-test failed (header diff-expect: pass on corpus): rc={r_hdr_pass.returncode}\n"
                f"stdout={r_hdr_pass.stdout}\nstderr={r_hdr_pass.stderr}",
                file=sys.stderr,
            )
            return 1

        # 5e. lean <file> exiting 127 (wrapper exec failure) -> ORACLE_ERROR, rc=1
        lean_rc127 = _write_exec_stub(
            tmp,
            "lean_rc127",
            "import sys\n"
            "if '--version' in sys.argv:\n"
            "    print('Lean (version 4.x-stub)')\n"
            "    sys.exit(0)\n"
            "sys.exit(127)\n",
        )
        r_127 = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--lean",
                str(lean_rc127),
                "--corpus-dir",
                str(valid_case),
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_127.returncode != 1 or json.loads(r_127.stdout)["oracle_errors"] != 1:
            print(
                f"self-test failed (lean rc=127 oracle_error): rc={r_127.returncode}\n"
                f"stdout={r_127.stdout}\nstderr={r_127.stderr}",
                file=sys.stderr,
            )
            return 1

        # 6. P1-2a: --include-curated + external /other/fail + --allow-known fail/01_type_in_type.lean -> ambiguous rc=2
        mini_curated = tmp / "mini_curated"
        (mini_curated / "fail").mkdir(parents=True)
        (mini_curated / "fail" / "01_type_in_type.lean").write_text(
            "def bad_cur : Type := Type\n", encoding="utf-8"
        )
        other_fail = tmp / "other" / "fail"
        other_fail.mkdir(parents=True)
        (other_fail / "01_type_in_type.lean").write_text(
            "def bad_ext : Type := Type\n", encoding="utf-8"
        )
        r_cur_amb = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_accept),
                "--direct",
                "--mode",
                "dew-only",
                "--fixtures-dir",
                str(mini_curated),
                "--include-curated",
                "--corpus-dir",
                str(other_fail),
                "--corpus-expect",
                "reject",
                "--allow-known",
                "fail/01_type_in_type.lean",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_cur_amb.returncode != 2 or "ambiguous" not in r_cur_amb.stderr:
            print(
                f"self-test failed (curated + other/fail ambiguous): expected rc=2, got rc={r_cur_amb.returncode}\n"
                f"stdout={r_cur_amb.stdout}\nstderr={r_cur_amb.stderr}",
                file=sys.stderr,
            )
            return 1

        # Verify exact rel_ids are suffix-free: curated/fail/01_type_in_type.lean vs other/fail/01_type_in_type.lean
        r_cur_ids = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--mode",
                "dew-only",
                "--fixtures-dir",
                str(mini_curated),
                "--include-curated",
                "--corpus-dir",
                str(other_fail),
                "--corpus-expect",
                "reject",
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_cur_ids.returncode != 0:
            print(f"self-test failed (curated + other/fail ids): rc={r_cur_ids.returncode}\n{r_cur_ids.stderr}", file=sys.stderr)
            return 1
        cur_ext_ids = sorted(c["rel_id"] for c in json.loads(r_cur_ids.stdout)["results"])
        if cur_ext_ids != ["curated/fail/01_type_in_type.lean", "other/fail/01_type_in_type.lean"]:
            print(f"self-test failed (curated + other/fail disambiguated IDs): got {cur_ext_ids}", file=sys.stderr)
            return 1

        # 7. P1-2b: suite_a (contains fail/01_type_in_type.lean) + suite_b/fail (contains 01_type_in_type.lean)
        #    -> --allow-known fail/01_type_in_type.lean must fail as ambiguous (rc=2).
        suite_a = tmp / "suite_a"
        suite_b_fail = tmp / "suite_b" / "fail"
        (suite_a / "fail").mkdir(parents=True)
        suite_b_fail.mkdir(parents=True)
        (suite_a / "fail" / "01_type_in_type.lean").write_text("def a1 : Type := Type\n", encoding="utf-8")
        (suite_b_fail / "01_type_in_type.lean").write_text("def b1 : Type := Type\n", encoding="utf-8")
        r_ab_amb = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_accept),
                "--direct",
                "--mode",
                "dew-only",
                "--corpus-dir",
                str(suite_a),
                "--corpus-dir",
                str(suite_b_fail),
                "--corpus-expect",
                "reject",
                "--allow-known",
                "fail/01_type_in_type.lean",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_ab_amb.returncode != 2 or "ambiguous" not in r_ab_amb.stderr:
            print(
                f"self-test failed (suite_a + suite_b/fail ambiguous): expected rc=2, got rc={r_ab_amb.returncode}\n"
                f"stdout={r_ab_amb.stdout}\nstderr={r_ab_amb.stderr}",
                file=sys.stderr,
            )
            return 1

        # 8. P1-2c: x/suite_a (fail/01.lean) + y/suite_a/fail (01.lean) + z/other/fail (01.lean)
        #    -> all 3 rel_ids must be pairwise distinct and /-suffix-free (zero duplicate collision!).
        x_sa = tmp / "x" / "suite_a"
        y_saf = tmp / "y" / "suite_a" / "fail"
        z_of = tmp / "z" / "other" / "fail"
        (x_sa / "fail").mkdir(parents=True)
        y_saf.mkdir(parents=True)
        z_of.mkdir(parents=True)
        (x_sa / "fail" / "01.lean").write_text("theorem x1 : 1 = 1 := rfl\n", encoding="utf-8")
        (y_saf / "01.lean").write_text("theorem y1 : 1 = 1 := rfl\n", encoding="utf-8")
        (z_of / "01.lean").write_text("theorem z1 : 1 = 1 := rfl\n", encoding="utf-8")
        r_xyz = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_accept),
                "--direct",
                "--mode",
                "dew-only",
                "--corpus-dir",
                str(x_sa),
                "--corpus-dir",
                str(y_saf),
                "--corpus-dir",
                str(z_of),
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_xyz.returncode != 0:
            print(
                f"self-test failed (x/suite_a + y/suite_a/fail + z/other/fail): expected rc=0, got rc={r_xyz.returncode}\n"
                f"stdout={r_xyz.stdout}\nstderr={r_xyz.stderr}",
                file=sys.stderr,
            )
            return 1
        xyz_ids = sorted(c["rel_id"] for c in json.loads(r_xyz.stdout)["results"])
        if xyz_ids != ["other/fail/01.lean", "x/suite_a/fail/01.lean", "y/suite_a/fail/01.lean"]:
            print(f"self-test failed (3-root disambiguated IDs): got {xyz_ids}", file=sys.stderr)
            return 1

        # 9. P2-1: same-directory single-file roots use ~{n} fallback (no `#`), and text xfail comments
        #    strip only start-of-line or whitespace-preceded `#`.
        same_dir = tmp / "same_dir"
        same_dir.mkdir()
        sf1 = same_dir / "f1.lean"
        sf2 = same_dir / "f2.lean"
        sf1.write_text("theorem sf1 : False := by trivial\n", encoding="utf-8")
        sf2.write_text("theorem sf2 : False := by trivial\n", encoding="utf-8")
        r_same = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_reject),
                "--direct",
                "--mode",
                "dew-only",
                "--corpus-dir",
                str(sf1),
                "--corpus-dir",
                str(sf2),
                "--corpus-expect",
                "reject",
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_same.returncode != 0:
            print(f"self-test failed (same-dir single files): rc={r_same.returncode}\n{r_same.stderr}", file=sys.stderr)
            return 1
        same_ids = [c["rel_id"] for c in json.loads(r_same.stdout)["results"]]
        if len(set(same_ids)) != 2 or any("#" in sid for sid in same_ids) or not any("~1/" in sid for sid in same_ids):
            print(f"self-test failed (~n fallback IDs): got {same_ids}", file=sys.stderr)
            return 1
        xfail_txt = tmp / "known_tilde.txt"
        xfail_txt.write_text(
            f"# comment line\n{same_ids[0]}  # inline comment\n{same_ids[1]}\n",
            encoding="utf-8",
        )
        r_tilde_xf = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_accept),
                "--direct",
                "--mode",
                "dew-only",
                "--corpus-dir",
                str(sf1),
                "--corpus-dir",
                str(sf2),
                "--corpus-expect",
                "reject",
                "--allow-known",
                str(xfail_txt),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_tilde_xf.returncode != 0:
            print(
                f"self-test failed (~n text xfail list): expected rc=0, got rc={r_tilde_xf.returncode}\n"
                f"stdout={r_tilde_xf.stdout}\nstderr={r_tilde_xf.stderr}",
                file=sys.stderr,
            )
            return 1

        # 10. P2-2: non-executable binary & broken shebang exit cleanly with setup rc=2 (no traceback),
        #     and whitespace-only primary stream falls back to secondary stream.
        if os.name != "nt":
            noexec_lean = tmp / "noexec_lean"
            noexec_lean.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            noexec_lean.chmod(0o644)
            r_noexec = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--compiler",
                    str(dew_reject),
                    "--direct",
                    "--lean",
                    str(noexec_lean),
                    "--corpus-dir",
                    str(valid_case),
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if r_noexec.returncode != 2 or "Traceback" in r_noexec.stderr or "not executable" not in r_noexec.stderr:
                print(
                    f"self-test failed (non-exec lean): expected rc=2 without traceback, got rc={r_noexec.returncode}\n"
                    f"stderr={r_noexec.stderr}",
                    file=sys.stderr,
                )
                return 1

            bad_shebang = tmp / "bad_shebang_lean"
            bad_shebang.write_text("#!/nonexistent/interpreter_xyz\n", encoding="utf-8")
            bad_shebang.chmod(0o755)
            r_shebang = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--compiler",
                    str(dew_reject),
                    "--direct",
                    "--lean",
                    str(bad_shebang),
                    "--corpus-dir",
                    str(valid_case),
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if r_shebang.returncode != 2 or "Traceback" in r_shebang.stderr:
                print(
                    f"self-test failed (broken shebang lean): expected rc=2 without traceback, got rc={r_shebang.returncode}\n"
                    f"stderr={r_shebang.stderr}",
                    file=sys.stderr,
                )
                return 1

            bad_shebang_comp = tmp / "bad_shebang_comp"
            bad_shebang_comp.write_text("#!/nonexistent/interpreter_xyz\n", encoding="utf-8")
            bad_shebang_comp.chmod(0o755)
            r_comp_os = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--compiler",
                    str(bad_shebang_comp),
                    "--direct",
                    "--mode",
                    "dew-only",
                    "--corpus-dir",
                    str(valid_case),
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if r_comp_os.returncode != 2 or "Traceback" in r_comp_os.stderr:
                print(
                    f"self-test failed (broken shebang compiler): expected rc=2 without traceback, got rc={r_comp_os.returncode}\n"
                    f"stderr={r_comp_os.stderr}",
                    file=sys.stderr,
                )
                return 1

        if _pick_stream("   \n\t\n", "real diagnostic\n") != "real diagnostic\n":
            print("self-test failed (_pick_stream whitespace fallback)", file=sys.stderr)
            return 1

        # 11. P1 shim regression: multicall symlink shim (like mise/elan) must preserve its
        #     invocation name (`lean`) across --lean, $LEAN, and PATH, and non-Lean `--version`
        #     output must fail setup with rc=2.
        if os.name != "nt":
            shim_target = tmp / "fake_mise"
            shim_target.write_text(
                f"#!{sys.executable}\n"
                "from pathlib import Path\n"
                "import sys\n"
                "invoked = Path(sys.argv[0]).name\n"
                "if invoked == 'lean':\n"
                "    if '--version' in sys.argv:\n"
                "        print('Lean (version 4.37.0-shim-stub)')\n"
                "        sys.exit(0)\n"
                "    sys.exit(0)\n"
                "if '--version' in sys.argv:\n"
                "    print('mise 2026.1.0 linux-x64')\n"
                "    sys.exit(0)\n"
                "sys.stderr.write('mise: unknown command\\n')\n"
                "sys.exit(1)\n",
                encoding="utf-8",
            )
            shim_target.chmod(0o755)
            shim_dir = tmp / "shims"
            shim_dir.mkdir()
            lean_shim = shim_dir / "lean"
            os.symlink(shim_target, lean_shim)

            # 11a. Direct non-Lean binary (`fake_mise`) returns rc=0 with non-Lean banner -> rc=2.
            r_nonlean = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--compiler",
                    str(dew_reject),
                    "--direct",
                    "--lean",
                    str(shim_target),
                    "--corpus-dir",
                    str(valid_case),
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if r_nonlean.returncode != 2 or "non-Lean" not in r_nonlean.stderr:
                print(
                    f"self-test failed (non-Lean version banner): expected rc=2, got rc={r_nonlean.returncode}\n"
                    f"stdout={r_nonlean.stdout}\nstderr={r_nonlean.stderr}",
                    file=sys.stderr,
                )
                return 1

            # 11b. --lean <shim_dir>/lean, LEAN=<shim_dir>/lean, and PATH=<shim_dir>:... all preserve argv[0]='lean'.
            for mode_name, extra_args, extra_env in (
                ("--lean", ["--lean", str(lean_shim)], {}),
                ("LEAN env", [], {"LEAN": str(lean_shim)}),
                ("PATH", [], {"PATH": f"{shim_dir}{os.pathsep}{os.environ.get('PATH', '')}"}),
            ):
                env_shim = os.environ.copy()
                env_shim.pop("LEAN", None)
                env_shim.update(extra_env)
                r_shim = subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "--compiler",
                        str(dew_accept),
                        "--direct",
                        *extra_args,
                        "--corpus-dir",
                        str(valid_case),
                        "--json",
                        "-",
                    ],
                    env=env_shim,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                if r_shim.returncode != 0 or json.loads(r_shim.stdout)["counts"]["PASS_AGREE"] != 1:
                    print(
                        f"self-test failed (multicall shim via {mode_name}): rc={r_shim.returncode}\n"
                        f"stdout={r_shim.stdout}\nstderr={r_shim.stderr}",
                        file=sys.stderr,
                    )
                    return 1

        # 12. P2 --exec regression: ordinary high guest exit code (200) must NOT be classified
        #     as EXEC_TRAP, while real runtime stderr traps and POSIX signals still report EXEC_TRAP.
        exit200_case = tmp / "exit200.lean"
        exit200_case.write_text(
            "-- diff-exec: true\n"
            "-- diff-exec-rc: 200\n"
            "def main : IO UInt32 := pure 200\n",
            encoding="utf-8",
        )
        lean_exec200 = _write_exec_stub(
            tmp,
            "lean_exec200",
            "import sys\n"
            "if '--version' in sys.argv:\n"
            "    print('Lean (version 4.37.0-stub)')\n"
            "    sys.exit(0)\n"
            "if '--run' in sys.argv:\n"
            "    sys.exit(200)\n"
            "sys.exit(0)\n",
        )
        dew_exec200 = _write_exec_stub(
            tmp,
            "dew_exec200",
            "import os, sys\n"
            "from pathlib import Path\n"
            "if '-o' in sys.argv:\n"
            "    out = Path(sys.argv[sys.argv.index('-o') + 1])\n"
            "    if os.name == 'nt':\n"
            "        out.write_text('@echo off\\r\\nexit /b 200\\r\\n', encoding='utf-8')\n"
            "    else:\n"
            "        out.write_text('#!/bin/sh\\nexit 200\\n', encoding='utf-8')\n"
            "        out.chmod(0o755)\n"
            "sys.exit(0)\n",
        )
        for exec_mode, mode_args, expect_key in (
            ("diff", ["--lean", str(lean_exec200)], "EXEC_AGREE"),
            ("dew-only", ["--mode", "dew-only"], "EXEC_DEW_OK"),
        ):
            r_200 = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--compiler",
                    str(dew_accept),
                    "--dew",
                    str(dew_exec200),
                    *mode_args,
                    "--exec",
                    "--corpus-dir",
                    str(exit200_case),
                    "--json",
                    "-",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if r_200.returncode != 0:
                print(
                    f"self-test failed (exit 200 {exec_mode}): expected rc=0, got rc={r_200.returncode}\n"
                    f"stdout={r_200.stdout}\nstderr={r_200.stderr}",
                    file=sys.stderr,
                )
                return 1
            rep_200 = json.loads(r_200.stdout)
            if rep_200["exec_counts"].get(expect_key) != 1 or rep_200["exec_counts"].get("EXEC_TRAP", 0) != 0:
                print(f"self-test failed (exit 200 {exec_mode} counts): {rep_200['exec_counts']}", file=sys.stderr)
                return 1

        # Verify genuine guest stderr trap (rc=70 + "trap: ...") still fails as EXEC_TRAP.
        dew_exec_trap = _write_exec_stub(
            tmp,
            "dew_exec_trap",
            "import os, sys\n"
            "from pathlib import Path\n"
            "if '-o' in sys.argv:\n"
            "    out = Path(sys.argv[sys.argv.index('-o') + 1])\n"
            "    if os.name == 'nt':\n"
            "        out.write_text('@echo off\\r\\necho trap: division by zero 1>&2\\r\\nexit /b 70\\r\\n', encoding='utf-8')\n"
            "    else:\n"
            "        out.write_text('#!/bin/sh\\necho \"trap: division by zero\" >&2\\nexit 70\\n', encoding='utf-8')\n"
            "        out.chmod(0o755)\n"
            "sys.exit(0)\n",
        )
        r_gtrap = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--compiler",
                str(dew_accept),
                "--dew",
                str(dew_exec_trap),
                "--mode",
                "dew-only",
                "--exec",
                "--corpus-dir",
                str(exit200_case),
                "--json",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r_gtrap.returncode != 1 or json.loads(r_gtrap.stdout)["exec_counts"].get("EXEC_TRAP") != 1:
            print(
                f"self-test failed (real guest stderr trap): rc={r_gtrap.returncode}\n"
                f"stdout={r_gtrap.stdout}\nstderr={r_gtrap.stderr}",
                file=sys.stderr,
            )
            return 1

        if os.name != "nt":
            dew_exec_sig = _write_exec_stub(
                tmp,
                "dew_exec_sig",
                "import sys\n"
                "from pathlib import Path\n"
                "if '-o' in sys.argv:\n"
                "    out = Path(sys.argv[sys.argv.index('-o') + 1])\n"
                f"    out.write_text('#!{sys.executable}\\nimport os, signal\\nos.kill(os.getpid(), signal.SIGABRT)\\n', encoding='utf-8')\n"
                "    out.chmod(0o755)\n"
                "sys.exit(0)\n",
            )
            r_gsig = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--compiler",
                    str(dew_accept),
                    "--dew",
                    str(dew_exec_sig),
                    "--mode",
                    "dew-only",
                    "--exec",
                    "--corpus-dir",
                    str(exit200_case),
                    "--json",
                    "-",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if r_gsig.returncode != 1 or json.loads(r_gsig.stdout)["exec_counts"].get("EXEC_TRAP") != 1:
                print(
                    f"self-test failed (real guest signal trap): rc={r_gsig.returncode}\n"
                    f"stdout={r_gsig.stdout}\nstderr={r_gsig.stderr}",
                    file=sys.stderr,
                )
                return 1

    print(
        "check_lean_diff --self-test: PASSED "
        "(oracle probes/banner/sysroot/rc>=126, symlink shims, corpus-expect pass, multi-root suffix-free IDs, "
        "ambiguous --allow-known rejection, ~n fallback/comments, OSError/stream handling, and --exec exit 200/traps)"
    )
    return 0


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    if args.self_test:
        return _run_self_tests()

    compiler = _abs_exec_path(args.compiler)
    comp_err = _check_executable_file(compiler, "compiler")
    if comp_err:
        print(f"error: {comp_err}", file=sys.stderr)
        return 2

    dew: Path | None = None
    if not args.direct or args.exec:
        dew_cand = _abs_exec_path(args.dew)
        dew_err = _check_executable_file(dew_cand, "dew CLI")
        if dew_err:
            print(f"error: {dew_err}", file=sys.stderr)
            return 2
        dew = dew_cand

    lean_paths = [p.resolve() for p in args.lean_path]
    probe_env = _build_env(lean_paths)

    lean_bin: Path | None = None
    lean_version: str | None = None
    if args.mode == "diff":
        lean_bin, lean_err = _resolve_lean_binary(args.lean)
        if lean_bin is None:
            print(
                f"error: {lean_err}\n"
                "Install Lean 4 (for example via elan) and ensure `lean` is on PATH, pass `--lean /path/to/lean`,\n"
                "or run with `--mode dew-only` to check curated fixtures without an upstream Lean oracle.",
                file=sys.stderr,
            )
            return 2
        lean_exec_err = _check_executable_file(lean_bin, "upstream lean")
        if lean_exec_err:
            print(f"error: {lean_exec_err}", file=sys.stderr)
            return 2
        lean_version, probe_err = _probe_lean_oracle(lean_bin, args.timeout, env=probe_env)
        if lean_version is None:
            print(f"error: {probe_err}", file=sys.stderr)
            return 2

    specs: list[FixtureSpec] = []
    use_curated = (not args.corpus_dir) or args.include_curated
    if use_curated:
        fdir = args.fixtures_dir.resolve()
        if not fdir.is_dir():
            print(f"error: curated fixtures directory not found: {fdir}", file=sys.stderr)
            return 2
        prefix = "curated/" if args.corpus_dir else ""
        specs.extend(_discover_curated(fdir, prefix=prefix))

    resolved_corpora: list[Path] = []
    for cdir in args.corpus_dir:
        cpath = cdir.resolve()
        if not cpath.exists():
            print(f"error: corpus path not found: {cpath}", file=sys.stderr)
            return 2
        resolved_corpora.append(cpath)

    raw_corpus_specs = [_discover_corpus(cpath, args.corpus_expect, prefix="") for cpath in resolved_corpora]
    corpus_rels = [[s.rel_id for s in group] for group in raw_corpus_specs]
    curated_rel_ids = [s.rel_id for s in specs]
    corpus_prefixes = _assign_corpus_prefixes(
        resolved_corpora,
        corpus_rels,
        curated_rel_ids=curated_rel_ids,
        use_curated=use_curated,
    )
    for group, prefix in zip(raw_corpus_specs, corpus_prefixes):
        for s in group:
            specs.append(replace(s, rel_id=f"{prefix}{s.rel_id}") if prefix else s)

    if not specs:
        print("error: no .lean files found to test", file=sys.stderr)
        return 2

    seen_rel_ids: set[str] = set()
    for spec in specs:
        if spec.rel_id in seen_rel_ids:
            print(f"error: duplicate fixture ID discovered: {spec.rel_id}", file=sys.stderr)
            return 2
        seen_rel_ids.add(spec.rel_id)

    try:
        known_rules = _load_known_xfails(args.allow_known)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: failed to load --allow-known: {exc}", file=sys.stderr)
        return 2

    known_xfails, known_errs = _resolve_known_xfails(specs, known_rules)
    if known_errs:
        for err in known_errs:
            print(f"error: {err}", file=sys.stderr)
        return 2

    jobs = max(1, args.jobs)

    t0 = time.monotonic()
    if jobs == 1 or len(specs) == 1:
        results = [
            _evaluate_case(
                spec,
                mode=args.mode,
                lean_bin=lean_bin,
                compiler_bin=compiler,
                dew_bin=dew,
                direct=args.direct,
                lean_paths=lean_paths,
                timeout=args.timeout,
                known_xfails=known_xfails,
                run_exec=args.exec,
            )
            for spec in specs
        ]
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = [
                pool.submit(
                    _evaluate_case,
                    spec,
                    mode=args.mode,
                    lean_bin=lean_bin,
                    compiler_bin=compiler,
                    dew_bin=dew,
                    direct=args.direct,
                    lean_paths=lean_paths,
                    timeout=args.timeout,
                    known_xfails=known_xfails,
                    run_exec=args.exec,
                )
                for spec in specs
            ]
            results = [f.result() for f in futs]

    setup_errs = [r.setup_error for r in results if r.setup_error]
    if setup_errs:
        for err in dict.fromkeys(setup_errs):
            print(f"error: {err}", file=sys.stderr)
        return 2

    elapsed_s = time.monotonic() - t0
    report = _build_report(
        results,
        mode=args.mode,
        lean_version=lean_version,
        elapsed_s=elapsed_s,
        strict_compat=args.strict_compat,
        run_exec=args.exec,
    )

    if args.json_out == "-":
        print(json.dumps(report, indent=2))
    else:
        _print_scoreboard(report, results, verbose=args.verbose)
        if args.json_out:
            out_path = Path(args.json_out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
