# Freestanding Dew runtime foundation

The bootstrap and Dew-written compilers accept freestanding units. Their existing SSA and retained tape lower the unit directly to ELF or core Wasm. A standalone build can link those units using Clang, LLD, WABT, Binaryen, and the available SDK inputs. The normal checked application and compiler-host paths still use Zig.

The [dependency inventory](runtime-inventory.md) lists the existing runtime contracts, their proposed owners, and the evidence needed for a migration.

## Layers and initialization

| Layer | Responsibility |
| --- | --- |
| A · Compiler | Direct scalar memory operations, bit reinterpretation, atomic access, fixed-signature indirect calls, explicit host calls and hardware traps. Preserve machine stack frames, scalar ABI and observable effects. |
| B · Platform | Kernel and host ABI calls, data and function addresses, process/thread entry and stack switching, VM, output, file input, code publication and cleanup. The fixed assembly and WAT adapters own the register, data-section and ABI details. |
| C · Runtime | Byte ranges and movement, full writes, file reading, trap diagnostics, worker state and join, and serial Wasm page reuse. Checked root and handle policy, the task pool and the compiler driver continue to use their existing implementation. |

Native startup establishes a stack and thread identity before entering Dew. Static storage has loader lifetime. The native witness initializes its context before starting a worker and retains it until join. It reserves and commits mappings before storing to them, and publishes code before invocation. The Wasm command gets two initialized memories before invoking Dew. The first runtime page holds command records and free-list metadata. Returned scratch pages begin beyond that page. A future checked layer can initialize its roots, arenas and callbacks after these platform services are available.

## Compilation and effect contract

Put `freestanding;` at the start of the first source. It applies to all files in that invocation, including when the native compiler reads multiple source paths. The unit accepts scalar functions and type aliases. Checked record, aggregate, method and generic declarations are outside this profile. Raw bindings are reserved for marked units.

```dew
freestanding;
extern "dew.raw" {
    fn raw_load8(address: U64) -> U32 = "load8";
}
export fn dd_first_byte(address: U64) -> U32 { raw_load8(address) }
```

Native exposed definitions use their exact names. Private functions stay local. Native imports are declared in `dew.platform` and receive the Dew native ABI. Their exact symbol names refer to OS routines with a compatible ABI or to a fixed adapter. A unit cannot import a callable platform symbol that it exports. Native `dew.address` bindings use a zero-argument `U64` signature to take the address of a data or function symbol in the linked image. x86-64 uses PC32, AArch64 uses page and low-12 relocations, and RV64 uses PC-relative HI20/LO12 relocations with a local anchor. The desktop translator emits the Mach-O or COFF equivalents. Wasm imports use explicit host module and field names with the existing `std:wasi` and `std:facet` aliases. The managed `rt` and `host` namespaces are reserved. The desktop translator accepts freestanding objects separately and emits its application entry table only for the ordinary application path.

Both compilers omit implicit scratch marks, restores and foreign gates. They reject recursion accounting and inspect the body of every function for allocation, checked byte/handle operations, task services and guards that would call the language trap helper. This includes functions reached through private chains and unused bodies. A failed guard that was proven impossible before the Dew compiler builds its tape needs no trap dependency. The error identifies the dependency and source location. The Goose compiler points to the triggering token. The Dew compiler points to the declaration or body start for tape-level violations.

Raw memory, atomics, platform calls and indirect calls remain effectful calls in the SSA or tape until machine emission. Optimization keeps their ordering and retains even an unused load that may fault. The raw declaration is replaced with instructions and is absent from the emitted imports. Native link verification uses the exact set of platform leaf symbols for Linux and audits the final ELF for undefined symbols, dynamic dependencies and an interpreter. Platform adapter code promises the raw signature, memory effects, preserved registers, and freedom from managed runtime calls and nonlocal transfers. The caller of `call_u32` makes the same promise for the function address. Link manifests and review of the fixed adapters validate that boundary.

## Scalar storage and operations

| Representation | Contract |
| --- | --- |
| Native address | `U64` bits in the trusted unit. Zero denotes null. Address math wraps at 64 bits. The caller supplies live, accessible spans with no overflow and preserves ownership and synchronization. Invalid machine addresses may fault. |
| Wasm offset | `U32` byte offset relative to a concrete memory. Offset 0 is valid in both memories. Wrapping arithmetic follows ordinary U32 arithmetic. The engine checks the actual access range and traps on out-of-bounds memory instructions. |
| Function address | Native `U64` identifying a live entry with the declared scalar ABI. Executable mappings remain live through invocation. The fixed call takes one U32 and returns one U32. Foreign thread entry uses its fixed platform callback adapter. |
| OS handle | Opaque integer at the ABI width. Linux file descriptors are nonnegative 32-bit values. Linux syscall results are 64-bit words with negative errno encoded in two's complement. Windows pointer-sized handles require the API-specific NULL or all-ones test. WASI descriptors and component resources are 32-bit host handles. |
| Raw layout | Byte ranges plus explicit offsets and alignment. The native storage adapter defines zeroed context and constants in BSS and read-only data. Dew obtains their addresses through symbol relocations. For Wasm, reserved offsets hold raw records and data initialized by Dew. Locals and compiler spill frames use the normal machine stack. |

