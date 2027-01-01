#!/usr/bin/env python3
"""Verify dependency-aware artifact freshness across build recipes and stdlib/manifest.json."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def run(cmd: list[str], *, check: bool = True) -> tuple[subprocess.CompletedProcess[str], float]:
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=False)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if check and proc.returncode != 0:
        raise AssertionError(
            f"command failed ({proc.returncode}): {cmd}\n"
            f"stdout:\n{proc.stdout}\n"
            f"stderr:\n{proc.stderr}"
        )
    return proc, elapsed_ms


def check_stdlib_manifest_staleness() -> None:
    # 1. Real stdlib/manifest.json must pass --check
    _, ok_ms = run([sys.executable, str(ROOT / "scripts/generate_stdlib_manifest.py"), "--check"])

    # 2. Stale copy of stdlib/ must fail loudly with exact regeneration command
    with tempfile.TemporaryDirectory(prefix="dew-manifest-fresh-") as td:
        tmp_std = Path(td) / "stdlib"
        shutil.copytree(ROOT / "stdlib", tmp_std)
        sample = tmp_std / "math.dew"
        sample.write_text(
            sample.read_text(encoding="utf-8") + "\npub fn _freshness_probe_symbol(x: U32) -> U32 { x }\n",
            encoding="utf-8",
        )
        proc, _ = run(
            [
                sys.executable,
                str(ROOT / "scripts/generate_stdlib_manifest.py"),
                "--check",
                "--stdlib-dir",
                str(tmp_std),
            ],
            check=False,
        )
        if proc.returncode == 0:
            raise AssertionError("generate_stdlib_manifest.py --check unexpectedly passed on stale manifest")
        if "scripts/generate_stdlib_manifest.py" not in proc.stderr:
            raise AssertionError(
                f"expected regeneration command in stderr, got:\n{proc.stderr}"
            )

        # Missing manifest must also fail loudly
        (tmp_std / "manifest.json").unlink()
        proc_missing, _ = run(
            [
                sys.executable,
                str(ROOT / "scripts/generate_stdlib_manifest.py"),
                "--check",
                "--stdlib-dir",
                str(tmp_std),
            ],
            check=False,
        )
        if proc_missing.returncode == 0 or "missing" not in proc_missing.stderr:
            raise AssertionError(
                f"expected missing-manifest error, got rc={proc_missing.returncode}, stderr:\n{proc_missing.stderr}"
            )
    print(f"  [ok] stdlib/manifest.json freshness check passed ({ok_ms:.1f} ms) & stale/missing detection verified")


def require_just() -> str:
    just_bin = shutil.which("just")
    if just_bin is None:
        raise SystemExit(
            "error: `just` not found on PATH; install `just` (e.g. via `mise install`) "
            "to run recipe freshness checks"
        )
    return just_bin


def check_recipe_freshness(
    recipe: str, output: Path, source: Path, *, just_bin: str | None = None
) -> tuple[float, float]:
    just_cmd = just_bin or require_just()
    # Ensure initial artifact is built and fresh
    run([just_cmd, recipe])
    if not output.is_file():
        raise AssertionError(f"recipe `{recipe}` did not produce {output}")

    st_before = output.stat()

    # No-op invocation must skip rebuild (mtime & inode unchanged)
    _, noop_ms = run([just_cmd, recipe])
    st_noop = output.stat()
    if st_noop.st_mtime_ns != st_before.st_mtime_ns or st_noop.st_ino != st_before.st_ino:
        raise AssertionError(
            f"no-op `just {recipe}` unexpectedly rebuilt {output} "
            f"(before={st_before.st_mtime_ns}/{st_before.st_ino}, after={st_noop.st_mtime_ns}/{st_noop.st_ino})"
        )

    # Touch one input source to be strictly newer than output, then verify automatic rebuild.
    # Restore original source mtime in finally so git tree & artifact freshness remain clean.
    src_stat = source.stat()
    try:
        # Advance wall clock slightly past output mtime so even in-place writes advance mtime_ns
        time.sleep(0.05)
        bumped_ns = max(st_noop.st_mtime_ns, time.time_ns()) + 2_000_000_000
        os.utime(source, ns=(src_stat.st_atime_ns, bumped_ns))
        _, rebuild_ms = run([just_cmd, recipe])
        st_rebuilt = output.stat()
        if st_rebuilt.st_mtime_ns == st_noop.st_mtime_ns and st_rebuilt.st_ino == st_noop.st_ino:
            raise AssertionError(
                f"stale `just {recipe}` did NOT rebuild {output} after touching {source}"
            )
    finally:
        os.utime(source, ns=(src_stat.st_atime_ns, src_stat.st_mtime_ns))

    # After restoring original source timestamp, a follow-up invocation must be a no-op again
    st_post = output.stat()
    _, noop2_ms = run([just_cmd, recipe])
    st_post2 = output.stat()
    if st_post2.st_mtime_ns != st_post.st_mtime_ns or st_post2.st_ino != st_post.st_ino:
        raise AssertionError(f"post-restore no-op `just {recipe}` unexpectedly rebuilt {output}")

    print(
        f"  [ok] just {recipe}: no-op {noop_ms:.1f} ms / {noop2_ms:.1f} ms, "
        f"stale rebuild after touching {source.relative_to(ROOT)}: {rebuild_ms:.1f} ms"
    )
    return noop_ms, rebuild_ms


def main() -> int:
    print("Checking dependency-aware artifact freshness...")
    check_stdlib_manifest_staleness()

    just_bin = require_just()

    # Verify representative fast native tool recipes for both no-op and stale rebuild freshness.
    # Avoid forcing a double rebuild of `language-service` (which recompiles the full 140-file
    # compiler to `dewdrop.wasm` twice, costing ~95s for no additional signal beyond the tool checks).
    check_recipe_freshness("dewfmt", ROOT / "build/dewfmt", ROOT / "tooling/fmt/dew_fmt.dew", just_bin=just_bin)
    check_recipe_freshness("dewdis", ROOT / "build/dewdis", ROOT / "tooling/dis/main.dew", just_bin=just_bin)
    check_recipe_freshness("dewpkg", ROOT / "build/dewpkg", ROOT / "tooling/dewpkg/main.dew", just_bin=just_bin)

    # Also verify no-op freshness for dew, dewbug, and (when already built) language-service.
    noop_targets = [("dew", ROOT / "build/dew"), ("dewbug", ROOT / "build/dewbug")]
    ls_out = ROOT / "build/language-service/dew-language.wasm"
    if ls_out.is_file():
        noop_targets.append(("language-service", ls_out))
    for recipe, out in noop_targets:
        run([just_bin, recipe])
        st1 = out.stat()
        _, ms = run([just_bin, recipe])
        st2 = out.stat()
        if st1.st_mtime_ns != st2.st_mtime_ns or st1.st_ino != st2.st_ino:
            raise AssertionError(f"no-op `just {recipe}` unexpectedly rebuilt {out}")
        print(f"  [ok] just {recipe}: no-op {ms:.1f} ms (fresh)")

    print("Artifact freshness checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
