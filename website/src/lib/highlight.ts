const KEYWORDS = new Set([
  'fn',
  'pub',
  'local',
  'let',
  'mut',
  'var',
  'const',
  'static',
  'struct',
  'enum',
  'type',
  'opaque',
  'match',
  'if',
  'else',
  'while',
  'for',
  'in',
  'break',
  'continue',
  'return',
  'guard',
  'panic',
  'recursive',
  'extern',
  'export',
  'freestanding',
  'spawn',
  'join',
  'test',
  'bench',
  'requires',
  'returns',
  'invariant',
  'decreases',
  'prove',
  'assume',
  'proof',
  'spec',
  'lemma',
  'forall',
  'old',
  'by',
  'bmc',
  'split',
  'is',
  'as',
  'unsafe',
  'true',
  'false',
  'null',
]);

const TYPES = new Set([
  'U8',
  'u8',
  'I8',
  'i8',
  'U16',
  'u16',
  'I16',
  'i16',
  'I32',
  'i32',
  'U32',
  'u32',
  'I64',
  'i64',
  'U64',
  'u64',
  'USize',
  'usize',
  'ISize',
  'isize',
  'F16',
  'f16',
  'F32',
  'f32',
  'F64',
  'f64',
  'Bool',
  'bool',
  'Unit',
  'String',
  'StrView',
  'Array',
  'Ptr',
  'MutPtr',
  'Option',
  'Result',
  'Some',
  'None',
  'Ok',
  'Err',
  'Task',
  'Address',
  'V128',
  'I8x16',
  'U8x16',
  'I16x8',
  'U16x8',
  'I32x4',
  'U32x4',
  'I64x2',
  'U64x2',
  'F32x4',
  'F64x2',
]);

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/**
 * Lightweight, deterministic Dew syntax highlighter that returns safe HTML
 * using the Dewdrop design system token classes.
 */
