#!/usr/bin/env node
// Cross-platform ESM fallback CLI for `dew fmt` using the shared Dew Wasm formatter.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { applyFormatPlan, loadDewEngine } from './lsp.mjs';

function writeFileAtomic(target, bytes) {
  let mode;
  try {
    mode = fs.statSync(target).mode;
  } catch {
    mode = undefined;
  }
  const dir = path.dirname(path.resolve(target));
  const base = path.basename(target);
  const tmp = path.join(dir, `.${base}.dewfmt.${process.pid}.${crypto.randomBytes(4).toString('hex')}`);
  try {
    fs.writeFileSync(tmp, bytes, mode !== undefined ? { mode } : undefined);
    fs.renameSync(tmp, target);
  } catch (err) {
    try { fs.unlinkSync(tmp); } catch { /* ignore */ }
    throw err;
  }
}

async function main() {
  const args = process.argv.slice(2);
  let checkOnly = false;
  let toStdout = false;
  let indentWidth = 4;
  const files = [];

  let positionalOnly = false;
  for (let i = 0; i < args.length; i += 1) {
    const a = args[i];
    if (!positionalOnly && a === '--') {
      positionalOnly = true;
      continue;
    }
    if (!positionalOnly && (a === '-h' || a === '--help')) {
      process.stdout.write('usage: dew fmt [--check] [--stdout] [--indent N] [FILE ...]\n');
      return 0;
    }
    if (!positionalOnly && a === '--check') checkOnly = true;
    else if (!positionalOnly && a === '--stdout') toStdout = true;
    else if (!positionalOnly && a === '-w') toStdout = false;
    else if (!positionalOnly && a === '--indent') {
      if (i + 1 >= args.length) return 2;
      const value = Number(args[++i]);
      if (!Number.isInteger(value) || value < 1 || value > 8) return 2;
      indentWidth = value;
    } else if (!positionalOnly && a.startsWith('-') && a.length > 1) {
      process.stderr.write(`dew fmt: unknown option '${a}'\n`);
      return 2;
    } else {
      files.push(a);
    }
  }

  const dew = await loadDewEngine();
  let exitCode = 0;
  const targets = files.length === 0 ? ['-'] : files;
  for (const target of targets) {
    const isStdin = target === '-';
    let text;
    try {
      text = fs.readFileSync(isStdin ? 0 : target, 'utf8');
    } catch {
      exitCode = 2;
      continue;
    }
    const ops = dew.format_plan(text, indentWidth);
    const res = applyFormatPlan(text, ops);
    if (isStdin || toStdout) {
      process.stdout.write(res.bytes);
      if (checkOnly && res.changed && exitCode === 0) exitCode = 1;
    } else if (checkOnly) {
      if (res.changed) {
        process.stdout.write(`${target}\n`);
        if (exitCode === 0) exitCode = 1;
      }
    } else if (res.changed) {
      writeFileAtomic(target, res.bytes);
    }
  }
  return exitCode;
}

main().then((code) => process.exit(code)).catch((err) => {
  process.stderr.write(`dew fmt: ${err.message}\n`);
  process.exit(2);
});
