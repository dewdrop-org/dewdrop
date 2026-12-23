# Dewdrop Runtime Specification & Platform Contract

This document is the normative reference for Dewdrop's freestanding runtime foundation, checked runtime ABI, platform services, native scoped task executor, target linking, component inventory, and production runtime verification.

For byte-level data structures, see the [Checked Storage Layout](../runtime/checked/layout.md) and [Compiler Host Layout](../runtime/driver/layout.md).

---

## Architecture Layers and Initialization

The Dewdrop compiler accepts `freestanding;` units and lowers their SSA and retained tapes directly to ELF64 or core Wasm. Standalone builds link those units using Clang, LLD, WABT, Binaryen, `wasm-tools`, and platform SDK inputs with zero Zig dependency. Both checked applications and the self-hosted compiler driver (`runtime/driver/`) build on these same freestanding compiler and platform contracts.

| Layer | Code | Responsibility |
| --- | :---: | --- |
| Compiler | **A** | Direct scalar memory operations, bit reinterpretation, atomic access, fixed-signature indirect calls, explicit host calls, and hardware traps. Preserves machine stack frames, scalar ABI, and observable effects. |
| Platform | **B** | Kernel and host ABI calls, data and function addresses, process/thread entry and stack switching, VM, output, file input, code publication, and cleanup. Fixed assembly and WAT adapters own register, data-section, and ABI details. |
| Runtime | **C** | Byte ranges and movement, full writes, file reading, trap diagnostics, worker state and join, and serial Wasm page reuse. Checked root and handle policy, the task pool, stdlib `ds_*` intrinsics, and the compiler driver implement these services in production freestanding Dew (`runtime/checked/`, `runtime/driver/`). |
| Unavailable | **U** | Capabilities intentionally outside a target's execution model (for example, native threads or executable pages on Wasm). |

Native startup establishes a stack and thread identity before entering Dew; static storage has loader lifetime. Workers initialize their context before starting and retain it until join; mappings are reserved and committed before storing, and code is published before invocation. Wasm commands receive two initialized memories before invoking Dew: memory 0 holds command records and free-list metadata in its first page (returned scratch pages begin beyond page 0), and memory 1 holds application storage. The checked layer initializes its roots, arenas, and callbacks on top of these platform services.

---

## Compilation and Effect Contract

Place `freestanding;` at the start of the first source file. It applies to all files in that compiler invocation, including multi-file native builds. A freestanding unit accepts scalar functions and type aliases; checked record, aggregate, method, and generic declarations are outside this profile, and raw bindings are reserved for `freestanding;` units.

```dew
freestanding;
extern "dew.raw" {
    fn raw_load8(address: U64) -> U32 = "load8";
}
export fn dd_first_byte(address: U64) -> U32 { raw_load8(address) }
```

- **Symbol and namespace rules:**
  - Native `export fn` definitions use their exact source names (no `dw_` prefix); private functions stay local.
  - Native `extern "dew.platform"` imports receive the Dew native ABI and resolve to OS routines with a compatible ABI or to a fixed assembly adapter. A unit cannot import a callable platform symbol that it exports.
  - Native `extern "dew.address"` bindings use a zero-argument `() -> U64` signature to take the address of a data or function symbol in the linked image. x86-64 uses PC32, AArch64 uses page and low-12 relocations, and RV64 uses PC-relative HI20/LO12 relocations with a local anchor. The desktop translator emits the Mach-O or COFF equivalents.
  - Wasm imports use explicit host module and field names with the `std:wasi` and `std:facet` aliases. The managed `rt` and `host` namespaces are reserved.
  - The desktop translator accepts freestanding objects separately and emits its application entry table only for ordinary application builds.
- **Managed-dependency rejection:**
  - Freestanding compilation omits implicit scratch marks, restores, and foreign `dd_enter`/`dd_leave` gates.
  - The compiler rejects recursion accounting and inspects every function body (including functions reached through private chains and unused bodies) for allocation, checked byte/handle operations, task services, and guards that would call the managed language trap helper. A guard proven impossible before tape construction needs no trap dependency. Errors identify the forbidden dependency and its source location (declaration or body start for tape-level violations).
- **Effect preservation and link auditing:**
  - Raw memory, atomics, platform calls, and indirect calls remain effectful calls in the SSA tape until machine emission. Optimization preserves their ordering and retains even unused loads that may fault.
  - `dew.raw` declarations lower directly to machine/Wasm instructions and never appear in emitted import tables.
  - Native link verification audits Linux ELFs against the exact set of platform leaf symbols and checks for zero undefined symbols, zero dynamic dependencies (unless host TLS is linked), and no dynamic interpreter.
  - Platform adapters promise their declared raw signature, memory effects, preserved registers, and freedom from managed runtime calls and nonlocal transfers. Callers of `call_u32` make the same promise for the target function address.

---

## Scalar Storage and Raw Operations

| Representation | Contract |
| --- | --- |
| Native address | `U64` bits in the trusted unit. Zero denotes null. Address math wraps at 64 bits. The caller supplies live, accessible spans with no overflow and preserves ownership and synchronization. Invalid machine addresses may fault. |
| Wasm offset | `U32` byte offset relative to a concrete memory. Offset 0 is valid in both memories. Wrapping arithmetic follows ordinary `U32` arithmetic. The engine checks access ranges and traps on out-of-bounds memory instructions. |
| Function address | Native `U64` identifying a live entry with the declared scalar ABI. Executable mappings remain live through invocation. `call_u32` takes one `U32` and returns one `U32`. Foreign thread entry uses its fixed platform callback adapter. |
| OS handle | Opaque integer at the ABI width. Linux file descriptors are nonnegative 32-bit values; Linux syscall results are 64-bit words with negative errno encoded in two's complement. Windows pointer-sized handles require the API-specific `NULL` or `INVALID_HANDLE_VALUE` (all-ones) test. WASI descriptors and component resources are 32-bit host handles. |
| Raw layout | Byte ranges plus explicit offsets and alignment. The native storage adapter defines zeroed context and constants in BSS and read-only data obtained via `dew.address` symbol relocations. On Wasm, reserved offsets hold raw records and data initialized by Dew. Locals and compiler spill frames use the normal machine stack. |

### Raw Memory, Bitcasts, Division, Thread Identity, and Traps

