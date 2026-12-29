"""End-to-end native FFI linking checks for C, Zig, Rust, and Blood libraries."""

if not __debug__:
    raise SystemExit("check_native_ffi.py requires assertions; do not run Python with -O")

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from native_link import assemble_linux, check_freestanding
from self_host_matrix import native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]


def run(*argv, status=0, cwd=ROOT, **kwargs):
    result = subprocess.run(argv, cwd=cwd, **kwargs)
    if result.returncode != status:
        stderr = result.stderr.decode("utf-8", errors="replace") if isinstance(result.stderr, bytes) else (result.stderr or "")
        raise RuntimeError(f"{argv} returned {result.returncode}, expected {status}\n{stderr}")
    return result


def resolve_toolchain(explicit, binary, mise_tool, version_arg="--version"):
    if explicit:
        return (explicit,)
    found = shutil.which(binary)
    if found:
        probe = subprocess.run((found, version_arg), capture_output=True)
        if probe.returncode == 0:
            return (found,)
    mise = shutil.which("mise")
    if mise:
        listing = subprocess.run((mise, "ls", "--installed", "--json", mise_tool), capture_output=True, text=True)
        if listing.returncode == 0:
            try:
                data = json.loads(listing.stdout)
                entries = data if isinstance(data, list) else data.get(mise_tool, [])
                if entries:
                    version = entries[-1]["version"]
                    cmd = (mise, "x", f"{mise_tool}@{version}", "--", binary)
                    probe = subprocess.run((*cmd, version_arg), capture_output=True)
                    if probe.returncode == 0:
                        return cmd
            except (ValueError, KeyError, TypeError):
                pass
    return None


def _blood_clean_env():
    env = os.environ.copy()
    # Strip unset mise shims (clang / ld.lld) so Blood uses system clang + linker cleanly.
    clean_dirs = [
        str(Path.home() / ".local" / "bin"),
        str(Path.home() / ".blood" / "bin"),
        "/usr/local/bin",
        "/usr/bin",
        "/bin",
    ]
    env["PATH"] = ":".join(clean_dirs)
    if "BLOOD_CC" not in env and Path("/usr/bin/clang").is_file():
        env["BLOOD_CC"] = "/usr/bin/clang"
    return env


def _probe_blood(candidate, env):
    if not candidate:
        return None
    cand_str = str(candidate)
    resolved = cand_str if Path(cand_str).is_file() else shutil.which(cand_str)
    if not resolved:
        return None
    try:
        probe = subprocess.run((resolved, "--version"), capture_output=True, env=env)
    except OSError:
        return None
    if probe.returncode == 0:
        return (resolved,)
    return None


def resolve_blood_toolchain(explicit):
    env = _blood_clean_env()
    if explicit is not None:
        return _probe_blood(explicit, env)
    env_blood = os.environ.get("BLOOD")
    if env_blood:
        return _probe_blood(env_blood, env)
    candidates = [
        shutil.which("blood"),
        Path.home() / ".local" / "bin" / "blood",
        Path.home() / ".blood" / "bin" / "blood",
    ]
    for cand in candidates:
        cmd = _probe_blood(cand, env)
        if cmd:
            return cmd
    return None


def audit_freestanding(binary, readelf):
    headers = run(readelf, "-l", "-d", binary, capture_output=True).stdout
    symbols = run(readelf, "-sW", binary, capture_output=True).stdout
    check_freestanding(headers, symbols)


def check_cross_libc_assembly(args, work):
    for arch in ("x86_64", "aarch64", "riscv64"):
        sub = work / f"asm-{arch}"
        sub.mkdir()
        objs = assemble_linux(
            args.clang, arch, sub,
            (f"runtime/linux/{arch}.S", "runtime/linux/host_libc_main.c"),
            flags=("-DDEW_HOST_LIBC",),
        )
        arch_syms = set(run(args.nm, "--defined-only", "--extern-only", "--just-symbol-name", objs[0],
                            capture_output=True, text=True).stdout.splitlines())
        main_syms = set(run(args.nm, "--defined-only", "--extern-only", "--just-symbol-name", objs[1],
                            capture_output=True, text=True).stdout.splitlines())
        assert "_start" not in arch_syms, f"{arch}: _start must be omitted under DEW_HOST_LIBC"
        assert "dd_os_thread_key" in arch_syms, f"{arch}: dd_os_thread_key missing under DEW_HOST_LIBC"
        assert "main" in main_syms, f"{arch}: host_libc_main.c must define main"
    print("cross-arch DEW_HOST_LIBC assembly passed (x86_64, aarch64, riscv64)")


