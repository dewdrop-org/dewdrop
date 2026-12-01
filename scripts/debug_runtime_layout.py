"""ABI for the Linux x86-64 Dew runtime inspection descriptor."""

from pathlib import Path
import struct
import tempfile
import zlib


SYMBOL = "dd_debug_descriptor_v1"
MAGIC = b"DEWRT001"
VERSION = 1
FEATURE_OWNER = 1
FEATURE_TASKS = 2
HEADER = struct.Struct("<8s6I3Q")

# The checked context and scratch slots are owned by runtime/checked. The
# inspection state is allocated only for runtime inspection builds.
LAYOUT = {
    "context_size": 339456,
    "context_progress": 60,
    "context_scratch_top": 0,
    "context_arena_top": 4,
    "scratch_slots": 512,
    "scratch_count": 80,
    "arena_slots": 3072,
    "arena_count": 256,
    "slot_size": 32,
    "slot_length": 0,
    "slot_generation": 4,
    "slot_identity": 8,
    "slot_capacity": 12,
    "slot_address": 16,
    "slot_extent": 24,
    "root_base": 128,
    "root_count": 8,
    "root_size": 32,
    "root_address": 0,
    "root_length": 8,
    "root_stride": 12,
    "root_capacity": 16,
    "root_committed": 20,
    "root_reserved": 24,
    "code_flags": 16,
    "code_generation": 20,
    "code_storage": 24,
    "code_extent": 65536,
    "state_size": 64 + (896 + 128) * 80,
    "state_sequence": 0,
    "state_lock": 4,
    "state_owner_tid": 8,
    "state_owner_boundary": 16,
    "state_next_task": 24,
    "state_history_next": 32,
    "state_history_used": 36,
    "state_history_dropped": 40,
    "state_overflow": 48,
    "state_active_watermark": 52,
    "state_active": 64,
    "state_active_count": 896,
    "state_history": 64 + 896 * 80,
    "state_history_count": 128,
    "task_size": 80,
    "task_id": 0,
    "task_parent": 8,
    "task_entry": 16,
    "task_context": 24,
    "task_boundary": 32,
    "task_thread": 40,
    "task_status": 44,
    "task_input": 48,
    "task_result": 52,
    "task_arity": 56,
    "task_slot": 60,
    "task_enclosing": 64,
    "task_site": 72,
    "task_runtime_index": 28,
}
TABLE = struct.Struct(f"<{len(LAYOUT)}I")
DESCRIPTOR_BYTES = HEADER.size + TABLE.size
ABI = zlib.crc32(TABLE.pack(*LAYOUT.values()))

MUTATION_ENTRIES = (
    "dd_restore", "dd_array", "dd_object", "dd_replace", "dd_copy", "dd_region", "dd_set", "dd_push",
    "dd_set64", "dd_push64", "dd_borrow_array", "dd_array_ref", "dd_view_set", "dd_view_set64",
    "dd_view_push", "dd_view_push64", "dd_ref_set", "dd_ref_set64", "dd_reserve", "dd_emit",
    "dd_code_alloc", "dd_code_write_stub", "dd_code_publish", "dd_code_unlease", "dd_code_release",
    "ds_bytes_reserve", "ds_base64_encode", "ds_base64_decode", "ds_hex_encode", "ds_hex_decode",
    "ds_file_read", "ds_json_scan", "ds_json_compact", "ds_json_string", "ds_json_quote",
    "ds_url_parse", "ds_time_iso", "ds_tcp_read", "ds_http_request",
    "ds_compiler_append_code", "ds_compiler_copy_words", "ds_compiler_append_tape_row",
)


def storage_sections(tasks):
    state = (".balign 64", ".globl dd_debug_state", ".hidden dd_debug_state",
             "dd_debug_state:", f".zero {LAYOUT['state_size']}")
    descriptor = (
        ".balign 8", f".globl {SYMBOL}", f".hidden {SYMBOL}", f".type {SYMBOL},@object", f"{SYMBOL}:",
        ".ascii \"DEWRT001\"",
        f".long {DESCRIPTOR_BYTES}, {VERSION}, {ABI}, 8, 1, {FEATURE_OWNER | (FEATURE_TASKS if tasks else 0)}",
        ".quad dd_checked_state, dd_debug_state, dd_debug_checked_fault",
        ".long " + ", ".join(str(value) for value in LAYOUT.values()),
        f".size {SYMBOL}, .-{SYMBOL}",
    )
    return state, descriptor


def assembly_constants():
    return tuple(f"-DDEW_DEBUG_{name.upper()}={value}" for name, value in LAYOUT.items())


def write_mutation_wrappers(work):
    include = work / "debug-mutation-entries.inc"
    include.write_text("".join(f"checked_mutation {name}\n" for name in MUTATION_ENTRIES), encoding="ascii")


def dew_layout(cache):
    path = cache / f"runtime-debug-layout-{ABI:08x}.dew"
    contents = "".join(f"fn debug_layout_{name}() -> U32 {{ {value}u32 }}\n"
                       for name, value in LAYOUT.items() if name.startswith(("state_", "task_")))
    if not path.is_file() or path.read_text(encoding="ascii") != contents:
        with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=cache, delete=False) as staged:
            staged.write(contents)
        Path(staged.name).replace(path)
    return path
