# Dew source compatibility

The source grammar follows the scalar and aggregate portions of the original Dewdrop specification. The reference audit used the local `jtenner/dewdrop` `origin/master` snapshot at `bee06e1db879940c4cefc3d047063790a339cdea`. The Goose frontend lowers these forms directly to the shared SSA tape. Both executable targets use the same type and storage rules.

```dew
pub struct Point<t> {
  x: t
  y: t
}

pub enum Answer<t> {
  Missing
  Found(t)
  At {
    item: t
    fallback: I32
  }
}

fn result(value: Answer<I32>) -> I32 {
  match value {
    Found(number) => number
    At {
      item: number
      ...
    } => number
    Missing => 0
  }
}

pub fn main() -> I32 {
  result(Answer::Found(42))
}
```

## Supported forms

| Area | Source forms |
| --- | --- |
| Declarations | `fn`, `pub fn`, `struct`, `enum`, `type`, concrete inherent `impl` blocks, and forward function and type references. |
| Blocks and scalars | Newline-delimited items, tail expressions, `let mut`, assignments, `return`, `U8`, `I32`, `U32`, `I64`, `U64`, `F32`, `F64`, `Bool`, and `Unit`. Literals support decimal separators and explicit suffixes. Semicolons and lower-case integer and float names are accepted. |
| Structs | Named and contextual construction, field access, `mut` fields, nested inline values, and generic declarations. Concrete methods support `self`, `Self`, instance calls, and type-qualified calls. |
| Enums | Unit, tuple, and named variants, generic and recursive types, qualified and expected-type constructors, and payload-based inference for qualified generic constructors. A small `.dew` prelude supplies `Option<t>` and `Result<t, e>` when the file leaves those names available. |
| Products and arrays | Structural tuples with 2–32 fields, nested `let` destructuring, typed growable arrays, checked element references, and indexed mutation. |
| Strings and fixed byte arrays | `String`, `[U8; N]`, escaped literals such as `"line\n"` and `b"\x00\xff"`, contextual `[0, 255]` initializers, `.len`, and checked byte indexing. |
| SIMD | Raw `V128` values, bit-preserving reinterpretation, signed and unsigned integer lane views, and `F16x8`, `F32x4`, and `F64x2` floating-point views. |
| Control flow | `if` and `else if` expressions, imperative `while`, scalar-array `for`, `break` and `continue`, and opt-in `recursive fn`. |
| Patterns | Exhaustive `match`, guarded and comma-separated alternatives with matching bindings, nested payload patterns, wildcard bindings, struct rest patterns and trailing tuple rest patterns. An ungrouped `if value is Pattern(binding)` exposes the binding in its `&&` guard and then block. |
| Calls and generics | Positional calls, inferred or explicit `name::<Type>(value)` specializations, nested applied type expressions, and transparent aliases. Type parsing splits `>>` into two closers only in an applied type. |

The parser tracks physical line endings and uses an iterative operator stack for binary expressions. Incomplete expressions can continue onto the next line. Arithmetic, comparisons, bitwise operators, shifts, short-circuit operators, and right-associative `**` keep their precedence. The lexer reads regular files through a 64 KiB window and interns token spellings used by the parser. An analysis pass collects module facts. A second pass optimizes and emits each retained body, with symbolic Wasm calls resolved when final function indices are available. Each demanded generic specialization uses the declaration's saved byte range. The limit is 256 function specializations per source file.

Context sets the type of an unsuffixed literal when it supplies a scalar hint. Outside that context, unsuffixed integers default to `I32` in `.dew` and `U32` in `.dw`. Decimal and exponent-form floats default to `F64`. `F32` and `F64` support addition, subtraction, multiplication, division, negation, and comparisons. Signed integer division truncates toward zero. Integer division by zero and signed quotient overflow trap. Integer addition, subtraction, multiplication, and nonnegative exponentiation wrap at the operand width. Before encoding, the compiler folds constant arithmetic, comparisons, shifts, and integer powers. Checks that can trap remain in the instruction stream.

