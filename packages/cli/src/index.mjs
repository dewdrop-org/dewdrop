import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { findFirstExistingFile } from './compiler.mjs';

export {
  TARGET_ALIASES,
  compile,
  compileWithWasm,
  loadCompilerWasm,
  normalizeTarget,
  parseCompilerDiagnostics,
  pathsReferToSameFile,
  resolveCompilerWasmPath,
} from './compiler.mjs';

export {
  applyFormatPlan,
  formatSource,
  loadLanguageEngine,
  resolveLanguageModulePath,
} from './format.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const pkg = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../package.json'), 'utf8'));
export const VERSION = pkg.version;

/**
 * Resolve the path to `dewbug.mjs`.
 *
 * @param {string | undefined} [explicitPath]
 * @returns {string}
 */
export function resolveDebuggerModulePath(explicitPath) {
  const candidates = [
    explicitPath,
    process.env.DEWDROP_DEWBUG_WASM,
    path.resolve(__dirname, '../dist/dewbug.mjs'),
    path.resolve(__dirname, '../../../build/language-service/dewbug.mjs'),
  ].filter(Boolean);

  const found = findFirstExistingFile(candidates);
  if (found) return found;
  throw new Error(
    `Could not locate dewbug.mjs. Checked: ${candidates.join(', ')}. ` +
      'Reinstall @dewlang/cli or set DEWDROP_DEWBUG_WASM.',
  );
}

/**
 * Load and instantiate the Dew-compiled `dewbug.wasm` debugger core.
 *
 * @param {string | undefined} [explicitPath]
 * @returns {Promise<Record<string, any>>}
 */
export async function loadDebuggerEngine(explicitPath) {
  const modPath = resolveDebuggerModulePath(explicitPath);
  const mod = await import(pathToFileURL(modPath).href);
  const wasmPath = modPath.replace(/\.mjs$/, '.wasm');
  return mod.instantiate(fs.readFileSync(wasmPath));
}
