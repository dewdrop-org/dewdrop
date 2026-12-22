"""ABI for the 64-bit native Dew runtime inspection descriptor."""

from pathlib import Path
import re
import struct
import tempfile
import zlib


SYMBOL = "dd_debug_descriptor_v1"
MAGIC = b"DEWRT001"
VERSION = 1
FEATURE_OWNER = 1
FEATURE_TASKS = 2
HEADER = struct.Struct("<8s6I3Q")

_LAYOUT_CONST_RE = re.compile(r"^pub const RT_LAYOUT_([A-Z0-9_]+): U32 = (\d+)u32\s*$")


def _load_layout_from_runtime_dew() -> dict[str, int]:
    """Parse the canonical 58-word runtime inspection layout from dewbug/src/runtime.dew."""
    script_dir = Path(__file__).resolve().parent
    candidates = (
        script_dir.parent / "dewbug" / "src" / "runtime.dew",
        script_dir / "dewbug_runtime.dew",
    )
    source = next((p for p in candidates if p.is_file()), candidates[0])
    layout: dict[str, int] = {}
    for line in source.read_text(encoding="utf-8").splitlines():
        match = _LAYOUT_CONST_RE.match(line)
        if match:
            layout[match.group(1).lower()] = int(match.group(2))
    if len(layout) != 58:
        raise RuntimeError(f"Expected 58 RT_LAYOUT_* constants in {source}, found {len(layout)}")
    return layout


# The checked context and scratch slots are owned by runtime/checked. The
# inspection state is allocated only for runtime inspection builds.
LAYOUT = _load_layout_from_runtime_dew()
TABLE = struct.Struct(f"<{len(LAYOUT)}I")
DESCRIPTOR_BYTES = HEADER.size + TABLE.size
ABI = zlib.crc32(TABLE.pack(*LAYOUT.values()))

MUTATION_ENTRIES = (
    "dd_restore", "dd_array", "dd_array_u8", "dd_object", "dd_replace", "dd_copy", "dd_region", "dd_set", "dd_push",
    "dd_set64", "dd_push64", "dd_borrow_array", "dd_array_ref", "dd_view_set", "dd_view_set64",
    "dd_view_push", "dd_view_push64", "dd_ref_set", "dd_ref_set64", "dd_reserve", "dd_emit",
    "dd_code_alloc", "dd_code_write_stub", "dd_code_publish", "dd_code_unlease", "dd_code_release",
    "ds_bytes_reserve", "ds_bytes_append_zeros", "ds_bytes_truncate",
    "ds_bytes_append_slice", "ds_bytes_fill", "ds_bytes_patch_slice", "ds_bytes_ascii_case",
    "ds_base64_encode", "ds_base64_decode", "ds_hex_encode", "ds_hex_decode",
    "ds_file_read", "ds_json_scan", "ds_json_compact", "ds_json_string", "ds_json_quote", "ds_json_quote_slice",
    "ds_url_parse", "ds_time_iso", "ds_tcp_read", "ds_http_request",
    "ds_compiler_append_code", "ds_compiler_copy_words", "ds_compiler_append_tape_row",
    "ds_hash_init", "ds_hash_put_u64", "ds_hash_remove_u64", "ds_hash_clear", "ds_hash_reserve",
    "ds_hash_keys_u64", "ds_hash_values_u64", "ds_hash_str_put_small", "ds_hash_str_remove_small",
    "ds_hash_str_put_bytes", "ds_hash_str_inc_bytes", "ds_hash_str_remove_bytes", "ds_hash_str_compact",
    "ds_lru_init", "ds_lru_probe", "ds_lru_get", "ds_lru_get_or_put", "ds_lru_put", "ds_lru_remove", "ds_lru_clear",
    "ds_intern_init", "ds_intern_small", "ds_intern_bytes", "ds_intern_resolve",
    "ds_deque_init", "ds_deque_clear", "ds_deque_push_back", "ds_deque_push_front",
    "ds_deque_pop_front", "ds_deque_pop_back", "ds_deque_drain_front", "ds_deque_set", "ds_deque_rotate_left", "ds_deque_rotate_right",
    "ds_heap_init", "ds_heap_clear", "ds_heap_push", "ds_heap_pop", "ds_heap_push_pop",
    "ds_heap_replace", "ds_heap_from_array",
    "ds_btree_init", "ds_btree_clear", "ds_btree_put", "ds_btree_remove",
    "ds_btree_range_keys", "ds_btree_range_entries",
    "ds_dsu_init", "ds_dsu_find", "ds_dsu_union", "ds_dsu_connected", "ds_dsu_comp_size",
    "ds_dsu_add", "ds_dsu_reset",
    "ds_fenwick_init", "ds_fenwick_from_array", "ds_fenwick_add", "ds_fenwick_set",
    "ds_trie_init", "ds_trie_put_bytes", "ds_trie_remove_bytes",
    "ds_bitset_init", "ds_bitset_clear", "ds_bitset_fill", "ds_bitset_set", "ds_bitset_reset",
    "ds_bitset_toggle", "ds_bitset_binop",
    "ds_bloom_init", "ds_bloom_insert_u64", "ds_bloom_insert_bytes", "ds_bloom_clear", "ds_bloom_union",
    "ds_slotmap_init", "ds_slotmap_insert", "ds_slotmap_set", "ds_slotmap_remove", "ds_slotmap_remove_or", "ds_slotmap_clear",
    "ds_sort_u8", "ds_sort_u32", "ds_sort_i32", "ds_sort_u64", "ds_sort_i64",
    "ds_nth_u64", "ds_nth_i64", "ds_dedup_u64", "ds_dedup_u32",
    "dd_push_words", "dd_set_words", "dd_get_words", "dd_array_truncate", "dd_array_reserve",
)


