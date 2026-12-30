/**
 * Lightweight browser-side C99 preprocessor for the Dewdrop polyglot playground.
 *
 * `dewdrop.wasm` invokes the compiler core directly (while the native `dew cc`
 * driver runs `tooling/common/c_pp.dew` ahead of it). This module provides
 * `#include`, `#define` (object & function-like macros), `#undef`, `#pragma once`,
 * and `#if`/`#ifdef`/`#ifndef`/`#elif`/`#else`/`#endif` support in the browser,
 * while tracking exact source line mapping so compiler diagnostics point back
 * to the user's original `.c` / `.h` lines.
 */

interface MacroDef {
  params: string[] | null;
  variadic: boolean;
  body: string;
}

export interface LineOrigin {
  file: string;
  line: number; // 0-based line index in original file
}

export interface PreprocessedCFile {
  code: string;
  lineMap: LineOrigin[];
  errors: Array<{ file: string; line: number; message: string }>;
}

function normalizePath(p: string): string {
  const parts = p.replace(/\\/g, '/').split('/');
  const out: string[] = [];
  for (const part of parts) {
    if (!part || part === '.') continue;
    if (part === '..') {
      if (out.length > 0) out.pop();
    } else {
      out.push(part);
    }
  }
  return out.join('/');
}

function dirName(p: string): string {
  const norm = normalizePath(p);
  const idx = norm.lastIndexOf('/');
  return idx >= 0 ? norm.slice(0, idx) : '';
}

function stripCommentsPreserveLines(src: string): string {
  let out = '';
  let i = 0;
  const n = src.length;
  let inStr = false;
  let inChr = false;
  let esc = false;

  while (i < n) {
    const ch = src[i];
    if (inStr) {
      out += ch;
      if (ch === '\n') {
        inStr = false;
        esc = false;
      } else if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === '"') inStr = false;
      i += 1;
      continue;
    }
    if (inChr) {
      out += ch;
      if (ch === '\n') {
        inChr = false;
        esc = false;
      } else if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === "'") inChr = false;
      i += 1;
      continue;
    }
    if (ch === '"') {
      inStr = true;
      out += ch;
      i += 1;
      continue;
    }
    if (ch === "'") {
      inChr = true;
      out += ch;
      i += 1;
      continue;
    }
    if (ch === '/' && i + 1 < n && src[i + 1] === '/') {
      while (i < n && src[i] !== '\n') i += 1;
      continue;
    }
    if (ch === '/' && i + 1 < n && src[i + 1] === '*') {
      out += ' ';
      i += 2;
      while (i < n) {
        if (src[i] === '*' && i + 1 < n && src[i + 1] === '/') {
          i += 2;
          break;
        }
        if (src[i] === '\n') out += '\n';
        i += 1;
      }
      continue;
    }
    out += ch;
    i += 1;
  }
  return out;
}

function splitLogicalLines(src: string): Array<{ text: string; startLine: number }> {
  const raw = src.replace(/\r\n?/g, '\n').split('\n');
  const out: Array<{ text: string; startLine: number }> = [];
  let i = 0;
  while (i < raw.length) {
    const startLine = i;
    let acc = raw[i];
    while (acc.endsWith('\\') && i + 1 < raw.length) {
      i += 1;
      acc = acc.slice(0, -1) + raw[i];
    }
    out.push({ text: acc, startLine });
    i += 1;
  }
  return out;
}

function parseCallArgs(text: string, openParenIdx: number): { args: string[]; endIdx: number } | null {
  let i = openParenIdx + 1;
  const n = text.length;
  let depth = 1;
  let inStr = false;
  let inChr = false;
  let esc = false;
  let cur = '';
  const args: string[] = [];

  while (i < n) {
    const ch = text[i];
    if (inStr) {
      cur += ch;
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === '"') inStr = false;
      i += 1;
      continue;
    }
    if (inChr) {
      cur += ch;
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === "'") inChr = false;
      i += 1;
      continue;
    }
    if (ch === '"') {
      inStr = true;
      cur += ch;
    } else if (ch === "'") {
      inChr = true;
      cur += ch;
    } else if (ch === '(') {
      depth += 1;
      cur += ch;
    } else if (ch === ')') {
      depth -= 1;
      if (depth === 0) {
        if (args.length > 0 || cur.trim().length > 0) args.push(cur.trim());
        return { args, endIdx: i + 1 };
      }
      cur += ch;
    } else if (ch === ',' && depth === 1) {
      args.push(cur.trim());
      cur = '';
    } else {
      cur += ch;
    }
    i += 1;
  }
  return null;
}

