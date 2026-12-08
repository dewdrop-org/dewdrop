#!/usr/bin/env node
/**
 * Sync hosted install scripts (`install.sh`, `install.ps1`) and WebAssembly
 * compiler/formatter artifacts (`dewdrop.wasm`, `dew-language.{mjs,wasm}`)
 * into `website/public/` before Astro dev/build.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const websiteRoot = path.resolve(__dirname, '..');
const repoRoot = path.resolve(websiteRoot, '..');
const publicDir = path.join(websiteRoot, 'public');
const wasmOutDir = path.join(publicDir, 'wasm');

fs.mkdirSync(publicDir, { recursive: true });
fs.mkdirSync(wasmOutDir, { recursive: true });

// 1. Sync install scripts from repository root scripts/ -> public/install.{sh,ps1}
for (const scriptName of ['install.sh', 'install.ps1']) {
  const src = path.join(repoRoot, 'scripts', scriptName);
  const dst = path.join(publicDir, scriptName);
  if (fs.existsSync(src)) {
    const content = fs.readFileSync(src);
    if (!fs.existsSync(dst) || !fs.readFileSync(dst).equals(content)) {
      fs.writeFileSync(dst, content);
      console.log(`[sync-assets] synced scripts/${scriptName} -> public/${scriptName}`);
    }
  }
}

// 2. Sync Wasm playground artifacts (dewdrop.wasm, dew-language.*, dewdis.*)
const wasmFiles = ['dewdrop.wasm', 'dew-language.mjs', 'dew-language.wasm', 'dewdis.mjs', 'dewdis.wasm'];
const wasmSearchDirs = [
  path.join(repoRoot, 'build', 'language-service'),
  path.join(websiteRoot, 'node_modules', '@dewlang', 'cli', 'dist'),
  path.join(repoRoot, 'packages', 'cli', 'dist'),
];

const foundDir = wasmSearchDirs.find((dir) =>
  wasmFiles.every((file) => fs.existsSync(path.join(dir, file))),
);

if (foundDir) {
  for (const file of wasmFiles) {
    const src = path.join(foundDir, file);
    const dst = path.join(wasmOutDir, file);
    fs.copyFileSync(src, dst);
    fs.chmodSync(dst, 0o644);
  }
  console.log(
    `[sync-assets] synced Wasm playground bundle from ${path.relative(websiteRoot, foundDir)} -> public/wasm/`,
  );
} else {
  const alreadyPresent = wasmFiles.every((file) => fs.existsSync(path.join(wasmOutDir, file)));
  if (!alreadyPresent) {
    console.warn(
      '[sync-assets] Note: Wasm playground binaries not found in ../build/language-service/ or @dewlang/cli.\n' +
        '              Run `just language-service` in the repo root to enable live in-browser compilation.',
    );
  }
}
