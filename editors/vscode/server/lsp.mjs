#!/usr/bin/env node
// Thin ESM Language Server Protocol (LSP 3.17) stdio server for Dew.
// Delegates all lexing, analysis, position mapping, and queries directly to
// the Dew-compiled `wasm32-js` module (`dew-language.mjs`).

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const SEMANTIC_TOKEN_TYPES = [
  'comment',
  'keyword',
  'type',
  'struct',
  'enum',
  'enumMember',
  'function',
  'parameter',
  'variable',
  'property',
  'number',
  'string',
  'operator',
  'macro',
  'typeParameter',
];

export const SEMANTIC_TOKEN_MODIFIERS = [
  'declaration',
  'readonly',
  'defaultLibrary',
  'modification',
];

const DIAGNOSTIC_MESSAGES = {
  1: ['E001', 'Unterminated string literal'],
  2: ['E002', 'Invalid escape sequence in string literal (valid: \\n, \\r, \\t, \\0, \\\\, \\", \\xHH)'],
  3: ['E003', 'Invalid numeric literal or suffix (Dew supports decimal/0x/0b integers, decimal floats, and u8/i32/u32/i64/u64/f32/f64)'],
  4: ['E004', 'Unterminated block comment /* ... */'],
  5: ['E005', '`import` is not part of Dew; package files share a flat scope and external symbols use `extern`'],
  6: ['E006', 'Unclosed delimiter'],
  7: ['E007', 'Function declaration requires an explicit `-> ReturnType`'],
  8: ['E008', 'Unknown directive; only `#feature(...)` and `#locality(...)` are supported'],
  9: ['E009', 'Named fields and variants are separated by newlines or `;`, not `,`'],
  10: ['E010', 'Duplicate top-level declaration name in package'],
  11: ['E011', 'Unresolved identifier'],
  12: ['E012', 'Unknown field or variant on type'],
  13: ['E013', 'Unexpected closing delimiter'],
  14: ['E014', 'Unsupported scalar type (Dew supports U8, I32, U32, I64, U64, F32, F64, Bool, Unit)'],
  15: ['W001', 'Too many arguments for your chosen target will cause function arguments to spill. Please consider using up to 6 parameters for this function.'],
  16: ['E015', 'Functions support at most 32 parameters'],
  17: ['E016', 'Constant names must start with an uppercase letter (A-Z)'],
  18: ['E017', '`guard` statements must appear at the top of a function body'],
  19: ['E018', '`guard` statement requires `panic` or `return` after its condition'],
  20: ['E019', '`guard` condition must be pure (no mutations, allocations, loops, `assert`, `spawn`, or impure calls)'],
  21: ['E020', '`guard ... panic` is not allowed in `freestanding;` modules'],
};

const BUILTIN_COMPLETIONS = {
  1: ['U8', 25, '8-bit unsigned integer'],
  2: ['I32', 25, '32-bit signed integer'],
  3: ['U32', 25, '32-bit unsigned integer'],
  4: ['I64', 25, '64-bit signed integer'],
  5: ['U64', 25, '64-bit unsigned integer'],
  6: ['F32', 25, '32-bit IEEE 754 float'],
  7: ['F64', 25, '64-bit IEEE 754 float'],
  8: ['Bool', 25, 'Boolean (`true` | `false`)'],
  9: ['Unit', 25, 'Empty unit type'],
  10: ['String', 25, 'UTF-8 byte string'],
  11: ['Array', 25, 'Array<T>'],
  12: ['Ref', 25, 'Ref<T> checked reference'],
  13: ['Option', 13, 'Option<T> (Some | None)'],
  14: ['Result', 13, 'Result<T, E> (Ok | Err)'],
  20: ['assert', 3, 'fn assert(cond: Bool) -> Unit'],
  21: ['u32_pair', 3, 'fn u32_pair(lo: U32, hi: U32) -> U64'],
  22: ['u32_low', 3, 'fn u32_low(v: U64) -> U32'],
  23: ['u32_high', 3, 'fn u32_high(v: U64) -> U32'],
  24: ['u32_from_u8', 3, 'fn u32_from_u8(v: U8) -> U32'],
  25: ['array', 3, 'Array constructor'],
  26: ['spawn', 14, 'Spawn scoped task'],
  27: ['join', 14, 'Join scoped task'],
  28: ['match', 14, 'Pattern match expression'],
  101: ['len', 5, 'Length (U32)'],
  102: ['push', 2, 'Append element to Array<T>'],
};

