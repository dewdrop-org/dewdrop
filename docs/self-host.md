# Dew bootstrap compiler

The implementation under `self_host/` compiles Dew to Wasm and to relocatable
x86-64 and AArch64 objects. The bootstrap compiler, built with unchanged Goose,
generates the first native executable. Dew then compiles its full source into
the objects used by the native and WASI rebuild checks. The rebuilt compilers
reproduce the module and both native objects byte for byte.

```sh
mise install
just self-host
printf 'pub fn main()->U32 { 42 }\n' > build/example.dew
build/dewdrop-dew < build/example.dew > build/example.wasm
build/dewdrop-dew --target=x86_64 < build/example.dew > build/example.o
python3 scripts/link_native.py linux-x86_64 build/example.o build/example
just check-self-host-native
just check-self-host-native-rebuild
```

The native command accepts a source path or reads a seekable source file on
stdin. The WASI command takes a source filename relative to the first preopened directory. Both write
artifacts to stdout and accept `--target=wasm32` (the default),
`--target=x86_64`, or `--target=aarch64`. With WASI, pass the target after the
filename. Both write diagnostics to stderr and emit an artifact only after
accepting the entire project.
The compiler caches four source windows across all files. It reads 8 KiB windows
for imports up to 128 KiB. The entry file and larger imports use 32 KiB windows.
It stages 4 KiB of output at a time.
The lexer passes tokens as pairs of source offsets without allocating records.
Linux x86-64 and AArch64 use the libc-free runtime. Build other host executables
with `scripts/build_self_host.py --dew-compiler build/dewdrop-dew` and the appropriate platform from
`linux-x86_64`, `linux-aarch64`, `macos-aarch64`, `macos-x86_64`, and
`windows-x86_64`.

To measure the native Linux self-build with the same Wasm target as the parity
check, run this after `just check-self-host-native-rebuild` with upstream Goose.

```sh
cc -O2 scripts/measure_process.c -o build/measure-process
build/measure-process build/self-rebuild/dewdrop-native --target=wasm32 \
  self_host/compiler.dew > build/self-build-budget.wasm
```

The monitor reports elapsed nanoseconds and peak RSS in bytes for the compiler
process. For the Linux x86-64 benchmark, each run must stay below 100,000,000 ns
and 1,700,000 bytes. Release Linux x86-64 compiler hosts omit frame pointers in
the Zig runtime and I/O driver.

The [retained-tape scaling benchmark](retained-tape-scaling.md) generates up to
16,384 input-dependent public routines and records raw wall-time and peak-RSS
samples for both Wasm and x86-64 emission.

## Project imports

Select names from a dependency project by its entry file.

```dew
import { add, clamp } from "../math/package.dew";

pub fn main() -> U32 { clamp(add(20, 22), 0, 100) }
```

Every function declared in the dependency is available for selection,
including plain `fn` declarations. The same syntax selects types. Use
selected names directly. Each dependency resolves its own references in
its project scope and can have helpers with the same names as helpers in
other projects. Pick distinct names within the importing project. The
entry project controls the compiled program's ABI exports.

A project entry can gather its own source files with `import "file.dew";`.
Those declarations share the project's scope, so functions in different
files within it call each other directly. Paths use forward slashes and
resolve relative to the file containing the statement. Paths from stdin
resolve relative to the working directory. Pass a named entry to deduplicate
a cycle back to that file. With WASI, preopen a directory containing both the
entry project and its dependencies.

```sh
build/dewdrop-dew main.dew > project.wasm
build/dewdrop-dew --target=x86_64 main.dew > project.o
```

The Dew compiler builds from `self_host/compiler.dew`, which imports its
source files. The Goose bootstrap reads a flattened copy of these files.
The rebuild checks compare the artifacts from both forms byte for byte.

## Compiler coverage

The module pass indexes declarations by source range, resolves forward private
calls, and assigns function indices from reachability. The scalar backend
allocates SSA homes and retains calls even when their return values fold. It
keeps packed analyzed tapes for emission. It derives exact result facts from
reachable returns, including fall-through, and solves recursive return
equations before materializing facts at call sites. Calls retain their effects.
The native backend uses callee-saved registers for its first four homes,
reuses spill slots, and resolves calls within the generated text. The current
coverage includes `Bool`, `U8`, `U32`, `I32`, `U64`, `I64`, `F32`, and `F64`
parameters and results, public and private calls, and ordinary foreign calls.
The backends emit scalar comparisons, integer and floating-point arithmetic,
and integer shifts. The native backends pass mixed integer and floating-point
arguments in the platform ABI's separate register classes. The compiler rounds
decimal literals directly to their requested width with ties to even. Wasm
constant folding follows the same rounding rule. Native folding uses exactness
proofs that preserve the caller's floating-point environment.

