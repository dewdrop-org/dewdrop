const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const fs = require('node:fs/promises');
const path = require('node:path');
const vscode = require('vscode');

const eventTimeout = Number(process.env.DEW_VSCODE_EVENT_TIMEOUT || 20) * 1000;

function waitFor(label, register, predicate) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      subscription.dispose();
      reject(new Error(`Timed out waiting for ${label}`));
    }, eventTimeout);
    const subscription = register((value) => {
      if (predicate(value)) {
        clearTimeout(timer);
        subscription.dispose();
        resolve(value);
      }
    });
  });
}

async function smoke() {
  const root = process.env.DEW_VSCODE_REPO;
  const compiler = process.env.DEW_VSCODE_COMPILER;
  const python = process.env.DEW_VSCODE_PYTHON;
  const folder = vscode.workspace.workspaceFolders[0];
  const extension = vscode.extensions.getExtension('dewdrop.dewdrop-debug');
  await extension.activate();
  const received = new vscode.EventEmitter();
  const tracker = vscode.debug.registerDebugAdapterTrackerFactory('dewdrop', {
    createDebugAdapterTracker(session) {
      return { onDidSendMessage: (message) => received.fire({ session, message }) };
    },
  });
  const file = vscode.Uri.file(path.join(root, 'fixtures/debug/native/runtime_values.dew'));
  const document = await vscode.workspace.openTextDocument(file);
  assert.equal(document.languageId, 'dew');
  await vscode.window.showTextDocument(document);
  const breakpoint = new vscode.SourceBreakpoint(new vscode.Location(file, new vscode.Position(1, 0)));
  vscode.debug.addBreakpoints([breakpoint]);
  try {
    const arrival = waitFor('the launch breakpoint', received.event, ({ message }) => message.event === 'stopped');
    assert.equal(await vscode.debug.startDebugging(folder, {
      name: 'Dew launch smoke test', type: 'dewdrop', request: 'launch', dewdropRoot: root,
      build: true, compiler, python, sources: [file.fsPath], program: path.join(folder.uri.fsPath, 'launch'),
      runtimeInspection: true,
    }), true);
    const { session, message } = await arrival;
    assert.equal(message.body.reason, 'breakpoint');
    const { stackFrames: [frame] } = await session.customRequest('stackTrace', { threadId: message.body.threadId, levels: 1 });
    assert.equal(vscode.Uri.file(frame.source.path).fsPath, file.fsPath);
    assert.equal(frame.line, 2);
    const watch = await session.customRequest('evaluate', { frameId: frame.id, expression: 'data[1] + first', context: 'watch' });
    assert.equal(watch.result, '9223372036854775851');
    const ended = waitFor('launch session termination', vscode.debug.onDidTerminateDebugSession,
      (value) => value.id === session.id);
    await session.customRequest('continue', { threadId: message.body.threadId });
    await ended;

    const tasks = vscode.Uri.file(path.join(root, 'fixtures/debug/native/tasks.dew'));
    const taskBreakpoint = new vscode.SourceBreakpoint(new vscode.Location(tasks, new vscode.Position(16, 0)));
    vscode.debug.addBreakpoints([taskBreakpoint]);
    try {
      let taskStop = waitFor('the task spawn breakpoint', received.event, ({ message }) => message.event === 'stopped');
      assert.equal(await vscode.debug.startDebugging(folder, {
        name: 'Dew tasks smoke test', type: 'dewdrop', request: 'launch', dewdropRoot: root,
        build: true, compiler, python, sources: [tasks.fsPath], program: path.join(folder.uri.fsPath, 'tasks'),
        runtimeInspection: true, env: { DEW_TASK_WORKERS: '0' },
      }), true);
      const beforeSpawn = await taskStop;
      const threadId = beforeSpawn.message.body.threadId;
      const { stackFrames: [parent] } = await beforeSpawn.session.customRequest('stackTrace', { threadId, levels: 1 });
      const { targets: [child] } = await beforeSpawn.session.customRequest('stepInTargets', { frameId: parent.id });
      taskStop = waitFor('the child task stop', received.event, ({ message }) => message.event === 'stopped');
      await beforeSpawn.session.customRequest('stepIn', { threadId, targetId: child.id });
      assert.equal((await taskStop).message.body.description, 'spawned Dew task');
      const { tasks: [running] } = await beforeSpawn.session.customRequest('dewdrop/tasks');
      assert.equal(running.state, 'running');
      await vscode.commands.executeCommand('dewdrop.selectTask', running.id);
      assert.ok(vscode.window.visibleTextEditors.some((editor) => editor.document.uri.fsPath === tasks.fsPath &&
        editor.selection.active.line === 6));
      const endTask = waitFor('task session termination', vscode.debug.onDidTerminateDebugSession,
        (value) => value.id === beforeSpawn.session.id);
      await vscode.debug.stopDebugging(beforeSpawn.session);
      await endTask;
    } finally {
      vscode.debug.removeBreakpoints([taskBreakpoint]);
    }

    const program = process.env.DEW_VSCODE_ATTACH_PROGRAM;
    const attachFile = vscode.Uri.file(path.join(folder.uri.fsPath, 'moved sources', 'attach_wait.dew'));
    const attachBreakpoint = new vscode.SourceBreakpoint(new vscode.Location(attachFile, new vscode.Position(4, 0)));
    vscode.debug.addBreakpoints([attachBreakpoint]);
    const grant = 'import ctypes,os,sys; ctypes.CDLL(None).prctl(0x59616d61, ctypes.c_ulong(-1), 0, 0, 0); os.execv(sys.argv[1],[sys.argv[1]])';
    const command = process.platform === 'linux' ? [python, '-c', grant, program] : [program];
    const attached = spawn(command[0], command.slice(1), { stdio: ['pipe', 'pipe', 'ignore'] });
    try {
      const [ready] = await once(attached.stdout, 'data', { signal: AbortSignal.timeout(eventTimeout) });
      assert.equal(ready.toString(), 'R');
      const arrival = waitFor('the attach entry stop', received.event, ({ message }) => message.event === 'stopped');
      assert.equal(await vscode.debug.startDebugging(folder, {
        name: 'Dew attach smoke test', type: 'dewdrop', request: 'attach', program,
        processId: attached.pid, python, dewdropRoot: root, sourceMap: [['/dew-build/sources', 'moved sources']],
      }), true);
      const { session, message } = await arrival;
      assert.equal(message.body.reason, 'entry');
      const sourceStop = waitFor('the mapped attach breakpoint', received.event, ({ session: owner, message: event }) =>
        owner.id === session.id && event.event === 'stopped' && event.body.reason === 'breakpoint');
      await session.customRequest('continue', { threadId: message.body.threadId });
      attached.stdin.write('x');
      const stop = await sourceStop;
      const { stackFrames: [frame] } = await session.customRequest('stackTrace', {
        threadId: stop.message.body.threadId, levels: 1,
      });
      assert.equal(vscode.Uri.file(frame.source.path).fsPath, attachFile.fsPath);
      assert.equal(frame.line, 5);
      const watch = await session.customRequest('evaluate', { frameId: frame.id, expression: 'result', context: 'watch' });
      assert.equal(watch.result, '42');
      const ended = waitFor('attach session termination', vscode.debug.onDidTerminateDebugSession,
        (value) => value.id === session.id);
      const resumed = once(attached.stdout, 'data', { signal: AbortSignal.timeout(eventTimeout) });
      await vscode.debug.stopDebugging(session);
      await ended;
      const [nextReady] = await resumed;
      assert.equal(nextReady.toString(), 'R');
      assert.equal(attached.exitCode, null);
      const exit = once(attached, 'exit', { signal: AbortSignal.timeout(eventTimeout) });
      attached.stdin.end('x');
      assert.deepEqual(await exit, [42, null]);
    } finally {
      vscode.debug.removeBreakpoints([attachBreakpoint]);
      attached.kill();
    }
    console.log('DEW VSCODE SMOKE PASSED');
  } finally {
    vscode.debug.removeBreakpoints([breakpoint]);
    tracker.dispose();
    received.dispose();
  }
};

exports.run = async function run() {
  const report = process.env.DEW_VSCODE_REPORT;
  try {
    await smoke();
    await fs.writeFile(report, 'DEW VSCODE SMOKE PASSED\n');
  } catch (error) {
    await fs.writeFile(report, error.stack);
    throw error;
  }
};
