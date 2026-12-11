export interface DocTableRow {
  col1: string;
  col2: string;
  col3: string;
}

export interface DocSection {
  id: string;
  heading: string;
  paragraphs?: string[];
  code?: {
    filename: string;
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
    lead: 'Install Dewdrop in one command, write a small program, and compile it for your target machine or WebAssembly.',
    sections: [
      {
        id: 'install',
        heading: 'Install',
        code: {
          filename: 'install.sh',
          lang: 'sh',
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
        heading: 'Hello, world',
        paragraphs: [
          'Save as `hello.dew` and run with `dew run hello.dew`. The CLI automatically resolves the standard library modules your code references (`io`, `bytes`, `types`, and transitive dependencies) with no manual file lists.',
        ],
        code: {
          filename: 'hello.dew',
          playgroundExample: 'hello',
          source: `pub fn main() -> U32 {
    let _ = write_ln("Hello, world!")
    0
}`,
        },
      },
      {
        id: 'compile-commands',
        heading: 'Targets',
        table: {
          headers: ['Command', 'Target', 'Output'],
          rows: [
            {
              col1: 'dew compile -Dtarget=x86_64 -o hello.o hello.dew',
              col2: 'x86_64 ELF64',
              col3: 'Native object file using x86-64-v3 (AVX2, FMA, BMI) by default.',
            },
            {
              col1: 'dew compile -Dtarget=aarch64 -o hello.o hello.dew',
              col2: 'aarch64 ELF64',
              col3: '64-bit ARM object file with 128-bit NEON auto-vectorization.',
            },
            {
              col1: 'dew compile -Dtarget=riscv64 -o hello.o hello.dew',
              col2: 'riscv64 LP64D',
              col3: 'Scalar RV64GC by default; add `-Drvv=true` for VLEN-agnostic RVV 1.0 auto-vectorization.',
            },
            {
              col1: 'dew compile -Dtarget=wasm32-wasi -o hello.wasm hello.dew',
              col2: 'WASI Preview 1/2',
              col3: 'Standalone WebAssembly module.',
            },
            {
              col1: 'dew build -Dtarget=wasm-js -o dist/hello hello.dew',
              col2: 'JS / TS ESM',
              col3: 'Importable `.wasm`, `.mjs`, and `.d.ts` bundle.',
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
    lead: 'As a project grows, you need tests, benchmarks, formatting, and pinned dependencies. Dewdrop ships all of these tools in one suite.',
    sections: [
      {
        id: 'cli-overview',
        heading: 'Commands',
        table: {
          headers: ['Command', 'Tool', 'What it does'],
          rows: [
            {
              col1: 'dew build / dew run [FILE ...]',
              col2: 'dew + dewlink',
              col3: 'Auto-discovers `dew.json`, auto-resolves stdlib modules (`--no-auto-stdlib` to opt out), and links on demand with executable DCE.',
            },
            {
              col1: 'dew test path/to/file.dew',
              col2: 'dewtest',
              col3: 'Runs every `test "..." { ... }` block natively or on WASI.',
            },
            {
              col1: 'dew bench path/to/bench.dew',
              col2: 'dewbench',
              col3: 'Runs `bench "..." { ... }` blocks and supports `--save`, `--compare`, and `--json`.',
            },
            {
              col1: 'dew fmt [--check] [FILE ...]',
              col2: 'dewfmt',
              col3: 'Formats Dew source in place, or verifies formatting in CI.',
            },
            {
              col1: 'dewdis --wasm|--x86_64|--aarch64|--riscv64 <file>',
              col2: 'dewdis',
              col3: 'Disassembles `.wasm` modules to WAT and ELF `.o` objects to assembly.',
            },
            {
              col1: 'dewpkg install',
              col2: 'dewpkg',
              col3: 'Resolves dependencies from `dew.json` and writes pinned hashes to `dew.lock`.',
            },
          ],
        },
      },
      {
        id: 'test-bench-example',
        heading: 'Keep tests and benchmarks next to code',
        paragraphs: [
          'Place `test` and `bench` blocks directly in your source files so they stay close to the functions they check. Release builds strip them out automatically.',
        ],
        code: {
          filename: 'math_test.dew',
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
    lead: 'Dewdrop manages memory with bounded frame regions instead of a garbage collector or raw pointers. When a function returns, the runtime reclaims its local memory in one step.',
    sections: [
      {
        id: 'copy-vs-borrow',
        heading: 'Copy a value or borrow it in place',
        paragraphs: [
          'Passing an `Array<T>` by value gives the callee its own copy, so the caller stays untouched. When you want to update an array in place without copying, pass `&items` as a `Ref<Array<T>>` borrow—or dot-call a `Ref<Array<T>>` function directly on an owned `Array<T>` to auto-borrow with zero copy.',
        ],
        code: {
          filename: 'borrows.dew',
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
    // Dot-call auto-borrows owned Array<U32> -> Ref<Array<U32>>
    let shared_len = data.append_in_place(3)

    var total: U32 = 0
    for n in data {
        total = total + n
    }
    copy_len + shared_len + total
}`,
        },
      },
      {
        id: 'region-table',
        heading: 'What the runtime checks',
        paragraphs: [
          'Every command runs with 256 bounded activation scratch slots. Because every handle tracks its bounds and generation, invalid memory access never corrupts state silently—instead, the program traps with exit code 70.',
        ],
        table: {
          headers: ['Primitive', 'How it works', 'If a check fails'],
          rows: [
            {
              col1: 'Array<T>',
              col2: 'Growable array of scalars, `String`, `Ref<T>`, or inline structs/enums/tuples (structs may also own `Array<T>` fields). `Array<U8>` is packed 1B/elem with 64-byte alignment and 64-byte zeroed slack.',
              col3: 'Out-of-bounds access traps with exit code 70.',
            },
            {
              col1: 'Ref<Array<T>>',
              col2: 'Checked borrow created with `&arr` (or auto-borrowed via dot-call) to mutate an array without copying.',
              col3: 'Using a borrow after its frame returns traps with exit code 70.',
            },
            {
              col1: 'Ref<T>',
              col2: 'Generational handle to one element via `&arr[i]` (`ref_get` / `ref_set`).',
              col3: 'Survives array growth; traps with exit code 70 if used after its frame returns.',
            },
            {
              col1: 'recursive fn',
              col2: 'Opt-in recursion capped at a 256-frame depth limit.',
              col3: 'Exceeding the depth limit traps cleanly.',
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
    lead: 'Dewdrop keeps syntax direct and readable. Bindings are immutable by default, files in a package share one flat scope, and numbers never convert implicitly.',
    sections: [
      {
        id: 'bindings',
        heading: 'Bindings and explicit math',
        paragraphs: [
          'Use `let` for values that stay fixed and `var` (or `let mut`) when a variable must change. Both sides of an arithmetic operator must have the exact same type, so width changes always appear in the code.',
        ],
        code: {
          filename: 'numerics.dew',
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
        heading: 'Type-namespaced methods and dot chains',
        paragraphs: [
          'Declare functions inside a type namespace (`fn Vec2::translate(...)`) or as free functions, and call them positionally or with dot syntax (`v.translate(...)`). Method lookup checks `Type::method` first, automatically aliases `T` ↔ `Ref<T>` receivers on arrays and element refs, and lets chains span multiple lines without parentheses. Transparent `type` aliases (such as `HashMap` or `Flags`) use explicit `Alias::method(...)` qualification.',
        ],
        code: {
          filename: 'dot_calls.dew',
          playgroundExample: 'dot-calls',
          source: `struct Vec2 { x: U32; y: U32 }

fn Vec2::new(x: U32, y: U32) -> Vec2 {
    Vec2::{ x: x; y: y }
}

fn Vec2::translate(v: Vec2, dx: U32, dy: U32) -> Vec2 {
    Vec2::{ x: v.x + dx; y: v.y + dy }
}

fn Vec2::manhattan(v: Vec2) -> U32 {
    v.x + v.y
}

fn identity<t>(x: t) -> t { x }

pub fn main() -> U32 {
    Vec2::new(10, 12)
        .translate(8, 12)
        .manhattan()
        .identity::<U32>() // 42
}`,
        },
      },
      {
        id: 'numerics-table',
        heading: 'Built-in scalar types',
        paragraphs: [
          'Pick the integer or float width that matches your data. Integer arithmetic wraps cleanly, while division by zero always traps.',
        ],
        table: {
          headers: ['Type', 'Aliases & Suffixes', 'Behavior'],
          rows: [
            {
              col1: 'U8',
              col2: 'u8 · 255u8',
              col3: 'Unsigned 8-bit integer. Convert to `U32` with `u32_from_u8(b)`.',
            },
            {
              col1: 'I32 / U32',
              col2: 'i32, u32 · -42i32, 1_000u32',
              col3: 'Wrapping `+`, `-`, and `*`. Division by zero traps.',
            },
            {
              col1: 'I64 / U64',
              col2: 'i64, u64 · 9_000_000_000u64',
              col3: 'Pack and unpack 32-bit halves with `u32_pair`, `u32_low`, and `u32_high`.',
            },
            {
              col1: 'F32 / F64',
              col2: 'f32, f64 · 0.25f32, 6.02e23f64',
              col3: 'Standard IEEE-754 32-bit and 64-bit floating-point numbers.',
            },
            {
              col1: 'String / [U8; N]',
              col2: '"hello\\n", b"ABC", w"UTF16"',
              col3: 'Immutable byte sequences with `.len` and bounds-checked indexing.',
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
    lead: 'Model data with structs, tagged enums, opaque newtypes, and generics. The compiler checks every `match` expression so you handle all cases without vtables or dynamic dispatch.',
    sections: [
      {
        id: 'structs-and-enums',
        heading: 'Define variants, methods, and `Array<Enum>`',
        paragraphs: [
          'Separate named fields with newlines or semicolons (`;`), never commas. Attach methods directly with `fn Shape::area(...)`, store inline structs or enums directly in `Array<T>`, and iterate with `for s in shapes`. Both `Option<T>` and `Result<T, E>` are built into the prelude.',
        ],
        code: {
          filename: 'shapes.dew',
          playgroundExample: 'enums',
          source: `enum Shape {
    Empty
    Circle(U32)
    Rect { width: U32; height: U32 }
}

fn Shape::area(s: Shape) -> U32 {
    match s {
        Empty => 0
        Circle(r) => r * r * 3
        Rect { width; height } => width * height
    }
}

fn total_area(shapes: Ref<Array<Shape>>) -> U32 {
    var sum: U32 = 0
    for s in shapes {
        sum = sum + s.area()
    }
    sum
}`,
        },
      },
      {
        id: 'decorators-table',
        heading: 'Data layouts and compile-time guards',
        paragraphs: [
          'Structs can also own growable `Array<T>` fields with deterministic deep-copy semantics, while opaque newtypes and `#` directives enforce tighter type and platform boundaries.',
        ],
        table: {
          headers: ['Construct', 'Syntax', 'How it behaves'],
          rows: [
            {
              col1: 'Tuple',
              col2: 'let (a, b): (U32, Bool) = (42, true)',
              col3: 'Fixed-layout inline pair or group (2–4 scalar fields); destructures in `let` and `for (a, b) in pairs`.',
            },
            {
              col1: 'Struct & Owned Arrays',
              col2: 'struct Path { points: Array<Point>; mut scale: U32 }',
              col3: 'Nominal value record; mutable fields use `mut`, and owned `Array<T>` fields deep-copy on value pass/return.',
            },
            {
              col1: 'Opaque Newtype',
              col2: 'opaque enum Handle { Handle(U32) }',
              col3: 'Separates distinct nominal types at compile time with no runtime cost.',
            },
            {
              col1: 'Feature Guard',
              col2: '#feature(os == "linux")',
              col3: 'Includes or skips declarations by OS, target, or feature flag.',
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
    lead: 'Check bad inputs at the top of a function with `guard`, split parallel work with scoped `spawn` and `join`, and use 128-bit SIMD across native CPUs and WebAssembly.',
    sections: [
      {
        id: 'guards',
        heading: 'Validate inputs at the top with `guard`',
        paragraphs: [
          'A `guard` statement states a precondition right at the start of a function. If the condition fails, the function returns a fallback value or traps. When the compiler can prove a call site already satisfies the guard, it skips the check.',
        ],
        code: {
          filename: 'guards.dew',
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
        heading: 'Parallel work and SIMD',
        paragraphs: [
          'Because tasks are scoped to a block with `spawn` and `join`, child work always finishes before its parent frame reclaims memory.',
        ],
        table: {
          headers: ['Feature', 'Native targets', 'WebAssembly'],
          rows: [
            {
              col1: 'guard <cond> return/panic',
              col2: 'Inlined and removed when proven safe at direct call sites.',
              col3: 'Same behavior; `panic` traps cleanly.',
            },
            {
              col1: 'spawn / join',
              col2: 'Runs isolated task contexts on the native worker pool.',
              col3: 'Runs in deterministic serial order under WASI.',
            },
            {
              col1: '128-bit SIMD + auto-vec',
              col2: 'AVX2/FMA/BMI on x86-64, 128-bit NEON on AArch64, and opt-in `-Drvv=true` RVV 1.0 on RV64 (scalar RV64GC default).',
              col3: 'Lowers to WebAssembly SIMD 128 and FP16.',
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
    lead: 'Compile one codebase to static native executables, WASI components, or JavaScript bundles. When you need to call host functions or existing C and Rust libraries, declare them in an `extern` block.',
    sections: [
      {
        id: 'extern-blocks',
        heading: 'Call host or foreign code with `extern`',
        paragraphs: [
          'Because Dewdrop has no hidden module loader, every external boundary is declared explicitly. Link native objects with `--link-provider`, `--link-object`, or `dew.lock`.',
        ],
        code: {
          filename: 'ffi_host.dew',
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
        heading: 'Supported build targets',
        paragraphs: [
          'Switch between native machines and WebAssembly runtimes with a single `-Dtarget` flag.',
        ],
        table: {
          headers: ['Target flag', 'Output format', 'Notes'],
          rows: [
            {
              col1: '-Dtarget=x86_64',
              col2: 'ELF64 / Mach-O / PE',
              col3: 'x86-64-v3 default, static zero-libc Linux with on-demand runtime linking & DCE, plus full native macOS/Windows stdlib parity (`ws2_32.dll` on demand on Windows).',
            },
            {
              col1: '-Dtarget=aarch64',
              col2: 'ELF64 / Mach-O',
              col3: 'Optimizing AArch64 backend with 128-bit NEON auto-vectorization for Linux and Apple Silicon.',
            },
            {
              col1: '-Dtarget=riscv64',
              col2: 'ELF64 (LP64D)',
              col3: 'Scalar RV64GC default (SiFive U74 safe); add `-Drvv=true` for VLEN-agnostic RVV 1.0 auto-vectorization.',
            },
            {
              col1: '-Dtarget=wasm32-wasi',
              col2: 'WASI Preview 1 / 2',
              col3: 'Add `--wasi2` to emit WASI 0.2 components.',
            },
            {
              col1: '-Dtarget=wasm32-js',
              col2: '.wasm + .mjs + .d.ts',
              col3: 'Generates a typed ESM bundle with string and array marshalling.',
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
    shortTitle: 'stdlib (58 modules)',
    monoLabel: true,
    lead: 'Dewdrop includes 58 source modules for collections, packed byte buffers, SWAR/SIMD kernels, console I/O, files, CLI flags, networking, crypto, compression, JSON/YAML/TOML/CSV, ULP-gated math, atomics, and freestanding primitives—with type-namespaced methods across 39 modules.',
    sections: [
      {
        id: 'usage',
        heading: 'Automatic stdlib resolution & `dew.json`',
        paragraphs: [
          'You no longer need to pass `stdlib/*.dew` paths manually: `dew` scans your sources against `stdlib/manifest.json` and pulls in required stdlib modules and transitive dependencies automatically. You can also pin modules in `dew.json` via `"stdlib": ["io", "flags", "yaml"]`, or pass `--no-auto-stdlib` to opt out.',
        ],
        code: {
          filename: 'build_with_stdlib.sh',
          lang: 'sh',
          source: `# Automatically resolves referenced stdlib modules and links only what you use
dew run app.dew
dew build -o build/app app.dew`,
        },
      },
      {
        id: 'modules-table',
        heading: 'Core modules',
        table: {
          headers: ['Modules', 'Area', 'What they provide'],
          rows: [
            {
              col1: 'hash.dew · btree.dew · heap.dew · lru.dew',
              col2: 'Collections',
              col3: 'SWAR hash maps, B-trees, 4-ary heaps, LRU caches, tries, opaque `SlotKey` arenas, bloom filters, and Fenwick trees.',
            },
            {
              col1: 'bytes.dew · utf8.dew · binbuf.dew · swar.dew',
              col2: 'Bytes & UTF-8',
              col3: 'Packed 64B-aligned `Array<U8>`, SWAR/SIMD bulk byte & UTF-8 kernels, `StringList`, and typed binary codecs.',
            },
            {
              col1: 'io.dew · fs.dew · files.dew · path.dew',
              col2: 'Console & Files',
              col3: '`write`, `write_ln`, `read_in`, buffered streams, opaque `Dir`/`File` sync FS, atomic writes, and portable paths across Linux, macOS, Windows, and WASI.',
            },
            {
              col1: 'args.dew · flags.dew · env.dew · process.dew · platform.dew',
              col2: 'CLI & Process',
              col3: 'Cross-target args, `Flags::*` parser, env/temp dirs, child processes, and compile-time target/OS introspection.',
            },
            {
              col1: 'sockets.dew · net.dew · tls.dew · http.dew · url.dew',
              col2: 'Networking',
              col3: 'Opaque IPv4/IPv6 TCP & UDP sockets (Linux, macOS, Windows, WASI 0.2), Linux host OpenSSL TLS, HTTP/1.1 wire & redirect helpers, and URL parsing.',
            },
            {
              col1: 'json.dew · yaml.dew · toml.dew · csv.dew · semver.dew · uuid.dew · glob.dew',
              col2: 'Formats',
              col3: 'Zero-DOM tape/node-table JSON, YAML 1.2 (`YamlDoc::*`), TOML 1.0 (`TomlDoc::*`), RFC 4180 CSV, SemVer 2.0, UUID v4/v7, and path globs.',
            },
            {
              col1: 'crypto.dew · compress.dew · numbers.dew · math.dew',
              col2: 'Crypto, Zip & Math',
              col3: 'Zero-libc SHA-256/SHA-512, AVX2 BLAKE3, HKDF/PBKDF2, DEFLATE/zlib/gzip, Eisel-Lemire/Ryu floats, and ULP-gated transcendentals.',
            },
            {
              col1: 'atomic.dew · arena.dew · alloc_foundation.dew · ptr.dew',
              col2: 'Systems & Atomics',
              col3: '`Atomic*`, `SpinLock`, `RwSpinLock`, `Once`, `WaitGroup`, `SpscRing`, typed addresses, and freestanding allocators.',
            },
          ],
        },
      },
      {
        id: 'console-and-flags',
        heading: 'Build a CLI with `io.dew` and `Flags`',
        paragraphs: [
          'Combine `stdlib/io.dew` and `stdlib/flags.dew` to read command-line flags and standard input with the same code on native Linux, macOS, Windows, and WASI. Because `Flags` is a transparent alias for `Array<U8>`, call its methods with `Flags::...` qualification; `dew run greet.dew` resolves all stdlib dependencies automatically.',
        ],
        code: {
          filename: 'greet.dew',
          source: `pub fn main() -> I32 {
    let cli = Flags::new("greet", "Echo a line from stdin with a prefix.")
    Flags::str_flag(&cli, "prefix", 'p', "Output prefix")
    Flags::bool_flag(&cli, "help", 'h', "Show usage")

    if !Flags::parse(&cli) {
        let err: Array<U8> = []
        let _ = Flags::error(&cli, &err)
        let _ = write_err_ln_bytes(&err)
        return 2
    }
    if Flags::has(&cli, "help") {
        let usage: Array<U8> = []
        let _ = Flags::format_usage(&cli, &usage, "[OPTIONS]")
        let _ = write_bytes(&usage)
        return 0
    }

    let prefix: Array<U8> = []
    if !Flags::get(&cli, "prefix", &prefix) {
        let _ = bytes_append_string(&prefix, "Hello, ")
    }

    let line: Array<U8> = []
    match read_in(&line, 256u32) {
        Ok(Some(_)) => {
            let _ = write_bytes(&prefix)
            let _ = write_ln_bytes(&line)
            0
        }
        _ => {
            let _ = write_err_ln("greet: missing stdin line")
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
    lead: 'If you work in a JavaScript or TypeScript environment, `@dewlang/cli` runs the Dewdrop compiler, formatter, and debugger inside Node.js 20+ with no native install.',
    sections: [
      {
        id: 'npm-install',
        heading: 'Use it from the command line',
        paragraphs: [
          'Install the package globally to use the same `dew` commands on any machine that runs Node.js.',
        ],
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
        heading: 'Call the compiler from JavaScript or TypeScript',
        paragraphs: [
          'You can also import `compile` and `formatSource` directly to compile in-memory files, read diagnostics, or format code inside build tools and web apps.',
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
