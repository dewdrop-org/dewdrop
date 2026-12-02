const childProcess = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const vscode = require('vscode');

const SEMANTIC_TOKEN_TYPES = [
  'comment', 'keyword', 'type', 'struct', 'enum', 'enumMember', 'function',
  'parameter', 'variable', 'property', 'number', 'string', 'operator', 'macro', 'typeParameter',
];
const SEMANTIC_TOKEN_MODIFIERS = ['declaration', 'readonly', 'defaultLibrary', 'modification'];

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

function resolveLanguageModule(extension) {
  const cfg = vscode.workspace.getConfiguration('dewdrop');
  const configured = cfg.get('languageServicePath');
  const candidates = [
    configured && path.resolve(configured),
    path.join(extension.extensionPath, 'server', 'dew-language.mjs'),
    path.resolve(extension.extensionPath, '..', '..', 'build', 'language-service', 'dew-language.mjs'),
  ].filter(Boolean);
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) return candidate;
  }
  return null;
}

class DewLspClient {
  constructor(extension, output) {
    this.extension = extension;
    this.output = output;
    this.diagnostics = vscode.languages.createDiagnosticCollection('dewdrop');
    this.child = null;
    this.nextId = 1;
    this.pending = new Map();
    this.buffer = Buffer.alloc(0);
    this.readyPromise = null;
  }

  async start() {
    if (this.readyPromise) return this.readyPromise;
    this.readyPromise = this._spawnAndInit();
    return this.readyPromise;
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
    this.child = childProcess.spawn(process.execPath, [serverScript], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: {
        ...process.env,
        ELECTRON_RUN_AS_NODE: '1',
        DEW_LANGUAGE_SERVICE: modulePath,
      },
      windowsHide: true,
    });
    this.child.stdout.on('data', (chunk) => this._onData(chunk));
    this.child.stderr.setEncoding('utf8').on('data', (text) => this.output.append(text));
    this.child.once('exit', (code, signal) => {
      for (const [, entry] of this.pending) {
        entry.reject(new Error(`Dew language service exited (${code ?? signal})`));
      }
      this.pending.clear();
      this.child = null;
      this.readyPromise = null;
    });

    await this.request('initialize', {
      processId: process.pid,
      rootUri: vscode.workspace.workspaceFolders?.[0]?.uri.toString() ?? null,
      capabilities: {},
    });
    this.notify('initialized', {});

    for (const doc of vscode.workspace.textDocuments) {
      if (doc.languageId === 'dew') this.didOpen(doc);
    }
    return true;
  }

  async restart() {
    await this.stop();
    await this.start();
  }

  async stop() {
    this.diagnostics.clear();
    if (!this.child) {
      this.readyPromise = null;
      return;
    }
    try {
      await this.request('shutdown', null);
      this.notify('exit', null);
    } catch {
      // Ignore shutdown error and terminate child
    }
    if (this.child && this.child.exitCode === null) {
      this.child.kill();
    }
    this.child = null;
    this.readyPromise = null;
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
    this.buffer = Buffer.concat([this.buffer, chunk]);
    for (;;) {
      const headerEnd = this.buffer.indexOf('\r\n\r\n');
      if (headerEnd < 0) break;
      const header = this.buffer.subarray(0, headerEnd).toString('ascii');
      const match = /Content-Length:\s*(\d+)/i.exec(header);
      if (!match) {
        this.buffer = this.buffer.subarray(headerEnd + 4);
        continue;
      }
      const len = Number(match[1]);
      const start = headerEnd + 4;
      if (this.buffer.length < start + len) break;
      const raw = this.buffer.subarray(start, start + len).toString('utf8');
      this.buffer = this.buffer.subarray(start + len);
      let msg;
      try {
        msg = JSON.parse(raw);
      } catch {
        continue;
      }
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
    if (!this.child) return;
    this.notify('textDocument/didOpen', {
      textDocument: {
        uri: doc.uri.toString(),
        languageId: doc.languageId,
        version: doc.version,
        text: doc.getText(),
      },
    });
  }

  didChange(event) {
    if (!this.child) return;
    this.notify('textDocument/didChange', {
      textDocument: { uri: event.document.uri.toString(), version: event.document.version },
      contentChanges: event.contentChanges.map((c) => ({
        range: toLspRange(c.range),
        text: c.text,
      })),
    });
  }

  didClose(doc) {
    if (!this.child) return;
    this.notify('textDocument/didClose', { textDocument: { uri: doc.uri.toString() } });
  }
}

