# Memory, Ownership, Arrays & Checked References

Dew takes an unusual and refreshing approach to memory safety: **there is no garbage collector, no general-purpose heap allocator, no destructors, and no raw pointers in checked Dew.**

Instead, every execution runs inside an isolated, bounded runtime context divided into separate regions accessed through **checked generational handles**. Violations—like out-of-bounds indexing, dangling references, or exhausting a bounded region—deterministically **trap** (exit code `70` natively; context poison on embedded Wasm).

Understanding this model takes five minutes and unlocks idiomatic, high-performance Dew.

---

## 1. The Memory Architecture at a Glance

```mermaid
flowchart TD
    ctx["Execution Context (360.5 KiB per command / task)"]
    ctx --> stack["Machine Call Stack<br/>(scalars, SIMD, local frames)"]
    ctx --> scratch["Activation Scratch (default 256 slots)<br/>LIFO frame reclaim on function return"]
    ctx --> arena["Recursive Arena (256 nodes)<br/>Immutable boxed recursive enum snapshots"]
    ctx --> literals["Immutable Literal Data<br/>Strings and fixed byte arrays"]
    ctx --> roots["Exact Roots (up to 8 tapes)<br/>Append-only compiler/root records"]
    ctx --> guards["Depth Guards<br/>Recursion limit (default 256) + 32 callback permits"]

    scratch --> inline["Inline buffer (256 or 8 words;<br/>packed Array&lt;U8&gt;: 960 B or 64 B + 64 B slack)"]
    scratch --> overflow["Overflow OS mapping / Wasm pages<br/>(64 KiB doubling for large arrays)"]
```

Why separate regions?
- **No silent cross-contamination:** Exhausting one resource (say, recursion depth) never corrupts another (like scratch memory or the machine stack).
- **Bulk O(1) reclamation:** When any function returns normally, the runtime resets the scratch top to the mark saved at function entry, reclaiming *all* temporary structs and arrays created inside that function in one step—no per-object `free()` calls and no GC pauses.
- **Deterministic multi-memory Wasm:** On WebAssembly, the compiler maps these regions to distinct Wasm linear memories (`$scratch`, optional `$arena`, literal data, and runtime memory 0).
- **Verified check elision (`--prove`):** When compiled with `--prove`, kernel-verified `requires`/`returns`/`invariant` facts flow into the optimizer (`proof_opt_bridge.dew`) to statically elide redundant bounds, guard, and division-by-zero checks without weakening checked-runtime safety.

---

## 2. Growable Arrays (`Array<T>`)

`Array<T>` is a dynamically sized, checked sequence backed by one scratch slot.

### Supported element types

Growable arrays support:
- All scalar integers, target integers, booleans, and IEEE-754 floats: `Bool`, `U8`, `I8`, `U16`, `I16`, `I32`, `U32`, `I64`, `U64`, `USize`, `ISize`, `F32`, `F64` (and thin newtypes over them) — including first-class `Array<F64>` and `Array<F32>` with full stdlib array/sort/search helpers (`stdlib/arrays.dew`, `stdlib/fast_sort.dew`) and mid-end SIMD loop auto-vectorization
- `String` and `StrView` (checked indexing, `.push`, `.len`/`.length`, `for`, `&arr` borrows; `Array<StrView>` gives O(1) random indexing over byte slices in 1 scratch slot)
- Checked scalar/`String` element references (`&T`)
- Fixed-layout inline aggregates (1..256 scalar words): `Array<Struct>`, `Array<Enum>`, and `Array<(A, B, ...)>` stored contiguously inline in the backing buffer

*(Nested `Array<Array<T>>`, `Array<&Array<T>>`, SIMD vectors, fixed `[T; N]` arrays, `#repr(C)`/`#repr(packed)` native structs, 0-word/>256-word aggregates, and structs that own `Array<T>` fields are not supported directly as `Array<T>` elements.)*

### Struct-owned growable arrays

Non-native structs can own one or more `Array<T>` fields alongside scalar and nested struct fields:

```dew
struct Edge { from: U32; to: U32; weight: F64 }
struct Graph {
    nodes: Array<U32>
    edges: Array<Edge>
    mut count: U32
}
```

Mutate owned array fields directly (`g.nodes.push(1u32)`, `g.edges[0u32] = ...`) or borrow them (`&g.nodes`). Copying, passing by value, or returning a struct with owned arrays deep-copies its array slots so value semantics and LIFO scratch reclamation remain alias-free and deterministic.

### Creating and mutating arrays

```dew
fn array_basics() -> U32 {
    // Type inferred from first element
    let nums = [10u32, 20, 30]

    // Empty array requires an explicit type annotation
    let empty: Array<U32> = []

    // Mutate existing elements (bounds-checked)
    nums[0] = 15

    // Append with .push() — returns the NEW length
    let new_len = nums.push(40)       // 4

    // Append by writing at index == length
    nums[nums.length] = 50            // length is now 5

    // Iterate directly with `for`
    var sum = 0u32
    for n in nums {
        sum = sum + n
    }

    // `.length`, `.len`, and `array_length(...)` are equivalent
    assert(empty.len == 0 && sum == 155)
    assert(nums.length == 5 && nums.len == 5 && array_length(nums) == 5 && new_len == 4)
    nums[4]
}
```

