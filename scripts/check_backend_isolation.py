#!/usr/bin/env python3
"""Enforce cross-backend isolation boundaries in self_host/."""

from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SELF_HOST = ROOT / "self_host"
SOURCES_TXT = SELF_HOST / "sources.txt"

_SCRIPTS_DIR = str(pathlib.Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from check_common import strip_comments_and_strings  # noqa: E402

TARGET_PATTERNS: dict[str, re.Pattern[str]] = {
    "x86": re.compile(r"\b(?:x86_|X86_)[A-Za-z0-9_]*\b"),
    "rv": re.compile(r"\b(?:rv_|RV_|rv64_|RV64_)[A-Za-z0-9_]*\b"),
    "arm": re.compile(r"\b(?:arm_|ARM_|a64_|A64_|aarch64_|AARCH64_)[A-Za-z0-9_]*\b"),
    "wasm": re.compile(r"\b(?:wasm_|WASM_)[A-Za-z0-9_]*\b"),
}

RC_PATTERNS: dict[str, re.Pattern[str]] = {
    "x86": re.compile(r"\b(?:x86_rc_|X86_RC_)[A-Za-z0-9_]*\b"),
    "rv": re.compile(r"\b(?:rv_rc_|rv64_rc_|RV_RC_|RV64_RC_)[A-Za-z0-9_]*\b"),
    "arm": re.compile(r"\b(?:arm_rc_|a64_rc_|ARM_RC_|A64_RC_)[A-Za-z0-9_]*\b"),
    "wasm": re.compile(r"\b(?:wasm_rc_|WASM_RC_)[A-Za-z0-9_]*\b"),
}

SSA_OPT_FORBIDDEN_RC_CONST = re.compile(
    r"\b(?:X86_RC_|RV_RC_|RV64_RC_|A64_RC_|ARM_RC_|WASM_RC_)[A-Za-z0-9_]*\b"
)

# Shrink-only allowlist of legacy backend-prefixed symbols (and match-arm locals)
# remaining in mid-end `native_ssa_opt.dew`. Adding a new backend reference or
# leaving a stale entry here fails the check.
LEGACY_SSA_OPT_ALLOWLIST: dict[str, set[str]] = {
    "x86": {
        "X86_NON_SHRINK_SVC_ALLOW_MASK",
        "x86_base_home_unwritten",
        "x86_base_unclobbered",
        "x86_find_action",
        "x86_known_idx_piece_v3",
        "x86_known_idx_simple",
        "x86_u32_add_no_wrap",
        "x86_u32_const_upper_term",
        "x86_u32_sub_no_underflow",
    },
    "arm": {
        "arm_blk",
        "arm_dirty",
        "arm_res",
    },
}

# Shrink-only allowlist of legacy shared SSA pattern matchers still referenced
# across RV64/AArch64 files. X86 backend files (x86.dew, x86_schedule.dew,
# x86_abi.dew, x86_peepholes.dew, x86_vec_emit.dew, x86_backward.dew),
# rv64_backward.dew, and low-level target encoders (x86.dew, riscv64.dew,
# aarch64.dew) intentionally have ZERO allowlisted entries.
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
}


def classify_backend_file(filename: str) -> str | None:
    if filename.startswith(("x86", "native_x86")):
        return "x86"
    if filename.startswith(("riscv64", "riscv_", "rv64", "rv_", "native_rv")):
        return "rv"
    if filename.startswith(("aarch64", "a64", "arm_", "native_aarch64", "native_arm")):
        return "arm"
    if (filename.startswith("wasm") and filename != "wasm_runtime.dew") or filename == "scalar_wasm.dew":
        return "wasm"
    return None


def load_self_host_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for raw in SOURCES_TXT.read_text(encoding="utf-8").splitlines():
        name = raw.strip()
        if not name or name.startswith("#"):
            continue
        files.append(SELF_HOST / name)
    return files


def check_native_rc_clear_no_raw_indices(rel: str, stripped_src: str) -> list[str]:
    errors: list[str] = []
    lines = stripped_src.splitlines()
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
                f"{rel}:{lineno}: native_rc_clear must delegate to target-owned helpers, not index rc[...]"
            )
        depth += line.count("{") - line.count("}")
        if seen_open_brace and depth <= 0:
            in_fn = False
    return errors


def main() -> int:
    errors: list[str] = []
    backend_files_checked = 0
    visited_allowlist_keys: set[tuple[str, str]] = set()

    if (SELF_HOST / "x86_legacy_fwd.dew").exists() or (SELF_HOST / "30_backends" / "x86_legacy_fwd.dew").exists():
        errors.append("x86_legacy_fwd.dew must remain deleted (100% x86-64 backward coverage)")

    for path in load_self_host_files():
        rel = path.relative_to(ROOT).as_posix()
        raw = path.read_text(encoding="utf-8")
        stripped = strip_comments_and_strings(raw)

        # Retired legacy forward x86-64 symbols must never reappear anywhere in self_host/.
        for lineno, line in enumerate(stripped.splitlines(), 1):
            for m in re.finditer(
                r"\b(?:X86_RC_[A-Za-z0-9_]*|x86_rc_[A-Za-z0-9_]*|x86_chk_[A-Za-z0-9_]*|x86_window_home|x86_try_direct_op)\b",
                line,
            ):
                errors.append(f"{rel}:{lineno}: retired legacy x86 forward symbol {m.group(0)}")

        if path.name == "native_ssa_opt.dew":
            lines = stripped.splitlines()
            for lineno, line in enumerate(lines, 1):
                for m in SSA_OPT_FORBIDDEN_RC_CONST.finditer(line):
                    errors.append(
                        f"{rel}:{lineno}: native_ssa_opt.dew must not reference backend RC constant {m.group(0)}"
                    )
            for target_name, pat in TARGET_PATTERNS.items():
                allowed = LEGACY_SSA_OPT_ALLOWLIST.get(target_name, set())
                seen_allowed: set[str] = set()
                for lineno, line in enumerate(lines, 1):
                    for m in pat.finditer(line):
                        sym = m.group(0)
                        if sym in allowed:
                            seen_allowed.add(sym)
                        else:
                            errors.append(
                                f"{rel}:{lineno}: mid-end native_ssa_opt.dew must not reference {target_name} backend symbol {sym}"
                            )
                for sym in sorted(allowed - seen_allowed):
                    errors.append(
                        f"scripts/check_backend_isolation.py: stale LEGACY_SSA_OPT_ALLOWLIST entry ({target_name}): {sym}"
                    )
            continue

        if path.name == "native_machine.dew":
            errors.extend(check_native_rc_clear_no_raw_indices(rel, stripped))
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
