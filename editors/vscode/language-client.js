const childProcess = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const vscode = require('vscode');

const SEMANTIC_TOKEN_TYPES = [
  'comment', 'keyword', 'type', 'struct', 'enum', 'enumMember', 'function',
  'parameter', 'variable', 'property', 'number', 'string', 'operator', 'macro', 'typeParameter',
];
const SEMANTIC_TOKEN_MODIFIERS = ['declaration', 'readonly', 'defaultLibrary', 'modification'];
const DEW_LANGUAGE_SELECTOR = { language: 'dew' };
const DEW_AND_LEAN_SELECTOR = [
  { language: 'dew' },
  { language: 'lean4' },
  { language: 'lean' },
];
const SUPPORTED_LANGUAGE_IDS = new Set(['dew', 'lean4', 'lean']);
const MAX_HEADER_BYTES = 16 * 1024;
const MAX_CONTENT_LENGTH = 64 * 1024 * 1024;

function isSupportedLanguageDocument(doc) {
  return Boolean(doc && SUPPORTED_LANGUAGE_IDS.has(doc.languageId));
}

function toVscodeRange(r) {
  return new vscode.Range(
    new vscode.Position(r.start.line, r.start.character),
    new vscode.Position(r.end.line, r.end.character),
  );
}

function toLspPosition(p) {
  return { line: p.line, character: p.character };
}

function toLspRange(r) {
  return { start: toLspPosition(r.start), end: toLspPosition(r.end) };
}

function toVscodeDiagSeverity(sev) {
  if (sev === 2) return vscode.DiagnosticSeverity.Warning;
  if (sev === 3) return vscode.DiagnosticSeverity.Information;
  if (sev === 4) return vscode.DiagnosticSeverity.Hint;
  return vscode.DiagnosticSeverity.Error;
}

function toVscodeSymbol(sym) {
  const out = new vscode.DocumentSymbol(
    sym.name,
    sym.detail || '',
    Math.max(0, (sym.kind || 12) - 1),
    toVscodeRange(sym.range),
    toVscodeRange(sym.selectionRange),
  );
  if (Array.isArray(sym.children) && sym.children.length > 0) {
    out.children = sym.children.map(toVscodeSymbol);
  }
  return out;
}

function resolveBundledArtifact(extension, settingKey, serverFile, buildFile) {
  const cfg = vscode.workspace.getConfiguration('dewdrop');
  const configured = cfg.get(settingKey);
  const candidates = [
    configured && path.resolve(configured),
    path.join(extension.extensionPath, 'server', serverFile),
    path.resolve(extension.extensionPath, '..', '..', 'build', 'language-service', buildFile || serverFile),
  ].filter(Boolean);
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) return candidate;
  }
  return null;
}

function resolveLanguageModule(extension) {
  return resolveBundledArtifact(extension, 'languageServicePath', 'dew-language.mjs');
}

class DewLspClient {
  constructor(extension, output) {
    this.extension = extension;
    this.output = output;
    this.diagnostics = vscode.languages.createDiagnosticCollection('dewdrop');
    this.child = null;
    this.nextId = 1;
    this.pending = new Map();
    this._chunks = [];
    this._bufferedBytes = 0;
    this._pendingLength = -1;
    this.ready = false;
    this.readyPromise = null;
    this._syncedOpenUris = new Set();
    this._liveOpenGen = new Map();
    this._closedDocs = new WeakSet();
    this._openSeq = 0;
  }

  trackOpen(doc) {
    if (!doc || !doc.uri) return 0;
    const gen = ++this._openSeq;
    this._liveOpenGen.set(doc.uri.toString(), gen);
    return gen;
  }

  isOpenGenCurrent(doc, gen) {
    if (!doc || !doc.uri || doc.isClosed || this._closedDocs.has(doc)) return false;
    return this._liveOpenGen.get(doc.uri.toString()) === gen;
  }

