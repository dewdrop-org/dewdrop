#!/usr/bin/env node
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { applyContentChanges } from '../server/lsp.mjs';
import { applyFormatPlan } from '../server/dew-metadata.mjs';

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

  // 2. Wasm-served metadata & formatting exports
  const semTypes = (dew.metadata_semantic_token_types() || '').split('\n');
  const semMods = (dew.metadata_semantic_token_modifiers() || '').split('\n');
  assert.equal(semTypes.length, 15);
  assert.equal(semMods.length, 4);
  const diag9 = dew.metadata_diagnostic(9);
  assert.equal(diag9.found, true);
  assert.equal(diag9.code, 'E009');
  assert.ok(diag9.message.includes(';'));
  const comp40 = dew.metadata_builtin_completion(40);
  assert.equal(comp40.found, true);
  assert.equal(comp40.label, 'assert');
  assert.ok(comp40.doc.includes('70'));
  assert.ok(dew.metadata_builtin_signature('atomic_cas').includes('atomic_cas'));
  assert.ok(dew.metadata_builtin_doc('#feature').includes('#feature'));
  assert.equal(dew.metadata_stdlib_builtin_ns(5), 'U32');
  const hoverMd = Buffer.from(dew.format_hover_markdown(11, 'assert', '', '')).toString('utf8');
  assert.ok(hoverMd.includes('fn assert(cond: Bool) -> Unit') && hoverMd.includes('70'));
  assert.equal(Buffer.from(dew.metadata_unquote_string('"a\\nb\\x41"')).toString('utf8'), 'a\nbA');
  const sigSpans = dew.metadata_signature_param_spans('fn f(a: Array<U32>, b: (I32, I32)) -> Unit');
  assert.equal(sigSpans.length, 4);
  const fnPtrSig = 'fn apply(f: fn(U32) -> U32, g: Result<fn(U32) -> U32, I32>) -> U32';
  const fnPtrSpans = dew.metadata_signature_param_spans(fnPtrSig);
  assert.equal(fnPtrSpans.length, 4, `Expected 2 params for fn-pointer signature, got spans ${JSON.stringify(fnPtrSpans)}`);
  const staleE005 = dew.query_code_action_range('import foo', 1, 'E005', 5, 0, 5, 6);
  assert.equal(staleE005.found, false, 'Stale E005 past EOF must not emit an inverted range');
  const featTestSrc = '#feature(os == "linux")\ntest "linux_only" { assert(true); }\n';
  const featTestLenses = dew.query_code_lenses(featTestSrc, [0], [Buffer.byteLength(featTestSrc, 'utf8')], 0);
  assert.equal(featTestLenses.length, 8);
  assert.equal(featTestLenses[0], 6);
  assert.equal(featTestLenses[7], 0, '#feature-gated test must not be misclassified as bench');

  // 3. Soak test: 250 repeated queries in a single Wasm instance with zero memory growth
  const sample = 'struct Pt {\n    x: I32\n    y: I32\n}\nfn sum(p: Pt) -> I32 { p.x + p.y }\npub fn main() -> I32 { sum(Pt::{ x: 1; y: 2 }) }\n';
  const sampleLen = Buffer.byteLength(sample, 'utf8');
  // Warm up once
  dew.analyze_diagnostics(sample, [0], [sampleLen]);
  dew.format_hover_markdown(11, 'assert', '', '');
  const baselineBytes = dew.memory.buffer.byteLength;
  for (let i = 0; i < 250; i += 1) {
    const d = dew.analyze_diagnostics(sample, [0], [sampleLen]);
    assert.equal(d.length, 0);
    const h = dew.query_hover(sample, [0], [sampleLen], { file_idx: 0, line: 4, col: 25 });
    assert.equal(h.found, true);
    const md = dew.format_hover_markdown(h.kind, 'x', 'x: I32', '// field doc');
    assert.ok(md.length > 0);
    const c = dew.query_completions(sample, [0], [sampleLen], { file_idx: 0, line: 4, col: 25 });
    assert.ok(c.length >= 12);
    const dm = dew.metadata_diagnostic(9);
    assert.equal(dm.code, 'E009');
  }
  assert.equal(
    dew.memory.buffer.byteLength,
    baselineBytes,
    `Wasm linear memory grew during 250 repeated queries (${baselineBytes} -> ${dew.memory.buffer.byteLength})`,
  );
  console.log('  direct wasm-js module + Unicode + Wasm metadata + 250-cycle zero-leak soak passed');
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
      '    let _ = Color::Red;',
      '    let _tag = "🚀é"; let total = sum + scale;',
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
      assert.ok(typeLabels.has('Point') && typeLabels.has('I32') && typeLabels.has('U32') && typeLabels.has('Array'));
      assert.ok(!typeLabels.has('Ref'));
      assert.ok(typeLabels.has('I8') && typeLabels.has('U16') && typeLabels.has('I16') && typeLabels.has('USize') && typeLabels.has('ISize'));
      assert.ok(!typeLabels.has('F16') && !typeLabels.has('I128') && !typeLabels.has('U128') && !typeLabels.has('import'));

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
      await assert.rejects(
        () => client.request('textDocument/rename', {
          textDocument: { uri: mainUri },
          position: { line: 2, character: 16 },
          newName: 'StrView',
        }),
        (err) => err.code === -32602,
      );
      await assert.rejects(
        () => client.request('textDocument/rename', {
          textDocument: { uri: mainUri },
          position: { line: 2, character: 16 },
          newName: 'local',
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
        '    let bad: I128 = 0o77;',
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
      assert.ok(codes.has('E014'), `Expected E014 (I128), got ${[...codes]}`);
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
    'pub fn inspect(slot: Slot) -> U32 {',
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

  // 1b. First-parameter method calls must resolve to free functions without false E012
  // and must still flag impure dot calls inside guard conditions.
  const dotCallSrc = [
    'struct Vec2 { x: U32; y: U32 }',
    'fn translate(v: Vec2, dx: U32, dy: U32) -> Vec2 { Vec2::{ x: v.x + dx; y: v.y + dy } }',
    'fn manhattan(v: Vec2) -> U32 { v.x + v.y }',
    'fn identity<t>(x: t) -> t { x }',
    'fn mutate(items: &Array<U32>, v: U32) -> Bool { items.push(v) > 0 }',
    'pub fn ok_dots(v: Vec2) -> U32 {',
    '    v.translate(1, 2).manhattan().identity::<U32>()',
    '}',
    'pub fn bad_guard(items: &Array<U32>) -> U32 {',
    '    guard items.mutate(1) return 0',
    '    1',
    '}',
  ].join('\n');
  const dotDiags = dew.analyze_diagnostics(dotCallSrc, [0], [Buffer.byteLength(dotCallSrc, 'utf8')]);
  const dotCodes = [];
  for (let i = 0; i + 6 < dotDiags.length; i += 7) dotCodes.push(dotDiags[i + 6]);
  assert.deepEqual(dotCodes, [20], `expected only guard-impurity E020 on dot calls, got: ${dotCodes}`);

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

  // 2b. File-private `local` declarations do not collide across files, but still collide in the same file.
  const locFileA = 'local const K: U32 = 1\nlocal fn helper() -> U32 { K }\npub fn use_a() -> U32 { helper() }\n';
  const locFileB = 'local const K: U32 = 2\nlocal fn helper() -> U32 { K }\npub fn main() -> U32 { helper() }\n';
  const locJoined = locFileA + '\n' + locFileB;
  const locAEnd = Buffer.byteLength(locFileA, 'utf8');
  const locBStart = locAEnd + 1;
  const locBEnd = Buffer.byteLength(locJoined, 'utf8');
  const locDiags = dew.analyze_diagnostics(locJoined, [0, locBStart], [locAEnd, locBEnd]);
  assert.deepEqual(locDiags, [], `unexpected diagnostics on distinct-file local decls: ${locDiags}`);
  const locDupSrc = 'local fn dup() -> U32 { 1 }\nlocal fn dup() -> U32 { 2 }\n';
  const locDupDiags = dew.analyze_diagnostics(locDupSrc, [0], [Buffer.byteLength(locDupSrc, 'utf8')]);
  const locDupCodes = [];
  for (let i = 0; i + 6 < locDupDiags.length; i += 7) locDupCodes.push(locDupDiags[i + 6]);
  assert.ok(locDupCodes.includes(10), `expected duplicate diagnostic E010 for same-file local dup, got: ${locDupCodes}`);

  // 2c. LSP completions must exclude other files' `local` types and methods in dot, Type::, and type contexts.
  const compA = [
    'struct Shared { x: U32 }',
    'local struct HiddenType { y: U32 }',
    'local fn Shared::hidden_method(self: Shared) -> U32 { self.x }',
    'fn Shared::visible_method(self: Shared) -> U32 { self.x }',
    '',
  ].join('\n');
  const compB = [
    'pub fn check(s: Shared) -> U32 {',
    '    let a = s.h',
    '    let b = Shared::h',
    '    let c: Hid',
    '    0',
    '}',
    '',
  ].join('\n');
  const compJoined = compA + '\n' + compB;
  const compAEnd = Buffer.byteLength(compA, 'utf8');
  const compBStart = compAEnd + 1;
  const compBEnd = Buffer.byteLength(compJoined, 'utf8');
  const compLabels = (line, col) => {
    const raw = dew.query_completions(compJoined, [0, compBStart], [compAEnd, compBEnd], { file_idx: 1, line, col });
    const labels = [];
    for (let i = 0; i + 5 < raw.length; i += 6) {
      if (raw[i + 5] === 0) labels.push(Buffer.from(compJoined, 'utf8').subarray(raw[i + 1], raw[i + 2]).toString('utf8'));
    }
    return labels;
  };
  assert.ok(!compLabels(1, 15).includes('hidden_method'), 'dot completion leaked cross-file local method');
  assert.ok(!compLabels(2, 21).includes('hidden_method'), 'qualified completion leaked cross-file local method');
  assert.ok(!compLabels(3, 14).includes('HiddenType'), 'type completion leaked cross-file local type');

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
        'pub fn ok_guards(a: U32, b: U32) -> U32 {',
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
        'fn mutate(arr: &Array<U32>) -> Bool {',
        '    arr.push(1u32);',
        '    true',
        '}',
        'fn bad_guards(arr: &Array<U32>, x: U32) -> U32 {',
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

async function testModernDewAndLsp317() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-317-'));
  try {
    const filePath = path.join(tmpDir, 'modern.dew');
    const fileUri = pathToFileURL(filePath).href;
    const modernSrc = [
      '#repr(C)',
      '#align(16)',
      '/// Inner coordinate pair.',
      'pub struct Inner {',
      '    val: U32',
      '    tag: U16',
      '}',
      '',
      'pub struct Outer {',
      '    inner: Inner',
      '    items: Array<Inner>',
      '}',
      '',
      'pub struct Wrapper<T> {',
      '    payload: T',
      '}',
      '',
      'pub enum Kind {',
      '    Empty',
      '    Wrapped(Inner)',
      '}',
      '',
      'pub const MAGIC: U32 = 42u32;',
      'pub static mut COUNTER: Inner = zeroed;',
      '',
      'pub fn make_inner(v: U32) -> Inner {',
      '    Inner::{ val: v; tag: 1u16 }',
      '}',
      '',
      'pub unsafe fn low_level(addr: USize, f: fn(U32) -> U32) -> USize {',
      '    let sz = sizeof(Inner);',
      '    let al = alignof(Inner);',
      '    let off = offsetof(Inner, val);',
      '    let x: I8 = -1i8;',
      '    let y: I32 = i32_from_i8(x);',
      '    let _z: I16 = i16_from_i32_trunc(y);',
      '    let _raw = raw_read::<U32>(addr);',
      '    let _cb = fn_ptr_from_addr::<fn(U32) -> U32>(addr);',
      '    let _buf: [U8; 16] = zeroed;',
      '    sz + al + off + usize_from_u32(f(1u32))',
      '}',
      '',
      'pub fn inspect(o: Outer, k: Kind) -> U32 {',
      '    let a = o.inner.val;',
      '    let b = o.items[0u32].tag;',
      '    let c = make_inner(a).val;',
      '    let d = COUNTER.val;',
      '    let w = Wrapper::<Inner>::{ payload: o.inner };',
      '    let e = w.payload.val;',
      '    let m = match k {',
      '        Empty => MAGIC;',
      '        Wrapped(item) => item.val;',
      '    };',
      '    a + u32_from_u16(b) + c + d + e + m',
      '}',
      '',
      'test "modern smoke" {',
      '    assert(MAGIC == 42u32);',
      '}',
      '',
      'bench "modern bench" {',
      '    let _ = make_inner(1u32);',
      '}',
      '',
    ].join('\n');
    fs.writeFileSync(filePath, modernSrc);

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
    });
    const client = new LspTestClient(child);
    try {
      const init = await client.request('initialize', {
        processId: process.pid,
        rootUri: pathToFileURL(tmpDir).href,
        capabilities: {},
      });
      // Advertises all new LSP 3.17 capabilities
      assert.equal(init.capabilities.typeDefinitionProvider, true);
      assert.equal(init.capabilities.documentHighlightProvider, true);
      assert.equal(init.capabilities.workspaceSymbolProvider, true);
      assert.equal(init.capabilities.foldingRangeProvider, true);
      assert.equal(init.capabilities.inlayHintProvider, true);
      assert.ok(init.capabilities.codeActionProvider?.codeActionKinds?.includes('quickfix'));
      assert.equal(init.capabilities.callHierarchyProvider, true);
      assert.equal(init.capabilities.selectionRangeProvider, true);
      assert.ok(init.capabilities.codeLensProvider);
      assert.ok(init.capabilities.completionProvider.triggerCharacters.includes('#'));
      client.notify('initialized', {});

      client.notify('textDocument/didOpen', {
        textDocument: { uri: fileUri, languageId: 'dew', version: 1, text: modernSrc },
      });
      const diags = await client.waitForDiagnostics(fileUri);
      assert.deepEqual(diags, [], `Modern Dew file must have zero diagnostics, got: ${JSON.stringify(diags)}`);

      // Chained `o.inner.val` -> definition resolves to `val: U32` on line 4
      const chainDef = await client.request('textDocument/definition', {
        textDocument: { uri: fileUri },
        position: { line: 43, character: 21 }, // `val` in `o.inner.val`
      });
      assert.ok(chainDef && chainDef.range.start.line === 4, `o.inner.val def wrong: ${JSON.stringify(chainDef)}`);

      // Indexed `o.items[0u32].tag` -> definition resolves to `tag: U16` on line 5
      const idxDef = await client.request('textDocument/definition', {
        textDocument: { uri: fileUri },
        position: { line: 44, character: 27 }, // `tag` in `o.items[0u32].tag`
      });
      assert.ok(idxDef && idxDef.range.start.line === 5, `o.items[0].tag def wrong: ${JSON.stringify(idxDef)}`);

      // Call-result `make_inner(a).val` -> definition resolves to `val: U32` on line 4
      const callDef = await client.request('textDocument/definition', {
        textDocument: { uri: fileUri },
        position: { line: 45, character: 27 }, // `val` in `make_inner(a).val`
      });
      assert.ok(callDef && callDef.range.start.line === 4, `make_inner(a).val def wrong: ${JSON.stringify(callDef)}`);

      // Static receiver `COUNTER.val` -> definition resolves to `val: U32` on line 4
      const staticDef = await client.request('textDocument/definition', {
        textDocument: { uri: fileUri },
        position: { line: 46, character: 21 }, // `val` in `COUNTER.val`
      });
      assert.ok(staticDef && staticDef.range.start.line === 4, `COUNTER.val def wrong: ${JSON.stringify(staticDef)}`);

      // Pattern payload `item.val` -> definition resolves to `val: U32` on line 4
      const patDef = await client.request('textDocument/definition', {
        textDocument: { uri: fileUri },
        position: { line: 51, character: 31 }, // `val` in `item.val`
      });
      assert.ok(patDef && patDef.range.start.line === 4, `item.val def wrong: ${JSON.stringify(patDef)}`);

      // Hover on `Inner` skips `#repr(C)` / `#align(16)` to show `/// Inner coordinate pair.`
      const innerHover = await client.request('textDocument/hover', {
        textDocument: { uri: fileUri },
        position: { line: 9, character: 12 }, // `Inner` in `inner: Inner`
      });
      assert.ok(innerHover && innerHover.contents.value.includes('Inner coordinate pair.'),
        `Doc comment should skip #repr/#align directives, got: ${JSON.stringify(innerHover)}`);

      // Chained dot completion on `o.inner.`
      const chainComp = await client.request('textDocument/completion', {
        textDocument: { uri: fileUri },
        position: { line: 43, character: 20 }, // right after `o.inner.`
      });
      const chainLabels = new Set(chainComp.map((c) => c.label));
      assert.ok(chainLabels.has('val') && chainLabels.has('tag'), `Expected val/tag on o.inner., got ${[...chainLabels]}`);

      // Directive completion on `#`
      const dirComp = await client.request('textDocument/completion', {
        textDocument: { uri: fileUri },
        position: { line: 0, character: 1 }, // right after `#`
      });
      const dirLabels = new Set(dirComp.map((c) => c.label));
      assert.ok(dirLabels.has('repr') && dirLabels.has('align') && dirLabels.has('feature') && dirLabels.has('locality'),
        `Expected directive completions, got ${[...dirLabels]}`);

      // Struct literal field completion inside `Inner::{ `
      const litComp = await client.request('textDocument/completion', {
        textDocument: { uri: fileUri },
        position: { line: 26, character: 13 }, // right after `Inner::{ `
      });
      assert.ok(litComp.some((c) => c.label === 'val') && litComp.some((c) => c.label === 'tag'),
        `Expected struct literal fields, got ${JSON.stringify(litComp.map((c) => c.label))}`);

      // Type Definition (`o` parameter -> `struct Outer` on line 8)
      const typeDef = await client.request('textDocument/typeDefinition', {
        textDocument: { uri: fileUri },
        position: { line: 43, character: 12 }, // `o` in `o.inner.val`
      });
      assert.ok(typeDef && typeDef.range.start.line === 8, `typeDefinition wrong: ${JSON.stringify(typeDef)}`);

      // Document Highlight (`MAGIC` has decl + refs)
      const highlights = await client.request('textDocument/documentHighlight', {
        textDocument: { uri: fileUri },
        position: { line: 50, character: 18 }, // `MAGIC`
      });
      assert.ok(Array.isArray(highlights) && highlights.length >= 3,
        `Expected >=3 highlights for MAGIC, got ${JSON.stringify(highlights)}`);

      // Workspace Symbol search (`make`)
      const wsSyms = await client.request('workspace/symbol', { query: 'make' });
      assert.ok(wsSyms.some((s) => s.name === 'make_inner'), `workspace/symbol missing make_inner: ${JSON.stringify(wsSyms)}`);

      // Folding Ranges
      const folds = await client.request('textDocument/foldingRange', {
        textDocument: { uri: fileUri },
      });
      assert.ok(Array.isArray(folds) && folds.length >= 6, `Expected >=6 folding ranges, got ${folds.length}`);

      // Inlay Hints (inferred types on `let a = ...`, `let c = ...` and parameter names on `make_inner(a)`)
      const hints = await client.request('textDocument/inlayHint', {
        textDocument: { uri: fileUri },
        range: { start: { line: 42, character: 0 }, end: { line: 54, character: 0 } },
      });
      assert.ok(Array.isArray(hints) && hints.length >= 2, `Expected >=2 inlay hints, got ${JSON.stringify(hints)}`);

      // Call Hierarchy (prepare on `make_inner`, incoming calls includes `inspect`)
      const chItems = await client.request('textDocument/prepareCallHierarchy', {
        textDocument: { uri: fileUri },
        position: { line: 25, character: 9 }, // `make_inner`
      });
      assert.ok(Array.isArray(chItems) && chItems.length === 1 && chItems[0].name === 'make_inner');
      const incoming = await client.request('callHierarchy/incomingCalls', { item: chItems[0] });
      assert.ok(incoming.some((e) => e.from.name === 'inspect'),
        `Expected inspect in incomingCalls for make_inner, got ${JSON.stringify(incoming)}`);

      // Selection Range (nested expansion from `val` -> expr -> stmt -> block -> file)
      const selRanges = await client.request('textDocument/selectionRange', {
        textDocument: { uri: fileUri },
        positions: [{ line: 43, character: 21 }],
      });
      assert.ok(Array.isArray(selRanges) && selRanges.length === 1 && selRanges[0].parent,
        `Expected nested selectionRange, got ${JSON.stringify(selRanges)}`);

      // Code Lens (reference counts + Run Test / Run Benchmark lenses)
      const lenses = await client.request('textDocument/codeLens', {
        textDocument: { uri: fileUri },
      });
      assert.ok(Array.isArray(lenses) && lenses.length >= 5, `Expected >=5 code lenses, got ${JSON.stringify(lenses)}`);
      assert.ok(lenses.some((l) => l.command?.title?.includes('reference')), 'Expected reference count CodeLens');
      const runTestLens = lenses.find((l) => l.command?.title?.includes('Run Test'));
      const runBenchLens = lenses.find((l) => l.command?.title?.includes('Run Bench'));
      assert.ok(runTestLens, 'Expected Run Test CodeLens');
      assert.ok(runBenchLens, 'Expected Run Bench CodeLens');
      assert.strictEqual(runTestLens.command.arguments?.[1], 'modern smoke',
        `Run Test CodeLens must pass unquoted test name, got ${JSON.stringify(runTestLens.command.arguments)}`);
      assert.strictEqual(runBenchLens.command.arguments?.[1], 'modern bench',
        `Run Bench CodeLens must pass unquoted bench name, got ${JSON.stringify(runBenchLens.command.arguments)}`);

      // Code Action quick-fixes (`E009` comma->semicolon, `E007` insert `-> Unit`, including nested parens)
      const fixPath = path.join(tmpDir, 'fixes.dew');
      const fixUri = pathToFileURL(fixPath).href;
      const fixSrc = 'struct Bad { a: U32, b: U32 }\nfn missing_ret() { }\nfn cb_param(cb: fn(I32) -> I32) { }\n';
      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: fixUri, languageId: 'dew', version: 1, text: fixSrc },
      });
      const fixDiags = await client.waitForDiagnostics(fixUri, (d) => d.length >= 3);
      const actions = await client.request('textDocument/codeAction', {
        textDocument: { uri: fixUri },
        range: { start: { line: 0, character: 0 }, end: { line: 3, character: 0 } },
        context: { diagnostics: fixDiags },
      });
      assert.ok(actions.some((a) => a.title.includes(';')), `Expected E009 quick fix, got ${JSON.stringify(actions)}`);
      assert.ok(actions.some((a) => a.title.includes('-> Unit')), `Expected E007 quick fix, got ${JSON.stringify(actions)}`);
      const cbFix = actions.find((a) => a.title.includes('-> Unit') &&
        a.edit?.changes?.[fixUri]?.some((e) => e.range.start.line === 2));
      assert.ok(cbFix, `Expected E007 quick fix on line 2, got ${JSON.stringify(actions)}`);
      const cbEdit = cbFix.edit.changes[fixUri][0];
      assert.strictEqual(cbEdit.range.start.character, 'fn cb_param(cb: fn(I32) -> I32)'.length,
        `E007 quick fix must insert after outer ')', got col ${cbEdit.range.start.character}`);

      // Workspace symbol cache must invalidate on body-only newline edits (sigUnchanged === true)
      const symsBefore = await client.request('workspace/symbol', { query: 'cb_param' });
      const cbBefore = symsBefore.find((s) => s.name === 'cb_param');
      assert.ok(cbBefore && cbBefore.location.range.start.line === 2,
        `Expected cb_param at line 2 before edit, got ${JSON.stringify(symsBefore)}`);
      const shiftedSrc = 'struct Bad { a: U32, b: U32 }\nfn missing_ret() {\n\n\n}\nfn cb_param(cb: fn(I32) -> I32) { }\n';
      client.notify('textDocument/didChange', {
        textDocument: { uri: fixUri, version: 2 },
        contentChanges: [{ text: shiftedSrc }],
      });
      const symsAfter = await client.request('workspace/symbol', { query: 'cb_param' });
      const cbAfter = symsAfter.find((s) => s.name === 'cb_param');
      assert.ok(cbAfter && cbAfter.location.range.start.line === 5,
        `Expected cb_param at line 5 after body-only edit, got ${JSON.stringify(symsAfter)}`);

      // Latency check on real large file (`stdlib/json.dew`)
      const jsonPath = path.join(REPO_ROOT, 'stdlib', 'json.dew');
      const jsonUri = pathToFileURL(jsonPath).href;
      const jsonText = fs.readFileSync(jsonPath, 'utf8');
      const t0 = performance.now();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: jsonUri, languageId: 'dew', version: 1, text: jsonText },
      });
      await client.waitForDiagnostics(jsonUri);
      const openMs = performance.now() - t0;
      const t1 = performance.now();
      const jsonLenses = await client.request('textDocument/codeLens', { textDocument: { uri: jsonUri } });
      const lensMs = performance.now() - t1;
      assert.ok(jsonLenses.length > 0, 'stdlib/json.dew should produce code lenses');
      assert.ok(openMs < 2000 && lensMs < 500,
        `LSP latency budget exceeded on stdlib/json.dew: open=${openMs.toFixed(1)}ms, codeLens=${lensMs.toFixed(1)}ms`);

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testDewdropWasmCompiler() {
  const { compileWithWasm, resolveCompilerWasmPath } = await import('../server/dewdrop-wasm.mjs');
  const wasmPath = resolveCompilerWasmPath();
  assert.ok(wasmPath && fs.existsSync(wasmPath), 'dewdrop.wasm must be built by `just language-service`');

  // 1. Direct in-process compilation of valid Dew source -> valid Wasm binary
  const ok = await compileWithWasm({
    args: ['--target=wasm32-wasi', 'ok.dew'],
    files: { 'ok.dew': 'pub fn main() -> U32 { 42u32 }\n' },
  });
  assert.equal(ok.exitCode, 0, `dewdrop.wasm failed on valid source: ${ok.stderr}`);
  assert.ok(ok.artifact.length > 0 && WebAssembly.validate(ok.artifact), 'dewdrop.wasm must emit valid Wasm');

  // 2. Direct in-process compilation of invalid Dew source -> structured diagnostic
  const bad = await compileWithWasm({
    args: ['--target=wasm32-wasi', 'bad.dew'],
    files: { 'bad.dew': 'pub fn main() -> U32 {\n    let x: U32 = 1u64;\n    x\n}\n' },
  });
  assert.notEqual(bad.exitCode, 0);
  assert.ok(bad.diagnostics.length >= 1, `Expected parsed diagnostics, got stderr: ${bad.stderr}`);
  assert.equal(bad.diagnostics[0].file, 'bad.dew');
  assert.equal(bad.diagnostics[0].line, 1);

  // 3. LSP `dewdrop/wasmStatus` + `dewdrop/compileCheck` over stdio
  const child = spawn(process.execPath, [SERVER_PATH], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH, DEWDROP_COMPILER_WASM: wasmPath },
  });
  const client = new LspTestClient(child);
  try {
    await client.request('initialize', { processId: process.pid, rootUri: null, capabilities: {} });
    client.notify('initialized', {});
    const status = await client.request('dewdrop/wasmStatus', {});
    assert.equal(status.languageService, true);
    assert.ok(status.compilerWasm && status.compilerWasm.endsWith('dewdrop.wasm'));

    const check = await client.request('dewdrop/compileCheck', {
      source: 'pub fn main() -> U32 { 7u32 * 6u32 }\n',
      fileName: 'check.dew',
      target: 'wasm32-wasi',
    });
    assert.equal(check.exitCode, 0, `LSP dewdrop/compileCheck failed: ${check.stderr}`);
    assert.ok(check.bytes > 0);

    // 4. Whole-project compileCheck with dew.json + nested src/ subdirectories (including colliding basenames)
    const projTmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-proj-compile-'));
    try {
      fs.writeFileSync(path.join(projTmp, 'dew.json'), '{"name":"demo","version":"0.1.0"}\n');
      fs.mkdirSync(path.join(projTmp, 'src', 'a'), { recursive: true });
      fs.mkdirSync(path.join(projTmp, 'src', 'b'), { recursive: true });
      const fileA = path.join(projTmp, 'src', 'a', 'mod.dew');
      const fileB = path.join(projTmp, 'src', 'b', 'mod.dew');
      const fileMain = path.join(projTmp, 'src', 'main.dew');
      fs.writeFileSync(fileA, 'pub fn left_part() -> U32 { 20u32 }\n');
      fs.writeFileSync(fileB, 'pub fn right_part() -> U32 { 22u32 }\n');
      fs.writeFileSync(fileMain, 'pub fn main() -> U32 { left_part() + right_part() }\n');

      const byFile = await client.request('dewdrop/compileCheck', {
        textDocument: { uri: pathToFileURL(fileMain).href },
        workspaceDir: projTmp,
        target: 'wasm32-wasi',
      });
      assert.equal(byFile.exitCode, 0, `Whole-project compileCheck by file failed: ${byFile.stderr}`);
      assert.equal(byFile.files.length, 3, `Expected 3 project files, got ${JSON.stringify(byFile.files)}`);
      assert.ok(byFile.bytes > 0);

      const byWorkspace = await client.request('dewdrop/compileCheck', {
        workspaceDir: projTmp,
        target: 'wasm32-wasi',
      });
      assert.equal(byWorkspace.exitCode, 0, `Whole-project compileCheck by workspaceDir failed: ${byWorkspace.stderr}`);
      assert.equal(byWorkspace.files.length, 3, `Expected 3 project files, got ${JSON.stringify(byWorkspace.files)}`);
    } finally {
      fs.rmSync(projTmp, { recursive: true, force: true });
    }

    await client.request('shutdown');
    client.notify('exit');
  } finally {
    child.kill();
  }
}

