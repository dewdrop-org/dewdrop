#!/usr/bin/env node
/**
 * Sync hosted install scripts (`install.sh`, `install.ps1`), VS Code Codicons,
 * WebAssembly compiler/formatter/disassembler artifacts (`dewdrop.wasm`,
 * `dew-language.{mjs,wasm}`, `dewdis.{mjs,wasm}`), and polyglot runtime helpers
 * + C99 headers into `website/public/` before Astro dev/build.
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
const rtOutDir = path.join(wasmOutDir, 'rt');
const codiconsOutDir = path.join(publicDir, 'codicons');

fs.mkdirSync(publicDir, { recursive: true });
fs.mkdirSync(wasmOutDir, { recursive: true });
fs.mkdirSync(rtOutDir, { recursive: true });
fs.mkdirSync(codiconsOutDir, { recursive: true });

function writeIfChanged(dst, buf) {
  if (!fs.existsSync(dst) || !fs.readFileSync(dst).equals(buf)) {
    fs.writeFileSync(dst, buf);
    fs.chmodSync(dst, 0o644);
    return true;
  }
  return false;
}

function copyIfChanged(src, dst) {
  if (!fs.existsSync(src)) return false;
  return writeIfChanged(dst, fs.readFileSync(src));
}

// 1. Sync install scripts from repository root scripts/ -> public/install.{sh,ps1}
for (const scriptName of ['install.sh', 'install.ps1']) {
  const src = path.join(repoRoot, 'scripts', scriptName);
  const dst = path.join(publicDir, scriptName);
  if (copyIfChanged(src, dst)) {
    console.log(`[sync-assets] synced scripts/${scriptName} -> public/${scriptName}`);
  }
}

// 2. Sync Wasm playground bundles atomically per (mjs, wasm) pair to avoid ABI skew
const wasmSearchDirs = [
  path.join(repoRoot, 'build', 'language-service'),
  path.join(websiteRoot, 'node_modules', '@dewlang', 'cli', 'dist'),
  path.join(repoRoot, 'packages', 'cli', 'dist'),
];

const bundleGroups = [
  { name: 'dewdrop', required: true, files: ['dewdrop.wasm'] },
  { name: 'dew-language', required: true, files: ['dew-language.mjs', 'dew-language.wasm'] },
  { name: 'dewdis', required: false, files: ['dewdis.mjs', 'dewdis.wasm'] },
];

let syncedCount = 0;
const missingCore = [];
const missingOptional = [];

for (const group of bundleGroups) {
  const foundDir = wasmSearchDirs.find((dir) =>
    group.files.every((file) => fs.existsSync(path.join(dir, file))),
  );
  if (foundDir) {
    for (const file of group.files) {
      if (copyIfChanged(path.join(foundDir, file), path.join(wasmOutDir, file))) {
        syncedCount += 1;
      }
    }
  } else if (group.files.some((file) => !fs.existsSync(path.join(wasmOutDir, file)))) {
    if (group.required) missingCore.push(...group.files);
    else missingOptional.push(...group.files);
  }
}

if (syncedCount > 0) {
  console.log(`[sync-assets] synced ${syncedCount} Wasm asset(s) -> public/wasm/`);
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

// 3. Sync VS Code Codicons stylesheet & font so <vscode-icon> resolves inside Shadow DOM
const codiconSrcDir = path.join(websiteRoot, 'node_modules', '@vscode', 'codicons', 'dist');
for (const asset of ['codicon.css', 'codicon.ttf']) {
  copyIfChanged(path.join(codiconSrcDir, asset), path.join(codiconsOutDir, asset));
}

// 4. Sync polyglot runtime helpers (Rust, K1, Zig, pure-Dew C99 libc + math/time deps) and bundled C99 headers
const stdlibDir = path.join(repoRoot, 'stdlib');
for (const rtFile of ['rust_rt.dew', 'k1_rt.dew', 'zig_rt.dew']) {
  const src = path.join(stdlibDir, rtFile);
  if (!fs.existsSync(src)) {
    console.warn(`[sync-assets] Warning: stdlib/${rtFile} missing`);
    continue;
  }
  copyIfChanged(src, path.join(rtOutDir, rtFile));
}

// Dynamically discover all `stdlib/libc_*.dew` plus transitive stdlib deps (`math.dew`, `time.dew`)
const libcBundle = {};
if (fs.existsSync(stdlibDir)) {
  const extraDeps = new Set(['math.dew', 'time.dew']);
  const entries = fs.readdirSync(stdlibDir).sort();
  for (const name of entries) {
    if ((name.startsWith('libc_') && name.endsWith('.dew')) || extraDeps.has(name)) {
      libcBundle[name] = fs.readFileSync(path.join(stdlibDir, name), 'utf8');
    }
  }
}
if (Object.keys(libcBundle).length > 0) {
  writeIfChanged(path.join(rtOutDir, 'c-libc.json'), Buffer.from(JSON.stringify(libcBundle), 'utf8'));
}

const cIncludeDir = path.join(stdlibDir, 'libc', 'include');
if (fs.existsSync(cIncludeDir)) {
  const headers = {};
  const walkHeaders = (dir, prefix = '') => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(dir, entry.name);
      const rel = prefix ? `${prefix}/${entry.name}` : entry.name;
      if (entry.isDirectory()) walkHeaders(full, rel);
      else if (entry.name.endsWith('.h')) headers[rel] = fs.readFileSync(full, 'utf8');
    }
  };
  walkHeaders(cIncludeDir);
  writeIfChanged(path.join(rtOutDir, 'c-headers.json'), Buffer.from(JSON.stringify(headers), 'utf8'));
}
