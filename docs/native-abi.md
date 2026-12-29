# Dewdrop Native ABI Specification

This document specifies the binary representation, calling conventions, layout rules, ELF64 static section conventions, and bare-metal kernel ABI emitted by the self-hosted Dewdrop compiler (`self_host/`).

---

## 1. Scalar and Target-Width Types

| Type | x86-64 (SysV) | AArch64 (AAPCS64) | RV64 (LP64D) | Wasm32 | Register Normalization |
| --- | --- | --- | --- | --- | --- |
| `Bool` | 1 B (align 1) | 1 B (align 1) | 1 B (align 1) | 1 B (align 1) | Zero-extended `{0, 1}` in GP reg |
| `U8` | 1 B (align 1) | 1 B (align 1) | 1 B (align 1) | 1 B (align 1) | Zero-extended `[0, 255]` |
| `I8` | 1 B (align 1) | 1 B (align 1) | 1 B (align 1) | 1 B (align 1) | Sign-extended `[-128, 127]` |
| `U16` | 2 B (align 2) | 2 B (align 2) | 2 B (align 2) | 2 B (align 2) | Zero-extended `[0, 65535]` |
| `I16` | 2 B (align 2) | 2 B (align 2) | 2 B (align 2) | 2 B (align 2) | Sign-extended `[-32768, 32767]` |
| `U32`, `I32` | 4 B (align 4) | 4 B (align 4) | 4 B (align 4) | 4 B (align 4) | Native 32-bit GP (zero/sign per arch) |
| `U64`, `I64` | 8 B (align 8) | 8 B (align 8) | 8 B (align 8) | 8 B (align 8) | Native 64-bit GP (`i64` on Wasm32) |
| `USize`, `ISize` | 8 B (align 8) | 8 B (align 8) | 8 B (align 8) | 4 B (align 4) | Target pointer width (`TY_USIZE64`/`TY_ISIZE64` on 64-bit; `TY_USIZE32`/`TY_ISIZE32` on Wasm32 — `wasm_opt` i32 pointer narrowing preserves ABI width) |
| `F32`, `F64` | 4 B / 8 B | 4 B / 8 B | 4 B / 8 B | 4 B / 8 B | Scalar FP register |
| `fn(...) -> ...` | 8 B (align 8) | 8 B (align 8) | 8 B (align 8) | 4 B (align 4) | Code address (`USize` width); non-null invariant |

### Overflow and Narrowing Semantics
- Arithmetic (`+`, `-`, `*`) on `U8`, `I8`, `U16`, `I16`, `U32`, `I32`, `U64`, `I64`, `USize`, and `ISize` wraps modulo $2^W$.
- Division and remainder by zero, and signed `MIN / -1`, deterministically trap (native exit code `70`, Wasm `unreachable`).
- Shifts mask the right-hand count modulo the bit width $W$ (`& 7`, `& 15`, `& 31`, `& 63`).
- Conversions between fixed-width and target-width types are always explicit. Checked narrowings (`usize_from_u64` on 32-bit targets, `u32_from_usize` on 64-bit targets, `u8_from_usize`, etc.) trap if out of range; `*_trunc` variants explicitly truncate; `*_bits` variants reinterpret bit patterns without changing width.
- **C99 frontend ABI notes (`dew cc`):** C99 functions use `DECL_EXTRA_C_ABI` (`2`) and support C99 variadic calling conventions (`DECL_EXTRA_VARIADIC = 1`, `OP_VA_START`..`OP_VA_COPY` `626..629`) alongside demand-resolved pure-Dew `stdlib/libc_*.dew` modules. On AArch64, `dew cc` lowers C float-to-integer casts directly via `OP_I64_TRUNC_SAT_F64_S/U` (`175..176` -> `fcvtzs`/`fcvtzu`). See [docs/c99.md](c99.md).

---

## 2. Transparent Single-Variant ADTs & Compatibility Consequences

### Representation & Calling Convention
An enum with **exactly one tuple variant containing exactly one payload field** (for example `pub opaque enum PhysAddr { PhysAddr(U64) }` or `pub opaque enum Ptr<t> { Ptr(USize) }`), or a struct annotated `#repr(transparent)` with one non-zero-sized field, has **identical ABI representation** to its wrapped payload type:
- **No discriminant tag word.**
- **Size and alignment** equal `sizeof(T)` and `alignof(T)`.
- **Nested transparent ADTs** (`enum A { A(B) }`, `enum B { B(U64) }`) collapse recursively to the innermost payload type with zero cumulative overhead.
- **Calling convention:** Passed and returned in the exact register class (GP, FP, or memory) of the underlying payload type, making transparent scalar wrappers legal across `pub fn`, `export fn`, `extern fn`, and `freestanding;` / `--profile=kernel` boundaries.
- **Phantom type parameters** (`Ptr<t>`, `UserPtr<t>`, `Handle<t>`) are erased after type checking and carry zero storage or ABI cost.