- **Scalar memory (`dew.raw`):** `load8`/`load16`/`load32`/`load64` read little-endian bits (`load8`/`16`/`32` return `U32`; `load64` returns `U64`). `store8`/`store16`/`store32`/`store64` truncate the supplied word to the access width. Native x86-64 and AArch64 support unaligned ordinary memory accesses; RV64 assembles unaligned accesses from naturally aligned bytes and restores the normal 32-bit register representation. Atomic addresses require natural alignment.
- **Bit reinterpretation:** Signed and floating interpretations use equal-width `i32_from_bits`, `i64_from_bits`, `f32_from_bits`, `f64_from_bits`, and their inverse `*_bits` intrinsics. Narrow signed loads sign-extend in Dew before reinterpreting; floating loads and stores compose raw integer access with bit casts and preserve payload bits.
- **Unchecked unsigned division:** `u32_div_nonzero` and `u32_rem_nonzero` take two `U32` operands and emit native/Wasm unsigned division or remainder instructions without inserting a managed numeric trap. Trusted callers (such as the checked runtime after validating zero/overflow) must establish that the divisor is nonzero; a zero divisor has no portable result or diagnostic under the raw contract.
- **Linux thread identity:** `linux_thread_key` (`() -> U64`, freestanding Linux units) reads the per-thread key installed by Linux entry and worker adapters: `fs:0` on x86-64, `TPIDR_EL0` on AArch64, and `tp` on RV64. The checked runtime compares this key against the recorded owner before accessing state.
- **Per-hart anchor intrinsics (`dew.raw`):** Freestanding native units (including `--os=none --profile=kernel`) may declare architecture-specific per-hart pointer accessors (`() -> U64` for `*_get` and `(U64) -> Unit` for `*_set`): `per_hart_tp_get`/`per_hart_tp_set` (`mv a0, tp` / `mv tp, a0`) and `per_hart_sscratch_get`/`per_hart_sscratch_set` (`csrrs a0, sscratch, zero` / `csrrw zero, sscratch, a0`) on RV64; `per_hart_gs_get`/`per_hart_gs_set` (`movq %gs:0, %rax` / `movq %rdi, %gs:0`) and `per_hart_fs_get`/`per_hart_fs_set` (`movq %fs:0, %rax` / `movq %rdi, %fs:0`) on x86-64; and `per_hart_tpidr_el0_get`/`per_hart_tpidr_el0_set` and `per_hart_tpidr_el1_get`/`per_hart_tpidr_el1_set` (`mrs`/`msr`) on AArch64. Declarations for a mismatched architecture or Wasm fail compile-time validation.
- **Profile capacity intrinsics (`dew.raw`):** Freestanding units on any target (native or Wasm) may declare zero-argument `() -> U32` intrinsics `config_max_specializations`, `config_max_scratch_slots`, and `config_max_recursion_depth`, which fold directly into compile-time `U32` constants reflecting the resolved profile defaults and `--max-*` overrides. The virtual read-only `#feature(custom_caps == "true")` predicate is `"true"` whenever `max_scratch_slots != 256` or `max_recursion_depth != 256`.
- **Bulk memory:**
  - *Native:* `memcpy` requires non-overlapping spans; `memmove` handles either direction of overlap; `memset` truncates the fill byte and supports zeroing. A zero count performs no memory access.
  - *Wasm:* Uses bulk-memory range checks (including zero-length offsets at the end of memory). `move` handles overlap within runtime memory (memory 0); `fill` writes runtime memory; `copy_from_application` and `copy_to_application` encode distinct memory indices in `memory.copy` destination/source order; `application_load8` and `application_store8` explicitly select memory 1. Both memories start at 1 page; `*_size` and `*_grow` return page counts (`*_grow` returns all-ones on failure and leaves memory unchanged). Releasing a scratch allocation makes its page reusable.
