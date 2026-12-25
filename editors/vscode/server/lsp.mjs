#!/usr/bin/env node
// Thin ESM Language Server Protocol (LSP 3.17) stdio server for Dew.
// Delegates all lexing, analysis, position mapping, formatting, and queries
// directly to the Dew-compiled `wasm32-js` module (`dew-language.mjs`).

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { compileWithWasm, resolveCompilerWasmPath } from './dewdrop-wasm.mjs';
import {
  findStdlibDir,
  resolveStdlibFiles,
  resolveStdlibModuleClosure,
  setStdlibScannerEngine,
} from './stdlib-resolve.mjs';
import {
  applyFormatPlan,
  formatHoverMarkdown,
  getBuiltinCompletion,
  getBuiltinSignature,
  getCodeActionForDiagnostic,
  getDiagnosticMeta,
  getRenameErrorMessage,
  getSemanticTokenLegend,
  splitSignatureParams,
  unquoteDewString,
} from './dew-metadata.mjs';

export { applyFormatPlan };

const PROOF_LINE_RE = /^(?:prove|have|requires|returns|invariant|decreases|calc|witness|obtain|assume|by)(?![A-Za-z0-9_])/;
const PROOF_TACTIC_RE = /\bby\s+(bmc\s*\([^)]*\)|rw\s*\[[^\]]*\]|cases\s+[^;{}]+|linear|ring|bitvec|simp|rw|cases|bmc)\s*;?\s*$/;
const PROOF_DECL_RE = /^(?:(?:pub|local|recursive|unsafe|export|spec)\s+)*(lemma|theorem|fn)\s+([A-Za-z_][A-Za-z0-9_:]*)|^proof\s+"([^"]*)"/;
const PROOF_NOTE_RE = /(?:\bgoal state:|\btrace:|\bcex:|\[UNDECIDED\]|\[FAILED\])/i;

// Unified stateful per-line lexer for Dew proof/CodeLens scanning.
// Tracks multi-line `/* ... */` block comments, `"..."` strings, `'...'`/`b'...'`
// char/byte literals (with escapes), `//` line comments, and char-by-char brace depth.
function lexDewLine(rawLine, state) {
  let code = '';
  let i = 0;
  let inStr = false;
  let inChar = false;
  let esc = false;
  let depth = state.depth;
  let minDepth = depth;
  let sawCloseToZero = false;
  let zeroDepthText = '';
  let openAfterClose = false;
  const n = rawLine.length;

  while (i < n) {
    if (state.inBlockComment) {
      const end = rawLine.indexOf('*/', i);
      if (end < 0) break;
      state.inBlockComment = false;
      code += ' '.repeat(end + 2 - i);
      i = end + 2;
      continue;
    }
    const ch = rawLine[i];
    if (inStr) {
      code += ch;
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === '"') inStr = false;
      i += 1;
      continue;
    }
    if (inChar) {
      code += ch;
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === "'") inChar = false;
      i += 1;
      continue;
    }
    if (ch === '"') {
      inStr = true;
      code += ch;
      if (sawCloseToZero && depth === 0 && !openAfterClose) zeroDepthText += ch;
      i += 1;
      continue;
    }
    if (ch === "'") {
      inChar = true;
      code += ch;
      if (sawCloseToZero && depth === 0 && !openAfterClose) zeroDepthText += ch;
      i += 1;
      continue;
    }
    if (ch === '/' && i + 1 < n) {
      const nextCh = rawLine[i + 1];
      if (nextCh === '/') break;
      if (nextCh === '*') {
        state.inBlockComment = true;
        code += '  ';
        i += 2;
        continue;
      }
    }
    code += ch;
    if (ch === '{') {
      if (sawCloseToZero && depth === 0) openAfterClose = true;
      depth += 1;
    } else if (ch === '}') {
      depth = Math.max(0, depth - 1);
      if (depth < minDepth) minDepth = depth;
      if (depth === 0) {
        sawCloseToZero = true;
        zeroDepthText = '';
        openAfterClose = false;
      }
    } else if (sawCloseToZero && depth === 0 && !openAfterClose) {
      zeroDepthText += ch;
    }
    i += 1;
  }

  state.depth = depth;
  return {
    code,
    minDepth,
    endDepth: depth,
    sawCloseToZero,
    zeroDepthText: zeroDepthText.trim(),
  };
}

function extractProofTactic(text) {
  const m = PROOF_TACTIC_RE.exec(text);
  return m ? m[1].trim() : null;
}

