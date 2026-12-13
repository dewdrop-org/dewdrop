#!/usr/bin/env node
/**
 * Sync hosted install scripts (`install.sh`, `install.ps1`) and WebAssembly
 * compiler/formatter/disassembler artifacts (`dewdrop.wasm`,
 * `dew-language.{mjs,wasm}`, `dewdis.{mjs,wasm}`) into `website/public/`
 * before Astro dev/build.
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

// 2. Sync Wasm playground artifacts independently so core compiler/LSP binaries
// always sync even when optional disassembler binaries live in another directory.
const coreWasmFiles = ['dewdrop.wasm', 'dew-language.mjs', 'dew-language.wasm'];
const optionalWasmFiles = ['dewdis.mjs', 'dewdis.wasm'];
const wasmSearchDirs = [
  path.join(repoRoot, 'build', 'language-service'),
  path.join(websiteRoot, 'node_modules', '@dewlang', 'cli', 'dist'),
  path.join(repoRoot, 'packages', 'cli', 'dist'),
];

const syncedFiles = [];
const missingCore = [];
const missingOptional = [];

for (const file of [...coreWasmFiles, ...optionalWasmFiles]) {
  const dst = path.join(wasmOutDir, file);
  const foundDir = wasmSearchDirs.find((dir) => fs.existsSync(path.join(dir, file)));
  if (foundDir) {
    const src = path.join(foundDir, file);
    fs.copyFileSync(src, dst);
    fs.chmodSync(dst, 0o644);
    syncedFiles.push(`${file} (${path.relative(websiteRoot, foundDir)})`);
  } else if (!fs.existsSync(dst)) {
    if (coreWasmFiles.includes(file)) missingCore.push(file);
    else missingOptional.push(file);
  }
}

if (syncedFiles.length > 0) {
  console.log(`[sync-assets] synced ${syncedFiles.length} Wasm asset(s) -> public/wasm/`);
}

if (missingCore.length > 0) {
  console.warn(
    `[sync-assets] Note: Core Wasm playground binaries missing (${missingCore.join(', ')}).\n` +
      '              Run `just language-service` in the repo root to enable live in-browser compilation.',
  );
} else if (missingOptional.length > 0) {
  console.warn(
    `[sync-assets] Note: Optional disassembler bundle missing (${missingOptional.join(', ')}); live compilation and SSA IR tabs remain active.`,
  );
}
