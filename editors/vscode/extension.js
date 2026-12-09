const childProcess = require('node:child_process');
const fsSync = require('node:fs');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { promisify } = require('node:util');
const vscode = require('vscode');
const { activateLanguageClient } = require('./language-client');

const execFile = promisify(childProcess.execFile);

function resolveBundledWasm(extension, settingKey, fileName) {
  const cfg = vscode.workspace.getConfiguration('dewdrop');
  const configured = cfg.get(settingKey);
  const candidates = [
    configured && path.resolve(configured),
    path.join(extension.extensionPath, 'server', fileName),
    path.resolve(extension.extensionPath, '..', '..', 'build', 'language-service', fileName),
  ].filter(Boolean);
  for (const candidate of candidates) {
    if (fsSync.existsSync(candidate)) return candidate;
  }
  return null;
}

function isWasmDebuggerConfig(config) {
  const backend = config.debuggerBackend || process.env.DEWDROP_DEBUGGER_BACKEND;
  if (backend === 'wasm') return true;
  if (backend === 'python' || backend === 'dewbug') return false;
  return typeof config.program === 'string' && (config.program.endsWith('.wasm') || config.program.endsWith('.dew'));
}

const SKIP_PROJECT_DIRS = new Set(['.git', 'node_modules', 'build', '.dew', 'dist', 'dist-docs', '.astro']);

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
      if (ent.isFile() && (ent.name.endsWith('.dew') || ent.name.endsWith('.dw'))) {
        results.push(path.join(dir, ent.name));
      } else if (recursive && ent.isDirectory() && !SKIP_PROJECT_DIRS.has(ent.name)) {
        walk(path.join(dir, ent.name));
      }
    }
  };
  walk(rootDir);
  return results;
}

