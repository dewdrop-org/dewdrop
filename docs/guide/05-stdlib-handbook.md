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

Across all **46** stdlib modules, the shared dependency modules are **`stdlib/bytes.dew`**, **`stdlib/types.dew`**, **`stdlib/io.dew`**, **`stdlib/args.dew`**, **`stdlib/env.dew`**, **`stdlib/path.dew`**, **`stdlib/fs.dew`**, **`stdlib/ptr.dew`**, and **`stdlib/addr.dew`**:

| If you use... | Also include |
| --- | --- |
| `args.dew`, `binbuf.dew`, `buffers.dew`, `env.dew`, `files.dew`, `http.dew`, `net.dew`, `url.dew` | `stdlib/bytes.dew` |
| `flags.dew` | `stdlib/bytes.dew`, `stdlib/args.dew` |
| `btree.dew`, `fast_sort.dew` | `stdlib/types.dew` |
| `io.dew` | `stdlib/types.dew`, `stdlib/bytes.dew` |
| `fs.dew`, `sockets.dew`, `tls.dew` | `stdlib/types.dew`, `stdlib/bytes.dew`, `stdlib/io.dew` |
| `process.dew` | `stdlib/bytes.dew`, `stdlib/types.dew`, `stdlib/io.dew`, `stdlib/env.dew`, `stdlib/path.dew`, `stdlib/fs.dew` |
| `addr.dew`, `atomic.dew`, `slice.dew` | `stdlib/ptr.dew` |
| `alloc_foundation.dew` | `stdlib/ptr.dew`, `stdlib/addr.dew` |
| `arena.dew`, `arrays.dew`, `base64.dew`, `bitset.dew`, `bloom.dew`, `bytes.dew`, `deque.dew`, `disjoint_set.dew`, `facet.dew`, `fenwick.dew`, `hash.dew`, `heap.dew`, `hex.dew`, `json.dew`, `lru.dew`, `numbers.dew`, `option.dew`, `path.dew`, `ptr.dew`, `random.dew`, `sort.dew`, `swar.dew`, `time.dew`, `trie.dew`, `types.dew`, `wasi.dew` | *(standalone — `Option` and `Result` are built into the compiler prelude)* |

> **Target-specific raw Wasm ABI files:** `stdlib/wasi.dew` and `stdlib/facet.dew` declare raw `extern "std:wasi"` / `extern "std:facet"` host imports; do not combine them with each other or with `stdlib/args.dew` (which declares `args_get`).

