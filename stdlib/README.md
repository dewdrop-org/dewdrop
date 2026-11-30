# Dew standard library: first shelf

These files are ordinary members of a joined Dew module. They declare no
imports or namespaces. Join the needed files with an application's sources
before passing the result to the bootstrap compiler; the fixture harness does
exactly that so it also exercises cross-file forward visibility.

- `numbers.dew`: checked whole-string decimal parsers and append-based decimal
  formatting for `U32`, `I32`, `U64`, and `I64`.
- `option.dew`: the `Option<T>` declaration used by checked parsers and search
  helpers, explicit so the same joined sources work with both compilers.
- `arrays.dew`: extend, repeat, copy, range-copy, reverse, and `U32` search
  helpers for growable arrays.
- `bytes.dew`: equality, ordering, prefix/suffix/search, ASCII case conversion,
  and copying immutable strings into growable byte arrays.
- `sort.dew`: stable ascending insertion sorts for every ordered integer array
  type currently supported by Dew's growable arrays.

Parsers return `Option<T>` and reject empty strings, signs without digits,
non-decimal bytes, and overflow. Formatting, mutation, and append helpers return
the resulting array length. They take `Ref<Array<T>>` when mutation must be
visible because ordinary array arguments are copied by value.

Run `just check-stdlib` to compile the joined fixture for Linux x86-64 and Wasm,
execute both, and require the same result.

Run `just check-stdlib-self-host` to repeat those executions with the Dew-written
compiler. It also compares its native object and Wasm module byte-for-byte with
the Goose bootstrap outputs and reports the result as a code-generation probe.

## Self-host compatibility notes

The Dew self-host does not yet synthesize the bootstrap's implicit `Option` and
`Result` declarations, and it rejects a concrete `Unit` result signature. This
shelf therefore carries its `Option` declaration and has mutating helpers return
their resulting length. The minimal rejected signatures are
`fn missing() -> Option<U32> { Option::None }` and `fn noop() -> Unit {}`.

The artifact probe currently reports a pre-existing analyzer/code-generation
difference even though all four shelf executables return 42. This smaller case
also returns 42 from both compilers on native and Wasm, but its artifacts differ:

```dew
fn safe_divide(value: U32, divisor: U32) -> U32 {
    if divisor != 0u32 { value / divisor } else { 0u32 }
}
pub fn main() -> I32 {
    if safe_divide(84u32, 2u32) == 42u32 { 42 } else { 0 }
}
```

Inspection of the emitted Wasm proves the attribution to the analyzers: the
Goose compiler specializes `safe_divide` to its known call result, while the Dew
compiler retains the general branch, division, and redundant division trap.
