# Dewdrop Language & Debugger for VS Code

Official VS Code / Cursor / VSCodium extension for the **[Dew](https://github.com/jtenner/dewdrop)** programming language and the self-hosted **Dewdrop** compiler.

Runs **100% out of the box** via bundled WebAssembly — no native compiler, Python, LLDB, or Wasmtime installation required for editing, formatting, type-checking, compiling to Wasm, or debugging Wasm programs.

## Features

- **Syntax highlighting & snippets** for `.dew` and `.dw` files (including Markdown fenced `dew` code blocks).
- **Language Server (LSP 3.17)** powered by Dew-compiled `dew-language.wasm`: semantic tokens, diagnostics, hover, go-to-definition, references, rename, completions, and formatting.
- **Formatting (`dew fmt`)** via the Dew-compiled Wasm formatter.
- **In-editor Wasm compilation** via the self-hosted `dewdrop.wasm` compiler.
- **Integrated DAP debugger** supporting:
  - `wasm` backend (bundled `dewbug.wasm` — zero external dependencies)
  - `dewbug` backend (native self-hosted `dewbug` binary)
  - `python` backend (LLDB/Wasmtime reference adapter)

## Install from GitHub Releases

Download `dewdrop-vscode.vsix` from the [GitHub Releases](https://github.com/jtenner/dewdrop/releases) page and install it:

```sh
code --install-extension dewdrop-vscode.vsix
```

## License

Licensed under the [Dewdrop Attribution License 1.0](LICENSE).
Built with dewdrop. Dewdrop by Joshua Tenner (https://github.com/jtenner/dewdrop).
