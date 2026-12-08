# Releasing Dewdrop & Retiring the Goose Bootstrap

This document describes Dewdrop's tag-triggered release pipeline (`.github/workflows/release.yml`), the one-time `@dewdrop/cli` npm Trusted Publishing setup, and the post-release cutover that removes the Goose bootstrap compiler (`compiler/`) from `master`.

---

## 1. Release Artifacts

Every `v*.*.*` tag push (or manual `workflow_dispatch` dry-run) runs the full verification gate first, then builds 8 isolated target archives in parallel (each in its own top-level folder with its own `LICENSE` and `.sha256` sidecar), followed by a unified `SHA256SUMS.txt`:

| Target | Archive | Contents |
| --- | --- | --- |
| `linux-x86_64` | `dewdrop-linux-x86_64.tar.gz` | Stripped `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewpkg`, `runtime/`, `stdlib/`, `LICENSE` |
| `linux-aarch64` | `dewdrop-linux-aarch64.tar.gz` | Stripped `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewpkg`, `runtime/`, `stdlib/`, `LICENSE` |
| `linux-riscv64` | `dewdrop-linux-riscv64.tar.gz` | Stripped `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewtest`, `dewbench`, `runtime/`, `stdlib/`, `LICENSE` (QEMU-verified) |
| `macos-aarch64` | `dewdrop-macos-aarch64.tar.gz` | `dewdrop`, `dewbug`, `dew`, `scripts/`, Wasm formatter/LSP bundle, `runtime/`, `stdlib/`, `LICENSE` |
| `macos-x86_64` | `dewdrop-macos-x86_64.tar.gz` | `dewdrop`, `dewbug`, `dew`, `scripts/`, Wasm formatter/LSP bundle, `runtime/`, `stdlib/`, `LICENSE` |
| `windows-x86_64` | `dewdrop-windows-x86_64.zip` | `dewdrop.exe`, `dewbug.exe`, `dew`, `dew.cmd`, `scripts/`, Wasm formatter/LSP bundle, `runtime/`, `stdlib/`, `LICENSE` |
| `wasm32-wasi` | `dewdrop-wasm32-wasi.tar.gz` | `dewdrop.wasm`, `dew-language.wasm`, `dewbug.wasm`, `runtime/`, `stdlib/`, `LICENSE` |
| `wasm32-js` | `dewdrop-wasm32-js.tar.gz` + npm `@dewdrop/cli` | Zero-dependency Node.js >= 20 CLI (`dew`, `dewdrop`) and ESM/TS API wrapping `dewdrop.wasm`, `dew-language.{mjs,wasm}`, `dewbug.{mjs,wasm}`, `LICENSE` |

---

## 2. One-Time `@dewdrop/cli` npm Setup (OIDC Trusted Publishing)

`release.yml` publishes `@dewdrop/cli` with Node 24 (`npm >= 11.5.1`) using **npm Trusted Publishing (OIDC)** with `id-token: write` and `--provenance` — no long-lived `NPM_TOKEN` secret is required.

1. **Create the `@dewdrop` scope/org on npm** (https://www.npmjs.com/org/create — free for public packages).
2. **Reserve / configure Trusted Publishing for `@dewdrop/cli`:**
   - Option A (recommended for first publish): Run a single manual bootstrap publish of `0.1.0` once or configure a Trusted Publisher on `@dewdrop/cli` → **Settings → Publishing access → Trusted Publisher → GitHub Actions**:
     - **Organization or user:** `jtenner`
     - **Repository:** `dewdrop`
     - **Workflow filename:** `release.yml`
     - **Environment name:** *(leave blank)*
   - *(Note: npm currently requires a package to exist on the registry before attaching a Trusted Publisher in the package Settings UI. For the very first `v0.1.0` publish, you can either run `python3 scripts/build_npm_cli.py --version 0.1.0 --stage-dir build/npm-cli` and `npm publish --access public` once locally while logged into npm, or temporarily set an `NPM_TOKEN` Actions secret for the first release, then attach the Trusted Publisher and delete `NPM_TOKEN`.)*

---

## 3. Dry-Run & Cutting a Release

### Dry-run before tagging
Trigger **Actions → Release Dewdrop → Run workflow** with `publish_github_release: false` and `publish_npm: false`. This runs all Stage-1 gates, builds and smoke-tests all 8 target archives, and uploads `release-bundle-v0.0.0-dryrun` for inspection.

### Cutting the first release (`v0.1.0`)
```sh
git checkout master && git pull --ff-only
# 1. Permanently bookmark the final Goose-capable commit for recovery:
git tag -a bootstrap-goose-final -m "Final commit with Goose bootstrap compiler in compiler/"
git push origin bootstrap-goose-final

# 2. Cut the release tag to trigger .github/workflows/release.yml:
git tag -a v0.1.0 -m "Dewdrop v0.1.0"
git push origin v0.1.0
```

---

## 4. Post-Release Goose Bootstrap Retirement (Phase 2)

Once `v0.1.0` is published on GitHub Releases (and `bootstrap-goose-final` is pushed):

1. Open a follow-up PR that:
   - Pins `v0.1.0` and its `SHA256SUMS.txt` hashes in a small bootstrap fetch helper (downloading the matching native `dewdrop-<platform>.tar.gz` / `.zip` binary, with `dewdrop-wasm32-wasi.tar.gz` under Wasmtime as universal fallback).
   - Switches `just self-host` and `.github/workflows/self-host.yml` to build Stage 1 directly with the pinned release `dewdrop` binary instead of `goose build compiler/dewdrop.goose`.
   - Removes `compiler/` from `master` (`git rm -r compiler/`) and removes `goose` from `.mise.toml`.
2. Recovery at any time remains one command away:
   ```sh
   git checkout bootstrap-goose-final -- compiler/
   ```
