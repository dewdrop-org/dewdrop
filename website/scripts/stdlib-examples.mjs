/**
 * Generates realistic, type-exact, idiomatic Dew usage snippets for
 * every public function and method across all 74 standard library modules.
 *
 * Guidelines enforced across all generated snippets:
 *   - Uses real Dew 0.5.0 syntax: unary `&T`, `b'x'` byte char literals,
 *     `StrView`, dot-call methods on concrete structs/enums/opaque newtypes,
 *     qualified `Type::method(...)` for static namespaces & transparent aliases,
 *     method-position turbofish (`Ptr::from_addr::<U32>(...)`), `match` for
 *     fallible `Option`/`Result` values, and `unsafe { ... }` for `unsafe fn`.
 *   - Pre-populates receivers and input buffers with realistic domain data
 *     (JSON, YAML, TOML, CSV, SemVer, UUID, URL, paths, math angles, etc.)
 *     and includes follow-up usage on constructors so every snippet represents
 *     actual, meaningful usage.
 */

const STATIC_OR_ALIAS_NAMESPACES = new Set([
  'Array',
  'String',
  'Option',
  'Result',
  'F64',
  'F32',
  'Math',
  'Base64',
  'Hex',
  'Crypto',
  'Platform',
  'Stats',
  'Diff',
  'Glob',
  'Files',
  'Env',
  'Args',
  'Path',
  'Url',
  'Http',
  'Deflate',
  'Zlib',
  'Gzip',
  'Fmt',
  'Utf8',
  'Swar32',
  'Swar64',
]);

function baseTypeName(ty) {
  return ty.replace(/^&/, '').replace(/<.*>$/, '').trim();
}

function usesDotCall(fn) {
  if (!fn.namespace) return false;
  if (STATIC_OR_ALIAS_NAMESPACES.has(fn.namespace)) return false;
  if (fn.params.length === 0) return false;
  const firstBase = baseTypeName(fn.params[0].type);
  if (firstBase !== fn.namespace) return false;
  if (fn.params[0].type.startsWith('Ptr<') || fn.params[0].type.startsWith('MutPtr<')) {
    return false;
  }
  return true;
}

function sampleStringFor(modName, fn, paramName) {
  const fnLow = fn.shortName.toLowerCase();
  const pLow = paramName.toLowerCase();

  if (modName === 'flags') {
    if (pLow === 'program' || pLow === 'prog') return '"greet"';
    if (pLow === 'description' || pLow === 'desc') return '"Echo a greeting to stdout."';
    if (pLow === 'alias') return '"out"';
    if (pLow === 'help') {
      if (fnLow.includes('bool')) return '"Enable verbose logging"';
      if (fnLow.includes('u32')) return '"Worker thread count"';
      if (fnLow.includes('i64')) return '"Initial byte offset"';
      return '"Output file path"';
    }
    if (pLow === 'name') {
      if (fnLow.includes('bool')) return '"verbose"';
      if (fnLow.includes('u32')) return '"jobs"';
      if (fnLow.includes('i64')) return '"offset"';
      return '"output"';
    }
    if (pLow === 'usage' || pLow === 'args_hint') return '"[OPTIONS] <FILE>"';
    if (pLow === 'arg') return '"--verbose"';
  }

  if (pLow === 'prefix') return '"dew_"';
  if (pLow === 'suffix' || pLow === 'ext') return '".dew"';
  if (pLow === 'needle' || pLow === 'substr' || pLow === 'sub') return '"dew"';
  if (pLow === 'sep' || pLow === 'delim' || pLow === 'delimiter') return '","';
  if (pLow === 'replacement' || pLow === 'rep') return '"drop"';
  if (pLow === 'host' || pLow === 'hostname') return modName === 'tls' ? '"example.com"' : '"127.0.0.1"';
  if (pLow === 'method') return '"GET"';
  if (pLow === 'header' || pLow === 'header_name') return '"Content-Type"';
  if (pLow === 'program' || pLow === 'prog') return '"myapp"';
  if (pLow === 'description' || pLow === 'desc' || pLow === 'help') return '"Process input files."';
  if (pLow === 'usage' || pLow === 'args_hint') return '"[OPTIONS] <FILE>"';
  if (pLow === 'arg') return '"--verbose"';
  if (pLow === 'msg' || pLow === 'message') return '"server listening"';
  if (pLow === 'ca_path') return '"/etc/ssl/certs/ca-certificates.crt"';
  if (pLow === 'alpn') return '"http/1.1"';
  if (pLow === 'context') return '"dewdrop-v1-key"';
  if (pLow === 'salt') return '"random-salt-16b!"';
  if (pLow === 'password' || pLow === 'pass') return '"correct-horse-battery"';
  if (pLow === 'template' || pLow === 'tmpl') return '"Hello, {}!"';

  switch (modName) {
    case 'semver':
      if (pLow === 'range' || pLow === 'spec' || fnLow.includes('range') || fnLow.includes('satisfies') || fnLow.includes('match')) {
        return '"^1.2.0"';
      }
      return pLow === 'b' || pLow === 'right' ? '"1.5.0"' : '"1.4.2-beta.1"';
    case 'uuid':
      return '"550e8400-e29b-41d4-a716-446655440000"';
    case 'url':
      if (pLow === 'key' || pLow === 'name') return '"page"';
      if (pLow === 'val' || pLow === 'value') return '"stdlib"';
      if (fnLow.includes('decode')) return '"hello%20dew%21"';
      if (fnLow.includes('encode')) return '"hello dew!"';
      return '"https://dewdrop.sh/docs?page=stdlib#bytes"';
    case 'http':
      if (pLow === 'url') return '"http://127.0.0.1:8080/health"';
      if (pLow === 'location' || pLow === 'loc') return '"/v2/status"';
      if (pLow === 'path' || pLow === 'target') return '"/api/status"';
      if (pLow === 'headers') return '"Host: example.com\\r\\n"';
      return '"HTTP/1.1 200 OK\\r\\nContent-Length: 2\\r\\n\\r\\nok"';
    case 'tls':
      if (pLow === 'url') return '"https://example.com/"';
      if (pLow === 'path') return '"/"';
      return '"example.com"';
    case 'json':
      if (pLow === 'key' || pLow === 'name') return '"port"';
      if (pLow === 'val' || pLow === 'value' || fnLow.includes('quote') || fnLow.includes('write_str')) return '"dewdrop"';
      return '"{\\"name\\":\\"dew\\",\\"port\\":8080}"';
    case 'yaml':
      if (pLow === 'key' || pLow === 'name') return '"host"';
      if (fnLow.includes('write_str') || fnLow.includes('write_val')) return '"localhost"';
      return '"host: localhost\\nport: 8080\\n"';
    case 'toml':
      if (pLow === 'path') return '"server.host"';
      if (pLow === 'key' || pLow === 'name') return '"host"';
      if (fnLow.includes('write_str') || fnLow.includes('write_val')) return '"localhost"';
      return '"[server]\\nhost = \\"localhost\\"\\nport = 8080\\n"';
    case 'csv':
      if (fnLow.includes('write') || pLow === 'field') return '"hello, world"';
      return '"name,score\\nadele,98\\n"';
    case 'glob':
      return pLow === 'pat' || pLow === 'pattern' ? '"src/**/*.dew"' : '"src/main.dew"';
    case 'regex':
      return pLow === 'pat' || pLow === 'pattern' ? '"[a-z]+-[0-9]+"' : '"item-42"';
    case 'path':
      if (pLow === 'b' || pLow === 'child' || pLow === 'segment' || pLow === 'part') return '"main.dew"';
      return '"src/main.dew"';
    case 'fs':
    case 'files':
      if (pLow === 'dst' || pLow === 'new_path' || pLow === 'to') return '"backup.txt"';
      if (pLow === 'dir' || fnLow.includes('dir')) return '"out_dir"';
      return '"notes.txt"';
    case 'process':
      if (pLow === 'exe' || pLow === 'cmd' || pLow === 'program') return '"echo"';
      if (pLow === 'cwd' || pLow === 'dir') return '"/tmp"';
      return '"hello"';
    case 'env':
      return '"HOME"';
    case 'base64':
      return fnLow.includes('decode') ? '"aGVsbG8gZGV3"' : '"hello dew"';
    case 'hex':
      return fnLow.includes('decode') ? '"646577"' : '"dew"';
    case 'time':
      return '"2026-12-14T12:00:00Z"';
    case 'numbers':
      if (fnLow.includes('f64') || fnLow.includes('f32')) return '"3.14159"';
      if (fnLow.includes('hex')) return '"2a"';
      if (fnLow.includes('bin')) return '"101010"';
      return fnLow.includes('i') ? '"-42"' : '"42"';
    case 'diff':
      return pLow === 'b' || pLow === 'right' || pLow === 'dst' ? '"alpha\\nbeta\\ndelta\\n"' : '"alpha\\nbeta\\ngamma\\n"';
    case 'sockets':
    case 'net':
      if (fnLow.includes('socket_addr')) return '"127.0.0.1:8080"';
      return '"127.0.0.1"';
    case 'log':
      if (pLow === 'key' || pLow === 'k') return '"port"';
      if (pLow === 'val' || pLow === 'v') return '"8080"';
      return '"server started"';
    case 'hash':
    case 'trie':
    case 'bloom':
    case 'strlist':
      if (pLow === 'prefix') return '"http"';
      return '"dewdrop"';
    case 'crypto':
    case 'compress':
      if (pLow === 'key') return '"secret-key"';
      return '"hello dewdrop"';
    default:
      if (pLow === 'b' || pLow === 'right') return '"dewdrop"';
      return '"hello, dewdrop"';
  }
}

