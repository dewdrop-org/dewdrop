#!/usr/bin/env node
/**
 * Generate structured standard library documentation from `stdlib/*.dew` and
 * `stdlib/manifest.json` into `website/src/data/stdlib-docs.generated.json`.
 *
 * Keeps all 74 individual stdlib module pages, function signatures, parameter
 * lists, types, constants, and descriptions in sync with the actual Dew source.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildFunctionExample } from './stdlib-examples.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

function findRepoRoot() {
  for (const start of [__dirname, process.cwd()]) {
    let dir = path.resolve(start);
    for (let hop = 0; hop < 8; hop++) {
      if (fs.existsSync(path.join(dir, 'stdlib', 'manifest.json'))) {
        return dir;
      }
      const parent = path.dirname(dir);
      if (parent === dir) break;
      dir = parent;
    }
  }
  return path.resolve(__dirname, '..', '..');
}

const repoRoot = findRepoRoot();
const websiteRoot = path.join(repoRoot, 'website');
const stdlibDir = path.join(repoRoot, 'stdlib');
const manifestPath = path.join(stdlibDir, 'manifest.json');
const outPath = path.join(websiteRoot, 'src', 'data', 'stdlib-docs.generated.json');

const INTERNAL_EXTERN_EXPORTS = new Set([
  'request',
  'json_scan',
  'json_compact',
  'reserve_bytes',
  'reserve_qwords_raw',
  'buffer_append_zeros',
  'buffer_append_zero_words',
  'buffer_append_zero_qwords_raw',
]);

function isInternalExtern(name) {
  return name.startsWith('rt_') || name.includes('_rt_') || INTERNAL_EXTERN_EXPORTS.has(name);
}

/**
 * Curated categories, summaries, and detailed overviews for all 74 stdlib modules.
 */
export const STDLIB_CATEGORY_ORDER = [
  'Core Types & Utilities',
  'Bytes, Strings & Text',
  'Collections & Data Structures',
  'I/O, Files & OS',
  'Networking & Web',
  'Data Formats & Parsing',
  'Crypto, Hashing & Compression',
  'Math, Numbers & Random',
  'Systems, Memory & Kernel',
  'C99 Standard Library (libc)',
  'Raw Wasm Host ABI',
];

