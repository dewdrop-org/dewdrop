const childProcess = require('node:child_process');
const fsSync = require('node:fs');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const vscode = require('vscode');
const { activateLanguageClient } = require('./language-client');

const SKIP_PROJECT_DIRS = new Set(['.git', 'node_modules', 'build', '.dew', 'dist', 'dist-docs', '.astro']);
const DEW_FILE_RE = /\.(dew|dw)$/i;
const LEAN_FILE_RE = /\.lean$/i;
const MANIFEST_BASENAMES = new Set(['dew.json', 'sources.txt']);
const LAKEFILE_NAMES = ['lakefile.lean', 'lakefile.toml'];

function isDewPath(filePath) {
  return typeof filePath === 'string' && DEW_FILE_RE.test(filePath);
}

function isLeanPath(filePath) {
  return typeof filePath === 'string' && LEAN_FILE_RE.test(filePath);
}

function isDewDocument(doc) {
  return Boolean(doc && (doc.languageId === 'dew' || (doc.uri?.scheme === 'file' && isDewPath(doc.uri.fsPath))));
}

function isLeanDocument(doc) {
  return Boolean(
    doc && (
      doc.languageId === 'lean4'
      || doc.languageId === 'lean'
      || (doc.uri?.scheme === 'file' && isLeanPath(doc.uri.fsPath))
    ),
  );
}

function isPathInside(childPath, parentDir) {
  if (!childPath || !parentDir) return false;
  const rel = path.relative(path.resolve(parentDir), path.resolve(childPath));
  return rel === '' || (!rel.startsWith('..') && !path.isAbsolute(rel));
}

function isDirectoryPath(targetPath) {
  try {
    return fsSync.existsSync(targetPath) && fsSync.statSync(targetPath).isDirectory();
  } catch {
    return false;
  }
}

function extractTopLevelDewText(text) {
  let out = '';
  let depth = 0;
  let i = 0;
  const n = text.length;
  while (i < n) {
    const ch = text[i];
    const next = i + 1 < n ? text[i + 1] : '';
    if (ch === '/' && next === '/') {
      i += 2;
      while (i < n && text[i] !== '\n') i += 1;
      if (depth === 0) out += ' ';
      continue;
    }
    if (ch === '/' && next === '*') {
      i += 2;
      while (i < n && !(text[i] === '*' && text[i + 1] === '/')) {
        i += 1;
      }
      if (i < n) i += 2;
      if (depth === 0) out += ' ';
      continue;
    }
    if (ch === '"' || (ch === 'b' && next === '"')) {
      i += ch === 'b' ? 2 : 1;
      while (i < n) {
        if (text[i] === '\\') { i += 2; continue; }
        if (text[i] === '"') { i += 1; break; }
        i += 1;
      }
      if (depth === 0) out += ' ';
      continue;
    }
    if (ch === '\'' || (ch === 'b' && next === '\'')) {
      i += ch === 'b' ? 2 : 1;
      while (i < n) {
        if (text[i] === '\\') { i += 2; continue; }
        if (text[i] === '\'') { i += 1; break; }
        i += 1;
      }
      if (depth === 0) out += ' ';
      continue;
    }
    if (ch === '{') {
      if (depth === 0) out += ' {';
      depth += 1;
      i += 1;
      continue;
    }
    if (ch === '}') {
      if (depth > 0) {
        depth -= 1;
        if (depth === 0) out += '} ';
      }
      i += 1;
      continue;
    }
    if (depth === 0) out += ch;
    i += 1;
  }
  return out;
}

function dewTextDefinesMain(text) {
  if (typeof text !== 'string' || !text) return false;
  const topLevel = extractTopLevelDewText(text)
    .replace(/\bextern\s+(?:(?:pub|local|recursive|spec)\s+)*fn\b/g, ' extern_decl ');
  return /(?:^|[;}\r\n])[ \t]*(?:(?:pub|local|recursive|spec)\s+)*fn\s+main\s*\(/.test(topLevel);
}

function dewFileDefinesMain(filePath) {
  const resolved = path.resolve(filePath);
  const openDoc = (vscode.workspace.textDocuments || []).find(
    (doc) => doc.uri?.scheme === 'file' && doc.uri.fsPath && path.resolve(doc.uri.fsPath) === resolved,
  );
  let content;
  if (openDoc && typeof openDoc.getText === 'function') {
    content = openDoc.getText();
  } else {
    try {
      content = fsSync.readFileSync(resolved, 'utf8');
    } catch {
      return false;
    }
  }
  return dewTextDefinesMain(content);
}

function readSourcesTxt(dir, resolvedActive) {
  const sourcesTxt = path.join(dir, 'sources.txt');
  if (!fsSync.existsSync(sourcesTxt)) return null;
  try {
    const listed = [];
    let includesActive = !resolvedActive;
    for (const rawLine of fsSync.readFileSync(sourcesTxt, 'utf8').split(/\r?\n/)) {
      const entry = rawLine.trim();
      if (!entry || entry.startsWith('#')) continue;
      const full = path.resolve(dir, entry);
      if (full === resolvedActive) includesActive = true;
      if (fsSync.existsSync(full)) listed.push(full);
    }
    if (includesActive && listed.length > 0) {
      if (resolvedActive && !listed.includes(resolvedActive)) listed.push(resolvedActive);
      return { root: dir, name: path.basename(dir), sources: listed };
    }
  } catch {
    // ignore unreadable sources.txt
  }
  return null;
}

function stopDirForWalk(startDir, workspaceDir) {
  const resolvedStart = path.resolve(startDir);
  if (workspaceDir) {
    const resolvedWs = path.resolve(workspaceDir);
    if (isPathInside(resolvedStart, resolvedWs)) {
      return resolvedWs;
    }
  }
  return null;
}