function needsPrePopulatedReceiver(fn) {
  const a = fn.shortName.toLowerCase();
  if (['new', 'with_capacity', 'new_seeded', 'default', 'empty', 'init', 'from_str', 'from_bytes', 'from_array', 'from_raw', 'parse', 'parse_bytes', 'parse_slice', 'compile', 'compile_bytes', 'open', 'connect', 'bind'].includes(a)) {
    return false;
  }
  return /^(get|pop|peek|remove|delete|contains|has|keys|values|to_array|min|max|lower_bound|upper_bound|range|entries|clear|compact|inc|rotate|next|find|replace|is_match|lookup|resolve|prefix|longest|read|take|toss|discard|stream|skip|decode|format|as_|to_|map_get|seq_get|table_get|path_get|root|node_|first_child|next_sibling|error|pos_|is_empty|len|count|test|toggle|and|or|xor|intersects|final|finish|digest|run|capture|elapsed|duration_since|compare|matches|satisfies|version|variant|connected|component|prefix_sum|range_sum|sum)/.test(a);
}

/**
 * Returns { setup: string[], expr: string, matchWrap?: { kind: 'option' | 'result', expr: string, varName: string } }.
 * When `matchWrap` is set, the caller wraps the actual invocation cleanly inside `match ... { Some/Ok(varName) => { ... } }`.
 */
