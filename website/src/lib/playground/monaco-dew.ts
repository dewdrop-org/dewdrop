/**
 * Multi-file Polyglot Monaco Editor integration backed by Dewdrop's
 * WebAssembly language service (`dew-language.wasm`), cross-language symbol
 * indexing, and Dewdrop's Precision Slate & Emerald themes.
 *
 * Supports all 6 Dewdrop frontends:
 *   - Dew (`.dew`, `.dw`) — full multi-file `dew-language.wasm` LSP + formatting
 *   - C99 (`.c`, `.h`)
 *   - Rust (`.rs`)
 *   - Zig 0.17.1 (`.zig`)
 *   - Lean 4 (`.lean`)
 *   - K1 (`.k1`)
 */

import 'monaco-editor/editor/browser/coreCommands.js';
import 'monaco-editor/editor/browser/widget/codeEditor/codeEditorWidget.js';
import 'monaco-editor/editor/contrib/bracketMatching/browser/bracketMatching.js';
import 'monaco-editor/editor/contrib/clipboard/browser/clipboard.js';
import 'monaco-editor/editor/contrib/codeAction/browser/codeActionContributions.js';
import 'monaco-editor/editor/contrib/comment/browser/comment.js';
import 'monaco-editor/editor/contrib/contextmenu/browser/contextmenu.js';
import 'monaco-editor/editor/contrib/documentSymbols/browser/documentSymbols.js';
import 'monaco-editor/editor/contrib/find/browser/findController.js';
import 'monaco-editor/editor/contrib/folding/browser/folding.js';
import 'monaco-editor/editor/contrib/format/browser/formatActions.js';
import 'monaco-editor/editor/contrib/gotoError/browser/gotoError.js';
import 'monaco-editor/editor/contrib/gotoSymbol/browser/goToCommands.js';
import 'monaco-editor/editor/contrib/gotoSymbol/browser/link/goToDefinitionAtPosition.js';
import 'monaco-editor/editor/contrib/hover/browser/hoverContribution.js';
import 'monaco-editor/editor/contrib/indentation/browser/indentation.js';
import 'monaco-editor/editor/contrib/inlayHints/browser/inlayHintsContribution.js';
import 'monaco-editor/editor/contrib/linesOperations/browser/linesOperations.js';
import 'monaco-editor/editor/contrib/multicursor/browser/multicursor.js';
import 'monaco-editor/editor/contrib/parameterHints/browser/parameterHints.js';
import 'monaco-editor/editor/contrib/rename/browser/rename.js';
import 'monaco-editor/editor/contrib/semanticTokens/browser/documentSemanticTokens.js';
import 'monaco-editor/editor/contrib/semanticTokens/browser/viewportSemanticTokens.js';
import 'monaco-editor/editor/contrib/suggest/browser/suggestController.js';
import 'monaco-editor/editor/contrib/wordHighlighter/browser/wordHighlighter.js';
import 'monaco-editor/editor/contrib/wordOperations/browser/wordOperations.js';
import 'monaco-editor/editor/standalone/browser/referenceSearch/standaloneReferenceSearch.js';
import * as monaco from 'monaco-editor/editor/editor.api';
import EditorWorker from 'monaco-editor/editor/editor.worker.js?worker';
import {
  applyFormatPlan,
  loadLanguageEngine,
  type CompilerDiagnostic,
  type DewLanguageEngine,
} from './wasm-compiler';
import {
  formatHoverMarkdown,
  getBuiltinCompletion,
  getBuiltinSignature,
  getCodeActionForDiagnostic,
  getDiagnosticMeta,
  getRenameErrorMessage,
  getSemanticTokenLegend,
  splitSignatureParams,
} from '../../../../editors/vscode/server/dew-metadata.mjs';
import { buildPlaygroundPrelude } from './prelude';
import { detectFileLanguage } from './polyglot-runtime';
import {
  buildPolyglotDewStubs,
  buildWorkspaceSymbolIndex,
  extractLeadingDoc,
  formatPolyglotHover,
  resolvePolyglotSymbol,
  type PolyglotSymbol,
  type PolyglotSymbolKind,
} from './polyglot-symbols';

(globalThis as unknown as { MonacoEnvironment?: monaco.Environment }).MonacoEnvironment = {
  getWorker() {
    return new EditorWorker();
  },
};

const utf8Enc = new TextEncoder();
const utf8Dec = new TextDecoder('utf-8');

function normalizeWorkspacePath(raw: string): string {
  return raw.replace(/\\/g, '/').replace(/^\/+/, '').replace(/\/+/g, '/').trim();
}

function modelUriForPath(path: string): monaco.Uri {
  return monaco.Uri.from({
    scheme: 'inmemory',
    authority: 'workspace',
    path: `/${normalizeWorkspacePath(path)}`,
  });
}

function pathFromModelUri(uri: monaco.Uri): string {
  return normalizeWorkspacePath(uri.path);
}

function sliceBytes(bytes: Uint8Array, start: number, end: number): string {
  if (end <= start || start >= bytes.length) return '';
  return utf8Dec.decode(bytes.subarray(start, Math.min(end, bytes.length)));
}

function toMonacoRange(sl: number, sc: number, el: number, ec: number): monaco.IRange {
  return {
    startLineNumber: sl + 1,
    startColumn: sc + 1,
    endLineNumber: el + 1,
    endColumn: ec + 1,
  };
}

function lspKindToMonacoCompletion(kind: number): monaco.languages.CompletionItemKind {
  switch (kind) {
    case 2:
      return monaco.languages.CompletionItemKind.Method;
    case 3:
      return monaco.languages.CompletionItemKind.Function;
    case 5:
      return monaco.languages.CompletionItemKind.Field;
    case 6:
      return monaco.languages.CompletionItemKind.Variable;
    case 13:
      return monaco.languages.CompletionItemKind.Enum;
    case 14:
      return monaco.languages.CompletionItemKind.Keyword;
    case 20:
      return monaco.languages.CompletionItemKind.EnumMember;
    case 21:
      return monaco.languages.CompletionItemKind.Constant;
    case 22:
      return monaco.languages.CompletionItemKind.Struct;
    case 25:
      return monaco.languages.CompletionItemKind.TypeParameter;
    default:
      return monaco.languages.CompletionItemKind.Text;
  }
}

function declKindToCompletionKind(kind: number): monaco.languages.CompletionItemKind {
  switch (kind) {
    case 1:
    case 5:
      return monaco.languages.CompletionItemKind.Function;
    case 2:
      return monaco.languages.CompletionItemKind.Struct;
    case 3:
      return monaco.languages.CompletionItemKind.Enum;
    case 4:
    case 26:
      return monaco.languages.CompletionItemKind.TypeParameter;
    case 7:
      return monaco.languages.CompletionItemKind.Field;
    case 8:
      return monaco.languages.CompletionItemKind.EnumMember;
    case 10:
    case 11:
      return monaco.languages.CompletionItemKind.Constant;
    default:
      return monaco.languages.CompletionItemKind.Variable;
  }
}

function declKindToSymbolKind(kind: number): monaco.languages.SymbolKind {
  switch (kind) {
    case 1:
    case 5:
      return monaco.languages.SymbolKind.Function;
    case 2:
      return monaco.languages.SymbolKind.Struct;
    case 3:
      return monaco.languages.SymbolKind.Enum;
    case 4:
    case 26:
      return monaco.languages.SymbolKind.TypeParameter;
    case 7:
      return monaco.languages.SymbolKind.Field;
    case 8:
      return monaco.languages.SymbolKind.EnumMember;
    case 10:
    case 11:
      return monaco.languages.SymbolKind.Constant;
    default:
      return monaco.languages.SymbolKind.Variable;
  }
}

function polyglotKindToMonacoCompletion(kind: PolyglotSymbolKind): monaco.languages.CompletionItemKind {
  switch (kind) {
    case 'function':
      return monaco.languages.CompletionItemKind.Function;
    case 'struct':
      return monaco.languages.CompletionItemKind.Struct;
    case 'enum':
      return monaco.languages.CompletionItemKind.Enum;
    case 'type':
      return monaco.languages.CompletionItemKind.Interface;
    case 'theorem':
      return monaco.languages.CompletionItemKind.Method;
    case 'const':
      return monaco.languages.CompletionItemKind.Constant;
  }
}

function polyglotKindToMonacoSymbol(kind: PolyglotSymbolKind): monaco.languages.SymbolKind {
  switch (kind) {
    case 'function':
      return monaco.languages.SymbolKind.Function;
    case 'struct':
      return monaco.languages.SymbolKind.Struct;
    case 'enum':
      return monaco.languages.SymbolKind.Enum;
    case 'type':
      return monaco.languages.SymbolKind.TypeParameter;
    case 'theorem':
      return monaco.languages.SymbolKind.Method;
    case 'const':
      return monaco.languages.SymbolKind.Constant;
  }
}

// ── Shared Workspace Context for Providers ───────────────────────────────────

interface DewWorkspaceView {
  key: string;
  source: string;
  sourceBytes: Uint8Array;
  starts: number[];
  ends: number[];
  /** Parallel to starts/ends; null for synthetic __prelude.dew or __polyglot_stubs.dew */
  models: Array<monaco.editor.ITextModel | null>;
  preludeFileIdx: number;
  stubFileIdx: number;
  targetIdx: number;
}

interface WorkspaceRegistry {
  getModels(): Map<string, monaco.editor.ITextModel>;
  getWorkspaceFiles(): Record<string, string>;
  openFileAt(path: string, range?: monaco.IRange): void;
}

let activeRegistry: WorkspaceRegistry | null = null;
let languagesRegistered = false;
let semanticTokensRegistered = false;
let dewEngine: DewLanguageEngine | null = null;

// Cached multi-file concatenated Dew workspace view + bundle cache
let cachedViewKey = '';
let cachedViewBase: Omit<DewWorkspaceView, 'targetIdx'> | null = null;
let cachedBundleByIdx = new Map<
  number,
  { diagRaw: number[]; semRaw: number[]; symRaw: number[] }
>();
let cachedSymbolIndexKey = '';
let cachedSymbols: PolyglotSymbol[] = [];

function invalidateLspCaches() {
  cachedViewKey = '';
  cachedViewBase = null;
  cachedBundleByIdx.clear();
  cachedSymbolIndexKey = '';
  cachedSymbols = [];
}

function getWorkspaceSymbols(): PolyglotSymbol[] {
  if (!activeRegistry) return [];
  const models = activeRegistry.getModels();
  const keyParts: string[] = [];
  const files: Record<string, string> = {};
  for (const [path, m] of models.entries()) {
    keyParts.push(`${path}\0${m.getVersionId()}`);
    files[path] = m.getValue();
  }
  const key = keyParts.join('\x01');
  if (key === cachedSymbolIndexKey) return cachedSymbols;
  cachedSymbolIndexKey = key;
  cachedSymbols = buildWorkspaceSymbolIndex(files);
  return cachedSymbols;
}

function findForeignSymbolForDew(name: string, currentPath: string): PolyglotSymbol | null {
  return resolvePolyglotSymbol(getWorkspaceSymbols(), name, {
    currentFile: currentPath,
    currentLang: 'dew',
    mode: 'hover',
    foreignOnly: true,
  });
}

