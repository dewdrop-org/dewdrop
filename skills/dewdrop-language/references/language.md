# Writing Dew

## Files and names

Compile the package's files together. Top-level function and type references
can go forward. Package names must be unique. Use `local` before a function
(including a namespaced, recursive or unsafe one), type alias, struct, enum,
static or constant for file-private helpers. Different files can reuse local
names. A local declaration may shadow another file's package name. Keep local
types out of public signatures. `pub` and `local` are mutually exclusive.
Use plain `type` or `local type` for aliases.
Use `extern` for host/package bindings. There is no source-level `import`.

Identifiers are case-sensitive ASCII letters, digits and underscores with a
non-digit first character. Avoid keywords, builtin names and type names as
bindings. In particular, `guard` is reserved. `local` is contextual. Comments
use `//` or non-nesting `/* ... */`. Braces delimit blocks.

- End items with a newline or semicolon. Leave the final value unterminated.
  Split a long expression **after** the binary operator or group it. At the
  outer level a new line beginning with `-x` can start a new expression.
  A leading dot continues a method chain.
- Use commas for parameters, arguments, tuples, arrays, type arguments,
  positional payloads and alternatives within one match arm. Separate **named**
  fields, variants and distinct arms with newlines or semicolons.
- `let x = expr` fixes a binding. `var x: T = expr` and `let mut x = expr` allow
  reassignment. Write `x = x + 1`. Binding immutability still allows array
  updates and writes to fields declared `mut`. Evaluate arguments, operands,
  literal elements and initializers left to right. Assignment evaluates its
  right side before replacing the destination.

## Types, literals and operators

| Source | Meaning |
| --- | --- |
| `Bool`, `Unit` | `true` / `false`, and `()` respectively. No integer truthiness. |
| `I8`, `U8`, `I16`, `U16`, `I32`, `U32`, `I64`, `U64` | Fixed width. `ISize` and `USize` are 64 bits on native targets and 32 on Wasm. |
| `1_024`, `0xFFu8`, `0b11u32`, `4usize` | Decimal, hex and binary. Single underscores between digits. Use a lowercase type suffix (`U` also means `u32`). Context chooses the integer type, otherwise `I32`. |
| `F32`, `F64` | Decimal fraction or exponent, e.g. `1.5f32`, `2e3`. Default `F64`. Lowercase integer, float and bool type spellings also work. |
| `'A'`, `'λ'`, `b'A'`, `b'\xFF'` | One Unicode scalar yields `U32`. Byte characters yield `U8` and require ASCII or a byte escape. |
| `"abc"`, `b"abc"`, `w"abc"`, `f"{n}"` | UTF-8 `String`, fixed bytes, fixed UTF-16LE **bytes**, formatted `Array<U8>`. See [storage](storage.md). |

Quoted literals stay on one physical line. Escapes include `\n`, `\r`, `\t`,
`\0`, `\\`, `\"`, `\'`, `\xHH` and `\u{1F642}` (1–6 hex digits, valid scalar,
no Unicode escape in a byte character). Literal values must fit.

Binary precedence, low to high, is `||`, `&&`, `|`, `^`, `&`, equality
(`== !=`), comparison (`< <= > >= is`), shifts (`<< >>`), `+ -`, `* / %`.
Group mixed expressions explicitly. Comparisons do not chain. Built-in Bool
logic short-circuits. Unary forms include `+x`, `-x`, `!flag` and `&items`.
Use multiplication for squares. The historical `**` syntax fails on the
self-hosted compiler. Bitwise operations and remainder require integers.

- Match signedness and width on both sides. Give literals a suffix when the
  expected type is unclear. There is no general `as` cast or `U32(x)`.
- Choose the intended conversion. `u32_from_u8(b)` widens, `u8_from_u32(n)`
  is **not** a built-in. `u8_from_u32_trunc(n)` keeps low bits and
  `i32_from_u32_bits(n)` preserves the bit pattern. `u32_pair(lo, hi)` builds
  a `U64`. Split it with `u32_low` and `u32_high`. Verify each intrinsic
  spelling in the compiler's `self_host/10_frontend/parser.dew` or a fixture
  before extrapolating a new pair.
- Runtime integer arithmetic wraps to width, shifts mask the count, signed
  right shift extends the sign. Division truncates toward zero. Zero divisors
  and signed minimum divided by -1 trap. For checked math see the installed
  `stdlib/checked_math.dew`.
- Declare top-level `const` names beginning with A–Z. Constants support
  literals, fixed tables, layout queries, integer arithmetic, shifts, bitwise
  expressions and acyclic references. Constant evaluation rejects overflow,
  invalid shift counts and division errors.

For checked narrowing, validate first. An out-of-range value must never
silently turn into another byte.

```dew
fn to_byte(n: U32) -> Option<U8> {
    guard n > 255 return None
    Some(u8_from_u32_trunc(n))
}

test "narrowing preserves the boundary" {
    assert(to_byte(255) is Some(255))
    assert(to_byte(256) is None)
    let shift = 8u32
    assert(1u64 << u64_from_u32(shift) == 256u64)
}
```

## Functions, data and dispatch

```dew
struct Point { mut x: I32; y: I32 }

fn Point::move_by(p: &Point, dx: I32) -> Unit {
    p.x = p.x + dx
}

#impl(eq)
fn Point::same(a: &Point, b: &Point) -> Bool {
    a.x == b.x && a.y == b.y
}

fn equal<T: eq>(a: T, b: T) -> Bool { a == b }

test "borrowed receiver updates the original" {
    let p = Point::{ x: 1; y: 2 }
    p.move_by(3)
    assert(equal::<Point>(p, Point::{ x: 4; y: 2 }))
}
```