- **Traps:** `hardware_trap` emits an illegal instruction on x86-64, a breakpoint instruction on AArch64 and RV64, or `unreachable` on Wasm, with no language diagnostic contract. In contrast, the checked runtime's `dd_numeric_trap` writes the exact diagnostic message (including trailing newline) to stderr and terminates with exit status `70`.
- **Runtime UTF-8 SIMD / SWAR selector:** The production Dew runtime builds with `-Dvectors_enabled=true` by default; pass `-Dvectors_enabled=false` for the SWAR path. The SIMD path adapts [JSON-AS's wide-block string classification](https://github.com/JairusSW/json-as/blob/c8910f03bff5f1b5b58b8dcb9f1258444190ee09/assembly/deserialize/simd/string.ts#L298) to UTF-8 checked byte views, while the SWAR path scans eight byte slots at once. Both validate boundary-crossing sequences without reading past the view.

---

## Atomics and Waits

The native atomic primitives in `dew.raw` provide:
- `U32` relaxed and acquire loads; `U32` relaxed and release stores.
- `U64` acquire loads and release stores.
- `U32` acquire/release exchanges.
- Strong `U32` compare-and-exchange with acquire success and at least relaxed failure.

Exchange and CAS return the observed value. CAS retries an unsuccessful store-conditional and returns immediately when the comparison fails. Memory orderings are encoded in the operation names; unsupported combinations fail signature validation.

- **ISA lowering (helper-free, no support library):**
  - *x86-64:* Naturally aligned scalar transfers, locked exchange, and locked CAS.
  - *AArch64:* Baseline acquire/release instructions and load/store-exclusive loops without LSE.
  - *RV64:* Word or doubleword loads/stores with fences for ordering, and the `A` extension for exchange and CAS (named in emitted ELF attributes when used).
- **Thread synchronization and waits:**
  - *Linux:* Workers publish results with a release store and wake a private futex; waiters pass the expected old word into the kernel and recheck after wakeup. Join loads the kernel-cleared TID (`CHILD_CLEARTID`) with acquire ordering and retries after interrupted waits, changed values, or spurious wakes. The kernel clears and wakes the shared futex on child exit; the stack and its 64 KiB guard are reclaimed only after that clear. A terminal wait error exits while the stack is still live.
  - *macOS & Windows:* Use pthread or Win32 join and check the publication word under a mutex or SRW lock before condition waits, rechecking after spurious wakeups.
  - *Wasm:* Remains serial with no shared-memory or atomic wait support.

---

## Per-Hart Freestanding Scratch Context

Multi-hart / SMP freestanding kernels (`--os=none --profile=kernel`) have no OS TLS, `mmap`, or worker pool, so sharing a single global `dd_checked_state` across CPUs is unsound. Dewdrop provides a configurable per-hart context anchor selected at compile time via `--per-hart=<mode>` that binds each hart's activation scratch slots and bounded recursion-depth counter to its own caller-owned context buffer with zero global mutable state.

### Anchor Modes (`--per-hart=<mode>`)

| Mode | Target | Read lowering | Write lowering | Notes |
| --- | --- | --- | --- | --- |
| `--per-hart=tp` | RV64 | `mv a0, tp` (`0x00020513`) | `mv tp, a0` (`0x00050213`) | Default RV64 kernel per-hart register; `tp` (`x4`) is never allocated by RV64 codegen. |
| `--per-hart=sscratch` | RV64 | `csrrs a0, sscratch, zero` (`0x14002573`) | `csrrw zero, sscratch, a0` (`0x14051073`) | S-mode supervisor scratch CSR (`0x140`); requires S-mode privilege at runtime. |
| `--per-hart=gs` | x86-64 | `movq %gs:0, %rax` | `movq %rdi, %gs:0` | Kernel per-CPU GS segment slot at offset `0`; boot code initializes `IA32_GS_BASE` (`0xC0000101`) or `arch_prctl(ARCH_SET_GS)` to a writable per-CPU area. (Not for Windows userspace where `%gs:0` is OS-owned TEB/NT_TIB.) |
| `--per-hart=fs` | x86-64 | `movq %fs:0, %rax` | `movq %rdi, %fs:0` | FS segment slot at offset `0`; boot code initializes `IA32_FS_BASE` (`0xC0000100`) or `arch_prctl(ARCH_SET_FS)`. |
| `--per-hart=tpidr_el0` | AArch64 | `mrs x0, tpidr_el0` (`0xd53bd040`) | `msr tpidr_el0, x0` (`0xd51bd040`) | EL0/EL1 thread ID register. |
| `--per-hart=tpidr_el1` | AArch64 | `mrs x0, tpidr_el1` (`0xd538d080`) | `msr tpidr_el1, x0` (`0xd518d080`) | EL1 privileged thread ID register. |
| `--per-hart=hook` | Any native | `extern "dew.platform"` `ddf_per_hart_context_get() -> U64` | `extern "dew.platform"` `ddf_per_hart_context_set(U64) -> Unit` | Custom BSP / hypervisor platform hook; only these two platform symbols remain undefined in the object. |

### Freestanding Kernel Module (`runtime/foundation/per_hart_scratch.dew`)

Compile `runtime/foundation/per_hart_scratch.dew` directly into a `--os=none --profile=kernel --per-hart=<mode>` build (zero `dd_*` symbols, zero `UND` symbols outside `hook` mode, zero FP/SIMD instructions, zero dynamic allocation):

- **Binary-compatible context layout:** Uses the same header and 32-byte slot offsets as [`runtime/checked/layout.md`](../runtime/checked/layout.md):
  - `+0`: `U32` `scratch_top` (LIFO activation scratch watermark)
  - `+8`: `U32` `recur_depth` (bounded recursion depth `0..max_recursion_depth`, default `256`)
  - `+48`: `U64` `owner_key` (self-anchor validation tag equal to the context base address)
  - `+384..415`: per-hart geometry metadata (`slot_limit`, `inline_bytes`, `hart_id`, `data_offset`, `total_bytes`) stored in the unused checked-header gap so full contexts remain layout-compatible with `runtime/checked/`
  - `+512`: `slot_limit` 32-byte scratch slot descriptors followed by 64-byte-aligned inline buffers
- **Two sizing tiers:**
  - *Compact kernel context* (`4096 <= total_bytes < ddf_hart_full_context_bytes()`, e.g., one 4 KiB page per hart): allocates `floor((total_bytes - 512) / 96)` rounded down to an even count (or `max_scratch_slots` if odd and aligned storage fits), capped at `max_scratch_slots` (default `256`), of 64-byte-aligned inline slots (16 `U32` words or 64 bytes each; 36 slots in 4 KiB under the default `256` cap).
  - *Full checked-layout context* (`total_bytes >= ddf_hart_full_context_bytes()`, `107008` bytes at default `256` slots, or `369152` when also hosting arena slots): `max_scratch_slots` scratch slots with tiered inline buffers (`min(max_scratch_slots, 64) × 1024 B` and `max(0, max_scratch_slots - 64) × 128 B`). `ddf_hart_recur_limit()` and `ddf_hart_full_context_bytes()` expose the compiled recursion cap and full-tier byte threshold.
- **Lifecycle, SMP, and trap/ISR re-entrancy:**
  - `ddf_hart_context_init(context, total_bytes, hart_id) -> Bool` validates 64-byte alignment, non-null base, minimum size (`>= 4096`), and no address wraparound, zeroes the context, and writes geometry metadata without mutating the calling hart's anchor (so the boot hart can initialize all secondary harts before booting them).
  - `ddf_hart_context_bind(context) -> U64` validates `context` (or accepts `0` to unbind), writes the hardware anchor, and returns the previous anchor pointer so nested trap/ISR handlers can save the interrupted context, bind a distinct ISR-local scratch context, run, verify `ddf_hart_check_balanced()`, and restore the previous context before returning. Trap/ISR handlers **must** bind a distinct ISR context (or mask interrupts) rather than re-entering an interrupted hart's active scratch context.
  - Activation scratch operations (`ddf_hart_mark`, `ddf_hart_restore`, `ddf_hart_scratch_alloc`, `ddf_hart_scratch_alloc_bytes`, `ddf_hart_scratch_push32`/`get32`/`set32`, `ddf_hart_scratch_push8`/`get8`, `ddf_hart_scratch_len`/`cap`/`data`) and recursion accounting (`ddf_hart_recur_enter`, `ddf_hart_recur_leave`, `ddf_hart_recur_depth`, `ddf_hart_check_balanced`) validate the bound anchor and recompute slot buffer addresses from validated bounds, executing `hardware_trap` on any violation.

### Opt-In Checked Runtime Integration (`runtime/checked/`)

When `--per-hart=<mode>` is omitted, all default Linux, macOS, Windows, and Wasm checked-runtime builds remain byte-for-byte unchanged with zero overhead. When `--per-hart=<mode>` is explicitly supplied (with `tasks_enabled != "true"`):

- `runtime/checked/lifecycle.dew` resolves `checked_context()` and `checked_context_or_zero()` directly from the per-hart anchor instead of `dd_checked_state`, trapping with reason `19` if unbound or misaligned, and exports `dd_per_hart_bind(context) -> Address` (enforcing 64-byte alignment) and `dd_per_hart_current() -> Address`. If `-Dtasks_enabled=true` is also set, the task executor takes precedence (including owner-thread-only `dd_callback` permits).
- `runtime/checked/linux.dew` disables the single-owner global slab cache (`use_owner_scratch() == false`, `checked_finish_scratch` no-op) so concurrent harts never race on `dd_checked_state + LINUX_CONTEXT_BYTES`.
- **Host ownership contract:** Opt-in `--per-hart=<mode>` in `runtime/checked/` is intended for custom multi-hart hosts that own `_start` and bind 64-byte-aligned 369,152-byte zeroed contexts via `dd_per_hart_bind` (not standard Linux `entries.S`/`dd_main` binaries where `%fs:0`/`tp`/`tpidr_el0` holds the Linux TLS TCB). Do not combine `--per-hart=<mode>` with single-hart `-Dbench_stats=true`, and pass one of the exact mode strings above (`tp`, `sscratch`, `gs`, `fs`, `tpidr_el0`, `tpidr_el1`, `hook`).

### RV64 OpenSBI Boot Shim & Sv39 "Hello Kernel" Reference

For end-to-end bare-metal RV64 S-mode kernels combining `--os=none --profile=kernel`, `--per-hart=tp`, S-mode CSR/Sv39 intrinsics, and `dewlink --os none --text-base 0x80200000`:

- **Boot & trap-entry shim:** [`boot/rv64_sbi_entry.S`](../boot/rv64_sbi_entry.S) places `_start` in `.text.boot` (strictly `0x80200000`), preserves OpenSBI `a0`/`a1`, zeroes `[__bss_start, __bss_end)`, aligns `sp` to 16 bytes from `__stack_top`, installs a 4-byte-aligned direct-mode `stvec` trap vector (`_rv64_trap_entry`) saving all 16 caller-saved GPRs + `sstatus` before calling `k_trap_handler(scause, sepc, stval) -> U64` and returning via `sret`, and exposes `sbi_ecall(arg0, arg1, arg2, fid, eid) -> I64`.
- **Sv39/OpenSBI reference fixture:** [`fixtures/kernel/rv64_sbi_hello.dew`](../fixtures/kernel/rv64_sbi_hello.dew) boots under OpenSBI, prints its banner via DBCN (`EID=0x4442434E`) with legacy console fallback (`EID=0x01`), initializes and binds compact per-hart + ISR scratch contexts via `runtime/foundation/per_hart_scratch.dew`, activates Sv39 (`satp` `MODE=8`) with 1 GiB identity-mapped gigapages (`V|R|W|X|A|D`), self-tests `stvec` via `ebreak`, and shuts down cleanly via SBI SRST (`EID=0x53525354`, `FID=0`).
- **Build, QEMU `virt`, and StarFive VisionFive 2 U-Boot TFTP instructions:** See [`boot/README.md`](../boot/README.md). Verified automatically by `just check-native-memory`.

---

## Profile-Configurable Bounded Capacities

Checked userspace keeps **256** as the exact default for generic routine specializations, activation scratch slots, and recursion depth so default binaries, runtime ABI, and self-hosted compiler artifacts remain 100% byte-identical. Target profiles and explicit `-D` build flags override these caps cleanly with compile-time validation (invalid, zero, negative, non-numeric, or out-of-range values fail immediately with exit status `2`):

| Flag / Profile | `max_specializations` (`1..65536`) | `max_scratch_slots` (`1..4096`) | `max_recursion_depth` (`1..65536`) | Notes |
| --- | ---: | ---: | ---: | --- |
| Default / `--profile=checked` | `256` | `256` | `256` | Standard checked userspace ABI (`369152`-byte context, 8-bit handle + 24-bit generation). |
| `--profile=kernel` | `256` | `256` | `256` | Bare-metal freestanding + no-SIMD profile; combine with `--max-*` to tighten or expand per-hart caps. |
| `--profile=compact` | `256` | `64` | `64` | Reduced-footprint profile (`338432`-byte checked context; all 64 scratch slots in the 1024 B inline tier). |
| `--profile=large` | `1024` | `1024` | `1024` | Expanded-capacity profile (`492032`-byte checked context; 12-bit handle + 20-bit generation). |
| `--max-specializations=N` | `N` | *(profile)* | *(profile)* | Compile-time cap on concrete generic routine specializations per module. |
| `--max-scratch-slots=N` | *(profile)* | `N` | *(profile)* | Synchronizes runtime slot limit, reference handle mask (`8` bits for `<=256`, `12` bits for `257..4096`), inline tiers, `dd_checked_state` BSS size, task activation size, and Wasm context pages. |
| `--max-recursion-depth=N` | *(profile)* | *(profile)* | `N` | Synchronizes native inline recursion fast paths (`x86_64`, `aarch64`, `riscv64`), `dd_recur_enter`, and `ddf_hart_recur_enter`. |

### Compiler, Runtime, and Linker Synchronization

- **Zero drift on default builds:** When `max_scratch_slots == 256` and `max_recursion_depth == 256`, no metadata section is emitted, `dewlink` reads `storage_sizes.checked_state_bytes` from `runtime/manifest.json`, and all emitted code and storage match the baseline byte for byte.
- **Automatic `.dew.caps` / `"dew.caps"` propagation:** When a checked build overrides `max_scratch_slots` or `max_recursion_depth`, the compiler emits a 12-byte metadata section (`.dew.caps` with `SHF_EXCLUDE` in ELF64 objects; custom section `"dew.caps"` in core Wasm modules) carrying magic `"DCAP"` LE plus the two `U32` caps.
- **Strict mismatch rejection:** `dewlink` (`link_native.dew`, `link_desktop.dew`, `link_wasm.dew`, `link_wasm_js.dew`) and the Python linkers (`scripts/link_wasm.py`, `scripts/link_wasm_js.py`) automatically adopt the object's `.dew.caps` when compiling the checked runtime and sizing `dd_checked_state`, and **fail loudly at link time** if explicit linker `-D` cap flags or multiple input objects disagree.
- **Lexical scratch reclamation & static loop lint:** `scratch { ... }` blocks emit an `OP_SCRATCH_MARK` / `OP_SCRATCH_RESTORE` pair that reclaims all inner temporary allocations in `O(1)` LIFO on block exit while enforcing non-escape statically at compile time. Pass `--warn-loop-alloc` to warn on loops with unreclaimed per-iteration scratch allocations before they can hit trap `70` at runtime.

---

## Runtime Platform Contract

Dewdrop's checked runtime owns root layout and extents, scratch and aggregate lifetimes, callback permits, code leases, trap messages, and staged output. Platform bindings provide the low-level OS services below.

### Core Platform Services

| Service | Contract |
| --- | --- |
| Reserve memory (`dd_os_reserve`) | Reserve a zero-filled, 64 KiB-granular region as data or future code. The address must remain stable through commit and use. The matching release (`dd_os_release`) returns the entire reservation to the platform. |
| Commit memory (`dd_os_commit`) | Make an aligned subrange of a reservation accessible for reading and writing. Code preparation uses this service before publication. |
| Publish code (`dd_os_publish`) | Synchronize the instruction cache where necessary and transition prepared code from writable to executable. The runtime publishes each reservation once and keeps it alive while leased. |
| Write (`dd_os_write`) | Write an entire byte span to stdout or stderr, retrying partial writes and interruptions (`-4` normalized EINTR). Report failure if the span cannot be written. |
| Exit (`dd_os_exit`) | Terminate the process with the supplied status. Runtime traps exit with status `70`. |
| Spawn probe | Run one callback on a foreign thread and wait for completion so the checker can verify callback permits cannot cross threads. Supplies its own foreign thread independently of the scoped task executor. |

Native startup supplies `argc`/`argv` and establishes per-thread identity (`dd_os_thread_key`) for the callback gate. Linux provides its own `_start`, uses `arch_prctl` on x86-64 to install the owner thread key, uses `riscv_flush_icache` on RV64 so published code stays valid across CPU migration, and keeps its foreign-thread probe in the checker. Buffer copies, zeroing, integer formatting, profile validation, and compiler passes live outside platform files.

In Wasm, reservation and commit are bounded linear-memory operations, native code publication is unavailable, and the standard command profile is single-threaded. Any host exposing an embedder callback owns its own thread and reentrancy boundary.

### Native Scoped Task Executor

On Linux (`x86_64`, `aarch64`, `riscv64`) and desktop (`macos-x86_64`, `macos-aarch64`, `windows-x86_64`, `windows-aarch64`), the runtime starts background workers on the first `spawn`:

- **Pool geometry & inline fallback:** Background workers (**2 by default**, configurable up to **16** via `DEW_TASK_WORKERS`, with a 64 KiB auxiliary page mapped on demand for workers 2–15; see [Native Scoped Task Storage](../runtime/checked/tasks-layout.md)) reuse **1 MiB** native stacks and a bounded queue of **16 pending jobs**. The calling thread executes a new task inline when the queue or the pool of **64 task records** fills. A `join` can claim a queued child before waiting.
- **OS primitives & teardown:** Linux uses guarded stack mappings and futexes; macOS uses pthreads and Windows uses Win32 threads (both with OS-provided stack guards and condition variables). At command exit, the owner verifies all task records are reclaimed and joins all background workers.
- **Checked-context isolation:** Each active task gets its own checked scratch and aggregate arena, reused across completed tasks on the same thread. An inline join preserves the parent's context and forwards the caller's recursion depth. Callback permits remain bound to the command owner. The compiler restricts tasks to scalar inputs/outputs and checks the call graph for forbidden foreign calls.
- **Tuning and verification:**
  - Set `DEW_TASK_WORKERS` to `0`–`16` (default `2`; `0` runs all tasks inline) and `DEW_TASK_QUEUE` to `1`–`16`.
  - Run `just check-scoped-tasks` (with `requirements-check.txt`) to exercise worker scheduling, desktop cross-linking, and WASI serial semantics (`SELF_HOST_PLATFORM` selects a desktop host compiler; QEMU runs Linux AArch64; `WINE` launches Windows x86-64 probes).
  - Run `build/dew bench` on task benchmarks to measure direct calls, inline tasks, and worker-pool scheduling.

### OS and Wasm Platform Contracts

#### Linux

Linux reuses freestanding startup, VM, TLS, and code-publication assembly (`runtime/linux/`). System calls return negative errno in the result register:
- **x86-64:** syscall number in `eax`; arguments in `rdi`, `rsi`, `rdx`, `r10` (4th ABI arg moved from `rcx`), `r8`, `r9`; clobbers `rcx`, `r11`.
- **AArch64:** syscall number in `x8`; arguments in `x0`–`x5`.
- **RV64:** syscall number in `a7`; arguments in `a0`–`a5`.

Clone adapters prepare the child stack before invoking `clone` and terminate the child with the thread exit syscall. References: [Linux x86-64 syscall table](https://github.com/torvalds/linux/blob/master/arch/x86/entry/syscalls/syscall_64.tbl), [Linux generic syscall table](https://github.com/torvalds/linux/blob/master/include/uapi/asm-generic/unistd.h).

| System call | x86-64 | AArch64 and RV64 |
| --- | ---: | ---: |
| `mmap` / `mprotect` / `munmap` | 9 / 10 / 11 | 222 / 226 / 215 |
| `madvise` / `write` / `exit_group` | 28 / 1 / 231 | 233 / 64 / 94 |
| `openat` / `close` / `lseek` / `pread64` | 257 / 3 / 8 / 17 | 56 / 57 / 62 / 67 |
| `clock_gettime` / `getrandom` | 228 / 318 | 113 / 278 |
| `socket` / `bind` / `getsockname` / `listen` | 41 / 49 / 51 / 50 | 198 / 200 / 204 / 201 |
| `connect` / `accept4` / `sendto` / `recvfrom` | 42 / 288 / 44 / 45 | 203 / 242 / 206 / 207 |
| `clone` / `futex` / `exit` (thread) | 56 / 202 / 60 | 220 / 98 / 93 |

Linux behavioral invariants:
- Anonymous reserve and commit keep mappings stable and initially zeroed using 64 KiB allocation granularity. Native scratch resize preserves the old mapping on failure and copies the live prefix on relocation. `MADV_DONTNEED` discards private anonymous pages while retaining the reservation.
- Read loops retry `EINTR`, accept EOF, and bound partial progress by the requested range; zero-progress nonempty writes fail; file owners close descriptors exactly once.
- TCP loopback uses a 16-byte IPv4 `sockaddr` (plus IPv6 support in `stdlib/sockets.dew`) and sends with `MSG_NOSIGNAL`.
- Code publication seals mappings RX and executes AArch64 cache maintenance or RV64 `riscv_flush_icache` with process scope so instruction fetch stays synchronized across CPU migration. References: [Linux RV64 instruction synchronization](https://docs.kernel.org/arch/riscv/cmodx.html), [Arm AAPCS64](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst), [RISC-V psABI](https://github.com/riscv-non-isa/riscv-elf-psabi-doc).
- **Compiler-host slab policy & `--prove` W^X JIT (`runtime/checked/`, `runtime/driver/parallel.dew`):** Linux `compiler_host == "true"` builds use a tuned slab policy (16 KiB minimum slab, 1.25× growth above 1 MiB, `MADV_NOHUGEPAGE` at >= 2 MiB, 5 size classes 8–128 KiB with retention caps 4/2/1/0). For `--prove` workloads on Linux compiler hosts, `runtime/driver/parallel.dew` exports `ds_compiler_proof_jit_arch()` and `ds_compiler_proof_jit_exec(code, code_bytes, io)` enforcing `code_bytes <= 65536` and strict W^X (`reserve -> commit(RW) -> memcpy -> publish(RX) -> call -> release`).

#### macOS and Windows

- **macOS:** Uses `libSystem` and pthreads with OS-provided stacks (minimum deployment target macOS 12). SDK checks verify size and alignment limits for the opaque condition and mutex records in the raw context. Code reservations use `MAP_JIT`; publication uses per-thread JIT write protection when available and synchronizes the instruction cache. Fixed-argument scalar calls follow the Apple platform ABI, and `open` needs no optional mode argument. References: [Apple ARM64 ABI](https://developer.apple.com/documentation/xcode/writing-arm64-code-for-apple-platforms), [Apple JIT guidance](https://developer.apple.com/documentation/apple-silicon/porting-just-in-time-compilers-to-apple-silicon).
- **Windows:** Uses `kernel32.dll` and Win32 virtual memory, files, streams, and threads (`VirtualProtect` + `FlushInstructionCache` for code publication). Because Dew x86-64 code uses the System V ABI on Windows, foreign Win32 and Winsock2 calls route through ABI thunks (`runtime/foundation/windows_abi.S` and `runtime/checked/windows_net_abi.S`) that translate to the Microsoft x64 calling convention, allocate 32 bytes of shadow space, preserve `RDI`, `RSI`, and `XMM6–15` in callbacks, and carry unwind info for adapter frames. AArch64 fixed integer signatures follow the Windows ARM64 register order, including the 7th `CreateFileW` argument. General Windows stack probes and cross-language unwinding through Dew frames are not emitted (stack frames remain small). The UTF-16 command-line tokenizer handles image-path quoting, whitespace, empty tokens, and backslash parity to produce a NUL-terminated WTF-8 argument vector; file paths convert via `MultiByteToWideChar` with strict UTF-8 before calling `CreateFileW`. References: [Microsoft x64 ABI](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention), [Microsoft ARM64 ABI](https://learn.microsoft.com/en-us/cpp/build/arm64-windows-abi-conventions), [CreateThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createthread), [VirtualProtect](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect).

#### Wasm Host Profiles

Linked Wasm commands export a no-result `_start` to the host and expose runtime memory as memory 0. The Dew write loop uses a `wasm32` iovec and result cell in memory 0:
- **WASI Preview 1:** Adapter maps host `EINTR` to a retry; a WAT adapter narrows the 9-argument `path_open`; Dew obtains arguments, locates a directory preopen, bounds file size, reads positionally, and calls clock/entropy APIs.
- **Facet 0.1:** Adapter preserves multi-value stream discovery and write results (`i64` count + `i32` error).
- **WASI 0.2 & Component Sockets:** `--wasi2` emits pure adapter-free WASI 0.2 command components with native FS, streams, clocks, and IPv4/IPv6 TCP + UDP. For Preview 1 component socket bridging, the socket adapter takes 5 scalar arguments and expands IPv4 start operations to the 15 canonical ABI arguments; Dew ties stream list allocation to a lent span, clears the loan after reading, and drops acquired pollables, streams, sockets, and network handles.
- **Wasm runtime fast paths (`runtime/checked/wasm.dew`, `wasm_js.dew`, `runtime/driver/artifact.dew`):** Memory 0 offset `44` holds the active owner checked-context pointer (non-zero iff unpoisoned) for branchless inline fast paths (`wasm_opt.dew`), scratch bin selection uses `clz`-based power-of-two sizing (`scratch_bin_index`), and Wasm compiler builds stage output through a 64 KiB artifact buffer (`65536` bytes vs. `3072` on native).

References: [Wasm multi-memory encoding](https://webassembly.github.io/multi-memory/core/binary/instructions.html), [WASI Preview 1](https://github.com/WebAssembly/WASI/tree/main/legacy/preview1), [Component Canonical ABI](https://github.com/WebAssembly/component-model/blob/main/design/mvp/CanonicalABI.md), [Facet 0.1 specification](https://github.com/jtenner/facet-spec/blob/becd879ae05c9b44d107ba0fb31c24f43fb521c8/SPEC.md).

---

## Linking Commands and Target Capabilities

```sh
mise install
just self-host
build/dewdrop-dew --target=x86_64 fixtures/scalars.dew > build/scalars.o
build/dewlink build/scalars.o -o build/scalars --os linux --target x86_64
build/dewdrop-dew --target=wasm32-wasi fixtures/scalars.dew > build/scalars.wasm
python3 scripts/link_wasm.py build/scalars.wasm build/scalars-wasi.wasm
wasmtime build/scalars-wasi.wasm
```

- **Native targets (`dewlink`):** Supports `linux-x86_64`, `linux-aarch64`, `linux-riscv64`, `macos-x86_64`, `macos-aarch64`, `windows-x86_64`, and `windows-aarch64`.
  - *Linux static & host TLS:* Executables link statically with zero libc and no dynamic interpreter unless `stdlib/tls.dew` (`ds_tls_*`) is referenced or `--host-tls` is passed, which links the host OpenSSL provider automatically.
  - *RISC-V RV64:* Default builds target scalar **RV64GC + Zba + Zbb** (StarFive VisionFive 2 / JH7110 / RVA22) with zero RVV 1.0 instructions; pass `--no-zba` and/or `--no-zbb` for pure RV64GC without bitmanip instructions, or `--rvv` for VLEN-agnostic RVV 1.0 auto-vectorization of counted scalar loops.
  - *Desktop stdlib parity & on-demand Winsock2:* Native macOS and Windows checked runtimes provide full stdlib parity for console streams, files/FS (`stdlib/files.dew`, `stdlib/fs.dew`), clocks (`stdlib/time.dew`), CLI args/env/cwd (`stdlib/args.dew`, `stdlib/env.dew`), child processes (`stdlib/process.dew`), and IPv4/IPv6 TCP/UDP/DNS networking (`stdlib/net.dew`, `stdlib/sockets.dew`, `stdlib/http.dew`). On Windows, `ws2_32.dll` (`runtime/checked/net_windows.dew`, `windows_net_abi.S`) is linked **on demand** only when `ds_tcp_*`, `ds_net_*`, or `ds_http_*` symbols are referenced, keeping non-network binaries strictly `kernel32.dll`-only. Host TLS (`stdlib/tls.dew`) is Linux-only; macOS and Windows link `tls_unsupported.dew` (`tls_supported() == false`).
  - *Desktop release archives:* macOS and Windows release archives ship 100% compiled native Dew binaries (`dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`; `.exe` on Windows) plus `runtime/`, `stdlib/` (74 modules including 11 pure-Dew C99 `libc_*` modules + `stdlib/libc/include/`), and `LICENSE`—with zero Python or Node.js wrappers (Linux `x86_64`/`aarch64` archives additionally include `dewpkg`).
- **WebAssembly targets (`scripts/link_wasm.py`, `scripts/link_wasm_js.py`):**
  - `link_wasm.py` composes application and runtime via WABT and Binaryen: defaults to WASI Preview 1, auto-selects Facet 0.1 for Facet-only imports (`--facet` explicit), or emits a pure adapter-free WASI 0.2 command component with `--wasi2`.
  - `dew build --target=wasm-js` (`scripts/link_wasm_js.py`) emits JavaScript/TypeScript ESM bundles (`.wasm` + `.mjs` + `.d.ts`).
- **Compiler driver:** The self-hosted Dew compiler (`self_host/`) uses the freestanding Dew driver in `runtime/driver/` and reproduces its own Wasm and native artifacts byte for byte across self-rebuilds.
- **Link audit gates:** `just check` and `just check-cross` verify Linux ELFs have no program interpreter or dynamic dependencies; `just check-wasm-runtime` runs golden output and trap paths under Wasmtime; `just check-desktop` audits macOS/Windows imports and runs fixtures natively or under `WINE`.

---

## Runtime Component Inventory

All 12 runtime subsystems completed migration from the historical Zig reference (`90ead0f9`–`b8fc8235`) to **Production Dew** with zero Zig dependency. The table below maps each subsystem to its implementation layers (**A** compiler, **B** platform/ABI adapter, **C** Dew runtime, **U** unavailable), normative ABI/memory contract, and verification coverage.

| Subsystem (original reference) | Required behavior | Layers | Targets | ABI and memory contract | Verification |
| --- | --- | --- | --- | --- | --- |
| Checked lifecycle & entry (`checked.zig`, `checked_serial.zig`, `bridge.S`) | Initialize owner, choose command entry, install options, detect leaked scratch/depth/code, flush output, shut down | B startup/bridge, C command lifecycle | Native and Wasm | Native entry gets `argc`/`argv` and thread key; Wasm calls no-result `_start`; entry table is per executable | Cross, runtime, desktop, checker probes |
| Bulk memory & byte order (`@memcpy`, `@memset`, `memmove`, `readInt`/`writeInt`) | Load/store packed fields and bytes; copy and zero spans with overlap rules | A scalar memory & Wasm bulk memory, C native bulk ops | All | Native addresses and Wasm memory offsets are distinct; packed accesses may be unaligned | Offset/overlap probes, disassembly, symbol audit |
| Static storage & globals (Zig globals, static strings, stack buffers) | Store roots, slots, pools, arguments, file windows, scratch metadata, diagnostics | A symbol addresses / raw storage, B assembler data/address adapters | All | Exact sizes, explicit alignment, zero-fill, read-only constants; checked aggregates keep existing representation | Section, relocation, alignment, init, concurrency checks |
| Checked handles & arenas (`dd_reserve`, `dd_array*`, `dd_{object,copy,region,replace,ref_*,view_*}`) | Pin roots, track capacities, copy checked objects, validate reference generations and bounds | C checked handles and arena policy | All | Preserve `dd_*` names, slot generations, checked handles, arena ownership | Reference, array, borrow, scratch tests |
| Scratch lifecycle (`dd_mark`, `dd_restore`, allocation/growth) | Restore logical extent and recycle per-context storage | C arenas over B mapping or Wasm growth | All | Native relocation copies live prefix; Wasm linear memory grows and blocks are reused | Scratch reuse, failure, cleanup tests |
| Traps & recursion (numeric traps, assertions, exponentiation, alignment/recursion hooks) | Preserve exact messages, exit status, recursion depth limits | A integer ops, B bridge, C guard diagnostics & recursion policy | All | Language traps write diagnostic to stderr and exit `70`; hardware faults are separate | Exact diagnostic/status & artifact dependency checks |
| Callbacks & code leases (`dd_{enter,leave,callback,depth}`, `dd_code_*`) | Validate callback ownership and reentrancy, lease published code, reject stale handles | A function addresses/calls, B bridge & foreign probe, C checked policy | Native (Wasm serial callback gate; executable memory **U**) | Callback ABI and owner thread are independent of task pool; code must be published before execution and pinned by lease | Foreign-import, stale-lease, reentrancy, foreign-thread probes |
| Linux platform (`platform.zig`, `linux/*.S`) | Thread identity, reserve/commit/publish/release, write, exit, `argc`/`envp` | B raw syscalls & startup, C full-write loop | Linux x86-64, AArch64, RV64 | Raw kernel results include negative errno; RV64 publication uses `riscv_flush_icache` with process scope | Freestanding ELF, native & QEMU execution |
| Linux tasks (`tasks_linux.zig`, clone/futex) | Guarded stack, worker TLS & TID, block/wake, reclaim on join | B clone child-entry & futex, C worker lifetime | Linux x86-64, AArch64, RV64 | Main and workers install thread identity; `CHILD_CLEARTID` uses shared wake, process queue uses private futex | Join, concurrent spawn, teardown, scheduling probes |
| Task atomics (`tasks.zig`) | Owner/worker keys, lock exchange/CAS, phase, queue count, shutdown | A relaxed/acquire loads, relaxed/release stores, U32 exchange & strong CAS; C queue policy | Native task targets; Wasm serial | Naturally aligned `U32`/`U64` words; atomicity separate from wait/wake | Instruction selection, contention, reclamation probes |
| macOS platform (`macos/platform.zig`) | Darwin startup, `mmap`/`mprotect`/`munmap`, `MAP_JIT`, per-thread JIT state, pthread lifecycle, synchronized wait, `getenv`, `errno` | B `libSystem` & SDK-verified opaque records, C memory & worker policy | macOS x86-64, AArch64 | `MAP_FAILED` is all ones; return pthread errors directly; Apple ABI stack/variadic rules apply | SDK compile/link, import audit, native Apple execution |
| macOS compiler I/O (`macos/compiler_io.zig`) | Open, close, seek, `pread`, distinguish `EINTR` | B `libSystem` calls, C file handling | macOS x86-64, AArch64 | No stdio shim; Darwin AArch64 variadic `open` uses ABI-compatible declaration/adapter | Seekable compiler input, failure, cross-host checks |
| Windows platform (`windows/platform.zig`, `kernel32`) | Startup, output, virtual memory & code publication, thread identity, create/join, wait/wake, environment | B `kernel32` with system-ABI adapters, C ownership & worker policy | Windows x86-64, AArch64 | Check `NULL` and `INVALID_HANDLE_VALUE`; x86-64 Dew uses SysV, Win32 uses MS x64 with caller shadow space | SDK link, DLL audit, stack-arg & callback probes |
| Windows args & UTF (`Args.Iterator.Windows`, UTF routines) | Windows command-line quoting, UTF-16 to WTF-8/UTF-8, source path UTF-8 to UTF-16 | C argument parsing & allocation, B `kernel32` UTF conversion | Windows | Preserve empty args, backslashes, quotes, NUL termination, invalid-UTF failure; storage lives through command | Quoting & Unicode regression corpus on Windows |
| Windows compiler I/O (`windows/compiler_io.zig`) | `CreateFileW`, `ReadFile`, `GetFileSizeEx`, seek, close | B Win32 ABI calls, C file handling | Windows x86-64 compiler host (Windows AArch64 driver **U**) | 7 args to `CreateFileW`, borrowed stdin, owned files, serialized seek/read | Native compiler file path & failure/cleanup tests |
| Compiler driver (`compiler_host.zig`, `compiler_options.zig`, `compiler_wasi.zig`) | CLI flags, source list, 4/32 KiB sliding windows, scanning, artifact staging | C option/scanner/cache/output policy over B file/command bindings | Native hosts, WASI Preview 1 | `dh_*` services; seekable input, bounded `U32` offsets, short reads/EOF, output atomicity contract | Fixed-point, byte-identical comparison, multi-file & EOF probes |
| Wasm runtime platform (`wasm/platform.zig`, root/command WAT) | Root grow/clear/copy, runtime scratch reuse, host output, exit | A concrete memory indices, B host import & root dispatch, C scratch bins | WASI and Facet | Host reads command memory 0; root clear operates in root memory, root copy writes to runtime memory; failed grow returns all ones | Import/export signature, memory ID, copy-direction validation |
| Wasm compiler input (`wasm/compiler_input.zig`) | Read args, enumerate preopens, open/size/positioned read/close | B WITX signatures, C preopen & compiler I/O policy | WASI Preview 1 | WASI errno values are positive; records and iovec use `wasm32` layouts | Wasmtime preopen, input & failure probes |
| Facet adapter (`wasm/facet.wat`) | Multi-result stream discovery/write and exit | B retained WAT adapter | Facet 0.1 | stdio exports return two `i32` values; write returns `i64` count and `i32` error | Facet host signature & command tests |
| Stdlib files & FS (`stdlib/files.zig`) | Bounded reads/writes, path checking, rollback on failure | B file calls/records, C retry/progress/cleanup | Linux, macOS, Windows, WASI | Retry `EINTR`, EOF ends reads, zero write fails, close once; preserve logical byte-array extent on failure | File, interrupted/partial I/O & rollback tests |
| Stdlib clocks (`stdlib/time.zig`) | Realtime and monotonic clocks, ISO-8601 formatting | B `clock_gettime` / `clock_time_get` / OS clocks, C overflow & formatting | Linux, macOS, Windows, WASI | Signed realtime seconds and bounded nanoseconds; preserve error sentinels | Time limit & formatting tests |
| Stdlib random (`stdlib/random.dew`) | Fill random bytes | B host entropy, C chunking & error policy | All supported host profiles | Preserve short-progress and host-error behavior of each profile | Stdlib random probes |
| Stdlib networking (`stdlib/net.zig`, `linux_tcp.zig`) | Create/connect/listen/accept, port discovery, send/recv, close, DNS via local hosts/resolver | B socket syscalls/Winsock2/BSD sockets, C descriptor table, DNS & retry policy | Linux, macOS, Windows (on-demand `ws2_32.dll`) | `sockaddr` storage and byte order, errno, close on failed transfers, `SIGPIPE` avoidance (`MSG_NOSIGNAL`) | Loopback TCP/UDP & resolver fixtures |
| Stdlib WASI sockets (`stdlib/wasi_tcp.zig`, WIT/adapter) | Canonical ABI flattening, resource drops, poll/retry, stream reads/writes | B fixed wrappers for long signatures (or pure `--wasi2`), C resource state & constrained `cabi_realloc` | WASI 0.2 component/socket integration | `start-connect`/`start-bind` need 15 flattened args; return areas and `cabi_realloc` use runtime memory | Core signature audit & component socket checks |
| Stdlib parsers & codecs (`http.zig`, `url.zig`, `json.zig`, `bytes.zig`, `codecs.zig`) | HTTP/1.1 framing, URL validation, JSON escapes/scanner, UTF-8, hex/Base64 | C Dew algorithms over checked byte views (`ds_*`) | All targets (HTTP transport on Linux, macOS, Windows, WASI) | Preserve failure sentinels, bounds, output limits, and allocation rollback | Stdlib HTTP, JSON, URL, bytes, codecs & bounds fixtures |
| Helper-free codegen & linkers (former Zig compiler-rt/libc helpers) | Compiler-generated memory ops, register support, platform linking without Zig | A helper-free emission, B explicit link tools & SDK inputs | All | Reject unlisted undefined dependencies; Windows stack probes needed before large frames | ELF/PE/Mach-O/Wasm audit & clean no-Zig builds |
| Native executable memory / wait-wake on Wasm | Fail explicitly outside supported execution model | **U** | WASI, component, Facet | No native threads, executable pages, or OS handles in linear memory | Negative capability tests |

---

## Build, Target Support Matrix, and Verification

### Current Target Support Matrix

Since the original Zig-to-Dew migration checkpoint (`90ead0f9`–`b8fc8235`), Dewdrop has added first-class self-hosted **Linux RV64** (`riscv64` / `riscv64-fp16` with scalar RV64GC default, opt-in `--rvv` RVV 1.0, and scoped tasks), **`wasm32-js`** ESM bundles, pure adapter-free **WASI 0.2** (`--wasi2`), **host TLS 1.3** (`stdlib/tls.dew` on Linux), full desktop stdlib I/O/FS/process/networking parity on macOS and Windows, and up to **32 function parameters**.

| Target | Emission | Link format | Execution | Production runtime & stdlib | Compiler driver & packaging |
| --- | --- | --- | --- | --- | --- |
| Linux x86-64 | ELF64 | Static ELF (no libc; OpenSSL optional for TLS) | Native | Checked, stdlib, sockets, TLS, callbacks/code leases, native tasks | Self-hosted driver, rebuild & fixed point, native package |
| Linux AArch64 | ELF64 | Static ELF (no libc; OpenSSL optional for TLS) | Native CI & QEMU | Checked, stdlib, sockets, TLS, callbacks/code leases, native tasks | Self-hosted driver, parity, native package |
| Linux RV64 | ELF64 | Static ELF (no libc; RV64GC default / `--rvv`) | Native & QEMU | Checked, foundation, stdlib, scoped tasks, cross-target probes | Self-hosted driver & native build support |
| macOS x86-64 | ELF64 -> Mach-O | Native SDK (`libSystem`) | Native CI | Foundation, checked, full non-TLS stdlib, native tasks | Native compiler, `dewbug`/`dewdis`, parity, package |
| macOS AArch64 | ELF64 -> Mach-O | Native SDK (`libSystem`) | Native CI | Foundation, checked, full non-TLS stdlib, native tasks | Native compiler, `dewbug`/`dewdis`, parity, package |
| Windows x86-64 | ELF64 -> COFF | `kernel32.dll` (+ on-demand `ws2_32.dll`) | Native CI | Foundation, checked, full non-TLS stdlib, native tasks | Native compiler, `dewbug`/`dewdis`, parity, package |
| Windows AArch64 | ELF64 -> COFF | `kernel32.dll` (+ on-demand `ws2_32.dll`) | Native CI | Foundation, checked, full non-TLS stdlib, native tasks | Compiler driver unsupported |
| Wasm WASI Preview 1 | Core Wasm | Command module | Wasmtime | Checked, SIMD/SWAR UTF-8, stdlib, serial tasks | WASI compiler, positional I/O, rebuild, parity, package |
| Wasm WASI 0.2 (`--wasi2`) | Core Wasm | Pure WASI 0.2 component (or P1 socket adapter) | Wasmtime | Native FS, streams, clocks, IPv4/IPv6 TCP + UDP, resource drops | Component build & loopback verification |
| Wasm Facet 0.1 | Core Wasm | Linked module + Facet WAT adapter | Facet host / Wasmtime | Exact imports, multi-result host adapter, distinct memories, checked command | Linked module tested |
| Wasm JS (`wasm32-js`) | Core Wasm + `DEWJS01` | `.wasm` + `.mjs` + `.d.ts` ESM bundle | Node.js / Browser | Typed ESM exports and runtime shim | `dew build --target=wasm-js` & `just check-wasm-js` |

### Foundation and Production Runtime Verification Commands

- **Freestanding foundation suite:**
  - `just check-foundation` (runs `scripts/check_foundation.py` with Python `requirements-check.txt`, Clang, LLD, `readelf`, WABT, Binaryen, and Wasmtime; uses a fresh temp tree by default).
  - Key flags: `--dew-compiler build/dewdrop-dew`, `--output DIR`, `--require-no-zig`, `--require-emulators` (QEMU for non-host Linux arches), `--desktop TARGETS...` (uses `llvm-dlltool` + checked-in `kernel32` import list for Windows), `--macos-sdk PATH`, `--wasi-adapter PATH` (requires `wasm-tools`), and `--verify-desktop TARGET ARTIFACTS` (links macOS SDK objects or runs Windows `.exe`, exercising worker lifecycle twice, scratch growth, code publication, Unicode file input, and error exit statuses).
  - Covers freestanding source rejection, memory widths, signed/float bit patterns, overlap/zero-length ops, storage addresses, failed allocation/growth, Linux trap output & exit `70`, EOF/EINTR/partial/zero-progress writes, native code publication, thread join, and Wasm hardware/bounds faults.
- **Checked runtime suite:**
  - `just check-checked-runtime --require-emulators` (pass `--dew build/dewdrop-dew` to compile runtime sources with the Dew front end). Exercises golden root output, trap status/text, native stats, growable-array lifetimes, UTF-8 ranges, and audits final ELFs for zero undefined symbols and dynamic dependencies.
  - Linkers select a custom runtime compiler via `--runtime-dew COMPILER`.
- **Full clean Linux build & verification sequence (zero Zig):**

```bash
just self-host
just check
just check-encoders
just check-cross
just check-wasm-runtime
just check-desktop
just check-foreign-imports
just check-scoped-tasks
just check-stdlib-modules --check-wasi-compiler
just check-checked-runtime --require-emulators --dew build/dewdrop-dew
python3 scripts/check_wasi_socket_abi.py --dew build/dewdrop-dew
just check-self-host-native-rebuild
just release-linux
python3 scripts/package_release.py build/dewdrop-dew-stripped build/dewdrop-linux-x86_64.tar.gz
python3 scripts/package_release.py build/self-rebuild/dewdrop.wasi.wasm build/dewdrop-wasm32-wasi.tar.gz --wasi
```

Set `DEW_WASI_SOCKETS_ADAPTER` to the pinned Preview 1 command adapter when running the Preview 1 component-socket test. Historical migration CI evidence (all 8 desktop foundation jobs and clean no-Zig release verification): [foundation desktop CI (`39f5fc7c`)](https://github.com/jtenner/dewdrop/actions/runs/46538930030), [compiler & release CI](https://github.com/jtenner/dewdrop/actions/runs/46548232426), and [foundation & native runtime CI](https://github.com/jtenner/dewdrop/actions/runs/46548232428).

---

## Performance Measurements

> **Self-build scaling & current budget:** For the historical 40-file self-build timings (~102 ms Wasm / ~107 ms x86-64, 1,984 KiB RSS, measured 2026-12-02) and synthetic scaling up to 16,384 routines, see [`docs/retained-tape-scaling.md`](retained-tape-scaling.md#full-compiler-self-build-2026-12-02). For the current 98-file compiler's live compile-time and peak-RSS gate, run `just check-compile-budget` (`scripts/check_compile_budget.py`).

The tables below preserve the Linux x86-64 Zig-to-Dew runtime migration checkpoint (`90ead0f9`–`b8fc8235`) measured on an AMD Ryzen 7 8845HS. Each compiler sample built the complete multi-file self-host source to Wasm with byte-identical output across 7 alternating pinned-core runs after 2 warmups.

### Initial Checkpoint vs. Zig Reference

| Runtime | Compiler wall time (median) | Sample range | Peak RSS observed |
| --- | ---: | ---: | ---: |
| Zig reference (`90ead0f9`) | 100.42 ms | 100.24–104.03 ms | 1.57 MiB |
| Production Dew checkpoint | 227.37 ms | 226.90–230.10 ms | 1.64 MiB |

### Optimized Release Checkpoint (`b8fc8235`)

After batching row appends, packing retained tapes in the Dew driver, and reducing scalar register traffic (`just release-linux`), both the frozen reference source and the current source reproduced the Zig reference's output byte for byte:

| Input and compiler | Median wall time | Sample range | Peak RSS observed |
| --- | ---: | ---: | ---: |
| Frozen source, Zig reference | 100.69 ms | 100.30–102.43 ms | 1,642,496 bytes |
| Frozen source, Dew release | 128.62 ms | 127.04–131.88 ms | 1,900,544 bytes |
| Current source, Zig reference | 99.79 ms | 99.66–102.45 ms | 1,638,400 bytes |
| Current source, Dew release | 126.02 ms | 125.79–126.59 ms | 1,900,544 bytes |
| Current source, Dew-rebuilt compiler | 215.19 ms | 214.47–222.83 ms | 1,900,544 bytes |

The Linux x86-64 release budgets are **150 ms median wall time** and **2,000,000 bytes peak RSS**. The release binary met both budgets; the Dew-rebuilt compiler passed fixed-point and peak-RSS checks while exceeding the wall-time budget due to simpler self-hosted native emission (tracked in [`docs/tape-optimization-todo.md`](tape-optimization-todo.md)).

To measure the current source on a pinned core after `just release-linux` (prints elapsed nanoseconds and peak RSS in bytes to stderr):

```bash
cc -O2 scripts/measure_process.c -o build/measure-process
mapfile -t dewdrop_sources < <(sed 's|^|self_host/|' self_host/sources.txt)
taskset -c 8 build/measure-process build/dewdrop-dew-stripped \
    --target=wasm32-wasi "${dewdrop_sources[@]}" > build/timed.wasm
```

### Module Port Microbenchmarks (Paired Release Configurations)

| Workload | Zig median | Dew median | Zig / Dew peak RSS |
| --- | ---: | ---: | ---: |
| Task, 8,192 steps, 1 worker | 9.47 µs | 9.09 µs | — |
| Task, 8,192 steps, 2 workers | 9.15 µs | 9.36 µs | — |
| JSON parse & compact, 100 × 600 objects | 65.25 ms | 115.63 ms | 724 / 700 KiB |
| Base64 encode, 30 × 64 KiB | 15.17 ms | 11.55 ms | 924 / 704 KiB |
| Base64 decode, 30 × 64 KiB | 10.11 ms | 12.06 ms | 732 / 704 KiB |
| Hex encode, 30 × 64 KiB | 17.68 ms | 14.85 ms | 960 / 796 KiB |
| Hex decode, 30 × 64 KiB | 9.29 ms | 7.44 ms | 704 / 704 KiB |

JSON samples ranged from 63.3–66.8 ms (Zig) and 114.0–117.5 ms (Dew). Task results used 5 paired samples; the scheduling-sensitive zero-work task benchmark measured `0.46 / 0.30 µs` (Zig) vs. `0.56 / 0.58 µs` (Dew) for 1 / 2 workers.
