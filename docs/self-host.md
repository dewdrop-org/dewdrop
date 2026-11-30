# Dew bootstrap compiler

The implementation under `self_host/` compiles Dew to core Wasm. The bootstrap
compiler, built with unchanged Goose, generates the first native executable.
That executable builds the compiler's full Dew source into a Wasm module.
When linked as a WASI command, the resulting compiler builds its own source
into the same module byte for byte.

```sh
mise install
make self-host
printf 'pub fn main()->U32 { 42 }\n' > build/example.dew
build/dewdrop-dew < build/example.dew > build/example.wasm
make check-self-host-native
make check-self-host-rebuild
```

The native command reads a seekable source file on stdin and sends the artifact
to stdout. The WASI command takes a source filename relative to the first
preopened directory. Both write diagnostics to stderr and emit an artifact
only after accepting the entire source.
Its driver keeps a 64 KiB source window and stages 16 KiB of output at a time.
The lexer passes tokens as pairs of source offsets without allocating records.
Linux x86-64 and AArch64 use the libc-free runtime. Build other host executables
with `scripts/build_self_host.py` and the appropriate platform from
`linux-x86_64`, `linux-aarch64`, `macos-aarch64`, `macos-x86_64`, and
`windows-x86_64`.

The module pass indexes declarations by source range, resolves forward private
calls, and assigns function indices from reachability. The scalar backend
allocates SSA homes and retains calls even when their return values fold. It
keeps the current function's tape and replays dynamic bodies during Wasm
emission. The current coverage includes `Bool`, `U8`, `U32`, `I32`, `U64`, and `I64`
parameters and results, scalar comparisons, arithmetic and shifts, public and
private calls, and ordinary foreign calls. The backend brackets foreign calls
with the runtime's entry and exit gates. It emits checks for division by zero,
signed division overflow, and failing assertions. The checks remain live when
their result is discarded.

Conditionals and short-circuit Boolean operators are lowered to control-flow
blocks on the tape. Scalar joins use Wasm locals, and eligible joins use
`select`. Mutable locals use SSA values across branch joins, `while` loops,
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

Structs with scalar fields, tuples with two to four scalar fields, and enums
with unit, positional, or named scalar payloads can pass through Dew calls.
Arguments are copied into a call-scoped scratch frame. Results use
caller-owned slots. The compiler forwards eligible local fields on its tape
and retains the checked allocation. Exhaustive `match` supports scalar cases,
comma-separated scalar alternatives, unit variants, and positional enum
payload bindings. Nested aggregate layouts, nested patterns, and locals first
read before a call and then accessed after it still require lowering.

`make check-self-host-native` checks multi-function modules, a 32 MiB comment
workload that crosses source windows, and a 4,096-term expression against
artifacts produced by the Goose bootstrap. Its report is
`build/self-host-measurements.json`. `make check-self-host-rebuild` uses
Wasmtime's Python package, Binaryen, and `wat2wasm`. It saves the WASI executable
and the rebuilt module under `build/self-rebuild/`. The GitHub workflow checks
the byte-for-byte self-rebuild under Wasmtime and compares every native target's
output for the complete compiler source. It saves elapsed time and peak RSS
from each target runner.