Native floating-point operations follow the host's floating-point environment. Native comparisons are quiet for quiet NaNs and signal invalid operation for signaling NaNs. Native arithmetic folds only when a small dyadic proof establishes an exact, normal, nonzero result under every rounding mode. Native comparisons fold for values that avoid denormal and NaN exceptions. Wasm folding uses Wasm floating-point rules.

## Growable arrays and references

```dew
let numbers: Array<U32> = [10]
let first: Ref<U32> = &numbers[0]
let saved: Array<Ref<U32>> = [first]
numbers.push(20)
numbers[numbers.length] = 30
ref_set(saved[0], 42)
assert(numbers[0] == 42 && numbers.length == 3)
```

Each array grows independently as storage permits. It supports `.push(value)`,
`.length` (also `.len`), checked reads, indexed overwrites, and append by assigning at
the current length. An index beyond the next element traps. `.push()` returns
the new length. The existing `array_push(array, value)` returns the index assigned
to the new element. Arrays can contain `Bool`, `U8`, `I32`, `U32`, `I64`,
`U64`, and references to those element types.

`&array[index]` and `array_ref(array, index)` create a checked `Ref<T>`. Use `ref_get` and `ref_set`
to read and write the element, or compare references of the same type with
`==` and `!=`. A reference follows its element through growth. Array arguments
are still copied by value. Copying a reference preserves its identity. Rebinding
a variable leaves references to its previous array valid until that storage's
owning activation ends. A dereference after the owner expires traps. References
can pass among Dew functions and live in aggregate fields or arrays.

Borrow a whole array with `&numbers` and pass it as `Ref<Array<U32>>` to share
the backing storage with a Dew function. The borrow supports indexing, `.length`,
and `.push()`. Mutations through the borrow are visible to its owner. The
runtime validates the owner on each access, and an expired borrow traps.

`u32_pair(low, high)` packs two unsigned words into a `U64`.
`u32_low(bits)` and `u32_high(bits)` extract them at the original width.

## SIMD and loop optimization

`simd_v128(low, high)` packs two `U64` halves in little-endian lane order. `reinterpret<F64x2>(bits)` or `reinterpret::<F64x2>(bits)` changes the lane interpretation while preserving all 128 bits. The cast emits no machine instruction. The lane views are `I8x16`, `U8x16`, `I16x8`, `U16x8`, `I32x4`, `U32x4`, `I64x2`, `U64x2`, `F16x8`, `F32x4`, and `F64x2`. Lowercase aliases are accepted.

`simd_u32x4(a, b, c, d)` packs four lanes in order. `simd_splat<T>(value)` broadcasts a scalar into a specified lane view. Plain `simd_splat(value)` uses the expected vector type when available and otherwise produces `U32x4`. `simd_extract(vector, lane)` and `simd_replace(vector, lane, value)` take an in-range literal index. Signed 8- and 16-bit lanes extract as sign-extended `I32`, unsigned 16-bit lanes extract as `U32`, and half-precision lanes extract as `F32`.

`simd_add` and `simd_sub` operate lane by lane. `simd_mul` supports 16-, 32-, and 64-bit integer lanes and floating-point lanes. `simd_div` takes floating-point vectors. Integer arithmetic wraps at the lane width. `simd_sum` sums four 32-bit integer lanes with wraparound. `simd_and`, `simd_or`, and `simd_xor` operate on the bits of any 128-bit view.

