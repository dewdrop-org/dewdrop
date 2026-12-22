# Releasing Dewdrop

This document describes Dewdrop's tag-triggered release pipeline (`.github/workflows/release.yml`), the `@dewlang/cli` npm Trusted Publishing and VS Code Marketplace / Open VSX setup, and the historical record of the post-`v0.1.0` Goose bootstrap retirement.

---

## 1. Release Artifacts

Every `v*.*.*` tag push (or manual `workflow_dispatch` dry-run) runs the full Stage-1 verification gate (`verify-build`, `verify-tier0` via `just check-tier0`, `verify-core`, `verify-stdlib-runtime`, and `verify-targets-tooling`) in parallel with `.github/workflows/nightly.yml` (full 4-ISA matrix, 100% native Dew `--prove-strict` self-verification, 10-minute differential fuzzing, and benchmark/budget tracking), then builds 9 isolated target artifacts in parallel (each archive in its own top-level folder with its own `LICENSE` and `.sha256` sidecar), followed by a unified `SHA256SUMS.txt`:

| Target | Archive | Contents |
| --- | --- | --- |
| `linux-x86_64` | `dewdrop-linux-x86_64.tar.gz` | Stripped `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`, `dewpkg`, `runtime/`, `stdlib/`, `LICENSE` |
| `linux-aarch64` | `dewdrop-linux-aarch64.tar.gz` | Stripped `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`, `dewpkg`, `runtime/`, `stdlib/`, `LICENSE` |
| `linux-riscv64` | `dewdrop-linux-riscv64.tar.gz` | Stripped `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewtest`, `dewbench`, `dewdis`, `runtime/`, `stdlib/`, `LICENSE` (QEMU-verified) |
| `macos-aarch64` | `dewdrop-macos-aarch64.tar.gz` | Native compiled `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`, `runtime/`, `stdlib/`, `LICENSE` |
| `macos-x86_64` | `dewdrop-macos-x86_64.tar.gz` | Native compiled `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`, `runtime/`, `stdlib/`, `LICENSE` |
| `windows-x86_64` | `dewdrop-windows-x86_64.zip` | Native compiled `dewdrop.exe`, `dew.exe`, `dewlink.exe`, `dewfmt.exe`, `dewbug.exe`, `dewtest.exe`, `dewbench.exe`, `dewdis.exe`, `runtime/`, `stdlib/`, `LICENSE` |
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
Trigger **Actions → Release Dewdrop → Run workflow** with `publish_github_release: false` and `publish_npm: false`. This runs all Stage-1 gates, builds and smoke-tests all 9 release artifacts, and uploads `release-bundle-v0.0.0-dryrun` for inspection.

### Cutting a release
```sh
git checkout master && git pull --ff-only
git tag -a v0.5.2 -m "Dewdrop v0.5.2"
git push origin v0.5.2
```

---

## 4. `mise` Distribution & Historical Goose Bootstrap Retirement

Our release archive layout (`dewdrop-<platform>.tar.gz` / `.zip` with a single top-level `dewdrop-<platform>/` directory and executables at its root) matches `mise`'s built-in `github:` backend auto-detection out of the box (`mise` automatically picks the matching OS/arch archive, strips the single top-level folder, keeps `runtime/` and `stdlib/` alongside the binaries, and puts `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`, and `dewpkg` on `PATH`):

```sh
mise use -g github:jtenner/dewdrop
```

**Historical record (completed after `v0.1.0`):** After `v0.1.0` shipped, the former Goose Stage-0 bootstrap (`compiler/`) was permanently archived at tag `bootstrap-goose-final` and removed from `master`. Today `just self-host` bootstraps directly from a published or local `dewdrop` seed binary (`just fetch-seed`, `DEW_SEED_COMPILER`, or `mise`). Recovery of the historical Goose bootstrap compiler at any time remains one command away:

```sh
git checkout bootstrap-goose-final -- compiler/
```