export function highlightDew(source: string): string {
  let out = '';
  let i = 0;
  const n = source.length;

  while (i < n) {
    const ch = source[i];
    const next = i + 1 < n ? source[i + 1] : '';

    // Line comment
    if (ch === '/' && next === '/') {
      let j = i + 2;
      while (j < n && source[j] !== '\n') j += 1;
      out += `<span class="dew-cmt">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Block comment
    if (ch === '/' && next === '*') {
      let j = i + 2;
      while (j + 1 < n && !(source[j] === '*' && source[j + 1] === '/')) j += 1;
      j = Math.min(n, j + 2);
      out += `<span class="dew-cmt">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Decorator (#repr, #align, #feature, ...)
    if (ch === '#' && /[A-Za-z_]/.test(next)) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_]/.test(source[j])) j += 1;
      out += `<span class="dew-attr">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Byte / UTF-16 string prefix (b"..." / w"...") or byte char literal (b'...')
    if ((ch === 'b' || ch === 'w') && next === '"') {
      let j = i + 2;
      while (j < n && source[j] !== '"') {
        if (source[j] === '\\' && j + 1 < n) j += 2;
        else j += 1;
      }
      if (j < n) j += 1;
      out += `<span class="dew-str">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    if (ch === 'b' && next === "'") {
      let j = i + 2;
      while (j < n && source[j] !== "'") {
        if (source[j] === '\\' && j + 1 < n) j += 2;
        else j += 1;
      }
      if (j < n) j += 1;
      out += `<span class="dew-str">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    if (ch === '"' || ch === "'") {
      const quote = ch;
      let j = i + 1;
      while (j < n && source[j] !== quote) {
        if (source[j] === '\\' && j + 1 < n) j += 2;
        else j += 1;
      }
      if (j < n) j += 1;
      out += `<span class="dew-str">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Numbers (decimal, 0x hex, 0b bin, floats, type suffixes)
    if (/[0-9]/.test(ch)) {
      let j = i + 1;
      while (j < n && /[0-9A-Za-z_.]/.test(source[j])) {
        if (source[j] === '.' && source[j + 1] === '.') break;
        j += 1;
      }
      out += `<span class="dew-num">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Unary &T reference type shorthand (e.g. : &U32, &Array<Point>, (&String))
    const prevCh = i > 0 ? source[i - 1] : '';
    if (ch === '&' && next !== '&' && /[A-Z]/.test(next) && !/[A-Za-z0-9_)\]]/.test(prevCh)) {
      out += '<span class="dew-ty">&amp;</span>';
      i += 1;
      continue;
    }

    // Identifiers, keywords, types, Type::method calls, and function names
    if (/[A-Za-z_]/.test(ch)) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_]/.test(source[j])) j += 1;
      const word = source.slice(i, j);
      const isTypeNamespace = source[j] === ':' && source[j + 1] === ':' && /^[A-Z]/.test(word);
      if (KEYWORDS.has(word)) {
        out += `<span class="dew-kw">${escapeHtml(word)}</span>`;
      } else if (TYPES.has(word) || isTypeNamespace) {
        out += `<span class="dew-ty">${escapeHtml(word)}</span>`;
        if (isTypeNamespace) {
          out += '::';
          j += 2;
          if (j < n && /[A-Za-z_]/.test(source[j])) {
            let k = j + 1;
            while (k < n && /[A-Za-z0-9_]/.test(source[k])) k += 1;
            const member = source.slice(j, k);
            if (/^[A-Z]/.test(member)) {
              out += `<span class="dew-ty">${escapeHtml(member)}</span>`;
            } else {
              out += `<span class="dew-fn">${escapeHtml(member)}</span>`;
            }
            j = k;
          }
        }
      } else if (source[j] === '(' || (source[j] === ':' && source[j + 1] === ':' && source[j + 2] === '<')) {
        out += `<span class="dew-fn">${escapeHtml(word)}</span>`;
      } else {
        out += escapeHtml(word);
      }
      i = j;
      continue;
    }

    out += escapeHtml(ch);
    i += 1;
  }

  return out;
}

const WAT_STRUCT_KW = new Set([
  'module', 'type', 'func', 'param', 'result', 'import', 'export', 'memory',
  'global', 'mut', 'local', 'table', 'data', 'elem', 'start', 'offset', 'align',
  'block', 'loop', 'if', 'else', 'end', 'br', 'br_if', 'br_table', 'return',
  'call', 'call_indirect', 'unreachable', 'nop', 'drop', 'select',
]);

const WAT_VALTYPES = new Set(['i32', 'i64', 'f32', 'f64', 'v128', 'funcref', 'externref']);

export function highlightWat(source: string): string {
  let out = '';
  let i = 0;
  const n = source.length;

  while (i < n) {
    const ch = source[i];
    const next = i + 1 < n ? source[i + 1] : '';

    // Line comment ;;
    if (ch === ';' && next === ';') {
      let j = i + 2;
      while (j < n && source[j] !== '\n') j += 1;
      out += `<span class="dew-cmt">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Inline block comment (; ... ;)
    if (ch === '(' && next === ';') {
      let j = i + 2;
      while (j + 1 < n && !(source[j] === ';' && source[j + 1] === ')')) j += 1;
      j = Math.min(n, j + 2);
      out += `<span class="dew-cmt">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Quoted string
    if (ch === '"') {
      let j = i + 1;
      while (j < n && source[j] !== '"') {
        if (source[j] === '\\' && j + 1 < n) j += 2;
        else j += 1;
      }
      if (j < n) j += 1;
      out += `<span class="dew-str">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Named identifier ($foo)
    if (ch === '$' && /[A-Za-z0-9_.\-]/.test(next)) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_.\-$]/.test(source[j])) j += 1;
      out += `<span class="dew-ty">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Special float literals: inf, -inf, nan, -nan, nan:0x...
    if (
      (ch === '-' && (source.startsWith('-inf', i) || source.startsWith('-nan', i))) ||
      source.startsWith('inf', i) ||
      source.startsWith('nan', i)
    ) {
      const m = source.slice(i).match(/^-?(?:inf|nan(?::0x[0-9a-fA-F]+)?)(?![A-Za-z0-9_.])/);
      if (m) {
        out += `<span class="dew-num">${escapeHtml(m[0])}</span>`;
        i += m[0].length;
        continue;
      }
    }

    // Numbers (decimal, hex ints, and IEEE-754 hex floats like -0x1.921fb5p+1)
    if (/[0-9]/.test(ch) || (ch === '-' && /[0-9]/.test(next))) {
      let j = i + 1;
      while (j < n && /[0-9a-fA-FxX._]/.test(source[j])) j += 1;
      if (j < n && (source[j] === 'p' || source[j] === 'P')) {
        let k = j + 1;
        if (k < n && (source[k] === '+' || source[k] === '-')) k += 1;
        while (k < n && /[0-9]/.test(source[k])) k += 1;
        if (k > j + 1) j = k;
      }
      out += `<span class="dew-num">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Keywords, types, and dotted Wasm instructions (e.g., i32.const, local.get)
    if (/[A-Za-z_]/.test(ch)) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_.]/.test(source[j])) j += 1;
      const word = source.slice(i, j);
      if (WAT_VALTYPES.has(word)) {
        out += `<span class="dew-ty">${escapeHtml(word)}</span>`;
      } else if (WAT_STRUCT_KW.has(word) || word.includes('.')) {
        out += `<span class="dew-kw">${escapeHtml(word)}</span>`;
      } else {
        out += escapeHtml(word);
      }
      i = j;
      continue;
    }

    out += escapeHtml(ch);
    i += 1;
  }

  return out;
}