async function testStdlibAutoResolutionLsp() {
  const { resolveCompilerWasmPath } = await import('../server/dewdrop-wasm.mjs');
  const wasmPath = resolveCompilerWasmPath();
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-stdlib-auto-'));
  try {
    // 1. Standalone file calling write_ln and HashMap::new with zero manual stdlib files
    const appPath = path.join(tmpDir, 'hello.dew');
    const appUri = pathToFileURL(appPath).href;
    const appSrc = [
      'pub fn main() -> I32 {',
      '    let m = HashMap::<U64, U64>::new();',
      '    let _ = m.put(7u64, 42u64);',
      '    write_ln("Hello from LSP!");',
      '    if m.get(7u64, 0u64) == 42u64 { 0 } else { 1 }',
      '}',
      '',
    ].join('\n');
    fs.writeFileSync(appPath, appSrc, 'utf8');

    // 2. Project with dew.json "stdlib": ["btree"]
    const mfDir = path.join(tmpDir, 'mf_proj');
    fs.mkdirSync(mfDir, { recursive: true });
    fs.writeFileSync(path.join(mfDir, 'dew.json'), '{"name":"@test/lsp-mf","version":"0.1.0","stdlib":["btree"]}\n', 'utf8');
    const mfAppPath = path.join(mfDir, 'main.dew');
    const mfAppUri = pathToFileURL(mfAppPath).href;
    const mfAppSrc = [
      'pub fn main() -> I32 {',
      '    let b = BTreeMap::<U64, U64>::new();',
      '    let _ = b.put(1u64, 2u64);',
      '    if b.get(1u64, 0u64) == 2u64 { 0 } else { 1 }',
      '}',
      '',
    ].join('\n');
    fs.writeFileSync(mfAppPath, mfAppSrc, 'utf8');

    // 3. Collision safety: user defines read_file and Range
    const colDir = path.join(tmpDir, 'col_proj');
    fs.mkdirSync(colDir, { recursive: true });
    const colPath = path.join(colDir, 'col.dew');
    const colUri = pathToFileURL(colPath).href;
    const colSrc = [
      'struct Range { lo: I32; hi: I32 }',
      'fn read_file(x: I32) -> I32 { x + 1 }',
      'pub fn main() -> I32 {',
      '    let r = Range::{ lo: 1; hi: 2 };',
      '    read_file(r.lo + r.hi)',
      '}',
      '',
    ].join('\n');
    fs.writeFileSync(colPath, colSrc, 'utf8');

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH, DEWDROP_COMPILER_WASM: wasmPath },
    });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', {
        processId: process.pid,
        rootUri: pathToFileURL(tmpDir).href,
        capabilities: {},
      });
      client.notify('initialized', {});

      // Standalone auto-resolution: 0 diagnostics, hover + goto-def into stdlib/io.dew & stdlib/hash.dew
      client.notify('textDocument/didOpen', {
        textDocument: { uri: appUri, languageId: 'dew', version: 1, text: appSrc },
      });
      assert.deepEqual(await client.waitForDiagnostics(appUri), [], 'hello.dew using write_ln/HashMap::new should have 0 diagnostics');

      const hoverWriteLn = await client.request('textDocument/hover', {
        textDocument: { uri: appUri },
        position: { line: 3, character: 6 },
      });
      assert.ok(hoverWriteLn && hoverWriteLn.contents.value.includes('write_ln'), 'Hover on write_ln should resolve stdlib/io.dew');

      const defWriteLn = await client.request('textDocument/definition', {
        textDocument: { uri: appUri },
        position: { line: 3, character: 6 },
      });
      assert.ok(defWriteLn && defWriteLn.uri.endsWith('/stdlib/io.dew'), `Expected goto-def in stdlib/io.dew, got ${JSON.stringify(defWriteLn)}`);

      const defMapNew = await client.request('textDocument/definition', {
        textDocument: { uri: appUri },
        position: { line: 1, character: 14 },
      });
      assert.ok(defMapNew && defMapNew.uri.endsWith('/stdlib/hash.dew'), `Expected goto-def in stdlib/hash.dew, got ${JSON.stringify(defMapNew)}`);

      // Wasm compileCheck on hello.dew succeeds with auto-resolved stdlib files
      const checkRes = await client.request('dewdrop/compileCheck', {
        textDocument: { uri: appUri },
        target: 'wasm32-wasi',
      });
      assert.equal(checkRes.exitCode, 0, `LSP compileCheck on auto-stdlib file failed: ${checkRes.stderr}`);

      // Inline source compileCheck also auto-resolves stdlib (including after float literals like `1.0 + b.read_f64_le`)
      const inlineCheck = await client.request('dewdrop/compileCheck', {
        source: 'pub fn main() -> I32 {\n    let b = BinBuf::new();\n    let _ = b.write_f64_le(2.5);\n    let v = 1.0 + b.read_f64_le(0u32);\n    write_ln("inline");\n    if v > 3.0 { 0 } else { 1 }\n}\n',
        fileName: 'inline.dew',
        target: 'wasm32-wasi',
      });
      assert.equal(inlineCheck.exitCode, 0, `LSP inline compileCheck failed: ${inlineCheck.stderr}`);

      // Rename on auto-resolved stdlib symbol `write_ln` MUST be rejected
      const prepStdlibRename = await client.request('textDocument/prepareRename', {
        textDocument: { uri: appUri },
        position: { line: 3, character: 6 },
      });
      assert.equal(prepStdlibRename, null, 'prepareRename on stdlib symbol write_ln must return null');
      await assert.rejects(
        () => client.request('textDocument/rename', {
          textDocument: { uri: appUri },
          position: { line: 3, character: 6 },
          newName: 'my_write_ln',
        }),
        /standard library/i,
        'rename on stdlib symbol write_ln must be rejected',
      );

      // Opening a stdlib file directly loads only its manifest deps closure (not all 46 stdlib files)
      const bytesStdPath = path.join(REPO_ROOT, 'stdlib', 'bytes.dew');
      const bytesStdUri = pathToFileURL(bytesStdPath).href;
      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: bytesStdUri, languageId: 'dew', version: 1, text: fs.readFileSync(bytesStdPath, 'utf8') },
      });
      assert.deepEqual(await client.waitForDiagnostics(bytesStdUri), [], 'stdlib/bytes.dew opened directly should have 0 diagnostics');

      const filesStdPath = path.join(REPO_ROOT, 'stdlib', 'files.dew');
      const filesCheck = await client.request('dewdrop/compileCheck', {
        textDocument: { uri: pathToFileURL(filesStdPath).href },
        target: 'wasm32-wasi',
      });
      assert.equal(filesCheck.files.length, 2, `Opening stdlib/files.dew should scope to 2 closure files (bytes, files), got ${JSON.stringify(filesCheck.files)}`);

      const ioPath = path.join(REPO_ROOT, 'stdlib', 'io.dew');
      const ioUri = pathToFileURL(ioPath).href;
      const ioCheck = await client.request('dewdrop/compileCheck', {
        textDocument: { uri: ioUri },
        target: 'wasm32-wasi',
      });
      assert.equal(ioCheck.files.length, 3, `Opening stdlib/io.dew should scope to 3 closure files (bytes, types, io), got ${JSON.stringify(ioCheck.files)}`);

      // stdlib/option.dew opened directly has 0 diagnostics and scopes to 1 file, and auto-resolved Option::* provides hover + completions
      const optStdPath = path.join(REPO_ROOT, 'stdlib', 'option.dew');
      const optStdUri = pathToFileURL(optStdPath).href;
      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: optStdUri, languageId: 'dew', version: 1, text: fs.readFileSync(optStdPath, 'utf8') },
      });
      assert.deepEqual(await client.waitForDiagnostics(optStdUri), [], 'stdlib/option.dew opened directly should have 0 diagnostics');
      const optCheck = await client.request('dewdrop/compileCheck', {
        textDocument: { uri: optStdUri },
        target: 'wasm32-wasi',
      });
      assert.equal(optCheck.files.length, 1, `Opening stdlib/option.dew should scope to 1 closure file (option), got ${JSON.stringify(optCheck.files)}`);

      const optUserPath = path.join(tmpDir, 'opt_user.dew');
      const optUserUri = pathToFileURL(optUserPath).href;
      const optUserSrc = [
        'pub fn main() -> I32 {',
        '    let nested: Option<Option<U32>> = Option::Some(Option::Some(42u32));',
        '    let v = Option::flatten(nested).unwrap_or(0u32);',
        '    let _ = Option::',
        '    if v == 42u32 { 0 } else { 1 }',
        '}',
        '',
      ].join('\n');
      fs.writeFileSync(optUserPath, optUserSrc, 'utf8');
      client.notify('textDocument/didOpen', {
        textDocument: { uri: optUserUri, languageId: 'dew', version: 1, text: optUserSrc },
      });
      const optHover = await client.request('textDocument/hover', {
        textDocument: { uri: optUserUri },
        position: { line: 1, character: 18 },
      });
      assert.ok(optHover && /stdlib\/option\.dew/.test(optHover.contents.value), `Expected Option hover to reference stdlib/option.dew, got: ${JSON.stringify(optHover)}`);
      const optComp = await client.request('textDocument/completion', {
        textDocument: { uri: optUserUri },
        position: { line: 3, character: 20 },
      });
      const optLabels = new Set((optComp.items || optComp).map((item) => item.label));
      for (const expected of ['Some', 'None', 'flatten', 'unwrap_or', 'transpose']) {
        assert.ok(optLabels.has(expected), `Expected Option:: completion to include ${expected}, got: ${[...optLabels].join(', ')}`);
      }

      // dew.json "stdlib": ["btree"]
      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: mfAppUri, languageId: 'dew', version: 1, text: mfAppSrc },
      });
      assert.deepEqual(await client.waitForDiagnostics(mfAppUri), [], 'dew.json stdlib project should have 0 diagnostics');

      // Collision avoidance: user's read_file & Range have 0 diagnostics
      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: colUri, languageId: 'dew', version: 1, text: colSrc },
      });
      assert.deepEqual(await client.waitForDiagnostics(colUri), [], 'user-defined read_file/Range should not collide with stdlib');

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
    console.log('  LSP stdlib auto-resolution, dew.json stdlib, hover/goto-def, and collision safety passed');
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testGeneralArraysAndMultiArrayStructs() {
  const { compileWithWasm } = await import('../server/dewdrop-wasm.mjs');
  const sample = [
    'struct Box<t> { value: t; }',
    'struct Edge { from: U32; to: U32; weight: F64; }',
    'struct Graph {',
    '    nodes: Array<U32>;',
    '    edges: Array<Edge>;',
    '    boxes: Array<Box<U32>>;',
    '    after: U32;',
    '    labels: Array<String>;',
    '    weights: Array<F64>;',
    '    mut count: U32;',
    '}',
    'pub fn inspect(g: Graph, view: &Array<Edge>, pairs: Array<(U32, U64)>) -> F64 {',
    '    g.nodes.push(g.after);',
    '    let mut total: F64 = 0.0;',
    '    for e in g.edges {',
    '        total = total + e.weight;',
    '    }',
    '    for ev in view {',
    '        total = total + ev.weight;',
    '    }',
    '    for (a, b) in pairs {',
    '        let _x = a;',
    '        let _y = b;',
    '    }',
    '    total',
    '}',
    '',
  ].join('\n');

  const compiled = await compileWithWasm({
    args: ['--target=wasm32-wasi', 'graph.dew'],
    files: { 'graph.dew': sample },
  });
  assert.equal(compiled.exitCode, 0, `dewdrop.wasm failed on general arrays / multi-array struct: ${compiled.stderr}`);

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-gen-arr-'));
  const filePath = path.join(tmpDir, 'graph.dew');
  const fileUri = pathToFileURL(filePath).href;
  fs.writeFileSync(filePath, sample);
  const child = spawn(process.execPath, [SERVER_PATH], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
  });
  const client = new LspTestClient(child);
  try {
    await client.request('initialize', { processId: process.pid, rootUri: pathToFileURL(tmpDir).href, capabilities: {} });
    client.notify('initialized', {});
    client.notify('textDocument/didOpen', {
      textDocument: { uri: fileUri, languageId: 'dew', version: 1, text: sample },
    });
    const diag = await client.waitForDiagnostics(fileUri);
    assert.equal(diag.length, 0, `Unexpected LSP diagnostics on general arrays/structs: ${JSON.stringify(diag)}`);

    // Hover on `e` inside `for e in g.edges` should report `Edge`
    const eHover = await client.request('textDocument/hover', {
      textDocument: { uri: fileUri },
      position: { line: 15, character: 24 }, // `e` in `e.weight`
    });
    assert.ok(eHover && eHover.contents.value.includes('Edge'), `Expected Edge hover on for-loop var e, got ${JSON.stringify(eHover)}`);

    // Hover on `ev` inside `for ev in view` (&Array<Edge>) should report `Edge` without trailing `>`
    const evHover = await client.request('textDocument/hover', {
      textDocument: { uri: fileUri },
      position: { line: 18, character: 24 }, // `ev` in `ev.weight`
    });
    assert.ok(evHover && evHover.contents.value.includes('Edge') && !evHover.contents.value.includes('Edge>'),
      `Expected clean Edge hover on &Array<Edge> loop var ev, got ${JSON.stringify(evHover)}`);

    // Dot-completion on `ev.` inside `for ev in view` should offer `from`, `to`, `weight`
    const evComp = await client.request('textDocument/completion', {
      textDocument: { uri: fileUri },
      position: { line: 18, character: 27 }, // right after `ev.`
    });
    const evLabels = new Set(evComp.map((c) => c.label));
    assert.ok(evLabels.has('from') && evLabels.has('to') && evLabels.has('weight'),
      `Expected Edge fields on ev., got ${[...evLabels]}`);

    // Hover on tuple loop vars `a` (U32) and `b` (U64) inside `for (a, b) in pairs`
    const aHover = await client.request('textDocument/hover', {
      textDocument: { uri: fileUri },
      position: { line: 21, character: 17 }, // `a` in `let _x = a;`
    });
    assert.ok(aHover && aHover.contents.value.includes('U32'), `Expected U32 hover on tuple var a, got ${JSON.stringify(aHover)}`);
    const bHover = await client.request('textDocument/hover', {
      textDocument: { uri: fileUri },
      position: { line: 22, character: 17 }, // `b` in `let _y = b;`
    });
    assert.ok(bHover && bHover.contents.value.includes('U64'), `Expected U64 hover on tuple var b, got ${JSON.stringify(bHover)}`);

    // Dot-completion on `e.` inside `for e in g.edges` should offer `from`, `to`, `weight`
    const eComp = await client.request('textDocument/completion', {
      textDocument: { uri: fileUri },
      position: { line: 15, character: 26 }, // right after `e.`
    });
    const eLabels = new Set(eComp.map((c) => c.label));
    assert.ok(eLabels.has('from') && eLabels.has('to') && eLabels.has('weight'),
      `Expected Edge fields on e., got ${[...eLabels]}`);

    // Dot-completion on `g.nodes.` should offer `len`, `length`, `push`
    const nodesComp = await client.request('textDocument/completion', {
      textDocument: { uri: fileUri },
      position: { line: 12, character: 12 }, // right after `g.nodes.`
    });
    const nLabels = new Set(nodesComp.map((c) => c.label));
    assert.ok(nLabels.has('len') && nLabels.has('length') && nLabels.has('push'),
      `Expected Array members on g.nodes., got ${[...nLabels]}`);

    await client.request('shutdown');
    client.notify('exit');
  } finally {
    child.kill();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testTypeNamespacedFunctionsLsp() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-nsfn-'));
  const libPath = path.join(tmpDir, 'point.dew');
  const filePath = path.join(tmpDir, 'nsfn.dew');
  const libUri = pathToFileURL(libPath).href;
  const fileUri = pathToFileURL(filePath).href;
  const libSrc = [
    'pub struct Point {',
    '    x: U32',
    '    y: U32',
    '}',
    '',
    'pub fn Point::new(x: U32, y: U32) -> Point {',
    '    Point::{ x: x; y: y }',
    '}',
    '',
    'pub fn Point::sum(p: Point) -> U32 {',
    '    p.x + p.y',
    '}',
    '',
    'pub fn Point::add_k(p: Point, k: U32) -> U32 {',
    '    p.x + p.y + k',
    '}',
    '',
    'pub fn score(p: Point) -> U32 {',
    '    p.x',
    '}',
    '',
    'pub fn u32::triple(x: U32) -> U32 {',
    '    x * 3u32',
    '}',
    '',
  ].join('\n');
  const src = [
    'fn Array::add<t>(val: &Array<t>, a: t) -> U32 {',
    '    val.push(a)',
    '}',
    '',
    'pub fn main() -> I32 {',
    '    let p = Point::new(20u32, 22u32);',
    '    let s = p.sum();',
    '    let k = p.add_k(5u32);',
    '    let c = Point::new(1u32, 2u32).sum();',
    '    let t = U32::triple(4u32);',
    '    let xs: Array<U32> = [1u32];',
    '    let n = Array::add(&xs, 2u32);',
    '    let m = xs.add(3u32);',
    '    if s == 42u32 && k == 47u32 && c == 3u32 && t == 12u32 && n == 2u32 && m == 3u32 { 0 } else { 1 }',
    '}',
    '',
  ].join('\n');
  fs.writeFileSync(libPath, libSrc, 'utf8');
  fs.writeFileSync(filePath, src, 'utf8');

  const child = spawn(process.execPath, [SERVER_PATH], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
  });
  const client = new LspTestClient(child);
  try {
    await client.request('initialize', {
      processId: process.pid,
      rootUri: pathToFileURL(tmpDir).href,
      capabilities: {},
    });
    client.notify('initialized', {});
    client.notify('textDocument/didOpen', {
      textDocument: { uri: libUri, languageId: 'dew', version: 1, text: libSrc },
    });
    assert.deepEqual(await client.waitForDiagnostics(libUri), []);
    client.clearNotifications();
    client.notify('textDocument/didOpen', {
      textDocument: { uri: fileUri, languageId: 'dew', version: 1, text: src },
    });
    const diags = await client.waitForDiagnostics(fileUri);
    assert.deepEqual(diags, [], `Expected 0 diagnostics for type-namespaced functions, got ${JSON.stringify(diags)}`);

    // Cross-file go-to-definition on `Point::new` (line 5, `new` at col 19)
    const defNew = await client.request('textDocument/definition', {
      textDocument: { uri: fileUri },
      position: { line: 5, character: 20 },
    });
    assert.ok(defNew && defNew.uri === libUri && defNew.range.start.line === 5, `Expected def of Point::new in point.dew:5, got ${JSON.stringify(defNew)}`);

    // Cross-file go-to-definition on `p.sum()` (line 6, `sum` at col 14)
    const defSum = await client.request('textDocument/definition', {
      textDocument: { uri: fileUri },
      position: { line: 6, character: 15 },
    });
    assert.ok(defSum && defSum.uri === libUri && defSum.range.start.line === 9, `Expected def of Point::sum in point.dew:9, got ${JSON.stringify(defSum)}`);

    // Chained call go-to-definition: `Point::new(1u32, 2u32).sum()` (line 8, `sum` at col 35)
    const defChain = await client.request('textDocument/definition', {
      textDocument: { uri: fileUri },
      position: { line: 8, character: 36 },
    });
    assert.ok(defChain && defChain.uri === libUri && defChain.range.start.line === 9, `Expected chained def of .sum() in point.dew:9, got ${JSON.stringify(defChain)}`);

    // Lowercase built-in canonicalization: `U32::triple` -> `fn u32::triple` (line 9, `triple` at col 17)
    const defCanon = await client.request('textDocument/definition', {
      textDocument: { uri: fileUri },
      position: { line: 9, character: 18 },
    });
    assert.ok(defCanon && defCanon.uri === libUri && defCanon.range.start.line === 21, `Expected U32::triple -> u32::triple at point.dew:21, got ${JSON.stringify(defCanon)}`);

    // Hover on `Array::add` (line 11, `add` at col 19)
    const hoverAdd = await client.request('textDocument/hover', {
      textDocument: { uri: fileUri },
      position: { line: 11, character: 20 },
    });
    assert.ok(hoverAdd && hoverAdd.contents.value.includes('add'), `Expected hover on Array::add, got ${JSON.stringify(hoverAdd)}`);

    // Go-to-definition on `xs.add(3u32)` (line 12, `add` at col 15)
    const defDotAdd = await client.request('textDocument/definition', {
      textDocument: { uri: fileUri },
      position: { line: 12, character: 16 },
    });
    assert.ok(defDotAdd && defDotAdd.range.start.line === 0, `Expected def of xs.add on line 0, got ${JSON.stringify(defDotAdd)}`);

    // Cross-file find references on `Point::sum` from point.dew (line 9, `sum` at col 14)
    const refsSum = await client.request('textDocument/references', {
      textDocument: { uri: libUri },
      position: { line: 9, character: 15 },
      context: { includeDeclaration: true },
    });
    assert.ok(refsSum.some((r) => r.uri === fileUri && r.range.start.line === 6), `Expected cross-file ref to p.sum(), got ${JSON.stringify(refsSum)}`);
    assert.ok(refsSum.some((r) => r.uri === fileUri && r.range.start.line === 8), `Expected cross-file ref to chained .sum(), got ${JSON.stringify(refsSum)}`);

    // Rename `Point::sum` -> `score` (allowed despite free fn `score`!) must ONLY replace `sum` span in `pub fn Point::sum`, preserving `Point::`
    const renameSum = await client.request('textDocument/rename', {
      textDocument: { uri: libUri },
      position: { line: 9, character: 15 },
      newName: 'score',
    });
    const libEdits = renameSum.changes[libUri] || [];
    assert.equal(libEdits.length, 1, `Expected 1 edit in point.dew, got ${JSON.stringify(libEdits)}`);
    assert.equal(libEdits[0].range.start.line, 9);
    assert.equal(libEdits[0].range.start.character, 14, `Rename must preserve Point:: prefix, got ${JSON.stringify(libEdits[0])}`);
    assert.equal(libEdits[0].range.end.character, 17);
    assert.ok((renameSum.changes[fileUri] || []).length >= 2, `Expected >=2 call-site edits in nsfn.dew, got ${JSON.stringify(renameSum.changes)}`);

    // Rename `struct Point` -> `Vec2` must also rename `Point` in `pub fn Point::new` and `pub fn Point::sum`
    const renamePt = await client.request('textDocument/rename', {
      textDocument: { uri: libUri },
      position: { line: 0, character: 12 },
      newName: 'Vec2',
    });
    const ptLibLines = (renamePt.changes[libUri] || []).map((e) => e.range.start.line);
    assert.ok(ptLibLines.includes(5) && ptLibLines.includes(9), `Expected struct rename to update Point::new and Point::sum, got lines ${JSON.stringify(ptLibLines)}`);

    // Signature help on `Point::new(20u32, 22u32)` (line 5, col 31 = 2nd arg) and `p.add_k(5u32)` (line 7, col 21 = 2nd param after receiver)
    const sigNs = await client.request('textDocument/signatureHelp', {
      textDocument: { uri: fileUri },
      position: { line: 5, character: 31 },
    });
    assert.ok(sigNs && sigNs.signatures.length === 1 && sigNs.activeParameter === 1, `Expected Point::new sigHelp active=1, got ${JSON.stringify(sigNs)}`);

    const sigDot = await client.request('textDocument/signatureHelp', {
      textDocument: { uri: fileUri },
      position: { line: 7, character: 21 },
    });
    assert.ok(sigDot && sigDot.signatures.length === 1 && sigDot.activeParameter === 1, `Expected p.add_k sigHelp active=1, got ${JSON.stringify(sigDot)}`);

    // Dot completion on `p.` (line 6, col 14) offers both fields (`x`, `y`) and methods (`sum`, `add_k`)
    const compDot = await client.request('textDocument/completion', {
      textDocument: { uri: fileUri },
      position: { line: 6, character: 14 },
    });
    const dotLabels = new Set(compDot.map((c) => c.label));
    assert.ok(dotLabels.has('x') && dotLabels.has('y') && dotLabels.has('sum') && dotLabels.has('add_k'),
      `Expected Point fields and methods on p., got ${[...dotLabels]}`);

    // Qualified completion after `Point::`, `U32::`, and `Array::`
    const compNs = await client.request('textDocument/completion', {
      textDocument: { uri: fileUri },
      position: { line: 5, character: 19 },
    });
    const nsLabels = new Set(compNs.map((c) => c.label));
    assert.ok(nsLabels.has('new') && nsLabels.has('sum'), `Expected Point::new and Point::sum in completion, got ${[...nsLabels]}`);

    const compU32 = await client.request('textDocument/completion', {
      textDocument: { uri: fileUri },
      position: { line: 9, character: 17 },
    });
    assert.ok(compU32.some((c) => c.label === 'triple'), `Expected u32::triple under U32:: completion, got ${JSON.stringify(compU32)}`);

    const compArrNs = await client.request('textDocument/completion', {
      textDocument: { uri: fileUri },
      position: { line: 11, character: 19 },
    });
    const arrNsLabels = new Set(compArrNs.map((c) => c.label));
    assert.ok(arrNsLabels.has('add'), `Expected Array::add in completion, got ${[...arrNsLabels]}`);

    // Verify canonical Wasm stdlib scanner on type-namespaced & spawn forms
    const { loadDewEngine } = await import('../server/lsp.mjs');
    const { scanDewSource, scanDewSourceWasm } = await import('../server/stdlib-resolve.mjs');
    const engine = await loadDewEngine(MODULE_PATH);
    const probeSrc = [
      'extern "C" fn f64::sqrt(x: F64) -> F64;',
      'static mut write: I32 = 0;',
      'pub fn main() -> I32 {',
      '    let mut request = 1;',
      '    let t = spawn u32::popcount(7u32);',
      '    let _ = Array::<U32>::reverse(&xs);',
      '    let _ = HashMap::<U64, U64>::new().len();',
      '    0',
      '}',
    ].join('\n');
    const wScan = scanDewSourceWasm(probeSrc, engine);
    const dScan = scanDewSource(probeSrc, engine);
    assert.deepEqual([...wScan.decls].sort(), [...dScan.decls].sort());
    assert.deepEqual([...wScan.refs].sort(), [...dScan.refs].sort());
    assert.equal(wScan.isFreestanding, dScan.isFreestanding);
    assert.ok(wScan.decls.has('F64::sqrt'), 'extern fn f64::sqrt must canonicalize to F64::sqrt');
    assert.ok(wScan.decls.has('write'), 'static mut write must record write in decls');
    assert.ok(wScan.refs.has('U32::popcount'), 'spawn u32::popcount must emit U32::popcount');
    assert.ok(wScan.refs.has('Array::reverse'), 'Array::<U32>::reverse must emit Array::reverse');
    assert.ok(!wScan.refs.has('request'), 'let mut request must not emit request ref');

    await client.request('shutdown');
    client.notify('exit');
  } finally {
    child.kill();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testWave3cLspRegressions() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-wave3c-'));
  try {
    // Bug #46: unterminated /* comment at EOF must not leak final byte as live syntax.
    const cmtPath = path.join(tmpDir, 'unterminated.dew');
    const cmtSrc = 'pub fn f() -> U32 {\n    1u32\n}\n/* unterminated\n}';
    fs.writeFileSync(cmtPath, cmtSrc);

    // Bug #66: cross-file dot-method CodeLens when receiver factory lives in a sibling
    // file that never mentions the method name.
    const typesPath = path.join(tmpDir, 'types.dew');
    const methodsPath = path.join(tmpDir, 'methods.dew');
    const callerPath = path.join(tmpDir, 'caller.dew');
    const typesSrc = 'pub struct Boxed {\n    val: U32\n}\npub fn make_boxed() -> Boxed {\n    Boxed::{ val: 7u32 }\n}\n';
    const methodsSrc = 'pub fn Boxed::read_val(b: Boxed) -> U32 {\n    b.val\n}\n';
    const callerSrc = 'pub fn main() -> U32 {\n    let b = make_boxed();\n    b.read_val()\n}\n';
    fs.writeFileSync(typesPath, typesSrc);
    fs.writeFileSync(methodsPath, methodsSrc);
    fs.writeFileSync(callerPath, callerSrc);

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
    });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', {
        processId: null,
        rootUri: pathToFileURL(tmpDir).toString(),
        capabilities: {},
      });
      client.notify('initialized', {});

      const cmtUri = pathToFileURL(cmtPath).toString();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: cmtUri, languageId: 'dew', version: 1, text: cmtSrc },
      });
      const folds = await client.request('textDocument/foldingRange', {
        textDocument: { uri: cmtUri },
      });
      assert.ok(Array.isArray(folds) && folds.some((r) => r.startLine === 3 && r.endLine === 4),
        `expected comment fold across lines 3..4, got ${JSON.stringify(folds)}`);

      const methodsUri = pathToFileURL(methodsPath).toString();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: methodsUri, languageId: 'dew', version: 1, text: methodsSrc },
      });
      const lenses = await client.request('textDocument/codeLens', {
        textDocument: { uri: methodsUri },
      });
      const refLens = lenses.find((l) => l.command && l.command.title && l.command.title.includes('reference'));
      assert.ok(refLens && refLens.command.title === '1 reference',
        `expected 1 reference CodeLens for Boxed::read_val, got ${JSON.stringify(lenses)}`);

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testUnaryRefTypesLsp() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-unary-ref-'));
  try {
    const filePath = path.join(tmpDir, 'unary_ref.dew');
    const src = [
      'struct Point {',
      '    x: U32',
      '    y: U32',
      '}',
      'type PtBuf = &Array<Point>',
      'fn Array::count_items<t>(self: &Array<t>) -> U32 {',
      '    self.len',
      '}',
      'fn inspect(pts: &Array<Point>, r: &U32, alias_buf: PtBuf) -> U32 {',
      '    let val = ref_get(r);',
      '    let mut total = val;',
      '    for p in pts {',
      '        total = total + p.x;',
      '    }',
      '    let n = pts.count_items();',
      '    let m = alias_buf.len;',
      '    total + n + m',
      '}',
    ].join('\n') + '\n';
    fs.writeFileSync(filePath, src);

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
    });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', {
        processId: null,
        rootUri: pathToFileURL(tmpDir).toString(),
        capabilities: {},
      });
      client.notify('initialized', {});

      const uri = pathToFileURL(filePath).toString();
      client.notify('textDocument/didOpen', {
        textDocument: { uri, languageId: 'dew', version: 1, text: src },
      });
      const diags = await client.waitForDiagnostics(uri);
      const errors = (diags || []).filter((d) => d.severity === 1);
      assert.equal(errors.length, 0, `expected zero diagnostics for &T syntax, got ${JSON.stringify(errors)}`);

      // Hover on `pts` parameter should display `&Array<Point>`
      const ptsHover = await client.request('textDocument/hover', {
        textDocument: { uri },
        position: { line: 8, character: 11 },
      });
      assert.ok(
        ptsHover && ptsHover.contents && String(ptsHover.contents.value || ptsHover.contents).includes('&Array<Point>'),
        `expected &Array<Point> in hover for pts, got ${JSON.stringify(ptsHover)}`,
      );

      // Hover on `val` (`let val = ref_get(r)` where `r: &U32`) should infer `U32`
      const valHover = await client.request('textDocument/hover', {
        textDocument: { uri },
        position: { line: 9, character: 9 },
      });
      assert.ok(
        valHover && valHover.contents && String(valHover.contents.value || valHover.contents).includes('U32'),
        `expected U32 in hover for ref_get(r: &U32), got ${JSON.stringify(valHover)}`,
      );

      // Go-to-definition on `Point` inside `&Array<Point>` should jump to `struct Point` (line 0)
      const ptDef = await client.request('textDocument/definition', {
        textDocument: { uri },
        position: { line: 8, character: 24 },
      });
      const ptLoc = Array.isArray(ptDef) ? ptDef[0] : ptDef;
      assert.ok(ptLoc && ptLoc.range && ptLoc.range.start.line === 0,
        `expected Point in &Array<Point> to jump to line 0, got ${JSON.stringify(ptDef)}`);

      // Go-to-definition on `pts.count_items()` should jump to `fn Array::count_items` (line 5)
      const methDef = await client.request('textDocument/definition', {
        textDocument: { uri },
        position: { line: 14, character: 18 },
      });
      const methLoc = Array.isArray(methDef) ? methDef[0] : methDef;
      assert.ok(methLoc && methLoc.range && methLoc.range.start.line === 5,
        `expected pts.count_items() to jump to line 5, got ${JSON.stringify(methDef)}`);

      // Completion on `p.` inside `for p in pts` (`pts: &Array<Point>`) should include Point fields `x`, `y`
      const pComp = await client.request('textDocument/completion', {
        textDocument: { uri },
        position: { line: 12, character: 26 },
      });
      const pItems = Array.isArray(pComp) ? pComp : (pComp && pComp.items) || [];
      assert.ok(pItems.some((it) => it.label === 'x') && pItems.some((it) => it.label === 'y'),
        `expected Point field completions on for-loop elem of &Array<Point>, got ${JSON.stringify(pItems.map((i) => i.label))}`);

      // Completion on `pts.` (`&Array<Point>`) should include `len`, `push`, and `count_items`
      const ptsComp = await client.request('textDocument/completion', {
        textDocument: { uri },
        position: { line: 14, character: 16 },
      });
      const ptsItems = Array.isArray(ptsComp) ? ptsComp : (ptsComp && ptsComp.items) || [];
      assert.ok(
        ptsItems.some((it) => it.label === 'len') &&
        ptsItems.some((it) => it.label === 'push') &&
        ptsItems.some((it) => it.label === 'count_items'),
        `expected Array built-in and method completions on &Array<Point>, got ${JSON.stringify(ptsItems.map((i) => i.label))}`,
      );

      // Type-position completion after `&` (`fn incomplete(x: &, y: U32) -> U32`) + parameter recovery
      const editPath = path.join(tmpDir, 'incomplete_amp.dew');
      const editUri = pathToFileURL(editPath).toString();
      const editSrc = 'struct Item { v: U32 }\nfn incomplete(x: &, y: U32) -> U32 {\n    y\n}\n';
      fs.writeFileSync(editPath, editSrc);
      client.notify('textDocument/didOpen', {
        textDocument: { uri: editUri, languageId: 'dew', version: 1, text: editSrc },
      });
      await client.waitForDiagnostics(editUri);
      const ampComp = await client.request('textDocument/completion', {
        textDocument: { uri: editUri },
        position: { line: 1, character: 18 },
      });
      const ampItems = Array.isArray(ampComp) ? ampComp : (ampComp && ampComp.items) || [];
      assert.ok(
        ampItems.some((it) => it.label === 'U32') &&
        ampItems.some((it) => it.label === 'Array') &&
        ampItems.some((it) => it.label === 'Item'),
        `expected built-in and user type completions after &: got ${JSON.stringify(ampItems.map((i) => i.label))}`,
      );
      const yHover = await client.request('textDocument/hover', {
        textDocument: { uri: editUri },
        position: { line: 2, character: 4 },
      });
      assert.ok(
        yHover && yHover.contents && String(yHover.contents.value || yHover.contents).includes('U32'),
        `expected parameter y to recover and hover as U32 after incomplete x: &,: got ${JSON.stringify(yHover)}`,
      );

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testDewdropWasmCliPathDisambiguation() {
  const { prepareCliInputs } = await import('../server/dewdrop-wasm.mjs');
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-wasm-cli-paths-'));
  try {
    const dirA = path.join(tmpDir, 'a');
    const dirB = path.join(tmpDir, 'b');
    const workDir = path.join(tmpDir, 'work');
    fs.mkdirSync(dirA);
    fs.mkdirSync(dirB);
    fs.mkdirSync(workDir);
    const fileA = path.join(dirA, 'main.dew');
    const fileB = path.join(dirB, 'main.dew');
    const fileRel = path.join(workDir, 'main.dew');
    fs.writeFileSync(fileA, 'pub fn a() -> U32 { 1u32 }\n');
    fs.writeFileSync(fileB, 'pub fn b() -> U32 { 2u32 }\n');
    fs.writeFileSync(fileRel, 'pub fn rel() -> U32 { 3u32 }\n');

    const res = prepareCliInputs(['--target=x86_64', fileA, fileB], workDir);
    assert.equal(Object.keys(res.files).length, 2, 'colliding absolute basenames must not overwrite each other');
    assert.notEqual(res.compilerArgs[1], res.compilerArgs[2]);
    assert.equal(res.files[res.compilerArgs[1]].toString(), 'pub fn a() -> U32 { 1u32 }\n');
    assert.equal(res.files[res.compilerArgs[2]].toString(), 'pub fn b() -> U32 { 2u32 }\n');

    const mixed = prepareCliInputs([fileA, 'main.dew'], workDir);
    assert.equal(Object.keys(mixed.files).length, 2, 'absolute and relative files with same basename must not collide');
    assert.notEqual(mixed.compilerArgs[0], mixed.compilerArgs[1]);
    assert.equal(mixed.files[mixed.compilerArgs[0]].toString(), 'pub fn a() -> U32 { 1u32 }\n');
    assert.equal(mixed.files[mixed.compilerArgs[1]].toString(), 'pub fn rel() -> U32 { 3u32 }\n');
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testStrViewAndLocalKeywordLsp() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-strview-local-'));
  try {
    const filePath = path.join(tmpDir, 'strview_local.dew');
    const src = [
      'local fn StrView::len(v: StrView) -> U32 {',
      '    v.len',
      '}',
      'pub fn measure(v: StrView) -> U32 {',
      '    StrView::len(v)',
      '}',
    ].join('\n') + '\n';
    fs.writeFileSync(filePath, src, 'utf8');

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
    });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', {
        processId: process.pid,
        rootUri: pathToFileURL(tmpDir).toString(),
        capabilities: {},
      });
      client.notify('initialized', {});

      const uri = pathToFileURL(filePath).toString();
      client.notify('textDocument/didOpen', {
        textDocument: { uri, languageId: 'dew', version: 1, text: src },
      });
      const diags = await client.waitForDiagnostics(uri);
      assert.deepEqual(diags, [], `expected zero diagnostics for StrView::len and local fn, got ${JSON.stringify(diags)}`);

      // Hover on `StrView` in `v: StrView` (line 3, col 19) returns built-in StrView documentation.
      const hoverStrView = await client.request('textDocument/hover', {
        textDocument: { uri },
        position: { line: 3, character: 19 },
      });
      assert.ok(
        hoverStrView && hoverStrView.contents && String(hoverStrView.contents.value || hoverStrView.contents).includes('Non-owning read-only byte/UTF-8 view'),
        `expected StrView built-in hover doc, got ${JSON.stringify(hoverStrView)}`,
      );

      // Renaming `measure` to built-in type `StrView` or keyword `local` must fail with JSON-RPC -32602.
      await assert.rejects(
        () => client.request('textDocument/rename', {
          textDocument: { uri },
          position: { line: 3, character: 8 },
          newName: 'StrView',
        }),
        (err) => err.code === -32602,
      );
      await assert.rejects(
        () => client.request('textDocument/rename', {
          textDocument: { uri },
          position: { line: 3, character: 8 },
          newName: 'local',
        }),
        (err) => err.code === -32602,
      );

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testFormalProofSyntaxLsp() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-proof-'));
  try {
    fs.writeFileSync(path.join(tmpDir, 'dew.json'), '{}\n', 'utf8');
    const mainPath = path.join(tmpDir, 'proofs.dew');
    const uri = pathToFileURL(mainPath).href;
    const src = [
      'spec fn doubled(x: U32) -> U32 {',
      '    x + x',
      '}',
      '',
      'fn clamp_u32(x: U32, lo: U32, hi: U32) -> U32 {',
      '    requires lo <= hi',
      '    returns(res => res >= lo && res <= hi)',
      '    guard lo == hi return lo',
      '    if x < lo { lo } else if x > hi { hi } else { x }',
      '}',
      '',
      'fn sum_to(n: U32) -> U32 {',
      '    requires n <= 16u32',
      '    returns(out => out <= 16u32)',
      '    var i = 0u32',
      '    while i < n {',
      '        invariant i <= n',
      '        decreases n - i',
      '        i = i + 1u32',
      '    }',
      '    proof {',
      '        prove i == n',
      '    }',
      '    i',
      '}',
      '',
      'lemma doubled_even(k: U32) {',
      '    requires k < 32u32',
      '    prove doubled(k) == k + k',
      '    by bmc(32)',
      '}',
      '',
      'proof "clamp and forall" {',
      '    let v = clamp_u32(100u32, 10u32, 50u32)',
      '    prove v == 50u32',
      '    prove forall(idx: U32 in 0u32..4u32, doubled(idx) == idx + idx)',
      '}',
      '',
      'test "smoke" {',
      '    assert(sum_to(4u32) == 4u32)',
      '}',
      '',
    ].join('\n');
    fs.writeFileSync(mainPath, src, 'utf8');

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
    });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', {
        processId: process.pid,
        rootUri: pathToFileURL(tmpDir).href,
        capabilities: {},
      });
      client.notify('initialized', {});
      client.notify('textDocument/didOpen', {
        textDocument: { uri, languageId: 'dew', version: 1, text: src },
      });

      const diags = await client.waitForDiagnostics(uri);
      assert.deepEqual(
        diags,
        [],
        `expected zero diagnostics for full formal proof syntax (returns/forall binders, guard after requires/returns, by bmc, proof blocks), got ${JSON.stringify(diags)}`,
      );

      // Hover on `res` inside `returns(res => res >= lo && res <= hi)` resolves its return type `U32`.
      const hoverRes = await client.request('textDocument/hover', {
        textDocument: { uri },
        position: { line: 6, character: 20 },
      });
      assert.ok(
        hoverRes && String(hoverRes.contents?.value || '').includes('let res: U32'),
        `expected hover on returns binder 'res' with return type U32, got ${JSON.stringify(hoverRes)}`,
      );

      // Hover on `idx` inside `forall(idx: U32 in 0u32..4u32, doubled(idx) == idx + idx)` resolves `U32`.
      const hoverIdx = await client.request('textDocument/hover', {
        textDocument: { uri },
        position: { line: 35, character: 50 },
      });
      assert.ok(
        hoverIdx && String(hoverIdx.contents?.value || '').includes('let idx: U32'),
        `expected hover on forall binder 'idx' with type U32, got ${JSON.stringify(hoverIdx)}`,
      );

      // Hover on proof keywords (`requires`, `returns`, `invariant`, `decreases`, `lemma`, `bmc`, `proof`).
      for (const [label, line, character, needle] of [
        ['requires', 5, 6, 'precondition'],
        ['returns', 6, 6, 'postcondition'],
        ['invariant', 16, 10, 'Loop header invariant'],
        ['decreases', 17, 10, 'termination measure'],
        ['lemma', 26, 2, 'lemma'],
        ['by', 29, 5, 'bmc'],
        ['bmc', 29, 8, 'Bounded model checking'],
        ['proof', 32, 2, 'Proof-only'],
      ]) {
        const hv = await client.request('textDocument/hover', {
          textDocument: { uri },
          position: { line, character },
        });
        assert.ok(
          hv && String(hv.contents?.value || '').includes(needle),
          `expected hover doc for '${label}' containing '${needle}', got ${JSON.stringify(hv)}`,
        );
      }

      // Completions include proof keywords.
      const comps = await client.request('textDocument/completion', {
        textDocument: { uri },
        position: { line: 21, character: 8 },
      });
      const compLabels = new Set((Array.isArray(comps) ? comps : comps?.items || []).map((c) => c.label));
      for (const kw of ['requires', 'returns', 'invariant', 'decreases', 'prove', 'lemma', 'proof', 'spec', 'forall', 'old', 'bmc']) {
        assert.ok(compLabels.has(kw), `expected proof keyword '${kw}' in completions`);
      }

      // Semantic tokens classify contextual `returns`, `proof`, `by`, `bmc` as keywords (type 1).
      const sem = await client.request('textDocument/semanticTokens/full', {
        textDocument: { uri },
      });
      const decoded = [];
      let sLine = 0;
      let sCol = 0;
      for (let i = 0; i + 4 < sem.data.length; i += 5) {
        const dl = sem.data[i];
        const dc = sem.data[i + 1];
        sLine += dl;
        sCol = dl === 0 ? sCol + dc : dc;
        decoded.push({ line: sLine, col: sCol, len: sem.data[i + 2], type: sem.data[i + 3] });
      }
      assert.ok(decoded.some((t) => t.line === 6 && t.col === 4 && t.len === 7 && t.type === 1), 'returns must be keyword token');
      assert.ok(decoded.some((t) => t.line === 29 && t.col === 4 && t.len === 2 && t.type === 1), 'by must be keyword token');
      assert.ok(decoded.some((t) => t.line === 29 && t.col === 7 && t.len === 3 && t.type === 1), 'bmc must be keyword token');
      assert.ok(decoded.some((t) => t.line === 32 && t.col === 0 && t.len === 5 && t.type === 1), 'proof must be keyword token');

      // CodeLens distinguishes `proof "..."` ("Run Proof" -> dewdrop.proveProject) from `test "..."` ("Run Test").
      const lenses = await client.request('textDocument/codeLens', {
        textDocument: { uri },
      });
      const proofLens = lenses.find((l) => l.range.start.line === 32);
      const testLens = lenses.find((l) => l.range.start.line === 38);
      assert.ok(
        proofLens && proofLens.command.title === 'Run Proof' && proofLens.command.command === 'dewdrop.proveProject',
        `expected 'Run Proof' CodeLens for proof block, got ${JSON.stringify(proofLens)}`,
      );
      assert.ok(
        testLens && testLens.command.title === 'Run Test' && testLens.command.command === 'dewdrop.runTest',
        `expected 'Run Test' CodeLens for test block, got ${JSON.stringify(testLens)}`,
      );

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testPhase6LeanProofInfoviewLsp() {
  const { computeProofInfoview, cacheProofNotesFromStderr, createLanguageService } = await import('../server/lsp.mjs');
  const leanSrc = [
    'pub spec enum ListSpec<T> {',
    '    Nil',
    '    Cons(T, Seq<T>)',
    '}',
    '',
    'spec fn sum_nat(a: MathNat, b: MathNat) -> MathNat {',
    '    a + b',
    '}',
    '',
    'theorem add_step(x: U32, m: Map<MathNat, Set<MathInt>>) {',
    '    requires x <= 10u32',
    '    have h1: x + 1u32 <= 11u32 by linear',
    '    have h2: x * x >= 0u32 by ring',
    '    have h3: (x & x) == x by bitvec',
    '    have h4: x == x by simp',
    '    calc {',
    '        x + 1u32 == 1u32 + x by linear',
    '    }',
    '    prove x + 1u32 <= 11u32 by linear',
    '    prove forall(i: MathNat in 0..4, sum_nat(i, 0) >= 0)',
    '    prove exists(k: MathInt, k >= 0)',
    '    witness 0',
    '    obtain(w, hw) = h1',
    '    prove old(x) == x',
    '    prove w == w',
    '}',
    '',
  ].join('\n');

  // Direct unit check for computeProofInfoview (works independent of Wasm rebuild).
  const iv = computeProofInfoview(leanSrc, 18);
  assert.equal(iv.found, true);
  assert.equal(iv.isProofLine, true);
  assert.equal(iv.declaration, 'theorem add_step');
  assert.equal(iv.goal, 'x + 1u32 <= 11u32');
  assert.equal(iv.tactic, 'linear');
  assert.ok(iv.hypotheses.some((h) => h.includes('x <= 10u32')), `expected requires hyp, got ${JSON.stringify(iv.hypotheses)}`);
  assert.ok(iv.hypotheses.some((h) => h.startsWith('h1 : x + 1u32 <= 11u32')), `expected have h1 hyp, got ${JSON.stringify(iv.hypotheses)}`);
  assert.ok(iv.markdown.includes('**Dewdrop Proof State** (`theorem add_step`)'));
  assert.ok(iv.markdown.includes('⊢ x + 1u32 <= 11u32  (by linear)'));

  // Regression: byte/char literals `b'}'`, `b'{'`, `b'"'` must not corrupt brace depth or string state.
  const charLitSrc = [
    'theorem char_brace_ok(c: U8) {',
    '    requires c == b\'}\' || c == b\'{\' || c == b\'"\'',
    '    let q = \'"\'',
    '    let y = x + 1u32;',
    '    prove c != 0u8',
    '}',
  ].join('\n');
  const ivChar = computeProofInfoview(charLitSrc, 4);
  assert.equal(ivChar.found, true);
  assert.equal(ivChar.isProofLine, true);
  assert.equal(ivChar.declaration, 'theorem char_brace_ok');
  assert.equal(ivChar.hypotheses.length, 1);
  // Regression: non-proof statement inside theorem has isProofLine === false and goal === null.
  const ivLet = computeProofInfoview(charLitSrc, 3);
  assert.equal(ivLet.found, true);
  assert.equal(ivLet.isProofLine, false);
  assert.equal(ivLet.goal, null);
  assert.equal(ivLet.declaration, 'theorem char_brace_ok');

  // Regression: `} else {` hypothesis scoping & `} theorem second(...) {` declaration reset.
  const branchAndResetSrc = [
    'theorem first(x: U32) {',
    '    requires x > 0u32',
    '    if x > 5u32 {',
    '        have h_then: x > 5u32 by linear',
    '    } else {',
    '        have h_else: x <= 5u32 by linear',
    '        prove x <= 5u32',
    '    }',
    '    prove x > 0u32',
    '} theorem second(y: U32) {',
    '    prove y == y',
    '}',
  ].join('\n');
  const ivElse = computeProofInfoview(branchAndResetSrc, 6);
  assert.ok(!ivElse.hypotheses.some((h) => h.startsWith('h_then')), `h_then leaked across } else {: ${JSON.stringify(ivElse.hypotheses)}`);
  assert.ok(ivElse.hypotheses.some((h) => h.startsWith('h_else')));
  const ivAfterIf = computeProofInfoview(branchAndResetSrc, 8);
  assert.ok(!ivAfterIf.hypotheses.some((h) => h.startsWith('h_else')));
  assert.equal(ivAfterIf.hypotheses.length, 1);
  const ivSecond = computeProofInfoview(branchAndResetSrc, 10);
  assert.equal(ivSecond.declaration, 'theorem second');
  assert.deepEqual(ivSecond.hypotheses, []);

  // Regression: `/* ... */` block comments between `prove` and `by linear`, trailing `;` on `returns(...)`,
  // multi-line `returns(\n ...)`, and multi-line `have h1:\n ...`.
  const multilineSrc = [
    'fn clamped(x: U32) -> U32 {',
    '    returns(r => r >= 0u32);',
    '    returns(',
    '        r => r <= 10u32',
    '    );',
    '    x',
    '}',
    'theorem ml_proof(x: U32) {',
    '    have h1:',
    '        x + 1u32 > x',
    '        by linear',
    '    prove x + 1u32 > x',
    '    /* block',
    '       comment */',
    '    by linear',
    '}',
  ].join('\n');
  const ivRetSemi = computeProofInfoview(multilineSrc, 1);
  assert.equal(ivRetSemi.goal, 'r => r >= 0u32');
  const ivRetMl = computeProofInfoview(multilineSrc, 2);
  assert.equal(ivRetMl.goal, 'r => r <= 10u32');
  const ivHaveMl = computeProofInfoview(multilineSrc, 8);
  assert.equal(ivHaveMl.goal, 'x + 1u32 > x');
  assert.equal(ivHaveMl.tactic, 'linear');
  const ivProveComment = computeProofInfoview(multilineSrc, 11);
  assert.equal(ivProveComment.goal, 'x + 1u32 > x');
  assert.equal(ivProveComment.tactic, 'linear');
  assert.ok(ivProveComment.hypotheses.some((h) => h.startsWith('h1 : x + 1u32 > x')), `expected multiline have h1, got ${JSON.stringify(ivProveComment.hypotheses)}`);
  const ivByComment = computeProofInfoview(multilineSrc, 14);
  assert.equal(ivByComment.goal, 'x + 1u32 > x');
  assert.equal(ivByComment.tactic, 'linear');

  // Regression: cacheProofNotesFromStderr URI keying (no basename collision), Windows drive paths, clearing on empty stderr.
  {
    const cache = new Map();
    const uriA = pathToFileURL('/virtual/projA/proofs.dew').href;
    const uriB = pathToFileURL('/virtual/projB/proofs.dew').href;
    const mapA = new Map([['proofs.dew', uriA]]);
    const mapB = new Map([['proofs.dew', uriB]]);
    cacheProofNotesFromStderr(cache, 'proofs.dew:5:2: [FAILED] goal state: x > 0', mapA, '/virtual/projA');
    assert.ok(cache.has(uriA));
    assert.ok(!cache.has(uriB), 'projA notes must not collide with projB');
    assert.ok(!cache.has('proofs.dew'), 'cache must never store bare basename keys');
    // Clearing on empty stderr for uriA removes stale notes.
    cacheProofNotesFromStderr(cache, '', mapA, '/virtual/projA');
    assert.ok(!cache.has(uriA), 'empty stderr must clear cached notes for batch URIs');
    // Subdirectory mapping & Windows drive prefix parsing.
    const uriSub = pathToFileURL('/virtual/projA/sub/proofs.dew').href;
    const mapSub = new Map([['sub/proofs.dew', uriSub]]);
    cacheProofNotesFromStderr(cache, 'sub/proofs.dew:3: [UNDECIDED] trace: timeout', mapSub, '/virtual/projA');
    assert.ok(cache.get(uriSub)?.has(2));
    // Windows drive prefix test.
    const winMap = new Map([['win/proofs.dew', 'file:///C:/repo/win/proofs.dew']]);
    cacheProofNotesFromStderr(cache, 'C:\\repo\\win\\proofs.dew:7:1: [FAILED] cex: x=0', winMap, 'C:\\repo');
    assert.ok(cache.get('file:///C:/repo/win/proofs.dew')?.has(6));
    // Ensure projB didn't get polluted.
    cacheProofNotesFromStderr(cache, '', mapB, '/virtual/projB');
    assert.ok(cache.get(uriSub)?.has(2), 'clearing projB must not clear projA/sub');
  }

  // Regression: handleCodeLens ignores `theorem` inside `/* ... */` and computes exact name columns.
  {
    const stubDew = {
      file_signature_hash: () => 1,
      analyze_diagnostics_file: () => [],
      query_code_lenses: () => [],
    };
    const svc = createLanguageService(stubDew, () => {});
    const tmpCl = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-cl-'));
    try {
      const clPath = path.join(tmpCl, 'cl_test.dew');
      const clUri = pathToFileURL(clPath).href;
      const clSrc = [
        '/* multi-line comment',
        'theorem fake_in_comment() {}',
        '*/',
        'local theorem cal() {}',
        'theorem rem() {}',
      ].join('\n');
      fs.writeFileSync(clPath, clSrc, 'utf8');
      svc.handleMessage({ method: 'textDocument/didOpen', params: { textDocument: { uri: clUri, version: 1, text: clSrc } } });
      const lenses = svc.handleMessage({ method: 'textDocument/codeLens', params: { textDocument: { uri: clUri } } });
      assert.equal(lenses.length, 2, `expected only 2 real theorem lenses, got ${JSON.stringify(lenses)}`);
      assert.equal(lenses[0].command.arguments[1], 'cal');
      assert.equal(lenses[0].range.start.line, 3);
      assert.equal(lenses[0].range.start.character, 14);
      assert.equal(lenses[0].range.end.character, 17);
      assert.equal(lenses[1].command.arguments[1], 'rem');
      assert.equal(lenses[1].range.start.line, 4);
      assert.equal(lenses[1].range.start.character, 8);
      assert.equal(lenses[1].range.end.character, 11);
    } finally {
      fs.rmSync(tmpCl, { recursive: true, force: true });
    }
  }

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-lean-infoview-'));
  try {
    fs.writeFileSync(path.join(tmpDir, 'dew.json'), '{}\n', 'utf8');
    const mainPath = path.join(tmpDir, 'lean_proofs.dew');
    const uri = pathToFileURL(mainPath).href;
    fs.writeFileSync(mainPath, leanSrc, 'utf8');

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
    });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', {
        processId: process.pid,
        rootUri: pathToFileURL(tmpDir).href,
        capabilities: {},
      });
      client.notify('initialized', {});
      client.notify('textDocument/didOpen', {
        textDocument: { uri, languageId: 'dew', version: 1, text: leanSrc },
      });

      const diags = await client.waitForDiagnostics(uri);
      assert.deepEqual(
        diags,
        [],
        `expected zero diagnostics for Phase 1-6 proof constructs, got ${JSON.stringify(diags)}`,
      );

      // Hover on `prove x + 1u32 <= 11u32 by linear` returns Lean-style Dewdrop Proof State.
      const hoverProve = await client.request('textDocument/hover', {
        textDocument: { uri },
        position: { line: 18, character: 6 },
      });
      const hoverText = String(hoverProve?.contents?.value || '');
      assert.ok(hoverText.includes('**Dewdrop Proof State**'), `expected Proof State header in hover, got ${hoverText}`);
      assert.ok(hoverText.includes('h1 : x + 1u32 <= 11u32'), `expected active hypothesis h1 in hover, got ${hoverText}`);
      assert.ok(hoverText.includes('⊢ x + 1u32 <= 11u32'), `expected turnstile goal in hover, got ${hoverText}`);

      // Custom request `dewdrop/proofGoal` returns structured proof state.
      const goalResp = await client.request('dewdrop/proofGoal', {
        textDocument: { uri },
        position: { line: 18, character: 6 },
      });
      assert.equal(goalResp.found, true);
      assert.equal(goalResp.declaration, 'theorem add_step');
      assert.equal(goalResp.goal, 'x + 1u32 <= 11u32');
      assert.equal(goalResp.tactic, 'linear');
      assert.ok(Array.isArray(goalResp.hypotheses) && goalResp.hypotheses.length >= 2);
      assert.ok(goalResp.markdown.includes('**Dewdrop Proof State**'));

      // CodeLens emits "Run Proof" on `theorem add_step`.
      const lenses = await client.request('textDocument/codeLens', {
        textDocument: { uri },
      });
      const thmLens = lenses.find((l) => l.range.start.line === 9 && l.command?.title === 'Run Proof');
      assert.ok(
        thmLens && thmLens.command.command === 'dewdrop.proveProject',
        `expected 'Run Proof' CodeLens for theorem declaration, got ${JSON.stringify(lenses)}`,
      );

      // Hover on proof math types returns clean built-in type docs.
      for (const [label, line, character] of [
        ['Seq', 2, 13],
        ['MathNat', 5, 20],
        ['Map', 9, 28],
        ['Set', 9, 41],
        ['MathInt', 9, 46],
      ]) {
        const hv = await client.request('textDocument/hover', {
          textDocument: { uri },
          position: { line, character },
        });
        assert.ok(
          hv && String(hv.contents?.value || '').includes(`type ${label}`),
          `expected hover for proof math type '${label}', got ${JSON.stringify(hv)}`,
        );
      }

      // Regression: `ctx.obtain(a, b)` must not be hijacked as a proof `obtain` destructuring in analyzer.dew.
      const obtainPath = path.join(tmpDir, 'obtain_method.dew');
      const obtainUri = pathToFileURL(obtainPath).href;
      const obtainSrc = [
        'struct Ctx { v: U32 }',
        'fn Ctx::obtain(self: Ctx, a: U32, b: U32) -> U32 { self.v + a + b }',
        'pub fn caller(ctx: Ctx) -> U32 {',
        '    ctx.obtain(1u32, 2u32)',
        '}',
      ].join('\n');
      fs.writeFileSync(obtainPath, obtainSrc, 'utf8');
      client.notify('textDocument/didOpen', {
        textDocument: { uri: obtainUri, languageId: 'dew', version: 1, text: obtainSrc },
      });
      const obtainDiags = await client.waitForDiagnostics(obtainUri);
      assert.deepEqual(obtainDiags, [], `expected zero diagnostics for ctx.obtain(a, b), got ${JSON.stringify(obtainDiags)}`);

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

