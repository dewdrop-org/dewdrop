"""Pinned Wasmtime host control and read-only guest memory inspection."""

from dataclasses import dataclass
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys

from dew_debug_runtime import InspectionError, Runtime
from dew_debug_types import handle_type
from wasm_debug import FAULT_MEMORY, image_model, image_types

from .inspection import Inspector


VERSION = "wasmtime 51.0.1 (af889753a 2026-12-04)"
HOST_ARGUMENTS = ("run", "-C", "cache=n", "-C", "parallel-compilation=n", "-W", "multi-memory=y",
                  "-D", "debug-info=y", "-O", "opt-level=0")
HOST_ENVIRONMENT = {"TOKIO_WORKER_THREADS": "1"}


@dataclass(frozen=True)
class Memory:
    instance: int
    index: int
    stop: int


class WasmRuntime(Runtime):
    """Dew checked storage uses offsets into this instance's runtime memory."""

    def __init__(self, read_memory, root_memory):
        self.read_memory = read_memory
        self.root_memory = root_memory
        self.owner = int.from_bytes(self.bytes(40, 4), "little")
        if self.owner < 65536 or self.owner % 65536 or not int.from_bytes(self.bytes(self.owner + 48, 8), "little"):
            raise InspectionError("no live Dew WASI context owns this frame")

    def root_reader(self, selector, storage, reserved, committed):
        if storage != 0:
            raise InspectionError("invalid Wasm root storage offset")
        return self.root_memory(selector, committed)


class WasmtimeInspector(Inspector):
    def __init__(self, lldb, program, executable=None):
        if sys.platform != "linux" or platform.machine() != "x86_64":
            raise ValueError("the Dew Wasmtime debugger requires Linux x86-64")
        if executable is not None and (not isinstance(executable, str) or not executable):
            raise ValueError("wasmtime must name a Wasmtime executable")
        located = shutil.which(executable or "wasmtime")
        if located is None:
            raise ValueError(f"install {VERSION} or specify its path with wasmtime")
        self.executable = Path(located).resolve(strict=True)
        try:
            version = subprocess.run((self.executable, "--version"), check=True, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, timeout=5, text=True).stdout.strip()
        except (subprocess.SubprocessError, OSError) as error:
            raise ValueError("could not identify the Wasmtime debug host") from error
        if version != VERSION:
            raise ValueError(f"expected {VERSION}, found {version!r}")
        self.lldb = lldb
        self.program = program
        image = program.read_bytes()
        self.model = image_model(image)
        self.layouts = image_types(image)
        self.host = "wasmtime"
        self.columns = {}
        self.runtime = None

    def launch_arguments(self, arguments):
        image = self.program.read_bytes()
        if image_model(image) != self.model or image_types(image) != self.layouts:
            raise ValueError("the linked Dew Wasm command changed during the debug session")
        return [*HOST_ARGUMENTS, str(self.program), *arguments]

    def start(self):
        pass

    def argument(self, frame, index):
        if index != 0:
            raise InspectionError("unknown Wasmtime runtime hook argument")
        return self.boundary_value(frame, FAULT_MEMORY)

    def boundary_value(self, frame, identity):
        self.reset()
        identity = tuple(identity)
        memory = next((memory for memory, module, name in self.memories(frame) if (module, name) == identity), None)
        if memory is None:
            raise InspectionError("the linked Wasm command has no runtime boundary record")
        return int.from_bytes(self.read_guest_memory(memory, 0, 4), "little")

    def native(self, frame, source):
        type_name = source.GetTypeName() or ""
        handle = handle_type(type_name)
        if handle is None:
            return super().native(frame, source)
        namespace, key = handle
        layouts = self.layouts.get(namespace)
        if layouts is None or key not in layouts:
            raise InspectionError("Dew Wasm checked value type table is missing")
        memories = {(module, name): identity for identity, module, name in self.memories(frame)}
        memory = memories.get(("rt", "memory"))
        if memory is None:
            raise InspectionError("the linked Wasm command has no Dew checked runtime memory")
        source.SetPreferSyntheticValue(False)
        source.SetPreferDynamicValue(self.lldb.eNoDynamicValues)
        def root_memory(selector, committed):
            roots = self.model["roots"]
            if not 0 <= selector < len(roots):
                raise InspectionError("the linked Wasm command has no matching Dew root memory")
            root = memories["app", roots[selector]]
            _, length = self.memory_bounds(root)
            if committed > length:
                raise InspectionError("Dew root extent exceeds its Wasm memory")
            return lambda address, size: self.read_guest_memory(root, address, size)

        runtime = WasmRuntime(lambda address, size: self.read_guest_memory(memory, address, size), root_memory)
        raw = self.unsigned(source)
        return self.checked(runtime.owner, layouts, key, runtime.value(runtime.owner, layouts, key, raw), runtime)

    def instance(self, frame):
        vmctx = frame.FindVariable("__vmctx", self.lldb.eNoDynamicValues)
        vmctx.SetPreferSyntheticValue(False)
        if not vmctx.IsValid() or vmctx.GetTypeName() != "WasmtimeVMContext *":
            raise InspectionError("select a stopped Wasm guest frame")
        address = self.unsigned(vmctx)
        if not address or self.read_memory(address, 4) != b"core":
            raise InspectionError("invalid Wasmtime guest instance")
        return address

    def memories(self, frame):
        instance = self.instance(frame)
        stop = self.target.GetProcess().GetStopID()
        return tuple((Memory(instance, index, stop), namespace, name)
                     for index, (namespace, name) in enumerate(self.model["memories"]))

    def memory_bounds(self, memory):
        if memory.stop != self.target.GetProcess().GetStopID():
            raise InspectionError("stale Wasmtime memory handle")
        # Wasmtime v51.0.1 VMOffsets on 64-bit hosts. The linked command has
        # zero imported memories, so the defined-memory pointer array begins
        # at VMContext + 48. Each definition contains the current base/length.
        cell, = struct.unpack("<Q", self.read_memory(memory.instance + 48 + memory.index * 8, 8))
        if not cell:
            raise InspectionError("Wasmtime memory definition is unavailable")
        base, length = struct.unpack("<QQ", self.read_memory(cell, 16))
        if not base and length or length > 1 << 32:
            raise InspectionError("invalid Wasmtime memory extent")
        return base, length

    def read_guest_memory(self, memory, offset, count):
        base, length = self.memory_bounds(memory)
        if offset > length or count > length - offset:
            raise InspectionError("read outside the selected Wasm memory")
        return self.read_memory(base + offset, count) if count else b""