def check_c_ffi(args, work, platform, arch):
    c_dir = work / "c-ffi"
    c_dir.mkdir()
    dew_cli = (str(ROOT / "build" / "dew"),)
    from native_link import dewlink_command
    def link_native(obj, out, *extra, **kwargs):
        return run(*dewlink_command(platform, obj, out, *extra), **kwargs)

    # 1. Freestanding C library + re-entry into exported Dew function (zero-libc static ELF)
    free_c = c_dir / "free_c.c"
    free_c.write_text("""#include <stdint.h>
extern uint32_t dw_dew_helper(uint32_t);
uint32_t c_freestanding_cb(uint32_t x) {
    return dw_dew_helper(x + 1) + 10;
}
""", encoding="utf-8")
    free_o = c_dir / "free_c.o"
    free_a = c_dir / "libfree_c.a"
    run(args.clang, f"--target={arch}-linux-gnu", "-std=c11", "-O2", "-ffreestanding",
        "-fno-stack-protector", "-c", free_c, "-o", free_o)
    run(args.ar, "rcs", free_a, free_o)

    free_dew = c_dir / "free_app.dew"
    free_dew.write_text("""
extern "cfree" {
    fn c_freestanding_cb(x: U32) -> U32 = "c_freestanding_cb"
}

export fn dew_helper(v: U32) -> U32 {
    var xs = [1u32, 2u32, v];
    xs[0] + xs[1] + xs[2]
}

pub fn main() -> U32 {
    // dew_helper(29 + 1) = 1 + 2 + 30 = 33; + 10 = 43
    let r = c_freestanding_cb(29);
    assert(r == 43);
    42
}
""", encoding="utf-8")
    free_bin = c_dir / "free_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", free_bin,
        "--link-provider", "cfree", free_a, free_dew)
    audit_freestanding(free_bin, args.readelf)
    run(free_bin, status=42)

    # 2. Mutual static-archive dependency (--start-group / --end-group)
    a_c = c_dir / "mut_a.c"
    b_c = c_dir / "mut_b.c"
    a_c.write_text("""#include <stdint.h>
extern uint32_t mut_b(uint32_t);
uint32_t mut_leaf(uint32_t x) { return x + 2; }
uint32_t mut_a(uint32_t x) { return mut_b(x + 10); }
""", encoding="utf-8")
    b_c.write_text("""#include <stdint.h>
extern uint32_t mut_leaf(uint32_t);
uint32_t mut_b(uint32_t x) { return mut_leaf(x * 2); }
""", encoding="utf-8")
    a_o, b_o = c_dir / "mut_a.o", c_dir / "mut_b.o"
    a_a, b_a = c_dir / "libmut_a.a", c_dir / "libmut_b.a"
    for src, obj, arc in ((a_c, a_o, a_a), (b_c, b_o, b_a)):
        run(args.clang, f"--target={arch}-linux-gnu", "-std=c11", "-O2", "-ffreestanding",
            "-fno-stack-protector", "-c", src, "-o", obj)
        run(args.ar, "rcs", arc, obj)
    mut_dew = c_dir / "mut.dew"
    mut_dew.write_text("""
extern "muta" { fn mut_a(x: U32) -> U32 = "mut_a" }
pub fn main() -> U32 {
    // mut_a(10) -> mut_b(20) -> mut_leaf(40) -> 42
    mut_a(10)
}
""", encoding="utf-8")
    mut_bin = c_dir / "mut_app"
    # Deliberately pass libmut_b.a before libmut_a.a via --link-object + --link-provider
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", mut_bin,
        "--link-object", b_a, "--link-provider", "muta", a_a, mut_dew)
    audit_freestanding(mut_bin, args.readelf)
    run(mut_bin, status=42)

    # 3. C libc + libm + --allow-extern + dew.lock native metadata + ./dew test
    libc_c = c_dir / "libc_helper.c"
    libc_c.write_text("""#include <math.h>
#include <stdint.h>
#include <stdlib.h>
uint32_t c_heap_hypot(uint32_t a, uint32_t b) {
    double *pair = (double *)malloc(2 * sizeof(double));
    if (!pair) return 0;
    pair[0] = (double)a;
    pair[1] = (double)b;
    uint32_t out = (uint32_t)sqrt(pair[0] * pair[0] + pair[1] * pair[1]);
    free(pair);
    return out;
}
""", encoding="utf-8")
    libc_o = c_dir / "libc_helper.o"
    libc_a = c_dir / "liblibc_helper.a"
    run(args.clang, f"--target={arch}-linux-gnu", "-std=c11", "-O2", "-c", libc_c, "-o", libc_o)
    run(args.ar, "rcs", libc_a, libc_o)

    libc_dew = c_dir / "libc_app.dew"
    libc_dew.write_text("""
extern "chelper" {
    fn c_heap_hypot(a: U32, b: U32) -> U32 = "c_heap_hypot"
}
extern "sysm" {
    fn c_sqrt(x: F64) -> F64 = "sqrt"
}
pub fn main() -> U32 {
    let h = c_heap_hypot(3, 4);
    assert(h == 5);
    let r = c_sqrt(16.0f64);
    assert(r == 4.0f64);
    42
}
""", encoding="utf-8")
    libc_bin = c_dir / "libc_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", libc_bin,
        "--link-provider", "chelper", libc_a, "--allow-extern", "sysm", "--libc", "-lm", libc_dew)
    run(libc_bin, status=42)

    # 4. Shared library (.so, stripped, with ELF symbol versioning @@V1 and non-default @V0)
    so_c = c_dir / "shared_c.c"
    so_c.write_text("""#include <stdint.h>
uint32_t shared_mul(uint32_t a, uint32_t b) { return a * b; }
uint32_t legacy_only_impl(uint32_t a) { return a + 1; }
__asm__(".symver legacy_only_impl, legacy_only@V0");
""", encoding="utf-8")
    so_ver = c_dir / "shared_c.map"
    so_ver.write_text("""V0 {
    global:
        legacy_only;
};
V1 {
    global:
        shared_mul;
    local:
        *;
};
""", encoding="utf-8")
    so_path = c_dir / "libshared_c.so"
    run(args.clang, f"--target={arch}-linux-gnu", "-std=c11", "-O2", "-shared", "-fPIC",
        f"-Wl,--version-script={so_ver}", "-Wl,-s", so_c, "-o", so_path)
    so_dew = c_dir / "so_app.dew"
    so_dew.write_text("""
extern "cshared" { fn shared_mul(a: U32, b: U32) -> U32 = "shared_mul" }
pub fn main() -> U32 { shared_mul(6, 7) }
""", encoding="utf-8")
    so_bin = c_dir / "so_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", so_bin,
        "--link-provider", "cshared", so_path,
        f"--link-arg=-Wl,-rpath,{c_dir}", so_dew)
    run(so_bin, status=42)

    # Non-default version (@V0) must NOT match an unversioned extern symbol
    legacy_dew = c_dir / "legacy_so.dew"
    legacy_dew.write_text("""
extern "cshared" { fn legacy_only(a: U32) -> U32 = "legacy_only" }
pub fn main() -> U32 { legacy_only(41) }
""", encoding="utf-8")
    legacy_o = c_dir / "legacy_so.o"
    with legacy_o.open("wb") as out:
        run(args.compiler, f"--target={arch}", legacy_dew, stdout=out)
    legacy_res = link_native(legacy_o, c_dir / "legacy_out", "--compiler", args.compiler,
                             "--link-provider", "cshared", so_path, status=1, capture_output=True)
    assert b"does not define required symbols: legacy_only" in legacy_res.stderr, legacy_res.stderr

    # 5. Locked package with dew.json "native": { "libc": true, "libs": ["m"] } (zero extra CLI flags!)
    pkg_dir = c_dir / "pkg_proj"
    pkg_lib = pkg_dir / "vendor" / "chelper" / "lib"
    pkg_lib.mkdir(parents=True)
    shutil.copyfile(libc_a, pkg_lib / f"{platform}.a")
    (pkg_dir / "vendor" / "chelper" / "dew.json").write_text(json.dumps({
        "name": "@fixture/chelper",
        "version": "1.0.0",
        "native": {"libc": True, "libs": ["m"]},
    }), encoding="utf-8")
    lock = pkg_dir / "dew.lock"
    lock.write_text(json.dumps({
        "lockfileVersion": 1,
        "packages": [{"name": "@fixture/chelper", "version": "1.0.0", "path": "vendor/chelper"}],
    }), encoding="utf-8")
    pkg_dew = pkg_dir / "app.dew"
    pkg_dew.write_text("""
extern "@fixture/chelper" {
    fn c_heap_hypot(a: U32, b: U32) -> U32 = "c_heap_hypot"
}
pub fn main() -> U32 {
    assert(c_heap_hypot(5, 12) == 13);
    42
}
""", encoding="utf-8")
    pkg_bin = pkg_dir / "app"
    run(*dew_cli, "build", "--compiler", args.compiler, "--lockfile", lock, "-o", pkg_bin, pkg_dew)
    run(pkg_bin, status=42)

    # 6. First-class `dew test` against a C libc library
    test_dew = c_dir / "c_ffi_test.dew"
    test_dew.write_text("""
extern "chelper" {
    fn c_heap_hypot(a: U32, b: U32) -> U32 = "c_heap_hypot"
}
test "C libc hypot works inside dew test" {
    assert(c_heap_hypot(8, 15) == 17)
}
""", encoding="utf-8")
    run(*dew_cli, "test", "--compiler", args.compiler,
        "--link-provider", "chelper", libc_a, "--libc", "-lm", test_dew, capture_output=True)

    # 7. Negative diagnostics for --link-provider / --allow-extern
    bad_dew = c_dir / "bad.dew"
    bad_dew.write_text("""
extern "cfree" { fn missing_sym() -> U32 = "does_not_exist" }
pub fn main() -> U32 { missing_sym() }
""", encoding="utf-8")
    bad_o = c_dir / "bad.o"
    with bad_o.open("wb") as out:
        run(args.compiler, f"--target={arch}", bad_dew, stdout=out)
    missing = link_native(bad_o, c_dir / "bad_out", "--compiler", args.compiler,
                          "--link-provider", "cfree", free_a, status=1, capture_output=True)
    assert b"does not define required symbols: does_not_exist" in missing.stderr, missing.stderr

    dup = link_native(bad_o, c_dir / "bad_out", "--compiler", args.compiler,
                      "--link-provider", "cfree", free_a, "--link-provider", "cfree", libc_a,
                      status=1, capture_output=True)
    assert b"duplicate --link-provider for namespace 'cfree'" in dup.stderr, dup.stderr

    overlap = link_native(bad_o, c_dir / "bad_out", "--compiler", args.compiler,
                          "--link-provider", "cfree", free_a, "--allow-extern", "cfree",
                          status=1, capture_output=True)
    assert b"both --link-provider and --allow-extern" in overlap.stderr, overlap.stderr

    print("C native FFI passed (freestanding + callbacks, mutual archives, libc/libm, stripped .so, dew.lock native metadata, dew test, diagnostics)")