### Compatibility Impact on Existing Single-Variant Enums
1. **Single-variant, single-payload tuple enums (`enum Wrap { Wrap(T) }`):** Representational erasure removes the 1-word discriminant previously allocated by general tagged enums. Any external FFI or binary serialization code that previously expected a `[tag=0, payload]` 2-word layout for a single-variant, single-payload tuple enum must treat it as identical to `T`.
2. **Named-field single-variant enums (`enum E { Only { x: U64 } }`):** Retain their tagged representation unless explicitly marked `#repr(transparent)`.
3. **Unit-only single-variant enums (`enum Empty { Empty }`):** Retain their existing unit/tagged representation.
4. **Module opacity (`pub opaque`):** Enforces compile-time visibility only (blocking external construction, `match`/`is` destructuring, field access, qualified generic constructors, and casts outside the declaring `--module` identity) with zero effect on runtime layout or calling convention.

---

## 3. Native Aggregate Layouts

### `#repr(C)`
- Fields are laid out in declaration order.
- Each field offset is rounded up to `alignof(field_type)` (subject to `#align(N)`).
- Struct alignment is `max(max_field_align, explicit_align)`.
- Struct size is rounded up to a multiple of struct alignment (tail padding).
- `strideof::<T>()` equals `sizeof::<T>()` for `#repr(C)` types; `paddingof::<T>()` equals `sizeof::<T>() - sum(sizeof(field_i))`.

### `#repr(packed)`
- Effective alignment is `1`.
- Every field is placed immediately after the previous field with zero internal or tail padding (`paddingof::<T>() == 0`).
- Direct aligned dereferences of misaligned fields are undefined behavior; callers must use `raw_read_unaligned` / `raw_write_unaligned` (`ptr_read_unaligned` / `mut_ptr_write_unaligned`).

### `#repr(transparent)`
- Allowed on a single-variant enum or struct with one non-zero-sized field.
- Inherits exact size, alignment, and register ABI of that single field.

### `#repr(union)`
- Places all fields at byte offset `0`.
- Alignment is `max(max_field_align, explicit_align)`; size is `max(field_size)` rounded up to a multiple of alignment.

### `#repr(k1)`
- Structs lay out fields in declaration order with natural alignment and tail padding (matching C and K1 struct layout).
- Tagged enums use a compact 1-, 2-, or 4-byte discriminant (`u8` for ≤256 variants, `u16` for ≤65536, `u32` otherwise) at offset `0`, followed by naturally aligned payload union (unit-only `#repr(k1)` enums lower to the scalar tag width alone).

### `#repr(zig)`
- Structs reorder fields by **descending alignment** (breaking ties by declaration order), with tail padding to struct alignment. Matches Zig's default `struct` layout.
- Tagged enums use the compact 1/2/4-byte discriminant layout above.

