#!/usr/bin/env python3
"""IR schema integrity & raw-numeric comparison ratchet lint for self_host/.

Checks two invariants:
1. Single source of truth: `self_host/00_schema/ir_opcodes.dew` is in `self_host/sources.txt`,
   defines all required IR/module schema families (`OP_*`, `TY_*`, `TAPE_FLAG_*`,
   `MOD_FN_*`, `MOD_KIND_*`, `MOD_INFO_*`, `HOME_*`, `FIXUP_KIND_*`,
   `GUARD_REASON_*`, `SVC_*`, `PROBE_STRIDE`, `FAST_PUSH_STRIDE`), and no other
   `self_host/**/*.dew` file defines duplicate `const` declarations with those
   canonical prefixes.
2. Raw numeric comparison ratchet: detects raw numeric comparisons against:
   - `tape[row]` (opcode word, including `0` for `OP_CONST`, excluding header `tape[0..6]`)
   - `tape[row + 6]` (type word, non-zero literals to avoid `OP_EDGE` null-phi `== 0`)
   - `module[fn + N]` (raw numeric offset or raw numeric value on `MOD_FN_KIND`/`MOD_FN_RETURN_TYPE`)
   Legacy counts per file are capped in `scripts/ir_schema_baseline.json`.
   Any increase above a file's cap (or any occurrence in an unlisted file) fails.
   Use `--ratchet` after cleaning up legacy sites to lower baseline caps.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELF_HOST = ROOT / "self_host"
SCHEMA_FILE = SELF_HOST / "00_schema" / "ir_opcodes.dew"
SOURCES_FILE = SELF_HOST / "sources.txt"
BASELINE_FILE = ROOT / "scripts" / "ir_schema_baseline.json"

CATEGORIES = ("tape_op", "tape_ty", "module_field")

REQUIRED_SCHEMA_PREFIXES = (
    "OP_",
    "TY_",
    "TAPE_FLAG_",
    "MOD_FN_",
    "MOD_KIND_",
    "MOD_INFO_",
    "HOME_",
    "FIXUP_KIND_",
    "GUARD_REASON_",
    "SVC_",
)

REQUIRED_EXACT_CONSTS = (
    "PROBE_STRIDE",
    "FAST_PUSH_STRIDE",
)

EXCLUSIVE_SCHEMA_RE = re.compile(
    r"^\s*const\s+("
    r"OP_|TY_|TAPE_FLAG_|MOD_FN_|MOD_KIND_|MOD_INFO_|HOME_|FIXUP_KIND_|GUARD_REASON_|SVC_|"
    r"PROBE_STRIDE\b|FAST_PUSH_STRIDE\b"
    r")[A-Za-z0-9_]*"
)

CONST_DEF_RE = re.compile(r"^\s*const\s+([A-Za-z_][A-Za-z0-9_]*)\s*:")

NUM_LITERAL_BODY = r"(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|[0-9][0-9_]*)"
NUM_SUFFIX = r"(?:u32|i32|u64|i64|u8|i8|u16|i16|usize|isize)?"
RHS_NUM_RE = re.compile(rf"^({NUM_LITERAL_BODY}){NUM_SUFFIX}\b")
LHS_NUM_RE = re.compile(rf"(?:^|[^A-Za-z0-9_])({NUM_LITERAL_BODY}){NUM_SUFFIX}$")
LHS_KW_BOUNDARY_RE = re.compile(r"(?:^|[^A-Za-z0-9_])(?:if|while|return|let|var|else)$")
INDEX_ACCESS_RE = re.compile(r"\b(tape|module)\s*\[")
PURE_INT_RE = re.compile(r"^\d+(?:u32)?$")
PLUS_INT_RE = re.compile(r"^(\d+)(?:u32)?$")
NAMED_MOD_ENUM_OFFSET_RE = re.compile(
    r"^(?:MOD_FN_KIND|MOD_ROW_KIND|MOD_FN_RETURN_TYPE|MOD_ROW_RETURN_TYPE)$"
)

CMP_OPS = ("==", "!=", "<=", ">=", "<", ">")


def strip_comments_and_strings(src: str) -> str:
    """Replace // comments, /* */ comments, and string/char literal bodies with spaces, preserving newlines."""
    out: list[str] = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            while i < n and src[i] != "\n":
                out.append(" ")
                i += 1
        elif c == "/" and i + 1 < n and src[i + 1] == "*":
            out.append("  ")
            i += 2
            while i < n:
                if src[i] == "*" and i + 1 < n and src[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if src[i] == "\n" else " ")
                i += 1
        elif c in ('"', "'"):
            q = c
            out.append(" ")
            i += 1
            while i < n:
                if src[i] == "\\" and i + 1 < n:
                    out.append(" ")
                    out.append("\n" if src[i + 1] == "\n" else " ")
                    i += 2
                    continue
                if src[i] == q:
                    out.append(" ")
                    i += 1
                    break
                out.append("\n" if src[i] == "\n" else " ")
                i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def find_balanced_bracket(text: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(text)):
        ch = text[i]
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return i
    return -1