const MODULE_META = {
  // Core Types & Utilities
  types: {
    category: 'Core Types & Utilities',
    summary: 'Core algebraic enums (`Ordering`, `Either`, `ControlFlow`, `Bound`, `SearchResult`, `CollectionError`, `IoError`, `Poll`, `Range`) and zero-overhead combinators.',
    details: 'Complements the compiler prelude’s `Option<T>` (see `stdlib/option.dew`) and `Result<T, E>` with shared ordering, range, error, and control-flow enums plus generic combinators and numeric clamps used across the entire standard library.',
  },
  option: {
    category: 'Core Types & Utilities',
    summary: 'Zero-overhead generic combinators and `Option::*` / dot-call methods for the compiler prelude’s `Option<T>`.',
    details: 'Standalone, auto-resolved combinators for `Option<t>`: portable predicates (`is_some`, `is_none`), extraction (`unwrap`, `unwrap_or`), conversions (`ok_or`, `transpose`), boolean construction/filtering (`from_bool`, `keep_if`), logical chaining (`and`, `or`, `xor`), `flatten`, and `zip`, plus native `#feature`-gated `fn_ptr` helpers (`map`, `map_or`, `map_or_else`, `filter`, `unwrap_or_else`, `ok_or_else`, `is_some_and`, `is_none_or`, `zip_with`, `inspect`). Prelude-only `Option::Some`/`Option::None` pulls zero stdlib modules.',
  },
  fmt: {
    category: 'Core Types & Utilities',
    summary: 'Human-readable formatting for byte sizes, durations, comma-grouped integers, padded hex, alignment, and `{}` templates.',
    details: 'Standalone zero-allocation formatting helpers (`Fmt::*` and `fmt_*`) for pretty-printing byte counts, durations, `I64_MIN`-safe thousands-grouped integers, zero-padded hex, left/right padding, and `{}` placeholder templates with `{{`/`}}` escapes.',
  },
  log: {
    category: 'Core Types & Utilities',
    summary: 'Zero-GC structured logger supporting text and JSON Lines formats, log levels, key-value fields, and timestamps.',
    details: 'Provides `Logger`, `LogLevel`, and `LogFormat` (`Text` / `JsonLines`) with environment-configured level filtering (`Logger::from_env`), structured key-value formatting (`format_kv_into` / `emit_kv`), and full JSON string escaping.',
  },
  platform: {
    category: 'Core Types & Utilities',
    summary: 'Compile-time target architecture, OS detection, path separators, executable suffixes, and line endings.',
    details: 'Zero-overhead compile-time platform introspection (`Platform::*` and `platform_*`) resolved via `#feature(...)` gates for `x86_64`, `aarch64`, `riscv64`, `wasm32` and Linux, macOS, Windows, WASI, Facet, JS, or bare-metal targets.',
  },

  // Bytes, Strings & Text
  bytes: {
    category: 'Bytes, Strings & Text',
    summary: 'Immutable `String`, zero-copy `StrView`, and packed `Array<U8>` byte utilities, ASCII helpers, search, split, trim, and `ByteSpan`.',
    details: 'Core byte and string manipulation backed by packed 1-byte `Array<U8>` buffers (64-byte aligned with zeroed slack) and freestanding SWAR/SIMD runtime kernels (`ds_bytes_*`). Includes `ByteSpan` (zero-overhead packed `(start, end)`), ASCII classification/case-folding, search, prefix/suffix stripping, splitting, and replacement.',
  },
  utf8: {
    category: 'Bytes, Strings & Text',
    summary: 'SWAR/SIMD-accelerated UTF-8 validation, codepoint decoding/encoding, `Utf8Iter` cursor, and UTF-8 ↔ UTF-16LE conversion.',
    details: 'Validates UTF-8 byte buffers via runtime SWAR/SIMD kernels (`ds_utf8_valid`), decodes and encodes Unicode scalar values, checks char boundaries, iterates codepoints zero-copy with `Utf8Iter`, and converts between UTF-8 and Windows/UEFI UTF-16LE (`w"..."`) buffers.',
  },
  buffers: {
    category: 'Bytes, Strings & Text',
    summary: 'Opaque growable `ByteBuffer` and UTF-8 `StringBuilder` newtypes with dot-call methods and `.as_bytes()` / `.as_view()` views.',
    details: 'Ergonomic byte and string assembly via opaque thin newtypes wrapping `Array<U8>`. Supports capacity reservation, byte/slice appends, ASCII prefix scanning, `.as_bytes()` / `.as_view()` zero-copy access, and UTF-8 validated finishing.',
  },
  binbuf: {
    category: 'Bytes, Strings & Text',
    summary: 'Opaque typed little/big-endian binary writer (`BinBuf`), backpatcher, cursor reader (`BinReader`), and LEB128 varints.',
    details: 'Portable binary serialization and deserialization via owned opaque thin newtypes `BinBuf` and `BinReader`. Supports aligned writes, LE/BE integer and IEEE-754 float codecs, in-place backpatching, ULEB128/SLEB128 varints, bulk numeric array encoding, and `.as_bytes()` access.',
  },
  strlist: {
    category: 'Bytes, Strings & Text',
    summary: 'Single-slot NUL-separated opaque `StringList` container with dot-call methods, search, and sorting.',
    details: 'Packs arbitrary numbers of strings into a single opaque `Array<U8>` scratch slot separated by NUL bytes, avoiding per-string array allocations while supporting indexed lookup, containment checks, and lexicographic sorting via `StringList` methods.',
  },
  regex: {
    category: 'Bytes, Strings & Text',
    summary: 'Linear-time Thompson NFA / PikeVM opaque `Regex` compiler, matcher, finder, and replacer (zero backtracking / ReDoS-safe).',
    details: 'Compiles regular expressions into an opaque `Regex` wrapping a bounded flat `Array<U32>` bytecode program (`Regex::new()`, `re.compile(...)`) and executes in guaranteed linear time with zero recursion. Supports literals, `.`, `^`/`$`, escapes, character classes, groups, alternation, greedy/lazy `*`/`+`/`?`, and bounded `{m,n}` quantifiers.',
  },
  diff: {
    category: 'Bytes, Strings & Text',
    summary: 'Two-row `O(min(N,M))`-space byte Levenshtein edit distance and Myers `O((N+M)D)` line diff with unified diff formatting.',
    details: 'Provides `Diff::levenshtein*` for byte/string edit distance, `Diff::lines` for Myers shortest edit scripts returning thin newtype `DiffOp` operations (`Equal`, `Insert`, `Delete`), and `Diff::format_unified` for standard unified diff output.',
  },
  glob: {
    category: 'Bytes, Strings & Text',
    summary: 'Iterative `O(P×T)` path-aware (`*`, `**`, `?`, `[a-z]`, `[!a-z]`) and raw wildcard pattern matching.',
    details: 'Stack-free, ReDoS-immune glob matcher (`Glob::*` and `glob_match*`) supporting single-segment `*`, recursive `**` directory globs, single-character `?`, character classes/ranges, negated classes, and backslash escapes.',
  },
  swar: {
    category: 'Bytes, Strings & Text',
    summary: 'Portable register-parallel `Swar32` (4×U8 / 2×U16) and `Swar64` (8×U8 / 4×U16 / 2×U32) SIMD-within-a-register lane primitives.',
    details: 'Pure-Dew bit-parallel operations (`splat`, `extract`, `replace`, lane `add`/`sub`/`eq`, `bitmask`, `find_zero`, `find_byte`, `popcnt`, `ctz`) over transparent `Swar32` (`U32`) and `Swar64` (`U64`) lane words across all native and WebAssembly targets.',
  },

  // Collections & Data Structures
  arrays: {
    category: 'Collections & Data Structures',
    summary: 'In-place `&Array<T>` helpers (extend, repeat, fill, copy, reverse, search, pop, swap_remove, reserve) for integer and `F32`/`F64` arrays.',
    details: 'Provides both `Array::*` type-namespaced methods and `array_*` free functions over borrowed growable arrays (`&Array<U8>`, `&Array<U32>`, `&Array<I32>`, `&Array<U64>`, `&Array<I64>`, `&Array<F32>`, `&Array<F64>`) without unnecessary copies.',
  },
  hash: {
    category: 'Collections & Data Structures',
    summary: 'Swiss-SWAR 8-way parallel open-addressed opaque `HashMap`, `HashSet`, `StringMap`, and `StringSet` newtypes.',
    details: 'Single-slot opaque `Array<U64>` hash tables backed by freestanding SWAR runtime kernels (87.5% max load factor, in-place rehashing, packed 1B/byte string pool, register fast path for ≤16-byte string keys) with static constructors (`HashMap::new()`) and dot-call methods.',
  },
  deque: {
    category: 'Collections & Data Structures',
    summary: 'Growable circular ring-buffer opaque `Deque` for `U64` values with `O(1)` front/back push/pop and rotation.',
    details: 'Stores an entire circular deque in one opaque `Array<U64>` scratch slot with in-place power-of-two growth, indexed access (`dq.get`/`dq.set`), `Option`-returning pop/peek operations, and left/right rotation.',
  },
  heap: {
    category: 'Collections & Data Structures',
    summary: 'Cache-friendly 4-ary opaque `BinaryHeap` (min-heap) and `MaxHeap` over `U64` with `O(N)` Floyd heapify.',
    details: 'Four-ary priority queues backed by freestanding runtime kernels supporting `O(N)` bottom-up construction (`BinaryHeap::from_array` / `MaxHeap::from_array`), `push_pop`, `replace`, and both fallback and `Option<U64>` pop/peek methods.',
  },
  btree: {
    category: 'Collections & Data Structures',
    summary: 'Flat-pool order-16 opaque `BTreeMap` and `BTreeSet` supporting ordered min/max, lower/upper bounds, and `Bound<U64>` range scans.',
    details: 'Iterative, recursion-free B-tree (15 keys per node) stored inside a single opaque `Array<U64>` slot with top-down splits, borrows/merges, node recycling, ordered iteration, and dot-call methods.',
  },
  bitset: {
    category: 'Collections & Data Structures',
    summary: '64-bit word-packed opaque `BitSet` with 128-bit SIMD bulk set algebra (`and`/`or`/`xor`/`and_not`), SWAR popcount, and sparse iteration.',
    details: 'Dense bit vector backed by runtime SIMD/SWAR kernels offering `O(1)` bit test/set/clear/toggle, bulk bitwise set operations, and `O(popcount)` set-bit iteration (`next_set`, `first_set`, `last_set`).',
  },
  arena: {
    category: 'Collections & Data Structures',
    summary: 'Generational dense opaque `SlotMap` returning ABA-safe opaque `SlotKey` handles with `O(1)` insert, lookup, and swap-remove.',
    details: 'Combines dense packed storage for fast linear iteration with generation-checked `pub opaque` `SlotKey` handles that detect stale references deterministically without a garbage collector.',
  },
  lru: {
    category: 'Collections & Data Structures',
    summary: 'Fixed-capacity `O(1)` opaque `LruCache` (SWAR hash index + intrusive doubly-linked list) with zero post-init allocations.',
    details: 'Predictable bounded-memory least-recently-used cache tracking `U64 -> U64` entries with `O(1)` `get`/`put`/`remove`, non-promoting `.peek()`, and built-in hit/miss statistics.',
  },
  disjoint_set: {
    category: 'Collections & Data Structures',
    summary: 'Opaque `DisjointSet` (Union-Find) with iterative path-halving, union-by-size, and live component count tracking.',
    details: 'Single-slot opaque `Array<U64>` Union-Find structure supporting near-`O(1)` amortized `find`, `union`, `connected`, dynamic `add`, component size queries, and `reset`.',
  },
  fenwick: {
    category: 'Collections & Data Structures',
    summary: 'Opaque `FenwickTree` (Binary Indexed Tree) for `I64` with `O(N)` construction, `O(log N)` prefix/range sums, and binary-lifted lower bound.',
    details: 'Compact prefix-sum structure supporting point updates (`add`, `set`), prefix and inclusive range queries, `O(N)` build from an array (`FenwickTree::from_array`), and `O(log N)` binary-lifted `lower_bound`.',
  },
  trie: {
    category: 'Collections & Data Structures',
    summary: '`O(1)` opaque UTF-8 string `Interner` (dense `U32` symbol IDs) and compact 24B/node opaque `ByteTrie` with prefix and longest-prefix search.',
    details: 'Provides two complementary opaque text structures: `Interner` for deduplicating strings into dense integer IDs, and `ByteTrie` for exact byte-key lookup, prefix counting, and longest-prefix matching.',
  },
  bloom: {
    category: 'Collections & Data Structures',
    summary: '512-bit cache-line blocked opaque `BloomFilter` (SIMD union) and zero-allocation 64-bit register `MiniBloom`.',
    details: 'Probabilistic set membership testing with single-cache-line query locality (`BloomFilter`, supporting bulk SIMD `.union()` and false-positive tuning) alongside a register-sized `pub opaque` `MiniBloom` filter.',
  },
  sort: {
    category: 'Collections & Data Structures',
    summary: 'Ascending in-place introsort (`sort_*`) for all ordered integer `Array<T>` element types.',
    details: 'General-purpose comparison introsort (`sort_u8`, `sort_i8`, `sort_u16`, `sort_i16`, `sort_u32`, `sort_i32`, `sort_u64`, `sort_i64`) guaranteeing `O(N log N)` worst-case runtime with zero auxiliary heap allocations. See `fast_sort` for linear-time radix sorts and float sorting.',
  },
  fast_sort: {
    category: 'Collections & Data Structures',
    summary: 'Linear-time 8-bit LSD radix/counting sorts, total-order IEEE-754 float sort/search, branchless binary search, quickselect, and `fn_ptr` comparator sorts.',
    details: 'High-throughput sorting and selection routines: skip-pass LSD radix sort (`fast_sort_u32/i32/u64/i64`), `O(N)` counting sort (`fast_sort_u8`), direct total-order `F64`/`F32` sorting and binary search, `O(N)` Quickselect (`nth_element_*`), `is_sorted`, `dedup`, and custom `fn_ptr` comparator sorting.',
  },

  // I/O, Files & OS
  io: {
    category: 'I/O, Files & OS',
    summary: 'Opaque Zig-style buffered `Reader` and `Writer` streams, endian integer codecs, SWAR delimiter scanning, and console I/O (`write`, `write_ln`, `read_in`).',
    details: 'Concrete zero-vtable opaque buffered streams packed 1 byte/byte inside `Array<U64>` slots with closed-tag runtime dispatch, streaming copies (`r.stream_to(&w)`/`r.stream_all(&w)`), SWAR-accelerated delimiter reads, plus portable stdout/stderr/stdin convenience helpers across Linux, macOS, Windows, and WASI.',
  },
  fs: {
    category: 'I/O, Files & OS',
    summary: 'Capability-oriented synchronous filesystem (`Dir`, `File`, `DirIter`, `OpenFlags`, `FileStat`) plus CWD shortcuts and atomic writes.',
    details: 'Cross-platform filesystem access backed by zero-libc Linux syscalls, macOS/Windows native APIs, WASI Preview 1, and native WASI 0.2. Provides opaque `Dir`/`File`/`DirIter` handles, composable `OpenFlags`, recursive `walk`/`remove_all`, atomic file replacement, temp files/dirs, and `Reader`/`Writer` stream adapters.',
  },
  files: {
    category: 'I/O, Files & OS',
    summary: 'Simple whole-file read/write helpers (`read_file`, `write_file`) and zero-copy LF/CRLF `LineScanner`.',
    details: 'Lightweight convenience layer over filesystem I/O for reading up to a byte limit with rollback on failure, writing whole byte buffers, and scanning LF/CRLF lines zero-copy via `file_line` or `LineScanner`.',
  },
  path: {
    category: 'I/O, Files & OS',
    summary: 'Pure byte-level portable filesystem path manipulation (`Path::*`, opaque `PathBuf`, join, dirname, basename, extension, normalize).',
    details: 'Standalone path utilities supporting POSIX `/` separators on Unix/Wasm and Windows `\\` + drive prefixes on Windows. Provides owned opaque `PathBuf` builder methods (`.push`, `.pop`, `.set_ext`, `.as_bytes`, `.as_view`) alongside `Path::*` utilities over `StrView` and `&Array<U8>`.',
  },
  args: {
    category: 'I/O, Files & OS',
    summary: 'Cross-target command-line argument access (`Args::count`, `Args::get`, `args_count`, `args_get`).',
    details: 'Reads process command-line arguments portably on native Linux, macOS, Windows, and WASI Preview 1/2 without libc.',
  },
  flags: {
    category: 'I/O, Files & OS',
    summary: 'Single-slot declarative opaque CLI flag parser (`Flags`) supporting bool/string/U32/I64 options, aliases, positionals, and usage formatting.',
    details: 'Declarative argument parser stored inside a single opaque `Array<U8>` slot. Supports short (`-v`) and long (`--output=path`) flags, aliases, typed integer parsing, positional collection, error reporting, and automatic usage text generation via `Flags` methods.',
  },
  env: {
    category: 'I/O, Files & OS',
    summary: 'Environment variable lookup and standard process paths (`cwd`, `exe`, `home_dir`, `temp_dir`).',
    details: 'Cross-platform access to environment variables (`Env::get`, `Env::has`), current working directory, running executable path, home directory, and OS temporary directory.',
  },
  process: {
    category: 'I/O, Files & OS',
    summary: 'Native child process spawning, stdout/stderr capture, `exec`, `PATH` lookup, `Command` builder, and `ProcFlags`.',
    details: 'Spawns and controls child processes across Linux, macOS, and Windows with fluent zero-copy `Command` builder methods (`.arg`, `.cwd`, `.flags`, `.quiet`, `.run`, `.capture`), `ProcessResult` status helpers, `PATH` executable discovery, `chmod`, and `mkdir_p`.',
  },
  time: {
    category: 'I/O, Files & OS',
    summary: 'Unix & monotonic clocks, thin newtypes `Duration` and `Instant`, `DateTimeUtc`, and ISO-8601 / RFC 3339 formatting & parsing.',
    details: 'Exposes wall-clock Unix seconds and monotonic nanosecond timestamps across native targets and WASI, zero-overhead `Duration`/`Instant` arithmetic, civil UTC calendar conversions (`time_from_epoch`/`time_to_epoch`), and RFC 3339 parsing with `Z` and `±HH:MM` offsets.',
  },

  // Networking & Web
  sockets: {
    category: 'Networking & Web',
    summary: 'Typed IPv4/IPv6 TCP & UDP sockets (`IpAddr`, `SocketAddr`, `TcpStream`, `TcpListener`, `UdpSocket`), DNS resolution, and stream adapters.',
    details: 'Full IPv4/IPv6 networking over zero-libc Linux syscalls, macOS/Windows native sockets (Winsock2 on Windows), and pure adapter-free WASI 0.2. Includes address parsing/formatting, DNS resolution, TCP listeners/streams, UDP datagrams, and `Reader`/`Writer` adapters.',
  },
  net: {
    category: 'Networking & Web',
    summary: 'Blocking IPv4 TCP helpers (`tcp_resolve`, `tcp_connect`, `tcp_listen`, `tcp_accept`, `tcp_read`, `tcp_write`, `tcp_close`).',
    details: 'Compact IPv4 TCP client/server API backed by checked integer handles (`0` indicates failure), supporting Linux syscalls (with `/etc/hosts` + UDP DNS from `/etc/resolv.conf`) and WASI 0.2 sockets.',
  },
  tls: {
    category: 'Networking & Web',
    summary: 'Host-backed TLS 1.3 (`TlsStream`) with strict certificate/hostname verification, ALPN, stream adapters, and streaming HTTPS client.',
    details: 'Provides verified TLS connections (`tls_connect`, `tls_connect_with_ca`), ALPN negotiation, `Reader`/`Writer` stream adapters, and structured `https_send` / `https_send_follow` / `https_request` helpers. On Linux, `dewlink` links host OpenSSL on demand only when `ds_tls_*` symbols are referenced.',
  },
  http: {
    category: 'Networking & Web',
    summary: 'Cleartext HTTP/1.1 client with redirect following plus pure-Dew HTTP/1.1 wire parsers, writers, chunked codecs, and `HeaderIter`.',
    details: 'Implements blocking HTTP/1.1 requests (`http_request`, `http_request_follow`) handling `Content-Length`, chunked transfer encoding, close-delimited bodies, and redirects, plus standalone request/response head parsing, header lookup/iteration (`HeaderIter`), and relative location resolution.',
  },
  url: {
    category: 'Networking & Web',
    summary: 'Zero-copy RFC 3986 URL parser (`ParsedUrl`), IPv6 authority support, percent-encoding/decoding, and query parameter helpers.',
    details: 'Parses absolute ASCII URLs (including bracketed IPv6 hosts and optional ports) into zero-copy span offsets over the source buffer (`ParsedUrl` and 13-word `url_parse*`), with RFC 3986 percent-encoding/decoding and query-string extraction.',
  },

  // Data Formats & Parsing
  json: {
    category: 'Data Formats & Parsing',
    summary: 'Zero-DOM tape JSON parser (`JsonDoc`/`JsonVal`), structured `JsonError`, streaming `JsonState` writer, validator, and pretty-printer.',
    details: 'Parses UTF-8 JSON directly into a flat 3-word-per-token tape without heap DOM nodes. Offers zero-copy `JsonDoc`/`JsonVal` navigation, typed accessors (`as_bool`/`as_u64`/`as_i64`/`as_f64`), streaming `JsonState` writer with 0-ULP Ryu float formatting, compact/pretty printing, and string quoting.',
  },
  yaml: {
    category: 'Data Formats & Parsing',
    summary: 'Standalone YAML 1.2 Core Schema zero-DOM opaque flat node-table parser, navigator, and emitter (`YamlDoc`).',
    details: 'Parses YAML 1.2 documents into an opaque flat node table (`YamlDoc::new()` + `doc.parse(&src)`) without allocating a pointer tree. Supports mappings, sequences, scalars, typed value extraction (`as_bool`/`as_i64`/`as_f64`/`as_str`), path navigation, and YAML serialization.',
  },
  toml: {
    category: 'Data Formats & Parsing',
    summary: 'Standalone TOML 1.0 zero-DOM opaque flat node-table parser, dotted-path navigator, and writer (`TomlDoc`).',
    details: 'Parses TOML 1.0 configuration files into an opaque flat node table (`TomlDoc::new()` + `doc.parse(&src)`) with table/array/dotted-path lookup (`table_get`, `path_get`), typed scalar accessors, and TOML output generation.',
  },
  csv: {
    category: 'Data Formats & Parsing',
    summary: 'RFC 4180 zero-DOM tape row parser, field unescaper, auto-quoting writer, and opaque `CsvReader` / `CsvWriter`.',
    details: 'Streams RFC 4180 CSV rows without per-cell allocations using opaque `CsvReader` cursors (`CsvReader::new`/`default`, `.next_row`, `.decode_field`) and `CsvWriter` auto-quoting serialization.',
  },
  semver: {
    category: 'Data Formats & Parsing',
    summary: 'SemVer 2.0.0 parser, precedence comparator, formatter, and range matcher (`^`, `~`, `=`, `>`, `>=`, `<`, `<=`, `*`, `,`, `||`).',
    details: 'Standalone Semantic Versioning 2.0.0 implementation over `SemVer` value records supporting prerelease and build metadata, precedence comparison, formatting, and full npm/Cargo-style version range matching.',
  },
  uuid: {
    category: 'Data Formats & Parsing',
    summary: 'RFC 9562 16-byte `Uuid` value type with canonical parser, hyphenated/compact formatters, and UUID v4/v7 constructors.',
    details: 'Represents 128-bit UUIDs as compact value structs with case-insensitive parsing, lowercase formatting, version/variant inspection, and RFC 9562 v4 random and v7 Unix-timestamp constructors.',
  },
  base64: {
    category: 'Data Formats & Parsing',
    summary: 'Runtime-accelerated standard padded Base64 plus pure-Dew unpadded and URL-safe (`base64url`) encoders and decoders.',
    details: 'Appends Base64-encoded or decoded bytes to caller-owned `Array<U8>` buffers (`Base64::*` and `base64_*`), leaving the output untouched and returning `false` on malformed input.',
  },
  hex: {
    category: 'Data Formats & Parsing',
    summary: 'Lowercase hexadecimal encoder and case-insensitive decoder (`Hex::*`, `hex_encode*`, `hex_decode*`).',
    details: 'Encodes bytes to lowercase ASCII hex and decodes upper/lower/mixed-case hex into caller-owned `Array<U8>` buffers with rollback on invalid input.',
  },

  // Crypto, Hashing & Compression
  crypto: {
    category: 'Crypto, Hashing & Compression',
    summary: 'Pure-Dew zero-libc SHA-256/512/1, streaming `Sha256State`, HMAC, AVX2 SIMD BLAKE3, HKDF, PBKDF2, CRC32, FNV-1a, and constant-time compare.',
    details: 'Zero-libc cryptographic digests, MACs, KDFs, and non-cryptographic checksums (`Crypto::*`, `Crc32`, `Fnv1a64`, `Sha256State`). Includes 8-way/4-way AVX2 SIMD BLAKE3 acceleration on x86-64 and constant-time byte equality (`ct_bytes_equal`).',
  },
  compress: {
    category: 'Crypto, Hashing & Compression',
    summary: 'Pure-Dew zero-libc RFC 1951 DEFLATE, RFC 1950 zlib, RFC 1952 gzip compression/decompression, and `Adler32` checksum.',
    details: 'Standalone table-driven compression and decompression supporting stored, fixed Huffman, and dynamic Huffman DEFLATE streams, LZ77 compression, zlib and gzip framing (`Deflate::*`, `Zlib::*`, `Gzip::*`), and thin newtype `Adler32`.',
  },

  // Math, Numbers & Random
  math: {
    category: 'Math, Numbers & Random',
    summary: 'Pure-Dew zero-libc ULP-gated IEEE-754 `F64`/`F32` math (`sqrt`, `exp`, `ln`, `pow`, trig, `erf`, rounding) and portable integer bitops.',
    details: 'Table-driven IEEE-754 transcendentals with exact Payne-Hanek large-angle trig reduction, hyperbolic and error functions, classification/rounding helpers, math constants (`MATH_PI`, `MATH_E`, ...), and portable `rotl`/`rotr`/`popcnt`/`ctz`/`clz`/`bswap` integer bit operations.',
  },
  numbers: {
    category: 'Math, Numbers & Random',
    summary: '0-ULP Eisel-Lemire + BigInt float parsers, Ryu shortest-round-trip float formatters, LUT integer formatters, and checked/saturating arithmetic.',
    details: 'Exact whole-string and slice parsers for all signed/unsigned integers and `F32`/`F64`, zero-temp-alloc decimal/hex/binary/radix formatters, Ryu float formatting, checked/saturating arithmetic, and `u64_mul_hi`.',
  },
  stats: {
    category: 'Math, Numbers & Random',
    summary: 'Numerically stable descriptive statistics and non-mutating quantiles on `Array<F64>` (Welford variance/stddev, median, percentiles, IQR, MAD, correlation).',
    details: 'Computes sums (compensated summation), mean, min/max, population/sample variance and standard deviation (one-pass Welford), median, arbitrary percentiles, interquartile range, MAD, dot product, covariance, and Pearson correlation without mutating input arrays.',
  },
  random: {
    category: 'Math, Numbers & Random',
    summary: 'Deterministic opaque SplitMix64 PRNG (`SplitMix64`) with bounded ints, floats, bytes, and Fisher-Yates shuffle.',
    details: 'Fast, deterministic 64-bit pseudorandom generator (`SplitMix64::new(seed)`) with dot-call methods for `U64`/`U32`/bounded integers, booleans, `[0, 1)` `F64` values, byte filling, and in-place array shuffling.',
  },

  // Systems, Memory & Kernel
  ptr: {
    category: 'Systems, Memory & Kernel',
    summary: 'Transparent opaque native pointers (`Ptr<T>`, `MutPtr<T>`, `#non_zero NonNull<T>`) with typed arithmetic, alignment checks, volatile/unaligned I/O, and bulk ops.',
    details: 'Zero-overhead native pointer abstractions for freestanding and `--profile=kernel` code. External modules cannot forge raw pointers without going through explicit constructors and `unsafe` blocks; `Option<NonNull<T>>` uses zero-niche representation. Explicit opt-in only.',
  },
  slice: {
    category: 'Systems, Memory & Kernel',
    summary: 'Two-word `#repr(C)` non-owning native slices (`Slice<T>`, `MutSlice<T>`) with checked and `unsafe` unchecked indexing plus bulk fill/copy.',
    details: 'Pointer-plus-length non-owning views for freestanding and kernel programs built on `stdlib/ptr.dew`. Provides bounds-checked element access, sub-slicing, and bulk copy/fill helpers. Explicit opt-in only.',
  },
  addr: {
    category: 'Systems, Memory & Kernel',
    summary: 'Nine distinct opaque zero-overhead address-domain types (`PhysAddr`, `VirtAddr`, `PageAddr`, `FrameId`, `DmaAddr`, `UserPtr`, `MmioPtr`, `PerCpuPtr`, `Handle`).',
    details: 'Prevents accidental mixing of physical, virtual, page, DMA, userspace, MMIO, and per-CPU addresses at compile time with zero runtime overhead. Includes page-alignment constants and typed arithmetic/MMIO read-write helpers. Explicit opt-in only.',
  },
  atomic: {
    category: 'Systems, Memory & Kernel',
    summary: 'Explicit-ordering atomics (`AtomicU32`, `AtomicU64`, `AtomicUSize`, `AtomicBool`), memory fences, `SpinLock`, `RwSpinLock`, `Once`, `WaitGroup`, and lock-free `SpscRing`.',
    details: 'Hardware atomic operations with Relaxed/Acquire/Release/AcqRel/SeqCst ordering constants, compiler and hardware memory fences, spin-based synchronization primitives, and a single-producer single-consumer lock-free ring buffer. Explicit opt-in only.',
  },
  alloc_foundation: {
    category: 'Systems, Memory & Kernel',
    summary: 'Seven caller-backed zero-heap freestanding allocators and intrusive kernel structures (`BumpAllocator`, `ObjectPool`, `FrameBitmapAllocator`, `IntrusiveList`, `IntrusiveAvlTree`, `RingBuffer`, `SlabAllocator`).',
    details: 'Kernel- and freestanding-ready memory management primitives operating purely on caller-supplied backing memory with zero hidden heap allocations, including 4 KiB page-sized slab allocation with empty-page reclamation and invariant-checked intrusive AVL trees. Explicit opt-in only.',
  },

  // C99 Standard Library (libc) — pure-Dew ABI backends for `dew cc`
  libc_ctype: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew `<ctype.h>` ASCII character classification and case conversion backing `dew cc`.',
    details: 'Provides C99 character classification (`isalpha`, `isdigit`, `isalnum`, `isspace`, `isupper`, `islower`, `isxdigit`, `ispunct`, `isprint`, `iscntrl`, `isgraph`) and `tolower`/`toupper`. Marked `auto: false` for Dew; auto-resolved on demand by `dew cc` unless `-ffreestanding` is set.',
  },
  libc_errno: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew `<errno.h>` error storage and POSIX/C99 error code definitions backing `dew cc`.',
    details: 'Exposes C99 `errno` location accessors and standard error constants shared across all pure-Dew `libc_*` modules. Auto-resolved on demand by `dew cc`.',
  },
  libc_malloc: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew C99 heap allocator (`malloc`, `calloc`, `realloc`, `free`) backing `dew cc`.',
    details: 'Zero-libc freestanding allocator implementing C99 dynamic memory allocation on top of Dewdrop’s OS virtual memory primitives. Auto-resolved on demand by `dew cc`.',
  },
  libc_math: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew `<math.h>` C99 transcendental and IEEE-754 routines backed by `stdlib/math.dew`.',
    details: 'Exposes C99 `<math.h>` double and float entry points (`sin`, `cos`, `tan`, `exp`, `log`, `pow`, `sqrt`, `atan2`, `hypot`, `fabs`, `floor`, `ceil`, etc.) wired to Dewdrop’s pure-Dew IEEE-754 math implementation. Auto-resolved on demand by `dew cc`.',
  },
  libc_posix: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew POSIX file descriptor and syscall wrappers (`open`, `close`, `read`, `write`, `lseek`, `stat`) backing `dew cc`.',
    details: 'Implements low-level `<unistd.h>`, `<fcntl.h>`, and `<sys/stat.h>` file descriptor operations without host libc. Auto-resolved on demand by `dew cc`.',
  },
  libc_printf: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew `<stdio.h>` formatted output family (`printf`, `fprintf`, `sprintf`, `snprintf`, `v*printf`) backing `dew cc`.',
    details: 'Implements C99 `printf` format-string parsing and conversion specifiers (`%d`, `%u`, `%x`, `%f`, `%e`, `%g`, `%s`, `%c`, `%p`, width/precision/length modifiers) in pure Dew. Auto-resolved on demand by `dew cc`.',
  },
  libc_scanf: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew `<stdio.h>` formatted input family (`scanf`, `fscanf`, `sscanf`, `v*scanf`) backing `dew cc`.',
    details: 'Implements C99 `scanf` conversion specifiers, width limits, scansets, and assignment suppression in pure Dew. Auto-resolved on demand by `dew cc`.',
  },
  libc_stdio: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew `<stdio.h>` buffered `FILE *` streams (`fopen`, `fclose`, `fread`, `fwrite`, `fgets`, `fputs`, `fseek`, `fflush`) backing `dew cc`.',
    details: 'Implements buffered C99 file streams with bulk-copy `fread`/`fwrite` fast paths and standard `stdin`/`stdout`/`stderr` handles over `libc_posix`. Auto-resolved on demand by `dew cc`.',
  },
  libc_stdlib: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew `<stdlib.h>` numeric parsing, `qsort`, `bsearch`, PRNG, environment, and process exit routines backing `dew cc`.',
    details: 'Implements `atoi`/`atol`/`strtol`/`strtoul`/`strtod`, `qsort`, `bsearch`, `abs`/`labs`/`div`, `rand`/`srand`, `getenv`, `exit`, and `abort`. Auto-resolved on demand by `dew cc`.',
  },
  libc_string: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew `<string.h>` and `<strings.h>` memory and C-string routines (`memcpy`, `memmove`, `memset`, `strlen`, `strcmp`, `strstr`) backing `dew cc`.',
    details: 'Implements C99 memory and NUL-terminated string copy, compare, search, tokenize, and duplication routines (`strdup`, `strtok`, `strspn`, `strerror`) in pure Dew. Auto-resolved on demand by `dew cc`.',
  },
  libc_time: {
    category: 'C99 Standard Library (libc)',
    summary: 'Pure-Dew `<time.h>` clock and calendar routines (`time`, `clock`, `gmtime`, `localtime`, `mktime`, `strftime`) backed by `stdlib/time.dew`.',
    details: 'Implements C99 wall-clock, monotonic clock, broken-down `struct tm` conversions, and `strftime` formatting on top of `stdlib/time.dew`. Auto-resolved on demand by `dew cc`.',
  },

  // Raw Wasm Host ABI
  wasi: {
    category: 'Raw Wasm Host ABI',
    summary: 'Reusable raw `extern "std:wasi"` WASI Preview 1 host import signatures (linear-memory offsets in memory zero).',
    details: 'Low-level WASI Preview 1 import declarations covering args/environ, clocks, `poll_oneoff`, `proc_exit`, `random_get`, `fd_*` descriptors, `path_*` filesystem operations, and host `sock_*` calls. Explicit opt-in only—do not combine with `facet.dew` or `args.dew`.',
  },
  facet: {
    category: 'Raw Wasm Host ABI',
    summary: 'Reusable raw `extern "std:facet"` Facet 0.1 Wasm host import signatures with explicit linear-memory index parameters.',
    details: 'Low-level Facet 0.1 host import declarations for `--target=wasm32-unknown --os=facet` builds where linear-memory calls pass an explicit memory index. Explicit opt-in only—do not combine with `wasi.dew` or `args.dew`.',
  },
};

