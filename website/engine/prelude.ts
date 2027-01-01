/**
 * Built-in playground I/O helpers compiled alongside user code when referenced.
 * Matches Dew's `stdlib/io.dew` naming (`write`, `write_ln`) without requiring
 * boilerplate `extern "env"` declarations in every snippet.
 */

interface PreludeItem {
  name: string;
  deps?: string[];
  externDecl?: string;
  fnDecl: string;
}

const PRELUDE_ITEMS: PreludeItem[] = [
  {
    name: 'write',
    externDecl: '    fn __pg_write_byte(b: U8) -> Unit = "write_byte"',
    fnDecl: `fn write(text: String) -> Unit {
    let n = text.len
    var i: U32 = 0u32
    while i < n {
        invariant i <= n
        decreases n - i
        __pg_write_byte(text[i])
        i = i + 1u32
    }
}`,
  },
  {
    name: 'write_ln',
    deps: ['write'],
    externDecl: '    fn __pg_flush_line() -> Unit = "flush_line"',
    fnDecl: `fn write_ln(text: String) -> Unit {
    prove text.len == text.len
    write(text)
    __pg_flush_line()
}`,
  },
  {
    name: 'write_u32',
    externDecl: '    fn __pg_write_u32(val: U32) -> Unit = "write_u32"',
    fnDecl: 'fn write_u32(val: U32) -> Unit { prove val == val; __pg_write_u32(val) }',
  },
  {
    name: 'write_i32',
    externDecl: '    fn __pg_write_i32(val: I32) -> Unit = "write_i32"',
    fnDecl: 'fn write_i32(val: I32) -> Unit { prove val == val; __pg_write_i32(val) }',
  },
  {
    name: 'write_u64',
    externDecl: '    fn __pg_write_u64(val: U64) -> Unit = "write_u64"',
    fnDecl: 'fn write_u64(val: U64) -> Unit { prove val == val; __pg_write_u64(val) }',
  },
  {
    name: 'write_i64',
    externDecl: '    fn __pg_write_i64(val: I64) -> Unit = "write_i64"',
    fnDecl: 'fn write_i64(val: I64) -> Unit { prove val == val; __pg_write_i64(val) }',
  },
  {
    name: 'write_f64',
    externDecl: '    fn __pg_write_f64(val: F64) -> Unit = "write_f64"',
    fnDecl: 'fn write_f64(val: F64) -> Unit { prove 0u32 == 0u32; __pg_write_f64(val) }',
  },
  {
    name: 'write_bool',
    externDecl: '    fn __pg_write_bool(val: Bool) -> Unit = "write_bool"',
    fnDecl: 'fn write_bool(val: Bool) -> Unit { prove 0u32 == 0u32; __pg_write_bool(val) }',
  },
  {
    name: 'log_u32',
    externDecl: '    fn __pg_log_u32(val: U32) -> Unit = "log_u32"',
    fnDecl: 'fn log_u32(val: U32) -> Unit { prove val == val; __pg_log_u32(val) }',
  },
  {
    name: 'log_i32',
    externDecl: '    fn __pg_log_i32(val: I32) -> Unit = "log_i32"',
    fnDecl: 'fn log_i32(val: I32) -> Unit { prove val == val; __pg_log_i32(val) }',
  },
  {
    name: 'log_u64',
    externDecl: '    fn __pg_log_u64(val: U64) -> Unit = "log_u64"',
    fnDecl: 'fn log_u64(val: U64) -> Unit { prove val == val; __pg_log_u64(val) }',
  },
  {
    name: 'log_i64',
    externDecl: '    fn __pg_log_i64(val: I64) -> Unit = "log_i64"',
    fnDecl: 'fn log_i64(val: I64) -> Unit { prove val == val; __pg_log_i64(val) }',
  },
  {
    name: 'log_f64',
    externDecl: '    fn __pg_log_f64(val: F64) -> Unit = "log_f64"',
    fnDecl: 'fn log_f64(val: F64) -> Unit { prove 0u32 == 0u32; __pg_log_f64(val) }',
  },
  {
    name: 'log_bool',
    externDecl: '    fn __pg_log_bool(val: Bool) -> Unit = "log_bool"',
    fnDecl: 'fn log_bool(val: Bool) -> Unit { prove 0u32 == 0u32; __pg_log_bool(val) }',
  },
];

const ITEM_BY_NAME = new Map(PRELUDE_ITEMS.map((item) => [item.name, item]));

function userDeclaresFn(source: string, name: string): boolean {
  return new RegExp(`\\bfn\\s+${name}\\b`).test(source);
}

function userReferencesFn(source: string, name: string): boolean {
  return new RegExp(`\\b${name}\\s*\\(`).test(source);
}

/**
 * Build the minimal prelude source to compile or analyze alongside `userSource`.
 * When `usedOnly` is true (compiler/disassembler), only referenced helpers are
 * emitted so disassembly stays clean and small. When false (LSP), all non-shadowed
 * helpers are included for completions, hover, and live diagnostics.
 */
export function buildPlaygroundPrelude(userSource: string, usedOnly: boolean): string {
  const needed = new Set<string>();

  const addWithDeps = (name: string) => {
    if (needed.has(name) || userDeclaresFn(userSource, name)) return;
    const item = ITEM_BY_NAME.get(name);
    if (!item) return;
    if (item.deps) {
      for (const dep of item.deps) {
        addWithDeps(dep);
      }
    }
    needed.add(name);
  };

  for (const item of PRELUDE_ITEMS) {
    if (!usedOnly || userReferencesFn(userSource, item.name)) {
      addWithDeps(item.name);
    }
  }

  if (needed.size === 0) return '';

  const externLines: string[] = [];
  const fnDecls: string[] = [];
  for (const item of PRELUDE_ITEMS) {
    if (!needed.has(item.name)) continue;
    if (item.externDecl) externLines.push(item.externDecl);
    fnDecls.push(item.fnDecl);
  }

  const parts: string[] = [];
  if (externLines.length > 0) {
    parts.push(`extern "env" {\n${externLines.join('\n')}\n}`);
  }
  parts.push(...fnDecls);
  return `${parts.join('\n\n')}\n`;
}
