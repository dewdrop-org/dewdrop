const assert = require('node:assert/strict');
const { spawn, spawnSync } = require('node:child_process');
const { once } = require('node:events');
const fs = require('node:fs/promises');
const path = require('node:path');
const { setTimeout: delay } = require('node:timers/promises');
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

async function checkBuildCancellation(folder, config) {
  const root = path.join(folder.uri.fsPath, 'cancel build');
  const scripts = path.join(root, 'scripts');
  const marker = path.join(root, 'started');
  await fs.mkdir(scripts, { recursive: true });
  await fs.writeFile(path.join(scripts, 'build_debug.py'), [
    'from pathlib import Path', 'import os, time',
    'Path("started").write_text(str(os.getpid()))', 'time.sleep(12)', '',
  ].join('\n'));
  const launched = vscode.debug.startDebugging(folder, {
    ...config, name: 'Dew cancelled build', dewdropRoot: root,
    program: path.join(folder.uri.fsPath, 'cancelled'),
  });
  const signal = AbortSignal.timeout(eventTimeout);
  let pid;
  while (!pid) {
    await delay(25, undefined, { signal });
    pid = Number(await fs.readFile(marker, 'utf8').catch((error) => {
      if (error.code !== 'ENOENT') throw error;
      return '';
    }));
  }
  const task = vscode.tasks.taskExecutions.find(({ task }) =>
    task.source === 'dewdrop' && task.name === 'Build cancelled');
  assert.ok(task, 'the running build is a VS Code task');
  process.kill(pid, 0);
  task.terminate();
  assert.equal(await launched, false);
  const deadline = AbortSignal.timeout(5000);
  for (;;) {
    try {
      process.kill(pid, 0);
    } catch (error) {
      assert.equal(error.code, 'ESRCH');
      return;
    }
    await delay(25, undefined, { signal: deadline });
  }
}

async function checkWasmLaunch(folder, received, root, compiler, python, record) {
  const wasmtime = process.env.DEW_VSCODE_WASMTIME;
  if (!wasmtime) {
    return;
  }
  const source = vscode.Uri.file(path.join(root, 'fixtures/debug/p0/scalar.dew'));
  const breakpoint = new vscode.SourceBreakpoint(new vscode.Location(source, new vscode.Position(6, 0)));
  vscode.debug.addBreakpoints([breakpoint]);
  try {
    const arrival = waitFor('the Wasmtime source breakpoint', received.event, ({ message }) => message.event === 'stopped');
    assert.equal(await vscode.debug.startDebugging(folder, {
      name: 'Dew Wasmtime smoke test', type: 'dewdrop', request: 'launch', dewdropRoot: root,
      build: true, compiler, python, wasmtime, sources: [source.fsPath],
      program: path.join(folder.uri.fsPath, 'launch.wasm'),
    }), true);
    const { session, message } = await arrival;
    assert.equal(message.body.reason, 'breakpoint');
    const threadId = message.body.threadId;
    const getFrame = async () => (await session.customRequest('stackTrace', { threadId, levels: 1 })).stackFrames[0];
    const frame = await getFrame();
    assert.equal(vscode.Uri.file(frame.source.path).fsPath, source.fsPath);
    assert.equal(frame.line, 7);
    const stepping = waitFor('the Wasmtime next statement', received.event, ({ message }) => message.event === 'stopped');
    await session.customRequest('next', { threadId });
    assert.equal((await stepping).message.body.reason, 'step');
    const updated = await getFrame();
    assert.equal(updated.line, 8);
    const watch = await session.customRequest('evaluate', { frameId: updated.id, expression: 'original', context: 'watch' });
    assert.equal(watch.result, '7');
    const exited = waitFor('the Wasmtime exit code', received.event,
      ({ session: owner, message }) => owner.id === session.id && message.event === 'exited');
    const ended = waitFor('Wasmtime session termination', vscode.debug.onDidTerminateDebugSession,
      (value) => value.id === session.id);
    await session.customRequest('continue', { threadId });
    assert.equal((await exited).message.body.exitCode, 22);
    await ended;
    await record('Dew Wasmtime build, source breakpoint, step, watch, and exit passed');
  } finally {
    vscode.debug.removeBreakpoints([breakpoint]);
  }
}

