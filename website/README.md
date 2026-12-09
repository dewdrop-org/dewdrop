# Dewdrop Website (`dewdrop.sh`)

Static Astro + Tailwind CSS website for the **Dewdrop** programming language (`https://dewdrop.sh`), including:

- **Homepage** (`/`) — Split hero, quick install switcher (`dewdrop.sh/install.sh`, `npm install -g @dewlang/cli`, `mise`, `dewdrop.sh/install.ps1`), real Dew code sample, measured compiler & RV64 benchmarks, and dual-mode light/dark theme.
- **Documentation & API Reference** (`/docs` and `/docs/[slug]`) — 3-column guide with live sidebar filtering, verified Dew examples, API tables, and chapter navigation.
- **Interactive Playground** (`/playground`) — Real client-side Dew compilation, SSA IR disassembly, formatting, and live WebAssembly execution powered by `dewdrop.wasm` and `dew-language.wasm`.
- **Install & Release Downloads** (`/downloads`) — Hosted installers (`/install.sh`, `/install.ps1`), `@dewlang/cli` npm package, and prebuilt release archives for Linux, macOS, Windows, WASI, Wasm-JS, and VS Code.
- **Release Changelog** (`/changelog`) — Filterable compiler, stdlib, and tooling milestone history.

## Development & Build

```sh
cd website
npm install
npm run dev      # syncs install scripts + Wasm bundle, starts Astro dev server
npm run check    # runs Astro & TypeScript diagnostics
npm run build    # outputs main site into website/dist/ and docs site into website/dist-docs/
npm run preview  # serves the built static site locally
```

## Asset Sync (`scripts/sync-assets.mjs`)

`predev` and `prebuild` automatically run `scripts/sync-assets.mjs` to:

1. Sync `../scripts/install.sh` → `public/install.sh` and `../scripts/install.ps1` → `public/install.ps1` so `https://dewdrop.sh/install.sh` and `https://dewdrop.sh/install.ps1` serve the canonical installers.
2. Copy `dewdrop.wasm`, `dew-language.mjs`, and `dew-language.wasm` into `public/wasm/` from `../build/language-service/` (or `node_modules/@dewlang/cli/dist/`). Run `just language-service` in the repository root if `../build/language-service/` has not been built yet.
