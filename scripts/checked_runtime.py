"""Build the freestanding serial checked runtime and its raw storage adapter."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from debug_runtime_layout import dew_layout, storage_sections


ROOT = Path(__file__).resolve().parents[1]
CHECKED = ROOT / "runtime" / "checked"
FOUNDATION = ROOT / "runtime" / "foundation"
DRIVER = ROOT / "runtime" / "driver"
MANIFEST_PATH = ROOT / "runtime" / "manifest.json"
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
COMPILER_CORE = tuple(MANIFEST["compiler_core"])
SHARED = (*COMPILER_CORE, *MANIFEST["shared_modules"])
DEMAND_GROUPS = MANIFEST["demand_groups"]
ALL_DEMAND_GROUPS = frozenset(DEMAND_GROUPS.keys())
DRIVER_SOURCES = tuple(MANIFEST["driver_sources"])


def demand_groups_for_symbols(undef_symbols, *, host_tls=False, debugger_host=False, bench_entry=False, all_optional=False):
    """Map undefined ds_* symbols to the transitive closure of manifest demand_groups."""
    if all_optional:
        return ALL_DEMAND_GROUPS
    needed = set()
    if debugger_host or bench_entry:
        needed.add("io_files")
    if host_tls:
        needed.add("fs_net_streams_tls")
    core_prefixes = ("ds_compiler_", "ds_utf8_", "ds_ll_", "ds_bytes_", "ds_bench_")
    prefix_map = (
        (("ds_file_", "ds_epoch_", "ds_monotonic_", "ds_time_sleep_"), "io_files"),
        (("ds_args_", "ds_env_", "ds_proc_"), "proc"),
        (("ds_json_",), "json"),
        (("ds_base64_", "ds_hex_"), "codecs"),
        (("ds_url_",), "url"),
        (("ds_time_",), "time"),
        (("ds_fs_", "ds_reader_", "ds_writer_", "ds_net_", "ds_tcp_", "ds_udp_", "ds_tls_"), "fs_net_streams_tls"),
        (("ds_http_",), "http"),
        (("ds_hash_", "ds_intern_", "ds_lru_"), "collections_hash"),
        (("ds_btree_", "ds_deque_", "ds_dsu_", "ds_fenwick_", "ds_heap_", "ds_trie_"), "collections_ordered"),
        (("ds_bitset_", "ds_bloom_", "ds_bsearch_", "ds_dedup_", "ds_is_sorted_", "ds_nth_", "ds_slotmap_", "ds_sort_"), "collections_bits_sort"),
        (("ds_num_",), "numbers"),
    )
    for sym in undef_symbols:
        if not sym.startswith("ds_") or sym.startswith(core_prefixes):
            continue
        matched = False
        for prefixes, group in prefix_map:
            if sym.startswith(prefixes):
                needed.add(group)
                matched = True
                break
        if not matched:
            return ALL_DEMAND_GROUPS
    # Transitive closure over manifest requires.
    changed = True
    while changed:
        changed = False
        for g in tuple(needed):
            for req in DEMAND_GROUPS[g]["requires"]:
                if req not in needed:
                    needed.add(req)
                    changed = True
    return frozenset(needed)
STORAGE_SIZES = MANIFEST["storage_sizes"]
CONTEXT_BYTES = STORAGE_SIZES["checked_state_bytes"]
COMMAND_STRINGS = tuple(MANIFEST["command_strings"])
COMPILER_HOT_PATHS = tuple(MANIFEST["compiler_hot_paths"])
COMPILER_HOST_EXPORTS = MANIFEST["compiler_host_exports"]

CAP_DEFAULT_SCRATCH = 256
CAP_MAX_SCRATCH = 4096
CAP_DEFAULT_RECUR = 256
CAP_MAX_RECUR = 65536
CAPS_MAGIC = 0x50414344  # "DCAP" LE


def checked_state_bytes(max_scratch=CAP_DEFAULT_SCRATCH):
    if max_scratch == CAP_DEFAULT_SCRATCH:
        return CONTEXT_BYTES
    lg = min(max_scratch, 64)
    sm = max_scratch - lg
    arena_off = 512 + (max_scratch << 5)
    large_off = (arena_off + 8192 + 63) & ~63
    small_off = large_off + (lg << 10)
    arena_data_off = small_off + (sm << 7)
    return arena_data_off + 262144


def parse_caps_payload(payload):
    if len(payload) != 12:
        raise ValueError("malformed dew.caps payload length")
    magic = int.from_bytes(payload[0:4], "little")
    scratch = int.from_bytes(payload[4:8], "little")
    recur = int.from_bytes(payload[8:12], "little")
    if magic != CAPS_MAGIC or not (1 <= scratch <= CAP_MAX_SCRATCH) or not (1 <= recur <= CAP_MAX_RECUR):
        raise ValueError("malformed dew.caps payload values")
    return scratch, recur


def resolve_cli_caps(args):
    prof = getattr(args, "profile", None)
    def_scratch, def_recur, mask = CAP_DEFAULT_SCRATCH, CAP_DEFAULT_RECUR, 0
    if prof is not None:
        if prof == "compact":
            def_scratch, def_recur, mask = 64, 64, 3
        elif prof == "large":
            def_scratch, def_recur, mask = 1024, 1024, 3
        elif prof in ("checked", "kernel"):
            def_scratch, def_recur, mask = 256, 256, 3
        else:
            raise ValueError(f"unknown profile: {prof!r}")
    s = getattr(args, "max_scratch_slots", None)
    if s is not None:
        if not (1 <= s <= CAP_MAX_SCRATCH):
            raise ValueError(f"invalid max_scratch_slots (expected 1..{CAP_MAX_SCRATCH}): {s}")
        def_scratch = s
        mask |= 1
    r = getattr(args, "max_recursion_depth", None)
    if r is not None:
        if not (1 <= r <= CAP_MAX_RECUR):
            raise ValueError(f"invalid max_recursion_depth (expected 1..{CAP_MAX_RECUR}): {r}")
        def_recur = r
        mask |= 2
    return def_scratch, def_recur, mask


def reconcile_caps(args, obj_caps):
    cli_s, cli_r, mask = resolve_cli_caps(args)
    obj_s, obj_r = obj_caps if obj_caps is not None else (CAP_DEFAULT_SCRATCH, CAP_DEFAULT_RECUR)
    if (mask & 1) and cli_s != obj_s:
        raise ValueError(f"max_scratch_slots mismatch: object has {obj_s}, linker flag has {cli_s}")
    if (mask & 2) and cli_r != obj_r:
        raise ValueError(f"max_recursion_depth mismatch: object has {obj_r}, linker flag has {cli_r}")
    return obj_s, obj_r


def add_runtime_selection(parser):
    parser.add_argument("--runtime-dew", type=Path, metavar="COMPILER",
                        help="use the Dew serial runtime compiled by this Dew compiler")
    parser.add_argument("--no-vectors", dest="no_vectors", action="store_true",
                        help="disable SIMD in the Dew runtime byte scanner")
    parser.add_argument("--profile", dest="profile", default=None,
                        help="bounded-capacity profile (checked, kernel, compact, large)")
    parser.add_argument("--max-scratch-slots", dest="max_scratch_slots", type=int, default=None,
                        help="override checked activation scratch slot cap (1..4096, default: 256)")
    parser.add_argument("--max-recursion-depth", dest="max_recursion_depth", type=int, default=None,
                        help="override checked recursion depth cap (1..65536, default: 256)")
    parser.add_argument("--bench-stats", dest="bench_stats", action="store_true",
                        help="enable opt-in runtime allocation/mmap counters for benchmark probing")
    parser.add_argument("--runtime-target", default=None,
                        help="override target passed when compiling the Dew checked runtime (e.g. x86_64-fp16)")


_COMPILER_SUPPORTS_F_CACHE: dict[str, bool] = {}


def compiler_supports_feature_flag(compiler: Path) -> bool:
    key = str(compiler)
    cached = _COMPILER_SUPPORTS_F_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        res = subprocess.run([key, "--help"], capture_output=True, text=True, check=False)
        supported = "-F " in (res.stdout or "")
    except OSError:
        supported = True
    _COMPILER_SUPPORTS_F_CACHE[key] = supported
    return supported


def runtime_compiler(args):
    return (getattr(args, "runtime_dew", None) or ROOT / "build" / "dewdrop-dew").resolve()


def _cache_source_key(path):
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else Path("cache") / path.name


def compile_checked(args, work, target, host, *, wasi=False, wasi_sockets=False, wasi2=False, host_tls=False, host_libc=False, tasks=False, wasm_debug=False, js_host=False, windows_net=False, demand_groups=None, max_scratch_slots=CAP_DEFAULT_SCRATCH, max_recursion_depth=CAP_DEFAULT_RECUR):
    if (ROOT / "self_host").is_dir():
        cache = ROOT / "build" / "cache" / "dew-runtime"
    else:
        cache_env = "LOCALAPPDATA" if os.name == "nt" else "XDG_CACHE_HOME"
        cache_home = Path(os.environ.get(cache_env) or Path.home() / ".cache")
        cache = cache_home / "dewdrop" / "dew-runtime"
    cache.mkdir(parents=True, exist_ok=True)
    files = [FOUNDATION / "unit.dew"]
    if host != "wasm":
        files.append(FOUNDATION / "native_memory.dew")
    compiler_only = getattr(args, "compiler_host", False) and not getattr(args, "debugger_host", False)
    if compiler_only:
        files.extend(CHECKED / f"{name}.dew" for name in COMPILER_CORE)
    elif host == "linux" and demand_groups is not None:
        files.extend(CHECKED / f"{name}.dew" for name in COMPILER_CORE)
        selected_shared = set()
        for g in demand_groups:
            for mod in DEMAND_GROUPS[g]["modules"]:
                if mod in MANIFEST["shared_modules"]:
                    selected_shared.add(mod)
        for name in MANIFEST["shared_modules"]:
            if name in selected_shared:
                files.append(CHECKED / f"{name}.dew")
    else:
        files.extend(CHECKED / f"{name}.dew" for name in SHARED)
    if host == "wasm":
        files.append(CHECKED / ("wasm_js.dew" if js_host else "wasm.dew"))
    else:
        files.extend((CHECKED / "native.dew", CHECKED / f"{host}.dew"))
        if host != "linux":
            files.extend((FOUNDATION / f"{host}_platform.dew", CHECKED / "desktop_memory.dew"))
        if host == "windows":
            files.append(FOUNDATION / "windows_arguments.dew")
    if not compiler_only:
        if host == "linux" and demand_groups is not None:
            if "io_files" in demand_groups:
                files.extend((CHECKED / "stdlib_io_linux.dew", CHECKED / "files.dew"))
            if "fs_net_streams_tls" in demand_groups:
                files.append(CHECKED / "net_linux.dew")
                tls_backend = "linux" if host_tls else "unsupported"
                files.append(CHECKED / f"tls_{tls_backend}.dew")
            if "proc" in demand_groups:
                files.append(CHECKED / "stdlib_proc_linux.dew")
        elif host == "wasm" and wasi2:
            files.extend((CHECKED / "wasi2_cabi.dew", CHECKED / "stdlib_io_wasip2.dew",
                          CHECKED / "files.dew", CHECKED / "net_wasip2.dew"))
            tls_backend = "unsupported"
            files.append(CHECKED / f"tls_{tls_backend}.dew")
            files.append(CHECKED / "stdlib_proc_unsupported.dew")
        else:
            io = host if host in ("linux", "macos", "windows") else "wasi" if wasi else "unsupported"
            files.append(CHECKED / f"stdlib_io_{io}.dew")
            if io != "unsupported":
                files.append(CHECKED / "files.dew")
            network = (
                "linux" if host == "linux"
                else "macos" if host == "macos"
                else "windows" if (host == "windows" and windows_net)
                else "wasi" if (host == "wasm" and wasi_sockets and not js_host)
                else "unsupported"
            )
            files.append(CHECKED / f"net_{network}.dew")
            tls_backend = "linux" if (host == "linux" and host_tls) else "unsupported"
            files.append(CHECKED / f"tls_{tls_backend}.dew")
            proc_backend = (
                host if host in ("linux", "macos", "windows")
                else "wasi" if (host == "wasm" and wasi and not wasi2 and not js_host)
                else "unsupported"
            )
            files.append(CHECKED / f"stdlib_proc_{proc_backend}.dew")
    if getattr(args, "compiler_host", False):
        files.extend(DRIVER / f"{name}.dew" for name in (*DRIVER_SOURCES, host))
        if host in ("linux", "macos"):
            files.append(DRIVER / "test_command.dew")
    if getattr(args, "debugger_host", False):
        host_adapters = {
            "linux": "ptrace_host.dew",
            "macos": "macos_mach_host.dew",
            "windows": "windows_debug_host.dew",
        }
        if adapter := host_adapters.get(host):
            files.append(ROOT / "dewbug" / "native" / adapter)
    if tasks:
        files.extend((CHECKED / "tasks.dew", CHECKED / f"tasks_{host}.dew"))
    inspect = getattr(args, "native_debug_inspect", False)
    if inspect:
        files.append(CHECKED / "debug_inspect.dew")
        if tasks:
            files.extend((CHECKED / "debug_tasks.dew", CHECKED / "tasks_inspect.dew", dew_layout(cache)))
    if wasm_debug:
        files.append(CHECKED / "debug_wasm.dew")
    compiler = runtime_compiler(args)
    use_new_flags = compiler_supports_feature_flag(compiler)
    feat_prefix = "-F" if use_new_flags else "-D"
    vec_val = "off" if getattr(args, "no_vectors", False) else "on"
    suffix = ".wasm" if host == "wasm" else ".o"
    options = ["--target", target, f"{feat_prefix}vectors_enabled={vec_val}"]
    if getattr(args, "compiler_host", False):
        options.append(f"{feat_prefix}compiler_host=on")
    if getattr(args, "bench_stats", False):
        options.append(f"{feat_prefix}bench_stats=on")
    if host != "wasm":
        options.extend(("--os", host))
    if host == "linux" and (host_libc or host_tls):
        options.append(f"{feat_prefix}host_libc=on")
    if tasks:
        options.append(f"{feat_prefix}tasks_enabled=on")
    if inspect or wasm_debug:
        options.append(f"{feat_prefix}debug_inspection=on")
    if max_scratch_slots != CAP_DEFAULT_SCRATCH:
        if use_new_flags:
            options.extend(("--max-scratch-slots", str(max_scratch_slots)))
        else:
            options.append(f"-Dmax_scratch_slots={max_scratch_slots}")
    if max_recursion_depth != CAP_DEFAULT_RECUR:
        if use_new_flags:
            options.extend(("--max-recursion-depth", str(max_recursion_depth)))
        else:
            options.append(f"-Dmax_recursion_depth={max_recursion_depth}")
    debug_info = getattr(args, "native_debug_info", "none")
    if debug_info != "none":
        optimization = getattr(args, "native_debug_optimization", "debug")
        options.extend((f"--opt={optimization}", f"--debug-info={debug_info}", "--debug-runtime=off"))
        options.extend(f"--debug-prefix-map={mapping}" for mapping in args.debug_prefix_map)
        if inspect and tasks:
            options.append(f"--debug-prefix-map={files[-1].parent}=<dew-generated>")
    source_text = [path.read_bytes() for path in files]
    digest = hashlib.sha256(Path(__file__).read_bytes())
    digest.update(MANIFEST_PATH.read_bytes())
    digest.update(os.fsencode(compiler))
    with compiler.open("rb") as stream:
        digest.update(hashlib.file_digest(stream, "sha256").digest())
    digest.update(b"dew")
    digest.update("\0".join(options).encode())
    for path, contents in zip(files, source_text, strict=True):
        digest.update(b"\0" + os.fsencode(_cache_source_key(path)) + b"\0" + contents)
    artifact = cache / f"{host}-{target}-{digest.hexdigest()}{suffix}"
    magic = b"\0asm" if host == "wasm" else b"\x7fELF"
    if artifact.is_file():
        with artifact.open("rb") as stream:
            if stream.read(4) == magic:
                return artifact
    with tempfile.NamedTemporaryFile(prefix=f"{host}-{target}-", suffix=suffix, dir=cache, delete=False) as pending:
        output = Path(pending.name)
    try:
        with output.open("wb") as stream:
            subprocess.run((compiler, *options, *files), cwd=ROOT, stdout=stream, check=True)
        with output.open("rb") as stream:
            if stream.read(4) != magic:
                raise ValueError(f"{compiler} did not produce a checked runtime object")
        os.replace(output, artifact)
    finally:
        output.unlink(missing_ok=True)
    return artifact


def strings(records, width):
    data = bytearray()
    for text in records:
        encoded = text.encode("ascii")
        if len(encoded) >= width:
            raise ValueError(f"checked runtime record exceeds {width} bytes: {text!r}")
        data.extend(encoded.ljust(width, b"\0"))
    return bytes(data)


def diagnostic_records():
    reasons = (CHECKED / "messages.txt").read_text(encoding="ascii").splitlines()
    return strings((f"trap: {reason}\n" for reason in reasons), STORAGE_SIZES["diag_record_bytes"])


def wasm_diagnostic_records():
    reasons = (CHECKED / "messages.txt").read_text(encoding="ascii").splitlines()
    offset = len(reasons) * 2
    header = bytearray()
    payload = bytearray()
    for reason in reasons:
        encoded = f"trap: {reason}\n".encode("ascii")
        header.extend(offset.to_bytes(2, "little"))
        payload.extend(encoded)
        payload.append(0)
        offset += len(encoded) + 1
    return bytes(header + payload)


def compiler_records():
    records = [text.encode("ascii") for text in json.loads((DRIVER / "text.json").read_text(encoding="ascii"))]
    offset = len(records) * 4
    header = bytearray()
    payload = bytearray()
    for encoded in records:
        header.extend(offset.to_bytes(4, "little"))
        payload.extend(encoded)
        payload.append(0)
        offset += len(encoded) + 1
    return bytes(header + payload)


def native_storage(work, host, *, compiler_host=False, debugger_host=False, tasks=False, inspect=False, max_scratch_slots=CAP_DEFAULT_SCRATCH):
    prefix = "_" if host == "macos" else ""

    def data(symbol, contents):
        symbol = prefix + symbol
        yield f".globl {symbol}"
        yield f"{symbol}:"
        for start in range(0, len(contents), 32):
            yield ".byte " + ",".join(map(str, contents[start:start + 32]))

    def zero(symbol, bytes):
        symbol = prefix + symbol
        return [".balign 64", f".globl {symbol}", f"{symbol}:", f".zero {bytes}"]

    source = work / "checked-storage.S"
    scratch_spares = (
        STORAGE_SIZES["scratch_spares_linux_compiler"] if compiler_host and host == "linux"
        else STORAGE_SIZES["scratch_spares_linux"] if host == "linux"
        else STORAGE_SIZES["scratch_spares_desktop"]
    )
    lines = [".bss", *zero("dd_checked_state", checked_state_bytes(max_scratch_slots) + scratch_spares),
             *zero("dd_checked_stats_buffer", STORAGE_SIZES["stats_buffer_bytes"]),
             *zero("dd_proc_args", STORAGE_SIZES["proc_args_bytes"])]
    compiler_only = compiler_host and not debugger_host
    if not compiler_only:
        lines.extend((*zero("dd_fs_table", STORAGE_SIZES["fs_table_bytes"]),
                      *zero("dd_tls_table", STORAGE_SIZES["tls_table_bytes"])))
        if host in ("macos", "windows"):
            lines.extend(zero("dd_net_table", STORAGE_SIZES["net_table_bytes"]))
        if host == "windows":
            lines.extend(zero("dd_win_fs_handles", STORAGE_SIZES["win_fs_handles_bytes"]))
    if compiler_host:
        lines.extend(zero("dh_options", STORAGE_SIZES["options_bytes"]))
    if tasks:
        lines.extend(zero("dd_task_state", STORAGE_SIZES["task_state_bytes"]))
    if inspect:
        debug_state, debug_descriptor = storage_sections(tasks, host, max_scratch_slots=max_scratch_slots)
        lines.extend(debug_state)
    sections = {"macos": ".section __TEXT,__const", "windows": '.section .rdata,"dr"',
                "linux": ".section .rodata"}
    lines.extend((sections[host], ".balign 8", *data("dd_checked_messages", diagnostic_records()),
                  *data("dd_checked_command_data", strings(COMMAND_STRINGS, STORAGE_SIZES["command_record_bytes"]))))
    if inspect:
        lines.extend(debug_descriptor)
    if compiler_host:
        lines.extend(data("dh_text", compiler_records()))
    if host == "linux":
        lines.append('.section .note.GNU-stack,"",%progbits')
    source.write_text("\n".join(lines) + "\n", encoding="ascii")
    return source


def wasm_storage(work, compiler_host=False, debug_fault=None, *, js_host=False):
    source = work / "checked-host.wat"
    entries = () if js_host else (
        ("root_commit", 2, True), ("root_clear", 3, False), ("root_copy", 4, False),
        ("entry_is_run", 0, True), ("entry_invoke", 1, True), ("entry_event", 1, True),
    )
    # This alias keeps generated application-only imports out of raw units.
    imports = ['  (import "rt" "memory" (memory $runtime 1))']
    exports = []
    for name, count, result in entries:
        params = f" (param {' '.join(['i32'] * count)})" if count else ""
        returns = " (result i32)" if result else ""
        imports.append(f'  (import "host" "{name}" (func ${name}{params}{returns}))')
        exports.append(f'  (export "{name}" (func ${name}))')
    messages = wasm_diagnostic_records()
    if len(messages) > STORAGE_SIZES["wasm_diag_max_bytes"]:
        raise ValueError("checked diagnostics do not fit in the runtime static page")
    def init(position, data):
        encoded = "".join(f"\\{byte:02x}" for byte in data)
        return f'  (data (memory $runtime) (i32.const {position}) "{encoded}")'

    data = [init(STORAGE_SIZES["wasm_diag_offset"], messages)]
    if compiler_host:
        records = compiler_records()
        if len(records) > STORAGE_SIZES["wasm_compiler_max_bytes"]:
            raise ValueError("compiler diagnostics do not fit in the runtime static page")
        data.append(init(STORAGE_SIZES["wasm_compiler_offset"], records))
    if debug_fault:
        data.extend(('  (memory $debug_state (export "debug-state") 1 1)',
                     '  (global $fault_marker (mut i32) (i32.const 0))',
                     '  (func $debug_checked_fault (export "debug_checked_fault") '
                     f'(export "{debug_fault}") (param i32) '
                     'i32.const 0 local.get 0 i32.store $debug_state '
                     'i32.const 1 global.set $fault_marker)'))
    source.write_text("\n".join(["(module", *imports, *exports, *data, ")"]), encoding="ascii")
    return source