const BUILTIN_DOCS = {
  U8: '8-bit unsigned integer.',
  I32: '32-bit signed two\'s-complement integer.',
  U32: '32-bit unsigned integer.',
  I64: '64-bit signed two\'s-complement integer.',
  U64: '64-bit unsigned integer.',
  F32: '32-bit IEEE 754 floating-point number.',
  F64: '64-bit IEEE 754 floating-point number.',
  Bool: 'Boolean value (`true` or `false`).',
  Unit: 'Unit type with a single empty value.',
  String: 'Immutable UTF-8 byte sequence (`s.len`, `s[i]`).',
  Array: 'Growable checked array `Array<T>` (`a.len`, `a.push(v)`, `a[i]`).',
  Ref: 'Generational checked handle `Ref<T>` or `Ref<Array<T>>`.',
  assert: 'Traps (exit code 70) if condition is `false`.',
  u32_pair: 'Packs two `U32` values into one `U64` (`lo` in low 32 bits, `hi` in high 32 bits).',
  u32_low: 'Extracts the lower 32 bits of a `U64` as `U32`.',
  u32_high: 'Extracts the upper 32 bits of a `U64` as `U32`.',
  u32_from_u8: 'Zero-extends a `U8` byte to `U32`.',
};

function declKindToCompletionKind(k) {
  switch (k) {
    case 1: case 5: return 3; // Function
    case 2: return 22; // Struct
    case 3: return 13; // Enum
    case 4: return 25; // TypeParameter / Type alias
    case 7: return 5; // Field
    case 8: return 20; // EnumMember
    case 10: return 25; // Builtin type
    case 11: return 3; // Builtin fn
    default: return 6; // Variable
  }
}

function declKindToSymbolKind(k) {
  switch (k) {
    case 1: case 5: case 6: return 12; // Function
    case 2: return 23; // Struct
    case 3: return 10; // Enum
    case 4: return 26; // TypeParameter / Type alias
    case 7: return 8; // Field
    case 8: return 22; // EnumMember
    case 9: return 2; // Module (extern block)
    default: return 13; // Variable
  }
}

function makeRange(sl, sc, el, ec) {
  return {
    start: { line: sl, character: sc },
    end: { line: el, character: ec },
  };
}

function utf16PositionToOffset(text, pos) {
  let line = 0;
  let i = 0;
  const n = text.length;
  while (i < n && line < pos.line) {
    const ch = text.charCodeAt(i);
    if (ch === 13) {
      i += (i + 1 < n && text.charCodeAt(i + 1) === 10) ? 2 : 1;
      line += 1;
    } else if (ch === 10) {
      i += 1;
      line += 1;
    } else {
      i += 1;
    }
  }
  return Math.min(n, i + pos.character);
}

export function applyFormatPlan(sourceText, ops) {
  const sourceBytes = Buffer.from(sourceText, 'utf8');
  if (ops.length === 0) {
    return { changed: sourceBytes.length > 0, bytes: Buffer.alloc(0), text: '' };
  }
  if (ops.length === 2 && ops[0] === 0 && ops[1] === sourceBytes.length) {
    return { changed: false, bytes: sourceBytes, text: sourceText };
  }
  let total = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      total += b - a;
    } else {
      const spaces = a & 0x7fffffff;
      total += (b === 10 ? 1 : b === 20 ? 2 : 0) + spaces;
    }
  }
  const out = Buffer.allocUnsafe(total);
  let dst = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      if (b > a) {
        sourceBytes.copy(out, dst, a, b);
        dst += b - a;
      }
    } else {
      const spaces = a & 0x7fffffff;
      if (b === 10) {
        out[dst++] = 10;
      } else if (b === 20) {
        out[dst++] = 10;
        out[dst++] = 10;
      }
      if (spaces > 0) {
        out.fill(32, dst, dst + spaces);
        dst += spaces;
      }
    }
  }
  const text = out.toString('utf8');
  return { changed: text !== sourceText, bytes: out, text };
}

