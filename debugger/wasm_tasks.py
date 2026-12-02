"""Bounded logical task history for Dew's serial WASI lowering."""

from collections import deque
from dataclasses import dataclass
from pathlib import Path

from dew_debug_runtime import InspectionError
from wasm_debug import TASK_SOURCE


HISTORY_LIMIT = 128
LIVE_LIMIT = 1024


@dataclass(frozen=True)
class Site:
    number: int
    phase: int
    site: int
    source: str
    line: int
    column: int
    callee: str
    entry: list | None
    memory: list | None


@dataclass
class Task:
    id: str
    parent: str
    thread: int
    boundary: int
    site: Site
    state: str = "running"
    input: str | None = None
    result: str | None = None


class SerialTasks:
    def __init__(self, events):
        self.events = {event[0]: Site(*event) for event in events}
        self.clear()

    def clear(self):
        self.next_id = 1
        self.running = []
        self.completed = {}
        self.history = deque(maxlen=HISTORY_LIMIT)
        self.dropped = 0

    def joined(self, task):
        task.state = "joined"
        if len(self.history) == HISTORY_LIMIT:
            self.dropped += 1
        self.history.append(task)

    def event(self, number, frame, inspector):
        event = self.events[number]
        thread = frame.GetThread().GetThreadID()
        boundary = frame.GetCFA()
        owner = (thread, boundary, event.site)
        if event.phase == 1:
            if len(self.running) + len(self.completed) >= LIVE_LIMIT:
                raise InspectionError("Dew serial task inspection limit exceeded")
            if owner in self.completed:
                raise InspectionError("Dew serial task spawn reused an outstanding task site")
            parent = self.running[-1].id if self.running else "0"
            value = str(inspector.boundary_value(frame, event.memory)) if event.memory else None
            task = Task(str(self.next_id), parent, thread, boundary, event, input=value)
            self.next_id += 1
            self.running.append(task)
            return task
        if event.phase == 2:
            if not self.running:
                raise InspectionError("Dew serial task completion has no matching spawn")
            task = self.running[-1]
            if owner != (task.thread, task.boundary, task.site.site):
                raise InspectionError("Dew serial task completion has a different activation")
            self.running.pop()
            task.state = "completed"
            task.result = str(inspector.boundary_value(frame, event.memory)) if event.memory else None
            self.completed[owner] = task
            return task
        task = self.completed.pop(owner, None)
        if task is not None:
            self.joined(task)
        return task

    def spawn_site(self, frame, source_map):
        line = frame.GetLineEntry()
        file = line.GetFileSpec().fullpath
        if not file:
            return None
        for event in self.events.values():
            if (event.phase == 1 and event.entry is not None and event.line == line.GetLine() and
                    Path(source_map.local(event.source)) == Path(source_map.local(file))):
                return event
        return None

    def source_site(self, frame):
        line = frame.GetLineEntry()
        if line.GetFileSpec().fullpath == TASK_SOURCE:
            return self.events.get(line.GetLine())
        return None

    def frame(self, task, thread):
        previous = None
        for frame in thread:
            if frame.GetCFA() == task.boundary:
                if previous and previous.GetFunctionName() == task.site.callee:
                    return previous
                break
            previous = frame
        return None

    def snapshot(self, adapter):
        records = []
        for task in (*self.running, *self.completed.values(), *self.history):
            source = adapter.make_source(adapter.lldb.SBFileSpec(task.site.source))
            records.append({"id": task.id, "parentId": task.parent, "enclosingId": task.parent, "state": task.state,
                            "threadId": task.thread if task.state == "running" else None,
                            "input": task.input, "result": task.result, "source": source,
                            "line": adapter.out_line(task.site.line)})
        return {"tasks": records, "droppedHistory": str(self.dropped)}