function substituteParams(body: string, params: string[], variadic: boolean, args: string[]): string {
  const map = new Map<string, string>();
  for (let i = 0; i < params.length; i += 1) {
    map.set(params[i], args[i] ?? '');
  }
  const vaArgs = variadic ? args.slice(params.length).join(', ') : '';

  // Single-pass scan outside string/char literals for `#param`, `##`, and parameter identifiers
  let out = '';
  let i = 0;
  let inStr = false;
  let inChr = false;
  let esc = false;
  while (i < body.length) {
    const ch = body[i];
    if (inStr) {
      out += ch;
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === '"') inStr = false;
      i += 1;
      continue;
    }
    if (inChr) {
      out += ch;
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === "'") inChr = false;
      i += 1;
      continue;
    }
    if (ch === '"') {
      inStr = true;
      out += ch;
      i += 1;
      continue;
    }
    if (ch === "'") {
      inChr = true;
      out += ch;
      i += 1;
      continue;
    }
    if (ch === '#' && body[i + 1] === '#') {
      out = out.replace(/[ \t]+$/, '');
      i += 2;
      while (i < body.length && (body[i] === ' ' || body[i] === '\t')) i += 1;
      continue;
    }
    if (ch === '#') {
      let j = i + 1;
      while (j < body.length && (body[j] === ' ' || body[j] === '\t')) j += 1;
      const startIdent = j;
      while (j < body.length && /[A-Za-z0-9_]/.test(body[j])) j += 1;
      const ident = body.slice(startIdent, j);
      if (ident && map.has(ident)) {
        const val = map.get(ident)!.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
        out += `"${val}"`;
        i = j;
        continue;
      }
      out += ch;
      i += 1;
      continue;
    }
    if (/[A-Za-z_]/.test(ch)) {
      let j = i + 1;
      while (j < body.length && /[A-Za-z0-9_]/.test(body[j])) j += 1;
      const word = body.slice(i, j);
      if (variadic && word === '__VA_ARGS__') out += vaArgs;
      else if (map.has(word)) out += map.get(word)!;
      else out += word;
      i = j;
      continue;
    }
    out += ch;
    i += 1;
  }

  return out;
}

function expandMacros(line: string, macros: Map<string, MacroDef>, disabled = new Set<string>(), depth = 0): string {
  if (depth > 16 || macros.size === 0) return line;
  let out = '';
  let i = 0;
  let inStr = false;
  let inChr = false;
  let esc = false;

  while (i < line.length) {
    const ch = line[i];
    if (inStr) {
      out += ch;
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === '"') inStr = false;
      i += 1;
      continue;
    }
    if (inChr) {
      out += ch;
      if (esc) esc = false;
      else if (ch === '\\') esc = true;
      else if (ch === "'") inChr = false;
      i += 1;
      continue;
    }
    if (ch === '"') {
      inStr = true;
      out += ch;
      i += 1;
      continue;
    }
    if (ch === "'") {
      inChr = true;
      out += ch;
      i += 1;
      continue;
    }
    if (/[A-Za-z_]/.test(ch)) {
      let j = i + 1;
      while (j < line.length && /[A-Za-z0-9_]/.test(line[j])) j += 1;
      const word = line.slice(i, j);
      const def = !disabled.has(word) ? macros.get(word) : undefined;
      if (def) {
        if (def.params === null) {
          const nextDisabled = new Set(disabled);
          nextDisabled.add(word);
          out += expandMacros(def.body, macros, nextDisabled, depth + 1);
          i = j;
          continue;
        }
        let k = j;
        while (k < line.length && (line[k] === ' ' || line[k] === '\t')) k += 1;
        if (k < line.length && line[k] === '(') {
          const parsed = parseCallArgs(line, k);
          if (parsed) {
            const sub = substituteParams(def.body, def.params, def.variadic, parsed.args);
            const nextDisabled = new Set(disabled);
            nextDisabled.add(word);
            out += expandMacros(sub, macros, nextDisabled, depth + 1);
            i = parsed.endIdx;
            continue;
          }
        }
      }
      out += word;
      i = j;
      continue;
    }
    out += ch;
    i += 1;
  }
  return out;
}