const ASM_REGS = new Set([
  // x86-64
  'rax', 'rbx', 'rcx', 'rdx', 'rsi', 'rdi', 'rbp', 'rsp', 'rip',
  'r8', 'r9', 'r10', 'r11', 'r12', 'r13', 'r14', 'r15',
  'eax', 'ebx', 'ecx', 'edx', 'esi', 'edi', 'ebp', 'esp',
  'r8d', 'r9d', 'r10d', 'r11d', 'r12d', 'r13d', 'r14d', 'r15d',
  'ax', 'bx', 'cx', 'dx', 'si', 'di', 'bp', 'sp',
  'r8w', 'r9w', 'r10w', 'r11w', 'r12w', 'r13w', 'r14w', 'r15w',
  'al', 'bl', 'cl', 'dl', 'ah', 'bh', 'ch', 'dh', 'sil', 'dil', 'bpl', 'spl',
  'r8b', 'r9b', 'r10b', 'r11b', 'r12b', 'r13b', 'r14b', 'r15b',
  // AArch64
  'xzr', 'wzr', 'wsp', 'lr', 'fp',
  // RISC-V 64
  'zero', 'ra', 'gp', 'tp',
  't0', 't1', 't2', 't3', 't4', 't5', 't6',
  's0', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's9', 's10', 's11',
  'a0', 'a1', 'a2', 'a3', 'a4', 'a5', 'a6', 'a7',
  'ft0', 'ft1', 'ft2', 'ft3', 'ft4', 'ft5', 'ft6', 'ft7', 'ft8', 'ft9', 'ft10', 'ft11',
  'fs0', 'fs1', 'fs2', 'fs3', 'fs4', 'fs5', 'fs6', 'fs7', 'fs8', 'fs9', 'fs10', 'fs11',
  'fa0', 'fa1', 'fa2', 'fa3', 'fa4', 'fa5', 'fa6', 'fa7',
]);

function isAsmRegister(word: string): boolean {
  if (ASM_REGS.has(word)) return true;
  return /^([xw](?:[0-9]|[12][0-9]|30)|[xy]mm(?:[0-9]|1[0-5]))$/.test(word);
}