function buildReceiverSetup(typeName, fn, varName = null) {
  const pre = needsPrePopulatedReceiver(fn);
  const v = varName || defaultVarNameForType(typeName);

  switch (typeName) {
    case 'HashMap':
      return {
        setup: pre
          ? [`let ${v}: HashMap<U64, U64> = HashMap::new()`, `let _ = ${v}.put(7u64, 42u64)`]
          : [`let ${v}: HashMap<U64, U64> = HashMap::new()`],
        expr: v,
      };
    case 'HashSet':
      return {
        setup: pre
          ? [`let ${v}: HashSet<U64> = HashSet::new()`, `let _ = ${v}.add(7u64)`]
          : [`let ${v}: HashSet<U64> = HashSet::new()`],
        expr: v,
      };
    case 'StringMap':
      return {
        setup: pre
          ? [`let ${v}: StringMap<U64> = StringMap::new()`, `let _ = ${v}.put("hits", 10u64)`]
          : [`let ${v}: StringMap<U64> = StringMap::new()`],
        expr: v,
      };
    case 'StringSet':
      return {
        setup: pre
          ? [`let ${v} = StringSet::new()`, `let _ = ${v}.add("dewdrop")`]
          : [`let ${v} = StringSet::new()`],
        expr: v,
      };
    case 'Deque':
      return {
        setup: pre
          ? [`let ${v}: Deque<U64> = Deque::new()`, `let _ = ${v}.push_back(10u64)`, `let _ = ${v}.push_back(20u64)`]
          : [`let ${v}: Deque<U64> = Deque::new()`],
        expr: v,
      };
    case 'BinaryHeap':
      return {
        setup: pre
          ? [`let ${v}: BinaryHeap<U64> = BinaryHeap::new()`, `let _ = ${v}.push(30u64)`, `let _ = ${v}.push(10u64)`]
          : [`let ${v}: BinaryHeap<U64> = BinaryHeap::new()`],
        expr: v,
      };
    case 'MaxHeap':
      return {
        setup: pre
          ? [`let ${v}: MaxHeap<U64> = MaxHeap::new()`, `let _ = ${v}.push(10u64)`, `let _ = ${v}.push(30u64)`]
          : [`let ${v}: MaxHeap<U64> = MaxHeap::new()`],
        expr: v,
      };
    case 'BTreeMap':
      return {
        setup: pre
          ? [`let ${v}: BTreeMap<U64, U64> = BTreeMap::new()`, `let _ = ${v}.put(10u64, 100u64)`, `let _ = ${v}.put(20u64, 200u64)`]
          : [`let ${v}: BTreeMap<U64, U64> = BTreeMap::new()`],
        expr: v,
      };
    case 'BTreeSet':
      return {
        setup: pre
          ? [`let ${v}: BTreeSet<U64> = BTreeSet::new()`, `let _ = ${v}.add(10u64)`, `let _ = ${v}.add(20u64)`]
          : [`let ${v}: BTreeSet<U64> = BTreeSet::new()`],
        expr: v,
      };
    case 'BitSet':
      return {
        setup: pre
          ? [`let ${v} = BitSet::new(128u32)`, `let _ = ${v}.set(5u32)`]
          : [`let ${v} = BitSet::new(128u32)`],
        expr: v,
      };
    case 'BloomFilter':
      return {
        setup: pre
          ? [`let ${v}: BloomFilter<U64> = BloomFilter::new(1024u32, 10u32)`, `let _ = ${v}.insert(42u64)`]
          : [`let ${v}: BloomFilter<U64> = BloomFilter::new(1024u32, 10u32)`],
        expr: v,
      };
    case 'MiniBloom':
      return {
        setup: pre
          ? [`let ${v} = MiniBloom::<U64>::empty().insert(42u64)`]
          : [`let ${v}: MiniBloom<U64> = MiniBloom::empty()`],
        expr: v,
      };
    case 'SlotMap':
      return {
        setup: pre
          ? [`let ${v}: SlotMap<U64> = SlotMap::new()`, `let key = ${v}.insert(42u64)`]
          : [`let ${v}: SlotMap<U64> = SlotMap::new()`],
        expr: v,
      };
    case 'SlotKey':
      return {
        setup: [`let sm: SlotMap<U64> = SlotMap::new()`, `let ${v} = sm.insert(42u64)`],
        expr: v,
      };
    case 'LruCache':
      return {
        setup: pre
          ? [`let ${v}: LruCache<U64, U64> = LruCache::new(64u32)`, `let _ = ${v}.put(1u64, 100u64)`]
          : [`let ${v}: LruCache<U64, U64> = LruCache::new(64u32)`],
        expr: v,
      };
    case 'DisjointSet':
      return {
        setup: pre
          ? [`let ${v} = DisjointSet::new(8u32)`, `let _ = ${v}.union(0u32, 1u32)`]
          : [`let ${v} = DisjointSet::new(8u32)`],
        expr: v,
      };
    case 'FenwickTree':
      return {
        setup: pre
          ? [`let ${v}: FenwickTree<I64> = FenwickTree::new(8u32)`, `let _ = ${v}.add(2u32, 15i64)`]
          : [`let ${v}: FenwickTree<I64> = FenwickTree::new(8u32)`],
        expr: v,
      };
    case 'Interner':
      return {
        setup: pre
          ? [`let ${v} = Interner::new()`, `let sym = ${v}.intern("dewdrop")`]
          : [`let ${v} = Interner::new()`],
        expr: v,
      };
    case 'ByteTrie':
      return {
        setup: pre
          ? [`let ${v}: ByteTrie<U64> = ByteTrie::new()`, `let _ = ${v}.put("http", 80u64)`]
          : [`let ${v}: ByteTrie<U64> = ByteTrie::new()`],
        expr: v,
      };
    case 'ByteBuffer':
      return {
        setup: pre
          ? [`let ${v} = ByteBuffer::new()`, `let _ = ${v}.append_str("hello")`]
          : [`let ${v} = ByteBuffer::new()`],
        expr: v,
      };
    case 'StringBuilder':
      return {
        setup: pre
          ? [`let ${v} = StringBuilder::new()`, `let _ = ${v}.append("hello")`]
          : [`let ${v} = StringBuilder::new()`],
        expr: v,
      };
    case 'StringList':
      return {
        setup: pre
          ? [`let ${v} = StringList::new()`, `let _ = ${v}.push_str("alpha")`, `let _ = ${v}.push_str("beta")`]
          : [`let ${v} = StringList::new()`],
        expr: v,
      };
    case 'BinBuf':
      return {
        setup: pre
          ? [`let ${v} = BinBuf::new()`, `let _ = ${v}.write_u32_le(0x12345678u32)`]
          : [`let ${v} = BinBuf::new()`],
        expr: v,
      };
    case 'BinReader':
      return {
        setup: [
          `let src: Array<U8> = [1u8, 2u8, 3u8, 4u8, 5u8, 6u8, 7u8, 8u8]`,
          `let ${v} = BinReader::new(src.len)`,
        ],
        expr: v,
      };
    case 'Reader':
      return {
        setup: fn.shortName.includes('u16') || fn.shortName.includes('u32') || fn.shortName.includes('u64')
          ? [`let raw: Array<U8> = [1u8, 2u8, 3u8, 4u8, 5u8, 6u8, 7u8, 8u8]`, `let ${v} = Reader::from_bytes(&raw)`]
          : [`let ${v} = Reader::from_str("first\\nsecond\\n")`],
        expr: v,
      };
    case 'Writer':
      return {
        setup: [`let ${v} = Writer::to_memory()`],
        expr: v,
      };
    case 'Flags':
      return {
        setup: pre
          ? [
              `let ${v} = Flags::new("greet", "Echo a greeting.")`,
              `${v}.bool_flag("verbose", 'v', "Verbose output")`,
              `${v}.str_flag("prefix", 'p', "Output prefix")`,
            ]
          : [`let ${v} = Flags::new("greet", "Echo a greeting.")`],
        expr: v,
      };
    case 'PathBuf':
      return {
        setup: [`let ${v} = PathBuf::from_str("src/main.dew")`],
        expr: v,
      };
    case 'LineScanner':
      return {
        setup: [
          `let src: Array<U8> = []`,
          `let _ = bytes_append_string(&src, "line 1\\nline 2\\n")`,
          `let ${v} = LineScanner::new(src.len)`,
        ],
        expr: v,
      };
    case 'CsvReader':
      return {
        setup: [
          `let src: Array<U8> = []`,
          `let _ = bytes_append_string(&src, "name,score\\nadele,98\\n")`,
          `let ${v} = CsvReader::default()`,
        ],
        expr: v,
      };
    case 'CsvWriter':
      return {
        setup: [
          `let csv_out: Array<U8> = []`,
          `let csv_state: Array<U32> = [0u32]`,
          `let ${v} = CsvWriter::default(&csv_out, &csv_state)`,
        ],
        expr: v,
      };
    case 'Utf8Iter':
      return {
        setup: [
          `let src: Array<U8> = []`,
          `let _ = bytes_append_string(&src, "dewdrop")`,
          `let ${v} = Utf8Iter::new(src.len)`,
        ],
        expr: v,
      };
    case 'HeaderIter':
      return {
        setup: [
          `let raw: Array<U8> = []`,
          `let _ = bytes_append_string(&raw, "Content-Type: text/plain\\r\\nContent-Length: 5\\r\\n")`,
          `let ${v} = HeaderIter::new()`,
        ],
        expr: v,
      };
    case 'ParsedUrl':
      return {
        setup: [
          `let src: Array<U8> = []`,
          `let _ = bytes_append_string(&src, "https://dewdrop.sh/docs?page=stdlib#top")`,
        ],
        expr: v,
        matchWrap: { kind: 'option', expr: 'ParsedUrl::parse_bytes(&src)', varName: v },
      };
    case 'JsonState':
      return {
        setup: [`let ${v} = JsonState::new()`],
        expr: v,
      };
    case 'JsonDoc':
      return {
        setup: [
          `let src: Array<U8> = []`,
          `let _ = bytes_append_string(&src, "{\\"name\\":\\"dew\\",\\"port\\":8080}")`,
          `let tokens: Array<U32> = []`,
        ],
        expr: v,
        matchWrap: { kind: 'result', expr: 'JsonDoc::parse(&src, &tokens)', varName: v },
      };
    case 'JsonVal':
      return {
        setup: [
          `let src: Array<U8> = []`,
          `let _ = bytes_append_string(&src, "{\\"port\\":8080}")`,
          `let tokens: Array<U32> = []`,
        ],
        expr: v,
        matchWrap: { kind: 'result', expr: 'JsonDoc::parse(&src, &tokens)', varName: 'doc', postBind: `let ${v} = doc.root()` },
      };
    case 'JsonError':
      return {
        setup: [`let ${v} = JsonError::{ code: JSON_ERR_SYNTAX; offset: 4u32 }`],
        expr: v,
      };
    case 'YamlDoc':
      return {
        setup: pre
          ? [
              `let src: Array<U8> = []`,
              `let _ = bytes_append_string(&src, "host: localhost\\nport: 8080\\n")`,
              `let ${v} = YamlDoc::new()`,
              `let _ = ${v}.parse(&src)`,
            ]
          : [`let ${v} = YamlDoc::new()`],
        expr: v,
      };
    case 'TomlDoc':
      return {
        setup: pre
          ? [
              `let src: Array<U8> = []`,
              `let _ = bytes_append_string(&src, "[server]\\nhost = \\"localhost\\"\\nport = 8080\\n")`,
              `let ${v} = TomlDoc::new()`,
              `let _ = ${v}.parse(&src)`,
            ]
          : [`let ${v} = TomlDoc::new()`],
        expr: v,
      };
    case 'Regex':
      return {
        setup: pre
          ? [`let ${v} = Regex::new()`, `let _ = ${v}.compile("[a-z]+-[0-9]+")`]
          : [`let ${v} = Regex::new()`],
        expr: v,
      };
    case 'SemVer':
      return {
        setup: [],
        expr: v,
        matchWrap: { kind: 'option', expr: 'SemVer::parse("1.4.2-beta.1")', varName: v },
      };
    case 'Uuid':
      return {
        setup: [],
        expr: v,
        matchWrap: { kind: 'option', expr: 'Uuid::parse("550e8400-e29b-41d4-a716-446655440000")', varName: v },
      };
    case 'Duration':
      return {
        setup: [`let ${v} = Duration::from_secs(5u64)`],
        expr: v,
      };
    case 'Instant':
      return {
        setup: [`let ${v} = Instant::now()`],
        expr: v,
      };
    case 'DateTimeUtc':
      return {
        setup: [`let ${v} = DateTimeUtc::from_epoch(1734182400i64)`],
        expr: v,
      };
    case 'ByteSpan':
      return {
        setup: [`let ${v} = ByteSpan::new(0u32, 5u32)`],
        expr: v,
      };
    case 'DiffOp':
      return {
        setup: [`let ${v} = DiffOp::new(DIFF_INSERT, 0u32, 1u32)`],
        expr: v,
      };
    case 'Crc32':
      return {
        setup: pre
          ? [
              `let payload: Array<U8> = []`,
              `let _ = bytes_append_string(&payload, "hello")`,
              `let ${v} = Crc32::new().update(&payload)`,
            ]
          : [`let ${v} = Crc32::new()`],
        expr: v,
      };
    case 'Fnv1a64':
      return {
        setup: pre
          ? [`let ${v} = Fnv1a64::new().update_str("hello")`]
          : [`let ${v} = Fnv1a64::new()`],
        expr: v,
      };
    case 'Adler32':
      return {
        setup: pre
          ? [
              `let payload: Array<U8> = []`,
              `let _ = bytes_append_string(&payload, "hello")`,
              `let ${v} = Adler32::new().update(&payload)`,
            ]
          : [`let ${v} = Adler32::new()`],
        expr: v,
      };
    case 'Sha256State':
      return {
        setup: pre
          ? [
              `let ${v} = Sha256State::new()`,
              `let chunk: Array<U8> = []`,
              `let _ = bytes_append_string(&chunk, "hello")`,
              `${v}.update(&chunk)`,
            ]
          : [`let ${v} = Sha256State::new()`],
        expr: v,
      };
    case 'SplitMix64':
      return {
        setup: [`let ${v} = SplitMix64::new(0x9e3779b97f4a7c15u64)`],
        expr: v,
      };
    case 'Logger':
      return {
        setup: [`let ${v} = Logger::default()`],
        expr: v,
      };
    case 'Command':
      return {
        setup: [
          `let argv: Array<U8> = []`,
          `let cwd_buf: Array<U8> = []`,
          `let ${v} = Command::new(&argv, &cwd_buf, "echo")`,
        ],
        expr: v,
      };
    case 'ProcessResult':
      return {
        setup: [
          `let argv: Array<U8> = []`,
          `let cwd_buf: Array<U8> = []`,
          `let ${v} = Command::new(&argv, &cwd_buf, "echo").arg("hi").run()`,
        ],
        expr: v,
      };
    case 'ProcFlags':
      return {
        setup: [`let ${v} = ProcFlags::none()`],
        expr: v,
      };
    case 'OpenFlags':
      return {
        setup: [`let ${v} = OpenFlags::write().create()`],
        expr: v,
      };
    case 'Dir':
      return {
        setup: [`let ${v} = Dir::cwd()`],
        expr: v,
      };
    case 'File':
      return {
        setup: [`let dir = Dir::cwd()`],
        expr: v,
        matchWrap: { kind: 'result', expr: 'dir.open_file("notes.txt", fs_flag_read())', varName: v },
      };
    case 'DirIter':
      return {
        setup: [`let dir = Dir::cwd()`],
        expr: v,
        matchWrap: { kind: 'result', expr: 'dir.iter_open(".")', varName: v },
      };
    case 'IpAddr':
      return {
        setup: [`let ${v} = IpAddr::v4_localhost()`],
        expr: v,
      };
    case 'SocketAddr':
      return {
        setup: [`let ${v} = SocketAddr::new(IpAddr::v4_localhost(), 8080u32)`],
        expr: v,
      };
    case 'TcpStream':
      return {
        setup: [`let addr = SocketAddr::new(IpAddr::v4_localhost(), 8080u32)`],
        expr: v,
        matchWrap: { kind: 'result', expr: 'TcpStream::connect(addr)', varName: v },
      };
    case 'TcpListener':
      return {
        setup: [`let addr = SocketAddr::new(IpAddr::v4_localhost(), 0u32)`],
        expr: v,
        matchWrap: { kind: 'result', expr: 'TcpListener::bind(addr, 128u32)', varName: v },
      };
    case 'UdpSocket':
      return {
        setup: [`let addr = SocketAddr::new(IpAddr::v4_localhost(), 0u32)`],
        expr: v,
        matchWrap: { kind: 'result', expr: 'UdpSocket::bind(addr)', varName: v },
      };
    case 'TlsStream':
      return {
        setup: [],
        expr: v,
        matchWrap: { kind: 'result', expr: 'TlsStream::connect("example.com", 443u32)', varName: v },
      };
    case 'HttpsRequest':
      return {
        setup: [
          `let host: Array<U8> = []`,
          `let _ = bytes_append_string(&host, "example.com")`,
          `let path: Array<U8> = []`,
          `let _ = bytes_append_string(&path, "/")`,
          `let req_hdrs: Array<U8> = []`,
          `let req_body: Array<U8> = []`,
          `let ca_pem: Array<U8> = []`,
          `let ${v} = HttpsRequest::{ host: &host; port: 443u32; path: &path; headers: &req_hdrs; body: &req_body; ca_pem: &ca_pem }`,
        ],
        expr: v,
      };
    case 'HttpsResponseOut':
      return {
        setup: [
          `let resp_hdrs: Array<U8> = []`,
          `let resp_body: Array<U8> = []`,
          `let ${v} = HttpsResponseOut::{ headers: &resp_hdrs; body: &resp_body; max_body: 65536u32 }`,
        ],
        expr: v,
      };
    case 'HttpFollowOpts':
      return {
        setup: [`let ${v} = HttpFollowOpts::{ max_redirects: 5u32; max_body: 65536u32 }`],
        expr: v,
      };
    case 'Ptr':
      return {
        setup: [`let slot: U32 = 42u32`, `let ${v} = Ptr::from_addr::<U32>(addr_of(slot))`],
        expr: v,
      };
    case 'MutPtr':
      return {
        setup: [`var slot: U32 = 42u32`, `let ${v} = MutPtr::from_addr::<U32>(addr_of(slot))`],
        expr: v,
      };
    case 'NonNull':
      return {
        setup: [`var slot: U32 = 42u32`],
        expr: v,
        matchWrap: { kind: 'option', expr: 'NonNull::from_addr::<U32>(addr_of(slot))', varName: v },
      };
    case 'Slice':
      return {
        setup: [`let buf: [U32; 4] = [10u32, 20u32, 30u32, 40u32]`, `let ${v} = unsafe { Slice::from_raw_parts::<U32>(Ptr::from_addr::<U32>(addr_of(buf)), 4usize) }`],
        expr: v,
      };
    case 'MutSlice':
      return {
        setup: [`var buf: [U32; 4] = [10u32, 20u32, 30u32, 40u32]`, `let ${v} = unsafe { MutSlice::from_raw_parts::<U32>(MutPtr::from_addr::<U32>(addr_of(buf)), 4usize) }`],
        expr: v,
      };
    case 'PhysAddr':
      return { setup: [`let ${v} = PhysAddr::new(0x8020_0000u64)`], expr: v };
    case 'VirtAddr':
      return { setup: [`let ${v} = VirtAddr::new(0xffff_8000_0000_1000usize)`], expr: v };
    case 'PageAddr':
      return {
        setup: [],
        expr: v,
        matchWrap: { kind: 'option', expr: 'PageAddr::from_phys(PhysAddr::new(0x8020_0000u64))', varName: v },
      };
    case 'FrameId':
      return { setup: [`let ${v} = FrameId::new(1024u64)`], expr: v };
    case 'DmaAddr':
      return { setup: [`let ${v} = DmaAddr::new(0x4000_0000u64)`], expr: v };
    case 'UserPtr':
      return { setup: [`let ${v} = UserPtr::new::<U8>(0x0000_7fff_0000usize)`], expr: v };
    case 'MmioPtr':
      return { setup: [`let ${v} = unsafe { MmioPtr::new::<U32>(0x1000_0000usize) }`], expr: v };
    case 'PerCpuPtr':
      return { setup: [`let ${v} = unsafe { PerCpuPtr::new::<U64>(0x20usize) }`], expr: v };
    case 'Handle':
      return { setup: [`let ${v} = Handle::new::<U32>(1u32)`], expr: v };
    case 'Ordering':
      return { setup: [], expr: 'Ordering::Less' };
    case 'Bound':
      return { setup: [], expr: 'Bound::Included(10u64)' };
    case 'SearchResult':
      return { setup: [], expr: 'SearchResult::Found(2u32)' };
    case 'CollectionError':
      return { setup: [], expr: 'CollectionError::NotFound' };
    case 'IoError':
      return { setup: [], expr: 'IoError::IoNotFound' };
    case 'SeekFrom':
      return { setup: [], expr: 'SeekFrom::Start(0u64)' };
    case 'Endian':
      return { setup: [], expr: 'Endian::Little' };
    case 'LogLevel':
      return { setup: [], expr: 'LogLevel::Info' };
    case 'LogFormat':
      return { setup: [], expr: 'LogFormat::Text' };
    case 'Shutdown':
      return { setup: [], expr: 'Shutdown::Both' };
    case 'Either':
      return { setup: [], expr: 'Either::<U32, String>::Left(42u32)' };
    case 'ControlFlow':
      return { setup: [], expr: 'ControlFlow::<U32, U32>::Continue(1u32)' };
    case 'Poll':
      return { setup: [], expr: 'Poll::<U32>::Ready(42u32)' };
    case 'Range':
      return { setup: [], expr: 'Range::new::<U32>(0u32, 10u32)' };
    case 'Option':
      return { setup: [], expr: 'Option::<U32>::Some(42u32)' };
    case 'Result':
      return { setup: [], expr: 'Result::<U32, IoError>::Ok(42u32)' };
    default:
      return { setup: [`// \`${v}\`: initialized ${typeName}`], expr: v };
  }
}

