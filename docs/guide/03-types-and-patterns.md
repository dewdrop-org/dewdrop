# Data Modeling, Generics & Pattern Matching

Dew gives you expressive algebraic data types—products (tuples), structs, tagged enums, generics, and exhaustive pattern matching—while keeping every representation predictable and free of hidden heap allocations or vtables.

---

## 1. Scalar Types

| Type | Lowercase Alias | Meaning |
| --- | --- | --- |
| `U8`, `I8` | `u8`, `i8` | Unsigned (`0..255`) and signed (`-128..127`) 8-bit integers |
| `U16`, `I16` | `u16`, `i16` | Unsigned and signed 16-bit integers |
| `I32`, `U32` | `i32`, `u32` | Signed and unsigned 32-bit integers |
| `I64`, `U64` | `i64`, `u64` | Signed and unsigned 64-bit integers |
| `USize`, `ISize` | `usize`, `isize` | Target pointer-width integers (64-bit on native, 32-bit on `wasm32-*`) |
| `F32`, `F64` | `f32`, `f64` | IEEE-754 single and double precision floats |
| `Bool` | `bool` | `true` or `false` |
| `Unit` | `()` | Single unit value `()` |

*(SIMD vector types `V128`, `I8x16`..`F64x2` are covered in [Scoped Concurrency & SIMD](07-concurrency-and-simd.md#2-128-bit-simd-and-fp16).)*

---

## 2. Products (Tuples)

A product bundles scalar values inline without naming a struct:

```dew
let pair: (U32, Bool) = (42, true)
let triple = (10u32, 32u32, true,)   // trailing comma allowed

// Destructure in an immutable `let`
let (answer, enabled) = pair
let (left, right, _) = triple
```

Rules to remember:
- `(T)` is grouping, **not** a 1-element tuple. `()` is `Unit`.
- Destructuring is allowed only in immutable `let` bindings (not `let mut`/`var`).
- Tuples support **2 to 4 scalar fields** (and tuples inside structs, enums, and `Array<(A, B)>`). For nested aggregates or more than 4 fields, use a `struct`.
- Products require a fixed inline layout and cannot directly contain a growable `Array<T>`.

---

## 3. Structs

Structs are nominal record types. Fields are immutable unless marked `mut`:

```dew
struct Point {
    mut x: I32
    y: I32
}

fn demo() -> I32 {
    // Named constructor — fields may appear in any order (separated by `;` or newlines)
    let p = Point::{ y: 20; x: 10 }

    // Contextual constructor — type inferred from annotation or signature
    let q: Point = { x: 5; y: 7 }

    p.x = p.x + q.x
    p.x + p.y + q.y   // 42
}
```

Important details:
- **Use newlines or semicolons (`;`) between named fields**, not commas (for struct declarations, constructors, named enum variants, and named patterns).
- **All fields are required** in a constructor (there are no defaults or spread syntax).
- Field initializer expressions evaluate strictly in **source order**, then populate the struct.
- Only fields declared `mut` can be assigned after construction.
- **By-value copy semantics:** Passing a struct to a function copies it, so mutating a `mut` field inside a callee does **not** mutate the caller's struct. Local aliases (`let b = a`) refer to the same local object within the same function.
- **Struct-owned growable arrays:** Non-native structs may own one or more growable `Array<T>` fields alongside scalar and nested struct fields (`struct Batch { items: Array<Item>; mut count: U32 }`). Mutate or borrow them directly (`b.items.push(item)`, `&b.items`); copying, passing by value, or returning the struct deep-copies its owned array slots so value semantics and LIFO scratch reclamation stay deterministic.

---

## 4. Algebraic Enums & the Built-In Prelude

Enums are nominal tagged unions with up to 256 variants. Variants can be unit, tuple-style, or named-field:

```dew
enum Shape {
    Empty
    Circle(U32)
    Rect { width: U32; height: U32 }
}

fn area_hint(s: Shape) -> U32 {
    match s {
        Empty => 0
        Circle(r) => r * r * 3
        Rect { width; height } => width * height
    }
}
```

Constructing variants:
- Qualified syntax: `Shape::Empty`, `Shape::Circle(5)`, `Shape::Rect::{ width: 6; height: 7 }`.
- Unqualified syntax (`Empty`, `Circle(5)`, `Rect::{ ... }`) works whenever context supplies the expected enum type (such as a function return type or annotated `let`).

### Built-in Prelude: `Option<T>` and `Result<T, E>`

Every non-freestanding Dew file automatically has `Option` and `Result` in scope:

```dew
// Provided automatically by the compiler prelude:
enum Option<t> { None; Some(t) }
enum Result<t, e> { Ok(t); Err(e) }
```

You can use them immediately without declaring or importing anything:

```dew
fn safe_div(a: U32, b: U32) -> Option<U32> {
    if b == 0 {
        None
    } else {
        Some(a / b)
    }
}
```

*(If you declare your own top-level `Option` or `Result`, your declaration shadows the prelude throughout the package.)*

For combinators and dot-call methods on `Option<T>` (`Option::unwrap_or`, `Option::ok_or`, `Option::and`, `Option::or`, `Option::xor`, `Option::from_bool`, `Option::keep_if`, `Option::flatten`, `Option::zip`, `Option::transpose`, plus native `fn_ptr` helpers like `Option::map` and `Option::filter`), see [`stdlib/option.dew`](05-stdlib-handbook.md#optiont-combinators-stdliboptiondew) (auto-resolved whenever you reference `Option::*` or `option_*`).

### Recursive Enums

Enums can reference themselves—directly or mutually through a struct—to represent linked lists, trees, and ASTs:

```dew
enum List<t> {
    End
    Cons(t, List<t>)
}

recursive fn list_sum(xs: List<I32>) -> I32 {
    match xs {
        End => 0
        Cons(head, tail) => head + list_sum(tail)
    }
}

test "recursive list sums correctly" {
    let xs = List::Cons(12, List::Cons(30, List::End))
    assert(list_sum(xs) == 42)
}
```

How Dew stores recursive enums safely without a GC:
- Inline fields sit at fixed offsets; recursive back-edges through an enum are stored as **immutable snapshots in the checked recursive arena** (up to 256 nodes per invocation).
- Because snapshots are immutable, recursive values can be freely passed across functions without dangling references.

---

## 5. Type Aliases & Generics

### Transparent type aliases

`type` creates a transparent alias (no distinct runtime type) and may be generic:

```dew
struct Box<t> { value: t }
type Pair<a, b> = (a, b)
type IntBox = Box<I32>
```

### Generic types and functions

Structs, enums, aliases, and free functions accept up to **6 type parameters**. Generic functions are monomorphized on demand (default 256 specializations per module; configurable `1..65536` via `--max-specializations=N` or `--profile=large`):

```dew
fn identity<t>(value: t) -> t {
    value
}

fn swap<a, b>(pair: (a, b)) -> (b, a) {
    let (left, right) = pair
    (right, left)
}

fn make_none<t>() -> Option<t> {
    Option::None
}

test "generics infer and accept explicit arguments" {
    let a = identity(42u32)               // inferred as U32
    let b = identity::<U64>(42)           // explicit turbofish
    let (right, left) = swap((1u32, true))
    let empty: Option<I32> = make_none()  // inferred from expected type
    assert(a == 42 && b == 42 && right && left == 1 && empty is None)
}
```

Inference flows from argument types, nested applied types, aliases, products, arrays, references, constructor payloads, and the expected return type. Nested closing angle brackets like `Box<Box<U64>>` work naturally without spaces.

### Capability decorators (`#impl`) & type-variable constraints

Dew provides lightweight, zero-vtable static polymorphism via `#impl(<class>)` decorators on **type-namespaced methods** (`fn Type::name`) and constrained generic parameters (`<T: ord>`, `<K: eq + hash>`).

Supported `#impl` classes:

| Decorator | Method signature (`T` or `&T` params) | Operators / static call | Built-in for |
| --- | --- | --- | --- |
| `#impl(eq)` | `fn T::name(a, b) -> Bool` | `==`, `!=`, `Eq::eq(a, b)` | Ints, floats, `Bool` (`String`/`StrView` in `stdlib/bytes.dew`) |
| `#impl(ord)` | `fn T::name(a, b) -> I32` (`<0`, `0`, `>0`) | `<`, `<=`, `>`, `>=`, `Ord::cmp(a, b)` | Ints, floats (`String`/`StrView` in `stdlib/bytes.dew`) |
| `#impl(hash)` | `fn T::name(v) -> U64` | `Hash::hash(v)` | Ints, `Bool` (`String`/`StrView` in `stdlib/bytes.dew`) |
| `#impl(default)` | `fn T::name() -> T` | `Default::default::<T>()` | Ints, floats, `Bool` (`String`/`StrView` in `stdlib/bytes.dew`) |
| `#impl(and)` | `fn T::name(a, b) -> T` | `&`, `And::and(a, b)` | Ints |
| `#impl(or)` | `fn T::name(a, b) -> T` | `\|`, `Or::or(a, b)` | Ints |
| `#impl(xor)` | `fn T::name(a, b) -> T` | `^`, `Xor::xor(a, b)` | Ints |
| `#impl(shl)` | `fn T::name(a, b: T \| U32) -> T` | `<<`, `Shl::shl(a, b)` | Ints |
| `#impl(shr)` | `fn T::name(a, b: T \| U32) -> T` | `>>`, `Shr::shr(a, b)` | Ints |
| `#impl(bitnot)` | `fn T::name(a) -> T` | unary `~`, `BitNot::bitnot(a)` | Ints |
| `#impl(logical_and)` | `fn T::name(a, b) -> Bool \| T` | `&&`, `LogicalAnd::logical_and(a, b)` | `Bool` |
| `#impl(logical_or)` | `fn T::name(a, b) -> Bool \| T` | `\|\|`, `LogicalOr::logical_or(a, b)` | `Bool` |
| `#impl(add)` | `fn T::name(a, b) -> T` | `+`, `Add::add(a, b)` | Ints, floats |
| `#impl(sub)` | `fn T::name(a, b) -> T` | `-`, `Sub::sub(a, b)` | Ints, floats |
| `#impl(mul)` | `fn T::name(a, b) -> T` | `*`, `Mul::mul(a, b)` | Ints, floats |
| `#impl(div)` | `fn T::name(a, b) -> T` | `/`, `Div::div(a, b)` | Ints, floats |
| `#impl(rem)` | `fn T::name(a, b) -> T` | `%`, `Rem::rem(a, b)` | Ints |
| `#impl(neg)` | `fn T::name(a) -> T` | unary `-`, `Neg::neg(a)` | Ints, floats |

```dew
struct Task {
    priority: I32
    id: I32
}

#impl(ord)
pub fn Task::cmp(a: &Task, b: &Task) -> I32 {
    if a.priority < b.priority { return -1 }
    if a.priority > b.priority { return 1 }
    if a.id < b.id { -1 } else if a.id > b.id { 1 } else { 0 }
}

#impl(eq)
pub fn Task::eq(a: &Task, b: &Task) -> Bool {
    a.priority == b.priority && a.id == b.id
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
}
```

- Every `#impl(...)` method must be a concrete, non-`extern`, non-`local` type method (`fn Type::name`) whose namespace matches the target type.
- Checked references `&T` inherit all capabilities of `T` except `default`, so `&a < &b`, `Ord::cmp(&a, &b)`, and `Array<&Task>.sort()` work directly.
- On native targets, small `#impl` methods (both by-value and `&T`) inline directly into callers and SROA folds local borrows away into register operations.

---

## 6. Exhaustive Pattern Matching (`match`)

`match` is an expression—every reachable arm must produce the same type, and the compiler verifies **exhaustiveness** and **reachability** (duplicate or unreachable arms are compile errors):

```dew
enum Packet {
    Empty
    Single(I32)
    Pair(I32, I32)
    Tagged { code: U32; value: I32 }
}

fn evaluate(pkt: Packet) -> I32 {
    match pkt {
        // Literal and nested matching
        Single(0) => 100

        // OR-patterns (comma-separated): all alternatives must bind identical names & types
        Single(n), Tagged { value: n; ... } if n < 0 => -n

        // Unguarded coverage required for any case a guard might reject
        Single(n) => n
        Pair(a, b) => a + b

        // Shorthand field binding (`value` means `value: value`) and `...` rest
        Tagged { code: 1; value } => value * 2
        Tagged { ... } => 0
        Empty => 0
    }
}
```

### Pattern toolkit

| Pattern Form | Example | Notes |
| --- | --- | --- |
| Wildcard | `_`, `_unused` | Matches anything without binding |
| Variable binding | `value` | Binds the value (unless name matches an enum variant) |
| Literal | `0`, `-1`, `true` | Integer and Boolean literals |
| Tuple / product | `(a, b)`, `(first, ...)` | Trailing `...` ignores remaining items |
| Struct | `Point { x; y }`, `Point { x; ... }` | Separate fields with newlines or `;`; list every field unless `...` is present |
| Enum unit | `None`, `Option::None` | Qualified or unqualified |
| Enum tuple | `Some(v)`, `Pair(a, _)` | May nest arbitrarily |
| Enum named | `Rect { width: w; ... }` | Supports shorthand and `...` |
| Alternatives (OR) | `A(x), B(x)` | Every alternative must bind the exact same names and types |
| Guard | `Some(x) if x > 10 => ...` | Must be `Bool`; cannot assign to outer locals; does not count toward exhaustiveness |

For `enum` and `Bool`, covering all variants with unguarded arms proves exhaustiveness. For integers, structs, and tuples, include a catchall (`_` or variable binding).

---

## 7. Pattern Tests with `is`

For quick single-pattern checks without a full `match`, use `value is Pattern`:

```dew
// Standalone boolean expression (bindings do not escape)
let has_value = opt is Some(_)

// Conditional binding with optional short-circuit guard
let doubled = if opt is Some(n) && n > 0 {
    n * 2
} else {
    0
}
```

In `if expr is Pattern && guard { ... }`:
- The `is` test belongs directly to the `if` condition (do not wrap it in parentheses if you want the bindings in scope).
- Bindings created by `Pattern` are available in both the `&&` guard and the `then` block.
- The compiler tracks variant facts across `if` and `&&`/`||`, folding redundant tag checks automatically!

---

## 8. What Dew Intentionally Leaves Out (and How to Write Idiomatic Dew)

Dew keeps its type system small, fast to compile, and transparent at the machine level. Several features from Rust or Go are **intentionally absent**:

| Absent Feature | Idiomatic Dew Alternative |
| --- | --- |
| **Traits / Interfaces / Vtables** | Use algebraic `enum`s with exhaustive `match`, or `#impl(eq\|ord\|hash\|default\|and\|or\|xor\|shl\|shr\|bitnot\|logical_and\|logical_or\|add\|sub\|mul\|div\|rem\|neg)` type methods with monomorphized `<T: ord>` generic constraints (zero vtables). |
| **Closures / Lambdas** | Write named free functions and pass explicit state (or a `&Array<T>` buffer) as arguments. |
| **Derives (`#[derive(...)]`)** | Write small explicit helper functions (e.g., `point_equal(a, b)`). |
| **Inherent `impl Type { ... }` blocks** | Declare **type-namespaced functions** directly with `fn Point::sum(p: Point) -> I32` and call them positionally (`Point::sum(p)`) or with dot-call syntax (`p.sum()`), with automatic `T` ↔ `&T` value/ref aliasing. |
| **Module paths / `import` trees** | Package files share one flat scope, file-private helpers use `local` (`local fn`, `local struct`, `local const`, etc.), and per-type namespaces (`fn Type::method(...)`, used across 60 stdlib modules like `Flags::new`, `HashMap::put`, `YamlDoc::parse`, `TomlDoc::parse`) keep method names scoped to their types without collisions. |

**Next:** [Memory, Ownership, Arrays & Checked References →](04-memory-arrays-and-references.md)
