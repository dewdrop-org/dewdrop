"""Frame and checked-value inspection through the read-only LLDB API."""

from pathlib import Path
import struct

from debug_runtime_layout import SYMBOL
from dew_debug_runtime import ArrayValue, InspectionError, Runtime
from dew_debug_types import VECTOR_ELEMENTS, handle_type, read_type_tables, scalar
from native_image import debug_image, pe_columns

from .evaluate import EvaluationError, Value


SIGNED_TYPES = {"char", "signed char", "short", "int", "long", "long long", "__int128"}
UNSIGNED_TYPES = {"unsigned char", "unsigned short", "unsigned int", "unsigned long",
                  "unsigned long long", "unsigned __int128"}
FLOAT_NAMES = {"float": "F32", "double": "F64", "__fp16": "F16"}
INTEGER_ARGUMENTS = {62: ("rdi", "rsi"), 183: ("x0", "x1"), 243: ("a0", "a1")}


def integer_argument(machine, frame, index):
    return frame.FindRegister(INTEGER_ARGUMENTS[machine][index]).GetValueAsUnsigned()


class Handles:
    def __init__(self):
        self.items = {}
        self.next = 1

    def clear(self):
        self.items.clear()

    def put(self, kind, value):
        if len(self.items) >= 8192 or self.next >= 1 << 31:
            raise InspectionError("Dew debugger handle limit exceeded")
        key = self.next
        self.next += 1
        self.items[key] = (kind, value)
        return key

    def get(self, key, kind):
        if type(key) is not int or key not in self.items or self.items[key][0] != kind:
            raise InspectionError("stale or invalid debugger handle")
        return self.items[key][1]


