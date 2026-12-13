"""Carry Dew statement locations through the core Wasm command link."""

from dataclasses import dataclass, replace
from bisect import bisect_left
from collections import deque
from hashlib import sha256
import json
import re
import subprocess

from dew_debug_types import read_type_tables
from dwarf_elf import DebugRecords, Line, Section, Source, sleb, uleb
from link_wasm import HEADER, exports, import_limits_end, imports, read_name, replace_exports, root_exports, sections, value_type_end
from link_wasm import uleb as read_uleb


SOURCE_SECTION = "dew.debug.sources"
IMAGE_SECTION = "dew.debug.image"
TYPE_SECTION = "dew.debug.types"
SOURCE_VERSION = 1
VALUE_VERSION = 2
TASK_SOURCE_VERSION = 3
TASK_VALUE_VERSION = 4
LINK_EXPORT_PREFIX = "$dew.debug."
FAULT_EXPORT = LINK_EXPORT_PREFIX + "checked-fault"
FAULT_ROUTINE = "dd_debug_checked_fault"
FAULT_SOURCE = "<dew-runtime>/checked-failure"
FAULT_MEMORY = ("checked.host", "debug-state")
TASK_SOURCE = "<dew-runtime>/serial-tasks"
BODY_LINE = re.compile(r"^\s+([a-f0-9]+): +(?:[0-9a-f]{2} +)+\| (.*)$")


@dataclass(frozen=True)
class Routine:
    index: int
    name: str
    file: int
    line: int
    rows: tuple[Line, ...]
    bindings: tuple["Binding", ...] = ()
    tasks: tuple["TaskEvent", ...] = ()


@dataclass(frozen=True)
class Statement(Line):
    active: tuple[int, ...] = ()
    task_home: int = 0


@dataclass(frozen=True)
class TaskEvent:
    pc: int
    phase: int
    site: int
    file: int
    line: int
    column: int
    callee: str
    home: int


@dataclass(frozen=True)
class Binding:
    name: str
    type_name: str
    local: int
    wasm_type: int
    width: int
    encoding: int
    file: int
    line: int
    parameter: bool
    layout: int = 0


@dataclass(frozen=True)
class Body:
    start: int
    first: int
    end: int


def custom_section(name, payload):
    name = name.encode("utf-8")
    data = uleb(len(name)) + name + payload
    return b"\0" + uleb(len(data)) + data


