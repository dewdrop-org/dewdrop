"""Read-only checks called inside LLDB by check_native_runtime.py."""

from check_debug_probe import expect
from debug_runtime_layout import SYMBOL
from dew_debug_runtime import InspectionError, Runtime
from dew_debug_types import handle_type, read_type_tables
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from debugger.inspection import integer_argument
from native_image import debug_image


snapshots = {}


def inspection_error(action, expected):
    try:
        action()
    except InspectionError as error:
        expect(str(error), expected)
    else:
        raise AssertionError(f"inspection accepted an invalid value, expected {expected}")


def check_clone_returns(debugger, file_address):
    target = debugger.GetSelectedTarget()
    process = target.GetProcess()
    address = target.ResolveFileAddress(file_address)
    stop = target.BreakpointCreateBySBAddress(address)
    expect(stop.GetNumLocations(), 1)
    register = "rax" if target.GetTriple().startswith("x86_64") else "x0"
    seen = set()
    for _ in range(2):
        status = process.Continue()
        if status.Fail():
            raise AssertionError(f"clone return stops seen ({seen}): {status.GetCString()}")
        for thread in process:
            top = thread.GetFrameAtIndex(0)
            if top.GetPC() != address.GetLoadAddress(target):
                continue
            child = top.FindRegister(register).GetValueAsUnsigned() == 0
            expect(child, thread.GetThreadID() != process.GetProcessID())
            if child:
                expect(thread.GetNumFrames(), 1)
            else:
                expect(thread.GetFrameAtIndex(1).GetFunctionName(), "task_worker_start")
            seen.add(child)
        if seen == {False, True}:
            break
    expect(seen, {False, True})
    expect(target.BreakpointDelete(stop.GetID()), True)
    print("DEW RUNTIME CHECK PASSED clone-returns")


