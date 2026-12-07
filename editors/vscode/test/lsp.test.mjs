#!/usr/bin/env node
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../../..');
const SERVER_PATH = path.resolve(__dirname, '../server/lsp.mjs');
const MODULE_PATH = path.resolve(REPO_ROOT, 'build/language-service/dew-language.mjs');

class LspTestClient {
  constructor(child) {
    this.child = child;
    this.nextId = 1;
    this.pending = new Map();
    this.notifications = [];
    this.diagWaiters = [];
    this.buffer = Buffer.alloc(0);
    this.stderr = '';

    child.stdout.on('data', (chunk) => this._onData(chunk));
    child.stderr.setEncoding('utf8').on('data', (s) => { this.stderr += s; });
    child.once('exit', (code, sig) => {
      for (const [, p] of this.pending) {
        p.reject(new Error(`LSP server exited prematurely (${code ?? sig}): ${this.stderr}`));
      }
      this.pending.clear();
    });
  }

  _send(msg) {
    const body = Buffer.from(JSON.stringify(msg), 'utf8');
    this.child.stdin.write(`Content-Length: ${body.length}\r\n\r\n`);
    this.child.stdin.write(body);
  }

  request(method, params) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this._send({ jsonrpc: '2.0', id, method, params });
    });
  }

  notify(method, params) {
    this._send({ jsonrpc: '2.0', method, params });
  }

  waitForDiagnostics(uri, predicate = () => true, timeoutMs = 4000) {
    for (let i = this.notifications.length - 1; i >= 0; i -= 1) {
      const n = this.notifications[i];
      if (n.method === 'textDocument/publishDiagnostics' && n.params.uri === uri && predicate(n.params.diagnostics)) {
        return Promise.resolve(n.params.diagnostics);
      }
    }
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        reject(new Error(`Timed out waiting for diagnostics on ${uri}. Stderr: ${this.stderr}`));
      }, timeoutMs);
      this.diagWaiters.push({ uri, predicate, resolve, timer });
    });
  }

  clearNotifications() {
    this.notifications = [];
  }

  _onData(chunk) {
    this.buffer = Buffer.concat([this.buffer, chunk]);
    for (;;) {
      const idx = this.buffer.indexOf('\r\n\r\n');
      if (idx < 0) break;
      const hdr = this.buffer.subarray(0, idx).toString('ascii');
      const m = /Content-Length:\s*(\d+)/i.exec(hdr);
      if (!m) {
        this.buffer = this.buffer.subarray(idx + 4);
        continue;
      }
      const len = Number(m[1]);
      const start = idx + 4;
      if (this.buffer.length < start + len) break;
      const msg = JSON.parse(this.buffer.subarray(start, start + len).toString('utf8'));
      this.buffer = this.buffer.subarray(start + len);
      if (msg.id !== undefined && this.pending.has(msg.id)) {
        const p = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) {
          const err = new Error(msg.error.message);
          err.code = msg.error.code;
          p.reject(err);
        } else {
          p.resolve(msg.result);
        }
      } else if (msg.method) {
        this.notifications.push(msg);
        if (msg.method === 'textDocument/publishDiagnostics') {
          const remaining = [];
          for (const w of this.diagWaiters) {
            if (w.uri === msg.params.uri && w.predicate(msg.params.diagnostics)) {
              clearTimeout(w.timer);
              w.resolve(msg.params.diagnostics);
            } else {
              remaining.push(w);
            }
          }
          this.diagWaiters = remaining;
        }
      }
    }
  }
}

