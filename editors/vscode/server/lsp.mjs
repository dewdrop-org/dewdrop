#!/usr/bin/env node
// Thin ESM Language Server Protocol (LSP 3.17) stdio server for Dew.
// Delegates all lexing, analysis, position mapping, formatting, and queries
// directly to the Dew-compiled `wasm32-js` module (`dew-language.mjs`).

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { compileWithWasm, resolveCompilerWasmPath } from './dewdrop-wasm.mjs';
import {
  resolveStdlibFiles,
  resolveStdlibModuleClosure,
  setStdlibScannerEngine,
} from './stdlib-resolve.mjs';
import {
  BUILTIN_COMPLETIONS,
  BUILTIN_DOCS,
  BUILTIN_SIGNATURES,
  DIAGNOSTIC_MESSAGES,
  SEMANTIC_TOKEN_MODIFIERS,
  SEMANTIC_TOKEN_TYPES,
  applyFormatPlan,
  cleanDocComment,
  formatHoverContent,
  splitSignatureParams,
} from './dew-metadata.mjs';

export { SEMANTIC_TOKEN_TYPES, SEMANTIC_TOKEN_MODIFIERS, applyFormatPlan };

function declKindToCompletionKind(k) {
  switch (k) {
    case 1: case 5: return 3; // Function
    case 2: return 22; // Struct
    case 3: return 13; // Enum
    case 4: return 25; // TypeParameter / Type alias
    case 7: return 5; // Field
    case 8: return 20; // EnumMember
    case 10: return 21; // Constant (const)
    case 11: return 6; // Variable (static)
    case 13: return 14; // Keyword/Directive
    case 26: return 25; // Generic TypeParameter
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
    case 10: return 14; // Constant (const)
    case 11: return 13; // Variable (static)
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
  let lineEnd = i;
  while (lineEnd < n) {
    const ch = text.charCodeAt(lineEnd);
    if (ch === 13 || ch === 10) break;
    lineEnd += 1;
  }
  return Math.min(lineEnd, i + Math.max(0, pos.character));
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
  const engine = await mod.instantiate();
  setStdlibScannerEngine(engine);
  return engine;
}

export function createLanguageService(dew, notify = () => {}) {
  setStdlibScannerEngine(dew);
  const openDocs = new Map(); // uri -> { gen, version, text, buf, byteLen, sigHash }
  const warnedDirs = new Set();
  const MAX_DISCOVERED_FILES = 4096;
  const FS_CACHE_TTL_MS = 500;
  let workspaceRootUri = null;

  const dirCache = new Map();
  const fileCache = new Map();

  function computeSigHash(text) {
    return typeof dew.file_signature_hash === 'function' ? dew.file_signature_hash(text) : null;
  }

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

  function getDocRecord(u, now) {
    if (openDocs.has(u)) {
      const doc = openDocs.get(u);
      if (!doc.buf) {
        doc.buf = Buffer.from(doc.text, 'utf8');
        doc.byteLen = doc.buf.length;
      }
      return {
        isOpen: true,
        key: `${u}#g${doc.gen}:v${doc.version}:${doc.text.length}`,
        text: doc.text,
        buf: doc.buf,
        byteLen: doc.byteLen,
      };
    }
    const existing = fileCache.get(u);
    if (existing && (now - existing.checkedAt) < FS_CACHE_TTL_MS) {
      return {
        isOpen: false,
        key: existing.key,
        text: existing.text,
        buf: existing.buf,
        byteLen: existing.byteLen,
      };
    }
    const p = uriToFsPath(u);
    if (!p) {
      const emptyBuf = Buffer.alloc(0);
      return { isOpen: false, key: `${u}#none`, text: '', buf: emptyBuf, byteLen: 0 };
    }
    let st;
    try {
      st = fs.statSync(p);
    } catch {
      fileCache.delete(u);
      const emptyBuf = Buffer.alloc(0);
      return { isOpen: false, key: `${u}#missing`, text: '', buf: emptyBuf, byteLen: 0 };
    }
    if (existing && existing.mtimeMs === st.mtimeMs && existing.size === st.size) {
      existing.checkedAt = now;
      return {
        isOpen: false,
        key: existing.key,
        text: existing.text,
        buf: existing.buf,
        byteLen: existing.byteLen,
      };
    }
    let text = '';
    try {
      text = fs.readFileSync(p, 'utf8');
    } catch {
      text = '';
    }
    const buf = Buffer.from(text, 'utf8');
    const cached = {
      key: `${u}#d${st.mtimeMs}:${st.size}`,
      text,
      buf,
      byteLen: buf.length,
      mtimeMs: st.mtimeMs,
      size: st.size,
      checkedAt: now,
    };
    fileCache.set(u, cached);
    return {
      isOpen: false,
      key: cached.key,
      text: cached.text,
      buf: cached.buf,
      byteLen: cached.byteLen,
    };
  }

  function discoverProjectUris(targetUri, now = Date.now()) {
    const normTarget = normalizeUri(targetUri);
    const fsPath = uriToFsPath(normTarget);
    if (!fsPath) {
      return [normTarget];
    }
    const resolvedTarget = path.resolve(fsPath);
    // When opening a stdlib/*.dew file directly (e.g. via Go-to-Definition), scope it to
    // just that module + its manifest transitive deps rather than scanning all 46 stdlib files.
    const stdlibClosure = resolveStdlibModuleClosure(resolvedTarget);
    if (stdlibClosure) {
      return stdlibClosure.map((p) => pathToFileURL(path.resolve(p)).href);
    }
    const dir = path.dirname(resolvedTarget);

    const cachedDir = dirCache.get(dir);
    if (cachedDir && (now - cachedDir.scannedAt) < FS_CACHE_TTL_MS) {
      if (cachedDir.uriSet.has(normTarget)) {
        return cachedDir.uris;
      }
      const uris = [...cachedDir.uris, normTarget];
      cachedDir.uris = uris;
      cachedDir.uriSet.add(normTarget);
      return uris;
    }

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
            dirCache.set(dir, { uris, uriSet: seen, scannedAt: now });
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

    const SKIP_DIRS = new Set(['.git', 'node_modules', 'build', '.dew', 'dist', 'dist-docs', '.astro']);
    const scanDir = (d, recursive = false) => {
      const collected = [];
      const walk = (cur) => {
        if (collected.length > MAX_DISCOVERED_FILES) return;
        let entries;
        try {
          entries = fs.readdirSync(cur, { withFileTypes: true });
        } catch {
          return;
        }
        entries.sort((a, b) => a.name.localeCompare(b.name));
        for (const ent of entries) {
          if (collected.length > MAX_DISCOVERED_FILES) break;
          if (ent.isFile() && (ent.name.endsWith('.dew') || ent.name.endsWith('.dw'))) {
            collected.push(path.join(cur, ent.name));
          } else if (recursive && ent.isDirectory() && !SKIP_DIRS.has(ent.name)) {
            walk(path.join(cur, ent.name));
          }
        }
      };
      walk(d);
      const limit = Math.min(collected.length, MAX_DISCOVERED_FILES);
      for (let i = 0; i < limit; i += 1) {
        addPath(collected[i]);
      }
      if (collected.length > MAX_DISCOVERED_FILES && !warnedDirs.has(d)) {
        warnedDirs.add(d);
        notify('window/logMessage', {
          type: 2,
          message: `Dew LSP: directory ${d} contains more than ${MAX_DISCOVERED_FILES} Dew files; truncated discovery. Add a sources.txt manifest to control package membership.`,
        });
      }
    };
    if (packageRoot) {
      const srcDir = path.join(packageRoot, 'src');
      if (fs.existsSync(srcDir) && fs.statSync(srcDir).isDirectory()) {
        scanDir(srcDir, true);
      } else {
        scanDir(packageRoot, false);
      }
      if (dir !== packageRoot && !dir.startsWith(srcDir + path.sep) && dir !== srcDir) {
        scanDir(dir, false);
      }
    } else {
      scanDir(dir, false);
    }
    const openScopeDir = packageRoot || dir;
    for (const openUri of openDocs.keys()) {
      const op = uriToFsPath(openUri);
      if (!op) continue;
      const resolvedOpen = path.resolve(op);
      if (packageRoot) {
        const srcDir = path.join(packageRoot, 'src');
        const inSrc = fs.existsSync(srcDir) && resolvedOpen.startsWith(srcDir + path.sep);
        if (inSrc || path.dirname(resolvedOpen) === openScopeDir) {
          addPath(resolvedOpen);
        }
      } else if (path.dirname(resolvedOpen) === dir) {
        addPath(resolvedOpen);
      }
    }
    addPath(resolvedTarget);
    dirCache.set(dir, { uris, uriSet: seen, scannedAt: now });
    return uris;
  }

  function findProjectRootForDir(startDir) {
    let cur = path.resolve(startDir);
    while (true) {
      if (fs.existsSync(path.join(cur, 'dew.json')) || fs.existsSync(path.join(cur, 'sources.txt'))) {
        return cur;
      }
      const parent = path.dirname(cur);
      if (parent === cur) break;
      cur = parent;
    }
    return path.resolve(startDir);
  }

  function collectWorkspaceProjectUris(startDir) {
    const root = findProjectRootForDir(startDir);
    const uris = [];
    const seen = new Set();
    const addPath = (p) => {
      const u = pathToFileURL(path.resolve(p)).href;
      if (!seen.has(u)) {
        seen.add(u);
        uris.push(u);
      }
    };
    const sourcesTxt = path.join(root, 'sources.txt');
    let fromSourcesTxt = false;
    if (fs.existsSync(sourcesTxt)) {
      try {
        for (const rawLine of fs.readFileSync(sourcesTxt, 'utf8').split(/\r?\n/)) {
          const entry = rawLine.trim();
          if (!entry || entry.startsWith('#')) continue;
          const full = path.resolve(root, entry);
          if (openDocs.has(pathToFileURL(full).href) || fs.existsSync(full)) {
            addPath(full);
          }
        }
        if (uris.length > 0) fromSourcesTxt = true;
      } catch {
        // fall through to directory scan
      }
    }
    if (!fromSourcesTxt) {
      const SKIP_DIRS = new Set(['.git', 'node_modules', 'build', '.dew', 'dist', 'dist-docs', '.astro']);
      const srcDir = path.join(root, 'src');
      const scanRoot = fs.existsSync(srcDir) && fs.statSync(srcDir).isDirectory() ? srcDir : root;
      const recursive = scanRoot === srcDir;
      const walk = (cur) => {
        if (uris.length >= MAX_DISCOVERED_FILES) return;
        let entries;
        try {
          entries = fs.readdirSync(cur, { withFileTypes: true });
        } catch {
          return;
        }
        entries.sort((a, b) => a.name.localeCompare(b.name));
        for (const ent of entries) {
          if (uris.length >= MAX_DISCOVERED_FILES) break;
          if (ent.isFile() && (ent.name.endsWith('.dew') || ent.name.endsWith('.dw'))) {
            addPath(path.join(cur, ent.name));
          } else if (recursive && ent.isDirectory() && !SKIP_DIRS.has(ent.name)) {
            walk(path.join(cur, ent.name));
          }
        }
      };
      walk(scanRoot);
      for (const openUri of openDocs.keys()) {
        const op = uriToFsPath(openUri);
        if (!op) continue;
        const resolvedOpen = path.resolve(op);
        if (recursive ? resolvedOpen.startsWith(scanRoot + path.sep) : path.dirname(resolvedOpen) === scanRoot) {
          addPath(resolvedOpen);
        }
      }
    }
    const filesForStdlib = uris.map((u) => {
      const p = uriToFsPath(u);
      let text = '';
      if (openDocs.has(u)) {
        text = openDocs.get(u).text;
      } else if (p) {
        try {
          text = fs.readFileSync(p, 'utf8');
        } catch {
          text = '';
        }
      }
      return { fsPath: p, text };
    });
    const extraStdlib = resolveStdlibFiles(filesForStdlib, {
      targetFsPath: null,
      workspaceDir: root,
      engine: dew,
    });
    for (const sp of extraStdlib) {
      addPath(sp);
    }
    return { root, uris };
  }

  // Bounded LRU cache keyed by ordered (URI, monotonic open-doc gen | disk mtime+size) tuples.
  const projectCache = new Map();
  const MAX_PROJECT_CACHE = 16;
  let nextDocGen = 1;
  let workspaceSymbolsCache = null;

  function invalidateCacheForUri(uri) {
    const fsPath = uriToFsPath(uri);
    if (fsPath) {
      dirCache.delete(path.dirname(path.resolve(fsPath)));
    }
    fileCache.delete(uri);
    workspaceSymbolsCache = null;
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

  const NL_BUF = Buffer.from('\n');

  function buildConcatView(records) {
    const parts = new Array(records.length);
    const bufs = new Array(records.length);
    const fileStarts = new Array(records.length);
    const fileEnds = new Array(records.length);
    let byteOffset = 0;
    for (let i = 0; i < records.length; i += 1) {
      const rec = records[i];
      fileStarts[i] = byteOffset;
      fileEnds[i] = byteOffset + rec.byteLen;
      parts[i] = rec.text;
      bufs[i] = rec.buf;
      byteOffset += rec.byteLen + 1;
    }
    const source = parts.join('\n');
    let _sourceBytes = null;
    return {
      source,
      fileStarts,
      fileEnds,
      get sourceBytes() {
        if (!_sourceBytes) {
          const chunks = new Array(bufs.length * 2 - (bufs.length > 0 ? 1 : 0));
          for (let i = 0; i < bufs.length; i += 1) {
            chunks[i * 2] = bufs[i];
            if (i + 1 < bufs.length) chunks[i * 2 + 1] = NL_BUF;
          }
          _sourceBytes = Buffer.concat(chunks, Math.max(0, byteOffset - 1));
        }
        return _sourceBytes;
      },
    };
  }

  function assembleProject(targetUri) {
    const now = Date.now();
    const normTarget = normalizeUri(targetUri);
    const baseUris = [...discoverProjectUris(normTarget, now)];
    let targetIndex = baseUris.indexOf(normTarget);
    if (targetIndex < 0) {
      baseUris.push(normTarget);
      targetIndex = baseUris.length - 1;
    }
    const baseRecords = new Array(baseUris.length);
    for (let i = 0; i < baseUris.length; i += 1) {
      baseRecords[i] = getDocRecord(baseUris[i], now);
    }
    const wsDir = workspaceRootUri ? uriToFsPath(workspaceRootUri) : null;
    const stdlibPaths = resolveStdlibFiles(
      baseUris.map((u, i) => ({ fsPath: uriToFsPath(u), text: baseRecords[i].text })),
      {
        targetFsPath: uriToFsPath(normTarget),
        workspaceDir: wsDir,
        warn: (message) => notify('window/logMessage', { type: 2, message: `Dew LSP: ${message}` }),
        engine: dew,
      },
    );
    const uris = [...baseUris];
    const records = [...baseRecords];
    const uriSet = new Set(uris);
    const stdlibUriSet = new Set();
    for (const sp of stdlibPaths) {
      const su = pathToFileURL(path.resolve(sp)).href;
      stdlibUriSet.add(su);
      if (!uriSet.has(su)) {
        uriSet.add(su);
        uris.push(su);
        records.push(getDocRecord(su, now));
      }
    }
    const keyParts = new Array(records.length);
    for (let i = 0; i < records.length; i += 1) {
      keyParts[i] = records[i].key;
    }
    const cacheKey = keyParts.join('|');
    const cached = cacheGetProject(cacheKey);
    if (cached) {
      return { ...cached, targetIndex };
    }

    const entry = {
      uris,
      records,
      stdlibUriSet,
      _fullView: null,
      _singleViews: new Map(),
      getFullView() {
        if (!this._fullView) {
          this._fullView = buildConcatView(this.records);
        }
        return this._fullView;
      },
      getSingleView(idx) {
        let view = this._singleViews.get(idx);
        if (!view) {
          const rec = this.records[idx];
          view = {
            source: rec.text,
            sourceBytes: rec.buf,
            fileStarts: [0],
            fileEnds: [rec.byteLen],
          };
          this._singleViews.set(idx, view);
        }
        return view;
      },
      cache: {
        diagnosticsByFile: new Map(),
        semanticTokensByFile: new Map(),
        docSymbolsByFile: new Map(),
        foldingRangesByFile: new Map(),
        codeLensesByFile: new Map(),
        hoverByKey: new Map(),
        defByKey: new Map(),
        typeDefByKey: new Map(),
        highlightsByKey: new Map(),
        inlayHintsByKey: new Map(),
      },
    };
    cacheSetProject(cacheKey, entry);
    return { ...entry, targetIndex };
  }

  function sliceBytes(sourceBytes, start, end) {
    if (end <= start || start >= sourceBytes.length) return '';
    return sourceBytes.subarray(start, Math.min(end, sourceBytes.length)).toString('utf8');
  }

  function decodeDiagnosticsSlice(raw, offset, length, expectedFileIdx) {
    const out = [];
    const end = offset + length;
    for (let i = offset; i + 6 < end; i += 7) {
      if (expectedFileIdx !== null && raw[i] !== expectedFileIdx) continue;
      const codeNum = raw[i + 6];
      const [codeStr, message] = DIAGNOSTIC_MESSAGES[codeNum] || [`E${String(codeNum).padStart(3, '0')}`, 'Analysis error'];
      out.push({
        range: makeRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
        severity: raw[i + 5],
        code: codeStr,
        source: 'dewdrop',
        message,
      });
    }
    return out;
  }

  function decodeDocumentSymbolsSlice(sourceBytes, raw, offset, length) {
    const roots = [];
    const containers = [];
    const end = offset + length;
    for (let i = offset; i + 11 < end; i += 12) {
      const kind = raw[i];
      const parentOne = raw[i + 1];
      const name = sliceBytes(sourceBytes, raw[i + 2], raw[i + 3]) || '<unnamed>';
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
        containers[containers.length - 1].children.push(sym);
      } else {
        roots.push(sym);
        if (kind === 2 || kind === 3 || kind === 9) {
          containers.push(sym);
        }
      }
    }
    return roots;
  }

  // Run single-pass Wasm bundle for `fileIdx`, populating diagnostics, semantic tokens, and document symbols.
  function populateFileBundle(proj, fileIdx) {
    if (proj.cache.diagnosticsByFile.has(fileIdx)) {
      return proj.cache.diagnosticsByFile.get(fileIdx);
    }
    const view = proj.getFullView();
    if (typeof dew.query_file_bundle === 'function') {
      const raw = dew.query_file_bundle(view.source, view.fileStarts, view.fileEnds, fileIdx);
      const diagWords = raw[0] || 0;
      const semWords = raw[1] || 0;
      const symWords = raw[2] || 0;
      const diagOff = 3;
      const semOff = diagOff + diagWords;
      const symOff = semOff + semWords;
      const diagnostics = decodeDiagnosticsSlice(raw, diagOff, diagWords, fileIdx);
      const semData = raw.slice(semOff, semOff + semWords);
      const docSyms = decodeDocumentSymbolsSlice(view.sourceBytes, raw, symOff, symWords);
      proj.cache.diagnosticsByFile.set(fileIdx, diagnostics);
      proj.cache.semanticTokensByFile.set(fileIdx, semData);
      proj.cache.docSymbolsByFile.set(fileIdx, docSyms);
      return diagnostics;
    }
    const raw = dew.analyze_diagnostics_file(view.source, view.fileStarts, view.fileEnds, fileIdx);
    const diagnostics = decodeDiagnosticsSlice(raw, 0, raw.length, fileIdx);
    proj.cache.diagnosticsByFile.set(fileIdx, diagnostics);
    return diagnostics;
  }

  function publishDiagnosticsFor(uri, onlyTarget = false) {
    const proj = assembleProject(uri);
    if (onlyTarget) {
      const diagnostics = populateFileBundle(proj, proj.targetIndex);
      notify('textDocument/publishDiagnostics', { uri: proj.uris[proj.targetIndex], diagnostics });
      return;
    }
    for (let i = 0; i < proj.uris.length; i += 1) {
      const docUri = proj.uris[i];
      if (!openDocs.has(docUri)) continue;
      if (i !== proj.targetIndex && proj.stdlibUriSet && proj.stdlibUriSet.has(docUri)) continue;
      const diagnostics = populateFileBundle(proj, i);
      notify('textDocument/publishDiagnostics', { uri: docUri, diagnostics });
    }
  }

  function handleHover(params) {
    const proj = assembleProject(params.textDocument.uri);
    const key = `${proj.targetIndex}:${params.position.line}:${params.position.character}`;
    if (proj.cache.hoverByKey.has(key)) return proj.cache.hoverByKey.get(key);
    const view = proj.getFullView();
    const res = dew.query_hover(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found) {
      proj.cache.hoverByKey.set(key, null);
      return null;
    }
    const name = sliceBytes(view.sourceBytes, res.name_start, res.name_end);
    const sig = sliceBytes(view.sourceBytes, res.sig_start, res.sig_end);
    const doc = cleanDocComment(sliceBytes(view.sourceBytes, res.doc_start, res.doc_end));
    const { codeBlock, extraDoc } = formatHoverContent(res.kind, name, sig, doc);

    const parts = [`\`\`\`dew\n${codeBlock}\n\`\`\``];
    if (extraDoc) parts.push(extraDoc);
    const result = {
      contents: { kind: 'markdown', value: parts.join('\n\n') },
      range: makeRange(res.range_start_line, res.range_start_col, res.range_end_line, res.range_end_col),
    };
    proj.cache.hoverByKey.set(key, result);
    return result;
  }

  function handleDefinition(params) {
    const proj = assembleProject(params.textDocument.uri);
    const key = `${proj.targetIndex}:${params.position.line}:${params.position.character}`;
    if (proj.cache.defByKey.has(key)) return proj.cache.defByKey.get(key);
    const view = proj.getFullView();
    const res = dew.query_definition(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    const out = (!res.found || res.file_idx >= proj.uris.length)
      ? null
      : {
          uri: proj.uris[res.file_idx],
          range: makeRange(res.start_line, res.start_col, res.end_line, res.end_col),
        };
    proj.cache.defByKey.set(key, out);
    return out;
  }

  function handleReferences(params) {
    const proj = assembleProject(params.textDocument.uri);
    const view = proj.getFullView();
    const includeDecl = params.context?.includeDeclaration !== false;
    const raw = dew.query_references(
      view.source,
      view.fileStarts,
      view.fileEnds,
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

  function extractPrefixAt(proj, pos) {
    const docText = proj.records[proj.targetIndex].text;
    const off = utf16PositionToOffset(docText, pos);
    let s = off;
    while (s > 0 && /[A-Za-z0-9_]/.test(docText[s - 1])) s -= 1;
    return docText.slice(s, off).toLowerCase();
  }

  function handleCompletion(params) {
    const proj = assembleProject(params.textDocument.uri);
    const prefixLower = extractPrefixAt(proj, params.position);
    const view = proj.getFullView();
    const raw = dew.query_completions(view.source, view.fileStarts, view.fileEnds, {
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
      let sortTier = '1_';
      let docText;
      if (bid > 0) {
        const entry = BUILTIN_COMPLETIONS[bid];
        if (!entry) continue;
        [label, lspKind, detail] = entry;
        if (prefixLower && !label.toLowerCase().startsWith(prefixLower)) continue;
        sortTier = (bid >= 101 && bid <= 125) ? '0_' : '2_';
        docText = BUILTIN_DOCS[label] || BUILTIN_DOCS[`#${label}`];
      } else {
        label = sliceBytes(view.sourceBytes, raw[i + 1], raw[i + 2]);
        detail = sliceBytes(view.sourceBytes, raw[i + 3], raw[i + 4]) || undefined;
        lspKind = declKindToCompletionKind(kind);
        if (kind === 7 || kind === 8 || kind >= 20) sortTier = '0_';
      }
      if (!label || seen.has(label)) continue;
      seen.add(label);
      const item = { label, kind: lspKind, sortText: `${sortTier}${label}` };
      if (detail) item.detail = detail;
      if (docText) item.documentation = { kind: 'markdown', value: docText };
      items.push(item);
    }
    return items;
  }

  function handleDocumentSymbol(params) {
    const proj = assembleProject(params.textDocument.uri);
    const cached = proj.cache.docSymbolsByFile.get(proj.targetIndex);
    if (cached) return cached;
    const single = proj.getSingleView(proj.targetIndex);
    const raw = dew.query_document_symbols(single.source, single.fileStarts, single.fileEnds, 0);
    const roots = decodeDocumentSymbolsSlice(single.sourceBytes, raw, 0, raw.length);
    proj.cache.docSymbolsByFile.set(proj.targetIndex, roots);
    return roots;
  }

  function handleSignatureHelp(params) {
    const proj = assembleProject(params.textDocument.uri);
    const view = proj.getFullView();
    const res = dew.query_signature_help(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found) return null;
    const name = sliceBytes(view.sourceBytes, res.name_start, res.name_end);
    let label = sliceBytes(view.sourceBytes, res.sig_start, res.sig_end);
    let docStr = '';
    if (!label && name) {
      label = BUILTIN_SIGNATURES[name] || '';
      docStr = BUILTIN_DOCS[name] || '';
    }
    if (!label) return null;
    const paramLabels = splitSignatureParams(label);
    const sigInfo = {
      label,
      parameters: paramLabels.map((p) => ({ label: p })),
    };
    if (docStr) {
      sigInfo.documentation = { kind: 'markdown', value: docStr };
    }
    return {
      signatures: [sigInfo],
      activeSignature: 0,
      activeParameter: Math.min(res.active_param, Math.max(0, paramLabels.length - 1)),
    };
  }

  function handleTypeDefinition(params) {
    const proj = assembleProject(params.textDocument.uri);
    const key = `${proj.targetIndex}:${params.position.line}:${params.position.character}`;
    if (proj.cache.typeDefByKey.has(key)) return proj.cache.typeDefByKey.get(key);
    const view = proj.getFullView();
    const res = dew.query_type_definition(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    const out = (!res.found || res.file_idx >= proj.uris.length)
      ? null
      : {
          uri: proj.uris[res.file_idx],
          range: makeRange(res.start_line, res.start_col, res.end_line, res.end_col),
        };
    proj.cache.typeDefByKey.set(key, out);
    return out;
  }

  function handleDocumentHighlight(params) {
    const proj = assembleProject(params.textDocument.uri);
    const key = `${proj.targetIndex}:${params.position.line}:${params.position.character}`;
    if (proj.cache.highlightsByKey.has(key)) return proj.cache.highlightsByKey.get(key);
    const view = proj.getFullView();
    const raw = dew.query_document_highlights(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    const out = [];
    for (let i = 0; i + 4 < raw.length; i += 5) {
      out.push({
        range: makeRange(raw[i], raw[i + 1], raw[i + 2], raw[i + 3]),
        kind: raw[i + 4], // 2=Read, 3=Write
      });
    }
    proj.cache.highlightsByKey.set(key, out);
    return out;
  }

  function collectWorkspaceUris(now = Date.now()) {
    const uris = [];
    const seen = new Set();
    const addUri = (u) => {
      const nu = normalizeUri(u);
      if (!seen.has(nu)) {
        seen.add(nu);
        uris.push(nu);
      }
    };
    for (const u of openDocs.keys()) {
      for (const pu of discoverProjectUris(u, now)) addUri(pu);
    }
    const rootFs = uriToFsPath(workspaceRootUri);
    if (rootFs && fs.existsSync(rootFs)) {
      const stack = [rootFs];
      while (stack.length > 0 && uris.length < MAX_DISCOVERED_FILES) {
        const cur = stack.pop();
        let entries;
        try { entries = fs.readdirSync(cur, { withFileTypes: true }); } catch { continue; }
        entries.sort((a, b) => a.name.localeCompare(b.name));
        for (const ent of entries) {
          if (ent.name === '.git' || ent.name === 'build' || ent.name === 'node_modules' || ent.name === 'target') continue;
          const full = path.join(cur, ent.name);
          if (ent.isDirectory()) {
            stack.push(full);
          } else if (ent.isFile() && (ent.name.endsWith('.dew') || ent.name.endsWith('.dw'))) {
            addUri(pathToFileURL(full).href);
            if (uris.length >= MAX_DISCOVERED_FILES) break;
          }
        }
      }
    }
    return uris;
  }

  function handleWorkspaceSymbol(params) {
    const now = Date.now();
    const query = String(params?.query || '').trim().toLowerCase();
    let idx = workspaceSymbolsCache;
    if (!idx || (now - idx.builtAt) >= FS_CACHE_TTL_MS) {
      const uris = collectWorkspaceUris(now);
      if (uris.length === 0) return [];
      const records = uris.map((u) => getDocRecord(u, now));
      const view = buildConcatView(records);
      const raw = dew.query_workspace_symbols(view.source, view.fileStarts, view.fileEnds);
      const allSyms = [];
      for (let i = 0; i + 9 < raw.length; i += 10) {
        const fidx = raw[i];
        if (fidx >= uris.length) continue;
        const name = sliceBytes(view.sourceBytes, raw[i + 2], raw[i + 3]);
        if (!name) continue;
        const sym = {
          name,
          kind: declKindToSymbolKind(raw[i + 1]),
          location: {
            uri: uris[fidx],
            range: makeRange(raw[i + 6], raw[i + 7], raw[i + 8], raw[i + 9]),
          },
        };
        const container = sliceBytes(view.sourceBytes, raw[i + 4], raw[i + 5]);
        if (container) sym.containerName = container;
        allSyms.push({ lower: name.toLowerCase(), sym });
      }
      idx = { allSyms, builtAt: now };
      workspaceSymbolsCache = idx;
    }
    const results = [];
    for (let i = 0; i < idx.allSyms.length; i += 1) {
      const { lower, sym } = idx.allSyms[i];
      let score = 0;
      if (query) {
        if (lower === query) score = 3;
        else if (lower.startsWith(query)) score = 2;
        else if (lower.includes(query)) score = 1;
        else continue;
      }
      results.push({ score, sym });
    }
    results.sort((a, b) => b.score - a.score || a.sym.name.localeCompare(b.sym.name));
    return results.slice(0, 200).map((r) => r.sym);
  }

  function handleFoldingRange(params) {
    const proj = assembleProject(params.textDocument.uri);
    const cached = proj.cache.foldingRangesByFile.get(proj.targetIndex);
    if (cached) return cached;
    const single = proj.getSingleView(proj.targetIndex);
    const raw = dew.query_folding_ranges(single.source, single.fileStarts, single.fileEnds, 0);
    const out = [];
    for (let i = 0; i + 2 < raw.length; i += 3) {
      out.push({
        startLine: raw[i],
        endLine: raw[i + 1],
        kind: raw[i + 2] === 1 ? 'comment' : 'region',
      });
    }
    proj.cache.foldingRangesByFile.set(proj.targetIndex, out);
    return out;
  }

  function handleInlayHint(params) {
    const proj = assembleProject(params.textDocument.uri);
    const startLine = params.range?.start?.line ?? 0;
    const endLine = params.range?.end?.line ?? 0x7fffffff;
    const key = `${proj.targetIndex}:${startLine}:${endLine}`;
    if (proj.cache.inlayHintsByKey.has(key)) return proj.cache.inlayHintsByKey.get(key);
    const view = proj.getFullView();
    const raw = dew.query_inlay_hints(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: startLine,
      col: endLine,
    });
    const hints = [];
    for (let i = 0; i + 4 < raw.length; i += 5) {
      const line = raw[i];
      const col = raw[i + 1];
      const kind = raw[i + 2]; // 1=Type, 2=Parameter
      const text = sliceBytes(view.sourceBytes, raw[i + 3], raw[i + 4]);
      if (!text) continue;
      hints.push({
        position: { line, character: col },
        label: kind === 1 ? `: ${text}` : `${text}:`,
        kind,
        paddingLeft: kind === 1,
        paddingRight: kind === 2,
      });
    }
    proj.cache.inlayHintsByKey.set(key, hints);
    return hints;
  }

  function handleCodeAction(params) {
    const uri = normalizeUri(params.textDocument.uri);
    const proj = assembleProject(uri);
    const docText = proj.records[proj.targetIndex].text;
    const lines = docText.split(/\r?\n/);
    const diagnostics = params.context?.diagnostics || [];
    const actions = [];

    for (const diag of diagnostics) {
      const code = String(diag.code || '');
      if (code === 'E009' && diag.range) {
        actions.push({
          title: 'Replace `,` with `;`',
          kind: 'quickfix',
          diagnostics: [diag],
          isPreferred: true,
          edit: { changes: { [uri]: [{ range: diag.range, newText: ';' }] } },
        });
      } else if (code === 'E007' && diag.range) {
        const ln = diag.range.start.line;
        const lineText = lines[ln] || '';
        const closeParen = lineText.indexOf(')', diag.range.end.character);
        if (closeParen >= 0) {
          const insertPos = { line: ln, character: closeParen + 1 };
          actions.push({
            title: 'Insert explicit `-> Unit` return type',
            kind: 'quickfix',
            diagnostics: [diag],
            isPreferred: true,
            edit: { changes: { [uri]: [{ range: { start: insertPos, end: insertPos }, newText: ' -> Unit' }] } },
          });
        }
      } else if (code === 'E005' && diag.range) {
        const ln = diag.range.start.line;
        const nextLine = Math.min(lines.length, ln + 1);
        actions.push({
          title: 'Remove unsupported `import` statement',
          kind: 'quickfix',
          diagnostics: [diag],
          edit: {
            changes: {
              [uri]: [{
                range: { start: { line: ln, character: 0 }, end: { line: nextLine, character: 0 } },
                newText: '',
              }],
            },
          },
        });
      } else if (code === 'E016' && diag.range) {
        const ln = diag.range.start.line;
        const lineText = lines[ln] || '';
        const ident = lineText.slice(diag.range.start.character, diag.range.end.character);
        if (ident) {
          const upper = ident.toUpperCase();
          actions.push({
            title: `Rename constant to \`${upper}\``,
            kind: 'quickfix',
            diagnostics: [diag],
            isPreferred: true,
            edit: { changes: { [uri]: [{ range: diag.range, newText: upper }] } },
          });
        }
      } else if (code === 'E020' && diag.range) {
        actions.push({
          title: 'Replace `panic` with `return` for freestanding module',
          kind: 'quickfix',
          diagnostics: [diag],
          isPreferred: true,
          edit: { changes: { [uri]: [{ range: diag.range, newText: 'return' }] } },
        });
      }
    }
    return actions;
  }

  function decodeCallHierarchyItem(uris, sourceBytes, raw, offset) {
    const fidx = raw[offset];
    if (fidx >= uris.length) return null;
    const name = sliceBytes(sourceBytes, raw[offset + 3], raw[offset + 4]) || '<unnamed>';
    return {
      name,
      kind: declKindToSymbolKind(raw[offset + 2]),
      uri: uris[fidx],
      range: makeRange(raw[offset + 5], raw[offset + 6], raw[offset + 7], raw[offset + 8]),
      selectionRange: makeRange(raw[offset + 9], raw[offset + 10], raw[offset + 11], raw[offset + 12]),
      data: {
        uri: uris[fidx],
        line: raw[offset + 9],
        character: raw[offset + 10],
      },
    };
  }

  function handlePrepareCallHierarchy(params) {
    const proj = assembleProject(params.textDocument.uri);
    const view = proj.getFullView();
    const raw = dew.query_call_hierarchy(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    }, 0);
    if (raw.length < 14 || raw[0] !== 1) return [];
    const item = decodeCallHierarchyItem(proj.uris, view.sourceBytes, raw, 1);
    return item ? [item] : [];
  }

  function handleCallHierarchyEdges(params, mode) {
    const item = params?.item;
    if (!item?.uri) return [];
    const pos = item.data || item.selectionRange?.start || { line: 0, character: 0 };
    const proj = assembleProject(item.uri);
    const view = proj.getFullView();
    const raw = dew.query_call_hierarchy(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: pos.line,
      col: pos.character,
    }, mode);
    const grouped = new Map();
    for (let i = 0; i + 16 < raw.length; i += 17) {
      const target = decodeCallHierarchyItem(proj.uris, view.sourceBytes, raw, i);
      if (!target) continue;
      const callRange = makeRange(raw[i + 13], raw[i + 14], raw[i + 15], raw[i + 16]);
      const key = `${target.uri}:${target.selectionRange.start.line}:${target.selectionRange.start.character}`;
      if (!grouped.has(key)) {
        grouped.set(key, { item: target, fromRanges: [] });
      }
      grouped.get(key).fromRanges.push(callRange);
    }
    const out = [];
    for (const entry of grouped.values()) {
      out.push(mode === 1
        ? { from: entry.item, fromRanges: entry.fromRanges }
        : { to: entry.item, fromRanges: entry.fromRanges });
    }
    return out;
  }

  function handleSelectionRange(params) {
    const proj = assembleProject(params.textDocument.uri);
    const single = proj.getSingleView(proj.targetIndex);
    const positions = params.positions || [];
    const out = [];
    for (const pos of positions) {
      const raw = dew.query_selection_ranges(single.source, single.fileStarts, single.fileEnds, {
        file_idx: 0,
        line: pos.line,
        col: pos.character,
      });
      let current = null;
      for (let i = raw.length - 4; i >= 0; i -= 4) {
        const range = makeRange(raw[i], raw[i + 1], raw[i + 2], raw[i + 3]);
        current = current ? { range, parent: current } : { range };
      }
      out.push(current || { range: makeRange(pos.line, pos.character, pos.line, pos.character) });
    }
    return out;
  }

  function unquoteDewString(raw) {
    if (raw.length < 2 || raw[0] !== '"' || raw[raw.length - 1] !== '"') return raw;
    const inner = raw.slice(1, -1);
    let out = '';
    for (let i = 0; i < inner.length; i++) {
      const ch = inner[i];
      if (ch === '\\' && i + 1 < inner.length) {
        const next = inner[++i];
        if (next === 'n') out += '\n';
        else if (next === 'r') out += '\r';
        else if (next === 't') out += '\t';
        else if (next === '0') out += '\0';
        else if (next === '\\') out += '\\';
        else if (next === '"') out += '"';
        else if (next === "'") out += "'";
        else if (next === 'x' && i + 2 < inner.length && /^[0-9a-fA-F]{2}$/.test(inner.slice(i + 1, i + 3))) {
          out += String.fromCharCode(parseInt(inner.slice(i + 1, i + 3), 16));
          i += 2;
        } else {
          out += next;
        }
      } else {
        out += ch;
      }
    }
    return out;
  }

  function handleCodeLens(params) {
    const proj = assembleProject(params.textDocument.uri);
    const cached = proj.cache.codeLensesByFile.get(proj.targetIndex);
    if (cached) return cached;
    const view = proj.getFullView();
    const raw = dew.query_code_lenses(view.source, view.fileStarts, view.fileEnds, proj.targetIndex);
    const lenses = [];
    const targetUri = proj.uris[proj.targetIndex];
    for (let i = 0; i + 7 < raw.length; i += 8) {
      const kind = raw[i];
      const sl = raw[i + 3];
      const sc = raw[i + 4];
      const el = raw[i + 5];
      const ec = raw[i + 6];
      const count = raw[i + 7];
      if (kind === 6) {
        const name = unquoteDewString(sliceBytes(view.sourceBytes, raw[i + 1], raw[i + 2]));
        const lineText = sliceBytes(view.sourceBytes, view.fileStarts[proj.targetIndex], raw[i + 1]);
        const isBench = /\bbench\s*$/.test(lineText);
        lenses.push({
          range: makeRange(sl, sc, el, ec),
          command: {
            title: isBench ? 'Run Bench' : 'Run Test',
            command: isBench ? 'dewdrop.runBench' : 'dewdrop.runTest',
            arguments: [targetUri, name],
          },
        });
      } else {
        lenses.push({
          range: makeRange(sl, sc, el, ec),
          command: {
            title: count === 1 ? '1 reference' : `${count} references`,
            command: 'editor.action.showReferences',
            arguments: [targetUri, { line: sl, character: sc }],
          },
        });
      }
    }
    proj.cache.codeLensesByFile.set(proj.targetIndex, lenses);
    return lenses;
  }

  function handleSemanticTokens(params) {
    const proj = assembleProject(params.textDocument.uri);
    let data = proj.cache.semanticTokensByFile.get(proj.targetIndex);
    if (!data) {
      const view = proj.getFullView();
      data = dew.query_semantic_tokens(view.source, view.fileStarts, view.fileEnds, proj.targetIndex);
      proj.cache.semanticTokensByFile.set(proj.targetIndex, data);
    }
    return { data };
  }

  function handlePrepareRename(params) {
    const proj = assembleProject(params.textDocument.uri);
    const targetUri = proj.uris[proj.targetIndex];
    if (proj.stdlibUriSet && proj.stdlibUriSet.has(targetUri)) return null;
    const view = proj.getFullView();
    const defRes = dew.query_definition(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (defRes.found && defRes.file_idx < proj.uris.length && proj.stdlibUriSet && proj.stdlibUriSet.has(proj.uris[defRes.file_idx])) {
      return null;
    }
    const raw = dew.query_rename(
      view.source,
      view.fileStarts,
      view.fileEnds,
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
    const targetUri = proj.uris[proj.targetIndex];
    if (proj.stdlibUriSet && proj.stdlibUriSet.has(targetUri)) {
      const err = new Error('Cannot rename a standard library symbol');
      err.code = -32602;
      throw err;
    }
    const view = proj.getFullView();
    const defRes = dew.query_definition(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (defRes.found && defRes.file_idx < proj.uris.length && proj.stdlibUriSet && proj.stdlibUriSet.has(proj.uris[defRes.file_idx])) {
      const err = new Error('Cannot rename a standard library symbol');
      err.code = -32602;
      throw err;
    }
    const raw = dew.query_rename(
      view.source,
      view.fileStarts,
      view.fileEnds,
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
        if (proj.stdlibUriSet && proj.stdlibUriSet.has(u)) {
          const err = new Error('Cannot rename a standard library symbol');
          err.code = -32602;
          throw err;
        }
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
        workspaceRootUri = params?.rootUri || params?.workspaceFolders?.[0]?.uri || null;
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
            typeDefinitionProvider: true,
            referencesProvider: true,
            documentHighlightProvider: true,
            completionProvider: { triggerCharacters: ['.', ':', '#'] },
            documentSymbolProvider: true,
            workspaceSymbolProvider: true,
            signatureHelpProvider: { triggerCharacters: ['(', ','] },
            documentFormattingProvider: true,
            foldingRangeProvider: true,
            inlayHintProvider: true,
            codeActionProvider: { codeActionKinds: ['quickfix'] },
            callHierarchyProvider: true,
            selectionRangeProvider: true,
            codeLensProvider: { resolveProvider: false },
            semanticTokensProvider: {
              legend: {
                tokenTypes: SEMANTIC_TOKEN_TYPES,
                tokenModifiers: SEMANTIC_TOKEN_MODIFIERS,
              },
              full: true,
            },
            renameProvider: { prepareProvider: true },
          },
          serverInfo: { name: 'dewdrop-language-service', version: '0.2.0' },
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
        const text = params.textDocument.text ?? '';
        const buf = Buffer.from(text, 'utf8');
        invalidateCacheForUri(uri);
        openDocs.set(uri, {
          gen: nextDocGen++,
          version: params.textDocument.version ?? 0,
          text,
          buf,
          byteLen: buf.length,
          sigHash: null,
        });
        publishDiagnosticsFor(uri);
        return undefined;
      }
      case 'textDocument/didChange': {
        const uri = normalizeUri(params.textDocument.uri);
        const existing = openDocs.get(uri) || { gen: 0, version: 0, text: '', sigHash: null };
        const oldSigHash = existing.sigHash !== null ? existing.sigHash : computeSigHash(existing.text);
        const updated = applyContentChanges(existing.text, params.contentChanges || []);
        const newSigHash = computeSigHash(updated);
        const sigUnchanged = oldSigHash !== null && newSigHash !== null && oldSigHash === newSigHash;
        if (!sigUnchanged) {
          workspaceSymbolsCache = null;
        }
        const buf = Buffer.from(updated, 'utf8');
        openDocs.set(uri, {
          gen: nextDocGen++,
          version: params.textDocument.version ?? existing.version + 1,
          text: updated,
          buf,
          byteLen: buf.length,
          sigHash: newSigHash,
        });
        publishDiagnosticsFor(uri, sigUnchanged);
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
      case 'textDocument/typeDefinition':
        return handleTypeDefinition(params);
      case 'textDocument/references':
        return handleReferences(params);
      case 'textDocument/documentHighlight':
        return handleDocumentHighlight(params);
      case 'textDocument/completion':
        return handleCompletion(params);
      case 'textDocument/documentSymbol':
        return handleDocumentSymbol(params);
      case 'workspace/symbol':
        return handleWorkspaceSymbol(params);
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
      case 'textDocument/foldingRange':
        return handleFoldingRange(params);
      case 'textDocument/inlayHint':
        return handleInlayHint(params);
      case 'textDocument/codeAction':
        return handleCodeAction(params);
      case 'textDocument/prepareCallHierarchy':
        return handlePrepareCallHierarchy(params);
      case 'callHierarchy/incomingCalls':
        return handleCallHierarchyEdges(params, 1);
      case 'callHierarchy/outgoingCalls':
        return handleCallHierarchyEdges(params, 2);
      case 'textDocument/selectionRange':
        return handleSelectionRange(params);
      case 'textDocument/codeLens':
        return handleCodeLens(params);
      case 'dewdrop/wasmStatus':
        return {
          languageService: true,
          compilerWasm: resolveCompilerWasmPath(),
        };
      case 'dewdrop/compileCheck': {
        const uri = params?.textDocument?.uri ? normalizeUri(params.textDocument.uri) : null;
        const workspaceDir = typeof params?.workspaceDir === 'string' && params.workspaceDir
          ? path.resolve(params.workspaceDir)
          : (workspaceRootUri ? uriToFsPath(workspaceRootUri) : null);
        const target = params?.target || 'wasm32-wasi';
        const extraArgs = Array.isArray(params?.args) ? params.args : [];
        const virtualFiles = {};
        const fileArgs = [];
        let projectRoot;
        const addVirtualProject = (rootDir, uris, records) => {
          projectRoot = rootDir;
          const usedNames = new Set();
          for (let i = 0; i < uris.length; i += 1) {
            const fp = uriToFsPath(uris[i]);
            let rel = fp && rootDir ? path.relative(rootDir, fp).replace(/\\/g, '/') : '';
            if (!rel || rel.startsWith('..') || path.isAbsolute(rel)) {
              rel = fp ? path.basename(fp) : `file_${i}.dew`;
            }
            let uniqueName = rel;
            let suffix = 1;
            while (usedNames.has(uniqueName)) {
              uniqueName = `ext_${suffix++}/${path.basename(rel)}`;
            }
            usedNames.add(uniqueName);
            const text = records ? records[i].text : getDocRecord(uris[i], Date.now())?.text;
            if (typeof text === 'string') {
              virtualFiles[uniqueName] = text;
              fileArgs.push(uniqueName);
            }
          }
        };
        if (uri) {
          const proj = assembleProject(uri);
          if (proj && proj.uris.length > 0) {
            const anchorFs = uriToFsPath(uri) || uriToFsPath(proj.uris[0]);
            const rootDir = anchorFs ? findProjectRootForDir(path.dirname(anchorFs)) : workspaceDir;
            addVirtualProject(rootDir, proj.uris, proj.records);
          }
        }
        if (fileArgs.length === 0 && workspaceDir) {
          const found = collectWorkspaceProjectUris(workspaceDir);
          if (found.uris.length > 0) {
            addVirtualProject(found.root, found.uris, null);
          }
        }
        if (fileArgs.length === 0 && typeof params?.source === 'string') {
          const name = params.fileName || 'input.dew';
          virtualFiles[name] = params.source;
          fileArgs.push(name);
          const extraStdlib = resolveStdlibFiles(
            [{ fsPath: null, text: params.source }],
            { workspaceDir, engine: dew },
          );
          for (const sp of extraStdlib) {
            try {
              const vname = `stdlib/${path.basename(sp)}`;
              if (!(vname in virtualFiles)) {
                virtualFiles[vname] = fs.readFileSync(sp, 'utf8');
                fileArgs.push(vname);
              }
            } catch {
              // ignore unreadable stdlib file
            }
          }
        }
        if (fileArgs.length === 0) {
          return {
            exitCode: 2,
            bytes: 0,
            elapsedMs: 0,
            stderr: 'No Dew source files found in the current project or workspace.',
            diagnostics: [],
            files: [],
            projectRoot: projectRoot || workspaceDir || null,
          };
        }
        return compileWithWasm({
          args: [`-Dtarget=${target}`, ...extraArgs, ...fileArgs],
          files: virtualFiles,
          preopenDir: projectRoot || workspaceDir || undefined,
        }).then((res) => ({
          exitCode: res.exitCode,
          bytes: res.artifact.length,
          elapsedMs: Number(res.elapsedMs.toFixed(2)),
          stderr: res.stderr,
          diagnostics: res.diagnostics,
          files: fileArgs,
          projectRoot: projectRoot || workspaceDir || null,
        }));
      }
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
        if (result && typeof result.then === 'function') {
          result.then(
            (resolved) => {
              if (msg.id !== undefined) {
                send({ jsonrpc: '2.0', id: msg.id, result: resolved === undefined ? null : resolved });
              }
            },
            (err) => {
              if (msg.id !== undefined) {
                send({
                  jsonrpc: '2.0',
                  id: msg.id,
                  error: { code: err.code || -32603, message: err.message || String(err) },
                });
              }
            },
          );
        } else if (msg.id !== undefined) {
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
            `dewdrop-language-service notification error (${msg.method || 'unknown'}): ${err && err.stack ? err.stack : String(err)}\n`,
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
