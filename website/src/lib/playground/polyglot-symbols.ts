/**
 * Cross-language symbol indexer, ranked resolver, and Dew stub generator for
 * the polyglot browser playground.
 *
 * Indexes top-level declarations across `.dew`, `.c`, `.h`, `.rs`, `.zig`,
 * `.lean`, and `.k1` files with brace-depth & block-comment tracking so local
 * variables never leak into global scope, and resolves symbols with clean
 * precedence: same-file > same-language > cross-language (definitions over
 * prototypes/extern declarations).
 */

import { detectFileLanguage, type PlaygroundLanguage } from './polyglot-runtime';

export type PolyglotSymbolKind =
  | 'function'
  | 'struct'
  | 'enum'
  | 'type'
  | 'theorem'
  | 'const';

export interface PolyglotStructField {
  name: string;
  rawType: string;
  dewType: string;
  offset: number;
  size: number;
  align: number;
}

export interface PolyglotEnumVariant {
  name: string;
  form: 'unit' | 'tuple' | 'named';
  tupleTypes?: Array<{ rawType: string; dewType: string }>;
  namedFields?: Array<{ name: string; rawType: string; dewType: string }>;
  tag?: number;
}

export interface PolyglotSymbol {
  name: string;
  kind: PolyglotSymbolKind;
  language: PlaygroundLanguage;
  languageLabel: string;
  file: string;
  line: number; // 1-based
  col: number; // 1-based
  endCol: number; // 1-based exclusive
  signature: string;
  doc: string;
  /** True for `extern` declarations, C `.h` prototypes, or include guards. */
  isDecl: boolean;
  /** True for file-private symbols (`static` in C, `local` in Dew). */
  isLocal: boolean;
  /** Optional parsed struct/union/ADT layout metadata for cross-language hover & Dew stubs. */
  repr?: string;
  fields?: PolyglotStructField[];
  variants?: PolyglotEnumVariant[];
  isUnitEnum?: boolean;
  layoutSummary?: string;
}

const DEW_DECORATOR_RE = /^#(?:repr|align|non_zero|section|locality|feature|impl)\b/;

export function extractLeadingDoc(lines: string[], lineIdx: number, lang: PlaygroundLanguage): string {
  const docLines: string[] = [];
  const linePrefix = lang === 'lean' ? '--' : '//';
  const blockClose = lang === 'lean' ? '-/' : '*/';
  const blockOpen = lang === 'lean' ? '/-' : '/*';
  const blockOpenRe = lang === 'lean' ? /^\/--?\s?/ : /^\/\*\*?\s?/;

  let i = lineIdx - 1;
  while (i >= 0) {
    const trimmed = lines[i].trim();
    if (
      trimmed.startsWith('#[') ||
      DEW_DECORATOR_RE.test(trimmed) ||
      trimmed.startsWith('@')
    ) {
      i -= 1;
      continue;
    }
    break;
  }

  let inBlock = false;
  const blockCollected: string[] = [];

  for (; i >= 0 && i >= lineIdx - 20; i -= 1) {
    const trimmed = lines[i].trim();
    if (!trimmed) {
      if (inBlock) {
        blockCollected.unshift('');
        continue;
      }
      break;
    }
    if (inBlock) {
      if (blockOpenRe.test(trimmed)) {
        const cleaned = trimmed.replace(blockOpenRe, '').replace(/^\*\s?/, '').trim();
        if (cleaned) blockCollected.unshift(cleaned);
        docLines.unshift(...blockCollected);
        blockCollected.length = 0;
        inBlock = false;
        break;
      }
      blockCollected.unshift(trimmed.replace(/^\*\s?/, ''));
      continue;
    }
    if (trimmed.startsWith(linePrefix)) {
      docLines.unshift(trimmed.replace(/^(\/\/\/?|---?)\s?/, ''));
      continue;
    }
    if (trimmed.endsWith(blockClose)) {
      // Single-line block comment must start with `/*` or `/-` (ignore trailing comments after code!)
      const openIdx = trimmed.indexOf(blockOpen);
      if (openIdx === 0) {
        const inner = trimmed.slice(0, -blockClose.length).replace(blockOpenRe, '').trim();
        if (inner) docLines.unshift(inner);
        break;
      }
      if (openIdx > 0) {
        // Code precedes the comment on the same line (e.g. `int x = 0; /* note */`) — stop!
        break;
      }
      // Closing line of a multi-line block comment (e.g. `*/` or `* text */`):
      // Only enter block mode if the line has no code tokens before `*/` (starts with `*` or `*/` or `-/`)
      const withoutClose = trimmed.slice(0, -blockClose.length).trim();
      if (withoutClose === '' || withoutClose.startsWith('*') || lang === 'lean') {
        if (withoutClose) {
          blockCollected.unshift(withoutClose.replace(/^\*\s?/, ''));
        }
        inBlock = true;
        continue;
      }
      break;
    }
    break;
  }
  // If we hit the line cap without finding the opening `/*`/`/-`, discard unclosed block fragment
  return docLines.join('\n').trim();
}

function findColAt(line: string, name: string, hintIdx = -1): { col: number; endCol: number } {
  let idx = hintIdx >= 0 ? line.indexOf(name, hintIdx) : -1;
  if (idx < 0) {
    // Word-boundary search to avoid matching `fn` for `f` or `pub` for `ub`
    const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const m = new RegExp(`(?<![A-Za-z0-9_])${escaped}(?![A-Za-z0-9_])`).exec(line);
    idx = m ? m.index : line.indexOf(name);
  }
  const col = idx >= 0 ? idx + 1 : 1;
  return { col, endCol: col + name.length };
}

/**
 * Compute code-only line text (stripping comments/strings) and update block-comment
 * and brace depth trackers so inner function locals are never indexed as globals.
 */
function scanLineStructure(
  line: string,
  lang: PlaygroundLanguage,
  state: { blockCommentDepth: number; braceDepth: number },
): { code: string; braceDelta: number } {
  let code = '';
  let i = 0;
  const n = line.length;
  let inStr = false;
  let inChr = false;
  let esc = false;
  let braceDelta = 0;

  while (i < n) {
    const ch = line[i];
    const next = i + 1 < n ? line[i + 1] : '';

    if (state.blockCommentDepth > 0) {
      if (lang === 'lean') {
        if (ch === '/' && next === '-') {
          state.blockCommentDepth += 1;
          i += 2;
          continue;
        }
        if (ch === '-' && next === '/') {
          state.blockCommentDepth -= 1;
          i += 2;
          continue;
        }
      } else {
        if (ch === '*' && next === '/') {
          state.blockCommentDepth = 0;
          i += 2;
          continue;
        }
      }
      i += 1;
      continue;
    }

    if (inStr) {
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === '"') inStr = false;
      i += 1;
      continue;
    }
    if (inChr) {
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === "'") inChr = false;
      i += 1;
      continue;
    }

    if (lang === 'lean') {
      if (ch === '-' && next === '-') break;
      if (ch === '/' && next === '-') {
        state.blockCommentDepth += 1;
        i += 2;
        continue;
      }
    } else {
      if (ch === '/' && next === '/') break;
      if (ch === '/' && next === '*') {
        state.blockCommentDepth = 1;
        i += 2;
        continue;
      }
    }

    if (ch === '"') {
      inStr = true;
      code += '""';
      i += 1;
      continue;
    }
    // Avoid treating Rust lifetimes `'a` or Lean primed identifiers `x'` as char literals
    if (ch === "'" && lang !== 'lean' && !(lang === 'rust' && next !== '\\' && line[i + 2] !== "'")) {
      inChr = true;
      code += "''";
      i += 1;
      continue;
    }

    if (ch === '{') braceDelta += 1;
    else if (ch === '}') braceDelta -= 1;

    code += ch;
    i += 1;
  }

  return { code, braceDelta };
}