### How array growth & packed `Array<U8>` work

Each scratch slot begins with an inline buffer:
- **Word/aggregate arrays:** 256 words (1024 B) inline for slots 0–63; 8 words inline for slots 64–255.
- **Packed byte arrays (`Array<U8>`):** Compact 1-byte-per-element storage (`SLOT_BYTES`) with a **64-byte aligned base** and **64 bytes of zeroed slack** past `len` (960 bytes inline for slots 0–63; 64 bytes inline for slots 64–255) so freestanding SWAR/SIMD byte and UTF-8 kernels can safely read full aligned vectors past the end.

When an array grows past its inline buffer, the runtime transparently promotes it to an overflow extent that doubles in 64 KiB steps (OS mappings on native, power-of-two free-list pages on Wasm). There is no individual `free` or `shrink` operation; the backing mapping is released or cached when the owning function returns.

---

## 3. Copy-by-Value vs. Borrowing (`&Array<T>`)

This is the single most important rule for working with arrays and structs in Dew:

> **Passing an `Array<T>` by value copies it.**  
> **Passing `&array` to an `&Array<T>` parameter borrows the caller's storage with zero copy.**

`&T` is Dew's checked reference type syntax in every type position—parameters, return types, `let`/`var` annotations, generic arguments, struct/enum fields, and `type` aliases.

Watch the difference in action:

```dew
fn append_to_copy(items: Array<U32>, value: U32) -> U32 {
    items.push(value)     // mutates the callee's private copy only
}

fn append_in_place(items: &Array<U32>, value: U32) -> U32 {
    items.push(value)     // mutates the caller's array directly
}

test "by-value copies while Ref borrows" {
    let data: Array<U32> = [1, 2]

    // Caller's `data` is untouched by a by-value call
    let copy_len = append_to_copy(data, 99)
    assert(copy_len == 3 && data.len == 2)

    // Caller's `data` IS updated through a borrow
    let shared_len = append_in_place(&data, 3)
    assert(shared_len == 3 && data.len == 3 && data[2] == 3)
}
```

Notice how convenient borrowed array views are:
- Indexing (`view[i]`, `view[i] = v`), `.len`/`.length`, `.push(v)`, `for x in view`, and taking an element reference (`&view[i]`) all work identically on `&Array<T>` and `Array<T>`.
- **Value/ref method aliasing:** Calling a method or function taking `&Array<T>` with dot syntax on an owned `Array<T>` (e.g., `data.append_in_place(3)`) automatically borrows `&data` with zero copy! Conversely, dot-calling a by-value `Array<T>` function on a `&Array<T>` preserves by-value copy semantics.
- Returning a newly created `Array<T>` from a function is completely safe: the caller pre-allocates a destination slot *below* the callee's scratch mark so the returned array survives the callee's frame cleanup!
- Even for read-only helpers, prefer `&Array<T>` when the array might be large so you avoid unnecessary copying.

---

## 4. Element References (`&T`) & Generational Safety

You can also borrow a single scalar element inside an array using `&array[index]` (or `array_ref(array, index)`), then read or update it with `ref_get` and `ref_set`:

```dew
fn bump(counter: &U32, delta: U32) -> U32 {
    let next = ref_get(counter) + delta
    ref_set(counter, next)
    next
}

test "element references survive array growth" {
    let items: Array<U32> = [10]
    let first: &U32 = &items[0]

    // Grow the array far past its inline buffer, forcing backing reallocation!
    var i = 0u32
    while i < 1000 {
        items.push(i)
        i = i + 1
    }

    // `first` is STILL valid and points to items[0]!
    assert(bump(first, 32) == 42)
    assert(items[0] == 42)
}
```

### How can `&items[0]` survive reallocation without dangling?

A checked reference `&T` is **not a raw memory address**. Internally, it is a 64-bit checked handle encoding:
- **High 32 bits:** a 24-bit **generation serial** + 8-bit **scratch slot index** (widening automatically to a 20-bit generation + 12-bit slot index when `--max-scratch-slots=N` exceeds 256).
- **Low 32 bits:** the logical element index (or `0xFFFFFFFF` for a whole-array `&Array<T>`).

