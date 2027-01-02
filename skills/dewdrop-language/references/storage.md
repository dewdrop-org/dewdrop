# Storage, text and tasks

## Choose by ownership

| Need | Write | Behavior |
| --- | --- | --- |
| Grow locally | `let xs: Array<U32> = []` | Empty literals need a type. Nonempty ones infer from context or the first element. |
| Modify caller storage | `fn fill(xs: &Array<U32>) -> Unit` and `fill(&xs)` | Index, append and read length directly through the borrow. |
| Private working copy | `fn f(xs: Array<U32>) -> Unit` | Dynamic arguments copy on entry after argument evaluation. A direct local alias `let ys = xs` can share the original. |
| Element handle | `let r = &xs[i]` | For scalar and String elements use `ref_get(r)` and `ref_set(r, value)`. A scalar local does not become borrowable just by adding `&`. |
| Update a struct | `&p`, `&p.inner`, `&rows[i]` | Read fields through the borrow and assign fields declared `mut`. For an owned array field use `p.items.push(v)` or pass `&p.items`. |
| Fixed lookup table | `const LUT: [U32; 2] = [1u32, 2u32]` | Fixed length and read-only. The same list in a local binding can be inferred as growable even with a fixed annotation. Use `Array<T>` for ordinary mutable work. |
| Read bytes without copying | `fn parse(s: StrView) -> U32` | Accepts strings, fixed bytes, byte buffers and their borrows. Lifetime depends on the backing storage. |

```dew
fn change_copy(xs: Array<U32>) -> Unit { xs[0] = 99 }

test "copy, alias, growth and pop" {
    let xs = [1u32]
    let alias = xs
    alias[0] = 7
    change_copy(xs)
    let first = &xs[0]
    assert(xs.push(8) == 2)
    xs[xs.len] = 9
    assert(ref_get(first) == 7)
    assert(Array::pop(&xs) is Some(9))
}
```

- Indices and lengths are `U32`. `.len` and `.length` are properties.
  Read below length. A store **at** length appends. A gap traps.
  Built-in `.push(v)` returns the new length. Use `let _ = xs.push(v)`
  or a statement terminator to discard it in a Unit function.
  `.reserve(n)` changes capacity, not length. Shrink with `.truncate(n)`
  or `.clear()`. A user-defined `Array::push` can replace built-in dispatch.
- Use growable arrays of scalars, String, StrView, supported element handles,
  thin scalar wrappers or fixed inline checked structs, enums and tuples.
  Avoid growable arrays of growable arrays, array borrows, array-owning
  structs, SIMD, native layouts or fixed arrays. For ragged data use one
  flat buffer plus offset/length pairs. `Array<U8>` packs one byte per element.
- Checked handles compare by identity. Growth preserves element handles.
  Shrinking, clearing or owner return can invalidate them. A copied handle
  does not extend lifetime. Return handles into caller-owned storage only.
  A borrow of a thin wrapper over a checked struct or array can be opened
  with a variant pattern. For native layouts use the explicit systems API.

## Text and formatting

```dew
struct Item { id: U32 }

#impl(fmt)
fn Item::show(self: &Item, f: &Fmt) -> Unit {
    f.write_str("item-")
    f.write(self.id)
}

test "display to a byte buffer" {
    let item = Item::{ id: 42 }
    let out = f"{item}"
    assert(StrView::eq(&out, "item-42"))
    assert(StrView::eq(out.slice(5, 7), b"42"))
}
```

- `String` is immutable and nullable. Test against `null` before indexing.
  `StrView::eq(a, b)` compares content. `String == String` is rejected.
  A null String converts to an empty view. `.len` measures bytes.
  Indexing and `for b in view` yield `U8`. `.slice(start, end)` takes an
  exclusive **end index** and checks `start <= end <= len`.
- A view snapshots the address and length. Recreate it after any mutation,
  growth or clear. A view into a local buffer must not escape via return,
  a container or a caller-owned destination. Return the owned buffer, or
  accept a caller buffer and borrow from it. A view coerces directly at
  typed boundaries. Explicitly construct any nominal wrapper around it.
- `f"{x}"` displays a value, `f"{x:?}"` gives compact debug output and
  `f"{x:!}"` pretty debug output. Escape literal braces with `{{` and `}}`
  or `\{` and `\}`. Structural debug formatting works for ordinary
  aggregates. Foreign opaque values need their own formatter.
  `f.is_debug()` and `f.is_pretty()` select custom modes. Use
  `Fmt::into(&out)` to reuse a buffer. Template strings allocate and are
  unavailable in freestanding code.

## Resource boundaries

- Ordinary checked code uses bounded activation storage with LIFO reclaim,
  no tracing GC or exception unwinding. There are 256 scratch slots by
  default and a separate immutable recursive arena of 256 nodes.
  Reuse buffers where possible. Inspect `--warn-loop-alloc` on long loops.
  A loop can reclaim nonescaping temporaries automatically.
- `scratch { ... }` reclaims its temporaries on exit. Let only a scalar
  result escape. Never store new references, views, arrays or aggregates
  into outer storage, or jump out with `break` / `continue`.
- For explicit ownership, `Box::new(v)` owns a heap value. `.set(v)`
  replaces it and `.into_inner()` consumes the box. `Rc::new(v)` and
  `Arc::new(v)` use single-threaded and atomic reference counts respectively.
  Clone a shared owner with `.clone()` and inspect `.strong_count()`.
  `.get()` requires a payload that can be read without duplicating ownership.
  These facilities need runtime support.
- `#impl(clone)` on `fn T::clone(self: &T) -> T` supplies explicit duplication.
  `#impl(drop)` on `fn T::drop(self: T) -> Unit` supplies cleanup. Treat
  drop-owning values as consumed on move or explicit drop. Remaining live
  owners drop in reverse order at scope exit. The hook runs before structural
  field cleanup. Check the target compiler for ownership support across FFI.

## Scoped tasks

```dew
fn square(x: U32) -> U32 { x * x }

test "join consumes the task" {
    let job = spawn square(3)
    let other = square(4)
    assert(join job + other == 25)
}
```

A worker is a directly named checked Dew function `(U32) -> U32` using Dew
calls and checked operations. Input is evaluated once and copied. No captures
or shared array handles. A task binding can only be consumed by `join name`
when outstanding on every incoming path. Exiting its block waits for any
remaining tasks and discards their results. A trap terminates the program.
Execution can be parallel or inline. Never depend on scheduling order.
