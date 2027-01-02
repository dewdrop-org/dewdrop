# Dew language specification

This document specifies the Dew source compatibility profile implemented by
the compiler in this repository. Dew resembles Goose, but it is a distinct
language and this document, not Goose syntax, defines the accepted profile.

The self-hosted compiler in `self_host/` (140 files across five numbered layers;
the legacy Goose Stage-0 bootstrap in `compiler/` was retired after `v0.1.0` at
tag `bootstrap-goose-final`) emits WebAssembly (`wasm32-wasi`, `wasm32-unknown`,
`wasm32-js` ESM bundles) and little-endian ELF64 objects for x86-64, AArch64,
and RV64, and compiles its own complete 140-file source to a byte-identical
fixed point. Alongside Dew, it hosts five additional zero-AST frontends on the
same `InstructionTape` IR—[C99](c99.md) (`dew cc`), [Rust](rust.md) (`.rs` /
`--cargo`), [Zig 0.17.1](zig.md) (`.zig`), [Lean 4](lean.md) (`dew lean` /
`dew lake`), and [K1](k1.md) (`.k1`)—plus first-class `--prove` /
`--prove-strict` formal verification (see
[docs/formal-verification.md](formal-verification.md)). Section 13 records the
extensions intentionally excluded from the compatibility profile.

Byte identity is an enforced gate across the self-host, native-hosted, and
Wasmtime fixture paths: the Dew compiler reaches a true fixed point natively
and under Wasmtime, recompiling its complete source to the exact same bytes.

The parser lowers directly into a function-local SSA tape. There is no syntax
tree between parsing and SSA, and this compiler will not introduce an AST.
Function bodies are parsed once and retained as packed
tapes for analysis and target emission. Generics are monomorphized from those
retained bodies. Compiler rewrites may change the tape, but not the observable
source semantics in this document.

Normative words such as **must**, **may**, and **traps** describe accepted
source and observable execution. Implementation notes describe the current
compiler without adding source features.

## 1. Source text and lexical structure

### 1.1 Source units and modules

A Dew module is the joined contents of one or more `.dew` source files. The
front end places a logical line break between adjacent files, including empty
files, before compiling the module. By default, top-level declarations in the
joined module share one package-wide scope and may refer to declarations in any
other file. Declaration order does not restrict function or type references.

Top-level package-wide names are unique across the joined module. A declaration
marked `local` is **file-private**: it is visible only within the source file
that declares it, and separate files in the same compilation may each declare
identical `local` names without colliding. Build tooling supplies
the source files and the compiler resolves all their declarations together.
Declare calls across a package or host ABI with `extern`.

Names and keywords are case-sensitive. Source locations are byte offsets.
Terminal diagnostics report one-based lines and columns within the selected
file. On valid UTF-8, each Unicode scalar value counts as one column, including
a tab. The caret padding preserves tabs from the source.

### 1.2 Whitespace, line breaks, and comments

Space, horizontal tab, carriage return, and line feed are layout characters.
A CRLF pair counts as one diagnostic line break. A physical line break may end
a declaration item, block item, field, variant, or match arm. A semicolon may
be used instead. Semicolons are therefore accepted but generally optional.

An expression continues across a line break when its preceding syntax is
incomplete, for example after a binary operator, comma, or opening delimiter.
A line break before a new operator ends a complete outer expression.
For example, a block ending with `99i32` on one line and `-57i32` on the
next evaluates to `-57i32`. To subtract across lines, place the binary
minus at the end of the first line or group the expression in parentheses.
Inside parentheses, call argument lists, array literals, and subscripts,
a binary operator may begin the next line. Member and method chains beginning
with `.` may also start on the next line without parentheses. A required
continuation can also start on the next line, for example the field name after
a dot or the opening parenthesis after an explicit list of call type arguments.

`//` starts a line comment that continues to the next CR or LF or to end of
file. `/* ... */` delimits a block comment (non-nesting; may span multiple
lines; an unterminated `/*` is a syntax error).

### 1.3 Identifiers and reserved words

An identifier starts with an ASCII letter or `_`, followed by ASCII letters,
digits, or `_`:

```text
identifier = ("A".."Z" | "a".."z" | "_")
             ("A".."Z" | "a".."z" | "0".."9" | "_")*
```

Identifiers compare by their complete, case-sensitive ASCII spelling.

Keywords, scalar type names, and built-in operation names are reserved where a
new declaration, parameter, local, type parameter, method, or pattern binding
is expected. The language keywords are:

```text
pub opaque mut impl recursive enum match type is true false let var return
if else while break continue for in const native record struct root fn
extern export import callback ref null guard
```

`import` is reserved for future use and has no grammar production.

`local` is a **contextual visibility modifier** recognized only at the start of
a top-level declaration (before `fn`, `recursive`, `unsafe`, `const`, `static`,
`struct`, `enum`, `opaque`, or `type`). Outside top-level declaration heads,
`local` remains a valid ordinary identifier (for variables, parameters, fields,
and function names).

`self` and `Self` have special meanings inside an `impl`. An identifier whose
first byte is `_` is a wildcard in a pattern and does not create a binding.
`const` names must start with an ASCII uppercase letter (`A..Z`), followed by
ASCII letters, digits, or `_`. In `match` patterns on scalar values, uppercase
identifiers always match a `const` (unknown uppercase names are rejected),
lowercase identifiers bind a pattern variable, and `_`-prefixed identifiers are
wildcards.

### 1.4 Tokens and punctuation

The lexer recognizes the paired punctuation tokens `->`, `=>`, `==`, `!=`,
`<=`, `>=`, `<<`, `>>`, `::`, `&&`, `||`, and `**`, plus the three-byte token
`...`. Other punctuation is a single-byte token. In an applied type, `>>` may
close two nested type argument lists; in an expression it is a shift operator.

Strings, byte strings, comments, and balanced declaration bodies are scanned
without interpreting braces inside a quoted literal or line comment.

### 1.5 Numeric literals

Integer literals may be decimal, hexadecimal (`0x` / `0X`), or binary
(`0b` / `0B`). `_` may separate digits but may not be leading, trailing, or
consecutive, and at least one digit is required after `0x`/`0b`. Supported
suffixes are `u8`, `i8`, `u16`, `i16`, `i32`, `u32`, `U`, `i64`, `u64`,
`usize`, and `isize`. `U` is an alias for `u32`. A leading `-` is a unary
operator, but the compiler accepts the minimum signed value as one literal
expression. Target-width literals (`usize`/`isize`) are range-checked against
the active compilation target width (64-bit on `x86_64`/`aarch64`/`riscv64`,
32-bit on `wasm32-*`).

An unsuffixed integer takes an expected integer type when context supplies one.
Otherwise, a `.dew` source defaults it to `I32`; the historical `.dw` profile
defaults it to `U32`. The literal must fit its selected type.

Floating literals use decimal fraction or exponent syntax and accept `f32` or
`f64` (hexadecimal and binary floats are not supported). `_` separators must
occur between digits. Context selects `F32` or `F64`; without a floating
expected type, a floating literal is `F64`.

Examples:

```dew
let a: U32 = 1_000u32
let b = -2i64
let c: F32 = 1.25
let d = 6.02e23f64
let mask = 0b0111_1111u32
let high = 0xFFFFu32
```

### 1.6 String, UTF-16, byte, and character literals

A regular quoted literal `"..."` has type `String` (UTF-8 bytes). A `b"..."`
literal has fixed byte array type `[U8; N]`, unless a compatible fixed byte
array expected type is already present. A `w"..."` literal encodes its decoded
Unicode scalar values as immutable little-endian UTF-16 bytes in read-only data
with fixed byte array type `[U8; N]` (2 bytes per BMP code point, 4 bytes as a
UTF-16 surrogate pair for code points above `U+FFFF`). Quoted literals may not
cross a physical line break.

Supported escapes are `\n`, `\r`, `\t`, `\0`, `\\`, `\"`, `\'`, `\xHH` (two
hexadecimal digits), and `\u{H...}` (1 to 6 hexadecimal digits naming a Unicode
scalar value in `0x0000..=0x10FFFF` excluding UTF-16 surrogates
`0xD800..=0xDFFF`). In `b"..."`, unescaped source bytes and `\xHH` are stored
as raw bytes. In `w"..."`, unescaped source bytes must be valid UTF-8 and are
encoded into UTF-16LE code units.

A **template string literal** `f"..."` evaluates to a dynamic `Array<U8>`
(implicitly coercible to `StrView`) by lowering literal text segments and
`{expr}` interpolations directly onto `InstructionTape` into a single local
buffer. Inside `f"..."`, literal braces are escaped as `\{` / `\}` or `{{` /
`}}` (bare unescaped `}` is rejected), and standard string escapes including
`\u{...}` remain available. Interpolation holes support three modes:

- `{expr}` — Display formatting: built-in scalars, `Bool`, `Unit`, `String`,
  `StrView`, `[U8; N]`, `Array<U8>`, `&Array<U8>`, or any type implementing
  `#impl(fmt)` (unquoted strings).
- `{expr:?}` — Compact debug formatting: invokes `#impl(fmt)` with
  `f.is_debug() == true` if present, escapes/quotes strings, or synthesizes
  inline structural output (`Point { x: 1, y: 2 }`, `Option::Some(42)`,
  `[1, 2, 3]`, `(1, true)`) for non-opaque structs, enums, tuples, and arrays.
- `{expr:!}` — Pretty debug formatting: invokes `#impl(fmt)` with
  `f.is_debug() == true` and `f.is_pretty() == true`, or synthesizes
  multi-line indented structural output.

Foreign `opaque` types without `#impl(fmt)` fail closed in all modes. Template
string literals are disallowed in `freestanding;` units.

A character literal `'<char>'` has type `U32` and evaluates to the single
Unicode scalar value (`0x0000..=0xD7FF` or `0xE000..=0x10FFFF`) of its sole
character or escape sequence (`\n`, `\r`, `\t`, `\0`, `\\`, `\'`, `\"`, `\xHH`,
`\u{H...}`). Empty (`''`), multi-codepoint (`'ab'`), surrogate, and multiline
character literals are rejected. Character literals may also appear as constant
patterns in `match` arms.