function endPositionOfText(text) {
  let line = 0;
  let lastLineStart = 0;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text.charCodeAt(i);
    if (ch === 13) {
      if (i + 1 < text.length && text.charCodeAt(i + 1) === 10) i += 1;
      line += 1;
      lastLineStart = i + 1;
    } else if (ch === 10) {
      line += 1;
      lastLineStart = i + 1;
    }
  }
  return { line, character: text.length - lastLineStart };
}

export function applyContentChanges(text, changes) {
  let current = text;
  for (const change of changes) {
    if (!change.range) {
      current = change.text;
    } else {
      const start = utf16PositionToOffset(current, change.range.start);
      const end = utf16PositionToOffset(current, change.range.end);
      current = current.slice(0, start) + change.text + current.slice(end);
    }
  }
  return current;
}

function cleanDocComment(raw) {
  if (!raw) return '';
  return raw
    .split(/\r?\n/)
    .map((line) => line.replace(/^\s*\/\/\/?\s?/, ''))
    .join('\n')
    .trim();
}

function splitSignatureParams(sig) {
  const open = sig.indexOf('(');
  if (open < 0) return [];
  let depth = 0;
  let close = -1;
  for (let i = open; i < sig.length; i += 1) {
    const ch = sig[i];
    if (ch === '(' || ch === '<' || ch === '[') depth += 1;
    else if (ch === ')' || ch === '>' || ch === ']') {
      depth -= 1;
      if (depth === 0 && ch === ')') {
        close = i;
        break;
      }
    }
  }
  if (close < 0) return [];
  const inner = sig.slice(open + 1, close).trim();
  if (!inner) return [];
  const params = [];
  let start = 0;
  let nest = 0;
  for (let i = 0; i < inner.length; i += 1) {
    const ch = inner[i];
    if (ch === '(' || ch === '<' || ch === '[') nest += 1;
    else if ((ch === ')' || ch === '>' || ch === ']') && nest > 0) nest -= 1;
    else if (ch === ',' && nest === 0) {
      params.push(inner.slice(start, i).trim());
      start = i + 1;
    }
  }
  const tail = inner.slice(start).trim();
  if (tail) params.push(tail);
  return params;
}

export function resolveDewLanguageModule(explicitPath) {
  const candidates = [
    explicitPath,
    process.env.DEW_LANGUAGE_SERVICE,
    fileURLToPath(new URL('./dew-language.mjs', import.meta.url)),
    fileURLToPath(new URL('../../../build/language-service/dew-language.mjs', import.meta.url)),
  ].filter(Boolean);
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) return path.resolve(candidate);
  }
  throw new Error(
    `Could not locate dew-language.mjs. Checked: ${candidates.join(', ')}. ` +
      'Build it with `python3 scripts/build_language_service.py`.',
  );
}

export async function loadDewEngine(explicitPath) {
  const modPath = resolveDewLanguageModule(explicitPath);
  const mod = await import(pathToFileURL(modPath).href);
  return mod.instantiate();
}