def source_model(module):
    """Read source locations relative to unlinked function bodies."""
    model = None
    for kind, section in sections(module):
        if kind != 0:
            continue
        name, start = read_name(section, 0)
        if name != SOURCE_SECTION:
            continue
        if model is not None:
            raise ValueError("duplicate Dew Wasm source section")
        model = section[start:]
    if model is None:
        return None
    if len(model) > 16 * 1024 * 1024:
        raise ValueError("Dew Wasm source model exceeds its size limit")

    version, at = read_uleb(model, 0)
    if version not in (SOURCE_VERSION, VALUE_VERSION, TASK_SOURCE_VERSION, TASK_VALUE_VERSION):
        raise ValueError("unrecognized Dew Wasm source model version")
    full = version in (VALUE_VERSION, TASK_VALUE_VERSION)
    type_model = DebugRecords(model, layout_stream=True)
    source_count, at = read_uleb(model, at)
    if source_count > len(model) - at:
        raise ValueError("invalid Dew Wasm source count")
    sources = []
    for _ in range(source_count):
        path, at = read_name(model, at)
        if not path or "\0" in path or at + 8 > len(model):
            raise ValueError("invalid Dew Wasm source identity")
        sources.append(Source(path, int.from_bytes(model[at:at + 8], "little")))
        at += 8
    count, at = read_uleb(model, at)
    if count > len(model) - at:
        raise ValueError("invalid Dew Wasm routine count")
    routines = []
    previous = -1
    for _ in range(count):
        index, at = read_uleb(model, at)
        name, at = read_name(model, at)
        file, at = read_uleb(model, at)
        line, at = read_uleb(model, at)
        if index <= previous or file >= len(sources) or line == 0 or not name or "\0" in name:
            raise ValueError("invalid Dew Wasm routine identity")
        previous = index
        bindings = []
        if full:
            binding_count, at = read_uleb(model, at)
            if binding_count > len(model) - at:
                raise ValueError("invalid Dew Wasm binding count")
            for _ in range(binding_count):
                binding, at = read_name(model, at)
                type_name, at = read_name(model, at)
                local, at = read_uleb(model, at)
                wasm_type, at = read_uleb(model, at)
                width, at = read_uleb(model, at)
                encoding, at = read_uleb(model, at)
                binding_file, at = read_uleb(model, at)
                binding_line, at = read_uleb(model, at)
                parameter, at = read_uleb(model, at)
                layout = 0
                if version >= TASK_SOURCE_VERSION:
                    layout, at = read_uleb(model, at)
                if (not binding or not type_name or "\0" in binding or "\0" in type_name or
                        wasm_type not in VALUE_GLOBALS or width not in (1, 2, 4, 8, 16) or
                        encoding > 256 or bool(layout) != (encoding == 256) or
                        binding_file >= len(sources) or binding_line == 0 or parameter > 1):
                    raise ValueError("invalid Dew Wasm local binding")
                if layout:
                    type_name = f"DewHandle_{type_model.layout_namespace}_{layout}"
                bindings.append(Binding(binding, type_name, local, wasm_type, width, encoding,
                                        binding_file, binding_line, bool(parameter), layout))
        row_count, at = read_uleb(model, at)
        if row_count > len(model) - at:
            raise ValueError("invalid Dew Wasm statement count")
        rows = []
        for _ in range(row_count):
            pc, at = read_uleb(model, at)
            row_file, at = read_uleb(model, at)
            row, at = read_uleb(model, at)
            column, at = read_uleb(model, at)
            if row_file >= len(sources) or row == 0 or column == 0 or (rows and pc < rows[-1].pc):
                raise ValueError("invalid Dew Wasm statement location")
            active = []
            if full:
                active_count, at = read_uleb(model, at)
                if active_count > len(bindings) or active_count > len(model) - at:
                    raise ValueError("invalid live Dew Wasm binding count")
                for _ in range(active_count):
                    binding, at = read_uleb(model, at)
                    if binding >= len(bindings) or (active and binding <= active[-1]):
                        raise ValueError("invalid live Dew Wasm binding")
                    active.append(binding)
            rows.append(Statement(pc, row_file, row, column, active=tuple(active)))
        tasks = []
        if version >= TASK_SOURCE_VERSION:
            task_count, at = read_uleb(model, at)
            if task_count > len(model) - at:
                raise ValueError("invalid Dew Wasm serial task count")
            for _ in range(task_count):
                pc, at = read_uleb(model, at)
                phase, at = read_uleb(model, at)
                site, at = read_uleb(model, at)
                task_file, at = read_uleb(model, at)
                task_line, at = read_uleb(model, at)
                column, at = read_uleb(model, at)
                callee, at = read_name(model, at)
                home, at = read_uleb(model, at)
                if (phase not in (1, 2, 3) or site == 0 or task_file >= len(sources) or not task_line or
                        not column or bool(callee) != (phase == 1) or (tasks and tasks[-1].pc > pc) or
                        (phase == 3 and home != 0)):
                    raise ValueError("invalid Dew Wasm serial task location")
                tasks.append(TaskEvent(pc, phase, site, task_file, task_line, column, callee, home))
            type_model.offset = at
            while (record := type_model.byte()) == 8:
                type_model.layout()
            if record != 0:
                raise ValueError("invalid Dew Wasm layout record")
            at = type_model.offset
        routines.append(Routine(index, name, file, line, tuple(rows), tuple(bindings), tuple(tasks)))
    if at != len(model):
        raise ValueError("trailing bytes in Dew Wasm source model")
    encoded = type_model.layout_section(())
    if any(binding.layout not in type_model.layouts for routine in routines for binding in routine.bindings if binding.layout):
        raise ValueError("Dew Wasm value is missing its checked layout")
    return tuple(sources), tuple(routines), bytes(encoded.data) if encoded else b""


def code_bodies(module):
    """Return the Code payload's file offset and the boundaries of its bodies."""
    cursor = len(HEADER)
    if not module.startswith(HEADER):
        raise ValueError("expected a core Wasm module")
    for kind, data in sections(module):
        _, start = read_uleb(module, cursor + 1)
        cursor = start + len(data)
        if kind != 10:
            continue
        count, at = read_uleb(data, 0)
        if count > len(data) - at:
            raise ValueError("invalid Wasm function body count")
        bodies = []
        for _ in range(count):
            size, body = read_uleb(data, at)
            at = body + size
            if not size or at > len(data) or data[at - 1] != 0x0b:
                raise ValueError("invalid Wasm function body extent")
            groups, first = read_uleb(data, body)
            if groups > at - first:
                raise ValueError("invalid Wasm local group count")
            for _ in range(groups):
                _, first = read_uleb(data, first)
                first = value_type_end(data, first)
                if first >= at:
                    raise ValueError("invalid Wasm local declarations")
            bodies.append(Body(body, first, at))
        if at != len(data):
            raise ValueError("trailing bytes in Wasm Code section")
        return start, data, tuple(bodies)
    raise ValueError("missing Wasm Code section")


