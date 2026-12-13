<img src="assets/icon.svg" width="72" height="72" alt="Dewdrop logo">

# Dewdrop

Dewdrop is a fast, self-hosted systems programming language compiling to static native binaries (`x86_64`, `aarch64`, `riscv64`) and WebAssembly (`wasm32-wasi`, `wasm32-js`) with deterministic region memory and zero garbage collection.

[Website](https://dewdrop.sh) · [Docs](https://docs.dewdrop.sh) · [Playground](https://dewdrop.sh/playground) · [Discord](https://discord.gg/8UC9CGxBQg) · [Ko-fi](https://ko-fi.com/jtenner)

## Quickstart

Install Dewdrop:

```sh
# macOS & Linux
curl -fsSL https://dewdrop.sh/install.sh | sh

# Windows (PowerShell)
irm https://dewdrop.sh/install.ps1 | iex

# Node.js >= 20 WebAssembly CLI
npm install -g @dewlang/cli

# mise
mise use -g github:jtenner/dewdrop
```

Write `hello.dew`:

```dew
fn answer(a: U32, b: U32) -> U32 {
    a + b
}

pub fn main() -> U32 {
    answer(20, 22)
}
```

Build, run, or compile to WebAssembly:

```sh
dew build -o hello hello.dew && ./hello   # exits with 42
dew run hello.dew                         # build + run in one step
dew compile -Dtarget=wasm32-wasi -o hello.wasm hello.dew
dew test hello.dew
```

To build from source, run `just self-host`. See [GETTING_STARTED.md](GETTING_STARTED.md), [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md), and [docs/README.md](docs/README.md) for more.

## Debugging

Dewdrop ships **`dewbug`** (`dewbug/`), a 100% self-hosted Dew-native DAP debugger (`just dewbug`). The legacy Python LLDB/Wasmtime debugger under **`debugger/`** is **frozen and deprecated** — kept solely as a differential reference oracle during cutover with no new features accepted — and will be removed once the [cutover checklist](docs/dewbug.md#8-legacy-python-debugger-cutover-checklist) is complete.

## License

Dewdrop is licensed under the [MIT License](LICENSE).

If you fork or redistribute the Dewdrop compiler or toolchain, we appreciate (not required) a visible credit linking back to this repository:

```markdown
Built on [Dewdrop](https://github.com/jtenner/dewdrop) by Joshua Tenner.
```

See [encoder provenance and notices](docs/encoders.md#source-data-and-regeneration) for separately licensed third-party materials.