def parse_int_literal(token: str) -> int:
    clean = token.replace("_", "")
    low = clean.lower()
    if low.startswith("0x"):
        return int(clean, 16)
    if low.startswith("0b"):
        return int(clean, 2)
    return int(clean, 10)


def is_valid_lhs_boundary(before_num: str) -> bool:
    """Return True if a numeric literal on the LHS of a comparison is standalone (not part of a compound expr)."""
    s = before_num.rstrip()
    if not s:
        return True
    if s.endswith(("&&", "||", "=>")):
        return True
    if s[-1] in "({[,;:!=":
        return True
    return LHS_KW_BOUNDARY_RE.search(s) is not None


def split_top_level_last_add(expr: str) -> tuple[str | None, str | None]:
    """If expr has a top-level `+` or `-` as its last additive op, return (op, rhs)."""
    expr = expr.strip()
    depth = 0
    last_op: str | None = None
    last_pos = -1
    for i, ch in enumerate(expr):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif depth == 0 and ch in "+-":
            last_op = ch
            last_pos = i
    if last_pos <= 0:
        return None, None
    return last_op, expr[last_pos + 1 :].strip()


def match_numeric_comparison(clean: str, start_idx: int, close_idx: int) -> int | None:
    """If clean[start_idx:close_idx+1] is compared to a numeric literal, return its integer value."""
    after = clean[close_idx + 1 :].lstrip()
    for op in CMP_OPS:
        if after.startswith(op):
            rest = after[len(op) :]
            if op in ("<", ">") and (rest.startswith(op) or rest.startswith("=")):
                continue
            m = RHS_NUM_RE.match(rest.lstrip())
            if m:
                return parse_int_literal(m.group(1))
            break

    before = clean[:start_idx].rstrip()
    for op in CMP_OPS:
        if before.endswith(op):
            prefix = before[: -len(op)]
            if op in ("<", ">") and prefix.endswith(op):
                continue
            if op == ">" and prefix.endswith("="):
                continue
            lhs = prefix.rstrip()
            m = LHS_NUM_RE.search(lhs)
            if m and is_valid_lhs_boundary(lhs[: m.start(1)]):
                return parse_int_literal(m.group(1))
            break

    return None


def scan_source(raw: str) -> dict[str, list[tuple[int, str]]]:
    """Return {category: [(lineno, stripped_line), ...]} for raw numeric comparisons."""
    clean = strip_comments_and_strings(raw)
    lines = raw.splitlines()
    hits: dict[str, list[tuple[int, str]]] = {cat: [] for cat in CATEGORIES}

    for m in INDEX_ACCESS_RE.finditer(clean):
        arr = m.group(1)
        open_idx = m.end() - 1
        close_idx = find_balanced_bracket(clean, open_idx)
        if close_idx == -1:
            continue
        inner = clean[open_idx + 1 : close_idx].strip()
        num_val = match_numeric_comparison(clean, m.start(), close_idx)
        if num_val is None:
            continue

        cat: str | None = None
        if arr == "tape":
            if PURE_INT_RE.fullmatch(inner):
                continue
            op, rhs = split_top_level_last_add(inner)
            if op == "+" and rhs is not None:
                pm = PLUS_INT_RE.fullmatch(rhs)
                if pm:
                    off = int(pm.group(1))
                    if off % 7 == 6:
                        if num_val != 0:
                            cat = "tape_ty"
                    elif off % 7 == 0:
                        cat = "tape_op"
                # Named offset like `row + OFFSET` is not flagged here.
            elif op == "-" and rhs is not None:
                pm = PLUS_INT_RE.fullmatch(rhs)
                if pm:
                    off = int(pm.group(1))
                    if off % 7 == 0:
                        cat = "tape_op"
                    elif off % 7 == 1 and num_val != 0:
                        cat = "tape_ty"
            else:
                cat = "tape_op"
        else:
            op, rhs = split_top_level_last_add(inner)
            if op == "+" and rhs is not None:
                if PLUS_INT_RE.fullmatch(rhs) or NAMED_MOD_ENUM_OFFSET_RE.fullmatch(rhs):
                    cat = "module_field"

        if cat is not None:
            lineno = clean.count("\n", 0, m.start()) + 1
            snippet = lines[lineno - 1].strip() if 0 <= lineno - 1 < len(lines) else ""
            hits[cat].append((lineno, snippet))

    return hits