def instruction_boundaries(path, executable, code_start):
    """Translate WABT's decoded instruction boundaries into Code offsets."""
    result = subprocess.run((executable, "-d", path), check=True, capture_output=True, text=True)
    return {int(match[1], 16) - code_start: match[2] for line in result.stdout.splitlines()
            if (match := BODY_LINE.fullmatch(line)) and not match[2].startswith("local[")}


def append_vector(data, entries, count):
    existing, at = read_uleb(data, 0)
    return uleb(existing + count) + data[at:] + entries


def export_entry(name, kind, index):
    raw = name.encode("utf-8")
    return uleb(len(raw)) + raw + bytes((kind,)) + uleb(index)


def module_exports(module):
    return {name: (kind, index) for section, data in sections(module) if section == 7
            for name, kind, index in exports(data)}


def defined_memories(module):
    return next((read_uleb(data, 0)[0] for section, data in sections(module) if section == 5), 0)


def check_memory_types(module):
    for kind, payload in sections(module):
        if kind != 5:
            continue
        count, at = read_uleb(payload, 0)
        for _ in range(count):
            flags, _ = read_uleb(payload, at)
            if flags not in (0, 1):
                raise ValueError("debuggable Wasm memories must be unshared 32-bit linear memories")
            at = import_limits_end(payload, at)
        if at != len(payload):
            raise ValueError("invalid Wasm memory section extent")


def image_fingerprint(module):
    # Includes instructions, indices, limits, imports and initializers. Ignore
    # custom sections so adding or separating debug metadata keeps this identity.
    digest = sha256(HEADER)
    for kind, payload in sections(module):
        if kind:
            digest.update(bytes((kind,)) + uleb(len(payload)))
            digest.update(payload)
    return digest.hexdigest()


def image_model(module):
    models = []
    for kind, section in sections(module):
        if kind == 0:
            name, pos = read_name(section, 0)
            if name == IMAGE_SECTION:
                if len(section) - pos > 1024 * 1024:
                    raise ValueError("Dew Wasm debug image is too large")
                try:
                    models.append(json.loads(section[pos:].decode("utf-8")))
                except (ValueError, UnicodeError, RecursionError) as error:
                    raise ValueError("invalid Dew Wasm debug image JSON") from error
    if len(models) != 1 or not isinstance(models[0], dict):
        raise ValueError("expected one Dew Wasm debug image from the final WASI link")
    check_memory_types(module)
    model = models[0]
    memories = model.get("memories")
    if (model.get("version") != 1 or model.get("image") != image_fingerprint(module) or
            any(kind == 2 for _, _, kind in imports(module)) or not isinstance(memories, list) or
            not 1 <= len(memories) == defined_memories(module) <= 1024 or any(
                not isinstance(item, list) or len(item) != 2 or not all(isinstance(part, str) and part for part in item)
                for item in memories) or len({tuple(item) for item in memories}) != len(memories)):
        raise ValueError("Dew Wasm debug image does not match the linked command")
    tasks = model.get("tasks", [])
    if not isinstance(tasks, list) or any(
            not isinstance(event, list) or len(event) != 9 or
            any(type(event[i]) is not int or not 0 < event[i] < 1 << 31 for i in (0, 1, 2, 4, 5)) or
            event[1] not in (1, 2, 3) or not isinstance(event[3], str) or not event[3] or
            not isinstance(event[6], str) or (event[7] is not None and (
                not isinstance(event[7], list) or len(event[7]) != 2 or not isinstance(event[7][0], str) or
                type(event[7][1]) is not int or not 0 < event[7][1] < 1 << 31)) or
            (event[8] is not None and event[8] not in memories) for event in tasks):
        raise ValueError("invalid linked Dew Wasm task metadata")
    if [event[0] for event in tasks] != sorted({event[0] for event in tasks}):
        raise ValueError("duplicate or unordered linked Dew Wasm task locations")
    roots = model.get("roots", [])
    if not isinstance(roots, list) or any(not isinstance(name, str) or ["app", name] not in memories for name in roots):
        raise ValueError("invalid linked Dew root memory identities")
    return model


def image_types(module):
    found = [payload[at:] for kind, payload in sections(module) if kind == 0
             for name, at in (read_name(payload, 0),) if name == TYPE_SECTION]
    if len(found) > 1:
        raise ValueError("duplicate Dew Wasm type tables")
    return read_type_tables(found[0]) if found else {}