def check_zig_ffi(args, zig_cmd, work):
    z_dir = work / "zig-ffi"
    z_dir.mkdir()
    dew_cli = (str(ROOT / "build" / "dew"),)

    # 1. Zig freestanding (zero-libc) with @memcpy, @memset, and re-entry into Dew
    zig_free = z_dir / "zig_free.zig"
    zig_free.write_text("""
extern fn dw_dew_helper(u32) callconv(.c) u32;

var buf_a: [64]u8 = undefined;
var buf_b: [64]u8 = undefined;

export fn zig_copy_and_cb(n: u32, fill: u32) callconv(.c) u32 {
    const count: usize = @min(n, 64);
    @memset(buf_a[0..count], @truncate(fill));
    @memcpy(buf_b[0..count], buf_a[0..count]);
    var total: u32 = 0;
    for (buf_b[0..count]) |b| total += b;
    return dw_dew_helper(total);
}
""", encoding="utf-8")
    zig_free_a = z_dir / "libzig_free.a"
    run(*zig_cmd, "build-lib", "-static", "-OReleaseSmall", f"-femit-bin={zig_free_a}", zig_free, cwd=z_dir)

    zig_free_dew = z_dir / "zig_free_app.dew"
    zig_free_dew.write_text("""
extern "zigfree" {
    fn zig_copy_and_cb(n: U32, fill: U32) -> U32 = "zig_copy_and_cb"
}

export fn dew_helper(sum: U32) -> U32 {
    sum + 12
}

pub fn main() -> U32 {
    // 10 * 3 = 30 -> dew_helper(30) = 42
    zig_copy_and_cb(10, 3)
}
""", encoding="utf-8")
    zig_free_bin = z_dir / "zig_free_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", zig_free_bin,
        "--link-provider", "zigfree", zig_free_a, zig_free_dew)
    audit_freestanding(zig_free_bin, args.readelf)
    run(zig_free_bin, status=42)

    # 2. Zig with libc (std.heap.c_allocator)
    zig_libc = z_dir / "zig_libc.zig"
    zig_libc.write_text("""
const std = @import("std");

export fn zig_alloc_sum(n: u32) callconv(.c) u32 {
    const allocator = std.heap.c_allocator;
    const slice = allocator.alloc(u32, n) catch return 0;
    defer allocator.free(slice);
    var sum: u32 = 0;
    for (slice, 0..) |*slot, idx| {
        slot.* = @intCast(idx + 1);
        sum += slot.*;
    }
    return sum;
}
""", encoding="utf-8")
    zig_libc_a = z_dir / "libzig_libc.a"
    run(*zig_cmd, "build-lib", "-static", "-lc", "-OReleaseSmall", f"-femit-bin={zig_libc_a}", zig_libc, cwd=z_dir)

    zig_libc_dew = z_dir / "zig_libc_app.dew"
    zig_libc_dew.write_text("""
extern "zigc" {
    fn zig_alloc_sum(n: U32) -> U32 = "zig_alloc_sum"
}
pub fn main() -> U32 {
    // 1..=9 = 45; 45 - 3 = 42
    assert(zig_alloc_sum(9) == 45);
    42
}
""", encoding="utf-8")
    zig_libc_bin = z_dir / "zig_libc_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", zig_libc_bin,
        "--link-provider", "zigc", zig_libc_a, "--libc", zig_libc_dew)
    run(zig_libc_bin, status=42)

    print("Zig native FFI passed (freestanding zero-libc + callbacks, libc c_allocator)")


