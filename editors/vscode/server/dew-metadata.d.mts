export interface DewMetadataEngine {
  metadata_semantic_token_types(): string | null;
  metadata_semantic_token_modifiers(): string | null;
  metadata_diagnostic(code_num: number): { found: boolean; code: string | null; message: string | null };
  metadata_builtin_completion(bid: number): {
    found: boolean;
    kind: number;
    label: string | null;
    detail: string | null;
    doc: string | null;
  };
  metadata_builtin_signature(name: string | null): string | null;
  metadata_builtin_doc(name: string | null): string | null;
  format_hover_markdown(kind: number, name: string | null, sig: string | null, raw_doc: string | null): Uint8Array;
  metadata_signature_param_spans(sig: string | null): number[];
  metadata_unquote_string(raw: string | null): Uint8Array;
  metadata_rename_error(status: number, new_name: string | null): Uint8Array;
  query_code_action_range(
    line_text: string | null,
    line_count: number,
    code: string | null,
    sl: number,
    sc: number,
    el: number,
    ec: number,
  ): {
    found: boolean;
    preferred: boolean;
    start_line: number;
    start_col: number;
    end_line: number;
    end_col: number;
  };
  query_code_action_payload(
    line_text: string | null,
    code: string | null,
    sc: number,
    ec: number,
  ): Uint8Array;
}

export interface SemanticTokenLegend {
  tokenTypes: string[];
  tokenModifiers: string[];
}

export interface BuiltinCompletionEntry {
  label: string;
  kind: number;
  detail: string;
  doc: string;
}

export interface CodeActionFix {
  title: string;
  preferred: boolean;
  range: {
    start: { line: number; character: number };
    end: { line: number; character: number };
  };
  newText: string;
}

export interface FormatPlanResult {
  changed: boolean;
  bytes: Uint8Array;
  text: string;
}

export function getSemanticTokenLegend(dew: DewMetadataEngine): SemanticTokenLegend;
export function getDiagnosticMeta(dew: DewMetadataEngine, codeNum: number): [string, string];
export function getBuiltinCompletion(dew: DewMetadataEngine, bid: number): BuiltinCompletionEntry | null;
export function getBuiltinSignature(dew: DewMetadataEngine, name: string): { label: string; doc: string };
export function formatHoverMarkdown(
  dew: DewMetadataEngine,
  kind: number,
  name: string,
  sig: string,
  rawDoc: string,
): string;
export function splitSignatureParams(dew: DewMetadataEngine, sig: string): string[];
export function unquoteDewString(dew: DewMetadataEngine, raw: string): string;
export function getRenameErrorMessage(dew: DewMetadataEngine, status: number, newName: string): string;
export function getCodeActionForDiagnostic(
  dew: DewMetadataEngine,
  lineText: string,
  lineCount: number,
  code: string,
  range: { start: { line: number; character: number }; end: { line: number; character: number } },
): CodeActionFix | null;
export function applyFormatPlan(sourceText: string, ops: Uint32Array | readonly number[]): FormatPlanResult;
