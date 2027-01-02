"""Verify Dewdrop installers preserve unrelated files across clean install, upgrade, and rollback."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_NAME = ".dewdrop-manifest"
REQUIRED_BINS_UNIX = ("dewdrop", "dew", "dewlink", "dewfmt", "dewtest")
REQUIRED_BINS_WIN = ("dewdrop.exe", "dew.exe", "dewlink.exe", "dewfmt.exe", "dewtest.exe")
PS1_VALID_SCOPES = frozenset({
    "alias", "env", "function", "global", "local", "private", "script", "using", "variable", "workflow",
})


def _normalize_archive_rel(name: str) -> str:
    rel = name.replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel.lstrip("/")


def extract_archive_files(archive: Path, *, windows: bool) -> dict[str, tuple[bytes, int]]:
    """Read all regular files from a .tar.gz or .zip archive, stripping any single top-level root dir."""
    compiler = "dewdrop.exe" if windows else "dewdrop"
    raw: dict[str, tuple[bytes, int]] = {}
    tar_gz = archive.name.lower().endswith((".tar.gz", ".tgz"))
    if tar_gz:
        with tarfile.open(archive, "r:gz") as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                rel = _normalize_archive_rel(member.name)
                if not rel:
                    continue
                fh = tf.extractfile(member)
                assert fh is not None
                raw[rel] = (fh.read(), (member.mode & 0o777) or 0o644)
    else:
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                rel = _normalize_archive_rel(info.filename)
                if not rel or rel.endswith("/"):
                    continue
                mode = (info.external_attr >> 16) & 0o777
                raw[rel] = (zf.read(info), mode or 0o644)

    if compiler in raw:
        return raw
    prefix = ""
    for rel in raw:
        if "/" in rel:
            head, tail = rel.split("/", 1)
            if tail == compiler:
                prefix = head + "/"
                break
    if not prefix:
        raise AssertionError(f"input archive {archive} is missing {compiler}")
    stripped: dict[str, tuple[bytes, int]] = {}
    for rel, item in raw.items():
        if rel.startswith(prefix):
            stripped[rel[len(prefix):]] = item
    return stripped


MINIMAL_COMMON_RUNTIME_STDLIB_FILES = (
    "runtime/manifest.json",
    "runtime/bridge.S",
    "runtime/foundation/unit.dew",
    "runtime/foundation/native_memory.dew",
    "runtime/checked/lifecycle.dew",
    "runtime/checked/numeric.dew",
    "runtime/checked/aggregates.dew",
    "runtime/checked/references.dew",
    "runtime/checked/packed_words.dew",
    "runtime/checked/roots.dew",
    "runtime/checked/bytes.dew",
    "runtime/checked/codecs.dew",
    "runtime/checked/url.dew",
    "runtime/checked/json.dew",
    "runtime/checked/time.dew",
    "runtime/checked/net.dew",
    "runtime/checked/http.dew",
    "runtime/checked/streams.dew",
    "runtime/checked/fs.dew",
    "runtime/checked/tls.dew",
    "runtime/checked/collections_hash.dew",
    "runtime/checked/collections_ordered.dew",
    "runtime/checked/collections_bits_sort.dew",
    "runtime/checked/numbers.dew",
    "runtime/checked/native.dew",
    "runtime/checked/files.dew",
    "runtime/checked/net_unsupported.dew",
    "runtime/checked/tls_unsupported.dew",
    "runtime/checked/messages.txt",
    "runtime/checked/tasks.dew",
    "runtime/checked/task_options.S",
    "runtime/checked/debug_inspect.dew",
    "runtime/checked/debug_tasks.dew",
    "runtime/checked/tasks_inspect.dew",
    "runtime/checked/wasm.dew",
    "runtime/checked/wasm_js.dew",
    "runtime/checked/debug_wasm.dew",
    "runtime/checked/wasi2_cabi.dew",
    "runtime/checked/stdlib_io_wasi.dew",
    "runtime/checked/stdlib_io_wasip2.dew",
    "runtime/checked/stdlib_io_unsupported.dew",
    "runtime/checked/stdlib_io_wasi.wat",
    "runtime/checked/stdlib_proc_wasi.dew",
    "runtime/checked/stdlib_proc_unsupported.dew",
    "runtime/checked/net_wasi.dew",
    "runtime/checked/net_wasip2.dew",
    "runtime/foundation/socket_abi.wat",
    "runtime/wasm/wasi.wat",
    "runtime/wasm/wasi2_os.wat",
    "runtime/wasm/command.wat",
    "runtime/wasm/facet.wat",
    "runtime/wasm/wasi2-wit/world.wit",
    "runtime/wasm/wasi2-wit/deps/cli/cli.wit",
    "runtime/wasm/wasi2-wit/deps/clocks/clocks.wit",
    "runtime/wasm/wasi2-wit/deps/filesystem/filesystem.wit",
    "runtime/wasm/wasi2-wit/deps/io/io.wit",
    "runtime/wasm/wasi2-wit/deps/sockets/sockets.wit",
    "runtime/bench/native_harness.dew",
    "stdlib/manifest.json",
    "stdlib/addr.dew",
    "stdlib/alloc_foundation.dew",
    "stdlib/arena.dew",
    "stdlib/args.dew",
    "stdlib/arrays.dew",
    "stdlib/atomic.dew",
    "stdlib/base64.dew",
    "stdlib/binbuf.dew",
    "stdlib/bitset.dew",
    "stdlib/bloom.dew",
    "stdlib/btree.dew",
    "stdlib/buffers.dew",
    "stdlib/bytes.dew",
    "stdlib/checked_math.dew",
    "stdlib/compress.dew",
    "stdlib/crypto.dew",
    "stdlib/csv.dew",
    "stdlib/deque.dew",
    "stdlib/diff.dew",
    "stdlib/disjoint_set.dew",
    "stdlib/env.dew",
    "stdlib/facet.dew",
    "stdlib/fast_sort.dew",
    "stdlib/fenwick.dew",
    "stdlib/files.dew",
    "stdlib/flags.dew",
    "stdlib/fmt.dew",
    "stdlib/fs.dew",
    "stdlib/glob.dew",
    "stdlib/hash.dew",
    "stdlib/heap.dew",
    "stdlib/hex.dew",
    "stdlib/http.dew",
    "stdlib/io.dew",
    "stdlib/json.dew",
    "stdlib/k1_posix.dew",
    "stdlib/k1_rt.dew",
    "stdlib/lean_bigint.dew",
    "stdlib/lean_bitvec.dew",
    "stdlib/lean_core.dew",
    "stdlib/lean_int.dew",
    "stdlib/lean_list.dew",
    "stdlib/lean_nat.dew",
    "stdlib/lean_rc.dew",
    "stdlib/libc_ctype.dew",
    "stdlib/libc_errno.dew",
    "stdlib/libc_malloc.dew",
    "stdlib/libc_math.dew",
    "stdlib/libc_posix.dew",
    "stdlib/libc_printf.dew",
    "stdlib/libc_scanf.dew",
    "stdlib/libc_stdio.dew",
    "stdlib/libc_stdlib.dew",
    "stdlib/libc_string.dew",
    "stdlib/libc_time.dew",
    "stdlib/log.dew",
    "stdlib/lru.dew",
    "stdlib/math.dew",
    "stdlib/net.dew",
    "stdlib/numbers.dew",
    "stdlib/option.dew",
    "stdlib/path.dew",
    "stdlib/platform.dew",
    "stdlib/process.dew",
    "stdlib/proof_arith.dew",
    "stdlib/proof_bitvec.dew",
    "stdlib/proof_seq.dew",
    "stdlib/proof_sort.dew",
    "stdlib/ptr.dew",
    "stdlib/random.dew",
    "stdlib/regex.dew",
    "stdlib/rust_rt.dew",
    "stdlib/semver.dew",
    "stdlib/slice.dew",
    "stdlib/sockets.dew",
    "stdlib/sort.dew",
    "stdlib/stats.dew",
    "stdlib/strlist.dew",
    "stdlib/swar.dew",
    "stdlib/time.dew",
    "stdlib/tls.dew",
    "stdlib/toml.dew",
    "stdlib/trie.dew",
    "stdlib/types.dew",
    "stdlib/url.dew",
    "stdlib/utf8.dew",
    "stdlib/uuid.dew",
    "stdlib/wasi.dew",
    "stdlib/yaml.dew",
    "stdlib/zig_rt.dew",
    "stdlib/libc/include/assert.h",
    "stdlib/libc/include/avx2intrin.h",
    "stdlib/libc/include/cprover.h",
    "stdlib/libc/include/ctype.h",
    "stdlib/libc/include/emmintrin.h",
    "stdlib/libc/include/errno.h",
    "stdlib/libc/include/fcntl.h",
    "stdlib/libc/include/float.h",
    "stdlib/libc/include/immintrin.h",
    "stdlib/libc/include/inttypes.h",
    "stdlib/libc/include/limits.h",
    "stdlib/libc/include/math.h",
    "stdlib/libc/include/stdalign.h",
    "stdlib/libc/include/stdarg.h",
    "stdlib/libc/include/stdbool.h",
    "stdlib/libc/include/stddef.h",
    "stdlib/libc/include/stdint.h",
    "stdlib/libc/include/stdio.h",
    "stdlib/libc/include/stdlib.h",
    "stdlib/libc/include/stdnoreturn.h",
    "stdlib/libc/include/string.h",
    "stdlib/libc/include/strings.h",
    "stdlib/libc/include/sys/stat.h",
    "stdlib/libc/include/sys/types.h",
    "stdlib/libc/include/time.h",
    "stdlib/libc/include/unistd.h",
    "stdlib/libc/include/x86intrin.h",
    "stdlib/libc/include/xmmintrin.h",
)

MINIMAL_LINUX_FIXED_FILES = (
    "runtime/checked/linux.dew",
    "runtime/checked/native_entry.S",
    "runtime/checked/stdlib_io_linux.dew",
    "runtime/checked/stdlib_io_linux.S",
    "runtime/checked/stdlib_proc_linux.dew",
    "runtime/checked/stdlib_proc_linux.S",
    "runtime/checked/net_linux.dew",
    "runtime/checked/net_linux.S",
    "runtime/checked/tls_linux.dew",
    "runtime/checked/tasks_linux.dew",
    "runtime/foundation/linux_syscalls.S",
    "runtime/foundation/linux_thread.S",
    "runtime/linux/entries.S",
)

MINIMAL_LINUX_ARCH_FILES = (
    "runtime/linux/x86_64.S",
    "runtime/linux/aarch64.S",
    "runtime/linux/riscv64.S",
    "runtime/linux/debug_inspect.S",
    "runtime/linux/debug_inspect_aarch64.S",
    "runtime/linux/debug_inspect_riscv64.S",
)

MINIMAL_MACOS_FILES = (
    "runtime/checked/macos.dew",
    "runtime/checked/desktop_memory.dew",
    "runtime/checked/desktop_entry.S",
    "runtime/checked/desktop_tasks.S",
    "runtime/checked/desktop_debug.S",
    "runtime/checked/macos_abi.S",
    "runtime/checked/stdlib_io_macos.dew",
    "runtime/checked/stdlib_proc_macos.dew",
    "runtime/checked/net_macos.dew",
    "runtime/checked/tasks_macos.dew",
    "runtime/foundation/macos_platform.dew",
    "runtime/foundation/macos_open.inc",
)

MINIMAL_WINDOWS_FILES = (
    "runtime/checked/windows.dew",
    "runtime/checked/desktop_memory.dew",
    "runtime/checked/desktop_entry.S",
    "runtime/checked/desktop_tasks.S",
    "runtime/checked/desktop_debug.S",
    "runtime/checked/stdlib_io_windows.dew",
    "runtime/checked/stdlib_proc_windows.dew",
    "runtime/checked/net_windows.dew",
    "runtime/checked/windows_net_abi.S",
    "runtime/checked/tasks_windows.dew",
    "runtime/foundation/windows_platform.dew",
    "runtime/foundation/windows_arguments.dew",
    "runtime/foundation/windows_abi.S",
    "runtime/foundation/kernel32.def",
    "runtime/foundation/ws2_32.def",
)

MINIMAL_RUNTIME_STDLIB_FILES = tuple(dict.fromkeys((
    *MINIMAL_COMMON_RUNTIME_STDLIB_FILES,
    *MINIMAL_LINUX_FIXED_FILES,
    *MINIMAL_LINUX_ARCH_FILES,
    *MINIMAL_MACOS_FILES,
    *MINIMAL_WINDOWS_FILES,
)))


def _host_minimal_runtime_stdlib_files(*, windows: bool) -> tuple[str, ...]:
    if windows:
        return (*MINIMAL_COMMON_RUNTIME_STDLIB_FILES, *MINIMAL_WINDOWS_FILES)
    if sys.platform == "darwin":
        return (*MINIMAL_COMMON_RUNTIME_STDLIB_FILES, *MINIMAL_MACOS_FILES)
    mach = platform.machine().lower()
    arch = "aarch64" if mach in ("aarch64", "arm64") else ("riscv64" if mach == "riscv64" else "x86_64")
    dbg = "runtime/linux/debug_inspect.S" if arch == "x86_64" else f"runtime/linux/debug_inspect_{arch}.S"
    return (*MINIMAL_COMMON_RUNTIME_STDLIB_FILES, *MINIMAL_LINUX_FIXED_FILES, f"runtime/linux/{arch}.S", dbg)


def build_minimal_complete_files(
    full_files: dict[str, tuple[bytes, int]],
    *,
    windows: bool,
) -> dict[str, tuple[bytes, int]]:
    """Return a minimal complete platform inventory (required binaries + core runtime/stdlib, no optional tools/skills)."""
    req_bins = REQUIRED_BINS_WIN if windows else REQUIRED_BINS_UNIX
    out: dict[str, tuple[bytes, int]] = {}
    for name in req_bins:
        if name not in full_files:
            raise AssertionError(f"input archive is missing required binary {name!r}")
        data, _ = full_files[name]
        out[name] = (data, 0o755)
    if "LICENSE" not in full_files:
        raise AssertionError("input archive is missing required 'LICENSE'")
    out["LICENSE"] = (full_files["LICENSE"][0], 0o644)
    for rel in _host_minimal_runtime_stdlib_files(windows=windows):
        if rel not in full_files:
            raise AssertionError(f"input archive is missing required runtime/stdlib file {rel!r}")
        data, mode = full_files[rel]
        out[rel] = (data, mode or 0o644)
    return out


def build_files_from_compiler(compiler: Path, *, windows: bool) -> dict[str, tuple[bytes, int]]:
    """Assemble a complete platform file map from a built compiler path and repo runtime/stdlib."""
    suffix = ".exe" if windows else ""
    out: dict[str, tuple[bytes, int]] = {
        f"dewdrop{suffix}": (compiler.read_bytes(), 0o755),
        "LICENSE": ((ROOT / "LICENSE").read_bytes(), 0o644),
    }
    tool_dir = compiler.parent
    for tool in ("dew", "dewlink", "dewfmt", "dewtest"):
        cand = tool_dir / f"{tool}{suffix}"
        if not cand.is_file():
            raise FileNotFoundError(f"--compiler mode requires sibling native binary {cand}")
        out[f"{tool}{suffix}"] = (cand.read_bytes(), 0o755)
    rt_suffixes = {".dew", ".S", ".inc", ".def", ".wat", ".txt", ".wit", ".json"}
    std_suffixes = {".dew", ".json", ".h", ".lean"}
    for path in sorted((ROOT / "runtime").rglob("*")):
        if path.is_file() and (path.name == "NOTICE.md" or path.suffix in rt_suffixes):
            out[path.relative_to(ROOT).as_posix()] = (path.read_bytes(), 0o644)
    for path in sorted((ROOT / "stdlib").rglob("*")):
        if path.is_file() and path.suffix in std_suffixes:
            out[path.relative_to(ROOT).as_posix()] = (path.read_bytes(), 0o644)
    return out


def compile_native_stub(work: Path, name: str, c_source: str) -> bytes:
    """Compile a small native Unix executable for post-swap rollback and H01 smoke tests."""
    cc = os.environ.get("CLANG") or shutil.which("clang") or shutil.which("cc") or shutil.which("gcc")
    if not cc:
        raise AssertionError("Unix installer tests require clang, cc, or gcc to build native test stubs")
    stub_dir = work / ".stubs"
    stub_dir.mkdir(parents=True, exist_ok=True)
    src = stub_dir / f"{name}.c"
    out = stub_dir / name
    src.write_text(c_source, encoding="utf-8")
    res = subprocess.run([cc, "-O1", "-o", str(out), str(src)], capture_output=True, text=True)
    if res.returncode != 0:
        raise AssertionError(f"failed to compile native stub {name}: {res.stderr}\n{res.stdout}")
    return out.read_bytes()


def build_unix_stubs(work: Path) -> dict[str, bytes]:
    """Build reusable native ELF/Mach-O test stubs once per test root."""
    return {
        "exit1": compile_native_stub(work, "stub_exit1", "int main(void) { return 1; }\n"),
        "empty_ok": compile_native_stub(work, "stub_empty_ok", "int main(void) { return 0; }\n"),
        "bad_wasm": compile_native_stub(
            work,
            "stub_bad_wasm",
            '#include <stdio.h>\nint main(void) { puts("not wasm"); return 0; }\n',
        ),
        "link_help_ok_fail_link": compile_native_stub(
            work,
            "stub_link_help_ok_fail_link",
            (
                "#include <stdio.h>\n"
                "#include <string.h>\n"
                "int main(int argc, char **argv) {\n"
                '    if (argc >= 2 && strcmp(argv[1], "--help") == 0) {\n'
                '        puts("usage: dewlink OBJECT -o OUTPUT");\n'
                "        return 0;\n"
                "    }\n"
                '    fprintf(stderr, "stub dewlink link failure\\n");\n'
                "    return 1;\n"
                "}\n"
            ),
        ),
        "fail_after_dewtest": compile_native_stub(
            work,
            "stub_fail_after_dewtest",
            (
                "#include <stdio.h>\n"
                "#include <string.h>\n"
                "static int ends_with(const char *s, const char *suf) {\n"
                "    size_t sl = strlen(s), fl = strlen(suf);\n"
                "    return sl >= fl && strcmp(s + (sl - fl), suf) == 0;\n"
                "}\n"
                "int main(int argc, char **argv) {\n"
                "    (void)argc;\n"
                '    if (ends_with(argv[0], "/stage/dewtest")) {\n'
                '        puts("test \'installer smoke\' ... ok");\n'
                '        puts("1 passed, 0 failed");\n'
                "        return 0;\n"
                "    }\n"
                '    fprintf(stderr, "post-swap dewtest failure\\n");\n'
                "    return 1;\n"
                "}\n"
            ),
        ),
        "blocker_dewtest": compile_native_stub(
            work,
            "stub_blocker_dewtest",
            (
                "#include <stdio.h>\n"
                "#include <string.h>\n"
                "static int ends_with(const char *s, const char *suf) {\n"
                "    size_t sl = strlen(s), fl = strlen(suf);\n"
                "    return sl >= fl && strcmp(s + (sl - fl), suf) == 0;\n"
                "}\n"
                "int main(int argc, char **argv) {\n"
                "    (void)argc;\n"
                '    if (ends_with(argv[0], "/stage/dewtest")) {\n'
                '        puts("test \'installer smoke\' ... ok");\n'
                '        puts("1 passed, 0 failed");\n'
                "        return 0;\n"
                "    }\n"
                "    const char *slash = strrchr(argv[0], '/');\n"
                "    if (slash) {\n"
                "        char buf[4096];\n"
                "        size_t dlen = (size_t)(slash - argv[0]);\n"
                "        if (dlen + 24 < sizeof(buf)) {\n"
                "            memcpy(buf, argv[0], dlen);\n"
                '            strcpy(buf + dlen, "/file_to_dir/keep");\n'
                '            FILE *f = fopen(buf, "wb");\n'
                "            if (f) { fwrite(\"keep\", 1, 4, f); fclose(f); }\n"
                "        }\n"
                "    }\n"
                "    return 1;\n"
                "}\n"
            ),
        ),
        "signal_dewtest": compile_native_stub(
            work,
            "stub_signal_dewtest",
            (
                "#include <signal.h>\n"
                "#include <stdio.h>\n"
                "#include <stdlib.h>\n"
                "#include <string.h>\n"
                "#include <unistd.h>\n"
                "static int ends_with(const char *s, const char *suf) {\n"
                "    size_t sl = strlen(s), fl = strlen(suf);\n"
                "    return sl >= fl && strcmp(s + (sl - fl), suf) == 0;\n"
                "}\n"
                "int main(int argc, char **argv) {\n"
                "    (void)argc;\n"
                '    if (ends_with(argv[0], "/stage/dewtest")) {\n'
                '        puts("test \'installer smoke\' ... ok");\n'
                '        puts("1 passed, 0 failed");\n'
                "        return 0;\n"
                "    }\n"
                '    const char *ready = getenv("DEW_TEST_READY");\n'
                '    const char *tmp = getenv("DEW_TEST_READY_TMP");\n'
                "    if (!ready || !tmp) return 2;\n"
                "    sigset_t set;\n"
                "    sigemptyset(&set);\n"
                "    sigaddset(&set, SIGINT);\n"
                "    sigaddset(&set, SIGTERM);\n"
                "    sigaddset(&set, SIGALRM);\n"
                "    signal(SIGINT, SIG_DFL);\n"
                "    signal(SIGTERM, SIG_DFL);\n"
                "    signal(SIGALRM, SIG_DFL);\n"
                "    sigprocmask(SIG_UNBLOCK, &set, NULL);\n"
                "    alarm(30);\n"
                '    FILE *f = fopen(tmp, "wb");\n'
                "    if (!f) return 3;\n"
                '    fwrite("ready\\n", 1, 6, f);\n'
                "    fclose(f);\n"
                "    if (rename(tmp, ready) != 0) return 4;\n"
                "    pause();\n"
                "    return 1;\n"
                "}\n"
            ),
        ),
    }


def write_archive(path: Path, files: dict[str, tuple[bytes, int]], *, tar_gz: bool, root_dir: str = "dewdrop-pkg") -> None:
    if tar_gz:
        with tarfile.open(path, "w:gz", compresslevel=1) as tf:
            for rel, (data, mode) in sorted(files.items()):
                arcname = f"{root_dir}/{rel}" if root_dir else rel
                info = tarfile.TarInfo(name=arcname)
                info.size = len(data)
                info.mode = mode
                tf.addfile(info, io.BytesIO(data))
    else:
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as zf:
            for rel, (data, mode) in sorted(files.items()):
                arcname = f"{root_dir}/{rel}" if root_dir else rel
                info = zipfile.ZipInfo(arcname)
                info.external_attr = (0o100000 | mode) << 16
                zf.writestr(info, data)


def write_candidate(path: Path, compiler: str, replacement: bytes, *, tar_gz: bool) -> None:
    write_archive(
        path,
        {compiler: (replacement, 0o755)},
        tar_gz=tar_gz,
        root_dir="dewdrop-bad" if tar_gz else "",
    )


def installer_cmd(install_dir: Path | str, *, windows: bool, shell_cmd: list[str] | None = None) -> list[str]:
    if windows:
        return [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(ROOT / "scripts/install.ps1"),
            "-InstallDir", str(install_dir),
            "-NoModifyPath",
            "-Archive",
        ]
    sh = shell_cmd or ["sh"]
    return [*sh, str(ROOT / "scripts/install.sh"), "--dir", str(install_dir), "--no-modify-path", "--archive"]


def run_installer(
    install_dir: Path | str,
    archive: Path,
    work: Path,
    *,
    windows: bool,
    shell_cmd: list[str] | None = None,
    posixly_correct: bool = False,
    no_skills: bool = True,
    extra_env: dict[str, str] | None = None,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if posixly_correct and not windows:
        env["POSIXLY_CORRECT"] = "1"
    if extra_env:
        if windows:
            existing_upper = {k.upper(): k for k in env}
            for k, v in extra_env.items():
                env[existing_upper.get(k.upper(), k)] = v
        else:
            env.update(extra_env)
    cmd = [*installer_cmd(install_dir, windows=windows, shell_cmd=shell_cmd), str(archive)]
    if no_skills:
        cmd.append("-NoSkills" if windows else "--no-skills")
    res = subprocess.run(
        cmd,
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if check and res.returncode != 0:
        raise AssertionError(f"installer failed (rc={res.returncode}): {' '.join(cmd)}\n{combined_output(res)}")
    return res


def combined_output(res: subprocess.CompletedProcess[str]) -> str:
    return (res.stderr or "") + "\n" + (res.stdout or "")


def assert_compiles(install_dir: Path, compiler: str, source: Path, label: str) -> None:
    out = subprocess.check_output([str(install_dir / compiler), "--target=wasm32-wasi", str(source)])
    if not out.startswith(b"\0asm"):
        raise AssertionError(f"{label}: compiler did not emit WebAssembly")


def assert_cli_works(install_dir: Path, work: Path, label: str, *, windows: bool) -> None:
    cli = install_dir / ("dew.exe" if windows else "dew")
    drop = {
        "DEWLINK", "DEW_ROOT", "DEW_STDLIB_DIR", "DEW_INSTALL_DIR",
        "LEAN_PATH", "DEW_LEAN_CACHE_DIR", "DEW_SEED_COMPILER", "DEW_USE_EXTERNAL_LLD",
    }
    clean_env = {k: v for k, v in os.environ.items() if k.upper() not in drop}
    help_res = subprocess.run([str(cli), "--help"], cwd=work, env=clean_env, capture_output=True, text=True, timeout=60)
    if help_res.returncode != 0 or "usage: dew [" not in help_res.stdout or "dew build" not in help_res.stdout:
        raise AssertionError(f"{label}: dew --help failed (rc={help_res.returncode}):\n{combined_output(help_res)}")
    with tempfile.TemporaryDirectory(prefix="dew-cli-smoke-", dir=work) as proj_raw:
        proj = Path(proj_raw)
        test_src = proj / "smoke_test.dew"
        test_src.write_text(
            'pub fn main() -> U32 {\n    let xs: Array<U32> = [40u32, 2u32];\n    xs[0u32] + xs[1u32]\n}\n\n'
            'test "installer smoke" {\n    assert(main() == 42u32)\n}\n',
            encoding="ascii",
        )
        test_res = subprocess.run([str(cli), "test", test_src.name], cwd=proj, env=clean_env, capture_output=True, text=True, timeout=120)
        if test_res.returncode != 0 or "1 passed, 0 failed" not in test_res.stdout.splitlines():
            raise AssertionError(f"{label}: dew test failed (rc={test_res.returncode}):\n{combined_output(test_res)}")


def assert_task_program_runs(install_dir: Path, work: Path, label: str, *, windows: bool) -> None:
    """Build and execute a native spawn/join task program using the installed CLI in an isolated workspace."""
    cli = install_dir / ("dew.exe" if windows else "dew")
    drop = {
        "DEWLINK", "DEW_ROOT", "DEW_STDLIB_DIR", "DEW_INSTALL_DIR",
        "LEAN_PATH", "DEW_LEAN_CACHE_DIR", "DEW_SEED_COMPILER", "DEW_USE_EXTERNAL_LLD",
    }
    clean_env = {k: v for k, v in os.environ.items() if k.upper() not in drop}
    with tempfile.TemporaryDirectory(prefix="dew-task-smoke-", dir=work) as proj_raw:
        proj = Path(proj_raw)
        iso_home = proj / "home"
        iso_cache = proj / "cache"
        iso_tmp = proj / "tmp"
        iso_home.mkdir()
        iso_cache.mkdir()
        iso_tmp.mkdir()
        clean_env["HOME"] = str(iso_home)
        clean_env["XDG_CACHE_HOME"] = str(iso_cache)
        clean_env["TMPDIR"] = str(iso_tmp)
        if windows:
            clean_env["USERPROFILE"] = str(iso_home)
            clean_env["LOCALAPPDATA"] = str(iso_cache)
            clean_env["TEMP"] = str(iso_tmp)
            clean_env["TMP"] = str(iso_tmp)
        (proj / "dew.json").write_text("{}\n", encoding="ascii")
        task_src = proj / "tasks.dew"
        task_src.write_text(
            "fn identity(x: U32) -> U32 { x }\n\n"
            "pub fn main() -> U32 {\n"
            "    let task = spawn identity(42u32)\n"
            "    join task\n"
            "}\n",
            encoding="ascii",
        )
        out_bin = proj / ("tasks.exe" if windows else "tasks")
        build_res = subprocess.run(
            [str(cli), "build", "-o", str(out_bin), str(task_src)],
            cwd=proj,
            env=clean_env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if build_res.returncode != 0 or not out_bin.is_file():
            raise AssertionError(
                f"{label}: dew build of task program failed (rc={build_res.returncode}):\n{combined_output(build_res)}"
            )
        run_res = subprocess.run([str(out_bin)], cwd=proj, env=clean_env, capture_output=True, text=True, timeout=60)
        if run_res.returncode != 42:
            raise AssertionError(
                f"{label}: task program exited {run_res.returncode}, expected 42:\n{combined_output(run_res)}"
            )


def assert_arrays_work(install_dir: Path, work: Path, label: str, *, windows: bool) -> None:
    """Verify stdlib/arrays.dew (Array::pop and Array::reverse) builds and passes dew test."""
    cli = install_dir / ("dew.exe" if windows else "dew")
    drop = {
        "DEWLINK", "DEW_ROOT", "DEW_STDLIB_DIR", "DEW_INSTALL_DIR",
        "LEAN_PATH", "DEW_LEAN_CACHE_DIR", "DEW_SEED_COMPILER", "DEW_USE_EXTERNAL_LLD",
    }
    clean_env = {k: v for k, v in os.environ.items() if k.upper() not in drop}
    with tempfile.TemporaryDirectory(prefix="dew-arr-smoke-", dir=work) as proj_raw:
        proj = Path(proj_raw)
        iso_home = proj / "home"
        iso_cache = proj / "cache"
        iso_tmp = proj / "tmp"
        iso_home.mkdir()
        iso_cache.mkdir()
        iso_tmp.mkdir()
        clean_env["HOME"] = str(iso_home)
        clean_env["XDG_CACHE_HOME"] = str(iso_cache)
        clean_env["TMPDIR"] = str(iso_tmp)
        if windows:
            clean_env["USERPROFILE"] = str(iso_home)
            clean_env["LOCALAPPDATA"] = str(iso_cache)
            clean_env["TEMP"] = str(iso_tmp)
            clean_env["TMP"] = str(iso_tmp)
        (proj / "dew.json").write_text("{}\n", encoding="ascii")
        src = proj / "arrays_test.dew"
        src.write_text(
            'test "arrays pop and reverse" {\n'
            '    let xs: Array<U32> = [1u32, 2u32, 42u32];\n'
            '    assert(Array::pop(&xs) is Option::Some(42u32));\n'
            '    Array::reverse(&xs);\n'
            '    assert(xs[0u32] == 2u32);\n'
            '}\n',
            encoding="ascii",
        )
        res = subprocess.run([str(cli), "test", src.name], cwd=proj, env=clean_env, capture_output=True, text=True, timeout=120)
        if res.returncode != 0 or "1 passed, 0 failed" not in res.stdout.splitlines():
            raise AssertionError(f"{label}: arrays stdlib test failed (rc={res.returncode}):\n{combined_output(res)}")


def backdate_dir_mtimes(root: Path, delta_sec: float = 60.0) -> None:
    """Backdate directory mtimes under root so any swap-then-rollback mutation is detectable."""
    target = time.time() - delta_sec
    dirs: list[Path] = [root]
    for dirpath, dirnames, _ in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        for name in dirnames:
            full = cur / name
            if not full.is_symlink():
                dirs.append(full)
    for d in reversed(dirs):
        os.utime(d, (target, target))


def snapshot_tree(root: Path) -> dict[str, tuple[str, int, bytes | str | int]]:
    """Capture every directory (mode + mtime_ns), symlink (mode + target), and file (mode + bytes) under root."""
    snap: dict[str, tuple[str, int, bytes | str | int]] = {}
    root_st = os.lstat(root)
    snap["."] = ("dir", stat.S_IMODE(root_st.st_mode), root_st.st_mtime_ns)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        rel_dir = cur.relative_to(root).as_posix()
        if rel_dir != ".":
            st = os.lstat(cur)
            snap[rel_dir] = ("dir", stat.S_IMODE(st.st_mode), st.st_mtime_ns)
        for name in sorted(dirnames):
            full = cur / name
            rel = full.relative_to(root).as_posix()
            if full.is_symlink():
                st = os.lstat(full)
                snap[rel] = ("symlink", stat.S_IMODE(st.st_mode), os.readlink(full))
        for name in sorted(filenames):
            full = cur / name
            rel = full.relative_to(root).as_posix()
            st = os.lstat(full)
            if full.is_symlink():
                snap[rel] = ("symlink", stat.S_IMODE(st.st_mode), os.readlink(full))
            else:
                snap[rel] = ("file", stat.S_IMODE(st.st_mode), full.read_bytes())
    return snap


def place_unrelated_markers(install_dir: Path, *, include_symlink: bool) -> dict[str, bytes]:
    markers = {
        "unrelated.marker": b"root marker content\n",
        ".hidden-unrelated": b"dotfile marker content\n",
        "space marker.txt": b"filename with spaces\n",
        "bin/custom-tool": b"#!/bin/sh\necho custom\n",
        "custom/deep/note.txt": b"nested user note\n",
        "runtime/user_extra.txt": b"user file inside runtime\n",
        "stdlib/user_extra.dew": b"// user file inside stdlib\n",
    }
    for rel, content in markers.items():
        path = install_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    if include_symlink:
        link = install_dir / "user-symlink"
        if not link.exists() and not link.is_symlink():
            os.symlink("unrelated.marker", link)
    return markers


def assert_unrelated_markers(install_dir: Path, markers: dict[str, bytes], label: str, *, include_symlink: bool) -> None:
    for rel, expected in markers.items():
        path = install_dir / rel
        if not path.is_file() or path.read_bytes() != expected:
            raise AssertionError(f"{label}: unrelated marker {rel!r} was lost or modified")
    if include_symlink:
        link = install_dir / "user-symlink"
        if not link.is_symlink() or os.readlink(link) != "unrelated.marker":
            raise AssertionError(f"{label}: user symlink was lost or modified")


def assert_no_lock(install_dir: Path, label: str) -> None:
    lock = install_dir.with_name(install_dir.name + ".install-lock")
    if lock.exists() or lock.is_symlink():
        raise AssertionError(f"{label}: stale install lock left behind at {lock}")


def assert_refused(res: subprocess.CompletedProcess[str], needle: str, label: str) -> None:
    out = combined_output(res)
    if res.returncode == 0:
        raise AssertionError(f"{label}: expected refusal ({needle!r}) but exited 0:\n{out}")
    # Normalize line wraps (PowerShell 5.1 ErrorRecord formatting can wrap long lines at 80/120 cols).
    collapsed_ws = re.sub(r"\s+", " ", out).lower()
    stripped_nl = re.sub(r"[\r\n]+", "", out).lower()
    target = needle.lower()
    if target not in collapsed_ws and target not in stripped_nl:
        raise AssertionError(f"{label}: expected diagnostic containing {needle!r}, got:\n{out}")


def check_unmanaged_refusal(archive: Path, work: Path, *, windows: bool, posixly_correct: bool = False) -> None:
    # 1. Root unrelated marker
    unmanaged_root = work / "unmanaged root"
    unmanaged_root.mkdir()
    m_root = unmanaged_root / "unrelated.marker"
    m_root.write_text("keep root\n", encoding="utf-8")
    res = run_installer(unmanaged_root, archive, work, windows=windows, posixly_correct=posixly_correct)
    assert_refused(res, "non-empty unmanaged directory", "unmanaged-root")
    if not m_root.is_file() or m_root.read_text(encoding="utf-8") != "keep root\n":
        raise AssertionError("unmanaged-root: marker lost or modified")
    if sorted(p.name for p in unmanaged_root.iterdir()) != ["unrelated.marker"]:
        raise AssertionError(f"unmanaged-root: dir was mutated: {list(unmanaged_root.iterdir())}")
    assert_no_lock(unmanaged_root, "unmanaged-root")

    # 2. Hidden dotfile marker only
    unmanaged_dot = work / "unmanaged dot"
    unmanaged_dot.mkdir()
    m_dot = unmanaged_dot / ".unrelated-marker"
    m_dot.write_text("keep dot\n", encoding="utf-8")
    res_dot = run_installer(unmanaged_dot, archive, work, windows=windows, posixly_correct=posixly_correct)
    assert_refused(res_dot, "non-empty unmanaged directory", "unmanaged-dot")
    if not m_dot.is_file() or m_dot.read_text(encoding="utf-8") != "keep dot\n":
        raise AssertionError("unmanaged-dot: marker lost or modified")
    assert_no_lock(unmanaged_dot, "unmanaged-dot")

    # 3. Nested directory marker only
    unmanaged_nested = work / "unmanaged nested"
    (unmanaged_nested / "bin").mkdir(parents=True)
    m_nested = unmanaged_nested / "bin" / "keep.txt"
    m_nested.write_text("keep nested\n", encoding="utf-8")
    res_nested = run_installer(unmanaged_nested, archive, work, windows=windows, posixly_correct=posixly_correct)
    assert_refused(res_nested, "non-empty unmanaged directory", "unmanaged-nested")
    if not m_nested.is_file() or m_nested.read_text(encoding="utf-8") != "keep nested\n":
        raise AssertionError("unmanaged-nested: marker lost or modified")
    assert_no_lock(unmanaged_nested, "unmanaged-nested")

    # 4. Existing regular file at destination
    not_a_dir = work / "existing-file"
    not_a_dir.write_text("do not overwrite\n", encoding="utf-8")
    res_file = run_installer(not_a_dir, archive, work, windows=windows, posixly_correct=posixly_correct)
    assert_refused(res_file, "not a directory", "regular-file")
    if not not_a_dir.is_file() or not_a_dir.read_text(encoding="utf-8") != "do not overwrite\n":
        raise AssertionError("regular-file: file lost or modified")
    assert_no_lock(not_a_dir, "regular-file")

    if windows:
        # 5w. Drive root refusal (e.g. C:\)
        res_root = run_installer(Path(work.anchor), archive, work, windows=True)
        assert_refused(res_root, "root directory", "windows-drive-root")
    else:
        # 5u. Broken symlink destination
        broken_link = work / "broken-link"
        os.symlink(work / "does-not-exist", broken_link)
        res_link = run_installer(broken_link, archive, work, windows=False, posixly_correct=posixly_correct)
        assert_refused(res_link, "symlink that does not point to a directory", "broken-link")
        if not broken_link.is_symlink():
            raise AssertionError("broken-link: symlink removed or replaced")
        assert_no_lock(broken_link, "broken-link")

        # 6u. Filesystem root refusal (including repeated-slash & dot-collapse bypass forms)
        for root_expr in ("/", "/.//.", "/tmp/..//.", "/tmp/..//.//."):
            res_slash = run_installer(root_expr, archive, work, windows=False, posixly_correct=posixly_correct)
            assert_refused(res_slash, "directly into '/'", f"root-{root_expr}")

        link_to_root = work / "link-to-root"
        os.symlink("/", link_to_root)
        res_link_root = run_installer(link_to_root, archive, work, windows=False, posixly_correct=posixly_correct)
        assert_refused(res_link_root, "directly into '/'", "symlink-to-root")
        assert_no_lock(link_to_root, "symlink-to-root")


def build_lifecycle_archives(
    base_files: dict[str, tuple[bytes, int]],
    arc_dir: Path,
    *,
    windows: bool,
    tar_gz: bool,
    stubs: dict[str, bytes] | None = None,
) -> dict[str, Path]:
    """Build immutable lifecycle test archives once so multi-shell runs reuse them."""
    ext = ".tar.gz" if tar_gz else ".zip"
    arcs: dict[str, Path] = {}

    v1 = arc_dir / f"v1{ext}"
    write_archive(v1, {
        **base_files,
        "LICENSE": (b"MIT v1\n", 0o644),
        "runtime/common.dew": (b"// v1 common\n", 0o644),
        "runtime/obsolete_only/gone.dew": (b"// obsolete only\n", 0o644),
        "runtime/kept_dir/old.dew": (b"// old in kept dir\n", 0o644),
        "stdlib/core.dew": (b"// v1 stdlib\n", 0o644),
        "file_to_dir": (b"v1 regular file\n", 0o644),
    }, tar_gz=tar_gz)
    arcs["v1"] = v1

    v2 = arc_dir / f"v2{ext}"
    write_archive(v2, {
        **base_files,
        "LICENSE": (b"MIT v2\n", 0o644),
        "runtime/common.dew": (b"// v2 common\n", 0o644),
        "runtime/new_sub/added.dew": (b"// v2 added\n", 0o644),
        "stdlib/core.dew": (b"// v2 stdlib\n", 0o644),
        "file_to_dir/nested.txt": (b"v2 nested file\n", 0o644),
    }, tar_gz=tar_gz)
    arcs["v2"] = v2

    corrupt = arc_dir / f"corrupt{ext}"
    corrupt.write_bytes(b"not a valid archive payload")
    arcs["corrupt"] = corrupt

    v2_lean = arc_dir / f"v2_lean{ext}"
    write_archive(v2_lean, {
        **base_files,
        "LICENSE": (b"MIT v2 lean\n", 0o644),
        "stdlib/lean/Std/Data/HashMap.lean": (b"-- v2 shipped HashMap\n", 0o644),
    }, tar_gz=tar_gz)
    arcs["v2_lean"] = v2_lean

    case_v1 = arc_dir / f"case_v1{ext}"
    write_archive(case_v1, {
        **base_files,
        "stdlib/lean/TEST.lean": (b"-- v1 TEST.lean\n", 0o644),
    }, tar_gz=tar_gz)
    arcs["case_v1"] = case_v1

    case_v2 = arc_dir / f"case_v2{ext}"
    write_archive(case_v2, {
        **base_files,
        "stdlib/lean/Test.lean": (b"-- v2 Test.lean\n", 0o644),
    }, tar_gz=tar_gz)
    arcs["case_v2"] = case_v2

    if not windows:
        assert stubs is not None
        fail_after = arc_dir / f"fail_after{ext}"
        write_archive(fail_after, {
            **base_files,
            "dewtest": (stubs["fail_after_dewtest"], 0o755),
            "LICENSE": (b"MIT BAD\n", 0o644),
            "runtime/new_fail_dir/level2/x.dew": (b"// bad\n", 0o644),
            "file_to_dir/sub.txt": (b"bad dir\n", 0o644),
        }, tar_gz=tar_gz)
        arcs["fail_after"] = fail_after

        bad_blocker = arc_dir / f"fail_blocker{ext}"
        write_archive(bad_blocker, {
            **base_files,
            "dewtest": (stubs["blocker_dewtest"], 0o755),
            "LICENSE": (b"MIT BAD\n", 0o644),
            "file_to_dir/sub.txt": (b"bad dir\n", 0o644),
        }, tar_gz=tar_gz)
        arcs["fail_blocker"] = bad_blocker

        shipped_bad_dew = arc_dir / f"shipped_bad_dew{ext}"
        write_archive(shipped_bad_dew, {
            **base_files,
            "dew": (b"#!/bin/sh\necho fake\n", 0o755),
        }, tar_gz=tar_gz)
        arcs["shipped_bad_dew"] = shipped_bad_dew

        for idx, bad_name in enumerate(("note\r", "bad\nname", "#readme", ".DEWDROP-MANIFEST")):
            bad_arc = arc_dir / f"bad_name_{idx}{ext}"
            write_archive(bad_arc, {
                **base_files,
                bad_name: (b"payload\n", 0o644),
            }, tar_gz=tar_gz)
            arcs[f"bad_name_{idx}"] = bad_arc

    return arcs


def check_lifecycle_and_preservation(
    base_files: dict[str, tuple[bytes, int]],
    source: Path,
    work: Path,
    *,
    windows: bool,
    tar_gz: bool,
    stubs: dict[str, bytes] | None = None,
    shell_cmd: list[str] | None = None,
    posixly_correct: bool = False,
    precomputed_archives: dict[str, Path] | None = None,
) -> None:
    compiler = "dewdrop.exe" if windows else "dewdrop"
    compiler_bytes = base_files[compiler][0]
    label_prefix = "win" if windows else " ".join(shell_cmd or ["sh"])
    if posixly_correct and not windows:
        label_prefix += "+POSIX"

    arcs = precomputed_archives
    if arcs is None:
        arc_dir = work / ".arcs"
        arc_dir.mkdir(exist_ok=True)
        arcs = build_lifecycle_archives(base_files, arc_dir, windows=windows, tar_gz=tar_gz, stubs=stubs)
    v1 = arcs["v1"]
    v2 = arcs["v2"]

    # 1. Clean install into pre-existing empty directory (with spaces; brackets and /.//. normalization on Unix)
    empty_dest = work / ("empty dest [1]" if not windows else "empty dest")
    empty_dest.mkdir()
    install_arg: Path | str = f"{empty_dest}/.//." if not windows else empty_dest
    run_installer(install_arg, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    assert_compiles(empty_dest, compiler, source, f"{label_prefix}:clean-empty")
    assert_cli_works(empty_dest, work, f"{label_prefix}:clean-empty", windows=windows)
    manifest_text = (empty_dest / MANIFEST_NAME).read_text(encoding="utf-8")
    if "# dewdrop-install-manifest v1" not in manifest_text or "runtime/common.dew" not in manifest_text:
        raise AssertionError(f"{label_prefix}: manifest missing expected entries:\n{manifest_text}")
    assert_no_lock(empty_dest, f"{label_prefix}:clean-empty")
    if (empty_dest / "..install-lock").exists():
        raise AssertionError(f"{label_prefix}: normalize_install_dir leaked ..install-lock inside empty_dest")

    # Place unrelated files across root, dotfiles, spaces, bin/, runtime/, stdlib/, and obsolete subdir
    markers = place_unrelated_markers(empty_dest, include_symlink=not windows)
    stay_file = empty_dest / "runtime" / "kept_dir" / "user_stay.txt"
    stay_file.write_bytes(b"must survive pruning\n")

    dewtest_name = "dewtest.exe" if windows else "dewtest"
    dewtest_bytes = base_files[dewtest_name][0]

    def assert_v1_intact(stage_label: str, *, verify_cli: bool = True) -> None:
        if (empty_dest / compiler).read_bytes() != compiler_bytes:
            raise AssertionError(f"{stage_label}: compiler was not preserved/restored")
        if (empty_dest / dewtest_name).read_bytes() != dewtest_bytes:
            raise AssertionError(f"{stage_label}: {dewtest_name} was not preserved/restored")
        if (empty_dest / "LICENSE").read_bytes() != b"MIT v1\n":
            raise AssertionError(f"{stage_label}: LICENSE was not preserved/restored")
        if (empty_dest / "runtime" / "common.dew").read_bytes() != b"// v1 common\n":
            raise AssertionError(f"{stage_label}: runtime/common.dew was not preserved/restored")
        if (empty_dest / "stdlib" / "core.dew").read_bytes() != b"// v1 stdlib\n":
            raise AssertionError(f"{stage_label}: stdlib/core.dew was not preserved/restored")
        if not (empty_dest / "file_to_dir").is_file() or (empty_dest / "file_to_dir").read_bytes() != b"v1 regular file\n":
            raise AssertionError(f"{stage_label}: file_to_dir was not preserved/restored")
        if (empty_dest / "runtime" / "obsolete_only" / "gone.dew").read_bytes() != b"// obsolete only\n":
            raise AssertionError(f"{stage_label}: obsolete managed file was not preserved/restored")
        if (empty_dest / MANIFEST_NAME).read_text(encoding="utf-8") != manifest_text:
            raise AssertionError(f"{stage_label}: {MANIFEST_NAME} content was not preserved/restored")
        if (empty_dest / "runtime" / "new_sub").exists():
            raise AssertionError(f"{stage_label}: newly created runtime/new_sub leaked after rollback")
        assert_compiles(empty_dest, compiler, source, stage_label)
        if verify_cli:
            assert_cli_works(empty_dest, work, stage_label, windows=windows)
        assert_unrelated_markers(empty_dest, markers, stage_label, include_symlink=not windows)
        if stay_file.read_bytes() != b"must survive pruning\n":
            raise AssertionError(f"{stage_label}: stay_file lost")
        assert_no_lock(empty_dest, stage_label)

    # 2. Rollback on corrupt archive
    corrupt = arcs["corrupt"]
    r_corrupt = run_installer(empty_dest, corrupt, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    if r_corrupt.returncode == 0:
        raise AssertionError(f"{label_prefix}: corrupt archive unexpectedly succeeded")
    assert_v1_intact(f"{label_prefix}:after-corrupt", verify_cli=False)

    # 3. Unmanaged colliding file refusal on manifest-managed install
    collision_path = empty_dest / "runtime" / "new_sub" / "added.dew"
    collision_path.parent.mkdir(parents=True, exist_ok=True)
    collision_path.write_bytes(b"user unmanaged file colliding with v2\n")
    r_col = run_installer(empty_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_col, "unmanaged existing file", f"{label_prefix}:collision")
    if collision_path.read_bytes() != b"user unmanaged file colliding with v2\n":
        raise AssertionError(f"{label_prefix}: unmanaged colliding file was modified")
    collision_path.unlink()
    collision_path.parent.rmdir()
    assert_v1_intact(f"{label_prefix}:after-collision", verify_cli=False)

    # 4. Mid-swap rollback (cross-platform!)
    if windows:
        # Hold stdlib/core.dew open without FILE_SHARE_DELETE so Move-Item fails mid-swap
        # after .dewdrop-manifest, obsolete files, dewdrop.exe, file_to_dir\nested.txt, LICENSE, and runtime\* moved.
        with open(empty_dest / "stdlib" / "core.dew", "rb"):
            r_win_mid = run_installer(empty_dest, v2, work, windows=True)
        if r_win_mid.returncode == 0:
            raise AssertionError("win: mid-swap locked-file upgrade unexpectedly succeeded")
        assert_v1_intact("win:after-mid-swap-rollback")
    else:
        # 4a. Fails-after-move (includes obsolete removal, 2-level nested new subdirs, and file->dir transition)
        fail_after = arcs["fail_after"]
        r_fam = run_installer(empty_dest, fail_after, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_fam, "post-swap dewtest failure", f"{label_prefix}:fails-after-move")
        if (empty_dest / "runtime" / "new_fail_dir").exists():
            raise AssertionError(f"{label_prefix}: fails-after-move leaked newly created directory")
        assert_v1_intact(f"{label_prefix}:after-fails-after-move")

        # 4b. Simulated mid-install failure (read-only runtime/ causes mv failure halfway through apply)
        if not (hasattr(os, "geteuid") and os.geteuid() == 0):
            rt_dir = empty_dest / "runtime"
            os.chmod(rt_dir, 0o555)
            try:
                r_mid = run_installer(empty_dest, v2, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
            finally:
                os.chmod(rt_dir, 0o755)
            if r_mid.returncode == 0:
                raise AssertionError(f"{label_prefix}: mid-install failure unexpectedly succeeded")
            assert_v1_intact(f"{label_prefix}:after-mid-fail")

        # 4c. Failed clean install into nonexistent dir vs pre-existing empty dir
        fresh_fail = work / "fresh-fail"
        r_fresh = run_installer(fresh_fail, fail_after, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        if r_fresh.returncode == 0 or fresh_fail.exists():
            raise AssertionError(f"{label_prefix}: failed clean install left directory behind at {fresh_fail}")
        assert_no_lock(fresh_fail, f"{label_prefix}:fresh-fail")

        empty_fail = work / "empty-fail"
        empty_fail.mkdir()
        r_efail = run_installer(empty_fail, fail_after, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        if r_efail.returncode == 0 or not empty_fail.is_dir() or list(empty_fail.iterdir()):
            raise AssertionError(f"{label_prefix}: failed clean install into empty dir did not leave it empty")
        assert_no_lock(empty_fail, f"{label_prefix}:empty-fail")

        # 4d. File->dir rollback when a file appears inside the newly created dir before rollback:
        # must NOT move backed-up regular file into file_to_dir/file_to_dir and must keep backup in lock!
        survive_dest = work / "survive-dir-rollback"
        run_installer(survive_dest, v1, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        bad_blocker = arcs["fail_blocker"]
        r_blk = run_installer(survive_dest, bad_blocker, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_blk, "rollback cannot restore", f"{label_prefix}:file-to-dir-blocked-rollback")
        if "backup files preserved" not in combined_output(r_blk).lower():
            raise AssertionError(f"{label_prefix}: missing backup-preserved warning:\n{combined_output(r_blk)}")
        if (survive_dest / "file_to_dir" / "file_to_dir").exists():
            raise AssertionError(f"{label_prefix}: rollback misplaced backed-up file inside surviving directory")
        lock_survive = survive_dest.with_name(survive_dest.name + ".install-lock")
        saved_backup = lock_survive / "backup" / "file_to_dir"
        if not saved_backup.is_file() or saved_backup.read_bytes() != b"v1 regular file\n":
            raise AssertionError(f"{label_prefix}: rollback did not preserve backup in {lock_survive}")
        shutil.rmtree(lock_survive)

    # 5. Successful upgrade v1 -> v2 preserving ALL unrelated files and pruning obsolete managed files
    run_installer(empty_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    assert_compiles(empty_dest, compiler, source, f"{label_prefix}:upgraded-v2")
    assert_cli_works(empty_dest, work, f"{label_prefix}:upgraded-v2", windows=windows)
    if (empty_dest / "LICENSE").read_bytes() != b"MIT v2\n":
        raise AssertionError(f"{label_prefix}: LICENSE not updated to v2")
    if (empty_dest / "runtime" / "common.dew").read_bytes() != b"// v2 common\n":
        raise AssertionError(f"{label_prefix}: runtime/common.dew not updated to v2")
    if (empty_dest / "runtime" / "new_sub" / "added.dew").read_bytes() != b"// v2 added\n":
        raise AssertionError(f"{label_prefix}: runtime/new_sub/added.dew missing in v2")
    if (empty_dest / "file_to_dir" / "nested.txt").read_bytes() != b"v2 nested file\n":
        raise AssertionError(f"{label_prefix}: file_to_dir/nested.txt missing in v2")
    if (empty_dest / "runtime" / "obsolete_only").exists():
        raise AssertionError(f"{label_prefix}: empty obsolete directory was not pruned")
    if (empty_dest / "runtime" / "kept_dir" / "old.dew").exists():
        raise AssertionError(f"{label_prefix}: obsolete managed file was not removed")
    if stay_file.read_bytes() != b"must survive pruning\n":
        raise AssertionError(f"{label_prefix}: user file inside obsolete directory was lost")
    assert_unrelated_markers(empty_dest, markers, f"{label_prefix}:upgraded-v2", include_symlink=not windows)
    assert_no_lock(empty_dest, f"{label_prefix}:upgraded-v2")

    # 6. Directory collision refusal (file_to_dir/ is a directory in v2; v1 has file_to_dir as a regular file)
    r_dir_col = run_installer(empty_dest, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_dir_col, "overwrite directory", f"{label_prefix}:dir-collision")
    if (empty_dest / "LICENSE").read_bytes() != b"MIT v2\n":
        raise AssertionError(f"{label_prefix}: install mutated on directory-collision refusal")
    assert_unrelated_markers(empty_dest, markers, f"{label_prefix}:dir-collision", include_symlink=not windows)
    assert_no_lock(empty_dest, f"{label_prefix}:dir-collision")

    # 7. Malformed .dewdrop-manifest refusal (directory or symlink must fail closed even when dewdrop binary exists)
    bad_manifest_dir = work / "bad-manifest-dir"
    run_installer(bad_manifest_dir, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    (bad_manifest_dir / MANIFEST_NAME).unlink()
    (bad_manifest_dir / MANIFEST_NAME).mkdir()
    r_bm_dir = run_installer(bad_manifest_dir, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_bm_dir, f"invalid '{MANIFEST_NAME}'", f"{label_prefix}:manifest-as-dir")
    if list((bad_manifest_dir / MANIFEST_NAME).iterdir()):
        raise AssertionError(f"{label_prefix}: installer wrote inside directory {MANIFEST_NAME}")
    if (bad_manifest_dir / "LICENSE").read_bytes() != b"MIT v1\n":
        raise AssertionError(f"{label_prefix}: install mutated when {MANIFEST_NAME} was a directory")
    assert_no_lock(bad_manifest_dir, f"{label_prefix}:manifest-as-dir")

    if not windows:
        outside_mf_dir = work / "outside-manifest-dir"
        outside_mf_dir.mkdir()
        (bad_manifest_dir / MANIFEST_NAME).rmdir()
        os.symlink(outside_mf_dir, bad_manifest_dir / MANIFEST_NAME)
        r_bm_symdir = run_installer(bad_manifest_dir, v2, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_bm_symdir, f"invalid '{MANIFEST_NAME}'", f"{label_prefix}:manifest-symlink-dir")
        if list(outside_mf_dir.iterdir()):
            raise AssertionError(f"{label_prefix}: installer wrote through symlinked {MANIFEST_NAME} into {outside_mf_dir}")
        assert_no_lock(bad_manifest_dir, f"{label_prefix}:manifest-symlink-dir")

        outside_mf_file = work / "outside-manifest-file.txt"
        outside_mf_file.write_text("external\n", encoding="utf-8")
        (bad_manifest_dir / MANIFEST_NAME).unlink()
        os.symlink(outside_mf_file, bad_manifest_dir / MANIFEST_NAME)
        r_bm_symfile = run_installer(bad_manifest_dir, v2, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_bm_symfile, f"invalid '{MANIFEST_NAME}'", f"{label_prefix}:manifest-symlink-file")
        if not (bad_manifest_dir / MANIFEST_NAME).is_symlink() or outside_mf_file.read_text(encoding="utf-8") != "external\n":
            raise AssertionError(f"{label_prefix}: symlinked {MANIFEST_NAME} or target was mutated")
        assert_no_lock(bad_manifest_dir, f"{label_prefix}:manifest-symlink-file")

    # 7b. Reject missing, unsupported (v2), or wrong-case (V1) manifest headers
    for hdr_idx, (hdr_label, hdr_content) in enumerate((
        ("v2-header", "# dewdrop-install-manifest v2\nLICENSE\n"),
        ("wrong-case-header", "# dewdrop-install-manifest V1\nLICENSE\n"),
        ("headerless", "victim.txt\n"),
        ("empty-manifest", ""),
    )):
        hdr_dir = work / f"bad-manifest-header-{hdr_idx}"
        hdr_dir.mkdir()
        (hdr_dir / MANIFEST_NAME).write_text(hdr_content, encoding="utf-8")
        victim = hdr_dir / "victim.txt"
        victim.write_text("must not be deleted\n", encoding="utf-8")
        r_hdr = run_installer(hdr_dir, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_hdr, "unsupported or corrupt existing manifest header", f"{label_prefix}:{hdr_label}")
        if not victim.is_file() or victim.read_text(encoding="utf-8") != "must not be deleted\n":
            raise AssertionError(f"{label_prefix}:{hdr_label}: unrelated file was deleted or modified")
        assert_no_lock(hdr_dir, f"{label_prefix}:{hdr_label}")

    # 8a. Legacy pre-manifest collision refusal (only dewdrop/dewdrop.exe has established ownership)
    v2_lean = arcs["v2_lean"]
    legacy_col_dest = work / "legacy collision dest"
    legacy_col_dest.mkdir()
    legacy_compiler_sentinel = b"legacy old dewdrop compiler sentinel\n"
    (legacy_col_dest / compiler).write_bytes(legacy_compiler_sentinel)
    if not windows:
        os.chmod(legacy_col_dest / compiler, 0o755)
    legacy_col_markers = place_unrelated_markers(legacy_col_dest, include_symlink=not windows)
    user_hashmap = legacy_col_dest / "stdlib" / "lean" / "Std" / "Data" / "HashMap.lean"
    user_hashmap.parent.mkdir(parents=True, exist_ok=True)
    user_hashmap.write_bytes(b"-- user-owned HashMap.lean\n")
    r_leg_col = run_installer(
        legacy_col_dest, v2_lean, work,
        windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct,
    )
    assert_refused(r_leg_col, "legacy pre-manifest upgrade", f"{label_prefix}:legacy-collision")
    if (legacy_col_dest / compiler).read_bytes() != legacy_compiler_sentinel:
        raise AssertionError(f"{label_prefix}: legacy collision mutated compiler")
    if (legacy_col_dest / "LICENSE").exists():
        raise AssertionError(f"{label_prefix}: legacy collision unexpectedly installed LICENSE")
    if user_hashmap.read_bytes() != b"-- user-owned HashMap.lean\n":
        raise AssertionError(f"{label_prefix}: legacy collision overwrote user HashMap.lean")
    if (legacy_col_dest / MANIFEST_NAME).exists():
        raise AssertionError(f"{label_prefix}: legacy collision wrote {MANIFEST_NAME}")
    assert_unrelated_markers(legacy_col_dest, legacy_col_markers, f"{label_prefix}:legacy-collision", include_symlink=not windows)
    assert_no_lock(legacy_col_dest, f"{label_prefix}:legacy-collision")

    # 8b. Successful legacy pre-manifest migration (compiler-only legacy dir + unrelated markers, no colliding files)
    legacy_dest = work / "legacy dest"
    legacy_dest.mkdir()
    (legacy_dest / compiler).write_bytes(compiler_bytes)
    if not windows:
        os.chmod(legacy_dest / compiler, 0o755)
    legacy_markers = place_unrelated_markers(legacy_dest, include_symlink=not windows)
    run_installer(legacy_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    assert_compiles(legacy_dest, compiler, source, f"{label_prefix}:legacy-upgrade")
    if not (legacy_dest / MANIFEST_NAME).is_file():
        raise AssertionError(f"{label_prefix}: legacy upgrade did not write {MANIFEST_NAME}")
    if (legacy_dest / "LICENSE").read_bytes() != b"MIT v2\n":
        raise AssertionError(f"{label_prefix}: legacy upgrade did not install LICENSE")
    if (legacy_dest / "runtime" / "common.dew").read_bytes() != b"// v2 common\n":
        raise AssertionError(f"{label_prefix}: legacy upgrade did not install runtime/common.dew")
    assert_unrelated_markers(legacy_dest, legacy_markers, f"{label_prefix}:legacy-upgrade", include_symlink=not windows)
    assert_no_lock(legacy_dest, f"{label_prefix}:legacy-upgrade")

    # 8c. Hard link vs true case-only rename handling
    case_probe = work / "CaseSensitivityProbe"
    case_probe.write_bytes(b"p")
    is_case_sensitive_fs = not (work / "casesensitivityprobe").exists()
    case_probe.unlink()

    case_v1 = arcs["case_v1"]
    case_v2 = arcs["case_v2"]

    if is_case_sensitive_fs:
        # Case-sensitive FS: unmanaged hard link MUST NOT be mistaken for a case-only rename!
        hl_dest = work / "hardlink-case-dest"
        run_installer(hl_dest, case_v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        hl_manifest = (hl_dest / MANIFEST_NAME).read_text(encoding="utf-8")
        orig_upper = hl_dest / "stdlib" / "lean" / "TEST.lean"
        user_hardlink = hl_dest / "stdlib" / "lean" / "Test.lean"
        os.link(orig_upper, user_hardlink)
        r_hl = run_installer(hl_dest, case_v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_hl, "unmanaged hard link", f"{label_prefix}:hardlink-case-collision")
        if not orig_upper.is_file() or orig_upper.read_bytes() != b"-- v1 TEST.lean\n":
            raise AssertionError(f"{label_prefix}: hard-link rollback did not restore stdlib/lean/TEST.lean")
        if not user_hardlink.is_file() or user_hardlink.read_bytes() != b"-- v1 TEST.lean\n":
            raise AssertionError(f"{label_prefix}: hard-link refusal lost or modified unmanaged stdlib/lean/Test.lean")
        if (hl_dest / MANIFEST_NAME).read_text(encoding="utf-8") != hl_manifest:
            raise AssertionError(f"{label_prefix}: hard-link rollback did not restore {MANIFEST_NAME}")
        assert_compiles(hl_dest, compiler, source, f"{label_prefix}:after-hardlink-rollback")
        assert_no_lock(hl_dest, f"{label_prefix}:hardlink-case-collision")

        if not windows:
            # Also verify the true case-only rename path succeeds when moving the obsolete file
            # removes the case alias (simulating case-insensitive APFS unlink semantics).
            sim_dest = work / "sim-case-rename-dest"
            run_installer(sim_dest, case_v1, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
            os.link(sim_dest / "stdlib" / "lean" / "TEST.lean", sim_dest / "stdlib" / "lean" / "Test.lean")
            script_text = (ROOT / "scripts/install.sh").read_text(encoding="utf-8")
            lib_text = script_text.rsplit('\nmain "$@"\n', 1)[0] + "\n"
            sim_lib = work / "sim_case_lib.sh"
            sim_lib.write_text(lib_text, encoding="utf-8")
            sh_exec = shell_cmd or ["sh"]
            sim_env = os.environ.copy()
            if posixly_correct:
                sim_env["POSIXLY_CORRECT"] = "1"
            r_sim = subprocess.run(
                [
                    *sh_exec, "-eu", "-c",
                    (
                        f'. "{sim_lib}"\n'
                        'orig_backup_managed_file() {\n'
                        '  bmf_rel="$1"\n'
                        '  bmf_src="$DEW_INSTALL_DIR/$bmf_rel"\n'
                        '  bmf_dst="$backup_dir/$bmf_rel"\n'
                        '  mkdir -p -- "$(dirname -- "$bmf_dst")"\n'
                        '  printf "%s\\n" "$bmf_rel" >> "$backed_up_list"\n'
                        '  mv -- "$bmf_src" "$bmf_dst"\n'
                        '}\n'
                        'backup_managed_file() {\n'
                        '  orig_backup_managed_file "$1"\n'
                        '  if [ "$1" = "stdlib/lean/TEST.lean" ]; then\n'
                        '    rm -f -- "$DEW_INSTALL_DIR/stdlib/lean/Test.lean"\n'
                        '  fi\n'
                        '}\n'
                        f'main --dir "{sim_dest}" --no-modify-path --no-skills --archive "{case_v2}"\n'
                    ),
                ],
                cwd=work, env=sim_env, capture_output=True, text=True,
            )
            if r_sim.returncode != 0:
                raise AssertionError(f"{label_prefix}: simulated case-only rename failed:\n{r_sim.stderr}\n{r_sim.stdout}")
            if (sim_dest / "stdlib" / "lean" / "TEST.lean").exists():
                raise AssertionError(f"{label_prefix}: old uppercase file survived simulated case-only rename")
            if (sim_dest / "stdlib" / "lean" / "Test.lean").read_bytes() != b"-- v2 Test.lean\n":
                raise AssertionError(f"{label_prefix}: new case-only renamed file missing or wrong content")
            if "stdlib/lean/Test.lean" not in (sim_dest / MANIFEST_NAME).read_text(encoding="utf-8"):
                raise AssertionError(f"{label_prefix}: manifest missing renamed stdlib/lean/Test.lean")
            assert_no_lock(sim_dest, f"{label_prefix}:sim-case-rename")
    else:
        # Case-insensitive FS (Windows NTFS / macOS APFS): true case-only rename must succeed cleanly!
        ci_dest = work / "case-insensitive-rename-dest"
        run_installer(ci_dest, case_v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        run_installer(ci_dest, case_v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        lean_dir = ci_dest / "stdlib" / "lean"
        names = [p.name for p in lean_dir.iterdir()]
        if names != ["Test.lean"]:
            raise AssertionError(f"{label_prefix}: case-only rename did not update filename casing: {names}")
        if (lean_dir / "Test.lean").read_bytes() != b"-- v2 Test.lean\n":
            raise AssertionError(f"{label_prefix}: case-only rename did not update file content")
        if "stdlib/lean/Test.lean" not in (ci_dest / MANIFEST_NAME).read_text(encoding="utf-8"):
            raise AssertionError(f"{label_prefix}: case-only rename did not update {MANIFEST_NAME}")
        assert_no_lock(ci_dest, f"{label_prefix}:case-insensitive-rename")

    # 8d. Verify ONLY skills shipped in the archive are linked (must NOT link or overwrite an unshipped
    # user skills/dewdrop-language/SKILL.md), and reject archives shipping a script 'dew' binary.
    unshipped_dest = work / "unshipped-skill-dest"
    run_installer(unshipped_dest, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    unshipped_skill = unshipped_dest / "skills" / "dewdrop-language" / "SKILL.md"
    unshipped_skill.parent.mkdir(parents=True, exist_ok=True)
    unshipped_skill.write_bytes(b"user-owned unshipped skill\n")
    fake_profile = work / "unshipped-profile"
    fake_codex = fake_profile / ".codex"
    fake_codex.mkdir(parents=True, exist_ok=True)
    unshipped_env = {
        "HOME": str(fake_profile),
        "USERPROFILE": str(fake_profile),
        "CODEX_HOME": str(fake_codex),
        "CLAUDE_CONFIG_DIR": str(fake_profile / ".claude"),
        "DEW_NO_SKILLS": "0",
    }
    run_installer(
        unshipped_dest, v2, work,
        windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct,
        no_skills=False, extra_env=unshipped_env, check=True,
    )
    if unshipped_skill.read_bytes() != b"user-owned unshipped skill\n":
        raise AssertionError(f"{label_prefix}: upgrade without shipped skill modified unrelated user skill")
    if os.path.lexists(fake_profile / ".agents" / "skills" / "dewdrop-language") or os.path.lexists(fake_codex / "skills" / "dewdrop-language"):
        raise AssertionError(f"{label_prefix}: upgrade without shipped skill linked an unshipped user skill into agent profile")
    assert_compiles(unshipped_dest, compiler, source, f"{label_prefix}:unshipped-skill")
    assert_cli_works(unshipped_dest, work, f"{label_prefix}:unshipped-skill", windows=windows)
    assert_no_lock(unshipped_dest, f"{label_prefix}:unshipped-skill")

    if not windows:
        # Reject an otherwise complete archive whose 'dew' binary is a #! script.
        shipped_bad_dew = arcs["shipped_bad_dew"]
        bad_dew_dest = work / "shipped-bad-dew-dest"
        r_bad_dew = run_installer(bad_dew_dest, shipped_bad_dew, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_bad_dew, "is a script instead of a compiled dew binary", f"{label_prefix}:shipped-script-dew")
        if bad_dew_dest.exists():
            raise AssertionError(f"{label_prefix}: shipped script dew created destination")
        assert_no_lock(bad_dew_dest, f"{label_prefix}:shipped-script-dew")

    # 9. Non-vacuous symlink / junction ancestor refusal (outside_dir is empty; target file MUST NOT be created!)
    sym_anc_dest = work / "symlink-ancestor"
    run_installer(sym_anc_dest, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    outside_dir = work / "outside-target"
    outside_dir.mkdir()
    link_anc = sym_anc_dest / "runtime" / "new_sub"
    if windows:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link_anc), str(outside_dir)], check=True, capture_output=True)
    else:
        os.symlink(outside_dir, link_anc)
    r_sym_anc = run_installer(sym_anc_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_sym_anc, "symlinked directory", f"{label_prefix}:symlink-ancestor-new")
    if (outside_dir / "added.dew").exists():
        raise AssertionError(f"{label_prefix}: installer wrote through symlinked/junction ancestor into {outside_dir}")
    assert_no_lock(sym_anc_dest, f"{label_prefix}:symlink-ancestor-new")

    # Also test symlinked/junction ancestor of an OBSOLETE managed file!
    obs_anc_dest = work / "symlink-obsolete-ancestor"
    run_installer(obs_anc_dest, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    outside_obs = work / "outside-obsolete"
    outside_obs.mkdir()
    outside_gone = outside_obs / "gone.dew"
    outside_gone.write_text("outside precious file\n", encoding="utf-8")
    shutil.rmtree(obs_anc_dest / "runtime" / "obsolete_only")
    if windows:
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(obs_anc_dest / "runtime" / "obsolete_only"), str(outside_obs)],
            check=True, capture_output=True,
        )
    else:
        os.symlink(outside_obs, obs_anc_dest / "runtime" / "obsolete_only")
    r_obs_anc = run_installer(obs_anc_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_obs_anc, "symlinked directory", f"{label_prefix}:symlink-ancestor-obsolete")
    if not outside_gone.is_file() or outside_gone.read_text(encoding="utf-8") != "outside precious file\n":
        raise AssertionError(f"{label_prefix}: installer deleted or modified file through obsolete symlinked ancestor")
    assert_no_lock(obs_anc_dest, f"{label_prefix}:symlink-ancestor-obsolete")

    if not windows:
        # 10. Reject unsafe archive member names: CR, LF, leading '#', and case-variant .DEWDROP-MANIFEST
        # (including Turkish UTF-8 locale to verify ASCII case-folding of 'I' in MANIFEST).
        for idx, (arc_key, bad_name, expected_msg, extra_env) in enumerate((
            ("bad_name_0", "note\r", "carriage return", None),
            ("bad_name_1", "bad\nname", "embedded newline", None),
            ("bad_name_2", "#readme", "unsafe relative path", None),
            ("bad_name_3", ".DEWDROP-MANIFEST", "reserved manifest path", None),
            ("bad_name_3", ".DEWDROP-MANIFEST", "reserved manifest path", {"LC_ALL": "tr_TR.UTF-8"}),
        )):
            bad_arc = arcs[arc_key]
            bad_target = work / f"bad_target_{idx}"
            r_bad_name = run_installer(
                bad_target, bad_arc, work,
                windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, extra_env=extra_env,
            )
            assert_refused(r_bad_name, expected_msg, f"{label_prefix}:unsafe-name-{idx}-{bad_name!r}")
            if bad_target.exists():
                raise AssertionError(f"{label_prefix}: unsafe archive name {bad_name!r} created destination")
            assert_no_lock(bad_target, f"{label_prefix}:unsafe-name-{idx}-{bad_name!r}")

        # 11. Symlinked install root pointing to a real directory
        real_target = work / "symlink-target"
        real_target.mkdir()
        link_dest = work / "symlink-dest"
        os.symlink(real_target, link_dest)
        run_installer(link_dest, v1, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        if not link_dest.is_symlink():
            raise AssertionError(f"{label_prefix}: install replaced symlink destination with a directory")
        (real_target / "target-marker.txt").write_text("keep through symlink\n", encoding="utf-8")
        run_installer(link_dest, v2, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        if not link_dest.is_symlink():
            raise AssertionError(f"{label_prefix}: upgrade replaced symlink destination with a directory")
        if (real_target / "target-marker.txt").read_text(encoding="utf-8") != "keep through symlink\n":
            raise AssertionError(f"{label_prefix}: marker lost through symlinked install dir")
        assert_no_lock(link_dest, f"{label_prefix}:symlink-dest")


def check_h01_incomplete_and_isolation(
    base_files: dict[str, tuple[bytes, int]],
    source: Path,
    work: Path,
    *,
    windows: bool,
    tar_gz: bool,
    stubs: dict[str, bytes] | None = None,
    posixly_correct: bool = False,
) -> None:
    """H01: Reject incomplete/broken archives before mutating a working install and isolate smoke checks."""
    ext = ".tar.gz" if tar_gz else ".zip"
    req_bins = REQUIRED_BINS_WIN if windows else REQUIRED_BINS_UNIX
    compiler = req_bins[0]
    dew_name = req_bins[1]
    dewlink_name = req_bins[2]
    dewfmt_name = req_bins[3]
    dewtest_name = req_bins[4]
    compiler_bytes = base_files[compiler][0]

    # Establish a working manifest-managed installation with user markers.
    v1 = work / f"h01_v1{ext}"
    write_archive(v1, {**base_files, "LICENSE": (b"MIT h01 v1\n", 0o644)}, tar_gz=tar_gz)
    dest = work / "working-install"
    r_v1 = run_installer(dest, v1, work, windows=windows, posixly_correct=posixly_correct, check=True)
    if "(--list)" in combined_output(r_v1):
        raise AssertionError(
            f"h01:initial: unexpectedly fell back to --list when host link toolchain is present:\n{combined_output(r_v1)}"
        )
    assert_compiles(dest, compiler, source, "h01:initial")
    assert_cli_works(dest, work, "h01:initial", windows=windows)
    assert_task_program_runs(dest, work, "h01:initial-task", windows=windows)
    markers = place_unrelated_markers(dest, include_symlink=not windows)
    orig_manifest = (dest / MANIFEST_NAME).read_text(encoding="utf-8")
    backdate_dir_mtimes(dest)

    initial_tree = snapshot_tree(dest)

    def assert_working_intact(label: str, *, verify_exec: bool = False) -> None:
        current_tree = snapshot_tree(dest)
        if current_tree != initial_tree:
            missing = sorted(set(initial_tree) - set(current_tree))
            extra = sorted(set(current_tree) - set(initial_tree))
            changed = sorted(k for k in (set(initial_tree) & set(current_tree)) if current_tree[k] != initial_tree[k])
            raise AssertionError(
                f"h01:{label}: destination tree mutated (missing={missing[:5]}, extra={extra[:5]}, changed={changed[:5]})"
            )
        assert_no_lock(dest, f"h01:{label}")
        if verify_exec:
            assert_compiles(dest, compiler, source, f"h01:{label}")
            assert_cli_works(dest, work, f"h01:{label}", windows=windows)

    def assert_rejected_upgrade_and_clean(
        label: str,
        files: dict[str, tuple[bytes, int]],
        needle: str,
        *,
        extra_env: dict[str, str] | None = None,
        run_cwd: Path | None = None,
        verify_exec: bool = False,
        check_clean: bool = True,
        keep_archive: bool = False,
        expect_pre_verify: bool = False,
    ) -> None:
        arc = work / f"h01_{label}{ext}"
        write_archive(arc, files, tar_gz=tar_gz)
        cwd = run_cwd or work
        try:
            # 1. Upgrade over working installation must fail and leave working installation 100% intact.
            res_up = run_installer(
                dest, arc, cwd,
                windows=windows, posixly_correct=posixly_correct, extra_env=extra_env,
            )
            assert_refused(res_up, needle, f"h01:upgrade:{label}")
            if expect_pre_verify and not windows and "verifying compiler and cli installation" in combined_output(res_up).lower():
                raise AssertionError(f"h01:upgrade:{label}: inventory rejection unexpectedly entered verify_installation")
            assert_working_intact(f"upgrade:{label}", verify_exec=verify_exec)

            # 2. Clean install into nonexistent directory must fail and not create the directory.
            if check_clean:
                fresh = work / f"fresh_{label}"
                res_clean = run_installer(
                    fresh, arc, cwd,
                    windows=windows, posixly_correct=posixly_correct, extra_env=extra_env,
                )
                assert_refused(res_clean, needle, f"h01:clean:{label}")
                if expect_pre_verify and not windows and "verifying compiler and cli installation" in combined_output(res_clean).lower():
                    raise AssertionError(f"h01:clean:{label}: inventory rejection unexpectedly entered verify_installation")
                if fresh.exists():
                    raise AssertionError(f"h01:clean:{label}: rejected archive created destination {fresh}")
                assert_no_lock(fresh, f"h01:clean:{label}")
        finally:
            if not keep_archive:
                arc.unlink(missing_ok=True)

    # 1. Exact #295 repro: compiler-only archive (only dewdrop / dewdrop.exe).
    assert_rejected_upgrade_and_clean(
        "compiler_only",
        {compiler: (compiler_bytes, 0o755)},
        f"archive is missing required native binary '{dew_name}'",
        verify_exec=True,
        expect_pre_verify=True,
    )

    # 2. Missing each required native binary individually (with exact non-vacuous needles).
    for missing_bin in req_bins:
        trimmed = {k: v for k, v in base_files.items() if k != missing_bin}
        if missing_bin == compiler:
            exp_needle = f"archive is missing the '{compiler}' compiler binary"
        else:
            exp_needle = f"archive is missing required native binary '{missing_bin}'"
        assert_rejected_upgrade_and_clean(
            f"missing_{missing_bin.replace('.', '_')}",
            trimmed,
            exp_needle,
            check_clean=(not windows) or missing_bin in (compiler, dew_name),
            expect_pre_verify=True,
        )

    # 3. Missing required LICENSE, runtime/ (core, shared, task, debug, net, wasm, bench), and stdlib/ files.
    if windows:
        plat_task_dew = "runtime/checked/tasks_windows.dew"
        plat_task_asm = "runtime/checked/desktop_tasks.S"
        plat_rts = (
            "runtime/foundation/kernel32.def",
            "runtime/checked/stdlib_io_windows.dew",
            "runtime/checked/net_windows.dew",
            "runtime/checked/desktop_debug.S",
            plat_task_dew,
            plat_task_asm,
        )
    elif sys.platform == "darwin":
        plat_task_dew = "runtime/checked/tasks_macos.dew"
        plat_task_asm = "runtime/checked/desktop_tasks.S"
        plat_rts = (
            "runtime/checked/macos.dew",
            "runtime/foundation/macos_open.inc",
            "runtime/checked/net_macos.dew",
            "runtime/checked/desktop_debug.S",
            plat_task_dew,
            plat_task_asm,
        )
    else:
        mach = platform.machine().lower()
        arch_name = "aarch64" if mach in ("aarch64", "arm64") else ("riscv64" if mach == "riscv64" else "x86_64")
        dbg_asm = "runtime/linux/debug_inspect.S" if arch_name == "x86_64" else f"runtime/linux/debug_inspect_{arch_name}.S"
        plat_task_dew = "runtime/checked/tasks_linux.dew"
        plat_task_asm = "runtime/foundation/linux_thread.S"
        plat_rts = (
            f"runtime/linux/{arch_name}.S",
            "runtime/checked/stdlib_io_linux.S",
            "runtime/checked/net_linux.S",
            dbg_asm,
            plat_task_dew,
            plat_task_asm,
        )
    win_clean_rels = {
        "LICENSE",
        "stdlib/manifest.json",
        "stdlib/arrays.dew",
        "stdlib/libc/include/stdint.h",
        "runtime/manifest.json",
        "runtime/checked/lifecycle.dew",
        "runtime/checked/wasm.dew",
        "runtime/bench/native_harness.dew",
        "runtime/checked/tasks.dew",
        "runtime/checked/task_options.S",
        plat_task_dew,
        plat_task_asm,
    }
    for missing_rel in (
        "LICENSE",
        "stdlib/manifest.json",
        "stdlib/types.dew",
        "stdlib/files.dew",
        "stdlib/arrays.dew",
        "stdlib/disjoint_set.dew",
        "stdlib/json.dew",
        "stdlib/libc/include/stdint.h",
        "stdlib/libc/include/stdio.h",
        "runtime/manifest.json",
        "runtime/checked/lifecycle.dew",
        "runtime/checked/references.dew",
        "runtime/checked/files.dew",
        "runtime/checked/numbers.dew",
        "runtime/checked/json.dew",
        "runtime/checked/debug_inspect.dew",
        "runtime/checked/wasm.dew",
        "runtime/checked/wasm_js.dew",
        "runtime/bench/native_harness.dew",
        "runtime/checked/tasks.dew",
        "runtime/checked/task_options.S",
        *plat_rts,
    ):
        trimmed = {k: v for k, v in base_files.items() if k != missing_rel}
        assert_rejected_upgrade_and_clean(
            "missing_" + missing_rel.replace("/", "_").replace(".", "_"),
            trimmed,
            f"archive is missing required file '{missing_rel}'",
            check_clean=(not windows) or (missing_rel in win_clean_rels),
            expect_pre_verify=True,
        )
        if missing_rel in (plat_task_dew, plat_task_asm):
            if (dest / MANIFEST_NAME).read_text(encoding="utf-8") != orig_manifest:
                raise AssertionError(f"h01:missing:{missing_rel}: {MANIFEST_NAME} changed after rejected upgrade")
            assert_unrelated_markers(dest, markers, f"h01:missing:{missing_rel}", include_symlink=not windows)
            assert_task_program_runs(dest, work, f"h01:after-missing:{missing_rel}", windows=windows)
        elif missing_rel == "stdlib/arrays.dew":
            assert_arrays_work(dest, work, "h01:after-missing:stdlib/arrays.dew", windows=windows)

    # 4. Script/non-binary/masquerading binaries, empty/corrupt stdlib manifest, and corrupt checked runtime.
    assert_rejected_upgrade_and_clean(
        "script_dew",
        {**base_files, dew_name: (b"#!/bin/sh\necho usage: dew\n", 0o755)},
        f"required binary '{dew_name}' is a script instead of a compiled",
        expect_pre_verify=True,
    )
    if windows:
        bad_magic_needle = "required binary 'dew.exe' is not a valid windows pe executable"
    elif sys.platform == "darwin":
        bad_magic_needle = "required binary 'dew' is not a valid macos mach-o executable"
    else:
        bad_magic_needle = "required binary 'dew' is not a valid linux elf executable"
    assert_rejected_upgrade_and_clean(
        "nonbinary_dew",
        {**base_files, dew_name: (b"not a compiled executable\n", 0o755)},
        bad_magic_needle,
        expect_pre_verify=True,
    )
    assert_rejected_upgrade_and_clean(
        "empty_stdlib_manifest",
        {**base_files, "stdlib/manifest.json": (b"", 0o644)},
        "required file 'stdlib/manifest.json' is empty",
        check_clean=not windows,
        expect_pre_verify=True,
    )
    assert_rejected_upgrade_and_clean(
        "dew_is_dewdrop",
        {**base_files, dew_name: base_files[compiler]},
        f"{dew_name} --help did not emit expected usage text",
    )
    assert_rejected_upgrade_and_clean(
        "dewfmt_is_dewdrop",
        {**base_files, dewfmt_name: base_files[compiler]},
        f"{dewfmt_name} --help did not emit expected usage text",
        check_clean=not windows,
    )
    assert_rejected_upgrade_and_clean(
        "dewlink_is_dewfmt",
        {**base_files, dewlink_name: base_files[dewfmt_name]},
        f"{dewlink_name} --help did not emit expected usage text",
        check_clean=not windows,
    )
    assert_rejected_upgrade_and_clean(
        "corrupt_stdlib_manifest",
        {**base_files, "stdlib/manifest.json": (b"{corrupt json", 0o644)},
        f"{dew_name} test smoke check failed",
        keep_archive=not windows,
    )
    assert_rejected_upgrade_and_clean(
        "corrupt_runtime_lifecycle",
        {**base_files, "runtime/checked/lifecycle.dew": (b"invalid dew @@@\n", 0o644)},
        f"{dew_name} test smoke check failed",
    )
    if not windows and sys.platform != "darwin":
        assert_rejected_upgrade_and_clean(
            "corrupt_runtime_arch_asm",
            {**base_files, plat_rts[0]: (b"invalid asm @@@\n", 0o644)},
            "dew test smoke check failed",
        )

    if not windows:
        # Symlink binary entry inside a .tar.gz must be rejected on both upgrade and clean install (even during PR CI .zip runs).
        sym_arc = work / "h01_symlink_dew.tar.gz"
        with tarfile.open(sym_arc, "w:gz", compresslevel=1) as tf:
            for rel, (data, mode) in sorted(base_files.items()):
                if rel == "dew":
                    continue
                info = tarfile.TarInfo(name=f"dewdrop-pkg/{rel}")
                info.size = len(data)
                info.mode = mode
                tf.addfile(info, io.BytesIO(data))
            sinfo = tarfile.TarInfo(name="dewdrop-pkg/dew")
            sinfo.type = tarfile.SYMTYPE
            sinfo.linkname = "dewdrop"
            tf.addfile(sinfo)
        try:
            res_sym_up = run_installer(dest, sym_arc, work, windows=False, posixly_correct=posixly_correct)
            assert_refused(res_sym_up, "archive contains unsupported non-file entry: dew", "h01:upgrade:symlink_dew")
            assert_working_intact("upgrade:symlink_dew")
            fresh_sym = work / "fresh_symlink_dew"
            res_sym_clean = run_installer(fresh_sym, sym_arc, work, windows=False, posixly_correct=posixly_correct)
            assert_refused(res_sym_clean, "archive contains unsupported non-file entry: dew", "h01:clean:symlink_dew")
            if fresh_sym.exists():
                raise AssertionError("h01:clean:symlink_dew: created destination")
            assert_no_lock(fresh_sym, "h01:clean:symlink_dew")
        finally:
            sym_arc.unlink(missing_ok=True)

    # 5. Unix native stub smoke-check failures (broken dew --help, broken dew test, non-wasm dewdrop).
    if not windows:
        assert stubs is not None
        assert_rejected_upgrade_and_clean(
            "broken_dew_help",
            {**base_files, "dew": (stubs["exit1"], 0o755)},
            "dew --help check failed",
        )
        assert_rejected_upgrade_and_clean(
            "empty_dew_help",
            {**base_files, "dew": (stubs["empty_ok"], 0o755)},
            "dew --help did not emit expected usage text",
        )
        assert_rejected_upgrade_and_clean(
            "failing_dewtest",
            {**base_files, "dewtest": (stubs["exit1"], 0o755)},
            "dew test smoke check failed",
            keep_archive=True,
        )
        assert_rejected_upgrade_and_clean(
            "noop_dewtest",
            {**base_files, "dewtest": (stubs["empty_ok"], 0o755)},
            "dew test smoke check did not execute the smoke test",
            keep_archive=True,
        )
        assert_rejected_upgrade_and_clean(
            "non_wasm_dewdrop",
            {**base_files, "dewdrop": (stubs["bad_wasm"], 0o755)},
            "did not emit valid webassembly",
        )

    # 6. Isolation proof: poison PATH (including a second distinct working install!), DEW_ROOT, DEWLINK,
    #    DEW_STDLIB_DIR, DEW_INSTALL_DIR, LEAN_PATH, DEW_LEAN_CACHE_DIR, DEW_USE_EXTERNAL_LLD,
    #    XDG_CACHE_HOME/LOCALAPPDATA, and HOME/.dewdrop pointing at working installs (and run with cwd=dest).
    fake_home = work / "poison-home"
    fake_home.mkdir()
    poison_cache = work / "poison-cache"
    poison_cache.mkdir()
    second_dest = work / "second-working-install"
    run_installer(second_dest, v1, work, windows=windows, posixly_correct=posixly_correct, check=True)
    if windows:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(fake_home / ".dewdrop"), str(dest)], check=True, capture_output=True)
    else:
        os.symlink(dest, fake_home / ".dewdrop")
    sep = ";" if windows else ":"
    poisoned_path = f"{dest}{sep}{second_dest}{sep}{os.environ.get('PATH', '')}"
    if not windows:
        poisoned_path = f"{dest}/{sep}{poisoned_path}"
    poisoned_env = {
        "PATH": poisoned_path,
        "HOME": str(fake_home),
        "DEW_ROOT": str(dest),
        "DEWLINK": str(dest / dewlink_name),
        "DEW_STDLIB_DIR": str(dest / "stdlib"),
        "DEW_INSTALL_DIR": str(dest),
        "LEAN_PATH": str(dest / "stdlib" / "lean"),
        "DEW_LEAN_CACHE_DIR": str(dest / "lean-cache"),
        "DEW_USE_EXTERNAL_LLD": "1",
        "XDG_CACHE_HOME": str(poison_cache),
    }
    if windows:
        poisoned_env["USERPROFILE"] = str(fake_home)
        poisoned_env["LOCALAPPDATA"] = str(poison_cache)
        poisoned_env["PSModuleAnalysisCachePath"] = str(work / "ps-mod-cache")

    for iso_label, iso_files, iso_needle, iso_pre in (
        ("iso_missing_dewtest", {k: v for k, v in base_files.items() if k != dewtest_name}, f"archive is missing required native binary '{dewtest_name}'", True),
        ("iso_missing_dewlink", {k: v for k, v in base_files.items() if k != dewlink_name}, f"archive is missing required native binary '{dewlink_name}'", True),
        ("iso_missing_stdlib_manifest", {k: v for k, v in base_files.items() if k != "stdlib/manifest.json"}, "archive is missing required file 'stdlib/manifest.json'", True),
        ("iso_corrupt_stdlib_manifest", {**base_files, "stdlib/manifest.json": (b"{corrupt json", 0o644)}, f"{dew_name} test smoke check failed", False),
        ("iso_corrupt_runtime_lifecycle", {**base_files, "runtime/checked/lifecycle.dew": (b"invalid dew @@@\n", 0o644)}, f"{dew_name} test smoke check failed", False),
    ):
        assert_rejected_upgrade_and_clean(
            iso_label, iso_files, iso_needle, extra_env=poisoned_env, run_cwd=dest,
            check_clean=(not windows) or (iso_label == "iso_corrupt_runtime_lifecycle"),
            expect_pre_verify=iso_pre,
        )
    if windows:
        # Exercise Windows PE swaps under poisoned_env (proving isolation without needing a C compiler).
        assert_rejected_upgrade_and_clean(
            "iso_win_dew_is_dewdrop",
            {**base_files, "dew.exe": base_files["dewdrop.exe"]},
            "dew.exe --help did not emit expected usage text",
            extra_env=poisoned_env,
            run_cwd=dest,
            check_clean=False,
        )
        assert_rejected_upgrade_and_clean(
            "iso_win_dewdrop_is_dewfmt",
            {**base_files, "dewdrop.exe": base_files["dewfmt.exe"]},
            "smoke compilation with dewdrop.exe failed",
            extra_env=poisoned_env,
            run_cwd=dest,
            check_clean=False,
        )
        assert_rejected_upgrade_and_clean(
            "iso_win_dewlink_is_dewfmt",
            {**base_files, "dewlink.exe": base_files["dewfmt.exe"]},
            "dewlink.exe --help did not emit expected usage text",
            extra_env=poisoned_env,
            run_cwd=dest,
            check_clean=False,
        )
        assert_rejected_upgrade_and_clean(
            "iso_win_dewtest_is_dewfmt",
            {**base_files, "dewtest.exe": base_files["dewfmt.exe"]},
            "dew.exe test smoke check",
            extra_env=poisoned_env,
            run_cwd=dest,
        )
    else:
        assert stubs is not None
        # Regression: dew replaced by dewdrop with 4-byte native-magic dewtest + second working install on PATH must be rejected.
        native_magic_4 = b"\xcf\xfa\xed\xfe" if sys.platform == "darwin" else b"\x7fELF"
        assert_rejected_upgrade_and_clean(
            "iso_dew_is_dewdrop_4byte_dewtest",
            {**base_files, "dew": base_files["dewdrop"], "dewtest": (native_magic_4, 0o755)},
            "dew --help did not emit expected usage text",
            extra_env=poisoned_env,
            run_cwd=dest,
        )
        assert_rejected_upgrade_and_clean(
            "iso_broken_dewtest",
            {**base_files, "dewtest": (stubs["exit1"], 0o755)},
            "dew test smoke check failed",
            extra_env=poisoned_env,
            run_cwd=dest,
        )
        # link_help_ok_fail_link passes dewlink --help and fails inside dew test -> proves DEWLINK/PATH isolation.
        assert_rejected_upgrade_and_clean(
            "iso_broken_dewlink",
            {**base_files, "dewlink": (stubs["link_help_ok_fail_link"], 0o755)},
            "dew test smoke check failed",
            extra_env=poisoned_env,
            run_cwd=dest,
        )

    if (poison_cache / "dewdrop").exists() or (not windows and list(poison_cache.iterdir())):
        raise AssertionError(f"h01: isolated verification polluted external cache dir: {list(poison_cache.iterdir())}")

    # Re-verify working installation executes cleanly after all rejections.
    assert_working_intact("after-all-rejections", verify_exec=True)

    # 7. Cache-collision, relative-TMPDIR/CDPATH, and no-C-toolchain fallback regression checks.
    bad_rt_arc = work / f"h01_cache_fail{ext}"
    write_archive(
        bad_rt_arc,
        {**base_files, "runtime/checked/lifecycle.dew": (b"invalid dew @@@\n", 0o644)},
        tar_gz=tar_gz,
    )
    if windows:
        # Windows default-layout collision: LOCALAPPDATA=<parent>, InstallDir=<parent>\Dewdrop.
        lad_parent = work / "win-lad-parent"
        lad_parent.mkdir()
        lad_dest = lad_parent / "Dewdrop"
        lad_env = {"LOCALAPPDATA": str(lad_parent)}
        r_lad_fail = run_installer(lad_dest, bad_rt_arc, work, windows=True, extra_env=lad_env)
        assert_refused(r_lad_fail, "dew.exe test smoke check failed", "h01:win-lad-collision-fail")
        if lad_dest.exists():
            raise AssertionError(f"h01:win-lad-collision-fail: staged verify created/mutated {lad_dest}")
        assert_no_lock(lad_dest, "h01:win-lad-collision-fail")
        run_installer(lad_dest, v1, work, windows=True, extra_env=lad_env, check=True)
        if (lad_dest / "dew-runtime-native").exists() or (lad_dest / "dew-runtime-desktop").exists():
            raise AssertionError(f"h01:win-lad-collision: cache leaked into {lad_dest}")
        assert_no_lock(lad_dest, "h01:win-lad-collision-ok")
    else:
        # 7a. XDG_CACHE_HOME=<parent> with --dir <parent>/dewdrop (failed install must not brick retry).
        xdg_parent = work / "xdg-parent"
        xdg_parent.mkdir()
        xdg_dest = xdg_parent / "dewdrop"
        xdg_env = {"XDG_CACHE_HOME": str(xdg_parent)}
        r_xdg_fail = run_installer(xdg_dest, bad_rt_arc, work, windows=False, posixly_correct=posixly_correct, extra_env=xdg_env)
        assert_refused(r_xdg_fail, "dew test smoke check failed", "h01:xdg-parent-fail")
        if xdg_dest.exists():
            raise AssertionError(f"h01:xdg-parent-fail: staged verify created/mutated {xdg_dest}")
        assert_no_lock(xdg_dest, "h01:xdg-parent-fail")
        run_installer(xdg_dest, v1, work, windows=False, posixly_correct=posixly_correct, extra_env=xdg_env, check=True)
        if (xdg_dest / "dew-runtime-native").exists():
            raise AssertionError(f"h01:xdg-parent: cache leaked into {xdg_dest}")
        assert_no_lock(xdg_dest, "h01:xdg-parent-ok")

        # 7b. Symlinked XDG_CACHE_HOME pointing to destination + relative XDG_CACHE_HOME + relative TMPDIR + CDPATH.
        sym_dest = work / "sym-cache-dest"
        sym_dest.mkdir()
        sym_cache = work / "sym-cache-link"
        os.symlink(sym_dest, sym_cache)
        run_installer(
            sym_dest, v1, work,
            windows=False, posixly_correct=posixly_correct,
            extra_env={"XDG_CACHE_HOME": str(sym_cache)},
            check=True,
        )
        if (sym_dest / "dewdrop").is_dir():
            raise AssertionError("h01:sym-cache: XDG_CACHE_HOME symlink created dewdrop/ directory in dest")
        assert_no_lock(sym_dest, "h01:sym-cache")

        rel_cwd = work / "rel-env-cwd"
        rel_cwd.mkdir()
        (rel_cwd / "reltmp").mkdir()
        rel_dest = work / "rel-env-dest"
        run_installer(
            rel_dest, v1, rel_cwd,
            windows=False, posixly_correct=posixly_correct,
            extra_env={
                "XDG_CACHE_HOME": "leaked_cache",
                "TMPDIR": "reltmp",
                "CDPATH": str(work),
                "DEW_USE_EXTERNAL_LLD": "1",
            },
            check=True,
        )
        if (rel_cwd / "leaked_cache").exists():
            raise AssertionError("h01:rel-xdg: created leaked_cache in caller cwd")
        assert_no_lock(rel_dest, "h01:rel-env")

        # 7c. No host C compiler on PATH: installer falls back to `dew test --list` and still rejects broken archives.
        no_cc_bin = work / "no-cc-bin"
        no_cc_bin.mkdir()
        for util in (
            "sh", "awk", "grep", "sed", "head", "tr", "sort", "dirname", "basename",
            "rm", "mv", "cp", "mkdir", "rmdir", "chmod", "mktemp", "find", "cat",
            "dd", "od", "tar", "gzip", "gunzip", "unzip", "uname", "sysctl",
        ):
            resolved = shutil.which(util)
            if resolved:
                link = no_cc_bin / util
                if not link.exists():
                    os.symlink(resolved, link)
        os.symlink(sys.executable, no_cc_bin / "python3")
        no_cc_env = {"PATH": str(no_cc_bin), "CLANG": ""}
        no_cc_dest = work / "no-cc-dest"
        r_nocc_ok = run_installer(
            no_cc_dest, v1, work,
            windows=False, posixly_correct=posixly_correct, extra_env=no_cc_env, check=True,
        )
        if "verifying dew test discovery (--list)" not in combined_output(r_nocc_ok):
            raise AssertionError(f"h01:no-cc: expected --list fallback message, got:\n{combined_output(r_nocc_ok)}")
        assert_no_lock(no_cc_dest, "h01:no-cc-ok")
        no_cc_snap = snapshot_tree(no_cc_dest)

        # Corrupt stdlib/manifest.json, failing dewtest, and no-op dewtest must still be rejected in --list fallback mode.
        bad_std_arc = work / f"h01_corrupt_stdlib_manifest{ext}"
        r_nocc_std = run_installer(
            no_cc_dest, bad_std_arc, work,
            windows=False, posixly_correct=posixly_correct, extra_env=no_cc_env,
        )
        assert_refused(r_nocc_std, "dew test --list smoke check failed", "h01:no-cc:corrupt-stdlib")
        if snapshot_tree(no_cc_dest) != no_cc_snap:
            raise AssertionError("h01:no-cc:corrupt-stdlib mutated existing install")
        bad_dt_arc = work / f"h01_failing_dewtest{ext}"
        r_nocc_dt = run_installer(
            no_cc_dest, bad_dt_arc, work,
            windows=False, posixly_correct=posixly_correct, extra_env=no_cc_env,
        )
        assert_refused(r_nocc_dt, "dew test --list smoke check failed", "h01:no-cc:failing-dewtest")
        if snapshot_tree(no_cc_dest) != no_cc_snap:
            raise AssertionError("h01:no-cc:failing-dewtest mutated existing install")
        noop_dt_arc = work / f"h01_noop_dewtest{ext}"
        r_nocc_noop = run_installer(
            no_cc_dest, noop_dt_arc, work,
            windows=False, posixly_correct=posixly_correct, extra_env=no_cc_env,
        )
        assert_refused(r_nocc_noop, "dew test --list smoke check did not discover", "h01:no-cc:noop-dewtest")
        if snapshot_tree(no_cc_dest) != no_cc_snap:
            raise AssertionError("h01:no-cc:noop-dewtest mutated existing install")
        assert_no_lock(no_cc_dest, "h01:no-cc-rejections")
        for reused in (bad_std_arc, bad_dt_arc, noop_dt_arc):
            reused.unlink(missing_ok=True)
    bad_rt_arc.unlink(missing_ok=True)

    # 8. Complete upgrade under the same poisoned environment must succeed cleanly.
    v2_complete = work / f"h01_v2{ext}"
    write_archive(v2_complete, {**base_files, "LICENSE": (b"MIT h01 v2\n", 0o644)}, tar_gz=tar_gz)
    run_installer(
        dest, v2_complete, dest,
        windows=windows, posixly_correct=posixly_correct, extra_env=poisoned_env, check=True,
    )
    if (dest / "LICENSE").read_bytes() != b"MIT h01 v2\n":
        raise AssertionError("h01: complete upgrade did not update LICENSE")
    if (poison_cache / "dewdrop").exists() or (not windows and list(poison_cache.iterdir())):
        raise AssertionError(f"h01: complete upgrade polluted external cache dir: {list(poison_cache.iterdir())}")
    assert_unrelated_markers(dest, markers, "h01:complete-upgrade", include_symlink=not windows)
    assert_compiles(dest, compiler, source, "h01:complete-upgrade")
    assert_cli_works(dest, work, "h01:complete-upgrade", windows=windows)
    assert_task_program_runs(dest, work, "h01:complete-upgrade-task", windows=windows)
    assert_no_lock(dest, "h01:complete-upgrade")


def validate_ps1_syntax(ps1_text: str) -> None:
    """Fallback PowerShell lexer/syntax check (balanced delimiters, strings, and unbraced $var: traps)."""
    n = len(ps1_text)
    i = 0
    line = 1
    stack: list[tuple[str, int]] = []
    matching = {"{": "}", "(": ")", "[": "]"}
    closing = {"}": "{", ")": "(", "]": "["}

    def scan_dq_string(start: int, start_line: int, *, here: bool) -> tuple[int, int]:
        pos = start
        cur_line = start_line
        if here and ps1_text.startswith('"@', pos) and (
            pos + 2 == n or ps1_text[pos + 2] in "\r\n \t;)|}"
        ):
            return pos + 2, cur_line
        while pos < n:
            ch = ps1_text[pos]
            if here:
                if ch == "\n":
                    cur_line += 1
                    if ps1_text.startswith('"@', pos + 1) and (
                        pos + 3 == n or ps1_text[pos + 3] in "\r\n \t;)|}"
                    ):
                        return pos + 3, cur_line
                    pos += 1
                    continue
            else:
                if ch == '"':
                    if pos + 1 < n and ps1_text[pos + 1] == '"':
                        pos += 2
                        continue
                    return pos + 1, cur_line
                if ch == "\n":
                    cur_line += 1
            if ch == "`":
                if pos + 1 < n and ps1_text[pos + 1] == "\n":
                    cur_line += 1
                pos += 2
                continue
            if ch == "$":
                if pos + 1 < n and ps1_text[pos + 1] == "(":
                    # Subexpression $(...) inside double-quoted string.
                    pos, cur_line = scan_code(pos + 2, cur_line, stop_at_paren=True)
                    continue
                if pos + 1 < n and ps1_text[pos + 1] == "{":
                    end_brace = ps1_text.find("}", pos + 2)
                    if end_brace < 0:
                        raise AssertionError(f"install.ps1:{cur_line}: unterminated ${{...}} variable in double-quoted string")
                    cur_line += ps1_text[pos + 2:end_brace].count("\n")
                    pos = end_brace + 1
                    continue
                m = re.match(r"\$([A-Za-z_][A-Za-z0-9_]*):", ps1_text[pos:])
                if m:
                    var_name = m.group(1)
                    after_colon = pos + m.end()
                    next_ch = ps1_text[after_colon] if after_colon < n else ""
                    if var_name.lower() not in PS1_VALID_SCOPES or not (next_ch.isalnum() or next_ch in "_?"):
                        snippet = ps1_text[pos:min(n, pos + 32)].splitlines()[0]
                        raise AssertionError(
                            f"install.ps1:{cur_line}: unbraced '${var_name}:' in double-quoted string "
                            f"(PowerShell InvalidVariableReferenceWithDrive; use '${{{var_name}}}:'): {snippet!r}"
                        )
            pos += 1
        raise AssertionError(f"install.ps1:{start_line}: unterminated double-quoted string")

    def scan_code(start: int, start_line: int, *, stop_at_paren: bool) -> tuple[int, int]:
        pos = start
        cur_line = start_line
        base_depth = len(stack)
        while pos < n:
            ch = ps1_text[pos]
            if ch == "\n":
                cur_line += 1
                pos += 1
                continue
            if ps1_text.startswith("<#", pos):
                end_blk = ps1_text.find("#>", pos + 2)
                if end_blk < 0:
                    raise AssertionError(f"install.ps1:{cur_line}: unterminated block comment <#")
                cur_line += ps1_text[pos + 2:end_blk].count("\n")
                pos = end_blk + 2
                continue
            if ch == "#":
                nl = ps1_text.find("\n", pos)
                pos = n if nl < 0 else nl
                continue
            if ps1_text.startswith("@'\n", pos) or ps1_text.startswith("@'\r\n", pos):
                nl = ps1_text.find("\n", pos)
                end_hs = ps1_text.find("\n'@", nl)
                if end_hs < 0:
                    raise AssertionError(f"install.ps1:{cur_line}: unterminated single-quoted here-string")
                cur_line += ps1_text[pos:end_hs + 1].count("\n")
                pos = end_hs + 3
                continue
            if ps1_text.startswith('@"\n', pos) or ps1_text.startswith('@"\r\n', pos):
                nl = ps1_text.find("\n", pos)
                pos, cur_line = scan_dq_string(nl + 1, cur_line + 1, here=True)
                continue
            if ch == "'":
                pos += 1
                while pos < n:
                    if ps1_text[pos] == "\n":
                        cur_line += 1
                    if ps1_text[pos] == "'":
                        if pos + 1 < n and ps1_text[pos + 1] == "'":
                            pos += 2
                            continue
                        pos += 1
                        break
                    pos += 1
                else:
                    raise AssertionError(f"install.ps1:{cur_line}: unterminated single-quoted string")
                continue
            if ch == '"':
                pos, cur_line = scan_dq_string(pos + 1, cur_line, here=False)
                continue
            if ch == "`":
                if pos + 1 < n and ps1_text[pos + 1] == "\n":
                    cur_line += 1
                pos += 2
                continue
            if ch in matching:
                stack.append((ch, cur_line))
                pos += 1
                continue
            if ch in closing:
                if stop_at_paren and ch == ")" and len(stack) == base_depth:
                    return pos + 1, cur_line
                if not stack or stack[-1][0] != closing[ch]:
                    raise AssertionError(f"install.ps1:{cur_line}: unmatched closing delimiter {ch!r}")
                stack.pop()
                pos += 1
                continue
            pos += 1
        if stop_at_paren:
            raise AssertionError(f"install.ps1:{start_line}: unterminated $(...) subexpression")
        return pos, cur_line

    scan_code(i, line, stop_at_paren=False)
    if stack:
        opener, open_line = stack[-1]
        raise AssertionError(f"install.ps1:{open_line}: unclosed delimiter {opener!r}")


def check_ps1_syntax_and_guards() -> None:
    """Validate scripts/install.ps1 syntax and guard against wholesale destination wipes."""
    ps1_path = ROOT / "scripts/install.ps1"
    ps1 = ps1_path.read_text(encoding="utf-8")

    # Always run the Python PowerShell lexer/syntax check (catches delimiter errors and unbraced $var:).
    validate_ps1_syntax(ps1)

    # Also run real PowerShell AST parsing whenever pwsh or powershell is available.
    ps_bin = shutil.which("pwsh") or shutil.which("powershell")
    if ps_bin:
        res = subprocess.run(
            [
                ps_bin, "-NoProfile", "-Command",
                "$err = $null; [System.Management.Automation.Language.Parser]::ParseFile($env:DEW_PS1_PATH, [ref]$null, [ref]$err) | Out-Null; "
                "if ($err -and $err.Count -gt 0) { $err | ForEach-Object { Write-Error $_.Message }; exit 1 }",
            ],
            env={**os.environ, "DEW_PS1_PATH": str(ps1_path)},
            capture_output=True, text=True,
        )
        if res.returncode != 0:
            raise AssertionError(f"{ps_bin} syntax check failed for install.ps1:\n{res.stderr}")

    # Guard against reintroducing wholesale destination moves or recursive destination wipes.
    for pat in (
        r"Move-Item\s+-LiteralPath\s+\$InstallDir\b",
        r"Remove-Item\s+-LiteralPath\s+\$InstallDir\b.*-Recurse",
    ):
        if re.search(pat, ps1):
            raise AssertionError(f"install.ps1 contains forbidden wholesale destination operation: {pat}")

    # Focused structural invariants (manifest tracking, non-recursive dir removal, finally rollback,
    # H01 platform inventory validation, PE/Wasm magic checks, unconditional cache & env isolation,
    # strict tool help signatures, checked-runtime dew test, and optional-toolchain --list fallback).
    for needle in (
        ".dewdrop-manifest",
        "[System.IO.Directory]::Delete(",
        "} finally {",
        "OrdinalIgnoreCase",
        "Assert-RequiredInventory",
        "Assert-NativeExecutable",
        "Get-FileSystemCurrentDir",
        "Get-ScrubbedWindowsPath",
        "Find-ToolOnPath",
        '@("${clean}.exe", $clean)',
        "Test-NativeLinkToolchain",
        "Test-StdoutHasExactLine",
        "New-IsolatedProcessStartInfo",
        '"dewdrop.exe"',
        '"dew.exe"',
        '"dewlink.exe"',
        '"dewfmt.exe"',
        '"dewtest.exe"',
        '"LICENSE"',
        '"runtime/manifest.json"',
        '"runtime/bridge.S"',
        '"runtime/foundation/unit.dew"',
        '"runtime/foundation/native_memory.dew"',
        '"runtime/checked/lifecycle.dew"',
        '"runtime/checked/numeric.dew"',
        '"runtime/checked/aggregates.dew"',
        '"runtime/checked/references.dew"',
        '"runtime/checked/packed_words.dew"',
        '"runtime/checked/roots.dew"',
        '"runtime/checked/bytes.dew"',
        '"runtime/checked/codecs.dew"',
        '"runtime/checked/url.dew"',
        '"runtime/checked/json.dew"',
        '"runtime/checked/time.dew"',
        '"runtime/checked/net.dew"',
        '"runtime/checked/http.dew"',
        '"runtime/checked/streams.dew"',
        '"runtime/checked/fs.dew"',
        '"runtime/checked/tls.dew"',
        '"runtime/checked/collections_hash.dew"',
        '"runtime/checked/collections_ordered.dew"',
        '"runtime/checked/collections_bits_sort.dew"',
        '"runtime/checked/numbers.dew"',
        '"runtime/checked/native.dew"',
        '"runtime/checked/files.dew"',
        '"runtime/checked/net_unsupported.dew"',
        '"runtime/checked/tls_unsupported.dew"',
        '"runtime/checked/messages.txt"',
        '"runtime/checked/tasks.dew"',
        '"runtime/checked/task_options.S"',
        '"runtime/checked/debug_inspect.dew"',
        '"runtime/checked/debug_tasks.dew"',
        '"runtime/checked/tasks_inspect.dew"',
        '"runtime/checked/wasm.dew"',
        '"runtime/checked/wasm_js.dew"',
        '"runtime/checked/debug_wasm.dew"',
        '"runtime/checked/wasi2_cabi.dew"',
        '"runtime/checked/stdlib_io_wasi.dew"',
        '"runtime/checked/stdlib_io_wasip2.dew"',
        '"runtime/checked/stdlib_io_unsupported.dew"',
        '"runtime/checked/stdlib_io_wasi.wat"',
        '"runtime/checked/stdlib_proc_wasi.dew"',
        '"runtime/checked/stdlib_proc_unsupported.dew"',
        '"runtime/checked/net_wasi.dew"',
        '"runtime/checked/net_wasip2.dew"',
        '"runtime/foundation/socket_abi.wat"',
        '"runtime/wasm/wasi.wat"',
        '"runtime/wasm/wasi2_os.wat"',
        '"runtime/wasm/command.wat"',
        '"runtime/wasm/facet.wat"',
        '"runtime/wasm/wasi2-wit/world.wit"',
        '"runtime/wasm/wasi2-wit/deps/cli/cli.wit"',
        '"runtime/wasm/wasi2-wit/deps/clocks/clocks.wit"',
        '"runtime/wasm/wasi2-wit/deps/filesystem/filesystem.wit"',
        '"runtime/wasm/wasi2-wit/deps/io/io.wit"',
        '"runtime/wasm/wasi2-wit/deps/sockets/sockets.wit"',
        '"runtime/bench/native_harness.dew"',
        '"stdlib/manifest.json"',
        '"stdlib/addr.dew"',
        '"stdlib/alloc_foundation.dew"',
        '"stdlib/arena.dew"',
        '"stdlib/args.dew"',
        '"stdlib/arrays.dew"',
        '"stdlib/atomic.dew"',
        '"stdlib/base64.dew"',
        '"stdlib/binbuf.dew"',
        '"stdlib/bitset.dew"',
        '"stdlib/bloom.dew"',
        '"stdlib/btree.dew"',
        '"stdlib/buffers.dew"',
        '"stdlib/bytes.dew"',
        '"stdlib/checked_math.dew"',
        '"stdlib/compress.dew"',
        '"stdlib/crypto.dew"',
        '"stdlib/csv.dew"',
        '"stdlib/deque.dew"',
        '"stdlib/diff.dew"',
        '"stdlib/disjoint_set.dew"',
        '"stdlib/env.dew"',
        '"stdlib/facet.dew"',
        '"stdlib/fast_sort.dew"',
        '"stdlib/fenwick.dew"',
        '"stdlib/files.dew"',
        '"stdlib/flags.dew"',
        '"stdlib/fmt.dew"',
        '"stdlib/fs.dew"',
        '"stdlib/glob.dew"',
        '"stdlib/hash.dew"',
        '"stdlib/heap.dew"',
        '"stdlib/hex.dew"',
        '"stdlib/http.dew"',
        '"stdlib/io.dew"',
        '"stdlib/json.dew"',
        '"stdlib/k1_posix.dew"',
        '"stdlib/k1_rt.dew"',
        '"stdlib/lean_bigint.dew"',
        '"stdlib/lean_bitvec.dew"',
        '"stdlib/lean_core.dew"',
        '"stdlib/lean_int.dew"',
        '"stdlib/lean_list.dew"',
        '"stdlib/lean_nat.dew"',
        '"stdlib/lean_rc.dew"',
        '"stdlib/libc_ctype.dew"',
        '"stdlib/libc_errno.dew"',
        '"stdlib/libc_malloc.dew"',
        '"stdlib/libc_math.dew"',
        '"stdlib/libc_posix.dew"',
        '"stdlib/libc_printf.dew"',
        '"stdlib/libc_scanf.dew"',
        '"stdlib/libc_stdio.dew"',
        '"stdlib/libc_stdlib.dew"',
        '"stdlib/libc_string.dew"',
        '"stdlib/libc_time.dew"',
        '"stdlib/log.dew"',
        '"stdlib/lru.dew"',
        '"stdlib/math.dew"',
        '"stdlib/net.dew"',
        '"stdlib/numbers.dew"',
        '"stdlib/option.dew"',
        '"stdlib/path.dew"',
        '"stdlib/platform.dew"',
        '"stdlib/process.dew"',
        '"stdlib/proof_arith.dew"',
        '"stdlib/proof_bitvec.dew"',
        '"stdlib/proof_seq.dew"',
        '"stdlib/proof_sort.dew"',
        '"stdlib/ptr.dew"',
        '"stdlib/random.dew"',
        '"stdlib/regex.dew"',
        '"stdlib/rust_rt.dew"',
        '"stdlib/semver.dew"',
        '"stdlib/slice.dew"',
        '"stdlib/sockets.dew"',
        '"stdlib/sort.dew"',
        '"stdlib/stats.dew"',
        '"stdlib/strlist.dew"',
        '"stdlib/swar.dew"',
        '"stdlib/time.dew"',
        '"stdlib/tls.dew"',
        '"stdlib/toml.dew"',
        '"stdlib/trie.dew"',
        '"stdlib/types.dew"',
        '"stdlib/url.dew"',
        '"stdlib/utf8.dew"',
        '"stdlib/uuid.dew"',
        '"stdlib/wasi.dew"',
        '"stdlib/yaml.dew"',
        '"stdlib/zig_rt.dew"',
        '"stdlib/libc/include/assert.h"',
        '"stdlib/libc/include/avx2intrin.h"',
        '"stdlib/libc/include/cprover.h"',
        '"stdlib/libc/include/ctype.h"',
        '"stdlib/libc/include/emmintrin.h"',
        '"stdlib/libc/include/errno.h"',
        '"stdlib/libc/include/fcntl.h"',
        '"stdlib/libc/include/float.h"',
        '"stdlib/libc/include/immintrin.h"',
        '"stdlib/libc/include/inttypes.h"',
        '"stdlib/libc/include/limits.h"',
        '"stdlib/libc/include/math.h"',
        '"stdlib/libc/include/stdalign.h"',
        '"stdlib/libc/include/stdarg.h"',
        '"stdlib/libc/include/stdbool.h"',
        '"stdlib/libc/include/stddef.h"',
        '"stdlib/libc/include/stdint.h"',
        '"stdlib/libc/include/stdio.h"',
        '"stdlib/libc/include/stdlib.h"',
        '"stdlib/libc/include/stdnoreturn.h"',
        '"stdlib/libc/include/string.h"',
        '"stdlib/libc/include/strings.h"',
        '"stdlib/libc/include/sys/stat.h"',
        '"stdlib/libc/include/sys/types.h"',
        '"stdlib/libc/include/time.h"',
        '"stdlib/libc/include/unistd.h"',
        '"stdlib/libc/include/x86intrin.h"',
        '"stdlib/libc/include/xmmintrin.h"',
        '"runtime/checked/windows.dew"',
        '"runtime/checked/desktop_memory.dew"',
        '"runtime/checked/desktop_entry.S"',
        '"runtime/checked/desktop_tasks.S"',
        '"runtime/checked/desktop_debug.S"',
        '"runtime/checked/stdlib_io_windows.dew"',
        '"runtime/checked/stdlib_proc_windows.dew"',
        '"runtime/checked/net_windows.dew"',
        '"runtime/checked/windows_net_abi.S"',
        '"runtime/checked/tasks_windows.dew"',
        '"runtime/foundation/windows_platform.dew"',
        '"runtime/foundation/windows_arguments.dew"',
        '"runtime/foundation/windows_abi.S"',
        '"runtime/foundation/kernel32.def"',
        '"runtime/foundation/ws2_32.def"',
        "0x00",
        "0x4D",
        "0x5A",
        "0x23",
        "0x21",
        "0x61",
        "0x73",
        "0x6D",
        '"DEWLINK"',
        '"DEW_ROOT"',
        '"DEW_STDLIB_DIR"',
        '"DEW_INSTALL_DIR"',
        '"LEAN_PATH"',
        '"DEW_LEAN_CACHE_DIR"',
        '"DEW_SEED_COMPILER"',
        '"DEW_USE_EXTERNAL_LLD"',
        '$psi.EnvironmentVariables["HOME"] = $SmokeHome',
        '$psi.EnvironmentVariables["USERPROFILE"] = $SmokeHome',
        '$psi.EnvironmentVariables["LOCALAPPDATA"] = $SmokeCache',
        '$psi.EnvironmentVariables["XDG_CACHE_HOME"] = $SmokeCache',
        '$psi.EnvironmentVariables["TEMP"] = $SmokeTmp',
        '$psi.EnvironmentVariables["TMP"] = $SmokeTmp',
        '$psi.RedirectStandardInput = $true',
        '$proc.StandardInput.Close()',
        """$Name.Trim().Trim('"')""",
        '$psi.EnvironmentVariables["TMPDIR"] = $SmokeTmp',
        '"dew.json"',
        '"--help"',
        '"usage: dew ["',
        '"dew build"',
        '"usage: dewfmt"',
        '"usage: dewlink"',
        "smoke_test.dew",
        '"1 passed, 0 failed"',
        'Write-Warn "Host C/LLVM link tools not found',
        '"test --list smoke_test.dew"',
        '"installer smoke"',
    ):
        if needle not in ps1:
            raise AssertionError(f"install.ps1 is missing expected preservation/rollback/H01 construct: {needle!r}")

    # Guard against PowerShell comma-precedence bug and Windows GNU gcc false positive in toolchain probe.
    if '@($clean + ".exe", $clean)' in ps1:
        raise AssertionError("install.ps1 contains PowerShell comma-precedence bug in Find-ToolOnPath")
    m_tnlt = re.search(r"function Test-NativeLinkToolchain\s*\{.*?\n\}", ps1, re.S)
    if not m_tnlt or '"gcc"' in m_tnlt.group(0):
        raise AssertionError("install.ps1 Test-NativeLinkToolchain must not probe GNU gcc for Clang-only Windows links")

    # Verify pre-swap inventory + smoke checks happen before $swapping = $true, and post-swap before $committed = $true.
    idx_inv = ps1.find("Assert-RequiredInventory -BaseDir $stageDir")
    idx_stage_smoke = ps1.find("Test-CompilerInstallation $stageDir")
    idx_swapping = ps1.find("$swapping = $true")
    idx_post_smoke = ps1.find("Test-CompilerInstallation $InstallDir")
    idx_committed = ps1.find("$committed = $true")
    if not (0 <= idx_inv < idx_stage_smoke < idx_swapping < idx_post_smoke < idx_committed):
        raise AssertionError(
            "install.ps1 verification order mismatch: expected "
            "Assert-RequiredInventory < Test-CompilerInstallation $stageDir < $swapping < Test-CompilerInstallation $InstallDir < $committed"
        )


def _decode_partial(data: str | bytes | None) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return data


def _peek_proc_status(proc: subprocess.Popen[str]) -> str:
    if proc.returncode is not None:
        return f"exited({proc.returncode})"
    if hasattr(os, "waitid") and hasattr(os, "WNOWAIT"):
        try:
            si = os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        except OSError as e:
            return f"waitid-error({e})"
        if si is None:
            return "running"
        return f"zombie(code={si.si_code}, status={si.si_status})"
    return f"poll({proc.poll()!r})"


def _list_pgrp_processes(pgid: int) -> str:
    try:
        res = subprocess.run(
            ["ps", "-A", "-o", "pid=", "-o", "ppid=", "-o", "pgid=", "-o", "stat=", "-o", "comm="],
            capture_output=True,
            text=True,
            errors="replace",
            env={**os.environ, "COLUMNS": "512"},
            timeout=2.0,
        )
    except (OSError, subprocess.SubprocessError) as e:
        return f"<ps-unavailable: {e}>"
    if res.returncode != 0:
        return f"<ps-rc={res.returncode}>"
    pgid_s = str(pgid)
    matches = [ln.strip() for ln in res.stdout.splitlines() if len(ln.split()) >= 3 and ln.split()[2] == pgid_s]
    return repr(matches)


def _describe_path(
    path: Path,
    *,
    list_dir: bool = False,
    text_limit: int = 0,
    compiler_bytes: bytes | None = None,
    sig_dew: bytes | None = None,
) -> str:
    try:
        st = path.lstat()
        mode = st.st_mode
        if stat.S_ISLNK(mode):
            return f"symlink({os.readlink(path)!r})"
        if stat.S_ISDIR(mode):
            if list_dir:
                return f"dir(entries={sorted(p.name for p in path.iterdir())!r})"
            return "dir"
        if stat.S_ISREG(mode):
            if text_limit > 0:
                with path.open("rb") as f:
                    raw = f.read(text_limit)
                return repr(raw.decode("utf-8", errors="replace"))
            if compiler_bytes is not None and sig_dew is not None:
                read_len = max(len(sig_dew), 64)
                with path.open("rb") as f:
                    head = f.read(read_len)
                if st.st_size == len(sig_dew) and head == sig_dew:
                    kind = "v2-stub"
                elif st.st_size == len(compiler_bytes) and head[:64] == compiler_bytes[:64]:
                    kind = "v1-compiler"
                else:
                    kind = "other"
                return f"file(size={st.st_size}, kind={kind})"
            return f"file(size={st.st_size})"
        return f"mode={oct(mode)}"
    except FileNotFoundError:
        return "absent"
    except OSError as e:
        return f"<error: {e}>"


def _snapshot_signal_timeout_state(
    dest: Path,
    orig_bin_bytes: bytes,
    sig_bin_bytes: bytes,
    proc: subprocess.Popen[str],
) -> str:
    pgrp = _list_pgrp_processes(proc.pid)
    status = _peek_proc_status(proc)
    lock = _describe_path(dest.with_name(dest.name + ".install-lock"), list_dir=True)
    manifest = _describe_path(dest / MANIFEST_NAME, text_limit=4096)
    dewtest = _describe_path(dest / "dewtest", compiler_bytes=orig_bin_bytes, sig_dew=sig_bin_bytes)
    return (
        f"proc={status}, pgrp={pgrp}, lock={lock}, manifest={manifest}, dewtest={dewtest}"
    )


def check_signal_rollback(
    base_files: dict[str, tuple[bytes, int]],
    stubs: dict[str, bytes],
    source: Path,
    work: Path,
    shell_cmd: list[str],
    *,
    sig_v1_arc: Path | None = None,
    sig_upgrade_arc: Path | None = None,
) -> None:
    """Verify SIGINT and SIGTERM during post-move verification roll back promptly without hanging."""
    label_prefix = " ".join(shell_cmd)
    compiler_bytes = base_files["dewdrop"][0]
    orig_dewtest_bytes = base_files["dewtest"][0]
    sig_dewtest = stubs["signal_dewtest"]
    if sig_v1_arc is None:
        v1 = work / "sig_v1.tar.gz"
        write_archive(v1, {
            **base_files,
            "LICENSE": (b"MIT sig v1\n", 0o644),
            "runtime/obsolete/old.dew": (b"// old\n", 0o644),
            "file_to_dir": (b"sig v1 file\n", 0o644),
        }, tar_gz=True)
    else:
        v1 = sig_v1_arc

    dest = work / "sig-dest"
    run_installer(dest, v1, work, windows=False, shell_cmd=shell_cmd, posixly_correct=True, check=True)
    orig_manifest = (dest / MANIFEST_NAME).read_text(encoding="utf-8")
    markers = place_unrelated_markers(dest, include_symlink=True)

    if sig_upgrade_arc is None:
        sig_arc = work / "sig_upgrade.tar.gz"
        write_archive(sig_arc, {
            **base_files,
            "dewtest": (sig_dewtest, 0o755),
            "LICENSE": (b"MIT sig BAD\n", 0o644),
            "runtime/deep/nested/new.dew": (b"// bad\n", 0o644),
            "file_to_dir/sub.txt": (b"bad dir\n", 0o644),
        }, tar_gz=True)
    else:
        sig_arc = sig_upgrade_arc

    for sig in (signal.SIGINT, signal.SIGTERM):
        ready = work / f"ready_{sig.name}"
        ready_tmp = work / f"ready_{sig.name}.tmp"
        for marker in (ready, ready_tmp):
            marker.unlink(missing_ok=True)

        env = os.environ.copy()
        env["POSIXLY_CORRECT"] = "1"
        env["DEW_TEST_READY"] = str(ready)
        env["DEW_TEST_READY_TMP"] = str(ready_tmp)
        proc = subprocess.Popen(
            [*installer_cmd(dest, windows=False, shell_cmd=shell_cmd), str(sig_arc), "--no-skills"],
            cwd=work,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            start_new_session=True,
        )
        try:
            deadline = time.monotonic() + 15.0
            while not ready.exists():
                if proc.poll() is not None:
                    out, err = proc.communicate(timeout=2)
                    raise AssertionError(
                        f"{label_prefix}:{sig.name}: installer exited before post-move verify (rc={proc.returncode}):\n{err}\n{out}"
                    )
                if time.monotonic() > deadline:
                    raise AssertionError(f"{label_prefix}:{sig.name}: timed out waiting for post-move verify")
                time.sleep(0.02)

            os.killpg(proc.pid, sig)
            try:
                out, err = proc.communicate(timeout=10.0)
            except subprocess.TimeoutExpired as exc:
                diag = _snapshot_signal_timeout_state(dest, orig_dewtest_bytes, sig_dewtest, proc)
                post_out: str | bytes | None = None
                post_err: str | bytes | None = None
                cleanup_note = ""
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError as kill_exc:
                    cleanup_note += f", killpg_error={kill_exc!r}"
                try:
                    post_out, post_err = proc.communicate(timeout=5.0)
                except subprocess.TimeoutExpired as cleanup_exc:
                    cleanup_note += f", post_kill_cleanup_error={cleanup_exc!r}"
                    if cleanup_exc.stdout is not None:
                        post_out = cleanup_exc.stdout
                    if cleanup_exc.stderr is not None:
                        post_err = cleanup_exc.stderr
                    try:
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                except Exception as cleanup_exc:
                    cleanup_note += f", post_kill_cleanup_error={cleanup_exc!r}"
                    try:
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                out_text = _decode_partial(post_out) or _decode_partial(exc.stdout)
                err_text = _decode_partial(post_err) or _decode_partial(exc.stderr)
                raise AssertionError(
                    f"{label_prefix}:{sig.name}: installer hung during signal-triggered rollback: "
                    f"{diag}{cleanup_note}\n"
                    f"--- stdout ---\n{out_text}\n"
                    f"--- stderr ---\n{err_text}"
                ) from exc
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                try:
                    proc.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    pass

        if proc.returncode == 0:
            raise AssertionError(f"{label_prefix}:{sig.name}: interrupted upgrade unexpectedly exited 0")
        if (dest / "dewdrop").read_bytes() != compiler_bytes:
            raise AssertionError(f"{label_prefix}:{sig.name}: compiler not restored after signal rollback")
        if (dest / "dewtest").read_bytes() != orig_dewtest_bytes:
            raise AssertionError(f"{label_prefix}:{sig.name}: dewtest not restored after signal rollback")
        if (dest / "LICENSE").read_bytes() != b"MIT sig v1\n":
            raise AssertionError(f"{label_prefix}:{sig.name}: LICENSE not restored after signal rollback")
        if not (dest / "file_to_dir").is_file() or (dest / "file_to_dir").read_bytes() != b"sig v1 file\n":
            raise AssertionError(f"{label_prefix}:{sig.name}: file_to_dir not restored after signal rollback")
        if (dest / "runtime" / "obsolete" / "old.dew").read_bytes() != b"// old\n":
            raise AssertionError(f"{label_prefix}:{sig.name}: obsolete file not restored after signal rollback")
        if (dest / "runtime" / "deep").exists():
            raise AssertionError(f"{label_prefix}:{sig.name}: 2-level nested new dir leaked after signal rollback")
        if (dest / MANIFEST_NAME).read_text(encoding="utf-8") != orig_manifest:
            raise AssertionError(f"{label_prefix}:{sig.name}: manifest not restored after signal rollback")
        assert_compiles(dest, "dewdrop", source, f"{label_prefix}:{sig.name}")
        assert_cli_works(dest, work, f"{label_prefix}:{sig.name}", windows=False)
        assert_unrelated_markers(dest, markers, f"{label_prefix}:{sig.name}", include_symlink=True)
        assert_no_lock(dest, f"{label_prefix}:{sig.name}")


def check_unix_shells(
    base_files: dict[str, tuple[bytes, int]],
    stubs: dict[str, bytes],
    source: Path,
    work: Path,
    *,
    shared_tar_archives: dict[str, Path] | None = None,
) -> None:
    install_sh = ROOT / "scripts/install.sh"
    shells: list[list[str]] = [["sh"]]
    if shutil.which("dash"):
        shells.append(["dash"])
    if shutil.which("bash"):
        shells.append(["bash"])
        shells.append(["bash", "--posix"])
    if shutil.which("busybox"):
        shells.append(["busybox", "sh"])

    for sh in shells:
        syn = subprocess.run([*sh, "-n", str(install_sh)], capture_output=True, text=True)
        if syn.returncode != 0:
            raise AssertionError(f"syntax check failed under {sh}: {syn.stderr}")

    # Build signal rollback archives once and reuse across all POSIX shells.
    sig_arcs_dir = work / ".sig-arcs"
    sig_arcs_dir.mkdir()
    sig_v1_arc = sig_arcs_dir / "sig_v1.tar.gz"
    write_archive(sig_v1_arc, {
        **base_files,
        "LICENSE": (b"MIT sig v1\n", 0o644),
        "runtime/obsolete/old.dew": (b"// old\n", 0o644),
        "file_to_dir": (b"sig v1 file\n", 0o644),
    }, tar_gz=True)
    sig_upgrade_arc = sig_arcs_dir / "sig_upgrade.tar.gz"
    write_archive(sig_upgrade_arc, {
        **base_files,
        "dewtest": (stubs["signal_dewtest"], 0o755),
        "LICENSE": (b"MIT sig BAD\n", 0o644),
        "runtime/deep/nested/new.dew": (b"// bad\n", 0o644),
        "file_to_dir/sub.txt": (b"bad dir\n", 0o644),
    }, tar_gz=True)

    # Exercise SIGINT/SIGTERM rollback across every available POSIX shell, flat .zip layout,
    # and full .tar.gz lifecycle under each alternate POSIX shell in parallel (each in its own dir).
    if shared_tar_archives is None:
        tar_arcs_dir = work / ".tar-arcs"
        tar_arcs_dir.mkdir()
        shared_tar_archives = build_lifecycle_archives(base_files, tar_arcs_dir, windows=False, tar_gz=True, stubs=stubs)

    def _run_flat_zip() -> None:
        flat_work = work / "flat-zip"
        flat_work.mkdir()
        flat_zip = flat_work / "dewdrop-flat.zip"
        write_archive(
            flat_zip,
            {**base_files, "LICENSE": (b"MIT flat\n", 0o644)},
            tar_gz=False,
            root_dir="",
        )
        flat_dest = flat_work / "flat-dest"
        run_installer(flat_dest, flat_zip, flat_work, windows=False, posixly_correct=True, check=True)
        assert_compiles(flat_dest, "dewdrop", source, "flat-zip")
        assert_cli_works(flat_dest, flat_work, "flat-zip", windows=False)
        if not (flat_dest / MANIFEST_NAME).is_file():
            raise AssertionError("flat-zip: missing manifest")

    max_workers = max(1, min(4, os.cpu_count() or 1))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = []
        for idx, sh in enumerate(shells):
            sig_work = work / f"sig-{idx}"
            sig_work.mkdir()
            futures.append(pool.submit(
                check_signal_rollback,
                base_files, stubs, source, sig_work, sh,
                sig_v1_arc=sig_v1_arc, sig_upgrade_arc=sig_upgrade_arc,
            ))
        futures.append(pool.submit(_run_flat_zip))
        for sh in shells[1:]:
            sub = work / ("shell-" + "-".join(sh).replace("--", ""))
            sub.mkdir()
            futures.append(pool.submit(
                check_lifecycle_and_preservation,
                base_files, source, sub,
                windows=False, tar_gz=True, stubs=stubs, shell_cmd=sh, posixly_correct=True,
                precomputed_archives=shared_tar_archives,
            ))
        for fut in futures:
            fut.result()


def check_language_skill(install: Path, work: Path) -> None:
    skill = Path("skills/dewdrop-language")
    cli = install / ("dew.exe" if os.name == "nt" else "dew")
    env = {k: v for k, v in os.environ.items() if k.upper() not in (
        "DEW_ROOT", "DEW_INSTALL_DIR", "DEW_STDLIB_DIR", "DEWLINK",
    )}
    examples = 0
    for src in sorted((ROOT / skill).rglob("*")):
        if src.suffix not in {".md", ".yaml"} or not src.is_file():
            continue
        installed = install / src.relative_to(ROOT)
        if installed.read_bytes() != src.read_bytes():
            raise AssertionError(f"installed skill differs from {src}")
        if src.suffix != ".md":
            continue
        for body in re.findall(r"^```dew\n(.*?)^```$", installed.read_text(encoding="utf-8"), re.M | re.S):
            example = work / f"example-{examples}.dew"
            example.write_text(body, encoding="utf-8")
            args = ["prove", "--prove-strict"] if 'proof "' in body else ["test"]
            subprocess.run([cli, *args, example], cwd=work, env=env, check=True, timeout=60)
            examples += 1
    if not examples:
        raise AssertionError("no Dew examples in installed language skill")


def check(archive: Path, work: Path, *, expect_skill: bool = True) -> None:
    install = work / "Installed Dew"
    windows = os.name == "nt"
    tar_gz = archive.name.lower().endswith((".tar.gz", ".tgz"))
    posix_strict = not windows

    # Never register test packages in the developer's real agent profiles.
    home = work / "User Profile"
    codex = home / "custom codex"
    claude = home / "custom claude"
    legacy = home / ".gemini/antigravity"
    for profile in (codex, claude, legacy, home / ".gemini/antigravity-cli"):
        profile.mkdir(parents=True)
    skill_env = {
        "HOME": str(home),
        "USERPROFILE": str(home),
        "CODEX_HOME": str(codex),
        "CLAUDE_CONFIG_DIR": str(claude),
        "DEW_NO_SKILLS": "0",
    }
    folders = [home / ".agents", codex, home / ".gemini/config", claude]
    skill = Path("skills/dewdrop-language")
    custom = legacy / skill / "SKILL.md"
    custom.parent.mkdir(parents=True)
    custom.write_text("personal skill", encoding="utf-8")

    run_installer(
        install, archive, work,
        windows=windows, posixly_correct=posix_strict, no_skills=True, extra_env=skill_env, check=True,
    )
    if any(os.path.lexists(folder / skill) for folder in folders):
        raise AssertionError("opt-out unexpectedly registered the skill")

    if expect_skill:
        for _ in range(2):
            run_installer(
                install, archive, work,
                windows=windows, posixly_correct=posix_strict, no_skills=False, extra_env=skill_env, check=True,
            )
            for folder in folders:
                if not (folder / skill).samefile(install / skill):
                    raise AssertionError(f"wrong language skill target under {folder}")
            if custom.read_text(encoding="utf-8") != "personal skill":
                raise AssertionError("overwrote an existing personal skill")
        check_language_skill(install, work)

    compiler = "dewdrop.exe" if windows else "dewdrop"
    full_files = extract_archive_files(archive, windows=windows)
    base_files = build_minimal_complete_files(full_files, windows=windows)
    stubs = None if windows else build_unix_stubs(work)
    original = (install / compiler).read_bytes()
    original_dew = (install / ("dew.exe" if windows else "dew")).read_bytes()
    original_dewtest = (install / ("dewtest.exe" if windows else "dewtest")).read_bytes()
    original_manifest = (install / MANIFEST_NAME).read_text(encoding="utf-8")
    source = work / "smoke.dew"
    source.write_text("pub fn main() -> U32 { 42 }\n", encoding="utf-8")

    # Preserve unrelated markers across the existing upgrade-rejection test cases too.
    markers = place_unrelated_markers(install, include_symlink=not windows)
    ext = ".tar.gz" if tar_gz else ".zip"
    for name in (["broken"] if windows else ["broken", "fails-after-move"]):
        candidate = work / f"{name}{ext}"
        if name == "broken":
            write_candidate(candidate, compiler, b"not an executable", tar_gz=tar_gz)
        else:
            assert stubs is not None
            write_archive(
                candidate,
                {**base_files, "dewtest": (stubs["fail_after_dewtest"], 0o755)},
                tar_gz=tar_gz,
                root_dir="dewdrop-bad" if tar_gz else "",
            )
        result = run_installer(
            install, candidate, work,
            windows=windows, posixly_correct=posix_strict, no_skills=False, extra_env=skill_env,
        )
        if name == "fails-after-move":
            assert_refused(result, "post-swap dewtest failure", name)
        elif result.returncode == 0:
            raise AssertionError(f"{name}: broken archive unexpectedly succeeded")
        if (install / compiler).read_bytes() != original:
            raise AssertionError(f"{name}: failed to retain the previous compiler")
        if (install / ("dew.exe" if windows else "dew")).read_bytes() != original_dew:
            raise AssertionError(f"{name}: failed to retain the previous dew binary")
        if (install / ("dewtest.exe" if windows else "dewtest")).read_bytes() != original_dewtest:
            raise AssertionError(f"{name}: failed to retain the previous dewtest binary")
        if (install / MANIFEST_NAME).read_text(encoding="utf-8") != original_manifest:
            raise AssertionError(f"{name}: failed to retain the previous {MANIFEST_NAME}")
        if expect_skill:
            for folder in folders:
                if not (folder / skill).samefile(install / skill):
                    raise AssertionError(f"{name}: skill link broken after rejected upgrade under {folder}")
        assert_compiles(install, compiler, source, name)
        assert_cli_works(install, work, name, windows=windows)
        assert_unrelated_markers(install, markers, name, include_symlink=not windows)
        assert_no_lock(install, name)

    h01_work = work / "h01"
    h01_work.mkdir()
    unmanaged_work = work / "unmanaged"
    unmanaged_work.mkdir()
    lifecycle_work = work / "lifecycle"
    lifecycle_work.mkdir()
    lifecycle_arcs_dir = lifecycle_work / ".arcs"
    lifecycle_arcs_dir.mkdir()
    lifecycle_arcs = build_lifecycle_archives(
        base_files, lifecycle_arcs_dir, windows=windows, tar_gz=tar_gz, stubs=stubs
    )

    max_workers = max(1, min(3, os.cpu_count() or 1))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [
            pool.submit(
                check_h01_incomplete_and_isolation,
                base_files, source, h01_work, windows=windows, tar_gz=tar_gz, stubs=stubs, posixly_correct=posix_strict,
            ),
            pool.submit(
                check_unmanaged_refusal,
                archive, unmanaged_work, windows=windows, posixly_correct=posix_strict,
            ),
            pool.submit(
                check_lifecycle_and_preservation,
                base_files, source, lifecycle_work,
                windows=windows, tar_gz=tar_gz, stubs=stubs, posixly_correct=posix_strict,
                precomputed_archives=lifecycle_arcs,
            ),
        ]
        for fut in futures:
            fut.result()

    check_ps1_syntax_and_guards()

    if not windows:
        assert stubs is not None
        shells_work = work / "shells"
        shells_work.mkdir()
        check_unix_shells(
            base_files, stubs, source, shells_work,
            shared_tar_archives=lifecycle_arcs if tar_gz else None,
        )
        check_unix_checksum_fail_closed(work)


def check_unix_checksum_fail_closed(work: Path) -> None:
    """Audit #31: install.sh must compare SHA-256 case-insensitively and fail closed."""
    script = (ROOT / "scripts/install.sh").read_text(encoding="utf-8")
    lib = script.rsplit('\nmain "$@"\n', 1)[0] + "\n"
    lib_path = work / "install_lib.sh"
    lib_path.write_text(lib, encoding="utf-8")
    sample = work / "sample.tar.gz"
    sample.write_bytes(b"dewdrop-checksum-test")
    digest_upper = hashlib.sha256(sample.read_bytes()).hexdigest().upper()

    r_ok = subprocess.run(
        ["sh", "-eu", "-c", f'. "{lib_path}" && verify_sha256 "{sample}" "{digest_upper}"'],
        capture_output=True, text=True,
    )
    if r_ok.returncode != 0:
        raise AssertionError(f"uppercase SHA-256 rejected: {r_ok.stdout} {r_ok.stderr}")

    fakebin = work / "nohash-bin"
    fakebin.mkdir(exist_ok=True)
    for tool in ("tr", "grep", "awk", "basename"):
        resolved = shutil.which(tool)
        if resolved:
            dest = fakebin / tool
            if not dest.exists():
                os.symlink(resolved, dest)
    r_no_tool = subprocess.run(
        ["/bin/sh", "-eu", "-c", f'. "{lib_path}" && verify_sha256 "{sample}" "{digest_upper}"'],
        env=dict(os.environ, PATH=str(fakebin)),
        capture_output=True, text=True,
    )
    if r_no_tool.returncode == 0:
        raise AssertionError("install.sh failed open when no SHA-256 tool was available")

    r_no_asset = subprocess.run(
        ["sh", "-eu", "-c", (
            f'. "{lib_path}"\n'
            'resolve_release_asset() {\n'
            '  ASSET_URL="https://example.invalid/dewdrop.tar.gz"\n'
            '  ASSET_NAME="dewdrop.tar.gz"\n'
            '  CHECKSUM_URL=""\n'
            '  SHA256SUMS_URL=""\n'
            '  return 0\n'
            '}\n'
            f'download_file() {{ cp "{sample}" "$2"; }}\n'
            f'main --dir "{work}/inst-unverified" --no-modify-path\n'
        )],
        capture_output=True, text=True,
    )
    if r_no_asset.returncode == 0:
        raise AssertionError("install.sh failed open when release had no checksum assets")

    # Bug #58: configure_path must shell-quote DEW_INSTALL_DIR and pass `--` to grep -F.
    fake_home = work / "home_58"
    fake_home.mkdir()
    pwned = work / "pwned_58"
    tricky_dir = f"-dir $(touch '{pwned}')"
    test_env = os.environ.copy()
    test_env["HOME"] = str(fake_home)
    test_env["SHELL"] = "/bin/bash"
    test_env["DEW_INSTALL_DIR"] = tricky_dir
    r_path = subprocess.run(
        ["sh", "-eu", "-c", (
            f'. "{lib_path}"\n'
            'PLATFORM_OS="linux"\n'
            'DEW_NO_MODIFY_PATH=0\n'
            'configure_path\n'
            'configure_path\n'
        )],
        env=test_env, capture_output=True, text=True,
    )
    if r_path.returncode != 0:
        raise AssertionError(f"configure_path failed on tricky path: {r_path.stderr}")
    bashrc = (fake_home / ".bashrc").read_text(encoding="utf-8")
    # Sourcing the written .bashrc must NOT execute the $(touch ...) payload and must only add once.
    r_src = subprocess.run(["bash", "-c", f'. "{fake_home}/.bashrc"'], capture_output=True, text=True)
    if r_src.returncode != 0 or pwned.exists():
        raise AssertionError(f"configure_path wrote unescaped command execution into .bashrc:\n{bashrc}")
    if bashrc.count("export PATH=") != 1:
        raise AssertionError(f"configure_path duplicated PATH line on second run:\n{bashrc}")

    # H01: scrub_path_dir must remove exact, trailing-slash, relative (even with CDPATH set), and symlink
    # aliases of DEW_INSTALL_DIR while preserving spaces and handling '-' safely.
    scrub_dir = work / "scrub target dir"
    scrub_dir.mkdir()
    scrub_link = work / "scrub link"
    os.symlink(scrub_dir, scrub_link)
    keep_dir = work / "keep bin dir"
    keep_dir.mkdir()
    raw_path = f"{scrub_dir}:{scrub_dir}/:{scrub_link}:scrub target dir:-:{keep_dir}::/usr/bin"
    scrub_env = {**os.environ, "CDPATH": str(work)}
    r_scrub = subprocess.run(
        ["sh", "-eu", "-c", f'. "{lib_path}" && scrub_path_dir "{raw_path}" "{scrub_dir}/"'],
        cwd=work, env=scrub_env, capture_output=True, text=True,
    )
    if r_scrub.returncode != 0:
        raise AssertionError(f"scrub_path_dir failed: {r_scrub.stderr}")
    if r_scrub.stdout != f"-:{keep_dir}:/usr/bin":
        raise AssertionError(f"scrub_path_dir unexpected result: {r_scrub.stdout!r}")

    # H01: verify pre-swap inventory + smoke checks occur strictly before swapping=1, and post-swap before committed=1.
    idx_inv = script.find('validate_required_inventory "$stage_dir" "$new_manifest"')
    idx_stage_smoke = script.find('verify_installation "$stage_dir" 1')
    idx_swapping = script.find('swapping=1')
    idx_post_smoke = script.find('verify_installation "$DEW_INSTALL_DIR"')
    idx_committed = script.find('committed=1')
    if not (0 <= idx_inv < idx_stage_smoke < idx_swapping < idx_post_smoke < idx_committed):
        raise AssertionError(
            "install.sh verification order mismatch: expected "
            'validate_required_inventory < verify_installation "$stage_dir" 1 < swapping=1 < '
            'verify_installation "$DEW_INSTALL_DIR" < committed=1'
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, help="path to release .tar.gz or .zip archive")
    parser.add_argument("--compiler", type=Path, help="build a temporary test archive from this compiler binary")
    args = parser.parse_args()
    if bool(args.archive) == bool(args.compiler):
        parser.error("pass either an archive path or --compiler PATH")

    with tempfile.TemporaryDirectory(prefix="dew install check ") as tmp:
        work = Path(tmp)
        if args.archive:
            archive = args.archive.resolve(strict=True)
        else:
            compiler = args.compiler.resolve(strict=True)
            windows = os.name == "nt"
            archive = work / ("dewdrop-test.zip" if windows else "dewdrop-test.tar.gz")
            write_archive(
                archive,
                build_files_from_compiler(compiler, windows=windows),
                tar_gz=not windows,
            )
        check(archive, work, expect_skill=bool(args.archive))
    print("Installer preserved unrelated files across clean install, upgrade, and rollback")


if __name__ == "__main__":
    main()
