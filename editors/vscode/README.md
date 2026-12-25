# Dewdrop Language & Debugger for VS Code

Official VS Code / Cursor / VSCodium extension for the **[Dew](https://dewdrop.sh)** programming language and the self-hosted **Dewdrop** compiler.

Runs **100% out of the box** for editing, formatting, and whole-project compilation via bundled WebAssembly (`dew-language.wasm` and `dewdrop.wasm`), and integrates with the native **`dewbug`** debugger for full in-editor breakpoints, stepping, and task inspection.

[Website](https://dewdrop.sh) · [Docs](https://docs.dewdrop.sh) · [Playground](https://dewdrop.sh/playground) · [GitHub](https://github.com/dewdrop-org/dewdrop)

## Features

- **Syntax highlighting & snippets** for `.dew` and `.dw` files, including fenced `dew` code blocks in Markdown.
- **LSP 3.17 language service (`dew-language.wasm` + `dewdrop.wasm`):**
  - Live diagnostics across multi-file projects (`dew.json` + `src/`, `sources.txt`, or sibling `.dew` files)
  - Hover, Go-to-Definition, Go-to-Type-Definition, Find References, Document Highlights
  - Completions (`.`, `:`, `#`), Signature Help, Document & Workspace Symbols, Semantic Tokens
  - Rename, Quick-Fix Code Actions, CodeLens, Inlay Hints, Folding & Selection Ranges
- **Formatting (`dew fmt`)** powered by the Dew-compiled Wasm formatter.
- **Whole-project Wasm compilation (`Dewdrop: Compile Project (Wasm)`):** compiles your entire Dew project (including unsaved editor buffers) using bundled `dewdrop.wasm`.
- **Native DAP debugging (`dewbug`):**
  - Clicking **Play (▶)** on any `.dew` file or pressing **`F5`** builds the current Dew project with full DWARF debug info (`dew build --opt=debug --debug-info=full --debug-runtime=inspect`) and launches native **`dewbug`** (auto-discovered on `PATH` or `~/.dewdrop/dewbug`) with in-editor line breakpoints, stepping, locals/registers, and the **Dew Tasks** view for `spawn`/`join` inspection.

## Commands

- **Play button (▶) on `.dew` files** / `Dewdrop: Debug Project` — build with debug info and launch native `dewbug` on the current Dew project
- `Dewdrop: Run Project` — run the current Dew project (`dew run`) in a VS Code task terminal (Play button dropdown)
- `Dewdrop: Run Project (Release)` — run the current Dew project with release optimizations (`dew run --opt=release`)
- `Dewdrop: Only Perform Proofs` / **Run Proof** CodeLens — verify formal contracts across the current project (`dew prove`) without emitting binaries
- `Dewdrop: Prove Strictly (--prove-strict)` — require 100% function proof coverage with zero `assume` statements (`dew prove --prove-strict`)
- `Dewdrop: Build` — build the current Dew project (`dew build`)
- `Dewdrop: Build with Proofs` — verify contracts and build (`dew build --prove`)
- `Dewdrop: Build and Optimize with Proofs` — verify contracts and build with release optimizations and proof-verified fact promotion (`dew build --opt=release --prove`)
- `Dewdrop: Build Project (Release)` — build a release native binary into `build/release/` (`dew build --opt=release`)
- `Dewdrop: Compile Project (Wasm)` — compile the current Dew project to WebAssembly via bundled `dewdrop.wasm` and report diagnostics
- `Dewdrop: Run Tests` / **Run Test** CodeLens — run project tests or an individual `test "..."` block (`dew test`)
- `Dewdrop: Run Benchmarks` / **Run Bench** CodeLens — run project benchmarks or an individual `bench "..."` block (`dew bench`)
- `Dewdrop: Restart Language Service` — restart the Wasm LSP server

## License

Licensed under the [MIT + NO CLAUDE License (MITNC-1.0)](https://github.com/dewdrop-org/dewdrop/blob/master/LICENSE) (bundled as `LICENSE.txt` in the published VSIX).
