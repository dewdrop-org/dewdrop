# Dewdrop Language & Debugger for VS Code

Official VS Code / Cursor / VSCodium extension for the **[Dew](https://dewdrop.sh)** programming language and the self-hosted **Dewdrop** compiler.

Runs **100% out of the box** via bundled WebAssembly (`dew-language.wasm`, `dewdrop.wasm`, and `dewbug.wasm`)—no native compiler, Python, LLDB, or Wasmtime installation required for editing, formatting, whole-project compilation, or Wasm debugging.

[Website](https://dewdrop.sh) · [Docs](https://docs.dewdrop.sh) · [Playground](https://dewdrop.sh/playground) · [GitHub](https://github.com/jtenner/dewdrop)

## Features

- **Syntax highlighting & snippets** for `.dew` and `.dw` files, including fenced `dew` code blocks in Markdown.
- **LSP 3.17 language service (`dew-language.wasm` + `dewdrop.wasm`):**
  - Live diagnostics across multi-file projects (`dew.json` + `src/`, `sources.txt`, or sibling `.dew` files)
  - Hover, Go-to-Definition, Go-to-Type-Definition, Find References, Document Highlights
  - Completions (`.`, `:`, `#`), Signature Help, Document & Workspace Symbols, Semantic Tokens
  - Rename, Quick-Fix Code Actions, CodeLens, Inlay Hints, Folding & Selection Ranges
- **Formatting (`dew fmt`)** powered by the Dew-compiled Wasm formatter.
- **Whole-project Wasm compilation (`Dewdrop: Compile Project (Wasm)`):** compiles your entire Dew project (including unsaved editor buffers) using bundled `dewdrop.wasm`.
- **Integrated DAP debugger:**
  - `wasm` *(default)* — zero-dependency bundled `dewbug.wasm` + `dewdrop.wasm`
  - `dewbug` — native self-hosted `dewbug` binary (auto-discovered on `PATH` or `~/.dewdrop/dewbug`) with **Dew Tasks** view for `spawn`/`join` inspection

## Commands

- **Play button (▶) on `.dew` files** / `Dewdrop: Debug Project (Wasm)` — compile and launch the bundled Wasm debugger on the current Dew project
- `Dewdrop: Compile Project (Wasm)` — compile the current Dew project to WebAssembly and report diagnostics (also available in the Play button dropdown)
- `Dewdrop: Restart Language Service` — restart the Wasm LSP server

## License

Licensed under the [MIT License](LICENSE).
