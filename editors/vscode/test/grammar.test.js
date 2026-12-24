'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const Module = require('node:module');
const path = require('node:path');
const { performance } = require('node:perf_hooks');

const EXTENSION_DIR = path.resolve(__dirname, '..');
const REPO_ROOT = path.resolve(EXTENSION_DIR, '../..');
const GRAMMAR_PATH = path.join(EXTENSION_DIR, 'syntaxes', 'dew.tmLanguage.json');
const MD_INJECTION_PATH = path.join(EXTENSION_DIR, 'syntaxes', 'dew-markdown-injection.json');
const LANG_CONFIG_PATH = path.join(EXTENSION_DIR, 'language-configuration.json');
const SNIPPETS_PATH = path.join(EXTENSION_DIR, 'snippets', 'dew.json');
const PACKAGE_PATH = path.join(EXTENSION_DIR, 'package.json');
const EXPANDED_SNIPPETS_PATH = path.join(REPO_ROOT, 'fixtures', 'tooling', 'snippets_expanded.dew');

function readAsarFile(asarPath, internalPath) {
  const fd = fs.openSync(asarPath, 'r');
  try {
    const headerSizeBuf = Buffer.alloc(16);
    fs.readSync(fd, headerSizeBuf, 0, 16, 0);
    const headerPayloadSize = headerSizeBuf.readUInt32LE(4);
    const jsonSize = headerSizeBuf.readUInt32LE(12);
    const jsonBuf = Buffer.alloc(jsonSize);
    fs.readSync(fd, jsonBuf, 0, jsonSize, 16);
    const tree = JSON.parse(jsonBuf.toString('utf8'));
    let node = tree;
    for (const segment of internalPath.split('/')) {
      assert.ok(node.files && node.files[segment], `Missing ${internalPath} in ${asarPath}`);
      node = node.files[segment];
    }
    if (node.unpacked) {
      return fs.readFileSync(path.join(`${asarPath}.unpacked`, internalPath));
    }
    const baseOffset = 8 + headerPayloadSize;
    const data = Buffer.alloc(node.size);
    fs.readSync(fd, data, 0, node.size, baseOffset + Number(node.offset));
    return data;
  } finally {
    fs.closeSync(fd);
  }
}

function loadJsFromBuffer(sourceBuffer, virtualFilename) {
  const mod = new Module(virtualFilename);
  mod.filename = virtualFilename;
  mod.paths = Module._nodeModulePaths(path.dirname(virtualFilename));
  mod._compile(sourceBuffer.toString('utf8'), virtualFilename);
  return mod.exports;
}

function findVSCodeAppDir() {
  const candidates = [
    process.env.VSCODE_APP_DIR,
    '/usr/share/code/resources/app',
    '/usr/share/code-insiders/resources/app',
    '/Applications/Visual Studio Code.app/Contents/Resources/app',
    path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Microsoft VS Code', 'resources', 'app'),
  ].filter(Boolean);
  for (const dir of candidates) {
    if (fs.existsSync(path.join(dir, 'node_modules.asar')) ||
        fs.existsSync(path.join(dir, 'node_modules', 'vscode-textmate'))) {
      return dir;
    }
  }
  return null;
}

async function loadTextMateEngine() {
  try {
    const vsctm = require('vscode-textmate');
    const oniguruma = require('vscode-oniguruma');
    const wasmPath = require.resolve('vscode-oniguruma/release/onig.wasm');
    await oniguruma.loadWASM(fs.readFileSync(wasmPath).buffer);
    return { vsctm, oniguruma };
  } catch {
    const appDir = findVSCodeAppDir();
    assert.ok(appDir, 'Could not find vscode-textmate/vscode-oniguruma (install npm packages or VS Code)');
    const asarPath = path.join(appDir, 'node_modules.asar');
    if (fs.existsSync(asarPath)) {
      const vsctm = loadJsFromBuffer(
        readAsarFile(asarPath, 'vscode-textmate/release/main.js'),
        path.join(asarPath, 'vscode-textmate/release/main.js'),
      );
      const oniguruma = loadJsFromBuffer(
        readAsarFile(asarPath, 'vscode-oniguruma/release/main.js'),
        path.join(asarPath, 'vscode-oniguruma/release/main.js'),
      );
      const wasmBytes = readAsarFile(asarPath, 'vscode-oniguruma/release/onig.wasm');
      await oniguruma.loadWASM(wasmBytes.buffer.slice(wasmBytes.byteOffset, wasmBytes.byteOffset + wasmBytes.byteLength));
      return { vsctm, oniguruma };
    }
    const vsctm = require(path.join(appDir, 'node_modules', 'vscode-textmate'));
    const oniguruma = require(path.join(appDir, 'node_modules', 'vscode-oniguruma'));
    const wasmBytes = fs.readFileSync(path.join(appDir, 'node_modules', 'vscode-oniguruma', 'release', 'onig.wasm'));
    await oniguruma.loadWASM(wasmBytes.buffer.slice(wasmBytes.byteOffset, wasmBytes.byteOffset + wasmBytes.byteLength));
    return { vsctm, oniguruma };
  }
}

async function createRegistry(vsctm, oniguruma) {
  const dewRaw = fs.readFileSync(GRAMMAR_PATH, 'utf8');
  const mdInjectionRaw = fs.readFileSync(MD_INJECTION_PATH, 'utf8');
  const minimalMarkdown = JSON.stringify({
    scopeName: 'text.html.markdown',
    patterns: [],
  });
  const registry = new vsctm.Registry({
    onigLib: Promise.resolve({
      createOnigScanner: (patterns) => new oniguruma.OnigScanner(patterns),
      createOnigString: (text) => new oniguruma.OnigString(text),
    }),
    loadGrammar: async (scopeName) => {
      if (scopeName === 'source.dew') {
        return vsctm.parseRawGrammar(dewRaw, GRAMMAR_PATH);
      }
      if (scopeName === 'markdown.dew.codeblock') {
        return vsctm.parseRawGrammar(mdInjectionRaw, MD_INJECTION_PATH);
      }
      if (scopeName === 'text.html.markdown') {
        return vsctm.parseRawGrammar(minimalMarkdown, 'markdown.tmLanguage.json');
      }
      return null;
    },
    getInjections: (scopeName) => (scopeName === 'text.html.markdown' ? ['markdown.dew.codeblock'] : undefined),
  });
  return registry;
}

function tokenizeLines(grammar, lines, vsctm, timeLimitMs) {
  let state = vsctm.INITIAL;
  const results = [];
  for (const line of lines) {
    const result = timeLimitMs === undefined
      ? grammar.tokenizeLine(line, state)
      : grammar.tokenizeLine(line, state, timeLimitMs);
    if (timeLimitMs !== undefined) {
      assert.equal(result.stoppedEarly, false, `Tokenizer hit ${timeLimitMs}ms time limit on line: ${line.slice(0, 80)}`);
    }
    results.push({
      line,
      tokens: result.tokens.map((tok) => ({
        text: line.slice(tok.startIndex, tok.endIndex),
        start: tok.startIndex,
        end: tok.endIndex,
        scopes: tok.scopes,
      })),
      ruleStack: result.ruleStack,
    });
    state = result.ruleStack;
  }
  return results;
}

function findToken(lineResult, needle, occurrence = 0) {
  let seen = 0;
  for (const tok of lineResult.tokens) {
    if (tok.text === needle) {
      if (seen === occurrence) return tok;
      seen += 1;
    }
  }
  throw new Error(
    `Token ${JSON.stringify(needle)} (occurrence ${occurrence}) not found in ${JSON.stringify(lineResult.line)}; ` +
    `tokens=${JSON.stringify(lineResult.tokens.map((t) => [t.text, t.scopes]))}`,
  );
}

function assertHasScope(lineResult, needle, scopePrefix, occurrence = 0) {
  const tok = findToken(lineResult, needle, occurrence);
  assert.ok(
    tok.scopes.some((s) => s === scopePrefix || s.startsWith(`${scopePrefix}.`)),
    `Expected token ${JSON.stringify(needle)} to have scope ${scopePrefix}, got ${JSON.stringify(tok.scopes)} on line ${JSON.stringify(lineResult.line)}`,
  );
}