function discoverProjectForDebug(activeFile, workspaceDir) {
  const anchorDir = activeFile ? path.dirname(path.resolve(activeFile)) : (workspaceDir ? path.resolve(workspaceDir) : null);
  if (!anchorDir) return null;
  const resolvedActive = activeFile ? path.resolve(activeFile) : null;

  let cur = anchorDir;
  let packageRoot = null;
  while (true) {
    const sourcesTxt = path.join(cur, 'sources.txt');
    if (fsSync.existsSync(sourcesTxt)) {
      try {
        const listed = [];
        let includesActive = !resolvedActive || cur === anchorDir;
        for (const rawLine of fsSync.readFileSync(sourcesTxt, 'utf8').split(/\r?\n/)) {
          const entry = rawLine.trim();
          if (!entry || entry.startsWith('#')) continue;
          const full = path.resolve(cur, entry);
          if (full === resolvedActive) includesActive = true;
          if (fsSync.existsSync(full)) listed.push(full);
        }
        if (includesActive && listed.length > 0) {
          if (resolvedActive && !listed.includes(resolvedActive)) listed.push(resolvedActive);
          return { root: cur, name: path.basename(cur), sources: listed };
        }
      } catch {
        // ignore unreadable sources.txt
      }
    }
    if (!packageRoot && fsSync.existsSync(path.join(cur, 'dew.json'))) {
      packageRoot = cur;
    }
    const parent = path.dirname(cur);
    if (parent === cur) break;
    cur = parent;
  }

  if (packageRoot) {
    const srcDir = path.join(packageRoot, 'src');
    const sources = fsSync.existsSync(srcDir) && fsSync.statSync(srcDir).isDirectory()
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

  if (resolvedActive) {
    const siblings = collectDewFiles(anchorDir, false);
    const sources = siblings.length > 0 ? siblings : [resolvedActive];
    if (!sources.includes(resolvedActive)) sources.push(resolvedActive);
    return {
      root: workspaceDir ? path.resolve(workspaceDir) : anchorDir,
      name: path.basename(resolvedActive, path.extname(resolvedActive)),
      sources,
    };
  }

  const root = path.resolve(workspaceDir);
  const srcDir = path.join(root, 'src');
  const sources = fsSync.existsSync(srcDir) && fsSync.statSync(srcDir).isDirectory()
    ? collectDewFiles(srcDir, true)
    : collectDewFiles(root, false);
  return { root, name: path.basename(root), sources };
}

function buildLaunchConfig(extension, folder, proj) {
  const useNative = hasNativeDebuggerSetup(extension, folder);
  if (proj && proj.sources.length > 0) {
    if (useNative) {
      const ext = process.platform === 'win32' ? '.exe' : '';
      return {
        name: `Debug ${proj.name} (dewbug)`,
        type: 'dewdrop',
        request: 'launch',
        debuggerBackend: 'dewbug',
        build: true,
        sources: proj.sources,
        program: path.join(proj.root, 'build', 'debug', `${proj.name}${ext}`),
        cwd: proj.root,
        runtimeInspection: true,
        stopOnEntry: false,
      };
    }
    return {
      name: `Debug ${proj.name} (Wasm)`,
      type: 'dewdrop',
      request: 'launch',
      debuggerBackend: 'wasm',
      build: true,
      sources: proj.sources,
      program: path.join(proj.root, 'build', 'debug', `${proj.name}.wasm`),
      cwd: proj.root,
      stopOnEntry: true,
    };
  }
  if (useNative) {
    const ext = process.platform === 'win32' ? '.exe' : '';
    return {
      name: 'Debug Dew (dewbug)',
      type: 'dewdrop',
      request: 'launch',
      debuggerBackend: 'dewbug',
      build: true,
      sources: ['${file}'],
      program: `\${workspaceFolder}/build/debug/dewapp${ext}`,
      cwd: '${workspaceFolder}',
      runtimeInspection: true,
      stopOnEntry: false,
    };
  }
  return {
    name: 'Debug Dew (Wasm)',
    type: 'dewdrop',
    request: 'launch',
    debuggerBackend: 'wasm',
    build: true,
    sources: ['${file}'],
    program: '${workspaceFolder}/build/debug/dewapp.wasm',
    cwd: '${workspaceFolder}',
    stopOnEntry: true,
  };
}

function launchTemplate(extension, folder) {
  const editor = vscode.window.activeTextEditor;
  const activeFile = editor?.document.languageId === 'dew' ? editor.document.uri.fsPath : null;
  const workspaceDir = folder?.uri.fsPath || vscode.workspace.workspaceFolders?.[0]?.uri.fsPath || null;
  const proj = discoverProjectForDebug(activeFile, workspaceDir);
  return buildLaunchConfig(extension, folder, proj);
}

function checkout(extension, configuration) {
  return path.resolve(configuration.dewdropRoot || path.join(extension.extensionPath, '../..'));
}

function workspacePath(folder, value) {
  return path.resolve(folder?.uri.fsPath || process.cwd(), value);
}

function options(root) {
  const searchPath = [root, process.env.PYTHONPATH].filter(Boolean).join(path.delimiter);
  return { cwd: root, env: { ...process.env, PYTHONPATH: searchPath } };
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
  const root = checkout(extension, config || {});
  const installDir = defaultDewdropInstallDir();
  const candidates = [
    findOnPath(binName),
    path.join(installDir, binName),
    path.join(root, 'build', binName),
    path.join(root, binName),
  ].filter(Boolean);
  for (const cand of candidates) {
    if (fsSync.existsSync(cand)) return cand;
  }
  return path.join(root, 'build', binName);
}

function findExistingNativeBin(extension, folder, config, explicitPath, binName) {
  const resolved = resolveNativeBin(extension, folder, config, explicitPath, binName);
  return resolved && fsSync.existsSync(resolved) ? resolved : null;
}

function findNativeDewBin(extension, folder, config) {
  const names = process.platform === 'win32' ? ['dew.exe', 'dew.cmd'] : ['dew'];
  for (const name of names) {
    const found = findExistingNativeBin(extension, folder, config, null, name);
    if (found) return found;
  }
  return null;
}

function resolveCheckoutBuildDebug(extension, folder, config) {
  const cfg = config || {};
  const root = checkout(extension, cfg);
  const buildDebugScript = path.join(root, 'scripts', 'build_debug.py');
  if (!fsSync.existsSync(buildDebugScript)) return null;
  const compilerKind = cfg.compilerKind || 'dew';
  const compilerName = (compilerKind === 'bootstrap' ? 'dewdrop' : 'dewdrop-dew') +
    (process.platform === 'win32' ? '.exe' : '');
  const compiler = cfg.compiler ? workspacePath(folder, cfg.compiler) : path.join(root, 'build', compilerName);
  if (!fsSync.existsSync(compiler)) return null;
  return { root, buildDebugScript, compilerKind, compiler };
}

function hasNativeDebuggerSetup(extension, folder, config = {}) {
  const envBackend = process.env.DEWDROP_DEBUGGER_BACKEND;
  if (envBackend === 'wasm') return false;
  let host;
  try {
    ({ host } = nativePlatform());
  } catch {
    return false;
  }
  const dewbugName = host === 'windows' ? 'dewbug.exe' : 'dewbug';
  const dewbugBin = findExistingNativeBin(extension, folder, config, config.dewbug, dewbugName);
  if (!dewbugBin) return false;
  return Boolean(resolveCheckoutBuildDebug(extension, folder, config) || findNativeDewBin(extension, folder, config));
}

function buildCommand(extension, folder, configuration, platform, stagedDirectory) {
  const { host, arch } = platform;
  const program = workspacePath(folder, configuration.program);
  const wasm = program.endsWith('.wasm');
  const checkoutBuild = resolveCheckoutBuildDebug(extension, folder, configuration);
  if (!checkoutBuild) {
    const dewBin = findNativeDewBin(extension, folder, configuration);
    if (!dewBin) {
      throw new Error('Native Dew compiler (`dew`) not found. Install Dewdrop (https://dewdrop.sh/downloads) or build with `just self-host`.');
    }
    const args = ['build', '--opt=debug', '--debug-info=full', '-o', program];
    if (wasm) {
      args.push('-Dtarget=wasm32-wasi');
    }
    for (const source of configuration.sources) {
      args.push(workspacePath(folder, source));
    }
    return { python: dewBin, args, runtime: { cwd: folder?.uri.fsPath || process.cwd(), env: { ...process.env } } };
  }
  const { root, buildDebugScript, compilerKind, compiler } = checkoutBuild;
  if (wasm && (host !== 'linux' || arch !== 'x86_64')) {
    throw new Error('The Wasmtime debugger requires Linux x86-64.');
  }
  const output = stagedDirectory || (host === 'linux' ? program : `${program}.zip`);
  const args = [buildDebugScript, '--compiler', compiler,
    '--compiler-kind', compilerKind, '--platform', wasm ? 'wasm32-wasi' : `${host}-${arch}`, '--output', output,
    '--debug-runtime', wasm || configuration.runtimeInspection === false ? 'off' : 'inspect'];
  if (stagedDirectory) {
    args.push('--directory');
  } else if (host !== 'linux') {
    args.push('--bundle');
  }
  for (const source of configuration.sources) {
    args.push('--source', workspacePath(folder, source));
  }
  return { python: configuration.python || 'python3', args, runtime: options(root) };
}

function windowsBuildTerminal({ python, args, runtime }) {
  const output = new vscode.EventEmitter();
  const exited = new vscode.EventEmitter();
  let child;
  let cancelled = false;
  function write(text) {
    output.fire(text.replace(/\r?\n/g, '\r\n'));
  }
  function finish(code) {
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
        child = childProcess.spawn(python, args, { ...runtime, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
      } catch (error) {
        write(`Could not start the Dew build: ${error.message}\n`);
        finish(1);
        return;
      }
      child.stdout.setEncoding('utf8').on('data', write);
      child.stderr.setEncoding('utf8').on('data', write);
      child.once('error', (error) => write(`Could not start the Dew build: ${error.message}\n`));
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

function buildTask(extension, folder, configuration, name, stagedDirectory) {
  const platform = nativePlatform();
  const definition = { ...configuration, type: 'dewdrop' };
  let execution;
  if (platform.host === 'windows') {
    execution = new vscode.CustomExecution(async (resolved) =>
      windowsBuildTerminal(buildCommand(extension, folder, { ...definition, ...resolved }, platform, stagedDirectory)));
  } else {
    const { python, args, runtime } = buildCommand(extension, folder, configuration, platform, stagedDirectory);
    execution = new vscode.ProcessExecution(python, args, runtime);
  }
  const task = new vscode.Task(definition, folder || vscode.TaskScope.Workspace, name, 'dewdrop', execution, []);
  task.group = vscode.TaskGroup.Build;
  return task;
}

async function executeBuild(task) {
  let subscription;
  const completed = new Promise((resolve) => {
    subscription = vscode.tasks.onDidEndTaskProcess((event) => {
      if (event.execution.task.name === task.name && event.execution.task.source === task.source &&
          event.execution.task.definition.program === task.definition.program) {
        resolve(event.exitCode);
      }
    });
  });
  try {
    await vscode.tasks.executeTask(task);
    const code = await completed;
    if (code === undefined) {
      throw new Error('VS Code ended the Dew build task before it reported a process exit code. Check the task terminal.');
    }
    if (code !== 0) {
      throw new Error('Dew build failed. The build task terminal has the compiler and linker diagnostics.');
    }
  } finally {
    subscription.dispose();
  }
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
        this.records = update.tasks;
        this.dropped = update.droppedHistory;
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
      return item.id ? this.records.filter((record) => record.parentId === item.id) : [];
    }
    const ids = new Set(this.records.map((record) => record.id));
    const roots = this.records.filter((record) => !ids.has(record.parentId));
    if (this.dropped !== '0') {
      roots.push({ label: `${this.dropped} older joined tasks dropped` });
    }
    return roots;
  }

  getTreeItem(record) {
    if (!record.id) {
      return new vscode.TreeItem(record.label);
    }
    const expandable = this.records.some((child) => child.parentId === record.id);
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
  const stagedPrograms = new Map();
  async function removeStagedProgram(program) {
    const staging = stagedPrograms.get(program);
    if (staging) {
      stagedPrograms.delete(program);
      await fs.rm(staging, { recursive: true, force: true });
    }
  }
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
    resolveDebugConfiguration(folder, config) {
      if (!config.type && vscode.window.activeTextEditor?.document.languageId === 'dew') {
        return launchTemplate(extension, folder);
      }
      return config;
    },
    async resolveDebugConfigurationWithSubstitutedVariables(folder, config) {
      try {
        if (!config.program || config.program.endsWith('.o')) {
          throw new Error('Select the path to a linked Dew executable in the program setting.');
        }
        config.program = workspacePath(folder, config.program);
        if (typeof config.wasmtime === 'string' && /[\\/]/.test(config.wasmtime)) {
          config.wasmtime = workspacePath(folder, config.wasmtime);
        }
        if (config.sourceMap !== undefined) {
          if (!Array.isArray(config.sourceMap) || config.sourceMap.some((pair) =>
            !Array.isArray(pair) || pair.length !== 2 || pair.some((part) => typeof part !== 'string' || !part))) {
            throw new Error('Dew sourceMap requires pairs of source prefixes and local directories.');
          }
          config.sourceMap = config.sourceMap.map(([source, local]) => [source, workspacePath(folder, local)]);
        }
        if (config.request === 'attach') {
          if (config.program.endsWith('.wasm')) {
            throw new Error('Use a launch configuration for the Wasmtime debugger.');
          }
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
          if (!isWasmDebuggerConfig(config)) {
            const { host } = nativePlatform();
            const name = path.basename(config.program);
            const title = `Build ${name}`;
            const useCheckoutStaging = host !== 'linux' && Boolean(resolveCheckoutBuildDebug(extension, folder, config));
            if (!useCheckoutStaging) {
              await fs.mkdir(path.dirname(config.program), { recursive: true });
              await executeBuild(buildTask(extension, folder, config, title));
            } else {
              config.cwd ||= folder?.uri.fsPath || process.cwd();
              const staging = await fs.mkdtemp(path.join(os.tmpdir(), 'dewdrop-editor-'));
              const directory = path.join(staging, name);
              const filename = host === 'windows' && !name.toLowerCase().endsWith('.exe') ? `${name}.exe` : name;
              config.program = path.join(directory, filename);
              stagedPrograms.set(config.program, staging);
              await executeBuild(buildTask(extension, folder, config, title, directory));
            }
          }
        }
        if (!config.preLaunchTask && !(config.build && isWasmDebuggerConfig(config))) {
          await fs.access(config.program).catch(() => {
            throw new Error(`Dew executable is missing: ${config.program}`);
          });
        }
        return config;
      } catch (error) {
        await removeStagedProgram(config.program).catch(() => {});
        vscode.window.showErrorMessage(error.message);
        return undefined;
      }
    },
  }));
  extension.subscriptions.push(vscode.debug.registerDebugAdapterDescriptorFactory('dewdrop', {
    async createDebugAdapterDescriptor(session) {
      const config = session.configuration;
      const root = checkout(extension, config);
      const backend = config.debuggerBackend || process.env.DEWDROP_DEBUGGER_BACKEND || (isWasmDebuggerConfig(config) ? 'wasm' : 'dewbug');
      const isWasm = typeof config.program === 'string' && config.program.endsWith('.wasm');
      if (backend === 'wasm') {
        const dewbugAdapter = path.join(extension.extensionPath, 'server', 'dewbug-wasm.mjs');
        const dewbugWasm = resolveBundledWasm(extension, 'dewbugWasmPath', 'dewbug.mjs');
        const compilerWasm = resolveBundledWasm(extension, 'compilerWasmPath', 'dewdrop.wasm');
        if (!dewbugWasm) {
          await removeStagedProgram(config.program).catch(() => {});
          throw new Error('Dew Wasm debugger bundle (dewbug.mjs / dewbug.wasm) is missing. Build it with `just language-service`.');
        }
        return new vscode.DebugAdapterExecutable(process.execPath, [dewbugAdapter], {
          cwd: config.cwd || session.workspaceFolder?.uri.fsPath || root,
          env: {
            ...process.env,
            ELECTRON_RUN_AS_NODE: '1',
            DEWDROP_DEWBUG_WASM: dewbugWasm,
            ...(compilerWasm ? { DEWDROP_COMPILER_WASM: compilerWasm } : {}),
          },
        });
      }
      if (!isWasm && backend === 'dewbug') {
        const binName = process.platform === 'win32' ? 'dewbug.exe' : 'dewbug';
        const dewbugBin = resolveNativeBin(extension, session.workspaceFolder, config, config.dewbug, binName);
        try {
          await fs.access(dewbugBin);
        } catch {
          await removeStagedProgram(config.program).catch(() => {});
          throw new Error(`Dew self-hosted debugger (dewbug) is missing: ${dewbugBin}. Install Dewdrop (https://dewdrop.sh/downloads) or build it with \`just dewbug\`.`);
        }
        return new vscode.DebugAdapterExecutable(dewbugBin, [], {
          cwd: config.cwd || session.workspaceFolder?.uri.fsPath || root,
        });
      }
      const python = config.python || 'python3';
      const lldb = config.lldb || process.env.LLDB || 'lldb';
      const args = ['-m', 'debugger.adapter', '--lldb', lldb];
      const runtime = options(root);
      try {
        await fs.access(path.join(root, 'debugger', 'adapter.py'));
        await execFile(python, [...args, '--check-engine'], { ...runtime, timeout: 10000 });
      } catch (error) {
        await removeStagedProgram(config.program).catch(() => {});
        throw new Error(`Dew debugger needs its service and matching LLDB Python bindings. ${error.stderr?.trim() || error.message}`);
      }
      return new vscode.DebugAdapterExecutable(python, args, runtime);
    },
  }));
  extension.subscriptions.push(vscode.debug.onDidTerminateDebugSession((session) => {
    void removeStagedProgram(session.configuration.program).catch(() => {});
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
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.debugWasm', async (resourceUri) => {
    const editor = vscode.window.activeTextEditor;
    const activeFile = (resourceUri && resourceUri.fsPath && /\.(dew|dw)$/i.test(resourceUri.fsPath))
      ? resourceUri.fsPath
      : (editor && editor.document.languageId === 'dew' ? editor.document.uri.fsPath : null);
    const folder = (resourceUri && vscode.workspace.getWorkspaceFolder(resourceUri))
      || (editor && vscode.workspace.getWorkspaceFolder(editor.document.uri))
      || vscode.workspace.workspaceFolders?.[0];
    const workspaceDir = folder?.uri.fsPath || (activeFile ? path.dirname(activeFile) : null);
    const proj = discoverProjectForDebug(activeFile, workspaceDir);
    if (!proj || proj.sources.length === 0) {
      vscode.window.showWarningMessage('Open a Dew project folder or .dew file to debug.');
      return;
    }
    // Save any dirty Dew documents in the project before compiling
    const sourceSet = new Set(proj.sources.map((p) => path.resolve(p)));
    for (const doc of vscode.workspace.textDocuments) {
      if (doc.isDirty && doc.uri.scheme === 'file' && sourceSet.has(path.resolve(doc.uri.fsPath))) {
        await doc.save();
      }
    }
    await vscode.debug.startDebugging(folder, buildLaunchConfig(extension, folder, proj));
  }));
  extension.subscriptions.push(vscode.commands.registerCommand('dewdrop.selectTask', async (taskId) => {
    const session = vscode.debug.activeDebugSession;
    if (!session || session.type !== 'dewdrop') {
      return;
    }
    try {
      const frame = await session.customRequest('dewdrop/selectTask', { taskId });
      if (frame.source?.path) {
        const row = Math.max(0, frame.line - 1);
        await vscode.window.showTextDocument(vscode.Uri.file(frame.source.path), {
          selection: new vscode.Range(row, 0, row, 0), preserveFocus: true,
        });
      }
    } catch (error) {
      vscode.window.showErrorMessage(error.message);
    }
  }));
}

module.exports = { activate };