`F16x8` reinterpretation, bitwise operations, and extraction work on baseline x86-64, AArch64, RV64 with RVV, and core Wasm. The `-fp16` target variants add hardware or proposal conversions, splat, replace, and packed add, subtract, multiply, and divide. The native profiles require AVX-512 FP16 and VL on x86-64, FP16 on AArch64, and Zvfh on RV64. The Wasm profile requires the [WebAssembly FP16 proposal](https://github.com/WebAssembly/fp16/blob/main/proposals/half-precision/Overview.md).

Vector values can live in bindings and cross source-defined calls. Aggregate fields and host signatures use the existing storage and scalar ABI rules. The native SIMD targets use SSE2 on x86-64, Advanced SIMD on AArch64, and RVV 1.0 on RV64. Wasm uses `v128` and the core SIMD instructions.

The compiler fully unrolls eligible single-block counted `while` loops with up to eight known iterations and a unit step. It also vectorizes zero-based `U8` sum, AND, OR, and XOR reductions over immutable byte sequences, including loops with a length computed before entry. These reductions preserve null checks, process 16 bytes per vector iteration, and handle the remainder one byte at a time. Ordinary loops can hoist an invariant byte-length check and eliminate offset bounds checks when an unsigned branch proves them. Wasm emits structured control flow for supported reducible CFG layouts.

## Storage and interoperability

Ordinary inline structs, enums, and tuples use bounded linear scratch storage. They can be passed by value and returned into a caller-owned destination. Struct field values are stored after their initializer expressions run in source order. A direct local alias or `self` receiver sees mutations of the same object. Ordinary by-value parameters receive a copy. Extracting a nested inline value copies it, while a chained field assignment updates the original inline slot.

Strings and fixed byte arrays hold immutable contiguous bytes. Length and indexing operate on bytes. The contextual `null` literal represents an absent string or fixed array, and `== null` and `!= null` test for absence. Length and indexing trap on null, and indexing traps on an out-of-range index. Source-defined functions and aggregate fields can carry byte sequences. Exported and foreign signatures use scalar numeric and Boolean values. Exact-layout records also accept `u64` fields.

Recursive layout edges use checked handles to snapshots in a per-invocation linear arena. Copies can share those snapshots, and a chained assignment copies the boxed path before mutating it. Extracting a nested aggregate produces a detached value whether the field is inline or boxed. The arena holds up to 256 nodes of up to 256 scalar words each. A recursive call cycle must contain a `recursive fn` entry, and the runtime allows at most 64 live marked entries. Expanding generic recursion and cyclic aliases produce compile errors. Exhausted arenas and recursion depth trap.

A scalar `pub fn` can use the native or Wasm host ABI. A public aggregate signature is usable inside the compilation unit. The fixture hosts invoke scalar `pub fn main()` when a Stage 1 `run` export is absent. Stage 1 roots, exact-layout records, callbacks, and native code-page operations continue to use the [Stage 0 contracts](stage-0.md).

An external function can select its host binding explicitly:

```dew
extern fn host_increment(value:U32)->U32 = "services-é"."math.increment";
```

On Wasm this declares the function import `services-é.math.increment`; the local Dew name is independent of both binding names. On native targets the field name (`math.increment`) is the exact undefined link symbol; the module name has no native meaning. Module and field names may be identifiers or quoted strings with the ordinary string escapes. Decoded names must be nonempty, valid UTF-8, and contain no NUL. The same source contract therefore produces valid Wasm names and remains representable as a native ELF symbol. An external declaration without `= module.field` retains the compatibility binding `host.<function-name>` on Wasm and `dh_<function-name>` on native targets. Calls use the existing foreign entry and exit gates in either form.

The Dew-written compiler accepts top-level package imports such as
`import { add } from "../math/package.dew";`. Every function declared in a
dependency can be selected and called by its name. A project can gather its
own files with `import "lib/math.dew";`. Those files share one project scope.
The Goose bootstrap takes a single source file. Traits and their implementations, generic impls
and method-local generics, derives, closures, general iterator protocols, functional
loop expressions, and package tooling remain outside this compatibility profile.
The byte-sequence API provides construction, length, and indexing. Inline aggregate
layouts and match coverage have profile limits. A refutable payload pattern needs a
full variant arm or a catchall to prove coverage.

[The executable compatibility fixture](../fixtures/reference.dew) and [the scalar and byte-sequence fixture](../fixtures/scalars.dew) return 42 on both targets. The checker also exercises type and constructor errors, non-exhaustive matches, incompatible pattern bindings, and recursion and arena exhaustion.