/**
 * Strip surrounding whitespace & collapse internal spaces in a type/signature string.
 */
function cleanInline(str) {
  return str.replace(/\s+/g, ' ').replace(/\s*,\s*/g, ', ').replace(/\(\s+/g, '(').replace(/\s+\)/g, ')').trim();
}

/**
 * Split a comma-separated parameter list respecting nested <...>, (...), [...].
 */
function splitTopLevelCommas(text) {
  const parts = [];
  let cur = '';
  let angle = 0;
  let paren = 0;
  let bracket = 0;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (ch === '<') angle++;
    else if (ch === '>' && angle > 0) angle--;
    else if (ch === '(') paren++;
    else if (ch === ')' && paren > 0) paren--;
    else if (ch === '[') bracket++;
    else if (ch === ']' && bracket > 0) bracket--;
    if (ch === ',' && angle === 0 && paren === 0 && bracket === 0) {
      if (cur.trim()) parts.push(cur.trim());
      cur = '';
    } else {
      cur += ch;
    }
  }
  if (cur.trim()) parts.push(cur.trim());
  return parts;
}

/**
 * Parse Dew parameter string like "a: &Array<U8>, start: U32, cmp: fn(U32, U32) -> I32"
 */
function parseParams(paramStr) {
  const trimmed = paramStr.trim();
  if (!trimmed) return [];
  return splitTopLevelCommas(trimmed).map((item) => {
    const colonIdx = item.indexOf(':');
    if (colonIdx === -1) {
      return { name: cleanInline(item), type: 'Unknown' };
    }
    const name = cleanInline(item.slice(0, colonIdx)).replace(/^(mut|var)\s+/, '');
    const type = cleanInline(item.slice(colonIdx + 1));
    return { name, type };
  });
}

/**
 * Extract top-level declarations from a stdlib `.dew` file with accurate brace
 * tracking, doc comment capture, section banner tracking, and `#feature` tracking.
 */
function parseDewFile(filePath) {
  const src = fs.readFileSync(filePath, 'utf-8');
  const lines = src.split('\n');

  // Collect leading file header comment lines
  const headerLines = [];
  for (const line of lines) {
    const t = line.trim();
    if (t.startsWith('//')) {
      headerLines.push(t.replace(/^\/\/\/?\s?/, ''));
    } else if (t === '') {
      if (headerLines.length > 0) break;
    } else {
      break;
    }
  }

  // Helper to get line number from character index
  const lineStarts = [0];
  for (let i = 0; i < src.length; i++) {
    if (src[i] === '\n') lineStarts.push(i + 1);
  }
  function lineAt(offset) {
    let lo = 0;
    let hi = lineStarts.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (lineStarts[mid] <= offset) lo = mid;
      else hi = mid - 1;
    }
    return lo + 1;
  }

  // Scan character-by-character building top-level items (depth 0, or depth 1 inside extern "..." { ... })
  const n = src.length;
  let i = 0;
  let depth = 0;
  let inExtern = false;
  let externAbi = null;
  let externDepth = -1;

  let currentSection = null;
  let pendingComments = [];
  let pendingDecorators = [];

  const functions = [];
  const types = [];
  const constants = [];

  function skipWsAndComments() {
    while (i < n) {
      const ch = src[i];
      if (ch === ' ' || ch === '\t' || ch === '\r') {
        i++;
        continue;
      }
      if (ch === '\n') {
        i++;
        // Check if next line is also blank
        let j = i;
        while (j < n && (src[j] === ' ' || src[j] === '\t' || src[j] === '\r')) j++;
        if (j < n && src[j] === '\n') {
          pendingComments = [];
        }
        continue;
      }
      if (ch === '/' && src[i + 1] === '/') {
        const start = i;
        while (i < n && src[i] !== '\n') i++;
        const commentText = src.slice(start, i).replace(/^\/\/\/?\s?/, '').trim();
        if (depth === 0 || (inExtern && depth === externDepth)) {
          if (/^[=\-*~]{4,}$/.test(commentText)) {
            // Section banner divider; peek next line for banner title
            let j = i;
            if (j < n && src[j] === '\n') j++;
            while (j < n && (src[j] === ' ' || src[j] === '\t')) j++;
            if (src.slice(j, j + 2) === '//') {
              let k = j;
              while (k < n && src[k] !== '\n') k++;
              const title = src.slice(j, k).replace(/^\/\/\/?\s?/, '').trim();
              if (title && !/^[=\-*~]{4,}$/.test(title)) {
                currentSection = title;
                pendingComments = [];
              }
            }
          } else if (commentText) {
            if (inExtern && depth === externDepth) {
              // Inside extern blocks (like wasi.dew), short comments label groups
              currentSection = commentText;
              pendingComments = [];
            } else {
              pendingComments.push(commentText);
            }
          }
        }
        continue;
      }
      if (ch === '/' && src[i + 1] === '*') {
        i += 2;
        while (i + 1 < n && !(src[i] === '*' && src[i + 1] === '/')) i++;
        i = Math.min(n, i + 2);
        continue;
      }
      break;
    }
  }

  function skipStringOrChar() {
    const ch = src[i];
    if ((ch === 'b' || ch === 'w') && (src[i + 1] === '"' || (ch === 'b' && src[i + 1] === "'"))) {
      const q = src[i + 1];
      i += 2;
      while (i < n && src[i] !== q) {
        if (src[i] === '\\' && i + 1 < n) i += 2;
        else i++;
      }
      if (i < n) i++;
      return;
    }
    if (ch === '"' || ch === "'") {
      const q = ch;
      i++;
      while (i < n && src[i] !== q) {
        if (src[i] === '\\' && i + 1 < n) i += 2;
        else i++;
      }
      if (i < n) i++;
    }
  }

  function readBalanced(openCh, closeCh) {
    const start = i;
    if (src[i] !== openCh) return '';
    let d = 0;
    while (i < n) {
      const ch = src[i];
      if (ch === '/' && src[i + 1] === '/') {
        while (i < n && src[i] !== '\n') i++;
        continue;
      }
      if (ch === '/' && src[i + 1] === '*') {
        i += 2;
        while (i + 1 < n && !(src[i] === '*' && src[i + 1] === '/')) i++;
        i = Math.min(n, i + 2);
        continue;
      }
      if (ch === '"' || ch === "'" || ((ch === 'b' || ch === 'w') && src[i + 1] === '"') || (ch === 'b' && src[i + 1] === "'")) {
        skipStringOrChar();
        continue;
      }
      if (ch === openCh) d++;
      else if (ch === closeCh) {
        d--;
        if (d === 0) {
          i++;
          return src.slice(start, i);
        }
      }
      i++;
    }
    return src.slice(start, i);
  }

  function readIdent() {
    const start = i;
    while (i < n && /[A-Za-z0-9_]/.test(src[i])) i++;
    return src.slice(start, i);
  }

  function peekWord() {
    const m = /^[A-Za-z_][A-Za-z0-9_]*/.exec(src.slice(i));
    return m ? m[0] : '';
  }

  function consumeFeatureGate(decorators) {
    for (const dec of decorators) {
      const m = /^#feature\((.*)\)$/.exec(dec);
      if (m) return m[1].trim();
    }
    return null;
  }

  function consumeDocComment() {
    // Ignore file header comments at top of file (line <= headerLines.length + 2)
    const raw = pendingComments.join(' ').trim();
    pendingComments = [];
    if (!raw) return '';
    // Avoid using a section banner as a function's doc comment if identical
    if (currentSection && raw === currentSection) return '';
    return raw;
  }

  while (i < n) {
    skipWsAndComments();
    if (i >= n) break;

    const ch = src[i];

    // Closing brace
    if (ch === '}') {
      if (inExtern && depth === externDepth) {
        inExtern = false;
        externAbi = null;
        externDepth = -1;
        currentSection = null;
      }
      depth = Math.max(0, depth - 1);
      pendingComments = [];
      pendingDecorators = [];
      i++;
      continue;
    }

    // Opening brace at unexpected position
    if (ch === '{') {
      depth++;
      i++;
      continue;
    }

    // Semicolon
    if (ch === ';') {
      i++;
      continue;
    }

    // Decorators (#feature(...), #repr(C), #non_zero, #align(64))
    if (ch === '#' && (depth === 0 || (inExtern && depth === externDepth))) {
      const decStart = i;
      i++;
      readIdent();
      if (src[i] === '(') {
        readBalanced('(', ')');
      }
      pendingDecorators.push(src.slice(decStart, i).trim());
      continue;
    }

    const atTop = depth === 0;
    const atExternTop = inExtern && depth === externDepth;

    if (!atTop && !atExternTop) {
      if (ch === '"' || ch === "'" || ((ch === 'b' || ch === 'w') && src[i + 1] === '"') || (ch === 'b' && src[i + 1] === "'")) {
        skipStringOrChar();
      } else {
        i++;
      }
      continue;
    }

    const declOffset = i;
    const declLine = lineAt(declOffset);
    const word = peekWord();

    // extern "abi" { ... }
    if (atTop && word === 'extern') {
      i += 'extern'.length;
      skipWsAndComments();
      let abi = '';
      if (src[i] === '"') {
        const s0 = i + 1;
        skipStringOrChar();
        abi = src.slice(s0, i - 1);
      }
      skipWsAndComments();
      if (src[i] === '{') {
        inExtern = true;
        externAbi = abi || 'extern';
        depth++;
        externDepth = depth;
        pendingComments = [];
        pendingDecorators = [];
        i++;
        continue;
      }
      // Single-line extern declaration fallback
      while (i < n && src[i] !== '\n' && src[i] !== ';') i++;
      pendingComments = [];
      pendingDecorators = [];
      continue;
    }

    // Collect declaration modifiers: pub, local, opaque, unsafe, recursive
    let isPub = false;
    let isLocal = false;
    let isOpaque = false;
    let isUnsafe = false;
    let isRecursive = false;

    const saveI = i;
    let kw = word;
    while (['pub', 'local', 'opaque', 'unsafe', 'recursive'].includes(kw)) {
      if (kw === 'pub') isPub = true;
      else if (kw === 'local') isLocal = true;
      else if (kw === 'opaque') isOpaque = true;
      else if (kw === 'unsafe') isUnsafe = true;
      else if (kw === 'recursive') isRecursive = true;
      i += kw.length;
      while (i < n && (src[i] === ' ' || src[i] === '\t' || src[i] === '\r' || src[i] === '\n')) i++;
      kw = peekWord();
    }

    if (kw === 'fn') {
      i += 2;
      while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
      let firstIdent = readIdent();
      let namespace = null;
      let shortName = firstIdent;
      let fullName = firstIdent;
      if (src.slice(i, i + 2) === '::') {
        i += 2;
        shortName = readIdent();
        namespace = firstIdent;
        fullName = `${namespace}::${shortName}`;
      }
      while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
      let typeParams = [];
      if (src[i] === '<') {
        const tpRaw = readBalanced('<', '>');
        typeParams = splitTopLevelCommas(tpRaw.slice(1, -1)).map(cleanInline).filter(Boolean);
      }
      while (i < n && (src[i] === ' ' || src[i] === '\t' || src[i] === '\n' || src[i] === '\r')) i++;
      let paramsRaw = '';
      if (src[i] === '(') {
        paramsRaw = readBalanced('(', ')').slice(1, -1);
      }
      while (i < n && (src[i] === ' ' || src[i] === '\t' || src[i] === '\n' || src[i] === '\r')) i++;
      let returnType = 'Unit';
      if (src.slice(i, i + 2) === '->') {
        i += 2;
        while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
        const retStart = i;
        let aDepth = 0;
        let pDepth = 0;
        let bDepth = 0;
        while (i < n) {
          const c = src[i];
          if (c === '<') aDepth++;
          else if (c === '>' && aDepth > 0) aDepth--;
          else if (c === '(') pDepth++;
          else if (c === ')' && pDepth > 0) pDepth--;
          else if (c === '[') bDepth++;
          else if (c === ']' && bDepth > 0) bDepth--;
          if (aDepth === 0 && pDepth === 0 && bDepth === 0 && (c === '{' || c === '=' || c === ';' || c === '\n')) {
            break;
          }
          i++;
        }
        returnType = cleanInline(src.slice(retStart, i)) || 'Unit';
      }

      while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
      let externSymbol = null;
      let bodyText = '';
      if (atExternTop && src[i] === '=') {
        i++;
        while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
        if (src[i] === '"') {
          const s0 = i + 1;
          skipStringOrChar();
          externSymbol = src.slice(s0, i - 1);
        }
      } else {
        while (i < n && (src[i] === ' ' || src[i] === '\t' || src[i] === '\n' || src[i] === '\r')) i++;
        if (src[i] === '{') {
          bodyText = readBalanced('{', '}');
        }
      }

      const decorators = pendingDecorators;
      pendingDecorators = [];
      const docComment = consumeDocComment();
      const featureGate = consumeFeatureGate(decorators);

      const includeFn = !isLocal && (isPub || (atExternTop && !isInternalExtern(fullName)));
      if (includeFn && fullName) {
        const params = parseParams(paramsRaw);
        const tpSig = typeParams.length > 0 ? `<${typeParams.join(', ')}>` : '';
        const paramSig = params.map((p) => `${p.name}: ${p.type}`).join(', ');
        const mods = [
          atExternTop ? `extern "${externAbi}"` : 'pub',
          isUnsafe ? 'unsafe' : '',
          isRecursive ? 'recursive' : '',
        ].filter(Boolean).join(' ');
        const signature = `${mods} fn ${fullName}${tpSig}(${paramSig}) -> ${returnType}`;

        functions.push({
          name: fullName,
          namespace,
          shortName,
          typeParams,
          params,
          returnType,
          signature,
          docComment,
          isUnsafe,
          isRecursive,
          externAbi: atExternTop ? externAbi : null,
          externSymbol,
          featureGate,
          section: currentSection,
          line: declLine,
          bodyText,
        });
      }
      continue;
    }

    if (atTop && (kw === 'struct' || kw === 'enum')) {
      const kind = kw === 'enum' && isOpaque ? 'opaque-enum' : kw;
      i += kw.length;
      while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
      const name = readIdent();
      while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
      let typeParams = [];
      if (src[i] === '<') {
        const tpRaw = readBalanced('<', '>');
        typeParams = splitTopLevelCommas(tpRaw.slice(1, -1)).map(cleanInline).filter(Boolean);
      }
      while (i < n && (src[i] === ' ' || src[i] === '\t' || src[i] === '\n' || src[i] === '\r')) i++;
      let block = '';
      if (src[i] === '{') {
        block = readBalanced('{', '}');
      }
      const decorators = pendingDecorators;
      pendingDecorators = [];
      const docComment = consumeDocComment();

      if (!isLocal && name) {
        const tpSig = typeParams.length > 0 ? `<${typeParams.join(', ')}>` : '';
        const decPrefix = decorators.length > 0 ? `${decorators.join(' ')}\n` : '';
        const modPrefix = [isPub ? 'pub' : '', isOpaque ? 'opaque' : '', kw].filter(Boolean).join(' ');
        // Normalize inner lines cleanly
        const innerLines = block
          .slice(1, -1)
          .split('\n')
          .map((l) => l.replace(/\/\/.*$/, '').trim())
          .filter(Boolean);
        const formattedBlock = innerLines.length > 0
          ? `{\n${innerLines.map((l) => `    ${l}`).join('\n')}\n}`
          : '{}';
        const definition = `${decPrefix}${modPrefix} ${name}${tpSig} ${formattedBlock}`;
        types.push({
          name,
          kind,
          typeParams,
          definition,
          docComment,
          members: innerLines,
          line: declLine,
        });
      }
      continue;
    }

    if (atTop && kw === 'type') {
      i += 4;
      while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
      const name = readIdent();
      while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
      let typeParams = [];
      if (src[i] === '<') {
        const tpRaw = readBalanced('<', '>');
        typeParams = splitTopLevelCommas(tpRaw.slice(1, -1)).map(cleanInline).filter(Boolean);
      }
      while (i < n && src[i] !== '=' && src[i] !== '\n') i++;
      let target = '';
      if (src[i] === '=') {
        i++;
        const tStart = i;
        while (i < n && src[i] !== ';' && src[i] !== '\n') i++;
        target = cleanInline(src.slice(tStart, i).replace(/\/\/.*$/, ''));
      }
      pendingDecorators = [];
      const docComment = consumeDocComment();
      if (!isLocal && name) {
        const tpSig = typeParams.length > 0 ? `<${typeParams.join(', ')}>` : '';
        types.push({
          name,
          kind: 'type',
          typeParams,
          definition: `${isPub ? 'pub ' : ''}type ${name}${tpSig} = ${target}`,
          aliasTarget: target,
          docComment,
          members: [],
          line: declLine,
        });
      }
      continue;
    }

    if (atTop && kw === 'const') {
      i += 5;
      while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
      const name = readIdent();
      while (i < n && (src[i] === ' ' || src[i] === '\t')) i++;
      let cType = '';
      if (src[i] === ':') {
        i++;
        const t0 = i;
        while (i < n && src[i] !== '=' && src[i] !== '\n') i++;
        cType = cleanInline(src.slice(t0, i));
      }
      let cVal = '';
      if (src[i] === '=') {
        i++;
        const v0 = i;
        while (i < n && src[i] !== ';' && src[i] !== '\n') i++;
        cVal = cleanInline(src.slice(v0, i).replace(/\/\/.*$/, ''));
      }
      pendingDecorators = [];
      const docComment = consumeDocComment();
      if (!isLocal && isPub && name) {
        constants.push({
          name,
          type: cType || 'const',
          value: cVal,
          docComment,
          line: declLine,
        });
      }
      continue;
    }

    // Fallback: advance past unknown top-level token
    if (i === saveI) {
      if (word) i += word.length;
      else i++;
    }
    pendingDecorators = [];
  }

  return {
    headerComment: headerLines.join(' ').trim(),
    functions,
    types,
    constants,
  };
}

