"""Check production compiler-host I/O failure, retry, and ownership contracts."""

import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import tempfile


class CommandExit(Exception):
    def __init__(self, status):
        self.status = status


SOURCE = b"pub fn main() -> U32 { 42 }\n"
BAD_SOURCE = b"pub fn main() -> U32 {\n    let x = nope\n    x\n}\n"


def host_elf_arch():
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        return "x86_64"
    if machine in ("aarch64", "arm64"):
        return "aarch64"
    if machine == "riscv64":
        return "riscv64"
    return "x86_64"


def parse_elf64_symbol_names(blob):
    if len(blob) < 64 or blob[:4] != b"\x7fELF" or blob[4] != 2 or blob[5] != 1:
        raise AssertionError("expected 64-bit little-endian ELF object")
    e_shoff = struct.unpack_from("<Q", blob, 40)[0]
    e_shentsize, e_shnum = struct.unpack_from("<HH", blob, 58)
    sections = []
    for idx in range(e_shnum):
        off = e_shoff + idx * e_shentsize
        sh_name, sh_type, _flags, _addr, sh_offset, sh_size, sh_link, _info, _align, sh_entsize = (
            struct.unpack_from("<IIQQQQIIQQ", blob, off)
        )
        sections.append((sh_type, sh_offset, sh_size, sh_link, sh_entsize))
    names = set()
    for sh_type, sh_offset, sh_size, sh_link, sh_entsize in sections:
        if sh_type != 2 or sh_entsize < 24 or sh_link >= len(sections):  # SHT_SYMTAB
            continue
        _, str_off, str_size, _, _ = sections[sh_link]
        strtab = blob[str_off:str_off + str_size]
        for pos in range(sh_offset, sh_offset + sh_size, sh_entsize):
            st_name = struct.unpack_from("<I", blob, pos)[0]
            if st_name >= len(strtab):
                raise AssertionError(f"ELF st_name offset {st_name} out of range (strtab={len(strtab)})")
            end = strtab.find(b"\0", st_name)
            if end == -1:
                raise AssertionError(f"unterminated ELF .strtab entry at offset {st_name}")
            names.add(strtab[st_name:end].decode("utf-8"))
    return names


def strace_counts(command, log_path):
    strace = shutil.which("strace")
    if not strace:
        return None
    env = os.environ.copy()
    env["LC_ALL"] = "C"
    env["DEW_TASK_WORKERS"] = "0"
    proc = subprocess.run(
        (strace, "-f", "-c", "-e", "trace=pread64,mmap,munmap", "-o", str(log_path), *command),
        capture_output=True,
        env=env,
        timeout=60,
    )
    stderr_text = proc.stderr.decode("utf-8", errors="replace")
    if any(tok in stderr_text for tok in ("Operation not permitted", "ptrace", "Could not attach")):
        return None
    if not log_path.exists():
        return None
    text = log_path.read_text(encoding="utf-8", errors="replace")
    if "% time" not in text:
        return None
    counts = {"pread64": 0, "mmap": 0, "munmap": 0}
    for line in text.splitlines():
        m = re.match(r"^\s*[\d.]+\s+[\d.]+\s+\d+\s+(\d+)\s+(?:\d+\s+)?(pread64|mmap|munmap)\s*$", line)
        if m:
            counts[m.group(2)] = int(m.group(1))
    if counts["pread64"] <= 0 or counts["mmap"] <= 0:
        raise AssertionError(f"strace summary missing expected syscall counts: {counts}\n{text}")
    return proc, counts