function assertLacksScope(lineResult, needle, scopePrefix, occurrence = 0) {
  const tok = findToken(lineResult, needle, occurrence);
  assert.ok(
    !tok.scopes.some((s) => s === scopePrefix || s.startsWith(`${scopePrefix}.`)),
    `Expected token ${JSON.stringify(needle)} NOT to have scope ${scopePrefix}, got ${JSON.stringify(tok.scopes)} on line ${JSON.stringify(lineResult.line)}`,
  );
}

function scopesAtOffset(lineResult, offset) {
  for (const tok of lineResult.tokens) {
    if (offset >= tok.start && offset < tok.end) {
      return tok.scopes;
    }
  }
  return [];
}

// Reference lexer faithfully mirroring self_host/10_frontend/lexer.dew + runtime/driver/scanner.dew
function isDigit(ch) { return ch >= 48 && ch <= 57; }
function isLetter(ch) {
  const lower = ch | 32;
  return (lower >= 97 && lower <= 122) || ch === 95;
}
function isPairPunctuation(first, second) {
  if (first === 45) return second === 62; // ->
  if (first === 61) return second === 62 || second === 61; // => ==
  if (first === 33) return second === 61; // !=
  if (first === 60 || first === 62) return second === first || second === 61; // << <= >> >=
  return (first === 58 || first === 38 || first === 124 || first === 42) && second === first; // :: && || **
}
function scanLineWithDewLexer(line, state = { inBlockComment: false }) {
  const bytes = Buffer.from(line, 'utf8');
  const limit = bytes.length;
  const tokens = [];
  let pos = 0;

  if (state.inBlockComment) {
    let end = 0;
    while (end + 1 < limit && !(bytes[end] === 42 && bytes[end + 1] === 47)) end += 1;
    if (end + 1 < limit) {
      end += 2;
      state.inBlockComment = false;
    } else {
      end = limit;
    }
    if (end > 0) {
      tokens.push({ kind: 'block_comment', byteStart: 0, byteEnd: end, text: bytes.subarray(0, end).toString('utf8') });
    }
    pos = end;
  }

  function digitEnd(i) {
    while (i < limit && (isDigit(bytes[i]) || bytes[i] === 95)) i += 1;
    return i;
  }
  function wordEnd(i) {
    while (i < limit && (isDigit(bytes[i]) || isLetter(bytes[i]))) i += 1;
    return i;
  }
  function quoteEnd(opening) {
    let p = opening + 1;
    while (p < limit) {
      const ch = bytes[p];
      if (ch === 34) return p + 1;
      if (ch === 10 || ch === 13) break;
      if (ch === 92) {
        p += 1;
        if (p < limit && bytes[p] !== 10 && bytes[p] !== 13) p += 1;
        continue;
      }
      p += 1;
    }
    return p;
  }

  function charEnd(opening) {
    let p = opening + 1;
    while (p < limit) {
      const ch = bytes[p];
      if (ch === 39) return p + 1;
      if (ch === 10 || ch === 13) break;
      if (ch === 92) {
        p += 1;
        if (p < limit && bytes[p] !== 10 && bytes[p] !== 13) p += 1;
        continue;
      }
      p += 1;
    }
    return p;
  }

  while (pos < limit) {
    while (pos < limit && (bytes[pos] === 32 || bytes[pos] === 9 || bytes[pos] === 13 || bytes[pos] === 10)) {
      pos += 1;
    }
    if (pos >= limit) break;
    if (bytes[pos] === 47 && pos + 1 < limit && bytes[pos + 1] === 47) {
      tokens.push({ kind: 'comment', byteStart: pos, byteEnd: limit, text: bytes.subarray(pos, limit).toString('utf8') });
      break;
    }
    if (bytes[pos] === 47 && pos + 1 < limit && bytes[pos + 1] === 42) {
      let end = pos + 2;
      while (end + 1 < limit && !(bytes[end] === 42 && bytes[end + 1] === 47)) end += 1;
      if (end + 1 < limit) {
        end += 2;
      } else {
        end = limit;
        state.inBlockComment = true;
      }
      tokens.push({ kind: 'block_comment', byteStart: pos, byteEnd: end, text: bytes.subarray(pos, end).toString('utf8') });
      pos = end;
      continue;
    }
    const start = pos;
    const ch = bytes[start];
    let end = start + 1;
    let kind = 'punct';
    const isPrefixedString = (ch === 98 || ch === 119) && end < limit && bytes[end] === 34;
    const isByteChar = ch === 98 && end < limit && bytes[end] === 39;
    if (ch === 39 || isByteChar) {
      kind = 'char';
      end = charEnd(isByteChar ? end : start);
    } else if (ch === 34 || isPrefixedString) {
      kind = 'string';
      end = quoteEnd(isPrefixedString ? end : start);
    } else if (isDigit(ch)) {
      kind = 'number';
      if (ch === 48 && end < limit && ((bytes[end] | 32) === 120 || (bytes[end] | 32) === 98)) {
        end = wordEnd(end + 1);
      } else {
        end = digitEnd(start + 1);
        if (limit - end > 1 && bytes[end] === 46 && isDigit(bytes[end + 1])) {
          end = digitEnd(end + 1);
        }
        if (end < limit && (bytes[end] === 101 || bytes[end] === 69)) {
          end += 1;
          if (end < limit && (bytes[end] === 43 || bytes[end] === 45)) end += 1;
        }
        end = wordEnd(end);
      }
    } else if (isLetter(ch)) {
      kind = 'word';
      end = wordEnd(end);
    } else if (ch === 35 && limit - start >= 8) {
      const stop = wordEnd(end);
      if (stop - start === 8 && bytes.subarray(end, stop).toString('ascii') === 'feature') {
        kind = 'feature';
        end = stop;
      } else if (stop - start === 9 && bytes.subarray(end, stop).toString('ascii') === 'locality') {
        kind = 'locality';
        end = stop;
      }
    } else if (end < limit) {
      const next = bytes[end];
      if (ch === 60 && next === 61 && end + 2 < limit && bytes[end + 1] === 61 && bytes[end + 2] === 62) {
        end += 3; // <==>
      } else if (ch === 61 && next === 61 && end + 1 < limit && bytes[end + 1] === 62) {
        end += 2; // ==>
      } else if (isPairPunctuation(ch, next)) {
        end += 1;
      } else if (ch === 46 && next === 46 && end + 1 < limit && bytes[end + 1] === 46) {
        end += 2;
      }
    }
    tokens.push({ kind, byteStart: start, byteEnd: end, text: bytes.subarray(start, end).toString('utf8') });
    pos = end;
  }
  return tokens;
}

function byteOffsetToUtf16(str, targetByte) {
  let bytes = 0;
  for (let i = 0; i < str.length; ) {
    if (bytes === targetByte) return i;
    const cp = str.codePointAt(i);
    const charLen = cp > 0xffff ? 2 : 1;
    bytes += cp <= 0x7f ? 1 : cp <= 0x7ff ? 2 : cp <= 0xffff ? 3 : 4;
    i += charLen;
  }
  return str.length;
}