/**
 * Deduplicate feature-gated platform variants of the exact same public function
 * (e.g., `platform_arch()` declared 4 times for x86_64/aarch64/riscv64/wasm32).
 */
function deduplicateFeatureFns(fns) {
  const byKey = new Map();
  const ordered = [];
  for (const fn of fns) {
    const key = `${fn.name}|${fn.params.map((p) => p.type).join(',')}|${fn.returnType}`;
    const existing = byKey.get(key);
    if (existing) {
      if (fn.featureGate && !existing._gates.includes(fn.featureGate)) {
        existing._gates.push(fn.featureGate);
      }
      if (!existing.docComment && fn.docComment) {
        existing.docComment = fn.docComment;
      }
    } else {
      const entry = { ...fn, _gates: fn.featureGate ? [fn.featureGate] : [] };
      byKey.set(key, entry);
      ordered.push(entry);
    }
  }
  return ordered.map((entry) => {
    // If multiple complementary platform gates exist (e.g. windows + !windows), drop single-platform gate
    const gates = entry._gates;
    let featureGate = null;
    if (gates.length === 1) {
      featureGate = gates[0];
    }
    const { _gates, ...rest } = entry;
    return { ...rest, featureGate };
  });
}

// ============================================================================
// Rich semantic descriptions for functions, types, constants, and parameters
// ============================================================================

const WASI_DESCRIPTIONS = {
  args_get: 'Read command-line argument strings and pointer table into linear memory zero.',
  args_sizes_get: 'Query the number of command-line arguments and total byte size of argument string data.',
  environ_get: 'Read environment variable strings (`KEY=VALUE`) and pointer table into linear memory zero.',
  environ_sizes_get: 'Query the number of environment variables and total byte size of environment string data.',
  clock_res_get: 'Query the resolution (in nanoseconds) of a WASI clock (`clock_id`).',
  clock_time_get: 'Read the current timestamp (in nanoseconds) of a WASI clock with the requested precision.',
  poll_oneoff: 'Concurrently poll for the occurrence of a set of WASI clock or file-descriptor events.',
  proc_exit: 'Terminate the WebAssembly process normally with the given exit status code.',
  proc_raise: 'Send a POSIX-style signal to the calling WebAssembly process.',
  sched_yield: 'Temporarily yield execution of the calling thread to the host scheduler.',
  random_get: 'Fill a buffer in linear memory with high-quality host-provided random bytes.',
  fd_advise: 'Provide file advisory information (such as sequential or random access hints) on a descriptor range.',
  fd_allocate: 'Force allocation of storage space in a file for the specified byte range.',
  fd_close: 'Close an open file descriptor.',
  fd_datasync: 'Synchronize the data of a file to disk without necessarily syncing metadata.',
  fd_fdstat_get: 'Retrieve the file descriptor status flags, file type, and rights.',
  fd_fdstat_set_flags: 'Update the status flags associated with an open file descriptor.',
  fd_fdstat_set_rights: 'Restrict the base and inheriting rights associated with a file descriptor.',
  fd_filestat_get: 'Retrieve file metadata (size, timestamps, file type) for an open descriptor.',
  fd_filestat_set_size: 'Adjust (truncate or extend) the byte size of an open file.',
  fd_filestat_set_times: 'Update the access and modification timestamps of an open file.',
  fd_pread: 'Read from a file descriptor into scatter/gather `iovec` buffers at a specific file offset without moving the cursor.',
  fd_prestat_dir_name: 'Copy the directory path name of a preopened directory descriptor into linear memory.',
  fd_prestat_get: 'Retrieve preopen metadata for a preopened file descriptor.',
  fd_pwrite: 'Write from gather `iovec` buffers to a file descriptor at a specific file offset without moving the cursor.',
  fd_read: 'Read bytes from a file descriptor into scatter/gather `iovec` buffers and advance the cursor.',
  fd_readdir: 'Read directory entries from an open directory descriptor starting at the given cookie.',
  fd_renumber: 'Atomically replace one file descriptor with another and close the old descriptor.',
  fd_seek: 'Move the read/write offset of an open file descriptor relative to start, current, or end (`whence`).',
  fd_sync: 'Synchronize both file data and metadata of an open descriptor to disk.',
  fd_tell: 'Return the current read/write byte offset of an open file descriptor.',
  fd_write: 'Write bytes from gather `iovec` buffers to a file descriptor and advance the cursor.',
  path_create_directory: 'Create a new directory at a path relative to a directory descriptor.',
  path_filestat_get: 'Retrieve file metadata for a path relative to a directory descriptor.',
  path_readlink: 'Read the target of a symbolic link relative to a directory descriptor.',
  path_remove_directory: 'Remove an empty directory at a path relative to a directory descriptor.',
  path_rename: 'Rename or move a file or directory between two directory-relative paths.',
  path_symlink: 'Create a symbolic link at a directory-relative path pointing to `old_path`.',
  path_unlink_file: 'Unlink (delete) a file at a path relative to a directory descriptor.',
  sock_accept: 'Accept an incoming connection on a listening socket descriptor.',
  sock_recv: 'Receive bytes from a socket descriptor into scatter/gather `iovec` buffers.',
  sock_send: 'Send bytes from gather `iovec` buffers over a connected socket descriptor.',
  sock_shutdown: 'Shut down read, write, or both halves of a connected socket descriptor.',
};

const MATH_DESCRIPTIONS = {
  rotl32: 'Rotate a 32-bit unsigned integer left by `n` bits (modulo 32).',
  rotr32: 'Rotate a 32-bit unsigned integer right by `n` bits (modulo 32).',
  rotl64: 'Rotate a 64-bit unsigned integer left by `n` bits (modulo 64).',
  rotr64: 'Rotate a 64-bit unsigned integer right by `n` bits (modulo 64).',
  popcnt32: 'Count the number of set (`1`) bits in a 32-bit unsigned integer.',
  popcnt64: 'Count the number of set (`1`) bits in a 64-bit unsigned integer.',
  ctz32: 'Count trailing zero bits in a 32-bit unsigned integer (returns `32` if `0`).',
  ctz64: 'Count trailing zero bits in a 64-bit unsigned integer (returns `64` if `0`).',
  clz32: 'Count leading zero bits in a 32-bit unsigned integer (returns `32` if `0`).',
  clz64: 'Count leading zero bits in a 64-bit unsigned integer (returns `64` if `0`).',
  bswap16: 'Reverse the byte order of a 16-bit unsigned integer.',
  bswap32: 'Reverse the byte order of a 32-bit unsigned integer.',
  bswap64: 'Reverse the byte order of a 64-bit unsigned integer.',
  sqrt: 'Compute the IEEE-754 square root of `x`.',
  cbrt: 'Compute the real cube root of `x`.',
  exp: 'Compute the natural exponential `e^x`.',
  exp2: 'Compute the base-2 exponential `2^x`.',
  expm1: 'Compute `e^x - 1` accurately for values of `x` near zero.',
  ln: 'Compute the natural logarithm `ln(x)`.',
  log1p: 'Compute `ln(1 + x)` accurately for values of `x` near zero.',
  log2: 'Compute the base-2 logarithm `log₂(x)`.',
  log10: 'Compute the base-10 logarithm `log₁₀(x)`.',
  pow: 'Raise `x` to the floating-point power `y` (`x^y`).',
  sin: 'Compute the sine of `x` (in radians) using exact Payne-Hanek range reduction for large arguments.',
  cos: 'Compute the cosine of `x` (in radians) using exact Payne-Hanek range reduction for large arguments.',
  tan: 'Compute the tangent of `x` (in radians).',
  asin: 'Compute the principal arcsine of `x` in `[-π/2, π/2]`.',
  acos: 'Compute the principal arccosine of `x` in `[0, π]`.',
  atan: 'Compute the principal arctangent of `x` in `[-π/2, π/2]`.',
  atan2: 'Compute the four-quadrant arctangent of `y / x` in `[-π, π]`.',
  sinh: 'Compute the hyperbolic sine of `x`.',
  cosh: 'Compute the hyperbolic cosine of `x`.',
  tanh: 'Compute the hyperbolic tangent of `x`.',
  asinh: 'Compute the inverse hyperbolic sine of `x`.',
  acosh: 'Compute the inverse hyperbolic cosine of `x`.',
  atanh: 'Compute the inverse hyperbolic tangent of `x`.',
  hypot: 'Compute `sqrt(x² + y²)` without intermediate overflow or underflow.',
  erf: 'Compute the Gauss error function `erf(x)`.',
  erfc: 'Compute the complementary error function `1 - erf(x)` accurately for large `x`.',
  floor: 'Round `x` downward to the largest integral value not greater than `x`.',
  ceil: 'Round `x` upward to the smallest integral value not less than `x`.',
  round: 'Round `x` to the nearest integral value (halfway cases away from zero).',
  trunc: 'Truncate the fractional part of `x`, rounding toward zero.',
  abs: 'Return the absolute value of `x` by clearing its sign bit.',
  copysign: 'Return a value with the magnitude of the first argument and the sign of the second.',
  fma: 'Compute fused multiply-add `(a * b) + c`.',
  min: 'Return the smaller of the two arguments.',
  max: 'Return the larger of the two arguments.',
  clamp: 'Clamp a value into the inclusive `[lo, hi]` interval.',
  lerp: 'Linearly interpolate between two values by factor `t`.',
  isnan: 'Return `true` if `x` is IEEE-754 `NaN`.',
  is_nan: 'Return `true` if `x` is IEEE-754 `NaN`.',
  isinf: 'Return `true` if `x` is positive or negative infinity.',
  is_inf: 'Return `true` if `x` is positive or negative infinity.',
  is_infinite: 'Return `true` if `x` is positive or negative infinity.',
  isfinite: 'Return `true` if `x` is neither `NaN` nor infinite.',
  is_finite: 'Return `true` if `x` is neither `NaN` nor infinite.',
  is_normal: 'Return `true` if `x` is a normal (non-zero, non-subnormal, finite) floating-point number.',
  signbit: 'Return `true` if the IEEE-754 sign bit of `x` is set.',
  to_bits: 'Reinterpret the IEEE-754 bit pattern of the float as an unsigned integer.',
  from_bits: 'Reinterpret an unsigned integer bit pattern as an IEEE-754 floating-point value.',
  f64_from_f32: 'Widen an IEEE-754 `F32` value to `F64`.',
  f32_from_f64: 'Narrow an IEEE-754 `F64` value to `F32` (round-to-nearest-even).',
  rem: 'Compute the floating-point remainder of `x / y`.',
  fmod: 'Compute the floating-point remainder of `x / y` with the sign of `x`.',
  to_radians: 'Convert an angle in degrees to radians.',
  to_degrees: 'Convert an angle in radians to degrees.',
};