function collectDewFiles(rootDir, recursive) {
  const results = [];
  const walk = (dir) => {
    let entries;
    try {
      entries = fsSync.readdirSync(dir, { withFileTypes: true });
    } catch {
      return;
    }
    entries.sort((a, b) => a.name.localeCompare(b.name));
    for (const ent of entries) {
      if (ent.isFile() && isDewPath(ent.name)) {
        results.push(path.join(dir, ent.name));
      } else if (recursive && ent.isDirectory() && !SKIP_PROJECT_DIRS.has(ent.name)) {
        walk(path.join(dir, ent.name));
      }
    }
  };
  walk(rootDir);
  return results;
}

function discoverProject(activeFile, workspaceDir) {
  const resolvedActive = activeFile ? path.resolve(activeFile) : null;
  const anchorDir = resolvedActive ? path.dirname(resolvedActive) : (workspaceDir ? path.resolve(workspaceDir) : null);
  if (!anchorDir) return null;
  const walkStop = stopDirForWalk(anchorDir, workspaceDir);

  if (resolvedActive && isLeanPath(resolvedActive)) {
    let cur = anchorDir;
    let lakeRoot = null;
    while (true) {
      const fromSources = readSourcesTxt(cur, resolvedActive);
      if (fromSources) return fromSources;
      if (!lakeRoot && LAKEFILE_NAMES.some((name) => fsSync.existsSync(path.join(cur, name)))) {
        lakeRoot = cur;
      }
      if (walkStop && cur === walkStop) break;
      const parent = path.dirname(cur);
      if (parent === cur) break;
      cur = parent;
    }
    const root = lakeRoot
      || (workspaceDir && isPathInside(resolvedActive, workspaceDir) ? path.resolve(workspaceDir) : anchorDir);
    return {
      root,
      name: path.basename(resolvedActive, path.extname(resolvedActive)),
      sources: [resolvedActive],
    };
  }

  let cur = anchorDir;
  let packageRoot = null;
  while (true) {
    const fromSources = readSourcesTxt(cur, resolvedActive);
    if (fromSources) return fromSources;
    if (!packageRoot && fsSync.existsSync(path.join(cur, 'dew.json'))) {
      packageRoot = cur;
    }
    if (walkStop && cur === walkStop) break;
    const parent = path.dirname(cur);
    if (parent === cur) break;
    cur = parent;
  }

  if (packageRoot) {
    const srcDir = path.join(packageRoot, 'src');
    const hasSrcDir = isDirectoryPath(srcDir);
    const belongsToPackage = !resolvedActive
      || (hasSrcDir ? isPathInside(resolvedActive, srcDir) : anchorDir === packageRoot);
    if (belongsToPackage) {
      const sources = hasSrcDir
        ? collectDewFiles(srcDir, true)
        : collectDewFiles(packageRoot, false);
      if (resolvedActive && !sources.includes(resolvedActive)) {
        sources.push(resolvedActive);
      }
      let projName = path.basename(packageRoot);
      try {
        const pkg = JSON.parse(fsSync.readFileSync(path.join(packageRoot, 'dew.json'), 'utf8'));
        if (typeof pkg.name === 'string' && pkg.name.trim()) {
          projName = pkg.name.trim().replace(/[^a-zA-Z0-9._-]+/g, '_');
        }
      } catch {
        // keep folder basename
      }
      return { root: packageRoot, name: projName, sources };
    }
  }

  if (resolvedActive) {
    const siblings = collectDewFiles(anchorDir, false);
    let sources;
    if (siblings.length > 1) {
      let mainCount = 0;
      for (const file of siblings) {
        if (dewFileDefinesMain(file)) {
          mainCount += 1;
          if (mainCount > 1) break;
        }
      }
      sources = mainCount > 1 ? [resolvedActive] : siblings;
    } else {
      sources = siblings.length > 0 ? siblings : [resolvedActive];
    }
    if (!sources.includes(resolvedActive)) sources.push(resolvedActive);
    const root = (workspaceDir && isPathInside(resolvedActive, workspaceDir))
      ? path.resolve(workspaceDir)
      : anchorDir;
    return {
      root,
      name: path.basename(resolvedActive, path.extname(resolvedActive)),
      sources,
    };
  }

  const root = path.resolve(workspaceDir);
  const srcDir = path.join(root, 'src');
  const sources = isDirectoryPath(srcDir)
    ? collectDewFiles(srcDir, true)
    : collectDewFiles(root, false);
  if (!isDirectoryPath(srcDir) && sources.length > 1) {
    let mainCount = 0;
    for (const file of sources) {
      if (dewFileDefinesMain(file)) {
        mainCount += 1;
        if (mainCount > 1) {
          return { root, name: path.basename(root), sources: [], ambiguous: true };
        }
      }
    }
  }
  return { root, name: path.basename(root), sources };
}

function resolveResourceUri(resourceUriOrString) {
  if (!resourceUriOrString) return null;
  if (typeof resourceUriOrString === 'string') {
    try {
      return resourceUriOrString.includes('://') || resourceUriOrString.startsWith('untitled:')
        ? vscode.Uri.parse(resourceUriOrString)
        : vscode.Uri.file(resourceUriOrString);
    } catch {
      return null;
    }
  }
  return (resourceUriOrString.scheme || resourceUriOrString.fsPath) ? resourceUriOrString : null;
}

function findOpenDocumentForUri(uri) {
  if (!uri) return null;
  const targetStr = typeof uri.toString === 'function' ? uri.toString() : String(uri);
  return (vscode.workspace.textDocuments || []).find(
    (doc) => doc.uri && typeof doc.uri.toString === 'function' && doc.uri.toString() === targetStr,
  ) || null;
}