def check(debugger, mode):
    import lldb

    target = debugger.GetSelectedTarget()
    process = target.GetProcess()
    thread = process.GetSelectedThread()
    thread_id = thread.GetThreadID()

    def read_memory(address, count):
        status = lldb.SBError()
        data = process.ReadMemory(address, count, status)
        if status.Fail():
            raise OSError(status.GetCString())
        return data

    matches = target.FindSymbols(SYMBOL)
    expect(matches.GetSize(), 1)
    descriptor = matches.GetContextAtIndex(0).GetSymbol().GetStartAddress().GetLoadAddress(target)
    runtime = Runtime(read_memory, descriptor)
    image = Path(target.GetExecutable().fullpath)
    host, machine, layouts = debug_image(image.read_bytes())
    tables = read_type_tables(layouts)

    def frame(suffix):
        matches = [frame for frame in thread if (frame.GetFunctionName() or "").removeprefix("dw_") == suffix]
        expect(len(matches), 1)
        return matches[0]

    def context(frame):
        return runtime.context(thread_id, frame.GetCFA())

    def variable(frame, name):
        value = frame.FindVariable(name)
        if not value.IsValid():
            raise AssertionError(f"missing {name!r} in {frame.GetFunctionName()}")
        namespace, key = handle_type(value.GetTypeName().removeprefix("struct "))
        if host == "windows":
            value = value.GetChildMemberWithName("handle")
        return tables[namespace], key, value.GetValueAsUnsigned()

    def page(frame, name, start, count):
        return runtime.checked_page(context(frame), *variable(frame, name), start, count)

    if mode == "array-before":
        item = frame("inspect")
        owner = context(item)
        expect(owner, runtime.owner)
        expect(page(item, "data", 0, 2), (2, [42, 9223372036854775809]))
        layouts, key, reference = variable(item, "first")
        expect(runtime.value(owner, layouts, key, reference), 42)
        inspection_error(lambda: runtime.value(owner, layouts, key, 0), "null Dew checked reference")
        inspection_error(lambda: runtime.value(owner, layouts, key, reference ^ (1 << 40)), "stale Dew checked reference")
        inspection_error(lambda: page(item, "data", 2, 1), "Dew array page is out of bounds")
        _, _, view = variable(item, "data")
        snapshots["old_storage"] = runtime.slot(owner, (view >> 32) & 127).storage
    elif mode == "array-update":
        item = frame("inspect")
        inspection_error(lambda: page(item, "data", 0, 1), "Dew checked context update in progress")
    elif mode == "array-after":
        item = frame("inspect")
        owner = context(item)
        expect(page(item, "data", 140, 2), (142, [18446744073709551614] * 2))
        expect(runtime.value(owner, *variable(item, "first")), 42)
        _, _, view = variable(item, "data")
        if runtime.slot(owner, (view >> 32) & 127).storage == snapshots["old_storage"]:
            raise AssertionError("wide array backing storage did not move")
    elif mode == "nested-inline":
        leaf, branch, main = frame("leaf"), frame("branch"), frame("main")
        expect([page(item, "values", 0, 1) for item in (leaf, branch, main)],
               [(1, [30]), (1, [12]), (1, [100])])
        active, history, dropped = runtime.tasks()
        expect((len(active), history, dropped), (2, (), 0))
        outer, inner = active
        expect((outer.id, outer.parent, outer.enclosing, outer.thread, outer.status), (1, 0, 0, thread_id, 3))
        expect((inner.id, inner.parent, inner.enclosing, inner.thread, inner.status), (2, 1, 1, thread_id, 3))
        expect((outer.context, inner.context, runtime.owner), (context(branch), context(leaf), context(main)))
        expect(len({outer.context, inner.context, runtime.owner}), 3)
    elif mode == "task-history":
        active, history, dropped = runtime.tasks()
        expect((active, len(history), dropped), ((), 128, 136))
        expect([item.id for item in history], list(range(137, 265)))
        expect([(item.parent, item.result, item.status) for item in history[-2:]], [(0, 42, 5), (263, 30, 5)])
    elif mode == "task-announced":
        item = thread.GetFrameAtIndex(0)
        task_id = integer_argument(machine, item, 0)
        active, _, _ = runtime.tasks()
        task, = (record for record in active if record.id == task_id)
        expect((task.status, task.thread, task.context), (1, 0, 0))
        if "announced" in snapshots:
            expect(task.site, snapshots["announce_site"])
            if task_id <= snapshots["announced"]:
                raise AssertionError("the next spawn reused a debug task identity")
        snapshots["announced"] = task_id
        snapshots["announce_site"] = task.site
    elif mode == "task-entry":
        item = thread.GetFrameAtIndex(0)
        task_id = integer_argument(machine, item, 0)
        expect(task_id, snapshots["announced"])
        active, _, _ = runtime.tasks()
        task, = (record for record in active if record.id == task_id)
        expect((task.status, task.thread), (3, thread_id))
        expect(runtime.context(thread_id, item.GetCFA()), task.context)
    elif mode == "task-updating":
        inspection_error(runtime.tasks, "Dew task publication in progress")
    elif mode == "worker-create":
        expect(thread_id, process.GetProcessID())
        expect([thread.GetFrameAtIndex(index).GetFunctionName() for index in range(2)],
               ["ddf_clone", "task_worker_start"])
        expect(thread.GetFrameAtIndex(thread.GetNumFrames() - 1).GetFunctionName(), "_start")
    elif mode == "worker-frame":
        if thread_id == process.GetProcessID():
            raise AssertionError("the task rendezvous stopped in the command owner")
        item = frame("thread_probe")
        expect(page(item, "items", 299, 2), (301, [299, 300]))
        active, _, _ = runtime.tasks()
        current, = (record for record in active if record.thread == thread_id and record.status == 3)
        expect((current.input, current.parent, current.enclosing, current.context), (1, 0, 0, context(item)))
        if host == "linux":
            expect(thread.GetFrameAtIndex(thread.GetNumFrames() - 1).GetFunctionName(), "ddf_clone")
        elif host == "macos":
            frame("ddc_task_start")
    elif mode == "checked-failure":
        fault = thread.GetFrameAtIndex(0)
        expect(fault.GetPC(), runtime.fault)
        expect(integer_argument(machine, fault, 0) & 0xffffffff, 38)
        site = frame("checked_failure")
        expect(site.GetLineEntry().GetLine(), 3)
        expect(site.FindVariable("before").GetValueAsUnsigned(), 42)
        expect(site.FindVariable("input").GetValueAsUnsigned(), 41)
    elif mode == "commit-return":
        wrapper = thread.GetFrameAtIndex(0)
        expect(wrapper.GetFunctionName(), "dd_os_publish")
        expect(wrapper.GetCFA(), wrapper.GetSP())
        expect(frame("checked_commit_root").GetFrameID(), 1)
        expect(frame("main").GetLineEntry().GetLine(), 7)
    elif mode in ("publish-entry", "publish-prologue", "publish-return", "root-and-lease"):
        item = frame("main")
        owner = context(item)
        reference = variable(item, "item")
        if mode == "root-and-lease":
            expect(runtime.value(owner, *reference), {"half": 513, "wide": 18446744073709551614, "word": 42})
            lease = runtime.value(owner, *variable(item, "lease"))
            expect((lease["state"], lease["extent"]), ("leased", 65536))
            raw = runtime.bytes(lease["address"], 8)
            if raw == bytes(8):
                raise AssertionError("the published Dew code lease did not contain its stub bytes")
        else:
            wrapper = thread.GetFrameAtIndex(0)
            expect(wrapper.GetFunctionName(), "dd_os_publish")
            expect(item.GetLineEntry().GetLine(), 11)
            expect(wrapper.GetCFA() - wrapper.GetSP(), 16 if mode == "publish-prologue" else 0)
            inspection_error(lambda: runtime.value(owner, *reference), "Dew checked context update in progress")
    elif mode in ("bridge-entry", "bridge-prologue", "bridge-callback", "bridge-return"):
        names = ["dd_bridge", "dh_bridge_event", "main"]
        if mode == "bridge-callback":
            names.insert(0, "on_event")
            expect(frame("on_event").FindVariable("input").GetValueAsUnsigned(), 41)
        expect([(thread.GetFrameAtIndex(index).GetFunctionName() or "").removeprefix("dw_")
                for index in range(len(names))], names)
        expect(frame("main").FindVariable("incoming").GetValueAsUnsigned(), 41)
    else:
        raise AssertionError(f"unknown LLDB runtime check {mode!r}")
    print(f"DEW RUNTIME CHECK PASSED {mode}")
