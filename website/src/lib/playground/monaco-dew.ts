/**
 * Monaco Editor integration backed directly by Dewdrop's WebAssembly
 * language service (`dew-language.wasm`) and Dewdrop design-system themes.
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

// Configure Monaco's minimal base web worker so Vite bundles cleanly with zero 404s.
(globalThis as unknown as { MonacoEnvironment?: monaco.Environment }).MonacoEnvironment = {
  getWorker() {
    return new EditorWorker();
  },
};

const utf8Enc = new TextEncoder();
const utf8Dec = new TextDecoder('utf-8');

const SEMANTIC_TOKEN_TYPES = [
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

const SEMANTIC_TOKEN_MODIFIERS = ['declaration', 'readonly', 'defaultLibrary', 'modification'];

const DIAGNOSTIC_MESSAGES: Record<number, [string, string]> = {
  1: ['E001', 'Unterminated string literal'],
  2: ['E002', 'Invalid escape sequence in string literal'],
  3: ['E003', 'Invalid numeric literal or suffix'],
  4: ['E004', 'Unterminated block comment /* ... */'],
  5: ['E005', '`import` is not part of Dew; package files share a flat scope and external symbols use `extern`'],
  6: ['E006', 'Unclosed delimiter'],
  7: ['E007', 'Function declaration requires an explicit `-> ReturnType`'],
  8: ['E008', 'Unknown directive; supported: #feature, #locality, #repr, #align, #non_zero, #section'],
  9: ['E009', 'Named fields and variants are separated by newlines or `;`, not `,`'],
  10: ['E010', 'Duplicate top-level declaration name in package'],
  11: ['E011', 'Unresolved identifier'],
  12: ['E012', 'Unknown field or variant on type'],
  13: ['E013', 'Unexpected closing delimiter'],
  14: ['E014', 'Unsupported scalar type'],
  15: ['W001', 'Too many arguments for target; consider using up to 6 parameters'],
  16: ['E015', 'Functions support at most 32 parameters'],
  17: ['E016', 'Constant names must start with an uppercase letter (A-Z)'],
  18: ['E017', '`guard` statements must appear at the top of a function body'],
  19: ['E018', '`guard` statement requires `panic` or `return` after its condition'],
  20: ['E019', '`guard` condition must be pure'],
  21: ['E020', '`guard ... panic` is not allowed in `freestanding;` modules'],
};

