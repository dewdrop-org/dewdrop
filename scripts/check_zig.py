#!/usr/bin/env python3
"""Verify the zero-AST direct-to-SSA Zig frontend (`fixtures/zig/`) across 4 targets."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, *, cwd=ROOT, env=None, timeout=45):
    res = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"command failed (exit {res.returncode}): {' '.join(map(str, cmd))}\n"
            f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )
    return res


def extract_text_bytes(obj_path: Path) -> bytes:
    objcopy = shutil.which("llvm-objcopy") or shutil.which("objcopy")
    if not objcopy:
        raise RuntimeError("llvm-objcopy or objcopy is required for .text byte-identity check")
    out_bin = obj_path.with_suffix(".text.bin")
    run([objcopy, "-O", "binary", "--only-section=.text", str(obj_path), str(out_bin)])
    return out_bin.read_bytes()


def verify_zig_fixture(compiler: str, dewlink: str, name: str, inputs: list[str], tmp: Path):
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)

    # 1. Native x86_64 release + --verify-ir + execute
    obj_rel = tmp / f"{name}.o"
    exe = tmp / f"{name}"
    with open(obj_rel, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} x86_64 compile failed: {res.stderr.decode(errors='replace')}")
    run(
        [dewlink, "--target", "x86_64", "--os", "linux", "--compiler", compiler, str(obj_rel), "-o", str(exe)],
        env=env,
    )
    run([str(exe)], timeout=15)

    # 2. --opt=release --debug-info=full .text byte-identity
    obj_dbg = tmp / f"{name}_dbg.o"
    with open(obj_dbg, "wb") as f:
        res = subprocess.run(
            [
                compiler,
                "--opt=release",
                "--debug-info=full",
                "--verify-ir",
                "--target",
                "x86_64",
                "--os",
                "linux",
                *inputs,
            ],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} debug-info=full compile failed: {res.stderr.decode(errors='replace')}")
    rel_bytes = extract_text_bytes(obj_rel)
    dbg_bytes = extract_text_bytes(obj_dbg)
    if rel_bytes != dbg_bytes:
        raise RuntimeError(f"{name}: .text mismatch between --opt=release and --opt=release --debug-info=full")

    # 3. wasm32-wasi + --verify-ir + execute with wasmtime
    wasm_raw = tmp / f"{name}.wasm"
    wasm_linked = tmp / f"{name}_linked.wasm"
    with open(wasm_raw, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "wasm32-wasi", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} wasm32-wasi compile failed: {res.stderr.decode(errors='replace')}")
    run([dewlink, "--target", "wasm32-wasi", "--compiler", compiler, str(wasm_raw), "-o", str(wasm_linked)], env=env)
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi execution")
    run([wasmtime, "-O", "memory-reservation=67108864", "-O", "memory-guard-size=0", str(wasm_linked)], timeout=15)

    # 4. Cross-ISA --verify-ir compile for aarch64 and riscv64
    for arch in ("aarch64", "riscv64"):
        obj_cross = tmp / f"{name}_{arch}.o"
        with open(obj_cross, "wb") as f:
            res = subprocess.run(
                [compiler, "--verify-ir", "--opt=release", "--target", arch, "--os", "linux", *inputs],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.PIPE,
                timeout=45,
            )
        if res.returncode != 0:
            raise RuntimeError(f"{name} {arch} compile failed: {res.stderr.decode(errors='replace')}")

    print(
        f"  [ok] {name}: x86_64 (run + debug .text eq, {len(rel_bytes)} B) "
        f"+ wasm32-wasi (run) + aarch64 + riscv64"
    )


NEGATIVE_ZIG_CASES = [
    # 1. Non-bool in boolean positions
    ("if_int", "pub fn main() void { var x: i32 = 7; if (x) {} }"),
    ("if_lit", "pub fn main() void { if (7) {} }"),
    ("if_float", "pub fn main() void { var f: f64 = 1.5; if (f) {} }"),
    ("while_int", "pub fn main() void { var x: i32 = 7; while (x) { break; } }"),
    ("not_int", "pub fn main() void { var x: i32 = 7; _ = !x; }"),
    ("and_int_lhs", "pub fn main() void { var x: i32 = 7; _ = x and true; }"),
    ("and_int_rhs", "pub fn main() void { var x: i32 = 7; var b: bool = true; _ = b and x; }"),
    ("or_int_lhs", "pub fn main() void { var x: i32 = 7; _ = x or false; }"),
    ("or_int_rhs", "pub fn main() void { var x: i32 = 7; var b: bool = false; _ = b or x; }"),
    # 2. Const immutability & *const enforcement
    ("assign_const_scalar", "pub fn main() void { const x: i32 = 1; x = 2; }"),
    ("assign_const_struct", "const S = struct { x: i32 }; pub fn main() void { const s: S = .{ .x = 1 }; s.x = 2; }"),
    ("assign_const_arr", "pub fn main() void { const a: [2]i32 = .{ 1, 2 }; a[0] = 3; }"),
    ("assign_const_ptr_deref", "pub fn main() void { const x: i32 = 1; const p: *const i32 = &x; p.* = 2; }"),
    ("const_ptr_to_mut_ptr", "pub fn main() void { const x: i32 = 1; const p: *i32 = &x; _ = p; }"),
    ("ptrcast_drops_const", "pub fn main() void { const x: i32 = 1; const p: *const i32 = &x; const q: *i32 = @ptrCast(p); _ = q; }"),
    ("assign_rvalue", "pub fn main() void { 7 = 8; }"),
    ("assign_param", "fn f(x: i32) void { x = 2; } pub fn main() void { f(1); }"),
    # 3. Variable init / assign / return type mismatches
    ("var_bool_int", "pub fn main() void { var x: i32 = 7; const b: bool = x; _ = b; }"),
    ("var_int_bool", "pub fn main() void { var b: bool = true; const x: i32 = b; _ = x; }"),
    ("var_narrow_u64_u32", "pub fn main() void { var a: u64 = 1; const b: u32 = a; _ = b; }"),
    ("var_sign_flip", "pub fn main() void { var a: i32 = 1; const b: u32 = a; _ = b; }"),
    ("var_float_to_int", "pub fn main() void { var f: f64 = 1.5; const x: i64 = f; _ = x; }"),
    ("var_int_to_float_lossy", "pub fn main() void { var x: i64 = 1; const f: f64 = x; _ = f; }"),
    ("var_u25_to_f32_lossy", "pub fn main() void { var x: u25 = 1; const f: f32 = x; _ = f; }"),
    ("assign_mismatch", "pub fn main() void { var x: i32 = 1; var b: bool = true; x = b; }"),
    ("assign_narrow", "pub fn main() void { var x: u32 = 1; var y: u64 = 2; x = y; }"),
    ("return_mismatch", "fn f() i32 { var b: bool = true; return b; } pub fn main() void { _ = f(); }"),
    ("return_narrow", "fn f() u32 { var x: u64 = 1; return x; } pub fn main() void { _ = f(); }"),
    # 4. Call arity & arg type mismatches
    ("call_too_few", "fn f(a: i32, b: i32) i32 { return a + b; } pub fn main() void { _ = f(1); }"),
    ("call_too_many", "fn f(a: i32) i32 { return a; } pub fn main() void { _ = f(1, 2); }"),
    ("call_arg_bool_int", "fn f(a: i32) i32 { return a; } pub fn main() void { var b: bool = true; _ = f(b); }"),
    ("call_arg_narrow", "fn f(a: u32) u32 { return a; } pub fn main() void { var x: u64 = 1; _ = f(x); }"),
    ("call_const_to_mut_ptr", "fn f(p: *i32) void { p.* = 1; } pub fn main() void { const x: i32 = 0; f(&x); }"),
    # 5. @bitCast, @as, binary ops, optional void
    ("bitcast_size_mismatch", "pub fn main() void { var x: u64 = 1; const y: u32 = @bitCast(x); _ = y; }"),
    ("bitcast_size_mismatch_small", "pub fn main() void { var x: u8 = 1; const y: u16 = @bitCast(x); _ = y; }"),
    ("as_bool_int", "pub fn main() void { var x: i32 = 7; const b = @as(bool, x); _ = b; }"),
    ("as_narrow", "pub fn main() void { var x: u64 = 1; const y = @as(u32, x); _ = y; }"),
    ("as_float_to_int", "pub fn main() void { var f: f64 = 1.5; const x = @as(i64, f); _ = x; }"),
    ("bool_add", "pub fn main() void { var a: bool = true; var b: bool = false; _ = a + b; }"),
    ("ptr_add", "pub fn main() void { var x: i32 = 1; const p: *i32 = &x; _ = p + p; }"),
    ("mixed_sign_add", "pub fn main() void { var a: i32 = 1; var b: u32 = 2; _ = a + b; }"),
    ("opt_eq_void", "pub fn main() void { var o: ?i32 = 5; _ = (o == {}); }"),
    # Wave 2E negative regressions
    ("ptrcast_non_ptr", "pub fn main() void { var x: u64 = 1; const p: *u8 = @ptrCast(x); _ = p; }"),
    ("constcast_non_ptr", "pub fn main() void { var x: u64 = 1; const p: *u8 = @constCast(x); _ = p; }"),
    # Wave 2D negative regressions (layouts, enums, packed, comptime)
    ("inline_enum_dup", "const S = struct { e: enum(u8) { a = 1, b = 1 } }; pub fn main() void { _ = @sizeOf(S); }"),
    ("inline_enum_overflow", "const S = struct { e: enum(u8) { a = 300 } }; pub fn main() void { _ = @sizeOf(S); }"),
    ("inline_packed_overflow", "const S = struct { p: packed struct(u8) { a: u4, b: u8 } }; pub fn main() void { _ = @sizeOf(S); }"),
    ("inline_struct_unknown_ty", "const S = struct { t: struct { x: NoSuchType } }; pub fn main() void { _ = @sizeOf(S); }"),
    ("reified_enum_overflow", 'const E = @Enum(u8, .exhaustive, &.{ "a" }, &.{ 300 }); pub fn main() void { _ = @sizeOf(E); }'),
    ("reified_enum_dup", 'const E = @Enum(u8, .exhaustive, &.{ "a", "b" }, &.{ 7, 7 }); pub fn main() void { _ = @sizeOf(E); }'),
    ("global_as_u8_300", "const g = @as(u8, 300); pub fn main() void { if (g == 0) unreachable; }"),
    ("static_call_add8_overflow", "fn add8(a: u8, b: u8) u8 { return a + b; } const g = add8(200, 100); pub fn main() void { if (g == 0) unreachable; }"),
    ("comptime_div_zero", "const x = 10 / 0; pub fn main() void { if (x == 0) unreachable; }"),
    ("comptime_mod_zero", "const x = 10 % 0; pub fn main() void { if (x == 0) unreachable; }"),
    # Round-2 Wave R2-E & R2-F negative regressions
    ("r2_06_enum_wrap128", "const E = enum(u8) { a = 0x1_0000_0000_0000_0000_0000_0000_0000_0000 }; pub fn main() void { _ = @sizeOf(E); }"),
    ("r2_07_decl_u32_i32", "const T = @TypeOf(@as(u32, 1), @as(i32, -1)); pub fn main() void { _ = @sizeOf(T); }"),
    ("r2_07_decl_f32_i32", "var f: f32 = 1.0; var i: i32 = 1; const T = @TypeOf(f, i); pub fn main() void { _ = @sizeOf(T); }"),
    ("r2_09_enum_overflow", "const E = enum(u8) { a = 256 }; pub fn main() void { _ = @sizeOf(E); }"),
    ("r2_09_enum_neg_unsigned", "const E = enum(u8) { a = -1 }; pub fn main() void { _ = @sizeOf(E); }"),
    ("r2_09_enum_autoinc_overflow", "const E = enum(u8) { a = 255, b }; pub fn main() void { _ = @sizeOf(E); }"),
    ("r2_09_enum_dup_tag", "const E = enum(u8) { a = 1, b = 1 }; pub fn main() void { _ = @sizeOf(E); }"),
    ("r2_09_enum_dup_name", "const E = enum(u8) { a = 1, a = 2 }; pub fn main() void { _ = @sizeOf(E); }"),
    ("r2_10_packed_underfill", "const P = packed struct(u32) { a: u8, b: u8 }; pub fn main() void { _ = @sizeOf(P); }"),
    ("r2_10_packed_overfill", "const P = packed struct(u8) { a: u8, b: u8 }; pub fn main() void { _ = @sizeOf(P); }"),
    ("r2_11_self_cycle", "const A = struct { a: A }; pub fn main() void { _ = @sizeOf(A); }"),
    ("r2_11_mutual_cycle", "const A = struct { b: B }; const B = struct { a: A }; pub fn main() void { _ = @sizeOf(A); }"),
    ("r2_11_3cycle", "const A = struct { b: B }; const B = struct { c: C }; const C = struct { a: [2]A }; pub fn main() void { _ = @sizeOf(A); }"),
    ("r2_12_shl64", "const x = 1 << 64; pub fn main() void { if (x == 0) unreachable; }"),
    ("r2_16_bin_digit2", "const x = 0b102; pub fn main() void { _ = x; }"),
    ("r2_16_hex_digitg", "const x = 0x1g; pub fn main() void { _ = x; }"),
    ("r2_16_oct_digit8", "const x = 0o78; pub fn main() void { _ = x; }"),
    ("r2_16_u128_overflow", "const x: u128 = 0x1_0000_0000_0000_0000_0000_0000_0000_0005; pub fn main() void { _ = x; }"),
    ("r2_16_hex_float_2dots", "const x: f64 = 0x1.2.3p0; pub fn main() void { _ = x; }"),
    ("r2_16_hex_float_neg_2dots", "const x: f64 = -0x1.2.3p0; pub fn main() void { _ = x; }"),
    ("r2_16_hex_float_empty_exp", "const x: f64 = 0x1.8p; pub fn main() void { _ = x; }"),
    ("r2_17_dup_struct_field", "const S = struct { a: u8, a: u32 }; pub fn main() void { _ = @sizeOf(S); }"),
    ("r2_18_struct_len_mismatch", 'const S = @Struct(.auto, null, &.{ "a", "b" }, &.{ u32 }, &.{ .{}, .{} }); pub fn main() void { _ = @sizeOf(S); }'),
    ("r2_18_struct_bad_ty", 'const S = @Struct(.auto, null, &.{ "a" }, &.{ NoSuchType }, &.{ .{} }); pub fn main() void { _ = @sizeOf(S); }'),
    ("r2_18_enum_len_mismatch", 'const E = @Enum(u8, .exhaustive, &.{ "a", "b" }, &.{ 0 }); pub fn main() void { _ = @sizeOf(E); }'),
    ("r2_switch_f16", "pub fn main() void { var x: f16 = 1.5; _ = &x; const r: u8 = switch (x) { 1.5 => 1, else => 2 }; _ = r; }"),
    ("r2_switch_f32", "pub fn main() void { var x: f32 = 1.5; _ = &x; const r: u8 = switch (x) { 1.5 => 1, else => 2 }; _ = r; }"),
    # Round-2 Wave R2-G negative regressions
    ("r2_4_03_enum_nonex", "const E = enum { a, b }; pub fn main() u8 { var x: E = .a; _ = &x; return switch (x) { .a => 1 }; }"),
    ("r2_4_03_enum_dup", "const E = enum { a, b }; pub fn main() u8 { var x: E = .a; _ = &x; return switch (x) { .a => 1, .a => 2, .b => 3 }; }"),
    ("r2_4_03_err_nonex", "const E = error{ A, B }; fn f(e: E) u8 { return switch (e) { error.A => 1 }; } pub fn main() u8 { return f(error.A); }"),
    ("r2_4_03_err_dup", "const E = error{ A, B }; fn f(e: E) u8 { return switch (e) { error.A => 1, error.A => 2, error.B => 3 }; } pub fn main() u8 { return f(error.A); }"),
    ("r2_4_07_ptrcast_opt_const", "pub fn main() u8 { const x: u32 = 1; const p: ?*const u32 = &x; const q: ?*u32 = @ptrCast(p); _ = q; return 0; }"),
    ("r2_4_10_const_opt_unwrap_mut", "const S = struct { a: u32 }; pub fn main() u8 { const x: ?S = S{ .a = 1 }; x.?.a = 2; return 0; }"),
    ("r2_4_10_const_opt_ptr_mut", "pub fn main() u8 { const x: ?u32 = 1; const p: *u32 = &x.?; p.* = 2; return 0; }"),
    ("r2_4_10_const_if_ptr_cap", "pub fn main() u8 { const x: ?u32 = 1; if (x) |*p| { p.* = 2; } return 0; }"),
    ("r2_4_10_const_switch_ptr_cap", "const U = union(enum) { a: u32 }; pub fn main() u8 { const u = U{ .a = 1 }; switch (u) { .a => |*p| { p.* = 2; } } return 0; }"),
    ("r2_4_19_non_opt_orelse", "pub fn main() u8 { const x: u32 = 1; return @intCast(x orelse 2); }"),
    ("r2_5_10_atomic_rmw_bogus", "pub fn main() u8 { var x: u128 = 1; _ = @atomicRmw(u128, &x, .BogusOp, 2, .seq_cst); return 0; }"),
    ("r2_5_12_atomic_load_release", "pub fn main() u8 { var x: u32 = 1; return @intCast(@atomicLoad(u32, &x, .release)); }"),
    ("r2_5_20_reduce_bogus", "pub fn main() u8 { const v: @Vector(4, u32) = .{ 1, 2, 3, 4 }; return @intCast(@reduce(.Bogus, v)); }"),
    ("r2e_dup3_typeof_mix", "pub fn main() u8 { var a: u32 = 1; var b: f32 = 2.0; _ = .{ &a, &b }; const T = @TypeOf(a, b); return @sizeOf(T); }"),
    ("r2e_dup4_bad_hex_float", "pub fn main() u8 { const x: f64 = 0x1.2.3p0; _ = x; return 0; }"),
    # Round-3 Wave R3-E negative regressions (ZIG-R3-1-01..20)
    ("r3_01_u128_neg", "const x: u128 = -1;\npub fn main() void { _ = x; }"),
    ("r3_01_i128_overflow", "const x: i128 = -(1 << 127) - 1;\npub fn main() void { _ = x; }"),
    ("r3_09_enum_u64_neg", "const E = enum(u64) { a = -1 };\npub fn main() void { _ = E.a; }"),
    ("r3_09_enum_i64_hi", "const E = enum(i64) { a = 1 << 63 };\npub fn main() void { _ = E.a; }"),
    ("r3_09_enum_i128_hi", "const E = enum(i128) { a = 1 << 127 };\npub fn main() void { _ = E.a; }"),
    ("r3_09_enum_u64_autoinc_wrap", "const E = enum(u64) { a = 0xFFFF_FFFF_FFFF_FFFF, b };\npub fn main() void { _ = E.b; }"),
    ("r3_09_enum_u256_autoinc_wrap", "const E = enum(u256) { a = (1 << 256) - 1, b };\npub fn main() void { _ = E.b; }"),
    ("r3_11_peer_i8_u16", "const T = @TypeOf(if (true) @as(i8, 0) else @as(u16, 0));\npub fn main() void { _ = T; }"),
    ("r3_11_peer_s1_s2", "const S1 = struct { a: u32 };\nconst S2 = struct { b: u32 };\nconst s1: S1 = .{ .a = 1 };\nconst s2: S2 = .{ .b = 2 };\nconst T = @TypeOf(if (true) s1 else s2);\npub fn main() void { _ = T; }"),
    ("r3_11_peer_u32_bool", "const a: u32 = 1;\nconst b: bool = true;\nconst T = @TypeOf(if (true) a else b);\npub fn main() void { _ = T; }"),
    ("r3_11_peer_cptr_u8_u32", "var a: [*c]u8 = undefined;\nvar b: [*c]u32 = undefined;\nconst T = @TypeOf(if (true) a else b);\npub fn main() void { _ = T; }"),
    ("r3_11_peer_slice_u8_u32", "const T = @TypeOf(if (true) @as([]u8, &.{}) else @as([]u32, &.{}));\npub fn main() void { _ = T; }"),
    ("r3_12_union_self_cycle", "const U = union { a: U, b: u32 };\npub fn main() void { _ = @sizeOf(U); }"),
    ("r3_12_union_struct_cycle", "const S = struct { u: U };\nconst U = union { s: S };\npub fn main() void { _ = @sizeOf(S); }"),
    ("r3_12_inline_struct_cycle", "const S = struct { inner: struct { self: S } };\npub fn main() void { _ = @sizeOf(S); }"),
    ("r3_12_deep_arr_cycle", "const S = struct { a: [1][1][1][1][1][1][1][1][1]S };\npub fn main() void { _ = @sizeOf(S); }"),
    ("r3_12_tctor_self_cycle", "fn Node(comptime T: type) type { return struct { x: T, next: Node(T) }; }\nconst n = @sizeOf(Node(u32));\npub fn main() void { _ = n; }"),
    ("r3_13_union_dup_field", "const U = union { a: u32, a: u8 };\npub fn main() void { _ = @sizeOf(U); }"),
    ("r3_13_union_dup_tag", "const E = enum(u8) { a = 1, b = 2 };\nconst U = union(E) { a: u32 = 1, b: u32 = 1 };\npub fn main() void { _ = @sizeOf(U); }"),
    ("r3_13_union_tag_overflow", "const U = union(enum(u8)) { a: u32 = 255, b: u32 };\npub fn main() void { _ = @sizeOf(U); }"),
    ("r3_13_packed_union_mismatch_w", "const U = packed union { a: u8, b: u16 };\npub fn main() void { _ = @sizeOf(U); }"),
    ("r3_13_packed_union_backing", "const U = packed union(u32) { a: u8, b: i8 };\npub fn main() void { _ = @sizeOf(U); }"),
    ("r3_14_top_packed_under", "const P = packed struct(u16) { a: u8 };\npub fn main() void { _ = @sizeOf(P); }"),
    ("r3_14_inline_packed_under", "const T = @TypeOf(packed struct(u16) { a: u8 });\npub fn main() void { _ = T; }"),
    ("r3_14_reify_packed_under", 'const P = @Struct(.@"packed", u16, &.{"a"}, &.{u8}, &.{.{}});\npub fn main() void { _ = @sizeOf(P); }'),
    ("r3_15_u65536", "const x: u65536 = 0;\npub fn main() void { _ = x; }"),
    ("r3_15_i65536", "const x: i65536 = 0;\npub fn main() void { _ = x; }"),
    ("r3_15_at_int_65536", "const T = @Int(.unsigned, 65536);\npub fn main() void { _ = @sizeOf(T); }"),
    ("r3_16_enum_f32", "const E = enum(f32) { a };\npub fn main() void { _ = E.a; }"),
    ("r3_16_enum_bool", "const E = enum(bool) { a };\npub fn main() void { _ = E.a; }"),
    ("r3_16_enum_unknown", "const E = enum(NoSuchType) { a };\npub fn main() void { _ = E.a; }"),
    ("r3_16_packed_f32", "const P = packed struct(f32) { a: u32 };\npub fn main() void { _ = @sizeOf(P); }"),
    ("r3_16_untagged_enum_neg", "const E = enum { a = -1 };\npub fn main() void { _ = E.a; }"),
    ("r3_16_untagged_enum_nonex", "const E = enum { a, b, _ };\npub fn main() void { _ = E.a; }"),
    ("r3_17_struct_align_0", "const S = struct { a: u32 align(0) };\npub fn main() void { _ = @sizeOf(S); }"),
    ("r3_17_struct_align_3", "const S = struct { a: u32 align(3) };\npub fn main() void { _ = @sizeOf(S); }"),
    ("r3_17_union_align_0", "const U = union { a: u32 align(0) };\npub fn main() void { _ = @sizeOf(U); }"),
    ("r3_17_union_align_3", "const U = union { a: u32 align(3) };\npub fn main() void { _ = @sizeOf(U); }"),
    ("r3_18_reify_struct_bogus", 'const S = @Struct(.bogus, null, &.{"a"}, &.{u32}, &.{.{}});\npub fn main() void { _ = @sizeOf(S); }'),
    ("r3_18_reify_enum_dup", 'const E = @Enum(u8, .exhaustive, &.{"a", "a"}, &.{0, 1});\npub fn main() void { _ = E.a; }'),
    ("r3_18_inline_union_nosuch", "const x = @sizeOf(union { a: NoSuch });\npub fn main() void { _ = x; }"),
    ("r3_20_hex_under_prefix", "const x = 0x_1;\npub fn main() void { _ = x; }"),
    ("r3_20_dec_under_trail", "const x = 123_;\npub fn main() void { _ = x; }"),
    ("r3_20_dec_under_dup", "const x = 1_2__3;\npub fn main() void { _ = x; }"),
    ("r3_20_hex_flt_dot_under", "const x: f64 = 0x1._0p0;\npub fn main() void { _ = x; }"),
    ("r3_20_hex_flt_before_p_under", "const x: f64 = 0x1.0_p0;\npub fn main() void { _ = x; }"),
    ("r3_20_hex_flt_int_under_p", "const x: f64 = 0x1_p0;\npub fn main() void { _ = x; }"),
    ("r3_20_i64_min_div_neg1", "const x: i64 = (-9223372036854775807 - 1) / -1;\npub fn main() void { _ = x; }"),
    # Round-3 Wave R3-F negative regressions (ZIG-R3-4 & ZIG-R3-6)
    ("r3_ptrcast_strip_const_c", 'pub fn main() void { const x: i32 = 1; const p: *const i32 = &x; const q: [*c]i32 = @ptrCast(p); _ = q; }'),
    ("r3_ptrcast_nested_const", 'pub fn main() void { const x: i32 = 1; const p: *const i32 = &x; const pp: *const *const i32 = &p; const qq: *const *i32 = @ptrCast(pp); _ = qq; }'),
    ("r3_switch_const_ptr_cap", 'const U = union(enum) { a: i32, b: u32 }; const S = struct { u: U }; pub fn main() void { const s = S{ .u = .{ .a = 1 } }; const sp: *const S = &s; switch (sp.u) { .a => |*p| p.* = 99, .b => {} } }'),
    ("r3_err_ret_subset", 'const A = error{X}; pub fn foo() A!i32 { return error.NotInA; } pub fn main() void { _ = foo() catch 0; }'),
    ("r3_err_param_narrow", 'const Small = error{A}; const Big = error{A, B}; fn f(e: Small) void { _ = e; } pub fn main() void { const b: Big = error.B; f(b); }'),
    ("r3_err_union_narrow", 'const Small = error{A}; const Big = error{A, B}; fn f(x: Big!i32) Small!i32 { return x; } pub fn main() void { _ = f(1) catch 0; }'),
    ("r3_err_if_ret_subset", 'const A = error{E1}; fn bad(c: bool) A!u32 { return if (c) error.NotInA else 12; } pub fn main() void { _ = bad(true) catch 0; }'),
    ("r3_switch_dup_err", 'const E = error{A, B}; pub fn main() void { const e: E = error.A; switch (e) { error.A, error.A => {}, else => {} } }'),
    ("r3_switch_dup_enum34", 'const E34 = enum(u8) { v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15,v16,v17,v18,v19,v20,v21,v22,v23,v24,v25,v26,v27,v28,v29,v30,v31,v32,v33 }; pub fn main() void { const e: E34 = .v33; switch (e) { .v33 => {}, .v33 => {}, else => {} } }'),
    ("r3_switch_nonex_enum34", 'const E34 = enum(u8) { v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15,v16,v17,v18,v19,v20,v21,v22,v23,v24,v25,v26,v27,v28,v29,v30,v31,v32,v33 }; pub fn main() void { const e: E34 = .v0; switch (e) { .v0 => {} } }'),
    ("r3_switch_nonex_bool", 'pub fn main() void { var b = true; _ = &b; switch (b) { true => {} } }'),
    ("r3_switch_nonex_int", 'pub fn main() void { var x: u8 = 1; _ = &x; switch (x) { 0 => {} } }'),
    ("r3_switch_rev_range", 'pub fn main() void { var x: u8 = 2; _ = &x; switch (x) { 5...1 => {}, else => {} } }'),
    ("r3_switch_overlap_range", 'pub fn main() void { var x: u8 = 4; _ = &x; switch (x) { 1...5 => {}, 3...7 => {}, else => {} } }'),
    ("r3_unwrap_non_opt", 'pub fn main() void { const x: i32 = 1; _ = x.?; }'),
    ("r3_catch_non_eu", 'pub fn main() void { const x: i32 = 1; _ = x catch 0; }'),
    ("r3_try_non_eu", 'pub fn foo() anyerror!i32 { const x: i32 = 1; return try x; } pub fn main() void { _ = foo() catch 0; }'),
    ("r3_embed_missing", 'const data = @embedFile("does_not_exist.txt"); pub fn main() void { _ = data; }'),
    # Round-3 Wave R3-G negative regressions (ZIG-R3-5-01..26)
    ("r3g2_defer_return_expr", "fn f() u32 { defer return 42; return 1; } pub fn main() void { _ = f(); }"),
    ("r3g2_defer_return_blk", "fn f() u32 { defer { return 2; } return 1; } pub fn main() void { _ = f(); }"),
    ("r3g2_defer_later_local", "pub fn main() void { var got: u32 = 0; { defer got = later; const later: u32 = 5; _ = later; } _ = got; }"),
    ("r3g2_const_slice_oob", "pub fn main() void { const a = [4]u8{ 1, 2, 3, 4 }; const s = a[0..5]; _ = s; }"),
    ("r3g2_const_slice_sent_oob", "pub fn main() void { const a = [4]u8{ 1, 2, 3, 0 }; const s = a[0..4 :0]; _ = s; }"),
    ("r3g2_atomic_store_acquire", "pub fn main() void { var x: u32 = 0; @atomicStore(u32, &x, 1, .acquire); }"),
    ("r3g2_atomic_store_acq_rel", "pub fn main() void { var x: u32 = 0; @atomicStore(u32, &x, 1, .acq_rel); }"),
    ("r3g2_atomic_store_bogus_ord", "pub fn main() void { var x: u32 = 0; @atomicStore(u32, &x, 1, .bogus_ord); }"),
    ("r3g2_cmpxchg_strong_bogus_succ", "pub fn main() void { var x: u32 = 0; _ = @cmpxchgStrong(u32, &x, 0, 1, .bogus_ord, .monotonic); }"),
    ("r3g2_cmpxchg_strong_bogus_fail", "pub fn main() void { var x: u32 = 0; _ = @cmpxchgStrong(u32, &x, 0, 1, .seq_cst, .bogus_ord); }"),
    ("r3g2_cmpxchg_strong_fail_release", "pub fn main() void { var x: u32 = 0; _ = @cmpxchgStrong(u32, &x, 0, 1, .seq_cst, .release); }"),
    ("r3g2_cmpxchg_weak_fail_acq_rel", "pub fn main() void { var x: u32 = 0; _ = @cmpxchgWeak(u32, &x, 0, 1, .seq_cst, .acq_rel); }"),
    ("r3g2_atomic_rmw_float_and", "pub fn main() void { var x: f32 = 1.0; _ = @atomicRmw(f32, &x, .And, 2.0, .seq_cst); }"),
    ("r3g2_atomic_rmw_float_or", "pub fn main() void { var x: f64 = 1.0; _ = @atomicRmw(f64, &x, .Or, 2.0, .seq_cst); }"),
    ("r3g2_atomic_rmw_float_xor", "pub fn main() void { var x: f32 = 1.0; _ = @atomicRmw(f32, &x, .Xor, 2.0, .seq_cst); }"),
    ("r3g2_atomic_rmw_float_nand", "pub fn main() void { var x: f64 = 1.0; _ = @atomicRmw(f64, &x, .Nand, 2.0, .seq_cst); }"),
    ("r3g2_atomic_rmw_struct_add", "const S = struct { a: u32, b: u32 }; pub fn main() void { var s = S{ .a = 1, .b = 2 }; _ = @atomicRmw(S, &s, .Add, S{ .a = 1, .b = 1 }, .seq_cst); }"),
    ("r3g2_reduce_bool_add", "pub fn main() void { const v = @Vector(4, bool){ true, false, true, false }; _ = @reduce(.Add, v); }"),
    ("r3g2_reduce_bool_mul", "pub fn main() void { const v = @Vector(4, bool){ true, false, true, false }; _ = @reduce(.Mul, v); }"),
    ("r3g2_reduce_bool_min", "pub fn main() void { const v = @Vector(4, bool){ true, false, true, false }; _ = @reduce(.Min, v); }"),
    ("r3g2_reduce_bool_max", "pub fn main() void { const v = @Vector(4, bool){ true, false, true, false }; _ = @reduce(.Max, v); }"),
    ("r3g2_reduce_f32_and", "pub fn main() void { const v = @Vector(4, f32){ 1.0, 2.0, 3.0, 4.0 }; _ = @reduce(.And, v); }"),
    ("r3g2_reduce_f64_or", "pub fn main() void { const v = @Vector(4, f64){ 1.0, 2.0, 3.0, 4.0 }; _ = @reduce(.Or, v); }"),
    ("r3g2_reduce_f128_xor", "pub fn main() void { const v: @Vector(4, f128) = @splat(1.0); _ = @reduce(.Xor, v); }"),
    ("r3g2_select_scalar_bool", "pub fn main() void { const a = @Vector(4, u32){ 1, 2, 3, 4 }; const b = @Vector(4, u32){ 5, 6, 7, 8 }; _ = @select(u32, true, a, b); }"),
]


def verify_zig_negative(compiler: str, tmp: Path):
    neg_dir = tmp / "negative"
    neg_dir.mkdir(exist_ok=True)
    zig_rt = str(ROOT / "stdlib/zig_rt.dew")
    failed = []
    for name, src in NEGATIVE_ZIG_CASES:
        p = neg_dir / f"{name}.zig"
        p.write_text(src + "\n", encoding="utf-8")
        res = subprocess.run(
            [compiler, "--target", "x86_64", "--os", "linux", str(p), zig_rt],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=15,
        )
        if res.returncode != 1:
            failed.append((name, res.returncode, res.stderr.decode(errors="replace").strip()[:120]))
    if failed:
        lines = [f"  {n}: rc={rc} {err}" for n, rc, err in failed]
        raise RuntimeError(f"negative Zig type-check suite failed ({len(failed)}/{len(NEGATIVE_ZIG_CASES)}):\n" + "\n".join(lines))
    print(f"  [ok] zig_negative: {len(NEGATIVE_ZIG_CASES)}/{len(NEGATIVE_ZIG_CASES)} invalid programs rejected cleanly (rc=1)")


TRAP_ZIG_CASES = [
    (
        "trap_neg_f64_to_u128",
        "pub fn main() void { var x: f64 = -5.0; const y: u128 = @intFromFloat(x); _ = y; }",
    ),
    (
        "trap_nan_f64_to_i128",
        "fn f(x: f64) i128 { return @intFromFloat(x / x); } pub fn main() void { _ = f(0.0); }",
    ),
    (
        "trap_inf_f64_to_u128",
        "fn f(x: f64) u128 { return @intFromFloat(x / 0.0); } pub fn main() void { _ = f(1.0); }",
    ),
    (
        "trap_approx_eq_abs_neg_tol",
        "const std = @import(\"std\"); fn f(t: f64) bool { return std.math.approxEqAbs(f64, 1.0, 1.0, t); } pub fn main() void { _ = f(-0.1); }",
    ),
    (
        "trap_approx_eq_rel_zero_tol",
        "const std = @import(\"std\"); fn f(t: f64) bool { return std.math.approxEqRel(f64, 1.0, 1.0, t); } pub fn main() void { _ = f(0.0); }",
    ),
    (
        "trap_i128_min_div_neg1",
        "pub fn main() void { var a: i128 = -170141183460469231731687303715884105728; var b: i128 = -1; const q = @divTrunc(a, b); _ = q; }",
    ),
    (
        "trap_double_free",
        "const std = @import(\"std\");\n"
        "pub fn main() !void {\n"
        "    var gpa = std.heap.GeneralPurposeAllocator(.{}){};\n"
        "    const alloc = gpa.allocator();\n"
        "    const a = try alloc.alloc(u8, 16);\n"
        "    const b = try alloc.alloc(u8, 16);\n"
        "    _ = b;\n"
        "    alloc.free(a);\n"
        "    alloc.free(a);\n"
        "}",
    ),
    # Wave 2E runtime safety traps (ZIG1-08, ZIG1-09, ZIG5-12)
    ("trap_ovf_u3", "fn f(a: u3, b: u3) u3 { return a + b; } pub fn main() void { _ = f(5, 5); }"),
    ("trap_ovf_i7", "fn f(a: i7, b: i7) i7 { return a + b; } pub fn main() void { _ = f(50, 50); }"),
    ("trap_ovf_u128", "fn f(a: u128, b: u128) u128 { return a + b; } pub fn main() void { _ = f(0xFFFF_FFFF_FFFF_FFFF_FFFF_FFFF_FFFF_FFFF, 1); }"),
    ("trap_ovf_i128_sub", "fn f(a: i128, b: i128) i128 { return a - b; } pub fn main() void { _ = f(-170141183460469231731687303715884105728, 1); }"),
    ("trap_ovf_u64", "fn f(a: u64, b: u64) u64 { return a + b; } pub fn main() void { _ = f(0xFFFF_FFFF_FFFF_FFFF, 1); }"),
    ("trap_intcast_neg_u8", "fn f(x: i32) u8 { return @intCast(x); } pub fn main() void { _ = f(-1); }"),
    ("trap_intcast_oob_u8", "fn f(x: u32) u8 { return @intCast(x); } pub fn main() void { _ = f(300); }"),
    ("trap_intfromfloat_nan", "fn f(x: f64) i32 { return @intFromFloat(x / x); } pub fn main() void { _ = f(0.0); }"),
    ("trap_intfromfloat_inf", "fn f(x: f64) u32 { return @intFromFloat(x / 0.0); } pub fn main() void { _ = f(1.0); }"),
    ("trap_enumfromint_bad", "const Color = enum(u8) { r = 0, g = 1 }; fn f(v: u8) Color { return @enumFromInt(v); } pub fn main() void { _ = f(9); }"),
    ("trap_aligncast_bad", "pub fn main() void { var buf: [16]u8 = undefined; const p: *const u8 = &buf[1]; const q: *align(4) const u8 = @alignCast(p); _ = q; }"),
    ("trap_divexact_rem", "fn f(a: u32, b: u32) u32 { return @divExact(a, b); } pub fn main() void { _ = f(7, 2); }"),
    ("trap_shlexact_loss", "fn f(a: u8, s: u3) u8 { return @shlExact(a, s); } pub fn main() void { _ = f(0x80, 1); }"),
    ("trap_shrexact_loss", "fn f(a: u8, s: u3) u8 { return @shrExact(a, s); } pub fn main() void { _ = f(3, 1); }"),
    ("trap_shift_oob_bw", "fn f(a: u32, s: u6) u32 { return a << @intCast(s); } pub fn main() void { _ = f(1, 32); }"),
    ("trap_slice_reversed", "fn f(lo: usize, hi: usize) void { var arr = [_]u8{ 1, 2, 3, 4 }; _ = arr[lo..hi]; } pub fn main() void { f(3, 1); }"),
    ("trap_slice_oob_hi", "fn f(lo: usize, hi: usize) void { var arr = [_]u8{ 1, 2, 3, 4 }; _ = arr[lo..hi]; } pub fn main() void { f(1, 9); }"),
    # Round-2 Wave R2-A, R2-B, R2-F runtime safety traps
    ("r2_2_15_i7_min_div_m1", "fn f(a: i7, b: i7) i7 { return a / b; } pub fn main() u8 { return @as(u8, @intCast(@as(i32, f(-64, -1)) + 100)); }"),
    ("r2_2_15_i33_min_div_m1", "fn f(a: i33, b: i33) i33 { return a / b; } pub fn main() u8 { return @as(u8, @intCast(@as(i64, f(-4294967296, -1)) & 255)); }"),
    (
        "r2_6_08_fba_nontail_double_free",
        "const std = @import(\"std\");\n"
        "pub fn main() !void {\n"
        "    var buf: [256]u8 = undefined;\n"
        "    var fba = std.heap.FixedBufferAllocator.init(&buf);\n"
        "    const alloc = fba.allocator();\n"
        "    const a = try alloc.alloc(u8, 16);\n"
        "    const b = try alloc.alloc(u8, 16);\n"
        "    const c = try alloc.alloc(u8, 16);\n"
        "    _ = .{ b, c };\n"
        "    alloc.free(a);\n"
        "    alloc.free(a);\n"
        "}",
    ),
    ("r2_2_01_u64_add_ovf", "pub fn main() void { var x: u64 = @as(u64, 0xFFFF_FFFF_FFFF_FFFF) + 1; _ = &x; }"),
    ("r2_2_01_i64_add_ovf", "pub fn main() void { var x: i64 = @as(i64, 0x7FFF_FFFF_FFFF_FFFF) + 1; _ = &x; }"),
    ("r2_2_01_u64_sub_ovf", "pub fn main() void { var x: u64 = @as(u64, 0x8000_0000_0000_0000) - @as(u64, 0x8000_0000_0000_0001); _ = &x; }"),
    ("r2_2_02_shl_trunc_u32", "pub fn main() void { var a: u8 = 1; var b: u32 = 256; _ = .{ &a, &b }; const x = a << b; _ = x; }"),
    ("r2_2_02_shr_trunc_u32", "pub fn main() void { var a: u8 = 1; var b: u32 = 256; _ = .{ &a, &b }; const x = a >> b; _ = x; }"),
    ("r2_2_03_shl_ovf_trunc", "pub fn main() void { var a: u8 = 1; var b: u32 = 256; _ = .{ &a, &b }; const x = @shlWithOverflow(a, b); _ = x; }"),
    ("r2_2_04_const_shl_u7", "pub fn main() void { var a: u7 = 1; _ = &a; const x = a << 7; _ = x; }"),
    ("r2_2_04_const_shl_u8", "pub fn main() void { var a: u8 = 1; _ = &a; const x = a << 8; _ = x; }"),
    ("r2_2_04_const_shl_u32", "pub fn main() void { var a: u32 = 1; _ = &a; const x = a << 32; _ = x; }"),
    ("r2_2_05_const_neg_i8", "pub fn main() void { const x: i8 = -@as(i8, -128); _ = x; }"),
    ("r2_2_05_const_neg_i32", "pub fn main() void { const x: i32 = -@as(i32, -2147483648); _ = x; }"),
    ("r2_2_05_const_neg_i64", "pub fn main() void { var x: i64 = -@as(i64, -9223372036854775808); _ = &x; }"),
    ("r2_2_06_rt_neg_i7", "pub fn main() void { var a: i7 = -64; _ = &a; const x = -a; _ = x; }"),
    ("r2_2_06_rt_neg_i1", "pub fn main() void { var a: i1 = -1; _ = &a; const x = -a; _ = x; }"),
    ("r2_2_09_wide4_add_ovf", "pub fn main() void { var a: u200 = (~@as(u200, 0)); var b: u200 = 1; _ = .{ &a, &b }; const x = a + b; _ = x; }"),
    ("r2_2_09_wide4_sub_ovf", "pub fn main() void { var a: u200 = 0; var b: u200 = 1; _ = .{ &a, &b }; const x = a - b; _ = x; }"),
    ("r2_2_09_wide4_mul_ovf", "pub fn main() void { var a: u200 = @as(u200, 1) << 150; var b: u200 = @as(u200, 1) << 60; _ = .{ &a, &b }; const x = a * b; _ = x; }"),
    ("r2_2_10_wide_neg_i128", "pub fn main() void { var a: i128 = @as(i128, 1) << 127; _ = &a; const x = -a; _ = x; }"),
    ("r2_2_10_wide_neg_i200", "pub fn main() void { var a: i200 = @as(i200, 1) << 199; _ = &a; const x = -a; _ = x; }"),
    ("r2_2_11_u128_div0", "pub fn main() void { var a: u128 = 5; var b: u128 = 0; _ = .{ &a, &b }; const x = a / b; _ = x; }"),
    ("r2_2_11_u128_rem0", "pub fn main() void { var a: u128 = 5; var b: u128 = 0; _ = .{ &a, &b }; const x = a % b; _ = x; }"),
    ("r2_2_11_i128_min_div_neg1", "pub fn main() void { var a: i128 = @as(i128, 1) << 127; var b: i128 = -1; _ = .{ &a, &b }; const x = a / b; _ = x; }"),
    ("r2_2_12_u256_to_u64", "pub fn main() void { var a: u256 = @as(u256, 1) << 128; _ = &a; const x: u64 = @intCast(a); _ = x; }"),
    ("r2_2_12_i64_neg_to_u128", "pub fn main() void { var a: i64 = -1; _ = &a; const x: u128 = @intCast(a); _ = x; }"),
    ("r2_2_12_u128_hi_to_i128", "pub fn main() void { var a: u128 = @as(u128, 1) << 127; _ = &a; const x: i128 = @intCast(a); _ = x; }"),
    ("r2_2_13_u128_shl_exact", "pub fn main() void { var a: u128 = 3; var b: u7 = 127; _ = .{ &a, &b }; const x = @shlExact(a, b); _ = x; }"),
    ("r2_2_13_u128_shr_exact", "pub fn main() void { var a: u128 = 3; var b: u7 = 1; _ = .{ &a, &b }; const x = @shrExact(a, b); _ = x; }"),
    ("r2_2_16_signed_mod_zero", "pub fn main() void { var a: i32 = 5; var b: i32 = 0; _ = .{ &a, &b }; const x = @mod(a, b); _ = x; }"),
    ("r2_2_17_opt_aligncast", "pub fn main() void { var buf: [16]u8 align(8) = @splat(0); const p: ?*align(1) u8 = @ptrCast(&buf[1]); const q: ?*align(8) u8 = @alignCast(p); _ = q; }"),
    ("r2_2_17_nested_aligncast", "pub fn main() void { var buf: [16]u8 align(8) = @splat(0); const p: *align(1) u8 = @ptrCast(&buf[1]); const q: *align(8) u64 = @ptrCast(@alignCast(p)); _ = q; }"),
    ("r2_2_17_align512", "pub fn main() void { var buf: [1024]u8 align(512) = @splat(0); const p: *align(1) u8 = @ptrCast(&buf[256]); const q: *align(512) u8 = @alignCast(p); _ = q; }"),
    ("r2_2_17_align4096", "pub fn main() void { var buf: [8192]u8 align(4096) = @splat(0); const p: *align(1) u8 = @ptrCast(&buf[256]); const q: *align(4096) u8 = @alignCast(p); _ = q; }"),
    # Round-2 Wave R2-G runtime safety traps
    ("r2_4_08_aligncast_opt", "pub fn main() u8 { var buf: [8]u8 = undefined; const p: ?*align(1) u32 = @ptrCast(&buf[1]); const q: ?*u32 = @alignCast(p); _ = q; return 0; }"),
    ("r2_4_09_cptr_unwrap_null", "pub fn main() u8 { var p: [*c]u32 = null; _ = &p; const q = p.?; _ = q; return 0; }"),
    ("r2_5_06_memcpy_slices", "pub fn main() u8 { var a = [_]u32{ 1, 2 }; var b = [_]u32{ 3, 4, 5 }; var sa: []u32 = &a; var sb: []const u32 = &b; _ = .{ &sa, &sb }; @memcpy(sa, sb); return 0; }"),
    ("r2_5_06_memmove_slices", "pub fn main() u8 { var a = [_]u32{ 1, 2 }; var b = [_]u32{ 3, 4, 5 }; var sa: []u32 = &a; var sb: []const u32 = &b; _ = .{ &sa, &sb }; @memmove(sa, sb); return 0; }"),
    ("r2_5_06_memcpy_dyn_len", "pub fn main() u8 { var a = [_]u32{ 1, 2 }; var b = [_]u32{ 3, 4, 5 }; var n: usize = 2; var m: usize = 3; _ = .{ &a, &b, &n, &m }; @memcpy(a[0..n], b[0..m]); return 0; }"),
    ("r2_5_06_memmove_dyn_len", "pub fn main() u8 { var a = [_]u32{ 1, 2 }; var b = [_]u32{ 3, 4, 5 }; var n: usize = 2; var m: usize = 3; _ = .{ &a, &b, &n, &m }; @memmove(a[0..n], b[0..m]); return 0; }"),
    ("r2_5_07_sentinel_slice_bad_const", "pub fn main() u8 { const arr = [_]u8{ 'a', 'b', 'c', 'd' }; const n: usize = 3; const s = arr[0..n :0]; return s[0]; }"),
    ("r2_5_07_sentinel_slice_bad_dyn", "pub fn main() u8 { var arr = [_]u8{ 'a', 'b', 'c', 'd' }; var n: usize = 3; _ = .{ &arr, &n }; const s = arr[0..n :0]; return s[0]; }"),
    ("r2_5_08_multi_for_mismatch", "pub fn main() u8 { var a = [_]u8{ 1, 2 }; var b = [_]u8{ 3, 4, 5 }; _ = .{ &a, &b }; var s: u8 = 0; for (a[0..], b[0..]) |x, y| s +%= x +% y; return s; }"),
    ("r2_5_19_vec_intcast_trap", "pub fn main() u8 { var v: @Vector(4, i32) = .{ 1, 2, 300, 4 }; _ = &v; const w: @Vector(4, u8) = @intCast(v); return w[0]; }"),
    ("r2_5_19_vec_intfromfloat_trap", "pub fn main() u8 { var v: @Vector(4, f32) = .{ 1.0, 2.0, -5.0, 4.0 }; _ = &v; const w: @Vector(4, u32) = @intFromFloat(v); return @intCast(w[0]); }"),
    # Round-3 Wave R3-A runtime safety trap
    (
        "r3_6_02_fba_double_free_after_churn",
        "const std = @import(\"std\");\n"
        "pub fn main() !void {\n"
        "    var buf1: [256]u8 = undefined;\n"
        "    var buf2: [16384]u8 = undefined;\n"
        "    var fba1 = std.heap.FixedBufferAllocator.init(&buf1);\n"
        "    var fba2 = std.heap.FixedBufferAllocator.init(&buf2);\n"
        "    const a1 = fba1.allocator();\n"
        "    const a2 = fba2.allocator();\n"
        "    const victim = try a1.alloc(u8, 16);\n"
        "    const keep1 = try a1.alloc(u8, 16);\n"
        "    _ = keep1;\n"
        "    a1.free(victim);\n"
        "    var i: usize = 0;\n"
        "    while (i < 260) : (i += 1) {\n"
        "        const p = try a2.alloc(u8, 16);\n"
        "        const q = try a2.alloc(u8, 16);\n"
        "        _ = q;\n"
        "        a2.free(p);\n"
        "    }\n"
        "    a1.free(victim);\n"
        "}",
    ),
    # Round-3 Wave R3-E runtime safety traps (ZIG-R3-2-02)
    ("r3_2_02_slice_aligncast", "pub fn main() void { var buf: [16]u8 align(8) = undefined; const s: []u8 = buf[1..9]; const a: []align(8) u8 = @alignCast(s); _ = a; }"),
    ("r3_2_02_opt_slice_aligncast", "pub fn main() void { var buf: [16]u8 align(8) = undefined; const s: ?[]u8 = buf[1..9]; const a: ?[]align(8) u8 = @alignCast(s); _ = a; }"),
    # Round-3 Wave R3-F runtime safety traps (ZIG-R3-2)
    ("r3_i8_min_div_neg1", 'pub fn main() void { const a: i8 = -128; const b: i8 = -1; _ = a / b; }'),
    ("r3_enum_from_int_wide_oob", 'const E = enum(u8) { a = 0, b = 1 }; pub fn main() void { var x: u128 = 999; _ = &x; const e: E = @enumFromInt(x); _ = e; }'),
    ("r3_enum_from_int_wide_backed_oob", 'const W = enum(u128) { a = 1, b = 1 << 80 }; pub fn main() void { var x: u128 = 2; _ = &x; const e: W = @enumFromInt(x); _ = e; }'),
    # Round-3 Wave R3-G runtime safety traps (ZIG-R3-5-01..26)
    ("r3g2_sent_slice_opt_null_trap", "fn f(s: []const ?*u8, hi: usize) []const ?*u8 { return s[0..hi :null]; } pub fn main() void { var x: u8 = 1; const arr = [3]?*u8{ &x, &x, &x }; _ = f(arr[0..], 2); }"),
    ("r3g2_sent_slice_u64_hi_bits_trap", "fn f(s: []const u64, hi: usize) []const u64 { return s[0..hi :0x1_0000_0001]; } pub fn main() void { const arr = [3]u64{ 10, 20, 1 }; _ = f(arr[0..], 2); }"),
    ("r3g2_memcpy_ptr_arr_slice_mismatch_trap", "fn f(d: *[3]u8, s: []const u8) void { @memcpy(d, s); } pub fn main() void { var d = [3]u8{ 0, 0, 0 }; const s = [2]u8{ 1, 2 }; f(&d, s[0..]); }"),
    ("r3g2_memmove_slice_ptr_arr_mismatch_trap", "fn f(d: []u8, s: *const [3]u8) void { @memmove(d, s); } pub fn main() void { var d = [2]u8{ 0, 0 }; const s = [3]u8{ 1, 2, 3 }; f(d[0..], &s); }"),
    ("r3g2_shuffle_mask_oob_pos_trap", "pub fn main() void { const a = @Vector(4, i32){ 1, 2, 3, 4 }; const b = @Vector(4, i32){ 5, 6, 7, 8 }; const r = @shuffle(i32, a, b, [4]i32{ 0, 1, 2, 99 }); _ = r; }"),
    ("r3g2_shuffle_mask_oob_neg_trap", "pub fn main() void { const a = @Vector(4, i32){ 1, 2, 3, 4 }; const b = @Vector(4, i32){ 5, 6, 7, 8 }; const r = @shuffle(i32, a, b, [4]i32{ 0, 1, 2, -5 }); _ = r; }"),
    ("r3g2_wide_vec_intcast_oob_trap", "pub fn main() void { var a: @Vector(64, u32) = @splat(10); a[63] = 300; const b: @Vector(64, u8) = @intCast(a); _ = b; }"),
    ("r3g2_wide_vec_intfromfloat_nan_trap", "pub fn main() void { var a: @Vector(64, f32) = @splat(1.0); a[63] = @as(f32, 0.0) / @as(f32, 0.0); const b: @Vector(64, i32) = @intFromFloat(a); _ = b; }"),
    ("r3g2_vec_add_ovf_trap", "pub fn main() void { const a = @Vector(4, u8){ 1, 200, 3, 4 }; const b = @Vector(4, u8){ 1, 100, 3, 4 }; const c = a + b; _ = c; }"),
    ("r3g2_vec_sub_ovf_trap", "pub fn main() void { const a = @Vector(4, u8){ 1, 2, 3, 4 }; const b = @Vector(4, u8){ 0, 5, 0, 0 }; const c = a - b; _ = c; }"),
    ("r3g2_vec_mul_ovf_trap", "pub fn main() void { const a = @Vector(4, u8){ 1, 20, 3, 4 }; const b = @Vector(4, u8){ 1, 20, 1, 1 }; const c = a * b; _ = c; }"),
    ("r3g2_vec_u128_intcast_oob_trap", "pub fn main() void { var a = @Vector(4, u128){ 1, 2, 3, 4 }; a[2] = @as(u128, 1) << 40; const b: @Vector(4, u32) = @intCast(a); _ = b; }"),
    ("r3g2_vec_f64_u128_neg_trap", "pub fn main() void { var a = @Vector(4, f64){ 1.0, 2.0, -1.0, 4.0 }; const b: @Vector(4, u128) = @intFromFloat(a); _ = b; }"),
    ("wide_vec8_dyn_oob_trap", "noinline fn readAt(i: usize) usize { var w: @Vector(8, usize) = .{ 1, 2, 3, 4, 5, 6, 7, 8 }; return w[i]; } pub fn main() void { _ = readAt(8); }"),
    ("wide_vec8_ptr_dyn_oob_trap", "noinline fn readPtr(p: *@Vector(8, usize), i: usize) usize { return p[i]; } pub fn main() void { var w: @Vector(8, usize) = .{ 1, 2, 3, 4, 5, 6, 7, 8 }; _ = readPtr(&w, 8); }"),
]


def verify_zig_traps(compiler: str, dewlink: str, tmp: Path):
    trap_dir = tmp / "traps"
    trap_dir.mkdir(exist_ok=True)
    zig_rt = str(ROOT / "stdlib/zig_rt.dew")
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)
    failed = []
    for name, src in TRAP_ZIG_CASES:
        p = trap_dir / f"{name}.zig"
        p.write_text(src + "\n", encoding="utf-8")
        obj = trap_dir / f"{name}.o"
        exe = trap_dir / f"{name}"
        with open(obj, "wb") as f:
            rc = subprocess.run(
                [compiler, "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", zig_rt, str(p)],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.PIPE,
                timeout=45,
            )
        if rc.returncode != 0:
            failed.append((name, f"compile rc={rc.returncode} {rc.stderr.decode(errors='replace').strip()[:120]}"))
            continue
        run(
            [dewlink, "--target", "x86_64", "--os", "linux", "--compiler", compiler, str(obj), "-o", str(exe)],
            env=env,
        )
        rr = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, text=True, timeout=5)
        if rr.returncode != 70:
            failed.append((name, f"expected trap exit 70, got rc={rr.returncode}"))
    if failed:
        lines = [f"  {n}: {msg}" for n, msg in failed]
        raise RuntimeError(f"Zig runtime trap suite failed ({len(failed)}/{len(TRAP_ZIG_CASES)}):\n" + "\n".join(lines))
    print(f"  [ok] zig_traps: {len(TRAP_ZIG_CASES)}/{len(TRAP_ZIG_CASES)} trap checks exited 70")


def verify_zig_scanner_and_driver(compiler: str, dewlink: str, tmp: Path):
    sd_dir = tmp / "scanner_driver"
    sd_dir.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)

    # ZIG6-05 (bare \r after // comment) + ZIG6-09 (long \u{...} char literal) + ZIG6-11 (&&x on non-x86_64)
    cr_zig = sd_dir / "scanner_reg.zig"
    cr_src = (
        "fn expect(ok: bool) void { if (!ok) unreachable; }\r"
        "pub fn main() void {\r"
        "    // bare CR comment with brace }\r"
        "    const ch = '\\u{000000000000000001}';\r"
        "    expect(ch == 1);\r"
        "    var x: u32 = 42;\r"
        "    const p = &x;\r"
        "    const pp = &&x;\r"
        "    expect(p.* == 42 and pp.*.* == 42);\r"
        "}\r"
    )
    cr_zig.write_bytes(cr_src.encode("utf-8"))
    verify_zig_fixture(compiler, dewlink, "zig_scanner_reg", [str(cr_zig)], sd_dir)

    # ZIG6-10 (@embedFile passed BEFORE .zig file, and assets starting with `freestanding;` / `# 1 "..."`)
    fs_asset = sd_dir / "fs_asset.txt"
    fs_asset.write_text("freestanding; hello\n", encoding="utf-8")
    c_asset = sd_dir / "c_marker_asset.txt"
    c_asset.write_text('# 1 "not_c.c"\nhello\n', encoding="utf-8")
    emb_zig = sd_dir / "embed_order.zig"
    emb_zig.write_text(
        'const a = @embedFile("fs_asset.txt");\n'
        'const b = @embedFile("c_marker_asset.txt");\n'
        'pub fn main() void {\n'
        '    if (a.len != 20 or a[0] != \'f\') unreachable;\n'
        '    if (b.len != 20 or b[0] != \'#\') unreachable;\n'
        '}\n',
        encoding="utf-8",
    )
    verify_zig_fixture(
        compiler,
        dewlink,
        "zig_embed_order",
        [str(fs_asset), str(c_asset), str(emb_zig)],
        sd_dir,
    )

    # Round-2 ZIG-R2-6-01: Wasm32 string-literal indexing (rodata vs stack memory)
    wstr_zig = sd_dir / "wasm_str_idx.zig"
    wstr_zig.write_text('pub fn main() void {\n    const s = "abc";\n    if (s[0] != 97 or s[2] != 99) @trap();\n}\n', encoding="utf-8")
    verify_zig_fixture(compiler, dewlink, "zig_wasm_str_idx", [str(wstr_zig)], sd_dir)


def verify_zig_cross_exec_and_macos(compiler: str, dewlink: str, tmp: Path):
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)
    # Execute wide-vector + fnptr-default + comptime-AtomicOrder regression under aarch64 and riscv64 QEMU
    for arch, qemu_names in (("aarch64", ("qemu-aarch64-static", "qemu-aarch64")), ("riscv64", ("qemu-riscv64-static", "qemu-riscv64"))):
        arch_obj = tmp / f"zig_fnptr_atomic_widevec_{arch}.o"
        arch_exe = tmp / f"zig_fnptr_atomic_widevec_{arch}"
        if arch_obj.exists():
            run([dewlink, "--target", arch, "--os", "linux", "--compiler", compiler, str(arch_obj), "-o", str(arch_exe)], env=env)
            qbin = next((shutil.which(q) for q in qemu_names if shutil.which(q)), None)
            if qbin:
                run([qbin, str(arch_exe)], timeout=15)
    # Verify macOS aarch64 cross-compile of stdlib/zig_rt.dew + fixture
    mac_obj = tmp / "zig_fnptr_atomic_widevec_macos.o"
    with open(mac_obj, "wb") as f:
        res = subprocess.run(
            [
                compiler,
                "--verify-ir",
                "--opt=release",
                "--target",
                "aarch64",
                "--os",
                "macos",
                str(ROOT / "stdlib/zig_rt.dew"),
                str(ROOT / "fixtures/zig/zig_fnptr_atomic_widevec.zig"),
            ],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"zig_fnptr_atomic_widevec macos-aarch64 compile failed: {res.stderr.decode(errors='replace')}")
    print("  [ok] zig_fnptr_atomic_widevec cross-exec (aarch64/riscv64 QEMU + macos-aarch64 --verify-ir)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", default=str(ROOT / "build" / "dewdrop-dew"))
    ap.add_argument("--dewlink", default=str(ROOT / "build" / "dewlink"))
    args = ap.parse_args()

    print("check-zig:")
    with tempfile.TemporaryDirectory(prefix="dew_check_zig_") as td:
        tmp = Path(td)
        verify_zig_fixture(args.compiler, args.dewlink, "zig_core", [str(ROOT / "fixtures/zig/zig_core.zig")], tmp)
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_comptime_generics",
            [str(ROOT / "fixtures/zig/zig_comptime_generics.zig")],
            tmp,
        )
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_interop",
            [str(ROOT / "fixtures/zig/zig_interop.dew"), str(ROOT / "fixtures/zig/zig_interop_lib.zig")],
            tmp,
        )
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_allocators",
            [str(ROOT / "stdlib/zig_rt.dew"), str(ROOT / "fixtures/zig/zig_allocators.zig")],
            tmp,
        )
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_typecheck_regressions",
            [str(ROOT / "stdlib/zig_rt.dew"), str(ROOT / "fixtures/zig/zig_typecheck_regressions.zig")],
            tmp,
        )
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_rt_regressions",
            [str(ROOT / "fixtures/zig/zig_rt_regressions.zig"), str(ROOT / "stdlib/zig_rt.dew")],
            tmp,
        )
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_lower_regressions",
            [str(ROOT / "stdlib/zig_rt.dew"), str(ROOT / "fixtures/zig/zig_lower_regressions.zig")],
            tmp,
        )
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_decl_regressions",
            [str(ROOT / "stdlib/zig_rt.dew"), str(ROOT / "fixtures/zig/zig_decl_regressions.zig")],
            tmp,
        )
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_fnptr_atomic_widevec",
            [str(ROOT / "stdlib/zig_rt.dew"), str(ROOT / "fixtures/zig/zig_fnptr_atomic_widevec.zig")],
            tmp,
        )
        verify_zig_cross_exec_and_macos(args.compiler, args.dewlink, tmp)
        verify_zig_negative(args.compiler, tmp)
        verify_zig_traps(args.compiler, args.dewlink, tmp)
        verify_zig_scanner_and_driver(args.compiler, args.dewlink, tmp)
    print("check-zig ok: all Zig frontend & Dew+Zig interop checks passed across 4 targets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