  async start() {
    if (this.readyPromise) return this.readyPromise;
    this.readyPromise = this._spawnAndInit();
    return this.readyPromise;
  }

  _resetTransport(reason) {
    for (const [, entry] of this.pending) {
      entry.reject(new Error(reason));
    }
    this.pending.clear();
    this.child = null;
    this.ready = false;
    this.readyPromise = null;
    this._chunks = [];
    this._bufferedBytes = 0;
    this._pendingLength = -1;
    this._syncedOpenUris.clear();
  }

  _failFraming(reason) {
    this.output.appendLine(`Dew language service framing error: ${reason}`);
    const child = this.child;
    this._resetTransport(reason);
    if (child && child.exitCode === null) {
      try {
        child.kill();
      } catch {
        // ignore
      }
    }
  }

  async _spawnAndInit() {
    const modulePath = resolveLanguageModule(this.extension);
    if (!modulePath) {
      this.output.appendLine(
        'Dew language service bundle (dew-language.mjs) not found; grammar and snippets remain active. ' +
          'Run `just language-service` to build the Wasm language service.',
      );
      return false;
    }
    const serverScript = path.join(this.extension.extensionPath, 'server', 'lsp.mjs');
    const compilerWasm = resolveBundledArtifact(this.extension, 'compilerWasmPath', 'dewdrop.wasm');
    let child = null;
    try {
      child = childProcess.spawn(process.execPath, [serverScript], {
        stdio: ['pipe', 'pipe', 'pipe'],
        env: {
          ...process.env,
          ELECTRON_RUN_AS_NODE: '1',
          DEW_LANGUAGE_SERVICE: modulePath,
          ...(compilerWasm ? { DEWDROP_COMPILER_WASM: compilerWasm } : {}),
        },
        windowsHide: true,
      });
      this.child = child;
      child.once('error', (err) => {
        this.output.appendLine(`Dew language service spawn error: ${err.message}`);
        if (this.child === child) {
          this._resetTransport(`Dew language service spawn error: ${err.message}`);
        }
      });
      child.stdout.on('data', (chunk) => {
        if (this.child === child) this._onData(chunk);
      });
      child.stderr.setEncoding('utf8').on('data', (text) => this.output.append(text));
      child.once('exit', (code, signal) => {
        if (this.child === child) {
          this._resetTransport(`Dew language service exited (${code ?? signal})`);
        }
      });

      await this.request('initialize', {
        processId: process.pid,
        rootUri: vscode.workspace.workspaceFolders?.[0]?.uri.toString() ?? null,
        capabilities: {},
      });
      this.notify('initialized', {});
      this.ready = true;

      for (const doc of vscode.workspace.textDocuments) {
        if (isSupportedLanguageDocument(doc) && !doc.isClosed && !this._closedDocs.has(doc)) {
          this.didOpen(doc);
        }
      }
      return true;
    } catch (err) {
      this.output.appendLine(`Dew language service failed to start: ${err?.message || err}`);
      if (child && child.exitCode === null) {
        try {
          child.kill();
        } catch {
          // ignore
        }
      }
      if (this.child === child) {
        this._resetTransport(`Dew language service failed to start: ${err?.message || err}`);
      } else {
        this.ready = false;
        this.readyPromise = null;
      }
      return false;
    }
  }

  async restart() {
    await this.stop();
    await this.start();
  }

  async stop() {
    this.diagnostics.clear();
    this.ready = false;
    const child = this.child;
    if (!child) {
      this.readyPromise = null;
      return;
    }
    let timer = null;
    try {
      await Promise.race([
        this.request('shutdown', null),
        new Promise((_, reject) => {
          timer = setTimeout(() => reject(new Error('LSP shutdown timed out')), 1500);
        }),
      ]);
      if (this.child === child) this.notify('exit', null);
    } catch {
      // Ignore shutdown error/timeout and terminate child
    } finally {
      if (timer !== null) clearTimeout(timer);
    }
    if (child.exitCode === null) {
      child.kill();
    }
    if (this.child === child) {
      this._resetTransport('Dew language service stopped');
    }
  }

