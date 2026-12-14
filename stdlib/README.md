# Dew standard library (63 modules)

The `dew` CLI (`dew build`, `dew run`, `dew check`, `dew test`, `dew bench`, `dew compile`, and `dew dump ir`) and the VS Code LSP **automatically resolve standard library modules and their transitive dependencies** based on the symbols your code uses—with zero language syntax changes:

```sh
dew run hello.dew        # auto-resolves stdlib/io.dew, stdlib/bytes.dew, stdlib/types.dew, etc.
dew test app_test.dew    # auto-resolves referenced stdlib modules
```

You can also declare stdlib modules explicitly in `dew.json` (transitive dependencies are expanded automatically):

```json
{
  "name": "@example/app",
  "version": "0.1.0",
  "stdlib": ["io", "fs", "json"]
}
```

Pass `--no-auto-stdlib` to opt out of symbol-based auto-resolution, or set `DEW_STDLIB_DIR` to override the stdlib directory. Target-specific raw Wasm ABI files (`wasi.dew`, `facet.dew`), `option.dew` (already in the compiler prelude), and low-level `unsafe`/opaque systems modules (`ptr.dew`, `addr.dew`, `slice.dew`, `atomic.dew`, `alloc_foundation.dew`) are never auto-included—list them explicitly in `dew.json` `"stdlib"` or on the CLI when needed. Modules that collide with a top-level declaration in your own sources (or `freestanding;` units) are skipped automatically. When invoking `dewdrop` directly (or passing explicit `stdlib/*.dew` paths alongside your sources), all declarations continue to share one flat package scope and explicit stdlib paths are deduplicated cleanly.

The machine-readable module and symbol table lives in `stdlib/manifest.json` (generated and checked with `python3 scripts/generate_stdlib_manifest.py --check` or `just check-stdlib-manifest`).

Most stdlib modules (54 of 55 auto-resolved modules) also provide type-namespaced functions and methods (e.g. `Array::reverse`, `String::starts_with`, `Option::unwrap_or`, `F64::sqrt`, `F32::parse`, `Duration::from_secs`, `Instant::now`, `OpenFlags::write`, `ProcFlags::none`, `ByteSpan::new`, `Crc32::new`, `Fnv1a64::new`, `Adler32::new`, `SplitMix64::new`, `ParsedUrl::parse`, `Command::new`, `BinBuf::new`, `BinReader::new`, `PathBuf::new`, `LineScanner::new`, `CsvReader::default`, `CsvWriter::default`, `Utf8Iter::new`, `HeaderIter::new`, `JsonDoc::parse`, `Base64::encode`, `Hex::encode`, `Env::exe`, `Platform::os`, `Glob::matches`, `Uuid::parse`, `HashMap::new`, `Flags::new`, `YamlDoc::parse`, `TomlDoc::parse`, `Fmt::bytes`, `Logger::default`, `Regex::compile`, `Diff::lines`, `Stats::mean`) alongside the classic free-function APIs. Concrete `struct`/`enum`/`pub opaque` types support dot-call syntax (`file.read(...)`, `uuid.format(&out)`, `d.as_secs()`, `flags.create().truncate()`, `w.write_u32_le(...)`, `p.push("src")`, `logger.format_into(...)`, `op.is_insert()`) with automatic `T` ↔ `Ref<T>` value/ref aliasing, while transparent `type` aliases (`HashMap`, `Flags`, `Reader`, `SplitMix64`, `YamlDoc`, `TomlDoc`) require explicit `Type::method(...)` qualification. Auto-resolution in `dew` and the LSP triggers on qualified `Type::method` calls and stdlib-declared type names; bare dot-calls on prelude/built-in types (such as `xs.reverse()` or `opt.unwrap_or(...)`) require at least one qualified `Type::method` reference or an explicit `"stdlib"` entry in `dew.json`.

