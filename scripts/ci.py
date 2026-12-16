#!/usr/bin/env python3
"""CI-only orchestrator for GitHub Actions runner setup and native parity/packaging."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def _ci_run(cmd, *, env=None, check=True) -> int:
    result = subprocess.run([str(c) for c in cmd], env=env)
    if check and result.returncode != 0:
        raise subprocess.CalledProcessError(result.returncode, cmd)
    return result.returncode


def _ci_chmod_x(paths) -> None:
    for path in paths:
        p = Path(path)
        if p.exists():
            mode = p.stat().st_mode
            p.chmod(mode | 0o111)


def _ci_link_macos_bundles(platform_name: str, artifacts_dir: Path) -> None:
    sdk = subprocess.check_output(
        ["xcrun", "--sdk", "macosx", "--show-sdk-path"], text=True
    ).strip()
    arch = platform_name.split("-", 1)[1]
    bundles = sorted((artifacts_dir / platform_name).glob("*.objects"))
    if not bundles:
        raise RuntimeError(f"no *.objects bundles found under {artifacts_dir / platform_name}")

    def link(bundle: Path) -> None:
        objs = sorted(str(p) for p in bundle.glob("*.obj"))
        if not objs:
            raise RuntimeError(f"no *.obj files inside {bundle}")
        _ci_run([
            "clang",
            f"--target={arch}-apple-macos12",
            "-isysroot",
            sdk,
            "-nostdlib",
            *objs,
            "-lSystem",
            "-o",
            str(bundle.with_suffix("")),
        ])

    workers = min(len(bundles), max(1, os.cpu_count() or 4))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for fut in [pool.submit(link, b) for b in bundles]:
            fut.result()


def _ci_run_stdlib_smoke(exe_path: Path) -> None:
    exe = str(exe_path.resolve())
    with tempfile.TemporaryDirectory(prefix="dew-stdlib-smoke-") as work:
        env = {**os.environ, "DEW_DESKTOP_TEST_VAR": "dew-parity-ok"}
        res = subprocess.run(
            [exe, work, "hello-arg"],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        sys.stdout.write(res.stdout)
        sys.stderr.write(res.stderr)
        if res.returncode != 0 or "desktop-stdlib: ok" not in res.stdout or res.stderr:
            raise RuntimeError(f"desktop-stdlib-smoke failed ({res.returncode})")


def cmd_setup_apt(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="scripts/ci.py setup-apt")
    parser.add_argument(
        "--packages",
        default="clang lld llvm libssl-dev",
        help="space-separated apt packages to install",
    )
    parser.add_argument(
        "--qemu",
        action="store_true",
        help="also download, verify, and extract pinned qemu-user 10.2.1",
    )
    args = parser.parse_args(arguments)

    # Remove flaky Microsoft apt repo on Ubuntu GitHub runners (prevents 403 Forbidden).
    _ci_run(["sudo", "rm", "-f", "/etc/apt/sources.list.d/microsoft-prod.list"])
    _ci_run(["sudo", "apt-get", "update"])
    pkgs = [p for p in args.packages.split() if p]
    if pkgs:
        _ci_run(["sudo", "apt-get", "install", "-y", *pkgs])

    if args.qemu:
        runner_temp = Path(os.environ.get("RUNNER_TEMP") or str(ROOT / "build"))
        downloads = runner_temp / "ci-downloads"
        downloads.mkdir(parents=True, exist_ok=True)
        qemu_pkg = "qemu-user_10.2.1+ds-1ubuntu3_amd64.deb"
        qemu_sha = "e6bdaac070232a44b8657cad84ac0853d84b7167b55af82370af040291f55bd8"
        qemu_path = downloads / qemu_pkg
        if not qemu_path.is_file():
            _ci_run([
                "curl", "--fail", "--location", "--retry", "3",
                "--output", str(qemu_path),
                f"https://archive.ubuntu.com/ubuntu/pool/universe/q/qemu/{qemu_pkg}",
            ])
        digest = hashlib.sha256(qemu_path.read_bytes()).hexdigest()
        if digest != qemu_sha:
            raise RuntimeError(f"{qemu_pkg} sha256 mismatch: {digest} != {qemu_sha}")
        extract_dir = runner_temp / "qemu-user"
        _ci_run(["dpkg-deb", "--extract", str(qemu_path), str(extract_dir)])
        qemu_bin = str(extract_dir / "usr" / "bin")
        gh_path = os.environ.get("GITHUB_PATH")
        if gh_path:
            with open(gh_path, "a", encoding="utf-8") as fh:
                fh.write(qemu_bin + "\n")
    return 0


def cmd_verify_native(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="scripts/ci.py verify-native")
    parser.add_argument("--mode", choices=("pr", "release"), required=True)
    parser.add_argument("--platform", required=True)
    parser.add_argument("--executable", default="")
    parser.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    parser.add_argument("--out-dir", type=Path, default=Path("release-out"))
    args = parser.parse_args(arguments)

    platform_name = args.platform
    artifacts = args.artifacts
    is_windows = platform_name.startswith("windows-")
    is_macos = platform_name.startswith("macos-")
    is_linux = platform_name.startswith("linux-")
    arch = platform_name.split("-", 1)[1]
    executable = args.executable or ("dewdrop.exe" if is_windows else "dewdrop")
    suffix = executable.removeprefix("dewdrop")

    if args.mode == "pr":
        if shutil.which("zig"):
            print("error: zig must not be installed in CI", file=sys.stderr)
            return 1
        if is_macos:
            _ci_link_macos_bundles(platform_name, artifacts)
        plat_dir = artifacts / platform_name
        binary = plat_dir / executable
        dew_cli = plat_dir / f"dew{suffix}"
        dewtest = plat_dir / f"dewtest{suffix}"
        dewbench = plat_dir / f"dewbench{suffix}"
        dewdis = plat_dir / f"dewdis{suffix}"
        dewfmt = plat_dir / f"dewfmt{suffix}"
        dewlink = plat_dir / f"dewlink{suffix}"
        probe = plat_dir / f"probe{suffix}"
        stdlib_smoke = plat_dir / f"desktop-stdlib-smoke{suffix}"
        if not is_windows:
            _ci_chmod_x([binary, dew_cli, dewtest, dewbench, dewdis, dewfmt, dewlink, probe, stdlib_smoke])
        probe_names = subprocess.check_output(
            [str(dewtest), "self-host-matrix", "execution-probes"], text=True
        ).split()
        if not is_windows:
            _ci_chmod_x([plat_dir / f"{name}{suffix}" for name in probe_names])
        _ci_run([
            dewtest, "self-host-native",
            "--compiler", binary,
            "--fixtures", artifacts / "fixtures",
            "--rebuild",
            "--rebuild-native-all",
            "--probe", probe,
            "--execution-probe-directory", plat_dir,
            "--execution-probe-suffix", suffix,
            "--report", "report.json",
        ])
        _ci_run_stdlib_smoke(stdlib_smoke)
        env = {**os.environ, "DEWLINK": str(dewlink.resolve())}
        if is_linux and not dewfmt.is_file():
            # Build zero-libc Linux dewfmt using the staged native `dew` + `dewdrop` binary.
            _ci_run([
                str(dew_cli), "run", "--compiler", str(binary.resolve()),
                "@scripts/dew/std_deps.rsp", "scripts/dew/build_fmt.dew",
                "--", "--arch", arch, "--compiler", str(binary.resolve()), "--output", str(dewfmt.resolve()),
            ], env=env)
            _ci_chmod_x([dewfmt])
        pkg_opts = ["--native-cli", str(dew_cli), "--allow-missing-dewpkg"]
        if is_windows:
            pkg_opts.append("--windows")
        archive = f"dewdrop-{platform_name}.zip"
        _ci_run([sys.executable, str(ROOT / "scripts" / "package_release.py"), str(binary), archive, *pkg_opts], env=env)
        _ci_run([sys.executable, str(ROOT / "scripts" / "check_installer_upgrade.py"), archive], env=env)
        return 0

    # --mode release
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    plat_dir = artifacts / platform_name

    if platform_name == "linux-riscv64":
        host_compiler = artifacts / "linux-x86_64" / "dewdrop-stripped"
        host_dew = artifacts / "linux-x86_64" / "dew"
        host_dewlink = artifacts / "linux-x86_64" / "dewlink"
        rv_compiler = plat_dir / "dewdrop"
        _ci_chmod_x([host_compiler, host_dew, host_dewlink, rv_compiler])
        env = {**os.environ, "DEWLINK": str(host_dewlink.resolve())}
        stripped = plat_dir / "dewdrop-stripped"
        shutil.copy2(rv_compiler, stripped)
        strip_res = subprocess.run([
            "llvm-strip", "-s",
            "--remove-section=.eh_frame",
            "--remove-section=.eh_frame_hdr",
            "--remove-section=.comment",
            str(stripped),
        ])
        if strip_res.returncode != 0:
            print(f"warning: llvm-strip exited with {strip_res.returncode} for {stripped}; shipping unstripped", file=sys.stderr)
        tools_dir = Path("release-stage") / platform_name / "tools"
        _ci_run([
            sys.executable, str(ROOT / "scripts" / "build_release_tools.py"),
            platform_name,
            "--compiler", str(host_compiler),
            "--host-dew", str(host_dew),
            "--out-dir", str(tools_dir),
        ], env=env)
        qemu = shutil.which("qemu-riscv64") or shutil.which("qemu-riscv64-static")
        if not qemu:
            raise RuntimeError("qemu-riscv64 not found on PATH")
        archive = out_dir / f"dewdrop-{platform_name}.tar.gz"
        _ci_run([
            sys.executable, str(ROOT / "scripts" / "package_release.py"),
            str(stripped), str(archive),
            "--native-cli", str(tools_dir / "dew"),
            "--allow-missing-dewpkg",
            "--root-dir", f"dewdrop-{platform_name}",
            "--launcher", qemu,
            "--sha256",
        ], env=env)
        return 0

    if is_linux:
        dew_cli = plat_dir / "dew"
        dewlink = plat_dir / "dewlink"
        dewtest = plat_dir / "dewtest"
        probe = plat_dir / "probe"
        if platform_name == "linux-x86_64":
            compiler = plat_dir / "dewdrop-stripped"
            _ci_chmod_x([compiler, dew_cli, dewlink, dewtest, probe])
        else:
            raw_compiler = plat_dir / "dewdrop"
            _ci_chmod_x([raw_compiler, dew_cli, dewlink, dewtest, probe])
            compiler = plat_dir / "dewdrop-stripped"
            shutil.copy2(raw_compiler, compiler)
            strip_res = subprocess.run([
                "strip", "-s", "--strip-section-headers",
                "--remove-section=.eh_frame",
                "--remove-section=.eh_frame_hdr",
                "--remove-section=.comment",
                str(compiler),
            ])
            if strip_res.returncode != 0:
                print(f"warning: strip exited with {strip_res.returncode} for {compiler}; shipping unstripped", file=sys.stderr)
        env = {**os.environ, "DEWLINK": str(dewlink.resolve())}
        probe_names = subprocess.check_output(
            [str(dewtest), "self-host-matrix", "execution-probes"], text=True
        ).split()
        _ci_chmod_x([plat_dir / name for name in probe_names])
        _ci_run([
            dewtest, "self-host-native",
            "--compiler", compiler,
            "--fixtures", artifacts / "fixtures",
            "--rebuild",
            "--rebuild-native-all",
            "--probe", probe,
            "--execution-probe-directory", plat_dir,
            "--execution-probe-suffix", "",
            "--report", f"report-{platform_name}.json",
        ], env=env)
        tools_dir = Path("release-stage") / platform_name / "tools"
        _ci_run([
            sys.executable, str(ROOT / "scripts" / "build_release_tools.py"),
            platform_name,
            "--compiler", str(compiler),
            "--host-dew", str(dew_cli),
            "--out-dir", str(tools_dir),
        ], env=env)
        archive = out_dir / f"dewdrop-{platform_name}.tar.gz"
        _ci_run([
            sys.executable, str(ROOT / "scripts" / "package_release.py"),
            str(compiler), str(archive),
            "--native-cli", str(tools_dir / "dew"),
            "--root-dir", f"dewdrop-{platform_name}",
            "--sha256",
        ], env=env)
        _ci_run([sys.executable, str(ROOT / "scripts" / "check_installer_upgrade.py"), str(archive)], env=env)
        return 0

    # macOS and Windows release archives: 100% compiled native Dew binaries.
    if is_macos:
        _ci_link_macos_bundles(platform_name, artifacts)
    binary = plat_dir / f"dewdrop{suffix}"
    dew_cli = plat_dir / f"dew{suffix}"
    dewbug = plat_dir / f"dewbug{suffix}"
    dewdis = plat_dir / f"dewdis{suffix}"
    dewfmt = plat_dir / f"dewfmt{suffix}"
    dewlink = plat_dir / f"dewlink{suffix}"
    dewtest = plat_dir / f"dewtest{suffix}"
    dewbench = plat_dir / f"dewbench{suffix}"
    probe = plat_dir / f"probe{suffix}"
    stdlib_smoke = plat_dir / f"desktop-stdlib-smoke{suffix}"
    if not is_windows:
        _ci_chmod_x([binary, dew_cli, dewbug, dewdis, dewfmt, dewlink, dewtest, dewbench, probe, stdlib_smoke])
        probe_names = subprocess.check_output(
            [str(dewtest), "self-host-matrix", "execution-probes"], text=True
        ).split()
        _ci_chmod_x([plat_dir / f"{name}{suffix}" for name in probe_names])
    _ci_run([
        dewtest, "self-host-native",
        "--compiler", binary,
        "--fixtures", artifacts / "fixtures",
        "--rebuild",
        "--rebuild-native-all",
        "--probe", probe,
        "--execution-probe-directory", plat_dir,
        "--execution-probe-suffix", suffix,
        "--report", f"report-{platform_name}.json",
    ])
    _ci_run_stdlib_smoke(stdlib_smoke)
    archive_ext = ".zip" if is_windows else ".tar.gz"
    archive = out_dir / f"dewdrop-{platform_name}{archive_ext}"
    pkg_cmd = [
        sys.executable, str(ROOT / "scripts" / "package_release.py"),
        str(binary), str(archive),
        "--native-cli", str(dew_cli),
        "--allow-missing-dewpkg",
        "--root-dir", f"dewdrop-{platform_name}",
        "--sha256",
    ]
    if is_windows:
        pkg_cmd.append("--windows")
    _ci_run(pkg_cmd)
    _ci_run([sys.executable, str(ROOT / "scripts" / "check_installer_upgrade.py"), str(archive)])
    return 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print("usage: scripts/ci.py {setup-apt,verify-native} [OPTIONS]")
        return 0 if argv else 2
    sub, rest = argv[0], argv[1:]
    if sub == "setup-apt":
        return cmd_setup_apt(rest)
    if sub == "verify-native":
        return cmd_verify_native(rest)
    print(f"scripts/ci.py: unknown subcommand {sub!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