  _write(payload) {
    if (!this.child || !this.child.stdin.writable) return;
    const body = Buffer.from(JSON.stringify(payload), 'utf8');
    const header = Buffer.from(`Content-Length: ${body.length}\r\n\r\n`, 'ascii');
    this.child.stdin.write(header);
    this.child.stdin.write(body);
  }

  notify(method, params) {
    this._write({ jsonrpc: '2.0', method, params });
  }

  request(method, params) {
    if (!this.child) return Promise.resolve(null);
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this._write({ jsonrpc: '2.0', id, method, params });
    });
  }

  async ensureRequest(method, params) {
    const ok = await this.start();
    if (!ok) return null;
    return this.request(method, params);
  }

  _onData(chunk) {
    if (!chunk || chunk.length === 0) return;
    this._chunks.push(chunk);
    this._bufferedBytes += chunk.length;
    for (;;) {
      if (this._pendingLength < 0) {
        const buf = this._chunks.length === 1 ? this._chunks[0] : Buffer.concat(this._chunks, this._bufferedBytes);
        const headerEnd = buf.indexOf('\r\n\r\n');
        if (headerEnd < 0) {
          if (buf.length > MAX_HEADER_BYTES) {
            this._failFraming('LSP header exceeds maximum size');
            return;
          }
          this._chunks = [buf];
          break;
        }
        if (headerEnd > MAX_HEADER_BYTES) {
          this._failFraming('LSP header exceeds maximum size');
          return;
        }
        const header = buf.subarray(0, headerEnd).toString('ascii');
        const rest = buf.subarray(headerEnd + 4);
        this._chunks = rest.length > 0 ? [rest] : [];
        this._bufferedBytes = rest.length;
        const match = /Content-Length:\s*(\d+)/i.exec(header);
        if (!match) {
          this._failFraming('Malformed LSP header: missing Content-Length');
          return;
        }
        const len = Number(match[1]);
        if (!Number.isSafeInteger(len) || len < 0 || len > MAX_CONTENT_LENGTH) {
          this._failFraming('Invalid LSP Content-Length');
          return;
        }
        this._pendingLength = len;
      }
      if (this._bufferedBytes < this._pendingLength) break;
      const combined = this._chunks.length === 1 ? this._chunks[0] : Buffer.concat(this._chunks, this._bufferedBytes);
      const len = this._pendingLength;
      this._pendingLength = -1;
      const raw = combined.subarray(0, len).toString('utf8');
      const tail = combined.subarray(len);
      if (tail.length === 0) {
        this._chunks = [];
        this._bufferedBytes = 0;
      } else {
        const kept = combined.byteLength > 65536 && tail.length * 4 < combined.byteLength ? Buffer.from(tail) : tail;
        this._chunks = [kept];
        this._bufferedBytes = kept.length;
      }
      let msg;
      try {
        msg = JSON.parse(raw);
      } catch {
        continue;
      }
      if (!msg || typeof msg !== 'object') continue;
      if (msg.id !== undefined && this.pending.has(msg.id)) {
        const entry = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) entry.reject(new Error(msg.error.message || 'LSP error'));
        else entry.resolve(msg.result);
      } else if (msg.method === 'textDocument/publishDiagnostics' && msg.params) {
        const uri = vscode.Uri.parse(msg.params.uri);
        const list = (msg.params.diagnostics || []).map((d) => {
          const item = new vscode.Diagnostic(toVscodeRange(d.range), d.message, toVscodeDiagSeverity(d.severity));
          item.code = d.code;
          item.source = d.source || 'dewdrop';
          return item;
        });
        this.diagnostics.set(uri, list);
      }
    }
  }

  didOpen(doc) {
    if (!this.child || !this.ready || !doc || !doc.uri || doc.isClosed || this._closedDocs.has(doc)) return;
    const uri = doc.uri.toString();
    if (this._syncedOpenUris.has(uri)) return;
    this._syncedOpenUris.add(uri);
    this.notify('textDocument/didOpen', {
      textDocument: {
        uri,
        languageId: doc.languageId,
        version: doc.version,
        text: doc.getText(),
      },
    });
  }

  didChange(event) {
    if (!this.child || !this.ready) return;
    this.notify('textDocument/didChange', {
      textDocument: { uri: event.document.uri.toString(), version: event.document.version },
      contentChanges: event.contentChanges.map((c) => ({
        range: toLspRange(c.range),
        text: c.text,
      })),
    });
  }

  didSave(doc) {
    if (!this.child || !this.ready) return;
    this.notify('textDocument/didSave', { textDocument: { uri: doc.uri.toString() } });
  }

  didClose(doc) {
    if (doc) this._closedDocs.add(doc);
    const uri = doc?.uri?.toString();
    if (uri) {
      this._liveOpenGen.delete(uri);
      this._syncedOpenUris.delete(uri);
    }
    if (!this.child || !this.ready || !uri) return;
    this.notify('textDocument/didClose', { textDocument: { uri } });
  }
}