`load8/16/32/64` read little-endian bits. The first three results are U32 and the fourth is U64. `store8/16/32/64` take the corresponding word and truncate to the access width. Native x86-64 and AArch64 support unaligned ordinary memory accesses. The RV64 emitter assembles an unaligned access from naturally aligned bytes and restores its normal 32-bit register representation. Atomic addresses require natural alignment. Signed and floating interpretations use equal-width `i32_from_bits`, `i64_from_bits`, `f32_from_bits`, `f64_from_bits` and their inverse `*_bits`. A signed narrow load can sign-extend in Dew before reinterpreting the result. Floating loads and stores compose raw integer access with these bit casts and preserve payload bits.

`u32_div_nonzero` and `u32_rem_nonzero` take two U32 operands and return the unsigned quotient or remainder. Trusted callers must first establish that the divisor is nonzero. The checked runtime uses these operations after handling invalid inputs and signed-division overflow itself. They emit the target's integer instructions without inserting a managed numeric check. A zero divisor has no portable result or diagnostic under the raw contract.

Native `memcpy` requires separate spans. `memmove` handles either direction of overlap. `memset` truncates the byte and works for zeroing. A zero native count performs no access. Wasm uses the engine's bulk-memory range checks, including zero-length offsets at the end of memory. `move` handles overlap within runtime memory. `fill` writes runtime memory. `copy_from_application` and `copy_to_application` encode distinct indices in source and destination order as specified by `memory.copy`. `application_load8` and `application_store8` explicitly select memory 1. Both memories start at one page. `*_size` and `*_grow` return page counts. A failed grow returns all ones and leaves that memory unchanged. Releasing a scratch allocation makes its page reusable.

`hardware_trap` emits an illegal instruction on x86-64, a breakpoint instruction on AArch64 and RV64, or `unreachable` on Wasm. It has no language diagnostic contract. The Linux Dew `dd_numeric_trap` writes the existing messages to stderr, including the newline, and terminates with status 70.

## Atomics and waits

The native primitives provide U32 relaxed/acquire loads and relaxed/release stores, U64 acquire loads and release stores, U32 acquire/release exchanges, and strong U32 compare-and-exchange with acquire success and at least relaxed failure. Exchange and CAS return the observed value. CAS retries an unsuccessful store-conditional and returns immediately when the comparison fails. Memory orders are part of the operation names and other combinations fail signature validation.

x86-64 uses naturally aligned scalar transfers, locked exchange and locked CAS. AArch64 uses baseline acquire/release instructions and exclusive loops without LSE. RV64 uses word or doubleword loads/stores with fences for ordering and the A extension for exchange and CAS. The ELF attributes name that extension when the compiler emits the corresponding instructions. None of the sequences call a support library.

Linux workers publish their result with a release store and wake a private futex. Waiters pass the expected old word into the kernel and recheck after wakeup. Join loads the kernel-cleared TID with acquire ordering and retries after an interrupted wait, a changed value or a spurious wake. The kernel clears and wakes the shared futex on child exit. The stack and its 64 KiB guard are reclaimed only after that clear. A terminal wait error exits while the stack is still live. The desktop witness uses pthread or Win32 join and only accesses the result after synchronization. The checked task pool retains its existing, separate queue and shutdown contract. Wasm remains serial and has no shared-memory or atomic wait support.

## Platform contracts

### Linux

