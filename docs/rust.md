# Dewdrop Rust Frontend, SSA-Tape Borrow Checker & Cargo (`*.rs`)

Dewdrop includes a **native, zero-AST, direct-to-SSA Rust frontend**, a **Layer-20 SSA-tape non-lexical lifetime (NLL) borrow checker**, a **pure-Dew Cargo package/workspace resolver**, and a **`FeCtVm`-interpreted `build.rs` and `proc-macro` engine**—compiling `.rs` files and Cargo crates directly into static zero-libc Linux binaries, macOS/Windows binaries, and WebAssembly across all 4 targets (`x86_64`, `aarch64`, `riscv64`, `wasm32`).

Across Dewdrop's real-world crates.io compatibility suite, the **top 500 Rust libraries compile and test cleanly** directly through DewIR—with zero `rustc` binary, zero LLVM, and zero AST.

---

## 1. Quick Usage

`.rs` files and `Cargo.toml` workspaces are first-class inputs across the `dew` CLI:

```sh
# Compile and run a standalone Rust file natively (zero libc on Linux)
dew run main.rs

# Build an executable or cross-compile to AArch64, RV64, or Wasm32
dew build -o app main.rs
dew build --target=aarch64 --os=linux -o app-arm64 main.rs
dew build --target=riscv64 --os=linux -o app-rv64 main.rs
dew build --target=wasm32-wasi -o app.wasm main.rs

# Build or run a Cargo crate or workspace (resolves dependencies, build.rs, proc-macros)
dew build --cargo Cargo.toml -o app src/main.rs
dew run --cargo path/to/crate/Cargo.toml src/main.rs

# Run Rust #[test] suites natively or in WebAssembly via polyglot `dew test`
dew test main.rs
dew test --cargo Cargo.toml
dew test --target=wasm32-wasi main.rs

# Type-check & borrow-check without emitting a binary
dew check main.rs
```

When `.rs` files are present, `dew` automatically appends the standalone zero-libc runtime helper `stdlib/rust_rt.dew` (unless `--no-auto-stdlib` is passed), expands out-of-line `mod foo;` files, and resolves `Cargo.toml` / `Cargo.lock` / `vendor/` / `$CARGO_HOME/registry/src/` dependencies.

---

## 2. Architecture (100% Zero-AST on Unified DewIR)

The Rust frontend builds on Dewdrop's shared Layer-10 `fe_*` substrate (`fe_scan_simd.dew`, `fe_types.dew`, `fe_decl_graph.dew`, `fe_builder.dew`, `fe_pattern.dew`, `fe_comptime.dew`) and lowers directly into the 8×32-bit `InstructionTape` (`TapeItem`) with zero heap AST and zero recursion:

| Layer | Module | Role |
| --- | --- | --- |
| **`10_frontend/`** | `rs_lexer.dew` | SIMD/SWAR Rust token scanner (`fe_scan_simd.dew`), raw strings, lifetimes, byte/char literals, attributes. |
| **`10_frontend/`** | `rs_decl.dew` | Single-pass declaration scanner, `FE_ABI_RUST` layout (`#repr(rust)`), generic `impl<T>`, traits, default methods, associated types/consts, `dyn Trait` vtables, and cross-language finalizer. |
| **`10_frontend/`** | `rs_macro.dew` | Zero-AST multi-arm `macro_rules!` matcher and transcriber (`:ident`, `:literal`, `:tt`, `:block`, `:vis`, `:ty`, `:expr`, `:pat`, `:stmt`, repetitions). |
| **`10_frontend/`** | `rs_proc_macro.dew` | `FeCtVm`-interpreted `proc-macro = true` crates (`#[derive(...)]`, function-like & attribute proc-macros, `TokenTree`) and Cargo `build.rs` script execution (`cargo:rustc-cfg`, `cargo:rustc-env`) without host subprocesses or libc. |
| **`10_frontend/`** | `rs_lower.dew` | Iterative direct-to-SSA lowering for expressions, deep pattern matching (including RFC 2005 match ergonomics), zero-AST closures, fused iterator pipelines, `Drop` LIFO cleanup, slices/ranges, `u128`/`i128`, atomics, `unsafe` enforcement, `#[test]`, and SSA borrow markers. |
| **`20_midend/`** | `borrow_check.dew` | CFG-sensitive, non-lexical lifetime (NLL) borrow checker operating directly on the SSA tape (`OP_BORROW_LOAN`, `OP_BORROW_MOVE`, `OP_BORROW_USE`, `OP_BORROW_END`), followed by complete post-verify erasure before optimization and codegen. |
| **`stdlib/`** | `rust_rt.dew` | Zero-libc runtime helpers (`println!`, `print!`, `Vec`, `String`, `Box`, `HashMap`, `core::{mem,ptr}`, slice equality, monotonic clock, panic). |

---

