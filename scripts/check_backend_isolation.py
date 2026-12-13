#!/usr/bin/env python3
"""Enforce cross-backend isolation boundaries in self_host/."""

from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SELF_HOST = ROOT / "self_host"
SOURCES_TXT = SELF_HOST / "sources.txt"

TARGET_PATTERNS: dict[str, re.Pattern[str]] = {
    "x86": re.compile(r"\b(?:x86_|X86_)[A-Za-z0-9_]*\b"),
    "rv": re.compile(r"\b(?:rv_|RV_|rv64_|RV64_)[A-Za-z0-9_]*\b"),
    "arm": re.compile(r"\b(?:arm_|ARM_|a64_|A64_|aarch64_|AARCH64_)[A-Za-z0-9_]*\b"),
}

RC_PATTERNS: dict[str, re.Pattern[str]] = {
    "x86": re.compile(r"\b(?:x86_rc_|X86_RC_)[A-Za-z0-9_]*\b"),
    "rv": re.compile(r"\b(?:rv_rc_|rv64_rc_|RV_RC_|RV64_RC_)[A-Za-z0-9_]*\b"),
    "arm": re.compile(r"\b(?:arm_rc_|a64_rc_|ARM_RC_|A64_RC_)[A-Za-z0-9_]*\b"),
}

SSA_OPT_FORBIDDEN_RC_CONST = re.compile(
    r"\b(?:X86_RC_|RV_RC_|RV64_RC_|A64_RC_|ARM_RC_)[A-Za-z0-9_]*\b"
)

# Shrink-only allowlist of legacy shared SSA pattern matchers still referenced
# across RV64/AArch64 files. X86 backend files (x86.dew, x86_schedule.dew,
# native_x86.dew, x86_backward.dew) and low-level target encoders (x86.dew,
# riscv64.dew, aarch64.dew) intentionally have ZERO allowlisted entries.
#
# Adding a new cross-backend reference fails the check; removing one also fails
# until the stale entry is removed here so the boundary can only tighten.
LEGACY_CROSS_BACKEND_ALLOWLIST: dict[tuple[str, str], set[str]] = {
    ("native_rv64.dew", "x86"): {
        "x86_base_unclobbered",
        "x86_bswap32_info",
        "x86_ctz64_info",
        "x86_popcnt64_info",
        "x86_raw_disp_info",
        "x86_rotate_info",
        "x86_swar_lane_info",
        "x86_u32_to_f64_info",
    },
    ("rv64_vec_loops.dew", "x86"): {
        "x86_vec_loop_entry_ok",
        "x86_vec_meta",
    },
    ("rv64_vec_loops.dew", "arm"): {
        "arm_vl_classify_map_op",
        "arm_vl_is_inv_or_phi",
        "arm_vl_parse_stream",
        "arm_vl_unwrap_fp",
    },
    ("native_aarch64.dew", "x86"): {
        "x86_bswap32_info",
        "x86_ctz64_info",
        "x86_popcnt64_info",
        "x86_raw_disp_info",
        "x86_raw_idx_parts",
        "x86_raw_idx_scale",
        "x86_rotate_info",
        "x86_swar_lane_info",
        "x86_u32_to_f64_info",
        "x86_vgp_crosses_call",
        "x86_widen_interval_end",
    },
    ("native_aarch64.dew", "rv"): {
        "rv_bitnot_info",
        "rv_range_cmp_parse",
        "rv_range_match_pair",
        "rv_thread_block",
    },
    ("aarch64_vec_loops.dew", "x86"): {
        "x86_aff_inv_ok",
        "x86_dp_is_sub_one",
        "x86_dp_parse_pat_idx",
        "x86_u8_phi_single_edge",
        "x86_u8_skip_entry_ok",
        "x86_u8_skip_match_fast_arm",
        "x86_u8_strip_u8_widen",
        "x86_vec_add_const",
        "x86_vec_find_act_pi",
        "x86_vec_loop_entry_ok",
        "x86_vec_meta",
        "x86_vec_parse_affine_addr",
        "x86_vec_valid_u32_inv",
        "x86_vec_valid_u8_inv",
    },
}


def strip_comments_and_strings(source: str) -> str:
    """Replace Dew comments and string/char literals with spaces, preserving newlines."""
    out: list[str] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            out.append("  ")
            i += 2
            while i < n and source[i] != "\n":
                out.append(" ")
                i += 1
        elif ch == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n:
                if source[i] == "*" and i + 1 < n and source[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if source[i] == "\n" else " ")
                i += 1
        elif ch == '"' or (
            ch in ("b", "w")
            and nxt == '"'
            and (i == 0 or not (source[i - 1].isalnum() or source[i - 1] == "_"))
        ):
            if ch in ("b", "w"):
                out.append("  ")
                i += 2
            else:
                out.append(" ")
                i += 1
            while i < n:
                c = source[i]
                if c == "\\" and i + 1 < n:
                    out.append(" ")
                    out.append("\n" if source[i + 1] == "\n" else " ")
                    i += 2
                elif c == '"':
                    out.append(" ")
                    i += 1
                    break
                else:
                    out.append("\n" if c == "\n" else " ")
                    i += 1
        elif ch == "'":
            out.append(" ")
            i += 1
            while i < n:
                c = source[i]
                if c == "\\" and i + 1 < n:
                    out.append(" ")
                    out.append("\n" if source[i + 1] == "\n" else " ")
                    i += 2
                elif c == "'":
                    out.append(" ")
                    i += 1
                    break
                else:
                    out.append("\n" if c == "\n" else " ")
                    i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def classify_backend_file(filename: str) -> str | None:
    if filename.startswith(("x86", "native_x86")):
        return "x86"
    if filename.startswith(("riscv64", "riscv_", "rv64", "rv_", "native_rv")):
        return "rv"
    if filename.startswith(("aarch64", "a64", "arm_", "native_aarch64", "native_arm")):
        return "arm"
    return None


