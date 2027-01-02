import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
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
  pathsReferToSameFile,
} from '../src/index.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const pkgRoot = path.resolve(__dirname, '..');
const dewBin = path.join(pkgRoot, 'bin', 'dew.mjs');
const dewdropBin = path.join(pkgRoot, 'bin', 'dewdrop.mjs');

test('ESM compile() compiles Dew to wasm32-wasi and native x86_64 ELF', async () => {
  const source = 'pub fn main() -> U32 { 42 }\n';

  const wasmRes = await compile({
    args: ['--target=wasm32-wasi', 'main.dew'],
    files: { 'main.dew': source },
  });
  assert.equal(wasmRes.exitCode, 0, wasmRes.stderr);
  assert.equal(wasmRes.diagnostics.length, 0);
  assert.deepEqual([...wasmRes.artifact.subarray(0, 4)], [0x00, 0x61, 0x73, 0x6d]);

  const elfRes = await compile({
    args: ['--target=x86_64', '--os=linux', 'main.dew'],
    files: { 'main.dew': source },
  });
  assert.equal(elfRes.exitCode, 0, elfRes.stderr);
  assert.deepEqual([...elfRes.artifact.subarray(0, 4)], [0x7f, 0x45, 0x4c, 0x46]);
});

test('ESM compile() supports stdin and reports structured diagnostics on error', async () => {
  const ok = await compile({
    args: ['--target=wasm32-wasi'],
    stdin: 'pub fn main() -> U32 { 7 }\n',
  });
  assert.equal(ok.exitCode, 0, ok.stderr);
  assert.deepEqual([...ok.artifact.subarray(0, 4)], [0x00, 0x61, 0x73, 0x6d]);

  const bad = await compile({
    args: ['--target=wasm32-wasi', 'broken.dew'],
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
      [dewdropBin, '--target', 'wasm32-wasi', '--opt', 'debug', '--debug-info', 'line'],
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

test('CLI binaries refuse to overwrite source files via -o / --output', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dewdrop-npm-no-overwrite-'));
  try {
    const sourceText =
      'pub fn main() -> U32 {\n    returns(r => r == 42u32)\n    20u32 + 22u32\n}\n';
    const helperText = 'pub fn helper() -> U32 { 22u32 }\n';
    const copyPath = path.join(tmp, 'copy.dew');
    const helperPath = path.join(tmp, 'helper.dew');
    const symPath = path.join(tmp, 'sym.dew');
    const hardPath = path.join(tmp, 'hard.dew');
    const dirA = path.join(tmp, 'a');
    const dirAB = path.join(dirA, 'b');
    const nestedCopyPath = path.join(dirA, 'copy.dew');
    const symDirPath = path.join(tmp, 'symdir');
    fs.mkdirSync(dirAB, { recursive: true });
    fs.writeFileSync(copyPath, sourceText, 'utf8');
    fs.writeFileSync(helperPath, helperText, 'utf8');
    fs.writeFileSync(nestedCopyPath, sourceText, 'utf8');
    let hasSymlink = false;
    try {
      fs.symlinkSync('copy.dew', symPath);
      fs.symlinkSync(path.join('a', 'b'), symDirPath, 'dir');
      hasSymlink = true;
    } catch {
      // Symlinks may require elevated privileges on Windows.
    }
    let hasHardlink = false;
    try {
      fs.linkSync(copyPath, hardPath);
      hasHardlink = true;
    } catch {
      // Ignore if filesystem forbids hardlinks.
    }

    assert.equal(pathsReferToSameFile('copy.dew', 'copy.dew', tmp), true);
    assert.equal(pathsReferToSameFile('./copy.dew', 'copy.dew', tmp), true);
    assert.equal(pathsReferToSameFile('nonexistent/../copy.dew', 'copy.dew', tmp), true);
    assert.equal(pathsReferToSameFile(copyPath, 'copy.dew', tmp), true);
    assert.equal(pathsReferToSameFile('out.wasm', 'copy.dew', tmp), false);
    if (hasSymlink) {
      assert.equal(pathsReferToSameFile('sym.dew', 'copy.dew', tmp), true);
      assert.equal(pathsReferToSameFile('copy.dew', 'sym.dew', tmp), true);
      assert.equal(pathsReferToSameFile('nonexistent/../sym.dew', 'copy.dew', tmp), true);
      if (process.platform !== 'win32') {
        assert.equal(pathsReferToSameFile('symdir/../ghost/../copy.dew', 'a/copy.dew', tmp), true);
        assert.equal(pathsReferToSameFile('ghost/../symdir/../copy.dew', 'a/copy.dew', tmp), true);
        assert.equal(pathsReferToSameFile('symdir/ghost/../../copy.dew', 'a/copy.dew', tmp), true);
        assert.equal(pathsReferToSameFile('symdir/../new.o', 'a/new.o', tmp), true);
        assert.equal(pathsReferToSameFile('symdir/../copy.dew', 'copy.dew', tmp), false);
      }
    }
    if (hasHardlink) {
      assert.equal(pathsReferToSameFile('hard.dew', 'copy.dew', tmp), true);
    }

    const depLeanPath = path.join(tmp, 'Dep.lean');
    const mainLeanPath = path.join(tmp, 'Main.lean');
    const depLeanText = 'def depVal : UInt32 := 42\n';
    const mainLeanText = 'import Dep\ndef main : UInt32 := depVal\n';
    fs.writeFileSync(depLeanPath, depLeanText, 'utf8');
    fs.writeFileSync(mainLeanPath, mainLeanText, 'utf8');

    const rejectCases = [
      [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'copy.dew', 'copy.dew'], copyPath, sourceText],
      [dewBin, ['compile', '--target=wasm32-wasi', '-o', './copy.dew', 'copy.dew'], copyPath, sourceText],
      [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'nonexistent/../copy.dew', 'copy.dew'], copyPath, sourceText],
      [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'copy.dew', 'copy.dew/../copy.dew'], copyPath, sourceText],
      [dewBin, ['compile', '--target=wasm32-wasi', '--output=copy.dew', 'copy.dew'], copyPath, sourceText],
      [dewBin, ['compile', '--target=wasm32-wasi', '--output', copyPath, 'copy.dew'], copyPath, sourceText],
      [dewBin, ['compile', '--target=wasm32-wasi', '--module', 'util', 'helper.dew', '-o', './helper.dew', 'copy.dew'], helperPath, helperText],
      [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'Dep.lean', 'Main.lean'], depLeanPath, depLeanText],
      [dewBin, ['dump', 'ir', '-o', 'copy.dew', 'copy.dew'], copyPath, sourceText],
      [dewBin, ['dump', 'ir', '-o', 'copy.dew', 'copy.dew/../copy.dew'], copyPath, sourceText],
      [dewBin, ['dump', 'ir', '--output=nonexistent/../copy.dew', 'copy.dew'], copyPath, sourceText],
      [dewdropBin, ['--target=wasm32-wasi', '-o', 'copy.dew', 'copy.dew'], copyPath, sourceText],
      [dewdropBin, ['--target=wasm32-wasi', '-o', 'copy.dew', 'copy.dew/../copy.dew'], copyPath, sourceText],
      [dewdropBin, ['--target=wasm32-wasi', '--output=./copy.dew', 'copy.dew'], copyPath, sourceText],
    ];
    if (hasSymlink) {
      rejectCases.push(
        [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'sym.dew', 'copy.dew'], copyPath, sourceText],
        [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'copy.dew', 'sym.dew'], copyPath, sourceText],
        [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'nonexistent/../sym.dew', 'copy.dew'], copyPath, sourceText],
        [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'symdir/../copy.dew', 'copy.dew'], copyPath, sourceText],
        [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'copy.dew', 'symdir/../copy.dew'], copyPath, sourceText],
        [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'symdir/../a/copy.dew', 'a/copy.dew'], nestedCopyPath, sourceText],
      );
    }
    if (hasHardlink) {
      rejectCases.push(
        [dewBin, ['compile', '--target=wasm32-wasi', '-o', 'hard.dew', 'copy.dew'], copyPath, sourceText],
      );
    }

    for (const [bin, args, protectedFile, expectedText] of rejectCases) {
      const res = spawnSync(process.execPath, [bin, ...args], {
        cwd: tmp,
        encoding: 'utf8',
      });
      assert.equal(res.status, 2, `${path.basename(bin)} ${args.join(' ')}: ${res.stderr}`);
      assert.match(res.stderr, /overwrite input file/, res.stderr);
      assert.equal(fs.readFileSync(protectedFile, 'utf8'), expectedText);
      assert.equal(fs.existsSync(path.join(tmp, 'nonexistent')), false);
      assert.equal(fs.existsSync(path.join(tmp, 'ghost')), false);
      assert.equal(fs.existsSync(path.join(dirA, 'ghost')), false);
    }

    // Redirected stdin from copy.dew must not be overwritten by `-o copy.dew`.
    const stdinFd = fs.openSync(copyPath, 'r');
    try {
      const stdinRes = spawnSync(
        process.execPath,
        [dewBin, 'compile', '--target=wasm32-wasi', '-o', 'copy.dew'],
        { cwd: tmp, stdio: [stdinFd, 'pipe', 'pipe'], encoding: 'utf8' },
      );
      assert.equal(stdinRes.status, 2, stdinRes.stderr);
      assert.match(stdinRes.stderr, /overwrite input file/, stdinRes.stderr);
      assert.equal(fs.readFileSync(copyPath, 'utf8'), sourceText);
    } finally {
      fs.closeSync(stdinFd);
    }

    // Valid `-o -` stdout (without creating a literal `-` file), separate-valued `--cpu`,
    // and separate output path continue to work.
    const stdoutWasm = execFileSync(
      process.execPath,
      [dewBin, 'compile', '--target=wasm32-wasi', '-o', '-', 'copy.dew'],
      { cwd: tmp },
    );
    assert.deepEqual([...stdoutWasm.subarray(0, 4)], [0x00, 0x61, 0x73, 0x6d]);
    assert.equal(fs.existsSync(path.join(tmp, '-')), false);
    assert.equal(fs.readFileSync(copyPath, 'utf8'), sourceText);

    const outCpu = path.join(tmp, 'baseline');
    execFileSync(
      process.execPath,
      [dewBin, 'compile', '--target=x86_64', '--os=linux', '--cpu', 'baseline', '-o', outCpu, 'copy.dew'],
      { cwd: tmp },
    );
    assert.deepEqual([...fs.readFileSync(outCpu).subarray(0, 4)], [0x7f, 0x45, 0x4c, 0x46]);

    const outWasm = path.join(tmp, 'out.wasm');
    execFileSync(
      process.execPath,
      [dewBin, 'compile', '--target=wasm32-wasi', '-o', outWasm, 'copy.dew'],
      { cwd: tmp },
    );
    const outBytes = fs.readFileSync(outWasm);
    assert.deepEqual([...outBytes.subarray(0, 4)], [0x00, 0x61, 0x73, 0x6d]);
    assert.equal(fs.readFileSync(copyPath, 'utf8'), sourceText);

    // Distinct resolved output path (`link -> src/sub`, `-o link/../main.dew src/main.dew` writes
    // `<cwd>/main.dew` via path.resolve, not `src/main.dew`) must succeed while real collisions reject.
    if (hasSymlink) {
      const distinctDir = path.join(tmp, 'distinct-link');
      const distinctSrcSub = path.join(distinctDir, 'src', 'sub');
      const distinctMain = path.join(distinctDir, 'src', 'main.dew');
      const distinctOut = path.join(distinctDir, 'main.dew');
      fs.mkdirSync(distinctSrcSub, { recursive: true });
      fs.writeFileSync(distinctMain, sourceText, 'utf8');
      fs.symlinkSync(path.join('src', 'sub'), path.join(distinctDir, 'link'), 'dir');
      fs.symlinkSync('src', path.join(distinctDir, 'sym_src'), 'dir');
      fs.symlinkSync(path.join('src', 'main.dew'), path.join(distinctDir, 'sym_main.dew'));

      const okRes = spawnSync(
        process.execPath,
        [dewBin, 'compile', '--target=wasm32-wasi', '-o', 'link/../main.dew', 'src/main.dew'],
        { cwd: distinctDir, encoding: 'utf8' },
      );
      assert.equal(okRes.status, 0, okRes.stderr);
      assert.deepEqual([...fs.readFileSync(distinctOut).subarray(0, 4)], [0x00, 0x61, 0x73, 0x6d]);
      assert.equal(fs.readFileSync(distinctMain, 'utf8'), sourceText);

      for (const badOut of ['link/../src/main.dew', 'sym_src/main.dew', 'sym_main.dew']) {
        const badRes = spawnSync(
          process.execPath,
          [dewBin, 'compile', '--target=wasm32-wasi', '-o', badOut, 'src/main.dew'],
          { cwd: distinctDir, encoding: 'utf8' },
        );
        assert.equal(badRes.status, 2, `${badOut}: ${badRes.stderr}`);
        assert.match(badRes.stderr, /overwrite input file/, badRes.stderr);
        assert.equal(fs.readFileSync(distinctMain, 'utf8'), sourceText);
      }
    }
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
