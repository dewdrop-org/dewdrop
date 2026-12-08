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
    lead: 'Install the self-hosted Dewdrop toolchain on macOS, Linux, Windows, or Node.js via @dewlang/cli, then compile and run your first native or WebAssembly program.',
    sections: [
      {
        id: 'install',
        heading: 'Install the toolchain',
        paragraphs: [
          'The quickest way to install native Dewdrop binaries is the hosted installer at dewdrop.sh/install.sh (macOS and Linux) or dewdrop.sh/install.ps1 (Windows PowerShell). You can also use mise or install the zero-dependency WebAssembly CLI from npm as @dewlang/cli.',
          'Native Linux releases link statically with zero libc and include dewdrop, dew, dewlink, dewfmt, dewbug, dewtest, dewbench, dewpkg, runtime/, and stdlib/.',
        ],
        code: {
          filename: 'install.sh',
          lang: 'sh',
          meta: 'macOS · Linux · Windows · npm',
          source: `# macOS & Linux
curl -fsSL https://dewdrop.sh/install.sh | sh

# Windows (PowerShell)
irm https://dewdrop.sh/install.ps1 | iex

# Node.js >= 20 zero-dependency WebAssembly CLI
npm install -g @dewlang/cli

# mise version manager
mise use -g github:jtenner/dewdrop`,
        },
      },
      {
        id: 'first-program',
        heading: 'Your first Dew program',
        metric: '~12ms compile',
        paragraphs: [
          'Dew uses line-oriented syntax with optional semicolons, explicit function return types, and expression-oriented blocks. The entry point `pub fn main()` takes no parameters; its returned integer becomes the process exit code.',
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
        heading: 'Compiling to native & WebAssembly',
        paragraphs: [
          'The self-hosted compiler writes its compiled object (.o) or WebAssembly module (.wasm) directly to stdout and diagnostics to stderr, or accepts -o via the `dew` wrapper.',
        ],
        table: {
          headers: ['Command', 'Target', 'Output'],
          rows: [
            {
              col1: 'dew compile -Dtarget=x86_64 -o hello.o hello.dew',
              col2: 'x86_64 ELF64',
              col3: 'Native object file (AVX2/FMA/BMI v3 by default).',
            },
            {
              col1: 'dew compile -Dtarget=aarch64 -o hello.o hello.dew',
              col2: 'aarch64 ELF64',
              col3: '64-bit ARM object with Advanced SIMD support.',
            },
            {
              col1: 'dew compile -Dtarget=riscv64 -o hello.o hello.dew',
              col2: 'riscv64 LP64D',
              col3: 'SiFive U74-scheduled RISC-V 64-bit object.',
            },
            {
              col1: 'dew compile -Dtarget=wasm32-wasi -o hello.wasm hello.dew',
              col2: 'WASI Preview 1/2',
              col3: 'Multi-memory WebAssembly module.',
            },
            {
              col1: 'dew build -Dtarget=wasm-js -o dist/hello hello.dew',
              col2: 'JS / TS ESM',
              col3: 'Emits ready-to-import .wasm, .mjs, and .d.ts bundle.',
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
    lead: 'First-class unit tests, statistical micro-benchmarks, zero-AST streaming formatting, SSA IR disassembly, and lockfile-pinned packages with dewpkg.',
    sections: [
      {
        id: 'cli-overview',
        heading: 'Developer commands',
        paragraphs: [
          'Dewdrop ships self-hosted developer tools written in Dew: `dew`, `dewlink`, `dewfmt`, `dewtest`, `dewbench`, `dewbug`, and `dewpkg`. No external runtime or build system is required to format, test, benchmark, or inspect IR.',
        ],
        table: {
          headers: ['Command', 'Tool', 'Behavior'],
          rows: [
            {
              col1: 'dew test path/to/file.dew',
              col2: 'dewtest',
              col3: 'Compiles and executes every `test "..." { ... }` declaration natively or on WASI.',
            },
            {
              col1: 'dew bench path/to/bench.dew',
              col2: 'dewbench',
              col3: 'Runs `bench "..." { ... }` blocks with `black_box(x)`, `--save`, `--compare`, and `--json`.',
            },
            {
              col1: 'dew fmt [--check] [FILE ...]',
              col2: 'dewfmt',
              col3: 'Zero-AST streaming formatter; exits 1 on diff when `--check` is passed.',
            },
            {
              col1: 'dew dump ir main.dew',
              col2: 'dewdrop',
              col3: 'Disassembles the direct-to-SSA 7-word IR tape before target lowering.',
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
          'Tests and benchmarks are first-class language declarations. They are stripped from production builds unless `--test` or `--bench` is enabled.',
        ],
        code: {
          filename: 'math_test.dew',
          meta: 'dew test · dew bench',
          source: `fn gcd(mut a: U32, mut b: U32) -> U32 {
    while b != 0 {
        let r = a % b
        a = b
        b = r
    }
    a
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
    lead: 'Allocate request-scoped structs and growable arrays in isolated, bounded regions with O(1) LIFO reclamation on function return—zero garbage collection and zero raw pointers.',
    sections: [
      {
        id: 'overview',
        heading: 'Bounded regions, zero GC',
        paragraphs: [
          'Checked Dew has no garbage collector, no general-purpose heap allocator, no destructors, and no raw pointers. Every command or scoped task runs inside an isolated 339 KiB execution context divided into separate bounded regions: machine call stack, 80 activation scratch slots with LIFO reclaim, a 256-node immutable recursive arena, immutable literal storage, and recursion/callback depth guards.',
          'When a function returns normally, the runtime resets the scratch top to the mark saved at function entry, reclaiming every temporary struct and array allocated inside that frame in O(1) time. Out-of-bounds access, dangling references, or region exhaustion deterministically trap (native exit code 70).',
        ],
      },
      {
        id: 'copy-vs-borrow',
        heading: 'Copy-by-value vs. checked borrows',
        metric: '0ms GC · O(1) frame reclaim',
        paragraphs: [
          'Passing an `Array<T>` by value copies it. Passing `&items` to a parameter of type `Ref<Array<T>>` borrows the caller’s storage with zero copy while keeping full bounds checks and generational liveness validation.',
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
              col2: 'Scratch-backed growable array (256-word inline buffer, 64 KiB doubling overflow).',
              col3: 'Out-of-bounds index traps deterministically (exit 70).',
            },
            {
              col1: 'Ref<Array<T>>',
              col2: 'Zero-copy checked borrow created with `&arr`; supports `.len`, `.push`, indexing.',
              col3: 'Stale generation after frame reclaim traps (exit 70).',
            },
            {
              col1: 'Ref<T>',
              col2: 'Generational element handle via `&arr[i]`; read/write via `ref_get` / `ref_set`.',
              col3: 'Invalidated immediately when backing slot reclaims or reallocates.',
            },
            {
              col1: 'recursive fn',
              col2: 'Opt-in explicit recursion guarded by a bounded 256-frame depth counter.',
              col3: 'Exceeding recursion depth traps cleanly without stack corruption.',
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
    lead: 'Clean line-oriented syntax, immutable-by-default bindings, zero implicit numeric promotions, and deterministic cross-target integer behavior.',
    sections: [
      {
        id: 'bindings',
        heading: 'Bindings and expression blocks',
        paragraphs: [
          'Bindings declared with `let` are immutable by default. Use `let mut` or its exact synonym `var` for reassignable bindings. Function bodies, `if`/`else` branches, and `match` arms evaluate to their final expression.',
          'Dew has no `import` statements or module namespaces—package files share a single flat scope, and external boundaries are declared explicitly with `extern`.',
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
        id: 'numerics-table',
        heading: 'Scalar types & arithmetic rules',
        paragraphs: [
          'Both sides of any binary operator must share the exact same type. Integer `+`, `-`, and `*` wrap predictably at their bit width; shift counts are masked; division/remainder by zero and signed `MIN / -1` trap deterministically across x86-64, AArch64, RV64, and Wasm.',
        ],
        table: {
          headers: ['Type', 'Aliases & Suffixes', 'Behavior'],
          rows: [
            {
              col1: 'U8',
              col2: 'u8 · 255u8',
              col3: 'Unsigned 8-bit integer; convert to U32 via `u32_from_u8(b)`.',
            },
            {
              col1: 'I32 / U32',
              col2: 'i32, u32 · -42i32, 1_000u32, 1_000U',
              col3: 'Unsuffixed integer literals default to I32 unless context fixes the type.',
            },
            {
              col1: 'I64 / U64',
              col2: 'i64, u64 · 9_000_000_000u64',
              col3: 'Pack/unpack with `u32_pair`, `u32_low`, `u32_high`.',
            },
            {
              col1: 'F32 / F64',
              col2: 'f32, f64 · 0.25f32, 6.02e23f64',
              col3: 'IEEE-754 binary32/binary64 with round-to-nearest-even literal parsing.',
            },
            {
              col1: 'String / [U8; N]',
              col2: '"hello\\n", b"ABC", w"UTF16"',
              col3: 'Contiguous immutable bytes with `.len` and bounds-checked `s[i]`.',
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
    lead: 'Nominal structs, tagged algebraic enums with up to 256 variants, monomorphic generics, thin opaque newtypes, and exhaustive `match` expressions—with zero vtables.',
    sections: [
      {
        id: 'structs-and-enums',
        heading: 'Structs and algebraic enums',
        paragraphs: [
          'Struct declarations, named constructors (`Point::{ x: 10; y: 20 }`), named enum variants, and named patterns separate fields with newlines or semicolons (`;`), never commas. Only fields marked `mut` can be updated after construction.',
          'Every non-freestanding module automatically includes `Option<t>` (`None`, `Some(t)`) and `Result<t, e>` (`Ok(t)`, `Err(e)`) in its prelude.',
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
        heading: 'Layout decorators & thin newtypes',
        paragraphs: [
          'Decorators always use `#` (`#repr`, `#align`, `#non_zero`, `#section`, `#locality`, `#feature`). Opaque ADTs and single-field thin newtypes carry zero runtime wrapper overhead.',
        ],
        table: {
          headers: ['Construct', 'Syntax', 'Representation'],
          rows: [
            {
              col1: 'Tuple',
              col2: 'let (a, b): (U32, Bool) = (42, true)',
              col3: 'Inline fixed-layout product (2–4 scalar fields in self-host).',
            },
            {
              col1: 'Struct',
              col2: 'struct Vec2 { mut x: F64; mut y: F64 }',
              col3: 'Nominal record; passed by value with strict left-to-right field init.',
            },
            {
              col1: 'Opaque / Thin Newtype',
              col2: 'opaque type Handle = U32',
              col3: 'Compile-time type safety with identical scalar ABI and zero overhead.',
            },
            {
              col1: 'Conditional compilation',
              col2: '#feature(os == "linux")',
              col3: 'Evaluated during direct-to-SSA lowering via feature B-tree.',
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
    lead: 'Prove preconditions once with top-of-function `guard` statements, run parallel work via lexically scoped `spawn`/`join`, and target 128-bit SIMD across x86-64, AArch64, RV64, and Wasm.',
    sections: [
      {
        id: 'guards',
        heading: 'Precondition guards (`guard`)',
        metric: 'statically eliminated at call sites',
        paragraphs: [
          'Place pure preconditions at the top of a function using `guard <pure Bool> return [expr]` or `guard <pure Bool> panic`. When the condition is true, the guard triggers immediately; otherwise the compiler proves the negated fact throughout the body and skips redundant checks at direct call sites.',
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
        heading: 'Scoped concurrency & 128-bit SIMD',
        paragraphs: [
          'Lexically scoped `spawn` launches a parallel task in its own isolated 339 KiB execution context (native worker pool on Linux/macOS/Windows; deterministic serial fallback on WASI) and `join` collects its result before leaving scope.',
          '128-bit vector types (`I8x16`, `U8x16`, `I32x4`, `U32x4`, `F32x4`, `F64x2`) lower directly to x86-64 AVX2/FMA/BMI (v3 default), AArch64 NEON, RV64 RVV 1.0, and WebAssembly SIMD. Add `-fp16` to enable packed F16 arithmetic.',
        ],
        table: {
          headers: ['Feature', 'Native Targets', 'WebAssembly'],
          rows: [
            {
              col1: 'guard <cond> return/panic',
              col2: 'Inlined & statically eliminated at direct call sites.',
              col3: 'Identical semantics; `guard ... panic` traps cleanly.',
            },
            {
              col1: 'spawn / join',
              col2: 'Isolated per-task contexts on native worker pool.',
              col3: 'Deterministic serial execution under WASI.',
            },
            {
              col1: '128-bit SIMD + -fp16',
              col2: 'AVX2/FMA/BMI (x86-64-v3), NEON (AArch64), RVV 1.0 (RV64).',
              col3: 'WebAssembly SIMD 128 + FP16 proposal.',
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
    lead: 'Compile one Dew codebase to static zero-libc Linux ELF64, macOS Mach-O, Windows PE, WASI 0.1/0.2, and JavaScript/TypeScript ESM—and bind foreign C, Rust, or Wasm libraries with explicit `extern` blocks.',
    sections: [
      {
        id: 'extern-blocks',
        heading: 'Explicit `extern` boundaries',
        paragraphs: [
          'Cross-package and host boundaries are declared explicitly using `extern "namespace"` blocks. Link against C, Rust, or Zig libraries with `--link-provider`, `--link-object`, or `dew.lock`. On Linux, Dew stays zero-libc by default and opts into `--libc` only when linking host shared libraries or OpenSSL.',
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
        heading: 'Supported target matrix',
        table: {
          headers: ['Target Flag', 'Output Format', 'Runtime & ABI Notes'],
          rows: [
            {
              col1: '-Dtarget=x86_64',
              col2: 'ELF64 / Mach-O / PE',
              col3: 'x86-64-v3 (AVX2/FMA/BMI) default; static zero-libc on Linux.',
            },
            {
              col1: '-Dtarget=aarch64',
              col2: 'ELF64 / Mach-O',
              col3: 'AAPCS64 with NEON Advanced SIMD; Apple Silicon & Linux ARM64.',
            },
            {
              col1: '-Dtarget=riscv64',
              col2: 'ELF64 (LP64D)',
              col3: 'SiFive U74 scheduled; optional RVV 1.0 for SIMD workloads.',
            },
            {
              col1: '-Dtarget=wasm32-wasi',
              col2: 'WASI Preview 1 / 2',
              col3: 'Multi-memory Wasm; `--wasi2` emits adapter-free WASI 0.2 components.',
            },
            {
              col1: '-Dtarget=wasm32-js',
              col2: '.wasm + .mjs + .d.ts',
              col3: 'Typed ESM/TypeScript host bridge with automatic string/array marshalling.',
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
    shortTitle: 'stdlib (45 modules)',
    monoLabel: true,
    lead: '45 source modules in `stdlib/` covering data structures, SWAR byte scanning, Zig-style streams, synchronous filesystem I/O, IPv4/IPv6 sockets, host TLS, JSON, HTTP, and WASI/Facet adapters.',
    sections: [
      {
        id: 'usage',
        heading: 'Passing standard library modules',
        paragraphs: [
          'Because Dew packages share one flat scope with no `import` statements, you include the standard library modules you use right alongside your source files (or declare them in `dew.json`).',
        ],
        code: {
          filename: 'build_with_stdlib.sh',
          lang: 'sh',
          source: `./dew app.dew stdlib/files.dew stdlib/bytes.dew > build/app.o
dewlink --target linux-x86_64 build/app.o -o build/app`,
        },
      },
      {
        id: 'modules-table',
        heading: 'Core standard library modules',
        table: {
          headers: ['Module', 'Category', 'Capabilities'],
          rows: [
            {
              col1: 'hash.dew · btree.dew · heap.dew · lru.dew',
              col2: 'Collections',
              col3: 'Open-addressing hash tables, B-trees, binary heaps, LRU caches, tries, bloom filters, Fenwick trees.',
            },
            {
              col1: 'bytes.dew · binbuf.dew · swar.dew · slice.dew',
              col2: 'Buffers & SWAR',
              col3: 'Checked byte builders, binary encoding/decoding, SWAR SIMD-within-a-register scanning.',
            },
            {
              col1: 'io.dew · fs.dew · files.dew · path.dew',
              col2: 'Streams & FS',
              col3: 'Buffered reader/writer streams, synchronous filesystem operations, portable path helpers.',
            },
            {
              col1: 'sockets.dew · net.dew · tls.dew · http.dew',
              col2: 'Networking',
              col3: 'IPv4/IPv6 TCP & UDP sockets, Linux host OpenSSL TLS provider, HTTP & URL parsers.',
            },
            {
              col1: 'json.dew · base64.dew · hex.dew · numbers.dew',
              col2: 'Codecs',
              col3: 'Streaming JSON parser/serializer, base64/hex codecs, exact number formatting.',
            },
            {
              col1: 'arena.dew · alloc_foundation.dew · atomic.dew · ptr.dew',
              col2: 'Freestanding',
              col3: 'Low-level freestanding arenas, atomics, and typed address helpers for runtime/kernel work.',
            },
          ],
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
    lead: 'Run the full self-hosted Dewdrop compiler (`dewdrop.wasm`), streaming formatter (`dew-language.wasm`), and debugger core (`dewbug.wasm`) directly in Node.js >= 20 with zero native dependencies.',
    sections: [
      {
        id: 'npm-install',
        heading: 'Install & CLI usage',
        paragraphs: [
          'Install `@dewlang/cli` globally or invoke it directly via `npx` on any machine with Node.js 20 or newer. It provides the `dew` and `dewdrop` commands for compilation, type-checking, formatting, and SSA IR dumps.',
        ],
        code: {
          filename: 'cli_usage.sh',
          lang: 'sh',
          source: `npm install -g @dewlang/cli

# Compile Dew source to WebAssembly or native object files
dew compile -Dtarget=wasm32-wasi -o main.wasm main.dew
dew compile -Dtarget=x86_64 -Dos=linux -o main.o main.dew

# Type-check, format, or inspect SSA IR
dew check main.dew
dew fmt --check main.dew
dew dump ir main.dew`,
        },
      },
      {
        id: 'esm-api',
        heading: 'Programmatic ESM / TypeScript API',
        paragraphs: [
          'Import `@dewlang/cli` from any JavaScript or TypeScript module to compile in-memory virtual files, parse structured line/column diagnostics, or format Dew source code.',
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