### `#repr(rust)` *(alias `#repr(Rust)`)*
- Structs reorder fields by **descending alignment**, breaking ties by **descending size**, then ascending declaration order, with tail padding to struct alignment (for example `(u8, i64, u16, u8)` packs into `16` bytes / align `8` at offsets `val@0, small@8, tag@10, flags@11` instead of `24` bytes under `#repr(C)`).
- Tagged enums use the compact 1/2/4-byte discriminant layout above.
- Shared identically across all six Dewdrop frontends: Dew (`#repr(rust)`), Rust (`#[repr(Rust)]`), C99 (`__attribute__((repr_rust))`), Zig (`extern "rust" struct`), K1 (`@repr(rust)`), and Lean 4 (`@[repr(rust)]`). See [docs/rust.md](rust.md#5-six-language-reprrust-compile-time-interop).

### `#align(N)`
- `N` must be a power of two (`1 <= N <= 65536`).
- Raises the alignment (and therefore tail-padded size) of a struct or static item to at least `N` (e.g., `#align(4096)` for 4 KiB page-table frames and slab pages).

### Inline Fixed Arrays `[T; N]`
- Element stride is `strideof::<T>()`, alignment is `alignof::<T>()`, total size is `N * strideof::<T>()`.
- Recursive type cycles are rejected unless broken through a pointer wrapper (`Ptr<T>`, `MutPtr<T>`, `NonNull<T>`, or `Option<NonNull<T>>`).

---

## 4. Zero-Niche `Option<T>` ABI

A two-variant enum with one unit variant and one single-payload tuple variant whose payload carries a `#non_zero` invariant (or is a typed function pointer `fn(...) -> ...`, or a transparent wrapper around one) is lowered to a **single scalar register/word**:
- Empty variant (`Option::None`): bit pattern `0` (`USize`).
- Payload variant (`Option::Some(v)`): non-zero bit pattern of `v`.
- `sizeof::<Option<NonNull<T>>>() == sizeof::<USize>()` and `alignof == alignof::<USize>()`.
- `sizeof::<Option<fn(U64) -> U64>>() == sizeof::<USize>()`.
- Passed and returned in a single GP register with zero scratch-region allocation and zero `dd_*` runtime calls.
- Works identically as standalone values, function parameters/results, and fields of `#repr(C)` structs (for example `ListNode`, `AvlNode`, `SlabHeader`).

---

## 5. ELF64 Static Data & Section ABI

Module-level `[pub] static [mut] NAME: Type = zeroed | uninit | const_expr` declarations emit standard ELF64 object symbols (`STT_OBJECT`, `STB_GLOBAL` for `pub`, `STB_LOCAL` otherwise):

| Initializer / Qualifier | Default ELF Section | Section Flags | `sh_type` |
| --- | --- | --- | --- |
| `static ... = zeroed` / `uninit` | `.bss` | `SHF_ALLOC \| SHF_WRITE` | `SHT_NOBITS` |
| `static mut ... = const_expr` | `.data` | `SHF_ALLOC \| SHF_WRITE` | `SHT_PROGBITS` |
| `static ... = const_expr` (immutable) | `.rodata` | `SHF_ALLOC` | `SHT_PROGBITS` |
| `#section(".bss.*")` | Custom section | `SHF_ALLOC \| SHF_WRITE` | `SHT_NOBITS` |
| `#section(".rodata.*")` | Custom section | `SHF_ALLOC` | `SHT_PROGBITS` |
| `#section("<other>")` | Custom section | `SHF_ALLOC \| SHF_WRITE` | `SHT_PROGBITS` |

- Section `sh_addralign` is raised to the maximum alignment of all statics placed in that section (supporting `#align(4096)` for page tables).
- When a module declares zero statics, no extra static sections are emitted (preserving byte-identical parity with existing Dewdrop objects).

---

## 6. Bare-Metal Kernel Profile (`--os=none --profile=kernel`)

Compiling with `--os=none --profile=kernel`:
1. **Freestanding purity:** Implies `freestanding;` across the unit. Generated object files have **zero** references to `dd_*` checked-runtime symbols and **zero** undefined libc symbols.
2. **No SIMD / FP register pollution (`--no-simd`):** Auto-vectorization and XMM/YMM/FP scratch register allocation are disabled so kernel code executing before FPU/SSE context save never touches XMM/YMM registers.
3. **Exact symbol export names:** `export fn` and `pub static` symbols are emitted with their declared link names (no `dw_` prefix on `export fn` entry points), allowing linker scripts (`ENTRY(kmain)`) and assembly stubs to bind directly.
4. **Object & bare-metal linking:** `dew build --emit-obj` emits a raw relocatable `.o`; `dewlink --os none --text-base 0x80200000 [--stack-size BYTES]` links bare-metal ELF64 kernel images directly (placing `.text.boot` at `--text-base` and synthesizing `__bss_start`/`__bss_end`/`__stack_top`; see [`boot/README.md`](../boot/README.md) for the canonical RV64 OpenSBI boot shim `boot/rv64_sbi_entry.S`), or `dew build --os=none --profile=kernel --link-arg=-Tlinker.ld ... -o kernel.elf` invokes `--nostdlib` linking with custom linker scripts for higher-half (`0xFFFFFFFF80000000`) or identity-mapped images.
5. **Per-hart freestanding scratch context (`--per-hart=...`):** Bare-metal kernels that opt into `runtime/foundation/per_hart_scratch.dew` can select a hardware per-hart anchor (`--per-hart=tp|sscratch|gs|fs|tpidr_el0|tpidr_el1`) for lock-free per-CPU scratch storage.
6. **Explicit `unsafe` still enforced:** Even under `--os=none --profile=kernel`, all raw pointer dereferences, unaligned/volatile accesses, `#non_zero` construction, and privileged CPU intrinsics — x86-64 (`cpu_pause`, `cpu_halt`, `irq_disable`, `irq_enable`, `port_in*`/`port_out*`, `read_cr2`, `read_cr3`, `write_cr3`, `invlpg`, `rdmsr`, `wrmsr`) and RV64 S-mode / Zicsr / Zifencei (`csrrw`, `csrrs`, `csrrc`, `csrrwi`, `csrrsi`, `csrrci`, `sfence_vma`, `fence_i`, `wfi`, `sret`, `ecall`, `ebreak`) — require explicit `unsafe { ... }` or `unsafe fn`.