function buildDewWorkspaceView(targetModel: monaco.editor.ITextModel): DewWorkspaceView {
  const dewModels: Array<{ path: string; model: monaco.editor.ITextModel }> = [];
  if (activeRegistry) {
    for (const [path, m] of activeRegistry.getModels().entries()) {
      if (m.getLanguageId() === 'dew') {
        dewModels.push({ path, model: m });
      }
    }
  }
  if (!dewModels.some((entry) => entry.model === targetModel)) {
    dewModels.unshift({ path: pathFromModelUri(targetModel.uri), model: targetModel });
  }
  dewModels.sort((a, b) => a.path.localeCompare(b.path));

  const targetIdx = Math.max(
    0,
    dewModels.findIndex((entry) => entry.model === targetModel),
  );
  const foreignVersionParts: string[] = [];
  const allFiles: Record<string, string> = {};
  if (activeRegistry) {
    for (const [path, m] of activeRegistry.getModels().entries()) {
      allFiles[path] = m.getValue();
      if (m.getLanguageId() !== 'dew') {
        foreignVersionParts.push(`${path}@${m.getVersionId()}`);
      }
    }
  }
  const key = [...dewModels.map((e) => `${e.path}@${e.model.getVersionId()}`), ...foreignVersionParts.sort()].join('|');

  if (key === cachedViewKey && cachedViewBase) {
    return { ...cachedViewBase, targetIdx };
  }

  const parts: string[] = [];
  const starts: number[] = [];
  const ends: number[] = [];
  const models: Array<monaco.editor.ITextModel | null> = [];
  let combinedDew = '';
  let byteOffset = 0;

  for (let i = 0; i < dewModels.length; i += 1) {
    const text = dewModels[i].model.getValue();
    combinedDew += `\n${text}`;
    const bytes = utf8Enc.encode(text);
    starts.push(byteOffset);
    ends.push(byteOffset + bytes.length);
    models.push(dewModels[i].model);
    parts.push(text);
    byteOffset += bytes.length + 1; // +1 for joining '\n'
  }

  let preludeFileIdx = -1;
  let stubFileIdx = -1;

  const prelude = buildPlaygroundPrelude(combinedDew, false);
  if (prelude) {
    const pBytes = utf8Enc.encode(prelude);
    preludeFileIdx = models.length;
    starts.push(byteOffset);
    ends.push(byteOffset + pBytes.length);
    models.push(null);
    parts.push(prelude);
    byteOffset += pBytes.length + 1;
  }

  if (foreignVersionParts.length > 0) {
    const stubs = buildPolyglotDewStubs(allFiles);
    if (stubs) {
      const sBytes = utf8Enc.encode(stubs);
      stubFileIdx = models.length;
      starts.push(byteOffset);
      ends.push(byteOffset + sBytes.length);
      models.push(null);
      parts.push(stubs);
    }
  }

  const source = parts.join('\n');
  const sourceBytes = utf8Enc.encode(source);

  cachedViewKey = key;
  cachedViewBase = { key, source, sourceBytes, starts, ends, models, preludeFileIdx, stubFileIdx };
  cachedBundleByIdx.clear();
  return { ...cachedViewBase, targetIdx };
}

function getFileBundle(view: DewWorkspaceView) {
  if (!dewEngine) return null;
  const cached = cachedBundleByIdx.get(view.targetIdx);
  if (cached) return cached;

  if (typeof dewEngine.query_file_bundle === 'function') {
    const raw = dewEngine.query_file_bundle(view.source, view.starts, view.ends, view.targetIdx);
    const diagWords = raw[0] || 0;
    const semWords = raw[1] || 0;
    const symWords = raw[2] || 0;
    const diagOff = 3;
    const semOff = diagOff + diagWords;
    const symOff = semOff + semWords;
    const bundle = {
      diagRaw: raw.slice(diagOff, diagOff + diagWords),
      semRaw: raw.slice(semOff, semOff + semWords),
      symRaw: raw.slice(symOff, symOff + symWords),
    };
    cachedBundleByIdx.set(view.targetIdx, bundle);
    return bundle;
  }

  const diagRaw = dewEngine.analyze_diagnostics_file(view.source, view.starts, view.ends, view.targetIdx);
  const semRaw = dewEngine.query_semantic_tokens(view.source, view.starts, view.ends, view.targetIdx);
  const symRaw = dewEngine.query_document_symbols(view.source, view.starts, view.ends, view.targetIdx);
  const bundle = { diagRaw, semRaw, symRaw };
  cachedBundleByIdx.set(view.targetIdx, bundle);
  return bundle;
}

// ── Language Registration (Dew, C99, Rust, Zig, Lean 4, K1) ──────────────────

