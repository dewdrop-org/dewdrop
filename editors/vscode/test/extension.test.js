#!/usr/bin/env node
// Regression tests for the Dewdrop VS Code extension host (extension.js & language-client.js).
// Runs directly under Node.js with a minimal, realistic in-process `vscode` API mock.
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const Module = require('node:module');
const os = require('node:os');
const path = require('node:path');
const { fileURLToPath, pathToFileURL } = require('node:url');

function createVscodeMock() {
  const registeredCommands = new Map();
  const registeredProviders = [];
  const debugConfigProviders = [];
  const executedTasks = [];
  const debugSessionsStarted = [];
  const warnings = [];
  const errors = [];
  const infos = [];
  const openListeners = [];
  const changeListeners = [];
  const saveListeners = [];
  const closeListeners = [];

  class EventEmitter {
    constructor() {
      this._listeners = [];
      this.event = (listener) => {
        this._listeners.push(listener);
        return {
          dispose: () => {
            const idx = this._listeners.indexOf(listener);
            if (idx >= 0) this._listeners.splice(idx, 1);
          },
        };
      };
    }
    fire(data) {
      for (const listener of [...this._listeners]) listener(data);
    }
    dispose() {
      this._listeners.length = 0;
    }
  }

  class Uri {
    constructor(scheme, fsPath, raw) {
      this.scheme = scheme;
      this.fsPath = fsPath;
      this.path = fsPath;
      this._raw = raw;
    }
    toString() {
      if (this._raw) return this._raw;
      if (this.scheme === 'file') return pathToFileURL(this.fsPath).href;
      return `${this.scheme}:${this.path || ''}`;
    }
    static file(p) {
      const resolved = path.resolve(p);
      return new Uri('file', resolved, pathToFileURL(resolved).href);
    }
    static parse(raw) {
      if (typeof raw !== 'string') throw new Error('Uri.parse expects string');
      if (raw.startsWith('file://')) {
        const fp = fileURLToPath(raw);
        return new Uri('file', fp, raw);
      }
      const colon = raw.indexOf(':');
      if (colon > 0) {
        const scheme = raw.slice(0, colon);
        const rest = raw.slice(colon + 1);
        return new Uri(scheme, rest, raw);
      }
      return Uri.file(raw);
    }
  }

  class Position {
    constructor(line, character) {
      this.line = line;
      this.character = character;
    }
  }

  class Range {
    constructor(start, end, endLine, endChar) {
      if (typeof start === 'number') {
        this.start = new Position(start, end);
        this.end = new Position(endLine, endChar);
      } else {
        this.start = start;
        this.end = end;
      }
    }
  }

  class Location {
    constructor(uri, range) {
      this.uri = uri;
      this.range = range;
    }
  }

  class MarkdownString {
    constructor(value = '') {
      this.value = value;
    }
  }

  class Hover {
    constructor(contents, range) {
      this.contents = contents;
      this.range = range;
    }
  }

  class Diagnostic {
    constructor(range, message, severity) {
      this.range = range;
      this.message = message;
      this.severity = severity;
    }
  }

  class DocumentSymbol {
    constructor(name, detail, kind, range, selectionRange) {
      this.name = name;
      this.detail = detail;
      this.kind = kind;
      this.range = range;
      this.selectionRange = selectionRange;
      this.children = [];
    }
  }

  class CodeLens {
    constructor(range, command) {
      this.range = range;
      this.command = command;
    }
  }

  class CompletionItem {
    constructor(label, kind) {
      this.label = label;
      this.kind = kind;
    }
  }

  class SemanticTokensLegend {
    constructor(tokenTypes, tokenModifiers) {
      this.tokenTypes = tokenTypes;
      this.tokenModifiers = tokenModifiers;
    }
  }

  class SemanticTokens {
    constructor(data) {
      this.data = data;
    }
  }

  class ProcessExecution {
    constructor(processName, args, options) {
      this.process = processName;
      this.args = args;
      this.options = options;
    }
  }

  class CustomExecution {
    constructor(callback) {
      this.callback = callback;
    }
  }

  class Task {
    constructor(definition, scope, name, source, execution, problemMatchers) {
      this.definition = definition;
      this.scope = scope;
      this.name = name;
      this.source = source;
      this.execution = execution;
      this.problemMatchers = problemMatchers;
    }
  }

  class TreeItem {
    constructor(label, collapsibleState) {
      this.label = label;
      this.collapsibleState = collapsibleState;
    }
  }

  class DebugAdapterExecutable {
    constructor(command, args, options) {
      this.command = command;
      this.args = args;
      this.options = options;
    }
  }

  const state = {
    activeTextEditor: undefined,
    workspaceFolders: [],
    textDocuments: [],
    config: {},
  };

  function makeDocument({ fsPath, uri, languageId = 'dew', text = '', isDirty = false, isUntitled = false, onSave }) {
    const docUri = uri || (isUntitled ? Uri.parse(`untitled:${fsPath || 'Untitled-1'}`) : Uri.file(fsPath));
    const doc = {
      uri: docUri,
      languageId,
      version: 1,
      isDirty,
      isUntitled,
      getText: () => text,
      save: async () => {
        if (typeof onSave === 'function') {
          return onSave(doc);
        }
        doc.isDirty = false;
        return true;
      },
    };
    return doc;
  }

  function registerProvider(kind, selector, provider, ...extra) {
    const entry = { kind, selector, provider, extra };
    registeredProviders.push(entry);
    return { dispose() {} };
  }

  const vscodeMock = {
    Uri,
    Position,
    Range,
    Location,
    MarkdownString,
    Hover,
    Diagnostic,
    DiagnosticSeverity: { Error: 0, Warning: 1, Information: 2, Hint: 3 },
    DocumentSymbol,
    CodeLens,
    CompletionItem,
    SemanticTokensLegend,
    SemanticTokens,
    ProcessExecution,
    CustomExecution,
    Task,
    TaskScope: { Global: 1, Workspace: 2 },
    TaskGroup: { Build: 'build', Test: 'test' },
    TaskRevealKind: { Always: 1, Silent: 2, Never: 3 },
    TaskPanelKind: { Shared: 1, Dedicated: 2, New: 3 },
    TreeItem,
    TreeItemCollapsibleState: { None: 0, Collapsed: 1, Expanded: 2 },
    CodeAction: class { constructor(title, kind) { this.title = title; this.kind = kind; } },
    CodeActionKind: { QuickFix: 'quickfix' },
    WorkspaceEdit: class { replace() {} },
    SelectionRange: class { constructor(range, parent) { this.range = range; this.parent = parent; } },
    SignatureHelp: class {},
    SignatureInformation: class { constructor(label) { this.label = label; this.parameters = []; } },
    ParameterInformation: class { constructor(label) { this.label = label; } },
    FoldingRange: class { constructor(start, end, kind) { this.start = start; this.end = end; this.kind = kind; } },
    FoldingRangeKind: { Comment: 1, Imports: 2, Region: 3 },
    InlayHint: class { constructor(pos, label, kind) { this.position = pos; this.label = label; this.kind = kind; } },
    InlayHintKind: { Type: 1, Parameter: 2 },
    DocumentHighlight: class { constructor(range, kind) { this.range = range; this.kind = kind; } },
    DocumentHighlightKind: { Text: 0, Read: 1, Write: 2 },
    SymbolInformation: class { constructor(name, kind, containerName, location) { this.name = name; this.kind = kind; this.containerName = containerName; this.location = location; } },
    CallHierarchyItem: class { constructor(kind, name, detail, uri, range, selectionRange) { this.kind = kind; this.name = name; this.detail = detail; this.uri = uri; this.range = range; this.selectionRange = selectionRange; } },
    CallHierarchyIncomingCall: class { constructor(from, fromRanges) { this.from = from; this.fromRanges = fromRanges; } },
    CallHierarchyOutgoingCall: class { constructor(to, fromRanges) { this.to = to; this.fromRanges = fromRanges; } },
    TextEdit: { replace: (range, newText) => ({ range, newText }) },
    DebugAdapterExecutable,
    EventEmitter,
    window: {
      get activeTextEditor() {
        return state.activeTextEditor;
      },
      createOutputChannel: () => ({
        lines: [],
        append(text) { this.lines.push(text); },
        appendLine(text) { this.lines.push(text); },
        show() {},
        dispose() {},
      }),
      registerTreeDataProvider: () => ({ dispose() {} }),
      showWarningMessage: (msg) => { warnings.push(msg); return Promise.resolve(undefined); },
      showErrorMessage: (msg) => { errors.push(msg); return Promise.resolve(undefined); },
      showInformationMessage: (msg) => { infos.push(msg); return Promise.resolve(undefined); },
      showInputBox: () => Promise.resolve(undefined),
      showTextDocument: () => Promise.resolve(undefined),
    },
    workspace: {
      get workspaceFolders() {
        return state.workspaceFolders;
      },
      get textDocuments() {
        return state.textDocuments;
      },
      getWorkspaceFolder(uri) {
        if (!uri || uri.scheme !== 'file' || !uri.fsPath) return undefined;
        const target = path.resolve(uri.fsPath);
        for (const folder of state.workspaceFolders) {
          const root = path.resolve(folder.uri.fsPath);
          const rel = path.relative(root, target);
          if (rel === '' || (!rel.startsWith('..') && !path.isAbsolute(rel))) {
            return folder;
          }
        }
        return undefined;
      },
      getConfiguration() {
        return {
          get: (key) => state.config[key],
        };
      },
      onDidOpenTextDocument: (fn) => { openListeners.push(fn); return { dispose() {} }; },
      onDidChangeTextDocument: (fn) => { changeListeners.push(fn); return { dispose() {} }; },
      onDidSaveTextDocument: (fn) => { saveListeners.push(fn); return { dispose() {} }; },
      onDidCloseTextDocument: (fn) => { closeListeners.push(fn); return { dispose() {} }; },
    },
    languages: {
      createDiagnosticCollection: () => ({
        entries: new Map(),
        set(uri, diags) { this.entries.set(uri.toString(), diags); },
        clear() { this.entries.clear(); },
        dispose() {},
      }),
      registerHoverProvider: (sel, p) => registerProvider('hover', sel, p),
      registerDefinitionProvider: (sel, p) => registerProvider('definition', sel, p),
      registerTypeDefinitionProvider: (sel, p) => registerProvider('typeDefinition', sel, p),
      registerReferenceProvider: (sel, p) => registerProvider('reference', sel, p),
      registerDocumentHighlightProvider: (sel, p) => registerProvider('documentHighlight', sel, p),
      registerCompletionItemProvider: (sel, p, ...extra) => registerProvider('completion', sel, p, ...extra),
      registerDocumentSymbolProvider: (sel, p) => registerProvider('documentSymbol', sel, p),
      registerWorkspaceSymbolProvider: (p) => registerProvider('workspaceSymbol', null, p),
      registerSignatureHelpProvider: (sel, p, ...extra) => registerProvider('signatureHelp', sel, p, ...extra),
      registerFoldingRangeProvider: (sel, p) => registerProvider('foldingRange', sel, p),
      registerInlayHintsProvider: (sel, p) => registerProvider('inlayHints', sel, p),
      registerCodeActionsProvider: (sel, p, ...extra) => registerProvider('codeActions', sel, p, ...extra),
      registerCallHierarchyProvider: (sel, p) => registerProvider('callHierarchy', sel, p),
      registerSelectionRangeProvider: (sel, p) => registerProvider('selectionRange', sel, p),
      registerCodeLensProvider: (sel, p) => registerProvider('codeLens', sel, p),
      registerDocumentFormattingEditProvider: (sel, p) => registerProvider('formatting', sel, p),
      registerDocumentSemanticTokensProvider: (sel, p, legend) => registerProvider('semanticTokens', sel, p, legend),
      registerRenameProvider: (sel, p) => registerProvider('rename', sel, p),
    },
    commands: {
      registerCommand: (id, handler) => {
        registeredCommands.set(id, handler);
        return { dispose() { registeredCommands.delete(id); } };
      },
      executeCommand: async (id, ...args) => {
        const fn = registeredCommands.get(id);
        if (!fn) throw new Error(`Command not registered: ${id}`);
        return fn(...args);
      },
    },
    tasks: {
      registerTaskProvider: () => ({ dispose() {} }),
      onDidEndTaskProcess: () => ({ dispose() {} }),
      onDidEndTask: () => ({ dispose() {} }),
      executeTask: async (task) => {
        executedTasks.push(task);
        return { task };
      },
    },
    debug: {
      activeDebugSession: undefined,
      registerDebugConfigurationProvider: (type, provider) => {
        debugConfigProviders.push({ type, provider });
        return { dispose() {} };
      },
      registerDebugAdapterDescriptorFactory: () => ({ dispose() {} }),
      registerDebugAdapterTrackerFactory: () => ({ dispose() {} }),
      startDebugging: async (folder, config) => {
        debugSessionsStarted.push({ folder, config });
        return true;
      },
    },
  };

  function reset() {
    state.activeTextEditor = undefined;
    state.workspaceFolders = [];
    state.textDocuments = [];
    state.config = {};
    executedTasks.length = 0;
    debugSessionsStarted.length = 0;
    warnings.length = 0;
    errors.length = 0;
    infos.length = 0;
  }

  return {
    vscodeMock,
    state,
    makeDocument,
    registeredCommands,
    registeredProviders,
    debugConfigProviders,
    executedTasks,
    debugSessionsStarted,
    warnings,
    errors,
    infos,
    openListeners,
    changeListeners,
    saveListeners,
    closeListeners,
    reset,
  };
}