function defaultVarNameForType(typeName) {
  const map = {
    HashMap: 'map',
    HashSet: 'set',
    StringMap: 'smap',
    StringSet: 'sset',
    Deque: 'dq',
    BinaryHeap: 'heap',
    MaxHeap: 'heap',
    BTreeMap: 'tree',
    BTreeSet: 'tset',
    BitSet: 'bits',
    BloomFilter: 'bf',
    MiniBloom: 'mb',
    SlotMap: 'arena',
    SlotKey: 'key',
    LruCache: 'cache',
    DisjointSet: 'dsu',
    FenwickTree: 'ft',
    Interner: 'interner',
    ByteTrie: 'trie',
    ByteBuffer: 'buf',
    StringBuilder: 'sb',
    StringList: 'list',
    BinBuf: 'buf',
    BinReader: 'rd',
    Reader: 'r',
    Writer: 'w',
    Flags: 'cli',
    PathBuf: 'p',
    LineScanner: 'scanner',
    CsvReader: 'csv',
    CsvWriter: 'cw',
    Utf8Iter: 'it',
    HeaderIter: 'hit',
    ParsedUrl: 'parsed',
    JsonState: 'jw',
    JsonDoc: 'doc',
    JsonVal: 'val',
    JsonError: 'jerr',
    YamlDoc: 'doc',
    TomlDoc: 'doc',
    Regex: 're',
    SemVer: 'ver',
    Uuid: 'id',
    Duration: 'dur',
    Instant: 'start',
    DateTimeUtc: 'dt',
    ByteSpan: 'span',
    DiffOp: 'op',
    Crc32: 'crc',
    Fnv1a64: 'hasher',
    Adler32: 'adler',
    Sha256State: 'sha',
    SplitMix64: 'rng',
    Logger: 'logger',
    Command: 'cmd',
    ProcessResult: 'res',
    ProcFlags: 'pflags',
    OpenFlags: 'flags',
    Dir: 'dir',
    File: 'file',
    DirIter: 'iter',
    IpAddr: 'ip',
    SocketAddr: 'addr',
    TcpStream: 'stream',
    TcpListener: 'listener',
    UdpSocket: 'sock',
    TlsStream: 'tls',
    HttpsRequest: 'req',
    HttpsResponseOut: 'resp',
    HttpFollowOpts: 'opts',
    Ptr: 'p',
    MutPtr: 'p',
    NonNull: 'nn',
    Slice: 'sl',
    MutSlice: 'msl',
    PhysAddr: 'pa',
    VirtAddr: 'va',
    PageAddr: 'page',
    FrameId: 'frame',
    DmaAddr: 'dma',
    UserPtr: 'uptr',
    MmioPtr: 'mmio',
    PerCpuPtr: 'pcpu',
    Handle: 'hdl',
  };
  return map[typeName] || typeName.toLowerCase();
}

