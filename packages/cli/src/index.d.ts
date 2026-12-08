export * from './compiler.d.ts';
export * from './format.d.ts';

export const VERSION: string;

export function resolveDebuggerModulePath(explicitPath?: string): string;
export function loadDebuggerEngine(explicitPath?: string): Promise<Record<string, any>>;
