#!/usr/bin/env node
/**
 * Direct WebAssembly CLI for the self-hosted Dewdrop compiler (`dewdrop.wasm`).
 *
 * Usage:
 *   dewdrop [COMPILER_OPTIONS...] [-o OUTPUT] [FILES...]
 */

import fs from 'node:fs';
import path from 'node:path';
import { parseCompilerCliArgs } from '../src/compiler.mjs';
import { VERSION, compile } from '../src/index.mjs';

function printHelp() {
  process.stdout.write(
    `dewdrop ${VERSION} (self-hosted Wasm)\n\n` +
      'Usage:\n' +
      '  dewdrop [OPTIONS...] [-o OUTPUT] [FILES...]\n\n' +
      'Options:\n' +
      '  --target TARGET       Select compilation target (wasm32-wasi, wasm32-js, x86_64, aarch64, riscv64)\n' +
      '  --os OS               Select target operating system (linux, macos, windows, wasi, facet, js, none)\n' +
      '  --profile PROFILE     Runtime capacity/compilation profile (checked, compact, large, kernel)\n' +
      '  -Fname[=value]        Define a compile-time #feature flag (bare -Fname sets true)\n' +
      '  -Dname[=value]        Define a compile-time global const binding\n' +
      '  --opt MODE            Optimization level: release | debug\n' +
      '  --debug-info MODE     Debug info level: none | line | full\n' +
      '  --dump-ir             Disassemble the SSA IR tape instead of emitting code\n' +
      '  --time-passes         Print per-phase compilation timings to stderr\n' +
      '  -o, --output PATH     Write compiled output to PATH (default: stdout)\n' +
      '  -V, --version         Print version information\n' +
      '  -h, --help            Show this help message\n',
  );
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

  const { outPath, compilerArgs, files, hasSourceFiles } = parseCompilerCliArgs(cliArgs, {
    allowOutput: true,
  });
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