## 3. SSA-Tape NLL Borrow Checker (`borrow_check.dew`)

Borrow checking runs as a dedicated Layer-20 mid-end pass directly on DewIR SSA tapes—never on an AST:

- **Alias & place tracking:** Traces loans through `OP_ALIAS`, `OP_REBRAND`, `OP_BORROW_LOAN`, `OP_FAT_PTR_MAKE`/`DATA`, `OP_PHI`, and `OP_SELECT`.
- **CFG-aware NLL analysis:** Propagates active shared (`&T`), mutable (`&mut T`), field, and reborrow loans along CFG edges (`OP_BRANCH`, `OP_EDGE`, loop backedges) using compact bitsets, enforcing:
  - Use-after-move and partial-move rejection (including across branches and loops without reinitialization).
  - Mutable vs. shared alias conflict detection (including overlapping field borrows, reborrow conflicts, and assignment to borrowed places).
  - Escape rejection (preventing references to locals or struct fields from escaping their defining scope or loop).
  - `unsafe` enforcement on raw pointer dereferences and `static mut` accesses.
- **Zero runtime overhead:** Once verified, all `OP_BORROW_*` marker rows are completely erased before mid-end optimization and native/Wasm emission.

Negative borrow-checker regressions live in `fixtures/rust/neg_*.rs` (`neg_use_after_move.rs`, `neg_mut_conflict.rs`, `neg_shared_mut_conflict.rs`, `neg_overlap_field_mut.rs`, `neg_reborrow_conflict.rs`, `neg_assign_borrowed.rs`, `neg_escape_local.rs`, `neg_escape_struct_ref.rs`, `neg_partial_move_whole.rs`, `neg_cfg_branch_move_join.rs`, `neg_cfg_loop_loan_escape.rs`, `neg_loop_move_no_reinit.rs`, `neg_unsafe_raw_deref.rs`, `neg_unsafe_static_mut.rs`).

---

## 4. Cargo Resolution, `build.rs` & Proc-Macros (`--cargo`)

Dewdrop's pure-Dew Cargo resolver (`tooling/common/rust_resolve.dew`, invoked automatically when a `Cargo.toml` is discovered or explicitly via `--cargo <Cargo.toml|DIR>`) supports:

- **Manifests & workspaces:** `[package]`, `[lib]`, `[dependencies]`, `[dev-dependencies]` (enabled automatically under `dew test`), `[workspace]` members, `[workspace.dependencies]`, caret semver resolution, feature unification, `#[cfg(...)]`, and `pub use` re-exports.
- **Offline & registry lookup:** Resolves path dependencies, `Cargo.lock`, vendored trees (`vendor/`), and local Cargo registries (`$CARGO_HOME/registry/src/*/`).
- **In-compiler `build.rs` & `proc-macro` execution:** Interprets `build.rs` scripts and `proc-macro = true` crates inside Dewdrop's `FeCtVm` virtual machine—applying `cargo:rustc-cfg` / `cargo:rustc-env` directives and expanding proc-macros with zero host `rustc` or subprocess spawning.

---

## 5. Six-Language `#repr(rust)` Compile-Time Interop

Dewdrop wires universal **`#repr(rust)`** layout directives across all six frontends—sorting struct fields by descending alignment, then descending size, then declaration order (and compact 1/2/4-byte tags on enums)—so Dew, Rust, C99, Zig, K1, and Lean 4 share exact in-memory struct layouts and link into a single zero-libc binary with zero marshaling:

| Language | Syntax |
| --- | --- |
| **Dew** | `#repr(rust) struct SharedPacket { ... }` *(alias `#repr(Rust)`)* |
| **Rust** | `#[repr(Rust)] pub struct SharedPacket { ... }` |
| **C99** | `struct __attribute__((repr_rust)) SharedPacket { ... };` |
| **Zig** | `pub const SharedPacket = extern "rust" struct { ... };` |
| **K1** | `@repr(rust) type SharedPacket = { ... }` |
| **Lean 4** | `@[repr(rust)] structure SharedPacket where ...` |

```sh
# Compile and run all 6 languages together in one compilation unit:
dew run fixtures/rust/interop_dew.dew \
        fixtures/rust/interop_rust.rs \
        fixtures/rust/interop_c.c \
        fixtures/rust/interop_zig.zig \
        fixtures/rust/interop_k1.k1 \
        fixtures/rust/interop_lean.lean
```

See `fixtures/rust/cargo_interop/`, `fixtures/rust/proc_macro_interop/`, and `fixtures/rust/cargo_build_rs_workspace/` for full 6-language Cargo, proc-macro, and `build.rs` workspace examples.

---

## 6. Verification Gate

```sh
# Verify Rust frontend, SSA-tape borrow checker, Cargo/FeCtVm, proc-macros,
# polyglot `dew test`, and 6-language `#repr(rust)` interop across all 4 targets:
just check-rust
```
