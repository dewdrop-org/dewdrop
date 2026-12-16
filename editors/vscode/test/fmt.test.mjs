#!/usr/bin/env node
import assert from 'node:assert/strict';
import { execFileSync, spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { applyFormatPlan, loadDewEngine } from '../server/lsp.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../../..');
const NATIVE_FMT = path.resolve(REPO_ROOT, 'build/dewfmt');
const DEW_CLI = path.resolve(REPO_ROOT, 'build/dew');
const SERVER_PATH = path.resolve(__dirname, '../server/lsp.mjs');
const WASM_FMT_CLI = path.resolve(__dirname, '../server/fmt-cli.mjs');
const MODULE_PATH = path.resolve(REPO_ROOT, 'build/language-service/dew-language.mjs');

function nonWsTokens(src) {
  // Simple token stream extractor (ignoring whitespace and trailing spaces on comments)
  const out = [];
  let i = 0;
  const n = src.length;
  while (i < n) {
    const ch = src[i];
    if (ch === ' ' || ch === '\t' || ch === '\r' || ch === '\n') { i += 1; continue; }
    if (ch === '/' && src[i + 1] === '/') {
      const s = i;
      i += 2;
      while (i < n && src[i] !== '\n' && src[i] !== '\r') i += 1;
      out.push(src.slice(s, i).replace(/[ \t]+$/, ''));
      continue;
    }
    if (ch === '/' && src[i + 1] === '*') {
      const s = i;
      i += 2;
      while (i + 1 < n && !(src[i] === '*' && src[i + 1] === '/')) i += 1;
      i = i + 1 < n ? i + 2 : n;
      out.push(src.slice(s, i));
      continue;
    }
    if (ch === '"' || (ch === 'b' && src[i + 1] === '"')) {
      const s = i;
      i += ch === 'b' ? 2 : 1;
      while (i < n && src[i] !== '\n' && src[i] !== '\r') {
        if (src[i] === '\\') { i += 2; continue; }
        if (src[i] === '"') { i += 1; break; }
        i += 1;
      }
      out.push(src.slice(s, i));
      continue;
    }
    if (/[0-9]/.test(ch)) {
      const s = i;
      while (i < n && /[0-9_]/.test(src[i])) i += 1;
      if (src[i] === '.' && /[0-9]/.test(src[i + 1] || '')) {
        i += 1;
        while (i < n && /[0-9_]/.test(src[i])) i += 1;
      }
      if (src[i] === 'e' || src[i] === 'E') {
        i += 1;
        if (src[i] === '+' || src[i] === '-') i += 1;
      }
      while (i < n && /[A-Za-z0-9_]/.test(src[i])) i += 1;
      out.push(src.slice(s, i));
      continue;
    }
    if (/[A-Za-z_#]/.test(ch)) {
      const s = i;
      i += 1;
      while (i < n && /[A-Za-z0-9_]/.test(src[i])) i += 1;
      out.push(src.slice(s, i));
      continue;
    }
    if (src.startsWith('...', i)) { out.push('...'); i += 3; continue; }
    if (/^(->|=>|==|!=|<=|>=|<<|>>|::|&&|\|\||\*\*)/.test(src.slice(i, i + 2))) {
      out.push(src.slice(i, i + 2));
      i += 2;
      continue;
    }
    out.push(ch);
    i += 1;
  }
  return out;
}

function formatWasm(dew, text, indent = 4) {
  return applyFormatPlan(text, dew.format_plan(text, indent));
}

function formatNative(text, indent = 4) {
  const maxBuffer = Math.max(16 * 1024 * 1024, Buffer.byteLength(text, 'utf8') * 4);
  const res = spawnSync(NATIVE_FMT, ['--indent', String(indent)], {
    input: text,
    encoding: 'utf8',
    maxBuffer,
  });
  assert.equal(res.status, 0, `native dewfmt failed: ${res.error?.message || res.stderr}`);
  return res.stdout;
}

async function testRulesAndParity(dew) {
  const cases = [
    [
      'struct, operators, unary, generics, shifts, calls, inline comments',
      'struct   Point{\r\nx:I32   \r\n   y :   I32\r\n}\r\n\r\n\r\n' +
        'pub fn  demo<T>(a:&Array<U32>,b:I32)->I32{   // head\r\n' +
        'let p=Point::{x:-1;y:b+2};  \r\n' +
        'let r=&a[0];\r\n' +
        'let sh=(b>>2)&(3-1);\r\n' +
        'if !false&&(p.x<b||p.y>0){\r\n' +
        'return p.x+sh;\r\n' +
        '}else{\r\n' +
        'return 0;\r\n' +
        '}\r\n' +
        '}\r\n',
      'struct Point {\n' +
        '    x: I32\n' +
        '    y: I32\n' +
        '}\n\n' +
        'pub fn demo<T>(a: &Array<U32>, b: I32) -> I32 { // head\n' +
        '    let p = Point::{ x: -1; y: b + 2 };\n' +
        '    let r = &a[0];\n' +
        '    let sh = (b >> 2) & (3 - 1);\n' +
        '    if !false && (p.x < b || p.y > 0) {\n' +
        '        return p.x + sh;\n' +
        '    } else {\n' +
        '        return 0;\n' +
        '    }\n' +
        '}\n',
    ],
    [
      'guard header formatting with parens, panic, and return',
      'fn safe_div(a:U32,b:U32)->U32{\nguard(b==0)panic\nguard a==0 return 0\na/b\n}\n',
      'fn safe_div(a: U32, b: U32) -> U32 {\n    guard (b == 0) panic\n    guard a == 0 return 0\n    a / b\n}\n',
    ],
    [
      'single-line fn, empty braces, turbofish, #feature, #locality, byte strings',
      '#feature ( mode == "fast" )\n' +
        '#locality ( "hot_parse" )\n' +
        'fn  one ( ) -> U32 {  1 }\n' +
        'fn empty()->Unit{}\n' +
        'fn cast(v:V128)->U32{let w=reinterpret::<U32x4>(v);let s=b"hi\\x00";let c:U8=b\'a\';let nl=b\'\\n\';w[0]}\n',
      '#feature(mode == "fast")\n' +
        '#locality("hot_parse")\n' +
        'fn one() -> U32 { 1 }\n' +
        'fn empty() -> Unit {}\n' +
        'fn cast(v: V128) -> U32 { let w = reinterpret::<U32x4>(v); let s = b"hi\\x00"; let c: U8 = b\'a\'; let nl = b\'\\n\'; w[0] }\n',
    ],
    [
      'multiline continuation operators and nested multiline calls',
      'fn check(a: U32, b: U32) -> Bool {\n' +
        'if a == 1 ||\n' +
        'b == 2 ||\n' +
        'a + b == 3 {\n' +
        'let x = outer(inner(\n' +
        '1,\n' +
        '2\n' +
        '));\n' +
        'return true;\n' +
        '}\n' +
        'false\n' +
        '}\n',
      'fn check(a: U32, b: U32) -> Bool {\n' +
        '    if a == 1 ||\n' +
        '        b == 2 ||\n' +
        '        a + b == 3 {\n' +
        '        let x = outer(inner(\n' +
        '            1,\n' +
        '            2\n' +
        '        ));\n' +
        '        return true;\n' +
        '    }\n' +
        '    false\n' +
        '}\n',
    ],
    [
      'multiline leading-dot method chains',
      'fn chain(v: Vec2) -> U32 {\n' +
        'let x = v\n' +
        '.translate(1, 2)\n' +
        '.manhattan()\n' +
        '.identity::<U32>()\n' +
        'x\n' +
        '}\n',
      'fn chain(v: Vec2) -> U32 {\n' +
        '    let x = v\n' +
        '        .translate(1, 2)\n' +
        '        .manhattan()\n' +
        '        .identity::<U32>()\n' +
        '    x\n' +
        '}\n',
    ],
    [
      'type-namespaced functions and generic method syntax',
      'pub fn   Array::push < t > ( val : & Array < t > , a : t ) -> U32 {\n' +
        'let n = Array::push :: < U32 > ( & arry , a );\n' +
        'arry.push( a )\n' +
        '}\n',
      'pub fn Array::push<t>(val: &Array<t>, a: t) -> U32 {\n' +
        '    let n = Array::push::<U32>(&arry, a);\n' +
        '    arry.push(a)\n' +
        '}\n',
    ],
    [
      'fixed arrays in generics and block comments before binary operators',
      'pub fn f(a: Array<[U32; 4]>, b: Option<Array<[U32; 4]>>, v: U32x4) -> U32 {\n' +
        'let arr = reinterpret::<[U32; 4]>(v);\n' +
        'let m = arr[0] /* low byte */ & 0xff;\n' +
        'let d = m /* delta */ - 1;\n' +
        'd\n' +
        '}\n',
      'pub fn f(a: Array<[U32; 4]>, b: Option<Array<[U32; 4]>>, v: U32x4) -> U32 {\n' +
        '    let arr = reinterpret::<[U32; 4]>(v);\n' +
        '    let m = arr[0] /* low byte */ & 0xff;\n' +
        '    let d = m /* delta */ - 1;\n' +
        '    d\n' +
        '}\n',
    ],
    [
      'file-private local declarations and identifier preservation',
      'local   const   MASK : U32 = 0xFF\n' +
        'local  struct  Scratch { x : U32 }\n' +
        'local  enum  Mode { A ; B( U32 ) }\n' +
        'local  type  Word = U32\n' +
        'local  fn  helper( local : Array<U32> ) -> U32 {\n' +
        'local[0] - 1\n' +
        '}\n',
      'local const MASK: U32 = 0xFF\n' +
        'local struct Scratch { x: U32 }\n' +
        'local enum Mode { A; B(U32) }\n' +
        'local type Word = U32\n' +
        'local fn helper(local: Array<U32>) -> U32 {\n' +
        '    local[0] - 1\n' +
        '}\n',
    ],
    [
      'unary &T reference type shorthand formatting',
      'type   Words = &  Array < U32 >\n' +
        'enum  MaybeRef { None ; Elem( & U32 ) ; View( & Array < U32 > ) }\n' +
        'pub fn  Array::add < t > ( val : & Array < t > , x : t ) -> & t {\n' +
        'let r : & U32 = & val[0];\n' +
        'let arr : Array < & U32 > = [r];\n' +
        'let opt : Option < & Array < U32 > > = Option :: < & Array < U32 > > :: Some( val );\n' +
        'let mask = if true { 1u32 } else { 2u32 } & 0xffu32;\n' +
        '& val[0]\n' +
        '}\n',
      'type Words = &Array<U32>\n' +
        'enum MaybeRef { None; Elem(&U32); View(&Array<U32>) }\n' +
        'pub fn Array::add<t>(val: &Array<t>, x: t) -> &t {\n' +
        '    let r: &U32 = &val[0];\n' +
        '    let arr: Array<&U32> = [r];\n' +
        '    let opt: Option<&Array<U32>> = Option::<&Array<U32>>::Some(val);\n' +
        '    let mask = if true { 1u32 } else { 2u32 } & 0xffu32;\n' +
        '    &val[0]\n' +
        '}\n',
    ],
    [
      'PascalCase and SCREAMING_SNAKE_CASE const comparisons vs generic type args',
      'const   Max : U32 = 10\n' +
        'const   MAX : U32 = 10\n' +
        'type   Boxed = IO < U32 >\n' +
        'pub fn cmp_const(n: U32, m: U32) -> U32 {\n' +
        'if Max<n&&m>0{\n' +
        'let a=MAX<n&&m>0;\n' +
        'let b=foo(Max<n,m>0);\n' +
        'let c=bar(Max<n,m>(n+1));\n' +
        'return 1u32;\n' +
        '}\n' +
        '0u32\n' +
        '}\n',
      'const Max: U32 = 10\n' +
        'const MAX: U32 = 10\n' +
        'type Boxed = IO<U32>\n' +
        'pub fn cmp_const(n: U32, m: U32) -> U32 {\n' +
        '    if Max < n && m > 0 {\n' +
        '        let a = MAX < n && m > 0;\n' +
        '        let b = foo(Max < n, m > 0);\n' +
        '        let c = bar(Max < n, m > (n + 1));\n' +
        '        return 1u32;\n' +
        '    }\n' +
        '    0u32\n' +
        '}\n',
    ],
    [
      'as, spawn, join, test, bench keywords and member/user call preservation',
      'fn worker(x: U32) -> U32 { x + 1 }\n' +
        'fn join(x: U32) -> U32 { x + 2 }\n' +
        'test   "kw_spacing"{\n' +
        'let h = spawn worker(1);\n' +
        'let v = join h + join(2);\n' +
        'let y = v as(U32);\n' +
        'let p = Path::join(a, b);\n' +
        'let ok = bits.test(3);\n' +
        'assert(y > 0 && p > 0 && ok);\n' +
        '}\n' +
        'bench  "kw_bench"{\n' +
        'worker(1)\n' +
        '}\n',
      'fn worker(x: U32) -> U32 { x + 1 }\n' +
        'fn join(x: U32) -> U32 { x + 2 }\n' +
        'test "kw_spacing" {\n' +
        '    let h = spawn worker(1);\n' +
        '    let v = join h + join(2);\n' +
        '    let y = v as (U32);\n' +
        '    let p = Path::join(a, b);\n' +
        '    let ok = bits.test(3);\n' +
        '    assert(y > 0 && p > 0 && ok);\n' +
        '}\n' +
        'bench "kw_bench" {\n' +
        '    worker(1)\n' +
        '}\n',
    ],
  ];

  for (const [label, input, expected] of cases) {
    const w = formatWasm(dew, input, 4);
    assert.equal(w.text, expected, `Wasm formatting mismatch for ${label}`);
    assert.equal(w.changed, true);
    // Already-formatted zero-copy fast path
    const ops2 = dew.format_plan(expected, 4);
    assert.deepEqual(ops2, [0, Buffer.byteLength(expected, 'utf8')], `Expected zero-copy 2-word plan for already-formatted ${label}`);
    // Exact parity with native zero-libc binary
    const nat = formatNative(input, 4);
    assert.equal(nat, expected, `Native dewfmt mismatch for ${label}`);
  }

  // Indent width 2
  const w2 = formatWasm(dew, 'fn a() -> U32 {\n1\n}\n', 2);
  assert.equal(w2.text, 'fn a() -> U32 {\n  1\n}\n');
  assert.equal(formatNative('fn a() -> U32 {\n1\n}\n', 2), w2.text);
  console.log('  canonical rules, zero-copy fast path, and native/Wasm parity passed');
}

async function testAllRepoFiles(dew) {
  const list = execFileSync('git', ['ls-files', '*.dew', '*.dw'], { cwd: REPO_ROOT, encoding: 'utf8' })
    .split('\n')
    .filter(Boolean);
  assert.ok(list.length >= 200, `Expected >=200 tracked .dew/.dw files, got ${list.length}`);

  let totalBytes = 0;
  for (const rel of list) {
    const src = fs.readFileSync(path.join(REPO_ROOT, rel), 'utf8');
    totalBytes += Buffer.byteLength(src, 'utf8');
    const first = formatWasm(dew, src, 4);
    const second = formatWasm(dew, first.text, 4);
    assert.equal(second.text, first.text, `Formatter is not idempotent on ${rel}`);
    assert.equal(second.changed, false, `Second pass reported changed=true on ${rel}`);
    assert.deepEqual(
      nonWsTokens(first.text),
      nonWsTokens(src),
      `Formatter altered non-whitespace tokens on ${rel}`,
    );
    const nat = formatNative(src, 4);
    assert.equal(nat, first.text, `Native/Wasm formatter mismatch on ${rel}`);
  }
  console.log(`  227-file corpus check passed (${list.length} files, ${(totalBytes / 1024).toFixed(1)} KiB: 100% token-preserving, idempotent, native==Wasm)`);
}

function testCli() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dewfmt-cli-'));
  try {
    const f = path.join(tmpDir, 'messy.dew');
    const messy = 'pub fn   main()->U32{\nlet x=1+2;\nx\n}\n';
    const clean = 'pub fn main() -> U32 {\n    let x = 1 + 2;\n    x\n}\n';
    fs.writeFileSync(f, messy, 'utf8');

    // --check on messy file exits 1 and prints filename
    const chk1 = spawnSync(DEW_CLI, ['fmt', '--check', f], { encoding: 'utf8' });
    assert.equal(chk1.status, 1);
    assert.equal(chk1.stdout.trim(), f);
    assert.equal(fs.readFileSync(f, 'utf8'), messy, '--check must not modify file');

    // --stdout prints formatted without modifying file
    const out1 = spawnSync(DEW_CLI, ['fmt', '--stdout', f], { encoding: 'utf8' });
    assert.equal(out1.status, 0);
    assert.equal(out1.stdout, clean);
    assert.equal(fs.readFileSync(f, 'utf8'), messy, '--stdout must not modify file');

    // In-place format
    const wr = spawnSync(DEW_CLI, ['fmt', f], { encoding: 'utf8' });
    assert.equal(wr.status, 0);
    assert.equal(fs.readFileSync(f, 'utf8'), clean);

    // --check on clean file exits 0 with empty stdout
    const chk2 = spawnSync(DEW_CLI, ['fmt', '--check', f], { encoding: 'utf8' });
    assert.equal(chk2.status, 0);
    assert.equal(chk2.stdout, '');

    // Stdin -> stdout
    const piped = spawnSync(DEW_CLI, ['fmt'], { input: messy, encoding: 'utf8' });
    assert.equal(piped.status, 0);
    assert.equal(piped.stdout, clean);

    // Invalid or missing indentation values and unknown flags are usage errors in both CLI implementations.
    for (const cli of [[NATIVE_FMT], [process.execPath, WASM_FMT_CLI]]) {
      for (const args of [['--indent'], ['--indent', '0'], ['--indent', '9'], ['--indent', '2.5'], ['--indent', 'nope'], ['--unknown-flag'], ['-x']]) {
        const invalid = spawnSync(cli[0], [...cli.slice(1), ...args], { input: messy, encoding: 'utf8' });
        assert.equal(invalid.status, 2, `${cli.join(' ')} ${args.join(' ')} must reject invalid args`);
      }
    }

    // --check combined with --stdout on file args must still exit 1 on unformatted files and 0 on clean files.
    const messyCopy = path.join(tmpDir, 'messy_copy.dew');
    fs.writeFileSync(messyCopy, messy, 'utf8');
    const chkOutMessy = spawnSync(process.execPath, [WASM_FMT_CLI, '--check', '--stdout', messyCopy], { encoding: 'utf8' });
    assert.equal(chkOutMessy.status, 1, 'fmt-cli.mjs --check --stdout on messy file must exit 1');
    assert.equal(chkOutMessy.stdout, clean);
    assert.equal(fs.readFileSync(messyCopy, 'utf8'), messy, '--check --stdout must not modify file');
    const chkOutClean = spawnSync(process.execPath, [WASM_FMT_CLI, '--check', '--stdout', f], { encoding: 'utf8' });
    assert.equal(chkOutClean.status, 0, 'fmt-cli.mjs --check --stdout on clean file must exit 0');
    assert.equal(chkOutClean.stdout, clean);

    console.log('  ./dew fmt CLI (--check, --stdout, in-place, stdin) passed');
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testLspFormatting() {
  const child = spawn(process.execPath, [SERVER_PATH], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
  });
  let buf = Buffer.alloc(0);
  const pending = new Map();
  let nextId = 1;
  child.stdout.on('data', (chunk) => {
    buf = Buffer.concat([buf, chunk]);
    for (;;) {
      const idx = buf.indexOf('\r\n\r\n');
      if (idx < 0) break;
      const m = /Content-Length:\s*(\d+)/i.exec(buf.subarray(0, idx).toString('ascii'));
      const len = Number(m[1]);
      if (buf.length < idx + 4 + len) break;
      const msg = JSON.parse(buf.subarray(idx + 4, idx + 4 + len).toString('utf8'));
      buf = buf.subarray(idx + 4 + len);
      if (msg.id !== undefined && pending.has(msg.id)) {
        const p = pending.get(msg.id);
        pending.delete(msg.id);
        p(msg.result);
      }
    }
  });
  const send = (msg) => {
    const body = Buffer.from(JSON.stringify(msg), 'utf8');
    child.stdin.write(`Content-Length: ${body.length}\r\n\r\n`);
    child.stdin.write(body);
  };
  const req = (method, params) => new Promise((resolve) => {
    const id = nextId++;
    pending.set(id, resolve);
    send({ jsonrpc: '2.0', id, method, params });
  });

  try {
    const init = await req('initialize', { processId: process.pid, rootUri: null, capabilities: {} });
    assert.equal(init.capabilities.documentFormattingProvider, true);
    send({ jsonrpc: '2.0', method: 'initialized', params: {} });

    const uri = 'untitled:fmt-test.dew';
    const messy = 'fn   hi(x:I32)->I32{\nx+1\n}\n';
    const clean = 'fn hi(x: I32) -> I32 {\n    x + 1\n}\n';
    send({ jsonrpc: '2.0', method: 'textDocument/didOpen', params: { textDocument: { uri, languageId: 'dew', version: 1, text: messy } } });

    const edits = await req('textDocument/formatting', {
      textDocument: { uri },
      options: { tabSize: 4, insertSpaces: true },
    });
    assert.equal(edits.length, 1);
    assert.equal(edits[0].newText, clean);

    // Apply formatted text -> second formatting request returns [] (no-op)
    send({ jsonrpc: '2.0', method: 'textDocument/didChange', params: { textDocument: { uri, version: 2 }, contentChanges: [{ text: clean }] } });
    const edits2 = await req('textDocument/formatting', {
      textDocument: { uri },
      options: { tabSize: 4, insertSpaces: true },
    });
    assert.deepEqual(edits2, []);

    await req('shutdown', null);
    send({ jsonrpc: '2.0', method: 'exit', params: null });
    await new Promise((r) => child.once('exit', r));
    console.log('  LSP textDocument/formatting passed');
  } finally {
    if (child.exitCode === null) child.kill();
  }
}

async function main() {
  const dew = await loadDewEngine(MODULE_PATH);
  await testRulesAndParity(dew);
  await testAllRepoFiles(dew);
  testCli();
  await testLspFormatting();
  console.log('DEW FORMATTER TESTS PASSED');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
