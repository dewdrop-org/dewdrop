# dewdrop.sh

A static site. The pages in `public/` are plain HTML, CSS and JavaScript. A small build adds the compiler for the playground.

```sh
just language-service     # in the repo root: builds dewdrop.wasm
cd website
npm ci
npm run dev               # builds dist/ and serves http://localhost:8000
npm test                  # runs every sample on the site through the built playground
```

The home page and docs also open straight from disk. The playground needs the server.

## Publish

Run `npm run build`, then upload `dist/` to `/var/www/html/main` on `ps-7-0`. Upload over the top, without deleting what is there: old `/docs/<page>/` addresses still forward to `docs.dewdrop.sh`, and those files are no longer built here.

`docs.dewdrop.sh` is not built from this folder any more. It keeps serving the last version that was uploaded.

## Files

| Path | What it holds |
|---|---|
| `public/index.html` | All the words |
| `public/docs.html` | The docs, on one page |
| `public/library.html` | The standard library, with search |
| `public/playground.html` | Laid out like the AssemblyScript editor: a tab per file, then `module.wat` and Run |
| `public/css/style.css` | Colours and fonts at the top, then one block per section |
| `public/js/langs.js` | The six languages and their samples, for the home page and playground |
| `public/js/keys.js` | "From C, call Zig" key presses |
| `public/js/wabt.js` | Turns Wasm into text for the `module.wat` tab. wabt.js 1.0.39, Apache 2.0 |
| `public/js/library-data.js` | Function signatures, taken from `stdlib/*.dew` at v0.8.0 |
| `public/js/sea.js` | The stormy sea and the floating rafts |
| `public/img/` | Pixel art. `share.png` is the link preview |
| `public/fonts/` | Jersey 15, Fira Sans and JetBrains Mono, with their licences (SIL OFL 1.1) |
| `engine/` | The playground's worker, in TypeScript. Becomes `dist/js/engine.js` |
| `build.mjs` | Puts `dist/` together: the pages, the engine, the compiler, its runtime files and the installers |

The compiler is zipped ahead of time (16 MB to 4 MB) and unzipped in the browser, so the host does not need to compress it. It and the runtime files from `stdlib/` have to come from the same commit, which is why `build.mjs` takes both from this repo.

## Common changes

- **Languages and samples:** `LANGS` in `js/langs.js`. Each language's colours are near the top of `css/style.css`.
- **Libraries on the rafts:** `CARGO` in `js/sea.js`.
- **Shuffle speed:** `EVERY` in `js/keys.js`.
- **Number of clouds:** each `<img>` in `.clouds` is one cloud. `--cross` is how long it takes to cross the page.
- **Playground examples:** `EXAMPLES` in `js/playground.js`.

## Where the numbers come from

- **Run time, x86 and Mac:** `benchmarks/RESULTS.md` and `benchmarks/RESULTS_MACOS_AARCH64.md`, "All benchmarks" row. Update the page when those change. These are for Dew only. Other languages run slower through Dewdrop.
- **Build time:** "about 20 times" is against clang `-O3`, over the 16 benchmark suites. `benchmarks/RESULTS.md` works out at 18.6 times (9.31 s against 0.50 s in all), with builds running side by side. One at a time on a Ryzen 9 5950X it was 27 times (9.7 s against 0.35 s in all, median of 3).
- **Time per call:** Ryzen 9 5950X, x86-64 Linux, 31 December 2026. One billion calls to `area(w, h)` in a loop (50 million for cgo), median of 9 runs, loop included. C calls C is two files built by clang 23.1.7 `-O3` without LTO. Dewdrop used `--opt=release`. Zig is inlined. Rust and Dew are real calls, 1.35 ns each. Go is 1.27.5.

## Known gaps

- The libraries shown (serde, libxev, sqlite, mathlib, html5ever) are examples. They have not been compiled with Dewdrop.
- Zig's `std.debug.print` shows nothing in the playground, because the Zig frontend does not support it.
- The playground always builds with `--opt=release`. Debug builds of C with structs or arrays come out as invalid Wasm (`invalid local index`).