const BUILTIN_COMPLETIONS: Record<number, [string, number, string]> = {
  1: ['U8', 25, '8-bit unsigned integer'],
  2: ['I8', 25, '8-bit signed integer'],
  3: ['U16', 25, '16-bit unsigned integer'],
  4: ['I16', 25, '16-bit signed integer'],
  5: ['I32', 25, '32-bit signed integer'],
  6: ['U32', 25, '32-bit unsigned integer'],
  7: ['I64', 25, '64-bit signed integer'],
  8: ['U64', 25, '64-bit unsigned integer'],
  9: ['USize', 25, 'Pointer-sized unsigned integer'],
  10: ['ISize', 25, 'Pointer-sized signed integer'],
  11: ['F32', 25, '32-bit IEEE 754 float'],
  12: ['F64', 25, '64-bit IEEE 754 float'],
  13: ['Bool', 25, 'Boolean (`true` | `false`)'],
  14: ['Unit', 25, 'Empty unit type'],
  15: ['String', 25, 'UTF-8 byte string'],
  16: ['Array', 25, 'Array<T> checked growable array'],
  17: ['Ref', 25, 'Ref<T> generational checked reference'],
  18: ['Option', 13, 'Option<T> (Some | None)'],
  19: ['Result', 13, 'Result<T, E> (Ok | Err)'],
  20: ['V128', 25, '128-bit untyped SIMD vector'],
  26: ['I32x4', 25, '4-lane signed 32-bit SIMD vector'],
  27: ['U32x4', 25, '4-lane unsigned 32-bit SIMD vector'],
  34: ['F32x4', 25, '4-lane IEEE 754 FP32 SIMD vector'],
  35: ['F64x2', 25, '2-lane IEEE 754 FP64 SIMD vector'],
  40: ['assert', 3, 'fn assert(cond: Bool) -> Unit'],
  41: ['black_box', 3, 'fn black_box<T>(value: T) -> T'],
  42: ['u32_pair', 3, 'fn u32_pair(lo: U32, hi: U32) -> U64'],
  43: ['u32_low', 3, 'fn u32_low(v: U64) -> U32'],
  44: ['u32_high', 3, 'fn u32_high(v: U64) -> U32'],
  45: ['u32_from_u8', 3, 'fn u32_from_u8(v: U8) -> U32'],
  46: ['u64_from_u32', 3, 'fn u64_from_u32(v: U32) -> U64'],
  47: ['u32_from_u64_trunc', 3, 'fn u32_from_u64_trunc(v: U64) -> U32'],
  50: ['f32_sqrt', 3, 'fn f32_sqrt(v: F32) -> F32'],
  51: ['f64_sqrt', 3, 'fn f64_sqrt(v: F64) -> F64'],
  52: ['ref_get', 3, 'fn ref_get<T>(r: Ref<T>) -> T'],
  53: ['ref_set', 3, 'fn ref_set<T>(r: Ref<T>, value: T) -> Unit'],
  54: ['array_ref', 3, 'fn array_ref<T>(arr: Array<T>, index: U32) -> Ref<T>'],
  55: ['array_length', 3, 'fn array_length<T>(arr: Array<T>) -> U32'],
  56: ['reinterpret', 3, 'fn reinterpret::<T>(value: V) -> T'],
  57: ['sizeof', 3, 'fn sizeof::<T>() -> USize'],
  58: ['alignof', 3, 'fn alignof::<T>() -> USize'],
  90: ['Some', 20, 'Option::Some(value)'],
  91: ['None', 20, 'Option::None'],
  92: ['Ok', 20, 'Result::Ok(value)'],
  93: ['Err', 20, 'Result::Err(error)'],
  94: ['guard', 14, 'Top-of-function pure guard precondition'],
  95: ['spawn', 14, 'Spawn lexically scoped task'],
  96: ['join', 14, 'Join lexically scoped task'],
  97: ['match', 14, 'Exhaustive pattern match expression'],
  98: ['unsafe', 14, 'Explicit unsafe block or function'],
  101: ['len', 5, 'Length (U32)'],
  102: ['push', 2, 'Append element to Array<T>'],
  103: ['length', 5, 'Length (U32)'],
  110: ['Some', 20, 'Some(T)'],
  111: ['None', 20, 'None'],
  112: ['Ok', 20, 'Ok(T)'],
  113: ['Err', 20, 'Err(E)'],
  120: ['feature', 14, '#feature(expr) — Conditional compilation'],
  121: ['locality', 14, '#locality("group") — Native code-placement hint'],
  122: ['repr', 14, '#repr(C | packed | transparent)'],
  123: ['align', 14, '#align(N) — Power-of-two alignment override'],
  124: ['non_zero', 14, '#non_zero — Zero-niche Option<T> invariant'],
  125: ['section', 14, '#section("name") — Named ELF section'],
};

const BUILTIN_SIGNATURES: Record<string, string> = {
  assert: 'fn assert(cond: Bool) -> Unit',
  black_box: 'fn black_box<T>(value: T) -> T',
  u32_pair: 'fn u32_pair(lo: U32, hi: U32) -> U64',
  u32_low: 'fn u32_low(value: U64) -> U32',
  u32_high: 'fn u32_high(value: U64) -> U32',
  u32_from_u8: 'fn u32_from_u8(value: U8) -> U32',
  f32_sqrt: 'fn f32_sqrt(value: F32) -> F32',
  f64_sqrt: 'fn f64_sqrt(value: F64) -> F64',
  ref_get: 'fn ref_get<T>(reference: Ref<T>) -> T',
  ref_set: 'fn ref_set<T>(reference: Ref<T>, value: T) -> Unit',
  array_ref: 'fn array_ref<T>(array: Array<T>, index: U32) -> Ref<T>',
  array_length: 'fn array_length<T>(array: Array<T>) -> U32',
};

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

