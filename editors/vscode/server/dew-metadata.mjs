// Shared browser- and Node-compatible Dew language service Wasm metadata helpers.
// Consumed by both the VS Code LSP server (`editors/vscode/server/lsp.mjs`) and the
// browser Monaco playground (`website/src/lib/playground/{monaco-dew,wasm-compiler}.ts`).
// All syntax, diagnostic, builtin, hover, signature, and quickfix metadata is served
// directly from `dew-language.wasm` (`tooling/analysis/metadata.dew`).

const utf8Enc = new TextEncoder();
const utf8Dec = new TextDecoder('utf-8');

const legendCache = new WeakMap();

export function getSemanticTokenLegend(dew) {
  let cached = legendCache.get(dew);
  if (!cached) {
    const typesRaw = dew.metadata_semantic_token_types() || '';
    const modsRaw = dew.metadata_semantic_token_modifiers() || '';
    cached = {
      tokenTypes: typesRaw ? typesRaw.split('\n') : [],
      tokenModifiers: modsRaw ? modsRaw.split('\n') : [],
    };
    legendCache.set(dew, cached);
  }
  return cached;
}

export function getDiagnosticMeta(dew, codeNum) {
  const meta = dew.metadata_diagnostic(codeNum);
  if (meta && meta.found) {
    return [meta.code || '', meta.message || ''];
  }
  return [`E${String(codeNum).padStart(3, '0')}`, 'Analysis error'];
}

export function getBuiltinCompletion(dew, bid) {
  const info = dew.metadata_builtin_completion(bid);
  if (!info || !info.found || !info.label) return null;
  return {
    label: info.label,
    kind: info.kind,
    detail: info.detail || '',
    doc: info.doc || '',
  };
}

export function getBuiltinSignature(dew, name) {
  if (!name) return { label: '', doc: '' };
  return {
    label: dew.metadata_builtin_signature(name) || '',
    doc: dew.metadata_builtin_doc(name) || '',
  };
}

export function formatHoverMarkdown(dew, kind, name, sig, rawDoc) {
  const bytes = dew.format_hover_markdown(kind, name || '', sig || '', rawDoc || '');
  return utf8Dec.decode(bytes);
}

export function splitSignatureParams(dew, sig) {
  if (!sig) return [];
  const spans = dew.metadata_signature_param_spans(sig);
  if (!spans || spans.length < 2) return [];
  const bytes = utf8Enc.encode(sig);
  const out = [];
  for (let i = 0; i + 1 < spans.length; i += 2) {
    out.push(utf8Dec.decode(bytes.subarray(spans[i], spans[i + 1])));
  }
  return out;
}

export function unquoteDewString(dew, raw) {
  if (!raw) return '';
  return utf8Dec.decode(dew.metadata_unquote_string(raw));
}

export function getRenameErrorMessage(dew, status, newName) {
  return utf8Dec.decode(dew.metadata_rename_error(status, newName || ''));
}

export function getCodeActionForDiagnostic(dew, lineText, lineCount, code, range) {
  if (!code || !range) return null;
  const res = dew.query_code_action_range(
    lineText || '',
    lineCount,
    code,
    range.start.line,
    range.start.character,
    range.end.line,
    range.end.character,
  );
  if (!res || !res.found) return null;
  const payload = dew.query_code_action_payload(
    lineText || '',
    code,
    range.start.character,
    range.end.character,
  );
  const sep = payload.indexOf(0);
  if (sep < 0) return null;
  const title = utf8Dec.decode(payload.subarray(0, sep));
  const newText = utf8Dec.decode(payload.subarray(sep + 1));
  return {
    title,
    preferred: res.preferred,
    range: {
      start: { line: res.start_line, character: res.start_col },
      end: { line: res.end_line, character: res.end_col },
    },
    newText,
  };
}

export function applyFormatPlan(sourceText, ops) {
  const sourceBytes = utf8Enc.encode(sourceText);
  if (ops.length === 0) {
    return { changed: sourceBytes.length > 0, bytes: new Uint8Array(0), text: '' };
  }
  if (ops.length === 2 && ops[0] === 0 && ops[1] === sourceBytes.length) {
    return { changed: false, bytes: sourceBytes, text: sourceText };
  }
  let total = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      if (b > a && b <= sourceBytes.length) {
        total += b - a;
      }
    } else {
      const spaces = a & 0x7fffffff;
      total += (b === 10 ? 1 : b === 20 ? 2 : 0) + spaces;
    }
  }
  const out = new Uint8Array(total);
  let dst = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      if (b > a && b <= sourceBytes.length) {
        out.set(sourceBytes.subarray(a, b), dst);
        dst += b - a;
      }
    } else {
      const spaces = a & 0x7fffffff;
      if (b === 10) {
        out[dst++] = 10;
      } else if (b === 20) {
        out[dst++] = 10;
        out[dst++] = 10;
      }
      if (spaces > 0) {
        out.fill(32, dst, dst + spaces);
        dst += spaces;
      }
    }
  }
  const text = utf8Dec.decode(out);
  return { changed: text !== sourceText, bytes: out, text };
}