- Every `fn name(a: T, b: U) -> R { ... }` declares its result. Use `Unit`
  for effects and bare `return`. Return a value on every reachable non-Unit
  path. Parameters are immutable. Use a local `var` for a counter or pass a
  borrow to mutate caller storage. Calls are positional. No closures, lambdas or default arguments.
- Supply all struct fields exactly once. Context can permit `{ x: 1; y: 2 }`.
  A chained field assignment updates its path. Extracting an aggregate field
  can create a detached value. Borrow the field to modify it in place.
- `enum Reply<t> { Missing; Found(t); At { value: t; index: U32 } }` supports
  `Reply::Missing`, `Reply::Found(42)`, `Reply::At::{ value: 42; index: 0 }`.
  Give an expected type for unqualified or underconstrained variants, e.g.
  `let x: Option<U32> = None`. Prelude `Option<t>` has `Some(t)` and `None`.
  `Result<t, e>` has `Ok(t)` and `Err(e)`. A package declaration can shadow
  either. Use `match` to propagate errors. There is no postfix `?` or unwinding.
- `type Name = T` is transparent. Use `Name::method(x)` for alias-specific
  functions. Dot lookup sees the underlying type. `enum Id { Id(U32) }` is
  nominal with one tuple variant, one payload and no tag overhead.
  `pub opaque` on structs/enums restricts construction to the defining module.
  Other modules can call factories, inspect fields and match values. Files in
  one project share module identity unless separated by the build.
- Destructure fixed-layout products using `let (x, y) = pair`.
  Use a pattern instead of `pair.0`. Parentheses around one value group it.
  Use flat products. Nested destructuring and owned arrays inside products
  can be rejected.
- Functions, structs, enums and aliases accept up to six type parameters.
  Infer from arguments and the expected result or give **all** call arguments
  with `f::<U32>(x)`. Nested type applications like `Option<Option<U32>>`
  use ordinary angle brackets. Generic functions specialize statically.
  Payloads must have a supported layout. In particular, `Option<Array<U8>>`
  is rejected. Consider `Option<StrView>` over caller-owned data or return
  a status and fill a caller-supplied buffer.
- Write `fn Type::method<t>(receiver: &Type<t>, arg: t) -> Unit`. Dot calls
  try the type namespace then a free function with the receiver first.
  Exact matches win. Eligible receivers can auto-borrow, open a borrow
  by value or read an element reference. Use explicit `Type::method(&x, arg)`
  when resolving ambiguity. Avoid variant name collisions and mangled
  `Type__method` free names. No inherent `impl Type {}` blocks or implicit self.

## Capabilities

Put `#impl(class)` on a concrete method of the implementing type. Free,
generic, local, extern and export functions cannot provide these capabilities.
The method name is yours. Constrain a generic with e.g. `<K: eq + hash>`.
There are no trait declarations, derives or vtables.

| Capability | Signature shape and use |
| --- | --- |
| `eq`, `ord` | Two operands, return `Bool` for equality or `I32` for ordering (negative, zero, positive). `Eq::eq(a, b)`, `Ord::cmp(a, b)`. |
| `hash`, `default` | One operand to `U64`, or no operands to an owned non-Unit value. `Hash::hash(x)`, `Default::default::<T>()`. |
| `add sub mul div rem and or` | Two operands to the same type for arithmetic, remainder and bitwise AND/OR. |
| `neg` | One operand to the same type for unary minus. |
| `logical_and logical_or` | Two operands, result `Bool` or the implementing type. |
| `fmt` | `fn Type::show(self: &Type, f: &Fmt) -> Unit`. See [formatting](storage.md). |

Use values or supported borrows for operator operands. An ordering
implementation alone does not supply a separate equality implementation.

## Control flow, patterns and recursion

```dew
enum Hit { Left(U32); Right(U32); Miss }

fn score(h: Hit) -> U32 {
    match h {
        Left(n), Right(n) if n > 0 => n
        _ => 0
    }
}

recursive fn sum_to(n: U32) -> U32 {
    guard n == 0 return 0
    n + sum_to(n - 1)
}

test "match and recursion" {
    assert(sum_to(score(Hit::Right(3))) == 6)
}
```

- `if cond { a } else if other { b } else { c }` and `match` are
  expressions. Conditions require Bool. Value paths must agree in type.
  Use `while i < end { ... }` for ranges and `for x in xs { ... }` for
  supported arrays, borrows and byte views. A loop captures its initial
  iteration length. Loop bindings are immutable. `break` and `continue`
  target the innermost loop and carry no value. Avoid unreachable statements.
- `match` must be exhaustive. Guarded or partial patterns cannot establish
  complete coverage. Cover every Bool or enum case unconditionally, or add
  a final wildcard. Other nonempty domains need a catchall. Alternatives
  bind the same names with the same types. Avoid duplicate or shadowed arms.
- Match literals, variants, tuples and named fields. `Point { x; y: other }`
  binds two names. Use `...` to omit remaining fields or a tuple suffix.
  In scalar patterns uppercase names select constants, lowercase names bind,
  and **any** underscore-prefixed name discards its value.
- `if item is Some(n) && n > 0 { ... }` binds in the extra condition and
  then-block. Use this form in place of Rust-style `if let`. A standalone `is` yields only Bool. Pattern guards cannot
  assign outer locals.
- Write contiguous guards first in a function. `guard bad panic` and
  `guard bad return fallback` act when **true**. Only pure conditions over
  parameters and constants are allowed. Use `if` for later checks.
  Each recursive call cycle needs a charged `recursive fn` body. Guards run
  before charging depth, so recursion solely through entry guards is invalid.
