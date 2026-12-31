/**
 * Small, dependency-free syntax highlighter for short Rust / Zig / C / Lean
 * snippets on the marketing pages. Dew snippets use `highlightDew`.
 * Emits the shared `.dew-*` token classes so colours follow the brand theme.
 */
import { highlightDew } from './highlight';

export type PolyLang = 'dew' | 'rust' | 'zig' | 'c' | 'lean';

const KEYWORDS: Record<Exclude<PolyLang, 'dew'>, string[]> = {
  rust: [
    'as', 'break', 'const', 'continue', 'crate', 'else', 'enum', 'extern', 'false', 'fn', 'for', 'if', 'impl',
    'in', 'let', 'loop', 'match', 'mod', 'move', 'mut', 'pub', 'ref', 'return', 'self', 'Self', 'static',
    'struct', 'super', 'trait', 'true', 'type', 'unsafe', 'use', 'where', 'while',
  ],
  zig: [
    'align', 'and', 'break', 'const', 'continue', 'defer', 'else', 'enum', 'error', 'export', 'extern', 'false',
    'fn', 'for', 'if', 'inline', 'or', 'packed', 'pub', 'return', 'struct', 'switch', 'true', 'try', 'union',
    'unreachable', 'var', 'while', 'comptime', 'null', 'undefined', 'orelse', 'catch',
  ],
  c: [
    'break', 'case', 'char', 'const', 'continue', 'default', 'do', 'double', 'else', 'enum', 'extern', 'float',
    'for', 'if', 'int', 'long', 'return', 'short', 'signed', 'sizeof', 'static', 'struct', 'switch', 'typedef',
    'union', 'unsigned', 'void', 'while', 'bool', '#include', '#define', '#pragma',
  ],
  lean: [
    'def', 'theorem', 'lemma', 'structure', 'inductive', 'where', 'match', 'with', 'fun', 'let', 'in', 'if',
    'then', 'else', 'by', 'do', 'namespace', 'end', 'open', 'instance', 'class', 'deriving', 'return', 'abbrev',
  ],
};

const TYPES = new Set([
  'i8', 'i16', 'i32', 'i64', 'isize', 'u8', 'u16', 'u32', 'u64', 'usize', 'f32', 'f64', 'bool', 'void', 'str',
  'int8_t', 'int16_t', 'int32_t', 'int64_t', 'uint8_t', 'uint16_t', 'uint32_t', 'uint64_t', 'size_t',
  'Nat', 'Int', 'UInt8', 'UInt16', 'UInt32', 'UInt64', 'Int32', 'Int64', 'Float', 'Bool', 'String',
]);

function esc(s: string): string {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

export function highlightPoly(source: string, lang: PolyLang): string {
  if (lang === 'dew') return highlightDew(source);
  const kw = new Set(KEYWORDS[lang]);
  const lineComment = lang === 'lean' ? '--' : '//';
  let out = '';
  let i = 0;
  const n = source.length;
  while (i < n) {
    const ch = source[i];
    // Line comments.
    if (source.startsWith(lineComment, i)) {
      let j = source.indexOf('\n', i);
      if (j < 0) j = n;
      out += `<span class="dew-cmt">${esc(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    // Block comments (C / Rust).
    if ((lang === 'c' || lang === 'rust') && source.startsWith('/*', i)) {
      let j = source.indexOf('*/', i + 2);
      j = j < 0 ? n : j + 2;
      out += `<span class="dew-cmt">${esc(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    // Strings and chars.
    if (ch === '"' || (ch === "'" && lang !== 'rust')) {
      let j = i + 1;
      while (j < n && source[j] !== ch && source[j] !== '\n') j += source[j] === '\\' ? 2 : 1;
      j = Math.min(n, j + 1);
      out += `<span class="dew-str">${esc(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    // Attributes / decorators.
    if ((lang === 'rust' && source.startsWith('#[', i)) || (lang === 'lean' && source.startsWith('@[', i))) {
      let j = source.indexOf(']', i);
      j = j < 0 ? n : j + 1;
      out += `<span class="dew-attr">${esc(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    if (lang === 'zig' && ch === '@' && /[A-Za-z]/.test(source[i + 1] ?? '')) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_]/.test(source[j])) j++;
      out += `<span class="dew-attr">${esc(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    // Numbers.
    if (/[0-9]/.test(ch) && !/[A-Za-z0-9_]/.test(source[i - 1] ?? '')) {
      let j = i;
      while (j < n && /[0-9A-Za-z_.]/.test(source[j])) j++;
      out += `<span class="dew-num">${esc(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    // Identifiers / keywords (C preprocessor directives included).
    if (/[A-Za-z_#]/.test(ch)) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_]/.test(source[j])) j++;
      const word = source.slice(i, j);
      let k = j;
      while (k < n && source[k] === ' ') k++;
      if (kw.has(word)) out += `<span class="dew-kw">${esc(word)}</span>`;
      else if (TYPES.has(word) || /^[A-Z][A-Za-z0-9]*$/.test(word)) out += `<span class="dew-ty">${esc(word)}</span>`;
      else if (source[k] === '(' || source[k] === '!') out += `<span class="dew-fn">${esc(word)}</span>`;
      else out += esc(word);
      i = j;
      continue;
    }
    out += esc(ch);
    i++;
  }
  return out;
}
