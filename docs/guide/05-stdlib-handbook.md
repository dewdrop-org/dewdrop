# Standard Library Handbook

Dew's standard library lives in [`stdlib/`](../../stdlib/) as ordinary `.dew` source files—some implemented in pure Dew, and others backed by fast, checked runtime intrinsics (`extern "rt"`).

---

## 1. How to Include Standard Library Modules

The `dew` CLI (`dew build`, `dew run`, `dew check`, `dew test`, `dew bench`, `dew compile`, and `dew dump ir`) and the VS Code LSP **automatically resolve standard library modules and their transitive dependencies**—with zero language syntax changes:

```sh
dew run app.dew          # automatically includes referenced stdlib modules + transitive deps
dew build -o app app.dew
dew test app_test.dew
```

### Explicit `dew.json` `"stdlib"` manifest list

Projects can also pin stdlib modules explicitly in `dew.json` (accepting bare stems like `"io"` or filenames like `"io.dew"`). Transitive dependencies are expanded automatically:

```json
{
  "name": "@example/app",
  "version": "0.1.0",
  "stdlib": ["io", "fs", "json"]
}
```

### Safety rules & opt-out

- **Opt out:** Pass `--no-auto-stdlib` to disable symbol-based auto-resolution (explicit `dew.json` `"stdlib"` entries and CLI file arguments still apply).
- **Collision safety:** Auto-resolution never includes a stdlib module if any of its top-level declarations collide with a symbol declared in your own sources, and skips `freestanding;` compilation units.
- **No duplicates:** Explicit `stdlib/*.dew` file arguments (e.g. `dew build app.dew stdlib/io.dew stdlib/bytes.dew stdlib/types.dew`) are deduplicated cleanly against auto-resolved modules.
- **Explicit-only modules:** `wasi.dew`, `facet.dew`, `option.dew`, and the low-level `unsafe`/opaque systems modules (`ptr.dew`, `addr.dew`, `slice.dew`, `atomic.dew`, `alloc_foundation.dew`) are never auto-included (`Option` is already in the prelude; list the others explicitly in `dew.json` `"stdlib"` or on the CLI when needed).
- **Direct compiler invocation:** When invoking `build/dewdrop-dew` directly (without `dew build`/`run`/`check`/`test`/`bench`/`compile`/`dump ir`), pass the `.dew` files explicitly:

```sh
build/dewdrop-dew app.dew stdlib/bytes.dew stdlib/json.dew > build/app.o
```

### Dependency rule

Across all **63** stdlib modules, the shared dependency modules are **`stdlib/bytes.dew`**, **`stdlib/types.dew`**, **`stdlib/io.dew`**, **`stdlib/args.dew`**, **`stdlib/env.dew`**, **`stdlib/path.dew`**, **`stdlib/fs.dew`**, **`stdlib/time.dew`**, **`stdlib/math.dew`**, **`stdlib/fast_sort.dew`**, **`stdlib/ptr.dew`**, and **`stdlib/addr.dew`**:

| If you use... | Also include |
| --- | --- |
| `args.dew`, `binbuf.dew`, `buffers.dew`, `diff.dew`, `env.dew`, `files.dew`, `http.dew`, `net.dew`, `regex.dew`, `strlist.dew`, `url.dew` | `stdlib/bytes.dew` |
| `flags.dew` | `stdlib/bytes.dew`, `stdlib/args.dew` |
| `btree.dew`, `fast_sort.dew` | `stdlib/types.dew` |
| `io.dew` | `stdlib/types.dew`, `stdlib/bytes.dew` |
| `fs.dew`, `sockets.dew`, `tls.dew` | `stdlib/types.dew`, `stdlib/bytes.dew`, `stdlib/io.dew` |
| `log.dew` | `stdlib/bytes.dew`, `stdlib/env.dew`, `stdlib/types.dew`, `stdlib/io.dew`, `stdlib/time.dew` |
| `stats.dew` | `stdlib/bytes.dew`, `stdlib/types.dew`, `stdlib/io.dew`, `stdlib/fast_sort.dew`, `stdlib/math.dew` |
| `process.dew` | `stdlib/bytes.dew`, `stdlib/types.dew`, `stdlib/io.dew`, `stdlib/env.dew`, `stdlib/path.dew`, `stdlib/fs.dew` |
| `addr.dew`, `atomic.dew`, `slice.dew` | `stdlib/ptr.dew` |
| `alloc_foundation.dew` | `stdlib/ptr.dew`, `stdlib/addr.dew` |
| `arena.dew`, `arrays.dew`, `base64.dew`, `bitset.dew`, `bloom.dew`, `bytes.dew`, `compress.dew`, `crypto.dew`, `csv.dew`, `deque.dew`, `disjoint_set.dew`, `facet.dew`, `fenwick.dew`, `fmt.dew`, `glob.dew`, `hash.dew`, `heap.dew`, `hex.dew`, `json.dew`, `lru.dew`, `math.dew`, `numbers.dew`, `option.dew`, `path.dew`, `platform.dew`, `ptr.dew`, `random.dew`, `semver.dew`, `sort.dew`, `swar.dew`, `time.dew`, `toml.dew`, `trie.dew`, `types.dew`, `utf8.dew`, `uuid.dew`, `wasi.dew`, `yaml.dew` | *(standalone — `Option` and `Result` are built into the compiler prelude)* |

> **Target-specific raw Wasm ABI files:** `stdlib/wasi.dew` and `stdlib/facet.dew` declare raw `extern "std:wasi"` / `extern "std:facet"` host imports; do not combine them with each other or with `stdlib/args.dew` (which declares `args_get`).