export function indexFileSymbols(file: string, content: string): PolyglotSymbol[] {
  const info = detectFileLanguage(file);
  // Never index plain-text / markdown / unknown files as Dew source
  if (info.monacoId === 'plaintext') return [];

  const lang = info.id;
  const isHeader = file.toLowerCase().endsWith('.h');
  const lines = content.split(/\r?\n/);
  const symbols: PolyglotSymbol[] = [];
  const state = { blockCommentDepth: 0, braceDepth: 0 };
  let externBlockDepth = -1; // >= 0 when inside `extern "..." { ... }`

  const pushSym = (
    name: string,
    kind: PolyglotSymbolKind,
    lineIdx: number,
    signature: string,
    opts: { isDecl?: boolean; isLocal?: boolean; hintIdx?: number } = {},
  ) => {
    if (
      !name ||
      name === 'if' ||
      name === 'while' ||
      name === 'for' ||
      name === 'switch' ||
      name === 'return' ||
      name === 'else' ||
      name === 'case'
    ) {
      return;
    }
    const { col, endCol } = findColAt(lines[lineIdx], name, opts.hintIdx ?? -1);
    symbols.push({
      name,
      kind,
      language: lang,
      languageLabel: info.label,
      file,
      line: lineIdx + 1,
      col,
      endCol,
      signature: signature.replace(/\s*\{?\s*$/, '').trim(),
      doc: extractLeadingDoc(lines, lineIdx, lang),
      isDecl: opts.isDecl ?? false,
      isLocal: opts.isLocal ?? false,
    });
  };

  for (let i = 0; i < lines.length; i += 1) {
    const startDepth = state.braceDepth;
    const { code, braceDelta } = scanLineStructure(lines[i], lang, state);
    const trimmed = code.trim();
    const nextDepth = Math.max(0, startDepth + braceDelta);

    // Track `extern "..." { ... }` blocks in Dew & Rust
    if (startDepth === 0 && /^(?:pub\s+)?extern\s+(?:"[^"]*"\s+)?\{/.test(trimmed) && nextDepth > 0) {
      externBlockDepth = startDepth + 1;
    }

    const atTopLevel = startDepth === 0;
    const inExternBlock = externBlockDepth >= 0 && startDepth === externBlockDepth;

    if (trimmed && (atTopLevel || inExternBlock || (lang === 'k1' && startDepth <= 1))) {
      if (lang === 'dew') {
        if (atTopLevel || inExternBlock) {
          let m =
            /^(?:(?:pub|local|recursive|unsafe|export|extern|spec)\s+(?:"[^"]*"\s+)?)*fn\s+([A-Za-z_][A-Za-z0-9_:]*)\s*(?:<[^>]*>)?\s*\(/.exec(
              trimmed,
            );
          if (m) {
            const isLocal = /\blocal\b/.test(trimmed);
            pushSym(m[1], 'function', i, lines[i].trim(), {
              isDecl: inExternBlock || /^extern\b/.test(trimmed),
              isLocal,
              hintIdx: lines[i].indexOf('fn ') + 3,
            });
          } else if (atTopLevel) {
            m = /^(?:(?:pub|local|opaque)\s+)*(struct|enum|type)\s+([A-Za-z_][A-Za-z0-9_]*)/.exec(trimmed);
            if (m) {
              pushSym(m[2], m[1] === 'struct' ? 'struct' : m[1] === 'enum' ? 'enum' : 'type', i, lines[i].trim(), {
                isLocal: /\blocal\b/.test(trimmed),
                hintIdx: lines[i].indexOf(m[1]) + m[1].length,
              });
            } else if ((m = /^(?:(?:pub|local)\s+)*(lemma|theorem)\s+([A-Za-z_][A-Za-z0-9_]*)/.exec(trimmed))) {
              pushSym(m[2], 'theorem', i, lines[i].trim(), {
                isLocal: /\blocal\b/.test(trimmed),
                hintIdx: lines[i].indexOf(m[1]) + m[1].length,
              });
            } else if ((m = /^(?:(?:pub|local)\s+)*const\s+([A-Za-z_][A-Za-z0-9_]*)/.exec(trimmed))) {
              pushSym(m[1], 'const', i, lines[i].trim(), {
                isLocal: /\blocal\b/.test(trimmed),
                hintIdx: lines[i].indexOf('const ') + 6,
              });
            }
          }
        }
      } else if (lang === 'rust') {
        if (atTopLevel || inExternBlock) {
          let m =
            /^(?:(?:pub(?:\([^)]*\))?|unsafe|const|async|extern(?:\s+"[^"]*")?)\s+)*fn\s+([A-Za-z_][A-Za-z0-9_]*)/.exec(
              trimmed,
            );
          if (m) {
            const isDecl = inExternBlock || trimmed.endsWith(';');
            pushSym(m[1], 'function', i, lines[i].trim(), {
              isDecl,
              isLocal: !/^pub\b/.test(trimmed) && !inExternBlock,
              hintIdx: lines[i].indexOf('fn ') + 3,
            });
          } else if (atTopLevel) {
            m = /^(?:pub(?:\([^)]*\))?\s+)?(struct|enum|type|trait)\s+([A-Za-z_][A-Za-z0-9_]*)/.exec(trimmed);
            if (m) {
              pushSym(m[2], m[1] === 'struct' ? 'struct' : m[1] === 'enum' ? 'enum' : 'type', i, lines[i].trim(), {
                hintIdx: lines[i].indexOf(m[1]) + m[1].length,
              });
            } else if ((m = /^(?:pub(?:\([^)]*\))?\s+)?(?:const|static(?:\s+mut)?)\s+([A-Za-z_][A-Za-z0-9_]*)/.exec(trimmed))) {
              pushSym(m[1], 'const', i, lines[i].trim(), {
                hintIdx: lines[i].indexOf(m[1]),
              });
            }
          }
        }
      } else if (lang === 'zig' && atTopLevel) {
        let m = /^(?:(?:pub|export|extern(?:\s+"[^"]*")?|inline)\s+)*fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(/.exec(trimmed);
        if (m) {
          const isDecl = /^extern\b/.test(trimmed) || trimmed.endsWith(';');
          pushSym(m[1], 'function', i, lines[i].trim(), {
            isDecl,
            isLocal: !/\b(?:pub|export)\b/.test(trimmed) && !isDecl,
            hintIdx: lines[i].indexOf('fn ') + 3,
          });
        } else if (
          (m = /^(?:pub\s+)?const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:extern(?:\s+"[^"]*")?\s+|packed\s+)?(struct|enum|union)\b/.exec(
            trimmed,
          ))
        ) {
          const isTaggedUnion = m[2] === 'union' && /\bunion\s*\(\s*enum\b/.test(trimmed);
          pushSym(m[1], m[2] === 'enum' || isTaggedUnion ? 'enum' : 'struct', i, lines[i].trim(), {
            hintIdx: lines[i].indexOf('const ') + 6,
          });
        } else if ((m = /^(?:pub\s+)?(?:const|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?::|=)/.exec(trimmed))) {
          pushSym(m[1], 'const', i, lines[i].trim(), {
            isLocal: !/^pub\b/.test(trimmed),
            hintIdx: lines[i].indexOf(m[1]),
          });
        }
      } else if (lang === 'lean' && atTopLevel) {
        let m = /^(?:(?:private|protected|noncomputable|partial|unsafe)\s+)*(def|abbrev)\s+([A-Za-z_][A-Za-z0-9_.']*)/.exec(
          trimmed,
        );
        if (m) {
          pushSym(m[2], 'function', i, lines[i].trim(), {
            isLocal: /\bprivate\b/.test(trimmed),
            hintIdx: lines[i].indexOf(m[1]) + m[1].length,
          });
        } else if (
          (m = /^(?:(?:private|protected)\s+)*(theorem|lemma|axiom)\s+([A-Za-z_][A-Za-z0-9_.']*)/.exec(trimmed))
        ) {
          pushSym(m[2], 'theorem', i, lines[i].trim(), {
            isLocal: /\bprivate\b/.test(trimmed),
            hintIdx: lines[i].indexOf(m[1]) + m[1].length,
          });
        } else if (
          (m = /^(?:(?:private|protected)\s+)*(structure|inductive|class)\s+([A-Za-z_][A-Za-z0-9_.']*)/.exec(trimmed))
        ) {
          pushSym(m[2], m[1] === 'inductive' ? 'enum' : 'struct', i, lines[i].trim(), {
            isLocal: /\bprivate\b/.test(trimmed),
            hintIdx: lines[i].indexOf(m[1]) + m[1].length,
          });
        }
      } else if (lang === 'k1') {
        // K1 supports kebab-case identifiers (e.g. `shape-area-x10`) and top-level `ns` blocks
        let m = /^(?:(?:pub|intern|inline)\s+)*fn\s+([A-Za-z_][A-Za-z0-9_-]*)\s*(?:\[[^\]]*\])?\s*\(/.exec(trimmed);
        if (m) {
          const isDecl = !trimmed.includes('{') && !(i + 1 < lines.length && lines[i + 1].trim().startsWith('{'));
          pushSym(m[1], 'function', i, lines[i].trim(), {
            isDecl,
            hintIdx: lines[i].indexOf('fn ') + 3,
          });
        } else if ((m = /^(?:pub\s+)?type\s+([A-Za-z_][A-Za-z0-9_-]*)\s*=\s*either\b/.exec(trimmed))) {
          pushSym(m[1], 'enum', i, lines[i].trim(), { hintIdx: lines[i].indexOf('type ') + 5 });
        } else if ((m = /^(?:pub\s+)?(type|alias)\s+([A-Za-z_][A-Za-z0-9_-]*)/.exec(trimmed))) {
          pushSym(m[2], m[1] === 'type' ? 'struct' : 'type', i, lines[i].trim(), {
            hintIdx: lines[i].indexOf(m[1]) + m[1].length,
          });
        } else if ((m = /^(?:pub\s+)?either\s+([A-Za-z_][A-Za-z0-9_-]*)/.exec(trimmed))) {
          pushSym(m[1], 'enum', i, lines[i].trim(), { hintIdx: lines[i].indexOf('either ') + 7 });
        }
      } else if (lang === 'c' && atTopLevel) {
        if (trimmed.startsWith('#')) {
          // Function-like macro `#define MAX(a, b) ...` vs constant `#define SCALE 2` (skip empty include guards)
          const fnMacro = /^#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\(([^)]*)\)/.exec(lines[i].trim());
          if (fnMacro) {
            pushSym(fnMacro[1], 'function', i, lines[i].trim(), { hintIdx: lines[i].indexOf('define') + 6 });
          } else {
            const objMacro = /^#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\s+\S/.exec(lines[i].trim());
            if (objMacro && !objMacro[1].endsWith('_H') && !objMacro[1].endsWith('_H_')) {
              pushSym(objMacro[1], 'const', i, lines[i].trim(), { hintIdx: lines[i].indexOf('define') + 6 });
            }
          }
        } else {
          const sm =
            /^(?:typedef\s+)?(struct|enum|union)\s+(?:__attribute__\s*\(\([^)]*\)\)\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*(?:\{|$)/.exec(
              trimmed,
            );
          const anonTd = !sm
            ? /^typedef\s+(struct|union)\s*(?:__attribute__\s*\(\([^)]*\)\)\s*)?\{/.exec(trimmed)
            : null;
          if (sm && !trimmed.endsWith(';')) {
            pushSym(sm[2], sm[1] === 'enum' ? 'enum' : 'struct', i, lines[i].trim(), {
              hintIdx: lines[i].indexOf(sm[1]) + sm[1].length,
            });
          } else if (anonTd) {
            // Find matching closing `} TypeName;` for `typedef struct { ... } TypeName;`
            let d = 0;
            let foundAlias: string | null = null;
            for (let j = i; j < Math.min(lines.length, i + 64); j += 1) {
              const ln = lines[j].replace(/\/\/.*$/, '');
              for (const ch of ln) {
                if (ch === '{') d += 1;
                else if (ch === '}') d -= 1;
              }
              if (d === 0) {
                const am = /\}\s*([A-Za-z_][A-Za-z0-9_]*)\s*;/.exec(ln);
                if (am) foundAlias = am[1];
                break;
              }
            }
            if (foundAlias) {
              pushSym(foundAlias, 'struct', i, `${anonTd[1]} ${foundAlias}`, {
                hintIdx: lines[i].indexOf(anonTd[1]),
              });
            }
          } else if (!trimmed.startsWith('typedef ') && trimmed.includes('(')) {
            const fm =
              /^(?:(?:extern|static|inline|const|unsigned|signed|struct|enum|union|long|short|void|int|char|float|double|[A-Za-z_][A-Za-z0-9_]*)(?:\s*\*+\s*|\s+))+([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)\s*(\{|;)?$/.exec(
                trimmed,
              );
            if (fm) {
              const isExtern = trimmed.startsWith('extern ');
              const isProto = trimmed.endsWith(';');
              // Index definitions always, and index prototypes in `.h` (marked `isDecl: true`)
              if (!isProto || isHeader || isExtern) {
                pushSym(fm[1], 'function', i, lines[i].trim(), {
                  isDecl: isProto || isExtern,
                  isLocal: /^static\b/.test(trimmed),
                  hintIdx: lines[i].lastIndexOf(fm[1]),
                });
              }
            }
          }
        }
      }
    }

    state.braceDepth = nextDepth;
    if (externBlockDepth >= 0 && state.braceDepth < externBlockDepth) {
      externBlockDepth = -1;
    }
  }

  const knownTypes = new Set<string>();
  for (const s of symbols) {
    if (s.kind === 'struct' || s.kind === 'enum') knownTypes.add(s.name);
  }
  for (const s of symbols) {
    enrichStructMetadata(s, content, knownTypes);
    enrichEnumMetadata(s, content, knownTypes);
  }
  return symbols;
}

export function buildWorkspaceSymbolIndex(files: Record<string, string>): PolyglotSymbol[] {
  const all: PolyglotSymbol[] = [];
  for (const [file, content] of Object.entries(files)) {
    all.push(...indexFileSymbols(file, content));
  }
  // Second pass with full workspace type names so cross-file struct/ADT payloads & fields resolve cleanly
  const workspaceTypes = new Set<string>();
  for (const s of all) {
    if (s.kind === 'struct' || s.kind === 'enum') workspaceTypes.add(s.name);
  }
  for (const s of all) {
    const content = files[s.file];
    if (!content) continue;
    if (s.kind === 'struct' && !s.isDecl) enrichStructMetadata(s, content, workspaceTypes);
    else if (s.kind === 'enum' && !s.isDecl) enrichEnumMetadata(s, content, workspaceTypes);
  }
  return all;
}

export interface SymbolResolveOptions {
  currentFile: string;
  currentLang: PlaygroundLanguage;
  mode: 'hover' | 'definition';
  /** 1-based line under cursor, used in `definition` mode to jump from a `.h` prototype/extern to the real def. */
  currentLine?: number;
  /** Restrict results strictly to non-Dew exported definitions (used when resolving Dew synthetic stubs). */
  foreignOnly?: boolean;
}

/**
 * Resolve a symbol name with clean IDE precedence:
 * - Hover: same-file def > same-file decl > same-language def > same-language decl > cross-language def > cross-language decl
 * - Definition: if cursor is on a declaration/prototype, jump to same-language def > cross-language def;
 *   otherwise same-file def > same-language def > cross-language def > same-file decl.
 */
export function resolvePolyglotSymbol(
  symbols: readonly PolyglotSymbol[],
  name: string,
  options: SymbolResolveOptions,
): PolyglotSymbol | null {
  let candidates = symbols.filter((s) => s.name === name);
  if (options.foreignOnly) {
    candidates = candidates.filter((s) => s.language !== 'dew' && !s.isDecl);
  }
  if (candidates.length === 0) return null;

  const onCurrentDecl =
    options.mode === 'definition' &&
    options.currentLine !== undefined &&
    candidates.some((s) => s.file === options.currentFile && s.line === options.currentLine && s.isDecl);

  const score = (s: PolyglotSymbol): number => {
    const sameFile = s.file === options.currentFile;
    const sameLang = s.language === options.currentLang;
    const isDef = !s.isDecl;

    if (options.mode === 'hover') {
      if (sameFile && isDef) return 100;
      if (sameFile && !isDef) return 90;
      if (sameLang && isDef) return 80;
      if (sameLang && !isDef) return 70;
      if (isDef && !s.isLocal) return 60;
      if (isDef) return 50;
      return 30;
    }

    // mode === 'definition'
    if (onCurrentDecl) {
      // Cursor is on a prototype / extern declaration — jump to the real definition!
      if (sameLang && !sameFile && isDef) return 100;
      if (!sameFile && isDef && !s.isLocal) return 90;
      if (sameFile && isDef) return 85;
      return 20;
    }
    if (sameFile && isDef) return 100;
    if (sameLang && isDef) return 90;
    if (isDef && !s.isLocal) return 80;
    if (sameFile && !isDef) return 70;
    if (sameLang && !isDef) return 60;
    return 30;
  };

  let best = candidates[0];
  let bestScore = score(best);
  for (let i = 1; i < candidates.length; i += 1) {
    const sc = score(candidates[i]);
    if (sc > bestScore) {
      best = candidates[i];
      bestScore = sc;
    }
  }
  return best;
}

export function formatPolyglotHover(sym: PolyglotSymbol): string {
  const fence = sym.language === 'dew' ? 'dew' : sym.language;
  const parts = [`**${sym.languageLabel}** · \`${sym.file}:${sym.line}\``];
  if (sym.fields && sym.fields.length > 0 && sym.layoutSummary) {
    const fieldLines = sym.fields.map((f) => `  ${f.name}: ${f.rawType}  // +${f.offset} (${f.size}B)`);
    parts.push(`\`\`\`${fence}\n${sym.signature} {\n${fieldLines.join('\n')}\n}\n\`\`\``);
    parts.push(`*Layout:* \`${sym.layoutSummary}\` *(shared across languages)*`);
  } else if (sym.variants && sym.variants.length > 0 && sym.layoutSummary) {
    const varLines = sym.variants.map((v) => {
      if (v.form === 'unit') {
        return `  ${v.name}${v.tag !== undefined ? ` = ${v.tag}` : ''}`;
      }
      if (v.form === 'tuple' && v.tupleTypes) {
        return `  ${v.name}(${v.tupleTypes.map((t) => t.rawType).join(', ')})`;
      }
      if (v.form === 'named' && v.namedFields) {
        return `  ${v.name} { ${v.namedFields.map((f) => `${f.name}: ${f.rawType}`).join(', ')} }`;
      }
      return `  ${v.name}`;
    });
    parts.push(`\`\`\`${fence}\n${sym.signature} {\n${varLines.join('\n')}\n}\n\`\`\``);
    parts.push(`*ADT Layout:* \`${sym.layoutSummary}\` *(shared across Dew, Rust, Zig, K1, Lean 4)*`);
  } else {
    parts.push(`\`\`\`${fence}\n${sym.signature}\n\`\`\``);
  }
  if (sym.doc) {
    parts.push(sym.doc);
  }
  return parts.join('\n\n');
}

// ── Synthetic Dew Stubs for Foreign-Language Declarations ────────────────────

function mapForeignTypeToDew(rawType: string, knownTypes?: ReadonlySet<string>): string {
  const cleaned = rawType
    .replace(/\bcallconv\s*\([^)]*\)/g, ' ')
    .replace(/^!/, '')
    .replace(/\b(?:const|mut|struct|enum|union|volatile|restrict|signed)\b/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  if (!cleaned || cleaned === 'void' || cleaned === 'unit' || cleaned === 'Unit' || cleaned === '()') return 'Unit';
  if (
    cleaned.includes('*') ||
    cleaned.startsWith('&') ||
    cleaned.endsWith('[]') ||
    /^(?:Box|Arc|Rc|Weak|NonNull)\s*</.test(cleaned)
  ) {
    return 'USize';
  }
  if (knownTypes && /^[A-Za-z_][A-Za-z0-9_]*$/.test(cleaned) && knownTypes.has(cleaned)) {
    return cleaned;
  }
  switch (cleaned) {
    case 'bool':
    case 'Bool':
    case '_Bool':
      return 'Bool';
    case 'u8':
    case 'UInt8':
    case 'uint8_t':
    case 'unsigned char':
    case 'byte':
      return 'U8';
    case 'i8':
    case 'Int8':
    case 'int8_t':
    case 'char':
    case 'c_char':
      return 'I8';
    case 'u16':
    case 'UInt16':
    case 'uint16_t':
    case 'unsigned short':
    case 'unsigned short int':
    case 'c_ushort':
      return 'U16';
    case 'i16':
    case 'Int16':
    case 'int16_t':
    case 'short':
    case 'short int':
    case 'c_short':
      return 'I16';
    case 'u32':
    case 'UInt32':
    case 'uint32_t':
    case 'unsigned int':
    case 'unsigned':
    case 'c_uint':
      return 'U32';
    case 'i32':
    case 'Int32':
    case 'int32_t':
    case 'int':
    case 'c_int':
      return 'I32';
    case 'u64':
    case 'UInt64':
    case 'uint64_t':
    case 'unsigned long long':
    case 'unsigned long long int':
    case 'c_ulonglong':
      return 'U64';
    case 'unsigned long':
    case 'unsigned long int':
    case 'c_ulong':
      return 'U32';
    case 'i64':
    case 'Int64':
    case 'int64_t':
    case 'long long':
    case 'long long int':
    case 'c_longlong':
      return 'I64';
    case 'long':
    case 'long int':
    case 'c_long':
      return 'I32';
    case 'usize':
    case 'USize':
    case 'size_t':
    case 'size':
    case 'uintptr_t':
      return 'USize';
    case 'isize':
    case 'ISize':
    case 'ssize_t':
    case 'ptrdiff_t':
    case 'intptr_t':
      return 'ISize';
    case 'f16':
      return 'F16';
    case 'f32':
    case 'float':
      return 'F32';
    case 'f64':
    case 'Float':
    case 'double':
      return 'F64';
    case 'Nat':
      return 'MathNat';
    case 'Int':
      return 'MathInt';
    default:
      return 'I64';
  }
}

const DEW_RESERVED = new Set([
  'fn', 'pub', 'local', 'let', 'mut', 'var', 'const', 'static', 'struct', 'enum', 'type',
  'opaque', 'match', 'if', 'else', 'while', 'for', 'in', 'break', 'continue', 'return',
  'guard', 'panic', 'recursive', 'extern', 'export', 'freestanding', 'spawn', 'join',
  'test', 'bench', 'requires', 'returns', 'invariant', 'decreases', 'prove', 'assume',
  'proof', 'spec', 'lemma', 'theorem', 'forall', 'old', 'by', 'bmc', 'is', 'as',
  'unsafe', 'true', 'false', 'null',
]);

function sanitizeIdent(raw: string, fallback: string): string {
  const clean = raw.replace(/[^A-Za-z0-9_]/g, '_');
  if (!clean || /^[0-9]/.test(clean)) return fallback;
  return DEW_RESERVED.has(clean) ? `${clean}_` : clean;
}

function splitTopLevelDelim(text: string, isDelim: (ch: string) => boolean): string[] {
  const trimmed = text.trim();
  if (!trimmed) return [];
  const out: string[] = [];
  let depth = 0;
  let cur = '';
  for (let i = 0; i < trimmed.length; i += 1) {
    const ch = trimmed[i];
    if (ch === '(' || ch === '[' || ch === '<' || ch === '{') depth += 1;
    else if (ch === ')' || ch === ']' || ch === '}' || (ch === '>' && trimmed[i - 1] !== '-')) {
      depth = Math.max(0, depth - 1);
    } else if (depth === 0 && isDelim(ch)) {
      if (cur.trim()) out.push(cur.trim());
      cur = '';
      continue;
    }
    cur += ch;
  }
  if (cur.trim()) out.push(cur.trim());
  return out;
}

function splitTopLevelParams(paramList: string): string[] {
  const trimmed = paramList.trim();
  if (!trimmed || trimmed === 'void') return [];
  return splitTopLevelDelim(trimmed, (ch) => ch === ',');
}

function parseForeignFnStub(sym: PolyglotSymbol, knownTypes?: ReadonlySet<string>): string | null {
  const sig = sym.signature;
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(sym.name)) return null;

  if (sym.language === 'rust') {
    const m = new RegExp(`\\bfn\\s+${sym.name}\\s*(?:<[^>]*>)?\\s*\\(([^)]*)\\)(?:\\s*->\\s*([^{;]+))?`).exec(sig);
    if (!m) return null;
    const params = splitTopLevelParams(m[1]).map((p, idx) => {
      const colon = p.indexOf(':');
      if (colon < 0) return `p${idx}: I64`;
      const pName = sanitizeIdent(p.slice(0, colon).replace(/\bmut\b/g, '').trim(), `p${idx}`);
      const pType = mapForeignTypeToDew(p.slice(colon + 1), knownTypes);
      return `${pName}: ${pType}`;
    });
    const ret = m[2] ? mapForeignTypeToDew(m[2], knownTypes) : 'Unit';
    return `    fn ${sym.name}(${params.join(', ')}) -> ${ret}`;
  }

  if (sym.language === 'zig') {
    const m = new RegExp(`\\bfn\\s+${sym.name}\\s*\\(([^)]*)\\)\\s*([^{;]+)`).exec(sig);
    if (!m) return null;
    const params = splitTopLevelParams(m[1]).map((p, idx) => {
      const colon = p.indexOf(':');
      if (colon < 0) return `p${idx}: I64`;
      const pName = sanitizeIdent(p.slice(0, colon).replace(/\bcomptime\b/g, '').trim(), `p${idx}`);
      const pType = mapForeignTypeToDew(p.slice(colon + 1), knownTypes);
      return `${pName}: ${pType}`;
    });
    const ret = mapForeignTypeToDew(m[2], knownTypes);
    return `    fn ${sym.name}(${params.join(', ')}) -> ${ret}`;
  }

  if (sym.language === 'k1') {
    const m = new RegExp(`\\bfn\\s+${sym.name}\\s*(?:\\[[^\\]]*\\])?\\s*\\(([^)]*)\\)(?:\\s*:\\s*([^{;]+))?`).exec(sig);
    if (!m) return null;
    const params = splitTopLevelParams(m[1]).map((p, idx) => {
      const colon = p.indexOf(':');
      if (colon < 0) return `p${idx}: I64`;
      const pName = sanitizeIdent(p.slice(0, colon).trim(), `p${idx}`);
      const pType = mapForeignTypeToDew(p.slice(colon + 1), knownTypes);
      return `${pName}: ${pType}`;
    });
    const ret = m[2] ? mapForeignTypeToDew(m[2], knownTypes) : 'Unit';
    return `    fn ${sym.name}(${params.join(', ')}) -> ${ret}`;
  }

  if (sym.language === 'c') {
    const m = new RegExp(`^(.*?)\\b${sym.name}\\s*\\(([^)]*)\\)`).exec(sig);
    if (!m) return null;
    const ret = mapForeignTypeToDew(m[1].replace(/\b(?:static|inline|extern)\b/g, ''), knownTypes);
    const params = splitTopLevelParams(m[2])
      .map((p, idx) => {
        if (p === '...') return null;
        const clean = p.trim();
        // Handle unnamed `struct Foo` / `enum Bar` parameter without splitting `struct` from `Foo`
        if (/^(?:const\s+)?(?:struct|enum|union)\s+[A-Za-z_][A-Za-z0-9_]*$/.test(clean)) {
          return `p${idx}: I64`;
        }
        const pm = /^(.*?)([A-Za-z_][A-Za-z0-9_]*)(?:\s*\[\s*\])?$/.exec(clean);
        if (pm && pm[1].trim() && !/^(?:const|struct|enum|union|unsigned|signed|long|short)$/.test(pm[1].trim())) {
          return `${sanitizeIdent(pm[2], `p${idx}`)}: ${mapForeignTypeToDew(pm[1], knownTypes)}`;
        }
        return `p${idx}: ${mapForeignTypeToDew(clean, knownTypes)}`;
      })
      .filter((x): x is string => x !== null);
    return `    fn ${sym.name}(${params.join(', ')}) -> ${ret}`;
  }

  if (sym.language === 'lean') {
    const afterNameIdx = sig.indexOf(sym.name);
    const rest = afterNameIdx >= 0 ? sig.slice(afterNameIdx + sym.name.length) : '';
    const params: string[] = [];
    const binderRe = /\(([^():]+):([^)]+)\)/g;
    let bm: RegExpExecArray | null;
    let idx = 0;
    while ((bm = binderRe.exec(rest)) !== null) {
      const names = bm[1].trim().split(/\s+/).filter(Boolean);
      const dewTy = mapForeignTypeToDew(bm[2], knownTypes);
      for (const n of names) {
        params.push(`${sanitizeIdent(n, `p${idx}`)}: ${dewTy}`);
        idx += 1;
      }
    }
    const withoutBinders = rest.replace(/\([^)]*\)/g, '').replace(/\{[^}]*\}/g, '').replace(/\[[^\]]*\]/g, '');
    const retMatch = /:\s*([^:=]+?)(?::=|$)/.exec(withoutBinders);
    const ret = retMatch ? mapForeignTypeToDew(retMatch[1], knownTypes) : 'Unit';
    return `    fn ${sym.name}(${params.join(', ')}) -> ${ret}`;
  }

  return null;
}

function dewScalarLayoutWasm32(dewType: string): { size: number; align: number } {
  const arrM = /^\[(.+);\s*(\d+)\]$/.exec(dewType.trim());
  if (arrM) {
    const elem = dewScalarLayoutWasm32(arrM[1]);
    const cnt = Number.parseInt(arrM[2], 10);
    const stride = Math.ceil(elem.size / elem.align) * elem.align;
    return { size: stride * cnt, align: elem.align };
  }
  switch (dewType) {
    case 'Bool':
    case 'U8':
    case 'I8':
      return { size: 1, align: 1 };
    case 'U16':
    case 'I16':
    case 'F16':
      return { size: 2, align: 2 };
    case 'U32':
    case 'I32':
    case 'F32':
    case 'USize':
    case 'ISize':
      return { size: 4, align: 4 };
    case 'U64':
    case 'I64':
    case 'F64':
      return { size: 8, align: 8 };
    default:
      return { size: 8, align: 8 };
  }
}

function alignUp(v: number, align: number): number {
  if (align <= 1) return v;
  return Math.ceil(v / align) * align;
}

function computeStructLayout(
  rawFields: Array<{ name: string; rawType: string; dewType: string }>,
  repr: string,
): { fields: PolyglotStructField[]; size: number; align: number } {
  const n = rawFields.length;
  const sizes = rawFields.map((f) => dewScalarLayoutWasm32(f.dewType));
  const offsets = new Array<number>(n).fill(0);
  let totalSize = 0;
  let maxAlign = 1;

  if (repr === 'union') {
    for (let i = 0; i < n; i += 1) {
      offsets[i] = 0;
      if (sizes[i].size > totalSize) totalSize = sizes[i].size;
      if (sizes[i].align > maxAlign) maxAlign = sizes[i].align;
    }
    totalSize = alignUp(totalSize, maxAlign);
  } else if (repr === 'packed') {
    let cur = 0;
    for (let i = 0; i < n; i += 1) {
      offsets[i] = cur;
      cur += sizes[i].size;
    }
    totalSize = cur;
    maxAlign = 1;
  } else if (repr === 'rust' || repr === 'zig') {
    const order = Array.from({ length: n }, (_, i) => i);
    order.sort((a, b) => {
      if (sizes[b].align !== sizes[a].align) return sizes[b].align - sizes[a].align;
      if (repr === 'rust' && sizes[b].size !== sizes[a].size) return sizes[b].size - sizes[a].size;
      return a - b;
    });
    let cur = 0;
    for (const idx of order) {
      const al = sizes[idx].align;
      cur = alignUp(cur, al);
      offsets[idx] = cur;
      cur += sizes[idx].size;
      if (al > maxAlign) maxAlign = al;
    }
    totalSize = alignUp(cur, maxAlign);
  } else {
    let cur = 0;
    for (let i = 0; i < n; i += 1) {
      const al = sizes[i].align;
      cur = alignUp(cur, al);
      offsets[i] = cur;
      cur += sizes[i].size;
      if (al > maxAlign) maxAlign = al;
    }
    totalSize = alignUp(cur, maxAlign);
  }

  return {
    fields: rawFields.map((f, i) => ({
      name: f.name,
      rawType: f.rawType,
      dewType: f.dewType,
      offset: offsets[i],
      size: sizes[i].size,
      align: sizes[i].align,
    })),
    size: totalSize,
    align: maxAlign,
  };
}

function extractBraceBody(
  lines: string[],
  startLineIdx: number,
  includeNested = false,
): string | null {
  let body = '';
  let depth = 0;
  let started = false;
  for (let i = startLineIdx; i < Math.min(lines.length, startLineIdx + 64); i += 1) {
    const line = lines[i].replace(/\/\/.*$/, '');
    for (let j = 0; j < line.length; j += 1) {
      const ch = line[j];
      if (ch === '{') {
        if (started) body += ch;
        depth += 1;
        started = true;
      } else if (ch === '}') {
        depth -= 1;
        if (depth === 0 && started) return body;
        if (started) body += ch;
      } else if (started && (includeNested ? depth >= 1 : depth === 1)) {
        body += ch;
      }
    }
    if (started && (includeNested ? depth >= 1 : depth === 1)) body += '\n';
  }
  return null;
}

function enrichStructMetadata(
  sym: PolyglotSymbol,
  fileContent: string,
  knownTypes?: ReadonlySet<string>,
): void {
  if (sym.kind !== 'struct' || sym.isDecl) return;
  const lines = fileContent.split(/\r?\n/);
  const lineIdx = sym.line - 1;
  if (lineIdx < 0 || lineIdx >= lines.length) return;

  const headerContext = lines.slice(Math.max(0, lineIdx - 3), lineIdx + 1).join('\n');
  let repr = 'C';
  if (sym.language === 'rust') {
    if (/#\[\s*repr\s*\(\s*C\s*\)\s*\]/.test(headerContext)) repr = 'C';
    else if (/#\[\s*repr\s*\(\s*packed\s*\)\s*\]/.test(headerContext)) repr = 'packed';
    else repr = 'rust';
  } else if (sym.language === 'zig') {
    if (/\bunion\b/.test(lines[lineIdx])) repr = 'union';
    else if (/extern\s+"rust"\s+struct\b/.test(headerContext)) repr = 'rust';
    else if (/\bextern\s+struct\b/.test(headerContext)) repr = 'C';
    else if (/\bpacked\s+struct\b/.test(headerContext)) repr = 'packed';
    else repr = 'zig';
  } else if (sym.language === 'k1') {
    repr = /@repr\s*\(\s*rust\s*\)/.test(headerContext) ? 'rust' : 'k1';
  } else if (sym.language === 'lean') {
    repr = /@\[\s*repr\s*\(\s*rust\s*\)\s*\]/.test(headerContext) ? 'rust' : 'C';
  } else if (sym.language === 'dew') {
    const rm = /#repr\s*\(\s*([A-Za-z_]+)\s*\)/.exec(headerContext);
    repr = rm ? rm[1] : 'C';
  } else if (sym.language === 'c') {
    if (/\bunion\b/.test(lines[lineIdx])) repr = 'union';
    else if (/__attribute__\s*\(\(\s*packed\s*\)\)/.test(headerContext)) repr = 'packed';
    else if (/__attribute__\s*\(\(\s*repr_rust\s*\)\)/.test(headerContext)) repr = 'rust';
    else repr = 'C';
  }

  const rawFields: Array<{ name: string; rawType: string; dewType: string }> = [];

  if (sym.language === 'lean') {
    for (let i = lineIdx + 1; i < Math.min(lines.length, lineIdx + 48); i += 1) {
      const ln = lines[i].replace(/--.*$/, '');
      if (!ln.trim()) {
        if (rawFields.length > 0) break;
        continue;
      }
      if (!/^\s+/.test(ln)) break;
      const fm = /^\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+)$/.exec(ln.trim() ? ln : '');
      if (fm) {
        rawFields.push({ name: fm[1], rawType: fm[2].trim(), dewType: mapForeignTypeToDew(fm[2], knownTypes) });
      }
    }
  } else {
    const body = extractBraceBody(lines, lineIdx);
    if (!body) return;
    const cleanBody = body.replace(/\/\*[\s\S]*?\*\//g, ' ');
    if (sym.language === 'c') {
      for (const stmt of cleanBody.split(';')) {
        const s = stmt.trim();
        if (!s || s.includes(':')) continue; // skip bitfields
        const arrM = /^(.*?)([A-Za-z_][A-Za-z0-9_]*)\s*\[\s*(\d+)\s*\]$/.exec(s);
        if (arrM && arrM[1].trim()) {
          const elemDew = mapForeignTypeToDew(arrM[1], knownTypes);
          rawFields.push({ name: arrM[2], rawType: `${arrM[1].trim()}[${arrM[3]}]`, dewType: `[${elemDew}; ${arrM[3]}]` });
          continue;
        }
        const fm = /^(.*?)([A-Za-z_][A-Za-z0-9_]*)$/.exec(s);
        if (fm && fm[1].trim()) {
          rawFields.push({ name: fm[2], rawType: fm[1].trim(), dewType: mapForeignTypeToDew(fm[1], knownTypes) });
        }
      }
    } else if (sym.language === 'dew') {
      for (const part of cleanBody.split(/[;\n]/)) {
        const s = part.trim().replace(/^mut\s+/, '');
        const fm = /^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+)$/.exec(s);
        if (fm) {
          rawFields.push({ name: fm[1], rawType: fm[2].trim(), dewType: fm[2].trim() });
        }
      }
    } else {
      // Rust, Zig, K1: `name: Type` separated by `,` or newline
      for (const part of splitTopLevelParams(cleanBody.replace(/\n/g, ','))) {
        const s = part
          .replace(/#\[[^\]]*\]/g, '')
          .replace(/^pub(?:\([^)]*\))?\s+/, '')
          .replace(/=[^,]+$/, '')
          .trim();
        const fm = /^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+)$/.exec(s);
        if (fm) {
          const rawTy = fm[2].trim();
          const arrM = /^\[([^;]+);\s*(\d+)\]$/.exec(rawTy);
          const dewTy = arrM
            ? `[${mapForeignTypeToDew(arrM[1], knownTypes)}; ${arrM[2]}]`
            : mapForeignTypeToDew(rawTy, knownTypes);
          rawFields.push({ name: fm[1], rawType: rawTy, dewType: dewTy });
        }
      }
    }
  }

  if (rawFields.length === 0) return;
  const layout = computeStructLayout(rawFields, repr);
  sym.repr = repr;
  sym.fields = layout.fields;
  sym.layoutSummary = `repr(${repr}) · ${layout.size} B · align ${layout.align}`;
}

function enrichEnumMetadata(
  sym: PolyglotSymbol,
  fileContent: string,
  knownTypes?: ReadonlySet<string>,
): void {
  if (sym.kind !== 'enum' || sym.isDecl || sym.language === 'c') return;
  const lines = fileContent.split(/\r?\n/);
  const lineIdx = sym.line - 1;
  if (lineIdx < 0 || lineIdx >= lines.length) return;

  const headerContext = lines.slice(Math.max(0, lineIdx - 3), lineIdx + 1).join('\n');
  let repr = 'rust';
  let tagSize = 1;
  if (sym.language === 'rust') {
    if (/#\[\s*repr\s*\(\s*(?:C|u32|i32)\s*\)\s*\]/.test(headerContext)) {
      repr = 'C';
      tagSize = 4;
    } else if (/#\[\s*repr\s*\(\s*(?:u16|i16)\s*\)\s*\]/.test(headerContext)) {
      repr = 'rust';
      tagSize = 2;
    } else {
      repr = 'rust';
      tagSize = 1;
    }
  } else if (sym.language === 'zig') {
    repr = 'zig';
    if (/\b(?:enum|union\s*\(\s*enum)\s*\(\s*(?:u32|i32)\s*\)/.test(headerContext)) tagSize = 4;
    else if (/\b(?:enum|union\s*\(\s*enum)\s*\(\s*(?:u16|i16)\s*\)/.test(headerContext)) tagSize = 2;
    else tagSize = 1;
  } else if (sym.language === 'k1') {
    repr = /@repr\s*\(\s*rust\s*\)/.test(headerContext) ? 'rust' : 'k1';
    tagSize = 1;
  } else if (sym.language === 'lean') {
    repr = /@\[\s*repr\s*\(\s*rust\s*\)\s*\]/.test(headerContext) ? 'rust' : 'C';
    tagSize = repr === 'rust' ? 1 : 4;
  } else if (sym.language === 'dew') {
    const rm = /#repr\s*\(\s*([A-Za-z_]+)\s*\)/.exec(headerContext);
    repr = rm ? rm[1] : 'C';
    tagSize = repr === 'rust' || repr === 'zig' || repr === 'k1' ? 1 : 4;
  }

  const variants: PolyglotEnumVariant[] = [];
  let nextTag = 0;

  if (sym.language === 'lean') {
    for (let i = lineIdx + 1; i < Math.min(lines.length, lineIdx + 48); i += 1) {
      const ln = lines[i].replace(/--.*$/, '');
      if (!ln.trim()) {
        if (variants.length > 0) break;
        continue;
      }
      if (!/^\s*\|/.test(ln)) break;
      const body = ln.replace(/^\s*\|\s*/, '').trim();
      const nm = /^([A-Za-z_][A-Za-z0-9_]*)(.*)$/.exec(body);
      if (!nm) continue;
      const vName = nm[1];
      const rest = nm[2].trim();
      const binderTypes: Array<{ rawType: string; dewType: string }> = [];
      const bRe = /\([^():]+:\s*([^)]+)\)/g;
      let bm: RegExpExecArray | null;
      while ((bm = bRe.exec(rest)) !== null) {
        binderTypes.push({ rawType: bm[1].trim(), dewType: mapForeignTypeToDew(bm[1], knownTypes) });
      }
      if (binderTypes.length > 0) {
        variants.push({ name: vName, form: 'tuple', tupleTypes: binderTypes, tag: nextTag });
      } else {
        variants.push({ name: vName, form: 'unit', tag: nextTag });
      }
      nextTag += 1;
    }
  } else {
    const body = extractBraceBody(lines, lineIdx, true);
    if (!body) return;
    const cleanBody = body.replace(/\/\*[\s\S]*?\*\//g, ' ');
    const rawItems =
      sym.language === 'dew'
        ? splitTopLevelDelim(cleanBody, (ch) => ch === ';' || ch === '\n')
        : splitTopLevelParams(cleanBody.replace(/\n/g, ','));

    for (const raw of rawItems) {
      const s = raw.replace(/#\[[^\]]*\]/g, '').trim();
      if (!s) continue;
      if (sym.language === 'zig') {
        const zm = /^([A-Za-z_][A-Za-z0-9_]*)(?:\s*:\s*([^=]+))?(?:\s*=\s*(-?\d+))?$/.exec(s);
        if (!zm) continue;
        if (zm[3] !== undefined) nextTag = Number.parseInt(zm[3], 10);
        const payRaw = zm[2]?.trim();
        if (!payRaw || payRaw === 'void') {
          variants.push({ name: zm[1], form: 'unit', tag: nextTag });
        } else {
          variants.push({
            name: zm[1],
            form: 'tuple',
            tupleTypes: [{ rawType: payRaw, dewType: mapForeignTypeToDew(payRaw, knownTypes) }],
            tag: nextTag,
          });
        }
        nextTag += 1;
        continue;
      }
      // Rust, K1, Dew: `Name`, `Name = N`, `Name(T1, T2)`, `Name { f: T }` / `Name::{ f: T }`
      const namedM = /^([A-Za-z_][A-Za-z0-9_]*)\s*(?:::\s*)?\{([\s\S]*)\}$/.exec(s);
      if (namedM) {
        const fields = splitTopLevelParams(namedM[2].replace(/[;\n]/g, ','))
          .map((fp) => {
            const cleanFp = fp
              .replace(/#\[[^\]]*\]/g, '')
              .replace(/^(?:pub(?:\([^)]*\))?\s+|mut\s+)+/, '')
              .trim();
            const fm = /^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+)$/.exec(cleanFp);
            if (!fm) return null;
            return {
              name: fm[1],
              rawType: fm[2].trim(),
              dewType:
                sym.language === 'dew' ? fm[2].trim() : mapForeignTypeToDew(fm[2], knownTypes),
            };
          })
          .filter((x): x is { name: string; rawType: string; dewType: string } => x !== null);
        variants.push({ name: namedM[1], form: 'named', namedFields: fields, tag: nextTag });
        nextTag += 1;
        continue;
      }
      const tupM = /^([A-Za-z_][A-Za-z0-9_]*)\s*\(([\s\S]*)\)$/.exec(s);
      if (tupM) {
        const tys = splitTopLevelParams(tupM[2]).map((tp) => ({
          rawType: tp.trim(),
          dewType: sym.language === 'dew' ? tp.trim() : mapForeignTypeToDew(tp, knownTypes),
        }));
        variants.push({ name: tupM[1], form: 'tuple', tupleTypes: tys, tag: nextTag });
        nextTag += 1;
        continue;
      }
      const unitM = /^([A-Za-z_][A-Za-z0-9_]*)(?:\s*=\s*(-?\d+))?$/.exec(s);
      if (unitM) {
        if (unitM[2] !== undefined) nextTag = Number.parseInt(unitM[2], 10);
        variants.push({ name: unitM[1], form: 'unit', tag: nextTag });
        nextTag += 1;
      }
    }
  }

  if (variants.length === 0) return;
  const isUnit = variants.every((v) => v.form === 'unit');
  let maxPaySize = 0;
  let maxPayAlign = 1;
  for (const v of variants) {
    if (v.form === 'tuple' && v.tupleTypes) {
      let cur = 0;
      let valAl = 1;
      for (const t of v.tupleTypes) {
        const l = dewScalarLayoutWasm32(t.dewType);
        cur = alignUp(cur, l.align) + l.size;
        if (l.align > valAl) valAl = l.align;
      }
      const sz = alignUp(cur, valAl);
      if (sz > maxPaySize) maxPaySize = sz;
      if (valAl > maxPayAlign) maxPayAlign = valAl;
    } else if (v.form === 'named' && v.namedFields) {
      const lay = computeStructLayout(v.namedFields, repr);
      if (lay.size > maxPaySize) maxPaySize = lay.size;
      if (lay.align > maxPayAlign) maxPayAlign = lay.align;
    }
  }
  const totalAlign = Math.max(tagSize, isUnit ? tagSize : maxPayAlign);
  const payOff = isUnit ? 0 : alignUp(tagSize, maxPayAlign);
  const totalSize = isUnit ? tagSize : alignUp(payOff + maxPaySize, totalAlign);

  sym.repr = repr;
  sym.variants = variants;
  sym.isUnitEnum = isUnit;
  sym.layoutSummary = isUnit
    ? `unit enum · ${tagSize} B tag · ${variants.length} variants`
    : `repr(${repr}) · ${totalSize} B · align ${totalAlign} (tag ${tagSize}B, payload +${payOff})`;
}

export function buildPolyglotDewStubs(files: Record<string, string>): string {
  const allSyms = buildWorkspaceSymbolIndex(files);
  const dewDeclared = new Set<string>();
  const knownTypes = new Set<string>();
  for (const s of allSyms) {
    if (s.language === 'dew') dewDeclared.add(s.name);
    if ((s.kind === 'struct' || s.kind === 'enum') && !s.isDecl && !s.isLocal) {
      knownTypes.add(s.name);
    }
  }

  const emittedTypes = new Set<string>();
  const emittedFns = new Set<string>();
  const typeDecls: string[] = [];
  const externFnLines: string[] = [];
  const lemmaDecls: string[] = [];

  for (const s of allSyms) {
    if (s.language === 'dew') continue;
    if (s.isDecl || s.isLocal) continue;
    if (dewDeclared.has(s.name)) continue;
    if (s.name === 'main') continue;

    if (s.kind === 'enum' && s.language !== 'c') {
      if (emittedTypes.has(s.name) || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(s.name)) continue;
      emittedTypes.add(s.name);
      if (s.variants && s.variants.length > 0) {
        const reprAttr = !s.isUnitEnum && s.repr ? `#repr(${s.repr})\n` : '';
        const varLines = s.variants.map((v) => {
          const vn = sanitizeIdent(v.name, 'Variant');
          if (v.form === 'unit') return `    ${vn};`;
          if (v.form === 'tuple' && v.tupleTypes && v.tupleTypes.length > 0) {
            return `    ${vn}(${v.tupleTypes.map((t) => t.dewType).join(', ')});`;
          }
          if (v.form === 'named') {
            if (v.namedFields && v.namedFields.length > 0) {
              const flds = v.namedFields.map((f) => `${sanitizeIdent(f.name, 'field')}: ${f.dewType}`).join('; ');
              return `    ${vn} { ${flds} };`;
            }
            return `    ${vn} {};`;
          }
          return `    ${vn};`;
        });
        typeDecls.push(`${reprAttr}enum ${s.name} {\n${varLines.join('\n')}\n}`);
      }
      continue;
    }

    if (s.kind === 'struct' || s.kind === 'type') {
      if (emittedTypes.has(s.name) || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(s.name)) continue;
      emittedTypes.add(s.name);
      if (s.fields && s.fields.length > 0) {
        const reprAttr = s.repr ? `#repr(${s.repr})\n` : '#repr(C)\n';
        const fieldLines = s.fields.map((f) => `    ${sanitizeIdent(f.name, 'field')}: ${f.dewType};`);
        typeDecls.push(`${reprAttr}struct ${s.name} {\n${fieldLines.join('\n')}\n}`);
      } else {
        typeDecls.push(`struct ${s.name} {\n    _raw: U64\n}`);
      }
      continue;
    }

    if (s.kind === 'theorem') {
      if (emittedFns.has(s.name) || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(s.name)) continue;
      emittedFns.add(s.name);
      const stub = parseForeignFnStub(s, knownTypes);
      if (stub) {
        const paramsMatch = /\(([^)]*)\)/.exec(stub);
        const paramStr = paramsMatch ? paramsMatch[1] : '';
        lemmaDecls.push(`lemma ${s.name}(${paramStr}) {\n    prove true\n}`);
      }
      continue;
    }

    if (s.kind === 'function') {
      if (emittedFns.has(s.name)) continue;
      const line = parseForeignFnStub(s, knownTypes);
      if (line) {
        emittedFns.add(s.name);
        externFnLines.push(line);
      }
    }
  }

  const sections: string[] = [];
  if (typeDecls.length > 0) sections.push(typeDecls.join('\n\n'));
  if (externFnLines.length > 0) sections.push(`extern "C" {\n${externFnLines.join('\n')}\n}`);
  if (lemmaDecls.length > 0) sections.push(lemmaDecls.join('\n\n'));
  return sections.length > 0 ? `${sections.join('\n\n')}\n` : '';
}