def check_schema_integrity() -> list[str]:
    errors: list[str] = []
    if not SCHEMA_FILE.exists():
        return [f"missing schema file: {SCHEMA_FILE}"]
    if not SOURCES_FILE.exists():
        return [f"missing sources manifest: {SOURCES_FILE}"]

    sources = [line.strip() for line in SOURCES_FILE.read_text(encoding="utf-8").splitlines() if line.strip() and not line.strip().startswith("#")]
    if "00_schema/ir_opcodes.dew" not in sources:
        errors.append("self_host/sources.txt does not list 00_schema/ir_opcodes.dew")

    schema_text = strip_comments_and_strings(SCHEMA_FILE.read_text(encoding="utf-8"))
    defined: set[str] = set()
    for line in schema_text.splitlines():
        m = CONST_DEF_RE.match(line)
        if m:
            name = m.group(1)
            if name in defined:
                errors.append(f"duplicate const `{name}` inside self_host/00_schema/ir_opcodes.dew")
            defined.add(name)

    for prefix in REQUIRED_SCHEMA_PREFIXES:
        if not any(name.startswith(prefix) for name in defined):
            errors.append(f"self_host/00_schema/ir_opcodes.dew defines no `{prefix}*` constants")
    for exact in REQUIRED_EXACT_CONSTS:
        if exact not in defined:
            errors.append(f"self_host/00_schema/ir_opcodes.dew is missing required constant `{exact}`")

    for path in sorted(SELF_HOST.rglob("*.dew")):
        if path == SCHEMA_FILE:
            continue
        clean = strip_comments_and_strings(path.read_text(encoding="utf-8"))
        for lineno, line in enumerate(clean.splitlines(), 1):
            m = EXCLUSIVE_SCHEMA_RE.match(line)
            if m:
                rel = path.relative_to(ROOT).as_posix()
                errors.append(
                    f"{rel}:{lineno}: schema constant `{m.group(0).strip()}` must live in self_host/00_schema/ir_opcodes.dew"
                )

    return errors


def run_self_tests() -> None:
    positive = "\n".join(
        [
            "if tape[row] == 4 { }",
            "if tape[row] != 0 { }",
            "if 0X10 == tape[scan] { }",
            "if tape[row - 7] == 27 { }",
            "if tape[row] ==\n    4 { }",
            "if tape[row]\n    == 4 { }",
            "if tape[row + 6] == 5 { }",
            "if 10 != tape[val + 6] { }",
            "if tape[row + 13] == 5 { }",
            "if tape[row - 1] == 5 { }",
            "if module[fn + 3] == 2 { }",
            "if module[fn + 18] != 10 { }",
            "if module[fn + MOD_FN_KIND] == 2 { }",
            "if 2 == module[fn + 3] { }",
            "let ok = 4 == tape[row];",
            "if a && 4 == tape[row] { }",
        ]
    )
    hits = scan_source(positive)
    assert len(hits["tape_op"]) == 8, f"expected 8 tape_op hits, got {hits['tape_op']}"
    assert len(hits["tape_ty"]) == 4, f"expected 4 tape_ty hits, got {hits['tape_ty']}"
    assert len(hits["module_field"]) == 4, f"expected 4 module_field hits, got {hits['module_field']}"

    negative = "\n".join(
        [
            "// tape[row] == 4 && tape[row + 6] == 5 && module[fn + 3] == 2",
            "/* tape[row] == 16 */",
            'let s = "tape[row] == 4 module[fn + 3] == 2";',
            "if tape[0] == 1 || tape[6] == 0 { }",
            "if tape[row + 1] == 0 || tape[row + 3] != 0 { }",
            "if tape[row] == OP_CALL && tape[row + 6] == TY_BOOL { }",
            "if tape[edge + 6] == 0 { }",
            "if module[fn + MOD_FN_KIND] == MOD_KIND_EXTERN { }",
            "if module[fn + MOD_FN_CALLS_HEAD] != 0 { }",
            "if (tape[row] << 1) == 8 { }",
            "if x + 1 == tape[row] { }",
            "if (count + 1) * 2 > module[info + 40] { }",
            "if pair.0 == tape[row] { }",
            "if 1.5 == tape[row] { }",
            "if mask & 1 == tape[row] { }",
        ]
    )
    nhits = scan_source(negative)
    for cat in CATEGORIES:
        assert not nhits[cat], f"unexpected false positive in {cat}: {nhits[cat]}"