function registerExtraLanguages() {
  const cStyleBrackets: monaco.languages.LanguageConfiguration = {
    comments: { lineComment: '//', blockComment: ['/*', '*/'] },
    brackets: [
      ['{', '}'],
      ['[', ']'],
      ['(', ')'],
    ],
    autoClosingPairs: [
      { open: '{', close: '}' },
      { open: '[', close: ']' },
      { open: '(', close: ')' },
      { open: '"', close: '"', notIn: ['string', 'comment'] },
      { open: "'", close: "'", notIn: ['string', 'comment'] },
    ],
    surroundingPairs: [
      { open: '{', close: '}' },
      { open: '[', close: ']' },
      { open: '(', close: ')' },
      { open: '"', close: '"' },
      { open: "'", close: "'" },
    ],
    wordPattern: /[A-Za-z_][A-Za-z0-9_]*/,
  };

  // C99
  monaco.languages.register({ id: 'c', extensions: ['.c', '.h'], aliases: ['C99', 'C', 'c'] });
  monaco.languages.setLanguageConfiguration('c', cStyleBrackets);
  monaco.languages.setMonarchTokensProvider('c', {
    keywords: [
      'auto', 'break', 'case', 'const', 'continue', 'default', 'do', 'else', 'enum',
      'extern', 'for', 'goto', 'if', 'inline', 'register', 'restrict', 'return',
      'sizeof', 'static', 'struct', 'switch', 'typedef', 'union', 'volatile', 'while',
      '_Bool', '_Alignof', '_Alignas', '_Static_assert', '__attribute__',
    ],
    typeKeywords: [
      'void', 'char', 'short', 'int', 'long', 'float', 'double', 'signed', 'unsigned',
      'bool', 'size_t', 'ssize_t', 'ptrdiff_t', 'intptr_t', 'uintptr_t',
      'int8_t', 'uint8_t', 'int16_t', 'uint16_t', 'int32_t', 'uint32_t', 'int64_t', 'uint64_t',
      'FILE', 'NULL', 'true', 'false',
    ],
    tokenizer: {
      root: [
        [/\/\/.*$/, 'comment'],
        [/\/\*/, 'comment', '@comment'],
        [/^\s*#\s*[a-zA-Z_][a-zA-Z0-9_]*/, 'macro'],
        [/"([^"\\]|\\.)*"/, 'string'],
        [/'([^'\\]|\\.)*'/, 'string'],
        [/0x[0-9a-fA-F]+[uUlL]*/, 'number'],
        [/\d+(\.\d+)?([eE][+-]?\d+)?[fFlLuU]*/, 'number'],
        [
          /[A-Za-z_][A-Za-z0-9_]*/,
          {
            cases: {
              '@keywords': 'keyword',
              '@typeKeywords': 'type',
              '@default': 'identifier',
            },
          },
        ],
        [/[{}()\[\]]/, '@brackets'],
      ],
      comment: [
        [/[^\/*]+/, 'comment'],
        [/\*\//, 'comment', '@pop'],
        [/[\/*]/, 'comment'],
      ],
    },
  });

  // Rust
  monaco.languages.register({ id: 'rust', extensions: ['.rs'], aliases: ['Rust', 'rust'] });
  monaco.languages.setLanguageConfiguration('rust', cStyleBrackets);
  monaco.languages.setMonarchTokensProvider('rust', {
    keywords: [
      'as', 'async', 'await', 'break', 'const', 'continue', 'crate', 'dyn', 'else', 'enum',
      'extern', 'false', 'fn', 'for', 'if', 'impl', 'in', 'let', 'loop', 'match', 'mod',
      'move', 'mut', 'pub', 'ref', 'return', 'self', 'Self', 'static', 'struct', 'super',
      'trait', 'true', 'type', 'unsafe', 'use', 'where', 'while',
    ],
    typeKeywords: [
      'u8', 'i8', 'u16', 'i16', 'u32', 'i32', 'u64', 'i64', 'u128', 'i128',
      'usize', 'isize', 'f32', 'f64', 'bool', 'char', 'str',
      'Vec', 'String', 'Box', 'Option', 'Result', 'HashMap', 'BTreeMap', 'Some', 'None', 'Ok', 'Err',
    ],
    tokenizer: {
      root: [
        [/\/\/.*$/, 'comment'],
        [/\/\*/, 'comment', '@comment'],
        [/#!?\[[^\]]*\]/, 'macro'],
        [/[A-Za-z_][A-Za-z0-9_]*!/, 'macro'],
        [/'[A-Za-z_][A-Za-z0-9_]*/, 'typeParameter'],
        [/b?"([^"\\]|\\.)*"/, 'string'],
        [/b?'([^'\\]|\\.)*'/, 'string'],
        [/0x[0-9a-fA-F_]+[a-zA-Z0-9_]*/, 'number'],
        [/0b[01_]+[a-zA-Z0-9_]*/, 'number'],
        [/\d[\d_]*(\.\d[\d_]*)?([eE][+-]?\d[\d_]*)?[a-zA-Z0-9_]*/, 'number'],
        [
          /[A-Za-z_][A-Za-z0-9_]*/,
          {
            cases: {
              '@keywords': 'keyword',
              '@typeKeywords': 'type',
              '@default': 'identifier',
            },
          },
        ],
        [/[{}()\[\]]/, '@brackets'],
      ],
      comment: [
        [/[^\/*]+/, 'comment'],
        [/\*\//, 'comment', '@pop'],
        [/[\/*]/, 'comment'],
      ],
    },
  });

  // Zig 0.17.1
  monaco.languages.register({ id: 'zig', extensions: ['.zig'], aliases: ['Zig', 'zig'] });
  monaco.languages.setLanguageConfiguration('zig', cStyleBrackets);
  monaco.languages.setMonarchTokensProvider('zig', {
    keywords: [
      'addrspace', 'align', 'allowzero', 'and', 'anyframe', 'anytype', 'asm', 'break',
      'callconv', 'catch', 'comptime', 'const', 'continue', 'defer', 'else', 'enum',
      'errdefer', 'error', 'export', 'extern', 'fn', 'for', 'if', 'inline', 'linksection',
      'noalias', 'noinline', 'nosuspend', 'opaque', 'or', 'orelse', 'packed', 'pub',
      'resume', 'return', 'struct', 'suspend', 'switch', 'test', 'threadlocal', 'try',
      'union', 'unreachable', 'var', 'volatile', 'while', 'true', 'false', 'null', 'undefined',
    ],
    typeKeywords: [
      'void', 'bool', 'noreturn', 'type', 'anyerror', 'comptime_int', 'comptime_float',
      'usize', 'isize', 'f16', 'f32', 'f64', 'f80', 'f128',
      'i8', 'u8', 'i16', 'u16', 'i32', 'u32', 'i64', 'u64', 'i128', 'u128',
      'c_char', 'c_short', 'c_int', 'c_uint', 'c_long', 'c_ulong', 'c_longlong', 'c_ulonglong',
    ],
    tokenizer: {
      root: [
        [/\/\/.*$/, 'comment'],
        [/\\\\.*$/, 'string'],
        [/@[A-Za-z_][A-Za-z0-9_]*/, 'macro'],
        [/"([^"\\]|\\.)*"/, 'string'],
        [/'([^'\\]|\\.)*'/, 'string'],
        [/0x[0-9a-fA-F_]+/, 'number'],
        [/0b[01_]+/, 'number'],
        [/\d[\d_]*(\.\d[\d_]*)?([eE][+-]?\d[\d_]*)?/, 'number'],
        [/\+%|\-%|\*%|\+\||\-\||\*\||=>/, 'operator'],
        [
          /[A-Za-z_][A-Za-z0-9_]*/,
          {
            cases: {
              '@keywords': 'keyword',
              '@typeKeywords': 'type',
              '@default': 'identifier',
            },
          },
        ],
        [/[{}()\[\]]/, '@brackets'],
      ],
    },
  });

  // Lean 4
  monaco.languages.register({ id: 'lean', extensions: ['.lean'], aliases: ['Lean 4', 'Lean', 'lean'] });
  monaco.languages.setLanguageConfiguration('lean', {
    comments: { lineComment: '--', blockComment: ['/-', '-/'] },
    brackets: [
      ['{', '}'],
      ['[', ']'],
      ['(', ')'],
      ['⟨', '⟩'],
    ],
    autoClosingPairs: [
      { open: '{', close: '}' },
      { open: '[', close: ']' },
      { open: '(', close: ')' },
      { open: '"', close: '"', notIn: ['string', 'comment'] },
    ],
    wordPattern: /[A-Za-z_][A-Za-z0-9_.']*/,
  });
  monaco.languages.setMonarchTokensProvider('lean', {
    keywords: [
      'def', 'abbrev', 'theorem', 'lemma', 'example', 'structure', 'inductive', 'class',
      'instance', 'where', 'match', 'with', 'if', 'then', 'else', 'let', 'mut', 'in',
      'do', 'return', 'for', 'fun', 'by', 'have', 'show', 'suffices', 'calc', 'import',
      'namespace', 'section', 'end', 'open', 'variable', 'universe', 'private', 'protected',
      'noncomputable', 'partial', 'axiom', 'sorry', 'deriving', 'extends', 'true', 'false',
    ],
    tactics: [
      'omega', 'linarith', 'ring', 'ring_nf', 'bv_decide', 'simp', 'rw', 'rfl', 'exact',
      'apply', 'intro', 'intros', 'assumption', 'trivial', 'constructor', 'left', 'right',
      'cases', 'rcases', 'obtain', 'induction', 'split', 'by_cases', 'by_contra', 'decide',
      'norm_num', 'tauto', 'contradiction', 'exfalso', 'use', 'exists', 'try', 'repeat',
    ],
    typeKeywords: [
      'Nat', 'Int', 'Bool', 'String', 'Char', 'Float', 'Unit', 'Prop', 'Type', 'Sort',
      'UInt8', 'UInt16', 'UInt32', 'UInt64', 'USize', 'Int8', 'Int16', 'Int32', 'Int64',
      'List', 'Array', 'Option', 'Except', 'IO', 'Fin', 'BitVec', 'Prod', 'Sum',
    ],
    tokenizer: {
      root: [
        [/--.*$/, 'comment'],
        [/\/-/, 'comment', '@comment'],
        [/@\[[^\]]*\]/, 'macro'],
        [/s?"([^"\\]|\\.)*"/, 'string'],
        [/0x[0-9a-fA-F_]+/, 'number'],
        [/\d[\d_]*(\.\d[\d_]*)?/, 'number'],
        [/:=|=>|->|<-|∀|∃|→|↔|∧|∨|¬|≤|≥|≠|×|λ/, 'operator'],
        [
          /[A-Za-z_][A-Za-z0-9_']*/,
          {
            cases: {
              '@keywords': 'keyword',
              '@tactics': 'macro',
              '@typeKeywords': 'type',
              '@default': 'identifier',
            },
          },
        ],
        [/[{}()\[\]⟨⟩]/, '@brackets'],
      ],
      comment: [
        [/[^\/-]+/, 'comment'],
        [/-\//, 'comment', '@pop'],
        [/[\/-]/, 'comment'],
      ],
    },
  });

  // K1 (supports kebab-case identifiers like `shape-area-x10`)
  monaco.languages.register({ id: 'k1', extensions: ['.k1'], aliases: ['K1', 'k1'] });
  monaco.languages.setLanguageConfiguration('k1', {
    ...cStyleBrackets,
    wordPattern: /[A-Za-z_][A-Za-z0-9_-]*/,
  });
  monaco.languages.setMonarchTokensProvider('k1', {
    keywords: [
      'fn', 'let', 'mut', 'val', 'type', 'alias', 'either', 'ns', 'use', 'ability', 'impl',
      'for', 'in', 'if', 'else', 'while', 'loop', 'switch', 'is', 'as', 'return', 'break',
      'continue', 'true', 'false', 'not', 'and', 'or', 'pub', 'intern', 'static',
    ],
    typeKeywords: [
      'unit', 'bool', 'char', 'byte', 'u8', 'u16', 'u32', 'u64', 'i8', 'i16', 'i32', 'i64',
      'int', 'f32', 'f64', 'size', 'ptr', 'string', 'List', 'Opt', 'Result', 'Map', 'StringBuilder',
    ],
    tokenizer: {
      root: [
        [/\/\/.*$/, 'comment'],
        [/\/\*/, 'comment', '@comment'],
        [/@[A-Za-z_][A-Za-z0-9_]*(\([^)]*\))?/, 'macro'],
        [/#[A-Za-z_][A-Za-z0-9_]*/, 'macro'],
        [/"([^"\\]|\\.)*"/, 'string'],
        [/'([^'\\]|\\.)*'/, 'string'],
        [/0x[0-9a-fA-F_]+/, 'number'],
        [/\d[\d_]*(\.\d[\d_]*)?/, 'number'],
        [
          /[A-Za-z_][A-Za-z0-9_-]*/,
          {
            cases: {
              '@keywords': 'keyword',
              '@typeKeywords': 'type',
              '@default': 'identifier',
            },
          },
        ],
        [/[{}()\[\]]/, '@brackets'],
      ],
      comment: [
        [/[^\/*]+/, 'comment'],
        [/\*\//, 'comment', '@pop'],
        [/[\/*]/, 'comment'],
      ],
    },
  });

  // Polyglot Hover, Definition, Completions & Document Symbols for C, Rust, Zig, Lean, K1
  const nonDewLangs = ['c', 'rust', 'zig', 'lean', 'k1'] as const;
  for (const langId of nonDewLangs) {
    monaco.languages.registerHoverProvider(langId, {
      provideHover(model, position) {
        const word = model.getWordAtPosition(position);
        if (!word) return null;
        const currentPath = pathFromModelUri(model.uri);
        const sym = resolvePolyglotSymbol(getWorkspaceSymbols(), word.word, {
          currentFile: currentPath,
          currentLang: langId,
          mode: 'hover',
          currentLine: position.lineNumber,
        });
        if (!sym) return null;
        return {
          range: {
            startLineNumber: position.lineNumber,
            endLineNumber: position.lineNumber,
            startColumn: word.startColumn,
            endColumn: word.endColumn,
          },
          contents: [{ value: formatPolyglotHover(sym) }],
        };
      },
    });

    monaco.languages.registerDefinitionProvider(langId, {
      provideDefinition(model, position) {
        const word = model.getWordAtPosition(position);
        if (!word || !activeRegistry) return null;
        const currentPath = pathFromModelUri(model.uri);
        const sym = resolvePolyglotSymbol(getWorkspaceSymbols(), word.word, {
          currentFile: currentPath,
          currentLang: langId,
          mode: 'definition',
          currentLine: position.lineNumber,
        });
        if (!sym) return null;
        const targetModel = activeRegistry.getModels().get(sym.file);
        if (!targetModel) return null;
        return {
          uri: targetModel.uri,
          range: {
            startLineNumber: sym.line,
            startColumn: sym.col,
            endLineNumber: sym.line,
            endColumn: sym.endCol,
          },
        };
      },
    });

    monaco.languages.registerCompletionItemProvider(langId, {
      provideCompletionItems(model, position) {
        const word = model.getWordUntilPosition(position);
        const range: monaco.IRange = {
          startLineNumber: position.lineNumber,
          endLineNumber: position.lineNumber,
          startColumn: word.startColumn,
          endColumn: word.endColumn,
        };
        const currentPath = pathFromModelUri(model.uri);
        const ranked = getWorkspaceSymbols()
          .filter((sym) => {
            if (sym.name === 'main') return false;
            if (sym.isLocal && sym.file !== currentPath) return false;
            return true;
          })
          .sort((a, b) => {
            const rank = (s: PolyglotSymbol) =>
              s.file === currentPath ? 0 : s.language === langId ? 1 : 2;
            const d = rank(a) - rank(b);
            if (d !== 0) return d;
            if (a.isDecl !== b.isDecl) return a.isDecl ? 1 : -1;
            return a.name.localeCompare(b.name);
          });
        const seen = new Set<string>();
        const suggestions: monaco.languages.CompletionItem[] = [];
        for (const sym of ranked) {
          if (seen.has(sym.name)) continue;
          seen.add(sym.name);
          const tier = sym.file === currentPath ? '0_' : sym.language === langId ? '1_' : '2_';
          suggestions.push({
            label: sym.name,
            kind: polyglotKindToMonacoCompletion(sym.kind),
            insertText: sym.name,
            detail: `${sym.languageLabel} · ${sym.file}`,
            documentation: { value: formatPolyglotHover(sym) },
            sortText: `${tier}${sym.name}`,
            range,
          });
        }
        return { suggestions };
      },
    });

    monaco.languages.registerDocumentSymbolProvider(langId, {
      provideDocumentSymbols(model) {
        const file = pathFromModelUri(model.uri);
        const syms = getWorkspaceSymbols().filter((s) => s.file === file);
        return syms.map((s) => ({
          name: s.name,
          detail: s.signature,
          kind: polyglotKindToMonacoSymbol(s.kind),
          tags: [],
          range: {
            startLineNumber: s.line,
            startColumn: 1,
            endLineNumber: s.line,
            endColumn: Math.max(s.endCol, model.getLineMaxColumn(Math.min(s.line, model.getLineCount()))),
          },
          selectionRange: {
            startLineNumber: s.line,
            startColumn: s.col,
            endLineNumber: s.line,
            endColumn: s.endCol,
          },
          children: [],
        }));
      },
    });
  }
}

function registerAllLanguagesOnce() {
  if (languagesRegistered) return;
  languagesRegistered = true;

  // Cross-file editor opener so Ctrl+Click / F12 seamlessly switches files!
  monaco.editor.registerEditorOpener({
    openCodeEditor(_source, resource, selectionOrPosition) {
      if (!activeRegistry) return false;
      const targetPath = pathFromModelUri(resource);
      if (!activeRegistry.getModels().has(targetPath)) return false;
      let range: monaco.IRange | undefined;
      if (selectionOrPosition) {
        if ('startLineNumber' in selectionOrPosition) {
          range = selectionOrPosition;
        } else {
          range = {
            startLineNumber: selectionOrPosition.lineNumber,
            startColumn: selectionOrPosition.column,
            endLineNumber: selectionOrPosition.lineNumber,
            endColumn: selectionOrPosition.column,
          };
        }
      }
      activeRegistry.openFileAt(targetPath, range);
      return true;
    },
  });

  monaco.languages.register({
    id: 'dew',
    extensions: ['.dew', '.dw'],
    aliases: ['Dew', 'dew'],
  });

  monaco.languages.setLanguageConfiguration('dew', {
    comments: {
      lineComment: '//',
      blockComment: ['/*', '*/'],
    },
    brackets: [
      ['{', '}'],
      ['[', ']'],
      ['(', ')'],
    ],
    autoClosingPairs: [
      { open: '{', close: '}' },
      { open: '[', close: ']' },
      { open: '(', close: ')' },
      { open: '"', close: '"', notIn: ['string', 'comment'] },
    ],
    surroundingPairs: [
      { open: '{', close: '}' },
      { open: '[', close: ']' },
      { open: '(', close: ')' },
      { open: '"', close: '"' },
    ],
    wordPattern: /[A-Za-z_][A-Za-z0-9_]*/,
    indentationRules: {
      increaseIndentPattern: /^(?:[^/"]|\/(?!\/)|"(?:\\.|[^"\\])*")*\{\s*(?:\/\/.*)?$/,
      decreaseIndentPattern: /^\s*\}/,
    },
  });

  monaco.languages.setMonarchTokensProvider('dew', {
    keywords: [
      'fn', 'pub', 'local', 'let', 'mut', 'var', 'const', 'static', 'struct', 'enum', 'type',
      'opaque', 'match', 'if', 'else', 'while', 'for', 'in', 'break', 'continue',
      'return', 'guard', 'panic', 'recursive', 'extern', 'export', 'freestanding',
      'spawn', 'join', 'test', 'bench',
      'requires', 'returns', 'invariant', 'decreases', 'prove', 'assume', 'proof',
      'spec', 'lemma', 'theorem', 'forall', 'old', 'by', 'bmc',
      'is', 'as', 'unsafe', 'true', 'false', 'null',
    ],
    typeKeywords: [
      'U8', 'I8', 'U16', 'I16', 'I32', 'U32', 'I64', 'U64', 'USize', 'ISize',
      'F16', 'F32', 'F64', 'Bool', 'Unit', 'String', 'StrView', 'Array', 'Ptr', 'MutPtr',
      'Box', 'Rc', 'Arc',
      'Option', 'Result', 'Task', 'Address', 'MathNat', 'MathInt',
      'V128', 'I8x16', 'U8x16', 'I16x8', 'U16x8', 'I32x4', 'U32x4', 'I64x2', 'U64x2', 'F32x4', 'F64x2',
      'u8', 'i8', 'u16', 'i16', 'i32', 'u32', 'i64', 'u64', 'usize', 'isize', 'f16', 'f32', 'f64', 'bool',
    ],
    tokenizer: {
      root: [
        [/\/\/.*$/, 'comment'],
        [/\/\*/, 'comment', '@comment'],
        [/#[A-Za-z_][A-Za-z0-9_]*/, 'macro'],
        [/[bw]"([^"\\]|\\.)*"/, 'string'],
        [/"([^"\\]|\\.)*"/, 'string'],
        [/'([^'\\]|\\.)*'/, 'string'],
        [/0x[0-9a-fA-F_]+[a-zA-Z0-9_]*/, 'number'],
        [/0b[01_]+[a-zA-Z0-9_]*/, 'number'],
        [/\d[\d_]*(\.\d[\d_]*)?([eE][+-]?\d[\d_]*)?[a-zA-Z0-9_]*/, 'number'],
        [/&(?=[A-Z][A-Za-z0-9_]*)/, 'type'],
        [/([A-Z][A-Za-z0-9_]*)(::)([a-z_][A-Za-z0-9_]*)/, ['type', 'operator', 'function']],
        [/([A-Z][A-Za-z0-9_]*)(::)([A-Z][A-Za-z0-9_]*)/, ['type', 'operator', 'enumMember']],
        [/::|->|=>|==|!=|<=|>=|&&|\|\||<<|>>|\*\*/, 'operator'],
        [
          /[A-Za-z_][A-Za-z0-9_]*/,
          {
            cases: {
              '@keywords': 'keyword',
              '@typeKeywords': 'type',
              'Some|None|Ok|Err': 'enumMember',
              '@default': 'identifier',
            },
          },
        ],
        [/[{}()\[\]]/, '@brackets'],
      ],
      comment: [
        [/[^\/*]+/, 'comment'],
        [/\*\//, 'comment', '@pop'],
        [/[\/*]/, 'comment'],
      ],
    },
  });

  // Dewdrop Light & Dark Themes aligned to the "Pixel Pond" brand palette
  monaco.editor.defineTheme('dewdrop-light', {
    base: 'vs',
    inherit: true,
    rules: [
      { token: 'comment', foreground: '557590', fontStyle: 'italic' },
      { token: 'keyword', foreground: '1C4A78', fontStyle: 'bold' },
      { token: 'type', foreground: 'A8461A' },
      { token: 'struct', foreground: 'A8461A' },
      { token: 'enum', foreground: 'A8461A' },
      { token: 'enumMember', foreground: '9A6400' },
      { token: 'typeParameter', foreground: 'A8461A' },
      { token: 'function', foreground: '1A62B5' },
      { token: 'parameter', foreground: '365469' },
      { token: 'variable', foreground: '10283B' },
      { token: 'property', foreground: '10283B' },
      { token: 'number', foreground: '6B3FC0' },
      { token: 'string', foreground: '23784A' },
      { token: 'operator', foreground: '365469' },
      { token: 'macro', foreground: '9A6400' },
    ],
    colors: {
      'editor.background': '#F7FCFF',
      'editor.foreground': '#10283B',
      'editorLineNumber.foreground': '#7D9CB5',
      'editorLineNumber.activeForeground': '#10283B',
      'editorGutter.background': '#EEF8FF',
      'editor.lineHighlightBackground': '#E2F3FF',
      'editorCursor.foreground': '#10283B',
      'editor.selectionBackground': '#FFD54A80',
      'editor.inactiveSelectionBackground': '#D8F0FF',
      'editorIndentGuide.background1': '#D8F0FF',
      'editorIndentGuide.activeBackground1': '#B5D7EE',
      'editorInlayHint.background': '#E2F3FF',
      'editorInlayHint.foreground': '#365469',
      'editorWidget.background': '#FFFFFF',
      'editorWidget.border': '#10283B',
      'editorSuggestWidget.background': '#FFFFFF',
      'editorSuggestWidget.border': '#10283B',
      'editorSuggestWidget.selectedBackground': '#FFD54A',
      'editorHoverWidget.background': '#FFFFFF',
      'editorHoverWidget.border': '#10283B',
    },
  });

  monaco.editor.defineTheme('dewdrop-dark', {
    base: 'vs-dark',
    inherit: true,
    rules: [
      { token: 'comment', foreground: '7D9CB5', fontStyle: 'italic' },
      { token: 'keyword', foreground: '8FD0FF', fontStyle: 'bold' },
      { token: 'type', foreground: 'FFC93F' },
      { token: 'struct', foreground: 'FFC93F' },
      { token: 'enum', foreground: 'FFC93F' },
      { token: 'enumMember', foreground: 'FFD54A' },
      { token: 'typeParameter', foreground: 'FFC93F' },
      { token: 'function', foreground: 'FF9D6E' },
      { token: 'parameter', foreground: 'A9C4DA' },
      { token: 'variable', foreground: 'EAF4FC' },
      { token: 'property', foreground: 'EAF4FC' },
      { token: 'number', foreground: 'C4A5FF' },
      { token: 'string', foreground: '7BDC93' },
      { token: 'operator', foreground: 'A9C4DA' },
      { token: 'macro', foreground: 'FFD54A' },
    ],
    colors: {
      'editor.background': '#0D2233',
      'editor.foreground': '#EAF4FC',
      'editorLineNumber.foreground': '#557590',
      'editorLineNumber.activeForeground': '#FFD54A',
      'editorGutter.background': '#0D2233',
      'editor.lineHighlightBackground': '#1C3B54',
      'editorCursor.foreground': '#FFD54A',
      'editor.selectionBackground': '#55B3FF55',
      'editor.inactiveSelectionBackground': '#234762',
      'editorIndentGuide.background1': '#1C3B54',
      'editorIndentGuide.activeBackground1': '#2B5371',
      'editorInlayHint.background': '#1C3B54',
      'editorInlayHint.foreground': '#A9C4DA',
      'editorWidget.background': '#1C3B54',
      'editorWidget.border': '#071521',
      'editorSuggestWidget.background': '#1C3B54',
      'editorSuggestWidget.border': '#071521',
      'editorSuggestWidget.selectedBackground': '#234762',
      'editorHoverWidget.background': '#1C3B54',
      'editorHoverWidget.border': '#071521',
    },
  });

  // ── Multi-file Dew LSP Providers (with cross-language fallback!) ─────────

  monaco.languages.registerHoverProvider('dew', {
    provideHover(model, position) {
      const currentPath = pathFromModelUri(model.uri);
      if (dewEngine) {
        const view = buildDewWorkspaceView(model);
        const res = dewEngine.query_hover(view.source, view.starts, view.ends, {
          file_idx: view.targetIdx,
          line: position.lineNumber - 1,
          col: position.column - 1,
        });
        if (res.found) {
          const name = sliceBytes(view.sourceBytes, res.name_start, res.name_end);
          const range = toMonacoRange(
            res.range_start_line,
            res.range_start_col,
            res.range_end_line,
            res.range_end_col,
          );
          const targetModel = view.models[res.file_idx];

          // If `dew-language.wasm` resolved the symbol via `__polyglot_stubs.dew`,
          // surface the real foreign definition (language badge, file:line, signature, and doc comment).
          if (res.file_idx === view.stubFileIdx) {
            const foreign = findForeignSymbolForDew(name, currentPath);
            if (foreign) {
              return {
                range,
                contents: [{ value: formatPolyglotHover(foreign) }],
              };
            }
          }

          const sig = sliceBytes(view.sourceBytes, res.sig_start, res.sig_end);
          let rawDoc = sliceBytes(view.sourceBytes, res.doc_start, res.doc_end);

          // For real Dew definitions, extract leading `//` or `/* */` comments if `rawDoc` was empty,
          // and show source location header when hovering a cross-file Dew symbol.
          let locationHeader = '';
          if (targetModel && (res.file_idx !== view.targetIdx || !rawDoc)) {
            const targetPath = pathFromModelUri(targetModel.uri);
            const def = dewEngine.query_definition(view.source, view.starts, view.ends, {
              file_idx: view.targetIdx,
              line: position.lineNumber - 1,
              col: position.column - 1,
            });
            const defLine = def.found && def.file_idx === res.file_idx ? def.start_line : -1;
            if (!rawDoc && defLine > 0) {
              rawDoc = extractLeadingDoc(targetModel.getLinesContent(), defLine, 'dew');
            }
            if (res.file_idx !== view.targetIdx) {
              locationHeader = defLine >= 0 ? `**Dew** · \`${targetPath}:${defLine + 1}\`\n\n` : `**Dew** · \`${targetPath}\`\n\n`;
            }
          }

          const markdown = locationHeader + formatHoverMarkdown(dewEngine, res.kind, name, sig, rawDoc);
          return {
            range,
            contents: [{ value: markdown }],
          };
        }
      }
      // Cross-language hover fallback (strictly foreign exported definitions)
      const word = model.getWordAtPosition(position);
      if (!word) return null;
      const foreign = findForeignSymbolForDew(word.word, currentPath);
      if (!foreign) return null;
      return {
        range: {
          startLineNumber: position.lineNumber,
          endLineNumber: position.lineNumber,
          startColumn: word.startColumn,
          endColumn: word.endColumn,
        },
        contents: [{ value: formatPolyglotHover(foreign) }],
      };
    },
  });

  monaco.languages.registerCompletionItemProvider('dew', {
    triggerCharacters: ['.', ':', '#'],
    provideCompletionItems(model, position) {
      const word = model.getWordUntilPosition(position);
      const range: monaco.IRange = {
        startLineNumber: position.lineNumber,
        endLineNumber: position.lineNumber,
        startColumn: word.startColumn,
        endColumn: word.endColumn,
      };
      const suggestions: monaco.languages.CompletionItem[] = [];
      const seen = new Set<string>();

      if (dewEngine) {
        const view = buildDewWorkspaceView(model);
        const raw = dewEngine.query_completions(view.source, view.starts, view.ends, {
          file_idx: view.targetIdx,
          line: position.lineNumber - 1,
          col: position.column - 1,
        });
        for (let i = 0; i + 5 < raw.length; i += 6) {
          const kind = raw[i];
          const bid = raw[i + 5];
          let label = '';
          let detail = '';
          let monacoKind = monaco.languages.CompletionItemKind.Text;
          let sortTier = '1_';
          let docText: string | undefined;
          if (bid > 0) {
            const entry = getBuiltinCompletion(dewEngine, bid);
            if (!entry) continue;
            label = entry.label;
            monacoKind = lspKindToMonacoCompletion(entry.kind);
            detail = entry.detail;
            sortTier = bid >= 101 && bid <= 126 ? '0_' : '2_';
            docText = entry.doc || undefined;
          } else {
            label = sliceBytes(view.sourceBytes, raw[i + 1], raw[i + 2]);
            detail = sliceBytes(view.sourceBytes, raw[i + 3], raw[i + 4]);
            monacoKind = declKindToCompletionKind(kind);
            if (kind === 7 || kind === 8 || kind >= 20) sortTier = '0_';
          }
          if (!label || seen.has(label)) continue;
          seen.add(label);
          // Only enrich completions originating from `__polyglot_stubs.dew`, never real Dew or prelude symbols
          const fromStub =
            bid === 0 &&
            view.stubFileIdx >= 0 &&
            raw[i + 1] >= view.starts[view.stubFileIdx] &&
            raw[i + 1] < view.ends[view.stubFileIdx];
          if (fromStub) {
            const foreignMatch = findForeignSymbolForDew(label, pathFromModelUri(model.uri));
            if (foreignMatch) {
              suggestions.push({
                label,
                kind: polyglotKindToMonacoCompletion(foreignMatch.kind),
                insertText: label,
                detail: `${foreignMatch.languageLabel} · ${foreignMatch.file}`,
                documentation: { value: formatPolyglotHover(foreignMatch) },
                sortText: `1_${label}`,
                range,
              });
              continue;
            }
          }
          suggestions.push({
            label,
            kind: monacoKind,
            insertText: label,
            detail: detail || undefined,
            documentation: docText ? { value: docText } : undefined,
            sortText: `${sortTier}${label}`,
            range,
          });
        }
      }

      // Include cross-language exported symbols when not completing member access (`.`, `::`, `#`)
      const linePrefix = model.getLineContent(position.lineNumber).slice(0, word.startColumn - 1);
      if (!/(?:\.|::|#)\s*$/.test(linePrefix)) {
        for (const sym of getWorkspaceSymbols()) {
          if (sym.language === 'dew' || sym.isDecl || sym.isLocal || sym.name === 'main' || seen.has(sym.name)) {
            continue;
          }
          seen.add(sym.name);
          suggestions.push({
            label: sym.name,
            kind: polyglotKindToMonacoCompletion(sym.kind),
            insertText: sym.name,
            detail: `${sym.languageLabel} · ${sym.file}`,
            documentation: { value: formatPolyglotHover(sym) },
            sortText: `1_${sym.name}`,
            range,
          });
        }
      }

      return { suggestions };
    },
  });

  monaco.languages.registerSignatureHelpProvider('dew', {
    signatureHelpTriggerCharacters: ['(', ','],
    provideSignatureHelp(model, position) {
      if (!dewEngine) return null;
      const view = buildDewWorkspaceView(model);
      const res = dewEngine.query_signature_help(view.source, view.starts, view.ends, {
        file_idx: view.targetIdx,
        line: position.lineNumber - 1,
        col: position.column - 1,
      });
      if (!res.found) return null;
      const name = sliceBytes(view.sourceBytes, res.name_start, res.name_end);
      const sigSlice = sliceBytes(view.sourceBytes, res.sig_start, res.sig_end);
      const builtinSig = !sigSlice && name ? getBuiltinSignature(dewEngine, name) : { label: '', doc: '' };
      let label = sigSlice || builtinSig.label;
      let doc = builtinSig.doc;
      if (res.decl_file === view.stubFileIdx && name) {
        const foreign = findForeignSymbolForDew(name, pathFromModelUri(model.uri));
        if (foreign) {
          label = foreign.signature;
          doc = foreign.doc || `${foreign.languageLabel} · ${foreign.file}:${foreign.line}`;
        }
      }
      if (!label) return null;
      const params = splitSignatureParams(dewEngine, label);
      return {
        value: {
          signatures: [
            {
              label,
              documentation: doc ? { value: doc } : undefined,
              parameters: params.map((p) => ({ label: p })),
            },
          ],
          activeSignature: 0,
          activeParameter: Math.min(res.active_param, Math.max(0, params.length - 1)),
        },
        dispose() {},
      };
    },
  });

  monaco.languages.registerDefinitionProvider('dew', {
    provideDefinition(model, position) {
      const currentPath = pathFromModelUri(model.uri);
      if (dewEngine) {
        const view = buildDewWorkspaceView(model);
        const res = dewEngine.query_definition(view.source, view.starts, view.ends, {
          file_idx: view.targetIdx,
          line: position.lineNumber - 1,
          col: position.column - 1,
        });
        if (res.found) {
          if (res.file_idx === view.preludeFileIdx) return null;
          const targetModel = view.models[res.file_idx];
          if (targetModel) {
            return {
              uri: targetModel.uri,
              range: toMonacoRange(res.start_line, res.start_col, res.end_line, res.end_col),
            };
          }
        }
      }
      // Cross-language Go to Definition fallback (Dew -> C/Rust/Zig/Lean/K1)
      const word = model.getWordAtPosition(position);
      if (!word || !activeRegistry) return null;
      const foreign = findForeignSymbolForDew(word.word, currentPath);
      if (!foreign) return null;
      const targetModel = activeRegistry.getModels().get(foreign.file);
      if (!targetModel) return null;
      return {
        uri: targetModel.uri,
        range: {
          startLineNumber: foreign.line,
          startColumn: foreign.col,
          endLineNumber: foreign.line,
          endColumn: foreign.endCol,
        },
      };
    },
  });

  monaco.languages.registerTypeDefinitionProvider('dew', {
    provideTypeDefinition(model, position) {
      const currentPath = pathFromModelUri(model.uri);
      if (dewEngine) {
        const view = buildDewWorkspaceView(model);
        const res = dewEngine.query_type_definition(view.source, view.starts, view.ends, {
          file_idx: view.targetIdx,
          line: position.lineNumber - 1,
          col: position.column - 1,
        });
        if (res.found) {
          const targetModel = view.models[res.file_idx];
          if (targetModel) {
            return {
              uri: targetModel.uri,
              range: toMonacoRange(res.start_line, res.start_col, res.end_line, res.end_col),
            };
          }
          if (res.file_idx === view.stubFileIdx && activeRegistry) {
            const word = model.getWordAtPosition(position);
            const foreign = word ? findForeignSymbolForDew(word.word, currentPath) : null;
            const fm = foreign ? activeRegistry.getModels().get(foreign.file) : null;
            if (foreign && fm) {
              return {
                uri: fm.uri,
                range: {
                  startLineNumber: foreign.line,
                  startColumn: foreign.col,
                  endLineNumber: foreign.line,
                  endColumn: foreign.endCol,
                },
              };
            }
          }
        }
      }
      return null;
    },
  });

  monaco.languages.registerReferenceProvider('dew', {
    provideReferences(model, position, context) {
      if (!dewEngine) return [];
      const view = buildDewWorkspaceView(model);
      const raw = dewEngine.query_references(
        view.source,
        view.starts,
        view.ends,
        { file_idx: view.targetIdx, line: position.lineNumber - 1, col: position.column - 1 },
        context.includeDeclaration,
      );
      const locs: monaco.languages.Location[] = [];
      for (let i = 0; i + 4 < raw.length; i += 5) {
        const targetModel = view.models[raw[i]];
        if (!targetModel) continue;
        locs.push({
          uri: targetModel.uri,
          range: toMonacoRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
        });
      }
      return locs;
    },
  });

  monaco.languages.registerDocumentHighlightProvider('dew', {
    provideDocumentHighlights(model, position) {
      if (!dewEngine) return [];
      const view = buildDewWorkspaceView(model);
      const raw = dewEngine.query_document_highlights(view.source, view.starts, view.ends, {
        file_idx: view.targetIdx,
        line: position.lineNumber - 1,
        col: position.column - 1,
      });
      const out: monaco.languages.DocumentHighlight[] = [];
      for (let i = 0; i + 4 < raw.length; i += 5) {
        out.push({
          range: toMonacoRange(raw[i], raw[i + 1], raw[i + 2], raw[i + 3]),
          kind:
            raw[i + 4] === 3
              ? monaco.languages.DocumentHighlightKind.Write
              : monaco.languages.DocumentHighlightKind.Read,
        });
      }
      return out;
    },
  });

  monaco.languages.registerFoldingRangeProvider('dew', {
    provideFoldingRanges(model) {
      if (!dewEngine) return [];
      const view = buildDewWorkspaceView(model);
      const raw = dewEngine.query_folding_ranges(view.source, view.starts, view.ends, view.targetIdx);
      const out: monaco.languages.FoldingRange[] = [];
      for (let i = 0; i + 2 < raw.length; i += 3) {
        out.push({
          start: raw[i] + 1,
          end: raw[i + 1] + 1,
          kind: raw[i + 2] === 1 ? monaco.languages.FoldingRangeKind.Comment : monaco.languages.FoldingRangeKind.Region,
        });
      }
      return out;
    },
  });

  monaco.languages.registerDocumentSymbolProvider('dew', {
    provideDocumentSymbols(model) {
      if (!dewEngine) return [];
      const view = buildDewWorkspaceView(model);
      const bundle = getFileBundle(view);
      const raw = bundle ? bundle.symRaw : dewEngine.query_document_symbols(view.source, view.starts, view.ends, view.targetIdx);
      const out: monaco.languages.DocumentSymbol[] = [];
      for (let i = 0; i + 11 < raw.length; i += 12) {
        const kind = raw[i];
        const name = sliceBytes(view.sourceBytes, raw[i + 2], raw[i + 3]) || '<unnamed>';
        out.push({
          name,
          detail: '',
          kind: declKindToSymbolKind(kind),
          tags: [],
          range: toMonacoRange(raw[i + 4], raw[i + 5], raw[i + 6], raw[i + 7]),
          selectionRange: toMonacoRange(raw[i + 8], raw[i + 9], raw[i + 10], raw[i + 11]),
          children: [],
        });
      }
      return out;
    },
  });

  monaco.languages.registerInlayHintsProvider('dew', {
    provideInlayHints(model, range) {
      if (!dewEngine) return { hints: [], dispose() {} };
      const view = buildDewWorkspaceView(model);
      const raw = dewEngine.query_inlay_hints(view.source, view.starts, view.ends, {
        file_idx: view.targetIdx,
        line: range.startLineNumber - 1,
        col: range.endLineNumber - 1,
      });
      const hints: monaco.languages.InlayHint[] = [];
      for (let i = 0; i + 4 < raw.length; i += 5) {
        const line = raw[i];
        const col = raw[i + 1];
        const kind = raw[i + 2];
        const text = sliceBytes(view.sourceBytes, raw[i + 3], raw[i + 4]);
        if (!text) continue;
        hints.push({
          position: { lineNumber: line + 1, column: col + 1 },
          label: kind === 1 ? `: ${text}` : `${text}:`,
          kind: kind === 1 ? monaco.languages.InlayHintKind.Type : monaco.languages.InlayHintKind.Parameter,
          paddingLeft: kind === 1,
          paddingRight: kind === 2,
        });
      }
      return { hints, dispose() {} };
    },
  });

  monaco.languages.registerRenameProvider('dew', {
    resolveRenameLocation(model, position) {
      if (!dewEngine) return { range: new monaco.Range(1, 1, 1, 1), text: '', rejectReason: 'Language service loading' };
      const view = buildDewWorkspaceView(model);
      const def = dewEngine.query_definition(view.source, view.starts, view.ends, {
        file_idx: view.targetIdx,
        line: position.lineNumber - 1,
        col: position.column - 1,
      });
      if (def.found && (def.file_idx === view.stubFileIdx || def.file_idx === view.preludeFileIdx)) {
        return {
          range: new monaco.Range(1, 1, 1, 1),
          text: '',
          rejectReason:
            def.file_idx === view.stubFileIdx
              ? 'Cross-language rename is not supported for foreign symbols'
              : 'Built-in prelude helpers cannot be renamed',
        };
      }
      const raw = dewEngine.query_rename(
        view.source,
        view.starts,
        view.ends,
        { file_idx: view.targetIdx, line: position.lineNumber - 1, col: position.column - 1 },
        '',
      );
      if (raw.length < 6 || raw[0] !== 10 || raw[1] !== view.targetIdx) {
        return { range: new monaco.Range(1, 1, 1, 1), text: '', rejectReason: 'Symbol cannot be renamed' };
      }
      const range = toMonacoRange(raw[2], raw[3], raw[4], raw[5]);
      return { range, text: model.getValueInRange(range) };
    },
    provideRenameEdits(model, position, newName) {
      if (!dewEngine) return { edits: [] };
      const view = buildDewWorkspaceView(model);
      const raw = dewEngine.query_rename(
        view.source,
        view.starts,
        view.ends,
        { file_idx: view.targetIdx, line: position.lineNumber - 1, col: position.column - 1 },
        newName,
      );
      if (raw.length === 0 || raw[0] !== 0) {
        return { edits: [], rejectReason: getRenameErrorMessage(dewEngine, raw[0] ?? 1, newName) };
      }
      const edits: monaco.languages.IWorkspaceTextEdit[] = [];
      for (let i = 1; i + 4 < raw.length; i += 5) {
        const targetModel = view.models[raw[i]];
        if (!targetModel) continue;
        edits.push({
          resource: targetModel.uri,
          textEdit: {
            range: toMonacoRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
            text: newName,
          },
          versionId: targetModel.getVersionId(),
        });
      }
      return { edits };
    },
  });

  monaco.languages.registerDocumentFormattingEditProvider('dew', {
    provideDocumentFormattingEdits(model, options) {
      if (!dewEngine) return [];
      const source = model.getValue();
      const indent = Math.max(1, Math.min(8, options.tabSize || 4));
      const ops = dewEngine.format_plan(source, indent);
      const formatted = applyFormatPlan(source, ops);
      if (formatted === source) return [];
      return [{ range: model.getFullModelRange(), text: formatted }];
    },
  });

  monaco.languages.registerCodeActionProvider('dew', {
    provideCodeActions(model, _range, context) {
      if (!dewEngine) return { actions: [], dispose() {} };
      const actions: monaco.languages.CodeAction[] = [];
      const lineCount = model.getLineCount();
      for (const marker of context.markers) {
        const code = typeof marker.code === 'string' ? marker.code : marker.code?.value;
        if (!code) continue;
        const lineText =
          marker.startLineNumber >= 1 && marker.startLineNumber <= lineCount
            ? model.getLineContent(marker.startLineNumber)
            : '';
        const fix = getCodeActionForDiagnostic(dewEngine, lineText, lineCount, code, {
          start: { line: marker.startLineNumber - 1, character: marker.startColumn - 1 },
          end: { line: marker.endLineNumber - 1, character: marker.endColumn - 1 },
        });
        if (!fix) continue;
        actions.push({
          title: fix.title,
          kind: 'quickfix',
          isPreferred: fix.preferred,
          diagnostics: [marker],
          edit: {
            edits: [
              {
                resource: model.uri,
                textEdit: {
                  range: toMonacoRange(
                    fix.range.start.line,
                    fix.range.start.character,
                    fix.range.end.line,
                    fix.range.end.character,
                  ),
                  text: fix.newText,
                },
                versionId: model.getVersionId(),
              },
            ],
          },
        });
      }
      return { actions, dispose() {} };
    },
  });

  registerExtraLanguages();
}

export interface DiagnosticEntry {
  severity: 'error' | 'warning';
  code?: string;
  source: 'dew-lsp' | 'dewdrop';
  file: string;
  message: string;
  line: number; // 1-based
  col: number; // 1-based
}

export interface DiagnosticsSummary {
  errors: number;
  warnings: number;
  lines: number;
  items: DiagnosticEntry[];
  countsByFile: Record<string, { errors: number; warnings: number }>;
}

export interface DewMonacoController {
  editor: monaco.editor.IStandaloneCodeEditor;
  getActiveFile(): string;
  getFiles(): Record<string, string>;
  getFileList(): string[];
  getValue(): string;
  setValue(code: string): void;
  setWorkspaceFiles(files: Record<string, string>, activeFile: string): void;
  openFile(path: string): boolean;
  createFile(path: string, initialContent?: string): boolean;
  renameFile(oldPath: string, newPath: string): boolean;
  deleteFile(path: string): boolean;
  formatDocument(): Promise<boolean>;
  setCompilerDiagnostics(diagnostics: CompilerDiagnostic[]): void;
  refreshDiagnostics(): DiagnosticEntry[];
  getAllDiagnostics(): DiagnosticEntry[];
  revealPosition(line: number, col: number): void;
  revealFilePosition(file: string, line: number, col: number): void;
}

const TOUCH_TAP_MAX_MOVE_PX = 10;
const TOUCH_TAP_MAX_DURATION_MS = 500;

function getFoldStateAtLine(
  model: monaco.editor.ITextModel,
  lineNumber: number,
): 'collapsed' | 'expanded' | null {
  const decorations = model.getLineDecorations(lineNumber);
  if (!decorations) return null;
  let isExpanded = false;
  for (const dec of decorations) {
    if (dec.range.startLineNumber !== lineNumber) continue;
    const opts = dec.options;
    const firstLineClass = opts.firstLineDecorationClassName ?? '';
    if (
      opts.afterContentClassName === 'inline-folded' ||
      firstLineClass.includes('folding-collapsed') ||
      firstLineClass.includes('folding-manual-collapsed')
    ) {
      return 'collapsed';
    }
    if (
      firstLineClass.includes('folding-expanded') ||
      firstLineClass.includes('folding-manual-expanded')
    ) {
      isExpanded = true;
    }
  }
  return isExpanded ? 'expanded' : null;
}

function resolveTouchFoldAction(
  editor: monaco.editor.IStandaloneCodeEditor,
  clientX: number,
  clientY: number,
): { lineNumber: number; action: 'fold' | 'unfold' } | null {
  const model = editor.getModel();
  if (!model) return null;
  const target = editor.getTargetAtClientPoint(clientX, clientY);
  if (!target) return null;

  const lineNumber = target.range?.startLineNumber ?? target.position?.lineNumber;
  if (!lineNumber || lineNumber < 1 || lineNumber > model.getLineCount()) return null;

  const state = getFoldStateAtLine(model, lineNumber);
  if (!state) return null;

  if (target.type === monaco.editor.MouseTargetType.GUTTER_LINE_DECORATIONS) {
    return { lineNumber, action: state === 'collapsed' ? 'unfold' : 'fold' };
  }

  if (state === 'collapsed') {
    if (target.type === monaco.editor.MouseTargetType.CONTENT_EMPTY) {
      const detail = target.detail as { isAfterLines?: boolean } | null | undefined;
      if (!detail?.isAfterLines) {
        return { lineNumber, action: 'unfold' };
      }
    } else if (target.type === monaco.editor.MouseTargetType.CONTENT_TEXT) {
      const maxCol = model.getLineMaxColumn(lineNumber);
      const col = target.range?.startColumn ?? target.position?.column ?? 0;
      if (col >= maxCol) {
        return { lineNumber, action: 'unfold' };
      }
    }
  }

  return null;
}

function installTouchFoldingHandler(
  container: HTMLElement,
  editor: monaco.editor.IStandaloneCodeEditor,
): void {
  type ActiveTap = { id: number; x: number; y: number; time: number; moved: boolean };
  let activePointer: ActiveTap | null = null;
  let activeTouch: ActiveTap | null = null;
  let suppressPairUntil = 0;
  let suppressGestureTapUntil = 0;

  const triggerFold = (lineNumber: number, action: 'fold' | 'unfold') => {
    editor.trigger('mobile-touch-fold', action === 'unfold' ? 'editor.unfold' : 'editor.fold', {
      selectionLines: [lineNumber - 1],
      levels: 1,
    });
  };

  const onPointerDown = (e: PointerEvent) => {
    if (e.pointerType !== 'touch') return;
    suppressPairUntil = 0;
    suppressGestureTapUntil = 0;
    if (!e.isPrimary || activePointer !== null) {
      activePointer = null;
      return;
    }
    activePointer = { id: e.pointerId, x: e.clientX, y: e.clientY, time: Date.now(), moved: false };
  };

  const onPointerMove = (e: PointerEvent) => {
    if (e.pointerType !== 'touch' || !activePointer || activePointer.id !== e.pointerId) return;
    if (Math.hypot(e.clientX - activePointer.x, e.clientY - activePointer.y) > TOUCH_TAP_MAX_MOVE_PX) {
      activePointer.moved = true;
    }
  };

  const onPointerCancel = (e: PointerEvent) => {
    if (e.pointerType !== 'touch') return;
    activePointer = null;
  };

  const onPointerUp = (e: PointerEvent) => {
    if (e.pointerType !== 'touch') return;
    const tap = activePointer;
    activePointer = null;

    if (Date.now() <= suppressPairUntil) {
      suppressPairUntil = 0;
      e.stopPropagation();
      return;
    }
    if (!tap || tap.id !== e.pointerId || tap.moved || Date.now() - tap.time >= TOUCH_TAP_MAX_DURATION_MS) {
      return;
    }

    const match = resolveTouchFoldAction(editor, e.clientX, e.clientY);
    if (!match) return;

    const until = Date.now() + 250;
    suppressPairUntil = until;
    suppressGestureTapUntil = until;
    e.stopPropagation();
    triggerFold(match.lineNumber, match.action);
  };

  const onTouchStart = (e: TouchEvent) => {
    suppressPairUntil = 0;
    suppressGestureTapUntil = 0;
    if (e.touches.length !== 1) {
      activeTouch = null;
      return;
    }
    const t = e.touches[0];
    activeTouch = { id: t.identifier, x: t.clientX, y: t.clientY, time: Date.now(), moved: false };
  };

  const onTouchMove = (e: TouchEvent) => {
    if (!activeTouch) return;
    if (e.touches.length !== 1) {
      activeTouch.moved = true;
      return;
    }
    const t = e.touches[0];
    if (
      t.identifier !== activeTouch.id ||
      Math.hypot(t.clientX - activeTouch.x, t.clientY - activeTouch.y) > TOUCH_TAP_MAX_MOVE_PX
    ) {
      activeTouch.moved = true;
    }
  };

  const onTouchCancel = () => {
    activeTouch = null;
  };

  const onTouchEnd = (e: TouchEvent) => {
    const tap = activeTouch;
    activeTouch = null;

    if (Date.now() <= suppressPairUntil) {
      suppressPairUntil = 0;
      e.preventDefault();
      return;
    }
    if (!tap || tap.moved || Date.now() - tap.time >= TOUCH_TAP_MAX_DURATION_MS) {
      return;
    }

    let ended: Touch | null = null;
    for (let i = 0; i < e.changedTouches.length; i += 1) {
      if (e.changedTouches[i].identifier === tap.id) {
        ended = e.changedTouches[i];
        break;
      }
    }
    if (!ended) return;

    const match = resolveTouchFoldAction(editor, ended.clientX, ended.clientY);
    if (!match) return;

    const until = Date.now() + 250;
    suppressPairUntil = until;
    suppressGestureTapUntil = until;
    e.preventDefault();
    triggerFold(match.lineNumber, match.action);
  };

  const onGestureTap = (e: Event) => {
    if (Date.now() <= suppressGestureTapUntil) {
      suppressGestureTapUntil = 0;
      e.stopPropagation();
    }
  };

  container.addEventListener('pointerdown', onPointerDown, true);
  container.addEventListener('pointermove', onPointerMove, true);
  container.addEventListener('pointercancel', onPointerCancel, true);
  container.addEventListener('pointerup', onPointerUp, true);
  container.addEventListener('touchstart', onTouchStart, { capture: true, passive: true });
  container.addEventListener('touchmove', onTouchMove, { capture: true, passive: true });
  container.addEventListener('touchcancel', onTouchCancel, true);
  container.addEventListener('touchend', onTouchEnd, { capture: true, passive: false });
  container.addEventListener('-monaco-gesturetap', onGestureTap, true);

  editor.onDidDispose(() => {
    container.removeEventListener('pointerdown', onPointerDown, true);
    container.removeEventListener('pointermove', onPointerMove, true);
    container.removeEventListener('pointercancel', onPointerCancel, true);
    container.removeEventListener('pointerup', onPointerUp, true);
    container.removeEventListener('touchstart', onTouchStart, true);
    container.removeEventListener('touchmove', onTouchMove, true);
    container.removeEventListener('touchcancel', onTouchCancel, true);
    container.removeEventListener('touchend', onTouchEnd, true);
    container.removeEventListener('-monaco-gesturetap', onGestureTap, true);
  });
}

export async function mountDewMonaco(options: {
  container: HTMLElement;
  initialFiles: Record<string, string>;
  initialActiveFile: string;
  onRunShortcut: () => void;
  onFormatShortcut?: () => void;
  onActiveFileChange?: (path: string) => void;
  onFilesChange?: (files: Record<string, string>, activeFile: string) => void;
  onContentEdit?: (path: string) => void;
  onDiagnosticsChange?: (info: DiagnosticsSummary) => void;
  onLspReady?: () => void;
}): Promise<DewMonacoController> {
  registerAllLanguagesOnce();

  const currentTheme = () =>
    document.documentElement.classList.contains('dark') ? 'dewdrop-dark' : 'dewdrop-light';

  const models = new Map<string, monaco.editor.ITextModel>();
  const modelListeners = new Map<string, monaco.IDisposable>();
  const viewStates = new Map<string, monaco.editor.ICodeEditorViewState | null>();
  let activeFile = normalizeWorkspacePath(options.initialActiveFile);

  let lspItems: DiagnosticEntry[] = [];
  let compilerItems: DiagnosticEntry[] = [];
  let diagTimer: ReturnType<typeof setTimeout> | null = null;

  const editor = monaco.editor.create(options.container, {
    theme: currentTheme(),
    automaticLayout: true,
    fontFamily: '"Fira Code", ui-monospace, SFMono-Regular, Menlo, monospace',
    fontSize: 13,
    lineHeight: 21,
    tabSize: 4,
    insertSpaces: true,
    minimap: { enabled: false },
    scrollBeyondLastLine: false,
    renderLineHighlight: 'line',
    padding: { top: 12, bottom: 12 },
    smoothScrolling: true,
    cursorSmoothCaretAnimation: 'off',
    bracketPairColorization: { enabled: false },
    'semanticHighlighting.enabled': true,
    inlayHints: { enabled: 'on' },
    quickSuggestions: { other: true, comments: false, strings: false },
    suggestOnTriggerCharacters: true,
    parameterHints: { enabled: true },
    folding: true,
    unfoldOnClickAfterEndOfLine: true,
    wordWrap: 'off',
  });

  installTouchFoldingHandler(options.container, editor);

  const themeObserver = new MutationObserver(() => {
    monaco.editor.setTheme(currentTheme());
  });
  themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });

  editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => {
    options.onRunShortcut();
  });

  editor.addCommand(monaco.KeyMod.Shift | monaco.KeyMod.Alt | monaco.KeyCode.KeyF, () => {
    if (options.onFormatShortcut) {
      options.onFormatShortcut();
    } else {
      editor.getAction('editor.action.formatDocument')?.run();
    }
  });

  function emitDiagnostics() {
    const items = [...lspItems, ...compilerItems];
    let errors = 0;
    let warnings = 0;
    const countsByFile: Record<string, { errors: number; warnings: number }> = {};
    for (const d of items) {
      const bucket = countsByFile[d.file] ?? (countsByFile[d.file] = { errors: 0, warnings: 0 });
      if (d.severity === 'warning') {
        warnings += 1;
        bucket.warnings += 1;
      } else {
        errors += 1;
        bucket.errors += 1;
      }
    }
    const activeModel = models.get(activeFile);
    options.onDiagnosticsChange?.({
      errors,
      warnings,
      lines: activeModel ? activeModel.getLineCount() : 0,
      items,
      countsByFile,
    });
  }

  function refreshDiagnostics(): DiagnosticEntry[] {
    if (!dewEngine) {
      emitDiagnostics();
      return [];
    }
    const nextLsp: DiagnosticEntry[] = [];
    // Compute diagnostics for every Dew file in the workspace
    const hasForeignFiles = Array.from(models.keys()).some((p) => detectFileLanguage(p).id !== 'dew');
    for (const [path, model] of models.entries()) {
      if (model.getLanguageId() !== 'dew') {
        monaco.editor.setModelMarkers(model, 'dew-lsp', []);
        continue;
      }
      const view = buildDewWorkspaceView(model);
      const bundle = getFileBundle(view);
      const raw = bundle
        ? bundle.diagRaw
        : dewEngine.analyze_diagnostics_file(view.source, view.starts, view.ends, view.targetIdx);

      const markers: monaco.editor.IMarkerData[] = [];
      for (let i = 0; i + 6 < raw.length; i += 7) {
        const [codeStr, message] = getDiagnosticMeta(dewEngine, raw[i + 6]);
        // In polyglot projects, if `dew-language.wasm` still flags an unresolved
        // identifier that is declared in a sibling `.rs`/`.c`/`.h`/`.zig`/`.lean`/`.k1`
        // file, defer checking of that symbol to `dewdrop.wasm` rather than showing
        // false-positive red squigglies.
        if (hasForeignFiles && (codeStr === 'E011' || /unresolved/i.test(message))) {
          const lineNum = raw[i + 1] + 1;
          const colNum = raw[i + 2] + 1;
          const word = lineNum <= model.getLineCount()
            ? model.getWordAtPosition({ lineNumber: lineNum, column: colNum })
            : null;
          if (word && findForeignSymbolForDew(word.word, path)) {
            continue;
          }
        }
        const sev = raw[i + 5];
        const isWarn = sev === 2;
        const monacoSev = isWarn ? monaco.MarkerSeverity.Warning : monaco.MarkerSeverity.Error;
        const startLine = raw[i + 1] + 1;
        const startCol = raw[i + 2] + 1;
        const endLine = raw[i + 3] + 1;
        const endCol = Math.max(raw[i + 4] + 1, startCol + 1);
        markers.push({
          severity: monacoSev,
          code: codeStr,
          source: 'dew-lsp',
          message,
          startLineNumber: startLine,
          startColumn: startCol,
          endLineNumber: endLine,
          endColumn: endCol,
        });
        nextLsp.push({
          severity: isWarn ? 'warning' : 'error',
          code: codeStr,
          source: 'dew-lsp',
          file: path,
          message,
          line: startLine,
          col: startCol,
        });
      }
      monaco.editor.setModelMarkers(model, 'dew-lsp', markers);
    }
    lspItems = nextLsp;
    emitDiagnostics();
    return nextLsp;
  }

  function setCompilerDiagnostics(diagnostics: CompilerDiagnostic[]) {
    const markersByPath = new Map<string, monaco.editor.IMarkerData[]>();
    for (const path of models.keys()) {
      markersByPath.set(path, []);
    }

    const nextComp: DiagnosticEntry[] = [];
    for (const d of diagnostics) {
      const rawFile = normalizeWorkspacePath(d.file || '');
      const isSynthetic = rawFile.startsWith('__') || rawFile.startsWith('<');
      let targetPath = rawFile;
      if (!isSynthetic && (!targetPath || !models.has(targetPath))) {
        const base = targetPath.split('/').pop() || '';
        const matches = Array.from(models.keys()).filter((p) => p === targetPath || p.endsWith(`/${base}`) || p === base);
        targetPath = matches.length === 1 ? matches[0] : (matches.includes(activeFile) ? activeFile : matches[0] ?? activeFile);
      }
      const model = !isSynthetic ? models.get(targetPath) : undefined;
      const line = Math.max(1, d.line + 1);
      const col = Math.max(1, d.col + 1);

      if (model) {
        const clampedLine = Math.min(line, model.getLineCount());
        const maxCol = model.getLineMaxColumn(clampedLine);
        markersByPath.get(targetPath)!.push({
          severity: d.severity === 'warning' ? monaco.MarkerSeverity.Warning : monaco.MarkerSeverity.Error,
          source: 'dewdrop',
          message: d.message,
          startLineNumber: clampedLine,
          startColumn: Math.min(col, maxCol),
          endLineNumber: clampedLine,
          endColumn: Math.min(Math.max(col + 1, col), maxCol),
        });
      }
      nextComp.push({
        severity: d.severity,
        source: 'dewdrop',
        file: targetPath || activeFile,
        message: d.message,
        line,
        col,
      });
    }

    for (const [path, list] of markersByPath.entries()) {
      const m = models.get(path);
      if (m) monaco.editor.setModelMarkers(m, 'dewdrop', list);
    }
    compilerItems = nextComp;
    emitDiagnostics();
  }

  function attachModel(path: string, content: string): monaco.editor.ITextModel {
    const norm = normalizeWorkspacePath(path);
    const uri = modelUriForPath(norm);
    const langId = detectFileLanguage(norm).monacoId;
    const existing = monaco.editor.getModel(uri);
    if (existing) existing.dispose();

    const model = monaco.editor.createModel(content, langId, uri);
    models.set(norm, model);

    const disposable = model.onDidChangeContent(() => {
      invalidateLspCaches();
      options.onContentEdit?.(norm);
      if (diagTimer) clearTimeout(diagTimer);
      diagTimer = setTimeout(() => {
        refreshDiagnostics();
      }, 140);
    });
    modelListeners.set(norm, disposable);
    return model;
  }

  function disposeModel(path: string) {
    const norm = normalizeWorkspacePath(path);
    modelListeners.get(norm)?.dispose();
    modelListeners.delete(norm);
    const m = models.get(norm);
    if (m) {
      monaco.editor.setModelMarkers(m, 'dew-lsp', []);
      monaco.editor.setModelMarkers(m, 'dewdrop', []);
      m.dispose();
    }
    models.delete(norm);
    viewStates.delete(norm);
  }

  function getFiles(): Record<string, string> {
    const out: Record<string, string> = {};
    for (const [path, m] of models.entries()) {
      out[path] = m.getValue();
    }
    return out;
  }

  function openFile(path: string): boolean {
    const norm = normalizeWorkspacePath(path);
    const nextModel = models.get(norm);
    if (!nextModel) return false;
    if (activeFile && models.has(activeFile) && editor.getModel() === models.get(activeFile)) {
      viewStates.set(activeFile, editor.saveViewState());
    }
    activeFile = norm;
    editor.setModel(nextModel);
    const saved = viewStates.get(norm);
    if (saved) editor.restoreViewState(saved);
    editor.focus();
    emitDiagnostics();
    options.onActiveFileChange?.(norm);
    return true;
  }

  function revealFilePosition(file: string, line: number, col: number) {
    const norm = normalizeWorkspacePath(file);
    if (norm && models.has(norm) && norm !== activeFile) {
      openFile(norm);
    }
    const model = models.get(activeFile);
    if (!model) return;
    const safeLine = Math.max(1, Math.min(line, model.getLineCount()));
    const safeCol = Math.max(1, Math.min(col, model.getLineMaxColumn(safeLine)));
    editor.revealPositionInCenter({ lineNumber: safeLine, column: safeCol });
    editor.setPosition({ lineNumber: safeLine, column: safeCol });
    editor.focus();
  }

  function setWorkspaceFiles(files: Record<string, string>, nextActive: string) {
    if (diagTimer) {
      clearTimeout(diagTimer);
      diagTimer = null;
    }
    for (const existingPath of Array.from(models.keys())) {
      disposeModel(existingPath);
    }
    invalidateLspCaches();
    compilerItems = [];
    lspItems = [];

    const entries = Object.entries(files);
    if (entries.length === 0) {
      attachModel('main.dew', 'pub fn main() -> U32 {\n    0\n}\n');
      activeFile = 'main.dew';
    } else {
      for (const [p, content] of entries) {
        attachModel(p, content);
      }
      const normActive = normalizeWorkspacePath(nextActive);
      activeFile = models.has(normActive) ? normActive : normalizeWorkspacePath(entries[0][0]);
    }

    const activeModel = models.get(activeFile)!;
    editor.setModel(activeModel);
    refreshDiagnostics();
    options.onFilesChange?.(getFiles(), activeFile);
    options.onActiveFileChange?.(activeFile);
  }

  function createFile(path: string, initialContent = ''): boolean {
    const norm = normalizeWorkspacePath(path);
    if (!norm || models.has(norm)) return false;
    if (diagTimer) {
      clearTimeout(diagTimer);
      diagTimer = null;
    }
    attachModel(norm, initialContent);
    invalidateLspCaches();
    openFile(norm);
    options.onFilesChange?.(getFiles(), activeFile);
    refreshDiagnostics();
    return true;
  }

  function renameFile(oldPath: string, newPath: string): boolean {
    const oldNorm = normalizeWorkspacePath(oldPath);
    const newNorm = normalizeWorkspacePath(newPath);
    if (!oldNorm || !newNorm || oldNorm === newNorm || !models.has(oldNorm) || models.has(newNorm)) {
      return false;
    }
    if (diagTimer) {
      clearTimeout(diagTimer);
      diagTimer = null;
    }
    const content = models.get(oldNorm)!.getValue();
    const wasActive = activeFile === oldNorm;
    disposeModel(oldNorm);
    attachModel(newNorm, content);
    invalidateLspCaches();
    // Remap any existing compiler diagnostics from oldNorm -> newNorm and reapply markers
    if (compilerItems.some((d) => d.file === oldNorm)) {
      const remapped: CompilerDiagnostic[] = compilerItems.map((d) => ({
        severity: d.severity,
        message: d.message,
        file: d.file === oldNorm ? newNorm : d.file,
        line: d.line - 1,
        col: d.col - 1,
      }));
      setCompilerDiagnostics(remapped);
    }
    if (wasActive) {
      openFile(newNorm);
    }
    options.onFilesChange?.(getFiles(), activeFile);
    refreshDiagnostics();
    return true;
  }

  function deleteFile(path: string): boolean {
    const norm = normalizeWorkspacePath(path);
    if (!models.has(norm) || models.size <= 1) return false;
    if (diagTimer) {
      clearTimeout(diagTimer);
      diagTimer = null;
    }
    const wasActive = activeFile === norm;
    disposeModel(norm);
    invalidateLspCaches();
    compilerItems = compilerItems.filter((d) => d.file !== norm);
    if (wasActive) {
      const nextFirst = Array.from(models.keys())[0];
      openFile(nextFirst);
    }
    options.onFilesChange?.(getFiles(), activeFile);
    refreshDiagnostics();
    return true;
  }

  activeRegistry = {
    getModels: () => models,
    getWorkspaceFiles: getFiles,
    openFileAt(path, range) {
      openFile(path);
      if (range) {
        revealFilePosition(path, range.startLineNumber, range.startColumn);
      }
    },
  };

  setWorkspaceFiles(options.initialFiles, options.initialActiveFile);

  // Load dew-language.wasm in background and wire semantic tokens + live diagnostics
  loadLanguageEngine()
    .then((engine) => {
      dewEngine = engine;
      if (!semanticTokensRegistered) {
        semanticTokensRegistered = true;
        const legend = getSemanticTokenLegend(engine);
        monaco.languages.registerDocumentSemanticTokensProvider('dew', {
          getLegend: () => legend,
          provideDocumentSemanticTokens(m) {
            if (!dewEngine) return null;
            const view = buildDewWorkspaceView(m);
            const bundle = getFileBundle(view);
            const raw = bundle
              ? bundle.semRaw
              : dewEngine.query_semantic_tokens(view.source, view.starts, view.ends, view.targetIdx);
            return { data: Uint32Array.from(raw) };
          },
          releaseDocumentSemanticTokens() {},
        });
      }
      invalidateLspCaches();
      refreshDiagnostics();
      const cur = models.get(activeFile);
      if (cur && cur.getLanguageId() === 'dew') {
        editor.setModel(cur);
      }
      options.onLspReady?.();
    })
    .catch((err) => {
      console.warn('[dew-lsp] failed to initialize dew-language.wasm:', err);
    });

  return {
    editor,
    getActiveFile: () => activeFile,
    getFiles,
    getFileList: () => Array.from(models.keys()).sort(),
    getValue: () => models.get(activeFile)?.getValue() ?? '',
    setValue(code: string) {
      const m = models.get(activeFile);
      if (!m) return;
      if (m.getValue() !== code) {
        m.setValue(code);
      }
      refreshDiagnostics();
    },
    setWorkspaceFiles,
    openFile,
    createFile,
    renameFile,
    deleteFile,
    async formatDocument() {
      const m = models.get(activeFile);
      if (!m || m.getLanguageId() !== 'dew') return false;
      const engine = dewEngine ?? (await loadLanguageEngine());
      dewEngine = engine;
      const source = m.getValue();
      const ops = engine.format_plan(source, 4);
      const formatted = applyFormatPlan(source, ops);
      if (formatted === source) return false;
      editor.pushUndoStop();
      editor.executeEdits('dew-fmt', [
        {
          range: m.getFullModelRange(),
          text: formatted,
        },
      ]);
      editor.pushUndoStop();
      refreshDiagnostics();
      return true;
    },
    setCompilerDiagnostics,
    refreshDiagnostics,
    getAllDiagnostics: () => [...lspItems, ...compilerItems],
    revealPosition(line: number, col: number) {
      revealFilePosition(activeFile, line, col);
    },
    revealFilePosition,
  };
}