def function_alias(prefix, routine):
    return prefix + str(routine.index)


def global_count(module):
    imported = sum(kind == 3 for _, _, kind in imports(module))
    return imported + next((read_uleb(data, 0)[0] for kind, data in sections(module) if kind == 6), 0)


VALUE_GLOBALS = {
    0x7f: b"\x41\x00",
    0x7e: b"\x42\x00",
    0x7d: b"\x43" + bytes(4),
    0x7c: b"\x44" + bytes(8),
    0x7b: b"\xfd\x0c" + bytes(16),
}


def value_alias(prefix, wasm_type):
    return f"{prefix}value.{wasm_type}"


def instrument(module, routines, decoded, prefix):
    """Write source IDs to a debug-only global and retain its identity through linking."""
    _, code, bodies = code_bodies(module)
    functions = [(library, name) for library, name, kind in imports(module) if kind == 0]
    imported = len(functions)
    trap_calls = {f"call {index}" for index, (library, name) in enumerate(functions)
                  if library == "rt" and name == "numeric_trap"}
    marker_index = global_count(module)
    marker_write = b"\x24" + uleb(marker_index)
    value_types = sorted({binding.wasm_type for routine in routines for binding in routine.bindings})
    value_globals = {ty: marker_index + ordinal for ordinal, ty in enumerate(value_types, 1)}
    debug_writes = {ty: b"\x24" + uleb(index) for ty, index in value_globals.items()}
    numbered = {}
    body_code = {}
    instructions = sorted(decoded)
    aliases = bytearray(export_entry(prefix + "statement", 3, marker_index))
    has_task_memory = any(row.task_home for routine in routines for row in routine.rows)
    task_memory = sum(kind == 2 for _, _, kind in imports(module)) + defined_memories(module)
    if has_task_memory:
        aliases.extend(export_entry(prefix + "task-state", 2, task_memory))
    for ty, index in value_globals.items():
        aliases.extend(export_entry(value_alias(prefix, ty), 3, index))
    for routine in routines:
        local = routine.index - imported
        if not 0 <= local < len(bodies):
            raise ValueError("Dew Wasm debug model names an undefined routine")
        body = bodies[local]
        rewritten = bytearray()
        edits = {}
        for row_index, line in enumerate(routine.rows):
            point = body.start + line.pc
            if not body.first <= point < body.end or point not in decoded:
                raise ValueError("Dew Wasm source row does not name an instruction boundary")
            number = len(numbered) + 1
            if number >= 1 << 31:
                raise ValueError("too many Dew Wasm source rows")
            numbered[number] = (routine.index, line)
            at = edits.setdefault(point, bytearray())
            if line.task_home:
                # i32.store with explicit memory index and natural alignment.
                at.extend(b"\x41\x00\x20" + uleb(line.task_home - 1) + b"\x36\x42" + uleb(task_memory) + b"\x00")
            at.extend(b"\x41" + sleb(number) + marker_write)
            writes = bytearray()
            for binding_index in line.active:
                binding = routine.bindings[binding_index]
                writes.extend(b"\x20" + uleb(binding.local) + debug_writes[binding.wasm_type])
            at.extend(writes)
            if not writes:
                continue
            end = body.start + routine.rows[row_index + 1].pc if row_index + 1 < len(routine.rows) else body.end
            for instruction in range(bisect_left(instructions, point), bisect_left(instructions, end)):
                operation = " ".join(decoded[instructions[instruction]].split()[:2])
                if operation in trap_calls and instruction + 1 < len(instructions) and instructions[instruction + 1] < body.end:
                    # Keep the values live at the call site of the checked
                    # failure, including when the following code is unreachable.
                    edits.setdefault(instructions[instruction + 1], bytearray()).extend(writes)
        start = body.start
        for point, patch in sorted(edits.items()):
            rewritten.extend(code[start:point])
            rewritten.extend(patch)
            start = point
        rewritten.extend(code[start:body.end])
        body_code[local] = rewritten
        aliases.extend(export_entry(function_alias(prefix, routine), 0, routine.index))

    result = bytearray(HEADER)
    globals_to_add = bytearray(b"\x7f\x01\x41\x00\x0b")  # mutable i32 source marker
    for ty in value_types:
        globals_to_add.extend(bytes((ty, 1)) + VALUE_GLOBALS[ty] + b"\x0b")
    added_count = 1 + len(value_types)
    global_added = False
    memory_added = not has_task_memory
    for kind, data in sections(module):
        if not memory_added and kind in (5, 6, 7):
            memory = b"\x01\x01\x01"  # one page, fixed maximum
            if kind == 5:
                data = append_vector(data, memory, 1)
            else:
                payload = b"\x01" + memory
                result.extend(b"\x05" + uleb(len(payload)) + payload)
            memory_added = True
        if kind == 6:
            data = append_vector(data, globals_to_add, added_count)
            global_added = True
        elif kind == 7:
            if not global_added:
                globals_section = uleb(added_count) + globals_to_add
                result.extend(b"\x06" + uleb(len(globals_section)) + globals_section)
            if any(name.startswith(LINK_EXPORT_PREFIX) for name, _, _ in exports(data)):
                raise ValueError("reserved Dew Wasm debug export prefix")
            data = append_vector(data, aliases, len(routines) + added_count + has_task_memory)
        elif kind == 10:
            data = bytearray(uleb(len(bodies)))
            for index, body in enumerate(bodies):
                encoded = body_code.get(index, code[body.start:body.end])
                data.extend(uleb(len(encoded)))
                data.extend(encoded)
        elif kind == 0 and read_name(data, 0)[0] == SOURCE_SECTION:
            continue
        result.extend(bytes((kind,)) + uleb(len(data)) + data)
    return bytes(result), numbered