function buildArgExpr(modName, fn, param, usedVars, existingSetup, state) {
  const { name, type } = param;
  const low = name.toLowerCase();
  const isRef = type.startsWith('&');
  const rawType = isRef ? type.slice(1) : type;
  const base = baseTypeName(type);

  const allocVar = (preferred) => {
    let candidate = preferred.replace(/[^A-Za-z0-9_]/g, '_');
    if (!usedVars.has(candidate)) {
      usedVars.add(candidate);
      return candidate;
    }
    let idx = 2;
    while (usedVars.has(`${candidate}${idx}`)) idx++;
    const unique = `${candidate}${idx}`;
    usedVars.add(unique);
    return unique;
  };

  if (rawType === 'String' || rawType === 'StrView') {
    return { setup: [], expr: sampleStringFor(modName, fn, name) };
  }

  if (rawType === 'Array<U8>') {
    const isOut = /^(out|output|dst|dest|err|usage|line|headers|body|buf_out|packed|name_out)/.test(low)
      || (low === 'buf' && /^(append|write|format|encode|decode|compress|decompress|read_in|read_file|sha|hmac|blake|hkdf|pbkdf|quote|print|pretty|escape|unescape)/.test(fn.shortName));
    if (isOut) {
      const v = allocVar(low === 'output' ? 'out' : low);
      return {
        setup: [`let ${v}: Array<U8> = []`],
        expr: isRef ? `&${v}` : v,
      };
    }
    if ((low === 'src' || low === 'input' || low === 'buf' || low === 'bytes' || low === 'data') && usedVars.has('src')) {
      return { setup: [], expr: isRef ? '&src' : 'src' };
    }
    if ((low === 'raw' || low === 'headers' || low === 'buf') && usedVars.has('raw')) {
      return { setup: [], expr: isRef ? '&raw' : 'raw' };
    }
    const v = allocVar(low);
    const sample = sampleStringFor(modName, fn, name);
    return {
      setup: [`let ${v}: Array<U8> = []`, `let _ = bytes_append_string(&${v}, ${sample})`],
      expr: isRef ? `&${v}` : v,
    };
  }

  if (rawType.startsWith('Array<')) {
    const elem = rawType.slice(6, -1);
    const isOut = /^(out|output|dst|dest|tokens|keys|values|ops|matches|offsets|state)/.test(low);
    if (low === 'tokens' && usedVars.has('tokens')) {
      return { setup: [], expr: isRef ? '&tokens' : 'tokens' };
    }
    const v = allocVar(low);
    if (isOut) {
      const init = low === 'state' && elem === 'U32' ? '[0u32]' : '[]';
      return {
        setup: [`let ${v}: Array<${elem}> = ${init}`],
        expr: isRef ? `&${v}` : v,
      };
    }
    const literals = {
      U32: '[30u32, 10u32, 20u32]',
      I32: '[-5i32, 12i32, 3i32]',
      U64: '[30u64, 10u64, 20u64]',
      I64: '[-10i64, 25i64, 5i64]',
      U16: '[30u16, 10u16, 20u16]',
      I16: '[-5i16, 12i16, 3i16]',
      I8: '[-5i8, 12i8, 3i8]',
      F32: '[1.5f32, 2.5f32, 3.5f32]',
      F64: '[10.0, 20.0, 30.0, 40.0]',
    }[elem] || '[]';
    const concreteElem = /^[a-z]$/.test(elem) ? 'U32' : elem;
    const lit = /^[a-z]$/.test(elem) ? '[30u32, 10u32, 20u32]' : literals;
    return {
      setup: [`let ${v}: Array<${concreteElem}> = ${lit}`],
      expr: isRef ? `&${v}` : v,
    };
  }

  const fixedArr = /^\[U8;\s*(\d+)\]$/.exec(rawType);
  if (fixedArr) {
    const n = Number(fixedArr[1]);
    const v = allocVar(low);
    if (n === 2) return { setup: [`let ${v}: [U8; 2] = [0xDEu8, 0xADu8]`], expr: v };
    if (n === 4) return { setup: [`let ${v}: [U8; 4] = b"DEW\\0"`], expr: v };
    return { setup: [`let ${v}: [U8; ${n}] = [0u8; ${n}]`], expr: v };
  }

  if (rawType.startsWith('fn(')) {
    const m = /^fn\(([A-Za-z0-9_]+),\s*([A-Za-z0-9_]+)\)\s*->\s*I32$/.exec(rawType);
    if (m) {
      const ty = m[1];
      return {
        setup: [`// comparator: fn cmp_asc(a: ${ty}, b: ${ty}) -> I32 { if a < b { -1 } else if a > b { 1 } else { 0 } }`],
        expr: 'cmp_asc',
      };
    }
    if (rawType === 'fn(t) -> Bool') {
      return {
        setup: ['// predicate: fn is_even(x: U32) -> Bool { (x & 1u32) == 0u32 }'],
        expr: 'fn_ptr(is_even)',
      };
    }
    if (rawType === 'fn(t) -> u') {
      return {
        setup: ['// mapper: fn double_u32(x: U32) -> U32 { x * 2u32 }'],
        expr: 'fn_ptr(double_u32)',
      };
    }
    if (rawType === 'fn() -> t' || rawType === 'fn() -> u' || rawType === 'fn() -> e') {
      const helper = low === 'err_f' ? 'make_err' : 'make_default';
      const body = low === 'err_f' ? 'fn make_err() -> I32 { -1 }' : 'fn make_default() -> U32 { 0u32 }';
      return {
        setup: [`// supplier: ${body}`],
        expr: `fn_ptr(${helper})`,
      };
    }
    if (rawType === 'fn(t, u) -> v') {
      return {
        setup: ['// combiner: fn add_u32(a: U32, b: U32) -> U32 { a + b }'],
        expr: 'fn_ptr(add_u32)',
      };
    }
    if (rawType === 'fn(t) -> Unit') {
      return {
        setup: ['// visitor: fn record_u32(x: U32) -> Unit { let _ = x; }'],
        expr: 'fn_ptr(record_u32)',
      };
    }
    return { setup: [], expr: 'callback' };
  }

  if (rawType === 'Bool') return { setup: [], expr: 'true' };

  if (rawType === 'U8') {
    if (low === 'delim' || low === 'delimiter') return { setup: [], expr: "b'\\n'" };
    if (low === 'sep') return { setup: [], expr: "b','" };
    if (low === 'pad') return { setup: [], expr: "b' '" };
    if (low === 'byte' || low === 'ch' || low === 'b' || low === 'needle') {
      const fnLow = fn.shortName.toLowerCase();
      if (fnLow.includes('digit')) return { setup: [], expr: "b'7'" };
      if (fnLow.includes('is_upper') || fnLow === 'ascii_lower') return { setup: [], expr: "b'A'" };
      if (fnLow.includes('is_lower') || fnLow === 'ascii_upper') return { setup: [], expr: "b'a'" };
      if (fnLow.includes('space')) return { setup: [], expr: "b' '" };
      return { setup: [], expr: "b'a'" };
    }
    if (low === 'a' || low === 'b' || low === 'c' || low === 'd') {
      return { setup: [], expr: low === 'a' ? '127u8' : low === 'd' ? '1u8' : '0u8' };
    }
    return { setup: [], expr: '0x2Au8' };
  }
  if (rawType === 'I8') return { setup: [], expr: '-5i8' };
  if (rawType === 'U16') {
    if (low === 'port') return { setup: [], expr: modName === 'tls' ? '443u16' : '8080u16' };
    return { setup: [], expr: '1024u16' };
  }
  if (rawType === 'I16') return { setup: [], expr: '-128i16' };
  if (rawType === 'U32') {
    if (low === 'short') {
      if (fn.shortName.includes('bool')) return { setup: [], expr: "'v'" };
      if (fn.shortName.includes('u32')) return { setup: [], expr: "'j'" };
      if (fn.shortName.includes('i64')) return { setup: [], expr: "'n'" };
      return { setup: [], expr: "'o'" };
    }
    if (low === 'order' || low === 'ordering' || low === 'success_order' || low === 'failure_order') {
      return { setup: [], expr: 'ATOMIC_SEQ_CST' };
    }
    if (low === 'start' || low === 'first' || low === 'from' || low === 'offset' || low === 'off' || low === 'pos') {
      return { setup: [], expr: '0u32' };
    }
    if (low === 'end') return { setup: [], expr: '5u32' };
    if (low === 'limit' || low === 'max_len' || low === 'max_bytes' || low === 'max_body') return { setup: [], expr: '4096u32' };
    if (low === 'cap' || low === 'capacity' || low === 'additional' || low === 'buf_cap') return { setup: [], expr: '64u32' };
    if (low === 'expected_items') return { setup: [], expr: '1024u32' };
    if (low === 'bits_per_item') return { setup: [], expr: '10u32' };
    if (low === 'backlog') return { setup: [], expr: '128u32' };
    if (low === 'radix' || low === 'base') return { setup: [], expr: '16u32' };
    if (low === 'width' || low === 'indent' || low === 'spaces') return { setup: [], expr: '4u32' };
    if (low === 'align' || low === 'alignment') return { setup: [], expr: '8u32' };
    if (low === 'fd') return { setup: [], expr: '1u32' };
    if (low === 'whence') return { setup: [], expr: '0u32' };
    if (low === 'port') return { setup: [], expr: modName === 'tls' ? '443u32' : '8080u32' };
    if (low === 'status') return { setup: [], expr: '200u32' };
    if (low === 'needle') return { setup: [], expr: "u32_from_u8(b'/')" };
    if (low === 'bit' || low === 'idx' || low === 'index') return { setup: [], expr: '2u32' };
    if (low === 'n' || low === 'shift') return { setup: [], expr: '4u32' };
    if (low === 'delta') return { setup: [], expr: '1u32' };
    if (low === 'count' || low === 'len' || low === 'length') return { setup: [], expr: '4u32' };
    if (low.endsWith('_ptr')) {
      const off = state.nextPtrOff;
      state.nextPtrOff += 64;
      return { setup: [], expr: `${off}u32` };
    }
    if (low === 'mem') return { setup: [], expr: '0u32' };
    if (low === 'flags' && modName === 'fs') return { setup: [], expr: 'fs_flag_read()' };
    if (low === 'flags' || low === 'mode') return { setup: [], expr: modName === 'process' ? '0o755u32' : '0u32' };
    if (low === 'node' || low === 'tok' || low === 'token') return { setup: [], expr: '0u32' };
    if (low === 'bound' || low === 'max') return { setup: [], expr: '100u32' };
    return { setup: [], expr: '42u32' };
  }
  if (rawType === 'I32') {
    if (low === 'code' || low === 'err') return { setup: [], expr: '-2i32' };
    return { setup: [], expr: '42i32' };
  }
  if (rawType === 'U64') {
    if (low === 'seed') return { setup: [], expr: '0x9e3779b97f4a7c15u64' };
    if (low === 'key' || low === 'k') return { setup: [], expr: '7u64' };
    if (low === 'fallback' || low === 'default_val' || low === 'default') return { setup: [], expr: '0u64' };
    if (low === 'lo') return { setup: [], expr: '10u64' };
    if (low === 'hi') return { setup: [], expr: '100u64' };
    if (low === 'secs' || low === 'seconds') return { setup: [], expr: '5u64' };
    if (low === 'ms' || low === 'millis') return { setup: [], expr: '250u64' };
    if (low === 'ns' || low === 'nanos') return { setup: [], expr: '1_000_000u64' };
    if (low === 'bytes' && modName === 'fmt') return { setup: [], expr: '1_572_864u64' };
    return { setup: [], expr: '42u64' };
  }
  if (rawType === 'I64') {
    if (low === 'epoch' || low === 'secs' || low === 'unix_secs' || low === 'seconds') return { setup: [], expr: '1734182400i64' };
    return { setup: [], expr: '42i64' };
  }
  if (rawType === 'USize') {
    if (low === 'addr' || low === 'base' || low === 'raw') return { setup: [], expr: '0x1000usize' };
    if (low === 'align') return { setup: [], expr: '16usize' };
    if (low === 'size' || low === 'cap' || low === 'capacity') return { setup: [], expr: '4096usize' };
    return { setup: [], expr: '4usize' };
  }
  if (rawType === 'ISize') return { setup: [], expr: '2isize' };
  if (rawType === 'F64') {
    const fnLow = fn.shortName.toLowerCase();
    if (fnLow.includes('sin') || fnLow.includes('cos') || fnLow.includes('tan')) {
      return { setup: [], expr: fnLow.includes('a') ? '0.5' : 'MATH_FRAC_PI_2' };
    }
    if (fnLow.includes('sqrt')) return { setup: [], expr: '16.0' };
    if (fnLow.includes('cbrt')) return { setup: [], expr: '27.0' };
    if (fnLow.includes('abs')) return { setup: [], expr: '-4.5' };
    if (fnLow.includes('floor') || fnLow.includes('ceil') || fnLow.includes('round') || fnLow.includes('trunc')) {
      return { setup: [], expr: '3.75' };
    }
    if (low === 'p' || low === 'percentile' || low === 'q') return { setup: [], expr: '0.95' };
    if (low === 'y' || low === 'b' || low === 'exp') return { setup: [], expr: '2.0' };
    return { setup: [], expr: '1.5' };
  }
  if (rawType === 'F32') {
    const fnLow = fn.shortName.toLowerCase();
    if (fnLow.includes('sqrt')) return { setup: [], expr: '16.0f32' };
    if (fnLow.includes('abs')) return { setup: [], expr: '-4.5f32' };
    return { setup: [], expr: '1.5f32' };
  }
  if (rawType === 'Swar32') return { setup: [], expr: '0x41424344u32' };
  if (rawType === 'Swar64') return { setup: [], expr: '0x4142434445464748u64' };

  if (/^[a-z]$/.test(rawType)) {
    if (low === 'fallback') return { setup: [], expr: '0u32' };
    if (low === 'err') return { setup: [], expr: '-1i32' };
    return { setup: [], expr: '42u32' };
  }

  if (rawType.startsWith('MutPtr<') || rawType.startsWith('Ptr<') || rawType.startsWith('NonNull<')) {
    const inner = rawType.slice(rawType.indexOf('<') + 1, -1);
    const ptrKind = rawType.slice(0, rawType.indexOf('<'));
    if (/^[a-z]$/.test(inner)) {
      const s = allocVar('slot');
      const p = allocVar(low);
      const isMut = ptrKind !== 'Ptr';
      if (ptrKind === 'NonNull') {
        return {
          setup: [`var ${s}: U32 = 42u32`],
          expr: p,
          argMatch: { kind: 'option', expr: `NonNull::from_addr::<U32>(addr_of(${s}))`, varName: p },
        };
      }
      return {
        setup: [
          `${isMut ? 'var' : 'let'} ${s}: U32 = 42u32`,
          `let ${p} = ${ptrKind}::from_addr::<U32>(addr_of(${s}))`,
        ],
        expr: p,
      };
    }
    if (inner === 'U8' || inner === 'U64') {
      const s = allocVar('backing');
      const p = allocVar(low);
      return {
        setup: [
          `var ${s}: [${inner}; 64] = [0${inner.toLowerCase()}; 64]`,
          `let ${p} = ${ptrKind}::from_addr::<${inner}>(addr_of(${s}))`,
        ],
        expr: p,
      };
    }
    if (inner === 'AtomicU32' || inner === 'AtomicU64' || inner === 'AtomicUSize' || inner === 'AtomicBool') {
      const s = allocVar('cell');
      const p = allocVar(low);
      const initFn = {
        AtomicU32: 'atomic_u32_init(0u32)',
        AtomicU64: 'atomic_u64_init(0u64)',
        AtomicUSize: 'atomic_usize_init(0usize)',
        AtomicBool: 'atomic_bool_init(false)',
      }[inner];
      return {
        setup: [
          `var ${s} = ${initFn}`,
          `let ${p} = ${ptrKind}::from_addr::<${inner}>(addr_of(${s}))`,
        ],
        expr: p,
      };
    }
    const p = allocVar(low);
    return {
      setup: [`// \`${p}\`: initialized ${rawType}`],
      expr: p,
    };
  }

  if (rawType === 'Option<Option<t>>') {
    return { setup: [], expr: 'Option::<Option<U32>>::Some(Option::Some(42u32))' };
  }
  if (rawType === 'Option<Result<t, e>>') {
    return { setup: [], expr: 'Option::<Result<U32, I32>>::Some(Result::Ok(42u32))' };
  }
  if (base === 'SlotKey' && usedVars.has('key')) {
    return { setup: [], expr: 'key' };
  }
  const built = buildReceiverSetup(base, { shortName: 'new' }, allocVar(low));
  const filteredSetup = built.setup.filter((line) => !existingSetup.includes(line));
  return {
    setup: filteredSetup,
    expr: isRef ? `&${built.expr}` : built.expr,
    argMatch: built.matchWrap,
  };
}