async function runTests() {
  const { vsctm, oniguruma } = await loadTextMateEngine();
  const registry = await createRegistry(vsctm, oniguruma);
  const dewGrammar = await registry.loadGrammar('source.dew');
  const mdGrammar = await registry.loadGrammar('text.html.markdown');
  assert.ok(dewGrammar, 'Failed to load source.dew grammar');
  assert.ok(mdGrammar, 'Failed to load markdown grammar with Dew injection');

  // 1. Manifest & JSON structure checks
  const pkg = JSON.parse(fs.readFileSync(PACKAGE_PATH, 'utf8'));
  const grammarContribs = pkg.contributes.grammars || [];
  assert.ok(grammarContribs.some((g) => g.language === 'dew' && g.scopeName === 'source.dew'));
  assert.ok(grammarContribs.some((g) => g.scopeName === 'markdown.dew.codeblock' && g.injectTo.includes('text.html.markdown')));
  assert.ok((pkg.contributes.snippets || []).some((s) => s.language === 'dew'));
  assert.ok((pkg.activationEvents || []).includes('onLanguage:dew'),
    'Opening a Dew file should activate the zero-Python Wasm/ESM language service');
  const langClientSrc = fs.readFileSync(path.join(path.dirname(PACKAGE_PATH), 'language-client.js'), 'utf8');
  assert.ok(!/\bpython3?\b/.test(langClientSrc),
    'Language client must not invoke Python when opening a Dew file');
  const extensionSrc = fs.readFileSync(path.join(path.dirname(PACKAGE_PATH), 'extension.js'), 'utf8');
  assert.ok(!/\bpython3?\b/.test(extensionSrc) && !/debugger\.adapter|build_debug\.py/.test(extensionSrc),
    'VS Code extension must launch dew and dewbug natively without Python or legacy debugger.adapter');

  // 2. Comments (// line comments and /* ... */ block comments, Unicode stays comment)
  {
    const lines = tokenizeLines(dewGrammar, [
      '// café résumé { } "unclosed',
      'let x = 1 // trailing { comment',
      '/* a block comment { } "unclosed */ let y = 2',
      'let url = "http://example.com"',
    ], vsctm);
    assert.ok(lines[0].tokens.every((t) => t.scopes.includes('comment.line.double-slash.dew')));
    assert.ok(!lines[0].tokens.some((t) => t.scopes.some((s) => s.startsWith('variable.'))));
    assertHasScope(lines[1], '//', 'comment.line.double-slash.dew');
    assertHasScope(lines[1], 'let', 'storage.type.binding.dew');
    assertHasScope(lines[2], '/*', 'comment.block.dew');
    assertHasScope(lines[2], 'let', 'storage.type.binding.dew');
    assertHasScope(lines[3], 'http://example.com', 'string.quoted.double.dew');
    assertLacksScope(lines[3], 'http://example.com', 'comment.line.double-slash.dew');
  }

  // 3. Strings, byte strings, escapes, malformed escapes, unclosed strings
  {
    const lines = tokenizeLines(dewGrammar, [
      'let a = "hello\\n\\r\\t\\0\\\\\\"\\x2e\\xFF"',
      'let b = b"bytes\\x00"',
      "let bc = b'x' + b'\\xFF' + b'\\''",
      'let bad = "bad\\z\\x1\\xGG"',
      'let unclosed = "missing end',
      'pub fn still_readable() -> U32 { 42 }',
      'let unclosed_esc = "trailing\\"',
      'let after_esc = 7',
      'let empty = ""',
    ], vsctm);
    for (const esc of ['\\n', '\\r', '\\t', '\\0', '\\\\', '\\"', '\\x2e', '\\xFF']) {
      assertHasScope(lines[0], esc, 'constant.character.escape.dew');
    }
    assertHasScope(lines[1], 'b', 'variable.other.dew', 0);
    assertHasScope(lines[1], 'b', 'storage.type.string.dew', 1);
    assertHasScope(lines[1], '\\x00', 'constant.character.escape.dew');
    assertHasScope(lines[1], 'bytes', 'string.quoted.double.bytes.dew');
    assertHasScope(lines[2], 'b', 'storage.type.string.dew', 0);
    assertHasScope(lines[2], 'x', 'string.quoted.single.byte.dew');
    assertHasScope(lines[2], '\\xFF', 'constant.character.escape.dew');
    assertHasScope(lines[2], "\\'", 'constant.character.escape.dew');
    assertHasScope(lines[3], '\\z', 'invalid.illegal.escape.dew');
    assertHasScope(lines[3], '\\x1', 'invalid.illegal.escape.dew');
    assertHasScope(lines[3], '\\x', 'invalid.illegal.escape.dew');
    assertHasScope(lines[4], 'missing end', 'string.quoted.double.dew');
    // Line after unclosed string MUST NOT be colored as a string!
    assertHasScope(lines[5], 'pub', 'storage.modifier.dew');
    assertHasScope(lines[5], 'fn', 'keyword.declaration.function.dew');
    assertHasScope(lines[5], 'still_readable', 'entity.name.function.dew');
    assertLacksScope(lines[5], 'pub', 'string.quoted.double.dew');
    assertHasScope(lines[7], 'let', 'storage.type.binding.dew');
    assertLacksScope(lines[7], 'let', 'string.quoted.double.dew');
    assertHasScope(lines[8], '"', 'punctuation.definition.string.begin.dew', 0);
    assertHasScope(lines[8], '"', 'punctuation.definition.string.end.dew', 1);
  }

  // 4. Numbers (decimal/hex/binary integers, floats, valid suffixes, underscore rules, reject octal/u128)
  {
    const lines = tokenizeLines(dewGrammar, [
      'let ints = (0, 42, 1_000u32, 10U, 255u8, 12i8, 1u16, -2i16, 4usize, -5isize, -2i64, 9i32, 100u64, 0xFF_FFu32, 0b0111_1111u8)',
      'let floats = (1.25, 6.02e23f64, 1.0e-5f32, 1e+10, 0f64, 1_000.25_5e+1_0f32)',
      'let bad_oct = 0o77',
      'let bad_sep = 1__0 + 1_ + 1u128 + 1_u32',
    ], vsctm);
    for (const n of ['0', '42', '255', '12', '2', '9', '100']) {
      assertHasScope(lines[0], n, 'constant.numeric.integer.decimal.dew');
    }
    assertHasScope(lines[0], '0xFF_FF', 'constant.numeric.integer.hex.dew');
    assertHasScope(lines[0], '0b0111_1111', 'constant.numeric.integer.binary.dew');
    assertHasScope(lines[0], 'u32', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'U', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'u8', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'i8', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'u16', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'i16', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'usize', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'isize', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'i64', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'i32', 'storage.type.numeric.dew');
    assertHasScope(lines[0], 'u64', 'storage.type.numeric.dew');
    for (const f of ['1.25', '6.02e23', '1.0e-5', '1e+10', '0', '1_000.25_5e+1_0']) {
      assertHasScope(lines[1], f, 'constant.numeric.float.dew');
    }
    assertHasScope(lines[1], 'f64', 'storage.type.numeric.dew', 0);
    assertHasScope(lines[1], 'f32', 'storage.type.numeric.dew', 0);
    assertHasScope(lines[2], '0o77', 'invalid.illegal.numeric.dew');
    assertLacksScope(lines[2], '0o77', 'constant.numeric');
    // Malformed underscore or unsupported suffix numbers must NOT receive constant.numeric
    for (const bad of ['1__0', '1_', '1u128', '1_u32']) {
      const idx = lines[3].line.indexOf(bad);
      const scopes = scopesAtOffset(lines[3], idx);
      assert.ok(!scopes.some((s) => s.startsWith('constant.numeric')),
        `Invalid numeric ${bad} should not get constant.numeric, got ${JSON.stringify(scopes)}`);
    }
  }

  // 5. Declarations, contextual keywords (test, join, spawn, freestanding), and reserved import
  {
    const lines = tokenizeLines(dewGrammar, [
      'freestanding;',
      'test "double handles nonzero" {',
      'fn branches(test: Bool) -> U32 {',
      'fn join(value: U32) -> U32 { value + 1 }',
      'let child = spawn square(3)',
      'let total = join child + join(4)',
      'pub recursive fn walk<t>(x: t) -> t { x }',
      'pub struct Point<t> { mut x: t; y: t }',
      'enum Answer<t> { Missing; Found(t) }',
      'type Words = &Array<U32>',
      'extern "std:wasi" { fn proc_exit(code: U32) -> Unit = "proc_exit" }',
      'record Node(16, 4) { tag: u16 @ 4; }',
      'root nodes: Node[8200];',
      'import something',
    ], vsctm);
    assertHasScope(lines[0], 'freestanding', 'keyword.other.directive.freestanding.dew');
    assertHasScope(lines[1], 'test', 'keyword.declaration.test.dew');
    assertHasScope(lines[1], 'double handles nonzero', 'string.quoted.double.dew');
    assertHasScope(lines[2], 'test', 'variable.other.dew');
    assertLacksScope(lines[2], 'test', 'keyword.declaration.test.dew');
    assertHasScope(lines[3], 'join', 'entity.name.function.dew');
    assertLacksScope(lines[3], 'join', 'keyword.control.task.dew');
    assertHasScope(lines[4], 'spawn', 'keyword.control.task.dew');
    assertHasScope(lines[5], 'join', 'keyword.control.task.dew', 0);
    assertHasScope(lines[5], 'join', 'entity.name.function.call.dew', 1);
    assertHasScope(lines[6], 'pub', 'storage.modifier.dew');
    assertHasScope(lines[6], 'recursive', 'storage.modifier.dew');
    assertHasScope(lines[6], 'walk', 'entity.name.function.dew');
    assertHasScope(lines[6], 't', 'entity.name.type.parameter.dew', 0);
    assertHasScope(lines[7], 'Point', 'entity.name.type.struct.dew');
    assertHasScope(lines[8], 'Answer', 'entity.name.type.enum.dew');
    assertHasScope(lines[9], 'Words', 'entity.name.type.alias.dew');
    assertHasScope(lines[10], 'extern', 'storage.modifier.dew');
    assertHasScope(lines[10], 'proc_exit', 'entity.name.function.dew');
    assertHasScope(lines[11], 'Node', 'entity.name.type.record.dew');
    assertHasScope(lines[11], 'u16', 'support.type.primitive.record-field.dew');
    assertHasScope(lines[11], '@', 'keyword.operator.offset.dew');
    assertHasScope(lines[12], 'nodes', 'entity.name.variable.root.dew');
    assertHasScope(lines[13], 'import', 'keyword.other.reserved.dew');
  }

  // 6. Generics, nested >> closing, explicit :: forms, AND shifts/comparisons
  {
    const lines = tokenizeLines(dewGrammar, [
      'let nested: Array<Option<U32>> = []',
      'let wrapped: Choice<Pair<I32>> = Choice::Value(p)',
      'let id = identity::<Pair<I32>>(named)',
      'let v = reinterpret::<F64x2>(simd_splat<F64x2>(0.5f64))',
      'let shifted = (x >> 1) + (y << 2)',
      'let cmp = a < b && c > d && MAX < value && value > MIN && a<=b && c>=d',
      'let pt = Point::{ x: 1; y: 2 }',
    ], vsctm);
    // Nested >> in Array<Option<U32>> are TWO closing angle brackets, NOT shift!
    assertHasScope(lines[0], '<', 'punctuation.brackets.angle.dew', 0);
    assertHasScope(lines[0], '<', 'punctuation.brackets.angle.dew', 1);
    assertHasScope(lines[0], '>', 'punctuation.brackets.angle.dew', 0);
    assertHasScope(lines[0], '>', 'punctuation.brackets.angle.dew', 1);
    assertHasScope(lines[1], 'Choice', 'entity.name.type.dew', 0);
    assertHasScope(lines[1], 'Pair', 'entity.name.type.dew', 0);
    assertHasScope(lines[1], '>', 'punctuation.brackets.angle.dew', 0);
    assertHasScope(lines[1], '>', 'punctuation.brackets.angle.dew', 1);
    assertHasScope(lines[2], '::', 'punctuation.accessor.double-colon.dew');
    assertHasScope(lines[2], '<', 'punctuation.brackets.angle.dew', 0);
    assertHasScope(lines[2], '>', 'punctuation.brackets.angle.dew', 0);
    assertHasScope(lines[2], '>', 'punctuation.brackets.angle.dew', 1);
    assertHasScope(lines[3], 'reinterpret', 'support.function.builtin.dew');
    assertHasScope(lines[3], 'simd_splat', 'support.function.builtin.dew');
    assertHasScope(lines[3], 'F64x2', 'support.type.vector.dew', 0);
    assertHasScope(lines[3], 'F64x2', 'support.type.vector.dew', 1);
    // Shifts and comparisons MUST still get operator scopes!
    assertHasScope(lines[4], '>>', 'keyword.operator.bitwise.shift.dew');
    assertHasScope(lines[4], '<<', 'keyword.operator.bitwise.shift.dew');
    assertHasScope(lines[5], '<', 'keyword.operator.comparison.dew', 0);
    assertHasScope(lines[5], '>', 'keyword.operator.comparison.dew', 0);
    assertHasScope(lines[5], '<', 'keyword.operator.comparison.dew', 1);
    assertHasScope(lines[5], '>', 'keyword.operator.comparison.dew', 1);
    assertHasScope(lines[5], '<=', 'keyword.operator.comparison.dew');
    assertHasScope(lines[5], '>=', 'keyword.operator.comparison.dew');
    assertHasScope(lines[6], 'Point', 'entity.name.type.dew');
    assertHasScope(lines[6], '::', 'punctuation.accessor.double-colon.dew');
  }

  // 6b. Type-namespaced declarations, qualified calls, generic dot-calls, and spawn Type::method
  {
    const lines = tokenizeLines(dewGrammar, [
      'pub fn Point::new(x: U32, y: U32) -> Point {',
      'pub fn Array::push<t>(val: &Array<t>, a: t) -> U32 {',
      'fn f64::sqrt(x: f64) -> f64 { x }',
      'let t1 = spawn Math::work(3u32)',
      'let t2 = spawn Math :: work::<U32>(4u32)',
      'let spawn = 1u32',
      'let n = xs.push::<U32>(1u32) + Buf::read(&b)',
    ], vsctm);
    assertHasScope(lines[0], 'fn', 'keyword.declaration.function.dew');
    assertHasScope(lines[0], 'Point', 'entity.name.type.dew', 0);
    assertHasScope(lines[0], '::', 'punctuation.accessor.double-colon.dew');
    assertHasScope(lines[0], 'new', 'entity.name.function.dew');
    assertHasScope(lines[1], 'Array', 'entity.name.type.dew', 0);
    assertHasScope(lines[1], 'push', 'entity.name.function.dew');
    assertHasScope(lines[1], 't', 'entity.name.type.parameter.dew', 0);
    assertHasScope(lines[2], 'f64', 'entity.name.type.dew', 0);
    assertHasScope(lines[2], 'sqrt', 'entity.name.function.dew');
    assertHasScope(lines[3], 'spawn', 'keyword.control.task.dew');
    assertHasScope(lines[3], 'Math', 'entity.name.type.dew');
    assertHasScope(lines[3], 'work', 'entity.name.function.call.dew');
    assertHasScope(lines[4], 'spawn', 'keyword.control.task.dew');
    assertHasScope(lines[4], 'Math', 'entity.name.type.dew');
    assertHasScope(lines[4], 'work', 'entity.name.function.call.dew');
    assertLacksScope(lines[5], 'spawn', 'keyword.control.task.dew');
    assertHasScope(lines[6], 'push', 'entity.name.function.method.dew');
    assertHasScope(lines[6], 'Buf', 'entity.name.type.dew');
    assertHasScope(lines[6], 'read', 'entity.name.function.call.dew');
    assertLacksScope(lines[6], 'read', 'support.function.builtin.dew');
  }

  // 7. #feature directives and incomplete feature string recovery
  {
    const lines = tokenizeLines(dewGrammar, [
      '#feature(target == "x86_64" && (os == "linux" || os != "windows"))',
      'pub fn native_only() -> U32 { 1 }',
      '#feature(mode == "unclosed',
      'pub fn recovers() -> U32 { 2 }',
    ], vsctm);
    assertHasScope(lines[0], '#feature', 'keyword.control.directive.feature.dew');
    assertHasScope(lines[0], 'target', 'variable.other.constant.feature.dew');
    assertHasScope(lines[0], '==', 'keyword.operator.comparison.dew', 0);
    assertHasScope(lines[0], 'x86_64', 'string.quoted.double.dew');
    assertHasScope(lines[0], '&&', 'keyword.operator.logical.dew');
    assertHasScope(lines[0], '||', 'keyword.operator.logical.dew');
    assertHasScope(lines[0], '!=', 'keyword.operator.comparison.dew');
    assertHasScope(lines[1], 'native_only', 'entity.name.function.dew');
    assertLacksScope(lines[1], 'native_only', 'meta.preprocessor.feature.dew');
    assertHasScope(lines[2], 'unclosed', 'string.quoted.double.dew');
    // Next line after incomplete feature string must recover cleanly!
    assertHasScope(lines[3], 'pub', 'storage.modifier.dew');
    assertHasScope(lines[3], 'recovers', 'entity.name.function.dew');
    assertLacksScope(lines[3], 'recovers', 'string.quoted.double.dew');
    assertLacksScope(lines[3], 'recovers', 'meta.preprocessor.feature.dew');
  }

  // 7b. #locality directives and incomplete locality string recovery
  {
    const lines = tokenizeLines(dewGrammar, [
      '#locality("hot_parse")',
      'pub fn fast_scan() -> U32 { 1 }',
      '#locality("unclosed',
      'pub fn recovers_loc() -> U32 { 2 }',
    ], vsctm);
    assertHasScope(lines[0], '#locality', 'keyword.control.directive.locality.dew');
    assertHasScope(lines[0], 'hot_parse', 'string.quoted.double.dew');
    assertHasScope(lines[1], 'fast_scan', 'entity.name.function.dew');
    assertLacksScope(lines[1], 'fast_scan', 'meta.preprocessor.locality.dew');
    assertHasScope(lines[2], 'unclosed', 'string.quoted.double.dew');
    assertHasScope(lines[3], 'recovers_loc', 'entity.name.function.dew');
    assertLacksScope(lines[3], 'recovers_loc', 'meta.preprocessor.locality.dew');
  }

  // 7c. Top-of-function `guard` and `panic` control keywords
  {
    const lines = tokenizeLines(dewGrammar, [
      'fn div_safe(a: U32, b: U32) -> U32 {',
      '    guard b == 0 panic',
      '    guard a == 0 return 0',
      '    a / b',
      '}',
    ], vsctm);
    assertHasScope(lines[1], 'guard', 'keyword.control.dew');
    assertHasScope(lines[1], 'panic', 'keyword.control.dew');
    assertHasScope(lines[2], 'guard', 'keyword.control.dew');
    assertHasScope(lines[2], 'return', 'keyword.control.dew');
  }

  // 7d. Native layout directives (#repr, #align, #non_zero, #section), unsafe, static, const, fn-pointer generics
  {
    const lines = tokenizeLines(dewGrammar, [
      '#repr(C)',
      '#align(4096)',
      '#section(".bss.pages")',
      'pub static mut PAGE: [U64; 512] = zeroed',
      '#non_zero',
      'pub opaque enum NonZeroPtr { NonZeroPtr(USize) }',
      'const LIMIT: USize = 64usize',
      'unsafe fn read_slot(f: fn(U64, U32) -> U64, addr: USize) -> U64 {',
      '    let rebuilt = fn_ptr_from_addr::<fn(U64, U32) -> U64>(addr)',
      '    let sz = sizeof::<NonZeroPtr>() + raw_read::<U64>(addr) + atomic_load::<USize>(addr, 0)',
      '    var tmp: U64 = uninit',
      '    rebuilt(sz, u32_from_u64_trunc(tmp))',
      '}',
    ], vsctm);
    assertHasScope(lines[0], 'repr', 'keyword.control.directive.repr.dew');
    assertHasScope(lines[0], 'C', 'constant.language.repr.dew');
    assertHasScope(lines[1], 'align', 'keyword.control.directive.align.dew');
    assertHasScope(lines[1], '4096', 'constant.numeric.integer.decimal.dew');
    assertHasScope(lines[2], 'section', 'keyword.control.directive.section.dew');
    assertHasScope(lines[2], '.bss.pages', 'string.quoted.double.dew');
    assertHasScope(lines[3], 'static', 'keyword.declaration.static.dew');
    assertHasScope(lines[3], 'PAGE', 'entity.name.variable.static.dew');
    assertHasScope(lines[3], 'zeroed', 'constant.language.null.dew');
    assertHasScope(lines[4], 'non_zero', 'keyword.control.directive.layout.dew');
    assertHasScope(lines[5], 'USize', 'support.type.primitive.dew');
    assertHasScope(lines[6], 'const', 'keyword.declaration.const.dew');
    assertHasScope(lines[6], 'LIMIT', 'entity.name.constant.dew');
    assertHasScope(lines[7], 'unsafe', 'storage.modifier.dew');
    assertHasScope(lines[8], 'fn_ptr_from_addr', 'support.function.builtin.dew');
    assertHasScope(lines[8], '->', 'punctuation.separator.arrow.dew');
    assertHasScope(lines[9], 'sizeof', 'support.function.builtin.dew');
    assertHasScope(lines[9], 'raw_read', 'support.function.builtin.dew');
    assertHasScope(lines[9], 'atomic_load', 'support.function.builtin.dew');
    assertHasScope(lines[10], 'uninit', 'constant.language.null.dew');
    assertHasScope(lines[11], 'u32_from_u64_trunc', 'support.function.builtin.dew');
  }

  // 7e. Contextual `local` visibility modifier vs ordinary identifier
  {
    const lines = tokenizeLines(dewGrammar, [
      'local fn helper(x: U32) -> U32 { x + 1 }',
      'local const MASK: U32 = 0xFF',
      'let local = 1u32',
    ], vsctm);
    assertHasScope(lines[0], 'local', 'storage.modifier.dew');
    assertHasScope(lines[1], 'local', 'storage.modifier.dew');
    assertLacksScope(lines[2], 'local', 'storage.modifier.dew');
  }

  // 8. Types: valid scalars (including I8/U16/I16/USize/ISize) & 128/256-bit vectors vs unsupported scalars (F16, I128, U128)
  {
    const lines = tokenizeLines(dewGrammar, [
      'fn types(a: U8, b: I8, c: U16, d: I16, e: I32, f: U32, g: I64, h: U64, i: USize, j: ISize, k: F16, l: F32, m: F64, n: Bool, s: String) -> Unit {}',
      'fn lower(a: u8, b: i8, c: u16, d: i16, e: i32, f: u32, g: i64, h: u64, i: usize, j: isize, k: f16, l: f32, m: f64, n: bool, s: string) -> Unit {}',
      'fn simd(a: V128, b: I8x16, c: U8x16, d: I16x8, e: U16x8, f: F16x8, g: F32x4, h: F64x2, w: U8x32, x: I32x8, y: U32x8, z: U64x4, q: F64x4) -> i32x4 {}',
      'fn non_scalars(c: I128, d: U128, e: i128, f: u128) -> U32 { 0 }',
    ], vsctm);
    for (const t of ['U8', 'I8', 'U16', 'I16', 'I32', 'U32', 'I64', 'U64', 'USize', 'ISize', 'F16', 'F32', 'F64', 'Bool', 'String', 'Unit']) {
      assertHasScope(lines[0], t, 'support.type.primitive.dew');
    }
    for (const t of ['u8', 'i8', 'u16', 'i16', 'i32', 'u32', 'i64', 'u64', 'usize', 'isize', 'f16', 'f32', 'f64', 'bool', 'string']) {
      assertHasScope(lines[1], t, 'support.type.primitive.dew');
    }
    for (const t of ['V128', 'I8x16', 'U8x16', 'I16x8', 'U16x8', 'F16x8', 'F32x4', 'F64x2', 'U8x32', 'I32x8', 'U32x8', 'U64x4', 'F64x4', 'i32x4']) {
      assertHasScope(lines[2], t, 'support.type.vector.dew');
    }
    for (const fake of ['I128', 'U128', 'i128', 'u128']) {
      assertLacksScope(lines[3], fake, 'support.type');
    }
  }

  // 8b. Unary `&T` reference type shorthand in type annotations and generic arguments
  {
    const lines = tokenizeLines(dewGrammar, [
      'fn demo<t>(xs: &Array<t>, r: &U32) -> &Array<U8> {',
      '  let nested: Option<&Array<U32>> = Option::<&Array<U32>>::Some(&a)',
      '  let refs: Array<&U32> = [&a[0]]',
      '}',
    ], vsctm);
    assertHasScope(lines[0], 'Array', 'support.type.builtin.dew');
    assertHasScope(lines[0], 'U32', 'support.type.primitive.dew');
    assertHasScope(lines[0], 'U8', 'support.type.primitive.dew');
    assertHasScope(lines[1], '&', 'storage.modifier.reference.dew');
    assertHasScope(lines[1], 'Option', 'support.type.builtin.dew');
    assertHasScope(lines[1], 'Array', 'support.type.builtin.dew');
    assertHasScope(lines[2], '&', 'storage.modifier.reference.dew');
    assertHasScope(lines[2], 'U32', 'support.type.primitive.dew');
    assert.equal(lines[3].ruleStack.depth, 1, 'Rule stack leaked after unary &T types');
  }

  // 9. Built-ins vs member properties
  {
    const lines = tokenizeLines(dewGrammar, [
      'let x = u32_pair(u32_low(v), u32_from_u8(b))',
      'let n = values.length + values.len + values.push(1)',
      'let r = ref_get(array_ref(values, 0))',
    ], vsctm);
    assertHasScope(lines[0], 'u32_pair', 'support.function.builtin.dew');
    assertHasScope(lines[0], 'u32_low', 'support.function.builtin.dew');
    assertHasScope(lines[0], 'u32_from_u8', 'support.function.builtin.dew');
    assertHasScope(lines[1], 'length', 'variable.other.member.dew');
    assertLacksScope(lines[1], 'length', 'support.function.builtin.dew');
    assertHasScope(lines[1], 'push', 'entity.name.function.method.dew');
    assertHasScope(lines[2], 'ref_get', 'support.function.builtin.dew');
    assertHasScope(lines[2], 'array_ref', 'support.function.builtin.dew');
  }

  // 10. Markdown fenced-code block injection
  {
    const lines = tokenizeLines(mdGrammar, [
      '```dew',
      'pub fn main() -> U32 { 42 }',
      '```',
      'plain markdown after fence',
    ], vsctm);
    assertHasScope(lines[1], 'pub', 'storage.modifier.dew');
    assertHasScope(lines[1], 'main', 'entity.name.function.dew');
    assertHasScope(lines[1], 'U32', 'support.type.primitive.dew');
    assertHasScope(lines[1], '42', 'constant.numeric.integer.decimal.dew');
    assert.ok(!lines[3].tokens.some((t) => t.scopes.includes('source.dew')));
  }

  // 11. Lexer span parity across real Dew source files in the repository
  const sweepAll = process.argv.includes('--all');
  const parityFiles = sweepAll
    ? require('node:child_process')
      .execFileSync('git', ['ls-files', '*.dew', '*.dw'], { cwd: REPO_ROOT, encoding: 'utf8' })
      .trim()
      .split('\n')
      .filter(Boolean)
    : [
      'self_host/10_frontend/lexer.dew',
      'self_host/10_frontend/features.dew',
      'self_host/10_frontend/simd.dew',
      'self_host/40_driver/module.dew',
      'fixtures/reference.dew',
      'fixtures/scoped-tasks.dew',
      'fixtures/simd-lanes.dew',
      'fixtures/foreign-block.dew',
      'fixtures/hard_slice.dw',
      'fixtures/tooling/snippets_expanded.dew',
      'runtime/foundation/unit.dew',
      'stdlib/json.dew',
    ];
  const multiOps = new Set(['->', '=>', '::', '==', '!=', '<=', '>=', '<<', '&&', '||', '**', '...', '==>', '<==>']);
  let totalCheckedTokens = 0;
  for (const relPath of parityFiles) {
    const fullPath = path.join(REPO_ROOT, relPath);
    const source = fs.readFileSync(fullPath, 'utf8');
    const sourceLines = source.split(/\r?\n/);
    const tmLines = tokenizeLines(dewGrammar, sourceLines, vsctm);
    assert.equal(tmLines[tmLines.length - 1].ruleStack.depth, 1,
      `Grammar rule stack leaked at EOF for ${relPath}`);
    const lexState = { inBlockComment: false };
    for (let i = 0; i < sourceLines.length; i += 1) {
      const lexTokens = scanLineWithDewLexer(sourceLines[i], lexState);
      const tmLine = tmLines[i];
      for (const lexTok of lexTokens) {
        totalCheckedTokens += 1;
        const start16 = byteOffsetToUtf16(sourceLines[i], lexTok.byteStart);
        const end16 = byteOffsetToUtf16(sourceLines[i], lexTok.byteEnd);
        const startScopes = scopesAtOffset(tmLine, start16);
        if (lexTok.kind === 'comment') {
          assert.ok(startScopes.includes('comment.line.double-slash.dew'),
            `${relPath}:${i + 1} comment not scoped: ${lexTok.text}`);
        } else if (lexTok.kind === 'block_comment') {
          assert.ok(startScopes.includes('comment.block.dew'),
            `${relPath}:${i + 1} block comment not scoped: ${lexTok.text}`);
        } else if (lexTok.kind === 'string') {
          assert.ok(startScopes.some((s) => s.startsWith('string.quoted.double')),
            `${relPath}:${i + 1} string not scoped: ${lexTok.text}`);
        } else if (lexTok.kind === 'char') {
          assert.ok(startScopes.some((s) => s.startsWith('string.quoted.single.')),
            `${relPath}:${i + 1} char not scoped: ${lexTok.text}`);
        } else if (lexTok.kind === 'feature') {
          assert.ok(startScopes.includes('keyword.control.directive.feature.dew'),
            `${relPath}:${i + 1} #feature not scoped`);
        } else if (lexTok.kind === 'locality') {
          assert.ok(startScopes.includes('keyword.control.directive.locality.dew'),
            `${relPath}:${i + 1} #locality not scoped`);
        } else if (lexTok.kind === 'number') {
          assert.ok(startScopes.some((s) => s.startsWith('constant.numeric')),
            `${relPath}:${i + 1} number not scoped: ${lexTok.text} -> ${JSON.stringify(startScopes)}`);
          // Verify no part of a valid number token falls outside constant.numeric
          for (let col = start16; col < end16; col += 1) {
            const colScopes = scopesAtOffset(tmLine, col);
            assert.ok(colScopes.some((s) => s.startsWith('constant.numeric')),
              `${relPath}:${i + 1} number ${lexTok.text} split at col ${col}: ${JSON.stringify(colScopes)}`);
          }
        } else if (lexTok.kind === 'word') {
          // A lexer identifier/keyword must be covered by a single TM token (never split mid-word!)
          const covering = tmLine.tokens.find((t) => t.start === start16 && t.end === end16);
          assert.ok(covering,
            `${relPath}:${i + 1} word ${JSON.stringify(lexTok.text)} [${start16},${end16}] split across TM tokens: ` +
            `${JSON.stringify(tmLine.tokens.filter((t) => t.end > start16 && t.start < end16).map((t) => [t.text, t.start, t.end, t.scopes]))}`);
        } else if (multiOps.has(lexTok.text)) {
          const covering = tmLine.tokens.find((t) => t.start === start16 && t.end === end16);
          assert.ok(covering,
            `${relPath}:${i + 1} multi-char operator ${JSON.stringify(lexTok.text)} split across TM tokens`);
        } else if (lexTok.text === '>>') {
          // >> is either a shift operator token OR two closing generic angle tokens
          const covering = tmLine.tokens.find((t) => t.start === start16 && t.end === end16);
          if (covering) {
            assert.ok(covering.scopes.includes('keyword.operator.bitwise.shift.dew'),
              `${relPath}:${i + 1} unexpected scope for >>: ${JSON.stringify(covering.scopes)}`);
          } else {
            assert.ok(scopesAtOffset(tmLine, start16).includes('punctuation.brackets.angle.dew'),
              `${relPath}:${i + 1} split >> first char must be angle bracket`);
            assert.ok(scopesAtOffset(tmLine, start16 + 1).includes('punctuation.brackets.angle.dew'),
              `${relPath}:${i + 1} split >> second char must be angle bracket`);
          }
        }
      }
    }
  }

  // 12. Stress / backtracking / edit-undo tests (Section 7.4)
  {
    const stressLines = [
      'let long_ident = ' + 'a'.repeat(4000) + ' + ' + '1'.repeat(4000),
      'let bad_digits = ' + '1_'.repeat(1500) + 'x',
      'let many_quotes = ' + '"a"'.repeat(1000),
      'let bad_escapes = "' + '\\x\\z\\q\\x1'.repeat(500) + '"',
      'let nested_parens = ' + '('.repeat(300) + '1' + ')'.repeat(300),
      'let nested_generics: ' + 'Array<'.repeat(80) + 'U32' + '>'.repeat(80) + ' = []',
      '#feature(' + '(a == "1") && '.repeat(200) + 'b == "2")',
    ];
    const startMs = performance.now();
    tokenizeLines(dewGrammar, stressLines, vsctm, 1000);
    // Repeated edit/undo cycles (opening/closing quotes and braces)
    const editCycles = [
      ['fn demo() -> U32 {', '    let s = "hello"', '    42', '}'],
      ['fn demo() -> U32 {', '    let s = "hello', '    42', '}'],
      ['fn demo() -> U32 {', '    let s = "hello"', '    42', '}'],
      ['#feature(mode == "fast', 'fn demo() -> U32 { 42 }'],
      ['#feature(mode == "fast")', 'fn demo() -> U32 { 42 }'],
    ];
    for (let i = 0; i < 200; i += 1) {
      const sample = editCycles[i % editCycles.length];
      const tokenized = tokenizeLines(dewGrammar, sample, vsctm);
      assertHasScope(tokenized[tokenized.length - 1], sample[sample.length - 1].includes('42') ? '42' : '}',
        sample[sample.length - 1].includes('42') ? 'constant.numeric.integer.decimal.dew' : 'punctuation.brackets.curly.dew');
    }
    const elapsedMs = performance.now() - startMs;
    assert.ok(elapsedMs < 3000, `Stress + edit/undo suite took too long: ${elapsedMs.toFixed(1)}ms`);
  }

  // 13. Language configuration validation (Section 7.2)
  {
    const langCfg = JSON.parse(fs.readFileSync(LANG_CONFIG_PATH, 'utf8'));
    assert.equal(langCfg.comments.lineComment, '//');
    assert.deepEqual(langCfg.comments.blockComment, ['/*', '*/']);
    assert.ok(!langCfg.autoClosingPairs.some((p) => p.open === '<' || p.close === '>'),
      'Angle brackets must not be unconditional autoClosingPairs');
    const quotePair = langCfg.autoClosingPairs.find((p) => p.open === '"');
    assert.ok(quotePair && quotePair.notIn.includes('string') && quotePair.notIn.includes('comment'));

    const wordRe = new RegExp(`^${langCfg.wordPattern}$`);
    assert.equal(wordRe.test('alpha_123'), true);
    assert.equal(wordRe.test('_wild'), true);
    assert.equal(wordRe.test('café'), false, 'Dew identifiers are ASCII-only');

    const incRe = new RegExp(langCfg.indentationRules.increaseIndentPattern);
    const decRe = new RegExp(langCfg.indentationRules.decreaseIndentPattern);
    assert.equal(incRe.test('pub fn main() -> U32 {'), true);
    assert.equal(incRe.test('pub fn main() -> U32 { // open'), true);
    assert.equal(incRe.test('if a / b == 1 {'), true);
    assert.equal(incRe.test('// pub fn main() -> U32 {'), false, 'Comment braces must not increase indentation');
    assert.equal(incRe.test('let x = 1 // open {'), false, 'Trailing comment brace must not increase indentation');
    assert.equal(incRe.test('let s = "{"'), false, 'String brace must not increase indentation');
    assert.equal(incRe.test('fn one() -> U32 { 1 }'), false, 'Closed single-line block must not increase indentation');
    assert.equal(decRe.test('    }'), true);
    assert.equal(decRe.test('    // }'), false, 'Comment closing brace must not decrease indentation');
  }

  // 14. Snippets validation (Section 7.3)
  {
    const snippets = JSON.parse(fs.readFileSync(SNIPPETS_PATH, 'utf8'));
    const expandedSource = fs.readFileSync(EXPANDED_SNIPPETS_PATH, 'utf8');
    const prefixes = new Set();
    for (const [name, entry] of Object.entries(snippets)) {
      assert.ok(entry.prefix && Array.isArray(entry.body), `Invalid snippet entry: ${name}`);
      assert.notEqual(entry.prefix, 'import', 'Must not provide an import snippet');
      prefixes.add(entry.prefix);
      const joined = entry.body.join('\n');
      assert.ok(!/\b(?:I16|U16)\b/.test(joined), `Snippet ${name} must not use I16/U16`);
      assert.ok(!/\bimport\b/.test(joined), `Snippet ${name} must not use import`);
      assert.ok(expandedSource.includes(`// Snippet: ${entry.prefix}`),
        `Snippet "${entry.prefix}" must be covered by fixtures/tooling/snippets_expanded.dew`);
    }
    // Struct and constructor snippets must NEVER use comma-separated fields
    assert.ok(!snippets.Struct.body.join('\n').includes(','), 'Struct snippet must not use comma-separated fields');
    assert.ok(!snippets['Named Constructor'].body.join('\n').includes(','),
      'Named Constructor snippet must not use comma-separated fields');
    assert.ok(prefixes.has('fn') && prefixes.has('rfn') && prefixes.has('struct') &&
      prefixes.has('enum') && prefixes.has('match') && prefixes.has('while') &&
      prefixes.has('extern') && prefixes.has('test') && prefixes.has('spawn') &&
      prefixes.has('proof') && prefixes.has('specfn') && prefixes.has('lemma') &&
      prefixes.has('requires') && prefixes.has('returns') &&
      prefixes.has('invariant') && prefixes.has('decreases') &&
      prefixes.has('prove') && prefixes.has('forall') && prefixes.has('bmc'));
  }

  // 15. VS Code formal verification commands & proof grammar validation
  {
    const vscodeDir = path.resolve(__dirname, '..');
    const pkg = JSON.parse(fs.readFileSync(path.join(vscodeDir, 'package.json'), 'utf8'));
    const extSrc = fs.readFileSync(path.join(vscodeDir, 'extension.js'), 'utf8');
    const cmds = new Set((pkg.contributes?.commands || []).map((c) => c.command));
    for (const id of [
      'dewdrop.proveProject',
      'dewdrop.proveProjectStrict',
      'dewdrop.buildProject',
      'dewdrop.buildProjectWithProofs',
      'dewdrop.buildProjectOptimizeWithProofs',
    ]) {
      assert.ok(cmds.has(id), `package.json must contribute command ${id}`);
      assert.ok(extSrc.includes(`'${id}'`), `extension.js must register command ${id}`);
    }

    const proofLines = [
      'local spec fn helper(x: U32) -> U32 { x + 1u32 }',
      'local lemma bound_ok(n: U32) {',
      '    requires n < 64u32',
      '    prove helper(n) <= 64u32',
      '    by bmc(64)',
      '}',
      'proof "bounds hold" {',
      '    prove forall(i: U32 in 0u32..4u32, helper(i) > i)',
      '}',
    ];
    const proofRes = tokenizeLines(dewGrammar, proofLines, vsctm);
    assertHasScope(proofRes[0], 'local', 'storage.modifier.dew');
    assertHasScope(proofRes[0], 'spec', 'keyword.control.proof.dew');
    assertHasScope(proofRes[1], 'local', 'storage.modifier.dew');
    assertHasScope(proofRes[1], 'lemma', 'keyword.control.proof.dew');
    assertHasScope(proofRes[1], 'bound_ok', 'entity.name.function.dew');
    assertHasScope(proofRes[2], 'requires', 'keyword.control.proof.dew');
    assertHasScope(proofRes[3], 'prove', 'keyword.control.proof.dew');
    assertHasScope(proofRes[4], 'by', 'keyword.control.proof.dew');
    assertHasScope(proofRes[4], 'bmc', 'keyword.control.proof.dew');
    assertHasScope(proofRes[6], 'proof', 'keyword.declaration.test.dew');
    assertHasScope(proofRes[7], 'forall', 'keyword.control.proof.dew');

    // Phase 1-6 proof constructs: theorem, spec enum, have, calc, tactics, quantifiers, operators, math types
    const leanProofLines = [
      'local recursive theorem add_comm<T>(a: MathInt, b: MathNat) {',
      '    requires a >= 0 ==> b >= 0 && (a == b <==> b == a)',
      '    have h1: a + b == b + a by linear',
      '    have h2: a * b == b * a by ring',
      '    have h3: (a & b) == (b & a) by bitvec',
      '    have h4: a == a by simp',
      '    have h5: a == a by rw [h1]',
      '    have h6: a == a by cases a',
      '    calc {',
      '        a + b == b + a by linear',
      '    }',
      '    prove exists(k: MathInt, k == a + b)',
      '    witness a + b',
      '    obtain (w, hw) = ex',
      '    prove old(a) == a',
      '}',
      'spec enum ListSpec<T> {',
      '    Nil',
      '    Cons(T, Seq<T>)',
      '}',
      'spec fn sets_and_maps(s: Set<MathInt>, m: Map<MathNat, MathInt>) -> Bool { true }',
    ];
    const leanRes = tokenizeLines(dewGrammar, leanProofLines, vsctm);
    assertHasScope(leanRes[0], 'local', 'storage.modifier.dew');
    assertHasScope(leanRes[0], 'recursive', 'storage.modifier.dew');
    assertHasScope(leanRes[0], 'theorem', 'keyword.control.proof.dew');
    assertHasScope(leanRes[0], 'add_comm', 'entity.name.function.dew');
    assertHasScope(leanRes[0], 'MathInt', 'support.type.proof.dew');
    assertHasScope(leanRes[0], 'MathNat', 'support.type.proof.dew');
    assertHasScope(leanRes[1], '==>', 'keyword.operator.logical.proof.dew');
    assertHasScope(leanRes[1], '<==>', 'keyword.operator.logical.proof.dew');
    assertHasScope(leanRes[2], 'have', 'keyword.control.proof.dew');
    assertHasScope(leanRes[2], 'by', 'keyword.control.proof.dew');
    assertHasScope(leanRes[2], 'linear', 'keyword.control.proof.dew');
    assertHasScope(leanRes[3], 'ring', 'keyword.control.proof.dew');
    assertHasScope(leanRes[4], 'bitvec', 'keyword.control.proof.dew');
    assertHasScope(leanRes[5], 'simp', 'keyword.control.proof.dew');
    assertHasScope(leanRes[6], 'rw', 'keyword.control.proof.dew');
    assertHasScope(leanRes[7], 'cases', 'keyword.control.proof.dew');
    assertHasScope(leanRes[8], 'calc', 'keyword.control.proof.dew');
    assertHasScope(leanRes[11], 'exists', 'keyword.control.proof.dew');
    assertHasScope(leanRes[11], 'MathInt', 'support.type.proof.dew');
    assertHasScope(leanRes[12], 'witness', 'keyword.control.proof.dew');
    assertHasScope(leanRes[13], 'obtain', 'keyword.control.proof.dew');
    assertHasScope(leanRes[14], 'old', 'keyword.control.proof.dew');
    assertHasScope(leanRes[16], 'spec', 'keyword.control.proof.dew');
    assertHasScope(leanRes[16], 'enum', 'keyword.declaration.enum.dew');
    assertHasScope(leanRes[16], 'ListSpec', 'entity.name.type.enum.dew');
    assertHasScope(leanRes[18], 'Seq', 'support.type.proof.dew');
    assertHasScope(leanRes[20], 'Set', 'support.type.proof.dew');
    assertHasScope(leanRes[20], 'Map', 'support.type.proof.dew');

    // Negative tests: contextual proof keywords must NOT hijack ordinary identifiers/calls/indexing.
    const negProofLines = [
      'let v = rw[0]',
      'let w = rw(buf)',
      'let have = 1',
      'let exists = 2',
      'let calc = 3',
      'let witness = 4',
      'let obtain = 5',
      'let theorem = 6',
      'let u: Set<U32',
      'pub fn after_unclosed() -> U32 { 1 }',
    ];
    const negRes = tokenizeLines(dewGrammar, negProofLines, vsctm);
    assertLacksScope(negRes[0], 'rw', 'keyword.control.proof.dew');
    assertLacksScope(negRes[1], 'rw', 'keyword.control.proof.dew');
    assertHasScope(negRes[1], 'rw', 'entity.name.function.call.dew');
    assertLacksScope(negRes[2], 'have', 'keyword.control.proof.dew');
    assertLacksScope(negRes[3], 'exists', 'keyword.control.proof.dew');
    assertLacksScope(negRes[4], 'calc', 'keyword.control.proof.dew');
    assertLacksScope(negRes[5], 'witness', 'keyword.control.proof.dew');
    assertLacksScope(negRes[6], 'obtain', 'keyword.control.proof.dew');
    assertLacksScope(negRes[7], 'theorem', 'keyword.control.proof.dew');
    // Unclosed `Set<U32` must NOT leak `meta.generic.arguments.dew` into the following `pub fn`.
    assert.equal(negRes[8].ruleStack.depth, 1, 'Unclosed Set<U32 must reset rule stack at EOL');
    assertLacksScope(negRes[9], 'pub', 'meta.generic.arguments.dew');
    assertHasScope(negRes[9], 'pub', 'storage.modifier.dew');
    assertHasScope(negRes[9], 'fn', 'keyword.declaration.function.dew');
    assertHasScope(negRes[9], 'after_unclosed', 'entity.name.function.dew');

    // Wave 4C: F16/f16 primitive & float suffix, generic constraints, and tightened generic lookahead.
    const w4cLines = [
      'let h: F16 = 1.5f16;',
      'let h2: f16 = 2f16;',
      'let h3 = 1e-2f16;',
      'fn sort<T: ord>(xs: &Array<T>) -> Unit {}',
      'struct Table<K: eq + hash, V: default> { n: U32 }',
      'if MAX<n && MIN>0 { return 1; }',
      'if MAX < n && MIN > 0 { return 2; }',
      'let p: Pair<U32, &Array<U8>> = x;',
    ];
    const w4cRes = tokenizeLines(dewGrammar, w4cLines, vsctm);
    assertHasScope(w4cRes[0], 'F16', 'support.type.primitive.dew');
    assertHasScope(w4cRes[0], 'f16', 'storage.type.numeric.dew');
    assertHasScope(w4cRes[1], 'f16', 'support.type.primitive.dew');
    assertHasScope(w4cRes[1], 'f16', 'storage.type.numeric.dew', 1);
    assertHasScope(w4cRes[2], 'f16', 'storage.type.numeric.dew');
    assertHasScope(w4cRes[3], 'T', 'entity.name.type.parameter.dew');
    assertHasScope(w4cRes[3], ':', 'punctuation.separator.colon.dew');
    assertHasScope(w4cRes[3], 'ord', 'constant.language.impl.dew');
    assertHasScope(w4cRes[4], 'K', 'entity.name.type.parameter.dew');
    assertHasScope(w4cRes[4], 'eq', 'constant.language.impl.dew');
    assertHasScope(w4cRes[4], '+', 'keyword.operator.arithmetic.dew');
    assertHasScope(w4cRes[4], 'hash', 'constant.language.impl.dew');
    assertHasScope(w4cRes[4], 'V', 'entity.name.type.parameter.dew');
    assertHasScope(w4cRes[4], 'default', 'constant.language.impl.dew');
    assertLacksScope(w4cRes[5], 'MAX', 'meta.generic.arguments.dew');
    assertLacksScope(w4cRes[5], 'n', 'meta.generic.arguments.dew');
    assertLacksScope(w4cRes[6], 'MAX', 'meta.generic.arguments.dew');
    assertHasScope(w4cRes[7], 'Pair', 'meta.generic.arguments.dew');
    assertHasScope(w4cRes[7], 'U32', 'support.type.primitive.dew');
  }

  console.log(
    `DEW GRAMMAR TESTS PASSED (${parityFiles.length} real files, ${totalCheckedTokens} lexer tokens verified against TextMate/Oniguruma)`,
  );
}

runTests().catch((err) => {
  console.error(err);
  process.exit(1);
});
