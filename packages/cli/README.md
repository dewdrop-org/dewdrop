# `@dewdrop/cli`

Zero-dependency WebAssembly CLI and Node.js ESM API for **[Dewdrop](https://github.com/jtenner/dewdrop)** — the self-hosted, direct-to-SSA ahead-of-time compiler for the Dew programming language.

Runs the full self-hosted `dewdrop.wasm` compiler, `dew-language.wasm` formatter/analyzer, and `dewbug.wasm` debugger core directly in Node.js (>= 20) with no native toolchain required.

## Install

```sh
npm install -g @dewdrop/cli
# or run without installing:
npx @dewdrop/cli --help
```

## CLI Usage

```sh
# Compile Dew source to WebAssembly or native object files
dew compile -Dtarget=wasm32-wasi -o main.wasm main.dew
dew compile -Dtarget=x86_64 -Dos=linux -o main.o main.dew

# Direct compiler invocation (writes compiled artifact to stdout or -o)
dewdrop -Dtarget=wasm32-wasi main.dew > main.wasm
dewdrop -Dtarget=wasm32-wasi -o main.wasm main.dew

# Type-check and validate Dew source without writing output
dew check main.dew

# Format Dew source files (or stdin)
dew fmt main.dew
dew fmt --check src/main.dew
dew fmt --stdout main.dew

# Disassemble the self-hosted SSA IR tape
dew dump ir main.dew
```

## Programmatic ESM / TypeScript API

```js
import { compile, formatSource, loadLanguageEngine, loadDebuggerEngine } from '@dewdrop/cli';

// Compile in-memory Dew source directly to WebAssembly or native object code
const result = await compile({
  args: ['-Dtarget=wasm32-wasi', 'main.dew'],
  files: {
    'main.dew': 'pub fn main() -> U32 { 42 }\n',
  },
});
console.log(result.exitCode, result.artifact.length, result.diagnostics);

// Format Dew source with the Dew-compiled Wasm formatter
const formatted = await formatSource('pub fn main()->U32{42}\n');
console.log(formatted.text);
```

## Native Toolchains

For full native executable linking, `dew test`, `dew bench`, `dewpkg`, and native `dewbug` debugging, install the native Dewdrop release archive:

- **Linux / macOS:**
  ```sh
  curl -fsSL https://raw.githubusercontent.com/jtenner/dewdrop/master/scripts/install.sh | sh
  ```
- **Windows (PowerShell):**
  ```powershell
  irm https://raw.githubusercontent.com/jtenner/dewdrop/master/scripts/install.ps1 | iex
  ```

## License

Licensed under the [Dewdrop Attribution License 1.0](LICENSE).
Built with dewdrop. Dewdrop by Joshua Tenner (https://github.com/jtenner/dewdrop).