const HANDLE_NOUNS = {
  HashMap: 'hash map',
  HashSet: 'hash set',
  StringMap: 'string-keyed hash map',
  StringSet: 'string-keyed hash set',
  Deque: 'circular deque',
  BinaryHeap: '4-ary min-heap',
  MaxHeap: '4-ary max-heap',
  BitSet: 'bitset',
  BTreeMap: 'ordered B-tree map',
  BTreeSet: 'ordered B-tree set',
  BloomFilter: 'blocked Bloom filter',
  MiniBloom: '64-bit register `MiniBloom` filter',
  DisjointSet: 'disjoint-set (Union-Find) structure',
  FenwickTree: 'Fenwick tree (Binary Indexed Tree)',
  LruCache: 'fixed-capacity LRU cache',
  SlotMap: 'generational `SlotMap` arena',
  SlotKey: 'generational `SlotKey`',
  Interner: 'string interner',
  ByteTrie: 'byte trie',
  Reader: 'buffered `Reader`',
  Writer: 'buffered `Writer`',
  ByteBuffer: 'byte buffer',
  StringBuilder: 'UTF-8 string builder',
  StringList: 'NUL-separated `StringList`',
  Flags: 'CLI `Flags` parser',
  YamlDoc: 'YAML document node table',
  TomlDoc: 'TOML document node table',
  JsonDoc: 'parsed JSON tape document',
  JsonVal: 'zero-copy JSON value handle',
  JsonState: 'streaming JSON writer state',
  Sha256State: 'streaming SHA-256 hasher state',
  SplitMix64: 'SplitMix64 PRNG state',
  BinBuf: 'binary buffer writer',
  BinReader: 'binary buffer cursor reader',
  PathBuf: 'mutable `PathBuf`',
  LineScanner: 'zero-copy `LineScanner` cursor',
  CsvReader: 'zero-copy `CsvReader` cursor',
  CsvWriter: 'RFC 4180 `CsvWriter`',
  Utf8Iter: 'zero-copy `Utf8Iter` codepoint iterator',
  HeaderIter: 'zero-copy HTTP `HeaderIter` cursor',
  ParsedUrl: 'zero-copy `ParsedUrl`',
  Command: 'child process `Command` builder',
  ProcessResult: 'child `ProcessResult`',
  ProcFlags: 'process launch `ProcFlags`',
  OpenFlags: 'file `OpenFlags` bitmask',
  Duration: '`Duration`',
  Instant: 'monotonic `Instant`',
  DateTimeUtc: '`DateTimeUtc` calendar timestamp',
  SemVer: '`SemVer` version',
  Uuid: 'RFC 9562 `Uuid`',
  Logger: 'structured `Logger`',
  Regex: 'compiled `Regex`',
  DiffOp: 'line diff operation (`DiffOp`)',
  ByteSpan: 'packed `(start, end)` `ByteSpan`',
  Crc32: 'incremental `Crc32` hasher',
  Fnv1a64: 'incremental `Fnv1a64` hasher',
  Adler32: 'incremental `Adler32` hasher',
  Dir: 'capability `Dir` handle',
  File: 'open `File` handle',
  DirIter: 'directory iterator (`DirIter`)',
  TcpStream: 'connected `TcpStream`',
  TcpListener: 'listening `TcpListener`',
  UdpSocket: '`UdpSocket`',
  TlsStream: 'TLS-encrypted `TlsStream`',
  IpAddr: 'IPv4/IPv6 `IpAddr`',
  SocketAddr: '`SocketAddr` (IP + port)',
  Ptr: 'immutable native `Ptr<T>`',
  MutPtr: 'mutable native `MutPtr<T>`',
  NonNull: 'non-null native `NonNull<T>`',
  Slice: 'non-owning `Slice<T>`',
  MutSlice: 'mutable non-owning `MutSlice<T>`',
  PhysAddr: 'physical memory address (`PhysAddr`)',
  VirtAddr: 'virtual memory address (`VirtAddr`)',
  PageAddr: 'page-aligned physical address (`PageAddr`)',
  FrameId: 'physical page frame index (`FrameId`)',
  DmaAddr: 'DMA bus address (`DmaAddr`)',
  UserPtr: 'userspace pointer (`UserPtr<T>`)',
  MmioPtr: 'memory-mapped I/O pointer (`MmioPtr<T>`)',
  PerCpuPtr: 'per-CPU offset pointer (`PerCpuPtr<T>`)',
  Handle: 'typed opaque kernel `Handle<T>`',
  AtomicU32: 'atomic 32-bit unsigned integer',
  AtomicU64: 'atomic 64-bit unsigned integer',
  AtomicUSize: 'atomic pointer-sized integer',
  AtomicBool: 'atomic boolean',
  SpinLock: 'spin lock (`SpinLock`)',
  RwSpinLock: 'reader-writer spin lock (`RwSpinLock`)',
  Once: 'one-time initialization cell (`Once`)',
  WaitGroup: 'spin `WaitGroup` barrier',
  SpscRing: 'lock-free SPSC ring buffer',
  BumpAllocator: 'monotonic `BumpAllocator`',
  ObjectPool: 'fixed-size `ObjectPool<T>`',
  FrameBitmapAllocator: 'bitmap physical frame allocator',
  IntrusiveList: 'intrusive doubly-linked list',
  IntrusiveAvlTree: 'intrusive balanced AVL tree',
  RingBuffer: 'caller-backed `RingBuffer<T>`',
  SlabAllocator: '4 KiB page-backed `SlabAllocator<T>`',
  Option: '`Option<T>`',
  Result: '`Result<T, E>`',
  Either: '`Either<L, R>`',
  ControlFlow: '`ControlFlow<B, C>`',
  Range: '`Range<T>`',
};

function humanizeTokens(snake) {
  return snake
    .replace(/_/g, ' ')
    .replace(/\bu8\b/g, '`U8`')
    .replace(/\bi8\b/g, '`I8`')
    .replace(/\bu16\b/g, '`U16`')
    .replace(/\bi16\b/g, '`I16`')
    .replace(/\bu32\b/g, '`U32`')
    .replace(/\bi32\b/g, '`I32`')
    .replace(/\bu64\b/g, '`U64`')
    .replace(/\bi64\b/g, '`I64`')
    .replace(/\busize\b/g, '`USize`')
    .replace(/\bisize\b/g, '`ISize`')
    .replace(/\bf32\b/g, '`F32`')
    .replace(/\bf64\b/g, '`F64`')
    .replace(/\bstr\b/g, 'string')
    .replace(/\bbytes\b/g, 'byte buffer')
    .replace(/\bopt\b/g, '`Option`')
    .replace(/\bci\b/g, 'case-insensitive')
    .replace(/\ble\b/g, 'little-endian')
    .replace(/\bbe\b/g, 'big-endian')
    .replace(/\bkv\b/g, 'key-value')
    .replace(/\biso\b/g, 'ISO-8601')
    .replace(/\butc\b/g, 'UTC')
    .replace(/\bhex\b/g, 'hexadecimal')
    .replace(/\bdec\b/g, 'decimal')
    .replace(/\bbin\b/g, 'binary')
    .replace(/\bpos\b/g, 'positional argument')
    .replace(/\blen\b/g, 'length')
    .replace(/\bcap\b/g, 'capacity')
    .replace(/\bidx\b/g, 'index')
    .replace(/\boff\b/g, 'offset')
    .replace(/\bptr\b/g, 'pointer')
    .replace(/\baddr\b/g, 'address')
    .replace(/\bdir\b/g, 'directory')
    .replace(/\bcwd\b/g, 'current working directory')
    .replace(/\bexe\b/g, 'executable path')
    .replace(/\bpid\b/g, 'process ID')
    .replace(/\bttl\b/g, 'TTL')
    .replace(/\bipv4\b/g, 'IPv4')
    .replace(/\bipv6\b/g, 'IPv6')
    .replace(/\burl\b/g, 'URL')
    .replace(/\bhttp\b/g, 'HTTP')
    .replace(/\bhttps\b/g, 'HTTPS')
    .replace(/\btls\b/g, 'TLS')
    .replace(/\btcp\b/g, 'TCP')
    .replace(/\budp\b/g, 'UDP')
    .replace(/\bjson\b/g, 'JSON')
    .replace(/\byaml\b/g, 'YAML')
    .replace(/\btoml\b/g, 'TOML')
    .replace(/\bcsv\b/g, 'CSV')
    .replace(/\butf8\b/g, 'UTF-8')
    .replace(/\butf16\b/g, 'UTF-16LE')
    .replace(/\bascii\b/g, 'ASCII')
    .replace(/\buuid\b/g, 'UUID')
    .replace(/\bsemver\b/g, 'SemVer')
    .replace(/\bsha256\b/g, 'SHA-256')
    .replace(/\bsha512\b/g, 'SHA-512')
    .replace(/\bsha1\b/g, 'SHA-1')
    .replace(/\bhmac\b/g, 'HMAC')
    .replace(/\bblake3\b/g, 'BLAKE3')
    .replace(/\bhkdf\b/g, 'HKDF')
    .replace(/\bpbkdf2\b/g, 'PBKDF2')
    .replace(/\bcrc32\b/g, 'CRC-32')
    .replace(/\bfnv1a64\b/g, 'FNV-1a 64-bit')
    .replace(/\badler32\b/g, 'Adler-32')
    .replace(/\bzlib\b/g, 'zlib')
    .replace(/\bgzip\b/g, 'gzip')
    .replace(/\bdeflate\b/g, 'DEFLATE')
    .replace(/\binflate\b/g, 'DEFLATE')
    .replace(/\bleb128\b/g, 'LEB128')
    .replace(/\buleb128\b/g, 'unsigned LEB128')
    .replace(/\bsleb128\b/g, 'signed LEB128')
    .replace(/\bct\b/g, 'constant-time')
    .replace(/\biqr\b/g, 'interquartile range (IQR)')
    .replace(/\bmad\b/g, 'median absolute deviation (MAD)')
    .replace(/\bstddev\b/g, 'standard deviation')
    .replace(/\bcas\b/g, 'compare-and-swap')
    .replace(/\bswar\b/g, 'SWAR')
    .replace(/\bdsu\b/g, 'disjoint-set')
    .replace(/\blru\b/g, 'LRU cache')
    .replace(/\bmmio\b/g, 'MMIO')
    .replace(/\bdma\b/g, 'DMA');
}

function stripModulePrefix(modName, fnShort) {
  const prefixes = [
    modName === 'disjoint_set' ? 'dsu_' : '',
    modName === 'hash' ? 'string_map_' : '',
    modName === 'hash' ? 'string_set_' : '',
    modName === 'hash' ? 'map_' : '',
    modName === 'hash' ? 'set_' : '',
    modName === 'btree' ? 'btree_set_' : '',
    modName === 'btree' ? 'btree_map_' : '',
    modName === 'buffers' ? 'buffer_' : '',
    modName === 'buffers' ? 'builder_' : '',
    modName === 'flags' ? 'flag_' : '',
    modName === 'trie' ? 'interner_' : '',
    modName === 'trie' ? 'intern_' : '',
    modName === 'trie' ? 'trie_' : '',
    modName === 'arena' ? 'slotmap_' : '',
    modName === 'arena' ? 'slot_map_' : '',
    modName === 'arena' ? 'slotkey_' : '',
    modName === 'arena' ? 'slot_key_' : '',
    modName === 'bloom' ? 'mini_bloom_' : '',
    modName === 'heap' ? 'max_heap_' : '',
    modName === 'heap' ? 'heap_' : '',
    modName === 'arrays' ? 'array_' : '',
    modName === 'bytes' ? 'bytes_buf_' : '',
    modName === 'bytes' ? 'ascii_' : '',
    modName === 'bytes' ? 'byte_span_' : '',
    modName === 'net' ? 'tcp_' : '',
    modName === 'sockets' ? 'socket_addr_' : '',
    modName === 'sockets' ? 'tcp_' : '',
    modName === 'sockets' ? 'udp_' : '',
    modName === 'sockets' ? 'ip_' : '',
    modName === 'sockets' ? 'net_' : '',
    modName === 'fs' ? 'fs_flag_' : '',
    modName === 'fs' ? 'dir_iter_' : '',
    modName === 'fs' ? 'dir_' : '',
    modName === 'fs' ? 'file_' : '',
    modName === 'io' ? 'reader_' : '',
    modName === 'io' ? 'writer_' : '',
    modName === 'binbuf' ? 'binreader_' : '',
    modName === 'compress' ? 'zlib_' : '',
    modName === 'compress' ? 'gzip_' : '',
    modName === 'compress' ? 'deflate_' : '',
    modName === 'compress' ? 'adler32_' : '',
    modName === 'math' ? 'f64_' : '',
    modName === 'math' ? 'f32_' : '',
    modName === 'ptr' ? 'mut_ptr_' : '',
    modName === 'ptr' ? 'non_null_' : '',
    modName === 'slice' ? 'mut_slice_' : '',
    modName === 'addr' ? 'phys_addr_' : '',
    modName === 'addr' ? 'virt_addr_' : '',
    modName === 'addr' ? 'page_addr_' : '',
    modName === 'addr' ? 'frame_id_' : '',
    modName === 'addr' ? 'dma_addr_' : '',
    modName === 'addr' ? 'user_ptr_' : '',
    modName === 'addr' ? 'mmio_ptr_' : '',
    modName === 'addr' ? 'per_cpu_ptr_' : '',
    modName === 'addr' ? 'handle_' : '',
    modName === 'atomic' ? 'atomic_u32_' : '',
    modName === 'atomic' ? 'atomic_u64_' : '',
    modName === 'atomic' ? 'atomic_usize_' : '',
    modName === 'atomic' ? 'atomic_bool_' : '',
    modName === 'atomic' ? 'rw_spin_lock_' : '',
    modName === 'atomic' ? 'spin_lock_' : '',
    modName === 'atomic' ? 'wait_group_' : '',
    modName === 'atomic' ? 'spsc_' : '',
    modName === 'atomic' ? 'once_' : '',
    modName === 'alloc_foundation' ? 'frame_alloc_' : '',
    modName === 'alloc_foundation' ? 'bump_' : '',
    modName === 'alloc_foundation' ? 'pool_' : '',
    modName === 'alloc_foundation' ? 'list_' : '',
    modName === 'alloc_foundation' ? 'avl_' : '',
    modName === 'alloc_foundation' ? 'ring_' : '',
    modName === 'alloc_foundation' ? 'slab_' : '',
    modName === 'process' ? 'proc_flag_' : '',
    modName === 'process' ? 'argv_' : '',
    modName === 'swar' ? 'swar32_' : '',
    modName === 'swar' ? 'swar64_' : '',
    modName === 'types' ? 'ordering_' : '',
    modName === 'option' ? 'option_' : '',
    modName === 'types' ? 'result_' : '',
    modName === 'types' ? 'either_' : '',
    modName === 'types' ? 'control_flow_' : '',
    modName === 'types' ? 'range_' : '',
    modName === 'types' ? 'bound_' : '',
    modName === 'types' ? 'search_result_' : '',
    modName === 'types' ? 'collection_error_' : '',
    modName === 'types' ? 'io_error_' : '',
    modName === 'yaml' ? 'yaml_doc_' : '',
    modName === 'toml' ? 'toml_doc_' : '',
    modName === 'json' ? 'json_token_' : '',
    modName === 'json' ? 'json_writer_' : '',
    modName === 'json' ? 'json_object_' : '',
    modName === 'json' ? 'json_array_' : '',
    modName === 'crypto' ? 'sha256_' : '',
    modName === 'crypto' ? 'sha512_' : '',
    modName === 'crypto' ? 'sha1_' : '',
    modName === 'crypto' ? 'hmac_sha256_' : '',
    modName === 'crypto' ? 'hmac_sha512_' : '',
    modName === 'crypto' ? 'blake3_' : '',
    modName === 'crypto' ? 'hkdf_sha256_' : '',
    modName === 'crypto' ? 'crc32_' : '',
    modName === 'crypto' ? 'fnv1a64_' : '',
    `${modName}_`,
  ].filter(Boolean);

  for (const p of prefixes) {
    if (fnShort.startsWith(p) && fnShort.length > p.length) {
      return { prefix: p.slice(0, -1), action: fnShort.slice(p.length) };
    }
  }
  return { prefix: '', action: fnShort };
}

/**
 * Try to find a delegated target function name from a thin 1-statement wrapper body.
 */
function findDelegatedTarget(bodyText, ownName, knownNames) {
  if (!bodyText) return null;
  const inner = bodyText.slice(1, -1).trim();
  const calls = [...inner.matchAll(/\b([A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z_][A-Za-z0-9_]*)?)\s*\(/g)]
    .map((m) => m[1])
    .filter((c) => c !== ownName && knownNames.has(c));
  if (calls.length === 1 && inner.split('\n').length <= 5) {
    return calls[0];
  }
  return null;
}