Because the handle refers to the *slot and logical index* rather than a raw pointer:
1. **Growth preserves validity:** Reallocating the backing buffer updates the slot's internal storage pointer while keeping its generation and slot index unchanged.
2. **Identity equality:** Two references of the same type compare by identity with `==` and `!=` (`&a[0] == &a[0]` is `true`; `&a[0] == &a[1]` is `false`).
3. **Stale references always trap:** When the owning function returns, the runtime clears the slot's live identity and advances its generation counter before reusing the slot. If a function mistakenly returns a reference to its own local array, using that reference immediately traps (exit `70`) rather than silently reading freed memory.
4. **Rebinding keeps old storage alive until return:**
   ```dew
   var items: Array<U32> = [7]
   let old_first = &items[0]
   items = [9]                     // rebinds variable to a new array slot
   assert(items[0] == 9)
   assert(ref_get(old_first) == 7) // old slot stays alive until this function returns!
   ```
5. **Storable in Dew, blocked at FFI:** You can store `&T` inside structs, enums, and `Array<&T>`, and return references into *caller-owned* storage. Foreign (`extern`) and exported ABI signatures reject references so handles never leak outside the checked runtime.

### Idiom: Mutable Scalar State Across Calls

Dew does not let you take `&local_scalar` of a stack variable—references always point into an array slot. When a helper needs mutable scalar state across calls, store it in a 1-element array and borrow element `0` (or wrap the 1-element array in an opaque thin newtype, as `SplitMix64` in `stdlib/random.dew` does):

```dew
fn bump(counter: &U64) -> U64 {
    let next = ref_get(counter) + 1u64
    ref_set(counter, next)
    next
}

let state: Array<U64> = [0u64]
let first = bump(&state[0])
let second = bump(&state[0])
```

---

## 5. Immutable Byte Sequences: `String` and `[U8; N]`

Unlike `Array<U8>`, `String` and fixed byte arrays `[U8; N]` live in **immutable target data**:

```dew
let greeting: String = "hello"
let magic: [U8; 4] = b"DEW\x01"
let pair: [U8; 2] = [0, 255]     // contextual fixed byte array

assert(greeting.len == 5 && greeting[0] == 104u8)
assert(magic.len == 4 && magic[3] == 1u8)
```

Key properties:
- **Zero allocation:** String literals live in read-only data (or a dedicated Wasm data memory) and carry no runtime scratch slot.
- **Byte-oriented:** `.len` and `.length` both return the byte count (`U32`) uniformly across `String`, `[U8; N]`, `[T; N]`, `Array<T>`, `&Array<T>`, and `StrView`, and `s[i]` returns `U8`. Dew does not perform Unicode normalization or scalar-value indexing.
- **Unified read-only views (`StrView`):** Prefer `StrView` for read-only functions that accept either `String` literals or mutable `Array<U8>`/`&Array<U8>` buffers without copying. `String`, `[U8; N]`, `Array<U8>`, and `&Array<U8>` implicitly coerce to `StrView`, and all support `.slice(start, end) -> StrView` and `for b in v`. Returning or storing a `StrView` that borrows a local `Array<U8>` into a caller-visible location is rejected at compile time.
- **Nullable:** `null` represents an absent `String` (or `[U8; N]` when expected). Calling `.len` or indexing `null` traps.
- **No content `==`:** `s == null` and `s != null` are built in; for content equality or ordering, use `bytes_equal` and `bytes_compare` from [`stdlib/bytes.dew`](05-stdlib-handbook.md#5-bytes-strings-builders--binary-buffers-bytesdew-buffersdew-binbufdew).
- **Building & scanning dynamic strings:** Use packed `Array<U8>`, `ByteBuffer`, or `StringBuilder` from `stdlib/buffers.dew`, SWAR/SIMD-accelerated byte and UTF-8 kernels in `stdlib/bytes.dew` + `stdlib/utf8.dew`, and `StringList` in `stdlib/strlist.dew`.

---

## 6. Staying Well Within Bounds: Practical Memory Tips

Because scratch slots (default 256 per context; configurable `1..4096` via `--max-scratch-slots=N` or `--profile=compact|large`), recursion depth (default 256; configurable `1..65536` via `--max-recursion-depth=N` or `--profile=compact|large`), and recursive arena nodes (256 per context) are deliberately bounded:

1. **Reuse buffers in loops:** Allocate `let buf: Array<U8> = []` *outside* a loop or inside a helper function that returns cleanly, rather than allocating a brand-new `Array<T>` on every iteration of a loop inside the same function (each new array in the same frame consumes another scratch slot until the function returns!).
   ```dew
   // Prefer putting per-iteration temporaries in a helper function:
   // returning from `process_one` immediately reclaims its scratch slots!
   fn process_one(x: U32) -> U32 {
       let temp: Array<U32> = [x, x + 1]
       temp[0] + temp[1]
   }
   ```
2. **Pass `&arr` to avoid copies:** Passing an `Array<T>` by value allocates a temporary copy slot for the duration of the call; passing `&Array<T>` uses zero extra slots.
3. **Prefer flat arrays for large graphs/trees:** The 256-node recursive arena is ideal for small ASTs, config trees, and recursive enums. For thousands of nodes, store nodes as integer indices in `Array<U32>` or `Array<U64>` (which grow into OS-backed extents).

**Next:** [Standard Library Handbook →](05-stdlib-handbook.md)