function loadExtensionWithMock(vscodeMock) {
  const originalLoad = Module._load;
  const vscodeDir = path.resolve(__dirname, '..');
  const extPath = path.join(vscodeDir, 'extension.js');
  const lcPath = path.join(vscodeDir, 'language-client.js');

  delete require.cache[extPath];
  delete require.cache[lcPath];

  Module._load = function patchedLoad(request, parent, isMain) {
    if (request === 'vscode') return vscodeMock;
    return originalLoad.call(this, request, parent, isMain);
  };
  try {
    const ext = require(extPath);
    const lc = require(lcPath);
    return { ext, lc };
  } finally {
    Module._load = originalLoad;
  }
}

function writeFile(filePath, content) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, content, 'utf8');
}

async function runH08Tests(harness, tmpRoot, fakeInstallDir) {
  const { vscodeMock, state, makeDocument, executedTasks, debugSessionsStarted, warnings } = harness;
  const { Uri } = vscodeMock;

  const prevInstallDir = process.env.DEW_INSTALL_DIR;
  process.env.DEW_INSTALL_DIR = fakeInstallDir;
  try {
    const { ext } = loadExtensionWithMock(vscodeMock);
    const fakeExtRoot = path.join(tmpRoot, 'fake-ext', 'editors', 'vscode');
    fs.mkdirSync(fakeExtRoot, { recursive: true });
    const subscriptions = [];
    ext.activate({ extensionPath: fakeExtRoot, subscriptions });

    // Fixture 1: Dew workspace with dew.json + src/main.dew + examples/standalone.dew + proofs.lean
    const ws1 = path.join(tmpRoot, 'ws1');
    const ws1DewJson = path.join(ws1, 'dew.json');
    const ws1SrcMain = path.join(ws1, 'src', 'main.dew');
    const ws1SrcMath = path.join(ws1, 'src', 'math.dew');
    const ws1Example = path.join(ws1, 'examples', 'standalone.dew');
    const ws1Lean = path.join(ws1, 'proofs.lean');
    const ws1OtherLean = path.join(ws1, 'other.lean');
    const ws1Readme = path.join(ws1, 'README.md');
    writeFile(ws1DewJson, JSON.stringify({ name: 'demo-app' }));
    writeFile(ws1SrcMain, 'pub fn main() -> U32 { helper() }\n');
    writeFile(ws1SrcMath, 'pub fn helper() -> U32 { 0u32 }\n');
    writeFile(ws1Example, 'pub fn main() -> U32 { 1u32 }\n');
    writeFile(ws1Lean, 'theorem t1 : 1 + 1 = 2 := by rfl\n');
    writeFile(ws1OtherLean, 'theorem t2 : 2 + 2 = 4 := by rfl\n');
    writeFile(ws1Readme, '# Demo\n');

    const folder1 = { name: 'ws1', uri: Uri.file(ws1) };

    // 1. Editor title button / CodeLens URI on proofs.lean while src/main.dew is active
    //    MUST prove proofs.lean ONLY, NOT src/main.dew!
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1SrcMain, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject', Uri.file(ws1Lean));
    assert.equal(executedTasks.length, 1, 'Expected exactly one prove task for Lean URI');
    assert.deepEqual(executedTasks[0].execution.args, ['prove', ws1Lean]);
    assert.equal(executedTasks[0].name, 'Prove proofs');

    // 2. CodeLens passes string file:// URI + symbol name for Lean while Dew file is active
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1SrcMain, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject', pathToFileURL(ws1Lean).href, 't1');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', ws1Lean]);

    // 3. Command palette (no URI) with active Lean 4 editor (languageId: 'lean4') inside Dew workspace
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1Lean, languageId: 'lean4' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProjectStrict');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', '--prove-strict', ws1Lean]);

    // 4. Command palette with active Lean editor (languageId: 'lean') for runProject & buildProject
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1Lean, languageId: 'lean' }) };
    await vscodeMock.commands.executeCommand('dewdrop.runProject');
    await vscodeMock.commands.executeCommand('dewdrop.buildProject');
    assert.equal(executedTasks.length, 2);
    assert.deepEqual(executedTasks[0].execution.args, ['run', ws1Lean]);
    assert.equal(executedTasks[1].execution.args[0], 'build');
    assert.equal(executedTasks[1].execution.args[3], ws1Lean);

    // 5. Standalone .dew file OUTSIDE src/ inside a dew.json workspace MUST NOT pull in src/main.dew
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1Example, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', ws1Example]);

    // 6. Package file INSIDE src/ of a dew.json workspace proves the whole package (src/main.dew + src/math.dew)
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1SrcMath, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', ws1SrcMain, ws1SrcMath]);
    assert.equal(executedTasks[0].execution.options.cwd, ws1);

    // 7. Standalone .dew file OUTSIDE all workspace folders MUST NOT use workspaceFolders[0] as root
    const extDir = path.join(tmpRoot, 'external-solo');
    const extDew = path.join(extDir, 'solo.dew');
    writeFile(extDew, 'pub fn main() -> U32 { 0u32 }\n');
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: extDew, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.buildProjectWithProofs');
    assert.equal(executedTasks.length, 1);
    assert.equal(executedTasks[0].execution.options.cwd, extDir);
    assert.equal(executedTasks[0].execution.args[0], 'build');
    assert.equal(executedTasks[0].execution.args[1], '--prove');
    assert.equal(executedTasks[0].execution.args[2], '--no-optimize');
    assert.ok(executedTasks[0].execution.args[4].startsWith(path.join(extDir, 'build', 'proved')));
    assert.equal(executedTasks[0].execution.args[5], extDew);

    // 8. Standalone .dew file in a directory of multiple independent programs (multiple fn main())
    //    MUST prove only the targeted file, NOT siblings!
    const multiDir = path.join(tmpRoot, 'fixtures-like');
    const progA = path.join(multiDir, 'a.dew');
    const progB = path.join(multiDir, 'b.dew');
    writeFile(progA, 'pub fn main() -> U32 { 0u32 }\n');
    writeFile(progB, 'pub fn main() -> U32 { 1u32 }\n');
    harness.reset();
    state.workspaceFolders = [{ name: 'fixtures-like', uri: Uri.file(multiDir) }];
    state.activeTextEditor = { document: makeDocument({ fsPath: progA, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', progA]);

    // 9. Loose multi-file flat-scope package (main.dew + helper.dew, only one fn main()) keeps both files
    const flatDir = path.join(tmpRoot, 'flat-pkg');
    const flatMain = path.join(flatDir, 'main.dew');
    const flatHelper = path.join(flatDir, 'helper.dew');
    writeFile(flatMain, 'pub fn main() -> U32 { add(1u32, 2u32) }\n');
    writeFile(flatHelper, 'pub fn add(a: U32, b: U32) -> U32 { a + b }\n');
    harness.reset();
    state.workspaceFolders = [{ name: 'flat-pkg', uri: Uri.file(flatDir) }];
    state.activeTextEditor = { document: makeDocument({ fsPath: flatMain, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', flatHelper, flatMain]);

    // 10. Explicit sources.txt interop project listing a .lean file + .dew file honors sources.txt
    const interopDir = path.join(tmpRoot, 'interop');
    const interopDew = path.join(interopDir, 'defs.dew');
    const interopLean = path.join(interopDir, 'proof.lean');
    writeFile(interopDew, 'pub fn double(x: U32) -> U32 { x + x }\n');
    writeFile(interopLean, 'theorem ok : 1 = 1 := by rfl\n');
    writeFile(path.join(interopDir, 'sources.txt'), 'defs.dew\nproof.lean\n');
    harness.reset();
    state.workspaceFolders = [{ name: 'interop', uri: Uri.file(interopDir) }];
    await vscodeMock.commands.executeCommand('dewdrop.proveProject', Uri.file(interopLean));
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', interopDew, interopLean]);

    // 11. Explicit non-source URI (README.md) MUST NOT silently fall back to active .dew editor
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1SrcMain, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject', Uri.file(ws1Readme));
    assert.equal(executedTasks.length, 0, 'Explicit non-source URI must not fall back to proving active editor');
    assert.equal(warnings.length, 1);

    // 12. Explicit folder URI (e.g. from Explorer context menu) targets that folder, NOT active editor's folder
    const ws2 = path.join(tmpRoot, 'ws2');
    const ws2Main = path.join(ws2, 'main.dew');
    writeFile(path.join(ws2, 'dew.json'), JSON.stringify({ name: 'ws2-app' }));
    writeFile(ws2Main, 'pub fn main() -> U32 { 2u32 }\n');
    const folder2 = { name: 'ws2', uri: Uri.file(ws2) };

    harness.reset();
    state.workspaceFolders = [folder1, folder2];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1SrcMain, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject', Uri.file(ws2));
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', ws2Main]);
    assert.equal(executedTasks[0].execution.options.cwd, ws2);

    // 13. Multi-folder workspace with no active editor (panel/webview focus) MUST NOT silently guess folder 0
    harness.reset();
    state.workspaceFolders = [folder1, folder2];
    state.activeTextEditor = undefined;
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 0, 'Ambiguous multi-folder workspace with no active editor must not guess');
    assert.equal(warnings.length, 1);
    assert.match(warnings[0], /Multiple Dew projects/i);

    // 14. Multi-folder workspace where active editor is README.md in folder2 picks folder2 (not folder1)
    const ws2Readme = path.join(ws2, 'README.md');
    writeFile(ws2Readme, '# ws2\n');
    harness.reset();
    state.workspaceFolders = [folder1, folder2];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws2Readme, languageId: 'markdown' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', ws2Main]);

    // 15. External non-Dew file active outside workspace MUST NOT silently prove workspaceFolders[0]
    const externalMd = path.join(tmpRoot, 'notes.md');
    writeFile(externalMd, '# Notes\n');
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: externalMd, languageId: 'markdown' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 0, 'External non-Dew file must not silently prove background workspace');
    assert.equal(warnings.length, 1);

    // 16. Dew-only command (debugProject / runTest) on a .lean file MUST NOT silently debug/test workspace .dew files
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1Lean, languageId: 'lean4' }) };
    await vscodeMock.commands.executeCommand('dewdrop.debugProject');
    await vscodeMock.commands.executeCommand('dewdrop.runTest', Uri.file(ws1Lean));
    assert.equal(debugSessionsStarted.length, 0);
    assert.equal(executedTasks.length, 0);
    assert.equal(warnings.length, 2);

    // 17. Ancestor dew.json above workspace root MUST NOT hijack project discovery inside workspace
    const hijackedParent = path.join(tmpRoot, 'hijack-parent');
    const innerWs = path.join(hijackedParent, 'inner-ws');
    const innerFile = path.join(innerWs, 'app.dew');
    writeFile(path.join(hijackedParent, 'dew.json'), JSON.stringify({ name: 'stray-parent' }));
    writeFile(path.join(hijackedParent, 'stray.dew'), 'pub fn stray() -> U32 { 0u32 }\n');
    writeFile(innerFile, 'pub fn main() -> U32 { 0u32 }\n');
    harness.reset();
    state.workspaceFolders = [{ name: 'inner-ws', uri: Uri.file(innerWs) }];
    state.activeTextEditor = { document: makeDocument({ fsPath: innerFile, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', innerFile]);

    // 18. Non-file URI scheme (e.g. git: diff view) MUST NOT silently prove workspace
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = {
      document: makeDocument({
        uri: Uri.parse(`git:${ws1SrcMain}?ref=HEAD`),
        languageId: 'dew',
      }),
    };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 0);
    assert.equal(warnings.length, 1);

    // 19. buildProjectOptimizeWithProofs honors explicit URI and builds exact target
    harness.reset();
    state.workspaceFolders = [folder1];
    state.activeTextEditor = { document: makeDocument({ fsPath: ws1SrcMain, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.buildProjectOptimizeWithProofs', Uri.file(ws1Lean));
    assert.equal(executedTasks.length, 1);
    assert.equal(executedTasks[0].execution.args[0], 'build');
    assert.equal(executedTasks[0].execution.args[1], '--prove');
    assert.equal(executedTasks[0].execution.args[2], '--opt=release');
    assert.equal(executedTasks[0].execution.args[5], ws1Lean);

    // 20. Multi-root workspace where one folder is ambiguous (multiple fn main()) and another is valid
    //     MUST NOT discard the ambiguous folder and silently run the other folder!
    const ambigFolder = { name: 'fixtures-like', uri: Uri.file(multiDir) };
    const emptyDir = path.join(tmpRoot, 'empty-ws');
    fs.mkdirSync(emptyDir, { recursive: true });
    const emptyFolder = { name: 'empty-ws', uri: Uri.file(emptyDir) };

    harness.reset();
    state.workspaceFolders = [ambigFolder, folder2];
    state.activeTextEditor = undefined;
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 0, 'Multi-root with an ambiguous folder must not silently run another folder');
    assert.equal(warnings.length, 1);
    assert.match(warnings[0], /Multiple Dew projects/i);

    harness.reset();
    state.workspaceFolders = [ambigFolder, emptyFolder];
    state.activeTextEditor = undefined;
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 0);
    assert.equal(warnings.length, 1);
    assert.match(warnings[0], /Multiple Dew projects/i);

    // 21. lsp.mjs discoverProjectUris aligns with extension.js for standalone examples & loose multi-main dirs
    const { createLanguageService } = await import('../server/lsp.mjs');
    const stubDew = {
      file_signature_hash: () => 0,
      metadata_semantic_token_types: () => '',
      metadata_semantic_token_modifiers: () => '',
      analyze_diagnostics_file: () => [],
    };
    const lspSvc = createLanguageService(stubDew, () => {});
    lspSvc.handleMessage({
      method: 'initialize',
      params: { rootUri: pathToFileURL(ws1).href },
    });
    const exampleUris = lspSvc.discoverProjectUris(pathToFileURL(ws1Example).href);
    assert.deepEqual(
      exampleUris,
      [pathToFileURL(ws1Example).href],
      'lsp.mjs must not pull src/main.dew into examples/standalone.dew',
    );
    const srcUris = lspSvc.discoverProjectUris(pathToFileURL(ws1SrcMain).href);
    assert.deepEqual(
      srcUris,
      [pathToFileURL(ws1SrcMain).href, pathToFileURL(ws1SrcMath).href],
      'lsp.mjs must still assemble dew.json src/ package files together',
    );
    const lspMultiSvc = createLanguageService(stubDew, () => {});
    assert.deepEqual(
      lspMultiSvc.discoverProjectUris(pathToFileURL(progA).href),
      [pathToFileURL(progA).href],
      'lsp.mjs must not pull sibling fn main() file progB into progA',
    );
    assert.deepEqual(
      lspMultiSvc.discoverProjectUris(pathToFileURL(progB).href),
      [pathToFileURL(progB).href],
      'lsp.mjs must not pull sibling fn main() file progA into progB',
    );
    assert.deepEqual(
      lspMultiSvc.discoverProjectUris(pathToFileURL(flatMain).href),
      [pathToFileURL(flatHelper).href, pathToFileURL(flatMain).href],
      'lsp.mjs must still combine flat-scope main.dew + helper.dew when only one fn main() exists',
    );

    // 22. Same-line `fn main` after another declaration is detected (and comments/strings/nested braces ignored)
    const sameLineDir = path.join(tmpRoot, 'same-line-mains');
    const sameLineA = path.join(sameLineDir, 'a.dew');
    const sameLineB = path.join(sameLineDir, 'b.dew');
    writeFile(sameLineA, 'const X: U32 = 1u32; pub fn main() -> U32 { X }\n');
    writeFile(sameLineB, 'const Y: U32 = 2u32; fn main() -> U32 { Y }\n');
    harness.reset();
    state.workspaceFolders = [{ name: 'same-line-mains', uri: Uri.file(sameLineDir) }];
    state.activeTextEditor = { document: makeDocument({ fsPath: sameLineA, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(
      executedTasks[0].execution.args,
      ['prove', sameLineA],
      'Same-line `fn main` declarations must split independent entrypoints in extension.js',
    );
    assert.deepEqual(
      lspMultiSvc.discoverProjectUris(pathToFileURL(sameLineA).href),
      [pathToFileURL(sameLineA).href],
      'Same-line `fn main` declarations must split independent entrypoints in lsp.mjs',
    );

    // String/comment mentions of `fn main()` must NOT falsely split a valid flat-scope package
    const fakeMainDir = path.join(tmpRoot, 'string-comment-main');
    const realMainFile = path.join(fakeMainDir, 'main.dew');
    const helperWithStrMain = path.join(fakeMainDir, 'helper.dew');
    writeFile(realMainFile, 'pub fn main() -> U32 { msg_len() }\n');
    writeFile(helperWithStrMain, '// pub fn main() -> U32 { 0u32 }\npub fn msg_len() -> U32 { let s = "fn main()"; 1u32 }\n');
    assert.deepEqual(
      lspMultiSvc.discoverProjectUris(pathToFileURL(realMainFile).href),
      [pathToFileURL(helperWithStrMain).href, pathToFileURL(realMainFile).href],
      'Comments/strings mentioning fn main() must not falsely split flat-scope package',
    );

    // Non-nested Dew block comments (`/* the opener is /* */`) must end at first `*/` so `fn main` is detected,
    // and multiline `extern\nfn main()` / `extern "C"\nfn main()` must NOT count as a local `fn main` definition.
    const nonNestedDir = path.join(tmpRoot, 'non-nested-comment-mains');
    const nnA = path.join(nonNestedDir, 'a.dew');
    const nnB = path.join(nonNestedDir, 'b.dew');
    writeFile(nnA, '/* the opener is /* */ pub fn main() -> U32 { 0u32 }\n');
    writeFile(nnB, 'pub fn main() -> U32 { 1u32 }\n');
    harness.reset();
    state.workspaceFolders = [{ name: 'non-nested-comment-mains', uri: Uri.file(nonNestedDir) }];
    state.activeTextEditor = { document: makeDocument({ fsPath: nnA, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(
      executedTasks[0].execution.args,
      ['prove', nnA],
      'Non-nested block comment containing `/*` must still detect following `pub fn main()` in extension.js',
    );
    assert.deepEqual(
      lspMultiSvc.discoverProjectUris(pathToFileURL(nnA).href),
      [pathToFileURL(nnA).href],
      'Non-nested block comment containing `/*` must still detect following `pub fn main()` in lsp.mjs',
    );

    const externMainDir = path.join(tmpRoot, 'extern-multiline-main');
    const extMainFile = path.join(externMainDir, 'main.dew');
    const extDeclFile = path.join(externMainDir, 'decls.dew');
    writeFile(extMainFile, 'pub fn main() -> U32 { 0u32 }\n');
    writeFile(extDeclFile, 'extern\nfn main() -> U32;\nextern "C"\nfn main() -> U32;\n');
    harness.reset();
    state.workspaceFolders = [{ name: 'extern-multiline-main', uri: Uri.file(externMainDir) }];
    state.activeTextEditor = { document: makeDocument({ fsPath: extMainFile, languageId: 'dew' }) };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(
      executedTasks[0].execution.args,
      ['prove', extDeclFile, extMainFile],
      'Multiline extern fn main() declarations must not falsely split flat-scope package in extension.js',
    );
    assert.deepEqual(
      lspMultiSvc.discoverProjectUris(pathToFileURL(extMainFile).href),
      [pathToFileURL(extDeclFile).href, pathToFileURL(extMainFile).href],
      'Multiline extern fn main() declarations must not falsely split flat-scope package in lsp.mjs',
    );

    // 23. lsp.mjs didChange immediately invalidates dirCache when `fn main()` is added or removed (0 ms wait)
    const liveDir = path.join(tmpRoot, 'live-didchange-main');
    const liveA = path.join(liveDir, 'a.dew');
    const liveB = path.join(liveDir, 'b.dew');
    const liveAUri = pathToFileURL(liveA).href;
    const liveBUri = pathToFileURL(liveB).href;
    writeFile(liveA, 'pub fn main() -> U32 { helper() }\n');
    writeFile(liveB, 'pub fn helper() -> U32 { 1u32 }\n');
    const liveSvc = createLanguageService(stubDew, () => {});
    liveSvc.handleMessage({
      method: 'textDocument/didOpen',
      params: { textDocument: { uri: liveAUri, languageId: 'dew', version: 1, text: 'pub fn main() -> U32 { helper() }\n' } },
    });
    liveSvc.handleMessage({
      method: 'textDocument/didOpen',
      params: { textDocument: { uri: liveBUri, languageId: 'dew', version: 1, text: 'pub fn helper() -> U32 { 1u32 }\n' } },
    });
    // Populate dirCache with [liveA, liveB]
    assert.deepEqual(liveSvc.discoverProjectUris(liveAUri), [liveAUri, liveBUri]);
    // Immediately edit liveB to introduce a second `fn main()` (without waiting for TTL!)
    liveSvc.handleMessage({
      method: 'textDocument/didChange',
      params: {
        textDocument: { uri: liveBUri, version: 2 },
        contentChanges: [{ text: 'pub fn main() -> U32 { 2u32 }\n' }],
      },
    });
    assert.deepEqual(
      liveSvc.discoverProjectUris(liveAUri),
      [liveAUri],
      'Adding a second fn main() via didChange must immediately invalidate dirCache',
    );
    // Immediately edit liveB back to remove `fn main()`
    liveSvc.handleMessage({
      method: 'textDocument/didChange',
      params: {
        textDocument: { uri: liveBUri, version: 3 },
        contentChanges: [{ text: 'pub fn helper() -> U32 { 1u32 }\n' }],
      },
    });
    assert.deepEqual(
      liveSvc.discoverProjectUris(liveAUri),
      [liveAUri, liveBUri],
      'Removing a second fn main() via didChange must immediately re-combine flat-scope package',
    );

    // 24. Explicit folder targeting in collectWorkspaceProjectUris (e.g. examples/) must NOT walk up to ../dew.json
    const examplesDir = path.join(ws1, 'examples');
    const explicitFolderRes = lspSvc.collectWorkspaceProjectUris(examplesDir);
    assert.equal(explicitFolderRes.root, path.resolve(examplesDir));
    assert.deepEqual(
      explicitFolderRes.uris,
      [pathToFileURL(ws1Example).href],
      'Explicitly targeting examples/ must not walk up to ../dew.json or pull in ../src/main.dew',
    );

    for (const s of subscriptions) {
      if (s && typeof s.dispose === 'function') s.dispose();
    }
  } finally {
    if (prevInstallDir === undefined) delete process.env.DEW_INSTALL_DIR;
    else process.env.DEW_INSTALL_DIR = prevInstallDir;
  }
}

async function runH10Tests(harness, tmpRoot, fakeInstallDir) {
  const { vscodeMock, state, makeDocument, executedTasks, debugSessionsStarted, warnings } = harness;
  const { Uri } = vscodeMock;

  const prevInstallDir = process.env.DEW_INSTALL_DIR;
  process.env.DEW_INSTALL_DIR = fakeInstallDir;
  try {
    const { ext } = loadExtensionWithMock(vscodeMock);
    const fakeExtRoot = path.join(tmpRoot, 'fake-ext-h10', 'editors', 'vscode');
    fs.mkdirSync(fakeExtRoot, { recursive: true });
    const subscriptions = [];
    ext.activate({ extensionPath: fakeExtRoot, subscriptions });

    const ws = path.join(tmpRoot, 'ws-h10');
    const mainDew = path.join(ws, 'src', 'main.dew');
    const mathDew = path.join(ws, 'src', 'math.dew');
    const proofLean = path.join(ws, 'proofs.lean');
    const unrelatedDew = path.join(tmpRoot, 'unrelated.dew');
    writeFile(path.join(ws, 'dew.json'), JSON.stringify({ name: 'save-test' }));
    writeFile(mainDew, 'pub fn main() -> U32 { helper() }\n');
    writeFile(mathDew, 'pub fn helper() -> U32 { 0u32 }\n');
    writeFile(proofLean, 'theorem ok : 1 = 1 := by rfl\n');
    writeFile(unrelatedDew, 'pub fn main() -> U32 { 9u32 }\n');
    const folder = { name: 'ws-h10', uri: Uri.file(ws) };

    // 1. Cancelled save (doc.save() => false) aborts every proof/build/run/debug/test/bench command
    for (const cmd of [
      'dewdrop.proveProject',
      'dewdrop.proveProjectStrict',
      'dewdrop.buildProject',
      'dewdrop.buildProjectWithProofs',
      'dewdrop.buildProjectOptimizeWithProofs',
      'dewdrop.buildProjectRelease',
      'dewdrop.runProject',
      'dewdrop.runProjectRelease',
      'dewdrop.debugProject',
      'dewdrop.runTest',
      'dewdrop.runBench',
    ]) {
      harness.reset();
      let saveCalls = 0;
      const dirtyDoc = makeDocument({
        fsPath: mainDew,
        languageId: 'dew',
        isDirty: true,
        onSave: async () => {
          saveCalls += 1;
          return false;
        },
      });
      state.workspaceFolders = [folder];
      state.textDocuments = [dirtyDoc];
      state.activeTextEditor = { document: dirtyDoc };
      await vscodeMock.commands.executeCommand(cmd);
      assert.equal(saveCalls, 1, `${cmd} must attempt to save dirty project file`);
      assert.equal(executedTasks.length, 0, `${cmd} must NOT launch a task when save is cancelled`);
      assert.equal(debugSessionsStarted.length, 0, `${cmd} must NOT start debugging when save is cancelled`);
      assert.equal(warnings.length, 0, `${cmd} must abort silently without a missing-target warning`);
    }
    assert.equal(
      fs.existsSync(path.join(ws, 'build')),
      false,
      'Cancelled save must abort before creating build/ output directories',
    );

    // 2. Cancelled save on a dirty .lean file aborts proveProject and proveProjectStrict
    for (const cmd of ['dewdrop.proveProject', 'dewdrop.proveProjectStrict']) {
      harness.reset();
      let saveCalls = 0;
      const dirtyLean = makeDocument({
        fsPath: proofLean,
        languageId: 'lean4',
        isDirty: true,
        onSave: async () => {
          saveCalls += 1;
          return false;
        },
      });
      state.workspaceFolders = [folder];
      state.textDocuments = [dirtyLean];
      state.activeTextEditor = { document: dirtyLean };
      await vscodeMock.commands.executeCommand(cmd, Uri.file(proofLean));
      assert.equal(saveCalls, 1);
      assert.equal(executedTasks.length, 0, `${cmd} must NOT run on cancelled Lean save`);
    }

    // 3. doc.save() resolves true, but document remains dirty => MUST abort
    harness.reset();
    const stubbornDoc = makeDocument({
      fsPath: mainDew,
      languageId: 'dew',
      isDirty: true,
      onSave: async () => true, // does not clear isDirty
    });
    state.workspaceFolders = [folder];
    state.textDocuments = [stubbornDoc];
    state.activeTextEditor = { document: stubbornDoc };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 0, 'Task must not start if document remains dirty after save()');

    // 4. doc.save() throws/rejects => MUST abort cleanly without starting a task
    harness.reset();
    const failingDoc = makeDocument({
      fsPath: mainDew,
      languageId: 'dew',
      isDirty: true,
      onSave: async () => { throw new Error('EACCES'); },
    });
    state.workspaceFolders = [folder];
    state.textDocuments = [failingDoc];
    state.activeTextEditor = { document: failingDoc };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 0, 'Task must not start when save() rejects');

    // 5. Multi-file project: 1st dirty file saves, 2nd dirty file cancels => MUST abort
    harness.reset();
    const doc1 = makeDocument({ fsPath: mainDew, languageId: 'dew', isDirty: true });
    const doc2 = makeDocument({
      fsPath: mathDew,
      languageId: 'dew',
      isDirty: true,
      onSave: async () => false,
    });
    state.workspaceFolders = [folder];
    state.textDocuments = [doc1, doc2];
    state.activeTextEditor = { document: doc1 };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(doc1.isDirty, false);
    assert.equal(doc2.isDirty, true);
    assert.equal(executedTasks.length, 0, 'Partial save cancellation must abort task');

    // 6. Untitled Dew document where Save As is cancelled => MUST abort with zero tasks
    harness.reset();
    let untitledSaveCalls = 0;
    const untitledDew = makeDocument({
      fsPath: 'Untitled-1',
      languageId: 'dew',
      isDirty: true,
      isUntitled: true,
      onSave: async () => {
        untitledSaveCalls += 1;
        return false;
      },
    });
    state.workspaceFolders = [folder];
    state.textDocuments = [untitledDew];
    state.activeTextEditor = { document: untitledDew };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(untitledSaveCalls, 1);
    assert.equal(executedTasks.length, 0, 'Cancelled untitled Dew Save As must NOT prove workspace files');
    assert.equal(warnings.length, 0);

    // 7. Untitled Lean document where Save As is cancelled (even when invoked with untitled: URI) => MUST abort
    harness.reset();
    let untitledLeanCalls = 0;
    const untitledLean = makeDocument({
      fsPath: 'Untitled-2',
      languageId: 'lean4',
      isDirty: true,
      isUntitled: true,
      onSave: async () => {
        untitledLeanCalls += 1;
        return false;
      },
    });
    state.workspaceFolders = [folder];
    state.textDocuments = [untitledLean];
    state.activeTextEditor = { document: untitledLean };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject', untitledLean.uri);
    assert.equal(untitledLeanCalls, 1);
    assert.equal(executedTasks.length, 0, 'Cancelled untitled Lean Save As must NOT start a task');

    // 8. Untitled Dew document where Save As SUCCEEDS (VS Code switches activeTextEditor to saved file:)
    const savedNewDew = path.join(tmpRoot, 'newly-saved', 'fresh.dew');
    writeFile(savedNewDew, 'pub fn main() -> U32 { 0u32 }\n');
    harness.reset();
    const untitledDewOk = makeDocument({
      fsPath: 'Untitled-3',
      languageId: 'dew',
      isDirty: true,
      isUntitled: true,
      onSave: async () => {
        const savedDoc = makeDocument({ fsPath: savedNewDew, languageId: 'dew', isDirty: false });
        state.textDocuments = [savedDoc];
        state.activeTextEditor = { document: savedDoc };
        return true;
      },
    });
    state.workspaceFolders = [folder];
    state.textDocuments = [untitledDewOk];
    state.activeTextEditor = { document: untitledDewOk };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', savedNewDew]);

    // 9. Untitled Lean document where Save As SUCCEEDS (updates doc URI in place)
    const savedNewLean = path.join(tmpRoot, 'newly-saved', 'fresh.lean');
    writeFile(savedNewLean, 'theorem fresh : 1 = 1 := by rfl\n');
    harness.reset();
    const untitledLeanOk = makeDocument({
      fsPath: 'Untitled-4',
      languageId: 'lean4',
      isDirty: true,
      isUntitled: true,
      onSave: async (d) => {
        d.uri = Uri.file(savedNewLean);
        d.isUntitled = false;
        d.isDirty = false;
        return true;
      },
    });
    state.workspaceFolders = [folder];
    state.textDocuments = [untitledLeanOk];
    state.activeTextEditor = { document: untitledLeanOk };
    await vscodeMock.commands.executeCommand('dewdrop.proveProjectStrict');
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', '--prove-strict', savedNewLean]);

    // 10. Dirty .dew file where save succeeds => task runs cleanly
    harness.reset();
    const cleanableDoc = makeDocument({ fsPath: mainDew, languageId: 'dew', isDirty: true });
    state.workspaceFolders = [folder];
    state.textDocuments = [cleanableDoc];
    state.activeTextEditor = { document: cleanableDoc };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(cleanableDoc.isDirty, false);
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', mainDew, mathDew]);

    // 11. Unrelated dirty file NOT in proj.sources does NOT block proving the target project
    harness.reset();
    let unrelatedSaveCalls = 0;
    const unrelatedDirty = makeDocument({
      fsPath: unrelatedDew,
      languageId: 'dew',
      isDirty: true,
      onSave: async () => {
        unrelatedSaveCalls += 1;
        return false;
      },
    });
    const cleanLean = makeDocument({ fsPath: proofLean, languageId: 'lean4', isDirty: false });
    state.workspaceFolders = [folder];
    state.textDocuments = [unrelatedDirty, cleanLean];
    state.activeTextEditor = { document: cleanLean };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject');
    assert.equal(unrelatedSaveCalls, 0);
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', proofLean]);

    // 12. P1 #1: Explicit untitled Lean URI while a Dew editor is active uses workspace.save(uri)
    //     and proves the EXACT saved Lean URI (never the unrelated active Dew project!)
    const activeMainDoc = makeDocument({ fsPath: mainDew, languageId: 'dew', isDirty: false });
    const bgUntitledLean = makeDocument({
      fsPath: 'Untitled-bg-lean',
      languageId: 'lean4',
      isDirty: true,
      isUntitled: true,
    });
    const savedBgLean = path.join(tmpRoot, 'newly-saved', 'bg_saved.lean');
    writeFile(savedBgLean, 'theorem bg_ok : 1 = 1 := by rfl\n');
    try {
      harness.reset();
      const workspaceSaveUris = [];
      vscodeMock.workspace.save = async (uri) => {
        workspaceSaveUris.push(uri.toString());
        return Uri.file(savedBgLean);
      };
      state.workspaceFolders = [folder];
      state.textDocuments = [activeMainDoc, bgUntitledLean];
      state.activeTextEditor = { document: activeMainDoc };
      await vscodeMock.commands.executeCommand('dewdrop.proveProject', bgUntitledLean.uri);
      assert.deepEqual(workspaceSaveUris, [bgUntitledLean.uri.toString()]);
      assert.equal(executedTasks.length, 1);
      assert.deepEqual(
        executedTasks[0].execution.args,
        ['prove', savedBgLean],
        'Successful Save As via workspace.save must prove the saved Lean file, NOT active src/main.dew',
      );

      // And when workspace.save returns undefined (cancelled), abort cleanly with zero tasks
      harness.reset();
      vscodeMock.workspace.save = async () => undefined;
      state.workspaceFolders = [folder];
      state.textDocuments = [activeMainDoc, bgUntitledLean];
      state.activeTextEditor = { document: activeMainDoc };
      await vscodeMock.commands.executeCommand('dewdrop.proveProject', bgUntitledLean.uri);
      assert.equal(executedTasks.length, 0, 'Cancelled workspace.save must abort cleanly');
    } finally {
      delete vscodeMock.workspace.save;
    }

    // 13. P1 #1 fallback (no workspace.save): explicit untitled Lean URI while Dew editor is active
    //     MUST NOT fall back to active src/main.dew if untitledDoc.save() returns true without revealing saved URI
    harness.reset();
    const bgUntitledFallback = makeDocument({
      fsPath: 'Untitled-bg-fallback',
      languageId: 'lean4',
      isDirty: true,
      isUntitled: true,
      onSave: async () => true, // does not mutate URI and activeTextEditor remains activeMainDoc
    });
    state.workspaceFolders = [folder];
    state.textDocuments = [activeMainDoc, bgUntitledFallback];
    state.activeTextEditor = { document: activeMainDoc };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject', bgUntitledFallback.uri);
    assert.equal(
      executedTasks.length,
      0,
      'Fallback doc.save() on non-active untitled doc must never prove unrelated activeTextEditor',
    );

    // 14. P1 #3: Symlinked dirty file still triggers save & aborts when cancelled
    const realDir = path.join(tmpRoot, 'symlink-real');
    const linkDir = path.join(tmpRoot, 'symlink-alias');
    const realFile = path.join(realDir, 'target.dew');
    const linkFile = path.join(linkDir, 'target.dew');
    writeFile(realFile, 'pub fn main() -> U32 { 0u32 }\n');
    fs.symlinkSync(realDir, linkDir, 'dir');
    harness.reset();
    let symSaveCalls = 0;
    const symDirtyDoc = makeDocument({
      fsPath: linkFile,
      languageId: 'dew',
      isDirty: true,
      onSave: async () => {
        symSaveCalls += 1;
        return false;
      },
    });
    state.workspaceFolders = [{ name: 'real', uri: Uri.file(realDir) }];
    state.textDocuments = [symDirtyDoc];
    state.activeTextEditor = { document: symDirtyDoc };
    await vscodeMock.commands.executeCommand('dewdrop.proveProject', Uri.file(realFile));
    assert.equal(symSaveCalls, 1, 'Dirty doc opened via symlink must be matched against real target path');
    assert.equal(executedTasks.length, 0, 'Cancelled save on symlinked dirty doc must abort task');

    // 15. P1 #3: Windows drive-letter & path casing mismatch still matches dirty documents
    assert.equal(
      ext.canonicalFileKey('C:\\Proj\\Src\\Main.dew', 'win32'),
      ext.canonicalFileKey('c:\\proj\\src\\main.dew', 'win32'),
    );
    harness.reset();
    let winSaveCalls = 0;
    const winDirtyDoc = {
      uri: { scheme: 'file', fsPath: 'c:\\proj\\src\\main.dew', toString: () => 'file:///c:/proj/src/main.dew' },
      languageId: 'dew',
      isDirty: true,
      isUntitled: false,
      save: async () => {
        winSaveCalls += 1;
        return false;
      },
    };
    state.textDocuments = [winDirtyDoc];
    const winSaved = await ext.saveProjectFiles(['C:\\Proj\\Src\\Main.dew']);
    assert.equal(winSaveCalls, 1, 'saveProjectFiles must match Windows drive-letter casing');
    assert.equal(winSaved, false, 'Cancelled save on Windows casing-mismatched dirty doc must return false');

    // 16. P2 #5: F5 debug (resolveDebugConfiguration) on untitled dirty Dew editor
    //     MUST NOT fall back to workspace src/main.dew; aborts on cancel and uses saved file on Save As
    const dbgProvider = harness.debugConfigProviders.find((d) => d.type === 'dewdrop')?.provider;
    assert.ok(dbgProvider, 'dewdrop DebugConfigurationProvider must be registered');
    try {
      harness.reset();
      vscodeMock.workspace.save = async () => undefined;
      const f5Untitled = makeDocument({
        fsPath: 'Untitled-f5',
        languageId: 'dew',
        isDirty: true,
        isUntitled: true,
      });
      state.workspaceFolders = [folder];
      state.textDocuments = [f5Untitled];
      state.activeTextEditor = { document: f5Untitled };
      const cancelledCfg = await dbgProvider.resolveDebugConfiguration(folder, {});
      assert.equal(cancelledCfg, undefined, 'F5 on untitled dirty Dew with cancelled Save As must abort');

      harness.reset();
      vscodeMock.workspace.save = async () => Uri.file(savedNewDew);
      state.workspaceFolders = [folder];
      state.textDocuments = [f5Untitled];
      state.activeTextEditor = { document: f5Untitled };
      const savedCfg = await dbgProvider.resolveDebugConfiguration(folder, {});
      assert.ok(savedCfg && savedCfg.type === 'dewdrop');
      assert.deepEqual(savedCfg.sources, [savedNewDew]);
    } finally {
      delete vscodeMock.workspace.save;
    }

    for (const s of subscriptions) {
      if (s && typeof s.dispose === 'function') s.dispose();
    }
  } finally {
    if (prevInstallDir === undefined) delete process.env.DEW_INSTALL_DIR;
    else process.env.DEW_INSTALL_DIR = prevInstallDir;
  }
}

function selectorMatchesLanguage(selector, languageId) {
  if (!selector) return false;
  if (typeof selector === 'string') return selector === languageId;
  if (Array.isArray(selector)) return selector.some((s) => selectorMatchesLanguage(s, languageId));
  return selector.language === languageId;
}

async function runH09Tests(harness, tmpRoot, fakeInstallDir) {
  const {
    vscodeMock,
    state,
    makeDocument,
    registeredProviders,
    executedTasks,
    openListeners,
    changeListeners,
    saveListeners,
    closeListeners,
  } = harness;
  const { Uri, Position, Range } = vscodeMock;

  const prevInstallDir = process.env.DEW_INSTALL_DIR;
  process.env.DEW_INSTALL_DIR = fakeInstallDir;
  try {
    harness.reset();
    registeredProviders.length = 0;
    openListeners.length = 0;
    changeListeners.length = 0;
    saveListeners.length = 0;
    closeListeners.length = 0;

    const { ext, lc } = loadExtensionWithMock(vscodeMock);
    const fakeExtRoot = path.join(tmpRoot, 'fake-ext-h09', 'editors', 'vscode');
    fs.mkdirSync(fakeExtRoot, { recursive: true });
    const subscriptions = [];

    // Activate language client directly so we have the live client instance for dispatch assertions.
    const client = lc.activateLanguageClient({ extensionPath: fakeExtRoot, subscriptions });

    // 1. Verify Lean-capable providers register for dew, lean4, AND lean (and NOT unrelated languages)
    const leanEnabledKinds = ['hover', 'definition', 'documentSymbol', 'codeLens'];
    for (const kind of leanEnabledKinds) {
      const entry = registeredProviders.find((p) => p.kind === kind);
      assert.ok(entry, `Provider "${kind}" must be registered`);
      assert.equal(selectorMatchesLanguage(entry.selector, 'dew'), true, `${kind} must match dew`);
      assert.equal(selectorMatchesLanguage(entry.selector, 'lean4'), true, `${kind} must match lean4`);
      assert.equal(selectorMatchesLanguage(entry.selector, 'lean'), true, `${kind} must match lean`);
      assert.equal(selectorMatchesLanguage(entry.selector, 'javascript'), false, `${kind} must not match javascript`);
    }

    // 2. Verify Dew-only providers stay scoped to dew and do NOT hijack Lean formatting/rename/semanticTokens
    const dewOnlyKinds = [
      'typeDefinition',
      'reference',
      'documentHighlight',
      'completion',
      'signatureHelp',
      'foldingRange',
      'inlayHints',
      'codeActions',
      'callHierarchy',
      'selectionRange',
      'formatting',
      'semanticTokens',
      'rename',
    ];
    for (const kind of dewOnlyKinds) {
      const entry = registeredProviders.find((p) => p.kind === kind);
      assert.ok(entry, `Dew-only provider "${kind}" must be registered`);
      assert.equal(selectorMatchesLanguage(entry.selector, 'dew'), true, `${kind} must match dew`);
      assert.equal(selectorMatchesLanguage(entry.selector, 'lean4'), false, `${kind} must NOT register for lean4`);
      assert.equal(selectorMatchesLanguage(entry.selector, 'lean'), false, `${kind} must NOT register for lean`);
    }

    // 3. Verify document lifecycle listeners forward dew, lean4, and lean (and ignore unrelated docs)
    const notifications = [];
    client.child = { stdin: { writable: true }, exitCode: null, kill() {} };
    client.ready = true;
    client.start = async () => true;
    client.notify = (method, params) => {
      notifications.push({ method, params });
    };

    const ws = path.join(tmpRoot, 'ws-h09');
    const dewPath = path.join(ws, 'main.dew');
    const lean4Path = path.join(ws, 'proofs.lean');
    const leanLegacyPath = path.join(ws, 'legacy.lean');
    const mdPath = path.join(ws, 'README.md');
    writeFile(dewPath, 'pub fn main() -> U32 { 0u32 }\n');
    writeFile(lean4Path, 'def addOne (n : Nat) : Nat := n + 1\ntheorem add_ok : addOne 1 = 2 := by rfl\n');
    writeFile(leanLegacyPath, 'theorem legacy_ok : 1 = 1 := by rfl\n');
    writeFile(mdPath, '# readme\n');

    const dewDoc = makeDocument({ fsPath: dewPath, languageId: 'dew', text: 'pub fn main() -> U32 { 0u32 }\n' });
    const lean4Doc = makeDocument({ fsPath: lean4Path, languageId: 'lean4', text: 'theorem add_ok : 1 = 1 := by rfl\n' });
    const leanLegacyDoc = makeDocument({ fsPath: leanLegacyPath, languageId: 'lean', text: 'theorem legacy_ok : 1 = 1 := by rfl\n' });
    const mdDoc = makeDocument({ fsPath: mdPath, languageId: 'markdown', text: '# readme\n' });

    for (const doc of [dewDoc, lean4Doc, leanLegacyDoc, mdDoc]) {
      for (const fn of openListeners) fn(doc);
    }
    await new Promise((r) => setImmediate(r));
    const openedUris = notifications.filter((n) => n.method === 'textDocument/didOpen').map((n) => n.params.textDocument.uri);
    assert.deepEqual(openedUris, [dewDoc.uri.toString(), lean4Doc.uri.toString(), leanLegacyDoc.uri.toString()]);

    notifications.length = 0;
    const changeRange = new Range(new Position(0, 0), new Position(0, 0));
    for (const doc of [dewDoc, lean4Doc, leanLegacyDoc, mdDoc]) {
      for (const fn of changeListeners) fn({ document: doc, contentChanges: [{ range: changeRange, text: ' ' }] });
      for (const fn of saveListeners) fn(doc);
      for (const fn of closeListeners) fn(doc);
    }
    assert.deepEqual(
      notifications.filter((n) => n.method === 'textDocument/didChange').map((n) => n.params.textDocument.uri),
      [dewDoc.uri.toString(), lean4Doc.uri.toString(), leanLegacyDoc.uri.toString()],
    );
    assert.deepEqual(
      notifications.filter((n) => n.method === 'textDocument/didSave').map((n) => n.params.textDocument.uri),
      [dewDoc.uri.toString(), lean4Doc.uri.toString(), leanLegacyDoc.uri.toString()],
    );
    assert.deepEqual(
      notifications.filter((n) => n.method === 'textDocument/didClose').map((n) => n.params.textDocument.uri),
      [dewDoc.uri.toString(), lean4Doc.uri.toString(), leanLegacyDoc.uri.toString()],
    );

    // 4. Verify Lean provider dispatch (both populated LSP responses and empty/null responses without crashing)
    const leanUriStr = lean4Doc.uri.toString();
    const lspCalls = [];
    const mockResponses = new Map([
      ['textDocument/hover', {
        contents: { kind: 'markdown', value: '```lean\ndef addOne (n : Nat) : Nat\n```' },
        range: { start: { line: 1, character: 17 }, end: { line: 1, character: 23 } },
      }],
      ['textDocument/definition', {
        uri: leanUriStr,
        range: { start: { line: 0, character: 4 }, end: { line: 0, character: 10 } },
      }],
      ['textDocument/documentSymbol', [{
        name: 'Demo',
        detail: 'namespace',
        kind: 3,
        range: { start: { line: 0, character: 0 }, end: { line: 1, character: 39 } },
        selectionRange: { start: { line: 0, character: 0 }, end: { line: 0, character: 4 } },
        children: [{
          name: 'add_ok',
          detail: 'theorem',
          kind: 12,
          range: { start: { line: 1, character: 0 }, end: { line: 1, character: 39 } },
          selectionRange: { start: { line: 1, character: 8 }, end: { line: 1, character: 14 } },
          children: [],
        }],
      }]],
      ['textDocument/codeLens', [{
        range: { start: { line: 1, character: 8 }, end: { line: 1, character: 14 } },
        command: {
          title: 'Run Proof',
          command: 'dewdrop.proveProject',
          arguments: [leanUriStr, 'add_ok'],
        },
      }]],
    ]);
    client.ensureRequest = async (method, params) => {
      lspCalls.push({ method, params });
      return mockResponses.has(method) ? mockResponses.get(method) : null;
    };

    const hoverProvider = registeredProviders.find((p) => p.kind === 'hover').provider;
    const defProvider = registeredProviders.find((p) => p.kind === 'definition').provider;
    const symProvider = registeredProviders.find((p) => p.kind === 'documentSymbol').provider;
    const lensProvider = registeredProviders.find((p) => p.kind === 'codeLens').provider;

    const hover = await hoverProvider.provideHover(lean4Doc, new Position(1, 18));
    assert.ok(hover && hover.contents.value.includes('def addOne (n : Nat) : Nat'));

    const defLoc = await defProvider.provideDefinition(lean4Doc, new Position(1, 18));
    assert.ok(defLoc && defLoc.uri.fsPath === lean4Path);

    const syms = await symProvider.provideDocumentSymbols(lean4Doc);
    assert.equal(syms.length, 1);
    assert.equal(syms[0].name, 'Demo');
    assert.equal(syms[0].children.length, 1);
    assert.equal(syms[0].children[0].name, 'add_ok');

    const lenses = await lensProvider.provideCodeLenses(lean4Doc);
    assert.equal(lenses.length, 1);
    assert.equal(lenses[0].command.title, 'Run Proof');
    assert.equal(lenses[0].command.command, 'dewdrop.proveProject');
    assert.deepEqual(lenses[0].command.arguments, [leanUriStr, 'add_ok']);

    // Empty / null LSP responses for Lean must not throw
    mockResponses.set('textDocument/hover', null);
    mockResponses.set('textDocument/definition', null);
    mockResponses.set('textDocument/documentSymbol', []);
    mockResponses.set('textDocument/codeLens', []);
    assert.equal(await hoverProvider.provideHover(leanLegacyDoc, new Position(0, 0)), undefined);
    assert.equal(await defProvider.provideDefinition(leanLegacyDoc, new Position(0, 0)), undefined);
    assert.deepEqual(await symProvider.provideDocumentSymbols(leanLegacyDoc), []);
    assert.deepEqual(await lensProvider.provideCodeLenses(leanLegacyDoc), []);

    // 5. End-to-end integration: Lean CodeLens ("Run Proof") -> dewdrop.proveProject -> proves proofs.lean (not main.dew!)
    const extSubs = [];
    ext.activate({ extensionPath: fakeExtRoot, subscriptions: extSubs });
    state.workspaceFolders = [{ name: 'ws-h09', uri: Uri.file(ws) }];
    state.activeTextEditor = { document: dewDoc };
    executedTasks.length = 0;
    await vscodeMock.commands.executeCommand(lenses[0].command.command, ...lenses[0].command.arguments);
    assert.equal(executedTasks.length, 1);
    assert.deepEqual(executedTasks[0].execution.args, ['prove', lean4Path]);

    // 6. End-to-end _spawnAndInit() syncs pre-existing open dew, lean4, and lean docs (ignoring markdown)
    const initExtRoot = path.join(tmpRoot, 'fake-ext-h09-init', 'editors', 'vscode');
    const initLogPath = path.join(tmpRoot, 'fake-lsp-opened.jsonl');
    writeFile(path.join(initExtRoot, 'server', 'dew-language.mjs'), 'export {};\n');
    writeFile(path.join(initExtRoot, 'server', 'lsp.mjs'), [
      'import fs from "node:fs";',
      `const logPath = ${JSON.stringify(initLogPath)};`,
      'let buf = Buffer.alloc(0);',
      'function send(obj) {',
      '  const body = Buffer.from(JSON.stringify(obj), "utf8");',
      '  process.stdout.write(`Content-Length: ${body.length}\\r\\n\\r\\n`);',
      '  process.stdout.write(body);',
      '}',
      'process.stdin.on("data", (chunk) => {',
      '  buf = Buffer.concat([buf, chunk]);',
      '  for (;;) {',
      '    const idx = buf.indexOf("\\r\\n\\r\\n");',
      '    if (idx < 0) break;',
      '    const hdr = buf.subarray(0, idx).toString("ascii");',
      '    const m = /Content-Length:\\s*(\\d+)/i.exec(hdr);',
      '    if (!m) break;',
      '    const len = Number(m[1]);',
      '    if (buf.length < idx + 4 + len) break;',
      '    const msg = JSON.parse(buf.subarray(idx + 4, idx + 4 + len).toString("utf8"));',
      '    buf = buf.subarray(idx + 4 + len);',
      '    if (msg.method === "initialize") send({ jsonrpc: "2.0", id: msg.id, result: { capabilities: {} } });',
      '    else if (msg.method === "shutdown") send({ jsonrpc: "2.0", id: msg.id, result: null });',
      '    else if (msg.method === "exit") process.exit(0);',
      '    else if (msg.method === "textDocument/didOpen") {',
      '      fs.appendFileSync(logPath, JSON.stringify(msg.params.textDocument) + "\\n");',
      '    }',
      '  }',
      '});',
      '',
    ].join('\n'));
    state.textDocuments = [dewDoc, lean4Doc, leanLegacyDoc, mdDoc];
    const initClient = new lc.DewLspClient(
      { extensionPath: initExtRoot, subscriptions: [] },
      vscodeMock.window.createOutputChannel('test'),
    );
    const started = await initClient.start();
    assert.equal(started, true, 'DewLspClient.start() must initialize with stub server');
    await initClient.stop();
    const syncedDocs = fs.readFileSync(initLogPath, 'utf8')
      .trim()
      .split('\n')
      .filter(Boolean)
      .map((line) => JSON.parse(line));
    assert.deepEqual(
      syncedDocs.map((d) => [d.languageId, d.uri]),
      [
        ['dew', dewDoc.uri.toString()],
        ['lean4', lean4Doc.uri.toString()],
        ['lean', leanLegacyDoc.uri.toString()],
      ],
    );

    // 7. isSupportedLanguageDocument helper matches dew, lean4, lean only
    assert.equal(lc.isSupportedLanguageDocument(dewDoc), true);
    assert.equal(lc.isSupportedLanguageDocument(lean4Doc), true);
    assert.equal(lc.isSupportedLanguageDocument(leanLegacyDoc), true);
    assert.equal(lc.isSupportedLanguageDocument(mdDoc), false);
    assert.equal(lc.isSupportedLanguageDocument(null), false);

    // 8. P1 #2: Opening a Lean file (even with `def main : Nat := 42`) MUST NOT contaminate Dew project assembly,
    //    while explicit interop sources.txt listing .lean + .dew IS preserved!
    const { createLanguageService } = await import('../server/lsp.mjs');
    const stubDew = {
      file_signature_hash: () => 0,
      metadata_semantic_token_types: () => '',
      metadata_semantic_token_modifiers: () => '',
      analyze_diagnostics_file: () => [],
    };
    const contamPkg = path.join(tmpRoot, 'ws-h09-contam');
    const contamMainDew = path.join(contamPkg, 'src', 'main.dew');
    const contamSrcLean = path.join(contamPkg, 'src', 'Proof.lean');
    const contamLooseDir = path.join(tmpRoot, 'ws-h09-loose');
    const contamLooseDew = path.join(contamLooseDir, 'app.dew');
    const contamLooseLean = path.join(contamLooseDir, 'Proof.lean');
    writeFile(path.join(contamPkg, 'dew.json'), JSON.stringify({ name: 'clean-dew' }));
    writeFile(contamMainDew, 'pub fn main() -> U32 { 0u32 }\n');
    writeFile(contamSrcLean, 'def main : Nat := 42\n');
    writeFile(contamLooseDew, 'pub fn main() -> U32 { 0u32 }\n');
    writeFile(contamLooseLean, 'def main : Nat := 42\n');

    const contamSvc = createLanguageService(stubDew, () => {});
    contamSvc.handleMessage({ method: 'initialize', params: { rootUri: pathToFileURL(contamPkg).href } });
    // Open Lean file inside src/ (which has `def main : Nat := 42`)
    contamSvc.handleMessage({
      method: 'textDocument/didOpen',
      params: {
        textDocument: {
          uri: pathToFileURL(contamSrcLean).href,
          languageId: 'lean4',
          version: 1,
          text: 'def main : Nat := 42\n',
        },
      },
    });
    contamSvc.handleMessage({
      method: 'textDocument/didOpen',
      params: {
        textDocument: {
          uri: pathToFileURL(contamLooseLean).href,
          languageId: 'lean4',
          version: 1,
          text: 'def main : Nat := 42\n',
        },
      },
    });
    assert.deepEqual(
      contamSvc.discoverProjectUris(pathToFileURL(contamMainDew).href),
      [pathToFileURL(contamMainDew).href],
      'Open Lean doc inside src/ must not contaminate Dew package project URIs',
    );
    assert.deepEqual(
      contamSvc.collectWorkspaceProjectUris(contamPkg).uris,
      [pathToFileURL(contamMainDew).href],
      'Open Lean doc inside src/ must not contaminate collectWorkspaceProjectUris',
    );
    assert.deepEqual(
      contamSvc.discoverProjectUris(pathToFileURL(contamLooseDew).href),
      [pathToFileURL(contamLooseDew).href],
      'Open Lean doc in loose folder must not contaminate Dew file project URIs',
    );
    // Explicit interop sources.txt listing .dew + .lean MUST still include both
    const interopH09 = path.join(tmpRoot, 'ws-h09-interop');
    const interopH09Dew = path.join(interopH09, 'defs.dew');
    const interopH09Lean = path.join(interopH09, 'proof.lean');
    writeFile(interopH09Dew, 'pub fn double(x: U32) -> U32 { x + x }\n');
    writeFile(interopH09Lean, 'theorem ok : 1 = 1 := by rfl\n');
    writeFile(path.join(interopH09, 'sources.txt'), 'defs.dew\nproof.lean\n');
    assert.deepEqual(
      contamSvc.discoverProjectUris(pathToFileURL(interopH09Dew).href),
      [pathToFileURL(interopH09Dew).href, pathToFileURL(interopH09Lean).href],
      'Explicit sources.txt interop manifest must preserve .lean + .dew pairing',
    );

    // 9. P2 #7: Startup race — opening and closing a Lean/Dew document BEFORE initialize finishes
    //    must NEVER send a deferred didOpen (no resurrected closed doc), and keeping a doc open
    //    during startup must send didOpen at most once (no duplicate).
    openListeners.length = 0;
    closeListeners.length = 0;
    const raceSubs = [];
    const raceClient = lc.activateLanguageClient({ extensionPath: fakeExtRoot, subscriptions: raceSubs });
    let resolveStart;
    const startGate = new Promise((r) => { resolveStart = r; });
    const raceNotifications = [];
    raceClient.child = { stdin: { writable: true }, exitCode: null, kill() {} };
    raceClient.ready = false;
    raceClient.notify = (method, params) => {
      raceNotifications.push({ method, params });
    };
    raceClient.start = () => startGate;

    const closedEarlyLean = makeDocument({
      fsPath: path.join(ws, 'closed_early.lean'),
      languageId: 'lean4',
      text: 'theorem ephemeral : 1 = 1 := by rfl\n',
    });
    const stayedOpenLean = makeDocument({
      fsPath: path.join(ws, 'stayed_open.lean'),
      languageId: 'lean4',
      text: 'theorem stays : 1 = 1 := by rfl\n',
    });
    state.textDocuments = [closedEarlyLean, stayedOpenLean];
    for (const fn of openListeners) {
      fn(closedEarlyLean);
      fn(stayedOpenLean);
    }
    // User closes closedEarlyLean BEFORE startup finishes
    closedEarlyLean.isClosed = true;
    state.textDocuments = [stayedOpenLean];
    for (const fn of closeListeners) {
      fn(closedEarlyLean);
    }
    // Now startup finishes: simulate _spawnAndInit syncing open docs then resolving start()
    raceClient.ready = true;
    for (const d of state.textDocuments) {
      if (lc.isSupportedLanguageDocument(d) && !d.isClosed) raceClient.didOpen(d);
    }
    resolveStart(true);
    await new Promise((r) => setImmediate(r));

    const raceOpenedUris = raceNotifications
      .filter((n) => n.method === 'textDocument/didOpen')
      .map((n) => n.params.textDocument.uri);
    assert.deepEqual(
      raceOpenedUris,
      [stayedOpenLean.uri.toString()],
      'Closed-during-startup document must never be resurrected, and open document must not double-open',
    );

    for (const s of [...subscriptions, ...extSubs, ...raceSubs]) {
      if (s && typeof s.dispose === 'function') s.dispose();
    }
  } finally {
    if (prevInstallDir === undefined) delete process.env.DEW_INSTALL_DIR;
    else process.env.DEW_INSTALL_DIR = prevInstallDir;
  }
}

async function main() {
  const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-vscode-ext-test-'));
  const fakeInstallDir = path.join(tmpRoot, 'fake-bin');
  const fakeDewBin = path.join(fakeInstallDir, process.platform === 'win32' ? 'dew.exe' : 'dew');
  writeFile(fakeDewBin, '#!/bin/sh\nexit 0\n');
  try {
    const harness = createVscodeMock();
    await runH08Tests(harness, tmpRoot, fakeInstallDir);
    await runH10Tests(harness, tmpRoot, fakeInstallDir);
    await runH09Tests(harness, tmpRoot, fakeInstallDir);
    console.log('DEW VSCODE EXTENSION TESTS PASSED (H08: 24, H10: 16, H09: 9 suites verified)');
  } finally {
    fs.rmSync(tmpRoot, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