*(For `fs.dew` and `sockets.dew` on WASI 0.2, link with `scripts/link_wasm.py --wasi2` or run `dew test -Dtarget=wasm32-wasip2`. For legacy `net.dew`/`http.dew` on Wasm, link with `--wasi-sockets-adapter`; see [Networking, Streams, FS & TLS](#10-zig-style-streams-sync-fs-ipv4ipv6-sockets-and-host-tls).)*

---

## 2. Shared Conventions

The entire standard library follows a consistent, zero-surprise style:

1. **Append to caller-owned buffers:** Formatting, encoding, decoding, and reading functions take `output: Ref<Array<U8>>` (or `Ref<Array<U32>>`) and **append** to it. That lets you assemble large outputs into one buffer with zero extra allocations.
2. **Atomic rollback on error:** Fallible appending functions (`base64_decode`, `hex_decode`, `read_file`, `builder_finish`, `json_parse`, `json_print`, `url_parse`, `http_request`, `time_iso_utc`) leave your output array **completely intact** when they fail.
3. **Mutating helpers return the new length:** Functions like `array_extend`, `bytes_append_string`, `append_u32_decimal`, `sort_u32`, `deque_push_back`, and `heap_push` return the resulting `U32` length.
4. **Fallback-based containers:** `hash`, `deque`, and `heap` lookups/pops take a caller-chosen `fallback: U64` so they stay lightweight and non-allocating; use `*_contains` or `*_len` when you need to distinguish an empty/missing entry from a stored fallback value.
5. **Type-namespaced methods (54 of 55 auto-resolved modules) & transparent aliases vs. thin newtypes:**
   - **Nominal `struct`, `pub opaque`, and thin single-value newtype `enum` types** (such as `Duration`, `Instant`, `OpenFlags`, `ProcFlags`, `ByteSpan`, `DiffOp`, `Crc32`, `Fnv1a64`, `Adler32`, `BinBuf`, `BinReader`, `PathBuf`, `LineScanner`, `CsvReader`, `CsvWriter`, `Utf8Iter`, `HeaderIter`, `ParsedUrl`, `Command`, `JsonError`, `JsonDoc`, `JsonVal`, `Logger`, `LogLevel`, `LogFormat`, `RegexError`, `Dir`, `File`, `TcpStream`, `TcpListener`, `UdpSocket`, `TlsStream`, `Uuid`, `SemVer`, `DateTimeUtc`, `SlotKey`, `MiniBloom`, `Ordering`, `IpAddr`, `SocketAddr`, `PhysAddr`, `Ptr<t>`, `Atomic*`, `SpinLock`, `Option<t>`, `Result<t, e>`) support both qualified `Type::method(...)` calls and `value.method(...)` dot-call syntax with automatic `T` ↔ `Ref<T>` value/ref aliasing (thin newtypes over `&Array<T>` or scalars compile with zero runtime overhead and zero `OP_OBJECT_COPY`).
   - **Nominal zero-copy `<Type>Handle` thin newtypes (Wave E3):** All 28 flat backing-array aliases across 20 modules (`HashMap`, `HashSet`, `StringMap`, `StringSet`, `Deque`, `BinaryHeap`, `MaxHeap`, `BitSet`, `BTreeMap`, `BTreeSet`, `BloomFilter`, `DisjointSet`, `FenwickTree`, `LruCache`, `SlotMap`, `Interner`, `ByteTrie`, `Reader`, `Writer`, `ByteBuffer`, `StringBuilder`, `StringList`, `Flags`, `YamlDoc`, `TomlDoc`, `JsonState`, `Sha256State`, `SplitMix64`) now also provide paired `pub opaque enum <Type>Handle` zero-copy borrowed handles (`HashMapHandle`, `DequeHandle`, `ReaderHandle`, `WriterHandle`, `FlagsHandle`, `YamlDocHandle`, `TomlDocHandle`, etc.) constructed via `<Type>::handle(&backing)` or `<Type>Handle::from_raw(&backing)`, with full dot-call method syntax (`m.put(k, v)`, `r.stream_all(w)`, `ydoc.parse(&src)`) and `h.as_raw()` escape hatch back to `&Array<T>` with zero `object.copy`.
   - **Intentionally transparent `type` aliases** — integer lane aliases (`Swar32 = U32`, `Swar64 = U64`) and the owned flat backing-array storage aliases (`HashMap = Array<U64>`, `Flags = Array<U8>`, `YamlDoc = Array<U32>`, etc., plus their `Ref<Array<...>>` view aliases) — remain transparent so existing callers keep direct operator and checked-array compatibility (`Flags::parse(&cli)`, `HashMap::put(&m, k, v)`, `Swar64::has_zero_u8(w)`). Wrap `&backing` in `<Type>::handle(&backing)` whenever you want compile-time nominal type safety and dot-call ergonomics.
   - **Built-in/prelude namespaces** (`Array::`, `String::`, `U8::`, `U32::`, `I32::`, `U64::`, `I64::`, `F32::`, `F64::`, `Option::`, `Result::`): `dew` auto-resolves on qualified `Type::method` calls and stdlib-declared types; bare dot-calls on built-ins (`xs.reverse()`, `s.starts_with(...)`, `x.sqrt()`) require at least one qualified `Type::method` reference or an explicit `"stdlib"` entry in `dew.json`.

---

## 3. Numbers, Math & Formatting (`stdlib/numbers.dew`, `stdlib/math.dew`)

`stdlib/numbers.dew` provides checked whole-string and `Ref<Array<U8>>`/slice parsers (rejecting `null`, empty input, non-digits, and overflow), 0-ULP exact Eisel-Lemire + BigInt float parsing (`F64` and `F32`), Ryu shortest-round-trip float formatting, and zero-temp-alloc 2-digit LUT integer formatters for decimal, hex, binary, arbitrary radix (`2..36`), and narrow integers (`U8`/`I8`/`U16`/`I16`):

| Function | Signature | Notes |
| --- | --- | --- |
| `parse_{u32,u64,i32,i64}_decimal[_bytes\|_slice]` | `(...) -> Option<T>` | Whole-string, buffer, or `[start, end)` slice decimal parsing (`U32::parse`, `I64::parse`, ...) |
| `parse_{u8,i8,u16,i16}_decimal_slice` | `(buf, start, end) -> Option<T>` | Checked narrow-integer slice parsing (`U8::parse_slice`, ...) |
| `parse_{u32,u64}_hex[_bytes\|_slice]` / `parse_u64_radix_slice` | `(...) -> Option<U32 \| U64>` | Hexadecimal and base-2..36 unsigned parsers |
| `parse_{f64,f32}[_bytes\|_slice]` | `(...) -> Option<F64 \| F32>` | 0-ULP exact Eisel-Lemire + BigInt decimal/scientific parsing plus `+/-inf` and `nan` (`F64::parse*`, `F32::parse*`) |
| `append_{u32,u64,i32,i64}_decimal` | `(output, value) -> U32` | Zero-temp-alloc 2-digit LUT ASCII formatting; returns new length |
| `append_{u32,u64}_hex[_padded]` / `append_{u32,u64}_bin` | `(output, value[, upper]) -> U32` | Hex (compact or zero-padded) and binary integer formatting |
| `append_{f64,f32}_decimal` / `append_f64_fixed` | `(output, val[, decimals]) -> U32` | Ryu shortest-round-trip decimal formatting and fixed-point formatting (`nan`/`inf` safe) |
| `{u32,u64,i32,i64}_{checked,saturating}_*`, `u64_mul_hi` | `(a, b) -> Option<T> \| T` | Checked, saturating, and 128-bit high-word integer arithmetic (`U32::checked_add`, ...) |

`stdlib/math.dew` provides zero-libc pure IEEE-754 table-driven transcendentals (`MATH_PI`, `MATH_TAU`, `MATH_E`, `MATH_LN2`, `MATH_SQRT2`, `f64_sqrt`, `f64_cbrt`, `f64_exp`/`expm1`, `f64_ln`/`log1p`/`log2`/`log10`, `f64_pow`, `f64_sin`/`cos`/`tan` with exact Payne-Hanek large-angle reduction up to `F64::MAX`, `f64_atan`/`atan2`/`asin`/`acos`, `f64_sinh`/`cosh`/`tanh`, `f64_hypot`, `f64_erf`/`erfc`, `f64_from_f32`/`f32_from_f64`, full `f32_*` transcendentals, rounding, classification), portable integer bit operations (`rotl`/`rotr`, `clz`/`ctz`, `popcnt`, `bswap16/32/64`, `is_pow2`, `next_pow2`), and `F64::*` / `F32::*` / `U32::*` / `U64::*` / `U16::bswap` type-namespaced methods—all gated by a strict ULP accuracy suite (`scripts/check_math_ulp.py`: `0 ULP` `sqrt`, `<= 1 ULP` `exp`/`ln`, `<= 2 ULP` trig/hyperbolic/log/cbrt/hypot, `<= 3 ULP` `tan`/`pow`).

```dew
test "parse and format integers" {
    let parsed = parse_i32_decimal("-42")
    assert(parsed is Some(-42))
    assert(parse_u32_decimal("999999999999") is None)

    let out: Array<U8> = []
    append_i32_decimal(&out, -42)
    assert(out.len == 3 && out[0] == 45u8 && out[1] == 52u8 && out[2] == 50u8)
}
```

---

## 4. Arrays & Sorting (`stdlib/arrays.dew`, `stdlib/sort.dew`)

### `stdlib/arrays.dew`

| Function | Signature | Notes |
| --- | --- | --- |
| `array_extend<t>` | `(output: Ref<Array<t>>, input: Ref<Array<t>>) -> U32` | Appends all items from `input` (self-extend safe) |
| `array_repeat<t>` / `array_fill<t>` | `(items: Ref<Array<t>>, value: t[, count]) -> U32` | Pushes `count` copies or overwrites every element |
| `array_copy<t>` | `(input: Ref<Array<t>>) -> Array<t>` | Returns an independent copy |
| `array_copy_range<t>` | `(input: Ref<Array<t>>, first: U32, stop: U32) -> Array<t>` | Copies `[first, stop)`; asserts valid bounds |
| `array_reverse<t>` | `(items: Ref<Array<t>>) -> U32` | Reverses in place |
| `array_index_{u8,u32,i32,u64,i64,f32,f64}` / `array_contains_*` | `(items: Ref<Array<T>>, sought: T)` | First matching index or membership test |
| `array_{truncate,clear,pop,swap_remove,reserve}_{u8,u32,i32,u64,i64,f32,f64}` | `(items: Ref<Array<T>>, ...)` | In-place length, pop, O(1) swap-remove, and reserve helpers (including `Array::*` methods and native `F32`/`F64` arrays) |

### `stdlib/sort.dew`

These functions sort integer arrays in ascending order using in-place introsort.

- `sort_u8(items: Ref<Array<U8>>) -> U32`
- `sort_u32(items: Ref<Array<U32>>) -> U32`
- `sort_i32(items: Ref<Array<I32>>) -> U32`
- `sort_u64(items: Ref<Array<U64>>) -> U32`
- `sort_i64(items: Ref<Array<I64>>) -> U32`

```dew
test "sorting and reversing arrays" {
    let nums: Array<I32> = [30, -5, 42, 0]
    sort_i32(&nums)
    assert(nums[0] == -5 && nums[1] == 0 && nums[2] == 30 && nums[3] == 42)
    array_reverse(&nums)
    assert(nums[0] == 42 && nums[3] == -5)
}
```

---

## 5. Bytes, Strings, Builders & Binary Buffers (`bytes.dew`, `buffers.dew`, `binbuf.dew`)

### `stdlib/bytes.dew`

Backed by packed 1-byte `Array<U8>` storage (64-byte aligned base + 64-byte zeroed slack) and freestanding SWAR/SIMD bulk kernels (`ds_bytes_equal`, `ds_bytes_compare`, `ds_bytes_find_byte`, `ds_bytes_rfind_byte`, `ds_bytes_find_slice`, `ds_bytes_append_slice`, `ds_bytes_ascii_case`, `ds_bytes_eq_ci`, `ds_bytes_fill`). Also provides `U8::is_ascii_*` / `U8::to_ascii_*` and `String::eq` / `compare` / `starts_with` / `ends_with` / `find` / `contains` type-namespaced methods.

| Function | Signature | Notes |
| --- | --- | --- |
| `bytes_equal` | `(left: String, right: String) -> Bool` | Null-safe (`null == null` is `true`) |
| `bytes_compare` | `(left: String, right: String) -> I32` | Asserts non-null; returns `-1`, `0`, or `1` |
| `bytes_starts_with` / `bytes_ends_with` | `(value: String, affix: String) -> Bool` | Returns `false` if either is `null` |
| `bytes_find` / `bytes_find_from` | `(value: String, needle: String[, first: U32]) -> Option<U32>` | Linear-time KMP substring search |
| `bytes_contains` | `(value: String, needle: String) -> Bool` | Substring test |
| `bytes_append_string` | `(output: Ref<Array<U8>>, value: String) -> U32` | Asserts `value != null`; copies bytes into `output` |
| `bytes_append` | `(output: Ref<Array<U8>>, value: Array<U8>) -> U32` | Appends an `Array<U8>` |
| `ascii_lower` / `ascii_upper` / `ascii_is_*` | `(byte: U8) -> U8 \| Bool` | ASCII letter case folding and classification (`digit`, `hex`, `alpha`, `alnum`, `space`, `upper`, `lower`) |
| `bytes_append_ascii_lower` / `bytes_append_ascii_upper` | `(output: Ref<Array<U8>>, value: String) -> U32` | Asserts non-null; appends ASCII-folded bytes |
| `bytes_buf_*` / `bytes_slice_*` | `(buf: Ref<Array<U8>>, ...)` | Zero-copy SWAR-accelerated `Array<U8>` and `[start, end)` slice parity: `clear`, `truncate`, `reserve`, self-append-safe `bytes_append_buf`, `equal`/`eq_str`/`eq_ci`/`compare`, `starts_with`/`ends_with`, `find_byte`/`rfind_byte`/`bytes_buf_find`/`find`/`contains`, `trim*`, `split_once`, `replace`, `to_ascii_lower`/`upper` |

### `stdlib/buffers.dew` *(requires `bytes.dew`)*

Types: `type ByteBuffer = Array<U8>`, `type StringBuilder = Array<U8>`.

| Function | Signature | Notes |
| --- | --- | --- |
| `buffer_new` | `() -> ByteBuffer` | Empty byte buffer |
| `buffer_len` | `(buffer: Ref<Array<U8>>) -> U32` | Current byte length |
| `buffer_reserve` | `(buffer: Ref<Array<U8>>, capacity: U32) -> Bool` | Pre-reserves capacity in runtime storage |
| `buffer_push` | `(buffer: Ref<Array<U8>>, byte: U8) -> U32` | Appends one byte |
| `buffer_append_zeros` | `(buffer: Ref<Array<U8>>, count: U32) -> U32` | Appends `count` zero-filled bytes and returns the new length |
| `buffer_append_zero_words` | `(output: Ref<Array<U32>>, count: U32) -> U32` | Appends `count` zero-valued U32 elements and returns the new length |
| `buffer_append` | `(buffer: Ref<Array<U8>>, input: Ref<Array<U8>>) -> U32` | Safe even for self-append (`buffer_append(&b, &b)`) |
| `builder_new` | `() -> StringBuilder` | Empty UTF-8 string builder |
| `builder_append` | `(builder: Ref<Array<U8>>, text: String) -> U32` | Appends a `String` |
| `builder_finish` | `(builder: Ref<Array<U8>>, utf8: Ref<Array<U8>>) -> Bool` | Validates UTF-8 (SIMD-accelerated); appends copy to `utf8` or returns `false` leaving `utf8` untouched |

```dew
test "building validated UTF-8 text" {
    let b = builder_new()
    builder_append(&b, "dew")
    builder_append(&b, "drop")
    let out: Array<U8> = []
    assert(builder_finish(&b, &out))
    assert(out.len == 7 && out[0] == 100u8)
}
```

### `stdlib/binbuf.dew` *(requires `bytes.dew`)*

Portable typed binary buffer builder and reader backed by `Array<U8>` (`pub enum Endian { Little; Big }`), plus zero-overhead thin newtypes **`BinBuf`** (`BinBuf::new(&raw)` with dot-call `.write_u8`/`.write_u16_{le,be}`/`.write_u32_{le,be}`/`.write_u64_{le,be}`/`.write_f32_le`/`.write_f64_le`/`.write_uleb64`/`.write_sleb64`/`.write_bytes`/`.write_str`/`.patch_u32_le`/`.align`/`.len`/`.is_empty`/`.clear`/`.as_bytes`) and **`BinReader`** (`BinReader::new(&st, len)` with `.pos`/`.remaining`/`.is_eof`/`.skip`/`.peek_u8`/`.read_*`/`.read_uleb64`/`.read_sleb64`/`.read_bytes`/`.match_magic`):

- **Construction & layout:** `binbuf_new`, `binbuf_with_cap`, `binbuf_len`, `binbuf_reserve`, `binbuf_clear`, `binbuf_truncate`, `binbuf_write_zeros`, `binbuf_write_fill`, `binbuf_align`.
- **Typed writes & LEB128:** `binbuf_write_{u8,i8,bool}`, endian-specific `binbuf_write_{u16,i16,u32,i32,f32,u64,i64,f64,usize,isize}_{le,be}` (and `Endian`-parameterized overloads), `binbuf_write_{uleb32,uleb64,sleb64}`, fixed byte arrays (`binbuf_write_fixed16/32/64`), and bulk typed arrays (`binbuf_write_*_array_{le,be}`).
- **In-place patching, LEB128 & checked/cursor reads:** `binbuf_patch_*` helpers for backpatching lengths/offsets, `Endian`-parameterized `binbuf_read_*` decoders, non-trapping `binbuf_try_read_*` (`Option`), advancing `Ref<U32>` cursor `binbuf_take_*`, and checked `binbuf_read_{uleb32,uleb64,sleb64}` decoders.

### `stdlib/utf8.dew` & `stdlib/strlist.dew`

- **`stdlib/utf8.dew`** *(standalone)*: SWAR/SIMD-accelerated UTF-8 validation (`ds_utf8_valid`, `utf8_is_valid`), zero-copy `Utf8Iter` cursor (`Utf8Iter::new(&st, len)`, `.next(&buf) -> Option<Utf8Decode>`, `.pos()`), `Utf8::*` static namespace, `Utf8Decode`, `utf8_decode_next`, `utf8_encode_char`, `utf8_char_count`, `utf8_is_char_boundary`, `utf8_to_utf16le`, and `utf16le_to_utf8` (matching Dew's `w"..."` literals).
- **`stdlib/strlist.dew`** *(requires `bytes.dew`)*: Single-slot NUL-separated `StringList` (`strlist_new`, `strlist_clear`, `strlist_push_str`, `strlist_push_bytes`, `strlist_push_slice`, `strlist_count`, `strlist_get`, `strlist_contains`, `strlist_contains_str`, `strlist_sort`).

---

## 6. Collections (`stdlib/hash.dew`, `stdlib/deque.dew`, `stdlib/heap.dew`)

### Hash Maps & Sets (`stdlib/hash.dew`)

Swiss-SWAR 8-way parallel control-byte hash tables (87.5% load factor, in-place rehashing, packed 1B/byte string pool, register fast-path for <=16-byte string keys) backed by freestanding runtime kernels. String keys must be non-null (`assert(key != null)`) and are copied into the map's backing `Array<U64>` storage.

Types: `HashMap`, `HashSet`, `StringMap`, `StringSet` (all aliases for `Array<U64>`; borrow parameter alias `Table = Ref<Array<U64>>`).

| Family | Operations |
| --- | --- |
| **`U64` → `U64` Map** | `map_new()`, `map_put(&m, k, v) -> Bool` (`true` if newly inserted), `map_get(&m, k, fallback) -> U64`, `map_get_opt(&m, k) -> Option<U64>`, `map_get_or_insert(&m, k, def)`, `map_contains(&m, k) -> Bool`, `map_remove(&m, k) -> Bool`, `map_len(&m) -> U32`, `map_reserve`, `map_clear`, `map_keys`, `map_values` |
| **`U64` Set** | `set_new()`, `set_add(&s, k) -> Bool`, `set_contains(&s, k) -> Bool`, `set_remove(&s, k) -> Bool`, `set_len(&s) -> U32` |
| **`String` → `U64` Map** | `string_map_new()`, `string_map_put(&m, k, v)`, `string_map_get(&m, k, fallback)`, `string_map_get_opt`/`get_slice_opt`, `string_map_get_or_insert`, `string_map_inc`, `string_map_contains`, `string_map_remove`, `string_map_len`/`is_empty`/`reserve`, plus zero-copy `*_slice` variants |
| **`String` Set** | `string_set_new()`, `string_set_add(&s, k)`, `string_set_contains(&s, k)`, `string_set_remove(&s, k)`, `string_set_len`/`is_empty`/`reserve`, plus `*_slice` variants |

```dew
test "string hash map" {
    let scores = string_map_new()
    assert(string_map_put(&scores, "alice", 42u64))
    assert(!string_map_put(&scores, "alice", 100u64)) // updated existing key
    assert(string_map_get(&scores, "alice", 0u64) == 100u64)
    assert(string_map_contains(&scores, "alice"))
    assert(string_map_remove(&scores, "alice"))
    assert(string_map_len(&scores) == 0)
}
```

### Circular Deque (`stdlib/deque.dew`)

In-place growing circular ring buffer of `U64` values (`type Deque = Array<U64>`, `type Ring = Ref<Array<U64>>`):

- `deque_new() -> Deque`, `deque_len(queue: Ring) -> U32`, `deque_clear(queue: Ring)`
- `deque_push_front` / `deque_push_back`, `deque_get` / `deque_set`, `deque_rotate_left` / `deque_rotate_right`
- `deque_peek_front` / `deque_peek_back`, `deque_pop_front` / `deque_pop_back` (plus `Option<U64>` variants)

`deque_drain_front(queue, output, limit)` appends up to `limit` front entries to a caller-owned `Array<U64>` in FIFO order. It returns the number transferred. Passing the queue itself as the output transfers zero entries.

### Binary Min-Heap & Max-Heap (`stdlib/heap.dew`)

Cache-friendly **4-ary** heap ordered by `U64` (`type BinaryHeap = Array<U64>`, `type MaxHeap = Array<U64>`, `type Heap = Ref<Array<U64>>`):

- Min-heap: `heap_new()`, `heap_with_capacity(cap)`, `heap_from_array(&vals)` ($O(N)$ Floyd heapify), `heap_len`, `heap_is_empty`, `heap_clear`, `heap_push`, `heap_peek`, `heap_pop`, `heap_push_pop`, `heap_replace`, `heap_peek_opt`, `heap_pop_opt`
- Max-heap: `max_heap_new()`, `max_heap_with_capacity(cap)`, `max_heap_from_array(&vals)`, `max_heap_len`, `max_heap_is_empty`, `max_heap_clear`, `max_heap_push`, `max_heap_peek`, `max_heap_pop`, `max_heap_push_pop`, `max_heap_replace`, `max_heap_peek_opt`, `max_heap_pop_opt`

> **Priority queue tip:** Pack `(payload, priority)` with `u32_pair(payload, priority)` so priority occupies the high 32 bits! Smaller priorities pop first, and `u32_low(item)` recovers your payload.

### Core Algebraic Types & SWAR (`stdlib/types.dew`, `stdlib/swar.dew`)

- **`stdlib/types.dew`**: `Ordering` (`Less`, `Equal`, `Greater`), `Either<l, r>`, `ControlFlow<b, c>`, `Bound<t>` (`Unbounded`, `Included`, `Excluded`), `EntryState<v>`, `SearchResult` (`Found`, `Missing`), `CollectionError`, `IoError`, `Poll<t>`, `Range<t>`, numeric `cmp_*`/`min_*`/`max_*`/`clamp_*`, and generic `option_*`/`result_*`/`either_*`/`control_*` combinators.
- **`stdlib/swar.dew`**: Pure register-parallel `Swar32` (4×`U8` / 2×`U16`) and `Swar64` (8×`U8` / 4×`U16` / 2×`U32`) operations (`splat`, `extract`, `replace`, `add`, `sub`, `eq`, `bitmask`, `find_zero`, `find_byte`, `popcnt`, `ctz`).

### Extended High-Performance Collections

All extended collections occupy a **single** checked `Array<U64>` (or `Array<I64>`) scratch slot and delegate hot loops to freestanding Dew runtime kernels (`runtime/checked/collections_*.dew`):

| Module | Types | Highlights |
| --- | --- | --- |
| `stdlib/btree.dew` *(needs `types.dew`)* | `BTreeMap`, `BTreeSet` | Order-16 flat-pool B-Tree (15 keys/node), `put`/`get`/`remove`, `min`/`max`/`pop_min`/`pop_max`, `lower_bound`/`upper_bound`, `Bound<U64>` range scans |
| `stdlib/bitset.dew` | `BitSet` | 64 bits/word, 128-bit SIMD `bitset_and`/`or`/`xor`/`and_not`, SWAR `bitset_count`, $O(\text{popcount})$ `bitset_next_set` / `bitset_next_set_or` |
| `stdlib/arena.dew` | `SlotMap`, opaque `SlotKey` | Generational sparse-to-dense arena with ABA protection, `pub opaque` thin-newtype `SlotKey`, $O(1)$ insert/get/delete, contiguous dense iteration |
| `stdlib/lru.dew` | `LruCache` | Fixed-capacity $O(1)$ LRU cache (SWAR hash index + intrusive doubly-linked list), zero post-init allocations, `lru_peek`, hit/miss stats |
| `stdlib/disjoint_set.dew` | `DisjointSet` | Union-Find with iterative path-halving + union-by-size, `dsu_connected`, `dsu_component_size`, `dsu_components`, `dsu_add`, `dsu_reset` |
| `stdlib/fenwick.dew` | `FenwickTree` | Binary Indexed Tree (`I64`), $O(N)$ `fenwick_from_array`, $O(\log N)$ `fenwick_add`, `fenwick_prefix_sum`, `fenwick_range_sum`, binary-lifted `fenwick_lower_bound` |
| `stdlib/trie.dew` | `Interner`, `ByteTrie` | $O(1)$ packed UTF-8 string interner (`U32` symbol IDs) + compact 24B/node prefix trie with `trie_prefix_count` and `trie_longest_prefix` |
| `stdlib/fast_sort.dew` *(needs `types.dew`)* | uses `SearchResult` | Linear-time 8-bit LSD Radix Sort (`fast_sort_u32/i32/u64/i64`), $O(N)$ `fast_sort_u8` counting sort, direct IEEE-754 total-order float sorting & search (`sort_f64`/`sort_f32`/`sort_f64_paired`, `is_sorted_f64`/`f32`, `binary_search_f64`/`f32` plus `sort_f64_bits`/`sort_f32_bits`/`sort_f64_bits_paired`), native `fn`-pointer `sort_{u32,i32,u64,i64}_by`, branchless `binary_search_*`, $O(N)$ `nth_element_*`, `is_sorted_*`, `dedup_*` |
| `stdlib/bloom.dew` | `BloomFilter`, opaque `MiniBloom` | 512-bit cache-line blocked Bloom filter (1 cache line/query + SIMD `bloom_union`) and 64-bit register `pub opaque` `MiniBloom` |

> **Tight-loop tip:** In Dew, aggregate returns such as `Option<T>` allocate a caller-scoped scratch slot (256 slots per activation; non-escaping loop temporaries are reclaimed per iteration). Inside long loops within one function, prefer the zero-scratch scalar helpers (`map_get`, `btree_pop_min_key`, `bitset_next_set_or`, `slotmap_get_or`, `slotmap_delete`, `lru_get`, `binary_search_u64_pos`, `fenwick_lower_bound_raw`).

---

## 7. Codecs, Crypto, Compression, Formats, URLs, JSON, YAML & TOML (`base64.dew`, `hex.dew`, `crypto.dew`, `compress.dew`, `csv.dew`, `glob.dew`, `semver.dew`, `uuid.dew`, `url.dew`, `json.dew`, `yaml.dew`, `toml.dew`)

### Base64, Hex, Pure-Dew Crypto & Compression (`base64.dew`, `hex.dew`, `crypto.dew`, `compress.dew`)

- **Base64 & Hex:** `base64_encode`/`base64_decode` (standard padded, runtime-accelerated), `base64_encode_nopad`/`base64_decode_nopad`, `base64url_encode`/`base64url_decode`, `base64url_encode_nopad`/`base64url_decode_nopad`, and `hex_encode`/`hex_decode`. All decoders roll back `output` on malformed input.
- **Crypto & KDFs (`stdlib/crypto.dew`, standalone, zero libc):** `sha256`/`sha256_hex`, streaming `Sha256State` (`Sha256State::new`/`update`/`update_slice`/`finalize`/`finalize_hex` and `sha256_init`/`update`/`final`/`final_hex`), `sha512`/`sha512_hex`, `sha1`/`sha1_hex`, `hmac_sha256`/`hmac_sha512`/`hmac_sha512_hex`, AVX2 8-way/4-way SIMD-accelerated `blake3`/`blake3_hex`/`blake3_keyed`/`blake3_derive_key`, `hkdf_sha256`/`hkdf_sha256_expand`, `pbkdf2_hmac_sha256`, incremental `crc32`/`crc32_update`, `fnv1a64*`, and constant-time `ct_bytes_equal`.
- **Compression (`stdlib/compress.dew`, standalone, zero libc):** Precomputed `.rodata`-table RFC 1951 `deflate_compress`/`deflate_decompress` (stored, fixed, and dynamic Huffman inflate + LZ77 deflate), RFC 1950 `zlib_compress`/`zlib_decompress` + incremental `adler32`/`adler32_update`, and RFC 1952 `gzip_compress`/`gzip_decompress` (CRC-32 + ISIZE checked, zip-bomb `max_out` capped with atomic rollback).
- **Text/ID Formats (`glob.dew`, `semver.dew`, `csv.dew`, `uuid.dew` — all standalone):**
  - `glob.dew`: iterative O(P×T) path-aware (`*`, `**`, `?`, `[a-z]`, `[!a-z]`, `\`) and raw wildcard matching (`glob_match*`, `glob_match_raw*`).
  - `semver.dew`: SemVer 2.0.0 parsing, precedence comparison, formatting, and range matching (`SemVer::parse*`, `SemVer::compare*`, `SemVer::matches_req*`, and `^`, `~`, `=`, `>`, `>=`, `<`, `<=`, `*`, `,`, `||`).
  - `csv.dew`: RFC 4180 zero-DOM tape row parser, field unescaper, and auto-quoting writer (`csv_parse_row`, `csv_decode_field`, `csv_write_field`, `csv_write_field_str`), plus zero-copy `CsvReader` cursor (`CsvReader::default(&st)`/`new(&st, delim)`, `.next_row(&src, &fields) -> Option<U32>`, `.decode_field(&src, &fields, col, &out)`, `.has_error()`) and `CsvWriter` builder (`CsvWriter::default(&out, &st)`/`new`, `.field(s)`, `.field_bytes(&b)`, `.end_row()`).
  - `uuid.dew`: RFC 9562 16-byte `Uuid` parser, formatter, and v4/v7 constructors (`Uuid::parse*`, `Uuid::format*`, `Uuid::v4_from_bytes`, `Uuid::v7_from_parts`).

### URL Parser, Percent-Encoding & Queries (`stdlib/url.dew`, requires `bytes.dew`)

- **`ParsedUrl` & `Url::*`:** `ParsedUrl::parse(raw)` / `ParsedUrl::parse_bytes(&raw) -> Option<ParsedUrl>` wraps parsed `ByteSpan` offsets with `.scheme(&raw, &out)`, `.host(&raw, &out)`, `.port() -> Option<U32>`, `.path(&raw, &out)`, `.query(&raw, &out)`, `.fragment(&raw, &out)`, `.query_get(&raw, key, &out)`, `.has_query()`, and `.has_fragment()`, alongside `Url::encode`/`decode`/`query_get`/`query_append`.
- Classic free functions: `url_parse`, `url_parse_bytes` (with named `URL_*` offset constants and `URL_ABSENT`), `url_encode`, `url_encode_str`, `url_decode`, `url_decode_slice`, `url_query_get`, and `url_query_append`.

Parses absolute ASCII URLs with an authority (including bracketed IPv6 hosts and optional ports) and appends **13 `U32` words** to `output`:

| Index (relative) | Meaning |
| --- | --- |
| `0, 1` | `scheme` start, exclusive end |
| `2, 3` | `authority` start, exclusive end |
| `4, 5` | `host` start, exclusive end |
| `6, 7` | `path` start, exclusive end |
| `8, 9` | `query` start, exclusive end (without `?`; `4294967295u32` if absent) |
| `10, 11` | `fragment` start, exclusive end (without `#`; `4294967295u32` if absent) |
| `12` | numeric `port` (`4294967295u32` if absent) |

### JSON Tokenizer, Tape Navigator & Pretty-Printer (`stdlib/json.dew`)

Instead of building a heap-allocated DOM, `json.dew` parses UTF-8 JSON into a flat **token tape** of 3 `U32`s per token: `(kind, start_byte, end_byte_excl)`.

| Function | Signature | Return value |
| --- | --- | --- |
| `json_parse` / `json_parse_checked` | `(&src, &tokens) -> U32 \| Result<U32, JsonError>` | `json_parse` returns `0` = OK, `offset + 1` = syntax error, `U32::MAX` = overflow; `json_parse_checked` & `JsonDoc::parse` return structured `JsonError { code; offset }` |
| `JsonDoc` / `JsonVal` | `doc.root().get("k") -> Option<JsonVal>` | Zero-copy handle navigation over `(src, tokens)` with `.get`/`.get_bytes`/`.len`/`.at`/`.as_bool`/`.as_u64`/`.as_i64`/`.as_f64`/`.decode_string`/`.is_*` |
| `json_print` / `json_pretty` | `(input: Ref<Array<U8>>, output: Ref<Array<U8>>[, indent: U32]) -> U32` | Validates & appends compact or pretty-printed JSON; same return codes |
| `json_string_value` / `json_decode_string` | `(...) -> Bool` | Unescapes a string token range (or token index) into UTF-8 bytes |
| `json_quote` | `(input: Ref<Array<U8>>, output: Ref<Array<U8>>) -> Bool` | Appends a quoted JSON string literal from UTF-8 bytes |
| `json_token_count` / `kind` / `start` / `end` / `json_skip` | `(tokens: Ref<Array<U32>>, idx: U32) -> U32` | Tape metadata access and subtree skipping (`JSON_NOT_FOUND` on bounds miss) |
| `json_object_get[_bytes][_pos]` / `json_array_len` / `json_array_get[_pos]` | `(...) -> Option<U32> \| U32` | Direct object key lookup and array element indexing on the token tape |
| `json_token_is_null` / `as_bool` / `as_u64` / `as_i64` / `as_f64` | `(...) -> Bool \| Option<T>` | Typed scalar extraction from token indices |
| `json_writer_new`, `json_write_*` | `(st: Ref<Array<U64>>, out: Ref<Array<U8>>, ...)` | Zero-DOM streaming JSON writer (`JsonState::*`), including shortest round-trip `json_write_f64` / `json_write_f64_field` (emitting `null` for `NaN`/`±Inf`) |

Named token `kind` constants: `JSON_OBJ_BEGIN` (`1`), `JSON_OBJ_END` (`2`), `JSON_ARR_BEGIN` (`3`), `JSON_ARR_END` (`4`), `JSON_STRING` (`5`, range includes quotes), `JSON_NUMBER` (`6`), `JSON_TRUE` (`7`), `JSON_FALSE` (`8`), `JSON_NULL` (`9`), and `JSON_NOT_FOUND` (`4294967295u32`).

```dew
test "tokenize and decode JSON string" {
    let raw: Array<U8> = []
    bytes_append_string(&raw, "{\"name\":\"dew\"}")

    let tokens: Array<U32> = []
    assert(json_parse(&raw, &tokens) == 0)
    // Tokens: 0:{, 1:"name", 2:"dew", 3:}  (4 tokens * 3 words = 12 words)
    assert(tokens.len == 12 && tokens[3] == 5 && tokens[6] == 5)

    let decoded: Array<U8> = []
    assert(json_string_value(&raw, tokens[7], tokens[8], &decoded))
    assert(decoded.len == 3 && decoded[0] == 100u8) // 'd'
}
```

### YAML 1.2 & TOML 1.0 Parsers & Writers (`stdlib/yaml.dew`, `stdlib/toml.dew` — standalone)

Both modules parse UTF-8 source buffers (`src: Ref<Array<U8>>`) into a compact flat node table (`4-word header + 6 U32 words/node`, zero AST/DOM allocations) working identically on native and Wasm, with both free functions and qualified `YamlDoc::*` / `TomlDoc::*` type-namespaced methods:

- **`stdlib/yaml.dew` (`type YamlDoc = Array<U32>`):** YAML 1.2 Core Schema parser, zero-rescan navigator, and writer.
  - Node kinds: `YAML_NONE`, `YAML_NULL`, `YAML_BOOL`, `YAML_INT`, `YAML_FLOAT`, `YAML_STR`, `YAML_SEQ`, `YAML_MAP`; error codes `YAML_OK` / `YAML_ERR_*`.
  - Parse & navigate: `YamlDoc::new()`, `YamlDoc::parse(&src, &doc)`, `YamlDoc::root()`, `YamlDoc::error_code`/`error_pos`/`node_count`, `YamlDoc::node_kind`/`len`/`first_child`/`next_sibling`/`as_raw_bounds`, `YamlDoc::is_null`/`as_bool`/`as_i64`/`as_f64`/`as_str`, `YamlDoc::seq_get`, `YamlDoc::map_get`/`map_get_bytes` (plus `yaml_*` free functions).
  - Writer: `yaml_write_indent`, `yaml_write_str`/`str_lit`, `yaml_write_key`/`key_bytes`, `yaml_write_seq_item`, `yaml_write_bool`/`null`/`i64`/`f64`.
- **`stdlib/toml.dew` (`type TomlDoc = Array<U32>`):** TOML 1.0 parser, dotted-path navigator, and writer.
  - Node kinds: `TOML_NONE`, `TOML_STR`, `TOML_INT`, `TOML_FLOAT`, `TOML_BOOL`, `TOML_DATETIME`, `TOML_ARRAY`, `TOML_TABLE`; error codes `TOML_OK` / `TOML_ERR_*`.
  - Parse & navigate: `TomlDoc::new()`, `TomlDoc::parse(&src, &doc)`, `TomlDoc::root()`, `TomlDoc::error_code`/`error_pos`/`node_count`, `TomlDoc::node_kind`/`len`/`first_child`/`next_sibling`/`as_raw_bounds`/`is_datetime`, `TomlDoc::as_bool`/`as_i64`/`as_f64`/`as_str`, `TomlDoc::array_get`, `TomlDoc::table_get`/`table_get_bytes`, and dotted-path `TomlDoc::path_get(&src, &doc, "server.port")` (plus `toml_*` free functions).
  - Writer: `toml_write_table_header`, `toml_write_array_table_header`, `toml_write_str_value`/`str_lit`, `toml_write_key_str`/`key_str_lit`/`key_i64`/`key_f64`/`key_bool`.

---

## 8. Files & Time (`stdlib/files.dew`, `stdlib/time.dew`)

### Files (`stdlib/files.dew`, requires `bytes.dew`)

Works on native Linux, macOS, and Windows paths, as well as paths relative to WASI Preview 1's first preopened directory (`--dir=.`):

- `read_file(path: String, output: Ref<Array<U8>>, limit: U32) -> Bool` (and `Files::read`/`read_path`) — appends up to `limit` bytes; returns `false` (rolling back `output`) on error or if file exceeds `limit`.
- `write_file(path: String, input: Ref<Array<U8>>) -> Bool` (and `Files::write`/`write_path`) — creates or truncates and writes the entire array.
- `LineScanner` (`LineScanner::new(&st, len)`, `.next(&content) -> Option<ByteSpan>`, `.pos()`, `.is_eof()`) — zero-copy LF/CRLF line cursor returning `ByteSpan` slices without sentinel bit unpacking.
- `file_line(input: Ref<Array<U8>>, first: U32) -> U64` (and `Files::line`) — classic packed-word scanner returning `18446744073709551615u64` (`U64::MAX`) at EOF.

```dew
// Iterate every line in a byte buffer without copying lines
var cursor = 0u32
var lines = 0u32
while true {
    let span = file_line(&content, cursor)
    if span == 18446744073709551615u64 { break }
    let line_end = u32_low(span)
    cursor = u32_high(span)
    lines = lines + 1
}
```

### Clocks, Durations & UTC Calendar (`stdlib/time.dew`)

Supported on native Linux, macOS, Windows, and WASI:
- `epoch_seconds() -> I64` — signed Unix seconds (`I64::MIN` on clock error).
- `monotonic_nanos() -> U64` — monotonic clock in nanoseconds (`U64::MAX` on error).
- `duration_between(start: U64, end: U64) -> U64` — elapsed nanoseconds (`U64::MAX` if reversed or invalid).
- `duration_add(left: U64, right: U64) -> U64` — adds durations (`U64::MAX` on overflow).
- `duration_from_secs`, `duration_from_millis`, `duration_from_micros`, `duration_seconds`, `duration_millis`, `duration_micros`, and `duration_subsecond_nanos`.
- `time_iso_utc(seconds: I64, nanos: U32, output: Ref<Array<U8>>) -> Bool` — appends ISO-8601 UTC timestamp for years `0000`–`9999` (adds 9 fractional digits iff `nanos != 0`).
- `Duration` and `Instant` thin newtypes (`Duration::from_nanos`/`micros`/`millis`/`secs`, `as_nanos`/`micros`/`millis`/`secs`, `saturating_add`/`sub`, `is_zero`; `Instant::now()`, `t.elapsed()`, `t2.duration_since(t1)`).
- `DateTimeUtc`, `time_from_epoch`, `time_to_epoch`, `time_is_leap_year`, `time_days_in_month`, and `time_parse_iso_utc` — civil UTC date/time decomposition, reconstruction, and RFC 3339 / ISO-8601 parsing (including `Z`/`z`, fractional seconds `.fff...`, and `±HH:MM` UTC offsets).

---

## 9. Networking & HTTP (`stdlib/net.dew`, `stdlib/http.dew`)

### Blocking IPv4 TCP (`stdlib/net.dew`, requires `bytes.dew`)

Works on native Linux (direct syscalls, `/etc/hosts`, and UDP DNS from `/etc/resolv.conf`), native macOS (`libSystem` BSD sockets + `getaddrinfo`), native Windows (on-demand `ws2_32.dll` Winsock2 + `getaddrinfo`), and WASI 0.2:

| Function | Signature | Notes |
| --- | --- | --- |
| `tcp_resolve` | `(name: String) -> U64` | `u32_low` = IPv4 `U32` (`127.0.0.1` is `2130706433u32`); `u32_high` = `1` on success |
| `tcp_resolve_bytes` | `(name: Ref<Array<U8>>) -> U64` | Byte-array variant of `tcp_resolve` |
| `tcp_connect` | `(address: U32, port: U32) -> U32` | Returns socket handle (`0` on failure) |
| `tcp_listen` | `(address: U32, port: U32, backlog: U32) -> U32` | `port == 0` binds an ephemeral port; `0` on failure |
| `tcp_accept` | `(listener: U32) -> U32` | Accepts one connection (`0` on failure) |
| `tcp_port` | `(socket: U32) -> U32` | Reads bound port (`0` on failure) |
| `tcp_read` | `(socket: U32, output: Ref<Array<U8>>, limit: U32) -> I32` | Appends up to `limit`; returns bytes read, `0` at EOF, `-1` on error |
| `tcp_write` | `(socket: U32, input: Ref<Array<U8>>) -> Bool` | Sends entire array |
| `tcp_close` | `(socket: U32) -> Bool` | Always close every socket & listener handle |

### Blocking Cleartext HTTP/1.1 (`stdlib/http.dew`, requires `bytes.dew`)

```dew
pub fn http_request(
    address: String,
    method: String,
    input: Ref<Array<U8>>,
    headers: Ref<Array<U8>>,
    output: Ref<Array<U8>>,
    limit: U32,
) -> U32
```

Returns the final HTTP status code (or `0` on transport/URL/framing/size failure, leaving `headers` and `output` untouched). Handles `Content-Length`, chunked transfer encoding, close-delimited bodies, and bodyless `HEAD`/`204`/`304` responses. Also provides the `Http::*` static namespace, zero-copy `HeaderIter` cursor (`HeaderIter::new(&st)`, `.next(&hdrs, &name, &val) -> Bool`), `http_request_bytes`, `http_request_follow` (redirect following), `http_header_get`/`http_header_iter`, `http_parse_request_head`/`http_parse_response_head`, `http_write_response_head`, `http_status_reason`, `http_chunked_encode`/`decode`, and `http_resolve_location`.

**Linking for WASI 0.2 sockets:**

```sh
./dew compile -Dtarget=wasm32-wasi -o build/app.wasm app.dew
python3 scripts/link_wasm.py build/app.wasm build/app-sockets.wasm \
  --wasi-sockets-adapter path/to/wasi_snapshot_preview1.command.wasm
wasmtime run -S inherit-network=y -S allow-ip-name-lookup=y build/app-sockets.wasm
```

*(When invoking `build/dewdrop-dew` directly or using `--no-auto-stdlib`, pass `stdlib/http.dew stdlib/bytes.dew` explicitly.)*

---

## 10. Zig-Style Streams, Sync FS, IPv4/IPv6 Sockets, and Host TLS

`dew` resolves `stdlib/types.dew`, `stdlib/bytes.dew`, and `stdlib/io.dew` automatically when you use these modules (pass them explicitly only with direct `build/dewdrop-dew` or `--no-auto-stdlib`). All four return typed `Result<T, IoError>` values and run on zero-libc Linux syscalls (with host OpenSSL TLS), native macOS (`libSystem`), native Windows (`kernel32.dll` + on-demand `ws2_32.dll`), and pure adapter-free WASI 0.2 (`--wasi2` / `-Dtarget=wasm32-wasip2`). Host TLS (`stdlib/tls.dew`) remains Linux-only; macOS and Windows return `tls_supported() == false`.

### Buffered Streams (`stdlib/io.dew`)

Concrete Zig-style buffered `Reader` and `Writer` backed by a single packed `Array<U64>` (1 byte/byte with inline buffer + closed-tag runtime dispatch, zero vtables):

- **Constructors:** `reader_from_bytes`, `reader_from_str`, `reader_from_writer`, `reader_empty`, `reader_stdin`, `reader_from_file_handle`, `reader_from_tcp_handle`, `reader_from_tls_handle`; matching `writer_to_memory`, `writer_stdout`, `writer_stderr`, `writer_discard`, and handle writers.
- **Reading:** `reader_peek_byte`, `reader_take_byte`, `reader_toss`, `reader_discard`, `reader_peek_bytes`, `reader_read_some`, `reader_read_exact`, `reader_read_all`, `reader_read_line`, `reader_read_line_trim_cr`, SWAR-accelerated `reader_take_delimiter_exclusive` / `reader_take_delimiter_inclusive`, `reader_set_limit`, endian reads (`u16`/`u32`/`u64` LE/BE), and direct packed-buffer `reader_stream_to` / `reader_stream_all`.
- **Writing:** `writer_write_byte`, `writer_write_all`, `writer_write_str`, `writer_splat_byte`, `writer_write_dec_u32`/`i32`/`u64`/`i64`, `writer_write_hex_u64`, endian writes (`u16`/`u32`/`u64` LE/BE), and `writer_flush`.
- **Console shortcuts:** `write(text)`, `write_ln(text)`, `write_bytes(&buf)`, `write_ln_bytes(&buf)` (stdout + flush); `write_err(text)`, `write_err_ln(text)`, `write_err_bytes(&buf)`, `write_err_ln_bytes(&buf)` (stderr + flush); `read_in(&out, max_bytes)` (single line from stdin without over-reading past `\n`, trimming optional `\r`) and `read_in_all(&out, max_bytes)`.

### CLI Arguments, Flags, Environment, Paths & Processes (`args.dew`, `flags.dew`, `env.dew`, `path.dew`, `process.dew`)

- **Raw arguments (`stdlib/args.dew`, requires `bytes.dew`):** Works on native Linux, macOS, Windows, and WASI Preview 1 (`wasm32-wasi`): `Args::count()`, `Args::get(index, &out)` (and `args_count`, `args_get`, `args_buf_eq_str`, `args_buf_starts_with`, `args_buf_slice_append`).
- **Declarative flag parser (`stdlib/flags.dew`, requires `bytes.dew`, `args.dew`):** Single-slot `Flags` (`type Flags = Array<U8>`) parser with O(1) scratch-slot parsing across arbitrary argument counts. Register options with `Flags::new(program, desc)`, `Flags::bool_flag`, `Flags::str_flag`, `Flags::u32_flag`, `Flags::i64_flag`, and `Flags::alias` (or free functions `flags_new`, `flag_bool`, `flag_str`, `flag_u32`, `flag_i64`, `flag_alias`); parse via `Flags::parse` / `parse_range` / `parse_packed`; inspect via `Flags::has`, `count`, `get`, `get_at`, `get_u32`, `get_i64`, `pos_count`, `pos_get`, `error`, and `format_usage`. Supports short flags (`-h`, `-vh`, `-o val`, `-o=val`, `-oval`), long flags (`--flag`, `--opt val`, `--opt=val`), `--` end-of-options, and `-` as a positional argument. Dogfooded by `dewdis` (`tooling/dis/main.dew`).
- **Platform introspection (`stdlib/platform.dew`, standalone):** Compile-time target/OS queries via `Platform::*` or free functions: `platform_arch`, `platform_os`, `platform_is_linux`, `platform_is_macos`, `platform_is_windows`, `platform_is_wasi`, `platform_is_unix`, `platform_is_wasm`, `platform_path_sep`, `platform_path_list_sep`, `platform_exe_suffix`, and `platform_line_ending`.
- **Environment, executable path & working directory (`stdlib/env.dew`, requires `bytes.dew`):** `Env::get`/`has`/`cwd`/`exe`/`home_dir`/`temp_dir` and free functions `env_get(name, &out)`, `env_get_bytes(&name, &out)`, `env_has(name)`, `env_cwd(&out)`, `env_exe(&out)` (current executable path on Linux/macOS/Windows; returns `false` on WASI), `env_home_dir(&out)`, and `env_temp_dir(&out)`.
- **Portable path helpers (`stdlib/path.dew`, standalone):** Pure byte-level helpers working on native (POSIX `/` on Unix/Wasm; `\` + drive-prefix aware on Windows): zero-copy `PathBuf` builder (`PathBuf::new`/`from_str`/`from_bytes`, `.push`/`.push_bytes`/`.normalize`/`.with_extension`/`.basename`/`.dirname`/`.extension`/`.stem`/`.is_abs`/`.len`/`.as_bytes`), `Path::*` static wrappers, and `path_is_abs`, `path_is_relative`, `path_join`, `path_join_str`, `path_dirname`, `path_basename`, `path_extension`, `path_stem`, `path_normalize`, `path_has_suffix`, and `path_with_suffix`.
- **Child processes & PATH lookup (`stdlib/process.dew`, requires `bytes.dew`, `types.dew`, `io.dew`, `env.dew`, `path.dew`, `fs.dew`):** Native process spawning, capture, and execution via the zero-copy `Command` builder (`Command::new(&argv, &cwd, prog).arg(...).cwd(...).flags(...).quiet().run()`, plus `.capture(&stdout, &stderr)` which captures stdout/stderr via pipes while `.flags`/`.quiet` apply to `.run()`), `ProcessResult` with `.is_ok()` / `.exit_or(fallback)`, composable `ProcFlags` thin newtype, and `process_pid`, `process_exit`, `process_chmod`, `process_is_executable`, `process_same_file`, `argv_push_str`, `argv_push_bytes`, `process_find_in_path`, `process_find_str_in_path`, `process_exec`, `process_run`, `process_run_io`, `process_run_flags`, `process_run_to_file`, `process_capture`, `process_mkdir_p`.

### Capability-Oriented Synchronous Filesystem (`stdlib/fs.dew`)

Types: `pub opaque` `Dir`, `File`, `DirIter`, composable thin newtype `OpenFlags` (`OpenFlags::read()`/`write()`/`read_write()` with `.create()`, `.create_new()`, `.truncate()`, `.append()`, `.raw()`, used via `dir.open_with(...)` / `File::open_with(...)`), plus `FileStat`, `SeekFrom`, `FileKind`. Works on native Linux (zero-libc syscalls), native macOS (`libSystem`), native Windows (`kernel32.dll`), WASI Preview 1, and native WASI 0.2:

- **Directories & CWD helpers:** `fs_cwd`, `fs_preopen`, `dir_open_dir`, `dir_open_file`, `dir_stat`, `dir_mkdir`, `dir_mkdir_all`, `dir_rmdir`, `dir_remove_file`, `dir_remove_all`, `dir_copy_file_bytes`, `dir_walk*`, `dir_write_atomic*`, `dir_create_temp_dir`/`file`, `dir_read_all`, `dir_write_all`, `dir_rename`, `dir_iter_open` / `dir_iter_next` / `dir_iter_close`, matching `*_bytes` overloads for runtime-built paths, and CWD shortcuts `fs_exists*`, `fs_is_file*`, `fs_is_dir*`, `fs_file_size*`, `fs_file_mtime*`, `fs_unlink*`, `fs_read_all*`, `fs_write_all*`, `fs_write_atomic*`, `fs_copy_file*`, `fs_walk*`, `fs_remove_all*`.
- **Files & Streams:** `file_read`, `file_write`, `file_pread`, `file_pwrite`, `file_seek`, `file_tell`, `file_set_len`, `file_sync`, `file_sync_data`, `file_stat`, `file_close`, plus `file_reader(file)` and `file_writer(file)` stream adapters.

### Typed IPv4/IPv6 TCP & UDP Sockets (`stdlib/sockets.dew`)

Types: `IpAddr`, `SocketAddr`, `pub opaque` `TcpStream`, `TcpListener`, `UdpSocket`, and `Shutdown`. Runs on zero-libc Linux, native macOS (`libSystem`), native Windows (on-demand `ws2_32.dll`), and pure adapter-free WASI 0.2:

- **Addressing, Parsing & DNS:** `ipv4(a, b, c, d)`, `ipv4_localhost()`, `ipv6_localhost()`, `socket_addr(ip, port)`, pure-Dew `ip_parse_v4*`, `ip_parse_v6*`, `ip_parse*`, `ip_format`, `socket_addr_parse*`, `socket_addr_format`, plus `net_resolve_first[_bytes]` and `net_resolve_all[_bytes]` / `net_resolved_get`.
- **TCP:** `tcp_connect_addr`, `tcp_listen_addr` (`SO_REUSEADDR`), `tcp_accept_stream`, `tcp_shutdown`, `tcp_set_nodelay`, `tcp_set_timeout`, `tcp_stream_local_addr`, `tcp_stream_peer_addr`, `tcp_stream_close`, `tcp_listener_close`, plus `tcp_reader(stream)` and `tcp_writer(stream)`.
- **UDP:** `udp_bind`, `udp_connect`, `udp_send_to`, `udp_recv_from`, `udp_send`, `udp_recv`, `udp_local_addr`, `udp_set_timeout`, `udp_close`.

**Linking for pure adapter-free WASI 0.2:**

```sh
./dew compile -Dtarget=wasm32-wasi -o build/app.wasm app.dew
python3 scripts/link_wasm.py --wasi2 build/app.wasm build/app-wasi2.wasm
wasmtime run -W multi-memory=y --dir=. -S inherit-network=y -S allow-ip-name-lookup=y build/app-wasi2.wasm
```

Or run tests directly with `./dew test -Dtarget=wasm32-wasip2 ...`.

### Host TLS 1.3 & Streaming HTTPS (`stdlib/tls.dew`)

Type: `pub opaque` `TlsStream`. Provides host-backed TLS with strict peer certificate and hostname verification:

- **Connections:** `tls_supported()`, `tls_connect(host, port)`, `tls_connect_bytes(&host, port)`, `tls_connect_with_ca(host, port, &ca_pem, alpn)`, `tls_connect_custom(...)`, `tls_alpn(stream, &out)`, `tls_read`, `tls_write`, `tls_shutdown`, `tls_close`.
- **Streams:** `tls_reader(stream)` and `tls_writer(stream)`.
- **HTTPS:** `https_send(method, HttpsRequest, HttpsResponseOut) -> Result<U32, IoError>` and `https_send_follow(method, req, out, max_redirects)` (plus `req.send(method, out)`, `req.send_follow(...)`, `req.get(out)`, `req.get_follow(...)`, `req.post(out)`, and `out.header_get(name, &val)` dot-methods), plus `https_request` / `https_request_bytes` / `https_get`. `Ok(status)` is the server's HTTP status, including non-2xx responses. The helper appends up to `max_body` response bytes to `body_out`; a HEAD response appends none.
- **Platform support & zero-libc preservation on Linux:** Host OpenSSL TLS is currently Linux-only; macOS and Windows link `tls_unsupported.dew` (`tls_supported() == false`). On Linux, `dewlink` automatically links the host OpenSSL provider (`--host-tls`) **only** when `ds_tls_*` symbols are referenced; binaries that do not use TLS stay 100% static and zero-libc.

```dew
let empty: Array<U8> = []
let reply: Array<U8> = []
let result = https_request("GET", "example.com", 443, "/status", &empty, &empty, &empty, &reply, 65536)
```

For POST or PUT, pass the payload as `request_body` and optional header lines
in `headers` (for example, `Content-Type: application/json\r\n`). Terminate each
line with CRLF and omit the final blank line. The client supplies `Host`,
`Connection`, and message framing. Pass a bare hostname or IP address and
an origin-relative path. An empty `ca_pem` uses the system trust store.
Use `https_request_bytes` for host and path byte buffers constructed at runtime.
`https_get` remains available as a compatibility wrapper.

Run `just check-io-net-tls-wasi2` to exercise the full streams, FS, IPv4/IPv6 TCP+UDP, WASI 0.2, and TLS 1.3 + HTTPS test suite.

---

## 11. Native Systems & Kernel Foundation (`ptr.dew`, `slice.dew`, `addr.dew`, `atomic.dew`, `alloc_foundation.dew`)

Zero-allocation, freestanding- and bare-metal-kernel-profile-safe (`-Dos=none -Dprofile=kernel`) modules built on transparent opaque single-variant ADTs, `#repr(C)`/`#align(N)` layouts, zero-niche `Option<NonNull<t>>`, and explicit `unsafe` blocks:

| Module | Requires | Types & Highlights |
| --- | --- | --- |
| `stdlib/ptr.dew` | *(standalone)* | Opaque transparent `Ptr<t>`, `MutPtr<t>`, and `#non_zero NonNull<t>` with typed arithmetic (`ptr_add`, `ptr_sub`, `ptr_offset`, `ptr_byte_offset`, `ptr_diff`), alignment checks, aligned/unaligned/volatile reads & writes, bulk copy/move/set, and `non_null_new`/`non_null_from_addr` |
| `stdlib/slice.dew` | `ptr.dew` | Two-word `#repr(C)` non-owning `Slice<t>` and `MutSlice<t>` with checked (`slice_get`, `slice_at`, `mut_slice_set`, `slice_subrange`) and `unsafe` unchecked indexing plus bulk fill/copy helpers |
| `stdlib/addr.dew` | `ptr.dew` | Nine distinct opaque zero-overhead address-domain types (`PhysAddr`, `VirtAddr`, `PageAddr`, `FrameId`, `DmaAddr`, `UserPtr<t>`, `MmioPtr<t>`, `PerCpuPtr<t>`, `Handle<t>`) preventing domain mixing at compile time |
| `stdlib/atomic.dew` | `ptr.dew` | Explicit-ordering `AtomicU32`, `AtomicU64`, `AtomicUSize`, and `AtomicBool` (`U32`-backed for native `xchg`/`cas`) wrappers (`ORDER_RELAXED`..`ORDER_SEQ_CST`), compiler/hardware fences, `SpinLock`, `Once`, `RwSpinLock`, `WaitGroup`, and lock-free `SpscRing` |
| `stdlib/alloc_foundation.dew` | `ptr.dew`, `addr.dew` | Seven caller-backed, zero-heap allocators and intrusive structures: `BumpAllocator`, `ObjectPool<t>`, `FrameBitmapAllocator`, `IntrusiveList`, `IntrusiveAvlTree`, `RingBuffer<t>`, and 4 KiB page-sized `SlabAllocator<t>` |

Run `just check-native-memory` to verify the full native systems, opacity, allocator, and `-Dos=none -Dprofile=kernel` suite.

---

## 12. Randomness & Host Declarations (`random.dew`, `wasi.dew`, `facet.dew`, `option.dew`)

### Deterministic PRNG (`stdlib/random.dew`)

SplitMix64 generator via stateful `SplitMix64` handle (`SplitMix64::new(seed)`, `next_u64`, `next_u32`, `bounded`, `bounded_u64`, `next_bool`, `next_f64`, `fill_bytes`, `shuffle_u32`, `shuffle_u64`) or caller-owned `Ref<U64>` free functions:

- `random_seed(seed: U64) -> U64`
- `random_next_u64(state: Ref<U64>) -> U64`
- `random_next_u32(state: Ref<U64>) -> U32`
- `random_bounded(state: Ref<U64>, bound: U32) -> U32` / `random_u64_bounded(state: Ref<U64>, bound: U64) -> U64` — unbiased draws in `[0, bound)` (asserts `bound != 0`)
- `random_bool(state: Ref<U64>) -> Bool` / `random_f64(state: Ref<U64>) -> F64` — uniform coin flip and `[0.0, 1.0)` float draw
- `random_fill_bytes(state: Ref<U64>, out: Ref<Array<U8>>, count: U32) -> U32` — appends `count` pseudorandom bytes
- `random_shuffle_u32(state: Ref<U64>, items: Ref<Array<U32>>)` / `random_shuffle_u64(state: Ref<U64>, items: Ref<Array<U64>>)` — in-place Fisher–Yates shuffle

```dew
test "deterministic PRNG" {
    let rng: Array<U64> = [random_seed(42u64)]
    let roll = random_bounded(&rng[0], 6u32)
    assert(roll < 6u32)
}
```

### Reusable WASI & Facet Imports (`stdlib/wasi.dew`, `stdlib/facet.dew`)

- `stdlib/wasi.dew` declares 40 `extern "std:wasi"` Preview 1 imports (args, environ, clocks, `proc_exit`, `random_get`, `fd_*`, `path_*`, `sock_*`).
- `stdlib/facet.dew` declares 29 `extern "std:facet"` Facet 0.1 imports (`abi_version`, `proc_exit`, `sleep_for`, `fd_*`, `path_*`, `socket_*`, `poll_*`).
- `stdlib/option.dew` provides an optional explicit `enum Option<t> { None; Some(t) }` matching the compiler prelude.

---

## 13. Formatting, Logging, Regex, Diff & Statistics (`fmt.dew`, `log.dew`, `regex.dew`, `diff.dew`, `stats.dew`)

Pure-Dew, zero-GC utility modules with `Type::method` namespaces and zero leaked private helpers:

| Module | Requires | Key Types & Functions |
| --- | --- | --- |
| `stdlib/fmt.dew` | *(standalone)* | `Fmt::bytes` / `fmt_bytes_human` (`"1.50 KiB"`), `Fmt::duration` / `fmt_duration_human` (`"148.3 ms"`), `Fmt::u64_commas`, `Fmt::i64_commas` (`I64_MIN`-safe), `Fmt::hex_u64`, `Fmt::pad_left*`/`pad_right*`, `Fmt::template1/2/3*` (`"{}"` substitution with `"{{"`/`"}}"` escapes) |
| `stdlib/log.dew` | `bytes.dew`, `env.dew`, `io.dew`, `time.dew`, `types.dew` | `LogLevel` (`Trace`..`Off`, `parse`/`as_str`/`rank`), `LogFormat` (`Text`/`JsonLines`), `Logger` (`default`/`new`/`from_env`/`with_timestamps`/`enabled`/`format_into`/`format_kv_into`/`emit`/`emit_kv`), plus `log_debug`/`log_info`/`log_warn`/`log_error` |
| `stdlib/regex.dew` | `bytes.dew` | Linear-time Thompson NFA / PikeVM (`O(N*M)`, zero recursion, zero ReDoS): `Regex::compile*` -> `Result<U32, RegexError>`, `Regex::is_match*`, `Regex::find` -> `Option<ByteSpan>`, `Regex::find_all`, `Regex::replace_all` |
| `stdlib/diff.dew` | `bytes.dew` | Two-row `O(min(N,M))`-space `Diff::levenshtein*`, Myers `O((N+M)D)` line diff `Diff::lines` with zero-overhead thin newtype `DiffOp` (`DIFF_EQUAL`/`DIFF_DELETE`/`DIFF_INSERT`), and `Diff::format_unified` |
| `stdlib/stats.dew` | `math.dew`, `fast_sort.dew`, `types.dew`, `io.dew`, `bytes.dew` | Native `Array<F64>` `Stats::sum` (Neumaier), `mean`, `min`, `max`, Welford `variance`/`sample_variance`/`stddev`, non-mutating `median`/`percentile`/`iqr`/`mad`, `dot`, `covariance`/`sample_covariance`, and `correlation` |

**Next:** [Testing, Targets, Linking & Foreign Functions →](06-testing-targets-and-ffi.md)
