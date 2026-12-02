"""Dew's DAP service on the LLDB engine API."""

import argparse
import base64
import codecs
from contextlib import ExitStack
from dataclasses import dataclass
from itertools import islice
from pathlib import Path, PurePosixPath, PureWindowsPath
from queue import Empty, Queue
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

from .evaluate import EvaluationError, evaluate, text
from .protocol import Input, ProtocolError, Writer, read_message


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from dew_debug_runtime import InspectionError
from .inspection import Handles, Inspector


class RequestError(ValueError):
    pass


@dataclass
class Breakpoint:
    engine: object
    requested_line: int | None
    condition: str = ""
    hit_condition: str = ""
    log_message: str = ""
    hits: int = 0
    reported: dict | None = None


@dataclass(frozen=True)
class Launch:
    args: list
    cwd: Path
    environment: dict
    stdin: Path | str
    stop_on_entry: bool

    @classmethod
    def read(cls, arguments, program):
        args = strings(arguments.get("args", []), "launch arguments")
        cwd = Path(arguments.get("cwd", program.parent)).resolve(strict=True)
        if not cwd.is_dir():
            raise RequestError("invalid working directory")
        environment = arguments.get("env", {})
        if not isinstance(environment, dict) or len(environment) > 1024 or any(
                not isinstance(key, str) or not key or "=" in key or "\0" in key or
                value is not None and (not isinstance(value, str) or "\0" in value)
                for key, value in environment.items()):
            raise RequestError("invalid environment overrides")
        stdin = os.devnull
        if "stdin" in arguments:
            path, = strings([arguments["stdin"]], "standard input", 1)
            if sys.platform == "win32" and path.casefold().startswith("\\\\.\\pipe\\"):
                # Resolving a named pipe as a file can consume its connection.
                stdin = path
            else:
                stdin = Path(path).resolve(strict=True)
        return cls(args, cwd, environment, stdin, bool(arguments.get("stopOnEntry", False)))


@dataclass(frozen=True)
class SourceMap:
    entries: tuple

    @classmethod
    def read(cls, mappings, base):
        if not isinstance(mappings, list) or len(mappings) > 128:
            raise RequestError("sourceMap must be a list of source prefix and local directory pairs")
        entries = []
        for pair in mappings:
            if not isinstance(pair, list) or len(pair) != 2 or any(
                    not isinstance(value, str) or not value or len(value) > 4096 or
                    any(ord(char) < 32 for char in value) for value in pair):
                raise RequestError("sourceMap must contain nonempty source prefix and local directory strings")
            recorded, local = pair
            path_type = PureWindowsPath if re.match(r"^(?:[a-zA-Z]:|\\\\)", recorded) else PurePosixPath
            entries.append((recorded, path_type(recorded), (base / local).resolve()))
        return cls(tuple(entries))

    def local(self, path):
        # LLDB remaps some frame locations itself. A reported file already
        # under the debugger's destination directory is local.
        if self.entries and any(Path(path).is_relative_to(directory) for _, _, directory in self.entries):
            return path
        for _, prefix, directory in self.entries:
            recorded = type(prefix)(path)
            if recorded.is_relative_to(prefix):
                suffix = recorded.relative_to(prefix)
                if ".." not in suffix.parts:
                    return str(directory.joinpath(*suffix.parts))
        return path

    def engine_value(self):
        paths = (value for recorded, _, local in self.entries for value in (recorded, str(local)))
        return " ".join('"' + path.replace("\\", "\\\\").replace('"', '\\"') + '"' for path in paths)


def integer(arguments, key, default=None, low=0, high=1 << 31):
    value = arguments.get(key, default)
    if type(value) is not int or not low <= value < high:
        raise RequestError(f"invalid {key}")
    return value


def strings(values, label, maximum=1024):
    if not isinstance(values, list) or len(values) > maximum or any(
            not isinstance(item, str) or "\0" in item or len(item) > 65536 for item in values):
        raise RequestError(f"invalid {label}")
    return values


def hit_filter(rule, hits):
    if not rule:
        return True
    match = re.fullmatch(r"\s*(>=|%)?\s*([1-9][0-9]{0,8})\s*", rule)
    if match is None:
        raise RequestError("hit condition must be N, >=N, or %N")
    operation, amount = match[1], int(match[2])
    if operation == ">=":
        return hits >= amount
    if operation == "%":
        return hits % amount == 0
    return hits == amount