function testWave4cUnitRegressions() {
  // Inverted applyContentChanges ranges must normalize [lo, hi] instead of duplicating text.
  const invertedSingle = applyContentChanges('abcdef', [
    {
      range: { start: { line: 0, character: 4 }, end: { line: 0, character: 2 } },
      text: 'XY',
    },
  ]);
  assert.equal(invertedSingle, 'abXYef');

  const invertedMultiLine = applyContentChanges('line0\nline1\nline2', [
    {
      range: { start: { line: 2, character: 2 }, end: { line: 0, character: 4 } },
      text: '!',
    },
  ]);
  assert.equal(invertedMultiLine, 'line!ne2');

  // Inverted or out-of-bounds spans in applyFormatPlan must not throw RangeError.
  const invPlan = applyFormatPlan('hello world', new Uint32Array([5, 2, 0, 5]));
  assert.equal(invPlan.text, 'hello');
  const oobPlan = applyFormatPlan('abc', new Uint32Array([0, 99, 1, 3]));
  assert.equal(oobPlan.text, 'bc');
}

async function testUnusedDiagnosticsLsp() {
  const mod = await import(pathToFileURL(MODULE_PATH).href);
  const dew = await mod.instantiate();

  // Verify Wasm diagnostic metadata catalog for W002-W005
  for (const [num, code] of [[22, 'W002'], [23, 'W003'], [24, 'W004'], [25, 'W005']]) {
    const meta = dew.metadata_diagnostic(num);
    assert.equal(meta.found, true, `metadata_diagnostic(${num}) must be found`);
    assert.equal(meta.code, code, `metadata_diagnostic(${num}) code mismatch`);
  }

  // Verify `_`-prefixed constant does not trigger W003 even when unused
  const ignoredConstSrc = 'const _IGNORED_CONST: U32 = 1u32;\n';
  const ignoredConstRaw = dew.analyze_diagnostics(
    ignoredConstSrc,
    [0],
    [Buffer.byteLength(ignoredConstSrc, 'utf8')],
  );
  const ignoredConstCodes = [];
  for (let i = 0; i + 6 < ignoredConstRaw.length; i += 7) ignoredConstCodes.push(ignoredConstRaw[i + 6]);
  assert.ok(!ignoredConstCodes.includes(23), `expected no W003 on _IGNORED_CONST, got codes ${ignoredConstCodes}`);

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-unused-'));
  try {
    // 1. Single-file comprehensive W002 / W003 / W004 / W005 test
    const singleDir = path.join(tmpDir, 'single');
    fs.mkdirSync(singleDir, { recursive: true });
    fs.writeFileSync(path.join(singleDir, 'dew.json'), '{}\n', 'utf8');
    const filePath = path.join(singleDir, 'unused.dew');
    const uri = pathToFileURL(filePath).href;
    const unusedSrc = [
      'struct Tag {',
      '    id: U32',
      '}',
      'type TagAlias = Tag;',
      'struct Tree {',
      '    h: U32',
      '}',
      '',
      'const USED_CONST: U32 = 10u32;',
      'const DEAD_CONST: U32 = 20u32;',
      'local const DEAD_LOCAL_CONST: U32 = 30u32;',
      'pub const PUB_CONST: U32 = 40u32;',
      '',
      'fn Tree::depth(t: Tree) -> U32 { t.h }',
      'fn U32::double(v: U32) -> U32 { v + v }',
      'fn Tag::bump(t: Tag) -> U32 { t.id + 1u32 }',
      '',
      'fn used_fn(unused_param: U32) -> U32 {',
      '    let used_let = USED_CONST;',
      '    let dead_let = 1u32;',
      '    var dead_var = 2u32;',
      '    var write_only_var = 0u32;',
      '    write_only_var = 1u32;',
      '    var read_write_var = 0u32;',
      '    read_write_var = read_write_var + 1u32;',
      '    let _ignored_let = 3u32;',
      '    let items: Array<U32> = [1u32];',
      '    for dead_loop in items {',
      '        let _ = 0u32;',
      '    }',
      '    let sx = 1u32;',
      '    let sx = sx + 1u32;',
      '    let sy = 1u32;',
      '    let sy = sy + 1u32;',
      '    let opt: Option<U32> = Option::Some(used_let + sx + read_write_var);',
      '    match opt {',
      '        Some(dead_pat) => 0u32',
      '        None => 1u32',
      '    }',
      '}',
      '',
      'fn dead_fn() -> U32 { 1u32 }',
      'local fn dead_local_fn() -> U32 { 2u32 }',
      'recursive fn dead_rec(n: U32) -> U32 {',
      '    if n == 0u32 { 0u32 } else { dead_rec(n - 1u32) }',
      '}',
      'fn _ignored_fn() -> U32 { 3u32 }',
      'pub fn pub_fn() -> U32 { 4u32 }',
      'export fn exported_fn() -> U32 { 5u32 }',
      'extern "C" fn ext_fn() -> U32;',
      'callback fn cb_fn() -> U32 { 6u32 }',
      '#impl(eq)',
      'fn Tag::eq(a: Tag, b: Tag) -> Bool { a.id == b.id }',
      '',
      'spec fn used_spec(x: U32) -> U32 { x + 1u32 }',
      'spec fn dead_spec(x: U32) -> U32 { x + 2u32 }',
      'spec fn _ignored_spec(x: U32) -> U32 { x + 3u32 }',
      'pub spec fn pub_spec(x: U32) -> U32 { x + 4u32 }',
      '',
      'spec enum UsedSpecEnum {',
      '    UsedVal',
      '}',
      'spec enum DeadSpecEnum {',
      '    DeadVal',
      '}',
      '',
      'fn main() -> U32 {',
      '    let t = Tag::{ id: used_fn(0u32) };',
      '    let tr = Tree::{ h: 3u32 };',
      '    let n = 5u32;',
      '    let ta: TagAlias = Tag::{ id: 1u32 };',
      '    t.id + tr.depth() + n.double() + Tag::{ id: 2u32 }.bump() + ta.bump()',
      '}',
      '',
      'fn with_returns(x: U32) -> U32 {',
      '    returns(dead_ret => x == x)',
      '    returns(_ignored_ret => x == x)',
      '    x',
      '}',
      '',
      'lemma check_spec(x: U32) {',
      '    prove used_spec(x) == x + 1u32',
      '    prove UsedVal == UsedVal',
      '}',
      '',
      'theorem check_proof_binders(x: U32) {',
      '    have used_have: x == x by linear',
      '    have active_hyp: x == x by linear',
      '    have _ignored_have: x == x by linear',
      '    obtain(dead_w, dead_hw) = used_have',
      '    obtain dead_w2, dead_hw2 = used_have',
      '    obtain(_ok_w, _ok_hw) = used_have',
      '    prove forall(dead_q: U32 in 0u32..4u32, x == x)',
      '    prove forall(ok_q: U32 in 0u32..4u32, ok_q < 4u32)',
      '    prove exists(dead_ex: U32, x == x)',
      '    prove exists(ok_ex: U32, ok_ex == x)',
      '}',
      '',
      'proof "standalone proof" {',
      '    prove with_returns(1u32) == 1u32',
      '}',
      '',
      'test "standalone test" {',
      '    assert(true);',
      '}',
      '',
      'bench "standalone bench" {',
      '    let _ = 1u32;',
      '}',
      '',
    ].join('\n');
    fs.writeFileSync(filePath, unusedSrc, 'utf8');

    // 2. Multi-file package test: package-private symbols used by sibling are NOT flagged,
    // while file-private `local` and truly unreferenced private symbols ARE flagged.
    const multiDir = path.join(tmpDir, 'multi');
    fs.mkdirSync(multiDir, { recursive: true });
    fs.writeFileSync(path.join(multiDir, 'dew.json'), '{}\n', 'utf8');
    const libPath = path.join(multiDir, 'pkg_lib.dew');
    const mainPath = path.join(multiDir, 'pkg_main.dew');
    const libUri = pathToFileURL(libPath).href;
    const mainUri = pathToFileURL(mainPath).href;
    const libSrc = [
      'const SHARED_K: U32 = 5u32;',
      'fn shared_helper() -> U32 { 10u32 }',
      'local fn file_only_dead() -> U32 { 1u32 }',
      'fn truly_dead() -> U32 { 2u32 }',
      '',
    ].join('\n');
    const mainSrc = [
      'local fn file_only_dead() -> U32 { 9u32 }',
      'pub fn main() -> U32 {',
      '    shared_helper() + SHARED_K + file_only_dead()',
      '}',
      '',
    ].join('\n');
    fs.writeFileSync(libPath, libSrc, 'utf8');
    fs.writeFileSync(mainPath, mainSrc, 'utf8');

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
    });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', {
        processId: process.pid,
        rootUri: pathToFileURL(tmpDir).href,
        capabilities: {},
      });
      client.notify('initialized', {});

      client.notify('textDocument/didOpen', {
        textDocument: { uri, languageId: 'dew', version: 1, text: unusedSrc },
      });
      const diags = await client.waitForDiagnostics(uri, (d) => d.length > 0);
      const lines = unusedSrc.split('\n');
      const spanText = (d) => lines[d.range.start.line].slice(d.range.start.character, d.range.end.character);

      const errors = diags.filter((d) => d.severity === 1);
      assert.deepEqual(errors, [], `Expected 0 errors in unused.dew, got ${JSON.stringify(errors)}`);

      for (const d of diags) {
        assert.equal(d.severity, 2, `Expected warning severity (2) on ${JSON.stringify(d)}`);
        assert.deepEqual(d.tags, [1], `Expected DiagnosticTag.Unnecessary ([1]) on ${JSON.stringify(d)}`);
      }

      const byCode = (code) => diags.filter((d) => d.code === code).map(spanText).sort();
      assert.deepEqual(
        byCode('W002'),
        ['dead_fn', 'dead_local_fn', 'dead_rec'],
        `W002 mismatch: ${JSON.stringify(diags)}`,
      );
      assert.deepEqual(
        byCode('W003'),
        ['DEAD_CONST', 'DEAD_LOCAL_CONST'],
        `W003 mismatch: ${JSON.stringify(diags)}`,
      );
      assert.deepEqual(
        byCode('W004'),
        ['dead_let', 'dead_loop', 'dead_pat', 'dead_var', 'sy', 'write_only_var'],
        `W004 mismatch: ${JSON.stringify(diags)}`,
      );
      // Shadowed `sy`: ONLY the second `let sy = sy + 1u32;` must warn, not the first `let sy = 1u32;`
      const syDiags = diags.filter((d) => d.code === 'W004' && spanText(d) === 'sy');
      assert.equal(syDiags.length, 1);
      assert.equal(lines[syDiags[0].range.start.line].trim(), 'let sy = sy + 1u32;');
      assert.deepEqual(
        byCode('W005'),
        ['DeadSpecEnum', 'dead_ex', 'dead_q', 'dead_ret', 'dead_spec', 'dead_w', 'dead_w2'],
        `W005 mismatch: ${JSON.stringify(diags)}`,
      );

      // Calling `dead_fn()` via live didChange clears W002 for `dead_fn`
      const updatedSrc = unusedSrc.replace('ta.bump()', 'ta.bump() + dead_fn()');
      client.clearNotifications();
      client.notify('textDocument/didChange', {
        textDocument: { uri, version: 2 },
        contentChanges: [{ text: updatedSrc }],
      });
      const updatedDiags = await client.waitForDiagnostics(
        uri,
        (d) => !d.some((x) => x.code === 'W002' && updatedSrc.split('\n')[x.range.start.line].slice(x.range.start.character, x.range.end.character) === 'dead_fn'),
      );
      const updatedW002 = updatedDiags
        .filter((d) => d.code === 'W002')
        .map((d) => updatedSrc.split('\n')[d.range.start.line].slice(d.range.start.character, d.range.end.character))
        .sort();
      assert.deepEqual(updatedW002, ['dead_local_fn', 'dead_rec']);

      // Real formal proof fixture must produce zero W005 false positives on `have` / `obtain` hypotheses
      const phase1Path = path.join(REPO_ROOT, 'fixtures', 'formal', 'phase1_compositional_lemmas.dew');
      const phase1Uri = pathToFileURL(phase1Path).href;
      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: phase1Uri, languageId: 'dew', version: 1, text: fs.readFileSync(phase1Path, 'utf8') },
      });
      const phase1Diags = await client.waitForDiagnostics(phase1Uri);
      const phase1W005 = phase1Diags.filter((d) => d.code === 'W005');
      assert.deepEqual(phase1W005, [], `Expected 0 W005 diagnostics on phase1_compositional_lemmas.dew, got ${JSON.stringify(phase1W005)}`);

      // Multi-file checks
      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: mainUri, languageId: 'dew', version: 1, text: mainSrc },
      });
      assert.deepEqual(await client.waitForDiagnostics(mainUri), [], 'pkg_main.dew must have 0 diagnostics');

      client.clearNotifications();
      client.notify('textDocument/didOpen', {
        textDocument: { uri: libUri, languageId: 'dew', version: 1, text: libSrc },
      });
      const libDiags = await client.waitForDiagnostics(libUri, (d) => d.length > 0);
      const libLines = libSrc.split('\n');
      const libW002 = libDiags
        .filter((d) => d.code === 'W002')
        .map((d) => libLines[d.range.start.line].slice(d.range.start.character, d.range.end.character))
        .sort();
      assert.deepEqual(libW002, ['file_only_dead', 'truly_dead'], `Multi-file W002 mismatch: ${JSON.stringify(libDiags)}`);
      assert.equal(libDiags.length, 2, `Expected only 2 W002 warnings in pkg_lib.dew, got ${JSON.stringify(libDiags)}`);
      for (const d of libDiags) {
        assert.equal(d.severity, 2);
        assert.deepEqual(d.tags, [1]);
      }

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
    console.log('  LSP unused diagnostics (W002-W005, DiagnosticTag.Unnecessary, live clear, multi-file) passed');
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testLean4LspInfoviewAndSymbols() {
  // Verify package.json registers Lean 4 activation events and `.lean` extension.
  const pkgPath = path.resolve(__dirname, '../package.json');
  const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8'));
  assert.ok((pkg.activationEvents || []).includes('onLanguage:lean4'), 'package.json must activate onLanguage:lean4');
  assert.ok((pkg.activationEvents || []).includes('onLanguage:lean'), 'package.json must activate onLanguage:lean');
  assert.ok(
    (pkg.contributes?.languages || []).some((l) => (l.extensions || []).includes('.lean')),
    'package.json must register .lean language extension',
  );

  const leanFileSrc = [
    'namespace Demo',                                                              // 0
    '/-- Adds one to a natural number. -/',                                        // 1
    'def addOne (n : Nat) : Nat := n + 1',                                         // 2
    'abbrev NatAlias := Nat',                                                      // 3
    'structure Pair where',                                                        // 4
    '  fst : Nat',                                                                 // 5
    '  snd : Nat',                                                                 // 6
    'inductive Color where',                                                       // 7
    '  | red',                                                                     // 8
    '  | blue',                                                                    // 9
    'class Measurable (α : Type) where',                                           // 10
    '  measure : α → Nat',                                                         // 11
    'instance : Measurable Nat where',                                             // 12
    '  measure n := n',                                                            // 13
    'end Demo',                                                                    // 14
    '',                                                                            // 15
    'theorem step_progression (a b : Nat) : a ≤ 10 → b ≤ 20 → a ≤ 15 ∧ b ≤ 25 := by', // 16
    '  intro ha',                                                                  // 17
    '  intro hb',                                                                  // 18
    '  have hsum : a + b ≤ 30 := by omega',                                        // 19
    '  constructor',                                                               // 20
    '  ·',                                                                         // 21
    '    omega',                                                                   // 22
    '  ·',                                                                         // 23
    '    omega',                                                                   // 24
    '',                                                                            // 25
    'lemma cases_and_ind (n : Nat) : n + 0 = n := by',                             // 26
    '  by_cases h : n = 0',                                                        // 27
    '  · omega',                                                                   // 28
    '  · induction n',                                                             // 29
    '    · rfl',                                                                   // 30
    '    · omega',                                                                 // 31
    '',                                                                            // 32
    'theorem uses_addOne (x : Nat) : addOne x = x + 1 := by',                      // 33
    '  rfl',                                                                       // 34
  ].join('\n');

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-lean4-'));
  try {
    const leanPath = path.join(tmpDir, 'proofs.lean');
    const leanUri = pathToFileURL(leanPath).href;
    fs.writeFileSync(leanPath, leanFileSrc, 'utf8');

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, DEW_LANGUAGE_SERVICE: MODULE_PATH },
    });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', {
        processId: process.pid,
        rootUri: pathToFileURL(tmpDir).href,
        capabilities: {},
      });
      client.notify('initialized', {});
      client.notify('textDocument/didOpen', {
        textDocument: { uri: leanUri, languageId: 'lean4', version: 1, text: leanFileSrc },
      });

      const diags = await client.waitForDiagnostics(leanUri);
      assert.deepEqual(diags, [], `expected zero Dew parse diagnostics for .lean file, got ${JSON.stringify(diags)}`);

      // 1. Document symbols: namespace + children + top-level theorems/lemmas.
      const symbols = await client.request('textDocument/documentSymbol', {
        textDocument: { uri: leanUri },
      });
      assert.ok(Array.isArray(symbols) && symbols.length >= 4, `expected Lean document symbols, got ${JSON.stringify(symbols)}`);
      const nsSym = symbols.find((s) => s.name === 'Demo');
      assert.ok(nsSym && nsSym.kind === 3, `expected namespace Demo symbol, got ${JSON.stringify(nsSym)}`);
      const childNames = new Set((nsSym.children || []).map((c) => c.name));
      for (const expected of ['addOne', 'NatAlias', 'Pair', 'Color', 'Measurable']) {
        assert.ok(childNames.has(expected), `expected symbol '${expected}' inside namespace Demo, got ${JSON.stringify([...childNames])}`);
      }
      assert.ok(symbols.some((s) => s.name === 'step_progression'), 'expected theorem step_progression symbol');
      assert.ok(symbols.some((s) => s.name === 'cases_and_ind'), 'expected lemma cases_and_ind symbol');

      // 2. Hover on `addOne` call inside `uses_addOne` returns Lean signature + doc comment.
      const hoverSym = await client.request('textDocument/hover', {
        textDocument: { uri: leanUri },
        position: { line: 33, character: 35 }, // on `addOne`
      });
      const hoverVal = String(hoverSym?.contents?.value || '');
      assert.ok(hoverVal.includes('def addOne (n : Nat) : Nat'), `expected addOne Lean signature in hover, got ${hoverVal}`);
      assert.ok(hoverVal.includes('Adds one to a natural number.'), `expected doc comment in hover, got ${hoverVal}`);

      // 3. Go-to-definition from `addOne` in `uses_addOne` jumps to `def addOne` on line 2.
      const defLoc = await client.request('textDocument/definition', {
        textDocument: { uri: leanUri },
        position: { line: 33, character: 35 },
      });
      assert.equal(defLoc?.uri, leanUri);
      assert.equal(defLoc?.range?.start?.line, 2);

      // 4. CodeLens emits "Run Proof" on Lean theorems and lemmas.
      const lenses = await client.request('textDocument/codeLens', {
        textDocument: { uri: leanUri },
      });
      assert.ok(
        lenses.some((l) => l.command?.title === 'Run Proof' && l.command?.arguments?.[1] === 'step_progression'),
        `expected Run Proof CodeLens on step_progression, got ${JSON.stringify(lenses)}`,
      );

      // 5. `dewdrop/proofGoal` per-line GoalStack progression on `step_progression`.
      const reqGoal = (line, character = 4) => client.request('dewdrop/proofGoal', {
        textDocument: { uri: leanUri },
        position: { line, character },
      });

      // Line 16 (before `intro`): 1 goal, initial binders `a : Nat`, `b : Nat`, full implication target.
      const gBeforeIntro = await reqGoal(16, 0);
      assert.equal(gBeforeIntro.language, 'lean');
      assert.equal(gBeforeIntro.theorem, 'step_progression');
      assert.equal(gBeforeIntro.status, 'goals_open');
      assert.equal(gBeforeIntro.goalCount, 1);
      assert.deepEqual(gBeforeIntro.goals[0].hypotheses, ['a : Nat', 'b : Nat']);
      assert.equal(gBeforeIntro.goals[0].target, 'a ≤ 10 → b ≤ 20 → a ≤ 15 ∧ b ≤ 25');

      // Line 17 (after `intro ha`): `ha : a ≤ 10` moved to hypotheses.
      const gAfterIntro1 = await reqGoal(17);
      assert.equal(gAfterIntro1.goalCount, 1);
      assert.equal(gAfterIntro1.status, 'goals_open');
      assert.ok(gAfterIntro1.goals[0].hypotheses.includes('ha : a ≤ 10'));
      assert.equal(gAfterIntro1.goals[0].target, 'b ≤ 20 → a ≤ 15 ∧ b ≤ 25');

      // Line 18 (after `intro hb`): `hb : b ≤ 20` moved to hypotheses.
      const gAfterIntro2 = await reqGoal(18);
      assert.equal(gAfterIntro2.goalCount, 1);
      assert.ok(gAfterIntro2.goals[0].hypotheses.includes('hb : b ≤ 20'));
      assert.equal(gAfterIntro2.goals[0].target, 'a ≤ 15 ∧ b ≤ 25');

      // Line 19 (after `have hsum`): `hsum : a + b ≤ 30` added to hypotheses.
      const gAfterHave = await reqGoal(19);
      assert.equal(gAfterHave.goalCount, 1);
      assert.ok(gAfterHave.goals[0].hypotheses.includes('hsum : a + b ≤ 30'));
      assert.equal(gAfterHave.goals[0].target, 'a ≤ 15 ∧ b ≤ 25');

      // Line 20 (after `constructor`): 2 goals (`left` and `right`).
      const gAfterCtor = await reqGoal(20);
      assert.equal(gAfterCtor.status, 'goals_open');
      assert.equal(gAfterCtor.goalCount, 2);
      assert.equal(gAfterCtor.goals[0].tag, 'left');
      assert.equal(gAfterCtor.goals[0].target, 'a ≤ 15');
      assert.equal(gAfterCtor.goals[1].tag, 'right');
      assert.equal(gAfterCtor.goals[1].target, 'b ≤ 25');

      // Line 21 (first `·` bullet): focuses goal 1 (`left`).
      const gBullet1 = await reqGoal(21);
      assert.equal(gBullet1.status, 'goals_open');
      assert.equal(gBullet1.goalCount, 1);
      assert.equal(gBullet1.goals[0].tag, 'left');
      assert.equal(gBullet1.goals[0].target, 'a ≤ 15');

      // Line 22 (after `omega` in first bullet): goal 1 closed, goal 2 (`right`) remains.
      const gAfterOmega1 = await reqGoal(22);
      assert.equal(gAfterOmega1.status, 'goals_open');
      assert.equal(gAfterOmega1.goalCount, 1);
      assert.equal(gAfterOmega1.goals[0].tag, 'right');
      assert.equal(gAfterOmega1.goals[0].target, 'b ≤ 25');

      // Line 23 (second `·` bullet): focuses goal 2 (`right`).
      const gBullet2 = await reqGoal(23);
      assert.equal(gBullet2.status, 'goals_open');
      assert.equal(gBullet2.goalCount, 1);
      assert.equal(gBullet2.goals[0].tag, 'right');
      assert.equal(gBullet2.goals[0].target, 'b ≤ 25');

      // Line 24 (after final `omega`): no goals remain (`no_goals`).
      const gDone = await reqGoal(24);
      assert.equal(gDone.status, 'no_goals');
      assert.equal(gDone.goalCount, 0);
      assert.deepEqual(gDone.goals, []);

      // 6. `by_cases` and `induction` goal splitting in `cases_and_ind`.
      const gByCases = await reqGoal(27);
      assert.equal(gByCases.theorem, 'cases_and_ind');
      assert.equal(gByCases.goalCount, 2);
      assert.equal(gByCases.goals[0].tag, 'pos');
      assert.ok(gByCases.goals[0].hypotheses.includes('h : n = 0'));
      assert.equal(gByCases.goals[1].tag, 'neg');
      assert.ok(gByCases.goals[1].hypotheses.includes('h : ¬(n = 0)'));

      const gInd = await reqGoal(29);
      assert.equal(gInd.goalCount, 2);
      assert.equal(gInd.goals[0].tag, 'zero');
      assert.equal(gInd.goals[1].tag, 'succ');
      assert.ok(gInd.goals[1].hypotheses.some((h) => h.startsWith('ih :')));

      const gIndDone = await reqGoal(31);
      assert.equal(gIndDone.status, 'no_goals');
      assert.equal(gIndDone.goalCount, 0);

      await client.request('shutdown');
      client.notify('exit');
    } finally {
      child.kill();
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testNamedFieldEnumVariantLsp() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-lsp-named-enum-'));
  try {
    const filePath = path.join(tmpDir, 'shapes.dew');
    const src = [
      'enum Shape {',
      '    Circle { r: I64 }',
      '    Rect { w: I64; h: I64 }',
      '    Empty',
      '}',
      'fn perimeter(s: Shape) -> I64 {',
      '    match s {',
      '        Shape::Circle { r } => 6i64 * r',
      '        Shape::Rect { w; h } => 2i64 * (w + h)',
      '        Shape::Empty => 0i64',
      '    }',
      '}',
      'fn unqual_area(s: Shape) -> I64 {',
      '    match s {',
      '        Rect { w; h: height } => w * height',
      '        Circle { r } => 3i64 * r * r',
      '        Empty => 0i64',
      '    }',
      '}',
      'pub fn main() -> I64 {',
      '    let rect = Shape::Rect::{ w: 6i64; h: 7i64 };',
      '    let circle = Circle::{ r: 2i64 };',
      '    perimeter(rect) + unqual_area(circle)',
      '}',
    ].join('\n') + '\n';
    fs.writeFileSync(filePath, src);

    const child = spawn(process.execPath, [SERVER_PATH], {
      stdio: ['pipe', 'pipe', 'pipe'],
    });
    const client = new LspTestClient(child);
    try {
      await client.request('initialize', {
        processId: null,
        rootUri: pathToFileURL(tmpDir).toString(),
        capabilities: {},
      });
      client.notify('initialized', {});

      const uri = pathToFileURL(filePath).toString();
      client.notify('textDocument/didOpen', {
        textDocument: { uri, languageId: 'dew', version: 1, text: src },
      });
      const diags = await client.waitForDiagnostics(uri);
      const errors = (diags || []).filter((d) => d.severity === 1);
      assert.equal(
        errors.length,
        0,
        `expected zero diagnostics for named-field enum variants, got ${JSON.stringify(errors)}`,
      );

      // Hover on `w` in `Shape::Rect { w; h } => 2i64 * (w + h)` (line 8, col 40) -> I64
      const wHover = await client.request('textDocument/hover', {
        textDocument: { uri },
        position: { line: 8, character: 40 },
      });
      assert.ok(
        wHover && wHover.contents && String(wHover.contents.value || wHover.contents).includes('I64'),
        `expected I64 in hover for qualified named-field enum binding w, got ${JSON.stringify(wHover)}`,
      );

      // Hover on `height` in unqualified `Rect { w; h: height } => w * height` (line 14, col 38) -> I64
      const hHover = await client.request('textDocument/hover', {
        textDocument: { uri },
        position: { line: 14, character: 38 },
      });
      assert.ok(
        hHover && hHover.contents && String(hHover.contents.value || hHover.contents).includes('I64'),
        `expected I64 in hover for unqualified named-field enum binding height, got ${JSON.stringify(hHover)}`,
      );

      // Unknown field in named-field enum literal must still emit E012
      client.clearNotifications();
      const badSrc = src.replace('w: 6i64; h: 7i64', 'w: 6i64; z: 7i64');
      client.notify('textDocument/didChange', {
        textDocument: { uri, version: 2 },
        contentChanges: [{ text: badSrc }],
      });
      const badDiags = await client.waitForDiagnostics(uri, (d) => d.length > 0);
      assert.ok(
        (badDiags || []).some((d) => d.code === 'E012'),
        `expected E012 for unknown named-field enum literal field z, got ${JSON.stringify(badDiags)}`,
      );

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
  testWave4cUnitRegressions();
  assert.ok(fs.existsSync(MODULE_PATH), `Missing ${MODULE_PATH}; run just language-service first.`);
  await testDirectWasmModule();
  await testLspStdioServer();
  await testAuditRegressions();
  await testModernDewAndLsp317();
  await testDewdropWasmCompiler();
  await testDewdropWasmCliPathDisambiguation();
  await testStdlibAutoResolutionLsp();
  await testGeneralArraysAndMultiArrayStructs();
  await testTypeNamespacedFunctionsLsp();
  await testWave3cLspRegressions();
  await testUnaryRefTypesLsp();
  await testStrViewAndLocalKeywordLsp();
  await testFormalProofSyntaxLsp();
  await testPhase6LeanProofInfoviewLsp();
  await testUnusedDiagnosticsLsp();
  await testLean4LspInfoviewAndSymbols();
  await testNamedFieldEnumVariantLsp();
  console.log('DEW LANGUAGE SERVICE TESTS PASSED');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