const EXACT_FN_DESCRIPTIONS = {
  // Platform
  platform_arch: 'Return the compile-time target CPU architecture name (`"x86_64"`, `"aarch64"`, `"riscv64"`, or `"wasm32"`).',
  platform_os: 'Return the compile-time target OS identifier (`"linux"`, `"macos"`, `"windows"`, `"wasi"`, `"facet"`, `"js"`, or `"none"`).',
  platform_is_linux: 'Return `true` when compiled for Linux.',
  platform_is_macos: 'Return `true` when compiled for macOS.',
  platform_is_windows: 'Return `true` when compiled for Windows.',
  platform_is_wasi: 'Return `true` when compiled for WASI.',
  platform_is_unix: 'Return `true` when compiled for a Unix-like OS (Linux or macOS).',
  platform_is_wasm: 'Return `true` when compiled for a WebAssembly target.',
  platform_path_sep: 'Return the platform filesystem path separator byte (`b\'\\\\\'` on Windows, `b\'/\'` elsewhere).',
  platform_path_list_sep: 'Return the platform `PATH` list separator byte (`b\';\'` on Windows, `b\':\'` elsewhere).',
  platform_exe_suffix: 'Return the platform executable filename suffix (`".exe"` on Windows, `""` elsewhere).',
  platform_line_ending: 'Return the platform default line ending (`"\\r\\n"` on Windows, `"\\n"` elsewhere).',

  // Bytes / ASCII
  ascii_is_digit: 'Return `true` if `byte` is an ASCII decimal digit (`\'0\'..\'9\'`).',
  ascii_is_hex_digit: 'Return `true` if `byte` is an ASCII hexadecimal digit (`\'0\'..\'9\'`, `\'A\'..\'F\'`, `\'a\'..\'f\'`).',
  ascii_is_upper: 'Return `true` if `byte` is an ASCII uppercase letter (`\'A\'..\'Z\'`).',
  ascii_is_lower: 'Return `true` if `byte` is an ASCII lowercase letter (`\'a\'..\'z\'`).',
  ascii_is_alpha: 'Return `true` if `byte` is an ASCII alphabetic letter (`\'A\'..\'Z\'` or `\'a\'..\'z\'`).',
  ascii_is_alnum: 'Return `true` if `byte` is an ASCII alphanumeric character (`\'0\'..\'9\'`, `\'A\'..\'Z\'`, or `\'a\'..\'z\'`).',
  ascii_is_space: 'Return `true` if `byte` is ASCII whitespace (space, tab, LF, CR, VT, or FF).',
  ascii_lower: 'Convert an ASCII uppercase letter byte (`\'A\'..\'Z\'`) to lowercase, leaving all other bytes unchanged.',
  ascii_upper: 'Convert an ASCII lowercase letter byte (`\'a\'..\'z\'`) to uppercase, leaving all other bytes unchanged.',

  // Crypto / Hash / Compress exacts
  ct_bytes_equal: 'Compare two byte sequences in constant time to prevent timing side-channel leaks.',
  sha256: 'Compute the 32-byte SHA-256 digest of input bytes and append it to the destination buffer.',
  sha256_hex: 'Compute the 64-character lowercase hexadecimal SHA-256 digest of input bytes and append it to the destination buffer.',
  sha512: 'Compute the 64-byte SHA-512 digest of input bytes and append it to the destination buffer.',
  sha512_hex: 'Compute the 128-character lowercase hexadecimal SHA-512 digest of input bytes and append it to the destination buffer.',
  sha1: 'Compute the 20-byte SHA-1 digest of input bytes and append it to the destination buffer.',
  hmac_sha256: 'Compute a 32-byte HMAC-SHA-256 message authentication code using the given key and message.',
  hmac_sha512: 'Compute a 64-byte HMAC-SHA-512 message authentication code using the given key and message.',
  hmac_sha512_hex: 'Compute a lowercase hexadecimal HMAC-SHA-512 message authentication code.',
  blake3: 'Compute a 32-byte BLAKE3 cryptographic hash (using AVX2 SIMD when available on x86-64).',
  blake3_keyed: 'Compute a 32-byte keyed BLAKE3 MAC using a 32-byte key.',
  blake3_derive_key: 'Derive a 32-byte key using BLAKE3 key-derivation mode with a context string and input key material.',
  hkdf_sha256: 'Derive keying material via RFC 5869 HKDF-SHA-256 (extract + expand).',
  hkdf_sha256_expand: 'Expand a pseudorandom key into arbitrary-length output keying material via HKDF-SHA-256.',
  pbkdf2_hmac_sha256: 'Derive a key from a password and salt using RFC 2898 PBKDF2-HMAC-SHA-256.',
  crc32: 'Compute the standard IEEE 802.3 CRC-32 checksum over input bytes.',
  fnv1a64: 'Compute the 64-bit FNV-1a non-cryptographic hash over input bytes.',
  adler32: 'Compute the RFC 1950 Adler-32 checksum over input bytes.',

  // Console I/O
  write: 'Write a UTF-8 string to standard output.',
  write_ln: 'Write a UTF-8 string followed by a newline (`\\n`) to standard output.',
  write_bytes: 'Write raw bytes from a borrowed `Array<U8>` or `StrView` to standard output.',
  write_ln_bytes: 'Write raw bytes followed by a newline (`\\n`) to standard output.',
  write_err: 'Write a UTF-8 string to standard error.',
  write_err_ln: 'Write a UTF-8 string followed by a newline (`\\n`) to standard error.',
  write_err_bytes: 'Write raw bytes to standard error.',
  write_err_ln_bytes: 'Write raw bytes followed by a newline (`\\n`) to standard error.',
  read_in: 'Read a single line (up to `limit` bytes) from standard input into the destination buffer.',
  read_in_all: 'Read all available bytes (up to `limit` bytes) from standard input into the destination buffer.',

  // Math special values & bitops
  next_pow2_u32: 'Return the smallest power of two greater than or equal to `x` (`U32`).',
  next_pow2_u64: 'Return the smallest power of two greater than or equal to `x` (`U64`).',
  f64_pos_inf: 'Return IEEE-754 positive infinity (`+∞`) as `F64`.',
  f64_neg_inf: 'Return IEEE-754 negative infinity (`-∞`) as `F64`.',
  f64_nan: 'Return a quiet IEEE-754 `NaN` value as `F64`.',
  f32_pos_inf: 'Return IEEE-754 positive infinity (`+∞`) as `F32`.',
  f32_neg_inf: 'Return IEEE-754 negative infinity (`-∞`) as `F32`.',
  f32_nan: 'Return a quiet IEEE-754 `NaN` value as `F32`.',
  u64_mul_hi: 'Compute the upper 64 bits of the unsigned 128-bit product `a × b`.',

  // Atomic fences
  fence_acquire: 'Emit an Acquire hardware memory fence preventing subsequent loads/stores from reordering before it.',
  fence_release: 'Emit a Release hardware memory fence preventing prior loads/stores from reordering after it.',
  fence_acq_rel: 'Emit an AcqRel hardware memory fence combining Acquire and Release ordering.',
  fence_seq_cst: 'Emit a sequentially consistent (`SeqCst`) full hardware memory barrier.',
  compiler_fence: 'Prevent the compiler from reordering memory operations across this point without emitting a hardware barrier instruction.',

  // Sockets constructors
  ipv4: 'Construct an IPv4 `IpAddr` from four octet bytes (`a.b.c.d`).',
  ipv4_localhost: 'Return the IPv4 loopback address (`127.0.0.1`).',
  ipv4_unspecified: 'Return the IPv4 unspecified bind address (`0.0.0.0`).',
  ipv6_localhost: 'Return the IPv6 loopback address (`::1`).',
  ipv6_unspecified: 'Return the IPv6 unspecified bind address (`::`).',
  socket_addr: 'Construct a `SocketAddr` combining an `IpAddr` and TCP/UDP port number.',

  // Types error helpers
  collection_error_name: 'Return a human-readable lowercase description string for a `CollectionError` variant.',
  io_error_name: 'Return a human-readable lowercase description string for an `IoError` variant.',
  io_error_from_code: 'Convert a raw OS/runtime negative error code into a typed `IoError` variant.',
};