*(For `fs.dew` and `sockets.dew` on WASI 0.2, link with `scripts/link_wasm.py --wasi2` or run `dew test -Dtarget=wasm32-wasip2`. For legacy `net.dew`/`http.dew` on Wasm, link with `--wasi-sockets-adapter`; see [Networking, Streams, FS & TLS](#10-zig-style-streams-sync-fs-ipv4ipv6-sockets-and-host-tls).)*

---

## 2. Shared Conventions

The entire standard library follows a consistent, zero-surprise style:

1. **Append to caller-owned buffers:** Formatting, encoding, decoding, and reading functions take `output: Ref<Array<U8>>` (or `Ref<Array<U32>>`) and **append** to it. That lets you assemble large outputs into one buffer with zero extra allocations.
2. **Atomic rollback on error:** Fallible appending functions (`base64_decode`, `hex_decode`, `read_file`, `builder_finish`, `json_parse`, `json_print`, `url_parse`, `http_request`, `time_iso_utc`) leave your output array **completely intact** when they fail.
3. **Mutating helpers return the new length:** Functions like `array_extend`, `bytes_append_string`, `append_u32_decimal`, `sort_u32`, `deque_push_back`, and `heap_push` return the resulting `U32` length.
4. **Fallback-based containers:** `hash`, `deque`, and `heap` lookups/pops take a caller-chosen `fallback: U64` so they stay lightweight and non-allocating; use `*_contains` or `*_len` when you need to distinguish an empty/missing entry from a stored fallback value.

---

## 3. Numbers & Decimal Formatting (`stdlib/numbers.dew`)

Checked whole-string decimal parsers (rejecting `null`, empty strings, lone `-`, non-digits, and overflow) and append-based formatters:

| Function | Signature | Notes |
| --- | --- | --- |
| `parse_u32_decimal` / `parse_u64_decimal` | `(text: String) -> Option<U32 \| U64>` | Returns `None` on invalid text or overflow |
| `parse_i32_decimal` / `parse_i64_decimal` | `(text: String) -> Option<I32 \| I64>` | Accepts leading `-`, including `MIN` values |
| `append_u32_decimal` / `append_u64_decimal` | `(output: Ref<Array<U8>>, value: U32 \| U64) -> U32` | Appends ASCII digits; returns new length |
| `append_i32_decimal` / `append_i64_decimal` | `(output: Ref<Array<U8>>, value: I32 \| I64) -> U32` | Appends optional `-` + digits; returns new length |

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
| `array_extend<t>` | `(output: Ref<Array<t>>, input: Array<t>) -> U32` | Appends all items from `input` |
| `array_repeat<t>` | `(output: Ref<Array<t>>, value: t, count: U32) -> U32` | Pushes `value` `count` times |
| `array_copy<t>` | `(input: Array<t>) -> Array<t>` | Returns an independent copy |
| `array_copy_range<t>` | `(input: Array<t>, first: U32, stop: U32) -> Array<t>` | Copies `[first, stop)`; asserts valid bounds |
| `array_reverse<t>` | `(items: Ref<Array<t>>) -> U32` | Reverses in place |
| `array_index_u32` | `(items: Array<U32>, sought: U32) -> Option<U32>` | First matching index |
| `array_contains_u32` | `(items: Array<U32>, sought: U32) -> Bool` | Membership test |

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

| Function | Signature | Notes |
| --- | --- | --- |
| `bytes_equal` | `(left: String, right: String) -> Bool` | Null-safe (`null == null` is `true`) |
| `bytes_compare` | `(left: String, right: String) -> I32` | Asserts non-null; returns `-1`, `0`, or `1` |
| `bytes_starts_with` / `bytes_ends_with` | `(value: String, affix: String) -> Bool` | Returns `false` if either is `null` |
| `bytes_find` / `bytes_find_from` | `(value: String, needle: String[, first: U32]) -> Option<U32>` | Linear-time KMP substring search |
| `bytes_contains` | `(value: String, needle: String) -> Bool` | Substring test |
| `bytes_append_string` | `(output: Ref<Array<U8>>, value: String) -> U32` | Asserts `value != null`; copies bytes into `output` |
| `bytes_append` | `(output: Ref<Array<U8>>, value: Array<U8>) -> U32` | Appends an `Array<U8>` |
| `ascii_lower` / `ascii_upper` | `(byte: U8) -> U8` | ASCII letter case conversion |
| `bytes_append_ascii_lower` | `(output: Ref<Array<U8>>, value: String) -> U32` | Asserts non-null; appends lowercased bytes |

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

Portable typed binary buffer builder and reader backed by `Array<U8>` (`pub enum Endian { Little; Big }`):

- **Construction & layout:** `binbuf_new`, `binbuf_with_cap`, `binbuf_len`, `binbuf_reserve`, `binbuf_clear`, `binbuf_truncate`, `binbuf_write_zeros`, `binbuf_write_fill`, `binbuf_align`.
- **Typed writes & LEB128:** `binbuf_write_{u8,i8,bool}`, endian-specific `binbuf_write_{u16,i16,u32,i32,f32,u64,i64,f64,usize,isize}_{le,be}` (and `Endian`-parameterized overloads), `binbuf_write_{uleb32,uleb64,sleb64}`, fixed byte arrays (`binbuf_write_fixed16/32/64`), and bulk typed arrays (`binbuf_write_*_array_{le,be}`).
- **In-place patching & reads:** `binbuf_patch_*` helpers for backpatching lengths/offsets and bounds-checked `binbuf_read_*` decoders.

---

## 6. Collections (`stdlib/hash.dew`, `stdlib/deque.dew`, `stdlib/heap.dew`)

### Hash Maps & Sets (`stdlib/hash.dew`)

Swiss-SWAR 8-way parallel control-byte hash tables (87.5% load factor, in-place rehashing, packed 1B/byte string pool, register fast-path for <=16-byte string keys) backed by freestanding runtime kernels. String keys must be non-null (`assert(key != null)`) and are copied into the map's backing `Array<U64>` storage.

Types: `HashMap`, `HashSet`, `StringMap`, `StringSet` (all aliases for `Array<U64>`; borrow parameter alias `Table = Ref<Array<U64>>`).

| Family | Operations |
| --- | --- |
| **`U64` → `U64` Map** | `map_new()`, `map_put(&m, k, v) -> Bool` (`true` if newly inserted), `map_get(&m, k, fallback) -> U64`, `map_get_opt(&m, k) -> Option<U64>`, `map_get_or_insert(&m, k, def)`, `map_contains(&m, k) -> Bool`, `map_remove(&m, k) -> Bool`, `map_len(&m) -> U32`, `map_reserve`, `map_clear`, `map_keys`, `map_values` |
| **`U64` Set** | `set_new()`, `set_add(&s, k) -> Bool`, `set_contains(&s, k) -> Bool`, `set_remove(&s, k) -> Bool`, `set_len(&s) -> U32` |
| **`String` → `U64` Map** | `string_map_new()`, `string_map_put(&m, k, v)`, `string_map_get(&m, k, fallback)`, `string_map_contains(&m, k)`, `string_map_remove(&m, k)`, `string_map_len(&m)`, plus zero-copy `*_slice` variants for `Array<U8>` slices |
| **`String` Set** | `string_set_new()`, `string_set_add(&s, k)`, `string_set_contains(&s, k)`, `string_set_remove(&s, k)`, `string_set_len(&s)`, plus `*_slice` variants |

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
| `stdlib/arena.dew` | `SlotMap`, `SlotKey` | Generational sparse-to-dense arena with ABA protection, $O(1)$ insert/get/delete, contiguous dense iteration |
| `stdlib/lru.dew` | `LruCache` | Fixed-capacity $O(1)$ LRU cache (SWAR hash index + intrusive doubly-linked list), zero post-init allocations, `lru_peek`, hit/miss stats |
| `stdlib/disjoint_set.dew` | `DisjointSet` | Union-Find with iterative path-halving + union-by-size, `dsu_connected`, `dsu_component_size`, `dsu_components`, `dsu_add`, `dsu_reset` |
| `stdlib/fenwick.dew` | `FenwickTree` | Binary Indexed Tree (`I64`), $O(N)$ `fenwick_from_array`, $O(\log N)$ `fenwick_add`, `fenwick_prefix_sum`, `fenwick_range_sum`, binary-lifted `fenwick_lower_bound` |
| `stdlib/trie.dew` | `Interner`, `ByteTrie` | $O(1)$ packed UTF-8 string interner (`U32` symbol IDs) + compact 24B/node prefix trie with `trie_prefix_count` and `trie_longest_prefix` |
| `stdlib/fast_sort.dew` *(needs `types.dew`)* | uses `SearchResult` | Linear-time 8-bit LSD Radix Sort (`fast_sort_u32/i32/u64/i64`), $O(N)$ `fast_sort_u8` counting sort, branchless `binary_search_*`, $O(N)$ `nth_element_*`, `is_sorted_*`, `dedup_*` |
| `stdlib/bloom.dew` | `BloomFilter`, `MiniBloom` | 512-bit cache-line blocked Bloom filter (1 cache line/query + SIMD `bloom_union`) and 64-bit register `MiniBloom` |

> **Tight-loop tip:** In Dew, aggregate returns such as `Option<T>` allocate a caller-scoped scratch slot (256 slots per activation; non-escaping loop temporaries are reclaimed per iteration). Inside long loops within one function, prefer the zero-scratch scalar helpers (`map_get`, `btree_pop_min_key`, `bitset_next_set_or`, `slotmap_get_or`, `slotmap_delete`, `lru_get`, `binary_search_u64_pos`, `fenwick_lower_bound_raw`).

---

## 7. Codecs, URLs & JSON (`base64.dew`, `hex.dew`, `url.dew`, `json.dew`)

### Base64 & Hex (`stdlib/base64.dew`, `stdlib/hex.dew`)

All four return `Bool` and leave `output` intact on malformed input:
- `base64_encode(input: Ref<Array<U8>>, output: Ref<Array<U8>>) -> Bool` (standard padded alphabet)
- `base64_decode(input: Ref<Array<U8>>, output: Ref<Array<U8>>) -> Bool`
- `hex_encode(input: Ref<Array<U8>>, output: Ref<Array<U8>>) -> Bool` (lowercase hex)
- `hex_decode(input: Ref<Array<U8>>, output: Ref<Array<U8>>) -> Bool` (accepts upper or lower case)

### URL Parser (`stdlib/url.dew`, requires `bytes.dew`)

- `url_parse(input: String, output: Ref<Array<U32>>) -> Bool`
- `url_parse_bytes(input: Ref<Array<U8>>, output: Ref<Array<U32>>) -> Bool`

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

### JSON Tokenizer & Compactor (`stdlib/json.dew`)

Instead of building a heap-allocated DOM, `json.dew` parses UTF-8 JSON into a flat **token tape** of 3 `U32`s per token: `(kind, start_byte, end_byte_excl)`.

| Function | Signature | Return value |
| --- | --- | --- |
| `json_parse` | `(input: Ref<Array<U8>>, tokens: Ref<Array<U32>>) -> U32` | `0` = OK; `offset + 1` = syntax error; `4294967295u32` = input exceeds temp buffer limit |
| `json_print` | `(input: Ref<Array<U8>>, output: Ref<Array<U8>>) -> U32` | Validates & appends compact JSON; same return codes |
| `json_string_value` | `(input: Ref<Array<U8>>, first: U32, end: U32, output: Ref<Array<U8>>) -> Bool` | Unescapes a string token range into UTF-8 bytes |
| `json_quote` | `(input: Ref<Array<U8>>, output: Ref<Array<U8>>) -> Bool` | Appends a quoted JSON string literal from UTF-8 bytes |

Token `kind` codes: `1` = `{`, `2` = `}`, `3` = `[`, `4` = `]`, `5` = string *(range includes quotes)*, `6` = number, `7` = `true`, `8` = `false`, `9` = `null`.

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

---

## 8. Files & Time (`stdlib/files.dew`, `stdlib/time.dew`)

### Files (`stdlib/files.dew`, requires `bytes.dew`)

Works on native Linux, macOS, and Windows paths, as well as paths relative to WASI Preview 1's first preopened directory (`--dir=.`):

- `read_file(path: String, output: Ref<Array<U8>>, limit: U32) -> Bool` — appends up to `limit` bytes; returns `false` (rolling back `output`) on error or if file exceeds `limit`.
- `write_file(path: String, input: Ref<Array<U8>>) -> Bool` — creates or truncates and writes the entire array.
- `file_line(input: Ref<Array<U8>>, first: U32) -> U64` — scans the next line starting at `first`, handling both LF and CRLF. Returns `18446744073709551615u64` (`U64::MAX`) at EOF; otherwise `u32_low(res)` is the exclusive line end (excluding `\r\n`/`\n`) and `u32_high(res)` is the next cursor.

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

### Clocks & Durations (`stdlib/time.dew`)

Supported on native Linux, macOS, Windows, and WASI:
- `epoch_seconds() -> I64` — signed Unix seconds (`I64::MIN` on clock error).
- `monotonic_nanos() -> U64` — monotonic clock in nanoseconds (`U64::MAX` on error).
- `duration_between(start: U64, end: U64) -> U64` — elapsed nanoseconds (`U64::MAX` if reversed or invalid).
- `duration_add(left: U64, right: U64) -> U64` — adds durations (`U64::MAX` on overflow).
- `duration_seconds(nanos: U64) -> U64` and `duration_subsecond_nanos(nanos: U64) -> U32`.
- `time_iso_utc(seconds: I64, nanos: U32, output: Ref<Array<U8>>) -> Bool` — appends ISO-8601 UTC timestamp for years `0000`–`9999` (adds 9 fractional digits iff `nanos != 0`).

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

Returns the final HTTP status code (or `0` on transport/URL/framing/size failure, leaving `headers` and `output` untouched). Handles `Content-Length`, chunked transfer encoding, close-delimited bodies, and bodyless `HEAD`/`204`/`304` responses.

**Linking for WASI 0.2 sockets:**

```sh
./dew -Dtarget=wasm32-wasi app.dew stdlib/http.dew stdlib/bytes.dew > build/app.wasm
python3 scripts/link_wasm.py build/app.wasm build/app-sockets.wasm \
  --wasi-sockets-adapter path/to/wasi_snapshot_preview1.command.wasm
wasmtime run -S inherit-network=y -S allow-ip-name-lookup=y build/app-sockets.wasm
```

---

## 10. Zig-Style Streams, Sync FS, IPv4/IPv6 Sockets, and Host TLS

Pass `stdlib/types.dew`, `stdlib/bytes.dew`, and `stdlib/io.dew` alongside these modules. All four return typed `Result<T, IoError>` values and run on zero-libc Linux syscalls (with host OpenSSL TLS), native macOS (`libSystem`), native Windows (`kernel32.dll` + on-demand `ws2_32.dll`), and pure adapter-free WASI 0.2 (`--wasi2` / `-Dtarget=wasm32-wasip2`). Host TLS (`stdlib/tls.dew`) remains Linux-only; macOS and Windows return `tls_supported() == false`.

### Buffered Streams (`stdlib/io.dew`)

Concrete Zig-style buffered `Reader` and `Writer` backed by a single packed `Array<U64>` (1 byte/byte with inline buffer + closed-tag runtime dispatch, zero vtables):

- **Constructors:** `reader_from_bytes`, `reader_from_str`, `reader_from_writer`, `reader_empty`, `reader_stdin`, `reader_from_file_handle`, `reader_from_tcp_handle`, `reader_from_tls_handle`; matching `writer_to_bytes`, `writer_stdout`, `writer_stderr`, `writer_discard`, and handle writers.
- **Reading:** `reader_peek_byte`, `reader_take_byte`, `reader_toss`, `reader_discard`, `reader_peek_bytes`, `reader_read_some`, `reader_read_exact`, `reader_read_all`, SWAR-accelerated `reader_take_delimiter_exclusive` / `reader_take_delimiter_inclusive`, `reader_set_limit`, endian reads (`u16`/`u32`/`u64` LE/BE), and direct packed-buffer `reader_stream_to` / `reader_stream_all`.
- **Writing:** `writer_write_byte`, `writer_write_all`, `writer_write_str`, `writer_splat_byte`, `writer_write_dec_u64`/`i64`, `writer_write_hex_u64`, endian writes (`u16`/`u32`/`u64` LE/BE), and `writer_flush`.
- **Console shortcuts:** `write(text)`, `write_ln(text)`, `write_bytes(&buf)`, `write_ln_bytes(&buf)` (stdout + flush); `write_err(text)`, `write_err_ln(text)`, `write_err_bytes(&buf)`, `write_err_ln_bytes(&buf)` (stderr + flush); `read_in(&out, max_bytes)` (single line from stdin without over-reading past `\n`, trimming optional `\r`) and `read_in_all(&out, max_bytes)`.

### CLI Arguments, Flags, Environment, Paths & Processes (`args.dew`, `flags.dew`, `env.dew`, `path.dew`, `process.dew`)

- **Raw arguments (`stdlib/args.dew`, requires `bytes.dew`):** Works on native Linux, macOS, Windows, and WASI Preview 1 (`wasm32-wasi`): `args_count()`, `args_get(index, &out)`, `args_buf_eq_str(&buf, lit)`, `args_buf_starts_with(&buf, prefix)`, `args_buf_slice_append(&src, start, end, &dst)`.
- **Declarative flag parser (`stdlib/flags.dew`, requires `bytes.dew`, `args.dew`):** Single-slot `Flags` (`Array<U8>`) parser with O(1) scratch-slot parsing across arbitrary argument counts. Register options with `flags_new(program, desc)`, `flag_bool`, `flag_str`, `flag_u32`, `flag_i64`, and `flag_alias`; parse via `flags_parse`, `flags_parse_range`, or `flags_parse_packed`; inspect via `flag_has`, `flag_count`, `flag_get`, `flag_get_at`, `flag_get_u32`, `flag_get_i64`, `flag_pos_count`, `flag_pos_get`, `flags_error`, and `flags_format_usage`. Supports short flags (`-h`, `-vh`, `-o val`, `-o=val`, `-oval`), long flags (`--flag`, `--opt val`, `--opt=val`), `--` end-of-options, and `-` as a positional argument. Dogfooded by `dewdis` (`tooling/dis/main.dew`).
- **Environment & working directory (`stdlib/env.dew`, requires `bytes.dew`):** `env_get(name, &out)`, `env_get_bytes(&name, &out)`, `env_has(name)`, and `env_cwd(&out)`.
- **POSIX/portable path helpers (`stdlib/path.dew`, standalone):** Pure byte-level helpers working on native and Wasm: `path_is_abs`, `path_join`, `path_join_str`, `path_dirname`, `path_basename`, `path_has_suffix`, and `path_with_suffix`.
- **Child processes & PATH lookup (`stdlib/process.dew`, requires `bytes.dew`, `types.dew`, `io.dew`, `env.dew`, `path.dew`, `fs.dew`):** Native process spawning, capture, and execution (`ProcessResult`, `process_pid`, `process_exit`, `process_chmod`, `process_is_executable`, `process_same_file`, `argv_push_str`, `argv_push_bytes`, `process_find_in_path`, `process_find_str_in_path`, `process_exec`, `process_run`, `process_run_io`, `process_run_to_file`, `process_capture`, `process_mkdir_p`).

### Capability-Oriented Synchronous Filesystem (`stdlib/fs.dew`)

Types: `Dir`, `File`, `DirIter`, `FileStat`, `SeekFrom`, `FileKind`. Works on native Linux (zero-libc syscalls), native macOS (`libSystem`), native Windows (`kernel32.dll`), WASI Preview 1, and native WASI 0.2:

- **Directories:** `fs_cwd`, `fs_preopen`, `dir_open_dir`, `dir_open_file`, `dir_stat`, `dir_mkdir`, `dir_mkdir_all`, `dir_rmdir`, `dir_remove_file`, `dir_rename`, `dir_iter_open` / `dir_iter_next` / `dir_iter_close`.
- **Files & Streams:** `file_read`, `file_write`, `file_pread`, `file_pwrite`, `file_seek`, `file_tell`, `file_set_len`, `file_sync`, `file_sync_data`, `file_stat`, `file_close`, plus `file_reader(file)` and `file_writer(file)` stream adapters.

### Typed IPv4/IPv6 TCP & UDP Sockets (`stdlib/sockets.dew`)

Types: `IpAddr`, `SocketAddr`, `TcpStream`, `TcpListener`, `UdpSocket`, `Shutdown`. Runs on zero-libc Linux, native macOS (`libSystem`), native Windows (on-demand `ws2_32.dll`), and pure adapter-free WASI 0.2:

- **Addressing & DNS:** `ipv4(a, b, c, d)`, `ipv4_localhost()`, `ipv6_localhost()`, `socket_addr(ip, port)`, `net_resolve_first(host)`.
- **TCP:** `tcp_connect_addr`, `tcp_listen_addr` (`SO_REUSEADDR`), `tcp_accept_stream`, `tcp_shutdown`, `tcp_set_nodelay`, `tcp_set_timeout`, `tcp_stream_local_addr`, `tcp_stream_peer_addr`, `tcp_stream_close`, `tcp_listener_close`, plus `tcp_reader(stream)` and `tcp_writer(stream)`.
- **UDP:** `udp_bind`, `udp_connect`, `udp_send_to`, `udp_recv_from`, `udp_send`, `udp_recv`, `udp_local_addr`, `udp_set_timeout`, `udp_close`.

**Linking for pure adapter-free WASI 0.2:**

```sh
./dew -Dtarget=wasm32-wasi app.dew stdlib/sockets.dew stdlib/io.dew stdlib/bytes.dew stdlib/types.dew > build/app.wasm
python3 scripts/link_wasm.py --wasi2 build/app.wasm build/app-wasi2.wasm
wasmtime run -W multi-memory=y --dir=. -S inherit-network=y -S allow-ip-name-lookup=y build/app-wasi2.wasm
```

Or run tests directly with `./dew test -Dtarget=wasm32-wasip2 ...`.

### Host TLS 1.3 & Streaming HTTPS (`stdlib/tls.dew`)

Type: `TlsStream`. Provides host-backed TLS with strict peer certificate and hostname verification:

- **Connections:** `tls_supported()`, `tls_connect(host, port)`, `tls_connect_with_ca(host, port, &ca_pem, alpn)`, `tls_connect_custom(...)`, `tls_alpn(stream, &out)`, `tls_read`, `tls_write`, `tls_shutdown`, `tls_close`.
- **Streams:** `tls_reader(stream)` and `tls_writer(stream)`.
- **HTTPS:** `https_request(method, host, port, path, &headers, &request_body, &ca_pem, &body_out, max_body) -> Result<U32, IoError>`. `Ok(status)` is the server's HTTP status, including non-2xx responses. The helper appends up to `max_body` response bytes to `body_out`; a HEAD response appends none.
- **Platform support & zero-libc preservation on Linux:** Host OpenSSL TLS is currently Linux-only; macOS and Windows link `tls_unsupported.dew` (`tls_supported() == false`). On Linux, `scripts/link_native.py` automatically links the host OpenSSL provider (`--host-tls`) **only** when `ds_tls_*` symbols are referenced; binaries that do not use TLS stay 100% static and zero-libc.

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
| `stdlib/atomic.dew` | `ptr.dew` | Explicit-ordering `AtomicU32`, `AtomicU64`, `AtomicUSize`, and `AtomicBool` wrappers (`ORDER_RELAXED`, `ORDER_ACQUIRE`, `ORDER_RELEASE`, `ORDER_ACQREL`, `ORDER_SEQCST`) plus compiler and hardware fences |
| `stdlib/alloc_foundation.dew` | `ptr.dew`, `addr.dew` | Seven caller-backed, zero-heap allocators and intrusive structures: `BumpAllocator`, `ObjectPool<t>`, `FrameBitmapAllocator`, `IntrusiveList`, `IntrusiveAvlTree`, `RingBuffer<t>`, and 4 KiB page-sized `SlabAllocator<t>` |

Run `just check-native-memory` to verify the full native systems, opacity, allocator, and `-Dos=none -Dprofile=kernel` suite.

---

## 12. Randomness & Host Declarations (`random.dew`, `wasi.dew`, `facet.dew`, `option.dew`)

### Deterministic PRNG (`stdlib/random.dew`)

SplitMix64 generator using caller-owned `U64` state borrowed from a 1-element array:

- `random_seed(seed: U64) -> U64`
- `random_next_u64(state: Ref<U64>) -> U64`
- `random_next_u32(state: Ref<U64>) -> U32`
- `random_bounded(state: Ref<U64>, bound: U32) -> U32` — unbiased draw in `[0, bound)` (asserts `bound != 0`)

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
- `stdlib/option.dew` provides an optional explicit `enum Option<t> { None, Some(t) }` matching the compiler prelude.

**Next:** [Testing, Targets, Linking & Foreign Functions →](06-testing-targets-and-ffi.md)