function resolveProjectContext(resourceUriOrString, options = {}) {
  const { allowLean = true } = options;
  const hasExplicitResource = resourceUriOrString !== undefined && resourceUriOrString !== null;

  if (hasExplicitResource) {
    const uri = resolveResourceUri(resourceUriOrString);
    if (!uri) return { folder: undefined, proj: null };
    if (uri.scheme === 'untitled') {
      const openDoc = findOpenDocumentForUri(uri);
      if (openDoc && (isDewDocument(openDoc) || (allowLean && isLeanDocument(openDoc)))) {
        return { folder: undefined, proj: null, targetDocument: openDoc };
      }
      return { folder: undefined, proj: null };
    }
    if (uri.scheme !== 'file' || !uri.fsPath) {
      return { folder: undefined, proj: null };
    }
    const fsPath = path.resolve(uri.fsPath);
    const folder = vscode.workspace.getWorkspaceFolder(uri) || undefined;
    if (isDirectoryPath(fsPath)) {
      return { folder, proj: discoverProject(null, fsPath) };
    }
    if (isDewPath(fsPath)) {
      return { folder, proj: discoverProject(fsPath, folder?.uri.fsPath || null) };
    }
    if (isLeanPath(fsPath)) {
      if (!allowLean) return { folder, proj: null };
      return { folder, proj: discoverProject(fsPath, folder?.uri.fsPath || null) };
    }
    if (MANIFEST_BASENAMES.has(path.basename(fsPath).toLowerCase())) {
      return { folder, proj: discoverProject(null, path.dirname(fsPath)) };
    }
    return { folder, proj: null };
  }

  const editor = vscode.window.activeTextEditor;
  if (editor && editor.document) {
    const doc = editor.document;
    const isDew = isDewDocument(doc);
    const isLean = isLeanDocument(doc);
    if (isDew || (allowLean && isLean)) {
      if (doc.isUntitled || doc.uri?.scheme === 'untitled') {
        return { folder: undefined, proj: null, targetDocument: doc };
      }
      if (doc.uri?.scheme !== 'file' || !doc.uri.fsPath) {
        return { folder: undefined, proj: null };
      }
      const fsPath = path.resolve(doc.uri.fsPath);
      const folder = vscode.workspace.getWorkspaceFolder(doc.uri) || undefined;
      return { folder, proj: discoverProject(fsPath, folder?.uri.fsPath || null) };
    }
    if (!allowLean && isLean) {
      const folder = doc.uri ? (vscode.workspace.getWorkspaceFolder(doc.uri) || undefined) : undefined;
      return { folder, proj: null };
    }
    if (doc.uri?.scheme === 'file' && doc.uri.fsPath) {
      const fsPath = path.resolve(doc.uri.fsPath);
      const folder = vscode.workspace.getWorkspaceFolder(doc.uri) || undefined;
      if (MANIFEST_BASENAMES.has(path.basename(fsPath).toLowerCase())) {
        return { folder, proj: discoverProject(null, path.dirname(fsPath)) };
      }
      if (folder) {
        return { folder, proj: discoverProject(null, folder.uri.fsPath) };
      }
      return { folder: undefined, proj: null };
    }
    return { folder: undefined, proj: null };
  }

  const folders = vscode.workspace.workspaceFolders || [];
  if (folders.length === 0) {
    return { folder: undefined, proj: null };
  }
  if (folders.length === 1) {
    const folder = folders[0];
    return { folder, proj: discoverProject(null, folder.uri.fsPath) };
  }
  const matches = [];
  let hasAmbiguous = false;
  for (const folder of folders) {
    const proj = discoverProject(null, folder.uri.fsPath);
    if (proj?.ambiguous) {
      hasAmbiguous = true;
    } else if (proj && proj.sources.length > 0) {
      matches.push({ folder, proj });
    }
  }
  if (hasAmbiguous || matches.length > 1) {
    return { folder: undefined, proj: null, ambiguous: true };
  }
  if (matches.length === 1) {
    return matches[0];
  }
  return { folder: undefined, proj: null };
}

