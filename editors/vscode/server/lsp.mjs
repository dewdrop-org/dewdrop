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

export function cacheProofNotesFromStderr(
  cacheMap,
  stderr,
  fileArgToUri = null,
  projectRoot = null,
  shouldCacheUri = null,
) {
  // Always clear cached notes for every fresh URI in the compileCheck batch first,
  // even when stderr is empty, so fixed proofs never keep stale notes.
  if (fileArgToUri instanceof Map) {
    for (const u of fileArgToUri.values()) {
      if (u && (!shouldCacheUri || shouldCacheUri(u))) cacheMap.delete(u);
    }
  }
  if (!stderr || typeof stderr !== 'string') return;
  const lines = stderr.split(/\r?\n/);
  for (const raw of lines) {
    if (!PROOF_NOTE_RE.test(raw)) continue;
    const lm = /((?:[A-Za-z]:)?[^\s:]+\.(?:dew|lean)):(\d+)(?::\d+)?\s*:?\s*(.*)/.exec(raw);
    if (!lm) continue;
    const uriKey = resolveStderrFileUri(lm[1], fileArgToUri, projectRoot);
    if (!uriKey) continue;
    if (shouldCacheUri && !shouldCacheUri(uriKey)) continue;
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

// ============================================================================
// Lean 4 Language & Infoview Support (`.lean` / `lean` / `lean4`)
// ============================================================================

const LEAN_DECL_RE = /^(?:(?:@\[[^\]]*\]\s*)*(?:private|protected|noncomputable|partial|unsafe|scoped|local)\s+)*(theorem|lemma|def|abbrev|structure|inductive|class|instance|namespace|example)\b/;
const LEAN_SYMBOL_KIND = {
  theorem: 12,   // Function
  lemma: 12,     // Function
  def: 12,       // Function
  abbrev: 12,    // Function
  structure: 23, // Struct
  inductive: 10, // Enum
  class: 11,     // Interface
  instance: 19,  // Object
  namespace: 3,  // Namespace
};
const LEAN_CLOSING_TACTICS = new Set([
  'omega', 'ring', 'bv_decide', 'exact', 'rfl', 'tauto', 'norm_num',
  'decide', 'assumption', 'trivial', 'contradiction', 'linarith', 'simp_all', 'sorry',
]);
const LEAN_TRANSFORM_OR_CLOSE_TACTICS = new Set(['simp', 'dsimp', 'rw', 'ring_nf']);

export function isLeanDocumentUri(uri, languageId = null) {
  if (languageId === 'lean' || languageId === 'lean4') return true;
  if (!uri || typeof uri !== 'string') return false;
  const clean = uri.split(/[?#]/, 1)[0];
  return clean.toLowerCase().endsWith('.lean');
}

// Strip Lean `--` line comments and nested `/- ... -/` block comments while keeping column alignment.
function lexLeanLine(rawLine, state) {
  let code = '';
  let i = 0;
  let inStr = false;
  let esc = false;
  const n = rawLine.length;
  while (i < n) {
    if (state.blockDepth > 0) {
      if (rawLine[i] === '/' && i + 1 < n && rawLine[i + 1] === '-') {
        state.blockDepth += 1;
        code += '  ';
        i += 2;
        continue;
      }
      if (rawLine[i] === '-' && i + 1 < n && rawLine[i + 1] === '/') {
        state.blockDepth -= 1;
        code += '  ';
        i += 2;
        continue;
      }
      code += ' ';
      i += 1;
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
    if (ch === '"') {
      inStr = true;
      code += ch;
      i += 1;
      continue;
    }
    if (ch === '-' && i + 1 < n && rawLine[i + 1] === '-') {
      break;
    }
    if (ch === '/' && i + 1 < n && rawLine[i + 1] === '-') {
      state.blockDepth += 1;
      code += '  ';
      i += 2;
      continue;
    }
    code += ch;
    i += 1;
  }
  return code;
}

function splitTopLevelBalanced(str, separators) {
  const parts = [];
  let depthParen = 0;
  let depthBrack = 0;
  let depthBrace = 0;
  let inStr = false;
  let esc = false;
  let start = 0;
  for (let i = 0; i < str.length; i += 1) {
    const ch = str[i];
    if (inStr) {
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === '"') inStr = false;
      continue;
    }
    if (ch === '"') { inStr = true; continue; }
    if (ch === '(') { depthParen += 1; continue; }
    if (ch === ')') { depthParen = Math.max(0, depthParen - 1); continue; }
    if (ch === '[') { depthBrack += 1; continue; }
    if (ch === ']') { depthBrack = Math.max(0, depthBrack - 1); continue; }
    if (ch === '{') { depthBrace += 1; continue; }
    if (ch === '}') { depthBrace = Math.max(0, depthBrace - 1); continue; }
    if (depthParen === 0 && depthBrack === 0 && depthBrace === 0) {
      for (const sep of separators) {
        if (str.startsWith(sep, i)) {
          parts.push({ text: str.slice(start, i), sep });
          i += sep.length - 1;
          start = i + 1;
          break;
        }
      }
    }
  }
  parts.push({ text: str.slice(start), sep: null });
  return parts;
}

function splitFirstTopLevel(str, separators) {
  const parts = splitTopLevelBalanced(str, separators);
  if (parts.length < 2) return null;
  const lhs = parts[0].text.trim();
  const sep = parts[0].sep;
  let rhs = parts[1].text;
  for (let i = 2; i < parts.length; i += 1) {
    rhs += parts[i - 1].sep + parts[i].text;
  }
  return { lhs, sep, rhs: rhs.trim() };
}

function findTopLevelIndex(str, needle) {
  let depthParen = 0;
  let depthBrack = 0;
  let depthBrace = 0;
  let inStr = false;
  let esc = false;
  for (let i = 0; i < str.length; i += 1) {
    const ch = str[i];
    if (inStr) {
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === '"') inStr = false;
      continue;
    }
    if (ch === '"') { inStr = true; continue; }
    if (ch === '(') { depthParen += 1; continue; }
    if (ch === ')') { depthParen = Math.max(0, depthParen - 1); continue; }
    if (ch === '[') { depthBrack += 1; continue; }
    if (ch === ']') { depthBrack = Math.max(0, depthBrack - 1); continue; }
    if (ch === '{') { depthBrace += 1; continue; }
    if (ch === '}') { depthBrace = Math.max(0, depthBrace - 1); continue; }
    if (depthParen === 0 && depthBrack === 0 && depthBrace === 0 && str.startsWith(needle, i)) {
      if (needle === ':' && (str[i + 1] === '=' || (i > 0 && str[i - 1] === ':'))) continue;
      return i;
    }
  }
  return -1;
}

function stripOuterParens(s) {
  let cur = s.trim();
  while (cur.startsWith('(') && cur.endsWith(')')) {
    let depth = 0;
    let balanced = true;
    for (let i = 0; i < cur.length; i += 1) {
      if (cur[i] === '(') depth += 1;
      else if (cur[i] === ')') {
        depth -= 1;
        if (depth === 0 && i < cur.length - 1) {
          balanced = false;
          break;
        }
      }
    }
    if (!balanced) break;
    cur = cur.slice(1, -1).trim();
  }
  return cur;
}

function parseLeanBinders(binderText) {
  const hyps = [];
  let i = 0;
  const s = binderText.trim();
  while (i < s.length) {
    while (i < s.length && /\s/.test(s[i])) i += 1;
    if (i >= s.length) break;
    const open = s[i];
    let close = null;
    if (open === '(') close = ')';
    else if (open === '{') close = '}';
    else if (open === '[') close = ']';
    else if (open === '⦃') close = '⦄';
    if (!close) {
      // Bare identifier binder; skip to next whitespace
      while (i < s.length && !/\s/.test(s[i])) i += 1;
      continue;
    }
    let depth = 1;
    let j = i + 1;
    while (j < s.length && depth > 0) {
      if (s[j] === open) depth += 1;
      else if (s[j] === close) depth -= 1;
      j += 1;
    }
    const inner = s.slice(i + 1, j - 1).trim();
    i = j;
    if (!inner) continue;
    const colonIdx = findTopLevelIndex(inner, ':');
    if (colonIdx < 0) {
      if (open === '[') hyps.push(`inst : ${inner}`);
      else hyps.push(inner);
      continue;
    }
    const lhs = inner.slice(0, colonIdx).trim();
    const ty = inner.slice(colonIdx + 1).trim();
    const names = lhs.split(/\s+/).filter(Boolean);
    if (names.length === 0) {
      hyps.push(`_ : ${ty}`);
    } else {
      for (const nm of names) {
        hyps.push(`${nm} : ${ty}`);
      }
    }
  }
  return hyps;
}

function extractLeanDocComment(lines, declLine) {
  let j = declLine - 1;
  while (j >= 0 && lines[j].trim() === '') j -= 1;
  if (j < 0) return '';
  if (lines[j].trim().endsWith('-/')) {
    const collected = [];
    let depth = 0;
    for (let k = j; k >= 0; k -= 1) {
      const ln = lines[k];
      collected.unshift(ln);
      for (let p = ln.length - 2; p >= 0; p -= 1) {
        if (ln[p] === '-' && ln[p + 1] === '/') {
          depth += 1;
          p -= 1;
        } else if (ln[p] === '/' && ln[p + 1] === '-') {
          depth -= 1;
          if (depth === 0) {
            if (p + 2 < ln.length && ln[p + 2] === '-' && ln.slice(0, p).trim() === '') {
              return collected
                .join('\n')
                .replace(/^\s*\/--\s*/, '')
                .replace(/\s*-\/\s*$/, '')
                .trim();
            }
            return '';
          }
          p -= 1;
        }
      }
    }
  }
  return '';
}

export function extractLeanSymbols(text) {
  const lines = String(text || '').split(/\r?\n/);
  const state = { blockDepth: 0 };
  const stripped = lines.map((line) => lexLeanLine(line, state));
  const flat = [];
  const roots = [];
  const nsStack = []; // { name, sym, startLine, kind: 'namespace'|'section' }

  for (let i = 0; i < lines.length; i += 1) {
    const code = stripped[i];
    const trimmed = code.trim();
    if (!trimmed) continue;
    const indent = code.length - code.trimStart().length;

    const secM = /^section(?:\s+([A-Za-z_][A-Za-z0-9_.]*))?\b/.exec(trimmed);
    if (secM && indent === 0) {
      nsStack.push({ name: secM[1] || '', sym: null, startLine: i, kind: 'section' });
      continue;
    }
    const endM = /^end(?:\s+([A-Za-z_][A-Za-z0-9_.]*))?\s*$/.exec(trimmed);
    if (endM && indent === 0 && nsStack.length > 0) {
      const popped = nsStack.pop();
      if (popped.sym) {
        popped.sym.range = makeRange(popped.startLine, 0, i, lines[i].length);
      }
      continue;
    }

    const dm = LEAN_DECL_RE.exec(trimmed);
    if (!dm) continue;
    const declKind = dm[1];
    if (declKind === 'example') continue;

    // Extract symbol name (instances may be anonymous like `instance : Add Foo where`).
    const afterKw = trimmed.slice(dm[0].length);
    const nameMatch = /^\s+([A-Za-z_][A-Za-z0-9_.']*)/.exec(afterKw);
    let name = nameMatch ? nameMatch[1] : null;
    if (!name && declKind === 'instance') {
      const instSig = afterKw.replace(/\s+(?:where|:=)[\s\S]*$/, '').replace(/^[\s:]+/, '').trim();
      name = instSig || '<instance>';
    }
    if (!name) continue;

    const kwPos = code.indexOf(declKind);
    let nameCol = kwPos >= 0 ? code.indexOf(name, kwPos + declKind.length) : code.indexOf(name);
    if (nameCol < 0) nameCol = indent;

    // Build clean single-line signature up to `:=` or `where`.
    let sigParts = [trimmed];
    let headerEnd = i;
    if (declKind !== 'namespace') {
      let joined = trimmed;
      while (headerEnd + 1 < lines.length && !/\bwhere\b|:=/.test(joined)) {
        const nextLine = stripped[headerEnd + 1];
        const nextTrim = nextLine.trim();
        if (!nextTrim) break;
        const nextIndent = nextLine.length - nextLine.trimStart().length;
        if (nextIndent === 0 && (LEAN_DECL_RE.test(nextTrim) || /^(?:end|section|open|import|variable|universe|#)\b/.test(nextTrim))) {
          break;
        }
        headerEnd += 1;
        sigParts.push(nextTrim);
        joined = sigParts.join(' ');
      }
    }
    let signature = sigParts.join(' ').replace(/\s+/g, ' ').trim();
    const defSep = findTopLevelIndex(signature, ':=');
    if (defSep >= 0) signature = signature.slice(0, defSep).trim();
    signature = signature.replace(/\s+where\s*$/, '').trim();

    // Find end line (until next decl at <= indent).
    let endLine = headerEnd;
    for (let j = headerEnd + 1; j < lines.length; j += 1) {
      const nj = stripped[j];
      const nt = nj.trim();
      if (!nt) continue;
      const nInd = nj.length - nj.trimStart().length;
      if (nInd <= indent && (LEAN_DECL_RE.test(nt) || /^(?:end|section|open|import|variable|universe|#|@\[)/.test(nt))) {
        break;
      }
      endLine = j;
    }

    const activeNs = nsStack.filter((x) => x.kind === 'namespace' && x.name).map((x) => x.name);
    const fullName = activeNs.length > 0 && declKind !== 'namespace'
      ? `${activeNs.join('.')}.${name}`
      : name;
    const docComment = extractLeanDocComment(lines, i);
    const range = makeRange(i, indent, endLine, lines[endLine].length);
    const selectionRange = makeRange(i, nameCol, i, nameCol + name.length);

    const docSym = {
      name,
      detail: declKind,
      kind: LEAN_SYMBOL_KIND[declKind] || 12,
      range,
      selectionRange,
      children: [],
    };
    const meta = {
      kind: declKind,
      name,
      fullName,
      namespace: activeNs.join('.'),
      signature,
      docComment,
      range,
      selectionRange,
      line: i,
    };
    flat.push(meta);

    const parentNs = [...nsStack].reverse().find((x) => x.kind === 'namespace' && x.sym);
    if (parentNs && declKind !== 'namespace') {
      parentNs.sym.children.push(docSym);
    } else {
      roots.push(docSym);
    }

    if (declKind === 'namespace') {
      nsStack.push({ name, sym: docSym, startLine: i, kind: 'namespace' });
    }
  }

  return { flat, roots };
}

function leanIdentAtPosition(lineText, character) {
  if (!lineText || character < 0) return null;
  const isIdentChar = (c) => /[A-Za-z0-9_.'\u0370-\u03FF\u2070-\u209F]/.test(c);
  let pos = Math.min(character, Math.max(0, lineText.length - 1));
  if (pos < lineText.length && !isIdentChar(lineText[pos]) && pos > 0 && isIdentChar(lineText[pos - 1])) {
    pos -= 1;
  }
  if (pos >= lineText.length || !isIdentChar(lineText[pos])) return null;
  let start = pos;
  while (start > 0 && isIdentChar(lineText[start - 1])) start -= 1;
  let end = pos + 1;
  while (end < lineText.length && isIdentChar(lineText[end])) end += 1;
  const word = lineText.slice(start, end).replace(/^\.+|\.+$/g, '');
  if (!word) return null;
  return { word, start, end };
}

function substituteLeanVar(expr, varName, replacement) {
  if (!varName) return expr;
  const re = new RegExp(`(?<![A-Za-z0-9_'])${varName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![A-Za-z0-9_'])`, 'g');
  return expr.replace(re, replacement);
}

function peelOneLeanBinder(target, requestedName, autoCounter) {
  const t = stripOuterParens(target);
  // 1. Universal quantifier `∀ ... , body` or `forall ... , body`
  const forallM = /^(?:∀|forall)\s+([^,]+),\s*([\s\S]+)$/.exec(t);
  if (forallM) {
    const binderSpec = forallM[1].trim();
    const body = forallM[2].trim();
    // Handle parenthesized/braced binders like `(x y : Nat)` or nested `(h : (a : Nat) → P)`
    const firstCh = binderSpec[0];
    const closeCh = firstCh === '(' ? ')' : firstCh === '{' ? '}' : firstCh === '⦃' ? '⦄' : null;
    if (closeCh) {
      let depth = 1;
      let endIdx = 1;
      while (endIdx < binderSpec.length && depth > 0) {
        if (binderSpec[endIdx] === firstCh) depth += 1;
        else if (binderSpec[endIdx] === closeCh) depth -= 1;
        endIdx += 1;
      }
      if (depth === 0) {
        const inner = binderSpec.slice(1, endIdx - 1).trim();
        const restBinders = binderSpec.slice(endIdx).trim();
        const colonIdx = findTopLevelIndex(inner, ':');
        const lhs = colonIdx >= 0 ? inner.slice(0, colonIdx).trim() : inner;
        const ty = colonIdx >= 0 ? inner.slice(colonIdx + 1).trim() : '_';
        const names = lhs.split(/\s+/).filter(Boolean);
        const origName = names[0] || `x${autoCounter.n++}`;
        const boundName = requestedName || origName;
        let newBody = origName !== boundName ? substituteLeanVar(body, origName, boundName) : body;
        if (names.length > 1) {
          const remGroup = `${firstCh}${names.slice(1).join(' ')} : ${ty}${closeCh}`;
          const remAll = restBinders ? `${remGroup} ${restBinders}` : remGroup;
          newBody = `∀ ${remAll}, ${newBody}`;
        } else if (restBinders) {
          newBody = `∀ ${restBinders}, ${newBody}`;
        }
        return { hyp: `${boundName} : ${ty}`, target: newBody, peeled: true };
      }
    }
    const colonIdx = findTopLevelIndex(binderSpec, ':');
    const lhs = colonIdx >= 0 ? binderSpec.slice(0, colonIdx).trim() : binderSpec;
    const ty = colonIdx >= 0 ? binderSpec.slice(colonIdx + 1).trim() : '_';
    const names = lhs.split(/\s+/).filter(Boolean);
    const origName = names[0] || `x${autoCounter.n++}`;
    const boundName = requestedName || origName;
    let newBody = origName !== boundName ? substituteLeanVar(body, origName, boundName) : body;
    if (names.length > 1) {
      newBody = `∀ ${names.slice(1).join(' ')} : ${ty}, ${newBody}`;
    }
    return { hyp: `${boundName} : ${ty}`, target: newBody, peeled: true };
  }
  // 2. Top-level implication `A → B` or `A -> B`
  const imp = splitFirstTopLevel(t, ['→', '->']);
  if (imp) {
    const hypName = requestedName || `h${autoCounter.n++}`;
    return { hyp: `${hypName} : ${imp.lhs}`, target: imp.rhs, peeled: true };
  }
  return { hyp: null, target: t, peeled: false };
}

function applyLeanTacticToGoal(goal, rawTactic, hasFollowingInScope, autoCounter) {
  const tac = rawTactic.trim();
  if (!tac) return [goal];

  // Handle `<;>` combinator: run LHS, then apply RHS to every resulting subgoal.
  const seqAll = splitFirstTopLevel(tac, ['<;>']);
  if (seqAll) {
    const afterLhs = applyLeanTacticToGoal(goal, seqAll.lhs, true, autoCounter);
    const out = [];
    for (const sub of afterLhs) {
      out.push(...applyLeanTacticToGoal(sub, seqAll.rhs, hasFollowingInScope, autoCounter));
    }
    return out;
  }

  // Handle `;` inline sequencing.
  const seqSemi = splitTopLevelBalanced(tac, [';']);
  if (seqSemi.length > 1) {
    let cur = [goal];
    for (let idx = 0; idx < seqSemi.length; idx += 1) {
      const step = seqSemi[idx].text.trim();
      if (!step) continue;
      const isLast = idx === seqSemi.length - 1;
      if (cur.length === 0) break;
      const head = cur[0];
      const rest = cur.slice(1);
      const next = applyLeanTacticToGoal(head, step, isLast ? hasFollowingInScope : true, autoCounter);
      cur = [...next, ...rest];
    }
    return cur;
  }

  const headM = /^([A-Za-z_][A-Za-z0-9_']*)\b([\s\S]*)$/.exec(tac);
  if (!headM) return [goal];
  const kw = headM[1];
  const rest = headM[2].trim();

  // Closing tactics close the focused goal unconditionally.
  if (LEAN_CLOSING_TACTICS.has(kw)) {
    return [];
  }

  // `simp` / `dsimp` / `rw` / `ring_nf`: close the focused goal when no subsequent tactic follows in scope.
  if (LEAN_TRANSFORM_OR_CLOSE_TACTICS.has(kw)) {
    return hasFollowingInScope ? [goal] : [];
  }

  if (kw === 'intro') {
    const names = rest ? rest.split(/\s+/).filter(Boolean) : [null];
    let cur = { tag: goal.tag, hypotheses: [...goal.hypotheses], target: goal.target };
    for (const nm of names) {
      const res = peelOneLeanBinder(cur.target, nm === '_' ? null : nm, autoCounter);
      if (res.peeled) {
        cur.hypotheses.push(res.hyp);
        cur.target = res.target;
      } else if (nm) {
        cur.hypotheses.push(`${nm} : _`);
      }
    }
    return [cur];
  }

  if (kw === 'intros') {
    const names = rest ? rest.split(/\s+/).filter(Boolean) : [];
    let cur = { tag: goal.tag, hypotheses: [...goal.hypotheses], target: goal.target };
    if (names.length > 0) {
      for (const nm of names) {
        const res = peelOneLeanBinder(cur.target, nm === '_' ? null : nm, autoCounter);
        if (res.peeled) {
          cur.hypotheses.push(res.hyp);
          cur.target = res.target;
        }
      }
    } else {
      for (let guard = 0; guard < 32; guard += 1) {
        const res = peelOneLeanBinder(cur.target, null, autoCounter);
        if (!res.peeled) break;
        cur.hypotheses.push(res.hyp);
        cur.target = res.target;
      }
    }
    return [cur];
  }

  if (kw === 'have' || kw === 'suffices') {
    const defIdx = findTopLevelIndex(rest, ':=');
    const sigPart = (defIdx >= 0 ? rest.slice(0, defIdx) : rest).trim();
    const colonIdx = findTopLevelIndex(sigPart, ':');
    let hypText = null;
    if (colonIdx >= 0) {
      const hName = sigPart.slice(0, colonIdx).trim() || 'this';
      const hProp = sigPart.slice(colonIdx + 1).trim();
      hypText = `${hName} : ${hProp}`;
    } else if (sigPart) {
      const rhs = defIdx >= 0 ? rest.slice(defIdx + 2).trim() : '_';
      hypText = `${sigPart} : ${rhs}`;
    }
    const nextHyps = hypText ? [...goal.hypotheses, hypText] : [...goal.hypotheses];
    return [{ tag: goal.tag, hypotheses: nextHyps, target: goal.target }];
  }

  if (kw === 'let') {
    const defIdx = findTopLevelIndex(rest, ':=');
    const sigPart = (defIdx >= 0 ? rest.slice(0, defIdx) : rest).trim();
    const rhs = defIdx >= 0 ? rest.slice(defIdx + 2).trim() : '';
    const hypText = rhs ? `${sigPart} := ${rhs}` : sigPart;
    return [{ tag: goal.tag, hypotheses: hypText ? [...goal.hypotheses, hypText] : [...goal.hypotheses], target: goal.target }];
  }

  if (kw === 'constructor') {
    const t = stripOuterParens(goal.target);
    const conj = splitFirstTopLevel(t, ['∧', '/\\']);
    if (conj) {
      return [
        { tag: 'left', hypotheses: [...goal.hypotheses], target: conj.lhs },
        { tag: 'right', hypotheses: [...goal.hypotheses], target: conj.rhs },
      ];
    }
    const iff = splitFirstTopLevel(t, ['↔', '<->']);
    if (iff) {
      return [
        { tag: 'mp', hypotheses: [...goal.hypotheses], target: `${iff.lhs} → ${iff.rhs}` },
        { tag: 'mpr', hypotheses: [...goal.hypotheses], target: `${iff.rhs} → ${iff.lhs}` },
      ];
    }
    return [
      { tag: 'left', hypotheses: [...goal.hypotheses], target: t },
      { tag: 'right', hypotheses: [...goal.hypotheses], target: t },
    ];
  }

  if (kw === 'left' || kw === 'right') {
    const t = stripOuterParens(goal.target);
    const disj = splitFirstTopLevel(t, ['∨', '\\/']);
    if (disj) {
      return [{ tag: goal.tag, hypotheses: [...goal.hypotheses], target: kw === 'left' ? disj.lhs : disj.rhs }];
    }
    return [goal];
  }

  if (kw === 'by_cases') {
    const colonIdx = findTopLevelIndex(rest, ':');
    let hName = 'h';
    let prop = rest;
    if (colonIdx >= 0) {
      hName = rest.slice(0, colonIdx).trim() || 'h';
      prop = rest.slice(colonIdx + 1).trim();
    }
    const negProp = /\s/.test(prop) ? `¬(${prop})` : `¬${prop}`;
    return [
      { tag: 'pos', hypotheses: [...goal.hypotheses, `${hName} : ${prop}`], target: goal.target },
      { tag: 'neg', hypotheses: [...goal.hypotheses, `${hName} : ${negProp}`], target: goal.target },
    ];
  }

  if (kw === 'by_contra') {
    const hName = rest.split(/\s+/)[0] || 'h';
    const t = stripOuterParens(goal.target);
    const negTarget = /\s/.test(t) ? `¬(${t})` : `¬${t}`;
    return [{ tag: goal.tag, hypotheses: [...goal.hypotheses, `${hName} : ${negTarget}`], target: 'False' }];
  }

  if (kw === 'induction') {
    const varM = /^(?:[A-Za-z_][A-Za-z0-9_']*\s*:\s*)?([A-Za-z_][A-Za-z0-9_']*)/.exec(rest);
    const varName = varM ? varM[1] : 'n';
    const hypEntry = goal.hypotheses.find((h) => h.startsWith(`${varName} :`));
    const varTy = hypEntry ? hypEntry.slice(varName.length + 2).trim() : 'Nat';
    if (/^List\b/.test(varTy)) {
      return [
        { tag: 'nil', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, '[]') },
        { tag: 'cons', hypotheses: [...goal.hypotheses, `ih : ${goal.target}`], target: substituteLeanVar(goal.target, varName, `(x :: ${varName})`) },
      ];
    }
    if (/^Bool\b/.test(varTy)) {
      return [
        { tag: 'false', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, 'false') },
        { tag: 'true', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, 'true') },
      ];
    }
    if (/^Option\b/.test(varTy)) {
      return [
        { tag: 'none', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, 'none') },
        { tag: 'some', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, `(some x)`) },
      ];
    }
    return [
      { tag: 'zero', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, '0') },
      { tag: 'succ', hypotheses: [...goal.hypotheses, `ih : ${goal.target}`], target: substituteLeanVar(goal.target, varName, `(${varName} + 1)`) },
    ];
  }

  if (kw === 'cases' || kw === 'rcases') {
    const varM = /^(?:[A-Za-z_][A-Za-z0-9_']*\s*:\s*)?([A-Za-z_][A-Za-z0-9_']*)/.exec(rest);
    const varName = varM ? varM[1] : '';
    const hypEntry = varName ? goal.hypotheses.find((h) => h.startsWith(`${varName} :`)) : null;
    const varTy = hypEntry ? hypEntry.slice(varName.length + 2).trim() : '';
    const disj = splitFirstTopLevel(stripOuterParens(varTy), ['∨', '\\/']);
    if (disj) {
      const baseHyps = goal.hypotheses.filter((h) => h !== hypEntry);
      return [
        { tag: 'inl', hypotheses: [...baseHyps, `${varName} : ${disj.lhs}`], target: goal.target },
        { tag: 'inr', hypotheses: [...baseHyps, `${varName} : ${disj.rhs}`], target: goal.target },
      ];
    }
    const conj = splitFirstTopLevel(stripOuterParens(varTy), ['∧', '/\\']);
    if (conj) {
      const baseHyps = goal.hypotheses.filter((h) => h !== hypEntry);
      return [{
        tag: goal.tag,
        hypotheses: [...baseHyps, `${varName}_left : ${conj.lhs}`, `${varName}_right : ${conj.rhs}`],
        target: goal.target,
      }];
    }
    if (/^Bool\b/.test(varTy)) {
      return [
        { tag: 'false', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, 'false') },
        { tag: 'true', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, 'true') },
      ];
    }
    if (/^Nat\b/.test(varTy)) {
      return [
        { tag: 'zero', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, '0') },
        { tag: 'succ', hypotheses: [...goal.hypotheses], target: substituteLeanVar(goal.target, varName, `(${varName} + 1)`) },
      ];
    }
    return [
      { tag: 'case1', hypotheses: [...goal.hypotheses], target: goal.target },
      { tag: 'case2', hypotheses: [...goal.hypotheses], target: goal.target },
    ];
  }

  if (kw === 'show' && rest) {
    return [{ tag: goal.tag, hypotheses: [...goal.hypotheses], target: rest }];
  }

  return [goal];
}

function formatLeanInfoviewMarkdown(theoremName, goals, diagLines = []) {
  const header = theoremName ? `**Lean Proof State** (\`${theoremName}\`)` : '**Lean Proof State**';
  const body = [];
  if (goals.length === 0) {
    body.push('No goals');
  } else {
    for (let i = 0; i < goals.length; i += 1) {
      const g = goals[i];
      if (i > 0) body.push('');
      if (g.tag) body.push(`case ${g.tag}`);
      for (const h of g.hypotheses) body.push(h);
      body.push(`⊢ ${g.target}`);
    }
  }
  if (diagLines.length > 0) {
    body.push('-- verifier');
    for (const d of diagLines) body.push(d);
  }
  return `${header}\n\`\`\`lean\n${body.join('\n')}\n\`\`\``;
}

export function computeLeanProofGoal(text, targetLine, character = 0, cachedProofNotes = null, uri = null) {
  const empty = {
    uri,
    line: targetLine,
    character,
    language: 'lean',
    theorem: null,
    goals: [],
    goalCount: 0,
    status: 'no_goals',
    found: false,
    declaration: null,
    hypotheses: [],
    goal: null,
    markdown: '',
  };
  if (typeof text !== 'string' || !Number.isInteger(targetLine) || targetLine < 0) {
    return empty;
  }
  const lines = text.split(/\r?\n/);
  if (targetLine >= lines.length) return empty;

  const lexState = { blockDepth: 0 };
  const stripped = lines.map((l) => lexLeanLine(l, lexState));

  // Locate enclosing `theorem` / `lemma` / `example` declaration at or above targetLine.
  const thmRe = /^(?:(?:@\[[^\]]*\]\s*)*(?:private|protected|noncomputable|local|scoped)\s+)*(theorem|lemma|example)\b/;
  let declStart = -1;
  let declKind = null;
  let declIndent = 0;
  for (let i = targetLine; i >= 0; i -= 1) {
    const code = stripped[i];
    const trimmed = code.trim();
    if (!trimmed) continue;
    const indent = code.length - code.trimStart().length;
    const tm = thmRe.exec(trimmed);
    if (tm) {
      declStart = i;
      declKind = tm[1];
      declIndent = indent;
      break;
    }
    if (indent === 0 && (LEAN_DECL_RE.test(trimmed) || /^(?:end|section|open|import|variable|universe|#)\b/.test(trimmed))) {
      return empty;
    }
  }
  if (declStart < 0) return empty;

  // Determine end of this theorem declaration block.
  let declEnd = lines.length - 1;
  for (let i = declStart + 1; i < lines.length; i += 1) {
    const code = stripped[i];
    const trimmed = code.trim();
    if (!trimmed) continue;
    const indent = code.length - code.trimStart().length;
    if (indent <= declIndent && (LEAN_DECL_RE.test(trimmed) || /^(?:end|section|open|import|variable|universe|#|@\[)/.test(trimmed))) {
      declEnd = i - 1;
      break;
    }
  }
  if (targetLine > declEnd) return empty;

  // Collect header lines up to `:=` (supporting `by` on the same line or the next non-empty line).
  let byLine = -1;
  let headerLines = [];
  let inlineAfterBy = '';
  let inlineByCol = -1;
  for (let i = declStart; i <= declEnd; i += 1) {
    const code = stripped[i];
    const defPos = findTopLevelIndex(code, ':=');
    if (defPos >= 0) {
      headerLines.push(code.slice(0, defPos).trim());
      const afterDef = code.slice(defPos + 2);
      const byM = /^\s*by\b([\s\S]*)$/.exec(afterDef);
      if (byM) {
        byLine = i;
        inlineAfterBy = byM[1].trim();
        inlineByCol = defPos + 2 + afterDef.indexOf('by') + 2;
      } else if (afterDef.trim() === '') {
        for (let k = i + 1; k <= declEnd; k += 1) {
          const nextCode = stripped[k];
          if (!nextCode.trim()) continue;
          const nextByM = /^(\s*)by\b([\s\S]*)$/.exec(nextCode);
          if (nextByM) {
            byLine = k;
            inlineAfterBy = nextByM[2].trim();
            inlineByCol = nextByM[1].length + 2;
          }
          break;
        }
      }
      break;
    }
    headerLines.push(code.trim());
  }

  const headerJoined = headerLines.join(' ').replace(/\s+/g, ' ').trim();
  const hm = thmRe.exec(headerJoined);
  if (!hm) return empty;
  let afterKw = headerJoined.slice(hm[0].length).trim();
  let theoremName = 'example';
  if (declKind !== 'example') {
    const nm = /^([A-Za-z_][A-Za-z0-9_.']*)(?![A-Za-z0-9_.'])([\s\S]*)$/.exec(afterKw);
    if (!nm) return empty;
    theoremName = nm[1];
    afterKw = nm[2].trim();
  }

  const topColon = findTopLevelIndex(afterKw, ':');
  const binderStr = topColon >= 0 ? afterKw.slice(0, topColon).trim() : '';
  const initialTarget = (topColon >= 0 ? afterKw.slice(topColon + 1) : afterKw).trim();
  const initialHyps = parseLeanBinders(binderStr);

  let goals = [{ tag: null, hypotheses: initialHyps, target: initialTarget }];
  const bulletFrames = []; // { indent, outerGoals }
  const autoCounter = { n: 1 };

  const popCompletedBullets = () => {
    while (goals.length === 0 && bulletFrames.length > 0) {
      const frame = bulletFrames.pop();
      goals = frame.outerGoals;
    }
  };

  // Helper: check if another non-bullet tactic line exists in the same bullet/block scope after `lineIdx`.
  const hasFollowingTacticInScope = (lineIdx, scopeIndent) => {
    for (let j = lineIdx + 1; j <= declEnd; j += 1) {
      const c = stripped[j];
      const t = c.trim();
      if (!t) continue;
      const ind = c.length - c.trimStart().length;
      if (ind < scopeIndent) return false;
      if (ind === scopeIndent && (/^(?:·|\.\s+|\||case\b)/.test(t))) return false;
      return true;
    }
    return false;
  };

  if (byLine >= 0) {
    // Handle inline tactic on the `:= by <tactic>` line if present.
    if (inlineAfterBy && (targetLine > byLine || (targetLine === byLine && character >= inlineByCol))) {
      if (goals.length > 0) {
        const hasMore = hasFollowingTacticInScope(byLine, declIndent + 1);
        const res = applyLeanTacticToGoal(goals[0], inlineAfterBy, hasMore, autoCounter);
        goals = [...res, ...goals.slice(1)];
        popCompletedBullets();
      }
    }

    // Track multi-line `have h : P := by` subproofs so their inner tactics don't clobber outer goals.
    let subproofIndent = -1;

    for (let i = byLine + 1; i <= Math.min(targetLine, declEnd); i += 1) {
      const code = stripped[i];
      const trimmed = code.trim();
      if (!trimmed) continue;
      const indent = code.length - code.trimStart().length;

      // If inside a multi-line `have ... := by` subproof, skip lines indented deeper than the `have`.
      if (subproofIndent >= 0) {
        if (indent > subproofIndent) continue;
        subproofIndent = -1;
      }

      // Close bullet frames when dedenting to or past the bullet column.
      while (bulletFrames.length > 0 && indent <= bulletFrames[bulletFrames.length - 1].indent) {
        const frame = bulletFrames.pop();
        goals = [...goals, ...frame.outerGoals];
      }

      // Strip surrounding single-line `{ ... }` braces if present.
      let lineWork = trimmed;
      if (lineWork.startsWith('{') && lineWork.endsWith('}')) {
        lineWork = lineWork.slice(1, -1).trim();
        if (!lineWork) continue;
      } else if (lineWork === '{' || lineWork === '}') {
        continue;
      }

      // Handle `·` (U+00B7) or `. ` bullet focusing.
      const bulletM = /^(?:·|\.(?=\s|$))\s*([\s\S]*)$/.exec(lineWork);
      if (bulletM) {
        if (goals.length > 0) {
          const focused = goals[0];
          const outerGoals = goals.slice(1);
          bulletFrames.push({ indent, outerGoals });
          goals = [focused];
        }
        const afterBullet = bulletM[1].trim();
        if (afterBullet && goals.length > 0) {
          if (/^(?:have|suffices)\b[\s\S]*:=\s*by\s*$/.test(afterBullet)) {
            subproofIndent = indent;
          }
          const hasMore = hasFollowingTacticInScope(i, indent);
          const res = applyLeanTacticToGoal(goals[0], afterBullet, hasMore, autoCounter);
          goals = [...res, ...goals.slice(1)];
          popCompletedBullets();
        }
        continue;
      }

      // Handle `| <tag> ... => ...` or `case <tag> ... => ...` branch focusing.
      const branchM = /^(?:\|\s*|case\s+)([A-Za-z_][A-Za-z0-9_']*)\b([^=]*)=>\s*([\s\S]*)$/.exec(lineWork);
      if (branchM) {
        const tag = branchM[1];
        const extraBinders = branchM[2].trim().split(/\s+/).filter((b) => b && b !== '_');
        const rhsTac = branchM[3].trim();
        if (goals.length > 0) {
          let idx = goals.findIndex((g) => g.tag === tag);
          if (idx < 0) idx = 0;
          const focused = { ...goals[idx], hypotheses: [...goals[idx].hypotheses] };
          for (const b of extraBinders) {
            if (!focused.hypotheses.some((h) => h.startsWith(`${b} :`))) {
              focused.hypotheses.push(`${b} : _`);
            }
          }
          const outerGoals = [...goals.slice(0, idx), ...goals.slice(idx + 1)];
          bulletFrames.push({ indent, outerGoals });
          goals = [focused];
        }
        if (rhsTac && goals.length > 0) {
          const hasMore = hasFollowingTacticInScope(i, indent);
          const res = applyLeanTacticToGoal(goals[0], rhsTac, hasMore, autoCounter);
          goals = [...res, ...goals.slice(1)];
          popCompletedBullets();
        }
        continue;
      }

      // Detect multi-line `have h : P := by` header.
      if (/^(?:have|suffices)\b[\s\S]*:=\s*by\s*$/.test(lineWork)) {
        subproofIndent = indent;
      }

      if (goals.length > 0) {
        const hasMore = hasFollowingTacticInScope(i, indent);
        const res = applyLeanTacticToGoal(goals[0], lineWork, hasMore, autoCounter);
        goals = [...res, ...goals.slice(1)];
        popCompletedBullets();
      }
    }
  }

  const diagLines = [];
  if (cachedProofNotes instanceof Map) {
    const lineNotes = cachedProofNotes.get(targetLine);
    if (Array.isArray(lineNotes)) {
      for (const note of lineNotes) diagLines.push(note);
    }
  }

  const normGoals = goals.map((g) => ({
    tag: g.tag || null,
    hypotheses: [...g.hypotheses],
    target: g.target,
  }));
  const markdown = formatLeanInfoviewMarkdown(theoremName, normGoals, diagLines);
  const res = {
    uri,
    line: targetLine,
    character,
    language: 'lean',
    theorem: theoremName,
    goals: normGoals,
    goalCount: normGoals.length,
    status: normGoals.length === 0 ? 'no_goals' : 'goals_open',
    found: true,
    declaration: `${declKind} ${theoremName}`,
    hypotheses: normGoals[0]?.hypotheses || [],
    goal: normGoals[0]?.target ?? null,
    markdown,
  };
  if (diagLines.length > 0) res.diagnostics = diagLines;
  return res;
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
  const leanSymbolsCache = new Map(); // normalized file:// URI -> { key, result }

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

  function isLeanUri(uri) {
    const norm = normalizeUri(uri);
    const doc = openDocs.get(norm);
    return isLeanDocumentUri(norm, doc?.languageId || null);
  }

  function getLeanSymbolsCached(normUri, rec) {
    const cached = leanSymbolsCache.get(normUri);
    if (cached && cached.key === rec.key) return cached.result;
    const result = extractLeanSymbols(rec.text);
    leanSymbolsCache.set(normUri, { key: rec.key, result });
    if (leanSymbolsCache.size > 128) {
      const oldest = leanSymbolsCache.keys().next().value;
      leanSymbolsCache.delete(oldest);
    }
    return result;
  }

  function findLeanSymbolDefinition(uri, line, character) {
    const norm = normalizeUri(uri);
    const now = Date.now();
    const rec = getDocRecord(norm, now);
    const lines = rec.text.split(/\r?\n/);
    const ident = leanIdentAtPosition(lines[line] || '', character);
    if (!ident) return null;
    const matchIn = (targetUri, targetRec) => {
      const { flat } = getLeanSymbolsCached(targetUri, targetRec);
      const exact = flat.find((s) => s.fullName === ident.word || s.name === ident.word);
      if (exact) return { uri: targetUri, sym: exact, ident };
      const shortWord = ident.word.includes('.') ? ident.word.slice(ident.word.lastIndexOf('.') + 1) : ident.word;
      const fallback = flat.find((s) => s.name === shortWord);
      return fallback ? { uri: targetUri, sym: fallback, ident } : null;
    };
    const localHit = matchIn(norm, rec);
    if (localHit) return localHit;
    for (const [openUri, openDoc] of openDocs.entries()) {
      if (openUri === norm || !isLeanDocumentUri(openUri, openDoc.languageId)) continue;
      const hit = matchIn(openUri, getDocRecord(openUri, now));
      if (hit) return hit;
    }
    return null;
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

  function isDewFilePath(filePath) {
    return typeof filePath === 'string' && /\.(dew|dw)$/i.test(filePath);
  }

  function isDewOpenDoc(openUri, fsPath) {
    if (!fsPath || !isDewFilePath(fsPath)) return false;
    const doc = openDocs.get(openUri);
    return !isLeanDocumentUri(openUri, doc?.languageId || null);
  }

  function isPathInsideDir(childPath, parentDir) {
    if (!childPath || !parentDir) return false;
    const rel = path.relative(path.resolve(parentDir), path.resolve(childPath));
    return rel === '' || (!rel.startsWith('..') && !path.isAbsolute(rel));
  }

  function extractTopLevelDewText(text) {
    let out = '';
    let depth = 0;
    let i = 0;
    const n = text.length;
    while (i < n) {
      const ch = text[i];
      const next = i + 1 < n ? text[i + 1] : '';
      if (ch === '/' && next === '/') {
        i += 2;
        while (i < n && text[i] !== '\n') i += 1;
        if (depth === 0) out += ' ';
        continue;
      }
      if (ch === '/' && next === '*') {
        i += 2;
        while (i < n && !(text[i] === '*' && text[i + 1] === '/')) {
          i += 1;
        }
        if (i < n) i += 2;
        if (depth === 0) out += ' ';
        continue;
      }
      if (ch === '"' || (ch === 'b' && next === '"')) {
        i += ch === 'b' ? 2 : 1;
        while (i < n) {
          if (text[i] === '\\') { i += 2; continue; }
          if (text[i] === '"') { i += 1; break; }
          i += 1;
        }
        if (depth === 0) out += ' ';
        continue;
      }
      if (ch === '\'' || (ch === 'b' && next === '\'')) {
        i += ch === 'b' ? 2 : 1;
        while (i < n) {
          if (text[i] === '\\') { i += 2; continue; }
          if (text[i] === '\'') { i += 1; break; }
          i += 1;
        }
        if (depth === 0) out += ' ';
        continue;
      }
      if (ch === '{') {
        if (depth === 0) out += ' {';
        depth += 1;
        i += 1;
        continue;
      }
      if (ch === '}') {
        if (depth > 0) {
          depth -= 1;
          if (depth === 0) out += '} ';
        }
        i += 1;
        continue;
      }
      if (depth === 0) out += ch;
      i += 1;
    }
    return out;
  }

  function dewTextDefinesMain(text) {
    if (typeof text !== 'string' || !text) return false;
    const topLevel = extractTopLevelDewText(text)
      .replace(/\bextern\s+(?:(?:pub|local|recursive|spec)\s+)*fn\b/g, ' extern_decl ');
    return /(?:^|[;}\r\n])[ \t]*(?:(?:pub|local|recursive|spec)\s+)*fn\s+main\s*\(/.test(topLevel);
  }

  function dewUriDefinesMain(fileUri) {
    const norm = normalizeUri(fileUri);
    let content = null;
    if (openDocs.has(norm)) {
      content = openDocs.get(norm).text;
    } else {
      const fp = uriToFsPath(norm);
      if (!fp) return false;
      try {
        content = fs.readFileSync(fp, 'utf8');
      } catch {
        return false;
      }
    }
    return dewTextDefinesMain(content);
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
    const wsRootFs = workspaceRootUri ? uriToFsPath(workspaceRootUri) : null;
    const walkStop = (wsRootFs && isPathInsideDir(dir, wsRootFs)) ? path.resolve(wsRootFs) : null;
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
      if (walkStop && curDir === walkStop) break;
      const parent = path.dirname(curDir);
      if (parent === curDir) break;
      curDir = parent;
    }

    if (isLeanUri(normTarget)) {
      const single = [normTarget];
      negativeManifestCache.set(normTarget, { dir, uris: single, scannedAt: now });
      return single;
    }

    let belongsToPackage = false;
    let pkgSrcDir = null;
    let pkgHasSrc = false;
    if (packageRoot) {
      pkgSrcDir = path.join(packageRoot, 'src');
      pkgHasSrc = fs.existsSync(pkgSrcDir) && fs.statSync(pkgSrcDir).isDirectory();
      belongsToPackage = pkgHasSrc ? isPathInsideDir(resolvedTarget, pkgSrcDir) : (dir === packageRoot);
    }

    if (belongsToPackage) {
      if (pkgHasSrc) {
        scanDewDir(pkgSrcDir, true, addPath, true);
      } else {
        scanDewDir(packageRoot, false, addPath, true);
      }
      for (const openUri of openDocs.keys()) {
        const op = uriToFsPath(openUri);
        if (!isDewOpenDoc(openUri, op)) continue;
        const resolvedOpen = path.resolve(op);
        if (pkgHasSrc ? isPathInsideDir(resolvedOpen, pkgSrcDir) : path.dirname(resolvedOpen) === packageRoot) {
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

    // Standalone or loose directory outside any packageRoot source layout.
    scanDewDir(dir, false, addPath, true);
    for (const openUri of openDocs.keys()) {
      const op = uriToFsPath(openUri);
      if (!isDewOpenDoc(openUri, op)) continue;
      const resolvedOpen = path.resolve(op);
      if (path.dirname(resolvedOpen) === dir) {
        addPath(resolvedOpen);
      }
    }
    addPath(resolvedTarget);

    if (uris.length > 1) {
      let mainCount = 0;
      for (const u of uris) {
        if (dewUriDefinesMain(u)) {
          mainCount += 1;
          if (mainCount > 1) break;
        }
      }
      if (mainCount > 1) {
        const single = [normTarget];
        negativeManifestCache.set(normTarget, { dir, uris: single, scannedAt: now });
        return single;
      }
    }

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
    const root = path.resolve(startDir);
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
        if (!isDewOpenDoc(openUri, op)) continue;
        const resolvedOpen = path.resolve(op);
        if (recursive ? isPathInsideDir(resolvedOpen, scanRoot) : path.dirname(resolvedOpen) === scanRoot) {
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
    const norm = normalizeUri(uri);
    if (isLeanUri(norm)) {
      notify('textDocument/publishDiagnostics', { uri: norm, diagnostics: [] });
      return;
    }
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
    if (isLeanUri(uri)) {
      const text = getDocRecord(uri, Date.now()).text;
      const line = params.position.line;
      const character = params.position.character;
      const defHit = findLeanSymbolDefinition(uri, line, character);
      const goalInfo = computeLeanProofGoal(text, line, character, lookupProofNotes(uri), uri);
      const sections = [];
      let range;
      if (defHit) {
        let sigMd = `\`\`\`lean\n${defHit.sym.signature}\n\`\`\``;
        if (defHit.sym.docComment) sigMd += `\n\n${defHit.sym.docComment}`;
        sections.push(sigMd);
        range = makeRange(line, defHit.ident.start, line, defHit.ident.end);
      }
      if (goalInfo.found && goalInfo.markdown) {
        sections.push(goalInfo.markdown);
      }
      if (sections.length === 0) return null;
      return {
        contents: { kind: 'markdown', value: sections.join('\n\n---\n\n') },
        ...(range ? { range } : {}),
      };
    }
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
    const uri = normalizeUri(params.textDocument.uri);
    if (isLeanUri(uri)) {
      const hit = findLeanSymbolDefinition(uri, params.position.line, params.position.character);
      if (!hit) return null;
      return { uri: hit.uri, range: hit.sym.selectionRange };
    }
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
    if (isLeanUri(params.textDocument.uri)) return [];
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
    if (isLeanUri(params.textDocument.uri)) return [];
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
    const uri = normalizeUri(params.textDocument.uri);
    if (isLeanUri(uri)) {
      const rec = getDocRecord(uri, Date.now());
      return getLeanSymbolsCached(uri, rec).roots;
    }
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
    if (isLeanUri(params.textDocument.uri)) return null;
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
    if (isLeanUri(params.textDocument.uri)) return null;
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
    if (isLeanUri(params.textDocument.uri)) return [];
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
      if (isLeanDocumentUri(u, openDocs.get(u)?.languageId || null)) continue;
      for (const pu of discoverProjectUris(u, now)) {
        if (!isLeanUri(pu)) addUri(pu);
      }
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
    if (isLeanUri(params.textDocument.uri)) return [];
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
    if (isLeanUri(params.textDocument.uri)) return [];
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
    if (isLeanUri(uri)) return [];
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
    if (isLeanUri(params.textDocument.uri)) return [];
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
    if (isLeanUri(params.textDocument.uri)) return [];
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
    const uri = normalizeUri(params.textDocument.uri);
    if (isLeanUri(uri)) {
      const rec = getDocRecord(uri, Date.now());
      const { flat } = getLeanSymbolsCached(uri, rec);
      return flat
        .filter((s) => s.kind === 'theorem' || s.kind === 'lemma')
        .map((s) => ({
          range: s.selectionRange,
          command: {
            title: 'Run Proof',
            command: 'dewdrop.proveProject',
            arguments: [uri, s.name],
          },
        }));
    }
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
    if (isLeanUri(params.textDocument.uri)) return { data: [] };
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
    if (isLeanUri(params.textDocument.uri)) return null;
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
    if (isLeanUri(params.textDocument.uri)) {
      const err = new Error('Rename is not supported for Lean documents');
      err.code = -32602;
      throw err;
    }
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
    if (isLeanUri(uri)) return [];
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
          serverInfo: { name: 'dewdrop-language-service', version: '0.9.0' },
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
          languageId: params.textDocument.languageId || null,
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
        const existing = openDocs.get(uri) || { gen: 0, version: 0, languageId: null, text: '', sigHash: null };
        const isLean = isLeanDocumentUri(uri, existing.languageId);
        const oldSigHash = isLean ? null : (existing.sigHash !== null ? existing.sigHash : computeSigHash(existing.text));
        const oldHasMain = !isLean && dewTextDefinesMain(existing.text);
        const updated = applyContentChanges(existing.text, params.contentChanges || []);
        const newSigHash = isLean ? null : computeSigHash(updated);
        const newHasMain = !isLean && dewTextDefinesMain(updated);
        const mainChanged = !isLean && oldHasMain !== newHasMain;
        const sigUnchanged = !isLean && !mainChanged && oldSigHash !== null && newSigHash !== null && oldSigHash === newSigHash;
        cachedProofNotes.delete(uri);
        workspaceSymbolsCache = null;
        evictProjectCacheForUri(uri);
        if (mainChanged) {
          invalidateCacheForUri(uri);
        }
        const buf = Buffer.from(updated, 'utf8');
        openDocs.set(uri, {
          gen: nextDocGen++,
          version: params.textDocument.version ?? existing.version + 1,
          languageId: existing.languageId || null,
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
        leanSymbolsCache.delete(uri);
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
        const character = params?.position?.character ?? 0;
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
        if (isLeanUri(uri)) {
          return computeLeanProofGoal(text, line, character, lookupProofNotes(uri), uri);
        }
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
        const openGenSnapshot = new Map();
        for (const [openUri, openDoc] of openDocs.entries()) {
          openGenSnapshot.set(openUri, openDoc.gen);
        }
        return compileWithWasm({
          args: [`--target=${target}`, ...extraArgs, ...fileArgs],
          files: virtualFiles,
          preopenDir: projectRoot || workspaceDir || undefined,
        }).then((res) => {
          const isUriFresh = (u) => {
            const cur = openDocs.get(u);
            const curGen = cur ? cur.gen : null;
            const snapGen = openGenSnapshot.has(u) ? openGenSnapshot.get(u) : null;
            return curGen === snapGen;
          };
          cacheProofNotesFromStderr(
            cachedProofNotes,
            res.stderr,
            fileArgToUri,
            projectRoot || workspaceDir || null,
            isUriFresh,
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

  return { handleMessage, openDocs, discoverProjectUris, collectWorkspaceProjectUris };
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
      if (!msg || typeof msg !== 'object' || Array.isArray(msg)) {
        send({ jsonrpc: '2.0', id: null, error: { code: -32600, message: 'Invalid Request' } });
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
        if (msg?.id !== undefined) {
          send({
            jsonrpc: '2.0',
            id: msg.id,
            error: { code: err.code || -32603, message: err.message || String(err) },
          });
        } else {
          process.stderr.write(
            `dewdrop-language-service notification error (${msg?.method || 'unknown'}): ${err && err.stack ? err.stack : String(err)}\n`,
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
