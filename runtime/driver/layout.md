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
| 144 | Ten bytes for formatting a diagnostic offset |
| 160 | U64 workspace address |
| 168, 176 | U64 address and extent of the WASI-owned argument allocation |
| 184 | U32 WASI directory preopen |
| 192 | U32 test-build flag |

Each source record is 32 bytes. It stores the U64 descriptor at 0, U32 start
and end at 8 and 12, U64 path address at 16 and U32 path size at 24. On a
native stdin source, the path size is zero. For embedded preludes, descriptors
-1 and -2 identify their static byte records.

Each window descriptor stores its start and byte count as U32 at offsets 0
and 4, and the U64 backing address at offset 8. The workspace begins with
two 32 KiB source windows and then a 3 KiB artifact staging area. A window
used by a small non-first source reads at most 4 KiB. Current and previous
window positions are retained across files.

A feature node occupies 128 bytes. It stores its U32 key count at 0 and four
U32 child indexes at offsets 4 through 16. Its three keys begin at 32 and
have 32-byte strides. Each key has a U64 name address at 0, U32 name and value
lengths at 8 and 12, and a U64 value address at 16. Missing children use
U32.max. The root index plus one is at offset 188 in the state record.

Native storage uses loader zero-fill. On WASI, this record begins in the
reserved static part of the runtime memory. The compiler's text constants
are initialized by the linker with matching addresses. The lifetime of all
borrowed argument spans includes source opening, parsing, and final output.

## Retained compiler tapes

`ds_compiler_save_tape` appends a retained body to a checked word view.
The first three words hold the result, uncompressed word count, and packed
byte count. Each seven-word row starts with a width tag. Two bits per field
select zero or a one-, two-, or four-byte little-endian value. Tag bytes
zero through three encode metadata opcodes 2, 37, 39, and 45 directly.
Bytes 4 through 127 encode `(tag ^ 4096) + 4`. Other tags put the low seven
bits in the first byte with its top bit set and the remaining seven bits in
the second byte.
The body is padded to a word boundary. Parser metadata rows after the
first row retain the opcode alone because their fields have no readers
after parsing.

`ds_compiler_load_tape` appends decoded words to a distinct checked view
and returns the original result and the packed body's end word index. It
checks each read against the cached byte count and commits the output
length after the entire body is decoded. Both functions keep raw storage
addresses inside the call. The compiler can reuse the packed space for
emitted code after the last reader finishes.
