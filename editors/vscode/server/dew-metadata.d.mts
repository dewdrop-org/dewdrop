export const SEMANTIC_TOKEN_TYPES: string[];
export const SEMANTIC_TOKEN_MODIFIERS: string[];
export const DIAGNOSTIC_MESSAGES: Record<number, [string, string]>;
export const BUILTIN_COMPLETIONS: Record<number, [string, number, string]>;
export const BUILTIN_SIGNATURES: Record<string, string>;
export const BUILTIN_DOCS: Record<string, string>;

export interface FormatPlanResult {
  changed: boolean;
  bytes: Uint8Array;
  text: string;
}

export function applyFormatPlan(sourceText: string, ops: Uint32Array | readonly number[]): FormatPlanResult;
export function cleanDocComment(raw: string): string;
export function splitSignatureParams(sig: string): string[];
export function formatHoverContent(
  kind: number,
  name: string,
  sig: string,
  doc: string,
): { codeBlock: string; extraDoc: string };