def verify_window_lru_and_strtab(compiler, directory):
    arch = host_elf_arch()
    base_cmd = (str(compiler), f"--target={arch}", "--os=linux")
    pad = "// " + ("x" * 76) + "\n"
    strace_used = True

    # 1. pread64 thrash regression (6 x >32 KiB struct files, 30 alternating rounds).
    #    Fails on 2-window / unkeyed records (222 pread64s), passes with 16-window LRU + keys (<= 40).
    thrash_dir = directory / "thrash"
    thrash_dir.mkdir()
    thrash_files = []
    for idx in range(6):
        src = (
            f"struct Rec{idx} {{\n"
            f"    mut a: U32; b2: U32; mut c34: U32; eightbyt: U32;\n"
            f"    eightbyt9: U32; mut long_field_alpha_{idx}: U32; long_field_bravo_{idx}: U32;\n"
            f"}}\n"
            + (pad * 450)
        )
        p = thrash_dir / f"rec{idx}.dew"
        p.write_text(src, encoding="ascii")
        thrash_files.append(p)
    body_lines = [
        "struct Pair<t> { first: t; second: U32 }",
        "#repr(union)\nstruct WordUnion { as_u32: U32; as_bytes: U32 }",
        "pub fn main() -> U32 {",
        "    var acc = 0u32;",
    ]
    for idx in range(6):
        body_lines.append(
            f"    let r{idx} = Rec{idx}::{{ a: {idx + 1}u32; b2: 2u32; c34: 3u32; eightbyt: 4u32; "
            f"eightbyt9: 5u32; long_field_alpha_{idx}: 6u32; long_field_bravo_{idx}: 7u32 }};"
        )
    for rnd in range(30):
        for idx in range(6):
            body_lines.append(
                f"    acc = acc + r{idx}.a + r{idx}.eightbyt + r{idx}.eightbyt9 + "
                f"r{idx}.long_field_alpha_{idx} + r{idx}.long_field_bravo_{idx} + {rnd}u32;"
            )
    body_lines.extend([
        "    let p: Pair<U32> = { first: acc; second: 1u32 };",
        "    let u = WordUnion::{ as_u32: p.first };",
        "    u.as_u32 + p.second",
        "}",
    ])
    driver = thrash_dir / "main.dew"
    driver.write_text("\n".join(body_lines) + "\n", encoding="ascii")
    thrash_files.append(driver)
    thrash_cmd = (*base_cmd, *(str(p) for p in thrash_files))
    traced = strace_counts(thrash_cmd, thrash_dir / "strace.txt")
    if traced is not None:
        run, counts = traced
        if run.returncode != 0 or not run.stdout.startswith(b"\x7fELF"):
            raise AssertionError((run.returncode, run.stderr))
        if counts["pread64"] > 40:
            raise AssertionError(f"pread64 thrash regression: {counts['pread64']} > 40")
        if counts["mmap"] != counts["munmap"]:
            raise AssertionError(f"mmap leak on thrash test: {counts}")
    else:
        strace_used = False
        run = subprocess.run(thrash_cmd, capture_output=True, timeout=60)
        if run.returncode != 0 or not run.stdout.startswith(b"\x7fELF"):
            raise AssertionError((run.returncode, run.stderr))

    # 2. >16-window LRU eviction + 32 KiB & 64 KiB boundary identifiers + error teardown.
    evict_dir = directory / "evict"
    evict_dir.mkdir()
    evict_files = []
    for idx in range(20):
        p = evict_dir / f"w{idx:02}.dew"
        p.write_text(f"fn evict_fn_{idx:02}() -> U32 {{ {idx + 1}u32 }}\n" + (pad * 460), encoding="ascii")
        evict_files.append(p)
    # Place identifiers directly across 32768 B (32 KiB) and 65536 B (64 KiB) offsets.
    bsrc = "fn "
    bsrc += " " * ((-5 - len(bsrc)) % 32768)
    bsrc += "cross_32k_fn() -> U32 { 11u32 }\nfn "
    bsrc += " " * ((-5 - len(bsrc)) % 65536)
    bsrc += "cross_64k_fn() -> U32 { 22u32 }\npub fn main() -> U32 {\n    cross_32k_fn() + cross_64k_fn()"
    for idx in range(20):
        bsrc += f" + evict_fn_{idx:02}()"
    bsrc += "\n}\n"
    boundary_file = evict_dir / "boundary.dew"
    boundary_file.write_text(bsrc, encoding="ascii")
    evict_files.append(boundary_file)
    evict_cmd = (*base_cmd, *(str(p) for p in evict_files))
    traced = strace_counts(evict_cmd, evict_dir / "strace.txt")
    if traced is not None:
        run, counts = traced
        if run.returncode != 0 or not run.stdout.startswith(b"\x7fELF"):
            raise AssertionError((run.returncode, run.stderr))
        if counts["mmap"] != counts["munmap"]:
            raise AssertionError(f"mmap leak on >16-window eviction: {counts}")
    else:
        strace_used = False
        run = subprocess.run(evict_cmd, capture_output=True, timeout=60)
        if run.returncode != 0 or not run.stdout.startswith(b"\x7fELF"):
            raise AssertionError((run.returncode, run.stderr))

    # Error exit after populating all 16 windows must report the diagnostic with 0 mmap leaks.
    bad_tail = evict_dir / "bad.dew"
    bad_tail.write_text("pub fn main() -> U32 {\n    evict_fn_00() + evict_fn_19() + missing_after_lru\n}\n", encoding="ascii")
    err_cmd = (*base_cmd, *(str(p) for p in evict_files[:-1]), str(bad_tail))
    traced = strace_counts(err_cmd, evict_dir / "err_strace.txt")
    if traced is not None:
        run, counts = traced
        if run.returncode != 1 or b"`missing_after_lru` is not defined" not in run.stderr:
            raise AssertionError((run.returncode, run.stderr))
        if counts["mmap"] != counts["munmap"]:
            raise AssertionError(f"mmap leak on LRU error exit: {counts}")
    else:
        strace_used = False
        run = subprocess.run(err_cmd, capture_output=True, timeout=60)
        if run.returncode != 1 or b"`missing_after_lru` is not defined" not in run.stderr:
            raise AssertionError((run.returncode, run.stderr))

    # 3. dh_source_synth_finish invalidation after STATE_WINDOW_CACHE holds populated extra slots.
    #    The 5 chunks fit inside the 16-window LRU; top-level string global `greeting` invokes
    #    dh_source_synth_finish, so invalidating all 14 extra windows forces re-reading all 5 chunks
    #    (>= 13 pread64s total, vs 10 if invalidate_extra_windows were omitted).
    synth_dir = directory / "synth"
    synth_dir.mkdir()
    zig_src = (
        "fn c0() i32 { return 1; }\n" + (pad * 450)
        + "fn c1() i32 { return 2; }\n" + (pad * 450)
        + "fn c2() i32 { return 3; }\n" + (pad * 450)
        + "fn c3() i32 { return 4; }\n" + (pad * 450)
        + 'const greeting = "hello";\n'
        + "export fn greet_len() usize { return greeting.len; }\n"
        + "pub fn main() i32 {\n"
        + "    return c0() + c1() + c2() + c3() + @as(i32, @intCast(greet_len())) - 15;\n"
        + "}\n"
    )
    zig_file = synth_dir / "padded_synth.zig"
    zig_file.write_text(zig_src, encoding="ascii")
    synth_cmd = (*base_cmd, str(zig_file))
    traced = strace_counts(synth_cmd, synth_dir / "strace.txt")
    if traced is not None:
        run, counts = traced
        if run.returncode != 0 or not run.stdout.startswith(b"\x7fELF"):
            raise AssertionError((run.returncode, run.stderr))
        if counts["mmap"] != counts["munmap"]:
            raise AssertionError(f"mmap leak on dh_source_synth_finish test: {counts}")
        if counts["pread64"] < 13:
            raise AssertionError(f"dh_source_synth_finish did not invalidate extra windows: pread64={counts['pread64']} < 13")
    else:
        strace_used = False
        run = subprocess.run(synth_cmd, capture_output=True, timeout=60)
        if run.returncode != 0 or not run.stdout.startswith(b"\x7fELF"):
            raise AssertionError((run.returncode, run.stderr))

    # 4. ELF .strtab emission for 1/63/64/65/100 B fn/static, 64/65 B .local.N, Type::method,
    #    generics, and freestanding exact (64/65 B) + quoted explicit extern symbols.
    strtab_dir = directory / "strtab"
    strtab_dir.mkdir()
    fn63 = "f" + ("a" * 62)
    fn64 = "f" + ("b" * 63)
    fn65 = "f" + ("c" * 64)
    fn100 = "f" + ("d" * 99)
    st1 = "Z"
    st63 = "S" + ("D" * 62)
    st64 = "S" + ("E" * 63)
    st65 = "S" + ("F" * 64)
    st100 = "S" + ("G" * 99)
    loc64 = "l" + ("g" * 63)
    loc65 = "l" + ("h" * 64)
    lst64 = "L" + ("I" * 63)
    lst65 = "L" + ("J" * 64)
    mod_a = strtab_dir / "mod_a.dew"
    mod_a.write_text(
        f"static {st1}: U32 = 1u32\n"
        f"static {st63}: U32 = 2u32\n"
        f"static {st64}: U32 = 3u32\n"
        f"static {st65}: U32 = 4u32\n"
        f"static {st100}: U32 = 5u32\n"
        f"local static {lst64}: U32 = 3u32\n"
        f"local static {lst65}: U32 = 4u32\n"
        f"#noinline\nlocal fn {loc64}() -> U32 {{ {lst64} }}\n"
        f"#noinline\nlocal fn {loc65}() -> U32 {{ {lst65} }}\n"
        f"#noinline\nfn q() -> U32 {{ {st1} }}\n"
        f"#noinline\nfn {fn63}() -> U32 {{ {st63} }}\n"
        f"#noinline\nfn {fn64}() -> U32 {{ {loc64}() + {st64} }}\n"
        f"#noinline\nfn {fn65}() -> U32 {{ {loc65}() + {st65} }}\n"
        f"#noinline\nfn {fn100}() -> U32 {{ {st100} }}\n"
        "struct Widget { v: U32 }\n"
        "#noinline\nfn Widget::get(w: Widget) -> U32 { w.v }\n"
        "#noinline\nfn id<t>(x: t) -> t { x }\n",
        encoding="ascii",
    )
    mod_b = strtab_dir / "mod_b.dew"
    mod_b.write_text(
        f"local static {lst64}: U32 = 5u32\n"
        f"local static {lst65}: U32 = 6u32\n"
        f"#noinline\nlocal fn {loc64}() -> U32 {{ {lst64} }}\n"
        f"#noinline\nlocal fn {loc65}() -> U32 {{ {lst65} }}\n"
        "pub fn main() -> U32 {\n"
        "    let w = Widget::{ v: id(7u32) };\n"
        f"    q() + {fn63}() + {fn64}() + {fn65}() + {fn100}() + {loc64}() + {loc65}() + Widget::get(w)\n"
        "}\n",
        encoding="ascii",
    )
    expected_syms = {
        "dw_q",
        f"dw_{fn63}",
        f"dw_{fn64}",
        f"dw_{fn65}",
        f"dw_{fn100}",
        f"dw_{st1}",
        f"dw_{st63}",
        f"dw_{st64}",
        f"dw_{st65}",
        f"dw_{st100}",
        f"dw_{loc64}.local.0",
        f"dw_{loc64}.local.1",
        f"dw_{loc65}.local.0",
        f"dw_{loc65}.local.1",
        f"dw_{lst64}.local.0",
        f"dw_{lst64}.local.1",
        f"dw_{lst65}.local.0",
        f"dw_{lst65}.local.1",
        "dw_Widget__get",
        "dw_id",
    }
    for extra_flags in ((), ("--opt=debug",)):
        run = subprocess.run((*base_cmd, *extra_flags, str(mod_a), str(mod_b)), capture_output=True, timeout=60)
        if run.returncode != 0:
            raise AssertionError((extra_flags, run.returncode, run.stderr))
        syms = parse_elf64_symbol_names(run.stdout)
        missing = expected_syms - syms
        if missing:
            raise AssertionError(f"missing expected ELF .strtab symbols ({extra_flags}): {sorted(missing)}")

    # Freestanding exact plain-ASCII (64 B & 65 B) via elf_row_symbol_name(..., exact=true)
    # and quoted/escaped explicit extern via elf_symbol_name fallback, in both release and --opt=debug.
    ex64 = "e" + ("k" * 63)
    ex65 = "e" + ("m" * 64)
    free_file = strtab_dir / "exact.dew"
    free_file.write_text(
        'freestanding;\n'
        'extern "dew.platform" { fn ext_q() -> U32 = "quoted\\x5fname"; }\n'
        f"export fn {ex64}() -> U32 {{ ext_q() }}\n"
        f"export fn {ex65}() -> U32 {{ {ex64}() }}\n",
        encoding="ascii",
    )
    for extra_flags in ((), ("--opt=debug",)):
        run = subprocess.run((*base_cmd, *extra_flags, str(free_file)), capture_output=True, timeout=60)
        if run.returncode != 0:
            raise AssertionError((extra_flags, run.returncode, run.stderr))
        free_syms = parse_elf64_symbol_names(run.stdout)
        for expected in (ex64, ex65, "quoted_name"):
            if expected not in free_syms:
                raise AssertionError(f"missing expected freestanding ELF symbol {expected!r} ({extra_flags})")
    return strace_used


