#!/usr/bin/env node
/**
 * Direct WebAssembly CLI for the self-hosted Dewdrop compiler (`dewdrop.wasm`).
 *
 * Usage:
 *   dewdrop [COMPILER_OPTIONS...] [-o OUTPUT] [FILES...]
 */

import fs from 'node:fs';
import path from 'node:path';
import { VERSION, compile, normalizeTarget } from '../src/index.mjs';

function printHelp() {
  process.stdout.write(
    `dewdrop ${VERSION} (self-hosted Wasm)\n\n` +
      'Usage:\n' +
      '  dewdrop [OPTIONS...] [-o OUTPUT] [FILES...]\n\n' +
      'Options:\n' +
      '  -Dname=value          Define a compiler feature (e.g. -Dtarget=wasm32-wasi, -Dos=linux)\n' +
      '  --target TARGET       Shorthand for -Dtarget=TARGET (wasm32-wasi, wasm32-js, x86_64, aarch64, riscv64)\n' +
      '  --os OS               Shorthand for -Dos=OS (linux, macos, windows)\n' +
      '  --opt MODE            Optimization level: release | debug\n' +
      '  --debug-info MODE     Debug info level: none | line | full\n' +
      '  --dump-ir             Disassemble the SSA IR tape instead of emitting code\n' +
      '  --time-passes         Print per-phase compilation timings to stderr\n' +
      '  -o, --output PATH     Write compiled output to PATH (default: stdout)\n' +
      '  -V, --version         Print version information\n' +
      '  -h, --help            Show this help message\n',
  );
}

function normalizeFlagArg(arg) {
  if (arg.startsWith('-Dtarget=')) {
    return `-Dtarget=${normalizeTarget(arg.slice('-Dtarget='.length))}`;
  }
  return arg;
}

function prepareSourcesAndArgs(rawArgs) {
  let outPath = null;
  const compilerArgs = [];
  /** @type {Record<string, Uint8Array>} */
  const files = {};
  let hasSourceFiles = false;
  let extIndex = 0;

  for (let i = 0; i < rawArgs.length; i += 1) {
    const arg = rawArgs[i];
    if ((arg === '-o' || arg === '--output') && i + 1 < rawArgs.length) {
      outPath = rawArgs[++i];
      continue;
    }
    if (arg.startsWith('--output=')) {
      outPath = arg.slice('--output='.length);
      continue;
    }
    if (arg === '--target' && i + 1 < rawArgs.length) {
      compilerArgs.push(`-Dtarget=${normalizeTarget(rawArgs[++i])}`);
      continue;
    }
    if (arg.startsWith('--target=')) {
      compilerArgs.push(`-Dtarget=${normalizeTarget(arg.slice('--target='.length))}`);
      continue;
    }
    if (arg === '--os' && i + 1 < rawArgs.length) {
      compilerArgs.push(`-Dos=${rawArgs[++i]}`);
      continue;
    }
    if (arg.startsWith('--os=')) {
      compilerArgs.push(`-Dos=${arg.slice('--os='.length)}`);
      continue;
    }

    if (!arg.startsWith('-') && fs.existsSync(arg) && fs.statSync(arg).isFile()) {
      hasSourceFiles = true;
      const abs = path.resolve(arg);
      const rel = path.relative(process.cwd(), abs).replace(/\\/g, '/');
      const virtualName = !rel.startsWith('..') && !path.isAbsolute(rel)
        ? rel
        : `_ext/${extIndex++}/${path.basename(abs)}`;
      files[virtualName] = fs.readFileSync(abs);
      compilerArgs.push(virtualName);
    } else {
      if (!arg.startsWith('-')) hasSourceFiles = true;
      compilerArgs.push(normalizeFlagArg(arg));
    }
  }

  return { outPath, compilerArgs, files, hasSourceFiles };
}

async function main() {
  const cliArgs = process.argv.slice(2);
  if (cliArgs.length === 1 && (cliArgs[0] === '-V' || cliArgs[0] === '--version')) {
    process.stdout.write(`dewdrop ${VERSION} (self-hosted Wasm)\n`);
    return 0;
  }
  if (cliArgs.length === 0 && process.stdin.isTTY) {
    printHelp();
    return 0;
  }
  if (cliArgs.includes('-h') || cliArgs.includes('--help')) {
    printHelp();
    return 0;
  }

  const { outPath, compilerArgs, files, hasSourceFiles } = prepareSourcesAndArgs(cliArgs);
  /** @type {Buffer | undefined} */
  let stdinData;
  if (!hasSourceFiles && !process.stdin.isTTY) {
    stdinData = fs.readFileSync(0);
  }

  const res = await compile({
    args: compilerArgs,
    files,
    stdin: stdinData,
    preopenDir: process.cwd(),
  });

  if (res.stderr) {
    process.stderr.write(res.stderr);
  }
  if (res.exitCode === 0) {
    if (outPath) {
      const resolvedOut = path.resolve(outPath);
      fs.mkdirSync(path.dirname(resolvedOut), { recursive: true });
      fs.writeFileSync(resolvedOut, res.artifact);
    } else if (res.artifact.length > 0) {
      process.stdout.write(res.artifact);
    }
  }
  return res.exitCode;
}

main()
  .then((code) => process.exit(code))
  .catch((err) => {
    process.stderr.write(`dewdrop: ${err.message}\n`);
    process.exit(2);
  });
