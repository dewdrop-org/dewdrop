# A Tour of Dew

This tour introduces Dew's syntax, expression model, strict numeric rules, control flow, explicit recursion, and conditional compilation. Every example works with the self-hosted compiler (`./dew`).

---

## 1. Syntax Style: Clean, Line-Oriented, Case-Sensitive

- **Comments:** Line comments start with `//` and run to the end of the line. Block comments use `/* ... */` and may span multiple lines.
- **Semicolons are optional:** A physical line break ends a statement, declaration, struct field, enum variant, or match arm. You can still use `;` to put multiple items on one line (for example, `enum Flag { Off; On }`).
- **Line continuations:** An expression automatically continues onto the next line after a binary operator, comma, or opening delimiter (`(`, `[`, `{`). A line break *before* an operator ends the expression.
- **Identifiers:** Start with an ASCII letter or `_`, followed by ASCII letters, digits, or `_`. Names and keywords are case-sensitive. Identifiers starting with `_` act as wildcards in patterns.

---

## 2. Bindings: `let`, `let mut`, and `var`

Dew bindings are immutable by default:

```dew
let fixed = 10            // cannot be reassigned
let mut counter = 0       // mutable binding
var total = 0             // exact synonym for `let mut`

counter = counter + 1
total = total + fixed
```

> **Important distinction:** `let` prevents reassigning the *variable* itself, not mutating its contents. A `let` binding holding a growable `Array<T>` can still have elements pushed or overwritten, and a `let` struct can still update fields marked `mut`.

Function bodies, `if`/`else` branches, and `match` arm blocks `{ ... }` introduce a lexical scope and evaluate to their final expression (or `Unit` if ended with a statement or semicolon):

```dew
fn compute_score(boost: Bool) -> I32 {
    if boost {
        let base = 20
        let bonus = 22
        base + bonus      // branch block evaluates to 42
    } else {
        0
    }
}
```

*(Note: In general expression position such as `let x = { ... }`, braces construct a contextual struct literal rather than a standalone statement block.)*

Unreachable statements after an unconditional `return`, `break`, or `continue` are compile-time errors.

---

## 3. Literals & Strict Numeric Typing

### Integer literals

Integer literals may be decimal, hexadecimal (`0x` / `0X`), or binary (`0b` / `0B`), and may use `_` between digits for readability (`1_000_000`, `0xFF_00`, `0b1010_0101`). Supported type suffixes are `u8`, `i8`, `u16`, `i16`, `i32`, `u32`, `U` (alias for `u32`), `i64`, `u64`, `usize`, and `isize`:

```dew
let byte: U8 = 255u8
let signed = -42i32
let unsigned = 1_000u32
let alias_u32 = 1_000U
let mask = 0xFFu32
let flags = 0b0101_1010u8
let wide = 9_000_000_000u64
let min_i32: I32 = -2147483648
```

When an integer literal has **no suffix**:
1. If context supplies an expected integer type (e.g., `let n: U64 = 42`, a function argument, or the other side of a binary operator), the literal adopts that type.
2. Otherwise, it defaults to `I32`.
3. The literal must fit inside the chosen type, or compilation fails.

### Floating-point literals

Floating literals use a decimal point or exponent and support `f32` and `f64` suffixes. Without a suffix or expected type, they default to `F64`:

```dew
let half: F32 = 0.5
let avogadro = 6.02e23f64
let quarter = 0.25f32
```

The compiler rounds decimal literals directly to IEEE-754 binary32 or binary64 using round-to-nearest-even.

### Strings, UTF-16, byte, and character literals

