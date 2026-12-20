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

// Configure Monaco's minimal base web worker so Vite bundles cleanly with zero 404s.
(globalThis as unknown as { MonacoEnvironment?: monaco.Environment }).MonacoEnvironment = {
  getWorker() {
    return new EditorWorker();
  },
};

const utf8Enc = new TextEncoder();
const utf8Dec = new TextDecoder('utf-8');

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
let semanticTokensRegistered = false;
let dewEngine: DewLanguageEngine | null = null;

function singleView(model: monaco.editor.ITextModel) {
  const userSource = model.getValue();
  const prelude = buildPlaygroundPrelude(userSource, false);
  if (!prelude) {
    const sourceBytes = utf8Enc.encode(userSource);
    return { source: userSource, sourceBytes, starts: [0], ends: [sourceBytes.length] };
  }
  const userBytes = utf8Enc.encode(userSource);
  const combined = `${userSource}\n${prelude}`;
  const combinedBytes = utf8Enc.encode(combined);
  return {
    source: combined,
    sourceBytes: combinedBytes,
    starts: [0, userBytes.length + 1],
    ends: [userBytes.length, combinedBytes.length],
  };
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
      'fn', 'pub', 'local', 'let', 'mut', 'var', 'const', 'static', 'struct', 'enum', 'type',
      'opaque', 'match', 'if', 'else', 'while', 'for', 'in', 'break', 'continue',
      'return', 'guard', 'panic', 'recursive', 'extern', 'export', 'freestanding',
      'spawn', 'join', 'test', 'bench',
      'requires', 'returns', 'invariant', 'decreases', 'prove', 'assume', 'proof',
      'spec', 'lemma', 'forall', 'old', 'by', 'bmc', 'split',
      'is', 'as', 'unsafe', 'true', 'false', 'null',
    ],
    typeKeywords: [
      'U8', 'I8', 'U16', 'I16', 'I32', 'U32', 'I64', 'U64', 'USize', 'ISize',
      'F16', 'F32', 'F64', 'Bool', 'Unit', 'String', 'StrView', 'Array', 'Ptr', 'MutPtr',
      'Option', 'Result', 'Task', 'Address', 'V128', 'I8x16', 'U8x16', 'I16x8', 'U16x8',
      'I32x4', 'U32x4', 'I64x2', 'U64x2', 'F32x4', 'F64x2',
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

  // Dewdrop Light & Dark Themes aligned to Precision Slate & Emerald
  monaco.editor.defineTheme('dewdrop-light', {
    base: 'vs',
    inherit: true,
    rules: [
      { token: 'comment', foreground: '64756E' },
      { token: 'keyword', foreground: '005737' },
      { token: 'type', foreground: 'C25E08' },
      { token: 'struct', foreground: 'C25E08' },
      { token: 'enum', foreground: 'C25E08' },
      { token: 'enumMember', foreground: 'D97707' },
      { token: 'typeParameter', foreground: 'C25E08' },
      { token: 'function', foreground: '145E40' },
      { token: 'parameter', foreground: '3E4C46' },
      { token: 'variable', foreground: '111815' },
      { token: 'property', foreground: '111815' },
      { token: 'number', foreground: '005737' },
      { token: 'string', foreground: 'C25E08' },
      { token: 'operator', foreground: '3E4C46' },
      { token: 'macro', foreground: 'D97707' },
    ],
    colors: {
      'editor.background': '#F8FBFA',
      'editor.foreground': '#111815',
      'editorLineNumber.foreground': '#64756E',
      'editorLineNumber.activeForeground': '#005737',
      'editorGutter.background': '#F2F5F4',
      'editor.lineHighlightBackground': '#EDF2F0',
      'editorCursor.foreground': '#005737',
      'editor.selectionBackground': '#DCF0E6',
      'editor.inactiveSelectionBackground': '#E7ECEA',
      'editorIndentGuide.background1': '#E2E8E5',
      'editorIndentGuide.activeBackground1': '#C5D0CB',
      'editorInlayHint.background': '#E7ECEA',
      'editorInlayHint.foreground': '#3E4C46',
      'editorWidget.background': '#FFFFFF',
      'editorWidget.border': '#C5D0CB',
      'editorSuggestWidget.background': '#FFFFFF',
      'editorSuggestWidget.border': '#C5D0CB',
      'editorSuggestWidget.selectedBackground': '#DCF0E6',
      'editorHoverWidget.background': '#FFFFFF',
      'editorHoverWidget.border': '#C5D0CB',
    },
  });

  monaco.editor.defineTheme('dewdrop-dark', {
    base: 'vs-dark',
    inherit: true,
    rules: [
      { token: 'comment', foreground: '748A80' },
      { token: 'keyword', foreground: '7CD9A8' },
      { token: 'type', foreground: 'FFB870' },
      { token: 'struct', foreground: 'FFB870' },
      { token: 'enum', foreground: 'FFB870' },
      { token: 'enumMember', foreground: 'FE932C' },
      { token: 'typeParameter', foreground: 'FFB870' },
      { token: 'function', foreground: 'A5E8C4' },
      { token: 'parameter', foreground: 'A8BCB2' },
      { token: 'variable', foreground: 'E6EFEA' },
      { token: 'property', foreground: 'E6EFEA' },
      { token: 'number', foreground: '7CD9A8' },
      { token: 'string', foreground: 'FFB870' },
      { token: 'operator', foreground: 'A8BCB2' },
      { token: 'macro', foreground: 'FE932C' },
    ],
    colors: {
      'editor.background': '#080B0A',
      'editor.foreground': '#E6EFEA',
      'editorLineNumber.foreground': '#748A80',
      'editorLineNumber.activeForeground': '#7CD9A8',
      'editorGutter.background': '#0E1412',
      'editor.lineHighlightBackground': '#141B19',
      'editorCursor.foreground': '#7CD9A8',
      'editor.selectionBackground': '#123A2899',
      'editor.inactiveSelectionBackground': '#1E2824',
      'editorIndentGuide.background1': '#1B2521',
      'editorIndentGuide.activeBackground1': '#25332E',
      'editorInlayHint.background': '#141B19',
      'editorInlayHint.foreground': '#A8BCB2',
      'editorWidget.background': '#141B19',
      'editorWidget.border': '#25332E',
      'editorSuggestWidget.background': '#141B19',
      'editorSuggestWidget.border': '#25332E',
      'editorSuggestWidget.selectedBackground': '#123A28',
      'editorHoverWidget.background': '#141B19',
      'editorHoverWidget.border': '#25332E',
    },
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
      const rawDoc = sliceBytes(sourceBytes, res.doc_start, res.doc_end);
      const markdown = formatHoverMarkdown(dewEngine, res.kind, name, sig, rawDoc);

      return {
        range: toMonacoRange(res.range_start_line, res.range_start_col, res.range_end_line, res.range_end_col),
        contents: [{ value: markdown }],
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
      const suggestions: monaco.languages.CompletionItem[] = [];
      const seen = new Set<string>();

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
          documentation: docText ? { value: docText } : undefined,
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
      const sigSlice = sliceBytes(sourceBytes, res.sig_start, res.sig_end);
      const builtinSig = !sigSlice && name ? getBuiltinSignature(dewEngine, name) : { label: '', doc: '' };
      const label = sigSlice || builtinSig.label;
      if (!label) return null;
      const params = splitSignatureParams(dewEngine, label);
      return {
        value: {
          signatures: [
            {
              label,
              documentation: builtinSig.doc ? { value: builtinSig.doc } : undefined,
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
      if (!res.found || res.file_idx !== 0) return null;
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
      if (!res.found || res.file_idx !== 0) return null;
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
        if (raw[i] !== 0) continue;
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
      if (raw.length < 6 || raw[0] !== 10 || raw[1] !== 0) {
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
        return { edits: [], rejectReason: getRenameErrorMessage(dewEngine, raw[0] ?? 1, newName) };
      }
      const edits: monaco.languages.IWorkspaceTextEdit[] = [];
      for (let i = 1; i + 4 < raw.length; i += 5) {
        if (raw[i] !== 0) continue;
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

  // 11. Quick Fixes (backed by dew-language.wasm)
  monaco.languages.registerCodeActionProvider('dew', {
    provideCodeActions(model, _range, context) {
      if (!dewEngine) return { actions: [], dispose() {} };
      const actions: monaco.languages.CodeAction[] = [];
      const lineCount = model.getLineCount();
      for (const marker of context.markers) {
        const code = typeof marker.code === 'string' ? marker.code : marker.code?.value;
        if (!code) continue;
        const lineText = marker.startLineNumber >= 1 && marker.startLineNumber <= lineCount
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

/**
 * Work around two Monaco mobile touch-folding bugs:
 * 1. On phones, Monaco's `PointerEventHandler` ignores touch `pointerdown` yet
 *    forwards touch `pointerup` alongside compatibility `mousedown`/`mouseup`,
 *    while `FoldingController.onEditorMouseUp` leaves `mouseDownInfo` stale—so
 *    a second tap on a folded gutter icon unfolds on `pointerup` and immediately
 *    re-folds on compatibility `mouseup`.
 * 2. Taps on the inline `...` placeholder or after end-of-line are swallowed by
 *    Monaco's `Gesture` tap handler and never reach `FoldingController`.
 */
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
      // Prevent browser compatibility mouse events, but let `touchend` bubble to
      // `document` so Monaco's Gesture tracker cleans up `activeTouches`.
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
  initialCode: string;
  onRunShortcut: () => void;
  onFormatShortcut?: () => void;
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
    unfoldOnClickAfterEndOfLine: true,
    wordWrap: 'off',
  });

  installTouchFoldingHandler(options.container, editor);

  // Sync light/dark theme toggle automatically
  const themeObserver = new MutationObserver(() => {
    monaco.editor.setTheme(currentTheme());
  });
  themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });

  // Ctrl/Cmd + Enter runs the playground
  editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => {
    options.onRunShortcut();
  });

  // Shift + Alt + F formats the document via dew-language.wasm
  editor.addCommand(monaco.KeyMod.Shift | monaco.KeyMod.Alt | monaco.KeyCode.KeyF, () => {
    if (options.onFormatShortcut) {
      options.onFormatShortcut();
    } else {
      editor.getAction('editor.action.formatDocument')?.run();
    }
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
      const [codeStr, message] = getDiagnosticMeta(dewEngine, raw[i + 6]);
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
      if (!semanticTokensRegistered) {
        semanticTokensRegistered = true;
        const legend = getSemanticTokenLegend(engine);
        monaco.languages.registerDocumentSemanticTokensProvider('dew', {
          getLegend: () => legend,
          provideDocumentSemanticTokens(m) {
            if (!dewEngine) return null;
            const { source, starts, ends } = singleView(m);
            const raw = dewEngine.query_semantic_tokens(source, starts, ends, 0);
            return { data: Uint32Array.from(raw) };
          },
          releaseDocumentSemanticTokens() {},
        });
      }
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
