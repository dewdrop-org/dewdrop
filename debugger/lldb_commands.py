"""Read Dew source and checked values from stock LLDB's command line."""

from pathlib import Path
import shlex
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from debugger.evaluate import evaluate, text
from debugger.inspection import Inspector
from debugger.wasmtime import WasmtimeInspector
from wasm_debug import FAULT_ROUTINE


wasm_session = None


def dew(debugger, command, execution, result, _):
    import lldb

    global wasm_session
    verb, _, argument = command.strip().partition(" ")
    try:
        process = execution.GetProcess()
        frame = execution.GetFrame()
        target = execution.GetTarget()
        if verb == "wasm":
            paths = shlex.split(argument)
            if len(paths) != 1 or process.IsValid():
                raise ValueError("before launching Wasmtime, use dew wasm LINKED_COMMAND")
            program = Path(paths[0]).resolve(strict=True)
            inspector = WasmtimeInspector(lldb, program, target.GetExecutable().fullpath)
            inspector.target = target
            wasm_session = (target, inspector)
            result.AppendMessage(f"Dew Wasmtime inspection configured for {program.name}")
            return
        if verb not in ("eval", "values", "tasks", "memories", "failure"):
            raise ValueError("usage: dew eval EXPR | dew values | dew tasks | dew wasm PATH | dew memories | dew failure")
        if process.GetState() != lldb.eStateStopped or not all(thread.IsStopped() or thread.IsSuspended() for thread in process):
            raise ValueError("Dew inspection requires all native threads to stop")
        wasm = wasm_session is not None and wasm_session[0] == target
        inspector = wasm_session[1] if wasm else Inspector(lldb, target, target.GetExecutable().fullpath)
        inspector.start()
        inspector.reset(evaluation=verb == "eval")
        if verb == "eval":
            value = evaluate(argument, lambda name: inspector.resolve(frame, name))
            result.AppendMessage(f"({value.kind}) {text(value)}")
        elif verb == "values":
            for source in frame.GetVariables(True, True, False, True):
                if wasm and source.GetName() == "__vmctx":
                    continue
                try:
                    value = inspector.native(frame, source)
                    result.AppendMessage(f"({value.kind}) {source.GetName()} = {text(value)}")
                except (ValueError, OSError) as error:
                    result.AppendMessage(f"{source.GetName()} = <unavailable: {error}>")
        elif verb == "memories" and wasm:
            for identity, namespace, name in inspector.memories(frame):
                _, length = inspector.memory_bounds(identity)
                result.AppendMessage(f"{identity.index} {namespace}:{name} {length} bytes")
        elif verb == "failure" and wasm:
            if frame.GetFunctionName() != FAULT_ROUTINE:
                raise ValueError("select Dew's Wasm checked-failure frame")
            reason = inspector.argument(frame, 0)
            messages = (ROOT / "runtime/checked/messages.txt").read_text(encoding="utf-8").splitlines()
            description = messages[reason] if reason < len(messages) else "unknown checked failure"
            result.AppendMessage(f"Dew checked failure {reason}: {description}")
        elif verb == "tasks":
            if inspector.runtime is None:
                raise ValueError("use Dew DAP for serial tasks" if wasm else "Dew task inspection requires an inspection build")
            active, history, dropped = inspector.runtime.tasks()
            status = {1: "queued", 2: "context transition", 3: "running", 4: "completed", 5: "joined"}
            for task in (*active, *history):
                result.AppendMessage(f"task {task.id}, parent {task.parent}, {status[task.status]}"
                                     + (f", thread {task.thread}" if task.status == 3 else ""))
            result.AppendMessage(f"{dropped} older joined task records dropped")
        else:
            raise ValueError("this command requires a configured Wasmtime session")
    except (ValueError, OSError, KeyError) as error:
        result.SetError(str(error))


def __lldb_init_module(debugger, _):
    debugger.HandleCommand(f"command script add -f {__name__}.dew dew")