function activateLanguageClient(extension) {
  const output = vscode.window.createOutputChannel('Dewdrop Language Service');
  const client = new DewLspClient(extension, output);
  const dewSelector = DEW_LANGUAGE_SELECTOR;
  const dewAndLeanSelector = DEW_AND_LEAN_SELECTOR;
  const legend = new vscode.SemanticTokensLegend(SEMANTIC_TOKEN_TYPES, SEMANTIC_TOKEN_MODIFIERS);

  extension.subscriptions.push(
    output,
    client.diagnostics,
    vscode.workspace.onDidOpenTextDocument((doc) => {
      if (!isSupportedLanguageDocument(doc)) return;
      const gen = client.trackOpen(doc);
      void client.start().then((ok) => {
        if (ok && client.isOpenGenCurrent(doc, gen)) client.didOpen(doc);
      });
    }),
    vscode.workspace.onDidChangeTextDocument((event) => {
      if (isSupportedLanguageDocument(event.document)) client.didChange(event);
    }),
    vscode.workspace.onDidSaveTextDocument((doc) => {
      if (isSupportedLanguageDocument(doc)) client.didSave(doc);
    }),
    vscode.workspace.onDidCloseTextDocument((doc) => {
      if (isSupportedLanguageDocument(doc)) client.didClose(doc);
    }),
    vscode.languages.registerHoverProvider(dewAndLeanSelector, {
      async provideHover(doc, pos) {
        const res = await client.ensureRequest('textDocument/hover', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!res?.contents) return undefined;
        const md = new vscode.MarkdownString(res.contents.value || '');
        return new vscode.Hover(md, res.range ? toVscodeRange(res.range) : undefined);
      },
    }),
    vscode.languages.registerDefinitionProvider(dewAndLeanSelector, {
      async provideDefinition(doc, pos) {
        const res = await client.ensureRequest('textDocument/definition', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!res?.uri) return undefined;
        return new vscode.Location(vscode.Uri.parse(res.uri), toVscodeRange(res.range));
      },
    }),
    vscode.languages.registerTypeDefinitionProvider(dewSelector, {
      async provideTypeDefinition(doc, pos) {
        const res = await client.ensureRequest('textDocument/typeDefinition', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!res?.uri) return undefined;
        return new vscode.Location(vscode.Uri.parse(res.uri), toVscodeRange(res.range));
      },
    }),
    vscode.languages.registerReferenceProvider(dewSelector, {
      async provideReferences(doc, pos, context) {
        const res = await client.ensureRequest('textDocument/references', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
          context: { includeDeclaration: context.includeDeclaration },
        });
        if (!Array.isArray(res)) return [];
        return res.map((loc) => new vscode.Location(vscode.Uri.parse(loc.uri), toVscodeRange(loc.range)));
      },
    }),
    vscode.languages.registerDocumentHighlightProvider(dewSelector, {
      async provideDocumentHighlights(doc, pos) {
        const res = await client.ensureRequest('textDocument/documentHighlight', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!Array.isArray(res)) return [];
        return res.map((h) => new vscode.DocumentHighlight(
          toVscodeRange(h.range),
          h.kind === 3 ? vscode.DocumentHighlightKind.Write : vscode.DocumentHighlightKind.Read,
        ));
      },
    }),
    vscode.languages.registerCompletionItemProvider(dewSelector, {
      async provideCompletionItems(doc, pos) {
        const res = await client.ensureRequest('textDocument/completion', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!Array.isArray(res)) return [];
        return res.map((entry) => {
          const item = new vscode.CompletionItem(entry.label, Math.max(0, (entry.kind || 6) - 1));
          if (entry.detail) item.detail = entry.detail;
          if (entry.sortText) item.sortText = entry.sortText;
          if (entry.documentation) {
            const docVal = typeof entry.documentation === 'string' ? entry.documentation : entry.documentation.value;
            if (docVal) item.documentation = new vscode.MarkdownString(docVal);
          }
          return item;
        });
      },
    }, '.', ':', '#'),
    vscode.languages.registerDocumentSymbolProvider(dewAndLeanSelector, {
      async provideDocumentSymbols(doc) {
        const res = await client.ensureRequest('textDocument/documentSymbol', {
          textDocument: { uri: doc.uri.toString() },
        });
        if (!Array.isArray(res)) return [];
        return res.map(toVscodeSymbol);
      },
    }),
    vscode.languages.registerWorkspaceSymbolProvider({
      async provideWorkspaceSymbols(query) {
        const res = await client.ensureRequest('workspace/symbol', { query });
        if (!Array.isArray(res)) return [];
        return res.map((s) => new vscode.SymbolInformation(
          s.name,
          Math.max(0, (s.kind || 12) - 1),
          s.containerName || '',
          new vscode.Location(vscode.Uri.parse(s.location.uri), toVscodeRange(s.location.range)),
        ));
      },
    }),
    vscode.languages.registerSignatureHelpProvider(dewSelector, {
      async provideSignatureHelp(doc, pos) {
        const res = await client.ensureRequest('textDocument/signatureHelp', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!res?.signatures?.length) return undefined;
        const help = new vscode.SignatureHelp();
        help.signatures = res.signatures.map((s) => {
          const info = new vscode.SignatureInformation(s.label);
          if (s.documentation) {
            const docVal = typeof s.documentation === 'string' ? s.documentation : s.documentation.value;
            if (docVal) info.documentation = new vscode.MarkdownString(docVal);
          }
          info.parameters = (s.parameters || []).map((p) => new vscode.ParameterInformation(p.label));
          return info;
        });
        help.activeSignature = res.activeSignature || 0;
        help.activeParameter = res.activeParameter || 0;
        return help;
      },
    }, '(', ','),
    vscode.languages.registerFoldingRangeProvider(dewSelector, {
      async provideFoldingRanges(doc) {
        const res = await client.ensureRequest('textDocument/foldingRange', {
          textDocument: { uri: doc.uri.toString() },
        });
        if (!Array.isArray(res)) return [];
        return res.map((r) => new vscode.FoldingRange(
          r.startLine,
          r.endLine,
          r.kind === 'comment' ? vscode.FoldingRangeKind.Comment : vscode.FoldingRangeKind.Region,
        ));
      },
    }),
    vscode.languages.registerInlayHintsProvider(dewSelector, {
      async provideInlayHints(doc, range) {
        const res = await client.ensureRequest('textDocument/inlayHint', {
          textDocument: { uri: doc.uri.toString() },
          range: toLspRange(range),
        });
        if (!Array.isArray(res)) return [];
        return res.map((h) => {
          const hint = new vscode.InlayHint(
            new vscode.Position(h.position.line, h.position.character),
            h.label,
            h.kind === 1 ? vscode.InlayHintKind.Type : vscode.InlayHintKind.Parameter,
          );
          hint.paddingLeft = Boolean(h.paddingLeft);
          hint.paddingRight = Boolean(h.paddingRight);
          return hint;
        });
      },
    }),
    vscode.languages.registerCodeActionsProvider(dewSelector, {
      async provideCodeActions(doc, range, context) {
        const res = await client.ensureRequest('textDocument/codeAction', {
          textDocument: { uri: doc.uri.toString() },
          range: toLspRange(range),
          context: {
            diagnostics: (context.diagnostics || []).map((d) => ({
              range: toLspRange(d.range),
              code: typeof d.code === 'object' ? d.code.value : d.code,
              message: d.message,
              source: d.source,
            })),
          },
        });
        if (!Array.isArray(res)) return [];
        return res.map((a) => {
          const act = new vscode.CodeAction(a.title, vscode.CodeActionKind.QuickFix);
          act.isPreferred = Boolean(a.isPreferred);
          if (a.edit?.changes) {
            const wsEdit = new vscode.WorkspaceEdit();
            for (const [uriStr, edits] of Object.entries(a.edit.changes)) {
              const u = vscode.Uri.parse(uriStr);
              for (const e of edits) {
                wsEdit.replace(u, toVscodeRange(e.range), e.newText);
              }
            }
            act.edit = wsEdit;
          }
          return act;
        });
      },
    }, { providedCodeActionKinds: [vscode.CodeActionKind.QuickFix] }),
    vscode.languages.registerCallHierarchyProvider(dewSelector, {
      async prepareCallHierarchy(doc, pos) {
        const res = await client.ensureRequest('textDocument/prepareCallHierarchy', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!Array.isArray(res) || res.length === 0) return undefined;
        return res.map((item) => new vscode.CallHierarchyItem(
          Math.max(0, (item.kind || 12) - 1),
          item.name,
          item.detail || '',
          vscode.Uri.parse(item.uri),
          toVscodeRange(item.range),
          toVscodeRange(item.selectionRange),
        ));
      },
      async provideCallHierarchyIncomingCalls(item) {
        const res = await client.ensureRequest('callHierarchy/incomingCalls', {
          item: {
            name: item.name,
            kind: item.kind + 1,
            uri: item.uri.toString(),
            range: toLspRange(item.range),
            selectionRange: toLspRange(item.selectionRange),
          },
        });
        if (!Array.isArray(res)) return [];
        return res.map((c) => new vscode.CallHierarchyIncomingCall(
          new vscode.CallHierarchyItem(
            Math.max(0, (c.from.kind || 12) - 1),
            c.from.name,
            c.from.detail || '',
            vscode.Uri.parse(c.from.uri),
            toVscodeRange(c.from.range),
            toVscodeRange(c.from.selectionRange),
          ),
          (c.fromRanges || []).map(toVscodeRange),
        ));
      },
      async provideCallHierarchyOutgoingCalls(item) {
        const res = await client.ensureRequest('callHierarchy/outgoingCalls', {
          item: {
            name: item.name,
            kind: item.kind + 1,
            uri: item.uri.toString(),
            range: toLspRange(item.range),
            selectionRange: toLspRange(item.selectionRange),
          },
        });
        if (!Array.isArray(res)) return [];
        return res.map((c) => new vscode.CallHierarchyOutgoingCall(
          new vscode.CallHierarchyItem(
            Math.max(0, (c.to.kind || 12) - 1),
            c.to.name,
            c.to.detail || '',
            vscode.Uri.parse(c.to.uri),
            toVscodeRange(c.to.range),
            toVscodeRange(c.to.selectionRange),
          ),
          (c.fromRanges || []).map(toVscodeRange),
        ));
      },
    }),
    vscode.languages.registerSelectionRangeProvider(dewSelector, {
      async provideSelectionRanges(doc, positions) {
        const res = await client.ensureRequest('textDocument/selectionRange', {
          textDocument: { uri: doc.uri.toString() },
          positions: positions.map(toLspPosition),
        });
        if (!Array.isArray(res)) return [];
        const convert = (node) => (node
          ? new vscode.SelectionRange(toVscodeRange(node.range), convert(node.parent))
          : undefined);
        return res.map(convert).filter(Boolean);
      },
    }),
    vscode.languages.registerCodeLensProvider(dewAndLeanSelector, {
      async provideCodeLenses(doc) {
        const res = await client.ensureRequest('textDocument/codeLens', {
          textDocument: { uri: doc.uri.toString() },
        });
        if (!Array.isArray(res)) return [];
        return res.map((l) => {
          const lens = new vscode.CodeLens(toVscodeRange(l.range));
          if (l.command) {
            if (l.command.command === 'editor.action.showReferences' && Array.isArray(l.command.arguments) && l.command.arguments.length >= 2) {
              lens.command = {
                title: l.command.title,
                command: 'dewdrop.showReferences',
                arguments: l.command.arguments,
              };
            } else {
              lens.command = {
                title: l.command.title,
                command: l.command.command,
                arguments: l.command.arguments,
              };
            }
          }
          return lens;
        });
      },
    }),
    vscode.languages.registerDocumentFormattingEditProvider(dewSelector, {
      async provideDocumentFormattingEdits(doc, options) {
        const res = await client.ensureRequest('textDocument/formatting', {
          textDocument: { uri: doc.uri.toString() },
          options: {
            tabSize: options.tabSize || 4,
            insertSpaces: options.insertSpaces !== false,
          },
        });
        if (!Array.isArray(res)) return [];
        return res.map((edit) => vscode.TextEdit.replace(toVscodeRange(edit.range), edit.newText));
      },
    }),
    vscode.languages.registerDocumentSemanticTokensProvider(dewSelector, {
      async provideDocumentSemanticTokens(doc) {
        const res = await client.ensureRequest('textDocument/semanticTokens/full', {
          textDocument: { uri: doc.uri.toString() },
        });
        return new vscode.SemanticTokens(new Uint32Array(res?.data || []));
      },
    }, legend),
    vscode.languages.registerRenameProvider(dewSelector, {
      async prepareRename(doc, pos) {
        const res = await client.ensureRequest('textDocument/prepareRename', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!res) throw new Error('Symbol at cursor cannot be renamed');
        return toVscodeRange(res);
      },
      async provideRenameEdits(doc, pos, newName) {
        const res = await client.ensureRequest('textDocument/rename', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
          newName,
        });
        if (!res?.changes) return undefined;
        const edit = new vscode.WorkspaceEdit();
        for (const [uriStr, edits] of Object.entries(res.changes)) {
          const uri = vscode.Uri.parse(uriStr);
          for (const e of edits) {
            edit.replace(uri, toVscodeRange(e.range), e.newText);
          }
        }
        return edit;
      },
    }),
    vscode.commands.registerCommand('dewdrop.showReferences', async (uriStr, pos) => {
      if (!uriStr || !pos) return;
      const uri = typeof uriStr === 'string' ? vscode.Uri.parse(uriStr) : uriStr;
      const position = new vscode.Position(Number(pos.line) || 0, Number(pos.character) || 0);
      const locations = (await vscode.commands.executeCommand('vscode.executeReferenceProvider', uri, position)) || [];
      await vscode.commands.executeCommand('editor.action.showReferences', uri, position, locations);
    }),
    vscode.commands.registerCommand('dewdrop.restartLanguageService', async () => {
      await client.restart();
    }),
    vscode.commands.registerCommand('dewdrop.compileWasm', async (resourceUri) => {
      const hasExplicitResource = resourceUri !== undefined && resourceUri !== null;
      let uri = null;
      if (hasExplicitResource) {
        if (typeof resourceUri === 'string') {
          try {
            uri = resourceUri.includes('://') ? vscode.Uri.parse(resourceUri) : vscode.Uri.file(resourceUri);
          } catch {
            uri = null;
          }
        } else if (resourceUri.scheme || resourceUri.fsPath) {
          uri = resourceUri;
        }
      }
      const editor = vscode.window.activeTextEditor;
      let activeDewUri = null;
      let workspaceDir = null;
      if (hasExplicitResource) {
        if (uri && uri.scheme === 'file' && uri.fsPath) {
          const fsPath = path.resolve(uri.fsPath);
          const folder = vscode.workspace.getWorkspaceFolder(uri) || undefined;
          let isDir = false;
          try { isDir = fs.existsSync(fsPath) && fs.statSync(fsPath).isDirectory(); } catch { isDir = false; }
          if (isDir) {
            workspaceDir = fsPath;
          } else if (/\.(dew|dw)$/i.test(fsPath)) {
            activeDewUri = uri.toString();
            workspaceDir = folder?.uri.fsPath || path.dirname(fsPath);
          }
        }
      } else if (editor && editor.document) {
        const doc = editor.document;
        if (doc.languageId === 'dew' && doc.uri?.scheme === 'file' && doc.uri.fsPath) {
          activeDewUri = doc.uri.toString();
          const folder = vscode.workspace.getWorkspaceFolder(doc.uri) || undefined;
          workspaceDir = folder?.uri.fsPath || path.dirname(doc.uri.fsPath);
        } else if (doc.languageId !== 'lean4' && doc.languageId !== 'lean' && doc.uri?.scheme === 'file' && doc.uri.fsPath) {
          const folder = vscode.workspace.getWorkspaceFolder(doc.uri) || undefined;
          workspaceDir = folder?.uri.fsPath || null;
        }
      } else if ((vscode.workspace.workspaceFolders || []).length === 1) {
        workspaceDir = vscode.workspace.workspaceFolders[0].uri.fsPath;
      }
      if (!activeDewUri && !workspaceDir) {
        vscode.window.showWarningMessage('Open a Dew project folder or .dew file to compile with dewdrop.wasm.');
        return;
      }
      try {
        const res = await client.ensureRequest('dewdrop/compileCheck', {
          ...(activeDewUri ? { textDocument: { uri: activeDewUri } } : {}),
          ...(workspaceDir ? { workspaceDir } : {}),
          target: 'wasm32-wasi',
        });
        if (!res) {
          vscode.window.showErrorMessage('Dew language service is not running.');
          return;
        }
        const fileCount = Array.isArray(res.files) ? res.files.length : 1;
        const fileLabel = fileCount === 1 ? '1 file' : `${fileCount} project files`;
        if (res.exitCode === 0) {
          vscode.window.showInformationMessage(
            `dewdrop.wasm compiled ${fileLabel} cleanly (${res.bytes} B Wasm in ${res.elapsedMs} ms).`,
          );
        } else {
          output.appendLine(res.stderr || 'dewdrop.wasm project compilation failed.');
          output.show(true);
          const first = res.diagnostics?.[0];
          vscode.window.showErrorMessage(
            first ? `dewdrop.wasm: ${first.message} (${first.file}:${first.line + 1}:${first.col + 1})` : 'dewdrop.wasm project compilation failed. See Dew Language Service output.',
          );
        }
      } catch (err) {
        vscode.window.showErrorMessage(`dewdrop.wasm error: ${err.message}`);
      }
    }),
    { dispose: () => { void client.stop(); } },
  );

  void client.start();
  return client;
}

module.exports = {
  activateLanguageClient,
  DewLspClient,
  DEW_LANGUAGE_SELECTOR,
  DEW_AND_LEAN_SELECTOR,
  isSupportedLanguageDocument,
};
