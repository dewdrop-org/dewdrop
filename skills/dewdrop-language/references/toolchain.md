# Compiler, verification and native interfaces

## Choose an invocation

Use the project's pinned compiler. In a compiler checkout, `just self-host`
and `just tools` build `build/dewdrop-dew` and the `build/dew` driver.
The compiler lowers straight to SSA. In a consumer project use the installed
`dew`. The npm Wasm CLI has a smaller command set. Check its own help.

```sh
dew --version
dew check main.dew
dew test main.dew
dew fmt --check main.dew
dew run main.dew -- arg
dew build --opt=release -o app main.dew
dew dump ir --guards main.dew
dew build --debug-info=full -o app-debug main.dew
dew test --target=wasm32-wasi main.dew
dew build --target=wasm-js -o app-js main.dew
```

- Include all project files in one invocation, use a project manifest
  (`dew.json`), or pass a response file like `@sources.txt`. A parent
  manifest can affect discovery. Put standalone probes in a fresh directory.
  Use `--module NAME FILE` with the CLI to distinguish external modules.
- `dew resolve-stdlib main.dew` shows selected modules. Check the installed
  `stdlib/manifest.json` and the actual `pub fn` signature. Start with
  `arrays.dew`, `bytes.dew`, `numbers.dew`, `io.dew` or `fs.dew`.
  Qualified calls like `Array::pop(&xs)` can trigger resolution where a
  bare dot call misses. Declare modules in `dew.json` for predictable builds.
  With `--no-auto-stdlib` supply dependencies explicitly.
- Bare `dew` and the direct compiler write binary output to stdout. Use
  `dew build -o` for an executable. Provide a real file or seekable stdin
  to the compiler. A pipe can fail with status 2. The driver also accepts
  other languages. Never transfer their syntax into Dew source.
- `pub fn main() -> U32` takes no arguments. A native program returning 42
  exits with status 42. Use zero for success. Check for a competing
  `run(U32) -> U32` entry. A checked native trap prints a diagnostic and
  exits 70. Discard a trapped embedded Wasm context.
- A normal build skips test bodies. Run `dew test file.dew` explicitly.
  Top-level `test "name" { assert(condition) }` and
  `bench "name" { black_box(work()); }` have Unit bodies. Run
  `dew bench file.dew` to benchmark. Use `-k` to filter.
- For diagnostics, reduce to a compiling file and one failing change.
  Distinguish front-end input errors, verification, code generation, link,
  harness and runtime failures. Use `dew dump ir --no-optimize` to compare
  with optimized IR, `--verify-ir` to check SSA, and `--time-passes` for
  compiler timing. Use `dew debug` / `dewbug` with a bounded timeout.
  Debug modes are `none`, `line` and `full` (`-g`). Use `line` on Wasm.

## Conditional compilation and limits

- Compiler options include `--target=x86_64`, `--os=linux`,
  `--profile=checked`, `--no-simd` and `--opt=release`.
  Native targets also include `aarch64` and `riscv64`. Check OS support
  before cross-linking. For RV64 consider `--no-zba`, `--no-zbb` and
  opt-in `--rvv`. On x86-64 check `--cpu=v1`, `v2` or `v3` against the host.
- Wasm targets include `wasm32-wasi`, `wasm32-unknown` (also Facet with
  `--os=facet`) and `wasm32-js` (`wasm-js`, emitting Wasm, ESM and types).
  Verify runtime imports and runner support separately from compilation.
- `-Ffast`, `-Ftier=2`, `-Fmode=small` supply Bool, I64 and String features.
  Hyphens normalize to underscores. `#feature(fast && tier >= 2)` gates the
  following declaration or named field. Stack conditions for conjunction.
  Use `!`, `&&`, `||`, parentheses, equality/inequality or integer ordering.
  Missing flags test false, and inequality against a missing flag is true.
  Keep delimiters balanced even in skipped code. Use compiler facts such as
  `#feature(target == "aarch64" && os == "linux")` or `profile`.
- `-DLIMIT=12u32` supplies a global typed constant. A bare `-DLIMIT` means
  `1i32`. These names do not set feature flags. Old `-Dtarget=...` commands
  are invalid.
- Default scratch, recursion and specialization limits are 256.
  `--profile=compact` lowers scratch and recursion to 64. `large` uses 1024.
  `--max-scratch-slots=N` accepts 1–4096. `--max-recursion-depth=N` and
  `--max-specializations=N` accept 1–65536. Keep compiler and runtime
  profiles consistent. Diagnose escaping allocations before raising limits.
- Up to 32 function arguments (31 with hidden result storage), 32 product
  fields, 256 struct fields or enum variants and 256 inline scalar words.
  A register spill warning above six x86-64 or eight AArch64/RV64 argument
  registers is distinct from exceeding the parameter limit.

## Proofs

```dew
fn clamp(x: U32, lo: U32, hi: U32) -> U32 {
    requires lo <= hi
    returns(r => r >= lo && r <= hi)
    if x < lo { return lo }
    if x > hi { return hi }
    x
}

proof "clamp bounds" {
    let n = clamp(100u32, 10u32, 50u32)
    prove n >= 10u32 && n <= 50u32
}
```

