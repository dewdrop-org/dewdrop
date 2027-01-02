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
- **Explicit-only modules:** `wasi.dew`, `facet.dew`, the low-level `unsafe`/opaque systems modules (`ptr.dew`, `addr.dew`, `slice.dew`, `atomic.dew`, `alloc_foundation.dew`), and the 11 pure-Dew C99 `libc_*` modules (`libc_ctype.dew`..`libc_time.dew`) are never auto-included for ordinary Dew programs (list systems modules explicitly in `dew.json` `"stdlib"` or on the CLI when needed, while `dew cc` auto-resolves only referenced `libc_*` modules on demand). `stdlib/option.dew` is auto-resolved whenever you reference `Option::*` methods or `option_*` functions, while prelude-only `Option::Some`/`Option::None` pulls zero stdlib modules.
- **Direct compiler invocation:** When invoking `build/dewdrop-dew` directly (without `dew build`/`run`/`check`/`test`/`bench`/`compile`/`dump ir`), pass the `.dew` files explicitly:

```sh
build/dewdrop-dew app.dew stdlib/bytes.dew stdlib/json.dew > build/app.o
```

### Dependency rule

Across all **90** stdlib modules (`70` auto-resolved + `20` explicit/frontend-specific: 64 core Dew & proof modules, 11 pure-Dew C99 `libc_*` modules, 7 Lean 4 runtime modules `lean_*.dew`, 2 K1 runtime modules `k1_rt.dew`/`k1_posix.dew`, `rust_rt.dew`, `zig_rt.dew`, `checked_math.dew`, plus `wasi.dew`/`facet.dew` and 5 native systems/kernel modules), the shared dependency modules are **`stdlib/bytes.dew`**, **`stdlib/types.dew`**, **`stdlib/io.dew`**, **`stdlib/args.dew`**, **`stdlib/env.dew`**, **`stdlib/path.dew`**, **`stdlib/fs.dew`**, **`stdlib/time.dew`**, **`stdlib/math.dew`**, **`stdlib/fast_sort.dew`**, **`stdlib/ptr.dew`**, **`stdlib/addr.dew`**, and the `libc_*` core modules (`libc_errno.dew`, `libc_malloc.dew`, `libc_ctype.dew`, `libc_posix.dew`, `libc_printf.dew`, `libc_stdio.dew`, `libc_stdlib.dew`):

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
| `libc_malloc.dew`, `libc_posix.dew`, `libc_printf.dew` | `stdlib/libc_errno.dew` |
| `libc_math.dew` | `stdlib/libc_errno.dew`, `stdlib/math.dew` |
| `libc_time.dew` | `stdlib/libc_errno.dew`, `stdlib/time.dew` |
| `libc_string.dew` | `stdlib/libc_errno.dew`, `stdlib/libc_malloc.dew` |
| `libc_stdlib.dew` | `stdlib/libc_ctype.dew`, `stdlib/libc_errno.dew`, `stdlib/libc_malloc.dew` |
| `libc_stdio.dew` | `stdlib/libc_errno.dew`, `stdlib/libc_malloc.dew`, `stdlib/libc_posix.dew`, `stdlib/libc_printf.dew` |
| `libc_scanf.dew` | `stdlib/libc_ctype.dew`, `stdlib/libc_errno.dew`, `stdlib/libc_malloc.dew`, `stdlib/libc_posix.dew`, `stdlib/libc_printf.dew`, `stdlib/libc_stdio.dew`, `stdlib/libc_stdlib.dew` |
| `arena.dew`, `arrays.dew`, `base64.dew`, `bitset.dew`, `bloom.dew`, `bytes.dew`, `compress.dew`, `crypto.dew`, `csv.dew`, `deque.dew`, `disjoint_set.dew`, `facet.dew`, `fenwick.dew`, `fmt.dew`, `glob.dew`, `hash.dew`, `heap.dew`, `hex.dew`, `json.dew`, `libc_ctype.dew`, `libc_errno.dew`, `lru.dew`, `math.dew`, `numbers.dew`, `option.dew`, `path.dew`, `platform.dew`, `ptr.dew`, `random.dew`, `semver.dew`, `sort.dew`, `swar.dew`, `time.dew`, `toml.dew`, `trie.dew`, `types.dew`, `utf8.dew`, `uuid.dew`, `wasi.dew`, `yaml.dew` | *(standalone — `Option` and `Result` are built into the compiler prelude)* |

> **Target-specific raw Wasm ABI files:** `stdlib/wasi.dew` and `stdlib/facet.dew` declare raw `extern "std:wasi"` / `extern "std:facet"` host imports; do not combine them with each other or with `stdlib/args.dew` (which declares `args_get`).

