"""Read Dew type tables and decode already-read aggregate payload bytes."""

import json
import re
import struct


TYPE_MAGIC = b"DEWTYP01"
MAX_TYPE_BYTES = 16 * 1024 * 1024
MAX_TYPES = 4096
HANDLE_TYPE = re.compile(r"DewHandle_([0-9a-f]{16})_([1-9][0-9]{0,9})\Z")
VECTOR_ELEMENTS = {
    "V128": ("U8", 1, 7), "I8x16": ("I8", 1, 5), "U8x16": ("U8", 1, 7),
    "I16x8": ("I16", 2, 5), "U16x8": ("U16", 2, 7), "F16x8": ("F16", 2, 4),
    "I32x4": ("I32", 4, 5), "U32x4": ("U32", 4, 7), "F32x4": ("F32", 4, 4),
    "I64x2": ("I64", 8, 5), "U64x2": ("U64", 8, 7), "F64x2": ("F64", 8, 4),
}


def encode_types(namespace, layouts):
    payload = json.dumps({"namespace": namespace, "types": layouts}, separators=(",", ":")).encode("utf-8")
    if len(payload) > MAX_TYPE_BYTES:
        raise ValueError("Dew type table exceeds its size limit")
    return TYPE_MAGIC + struct.pack("<I", len(payload)) + payload


def read_type_tables(data):
    tables = {}
    start = 0
    while start < len(data):
        if data[start:start + 8] != TYPE_MAGIC or len(data) - start < 12:
            raise ValueError("invalid Dew type table header")
        size, = struct.unpack_from("<I", data, start + 8)
        end = start + 12 + size
        if size > MAX_TYPE_BYTES or end > len(data):
            raise ValueError("invalid Dew type table extent")
        try:
            table = json.loads(data[start + 12:end].decode("utf-8"))
        except (ValueError, UnicodeError, RecursionError) as error:
            raise ValueError("invalid Dew type table JSON") from error
        if not isinstance(table, dict):
            raise ValueError("invalid Dew type table object")
        namespace, layouts = table.get("namespace"), table.get("types")
        if (not isinstance(namespace, str) or not re.fullmatch(r"[0-9a-f]{16}", namespace) or
                not isinstance(layouts, dict) or len(layouts) > MAX_TYPES):
            raise ValueError("invalid Dew type table identity")
        if tables.setdefault(namespace, layouts) != layouts:
            raise ValueError("conflicting Dew type tables")
        start = end
    return tables


def handle_type(name):
    match = HANDLE_TYPE.fullmatch(name)
    return match.groups() if match else None


def decode_aggregate(layouts, key, data, *, indirect=None, checked=None, limit=4096):
    """Decode a bounded payload. An optional reader resolves recursive handles."""
    remaining = limit

    def decode(layout_key, payload, depth):
        nonlocal remaining
        if remaining <= 0 or depth > 128:
            raise ValueError("Dew aggregate exceeds the inspection limit")
        remaining -= 1
        layout = layouts.get(str(layout_key))
        if layout is None:
            raise ValueError("unknown Dew aggregate type")
        if len(payload) != layout["size"]:
            raise ValueError("incorrect Dew aggregate payload size")
        forms = layout["forms"]
        kind = layout["kind"]
        tag = int.from_bytes(payload[:4], "little") if kind == 2 else 0
        if kind not in (1, 2, 3, 8):
            raise ValueError("expected a packed Dew aggregate type")
        if not 0 <= tag < len(forms):
            raise ValueError(f"invalid Dew variant tag {tag}")
        form = forms[tag]
        fields = {}
        for field in form["fields"]:
            offset, size = field["offset"], field["size"]
            if size < 0 or not 0 <= offset <= len(payload) or size > len(payload) - offset:
                raise ValueError("Dew field exceeds its aggregate payload")
            remaining -= 1
            if remaining < 0:
                raise ValueError("Dew aggregate exceeds the inspection limit")
            contents = payload[offset:offset + size]
            if field["indirect"]:
                handle = int.from_bytes(contents, "little")
                value = {"unavailable": "checked storage is required"} if indirect is None else decode(
                    field["type"], indirect(field["type"], handle), depth + 1)
            elif field["encoding"] == 258:
                handle = int.from_bytes(contents, "little")
                value = {"unavailable": "checked storage is required"} if checked is None else checked(
                    field["type"], handle)
            elif field["type"]:
                value = decode(field["type"], contents, depth + 1)
            else:
                value = scalar(field["encoding"], contents)
            fields[field["name"]] = value
        if kind == 2:
            return {"variant": form["name"], "tag": tag, "fields": fields}
        return fields

    return decode(key, data, 0)


def scalar(encoding, data):
    if encoding == 4 and len(data) in (2, 4, 8):
        return struct.unpack({2: "<e", 4: "<f", 8: "<d"}[len(data)], data)[0]
    if encoding == 5:
        return int.from_bytes(data, "little", signed=True)
    if encoding == 7:
        return int.from_bytes(data, "little")
    if encoding == 2 and data in (b"\0", b"\1"):
        return data == b"\1"
    if encoding == 128 and data == b"\0":
        return "()"
    if encoding == 257:
        return {"unavailable": "checked storage is required"}
    raise ValueError("invalid Dew scalar encoding or value")
