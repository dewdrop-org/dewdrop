# Dew standard library: first shelf

These files are ordinary members of a joined Dew module. They declare no
imports or namespaces. Join the needed files with an application's sources
before passing the result to the bootstrap compiler; the fixture harness does
exactly that so it also exercises cross-file forward visibility.

- `numbers.dew`: checked whole-string decimal parsers and append-based decimal
  formatting for `U32`, `I32`, `U64`, and `I64`.
- `arrays.dew`: extend, repeat, copy, range-copy, reverse, and `U32` search
  helpers for growable arrays.
- `bytes.dew`: equality, ordering, prefix/suffix/search, ASCII case conversion,
  and copying immutable strings into growable byte arrays.
- `sort.dew`: stable ascending insertion sorts for every ordered integer array
  type currently supported by Dew's growable arrays.

Parsers return `Option<T>` and reject empty strings, signs without digits,
non-decimal bytes, and overflow. Formatting and append helpers take
`Ref<Array<U8>>` because ordinary array arguments are copied by value.

Run `make check-stdlib` to compile the joined fixture for Linux x86-64 and Wasm,
execute both, and require the same result.