**Nominal types vs. transparent handle aliases in `stdlib/`:**
- **Nominal structs & thin single-value newtype enums** (`Duration`, `Instant`, `OpenFlags`, `ProcFlags`, `ByteSpan`, `DiffOp`, `Crc32`, `Fnv1a64`, `Adler32`, `BinBuf`, `BinReader`, `PathBuf`, `LineScanner`, `CsvReader`, `CsvWriter`, `Utf8Iter`, `HeaderIter`, `ParsedUrl`, `Command`, `JsonError`, `JsonDoc`, `JsonVal`, `Logger`, `LogLevel`, `LogFormat`, `RegexError`, `Uuid`, `SemVer`, `DateTimeUtc`, `Range`, `Option`, `Result`, `Ordering`, `SlotKey`, `MiniBloom`, `PhysAddr`, `VirtAddr`, `PageAddr`, `FrameId`, `DmaAddr`, `UserPtr`, `MmioPtr`, `PerCpuPtr`, `Handle`, `Ptr<t>`, `MutPtr<t>`, `NonNull<t>`, plus the 28 Wave E3 zero-copy collection/buffer/document handles below) are distinct compile-time types (thin newtypes have zero runtime overhead and zero copies) and support both `Type::method(...)` and `value.method(...)` dot-call syntax.
- **Wave E3 zero-copy nominal handles (`pub opaque enum <Type>Handle`):** Every flat backing-array container, buffer, stream, parser, and state alias now ships a paired zero-copy thin newtype handle wrapping `&Array<T>` (`HashMapHandle`, `HashSetHandle`, `StringMapHandle`, `StringSetHandle`, `DequeHandle`, `BinaryHeapHandle`, `MaxHeapHandle`, `BitSetHandle`, `BTreeMapHandle`, `BTreeSetHandle`, `BloomFilterHandle`, `DisjointSetHandle`, `FenwickTreeHandle`, `LruCacheHandle`, `SlotMapHandle`, `InternerHandle`, `ByteTrieHandle`, `ReaderHandle`, `WriterHandle`, `ByteBufferHandle`, `StringBuilderHandle`, `StringListHandle`, `FlagsHandle`, `YamlDocHandle`, `TomlDocHandle`, `JsonStateHandle`, `Sha256StateHandle`, `SplitMix64Handle`). Obtain a handle with `<Type>::handle(&backing)` or `<Type>Handle::from_raw(&backing)`, call methods with dot syntax (`m.put(k, v)`, `r.stream_all(w)`, `ydoc.parse(&src)`), and drop back to `&Array<T>` via `h.as_raw()` with zero `object.copy`.
- **Intentionally transparent `type` aliases** erase to their underlying type so callers retain direct operator or flat checked-array compatibility:
  - Integer lane aliases: `Swar32 = U32` and `Swar64 = U64` (`swar.dew`), kept transparent so bitwise/arithmetic operators work directly without unwrapping.
  - Owned backing-array aliases (`HashMap`, `HashSet`, `StringMap`, `StringSet`, `Deque`, `BinaryHeap`, `MaxHeap`, `BitSet`, `BTreeMap`, `BTreeSet`, `BloomFilter`, `DisjointSet`, `FenwickTree`, `LruCache`, `SlotMap`, `Interner`, `ByteTrie`, `JsonState`, `Sha256State`, `SplitMix64`, `Reader`, `Writer`, `ByteBuffer`, `StringBuilder`, `StringList`, `Flags`, `YamlDoc`, `TomlDoc`) and their `Ref<Array<...>>` view aliases (`Arena`, `BTree`, `Bits`, `Bloom`, `Dsu`, `Fenwick`, `Heap`, `Lru`, `Ring`, `SymbolTable`, `Table`, `Trie`). Keep using explicit `HashMap::put(&m, k, v)` or free functions on raw storage, or wrap `&m` in `<Type>::handle(&m)` for compile-time nominal type safety and dot-call syntax.

## First shelf

- `numbers.dew`: checked whole-string and `Ref<Array<U8>>`/slice parsers,
  0-ULP exact Eisel-Lemire + BigInt `F64`/`F32` parsers (`parse_f64*`,
  `parse_f32*`), Ryu shortest-round-trip float formatters
  (`append_f64_decimal`, `append_f32_decimal`, `append_f64_fixed`), zero-temp-alloc
  2-digit LUT decimal/hex/binary/arbitrary-radix integer formatters
  (`U8`/`I8`/`U16`/`I16`/`U32`/`I32`/`U64`/`I64`), checked/saturating integer
  arithmetic, and `u64_mul_hi`.
- `option.dew`: an optional explicit declaration of the prelude's `Option<T>`.
- `arrays.dew`: by-reference (`&Array<t>` / `Ref<Array<t>>`) extend, repeat, fill, copy,
  range-copy, reverse, scalar linear search, and `truncate`/`clear`/`pop`/
  `swap_remove`/`reserve` helpers for growable integer and native `F32`/`F64`
  arrays (with `Array::*` methods).
- `bytes.dew`: immutable `String` and zero-copy `Ref<Array<U8>>`/slice equality,
  ordering, case-insensitive comparison, prefix/suffix/search (`bytes_buf_find`,
  `bytes_rfind_byte`, `bytes_strip_prefix`, `bytes_strip_suffix`), thin newtype
  `ByteSpan` packing `(start, end)`, ASCII classification and case folding,
  trim, `split_once`, `replace`, and buffer lifecycle helpers backed by packed
  1-byte `Array<U8>` (64B aligned + 64B zeroed slack) and freestanding
  SWAR/SIMD bulk byte kernels (`ds_bytes_*`).
- `utf8.dew`: SWAR/SIMD-accelerated UTF-8 validation (`ds_utf8_valid`,
  `utf8_is_valid`), zero-copy `Utf8Iter` cursor and `Utf8::*` static namespace,
  codepoint decoding/encoding (`utf8_decode_next`, `utf8_encode_char`,
  `utf8_char_count`, `utf8_is_char_boundary`), and UTF-8 ↔ UTF-16LE (`w"..."`)
  conversion.
- `strlist.dew` *(requires `bytes.dew`)*: single-slot NUL-separated `StringList`
  (`StringList::new`, `strlist_new`, `strlist_push_*`, `strlist_count`, `strlist_get`,
  `strlist_contains*`, `strlist_sort`).
- `crypto.dew`: pure-Dew zero-libc digests and KDFs (`Crypto::*`, `sha256`,
  `sha256_hex`, streaming `Sha256State` / `sha256_init`/`update`/`final`,
  `sha512`, `hmac_sha256`, `hmac_sha512`/`hmac_sha512_hex`, AVX2 8-way/4-way
  SIMD `blake3`/`blake3_keyed`/`blake3_derive_key`, `hkdf_sha256`/
  `hkdf_sha256_expand`, `pbkdf2_hmac_sha256`, `sha1`, thin newtype hashers
  `Crc32`/`Fnv1a64`, `crc32`, `fnv1a64`, `ct_bytes_equal`).
