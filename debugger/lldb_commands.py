"""Read Dew source and checked values from stock LLDB's command line."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from debugger.evaluate import evaluate, text
from debugger.inspection import Inspector


def dew(debugger, command, execution, result, _):
    import lldb

    verb, _, argument = command.strip().partition(" ")
    try:
        if verb not in ("eval", "values", "tasks"):
            raise ValueError("usage: dew eval EXPR | dew values | dew tasks")
        process = execution.GetProcess()
        frame = execution.GetFrame()
        target = execution.GetTarget()
        if process.GetState() != lldb.eStateStopped or not all(thread.IsStopped() or thread.IsSuspended() for thread in process):
            raise ValueError("Dew inspection requires all native threads to stop")
        inspector = Inspector(lldb, target, target.GetExecutable().fullpath)
        inspector.start()
        inspector.reset(evaluation=verb == "eval")
        if verb == "eval":
            value = evaluate(argument, lambda name: inspector.resolve(frame, name))
            result.AppendMessage(f"({value.kind}) {text(value)}")
        elif verb == "values":
            for source in frame.GetVariables(True, True, False, True):
                try:
                    value = inspector.native(frame, source)
                    result.AppendMessage(f"({value.kind}) {source.GetName()} = {text(value)}")
                except (ValueError, OSError) as error:
                    result.AppendMessage(f"{source.GetName()} = <unavailable: {error}>")
        else:
            if inspector.runtime is None:
                raise ValueError("Dew task inspection requires an inspection build")
            active, history, dropped = inspector.runtime.tasks()
            status = {1: "queued", 2: "context transition", 3: "running", 4: "completed", 5: "joined"}
            for task in (*active, *history):
                result.AppendMessage(f"task {task.id}, parent {task.parent}, {status[task.status]}"
                                     + (f", thread {task.thread}" if task.status == 3 else ""))
            result.AppendMessage(f"{dropped} older joined task records dropped")
    except (ValueError, OSError, KeyError) as error:
        result.SetError(str(error))


def __lldb_init_module(debugger, _):
    debugger.HandleCommand(f"command script add -f {__name__}.dew dew")