function evalConstExpr(expr: string, macros: Map<string, MacroDef>): boolean {
  // Replace `defined(X)` and `defined X`
  let s = expr.replace(/\bdefined\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)/g, (_m, name: string) =>
    macros.has(name) ? '1' : '0',
  );
  s = s.replace(/\bdefined\s+([A-Za-z_][A-Za-z0-9_]*)/g, (_m, name: string) =>
    macros.has(name) ? '1' : '0',
  );
  s = expandMacros(s, macros);
  // Decode simple character literals `'a'`, `'\0'`, `'\n'`, `'\\'` before identifier replacement
  s = s.replace(/'(\\[nrt0\\'"]|[^\\'])'/g, (_m, inner: string) => {
    if (inner === '\\n') return '10';
    if (inner === '\\r') return '13';
    if (inner === '\\t') return '9';
    if (inner === '\\0') return '0';
    if (inner === '\\\\') return '92';
    if (inner === "\\'") return '39';
    if (inner === '\\"') return '34';
    return String(inner.charCodeAt(0));
  });
  // Strip integer suffixes (`U`, `L`, `UL`, `ULL`, `LL`) and replace remaining unknown identifiers with 0
  s = s.replace(/\b(0[xX][0-9a-fA-F]+|0[bB][01]+|\d+)[uUlL]+\b/g, '$1');
  s = s.replace(/\b[A-Za-z_][A-Za-z0-9_]*\b/g, '0');

  // Safe recursive-descent evaluator for integer preprocessor expressions
  const tokens = s.match(/0[xX][0-9a-fA-F]+|0[bB][01]+|\d+|&&|\|\||==|!=|<=|>=|<<|>>|[+\-*/%!~&|^<>()?:]/g) ?? [];
  let pos = 0;

  const peek = () => tokens[pos];
  const consume = () => tokens[pos++];

  const parseExpr = (): number => parseTernary();
  const parseTernary = (): number => {
    const cond = parseLogOr();
    if (peek() === '?') {
      consume();
      const t = parseExpr();
      if (peek() === ':') consume();
      const f = parseTernary();
      return cond !== 0 ? t : f;
    }
    return cond;
  };
  const parseLogOr = (): number => {
    let v = parseLogAnd();
    while (peek() === '||') {
      consume();
      const r = parseLogAnd();
      v = v !== 0 || r !== 0 ? 1 : 0;
    }
    return v;
  };
  const parseLogAnd = (): number => {
    let v = parseBitOr();
    while (peek() === '&&') {
      consume();
      const r = parseBitOr();
      v = v !== 0 && r !== 0 ? 1 : 0;
    }
    return v;
  };
  const parseBitOr = (): number => {
    let v = parseBitXor();
    while (peek() === '|') {
      consume();
      v = v | parseBitXor();
    }
    return v;
  };
  const parseBitXor = (): number => {
    let v = parseBitAnd();
    while (peek() === '^') {
      consume();
      v = v ^ parseBitAnd();
    }
    return v;
  };
  const parseBitAnd = (): number => {
    let v = parseEq();
    while (peek() === '&') {
      consume();
      v = v & parseEq();
    }
    return v;
  };
  const parseEq = (): number => {
    let v = parseRel();
    while (peek() === '==' || peek() === '!=') {
      const op = consume();
      const r = parseRel();
      v = op === '==' ? (v === r ? 1 : 0) : v !== r ? 1 : 0;
    }
    return v;
  };
  const parseRel = (): number => {
    let v = parseShift();
    while (peek() === '<' || peek() === '>' || peek() === '<=' || peek() === '>=') {
      const op = consume();
      const r = parseShift();
      if (op === '<') v = v < r ? 1 : 0;
      else if (op === '>') v = v > r ? 1 : 0;
      else if (op === '<=') v = v <= r ? 1 : 0;
      else v = v >= r ? 1 : 0;
    }
    return v;
  };
  const parseShift = (): number => {
    let v = parseAdd();
    while (peek() === '<<' || peek() === '>>') {
      const op = consume();
      const r = parseAdd();
      v = op === '<<' ? v << r : v >> r;
    }
    return v;
  };
  const parseAdd = (): number => {
    let v = parseMul();
    while (peek() === '+' || peek() === '-') {
      const op = consume();
      const r = parseMul();
      v = op === '+' ? v + r : v - r;
    }
    return v;
  };
  const parseMul = (): number => {
    let v = parseUnary();
    while (peek() === '*' || peek() === '/' || peek() === '%') {
      const op = consume();
      const r = parseUnary();
      if (op === '*') v = v * r;
      else if (op === '/') v = r !== 0 ? Math.trunc(v / r) : 0;
      else v = r !== 0 ? v % r : 0;
    }
    return v;
  };
  const parseUnary = (): number => {
    const t = peek();
    if (t === '!') {
      consume();
      return parseUnary() === 0 ? 1 : 0;
    }
    if (t === '~') {
      consume();
      return ~parseUnary();
    }
    if (t === '-') {
      consume();
      return -parseUnary();
    }
    if (t === '+') {
      consume();
      return parseUnary();
    }
    if (t === '(') {
      consume();
      const v = parseExpr();
      if (peek() === ')') consume();
      return v;
    }
    if (t !== undefined) {
      consume();
      if (t.startsWith('0x') || t.startsWith('0X')) return Number.parseInt(t.slice(2), 16) || 0;
      if (t.startsWith('0b') || t.startsWith('0B')) return Number.parseInt(t.slice(2), 2) || 0;
      if (/^0[0-7]+$/.test(t)) return Number.parseInt(t.slice(1), 8) || 0;
      return Number.parseInt(t, 10) || 0;
    }
    return 0;
  };

  return parseExpr() !== 0;
}

