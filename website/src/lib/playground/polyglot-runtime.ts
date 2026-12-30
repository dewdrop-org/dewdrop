/**
 * Demand-resolved polyglot runtime & C99 header manager for the browser playground.
 *
 * Mirrors the native `dew` CLI's automatic runtime attachment:
 * - `.dew`: attaches playground I/O prelude (`write`, `write_ln`, `log_*`) on demand
 * - `.rs`:  attaches `stdlib/rust_rt.dew` when Rust std/println/alloc constructs are used
 * - `.k1`:  attaches `stdlib/k1_rt.dew` when K1 println/collections/runtime helpers are used
 * - `.zig`: attaches `stdlib/zig_rt.dew` when `@import("std")` or Zig allocator/runtime helpers are used
 * - `.c`:   preprocesses `#include`/`#define` against workspace `.h` + bundled `stdlib/libc/include/*.h`,
 *           and demand-attaches pure-Dew `libc_*.dew` modules when libc symbols are referenced.
 */

import { buildPlaygroundPrelude } from './prelude';
import { preprocessCSource, type LineOrigin } from './c-preprocessor';
import type { CompilerDiagnostic } from './wasm-compiler';

export type PlaygroundLanguage = 'dew' | 'c' | 'rust' | 'zig' | 'lean' | 'k1';

export interface LanguageInfo {
  id: PlaygroundLanguage;
  label: string;
  shortLabel: string;
  monacoId: string;
  badgeColor: string;
  colorClass: string;
  compilable: boolean;
}

export function detectFileLanguage(filename: string): LanguageInfo {
  const lower = filename.toLowerCase();
  if (lower.endsWith('.dew') || lower.endsWith('.dw')) {
    return { id: 'dew', label: 'Dew', shortLabel: 'DEW', monacoId: 'dew', badgeColor: '#005737', colorClass: 'lang-dew', compilable: true };
  }
  if (lower.endsWith('.rs')) {
    return { id: 'rust', label: 'Rust', shortLabel: 'RS', monacoId: 'rust', badgeColor: '#C25E08', colorClass: 'lang-rust', compilable: true };
  }
  if (lower.endsWith('.c')) {
    return { id: 'c', label: 'C99', shortLabel: 'C', monacoId: 'c', badgeColor: '#2563EB', colorClass: 'lang-c', compilable: true };
  }
  if (lower.endsWith('.h')) {
    return { id: 'c', label: 'C Header', shortLabel: 'H', monacoId: 'c', badgeColor: '#0284C7', colorClass: 'lang-h', compilable: false };
  }
  if (lower.endsWith('.zig')) {
    return { id: 'zig', label: 'Zig', shortLabel: 'ZIG', monacoId: 'zig', badgeColor: '#D97707', colorClass: 'lang-zig', compilable: true };
  }
  if (lower.endsWith('.lean')) {
    return { id: 'lean', label: 'Lean 4', shortLabel: 'LEAN', monacoId: 'lean', badgeColor: '#7C3AED', colorClass: 'lang-lean', compilable: true };
  }
  if (lower.endsWith('.k1')) {
    return { id: 'k1', label: 'K1', shortLabel: 'K1', monacoId: 'k1', badgeColor: '#0F766E', colorClass: 'lang-k1', compilable: true };
  }
  return { id: 'dew', label: 'Text', shortLabel: 'TXT', monacoId: 'plaintext', badgeColor: '#64756E', colorClass: 'lang-txt', compilable: false };
}

export function isCompilableSource(filename: string): boolean {
  return detectFileLanguage(filename).compilable;
}

const textCache = new Map<string, Promise<string>>();
const jsonCache = new Map<string, Promise<Record<string, string>>>();

function fetchCachedText(url: string): Promise<string> {
  let p = textCache.get(url);
  if (!p) {
    p = fetch(url)
      .then((resp) => {
        if (!resp.ok) throw new Error(`Failed to fetch ${url} (HTTP ${resp.status})`);
        return resp.text();
      })
      .catch((err) => {
        textCache.delete(url);
        throw err;
      });
    textCache.set(url, p);
  }
  return p;
}

