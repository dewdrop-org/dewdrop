#!/usr/bin/env node
/**
 * Unified WebAssembly CLI for Dewdrop (`@dewdrop/cli`).
 *
 * Subcommands:
 *   dew compile [OPTIONS...] [-o OUTPUT] [FILES...]
 *   dew check [OPTIONS...] [FILES...]
 *   dew fmt [--check] [--stdout] [--indent N] [FILES...]
 *   dew dump ir [OPTIONS...] [FILES...]
 *   dew version | --version
 *   dew help | --help
 */

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { VERSION, compile, formatSource, normalizeTarget } from '../src/index.mjs';

function printUsage() {
  process.stdout.write(
    `usage: dew <command> [options] [files...]\n\n` +
      `Dewdrop ${VERSION} (WebAssembly CLI — @dewdrop/cli)\n\n` +
      'Commands:\n' +
      '  compile   Compile Dew source files to WebAssembly or native object code\n' +
      '  check     Type-check and validate Dew source files without writing output\n' +
      '  fmt       Format Dew source files (or stdin with `-`)\n' +
      '  dump ir   Disassemble the self-hosted SSA IR tape\n' +
      '  version   Print the installed Dewdrop version\n' +
      '  help      Show this help message\n\n' +
      'For native linking, `dew test`, `dew bench`, and `dewpkg`, install a native release:\n' +
      '  Linux / macOS: curl -fsSL https://raw.githubusercontent.com/jtenner/dewdrop/master/scripts/install.sh | sh\n' +
      '  Windows:       irm https://raw.githubusercontent.com/jtenner/dewdrop/master/scripts/install.ps1 | iex\n',
  );
}

function writeFileAtomic(target, bytes) {
  let mode;
  try {
    mode = fs.statSync(target).mode;
  } catch {
    mode = undefined;
  }
  const dir = path.dirname(path.resolve(target));
  const base = path.basename(target);
  const tmp = path.join(
    dir,
    `.${base}.dewfmt.${process.pid}.${crypto.randomBytes(4).toString('hex')}`,
  );
  try {
    fs.writeFileSync(tmp, bytes, mode !== undefined ? { mode } : undefined);
    fs.renameSync(tmp, target);
  } catch (err) {
    try {
      fs.unlinkSync(tmp);
    } catch {
      // ignore cleanup failure
    }
    throw err;
  }
}

function parseCompilerCliArgs(rawArgs, { allowOutput = true } = {}) {
  let outPath = null;
  const compilerArgs = [];
  /** @type {Record<string, Uint8Array>} */
  const files = {};
  let hasSourceFiles = false;
  let extIndex = 0;

  for (let i = 0; i < rawArgs.length; i += 1) {
    const arg = rawArgs[i];
    if (allowOutput && (arg === '-o' || arg === '--output') && i + 1 < rawArgs.length) {
      outPath = rawArgs[++i];
      continue;
    }
    if (allowOutput && arg.startsWith('--output=')) {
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
    if (arg.startsWith('-Dtarget=')) {
      compilerArgs.push(`-Dtarget=${normalizeTarget(arg.slice('-Dtarget='.length))}`);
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
      compilerArgs.push(arg);
    }
  }

  return { outPath, compilerArgs, files, hasSourceFiles };
}

async function runFmt(args) {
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
    else if (a === '--indent') {
      if (i + 1 >= args.length) return 2;
      const value = Number(args[++i]);
      if (!Number.isInteger(value) || value < 1 || value > 8) return 2;
      indentWidth = value;
    } else {
      files.push(a);
    }
  }

  let exitCode = 0;
  const targets = files.length === 0 ? ['-'] : files;
  for (const target of targets) {
    const isStdin = target === '-';
    let text;
    try {
      text = fs.readFileSync(isStdin ? 0 : target, 'utf8');
    } catch (err) {
      process.stderr.write(`dew fmt: ${target}: ${err.message}\n`);
      exitCode = 2;
      continue;
    }
    const res = await formatSource(text, { indentWidth });
    if (isStdin || toStdout) {
      process.stdout.write(res.bytes);
      if (isStdin && checkOnly && res.changed && exitCode === 0) exitCode = 1;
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

async function runCompile(args, { checkOnly = false, dumpIr = false } = {}) {
  if (args.includes('-h') || args.includes('--help')) {
    if (dumpIr) {
      process.stdout.write('usage: dew dump ir [OPTIONS...] [FILES...]\n');
    } else if (checkOnly) {
      process.stdout.write('usage: dew check [OPTIONS...] [FILES...]\n');
    } else {
      process.stdout.write('usage: dew compile [OPTIONS...] [-o OUTPUT] [FILES...]\n');
    }
    return 0;
  }

  const { outPath, compilerArgs, files, hasSourceFiles } = parseCompilerCliArgs(args, {
    allowOutput: !checkOnly,
  });
  if (dumpIr && !compilerArgs.includes('--dump-ir')) {
    compilerArgs.unshift('--dump-ir');
  }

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

  if (res.stderr) process.stderr.write(res.stderr);
  if (res.exitCode !== 0) return res.exitCode;

  if (!checkOnly) {
    if (outPath) {
      const resolvedOut = path.resolve(outPath);
      fs.mkdirSync(path.dirname(resolvedOut), { recursive: true });
      fs.writeFileSync(resolvedOut, res.artifact);
    } else if (res.artifact.length > 0) {
      process.stdout.write(res.artifact);
    }
  }
  return 0;
}

async function main() {
  const args = process.argv.slice(2);
  if (args.length === 0) {
    printUsage();
    return 0;
  }

  const [cmd, ...rest] = args;
  switch (cmd) {
    case '-h':
    case '--help':
    case 'help':
      printUsage();
      return 0;
    case '-V':
    case '--version':
    case 'version':
      process.stdout.write(`dewdrop ${VERSION} (self-hosted Wasm)\n`);
      return 0;
    case 'compile':
      return runCompile(rest);
    case 'check':
      return runCompile(rest, { checkOnly: true });
    case 'fmt':
      return runFmt(rest);
    case 'dump':
      if (rest[0] === 'ir') {
        return runCompile(rest.slice(1), { dumpIr: true });
      }
      process.stderr.write('usage: dew dump ir [OPTIONS...] [FILES...]\n');
      return 2;
    case 'build':
    case 'run':
    case 'test':
    case 'bench':
    case 'debug':
    case 'pkg':
      process.stderr.write(
        `dew ${cmd}: requires the native Dewdrop toolchain.\n` +
          'Install native binaries from GitHub Releases:\n' +
          '  Linux / macOS: curl -fsSL https://raw.githubusercontent.com/jtenner/dewdrop/master/scripts/install.sh | sh\n' +
          '  Windows:       irm https://raw.githubusercontent.com/jtenner/dewdrop/master/scripts/install.ps1 | iex\n' +
          'Or use `dew compile` / `dewdrop` in @dewdrop/cli to emit Wasm or native object files.\n',
      );
      return 2;
    default:
      process.stderr.write(`dew: unknown command '${cmd}' (run 'dew --help' for usage)\n`);
      return 2;
  }
}

main()
  .then((code) => process.exit(code))
  .catch((err) => {
    process.stderr.write(`dew: ${err.message}\n`);
    process.exit(2);
  });