function turbofishFor(fn) {
  if (!fn.typeParams || fn.typeParams.length === 0) return '';
  const paramStr = fn.params.map((p) => p.type).join(' ');
  const missing = fn.typeParams.some((tp) => !new RegExp(`\\b${tp}\\b`).test(paramStr));
  if (!missing) return '';
  return `::<${fn.typeParams.map(() => 'U32').join(', ')}>`;
}

/**
 * Add concise, realistic follow-up usage lines for pure constructors & flag builders
 * so the snippet shows how the created value is actually used in practice.
 */
function constructorFollowUp(modName, fn, boundVar) {
  const ns = fn.namespace;
  const s = fn.shortName;
  if (modName === 'fs' && s.startsWith('fs_flag_')) {
    return [`// combine with bitwise OR when opening a file: Dir::cwd().open_file("out.txt", ${boundVar})`];
  }
  if (ns === 'OpenFlags' && ['read', 'write', 'create', 'create_new', 'truncate', 'append'].includes(s) && fn.params.length === 0) {
    return [`// pass to Dir::cwd().open_with("notes.txt", ${boundVar})`];
  }
  if (!['new', 'with_capacity', 'new_seeded', 'default', 'empty', 'to_memory', 'from_secs', 'from_millis', 'now'].includes(s)) {
    return [];
  }
  const map = {
    HashMap: [`let _ = ${boundVar}.put(7u64, 42u64)`, `let val = ${boundVar}.get(7u64, 0u64)`],
    HashSet: [`let _ = ${boundVar}.add(7u64)`, `let has = ${boundVar}.contains(7u64)`],
    StringMap: [`let _ = ${boundVar}.put("hits", 1u64)`, `let hits = ${boundVar}.get("hits", 0u64)`],
    StringSet: [`let _ = ${boundVar}.add("dewdrop")`, `let has = ${boundVar}.contains("dewdrop")`],
    Deque: [`let _ = ${boundVar}.push_back(10u64)`, `let front = ${boundVar}.pop_front(0u64)`],
    BinaryHeap: [`let _ = ${boundVar}.push(30u64)`, `let _ = ${boundVar}.push(10u64)`],
    MaxHeap: [`let _ = ${boundVar}.push(10u64)`, `let _ = ${boundVar}.push(30u64)`],
    BTreeMap: [`let _ = ${boundVar}.put(10u64, 100u64)`, `let val = ${boundVar}.get(10u64, 0u64)`],
    BTreeSet: [`let _ = ${boundVar}.insert(10u64)`, `let has = ${boundVar}.contains(10u64)`],
    BitSet: [`let _ = ${boundVar}.set(5u32)`, `let on = ${boundVar}.test(5u32)`],
    BloomFilter: [`let _ = ${boundVar}.insert_u64(42u64)`, `let seen = ${boundVar}.may_contain_u64(42u64)`],
    SlotMap: [`let key = ${boundVar}.insert(42u64)`, `let val = ${boundVar}.get(key)`],
    LruCache: [`let _ = ${boundVar}.put(1u64, 100u64)`, `let hit = ${boundVar}.get(1u64, 0u64)`],
    DisjointSet: [`let _ = ${boundVar}.union(0u32, 1u32)`, `let same = ${boundVar}.connected(0u32, 1u32)`],
    FenwickTree: [`let _ = ${boundVar}.add(2u32, 15i64)`, `let sum = ${boundVar}.prefix_sum(3u32)`],
    Interner: [`let id = ${boundVar}.intern("dewdrop")`],
    ByteTrie: [`let _ = ${boundVar}.put("http", 80u64)`],
    ByteBuffer: [`let _ = ${boundVar}.append_str("hello")`],
    StringBuilder: [`let _ = ${boundVar}.append("hello")`],
    StringList: [`let _ = ${boundVar}.push_str("alpha")`],
    BinBuf: [`let _ = ${boundVar}.write_u32_le(0x12345678u32)`],
    Writer: [`let _ = ${boundVar}.write_str("hello")`],
    Flags: [`${boundVar}.bool_flag("verbose", 'v', "Verbose output")`, `let parsed = ${boundVar}.parse()`],
    PathBuf: [`let _ = ${boundVar}.push("src")`, `let _ = ${boundVar}.push("main.dew")`],
    Regex: [`let _ = ${boundVar}.compile("[a-z]+-[0-9]+")`, `let matched = ${boundVar}.is_match_str("item-42")`],
    YamlDoc: [`// call ${boundVar}.parse(&src) on a YAML byte buffer`],
    TomlDoc: [`// call ${boundVar}.parse(&src) on a TOML byte buffer`],
    JsonState: [`let out: Array<U8> = []`, `let _ = ${boundVar}.write_obj_begin(&out)`],
    SplitMix64: [`let n = ${boundVar}.next_u64()`],
    Duration: [`let ms = ${boundVar}.as_millis()`],
    Instant: [`let elapsed = ${boundVar}.elapsed()`],
    Logger: [`${boundVar}.info("server started")`],
  };
  return ns && map[ns] ? map[ns] : [];
}