function fetchCachedJson(url: string): Promise<Record<string, string>> {
  let p = jsonCache.get(url);
  if (!p) {
    p = fetch(url)
      .then((resp) => {
        if (!resp.ok) throw new Error(`Failed to fetch ${url} (HTTP ${resp.status})`);
        return resp.json() as Promise<Record<string, string>>;
      })
      .catch((err) => {
        jsonCache.delete(url);
        throw err;
      });
    jsonCache.set(url, p);
  }
  return p;
}

export function loadCHeaders(): Promise<Record<string, string>> {
  return fetchCachedJson('/wasm/rt/c-headers.json');
}

export function loadCLibcModules(): Promise<Record<string, string>> {
  return fetchCachedJson('/wasm/rt/c-libc.json');
}

export function loadRustRuntime(): Promise<string> {
  return fetchCachedText('/wasm/rt/rust_rt.dew');
}

export function loadK1Runtime(): Promise<string> {
  return fetchCachedText('/wasm/rt/k1_rt.dew');
}

export function loadZigRuntime(): Promise<string> {
  return fetchCachedText('/wasm/rt/zig_rt.dew');
}

// Note: Rust bang-macros (`println!`, `vec!`, etc.) end with `\W` (`!`), so they must NOT use trailing `\b`.
const RUST_RT_TRIGGER_RE =
  /(?:\b(?:println|print|eprintln|eprint|format|vec|panic|assert|assert_eq|assert_ne)!|\b(?:Vec|String|Box|Arc|Rc|HashMap|BTreeMap|VecDeque|BinaryHeap|rust_rt_)\b)/;
const K1_RT_TRIGGER_RE =
  /\b(?:println|print|eprintln|List|StringBuilder|Map|k1_rt_|std\/time)\b/;
const ZIG_RT_TRIGGER_RE =
  /@import\s*\(\s*"std"\s*\)|\b(?:Allocator|ArenaAllocator|GeneralPurposeAllocator|FixedBufferAllocator|zig_rt_)\b/;

const LIBC_STDIO_RE =
  /\b(?:printf|fprintf|sprintf|snprintf|vprintf|vfprintf|vsprintf|vsnprintf|puts|fputs|putchar|fputc|putc|fgetc|getc|getchar|ungetc|fgets|fwrite|fread|fopen|fdopen|freopen|fclose|fflush|fseek|ftell|rewind|setvbuf|setbuf|clearerr|fileno|ferror|feof|perror|remove|rename|stdin|stdout|stderr)\b/;
const LIBC_SCANF_RE = /\b(?:scanf|sscanf|fscanf)\b/;
const LIBC_MALLOC_RE = /\b(?:malloc|calloc|realloc|free|aligned_alloc)\b/;
const LIBC_STRING_RE =
  /\b(?:strlen|strnlen|strcmp|strncmp|strcpy|strncpy|strcat|strncat|strchr|strrchr|strstr|strtok|strtok_r|strndup|strerror|strspn|strcspn|strpbrk|memcpy|memmove|memset|memcmp|memchr|strdup)\b/;
const LIBC_STDLIB_RE =
  /\b(?:atoi|atol|atoll|atof|strtol|strtoul|strtoll|strtoull|strtoimax|strtoumax|strtod|strtof|qsort|bsearch|abs|labs|llabs|exit|_Exit|atexit|abort|getenv|rand|srand)\b/;
const LIBC_CTYPE_RE =
  /\b(?:isalpha|isdigit|isalnum|isspace|isblank|iscntrl|isgraph|isascii|isupper|islower|isxdigit|isprint|ispunct|toupper|tolower)\b/;
const LIBC_MATH_RE =
  /\b(?:sin|cos|tan|asin|acos|atan|atan2|sinh|cosh|tanh|exp|exp2|expm1|log|log2|log10|log1p|pow|sqrt|cbrt|hypot|fabs|floor|ceil|trunc|round|fmod|fmax|fmin|ldexp|frexp|copysign|sinf|cosf|tanf|sqrtf|fabsf|floorf|ceilf|powf|expf|logf)\b/;
