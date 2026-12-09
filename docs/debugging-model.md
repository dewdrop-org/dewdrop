# Compiler source model (P1)

The [debugging plan](plans/dewdrop-debugging-plan.pdf) separates compiler source metadata from instruction locations and debugger behavior. P1 prepares the source and retained metadata and checks it before emission. [P2](debugging.md) connects the model to Linux x86-64 source and scalar debug output. The earlier [P0 compatibility probe](debugging-p0.md) uses fixture-specific metadata to test stock LLDB and lldb-dap.

## Build controls

Both drivers recognize `--debug-info=none|line|full`, `-g`, `--opt=release|debug`, `--debug-runtime=off|inspect`, and repeated `--debug-prefix-map OLD=NEW`. Value options accept both separate arguments and equals forms. The default profile remains `--opt=release --debug-info=none --debug-runtime=off`. Debug optimization keeps source calls and parameters in the compiler model and skips transformations such as loop versioning, alias-driven folding, and cross-block threading where they would move or erase source locations. Operand normalization and control-flow validation still run.

P1 qualified `--opt=debug` application execution on Linux x86-64 before the DWARF writer was added. The Dew driver checks the source model through retained-tape reload. The bootstrap can check it directly with `--check -g`. The [Linux inspection runtime](debugging-runtime.md) uses a separate build option.

## Source identity

The bootstrap indexes its seekable input and generated preludes when static information is requested. For concatenated input, the wrapper can pass `--debug-source-map FILE`. The map begins with the eight bytes `DEWSRCS1` and a little-endian U32 file count. Each entry is a little-endian U32 byte extent, a U32 UTF-8 path byte count, and that many path bytes. The compiler checks that the extents describe the complete input, with exactly one inserted newline between files, and rejects truncated maps. `write_debug_source_package` preserves the source bytes through concatenation, including CRLF.

The Dew driver uses its original input records, which already preserve named paths, virtual source extents and generated prelude identities. It builds debug indexes over those extents in the existing source windows. Both compilers index line starts once, count CRLF as a single newline, and index UTF-8 adjustments for UTF-16 columns. Valid source spans resolve within the original file. A generated prelude skips path mapping. For a user path, the longest matching component prefix wins. The first option wins for equal matching lengths. The source model retains an FNV-1a fingerprint of the original bytes. Final artifact and source association is a later packaging gate.

## Binding and event retention

The Goose bootstrap records function instances, lexical scopes, typed bindings and ordered events beside its existing SSA tape. It verifies source bounds, lexical nesting, distinct binding identities, SSA references and call targets while the function tape is live. Source names are bound after their initializer, so the next declaration of a name cannot hide an older binding during that initializer.

The Dew compiler represents source-model records with optional opcode 16. The normal tape layout and normal packed-row encoding are unchanged. Record fields after the opcode are kind, absolute source start, exclusive source end, key, payload, and enclosing scope link.

| Kind | Record | Key | Payload |
| ---: | --- | --- | --- |
| 0 | Function range | — | — |
| 1 | Lexical scope | — | — |
| 2 | Statement | — | — |
| 3 | Parameter initialization | Parser binding link | SSA value link |
| 4 | Local initialization | Parser binding link | SSA value link |
| 5 | Assignment | Parser binding link | SSA value link |
| 6 | Merge | Parser binding link | SSA value link |
| 7 | Lifetime end | Parser binding link | — |
| 8 | Declared binding type | Parser binding link | Type ID |
| 9 | Call | Callee routine ID | — |
| 10 | Return | — | SSA value link, where present |
| 11 | Spawn | Callee routine ID | — |
| 12 | Join | Task binding link | Task value link |

A record's code anchor is its position in that routine's tape. During compaction, the field mask pins and relocates tape links. It leaves source positions, routine IDs, and type IDs intact. The packed tape preserves the metadata fields and reloads them before verification. Parser binding links identify a declaration within its routine. The type and declaration span are copied to debug records because the ordinary packed binding row can discard its fields.

## Validation