def final_routines(module, routines, numbered, decoded, prefix):
    """Resolve verified marker writes and their enclosing final functions."""
    _, _, bodies = code_bodies(module)
    imported = sum(kind == 0 for _, _, kind in imports(module))
    final = {(name, entity): index for kind, data in sections(module) if kind == 7
             for name, entity, index in exports(data)}
    marker = final.get((prefix + "statement", 3))
    if marker is None or marker >= global_count(module):
        raise ValueError("linked Wasm command lost its Dew debug marker")
    value_types = {binding.wasm_type for routine in routines for binding in routine.bindings}
    value_globals = {ty: final.get((value_alias(prefix, ty), 3)) for ty in value_types}
    if any(index is None or index == marker or index >= global_count(module) for index in value_globals.values()):
        raise ValueError("linked Wasm command lost a Dew debug value home")
    task_memory = final.get((prefix + "task-state", 2))
    source_routines = {routine.index: routine for routine in routines}
    final_indices = {}
    for routine in routines:
        index = final.get((function_alias(prefix, routine), 0))
        if index is None or index in final_indices or not imported <= index < imported + len(bodies):
            raise ValueError("linked Wasm command lost a unique Dew routine identity")
        final_indices[index] = routine.index

    seen = set()
    finalized = []
    pairs = iter(sorted(decoded.items()))
    pending = next(pairs, None)
    for local, body in enumerate(bodies):
        index = local + imported
        rows = []
        local_indices = {}
        recent = deque(maxlen=4)
        while pending is not None and pending[0] < body.end:
            at, operation = pending
            pending = next(pairs, None)
            if at < body.first:
                continue
            if operation.split()[:2] == ["global.set", str(marker)]:
                words = recent[-1].split() if recent else []
                if len(words) != 2 or words[0] != "i32.const" or not words[1].isdecimal():
                    raise ValueError("invalid final Dew Wasm marker operand")
                number = int(words[1])
                expected = numbered.get(number)
                if expected is None or number in seen or expected[0] != final_indices.get(index):
                    raise ValueError("linked Wasm command moved or duplicated a Dew source marker")
                seen.add(number)
                row = replace(expected[1], pc=at)
                if row.task_home and (task_memory is None or len(recent) != 4 or
                                      recent[0].strip() != "i32.const 0" or
                                      not recent[1].lstrip().startswith("local.get ") or
                                      recent[2].strip() != f"i32.store 2 {task_memory} 0"):
                    raise ValueError("linked Wasm task marker lost its boundary value memory")
                routine = source_routines[expected[0]]
                for binding_index in row.active:
                    binding = routine.bindings[binding_index]
                    if pending is None or pending[0] >= body.end or not pending[1].lstrip().startswith("local.get "):
                        raise ValueError(f"linked Dew Wasm binding {binding.name!r} in {routine.name!r} "
                                         f"at marker {number} has no local update ({pending})")
                    words = pending[1].split()
                    if not words[1].isdecimal():
                        raise ValueError("invalid final Dew Wasm local index")
                    local_index = int(words[1])
                    if local_indices.setdefault(binding_index, local_index) != local_index:
                        raise ValueError("linked Dew Wasm binding changed local identity")
                    pending = next(pairs, None)
                    if (pending is None or pending[0] >= body.end or
                            pending[1].split()[:2] != ["global.set", str(value_globals[binding.wasm_type])]):
                        raise ValueError("linked Dew Wasm local does not match its debug value home")
                    pending = next(pairs, None)
                rows.append(row)
            recent.append(operation)
        if index in final_indices:
            routine = source_routines[final_indices[index]]
            bindings = tuple(replace(binding, local=local_indices.get(slot, binding.local))
                             for slot, binding in enumerate(routine.bindings))
            finalized.append((replace(routine, index=index, rows=tuple(rows), bindings=bindings), body))
    if seen != numbered.keys():
        raise ValueError("linked Wasm command lost a Dew source marker")
    return tuple(finalized)