- `"hello\n"` has type `String` — an immutable, contiguous sequence of UTF-8 bytes.
- `b"ABC"` has fixed byte array type `[U8; 3]`.
- `w"hi"` encodes its decoded Unicode scalar values as immutable little-endian UTF-16 bytes (`[U8; N]`, 2 bytes per BMP code point, 4 bytes for surrogate pairs).
- `'a'`, `'\n'`, `'\x41'`, and `'\u{1F4A7}'` are **character literals** of type `U32` evaluating to their Unicode scalar value (also usable directly as constant `match` patterns).
- Supported escapes: `\n`, `\r`, `\t`, `\0`, `\\`, `\"`, `\'`, `\xHH` (two hex digits), and `\u{H...}` (1–6 hex digits for a valid Unicode scalar value).
- Quoted string and character literals cannot span raw physical newlines.
- `.len` returns byte length (`U32`) and `s[i]` returns a `U8` byte. Indexing out of range traps.

### No implicit numeric promotions

One of Dew's core rules is **zero implicit type conversions**. Both sides of a binary operator must have the **exact same type**:

```dew
let a: U32 = 10
let b: U64 = 20
// a + b          <-- COMPILE ERROR: U32 and U64 cannot be mixed!
```

When you intentionally convert widths, use Dew's explicit helpers:
- `u32_from_u8(byte)` converts `U8` → `U32`.
- `u32_pair(low, high)` packs two `U32`s into a `U64`; `u32_low(x)` and `u32_high(x)` unpack them.
- `reinterpret::<VectorType>(v)` reinterprets 128-bit SIMD lane views.

---

## 4. Operators & Overflow Semantics

### Precedence (lowest to highest)

| Precedence | Operators | Notes |
| --- | --- | --- |
| 1 | `\|\|` | Short-circuit logical OR |
| 2 | `&&` | Short-circuit logical AND |
| 3 | `\|` | Bitwise OR (integers) |
| 4 | `^` | Bitwise XOR (integers) |
| 5 | `&` | Bitwise AND (integers) |
| 6 | `==`, `!=` | Non-chaining equality |
| 7 | `<`, `<=`, `>`, `>=`, `is` | Non-chaining ordering & pattern test |
| 8 | `<<`, `>>` | Bit shifts (integers) |
| 9 | `+`, `-` | Addition, subtraction |
| 10 | `*`, `/`, `%` | Multiplication, division, remainder |
| 11 | `**` | **Right-associative** exponentiation (`2 ** 3 ** 2 == 512`) |
| Unary | `+`, `-`, `!`, `&`, `join` | Bind tighter than all binary operators |

### Predictable integer behavior

Dew specifies exact semantics across every target (x86-64, AArch64, RV64, Wasm):

- **Wrapping math:** `+`, `-`, `*`, unary `-`, and nonnegative `**` wrap silently at the operand width (`U8`, 32-bit, or 64-bit).
- **Masked shifts:** Shift counts are masked to the low 3 bits (`U8`), 5 bits (32-bit), or 6 bits (64-bit). Right shift (`>>`) is arithmetic for signed integers and logical for unsigned integers.
- **Trapping operations:**
  - Division or remainder by `0` **traps**.
  - Signed minimum divided by `-1` (e.g., `I32::MIN / -1`) **traps**.
  - A negative signed exponent in `**` **traps**.
- **Division & remainder:** Integer division truncates toward zero; remainder has the sign of the dividend (`-9 / 2 == -4`, `-9 % 2 == -1`).

---

## 5. Functions

Functions declare parameter types and a return type explicitly. Use `Unit` or `()` when a function does not return a value:

```dew
fn add(a: I32, b: I32) -> I32 {
    a + b
}

fn check_positive(n: I32) -> Unit {
    assert(n > 0)
}
```

Key rules:
- **Up to 32 parameters** per function (31 if returning a dynamic aggregate, since the hidden destination uses one ABI slot). When ABI parameters exceed the target's register argument count (**6** on x86-64, **8** on AArch64 and RV64; silent on Wasm), arguments spill cleanly on the stack and the compiler emits a target-aware spill warning.
- **Explicit early return:** `return expr` exits early; bare `return` returns `Unit`.
- **Visibility (`pub`, default package-wide, and `local`):**
  - Default (no modifier): visible to all files in the same package.
  - `pub fn`: exports a function at the native/Wasm ABI boundary *if* its parameters and return type are host-representable scalars (or JS-hoistable types on `wasm32-js`); otherwise it remains callable within the Dew package.
  - `local`: restricts a top-level `fn` (including `recursive fn`, `unsafe fn`, generic `fn`, and `fn Type::name`), `const`, `static`, `struct`, `enum`, or `type` declaration to the **single source file** that declares it, allowing different files in a multi-file package to reuse helper names like `local fn parse_step` without colliding.
