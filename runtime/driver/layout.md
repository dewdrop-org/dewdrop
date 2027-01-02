# Compiler host storage

The driver uses byte offsets within a raw state record. Its first 24 bytes
hold the command options used by native checked entry. The construction
and mutation of this record belong to the compiler host.

| Offset | Contents |
| --- | --- |
| 0, 4 | U32 output target and OS identifiers |
| 8, 16 | U64 argument table address and count |
| 24, 28 | U32 additional source count and feature node count |
| 32, 40 | U64 additional source mapping and its extent |
| 48, 56 | U64 feature-node mapping and its extent |
| 64 | Inline source record for the first input |
| 96, 112 | Two 16-byte source window descriptors |
| 128, 132, 136 | U32 most recent window index, artifact position and write-failure bit |
| 140 | U32 resolved `max_specializations` cap (`1..65536`, default `256`) |
| 144 | 16-byte transient scratch shared by diagnostic number formatting (`STATE_NUM_SCRATCH`) and `--time-passes` monotonic clock reads (`STATE_TIME_SCRATCH`) |
| 160 | U64 workspace address |
| 168, 176 | U64 address and extent of the WASI-owned argument allocation |
| 184 | U32 WASI directory preopen |
| 192 | U32 entry/mode flags (low byte: 0 normal, 1 `--test`, 2 `--bench`; bit 8: `--dump-ir`; bit 9: `--guards`; bit 10: `--time-passes`; bit 11: `--time-passes=detail`; bit 12: `--time-passes=folded`; bit 13: `--verify-ir`; bit 14: `--verify-after-each-pass`; bit 15: `--tape-ir`; bit 16: `--prove`; bit 17: `--prove-only`; bit 18: `--prove-strict`; bit 19: `--validate-passes`; bit 20: `--prove-report=json`; bit 21: `--prove-c-ub`) |
| 196 | U32 resolved `max_scratch_slots` cap (`1..4096`, default `256`) |
| 200, 204 | U32 temporary POSIX and Windows debug source-prefix hash-table capacities (`STATE_DEBUG_POSIX_CAP`, `STATE_DEBUG_WIN_CAP`, used during `dh_debug_prepare_sources`) |
| 208 | 8-byte artifact/diagnostic chunk staging scratch (`STATE_CHUNK_SCRATCH`) |
| 216, 224 | U64 debug source-prefix map address and extent |
| 232 | U32 number of debug source-prefix maps |
| 236 | U32 debug profile and option-presence bits |
| 240..255 | U32[4] diagnostic detail slots 0..3 (`dh_compile_error_detail`) |
| 320, 328 | U64 debug source index address and extent |
| 336, 344 | U64 debug line-start index address and extent |
| 352, 360 | U64 debug UTF-16 adjustments address and extent |
| 368, 372 | U32 debug line and adjustment counts |
| 376 | U32 number of native debug bytes used |
| 384, 392 | U64 native debug buffer address and extent |
| 400, 404 | U32 current machine function start and end-address patch position |
| 408, 416, 424 | Temporary open-addressed module-name hash table address, extent, and count (16-byte slots `{name_ptr, name_len, module_id}`, released after option parsing) |
| 428 | U32 resolved `max_recursion_depth` cap (`1..65536`, default `256`) |
| 432, 440, 448 | `--time-passes` start timestamp (U64 ns), previous phase timestamp (U64 ns), and diagnostic detail slots 8..9 (`STATE_DIAG_DETAIL_2`, `448..455`) |
| 456 | U64 pointer to lazily allocated 512 KiB extra source-window LRU cache (`STATE_WINDOW_CACHE`; 16 KiB header holding 14 16-byte descriptors in page 0 followed by 14 32 KiB buffers, `0` when unused, `U64::MAX` after allocation failure) |
| 464 | U64 pointer to lazily allocated 4 KiB `--time-passes` detail/folded accumulator buffer (`0` when disabled or summary-only; `dh_options` is 576 bytes total; `runtime/driver/text.json` packs into a compact `U32[N]` offset table followed by contiguous NUL-terminated ASCII strings) |
| 496..511 | U32[4] diagnostic detail slots 4..7 (`dh_compile_error_detail`; slots 8..9 reuse `448..455` on fatal error exit) |
| 512, 516, 520 | U32 first-class compiler flag bits (`--verify-clobber`, `--warn-spills`, `--no-lifetime-window`, `--align-loops`, `--no-simd`, `--rvv`, `--no-zba`, `--no-zbb`), `--profile` enum (`0..4`), and `--per-hart` enum (`0..8`) |
| 524, 528, 536 | U32 `-D` define count, U64 `-D` define table mapping and extent (lower half: dense 32-byte entries `{name_ptr, name_len, val_len_and_eq_bit, val_ptr, name_hash, next_1based}`; upper half: `U32` hash-bucket heads for O(1) duplicate checks) |
| 544, 552, 560 | U64 synthesized `<defines>` Dew `const` source buffer, its scratch extent, and U32 byte length |
| 564 | U32 resolved `--proof-fuel` cap (`1..1048576`, default `16384`) |
| 568 | U64 pointer to lazily allocated synthetic K1 source buffer (`STATE_SYNTH_SRC_BUF`; 16-byte header `{extent: U64, len: U32, base: U32}` followed by contiguous UTF-8/ASCII payload bytes; `0` when unused) |