class Adapter:
    REQUESTS = {
        "initialize": "initialize", "launch": "prepare", "attach": "prepare",
        "configurationDone": "configuration_done", "disconnect": "disconnect", "terminate": "terminate",
        "restart": "restart",
        "setBreakpoints": "source_breakpoints", "setFunctionBreakpoints": "function_breakpoints",
        "setExceptionBreakpoints": "exception_breakpoints", "breakpointLocations": "breakpoint_locations",
        "dewdrop/breakpointInstances": "breakpoint_instances",
        "continue": "continue_request", "next": "step", "stepIn": "step", "stepOut": "step", "pause": "pause",
        "stepInTargets": "step_targets", "threads": "threads", "stackTrace": "stack", "scopes": "scopes",
        "variables": "variables", "evaluate": "evaluate_request", "exceptionInfo": "exception_info",
        "loadedSources": "loaded_sources", "source": "source", "modules": "modules", "dewdrop/tasks": "tasks",
        "dewdrop/selectTask": "select_task",
        "dewdrop/wasmMemories": "wasm_memories", "dewdrop/readWasmMemory": "read_wasm_memory",
    }

    def __init__(self, lldb, writer):
        self.lldb = lldb
        self.writer = writer
        self.debugger = lldb.SBDebugger.Create(False)
        self.debugger.SetAsync(True)
        self.listener = self.debugger.GetListener()
        settings = self.debugger.GetCommandInterpreter()
        for command in ("settings set target.load-script-from-symbol-file false",
                        "settings set symbols.enable-external-lookup false",
                        "settings set target.process.thread.step-avoid-regexp ^(dd_|dh_|ds_)"):
            result = lldb.SBCommandReturnObject()
            settings.HandleCommand(command, result)
            if not result.Succeeded():
                raise RequestError(result.GetError() or "cannot configure LLDB safely")
        self.state = "new"
        self.target = None
        self.process = None
        self.macos_resume_identity = None
        self.inspector = None
        self.wasm = None
        self.wasm_tasks = None
        self.column_module = None
        self.column_resolver_loaded = False
        self.runtime_ready = False
        self.handles = Handles()
        self.source_handles = {}
        self.source_recorded = {}
        self.source_paths = {}
        self.source_fingerprints = {}
        self.source_hash_cache = {}
        self.source_warnings = set()
        self.allow_modified_sources = False
        self.symbol_path = None
        self.breakpoints = {}
        self.groups = {}
        self.internal = {}
        self.statement_breakpoints = set()
        self.checked_exceptions = True
        self.exceptions = {}
        self.pause_pending = None
        self.plan = None
        self.last_stop = -1
        self.native_threads = {}
        self.after = []
        self.stop_epoch = 0
        self.all_threads_stopped = False
        self.outputs = []
        self.launch_count = 0
        self.temp = tempfile.TemporaryDirectory(prefix="dewdrop-debug-session-")

    def dispatch(self, request):
        self.after = []
        name = request["command"]
        try:
            if self.state == "disconnected":
                raise RequestError("the Dew debug session is disconnected")
            if self.state == "new" and name != "initialize":
                raise RequestError("initialize the Dew debug session first")
            operation = self.REQUESTS.get(name)
            if operation is None:
                raise RequestError(f"unsupported Dew debug request {name!r}")
            body = getattr(self, operation)(request.get("arguments", {}), name)
        except (ValueError, OSError, TypeError, IndexError, KeyError, RuntimeError) as error:
            self.writer.reply(request, error=error)
        else:
            self.writer.reply(request, body)
            for event, event_body in self.after:
                self.writer.event(event, event_body)

    def initialize(self, arguments, _):
        if self.state != "new":
            raise RequestError("the Dew session is already initialized")
        self.line_base = 1 if arguments.get("linesStartAt1", True) else 0
        self.column_base = 1 if arguments.get("columnsStartAt1", True) else 0
        if arguments.get("pathFormat", "path") != "path":
            raise RequestError("Dew debugging requires filesystem paths")
        self.state = "initialized"
        return {"supportsConfigurationDoneRequest": True, "supportsTerminateRequest": True,
                "supportsRestartRequest": True,
                "supportsFunctionBreakpoints": True, "supportsConditionalBreakpoints": True,
                "supportsHitConditionalBreakpoints": True, "supportsLogPoints": True,
                "supportsEvaluateForHovers": True, "supportsStepInTargetsRequest": True,
                "supportsBreakpointLocationsRequest": True, "supportsModulesRequest": True,
                "supportsLoadedSourcesRequest": True, "supportsExceptionInfoRequest": True,
                "exceptionBreakpointFilters": [{"filter": "dewChecked", "label": "Dew checked failures", "default": True}]}

    def prepare(self, arguments, command):
        if self.state != "initialized":
            raise RequestError("the Dew debug session already has a target")
        program = Path(arguments["program"]).resolve(strict=True)
        if not program.is_file():
            raise RequestError("Dew debug target must be a linked executable")
        self.owns_process = command == "launch"
        if self.owns_process:
            self.launch_options = arguments.copy()
            self.launch = Launch.read(self.launch_options, program)
            self.stop_on_entry = self.launch.stop_on_entry
        else:
            self.pid = integer(arguments, "processId", low=1)
            self.stop_on_entry = bool(arguments.get("stopOnEntry", True))
        base = self.launch.cwd if self.owns_process else program.parent
        self.source_map = SourceMap.read(arguments.get("sourceMap", []), base)
        self.include_runtime = bool(arguments.get("debugRuntimeSource", False))
        self.allow_modified_sources = bool(arguments.get("allowModifiedSources", False))
        symbol_option = arguments.get("symbols")
        if symbol_option is not None and not isinstance(symbol_option, str):
            raise RequestError("symbols must be a string path")
        self.program = program
        executable = program
        if program.suffix == ".wasm" or "wasmtime" in arguments:
            if not self.owns_process:
                raise RequestError("the Wasmtime debug backend requires launch")
            from .wasmtime import WasmtimeInspector
            self.wasm = WasmtimeInspector(self.lldb, program, arguments.get("wasmtime"))
            executable = self.wasm.executable
        self.target = self.debugger.CreateTarget(str(executable))
        if not self.target.IsValid():
            raise RequestError("LLDB could not open the linked Dew executable")
        try:
            if self.source_map.entries:
                error = self.debugger.SetInternalVariable("target.source-map", self.source_map.engine_value(),
                                                         self.debugger.GetInstanceName())
                self.require_status(error, "LLDB could not configure the Dew source map")
            self.inspector = self.wasm or Inspector(self.lldb, self.target, program)
            if self.wasm:
                from .wasm_tasks import SerialTasks
                self.wasm.target = self.target
                self.wasm_tasks = SerialTasks(self.wasm.model.get("tasks", []))
            if self.inspector.host == "macos":
                self.load_macos_symbols(program, symbol_option, base)
            elif self.inspector.host == "linux":
                self.load_linux_symbols(program, symbol_option, base)
            elif symbol_option:
                self.load_explicit_symbols(program, symbol_option, base)
            module = self.target.GetModuleAtIndex(0)
            if not self.wasm and module.GetNumCompileUnits() == 0:
                raise ValueError("no matching source symbols were loaded for this executable")
            self.load_source_fingerprints(program, module)
            self.column_module = module if self.inspector.columns else None
            if not self.owns_process:
                self.attach_identity = module.GetUUIDString()
                if not self.attach_identity:
                    raise ValueError("Dew attach requires an executable with a build identity")
        except (ValueError, OSError) as error:
            self.debugger.DeleteTarget(self.target)
            self.target = None
            self.wasm = None
            self.wasm_tasks = None
            raise RequestError(f"could not read the linked Dew executable: {error}") from error
        self.listener.StartListeningForEvents(self.target.GetBroadcaster(),
                                               self.lldb.SBTarget.eBroadcastBitBreakpointChanged)
        self.state = "configuring"
        self.after.append(("initialized", None))

    def build_identities(self, path):
        modules = self.lldb.SBModuleSpecList.GetModuleSpecifications(str(path))
        return {self.lldb.SBModule(modules.GetSpecAtIndex(index)).GetUUIDString() for index in range(modules.GetSize())}

    def running_image(self):
        if self.inspector.host == "linux" and sys.platform == "linux":
            # The kernel link keeps naming the executing inode after a replacement.
            return self.build_identities(Path(f"/proc/{self.pid}/exe")), None
        try:
            if self.inspector.host == "windows" and sys.platform == "win32":
                from .windows_process import running_pe_image
                identity, base = running_pe_image(self.pid)
                return {identity}, base
            if self.inspector.host == "macos" and sys.platform == "darwin":
                from .macos_process import running_macho_identity
                return {running_macho_identity(self.pid)}, None
        except (OSError, ValueError):
            return set(), None
        return None, None

    def add_verified_symbols(self, companion, label):
        module = self.target.GetModuleAtIndex(0)
        identity = module.GetUUIDString()
        if not identity or identity not in self.build_identities(companion):
            raise ValueError(f"{label} identity does not match the linked Dew executable")
        self.symbol_path = companion
        if module.GetSymbolFileSpec().fullpath == str(companion):
            return
        if any(char in str(companion) for char in "\r\n`"):
            raise ValueError(f"invalid {label} path")
        path = str(companion).replace("\\", "\\\\").replace('"', '\\"')
        result = self.lldb.SBCommandReturnObject()
        self.debugger.GetCommandInterpreter().HandleCommand(f'target symbols add "{path}"', result)
        if not result.Succeeded():
            raise ValueError(result.GetError() or f"LLDB could not load the {label}")

    def resolve_symbol_path(self, symbol_option, base):
        path = Path(symbol_option)
        if not path.is_absolute():
            path = base / path
        resolved = path.resolve()
        if not resolved.exists():
            raise ValueError(f"debug symbol file was not found: {symbol_option}")
        return resolved

    def load_macos_symbols(self, program, symbol_option=None, base=None):
        if symbol_option:
            companion = self.resolve_symbol_path(symbol_option, base or program.parent)
            if companion.is_dir():
                companion = companion / "Contents" / "Resources" / "DWARF" / program.name
            if not companion.is_file():
                raise ValueError(f"dSYM companion binary was not found: {symbol_option}")
        else:
            companion = program.with_name(program.name + ".dSYM") / "Contents" / "Resources" / "DWARF" / program.name
            if not companion.is_file():
                return
        self.add_verified_symbols(companion, "dSYM UUID")

    def load_linux_symbols(self, program, symbol_option=None, base=None):
        module = self.target.GetModuleAtIndex(0)
        if symbol_option:
            companion = self.resolve_symbol_path(symbol_option, base or program.parent)
            if not companion.is_file():
                raise ValueError(f"debug symbol file must be a regular file: {symbol_option}")
            self.add_verified_symbols(companion, "debug symbol file build")
            return
        companion = program.with_name(program.name + ".debug")
        if module.GetNumCompileUnits() == 0 and companion.is_file():
            self.add_verified_symbols(companion, "debug symbol file build")
        elif module.GetSymbolFileSpec().fullpath:
            loaded = Path(module.GetSymbolFileSpec().fullpath)
            if loaded.is_file():
                self.symbol_path = loaded

    def load_explicit_symbols(self, program, symbol_option, base):
        companion = self.resolve_symbol_path(symbol_option, base or program.parent)
        if not companion.is_file():
            raise ValueError(f"debug symbol file must be a regular file: {symbol_option}")
        self.add_verified_symbols(companion, "debug symbol file")

    def load_source_fingerprints(self, program, module):
        self.source_fingerprints = {}
        self.source_hash_cache = {}
        self.source_warnings = set()
        if self.wasm or self.inspector.host != "linux":
            return
        from native_image import elf_debug_sources
        candidates = [program]
        if self.symbol_path and self.symbol_path != program:
            candidates.append(self.symbol_path)
        sym_spec = module.GetSymbolFileSpec().fullpath if module and module.IsValid() else ""
        if sym_spec:
            sym_file = Path(sym_spec)
            if sym_file.is_file() and sym_file not in candidates:
                candidates.append(sym_file)
        for candidate in candidates:
            try:
                sources = elf_debug_sources(candidate.read_bytes())
            except (OSError, ValueError):
                continue
            for recorded, fingerprint in sources.items():
                self.source_fingerprints[recorded] = fingerprint
                normalized = os.path.normpath(recorded)
                self.source_fingerprints[normalized] = fingerprint

    def expected_fingerprint(self, recorded_path, local_path):
        for candidate in (recorded_path, os.path.normpath(recorded_path), local_path, os.path.normpath(local_path)):
            if candidate in self.source_fingerprints:
                return self.source_fingerprints[candidate]
        stripped = recorded_path.removeprefix("./")
        return self.source_fingerprints.get(stripped)

    def source_fingerprint_status(self, recorded_path, local_path):
        expected = self.expected_fingerprint(recorded_path, local_path)
        if not expected:
            return "unknown", None, None
        target = Path(local_path)
        if not target.is_file():
            return "missing", expected, None
        stat = target.stat()
        cache_key = (local_path, stat.st_mtime_ns, stat.st_size)
        actual = self.source_hash_cache.get(cache_key)
        if actual is None:
            from native_image import fnv1a64
            actual = fnv1a64(target.read_bytes())
            self.source_hash_cache[cache_key] = actual
        if actual == expected:
            return "match", expected, actual
        warn_key = (local_path, actual)
        if warn_key not in self.source_warnings:
            self.source_warnings.add(warn_key)
            suffix = "; override enabled via allowModifiedSources" if self.allow_modified_sources else ""
            self.writer.event("output", {
                "category": "console",
                "output": (f"Dew debug warning: source file modified since build: {local_path} "
                           f"(expected {expected:016x}, found {actual:016x}{suffix})\n"),
            })
        return "modified", expected, actual

    def internal_breakpoint(self, role, symbol=None, *, address=None, location=None, pending=False):
        if role in self.internal:
            return self.internal[role]
        if location is not None:
            breakpoint = self.target.BreakpointCreateByLocation(*location)
        elif address is not None:
            breakpoint = self.target.BreakpointCreateBySBAddress(address)
        else:
            breakpoint = self.target.BreakpointCreateByName(symbol)
        if not breakpoint.IsValid() or not pending and breakpoint.GetNumLocations() == 0:
            if breakpoint.IsValid():
                self.target.BreakpointDelete(breakpoint.GetID())
            return None
        self.internal[role] = breakpoint.GetID()
        return breakpoint.GetID()

    def remove_internal(self, role):
        if role in self.internal:
            self.target.BreakpointDelete(self.internal.pop(role))

    def attach_process(self):
        engine = self.lldb
        message = "running executable does not match the selected Dew build"
        live_identities, _ = self.running_image()
        if live_identities is not None and self.attach_identity not in live_identities:
            self.state = "attach-failed"
            raise RequestError(message if live_identities else "could not verify the running executable's identity")
        if self.inspector.host == "macos" and sys.platform == "darwin":
            from .macos_process import detach_resume_identity
            try:
                self.macos_resume_identity = detach_resume_identity(self.pid, self.attach_identity)
            except (OSError, ValueError):
                self.macos_resume_identity = None
        attach = engine.SBAttachInfo(self.pid)
        attach.SetListener(self.listener)
        breakpoints = [self.target.GetBreakpointAtIndex(index) for index in range(self.target.GetNumBreakpoints())]
        enabled = [point for point in breakpoints if point.IsEnabled()]
        for point in enabled:
            point.SetEnabled(False)
        error = engine.SBError()
        self.debugger.SetAsync(False)
        try:
            self.process = self.target.Attach(attach, error)
        finally:
            self.debugger.SetAsync(True)
        if error.Fail():
            for point in enabled:
                point.SetEnabled(True)
            self.require_status(error, "LLDB could not attach to the Dew process")

        module = self.target.FindModule(self.target.GetExecutable())
        identities, base = self.running_image()
        if (module.GetUUIDString() != self.attach_identity or
                identities is not None and self.attach_identity not in identities):
            self.reject_attached_process(message)
        if base is not None:
            header = module.GetObjectFileHeaderAddress()
            if header.GetLoadAddress(self.target) != base:
                # LLDB's Windows loader can see a DOS short path for the same image.
                preferred = header.GetFileAddress()
                if preferred == engine.LLDB_INVALID_ADDRESS:
                    self.reject_attached_process("LLDB could not find the Dew PE header")
                slide = (base - preferred) % (1 << 64)
                error = self.target.SetModuleLoadAddress(module, slide)
                if error.Fail() or header.GetLoadAddress(self.target) != base:
                    self.reject_attached_process(error.GetCString() or "LLDB could not map the running Dew executable")
        for point in enabled:
            point.SetEnabled(True)

    def reject_attached_process(self, message):
        self.state = "attach-failed"
        detached = self.process.Detach(False)
        if detached.Fail():
            raise RequestError(f"{message}. LLDB could not detach: {detached.GetCString()}")
        self.process = None
        raise RequestError(message)

    def redirect_launch_streams(self, launch):
        if not launch.AddOpenFileAction(0, str(self.launch.stdin), True, False):
            raise RequestError("LLDB could not redirect the Dew debuggee's stdin")
        try:
            for fd, category in ((1, "stdout"), (2, "stderr")):
                path = Path(self.temp.name, f"{self.launch_count}-{category}")
                path.touch()
                if not launch.AddOpenFileAction(fd, str(path), False, True):
                    raise RequestError(f"LLDB could not redirect the Dew debuggee's {category}")
                decoder = codecs.getincrementaldecoder("utf-8")("replace")
                self.outputs.append((category, path.open("rb"), decoder))
        except (ValueError, OSError):
            self.close_output()
            raise

    def configuration_done(self, _, __):
        if self.state != "configuring":
            raise RequestError("no Dew debug target is being configured")
        engine = self.lldb
        if self.checked_exceptions:
            self.fault_breakpoint()
        if self.wasm_tasks and self.wasm_tasks.events:
            from wasm_debug import TASK_SOURCE
            for event in self.wasm_tasks.events:
                self.internal_breakpoint(f"wasm-task:{event}", location=(TASK_SOURCE, event), pending=True)
        if self.owns_process and self.stop_on_entry and self.user_entry_breakpoint() is None:
            raise RequestError("the Dew user entry could not be resolved")
        error = engine.SBError()
        if self.owns_process:
            self.launch_count += 1
            args = self.wasm.launch_arguments(self.launch.args) if self.wasm else self.launch.args
            launch = engine.SBLaunchInfo(args)
            launch.SetListener(self.listener)
            launch.SetWorkingDirectory(str(self.launch.cwd))
            environment = dict(os.environ)
            for name, value in self.launch.environment.items():
                if sys.platform == "win32":
                    name = name.upper()
                if value is None:
                    environment.pop(name, None)
                else:
                    environment[name] = value
            if self.wasm:
                from .wasmtime import HOST_ENVIRONMENT
                environment.update(HOST_ENVIRONMENT)
            launch.SetEnvironmentEntries([f"{name}={value}" for name, value in environment.items()], False)
            launch.SetLaunchFlags(launch.GetLaunchFlags() & ~engine.eLaunchFlagDisableASLR)
            self.redirect_launch_streams(launch)
            self.process = self.target.Launch(launch, error)
            if error.Fail():
                self.close_output()
        else:
            self.attach_process()
        self.require_status(error, "LLDB could not start the debuggee")
        self.state = "running"
        self.after.append(("process", {"name": self.program.name, "systemProcessId": self.process.GetProcessID(),
                                       "isLocalProcess": True, "startMethod": "launch" if self.owns_process else "attach"}))
        return {}

    def user_entry_breakpoint(self):
        if self.wasm:
            entry = self.wasm.model.get("entry")
            if (not isinstance(entry, list) or len(entry) != 2 or not isinstance(entry[0], str) or
                    type(entry[1]) is not int or not 0 < entry[1] < 1 << 31):
                return None
            return self.internal_breakpoint("entry", location=(self.source_map.local(entry[0]), entry[1]), pending=True)
        if self.inspector.host != "windows":
            return self.internal_breakpoint("entry", "dw_run") or self.internal_breakpoint("entry", "dw_main")
        module = self.target.GetModuleAtIndex(0)
        # NativePDB function lookup uses the source name. The linked symbol keeps the entry prefix.
        symbol = module.FindSymbol("dw_run")
        if not symbol.IsValid():
            symbol = module.FindSymbol("dw_main")
        address = symbol.GetStartAddress()
        if not address.GetFunction().IsValid():
            return None
        if self.column_module is not None:
            address = self.first_statement_address(address)
            if address is None:
                return None
        return self.internal_breakpoint("entry", address=address)

    def restart(self, request, _):
        self.require_target()
        if not self.owns_process:
            raise RequestError("restart requires a Dew process launched by this session")
        if self.state not in ("running", "stopped"):
            raise RequestError("no active Dew process to restart")
        overrides = request.get("arguments", {})
        if not isinstance(overrides, dict):
            raise RequestError("invalid Dew restart configuration")
        options = self.launch_options | overrides
        if Path(options["program"]).resolve(strict=True) != self.program:
            raise RequestError("use a new debug session to change the Dew executable")
        launch = Launch.read(options, self.program)
        if SourceMap.read(options.get("sourceMap", []), launch.cwd) != self.source_map:
            raise RequestError("use a new debug session to change sourceMap")
        if self.wasm and options.get("wasmtime") != self.launch_options.get("wasmtime"):
            raise RequestError("use a new debug session to change the Wasmtime executable")
        self.require_status(self.process.Kill(), "LLDB could not retire the previous Dew process")
        self.output(final=True)
        self.close_output()
        self.cancel_plan()
        self.remove_internal("entry")
        self.handles.clear()
        self.native_threads.clear()
        self.inspector.runtime = None
        if self.wasm_tasks:
            self.wasm_tasks.clear()
        self.runtime_ready = False
        self.all_threads_stopped = False
        self.pause_pending = None
        self.exceptions.clear()
        self.last_stop = -1
        for breakpoint in self.breakpoints.values():
            breakpoint.hits = 0
        self.launch = launch
        self.launch_options = options
        self.stop_on_entry = launch.stop_on_entry
        self.include_runtime = bool(options.get("debugRuntimeSource", False))
        self.state = "configuring"
        return self.configuration_done({}, "restart")

    @staticmethod
    def require_status(error, message):
        if error.Fail():
            raise RequestError(error.GetCString() or message)

    def require_target(self):
        if self.target is None or self.state in ("new", "initialized", "attach-failed", "exited", "disconnected"):
            raise RequestError("no active Dew debug target")

    def require_stopped(self, *, inspect=False):
        if self.state != "stopped" or self.process.GetState() != self.lldb.eStateStopped:
            raise RequestError("Dew inspection requires a stopped process")
        if inspect and not self.all_threads_stopped:
            raise RequestError("Dew value inspection requires all native threads to stop")

    def public_breakpoint(self, bp, requested=None):
        result = {"id": bp.GetID(), "verified": False}
        for location in bp:
            line = location.GetAddress().GetLineEntry()
            if line.IsValid():
                result.update(verified=True, line=self.out_line(line.GetLine()),
                              column=self.out_column(self.line_column(line)), source=self.make_source(line.GetFileSpec()))
                break
        if not result["verified"] and requested is None and bp.GetNumLocations():
            result["verified"] = True
        if not result["verified"]:
            result["message"] = "no executable Dew location in the loaded images"
            if requested is not None:
                result["line"] = self.out_line(requested)
        return result

    def replace_breakpoints(self, group, specs, factory):
        self.require_target()
        if not isinstance(specs, list) or len(specs) > 128 or any(not isinstance(item, dict) for item in specs):
            raise RequestError("invalid Dew breakpoint list")
        for spec in specs:
            strings([spec.get(key, "") for key in ("condition", "hitCondition", "logMessage")], "breakpoint options", 3)
            hit_filter(spec.get("hitCondition", ""), 0)
        previous = self.groups.get(group, [])
        created = []
        result = []
        try:
            for spec in specs:
                bp, row = factory(spec)
                if not bp.IsValid():
                    raise RequestError("LLDB could not create the Dew breakpoint")
                created.append(bp.GetID())
                public = self.public_breakpoint(bp, row)
                self.breakpoints[bp.GetID()] = Breakpoint(bp, row, spec.get("condition", ""),
                                                         spec.get("hitCondition", ""), spec.get("logMessage", ""),
                                                         reported=public)
                result.append(public)
        except Exception:
            for key in created:
                self.target.BreakpointDelete(key)
                self.breakpoints.pop(key, None)
            raise
        for key in previous:
            self.target.BreakpointDelete(key)
            self.breakpoints.pop(key, None)
        self.groups[group] = created
        return {"breakpoints": result}

    def source_path(self, source):
        reference = integer(source, "sourceReference", 0)
        if reference:
            path = self.source_handles.get(reference)
            if path is None:
                raise RequestError("unknown Dew source reference")
            return path
        return str(Path(self.source_map.local(source["path"])).resolve())

    def source_breakpoints(self, arguments, _):
        path = self.source_path(arguments["source"])
        statements = None

        def make(spec):
            nonlocal statements
            row = self.in_line(spec)
            column = spec.get("column")
            source = self.lldb.SBFileSpec(path)
            position = 0 if column is None else integer(spec, "column", low=self.column_base) - self.column_base + 1
            if position and self.column_module is not None:
                if statements is None:
                    statements = {}
                    for line in self.source_lines((self.column_module,), path, 1, (1 << 31) - 1):
                        statement = (line.GetLine(), self.line_column(line))
                        address = line.GetStartAddress()
                        statements.setdefault(statement, {})[address.GetFileAddress()] = address
                if addresses := statements.get((row, position)):
                    return self.column_breakpoint(addresses), row
            return self.target.BreakpointCreateByLocation(source, row, position, 0,
                                                          self.lldb.SBFileSpecList(), False), row

        return self.replace_breakpoints(path, arguments.get("breakpoints", []), make)

    def column_breakpoint(self, addresses):
        if len(addresses) == 1:
            return self.target.BreakpointCreateBySBAddress(next(iter(addresses.values())))
        if not self.column_resolver_loaded:
            library = Path(__file__).with_name("windows_breakpoints.py").as_posix()
            if any(char in library for char in '"`\r\n'):
                raise RequestError("invalid Dew breakpoint resolver path")
            result = self.lldb.SBCommandReturnObject()
            self.debugger.GetCommandInterpreter().HandleCommand(f'command script import "{library}"', result)
            if not result.Succeeded():
                raise RequestError(result.GetError() or "LLDB could not load the Dew breakpoint resolver")
            self.column_resolver_loaded = True
        data = self.lldb.SBStructuredData()
        self.require_status(data.SetFromJSON(json.dumps({"module": self.column_module.GetUUIDString(),
                                                        "addresses": sorted(addresses)})),
                            "LLDB could not configure the Dew breakpoint resolver")
        point = self.target.BreakpointCreateFromScript("windows_breakpoints.Resolver", data,
                                                       self.lldb.SBFileSpecList(), self.lldb.SBFileSpecList())
        if point.IsValid() and point.GetNumLocations() != len(addresses):
            self.target.BreakpointDelete(point.GetID())
            raise RequestError("LLDB could not register all Dew breakpoint locations")
        return point

    def function_breakpoints(self, arguments, _):
        def make(spec):
            name, = strings([spec["name"]], "function name", 1)
            if not name:
                raise RequestError("missing Dew function name")
            return self.target.BreakpointCreateByName(name), None

        return self.replace_breakpoints(None, arguments.get("breakpoints", []), make)

    def breakpoint_instances(self, arguments, _):
        self.require_target()
        key = integer(arguments, "breakpointId", low=1)
        logical = self.breakpoints.get(key)
        if logical is None:
            raise RequestError("unknown Dew breakpoint")
        start = integer(arguments, "start", 0)
        count = integer(arguments, "count", 0, high=257) or 128
        total = logical.engine.GetNumLocations()
        instances = []
        for index in range(start, min(total, start + count)):
            location = logical.engine.GetLocationAtIndex(index)
            address = location.GetAddress()
            function, symbol = address.GetFunction(), address.GetSymbol()
            instance = {"id": location.GetID(), "name": function.GetName() or symbol.GetName() or "<native>",
                        "linkageName": function.GetMangledName() or symbol.GetMangledName() or symbol.GetName() or "",
                        "module": address.GetModule().GetFileSpec().GetFilename() or ""}
            parameters = function.GetType().GetFunctionArgumentTypes()
            instance["parameterTypes"] = [parameters.GetTypeAtIndex(i).GetName() or "?"
                                          for i in range(min(parameters.GetSize(), 16))]
            line = address.GetLineEntry()
            if line.IsValid():
                instance.update(line=self.out_line(line.GetLine()), column=self.out_column(self.line_column(line)),
                                source=self.make_source(line.GetFileSpec()))
            instances.append(instance)
        return {"instances": instances, "totalInstances": total}

    def report_breakpoint_change(self, event):
        engine = self.lldb.SBBreakpoint.GetBreakpointFromEvent(event)
        logical = self.breakpoints.get(engine.GetID())
        if logical is None:
            return
        public = self.public_breakpoint(engine, logical.requested_line)
        if public != logical.reported:
            logical.reported = public
            self.writer.event("breakpoint", {"reason": "changed", "breakpoint": public})

    def exception_breakpoints(self, arguments, _):
        self.require_target()
        filters = strings(arguments.get("filters", []), "exception filters")
        if any(name != "dewChecked" for name in filters):
            raise RequestError("unsupported Dew exception filter")
        self.checked_exceptions = "dewChecked" in filters
        if self.checked_exceptions:
            self.fault_breakpoint()
        else:
            self.remove_internal("fault")
        return {"breakpoints": [{"verified": "fault" in self.internal}]} if filters else {"breakpoints": []}

    def fault_breakpoint(self):
        if self.wasm:
            from wasm_debug import FAULT_SOURCE
            return self.internal_breakpoint("fault", location=(FAULT_SOURCE, 1), pending=True)
        return self.internal_breakpoint("fault", "dd_debug_checked_fault")

    def in_line(self, arguments, key="line"):
        return integer(arguments, key, low=self.line_base) - self.line_base + 1

    def out_line(self, row):
        return max(0, row - 1 + self.line_base)

    def out_column(self, column):
        return max(0, column - 1 + self.column_base)

    def line_column(self, line):
        column = line.GetColumn()
        if column or self.column_module is None or not line.IsValid():
            return column
        start = line.GetStartAddress()
        if start.GetModule().GetUUIDString() != self.column_module.GetUUIDString():
            return 0
        base = self.column_module.GetObjectFileHeaderAddress().GetFileAddress()
        return self.inspector.columns.get(start.GetFileAddress() - base, 0)

    def make_source(self, file):
        if not file.IsValid() or not file.fullpath:
            return None
        recorded = file.fullpath
        path = self.source_map.local(recorded)
        if path not in self.source_paths:
            ref = len(self.source_paths) + 1
            if ref > 4096:
                raise RequestError("Dew source table exceeds its limit")
            self.source_paths[path] = ref
            self.source_handles[ref] = path
            self.source_recorded[ref] = recorded
        status, _, _ = self.source_fingerprint_status(recorded, path)
        if status == "modified":
            if self.allow_modified_sources:
                return {"name": file.GetFilename(), "path": path, "sourceReference": 0,
                        "origin": "modified since build (override)"}
            return {"name": file.GetFilename(), "path": path, "sourceReference": self.source_paths[path],
                    "presentationHint": "deemphasize", "origin": "modified since build"}
        reference = 0 if Path(path).is_absolute() and Path(path).is_file() else self.source_paths[path]
        return {"name": file.GetFilename(), "path": path, "sourceReference": reference}

    def loaded_sources(self, _, __):
        self.require_target()
        for module in self.target.module_iter():
            for unit in module.compile_unit_iter():
                self.make_source(unit.GetFileSpec())
                for index in range(unit.GetNumSupportFiles()):
                    self.make_source(unit.GetSupportFileAtIndex(index))
        entries = []
        for path, ref in self.source_paths.items():
            recorded = self.source_recorded.get(ref, path)
            status, _, _ = self.source_fingerprint_status(recorded, path)
            item = {"name": Path(path).name, "path": path, "sourceReference": ref}
            if status == "modified":
                item["origin"] = "modified since build (override)" if self.allow_modified_sources else "modified since build"
                if not self.allow_modified_sources:
                    item["presentationHint"] = "deemphasize"
            entries.append(item)
        return {"sources": entries}

    def source(self, arguments, _):
        key = integer(arguments, "sourceReference", low=1)
        path = self.source_handles.get(key)
        if path is None or not Path(path).is_file():
            raise RequestError("original Dew source is unavailable")
        recorded = self.source_recorded.get(key, path)
        status, expected, actual = self.source_fingerprint_status(recorded, path)
        if status == "modified" and not self.allow_modified_sources:
            raise RequestError(
                f"Dew source file modified since build: {path} "
                f"(expected {expected:016x}, found {actual:016x}; set allowModifiedSources to override)")
        with Path(path).open("rb") as stream:
            content = stream.read(512 * 1024 + 1)
        if len(content) > 512 * 1024:
            raise RequestError("Dew source exceeds its read limit")
        return {"content": content.decode("utf-8"), "mimeType": "text/plain"}

    def modules(self, arguments, _):
        self.require_target()
        start = integer(arguments, "startModule", 0)
        count = integer(arguments, "moduleCount", 0, high=4097) or 256
        total = self.target.GetNumModules()
        result = []
        for index in range(start, min(total, start + count)):
            module = self.target.GetModuleAtIndex(index)
            file = module.GetFileSpec()
            result.append({"id": index + 1, "name": file.GetFilename(), "path": file.fullpath,
                           "version": module.GetUUIDString() or ""})
        return {"modules": result, "totalModules": total}

    def source_lines(self, modules, path, first, last):
        local = Path(path)
        for module in modules:
            for unit in module.compile_unit_iter():
                for index in range(unit.GetNumLineEntries()):
                    line = unit.GetLineEntryAtIndex(index)
                    if not first <= line.GetLine() <= last:
                        continue
                    source = line.GetFileSpec().fullpath
                    if source and Path(self.source_map.local(source)) == local:
                        yield line

    def breakpoint_locations(self, arguments, _):
        self.require_target()
        path = self.source_path(arguments["source"])
        first = self.in_line(arguments)
        last = self.in_line(arguments, "endLine") if "endLine" in arguments else first
        if last < first or last - first > 256:
            raise RequestError("breakpoint location range exceeds its limit")
        locations = {(self.out_line(line.GetLine()), self.out_column(self.line_column(line)))
                     for line in self.source_lines(self.target.module_iter(), path, first, last)}
        return {"breakpoints": [{"line": line, "column": column} for line, column in sorted(locations)]}

    def engine_thread(self, arguments):
        thread_id = integer(arguments, "threadId", low=1, high=1 << 53)
        thread = self.process.GetThreadByID(thread_id)
        if not thread.IsValid():
            raise RequestError("unknown native thread")
        return thread

    def threads(self, _, __):
        # LLDB's thread iterator requires the stop lock. The editor can ask for
        # thread identities while running, including to pick a pause target.
        return {"threads": [{"id": thread_id, "name": name} for thread_id, name in self.native_threads.items()]}

    def stack(self, arguments, _):
        self.require_stopped()
        thread = self.engine_thread(arguments)
        first = integer(arguments, "startFrame", 0)
        count = integer(arguments, "levels", 0, high=8193) or 128
        total = thread.GetNumFrames()
        frames = []
        for index in range(first, min(total, first + min(count, 256))):
            frame = thread.GetFrameAtIndex(index)
            line = frame.GetLineEntry()
            task_site = self.wasm_tasks.source_site(frame) if self.wasm_tasks else None
            name = frame.GetFunctionName() or "<native>"
            user_frame = self.user_source(frame)
            if self.inspector.host == "windows" and user_frame and name.startswith("dw_"):
                symbol = frame.GetSymbol()
                if symbol.IsValid() and symbol.IsExternal() and symbol.GetName() == name:
                    name = name.removeprefix("dw_")
            info = {"id": self.handles.put("frame", frame), "name": name,
                    "line": self.out_line(line.GetLine()) if line.IsValid() else 0,
                    "column": self.out_column(self.line_column(line)) if line.IsValid() else 0}
            if task_site:
                info.update(source=self.make_source(self.lldb.SBFileSpec(task_site.source)),
                            line=self.out_line(task_site.line), column=self.out_column(task_site.column))
            elif line.IsValid():
                info["source"] = self.make_source(line.GetFileSpec())
            if not user_frame:
                info["presentationHint"] = "subtle"
            frames.append(info)
        return {"stackFrames": frames, "totalFrames": total}

    def active_scope_variables(self, frame, arguments, locals_):
        values = frame.GetVariables(arguments, locals_, False, True)
        seen = {item.GetName() for item in values if item.GetName()}
        block = frame.GetBlock()
        while block.IsValid():
            for item in block.GetVariables(frame, arguments, locals_, False, self.lldb.eNoDynamicValues):
                name = item.GetName()
                if not name or name in seen:
                    continue
                if item.GetError().Fail() or item.GetValue() is None:
                    values.Append(item)
                    seen.add(name)
            if block.IsInlined():
                break
            block = block.GetParent()
        return values

    def scopes(self, arguments, _):
        self.require_stopped()
        frame = self.handles.get(arguments["frameId"], "frame")
        groups = (("Arguments", "arguments", True, False), ("Locals", "locals", False, True))
        scopes = []
        for label, hint, arguments, locals_ in groups:
            values = self.active_scope_variables(frame, arguments, locals_)
            if self.wasm:
                guest = self.lldb.SBValueList()
                for item in values:
                    if item.GetName() != "__vmctx":
                        guest.Append(item)
                values = guest
            scopes.append({"name": label, "presentationHint": hint, "expensive": False,
                           "namedVariables": values.GetSize(),
                           "variablesReference": self.handles.put("variables", (frame, values))})
        return {"scopes": scopes}

    def render_value(self, name, value):
        result = {"name": name, "value": text(value), "type": value.kind, "variablesReference": 0}
        if value.count or value.names:
            result["variablesReference"] = self.handles.put("children", value)
            if value.index is not None:
                result["indexedVariables"] = value.count
            if value.field is not None:
                result["namedVariables"] = len(value.names)
        return result

    def unavailable(self, name, error):
        return {"name": name, "value": f"<unavailable: {error}>", "variablesReference": 0}

    def variables(self, arguments, _):
        self.require_stopped(inspect=True)
        self.inspector.reset()
        key = integer(arguments, "variablesReference", low=1)
        first = integer(arguments, "start", 0)
        count = min(integer(arguments, "count", 0) or 256, 256)
        selected = self.handles.items.get(key)
        results = []
        if selected is None:
            raise RequestError("stale or invalid debugger handle")
        if selected[0] == "variables":
            frame, items = self.handles.get(key, "variables")
            for index in range(first, min(items.GetSize(), first + count)):
                entry = items.GetValueAtIndex(index)
                name = entry.GetName() or "<unnamed>"
                try:
                    rendered = self.render_value(name, self.inspector.native(frame, entry))
                except (ValueError, OSError, KeyError) as error:
                    rendered = self.unavailable(name, error)
                results.append(rendered)
        else:
            value = self.handles.get(key, "children")
            size = value.count if value.index is not None else len(value.names)
            stop = min(size, first + count)
            if value.page is not None and stop > first:
                try:
                    batch = value.page(first, stop - first)
                except (ValueError, OSError, KeyError):
                    batch = None
                if batch is not None and len(batch) == stop - first:
                    for offset, element in enumerate(batch):
                        results.append(self.render_value(f"[{first + offset}]", element))
                    return {"variables": results}
            for index in range(first, stop):
                name = f"[{index}]" if value.index is not None else value.names[index]
                try:
                    element = value.index(index) if value.index is not None else value.field(name)
                    rendered = self.render_value(name, element)
                except (ValueError, OSError, KeyError) as error:
                    rendered = self.unavailable(name, error)
                results.append(rendered)
        return {"variables": results}

    def evaluate_in_frame(self, frame, expression):
        if not isinstance(expression, str):
            raise RequestError("Dew expression must be text")
        self.inspector.reset(evaluation=True)
        return evaluate(expression, lambda name: self.inspector.resolve(frame, name))

    def wasm_memories(self, arguments, _):
        self.require_stopped(inspect=True)
        if self.wasm is None:
            raise RequestError("this is a native Dew debug session")
        frame = self.handles.get(arguments["frameId"], "frame")
        self.wasm.reset()
        memories = []
        for identity, namespace, name in self.wasm.memories(frame):
            _, length = self.wasm.memory_bounds(identity)
            memories.append({"id": self.handles.put("wasm-memory", identity), "index": identity.index,
                             "module": namespace, "name": name, "byteLength": length})
        return {"memories": memories}

    def read_wasm_memory(self, arguments, _):
        self.require_stopped(inspect=True)
        memory = self.handles.get(arguments["id"], "wasm-memory")
        offset = integer(arguments, "offset", low=0, high=(1 << 32) + 1)
        count = integer(arguments, "count", low=0, high=4097)
        self.wasm.reset()
        data = self.wasm.read_guest_memory(memory, offset, count)
        return {"data": base64.b64encode(data).decode("ascii")}

    def evaluate_request(self, arguments, _):
        context = arguments.get("context", "watch")
        if context == "repl" and arguments["expression"].strip() == ":breakpoints":
            self.require_target()
            rows = []
            for key in islice(self.breakpoints, 32):
                result = self.breakpoint_instances({"breakpointId": key, "count": 16}, None)
                for location in result["instances"]:
                    source = location.get("source") or {}
                    position = f"{source.get('name', location['module'])}:{location.get('line', 0)}"
                    params = ", ".join(location["parameterTypes"])
                    rows.append(f"{key}.{location['id']} {location['name']}({params}) at {position}")
                if not result["totalInstances"]:
                    rows.append(f"{key} pending")
                elif result["totalInstances"] > 16:
                    rows.append(f"{key} has {result['totalInstances'] - 16} more locations")
            if len(self.breakpoints) > 32:
                rows.append(f"{len(self.breakpoints) - 32} more breakpoints")
            return {"result": "\n".join(rows) or "No Dew breakpoints", "variablesReference": 0}
        self.require_stopped(inspect=True)
        if context not in ("watch", "hover", "repl", "clipboard", "variables"):
            raise RequestError("unsupported Dew expression context")
        if "frameId" in arguments:
            frame = self.handles.get(arguments["frameId"], "frame")
        else:
            frame = self.process.GetSelectedThread().GetSelectedFrame()
        value = self.evaluate_in_frame(frame, arguments["expression"])
        result = self.render_value("", value)
        result["result"] = result.pop("value")
        result.pop("name")
        return result

    def exception_info(self, arguments, _):
        self.require_stopped()
        thread = self.engine_thread(arguments)
        info = self.exceptions.get(thread.GetThreadID())
        if info is None:
            raise RequestError("the requested thread is not stopped on a Dew exception")
        return info

    def task_sources(self, task):
        address = self.target.ResolveLoadAddress(task.site - 1) if task.site else None
        if address and address.IsValid():
            line = address.GetLineEntry()
            if line.IsValid():
                return self.make_source(line.GetFileSpec()), self.out_line(line.GetLine())
        return None, None

    def tasks(self, arguments, _):
        self.require_stopped(inspect=True)
        if self.wasm_tasks:
            return self.wasm_tasks.snapshot(self)
        self.inspector.reset()
        runtime = self.inspector.runtime
        if runtime is None:
            raise RequestError("Dew tasks require a runtime inspection build")
        active, history, dropped = runtime.tasks()
        names = {1: "queued", 2: "context transition", 3: "running", 4: "completed", 5: "joined"}
        records = []
        for task in (*active, *history):
            item = {"id": str(task.id), "parentId": str(task.parent), "enclosingId": str(task.enclosing),
                    "state": names[task.status], "input": str(task.input) if task.arity else None,
                    "result": str(task.result) if task.status in (4, 5) else None,
                    "threadId": task.thread if task.status == 3 else None}
            source, line = self.task_sources(task)
            if source is not None:
                item.update(source=source, line=line)
            records.append(item)
        return {"tasks": records, "droppedHistory": str(dropped)}

    def select_task(self, arguments, _):
        self.require_stopped(inspect=True)
        task_id = arguments.get("taskId", "")
        if not isinstance(task_id, str) or not re.fullmatch(r"[1-9][0-9]{0,19}", task_id):
            raise RequestError("invalid Dew task identity")
        if self.wasm_tasks:
            for task in self.wasm_tasks.running:
                if task.id == task_id:
                    thread = self.process.GetThreadByID(task.thread)
                    child = self.wasm_tasks.frame(task, thread)
                    if child:
                        frame = child.GetFrameID()
                        thread.SetSelectedFrame(frame)
                        self.process.SetSelectedThread(thread)
                        site = self.wasm_tasks.source_site(child)
                        location = child.GetLineEntry()
                        source = self.lldb.SBFileSpec(site.source) if site else location.GetFileSpec()
                        return {"threadId": task.thread, "frameId": self.handles.put("frame", child),
                                "source": self.make_source(source), "line": self.out_line(site.line if site else location.GetLine())}
            raise RequestError("the Dew task has no live frame")
        self.inspector.reset()
        runtime = self.inspector.runtime
        if runtime is None:
            raise RequestError("Dew tasks require a runtime inspection build")
        active, _, _ = runtime.tasks(history=False)
        task = next((item for item in active if str(item.id) == task_id and item.status == 3), None)
        if task is None:
            raise RequestError("the Dew task has no live frame")
        thread = self.process.GetThreadByID(task.thread)
        if thread.IsValid():
            bounds = [item for item in active if item.thread == task.thread and item.status == 3]
            for index, frame in enumerate(thread):
                if index >= 256:
                    break
                candidates = [item for item in bounds if frame.GetCFA() < item.boundary]
                if not self.user_source(frame) or not candidates or min(candidates, key=lambda item: item.boundary).id != task.id:
                    continue
                self.process.SetSelectedThread(thread)
                thread.SetSelectedFrame(index)
                line = frame.GetLineEntry()
                return {"threadId": task.thread, "frameId": self.handles.put("frame", frame), "frameIndex": index,
                        "line": self.out_line(line.GetLine()), "source": self.make_source(line.GetFileSpec())}
        raise RequestError("the Dew task's native frame is unavailable")

    def begin_resume(self):
        self.handles.clear()
        self.exceptions.clear()
        self.state = "running"

    def resume_status(self, error, message):
        if error.Fail():
            if self.process.GetState() == self.lldb.eStateStopped:
                self.state = "stopped"
            self.cancel_plan()
            self.require_status(error, message)

    def continue_request(self, arguments, _):
        self.require_stopped()
        thread = self.engine_thread(arguments)
        if arguments.get("singleThread"):
            raise RequestError("Dew debugging resumes all native threads")
        self.cancel_plan()
        self.begin_resume()
        self.resume_status(self.process.Continue(), "LLDB could not resume the debuggee")
        self.after.append(("continued", {"threadId": thread.GetThreadID(), "allThreadsContinued": True}))
        return {"allThreadsContinued": True}

    def user_source(self, frame):
        if self.wasm_tasks and self.wasm_tasks.source_site(frame):
            return True
        line = frame.GetLineEntry()
        if not line.IsValid() or line.GetLine() == 0:
            return False
        path = self.source_map.local(line.GetFileSpec().fullpath or "").replace("\\", "/")
        return path.endswith((".dew", ".dw")) and (self.include_runtime or "/runtime/checked/" not in path)

    def position(self, frame):
        line = frame.GetLineEntry()
        return frame.GetCFA(), line.GetFileSpec().fullpath, line.GetLine(), self.line_column(line)

    def watch_statement_locations(self, thread, frame):
        # LLDB's native stepping can traverse all the entries on one source
        # line in a single operation. Catch actual entries on that line, in
        # either direction through the control-flow graph.
        if frame.GetCFA() in (0, self.lldb.LLDB_INVALID_ADDRESS) or not self.user_source(frame):
            return
        function = frame.GetFunction()
        unit = frame.GetCompileUnit()
        if not function.IsValid() or not unit.IsValid():
            return
        current = frame.GetLineEntry()
        source = Path(self.source_map.local(current.GetFileSpec().fullpath))
        row = current.GetLine()
        first = function.GetStartAddress().GetFileAddress() + function.GetPrologueByteSize()
        end = function.GetEndAddress().GetFileAddress()
        addresses = {}
        for index in range(unit.GetNumLineEntries()):
            line = unit.GetLineEntryAtIndex(index)
            if line.GetLine() != row:
                continue
            recorded = line.GetFileSpec().fullpath
            if not recorded or Path(self.source_map.local(recorded)) != source:
                continue
            address = line.GetStartAddress()
            pc = address.GetFileAddress()
            if first <= pc < end and pc < line.GetEndAddress().GetFileAddress():
                addresses[pc] = address
        if len(addresses) < 2:
            return
        for address in addresses.values():
            breakpoint = self.target.BreakpointCreateBySBAddress(address)
            if not breakpoint.IsValid() or not breakpoint.GetNumLocations():
                if breakpoint.IsValid():
                    self.target.BreakpointDelete(breakpoint.GetID())
                self.cancel_plan()
                raise RequestError("LLDB could not watch the Dew statement location")
            breakpoint.SetThreadID(thread.GetThreadID())
            self.statement_breakpoints.add(breakpoint.GetID())

    def task_root(self, thread):
        runtime = self.inspector.runtime
        frame = thread.GetFrameAtIndex(0)
        function = frame.GetFunction()
        if runtime is None or not function.IsValid() or not self.all_threads_stopped:
            return False
        self.inspector.reset()
        pc = function.GetStartAddress().GetLoadAddress(self.target)
        active, _, _ = runtime.tasks(history=False)
        same_thread = [item for item in active if item.status == 3 and item.thread == thread.GetThreadID() and
                       frame.GetCFA() < item.boundary]
        if not same_thread:
            return False
        task = min(same_thread, key=lambda item: item.boundary)
        if task.entry != pc or self.internal_breakpoint("task-complete", "dd_debug_task_completion") is None:
            return False
        self.plan = ("task-complete", task.id)
        return True

    def step_targets(self, arguments, _):
        self.require_stopped()
        frame = self.handles.get(arguments["frameId"], "frame")
        if self.wasm_tasks:
            site = self.wasm_tasks.spawn_site(frame, self.source_map) if frame.GetFrameID() == 0 else None
            if site is None:
                return {"targets": []}
            target = self.handles.put("wasm-step-target", (frame.GetThread().GetThreadID(), frame.GetCFA(), site.number))
            return {"targets": [{"id": target, "label": f"Enter spawned task {site.callee}"}]}
        runtime = self.inspector.runtime
        if runtime is None or frame.GetFrameID() != 0 or not self.user_source(frame):
            return {"targets": []}
        line = frame.GetLineEntry()
        path = Path(self.source_map.local(line.GetFileSpec().fullpath))
        if not path.is_file():
            return {"targets": []}
        with path.open(encoding="utf-8") as stream:
            source = stream.read(512 * 1024 + 1)
        if len(source) > 512 * 1024:
            return {"targets": []}
        lines = source.splitlines(keepends=True)
        row = line.GetLine() - 1
        if not 0 <= row < len(lines):
            return {"targets": []}
        # Debug locations use UTF-16 columns. Start at this statement, even
        # when another action shares the line or the spawn spans several lines.
        offset = 2 * max(0, self.line_column(line) - 1)
        statement = lines[row].encode("utf-16-le")[offset:].decode("utf-16-le", errors="ignore")
        if not statement.strip():
            return {"targets": []}
        layout = r"(?:\s|//[^\n]*\n)*"
        name = r"[A-Za-z_][A-Za-z_0-9]*"
        method = re.match(rf"\s*let\b{layout}{name}{layout}={layout}spawn\b{layout}({name}){layout}\(",
                          statement + "".join(lines[row + 1:]))
        if method is None:
            return {"targets": []}
        target = self.handles.put("step-target", (frame.GetThread().GetThreadID(), frame.GetCFA()))
        return {"targets": [{"id": target, "label": f"Enter spawned task {method[1]}"}]}

    def step(self, arguments, command):
        self.require_stopped()
        if arguments.get("singleThread"):
            raise RequestError("Dew stepping permits other native threads to make progress")
        if arguments.get("granularity", "statement") not in ("statement", "line"):
            raise RequestError("this Dew session supports source stepping")
        thread = self.engine_thread(arguments)
        thread_id = thread.GetThreadID()
        self.cancel_plan()
        if command == "stepIn" and "targetId" in arguments and self.wasm_tasks:
            wanted_thread, cfa, event = self.handles.get(arguments["targetId"], "wasm-step-target")
            if wanted_thread != thread_id:
                raise RequestError("task step target belongs to a different thread")
            self.plan = ("wasm-task-spawn", thread_id, (cfa, event))
            self.begin_resume()
            self.resume_status(self.process.Continue(), "LLDB could not follow the serial Dew task")
        elif command == "stepIn" and "targetId" in arguments:
            wanted_thread, cfa = self.handles.get(arguments["targetId"], "step-target")
            if wanted_thread != thread_id:
                raise RequestError("task step target belongs to a different thread")
            if self.internal_breakpoint("task-spawn", "dd_debug_task_announced") is None:
                raise RequestError("the Dew task announcement hook is unavailable")
            self.plan = ("task-spawn", thread_id, cfa)
            self.begin_resume()
            self.resume_status(self.process.Continue(), "LLDB could not follow the task spawn")
        elif command == "stepOut" and (self.wasm_task_root(thread) or self.task_root(thread)):
            self.begin_resume()
            self.resume_status(self.process.Continue(), "LLDB could not follow Dew task completion")
        else:
            frame = thread.GetFrameAtIndex(1 if command == "stepOut" else 0)
            position = self.position(frame) if frame.IsValid() else None
            self.plan = (command, thread_id, position, 0)
            if frame.IsValid() and arguments.get("granularity", "statement") == "statement":
                self.watch_statement_locations(thread, frame)
            self.begin_resume()
            error = self.lldb.SBError()
            if command == "next":
                thread.StepOver(self.lldb.eAllThreads, error)
            elif command == "stepIn":
                thread.StepInto(self.lldb.eAllThreads)
            else:
                thread.StepOut(error)
            self.resume_status(error, "LLDB could not step the debuggee")
        self.after.append(("continued", {"threadId": thread_id, "allThreadsContinued": True}))
        return {}

    def pause(self, arguments, _):
        if self.state == "stopped":
            return {}
        if self.state != "running":
            raise RequestError("no running Dew debuggee")
        thread_id = integer(arguments, "threadId", low=1, high=1 << 53)
        if thread_id not in self.native_threads and thread_id != self.process.GetProcessID():
            raise RequestError("unknown native thread")
        if self.pause_pending is None:
            self.pause_pending = thread_id
            if self.process.GetState() != self.lldb.eStateStopped:
                error = self.process.Stop()
                if error.Fail():
                    self.pause_pending = None
                    self.require_status(error, "LLDB could not pause the debuggee")
        return {}

    def cancel_plan(self):
        plan = self.plan
        self.plan = None
        for key in self.statement_breakpoints:
            self.target.BreakpointDelete(key)
        self.statement_breakpoints.clear()
        for role in ("task-spawn", "task-entry", "task-body", "task-complete", "wasm-task-entry"):
            self.remove_internal(role)
        if plan is not None and len(plan) == 4 and self.process.GetState() == self.lldb.eStateStopped:
            thread = self.process.GetThreadByID(plan[1])
            if thread.IsValid():
                # An interrupted LLDB step may still be queued. Index zero
                # is the base plan. There may be no remaining user step.
                result = self.lldb.SBCommandReturnObject()
                context = self.lldb.SBExecutionContext(thread)
                self.debugger.GetCommandInterpreter().HandleCommand("thread plan discard 1", context, result)

    def disconnect(self, arguments, _):
        if self.process and self.process.IsValid() and self.state != "exited":
            terminate = arguments.get("terminateDebuggee", self.owns_process)
            error = self.process.Kill() if terminate else self.process.Detach(False)
            self.require_status(error, "LLDB could not release the debuggee")
            if not terminate and self.state == "stopped" and self.macos_resume_identity is not None:
                # Xcode debugserver can detach successfully with its own SIGSTOP still pending.
                from .macos_process import resume_detached_process
                try:
                    resume_detached_process(self.pid, self.macos_resume_identity)
                except (OSError, ValueError) as failure:
                    self.writer.event("output", {"category": "console",
                                                 "output": f"Detached from Dew process. Resume check failed: {failure}\n"})
        if self.state != "exited":
            self.after.append(("terminated", {}))
        self.state = "disconnected"
        self.handles.clear()
        self.native_threads.clear()
        return {}

    def terminate(self, _, __):
        if not self.owns_process:
            raise RequestError("detach to release an attached Dew process")
        self.require_target()
        if self.process is None or not self.process.IsValid():
            raise RequestError("no Dew debuggee to terminate")
        self.require_status(self.process.Kill(), "LLDB could not terminate the debuggee")
        return {}

    def send_output(self, category, data, decoder, *, final=False):
        output = decoder.decode(data, final)
        if output or data:
            event = {"category": category, "output": output}
            if data:
                event["data"] = {"encoding": "base64", "bytes": base64.b64encode(data).decode("ascii")}
            self.writer.event("output", event)

    def output(self, *, final=False):
        for index, (category, stream, decoder) in enumerate(self.outputs):
            if sys.platform == "win32":
                # A reader opened before LLDB launches can still see EOF
                # after the target writes. Read a fresh handle at our offset.
                position, path = stream.tell(), stream.name
                stream.close()
                stream = open(path, "rb")
                self.outputs[index] = category, stream, decoder
                stream.seek(position)
            while data := stream.read(16384):
                self.send_output(category, data, decoder)
                if not final:
                    break
            if final:
                self.send_output(category, b"", decoder, final=True)

    def report_thread_changes(self, threads):
        previous = self.native_threads
        current = {}
        for thread in threads:
            thread_id = thread.GetThreadID()
            current[thread_id] = thread.GetName() or f"Thread {thread_id}"
        self.native_threads = current
        for changed in sorted(current.keys() - previous.keys()):
            self.writer.event("thread", {"reason": "started", "threadId": changed})
        for changed in sorted(previous.keys() - current.keys()):
            self.writer.event("thread", {"reason": "exited", "threadId": changed})

    def first_statement_address(self, address):
        function = address.GetFunction()
        module = address.GetModule()
        # CodeView declaration rows can share the body line. The first statement has initialized homes.
        base = module.GetObjectFileHeaderAddress().GetFileAddress()
        first = function.GetStartAddress().GetFileAddress() - base
        end = function.GetEndAddress().GetFileAddress() - base
        statement = min((rva for rva in self.inspector.columns if first <= rva < end), default=None)
        if statement is not None:
            return module.ResolveFileAddress(base + statement)
        return None

    def task_body_breakpoint(self, address):
        function = address.GetFunction()
        if function.IsValid() and self.column_module is not None:
            module = address.GetModule()
            if module.GetUUIDString() == self.column_module.GetUUIDString():
                address = self.first_statement_address(address)
                if address is None:
                    return None
                return self.internal_breakpoint("task-body", address=address)
        name = function.GetName() if function.IsValid() else ""
        if name:
            return self.internal_breakpoint("task-body", name)
        return self.internal_breakpoint("task-body", address=address)

    def task_breakpoint(self, role, thread):
        frame = thread.GetFrameAtIndex(0)
        if self.plan is None or self.plan[0] != role:
            return False
        if role == "task-spawn":
            _, owner, boundary = self.plan
            if thread.GetThreadID() != owner or not any(item.GetCFA() == boundary for item in thread):
                return False
            identity = self.inspector.argument(frame, 0)
            if identity == 0 or self.internal_breakpoint("task-entry", "dd_debug_task_entry") is None:
                raise RequestError("Dew cannot follow the selected task entry")
            self.remove_internal("task-spawn")
            self.plan = ("task-entry", identity)
        elif role == "task-entry":
            identity = self.inspector.argument(frame, 0)
            if identity != self.plan[1]:
                return False
            pc = self.inspector.argument(frame, 1)
            address = self.target.ResolveLoadAddress(pc)
            if not address.IsValid() or not address.GetLineEntry().IsValid():
                raise RequestError("Dew task entry has no executable source location")
            breakpoint = self.task_body_breakpoint(address)
            if breakpoint is None:
                raise RequestError("Dew task entry breakpoint did not resolve")
            self.target.FindBreakpointByID(breakpoint).SetThreadID(thread.GetThreadID())
            self.remove_internal("task-entry")
            self.plan = ("task-body", thread.GetThreadID())
        elif role == "task-complete":
            return self.inspector.argument(frame, 0) == self.plan[1]
        return role == "task-body"

    def logpoint(self, frame, template):
        if len(template) > 4096:
            return "<logpoint exceeds the length limit>"

        remaining = 32
        deadline = time.monotonic() + 0.2

        def format_part(match):
            nonlocal remaining
            remaining -= 1
            if remaining < 0 or time.monotonic() > deadline:
                return "<logpoint evaluation limit>"
            try:
                return text(self.evaluate_in_frame(frame, match[1]))[:512]
            except (ValueError, OSError, KeyError) as error:
                return f"<error: {str(error)[:256]}>"

        return re.sub(r"\{([^{}]*)\}", format_part, template)[:8192]

    def inspect_breakpoints(self, thread, ids, all_stopped):
        frame = thread.GetFrameAtIndex(0)
        roles = {role for role, entry in self.internal.items() if entry in ids}
        if self.wasm_tasks:
            try:
                task_stop = self.wasm_task_breakpoint(thread, frame, roles)
            except (ValueError, OSError) as error:
                return "step", str(error), []
        else:
            task_stop = None
        if "fault" in roles:
            try:
                code = self.inspector.argument(frame, 0) & 0xffffffff
            except (ValueError, OSError) as error:
                message = f"Dew checked failure code unavailable: {error}"
                self.exceptions[thread.GetThreadID()] = {
                    "exceptionId": "dew.checked.unavailable", "description": message, "breakMode": "always",
                }
                return "exception", message, []
            messages = (ROOT / "runtime/checked/messages.txt").read_text(encoding="utf-8").splitlines()
            description = messages[code] if code < len(messages) else f"checked runtime error {code}"
            self.exceptions[thread.GetThreadID()] = {
                "exceptionId": f"dew.checked.{code}", "description": description, "breakMode": "always",
            }
            return "exception", f"Dew checked failure {code}: {description}", []
        passing = []
        condition_error = ""
        for key in dict.fromkeys(ids):
            logical = self.breakpoints.get(key)
            if logical is None:
                continue
            logical.hits += 1
            if not hit_filter(logical.hit_condition, logical.hits):
                continue
            try:
                if logical.condition:
                    if not all_stopped:
                        raise InspectionError("other threads have not stopped")
                    result = self.evaluate_in_frame(frame, logical.condition)
                    if result.kind != "Bool":
                        raise EvaluationError("Dew breakpoint condition requires Bool")
                    if not result.data:
                        continue
                if logical.log_message:
                    message = self.logpoint(frame, logical.log_message) if all_stopped else "<partial native stop>"
                    self.writer.event("output", {"category": "console", "output": message + "\n"})
                    continue
            except (ValueError, OSError, KeyError) as error:
                condition_error = f"Dew breakpoint condition: {error}"
            passing.append(key)
        if passing:
            if "entry" in roles:
                self.remove_internal("entry")
            return "breakpoint", condition_error, passing
        if "entry" in roles:
            self.remove_internal("entry")
            return "entry", "", []
        if task_stop is not None:
            return "step", task_stop, []
        for role in ("task-spawn", "task-entry", "task-body", "task-complete"):
            if role in roles:
                try:
                    if self.task_breakpoint(role, thread):
                        return "step", "Dew task completed" if role == "task-complete" else "spawned Dew task", []
                except (ValueError, OSError) as error:
                    return "step", str(error), []
        if self.statement_breakpoints.intersection(ids) and self.plan is not None:
            _, thread_id, previous, _ = self.plan
            if previous is not None and thread.GetThreadID() == thread_id and frame.GetCFA() == previous[0]:
                # An exact statement stop requires no caller-line follow-up.
                return "step", None, []
        return None

    def wasm_task_breakpoint(self, thread, frame, roles):
        for number in sorted(int(role.partition(":")[2]) for role in roles if role.startswith("wasm-task:")):
            task = self.wasm_tasks.event(number, frame, self.wasm)
            if task and self.plan == ("wasm-task-spawn", thread.GetThreadID(), (frame.GetCFA(), number)):
                path, line = task.site.entry
                point = self.internal_breakpoint("wasm-task-entry", location=(self.source_map.local(path), line))
                if point is None:
                    raise RequestError("the serial Dew task entry location is unavailable")
                self.target.FindBreakpointByID(point).SetThreadID(thread.GetThreadID())
                self.plan = ("wasm-task-entry", task.id)
            if task and self.plan == ("wasm-task-complete", task.id) and task.state == "completed":
                return "Dew task completed"
        if "wasm-task-entry" in roles and self.wasm_tasks.running:
            task = self.wasm_tasks.running[-1]
            if self.plan == ("wasm-task-entry", task.id) and self.wasm_tasks.frame(task, thread):
                return "spawned Dew task"
        return None

    def wasm_task_root(self, thread):
        if not self.wasm_tasks or not self.wasm_tasks.running:
            return False
        task = self.wasm_tasks.running[-1]
        if task.thread != thread.GetThreadID():
            return False
        child = self.wasm_tasks.frame(task, thread)
        if child is None or child.GetFrameID() != 0:
            return False
        self.plan = ("wasm-task-complete", task.id)
        return True

    def complete_source_step(self, thread):
        if self.plan is None or len(self.plan) != 4:
            return False
        command, thread_id, previous, count = self.plan
        if thread_id != thread.GetThreadID() or count >= 32:
            return False
        frame = thread.GetFrameAtIndex(0)
        error = self.lldb.SBError()
        if not self.user_source(frame):
            thread.StepOut(error)
        elif command == "stepOut" and self.position(frame) == previous:
            thread.StepOver(self.lldb.eAllThreads, error)
        elif self.wasm and command == "stepIn" and self.position(frame) == previous:
            thread.StepInto(self.lldb.eAllThreads)
        else:
            return False
        if error.Fail():
            return False
        self.plan = command, thread_id, previous, count + 1
        return True

    def native_control_stop(self, thread, reason, number, message, opening):
        if not opening and self.pause_pending is None:
            return None
        if self.inspector.host == "windows":
            if opening and message == "Windows loader breakpoint":
                return "entry"
            if reason == self.lldb.eStopReasonSignal:
                signal = self.process.GetUnixSignals().GetSignalAsCString(number)
                if self.pause_pending is not None and (signal == "SIGSTOP" or message == "interrupt"):
                    return "pause"
                if not opening or signal != "SIGTRAP":
                    return None
            elif reason != self.lldb.eStopReasonException or not re.match(r"Exception 0x80000003\b", message):
                return None
            module = thread.GetFrameAtIndex(0).GetModule().GetFileSpec().GetFilename()
            if (module or "").casefold() != "ntdll.dll":
                return None
            # Both the native plugin and lldb-server report the initial system breakpoint.
            return "pause" if self.pause_pending is not None else "entry"
        if reason == self.lldb.eStopReasonSignal:
            signal = self.process.GetUnixSignals().GetSignalAsCString(number)
            if self.pause_pending is not None and signal in ("SIGINT", "SIGSTOP"):
                return "pause"
            if opening and signal == "SIGSTOP":
                return "entry"
        return None

    def native_exception_id(self, number, message):
        # Windows generic exceptions carry their code in LLDB's description.
        if self.inspector.host == "windows":
            code = re.match(r"Exception (0x[0-9a-fA-F]{8})\b", message)
            if code:
                return f"native.{code[1].lower()}"
        return f"native.{number}"

    def report_stop(self):
        engine = self.lldb
        generation = self.process.GetStopID()
        if generation == self.last_stop:
            return
        threads = list(self.process)
        # LLDB can still report a stopped state as the process resumes.
        # Thread enumeration is unavailable until the run lock permits reads.
        if (not threads or any(not thread.IsValid() for thread in threads) or
                self.process.GetStopID() != generation or self.process.GetState() != engine.eStateStopped):
            return
        opening = self.last_stop < 0
        self.last_stop = generation
        self.exceptions.clear()
        self.output()
        self.report_thread_changes(threads)
        all_stopped = all(thread.IsStopped() or thread.IsSuspended() for thread in threads)
        if all_stopped and not self.runtime_ready:
            try:
                self.inspector.start()
            except (ValueError, OSError) as error:
                self.writer.event("output", {"category": "console", "output": f"Dew runtime inspection unavailable: {error}\n"})
            self.runtime_ready = True
        reasons = []
        for thread in threads:
            reason = thread.GetStopReason()
            description = None
            if reason == engine.eStopReasonBreakpoint:
                ids = [thread.GetStopReasonDataAtIndex(index) for index in range(0, thread.GetStopReasonDataCount(), 2)]
                description = self.inspect_breakpoints(thread, ids, all_stopped)
            elif reason in (engine.eStopReasonSignal, engine.eStopReasonException):
                number = thread.GetStopReasonDataAtIndex(0)
                message = thread.GetStopDescription(256) or "native hardware exception"
                control = self.native_control_stop(thread, reason, number, message, opening)
                if control == "entry" and not self.owns_process and self.stop_on_entry:
                    description = "entry", "attached to Dew process", []
                elif control is None:
                    self.exceptions[thread.GetThreadID()] = {
                        "exceptionId": self.native_exception_id(number, message),
                        "description": message, "breakMode": "always",
                    }
                    description = "exception", message, []
            elif reason in (engine.eStopReasonPlanComplete, engine.eStopReasonTrace):
                description = "step", "", []
            elif reason not in (engine.eStopReasonNone, engine.eStopReasonInvalid):
                description = "pause", thread.GetStopDescription(256) or "", []
            if description is not None:
                reasons.append((thread, *description))
        if self.pause_pending is not None:
            requested = self.process.GetThreadByID(self.pause_pending)
            stopped = requested if requested.IsValid() else self.process.GetSelectedThread()
            reasons.append((stopped, "pause", "", []))
        if not reasons and not self.owns_process and self.stop_on_entry:
            reasons.append((self.process.GetSelectedThread(), "entry", "attached to Dew process", []))
        if not reasons and all_stopped:
            error = self.process.Continue()
            if error.Success():
                return
            reasons.append((self.process.GetSelectedThread(), "pause", error.GetCString() or "resume failed", []))
        if not reasons:
            reasons.append((self.process.GetSelectedThread(), "pause", "partial native stop", []))
        order = {"exception": 0, "breakpoint": 1, "entry": 2, "pause": 3, "step": 4}
        thread, reason, message, hit = min(reasons, key=lambda item: order[item[1]])
        if reason == "step" and message == "" and all_stopped and self.complete_source_step(thread):
            return
        self.cancel_plan()
        self.state = "stopped"
        self.all_threads_stopped = all_stopped
        self.pause_pending = None
        self.stop_on_entry = False
        self.stop_epoch += 1
        self.handles.clear()
        if thread.IsValid():
            self.process.SetSelectedThread(thread)
        body = {"reason": reason, "threadId": thread.GetThreadID(), "allThreadsStopped": all_stopped}
        if message:
            body["description"] = message
        if hit:
            body["hitBreakpointIds"] = hit
        self.writer.event("stopped", body)

    def poll(self):
        if self.process is None or self.state in ("disconnected", "exited", "configuring", "attach-failed"):
            return
        event = self.lldb.SBEvent()
        for _ in range(64):
            if not self.listener.GetNextEvent(event):
                break
            if self.lldb.SBBreakpoint.EventIsBreakpointEvent(event):
                self.report_breakpoint_change(event)
                continue
            if not self.lldb.SBProcess.EventIsProcessEvent(event):
                continue
            if self.lldb.SBProcess.GetProcessFromEvent(event).GetUniqueID() != self.process.GetUniqueID():
                continue
            state = self.lldb.SBProcess.GetStateFromEvent(event)
            if state == self.lldb.eStateStopped and not self.lldb.SBProcess.GetRestartedFromEvent(event):
                if self.process.GetState() == self.lldb.eStateStopped:
                    self.report_stop()
            elif state == self.lldb.eStateExited:
                self.output(final=True)
                self.state = "exited"
                self.handles.clear()
                self.native_threads.clear()
                self.writer.event("exited", {"exitCode": self.process.GetExitStatus()})
                self.writer.event("terminated", {})
                break
        if self.state != "exited":
            self.output()
            if self.state == "running" and self.process.GetState() == self.lldb.eStateStopped:
                self.report_stop()

    def close_output(self):
        for _, stream, _ in self.outputs:
            stream.close()
        self.outputs.clear()

    def close(self):
        if self.process and self.process.IsValid() and self.state not in ("exited", "disconnected"):
            if self.owns_process:
                error = self.process.Kill()
                if error and error.Fail():
                    print(f"dewdrop-debugger: Kill failed during close: {error.GetCString() or 'unknown error'}",
                          file=sys.stderr)
            else:
                error = self.process.Detach(False)
                if error and error.Fail():
                    print(f"dewdrop-debugger: Detach failed during close: {error.GetCString() or 'unknown error'}",
                          file=sys.stderr)
                    # Best-effort recovery: attempt resume + detach so attached inferior is not left stranded.
                    self.process.Continue()
                    retry = self.process.Detach(False)
                    if retry and retry.Fail():
                        print(f"dewdrop-debugger: Detach recovery failed: {retry.GetCString() or 'unknown error'}",
                              file=sys.stderr)
        self.close_output()
        self.temp.cleanup()
        self.lldb.SBDebugger.Destroy(self.debugger)