def load_self_host_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for raw in SOURCES_TXT.read_text(encoding="utf-8").splitlines():
        name = raw.strip()
        if not name or name.startswith("#"):
            continue
        files.append(SELF_HOST / name)
    return files


def check_native_rc_clear_no_raw_indices(stripped_ssa_opt: str) -> list[str]:
    errors: list[str] = []
    lines = stripped_ssa_opt.splitlines()
    found_fn = False
    in_fn = False
    seen_open_brace = False
    depth = 0
    for lineno, line in enumerate(lines, 1):
        if not in_fn:
            if not re.match(r"^\s*fn\s+native_rc_clear\b", line):
                continue
            found_fn = True
            in_fn = True
            seen_open_brace = False
            depth = 0
        if "{" in line:
            seen_open_brace = True
        if seen_open_brace and re.search(r"\brc\s*\[", line):
            errors.append(
                f"self_host/native_ssa_opt.dew:{lineno}: native_rc_clear must delegate to target-owned helpers, not index rc[...]"
            )
        depth += line.count("{") - line.count("}")
        if seen_open_brace and depth <= 0:
            in_fn = False
    if not found_fn:
        errors.append(
            "self_host/native_ssa_opt.dew: expected fn native_rc_clear definition was not found"
        )
    return errors


def main() -> int:
    errors: list[str] = []
    backend_files_checked = 0
    visited_allowlist_keys: set[tuple[str, str]] = set()

    for path in load_self_host_files():
        rel = path.relative_to(ROOT).as_posix()
        raw = path.read_text(encoding="utf-8")
        stripped = strip_comments_and_strings(raw)

        # Retired cross-backend constant must never reappear anywhere in self_host/.
        for lineno, line in enumerate(stripped.splitlines(), 1):
            if re.search(r"\bX86_RC_RV_VGP_MASK\b", line):
                errors.append(f"{rel}:{lineno}: retired cross-backend symbol X86_RC_RV_VGP_MASK")

        if path.name == "native_ssa_opt.dew":
            for lineno, line in enumerate(stripped.splitlines(), 1):
                for m in SSA_OPT_FORBIDDEN_RC_CONST.finditer(line):
                    errors.append(
                        f"{rel}:{lineno}: native_ssa_opt.dew must not reference backend RC constant {m.group(0)}"
                    )
            errors.extend(check_native_rc_clear_no_raw_indices(stripped))
            continue

        if path.name in ("vec_loop_plan.dew", "vec_idioms.dew"):
            for target_name, pat in TARGET_PATTERNS.items():
                for lineno, line in enumerate(stripped.splitlines(), 1):
                    for m in pat.finditer(line):
                        errors.append(
                            f"{rel}:{lineno}: mid-end {path.name} must not reference {target_name} backend symbol {m.group(0)}"
                        )
            continue

        owner = classify_backend_file(path.name)
        if owner is None:
            continue
        backend_files_checked += 1

        for other, pat in TARGET_PATTERNS.items():
            if other == owner:
                continue
            key = (path.name, other)
            visited_allowlist_keys.add(key)
            rc_pat = RC_PATTERNS[other]
            allowed = LEGACY_CROSS_BACKEND_ALLOWLIST.get(key, set())
            seen_allowed: set[str] = set()
            for lineno, line in enumerate(stripped.splitlines(), 1):
                for m in pat.finditer(line):
                    sym = m.group(0)
                    if rc_pat.fullmatch(sym):
                        errors.append(
                            f"{rel}:{lineno}: {owner} backend must not reference {other} RC symbol {sym}"
                        )
                    elif sym in allowed:
                        seen_allowed.add(sym)
                    else:
                        errors.append(
                            f"{rel}:{lineno}: {owner} backend must not reference {other} symbol {sym}"
                        )
            stale = sorted(allowed - seen_allowed)
            for sym in stale:
                errors.append(
                    f"scripts/check_backend_isolation.py: stale allowlist entry ({path.name}, {other}): {sym}"
                )

    for key in sorted(set(LEGACY_CROSS_BACKEND_ALLOWLIST) - visited_allowlist_keys):
        errors.append(
            f"scripts/check_backend_isolation.py: orphaned allowlist key ({key[0]}, {key[1]}) not matched in self_host/sources.txt"
        )

    if errors:
        print("Backend isolation check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  {err}", file=sys.stderr)
        return 1

    print(
        f"backend isolation check passed: {backend_files_checked} backend files checked, 0 violations"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