- **Evaluation order:** Function arguments, struct initializers, array elements, and binary operands always evaluate strictly **left to right**.

### Type-namespaced functions & method calls

You can declare functions directly inside a type's namespace with `fn Type::name<t>(...) -> Ret` (where `Type` is a `struct`, `enum`, `type` alias, or built-in type such as `Array`, `String`, `U32`, or `F64`), or write ordinary free functions. Both can be called positionally (`Type::name(value, arg)`, `f(value, arg)`) or with **first-parameter method call** syntax (`value.name(arg)`, `value.f(arg)`):

```dew
struct Vec2 { x: U32; y: U32 }

fn Vec2::new(x: U32, y: U32) -> Vec2 { Vec2::{ x: x; y: y } }
fn Vec2::translate(v: Vec2, dx: U32, dy: U32) -> Vec2 {
    Vec2::{ x: v.x + dx; y: v.y + dy }
}
fn Vec2::manhattan(v: Vec2) -> U32 { v.x + v.y }

fn identity<t>(x: t) -> t { x }

let total = Vec2::new(10, 12)
    .translate(8, 12)
    .manhattan()
    .identity::<U32>() // 42
```

Method resolution and **value/ref aliasing** rules:
- **Type namespace first:** `receiver.method(args...)` checks `Type::method` on the receiver's type namespace first (unwrapping `&T` and `&Array<T>` to `T`/`Array`), then falls back to a free function `method`. Type-namespaced methods never collide with free functions or identically named methods on other types.
- **Automatic `T` ↔ `&T` receiver aliasing:** Exact receiver matches win first; otherwise:
  - An owned `Array<T>`, checked `struct`, or borrowable thin newtype receiver (such as `HashMap`, `BitSet`, `Flags`, or `BinBuf`) auto-borrows to `&T` with zero copy (so `m.put(k, v)` and `items.append_in_place(3)` work without `&m` / `&items`).
  - A borrowed `&Array<T>`, `&Struct`, or `&Newtype` receiver opens to `T` (keeping by-value copy semantics).
  - An element reference `&T` receiver dereferences to `T`.
- **Transparent `type` aliases:** User-defined transparent aliases such as `type Scores = Array<U64>` erase to their underlying type during type resolution—call their namespaced functions with explicit qualification (`Scores::total(&s)`), while dot-calls dispatch on the underlying type (`Array`). When you want nominal type safety and dot-method dispatch with zero runtime overhead, wrap the representation in a `pub opaque enum` thin newtype (as the standard library does for every array-backed type).
- **Built-in `.push`:** On growable arrays and views, built-in `items.push(item)` is used unless a user-defined `fn Array::push` is declared in scope.
- **Multi-line chains:** Member and method chains starting with `.` may continue across lines without extra parentheses. The receiver always evaluates before the remaining arguments.

### Function guards (`guard`)

You can place pure precondition guards at the very top of a function body using `guard <expr> panic` or `guard <expr> return [expr]`. When `<expr>` (`Bool`) is `true`, the guard triggers immediately; otherwise the negated fact is proven for the rest of the function—and at direct call sites, the compiler inlines the guard and skips straight to the unchecked body (eliminating guards that the caller already proved):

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

Guard conditions must be pure (no mutations, allocations, loops, `assert`, or impure calls). `guard ... panic` is disallowed in `freestanding;` modules, while `guard ... return` is allowed.

### Formal verification contracts (`--prove` / `--prove-strict`)

Dew also supports first-class formal verification statements using contextual keywords (no `#` decorators and no `result` keyword). Contracts execute **only** when `--prove`, `--prove-only`, or `--prove-strict` is passed (`dew prove`, `dew prove --prove-strict`, `dew check --prove`, `dew build --prove`) and are skipped with zero overhead otherwise:

