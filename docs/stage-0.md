# Dewdrop Stage 0 contract

> **Historical document:** This contract describes the retired Goose Stage-0 bootstrap profile (archived at tag `bootstrap-goose-final` after `v0.1.0`). Today Dewdrop is 100% self-hosted (`self_host/`), defaults to `x86-64-v3` (AVX2/FMA/BMI), and links static zero-libc Linux binaries via `dewlink`/LLD with zero Zig and zero Goose. For current behavior, see [`docs/self-host.md`](self-host.md), [`docs/runtime.md`](runtime.md), and [`docs/dew-syntax.md`](dew-syntax.md).

The first profile targets the checked workload in [hard_slice.dw](../fixtures/hard_slice.dw). Upstream Goose builds the compiler. The compiler indexes declarations, constructs SSA directly, and emits a Linux x86-64 ELF object or a memory32 Wasm module. The hard slice shares one source file and one byte fixture.

## Target profiles

| Operation | Linux x86-64 System V | Wasmtime memory32 |
| --- | --- | --- |
| Integer ABI | Up to six integer registers, an integer in EAX on return, 16-byte call-site alignment | Up to six i32 parameters and one i32 result |
| Exact records | Little-endian stores and loads through a checked native address | Little-endian loads and stores with a fixed memory index |
| Independent tape growth | One bounded virtual mapping per root, committed in 64 KiB steps | One bounded memory per root, grown in 64 KiB pages |
| Temporary storage | Per-invocation contiguous array scratch and native call frames | One private scratch memory and Wasm call frames |
| Foreign calls | System V symbols with a `dh_` prefix; exported Dewdrop functions use `dw_` | `host` function imports and typed exports |
| Code pages and assembly | One trusted, typed stub per context, RW then RX; execution lease and System V bridge | Compile-time rejection when a native code operation is active |
| Threads and shared storage | Absent from the guest profile | Absent from the guest profile |
| Trap | Process exits with status 70, discarding the active context | Embedding poisons the instance context and refuses reuse |

The CPU baseline is base x86-64. The ELF emitter writes machine instructions, section tables, symbols, and PC-relative relocations. The checker uses GCC and GNU BFD ld to link the libc-free runtime with `--build-id=none`. Dewdrop builds the shared runtime logic from freestanding Dew sources. The verified toolchain uses GNU Binutils 2.47. LLVM objdump independently decodes the object. WABT validates and disassembles the module. Wasmtime 39.0.0 executes it and calls into the same instance through a real host import with multi-memory enabled.

## Original hard-slice grammar and scalar operations

The [Dew source compatibility profile](dew-syntax.md) extends this historical grammar with newline-delimited source, structs, enums, and other language forms. The original hard-slice rules below describe the fixture.

The lexer pulls tokens from the in-memory source and holds only the previous token, the current token, and one lookahead token. During the declaration pass, it scans for balanced braces and records function bodies as byte ranges. This scan also skips inactive target branches. The body pass streams each range again, including when it compiles a generic specialization. Names retain source offsets, and diagnostics recover line and column from those offsets. There is no speculative parse. Function calls can refer to later functions. Layout declarations precede their uses in signatures and roots. Lexical comments start with `//`.

```text
record Name(size, alignment) { field: u8|u16|u32 @ offset; ... }
struct Name { field: Array; }
root name: ExactRecord[capacity];
[export|callback] fn name(parameter: Type, ...) -> Type { statements }
extern [callback] fn name(parameter: Type, ...) -> Type;

Type       = u32 | bool | Array | DynamicStructName
statements = let / var binding, assignment, expression statement, if / else,
             while, break, continue, return, const if native / else
expression = decimal u32, Boolean, local, call, parenthesized expression,
             dynamic member access, binary arithmetic or comparison
```

A function declares its complete signature and returns on every reachable path. Foreign signatures use scalar types. A callback returns u32. Source cannot invoke a callback directly. The original fixture uses monomorphic functions and no recursion. Comparisons and shifts have explicit precedence and no generic-angle-bracket ambiguity. The checker exercises nested branches, a shift, comparison boundaries, forward calls, break/continue, cyclic edge copies, and invalid syntax with source locations.

Arithmetic `+`, `-`, and `*` wraps at 32 bits. `&` performs bitwise AND. Shifts mask the count to five bits. Direct ordering is unsigned. `signed_less(a, b)` compares the same 32-bit patterns as two's-complement signed integers. Conditions require a Boolean. Arguments, operands, and append fields evaluate left to right. Native capability selection uses `const if native`. The inactive body must be balanced and is skipped structurally. Full syntax checking of inactive bodies is deferred.

## Layout, ownership, and calls

