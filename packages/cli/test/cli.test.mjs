import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import {
  VERSION,
  compile,
  formatSource,
  loadDebuggerEngine,
  loadLanguageEngine,
} from '../src/index.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const pkgRoot = path.resolve(__dirname, '..');
const dewBin = path.join(pkgRoot, 'bin', 'dew.mjs');
const dewdropBin = path.join(pkgRoot, 'bin', 'dewdrop.mjs');

test('ESM compile() compiles Dew to wasm32-wasi and native x86_64 ELF', async () => {
  const source = 'pub fn main() -> U32 { 42 }\n';

  const wasmRes = await compile({
    args: ['-Dtarget=wasm32-wasi', 'main.dew'],
    files: { 'main.dew': source },
  });
  assert.equal(wasmRes.exitCode, 0, wasmRes.stderr);
  assert.equal(wasmRes.diagnostics.length, 0);
  assert.deepEqual([...wasmRes.artifact.subarray(0, 4)], [0x00, 0x61, 0x73, 0x6d]);

  const elfRes = await compile({
    args: ['-Dtarget=x86_64', '-Dos=linux', 'main.dew'],
    files: { 'main.dew': source },
  });
  assert.equal(elfRes.exitCode, 0, elfRes.stderr);
  assert.deepEqual([...elfRes.artifact.subarray(0, 4)], [0x7f, 0x45, 0x4c, 0x46]);
});

test('ESM compile() supports stdin and reports structured diagnostics on error', async () => {
  const ok = await compile({
    args: ['-Dtarget=wasm32-wasi'],
    stdin: 'pub fn main() -> U32 { 7 }\n',
  });
  assert.equal(ok.exitCode, 0, ok.stderr);
  assert.deepEqual([...ok.artifact.subarray(0, 4)], [0x00, 0x61, 0x73, 0x6d]);

  const bad = await compile({
    args: ['-Dtarget=wasm32-wasi', 'broken.dew'],
    files: { 'broken.dew': 'pub fn main() -> U32 { true }\n' },
  });
  assert.notEqual(bad.exitCode, 0);
  assert.ok(bad.stderr.length > 0);
  assert.ok(bad.diagnostics.length > 0);
  assert.equal(bad.diagnostics[0].severity, 'error');
});

test('ESM formatSource() and loadLanguageEngine() format Dew code idempotently', async () => {
  const ugly = 'pub fn main()->U32 {42}\n';
  const first = await formatSource(ugly);
  assert.equal(first.changed, true);
  assert.ok(first.text.includes('pub fn main() -> U32'));

  const second = await formatSource(first.text);
  assert.equal(second.changed, false);
  assert.equal(second.text, first.text);

  const engine = await loadLanguageEngine();
  assert.equal(typeof engine.format_plan, 'function');
});

test('ESM loadDebuggerEngine() loads dewbug.wasm core', async () => {
  const dbg = await loadDebuggerEngine();
  assert.equal(typeof dbg.dewbug_fnv1a64, 'function');
});

test('CLI binaries dew and dewdrop work end-to-end', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dewdrop-npm-cli-'));
  try {
    const src = path.join(tmp, 'hello.dew');
    const outWasm = path.join(tmp, 'hello.wasm');
    fs.writeFileSync(src, 'pub fn main()->U32 {42}\n', 'utf8');

    const ver = execFileSync(process.execPath, [dewBin, '--version'], { encoding: 'utf8' });
    assert.ok(ver.includes(VERSION), ver);

    const help = execFileSync(process.execPath, [dewBin, '--help'], { encoding: 'utf8' });
    assert.ok(help.includes('usage: dew'), help);

    // Format in place, then verify --check passes
    execFileSync(process.execPath, [dewBin, 'fmt', src], { cwd: tmp });
    execFileSync(process.execPath, [dewBin, 'fmt', '--check', src], { cwd: tmp });

    // Check and compile via `dew`
    execFileSync(process.execPath, [dewBin, 'check', src], { cwd: tmp });
    execFileSync(process.execPath, [dewBin, 'compile', '--target', 'wasm-wasi', '-o', outWasm, src], {
      cwd: tmp,
    });
    const wasmBytes = fs.readFileSync(outWasm);
    assert.deepEqual([...wasmBytes.subarray(0, 4)], [0x00, 0x61, 0x73, 0x6d]);

    // Dump SSA IR via `dew dump ir`
    const ir = execFileSync(process.execPath, [dewBin, 'dump', 'ir', src], {
      cwd: tmp,
      encoding: 'utf8',
    });
    assert.ok(ir.includes('main'), ir);

    // Direct `dewdrop` invocation with piped stdin (including separate-valued options)
    const piped = execFileSync(
      process.execPath,
      [dewdropBin, '-D', 'target=wasm32-wasi', '--opt', 'debug', '--debug-info', 'line'],
      { input: 'pub fn main() -> U32 { 99 }\n' },
    );
    assert.deepEqual([...piped.subarray(0, 4)], [0x00, 0x61, 0x73, 0x6d]);

    // `dew compile` with piped stdin and separate-valued options on native x86_64
    const pipedDew = execFileSync(
      process.execPath,
      [dewBin, 'compile', '--target', 'x86_64', '--os', 'linux', '--opt', 'release', '--debug-info', 'full'],
      { input: 'pub fn main() -> U32 { 101 }\n' },
    );
    assert.deepEqual([...pipedDew.subarray(0, 4)], [0x7f, 0x45, 0x4c, 0x46]);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