function describeFunction(modName, fn) {
  // 1. Prefer real source doc comment if present and descriptive
  if (fn.docComment && fn.docComment.length >= 12) {
    let text = fn.docComment;
    if (!/[.!?]$/.test(text)) text += '.';
    return text;
  }

  // 2. Exact lookup by full name or shortName
  if (EXACT_FN_DESCRIPTIONS[fn.name]) return EXACT_FN_DESCRIPTIONS[fn.name];
  if (!fn.namespace && EXACT_FN_DESCRIPTIONS[fn.shortName]) return EXACT_FN_DESCRIPTIONS[fn.shortName];
  if (modName === 'platform' && EXACT_FN_DESCRIPTIONS[`platform_${fn.shortName}`]) {
    return EXACT_FN_DESCRIPTIONS[`platform_${fn.shortName}`];
  }

  // 3. WASI & Facet exact host call descriptions
  if (modName === 'wasi' && WASI_DESCRIPTIONS[fn.shortName]) {
    return WASI_DESCRIPTIONS[fn.shortName];
  }
  if (modName === 'facet') {
    const base = fn.shortName.replace(/^facet_/, '');
    if (WASI_DESCRIPTIONS[base]) {
      return `Facet 0.1 host call: ${WASI_DESCRIPTIONS[base].charAt(0).toLowerCase()}${WASI_DESCRIPTIONS[base].slice(1)}`;
    }
    return `Facet 0.1 raw host import (\`"${fn.externSymbol || fn.shortName}"\`) operating on an explicit WebAssembly linear memory index.`;
  }

  // 4. Math exact descriptions
  if (modName === 'math') {
    if (MATH_DESCRIPTIONS[fn.shortName]) return MATH_DESCRIPTIONS[fn.shortName];
    const stripped = fn.shortName.replace(/^(f64|f32)_/, '');
    if (MATH_DESCRIPTIONS[stripped]) {
      const ty = fn.namespace || (fn.shortName.startsWith('f32_') ? 'F32' : 'F64');
      return `${MATH_DESCRIPTIONS[stripped].replace(/\.$/, '')} (\`${ty}\`).`;
    }
  }

  const ns = fn.namespace;
  const nsNoun = ns ? (HANDLE_NOUNS[ns] || `\`${ns}\``) : null;
  const { prefix, action } = ns ? { prefix: ns, action: fn.shortName } : stripModulePrefix(modName, fn.shortName);
  const subject = nsNoun || (prefix ? humanizeTokens(prefix) : `\`${modName}\``);

  // 5. Checked & saturating integer arithmetic (numbers.dew)
  const arithMatch = /^(u8|i8|u16|i16|u32|i32|u64|i64)_(checked|saturating)_(add|sub|mul|div)$/.exec(fn.shortName);
  if (arithMatch) {
    const [, ty, mode, op] = arithMatch;
    const opName = { add: 'addition', sub: 'subtraction', mul: 'multiplication', div: 'division' }[op];
    return mode === 'checked'
      ? `Perform checked \`${ty.toUpperCase()}\` ${opName}, returning \`None\` on overflow${op === 'div' ? ' or division by zero' : ''}.`
      : `Perform saturating \`${ty.toUpperCase()}\` ${opName}, clamping to type bounds on overflow.`;
  }

  // 6. SWAR lane operations
  if (modName === 'swar') {
    const sw = /^(splat|extract|replace|add|sub|eq|has_zero|find_zero|find_byte|bitmask|popcnt|ctz)(?:_(u8|u16|u32))?$/.exec(action);
    if (sw) {
      const [, op, lane] = sw;
      const laneTxt = lane ? `\`${lane.toUpperCase()}\` lanes of a ` : '';
      const width = fn.shortName.includes('32') || ns === 'Swar32' ? '`Swar32`' : '`Swar64`';
      const opDesc = {
        splat: `Broadcast a single scalar across all ${laneTxt}${width} word.`,
        extract: `Extract a lane value by index from the ${laneTxt}${width} word.`,
        replace: `Replace a single lane at the given index inside a ${width} word.`,
        add: `Perform lane-wise wrapping addition across the ${lane ? `\`${lane.toUpperCase()}\` lanes of two ` : ''}${width} words.`,
        sub: `Perform lane-wise wrapping subtraction across the ${lane ? `\`${lane.toUpperCase()}\` lanes of two ` : ''}${width} words.`,
        eq: `Compare corresponding ${lane ? `\`${lane.toUpperCase()}\` lanes of two ` : ''}${width} words for equality, setting high bits in matching lanes.`,
        has_zero: `Return \`true\` if any lane in the ${width} word is zero.`,
        find_zero: `Find the byte index of the first zero lane in a ${width} word.`,
        find_byte: `Find the byte index of the first lane matching the target byte in a ${width} word.`,
        bitmask: `Pack the high bit of each lane in a ${width} word into a compact integer bitmask.`,
        popcnt: `Count the set bits in a ${width} word.`,
        ctz: `Count trailing zero bits in a ${width} word.`,
      }[op];
      if (opDesc) return opDesc;
    }
  }

  // 7. OpenFlags & ProcFlags builders
  if ((modName === 'fs' && (ns === 'OpenFlags' || fn.shortName.startsWith('fs_flag_'))) || (modName === 'process' && (ns === 'ProcFlags' || fn.shortName.startsWith('proc_flag_')))) {
    const flagNoun = modName === 'fs' ? '`OpenFlags`' : '`ProcFlags`';
    if (action === 'none' || action === 'read') return `Return ${flagNoun} configured for \`${action}\`.`;
    return `Return or combine ${flagNoun} with the \`${action}\` flag enabled.`;
  }

  // 8. Flags registration helpers (flags.dew)
  if (modName === 'flags') {
    if (action === 'bool' || action === 'bool_flag') return 'Register a boolean command-line flag (e.g. `-v` / `--verbose`) on the `Flags` parser.';
    if (action === 'str' || action === 'str_flag') return 'Register a string-valued command-line option on the `Flags` parser.';
    if (action === 'u32' || action === 'u32_flag') return 'Register an unsigned 32-bit (`U32`) command-line option on the `Flags` parser.';
    if (action === 'i64' || action === 'i64_flag') return 'Register a signed 64-bit (`I64`) command-line option on the `Flags` parser.';
    if (action === 'alias') return 'Attach a long-name or short-name alias to an existing CLI flag.';
    if (action === 'pos_count') return 'Return the number of parsed positional (non-flag) command-line arguments.';
    if (action === 'pos_get') return 'Copy a parsed positional argument by index into the destination buffer.';
    if (action === 'error') return 'Copy the last flag-parsing error message into the destination buffer.';
    if (action === 'get_u32') return 'Retrieve a parsed `U32` flag value (or return `None` / fallback if unset).';
    if (action === 'get_i64') return 'Retrieve a parsed `I64` flag value (or return `None` / fallback if unset).';
  }

  // 8b. Option<T> combinators (option.dew)
  if (modName === 'option') {
    const optOps = {
      is_some: 'Return `true` if the `Option<t>` holds a `Some(value)` payload.',
      is_none: 'Return `true` if the `Option<t>` is `None`.',
      unwrap_or: 'Return the contained `Some` value, or `fallback` if `None`.',
      unwrap: 'Return the contained `Some` value, or deterministically trap (exit code `70`) if `None`.',
      ok_or: 'Convert `Some(value)` into `Result::Ok(value)` and `None` into `Result::Err(err)`.',
      and: 'Return `None` if `first` is `None`, otherwise return `second`.',
      or: 'Return `first` if it is `Some`, otherwise return `second`.',
      xor: 'Return `Some` if exactly one of `first` or `second` is `Some`, otherwise return `None`.',
      from_bool: 'Construct `Option::Some(value)` when `cond` is `true`, or `Option::None` when `false`.',
      keep_if: 'Keep `opt` unchanged when `keep` is `true`, or turn it into `Option::None` when `false`.',
      flatten: 'Unwrap one layer of nesting from `Option<Option<t>>` into `Option<t>`.',
      zip: 'Combine two `Some` options into `Option::Some((a, b))`, returning `None` if either is `None`.',
      transpose: 'Transpose `Option<Result<t, e>>` into `Result<Option<t>, e>` (`None` becomes `Ok(None)`).',
      map: 'Native (`fn_ptr`): transform a `Some(value)` payload with `f` into `Option::Some(f(value))`, preserving `None`.',
      map_or: 'Native (`fn_ptr`): apply `f` to the `Some` payload, or return `fallback` if `None`.',
      map_or_else: 'Native (`fn_ptr`): apply `f` to the `Some` payload, or lazily compute a fallback via `default_f()` if `None`.',
      filter: 'Native (`fn_ptr`): keep `Some(value)` if `pred(value)` returns `true`, otherwise return `None`.',
      unwrap_or_else: 'Native (`fn_ptr`): return the `Some` payload, or lazily compute a fallback via `f()` if `None`.',
      ok_or_else: 'Native (`fn_ptr`): convert `Some(value)` into `Result::Ok(value)`, or lazily compute `Result::Err(err_f())` if `None`.',
      is_some_and: 'Native (`fn_ptr`): return `true` if `opt` is `Some(value)` and `pred(value)` returns `true`.',
      is_none_or: 'Native (`fn_ptr`): return `true` if `opt` is `None`, or if `opt` is `Some(value)` and `pred(value)` returns `true`.',
      zip_with: 'Native (`fn_ptr`): combine two `Some` payloads with `f(a, b)` into `Option::Some(f(a, b))`, returning `None` if either is `None`.',
      inspect: 'Native (`fn_ptr`): invoke side-effect callback `f(value)` when `Some(value)` and return `opt` unchanged.',
    };
    if (optOps[action]) return optOps[action];
  }

  // 9. Pointers & Addresses (ptr.dew, addr.dew, slice.dew)
  if (modName === 'ptr' || modName === 'addr' || modName === 'slice') {
    const ptrOps = {
      null: `Return a null ${subject} (address \`0\`).`,
      addr: `Return the raw \`USize\` address held by this ${subject}.`,
      cast: `Reinterpret this ${subject} as pointing to another element type without changing its address.`,
      add: `Advance this ${subject} forward by \`count\` elements (or bytes).`,
      sub: `Move this ${subject} backward by \`count\` elements.`,
      offset: `Offset this ${subject} by a signed element displacement.`,
      byte_offset: `Offset this ${subject} by a signed byte displacement.`,
      byte_add: `Advance this ${subject} forward by an unsigned byte count.`,
      byte_sub: `Move this ${subject} backward by an unsigned byte count.`,
      diff: `Compute the signed element distance between two pointers.`,
      align_down: `Round this ${subject} down to the nearest alignment boundary.`,
      align_up: `Round this ${subject} up to the nearest alignment boundary.`,
      is_page_aligned: `Return \`true\` if this ${subject} is aligned to a 4 KiB page boundary.`,
      is_aligned: `Return \`true\` if this ${subject} satisfies the alignment of its target type.`,
      page_offset: `Return the byte offset of this ${subject} within its 4 KiB page.`,
      read: `Read a value from the memory location referenced by this ${subject}.`,
      write: `Write a value to the memory location referenced by this ${subject}.`,
      read_volatile: `Perform a volatile read from the memory location referenced by this ${subject}.`,
      write_volatile: `Perform a volatile write to the memory location referenced by this ${subject}.`,
      read_unaligned: `Read a value from a potentially unaligned memory address.`,
      write_unaligned: `Write a value to a potentially unaligned memory address.`,
      copy: `Copy \`count\` elements between potentially overlapping memory regions.`,
      copy_nonoverlapping: `Copy \`count\` elements between non-overlapping memory regions.`,
      write_bytes: `Fill \`count\` bytes starting at this ${subject} with a repeated byte value.`,
      subrange: `Return a bounds-checked sub-slice covering the requested range.`,
      at: `Return the element at the given index without bounds-check panic (or checked \`Option\`).`,
    };
    if (ptrOps[action]) return `${fn.isUnsafe ? 'Unsafe: ' : ''}${ptrOps[action]}`;
  }

  // 10. Common newtype view/raw bridge methods
  if (action === 'as_bytes' && ns) {
    return `Borrow the underlying \`&Array<U8>\` byte buffer of this ${subject} with zero copies.`;
  }
  if (action === 'as_view' && ns) {
    return `Borrow the contents of this ${subject} as a zero-copy \`StrView\`.`;
  }
  if (action === 'from_raw' && ns) {
    return `Construct a \`${ns}\` directly from its underlying raw storage or scalar value.`;
  }
  if (action === 'as_raw' && ns) {
    return `Extract the underlying raw storage or scalar representation from this ${subject}.`;
  }
  if (action === 'raw' && ns) {
    return `Return the raw underlying integer value of this ${subject}.`;
  }

  // 11. Standard lifecycle / container / utility verbs
  if (action === 'new' || action === 'doc_new') {
    return fn.params.length === 0
      ? `Create a new empty ${subject}.`
      : `Construct a new ${subject} initialized from the provided arguments.`;
  }
  if (action === 'new_seeded') {
    return `Create a new ${subject} initialized with an explicit 64-bit hash/PRNG seed.`;
  }
  if (action === 'default') {
    return `Create a ${subject} initialized with default settings.`;
  }
  if (action === 'empty') {
    return `Create an empty ${subject} with no data or entries.`;
  }
  if (action === 'with_capacity' || action === 'new_with_capacity') {
    return `Create a new ${subject} pre-allocated to hold at least the requested capacity.`;
  }
  if (action === 'init') {
    return `Initialize a ${subject} in place using the supplied backing storage or configuration.`;
  }
  if (action === 'len' || action === 'length' || action === 'count' || action === 'len_bits') {
    return action === 'len_bits'
      ? `Return the total bit capacity of the ${subject}.`
      : `Return the current number of items in the ${subject}.`;
  }
  if (action === 'cap' || action === 'capacity') {
    return `Return the current allocated capacity of the ${subject}.`;
  }
  if (action === 'used') {
    return `Return the number of bytes or slots currently in use in the ${subject}.`;
  }
  if (action === 'remaining') {
    return `Return the remaining free bytes or slots available in the ${subject}.`;
  }
  if (action === 'is_empty') {
    return `Return \`true\` if the ${subject} contains zero items.`;
  }
  if (action === 'clear') {
    return `Remove all items from the ${subject} while retaining its allocated backing storage.`;
  }
  if (action === 'reset') {
    return `Reset the ${subject} back to its initial empty state.`;
  }
  if (action === 'reserve') {
    return `Ensure the ${subject} has capacity for at least the requested additional items.`;
  }
  if (action === 'truncate') {
    return `Shorten the ${subject} to at most the specified length.`;
  }
  if (action === 'close') {
    return `Close the ${subject} and release its underlying OS or host resource.`;
  }
  if (action === 'flush') {
    return `Flush any buffered output in the ${subject} to its underlying sink.`;
  }
  if (action === 'sync' || action === 'datasync') {
    return `Synchronize pending changes on the ${subject} to persistent storage.`;
  }
  if (action === 'reverse') {
    return `Reverse the order of elements in the ${subject} in place.`;
  }
  if (action === 'fill') {
    return `Fill all elements or bits in the ${subject} with the given value.`;
  }
  if (action === 'repeat') {
    return `Append \`count\` copies of a value into the ${subject}.`;
  }
  if (action === 'extend') {
    return `Append all elements from another array onto the end of the ${subject}.`;
  }
  if (action === 'copy' || action === 'copy_range') {
    return `Copy elements from a source array or range into the destination ${subject}.`;
  }
  if (action === 'swap_remove') {
    return `Remove and return the element at \`index\` in \`O(1)\` by swapping in the last element.`;
  }
  if (action === 'compact') {
    return `Compact internal storage of the ${subject} to reclaim unused space from removed entries.`;
  }
  if (action === 'inc' || action === 'inc_slice') {
    return `Increment the numeric counter stored for a key in the ${subject} (inserting if absent) and return the updated value.`;
  }

  // Map / Set / Tree / Collection verbs
  if (action === 'put' || action === 'insert' || action === 'set' || action === 'add' || action.startsWith('insert_')) {
    if (fn.returnType === 'Bool') {
      return `Insert or update an entry in the ${subject}; returns \`true\` if newly inserted or changed.`;
    }
    return `Insert or update a value in the ${subject}.`;
  }
  if (action === 'put_slice' || action === 'insert_slice') {
    return `Insert or update an entry in the ${subject} using a zero-copy byte slice key.`;
  }
  if (action === 'get' || action.startsWith('get_')) {
    if (action === 'get_opt' || action === 'get_slice_opt' || fn.returnType.startsWith('Option<')) {
      return `Look up an entry in the ${subject}, returning \`Some(value)\` if present or \`None\` otherwise.`;
    }
    if (action === 'get_or_insert') {
      return `Return the existing value for a key in the ${subject}, or insert and return the provided default if absent.`;
    }
    if (fn.params.some((p) => p.name === 'fallback' || p.name === 'default_val' || p.name === 'default')) {
      return `Look up an entry in the ${subject}, returning the provided fallback value if absent.`;
    }
    return `Retrieve ${action === 'get' ? 'an item or field' : humanizeTokens(action.slice(4))} from the ${subject}.`;
  }
  if (action === 'contains' || action.startsWith('contains_') || action === 'has' || action.startsWith('may_contain')) {
    return action.startsWith('may_contain')
      ? `Probabilistically test whether the ${subject} may contain the given item (zero false negatives).`
      : `Return \`true\` if the ${subject} contains the specified key or element.`;
  }
  if (action === 'remove' || action.startsWith('remove_') || action === 'delete') {
    return `Remove ${action === 'remove' || action === 'delete' ? 'the specified entry' : humanizeTokens(action.slice(7))} from the ${subject}${fn.returnType === 'Bool' ? ', returning `true` if it was present' : ''}.`;
  }
  if (action === 'keys') return `Append all keys currently stored in the ${subject} into the destination array.`;
  if (action === 'values') return `Append all values currently stored in the ${subject} into the destination array.`;
  if (action === 'to_array') return `Copy all elements from the ${subject} into the destination array.`;
  if (action === 'push' || action === 'push_back' || action === 'push_front' || action.startsWith('push_')) {
    const end = action === 'push_front' ? 'front' : 'back';
    return `Push a value onto the ${end} of the ${subject}.`;
  }
  if (action === 'pop' || action === 'pop_back' || action === 'pop_front' || action === 'pop_min' || action === 'pop_max' || action.startsWith('pop_')) {
    const what = action.includes('min') ? 'minimum element' : action.includes('max') ? 'maximum element' : action.includes('front') ? 'front element' : 'top/back element';
    return `Remove and return the ${what} of the ${subject}.`;
  }
  if (action === 'peek' || action.startsWith('peek_')) {
    const what = action.includes('front') ? 'front element' : action.includes('back') ? 'back element' : 'next element or byte';
    return `Inspect the ${what} of the ${subject} without consuming or removing it.`;
  }
  if (action === 'min') return `Return the minimum key or element in the ${subject}.`;
  if (action === 'max') return `Return the maximum key or element in the ${subject}.`;
  if (action === 'lower_bound') return `Find the first key or position in the ${subject} greater than or equal to the target.`;
  if (action === 'upper_bound') return `Find the first key or position in the ${subject} strictly greater than the target.`;
  if (action === 'test') return `Return \`true\` if the specified bit is set in the ${subject}.`;
  if (action === 'toggle') return `Flip (invert) the specified bit in the ${subject}.`;
  if (action === 'union' || action === 'or') return `Combine two ${subject} instances with bitwise/set OR (union).`;
  if (action === 'and' || action === 'intersect') return `Combine two ${subject} instances with bitwise/set AND (intersection).`;
  if (action === 'xor') return `Combine two ${subject} instances with bitwise/set XOR (symmetric difference).`;
  if (action === 'and_not') return `Compute the set difference (\`a & ~b\`) on the ${subject}.`;
  if (action === 'intersects') return `Return \`true\` if the two ${subject} instances share at least one set bit.`;
  if (action.startsWith('index_')) return `Return the zero-based index of the first matching element in the ${subject}, or \`None\` if not found.`;

  // Parsing / Formatting / Encoding / Decoding / Document nodes
  if (action.startsWith('parse')) {
    const extra = action.length > 5 ? ` (${humanizeTokens(action.slice(6))})` : '';
    return `Parse ${subject} input${extra}.`;
  }
  if (action.startsWith('format')) {
    const extra = action.length > 6 ? ` (${humanizeTokens(action.slice(7))})` : '';
    return `Format ${subject} value${extra} into the output buffer.`;
  }
  if (action.startsWith('encode')) {
    const extra = action.length > 6 ? ` (${humanizeTokens(action.slice(7))})` : '';
    return `Encode input bytes using ${subject}${extra} and append to the destination buffer.`;
  }
  if (action.startsWith('decode')) {
    const extra = action.length > 6 ? ` (${humanizeTokens(action.slice(7))})` : '';
    return `Decode ${subject}${extra} data and append the result to the destination buffer.`;
  }
  if (action.startsWith('compress')) return `Compress input bytes with ${subject} and append the compressed stream to the destination buffer.`;
  if (action.startsWith('decompress')) return `Decompress a ${subject} stream into the destination buffer.`;
  if (action === 'root') return `Return the root node index of the parsed ${subject}.`;
  if (action === 'error_code') return `Return the parser error code stored in the ${subject} (\`0\` if valid).`;
  if (action === 'error_pos') return `Return the byte offset of the parse error recorded in the ${subject}.`;
  if (action === 'node_count') return `Return the total number of parsed nodes stored in the ${subject}.`;
  if (action === 'node_kind') return `Return the kind tag of the node at the given index in the ${subject}.`;
  if (action === 'first_child') return `Return the first child node index of a container node in the ${subject}.`;
  if (action === 'next_sibling') return `Return the next sibling node index in the ${subject}.`;
  if (action === 'map_get' || action === 'table_get') return `Look up a child entry by key inside a mapping/table node of the ${subject}.`;
  if (action === 'seq_get') return `Look up an element by zero-based index inside a sequence node of the ${subject}.`;
  if (action === 'path_get') return `Resolve a dotted key path inside the ${subject}.`;
  if (action === 'align') return `Pad the ${subject} with zero bytes up to the next power-of-two byte alignment.`;
  if (action.startsWith('try_read_')) return `Attempt to read ${humanizeTokens(action.slice(9))} from the ${subject}, returning \`None\` if insufficient bytes remain.`;
  if (action.startsWith('try_')) return `Attempt to ${humanizeTokens(action.slice(4))} on the ${subject} without trapping or blocking.`;

  if (action.startsWith('is_')) {
    return `Return \`true\` if the ${subject} is ${humanizeTokens(action.slice(3))}.`;
  }
  if (action.startsWith('has_')) {
    return `Return \`true\` if the ${subject} has ${humanizeTokens(action.slice(4))}.`;
  }
  if (action.startsWith('as_')) {
    return `Convert or view the ${subject} as ${humanizeTokens(action.slice(3))}.`;
  }
  if (action.startsWith('to_')) {
    return `Convert the ${subject} into ${humanizeTokens(action.slice(3))}.`;
  }
  if (action.startsWith('from_')) {
    return `Construct a ${subject} from ${humanizeTokens(action.slice(5))}.`;
  }
  if (action.startsWith('with_')) {
    return `Return a ${subject} configured with ${humanizeTokens(action.slice(5))}.`;
  }
  if (action.startsWith('write_')) return `Write ${humanizeTokens(action.slice(6))} using the ${subject}.`;
  if (action.startsWith('read_')) return `Read ${humanizeTokens(action.slice(5))} from the ${subject}.`;
  if (action.startsWith('append_')) return `Append ${humanizeTokens(action.slice(7))} to the destination buffer.`;
  if (action.startsWith('patch_')) return `Overwrite ${humanizeTokens(action.slice(6))} at a previously written byte offset in the ${subject}.`;
  if (action.startsWith('find_') || action === 'find') {
    const what = action.length > 5 ? humanizeTokens(action.slice(5)) : 'a match';
    return `Search the ${subject} for ${what}.`;
  }
  if (action.startsWith('rfind')) return `Search backward from the end of the ${subject} for the last matching byte or slice.`;
  if (action.startsWith('starts_with')) return `Return \`true\` if the ${subject} starts with the specified prefix.`;
  if (action.startsWith('ends_with')) return `Return \`true\` if the ${subject} ends with the specified suffix.`;
  if (action.startsWith('strip_prefix')) return `Strip a matching leading prefix from the ${subject} if present.`;
  if (action.startsWith('strip_suffix')) return `Strip a matching trailing suffix from the ${subject} if present.`;
  if (action.startsWith('trim')) {
    const side = action.includes('start') || action.includes('left') ? 'leading' : action.includes('end') || action.includes('right') ? 'trailing' : 'leading and trailing';
    return `Trim ${side} ASCII whitespace from the ${subject}.`;
  }
  if (action.startsWith('split')) return `Split the ${subject} on the given delimiter.`;
  if (action.startsWith('replace')) return `Replace matching occurrences in the ${subject}.`;
  if (action.startsWith('sort')) return `Sort elements in ascending order in place (${humanizeTokens(fn.shortName)}).`;
  if (action.startsWith('binary_search')) return `Perform a binary search over a sorted array and return its position or insertion index.`;
  if (action.startsWith('compare') || action === 'cmp') return `Compare two ${subject} values and return their ordering.`;
  if (action.startsWith('equal') || action === 'eq' || action.startsWith('eq_')) return `Return \`true\` if the two ${subject} values are equal${action.includes('ci') ? ' (ASCII case-insensitive)' : ''}.`;
  if (action.startsWith('fetch_')) return `Atomically perform \`${action.replace(/_/g, ' ')}\` on the ${subject} with the given memory ordering and return the previous value.`;
  if (action.startsWith('compare_exchange')) return `Atomically compare the ${subject} against an expected value and swap in a new value if equal.`;
  if (action === 'load') return `Atomically load the current value of the ${subject} with the specified memory ordering.`;
  if (action === 'store') return `Atomically store a new value into the ${subject} with the specified memory ordering.`;
  if (action === 'swap') return `Atomically replace the value in the ${subject} and return the previous value.`;
  if (action === 'lock' || action === 'read_lock' || action === 'write_lock') return `Spin until acquiring the ${action.replace(/_/g, ' ')} on the ${subject}.`;
  if (action === 'unlock' || action === 'read_unlock' || action === 'write_unlock') return `Release the held ${action.replace(/_/g, ' ')} on the ${subject}.`;
  if (action === 'update' || action.startsWith('update_')) return `Feed additional input bytes into the incremental ${subject}.`;
  if (action === 'final' || action === 'finish' || action === 'finalize' || action === 'digest') return `Finalize the ${subject} and produce the resulting output or digest.`;
  if (action === 'alloc' || action === 'alloc_typed' || action === 'allocate') return `Allocate memory from the ${subject} using caller-supplied backing storage.`;
  if (action === 'free' || action === 'dealloc') return `Return a previously allocated block or object back to the ${subject}.`;
  if (action === 'next' || action.startsWith('next_')) return `Advance or query the next ${action === 'next' ? 'item' : humanizeTokens(action.slice(5))} from the ${subject}.`;
  if (action.startsWith('resolve_')) return `Resolve ${humanizeTokens(action.slice(8))} using ${subject}.`;
  if (action.startsWith('open_') || action === 'open') return `Open ${action === 'open' ? 'a resource' : humanizeTokens(action.slice(5))} via the ${subject}.`;
  if (action.startsWith('connect')) return `Establish a network/TLS connection via ${subject}.`;
  if (action.startsWith('bind')) return `Bind a local listening or datagram socket address via ${subject}.`;
  if (action.startsWith('listen')) return `Start listening for incoming TCP connections on the ${subject}.`;
  if (action.startsWith('accept')) return `Accept the next incoming client connection on the ${subject}.`;
  if (action.startsWith('send')) return `Transmit bytes or a datagram over the ${subject}.`;
  if (action.startsWith('recv')) return `Receive bytes or a datagram from the ${subject}.`;
  if (action.startsWith('shutdown')) return `Shut down the read, write, or both halves of the ${subject}.`;
  if (action === 'unwrap' || action.startsWith('unwrap_')) return `Extract the inner value from the ${subject}${action.includes('or') ? ', falling back to a default if absent/err' : ' (traps if empty/err)'}.`;
  if (action === 'expect') return `Extract the inner value from the ${subject}, trapping if absent or error.`;
  if (action === 'and_then') return `Chain a fallible transformation over the ${subject}.`;
  if (action === 'or_else') return `Provide a fallback value or recovery computation if the ${subject} is empty or an error.`;
  if (action === 'map') return `Transform the inner value of the ${subject} with a function pointer.`;
  if (action === 'buffered') return `Return the number of currently buffered bytes in the ${subject}.`;
  if (action === 'total') return `Return the cumulative number of bytes processed by the ${subject}.`;
  if (action === 'err') return `Return the last recorded error state of the ${subject}, if any.`;
  if (action === 'clear_err') return `Clear any sticky error state on the ${subject}.`;
  if (action === 'set_limit') return `Configure a maximum byte limit on the ${subject}.`;
  if (modName === 'crypto' && (action === 'str' || action === 'slice' || action === 'hex' || action === 'hex_str')) {
    const kind = action.includes('hex') ? 'hexadecimal digest' : 'digest/checksum';
    const srcKind = action.includes('str') ? 'a UTF-8 string' : 'a byte slice';
    return `Compute the ${subject} ${kind} over ${srcKind}.`;
  }
  if (action === 'string' || action === 'slice') {
    if (modName === 'trie' && prefix === 'intern') return `Intern a ${action === 'slice' ? 'byte slice' : 'string'} in the string interner and return its dense \`U32\` symbol ID.`;
  }
  if (action === 'lookup' || action === 'lookup_slice') return `Look up an entry in the ${subject} without inserting it.`;
  if (action === 'resolve') return `Resolve an ID or path via the ${subject}.`;

  // Natural English fallback based on return type and humanized action
  const cleanAction = humanizeTokens(action);
  const unsafePrefix = fn.isUnsafe ? 'Unsafe: ' : '';
  const verb = fn.returnType === 'Bool'
    ? 'Check'
    : fn.returnType === 'Unit'
      ? 'Execute'
      : 'Compute or retrieve';
  const sectionCtx = fn.section && fn.section.length <= 60 ? ` (${fn.section})` : '';
  return `${unsafePrefix}${verb} ${cleanAction} for ${subject}${sectionCtx}.`;
}

