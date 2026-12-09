export interface DocTableRow {
  col1: string;
  col2: string;
  col3: string;
}

export interface DocSection {
  id: string;
  heading: string;
  metric?: string;
  paragraphs?: string[];
  code?: {
    filename: string;
    meta?: string;
    lang?: 'dew' | 'sh' | 'plain';
    playgroundExample?: string;
    source: string;
  };
  table?: {
    headers: [string, string, string];
    rows: DocTableRow[];
  };
}

export interface DocPage {
  slug: string;
  group: 'Getting Started' | 'Language Guide' | 'Standard Library & Targets';
  title: string;
  shortTitle: string;
  monoLabel?: boolean;
  lead: string;
  sections: DocSection[];
}

export const DOC_GROUPS: Array<DocPage['group']> = [
  'Getting Started',
  'Language Guide',
  'Standard Library & Targets',
];

export const DOC_PAGES: DocPage[] = [
  {
    slug: 'getting-started',
    group: 'Getting Started',
    title: 'Installation & Quickstart',
    shortTitle: 'Installation',
    lead: 'Install Dewdrop on macOS, Linux, Windows, or Node.js, then compile to native or WebAssembly.',
    sections: [
      {
        id: 'install',
        heading: 'Install the toolchain',
        code: {
          filename: 'install.sh',
          lang: 'sh',
          meta: 'macOS · Linux · Windows · npm',
          source: `# macOS & Linux
curl -fsSL https://dewdrop.sh/install.sh | sh

# Windows (PowerShell)
irm https://dewdrop.sh/install.ps1 | iex

# Node.js >= 20 WebAssembly CLI
npm install -g @dewlang/cli

# mise
mise use -g github:jtenner/dewdrop`,
        },
      },
      {
        id: 'first-program',
        heading: 'Your first Dew program',
        paragraphs: [
          'The entry point `pub fn main()` takes no parameters and returns the process exit code.',
        ],
        code: {
          filename: 'hello.dew',
          meta: 'checked Dew',
          playgroundExample: 'guards',
          source: `fn answer(left: U32, right: U32) -> U32 {
    left + right
}

pub fn main() -> U32 {
    answer(20, 22)
}`,
        },
      },
      {
        id: 'compile-commands',
        heading: 'Compile targets',
        table: {
          headers: ['Command', 'Target', 'Output'],
          rows: [
            {
              col1: 'dew compile -Dtarget=x86_64 -o hello.o hello.dew',
              col2: 'x86_64 ELF64',
              col3: 'Native object file (AVX2/FMA/BMI v3 default).',
            },
            {
              col1: 'dew compile -Dtarget=aarch64 -o hello.o hello.dew',
              col2: 'aarch64 ELF64',
              col3: '64-bit ARM object with NEON SIMD.',
            },
            {
              col1: 'dew compile -Dtarget=riscv64 -o hello.o hello.dew',
              col2: 'riscv64 LP64D',
              col3: 'SiFive U74-scheduled RISC-V 64-bit object.',
            },
            {
              col1: 'dew compile -Dtarget=wasm32-wasi -o hello.wasm hello.dew',
              col2: 'WASI Preview 1/2',
              col3: 'WebAssembly module.',
            },
            {
              col1: 'dew build -Dtarget=wasm-js -o dist/hello hello.dew',
              col2: 'JS / TS ESM',
              col3: 'Ready-to-import .wasm, .mjs, and .d.ts bundle.',
            },
          ],
        },
      },
    ],
  },
  {
    slug: 'cli-and-packages',
    group: 'Getting Started',
    title: 'CLI, Testing, Benchmarks & Packages',
    shortTitle: 'CLI & Packages',
    lead: 'Dewdrop ships built-in testing, benchmarking, formatting, disassembly, debugging, and lockfile-pinned packages.',
    sections: [
      {
        id: 'cli-overview',
        heading: 'Developer commands',
        table: {
          headers: ['Command', 'Tool', 'Behavior'],
          rows: [
            {
              col1: 'dew test path/to/file.dew',
              col2: 'dewtest',
              col3: 'Runs every `test "..." { ... }` block natively or on WASI.',
            },
            {
              col1: 'dew bench path/to/bench.dew',
              col2: 'dewbench',
              col3: 'Runs `bench "..." { ... }` blocks with `--save`, `--compare`, and `--json`.',
            },
            {
              col1: 'dew fmt [--check] [FILE ...]',
              col2: 'dewfmt',
              col3: 'Formats Dew source in place or checks formatting in CI.',
            },
            {
              col1: 'dewdis --wasm|--x86_64|--aarch64|--riscv64 <file>',
              col2: 'dewdis',
              col3: 'Disassembles compiled `.wasm` modules to WAT or ELF `.o` files to assembly.',
            },
            {
              col1: 'dewpkg install',
              col2: 'dewpkg',
              col3: 'Resolves `dew.json` dependencies and writes deterministic `dew.lock` hashes.',
            },
          ],
        },
      },
      {
        id: 'test-bench-example',
        heading: 'Built-in tests and benchmarks',
        paragraphs: [
          'Tests and benchmarks live alongside your code and are stripped from production builds.',
        ],
        code: {
          filename: 'math_test.dew',
          meta: 'dew test · dew bench',
          source: `fn gcd(a: U32, b: U32) -> U32 {
    var x = a
    var y = b
    while y != 0 {
        let r = x % y
        x = y
        y = r
    }
    x
}

test "gcd computes greatest common divisor" {
    assert(gcd(48, 18) == 6)
    assert(gcd(1071, 462) == 21)
}

bench "gcd throughput" {
    let v = black_box(1071u32)
    black_box(gcd(v, 462))
}`,
        },
      },
    ],
  },
  {
    slug: 'memory-and-references',
    group: 'Language Guide',
    title: 'Region Memory, Arrays & Checked References',
    shortTitle: 'Region Memory & Refs',
    lead: 'Checked Dew allocates in bounded frame regions with O(1) reclaim on return—no garbage collector and no raw pointers.',
    sections: [
      {
        id: 'copy-vs-borrow',
        heading: 'Copy-by-value vs. checked borrows',
        paragraphs: [
          'Pass arrays by value to copy them, or pass `&items` as `Ref<Array<T>>` to borrow in place with bounds and liveness checks.',
        ],
        code: {
          filename: 'borrows.dew',
          meta: 'Ref<Array<U32>>',
          playgroundExample: 'borrows',
          source: `fn append_to_copy(items: Array<U32>, value: U32) -> U32 {
    items.push(value)     // mutates the callee's private copy only
}

fn append_in_place(items: Ref<Array<U32>>, value: U32) -> U32 {
    items.push(value)     // mutates the caller's array directly (zero copy)
}

pub fn main() -> U32 {
    let data: Array<U32> = [1, 2]
    let copy_len = append_to_copy(data, 99)
    let shared_len = append_in_place(&data, 3)
    // copy_len == 3, shared_len == 3, data[2] == 3
    copy_len + shared_len + data[2]
}`,
        },
      },
      {
        id: 'region-table',
        heading: 'Checked runtime guarantees',
        table: {
          headers: ['Primitive', 'Semantics', 'Violation behavior'],
          rows: [
            {
              col1: 'Array<T>',
              col2: 'Region-backed growable array reclaimed when its frame returns.',
              col3: 'Out-of-bounds access traps (exit 70).',
            },
            {
              col1: 'Ref<Array<T>>',
              col2: 'Zero-copy checked borrow created with `&arr`.',
              col3: 'Stale reference after frame reclaim traps (exit 70).',
            },
            {
              col1: 'Ref<T>',
              col2: 'Generational element handle via `&arr[i]` (`ref_get` / `ref_set`).',
              col3: 'Survives array growth; traps (exit 70) if used after frame reclaim.',
            },
            {
              col1: 'recursive fn',
              col2: 'Opt-in recursion guarded by a 256-frame depth limit.',
              col3: 'Depth overflow traps cleanly.',
            },
          ],
        },
      },
    ],
  },
  {
    slug: 'language-tour',
    group: 'Language Guide',
    title: 'Syntax, Bindings & Strict Numerics',
    shortTitle: 'Language Tour',
    lead: 'Line-oriented syntax with immutable-by-default bindings, flat package scope, and zero implicit numeric casts.',
    sections: [
      {
        id: 'bindings',
        heading: 'Bindings and expression blocks',
        paragraphs: [
          'Use `let` for immutable bindings and `var` (or `let mut`) for mutable ones; binary operands must match types exactly.',
        ],
        code: {
          filename: 'numerics.dew',
          meta: 'zero implicit casts',
          source: `fn compute_score(boost: Bool) -> I32 {
    let base: I32 = 20
    var bonus: I32 = 0
    if boost {
        bonus = 22
    }
    base + bonus
}

fn pack_pair(lo: U32, hi: U32) -> U64 {
    // Width conversions are always explicit
    u32_pair(lo, hi)
}`,
        },
      },
      {
        id: 'method-calls',
        heading: 'First-parameter method calls',
        paragraphs: [
          'Any free function can be called with dot syntax (`value.f(arg)`), which transforms directly into the positional call `f(value, arg)`. Dot chains can span lines without parentheses, receivers evaluate left to right, and generics (`value.f::<T>(arg)`) and borrows follow regular call rules.',
        ],
        code: {
          filename: 'dot_calls.dew',
          meta: 'syntax sugar',
          playgroundExample: 'dot-calls',
          source: `struct Vec2 { x: U32; y: U32 }

fn translate(v: Vec2, dx: U32, dy: U32) -> Vec2 {
    Vec2::{ x: v.x + dx; y: v.y + dy }
}

fn manhattan(v: Vec2) -> U32 {
    v.x + v.y
}

fn identity<t>(x: t) -> t { x }

pub fn main() -> U32 {
    // Equivalent to identity::<U32>(manhattan(translate(Vec2::{ x: 10; y: 12 }, 8, 12)))
    Vec2::{ x: 10; y: 12 }
        .translate(8, 12)
        .manhattan()
        .identity::<U32>()
}`,
        },
      },
      {
        id: 'numerics-table',
        heading: 'Scalar types',
        table: {
          headers: ['Type', 'Aliases & Suffixes', 'Behavior'],
          rows: [
            {
              col1: 'U8',
              col2: 'u8 · 255u8',
              col3: 'Unsigned 8-bit integer; convert via `u32_from_u8(b)`.',
            },
            {
              col1: 'I32 / U32',
              col2: 'i32, u32 · -42i32, 1_000u32',
              col3: 'Wrapping `+`/`-`/`*`; division by zero traps deterministically.',
            },
            {
              col1: 'I64 / U64',
              col2: 'i64, u64 · 9_000_000_000u64',
              col3: 'Pack/unpack with `u32_pair`, `u32_low`, `u32_high`.',
            },
            {
              col1: 'F32 / F64',
              col2: 'f32, f64 · 0.25f32, 6.02e23f64',
              col3: 'IEEE-754 binary32/binary64 floats.',
            },
            {
              col1: 'String / [U8; N]',
              col2: '"hello\\n", b"ABC", w"UTF16"',
              col3: 'Immutable bytes with `.len` and bounds-checked indexing.',
            },
          ],
        },
      },
    ],
  },
  {
    slug: 'types-and-patterns',
    group: 'Language Guide',
    title: 'Structs, Enums, Generics & Pattern Matching',
    shortTitle: 'Types & Patterns',
    lead: 'Nominal structs, tagged enums, monomorphic generics, opaque newtypes, and exhaustive `match` with zero vtables.',
    sections: [
      {
        id: 'structs-and-enums',
        heading: 'Structs and algebraic enums',
        paragraphs: [
          'Separate named fields with newlines or semicolons (`;`), never commas; `Option<T>` and `Result<T, E>` are built into the prelude.',
        ],
        code: {
          filename: 'shapes.dew',
          meta: 'exhaustive match',
          playgroundExample: 'enums',
          source: `enum Shape {
    Empty
    Circle(U32)
    Rect { width: U32; height: U32 }
}

fn area_approx(s: Shape) -> U32 {
    match s {
        Empty => 0
        Circle(r) => r * r * 3
        Rect { width; height } => width * height
    }
}

fn safe_div(a: U32, b: U32) -> Option<U32> {
    if b == 0 { None } else { Some(a / b) }
}`,
        },
      },
      {
        id: 'decorators-table',
        heading: 'Layout decorators & newtypes',
        table: {
          headers: ['Construct', 'Syntax', 'Representation'],
          rows: [
            {
              col1: 'Tuple',
              col2: 'let (a, b): (U32, Bool) = (42, true)',
              col3: 'Inline fixed-layout product.',
            },
            {
              col1: 'Struct',
              col2: 'struct Vec2 { mut x: F64; mut y: F64 }',
              col3: 'Nominal value record with explicit `mut` fields.',
            },
            {
              col1: 'Opaque Newtype',
              col2: 'opaque enum Handle { Handle(U32) }',
              col3: 'Compile-time nominal opacity with zero runtime overhead.',
            },
            {
              col1: 'Feature Guard',
              col2: '#feature(os == "linux")',
              col3: 'Conditional compilation by OS, target, or feature flag.',
            },
          ],
        },
      },
    ],
  },
  {
    slug: 'guards-and-concurrency',
    group: 'Language Guide',
    title: 'Function Guards, Scoped Tasks & SIMD',
    shortTitle: 'Guards, Tasks & SIMD',
    lead: 'Validate preconditions with `guard`, run parallel work with scoped `spawn`/`join`, and target 128-bit SIMD natively or on Wasm.',
    sections: [
      {
        id: 'guards',
        heading: 'Precondition guards (`guard`)',
        paragraphs: [
          'Top-of-function `guard` checks return early or trap when a precondition fails, and are skipped when proven safe at call sites.',
        ],
        code: {
          filename: 'guards.dew',
          meta: 'checked preconditions',
          playgroundExample: 'guards',
          source: `fn divide_or_zero(a: U32, b: U32) -> U32 {
    guard b == 0 return 0
    a / b
}

fn require_nonzero(b: U32) -> U32 {
    guard b == 0 panic
    100 / b
}`,
        },
      },
      {
        id: 'tasks-simd',
        heading: 'Scoped concurrency & SIMD',
        table: {
          headers: ['Feature', 'Native Targets', 'WebAssembly'],
          rows: [
            {
              col1: 'guard <cond> return/panic',
              col2: 'Inlined and eliminated when proven at direct call sites.',
              col3: 'Identical semantics; `panic` traps cleanly.',
            },
            {
              col1: 'spawn / join',
              col2: 'Isolated per-task contexts on native worker pool.',
              col3: 'Deterministic serial execution under WASI.',
            },
            {
              col1: '128-bit SIMD + -fp16',
              col2: 'AVX2/FMA/BMI (x86-64-v3), NEON (AArch64), RVV 1.0 (RV64).',
              col3: 'WebAssembly SIMD 128 + FP16.',
            },
          ],
        },
      },
    ],
  },
  {
    slug: 'targets-and-ffi',
    group: 'Standard Library & Targets',
    title: 'Native Targets, WebAssembly & FFI',
    shortTitle: 'Targets & FFI',
    lead: 'Build static native executables, WASI components, or JS/TS ESM bundles from one codebase and bind C, Rust, or Wasm via `extern`.',
    sections: [
      {
        id: 'extern-blocks',
        heading: 'Explicit `extern` boundaries',
        paragraphs: [
          'Declare host or foreign symbols in `extern` blocks and link native libraries with `--link-provider`, `--link-object`, or `dew.lock`.',
        ],
        code: {
          filename: 'ffi_host.dew',
          meta: 'explicit extern ABI',
          source: `extern "env" {
    fn log_u32(value: U32) -> Unit = "log_u32"
}

pub fn main() -> U32 {
    let result: U32 = 42
    log_u32(result)
    result
}`,
        },
      },
      {
        id: 'target-matrix',
        heading: 'Supported targets',
        table: {
          headers: ['Target Flag', 'Output Format', 'Notes'],
          rows: [
            {
              col1: '-Dtarget=x86_64',
              col2: 'ELF64 / Mach-O / PE',
              col3: 'x86-64-v3 default; static zero-libc on Linux.',
            },
            {
              col1: '-Dtarget=aarch64',
              col2: 'ELF64 / Mach-O',
              col3: 'Apple Silicon and Linux ARM64 with NEON.',
            },
            {
              col1: '-Dtarget=riscv64',
              col2: 'ELF64 (LP64D)',
              col3: 'SiFive U74 scheduled; optional RVV 1.0.',
            },
            {
              col1: '-Dtarget=wasm32-wasi',
              col2: 'WASI Preview 1 / 2',
              col3: 'Pass `--wasi2` for WASI 0.2 components.',
            },
            {
              col1: '-Dtarget=wasm32-js',
              col2: '.wasm + .mjs + .d.ts',
              col3: 'Typed ESM/TS bundle with string and array marshalling.',
            },
          ],
        },
      },
    ],
  },
  {
    slug: 'stdlib',
    group: 'Standard Library & Targets',
    title: 'Standard Library Reference',
    shortTitle: 'stdlib (46 modules)',
    monoLabel: true,
    lead: '46 source modules covering collections, byte buffers, streams, files, CLI flags, TCP/UDP sockets, TLS, JSON, HTTP, and WASI.',
    sections: [
      {
        id: 'usage',
        heading: 'Using standard library modules',
        paragraphs: [
          'Pass the `stdlib/` files you need alongside your source files, or list them in `dew.json`.',
        ],
        code: {
          filename: 'build_with_stdlib.sh',
          lang: 'sh',
          source: `./dew app.dew stdlib/files.dew stdlib/bytes.dew > build/app.o
dewlink --target x86_64 --os linux build/app.o -o build/app`,
        },
      },
      {
        id: 'modules-table',
        heading: 'Core modules',
        table: {
          headers: ['Module', 'Category', 'Capabilities'],
          rows: [
            {
              col1: 'hash.dew · btree.dew · heap.dew · lru.dew',
              col2: 'Collections',
              col3: 'Hash tables, B-trees, heaps, LRU caches, tries, bloom filters, Fenwick trees.',
            },
            {
              col1: 'bytes.dew · binbuf.dew · swar.dew · slice.dew',
              col2: 'Buffers & SWAR',
              col3: 'Checked byte builders, binary codecs, and SWAR byte scanning.',
            },
            {
              col1: 'io.dew · fs.dew · files.dew · path.dew',
              col2: 'Streams, Console & FS',
              col3: 'write/write_ln/write_err/read_in, buffered reader/writer streams, sync FS, and path helpers.',
            },
            {
              col1: 'args.dew · flags.dew · env.dew · process.dew',
              col2: 'CLI & Process',
              col3: 'Cross-target argv access (Linux & WASI), declarative CLI flag parser, env vars, and process spawning.',
            },
            {
              col1: 'sockets.dew · net.dew · tls.dew · http.dew',
              col2: 'Networking',
              col3: 'IPv4/IPv6 TCP/UDP sockets, host OpenSSL TLS, HTTP, and URL parsing.',
            },
            {
              col1: 'json.dew · base64.dew · hex.dew · numbers.dew',
              col2: 'Codecs',
              col3: 'Streaming JSON, base64/hex codecs, and exact number formatting.',
            },
            {
              col1: 'arena.dew · alloc_foundation.dew · atomic.dew · ptr.dew',
              col2: 'Freestanding',
              col3: 'Low-level arenas, atomics, and typed addresses for freestanding code.',
            },
          ],
        },
      },
      {
        id: 'console-and-flags',
        heading: 'Console I/O & CLI flags',
        paragraphs: [
          'Use write, write_ln, write_err, write_err_ln, and read_in from stdlib/io.dew alongside the declarative single-slot flag parser in stdlib/flags.dew (works identically on native Linux and WASI).',
        ],
        code: {
          filename: 'greet.dew',
          meta: 'stdlib/io.dew + stdlib/flags.dew',
          source: `pub fn main() -> I32 {
    let cli = flags_new("greet", "Echo a line from stdin with a prefix.");
    (&cli).flag_str("prefix", 'p', "Output prefix");
    (&cli).flag_bool("help", 'h', "Show usage");

    if !(&cli).flags_parse() {
        let err: Array<U8> = [];
        let _ = (&cli).flags_error(&err);
        let _ = write_err_ln_bytes(&err);
        return 2;
    }
    if (&cli).flag_has("help") {
        let usage: Array<U8> = [];
        let _ = (&cli).flags_format_usage(&usage, "[OPTIONS]");
        let _ = write_bytes(&usage);
        return 0;
    }

    let prefix: Array<U8> = [];
    if !(&cli).flag_get("prefix", &prefix) {
        let _ = bytes_append_string(&prefix, "Hello, ");
    }

    let line: Array<U8> = [];
    match read_in(&line, 256u32) {
        Ok(Some(_)) => {
            let _ = write_bytes(&prefix);
            let _ = write_ln_bytes(&line);
            0
        }
        _ => {
            let _ = write_err_ln("greet: missing stdin line");
            1
        }
    }
}`,
        },
      },
    ],
  },
  {
    slug: 'npm-cli',
    group: 'Standard Library & Targets',
    title: '@dewlang/cli — WebAssembly CLI & ESM API',
    shortTitle: '@dewlang/cli',
    monoLabel: true,
    lead: 'Run the Dew compiler, formatter, and debugger in Node.js >= 20 with zero native dependencies.',
    sections: [
      {
        id: 'npm-install',
        heading: 'Install & CLI usage',
        code: {
          filename: 'cli_usage.sh',
          lang: 'sh',
          source: `npm install -g @dewlang/cli

# Compile Dew to WebAssembly or native object files
dew compile -Dtarget=wasm32-wasi -o main.wasm main.dew
dew compile -Dtarget=x86_64 -Dos=linux -o main.o main.dew

# Type-check or format source
dew check main.dew
dew fmt --check main.dew`,
        },
      },
      {
        id: 'esm-api',
        heading: 'Programmatic ESM / TypeScript API',
        paragraphs: [
          'Compile in-memory files, inspect diagnostics, or format Dew source directly from JS or TS.',
        ],
        code: {
          filename: 'compile.mjs',
          lang: 'plain',
          source: `import { compile, formatSource } from '@dewlang/cli';

const result = await compile({
  args: ['-Dtarget=wasm32-wasi', 'main.dew'],
  files: {
    'main.dew': 'pub fn main() -> U32 { 42 }\\n',
  },
});

console.log(result.exitCode, result.artifact.length, result.diagnostics);

const formatted = await formatSource('pub fn main()->U32{42}\\n');
console.log(formatted.text);`,
        },
      },
    ],
  },
];

export function getDocBySlug(slug: string): DocPage | undefined {
  return DOC_PAGES.find((page) => page.slug === slug);
}