Each source record is 32 bytes. It stores the U64 descriptor at 0, U32 start
and end at 8 and 12, U64 path address at 16, U32 path size at 24, and a U32
flags word at 28 (lower 16 bits: prelude kind; upper 16 bits: module ID for
`dh_source_module_id`). On a native stdin source, the path size is zero. For
embedded preludes, descriptors -1 and -2 identify their static byte records;
`prelude_kind == 3` reads from `STATE_DEFINE_SRC_PTR`, `prelude_kind == 4`
synthesizes `"main"`, and `prelude_kind == 5` stores the byte offset within
`STATE_SYNTH_SRC_BUF + 16` at offset 0 (with K1 tag `49152` in upper 16 bits).

Each window descriptor stores its start and byte count as U32 at offsets 0
and 4, and the U64 backing address at offset 8. The workspace begins with
two 32 KiB source windows and then a 64 KiB artifact staging area. A window
used by a small non-first source reads at most 4 KiB. Current and previous
window positions are retained across files. On the first non-sequential miss
when the non-recent primary window is populated (`old.len != 0`) and
`STATE_WORKSPACE` is set, `source_window_miss` lazily allocates
`STATE_WINDOW_CACHE` (512 KiB, 64 KiB-multiple size) for 14 extra 32 KiB windows (16
total; 452 KiB max faulted on 4 KiB-page hosts, 464 KiB aligned on 16 KiB-page
hosts, 512 KiB on 64 KiB-page, Windows, and Wasm hosts). Hits and evictions swap
16-byte descriptors with the non-recent primary slot only, keeping
`STATE_WINDOW_0`, `STATE_WINDOW_1`, and `STATE_RECENT_WINDOW` (`0` or `1`) at
their fixed offsets. Allocation failure records `U64::MAX` so it is not retried,
and `release_extra_windows` restores primary backing pointers to `workspace`
before freeing the cache.

A feature node occupies 128 bytes. It stores its U32 key count at 0 and four
U32 child indexes at offsets 4 through 16. Its three keys begin at 32 and
have 32-byte strides. Each key has a U64 name address at 0, U32 name and value
lengths at 8 and 12, a U64 value address or scalar payload at 16, and a U32
value kind (`0 = String`, `1 = Bool`, `2 = I64`) at 24. Missing children use
U32.max. The root index plus one is at offset 188 in the state record.

Native storage uses loader zero-fill. On WASI, this record begins in the
reserved static part of the runtime memory. The compiler's text constants
are initialized by the linker with matching addresses. The lifetime of all
borrowed argument spans includes source opening, parsing, and final output.

A debug source-prefix map is two U64 addresses (old and new) followed by two
U32 byte lengths. The strings borrow the command arguments. Profile bits 0
and 1 encode none, line, or full. Bit 2 selects debug optimization and bit 3
requests runtime inspection. Bits 4 through 6 mark the three singleton
options as present so duplicate defaults are diagnosed.

Each debug source index record holds the original source record address, the
start and end indices for its line-start and UTF-16 adjustment tables, an
FNV-1a 64-bit content fingerprint, the selected prefix map index plus one,
and a generated-source flag. Line starts are U32 positions in the compiler's
virtual source space. UTF-16 adjustments store the end of a UTF-8 scalar
and its cumulative byte excess within the file.