- `math.dew`: pure-Dew zero-libc table-driven IEEE-754 math (`MATH_PI`, `MATH_E`,
  `f64_sqrt`, `f64_cbrt`, `f64_exp`/`expm1`, `f64_ln`/`log1p`/`log2`/`log10`,
  `f64_pow`, `f64_sin`/`cos`/`tan` with exact Payne-Hanek large-angle reduction,
  `f64_atan`/`atan2`/`asin`/`acos`, `f64_sinh`/`cosh`/`tanh`, `f64_hypot`,
  `f64_erf`/`erfc`, `f64_from_f32`/`f32_from_f64`, full `f32_*` transcendentals,
  rounding, classification) and portable integer bitops, gated by
  `scripts/check_math_ulp.py`.
- `platform.dew`: compile-time target/OS introspection (`Platform::*`,
  `platform_arch`, `platform_os`, `platform_is_linux`/`is_macos`/`is_windows`/
  `is_wasi`/`is_unix`/`is_wasm`, `platform_path_sep`, `platform_path_list_sep`,
  `platform_exe_suffix`, `platform_line_ending`).
- `glob.dew`: iterative O(P×T) path-aware (`*`, `**`, `?`, `[a-z]`, `[!a-z]`,
  `\`) and raw wildcard matching (`Glob::matches*`, `glob_match*`, `glob_match_raw*`).
- `semver.dew`: SemVer 2.0.0 parsing, comparison, formatting, and range matching
  (`SemVer::*`, `^`, `~`, `=`, `>`, `>=`, `<`, `<=`, `*`, `,`, `||`).
- `csv.dew`: RFC 4180 zero-DOM tape row parser, field unescaper, auto-quoting
  writer (`csv_parse_row`, `csv_decode_field`, `csv_write_field`,
  `csv_write_field_str`), plus zero-copy `CsvReader` cursor and `CsvWriter`
  builder.
- `uuid.dew`: RFC 9562 16-byte `Uuid` value type, parser, formatter, and v4/v7
  constructors (`Uuid::*`, `uuid_parse*`, `uuid_format*`, `uuid_v4_from_bytes`,
  `uuid_v7_from_parts`).
- `yaml.dew`: standalone YAML 1.2 Core Schema zero-DOM flat node-table parser,
  navigator, and writer (`YamlDoc::new`/`parse`/`map_get`/`seq_get`/`as_*` and
  `yaml_*` free functions).
- `toml.dew`: standalone TOML 1.0 zero-DOM flat node-table parser, dotted-path
  navigator, and writer (`TomlDoc::new`/`parse`/`table_get`/`path_get`/`as_*`
  and `toml_*` free functions).
- `compress.dew`: pure-Dew zero-libc precomputed-table RFC 1951 DEFLATE
  (`Deflate::*`, stored, fixed, and dynamic Huffman inflate + LZ77 deflate),
  RFC 1950 `Zlib::*` / `zlib_compress`/`zlib_decompress`, RFC 1952 `Gzip::*` /
  `gzip_compress`/`gzip_decompress`, and thin newtype `Adler32` /
  `adler32`/`adler32_update`.
- `sort.dew`: ascending in-place introsort for every ordered integer
  array type currently supported by Dew's growable arrays (see also
  `fast_sort.dew` for linear-time radix/counting sorts, total-order float
  bit-array sorts, and native `fn_ptr` comparator sorts).
- `fmt.dew` *(standalone)*: human-readable byte and duration formatting
  (`Fmt::bytes`, `Fmt::duration`), comma-grouped `U64`/`I64` formatting
  (`I64_MIN`-safe), zero-padded hex (`Fmt::hex_u64`), left/right padding,
  and `{}` template substitution with `{{`/`}}` escapes.
- `log.dew` *(requires `bytes.dew`, `env.dew`, `io.dew`, `time.dew`, `types.dew`)*:
  zero-GC structured logger (`LogLevel`, `LogFormat::Text`/`JsonLines`,
  `Logger::default`/`new`/`from_env`/`with_timestamps`/`enabled`/
  `format_into`/`format_kv_into`/`emit`/`emit_kv`, plus `log_debug`/
  `log_info`/`log_warn`/`log_error`) with full JSON string escaping.
- `regex.dew` *(requires `bytes.dew`)*: linear-time Thompson NFA / PikeVM
  regular expression engine (`Regex::compile*`, `Regex::is_match*`,
  `Regex::find`, `Regex::find_all`, `Regex::replace_all`, `RegexError`) —
  zero recursion, zero backtracking / ReDoS, bounded flat `Array<U32>`
  bytecode supporting literals, `.`, `^`/`$`, escapes, character classes,
  groups, alternation, greedy/lazy `*`/`+`/`?`, and bounded `{m,n}`.
- `diff.dew` *(requires `bytes.dew`)*: two-row `O(min(N,M))`-space byte
  Levenshtein distance (`Diff::levenshtein*`) and Myers `O((N+M)D)` line
  diff (`Diff::lines`, thin newtype `DiffOp`, `Diff::format_unified`).
- `stats.dew` *(requires `math.dew`, `fast_sort.dew`, `types.dew`, `io.dew`, `bytes.dew`)*:
  descriptive statistics and non-mutating quantiles on native `Array<F64>`
  (`Stats::sum`/`mean`/`min`/`max`/`variance`/`sample_variance`/`stddev`/
  `median`/`percentile`/`iqr`/`mad`/`dot`/`covariance`/`correlation`) using
  compensated summation and numerically stable one-pass Welford recurrences.

Parsers return `Option<T>` and reject empty strings, signs without digits,
non-decimal bytes, and overflow. Formatting, mutation, and append helpers return
the resulting array length. They take `Ref<Array<T>>` when mutation must be
visible because ordinary array arguments are copied by value.

Run `just check-stdlib` to compile the joined fixture for Linux x86-64 and Wasm,
execute both, and require the same result. Run `just check-type-namespaced-functions`
to verify type-namespaced methods and value/ref receiver aliasing across the stdlib.

## WASI and Facet declarations

Use `extern "std:wasi"` for WASI Preview 1 and `extern "std:facet"` for Facet
0.1. Declare the bindings you need in your application. For example, this
`app.dew` calls the host's `proc_exit` function.

```dew
extern "std:wasi" {
    fn exit_app(status: U32) -> Unit = "proc_exit"
}

pub fn main() -> U32 {
    exit_app(42);
    0
}
```

```sh
build/dewdrop-dew --target=wasm32-wasi app.dew > build/app.wasm
python3 scripts/link_wasm.py build/app.wasm build/app-command.wasm
```

For Facet, change the namespace to `std:facet` and compile with
`--target=wasm32-unknown --os=facet`. A shared source file can use
`#feature(os == "facet")` or `#feature(os == "wasi")` on the corresponding
extern declarations. The linker selects the command adapter from the host
imports.

`wasi.dew` and `facet.dew` contain reusable signatures. WASI pointers are byte
offsets in memory zero. Facet linear-memory calls take an explicit memory
index. These reusable declaration files currently cover up to six scalar
parameters and zero or one scalar result (the self-hosted compiler itself
supports up to 32 scalar parameters). Because both are target-specific raw Wasm
host ABI modules, do not combine `wasi.dew` and `facet.dew` with each other or
with `args.dew` (which also declares `args_get`).

## Library modules

For example, save this program as `app.dew` and run it directly—`dew` automatically
resolves `stdlib/hash.dew`:

```dew
pub fn main() -> I32 {
    let map = HashMap::new();
    HashMap::put(&map, 7u64, 42u64);
    if HashMap::get(&map, 7u64, 0u64) == 42u64 { 42 } else { 1 }
}
```

```sh
./dew run app.dew
# Or when invoking build/dewdrop-dew directly (or passing --no-auto-stdlib):
build/dewdrop-dew --target=wasm32-unknown app.dew stdlib/hash.dew > build/app.wasm
```

When invoking `build/dewdrop-dew` directly (or using `--no-auto-stdlib`), include
`bytes.dew` with `args.dew`, `binbuf.dew`, `buffers.dew`, `env.dew`, `files.dew`,
`net.dew`, `http.dew`, `strlist.dew`, or `url.dew` (and include `args.dew` with
`flags.dew`, and `types.dew`, `io.dew`, `env.dew`, `path.dew`, `fs.dew` with
`process.dew`). `dew` expands all of these automatically.

`hash.dew` supplies open-addressed maps and sets for `U64` or non-null
`String` keys. Map values are `U64`. Mutation uses a borrow of the caller's
array. A put returns whether the key was newly inserted. Lookup accepts a
fallback and `*_contains` can distinguish a missing key from a stored fallback
value. String keys are compared by their bytes and copied into the map's
storage. Those bytes live until the owning array is released.

Run `just check-stdlib-modules hash json bytes fs deque random codecs heap time`
with Wasmtime on PATH to exercise the core modules on Linux and WASI. Set
`DEW_WASI_SOCKETS_ADAPTER` to the path of the Preview 1 command adapter and
run `just check-stdlib-modules` for the complete suite, including TCP and
HTTP. Add `--check-wasi-compiler` to the test script to compare a consumer
compiled by native- and WASI-hosted Dew compilers.

`json.dew` reads UTF-8 from a borrowed `Array<U8>`. `json_parse` appends
three `U32` words per token to a caller-owned array: kind, start byte, and
exclusive end byte, while `json_parse_checked` and `JsonDoc::parse` return
structured `Result<..., JsonError>` (`JSON_ERR_SYNTAX` / `JSON_ERR_OVERFLOW`
with exact byte `offset`). Named constants `JSON_OBJ_BEGIN`..`JSON_NULL` (1–9) and
`JSON_NOT_FOUND` identify token kinds (string ranges include quotes, and object
keys precede their values). Tape navigation helpers (`json_token_count`,
`json_token_kind`/`start`/`end`, `json_skip`, `json_decode_string`,
`json_object_get[_bytes][_pos]`, `json_array_len`/`get[_pos]`,
`json_token_is_null`/`as_bool`/`as_u64`/`as_i64`/`as_f64`) and zero-copy
`JsonDoc`/`JsonVal` handles traverse parsed tokens directly without allocating
a DOM, and streaming `JsonState` (`json_writer_new`, `json_write_obj_begin`/
`end`, `json_write_arr_begin`/`end`, `json_write_key*`, `json_write_str`/
`bytes`/`u64`/`i64`/`f64`/`f64_field`/`bool`/`null`/`raw_bytes`, emitting `null`
for `NaN`/`±Inf`) builds compact JSON safely without manual comma tracking.
`json_print` and `json_pretty` validate and append compact or indented JSON,
preserving object order, duplicate keys, string escapes, and number spelling.
Validation errors return the error byte offset plus one (or `4294967295u32` on
temp buffer overflow) and leave the caller's output intact. Use
`json_string_value` and `json_quote` for raw string decoding and quoting.

`buffers.dew` supplies `ByteBuffer` and `StringBuilder`. Create a buffer with `buffer_new`, then borrow it to
reserve capacity, append, or push bytes. `builder_append` adds a `String`.
`builder_finish` validates UTF-8 and appends a copy to the destination
`Array<U8>`. The resulting bytes have the destination's lifetime. Dew's
immutable `String` remains the type of string literals. `buffer_ascii_prefix` counts consecutive ASCII bytes from a given byte index.

`files.dew` supports Linux paths and paths relative to WASI Preview 1's first
preopened directory (`Files::*`, `read_file`, `write_file`, `file_line`, and
zero-copy `LineScanner` returning `Option<ByteSpan>`). `read_file(path, &output, limit)` appends up to the
specified byte count and rolls back the append on failure. `write_file`
creates or truncates the file and writes the entire byte array. Both return
a success flag. `file_line(&input, first)` returns the exclusive line end
in the low word and the next cursor in the high word. It recognizes LF and
CRLF and returns all ones at EOF. Line ranges refer to the original bytes.

`deque.dew` supplies a growable circular deque for `U64` values. Pushes
return the new length. Pops and peeks take a fallback for an empty deque.
Use `deque_len` to distinguish an empty deque from a stored fallback value.

`net.dew` provides blocking IPv4 TCP on Linux and WASI 0.2. Resolve a host
with `tcp_resolve`, which returns the address in the low word and a success
flag in the high word. Connection and listener handles are checked and zero
indicates failure. `tcp_port` reads the bound port, including after binding
port zero. `tcp_read` appends up to the requested count and returns the
number read, zero at EOF with a positive limit, or -1 on error.
`tcp_write` sends the entire byte array. Call `tcp_close` on each handle.
Linux uses syscalls and resolves IPv4 through numeric addresses, `/etc/hosts`,
and UDP DNS from `/etc/resolv.conf`.

Link applications that reach these functions with
`scripts/link_wasm.py … --wasi-sockets-adapter path/to/wasi_snapshot_preview1.command.wasm`.
Use the command adapter from the Wasmtime release and grant the component
network access. For Wasmtime, the test uses `-S inherit-network=y` and
`-S allow-ip-name-lookup=y`. The WIT in `runtime/wasm/sockets-wit` contains
the imported subsets of the WASI 0.2 sockets and I/O interfaces. The compiler
and applications without sockets can use the core Preview 1 link path.

Run the networking fixtures with
`python3 scripts/check_stdlib_modules.py --wasi-sockets-adapter path/to/adapter.wasm net`.

`http.dew` provides a blocking, cleartext HTTP/1.1 client plus pure-Dew HTTP/1.1
wire helpers (`Http::*` static namespace and zero-copy `HeaderIter` cursor). `http_request`, `http_request_bytes`, and `http_request_follow`
return the final status code, append CRLF-terminated response header lines and
the decoded body to separate arrays, and handle content-length, chunked, and
close-delimited responses plus redirects. Also provides `http_header_get`,
`http_header_iter`, `http_parse_request_head`, `http_parse_response_head`,
`http_write_response_head`, `http_status_reason`, `http_chunked_encode`/`decode`,
and `http_resolve_location`.

`random.dew` supplies the deterministic SplitMix64 sequence via either the
stateful `SplitMix64` handle (`SplitMix64::new`, `next_u64`, `next_u32`,
`bounded`, `bounded_u64`, `next_bool`, `next_f64`, `fill_bytes`,
`shuffle_u32`, `shuffle_u64`) or the classic `Ref<U64>` free functions
(`random_seed`, `random_next_u64`, `random_next_u32`, `random_bounded`,
`random_u64_bounded`, `random_bool`, `random_f64`, `random_fill_bytes`,
`random_shuffle_u32`/`random_shuffle_u64`).

`url.dew` parses absolute ASCII URLs with an authority, including bracketed
IPv6 hosts and optional ports. `ParsedUrl` (`ParsedUrl::parse`/`parse_bytes`
with `.scheme`/`.host`/`.port`/`.path`/`.query`/`.fragment`/`.query_get`/
`.has_query`/`.has_fragment`) and `Url::*` provide zero-copy span access over
the source buffer, alongside the classic 13-word `url_parse`/`url_parse_bytes`
(`URL_*` / `URL_ABSENT`), RFC 3986 percent-encoding (`url_encode`,
`url_encode_str`, `url_decode`, `url_decode_slice`), and query helpers
(`url_query_get`, `url_query_append`).

`base64.dew` and `hex.dew` append encoded or decoded bytes to caller-owned
arrays (also available via `Base64::*` and `Hex::*` static namespaces).
`base64.dew` provides runtime-accelerated standard padded Base64 plus pure-Dew
unpadded (`base64_*_nopad`) and URL-safe (`base64url_*`, `base64url_*_nopad`)
variants. Hex emits lowercase and accepts either case. Decoders return false
for malformed input and leave the output unchanged.

`heap.dew` supplies a cache-friendly 4-ary min-heap (`BinaryHeap`) and max-heap
(`MaxHeap`) ordered by `U64`, backed by freestanding runtime kernels with `O(N)`
Floyd bottom-up construction (`heap_from_array`, `max_heap_from_array`),
`heap_push_pop`, `heap_replace`, and `Option<U64>` variants. For paired priority
and payload values, pack the priority into the high word and the payload into
the low word.

`time.dew` exposes signed Unix seconds and monotonic nanoseconds on Linux
and WASI, zero-overhead thin newtypes `Duration` and `Instant`
(`Duration::from_secs`/`millis`/`micros`/`nanos`, `as_*`, `saturating_add`/
`sub`, `is_zero`; `Instant::now`, `elapsed`, `duration_since`), duration unit
helpers (`duration_from_secs`/`millis`/`micros`, `duration_seconds`/`millis`/
`micros`), ISO-8601 UTC formatting (`time_iso_utc`), and civil UTC calendar
conversion and RFC 3339 parsing with `Z` and `±HH:MM` offsets (`DateTimeUtc`,
`time_from_epoch`, `time_to_epoch`, `time_is_leap_year`, `time_days_in_month`,
`time_parse_iso_utc`).

### Core algebraic types, SWAR & high-performance collections

`dew` resolves `stdlib/types.dew` automatically when you use `btree.dew` or
`fast_sort.dew` (pass `stdlib/types.dew` explicitly only with direct
`build/dewdrop-dew` or `--no-auto-stdlib`). All other modules are standalone
(only relying on the compiler prelude's `Option<T>` and `Result<T, E>`). Every
collection stores its entire state in a single checked `Array<U64>` or
`Array<I64>` scratch slot and delegates hot loops to freestanding Dew runtime
kernels (`runtime/checked/collections_*.dew`):

- `types.dew`: Core algebraic enums (`Ordering`, `Either<l, r>`,
  `ControlFlow<b, c>`, `Bound<t>`, `EntryState<v>`, `SearchResult`,
  `CollectionError`, `IoError`, `Poll<t>`, `Range<t>`), numeric comparisons and
  clamps, and zero-overhead generic combinators for `Option`, `Result`,
  `Either`, and `ControlFlow`.
- `swar.dew`: Pure register-parallel `Swar32` (4xU8 / 2xU16) and `Swar64`
  (8xU8 / 4xU16 / 2xU32) lane operations (`splat`, `extract`, `replace`, `add`,
  `sub`, `eq`, `bitmask`, `find_zero`, `find_byte`, `popcnt`, `ctz`) portable
  across all native and Wasm targets.
- `hash.dew`: Swiss-SWAR 8-way parallel control-byte `HashMap`, `HashSet`,
  `StringMap`, and `StringSet` (87.5% load factor, in-place rehashing, packed
  1B/byte string pool, register fast-path for <=16-byte string keys, plus
  zero-copy `*_slice` APIs and `map_get_opt`, `map_get_or_insert`, `map_keys`,
  `map_values`, `map_reserve`, `map_clear`).
- `deque.dew`: In-place growing circular ring buffer with `deque_get`,
  `deque_set`, `deque_rotate_left`, `deque_rotate_right`, `deque_clear`, and
  `Option`-returning pop/peek helpers.
- `btree.dew` *(requires `types.dew`)*: Flat-pool order-16 `BTreeMap` and
  `BTreeSet` (15 keys/node, iterative top-down splits and borrows/merges with
  node recycling) supporting `min`/`max`, `pop_min`/`pop_max`, `lower_bound`,
  `upper_bound`, and `Bound<U64>` range scans.
- `bitset.dew`: 64-bit word-packed `BitSet` with 128-bit SIMD bulk
  `and`/`or`/`xor`/`and_not`, SWAR popcount, and `O(popcount)` sparse iteration
  (`bitset_next_set`, `bitset_next_set_or`, `bitset_first_set`, `bitset_last_set`).
- `arena.dew`: Generational dense `SlotMap` returning ABA-safe `pub opaque`
  `SlotKey` handles with `O(1)` insert, checked lookup, swap-remove, and dense
  iteration.
- `lru.dew`: Fixed-capacity `O(1)` `LruCache` (SWAR hash index + intrusive
  doubly-linked list) with zero post-init allocations, `lru_peek`, and hit/miss
  counters.
- `disjoint_set.dew`: `DisjointSet` (Union-Find) with iterative path-halving,
  union-by-size, live component count, `dsu_add`, and `dsu_reset`.
- `fenwick.dew`: `FenwickTree` (Binary Indexed Tree) for `I64` with `O(N)`
  construction, `O(log N)` add/prefix/range queries, and binary-lifted
  `fenwick_lower_bound`.
- `trie.dew`: `O(1)` `Interner` (packed UTF-8 pool + dense `U32` symbol IDs)
  and compact 24B/node `ByteTrie` supporting exact lookup, prefix counting, and
  longest-prefix matching (`trie_longest_prefix`).
- `fast_sort.dew` *(requires `types.dew`)*: Linear-time 8-bit LSD Radix Sort
  with skip-pass and small-N insertion fast-paths (`fast_sort_u32/i32/u64/i64`),
  `O(N)` counting sort (`fast_sort_u8`), direct IEEE-754 total-order float sorting
  and search (`sort_f64`/`sort_f32`/`sort_f64_paired`, `is_sorted_f64`/`f32`,
  `binary_search_f64`/`f32` plus `sort_f64_bits`/`sort_f32_bits`/`sort_f64_bits_paired`),
  branchless binary search returning `SearchResult`, `O(N)` Quickselect
  `nth_element_u64`/`i64`, `is_sorted`, and in-place `dedup`.
- `bloom.dew`: 512-bit cache-line blocked `BloomFilter` (1 cache line per query
  + SIMD `bloom_union`) and zero-allocation 64-bit register `pub opaque` `MiniBloom`.

Run `just check-stdlib-modules hash json bytes fs deque random codecs heap time collections`
to verify every stdlib module on Linux x86-64 and WASI,

```sh
./dew test fixtures/stdlib/tests/collections_test.dew
```

for full collection unit/stress coverage (`dew` auto-resolves the collection modules; do not pass `stdlib/*.dew` because `stdlib/wasi.dew` and `stdlib/facet.dew` are target-specific standalone raw Wasm host ABI modules that conflict with each other and with `stdlib/args.dew`), and `./dew bench fixtures/stdlib/benches/collections_bench.dew` to reproduce the benchmark suite.

### Zig-style streams, synchronous FS, IPv4/IPv6 TCP & UDP, WASI 0.2, and host TLS

`dew` resolves `stdlib/types.dew`, `stdlib/bytes.dew`, and `stdlib/io.dew` automatically alongside these modules (pass them explicitly only with direct `build/dewdrop-dew` or `--no-auto-stdlib`):

- `io.dew`: Concrete Zig-style buffered `Reader` and `Writer` (`Array<U64>` packed
  1 byte/byte with inline buffer + closed-tag runtime dispatch, zero vtables):
  `peek_byte`, `take_byte`, `toss`, `discard`, `peek_bytes`, `read_some`,
  `read_exact`, `read_all`, SWAR-accelerated `take_delimiter_exclusive/inclusive`,
  fixed-width endian integer reads/writes (`u16`/`u32`/`u64` LE/BE), `splat_byte`,
  `write_dec_u64/i64`, `write_hex_u64`, `reader_set_limit`, direct packed-buffer
  `reader_stream_to` / `reader_stream_all`, plus convenience console helpers
  `write`, `write_ln`, `write_bytes`, `write_ln_bytes`, `write_err`,
  `write_err_ln`, `write_err_bytes`, `write_err_ln_bytes`, `read_in`, and
  `read_in_all`.
- `args.dew` & `flags.dew` *(requires `bytes.dew`)*: Cross-target command-line
  argument access (`Args::count`/`get`, `args_count`, `args_get` on Linux and
  WASI Preview 1) and a single-slot declarative CLI flag parser (`Flags::*`,
  `flags_new`, `flag_bool`, `flag_str`, `flag_u32`, `flag_i64`, `flag_alias`,
  `flags_parse`, `flag_has`, `flag_get`, `flag_get_u32`, `flag_get_i64`,
  `flag_pos_count`, `flag_pos_get`, `flags_error`, `flags_format_usage`),
  dogfooded by `dewdis`.
- `binbuf.dew` *(requires `bytes.dew`)*: Portable typed binary buffer builder,
  backpatcher, and reader over `Array<U8>` (`Endian`, zero-overhead thin newtypes
  `BinBuf` writer and `BinReader` cursor, `binbuf_new`, `binbuf_align`, LE/BE
  integer and float writes/reads/patches, LEB128 varints, fixed byte arrays,
  and numeric array codecs).
- `env.dew` *(requires `bytes.dew`)*: Process environment variable, working
  directory, executable path, home directory, and temp directory helpers
  (`Env::*`, `env_get`, `env_get_bytes`, `env_has`, `env_cwd`, `env_exe`,
  `env_home_dir`, `env_temp_dir`).
- `path.dew` *(standalone)*: Pure byte-level portable filesystem path
  manipulation (`PathBuf` zero-copy builder, `Path::*` static namespace,
  `path_is_abs`, `path_is_relative`, `path_join`, `path_join_str`,
  `path_dirname`, `path_basename`, `path_extension`, `path_stem`,
  `path_normalize`, `path_has_suffix`, `path_with_suffix`), POSIX `/` on
  Unix/Wasm and Windows `\` + drive-prefix aware on Windows.
- `process.dew` *(requires `bytes.dew`, `types.dew`, `io.dew`, `env.dew`,
  `path.dew`, `fs.dew`)*: Native child process spawning, capture, `exec`,
  `PATH` lookup, and filesystem helpers (zero-copy `Command` builder with
  `.arg`/`.cwd`/`.flags`/`.quiet`/`.run`/`.capture`, `ProcessResult` with
  `.is_ok()` / `.exit_or()`, thin newtype `ProcFlags`, `process_pid`,
  `process_exit`, `process_chmod`, `process_is_executable`,
  `process_same_file`, `argv_push_str`, `argv_push_bytes`,
  `process_find_in_path`, `process_exec`, `process_run`, `process_run_io`,
  `process_run_flags`, `process_run_to_file`, `process_capture`,
  `process_mkdir_p`).
- `fs.dew`: Capability-oriented synchronous filesystem (`pub opaque` `Dir`,
  `File`, `DirIter`, thin newtype `OpenFlags`, plus `FileStat`, `SeekFrom`,
  `FileKind`) with `fs_cwd`, `fs_preopen`, `dir_open_dir`, `dir_open_file`,
  `dir_open_file_flags*` (`dir.open_with*`), `fs_open_flags*` (`File::open_with*`),
  `dir_stat`, `dir_mkdir`, `dir_mkdir_all`, `dir_rmdir`, `dir_remove_file`,
  `dir_remove_all`, `dir_copy_file_bytes`, `dir_walk*`, `dir_write_atomic*`,
  `dir_create_temp_dir`/`file`, `dir_read_all`/`write_all`, `dir_rename`,
  `dir_iter_open`/`next`/`close`, `*_bytes` overloads, CWD shortcuts
  (`fs_exists*`, `fs_is_file*`, `fs_is_dir*`, `fs_file_size*`, `fs_file_mtime*`,
  `fs_unlink*`, `fs_read_all*`, `fs_write_all*`, `fs_write_atomic*`,
  `fs_copy_file*`, `fs_walk*`, `fs_remove_all*`), file
  read/write/seek/sync ops, and stream adapters (`file_reader`, `file_writer`).
  Backed by zero-libc Linux syscalls, WASI Preview 1, and native WASI 0.2.
- `sockets.dew`: Typed IPv4/IPv6 sockets (`IpAddr`, `SocketAddr`, `pub opaque`
  `TcpStream`, `TcpListener`, `UdpSocket`, `Shutdown`) with pure-Dew
  `ip_parse*`/`ip_format`/`socket_addr_parse*`/`socket_addr_format`,
  `net_resolve_first[_bytes]`, `net_resolve_all[_bytes]`/`net_resolved_get`,
  TCP stream/listener ops, `tcp_reader`/`tcp_writer`, and full UDP datagram
  operations on Linux (zero libc) and pure adapter-free WASI 0.2.
- `tls.dew`: Host-supported TLS (`pub opaque` `TlsStream`) with strict peer
  certificate and hostname verification (`tls_connect`, `tls_connect_bytes`,
  `tls_connect_with_ca`, `tls_alpn`, `tls_reader`, `tls_writer`, `tls_shutdown`,
  `tls_close`, structured [`https_send`](../docs/guide/05-stdlib-handbook.md#host-tls-13--streaming-https-stdlibtlsdew)
  / `https_send_follow` capturing response headers + body with `https_header_get`,
  and `https_request`).
  On Linux, `dewlink` automatically links the host OpenSSL provider
  only when `ds_tls_*` symbols are referenced; non-TLS binaries remain 100% static
  and zero-libc.

Run `just check-io-net-tls-wasi2` to verify streams, sync FS, IPv4/IPv6 TCP + UDP,
pure adapter-free WASI 0.2 (`wasm32-wasip2`), static zero-libc preservation, and
end-to-end host TLS 1.3 + HTTPS.

## Native systems and kernel foundation modules

Zero-allocation, freestanding- and kernel-profile-safe (`--os=none --profile=kernel`)
modules built on transparent opaque single-variant ADTs, `#repr(C)`/`#align(N)`
layouts, `Option<NonNull<T>>` zero-niche optimization, and explicit `unsafe` blocks:

- `ptr.dew`: Opaque transparent pointer abstractions `Ptr<t>`, `MutPtr<t>`, and
  `#non_zero NonNull<t>` with typed arithmetic (`ptr_add`, `ptr_sub`, `ptr_offset`,
  `ptr_byte_offset`, `ptr_diff`), alignment checks, casts, aligned/unaligned/volatile
  reads and writes, bulk memory copy/move/set, and zero-niche `Option<NonNull<t>>`
  constructors (`non_null_new`, `non_null_from_addr`).
- `slice.dew`: Two-word `#repr(C)` non-owning native slices `Slice<t>` and
  `MutSlice<t>` with checked (`slice_get`, `slice_at`, `mut_slice_set`, `slice_subrange`)
  and `unsafe` unchecked indexing plus bulk fill/copy helpers. Requires `ptr.dew`.
- `addr.dew`: Nine distinct opaque zero-overhead address-domain types (`PhysAddr`,
  `VirtAddr`, `PageAddr`, `FrameId`, `DmaAddr`, `UserPtr<t>`, `MmioPtr<t>`,
  `PerCpuPtr<t>`, `Handle<t>`) preventing accidental domain mixing at compile time.
  Requires `ptr.dew`.
- `atomic.dew`: Explicit-ordering `AtomicU32`, `AtomicU64`, `AtomicUSize`, and
  `AtomicBool` (`U32`-backed) wrappers with Relaxed/Acquire/Release/AcqRel/SeqCst
  operations, compiler/hardware fences, `SpinLock`, `Once`, `RwSpinLock`,
  `WaitGroup`, and lock-free `SpscRing`. Requires `ptr.dew`.
- `alloc_foundation.dew`: Seven caller-backed, zero-heap allocators and intrusive
  kernel data structures: `BumpAllocator`, `ObjectPool<t>`, `FrameBitmapAllocator`,
  `IntrusiveList`, `IntrusiveAvlTree` (with full BST/height/balance/parent invariant
  verification), `RingBuffer<t>`, and 4 KiB page-sized `SlabAllocator<t>` with
  empty-page reclamation. Requires `ptr.dew` and `addr.dew`.

Run `just check-native-memory` to run the full positive, negative, cross-module
opacity, native allocator execution, `llvm-objdump` codegen inspection, and
bare-metal `--os=none --profile=kernel` ELF verification suite.
