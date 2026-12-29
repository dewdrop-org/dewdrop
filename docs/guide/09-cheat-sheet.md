# Dew Quick Reference & Cheat Sheet

A concise one-page reference for writing, compiling, and testing Dew.

---

## CLI Commands

```sh
dew build -o app main.dew lib.dew                # Compile & link executable (auto-resolves stdlib)
dew run main.dew -- --flag=val                   # Build (cached) & run with forwarded args
dew check main.dew                               # Type-check without emitting output
dew prove main.dew                               # Verify formal contracts standalone (zero codegen, exit 4 on failure)
dew prove --prove-strict main.dew                # Require 100% function proof coverage with 0 assumes
dew build --opt=release --prove -o app main.dew  # Verify proofs + promote K_CORE verified facts into optimizer
dew run main.rs                                  # Compile & run Rust direct-to-SSA with NLL borrow checking
dew build --cargo Cargo.toml -o app src/main.rs  # Build Cargo crate/workspace (FeCtVm build.rs + proc-macros)
dew test --cargo Cargo.toml                      # Run Rust #[test] suite natively or on Wasm32
dew run main.zig                                 # Compile & run Zig 0.17.1 (`--zig-lib-dir` / `$ZIG_LIB_DIR`)
dew test main.zig                                # Run Zig `test` blocks natively or on Wasm32
dew cc -O3 -o hello hello.c                      # Compile C99 direct-to-SSA with pure-Dew libc (`-E`, `-c`, `--prove-c-ub`)
dew lean --prove-strict proofs.lean              # Verify Lean 4 proofs natively (`--lean-path DIR`)
dew lake build ./my_lean_project                 # Pure-Dew Lake workspace build (.olean + .dewolean v2)
dew run app.k1                                   # Compile & run K1 direct-to-SSA (or `dew test app.k1`)
./dew main.dew lib.dew > app.o                     # Compile to native ELF object (host arch)
./dew < main.dew > app.o                           # Compile from seekable stdin (native only)
./dew --target=riscv64 main.dew > app-rv.o         # Cross-compile to RISC-V 64 (RV64GC + Zba/Zbb default)
./dew --target=riscv64 --no-zba --no-zbb main.dew > rv.o # Pure RV64GC without Zba/Zbb
./dew --target=riscv64 --rvv main.dew > rv.o  # Opt into VLEN-agnostic RVV 1.0 auto-vectorization
./dew --target=wasm32-wasi main.dew > app.wasm     # Compile to WASI core Wasm module
./dew --target=aarch64 --os=macos main.dew > a.o   # Cross-compile with explicit OS feature
./dew -Fmode=fast main.dew > app.o                 # Pass typed #feature flag (-D defines compile-time const)
./dew --profile=large main.dew > app.o             # Raise caps (or --profile=compact / --max-*=N)
./dew compile --no-auto-stdlib main.dew > app.o    # Disable automatic stdlib resolution
./dew --verify-ir main.dew > app.o                 # Run SSA IR invariant verifier
./dew --target=x86_64 --verify-clobber main.dew > app.o # Check native register assignments (x86-64/AArch64/RV64)
./dew --warn-spills main.dew > app.o                # Warn about excessive native register spills

./dew build --target=wasm-js -o dist/app app.dew   # Emit .wasm + ESM .mjs + .d.ts bundle
./dew fmt [--check] [--stdout] main.dew            # Format Dew source (zero-AST streaming)
./dew dump ir [--guards] [--no-optimize] main.dew  # Inspect SSA IR tape
./dew debug                                        # Launch 100% self-hosted dewbug debugger
./dew self-host linux-aarch64 build/dewdrop-arm64  # Cross-build self-hosted compiler

./dew test                                         # Discover & run project tests natively
./dew test file.dew                                # Run tests in specific files (auto-resolves stdlib)
./dew test --target=wasm32-wasi                    # Run tests under Wasmtime (Preview 1)
./dew test --target=wasm32-wasip2                  # Run tests under Wasmtime (pure WASI 0.2)
./dew test --runner=slipstream                    # Run tests under Slipstream

./dew bench [--save base.json | --compare base.json]  # Run bench "..." { ... } blocks

dewlink app.o -o app --os linux --target x86_64
dewlink --target wasm32-wasi app.wasm -o app-wasi.wasm      # or --target wasm32-wasip2 for WASI 0.2
wasmtime run -W multi-memory=y app-wasi.wasm
```