const LIBC_TIME_RE = /\b(?:time|clock|clock_gettime|difftime|mktime|gmtime|localtime)\b/;
const LIBC_POSIX_RE = /\b(?:open|close|read|write|lseek|stat|fstat|mkdir|unlink|rmdir|getcwd|getpid|access|isatty|fcntl|sleep|usleep)\b/;

function stripLineAndBlockComments(src: string): string {
  return src
    .replace(/\/\*[\s\S]*?\*\//g, ' ')
    .replace(/\/\/[^\n]*/g, ' ')
    .replace(/'(?:\\.|[^'\\])*'/g, "''")
    .replace(/"(?:\\.|[^"\\])*"/g, '""');
}

function dewUsesBuiltinSmartPtr(dewSources: string[]): boolean {
  const cleaned = dewSources.map(stripLineAndBlockComments);
  // Global (non-local) shadowing applies across the package; `local` shadowing only applies to that file.
  const globalShadow = new Set<string>();
  for (const clean of cleaned) {
    for (const sp of ['Box', 'Arc', 'Rc']) {
      if (new RegExp(`(?<!\\blocal\\s+)\\b(?:struct|enum|type|opaque\\s+type)\\s+${sp}\\b`).test(clean)) {
        globalShadow.add(sp);
      }
    }
  }
  for (const clean of cleaned) {
    if (/(?:^|\n)\s*freestanding\s*;/.test(clean)) continue;
    for (const sp of ['Box', 'Arc', 'Rc']) {
      if (globalShadow.has(sp)) continue;
      const localShadow = new RegExp(`\\blocal\\s+(?:struct|enum|type|opaque\\s+type)\\s+${sp}\\b`).test(clean);
      if (!localShadow && new RegExp(`\\b${sp}\\s*(?:::<|::|<)`).test(clean)) return true;
    }
  }
  return false;
}

export interface PreparedPolyglotBuild {
  files: Record<string, string>;
  sources: string[];
  cLineMaps: Map<string, LineOrigin[]>;
  preprocessDiagnostics: CompilerDiagnostic[];
  attachedRuntimes: string[];
  activeLanguages: LanguageInfo[];
}

/**
 * Prepare a multi-file polyglot workspace for compilation with `dewdrop.wasm`.
 */
