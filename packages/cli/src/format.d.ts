export interface FormatResult {
  changed: boolean;
  bytes: Buffer;
  text: string;
}

export interface FormatOptions {
  indentWidth?: number;
  modulePath?: string;
}

export function resolveLanguageModulePath(explicitPath?: string): string;
export function loadLanguageEngine(explicitPath?: string): Promise<Record<string, any>>;
export function applyFormatPlan(sourceText: string, ops: Uint32Array | number[]): FormatResult;
export function formatSource(sourceText: string, options?: FormatOptions): Promise<FormatResult>;