A byte character literal `b'<byte>'` has type `U8` and evaluates to a single
byte (`0x00..=0xFF`): either an unescaped ASCII byte (`0x00..=0x7F`, excluding
newlines, `'`, and `\`) or a byte escape sequence (`\n`, `\r`, `\t`, `\0`, `\\`,
`\'`, `\"`, `\xHH`). Empty (`b''`), multi-byte (`b'ab'`), unescaped non-ASCII,
Unicode escapes (`\u{...}`), and multiline byte character literals are rejected.
Byte character literals may appear in expressions, `const` declarations, `[U8; N]`
array literals, and `match` patterns on `U8`.

## 2. Module grammar and declarations

Trusted runtime units can start with `freestanding;`. The [foundation contract](runtime.md#compilation-and-effect-contract) specifies its scalar ABI, permitted raw bindings, and rejection of implicit runtime dependencies.

The following grammar is descriptive EBNF. `line-end` means a physical line
break, semicolon, closing brace, or end of input where the parser accepts an
item boundary.

```text
module          = (feature-test* locality-hint? decl-attr* declaration)*
feature-test    = "#feature" "(" feature-or ")"
locality-hint   = "#locality" "(" string-literal ")"
decl-attr       = "#non_zero"
                | "#noreturn"
                | "#noinline"
                | "#cold"
                | "#repr" "(" ("C" | "packed" | "transparent" | "union" | "k1" | "zig" | "rust" | "Rust") ")"
                | "#align" "(" integer-literal ")"
                | "#section" "(" string-literal ")"
                | "#impl" "(" impl-class ")"
impl-class      = "eq" | "ord" | "hash" | "default"
                | "and" | "or" | "xor" | "shl" | "shr" | "bitnot"
                | "logical_and" | "logical_or"
                | "add" | "sub" | "mul" | "div" | "rem" | "neg"
                | "clone" | "drop" | "fmt"
feature-or      = feature-and ("||" feature-and)*
feature-and     = feature-term ("&&" feature-term)*
feature-term    = identifier ("==" | "!=") string-literal
                | "(" feature-or ")"
declaration     = visibility? function-decl
                | test-decl
                | bench-decl
                | visibility? "opaque"? struct-decl
                | visibility? "opaque"? enum-decl
                | visibility? record-decl
                | visibility? root-decl
                | visibility? const-decl
                | visibility? static-decl
                | "local"? type-decl
                | impl-decl
                | extern-decl
                | extern-block
                | export-decl
                | callback-decl
visibility      = "pub" | "local"

function-decl   = "recursive"? function-head block
function-head   = "fn" (identifier "::")? identifier type-params?
                  "(" parameters? ")" "->" type
parameters      = parameter ("," parameter)* ","?
parameter       = identifier ":" type
type-params     = "<" type-param ("," type-param)* ","? ">"
type-param      = identifier (":" impl-class ("+" impl-class)*)?
test-decl       = "test" string-literal block
bench-decl      = "bench" string-literal block

struct-decl     = "struct" identifier type-params? named-fields
enum-decl       = "enum" identifier type-params? "{" variant* "}"
variant         = identifier
                | identifier "(" types? ")"
                | identifier named-fields
types           = type ("," type)* ","?
named-fields    = "{" named-field* "}"
named-field     = feature-test* "mut"? identifier ":" type line-end
type-decl       = "type" identifier type-params? "=" type line-end
const-decl      = "const" const-identifier (":" type)? "=" const-literal line-end
const-identifier = "A".."Z" ("A".."Z" | "a".."z" | "0".."9" | "_")*
const-literal   = "-"? numeric-literal
                | char-literal | byte-char-literal
                | "true" | "false"
                | string-literal | byte-string-literal | wide-string-literal
                | "[" (const-elem ("," const-elem)* ","?)? "]"
const-elem      = "-"? numeric-literal | char-literal | byte-char-literal | "true" | "false" | string-literal

impl-decl       = "impl" type "{" method* "}"
method          = "pub"? "recursive"? "fn" identifier
                  "(" method-parameters? ")" "->" type block

extern-decl     = "extern" "callback"? function-head host-binding? line-end
extern-block    = "extern" string-literal "{" extern-member* "}"
extern-member   = function-head "=" string-literal line-end
host-binding    = "=" host-name "." host-name
host-name       = identifier | string-literal
export-decl     = "export" function-head block
callback-decl   = "callback" function-head block
```

Every function and method declares a result type. Use `Unit` or `()` when no
value is returned. The self-hosted compiler supports up to 32 declared
parameters (at most 31 when returning a dynamic aggregate, since the hidden
destination uses one ABI slot) and emits a target-aware spill warning when ABI
parameters exceed the target register count (6 on x86-64, 8 on AArch64 and RV64;
silent on Wasm). Names in one parameter list must be distinct.
`pub fn main` must have no parameters.

`opaque` is permitted only on `struct` and `enum` declarations (optionally
preceded by `pub` or `local`). An `opaque` type may be constructed—via `Type::{ ... }`,
contextual `{ ... }`, `Enum::Variant`, or contextual unqualified variants—only
from source files belonging to the same module that declared it. All files in
the current project share one module; external modules supplied via
`--module <name>` or distinct `dew.json` packages receive separate module
identities. Pattern matching, field reads, and calling factory functions
defined in the declaring module remain permitted from other modules.

`pub fn` exposes a function only when all parameters and its result have a
host-representable scalar ABI. A public function with an aggregate signature
remains callable inside the module but is not exported. `export fn` and
`callback fn` require scalar ABI signatures. A `callback fn` returns `U32` and
may only be entered by its host; Dew source cannot call it directly.

### 2.0.1 Global `const` Declarations & Compile-Time Expressions

Global `const` declarations evaluate at compile time and support scalar literals,
byte/string/UTF-16LE/array literals, layout intrinsics (`sizeof::<T>()`,
`alignof::<T>()`, `offsetof::<T>("field")`), and pure constant-folded integer
expressions:

```dew
const FLAG_A: U32 = 1 << 4
const FLAG_B: U32 = 1u32 << 2
const MASK: U32 = (FLAG_A | FLAG_B) ^ (~0u32 & 0x0F)
const LUT: [U32; 2] = [FLAG_A, FLAG_A + FLAG_B]
```

- **Supported operators:** binary `|`, `^`, `&`, `<<`, `>>`, `+`, `-`, `*`, `/`,
  `%`, unary `-` (signed integers only) and `~`, parenthesized subexpressions,
  and references to other scalar `const` declarations (including out-of-order
  DAG dependencies within the same package or file for `local const`).
- **Strict checking:** zero implicit casts (operands must match types exactly),
  strict compile-time rejection of signed/unsigned overflow, division or
  remainder by zero, `INT_MIN / -1`, shifts `< 0` or `>= bit_width`, and cyclic
  `const` definitions.

### 2.0.2 Register-Class Parameter Limits & Small-Struct Passing

Native targets pass general-purpose (GP) and floating-point/SIMD (FP) parameters
in separate register files (`x86_64`: 6 GP + 8 XMM; `aarch64`: 8 GP + 8 NEON/FP;
`riscv64`: 8 GP + 8 FP + 16 RVV; `StrView` uses 2 GP registers and aggregate
returns use 1 GP `sret` register). The compiler emits a spill warning only when
a function exceeds a target register class, rather than summing GP and FP
parameters together. When passing a small read-only struct by value alongside
disjoint `&State` references, `MOD_EFFECT_RO_AGG` automatically elides defensive
copies while preserving value-copy semantics whenever types may overlap.

### 2.0 File-private (`local`) declarations

Prefix a top-level `fn` (including `recursive fn`, `unsafe fn`, generic `fn`,
and type-namespaced `fn Type::name`), `const`, `static`, `struct`, `enum`
(including `opaque struct` / `opaque enum`), or `type` declaration with `local`
to restrict its visibility to the source file in which it is declared:

```dew
// parser_a.dew
local const MASK: U32 = 0xFF
local struct Scratch { value: U32 }
local fn helper(x: U32) -> U32 { x & MASK }
```

- **Isolation across files:** Two `.dew` files in the same compilation may each
  declare identical `local` names (`local fn helper`, `local const MASK`,
  `local struct Scratch`, `local fn Point::helper`, etc.) without duplicate-name
  errors or linker symbol collisions. Internal emitted symbols for `local`
  functions and statics are deterministically disambiguated per file
  (`.local.<file_index>`) while non-`local` symbols remain unchanged.
- **Cross-file rejection:** Referencing another file's `local` function,
  method, constant, static, struct, enum, or type alias is a compile error.
- **Same-file shadowing vs. duplicates:** A `local` declaration may coexist with
  a package-wide declaration of the same name in *another* file (resolving to
  the `local` declaration inside its declaring file and the package-wide
  declaration elsewhere). Declaring two items with the same name in the *same*
  file—whether both `local` or one `local` and one package-wide—is a duplicate
  declaration error.
- **Methods on `local` types:** A type-namespaced function `fn T::m` whose
  namespace `T` is a `local` type must also be declared `local fn T::m`.
- **Conflicting modifiers:** `local` cannot be combined with `pub`, `export`,
  `extern`, `test`, `bench`, or repeated (`local local`), and cannot follow
  `opaque` (`local opaque struct` is valid; `opaque local struct` is rejected).
  `#feature(...)`, `#locality(...)`, and layout attributes (`#repr`, `#align`,
  `#non_zero`, `#section`) precede `local`.

An `extern fn` names a native host symbol or a WebAssembly function import. An
`extern callback fn` marks a foreign call that may synchronously re-enter one
permitted Dew callback. Foreign and forced-export signatures exclude dynamic
aggregates, byte sequences, SIMD vectors, and references. The compiler's
standard-library bindings in the `rt` namespace with names beginning in
`ds_` can take checked array references.

Use an `extern` block to group bindings supplied by one foreign library or
Wasm import namespace.

```dew
extern "services-é/v1" {
    fn notify(value: U32) -> Unit = "observe"
    fn bump(value: U32) -> U32 = "math.increment"
}
```

Call these functions in Dew as `notify(value)` and `bump(value)`. Both quoted
names must be nonempty UTF-8 and contain no NUL. The compiler decodes escapes
in both names and emits the exact Wasm field name. The Wasm module name is
also exact, with two standard aliases.

| Dew namespace | Wasm import module |
| --- | --- |
| `std:wasi` | `wasi_snapshot_preview1` |
| `std:facet` | `facet` |

On native targets the field is the exact undefined linker symbol and the
block name identifies its provider at link time. A foreign `Unit` result uses a
void ABI, including a zero-result type in Wasm. Use scalar types matching the
provider signature.

The command linkers look up the exact namespace in the version 1
`dew.lock`. They use the nearest lockfile above the working directory, stopping
at a project manifest, or accept an explicit `--lockfile PATH`. Each record's
`path` is relative to the lockfile and points to the materialized package
directory or its `dew.json`. The package manifest supplies its name and
version. The provider comes from the package's target artifact:

| Target | Provider path within the package |
| --- | --- |
| `wasm32-unknown` or `wasm32-wasi` | `lib/wasm32.wasm` |
| Native | `lib/<platform>.a` or `lib/<platform>.o`, in that order |

For example, `extern "@example/math" { ... }` uses the lock entry named
`@example/math`, with a native provider such as `lib/linux-x86_64.a`. The
native linker uses `llvm-nm` to verify that the selected provider defines the
requested symbols. Native symbols share a linker namespace, so a requested
symbol must have a single provider. The `rt` namespace supplies the built-in
`ds_*` runtime bindings.

An unmatched namespace becomes a host import on Wasm and gives an unresolved
namespace error on native. On Wasm, `--link-module NAMESPACE FILE` can supply
a module for an unmatched namespace explicitly. On native, `--link-provider
NAMESPACE FILE` binds a namespace directly to an object, static archive, or
shared library, `--allow-extern NAMESPACE` permits resolution from system or
`-l` libraries, and `--link-object FILE` supplies extra objects or archives for
unqualified or transitive symbols. A locked provider must contain the required
artifact and symbols. The lockfile describes local checkouts and the linker
reads the name, version, and path fields (plus optional `"native"` `libc`/`libs`
metadata in the package's `dew.json`).

Supply reusable declaration files alongside the other source files in the same
build. Every file in the joined module can call their declared names directly.

The single-declaration form `extern fn name(...) -> Type = module.field;`
also accepts identifier or quoted binding names. Without an explicit binding,
the compatibility ABI uses `host.<function-name>` on Wasm and
`dh_<function-name>` on native. The forms share the foreign entry and exit gates.

### 2.1 Exact records and roots

The compatibility profile retains the low-level Stage 0 declarations used by
the compiler tape fixtures:

```text
record-decl = "record" identifier "(" decimal "," decimal ")"
              "{" record-field+ "}"
record-field = feature-test* identifier ":" ("u8" | "u16" | "u32" | "u64")
               "@" decimal line-end
root-decl   = "root" identifier ":" identifier "[" decimal "]" ";"
```

The two record arguments are exact byte stride and alignment. Stride is from 1
through 65,536 bytes. Alignment is a power of two, does not exceed the stride,
and divides it. A record has one through five non-overlapping fields, each
fully inside the stride. Padding is zero-initialized. Stored fields may be
unaligned.

A root is an append-only sequence with one exact record layout. A module may
declare up to eight roots. Each capacity is positive and its total reserved
extent is at most 32 64-KiB pages. `append`, `load`, `borrow`, `read`, `length`,
and `emit` are the typed operations over roots. A root ID is a zero-based
`U32`. Invalid IDs, capacity exhaustion, and stored values that do not fit a
narrow field trap before publishing a partial record.

These exact records are not ordinary `struct` types and are not accepted in
ordinary function signatures.

### 2.2 Feature flags (`-F`) and compile-time constants (`-D`)

Dew separates compiler-behavior options (`--target`, `--os`, `--profile`,
`--max-specializations`, `--max-scratch-slots`, `--max-recursion-depth`,
`--per-hart`, `--no-simd`, `--rvv`, `--no-zba`, `--no-zbb`, `--verify-clobber`,
`--warn-spills`, `--warn-loop-alloc`, `--align-loops`, `--no-lifetime-window`) from `#feature(...)`
feature flags (`-F`) and developer-exposed compile-time constants (`-D`).

#### Feature flags (`-F`)

Pass `-Fname` or `-Fname=value` to set a typed `#feature(...)` flag for every
source file in a compilation. Names start with an ASCII letter or `_` and may
contain ASCII letters, digits, `_`, or `-`; hyphens normalize to `_` (so
`-Ffoo-bar` is queried as `foo_bar`). Feature names can appear once on the
command line.

Values are typed strictly:
- `-Ffoo-bar` (no `=`) → `Bool` (`true`)
- `-Ffoo-bar=true` / `-Ffoo-bar=false` → `Bool`
- `-Ffoo-bar=1` / `-Ffoo-bar=-42` (signed 64-bit decimal integer) → `I64`
- `-Ffoo-bar=baz` (any other value, including empty `-Fempty=`) → `String`

```dew
#feature(use_fast && tier >= 2 && mode == "fast")
pub fn selected() -> U32 { 42 }

#feature(!use_fast || mode == "safe")
pub fn selected() -> U32 { 12 }
```

```sh
build/dewdrop-dew --target=wasm32-unknown -Fuse-fast -Ftier=2 -Fmode=fast app.dew > app.wasm
```

`#feature` guards the next top-level declaration in the same source file or
the next named field inside a struct, enum variant, or exact record.
Expressions support:
- Bare boolean tests: `name` (true iff `name` is `Bool(true)`) and unary `!expr`
- Boolean comparisons: `name == true`, `name != true`, `name == false`, `name != false`
- Signed 64-bit integer comparisons: `==`, `!=`, `<`, `<=`, `>`, `>=`
- String comparisons: `== "..."`, `!= "..."`
- Logical `&&` (higher precedence), `||`, and parentheses `(...)`

Built-in read-only compiler facts are always available to `#feature(...)` and
cannot be overridden via `-F`:
- `target`: `"x86_64"`, `"aarch64"`, `"riscv64"`, `"wasm32-unknown"`,
  `"wasm32-wasi"`, `"wasm32-js"`, or their `"-fp16"` variants. A native
  compiler defaults to its own architecture; the WASI-hosted compiler defaults
  to `"wasm32-wasi"`.
- `os`: `"linux"`, `"macos"`, `"windows"`, `"unknown"`, `"none"`, `"wasi"`,
  `"facet"`, or `"js"`. Use `--os=macos`, `--os=none`, or `--os=facet` to
  select target OS declarations. The compiler rejects unsupported target and OS
  combinations.
- `profile`: `"checked"`, `"compact"`, `"large"`, or `"kernel"`.
- `per_hart`: selected `--per-hart` register name when passed.
- `custom_caps`: `"true"` whenever `--max-scratch-slots` or
  `--max-recursion-depth` differs from `256`.
- `no_simd`: `Bool(true)` when `--no-simd` or `--profile=kernel` is active
  (unless explicitly set as a user `-Fno-simd` feature).

For other flags, a missing value makes bare `name`, `==`, `<`, `<=`, `>`, `>=`
false, and `!name` and `!=` true. Multiple `#feature` directives can guard the
same declaration or field and must all match.

#### Compile-time constants (`-D`)

Pass `-DNAME=VALUE` (or `-D NAME=VALUE`) to define a global compile-time `const`
binding visible directly in Dew source code (including `freestanding;` units).
Literals are typed automatically:
- Bare `-DNAME` (no `=`) → `I32` (`1`)
- Integers & typed integers (`42` → `I32`, `42u32` → `U32`, `-7i64` → `I64`, `0xFFu32`, `0b1010u8`)
- Floats (`3.14` → `F64`, `3.14f32` → `F32`)
- Booleans (`true`, `false` → `Bool`)
- Strings (quoted `"42"`, `b"..."`, `w"..."`, or bare words like `hello` / `0.3.1` → `String`)

`-D` definitions are strictly separate from `-F` feature flags (they do not
populate `#feature(...)`) and legacy targeting/compiler keys (`--target=...`,
`--os=...`, `--profile=...`, etc.) are rejected with exit `2`.

> **Planned C-context support:** The compiler driver retains raw `-D`
> `(name, value)` entries independently of Dew `const` synthesis so that `-D`
> definitions will also be exposed directly to C preprocessing and parsing
> contexts when Dewdrop adds C code support.

The lexer skips excluded declarations before parsing or name resolution.
Keep their outer delimiters and quoted literals closed so the lexer can find
the next declaration.

Only selected fields participate in duplicate-name checks, layout,
construction, and field access. The compiler skips an excluded field's type
after checking its name and colon. Keep the type's delimiters balanced. For
an exact record, the declared stride and offsets still apply, and at least one
field must be selected.

```dew
struct Entry<t> {
    value: t
    #feature(mode == "fast")
    mut cache: U64
}
```

### 2.3 Test declarations

A test is a top-level block in a checked source unit. It has the body semantics
of a function with no parameters and a `Unit` result. It can call private and
public functions in any source file in the package. The quoted description
uses the usual string escapes. Descriptions may repeat.

```dew
fn double(value: U32) -> U32 { value * 2 }

test "double handles a nonzero input" {
    assert(double(21) == 42)
}
```

Normal builds recognize the declaration and skip its body. The compiler's
`--test` option checks and emits each active test as a separate entry. `#feature` controls
whether a test participates. The runner compiles the suite once, then links
and runs each entry in a fresh process in source order. A normal return
passes the test. A trap fails the test, and the runner continues to the next
case. The runner exits with a nonzero status if any test fails.

```sh
dew test
dew test math.dew math_tests.dew
dew test --target=wasm32-wasi
dew test --runner=slipstream --target=wasm-wasi
```

With no source arguments, `dew test` looks for the nearest `dew.json` in the
current directory or its parents. It uses that directory as the project root
and falls back to the current directory when there is no manifest. It reads
`src/**/*.dew` or, when there is no `src` directory, `*.dew` at the root.
It also includes `tests/**/*.dew`. It sorts the paths before compilation.
Pass source paths explicitly to control which files compile together.

Tests default to the host's native target. An explicit `--target` selects
the target. Tests run natively for the host target and use Wasmtime by
default for `wasm32-wasi`. Use `--runner` to select a compatible runner.
Supplying only `--runner=wasmtime` or `--runner=slipstream` selects
`wasm32-wasi`.
`wasm-wasi` is a CLI alias for `wasm32-wasi`, and `wasm32-wasip2` (aliases
`wasm-wasip2`, `wasi2`) compiles for `wasm32-wasi` and links with
`scripts/link_wasm.py --wasi2` for adapter-free WASI 0.2 execution. Slipstream
uses the `slip` executable on PATH. Set `DEW_SLIPSTREAM` to use a specific
binary. Test sources can check the selected runtime with
`#feature(runtime == "wasmtime")`.

Supply any additional library declarations as source paths. WASI test
execution needs WABT, Binaryen and the selected runtime. Native test
execution uses the platform tools for the [native linker](runtime.md#linking-commands-and-target-capabilities).

### 2.4 Benchmark declarations

The self-hosted compiler supports top-level `bench "description" { ... }` blocks
in checked source units, together with the `black_box(expr)` optimization
barrier. Normal builds and `--test` builds skip `bench` bodies completely;
`--bench` emits each active benchmark as an entry executed by `dew bench`
(supporting `--list`, `-k`, `--samples`, `--save`, `--compare`, `--json`, and
`--target=...`). `#feature` guards apply to `bench` declarations just like
`test` declarations.

### 2.5 Locality hints

`#locality("group_id")` attaches a native code-placement hint to the next
non-`extern` function declaration (`fn`, `pub fn`, `export fn`, `recursive fn`,
or generic `fn`). It may follow `#feature(...)` guards and is valid in
`freestanding;` units.

```dew
#locality("hot_parse")
fn scan_token(pos: U32) -> U64 { ... }
```

The decoded `group_id` must be 1 to 64 ASCII bytes starting with `[A-Za-z0-9_]`
and containing only `[A-Za-z0-9._-]`. Repeating `#locality` on the same
declaration or applying it to `extern`, `struct`, `enum`, `type`, `test`, or
`bench` declarations is a compile error. Generic instantiations inherit their
template's group.

`#locality` has no observable semantic or runtime effect. On native targets
(`x86_64`, `aarch64`, `riscv64`), the compiler emits grouped functions into
`.text.locality.<group_id>` sections so the linker places functions sharing a
`group_id` contiguously across files and packages. Keep hot groups compact
(typically under L1 instruction cache capacity) so unrelated cold code does not
dilute the cluster. On Wasm targets, `#locality` is validated and ignored.

Use `#cold` to mark rarely executed functions (error/trap paths, fallback
emitters). `#cold` places the function (and its generic instantiations) in the
cold tail of `.text` on native targets and implies `#noinline` so its body is
not inlined into hot callers. `#noinline` suppresses inlining without moving
the function out of its normal `.text` neighborhood. (`#locality("cold")` is
retained as a compatibility alias for `#cold`.)

### 2.6 Capability decorators (`#impl`) and type-variable constraints

`#impl(<class>)` attaches a zero-vtable, statically monomorphized capability
implementation to a concrete, non-`extern`, non-`export`, non-`local`
**type-namespaced method** (`fn Type::name(...) -> Ret`). Bare free functions
and methods whose `Type::` namespace does not match the implemented target type
are rejected at compile time.

| Class | Required signature (`T` or `&T` params) | Built-in types | Operators / class call |
| --- | --- | --- | --- |
| `#impl(eq)` | `fn Type::name(a: T, b: T) -> Bool` | Integers, floats, `Bool` | `==`, `!=`, `Eq::eq(a, b)` |
| `#impl(ord)` | `fn Type::name(a: T, b: T) -> I32` (`<0`, `0`, `>0`) | Integers, floats *(NaN-safe total order in `Ord::cmp`)* | `<`, `<=`, `>`, `>=`, `Ord::cmp(a, b)` |
| `#impl(hash)` | `fn Type::name(v: T) -> U64` | Integers, `Bool` | `Hash::hash(v)` |
| `#impl(default)` | `fn Type::name() -> T` *(non-`Unit`, non-ref)* | Integers (`0`), floats (`0.0`), `Bool` (`false`) | `Default::default::<T>()` / `let x: T = Default::default()` |
| `#impl(and)` | `fn Type::name(a: T, b: T) -> T` | Integers | `&`, `And::and(a, b)` |
| `#impl(or)` | `fn Type::name(a: T, b: T) -> T` | Integers | `\|`, `Or::or(a, b)` |
| `#impl(xor)` | `fn Type::name(a: T, b: T) -> T` | Integers | `^`, `Xor::xor(a, b)` |
| `#impl(shl)` | `fn Type::name(a: T, b: T \| U32) -> T` | Integers | `<<`, `Shl::shl(a, b)` |
| `#impl(shr)` | `fn Type::name(a: T, b: T \| U32) -> T` | Integers | `>>`, `Shr::shr(a, b)` |
| `#impl(bitnot)` | `fn Type::name(a: T) -> T` | Integers | unary `~`, `BitNot::bitnot(a)` |
| `#impl(logical_and)` | `fn Type::name(a: T, b: T) -> Bool \| T` | `Bool` | `&&`, `LogicalAnd::logical_and(a, b)` |
| `#impl(logical_or)` | `fn Type::name(a: T, b: T) -> Bool \| T` | `Bool` | `\|\|`, `LogicalOr::logical_or(a, b)` |
| `#impl(add)` | `fn Type::name(a: T, b: T) -> T` | Integers, floats | `+`, `Add::add(a, b)` |
| `#impl(sub)` | `fn Type::name(a: T, b: T) -> T` | Integers, floats | `-`, `Sub::sub(a, b)` |
| `#impl(mul)` | `fn Type::name(a: T, b: T) -> T` | Integers, floats | `*`, `Mul::mul(a, b)` |
| `#impl(div)` | `fn Type::name(a: T, b: T) -> T` | Integers, floats | `/`, `Div::div(a, b)` |
| `#impl(rem)` | `fn Type::name(a: T, b: T) -> T` | Integers | `%`, `Rem::rem(a, b)` |
| `#impl(neg)` | `fn Type::name(a: T) -> T` | Integers, floats | unary `-`, `Neg::neg(a)` |
| `#impl(fmt)` | `fn Type::name(self: &T, f: &Fmt) -> Unit` | Integers, floats, `Bool`, `Unit`, `String`, `StrView`, `[U8; N]`, `Array<U8>` | `f"{x}"`, `f"{x:?}"`, `f"{x:!}"`, `Fmt::fmt(x, f)` |

The built-in prelude type `pub opaque struct Fmt` carries the formatting sink
and active debug/pretty/indent state. Inside `#impl(fmt)` methods (which may
use any method name on `Type::`), values write through `Fmt` methods:
`f.write_str(s: StrView)` (accepting `String`, `StrView`, `[U8; N]`,
`Array<U8>`, `&Array<U8>`), `f.write_bytes(s)`, `f.write_str_view(s)`,
`f.write_byte(b: U8)`, `f.write_char(ch: U32)`, `f.write_escaped(s: StrView)`,
`f.write_indent()`, `f.write(val)`, `f.write_debug(val)`,
`f.write_pretty(val)`, `f.is_debug()`, `f.is_pretty()`, `f.indent_level()`,
`f.len()`, and `f.as_bytes()`. Callers can also construct a writer directly over
an existing buffer with `Fmt::into(&out)` or `Fmt::with_flags(&out, debug, pretty)`.

```dew
struct Point { x: I32; y: I32 }

#impl(ord)
pub fn Point::cmp(a: &Point, b: &Point) -> I32 {
    if a.x < b.x { return -1 }
    if a.x > b.x { return 1 }
    if a.y < b.y { -1 } else if a.y > b.y { 1 } else { 0 }
}

#impl(eq)
pub fn Point::eq(a: &Point, b: &Point) -> Bool {
    a.x == b.x && a.y == b.y
}
```

- **Coherence:** At most one `#impl(<class>)` may be declared per `(class, type)`
  in a module, and built-in scalar capabilities cannot be overridden.
- **Borrowed `&T` parameters & reference comparisons:** Except for `default`,
  `#impl` methods may take either `(T, T)` or `(&T, &T)` (and `(T)` or `(&T)`
  for `hash`). Call sites automatically coerce between `T` and `&T`. Checked
  references `&T` inherit all capabilities of `T` except `default` and may be
  compared directly with `<`, `<=`, `>`, `>=`, `Ord::cmp`, `Eq::eq`, and
  `Hash::hash`. Scalar element-reference `==`/`!=` (`&arr[i] == &arr[j]`) and
  references to types without `#impl(eq)` continue to compare checked reference
  identity; `Eq::eq(&a, &b)` and `&Struct == &Struct` (when `#impl(eq)` is
  defined) compare by value.
- **Type-variable constraints:** Generic functions, structs, enums, and type
  aliases may constrain type parameters with `<T: ord>` or compound bounds
  `<K: eq + hash, V: default>` or `<T: add + sub + default>`. Constraints are
  checked at specialization time regardless of declaration order. Generic static
  methods may pass type arguments on the type name (`HashMap::<K, V>::new()`),
  on the method (`HashMap::new::<K, V>()`), or infer them from an expected type
  (`let m: HashMap<K, V> = HashMap::new()`).
- **Built-in `Array<T>` length/capacity methods:** Every checked `Array<T>`
  (for any element type `T`, including structs and enums) supports built-in
  `.push(v)`, `.truncate(n) -> U32`, `.clear() -> Unit`, and
  `.reserve(cap) -> Bool` in addition to `.length` / `.len`.
- **Built-in short-circuiting preserved:** `&&` and `||` on `Bool` retain
  short-circuit evaluation and boolean range/pattern proofs; `#impl(logical_and)`
  and `#impl(logical_or)` apply only to non-`Bool` types (and `&Bool`).

## 3. Types

Type syntax is:

```text
type         = scalar-type
             | vector-type
             | identifier
             | identifier "<" types ">"
             | "Array" "<" type ">"
             | "Ref" "<" type ">"
             | "&" type
             | "unsafe"? "fn" "(" (type ("," type)* ","?)? ")" "->" type
             | "[" ("U8" | "u8") ";" decimal "]"
             | "(" ")"
             | "(" type ")"
             | "(" type "," type ("," type)* ","? ")"
```

`()` in type position is `Unit`. Parentheses around one type are grouping.
Applied types accept at most six arguments, except that products have their
separate 32-field limit. A function pointer signature accepts up to six
parameters and one result with representations supported by the scalar ABI.

### 3.1 Scalar and vector types

The ordinary scalar types are:

| Type | Meaning |
| --- | --- |
| `U8`, `I8` | Unsigned and signed 8-bit integers |
| `U16`, `I16` | Unsigned and signed 16-bit integers |
| `I32`, `U32` | Signed and unsigned 32-bit integers |
| `I64`, `U64` | Signed and unsigned 64-bit integers |
| `USize`, `ISize` | Target-width unsigned and signed integers (64-bit on `x86_64`, `aarch64`, `riscv64`; 32-bit on `wasm32-*`) |
| `F32`, `F64` | IEEE binary32 and binary64 values |
| `Bool` | `true` or `false` |
| `Unit` | The single value `()` |

Lowercase `u8`, `i8`, `u16`, `i16`, `i32`, `u32`, `i64`, `u64`, `usize`, `isize`,
`f32`, `f64`, and `bool` are accepted aliases in type position.

Integer arithmetic on fixed-width and target-width types wraps modulo $2^W$
(two's complement for signed types), with division/remainder by zero and
signed `MIN / -1` deterministically trapping (native exit code `70`). Shift
counts mask modulo the type bit width (`& 7` for `U8`/`I8`, `& 15` for
`U16`/`I16`, `& 31` for 32-bit, `& 63` for 64-bit). Narrow integer operations
preserve canonical register representation (zero-extended for `U8`/`U16`,
sign-extended for `I8`/`I16`).

Explicit conversion intrinsics prevent silent truncation:
- **Lossless widenings:** `u32_from_u8`, `u32_from_u16`, `i32_from_i8`,
  `i32_from_i16`, `u64_from_u8`, `u64_from_u16`, `u64_from_u32`, `i64_from_i8`,
  `i64_from_i16`, `i64_from_i32`, `usize_from_u8`, `usize_from_u16`,
  `usize_from_u32`, `isize_from_i8`, `isize_from_i16`, `isize_from_i32`,
  `u64_from_usize`, `i64_from_isize`.
- **Checked narrowings / cross-sign conversions (trap on out-of-range):**
  `usize_from_u64`, `isize_from_i64`, `u32_from_usize`, `i32_from_isize`,
  `u8_from_u32`, `u8_from_usize`, `i8_from_i32`, `u16_from_u32`,
  `u16_from_usize`, `i16_from_i32`, `usize_from_isize`, `isize_from_usize`.
- **Explicit truncating / bit-reinterpreting conversions:**
  `usize_from_u64_trunc`, `isize_from_i64_trunc`, `u32_from_usize_trunc`,
  `i32_from_isize_trunc`, `u8_from_u32_trunc`, `u8_from_u64_trunc`,
  `u8_from_usize_trunc`, `i8_from_i32_trunc`, `u16_from_u32_trunc`,
  `u16_from_usize_trunc`, `i16_from_i32_trunc`, `usize_from_isize_bits`,
  `isize_from_usize_bits`.

The SIMD types are `V128`, `I8x16`, `U8x16`, `I16x8`, `U16x8`, `I32x4`,
`U32x4`, `I64x2`, `U64x2`, `F16x8`, `F32x4`, and `F64x2`. Their lowercase
spellings are also accepted. SIMD values may be locals, parameters, and
results, but not aggregate or product fields. SIMD host signatures are outside
this profile.

There are no implicit numeric promotions. Binary operands must have exactly
the same type. In particular, signedness and width never change merely because
an expression combines two values.

### 3.2 Products

A product type is written `(T, U, ...)` and has 2 through 32 fields. A
parenthesized single type or expression is grouping, not a one-field product.
Product values use the corresponding expression syntax and may have a trailing
comma:

```dew
let pair: (U32, Bool) = (42, true)
let nested = (pair, (1i64, 2i64),)
let (answer, enabled) = pair
```

Product destructuring is available only in an immutable `let`. It may nest.
Products require a fixed inline layout, so they cannot directly contain a
growable array or an array-wrapper struct. The total product layout is limited
to 256 scalar words.

### 3.3 Structs

A struct is nominal. Fields are stored in declaration order in a packed
scalar-word layout; the implementation adds no user-visible padding. Every
field initializer is required. Initializers evaluate in source order, then the
completed values are installed into their declared fields.

```dew
struct Point<t> {
  mut x: t
  y: t
}

let p: Point<I32> = Point::{ y: 2, x: 1 }
let q: Point<I32> = { x: 3, y: 4 }
p.x = 5
```

`Type::{ ... }` is a named constructor. `{ ... }` is accepted when the expected
type identifies one struct. Field separators may be line breaks, semicolons,
or both. Constructor spread and field defaults are not supported.

Only a field declared `mut` may be assigned after construction. A field or
index assignment is a block item, not a general value expression. A non-native
struct may own one or more growable `Array<T>` fields alongside scalar and
nested struct fields (including nested structs that own arrays). Array contents
may be mutated through field access (`s.nodes.push(...)`, `s.nodes[i] = ...`)
or borrowed (`&s.nodes`). Copying, passing by value, or returning a struct that
owns growable arrays deep-copies its owned array slots so ownership and LIFO
scratch reclamation remain deterministic and alias-free. Enums, tuples,
`#repr(C)`/`#repr(packed)` native structs, `Array<T>` elements, and `wasm32-js`
exported ABI boundaries cannot directly contain structs that own growable
arrays.

### 3.4 Enums

An enum is a nominal tagged union with at most 256 variants. A variant is a
unit variant, a tuple variant, or a named-field variant:

```dew
enum Answer<t> {
  Missing
  Found(t)
  At { item: t, fallback: I32 }
}

let a: Answer<I32> = Answer::Found(42)
let b: Answer<I32> = Missing
let c: Answer<I32> = Answer::At::{ item: 7, fallback: 0 }
```

An expected enum type permits an unqualified variant. A qualified generic
constructor may infer type arguments from its payload. A unit variant whose
generic parameters cannot be inferred requires a concrete expected type.

The tag occupies one scalar word. The payload layout is the maximum of the
variant layouts. An enum or struct may have at most 256 fields in a single
form, and its complete inline representation may not exceed 256 scalar words.

**Thin single-value newtype enums and module-level opacity.** When an enum has
exactly one tuple variant carrying a single payload field (`enum Ptr<t> {
Ptr(USize) }`, with or without `opaque`), it carries no discriminant tag word
and no extra storage: its size and alignment match the wrapped payload type,
and nested transparent single-variant ADTs accumulate zero representation
overhead. At compile time it remains a distinct nominal type (`Ptr<U64>` is
neither `USize` nor `Ptr<I64>`), supporting phantom generic parameters, and
recursive value cycles through thin newtypes are rejected. After type checking,
the compiler erases the wrapper to its underlying representation, so wrapping
and `match`-unwrapping compile to zero runtime overhead. A thin newtype whose
underlying representation is a scalar is eligible for `pub fn`, `export fn`,
`extern fn`, and `freestanding;` units. Named-field single-variant enums retain
their tagged representation unless annotated `#repr(transparent)`.

When a single-variant enum or struct is declared `pub opaque`, **both
construction and payload extraction** (qualified/unqualified constructors,
`match` / `is` destructuring patterns, field access, generic instantiations
`Type::<T>::Variant(...)`, constant evaluation, and casts) are restricted to
source files belonging to the declaring `--module` identity. Multiple source
files passed under the same module name share full access; external modules
may name, store, pass, and return the type only through `pub fn` operations
exported by the declaring module. See [`docs/native-abi.md`](native-abi.md) for
the exact ABI and compatibility consequences of transparent ADTs.

**Zero-niche optimization.** A two-variant enum having one unit variant and one
single-payload tuple variant whose payload carries a non-zero invariant (such
as `Option<NonNull<T>>`, `Option<fn(...) -> ...>`, or a transparent wrapper
around a `#non_zero` type) is lowered to a single machine word (`0` = empty
variant, non-zero = payload). Construction and `match` destructuring execute
purely in registers with zero allocations and zero runtime calls.

### 3.5 Aliases, generics, and `Self`

`type Name = T` is a **transparent alias**. Aliases may have type parameters,
may appear during generic inference, and erase completely to their underlying
type `T` during type resolution—they do not create a distinct nominal or
runtime type. Recursive alias cycles are rejected.

Because a transparent alias erases to `T`:
- Values typed as `Name` are interchangeable with `T` (so operators and
  functions expecting `T` accept `Name` directly without wrapping).
- Dot-method dispatch (`value.method(...)`) searches the underlying resolved
  type `T`, not the alias name `Name`.
- If you want a zero-overhead distinct nominal type that owns its own dot-method
  dispatch (`h.method(...)`), declare a **thin single-value newtype enum**
  instead: `enum Name { Name(T) }` (see §3.4). Thin newtypes carry no
  discriminant tag or runtime overhead while preserving a distinct compile-time
  type namespace.

Structs, enums, aliases, and free functions may declare at most six type
parameters. Generic routines are monomorphized. A call may infer arguments or
give all of them explicitly:

```dew
fn identity<t>(value: t) -> t { value }

let a = identity(42u32)
let b = identity::<U64>(42)
```

Inference uses parameter types, nested applied types, aliases, products,
arrays, references, constructor payloads, and an expected result type. All
parameters must resolve to concrete types. Conflicting or missing arguments
are errors. A source file may demand at most 256 function specializations.
Recursive generic aggregate expansion that changes its arguments is rejected.

Inside a concrete `impl`, `Self` names the implementation type. `Self` takes
no type arguments.

### 3.6 Arrays and references

`Array<T>` is a growable, ordered sequence. Supported element types are:
- All scalar integers, target integers, booleans, and floats: `Bool`, `U8`,
  `I8`, `U16`, `I16`, `I32`, `U32`, `I64`, `U64`, `USize`, `ISize`, `F32`,
  `F64` (and thin newtypes over them)
- `String` (immutable byte-sequence descriptor)
- Checked scalar/`String` element references (`&T`)
- Fixed-layout inline aggregates (1..256 scalar words): non-native structs
  (without owned `Array<T>` fields), enums, and tuples `(A, B, ...)` stored
  contiguously inline in the backing buffer

The historical bare `Array` spelling is an `Array<U32>` compatibility type.
Nested growable arrays (`Array<Array<T>>`), arrays of borrowed array views
(`Array<&Array<T>>`), SIMD vectors, fixed `[T; N]` arrays, `#repr(C)` /
`#repr(packed)` native structs, zero-word or >256-word aggregates, and structs
owning growable arrays are not supported as `Array<T>` elements. At the
`wasm32-js` export ABI boundary, direct array exports remain limited to the core
scalar element types (`Bool`, `U8`, `I32`, `U32`, `I64`, `U64`).

An array literal infers its element type from its first element or uses an
expected array type. An empty literal therefore requires an expected type.

```dew
let values: Array<I32> = [1, 2, 3]
values.push(4)             // returns the new length
values[0] = -1
let n = values.length      // `.len` is equivalent
```

Indexing is checked. Assigning at exactly the current length appends; assigning
beyond that position traps. `array_push(array, value)` returns the zero-based
index written, while `.push(value)` returns the new length. `for` and indexed
operations observe logical elements rather than backing words.

`&T` (such as `&U32`, `&String`, `&Array<T>`, `&MyStruct`, or `&MyNewtype`) is a
generational checked reference:
- an element reference for a supported scalar/`String` `T` (`&array[index]`,
  `array_ref`), accessed via `ref_get` and `ref_set`,
- a borrowed array view `&Array<T>` (`&array`), supporting indexing, `.len`,
  and `.push`,
- a checked struct borrow `&MyStruct` (`&s`, `&s.inner`, `&r.inner`, or
  `&array[index]` on `Array<MyStruct>`), supporting direct zero-copy field
  reads (`r.x`), `mut` field writes (`r.x = v`), nested struct borrows
  (`&r.inner`), and zero-copy access or borrowing of owned `Array<T>` fields
  (`&r.items`, `r.items.push(...)`, `r.items[i]`), or
- a checked thin-newtype borrow `&MyNewtype` for a single-value newtype enum
  wrapping `Array<T>` or a checked `struct`, unwrapped with zero overhead via
  `match r { MyNewtype(inner) => ... }`.

`&T` works in every type position (parameters, return types, `let`/`var`
annotations, generic arguments, struct/enum fields, `type` aliases, and
type-namespaced methods). `#repr(C)` / `#repr(packed)` native-layout structs
use raw pointers (`Ptr<T>`) rather than checked `&T`.

A reference contains checked identity, not a raw address. It follows an array
element when the backing allocation grows. Copying a reference preserves its
identity, and references of the same type compare by identity with `==` and
`!=`. Rebinding an owner does not immediately destroy the previous storage;
it remains live until its owning activation unwinds. Each access validates the
owner and traps if the reference is stale. A function may return a reference
into caller-owned storage, but a reference into its own temporary storage will
be stale after return and traps when used.

References may be passed among Dew functions and stored in supported arrays or
aggregate fields. They are rejected at foreign and exported ABI boundaries.

### 3.7 Byte sequences

`String` and `[U8; N]` are immutable contiguous byte sequences. A fixed byte
array length is part of its type. A contextual list such as `[0, 255]` may
construct a fixed byte array when `[U8; 2]` is expected.

`.len` and `.length` both return the byte count (`U32`), and `value[index]`
returns `U8`. Mutation is not supported. `null` represents an absent byte
sequence; without an expected fixed-array type it is a null `String`. Equality
and inequality on byte sequences are defined only when one operand is `null`;
there is no content comparison operator. Length or indexing on `null`, and
out-of-range indexing, trap.

### 3.8 Read-only byte views (`StrView`)

`StrView` is a first-class, non-owning, read-only byte/UTF-8 view scalarized on
the SSA tape to a `(ptr, len)` pair (zero heap allocation, zero scratch slots).
It unifies `String`, `[U8; N]`, `Array<U8>`, and `&Array<U8>` at API boundaries:

- **Implicit coercions:** `String`, `[U8; N]`, `Array<U8>`, and `&Array<U8>`
  implicitly coerce to `StrView` in function arguments, `let`/`var` bindings,
  assignments, `if`/`else`/`match` arms, `return`/`guard` values, struct/enum/tuple
  constructors, and `Array<StrView>` literals/pushes/stores. Coercing a `null`
  `String` produces an empty `StrView` (`len == 0`). Implicit coercion targets
  `StrView` directly and never bypasses nominal or `opaque` thin newtypes
  wrapping `StrView`.
- **Operations:** `.len` and `.length` return `U32`, `v[index]` returns `U8`
  with deterministic bounds checking (trap exit 70 on OOB), `v.slice(start, end)`
  returns a sub-`StrView` (also available directly on `String`, `[U8; N]`,
  `Array<U8>`, and `&Array<U8>`; traps if `start > end` or `end > len`), and
  `for b in v` iterates bytes. `StrView` values are immutable (`v[i] = ...` is
  a compile-time error).
- **Storage & collections:** `StrView` can be stored in structs, enums
  (`Option<StrView>`), tuples, thin newtypes, and `Array<StrView>` (providing
  O(1) random access over many slices with a single scratch slot).
- **Lifetime & aliasing:** `StrView` snapshots `(ptr, len)` at creation time;
  do not read from a `StrView` after mutating/growing/clearing the backing
  `Array<U8>` it borrows. Returning a `StrView` (or an aggregate containing one)
  that borrows a local `Array<U8>`, or storing a local-origin `StrView` into a
  caller-owned `&Struct` or `&Array<StrView>`, is rejected at compile time.
  Views borrowing `String`, `[U8; N]`, or caller-provided `StrView`/`&Array<U8>`
  parameters may be returned freely. Like `&T`, `StrView` is rejected at C/Wasm
  foreign and exported ABI boundaries (and in `fn_ptr`).

## 4. Bindings, blocks, and evaluation

`let` creates a binding that cannot be reassigned. `let mut` and `var` create a
binding that may be reassigned; the two forms are equivalent in this profile.
Binding immutability does not freeze referenced contents, mutable struct
fields, or a growable array.

```dew
let fixed = 1
let mut changing = 2
changing = changing + fixed
```

A block is a sequence of items surrounded by braces. Its value is its final
expression when that expression is not terminated as a statement. Otherwise
its value is `Unit`. Leaving a block removes its local names. Reaching a
statement after an unconditional return, break, or continue is an error.

Arguments, constructor fields, operands, and array literal elements evaluate
left to right. `&&` and `||` short-circuit. Assignment first evaluates the
right-hand side and then replaces the binding or selected storage.

Ordinary scalar values copy. Direct local aliases of a dynamic aggregate or
array refer to the same local object. By-value function parameters receive a
copy of dynamic arguments after every argument expression has been evaluated.
An instance method's `self` receiver is the exception: it refers to the
receiver so a `mut` field assignment is visible to the caller. Extracting a
nested aggregate field produces a detached value; a chained field assignment
updates the original path.

### 4.1 Scoped tasks

The self-hosted compiler accepts `let name = spawn worker(argument)`. The
worker is a directly named Dew function with signature `(U32) -> U32`. Its
call graph must consist of Dew functions and checked language operations.
Each task receives a copy of its scalar input after the parent evaluates the
argument once. The worker may use local arrays and call other worker
functions, including functions that spawn children of their own.

```dew
fn square(value: U32) -> U32 { value * value }

pub fn main() -> U32 {
    let left = spawn square(3)
    let right = square(4)
    join left + right
}
```

The task binding belongs to its declaring block. The binding's only expression
use is the unary expression `join name`, which waits for the result and
consumes the task. It binds more tightly than binary operators.
An explicit join requires an outstanding task on every incoming control-flow
path. Every exit from the declaring block, including `return`, `break`, and
`continue`, waits for any outstanding tasks in that block and discards their
results. Traps terminate the whole program.

The task may begin before the parent executes its next statement. The runtime
may also execute the task inline at spawn or join. Programs can rely on
completion at join or block exit. Linux (x86-64, AArch64, and RV64), macOS, and
Windows on x86-64 and AArch64 can run tasks in parallel. Other self-hosted
targets execute them serially.

## 5. Expressions and operators

Primary expressions include literals, local names, calls, constructors,
parenthesized expressions and products, arrays, field and index access, `if`,
and `match`. `if` and `match` are expressions. Any expression may be followed
by `.` field or method syntax on the same line or at the start of the next line.

Unary `+`, `-`, `!`, `~`, and `&` have higher precedence than the binary operators.
Binary precedence from lowest to highest is:

| Precedence | Operators | Associativity |
| --- | --- | --- |
| 1 | `||` | left, short-circuit |
| 2 | `&&` | left, short-circuit |
| 3 | `|` | left |
| 4 | `^` | left |
| 5 | `&` | left |
| 6 | `==`, `!=` | non-chaining |
| 7 | `<`, `<=`, `>`, `>=`, `is` | non-chaining |
| 8 | `<<`, `>>` | left |
| 9 | `+`, `-` | left |
| 10 | `*`, `/`, `%` | left |
| 11 | `**` | right |

Comparison operators cannot be chained. `is` takes a pattern on its right,
not a normal expression.

Integer addition, subtraction, multiplication, negation, and nonnegative
exponentiation wrap at the operand width. Built-in shift operators (`<<`, `>>`)
require same-width integer operands, with shift counts masked to 3, 4, 5, or 6
low bits for 8-, 16-, 32-, or 64-bit operands; right shift is arithmetic for
signed integers and logical otherwise. A negative signed exponent traps.

Integer division truncates toward zero. Division by zero and the minimum
signed value divided by `-1` trap. Signed remainder is derived from that
truncating quotient and has the dividend's sign. Floating point supports
addition, subtraction, multiplication, division, negation, equality, and
ordering. Built-in bitwise (`&`, `|`, `^`, `<<`, `>>`, unary `~`) and remainder
(`%`) operators require integers; nominal types may overload them via
`#impl(and)`, `#impl(or)`, `#impl(xor)`, `#impl(shl)`, `#impl(shr)` (accepting
either `(T, T)` or `(T, U32)`), `#impl(bitnot)`, and `#impl(rem)`.

The compiler folds operations only when doing so preserves target behavior and
required traps. Native floating-point folding is restricted to results proven
independent of the host rounding mode and exception behavior; Wasm folding
uses WebAssembly floating-point rules.

`reinterpret<VectorType>(value)` and `reinterpret::<VectorType>(value)` change
only the SIMD lane view and preserve all 128 bits. They are not general-purpose
numeric casts.

## 6. Functions, calls, methods, and recursion

A function returns its trailing block value or a value supplied to `return`.
Bare `return` returns `Unit`. Every reachable path of a non-`Unit` function
must produce the declared type. Calls are positional and may have a trailing
comma.

Free functions and **type-namespaced functions** (`fn Type::name<t>(...) -> Ret`)
can be called with ordinary positional arguments (`f(value, arg)`,
`Type::name(value, arg)`) or with **first-parameter method call** syntax
(`value.f(arg)`, `value.name(arg)`), which passes `value` as the first argument:

```dew
fn add(a: U32, b: U32) -> U32 { a + b }
fn identity<t>(x: t) -> t { x }
fn Array::push<t>(val: &Array<t>, a: t) -> U32 {
    let n = val.len
    val[n] = a
    val.len
}

let total = (40u32).add(2u32).identity::<U32>() // same as identity::<U32>(add(40u32, 2u32))
let items: Array<U32> = [1u32]
items.push(2u32) // resolves to Array::push(&items, 2u32) via value/ref receiver aliasing
```

In a type-namespaced declaration `fn Type::name<...>(...) -> Ret`, `Type` must
name a built-in type (`Array`, `String`, `Ref`, scalar, or SIMD type) or a
declared `struct`, `enum`, or `type` alias. Lowercase built-in spellings
(`u32`, `f64`, `string`, etc.) canonicalize to their uppercase built-in
namespace (`U32`, `F64`, `String`). Type-namespaced functions live in their
type's namespace and do not collide with free functions or identically named
methods on other types, but they may not share a name with a variant on the
same `enum` or collide with a free function sharing the mangled ABI name
`Type__name`.

Transparent `type` aliases (such as `type Handle = U64` or `type Scores = Array<U64>`)
erase to their underlying type during type resolution: their namespaced
functions are called with explicit qualification (`Handle::foo(h)`,
`Scores::total(&s)`), while dot-call syntax (`h.foo()`, `s.push(...)`)
dispatches on the underlying resolved type (`U64` or `Array`). When nominal
dot-method dispatch is desired without runtime overhead—as used across Dew's
standard library for array-backed containers (`HashMap`, `BitSet`, `Flags`,
`BinBuf`, `Reader`, `Writer`, etc.)—wrap the underlying type in a thin
single-value newtype enum (`pub opaque enum Handle { Handle(U64) }` or
`pub opaque enum HashMap { HashMap(Array<U64>) }`).

When calling `receiver.method(args...)` (or `receiver.method::<T>(args...)`):
1. The compiler looks up `Type::method` on the receiver's type namespace first
   (unwrapping `&T` and `&Array<T>` to `T` / `Array`), falling back to
   a free function `method`.
2. Exact receiver type matches take precedence (so `view.identity()` binds
   `t = &Array<T>`). If the receiver and first parameter differ only by
   `T` versus `&T`, the compiler aliases them automatically:
   - An owned `Array<T>`, checked `struct`, or borrowable thin newtype receiver
     auto-borrows to `&T` with zero copy.
   - A borrowed `&Array<T>`, `&Struct`, or `&Newtype` receiver opens
     to `T` (retaining by-value copy semantics).
   - An element reference `&T` receiver dereferences to `T`.
3. On growable arrays and array views, built-in `items.push(value)` is used
   unless a user-defined `fn Array::push` is declared in scope.
4. Automatic standard-library resolution in `dew` and the LSP triggers on
   qualified `Type::method` calls and stdlib-declared type names; bare dot-calls
   on prelude/built-in types (`xs.reverse()`, `s.starts_with(...)`) require at
   least one qualified `Type::method` reference or an explicit `"stdlib"` entry
   in `dew.json`.

The receiver is evaluated before the remaining arguments, and ownership,
borrowing, generic type inference, and explicit `::<Type>` arguments follow the
exact same rules as positional calls. Declare type-namespaced methods directly
with `fn Type::name(...) -> Ret` (inherent `impl Type { ... }` blocks from the
retired Goose bootstrap are no longer part of Dew):

```dew
struct Box<t> { mut value: t }
pub opaque enum Counter { Counter(U32) }

fn Counter::make(value: U32) -> Counter { Counter::Counter(value) }
fn Counter::get(self: &Counter) -> U32 {
    match self { Counter::Counter(v) => v }
}

let a = Counter::make(42)
let b = a.get()
```

Recursion is opt-in. Every call-graph cycle must enter a depth-charged
`recursive fn` body. At most 256 charged entries may be live in one checked
context. A guarded entry evaluates its guards and any early return before
the body charges depth. A cycle entirely within those entry paths is a
compile error.

For native calls through a typed function pointer, the compiler tracks known
Dew targets. If it cannot resolve a call to particular declarations, it
considers address-taken Dew functions with the same signature, including
functions whose addresses occur later in the source. This conservative check
can reject a program when a matching function never reaches that call at
run time. Code supplying a pointer from a foreign function or a raw address
is responsible for its target and any re-entry into Dew.

### 6.1 Function guards (`guard`)

A function body may begin with a contiguous block of `guard` statements before
any other statement or expression:

```text
guard-stmt      = "guard" expr "panic" line-end
                | "guard" expr "return" expr? line-end
```

```dew
fn divide_or_zero(a: U32, b: U32) -> U32 {
    guard b == 0 return 0
    a / b
}

fn require_nonzero(b: U32) -> U32 {
    guard b == 0 panic
    100 / b
}
```

Normative rules:

- **`guard` is a reserved keyword.** It cannot be used as a declaration,
  parameter, local, field, variant, or pattern binding name.
- **Top-of-function placement only:** `guard` statements are valid only as a
  contiguous prefix at the very start of a function body. Placing `guard` after
  any non-guard statement or inside a nested block (`if`, `while`, `match`) is
  a compile error.
- **Trigger-on-true semantics:** When the `Bool` condition evaluates to `true`,
  `panic` traps deterministically (native exit code `70`, identical to a failed
  `assert`), and `return [expr]` returns early with the given value (bare
  `return` is valid only when the function returns `Unit`). When the condition
  evaluates to `false`, execution falls through and the compiler assumes the
  negated fact (`!cond`) for all subsequent guards and body statements.
- **Pure conditions:** The `<expr : Bool>` condition in a `guard` must be pure
  (no mutations, allocations, loops, `assert`, `spawn`/`join`, `black_box`, or
  calls through function pointers or to `extern`, `recursive`, or impure functions). Only function parameters
  and `const` bindings are in scope.
- **`freestanding;` units:** `guard <expr> panic` is disallowed in
  `freestanding;` compilation units (consistent with `assert` and implicit
  runtime trap checks). `guard <expr> return [expr]` is allowed in
  `freestanding;` units.
- **Direct-call inlining and checked/unchecked entry split:** In the
  self-hosted compiler, every guarded function splits into a checked entry
  (used by exports, `spawn`, callbacks, debug stepping, and indirect calls) and
  an unchecked body (which assumes the negated guard facts). Direct call sites
  inline the callee's guard header with the caller's active proofs and call the
  unchecked body directly; guards proven `false` vanish into `OP_TOMBSTONE`,
  and inlined `guard ... panic` checks propagate their negated facts into the
  caller.

## 7. Control flow

### 7.1 Conditional expressions

`if` requires `Bool`, unless its condition is the special pattern form
described below. With `else`, both reachable branches must produce the same
type. Without `else`, the result is `Unit`. `else if` is accepted.

```dew
let magnitude = if value < 0 { -value } else { value }
```

The target conditional form is limited to:

```dew
const if native { ... } else { ... }
```

It is a block item, not a general expression. The active branch is compiled
for a native target and the other branch for Wasm. The inactive branch must
have balanced braces and closed strings, but is otherwise skipped rather than
type-checked.

### 7.2 Loops

`while condition { ... }` requires a Boolean condition. `for name in array {
... }` (or `for (a, b) in tuple_array { ... }`) iterates any supported
`Array<T>` or borrowed `&Array<T>` view from index zero to the length
captured before the loop. The loop variable is an immutable pattern binding.
General ranges and iterator protocols are not supported.

`break` exits the innermost loop and `continue` enters its next iteration.
They do not carry values. Mutated outer bindings are joined at loop headers
and exits with their declared types.

### 7.3 Match expressions

`match` is exhaustive and value-producing:

```dew
fn result(value: Answer<I32>) -> I32 {
  match value {
    Found(number), At { item: number, ... } if number >= 0 => number
    Missing => 0
    _ => -1
  }
}
```

Patterns are:

```text
pattern = literal
        | identifier
        | "_"-prefixed-identifier
        | "(" patterns ")"
        | struct-name "{" field-patterns "}"
        | variant
        | enum-name "::" variant
        | variant "(" patterns ")"
        | variant "{" field-patterns "}"
```

A plain identifier binds the whole value unless it identifies an enum variant
in the scrutinee type. `_` and every `_`-prefixed name are wildcards. Literal
patterns support integers and Booleans. Product, struct, and enum patterns may
nest.

A tuple pattern must account for every payload item. A trailing `...` accounts
for all remaining tuple items. A named-field pattern must name every field
unless it contains one `...`. `field` is shorthand for `field: field`.

Comma-separated pattern alternatives share one arm. Every alternative must
bind exactly the same names with the same types. A guard follows the patterns
with `if`; it must be `Bool`, may use the pattern bindings, and may not assign
to an outer local. Guards do not contribute to exhaustiveness.

For an enum or `Bool`, complete unguarded variants establish exhaustiveness.
A payload pattern that tests only part of a variant does not cover the full
variant; another complete arm or catchall is required. Scalar and aggregate
matches other than enum and `Bool` require a catchall. Duplicate complete
coverage and arms after complete coverage are errors. An empty enum needs no
arm.

All reachable arm results have one type. An arm body may be an expression, a
block, or an immediate `return`.

### 7.4 Pattern tests

`value is Pattern` produces `Bool`. Bindings from a standalone pattern test do
not escape the test. The conditional form exposes bindings in its optional
guard and then block:

```dew
if value is Answer::Found(number) && number > 0 {
  number
} else {
  0
}
```

This form is ungrouped: the `is` belongs directly to the `if` condition. The
guard short-circuits after a successful pattern and may not assign to outer
locals.

## 8. Built-in operations

The compatibility profile exposes built-ins used by its fixtures and compiler:

- Arrays: `array`, `array_get`, `array_set`, `array_push`, `array_length`,
  `array_ref`, `ref_get`, and `ref_set`.
- Exact roots: `append`, `load`, `borrow`, `read`, `length`, and `emit`.
- Layout constants: `size`, `align`, and `offset`.
- Checks, benchmarks, and word operations: `assert`, `black_box`, `depth`,
  `signed_less`, `u32_pair`, `u32_low`, `u32_high`, and `u32_from_u8`.
- SIMD: `simd_v128`, `simd_u32x4`, `simd_splat`, `simd_extract`,
  `simd_replace`, `simd_add`, `simd_sub`, `simd_mul`, `simd_div`, `simd_sum`,
  `simd_and`, `simd_or`, `simd_xor`, and `reinterpret`.
- Native code capability operations: `code_alloc`, `code_write_stub`,
  `code_publish`, `code_call`, `code_unlease`, and `code_release`.

`assert(false)` traps. `u32_pair(low, high)` joins two `U32` words into a
`U64`; `u32_low` and `u32_high` split it.
`u32_from_u8(value)` converts a `U8` to a `U32`, preserving values 0 through 255.

The SIMD arithmetic operations work lane by lane. Integer lanes wrap.
`simd_div` is floating-point only; `simd_mul` supports 16-, 32-, and 64-bit
integer lanes and floating lanes. Extracted signed 8- and 16-bit lanes are
sign-extended to `I32`; unsigned 16-bit lanes produce `U32`; `F16` lanes
produce `F32`. Extract and replace lane indices must be in-range literals.

The baseline targets support bit-preserving `F16x8` storage,
reinterpretation, bitwise operations, and extraction. Targets suffixed
`-fp16` enable the target's half-precision arithmetic and conversion profile:
AVX-512 FP16 and VL on x86-64, FP16 on AArch64, Zvfh on RV64, or the
WebAssembly FP16 proposal.

Native code capabilities are unavailable in Wasm and compile-time selection
must keep them out of an active Wasm branch. A page moves from writable to
read/execute on publication. The execution lease must remain live during a
call, and a leased page cannot be released. These capabilities are scoped to
one runtime context and cannot appear in source signatures or escape in a
return.

`share` has no successful form in this profile. Ordinary owner references are
rejected, and other uses report that shared storage is unavailable.

## 9. Memory and ownership model

Dew has no general garbage collector, tracing heap, destructors, or implicit
resource finalization. Storage is divided into independent bounded regions
with checked handles. A trap terminates or poisons the active runtime context;
it does not unwind Dew frames.

### 9.1 Scalars and inline aggregates

Scalars are carried directly. Ordinary structs, enum payloads, and products
are sequences of 32-bit scalar words. A 64-bit scalar or byte-sequence
descriptor occupies two words. Recursive aggregate edges are represented by
checked handles rather than unbounded inline expansion.

Nonrecursive aggregate temporaries use activation scratch storage. A function
records the scratch top on entry and restores it on every normal return.
Dynamic return values use a caller-owned destination allocated below argument
copies, so the destination survives the callee's restore. There are 256 scratch
slots per runtime context (slots 0–63 begin with 256 inline words; slots 64–255
begin with 8 inline words); a growable array may acquire a larger power-of-two
backing extent. Exhaustion traps.

Recursive aggregate snapshots use a separate linear arena. It holds at most
256 nodes, each no larger than 256 scalar words, for the command invocation.
Copies may share a published recursive snapshot. A chained write copies the
boxed path before changing it, so another copy retains its prior value.
Extracting a nested aggregate returns a detached snapshot.

### 9.2 Arrays and references

Each growable array owns one scratch slot and grows independently. Its checked
handle is meaningful only in the current runtime context and while its slot is
live. Array values are not raw pointers. Element and whole-array references
encode the slot identity and validate it at every access. Growth preserves the
identity; slot reuse changes a serial so stale references cannot alias a new
array accidentally.

There is no individual array deallocation or shrink operation. Normal function
return releases every scratch slot above the function's mark at once. A by-
value dynamic argument is copied into call-scoped scratch storage. A borrowed
`&Array<T>` shares the caller's storage instead.

### 9.3 Roots, literal bytes, and output

Exact roots are append-only linear regions separate from activation scratch.
Native runtimes reserve and commit them in 64-KiB granules. A Wasm object
exports one linear memory per root. Root contents remain live for the command
and are released with the runtime context.

Literal bytes live in immutable target data. Wasm uses a dedicated fixed-size
memory when byte data is present. Serialized `emit` output is staged in a
64-KiB buffer and is written only after a successful top-level return.

### 9.4 Multiple stacks and memories

The machine call stack, Dew scratch-slot stack, recursive arena, exact roots,
and callback-depth stack are separate resources. Exhausting one does not
silently consume another. The callback stack has 32 permits and the marked
recursion counter permits 256 live marked entries.

The emitted Wasm object uses the multi-memory proposal: zero or more root
memories, a scratch memory, an optional literal-byte memory, and an optional
recursive-arena memory. The linked checked runtime has its own memory and
mediates access to the application memories through typed imports. Linear
memory may grow but does not shrink; freed runtime scratch extents are reused.

The native representation provides the same logical separation with virtual
memory reservations and the native call stack. The safe source profile exposes
neither raw addresses nor an operation that converts a checked handle into a
pointer.

### 9.5 Threads and callbacks

One runtime context has one owner thread. Ordinary references, scratch handles,
and code capabilities cannot cross agents or threads. The current guest
profile has no worker runtime, shared memory, atomics, or blocking waits.

Before an `extern callback fn` call, the runtime arms one synchronous callback
permit. A callback must re-enter on the owner thread before the foreign call
returns and consumes that permit once. Idle, replayed, wrong-thread, and
unpermitted callback attempts return `U32.max` without entering Dew. Foreign
unwinding through Dew is outside the contract.

## 10. Runtime and binary contract

### 10.1 Generated object ABI

The native compiler writes deterministic little-endian ELF64 relocatable
objects for machine IDs 62 (x86-64), 183 (AArch64), and 243 (RV64). Source
definitions use `dw_` native symbols and checked runtime services use `dd_`.
Host declarations use the exact field symbol for an explicit binding or a `dh_`
prefix for the compatibility binding described in [Section 2](#2-module-grammar-and-declarations).
Public scalar functions use the target's Dew ABI. On Windows x86-64 the Dew
ABI deliberately remains System V, so a Win32 API call needs an ABI shim.

The self-hosted compiler supports up to 32 source parameters (with target ABI
stack spillover past register counts).
A dynamic result uses a hidden caller-owned destination. Native stack alignment
is 16 bytes at runtime boundaries. The common bridge checks alignment and
preserves the required callee-saved register bank for x86-64, AArch64, and RV64.

A Wasm object imports checked services from module `rt`. Source-declared
foreign functions use their explicit module and field or default to module
`host` and the Dew function name. Public scalar functions are exported by their
source names. Root memories, `$scratch`, and optional `$arena` are exported for
the checked host. Function imports in the binary import section are host ABI
entries.

### 10.2 Native platform interface files

The [runtime platform contract](runtime.md#runtime-platform-contract) specifies the native OS boundary. A platform implementation
provides:

| Symbol | Requirement |
| --- | --- |
| `dd_os_reserve(size, code)` | Reserve a stable, inaccessible 64-KiB-granular range. |
| `dd_os_commit(address, size, code)` | Make a reserved range read/write. |
| `dd_os_publish(address, size)` | Synchronize instructions as needed and make prepared code read/execute. |
| `dd_os_release(address, size)` | Release the complete reservation. |
| `dd_os_write(fd, address, size)` | Write bytes; `-4` is the normalized interrupted result. |
| `dd_os_exit(status)` | Terminate the process; runtime traps use status 70. |
| `dd_os_thread_key()` | Return a stable identity for the current thread. |

The common wrapper retries interrupted and partial writes until the full byte
span has been written or an error occurs.

The per-architecture and per-OS files are part of the runtime contract:

- `runtime/linux/x86_64.S`, `aarch64.S`, and `riscv64.S` provide libc-free
  startup, thread identity, memory syscalls, output, and exit. AArch64 performs
  explicit instruction-cache maintenance; RV64 uses `riscv_flush_icache`.
- `runtime/linux/entries.S` binds optional Dew entry points and
  `runtime/bridge.S` supplies the architecture-specific checked call bridge
  and code-stub template.
- `runtime/checked/macos.dew` uses libSystem, `MAP_JIT`, pthread identity, and
  instruction-cache invalidation. Its linked hosts are x86-64 and AArch64.
- `runtime/checked/windows.dew` uses kernel32 reservation, protection,
  instruction-cache, console, process, and thread services. The verified host
  is x86-64; an AArch64 link target exists but is not in the verified CI host
  matrix.
- `runtime/linux/compiler_io.S`, `runtime/driver/macos.dew`, and
  `runtime/driver/windows.dew` implement seekable source input for a
  self-hosted compiler executable. They are compiler-driver interfaces, not
  language intrinsics.

The checked policy and memory rules remain in `runtime/checked/`; platform
files do not redefine Dew ownership or trap semantics.

### 10.3 WebAssembly command linking

`dewlink` (`dew link` / `dew build --target=wasm32-wasi`; also mirrored by the
reference script `scripts/link_wasm.py`) links a compiled Dew Wasm object, the
checked runtime, a generated multi-memory adapter, and a command adapter. WABT
and Binaryen are used for composition and dead module-element removal.

Declare the host functions used by your application with `extern "std:wasi"`
or `extern "std:facet"`. The linker selects the Facet 0.1 command adapter when
the program imports Facet alone. WASI Preview 1 is the default, and
`--facet` explicitly selects Facet for commands with no direct host calls.

```dew
extern "std:wasi" {
    fn yield_to_host() -> U32 = "sched_yield"
    fn exit_app(status: U32) -> Unit = "proc_exit"
}

pub fn main() -> U32 {
    yield_to_host();
    exit_app(42);
    0
}
```

From the repository root, compile and link this source as a command.

```sh
dew build --target=wasm32-wasi -o build/app-command.wasm app.dew
# Or in two explicit steps:
build/dewdrop-dew --target=wasm32-wasi app.dew > build/app.wasm
build/dewlink --target wasm32-wasi build/app.wasm -o build/app-command.wasm
```

`stdlib/wasi.dew` and `stdlib/facet.dew` provide reusable declarations for
functions within the current foreign ABI of up to six scalar parameters and
at most one scalar result.

Both forms export `_start` and `memory`, and the host-I/O memory must be
memory zero. The command adapter invokes `run(U32) -> U32` when present,
otherwise `main() -> U32`, then exits with the returned status.
`--compiler-host` links the seekable WASI compiler driver.

### 10.4 Entry and trap behavior

A native linked program selects `run(U32) -> U32` when available or a
zero-argument `main` otherwise. Wasm command linking follows the same choice.
The runtime verifies that the top-level activation leaves no scratch slots,
callback frames, recursion entries, or live native code capability. Runtime
traps write a `trap: ...` diagnostic and use process status 70 natively. A
trapped embedded Wasm context is poisoned and must not be reused.

## 11. Compiler limits and deterministic output

The compatibility limits are observable compile-time or runtime checks, not
suggestions:

| Resource | Limit |
| --- | --- |
| Function parameters | 32 (spill warning >6 x86-64 / >8 AArch64 & RV64) |
| Type parameters or applied type arguments | 6 |
| Generic function specializations per source file | 256 default (configurable `1..65536` via `--max-specializations=N` or `--profile=...`) |
| Product fields | 32 |
| Struct fields or one variant's payload fields | 256 |
| Enum variants | 256 |
| Inline aggregate size | 256 scalar words |
| Function basic blocks | 512 |
| Expression operator nesting | 64 pending operators |
| Exact roots per module | 8 |
| Exact-root reserved extent | 32 64-KiB pages each |
| Scratch slots per context | 256 default (configurable `1..4096` via `--max-scratch-slots=N` or `--profile=...`) |
| Recursive arena nodes | 256 |
| Marked recursive entries | 256 live default (configurable `1..65536` via `--max-recursion-depth=N` or `--profile=...`) |
| Callback permits | 32 live |

The self-hosted compiler caches two sliding source windows across a joined
project (32 KiB for the first file and files larger than 64 KiB; 4 KiB for
smaller files). These window sizes affect memory use, not token or declaration
boundaries.

Compilation collects all declarations before checking bodies. The parser emits
SSA directly, the analyzer validates all source bodies and derives module
facts, and reachability retains exported or callback roots plus their callees.
Native and Wasm back ends consume the same typed semantics.

An unchanged compiler and unchanged input produce deterministic output on one
selected path. Repository gates additionally compare the exact reference
bytes for their bootstrap and self-host fixtures, native-hosted rebuilds, and
Wasmtime rebuilds. The complete Dew-written compiler is a byte-identical
Wasmtime fixed point. Changes not intended to alter emission must keep those
measured parity sets byte-identical. This invariant does not require the
bootstrap and self-host optimizers to emit the same bytes for every program
outside the compared fixture sets.

## 12. Explicit non-goals of this compatibility profile

The following are intentionally outside the profile:

- **Traits.** There are no trait declarations, trait bounds, trait objects,
  vtables, or `impl Trait for Type`. Only concrete inherent `impl` blocks exist.
- **Namespaces.** Joined declarations share one module scope. There is no
  namespace declaration, module qualifier, or source alias. `::` selects an
  enum variant, a concrete type method, or explicit generic arguments.
- **Closures.** Blocks are control-flow expressions, not storable function
  values. Functions cannot capture locals. There are no lambda expressions or
  closure environments.
- **Derives.** There is no derive attribute or automatically generated equality,
  ordering, formatting, cloning, or serialization implementation.
- Generic impl blocks, method-local generics, general iterator protocols,
  loop expressions with yielded values, exceptions, destructors, a general
  allocator, general-purpose casts, threads, shared memory, and atomics.

These exclusions are compatibility commitments. A future feature is not part
of this profile merely because another Goose-like language has it.

## 13. Prelude and historical Stage-0 coverage notes

The former Goose Stage-0 bootstrap (`compiler/`) was retired after `v0.1.0`
(preserved at tag `bootstrap-goose-final`). Today the self-hosted compiler in
`self_host/` is the sole Dewdrop compiler; the historical comparison below
records the remaining Stage-0 grammar items that are intentionally not part of
the self-hosted language.

### 13.1 `Option` and `Result` prelude

`Option` and `Result` are prelude types available in every source file of a
Dew module.

```dew
enum Option<t> { None; Some(t) }
enum Result<t, e> { Ok(t); Err(e) }
```

A top-level declaration using either name shadows that prelude name throughout
the module.

### 13.2 Self-hosted vs. retired Stage-0 coverage

| Construct or target | Retired Stage-0 (`bootstrap-goose-final`) | Dew self-host (`self_host/`) |
| --- | --- | --- |
| Concrete inherent `impl Type { ... }` | Accepted | Replaced by type-namespaced `fn Type::name(...)` |
| Exact `record` and `root` declarations | Accepted | Not parsed |
| `callback fn`, `extern callback fn`, `const if native`, and native code capabilities | Accepted | Not parsed or lowered as source facilities |
| Scoped tasks (`spawn` / `join`) | Outside bootstrap grammar | Accepted |
| `bench` declarations & `black_box` | Outside bootstrap grammar | Accepted (`--bench` / `dew bench`) |
| `wasm32-js` (`wasm-js`) ESM target | Not emitted | Accepted (`dew build --target=wasm-js`) |
| Function parameters | Up to 6 | Up to 32 (stack spill + target-aware warnings) |
| RV64 ELF emission (`riscv64`, `riscv64-fp16`) | Accepted | Accepted (RV64GC + Zba/Zbb + S-mode + opt-in `--rvv` RVV 1.0 + Zvfh) |
| `&T` references, `b'x'` byte literals, `local` visibility, profile-configurable caps (`--profile`, `--max-*`) | Outside bootstrap grammar | Accepted |
| Native memory foundation (`USize`/`ISize`, `I8`/`U16`/`I16`, `#repr`/`#align`/`#non_zero`/`#section`, `unsafe`, raw memory, fn pointers, zero-niche `Option`, atomics, `static`, `--os=none --profile=kernel`) | Outside bootstrap grammar | Accepted |

The self-hosted compiler supports positional calls, type-namespaced methods
(`fn Type::name(...)`), and first-parameter method calls (`value.f(arg)`,
including generic `value.f::<T>(arg)` and automatic `T` ↔ `&T` value/ref
aliasing). Array member operations such as `values.push(value)` are built in.

## 14. Native memory, `unsafe`, atomics, and bare-metal kernel profile

The self-hosted compiler extends Dew with explicit, auditable systems
programming primitives while preserving Dew's checked `&T` memory model
and zero-AST SSA architecture. See [`docs/native-abi.md`](native-abi.md) and
[`docs/memory-model.md`](memory-model.md) for the full ABI and memory model
specifications.

### 14.1 Native layout attributes and compile-time intrinsics

Struct and enum declarations may carry layout attributes:
- `#repr(C)` — C-ABI field layout in declaration order with natural alignment
  and tail padding so `sizeof(T)` is a multiple of `alignof(T)`.
- `#repr(packed)` — alignment 1 with zero internal or tail padding (field
  accesses must use unaligned raw memory operations when taking addresses).
- `#repr(transparent)` — single-non-zero-sized-field ABI transparency.
- `#repr(k1)` — K1 ABI layout for structs (declaration-order natural alignment)
  and enums (compact `u8`/`u16`/`u32` tag at offset 0 followed by naturally
  aligned payload union, compatible with both Dewdrop-compiled `.k1` files and
  upstream `k1` object files).
- `#repr(zig)` — Zig ABI layout for structs (fields sorted by descending
  alignment, preserving declaration order on ties) and enums (compact
  `u8`/`u16`/`u32` tag at offset 0 followed by naturally aligned payload union).
- `#repr(rust)` *(alias `#repr(Rust)`)* — Rust ABI layout for structs (fields
  sorted by descending alignment, then descending size, then declaration order)
  and enums (compact `u8`/`u16`/`u32` tag at offset 0 followed by naturally
  aligned payload union), shared identically across all six frontends
  (Dew `#repr(rust)`, Rust `#[repr(Rust)]`, C99 `__attribute__((repr_rust))`,
  Zig `extern "rust" struct`, K1 `@repr(rust)`, Lean 4 `@[repr(rust)]`).
- `#repr(union)` — C-style overlapping union layout (all fields at offset 0,
  size rounded up to max field alignment).
- `#align(N)` — raises type or `static` alignment to power-of-two `N` (up to
  65536; e.g., `#align(4096)` for page tables and slab pages).
- `#non_zero` — marks a single-field scalar wrapper as carrying a non-zero
  invariant (enabling zero-niche `Option<T>` lowering; construction requires
  `unsafe` and rejects compile-time literal `0`).
- `#section("name")` — places a `static` or `static mut` item into the named
  ELF section (e.g. `.rodata.boot`, `.bss.page_tables`).

Fixed-size inline arrays `[T; N]` are valid for any fixed-layout element type
`T` (including `#repr(C)` structs, transparent wrappers, and nested arrays) with
element stride `strideof::<T>()` and alignment `alignof::<T>()`.

Eight compile-time layout intrinsics fold to constants (`USize` or `Bool`)
during semantic analysis:
`sizeof::<T>()`, `alignof::<T>()`, `strideof::<T>()`, `paddingof::<T>()`,
`offsetof::<T>("field")`, `field_alignof::<T>("field")`,
`target_pointer_width()`, and `target_is_little_endian()`.

### 14.3 Lexical scratch reclamation (`scratch { ... }`) and `--warn-loop-alloc`

Dew's checked memory model uses bounded, deterministic LIFO scratch slots (256 by default; profile-configurable via `--max-scratch-slots`) with zero GC and zero destructors. While the compiler automatically inserts per-iteration `OP_SCRATCH_MARK`/`OP_SCRATCH_RESTORE` brackets for loops whose scratch allocations provably do not escape, outer borrows or aggregate reassignments can inhibit whole-loop reclamation.

- **`scratch { ... }` blocks:** Contextual block syntax (`scratch` followed immediately by `{`, so identifiers named `scratch` remain valid) opens a lexically scoped LIFO scratch region (`OP_SCRATCH_MARK`) on entry and reclaims all allocations made inside it (`OP_SCRATCH_RESTORE`) in `O(1)` on exit.
  - **Compile-time non-escape enforcement:** The block's result (and any scalar `return` inside it) must not be a scratch-allocated aggregate, owned array, reference, or `StrView`; outer mutable aggregate/array/ref/`StrView` bindings and outer object fields cannot be assigned values allocated inside the block; and `break`/`continue` cannot jump out of a `scratch { ... }` block.
- **`--warn-loop-alloc`:** Emits a compile-time warning whenever a `while` or `for` loop contains scratch allocations outside any balanced `scratch { ... }` block that cannot be automatically reclaimed per iteration, helping catch silent trap-70 scratch exhaustion statically.

### 14.2 Explicit `unsafe`, raw memory, stack storage, and function pointers

Unsafe operations require either an `unsafe { ... }` block or an `unsafe fn`
body (enforced uniformly, including inside `freestanding;` and `--profile=kernel`
units):
- Typed raw loads/stores: `raw_read::<T>(addr)`, `raw_write::<T>(addr, val)`,
  `raw_read_unaligned::<T>(addr)`, `raw_write_unaligned::<T>(addr, val)`,
  `raw_read_volatile::<T>(addr)`, `raw_write_volatile::<T>(addr, val)`.
- Bulk memory operations: `raw_mem_copy(dst, src, bytes)`,
  `raw_mem_move(dst, src, bytes)`, `raw_mem_set(dst, byte, bytes)`.
- Uninitialized / zeroed stack allocations and addresses: `var buf: T = uninit;`,
  `var buf: T = zeroed;`, `addr_of(binding)` (`USize`), `addr_of_mut(var_binding)`
  (`USize`, requires `var`).
- Typed function pointers: `fn(T1, T2) -> R` (and `unsafe fn(...) -> ...`),
  with zero-niche `Option<fn(...) -> ...>`. Native targets support
  `fn_ptr(name)`, indirect calls, and `fn_ptr_address` / `fn_ptr_from_addr`
  conversions. Calling an unsafe function pointer requires an `unsafe` context.
  Wasm targets support pointer type layout and diagnose these operations during
  compilation.
- Standard library pointer and slice abstractions live in `stdlib/ptr.dew`
  (`Ptr<T>`, `MutPtr<T>`, `NonNull<T>`), `stdlib/slice.dew` (`Slice<T>`,
  `MutSlice<T>`), `stdlib/addr.dew` (`PhysAddr`, `VirtAddr`, `PageAddr`,
  `FrameId`, `DmaAddr`, `UserPtr<T>`, `MmioPtr<T>`, `PerCpuPtr<T>`,
  `Handle<T>`), `stdlib/atomic.dew`, and `stdlib/alloc_foundation.dew`.

### 14.3 Hardware atomics and fences

Typed atomic intrinsics operate on aligned native addresses with compile-time
checked memory ordering constants (`ORDER_RELAXED = 0`, `ORDER_ACQUIRE = 1`,
`ORDER_RELEASE = 2`, `ORDER_ACQ_REL = 3`, `ORDER_SEQ_CST = 4`):
`atomic_load::<T>(addr, ord)`, `atomic_store::<T>(addr, val, ord)`,
`atomic_xchg::<T>(addr, val, ord)`, `atomic_fetch_add::<T>(addr, val, ord)`,
`atomic_fetch_sub::<T>(addr, val, ord)`, `atomic_fetch_and::<T>(addr, val, ord)`,
`atomic_fetch_or::<T>(addr, val, ord)`, `atomic_fetch_xor::<T>(addr, val, ord)`,
`atomic_cas::<T>(addr, expected, desired, succ_ord, fail_ord)`,
`compiler_fence(ord)`, and `memory_fence(ord)`. Invalid orderings (e.g.,
`Release`/`AcqRel` on load, `Acquire`/`AcqRel` on store, or `fail_ord` stronger
than `succ_ord` on CAS) are rejected at compile time.

### 14.4 Static items and bare-metal kernel profile

Module-level `[pub] static [mut] NAME: Type = zeroed | uninit | const_expr`
declarations emit ELF64 `.bss`, `.data`, `.rodata`, or custom `#section("...")`
symbols with requested `#align(N)`.

Compiling with `--os=none --profile=kernel` activates the bare-metal kernel
profile:
- Forces freestanding mode (no `dd_*` checked runtime dependencies) and disables
  auto-SIMD/XMM/YMM register emission (`--no-simd`).
- Supports `--emit-obj` object output, bare-metal ELF64 linking via
  `dewlink --os none --text-base ADDR [--stack-size BYTES]` (with synthesized
  `__bss_start`/`__bss_end`/`__stack_top` and canonical RV64 OpenSBI boot shim
  [`boot/rv64_sbi_entry.S`](../boot/README.md)), and `--nostdlib` linking with
  custom linker scripts (`--link-arg=-Tlinker.ld`).
- Provides privileged `unsafe` CPU intrinsics: x86-64 (`cpu_pause`, `cpu_halt`,
  `irq_disable`, `irq_enable`, `port_in8/16/32`, `port_out8/16/32`, `read_cr2`,
  `read_cr3`, `write_cr3`, `invlpg`, `rdmsr`, `wrmsr`) and RV64 S-mode / Zicsr /
  Zifencei (`csrrw`, `csrrs`, `csrrc`, `csrrwi`, `csrrsi`, `csrrci`,
  `sfence_vma`, `fence_i`, `wfi`, `sret`, `ecall`, `ebreak`).

Bounded capacities default to `256` under `--profile=checked` (the default) and
`--profile=kernel`, and can be overridden cleanly via `--profile=compact`
(`64` scratch slots, `64` recursion depth), `--profile=large` (`1024`
specializations, `1024` scratch slots, `1024` recursion depth), or explicit
`--max-specializations=N` (`1..65536`), `--max-scratch-slots=N` (`1..4096`), and
`--max-recursion-depth=N` (`1..65536`) flags (see
[Profile-Configurable Bounded Capacities](runtime.md#profile-configurable-bounded-capacities)).

### 14.5 First-class formal verification (`--prove` / `--prove-strict`) and C99 (`dew cc`)

Dew supports first-class formal verification contracts parsed via contextual
keywords (zero `#` decorators, zero `result` keyword), active only when
`--prove`, `--prove-only`, or `--prove-strict` is passed and skipped with zero
overhead otherwise:

- **Function header (alongside `guard`):** `requires <pure Bool>`,
  `returns(<ident> => <pure Bool>)`, `decreases <pure Int>`
- **Loop header (`while` / `for` body top):** `invariant <pure Bool>`,
  `decreases <pure Int>`
- **Inline body statements:** `prove <pure Bool>`, `assume <pure Bool>`,
  `proof { ... }`
- **Top-level proof units:** `spec fn name<T>(...) -> Ret { ... }`,
  `lemma name(...) { ... }`, `proof "description" { ... }`
- **Proof expressions:** `forall(i: T in lo..hi, cond)`, `old(expr)`,
  `by bmc(N)`

Verification failures (or any unproven function / `assume` under
`--prove-strict`) abort compilation before emission with exit code `4`.
Strictly `K_CORE` kernel-certified facts flow into the optimizer
(`proof_opt_bridge.dew`). See the normative
[Formal Verification Specification](formal-verification.md) for the proof-tape
kernel, overarching T1/T2/T3 theorems, and 426/426 full-repository
self-verification coverage.

For compiling other languages directly through the same zero-AST DewIR
`InstructionTape` pipeline (including cross-language interop in one zero-libc
binary), see [C99 (`dew cc`)](c99.md), [Rust (`*.rs` / `--cargo`)](rust.md),
[Zig 0.17.1 (`*.zig`)](zig.md), [Lean 4 (`dew lean` / `dew lake`)](lean.md),
and [K1 (`*.k1`)](k1.md).

The exact-record, callback, conditional-native, and executable-code forms are
historical low-level compiler facilities, not evidence for traits, source imports,
namespaces, closures, or derives. The implementation has no such inference.

[Executable aggregate and pattern fixture](../fixtures/reference.dew),
[generic function fixture](../fixtures/generic-functions.dew),
[generic type fixture](../fixtures/generic-types.dew),
[native ABI specification](native-abi.md),
[memory model specification](memory-model.md), and
[runtime platform contract](runtime.md#runtime-platform-contract) provide implementation
examples for this specification.