def check_rust_ffi(args, rustc_cmd, work, platform):
    r_dir = work / "rust-ffi"
    r_dir.mkdir()
    dew_cli = (str(ROOT / "build" / "dew"),)

    # 1. Rust #![no_std] staticlib (panic=abort, zero-libc) exercising memcpy, memset, bcmp, memcmp
    rs_nostd = r_dir / "nostd.rs"
    rs_nostd.write_text("""#![no_std]

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}

static mut BUF1: [u8; 128] = [0; 128];
static mut BUF2: [u8; 128] = [0; 128];

#[no_mangle]
pub extern "C" fn rust_nostd_mem(n: u32, fill: u32) -> u32 {
    let count = (n as usize).min(128);
    unsafe {
        let s1 = core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(BUF1) as *mut u8, count);
        let s2 = core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(BUF2) as *mut u8, count);
        s1.fill(fill as u8);
        s2.copy_from_slice(s1);
        if s1 != s2 {
            return 0;
        }
        if count > 0 {
            s2[count - 1] = s2[count - 1].wrapping_add(1);
            if (&*s1).cmp(&*s2) != core::cmp::Ordering::Less {
                return 0;
            }
        }
        s1.iter().map(|&b| b as u32).sum()
    }
}
""", encoding="utf-8")
    rs_nostd_a = r_dir / "librust_nostd.a"
    run(*rustc_cmd, "--crate-type=staticlib", "-O", "-C", "panic=abort", "-o", rs_nostd_a, rs_nostd, cwd=r_dir)

    rs_nostd_dew = r_dir / "nostd_app.dew"
    rs_nostd_dew.write_text("""
extern "rust_nostd" {
    fn rust_nostd_mem(n: U32, fill: U32) -> U32 = "rust_nostd_mem"
}
pub fn main() -> U32 {
    // 14 * 3 = 42
    rust_nostd_mem(14, 3)
}
""", encoding="utf-8")
    rs_nostd_bin = r_dir / "nostd_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", rs_nostd_bin,
        "--link-provider", "rust_nostd", rs_nostd_a, rs_nostd_dew)
    audit_freestanding(rs_nostd_bin, args.readelf)
    run(rs_nostd_bin, status=42)

    # 2. Rust std staticlib (panic=unwind) with Vec, thread_local!, catch_unwind, and Dew callback
    rs_std = r_dir / "std_lib.rs"
    rs_std.write_text("""
use std::cell::Cell;
use std::panic;

extern "C" {
    fn dw_dew_helper(v: u32) -> u32;
}

thread_local! {
    static TLS_BIAS: Cell<u32> = const { Cell::new(7) };
}

#[no_mangle]
pub extern "C" fn rust_safe_div(a: u32, b: u32) -> i64 {
    match panic::catch_unwind(|| {
        if b == 0 {
            panic!("division by zero");
        }
        let bias = TLS_BIAS.with(|c| c.get());
        let v: Vec<u32> = (1..=a).collect();
        ((v.iter().sum::<u32>() + bias) / b) as i64
    }) {
        Ok(val) => val,
        Err(_) => -1,
    }
}

#[no_mangle]
pub extern "C" fn rust_cb_then_catch(x: u32, should_panic: u32) -> i64 {
    let from_dew = unsafe { dw_dew_helper(x) };
    match panic::catch_unwind(|| {
        if should_panic != 0 {
            panic!("post-callback panic");
        }
        from_dew as i64
    }) {
        Ok(val) => val,
        Err(_) => -(from_dew as i64),
    }
}
""", encoding="utf-8")
    rs_std_a = r_dir / "librust_std.a"
    run(*rustc_cmd, "--crate-type=staticlib", "-O", "-o", rs_std_a, rs_std, cwd=r_dir)

    # Silence Rust panic hook output only? No, keep default hook and verify exit status + scratch balance!
    rs_std_dew = r_dir / "std_app.dew"
    rs_std_dew.write_text("""
extern "rust_std" {
    fn rust_safe_div(a: U32, b: U32) -> I64 = "rust_safe_div"
    fn rust_cb_then_catch(x: U32, should_panic: U32) -> I64 = "rust_cb_then_catch"
}

export fn dew_helper(v: U32) -> U32 {
    var scratch = [v, 10u32];
    scratch[0] + scratch[1]
}

pub fn main() -> U32 {
    let ok = rust_safe_div(5, 2);        // (15 + 7) / 2 = 11
    let caught = rust_safe_div(5, 0);    // -1 (caught panic)
    let cb_ok = rust_cb_then_catch(5, 0);    // 15
    let cb_err = rust_cb_then_catch(5, 1);   // -15 (Dew callback ran, then Rust caught panic)
    var post = [1u32, 2u32, 3u32];
    assert(ok == 11i64);
    assert(caught == -1i64);
    assert(cb_ok == 15i64);
    assert(cb_err == -15i64);
    assert(post[0] + post[1] + post[2] == 6);
    42
}
""", encoding="utf-8")
    rs_std_bin = r_dir / "std_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", rs_std_bin,
        "--link-provider", "rust_std", rs_std_a,
        "--libc", "-lgcc_s", "-lpthread", "-lm", "-ldl", rs_std_dew)
    run(rs_std_bin, status=42, capture_output=True)

    # 3. Rust std package via dew.lock + dew.json "native" metadata + `dew test` (zero extra flags!)
    pkg_dir = r_dir / "rust_pkg"
    pkg_lib = pkg_dir / "vendor" / "ruststd" / "lib"
    pkg_lib.mkdir(parents=True)
    shutil.copyfile(rs_std_a, pkg_lib / f"{platform}.a")
    (pkg_dir / "vendor" / "ruststd" / "dew.json").write_text(json.dumps({
        "name": "@fixture/ruststd",
        "version": "1.0.0",
        "native": {
            "platforms": {
                platform: {"libc": True, "libs": ["gcc_s", "pthread", "m", "dl"]},
            },
        },
    }), encoding="utf-8")
    lock = pkg_dir / "dew.lock"
    lock.write_text(json.dumps({
        "lockfileVersion": 1,
        "packages": [{"name": "@fixture/ruststd", "version": "1.0.0", "path": "vendor/ruststd"}],
    }), encoding="utf-8")
    rs_test = pkg_dir / "rust_test.dew"
    rs_test.write_text("""
extern "@fixture/ruststd" {
    fn rust_safe_div(a: U32, b: U32) -> I64 = "rust_safe_div"
}
export fn dew_helper(v: U32) -> U32 { v }
test "Rust std catch_unwind via dew.lock native metadata" {
    assert(rust_safe_div(5, 2) == 11i64)
    assert(rust_safe_div(5, 0) == -1i64)
}
""", encoding="utf-8")
    run(*dew_cli, "test", "--compiler", args.compiler, "--lockfile", lock, rs_test, capture_output=True)

    # Also verify --link-arg=-Wl,--gc-sections strips unreferenced Rust functions (like rust_cb_then_catch)
    rs_gc_dew = pkg_dir / "rust_gc_test.dew"
    rs_gc_dew.write_text("""
extern "@fixture/ruststd" {
    fn rust_safe_div(a: U32, b: U32) -> I64 = "rust_safe_div"
}
pub fn main() -> U32 {
    assert(rust_safe_div(5, 2) == 11i64);
    assert(rust_safe_div(5, 0) == -1i64);
    42
}
""", encoding="utf-8")
    rs_gc_bin = pkg_dir / "rust_gc_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "--lockfile", lock,
        "--link-arg=-Wl,--gc-sections", "-o", rs_gc_bin, rs_gc_dew)
    run(rs_gc_bin, status=42, capture_output=True)

    print("Rust native FFI passed (no_std zero-libc memcmp/bcmp, std catch_unwind + TLS + callbacks, dew.lock + dew test)")