def verify_native(compiler):
    with tempfile.TemporaryDirectory(prefix="dewdrop-driver-") as directory:
        root = Path(directory)
        path = root / "compile.dew"
        path.write_bytes(SOURCE)
        with open("/dev/full", "wb") as output:
            run = subprocess.run((compiler, path), stdout=output, capture_output=False,
                                 stderr=subprocess.PIPE, timeout=30)
        if (run.returncode, run.stderr) != (2, b"dewdrop: could not write the artifact\n"):
            raise AssertionError((run.returncode, run.stderr))
        run = subprocess.run((compiler,), input=SOURCE, capture_output=True, timeout=30)
        if (run.returncode, run.stdout, run.stderr) != (
            2, b"", b"dewdrop: expected a seekable input smaller than 4 GiB on stdin\n",
        ):
            raise AssertionError((run.returncode, run.stdout, run.stderr))
        return verify_window_lru_and_strtab(compiler, root)


def verify_wasi(engine, module, mode):
    import wasmtime

    store = wasmtime.Store(engine)
    linker = wasmtime.Linker(engine)
    output = {1: bytearray(), 2: bytearray()}
    reads = []
    opened = []
    closed = []
    process_args = b"dewdrop\0probe.dew\0"
    contents = BAD_SOURCE if mode == "compile-error" else SOURCE

    def number(caller, position, value, width=4):
        caller["memory"].write(caller, value.to_bytes(width, "little"), position)

    def read_number(caller, position):
        return struct.unpack("<I", caller["memory"].read(caller, position, position + 4))[0]

    def args_sizes(caller, count, size):
        number(caller, count, 2)
        number(caller, size, len(process_args))
        return 0

    def args_get(caller, table, text):
        number(caller, table, text)
        number(caller, table + 4, text + 8)
        caller["memory"].write(caller, process_args, text)
        return 0

    def prestat(caller, fd, result):
        if fd == 3:
            number(caller, result, 0, 1)
            number(caller, result + 4, 1, 4)
            return 0
        return 8

    def path_open(caller, directory, lookup, path, count, flags, rights, inherit, fd_flags, result):
        assert (directory, lookup, flags, rights, inherit, fd_flags) == (3, 1, 0, 2097158, 0, 0)
        assert caller["memory"].read(caller, path, path + count) == b"probe.dew"
        fd = 4 + len(opened)
        opened.append(fd)
        number(caller, result, fd)
        return 0

    def stat(caller, fd, result):
        assert fd == 4
        caller["memory"].write(caller, b"\0" * 64, result)
        number(caller, result + 16, 4, 1)
        number(caller, result + 32, len(contents), 8)
        return 0

    def pread(caller, fd, vector, count, offset, received):
        assert fd in opened and count == 1
        reads.append((fd, offset))
        if len(reads) == 1:
            return 27
        size = read_number(caller, vector + 4)
        part = b"" if mode == "short-read" else contents[offset:offset + min(size, 3)]
        caller["memory"].write(caller, part, read_number(caller, vector))
        number(caller, received, len(part))
        return 0

    def close(_caller, fd):
        closed.append(fd)
        return 0

    def write(caller, fd, vector, count, sent):
        assert count == 1
        if mode == "output-failure" and fd == 1:
            return 28
        start = read_number(caller, vector)
        size = min(read_number(caller, vector + 4), 7)
        output[fd].extend(caller["memory"].read(caller, start, start + size))
        number(caller, sent, size)
        return 0

    def finish(_caller, status):
        raise CommandExit(status)

    def clock_time_get(caller, _clock_id, _precision, out):
        caller["memory"].write(caller, b"\0" * 8, out)
        return 0

    handlers = {"args_sizes_get": args_sizes, "args_get": args_get, "fd_prestat_get": prestat,
                "path_open": path_open, "fd_filestat_get": stat, "fd_pread": pread, "fd_close": close,
                "fd_write": write, "proc_exit": finish, "clock_time_get": clock_time_get}
    for binding in module.imports:
        if binding.module != "wasi_snapshot_preview1" or binding.name not in handlers:
            raise AssertionError(f"unexpected compiler import {binding.module}.{binding.name}")
        linker.define_func(binding.module, binding.name, binding.type, handlers[binding.name], access_caller=True)
    instance = linker.instantiate(store, module).exports(store)
    try:
        instance["_start"](store)
    except CommandExit as stop:
        status = stop.status
    else:
        raise AssertionError("WASI compiler did not exit")
    assert [offset for _, offset in reads[:2]] == [0, 0]
    if mode == "short-read":
        assert (status, output[1], output[2], closed) == (
            2, b"", b"dewdrop: could not read the input window\n", [],
        )
    elif mode == "output-failure":
        assert (status, output[1], output[2], closed) == (
            2, b"", b"dewdrop: could not write the artifact\n", [4],
        )
    elif mode == "compile-error":
        expected = (
            b"dewdrop: `nope` is not defined\n"
            b" --> probe.dew:2:13\n"
            b"  |\n"
            b"2 |     let x = nope\n"
            b"  |             ^^^^\n"
        )
        assert (status, output[1], output[2], opened, closed) == (
            1, b"", expected, [4, 5], [5, 4],
        ), (status, output[1], output[2], opened, closed)
        assert any(fd == 5 for fd, _ in reads)
    else:
        assert status == 0 and output[1].startswith(b"\0asm") and not output[2] and closed == [4]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--wasi", type=Path)
    args = parser.parse_args()
    if not args.native and not args.wasi:
        parser.error("at least one of --native or --wasi is required")
    strace_verified = False
    if args.native:
        if not os.path.exists("/dev/full"):
            parser.error("native output check requires /dev/full")
        strace_verified = verify_native(args.native.resolve())
    if args.wasi:
        import wasmtime

        config = wasmtime.Config()
        config.wasm_multi_memory = True
        engine = wasmtime.Engine(config)
        module = wasmtime.Module.from_file(engine, args.wasi)
        for mode in ("success", "output-failure", "short-read", "compile-error"):
            verify_wasi(engine, module, mode)
    if args.wasi:
        print("Compiler host verified for interrupted reads, partial transfers, short reads, diagnostics and output failure")
    elif strace_verified:
        print("Native compiler host verified for output failure, stdin checks, window LRU, pread64 bounds, synth invalidation, and ELF .strtab")
    else:
        print("Native compiler host verified for output failure, stdin checks, window LRU, and ELF .strtab (strace pread64/leak checks skipped)")


if __name__ == "__main__":
    main()
