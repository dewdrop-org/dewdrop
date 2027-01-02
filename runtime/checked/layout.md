# Checked runtime storage layout

The runtime keeps an independent zero-initialized context for each active
execution. These little-endian offsets belong to the trusted runtime and are
independent of the checked Dew aggregate layout.

| Context offset | Contents |
| --- | --- |
| 0, 4, 8, 12 | U32 scratch top, arena top, recursion depth, and callback depth |
| 16, 20, 24 | U32 code flags, U32 code generation, and U64 code address |
| 32, 40 | U64 staged output address and U32 bytes written |
| 48, 56 | U64 command thread key and U32 Wasm command entry flag |
| 64 | 32 one-byte callback permits |
| 96 | Per-activation clock result storage |
| 128 | Eight 32-byte roots |
| 384 | 32-byte per-hart geometry metadata (`slot_limit`, `inline_bytes`, `hart_id`, `data_offset`, `total_bytes`) |
| 416 | 64-byte per-activation native networking syscall scratch |
| 480 | 32-byte dummy slot |
| 512 | 256 scratch slots, each 32 bytes |
| 8704 | 256 arena slots, each 32 bytes |
| 16896 | 64 scratch buffers of 1024 bytes each (64-byte aligned; 256 U32 words or 960 bytes + 64B zeroed slack) |
| 82432 | 192 scratch buffers of 128 bytes each (64-byte aligned; 32 U32 words or 64 bytes + 64B zeroed slack) |
| 107008 | 256 arena buffers of 256 U32 words each |

A slot stores its U32 element/word length at offset 0, generation and flags at 4,
live identity at 8, element/word capacity at 12, zero-extended storage address at
16, and allocated extent in bytes at 24. The low 24 bits of the generation
word hold the generation. Bit 29 (`SLOT_BYTES`, `0x2000_0000`) marks compact
1-byte `Array<U8>` storage with a 64-byte aligned base and at least 64 bytes of
zeroed slack past `len` (`[len .. storage_bytes) == 0`; inline capacity is 960
for scratch handles 0..63 and 64 for 64..255; mapped capacity is `extent - 64`). Bit 30 records that it
has been observed and bit 31 allows growth. The live identity is the complement
of the high word of the public reference, or zero when the slot has no live
reference. Scratch restoration clears the live identity before releasing memory.
Reuse advances the generation before issuing a new reference. Mapped word-slot
capacity is the extent in words, saturated at the largest U32 length.

A root stores its U64 address at offset 0 and U32 count, stride, capacity,
committed bytes, and reserved bytes at offsets 8, 12, 16, 20, and 24.

The owner context ends at byte 369152 for the default 256-slot checked profile.
When `max_scratch_slots = S` (`1..4096`) is overridden via `-Dmax_scratch_slots=S`
or `-Dprofile=compact|large`, `arena_slots` begins at `512 + 32*S`, the
64-byte-aligned large inline tier (`min(S, 64) × 1024 B`) begins at
`align64(512 + 32*S + 8192)`, the small inline tier (`max(0, S - 64) × 128 B`)
follows immediately, and the 256 arena buffers (`262144 B`) finish the context.
Reference identities pack `(generation << 8) | handle` (24+8 bits) for `S <= 256`
and `(generation << 12) | handle` (20+12 bits) for `257 <= S <= 4096`. Linux and
macOS place per-class reusable scratch slab caches directly after that context.
Standard Linux and macOS executables (`compiler_host != "on"`) use a 16 KiB
minimum slab and an 8-class packed warm slab cache (16 KiB through 2 MiB, packed
slot bases `(0, 16, 21, 28, 32, 34, 36, 37)` with per-class retention caps
`(16, 5, 7, 4, 2, 2, 1, 1)` and U8 counts at offset `+304`, fitting in 320 bytes).
Linux compiler hosts (`compiler_host == "on"`) use a 16 KiB minimum slab, 1.25×
growth above 1 MiB, `MADV_NOHUGEPAGE` at >= 2 MiB, and five size classes (16 KiB
through 256 KiB, packed slot bases `(0, 24, 32, 38, 42)`, counts at offset `+352`,
and proof-JIT page metadata at `+372`/`+376`) with per-class retention caps of
`(24, 8, 6, 4, 2)` on both the owner and worker threads. macOS compiler hosts
(`compiler_host == "on"`) use a compact 4-class warm slab cache (16 KiB through
128 KiB, packed slot bases `(0, 16, 20, 22)` with caps `(16, 4, 2, 1)` and U32
counts at offset `+256`, fitting in 320 bytes). Wasm
addresses stored in this layout refer to the runtime memory. Application roots
use the linked root dispatch.

`messages.txt` is indexed by the diagnostic numbers in checked Dew.
Each fixed-width diagnostic record contains the prefixed, newline-terminated
message followed by zero padding.

On Wasm32 targets (`wasm32-wasi`, `wasm32-unknown`, `wasm32-js`), `checked_trap`
writes a 32-byte little-endian failure record at fixed offset `256` in runtime
memory 0 *before* invoking `debug_checked_fault`, writing stderr, calling
`proc_exit`/`trap_exit`, or executing `unreachable`:

| Memory 0 offset | Contents |
| --- | --- |
| 40 | U32 owner checked-context base address (`checked_owner_context()`) |
| 44 | U32 active owner checked-context pointer (non-zero iff `owner != 0` and unpoisoned; `0` otherwise) |
| 256 | U32 magic `0x54574544` (`"DEWT"` LE; `0` before any checked trap) |
| 260 | U32 latest checked-failure reason code (index into `messages.txt`) |
| 264 | U32 trap exit status (`70`) |
| 268 | U32 diagnostic message byte address in memory 0 |
| 272 | U32 diagnostic message byte length |
| 276 | U32 owner checked-context base address (`load32_at(40)`) |
| 280 | U32 checked-trap entry count |
| 284 | U32 first (root-cause) checked-failure reason code |