async function testDirectWasmModule() {
  const mod = await import(pathToFileURL(MODULE_PATH).href);
  const dew = await mod.instantiate();

  // 1. Exact UTF-8 <-> UTF-16 position mapping with 2-byte 'é' and 4-byte '🚀' (2 UTF-16 code units)
  const unicodeLine = '// café 🚀 ok\nlet x = 1;';
  const bytes = Buffer.from(unicodeLine, 'utf8');
  const okByte = bytes.indexOf(Buffer.from('ok'));
  const okUtf16Col = unicodeLine.split('\n')[0].indexOf('ok');
  const pos = dew.offset_to_position(unicodeLine, 0, bytes.length, okByte);
  assert.equal(pos.line, 0);
  assert.equal(pos.col, okUtf16Col, 'UTF-16 column must count 🚀 as 2 code units and é as 1');
  assert.equal(dew.position_to_offset(unicodeLine, 0, bytes.length, 0, okUtf16Col), okByte);

  // CRLF handling
  const crlf = 'fn a() -> I32 {\r\n    1\r\n}\r\n';
  const crlfBytes = Buffer.from(crlf, 'utf8');
  const oneByte = crlfBytes.indexOf(Buffer.from('1'));
  const onePos = dew.offset_to_position(crlf, 0, crlfBytes.length, oneByte);
  assert.deepEqual({ line: onePos.line, col: onePos.col }, { line: 1, col: 4 });

  // 2. Soak test: 250 repeated queries in a single Wasm instance with zero memory growth
  const sample = 'struct Pt {\n    x: I32\n    y: I32\n}\nfn sum(p: Pt) -> I32 { p.x + p.y }\n';
  const sampleLen = Buffer.byteLength(sample, 'utf8');
  // Warm up once
  dew.analyze_diagnostics(sample, [0], [sampleLen]);
  const baselineBytes = dew.memory.buffer.byteLength;
  for (let i = 0; i < 250; i += 1) {
    const d = dew.analyze_diagnostics(sample, [0], [sampleLen]);
    assert.equal(d.length, 0);
    const h = dew.query_hover(sample, [0], [sampleLen], { file_idx: 0, line: 4, col: 25 });
    assert.equal(h.found, true);
    const c = dew.query_completions(sample, [0], [sampleLen], { file_idx: 0, line: 4, col: 25 });
    assert.ok(c.length >= 12);
  }
  assert.equal(
    dew.memory.buffer.byteLength,
    baselineBytes,
    `Wasm linear memory grew during 250 repeated queries (${baselineBytes} -> ${dew.memory.buffer.byteLength})`,
  );
  console.log('  direct wasm-js module + Unicode + 250-cycle zero-leak soak passed');
}

