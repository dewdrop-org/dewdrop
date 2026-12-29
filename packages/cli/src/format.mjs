/**
 * Dew-compiled WebAssembly formatter and language engine wrapper.
 */

import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { findFirstExistingFile } from './compiler.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

/** @type {Promise<any> | null} */
let cachedEnginePromise = null;
/** @type {string | null} */
let cachedEnginePath = null;

/**
 * Resolve the path to `dew-language.mjs`.
 *
 * @param {string | undefined} [explicitPath]
 * @returns {string}
 */
export function resolveLanguageModulePath(explicitPath) {
  const candidates = [
    explicitPath,
    process.env.DEW_LANGUAGE_SERVICE,
    path.resolve(__dirname, '../dist/dew-language.mjs'),
    path.resolve(__dirname, '../../../build/language-service/dew-language.mjs'),
  ].filter(Boolean);

  const found = findFirstExistingFile(candidates);
  if (found) return found;
  throw new Error(
    `Could not locate dew-language.mjs. Checked: ${candidates.join(', ')}. ` +
      'Reinstall @dewlang/cli or set DEW_LANGUAGE_SERVICE.',
  );
}

/**
 * Load and instantiate the Dew language-service Wasm module.
 *
 * @param {string | undefined} [explicitPath]
 * @returns {Promise<any>}
 */
export async function loadLanguageEngine(explicitPath) {
  const modPath = resolveLanguageModulePath(explicitPath);
  if (cachedEnginePromise && cachedEnginePath === modPath) {
    return cachedEnginePromise;
  }
  cachedEnginePath = modPath;
  const promise = import(pathToFileURL(modPath).href)
    .then((mod) => mod.instantiate())
    .catch((err) => {
      if (cachedEnginePromise === promise) {
        cachedEnginePromise = null;
        cachedEnginePath = null;
      }
      throw err;
    });
  cachedEnginePromise = promise;
  return promise;
}

/**
 * Apply a Dew formatter edit plan (`dew.format_plan`) to source text.
 *
 * @param {string} sourceText
 * @param {Uint32Array | number[]} ops
 * @returns {{ changed: boolean; bytes: Buffer; text: string }}
 */
export function applyFormatPlan(sourceText, ops) {
  const sourceBytes = Buffer.from(sourceText, 'utf8');
  if (ops.length === 0) {
    return { changed: sourceBytes.length > 0, bytes: Buffer.alloc(0), text: '' };
  }
  if (ops.length === 2 && ops[0] === 0 && ops[1] === sourceBytes.length) {
    return { changed: false, bytes: sourceBytes, text: sourceText };
  }
  let total = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      if (b > a && b <= sourceBytes.length) {
        total += b - a;
      }
    } else {
      const spaces = a & 0x7fffffff;
      total += (b === 10 ? 1 : b === 20 ? 2 : 0) + spaces;
    }
  }
  const out = Buffer.alloc(total);
  let dst = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      if (b > a && b <= sourceBytes.length) {
        sourceBytes.copy(out, dst, a, b);
        dst += b - a;
      }
    } else {
      const spaces = a & 0x7fffffff;
      if (b === 10) {
        out[dst++] = 10;
      } else if (b === 20) {
        out[dst++] = 10;
        out[dst++] = 10;
      }
      if (spaces > 0) {
        out.fill(32, dst, dst + spaces);
        dst += spaces;
      }
    }
  }
  const text = out.toString('utf8');
  return { changed: text !== sourceText, bytes: out, text };
}

/**
 * Format Dew source code in memory using `dew-language.wasm`.
 *
 * @param {string} sourceText
 * @param {{ indentWidth?: number; modulePath?: string }} [options]
 * @returns {Promise<{ changed: boolean; bytes: Buffer; text: string }>}
 */
export async function formatSource(sourceText, options = {}) {
  const indentWidth = options.indentWidth ?? 4;
  if (!Number.isInteger(indentWidth) || indentWidth < 1 || indentWidth > 8) {
    throw new RangeError(`indentWidth must be an integer between 1 and 8, got ${indentWidth}`);
  }
  const dew = await loadLanguageEngine(options.modulePath);
  const ops = dew.format_plan(sourceText, indentWidth);
  return applyFormatPlan(sourceText, ops);
}