| Operation | Contract and success case | Failure |
| --- | --- | --- |
| Exact record | Positive stride at most 64 KiB. Power-of-two alignment divides stride. Each declared field uses one, two, or four bytes at its explicit offset. Padding starts at zero. Packed integer fields may be unaligned. Node and Fact each use a 16-byte stride. | Overlapping or out-of-extent fields and invalid alignment fail before emission. A value that does not fit its stored width traps before allocating its record. |
| Tape | An append-only static root has one element layout and a declared capacity. The profile accepts up to eight roots and 32 pages per root. `append(root, ...fields)` returns the next zero-based u32 ID. `length`, `load`, and `emit` select storage by the root. `emit` serializes one fully initialized record. | Used count is checked before indexing or growing. Extent arithmetic is widened. An ID or capacity failure traps before output is published. |
| Borrow | `borrow(root, id)` checks the ID and binds the root in the borrow's type. `read(reference, field)` uses that root. Growth preserves the identity of the element. The native backend keeps the address private and scoped to the instruction. | Returning a borrow, declaring a borrowed parameter or result, or sending it to another agent fails before emission. |
| Array | An `Array` is a private activation handle. `array`, `array_push`, `array_get`, and `array_set` operate on bounded u32 arrays. The scratch extent has 64 slots of 256 elements. Local bindings can alias the same handle during the activation. The one-member aggregate `Result(array)` and its `.data` member use the same private handle. | Array exhaustion, scratch exhaustion, and invalid indices trap. No source operation turns a handle into an integer or stores one in a tape record. |
| By-value call | Evaluate all arguments, then clone each dynamic argument. The called function owns its private copy for the call. It can edit the copy while the caller's array retains the old contents. | Type and arity mismatches fail before emission. Cloning traps on scratch exhaustion. |
| Dynamic result | The caller allocates a destination before the call's argument copies and the callee's mark. A hidden ABI argument carries its handle. The callee copies its initialized result into that destination, restores its own mark, and returns. The caller then discards the argument copies. `a = transform(a)` replaces the binding after its old input has served all reads. | Private results reserve one of the six ABI parameter positions. Dynamic results or parameters at foreign boundaries are rejected. Scratch never rewinds past a surviving destination. |

`assert` traps on false and otherwise returns 1. `depth` returns the active host frame count. `size`, `align`, and `offset` produce metadata constants. Array and root lifetimes follow their context and activation. The current profile provides no individual array deallocation, array shrink, movable references, raw memory, or implicit GC. Alternate bounded extents inside a smaller memory set, segmented storage, and relocation are future storage experiments.

## Host entry and code publication

Before a foreign call, the compiler opens a host frame and records the declaration's permission. A marked frame permits one synchronous callback on the owning thread. The entry gate consumes the permission and checks it before reading Dewdrop private state. Unmarked, idle, wrong-thread, and replayed entries return `u32.max` without entering the body. A nested marked foreign call opens its own frame. A callback restores only its activation's scratch mark on return, so both nested callback growth and caller destinations remain live. The native reference host probes the real wrong-thread case. The Wasm host confines use of its store to its owning thread and checks that condition at reentry. Hosts are trusted and may reacquire a Wasm memory view after growth. Foreign unwinding is outside this contract.