Use `dew prove --prove-strict file.dew` for this example. Contracts are
contextual syntax. Ordinary compilation skips proofs. Use `--prove` alongside
a build or `--prove-only` to avoid emission. Strict verification rejects
unproved obligations and assumptions (exit 4). Preserve the intended property
when fixing a failed proof. Runtime checks still need guards or assertions.

- Start functions with pure `requires`, `returns(name => predicate)` and
  integer `decreases` clauses as needed. Start loop bodies with `invariant`
  and `decreases`. Use `old(expr)` for prior state where supported.
  In 0.9.0, mixing function proof headers and `guard` can fail in either
  order under `--prove`. Use an ordinary `if` after the proof header for
  the early return, or separate the guarded wrapper and verified helper.
- Inline forms include `prove predicate`, `assume predicate` and
  `proof { ... }`. Top-level forms include `spec fn`, `lemma name(...) { ... }`
  and named proof blocks. Use `prove p by linear` for linear inequalities,
  `by ring` for algebraic identities and `by bitvec` for bit operations.
  For quantification and bounded checking like
  `forall(i: T in lo..hi, predicate)` and `by bmc(N)`, start from the
  checkout's `fixtures/formal/` and `docs/formal-verification.md`.

## FFI, layout and systems code

- An explicit declaration can be `extern fn clock_ticks() -> U64;` or
  `extern "C" { fn add(a: U32, b: U32) -> U32 = "add"; }`. Match the exact target
  ABI and linked symbol. Host bindings can name a module and field, e.g.
  `extern fn tick() -> U32 = "env"."tick";`. Use `dew.lock` for resolved
  package bindings. Use `export fn` for an explicit ABI entry. A public
  aggregate signature need not become a host export. Keep checked handles
  and StrView internal. Marshal data according to the target binding.
- Decorators use `#`. `#locality("group")` groups functions. `#inline`,
  `#noinline`, `#cold` and `#noreturn` affect lowering. Keep `#inline` off
  externs and separate from the other three. `#constant_time`, `ct_select`,
  `speculation_barrier()` and `#zeroed` have specialized native lowering.
  Check their target-specific tests before relying on generated instructions.
- `#repr(C)` gives natural C layout, `packed` removes padding,
  `transparent` wraps a single nonempty field and `union` overlaps fields.
  `#repr(k1)`, `#repr(zig)`, `#repr(rust)` select frontend layouts.
  Verify sizes and offsets of both sides. `#align(N)` raises alignment to a
  power of two up to 65536. `#non_zero` requires unsafe, nonzero construction
  and can free the zero representation for Option.
- Use `sizeof::<T>()`, `strideof::<T>()`, `alignof::<T>()`, `paddingof::<T>()`,
  `offsetof::<T>("field")`, `field_alignof::<T>("field")`,
  `target_pointer_width()` and `target_is_little_endian()` for layout.
  Native inline arrays use `[T; N]` with fixed-layout elements.
  `static mut BUF: [U8; 64] = zeroed` declares storage. Omit `mut` for
  immutable data. `#section("name")` selects a static's section.
- Require `unsafe { ... }` or `unsafe fn` for raw operations, even in a
  kernel. Use `var buf: T = zeroed` or initialize `uninit` before reading.
  `addr_of(x)` and `addr_of_mut(var_binding)` yield USize addresses.
  `raw_read::<T>(addr)` and `raw_write::<T>(addr, value)` have
  `_unaligned` and `_volatile` variants. For bulk bytes use
  `raw_mem_copy`, overlap-safe `raw_mem_move` or `raw_mem_set`.
- Native `fn(T) -> R` and `unsafe fn(T) -> R` pointers use `fn_ptr(name)`
  with scalar ABI signatures (up to six parameters). No captures.
  An unsafe call requires unsafe context. Check Wasm restrictions.
  Use aligned addresses and constant memory orderings for `atomic_load`,
  `atomic_store`, exchange, compare-exchange, fetch operations and fences.
  Check `stdlib/atomic.dew` for exact order constraints and signatures.
- `freestanding;` goes first in the first file and affects the whole
  invocation. Use scalar functions, aliases, explicit raw/platform bindings
  and operations free of managed dependencies. Unused bodies are checked.
  Avoid managed allocation, tasks, recursion accounting, checked traps and
  `guard ... panic`. A guard returning an error is allowed.
  `--os=none --profile=kernel` also disables automatic SIMD. Consult
  `docs/runtime.md`, `docs/native-abi.md` and the matching kernel fixture.
- SIMD uses `V128` and lane types such as `U8x16`, `I16x8`, `U32x4`,
  `I64x2`, `F16x8`, `F32x4`, `F64x2`. Use `simd_splat`, `simd_add`,
  `simd_extract` and `simd_replace` with literal in-range lane indices for
  lane access. `reinterpret::<T>` preserves bits. Check target support for
  wider vectors such as `U32x8` and `-fp16` target variants for half arithmetic.