*(For `fs.dew` and `sockets.dew` on WASI 0.2, use `dew build --target=wasm32-wasip2` or `dew test --target=wasm32-wasip2`. For legacy `net.dew`/`http.dew` on Wasm, link with `scripts/link_wasm.py --wasi-sockets-adapter`; see [Networking, Streams, FS & TLS](#10-zig-style-streams-sync-fs-ipv4ipv6-sockets-and-host-tls).)*

---

## 2. Shared Conventions

The entire standard library follows a consistent, zero-surprise style:

1. **Append to caller-owned buffers:** Formatting, encoding, decoding, and reading functions take `output: &Array<U8>` (or `&Array<U32>`) and **append** to it. That lets you assemble large outputs into one buffer with zero extra allocations.
2. **Atomic rollback on error:** Fallible appending functions (`base64_decode`, `hex_decode`, `read_file`, `StringBuilder::finish`, `json_parse`, `json_print`, `url_parse`, `http_request`, `time_iso_utc`) leave your output array **completely intact** when they fail.
3. **Mutating helpers return the new length:** Functions like `array_extend`, `bytes_append_string`, `append_u32_decimal`, `sort_u32`, `Deque::push_back`, and `BinaryHeap::push` return the resulting `U32` length.
4. **Fallback-based containers:** `HashMap`, `Deque`, and `BinaryHeap` lookups/pops take a caller-chosen `fallback: U64` so they stay lightweight and non-allocating; use `.contains`, `.len`, or the `Option`-returning `*_opt` methods when you need to distinguish an empty/missing entry from a stored fallback value.
5. **Opaque array-backed newtypes & method-only APIs:**
   - **Every array-backed type in the standard library (27 array-backed `pub opaque enum` types across 23 modules, out of 41 total `pub opaque enum` types across 26 modules)** is a zero-overhead `pub opaque enum` thin newtype (`pub opaque enum HashMap { HashMap(Array<U64>) }`, `pub opaque enum Flags { Flags(Array<U8>) }`, `pub opaque enum BinBuf { BinBuf(Array<U8>) }`, `pub opaque enum Regex { Regex(Array<U32>) }`, etc.). Every constructor is a static method (`HashMap::new()`, `BitSet::new(n)`, `BinBuf::with_cap(cap)`, `Flags::new(prog, desc)`, `Regex::new()`), and every operation is a dot-call method (`m.put(k, v)`, `q.push_back(x)`, `r.read_line(&out, 64u32)`, `doc.parse(&src)`, `re.compile(pat)`) with automatic `T` ↔ `&T` receiver auto-borrowing and zero `OP_OBJECT_COPY`. Byte-buffer newtypes (`ByteBuffer`, `StringBuilder`, `StringList`, `BinBuf`, `PathBuf`) also expose `.as_bytes() -> &Array<U8>` and `.as_view() -> StrView` escape hatches.
   - **Nominal `struct` and scalar thin newtypes** (`Duration`, `Instant`, `OpenFlags`, `ProcFlags`, `ByteSpan`, `DiffOp`, `Crc32`, `Fnv1a64`, `Adler32`, `CsvWriter`, `ParsedUrl`, `Command`, `JsonError`, `JsonDoc`, `JsonVal`, `Logger`, `LogLevel`, `LogFormat`, `RegexError`, `Dir`, `File`, `TcpStream`, `TcpListener`, `UdpSocket`, `TlsStream`, `Uuid`, `SemVer`, `DateTimeUtc`, `SlotKey`, `MiniBloom`, `Ordering`, `IpAddr`, `SocketAddr`, `PhysAddr`, `Ptr<t>`, `Atomic*`, `SpinLock`, `Option<t>`, `Result<t, e>`) likewise support both `Type::method(...)` and `value.method(...)` dot-call syntax.
   - **Intentionally transparent `type` aliases:** Only integer lane aliases (`Swar32 = U32`, `Swar64 = U64`) remain transparent so bitwise and arithmetic operators work directly without unwrapping.
   - **Built-in/prelude namespaces** (`Array::`, `String::`, `U8::`, `U32::`, `I32::`, `U64::`, `I64::`, `F32::`, `F64::`, `Option::`, `Result::`): `dew` auto-resolves on qualified `Type::method` calls and stdlib-declared types; bare dot-calls on built-ins (`xs.reverse()`, `s.starts_with(...)`, `x.sqrt()`) require at least one qualified `Type::method` reference or an explicit `"stdlib"` entry in `dew.json`.

---

## 3. Numbers, Math & Formatting (`stdlib/numbers.dew`, `stdlib/math.dew`)

`stdlib/numbers.dew` provides checked whole-string and `&Array<U8>`/slice parsers (rejecting `null`, empty input, non-digits, and overflow), 0-ULP exact Eisel-Lemire + BigInt float parsing (`F64` and `F32`), Ryu shortest-round-trip float formatting, and zero-temp-alloc 2-digit LUT integer formatters for decimal, hex, binary, arbitrary radix (`2..36`), and narrow integers (`U8`/`I8`/`U16`/`I16`):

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

`stdlib/math.dew` provides zero-libc pure IEEE-754 table-driven transcendentals (`MATH_PI`, `MATH_TAU`, `MATH_E`, `MATH_LN2`, `MATH_SQRT2`, `f64_sqrt`, `f64_cbrt`, `f64_exp`/`expm1`, `f64_ln`/`log1p`/`log2`/`log10`, `f64_pow`, `f64_sin`/`cos`/`tan` with exact Payne-Hanek large-angle reduction up to `F64::MAX`, `f64_atan`/`atan2`/`asin`/`acos`, `f64_sinh`/`cosh`/`tanh`, `f64_hypot`, `f64_erf`/`erfc`, `f64_from_f32`/`f32_from_f64`, full `f32_*` transcendentals, rounding, classification), portable integer bit operations (`rotl`/`rotr`, `clz`/`ctz`, `popcnt`, `bswap16/32/64`, `is_pow2`, `next_pow2`), and `F64::*` / `F32::*` / `U32::*` / `U64::*` / `U16::bswap` type-namespaced methods (targeting `0 ULP` `sqrt`, `<= 1 ULP` `exp`/`ln`, `<= 2 ULP` trig/hyperbolic/log/cbrt/hypot, `<= 3 ULP` `tan`/`pow`).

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
| `array_extend<t>` | `(output: &Array<t>, input: &Array<t>) -> U32` | Appends all items from `input` (self-extend safe) |
| `array_repeat<t>` / `array_fill<t>` | `(items: &Array<t>, value: t[, count]) -> U32` | Pushes `count` copies or overwrites every element |
| `array_copy<t>` | `(input: &Array<t>) -> Array<t>` | Returns an independent copy |
| `array_copy_range<t>` | `(input: &Array<t>, first: U32, stop: U32) -> Array<t>` | Copies `[first, stop)`; asserts valid bounds |
| `array_reverse<t>` | `(items: &Array<t>) -> U32` | Reverses in place |
| `array_index_of<T: eq>` / `array_contains<T: eq>` | `(items: &Array<T>, sought: T) -> Option<U32> \| Bool` | Generic `#impl(eq)` linear search and membership test (`Array::index_of`, `Array::contains`) |
| `array_index_{u8,u32,i32,u64,i64,f32,f64}` / `array_contains_*` | `(items: &Array<T>, sought: T)` | Type-specific scalar linear search or membership test |
| `array_{truncate,clear,pop,swap_remove,reserve}<t>` | `(items: &Array<t>, ...)` | Generic in-place length, pop, O(1) swap-remove, and reserve helpers for any element type `t` (structs, enums, scalars); `Array<T>` also supports built-in `.truncate(n)`, `.clear()`, `.reserve(cap)` and `Array::pop`/`Array::swap_remove` |

### `stdlib/sort.dew`

Provides both generic `#impl(ord)` sorting/searching for any ordered `Array<T>` (including structs, enums, thin newtypes, `String`, `StrView`, `&T` references, floats with NaN-safe total order, and integers) and specialized scalar introsorts:

- `sort<T: ord>(items: &Array<T>) -> U32` (`Array::sort`) — iterative insertion sort (`<= 24`) + heapsort fallback
- `is_sorted<T: ord>(items: &Array<T>) -> Bool` (`Array::is_sorted`)
- `binary_search<T: ord>(items: &Array<T>, target: T) -> Option<U32>` (`Array::binary_search`)
- `sort_u8(items: &Array<U8>) -> U32`
- `sort_u32(items: &Array<U32>) -> U32`
- `sort_i32(items: &Array<I32>) -> U32`
- `sort_u64(items: &Array<U64>) -> U32`
- `sort_i64(items: &Array<I64>) -> U32`

```dew
struct Score { points: I32; id: I32 }

#impl(ord)
pub fn Score::cmp(a: &Score, b: &Score) -> I32 {
    if a.points < b.points { return -1 }
    if a.points > b.points { return 1 }
    if a.id < b.id { -1 } else if a.id > b.id { 1 } else { 0 }
}

test "generic and scalar sorting" {
    let nums: Array<I32> = [30, -5, 42, 0]
    nums.sort()
    assert(nums.is_sorted() && nums[0] == -5 && nums[3] == 42)

    let scores: Array<Score> = [Score::{ points: 20; id: 2 }, Score::{ points: 10; id: 1 }]
    scores.sort()
    assert(scores[0].points == 10 && scores[1].points == 20)
}
```

---

## 5. Bytes, Strings, Builders & Binary Buffers (`bytes.dew`, `buffers.dew`, `binbuf.dew`)

### `stdlib/bytes.dew`

Backed by packed 1-byte `Array<U8>` storage (64-byte aligned base + 64-byte zeroed slack) and freestanding SWAR/SIMD bulk kernels (`ds_bytes_equal`, `ds_bytes_compare`, `ds_bytes_find_byte`, `ds_bytes_rfind_byte`, `ds_bytes_find_slice`, `ds_bytes_append_slice`, `ds_bytes_ascii_case`, `ds_bytes_eq_ci`, `ds_bytes_fill`). Also provides `U8::is_ascii_*` / `U8::to_ascii_*`, `String` and `StrView` `#impl(eq)` / `#impl(ord)` / `#impl(hash)` / `#impl(default)` methods (`eq`, `compare`, `hash`, `default`), plus `starts_with` / `ends_with` / `find` / `contains` type-namespaced methods.

| Function | Signature | Notes |
| --- | --- | --- |
| `bytes_equal` | `(left: String, right: String) -> Bool` | Null-safe (`null == null` is `true`) |
| `bytes_compare` | `(left: String, right: String) -> I32` | Asserts non-null; returns `-1`, `0`, or `1` |
| `bytes_starts_with` / `bytes_ends_with` | `(value: String, affix: String) -> Bool` | Returns `false` if either is `null` |
| `bytes_find` / `bytes_find_from` | `(value: String, needle: String[, first: U32]) -> Option<U32>` | Linear-time KMP substring search |
| `bytes_contains` | `(value: String, needle: String) -> Bool` | Substring test |
| `bytes_append_string` | `(output: &Array<U8>, value: String) -> U32` | Asserts `value != null`; copies bytes into `output` |
| `bytes_append` | `(output: &Array<U8>, value: Array<U8>) -> U32` | Appends an `Array<U8>` |
| `ascii_lower` / `ascii_upper` / `ascii_is_*` | `(byte: U8) -> U8 \| Bool` | ASCII letter case folding and classification (`digit`, `hex`, `alpha`, `alnum`, `space`, `upper`, `lower`) |
| `bytes_append_ascii_lower` / `bytes_append_ascii_upper` | `(output: &Array<U8>, value: String) -> U32` | Asserts non-null; appends ASCII-folded bytes |
| `bytes_buf_*` / `bytes_slice_*` | `(buf: &Array<U8>, ...)` | Zero-copy SWAR-accelerated `Array<U8>` and `[start, end)` slice parity: `clear`, `truncate`, `reserve`, self-append-safe `bytes_append_buf`, `equal`/`eq_str`/`eq_ci`/`compare`, `starts_with`/`ends_with`, `find_byte`/`rfind_byte`/`bytes_buf_find`/`find`/`contains`, `trim*`, `split_once`, `replace`, `to_ascii_lower`/`upper` |

### `stdlib/buffers.dew` *(requires `bytes.dew`)*

Opaque newtypes: `pub opaque enum ByteBuffer { ByteBuffer(Array<U8>) }` and `pub opaque enum StringBuilder { StringBuilder(Array<U8>) }`.

| Method / Helper | Signature | Notes |
| --- | --- | --- |
| `ByteBuffer::new` | `() -> ByteBuffer` | Empty byte buffer |
| `b.len` / `b.is_empty` | `(self: &ByteBuffer) -> U32 \| Bool` | Current byte length / emptiness |
| `b.reserve` | `(self: &ByteBuffer, capacity: U32) -> Bool` | Pre-reserves capacity in runtime storage |
| `b.push` | `(self: &ByteBuffer, byte: U8) -> U32` | Appends one byte |
| `b.append` | `(self: &ByteBuffer, input: &Array<U8>) -> U32` | Safe even for self-append (`b.append(b.as_bytes())`) |
| `b.as_bytes` / `b.as_view` | `(self: &ByteBuffer) -> &Array<U8> \| StrView` | Zero-copy view of backing bytes |
| `StringBuilder::new` | `() -> StringBuilder` | Empty UTF-8 string builder |
| `sb.append` | `(self: &StringBuilder, text: String) -> U32` | Appends a `String` |
| `sb.finish` | `(self: &StringBuilder, utf8: &Array<U8>) -> Bool` | Validates UTF-8 (SIMD-accelerated); appends copy to `utf8` or returns `false` leaving `utf8` untouched |
| `sb.len` / `sb.is_empty` / `sb.as_bytes` / `sb.as_view` | `(self: &StringBuilder) -> ...` | Length and zero-copy backing access |
| `buffer_append_zeros` / `buffer_append_zero_words` / `buffer_append_zero_u64s` / `buffer_reserve_u64s` / `buffer_ascii_prefix` | `(output: &Array<T>, ...) -> U32 \| Bool` | Low-level raw-array zero-append, reserve, and ASCII-prefix runtime helpers |

```dew
test "building validated UTF-8 text" {
    let b = StringBuilder::new()
    let _ = b.append("dew")
    let _ = b.append("drop")
    let out: Array<U8> = []
    assert(b.finish(&out))
    assert(out.len == 7 && out[0] == 100u8)
}
```

### `stdlib/binbuf.dew` *(requires `bytes.dew`)*

Portable typed binary buffer builder, backpatcher, and cursor reader (`pub enum Endian { Little; Big }`) exposed as zero-overhead opaque thin newtypes **`BinBuf`** (`pub opaque enum BinBuf { BinBuf(Array<U8>) }`) and **`BinReader`** (`pub opaque enum BinReader { BinReader(Array<U32>) }`):

- **Construction, sizing & layout (`BinBuf`):** `BinBuf::new()`, `BinBuf::with_cap(cap)`, `BinBuf::from_bytes(&src)`, `.len()`, `.is_empty()`, `.reserve(extra)`, `.clear()`, `.truncate(new_len)`, `.write_zeros(count)`, `.write_fill(byte, count)`, `.align(align, fill)`, `.as_bytes()`, `.as_view()`.
- **Typed writes & LEB128 (`BinBuf`):** `.write_u8`/`.write_i8`/`.write_bool`, endian-specific `.write_{u16,i16,u32,i32,f32,u64,i64,f64,usize,isize}_{le,be}` (and `Endian`-parameterized `.write_*`), `.write_{uleb32,uleb64,sleb64}`, `.write_bytes`/`.write_str`/`.write_cstr`, fixed byte arrays (`.write_fixed2/4/8/16/32/64`), and bulk typed arrays (`.write_*_array_{le,be}`).
- **In-place patching & random/cursor reads (`BinBuf` & `BinReader`):** `BinBuf::patch_*` helpers for backpatching lengths/offsets, `b.read_*` / `b.try_read_*` / `b.take_*` / `b.read_{uleb32,uleb64,sleb64}`, plus stateful `BinReader::new(len)` / `BinReader::from_pos(start, len)` with `.pos()`, `.remaining()`, `.is_eof()`, `.skip(n)`, `.peek_u8(&src)`, `.read_*(&src)`, `.read_{uleb32,uleb64,sleb64}(&src)`, `.read_bytes(&src, count, &out)`, and `.match_magic(&src, magic)`.

### `stdlib/utf8.dew` & `stdlib/strlist.dew`

- **`stdlib/utf8.dew`** *(standalone)*: SWAR/SIMD-accelerated UTF-8 validation (`ds_utf8_valid`, `utf8_is_valid`), opaque `Utf8Iter` cursor (`Utf8Iter::new(len)`, `.next(&buf) -> Option<Utf8Decode>`, `.pos()`, `.is_eof()`), `Utf8::*` static namespace, `Utf8Decode`, `utf8_decode_next`, `utf8_encode_char`, `utf8_char_count`, `utf8_is_char_boundary`, `utf8_to_utf16le`, and `utf16le_to_utf8` (matching Dew's `w"..."` literals).
- **`stdlib/strlist.dew`** *(requires `bytes.dew`)*: Single-slot NUL-separated opaque `StringList` (`StringList::new()`, `.clear()`, `.push(view)`, `.push_str(s)`, `.push_bytes(&b)`, `.push_slice(&src, start, end)`, `.count()`, `.get(idx, &out)`, `.view(idx)`, `.views(&out)`, `.index_of(view)`, `.contains(view)`, `.contains_str(s)`, `.sort()`, `.as_bytes()`, `.as_view()`).

---

## 6. Collections (`stdlib/hash.dew`, `stdlib/deque.dew`, `stdlib/heap.dew`)

### Hash Maps & Sets (`stdlib/hash.dew`)

Swiss-SWAR 8-way parallel control-byte hash tables (87.5% load factor, in-place rehashing, packed 1B/byte string pool, register fast-path for <=16-byte string keys) backed by freestanding runtime kernels. String keys must be non-null (`assert(key != null)`) and are copied into the map's backing `Array<U64>` storage.

Opaque generic collections: `HashMap<K: hash + eq, V>`, `HashSet<T: hash + eq>`, `StringMap<V>`, and `StringSet` (all supporting arbitrary struct, enum, and scalar keys/values without requiring `#impl(default)`).

| Type | Constructors & Methods |
| --- | --- |
| **`HashMap<K: hash + eq, V>`** | `HashMap::new()`, `with_capacity(cap)`, `new_seeded(seed)`, `with_capacity_seeded(cap, seed)`, `.put(k, v) -> Bool`, `.get(k, fallback) -> V`, `.get_opt(k) -> Option<V>`, `.get_or_insert(k, def) -> V`, `.contains(k) -> Bool`, `.remove(k) -> Bool`, `.len() -> U32`, `.is_empty()`, `.reserve(n)`, `.clear()`, `.keys(&out)`, `.values(&out)` |
| **`HashSet<T: hash + eq>`** | `HashSet::new()`, `with_capacity(cap)`, `new_seeded(seed)`, `.add(k) -> Bool`, `.contains(k) -> Bool`, `.remove(k) -> Bool`, `.len() -> U32`, `.is_empty()`, `.reserve(n)`, `.clear()`, `.to_array(&out)` |
| **`StringMap<V>`** | `StringMap::new()`, `with_capacity(cap)`, `new_seeded(seed)`, `.put(k, v)`, `.get(k, fallback) -> V`, `.get_opt(k)` / `.get_slice_opt(&b, s, n) -> Option<V>`, `.get_or_insert(k, def)`, `.inc(k, delta)` *(for `V: add + default`)*, `.contains(k)`, `.remove(k)`, `.len()` / `.is_empty()` / `.reserve(n)` / `.clear()` / `.compact() -> StringMap<V>`, plus zero-copy `*_slice` methods |
| **`StringSet` (`String`)** | `StringSet::new()`, `with_capacity(cap)`, `new_seeded(seed)`, `.add(k)`, `.contains(k)`, `.remove(k)`, `.len()` / `.is_empty()` / `.reserve(n)` / `.clear()` / `.compact() -> StringSet`, plus zero-copy `*_slice` methods |

```dew
test "string hash map" {
    let scores: StringMap<U64> = StringMap::new()
    assert(scores.put("alice", 42u64))
    assert(!scores.put("alice", 100u64)) // updated existing key
    assert(scores.get("alice", 0u64) == 100u64)
    assert(scores.contains("alice"))
    assert(scores.remove("alice"))
    assert(scores.len() == 0)
}
```

### Generic Deque (`stdlib/deque.dew`)

In-place growing opaque double-ended queue `Deque<T>` storing arbitrary struct, enum, or scalar elements with zero `#impl(default)` requirement:

- `Deque::new() -> Deque<T>`, `Deque::with_capacity(cap) -> Deque<T>`, `.len() -> U32`, `.is_empty() -> Bool`, `.clear()`
- `.push_front(v)` / `.push_back(v)`, `.get(idx) -> T` / `.set(idx, v)`, `.rotate_left(k)` / `.rotate_right(k)`
- `.peek_front(fallback)` / `.peek_back(fallback)`, `.pop_front(fallback)` / `.pop_back(fallback)` (plus `Option<T>` variants `.peek_front_opt`, `.peek_back_opt`, `.pop_front_opt`, `.pop_back_opt`)

`q.drain_front(&output, limit)` appends up to `limit` front entries to a caller-owned `Array<T>` in FIFO order and returns the number transferred.

### Generic 4-ary Min-Heap & Max-Heap (`stdlib/heap.dew`)

Cache-friendly **4-ary** opaque heaps `BinaryHeap<T: ord>` and `MaxHeap<T: ord>` ordered by `#impl(ord)` (working over any ordered struct, enum, or scalar):

- Min-heap (`BinaryHeap<T: ord>`): `BinaryHeap::new()`, `with_capacity(cap)`, `from_array(&vals)` ($O(N)$ Floyd heapify), `.len()`, `.is_empty()`, `.clear()`, `.push(v)`, `.peek(fallback)`, `.pop(fallback)`, `.push_pop(v)`, `.replace(v, fallback)`, `.peek_opt()`, `.pop_opt()`
- Max-heap (`MaxHeap<T: ord>`): `MaxHeap::new()`, `with_capacity(cap)`, `from_array(&vals)`, `.len()`, `.is_empty()`, `.clear()`, `.push(v)`, `.peek(fallback)`, `.pop(fallback)`, `.push_pop(v)`, `.replace(v, fallback)`, `.peek_opt()`, `.pop_opt()`

> **Priority queue tip:** Pack `(payload, priority)` with `u32_pair(payload, priority)` so priority occupies the high 32 bits! Smaller priorities pop first, and `u32_low(item)` recovers your payload.

### `Option<T>` Combinators (`stdlib/option.dew`)

`Option<T>` (`enum Option<t> { None; Some(t) }`) is built into the compiler prelude—using `Option<T>`, `Option::Some(v)`, `Option::None`, `match`, or `is` pulls zero stdlib modules. When you want combinators or dot-call methods (`opt.unwrap_or(...)`, `opt.flatten()`, `opt.transpose()`), `stdlib/option.dew` is standalone, zero-dependency, and auto-resolved on any `Option::*` or `option_*` reference (or via `"stdlib": ["option"]` in `dew.json`).

**Portable combinators (all native and Wasm targets):**

| Method (`Option::*`) | Free function | Signature | Notes |
| --- | --- | --- | --- |
| `Option::is_some` / `opt.is_some()` | `option_is_some` | `<t>(opt: Option<t>) -> Bool` | `true` iff `Some(_)` |
| `Option::is_none` / `opt.is_none()` | `option_is_none` | `<t>(opt: Option<t>) -> Bool` | `true` iff `None` |
| `Option::unwrap_or` / `opt.unwrap_or(fallback)` | `option_unwrap_or` | `<t>(opt: Option<t>, fallback: t) -> t` | Unwraps `Some` or returns `fallback` |
| `Option::unwrap` / `opt.unwrap()` | `option_unwrap` | `<t>(opt: Option<t>) -> t` | Unwraps `Some` or deterministically traps (exit `70`) |
| `Option::ok_or` / `opt.ok_or(err)` | `option_ok_or` | `<t, e>(opt: Option<t>, err: e) -> Result<t, e>` | Converts `Some(v)` → `Ok(v)`, `None` → `Err(err)` |
| `Option::and` / `opt.and(other)` | `option_and` | `<t, u>(first: Option<t>, second: Option<u>) -> Option<u>` | Returns `None` if `first` is `None`, else `second` |
| `Option::or` / `opt.or(other)` | `option_or` | `<t>(first: Option<t>, second: Option<t>) -> Option<t>` | Returns `first` if `Some`, else `second` |
| `Option::xor` / `opt.xor(other)` | `option_xor` | `<t>(first: Option<t>, second: Option<t>) -> Option<t>` | `Some` iff exactly one operand is `Some` |
| `Option::from_bool(cond, value)` | `option_from_bool` | `<t>(cond: Bool, value: t) -> Option<t>` | `Some(value)` if `cond`, else `None` |
| `Option::keep_if` / `opt.keep_if(keep)` | `option_keep_if` | `<t>(opt: Option<t>, keep: Bool) -> Option<t>` | Keeps `opt` when `keep` is `true`, else `None` |
| `Option::flatten` / `opt.flatten()` | `option_flatten` | `<t>(opt: Option<Option<t>>) -> Option<t>` | Unwraps one layer of `Option<Option<t>>` |
| `Option::zip` / `opt.zip(other)` | `option_zip` | `<t, u>(first: Option<t>, second: Option<u>) -> Option<(t, u)>` | Pairs two `Some` scalar/`StrView` values into `Some((a, b))`, else `None` |
| `Option::transpose` / `opt.transpose()` | `option_transpose` | `<t, e>(opt: Option<Result<t, e>>) -> Result<Option<t>, e>` | Flips `Option<Result<t, e>>` into `Result<Option<t>, e>` |

**Native function-pointer combinators (`x86_64`, `aarch64`, `riscv64`; `#feature`-gated off Wasm):**
Pass top-level scalar/register-ABI helpers with `fn_ptr(helper)`: `Option::map` (`option_map`), `Option::map_or` (`option_map_or`), `Option::map_or_else` (`option_map_or_else`), `Option::filter` (`option_filter`), `Option::unwrap_or_else` (`option_unwrap_or_else`), `Option::ok_or_else` (`option_ok_or_else`), `Option::is_some_and` (`option_is_some_and`), `Option::is_none_or` (`option_is_none_or`), `Option::zip_with` (`option_zip_with`), and `Option::inspect` (`option_inspect`).

```dew
test "option combinators" {
    let port = Option::from_bool(true, 8080u32)
        .keep_if(true)
        .unwrap_or(80u32)
    assert(port == 8080u32)

    let nested: Option<Option<U32>> = Option::Some(Option::Some(42u32))
    assert(nested.flatten().ok_or(-1) is Result::Ok(42u32))
}
```

> **Design notes:** `Option<NonNull<T>>` and `Option<fn(...) -> ...>` use single-word zero-niche lowering (`0` = `None`) and work seamlessly with every `Option::*` combinator except `Option::zip` (Dew tuples only hold scalar/`StrView` elements—use `Option::zip_with` or `match` for `NonNull<T>`, `fn(...)`, or `struct` payloads). Methods that require traits (`unwrap_or_default`, `contains`), closures, or mutable enum borrows (`take`/`replace`) are intentionally omitted—use `unwrap_or`, `match` / `is Some(v)`, or `var` reassignment instead.

### Core Algebraic Types & SWAR (`stdlib/types.dew`, `stdlib/swar.dew`)

- **`stdlib/types.dew`**: `Ordering` (`Less`, `Equal`, `Greater`), `Either<l, r>`, `ControlFlow<b, c>`, `Bound<t>` (`Unbounded`, `Included`, `Excluded`), `EntryState<v>`, `SearchResult` (`Found`, `Missing`), `CollectionError`, `IoError`, `Poll<t>`, `Range<t>`, numeric `cmp_*`/`min_*`/`max_*`/`clamp_*`, and generic `result_*`/`either_*`/`control_*` combinators.
- **`stdlib/swar.dew`**: Strongly typed zero-cost thin-newtype SWAR vectors (`U8x4`, `I8x4`, `U16x2`, `I16x2`, `U8x8`, `I8x8`, `U16x4`, `I16x4`, `U32x2`, `I32x2`) with lane-isolated `#impl` operators (`+`, `-`, `*`, `&`, `|`, `^`, `~`, `<<`, `>>`, unary `-`, `==`, `Default`, `Hash`), zero-cost `.as_*()` reinterpretations, `from_halves`/`.lo()`/`.hi()`, and byte helpers (`has_zero`, `has_byte`, `find_zero`, `find_byte`, `eq_mask`, `avg_u`), alongside legacy `Swar32`/`Swar64` operations.

### Extended High-Performance Collections

All extended collections are opaque thin newtypes occupying a **single** checked `Array<U64>` (or `Array<I64>`) scratch slot and delegating hot loops to freestanding Dew runtime kernels (`runtime/checked/collections_*.dew`):

| Module | Opaque Types | Highlights |
| --- | --- | --- |
| `stdlib/btree.dew` *(needs `types.dew`)* | `BTreeMap<K: ord, V>`, `BTreeSet<T: ord>`, `BTreeEntry<K, V>` | Order-16 flat-pool B-Tree (15 keys/node): `BTreeMap::new()`, `.put`/`.get`/`.remove`, `.min`/`.max`/`.pop_min`/`.pop_max` (`Option<BTreeEntry<K, V>>`), `.lower_bound`/`.upper_bound`, `Bound<K>` `.range_keys`/`.range_entries` |
| `stdlib/bitset.dew` | `BitSet` | 64 bits/word: `BitSet::new(bits)`, 128-bit SIMD `.and`/`.or`/`.xor`/`.and_not(&other)`, SWAR `.count()`, $O(\text{popcount})$ `.next_set` / `.next_set_or` |
| `stdlib/arena.dew` | `SlotMap<V>`, `SlotKey<V>` | Generic generational sparse-to-dense arena with phantom-typed ABA protection: `SlotMap::new()` / `with_capacity(cap)`, $O(1)$ `.insert`/`.get`/`.get_or`/`.set`/`.remove`/`.delete`, contiguous dense iteration |
| `stdlib/lru.dew` | `LruCache<K: hash + eq, V>` | Generic fixed-capacity $O(1)$ LRU cache: `LruCache::new(cap)` / `new_seeded(cap, seed)`, `.get`/`.get_or_put`/`.put`/`.peek`, `.hits()`/`.misses()` stats |
| `stdlib/disjoint_set.dew` | `DisjointSet` | Union-Find with iterative path-halving + union-by-size: `DisjointSet::new(n)`, `.find`, `.union`, `.connected`, `.component_size`, `.components`, `.add`, `.reset` |
| `stdlib/fenwick.dew` | `FenwickTree<T: add + sub + default>` | Generic Binary Indexed Tree: `FenwickTree::new(n)` / `from_array(&vals)`, $O(\log N)$ `.add`/`.prefix_sum`/`.range_sum`/`.get`/`.set`, binary-lifted `.lower_bound` and signed-safe `.lower_bound_scan` |
| `stdlib/trie.dew` | `Interner`, `ByteTrie<V>`, `TrieMatch<V>` | $O(1)$ packed UTF-8 `Interner::new()` (`U32` symbol IDs, `.intern`/`.lookup`/`.resolve`) + generic `ByteTrie<V>::new()` with `.prefix_count` and `.longest_prefix -> Option<TrieMatch<V>>` |
| `stdlib/fast_sort.dew` *(needs `types.dew`)* | uses `SearchResult` | Linear-time 8-bit LSD Radix Sort (`fast_sort_u32/i32/u64/i64`), $O(N)$ `fast_sort_u8` counting sort, direct IEEE-754 total-order float sorting & search (`sort_f64`/`sort_f32`/`sort_f64_paired`, `is_sorted_f64`/`f32`, `binary_search_f64`/`f32` plus `sort_f64_bits`/`sort_f32_bits`/`sort_f64_bits_paired`), native `fn`-pointer `sort_{u32,i32,u64,i64}_by`, branchless `binary_search_*`, generic `nth_element<T: ord>` / `dedup<T: eq>` + scalar `nth_element_*` / `dedup_*` |
| `stdlib/bloom.dew` | `BloomFilter<T: hash>`, `MiniBloom<T: hash>` | Generic 512-bit cache-line blocked `BloomFilter::new(items, bpi)` (1 cache line/query + SIMD `.union(&other)`) and 64-bit register `pub opaque` `MiniBloom<T: hash>` |

> **Tight-loop tip:** In Dew, aggregate returns such as `Option<T>` allocate a caller-scoped scratch slot (256 slots per activation; non-escaping loop temporaries are reclaimed per iteration). Inside long loops within one function, prefer the zero-scratch scalar methods (`m.get(k, 0u64)`, `bt.pop_min_key(0u64)`, `bs.next_set_or(i, U32_MAX)`, `sm.get_or(k, 0u64)`, `sm.delete(k)`, `lru.get(k, 0u64)`, `binary_search_u64_pos`).

---

## 7. Codecs, Crypto, Compression, Formats, URLs, JSON, YAML & TOML (`base64.dew`, `hex.dew`, `crypto.dew`, `compress.dew`, `csv.dew`, `glob.dew`, `semver.dew`, `uuid.dew`, `url.dew`, `json.dew`, `yaml.dew`, `toml.dew`)

### Base64, Hex, Pure-Dew Crypto & Compression (`base64.dew`, `hex.dew`, `crypto.dew`, `compress.dew`)

- **Base64 & Hex:** `base64_encode`/`base64_decode` (standard padded, runtime-accelerated), `base64_encode_nopad`/`base64_decode_nopad`, `base64url_encode`/`base64url_decode`, `base64url_encode_nopad`/`base64url_decode_nopad`, and `hex_encode`/`hex_decode`. All decoders roll back `output` on malformed input.
- **Crypto & KDFs (`stdlib/crypto.dew`, standalone, zero libc):** `sha256`/`sha256_hex`, opaque streaming `Sha256State` (`Sha256State::new()`, `.update`, `.update_slice`, `.finalize`, `.finalize_hex`), `sha512`/`sha512_hex`, `sha1`/`sha1_hex`, `hmac_sha256`/`hmac_sha512`/`hmac_sha512_hex`, AVX2 8-way/4-way SIMD-accelerated `blake3`/`blake3_hex`/`blake3_keyed`/`blake3_derive_key`, `hkdf_sha256`/`hkdf_sha256_expand`, `pbkdf2_hmac_sha256`, incremental `crc32`/`crc32_update`, `fnv1a64*`, and constant-time `ct_bytes_equal`.
- **Compression (`stdlib/compress.dew`, standalone, zero libc):** Precomputed `.rodata`-table RFC 1951 `deflate_compress`/`deflate_decompress` (stored, fixed, and dynamic Huffman inflate + LZ77 deflate), RFC 1950 `zlib_compress`/`zlib_decompress` + incremental `adler32`/`adler32_update`, and RFC 1952 `gzip_compress`/`gzip_decompress` (CRC-32 + ISIZE checked, zip-bomb `max_out` capped with atomic rollback).
- **Text/ID Formats (`glob.dew`, `semver.dew`, `csv.dew`, `uuid.dew` — all standalone):**
  - `glob.dew`: iterative O(P×T) path-aware (`*`, `**`, `?`, `[a-z]`, `[!a-z]`, `\`) and raw wildcard matching (`glob_match*`, `glob_match_raw*`).
  - `semver.dew`: SemVer 2.0.0 parsing, precedence comparison, formatting, and range matching (`SemVer::parse*`, `SemVer::compare*`, `SemVer::matches_req*`, and `^`, `~`, `=`, `>`, `>=`, `<`, `<=`, `*`, `,`, `||`).
  - `csv.dew`: RFC 4180 opaque `CsvReader` cursor (`CsvReader::default()`/`CsvReader::new(delim)`, `.next_row(&src, &fields) -> Option<U32>`, `.decode_field(&src, &fields, col, &out)`, `.has_error()`), `CsvWriter` builder (`CsvWriter::default(&out, &st)`/`new`, `.field(s)`, `.field_bytes(&b)`, `.end_row()`), and stateless field writers (`csv_write_field`, `csv_write_field_str`).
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
| `json_print` / `json_pretty` | `(input: &Array<U8>, output: &Array<U8>[, indent: U32]) -> U32` | Validates & appends compact or pretty-printed JSON; same return codes |
| `json_string_value` / `json_decode_string` | `(...) -> Bool` | Unescapes a string token range (or token index) into UTF-8 bytes |
| `json_quote` | `(input: &Array<U8>, output: &Array<U8>) -> Bool` | Appends a quoted JSON string literal from UTF-8 bytes |
| `json_token_count` / `kind` / `start` / `end` / `json_skip` | `(tokens: &Array<U32>, idx: U32) -> U32` | Tape metadata access and subtree skipping (`JSON_NOT_FOUND` on bounds miss) |
| `json_object_get[_bytes][_pos]` / `json_array_len` / `json_array_get[_pos]` | `(...) -> Option<U32> \| U32` | Direct object key lookup and array element indexing on the token tape |
| `json_token_is_null` / `as_bool` / `as_u64` / `as_i64` / `as_f64` | `(...) -> Bool \| Option<T>` | Typed scalar extraction from token indices |
| `JsonState::new`, `st.write_*` | `(self: &JsonState, out: &Array<U8>, ...)` | Opaque zero-DOM streaming JSON writer (`JsonState::new()`), including shortest round-trip `st.write_f64` / `st.write_f64_field` (emitting `null` for `NaN`/`±Inf`) |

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

Both modules parse UTF-8 source buffers (`src: &Array<U8>`) into a compact flat node table (`4-word header + 6 U32 words/node`, zero AST/DOM allocations) inside an opaque thin newtype with receiver-first dot-call methods working identically on native and Wasm:

- **`stdlib/yaml.dew` (`pub opaque enum YamlDoc { YamlDoc(Array<U32>) }`):** YAML 1.2 Core Schema parser, zero-rescan navigator, and writer.
  - Node kinds: `YAML_NONE`, `YAML_NULL`, `YAML_BOOL`, `YAML_INT`, `YAML_FLOAT`, `YAML_STR`, `YAML_SEQ`, `YAML_MAP`; error codes `YAML_OK` / `YAML_ERR_*`.
  - Parse & navigate: `YamlDoc::new()`, `YamlDoc::root()`, `doc.parse(&src)`, `doc.error_code()`/`error_pos()`/`node_count()`, `doc.node_kind(id)`/`len(id)`/`first_child(id)`/`next_sibling(id)`/`as_raw_bounds(id)`, `doc.is_null(&src, id)`/`as_bool(&src, id)`/`as_i64(&src, id)`/`as_f64(&src, id)`/`as_str(&src, id, &out)`, `doc.seq_get(id, idx)`, `doc.map_get(&src, id, key)`/`map_get_bytes(&src, id, &key)`.
  - Writer: `yaml_write_indent`, `yaml_write_str`/`str_lit`, `yaml_write_key`/`key_bytes`, `yaml_write_seq_item`, `yaml_write_bool`/`null`/`i64`/`f64`.
- **`stdlib/toml.dew` (`pub opaque enum TomlDoc { TomlDoc(Array<U32>) }`):** TOML 1.0 parser, dotted-path navigator, and writer.
  - Node kinds: `TOML_NONE`, `TOML_STR`, `TOML_INT`, `TOML_FLOAT`, `TOML_BOOL`, `TOML_DATETIME`, `TOML_ARRAY`, `TOML_TABLE`; error codes `TOML_OK` / `TOML_ERR_*`.
  - Parse & navigate: `TomlDoc::new()`, `TomlDoc::root()`, `doc.parse(&src)`, `doc.error_code()`/`error_pos()`/`node_count()`, `doc.node_kind(id)`/`len(id)`/`first_child(id)`/`next_sibling(id)`/`as_raw_bounds(id)`/`is_datetime(id)`, `doc.as_bool(&src, id)`/`as_i64(&src, id)`/`as_f64(&src, id)`/`as_str(&src, id, &out)`, `doc.array_get(id, idx)`, `doc.table_get(&src, id, key)`/`table_get_bytes(&src, id, &key)`, and dotted-path `doc.path_get(&src, "server.port")`.
  - Writer: `toml_write_table_header`, `toml_write_array_table_header`, `toml_write_str_value`/`str_lit`, `toml_write_key_str`/`key_str_lit`/`key_i64`/`key_f64`/`key_bool`.

---

## 8. Files & Time (`stdlib/files.dew`, `stdlib/time.dew`)

### Files (`stdlib/files.dew`, requires `bytes.dew`)

Works on native Linux, macOS, and Windows paths, as well as paths relative to WASI Preview 1's first preopened directory (`--dir=.`):

- `read_file(path: String, output: &Array<U8>, limit: U32) -> Bool` (and `Files::read`/`read_path`) — appends up to `limit` bytes; returns `false` (rolling back `output`) on error or if file exceeds `limit`.
- `write_file(path: String, input: &Array<U8>) -> Bool` (and `Files::write`/`write_path`) — creates or truncates and writes the entire array.
- `LineScanner` (`LineScanner::new(len)`, `.next(&content) -> Option<ByteSpan>`, `.pos()`, `.is_eof()`) — opaque zero-copy LF/CRLF line cursor returning `ByteSpan` slices without sentinel bit unpacking.
- `file_line(input: &Array<U8>, first: U32) -> U64` (and `Files::line`) — classic packed-word scanner returning `18446744073709551615u64` (`U64::MAX`) at EOF.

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
- `time_iso_utc(seconds: I64, nanos: U32, output: &Array<U8>) -> Bool` — appends ISO-8601 UTC timestamp for years `0000`–`9999` (adds 9 fractional digits iff `nanos != 0`).
- `Duration` and `Instant` thin newtypes (`Duration::from_nanos`/`micros`/`millis`/`secs`, `as_nanos`/`micros`/`millis`/`secs`, `saturating_add`/`sub`, `is_zero`; `Instant::now()`, `t.elapsed()`, `t2.duration_since(t1)`).
- `DateTimeUtc`, `time_from_epoch`, `time_to_epoch`, `time_is_leap_year`, `time_days_in_month`, and `time_parse_iso_utc` — civil UTC date/time decomposition, reconstruction, and RFC 3339 / ISO-8601 parsing (including `Z`/`z`, fractional seconds `.fff...`, and `±HH:MM` UTC offsets).

---

## 9. Networking & HTTP (`stdlib/net.dew`, `stdlib/http.dew`)

### Blocking IPv4 TCP (`stdlib/net.dew`, requires `bytes.dew`)

Works on native Linux (direct syscalls, `/etc/hosts`, and UDP DNS from `/etc/resolv.conf`), native macOS (`libSystem` BSD sockets + `getaddrinfo`), native Windows (on-demand `ws2_32.dll` Winsock2 + `getaddrinfo`), and WASI 0.2:

| Function | Signature | Notes |
| --- | --- | --- |
| `tcp_resolve` | `(name: String) -> U64` | `u32_low` = IPv4 `U32` (`127.0.0.1` is `2130706433u32`); `u32_high` = `1` on success |
| `tcp_resolve_bytes` | `(name: &Array<U8>) -> U64` | Byte-array variant of `tcp_resolve` |
| `tcp_connect` | `(address: U32, port: U32) -> U32` | Returns socket handle (`0` on failure) |
| `tcp_listen` | `(address: U32, port: U32, backlog: U32) -> U32` | `port == 0` binds an ephemeral port; `0` on failure |
| `tcp_accept` | `(listener: U32) -> U32` | Accepts one connection (`0` on failure) |
| `tcp_port` | `(socket: U32) -> U32` | Reads bound port (`0` on failure) |
| `tcp_read` | `(socket: U32, output: &Array<U8>, limit: U32) -> I32` | Appends up to `limit`; returns bytes read, `0` at EOF, `-1` on error |
| `tcp_write` | `(socket: U32, input: &Array<U8>) -> Bool` | Sends entire array |
| `tcp_close` | `(socket: U32) -> Bool` | Always close every socket & listener handle |

### Blocking Cleartext HTTP/1.1 (`stdlib/http.dew`, requires `bytes.dew`)

```dew
pub fn http_request(
    address: String,
    method: String,
    input: &Array<U8>,
    headers: &Array<U8>,
    output: &Array<U8>,
    limit: U32,
) -> U32
```

Returns the final HTTP status code (or `0` on transport/URL/framing/size failure, leaving `headers` and `output` untouched). Handles `Content-Length`, chunked transfer encoding, close-delimited bodies, and bodyless `HEAD`/`204`/`304` responses. Also provides the `Http::*` static namespace, opaque `HeaderIter` cursor (`HeaderIter::new()`, `.next(&hdrs, &name, &val) -> Bool`, `.is_done()`), `http_request_bytes`, `http_request_follow` (redirect following), `http_header_get`, `http_parse_request_head`/`http_parse_response_head`, `http_write_response_head`, `http_status_reason`, `http_chunked_encode`/`decode`, and `http_resolve_location`.

**Linking for WASI 0.2 sockets:**

```sh
./dew compile --target=wasm32-wasi -o build/app.wasm app.dew
python3 scripts/link_wasm.py build/app.wasm build/app-sockets.wasm \
  --wasi-sockets-adapter path/to/wasi_snapshot_preview1.command.wasm
wasmtime run -S inherit-network=y -S allow-ip-name-lookup=y build/app-sockets.wasm
```

*(When invoking `build/dewdrop-dew` directly or using `--no-auto-stdlib`, pass `stdlib/http.dew stdlib/bytes.dew` explicitly.)*

---

## 10. Zig-Style Streams, Sync FS, IPv4/IPv6 Sockets, and Host TLS

`dew` resolves `stdlib/types.dew`, `stdlib/bytes.dew`, and `stdlib/io.dew` automatically when you use these modules (pass them explicitly only with direct `build/dewdrop-dew` or `--no-auto-stdlib`). All four return typed `Result<T, IoError>` values and run on zero-libc Linux syscalls (with host OpenSSL TLS), native macOS (`libSystem`), native Windows (`kernel32.dll` + on-demand `ws2_32.dll`), and pure adapter-free WASI 0.2 (`--wasi2` / `--target=wasm32-wasip2`). Host TLS (`stdlib/tls.dew`) remains Linux-only; macOS and Windows return `tls_supported() == false`.

### Buffered Streams (`stdlib/io.dew`)

Concrete Zig-style opaque buffered `Reader` and `Writer` backed by a single packed `Array<U64>` (1 byte/byte with inline buffer + closed-tag runtime dispatch, zero vtables):

- **Constructors:** `Reader::from_bytes`, `Reader::from_str`, `Reader::from_writer`, `Reader::empty`, `Reader::stdin`, `Reader::from_file_handle`, `Reader::from_tcp_handle`, `Reader::from_tls_handle`; matching `Writer::to_memory`, `Writer::to_memory_with_cap`, `Writer::stdout`, `Writer::stderr`, `Writer::discard`, and handle writers.
- **Reading (`r: &Reader`):** `.peek_byte`, `.take_byte`, `.toss`, `.discard`, `.peek_bytes`, `.read_some`, `.read_exact`, `.read_all`, `.read_line`, `.read_line_trim_cr`, SWAR-accelerated `.take_delimiter_exclusive` / `.take_delimiter_inclusive`, `.set_limit`, endian reads (`.take_u16_le`/`.take_u32_be`/`.take_u64_le`/etc.), and direct packed-buffer `.stream_to(&writer, max)` / `.stream_all(&writer)`.
- **Writing (`w: &Writer`):** `.write_byte`, `.write_all`, `.write_str`, `.write_view`, `.splat_byte`, `.write_dec_u32`/`i32`/`u64`/`i64`, `.write_hex_u64`, endian writes (`.write_u16_le`/`.write_u32_be`/`.write_u64_le`/etc.), `.copy_bytes(&out)`, `.reset()`, and `.flush()`.
- **Console shortcuts:** `write(text)`, `write_ln(text)`, `write_bytes(&buf)`, `write_ln_bytes(&buf)` (stdout + flush); `write_err(text)`, `write_err_ln(text)`, `write_err_bytes(&buf)`, `write_err_ln_bytes(&buf)` (stderr + flush); `read_in(&out, max_bytes)` (single line from stdin without over-reading past `\n`, trimming optional `\r`) and `read_in_all(&out, max_bytes)`.

### CLI Arguments, Flags, Environment, Paths & Processes (`args.dew`, `flags.dew`, `env.dew`, `path.dew`, `process.dew`)

- **Raw arguments (`stdlib/args.dew`, requires `bytes.dew`):** Works on native Linux, macOS, Windows, and WASI Preview 1 (`wasm32-wasi`): `Args::count()`, `Args::get(index, &out)` (and `args_count`, `args_get`, `args_buf_eq_str`, `args_buf_starts_with`, `args_buf_slice_append`).
- **Declarative flag parser (`stdlib/flags.dew`, requires `bytes.dew`, `args.dew`):** Single-slot opaque `Flags` (`pub opaque enum Flags { Flags(Array<U8>) }`) parser with O(1) scratch-slot parsing across arbitrary argument counts. Construct with `Flags::new(program, desc)`, register options with `.bool_flag`, `.str_flag`, `.u32_flag`, `.i64_flag`, and `.alias`; parse via `.parse()` / `.parse_range(start, end)` / `.parse_packed(&argv, skip)`; inspect via `.has`, `.count`, `.get`, `.get_at`, `.get_u32`, `.get_i64`, `.pos_count`, `.pos_get`, `.error`, and `.format_usage` (plus static `Flags::pack_arg(&argv, s)`). Supports short flags (`-h`, `-vh`, `-o val`, `-o=val`, `-oval`), long flags (`--flag`, `--opt val`, `--opt=val`), `--` end-of-options, and `-` as a positional argument. Dogfooded by `dewdis` (`tooling/dis/main.dew`).
- **Platform introspection (`stdlib/platform.dew`, standalone):** Compile-time target/OS queries via `Platform::*` or free functions: `platform_arch`, `platform_os`, `platform_is_linux`, `platform_is_macos`, `platform_is_windows`, `platform_is_wasi`, `platform_is_unix`, `platform_is_wasm`, `platform_path_sep`, `platform_path_list_sep`, `platform_exe_suffix`, and `platform_line_ending`.
- **Environment, executable path & working directory (`stdlib/env.dew`, requires `bytes.dew`):** `Env::get`/`has`/`cwd`/`exe`/`home_dir`/`temp_dir` and free functions `env_get(name, &out)`, `env_get_bytes(&name, &out)`, `env_has(name)`, `env_cwd(&out)`, `env_exe(&out)` (current executable path on Linux/macOS/Windows; returns `false` on WASI), `env_home_dir(&out)`, and `env_temp_dir(&out)`.
- **Portable path helpers (`stdlib/path.dew`, standalone):** Pure byte-level helpers working on native (POSIX `/` on Unix/Wasm; `\` + drive-prefix aware on Windows): opaque `PathBuf` builder (`PathBuf::new()`/`from_str(s)`/`from_bytes(&b)`, `.push`/`.push_bytes`/`.normalize`/`.with_extension`/`.basename`/`.dirname`/`.extension`/`.stem`/`.is_abs`/`.is_relative`/`.len`/`.is_empty`/`.clear`/`.as_bytes()`/`.as_view()`) and stateless `Path::*` static namespace (`Path::is_abs`, `is_relative`, `join`, `join_str`, `dirname`, `basename`, `extension`, `stem`, `normalize`, `has_suffix`, `with_suffix`).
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
./dew compile --target=wasm32-wasi -o build/app.wasm app.dew
python3 scripts/link_wasm.py --wasi2 build/app.wasm build/app-wasi2.wasm
wasmtime run -W multi-memory=y --dir=. -S inherit-network=y -S allow-ip-name-lookup=y build/app-wasi2.wasm
```

Or run tests directly with `./dew test --target=wasm32-wasip2 ...`.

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

Zero-allocation, freestanding- and bare-metal-kernel-profile-safe (`--os=none --profile=kernel`) modules built on transparent opaque single-variant ADTs, `#repr(C)`/`#align(N)` layouts, zero-niche `Option<NonNull<t>>`, and explicit `unsafe` blocks:

| Module | Requires | Types & Highlights |
| --- | --- | --- |
| `stdlib/ptr.dew` | *(standalone)* | Opaque transparent `Ptr<t>`, `MutPtr<t>`, and `#non_zero NonNull<t>` with typed arithmetic (`ptr_add`, `ptr_sub`, `ptr_offset`, `ptr_byte_offset`, `ptr_diff`), alignment checks, aligned/unaligned/volatile reads & writes, bulk copy/move/set, and `non_null_new`/`non_null_from_addr` |
| `stdlib/slice.dew` | `ptr.dew` | Two-word `#repr(C)` non-owning `Slice<t>` and `MutSlice<t>` with checked (`slice_get`, `slice_at`, `mut_slice_set`, `slice_subrange`) and `unsafe` unchecked indexing plus bulk fill/copy helpers |
| `stdlib/addr.dew` | `ptr.dew` | Nine distinct opaque zero-overhead address-domain types (`PhysAddr`, `VirtAddr`, `PageAddr`, `FrameId`, `DmaAddr`, `UserPtr<t>`, `MmioPtr<t>`, `PerCpuPtr<t>`, `Handle<t>`) preventing domain mixing at compile time |
| `stdlib/atomic.dew` | `ptr.dew` | Explicit-ordering `AtomicU32`, `AtomicU64`, `AtomicUSize`, and `AtomicBool` (`U32`-backed for native `xchg`/`cas`) wrappers (`ORDER_RELAXED`..`ORDER_SEQ_CST`), compiler/hardware fences, `SpinLock`, `Once`, `RwSpinLock`, `WaitGroup`, and lock-free `SpscRing` |
| `stdlib/alloc_foundation.dew` | `ptr.dew`, `addr.dew` | Seven caller-backed, zero-heap allocators and intrusive structures: `BumpAllocator`, `ObjectPool<t>`, `FrameBitmapAllocator`, `IntrusiveList`, `IntrusiveAvlTree`, `RingBuffer<t>`, and 4 KiB page-sized `SlabAllocator<t>` |

Run `just check-native-memory` to verify the full native systems, opacity, allocator, and `--os=none --profile=kernel` suite.

---

## 12. Randomness & Host Declarations (`random.dew`, `wasi.dew`, `facet.dew`)

### Deterministic PRNG (`stdlib/random.dew`)

SplitMix64 generator exposed as an opaque thin newtype (`pub opaque enum SplitMix64 { SplitMix64(Array<U64>) }`):

- `SplitMix64::new(seed: U64) -> SplitMix64`
- `rng.state() -> U64`
- `rng.next_u64() -> U64` / `rng.next_u32() -> U32`
- `rng.bounded(bound: U32) -> U32` / `rng.bounded_u64(bound: U64) -> U64` — unbiased draws in `[0, bound)` (asserts `bound != 0`)
- `rng.next_bool() -> Bool` / `rng.next_f64() -> F64` — uniform coin flip and `[0.0, 1.0)` float draw
- `rng.fill_bytes(&out, count: U32) -> U32` — appends `count` pseudorandom bytes
- `rng.shuffle_u32(&items)` / `rng.shuffle_u64(&items)` — in-place Fisher–Yates shuffle

```dew
test "deterministic PRNG" {
    let rng = SplitMix64::new(42u64)
    let roll = rng.bounded(6u32)
    assert(roll < 6u32)
}
```

### Reusable WASI & Facet Imports (`stdlib/wasi.dew`, `stdlib/facet.dew`)

- `stdlib/wasi.dew` declares 40 `extern "std:wasi"` Preview 1 imports (args, environ, clocks, `proc_exit`, `random_get`, `fd_*`, `path_*`, `sock_*`).
- `stdlib/facet.dew` declares 29 `extern "std:facet"` Facet 0.1 imports (`abi_version`, `proc_exit`, `sleep_for`, `fd_*`, `path_*`, `socket_*`, `poll_*`).

---

## 13. Formatting, Logging, Regex, Diff & Statistics (`fmt.dew`, `log.dew`, `regex.dew`, `diff.dew`, `stats.dew`)

Pure-Dew, zero-GC utility modules with `Type::method` namespaces and zero leaked private helpers:

| Module | Requires | Key Types & Functions |
| --- | --- | --- |
| `stdlib/fmt.dew` | *(standalone)* | `Fmt::bytes` / `fmt_bytes_human` (`"1.50 KiB"`), `Fmt::duration` / `fmt_duration_human` (`"148.3 ms"`), `Fmt::u64_commas`, `Fmt::i64_commas` (`I64_MIN`-safe), `Fmt::hex_u64`, `Fmt::pad_left*`/`pad_right*`, `Fmt::template1/2/3*` (`"{}"` substitution with `"{{"`/`"}}"` escapes) |
| `stdlib/log.dew` | `bytes.dew`, `env.dew`, `io.dew`, `time.dew`, `types.dew` | `LogLevel` (`Trace`..`Off`, `parse`/`as_str`/`rank`), `LogFormat` (`Text`/`JsonLines`), `Logger` (`default`/`new`/`from_env`/`with_timestamps`/`enabled`/`format_into`/`format_kv_into`/`emit`/`emit_kv`), plus `log_debug`/`log_info`/`log_warn`/`log_error` |
| `stdlib/regex.dew` | `bytes.dew` | Linear-time Thompson NFA / PikeVM (`O(N*M)`, zero recursion, zero ReDoS) as opaque `Regex`: `Regex::new()`, `re.compile*` -> `Result<U32, RegexError>`, `re.is_match*`, `re.find` -> `Option<ByteSpan>`, `re.find_all`, `re.replace_all` |
| `stdlib/diff.dew` | `bytes.dew` | Two-row `O(min(N,M))`-space `Diff::levenshtein*`, Myers `O((N+M)D)` line diff `Diff::lines` with zero-overhead thin newtype `DiffOp` (`DIFF_EQUAL`/`DIFF_DELETE`/`DIFF_INSERT`), and `Diff::format_unified` |
| `stdlib/stats.dew` | `math.dew`, `fast_sort.dew`, `types.dew`, `io.dew`, `bytes.dew` | Native `Array<F64>` `Stats::sum` (Neumaier), `mean`, `min`, `max`, Welford `variance`/`sample_variance`/`stddev`, non-mutating `median`/`percentile`/`iqr`/`mad`, `dot`, `covariance`/`sample_covariance`, and `correlation` |

---

## 14. Pure-Dew C99 `libc_*`, Formal Proof & Polyglot Frontend Modules

- **Pure-Dew C99 `libc_*` (11 `auto: false` modules + 27 bundled headers in `stdlib/libc/include/`):** `libc_ctype.dew`, `libc_errno.dew`, `libc_malloc.dew`, `libc_math.dew`, `libc_posix.dew`, `libc_printf.dew`, `libc_scanf.dew`, `libc_stdio.dew`, `libc_stdlib.dew`, `libc_string.dew`, `libc_time.dew` (auto-resolved on demand by `dew cc` unless `-ffreestanding` is passed; see [C99 Frontend](../c99.md)).
- **Proof & checked-math modules (5 modules):** `checked_math.dew`, `proof_arith.dew`, `proof_bitvec.dew`, `proof_seq.dew`, `proof_sort.dew` (see [Formal Verification](../formal-verification.md)).
- **Lean 4 runtime & bundled prelude (7 `.dew` modules + 45 `.lean` modules in `stdlib/lean/`):** `lean_core.dew`, `lean_nat.dew`, `lean_int.dew`, `lean_bitvec.dew`, `lean_list.dew`, `lean_bigint.dew`, `lean_rc.dew` (auto-attached for `.lean` inputs; see [Lean 4 Frontend](../lean.md)).
- **Rust, Zig & K1 zero-libc runtime helpers (4 modules):** `rust_rt.dew` (auto-attached for `.rs`), `zig_rt.dew` (isolated per-allocator stacks + Linux syscalls, auto-attached for `.zig`), `k1_rt.dew` (auto-attached for `.k1`), and `k1_posix.dew` (zero-libc `:posix-linux` syscalls). See [Rust](../rust.md), [Zig](../zig.md), and [K1](../k1.md).

**Next:** [Testing, Targets, Linking & Foreign Functions →](06-testing-targets-and-ffi.md)
