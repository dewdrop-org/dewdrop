# Dewdrop Zig Frontend (`*.zig`)

Dewdrop includes a **native, zero-AST, direct-to-SSA Zig 0.17.1 frontend** built on Dewdrop's shared Layer-10 `fe_*` substrate and `FeCtVm` comptime VM—compiling `.zig` files directly into static zero-libc Linux binaries, macOS/Windows binaries, and WebAssembly across all 4 targets (`x86_64`, `aarch64`, `riscv64`, `wasm32`) with zero external Zig toolchain.

Across Dewdrop's conformance and real-world suites, the Zig frontend passes **115/115 upstream Zig 0.17.1 behavior tests**, **16/16 Zig benchmark suites**, **162 negative compile checks + 76 runtime trap checks across 4 targets**, and **compiles and tests the top 500 Zig libraries cleanly**.

---

## 1. Quick Usage

`.zig` files are first-class inputs across the `dew` CLI:

```sh
# Compile and run a Zig file natively (zero libc on Linux)
dew run main.zig

# Build an executable or cross-compile across all 4 targets
dew build -o app main.zig
dew build --target=aarch64 --os=linux -o app-arm64 main.zig
dew build --target=riscv64 --os=linux -o app-rv64 main.zig
dew build --target=wasm32-wasi -o app.wasm main.zig

# Specify a Zig standard library root for `@import("std")` (or set $ZIG_LIB_DIR)
dew build --zig-lib-dir /path/to/zig/lib -o app main.zig

# Run Zig `test "..." { ... }` blocks natively or in WebAssembly via polyglot `dew test`
dew test main.zig
dew test --target=wasm32-wasi main.zig

# Type-check without emitting a binary
dew check main.zig
```

When `.zig` inputs are present, `dew` automatically expands transitive `@import("...")`, `.zon`, and `@embedFile("...")` dependencies (honoring `--zig-lib-dir` and `$ZIG_LIB_DIR`) and appends the standalone zero-libc Zig allocator/syscall runtime `stdlib/zig_rt.dew` (unless `--no-auto-stdlib` is passed).

---

## 2. Architecture (Zero-AST on `fe_*` & `FeCtVm`)

| Layer | Module | Role |
| --- | --- | --- |
| **`10_frontend/`** | `zig_lexer.dew` | SIMD/SWAR Zig token scanner (`fe_scan_simd.dew`), multiline strings, `@builtin` tokens, hex floats (`f16`..`f128`), arbitrary-width integer types (`i1`..`i65535`, `u1`..`u65535`). |
| **`10_frontend/`** | `zig_decl.dew` | Single-pass declaration scanner (`MOD_INFO_ZIG_STATE`), demand-driven type/layout finalizer (`#repr(zig)`, `extern struct`, `packed struct(T)`, `union(enum)`), `comptime` type constructors (`fn(comptime T: type) type`), and cross-file `pub` visibility enforcement. |
| **`10_frontend/`** | `zig_lower.dew` | Iterative direct-to-SSA lowering for expressions, `switch` patterns, optionals (`?T`), error unions (`E!T`), slices (`[]T`), `@Vector`, `defer`/`errdefer`, wrapping/saturating arithmetic (`+%`, `+|`), `@typeInfo`/`@Type`/`@Struct`/`@Union`/`@Enum`/`@Int`, safety traps (`@alignCast`, OOB, overflow), and `test "..."` blocks. |
| **`10_frontend/`** | `fe_comptime.dew` | Universal yield/resume DewIR SSA VM executing Zig `comptime` blocks, type constructors, and reflection directly on the SSA tape without an AST. |
| **`stdlib/`** | `zig_rt.dew` | Standalone zero-libc Zig runtime providing isolated per-allocator backing stacks and direct Linux syscalls (`std.os.linux` / `std.posix`). |

---

## 3. Isolated Per-Allocator Stack Runtime (`stdlib/zig_rt.dew`)

Every Zig allocator instance (`std.testing.allocator`, `ArenaAllocator`, `page_allocator`, `GeneralPurposeAllocator`, `DebugAllocator`, `FixedBufferAllocator`, and custom `std.mem.Allocator`) owns its own **dedicated private backing stack** (`mmap`-backed on Linux with `munmap` on `destroy`; caller-buffer-backed for `FixedBufferAllocator`):

- Never shares a single global bump heap across independent allocators.
- Never backs Zig allocators with Dewdrop's call stack or checked activation scratch slots.
- Supports direct zero-libc Linux syscalls (`zig_rt_syscall0..6`) for `std.os.linux` and `std.posix`.

---

## 4. Layout Directives & Multi-Language Interop

Zig compiles into the same flat DewIR compilation unit as Dew, C99, Rust, K1, and Lean 4:

- **`#repr(zig)`** (Dew) matches Zig's default `struct` layout—sorting fields by descending alignment (preserving declaration order on ties) and using compact 1/2/4-byte tags on enums.
- **`extern struct`** (Zig) matches `#repr(C)` in Dew and `struct` in C99.
- **`extern "rust" struct`** (Zig) matches `#repr(rust)` in Dew and `#[repr(Rust)]` in Rust.

Example (`fixtures/zig/zig_interop.dew` + `fixtures/zig/zig_interop_lib.zig`):

```zig
// zig_interop_lib.zig
pub const ZigPackedHeader = struct { tag: u8, value: i64, flags: u8 };
extern "c" fn dew_scale_and_bias(val: i64, scale: i64, bias: i64) i64;

export fn zig_roundtrip_dew(x: i64) i64 {
    return dew_scale_and_bias(x, 3, 7) +% 5;
}
```

```sh
dew run fixtures/zig/zig_interop.dew fixtures/zig/zig_interop_lib.zig
```

---

## 5. Verification Gate

```sh
# Verify Zig frontend across all 4 targets (x86_64, aarch64, riscv64, wasm32),
# negative diagnostics, runtime trap checks, and Dew <-> Zig interop:
just check-zig

# Verify 5-way DewIR parity (FeCtVm comptime + 4 ISAs):
just check-dewir-parity
```
