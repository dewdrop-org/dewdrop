"""Shared CLI option helpers, target normalization, and source discovery for Dew."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess

from self_host_matrix import native_host_arch, native_host_os
from stdlib_resolve import resolve_stdlib_sources

DEW_VERSION = "dewdrop 0.3.1 (self-hosted)"


class OutputAliasesInput(ValueError):
    pass


def protect_output(output, inputs):
    output = Path(output).resolve()
    for path in inputs:
        if path is None:
            continue
        candidate = Path(path).resolve()
        try:
            same = output.samefile(candidate)
        except FileNotFoundError:
            same = output == candidate
        if same:
            raise OutputAliasesInput(f"output path aliases input {candidate}")

TARGET_ALIASES = {
    "wasm-js": "wasm32-js",
    "wasm-js-fp16": "wasm32-js-fp16",
    "wasm-wasi": "wasm32-wasi",
    "wasm-wasi-fp16": "wasm32-wasi-fp16",
    "wasm-wasip2": "wasm32-wasip2",
    "wasi2": "wasm32-wasip2",
}


def normalize_target(raw: str | None) -> str | None:
    if raw is None:
        return None
    return TARGET_ALIASES.get(raw, raw)


RESERVED_DEFINE_NAMES = frozenset({
    "target", "os", "runtime", "profile",
    "max_specializations", "max_scratch_slots", "max_recursion_depth",
    "per_hart", "no_simd", "simd", "rvv", "zba", "zbb",
    "clobber", "spills", "lifetime_window", "align_loops", "custom_caps",
})


def _single_option(flag: str, value) -> str | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        if not value:
            return None
        if len(value) > 1:
            raise ValueError(f"duplicate option: {flag}")
        return str(value[0])
    return str(value)


def parse_defines(defines, *, target=None, os_name=None,
                  runner=None) -> tuple[dict[str, str], bool]:
    """Parse -D compile-time constants plus first-class --target / --os / --runner.

    Returns (meta_dict, wasi2_flag) where meta_dict holds 'target', 'os', 'runtime'
    (if given) and parsed '-D' entries are validated against reserved compiler names.
    """
    parsed: dict[str, str] = {}
    for define in defines:
        name, sep, value = define.partition("=")
        if not name:
            raise ValueError(f"expected -Dname or -Dname=value, got -D{define}")
        if name in RESERVED_DEFINE_NAMES:
            raise ValueError(f"-D is for compile-time constants; use a first-class compiler flag instead of -D{name}")
        if name in parsed:
            raise ValueError(f"duplicate constant define: {name}")
        parsed[name] = value if sep else None

    target_val = _single_option("--target", target)
    os_val = _single_option("--os", os_name)
    runner_val = _single_option("--runner", runner)
    if target_val is not None:
        parsed["target"] = target_val
    if os_val is not None:
        parsed["os"] = os_val
    if runner_val is not None:
        parsed["runtime"] = runner_val

    wasi2 = False
    if "target" in parsed:
        canon = normalize_target(parsed["target"])
        assert canon is not None
        if canon == "wasm32-wasip2":
            parsed["target"] = "wasm32-wasi"
            wasi2 = True
        else:
            parsed["target"] = canon

    return parsed, wasi2


def expand_sources(raw_sources, *, base_dir: Path | None = None) -> list[Path]:
    """Expand @response-file arguments into ordered Dew source paths."""
    cwd = base_dir or Path.cwd()
    result: list[Path] = []
    for item in raw_sources:
        text = str(item)
        if text.startswith("@") and len(text) > 1:
            rsp = Path(text[1:])
            if not rsp.is_absolute():
                rsp = (cwd / rsp).resolve()
            if not rsp.is_file():
                raise ValueError(f"response file not found: {rsp}")
            rsp_dir = rsp.parent
            for line in rsp.read_text(encoding="utf-8").splitlines():
                entry = line.strip()
                if not entry or entry.startswith("#"):
                    continue
                candidate = Path(entry)
                if candidate.is_absolute():
                    result.append(candidate)
                elif (rsp_dir / candidate).is_file():
                    result.append((rsp_dir / candidate).resolve())
                else:
                    result.append(candidate)
        else:
            result.append(Path(item))
    return result


def dewpkg_binary():
    root = Path(__file__).resolve().parents[1]
    name = "dewpkg.exe" if os.name == "nt" else "dewpkg"
    return next((p for p in (root / name, root / "build" / name) if p.is_file()), name)


def discover_project_sources(directory: Path, *, include_tests: bool = False,
                             include_benches: bool = False) -> tuple[Path, list[Path]]:
    root = next((p for p in (directory, *directory.parents) if (p / "dew.json").is_file()), directory)
    candidates: list[Path] = []
    source = root / "src"
    if source.is_dir():
        candidates.extend(source.rglob("*.dew"))
    else:
        candidates.extend(root.glob("*.dew"))
    if include_benches and (root / "benches").is_dir():
        candidates.extend((root / "benches").rglob("*.dew"))
    if include_tests and (root / "tests").is_dir():
        candidates.extend((root / "tests").rglob("*.dew"))
    files = sorted({p.relative_to(root) for p in candidates if p.is_file()})
    if not files:
        raise ValueError(f"no Dew sources found in {root}, or supply source paths explicitly")
    if (root / "dew.lock").is_file() and (root / ".dew/packages").is_dir():
        try:
            result = subprocess.run([dewpkg_binary(), "sources", "--manifest", root, "--null"],
                                    capture_output=True, check=True)
        except subprocess.CalledProcessError as error:
            raise ValueError(os.fsdecode(error.stderr).strip()) from error
        files.extend(Path(os.fsdecode(p)) for p in result.stdout.split(b"\0") if p)
    return root, files


def parse_module_specs(raw_specs) -> list[tuple[str, str]]:
    """Normalize --module NAME=FILE or --module NAME FILE pairs."""
    pairs: list[tuple[str, str]] = []
    for spec in raw_specs:
        if isinstance(spec, (list, tuple)):
            if len(spec) == 2:
                pairs.append((str(spec[0]), str(spec[1])))
            elif len(spec) == 1 and "=" in str(spec[0]):
                name, path = str(spec[0]).split("=", 1)
                pairs.append((name, path))
            else:
                raise ValueError(f"invalid --module specification: {spec!r}")
        elif "=" in str(spec):
            name, path = str(spec).split("=", 1)
            pairs.append((name, path))
        else:
            raise ValueError(f"expected --module NAME FILE or --module NAME=FILE, got {spec!r}")
    return pairs


def add_target_options(parser, *, with_runner: bool = False) -> None:
    parser.add_argument("--target", action="append", default=[],
                        help="compilation target (e.g. x86_64, aarch64, riscv64, wasm32-wasi, wasm32-wasip2, wasm32-js)")
    parser.add_argument("--os", dest="os_name", action="append", default=[],
                        help="target operating system (e.g. linux, macos, windows, wasi, facet, js, none)")
    if with_runner:
        parser.add_argument("--runner", action="append", default=[],
                            help="execution runner (native, wasmtime, slipstream, or qemu)")
    parser.add_argument("--profile", choices=("checked", "compact", "large", "kernel"),
                        help="runtime capacity/compilation profile")
    parser.add_argument("--max-specializations", dest="max_specializations", type=int,
                        help="override generic specialization cap (1..65536)")
    parser.add_argument("--max-scratch-slots", dest="max_scratch_slots", type=int,
                        help="override activation scratch slot cap (1..4096)")
    parser.add_argument("--max-recursion-depth", dest="max_recursion_depth", type=int,
                        help="override recursive fn depth cap (1..65536)")
    parser.add_argument("--per-hart", dest="per_hart",
                        choices=("none", "tp", "sscratch", "gs", "fs", "tpidr_el0", "tpidr_el1", "hook"),
                        help="select freestanding per-hart scratch anchor register")
    parser.add_argument("--no-simd", dest="no_simd", action="store_true", help="disable SIMD auto-vectorization")
    parser.add_argument("--rvv", dest="rvv", action="store_true", help="enable VLEN-agnostic RVV 1.0 auto-vectorization on riscv64")
    parser.add_argument("--no-zba", dest="no_zba", action="store_true", help="disable RV64 Zba instructions")
    parser.add_argument("--no-zbb", dest="no_zbb", action="store_true", help="disable RV64 Zbb instructions")
    parser.add_argument("--verify-clobber", dest="verify_clobber", action="store_true", help="enable native register-clobber verifier")
    parser.add_argument("--warn-spills", dest="warn_spills", action="store_true", help="emit register-spill diagnostics")
    parser.add_argument("--no-lifetime-window", dest="no_lifetime_window", action="store_true", help="disable lifetime-window block scheduling")
    parser.add_argument("--align-loops", dest="align_loops", nargs="?", const="auto", choices=("auto", "off"),
                        help="configure automatic loop alignment (auto or off)")
    parser.add_argument("--no-vectors", dest="no_vectors", action="store_true", help="disable SIMD in the Dew runtime byte scanner")
    parser.add_argument("-F", dest="features", action="append", default=[], metavar="NAME[=VALUE]",
                        help="define a compile-time #feature flag (bare -Fname sets Bool true)")
    parser.add_argument("-D", dest="defines", action="append", default=[], metavar="NAME[=VALUE]",
                        help="define a developer-visible compile-time const binding")


def add_compiler_options(parser, *, default_compiler=None) -> None:
    parser.add_argument("--compiler", type=Path, default=default_compiler, help="Dew compiler binary")
    parser.add_argument("--opt", choices=("debug", "release"), help="optimization mode (debug or release)")
    parser.add_argument("--no-optimize", action="store_true", help="disable post-lowering optimization passes")
    parser.add_argument("-g", dest="debug_full", action="store_true", help="emit full debug info (alias for --debug-info=full)")
    parser.add_argument("--debug-info", choices=("none", "line", "full"), help="debug info mode (none, line, full)")
    parser.add_argument("--debug-runtime", choices=("off", "inspect"), help="debug runtime inspection mode")
    parser.add_argument("--debug-prefix-map", action="append", default=[], metavar="OLD=NEW",
                        help="remap source paths recorded in debug info")
    parser.add_argument("--module", dest="module_sources", nargs=2, action="append", default=[],
                        metavar=("NAME", "FILE"),
                        help="add a source file belonging to an external module namespace")
    parser.add_argument("--no-auto-stdlib", action="store_true",
                        help="disable automatic symbol-based stdlib module resolution")
    parser.add_argument("--verify-ir", action="store_true",
                        help="run the SSA IR verifier at major pass boundaries")
    parser.add_argument("--verify-after-each-pass", action="store_true",
                        help="run the SSA IR verifier after every major mid-end optimization pass")


def add_native_link_options(parser, *, include_macos_sdk: bool = True) -> None:
    parser.add_argument("--lockfile", type=Path, help="path to dew.lock")
    parser.add_argument("--link-object", type=Path, action="append", default=[], metavar="FILE",
                        help="link a target-native object or static archive")
    parser.add_argument("--link-provider", nargs=2, action="append", default=[], metavar=("NAMESPACE", "FILE"),
                        help="bind a named extern block directly to a native object, archive, or shared library")
    parser.add_argument("--allow-extern", action="append", default=[], metavar="NAMESPACE",
                        help="allow a named extern namespace to resolve from system or linked libraries")
    parser.add_argument("--libc", "--host-libc", dest="host_libc", action="store_true",
                        help="link with the host C runtime/libc")
    parser.add_argument("-L", "--link-dir", dest="link_dir", type=Path, action="append", default=[], metavar="DIR",
                        help="add a native library search directory")
    parser.add_argument("-l", "--link-lib", dest="link_lib", action="append", default=[], metavar="LIB",
                        help="link an external or system library (e.g. -lm, -lpthread)")
    parser.add_argument("--link-arg", dest="link_arg", action="append", default=[], metavar="ARG",
                        help="pass an extra raw argument to the native linker")
    parser.add_argument("--host-tls", action="store_true", help="link the Linux host OpenSSL TLS provider")
    parser.add_argument("--strip", action="store_true", help="strip symbols and unwind metadata from Linux executables")
    parser.add_argument("--text-base", "--image-base", dest="text_base", metavar="ADDR",
                        help="set the virtual load address for bare-metal ELF64 linking (--os none)")
    parser.add_argument("--stack-size", dest="stack_size", metavar="BYTES",
                        help="set the stack size for bare-metal or native linking")
    if include_macos_sdk:
        parser.add_argument("--macos-sdk", type=Path, help="use this macOS SDK for a macOS native link")


def build_compiler_flags(args, defines: dict[str, str], *, skip_runtime_define: bool = False) -> list[str]:
    flags: list[str] = []
    if "target" in defines and defines["target"] is not None:
        flags.extend(("--target", str(defines["target"])))
    if "os" in defines and defines["os"] is not None:
        flags.extend(("--os", str(defines["os"])))
    if not skip_runtime_define and "runtime" in defines and defines["runtime"] is not None:
        flags.append(f"-Fruntime={defines['runtime']}")
    if getattr(args, "profile", None):
        flags.extend(("--profile", str(args.profile)))
    if getattr(args, "max_specializations", None) is not None:
        flags.extend(("--max-specializations", str(args.max_specializations)))
    if getattr(args, "max_scratch_slots", None) is not None:
        flags.extend(("--max-scratch-slots", str(args.max_scratch_slots)))
    if getattr(args, "max_recursion_depth", None) is not None:
        flags.extend(("--max-recursion-depth", str(args.max_recursion_depth)))
    if getattr(args, "per_hart", None):
        flags.extend(("--per-hart", str(args.per_hart)))
    if getattr(args, "no_simd", False):
        flags.append("--no-simd")
    if getattr(args, "rvv", False):
        flags.append("--rvv")
    if getattr(args, "no_zba", False):
        flags.append("--no-zba")
    if getattr(args, "no_zbb", False):
        flags.append("--no-zbb")
    if getattr(args, "verify_clobber", False):
        flags.append("--verify-clobber")
    if getattr(args, "warn_spills", False):
        flags.append("--warn-spills")
    if getattr(args, "no_lifetime_window", False):
        flags.append("--no-lifetime-window")
    if getattr(args, "align_loops", None):
        flags.append(f"--align-loops={args.align_loops}")
    for feat in getattr(args, "features", ()):
        flags.append(f"-F{feat}")
    for name, value in defines.items():
        if name in ("target", "os", "runtime"):
            continue
        if value is None:
            flags.append(f"-D{name}")
        else:
            flags.append(f"-D{name}={value}")
    if getattr(args, "no_optimize", False):
        flags.append("--no-optimize")
    if getattr(args, "verify_ir", False):
        flags.append("--verify-ir")
    if getattr(args, "verify_after_each_pass", False):
        flags.append("--verify-after-each-pass")
    if getattr(args, "opt", None):
        flags.append(f"--opt={args.opt}")
    debug_info = getattr(args, "debug_info", None)
    if getattr(args, "debug_full", False):
        if debug_info and debug_info != "full":
            raise ValueError("-g conflicts with --debug-info=" + debug_info)
        debug_info = "full"
    if debug_info:
        flags.append(f"--debug-info={debug_info}")
    if getattr(args, "debug_runtime", None):
        flags.append(f"--debug-runtime={args.debug_runtime}")
    for mapping in getattr(args, "debug_prefix_map", ()):
        flags.append(f"--debug-prefix-map={mapping}")
    return flags


def native_link_cli_args(args, *, resolve_paths: bool = False) -> list[str]:
    out: list[str] = []
    def fmt(p: Path) -> str:
        return str(p.resolve() if resolve_paths else p)
    if getattr(args, "lockfile", None):
        out.extend(("--lockfile", fmt(args.lockfile)))
    for path in getattr(args, "link_object", ()):
        out.extend(("--link-object", fmt(path)))
    for namespace, path in getattr(args, "link_provider", ()):
        out.extend(("--link-provider", namespace, fmt(Path(path))))
    for namespace in getattr(args, "allow_extern", ()):
        out.extend(("--allow-extern", namespace))
    if getattr(args, "host_libc", False):
        out.append("--libc")
    for path in getattr(args, "link_dir", ()):
        out.extend(("-L", fmt(path)))
    for lib in getattr(args, "link_lib", ()):
        out.extend(("-l", lib))
    for flag in getattr(args, "link_arg", ()):
        out.append(f"--link-arg={flag}")
    if getattr(args, "host_tls", False):
        out.append("--host-tls")
    if getattr(args, "macos_sdk", None):
        out.extend(("--macos-sdk", fmt(args.macos_sdk)))
    if getattr(args, "text_base", None):
        out.extend(("--text-base", str(args.text_base)))
    if getattr(args, "stack_size", None):
        out.extend(("--stack-size", str(args.stack_size)))
    for mapping in getattr(args, "debug_prefix_map", ()):
        out.extend(("--debug-prefix-map", mapping))
    return out


def has_native_link_flags(args) -> bool:
    return bool(
        getattr(args, "link_object", None)
        or getattr(args, "link_provider", None)
        or getattr(args, "allow_extern", None)
        or getattr(args, "host_libc", False)
        or getattr(args, "link_dir", None)
        or getattr(args, "link_lib", None)
        or getattr(args, "link_arg", None)
        or getattr(args, "host_tls", False)
        or getattr(args, "macos_sdk", None)
        or getattr(args, "text_base", None)
        or getattr(args, "stack_size", None)
    )


def strip_linux_binary(path: Path, *, env=None) -> None:
    env_map = env if env is not None else os.environ
    search_path = env_map.get("PATH")
    strip_env = env_map.get("STRIP")
    strip_bin = (
        (shutil.which(strip_env, path=search_path) if strip_env else None)
        or shutil.which("strip", path=search_path)
        or shutil.which("llvm-strip", path=search_path)
    )
    if not strip_bin:
        return
    cmd = [
        strip_bin,
        "-s",
        "--remove-section=.eh_frame",
        "--remove-section=.eh_frame_hdr",
        "--remove-section=.comment",
    ]
    if "llvm-strip" not in Path(strip_bin).name.lower():
        cmd.append("--strip-section-headers")
    cmd.append(str(path))
    subprocess.run(cmd, env=env)


def host_platform_default() -> tuple[str, str]:
    return native_host_os(), native_host_arch()
