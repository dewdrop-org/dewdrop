import { SELF_VERIFY_STATS } from './benchmarks';
import { STDLIB_MODULES } from './stdlib';

export interface DocTableRow {
  col1: string;
  col2: string;
  col3: string;
}

export interface DocCodeBlock {
  filename: string;
  lang?: 'dew' | 'sh' | 'js' | 'wat' | 'plain';
  playgroundExample?: string;
  source: string;
}

export interface DocCallout {
  title: string;
  body: string;
  tone?: 'note' | 'warning';
}

export interface DocSection {
  id: string;
  heading: string;
  paragraphs?: string[];
  steps?: string[];
  callout?: DocCallout;
  code?: DocCodeBlock;
  codes?: DocCodeBlock[];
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
    lead: 'Install Dewdrop in one command and compile Dew, Rust, Zig, C99, Lean 4, or K1 straight to static native binaries or WebAssembly.',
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
        heading: 'Targets, languages & inspection',
        paragraphs: [
          'Dewdrop lowers Dew (`.dew`), Rust (`.rs` / Cargo), Zig 0.17.1 (`.zig`), C99 (`.c`), Lean 4 (`.lean` / Lake), and K1 (`.k1`) directly into one shared 8×32-bit `InstructionTape` SSA IR — no AST, no LLVM — targeting four ISAs with unified `VEC_PLAN` auto-vectorization and built-in formal verification.',
        ],
        table: {
          headers: ['Command', 'Target / Mode', 'Output'],
          rows: [
            {
              col1: 'dew build -o app main.dew | main.rs | main.zig | main.k1',
              col2: 'Static Native (x86-64 / AArch64 / RV64)',
              col3: 'Compiles and links static executables (zero libc on Linux via `dewlink`) with AVX2/FMA, NEON, or RV64GC+Zba/Zbb (`--rvv` opt-in).',
            },
            {
              col1: 'dew test --cargo Cargo.toml',
              col2: 'Rust Cargo & Polyglot Tests',
              col3: 'Runs Rust `#[test]` suites (with SSA-tape NLL borrow checking and `FeCtVm` `build.rs`/proc-macros), Dew `test`, Zig `test`, and K1 `@test` blocks.',
            },
            {
              col1: 'dew cc -O3 -o hello hello.c',
              col2: 'C99 Direct-to-SSA',
              col3: 'Preprocesses (`c_pp.dew`) and compiles C99 directly into the shared SSA tape with demand-resolved pure-Dew `libc_*` modules (add `--prove-c-ub` for UB verification).',
            },
            {
              col1: 'dew lean --prove-strict proof.lean',
              col2: 'Native Lean 4 / Lake',
              col3: 'Checks and compiles native `.lean` files with the built-in CIC kernel, tactics, and `.olean` cache (or `dew lake build` for Lake workspaces).',
            },
            {
              col1: 'dew compile --target=wasm32-wasi -o hello.wasm hello.dew',
              col2: 'WASI Preview 1/2',
              col3: 'Standalone WebAssembly module with `VEC_PLAN` 128-bit Wasm SIMD and curated `wasm-opt` release passes.',
            },
            {
              col1: 'dew build --target=wasm-js -o dist/hello hello.dew',
              col2: 'JS / TS ESM',
              col3: 'Importable `.wasm`, `.mjs`, and `.d.ts` bundle.',
            },
            {
              col1: 'dew prove --prove-strict hello.dew',
              col2: 'Formal Verification',
              col3: 'Verifies first-class contracts (`requires`, `returns`, `invariant`, `decreases`, `prove`, `proof`, `spec fn`, `lemma`, `forall`, `by bmc(N)`) through the linear `K_CORE` proof-tape kernel with zero codegen and zero `assume`s (exit `4` on failure).',
            },
            {
              col1: 'dew dump ir hello.dew',
              col2: 'SSA Tape IR',
              col3: 'Prints the optimized `InstructionTape` SSA IR (add `--no-optimize` for raw lowering or `--guards` to inspect guard elision).',
            },
          ],
        },
      },
    ],
  },
  {
    slug: 'cli-and-packages',
    group: 'Getting Started',
    title: 'CLI, Debugging, Benchmarks & Packages',
    shortTitle: 'CLI, Debugger & Packages',
    lead: 'Dewdrop ships a self-hosted developer suite: compiler, native linker, debugger, test runner, benchmark harness, formatter, and disassembler, with no Zig or libc dependencies on Linux.',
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
              col3: 'Auto-discovers `dew.json`, auto-resolves stdlib modules (`--no-auto-stdlib` to opt out), accepts mixed `.dew`, `.rs`, `.zig`, `.c`, `.lean`, and `.k1` inputs (`--cargo`, `--zig-lib-dir`, `--lean-path`), supports `--prove`, and links static ELF64/Mach-O/PE or bare-metal ELF64 with DCE.',
            },
            {
              col1: 'dew cc [CC OPTIONS] [FILE ...]',
              col2: 'dew (C99 frontend)',
              col3: 'Direct-to-SSA C99 compiler with streaming preprocessor (`-E`, `-c`, `-O0..-O3`, `-g`, `-I`, `-D`, `-U`, `-ffreestanding`, `--prove-c-ub`) and 11 demand-resolved pure-Dew `libc_*` modules.',
            },
            {
              col1: 'dew lean / dew lake [DIR]',
              col2: 'dew (Lean 4 frontend)',
              col3: 'Checks and compiles native `.lean` modules (`--lean-path`, `--prove-strict`, `--check`, `--emit-obj`) or discovers and builds Lake workspaces (`lakefile.toml`/`lakefile.lean`) with `.olean`/`.dewolean` caching.',
            },
            {
              col1: 'dew prove [--prove-strict] [FILE ...]',
              col2: 'dew prove',
              col3: 'Runs standalone zero-codegen formal verification through the trusted linear `K_CORE` proof-tape checker (`proof_check.dew`). Under `--prove-strict`, every concrete non-`spec` function must carry verifiable proof obligations with zero `assume`s (`dew build --prove` promotes `K_CORE` facts into the optimizer).',
            },
            {
              col1: 'dewbug <binary>',
              col2: 'dewbug',
              col3: '100% self-hosted DWARF/PDB/DAP debugger (compile with `--debug-info=line` or `--debug-info=full`; `--opt=release --debug-info=full` emits byte-identical `.text`).',
            },
            {
              col1: 'dew test [--cargo Cargo.toml] [FILE ...]',
              col2: 'dewtest',
              col3: 'Polyglot test runner executing Dew `test "..."`, Rust `#[test]` (including Cargo crates/workspaces), Zig `test`, and K1 `@test` blocks natively or on WASI.',
            },
            {
              col1: 'dew bench path/to/bench.dew',
              col2: 'dewbench',
              col3: 'Runs `bench "..." { ... }` blocks with `black_box`, `--save`, `--compare`, and `--json`.',
            },
            {
              col1: 'dew fmt [--check] [FILE ...]',
              col2: 'dewfmt',
              col3: 'Formats Dew source in place, or verifies canonical formatting in CI.',
            },
            {
              col1: 'dewdis --wasm|--x86_64|--aarch64|--riscv64 <file>',
              col2: 'dewdis',
              col3: 'Pure-Dew disassembler for `.wasm` modules (WAT) and native `.o` objects.',
            },
            {
              col1: 'dew dump ir / --time-passes',
              col2: 'dewdrop',
              col3: 'Inspects lowered SSA tape IR (`--dump-ir`, `--guards`) or profiles per-phase compiler latency (`--time-passes`).',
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
        heading: 'Copy a value or borrow with `&T`',
        paragraphs: [
          'Passing an `Array<T>` by value gives the callee its own copy (with CFG last-use copy elision avoiding redundant copies when the caller never reads it again). To mutate in place with zero copy, pass `&items` to an **`&Array<U32>`** reference parameter—or dot-call directly on an owned `Array<T>` to auto-borrow.',
        ],
        code: {
          filename: 'borrows.dew',
          playgroundExample: 'borrows',
          source: `fn append_to_copy(items: Array<U32>, value: U32) -> U32 {
    items.push(value)     // mutates the callee's private copy only
}

// &Array<U32> borrows the caller's array without copying
fn append_in_place(items: &Array<U32>, value: U32) -> U32 {
    items.push(value)     // mutates the caller's array directly (zero copy)
}

pub fn main() -> U32 {
    let data: Array<U32> = [1, 2]
    let copy_len = append_to_copy(data, 99)
    // Dot-call auto-borrows owned Array<U32> -> &Array<U32>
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
        id: 'float-arrays',
        heading: 'Native `Array<F64>` and `Array<F32>` numeric loops',
        paragraphs: [
          'Floating-point arrays (`Array<F64>` and `Array<F32>`) are first-class growable arrays with native indexing, `&Array<F64>` borrows, `for` iteration, `stdlib/arrays.dew` sorting/search helpers, and mid-end `VEC_PLAN` SIMD auto-vectorization.',
        ],
        code: {
          filename: 'dot_f64.dew',
          playgroundExample: 'float-arrays',
          source: `local fn dot_f64(a: &Array<F64>, b: &Array<F64>) -> F64 {
    guard a.len != b.len return 0.0
    var acc: F64 = 0.0
    var i: U32 = 0
    while i < a.len {
        acc = acc + a[i] * b[i]
        i = i + 1
    }
    acc
}`,
        },
      },
      {
        id: 'region-table',
        heading: 'What the runtime checks',
        paragraphs: [
          'Every command runs with 256 bounded activation scratch slots (with profile-configurable capacity caps for tight environments). Native backends hoist `&T` / `&Array<T>` entry guards and outline cold traps so hot loops run at full register speed while invalid accesses still deterministically trap with exit code 70.',
        ],
        table: {
          headers: ['Primitive', 'How it works', 'If a check fails'],
          rows: [
            {
              col1: 'Array<T>',
              col2: 'Growable array of integers, `F32`/`F64`, `String`, `&T`, or inline structs/enums/tuples (structs may own `Array<T>` fields). `Array<U8>` is packed 1B/elem with 64B alignment & zeroed slack.',
              col3: 'Out-of-bounds access traps with exit code 70.',
            },
            {
              col1: '&Array<T>',
              col2: 'Checked borrow created with `&arr` (or auto-borrowed via dot-call) for zero-copy in-place mutation.',
              col3: 'Using a borrow after its frame returns traps with exit code 70.',
            },
            {
              col1: '&T',
              col2: 'Generational handle to one element or struct (`&arr[i]`, `&val`) supporting zero-copy field access and `ref_get` / `ref_set`.',
              col3: 'Survives array growth; traps with exit code 70 if used after its frame returns.',
            },
            {
              col1: 'recursive fn',
              col2: 'Opt-in recursion capped at a 256-frame depth limit, with tail-call optimization and shrink-wrapping.',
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
        heading: 'Bindings, `local` visibility & explicit math',
        paragraphs: [
          'Use `let` for values that stay fixed and `var` (or `let mut`) when a variable must change. Package files share one flat scope with no `import` statements; prefix declarations with **`local`** (`local fn`, `local const`, `local struct`, `local opaque enum`) to keep helpers strictly file-private without name collisions across files. Both sides of an arithmetic operator must have the exact same type.',
        ],
        code: {
          filename: 'numerics.dew',
          playgroundExample: 'local-newtypes',
          source: `/* File-private constants and helpers stay invisible to other package files */
local const BONUS_MASK: U32 = 0x3F
local const FLAG_BITS: U32 = 0b0010_1010

local fn compute_bonus(boost: Bool) -> U32 {
    if boost { FLAG_BITS & BONUS_MASK } else { 0 }
}

fn compute_score(boost: Bool) -> U32 {
    let base: U32 = 20
    let tag: U32 = 'A'            // character literal (Unicode scalar U32)
    base + compute_bonus(boost) + (tag - 'A')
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
          'Declare functions inside a type namespace (`fn Vec2::translate(...)`) or as free functions, and call them positionally or with dot syntax (`v.translate(...)`). Method lookup checks `Type::method` first, automatically aliases `T` ↔ `&T` receivers on structs, opaque newtypes (including all array-backed stdlib types like `HashMap` and `Flags`), arrays, and element refs, and lets chains span multiple lines without parentheses. User-defined transparent `type` aliases use explicit `Alias::method(...)` qualification.',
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
        heading: 'Built-in scalar & literal types',
        paragraphs: [
          'Pick the integer or float width that matches your data. Hex (`0xFF`), binary (`0b1010`), char (`\'a\'`, `\'\\n\'`), byte array (`b"..."`), and UTF-16LE (`w"..."`) literals are built in; integer arithmetic wraps cleanly while division by zero always traps.',
        ],
        table: {
          headers: ['Type', 'Aliases & Literals', 'Behavior'],
          rows: [
            {
              col1: 'U8',
              col2: "u8 · 255u8 · b'A' · b'\\n' · 0xFFu8 · 0b1111_0000u8",
              col3: 'Unsigned 8-bit integer with first-class `b\'x\'` byte character literals. Convert to `U32` with `u32_from_u8(b)`.',
            },
            {
              col1: 'I32 / U32',
              col2: "i32, u32 · -42i32, 1_000u32, 'a', '\\n'",
              col3: 'Wrapping `+`, `-`, and `*`. Character literals evaluate to Unicode scalar `U32`. Division by zero traps.',
            },
            {
              col1: 'I64 / U64',
              col2: 'i64, u64 · 9_000_000_000u64',
              col3: 'Pack and unpack 32-bit halves with `u32_pair`, `u32_low`, and `u32_high`.',
            },
            {
              col1: 'F16 / F32 / F64',
              col2: 'f16, f32, f64 · 0.25f32, 6.02e23f64',
              col3: 'IEEE-754 floating-point numbers with first-class `Array<F32>` / `Array<F64>` and SIMD support.',
            },
            {
              col1: 'String / StrView / [U8; N] / [U16; N]',
              col2: '"hello\\n", b"ABC", w"UTF16"',
              col3: 'Immutable UTF-8 strings, first-class zero-copy `StrView` (accepting `String` or `&Array<U8>`), byte arrays (`b"..."`), and UTF-16LE literals (`w"..."`) with unified `.len` and bounds-checked indexing.',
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

fn total_area(shapes: &Array<Shape>) -> U32 {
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
        heading: 'Data layouts, opaque newtypes & `#` decorators',
        paragraphs: [
          'Structs can own growable `Array<T>` fields with deterministic deep-copy semantics. Decorators always use `#` (`#repr`, `#align`, `#non_zero`, `#section`, `#locality`, `#feature`, `#impl`), never `@`, and precede visibility modifiers like `pub` or `local`.',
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
              col1: 'Opaque Thin Newtype',
              col2: 'opaque enum Handle { Handle(U32) }',
              col3: 'Single-variant tuple enum erases completely to its inner scalar with zero tag word or runtime overhead.',
            },
            {
              col1: 'Capability Decorators',
              col2: '#impl(eq | ord | hash | default | and | or | logical_and | logical_or | add | sub | mul | div | rem | neg)',
              col3: 'Attaches zero-vtable static capabilities to concrete `fn Type::name` methods; enforces `<T: ord>`, `<K: eq + hash>`, and `<T: add + sub + default>` generic bounds and enables `<`, `==`, `&`, `|`, `&&`, `||`, `+`, `-`, `*`, `/`, `%`, unary `-`, and `&T` operations.',
            },
            {
              col1: 'Memory Layout',
              col2: '#repr(C) · #align(64) · #non_zero',
              col3: 'Controls C ABI struct layout, cache-line alignment, and niche optimization for `Option<T>`.',
            },
            {
              col1: 'Placement & Platform',
              col2: '#feature(os == "linux") · #locality("hot") · #section(".boot")',
              col3: 'Conditionally includes declarations by target/OS/flag, clusters hot functions for `dewlink`, or places bare-metal symbols in custom ELF sections.',
            },
          ],
        },
      },
      {
        id: 'impl-decorators',
        heading: 'Zero-vtable `#impl(...)` methods & generic constraints',
        paragraphs: [
          'Instead of trait objects or vtables, Dew uses `#impl(<class>)` decorators (`eq`, `ord`, `hash`, `default`, `and`, `or`, `logical_and`, `logical_or`, `add`, `sub`, `mul`, `div`, `rem`, `neg`) on concrete type-namespaced methods (`fn Type::name`) paired with monomorphized type-variable constraints like `<T: ord>` and `<K: eq + hash>`. Every class accepts value (`T`) or borrowed (`&T`) parameters (except `default`), automatically coerces `T` ↔ `&T`, and inlines + SROAs away on native targets.',
          'Built-in integers, floats, and `Bool` satisfy their natural capabilities out of the box (with `String` and `StrView` implemented in `stdlib/bytes.dew`), and `stdlib/sort.dew` provides `Array::sort<T: ord>`, `Array::is_sorted<T: ord>`, and `Array::binary_search<T: ord>`. Formal verification uses first-class contextual keywords (`requires`, `returns`, `invariant`, `decreases`, `prove`, `proof`) rather than `#` decorators.',
        ],
        code: {
          filename: 'impl_sort.dew',
          playgroundExample: 'impl-sort',
          source: `struct Task { priority: I32; id: I32 }

#impl(ord)
pub fn Task::cmp(a: &Task, b: &Task) -> I32 {
    if a.priority < b.priority { return -1 }
    if a.priority > b.priority { return 1 }
    if a.id < b.id { -1 } else if a.id > b.id { 1 } else { 0 }
}

struct Perms { bits: U32 }

#impl(and)
pub fn Perms::and(a: &Perms, b: &Perms) -> Perms {
    Perms::{ bits: a.bits & b.bits }
}

#impl(or)
pub fn Perms::or(a: &Perms, b: &Perms) -> Perms {
    Perms::{ bits: a.bits | b.bits }
}

fn mask_both<T: and + or>(a: T, b: T, mask: T) -> T {
    (a | b) & mask
}`,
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
        heading: 'Parallel work, unified `VEC_PLAN` SIMD & recursion',
        paragraphs: [
          'Because tasks are scoped to a block with `spawn` and `join`, child work always finishes before its parent frame reclaims memory. Counted numeric loops lower once into the shared mid-end `VEC_PLAN` IR and emit vector code across all four backends.',
        ],
        table: {
          headers: ['Feature', 'Native targets', 'WebAssembly'],
          rows: [
            {
              col1: 'guard <cond> return/panic',
              col2: 'Elided when proven safe at direct call sites; inspect with `--guards`.',
              col3: 'Same behavior; `panic` traps cleanly with exit code 70.',
            },
            {
              col1: 'spawn / join',
              col2: 'Runs isolated task contexts on the native worker pool.',
              col3: 'Runs in deterministic serial order under WASI.',
            },
            {
              col1: 'VEC_PLAN + 128-bit SIMD',
              col2: 'AVX2/FMA/BMI on x86-64, 128-bit NEON on AArch64, and opt-in `--rvv` VLEN-agnostic RVV 1.0 on RV64.',
              col3: 'Shares the same `VEC_PLAN` mid-end lowering to 128-bit WebAssembly SIMD and FP16.',
            },
            {
              col1: 'recursive fn',
              col2: 'Bounded 256-frame recursion with tail-call optimization, shrink-wrapping, and 1-level self-inlining.',
              col3: 'Bounded 256-frame recursion with deterministic depth-limit traps.',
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
        heading: '4-ISA compiler architecture & supported targets',
        paragraphs: [
          'All three native backends (`x86_64`, `aarch64`, `riscv64`) compile through 4-phase backward register-allocating emitters (segmented liveness, Belady MIN eviction, 1-step forwarding, `10^loop_depth` spill weighting) and share the `VEC_PLAN` mid-end with `wasm32`. Switch targets with a single `--target` flag.',
        ],
        table: {
          headers: ['Target flag', 'Output format', 'Notes'],
          rows: [
            {
              col1: '--target=x86_64',
              col2: 'ELF64 / Mach-O / PE',
              col3: '4-phase backward emitter, x86-64-v3 (AVX2/FMA/BMI) default, static zero-libc Linux via `dewlink`, plus full native macOS/Windows stdlib parity.',
            },
            {
              col1: '--target=aarch64',
              col2: 'ELF64 / Mach-O',
              col3: '4-phase backward emitter with unified `VEC_PLAN` 128-bit NEON auto-vectorization for Linux, Android, and Apple Silicon.',
            },
            {
              col1: '--target=riscv64',
              col2: 'ELF64 (LP64D)',
              col3: '4-phase backward emitter with Zba/Zbb bitmanip enabled by default (`--no-zba --no-zbb` for pure RV64GC); add `--rvv` for RVV 1.0 or `--os=none --profile=kernel` for S-mode/OpenSBI bare-metal ELF64.',
            },
            {
              col1: '--target=wasm32-wasi',
              col2: 'WASI Preview 1 / 2',
              col3: 'Add `--wasi2` (or `--target=wasm32-wasip2`) to emit WASI 0.2 components; shares `VEC_PLAN` 128-bit Wasm SIMD lowering.',
            },
            {
              col1: '--target=wasm32-unknown',
              col2: 'Core Wasm (.wasm)',
              col3: 'Standalone multi-memory Wasm module. Pair with `freestanding;` for zero runtime imports (see **Wasm Freestanding ABI**).',
            },
            {
              col1: '--target=wasm32-js',
              col2: '.wasm + .mjs + .d.ts',
              col3: 'Generates a typed ESM bundle with string and array marshalling.',
            },
          ],
        },
      },
    ],
  },
  {
    slug: 'wasm-freestanding-abi',
    group: 'Standard Library & Targets',
    title: 'WebAssembly Freestanding ABI Tutorial',
    shortTitle: 'Wasm Freestanding ABI',
    lead: 'Build zero-runtime, zero-import WebAssembly modules with `freestanding;` and `--target=wasm32-unknown`. Learn the two-memory contract, the compiler-provided host stack API, passive-data UTF-8 strings, and how complicated `#repr(C)` structs are returned on the stack via `sret`.',
    sections: [
      {
        id: 'overview',
        heading: 'When to use freestanding Wasm',
        paragraphs: [
          'If you want automatic JavaScript and TypeScript bindings for Dew’s managed collections, compile with `--target=wasm-js`. Reach for `freestanding;` with `--target=wasm32-unknown` when you want a tiny, standalone core Wasm module with **zero checked-runtime (`rt.*`) imports**—ideal for plugins, compute/DSP kernels, custom JS/Rust/Go/Wasmtime embedders, or writing a runtime itself.',
          'Place `freestanding;` as the very first tokens of your first source file and compile directly to a `.wasm` binary. Neither `dew compile` nor `dew build` links the checked runtime for `wasm32-unknown`.',
        ],
        code: {
          filename: 'build.sh',
          lang: 'sh',
          source: `# Compile a freestanding Dew module straight to a standalone core Wasm binary
dew compile --target=wasm32-unknown -o abi_demo.wasm abi_demo.dew

# Equivalent: dew build emits the core module directly for wasm32-unknown
dew build --target=wasm32-unknown -o abi_demo.wasm abi_demo.dew`,
        },
      },
      {
        id: 'abi-contract',
        heading: 'The binary contract: two memories, globals & types',
        paragraphs: [
          'A `freestanding;` Wasm module strips all implicit scratch marks, restores, recursion counters, and checked-runtime calls. Every `export fn` and `pub fn` is exported under its exact Dew name, private `fn` stays internal, and only explicit `extern "<ns>"` blocks you declare appear as Wasm imports.',
          'To keep host data completely isolated from internal runtime state, the compiler defines and exports **two** linear memories (each starting at 1 page / 64 KiB, completely zeroed at startup): **memory `0` (`"memory"`)** is untouched by the host ABI and reserved for low-level internal storage (`extern "dew.raw"` `load*`/`store*`), while **memory `1` (`"$application"`)** is the dedicated host-facing stack used by `Ptr<T>`/`MutPtr<T>`, `raw_read`/`raw_write`/`raw_mem_*`, strings, local stack allocations, and `#repr(C)` structs.',
        ],
        callout: {
          tone: 'note',
          title: 'On-demand host stack & true void () returns',
          body: 'The compiler only emits the host stack pointer global (`$__host_sp`) and the `__dew_stack_*` exports when your module actually uses the host stack, strings, `#repr(C)` structs, or stack locals—minimal scalar/memory-0 modules emit no extra globals or exports. Exported `-> Unit` and `sret` functions emit true WebAssembly void `()` (0 results), matching `extern` `-> Unit` imports.',
        },
        table: {
          headers: ['Dew boundary type', 'Wasm signature', 'Host contract (JS / embedder)'],
          rows: [
            {
              col1: 'Bool · U8 · U16 · U32 · USize',
              col2: 'i32',
              col3: 'Unsigned / zero-extended (`USize` is 32-bit on `wasm32`). In JS, normalize unsigned `U32`/`USize` returns with `>>> 0` and `Bool` with `!== 0`.',
            },
            {
              col1: 'I8 · I16 · I32 · ISize',
              col2: 'i32',
              col3: 'Signed two’s complement; Dew sign-extends narrow `I8`/`I16` parameters on entry.',
            },
            {
              col1: 'U64 · I64',
              col2: 'i64',
              col3: 'Passed and returned as `BigInt` in JS (use `BigInt.asUintN(64, v)` for unsigned `U64`).',
            },
            {
              col1: 'F32 · F64',
              col2: 'f32 · f64',
              col3: 'Standard IEEE-754 numbers (`number` in JS).',
            },
            {
              col1: 'opaque enum Id { Id(U32) }',
              col2: 'Inner scalar',
              col3: 'Single-variant, single-payload tuple enums erase completely to their inner scalar with zero tag word.',
            },
            {
              col1: 'Unit (return only)',
              col2: '() (void)',
              col3: 'Zero Wasm results for both exported Dew `-> Unit` functions (`undefined` in JS) and `extern` `-> Unit` imports.',
            },
            {
              col1: 'Ptr<T> · MutPtr<T>',
              col2: 'i32',
              col3: 'Byte offset in memory `1` (`$application`). Works with `stdlib/ptr.dew` directly in freestanding mode.',
            },
            {
              col1: 'String',
              col2: 'i32',
              col3: 'Pointer to UTF-8 byte `0` in memory `1` (`$application`), preceded by a 4-byte LE `byte_len` at `ptr - 4` and terminated by `0x00` at `ptr + len`.',
            },
            {
              col1: '#repr(C) struct (param)',
              col2: 'i32',
              col3: 'Pointer to a caller-allocated struct in memory `1` (`$application`), matching `sizeof`/`alignof`/`offsetof`.',
            },
            {
              col1: '#repr(C) struct (return)',
              col2: 'leading param 0: i32 -> ()',
              col3: 'Caller allocates the output slot on `$application` and passes its offset as the **first** Wasm argument (`$out`); the function writes the struct and returns void `()`.',
            },
          ],
        },
      },
      {
        id: 'host-stack-api',
        heading: 'The built-in host stack & globals (what functions to call)',
        paragraphs: [
          'You do **not** need to write a stack allocator by hand. Whenever a freestanding Wasm module uses strings, `#repr(C)` structs, `host_stack_*`, or local stack buffers, the compiler emits a mutable Wasm global stack pointer (`$__host_sp`, global `0`, initialized to `64` so addresses `0..63` stay reserved as a null-pointer guard) and exports four host stack functions operating on memory `1` (`$application`).',
          'Guest Dew code gets matching built-in intrinsics (`host_stack_save`, `host_stack_alloc`, `host_stack_restore`, `host_stack_reset`) with zero boilerplate, plus direct Wasm global intrinsics (`host_sp_get`, `host_sp_set`, `global_get`, `global_set`) for scalar `static` and `static mut` globals. Allocations automatically call `memory.grow 1` when needed, and invalid restores (`mark < 64` or `mark > sp`) or non-power-of-two alignments trap deterministically.',
        ],
        table: {
          headers: ['Host export (Wasm)', 'Guest intrinsic (Dew)', 'Behavior on memory 1 (`$application`)'],
          rows: [
            {
              col1: '__dew_stack_save() -> i32',
              col2: 'host_stack_save() -> USize',
              col3: 'Returns the current `$__host_sp` watermark (starts at `64`).',
            },
            {
              col1: '__dew_stack_alloc(size, align) -> i32',
              col2: 'host_stack_alloc(size, align) -> USize',
              col3: 'Aligns `$__host_sp` up to `align` (power of two), grows memory `1` if needed, advances `$__host_sp`, and returns the allocated offset.',
            },
            {
              col1: '__dew_stack_restore(mark) -> ()',
              col2: 'host_stack_restore(mark) -> Unit',
              col3: 'Rewinds `$__host_sp` to `mark`, reclaiming the whole frame in O(1). Traps if `mark < 64` or `mark > sp`.',
            },
            {
              col1: '__dew_stack_reset() -> ()',
              col2: 'host_stack_reset() -> Unit',
              col3: 'Resets `$__host_sp` back to `64` (useful between top-level host requests).',
            },
            {
              col1: '— (Wasm globals)',
              col2: 'global_get(G) / unsafe { global_set(G, v) }',
              col3: 'Reads or updates a scalar `static` / `static mut` Wasm global (`host_sp_get` / `host_sp_set` target global `0`).',
            },
          ],
        },
        codes: [
          {
            filename: 'abi_demo.dew (globals & stack)',
            lang: 'dew',
            source: `freestanding;

// Scalar static mut lowers directly to a mutable WebAssembly global.
static mut CALL_COUNT: U32 = 0u32

export fn next_call_id() -> U32 {
    let next = unsafe { global_get(CALL_COUNT) } + 1u32
    unsafe { global_set(CALL_COUNT, next) }
    next
}

// Guest code can allocate directly on memory 1 ($application) using host_stack_alloc.
export fn alloc_scratch_u64(val: U64) -> USize {
    let p = host_stack_alloc(8usize, 8usize)
    unsafe { raw_write::<U64>(p, val) }
    p
}`,
          },
          {
            filename: 'host_frame.mjs',
            lang: 'js',
            source: `// Wrap every host call in a save/restore frame on memory 1 ($application).
function withStackFrame(wasm, fn) {
  const mark = wasm.__dew_stack_save() >>> 0;
  try {
    return fn();
  } finally {
    wasm.__dew_stack_restore(mark);
  }
}`,
          },
        ],
      },
      {
        id: 'strings',
        heading: 'Passing and extracting UTF-8 strings',
        paragraphs: [
          'Ordinary `"..."` string literals, `const` strings, and `b"..."` byte arrays work directly in `freestanding;` Wasm with **zero checked-runtime imports**. The compiler stores literal bytes in a **WebAssembly passive data segment** (keeping both `memory` and `$application` completely zeroed at startup) and copies a literal onto memory `1`’s stack on demand with `memory.init`.',
          'Every `String` crossing the freestanding ABI uses a single 32-bit pointer `ptr` into memory `1` (`$application`) with a length prefix and trailing NUL byte: `[u32 byte_len (4B LE)][UTF-8 bytes...][0x00]`, where `ptr` points directly to byte `0` of the UTF-8 payload (`ptr - 4` holds `byte_len`, `ptr + byte_len` holds `0`). To read a returned string in JS, read `len` at `ptr - 4` and decode `[ptr .. ptr + len)` from a **fresh** `wasm["$application"].buffer`.',
        ],
        codes: [
          {
            filename: 'abi_demo.dew (strings)',
            lang: 'dew',
            source: `const PREFIX: String = "Hello, "

// Returning a string literal copies from the passive data segment onto $application.
export fn get_greeting() -> String {
    "Hello, Dewdrop 💧!"
}

// Build a dynamic string in [u32 len][utf8...][0] format on memory 1 ($application).
export fn concat_greeting(name: String) -> String {
    let p_len = usize_from_u32(PREFIX.len)
    let n_len = usize_from_u32(name.len)
    let total = p_len + n_len + 1usize
    let base = host_stack_alloc(4usize + total + 1usize, 4usize)
    let out = base + 4usize
    unsafe {
        raw_write::<U32>(base, u32_from_usize_trunc(total))
        raw_mem_copy(out, str_ptr(PREFIX), p_len)
        raw_mem_copy(out + p_len, str_ptr(name), n_len)
        raw_write::<U8>(out + p_len + n_len, b'!')
        raw_write::<U8>(out + total, 0u8)
        str_from_ptr(out)
    }
}`,
          },
          {
            filename: 'host_strings.mjs',
            lang: 'js',
            source: `const utf8Enc = new TextEncoder();
const utf8Dec = new TextDecoder('utf-8');

function pushString(wasm, str) {
  const raw = utf8Enc.encode(str);
  const base = wasm.__dew_stack_alloc(4 + raw.length + 1, 4) >>> 0;
  // Always read wasm["$application"].buffer fresh — memory.grow detaches older views!
  const dv = new DataView(wasm['$application'].buffer);
  const u8 = new Uint8Array(wasm['$application'].buffer);
  dv.setUint32(base, raw.length, true);
  u8.set(raw, base + 4);
  u8[base + 4 + raw.length] = 0;
  return base + 4;
}

function readString(wasm, ptr) {
  const p = ptr >>> 0;
  if (p === 0) return null;
  const dv = new DataView(wasm['$application'].buffer);
  const u8 = new Uint8Array(wasm['$application'].buffer);
  const len = dv.getUint32(p - 4, true);
  return utf8Dec.decode(u8.subarray(p, p + len));
}

const greeting = withStackFrame(wasm, () => {
  const namePtr = pushString(wasm, 'Wasm');
  return readString(wasm, wasm.concat_greeting(namePtr)); // "Hello, Wasm!"
});`,
          },
        ],
      },
      {
        id: 'structs-on-stack',
        heading: 'Returning complicated `#repr(C)` structs on the stack (`sret`)',
        paragraphs: [
          'Freestanding Wasm supports `#repr(C)` structs directly in function signatures—including nested structs, mixed scalar widths, `String` fields, and inline `[U8; N]` arrays—using the same **caller-allocated leading `sret`** convention as C and Rust on `wasm32-unknown-unknown`.',
          'In Dew, return the struct by value (`export fn build_report(...) -> Report`). In WebAssembly, the compiler adds a hidden first parameter `$out: i32` pointing to caller-allocated memory in `$application` and changes the Wasm return type to void `()`. Export `sizeof`, `alignof`, and `offsetof` queries (each folds to a single `i32.const`) so the host reads every field at the exact compiler-computed byte offset without guessing padding.',
        ],
        table: {
          headers: ['Field', 'Type', 'Byte offset in `$application` (wasm32 `#repr(C)`)'],
          rows: [
            {
              col1: 'header',
              col2: 'Header (`U16`, `U8`, pad 1B, `U32`)',
              col3: 'Offset `0` (8 bytes; `version` @ +0, `flags` @ +2, `id` @ +4).',
            },
            {
              col1: 'total',
              col2: 'U64',
              col3: 'Offset `8` (8-byte aligned little-endian unsigned 64-bit integer).',
            },
            {
              col1: 'score',
              col2: 'F64',
              col3: 'Offset `16` (8-byte aligned IEEE-754 double).',
            },
            {
              col1: 'label',
              col2: 'String (`i32` ptr in `$application`)',
              col3: 'Offset `24` (4-byte pointer to `[len][utf8...][0]` on the same stack frame).',
            },
            {
              col1: 'tag',
              col2: '[U8; 4]',
              col3: 'Offset `28` (4 inline bytes → **32 bytes total, align 8**).',
            },
          ],
        },
        codes: [
          {
            filename: 'abi_demo.dew (structs)',
            lang: 'dew',
            source: `#repr(C)
struct Header {
    version: U16
    flags: U8
    id: U32
}

#repr(C)
struct Report {
    header: Header
    total: U64
    score: F64
    label: String
    tag: [U8; 4]
}

// Layout queries fold to i32.const on wasm32 — query once at startup.
export fn report_size() -> USize { sizeof::<Report>() }
export fn report_align() -> USize { alignof::<Report>() }
export fn report_off_header() -> USize { offsetof::<Report>("header") }
export fn report_off_total() -> USize { offsetof::<Report>("total") }
export fn report_off_score() -> USize { offsetof::<Report>("score") }
export fn report_off_label() -> USize { offsetof::<Report>("label") }
export fn report_off_tag() -> USize { offsetof::<Report>("tag") }
export fn header_off_version() -> USize { offsetof::<Header>("version") }
export fn header_off_flags() -> USize { offsetof::<Header>("flags") }
export fn header_off_id() -> USize { offsetof::<Header>("id") }

fn make_header(id: U32) -> Header {
    Header::{ version: 2u16; flags: 5u8; id: id }
}

// Wasm signature: (param $out i32, name i32, id i32, total i64, score f64) -> ()
export fn build_report(name: String, id: U32, total: U64, score: F64) -> Report {
    let _ = next_call_id()
    Report::{
        header: make_header(id)
        total: total
        score: score
        label: concat_greeting(name)
        tag: b"DEW\\0"
    }
}

// Passing a #repr(C) struct back into Dew takes its i32 offset in $application.
export fn sum_report_fields(r: Report) -> U64 {
    let id = u64_from_u32(r.header.id)
    let label_len = u64_from_u32(r.label.len)
    let first_tag = u64_from_u32(u32_from_u8(r.tag[0]))
    r.total + id + label_len + first_tag
}`,
          },
          {
            filename: 'host_struct.mjs',
            lang: 'js',
            source: `import fs from 'node:fs/promises';

const wasmBytes = await fs.readFile('./abi_demo.wasm');
const { instance } = await WebAssembly.instantiate(wasmBytes);
const wasm = instance.exports;

// Read #repr(C) layout once at startup (size: 32, align: 8)
const layout = {
  size: wasm.report_size() >>> 0,
  align: wasm.report_align() >>> 0,
  header: wasm.report_off_header() >>> 0,
  total: wasm.report_off_total() >>> 0,
  score: wasm.report_off_score() >>> 0,
  label: wasm.report_off_label() >>> 0,
  tag: wasm.report_off_tag() >>> 0,
  hdrVersion: wasm.header_off_version() >>> 0,
  hdrFlags: wasm.header_off_flags() >>> 0,
  hdrId: wasm.header_off_id() >>> 0,
};

function callBuildReport(name, id, total, score) {
  return withStackFrame(wasm, () => {
    const out = wasm.__dew_stack_alloc(layout.size, layout.align) >>> 0;
    const namePtr = pushString(wasm, name);

    // Leading sret argument ($out) comes first; return value is void (undefined)
    wasm.build_report(out, namePtr, id >>> 0, BigInt(total), score);

    // Re-read $application.buffer AFTER calling into Wasm
    const dv = new DataView(wasm['$application'].buffer);
    const bytes = new Uint8Array(wasm['$application'].buffer);
    const hdr = out + layout.header;
    const labelPtr = dv.getUint32(out + layout.label, true);

    return {
      header: {
        version: dv.getUint16(hdr + layout.hdrVersion, true),
        flags: dv.getUint8(hdr + layout.hdrFlags),
        id: dv.getUint32(hdr + layout.hdrId, true),
      },
      total: dv.getBigUint64(out + layout.total, true),
      score: dv.getFloat64(out + layout.score, true),
      label: readString(wasm, labelPtr),
      tag: Array.from(bytes.subarray(out + layout.tag, out + layout.tag + 4)),
      checksum: wasm.sum_report_fields(out),
    };
  });
}

console.log(callBuildReport('Wasm', 77, 12345678901234567n, 98.5));`,
          },
        ],
      },
      {
        id: 'call-order',
        heading: 'Host lifecycle: what to call, in order',
        paragraphs: [
          'Whether your host is JavaScript, Rust (`wasmtime`), Go (`wazero`), or C, follow the same five-step sequence on every call into a freestanding Wasm module:',
        ],
        steps: [
          '**Instantiate once:** Pass only your own `extern` namespaces (or none at all). Both `memory` (0) and `$application` (1) start zeroed with zero `rt.*` or WASI imports.',
          '**Query `#repr(C)` layout constants once:** Cache `sizeof`, `alignof`, and `offsetof` exports at startup so your host never hardcodes C struct alignment or padding.',
          '**Open a host stack frame before each call:** Call `const mark = wasm.__dew_stack_save() >>> 0` and wrap the call in `try { ... } finally { wasm.__dew_stack_restore(mark) }`.',
          '**Stage inputs & reserve `sret` slots:** Call `wasm.__dew_stack_alloc(size, align)` on `$application` for any input strings, input structs, or leading `sret` output struct, copy input bytes in, and invoke the Dew export (passing `$out` as argument `0` for struct returns).',
          '**Re-acquire `wasm["$application"].buffer` before reading outputs:** Because `__dew_stack_alloc` or guest `host_stack_alloc` may invoke `memory.grow 1`, always create fresh `DataView` / `Uint8Array` views *after* the Wasm call returns, extract all strings and struct fields into host values, and let `finally` call `wasm.__dew_stack_restore(mark)`.',
        ],
      },
      {
        id: 'sharp-edges',
        heading: 'Sharp edges & freestanding rules to keep in mind',
        paragraphs: [
          'Freestanding Wasm stays intentionally close to raw WebAssembly. Keep these six rules in mind to avoid subtle bugs:',
        ],
        table: {
          headers: ['Rule / Gotcha', 'What happens', 'What to do instead'],
          rows: [
            {
              col1: 'Detached ArrayBuffer',
              col2: 'Any `memory.grow 1` inside `__dew_stack_alloc` or guest `host_stack_alloc` detaches previously created JS `Uint8Array` / `DataView` views.',
              col3: 'Never cache `wasm["$application"].buffer` across calls; construct fresh views right after each Wasm call returns.',
            },
            {
              col1: 'Multi-memory & bulk-memory',
              col2: 'Freestanding modules export `memory` (0) and `$application` (1) and use `memory.copy` / `memory.init` (enabled by default in Node.js 20+, modern browsers, and Wasmtime).',
              col3: 'If embedding an older Wasm engine or disassembler, enable the multi-memory and bulk-memory proposals (`wasm2wat --enable-all`).',
            },
            {
              col1: 'addr_of(static) on Wasm',
              col2: 'Scalar `static` / `static mut` items live in Wasm globals, which have no linear-memory address, so `addr_of(G)` is rejected at compile time on Wasm.',
              col3: 'Read and write scalar globals with `global_get(G)` and `unsafe { global_set(G, v) }`, or store addressable state in memory `0` / `1`.',
            },
            {
              col1: 'Non-constant `/` and `%`',
              col2: 'Ordinary integer division/remainder inserts a `numeric_trap` guard, which freestanding rejects unless the divisor is a nonzero constant.',
              col3: 'Check `b == 0` yourself and call `extern "dew.raw"` `u32_div_nonzero` / `u32_rem_nonzero`.',
            },
            {
              col1: 'JS unsigned sign bits',
              col2: 'WebAssembly `i32` values arrive in JS as signed 32-bit ints, so pointers or `U32` values above `2^31 - 1` look negative.',
              col3: 'Always apply `>>> 0` on returned `U32`/`USize` values and `BigInt.asUintN(64, v)` on `U64` values.',
            },
            {
              col1: 'Stack frame lifetime',
              col2: 'Pointers to returned strings or structs in `$application` are invalidated as soon as `__dew_stack_restore(mark)` or `__dew_stack_reset()` runs.',
              col3: 'Decode strings and copy struct fields into host objects before restoring the stack mark.',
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
dew compile --target=wasm32-wasi -o main.wasm main.dew
dew compile --target=x86_64 --os=linux -o main.o main.dew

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
          lang: 'js',
          source: `import { compile, formatSource } from '@dewlang/cli';

const result = await compile({
  args: ['--target=wasm32-wasi', 'main.dew'],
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
  {
    slug: 'formal-verification',
    group: 'Language Guide',
    title: 'Formal Verification (`--prove` / `--prove-strict`)',
    shortTitle: 'Formal Verification',
    lead: `Dewdrop formally verifies 100% of its own codebase (${SELF_VERIFY_STATS.totalFiles}/${SELF_VERIFY_STATS.totalFiles} .dew files, 0 assumes) natively — plus C99 UB (--prove-c-ub) and native Lean 4 (.lean) — using a linear K_CORE proof-tape kernel and zero external proof assistants.`,
    sections: [
      {
        id: 'overview',
        heading: 'First-class proof statements',
        paragraphs: [
          'Formal verification in Dew uses contextual keywords (zero `#` decorators and zero `result` keyword). Without `--prove`, proof statements are lex-validated and skipped with zero compile-time, RSS, or codegen impact. Passing `--prove`, `--prove-only` (`dew prove`), or `--prove-strict` lowers proof statements into a parallel `proof_side` side-table, synthesizes a flat 4-word `PROOF_TAPE`, and replays every step through the small, non-recursive linear kernel `proof_check.dew`.',
          'Under `--prove-strict`, every concrete non-`spec` function and proof/lemma unit must carry at least one verifiable formal obligation (`returns`, `invariant`, `decreases`, or `prove`) and **zero `assume` statements**. Any unclosed obligation or `[UNDECIDED]` verdict aborts compilation before code emission with exit code `4`.',
        ],
        table: {
          headers: ['Form', 'Placement', 'Purpose'],
          rows: [
            {
              col1: 'requires <pure Bool>',
              col2: 'Function header',
              col3: 'Precondition checked at callers and imported as a `K_CORE` `PF_ASSUME_PRE` parameter fact.',
            },
            {
              col1: 'returns(r => <pure Bool>)',
              col2: 'Function header',
              col3: 'Postcondition naming the return value `r`; exports `K_CORE` return summaries onto callers’ `OP_CALL` rows.',
            },
            {
              col1: 'invariant <pure Bool>',
              col2: 'Loop body top',
              col3: 'Loop invariant proved by base case and inductive preservation (32-bit & 64-bit `K_CORE` `PF_LOOP_INDUCT`).',
            },
            {
              col1: 'decreases <pure Int>',
              col2: 'Function / loop header',
              col3: 'Well-founded integer termination measure strictly decreasing toward zero (`PF_MEASURE_DEC`).',
            },
            {
              col1: 'prove / assume / proof { ... }',
              col2: 'Inline body',
              col3: 'Inline obligations, local assumptions (rejected by `--prove-strict`), and ghost blocks (plus `forall`, `old`, `by bmc(N)`).',
            },
            {
              col1: 'spec fn / lemma / proof "..."',
              col2: 'Top-level',
              col3: 'Specification helpers, reusable lemmas, and standalone proof units (zero bytes emitted when `--prove` is off).',
            },
          ],
        },
      },
      {
        id: 'self-verified',
        heading: `100% self-verified codebase (${SELF_VERIFY_STATS.totalFiles}/${SELF_VERIFY_STATS.totalFiles} files · T1/T2/T3)`,
        paragraphs: [
          `Every \`.dew\` file in Dewdrop — **${SELF_VERIFY_STATS.totalFiles}/${SELF_VERIFY_STATS.totalFiles} files** across ${SELF_VERIFY_STATS.layers.map((l) => `\`${l.layer}\` (${l.files.split(' ')[0]})`).join(', ')} — passes \`dew prove --prove-strict\` with **0 \`assume\` statements** and **no external proof assistants**.`,
          'All three overarching soundness theorems — **T1** (Core Language Type Soundness + M1–M8 operational memory-safety models), **T2** (`K_CORE` linear kernel soundness + 110/110 adversarial forged-tape rejections across all 17 `PCHK_ERR_*` codes), and **T3** (Source ↔ SSA Tape ↔ real `K_CORE`-bound Pass D & `VEC_PLAN` refinement) — are proven natively in Dew (**138 lemmas**: 73 universal symbolic + 65 BMC, 9 `proof` blocks) against the single shared semantics in `self_host/00_schema/eval_semantics.dew`.',
          'On the 18-case formal verification benchmark suite (`benchmarks/formal/RESULTS.md`), Dewdrop (`--prove-only`) verifies contracts in **~1.6 ms / 4.0 MiB RSS** median — with Dewdrop’s native Lean 4 frontend matching it at **1.06×** (**~1.8 ms / 4.4 MiB RSS**), **17.0×** faster than Doppio, **24.6×** faster than CBMC, **39.9×** faster than Rocq 9.3.0, **53.5×** faster than `bee-lean`, **62.8×** faster than CleverLang, **83.9×** faster than Lean 4, **115.8×** faster than `slean`, **278.7×** faster than Verus, and **349.2×** faster than Dafny. In v0.8.0, Wave 4P optimization passes further cut `--prove-strict` wall time by **2.3×**.',
        ],
      },
      {
        id: 'example',
        heading: 'Contracts & K_CORE optimizer fact promotion',
        paragraphs: [
          'Once `proof_check_tape_certify` passes 100%, Pass D (`proof_opt_bridge.dew`) consumes **strictly `K_CORE`-certified facts** (never `K_EXT`, never functions with `assume`, zero re-execution of untrusted abstract passes) to statically elide proven bounds, guard, and division-by-zero checks while preserving `OP_DEBUG` byte-identity.',
        ],
        code: {
          filename: 'verified_clamp.dew',
          playgroundExample: 'formal-proof',
          source: `fn clamp_u32(x: U32, lo: U32, hi: U32) -> U32 {
    requires lo <= hi
    returns(res => res >= lo && res <= hi)
    if x < lo { return lo; }
    if x > hi { return hi; }
    x
}

proof "clamp keeps result inside [lo, hi]" {
    let v = clamp_u32(100u32, 10u32, 50u32)
    prove v >= 10u32 && v <= 50u32
}`,
        },
      },
      {
        id: 'commands',
        heading: 'CLI & VS Code proof commands',
        code: {
          filename: 'prove.sh',
          lang: 'sh',
          source: `# Standalone zero-codegen verification (exits 4 on unclosed obligations)
dew prove src/main.dew

# Require 100% function proof coverage with zero assume statements
dew prove --prove-strict src/main.dew

# Verify contracts and build with strictly K_CORE optimizer fact promotion
dew build --opt=release --prove -o build/app src/main.dew`,
        },
        callout: {
          title: 'VS Code & LSP integration',
          body: 'The Dewdrop VS Code extension provides full LSP diagnostics, hover, completions, contextual semantic tokens, and `Run Proof` CodeLens for all proof syntax (`returns`, `forall`, `lemma`, `spec fn`, `by bmc`), plus `Dewdrop: Only Perform Proofs`, `Dewdrop: Prove Strictly (--prove-strict)`, `Dewdrop: Build with Proofs`, and `Dewdrop: Build and Optimize with Proofs`.',
        },
      },
    ],
  },
  {
    slug: 'multi-language',
    group: 'Standard Library & Targets',
    title: 'Rust, Zig, Lean 4 & K1 Frontends',
    shortTitle: 'Rust, Zig, Lean 4 & K1',
    lead: 'Dewdrop v0.8.0 compiles Rust, Zig 0.17.1, Lean 4, K1, C99, and Dew through one unified zero-AST DewIR SSA tape — with the top 500 Rust libraries and top 500 Zig libraries compiling and testing cleanly.',
    sections: [
      {
        id: 'overview',
        heading: 'One SSA tape, six languages',
        paragraphs: [
          'Every frontend in Dewdrop lowers source files directly into the shared `InstructionTape` SSA IR (`fe_*`) without constructing an AST or invoking LLVM. All six languages share the same `mem2reg`, inliner, `VEC_PLAN` SIMD vectorizer, backward native register allocators (`x86_64`, `aarch64`, `riscv64`), WebAssembly backend, and `dewlink` static linker.',
          'You can also link and call across languages in a single compilation unit using universal `#repr(C)`, `#repr(rust)`, and `#repr(k1)` struct layouts.',
        ],
        table: {
          headers: ['Frontend', 'CLI invocation', 'Highlights'],
          rows: [
            {
              col1: 'Rust (.rs / Cargo)',
              col2: 'dew build / dew test --cargo Cargo.toml',
              col3: 'Top 500 crates compile & test. Zero-AST Layer-20 SSA-tape NLL borrow checker, `macro_rules!`, `FeCtVm`-interpreted `build.rs` & proc-macros, generics/traits/closures, `#repr(rust)`, and zero-libc `stdlib/rust_rt.dew`.',
            },
            {
              col1: 'Zig 0.17.1 (.zig)',
              col2: 'dew build / dew test [--zig-lib-dir DIR] main.zig',
              col3: 'Top 500 Zig libraries compile & test. Full `comptime` and type-returning generics direct to SSA, 115/115 Zig behavior tests, 16/16 benchmark suites, and 4-target native/Wasm parity.',
            },
            {
              col1: 'Lean 4 (.lean / Lake)',
              col2: 'dew lean / dew lake [build|check|run]',
              col3: 'Native dependent CIC kernel, elaborator, parametric SLG typeclasses, proof-term tactics (`conv`, combinators), `MetaM`/`Qq`, `.olean`/`.dewolean` cache, 45 Lean stdlib modules, and bidirectional Dew interop.',
            },
            {
              col1: 'K1 (.k1)',
              col2: 'dew build / dew test main.k1',
              col3: '84/84 suite1 & 20/20 stdlib conformance, abilities/impls, Maranget pattern matching, `#repr(k1)`, `@test` runner, and zero-libc `:posix-linux`.',
            },
            {
              col1: 'C99 (.c)',
              col2: 'dew cc -O3 -o app main.c',
              col3: 'Streaming preprocessor, 22 bundled headers, 11 pure-Dew `libc_*` modules, static zero-libc Linux binaries, and `--prove-c-ub` UB verification.',
            },
          ],
        },
      },
      {
        id: 'rust-cargo',
        heading: 'Compiling & testing Rust and Cargo projects',
        paragraphs: [
          'Pass standalone `.rs` files directly to `dew build`, `dew run`, `dew check`, or `dew test`, or point `--cargo` at a `Cargo.toml` or workspace directory. Dewdrop’s pure-Dew Cargo resolver handles dependencies, workspaces, `#[cfg]` feature unification, `pub use` re-exports, and `FeCtVm`-executed `build.rs` and proc-macros without invoking `rustc` or `cargo`.',
        ],
        code: {
          filename: 'rust_cli.sh',
          lang: 'sh',
          source: `# Build and run a standalone Rust binary (static, zero host libc on Linux)
dew build -o app src/main.rs
dew run src/main.rs

# Run a Cargo crate or workspace test suite natively
dew test --cargo Cargo.toml

# Cross-compile Rust directly to AArch64, RISC-V 64, or WASI
dew build --target=aarch64 --os=linux -o app-arm64 --cargo Cargo.toml
dew build --target=wasm32-wasi -o app.wasm src/main.rs`,
        },
      },
      {
        id: 'zig-lean-k1',
        heading: 'Compiling Zig 0.17.1, Lean 4 & K1',
        paragraphs: [
          'Source files are routed automatically by extension (`.zig`, `.lean`, `.k1`, `.rs`, `.c`, `.dew`). For Zig projects using custom stdlib paths pass `--zig-lib-dir`; for Lean 4 projects pass `--lean-path` or use `dew lake` to discover `lakefile.toml`/`lakefile.lean` workspaces.',
        ],
        code: {
          filename: 'polyglot_cli.sh',
          lang: 'sh',
          source: `# Build or test Zig 0.17.1 sources
dew build -o app main.zig
dew test main.zig

# Verify or compile Lean 4 files and Lake workspaces
dew lean --prove-strict proof.lean
dew lake build ./my_lean_project

# Build or test K1 programs
dew build -o app main.k1
dew test main.k1`,
        },
      },
    ],
  },
  {
    slug: 'c99-compiler',
    group: 'Standard Library & Targets',
    title: 'C99 Frontend & Pure-Dew libc (`dew cc`)',
    shortTitle: 'C99 (`dew cc`)',
    lead: 'Compile C99 translation units — and mixed `.c` + `.dew`/`.rs`/`.zig` programs — directly into Dewdrop’s `InstructionTape` SSA IR with zero AST, a streaming C99 preprocessor, 22 bundled headers, 11 pure-Dew `libc_*` modules, and `--prove-c-ub` UB verification.',
    sections: [
      {
        id: 'usage',
        heading: 'Compiling C99 with `dew cc`',
        paragraphs: [
          '`dew cc` runs Dewdrop’s streaming zero-AST C99 preprocessor (`tooling/common/c_pp.dew`) and direct-to-SSA C99 parser (`self_host/10_frontend/c_*.dew`), feeding the exact same `mem2reg`, inliner, `VEC_PLAN` vectorizer, and native/Wasm backends as Dew. On Linux, `dew cc` produces static, zero-host-libc executables backed by Dewdrop’s pure-Dew `libc_*` modules.',
        ],
        code: {
          filename: 'compile_c99.sh',
          lang: 'sh',
          source: `# Compile and link a C99 program (static zero-libc binary on Linux)
dew cc -O3 -o hello hello.c

# Preprocess only (-E) or emit an object file (-c)
dew cc -E -Iinclude -DNDEBUG main.c
dew cc -c -O2 -o util.o util.c

# Cross-compile to AArch64, RV64, or WASI
dew cc -O3 --target=aarch64 --os=linux -o hello-arm64 hello.c
dew cc -O3 --target=wasm32-wasi -o hello.wasm hello.c

# Freestanding C99 (skips automatic pure-Dew libc resolution)
dew cc -c -ffreestanding -O2 -o kernel.o kernel.c`,
        },
      },
      {
        id: 'libc',
        heading: 'Bundled headers & pure-Dew `libc_*` modules',
        paragraphs: [
          'Unless `-ffreestanding` is passed, `dew cc` resolves only the pure-Dew `libc_*` modules referenced by your program (`libc_ctype`, `libc_errno`, `libc_malloc`, `libc_math`, `libc_posix`, `libc_printf`, `libc_scanf`, `libc_stdio`, `libc_stdlib`, `libc_string`, `libc_time`) alongside 22 bundled C headers in `stdlib/libc/include/` (`stdio.h`, `stdlib.h`, `string.h`, `math.h`, `stdint.h`, `stdbool.h`, `time.h`, `unistd.h`, `fcntl.h`, `sys/stat.h`, etc.).',
          '`dew build`, `dew run`, `dew compile`, and `dew check` also accept `.c` files alongside `.dew` files in the same compilation unit.',
        ],
      },
    ],
  },
  {
    slug: 'stdlib',
    group: 'Standard Library & Targets',
    title: 'Standard Library Reference',
    shortTitle: `stdlib (${STDLIB_MODULES.length} modules)`,
    monoLabel: true,
    lead: `Dewdrop includes ${STDLIB_MODULES.length} documented standard library modules (Dew core modules, proof helpers, pure-Dew C99 \`libc_*\` modules, and language runtimes) covering collections, packed byte buffers, \`StrView\`/UTF-8, SWAR/SIMD kernels, console I/O, files, CLI flags, networking, crypto, compression, JSON/YAML/TOML/CSV, math, atomics, and freestanding primitives.`,
    sections: [
      {
        id: 'usage',
        heading: 'Automatic stdlib resolution & `dew.json`',
        paragraphs: [
          'You do not need to pass `stdlib/*.dew` paths manually: `dew` scans your sources against `stdlib/manifest.json` and pulls in required stdlib modules and transitive dependencies automatically. You can also pin modules in `dew.json` via `"stdlib": ["io", "flags", "yaml"]`, or pass `--no-auto-stdlib` to opt out.',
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
        id: 'console-and-flags',
        heading: 'Build a CLI with `io.dew` and `Flags`',
        paragraphs: [
          'Combine `stdlib/io.dew` and `stdlib/flags.dew` to read command-line flags and standard input with the same code on native Linux, macOS, Windows, and WASI. `Flags` is a zero-overhead opaque thin newtype (`pub opaque enum Flags { Flags(Array<U8>) }`), so its constructors live under `Flags::new(...)` and all operations use direct dot-call methods (`cli.str_flag(...)`, `cli.parse()`, `cli.get(...)`); `dew run greet.dew` resolves all stdlib dependencies automatically.',
        ],
        code: {
          filename: 'greet.dew',
          source: `pub fn main() -> I32 {
    let cli = Flags::new("greet", "Echo a line from stdin with a prefix.")
    cli.str_flag("prefix", 'p', "Output prefix")
    cli.bool_flag("help", 'h', "Show usage")

    if !cli.parse() {
        let err: Array<U8> = []
        let _ = cli.error(&err)
        let _ = write_err_ln_bytes(&err)
        return 2
    }
    if cli.has("help") {
        let usage: Array<U8> = []
        let _ = cli.format_usage(&usage, "[OPTIONS]")
        let _ = write_bytes(&usage)
        return 0
    }

    let prefix: Array<U8> = []
    if !cli.get("prefix", &prefix) {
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
];

export function getDocBySlug(slug: string): DocPage | undefined {
  return DOC_PAGES.find((page) => page.slug === slug);
}

export interface DocSearchItem {
  slug: string;
  sectionId?: string;
  group: DocPage['group'];
  pageTitle: string;
  title: string;
  snippet: string;
  keywords: string;
}

function cleanMarkdown(text: string): string {
  return text.replace(/`/g, '').replace(/\*\*/g, '').replace(/\s+/g, ' ').trim();
}

export function getDocsSearchIndex(): DocSearchItem[] {
  const items: DocSearchItem[] = [];
  for (const page of DOC_PAGES) {
    items.push({
      slug: page.slug,
      group: page.group,
      pageTitle: page.shortTitle,
      title: page.title,
      snippet: cleanMarkdown(page.lead),
      keywords: `${page.slug} ${page.shortTitle} ${page.group}`.toLowerCase(),
    });
    for (const section of page.sections) {
      const heading = cleanMarkdown(section.heading);
      const firstPara = section.paragraphs?.[0]
        ? cleanMarkdown(section.paragraphs[0])
        : section.callout?.body
          ? cleanMarkdown(section.callout.body)
          : section.table?.rows.map((r) => cleanMarkdown(r.col1)).slice(0, 4).join(' · ') ?? cleanMarkdown(page.lead);
      const tableKeywords = section.table
        ? section.table.rows.map((r) => `${r.col1} ${r.col2} ${r.col3}`).join(' ')
        : '';
      const stepKeywords = section.steps ? section.steps.join(' ') : '';
      items.push({
        slug: page.slug,
        sectionId: section.id,
        group: page.group,
        pageTitle: page.shortTitle,
        title: heading,
        snippet: firstPara.slice(0, 170),
        keywords: cleanMarkdown(`${page.title} ${heading} ${tableKeywords} ${stepKeywords} ${(section.paragraphs ?? []).join(' ')}`).toLowerCase(),
      });
    }
  }
  for (const mod of STDLIB_MODULES) {
    const fnNames = mod.functions.map((f) => f.name).join(' ');
    const typeNames = mod.types.map((t) => t.name).join(' ');
    const constNames = mod.constants.map((c) => c.name).join(' ');
    items.push({
      slug: mod.slug,
      group: 'Standard Library & Targets',
      pageTitle: 'stdlib',
      title: mod.filename,
      snippet: cleanMarkdown(mod.summary).slice(0, 170),
      keywords: cleanMarkdown(
        `stdlib ${mod.name} ${mod.filename} ${mod.category} ${mod.summary} ${typeNames} ${constNames} ${fnNames}`,
      ).toLowerCase(),
    });
  }
  return items;
}