The native debug buffer holds the compiler's private `.dew.debug` section.
Every machine function patches its end address after emission. The driver
releases the buffer with the source package. Release profiles do not allocate
the buffer.

## Retained compiler tapes

`ds_compiler_save_tape` appends a retained body to a checked word view.
The first three words hold the result, uncompressed word count, and packed
byte count. Each seven-word row starts with a width tag. Two bits per field
select zero or a one-, two-, or four-byte little-endian value. Tag bytes
zero through three encode metadata opcodes 2, 37, 39, and 45 directly.
Most bytes from 4 through 127 encode `(tag ^ 4096) + 4`. Short tags 7,
11, and 15 encode block rows with zero, one, and two predecessors. Tags
19, 23, and 27 encode an empty unreachable block, tombstone, and planner
barrier. Tag 31 retains a tombstone with one predecessor. Tags 35 and 39
retain only the opcodes of parser range facts. Tags 43 through 71 in steps
of four encode argument links. Their value is the preceding row or a
literal 16-bit word offset. Their next link is absent, one or two rows
ahead, or a literal 16-bit offset. A colliding width pattern
uses the long form. Long tags put the low seven
bits in the first byte with its top bit set and the remaining seven bits in
the second byte. The two-byte escapes `80 80` and `81 80` introduce a
one-byte count of 1–255 empty tombstones or planner barriers, respectively.
The decoder expands them at their original row addresses.
One-byte tags `131..231` in steps of four (`low >= 128 && (low & 3) == 3`) never
collide with generic two-byte tags and carry relative word-offset or row-index
(`/7`) delta encodings for common post-header rows (binary ops, runtime/direct
calls, branches, edges, edge moves, phis, mutable phis, argument links, small
constants, and aliases).
The body is padded to a word boundary. Parser metadata rows after the
first row retain the opcode alone. A reader that depends on a discarded
field must account for its reset to zero on reload.

`ds_compiler_load_tape` appends decoded words to a distinct checked view
and returns the original result and the packed body's end word index. It
checks each read against the cached byte count and commits the output
length after the entire body is decoded. The x86-64 fast writer checks that its worst-case reservation of 31 bytes
per row fits the 32-bit byte-count field. Larger reservations use the portable
writer, which checks the actual encoded byte length. Both functions keep raw storage
addresses inside the call. The compiler can reuse the packed space for
emitted code after the last reader finishes.

Companion driver helpers in `tape.dew` and `compiler_hot_paths.S` provide
`ds_compiler_grow_slot` (capacity growth for assembly tape loaders),
`ds_compiler_reset_words` (strict truncation for scratch-buffer reuse across
functions), `ds_compiler_unalias` (SSA alias/folded-call resolution), and
`ds_compiler_clean_tape` (final tombstone/alias/edge-move cleanup before
retention). `dh_source_name_hash64` hashes source identifier spans directly
from the two 32 KiB sliding windows using 64-bit FNV-1a. Top-level symbol
lookup uses the hash to find candidates and compares their complete spelling
on a hit. A different spelling continues the search.
The symbol index keeps a word offset per top-level declaration. For names
of 1 through 64 bytes it keeps the original bytes in consecutive words in
the module buffer. The scanner compares a use against that copy one window
at a time. Longer top-level names use the original source spans.

For a local identifier of one through eight bytes, the binding table stores
the spelling itself as a little-endian, zero-padded word. Identifier bytes
are nonzero ASCII, so two such keys agree exactly when the names agree.
Bit 63 is clear for every short name. A longer local name uses a hash with
bit 63 set and requires an exact source-span comparison on a hit. These
keys use the existing two-word binding slots, including during growth and
scope restoration. The statement and expression keyword checks use packed
spellings. The scanner reads an eight-byte word only when all eight bytes
are in its window and masks the bytes beyond the token.

A function awaiting return facts temporarily keeps its original packed body
in function scratch. After analysis, its replay record refers to matching
prefix and suffix words in the final packed body and stores the changed
middle. Replay reconstructs the byte-exact original in scratch before
running the optimizer. Functions whose callees already have varying results
can discard the original immediately. Once return analysis finishes, the
native emitter can place machine code in the retired replay storage.