The foundation reuses the existing freestanding startup, VM, TLS and code publication assembly. System calls return negative errno in the result register. x86-64 puts the call number in eax and moves the fourth ABI argument from rcx to r10. The syscall uses rdi, rsi, rdx, r10, r8, r9 and clobbers rcx and r11. AArch64 uses x8 with x0–x5. RV64 uses a7 with a0–a5. The assembly clone adapters prepare a child stack before the syscall and terminate the child with the thread exit syscall. [Linux x86-64 syscall table](https://github.com/torvalds/linux/blob/master/arch/x86/entry/syscalls/syscall_64.tbl), [Linux generic syscall table](https://github.com/torvalds/linux/blob/master/include/uapi/asm-generic/unistd.h).

| System call | x86-64 | AArch64 and RV64 |
| --- | ---: | ---: |
| mmap / mprotect / munmap | 9 / 10 / 11 | 222 / 226 / 215 |
| madvise / write / exit_group | 28 / 1 / 231 | 233 / 64 / 94 |
| openat / close / lseek / pread64 | 257 / 3 / 8 / 17 | 56 / 57 / 62 / 67 |
| clock_gettime / getrandom | 228 / 318 | 113 / 278 |
| socket / bind / getsockname / listen | 41 / 49 / 51 / 50 | 198 / 200 / 204 / 201 |
| connect / accept4 / sendto / recvfrom | 42 / 288 / 44 / 45 | 203 / 242 / 206 / 207 |
| clone / futex / thread exit | 56 / 202 / 60 | 220 / 98 / 93, AArch64 worker only |

Anonymous reserve and commit leave the mapping stable and initially zeroed. The units use 64 KiB allocation sizes. A native scratch resize preserves the old mapping on failure and copies the live prefix when it moves. Linux `MADV_DONTNEED` discards private anonymous pages and leaves the reservation in place. Read loops retry EINTR, accept EOF, and bound partial progress by the requested range. A zero-progress nonempty write fails. File owners close their descriptors once. TCP loopback uses a 16-byte IPv4 sockaddr and sends with MSG_NOSIGNAL. Code publication uses RX protection, AArch64 cache maintenance, and RV64 `riscv_flush_icache` with process scope so instruction fetch remains synchronized across CPU migration. [Linux RV64 instruction synchronization](https://docs.kernel.org/arch/riscv/cmodx.html), [Arm procedure call standard](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst), [RISC-V psABI](https://github.com/riscv-non-isa/riscv-elf-psabi-doc).

### macOS and Windows

The macOS unit uses libSystem and pthreads with OS-provided stacks. Its SDK check verifies the size and alignment limits for the opaque condition and mutex records in the raw context. A code reservation uses MAP_JIT. Publication uses per-thread JIT write protection when available and synchronizes the instruction cache. The fixed-argument scalar calls follow the platform ABI, and the open call needs no optional mode argument. The SDK must provide libSystem and the JIT APIs. The test uses a macOS 12 minimum deployment target. [Apple ARM64 ABI](https://developer.apple.com/documentation/xcode/writing-arm64-code-for-apple-platforms), [Apple JIT guidance](https://developer.apple.com/documentation/apple-silicon/porting-just-in-time-compilers-to-apple-silicon).

The Windows unit uses kernel32 and Win32 virtual memory, files, streams and threads. The x86-64 adapter moves arguments from SysV registers to the Windows register and stack layout, allocates 32 bytes of shadow space and preserves RDI, RSI and XMM6–15 in callbacks. Its unwind information describes the adapter frames. The AArch64 fixed integer signatures use the platform register order, including the seventh CreateFileW argument. The witness uses small Dew stack frames. General Windows stack probes and cross-language unwinding through Dew frames remain absent. The UTF-16 tokenizer handles image-path quoting, whitespace, empty tokens and backslash parity, then writes a NUL-terminated WTF-8 argument vector. The file conversion entry uses MultiByteToWideChar with strict UTF-8 and passes the converted name to CreateFileW. The desktop workers check their publication word under a mutex or SRW lock before condition waits and recheck it after spurious wakeups. [Microsoft x64 ABI](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention), [Microsoft ARM64 ABI](https://learn.microsoft.com/en-us/cpp/build/arm64-windows-abi-conventions), [CreateThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createthread).

### Wasm host profiles

The linked command passes a no-result `_start` to the host and exposes runtime memory as memory 0. The Dew write loop uses a wasm32 iovec and result cell in that memory. The Preview 1 adapter maps host EINTR to a retry. The Facet adapter preserves its multi-value stream and write results. A WAT Preview 1 adapter narrows the nine-argument path_open. The Dew source path obtains command arguments, locates a directory preopen, bounds a file's size and reads it positionally. The witness also calls the clock and entropy APIs. The socket adapter takes five scalar arguments and expands both IPv4 start operations to the 15 canonical ABI arguments. The Dew socket code ties stream list allocation to a specific lent span, clears that loan after the read, and drops acquired pollables, streams, sockets and network handles. [Wasm multi-memory encoding](https://webassembly.github.io/multi-memory/core/binary/instructions.html), [WASI Preview 1](https://github.com/WebAssembly/WASI/tree/main/legacy/preview1), [Component canonical ABI](https://github.com/WebAssembly/component-model/blob/main/design/mvp/CanonicalABI.md), [Facet specification](https://github.com/jtenner/facet-spec/blob/becd879ae05c9b44d107ba0fb31c24f43fb521c8/SPEC.md).

## Build and verification

`just check-foundation` builds fresh objects from the Goose bootstrap. It uses Python with `requirements-check.txt`, Clang, LLD, readelf, WABT, Binaryen and Wasmtime. The default uses a fresh temporary tree and has no cache. `--output DIR` retains the complete test artifacts in a new directory. `--require-no-zig` also requires Zig absent from PATH and builds the bootstrap from source. `--require-emulators` requires QEMU for Linux architectures other than the host. `--desktop` accepts the four desktop targets and uses llvm-dlltool plus the checked-in kernel32 import list for Windows. `--macos-sdk` supplies the macOS SDK. `--wasi-adapter` selects a Preview 1 command adapter for the socket component test and additionally requires wasm-tools.

`scripts/check_foundation.py --dew-compiler build/dewdrop-dew` compiles the same witnesses with an existing native Dew compiler. Its native Linux compiler build still comes from `scripts/build_self_host.py` and uses Zig. CI builds the foundation artifacts from both compilers with a PATH without Zig. The `--verify-desktop TARGET ARTIFACTS` check links the translated objects against the runner's macOS SDK or runs the linked Windows executable. It exercises the worker lifecycle twice, scratch growth, code publication, and file input from a Unicode path. It checks exit status for missing or short files, missing or extra arguments, and an unset environment variable.

| Target | Bootstrap emission | Dew emission | Existing runtime and compiler driver | Foundation evidence |
| --- | --- | --- | --- | --- |
| Linux x86-64 | ELF64 | ELF64 | Checked and native tasks, native compiler driver | Both front ends compile and link, native execution |
| Linux AArch64 | ELF64 | ELF64 | Checked and native tasks, native compiler driver | Both compile and link, QEMU execution |
| Linux RV64 | ELF64 | Unavailable | Checked runtime from bootstrap objects, serial tasks, no native compiler driver | Bootstrap compile and link, QEMU execution |
| macOS x86-64 | ELF64 translated to Mach-O | Same | Checked and native tasks, compiler driver | Both compile and translate. SDK link and native execution passed in CI |
| macOS AArch64 | ELF64 translated to Mach-O | Same | Checked and native tasks, compiler driver | Both compile and translate. SDK link and native execution passed in CI |
| Windows x86-64 | ELF64 translated to COFF | Same | Checked and native tasks, compiler driver | Both compile and link. Local ABI and argument parser probes and native CI execution passed |
| Windows AArch64 | ELF64 translated to COFF | Same | Checked and native tasks, Windows AArch64 compiler driver unavailable | Both compile and link. Native execution passed in CI |
| Wasm Preview 1 | Core module | Core module | Checked serial runtime and WASI compiler driver | Both compile, link and execute with Wasmtime |
| Wasm Facet | Core module | Core module | Checked serial runtime, compiler driver unavailable | Both compile, link and execute with the existing Facet test host |
| Wasm component sockets | Core module plus adapters | Core module plus adapters | Checked serial socket integration, WASI compiler driver uses Preview 1 | Both compile, link, validate and run a WASI socket loopback exchange |

Both local runs exercised freestanding source rejection, memory widths and signed or floating bit patterns, overlap and zero-length operations, storage addresses, failed allocation and growth, Linux trap output and status, file EOF, native code publication, thread join, and Wasm hardware and bounds faults. The Wasm output tests exercise interrupted writes, partial writes and zero progress. Existing bootstrap parity, native and WASI self-rebuild, foreign imports, stdlib modules including HTTP and TCP, and scoped tasks also passed locally. All eight native desktop foundation jobs passed in [the CI run for `39f5fc7c`](https://github.com/jtenner/dewdrop/actions/runs/46538930030).

## Remaining migration

The normal linkers still build `runtime/checked.zig` or `checked_serial.zig`, the checked task executor and OS worker bindings, the desktop platform and compiler I/O shims, and the native or WASI compiler host. The standard library still pulls in the Zig JSON, bytes, file, time, codecs, URL, HTTP and network implementations. The ordinary build, compiler rebuild, runtime tests, release and packaging paths still use these products and Zig's link tools.

The standalone foundation witnesses cover platform calls and representative ownership and error paths. The checked reference and scratch identity algorithms, callback permits, code lease registry, task queue and context reclamation, staged compiler output and source buffering, and stdlib algorithms require their own migration. Remaining foundation work includes source declarations for raw data and fixed stack buffers, first-class raw pointer and layout types, broader typed indirect ABI declarations, and production integration of the platform bindings. RV64 self-host emission, Windows AArch64 compiler-driver support and Wasm threads are outside the current support matrix.