def configure_windows_server():
    bundled = Path(__file__).with_name("llvm") / "lldb-server.exe"
    configured = os.environ.get("LLDB_DEBUGSERVER_PATH")
    server = Path(configured).resolve() if configured else bundled
    if not server.is_file():
        raise RequestError("install Dew's Windows LLDB server or set LLDB_DEBUGSERVER_PATH to its executable")
    result = subprocess.run((server, "version"), capture_output=True, text=True, timeout=10)
    version = result.stderr.split(maxsplit=3)[:3]
    if result.returncode or version != ["lldb", "version", "23.1.3-dew-windows-control.3"]:
        raise RequestError("Windows debugging requires the LLDB 23.1.3 server with Dew's process-control fixes")
    os.environ["LLDB_DEBUGSERVER_PATH"] = str(server)


def import_lldb(executable):
    try:
        import lldb
    except ImportError:
        location = subprocess.run((executable, "-P"), check=True, capture_output=True, text=True, timeout=10).stdout.strip()
        if location:
            sys.path.insert(0, location)
        import lldb
    if not hasattr(lldb, "SBDebugger"):
        raise RequestError("LLDB Python bindings are unavailable")
    version = lldb.SBDebugger.GetVersionString()
    if re.search(r"\blldb version 23\.1\.3\b", version) is None:
        raise RequestError(f"Dew requires LLDB 23.1.3 Python bindings, found {version}")
    return lldb


