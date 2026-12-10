# Releasing Dewdrop & Retiring the Goose Bootstrap

This document describes Dewdrop's tag-triggered release pipeline (`.github/workflows/release.yml`), the one-time `@dewlang/cli` npm Trusted Publishing setup, and the post-release cutover that removes the Goose bootstrap compiler (`compiler/`) from `master`.

---

## 1. Release Artifacts

Every `v*.*.*` tag push (or manual `workflow_dispatch` dry-run) runs the full verification gate first, then builds 8 isolated target archives in parallel (each in its own top-level folder with its own `LICENSE` and `.sha256` sidecar), followed by a unified `SHA256SUMS.txt`:

| Target | Archive | Contents |
| --- | --- | --- |
| `linux-x86_64` | `dewdrop-linux-x86_64.tar.gz` | Stripped `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`, `dewpkg`, `runtime/`, `stdlib/`, `LICENSE` |
| `linux-aarch64` | `dewdrop-linux-aarch64.tar.gz` | Stripped `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`, `dewpkg`, `runtime/`, `stdlib/`, `LICENSE` |
| `linux-riscv64` | `dewdrop-linux-riscv64.tar.gz` | Stripped `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewtest`, `dewbench`, `dewdis`, `runtime/`, `stdlib/`, `LICENSE` (QEMU-verified) |
| `macos-aarch64` | `dewdrop-macos-aarch64.tar.gz` | `dewdrop`, `dewbug`, `dewdis`, `dew`, `scripts/`, Wasm formatter/LSP bundle, `runtime/`, `stdlib/`, `LICENSE` |
| `macos-x86_64` | `dewdrop-macos-x86_64.tar.gz` | `dewdrop`, `dewbug`, `dewdis`, `dew`, `scripts/`, Wasm formatter/LSP bundle, `runtime/`, `stdlib/`, `LICENSE` |
| `windows-x86_64` | `dewdrop-windows-x86_64.zip` | `dewdrop.exe`, `dewbug.exe`, `dewdis.exe`, `dew`, `dew.cmd`, `scripts/`, Wasm formatter/LSP bundle, `runtime/`, `stdlib/`, `LICENSE` |
| `wasm32-wasi` | `dewdrop-wasm32-wasi.tar.gz` | `dewdrop.wasm`, `dew-language.wasm`, `dewbug.wasm`, `runtime/`, `stdlib/`, `LICENSE` |
| `wasm32-js` | `dewdrop-wasm32-js.tar.gz` + npm `@dewlang/cli` | Zero-dependency Node.js >= 20 CLI (`dew`, `dewdrop`) and ESM/TS API wrapping `dewdrop.wasm`, `dew-language.{mjs,wasm}`, `dewbug.{mjs,wasm}`, `LICENSE` |
| `vscode-vsix` | `dewdrop-vscode.vsix` | Self-contained VS Code / Cursor / VSCodium extension bundling `dew-language.wasm`, `dewdrop.wasm`, grammar, snippets, `README.md`, and `LICENSE` |

---

## 2. One-Time `@dewlang/cli` npm & VS Code Extension Setup

### A. npm (`@dewlang/cli` via OIDC Trusted Publishing)

`release.yml` publishes `@dewlang/cli` with Node 24 (`npm >= 11.5.1`) using **npm Trusted Publishing (OIDC)** with `id-token: write` and `--provenance` — no long-lived `NPM_TOKEN` secret is required.

1. **Create the `@dewlang` scope/org on npm** (https://www.npmjs.com/org/create — free for public packages).
2. **Reserve / configure Trusted Publishing for `@dewlang/cli`:**
   - Option A (recommended for first publish): Run a single manual bootstrap publish of `0.1.0` once or configure a Trusted Publisher on `@dewlang/cli` → **Settings → Publishing access → Trusted Publisher → GitHub Actions**:
     - **Organization or user:** `jtenner`
     - **Repository:** `dewdrop`
     - **Workflow filename:** `release.yml`
     - **Environment name:** *(leave blank)*
   - *(Note: npm currently requires a package to exist on the registry before attaching a Trusted Publisher in the package Settings UI. For the very first `v0.1.0` publish, you can either run `python3 scripts/build_npm_cli.py --version 0.1.0 --stage-dir build/npm-cli` and `npm publish --access public` once locally while logged into npm, or temporarily set an `NPM_TOKEN` Actions secret for the first release, then attach the Trusted Publisher and delete `NPM_TOKEN`.)*

### B. VS Code Marketplace & Open VSX (`dewdrop-vscode.vsix`)

`dewdrop-vscode.vsix` is always built and attached to every GitHub Release. To also auto-publish it on tag pushes:

1. **VS Code Marketplace (Microsoft):**
   - Sign in and create a publisher at https://marketplace.visualstudio.com/manage (match `"publisher"` in `editors/vscode/package.json`, currently `"dewdrop"` — or update to `"dewlang"` if preferred).
   - Create an Azure DevOps Personal Access Token at https://dev.azure.com → **User settings → Personal access tokens** with Organization set to **All accessible organizations** and scope **Marketplace → Manage**.
   - Add the token as GitHub Actions secret `VSCE_PAT`.
2. **Open VSX Registry (Cursor, VSCodium, Windsurf, Gitpod):**
   - Sign in with GitHub at https://open-vsx.org, accept the **Publisher Agreement** under your profile settings, and create an access token under **Settings → Access Tokens**.
   - Claim your namespace (matching `"publisher"` in `editors/vscode/package.json`).
   - Add the token as GitHub Actions secret `OVSX_PAT`.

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

## 4. Post-Release Goose Bootstrap Retirement & `mise` Setup (Phase 2)

Our release archive layout (`dewdrop-<platform>.tar.gz` / `.zip` with a single top-level `dewdrop-<platform>/` directory and executables at its root) matches `mise`'s built-in `github:` backend auto-detection out of the box (`mise` automatically picks the matching OS/arch archive, strips the single top-level folder, keeps `runtime/` and `stdlib/` alongside the binaries, and puts `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`, and `dewpkg` on `PATH`).

Once `v0.1.0` is published on GitHub Releases (and `bootstrap-goose-final` is pushed):

1. Open a follow-up PR that:
   - Replaces `"github:aardappel/goose" = "2026.5"` in `.mise.toml` with the pinned Dewdrop release (plus per-platform SHA-256 checksums from `SHA256SUMS.txt` or `mise.lock`):
     ```toml
     [tools]
     "github:jtenner/dewdrop" = "0.1.0"
     "github:WebAssembly/wabt" = "1.0.42"
     just = "1.59.0"
     wasmtime = "51.0.1"
     wasm-tools = "1.264.0"
     ```
   - Switches `just self-host` and `.github/workflows/self-host.yml` to build Stage 1 directly with the `mise`-installed `dewdrop` binary (`DEW_BOOTSTRAP=$(mise which dewdrop)` or `dewdrop` on `PATH`, with `dewdrop-wasm32-wasi.tar.gz` under Wasmtime as universal fallback for exotic hosts).
   - Removes `compiler/` from `master` (`git rm -r compiler/`).
2. End users can also install Dewdrop via `mise`:
   ```sh
   mise use -g github:jtenner/dewdrop
   ```
3. Recovery of the Goose bootstrap compiler at any time remains one command away:
   ```sh
   git checkout bootstrap-goose-final -- compiler/
   ```