def scan_all_self_host() -> tuple[dict[str, dict[str, int]], dict[str, dict[str, list[tuple[int, str]]]]]:
    counts: dict[str, dict[str, int]] = {}
    details: dict[str, dict[str, list[tuple[int, str]]]] = {}
    for path in sorted(SELF_HOST.rglob("*.dew")):
        rel = path.relative_to(ROOT).as_posix()
        hits = scan_source(path.read_text(encoding="utf-8"))
        fc = {cat: len(hits[cat]) for cat in CATEGORIES}
        if any(fc.values()):
            counts[rel] = fc
            details[rel] = hits
    return counts, details


def main() -> int:
    parser = argparse.ArgumentParser(description="Check self_host IR schema integrity and raw numeric comparisons.")
    parser.add_argument(
        "--ratchet",
        action="store_true",
        help="Lower caps in scripts/ir_schema_baseline.json where current counts dropped (never raises caps).",
    )
    parser.add_argument(
        "--init-baseline",
        action="store_true",
        help="Write current counts as scripts/ir_schema_baseline.json (only for initial bootstrap).",
    )
    args = parser.parse_args()

    run_self_tests()

    schema_errors = check_schema_integrity()
    if schema_errors:
        print("IR schema integrity errors:", file=sys.stderr)
        for err in schema_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    counts, details = scan_all_self_host()

    if args.init_baseline:
        BASELINE_FILE.write_text(json.dumps(counts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        totals = {cat: sum(v[cat] for v in counts.values()) for cat in CATEGORIES}
        print(f"wrote {BASELINE_FILE.relative_to(ROOT)} (files={len(counts)}, totals={totals})")
        return 0

    if not BASELINE_FILE.exists():
        print(f"missing baseline file: {BASELINE_FILE}", file=sys.stderr)
        return 1

    baseline: dict[str, dict[str, int]] = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
    failures: list[str] = []
    ratchet_savings: dict[str, int] = {cat: 0 for cat in CATEGORIES}
    updated_baseline: dict[str, dict[str, int]] = {}

    all_files = sorted(set(baseline.keys()) | set(counts.keys()))
    for rel in all_files:
        cur = counts.get(rel, {cat: 0 for cat in CATEGORIES})
        cap = baseline.get(rel, {cat: 0 for cat in CATEGORIES})
        new_cap: dict[str, int] = {}
        for cat in CATEGORIES:
            c_val = cur.get(cat, 0)
            b_val = cap.get(cat, 0)
            if c_val > b_val:
                failures.append(
                    f"{rel}: `{cat}` increased from baseline cap {b_val} to {c_val} "
                    f"(use named constants from self_host/00_schema/ir_opcodes.dew)"
                )
                for lineno, snippet in details.get(rel, {}).get(cat, []):
                    failures.append(f"    {rel}:{lineno}: {snippet}")
            elif c_val < b_val:
                ratchet_savings[cat] += b_val - c_val
            new_cap[cat] = min(c_val, b_val)
        if any(new_cap.values()):
            updated_baseline[rel] = new_cap

    if failures:
        print("Raw numeric IR/module comparison lint FAILED:", file=sys.stderr)
        for line in failures:
            print(line, file=sys.stderr)
        return 1

    if args.ratchet and any(ratchet_savings.values()):
        BASELINE_FILE.write_text(json.dumps(updated_baseline, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"ratcheted {BASELINE_FILE.relative_to(ROOT)} down by {ratchet_savings}")

    totals = {cat: sum(v[cat] for v in counts.values()) for cat in CATEGORIES}
    cap_totals = {cat: sum(v.get(cat, 0) for v in baseline.values()) for cat in CATEGORIES}
    print(
        f"ir-schema ok: self_host/00_schema/ir_opcodes.dew verified; "
        f"raw-numeric counts tape_op={totals['tape_op']}/{cap_totals['tape_op']}, "
        f"tape_ty={totals['tape_ty']}/{cap_totals['tape_ty']}, "
        f"module_field={totals['module_field']}/{cap_totals['module_field']}"
    )
    if not args.ratchet and any(ratchet_savings.values()):
        print(
            f"  tip: counts dropped below cap by {ratchet_savings}; "
            f"run `python3 scripts/check_ir_schema.py --ratchet` to tighten caps."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