def read_requests(stream, queue):
    try:
        while request := read_message(stream):
            queue.put(request)
        queue.put(None)
    except (ProtocolError, OSError) as error:
        queue.put(error)


def serve(lldb, writer):
    lldb.SBDebugger.Initialize()
    try:
        adapter = Adapter(lldb, writer)
        queue = Queue(maxsize=128)
        threading.Thread(target=read_requests, args=(Input(sys.stdin.fileno()), queue), daemon=True).start()
        try:
            while adapter.state != "disconnected":
                try:
                    message = queue.get(timeout=0.02)
                except Empty:
                    adapter.poll()
                    continue
                if message is None:
                    break
                if isinstance(message, Exception):
                    raise message
                adapter.dispatch(message)
                adapter.poll()
        finally:
            adapter.close()
    finally:
        lldb.SBDebugger.Terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lldb", default=os.environ.get("LLDB", "lldb"))
    parser.add_argument("--check-engine", action="store_true")
    args = parser.parse_args()
    try:
        with ExitStack() as resources:
            if not args.check_engine:
                stdout = sys.stdout.fileno()
                stream = resources.enter_context(os.fdopen(os.dup(stdout), "wb"))
                # Native diagnostics, including lldb-server's stdout, go to stderr.
                os.set_inheritable(stream.fileno(), False)
                os.dup2(sys.stderr.fileno(), stdout)
            try:
                lldb = import_lldb(args.lldb)
                if sys.platform == "win32":
                    configure_windows_server()
            except (ImportError, OSError, subprocess.SubprocessError, ValueError) as error:
                parser.exit(2, f"Dew debugger could not load LLDB: {error}\n")
            if args.check_engine:
                print(lldb.SBDebugger.GetVersionString())
            else:
                serve(lldb, Writer(stream))
    except (OSError, ProtocolError, RequestError) as error:
        parser.exit(2, f"Dew debugger: {error}\n")


if __name__ == "__main__":
    main()