The SIMD intrinsics construct, reinterpret, and operate on `V128` and the
integer and floating-point lane types. Wasm uses `v128` locals. x86-64 uses
SSE2 and AArch64 uses Advanced SIMD. Both native targets keep vectors in
registers when their homes fit and their values do not cross calls, and use
16-byte stack homes for the rest. Parallel copies preserve vector loop
variables on backedges. Baseline targets extract `F16x8` lanes as `F32`.
The compiler fully unrolls eligible unit-step counted loops with up to eight
iterations. It vectorizes zero-based `U8` sum, AND, OR, and XOR reductions over
immutable strings, with a scalar remainder over the checked range.
The `-fp16` target suffix enables packed half-precision arithmetic on Wasm,
x86-64, and AArch64. Those targets require engine support for the Wasm FP16
proposal, AVX-512 FP16 with VL, or the AArch64 FP16 extension, respectively.

The backend brackets foreign calls with the runtime's entry and exit gates.
It emits checks for integer division by zero, signed integer division overflow,
and failing assertions. The checks remain live when their result is discarded.

Conditionals and short-circuit Boolean operators are lowered to control-flow
blocks on the tape. Scalar joins use Wasm locals, and eligible joins use
`select`. The native targets emit branches and use conditional moves or
selects for eligible joins. Mutable locals use SSA values across branch joins, `while` loops,
`break`, and `continue`. Edge transfers read their inputs before writing
destinations, so mutually dependent loop variables can exchange values.
Early returns restore the scratch frame. Functions declared `recursive` use
the runtime's recursion depth hooks, including mutual calls.

Type aliases resolve before bodies are checked. Growable scalar arrays support
literal construction, indexing, assignment, length, and `push`. `&items`
borrows an array view and `&items[i]` borrows a scalar element. Element
references can be passed to `ref_get` and `ref_set`, stored in growable arrays,
and used after their owner grows. Calls copy owned arrays and pass borrowed
handles by value. `u32_pair`, `u32_low`, and `u32_high` lower to the same word
operations used by aggregate layout.

Immutable strings and fixed `[U8; N]` arrays support literals, `.len`,
indexing, and `null` checks. The compiler stores source ranges for literals
and streams their headers and payloads into a dedicated Wasm data segment.
Raw bytes copy directly from the source window. Escaped and listed bytes use
one source checkpoint per 256 decoded bytes so constant reads can seek near
their index. Dynamic reads retain null and bounds checks.

Structs and enum payloads can nest structs, enums, and tuples with two to four
scalar fields. Layout resolution handles forward declarations and aliases.
Scalar fields preserve their bits in storage, including floats. Arguments are
copied into a call-scoped scratch frame and results use caller-owned slots.
Field reads can forward SSA values or use offsets into an existing object.
The compiler tracks which nested copies need storage and retains the checked
allocations. Aggregate values can also flow through conditionals, mutable
locals, and match results.

Generic structs, enums, and transparent aliases accept up to six type
parameters. Applied types can nest, including adjacent `>>` closers.
The compiler interns each concrete type by its declaration and argument IDs
and resolves its layout once. Qualified constructors use an expected type
when supplied and can infer type arguments from field and payload types.
Later fields can use the types inferred from earlier initializers.
Generic functions specialize on demand from explicit `name::<Type>(...)`
arguments, value arguments, and expected result types. They share the
ordinary call ABI, and the compiler keeps at most 256 routine specializations
per module. An opt-in recursive specialization can invoke itself using the
same runtime recursion guard as a non-generic routine.

`value.method(arg)` calls the free function `method(value, arg)`.
The receiver is evaluated before the remaining arguments. Dot calls support
generic inference and explicit type arguments, such as
`value.method::<U32>(arg)`, and use the same ownership rules as other calls.

Exhaustive `match` supports scalar cases and nested tuple, struct, and enum
patterns. Comma-separated alternatives bind the same names and types. An
arm guard runs once after the first matching alternative, and an unguarded
pattern must cover any case a guard can reject. Standalone `value is Pattern`
produces a Boolean. In `if value is Pattern(binding) && test(binding)`, the
binding is available to the guard and the then block. Named patterns can
omit fields with `...`. Variant predicates carry facts about the tested SSA
value through conditionals and short-circuit Boolean operators. A failed
payload test alone does not disprove the variant. The compiler uses these
facts to fold redundant tag tests. DCE drops unused pattern field reads and
copies introduced for alternative bindings before emitting runtime calls.

Recursive enum layouts can include generic instantiations and structs.
Inline fields use fixed offsets, and layout back edges through an enum
store immutable snapshots in the checked arena. A recursive value can
cross a call without retaining its source scratch frame. Pattern matching
checks the enclosing tag before following a boxed payload path.

`just check-self-host-native` checks multi-function modules, a 32 MiB comment
workload that crosses source windows, and a 4,096-term expression against
artifacts produced by the Goose bootstrap. Its report is
`build/self-host-measurements.json`. `just check-self-host-rebuild` uses
Wasmtime's Python package, Binaryen, and `wat2wasm`. It verifies the three
output formats and saves its artifacts under `build/self-rebuild/`.
`just check-self-host-native-rebuild` also links the Dew-generated object,
rebuilds all three outputs with that executable, and runs the native probe.
The GitHub workflow runs those comparisons with Dew-generated executables on
all five target runners and saves elapsed time and peak RSS. It also executes
the baseline SIMD, nested aggregate, generic type and function,
growable-array, and dot-call fixtures on each native runner and under Wasmtime.