`python3 scripts/check_debug_model.py --baseline-build build/debug-p0/release-baseline/build` qualifies both drivers using the plan's pinned revision built in that directory. It exercises 24 fixture and target combinations for byte identity under default and explicit release settings, six debug-optimization executions through the real Linux linker, multi-file and CRLF source preparation, shadowing, a generic instance, retained-tape verification over the compiler's own sources, malformed map handling, and option diagnostics. The base compiler checks and the P0 probe remain independent tests.

Work-in-progress failures were attributed to the compiler or test harness. Compiler fixes covered lost metadata during tape canonicalization, non-binding analysis rows in mutable scopes, debug optimization omitting essential alias normalization, and decoded-body scratch allocations accumulating across routines. The initial package test used the wrong explicit generic call spelling. The test now uses `ident::<U32>(x)`.

## Native debug object records

For Linux x86-64, the debug object contains a `.dew.debug` section headed by
`DEWDBG02` and a one-byte debug profile. Bits zero and one select none, line,
or full. Bit three requests runtime inspection. A marker with only bit three
set carries no static source or function records. All words
in the following records are little-endian U32s. A string is a word byte
count followed by its UTF-8 bytes. File numbers start at zero, source lines
and columns start at one, and code addresses are `.text` offsets. An end
address is exclusive.

| Tag byte | Following fields |
| --- | --- |
| 1 | Source path string and a U64 content fingerprint |
| 2 | Function start and end, source file and line, and function name string |
| 3 | Code address, source file, line, column, and line flags |
| 4 | Binding name and type strings, byte width, encoding, source file and line, initialization PC, source visibility start and end, signed frame-base displacement, parameter flag, binding ID, and optional aggregate type ID |
| 5 | Code address, DWARF CFA operation, register, and operand |
| 6 | Code address and original virtual source byte position |
| 7 | Code address immediately after an assignment or join-home update, and the updated binding ID |
| 8 | Aggregate type ID, kind, packed size in bytes, source type name, and field lists |

All source records precede the functions. Each function owns the subsequent
line, binding, and frame records up to the next function or section end. Line
flags set bits zero, one, and two for statement, prologue end, and epilogue
begin. The linker converts the records to DWARF and excludes the private
section from the executable.

Version 1 objects used a single machine interval per binding. The linker can
still read them. In version 2, statement and binding anchors describe the
source environment at distinct machine PCs. The linker computes lexical
block ranges from those anchors. It splits value locations at writes and
uses relocatable `.debug_rnglists` for disjoint block ranges. A binding with
no machine home has an empty location list. The frame base for a Debug
profile Linux x86-64 function is RBP.

The aggregate kinds are structure (1), variant (2), and tuple (3). Kind 4
describes an owned array, kind 5 an array view, and kind 6 a checked reference.
Their one field describes the element. Kind 7 describes a code page or lease,
and kind 8 a root record. Kinds 7 and 8 carry an additional selector word after
the form count, for the lease flag or root ordinal. Each
type record has a word count of forms followed by each form's name string
and word field count. A variant tag is the zero-based form index in its
first U32. A field stores its name, byte offset, encoding, byte width,
optional nested aggregate type ID, and an indirect flag for recursive
checked storage. Zero-width nested types are permitted. Unnamed fields take
their element index. Integers, Boolean values and floats use their DWARF
encodings. Binding encoding 256 identifies a checked handle. Array views and
element references use eight bytes. The other checked handles use four bytes.
Field encoding 0 identifies a nested aggregate. Field encoding 257 reserves
an opaque checked value. Field encoding 258 identifies a field with its own
checked handle and type ID.

The linker emits compound locally stored values as `DewHandle_<namespace>_<id>`
typedefs of U32 or U64 and records logical type data in `.debug_dew_types`. Each
table starts with `DEWTYP01`, a little-endian U32 JSON byte count, and the
table JSON. The namespace is derived from the input debug model and keys the
layouts to the correct object when the linker concatenates several tables.
The packed-value decoder accepts bounded bytes supplied by the debugger and
checks each enum tag before selecting the active payload. The [runtime reader](debugging-runtime.md)
resolves live storage through the owning context.