The native capability sequence is `code_alloc()`, `code_write_stub(page, bridge_entry, bias)`, `code_publish(page)`, `code_call(lease, value)`, `code_unlease(lease)`, and `code_release(page)`. The compiler checks the exact signature of the statically selected `bridge_entry`. The trusted stub encoder emits the fixed System V call template and the supplied u32 addend. Publication synchronizes the instruction cache, seals the mapping RX, and acquires the typed lease. A write or release attempt while leased returns 0. An invocation with a closed lease or a stale handle traps. Code handles are scoped to the context and cannot appear in function signatures or return as u32. The assembly harness verifies stack alignment and all six preserved integer registers across the call. A native trap never unwinds back through foreign frames. Both hosts stage serialized bytes until a successful top-level return. See the [platform contract](runtime.md#runtime-platform-contract) for Linux, desktop, WASI, and Facet bindings.

Future agents have private contexts and stacks. Only explicitly shared, recursively flat values and typed capabilities may cross. Ordinary references and capabilities containing private references cannot cross. Shared storage must stay live through blocked operations, atomic views must prove checked range and alignment, and cancellation must support wakeup and rechecking. These rules are part of the boundary contract. The current executable profiles reject shared storage and have no worker runtime.

## Compiler stage boundaries

The parser emits a function-local SSA tape directly. Its 16-byte nodes follow the opcode and three payload words of Slipstream’s Nitrous IR at `957ad10e0a6fdde26da40a526ff73e8f34c0dc6e`. Common operands fit in the node, and variable-length operands, SSA result IDs, and source offsets live in side arrays. Nodes and values keep stable indexes until the function has been verified and lowered.

Mutable bindings at joins and loop headers get stable phi slots. The verifier checks predecessor coverage, use dominance, types at calls and joins, and that record initialization stays inside its reserve-and-store sequence. The native machine layer assigns values within blocks to EBX or R12D when available. Cross-block values are kept in stable stack slots. Other virtual values reuse spill slots when their live intervals end. Native lowering encodes operations directly in block order. Wasm keeps eligible single-use values on the operand stack and reuses typed locals within blocks. Simple value diamonds lower to `select`. Other control flow uses a dispatcher when layout requires it.

After lowering each function, the compiler reuses its node, value, and block storage for the next body. Module-wide state includes signatures, the call graph, relocations, and encoded output. The recursion check runs over the call graph before the output file is written.

The IR represents null tests, trapping null and bounds checks, division checks, and assertions explicitly. Byte and record access use separate address nodes and width-specific loads and stores. Managed structs and ADTs use separate `ObjectAlloc`, `SlotLoad`, and `SlotStore` nodes with fixed word offsets for scalar fields and tags. Aggregate copies and dynamic array accesses use runtime calls. The verifier checks address and guard relationships before emission.

The folder keeps the verified tape and validates a separate lowering view before either backend consumes it. Literal bytes supply non-null, length, and in-range load facts. Repeated checks require the same captured values on every executable incoming path. At a join the checker can substitute one set of phi operands from its incoming edges. A block that defines a fresh value instance ends a backward proof for the old instance. Integer division can be dropped when its result is unused while its potentially failing checks stay in place. Root checks can reuse a successful reservation or an earlier check for the same ID. Consecutive stores into one reserved record share address formation. Private functions with a proven unchanged scratch top omit their frame bookkeeping, while entry validation and potentially trapping allocations stay in place.

Sparse conditional propagation tracks exact scalar bits, literal addresses, and non-null byte references. A block argument joins facts from executable predecessors. Widening a fact reschedules its users, including branches on loop backedges. The lowering view drops unreachable blocks, threads empty jumps, and uses fallthrough edges where layout permits. Wasm bodies with straight-line control flow need no dispatcher.

Exact block arguments and known call results can be emitted as immediates at their uses. A block argument with one common dominating input can reuse that value. Integer peepholes remove identity operations and lower unsigned division and remainder by powers of two to shifts and masks. Pure integer operations and identical typed constants can reuse a dominating definition. Known-bit analysis bounds indices derived from masks and shifts.

Liveness starts at effects and terminators in the resulting CFG. It drops unused pure work and whole cycles of dead block arguments, including their incoming copies. Allocation-site analysis tracks each eligible scratch object's field definitions separately. When all accesses use the original handle within one block, a typed load can reuse the preceding store's value. Unobserved words and their stores can disappear. Allocation and effectful initializers still execute. Shared type and record layouts retain their declared representation.

The module analysis streams one body at a time and retains scalar argument and return locations with bounded integer expression summaries. It propagates constants through private calls and joins, and widens conflicting inputs to unknown. Argument demand follows forwarding routines so their private signatures can lose transitively unused parameters. Public and foreign ABIs, receivers, and dynamic argument and result conventions retain their declared signatures. Calls with known results and computations supplying discarded arguments still perform their observable effects and checks.

The analysis pass validates every source body and collects module facts. The emission pass follows optimized calls from exports and callbacks, including the exported native bridge entry, and encodes each retained body as it visits it. Wasm function indices are resolved after reachability is known. Both passes hold one function tape at a time.

This contract leaves general ownership inference, shared atomics, guest collection services, configurable code placement, package tooling, and the Slipstream port to later stages. The current direct emitters use fixed scalar and composite representations. The native stub is the representative publication test, and the project has no runtime compiler for Dewdrop source.

## Slipstream reuse audit

Reviewed Slipstream revision `a6fadbd773` in the local checkout. No files in that checkout were modified.

| Candidate | Coupling and decision |
| --- | --- |
| `src/amd64.goose` | The byte, REX, ModR/M, and immediates routines are small and portable in concept. Their API takes the engine's `Writer`, which also carries runtime frame pins, raw operands, and offsets. Its label fixups use current JIT offsets. Dewdrop uses its own byte writer and ELF relocations. |
| `native/jit_linux_x86_64.S` | Allocation and RW-to-RX protection are relevant. The file also manages guest mappings and emits entry transitions against hard-coded runtime offsets and pinned registers. Dewdrop uses a small POSIX mapping service and an independent typed bridge. |
| `src/jit_platform.goose` and `native/host_linux_x86_64.S` | Several scalar helpers fit the platform ABI. The wider bridge suite passes Slipstream-specific slices, module state, and guest runtime pointers. Stage 1 checks the ABI with a scalar representative. |
| `native/facts_pages.S` | Its TLS, charge transfer, admission, and retained pool semantics are coupled to Slipstream's fact storage. The first Dewdrop tape uses a bounded per-root mapping. |

The golden fixture, grammar rejection examples, trap assertions, and measured results are exercised by `just check`. The report records the actual compiler revision, profile, tools, commands, and artifact fingerprints.