def fault_routine(module, exposed, decoded, file, memory):
    _, _, bodies = code_bodies(module)
    imports_count = sum(kind == 0 for _, _, kind in imports(module))
    kind, index = exposed.get(FAULT_EXPORT, (-1, -1))
    local = index - imports_count
    if kind != 0 or not 0 <= local < len(bodies):
        raise ValueError("linked Wasm command lost its checked-failure hook")
    body = bodies[local]
    instructions = [(at, operation) for at, operation in decoded.items() if body.first <= at < body.end]
    if (len(instructions) != 6 or instructions[0][1] != "i32.const 0" or instructions[1][1] != "local.get 0" or
            instructions[2][1] != f"i32.store 2 {memory} 0" or instructions[3][1] != "i32.const 1" or
            not instructions[4][1].startswith("global.set ") or instructions[5][1] != "end"):
        raise ValueError("linked Wasm checked-failure hook lost its reason binding")
    statement = Statement(instructions[4][0], file, 1, 1)
    return Routine(index, FAULT_ROUTINE, file, 1, (statement,)), body


def serial_task_rows(sources, routines, number_offset, site_offset, task_memory):
    first = {routine.name: routine.rows[0] for routine in routines if routine.rows}
    events = []
    result = []
    sites = {}
    for routine in routines:
        rows = [(row.pc, 1, row) for row in routine.rows]
        for event in routine.tasks:
            entry = first.get(event.callee)
            key = routine.index, event.site
            site = sites.setdefault(key, site_offset + len(sites) + 1)
            number = number_offset + len(events) + 1
            events.append([number, event.phase, site, sources[event.file].path, event.line, event.column,
                           event.callee, [sources[entry.file].path, entry.line] if entry else None,
                           task_memory if event.home else None])
            rows.append((event.pc, 0 if event.phase == 2 else 2,
                         Statement(event.pc, len(sources), number, 1, task_home=event.home)))
        active = ()
        statements = []
        for _, order, row in sorted(rows, key=lambda item: item[:2]):
            if order == 1:
                active = row.active
                statements.append(row)
            else:
                statements.append(replace(row, active=active))
        result.append(replace(routine, rows=tuple(statements)))
    if events:
        sources = (*sources, Source(TASK_SOURCE))
    return sources, tuple(result), events, len(sites)