def _layout_values_for(max_scratch_slots=256):
    values = list(LAYOUT.values())
    if max_scratch_slots != 256:
        lg = min(max_scratch_slots, 64)
        sm = max_scratch_slots - lg
        arena_off = 512 + (max_scratch_slots << 5)
        large_off = (arena_off + 8192 + 63) & ~63
        small_off = large_off + (lg << 10)
        arena_data_off = small_off + (sm << 7)
        values[0] = arena_data_off + 262144
        values[5] = max_scratch_slots
        values[6] = arena_off
    return values


def storage_sections(tasks, host, max_scratch_slots=256):
    prefix = "_" if host == "macos" else ""
    state_name = prefix + "dd_debug_state"
    symbol = prefix + SYMBOL
    state = (".balign 64", f".globl {state_name}", f"{state_name}:", f".zero {LAYOUT['state_size']}")
    descriptor = (
        ".balign 8", f".globl {symbol}", f"{symbol}:",
        ".ascii \"DEWRT001\"",
        f".long {DESCRIPTOR_BYTES}, {VERSION}, {ABI}, 8, 1, {FEATURE_OWNER | (FEATURE_TASKS if tasks else 0)}",
        f".quad {prefix}dd_checked_state, {state_name}, {prefix}dd_debug_checked_fault",
        ".long " + ", ".join(str(value) for value in _layout_values_for(max_scratch_slots)),
    )
    if host == "linux":
        state = (*state[:2], f".hidden {state_name}", *state[2:])
        descriptor = (*descriptor[:2], f".hidden {symbol}", f".type {symbol},@object",
                      *descriptor[2:], f".size {symbol}, .-{symbol}")
    elif host == "macos":
        descriptor = (".section __DATA_CONST,__const", *descriptor)
    return state, descriptor


def assembly_constants():
    return tuple(f"-DDEW_DEBUG_{name.upper()}={value}" for name, value in LAYOUT.items())


def write_mutation_wrappers(work, *, desktop=None):
    include = work / "debug-mutation-entries.inc"
    if desktop:
        prefix = "_" if desktop == "macos" else ""
        entries = (f"checked_mutation {prefix}{name}, {prefix}dew_debug_impl_{name}\n" for name in MUTATION_ENTRIES)
    else:
        entries = (f"checked_mutation {name}\n" for name in MUTATION_ENTRIES)
    include.write_text("".join(entries), encoding="ascii")


def dew_layout(cache):
    path = cache / f"runtime-debug-layout-{ABI:08x}.dew"
    contents = "".join(f"fn debug_layout_{name}() -> U32 {{ returns(r => r == {value}u32) {value}u32 }}\n"
                       for name, value in LAYOUT.items() if name.startswith(("state_", "task_")))
    if not path.is_file() or path.read_text(encoding="ascii") != contents:
        with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=cache, delete=False) as staged:
            staged.write(contents)
        Path(staged.name).replace(path)
    return path