export function preprocessCSource(options: {
  filename: string;
  source: string;
  workspaceFiles: Record<string, string>;
  systemHeaders: Record<string, string>;
  proveMode?: boolean;
}): PreprocessedCFile {
  const normWorkspace = new Map<string, string>();
  for (const [k, v] of Object.entries(options.workspaceFiles)) {
    normWorkspace.set(normalizePath(k), v);
  }

  const macros = new Map<string, MacroDef>([
    ['__STDC__', { params: null, variadic: false, body: '1' }],
    ['__STDC_VERSION__', { params: null, variadic: false, body: '199901L' }],
    ['__STDC_HOSTED__', { params: null, variadic: false, body: '1' }],
    ['__DEWDROP__', { params: null, variadic: false, body: '1' }],
    ['__CHAR_BIT__', { params: null, variadic: false, body: '8' }],
    ['__ORDER_LITTLE_ENDIAN__', { params: null, variadic: false, body: '1234' }],
    ['__ORDER_BIG_ENDIAN__', { params: null, variadic: false, body: '4321' }],
    ['__BYTE_ORDER__', { params: null, variadic: false, body: '1234' }],
    ['__wasm__', { params: null, variadic: false, body: '1' }],
    ['__wasm32__', { params: null, variadic: false, body: '1' }],
    ['__ILP32__', { params: null, variadic: false, body: '1' }],
    ['__SIZEOF_LONG__', { params: null, variadic: false, body: '4' }],
    ['__SIZEOF_POINTER__', { params: null, variadic: false, body: '4' }],
    ['__SIZE_TYPE__', { params: null, variadic: false, body: 'unsigned long' }],
    ['__PTRDIFF_TYPE__', { params: null, variadic: false, body: 'long' }],
  ]);
  if (options.proveMode) {
    macros.set('__DEWDROP_PROVE__', { params: null, variadic: false, body: '1' });
  }

  const pragmaOnce = new Set<string>();
  const outLines: string[] = [];
  const lineMap: LineOrigin[] = [];
  const errors: Array<{ file: string; line: number; message: string }> = [];

  const processFile = (filePath: string, source: string, includeDepth: number) => {
    if (includeDepth > 24) {
      errors.push({ file: filePath, line: 0, message: `Include depth exceeded for ${filePath}` });
      return;
    }
    const stripped = stripCommentsPreserveLines(source);
    const lines = splitLogicalLines(stripped);

    // Stack of conditional blocks: { parentActive, anyTaken, active }
    const condStack: Array<{ parentActive: boolean; anyTaken: boolean; active: boolean }> = [];
    const isActive = () => condStack.length === 0 || condStack[condStack.length - 1].active;

    for (const { text, startLine } of lines) {
      const trimmed = text.trim();
      if (trimmed.startsWith('#')) {
        const dirMatch = /^#\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*(.*)$/.exec(trimmed);
        if (!dirMatch) {
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }
        const directive = dirMatch[1];
        const rest = dirMatch[2].trim();

        if (directive === 'ifdef' || directive === 'ifndef' || directive === 'if') {
          const parentActive = isActive();
          let cond = false;
          if (parentActive) {
            if (directive === 'ifdef') cond = macros.has(rest.split(/\s+/)[0]);
            else if (directive === 'ifndef') cond = !macros.has(rest.split(/\s+/)[0]);
            else cond = evalConstExpr(rest, macros);
          }
          condStack.push({ parentActive, anyTaken: cond, active: parentActive && cond });
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }
        if (directive === 'elif') {
          const top = condStack[condStack.length - 1];
          if (top) {
            if (top.parentActive && !top.anyTaken) {
              const cond = evalConstExpr(rest, macros);
              top.active = cond;
              if (cond) top.anyTaken = true;
            } else {
              top.active = false;
            }
          }
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }
        if (directive === 'else') {
          const top = condStack[condStack.length - 1];
          if (top) {
            top.active = top.parentActive && !top.anyTaken;
            top.anyTaken = true;
          }
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }
        if (directive === 'endif') {
          condStack.pop();
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }

        if (!isActive()) {
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }

        if (directive === 'pragma') {
          if (rest === 'once') {
            pragmaOnce.add(filePath);
          }
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }

        if (directive === 'define') {
          // Function-like macro: `#define NAME(a, b) body` (no whitespace before `(`)
          const fnMatch = /^([A-Za-z_][A-Za-z0-9_]*)\(([^)]*)\)\s*(.*)$/.exec(rest);
          if (fnMatch) {
            const name = fnMatch[1];
            const rawParams = fnMatch[2]
              .split(',')
              .map((p) => p.trim())
              .filter(Boolean);
            let variadic = false;
            const params: string[] = [];
            for (const p of rawParams) {
              if (p === '...') variadic = true;
              else if (p.endsWith('...')) {
                variadic = true;
                params.push(p.slice(0, -3).trim());
              } else {
                params.push(p);
              }
            }
            macros.set(name, { params, variadic, body: fnMatch[3] });
          } else {
            const objMatch = /^([A-Za-z_][A-Za-z0-9_]*)(?:\s+(.*))?$/.exec(rest);
            if (objMatch) {
              macros.set(objMatch[1], { params: null, variadic: false, body: objMatch[2] ?? '' });
            }
          }
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }

        if (directive === 'undef') {
          const name = rest.split(/\s+/)[0];
          if (name) macros.delete(name);
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }

        if (directive === 'include') {
          const incMatch = /^([<"])([^>"]+)[>"]/.exec(rest);
          if (incMatch) {
            const isSystem = incMatch[1] === '<';
            const target = incMatch[2];
            let resolvedKey: string | null = null;
            let resolvedSrc: string | null = null;

            if (!isSystem) {
              const curDir = dirName(filePath);
              const candidates = [
                curDir ? normalizePath(`${curDir}/${target}`) : normalizePath(target),
                normalizePath(target),
                normalizePath(`include/${target}`),
              ];
              for (const cand of candidates) {
                if (normWorkspace.has(cand)) {
                  resolvedKey = cand;
                  resolvedSrc = normWorkspace.get(cand)!;
                  break;
                }
              }
            }

            if (resolvedSrc === null) {
              const curDir = filePath.startsWith('<') && filePath.endsWith('>') ? dirName(filePath.slice(1, -1)) : '';
              const sysCandidates = curDir ? [normalizePath(`${curDir}/${target}`), normalizePath(target)] : [normalizePath(target)];
              for (const sysKey of sysCandidates) {
                if (Object.prototype.hasOwnProperty.call(options.systemHeaders, sysKey)) {
                  resolvedKey = `<${sysKey}>`;
                  resolvedSrc = options.systemHeaders[sysKey];
                  break;
                }
              }
              if (resolvedSrc === null) {
                const fallbackKey = normalizePath(target);
                if (normWorkspace.has(fallbackKey)) {
                  resolvedKey = fallbackKey;
                  resolvedSrc = normWorkspace.get(fallbackKey)!;
                }
              }
            }

            if (resolvedKey && resolvedSrc !== null) {
              if (!pragmaOnce.has(resolvedKey)) {
                processFile(resolvedKey, resolvedSrc, includeDepth + 1);
              }
            } else {
              errors.push({
                file: filePath,
                line: startLine,
                message: `Included header not found: ${incMatch[0]}`,
              });
            }
          }
          outLines.push('');
          lineMap.push({ file: filePath, line: startLine });
          continue;
        }

        // Ignore #line / #error (report) / #warning
        if (directive === 'error') {
          errors.push({ file: filePath, line: startLine, message: `#error ${rest}` });
        }
        outLines.push('');
        lineMap.push({ file: filePath, line: startLine });
        continue;
      }

      if (!isActive()) {
        outLines.push('');
        lineMap.push({ file: filePath, line: startLine });
        continue;
      }

      const expanded = expandMacros(text, macros);
      outLines.push(expanded);
      lineMap.push({ file: filePath, line: startLine });
    }
  };

  processFile(normalizePath(options.filename), options.source, 0);

  return {
    code: `${outLines.join('\n')}\n`,
    lineMap,
    errors,
  };
}