function activateLanguageClient(extension) {
  const output = vscode.window.createOutputChannel('Dewdrop Language Service');
  const client = new DewLspClient(extension, output);
  const selector = { language: 'dew' };
  const legend = new vscode.SemanticTokensLegend(SEMANTIC_TOKEN_TYPES, SEMANTIC_TOKEN_MODIFIERS);

  extension.subscriptions.push(
    output,
    client.diagnostics,
    vscode.workspace.onDidOpenTextDocument((doc) => {
      if (doc.languageId === 'dew') void client.start().then((ok) => { if (ok) client.didOpen(doc); });
    }),
    vscode.workspace.onDidChangeTextDocument((event) => {
      if (event.document.languageId === 'dew') client.didChange(event);
    }),
    vscode.workspace.onDidCloseTextDocument((doc) => {
      if (doc.languageId === 'dew') client.didClose(doc);
    }),
    vscode.languages.registerHoverProvider(selector, {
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
    vscode.languages.registerDefinitionProvider(selector, {
      async provideDefinition(doc, pos) {
        const res = await client.ensureRequest('textDocument/definition', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!res?.uri) return undefined;
        return new vscode.Location(vscode.Uri.parse(res.uri), toVscodeRange(res.range));
      },
    }),
    vscode.languages.registerReferenceProvider(selector, {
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
    vscode.languages.registerCompletionItemProvider(selector, {
      async provideCompletionItems(doc, pos) {
        const res = await client.ensureRequest('textDocument/completion', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!Array.isArray(res)) return [];
        return res.map((entry) => {
          const item = new vscode.CompletionItem(entry.label, Math.max(0, (entry.kind || 6) - 1));
          if (entry.detail) item.detail = entry.detail;
          return item;
        });
      },
    }, '.', ':'),
    vscode.languages.registerDocumentSymbolProvider(selector, {
      async provideDocumentSymbols(doc) {
        const res = await client.ensureRequest('textDocument/documentSymbol', {
          textDocument: { uri: doc.uri.toString() },
        });
        if (!Array.isArray(res)) return [];
        return res.map(toVscodeSymbol);
      },
    }),
    vscode.languages.registerSignatureHelpProvider(selector, {
      async provideSignatureHelp(doc, pos) {
        const res = await client.ensureRequest('textDocument/signatureHelp', {
          textDocument: { uri: doc.uri.toString() },
          position: toLspPosition(pos),
        });
        if (!res?.signatures?.length) return undefined;
        const help = new vscode.SignatureHelp();
        help.signatures = res.signatures.map((s) => {
          const info = new vscode.SignatureInformation(s.label);
          info.parameters = (s.parameters || []).map((p) => new vscode.ParameterInformation(p.label));
          return info;
        });
        help.activeSignature = res.activeSignature || 0;
        help.activeParameter = res.activeParameter || 0;
        return help;
      },
    }, '(', ','),
    vscode.languages.registerDocumentFormattingEditProvider(selector, {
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
    vscode.languages.registerDocumentSemanticTokensProvider(selector, {
      async provideDocumentSemanticTokens(doc) {
        const res = await client.ensureRequest('textDocument/semanticTokens/full', {
          textDocument: { uri: doc.uri.toString() },
        });
        return new vscode.SemanticTokens(new Uint32Array(res?.data || []));
      },
    }, legend),
    vscode.languages.registerRenameProvider(selector, {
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
    vscode.commands.registerCommand('dewdrop.restartLanguageService', async () => {
      await client.restart();
    }),
    { dispose: () => { void client.stop(); } },
  );

  void client.start();
  return client;
}

module.exports = { activateLanguageClient };