function describeParam(param, fn, modName) {
  const { name, type } = param;
  const low = name.toLowerCase();

  // Nominal handle / self receiver
  if (fn.namespace && (low === 'self' || low === 'h' || low === 'handle' || type === fn.namespace || type === `&${fn.namespace}`)) {
    const noun = HANDLE_NOUNS[fn.namespace] || `\`${fn.namespace}\``;
    if (type.startsWith('&')) return `Borrowed reference to the ${noun}.`;
    return `Target ${noun}.`;
  }

  // Common exact parameter names
  const exactMap = {
    out: type.startsWith('&Array<') ? 'Borrowed output buffer where results are appended.' : 'Output destination.',
    output: type.startsWith('&Array<') ? 'Borrowed output buffer where results are appended.' : 'Output destination.',
    dst: type.startsWith('&Array<') ? 'Borrowed destination buffer receiving written data.' : 'Destination target or pointer.',
    dest: type.startsWith('&Array<') ? 'Borrowed destination buffer receiving written data.' : 'Destination target.',
    src: type === 'StrView' ? 'Zero-copy input string or byte view.' : type.startsWith('&Array<') ? 'Borrowed source input buffer.' : 'Source input value.',
    input: type === 'StrView' ? 'Zero-copy input string or byte view.' : 'Input data buffer or value.',
    buf: type.startsWith('&Array<') ? 'Borrowed byte buffer.' : type === 'StrView' ? 'Zero-copy view of input bytes.' : 'Byte buffer.',
    bytes: type === 'StrView' ? 'Zero-copy byte or string view.' : type.startsWith('&Array<') ? 'Borrowed byte array.' : 'Byte sequence.',
    data: type === 'StrView' ? 'Zero-copy input data view.' : type.startsWith('&Array<') ? 'Borrowed data buffer.' : 'Input data.',
    text: type === 'StrView' ? 'Zero-copy UTF-8 text view.' : 'UTF-8 string input.',
    s: type === 'StrView' ? 'Zero-copy string or byte view.' : type === 'String' ? 'UTF-8 string input.' : 'Input value.',
    str: type === 'StrView' ? 'Zero-copy string view.' : 'UTF-8 string input.',
    path: 'Filesystem path.',
    dir: 'Open capability directory handle (`Dir`).',
    file: 'Open `File` handle.',
    fd: 'Numeric file or socket descriptor.',
    start: 'Inclusive start byte or element index.',
    first: 'Inclusive start byte or element index.',
    end: 'Exclusive end byte or element index.',
    offset: 'Byte or element offset.',
    off: 'Byte or element offset.',
    pos: 'Current byte or element cursor position.',
    idx: 'Zero-based element index.',
    index: 'Zero-based element index.',
    len: 'Number of bytes or elements.',
    length: 'Number of bytes or elements.',
    count: 'Number of elements or iterations.',
    limit: 'Maximum number of bytes or items to process.',
    max_len: 'Maximum byte or element length allowed.',
    cap: 'Requested capacity (number of elements or bytes).',
    capacity: 'Requested capacity (number of elements or bytes).',
    additional: 'Minimum number of additional items to reserve space for.',
    new_len: 'Target length after truncation or resize.',
    key: 'Lookup or insertion key.',
    value: 'Value to store, write, or process.',
    val: 'Value to store, write, or process.',
    v: 'Input value.',
    fallback: 'Default value returned when the requested item is absent.',
    default_val: 'Default value returned when the requested item is absent.',
    needle: 'Byte or subsequence to search for.',
    hay: 'Input buffer to search within.',
    haystack: 'Input buffer to search within.',
    prefix: 'Leading prefix to match or strip.',
    suffix: 'Trailing suffix to match or strip.',
    delim: 'Delimiter byte or sequence.',
    delimiter: 'Delimiter byte or sequence.',
    sep: 'Separator byte or sequence.',
    pattern: 'Pattern string or compiled matcher.',
    pat: 'Pattern string or byte sequence.',
    byte: 'Single unsigned 8-bit byte (`U8`).',
    ch: 'Single character or byte value.',
    c: 'Single character, byte, or scalar operand.',
    bit: 'Zero-based bit index.',
    seed: 'Initial 64-bit PRNG or hash seed.',
    state: 'Borrowed mutable state storage.',
    map: 'Borrowed hash map or B-tree map backing storage.',
    set: 'Borrowed set backing storage.',
    arr: 'Borrowed growable array.',
    xs: 'Borrowed growable array.',
    items: 'Borrowed array of items.',
    tokens: 'Borrowed JSON token tape (`Array<U32>`, 3 words per token).',
    nodes: 'Borrowed flat node-table buffer.',
    doc: 'Borrowed parsed document handle or backing table.',
    reader: 'Borrowed buffered `Reader`.',
    writer: 'Borrowed buffered `Writer`.',
    stream: 'Active network or TLS stream handle.',
    listener: 'Listening `TcpListener` handle.',
    sock: 'Socket handle.',
    host: 'Hostname or IP address string.',
    port: 'TCP/UDP port number (`0` for ephemeral OS-assigned port).',
    addr: 'Target address (`SocketAddr`, `IpAddr`, or raw memory address).',
    method: 'HTTP request method (e.g. `"GET"`, `"POST"`).',
    url: 'Target URL string or byte slice.',
    headers: 'HTTP header lines buffer.',
    body: 'Request or response body bytes.',
    name: 'Identifier, flag, header, or entry name.',
    flags: 'Bitmask or option flags.',
    mode: 'POSIX permission bits or operating mode.',
    order: 'Atomic memory ordering constant (Relaxed/Acquire/Release/AcqRel/SeqCst).',
    ordering: 'Atomic memory ordering constant.',
    expected: 'Expected current value for compare-and-exchange.',
    desired: 'New value to store if compare-and-exchange succeeds.',
    lo: 'Inclusive lower bound (or low 32-bit half).',
    hi: 'Inclusive upper bound (or high 32-bit half).',
    min_val: 'Minimum inclusive bound.',
    max_val: 'Maximum inclusive bound.',
    x: modName === 'math' ? 'Primary floating-point or integer operand.' : 'First operand or coordinate.',
    y: modName === 'math' ? 'Secondary floating-point operand.' : 'Second operand or coordinate.',
    a: 'First operand or input.',
    b: 'Second operand or input.',
    left: 'Left-hand operand for comparison.',
    right: 'Right-hand operand for comparison.',
    p: type.includes('Ptr') || type.includes('NonNull') ? 'Typed native pointer.' : 'Input value or probability.',
    n: 'Element count, shift amount, or numeric operand.',
    width: 'Minimum formatted output width.',
    pad: 'Padding byte.',
    radix: 'Numeric base (`2..36`).',
    precision: 'Decimal digits or clock precision.',
    timeout_ms: 'Timeout duration in milliseconds.',
    whence: 'Seek origin (`0` = start, `1` = current, `2` = end).',
    mem: 'WebAssembly linear memory index (Facet ABI).',
  };

  if (exactMap[low]) return exactMap[low];

  // Pattern-based parameter descriptions
  if (low.endsWith('_ptr')) return `Byte offset pointer in linear memory for ${humanizeTokens(low.slice(0, -4))}.`;
  if (low.endsWith('_len')) return `Byte or element length of ${humanizeTokens(low.slice(0, -4))}.`;
  if (low.endsWith('_start')) return `Inclusive start index of ${humanizeTokens(low.slice(0, -6))}.`;
  if (low.endsWith('_end')) return `Exclusive end index of ${humanizeTokens(low.slice(0, -4))}.`;
  if (low.endsWith('_off') || low.endsWith('_offset')) return `Byte offset for ${humanizeTokens(low.replace(/_(off|offset)$/, ''))}.`;
  if (low.endsWith('_out') || low.startsWith('out_')) return `Borrowed destination buffer for ${humanizeTokens(low.replace(/^out_|_out$/, ''))}.`;
  if (low.endsWith('_buf')) return `Byte buffer for ${humanizeTokens(low.slice(0, -4))}.`;
  if (low.endsWith('_handle') || low.endsWith('_id')) return `Handle or identifier for ${humanizeTokens(low.replace(/_(handle|id)$/, ''))}.`;
  if (type === 'StrView') return `Zero-copy string or byte view (${humanizeTokens(low)}).`;
  if (type.startsWith('&Array<')) return `Borrowed mutable \`${type.slice(1)}\` (${humanizeTokens(low)}).`;
  if (type.startsWith('&')) return `Borrowed checked reference to \`${type.slice(1)}\` (${humanizeTokens(low)}).`;
  if (type.startsWith('fn(')) return `Function pointer callback (\`${type}\`).`;
  return `\`${type}\` parameter (${humanizeTokens(low)}).`;
}

function describeReturn(fn, modName) {
  const ret = fn.returnType;
  if (ret === 'Unit') return 'No return value (`Unit`).';
  if (ret === 'Bool') {
    if (
      fn.shortName.startsWith('is_') ||
      fn.shortName.startsWith('has_') ||
      fn.shortName.startsWith('contains') ||
      fn.shortName.startsWith('option_is_')
    ) {
      return '`true` if the condition holds, `false` otherwise.';
    }
    return '`true` on success or match, `false` otherwise.';
  }
  if (ret.startsWith('Option<')) {
    const inner = ret.slice(7, -1);
    return `\`Some(${inner})\` on success or when found, or \`None\` otherwise.`;
  }
  if (ret.startsWith('Result<')) {
    const parts = splitTopLevelCommas(ret.slice(7, -1));
    if (parts.length === 2) {
      return `\`Ok(${parts[0]})\` on success, or \`Err(${parts[1]})\` on failure.`;
    }
    return `\`${ret}\` indicating success or error.`;
  }
  if (modName === 'wasi' || modName === 'facet') {
    return 'WASI/Facet errno status code (`0` = `ESUCCESS`).';
  }
  if (ret === 'U32' && (fn.shortName.includes('append') || fn.shortName.includes('write') || fn.shortName.includes('format') || fn.shortName.includes('push'))) {
    return 'Resulting buffer length or number of bytes written (`U32`).';
  }
  if (ret === 'I32' && (fn.shortName.includes('compare') || fn.shortName.includes('cmp'))) {
    return 'Negative if less, `0` if equal, positive if greater (`I32`).';
  }
  return `Returns \`${ret}\`.`;
}

function describeType(t, modName) {
  if (t.docComment && t.docComment.length >= 10) {
    return /[.!?]$/.test(t.docComment) ? t.docComment : `${t.docComment}.`;
  }
  if (t.kind === 'opaque-enum') {
    if (t.definition && /Array<[^>]+>/.test(t.definition)) {
      return `Opaque thin newtype enum in \`stdlib/${modName}.dew\` wrapping owned array storage with zero runtime tag overhead and dot-call methods.`;
    }
    return `Opaque thin newtype enum in \`stdlib/${modName}.dew\` with zero runtime tag overhead.`;
  }
  if (t.kind === 'type') {
    return `Transparent type alias for \`${t.aliasTarget || 'underlying storage'}\` (use \`${t.name}::method(...)\` qualification where available).`;
  }
  if (t.kind === 'struct') {
    return `Value struct with ${t.members.length} field${t.members.length === 1 ? '' : 's'} defined in \`stdlib/${modName}.dew\`.`;
  }
  return `Tagged enum with ${t.members.length} variant${t.members.length === 1 ? '' : 's'} defined in \`stdlib/${modName}.dew\`.`;
}

function describeConst(c, modName) {
  if (c.docComment && c.docComment.length >= 8) {
    return /[.!?]$/.test(c.docComment) ? c.docComment : `${c.docComment}.`;
  }
  return `Constant \`${c.name}\` (\`${c.type}\` = \`${c.value}\`) in \`stdlib/${modName}.dew\`.`;
}

function makeSlugId(prefix, name, used) {
  const base = `${prefix}-${name.toLowerCase().replace(/::/g, '-').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}`;
  if (!used.has(base)) {
    used.add(base);
    return base;
  }
  let n = 2;
  while (used.has(`${base}-${n}`)) n++;
  const unique = `${base}-${n}`;
  used.add(unique);
  return unique;
}

// ============================================================================
// Main build
// ============================================================================

let cachedPayload = null;

export function buildStdlibDocs() {
  if (cachedPayload) return cachedPayload;

  const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf-8'));
  const moduleNames = Object.keys(manifest.modules).sort();

  const modules = [];
  let totalFunctions = 0;
  let totalTypes = 0;
  let totalConstants = 0;

  for (const modName of moduleNames) {
    const mInfo = manifest.modules[modName];
    const filePath = path.join(stdlibDir, `${modName}.dew`);
    const parsed = parseDewFile(filePath);
    const dedupedFns = deduplicateFeatureFns(parsed.functions);

    // Build map for delegation inheritance
    const fnByName = new Map();
    const knownNames = new Set(dedupedFns.map((f) => f.name));
    for (const f of dedupedFns) fnByName.set(f.name, f);

    // First pass: generate base descriptions
    const baseDesc = new Map();
    for (const f of dedupedFns) {
      baseDesc.set(f.name, describeFunction(modName, f));
    }

    // Second pass: let thin Type:: wrappers inherit rich descriptions from target
    const usedIds = new Set();
    const finalFunctions = dedupedFns.map((f) => {
      let description = baseDesc.get(f.name);
      if (!f.docComment) {
        const target = findDelegatedTarget(f.bodyText, f.name, knownNames);
        if (target && fnByName.has(target)) {
          const targetFn = fnByName.get(target);
          if (targetFn.docComment && targetFn.docComment.length >= 12) {
            description = targetFn.docComment.endsWith('.') ? targetFn.docComment : `${targetFn.docComment}.`;
          }
        }
      }

      const params = f.params.map((p) => ({
        name: p.name,
        type: p.type,
        description: describeParam(p, f, modName),
      }));

      return {
        id: makeSlugId('fn', f.name, usedIds),
        name: f.name,
        namespace: f.namespace,
        shortName: f.shortName,
        typeParams: f.typeParams,
        params,
        returnType: f.returnType,
        returnDescription: describeReturn(f, modName),
        signature: f.signature,
        description,
        example: buildFunctionExample(modName, f),
        isUnsafe: f.isUnsafe,
        isRecursive: f.isRecursive,
        externAbi: f.externAbi,
        externSymbol: f.externSymbol,
        featureGate: f.featureGate,
        section: f.section,
        line: f.line,
      };
    });

    const finalTypes = parsed.types.map((t) => ({
      id: makeSlugId('type', t.name, usedIds),
      name: t.name,
      kind: t.kind,
      typeParams: t.typeParams,
      definition: t.definition,
      description: describeType(t, modName),
      line: t.line,
    }));

    const finalConstants = parsed.constants.map((c) => ({
      id: makeSlugId('const', c.name, usedIds),
      name: c.name,
      type: c.type,
      value: c.value,
      description: describeConst(c, modName),
      line: c.line,
    }));

    const meta = MODULE_META[modName] || {
      category: 'Core Types & Utilities',
      summary: parsed.headerComment || `Standard library module \`stdlib/${modName}.dew\`.`,
      details: parsed.headerComment || `Dew standard library module \`stdlib/${modName}.dew\`.`,
    };

    totalFunctions += finalFunctions.length;
    totalTypes += finalTypes.length;
    totalConstants += finalConstants.length;

    modules.push({
      name: modName,
      slug: `stdlib/${modName}`,
      filename: `stdlib/${modName}.dew`,
      category: meta.category,
      auto: Boolean(mInfo.auto),
      deps: mInfo.deps || [],
      summary: meta.summary,
      details: meta.details,
      types: finalTypes,
      constants: finalConstants,
      functions: finalFunctions,
    });
  }

  cachedPayload = {
    generatedFrom: 'stdlib/*.dew',
    moduleCount: modules.length,
    totalFunctions,
    totalTypes,
    totalConstants,
    categories: STDLIB_CATEGORY_ORDER,
    modules,
  };
  return cachedPayload;
}

if (process.argv[1] && path.resolve(process.argv[1]) === __filename) {
  const payload = buildStdlibDocs();
  fs.writeFileSync(outPath, JSON.stringify(payload, null, 2) + '\n', 'utf-8');
  console.log(
    `[generate-stdlib-docs] generated ${payload.moduleCount} modules (${payload.totalFunctions} functions, ${payload.totalTypes} types, ${payload.totalConstants} constants) -> ${path.relative(websiteRoot, outPath)}`,
  );
}