See [Native register diagnostics](../self-host.md#native-register-diagnostics)
for supported targets, warning counts, and a combined example.

---

## Types & Literals

| Category | Syntax | Notes |
| --- | --- | --- |
| **Integers** | `U8`, `I8`, `U16`, `I16`, `I32`, `U32`, `I64`, `U64`, `USize`, `ISize` (or lowercase) | Decimal, `0x` hex, `0b` binary. Suffixes: `u8`, `i8`, `u16`, `i16`, `i32`, `u32`/`U`, `i64`, `u64`, `usize`, `isize`. Unsuffixed defaults to `I32`. No implicit promotions. |
| **Floats** | `F32`, `F64` (or lowercase) | Suffixes: `f32`, `f64`. Unsuffixed defaults to `F64`. |
| **Bool / Unit** | `Bool` (`true`, `false`), `Unit` / `()` | `if` and `while` require `Bool`. |
| **Strings, views & chars** | `String` (`"hi\n"`), `StrView`, `[U8; N]` (`b"hi"`, `w"hi"`), char `'a'` (`U32`) | Immutable, byte-indexed (`.len` / `.length`, `s[i]`, `.slice(start, end)`). `String`, `[U8; N]`, `Array<U8>`, and `&Array<U8>` implicitly coerce to non-owning `StrView` `(ptr, len)` (also valid in `Array<StrView>`). `String` is nullable (`null`); `w"..."` is UTF-16LE; `'a'`/`'\u{...}'` is `U32`. |
| **Arrays & Refs** | `Array<T>`, `&Array<T>`, `&T` | `&T` is a generational checked reference. `T` in `Array<T>` can be any scalar/float/narrow/target int, `String`, scalar/`String` `&T`, or fixed-layout inline struct/enum/tuple. Structs may own `Array<T>` fields (deep copy/replace). `Array<U8>` is packed 1B/elem (64B aligned + 64B zeroed slack). Arrays copy on call; pass `&arr` to borrow (dot-calls auto-borrow `Array<T>` → `&Array<T>`). |
| **Products** | `(T, U, ...)` | 2–4 scalar fields; destructure with `let (a, b) = pair`. Use `struct` for larger/nested aggregates. |
| **Structs / Enums** | `struct S<t> { mut a: t; b: U32 }` / `enum E<t> { A; B(t); C { x: t } }` | Separate named fields with newlines or `;` (never commas). Construct with `S::{ a: 1; b: 2 }` or `{ a: 1; b: 2 }` (contextual). `Option<T>` & `Result<T, E>` are in the prelude; `Option::*` / `option_*` combinators live in `stdlib/option.dew`. |
| **SIMD** | `V128`, `I8x16`..`U64x2`, `F16x8`, `F32x4`, `F64x2` | Append `-fp16` to `--target` for packed FP16 arithmetic. |
| **Layout** | `#repr(C\|packed\|transparent\|union\|k1\|zig\|rust)` | `#repr(rust)` / `#repr(zig)` reorder fields by descending alignment; shared across all 6 frontends. |

---

## Declarations & Control Flow

```dew
type Pair<t> = (t, t)                              // Transparent alias
local fn helper(x: U32) -> U32 { x + 1u32 }        // File-private (`local` fn/const/static/struct/enum/type)
fn add(a: I32, b: I32) -> I32 { a + b }            // Free function (`a.add(b)` == `add(a, b)`)
fn Vec2::scale(v: Vec2, k: U32) -> Vec2 { ... }    // Type-namespaced method (`v.scale(k)` / `Vec2::scale(v, k)`)
#impl(ord)
pub fn Vec2::cmp(a: &Vec2, b: &Vec2) -> I32 { ... } // Capability (`eq|ord|hash|default|and|or|logical_and|logical_or|add|sub|mul|div|rem|neg`)
fn sort<T: ord>(items: &Array<T>) -> U32 { ... }   // Constrained generic (`<K: eq + hash, V: default>`)
fn safe_div(a: U32, b: U32) -> U32 {               // Top-of-body pure guards (trigger on true)
    guard b == 0 return 0                          // Or `guard b == 0 panic` (disallowed in freestanding;)
    a / b                                          // Direct callers inline/eliminate guards -> unchecked body
}
pub fn main() -> U32 { 0 }                         // Exported entry (0 params)
recursive fn fact(n: U32) -> U32 { ... }           // Opt-in recursion (checked depth)
test "description" { assert(add(1, 2) == 3) }      // First-class test (skipped in normal builds)
bench "name" { add(black_box(1), black_box(2)) }   // First-class benchmark (`dew bench`)
proof "bound holds" { prove add(1, 2) == 3 }       // Formal verification unit (checked under `--prove`)
spec fn spec_max(a: U32, b: U32) -> U32 { ... }    // Specification helper (`lemma`, `requires`, `returns(r => ...)`, `invariant`, `decreases`, `forall`, `old`, `by bmc(N)`)

#feature(target == "wasm32-wasi" && mode != "off") // Guard next declaration or named field
extern "std:wasi" { fn exit_app(s: U32) -> Unit = "proc_exit" }

let x = 10                                         // Immutable binding
let mut y = 20                                     // Mutable binding (`var y = 20` is identical)
let v = if cond { 1 } else { 2 }                   // Expression `if`
while cond { ... }                                 // Loop (`break`, `continue`)
for item in items { ... }                          // Iterate over `Array<T>` or `&Array<T>` (`for (a, b) in pairs`)
let h = spawn worker(arg); let r = join h          // Scoped concurrency (`(U32) -> U32`, no externs)
```

---

## Pattern Matching (`match` & `is`)

```dew
match value {
    Some(0) => 100
    Some(n) if n > 0 => n
    A(x), B { item: x; ... } => x                  // OR-pattern (identical bindings) + rest `...`
    _ => 0                                         // Wildcard (`_` or `_name`)
}

let ok = value is Some(_)                          // Standalone boolean test
let n = if value is Some(x) && x > 0 { x } else { 0 }  // Guarded conditional binding
```

---

## Operator Precedence (Lowest → Highest)

1. `||` (short-circuit)
2. `&&` (short-circuit)
3. `|`
4. `^`
5. `&`
6. `==`, `!=` *(non-chaining)*
7. `<`, `<=`, `>`, `>=`, `is` *(non-chaining)*
8. `<<`, `>>` *(shift count masked; arithmetic right shift for signed)*
9. `+`, `-` *(wrapping)*
10. `*` *(wrapping)*, `/`, `%` *(div/rem by 0 and `MIN / -1` trap)*
11. `**` *(right-associative; negative signed exponent traps)*
12. Unary `+`, `-`, `!`, `&`, `join`

---

## Key Built-In Operations

- **Checks, benches & conversions:** `assert(cond)`, `black_box(expr)`, `u32_from_u8(b)`, `u32_pair(lo, hi)`, `u32_low(x)`, `u32_high(x)`
- **Arrays & refs:** `arr.len` / `arr.length` / `array_length(arr)`, `arr.push(v)` *(returns new len)*, `&arr`, `&arr[i]`, `array_ref(arr, i)`, `ref_get(r)`, `ref_set(r, v)`
- **SIMD:** `simd_v128`, `simd_u32x4`, `simd_splat`, `simd_extract`, `simd_replace`, `simd_add`, `simd_sub`, `simd_mul`, `simd_div`, `simd_sum`, `simd_and`, `simd_or`, `simd_xor`, `reinterpret::<Vec>(v)`

---

## Compiler & Runtime Limits

| Resource | Limit |
| --- | --- |
| Function parameters | 32 (spill warning >6 x86-64 / >8 AArch64 & RV64) |
| Type parameters / applied type arguments | 6 |
| Generic function specializations per module | 256 default (configurable `1..65536` via `--max-specializations=N` or `--profile=large`) |
| Product fields | 2–4 scalar fields |
| Struct fields / enum variants / inline aggregate words | 256 / 256 / 256 words |
| Scratch slots per context | 256 default (configurable `1..4096` via `--max-scratch-slots=N` or `--profile=compact\|large`; 64 × 256-word + remainder × 8-word inline, arrays overflow dynamically) |
| Recursive arena nodes | 256 (max 256 words each) |
| Live `recursive fn` depth / callback permits | 256 default (configurable `1..65536` via `--max-recursion-depth=N` or `--profile=compact\|large`) / 32 |
| Scoped task pool (native) | 2 workers, 16-job queue, 64 task records (`DEW_TASK_WORKERS`, `DEW_TASK_QUEUE`) |
| Trap exit code (native) | `70` (stderr prints `trap: ...`) |

---

## Reserved Keywords

```text
pub opaque mut impl recursive enum match type is true false let var return
if else while break continue for in const native record struct root fn
extern export import callback ref null guard
```
*(Contextual keywords: `local` at top-level declarations; `requires`, `returns`, `invariant`, `decreases`, `prove`, `assume`, `proof`, `spec`, `lemma`, `forall`, `old`, `by`, `bmc` for `--prove` formal verification.)*
