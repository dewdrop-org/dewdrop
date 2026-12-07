#!/usr/bin/env node
/**
 * Stage the Dew-compiled Wasm bundles (`dew-language.{mjs,wasm,d.ts}`,
 * `dewbug.{mjs,wasm,d.ts}`, and `dewdrop.wasm`) from `build/language-service/`
 * into `editors/vscode/server/` for self-contained VS Code extension packaging.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const extensionDir = path.resolve(__dirname, '..');
const repoRoot = path.resolve(extensionDir, '../..');
const buildDir = path.join(repoRoot, 'build', 'language-service');
const serverDir = path.join(extensionDir, 'server');

const ARTIFACTS = [
  'dew-language.mjs',
  'dew-language.wasm',
  'dew-language.d.ts',
  'dewbug.mjs',
  'dewbug.wasm',
  'dewbug.d.ts',
  'dewdrop.wasm',
];

fs.mkdirSync(serverDir, { recursive: true });

let missing = [];
for (const name of ARTIFACTS) {
  const src = path.join(buildDir, name);
  const dst = path.join(serverDir, name);
  if (!fs.existsSync(src)) {
    missing.push(src);
    continue;
  }
  fs.copyFileSync(src, dst);
}

if (missing.length > 0) {
  console.error(
    `Missing built Wasm artifact(s):\n  ${missing.join('\n  ')}\nRun \`just language-service\` first.`,
  );
  process.exit(1);
}

let total = 0;
for (const name of ARTIFACTS) {
  total += fs.statSync(path.join(serverDir, name)).size;
}
console.log(
  `staged ${ARTIFACTS.length} Wasm bundle files (${(total / 1024).toFixed(1)} KiB) into ${path.relative(repoRoot, serverDir)}`,
);
