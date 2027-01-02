export interface CompilerDiagnostic {
  severity: 'error' | 'warning';
  message: string;
  file: string;
  line: number;
  col: number;
}

export interface CompileOptions {
  args?: string[];
  files?: Record<string, string | Uint8Array>;
  stdin?: string | Uint8Array;
  preopenDir?: string;
  wasmSource?: string | Uint8Array | Buffer | WebAssembly.Module;
}

export interface CompileResult {
  exitCode: number;
  artifact: Uint8Array;
  stderr: string;
  diagnostics: CompilerDiagnostic[];
  elapsedMs: number;
}

export const TARGET_ALIASES: Readonly<Record<string, string>>;

export function normalizeTarget(raw: string): string;
export function resolveCompilerWasmPath(explicitPath?: string): string | null;
export function loadCompilerWasm(
  source?: string | Uint8Array | Buffer | WebAssembly.Module,
): Promise<{ module: WebAssembly.Module; path: string | null }>;
export function parseCompilerDiagnostics(stderrText: string): CompilerDiagnostic[];
export function compile(options?: CompileOptions): Promise<CompileResult>;
export const compileWithWasm: typeof compile;
export function pathsReferToSameFile(rawA: string, rawB: string, cwd?: string): boolean;
export function parseCompilerCliArgs(
  rawArgs: string[],
  options?: { allowOutput?: boolean; cwd?: string },
): {
  outPath: string | null;
  compilerArgs: string[];
  files: Record<string, Uint8Array>;
  hasSourceFiles: boolean;
  sourcePaths: string[];
};
export function runCompilerCli(
  rawArgs: string[],
  options?: { checkOnly?: boolean; dumpIr?: boolean; cwd?: string },
): Promise<number>;