def dwarf_sections(sources, routines):
    """Emit DWARF 4 whose addresses are relative to the final Code payload."""
    abbreviations = bytes((
        1, 0x11, 1,         # DW_TAG_compile_unit
        0x25, 8, 3, 8, 0x10, 0x17, 0x11, 1, 0x12, 6, 0, 0,
        2, 0x2e, 1,         # DW_TAG_subprogram
        3, 8, 0x3a, 0x0f, 0x3b, 0x0f, 0x11, 1, 0x12, 6, 0, 0,
        3, 0x24, 0,         # DW_TAG_base_type
        3, 8, 0x3e, 0x0b, 0x0b, 0x0b, 0, 0,
        4, 0x05, 0,         # DW_TAG_formal_parameter
        3, 8, 0x3a, 0x0f, 0x3b, 0x0f, 0x49, 0x13, 2, 0x17, 0, 0,
        5, 0x34, 0,         # DW_TAG_variable
        3, 8, 0x3a, 0x0f, 0x3b, 0x0f, 0x49, 0x13, 2, 0x17, 0, 0,
        6, 0x2e, 0,         # DW_TAG_subprogram without bindings
        3, 8, 0x3a, 0x0f, 0x3b, 0x0f, 0x11, 1, 0x12, 6, 0, 0,
        7, 0x16, 0,         # DW_TAG_typedef for a checked handle
        3, 8, 0x49, 0x13, 0, 0,
        0,
    ))
    info = Section()
    line = Section()
    locations = Section()
    for routine, body in routines:
        files = tuple(dict.fromkeys((routine.file, *(row.file for row in routine.rows),
                                     *(binding.file for binding in routine.bindings))))
        file_indices = {file: index for index, file in enumerate(files, 1)}
        unit_start = info.tell()
        info.word(0)
        info.word(4, 2)
        info.word(0)         # Abbreviation offset
        info.put(4)          # Wasm32 address width
        info.put(1)
        info.string("Dewdrop")
        info.string(sources[routine.file].path)
        info.word(line.tell())
        info.word(body.start)
        info.word(body.end - body.start)
        types = {}
        for binding in routine.bindings:
            key = binding.type_name, binding.encoding, binding.width
            if key not in types:
                if binding.layout:
                    primitive = ("U32" if binding.width == 4 else "U64", 7, binding.width)
                    if primitive not in types:
                        types[primitive] = info.tell() - unit_start
                        info.put(3)
                        info.string(primitive[0])
                        info.put(7, binding.width)
                    types[key] = info.tell() - unit_start
                    info.put(7)
                    info.string(binding.type_name)
                    info.word(types[primitive])
                else:
                    types[key] = info.tell() - unit_start
                    info.put(3)
                    info.string(binding.type_name)
                    info.put(binding.encoding, binding.width)
        info.put(2 if routine.bindings else 6)
        info.string(routine.name)
        info.uleb(1)
        info.uleb(routine.line)
        info.word(body.start)
        info.word(body.end - body.start)
        location_ranges = [[] for _ in routine.bindings]
        ends = (*(row.pc for row in routine.rows[1:]), body.end)
        for row, end in zip(routine.rows, ends):
            for index in row.active:
                if end > row.pc:
                    location_ranges[index].append((row.pc - body.start, end - body.start))
        for binding, ranges in zip(routine.bindings, location_ranges, strict=True):
            info.put(4 if binding.parameter else 5)
            info.string(binding.name)
            info.uleb(file_indices[binding.file])
            info.uleb(binding.line)
            info.word(types[binding.type_name, binding.encoding, binding.width])
            info.word(locations.tell())
            expression = b"\xed\x00" + uleb(binding.local) + b"\x9f"  # WASM_location local, stack_value
            for start, end in ranges:
                locations.word(start)
                locations.word(end)
                locations.word(len(expression), 2)
                locations.data.extend(expression)
            locations.word(0)
            locations.word(0)
        if routine.bindings:
            info.put(0)
        info.put(0)
        info.finish_length(unit_start)

        table_start = line.tell()
        line.word(0)
        line.word(4, 2)
        prologue = line.tell()
        line.word(0)
        line.put(1, 1, 1, 251, 14, 13, 0, 1, 1, 1, 1, 0, 0, 0, 1, 0, 0, 1)
        line.put(0)         # Directory table terminator
        for file in files:
            line.string(sources[file].path)
            line.put(0, 0, 0)
        line.put(0)         # File table terminator
        line.finish_length(prologue)
        line.put(0, 5, 2)   # DW_LNE_set_address
        line.word(body.start)
        declaration = Line(body.start, routine.file, routine.line, 0, statement=False)
        previous = Line(body.start, routine.file, 1, 0)
        for row in (declaration, *routine.rows):
            if row.pc != previous.pc:
                line.put(2)  # DW_LNS_advance_pc
                line.uleb(row.pc - previous.pc)
            if row.line != previous.line:
                line.put(3)  # DW_LNS_advance_line
                line.sleb(row.line - previous.line)
            if row.file != previous.file:
                line.put(4)  # DW_LNS_set_file
                line.uleb(file_indices[row.file])
            if row.column != previous.column:
                line.put(5)  # DW_LNS_set_column
                line.uleb(row.column)
            if row.statement != previous.statement:
                line.put(6)  # DW_LNS_negate_stmt
            if not previous.statement and row.statement:
                line.put(10)  # DW_LNS_set_prologue_end
            line.put(1)  # DW_LNS_copy
            previous = row
        line.put(2)
        line.uleb(body.end - previous.pc)
        line.put(0, 1, 1)   # DW_LNE_end_sequence
        line.finish_length(table_start)
    parts = [(".debug_abbrev", abbreviations), (".debug_info", info.data), (".debug_line", line.data)]
    if locations.data:
        parts.append((".debug_loc", locations.data))
    return b"".join(custom_section(name, data) for name, data in parts)