function highlightAsmDirectiveRest(rest: string): string {
  let out = '';
  let i = 0;
  while (i < rest.length) {
    const ch = rest[i];
    if (ch === '"') {
      let j = i + 1;
      while (j < rest.length && rest[j] !== '"') {
        if (rest[j] === '\\' && j + 1 < rest.length) j += 2;
        else j += 1;
      }
      if (j < rest.length) j += 1;
      out += `<span class="dew-str">${escapeHtml(rest.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    if (/[0-9]/.test(ch) || (ch === '-' && i + 1 < rest.length && /[0-9]/.test(rest[i + 1]) && (i === 0 || /[\s,]/.test(rest[i - 1])))) {
      let j = i + 1;
      while (j < rest.length && /[0-9a-fA-FxX]/.test(rest[j])) j += 1;
      out += `<span class="dew-num">${escapeHtml(rest.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    out += escapeHtml(ch);
    i += 1;
  }
  return out;
}

function highlightAsmComment(comment: string): string {
  let out = '';
  let i = 0;
  let plainStart = 0;
  while (i < comment.length) {
    const ch = comment[i];
    if (ch === '"' || (ch === 'w' && i + 1 < comment.length && comment[i + 1] === '"' && (i === 0 || comment[i - 1] === ' '))) {
      if (i > plainStart) {
        out += `<span class="dew-cmt">${escapeHtml(comment.slice(plainStart, i))}</span>`;
      }
      let j = ch === 'w' ? i + 2 : i + 1;
      while (j < comment.length && comment[j] !== '"') {
        if (comment[j] === '\\' && j + 1 < comment.length) j += 2;
        else j += 1;
      }
      if (j < comment.length) j += 1;
      out += `<span class="dew-str">${escapeHtml(comment.slice(i, j))}</span>`;
      i = j;
      plainStart = j;
      continue;
    }
    i += 1;
  }
  if (plainStart < comment.length) {
    out += `<span class="dew-cmt">${escapeHtml(comment.slice(plainStart))}</span>`;
  }
  return out;
}

export function highlightAsm(source: string): string {
  const lines = source.split('\n');
  return lines
    .map((line) => {
      // Split comment (# ..., // ..., ; ...) while skipping quoted strings and '#' immediates like #0x10
      let commentIdx = -1;
      let inString = false;
      for (let i = 0; i < line.length; i += 1) {
        const ch = line[i];
        if (inString) {
          if (ch === '\\' && i + 1 < line.length) {
            i += 1;
          } else if (ch === '"') {
            inString = false;
          }
          continue;
        }
        if (ch === '"') {
          inString = true;
          continue;
        }
        const next = i + 1 < line.length ? line[i + 1] : '';
        if ((ch === '/' && next === '/') || ch === ';') {
          commentIdx = i;
          break;
        }
        if (ch === '#' && (i === 0 || line[i - 1] === ' ' || line[i - 1] === '\t') && (next === ' ' || next === '\t' || next === '')) {
          commentIdx = i;
          break;
        }
      }

      const codePart = commentIdx >= 0 ? line.slice(0, commentIdx) : line;
      const commentPart = commentIdx >= 0 ? line.slice(commentIdx) : '';

      const trimmed = codePart.trim();
      let html = '';

      if (trimmed.endsWith(':') && !trimmed.includes(' ')) {
        // Function or block label
        html = `<span class="dew-fn">${escapeHtml(codePart)}</span>`;
      } else if (trimmed.startsWith('.')) {
        // Assembler directive (.text, .globl, .intel_syntax, .ascii, .long, .word, ...)
        const m = /^(\s*)(\.[A-Za-z0-9_]+)(.*)$/.exec(codePart);
        if (m) {
          html = `${escapeHtml(m[1])}<span class="dew-attr">${escapeHtml(m[2])}</span>${highlightAsmDirectiveRest(m[3])}`;
        } else {
          html = escapeHtml(codePart);
        }
      } else {
        // Instruction line: highlight leading mnemonic, then registers & immediates in operands
        const m = /^(\s*)([A-Za-z][A-Za-z0-9_.]*)(.*)$/.exec(codePart);
        if (!m) {
          html = escapeHtml(codePart);
        } else {
          const [, lead, mnem, rest] = m;
          html = `${escapeHtml(lead)}<span class="dew-kw">${escapeHtml(mnem)}</span>`;
          let j = 0;
          while (j < rest.length) {
            const c = rest[j];
            const nx = j + 1 < rest.length ? rest[j + 1] : '';
            // #imm (AArch64 immediate)
            if (c === '#' && (/[0-9-]/.test(nx) || (nx === '0' && rest[j + 2] === 'x'))) {
              let k = j + 1;
              if (rest[k] === '-') k += 1;
              while (k < rest.length && /[0-9a-fA-FxX]/.test(rest[k])) k += 1;
              html += `<span class="dew-num">${escapeHtml(rest.slice(j, k))}</span>`;
              j = k;
              continue;
            }
            // %pcrel_hi(...) modifier
            if (c === '%' && /[A-Za-z_]/.test(nx)) {
              let k = j + 1;
              while (k < rest.length && /[A-Za-z0-9_]/.test(rest[k])) k += 1;
              html += `<span class="dew-attr">${escapeHtml(rest.slice(j, k))}</span>`;
              j = k;
              continue;
            }
            // Numeric literal
            if (/[0-9]/.test(c) || (c === '-' && /[0-9]/.test(nx) && (j === 0 || /[\s,(\[]/.test(rest[j - 1])))) {
              let k = j + 1;
              while (k < rest.length && /[0-9a-fA-FxX]/.test(rest[k])) k += 1;
              html += `<span class="dew-num">${escapeHtml(rest.slice(j, k))}</span>`;
              j = k;
              continue;
            }
            // Identifiers / registers / local labels
            if (/[A-Za-z_.]/.test(c)) {
              let k = j + 1;
              while (k < rest.length && /[A-Za-z0-9_.]/.test(rest[k])) k += 1;
              const tok = rest.slice(j, k);
              if (isAsmRegister(tok)) {
                html += `<span class="dew-ty">${escapeHtml(tok)}</span>`;
              } else if (tok === 'ptr' || tok === 'byte' || tok === 'word' || tok === 'dword' || tok === 'qword') {
                html += `<span class="dew-cmt">${escapeHtml(tok)}</span>`;
              } else {
                html += escapeHtml(tok);
              }
              j = k;
              continue;
            }
            html += escapeHtml(c);
            j += 1;
          }
        }
      }

      if (commentPart) {
        html += highlightAsmComment(commentPart);
      }
      return html;
    })
    .join('\n');
}

const IR_CTRL = new Set([
  'imports', 'exports', 'import', 'export', 'func', 'return', 'jump', 'branch', 'trap', 'unreachable',
]);

const IR_MODS = new Set([
  'offset', 'words', 'u8', 'i8', 'u16', 'i16', 'u32', 'i32', 'u64', 'i64', 'f32', 'f64', 'bool', 'v128',
]);

export function highlightIr(source: string): string {
  let out = '';
  let i = 0;
  const n = source.length;
  let afterFuncKw = false;

  while (i < n) {
    const ch = source[i];
    const next = i + 1 < n ? source[i + 1] : '';

    if (ch === '\n') {
      afterFuncKw = false;
      out += '\n';
      i += 1;
      continue;
    }

    // Comment ;; ...
    if (ch === ';' && next === ';') {
      let j = i + 2;
      while (j < n && source[j] !== '\n') j += 1;
      out += `<span class="dew-cmt">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Quoted string ("env", "log_u32", "main")
    if (ch === '"') {
      let j = i + 1;
      while (j < n && source[j] !== '"') {
        if (source[j] === '\\' && j + 1 < n) j += 2;
        else j += 1;
      }
      if (j < n) j += 1;
      out += `<span class="dew-str">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Arrow ->
    if (ch === '-' && next === '>') {
      out += `<span class="dew-cmt">-&gt;</span>`;
      i += 2;
      continue;
    }

    // SSA register ($1, $19, $41)
    if (ch === '$' && /[0-9]/.test(next)) {
      let j = i + 1;
      while (j < n && /[0-9]/.test(source[j])) j += 1;
      out += `<span class="dew-ssa">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Numbers (including negative constants)
    if (/[0-9]/.test(ch) || (ch === '-' && /[0-9]/.test(next))) {
      let j = i + 1;
      while (j < n && /[0-9a-fA-FxX._]/.test(source[j])) j += 1;
      out += `<span class="dew-num">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Identifiers, block labels, control keywords, dotted SSA opcodes, and function names
    if (/[A-Za-z_]/.test(ch)) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_.\-]/.test(source[j])) j += 1;
      const word = source.slice(i, j);

      if (afterFuncKw) {
        afterFuncKw = false;
        out += `<span class="dew-fn">${escapeHtml(word)}</span>`;
      } else if (word === 'func') {
        afterFuncKw = true;
        out += `<span class="dew-ir-ctrl">${escapeHtml(word)}</span>`;
      } else if (word.startsWith('block-')) {
        out += `<span class="dew-attr">${escapeHtml(word)}</span>`;
      } else if (IR_CTRL.has(word)) {
        out += `<span class="dew-ir-ctrl">${escapeHtml(word)}</span>`;
      } else if (word === 'param' || word.includes('.')) {
        out += `<span class="dew-kw">${escapeHtml(word)}</span>`;
      } else if (IR_MODS.has(word)) {
        out += `<span class="dew-ty">${escapeHtml(word)}</span>`;
      } else {
        out += `<span class="dew-fn">${escapeHtml(word)}</span>`;
      }
      i = j;
      continue;
    }

    out += escapeHtml(ch);
    i += 1;
  }

  return out;
}

const JS_KEYWORDS = new Set([
  'async', 'await', 'break', 'case', 'catch', 'class', 'const', 'continue',
  'default', 'else', 'export', 'extends', 'false', 'finally', 'for', 'from',
  'function', 'if', 'import', 'in', 'instanceof', 'let', 'new', 'null', 'of',
  'return', 'switch', 'this', 'throw', 'true', 'try', 'typeof', 'undefined',
  'var', 'void', 'while',
]);

const JS_BUILTINS = new Set([
  'Array', 'ArrayBuffer', 'BigInt', 'DataView', 'Error', 'Number', 'Object',
  'TextDecoder', 'TextEncoder', 'TypeError', 'Uint8Array', 'WebAssembly',
]);

export function highlightJs(source: string): string {
  let out = '';
  let i = 0;
  const n = source.length;

  while (i < n) {
    const ch = source[i];
    const next = i + 1 < n ? source[i + 1] : '';

    // Line comment
    if (ch === '/' && next === '/') {
      let j = i + 2;
      while (j < n && source[j] !== '\n') j += 1;
      out += `<span class="dew-cmt">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Block comment
    if (ch === '/' && next === '*') {
      let j = i + 2;
      while (j + 1 < n && !(source[j] === '*' && source[j + 1] === '/')) j += 1;
      j = Math.min(n, j + 2);
      out += `<span class="dew-cmt">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // String or template literal
    if (ch === '"' || ch === "'" || ch === '`') {
      const quote = ch;
      let j = i + 1;
      while (j < n && source[j] !== quote) {
        if (source[j] === '\\' && j + 1 < n) j += 2;
        else j += 1;
      }
      if (j < n) j += 1;
      out += `<span class="dew-str">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Number (decimal, hex, BigInt n suffix)
    if (/[0-9]/.test(ch)) {
      let j = i + 1;
      while (j < n && /[0-9A-Fa-fxX_.n]/.test(source[j])) j += 1;
      out += `<span class="dew-num">${escapeHtml(source.slice(i, j))}</span>`;
      i = j;
      continue;
    }

    // Identifiers, keywords, and built-in types
    if (/[A-Za-z_$]/.test(ch)) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_$]/.test(source[j])) j += 1;
      const word = source.slice(i, j);
      if (JS_KEYWORDS.has(word)) {
        out += `<span class="dew-kw">${escapeHtml(word)}</span>`;
      } else if (JS_BUILTINS.has(word)) {
        out += `<span class="dew-ty">${escapeHtml(word)}</span>`;
      } else {
        out += escapeHtml(word);
      }
      i = j;
      continue;
    }

    out += escapeHtml(ch);
    i += 1;
  }

  return out;
}

const SH_COMMANDS = new Set([
  'dew', 'dewlink', 'dewbug', 'dewtest', 'dewbench', 'dewfmt', 'dewdis', 'dewpkg',
  'curl', 'sh', 'npm', 'mise', 'irm', 'iex', 'sha256sum', 'xattr', 'cd', 'just',
]);

export function highlightSh(source: string): string {
  return source
    .split('\n')
    .map((line) => {
      let out = '';
      let i = 0;
      const n = line.length;
      let isFirstToken = true;
      while (i < n) {
        const ch = line[i];
        if (ch === '#' && (i === 0 || /\s/.test(line[i - 1]))) {
          out += `<span class="dew-cmt">${escapeHtml(line.slice(i))}</span>`;
          break;
        }
        if (ch === '"' || ch === "'") {
          const quote = ch;
          let j = i + 1;
          while (j < n && line[j] !== quote) {
            if (line[j] === '\\' && j + 1 < n) j += 2;
            else j += 1;
          }
          if (j < n) j += 1;
          out += `<span class="dew-str">${escapeHtml(line.slice(i, j))}</span>`;
          isFirstToken = false;
          i = j;
          continue;
        }
        if (/\s/.test(ch)) {
          out += escapeHtml(ch);
          i += 1;
          continue;
        }
        if (ch === '|' || ch === '&') {
          out += `<span class="dew-cmt">${escapeHtml(ch)}</span>`;
          isFirstToken = true;
          i += 1;
          continue;
        }
        let j = i;
        while (
          j < n &&
          !/\s/.test(line[j]) &&
          line[j] !== '|' &&
          line[j] !== '&' &&
          line[j] !== '"' &&
          line[j] !== "'"
        ) {
          j += 1;
        }
        const tok = line.slice(i, j);
        if (isFirstToken && SH_COMMANDS.has(tok)) {
          out += `<span class="dew-kw">${escapeHtml(tok)}</span>`;
        } else if (tok.startsWith('-')) {
          out += `<span class="dew-attr">${escapeHtml(tok)}</span>`;
        } else if (/^https?:\/\//.test(tok)) {
          out += `<span class="dew-str">${escapeHtml(tok)}</span>`;
        } else {
          out += escapeHtml(tok);
        }
        isFirstToken = false;
        i = j;
      }
      return out;
    })
    .join('\n');
}
