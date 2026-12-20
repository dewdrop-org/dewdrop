# Dewdrop Website (`dewdrop.sh`)

Static Astro and Tailwind CSS website for the **Dewdrop** programming language (`https://dewdrop.sh` and `https://docs.dewdrop.sh`):

- **Homepage** (`/`) — Hero with modern Dew sample, install switcher, measured benchmark metrics, interactive Direct-to-SSA 4-ISA compiler pipeline, interactive hardware benchmark visualizer, self-hosted 8-tool showcase, and community links.
- **Documentation** (`/docs`, `/docs/[slug]`, and `/docs/stdlib/[module]`, deployed standalone to `docs.dewdrop.sh`) — Language guide (`&T`, `StrView`, `b'x'`, `local`, `Array<F64>`/`Array<F32>`, `guard`, opaque newtypes, SIMD, `--prove` formal verification), C99 frontend (`dew cc`), CLI & `dewbug` reference, Wasm freestanding ABI tutorial, 74-module standard library reference (overview + 74 per-module API pages including 11 pure-Dew C99 `libc_*` modules), `@dewlang/cli` docs, and instant `Cmd/Ctrl+K` client-side docs search.
- **Playground** (`/playground`) — Client-side Dew compilation, formatting (`Shift+Alt+F`), execution in a killable Web Worker, clickable diagnostics, live SSA Tape IR (`--dump-ir`), and WAT / x86-64 / AArch64 / RISC-V 64 disassembly powered by `dewdrop.wasm`, `dew-language.wasm`, and `dewdis.wasm`.
- **Downloads** (`/downloads`) — Hosted installers (`/install.sh`, `/install.ps1`), `@dewlang/cli`, platform-filtered release archives, and copyable SHA-256 verification commands.
- **Changelog** (`/changelog`) — Chronological release and compiler-wave timeline.

## Development & Build

```sh
cd website
npm ci
npm run dev      # syncs install scripts + Wasm bundle, starts Astro dev server
npm run check    # runs Astro & TypeScript diagnostics
npm run build    # outputs main site into website/dist/ and docs site into website/dist-docs/
npm run preview  # serves the built static site locally
```

## Asset Sync (`scripts/sync-assets.mjs`)

`predev` and `prebuild` run `scripts/sync-assets.mjs` to copy `../scripts/install.{sh,ps1}` into `public/` and copy available Wasm playground artifacts (`dewdrop.wasm`, `dew-language.{mjs,wasm}`, and optional `dewdis.{mjs,wasm}`) independently into `public/wasm/` from `../build/language-service/`, `node_modules/@dewlang/cli/dist/`, or `../packages/cli/dist/`.
