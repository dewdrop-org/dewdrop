---
name: dewdrop-language
description: Write, explain, review, port, test, prove, benchmark and debug Dew (.dew) programs with Dewdrop. Use for Dew syntax, ownership, standard-library calls, dew.json, compiler diagnostics, native or Wasm builds, and Dew FFI. Other languages compiled by Dewdrop have their own syntax.
---

# Dewdrop language

Use the self-hosted Dew compiler for the project's version. In a checkout,
consult `docs/dew-syntax.md` and the relevant fixture. Some examples still
describe the retired Goose bootstrap. When sources disagree, check a small
file with the target compiler and report any discrepancy. Never infer Dew
syntax from Rust, Goose or other Dewdrop frontends.

## Start with a working file

Save as `main.dew`. Run `dew check main.dew`, then `dew test main.dew`.
A normal check skips the test body. `dew run main.dew` should exit zero.

```dew
fn add_first(xs: &Array<U32>, delta: U8) -> Unit {
    guard xs.len == 0 return
    xs[0] = xs[0] + u32_from_u8(delta)
}

pub fn main() -> U32 {
    let xs: Array<U32> = [40]
    add_first(&xs, 2)
    assert(xs[0] == 42)
    0
}

test "empty input is a no-op" {
    let xs: Array<U32> = []
    add_first(&xs, 2)
    assert(xs.len == 0)
}
```

## Common mistakes and fixes

| Symptom | Check first |
| --- | --- |
| Mismatched operands or unknown cast | Unsuffixed integers default to I32 without context. Match widths even for shifts, e.g. `1u64 << u64_from_u32(n)` for U32 `n`. Replace `as` and guessed constructors with named conversions. Use `i32_from_u32_bits` for a same-width bit transfer. |
| Missing `.pop()` or another library method | Check the signature and `dew resolve-stdlib`. Try `Array::pop(&xs)` (returns `Option<T>`) or include `"stdlib": ["arrays"]` in `dew.json`. Self-host and freestanding builds can deliberately omit the library. |
| Parser stops at a comma or the next arm | Write `struct P { x: U32; y: U32 }`, construct with `P::{ x: 1; y: 2 }`, match with `P { x; y }`. Use newlines or semicolons between named fields and arms. Keep commas between arguments and between alternatives in one arm. |
| Expected a value, found Unit | Remove the semicolon after the result, check both branches and put continuation operators at the end of the preceding line. Conversely, discard the length returned by `.push()` when returning Unit. |
| Non-ABI type at extern/export | Keep `&Array<T>`, checked references and views in Dew helpers. Expose a wrapper with an ABI-compatible signature. |
| Guard rejected or firing backwards | Put `guard` before ordinary statements. It returns or panics when the pure condition is **true**. Use `if` after local setup. |

## Other important facts

- Files in a package share one scope. Use `local` for file privacy.
  `opaque` controls construction across modules. It applies to structs and
  enums. Use `fn Type::name(...)` for methods and `#impl(eq)` for a capability.
  Transparent aliases lose their own namespace on dot lookup.
- A local array alias can share storage, while an ordinary by-value array
  parameter receives a copy. Use `&Array<T>` for caller-visible writes.
  `&T` replaces the old `Ref<T>` spelling. Do not borrow arbitrary scalar locals.
- A store at `xs.len` appends. A checked element handle follows growth.
  A `StrView` snapshots its backing bytes' address and length. Recreate it
  after mutation. `f"{value}"` produces a byte array.
- Use `--target=...` for the target, `-Ffast` for `#feature(fast)` and
  `-DLIMIT=8u32` for a global constant. A successful native program can
  return a nonzero process status. Checked traps report status 70.

## Read as needed

- [Language](references/language.md) covers tokens, types, conversions,
  operators, declarations, methods, capabilities, generics, patterns and flow.
- [Storage](references/storage.md) covers arrays, references, byte views,
  formatting, scratch lifetimes, clone/drop, smart pointers and tasks.
- [Toolchain](references/toolchain.md) covers projects, flags, limits,
  testing, proofs, debugging, FFI, layout, unsafe code, freestanding and SIMD.