function cleanGoalText(raw) {
  return raw
    .replace(PROOF_TACTIC_RE, '')
    .replace(/;\s*$/, '')
    .replace(/\{\s*$/, '')
    .trim();
}

function extractReturnsInner(firstLineTrimmed, lines, startIdx, stateAfterLine) {
  const single = /^returns\s*\((.+)\)\s*;?\s*$/.exec(firstLineTrimmed);
  if (single) return single[1];
  const openMatch = /^returns\s*\((.*)$/.exec(firstLineTrimmed);
  if (!openMatch) return null;
  let parenDepth = 1;
  let acc = '';
  const scanChunk = (chunk) => {
    let inStr = false;
    let inChar = false;
    let esc = false;
    for (let k = 0; k < chunk.length; k += 1) {
      const ch = chunk[k];
      if (inStr) {
        acc += ch;
        if (esc) esc = false;
        else if (ch === '\\') esc = true;
        else if (ch === '"') inStr = false;
        continue;
      }
      if (inChar) {
        acc += ch;
        if (esc) esc = false;
        else if (ch === '\\') esc = true;
        else if (ch === "'") inChar = false;
        continue;
      }
      if (ch === '"') { inStr = true; acc += ch; continue; }
      if (ch === "'") { inChar = true; acc += ch; continue; }
      if (ch === '(') {
        parenDepth += 1;
        acc += ch;
      } else if (ch === ')') {
        parenDepth -= 1;
        if (parenDepth === 0) return true;
        acc += ch;
      } else {
        acc += ch;
      }
    }
    return false;
  };
  if (scanChunk(openMatch[1])) return acc.trim();
  const peekState = { inBlockComment: stateAfterLine.inBlockComment, depth: stateAfterLine.depth };
  for (let j = startIdx + 1; j < lines.length; j += 1) {
    const part = lexDewLine(lines[j], peekState).code.trim();
    if (!part) continue;
    if (acc && !acc.endsWith(' ')) acc += ' ';
    if (scanChunk(part)) return acc.trim();
  }
  return acc.trim() || null;
}

export function computeProofInfoview(text, targetLine, cachedProofNotes = null) {
  const empty = {
    found: false,
    isProofLine: false,
    declaration: null,
    hypotheses: [],
    goal: null,
    tactic: null,
    markdown: '',
  };
  if (typeof text !== 'string' || !Number.isInteger(targetLine) || targetLine < 0) {
    return empty;
  }
  const lines = text.split(/\r?\n/);
  if (targetLine >= lines.length) return empty;

  let decl = null;
  let declKind = null;
  let declDepth = -1;
  const state = { inBlockComment: false, depth: 0 };
  // Stack of { depth, text } for scope-aware hypothesis tracking.
  const hypStack = [];
  let hCounter = 0;
  let invCounter = 0;
  let pendingHyp = null;
  const strippedLines = new Array(targetLine + 1);

  let curTrimmed = '';
  for (let i = 0; i <= targetLine; i += 1) {
    const startDepth = state.depth;
    const lex = lexDewLine(lines[i], state);
    const trimmed = lex.code.trim();
    strippedLines[i] = trimmed;
    if (i === targetLine) curTrimmed = trimmed;

    if (startDepth === 0 && trimmed) {
      const dm = PROOF_DECL_RE.exec(trimmed);
      if (dm) {
        decl = dm[3] !== undefined ? `proof "${dm[3]}"` : `${dm[1]} ${dm[2]}`;
        declKind = dm[3] !== undefined ? 'proof' : dm[1];
        declDepth = 0;
        hypStack.length = 0;
        hCounter = 0;
        invCounter = 0;
        pendingHyp = null;
      }
    }

    if (i < targetLine && decl !== null && trimmed) {
      let m;
      if (pendingHyp) {
        if (trimmed !== '{' && trimmed !== '}') {
          hypStack.push({ depth: pendingHyp.depth, text: `${pendingHyp.name} : ${cleanGoalText(trimmed)}` });
        }
        pendingHyp = null;
      } else if ((m = /^requires\s+(.+)/.exec(trimmed))) {
        hCounter += 1;
        hypStack.push({ depth: startDepth, text: `h${hCounter} : ${cleanGoalText(m[1])}` });
      } else if ((m = /^assume\s+(.+)/.exec(trimmed))) {
        hCounter += 1;
        hypStack.push({ depth: startDepth, text: `h${hCounter} : ${cleanGoalText(m[1])}` });
      } else if ((m = /^invariant\s+(.+)/.exec(trimmed))) {
        invCounter += 1;
        hypStack.push({ depth: startDepth, text: `inv${invCounter} : ${cleanGoalText(m[1])}` });
      } else if ((m = /^decreases\s+(.+)/.exec(trimmed))) {
        hypStack.push({ depth: startDepth, text: `dec : ${cleanGoalText(m[1])}` });
      } else if ((m = /^have\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+)/.exec(trimmed))) {
        hypStack.push({ depth: startDepth, text: `${m[1]} : ${cleanGoalText(m[2])}` });
      } else if ((m = /^have\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)/.exec(trimmed))) {
        hypStack.push({ depth: startDepth, text: `${m[1]} : ${cleanGoalText(m[2])}` });
      } else if ((m = /^have\s+([A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*$/.exec(trimmed))) {
        pendingHyp = { name: m[1], depth: startDepth };
      } else if ((m = /^obtain\s*(\([^)]*\)|[A-Za-z_][A-Za-z0-9_,\s:]*)\s*=\s*(.+)/.exec(trimmed))) {
        hypStack.push({ depth: startDepth, text: `${m[1].trim()} : ${cleanGoalText(m[2])}` });
      }
    }

    if (lex.sawCloseToZero || lex.minDepth < startDepth) {
      while (hypStack.length > 0 && hypStack[hypStack.length - 1].depth > lex.minDepth) {
        hypStack.pop();
      }
      if (pendingHyp && pendingHyp.depth > lex.minDepth) {
        pendingHyp = null;
      }
      if (decl !== null && lex.minDepth <= declDepth) {
        const nextDm = lex.sawCloseToZero && lex.zeroDepthText ? PROOF_DECL_RE.exec(lex.zeroDepthText) : null;
        if (nextDm) {
          decl = nextDm[3] !== undefined ? `proof "${nextDm[3]}"` : `${nextDm[1]} ${nextDm[2]}`;
          declKind = nextDm[3] !== undefined ? 'proof' : nextDm[1];
          declDepth = 0;
          hypStack.length = 0;
          hCounter = 0;
          invCounter = 0;
          pendingHyp = null;
        } else if (i < targetLine) {
          decl = null;
          declKind = null;
          declDepth = -1;
          hypStack.length = 0;
          hCounter = 0;
          invCounter = 0;
          pendingHyp = null;
        }
      }
    }
  }

  const isProofKeywordLine = PROOF_LINE_RE.test(curTrimmed);
  const inProofDecl = declKind === 'lemma' || declKind === 'theorem' || declKind === 'proof';
  if (!isProofKeywordLine && !inProofDecl) {
    return empty;
  }

  let goal = null;
  let tactic = extractProofTactic(curTrimmed);
  let m;
  if ((m = /^prove\s+(.+)/.exec(curTrimmed))) {
    goal = cleanGoalText(m[1]);
  } else if ((m = /^have\s+[A-Za-z_][A-Za-z0-9_]*\s*:\s*(.+)/.exec(curTrimmed))) {
    goal = cleanGoalText(m[1]);
  } else if ((m = /^have\s+[A-Za-z_][A-Za-z0-9_]*\s*=\s*(.+)/.exec(curTrimmed))) {
    goal = cleanGoalText(m[1]);
  } else if (/^have\s+[A-Za-z_][A-Za-z0-9_]*\s*[:=]\s*$/.exec(curTrimmed)) {
    const peekState = { inBlockComment: state.inBlockComment, depth: state.depth };
    for (let j = targetLine + 1; j < lines.length; j += 1) {
      const next = lexDewLine(lines[j], peekState).code.trim();
      if (!next) continue;
      if (goal === null) {
        goal = cleanGoalText(next);
        if (!tactic) tactic = extractProofTactic(next);
        if (tactic) break;
      } else {
        const nm = /^by\s+(.+)/.exec(next);
        if (nm) tactic = nm[1].replace(/;\s*$/, '').trim();
        break;
      }
    }
  } else if ((m = /^requires\s+(.+)/.exec(curTrimmed))) {
    goal = cleanGoalText(m[1]);
  } else if (/^returns\s*\(/.test(curTrimmed)) {
    const inner = extractReturnsInner(curTrimmed, lines, targetLine, state);
    if (inner !== null) goal = cleanGoalText(inner);
  } else if ((m = /^invariant\s+(.+)/.exec(curTrimmed))) {
    goal = cleanGoalText(m[1]);
  } else if ((m = /^decreases\s+(.+)/.exec(curTrimmed))) {
    goal = cleanGoalText(m[1]);
  } else if ((m = /^assume\s+(.+)/.exec(curTrimmed))) {
    goal = cleanGoalText(m[1]);
  } else if ((m = /^witness\s+(.+)/.exec(curTrimmed))) {
    goal = `witness ${cleanGoalText(m[1])}`;
  } else if ((m = /^obtain\s+(.+)/.exec(curTrimmed))) {
    goal = cleanGoalText(m[1]);
  } else if (/^calc\b/.test(curTrimmed)) {
    goal = cleanGoalText(curTrimmed);
  } else if ((m = /^by\s+(.+)/.exec(curTrimmed))) {
    tactic = m[1].replace(/;\s*$/, '').trim();
    // Look up the immediately preceding proof goal line in the same block (block comments already stripped).
    let prevNonEmpty = null;
    for (let j = targetLine - 1; j >= 0; j -= 1) {
      const prev = strippedLines[j];
      if (!prev) continue;
      if (prevNonEmpty === null) {
        const pm = /^(?:prove|have\s+[A-Za-z_][A-Za-z0-9_]*\s*[:=]|requires|invariant|decreases|assume)\s+(.+)/.exec(prev);
        if (pm) {
          goal = cleanGoalText(pm[1]);
          break;
        }
        prevNonEmpty = prev;
      } else {
        if (/^(?:prove|have\s+[A-Za-z_][A-Za-z0-9_]*\s*[:=]|requires|invariant|decreases|assume)\s*$/.test(prev)) {
          goal = cleanGoalText(prevNonEmpty);
        }
        break;
      }
    }
  }

  // Peek at the next non-empty comment-stripped line for a standalone `by <tactic>` continuation.
  if (!tactic && isProofKeywordLine && !/^by\b/.test(curTrimmed)) {
    const peekState = { inBlockComment: state.inBlockComment, depth: state.depth };
    for (let j = targetLine + 1; j < lines.length; j += 1) {
      const next = lexDewLine(lines[j], peekState).code.trim();
      if (!next) continue;
      const nm = /^by\s+(.+)/.exec(next);
      if (nm) tactic = nm[1].replace(/;\s*$/, '').trim();
      break;
    }
  }

  const hypotheses = hypStack.map((h) => h.text);
  const diagLines = [];
  if (cachedProofNotes instanceof Map) {
    const lineNotes = cachedProofNotes.get(targetLine);
    if (Array.isArray(lineNotes)) {
      for (const note of lineNotes) diagLines.push(note);
    }
  }

  const header = decl ? `**Dewdrop Proof State** (\`${decl}\`)` : '**Dewdrop Proof State**';
  const bodyLines = [];
  if (hypotheses.length > 0) {
    bodyLines.push('-- hypotheses');
    for (const h of hypotheses) bodyLines.push(h);
  }
  if (goal !== null || tactic !== null) {
    bodyLines.push('-- goal');
    const goalPart = goal !== null ? `⊢ ${goal}` : '⊢ (context)';
    bodyLines.push(tactic ? `${goalPart}  (by ${tactic})` : goalPart);
  } else if (hypotheses.length === 0) {
    bodyLines.push('-- goal');
    bodyLines.push(`⊢ (${decl || 'proof'})`);
  }
  if (diagLines.length > 0) {
    bodyLines.push('-- verifier');
    for (const d of diagLines) bodyLines.push(d);
  }
  const markdown = `${header}\n\`\`\`dew\n${bodyLines.join('\n')}\n\`\`\``;

  const result = {
    found: true,
    isProofLine: isProofKeywordLine,
    declaration: decl,
    hypotheses,
    goal,
    tactic,
    markdown,
  };
  if (diagLines.length > 0) result.diagnostics = diagLines;
  return result;
}

function resolveStderrFileUri(filePart, fileArgToUri, projectRoot) {
  const normPart = filePart.replace(/\\/g, '/').replace(/^\.\//, '');
  if (fileArgToUri instanceof Map) {
    if (fileArgToUri.has(filePart)) return fileArgToUri.get(filePart);
    if (fileArgToUri.has(normPart)) return fileArgToUri.get(normPart);
  }
  if (/^[A-Za-z]:\//.test(normPart)) {
    if (process.platform === 'win32') {
      return pathToFileURL(path.resolve(filePart)).href;
    }
    return `file:///${normPart}`;
  }
  if (path.isAbsolute(filePart)) {
    return pathToFileURL(path.resolve(filePart)).href;
  }
  if (projectRoot) {
    const resolved = path.resolve(projectRoot, filePart);
    const rel = path.relative(projectRoot, resolved).replace(/\\/g, '/');
    if (fileArgToUri instanceof Map && fileArgToUri.has(rel)) {
      return fileArgToUri.get(rel);
    }
    return pathToFileURL(resolved).href;
  }
  return null;
}

export function cacheProofNotesFromStderr(cacheMap, stderr, fileArgToUri = null, projectRoot = null) {
  // Always clear cached notes for every URI in the compileCheck batch first,
  // even when stderr is empty, so fixed proofs never keep stale notes.
  if (fileArgToUri instanceof Map) {
    for (const u of fileArgToUri.values()) {
      if (u) cacheMap.delete(u);
    }
  }
  if (!stderr || typeof stderr !== 'string') return;
  const lines = stderr.split(/\r?\n/);
  for (const raw of lines) {
    if (!PROOF_NOTE_RE.test(raw)) continue;
    const lm = /((?:[A-Za-z]:)?[^\s:]+\.dew):(\d+)(?::\d+)?\s*:?\s*(.*)/.exec(raw);
    if (!lm) continue;
    const uriKey = resolveStderrFileUri(lm[1], fileArgToUri, projectRoot);
    if (!uriKey) continue;
    const line0 = Math.max(0, Number(lm[2]) - 1);
    let bucket = cacheMap.get(uriKey);
    if (!bucket) {
      bucket = new Map();
      cacheMap.set(uriKey, bucket);
    }
    let arr = bucket.get(line0);
    if (!arr) {
      arr = [];
      bucket.set(line0, arr);
    }
    arr.push(raw.trim());
  }
}

const SKIP_DIRS = new Set(['.git', 'node_modules', 'build', '.dew', 'dist', 'dist-docs', '.astro', 'target']);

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
      const lo = Math.min(start, end);
      const hi = Math.max(start, end);
      current = current.slice(0, lo) + change.text + current.slice(hi);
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
      'Build it with `just language-service`.',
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
  const STDLIB_DIR_CACHE_TTL_MS = 5000;
  let workspaceRootUri = null;

  const dirCache = new Map();
  const negativeManifestCache = new Map();
  const fileCache = new Map();
  const stdlibDirCache = new Map();
  const stdlibClosureCache = new Map();
  const cachedProofNotes = new Map(); // normalized file:// URI -> Map<line0, string[]>

  function getCachedStdlibDir(targetFsPath, wsDir, now) {
    const targetDir = targetFsPath ? path.dirname(path.resolve(targetFsPath)) : '';
    const wsKey = wsDir ? path.resolve(wsDir) : '';
    const key = `${targetDir}\0${wsKey}`;
    const cached = stdlibDirCache.get(key);
    if (cached && (now - cached.checkedAt) < STDLIB_DIR_CACHE_TTL_MS) {
      return cached.dir;
    }
    const hintDirs = [];
    if (targetDir) hintDirs.push(targetDir);
    if (wsKey) hintDirs.push(wsKey);
    const dir = findStdlibDir(hintDirs);
    if (stdlibDirCache.has(key)) stdlibDirCache.delete(key);
    stdlibDirCache.set(key, { dir, checkedAt: now });
    if (stdlibDirCache.size > 64) {
      const oldest = stdlibDirCache.keys().next().value;
      stdlibDirCache.delete(oldest);
    }
    return dir;
  }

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

  function readSourcesManifest(dir, checkTarget = null) {
    const sourcesTxt = path.join(dir, 'sources.txt');
    if (!fs.existsSync(sourcesTxt)) return null;
    try {
      const listed = [];
      let includesTarget = checkTarget === null;
      for (const rawLine of fs.readFileSync(sourcesTxt, 'utf8').split(/\r?\n/)) {
        const entry = rawLine.trim();
        if (!entry || entry.startsWith('#')) continue;
        const full = path.resolve(dir, entry);
        if (checkTarget && full === checkTarget) includesTarget = true;
        if (openDocs.has(pathToFileURL(full).href) || fs.existsSync(full)) {
          listed.push(full);
        }
      }
      return includesTarget && listed.length > 0 ? listed : null;
    } catch {
      return null;
    }
  }

  function scanDewDir(rootDir, recursive, addPath, warnOnTruncate = false) {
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
    walk(rootDir);
    const limit = Math.min(collected.length, MAX_DISCOVERED_FILES);
    for (let i = 0; i < limit; i += 1) addPath(collected[i]);
    if (warnOnTruncate && collected.length > MAX_DISCOVERED_FILES && !warnedDirs.has(rootDir)) {
      warnedDirs.add(rootDir);
      notify('window/logMessage', {
        type: 2,
        message: `Dew LSP: directory ${rootDir} contains more than ${MAX_DISCOVERED_FILES} Dew files; truncated discovery. Add a sources.txt manifest to control package membership.`,
      });
    }
  }

  function discoverProjectUris(targetUri, now = Date.now()) {
    const normTarget = normalizeUri(targetUri);
    const fsPath = uriToFsPath(normTarget);
    if (!fsPath) return [normTarget];
    const resolvedTarget = path.resolve(fsPath);
    let stdlibClosure;
    const cachedClosure = stdlibClosureCache.get(resolvedTarget);
    if (cachedClosure && (now - cachedClosure.checkedAt) < FS_CACHE_TTL_MS) {
      stdlibClosure = cachedClosure.paths;
    } else {
      stdlibClosure = resolveStdlibModuleClosure(resolvedTarget);
      if (stdlibClosureCache.has(resolvedTarget)) stdlibClosureCache.delete(resolvedTarget);
      stdlibClosureCache.set(resolvedTarget, { paths: stdlibClosure, checkedAt: now });
      if (stdlibClosureCache.size > 256) {
        const oldest = stdlibClosureCache.keys().next().value;
        stdlibClosureCache.delete(oldest);
      }
    }
    if (stdlibClosure) {
      return stdlibClosure.map((p) => pathToFileURL(path.resolve(p)).href);
    }
    const dir = path.dirname(resolvedTarget);

    const cachedDir = dirCache.get(dir);
    if (cachedDir && (now - cachedDir.scannedAt) < FS_CACHE_TTL_MS) {
      if (cachedDir.uriSet.has(normTarget)) return cachedDir.uris;
      if (!cachedDir.fromManifest) {
        const uris = [...cachedDir.uris, normTarget];
        cachedDir.uris = uris;
        cachedDir.uriSet.add(normTarget);
        return uris;
      }
    }
    const cachedNeg = negativeManifestCache.get(normTarget);
    if (cachedNeg && (now - cachedNeg.scannedAt) < FS_CACHE_TTL_MS) {
      return cachedNeg.uris;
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

    let curDir = dir;
    let packageRoot = null;
    let sawSourcesTxt = false;
    while (true) {
      if (fs.existsSync(path.join(curDir, 'sources.txt'))) sawSourcesTxt = true;
      const listed = readSourcesManifest(curDir, resolvedTarget);
      if (listed) {
        for (const p of listed) addPath(p);
        addPath(resolvedTarget);
        dirCache.set(dir, { uris, uriSet: seen, scannedAt: now, fromManifest: true });
        return uris;
      }
      if (!packageRoot && fs.existsSync(path.join(curDir, 'dew.json'))) {
        packageRoot = curDir;
      }
      const parent = path.dirname(curDir);
      if (parent === curDir) break;
      curDir = parent;
    }

    if (packageRoot) {
      const srcDir = path.join(packageRoot, 'src');
      if (fs.existsSync(srcDir) && fs.statSync(srcDir).isDirectory()) {
        scanDewDir(srcDir, true, addPath, true);
      } else {
        scanDewDir(packageRoot, false, addPath, true);
      }
      if (dir !== packageRoot && !dir.startsWith(srcDir + path.sep) && dir !== srcDir) {
        scanDewDir(dir, false, addPath, true);
      }
    } else {
      scanDewDir(dir, false, addPath, true);
    }
    const openScopeDir = packageRoot || dir;
    for (const openUri of openDocs.keys()) {
      const op = uriToFsPath(openUri);
      if (!op) continue;
      const resolvedOpen = path.resolve(op);
      if (packageRoot) {
        const srcDir = path.join(packageRoot, 'src');
        const inSrc = fs.existsSync(srcDir) && resolvedOpen.startsWith(srcDir + path.sep);
        if (inSrc || path.dirname(resolvedOpen) === openScopeDir) addPath(resolvedOpen);
      } else if (path.dirname(resolvedOpen) === dir) {
        addPath(resolvedOpen);
      }
    }
    addPath(resolvedTarget);
    if (!sawSourcesTxt) {
      dirCache.set(dir, { uris, uriSet: seen, scannedAt: now, fromManifest: false });
    } else {
      negativeManifestCache.set(normTarget, { dir, uris, scannedAt: now });
    }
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
    const listed = readSourcesManifest(root);
    if (listed) {
      for (const p of listed) addPath(p);
    } else {
      const srcDir = path.join(root, 'src');
      const scanRoot = fs.existsSync(srcDir) && fs.statSync(srcDir).isDirectory() ? srcDir : root;
      const recursive = scanRoot === srcDir;
      scanDewDir(scanRoot, recursive, addPath, false);
      for (const openUri of openDocs.keys()) {
        const op = uriToFsPath(openUri);
        if (!op) continue;
        const resolvedOpen = path.resolve(op);
        if (recursive ? resolvedOpen.startsWith(scanRoot + path.sep) : path.dirname(resolvedOpen) === scanRoot) {
          addPath(resolvedOpen);
        }
      }
    }
    const now = Date.now();
    const filesForStdlib = uris.map((u) => {
      const p = uriToFsPath(u);
      const rec = getDocRecord(u, now);
      return { uri: u, key: rec.key, fsPath: p, text: rec.text };
    });
    const cachedStdlibDir = getCachedStdlibDir(null, root, now);
    const extraStdlib = cachedStdlibDir
      ? resolveStdlibFiles(filesForStdlib, {
          targetFsPath: null,
          workspaceDir: root,
          stdlibDir: cachedStdlibDir,
          engine: dew,
        })
      : [];
    for (const sp of extraStdlib) addPath(sp);
    return { root, uris };
  }

  // Bounded LRU cache keyed by ordered (URI, monotonic open-doc gen | disk mtime+size) tuples.
  const projectCache = new Map();
  const baseProjectCache = new Map();
  const MAX_PROJECT_CACHE = 16;
  let nextDocGen = 1;
  let workspaceSymbolsCache = null;

  function evictProjectCacheForUri(uri) {
    const evicted = new Set();
    for (const [key, entry] of projectCache.entries()) {
      if (entry.uris.includes(uri)) {
        projectCache.delete(key);
        evicted.add(key);
      }
    }
    if (evicted.size > 0) {
      for (const [bkey, bentry] of baseProjectCache.entries()) {
        if (evicted.has(bentry.cacheKey)) baseProjectCache.delete(bkey);
      }
    }
  }

  function invalidateCacheForUri(uri) {
    negativeManifestCache.delete(uri);
    const fsPath = uriToFsPath(uri);
    if (fsPath) {
      const resolved = path.resolve(fsPath);
      stdlibClosureCache.delete(resolved);
      const base = path.basename(resolved);
      if (base === 'dew.json' || base === 'sources.txt' || base === 'manifest.json') {
        dirCache.clear();
        negativeManifestCache.clear();
        stdlibClosureCache.clear();
        baseProjectCache.clear();
        stdlibDirCache.clear();
        projectCache.clear();
      } else {
        const dir = path.dirname(resolved);
        const dirPrefix = dir + path.sep;
        for (const cachedDir of Array.from(dirCache.keys())) {
          if (cachedDir === dir || dir.startsWith(cachedDir + path.sep) || cachedDir.startsWith(dirPrefix)) {
            dirCache.delete(cachedDir);
          }
        }
        for (const [k, v] of negativeManifestCache.entries()) {
          if (v.dir === dir || dir.startsWith(v.dir + path.sep) || v.dir.startsWith(dirPrefix)) {
            negativeManifestCache.delete(k);
          }
        }
      }
    }
    fileCache.delete(uri);
    workspaceSymbolsCache = null;
    evictProjectCacheForUri(uri);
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
    const baseKeyParts = new Array(baseRecords.length);
    for (let i = 0; i < baseRecords.length; i += 1) {
      baseKeyParts[i] = baseRecords[i].key;
    }
    const baseLookupKey = `${baseKeyParts.join('|')}\0${wsDir || ''}`;
    const warmBase = baseProjectCache.get(baseLookupKey);
    if (warmBase && (now - warmBase.checkedAt) < FS_CACHE_TTL_MS) {
      const warmProj = cacheGetProject(warmBase.cacheKey);
      if (warmProj) {
        baseProjectCache.delete(baseLookupKey);
        baseProjectCache.set(baseLookupKey, warmBase);
        return { ...warmProj, targetIndex };
      }
      baseProjectCache.delete(baseLookupKey);
    }
    const targetFsPath = uriToFsPath(normTarget);
    const cachedStdlibDir = getCachedStdlibDir(targetFsPath, wsDir, now);
    const stdlibPaths = cachedStdlibDir
      ? resolveStdlibFiles(
          baseUris.map((u, i) => ({ uri: u, key: baseRecords[i].key, fsPath: uriToFsPath(u), text: baseRecords[i].text })),
          {
            targetFsPath,
            workspaceDir: wsDir,
            stdlibDir: cachedStdlibDir,
            warn: (message) => notify('window/logMessage', { type: 2, message: `Dew LSP: ${message}` }),
            engine: dew,
          },
        )
      : [];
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
    if (baseProjectCache.has(baseLookupKey)) baseProjectCache.delete(baseLookupKey);
    baseProjectCache.set(baseLookupKey, { cacheKey, checkedAt: now });
    if (baseProjectCache.size > MAX_PROJECT_CACHE) {
      const oldest = baseProjectCache.keys().next().value;
      baseProjectCache.delete(oldest);
    }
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
      const [codeStr, message] = getDiagnosticMeta(dew, raw[i + 6]);
      const diag = {
        range: makeRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
        severity: raw[i + 5],
        code: codeStr,
        source: 'dewdrop',
        message,
      };
      if (codeStr === 'W002' || codeStr === 'W003' || codeStr === 'W004' || codeStr === 'W005') {
        diag.tags = [1];
      }
      out.push(diag);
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
        kind: dew.metadata_decl_symbol_kind(kind),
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

  function lookupProofNotes(uri) {
    return cachedProofNotes.get(normalizeUri(uri)) || null;
  }

  function handleHover(params) {
    const uri = normalizeUri(params.textDocument.uri);
    const proj = assembleProject(uri);
    const key = `${proj.targetIndex}:${params.position.line}:${params.position.character}`;
    let result = proj.cache.hoverByKey.get(key);
    if (result === undefined) {
      const view = proj.getFullView();
      const res = dew.query_hover(view.source, view.fileStarts, view.fileEnds, {
        file_idx: proj.targetIndex,
        line: params.position.line,
        col: params.position.character,
      });
      if (!res.found) {
        result = null;
      } else {
        const name = sliceBytes(view.sourceBytes, res.name_start, res.name_end);
        const sig = sliceBytes(view.sourceBytes, res.sig_start, res.sig_end);
        const rawDoc = sliceBytes(view.sourceBytes, res.doc_start, res.doc_end);
        const value = formatHoverMarkdown(dew, res.kind, name, sig, rawDoc);
        result = {
          contents: { kind: 'markdown', value },
          range: makeRange(res.range_start_line, res.range_start_col, res.range_end_line, res.range_end_col),
        };
      }
      proj.cache.hoverByKey.set(key, result);
    }

    const docText = proj.records[proj.targetIndex]?.text || '';
    const infoview = computeProofInfoview(docText, params.position.line, lookupProofNotes(uri));
    if (infoview.found && infoview.isProofLine) {
      if (result) {
        return {
          ...result,
          contents: {
            kind: 'markdown',
            value: `${result.contents.value}\n\n---\n\n${infoview.markdown}`,
          },
        };
      }
      return {
        contents: { kind: 'markdown', value: infoview.markdown },
      };
    }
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

  function handleCompletion(params) {
    const proj = assembleProject(params.textDocument.uri);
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
        const entry = getBuiltinCompletion(dew, bid);
        if (!entry) continue;
        label = entry.label;
        lspKind = entry.kind;
        detail = entry.detail;
        sortTier = (bid >= 101 && bid <= 126) ? '0_' : '2_';
        docText = entry.doc || undefined;
      } else {
        label = sliceBytes(view.sourceBytes, raw[i + 1], raw[i + 2]);
        detail = sliceBytes(view.sourceBytes, raw[i + 3], raw[i + 4]) || undefined;
        lspKind = dew.metadata_decl_completion_kind(kind);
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
      const builtinSig = getBuiltinSignature(dew, name);
      label = builtinSig.label;
      docStr = builtinSig.doc;
    }
    if (!label) return null;
    const paramLabels = splitSignatureParams(dew, label);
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
          if (SKIP_DIRS.has(ent.name)) continue;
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
          kind: dew.metadata_decl_symbol_kind(raw[i + 1]),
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
    const lines = proj.records[proj.targetIndex].text.split(/\r?\n/);
    const diagnostics = params.context?.diagnostics || [];
    const actions = [];
    for (const diag of diagnostics) {
      const code = String(diag.code || '');
      if (!code || !diag.range) continue;
      const fix = getCodeActionForDiagnostic(dew, lines[diag.range.start.line] || '', lines.length, code, diag.range);
      if (!fix) continue;
      const action = {
        title: fix.title,
        kind: 'quickfix',
        diagnostics: [diag],
        edit: { changes: { [uri]: [{ range: fix.range, newText: fix.newText }] } },
      };
      if (fix.preferred) action.isPreferred = true;
      actions.push(action);
    }
    return actions;
  }

  function decodeCallHierarchyItem(uris, sourceBytes, raw, offset) {
    const fidx = raw[offset];
    if (fidx >= uris.length) return null;
    const name = sliceBytes(sourceBytes, raw[offset + 3], raw[offset + 4]) || '<unnamed>';
    return {
      name,
      kind: dew.metadata_decl_symbol_kind(raw[offset + 2]),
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
        const name = unquoteDewString(dew, sliceBytes(view.sourceBytes, raw[i + 1], raw[i + 2]));
        const isBench = count === 1;
        const isProof = count === 2;
        lenses.push({
          range: makeRange(sl, sc, el, ec),
          command: {
            title: isProof ? 'Run Proof' : (isBench ? 'Run Bench' : 'Run Test'),
            command: isProof ? 'dewdrop.proveProject' : (isBench ? 'dewdrop.runBench' : 'dewdrop.runTest'),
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
    // Also emit "Run Proof" CodeLens on top-level `lemma` and `theorem` declarations.
    const seenProofLines = new Set(
      lenses
        .filter((l) => l.command?.command === 'dewdrop.proveProject')
        .map((l) => l.range.start.line),
    );
    const targetLines = (proj.records[proj.targetIndex]?.text || '').split(/\r?\n/);
    const proofDeclLineRe = /^(?:(?:pub|local|recursive|spec)\s+)*(?:lemma|theorem)\s+([A-Za-z_][A-Za-z0-9_]*)\b/;
    const lexState = { inBlockComment: false, depth: 0 };
    for (let li = 0; li < targetLines.length; li += 1) {
      const { code } = lexDewLine(targetLines[li], lexState);
      if (seenProofLines.has(li)) continue;
      const pm = proofDeclLineRe.exec(code);
      if (!pm) continue;
      const nameCol = pm[0].length - pm[1].length;
      lenses.push({
        range: makeRange(li, nameCol, li, nameCol + pm[1].length),
        command: {
          title: 'Run Proof',
          command: 'dewdrop.proveProject',
          arguments: [targetUri, pm[1]],
        },
      });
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

  function isStdlibTarget(proj, view, position) {
    const targetUri = proj.uris[proj.targetIndex];
    if (proj.stdlibUriSet && proj.stdlibUriSet.has(targetUri)) return true;
    const defRes = dew.query_definition(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: position.line,
      col: position.character,
    });
    return Boolean(
      defRes.found && defRes.file_idx < proj.uris.length &&
      proj.stdlibUriSet && proj.stdlibUriSet.has(proj.uris[defRes.file_idx]),
    );
  }

  function handlePrepareRename(params) {
    const proj = assembleProject(params.textDocument.uri);
    const view = proj.getFullView();
    if (isStdlibTarget(proj, view, params.position)) return null;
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
    const view = proj.getFullView();
    if (isStdlibTarget(proj, view, params.position)) {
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
      const err = new Error(getRenameErrorMessage(dew, raw[0] ?? 1, params.newName ?? ''));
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
        stdlibDirCache.clear();
        stdlibClosureCache.clear();
        baseProjectCache.clear();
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
              legend: getSemanticTokenLegend(dew),
              full: true,
            },
            renameProvider: { prepareProvider: true },
          },
          serverInfo: { name: 'dewdrop-language-service', version: '0.6.0' },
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
        cachedProofNotes.delete(uri);
        workspaceSymbolsCache = null;
        evictProjectCacheForUri(uri);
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
        cachedProofNotes.delete(uri);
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
      case 'dewdrop/proofGoal': {
        const uri = params?.textDocument?.uri ? normalizeUri(params.textDocument.uri) : null;
        const line = params?.position?.line ?? 0;
        if (!uri) {
          return {
            found: false,
            declaration: null,
            hypotheses: [],
            goal: null,
            tactic: null,
            markdown: '',
          };
        }
        const text = getDocRecord(uri, Date.now()).text;
        const info = computeProofInfoview(text, line, lookupProofNotes(uri));
        const res = {
          found: info.found,
          declaration: info.declaration,
          hypotheses: info.hypotheses,
          goal: info.goal,
          tactic: info.tactic,
          markdown: info.markdown,
        };
        if (info.diagnostics) res.diagnostics = info.diagnostics;
        return res;
      }
      case 'dewdrop/compileCheck': {
        const uri = params?.textDocument?.uri ? normalizeUri(params.textDocument.uri) : null;
        const workspaceDir = typeof params?.workspaceDir === 'string' && params.workspaceDir
          ? path.resolve(params.workspaceDir)
          : (workspaceRootUri ? uriToFsPath(workspaceRootUri) : null);
        const target = params?.target || 'wasm32-wasi';
        const extraArgs = Array.isArray(params?.args) ? params.args : [];
        const virtualFiles = {};
        const fileArgs = [];
        const fileArgToUri = new Map();
        let projectRoot;
        const addVirtualProject = (rootDir, uris, records) => {
          projectRoot = rootDir;
          const usedNames = new Set();
          for (let i = 0; i < uris.length; i += 1) {
            const normUri = normalizeUri(uris[i]);
            const fp = uriToFsPath(normUri);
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
            const text = records ? records[i].text : getDocRecord(normUri, Date.now())?.text;
            if (typeof text === 'string') {
              virtualFiles[uniqueName] = text;
              fileArgs.push(uniqueName);
              fileArgToUri.set(uniqueName, normUri);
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
          const cachedStdlibDir = getCachedStdlibDir(null, workspaceDir, Date.now());
          const extraStdlib = cachedStdlibDir
            ? resolveStdlibFiles(
                [{ fsPath: null, text: params.source }],
                { workspaceDir, stdlibDir: cachedStdlibDir, engine: dew },
              )
            : [];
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
          args: [`--target=${target}`, ...extraArgs, ...fileArgs],
          files: virtualFiles,
          preopenDir: projectRoot || workspaceDir || undefined,
        }).then((res) => {
          cacheProofNotesFromStderr(
            cachedProofNotes,
            res.stderr,
            fileArgToUri,
            projectRoot || workspaceDir || null,
          );
          return {
            exitCode: res.exitCode,
            bytes: res.artifact.length,
            elapsedMs: Number(res.elapsedMs.toFixed(2)),
            stderr: res.stderr,
            diagnostics: res.diagnostics,
            files: fileArgs,
            projectRoot: projectRoot || workspaceDir || null,
          };
        });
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

  const MAX_CONTENT_LENGTH = 64 * 1024 * 1024;
  const MAX_HEADER_BYTES = 16 * 1024;
  let chunks = [];
  let bufferedBytes = 0;
  let pendingLength = -1;
  let framingFailed = false;
  process.stdin.on('data', (chunk) => {
    if (framingFailed || !chunk || chunk.length === 0) return;
    chunks.push(chunk);
    bufferedBytes += chunk.length;
    for (;;) {
      if (pendingLength < 0) {
        const buf = chunks.length === 1 ? chunks[0] : Buffer.concat(chunks, bufferedBytes);
        const headerEnd = buf.indexOf('\r\n\r\n');
        if (headerEnd < 0) {
          if (buf.length > MAX_HEADER_BYTES) {
            chunks = [];
            bufferedBytes = 0;
            framingFailed = true;
            send({ jsonrpc: '2.0', id: null, error: { code: -32600, message: 'LSP header exceeds maximum size' } });
            return;
          }
          chunks = [buf];
          break;
        }
        if (headerEnd > MAX_HEADER_BYTES) {
          chunks = [];
          bufferedBytes = 0;
          framingFailed = true;
          send({ jsonrpc: '2.0', id: null, error: { code: -32600, message: 'LSP header exceeds maximum allowed size' } });
          return;
        }
        const headerText = buf.subarray(0, headerEnd).toString('ascii');
        const rest = buf.subarray(headerEnd + 4);
        chunks = rest.length > 0 ? [rest] : [];
        bufferedBytes = rest.length;
        const match = /Content-Length:\s*(\d+)/i.exec(headerText);
        if (!match) {
          continue;
        }
        const contentLength = Number(match[1]);
        if (!Number.isSafeInteger(contentLength) || contentLength < 0 || contentLength > MAX_CONTENT_LENGTH) {
          chunks = [];
          bufferedBytes = 0;
          framingFailed = true;
          send({ jsonrpc: '2.0', id: null, error: { code: -32600, message: 'Content-Length exceeds maximum allowed size' } });
          return;
        }
        pendingLength = contentLength;
      }
      if (bufferedBytes < pendingLength) break;
      const combined = chunks.length === 1 ? chunks[0] : Buffer.concat(chunks, bufferedBytes);
      const contentLength = pendingLength;
      pendingLength = -1;
      const bodyText = combined.subarray(0, contentLength).toString('utf8');
      const tail = combined.subarray(contentLength);
      if (tail.length === 0) {
        chunks = [];
        bufferedBytes = 0;
      } else {
        const kept = combined.byteLength > 65536 && tail.length * 4 < combined.byteLength ? Buffer.from(tail) : tail;
        chunks = [kept];
        bufferedBytes = kept.length;
      }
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