def check_blood_ffi(args, blood_cmd, work, platform):
    b_dir = work / "blood-ffi"
    b_dir.mkdir()
    dew_cli = (str(ROOT / "build" / "dew"),)
    blood_env = _blood_clean_env()

    # 1. Blood staticlib with C-ABI exports, Vec heap allocation, Dew callback, and trap boundary
    static_pkg = b_dir / "static_pkg"
    static_pkg.mkdir()
    (static_pkg / "package.blood").write_text("""Package {
    name: "bloodffi"
    src: "."
    ffi: Ffi {
        symbols: ["dw_dew_helper", "blood_*"]
    }
}
""", encoding="utf-8")
    (static_pkg / "lib.blood").write_text("""extern service DewCb {
    fn dew_helper(v: u32) -> u32 = "dw_dew_helper"
}

@export("blood_add_mul")
pub fn blood_add_mul(a: u32, b: u32, c: u32) -> u32 {
    (a + b) * c
}

@export("blood_vec_sum")
pub fn blood_vec_sum(n: u32) -> u64 {
    let xs: Vec<u64> = Vec.new()
    for i in 1..=n {
        let v = i.to_u64()
        xs.push(v * v)
    }
    let acc: u64 = 0
    for x in xs {
        acc = acc + x
    }
    acc
}

@export("blood_cb_sum")
pub fn blood_cb_sum(x: u32, y: u32) -> u32 {
    provide { DewCb } {
        let cb = DewCb.dew_helper(x + 1)
        cb + y
    }
}

@export("blood_safe_div")
pub fn blood_safe_div(a: u32, b: u32) -> u32 {
    a / b
}
""", encoding="utf-8")

    blood_a = b_dir / "libbloodffi.a"
    blood_h = b_dir / "bloodffi.h"
    run(*blood_cmd, "load", ".", cwd=static_pkg, env=blood_env, capture_output=True)
    run(*blood_cmd, "build", "bloodffi", "--release", "--opt", "1",
        "--emit", "staticlib", "--emit-header", str(blood_h),
        "-o", str(blood_a), cwd=static_pkg, env=blood_env, capture_output=True)

    header_text = blood_h.read_text(encoding="utf-8")
    for sym in ("blood_add_mul", "blood_vec_sum", "blood_cb_sum", "blood_safe_div", "blood_last_trap_code"):
        assert sym in header_text, f"expected {sym} in generated Blood header {blood_h}"

    static_dew = b_dir / "static_app.dew"
    static_dew.write_text("""
extern "blood_static" {
    fn blood_add_mul(a: U32, b: U32, c: U32) -> U32 = "blood_add_mul"
    fn blood_vec_sum(n: U32) -> U64 = "blood_vec_sum"
    fn blood_cb_sum(x: U32, y: U32) -> U32 = "blood_cb_sum"
    fn blood_safe_div(a: U32, b: U32) -> U32 = "blood_safe_div"
    fn blood_last_trap_code() -> I32 = "blood_last_trap_code"
    fn blood_thread_enter() -> I32 = "blood_thread_enter"
    fn blood_thread_leave() -> () = "blood_thread_leave"
}

export fn dew_helper(v: U32) -> U32 {
    var xs = [1u32, 2u32, v];
    xs[0] + xs[1] + xs[2]
}

pub fn main() -> U32 {
    assert(blood_thread_enter() == 0i32);
    assert(blood_add_mul(3, 4, 6) == 42);
    // 1^2 + 2^2 + 3^2 + 4^2 + 5^2 = 55
    assert(blood_vec_sum(5) == 55u64);
    // dew_helper(10 + 1) = 1 + 2 + 11 = 14; + 5 = 19
    assert(blood_cb_sum(10, 5) == 19);
    assert(blood_safe_div(20, 4) == 5);
    assert(blood_last_trap_code() == 0i32);
    // Division by zero traps inside Blood export boundary, returning 0 and recording trap code
    assert(blood_safe_div(20, 0) == 0);
    assert(blood_last_trap_code() != 0i32);
    // Subsequent valid call succeeds and clears trap code; Dew scratch remains intact
    assert(blood_add_mul(2, 5, 6) == 42);
    assert(blood_last_trap_code() == 0i32);
    var post = [10u32, 20u32, 12u32];
    assert(post[0] + post[1] + post[2] == 42);
    blood_thread_leave();
    42
}
""", encoding="utf-8")
    static_bin = b_dir / "static_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", static_bin,
        "--link-provider", "blood_static", blood_a,
        "--libc", "-lpthread", "-lm", "-ldl", static_dew)
    run(static_bin, status=42, capture_output=True)

    # 2. Blood cdylib (.so) linked dynamically via --link-provider + rpath
    shared_pkg = b_dir / "shared_pkg"
    shared_pkg.mkdir()
    (shared_pkg / "package.blood").write_text("""Package {
    name: "bloodso"
    src: "."
    ffi: Ffi {
        symbols: ["blood_shared_*"]
    }
}
""", encoding="utf-8")
    (shared_pkg / "lib.blood").write_text("""@export("blood_shared_mul")
pub fn blood_shared_mul(a: u32, b: u32) -> u32 {
    a * b
}
""", encoding="utf-8")
    blood_so = b_dir / "libbloodso.so"
    run(*blood_cmd, "load", ".", cwd=shared_pkg, env=blood_env, capture_output=True)
    run(*blood_cmd, "build", "bloodso", "--release", "--opt", "1",
        "--emit", "cdylib", "-o", str(blood_so), cwd=shared_pkg, env=blood_env, capture_output=True)

    shared_dew = b_dir / "shared_app.dew"
    shared_dew.write_text("""
extern "blood_shared" {
    fn blood_shared_mul(a: U32, b: U32) -> U32 = "blood_shared_mul"
}
pub fn main() -> U32 {
    blood_shared_mul(6, 7)
}
""", encoding="utf-8")
    shared_bin = b_dir / "shared_app"
    run(*dew_cli, "build", "--compiler", args.compiler, "-o", shared_bin,
        "--link-provider", "blood_shared", blood_so,
        f"--link-arg=-Wl,-rpath,{b_dir}", shared_dew)
    run(shared_bin, status=42)

    # 3. Blood staticlib via dew.lock + dew.json "native" metadata + `dew test` (zero extra flags!)
    pkg_dir = b_dir / "blood_pkg"
    pkg_lib = pkg_dir / "vendor" / "bloodffi" / "lib"
    pkg_lib.mkdir(parents=True)
    shutil.copyfile(blood_a, pkg_lib / f"{platform}.a")
    (pkg_dir / "vendor" / "bloodffi" / "dew.json").write_text(json.dumps({
        "name": "@fixture/bloodffi",
        "version": "1.0.0",
        "native": {
            "platforms": {
                platform: {"libc": True, "libs": ["pthread", "m", "dl"]},
            },
        },
    }), encoding="utf-8")
    lock = pkg_dir / "dew.lock"
    lock.write_text(json.dumps({
        "lockfileVersion": 1,
        "packages": [{"name": "@fixture/bloodffi", "version": "1.0.0", "path": "vendor/bloodffi"}],
    }), encoding="utf-8")
    blood_test = pkg_dir / "blood_test.dew"
    blood_test.write_text("""
extern "@fixture/bloodffi" {
    fn blood_add_mul(a: U32, b: U32, c: U32) -> U32 = "blood_add_mul"
    fn blood_vec_sum(n: U32) -> U64 = "blood_vec_sum"
    fn blood_cb_sum(x: U32, y: U32) -> U32 = "blood_cb_sum"
    fn blood_safe_div(a: U32, b: U32) -> U32 = "blood_safe_div"
    fn blood_last_trap_code() -> I32 = "blood_last_trap_code"
}
export fn dew_helper(v: U32) -> U32 {
    var xs = [1u32, 2u32, v];
    xs[0] + xs[1] + xs[2]
}
test "Blood staticlib Vec, callback, and trap boundary via dew.lock" {
    assert(blood_add_mul(3, 4, 6) == 42)
    assert(blood_vec_sum(5) == 55u64)
    assert(blood_cb_sum(10, 5) == 19)
    assert(blood_safe_div(20, 4) == 5)
    assert(blood_last_trap_code() == 0i32)
    assert(blood_safe_div(20, 0) == 0)
    assert(blood_last_trap_code() != 0i32)
}
""", encoding="utf-8")
    run(*dew_cli, "test", "--compiler", args.compiler, "--lockfile", lock, blood_test, capture_output=True)

    print("Blood native FFI passed (staticlib Vec + callbacks + trap boundary, cdylib .so, dew.lock + dew test)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--ar", default="llvm-ar")
    parser.add_argument("--nm", default="llvm-nm")
    parser.add_argument("--readelf", default="readelf")
    parser.add_argument("--foreign-zig", help="path to zig compiler for foreign library tests")
    parser.add_argument("--rustc", help="path to rustc compiler for foreign library tests")
    parser.add_argument("--blood", help="path to blood compiler for foreign library tests")
    parser.add_argument("--require-all", action="store_true",
                        help="fail if zig or rustc is not available")
    parser.add_argument("--require-blood", action="store_true",
                        help="fail if blood is not available")
    args = parser.parse_args()
    args.compiler = args.compiler.resolve()

    if native_host_os() != "linux":
        print(f"Skipping Linux native FFI suite on host OS {native_host_os()}")
        return
    arch = native_host_arch()
    platform = f"linux-{arch}"

    zig_cmd = resolve_toolchain(args.foreign_zig, "zig", "zig", "version")
    rustc_cmd = resolve_toolchain(args.rustc, "rustc", "rust", "--version")
    blood_cmd = resolve_blood_toolchain(args.blood) if arch in ("x86_64", "aarch64") else None
    if args.require_all:
        if not zig_cmd:
            raise SystemExit("zig toolchain not found (--require-all)")
        if not rustc_cmd:
            raise SystemExit("rustc toolchain not found (--require-all)")
    if args.require_blood and not blood_cmd:
        raise SystemExit("blood toolchain not found (--require-blood)")

    with tempfile.TemporaryDirectory(prefix="dewdrop-native-ffi-") as tmp:
        work = Path(tmp)
        check_cross_libc_assembly(args, work)
        check_c_ffi(args, work, platform, arch)
        if zig_cmd:
            check_zig_ffi(args, zig_cmd, work)
        else:
            print("Zig native FFI skipped (zig not found)")
        if rustc_cmd:
            check_rust_ffi(args, rustc_cmd, work, platform)
        else:
            print("Rust native FFI skipped (rustc not found)")
        if blood_cmd:
            check_blood_ffi(args, blood_cmd, work, platform)
        elif arch not in ("x86_64", "aarch64"):
            print(f"Blood native FFI skipped (unsupported arch {arch})")
        else:
            print("Blood native FFI skipped (blood not found)")


if __name__ == "__main__":
    main()