class DebugLink:
    def __init__(self, module, module_path, objdump, *, require_fault=True, required=True):
        self.objdump = objdump
        self.require_fault = require_fault
        self.memories = {}
        self.sources = []
        self.units = []
        self.tasks = []
        self.types = bytearray()
        self.sites = 0
        exposed = module_exports(module)
        self.roots = root_exports((name, kind, index) for name, (kind, index) in exposed.items())
        self.entry = "run" if "run" in exposed else ("main" if "main" in exposed else None)
        self.instrumented = self.add_sources(module, module_path, "app", required=required)

    def add_sources(self, module, module_path, namespace, *, required=False):
        model = source_model(module)
        if model is None:
            if required:
                raise ValueError("Wasm debugging requires a Dew compiler source model")
            return self.track_memories(module, namespace)
        sources, routines, types = model
        prefix = f"{LINK_EXPORT_PREFIX}unit.{len(self.units)}."
        sources, routines, tasks, sites = serial_task_rows(
            sources, routines, len(self.tasks), self.sites, [namespace, prefix + "task-state"])
        file = len(self.sources)
        routines = tuple(replace(routine, file=routine.file + file,
                                 rows=tuple(replace(row, file=row.file + file) for row in routine.rows),
                                 bindings=tuple(replace(binding, file=binding.file + file) for binding in routine.bindings))
                         for routine in routines)
        code_start, _, _ = code_bodies(module)
        boundaries = instruction_boundaries(module_path, self.objdump, code_start)
        instrumented, numbered = instrument(module, routines, boundaries, prefix)
        self.units.append((routines, numbered, prefix))
        self.sources.extend(sources)
        self.tasks.extend(tasks)
        self.sites += sites
        self.types.extend(types)
        return self.track_memories(instrumented, namespace, instrumented=True)

    def track_memories(self, module, namespace, *, instrumented=False):
        exposed = module_exports(module)
        if not instrumented and any(name.startswith(LINK_EXPORT_PREFIX) for name in exposed):
            raise ValueError("reserved Dew Wasm debug export prefix")
        count = defined_memories(module)
        if not count:
            return module
        imported = sum(kind == 2 for _, _, kind in imports(module))
        entries = bytearray()
        for index in range(imported, imported + count):
            name = min((name for name, entity in exposed.items() if entity == (2, index)), default=f"memory[{index}]")
            alias = f"{LINK_EXPORT_PREFIX}memory.{len(self.memories)}"
            self.memories[alias] = [namespace, name]
            entries.extend(export_entry(alias, 2, index))
        result = bytearray(HEADER)
        written = False
        for kind, data in sections(module):
            # The export section precedes start, elements, data-count and code.
            if not written and kind in (7, 8, 9, 10, 11, 12):
                public = data if kind == 7 else b"\0"
                payload = append_vector(public, entries, count)
                result.extend(b"\x07" + uleb(len(payload)) + payload)
                written = True
                if kind == 7:
                    continue
            result.extend(bytes((kind,)) + uleb(len(data)) + data)
        if not written:
            payload = uleb(count) + entries
            result.extend(b"\x07" + uleb(len(payload)) + payload)
        return bytes(result)

    def finalize(self, final_path):
        data = final_path.read_bytes()
        code_start, _, _ = code_bodies(data)
        boundaries = instruction_boundaries(final_path, self.objdump, code_start)
        units = [final_routines(data, routines, numbered, boundaries, prefix) for routines, numbered, prefix in self.units]
        routines = tuple(item for unit in units for item in unit)
        exposed = module_exports(data)
        memories = [None] * defined_memories(data)
        for alias, identity in self.memories.items():
            kind, index = exposed.get(alias, (-1, -1))
            if kind != 2 or not 0 <= index < len(memories) or memories[index] is not None:
                raise ValueError("linked Wasm command lost a unique Dew memory identity")
            memories[index] = identity
        data = replace_exports(data, lambda name, _: None if name.startswith(LINK_EXPORT_PREFIX) else name)
        entry = None
        if self.entry is not None and units:
            entry = next((routine.rows[0] for routine, _ in units[0] if routine.name == self.entry and routine.rows), None)
        model = {"version": 1, "image": image_fingerprint(data), "memories": memories,
                 "entry": [self.sources[entry.file].path, entry.line] if entry else None, "tasks": self.tasks,
                 "roots": self.roots}
        result = data + custom_section(IMAGE_SECTION, json.dumps(model, separators=(",", ":")).encode())
        if self.types:
            result += custom_section(TYPE_SECTION, bytes(self.types))
        image_model(result)
        sources = tuple(self.sources)
        all_routines = routines
        if self.require_fault or (list(FAULT_MEMORY) in memories and FAULT_EXPORT in exposed):
            fault = fault_routine(final_path.read_bytes(), exposed, boundaries, len(self.sources), memories.index(list(FAULT_MEMORY)))
            sources = (*sources, Source(FAULT_SOURCE))
            all_routines = (*all_routines, fault)
        return result + dwarf_sections(sources, all_routines)