class Inspector:
    def __init__(self, lldb, target, program):
        self.lldb = lldb
        self.target = target
        self.program = Path(program)
        image = self.program.read_bytes()
        self.host, self.machine, layouts = debug_image(image)
        self.layouts = read_type_tables(layouts)
        self.columns = pe_columns(image) if self.host == "windows" else {}
        self.reads = 0
        self.bytes_read = 0
        self.read_limit = 0
        self.byte_limit = 0
        self.runtime = None

    def reset(self, evaluation=False):
        self.reads = 0
        self.bytes_read = 0
        self.read_limit = 64 if evaluation else 4096
        self.byte_limit = 16384 if evaluation else 1024 * 1024

    def read_memory(self, address, count):
        self.reads += 1
        self.bytes_read += count
        if self.reads > self.read_limit or self.bytes_read > self.byte_limit:
            raise InspectionError("Dew debugger memory read budget exhausted")
        error = self.lldb.SBError()
        data = self.target.GetProcess().ReadMemory(address, count, error)
        if error.Fail():
            raise OSError(error.GetCString())
        return data

    def argument(self, frame, index):
        return integer_argument(self.machine, frame, index)

    def start(self):
        self.reset()
        symbols = self.target.FindSymbols(SYMBOL)
        if symbols.GetSize() == 0:
            return
        if symbols.GetSize() != 1:
            raise InspectionError("ambiguous Dew runtime inspection descriptor")
        address = symbols.GetContextAtIndex(0).GetSymbol().GetStartAddress().GetLoadAddress(self.target)
        self.runtime = Runtime(self.read_memory, address)

    def native(self, frame, source):
        source.SetPreferDynamicValue(self.lldb.eNoDynamicValues)
        source.SetPreferSyntheticValue(False)
        type_name = source.GetTypeName() or "unknown"
        if source.GetError().Fail():
            raise InspectionError(source.GetError().GetCString() or "Dew value unavailable")
        if handle := handle_type(type_name.removeprefix("struct ")):
            if self.runtime is None:
                raise InspectionError("Dew checked value needs an inspection build")
            namespace, key = handle
            layouts = self.layouts.get(namespace)
            if layouts is None or key not in layouts:
                raise InspectionError("Dew checked value type table is missing")
            context = self.runtime.context(frame.GetThread().GetThreadID(), frame.GetCFA())
            raw = self.unsigned(source.GetChildMemberWithName("handle") if self.host == "windows" else source)
            return self.checked(context, layouts, key, self.runtime.value(context, layouts, key, raw))
        canonical = source.GetType().GetCanonicalType().GetName() or type_name
        width = source.GetByteSize()
        if canonical == "bool":
            return Value("Bool", bool(self.unsigned(source)))
        if type_name == "Unit":
            return Value("Unit", "()")
        if canonical in SIGNED_TYPES or canonical in UNSIGNED_TYPES:
            return self.numeric(source, canonical, width)
        if canonical in FLOAT_NAMES:
            data = source.GetData()
            error = self.lldb.SBError()
            if width == 8:
                value = data.GetDouble(error, 0)
            elif width == 4:
                value = data.GetFloat(error, 0)
            else:
                bits = data.GetUnsignedInt16(error, 0)
                value = struct.unpack("<e", bits.to_bytes(2, "little"))[0]
            if error.Fail():
                raise InspectionError(error.GetCString() or "Dew float unavailable")
            return Value(FLOAT_NAMES[canonical], value)
        if width == 16 and (vector := VECTOR_ELEMENTS.get(type_name)):
            lane_type, lane_width, encoding = vector
            error = self.lldb.SBError()
            data = source.GetData().ReadRawData(error, 0, width)
            if error.Fail() or len(data) != width:
                raise InspectionError(error.GetCString() or "Dew vector lanes are unavailable")

            def lane(index):
                start = index * lane_width
                return Value(lane_type, scalar(encoding, data[start:start + lane_width]))

            elements = width // lane_width
            return Value(type_name, f"{elements} lanes", index=lane, count=elements)
        if width == 16 and "vector_type(" in canonical:
            elements = source.GetNumChildren()
            if not 0 < elements <= 16:
                raise InspectionError("Dew vector lanes are unavailable")
            return Value(type_name, f"{elements} lanes", index=lambda index: self.native(frame, source.GetChildAtIndex(index)),
                         count=elements)
        rendered = source.GetValue()
        if rendered is None:
            raise InspectionError("Dew value unavailable")
        return Value(type_name, rendered)

    def unsigned(self, source):
        error = self.lldb.SBError()
        number = source.GetValueAsUnsigned(error, 0)
        if error.Fail():
            raise InspectionError(error.GetCString() or "Dew value unavailable")
        return number

    def numeric(self, source, canonical, width):
        if width not in (1, 2, 4, 8):
            raise InspectionError("unsupported Dew scalar width")
        if canonical in SIGNED_TYPES:
            error = self.lldb.SBError()
            number = source.GetValueAsSigned(error, 0)
            if error.Fail():
                raise InspectionError(error.GetCString() or "Dew signed value unavailable")
            return Value(f"I{width * 8}", number)
        return Value(f"U{width * 8}", self.unsigned(source))

    def checked(self, context, layouts, key, decoded, runtime=None):
        runtime = self.runtime if runtime is None else runtime
        layout = layouts[str(key)]
        kind = layout["kind"]
        if isinstance(decoded, ArrayValue):
            member = layout["forms"][0]["fields"][0]

            def element(index):
                _, values = runtime.checked_page(context, layouts, key, decoded.handle, index, 1)
                return self.member(context, layouts, member, values[0], runtime)

            def elements_page(start, count):
                _, values = runtime.checked_page(context, layouts, key, decoded.handle, start, count)
                return [self.member(context, layouts, member, item, runtime) for item in values]

            return Value("Ref<Array>" if decoded.borrowed else "Array", f"{decoded.length} elements",
                         index=element, count=decoded.length, page=elements_page)
        if kind == 6:
            element = layout["forms"][0]["fields"][0]
            return self.member(context, layouts, element, decoded, runtime)
        if kind == 7:
            children = {name: Value("U64" if isinstance(value, int) else "State", value)
                        for name, value in decoded.items()}
            return self.object("CodeLease" if layout["selector"] else "CodePage", decoded["state"], children)
        variant = decoded["tag"] if kind == 2 else 0
        fields = decoded["fields"] if kind == 2 else decoded
        children = {entry["name"]: self.member(context, layouts, entry, fields[entry["name"]], runtime)
                    for entry in layout["forms"][variant]["fields"]}
        if kind == 2:
            children = {"tag": Value("U32", variant), **children}
        label = layout["name"] or "Tuple"
        return self.object(label, decoded["variant"] if kind == 2 else label, children)

    def member(self, context, layouts, entry, data, runtime=None):
        if entry["type"]:
            return self.checked(context, layouts, entry["type"], data, runtime)
        encoding = entry["encoding"]
        if encoding == 2:
            return Value("Bool", data)
        if encoding == 128:
            return Value("Unit", data)
        if encoding in (4, 5, 7):
            prefix = {4: "F", 5: "I", 7: "U"}[encoding]
            return Value(f"{prefix}{8 * entry['size']}", data)
        raise InspectionError("opaque Dew runtime member is unavailable")

    @staticmethod
    def object(kind, rendered, children):
        def get(name):
            if name not in children:
                raise EvaluationError(f"Dew value has no field {name!r}")
            return children[name]

        return Value(kind, rendered, field=get, names=tuple(children))

    def resolve(self, frame, name):
        value = frame.FindVariable(name, self.lldb.eNoDynamicValues)
        if not value.IsValid():
            raise EvaluationError(f"unknown Dew binding {name!r}")
        return self.native(frame, value)