async function smoke(record) {
  const root = process.env.DEW_VSCODE_REPO;
  const compiler = process.env.DEW_VSCODE_COMPILER;
  const python = process.env.DEW_VSCODE_PYTHON;
  const folder = vscode.workspace.workspaceFolders[0];
  const extension = vscode.extensions.getExtension('dewdrop.dewdrop-debug');
  await extension.activate();
  const badSource = path.join(folder.uri.fsPath, 'unresolved.dew');
  await fs.writeFile(badSource, 'extern fn missing() -> U32;\npub fn main() -> U32 { missing() }\n');
  const badBuild = waitFor('the unresolved build exit', vscode.tasks.onDidEndTaskProcess,
    (event) => event.execution.task.name === 'Build unresolved' && event.execution.task.source === 'dewdrop');
  const unresolved = {
    name: 'Dew unresolved build', type: 'dewdrop', request: 'launch', dewdropRoot: root,
    build: true, compiler, python, sources: [badSource], program: path.join(folder.uri.fsPath, 'unresolved'),
  };
  assert.equal(await vscode.debug.startDebugging(folder, unresolved), false);
  const { exitCode } = await badBuild;
  assert.equal(typeof exitCode, 'number');
  assert.notEqual(exitCode, 0);
  await record(`Dew failed link prevented launch (build exit ${exitCode})`);
  if (process.platform === 'win32') {
    await checkBuildCancellation(folder, unresolved);
    await record('Cancelling the Dew build stopped its process and prevented launch');
  }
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
    await record('Dew build, source breakpoint, exact watch, and launch exit passed');
    await checkWasmLaunch(folder, received, root, compiler, python, record);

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
      await record('Dew spawned task step, selection, and owned disconnect passed');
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
    const exited = once(attached, 'exit');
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
      await record('Dew mapped attach breakpoint and exact watch passed');
      const ended = waitFor('attach session termination', vscode.debug.onDidTerminateDebugSession,
        (value) => value.id === session.id);
      const resumed = Promise.race([
        once(attached.stdout, 'data', { signal: AbortSignal.timeout(eventTimeout) }),
        exited.then(([code, signal]) => {
          throw new Error(`Attached Dew process exited before the second host wait (status ${code}, signal ${signal})`);
        }),
      ]);
      const detached = Promise.all([ended, resumed]);
      detached.catch(() => {});
      let response;
      const disconnect = received.event(({ session: owner, message: reply }) => {
        if (owner.id === session.id && reply.type === 'response' && reply.command === 'disconnect') {
          response = reply;
        }
      });
      let nextReady;
      try {
        await vscode.debug.stopDebugging(session);
        [, [nextReady]] = await detached;
      } catch (error) {
        await record(`Dew attach disconnect response ${JSON.stringify(response ?? null)}`);
        if (process.platform === 'darwin') {
          const status = spawnSync('/bin/ps', ['-p', String(attached.pid), '-o', 'state='], {
            encoding: 'utf8', timeout: 2000,
          });
          await record(`Attached target state ${status.stdout?.trim() || 'unavailable'}`);
          const snapshot = spawnSync(python, ['-c',
            'import sys; from debugger.macos_process import process_state; print(process_state(int(sys.argv[1])))',
            String(attached.pid)], { cwd: root, encoding: 'utf8', timeout: 2000 });
          await record(`Attached target process record ${snapshot.stdout?.trim() || snapshot.stderr?.trim() || 'unavailable'}`);
        }
        throw error;
      } finally {
        disconnect.dispose();
      }
      assert.equal(nextReady.toString(), 'R');
      assert.equal(attached.exitCode, null);
      attached.stdin.end('x');
      assert.deepEqual(await Promise.race([exited, delay(eventTimeout, 'timed out waiting for attach target exit', { ref: false })]), [42, null]);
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
  const record = (message) => fs.appendFile(report, `${message}\n`);
  try {
    await smoke(record);
    await record('DEW VSCODE SMOKE PASSED');
  } catch (error) {
    await record(error.stack);
    throw error;
  }
};