function formatCallLines(modName, fn, callExpr, usedVars) {
  const wrappedCall = fn.isUnsafe ? `unsafe { ${callExpr} }` : callExpr;
  const ret = fn.returnType;
  const matchVar = usedVars.has('val') ? 'item' : 'val';

  if (ret === 'Unit') {
    return [wrappedCall];
  }
  if (ret.startsWith('Option<')) {
    return [
      `match ${wrappedCall} {`,
      `    Some(${matchVar}) => { /* use ${matchVar} */ }`,
      `    None => { /* absent or invalid */ }`,
      `}`,
    ];
  }
  if (ret.startsWith('Result<')) {
    return [
      `match ${wrappedCall} {`,
      `    Ok(${matchVar}) => { /* succeeded */ }`,
      `    Err(err) => { /* handle error */ }`,
      `}`,
    ];
  }
  if (ret === 'Bool') {
    const varName = fn.shortName.includes('put') || fn.shortName.includes('insert') || fn.shortName.includes('add')
      ? 'inserted'
      : 'ok';
    return [`let ${varName} = ${wrappedCall}`];
  }
  if (ret === 'U32' && /^(append|write|format|encode|decode|compress|decompress|push|keys|values|to_array)/.test(fn.shortName)) {
    return [`let n = ${wrappedCall}`];
  }

  let boundVar = 'result';
  if (fn.namespace && ['new', 'with_capacity', 'new_seeded', 'default', 'empty', 'to_memory', 'from_secs', 'from_millis', 'now', 'cwd', 'from_str', 'from_bytes', 'from_writer'].includes(fn.shortName)) {
    boundVar = defaultVarNameForType(fn.namespace);
  } else if (modName === 'fs' && fn.shortName.startsWith('fs_flag_')) {
    boundVar = 'flags';
  }

  const lines = [`let ${boundVar} = ${wrappedCall}`];
  lines.push(...constructorFollowUp(modName, fn, boundVar));
  return lines;
}