function splitSignatureParams(sig: string): string[] {
  const open = sig.indexOf('(');
  const close = sig.indexOf(')', open + 1);
  if (open < 0 || close <= open + 1) return [];
  const inner = sig.slice(open + 1, close);
  const params: string[] = [];
  let depth = 0;
  let start = 0;
  for (let i = 0; i < inner.length; i += 1) {
    const ch = inner[i];
    if (ch === '<' || ch === '(' || ch === '[') depth += 1;
    else if (ch === '>' || ch === ')' || ch === ']') depth = Math.max(0, depth - 1);
    else if (ch === ',' && depth === 0) {
      const part = inner.slice(start, i).trim();
      if (part) params.push(part);
      start = i + 1;
    }
  }
  const tail = inner.slice(start).trim();
  if (tail) params.push(tail);
  return params;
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

let dewRegistered = false;
let dewEngine: DewLanguageEngine | null = null;

function singleView(model: monaco.editor.ITextModel) {
  const source = model.getValue();
  const sourceBytes = utf8Enc.encode(source);
  return { source, sourceBytes, starts: [0], ends: [sourceBytes.length] };
}

function registerDewLanguageOnce() {
  if (dewRegistered) return;
  dewRegistered = true;

  monaco.languages.register({
    id: 'dew',
    extensions: ['.dew'],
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

  // Immediate Monarch tokenizer (active before Wasm loads + alongside semantic tokens)
  monaco.languages.setMonarchTokensProvider('dew', {
    keywords: [
      'fn', 'pub', 'let', 'mut', 'var', 'const', 'static', 'struct', 'enum', 'type',
      'opaque', 'match', 'if', 'else', 'while', 'for', 'in', 'break', 'continue',
      'return', 'guard', 'panic', 'recursive', 'extern', 'export', 'freestanding',
      'spawn', 'join', 'test', 'bench', 'is', 'as', 'unsafe', 'true', 'false', 'null',
    ],
    typeKeywords: [
      'U8', 'I8', 'U16', 'I16', 'I32', 'U32', 'I64', 'U64', 'USize', 'ISize',
      'F16', 'F32', 'F64', 'Bool', 'Unit', 'String', 'Array', 'Ref', 'Option',
      'Result', 'Task', 'Address', 'V128', 'I8x16', 'U8x16', 'I32x4', 'U32x4',
      'F32x4', 'F64x2', 'u8', 'i32', 'u32', 'i64', 'u64', 'f32', 'f64', 'bool',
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

  // Dewdrop Light & Dark Themes aligned verbatim to dewdrop_design_system.md
  monaco.editor.defineTheme('dewdrop-light', {
    base: 'vs',
    inherit: true,
    rules: [
      { token: 'comment', foreground: '707972' },
      { token: 'keyword', foreground: '00452A' },
      { token: 'type', foreground: '904D00' },
      { token: 'struct', foreground: '904D00' },
      { token: 'enum', foreground: '904D00' },
      { token: 'enumMember', foreground: 'D97707' },
      { token: 'typeParameter', foreground: '904D00' },
      { token: 'function', foreground: '1B5E3F' },
      { token: 'parameter', foreground: '404942' },
      { token: 'variable', foreground: '1A1C1A' },
      { token: 'property', foreground: '1A1C1A' },
      { token: 'number', foreground: '00452A' },
      { token: 'string', foreground: '904D00' },
      { token: 'operator', foreground: '404942' },
      { token: 'macro', foreground: 'D97707' },
    ],
    colors: {
      'editor.background': '#FFFFFF',
      'editor.foreground': '#1A1C1A',
      'editorLineNumber.foreground': '#707972',
      'editorLineNumber.activeForeground': '#00452A',
      'editorGutter.background': '#F4F3F1',
      'editor.lineHighlightBackground': '#F4F3F1',
      'editorCursor.foreground': '#00452A',
      'editor.selectionBackground': '#DBE5DC',
      'editor.inactiveSelectionBackground': '#EFEEEB',
      'editorIndentGuide.background1': '#E9E8E5',
      'editorIndentGuide.activeBackground1': '#BFC9C0',
      'editorInlayHint.background': '#EFEEEB',
      'editorInlayHint.foreground': '#404942',
      'editorWidget.background': '#FAF9F6',
      'editorWidget.border': '#BFC9C0',
      'editorSuggestWidget.background': '#FAF9F6',
      'editorSuggestWidget.border': '#BFC9C0',
      'editorSuggestWidget.selectedBackground': '#DBE5DC',
      'editorHoverWidget.background': '#FAF9F6',
      'editorHoverWidget.border': '#BFC9C0',
    },
  });

  monaco.editor.defineTheme('dewdrop-dark', {
    base: 'vs-dark',
    inherit: true,
    rules: [
      { token: 'comment', foreground: '8A938B' },
      { token: 'keyword', foreground: '93D5AE' },
      { token: 'type', foreground: 'FFB77D' },
      { token: 'struct', foreground: 'FFB77D' },
      { token: 'enum', foreground: 'FFB77D' },
      { token: 'enumMember', foreground: 'FE932C' },
      { token: 'typeParameter', foreground: 'FFB77D' },
      { token: 'function', foreground: 'B6E8C9' },
      { token: 'parameter', foreground: 'BFC9C0' },
      { token: 'variable', foreground: 'E3E2E0' },
      { token: 'property', foreground: 'E3E2E0' },
      { token: 'number', foreground: '93D5AE' },
      { token: 'string', foreground: 'FFB77D' },
      { token: 'operator', foreground: 'BFC9C0' },
      { token: 'macro', foreground: 'FE932C' },
    ],
    colors: {
      'editor.background': '#0D0F0D',
      'editor.foreground': '#E3E2E0',
      'editorLineNumber.foreground': '#8A938B',
      'editorLineNumber.activeForeground': '#93D5AE',
      'editorGutter.background': '#1A1C1A',
      'editor.lineHighlightBackground': '#1F201E',
      'editorCursor.foreground': '#93D5AE',
      'editor.selectionBackground': '#1B5E3F88',
      'editor.inactiveSelectionBackground': '#292A29',
      'editorIndentGuide.background1': '#292A29',
      'editorIndentGuide.activeBackground1': '#404942',
      'editorInlayHint.background': '#1F201E',
      'editorInlayHint.foreground': '#BFC9C0',
      'editorWidget.background': '#1A1C1A',
      'editorWidget.border': '#404942',
      'editorSuggestWidget.background': '#1A1C1A',
      'editorSuggestWidget.border': '#404942',
      'editorSuggestWidget.selectedBackground': '#1B5E3F',
      'editorHoverWidget.background': '#1A1C1A',
      'editorHoverWidget.border': '#404942',
    },
  });

  // 1. Semantic Tokens (live semantic coloring from dew-language.wasm)
  monaco.languages.registerDocumentSemanticTokensProvider('dew', {
    getLegend: () => ({
      tokenTypes: SEMANTIC_TOKEN_TYPES,
      tokenModifiers: SEMANTIC_TOKEN_MODIFIERS,
    }),
    provideDocumentSemanticTokens(model) {
      if (!dewEngine) return null;
      const { source, starts, ends } = singleView(model);
      const raw = dewEngine.query_semantic_tokens(source, starts, ends, 0);
      return { data: Uint32Array.from(raw) };
    },
    releaseDocumentSemanticTokens() {},
  });

  // 2. Hover
  monaco.languages.registerHoverProvider('dew', {
    provideHover(model, position) {
      if (!dewEngine) return null;
      const { source, sourceBytes, starts, ends } = singleView(model);
      const res = dewEngine.query_hover(source, starts, ends, {
        file_idx: 0,
        line: position.lineNumber - 1,
        col: position.column - 1,
      });
      if (!res.found) return null;
      const name = sliceBytes(sourceBytes, res.name_start, res.name_end);
      const sig = sliceBytes(sourceBytes, res.sig_start, res.sig_end);
      const doc = sliceBytes(sourceBytes, res.doc_start, res.doc_end)
        .split('\n')
        .map((l) => l.replace(/^\s*\/\/\/?\s?/, ''))
        .join('\n')
        .trim();

      let codeBlock = sig || name;
      if (res.kind === 10) codeBlock = `type ${name}`;
      else if (res.kind === 11) codeBlock = BUILTIN_SIGNATURES[name] || `builtin fn ${name}`;
      else if (res.kind === 12) codeBlock = `directive ${name}`;
      else if (res.kind === 13)
        codeBlock = name === 'Option' || name === 'Result' ? `prelude enum ${name}` : `prelude variant ${name}`;
      else if (res.kind === 14) codeBlock = `keyword ${name}`;
      else if (res.kind >= 21 && res.kind <= 26) {
        const prefix =
          res.kind === 21
            ? '(parameter) '
            : res.kind === 23
              ? 'var '
              : res.kind === 24
                ? '(task) let '
                : res.kind === 26
                  ? '(type param) '
                  : 'let ';
        codeBlock = sig ? `${prefix}${name}: ${sig}` : `${prefix}${name}`;
      }

      const contents: monaco.IMarkdownString[] = [{ value: `\`\`\`dew\n${codeBlock}\n\`\`\`` }];
      if (doc) contents.push({ value: doc });
      return {
        range: toMonacoRange(res.range_start_line, res.range_start_col, res.range_end_line, res.range_end_col),
        contents,
      };
    },
  });

  // 3. Completions
  monaco.languages.registerCompletionItemProvider('dew', {
    triggerCharacters: ['.', ':', '#'],
    provideCompletionItems(model, position) {
      if (!dewEngine) return { suggestions: [] };
      const { source, sourceBytes, starts, ends } = singleView(model);
      const raw = dewEngine.query_completions(source, starts, ends, {
        file_idx: 0,
        line: position.lineNumber - 1,
        col: position.column - 1,
      });
      const word = model.getWordUntilPosition(position);
      const range: monaco.IRange = {
        startLineNumber: position.lineNumber,
        endLineNumber: position.lineNumber,
        startColumn: word.startColumn,
        endColumn: word.endColumn,
      };
      const prefixLower = word.word.toLowerCase();
      const suggestions: monaco.languages.CompletionItem[] = [];
      const seen = new Set<string>();

      for (let i = 0; i + 5 < raw.length; i += 6) {
        const kind = raw[i];
        const bid = raw[i + 5];
        let label = '';
        let detail = '';
        let monacoKind = monaco.languages.CompletionItemKind.Text;
        let sortTier = '1_';
        if (bid > 0) {
          const entry = BUILTIN_COMPLETIONS[bid];
          if (!entry) continue;
          label = entry[0];
          monacoKind = lspKindToMonacoCompletion(entry[1]);
          detail = entry[2];
          if (prefixLower && !label.toLowerCase().startsWith(prefixLower)) continue;
          sortTier = bid >= 101 && bid <= 125 ? '0_' : '2_';
        } else {
          label = sliceBytes(sourceBytes, raw[i + 1], raw[i + 2]);
          detail = sliceBytes(sourceBytes, raw[i + 3], raw[i + 4]);
          monacoKind = declKindToCompletionKind(kind);
          if (kind === 7 || kind === 8 || kind >= 20) sortTier = '0_';
        }
        if (!label || seen.has(label)) continue;
        seen.add(label);
        suggestions.push({
          label,
          kind: monacoKind,
          insertText: label,
          detail: detail || undefined,
          sortText: `${sortTier}${label}`,
          range,
        });
      }
      return { suggestions };
    },
  });

  // 4. Signature Help
  monaco.languages.registerSignatureHelpProvider('dew', {
    signatureHelpTriggerCharacters: ['(', ','],
    provideSignatureHelp(model, position) {
      if (!dewEngine) return null;
      const { source, sourceBytes, starts, ends } = singleView(model);
      const res = dewEngine.query_signature_help(source, starts, ends, {
        file_idx: 0,
        line: position.lineNumber - 1,
        col: position.column - 1,
      });
      if (!res.found) return null;
      const name = sliceBytes(sourceBytes, res.name_start, res.name_end);
      const label = sliceBytes(sourceBytes, res.sig_start, res.sig_end) || BUILTIN_SIGNATURES[name] || '';
      if (!label) return null;
      const params = splitSignatureParams(label);
      return {
        value: {
          signatures: [
            {
              label,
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

  // 5. Go to Definition & Type Definition
  monaco.languages.registerDefinitionProvider('dew', {
    provideDefinition(model, position) {
      if (!dewEngine) return null;
      const { source, starts, ends } = singleView(model);
      const res = dewEngine.query_definition(source, starts, ends, {
        file_idx: 0,
        line: position.lineNumber - 1,
        col: position.column - 1,
      });
      if (!res.found) return null;
      return {
        uri: model.uri,
        range: toMonacoRange(res.start_line, res.start_col, res.end_line, res.end_col),
      };
    },
  });

  monaco.languages.registerTypeDefinitionProvider('dew', {
    provideTypeDefinition(model, position) {
      if (!dewEngine) return null;
      const { source, starts, ends } = singleView(model);
      const res = dewEngine.query_type_definition(source, starts, ends, {
        file_idx: 0,
        line: position.lineNumber - 1,
        col: position.column - 1,
      });
      if (!res.found) return null;
      return {
        uri: model.uri,
        range: toMonacoRange(res.start_line, res.start_col, res.end_line, res.end_col),
      };
    },
  });

  // 6. References & Document Highlights
  monaco.languages.registerReferenceProvider('dew', {
    provideReferences(model, position, context) {
      if (!dewEngine) return [];
      const { source, starts, ends } = singleView(model);
      const raw = dewEngine.query_references(
        source,
        starts,
        ends,
        { file_idx: 0, line: position.lineNumber - 1, col: position.column - 1 },
        context.includeDeclaration,
      );
      const locs: monaco.languages.Location[] = [];
      for (let i = 0; i + 4 < raw.length; i += 5) {
        locs.push({
          uri: model.uri,
          range: toMonacoRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
        });
      }
      return locs;
    },
  });

  monaco.languages.registerDocumentHighlightProvider('dew', {
    provideDocumentHighlights(model, position) {
      if (!dewEngine) return [];
      const { source, starts, ends } = singleView(model);
      const raw = dewEngine.query_document_highlights(source, starts, ends, {
        file_idx: 0,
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

  // 7. Folding Ranges & Document Symbols
  monaco.languages.registerFoldingRangeProvider('dew', {
    provideFoldingRanges(model) {
      if (!dewEngine) return [];
      const { source, starts, ends } = singleView(model);
      const raw = dewEngine.query_folding_ranges(source, starts, ends, 0);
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
      const { source, sourceBytes, starts, ends } = singleView(model);
      const raw = dewEngine.query_document_symbols(source, starts, ends, 0);
      const out: monaco.languages.DocumentSymbol[] = [];
      for (let i = 0; i + 11 < raw.length; i += 12) {
        const kind = raw[i];
        const name = sliceBytes(sourceBytes, raw[i + 2], raw[i + 3]) || '<unnamed>';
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

  // 8. Inlay Hints (inferred types + call-site param names)
  monaco.languages.registerInlayHintsProvider('dew', {
    provideInlayHints(model, range) {
      if (!dewEngine) return { hints: [], dispose() {} };
      const { source, sourceBytes, starts, ends } = singleView(model);
      const raw = dewEngine.query_inlay_hints(source, starts, ends, {
        file_idx: 0,
        line: range.startLineNumber - 1,
        col: range.endLineNumber - 1,
      });
      const hints: monaco.languages.InlayHint[] = [];
      for (let i = 0; i + 4 < raw.length; i += 5) {
        const line = raw[i];
        const col = raw[i + 1];
        const kind = raw[i + 2];
        const text = sliceBytes(sourceBytes, raw[i + 3], raw[i + 4]);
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

  // 9. Rename Symbol
  monaco.languages.registerRenameProvider('dew', {
    resolveRenameLocation(model, position) {
      if (!dewEngine) return { range: new monaco.Range(1, 1, 1, 1), text: '', rejectReason: 'Language service loading' };
      const { source, starts, ends } = singleView(model);
      const raw = dewEngine.query_rename(
        source,
        starts,
        ends,
        { file_idx: 0, line: position.lineNumber - 1, col: position.column - 1 },
        '',
      );
      if (raw.length < 6 || raw[0] !== 10) {
        return { range: new monaco.Range(1, 1, 1, 1), text: '', rejectReason: 'Symbol cannot be renamed' };
      }
      const range = toMonacoRange(raw[2], raw[3], raw[4], raw[5]);
      return { range, text: model.getValueInRange(range) };
    },
    provideRenameEdits(model, position, newName) {
      if (!dewEngine) return { edits: [] };
      const { source, starts, ends } = singleView(model);
      const raw = dewEngine.query_rename(
        source,
        starts,
        ends,
        { file_idx: 0, line: position.lineNumber - 1, col: position.column - 1 },
        newName,
      );
      if (raw.length === 0 || raw[0] !== 0) {
        return { edits: [], rejectReason: `Cannot rename symbol to "${newName}"` };
      }
      const edits: monaco.languages.IWorkspaceTextEdit[] = [];
      for (let i = 1; i + 4 < raw.length; i += 5) {
        edits.push({
          resource: model.uri,
          textEdit: {
            range: toMonacoRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
            text: newName,
          },
          versionId: model.getVersionId(),
        });
      }
      return { edits };
    },
  });

  // 10. Document Formatting (`dew.format_plan`)
  monaco.languages.registerDocumentFormattingEditProvider('dew', {
    provideDocumentFormattingEdits(model, options) {
      if (!dewEngine) return [];
      const source = model.getValue();
      const indent = Math.max(1, Math.min(8, options.tabSize || 4));
      const ops = dewEngine.format_plan(source, indent);
      const formatted = applyFormatPlan(source, ops);
      if (formatted === source) return [];
      return [
        {
          range: model.getFullModelRange(),
          text: formatted,
        },
      ];
    },
  });

  // 11. Quick Fixes (E009 comma -> semicolon)
  monaco.languages.registerCodeActionProvider('dew', {
    provideCodeActions(model, _range, context) {
      const actions: monaco.languages.CodeAction[] = [];
      for (const marker of context.markers) {
        const code = typeof marker.code === 'string' ? marker.code : marker.code?.value;
        if (code === 'E009') {
          actions.push({
            title: 'Replace `,` with `;`',
            kind: 'quickfix',
            isPreferred: true,
            diagnostics: [marker],
            edit: {
              edits: [
                {
                  resource: model.uri,
                  textEdit: {
                    range: {
                      startLineNumber: marker.startLineNumber,
                      startColumn: marker.startColumn,
                      endLineNumber: marker.endLineNumber,
                      endColumn: marker.endColumn,
                    },
                    text: ';',
                  },
                  versionId: model.getVersionId(),
                },
              ],
            },
          });
        }
      }
      return { actions, dispose() {} };
    },
  });
}

export interface DiagnosticEntry {
  severity: 'error' | 'warning';
  code?: string;
  source: 'dew-lsp' | 'dewdrop';
  message: string;
  line: number; // 1-based
  col: number; // 1-based
}

export interface DewMonacoController {
  editor: monaco.editor.IStandaloneCodeEditor;
  getValue(): string;
  setValue(code: string): void;
  formatDocument(): Promise<boolean>;
  setCompilerDiagnostics(diagnostics: CompilerDiagnostic[]): void;
  refreshDiagnostics(): DiagnosticEntry[];
  getAllDiagnostics(): DiagnosticEntry[];
  revealPosition(line: number, col: number): void;
}

export async function mountDewMonaco(options: {
  container: HTMLElement;
  initialCode: string;
  onRunShortcut: () => void;
  onDiagnosticsChange?: (info: {
    errors: number;
    warnings: number;
    lines: number;
    items: DiagnosticEntry[];
  }) => void;
  onLspReady?: () => void;
}): Promise<DewMonacoController> {
  registerDewLanguageOnce();

  const currentTheme = () =>
    document.documentElement.classList.contains('dark') ? 'dewdrop-dark' : 'dewdrop-light';

  const model = monaco.editor.createModel(options.initialCode, 'dew', monaco.Uri.parse('inmemory://playground/main.dew'));

  const editor = monaco.editor.create(options.container, {
    model,
    theme: currentTheme(),
    automaticLayout: true,
    fontFamily: '"Space Mono", ui-monospace, SFMono-Regular, Menlo, monospace',
    fontSize: 13,
    lineHeight: 21,
    tabSize: 4,
    insertSpaces: true,
    minimap: { enabled: false },
    scrollBeyondLastLine: false,
    renderLineHighlight: 'line',
    padding: { top: 14, bottom: 14 },
    smoothScrolling: true,
    cursorSmoothCaretAnimation: 'off',
    bracketPairColorization: { enabled: false },
    'semanticHighlighting.enabled': true,
    inlayHints: { enabled: 'on' },
    quickSuggestions: { other: true, comments: false, strings: false },
    suggestOnTriggerCharacters: true,
    parameterHints: { enabled: true },
    folding: true,
    wordWrap: 'off',
  });

  // Sync light/dark theme toggle automatically
  const themeObserver = new MutationObserver(() => {
    monaco.editor.setTheme(currentTheme());
  });
  themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });

  // Ctrl/Cmd + Enter runs the playground
  editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => {
    options.onRunShortcut();
  });

  let lspItems: DiagnosticEntry[] = [];
  let compilerItems: DiagnosticEntry[] = [];

  function emitDiagnostics() {
    const items = [...lspItems, ...compilerItems];
    let errors = 0;
    let warnings = 0;
    for (const d of items) {
      if (d.severity === 'warning') warnings += 1;
      else errors += 1;
    }
    options.onDiagnosticsChange?.({ errors, warnings, lines: model.getLineCount(), items });
  }

  function refreshDiagnostics(): DiagnosticEntry[] {
    if (!dewEngine) {
      emitDiagnostics();
      return [];
    }
    const { source, starts, ends } = singleView(model);
    const raw = dewEngine.analyze_diagnostics_file(source, starts, ends, 0);
    const markers: monaco.editor.IMarkerData[] = [];
    const nextLsp: DiagnosticEntry[] = [];
    for (let i = 0; i + 6 < raw.length; i += 7) {
      const codeNum = raw[i + 6];
      const [codeStr, message] = DIAGNOSTIC_MESSAGES[codeNum] || [
        `E${String(codeNum).padStart(3, '0')}`,
        'Analysis error',
      ];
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
        message,
        line: startLine,
        col: startCol,
      });
    }
    lspItems = nextLsp;
    monaco.editor.setModelMarkers(model, 'dew-lsp', markers);
    emitDiagnostics();
    return nextLsp;
  }

  function setCompilerDiagnostics(diagnostics: CompilerDiagnostic[]) {
    const markers: monaco.editor.IMarkerData[] = [];
    const nextComp: DiagnosticEntry[] = [];
    for (const d of diagnostics) {
      const line = Math.max(1, d.line + 1);
      const col = Math.max(1, d.col + 1);
      const maxCol = line <= model.getLineCount() ? model.getLineMaxColumn(line) : col + 1;
      markers.push({
        severity:
          d.severity === 'warning' ? monaco.MarkerSeverity.Warning : monaco.MarkerSeverity.Error,
        source: 'dewdrop',
        message: d.message,
        startLineNumber: line,
        startColumn: Math.min(col, maxCol),
        endLineNumber: line,
        endColumn: Math.min(col + 1, maxCol),
      });
      nextComp.push({
        severity: d.severity,
        source: 'dewdrop',
        message: d.message,
        line,
        col,
      });
    }
    compilerItems = nextComp;
    monaco.editor.setModelMarkers(model, 'dewdrop', markers);
    emitDiagnostics();
  }

  let diagTimer: ReturnType<typeof setTimeout> | null = null;
  model.onDidChangeContent(() => {
    if (diagTimer) clearTimeout(diagTimer);
    diagTimer = setTimeout(() => {
      refreshDiagnostics();
    }, 140);
  });

  // Load dew-language.wasm in background and immediately trigger live diagnostics + semantic tokens
  loadLanguageEngine()
    .then((engine) => {
      dewEngine = engine;
      refreshDiagnostics();
      // Force semantic tokens & inlay hints refresh once Wasm engine comes online
      editor.setModel(model);
      options.onLspReady?.();
    })
    .catch((err) => {
      console.warn('[dew-lsp] failed to initialize dew-language.wasm:', err);
    });

  return {
    editor,
    getValue: () => model.getValue(),
    setValue(code: string) {
      if (model.getValue() !== code) {
        model.setValue(code);
      }
      compilerItems = [];
      monaco.editor.setModelMarkers(model, 'dewdrop', []);
      refreshDiagnostics();
    },
    async formatDocument() {
      const engine = dewEngine ?? (await loadLanguageEngine());
      dewEngine = engine;
      const source = model.getValue();
      const ops = engine.format_plan(source, 4);
      const formatted = applyFormatPlan(source, ops);
      if (formatted === source) return false;
      editor.pushUndoStop();
      editor.executeEdits('dew-fmt', [
        {
          range: model.getFullModelRange(),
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
      const safeLine = Math.max(1, Math.min(line, model.getLineCount()));
      const safeCol = Math.max(1, Math.min(col, model.getLineMaxColumn(safeLine)));
      editor.revealPositionInCenter({ lineNumber: safeLine, column: safeCol });
      editor.setPosition({ lineNumber: safeLine, column: safeCol });
      editor.focus();
    },
  };
}