export function createLanguageService(dew, notify = () => {}) {
  const openDocs = new Map(); // uri -> { version, text }
  const warnedDirs = new Set();
  const MAX_DISCOVERED_FILES = 4096;

  function uriToFsPath(uri) {
    if (!uri || !uri.startsWith('file://')) return null;
    try {
      return fileURLToPath(uri);
    } catch {
      return null;
    }
  }

  function normalizeUri(uri) {
    const fsPath = uriToFsPath(uri);
    return fsPath ? pathToFileURL(fsPath).href : uri;
  }

  function discoverProjectUris(targetUri) {
    const normTarget = normalizeUri(targetUri);
    const fsPath = uriToFsPath(normTarget);
    if (!fsPath) {
      return [normTarget];
    }
    const resolvedTarget = path.resolve(fsPath);
    const dir = path.dirname(resolvedTarget);
    const uris = [];
    const seen = new Set();
    const addPath = (p) => {
      const u = pathToFileURL(path.resolve(p)).href;
      if (!seen.has(u)) {
        seen.add(u);
        uris.push(u);
      }
    };

    // Walk ancestor directories for `sources.txt` (if target is in its manifest or dir) or `dew.json`.
    let curDir = dir;
    let packageRoot = null;
    while (true) {
      const sourcesTxt = path.join(curDir, 'sources.txt');
      if (fs.existsSync(sourcesTxt)) {
        try {
          const lines = fs.readFileSync(sourcesTxt, 'utf8').split(/\r?\n/);
          const listed = [];
          let includesTarget = curDir === dir;
          for (const line of lines) {
            const entry = line.trim();
            if (!entry || entry.startsWith('#')) continue;
            const full = path.resolve(curDir, entry);
            if (full === resolvedTarget) includesTarget = true;
            if (openDocs.has(pathToFileURL(full).href) || fs.existsSync(full)) {
              listed.push(full);
            }
          }
          if (includesTarget && listed.length > 0) {
            for (const p of listed) addPath(p);
            addPath(resolvedTarget);
            return uris;
          }
        } catch {
          // Ignore unreadable sources.txt and continue searching
        }
      }
      if (!packageRoot && fs.existsSync(path.join(curDir, 'dew.json'))) {
        packageRoot = curDir;
      }
      const parent = path.dirname(curDir);
      if (parent === curDir) break;
      curDir = parent;
    }

    // Sibling discovery for package directories (cap at MAX_DISCOVERED_FILES, preserving the first sorted siblings + warning)
    const scanDir = (d) => {
      try {
        const diskFiles = fs
          .readdirSync(d)
          .filter((name) => name.endsWith('.dew') || name.endsWith('.dw'))
          .sort()
          .map((name) => path.join(d, name))
          .filter((full) => {
            try {
              return fs.statSync(full).isFile();
            } catch {
              return false;
            }
          });
        const limit = Math.min(diskFiles.length, MAX_DISCOVERED_FILES);
        for (let i = 0; i < limit; i += 1) {
          addPath(diskFiles[i]);
        }
        if (diskFiles.length > MAX_DISCOVERED_FILES && !warnedDirs.has(d)) {
          warnedDirs.add(d);
          notify('window/logMessage', {
            type: 2,
            message: `Dew LSP: directory ${d} contains ${diskFiles.length} Dew files; truncated sibling discovery to the first ${MAX_DISCOVERED_FILES} files. Add a sources.txt manifest to control package membership.`,
          });
        }
      } catch {
        // Directory may not exist on disk yet
      }
    };
    scanDir(dir);
    if (packageRoot && packageRoot !== dir) {
      scanDir(packageRoot);
    }
    for (const openUri of openDocs.keys()) {
      const op = uriToFsPath(openUri);
      if (op && path.dirname(path.resolve(op)) === dir) {
        addPath(op);
      }
    }
    addPath(resolvedTarget);
    return uris;
  }

  // Bounded LRU cache keyed by ordered (URI, monotonic open-doc gen | disk mtime+size) tuples.
  const projectCache = new Map();
  const MAX_PROJECT_CACHE = 16;
  let nextDocGen = 1;

  function invalidateCacheForUri(uri) {
    for (const [key, entry] of projectCache.entries()) {
      if (entry.uris.includes(uri)) {
        projectCache.delete(key);
      }
    }
  }

  function cacheGetProject(cacheKey) {
    if (!projectCache.has(cacheKey)) return null;
    const entry = projectCache.get(cacheKey);
    projectCache.delete(cacheKey);
    projectCache.set(cacheKey, entry);
    return entry;
  }

  function cacheSetProject(cacheKey, entry) {
    if (projectCache.has(cacheKey)) projectCache.delete(cacheKey);
    projectCache.set(cacheKey, entry);
    if (projectCache.size > MAX_PROJECT_CACHE) {
      const oldest = projectCache.keys().next().value;
      projectCache.delete(oldest);
    }
  }

  function assembleProject(targetUri) {
    const normTarget = normalizeUri(targetUri);
    const uris = discoverProjectUris(normTarget);
    let targetIndex = uris.indexOf(normTarget);
    if (targetIndex < 0) {
      uris.push(normTarget);
      targetIndex = uris.length - 1;
    }
    const keyParts = [];
    for (let i = 0; i < uris.length; i += 1) {
      const u = uris[i];
      if (openDocs.has(u)) {
        const doc = openDocs.get(u);
        keyParts.push(`${u}#g${doc.gen}:v${doc.version}:${doc.text.length}`);
      } else {
        const p = uriToFsPath(u);
        if (p) {
          try {
            const st = fs.statSync(p);
            keyParts.push(`${u}#d${st.mtimeMs}:${st.size}`);
          } catch {
            keyParts.push(`${u}#missing`);
          }
        } else {
          keyParts.push(`${u}#none`);
        }
      }
    }
    const cacheKey = keyParts.join('|');
    const cached = cacheGetProject(cacheKey);
    if (cached) {
      return { ...cached, targetIndex };
    }

    const parts = [];
    const fileStarts = [];
    const fileEnds = [];
    let byteOffset = 0;
    for (let i = 0; i < uris.length; i += 1) {
      const u = uris[i];
      let text = '';
      if (openDocs.has(u)) {
        text = openDocs.get(u).text;
      } else {
        const p = uriToFsPath(u);
        if (p && fs.existsSync(p)) {
          try {
            text = fs.readFileSync(p, 'utf8');
          } catch {
            text = '';
          }
        }
      }
      const byteLen = Buffer.byteLength(text, 'utf8');
      fileStarts.push(byteOffset);
      fileEnds.push(byteOffset + byteLen);
      parts.push(text);
      byteOffset += byteLen + 1; // +1 for '\n' separator
    }
    const source = parts.join('\n');
    const sourceBytes = Buffer.from(source, 'utf8');
    const entry = {
      uris,
      source,
      sourceBytes,
      fileStarts,
      fileEnds,
      cache: {
        diagnosticsRaw: null,
        semanticTokensByFile: new Map(),
        docSymbolsByFile: new Map(),
      },
    };
    cacheSetProject(cacheKey, entry);
    return { ...entry, targetIndex };
  }

  function sliceBytes(sourceBytes, start, end) {
    if (end <= start || start >= sourceBytes.length) return '';
    return sourceBytes.subarray(start, Math.min(end, sourceBytes.length)).toString('utf8');
  }

  function publishDiagnosticsFor(uri) {
    const proj = assembleProject(uri);
    if (proj.cache.diagnosticsRaw === null) {
      proj.cache.diagnosticsRaw = dew.analyze_diagnostics(proj.source, proj.fileStarts, proj.fileEnds);
    }
    const raw = proj.cache.diagnosticsRaw;
    const byFile = new Map();
    for (const u of proj.uris) {
      if (openDocs.has(u)) byFile.set(u, []);
    }
    for (let i = 0; i + 6 < raw.length; i += 7) {
      const fidx = raw[i];
      const u = proj.uris[fidx];
      if (!u || !byFile.has(u)) continue;
      const codeNum = raw[i + 6];
      const [codeStr, message] = DIAGNOSTIC_MESSAGES[codeNum] || [`E${String(codeNum).padStart(3, '0')}`, 'Analysis error'];
      byFile.get(u).push({
        range: makeRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
        severity: raw[i + 5],
        code: codeStr,
        source: 'dewdrop',
        message,
      });
    }
    for (const [docUri, diagnostics] of byFile.entries()) {
      notify('textDocument/publishDiagnostics', { uri: docUri, diagnostics });
    }
  }

  function handleHover(params) {
    const proj = assembleProject(params.textDocument.uri);
    const res = dew.query_hover(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found) return null;
    const name = sliceBytes(proj.sourceBytes, res.name_start, res.name_end);
    const sig = sliceBytes(proj.sourceBytes, res.sig_start, res.sig_end);
    const doc = cleanDocComment(sliceBytes(proj.sourceBytes, res.doc_start, res.doc_end));

    let codeBlock = sig || name;
    let extraDoc = doc;
    if (res.kind === 10 || res.kind === 11) {
      codeBlock = res.kind === 10 ? `type ${name}` : `builtin fn ${name}`;
      extraDoc = BUILTIN_DOCS[name] || '';
    } else if (res.kind >= 21 && res.kind <= 26) {
      const prefix =
        res.kind === 21 ? '(parameter) '
          : res.kind === 23 ? 'var '
            : res.kind === 24 ? '(task) let '
              : res.kind === 26 ? '(type param) '
                : 'let ';
      codeBlock = sig ? `${prefix}${name}: ${sig}` : `${prefix}${name}`;
    }

    const parts = [`\`\`\`dew\n${codeBlock}\n\`\`\``];
    if (extraDoc) parts.push(extraDoc);
    return {
      contents: { kind: 'markdown', value: parts.join('\n\n') },
      range: makeRange(res.range_start_line, res.range_start_col, res.range_end_line, res.range_end_col),
    };
  }

  function handleDefinition(params) {
    const proj = assembleProject(params.textDocument.uri);
    const res = dew.query_definition(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found || res.file_idx >= proj.uris.length) return null;
    return {
      uri: proj.uris[res.file_idx],
      range: makeRange(res.start_line, res.start_col, res.end_line, res.end_col),
    };
  }

  function handleReferences(params) {
    const proj = assembleProject(params.textDocument.uri);
    const includeDecl = params.context?.includeDeclaration !== false;
    const raw = dew.query_references(
      proj.source,
      proj.fileStarts,
      proj.fileEnds,
      {
        file_idx: proj.targetIndex,
        line: params.position.line,
        col: params.position.character,
      },
      includeDecl,
    );
    const locations = [];
    for (let i = 0; i + 4 < raw.length; i += 5) {
      const fidx = raw[i];
      if (fidx < proj.uris.length) {
        locations.push({
          uri: proj.uris[fidx],
          range: makeRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
        });
      }
    }
    return locations;
  }

  function handleCompletion(params) {
    const proj = assembleProject(params.textDocument.uri);
    const raw = dew.query_completions(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    const items = [];
    const seen = new Set();
    for (let i = 0; i + 5 < raw.length; i += 6) {
      const kind = raw[i];
      const bid = raw[i + 5];
      let label;
      let detail;
      let lspKind;
      if (bid > 0) {
        const entry = BUILTIN_COMPLETIONS[bid];
        if (!entry) continue;
        [label, lspKind, detail] = entry;
      } else {
        label = sliceBytes(proj.sourceBytes, raw[i + 1], raw[i + 2]);
        detail = sliceBytes(proj.sourceBytes, raw[i + 3], raw[i + 4]) || undefined;
        lspKind = declKindToCompletionKind(kind);
      }
      if (!label || seen.has(label)) continue;
      seen.add(label);
      const item = { label, kind: lspKind };
      if (detail) item.detail = detail;
      items.push(item);
    }
    return items;
  }

  function handleDocumentSymbol(params) {
    const proj = assembleProject(params.textDocument.uri);
    let raw = proj.cache.docSymbolsByFile.get(proj.targetIndex);
    if (!raw) {
      raw = dew.query_document_symbols(proj.source, proj.fileStarts, proj.fileEnds, proj.targetIndex);
      proj.cache.docSymbolsByFile.set(proj.targetIndex, raw);
    }
    // Note: parent_decl_1based references global decl indices; match child to most recent container whose range encloses it.
    const roots = [];
    const containers = [];
    for (let i = 0; i + 11 < raw.length; i += 12) {
      const kind = raw[i];
      const parentOne = raw[i + 1];
      const name = sliceBytes(proj.sourceBytes, raw[i + 2], raw[i + 3]) || '<unnamed>';
      const range = makeRange(raw[i + 4], raw[i + 5], raw[i + 6], raw[i + 7]);
      const selectionRange = makeRange(raw[i + 8], raw[i + 9], raw[i + 10], raw[i + 11]);
      const sym = {
        name,
        kind: declKindToSymbolKind(kind),
        range,
        selectionRange,
        children: [],
      };
      if (parentOne > 0 && containers.length > 0) {
        const parent = containers[containers.length - 1];
        parent.children.push(sym);
      } else {
        roots.push(sym);
        if (kind === 2 || kind === 3 || kind === 9) {
          containers.push(sym);
        }
      }
    }
    return roots;
  }

  function handleSignatureHelp(params) {
    const proj = assembleProject(params.textDocument.uri);
    const res = dew.query_signature_help(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found) return null;
    const label = sliceBytes(proj.sourceBytes, res.sig_start, res.sig_end);
    const paramLabels = splitSignatureParams(label);
    return {
      signatures: [
        {
          label,
          parameters: paramLabels.map((p) => ({ label: p })),
        },
      ],
      activeSignature: 0,
      activeParameter: Math.min(res.active_param, Math.max(0, paramLabels.length - 1)),
    };
  }

  function handleSemanticTokens(params) {
    const proj = assembleProject(params.textDocument.uri);
    let data = proj.cache.semanticTokensByFile.get(proj.targetIndex);
    if (!data) {
      data = dew.query_semantic_tokens(proj.source, proj.fileStarts, proj.fileEnds, proj.targetIndex);
      proj.cache.semanticTokensByFile.set(proj.targetIndex, data);
    }
    return { data };
  }

  function handlePrepareRename(params) {
    const proj = assembleProject(params.textDocument.uri);
    const raw = dew.query_rename(
      proj.source,
      proj.fileStarts,
      proj.fileEnds,
      {
        file_idx: proj.targetIndex,
        line: params.position.line,
        col: params.position.character,
      },
      '',
    );
    if (raw.length < 6 || raw[0] !== 10) return null;
    return makeRange(raw[2], raw[3], raw[4], raw[5]);
  }

  function handleRename(params) {
    const proj = assembleProject(params.textDocument.uri);
    const raw = dew.query_rename(
      proj.source,
      proj.fileStarts,
      proj.fileEnds,
      {
        file_idx: proj.targetIndex,
        line: params.position.line,
        col: params.position.character,
      },
      params.newName ?? '',
    );
    if (raw.length === 0 || raw[0] !== 0) {
      const status = raw[0] ?? 1;
      const errMsg =
        status === 2 ? `Invalid Dew identifier: "${params.newName}"`
          : status === 3 ? `Cannot rename to reserved Dew keyword or built-in type: "${params.newName}"`
            : status === 4 ? `Name collision: "${params.newName}" is already declared in this scope`
              : 'Symbol at cursor cannot be renamed';
      const err = new Error(errMsg);
      err.code = -32602;
      throw err;
    }
    const changes = {};
    for (let i = 1; i + 4 < raw.length; i += 5) {
      const fidx = raw[i];
      if (fidx < proj.uris.length) {
        const u = proj.uris[fidx];
        if (!changes[u]) changes[u] = [];
        changes[u].push({
          range: makeRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
          newText: params.newName,
        });
      }
    }
    return { changes };
  }

  function handleFormatting(params) {
    const uri = normalizeUri(params.textDocument.uri);
    let text = '';
    if (openDocs.has(uri)) {
      text = openDocs.get(uri).text;
    } else {
      const p = uriToFsPath(uri);
      if (p && fs.existsSync(p)) text = fs.readFileSync(p, 'utf8');
    }
    const tabSize = Number.isInteger(params.options?.tabSize) ? params.options.tabSize : 4;
    const ops = dew.format_plan(text, tabSize);
    const formatted = applyFormatPlan(text, ops);
    if (!formatted.changed) return [];
    return [
      {
        range: { start: { line: 0, character: 0 }, end: endPositionOfText(text) },
        newText: formatted.text,
      },
    ];
  }

  let shutdownRequested = false;

  function handleMessage(msg) {
    const { method, params } = msg;
    switch (method) {
      case 'initialize':
        return {
          capabilities: {
            positionEncoding: 'utf-16',
            textDocumentSync: {
              openClose: true,
              change: 2, // Incremental
              save: { includeText: false },
            },
            hoverProvider: true,
            definitionProvider: true,
            referencesProvider: true,
            completionProvider: { triggerCharacters: ['.', ':'] },
            documentSymbolProvider: true,
            signatureHelpProvider: { triggerCharacters: ['(', ','] },
            documentFormattingProvider: true,
            semanticTokensProvider: {
              legend: {
                tokenTypes: SEMANTIC_TOKEN_TYPES,
                tokenModifiers: SEMANTIC_TOKEN_MODIFIERS,
              },
              full: true,
            },
            renameProvider: { prepareProvider: true },
          },
          serverInfo: { name: 'dewdrop-language-service', version: '0.1.0' },
        };
      case 'initialized':
        return undefined;
      case 'shutdown':
        shutdownRequested = true;
        return null;
      case 'exit':
        process.exit(shutdownRequested ? 0 : 1);
        return undefined;
      case 'textDocument/didOpen': {
        const uri = normalizeUri(params.textDocument.uri);
        invalidateCacheForUri(uri);
        openDocs.set(uri, {
          gen: nextDocGen++,
          version: params.textDocument.version ?? 0,
          text: params.textDocument.text ?? '',
        });
        publishDiagnosticsFor(uri);
        return undefined;
      }
      case 'textDocument/didChange': {
        const uri = normalizeUri(params.textDocument.uri);
        const existing = openDocs.get(uri) || { gen: 0, version: 0, text: '' };
        const updated = applyContentChanges(existing.text, params.contentChanges || []);
        openDocs.set(uri, {
          gen: nextDocGen++,
          version: params.textDocument.version ?? existing.version + 1,
          text: updated,
        });
        publishDiagnosticsFor(uri);
        return undefined;
      }
      case 'textDocument/didSave': {
        const uri = normalizeUri(params.textDocument.uri);
        invalidateCacheForUri(uri);
        publishDiagnosticsFor(uri);
        return undefined;
      }
      case 'textDocument/didClose': {
        const uri = normalizeUri(params.textDocument.uri);
        openDocs.delete(uri);
        invalidateCacheForUri(uri);
        notify('textDocument/publishDiagnostics', { uri, diagnostics: [] });
        return undefined;
      }
      case 'textDocument/hover':
        return handleHover(params);
      case 'textDocument/definition':
        return handleDefinition(params);
      case 'textDocument/references':
        return handleReferences(params);
      case 'textDocument/completion':
        return handleCompletion(params);
      case 'textDocument/documentSymbol':
        return handleDocumentSymbol(params);
      case 'textDocument/signatureHelp':
        return handleSignatureHelp(params);
      case 'textDocument/semanticTokens/full':
        return handleSemanticTokens(params);
      case 'textDocument/prepareRename':
        return handlePrepareRename(params);
      case 'textDocument/rename':
        return handleRename(params);
      case 'textDocument/formatting':
        return handleFormatting(params);
      default:
        if (msg.id !== undefined) {
          const err = new Error(`Method not found: ${method}`);
          err.code = -32601;
          throw err;
        }
        return undefined;
    }
  }

  return { handleMessage, openDocs };
}

export async function startStdioServer(explicitModulePath) {
  const dew = await loadDewEngine(explicitModulePath);

  function send(payload) {
    const body = Buffer.from(JSON.stringify(payload), 'utf8');
    const header = Buffer.from(`Content-Length: ${body.length}\r\n\r\n`, 'ascii');
    process.stdout.write(header);
    process.stdout.write(body);
  }

  const service = createLanguageService(dew, (method, params) => {
    send({ jsonrpc: '2.0', method, params });
  });

  let buffer = Buffer.alloc(0);
  process.stdin.on('data', (chunk) => {
    buffer = Buffer.concat([buffer, chunk]);
    for (;;) {
      const headerEnd = buffer.indexOf('\r\n\r\n');
      if (headerEnd < 0) break;
      const headerText = buffer.subarray(0, headerEnd).toString('ascii');
      const match = /Content-Length:\s*(\d+)/i.exec(headerText);
      if (!match) {
        buffer = buffer.subarray(headerEnd + 4);
        continue;
      }
      const contentLength = Number(match[1]);
      const messageStart = headerEnd + 4;
      if (buffer.length < messageStart + contentLength) break;
      const bodyText = buffer.subarray(messageStart, messageStart + contentLength).toString('utf8');
      buffer = buffer.subarray(messageStart + contentLength);
      let msg;
      try {
        msg = JSON.parse(bodyText);
      } catch (err) {
        send({ jsonrpc: '2.0', id: null, error: { code: -32700, message: err.message } });
        continue;
      }
      try {
        const result = service.handleMessage(msg);
        if (msg.id !== undefined) {
          send({ jsonrpc: '2.0', id: msg.id, result: result === undefined ? null : result });
        }
      } catch (err) {
        if (msg.id !== undefined) {
          send({
            jsonrpc: '2.0',
            id: msg.id,
            error: { code: err.code || -32603, message: err.message || String(err) },
          });
        } else {
          process.stderr.write(
            `dewdrop-language-service notification error (${msg.method || 'unknown'}): ${err && err.stack ? err.stack : String(err)}\n`
          );
        }
      }
    }
  });
}

// Run stdio server when invoked directly as a script
const isMain = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  startStdioServer().catch((err) => {
    process.stderr.write(`dewdrop-language-service startup failed: ${err.message}\n`);
    process.exit(1);
  });
}