function wrapInMatch(matchInfo, innerLines) {
  const arm = matchInfo.kind === 'option' ? `Some(${matchInfo.varName})` : `Ok(${matchInfo.varName})`;
  const body = matchInfo.postBind ? [matchInfo.postBind, ...innerLines] : innerLines;
  return [
    `match ${matchInfo.expr} {`,
    `    ${arm} => {`,
    ...body.map((l) => `        ${l}`),
    `    }`,
    `    _ => {}`,
    `}`,
  ];
}

export function buildFunctionExample(modName, fn) {
  if (modName.startsWith('libc_')) {
    const headerMap = {
      libc_ctype: '<ctype.h>',
      libc_errno: '<errno.h>',
      libc_malloc: '<stdlib.h>',
      libc_math: '<math.h>',
      libc_posix: '<unistd.h>',
      libc_printf: '<stdio.h>',
      libc_scanf: '<stdio.h>',
      libc_stdio: '<stdio.h>',
      libc_stdlib: '<stdlib.h>',
      libc_string: '<string.h>',
      libc_time: '<time.h>',
    };
    const hdr = headerMap[modName] ?? '<stdlib.h>';
    return [
      `// Pure-Dew C99 libc ABI backend (${hdr}) — auto-resolved on demand by \`dew cc\``,
      `// Compile C99 code calling \`${fn.shortName}\` with: dew cc -O3 -o app main.c`,
    ].join('\n');
  }
  const setup = [];
  const usedVars = new Set();
  const state = { nextPtrOff: 1024 };
  const isDot = usesDotCall(fn);
  const wrappers = [];

  let callTarget = fn.name;
  let remainingParams = fn.params;

  if (isDot) {
    const recvBuilt = buildReceiverSetup(fn.namespace, fn);
    for (const line of recvBuilt.setup) {
      setup.push(line);
      const m = /^(?:let|var)\s+([A-Za-z_][A-Za-z0-9_]*)/.exec(line);
      if (m) usedVars.add(m[1]);
    }
    usedVars.add(recvBuilt.expr);
    if (recvBuilt.matchWrap) {
      usedVars.add(recvBuilt.matchWrap.varName);
      wrappers.push(recvBuilt.matchWrap);
    }
    callTarget = `${recvBuilt.expr}.${fn.shortName}`;
    remainingParams = fn.params.slice(1);
  } else {
    const tf = turbofishFor(fn);
    callTarget = `${fn.name}${tf}`;
  }

  const argExprs = [];
  const innerSetup = [];
  for (const param of remainingParams) {
    const arg = buildArgExpr(modName, fn, param, usedVars, [...setup, ...innerSetup], state);
    for (const line of arg.setup) {
      if (wrappers.length > 0) innerSetup.push(line);
      else setup.push(line);
    }
    if (arg.argMatch) {
      wrappers.push(arg.argMatch);
    }
    argExprs.push(arg.expr);
  }

  const callExpr = `${callTarget}(${argExprs.join(', ')})`;
  let lines = [...innerSetup, ...formatCallLines(modName, fn, callExpr, usedVars)];

  // Apply match wrappers from innermost to outermost
  for (let i = wrappers.length - 1; i >= 0; i--) {
    lines = wrapInMatch(wrappers[i], lines);
  }

  return [...setup, ...lines].join('\n');
}
