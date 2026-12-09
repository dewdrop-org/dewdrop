# Dewdrop Website (`dewdrop.sh`)

Static Astro and Tailwind CSS website for the **Dewdrop** programming language (`https://dewdrop.sh`):

- **Homepage** (`/`) — Overview, install switcher, Dew code sample, static benchmark comparison, and community links.
- **Documentation** (`/docs` and `/docs/[slug]`) — Language guide, CLI reference, standard library overview, and `@dewlang/cli` docs.
- **Playground** (`/playground`) — Client-side Dew compilation, formatting, execution, and WAT/assembly disassembly powered by `dewdrop.wasm`, `dew-language.wasm`, and `dewdis.wasm`.
- **Downloads** (`/downloads`) — Hosted installers (`/install.sh`, `/install.ps1`), `@dewlang/cli`, and release archives.
- **Changelog** (`/changelog`) — Chronological release notes.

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

`predev` and `prebuild` run `scripts/sync-assets.mjs` to copy `../scripts/install.{sh,ps1}` into `public/` and copy the Wasm playground bundle (`dewdrop.wasm`, `dew-language.*`, `dewdis.*`) into `public/wasm/` from `../build/language-service/` or `node_modules/@dewlang/cli/dist/`.
