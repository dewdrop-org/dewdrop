#!/usr/bin/env node
// Cross-platform ESM fallback CLI for `dew fmt` using the shared Dew Wasm formatter.
import fs from 'node:fs';
import { applyFormatPlan, loadDewEngine } from './lsp.mjs';

async function main() {
  const args = process.argv.slice(2);
  let checkOnly = false;
  let toStdout = false;
  let indentWidth = 4;
  const files = [];

  for (let i = 0; i < args.length; i += 1) {
    const a = args[i];
    if (a === '-h' || a === '--help') {
      process.stdout.write('usage: dew fmt [--check] [--stdout] [--indent N] [FILE ...]\n');
      return 0;
    }
    if (a === '--check') checkOnly = true;
    else if (a === '--stdout') toStdout = true;
    else if (a === '-w') toStdout = false;
    else if (a === '--indent' && i + 1 < args.length) {
      indentWidth = Math.max(1, Math.min(8, Number(args[++i]) || 4));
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
      if (isStdin && checkOnly && res.changed && exitCode === 0) exitCode = 1;
    } else if (checkOnly) {
      if (res.changed) {
        process.stdout.write(`${target}\n`);
        if (exitCode === 0) exitCode = 1;
      }
    } else if (res.changed) {
      fs.writeFileSync(target, res.bytes);
    }
  }
  return exitCode;
}

main().then((code) => process.exit(code)).catch((err) => {
  process.stderr.write(`dew fmt: ${err.message}\n`);
  process.exit(2);
});