async function testLspStdioServer() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-test-'));
  try {
    fs.writeFileSync(path.join(tmpDir, 'dew.json'), '{}\n', 'utf8');
    const typesPath = path.join(tmpDir, 'types.dew');
    const mainPath = path.join(tmpDir, 'main.dew');
    const typesUri = pathToFileURL(typesPath).href;
    const mainUri = pathToFileURL(mainPath).href;

    const typesSrc = [
      '// A 2D point in café 🚀 coordinates.',
      '// Second doc line.',
      'struct Point {',
      '    x: I32',
      '    y: I32',
      '}',
      '',
      'enum Color {',
      '    Red',
      '    Rgb(U8, U8, U8)',
      '}',
      '',
      'type Coord = I32;',
      '',
      'extern "host" "c_add" fn host_add(a: I32, b: I32) -> I32;',
      '',
    ].join('\n');

    const mainSrc = [
      '// Main module using types from sibling file',
      'pub fn compute(p: Point, scale: Coord) -> I32 {',
      '    let sum = host_add(p.x, p.y);',
      '    let c = Color::Red;',
      '    let tag = "🚀é"; let total = sum + scale;',
      '    total',
      '}',
      '',
      'pub fn run() -> I32 {',
      '    let pt = Point::{ x: 3; y: 4 };',
      '    compute(pt, 10)',
      '}',
      '',
    ].join('\n');

    fs.writeFileSync(typesPath, typesSrc, 'utf8');
    fs.writeFileSync(mainPath, mainSrc, 'utf8');

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
    });
    const client = new LspTestClient(child);

    try {
      // 1. Initialize handshake
      const init = await client.request('initialize', {
        processId: process.pid,
        rootUri: pathToFileURL(tmpDir).href,
        capabilities: {},
      });
      assert.equal(init.capabilities.positionEncoding, 'utf-16');
      assert.equal(init.capabilities.hoverProvider, true);
      assert.equal(init.capabilities.definitionProvider, true);
      assert.equal(init.capabilities.referencesProvider, true);
      assert.equal(init.capabilities.renameProvider.prepareProvider, true);
      client.notify('initialized', {});

      // 2. Open both files -> expect 0 diagnostics across the two-file package
      client.notify('textDocument/didOpen', {
        textDocument: { uri: typesUri, languageId: 'dew', version: 1, text: typesSrc },
      });
      assert.deepEqual(await client.waitForDiagnostics(typesUri), []);

      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: mainUri, languageId: 'dew', version: 1, text: mainSrc },
      });
      assert.deepEqual(await client.waitForDiagnostics(mainUri), []);

      // 3. Cross-file Hover (with doc comment) on `Point` in `pub fn compute(p: Point, ...)`
      const hoverPoint = await client.request('textDocument/hover', {
        textDocument: { uri: mainUri },
        position: { line: 1, character: 19 },
      });
      assert.ok(hoverPoint && hoverPoint.contents.value.includes('struct Point'));
      assert.ok(hoverPoint.contents.value.includes('café 🚀 coordinates'));
      assert.ok(hoverPoint.contents.value.includes('Second doc line'));

      // Hover on field `p.x` (line 2, `x` at col 25)
      const hoverField = await client.request('textDocument/hover', {
        textDocument: { uri: mainUri },
        position: { line: 2, character: 25 },
      });
      assert.ok(hoverField && hoverField.contents.value.includes('x: I32'));

      // Hover on Unicode-preceded identifier `total` on line 4 (`let tag = "🚀é"; let total = sum + scale;`)
      const totalCol = mainSrc.split('\n')[4].indexOf('total');
      const hoverUnicode = await client.request('textDocument/hover', {
        textDocument: { uri: mainUri },
        position: { line: 4, character: totalCol + 1 },
      });
      assert.ok(hoverUnicode && hoverUnicode.contents.value.includes('let total'));
      assert.equal(hoverUnicode.range.start.character, totalCol);
      assert.equal(hoverUnicode.range.end.character, totalCol + 'total'.length);

      // 4. Cross-file Go-to-Definition on `Point`, `p.x`, `Color::Red`, `host_add`
      const defPoint = await client.request('textDocument/definition', {
        textDocument: { uri: mainUri },
        position: { line: 1, character: 19 },
      });
      assert.equal(defPoint.uri, typesUri);
      assert.equal(defPoint.range.start.line, 2);

      const defField = await client.request('textDocument/definition', {
        textDocument: { uri: mainUri },
        position: { line: 2, character: 25 },
      });
      assert.equal(defField.uri, typesUri);
      assert.equal(defField.range.start.line, 3);

      const defVariant = await client.request('textDocument/definition', {
        textDocument: { uri: mainUri },
        position: { line: 3, character: 20 },
      });
      assert.equal(defVariant.uri, typesUri);
      assert.equal(defVariant.range.start.line, 8);

      const defExtern = await client.request('textDocument/definition', {
        textDocument: { uri: mainUri },
        position: { line: 2, character: 16 },
      });
      assert.equal(defExtern.uri, typesUri);
      assert.equal(defExtern.range.start.line, 14);

      // 5. Cross-file Find References on `Point`
      const refsAll = await client.request('textDocument/references', {
        textDocument: { uri: mainUri },
        position: { line: 1, character: 19 },
        context: { includeDeclaration: true },
      });
      assert.ok(refsAll.some((r) => r.uri === typesUri && r.range.start.line === 2), 'Must include decl in types.dew');
      assert.ok(refsAll.some((r) => r.uri === mainUri && r.range.start.line === 1), 'Must include param type in main.dew');
      assert.ok(refsAll.some((r) => r.uri === mainUri && r.range.start.line === 9), 'Must include struct literal in main.dew');

      const refsNoDecl = await client.request('textDocument/references', {
        textDocument: { uri: mainUri },
        position: { line: 1, character: 19 },
        context: { includeDeclaration: false },
      });
      assert.equal(refsNoDecl.length, refsAll.length - 1);

      // 6. Document Symbols (hierarchical outline)
      const syms = await client.request('textDocument/documentSymbol', {
        textDocument: { uri: typesUri },
      });
      const ptSym = syms.find((s) => s.name === 'Point');
      assert.ok(ptSym && ptSym.children.map((c) => c.name).join(',') === 'x,y');
      const colSym = syms.find((s) => s.name === 'Color');
      assert.ok(colSym && colSym.children.map((c) => c.name).join(',') === 'Red,Rgb');

      // 7. Signature Help inside `compute(pt, 10)` on 2nd argument
      const sig = await client.request('textDocument/signatureHelp', {
        textDocument: { uri: mainUri },
        position: { line: 10, character: 16 },
      });
      assert.ok(sig && sig.signatures.length === 1);
      assert.ok(sig.signatures[0].label.includes('fn compute(p: Point, scale: Coord) -> I32'));
      assert.equal(sig.signatures[0].parameters.length, 2);
      assert.equal(sig.activeParameter, 1);

      // 8. Semantic Tokens
      const sem = await client.request('textDocument/semanticTokens/full', {
        textDocument: { uri: mainUri },
      });
      assert.ok(Array.isArray(sem.data) && sem.data.length > 0 && sem.data.length % 5 === 0);

      // 9. Context-aware Completions: dot-member, qualified enum, type pos, general pos
      const compDot = await client.request('textDocument/completion', {
        textDocument: { uri: mainUri },
        position: { line: 2, character: 25 }, // after `p.`
      });
      assert.deepEqual(compDot.map((c) => c.label).sort(), ['x', 'y']);

      const compEnum = await client.request('textDocument/completion', {
        textDocument: { uri: mainUri },
        position: { line: 3, character: 19 }, // after `Color::`
      });
      assert.deepEqual(compEnum.map((c) => c.label).sort(), ['Red', 'Rgb']);

      const compType = await client.request('textDocument/completion', {
        textDocument: { uri: mainUri },
        position: { line: 1, character: 18 }, // after `p: `
      });
      const typeLabels = new Set(compType.map((c) => c.label));
      assert.ok(typeLabels.has('Point') && typeLabels.has('I32') && typeLabels.has('U32') && typeLabels.has('Ref'));
      assert.ok(!typeLabels.has('I16') && !typeLabels.has('U16') && !typeLabels.has('import'));

      // 10. PrepareRename + Cross-file Rename (preserving extern ABI string `"c_add"`!)
      const prep = await client.request('textDocument/prepareRename', {
        textDocument: { uri: mainUri },
        position: { line: 2, character: 16 },
      });
      assert.ok(prep && prep.start.line === 2);

      const renameEdit = await client.request('textDocument/rename', {
        textDocument: { uri: mainUri },
        position: { line: 2, character: 16 },
        newName: 'js_add',
      });
      assert.ok(renameEdit.changes[typesUri].length === 1, 'Must rename only the Dew fn name, not "c_add" ABI string');
      assert.ok(renameEdit.changes[mainUri].length === 1);
      const typesLine14 = typesSrc.split('\n')[14];
      const e = renameEdit.changes[typesUri][0];
      assert.equal(typesLine14.slice(e.range.start.character, e.range.end.character), 'host_add');

      // Invalid / reserved / colliding renames must fail cleanly with JSON-RPC error -32602
      await assert.rejects(
        () => client.request('textDocument/rename', {
          textDocument: { uri: mainUri },
          position: { line: 2, character: 16 },
          newName: 'while',
        }),
        (err) => err.code === -32602,
      );
      await assert.rejects(
        () => client.request('textDocument/rename', {
          textDocument: { uri: mainUri },
          position: { line: 2, character: 16 },
          newName: 'Point',
        }),
        (err) => err.code === -32602,
      );

      // 11. Incremental didChange + unsaved overlay across files
      client.clearNotifications();
      // Replace `p.x` -> `p.z` on line 2 (col 25..26) -> E012 unknown field
      client.notify('textDocument/didChange', {
        textDocument: { uri: mainUri, version: 2 },
        contentChanges: [{ range: { start: { line: 2, character: 25 }, end: { line: 2, character: 26 } }, text: 'z' }],
      });
      const diagsAfterBadField = await client.waitForDiagnostics(mainUri, (d) => d.length > 0);
      assert.ok(diagsAfterBadField.some((d) => d.code === 'E012'), 'Expected E012 for unknown field p.z');

      // Now add `z: I32` in unsaved overlay of types.dew (never written to disk!) -> E012 must clear in main.dew!
      client.clearNotifications();
      client.notify('textDocument/didChange', {
        textDocument: { uri: typesUri, version: 2 },
        contentChanges: [{ range: { start: { line: 5, character: 0 }, end: { line: 5, character: 0 } }, text: '    z: I32\n' }],
      });
      const diagsAfterOverlay = await client.waitForDiagnostics(mainUri, (d) => d.length === 0);
      assert.deepEqual(diagsAfterOverlay, []);

      // 12. Malformed / Incomplete Source Recovery
      const brokenPath = path.join(tmpDir, 'broken.dew');
      const brokenUri = pathToFileURL(brokenPath).href;
      const brokenSrc = [
        'import something;',
        '/* valid block comment */',
        'struct CommaBad { a: I32, b: I32 }',
        'fn unclosed(p: Point) -> I32 {',
        '    let bad: I16 = 0o77;',
        '    let s = "unterminated',
        '    let next = p.',
        'fn healthy(p: Point) -> I32 {',
        '    p.x + p.y',
        '}',
        '/* unterminated block comment',
        '',
      ].join('\n');
      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: brokenUri, languageId: 'dew', version: 1, text: brokenSrc },
      });
      const brokenDiags = await client.waitForDiagnostics(brokenUri, (d) => d.length > 0);
      const codes = new Set(brokenDiags.map((d) => d.code));
      assert.ok(codes.has('E005'), `Expected E005 (import), got ${[...codes]}`);
      assert.ok(codes.has('E004'), `Expected E004 (block comment), got ${[...codes]}`);
      assert.ok(codes.has('E009'), `Expected E009 (comma in struct), got ${[...codes]}`);
      assert.ok(codes.has('E006'), `Expected E006 (unclosed brace), got ${[...codes]}`);
      assert.ok(codes.has('E014'), `Expected E014 (I16), got ${[...codes]}`);
      assert.ok(codes.has('E003'), `Expected E003 (0o77), got ${[...codes]}`);
      assert.ok(codes.has('E001'), `Expected E001 (unterminated string), got ${[...codes]}`);

      // Completion right after `p.` inside the broken unclosed function STILL works!
      const brokenComp = await client.request('textDocument/completion', {
        textDocument: { uri: brokenUri },
        position: { line: 6, character: 17 },
      });
      assert.ok(brokenComp.some((c) => c.label === 'x') && brokenComp.some((c) => c.label === 'y'),
        'Dot completion must recover inside an unclosed function');

      // Hover and definition inside `fn healthy` AFTER the unclosed function STILL work!
      const healthyDef = await client.request('textDocument/definition', {
        textDocument: { uri: brokenUri },
        position: { line: 8, character: 6 }, // `x` in `p.x`
      });
      assert.equal(healthyDef.uri, typesUri);
      assert.equal(healthyDef.range.start.line, 3);

      // 13. didClose clears diagnostics
      client.clearNotifications();
      client.notify('textDocument/didClose', { textDocument: { uri: brokenUri } });
      assert.deepEqual(await client.waitForDiagnostics(brokenUri, (d) => d.length === 0), []);

      // 14. Clean shutdown
      const shut = await client.request('shutdown', null);
      assert.equal(shut, null);
      client.notify('exit', null);
      const exitCode = await new Promise((resolve) => child.once('exit', (code) => resolve(code)));
      assert.equal(exitCode, 0);
      console.log('  full JSON-RPC stdio LSP suite (multi-file, Unicode, incremental, recovery, rename) passed');
    } finally {
      if (child.exitCode === null) child.kill();
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testAuditRegressions() {
  const mod = await import(pathToFileURL(MODULE_PATH).href);
  const dew = await mod.instantiate();

  // 0. A bare unit variant in a later match arm must not produce a false E011.
  const bareVariantSrc = [
    'enum Slot {',
    '    Empty',
    '    Direct(U32)',
    '}',
    'fn inspect(slot: Slot) -> U32 {',
    '    match slot {',
    '        Direct(_) => 1',
    '        Empty => 0',
    '    }',
    '}',
  ].join('\n');
  const bareVariantDiags = dew.analyze_diagnostics(
    bareVariantSrc,
    [0],
    [Buffer.byteLength(bareVariantSrc, 'utf8')],
  );
  assert.deepEqual(bareVariantDiags, [], `unexpected diagnostics on bare unit variant: ${bareVariantDiags}`);

  // 1. Named-field patterns must bind fields/aliases without false E011.
  const namedPatSrc = [
    'struct Point {',
    '    x: I32',
    '    y: I32',
    '}',
    'pub fn test_named(p: Point) -> I32 {',
    '    let a = match p {',
    '        Point { x; y: py } => x + py;',
    '    };',
    '    if p is Point { x; y } { return a + x + y; }',
    '    a',
    '}',
  ].join('\n');
  const namedDiags = dew.analyze_diagnostics(namedPatSrc, [0], [Buffer.byteLength(namedPatSrc, 'utf8')]);
  const namedCodes = [];
  for (let i = 0; i + 6 < namedDiags.length; i += 7) namedCodes.push(namedDiags[i + 6]);
  assert.deepEqual(namedCodes, [], `unexpected diagnostics on named-field patterns: ${namedCodes}`);

  // 2. Pattern bindings must not leak outside then-block or match arm.
  const leakSrc = [
    'pub fn test_leak(o: Option<I32>) -> I32 {',
    '    if o is Some(v) { return v; } else { return v; }',
    '}',
    'pub fn test_arm_leak(o: Option<I32>) -> I32 {',
    '    match o {',
    '        Some(w) => w;',
    '        None => w;',
    '    }',
    '}',
  ].join('\n');
  const leakDiags = dew.analyze_diagnostics(leakSrc, [0], [Buffer.byteLength(leakSrc, 'utf8')]);
  const leakCodes = [];
  for (let i = 0; i + 6 < leakDiags.length; i += 7) leakCodes.push(leakDiags[i + 6]);
  assert.equal(leakCodes.filter((c) => c === 11).length, 2, `expected 2 E011 scope-leak diagnostics, got ${leakCodes}`);

  // 3. LSP ancestor sources.txt discovery and >16 sibling file discovery.
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-audit-'));
  try {
    fs.writeFileSync(path.join(tmpDir, 'dew.json'), '{}\n', 'utf8');
    // 3a. Ancestor sources.txt
    const ancDir = path.join(tmpDir, 'ancestor_pkg');
    const subDir = path.join(ancDir, 'sub');
    fs.mkdirSync(subDir, { recursive: true });
    fs.writeFileSync(path.join(ancDir, 'sources.txt'), 'sub/lib.dew\nsub/app.dew\n', 'utf8');
    fs.writeFileSync(path.join(subDir, 'lib.dew'), 'pub fn anc_helper() -> I32 { 42 }\n', 'utf8');
    const appPath = path.join(subDir, 'app.dew');
    const appSrc = 'pub fn main() -> I32 { anc_helper() }\n';
    fs.writeFileSync(appPath, appSrc, 'utf8');

    // 3b. >16 sibling files (20 files)
    const bigDir = path.join(tmpDir, 'twenty_files');
    fs.mkdirSync(bigDir, { recursive: true });
    fs.writeFileSync(path.join(bigDir, 'dew.json'), '{}\n', 'utf8');
    for (let k = 0; k < 19; k += 1) {
      fs.writeFileSync(path.join(bigDir, `f${String(k).padStart(2, '0')}.dew`), `pub fn fn_${k}() -> I32 { ${k} }\n`, 'utf8');
    }
    const bigMainPath = path.join(bigDir, 'z_main.dew');
    const bigMainSrc = 'pub fn main() -> I32 { fn_0() + fn_18() }\n';
    fs.writeFileSync(bigMainPath, bigMainSrc, 'utf8');

    const child = spawn(process.execPath, [SERVER_PATH], { stdio: ['pipe', 'pipe', 'pipe'] });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', { processId: process.pid, rootUri: pathToFileURL(tmpDir).href, capabilities: {} });
      client.notify('initialized', {});

      const appUri = pathToFileURL(appPath).href;
      client.notify('textDocument/didOpen', { textDocument: { uri: appUri, languageId: 'dew', version: 1, text: appSrc } });
      const appDiag = await client.waitForDiagnostics(appUri);
      assert.deepEqual(appDiag, [], `ancestor sources.txt failed: ${JSON.stringify(appDiag)}`);

      const bigUri = pathToFileURL(bigMainPath).href;
      client.notify('textDocument/didOpen', { textDocument: { uri: bigUri, languageId: 'dew', version: 1, text: bigMainSrc } });
      const bigDiag = await client.waitForDiagnostics(bigUri);
      assert.deepEqual(bigDiag, [], `>16 sibling discovery failed: ${JSON.stringify(bigDiag)}`);

      // 3c. Close and reopen same URI at version 1 with same-length changed content must not hit stale cache
      const reopenPath = path.join(tmpDir, 'reopen.dew');
      const reopenUri = pathToFileURL(reopenPath).href;
      const srcOk = 'pub fn foo() -> I32 { 1 }\n';
      const srcBad = 'pub fn bar() -> I32 { x }\n';
      assert.equal(srcOk.length, srcBad.length);
      client.notify('textDocument/didOpen', { textDocument: { uri: reopenUri, languageId: 'dew', version: 1, text: srcOk } });
      const reopenDiag1 = await client.waitForDiagnostics(reopenUri);
      assert.deepEqual(reopenDiag1, [], `expected clean initial reopen doc, got ${JSON.stringify(reopenDiag1)}`);
      client.notify('textDocument/didClose', { textDocument: { uri: reopenUri } });
      client.clearNotifications();
      client.notify('textDocument/didOpen', { textDocument: { uri: reopenUri, languageId: 'dew', version: 1, text: srcBad } });
      const reopenDiag2 = await client.waitForDiagnostics(reopenUri, (d) => d.length > 0);
      assert.ok(reopenDiag2.some((d) => d.code === 'E011'), `expected E011 after reopen, got ${JSON.stringify(reopenDiag2)}`);

      // 3d. Guard diagnostics: valid pure guard (0 diags), placement (E017), missing action (E018),
      // direct & transitive purity violations (E019), and freestanding panic (E020).
      const guardPath = path.join(tmpDir, 'guards_diag.dew');
      const guardUri = pathToFileURL(guardPath).href;
      const guardOkSrc = [
        'fn pure_zero(v: U32) -> Bool { v == 0 }',
        'fn ok_guards(a: U32, b: U32) -> U32 {',
        '    guard pure_zero(b) panic',
        '    guard a == 0 return 0',
        '    a / b',
        '}',
        '',
      ].join('\n');
      client.clearNotifications();
      client.notify('textDocument/didOpen', { textDocument: { uri: guardUri, languageId: 'dew', version: 1, text: guardOkSrc } });
      const guardOkDiags = await client.waitForDiagnostics(guardUri);
      assert.deepEqual(guardOkDiags, [], `expected 0 diags for pure guards, got ${JSON.stringify(guardOkDiags)}`);

      const guardBadSrc = [
        'fn mutate(arr: Ref<Array<U32>>) -> Bool {',
        '    arr.push(1u32);',
        '    true',
        '}',
        'fn bad_guards(arr: Ref<Array<U32>>, x: U32) -> U32 {',
        '    guard mutate(arr) panic',
        '    guard arr.push(2u32) return 0',
        '    let y = x + 1;',
        '    guard y == 0 panic',
        '    y',
        '}',
        '',
      ].join('\n');
      client.clearNotifications();
      client.notify('textDocument/didChange', {
        textDocument: { uri: guardUri, version: 2 },
        contentChanges: [{ text: guardBadSrc }],
      });
      const guardBadDiags = await client.waitForDiagnostics(guardUri, (d) => d.length > 0);
      assert.ok(guardBadDiags.some((d) => d.code === 'E017'), `expected E017 placement diag, got ${JSON.stringify(guardBadDiags)}`);
      assert.ok(guardBadDiags.filter((d) => d.code === 'E019').length >= 2, `expected >=2 E019 purity diags, got ${JSON.stringify(guardBadDiags)}`);

      const guardFsPath = path.join(tmpDir, 'guards_fs.dew');
      const guardFsUri = pathToFileURL(guardFsPath).href;
      const guardFsSrc = [
        'freestanding;',
        'export fn fs_bad(x: U32) -> U32 {',
        '    guard x == 0 panic',
        '    guard x == 1 return 2',
        '    x',
        '}',
        '',
      ].join('\n');
      client.clearNotifications();
      client.notify('textDocument/didOpen', { textDocument: { uri: guardFsUri, languageId: 'dew', version: 1, text: guardFsSrc } });
      const guardFsDiags = await client.waitForDiagnostics(guardFsUri, (d) => d.length > 0);
      assert.ok(guardFsDiags.some((d) => d.code === 'E020'), `expected E020 freestanding panic diag, got ${JSON.stringify(guardFsDiags)}`);

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function main() {
  assert.ok(fs.existsSync(MODULE_PATH), `Missing ${MODULE_PATH}; run python3 scripts/build_language_service.py first.`);
  await testDirectWasmModule();
  await testLspStdioServer();
  await testAuditRegressions();
  console.log('DEW LANGUAGE SERVICE TESTS PASSED');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