export async function preparePolyglotBuild(options: {
  workspaceFiles: Record<string, string>;
  proveMode?: boolean;
}): Promise<PreparedPolyglotBuild> {
  const { workspaceFiles, proveMode = false } = options;
  const compileFiles: Record<string, string> = {};
  const sources: string[] = [];
  const cLineMaps = new Map<string, LineOrigin[]>();
  const preprocessDiagnostics: CompilerDiagnostic[] = [];
  const attachedRuntimes: string[] = [];

  const filenames = Object.keys(workspaceFiles).sort((a, b) => {
    // Keep main.* first for clean entry/disassembly ordering
    const aMain = /(?:^|\/)main\.[a-z0-9]+$/i.test(a) ? 0 : 1;
    const bMain = /(?:^|\/)main\.[a-z0-9]+$/i.test(b) ? 0 : 1;
    if (aMain !== bMain) return aMain - bMain;
    return a.localeCompare(b);
  });

  let hasC = false;
  let hasH = false;
  let needsRustRt = false;
  let needsK1Rt = false;
  let needsZigRt = false;
  let combinedDew = '';
  const dewFiles: string[] = [];
  let rawCombinedC = '';
  const langMap = new Map<PlaygroundLanguage, LanguageInfo>();

  for (const name of filenames) {
    const src = workspaceFiles[name] ?? '';
    const info = detectFileLanguage(name);
    if (info.compilable || name.toLowerCase().endsWith('.h')) {
      langMap.set(info.id, info);
    }
    if (name.toLowerCase().endsWith('.c')) {
      hasC = true;
      rawCombinedC += `\n${stripLineAndBlockComments(src)}`;
    } else if (name.toLowerCase().endsWith('.h')) {
      hasH = true;
      rawCombinedC += `\n${stripLineAndBlockComments(src)}`;
    }
    if (name.toLowerCase().endsWith('.dew') || name.toLowerCase().endsWith('.dw')) {
      combinedDew += `\n${src}`;
      dewFiles.push(src);
    }
    if (name.toLowerCase().endsWith('.rs') && RUST_RT_TRIGGER_RE.test(stripLineAndBlockComments(src))) {
      needsRustRt = true;
    }
    if (name.toLowerCase().endsWith('.k1') && K1_RT_TRIGGER_RE.test(stripLineAndBlockComments(src))) {
      needsK1Rt = true;
    }
    if (name.toLowerCase().endsWith('.zig') && ZIG_RT_TRIGGER_RE.test(stripLineAndBlockComments(src))) {
      needsZigRt = true;
    }
  }

  let systemHeaders: Record<string, string> = {};
  if (hasC || hasH) {
    try {
      systemHeaders = await loadCHeaders();
    } catch {
      systemHeaders = {};
    }
  }

  const includedHeaders = new Set<string>();
  for (const name of filenames) {
    const src = workspaceFiles[name] ?? '';
    if (!isCompilableSource(name)) continue;

    if (name.toLowerCase().endsWith('.c')) {
      const pp = preprocessCSource({
        filename: name,
        source: src,
        workspaceFiles,
        systemHeaders,
        proveMode,
      });
      compileFiles[name] = pp.code;
      cLineMaps.set(name, pp.lineMap);
      for (const origin of pp.lineMap) {
        if (origin.file.toLowerCase().endsWith('.h')) {
          includedHeaders.add(origin.file);
        }
      }
      for (const err of pp.errors) {
        preprocessDiagnostics.push({
          severity: 'error',
          message: err.message,
          file: err.file,
          line: err.line,
          col: 0,
        });
      }
      sources.push(name);
    } else {
      compileFiles[name] = src;
      sources.push(name);
    }
  }

  // Pass standalone `.h` files (not already `#include`d by any `.c` file) directly to C99
  // so structs declared in a header work seamlessly across Dew, Rust, Zig, K1, and Lean!
  for (const name of filenames) {
    if (!name.toLowerCase().endsWith('.h')) continue;
    if (includedHeaders.has(name)) continue;
    const src = workspaceFiles[name] ?? '';
    const pp = preprocessCSource({
      filename: name,
      source: src,
      workspaceFiles,
      systemHeaders,
      proveMode,
    });
    compileFiles[name] = pp.code;
    cLineMaps.set(name, pp.lineMap);
    for (const err of pp.errors) {
      preprocessDiagnostics.push({
        severity: 'error',
        message: err.message,
        file: err.file,
        line: err.line,
        col: 0,
      });
    }
    sources.push(name);
  }

  // Attach Dew playground I/O prelude when any Dew file references write / write_ln / log_*
  if (combinedDew) {
    if (dewUsesBuiltinSmartPtr(dewFiles)) {
      needsRustRt = true;
    }
    const prelude = buildPlaygroundPrelude(combinedDew, true);
    if (prelude) {
      compileFiles['__prelude.dew'] = prelude;
      sources.push('__prelude.dew');
    }
  }

  // Demand-load polyglot runtimes in parallel
  const tasks: Promise<void>[] = [];

  if (needsRustRt) {
    tasks.push(
      loadRustRuntime().then((code) => {
        compileFiles['__rust_rt.dew'] = code;
        sources.push('__rust_rt.dew');
        attachedRuntimes.push('rust_rt.dew');
      }),
    );
  }

  if (needsK1Rt) {
    tasks.push(
      loadK1Runtime().then((code) => {
        compileFiles['__k1_rt.dew'] = code;
        sources.push('__k1_rt.dew');
        attachedRuntimes.push('k1_rt.dew');
      }),
    );
  }

  if (needsZigRt) {
    tasks.push(
      loadZigRuntime().then((code) => {
        compileFiles['__zig_rt.dew'] = code;
        sources.push('__zig_rt.dew');
        attachedRuntimes.push('zig_rt.dew');
      }),
    );
  }

  if (hasC) {
    const libcNeeded = new Set<string>();
    const addLibc = (mod: string) => libcNeeded.add(mod);

    if (LIBC_STDIO_RE.test(rawCombinedC)) {
      addLibc('libc_stdio.dew');
      addLibc('libc_printf.dew');
      addLibc('libc_string.dew');
      addLibc('libc_errno.dew');
      addLibc('libc_posix.dew');
      addLibc('libc_malloc.dew');
    }
    if (LIBC_SCANF_RE.test(rawCombinedC)) {
      addLibc('libc_scanf.dew');
      addLibc('libc_stdio.dew');
      addLibc('libc_stdlib.dew');
      addLibc('libc_string.dew');
      addLibc('libc_ctype.dew');
      addLibc('libc_errno.dew');
      addLibc('libc_posix.dew');
      addLibc('libc_malloc.dew');
    }
    if (LIBC_MALLOC_RE.test(rawCombinedC)) {
      addLibc('libc_malloc.dew');
      addLibc('libc_string.dew');
      addLibc('libc_errno.dew');
    }
    if (LIBC_STRING_RE.test(rawCombinedC)) {
      addLibc('libc_string.dew');
      addLibc('libc_errno.dew');
      addLibc('libc_malloc.dew');
    }
    if (LIBC_STDLIB_RE.test(rawCombinedC)) {
      addLibc('libc_stdlib.dew');
      addLibc('libc_string.dew');
      addLibc('libc_ctype.dew');
      addLibc('libc_errno.dew');
      addLibc('libc_malloc.dew');
    }
    if (LIBC_CTYPE_RE.test(rawCombinedC)) {
      addLibc('libc_ctype.dew');
    }
    if (LIBC_MATH_RE.test(rawCombinedC)) {
      addLibc('libc_math.dew');
      addLibc('math.dew');
      addLibc('libc_errno.dew');
    }
    if (LIBC_TIME_RE.test(rawCombinedC)) {
      addLibc('libc_time.dew');
      addLibc('time.dew');
      addLibc('math.dew');
      addLibc('libc_errno.dew');
    }
    if (LIBC_POSIX_RE.test(rawCombinedC)) {
      addLibc('libc_posix.dew');
      addLibc('libc_errno.dew');
      addLibc('libc_string.dew');
      addLibc('libc_malloc.dew');
    }

    if (libcNeeded.size > 0) {
      tasks.push(
        loadCLibcModules().then((bundle) => {
          for (const mod of Array.from(libcNeeded).sort()) {
            if (bundle[mod]) {
              const vname = `__${mod}`;
              compileFiles[vname] = bundle[mod];
              sources.push(vname);
              attachedRuntimes.push(mod);
            }
          }
        }),
      );
    }
  }

  await Promise.all(tasks);

  return {
    files: compileFiles,
    sources,
    cLineMaps,
    preprocessDiagnostics,
    attachedRuntimes,
    activeLanguages: Array.from(langMap.values()),
  };
}

/**
 * Remap compiler diagnostics from preprocessed `.c` line numbers back to the
 * original user `.c` / `.h` file & line.
 */
export function remapCompilerDiagnostics(
  diagnostics: CompilerDiagnostic[],
  cLineMaps: Map<string, LineOrigin[]>,
): CompilerDiagnostic[] {
  return diagnostics.map((d) => {
    const map = cLineMaps.get(d.file);
    if (!map || d.line < 0 || d.line >= map.length) return d;
    const origin = map[d.line];
    if (!origin) return d;
    return {
      ...d,
      file: origin.file,
      line: origin.line,
    };
  });
}