```dew
fn clamp_u32(x: U32, lo: U32, hi: U32) -> U32 {
    requires lo <= hi
    returns(res => res >= lo && res <= hi)
    if x < lo { return lo; }
    if x > hi { return hi; }
    x
}

proof "clamp keeps result in range" {
    let v = clamp_u32(100u32, 10u32, 50u32)
    prove v >= 10u32 && v <= 50u32
}
```

Loop headers additionally accept `invariant <pure Bool>` and `decreases <pure Int>`, and top-level units support `spec fn`, `lemma`, and `proof "..." { ... }` (plus `forall`, `old`, and `by bmc(N)`). Under `--prove-strict`, every concrete non-`spec` function must carry verifiable proof obligations with **zero `assume` statements** — the exact mode under which all **363/363** `.dew` files in Dewdrop verify themselves. Strictly `K_CORE` kernel-certified facts (`proof_check.dew`) flow directly into Dewdrop's optimizer (`proof_opt_bridge.dew`) to elide redundant bounds/guard checks. See the [Formal Verification Specification](../formal-verification.md).

---

## 6. Control Flow

### `if` / `else` expressions

`if` is an expression. The condition must be `Bool` (unless using an [`if x is Pattern` test](03-types-and-patterns.md#7-pattern-tests-with-is)). When `else` is present, both branches must produce the same type; without `else`, the result is `Unit`:

```dew
fn abs_i32(n: I32) -> I32 {
    if n < 0 { -n } else { n }
}

fn classify(n: I32) -> U32 {
    if n < 0 {
        0
    } else if n == 0 {
        1
    } else {
        2
    }
}
```

### `while` loops

```dew
fn sum_up_to(limit: U32) -> U32 {
    var i = 0u32
    var total = 0u32
    while i < limit {
        i = i + 1
        if i == 3 {
            continue
        }
        if i > 10 {
            break
        }
        total = total + i
    }
    total
}
```

`break` and `continue` target the innermost loop and do not carry values.

### Iterating over arrays (`for` and `while`)

Use `for` loops to iterate directly over any growable `Array<T>` or borrowed `&Array<T>` (including tuple destructuring on `Array<(A, B)>`), or use an indexed `while` loop when you need the element index:

```dew
fn sum_array(items: &Array<I32>) -> I32 {
    var total = 0
    for value in items {
        total = total + value
    }
    total
}

fn sum_pairs(pairs: &Array<(U32, U32)>) -> U32 {
    var total = 0u32
    for (a, b) in pairs {
        total = total + a + b
    }
    total
}
```

> **Note:** Dew does not have general range syntax (`0..10`) or iterator protocols—use `for item in array` for array traversal and `while` for numeric ranges or index-based loops.

---

## 7. Opt-In Recursion (`recursive fn`)

In Dew, recursion is **forbidden by default**. Any direct or mutual call cycle must pass through at least one function explicitly marked `recursive fn`:

```dew
recursive fn factorial(n: U32) -> U32 {
    if n <= 1 {
        1
    } else {
        n * factorial(n - 1)
    }
}
```

Why?
1. **Intentional call-graph safety:** Accidental infinite recursion is caught at compile time if you didn't opt in.
2. **Checked runtime depth:** Entering a `recursive fn` increments a dedicated runtime recursion counter. Exceeding the live recursion limit deterministically traps instead of silently overflowing the native machine stack.

---

## 8. Conditional Compilation (`#feature`)

Use `#feature(...)` to conditionally include top-level declarations or struct/enum fields based on compile-time `-Fname=value` feature flags (whereas `-Dname=value` defines typed compile-time `const` bindings):

```dew
#feature(mode == "fast")
fn factor() -> U32 { 10 }

#feature(mode != "fast")
fn factor() -> U32 { 1 }

struct Config {
    limit: U32
    #feature(debug == "on")
    trace_id: U32
}
```

Pass values on the CLI:

```sh
./dew -Fmode=fast -Fdebug=on app.dew > app.o
```

Built-in read-only compiler features:
- `target` — e.g., `"x86_64"`, `"aarch64"`, `"riscv64"`, `"wasm32-wasi"`, `"wasm32-unknown"`, `"wasm32-js"`, or their `"-fp16"` variants.
- `os` — `"linux"`, `"macos"`, `"windows"`, `"wasi"`, `"facet"`, `"js"`, `"none"`, or `"unknown"`.
- `profile` — `"checked"` (default), `"compact"` (64 scratch slots / 64 recursion depth), `"large"` (1024 specializations / scratch slots / recursion depth), or `"kernel"` (bare-metal freestanding + `--no-simd`). Individual caps can also be tuned via `--max-specializations=N`, `--max-scratch-slots=N`, and `--max-recursion-depth=N`.
- `per_hart` — string value equal to the `--per-hart <MODE>` argument when supplied (e.g. `"tp"`, `"sscratch"`, `"gs"`, `"fs"`, `"tpidr_el0"`, `"tpidr_el1"`, `"hook"`, or `"none"`; unset otherwise, so query with `per_hart == "tp"`).
- `custom_caps` — string `"true"` whenever the resolved `max_scratch_slots != 256` or `max_recursion_depth != 256` (including under `--profile compact` and `--profile large`), otherwise `"false"` (query with `custom_caps == "true"`).

Additional compiler- and runner-set `#feature(...)` flags:
- `no_simd` — set automatically to `true` under `--no-simd` or `--profile kernel`.
- `runtime` — passed automatically via `-Fruntime=<runner>` by `dew test` (`"native"`, `"wasmtime"`, `"slipstream"`, or `"qemu-<arch>"`).

*(Target ISA extensions on `riscv64` are controlled via CLI flags `--rvv`, `--no-zba`, and `--no-zbb` rather than `#feature(...)` keys.)*

Expressions support bare boolean flags (such as `#feature(no_simd)`), `!`, `==`, `!=`, signed integer comparisons (`<`, `<=`, `>`, `>=`), `&&` (higher precedence), `||`, and parentheses. Unset custom flags make `==` false and `!=` true. Excluded declarations are skipped by the lexer, so keep their braces and string literals balanced.

---

## 9. Six Things That Surprise Newcomers

1. **Strings don't support `==` on content:** `a == b` on `String` is only valid when comparing against `null` (`s != null`). Use `String::eq(a, b)` or `bytes_equal(a, b)` from [`stdlib/bytes.dew`](05-stdlib-handbook.md#5-bytes-strings-builders--binary-buffers-bytesdew-buffersdew-binbufdew) to compare string contents.
2. **Named fields use newlines or `;`, not commas:** Write `Point::{ x: 1; y: 2 }` (or put each field on its own line), never `Point::{ x: 1, y: 2 }`. The same rule applies to struct definitions, named enum variants, and named patterns.
3. **Arrays are copied on by-value calls:** Passing `items: Array<U32>` gives the callee an independent copy! To mutate an array—or avoid copying it—pass `&items` to a parameter of type `&Array<U32>` (or dot-call an `&Array<U32>` method, which auto-borrows `&items`).
4. **No implicit integer widening:** `1u8 + 1u32` is a compile error. Write `u32_from_u8(1u8) + 1u32`.
5. **Unsuffixed integers default to `I32`, not `U32`:** When writing a `U32` loop counter without a type annotation, write `var i = 0u32` (or `var i: U32 = 0`).
6. **No `import` statements:** Project `.dew` files share one flat scope (`dew` auto-discovers `src/**/*.dew` next to `dew.json` and auto-resolves `stdlib/*.dew` modules from referenced symbols or `dew.json` `"stdlib"`; pass `--no-auto-stdlib` or invoke `dewdrop-dew` directly if you want manual stdlib file lists).

**Next:** [Data Modeling, Generics & Pattern Matching →](03-types-and-patterns.md)