function canonicalFileKey(filePath, platform = process.platform) {
  if (typeof filePath !== 'string' || !filePath) return '';
  const isWinPath = platform === 'win32' || /^[A-Za-z]:[\\/]/.test(filePath);
  const pathImpl = isWinPath ? path.win32 : path;
  const resolved = pathImpl.resolve(filePath);
  let canonical = resolved;
  if (!isWinPath || platform === 'win32') {
    try {
      canonical = typeof fsSync.realpathSync.native === 'function'
        ? fsSync.realpathSync.native(resolved)
        : fsSync.realpathSync(resolved);
    } catch {
      canonical = resolved;
    }
  }
  if (isWinPath) {
    return canonical.replace(/\//g, '\\').toLowerCase();
  }
  return canonical;
}

async function saveDocumentStrict(doc) {
  if (!doc) return false;
  if (!doc.isDirty && !doc.isUntitled) return true;
  let saved;
  try {
    saved = await doc.save();
  } catch {
    return false;
  }
  if (!saved) return false;
  if (doc.isDirty || doc.isUntitled) return false;
  return true;
}

async function saveProjectFiles(sources) {
  const sourceKeys = new Set(sources.map((p) => canonicalFileKey(p)));
  for (const doc of vscode.workspace.textDocuments || []) {
    if (doc.uri?.scheme === 'file' && doc.uri.fsPath && sourceKeys.has(canonicalFileKey(doc.uri.fsPath))) {
      if (doc.isDirty || doc.isUntitled) {
        const ok = await saveDocumentStrict(doc);
        if (!ok) return false;
      }
    }
  }
  return true;
}

async function saveUntitledDocumentStrict(untitledDoc) {
  if (!untitledDoc) return null;

  // Prefer VS Code's `workspace.save(uri)` API (VS Code >= 1.87), which directly returns
  // the resulting saved `vscode.Uri` (or `undefined` when Save As is cancelled/fails).
  if (typeof vscode.workspace.save === 'function' && untitledDoc.uri) {
    let savedUri;
    try {
      savedUri = await vscode.workspace.save(untitledDoc.uri);
    } catch {
      return null;
    }
    if (!savedUri || savedUri.scheme !== 'file' || !savedUri.fsPath) {
      return null;
    }
    const savedKey = canonicalFileKey(savedUri.fsPath);
    const openSavedDoc = (vscode.workspace.textDocuments || []).find(
      (d) => d.uri?.scheme === 'file' && d.uri.fsPath && canonicalFileKey(d.uri.fsPath) === savedKey,
    );
    if (openSavedDoc && (openSavedDoc.isDirty || openSavedDoc.isUntitled)) {
      return null;
    }
    return savedUri;
  }

  // Fallback for hosts/mocks exposing only `TextDocument.save()`.
  // Never blindly pick an unrelated `activeTextEditor` when another document was active.
  const wasActive = vscode.window.activeTextEditor?.document === untitledDoc;
  const beforeOpenFileUris = new Set(
    (vscode.workspace.textDocuments || [])
      .filter((d) => d.uri?.scheme === 'file')
      .map((d) => d.uri.toString()),
  );
  let saved;
  try {
    saved = await untitledDoc.save();
  } catch {
    return null;
  }
  if (!saved) {
    return null;
  }
  if (untitledDoc.uri?.scheme === 'file' && untitledDoc.uri.fsPath && !untitledDoc.isUntitled && !untitledDoc.isDirty) {
    return untitledDoc.uri;
  }
  if (wasActive) {
    const activeDoc = vscode.window.activeTextEditor?.document;
    if (
      activeDoc
      && activeDoc !== untitledDoc
      && activeDoc.uri?.scheme === 'file'
      && activeDoc.uri.fsPath
      && !activeDoc.isUntitled
      && !activeDoc.isDirty
    ) {
      return activeDoc.uri;
    }
  }
  const newlyOpenedCleanFiles = (vscode.workspace.textDocuments || []).filter(
    (d) => (
      d !== untitledDoc
      && d.uri?.scheme === 'file'
      && d.uri.fsPath
      && !d.isUntitled
      && !d.isDirty
      && !beforeOpenFileUris.has(d.uri.toString())
    ),
  );
  if (newlyOpenedCleanFiles.length === 1) {
    return newlyOpenedCleanFiles[0].uri;
  }
  return null;
}

async function resolveAndSaveTarget(resourceUri, options = {}) {
  let resolved = resolveProjectContext(resourceUri, options);
  if (resolved.targetDocument) {
    const savedUri = await saveUntitledDocumentStrict(resolved.targetDocument);
    if (!savedUri) {
      return { cancelled: true, folder: undefined, proj: null };
    }
    resolved = resolveProjectContext(savedUri, options);
  }
  if (!resolved.proj || resolved.proj.sources.length === 0) {
    return { cancelled: false, ...resolved };
  }
  const savedAll = await saveProjectFiles(resolved.proj.sources);
  if (!savedAll) {
    return { cancelled: true, folder: resolved.folder, proj: null };
  }
  return { cancelled: false, ...resolved };
}

function buildLaunchConfig(proj) {
  const ext = process.platform === 'win32' ? '.exe' : '';
  if (proj && proj.sources.length > 0) {
    return {
      name: `Debug ${proj.name} (dewbug)`,
      type: 'dewdrop',
      request: 'launch',
      build: true,
      sources: proj.sources,
      program: path.join(proj.root, 'build', 'debug', `${proj.name}${ext}`),
      cwd: proj.root,
      runtimeInspection: true,
      stopOnEntry: false,
    };
  }
  return {
    name: 'Debug Dew (dewbug)',
    type: 'dewdrop',
    request: 'launch',
    build: true,
    sources: ['${file}'],
    program: `\${workspaceFolder}/build/debug/dewapp${ext}`,
    cwd: '${workspaceFolder}',
    runtimeInspection: true,
    stopOnEntry: false,
  };
}

function warnMissingTarget(resolved, message) {
  if (resolved?.ambiguous || resolved?.proj?.ambiguous) {
    vscode.window.showWarningMessage(
      'Multiple Dew projects or entrypoints found. Open or select a specific .dew or .lean file first.',
    );
    return;
  }
  vscode.window.showWarningMessage(message);
}

function launchTemplate(folder) {
  const editor = vscode.window.activeTextEditor;
  if (editor && isDewDocument(editor.document) && (editor.document.isUntitled || editor.document.uri?.scheme !== 'file')) {
    return undefined;
  }
  const activeFile = (
    editor
    && isDewDocument(editor.document)
    && editor.document.uri?.scheme === 'file'
    && editor.document.uri.fsPath
  ) ? editor.document.uri.fsPath : null;
  const workspaceDir = activeFile
    ? (vscode.workspace.getWorkspaceFolder(editor.document.uri)?.uri.fsPath || null)
    : (folder?.uri.fsPath || vscode.workspace.workspaceFolders?.[0]?.uri.fsPath || null);
  const proj = discoverProject(activeFile, workspaceDir);
  return buildLaunchConfig(proj);
}

function checkout(extension, configuration) {
  return path.resolve((configuration && configuration.dewdropRoot) || path.join(extension.extensionPath, '../..'));
}

function workspacePath(folder, value) {
  return path.resolve(folder?.uri.fsPath || process.cwd(), value);
}

function nativePlatform() {
  const arch = { x64: 'x86_64', arm64: 'aarch64' }[process.arch];
  const host = { linux: 'linux', darwin: 'macos', win32: 'windows' }[process.platform];
  if (!arch || !host) {
    throw new Error('The Dew debug build task requires a supported native host.');
  }
  return { host, arch };
}

function findOnPath(binName) {
  const pathEnv = process.env.PATH || '';
  for (const dir of pathEnv.split(path.delimiter)) {
    if (!dir) continue;
    const candidate = path.join(dir, binName);
    if (fsSync.existsSync(candidate)) return candidate;
  }
  return null;
}

function defaultDewdropInstallDir() {
  if (process.env.DEW_INSTALL_DIR) return process.env.DEW_INSTALL_DIR;
  if (process.platform === 'win32') {
    return path.join(process.env.LOCALAPPDATA || os.homedir(), 'Dewdrop');
  }
  return path.join(os.homedir(), '.dewdrop');
}

function resolveNativeBin(extension, folder, config, explicitPath, binName) {
  if (explicitPath) {
    return workspacePath(folder, explicitPath);
  }
  const names = Array.isArray(binName) ? binName : [binName];
  const root = checkout(extension, config || {});
  const installDir = defaultDewdropInstallDir();
  const rootCandidates = [];
  const globalCandidates = [];
  for (const name of names) {
    rootCandidates.push(path.join(root, 'build', name), path.join(root, name));
    const onPath = findOnPath(name);
    if (onPath) globalCandidates.push(onPath);
    globalCandidates.push(path.join(installDir, name));
  }
  const candidates = (config && config.dewdropRoot)
    ? [...rootCandidates, ...globalCandidates]
    : [...globalCandidates, ...rootCandidates];
  for (const cand of candidates) {
    if (fsSync.existsSync(cand)) return cand;
  }
  return path.join(root, 'build', names[0]);
}

function findExistingNativeBin(extension, folder, config, explicitPath, binName) {
  const resolved = resolveNativeBin(extension, folder, config, explicitPath, binName);
  return resolved && fsSync.existsSync(resolved) ? resolved : null;
}

function findNativeDewBin(extension, folder, config) {
  const names = process.platform === 'win32' ? ['dew.exe', 'dew.cmd'] : ['dew'];
  return findExistingNativeBin(extension, folder, config, null, names);
}

function wrapCommandForPlatform(executable, args) {
  if (process.platform === 'win32' && /\.(cmd|bat)$/i.test(executable)) {
    const directExe = executable.replace(/\.(cmd|bat)$/i, '.exe');
    if (fsSync.existsSync(directExe)) {
      return { command: directExe, args };
    }
    for (const arg of [executable, ...args]) {
      if (/[\r\n\0"&|<>^%!]/.test(arg)) {
        throw new Error(`Unsafe metacharacter in argument passed to batch wrapper: ${JSON.stringify(arg)}`);
      }
    }
    return { command: process.env.ComSpec || 'cmd.exe', args: ['/d', '/c', executable, ...args] };
  }
  return { command: executable, args };
}

function buildCommand(extension, folder, configuration) {
  const program = workspacePath(folder, configuration.program);
  const dewBin = findNativeDewBin(extension, folder, configuration);
  if (!dewBin) {
    throw new Error('Native Dew CLI (`dew`) not found. Install Dewdrop (https://dewdrop.sh/downloads) or build with `just self-host && just tools`.');
  }
  const runtimeMode = configuration.runtimeInspection === false ? 'off' : 'inspect';
  const rawArgs = ['build', '--opt=debug', '--debug-info=full', `--debug-runtime=${runtimeMode}`];
  if (configuration.compiler) {
    rawArgs.push('--compiler', workspacePath(folder, configuration.compiler));
  }
  rawArgs.push('-o', program);
  for (const source of configuration.sources) {
    rawArgs.push(workspacePath(folder, source));
  }
  const { command, args } = wrapCommandForPlatform(dewBin, rawArgs);
  return { command, args, runtime: { cwd: folder?.uri.fsPath || process.cwd(), env: { ...process.env } } };
}

function windowsBuildTerminal({ command, args, runtime }) {
  const output = new vscode.EventEmitter();
  const exited = new vscode.EventEmitter();
  let child;
  let cancelled = false;
  let finished = false;
  function write(text) {
    output.fire(text.replace(/\r?\n/g, '\r\n'));
  }
  function finish(code) {
    if (finished) {
      return;
    }
    finished = true;
    exited.fire(cancelled ? 1 : (code ?? 1));
    output.dispose();
    exited.dispose();
  }
  return {
    onDidWrite: output.event,
    onDidClose: exited.event,
    open() {
      if (cancelled) {
        finish(1);
        return;
      }
      try {
        child = childProcess.spawn(command, args, { ...runtime, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
      } catch (error) {
        write(`Could not start the Dew build: ${error.message}\n`);
        finish(1);
        return;
      }
      child.stdout.setEncoding('utf8').on('data', write);
      child.stderr.setEncoding('utf8').on('data', write);
      child.once('error', (error) => {
        write(`Could not start the Dew build: ${error.message}\n`);
        finish(1);
      });
      child.once('close', finish);
    },
    close() {
      if (cancelled) {
        return;
      }
      cancelled = true;
      if (!child?.pid || child.exitCode !== null || child.signalCode !== null) {
        return;
      }
      const systemRoot = process.env.SystemRoot;
      if (!systemRoot) {
        child.kill();
        return;
      }
      const taskkill = path.join(systemRoot, 'System32', 'taskkill.exe');
      childProcess.execFile(taskkill, ['/pid', String(child.pid), '/t', '/f'], { windowsHide: true, timeout: 3000 }, (error) => {
        if (error && child.exitCode === null && child.signalCode === null) {
          child.kill();
        }
      });
    },
  };
}

function buildTask(extension, folder, configuration, name) {
  const platform = nativePlatform();
  const definition = { ...configuration, type: 'dewdrop' };
  let execution;
  if (platform.host === 'windows') {
    execution = new vscode.CustomExecution(async (resolved) =>
      windowsBuildTerminal(buildCommand(extension, folder, { ...definition, ...resolved })));
  } else {
    const { command, args, runtime } = buildCommand(extension, folder, configuration);
    execution = new vscode.ProcessExecution(command, args, runtime);
  }
  const task = new vscode.Task(definition, folder || vscode.TaskScope.Workspace, name, 'dewdrop', execution, []);
  task.group = vscode.TaskGroup.Build;
  return task;
}

async function executeBuild(task) {
  let targetExecution = null;
  let settled = false;
  let resolveCompleted;
  const earlyProcessEnds = new Map();
  const earlyTaskEnds = new Set();

  const finish = (code) => {
    if (settled) return;
    settled = true;
    resolveCompleted(code);
  };

  const completed = new Promise((resolve) => {
    resolveCompleted = resolve;
  });

  const processSub = vscode.tasks.onDidEndTaskProcess((event) => {
    if (targetExecution) {
      if (event.execution === targetExecution) {
        finish(event.exitCode);
      }
    } else {
      earlyProcessEnds.set(event.execution, event.exitCode);
    }
  });
  const endSub = vscode.tasks.onDidEndTask((event) => {
    if (targetExecution) {
      if (event.execution === targetExecution) {
        queueMicrotask(() => finish(undefined));
      }
    } else {
      earlyTaskEnds.add(event.execution);
    }
  });

  try {
    targetExecution = await vscode.tasks.executeTask(task);
    if (earlyProcessEnds.has(targetExecution)) {
      finish(earlyProcessEnds.get(targetExecution));
    } else if (earlyTaskEnds.has(targetExecution)) {
      queueMicrotask(() => finish(undefined));
    }
    earlyProcessEnds.clear();
    earlyTaskEnds.clear();
    const code = await completed;
    if (code === undefined) {
      throw new Error('VS Code ended the Dew build task before it reported a process exit code. Check the task terminal.');
    }
    if (code !== 0) {
      throw new Error('Dew build failed. The build task terminal has the compiler and linker diagnostics.');
    }
  } finally {
    earlyProcessEnds.clear();
    earlyTaskEnds.clear();
    processSub.dispose();
    endSub.dispose();
  }
}

async function runDewCliTask(extension, folder, proj, name, args, group) {
  const dewBin = findNativeDewBin(extension, folder, {});
  if (!dewBin) {
    vscode.window.showErrorMessage(
      'Native Dew CLI (`dew`) not found. Install Dewdrop (https://dewdrop.sh/downloads) or build with `just self-host && just tools`.',
    );
    return false;
  }
  const saved = await saveProjectFiles(proj.sources);
  if (!saved) {
    return false;
  }
  const definition = { type: 'dewdrop', task: name };
  const wrapped = wrapCommandForPlatform(dewBin, args);
  const execution = new vscode.ProcessExecution(wrapped.command, wrapped.args, {
    cwd: proj.root,
    env: { ...process.env },
  });
  const task = new vscode.Task(definition, folder || vscode.TaskScope.Workspace, name, 'dewdrop', execution, []);
  if (group) {
    task.group = group;
  }
  task.presentationOptions = {
    reveal: vscode.TaskRevealKind.Always,
    panel: vscode.TaskPanelKind.Shared,
    clear: true,
  };
  await vscode.tasks.executeTask(task);
  return true;
}

class TasksView {
  constructor() {
    this.changed = new vscode.EventEmitter();
    this.onDidChangeTreeData = this.changed.event;
    this.records = [];
    this.generation = 0;
    this.dropped = '0';
  }

  async stop(session) {
    const generation = ++this.generation;
    try {
      const update = await session.customRequest('dewdrop/tasks');
      if (generation === this.generation) {
        const rawTasks = Array.isArray(update?.tasks) ? update.tasks : [];
        this.records = rawTasks.map((record) => ({
          ...record,
          parentId: record.parentId ?? record.parent ?? 0,
          state: record.state ?? record.status ?? 'unknown',
          result: record.result !== undefined ? record.result : null,
        }));
        this.dropped = String(update?.droppedHistory ?? update?.historyDropped ?? 0);
        this.changed.fire();
      }
    } catch {
      if (generation === this.generation) {
        this.clear();
      }
    }
  }

  clear() {
    ++this.generation;
    this.records = [];
    this.dropped = '0';
    this.changed.fire();
  }

  getChildren(item) {
    if (item) {
      return item.id !== undefined && item.id !== null
        ? this.records.filter((record) => String(record.parentId) === String(item.id))
        : [];
    }
    const ids = new Set(this.records.map((record) => String(record.id)));
    const roots = this.records.filter((record) => !ids.has(String(record.parentId)));
    if (this.dropped !== '0') {
      roots.push({ label: `${this.dropped} older joined tasks dropped` });
    }
    return roots;
  }

  getTreeItem(record) {
    if (record.id === undefined || record.id === null) {
      return new vscode.TreeItem(record.label);
    }
    const expandable = this.records.some((child) => String(child.parentId) === String(record.id));
    const item = new vscode.TreeItem(`Task ${record.id}`,
      expandable ? vscode.TreeItemCollapsibleState.Expanded : vscode.TreeItemCollapsibleState.None);
    item.id = `dewdrop-task-${record.id}`;
    item.description = record.threadId ? `${record.state}, thread ${record.threadId}` : record.state;
    const details = [`Parent task ${record.parentId}`];
    if (record.state === 'running') {
      details.push(`Activation ${record.id}`);
      item.command = { command: 'dewdrop.selectTask', title: 'Select task frame', arguments: [record.id] };
    }
    if (record.source) {
      details.push(`Spawned at ${record.source.name}:${record.line}`);
    }
    if (record.result !== null) {
      details.push(`Result ${record.result}`);
    }
    item.tooltip = details.join('\n');
    return item;
  }
}

function activate(extension) {
  activateLanguageClient(extension);
  const taskView = new TasksView();
  extension.subscriptions.push(taskView.changed, vscode.window.registerTreeDataProvider('dewdrop.tasks', taskView));
  extension.subscriptions.push(vscode.tasks.registerTaskProvider('dewdrop', {
    provideTasks: () => [],
    resolveTask(task) {
      if (!task.definition.sources || !task.definition.program) {
        return undefined;
      }
      return buildTask(extension, task.scope?.uri ? task.scope : undefined, task.definition, task.name);
    },
  }));
  extension.subscriptions.push(vscode.debug.registerDebugConfigurationProvider('dewdrop', {
    async resolveDebugConfiguration(folder, config) {
      if (!config.type && isDewDocument(vscode.window.activeTextEditor?.document)) {
        const activeDoc = vscode.window.activeTextEditor.document;
        if (activeDoc.isUntitled || activeDoc.uri?.scheme === 'untitled') {
          const resolved = await resolveAndSaveTarget(activeDoc.uri, { allowLean: false });
          if (resolved.cancelled || !resolved.proj || resolved.proj.sources.length === 0) {
            return undefined;
          }
          return buildLaunchConfig(resolved.proj);
        }
        if (activeDoc.uri?.scheme !== 'file' || !activeDoc.uri.fsPath) {
          return undefined;
        }
        const resolved = await resolveAndSaveTarget(activeDoc.uri, { allowLean: false });
        if (resolved.cancelled || !resolved.proj || resolved.proj.sources.length === 0) {
          return undefined;
        }
        return buildLaunchConfig(resolved.proj);
      }
      return config;
    },
    async resolveDebugConfigurationWithSubstitutedVariables(folder, config) {
      try {
        if (!config.program || /\.(o|obj)$/i.test(config.program)) {
          throw new Error('Select the path to a linked native Dew executable in the program setting.');
        }
        if (/\.wasm$/i.test(config.program)) {
          throw new Error('Debugging .wasm binaries is not supported. Build and debug a native Dew executable with dewbug.');
        }
        config.program = workspacePath(folder, config.program);
        if (config.sourceMap !== undefined) {
          if (!Array.isArray(config.sourceMap) || config.sourceMap.some((pair) =>
            !Array.isArray(pair) || pair.length !== 2 || pair.some((part) => typeof part !== 'string' || !part))) {
            throw new Error('Dew sourceMap requires pairs of source prefixes and local directories.');
          }
          config.sourceMap = config.sourceMap.map(([source, local]) => [source, workspacePath(folder, local)]);
        }
        if (config.request === 'attach') {
          const input = config.processId ?? await vscode.window.showInputBox({ prompt: 'Native Dew process ID' });
          if (input === undefined) {
            return undefined;
          }
          config.processId = Number(input);
          if (!Number.isSafeInteger(config.processId) || config.processId <= 0) {
            throw new Error('Enter a positive process ID for the Dew process.');
          }
        } else if (config.build && !config.preLaunchTask) {
          if (!Array.isArray(config.sources) || config.sources.length === 0) {
            throw new Error('List the Dew input files in the sources setting.');
          }
          const resolvedSources = config.sources.map((src) => workspacePath(folder, src));
          if (!(await saveProjectFiles(resolvedSources))) {
            return undefined;
          }
          const name = path.basename(config.program);
          const title = `Build ${name}`;
          await fs.mkdir(path.dirname(config.program), { recursive: true });
          await executeBuild(buildTask(extension, folder, config, title));
        }
        if (!config.preLaunchTask) {
          await fs.access(config.program).catch(() => {
            throw new Error(`Dew executable is missing: ${config.program}`);
          });
        }
        return config;
      } catch (error) {
        vscode.window.showErrorMessage(error.message);
        return undefined;
      }
    },
  }));
  extension.subscriptions.push(vscode.debug.registerDebugAdapterDescriptorFactory('dewdrop', {
    async createDebugAdapterDescriptor(session) {
      const config = session.configuration;
      const root = checkout(extension, config);
      const binName = process.platform === 'win32' ? 'dewbug.exe' : 'dewbug';
      const dewbugBin = resolveNativeBin(extension, session.workspaceFolder, config, config.dewbug, binName);
      try {
        await fs.access(dewbugBin);
      } catch {
        throw new Error(`Dew self-hosted debugger (dewbug) is missing: ${dewbugBin}. Install Dewdrop (https://dewdrop.sh/downloads) or build it with \`just dewbug\`.`);
      }
      return new vscode.DebugAdapterExecutable(dewbugBin, [], {
        cwd: config.cwd || session.workspaceFolder?.uri.fsPath || root,
      });
    },
  }));
  extension.subscriptions.push(vscode.debug.registerDebugAdapterTrackerFactory('dewdrop', {
    createDebugAdapterTracker(session) {
      return {
        onDidSendMessage(message) {
          if (message.event === 'stopped') {
            void taskView.stop(session);
          } else if (['continued', 'exited', 'terminated'].includes(message.event)) {
            taskView.clear();
          }
        },
      };
    },
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.debugProject', async (resourceUri) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: false });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder or .dew file to debug.');
      return;
    }
    await vscode.debug.startDebugging(folder, buildLaunchConfig(proj));
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.runProject', async (resourceUri) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: true });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder, .dew file, or .lean file to run.');
      return;
    }
    await runDewCliTask(extension, folder, proj, `Run ${proj.name}`, ['run', ...proj.sources], vscode.TaskGroup.Build);
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.runProjectRelease', async (resourceUri) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: true });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder, .dew file, or .lean file to run in release mode.');
      return;
    }
    await runDewCliTask(
      extension,
      folder,
      proj,
      `Run ${proj.name} (Release)`,
      ['run', '--opt=release', ...proj.sources],
      vscode.TaskGroup.Build,
    );
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.proveProject', async (resourceUri) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: true });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder, .dew file, or .lean file to verify proofs.');
      return;
    }
    await runDewCliTask(
      extension,
      folder,
      proj,
      `Prove ${proj.name}`,
      ['prove', ...proj.sources],
      vscode.TaskGroup.Test,
    );
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.proveProjectStrict', async (resourceUri) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: true });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder, .dew file, or .lean file to strictly verify proofs.');
      return;
    }
    await runDewCliTask(
      extension,
      folder,
      proj,
      `Prove ${proj.name} (--prove-strict)`,
      ['prove', '--prove-strict', ...proj.sources],
      vscode.TaskGroup.Test,
    );
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.buildProject', async (resourceUri) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: true });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder, .dew file, or .lean file to build.');
      return;
    }
    const ext = process.platform === 'win32' ? '.exe' : '';
    const outPath = path.join(proj.root, 'build', 'debug', `${proj.name}${ext}`);
    await fs.mkdir(path.dirname(outPath), { recursive: true });
    await runDewCliTask(
      extension,
      folder,
      proj,
      `Build ${proj.name}`,
      ['build', '-o', outPath, ...proj.sources],
      vscode.TaskGroup.Build,
    );
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.buildProjectWithProofs', async (resourceUri) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: true });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder, .dew file, or .lean file to build with proofs.');
      return;
    }
    const ext = process.platform === 'win32' ? '.exe' : '';
    const outPath = path.join(proj.root, 'build', 'proved', `${proj.name}${ext}`);
    await fs.mkdir(path.dirname(outPath), { recursive: true });
    await runDewCliTask(
      extension,
      folder,
      proj,
      `Build ${proj.name} (with Proofs)`,
      ['build', '--prove', '--no-optimize', '-o', outPath, ...proj.sources],
      vscode.TaskGroup.Build,
    );
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.buildProjectOptimizeWithProofs', async (resourceUri) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: true });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder, .dew file, or .lean file to build and optimize with proofs.');
      return;
    }
    const ext = process.platform === 'win32' ? '.exe' : '';
    const outPath = path.join(proj.root, 'build', 'release-proved', `${proj.name}${ext}`);
    await fs.mkdir(path.dirname(outPath), { recursive: true });
    await runDewCliTask(
      extension,
      folder,
      proj,
      `Build & Optimize ${proj.name} (with Proofs)`,
      ['build', '--prove', '--opt=release', '-o', outPath, ...proj.sources],
      vscode.TaskGroup.Build,
    );
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.buildProjectRelease', async (resourceUri) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: true });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder, .dew file, or .lean file to build in release mode.');
      return;
    }
    const ext = process.platform === 'win32' ? '.exe' : '';
    const outPath = path.join(proj.root, 'build', 'release', `${proj.name}${ext}`);
    await fs.mkdir(path.dirname(outPath), { recursive: true });
    await runDewCliTask(
      extension,
      folder,
      proj,
      `Build ${proj.name} (Release)`,
      ['build', '--opt=release', '-o', outPath, ...proj.sources],
      vscode.TaskGroup.Build,
    );
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.runTest', async (resourceUri, testName) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: false });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder or .dew file to run tests.');
      return;
    }
    const args = ['test'];
    if (typeof testName === 'string' && testName.length > 0) {
      args.push('-k', testName);
    }
    args.push(...proj.sources);
    const label = testName ? `Test ${testName}` : `Test ${proj.name}`;
    await runDewCliTask(extension, folder, proj, label, args, vscode.TaskGroup.Test);
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.runBench', async (resourceUri, benchName) => {
    const resolved = await resolveAndSaveTarget(resourceUri, { allowLean: false });
    if (resolved.cancelled) return;
    const { folder, proj } = resolved;
    if (!proj || proj.sources.length === 0) {
      warnMissingTarget(resolved, 'Open a Dew project folder or .dew file to run benchmarks.');
      return;
    }
    const args = ['bench'];
    if (typeof benchName === 'string' && benchName.length > 0) {
      args.push('-k', benchName);
    }
    args.push(...proj.sources);
    const label = benchName ? `Bench ${benchName}` : `Bench ${proj.name}`;
    await runDewCliTask(extension, folder, proj, label, args, vscode.TaskGroup.Test);
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.selectTask', async (taskId) => {
    const session = vscode.debug.activeDebugSession;
    if (!session || session.type !== 'dewdrop') {
      return;
    }
    try {
      const frame = await session.customRequest('dewdrop/selectTask', { taskId });
      if (frame?.source?.path) {
        const row = Math.max(0, (Number(frame.line) || 1) - 1);
        await vscode.window.showTextDocument(vscode.Uri.file(frame.source.path), {
          selection: new vscode.Range(row, 0, row, 0), preserveFocus: true,
        });
      }
    } catch (error) {
      vscode.window.showErrorMessage(error.message);
    }
  }));
}

module.exports = {
  activate,
  canonicalFileKey,
  discoverProject,
  resolveProjectContext,
  saveProjectFiles,
};
