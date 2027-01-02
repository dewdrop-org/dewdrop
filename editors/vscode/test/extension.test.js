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
      registerDebugConfigurationProvider: () => ({ dispose() {} }),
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

async function main() {
  const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'dew-vscode-ext-test-'));
  const fakeInstallDir = path.join(tmpRoot, 'fake-bin');
  const fakeDewBin = path.join(fakeInstallDir, process.platform === 'win32' ? 'dew.exe' : 'dew');
  writeFile(fakeDewBin, '#!/bin/sh\nexit 0\n');
  try {
    const harness = createVscodeMock();
    await runH08Tests(harness, tmpRoot, fakeInstallDir);
    console.log('DEW VSCODE EXTENSION TESTS PASSED (H08: 24 scenarios verified)');
  } finally {
    fs.rmSync(tmpRoot, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
