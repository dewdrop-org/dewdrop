#!/usr/bin/env node
// Thin ESM Language Server Protocol (LSP 3.17) stdio server for Dew.
// Delegates all lexing, analysis, position mapping, and queries directly to
// the Dew-compiled `wasm32-js` module (`dew-language.mjs`).

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { compileWithWasm, resolveCompilerWasmPath } from './dewdrop-wasm.mjs';
import { resolveDewbugWasmPath } from './dewbug-wasm.mjs';

export const SEMANTIC_TOKEN_TYPES = [
  'comment',
  'keyword',
  'type',
  'struct',
  'enum',
  'enumMember',
  'function',
  'parameter',
  'variable',
  'property',
  'number',
  'string',
  'operator',
  'macro',
  'typeParameter',
];

export const SEMANTIC_TOKEN_MODIFIERS = [
  'declaration',
  'readonly',
  'defaultLibrary',
  'modification',
];

const DIAGNOSTIC_MESSAGES = {
  1: ['E001', 'Unterminated string literal'],
  2: ['E002', 'Invalid escape sequence in string literal (valid: \\n, \\r, \\t, \\0, \\\\, \\", \\\', \\xHH, \\u{H})'],
  3: ['E003', 'Invalid numeric literal or suffix (Dew supports decimal/0x/0b integers, decimal floats, and u8/i8/u16/i16/i32/u32/i64/u64/usize/isize/f32/f64)'],
  4: ['E004', 'Unterminated block comment /* ... */'],
  5: ['E005', '`import` is not part of Dew; package files share a flat scope and external symbols use `extern`'],
  6: ['E006', 'Unclosed delimiter'],
  7: ['E007', 'Function declaration requires an explicit `-> ReturnType`'],
  8: ['E008', 'Unknown directive; supported directives are `#feature(...)`, `#locality(...)`, `#repr(...)`, `#align(...)`, `#non_zero`, and `#section(...)`'],
  9: ['E009', 'Named fields and variants are separated by newlines or `;`, not `,`'],
  10: ['E010', 'Duplicate top-level declaration name in package'],
  11: ['E011', 'Unresolved identifier'],
  12: ['E012', 'Unknown field or variant on type'],
  13: ['E013', 'Unexpected closing delimiter'],
  14: ['E014', 'Unsupported scalar type (Dew supports U8, I8, U16, I16, I32, U32, I64, U64, USize, ISize, F32, F64, Bool, Unit)'],
  15: ['W001', 'Too many arguments for your chosen target will cause function arguments to spill. Please consider using up to 6 parameters for this function.'],
  16: ['E015', 'Functions support at most 32 parameters'],
  17: ['E016', 'Constant names must start with an uppercase letter (A-Z)'],
  18: ['E017', '`guard` statements must appear at the top of a function body'],
  19: ['E018', '`guard` statement requires `panic` or `return` after its condition'],
  20: ['E019', '`guard` condition must be pure (no mutations, allocations, loops, `unsafe`, `assert`, `spawn`, or impure calls)'],
  21: ['E020', '`guard ... panic` is not allowed in `freestanding;` modules'],
};

const BUILTIN_COMPLETIONS = {
  // Valid Dew scalar, container, prelude, and SIMD vector types (1..36)
  1: ['U8', 25, '8-bit unsigned integer'],
  2: ['I8', 25, '8-bit signed integer'],
  3: ['U16', 25, '16-bit unsigned integer'],
  4: ['I16', 25, '16-bit signed integer'],
  5: ['I32', 25, '32-bit signed integer'],
  6: ['U32', 25, '32-bit unsigned integer'],
  7: ['I64', 25, '64-bit signed integer'],
  8: ['U64', 25, '64-bit unsigned integer'],
  9: ['USize', 25, 'Pointer-sized unsigned integer'],
  10: ['ISize', 25, 'Pointer-sized signed integer'],
  11: ['F32', 25, '32-bit IEEE 754 float'],
  12: ['F64', 25, '64-bit IEEE 754 float'],
  13: ['Bool', 25, 'Boolean (`true` | `false`)'],
  14: ['Unit', 25, 'Empty unit type'],
  15: ['String', 25, 'UTF-8 byte string'],
  16: ['Array', 25, 'Array<T>'],
  17: ['Ref', 25, 'Ref<T> checked reference'],
  18: ['Option', 13, 'Option<T> (Some | None)'],
  19: ['Result', 13, 'Result<T, E> (Ok | Err)'],
  20: ['V128', 25, '128-bit untyped SIMD vector'],
  21: ['I8x16', 25, '16-lane signed 8-bit SIMD vector'],
  22: ['U8x16', 25, '16-lane unsigned 8-bit SIMD vector'],
  23: ['U8x32', 25, '32-lane unsigned 8-bit AVX2 vector'],
  24: ['I16x8', 25, '8-lane signed 16-bit SIMD vector'],
  25: ['U16x8', 25, '8-lane unsigned 16-bit SIMD vector'],
  26: ['I32x4', 25, '4-lane signed 32-bit SIMD vector'],
  27: ['U32x4', 25, '4-lane unsigned 32-bit SIMD vector'],
  28: ['I32x8', 25, '8-lane signed 32-bit AVX2 vector'],
  29: ['U32x8', 25, '8-lane unsigned 32-bit AVX2 vector'],
  30: ['I64x2', 25, '2-lane signed 64-bit SIMD vector'],
  31: ['U64x2', 25, '2-lane unsigned 64-bit SIMD vector'],
  32: ['U64x4', 25, '4-lane unsigned 64-bit AVX2 vector'],
  33: ['F16x8', 25, '8-lane IEEE 754 FP16 SIMD vector'],
  34: ['F32x4', 25, '4-lane IEEE 754 FP32 SIMD vector'],
  35: ['F64x2', 25, '2-lane IEEE 754 FP64 SIMD vector'],
  36: ['F64x4', 25, '4-lane IEEE 754 FP64 AVX2 vector'],
  // General scope builtins, intrinsics, prelude constructors, and keywords (40..98)
  40: ['assert', 3, 'fn assert(cond: Bool) -> Unit'],
  41: ['black_box', 3, 'fn black_box<T>(value: T) -> T'],
  42: ['u32_pair', 3, 'fn u32_pair(lo: U32, hi: U32) -> U64'],
  43: ['u32_low', 3, 'fn u32_low(v: U64) -> U32'],
  44: ['u32_high', 3, 'fn u32_high(v: U64) -> U32'],
  45: ['u32_from_u8', 3, 'fn u32_from_u8(v: U8) -> U32'],
  46: ['u64_from_u32', 3, 'fn u64_from_u32(v: U32) -> U64'],
  47: ['u32_from_u64_trunc', 3, 'fn u32_from_u64_trunc(v: U64) -> U32'],
  48: ['usize_from_u32', 3, 'fn usize_from_u32(v: U32) -> USize'],
  49: ['u64_from_usize', 3, 'fn u64_from_usize(v: USize) -> U64'],
  50: ['f32_sqrt', 3, 'fn f32_sqrt(v: F32) -> F32'],
  51: ['f64_sqrt', 3, 'fn f64_sqrt(v: F64) -> F64'],
  52: ['ref_get', 3, 'fn ref_get<T>(r: Ref<T>) -> T'],
  53: ['ref_set', 3, 'fn ref_set<T>(r: Ref<T>, value: T) -> Unit'],
  54: ['array_ref', 3, 'fn array_ref<T>(arr: Array<T>, index: U32) -> Ref<T>'],
  55: ['array_length', 3, 'fn array_length<T>(arr: Array<T>) -> U32'],
  56: ['reinterpret', 3, 'fn reinterpret::<T>(value: V) -> T'],
  57: ['sizeof', 3, 'fn sizeof::<T>() -> USize'],
  58: ['alignof', 3, 'fn alignof::<T>() -> USize'],
  59: ['strideof', 3, 'fn strideof::<T>() -> USize'],
  60: ['paddingof', 3, 'fn paddingof::<T>() -> USize'],
  61: ['offsetof', 3, 'fn offsetof::<T>(field: String) -> USize'],
  62: ['field_alignof', 3, 'fn field_alignof::<T>(field: String) -> USize'],
  63: ['target_pointer_width', 3, 'fn target_pointer_width() -> USize'],
  64: ['target_is_little_endian', 3, 'fn target_is_little_endian() -> Bool'],
  65: ['raw_read', 3, 'unsafe fn raw_read::<T>(addr: USize) -> T'],
  66: ['raw_write', 3, 'unsafe fn raw_write::<T>(addr: USize, val: T) -> Unit'],
  67: ['raw_read_unaligned', 3, 'unsafe fn raw_read_unaligned::<T>(addr: USize) -> T'],
  68: ['raw_write_unaligned', 3, 'unsafe fn raw_write_unaligned::<T>(addr: USize, val: T) -> Unit'],
  69: ['raw_read_volatile', 3, 'unsafe fn raw_read_volatile::<T>(addr: USize) -> T'],
  70: ['raw_write_volatile', 3, 'unsafe fn raw_write_volatile::<T>(addr: USize, val: T) -> Unit'],
  71: ['raw_mem_copy', 3, 'unsafe fn raw_mem_copy(dst: USize, src: USize, bytes: USize) -> Unit'],
  72: ['raw_mem_move', 3, 'unsafe fn raw_mem_move(dst: USize, src: USize, bytes: USize) -> Unit'],
  73: ['raw_mem_set', 3, 'unsafe fn raw_mem_set(dst: USize, byte: U8, bytes: USize) -> Unit'],
  74: ['addr_of', 3, 'fn addr_of(binding) -> USize'],
  75: ['addr_of_mut', 3, 'fn addr_of_mut(var_binding) -> USize'],
  76: ['fn_ptr', 3, 'fn fn_ptr(name) -> fn(...) -> ...'],
  77: ['fn_ptr_address', 3, 'fn fn_ptr_address(f) -> USize'],
  78: ['fn_ptr_from_addr', 3, 'unsafe fn fn_ptr_from_addr::<FnTy>(addr: USize) -> FnTy'],
  79: ['atomic_load', 3, 'unsafe fn atomic_load::<T>(addr: USize, ord: U32) -> T'],
  80: ['atomic_store', 3, 'unsafe fn atomic_store::<T>(addr: USize, val: T, ord: U32) -> Unit'],
  81: ['atomic_xchg', 3, 'unsafe fn atomic_xchg::<T>(addr: USize, val: T, ord: U32) -> T'],
  82: ['atomic_fetch_add', 3, 'unsafe fn atomic_fetch_add::<T>(addr: USize, val: T, ord: U32) -> T'],
  83: ['atomic_fetch_sub', 3, 'unsafe fn atomic_fetch_sub::<T>(addr: USize, val: T, ord: U32) -> T'],
  84: ['atomic_cas', 3, 'unsafe fn atomic_cas::<T>(addr: USize, expected: T, desired: T, succ: U32, fail: U32) -> T'],
  85: ['compiler_fence', 3, 'fn compiler_fence(ord: U32) -> Unit'],
  86: ['memory_fence', 3, 'fn memory_fence(ord: U32) -> Unit'],
  87: ['simd_splat', 3, 'fn simd_splat<V>(lane) -> V'],
  88: ['simd_extract', 3, 'fn simd_extract(v, lane: U32)'],
  89: ['simd_replace', 3, 'fn simd_replace(v, lane: U32, val)'],
  90: ['Some', 20, 'Option::Some(value)'],
  91: ['None', 20, 'Option::None'],
  92: ['Ok', 20, 'Result::Ok(value)'],
  93: ['Err', 20, 'Result::Err(error)'],
  94: ['guard', 14, 'Top-of-function pure guard precondition'],
  95: ['spawn', 14, 'Spawn lexically scoped task'],
  96: ['join', 14, 'Join lexically scoped task'],
  97: ['match', 14, 'Exhaustive pattern match expression'],
  98: ['unsafe', 14, 'Explicit unsafe block or function'],
  // Built-in members (101..103)
  101: ['len', 5, 'Length (U32)'],
  102: ['push', 2, 'Append element to Array<T>'],
  103: ['length', 5, 'Length (U32)'],
  // Prelude enum variants (110..113)
  110: ['Some', 20, 'Some(T)'],
  111: ['None', 20, 'None'],
  112: ['Ok', 20, 'Ok(T)'],
  113: ['Err', 20, 'Err(E)'],
  // Directives after `#` (120..125)
  120: ['feature', 14, '#feature(expr) — Conditional compilation guard'],
  121: ['locality', 14, '#locality("group_id") — Native code-placement hint'],
  122: ['repr', 14, '#repr(C | packed | transparent) — Native layout representation'],
  123: ['align', 14, '#align(N) — Power-of-two alignment override (up to 65536)'],
  124: ['non_zero', 14, '#non_zero — Non-zero scalar invariant for zero-niche Option<T>'],
  125: ['section', 14, '#section("name") — Place static item in named ELF section'],
};

const BUILTIN_SIGNATURES = {
  assert: 'fn assert(cond: Bool) -> Unit',
  black_box: 'fn black_box<T>(value: T) -> T',
  u32_pair: 'fn u32_pair(lo: U32, hi: U32) -> U64',
  u32_low: 'fn u32_low(value: U64) -> U32',
  u32_high: 'fn u32_high(value: U64) -> U32',
  u32_from_u8: 'fn u32_from_u8(value: U8) -> U32',
  f32_sqrt: 'fn f32_sqrt(value: F32) -> F32',
  f64_sqrt: 'fn f64_sqrt(value: F64) -> F64',
  ref_get: 'fn ref_get<T>(reference: Ref<T>) -> T',
  ref_set: 'fn ref_set<T>(reference: Ref<T>, value: T) -> Unit',
  array_ref: 'fn array_ref<T>(array: Array<T>, index: U32) -> Ref<T>',
  array_length: 'fn array_length<T>(array: Array<T>) -> U32',
  sizeof: 'fn sizeof::<T>() -> USize',
  alignof: 'fn alignof::<T>() -> USize',
  strideof: 'fn strideof::<T>() -> USize',
  paddingof: 'fn paddingof::<T>() -> USize',
  offsetof: 'fn offsetof::<T>(field_name: String) -> USize',
  field_alignof: 'fn field_alignof::<T>(field_name: String) -> USize',
  target_pointer_width: 'fn target_pointer_width() -> USize',
  target_is_little_endian: 'fn target_is_little_endian() -> Bool',
  raw_read: 'unsafe fn raw_read::<T>(addr: USize) -> T',
  raw_write: 'unsafe fn raw_write::<T>(addr: USize, val: T) -> Unit',
  raw_read_unaligned: 'unsafe fn raw_read_unaligned::<T>(addr: USize) -> T',
  raw_write_unaligned: 'unsafe fn raw_write_unaligned::<T>(addr: USize, val: T) -> Unit',
  raw_read_volatile: 'unsafe fn raw_read_volatile::<T>(addr: USize) -> T',
  raw_write_volatile: 'unsafe fn raw_write_volatile::<T>(addr: USize, val: T) -> Unit',
  raw_mem_copy: 'unsafe fn raw_mem_copy(dst: USize, src: USize, bytes: USize) -> Unit',
  raw_mem_move: 'unsafe fn raw_mem_move(dst: USize, src: USize, bytes: USize) -> Unit',
  raw_mem_set: 'unsafe fn raw_mem_set(dst: USize, byte: U8, bytes: USize) -> Unit',
  addr_of: 'fn addr_of(binding) -> USize',
  addr_of_mut: 'fn addr_of_mut(var_binding) -> USize',
  fn_ptr: 'fn fn_ptr(function_name) -> fn(...) -> ...',
  fn_ptr_address: 'fn fn_ptr_address(fn_ptr_val) -> USize',
  fn_ptr_from_addr: 'unsafe fn fn_ptr_from_addr::<FnTy>(addr: USize) -> FnTy',
  atomic_load: 'unsafe fn atomic_load::<T>(addr: USize, ord: U32) -> T',
  atomic_store: 'unsafe fn atomic_store::<T>(addr: USize, val: T, ord: U32) -> Unit',
  atomic_xchg: 'unsafe fn atomic_xchg::<T>(addr: USize, val: T, ord: U32) -> T',
  atomic_fetch_add: 'unsafe fn atomic_fetch_add::<T>(addr: USize, val: T, ord: U32) -> T',
  atomic_fetch_sub: 'unsafe fn atomic_fetch_sub::<T>(addr: USize, val: T, ord: U32) -> T',
  atomic_fetch_and: 'unsafe fn atomic_fetch_and::<T>(addr: USize, val: T, ord: U32) -> T',
  atomic_fetch_or: 'unsafe fn atomic_fetch_or::<T>(addr: USize, val: T, ord: U32) -> T',
  atomic_fetch_xor: 'unsafe fn atomic_fetch_xor::<T>(addr: USize, val: T, ord: U32) -> T',
  atomic_cas: 'unsafe fn atomic_cas::<T>(addr: USize, expected: T, desired: T, succ_ord: U32, fail_ord: U32) -> T',
  compiler_fence: 'fn compiler_fence(ord: U32) -> Unit',
  memory_fence: 'fn memory_fence(ord: U32) -> Unit',
  simd_splat: 'fn simd_splat<V>(lane_value) -> V',
  simd_extract: 'fn simd_extract(vec, lane: U32) -> Lane',
  simd_replace: 'fn simd_replace(vec, lane: U32, value) -> V',
  simd_add: 'fn simd_add(a, b) -> V',
  simd_sub: 'fn simd_sub(a, b) -> V',
  simd_mul: 'fn simd_mul(a, b) -> V',
  simd_div: 'fn simd_div(a, b) -> V',
  simd_sum: 'fn simd_sum(vec) -> Lane',
  reinterpret: 'fn reinterpret::<Target>(value) -> Target',
};

const BUILTIN_DOCS = {
  U8: '8-bit unsigned integer (`0..=255`).',
  I8: '8-bit signed two\'s-complement integer (`-128..=127`).',
  U16: '16-bit unsigned integer (`0..=65535`).',
  I16: '16-bit signed two\'s-complement integer (`-32768..=32767`).',
  I32: '32-bit signed two\'s-complement integer.',
  U32: '32-bit unsigned integer.',
  I64: '64-bit signed two\'s-complement integer.',
  U64: '64-bit unsigned integer.',
  USize: 'Pointer-sized unsigned integer (64-bit on x86_64/aarch64/riscv64, 32-bit on wasm32).',
  ISize: 'Pointer-sized signed integer (64-bit on x86_64/aarch64/riscv64, 32-bit on wasm32).',
  F32: '32-bit IEEE 754 floating-point number.',
  F64: '64-bit IEEE 754 floating-point number.',
  Bool: 'Boolean value (`true` or `false`).',
  Unit: 'Unit type with a single empty value.',
  String: 'Immutable UTF-8 byte sequence (`s.len`, `s[i]`).',
  Array: 'Growable checked array `Array<T>` (`a.len`, `a.push(v)`, `a[i]`).',
  Ref: 'Generational checked handle `Ref<T>` or `Ref<Array<T>>`.',
  Option: 'Prelude enum `enum Option<t> { None; Some(t) }`. Uses zero-niche single-word lowering for `#non_zero` types and `fn(...) -> ...` pointers.',
  Result: 'Prelude enum `enum Result<t, e> { Ok(t); Err(e) }`.',
  Some: 'Prelude `Option::Some(value)` constructor.',
  None: 'Prelude `Option::None` unit variant.',
  Ok: 'Prelude `Result::Ok(value)` constructor.',
  Err: 'Prelude `Result::Err(error)` constructor.',
  V128: '128-bit untyped SIMD register value.',
  F16x8: '8-lane IEEE 754 binary16 (FP16) 128-bit SIMD vector.',
  U8x32: '32-lane unsigned 8-bit 256-bit SIMD vector (x86-64-v3 AVX2).',
  I32x8: '8-lane signed 32-bit 256-bit SIMD vector (x86-64-v3 AVX2).',
  U32x8: '8-lane unsigned 32-bit 256-bit SIMD vector (x86-64-v3 AVX2).',
  U64x4: '4-lane unsigned 64-bit 256-bit SIMD vector (x86-64-v3 AVX2).',
  F64x4: '4-lane IEEE 754 FP64 256-bit SIMD vector (x86-64-v3 AVX2).',
  assert: 'Traps (native exit code `70`) if condition is `false`.',
  black_box: 'Optimization barrier for `bench` blocks; prevents constant folding and dead-code elimination.',
  u32_pair: 'Packs two `U32` values into one `U64` (`lo` in low 32 bits, `hi` in high 32 bits).',
  u32_low: 'Extracts the lower 32 bits of a `U64` as `U32`.',
  u32_high: 'Extracts the upper 32 bits of a `U64` as `U32`.',
  u32_from_u8: 'Zero-extends a `U8` byte to `U32`.',
  ref_get: 'Reads the current value through a checked `Ref<T>` handle.',
  ref_set: 'Writes a new value through a checked `Ref<T>` handle.',
  sizeof: 'Compile-time byte size of `T` as `USize`.',
  alignof: 'Compile-time minimum byte alignment of `T` as `USize`.',
  strideof: 'Compile-time array element stride of `T` as `USize`.',
  paddingof: 'Compile-time total internal and tail padding bytes in `T` as `USize`.',
  offsetof: 'Compile-time byte offset of named field in struct `T` as `USize`.',
  field_alignof: 'Compile-time alignment of named field in struct `T` as `USize`.',
  target_pointer_width: 'Compile-time target pointer width in bits (`64` or `32`) as `USize`.',
  target_is_little_endian: 'Compile-time target endianness flag (`Bool`).',
  raw_read: 'Unsafe typed load of `T` from aligned raw address `addr: USize`.',
  raw_write: 'Unsafe typed store of `val: T` to aligned raw address `addr: USize`.',
  raw_read_unaligned: 'Unsafe unaligned typed load of `T` from raw address `addr: USize`.',
  raw_write_unaligned: 'Unsafe unaligned typed store of `val: T` to raw address `addr: USize`.',
  raw_read_volatile: 'Unsafe volatile typed load of `T` (MMIO / hardware registers).',
  raw_write_volatile: 'Unsafe volatile typed store of `val: T` (MMIO / hardware registers).',
  raw_mem_copy: 'Unsafe non-overlapping bulk memory copy (`dst`, `src`, `bytes`).',
  raw_mem_move: 'Unsafe overlap-safe bulk memory copy (`dst`, `src`, `bytes`).',
  raw_mem_set: 'Unsafe bulk memory fill (`dst`, `byte: U8`, `bytes`).',
  addr_of: 'Returns the stack/static byte address (`USize`) of a binding.',
  addr_of_mut: 'Returns the mutable byte address (`USize`) of a `var` or `static mut` binding.',
  fn_ptr: 'Obtains a typed function pointer `fn(...) -> ...` for a named function.',
  fn_ptr_address: 'Converts a typed function pointer to its numeric `USize` address.',
  fn_ptr_from_addr: 'Unsafe conversion from numeric `USize` address to typed function pointer `FnTy`.',
  atomic_load: 'Unsafe hardware atomic load (`ORDER_RELAXED=0`, `ORDER_ACQUIRE=1`, `ORDER_SEQ_CST=4`).',
  atomic_store: 'Unsafe hardware atomic store (`ORDER_RELAXED=0`, `ORDER_RELEASE=2`, `ORDER_SEQ_CST=4`).',
  atomic_xchg: 'Unsafe hardware atomic exchange returning the previous value.',
  atomic_fetch_add: 'Unsafe hardware atomic fetch-and-add returning the previous value.',
  atomic_fetch_sub: 'Unsafe hardware atomic fetch-and-sub returning the previous value.',
  atomic_fetch_and: 'Unsafe hardware atomic fetch-and-AND returning the previous value.',
  atomic_fetch_or: 'Unsafe hardware atomic fetch-and-OR returning the previous value.',
  atomic_fetch_xor: 'Unsafe hardware atomic fetch-and-XOR returning the previous value.',
  atomic_cas: 'Unsafe hardware atomic compare-and-swap returning the observed value.',
  compiler_fence: 'Compiler memory-reordering barrier with ordering constant `ord`.',
  memory_fence: 'Hardware memory fence instruction with ordering constant `ord`.',
  '#feature': 'Conditional compilation directive `#feature(expr)` evaluated against `target`, `os`, `runtime`, `vectors_enabled`, `profile`, and `-D` flags.',
  '#locality': 'Native code-placement hint `#locality("group_id")` grouping hot functions together in `.text`.',
  '#repr': 'Native ABI layout attribute: `#repr(C)`, `#repr(packed)`, or `#repr(transparent)`.',
  '#align': 'Raises struct or `static` alignment to power-of-two `N` (up to `65536`).',
  '#non_zero': 'Marks a single-field scalar wrapper as non-zero, enabling single-word zero-niche `Option<T>`.',
  '#section': 'Places a `static` or `static mut` item into the named ELF section (e.g. `.bss.page_tables`).',
  guard: 'Top-of-function pure precondition `guard <pure Bool> panic` or `guard <pure Bool> return [expr]`.',
  unsafe: 'Explicit `unsafe { ... }` block or `unsafe fn` context required for raw memory, atomics, `#non_zero`, and privileged CPU intrinsics.',
  static: 'Module-level static storage declaration (`static [mut] NAME: Type = zeroed | uninit | const_expr`).',
  opaque: 'Hides a struct or enum\'s constructors and fields outside its defining module (`pub opaque struct/enum`).',
  uninit: 'Leaves stack `var` or `static` storage uninitialized.',
  zeroed: 'Zero-initializes stack `var` or `static` storage.',
  spawn: 'Spawns a lexically scoped task (`let t = spawn worker(arg)`).',
  join: 'Joins a lexically scoped task handle (`let r = join t`).',
  freestanding: 'Marks a module as freestanding (no checked runtime calls, traps, or managed allocations).',
};

function declKindToCompletionKind(k) {
  switch (k) {
    case 1: case 5: return 3; // Function
    case 2: return 22; // Struct
    case 3: return 13; // Enum
    case 4: return 25; // TypeParameter / Type alias
    case 7: return 5; // Field
    case 8: return 20; // EnumMember
    case 10: return 21; // Constant (const)
    case 11: return 6; // Variable (static)
    case 13: return 14; // Keyword/Directive
    case 26: return 25; // Generic TypeParameter
    default: return 6; // Variable
  }
}

function declKindToSymbolKind(k) {
  switch (k) {
    case 1: case 5: case 6: return 12; // Function
    case 2: return 23; // Struct
    case 3: return 10; // Enum
    case 4: return 26; // TypeParameter / Type alias
    case 7: return 8; // Field
    case 8: return 22; // EnumMember
    case 9: return 2; // Module (extern block)
    case 10: return 14; // Constant (const)
    case 11: return 13; // Variable (static)
    default: return 13; // Variable
  }
}

function makeRange(sl, sc, el, ec) {
  return {
    start: { line: sl, character: sc },
    end: { line: el, character: ec },
  };
}

function utf16PositionToOffset(text, pos) {
  let line = 0;
  let i = 0;
  const n = text.length;
  while (i < n && line < pos.line) {
    const ch = text.charCodeAt(i);
    if (ch === 13) {
      i += (i + 1 < n && text.charCodeAt(i + 1) === 10) ? 2 : 1;
      line += 1;
    } else if (ch === 10) {
      i += 1;
      line += 1;
    } else {
      i += 1;
    }
  }
  return Math.min(n, i + pos.character);
}

export function applyFormatPlan(sourceText, ops) {
  const sourceBytes = Buffer.from(sourceText, 'utf8');
  if (ops.length === 0) {
    return { changed: sourceBytes.length > 0, bytes: Buffer.alloc(0), text: '' };
  }
  if (ops.length === 2 && ops[0] === 0 && ops[1] === sourceBytes.length) {
    return { changed: false, bytes: sourceBytes, text: sourceText };
  }
  let total = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      total += b - a;
    } else {
      const spaces = a & 0x7fffffff;
      total += (b === 10 ? 1 : b === 20 ? 2 : 0) + spaces;
    }
  }
  const out = Buffer.allocUnsafe(total);
  let dst = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      if (b > a) {
        sourceBytes.copy(out, dst, a, b);
        dst += b - a;
      }
    } else {
      const spaces = a & 0x7fffffff;
      if (b === 10) {
        out[dst++] = 10;
      } else if (b === 20) {
        out[dst++] = 10;
        out[dst++] = 10;
      }
      if (spaces > 0) {
        out.fill(32, dst, dst + spaces);
        dst += spaces;
      }
    }
  }
  const text = out.toString('utf8');
  return { changed: text !== sourceText, bytes: out, text };
}

function endPositionOfText(text) {
  let line = 0;
  let lastLineStart = 0;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text.charCodeAt(i);
    if (ch === 13) {
      if (i + 1 < text.length && text.charCodeAt(i + 1) === 10) i += 1;
      line += 1;
      lastLineStart = i + 1;
    } else if (ch === 10) {
      line += 1;
      lastLineStart = i + 1;
    }
  }
  return { line, character: text.length - lastLineStart };
}

export function applyContentChanges(text, changes) {
  let current = text;
  for (const change of changes) {
    if (!change.range) {
      current = change.text;
    } else {
      const start = utf16PositionToOffset(current, change.range.start);
      const end = utf16PositionToOffset(current, change.range.end);
      current = current.slice(0, start) + change.text + current.slice(end);
    }
  }
  return current;
}

function cleanDocComment(raw) {
  if (!raw) return '';
  return raw
    .split(/\r?\n/)
    .map((line) => line.replace(/^\s*\/\/\/?\s?/, ''))
    .join('\n')
    .trim();
}

function splitSignatureParams(sig) {
  const open = sig.indexOf('(');
  if (open < 0) return [];
  let depth = 0;
  let close = -1;
  for (let i = open; i < sig.length; i += 1) {
    const ch = sig[i];
    if (ch === '(' || ch === '<' || ch === '[') depth += 1;
    else if (ch === ')' || ch === '>' || ch === ']') {
      depth -= 1;
      if (depth === 0 && ch === ')') {
        close = i;
        break;
      }
    }
  }
  if (close < 0) return [];
  const inner = sig.slice(open + 1, close).trim();
  if (!inner) return [];
  const params = [];
  let start = 0;
  let nest = 0;
  for (let i = 0; i < inner.length; i += 1) {
    const ch = inner[i];
    if (ch === '(' || ch === '<' || ch === '[') nest += 1;
    else if ((ch === ')' || ch === '>' || ch === ']') && nest > 0) nest -= 1;
    else if (ch === ',' && nest === 0) {
      params.push(inner.slice(start, i).trim());
      start = i + 1;
    }
  }
  const tail = inner.slice(start).trim();
  if (tail) params.push(tail);
  return params;
}

export function resolveDewLanguageModule(explicitPath) {
  const candidates = [
    explicitPath,
    process.env.DEW_LANGUAGE_SERVICE,
    fileURLToPath(new URL('./dew-language.mjs', import.meta.url)),
    fileURLToPath(new URL('../../../build/language-service/dew-language.mjs', import.meta.url)),
  ].filter(Boolean);
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) return path.resolve(candidate);
  }
  throw new Error(
    `Could not locate dew-language.mjs. Checked: ${candidates.join(', ')}. ` +
      'Build it with `python3 scripts/build_language_service.py`.',
  );
}

export async function loadDewEngine(explicitPath) {
  const modPath = resolveDewLanguageModule(explicitPath);
  const mod = await import(pathToFileURL(modPath).href);
  return mod.instantiate();
}

export function createLanguageService(dew, notify = () => {}) {
  const openDocs = new Map(); // uri -> { version, text }
  const warnedDirs = new Set();
  const MAX_DISCOVERED_FILES = 4096;
  let workspaceRootUri = null;

  function uriToFsPath(uri) {
    if (!uri || !uri.startsWith('file://')) return null;
    try {
      return fileURLToPath(uri);
    } catch {
      return null;
    }
  }

  function normalizeUri(uri) {
    const fsPath = uriToFsPath(uri);
    return fsPath ? pathToFileURL(fsPath).href : uri;
  }

  function discoverProjectUris(targetUri) {
    const normTarget = normalizeUri(targetUri);
    const fsPath = uriToFsPath(normTarget);
    if (!fsPath) {
      return [normTarget];
    }
    const resolvedTarget = path.resolve(fsPath);
    const dir = path.dirname(resolvedTarget);
    const uris = [];
    const seen = new Set();
    const addPath = (p) => {
      const u = pathToFileURL(path.resolve(p)).href;
      if (!seen.has(u)) {
        seen.add(u);
        uris.push(u);
      }
    };

    // Walk ancestor directories for `sources.txt` (if target is in its manifest or dir) or `dew.json`.
    let curDir = dir;
    let packageRoot = null;
    while (true) {
      const sourcesTxt = path.join(curDir, 'sources.txt');
      if (fs.existsSync(sourcesTxt)) {
        try {
          const lines = fs.readFileSync(sourcesTxt, 'utf8').split(/\r?\n/);
          const listed = [];
          let includesTarget = curDir === dir;
          for (const line of lines) {
            const entry = line.trim();
            if (!entry || entry.startsWith('#')) continue;
            const full = path.resolve(curDir, entry);
            if (full === resolvedTarget) includesTarget = true;
            if (openDocs.has(pathToFileURL(full).href) || fs.existsSync(full)) {
              listed.push(full);
            }
          }
          if (includesTarget && listed.length > 0) {
            for (const p of listed) addPath(p);
            addPath(resolvedTarget);
            return uris;
          }
        } catch {
          // Ignore unreadable sources.txt and continue searching
        }
      }
      if (!packageRoot && fs.existsSync(path.join(curDir, 'dew.json'))) {
        packageRoot = curDir;
      }
      const parent = path.dirname(curDir);
      if (parent === curDir) break;
      curDir = parent;
    }

    // Sibling discovery for package directories (cap at MAX_DISCOVERED_FILES, preserving the first sorted siblings + warning)
    const scanDir = (d) => {
      try {
        const diskFiles = fs
          .readdirSync(d)
          .filter((name) => name.endsWith('.dew') || name.endsWith('.dw'))
          .sort()
          .map((name) => path.join(d, name))
          .filter((full) => {
            try {
              return fs.statSync(full).isFile();
            } catch {
              return false;
            }
          });
        const limit = Math.min(diskFiles.length, MAX_DISCOVERED_FILES);
        for (let i = 0; i < limit; i += 1) {
          addPath(diskFiles[i]);
        }
        if (diskFiles.length > MAX_DISCOVERED_FILES && !warnedDirs.has(d)) {
          warnedDirs.add(d);
          notify('window/logMessage', {
            type: 2,
            message: `Dew LSP: directory ${d} contains ${diskFiles.length} Dew files; truncated sibling discovery to the first ${MAX_DISCOVERED_FILES} files. Add a sources.txt manifest to control package membership.`,
          });
        }
      } catch {
        // Directory may not exist on disk yet
      }
    };
    scanDir(dir);
    if (packageRoot && packageRoot !== dir) {
      scanDir(packageRoot);
    }
    for (const openUri of openDocs.keys()) {
      const op = uriToFsPath(openUri);
      if (op && path.dirname(path.resolve(op)) === dir) {
        addPath(op);
      }
    }
    addPath(resolvedTarget);
    return uris;
  }

  // Bounded LRU cache keyed by ordered (URI, monotonic open-doc gen | disk mtime+size) tuples.
  const projectCache = new Map();
  const MAX_PROJECT_CACHE = 16;
  let nextDocGen = 1;

  function invalidateCacheForUri(uri) {
    for (const [key, entry] of projectCache.entries()) {
      if (entry.uris.includes(uri)) {
        projectCache.delete(key);
      }
    }
  }

  function cacheGetProject(cacheKey) {
    if (!projectCache.has(cacheKey)) return null;
    const entry = projectCache.get(cacheKey);
    projectCache.delete(cacheKey);
    projectCache.set(cacheKey, entry);
    return entry;
  }

  function cacheSetProject(cacheKey, entry) {
    if (projectCache.has(cacheKey)) projectCache.delete(cacheKey);
    projectCache.set(cacheKey, entry);
    if (projectCache.size > MAX_PROJECT_CACHE) {
      const oldest = projectCache.keys().next().value;
      projectCache.delete(oldest);
    }
  }

  function assembleProject(targetUri) {
    const normTarget = normalizeUri(targetUri);
    const uris = discoverProjectUris(normTarget);
    let targetIndex = uris.indexOf(normTarget);
    if (targetIndex < 0) {
      uris.push(normTarget);
      targetIndex = uris.length - 1;
    }
    const keyParts = [];
    for (let i = 0; i < uris.length; i += 1) {
      const u = uris[i];
      if (openDocs.has(u)) {
        const doc = openDocs.get(u);
        keyParts.push(`${u}#g${doc.gen}:v${doc.version}:${doc.text.length}`);
      } else {
        const p = uriToFsPath(u);
        if (p) {
          try {
            const st = fs.statSync(p);
            keyParts.push(`${u}#d${st.mtimeMs}:${st.size}`);
          } catch {
            keyParts.push(`${u}#missing`);
          }
        } else {
          keyParts.push(`${u}#none`);
        }
      }
    }
    const cacheKey = keyParts.join('|');
    const cached = cacheGetProject(cacheKey);
    if (cached) {
      return { ...cached, targetIndex };
    }

    const parts = [];
    const fileStarts = [];
    const fileEnds = [];
    let byteOffset = 0;
    for (let i = 0; i < uris.length; i += 1) {
      const u = uris[i];
      let text = '';
      if (openDocs.has(u)) {
        text = openDocs.get(u).text;
      } else {
        const p = uriToFsPath(u);
        if (p && fs.existsSync(p)) {
          try {
            text = fs.readFileSync(p, 'utf8');
          } catch {
            text = '';
          }
        }
      }
      const byteLen = Buffer.byteLength(text, 'utf8');
      fileStarts.push(byteOffset);
      fileEnds.push(byteOffset + byteLen);
      parts.push(text);
      byteOffset += byteLen + 1; // +1 for '\n' separator
    }
    const source = parts.join('\n');
    const sourceBytes = Buffer.from(source, 'utf8');
    const entry = {
      uris,
      source,
      sourceBytes,
      fileStarts,
      fileEnds,
      cache: {
        diagnosticsRaw: null,
        semanticTokensByFile: new Map(),
        docSymbolsByFile: new Map(),
        foldingRangesByFile: new Map(),
        codeLensesByFile: new Map(),
      },
    };
    cacheSetProject(cacheKey, entry);
    return { ...entry, targetIndex };
  }

  function sliceBytes(sourceBytes, start, end) {
    if (end <= start || start >= sourceBytes.length) return '';
    return sourceBytes.subarray(start, Math.min(end, sourceBytes.length)).toString('utf8');
  }

  function publishDiagnosticsFor(uri) {
    const proj = assembleProject(uri);
    if (proj.cache.diagnosticsRaw === null) {
      proj.cache.diagnosticsRaw = dew.analyze_diagnostics(proj.source, proj.fileStarts, proj.fileEnds);
    }
    const raw = proj.cache.diagnosticsRaw;
    const byFile = new Map();
    for (const u of proj.uris) {
      if (openDocs.has(u)) byFile.set(u, []);
    }
    for (let i = 0; i + 6 < raw.length; i += 7) {
      const fidx = raw[i];
      const u = proj.uris[fidx];
      if (!u || !byFile.has(u)) continue;
      const codeNum = raw[i + 6];
      const [codeStr, message] = DIAGNOSTIC_MESSAGES[codeNum] || [`E${String(codeNum).padStart(3, '0')}`, 'Analysis error'];
      byFile.get(u).push({
        range: makeRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
        severity: raw[i + 5],
        code: codeStr,
        source: 'dewdrop',
        message,
      });
    }
    for (const [docUri, diagnostics] of byFile.entries()) {
      notify('textDocument/publishDiagnostics', { uri: docUri, diagnostics });
    }
  }

  function handleHover(params) {
    const proj = assembleProject(params.textDocument.uri);
    const res = dew.query_hover(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found) return null;
    const name = sliceBytes(proj.sourceBytes, res.name_start, res.name_end);
    const sig = sliceBytes(proj.sourceBytes, res.sig_start, res.sig_end);
    const doc = cleanDocComment(sliceBytes(proj.sourceBytes, res.doc_start, res.doc_end));

    let codeBlock = sig || name;
    let extraDoc = doc;
    if (res.kind === 10 || res.kind === 11) {
      codeBlock = res.kind === 10 ? `type ${name}` : (BUILTIN_SIGNATURES[name] || `builtin fn ${name}`);
      extraDoc = BUILTIN_DOCS[name] || '';
    } else if (res.kind === 12) {
      codeBlock = `directive ${name}`;
      extraDoc = BUILTIN_DOCS[name] || '';
    } else if (res.kind === 13) {
      codeBlock = (name === 'Option' || name === 'Result') ? `prelude enum ${name}` : `prelude variant ${name}`;
      extraDoc = BUILTIN_DOCS[name] || '';
    } else if (res.kind === 14) {
      codeBlock = `keyword ${name}`;
      extraDoc = BUILTIN_DOCS[name] || '';
    } else if (res.kind >= 21 && res.kind <= 26) {
      const prefix =
        res.kind === 21 ? '(parameter) '
          : res.kind === 23 ? 'var '
            : res.kind === 24 ? '(task) let '
              : res.kind === 26 ? '(type param) '
                : 'let ';
      codeBlock = sig ? `${prefix}${name}: ${sig}` : `${prefix}${name}`;
    }

    const parts = [`\`\`\`dew\n${codeBlock}\n\`\`\``];
    if (extraDoc) parts.push(extraDoc);
    return {
      contents: { kind: 'markdown', value: parts.join('\n\n') },
      range: makeRange(res.range_start_line, res.range_start_col, res.range_end_line, res.range_end_col),
    };
  }

  function handleDefinition(params) {
    const proj = assembleProject(params.textDocument.uri);
    const res = dew.query_definition(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found || res.file_idx >= proj.uris.length) return null;
    return {
      uri: proj.uris[res.file_idx],
      range: makeRange(res.start_line, res.start_col, res.end_line, res.end_col),
    };
  }

  function handleReferences(params) {
    const proj = assembleProject(params.textDocument.uri);
    const includeDecl = params.context?.includeDeclaration !== false;
    const raw = dew.query_references(
      proj.source,
      proj.fileStarts,
      proj.fileEnds,
      {
        file_idx: proj.targetIndex,
        line: params.position.line,
        col: params.position.character,
      },
      includeDecl,
    );
    const locations = [];
    for (let i = 0; i + 4 < raw.length; i += 5) {
      const fidx = raw[i];
      if (fidx < proj.uris.length) {
        locations.push({
          uri: proj.uris[fidx],
          range: makeRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
        });
      }
    }
    return locations;
  }

  function extractPrefixAt(proj, pos) {
    const docText = sliceBytes(proj.sourceBytes, proj.fileStarts[proj.targetIndex], proj.fileEnds[proj.targetIndex]);
    const off = utf16PositionToOffset(docText, pos);
    let s = off;
    while (s > 0 && /[A-Za-z0-9_]/.test(docText[s - 1])) s -= 1;
    return docText.slice(s, off).toLowerCase();
  }

  function handleCompletion(params) {
    const proj = assembleProject(params.textDocument.uri);
    const prefixLower = extractPrefixAt(proj, params.position);
    const raw = dew.query_completions(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    const items = [];
    const seen = new Set();
    for (let i = 0; i + 5 < raw.length; i += 6) {
      const kind = raw[i];
      const bid = raw[i + 5];
      let label;
      let detail;
      let lspKind;
      let sortTier = '1_';
      let docText;
      if (bid > 0) {
        const entry = BUILTIN_COMPLETIONS[bid];
        if (!entry) continue;
        [label, lspKind, detail] = entry;
        if (prefixLower && !label.toLowerCase().startsWith(prefixLower)) continue;
        sortTier = (bid >= 101 && bid <= 125) ? '0_' : '2_';
        docText = BUILTIN_DOCS[label] || BUILTIN_DOCS[`#${label}`];
      } else {
        label = sliceBytes(proj.sourceBytes, raw[i + 1], raw[i + 2]);
        detail = sliceBytes(proj.sourceBytes, raw[i + 3], raw[i + 4]) || undefined;
        lspKind = declKindToCompletionKind(kind);
        if (kind === 7 || kind === 8 || kind >= 20) sortTier = '0_';
      }
      if (!label || seen.has(label)) continue;
      seen.add(label);
      const item = { label, kind: lspKind, sortText: `${sortTier}${label}` };
      if (detail) item.detail = detail;
      if (docText) item.documentation = { kind: 'markdown', value: docText };
      items.push(item);
    }
    return items;
  }

  function handleDocumentSymbol(params) {
    const proj = assembleProject(params.textDocument.uri);
    let raw = proj.cache.docSymbolsByFile.get(proj.targetIndex);
    if (!raw) {
      raw = dew.query_document_symbols(proj.source, proj.fileStarts, proj.fileEnds, proj.targetIndex);
      proj.cache.docSymbolsByFile.set(proj.targetIndex, raw);
    }
    // Note: parent_decl_1based references global decl indices; match child to most recent container whose range encloses it.
    const roots = [];
    const containers = [];
    for (let i = 0; i + 11 < raw.length; i += 12) {
      const kind = raw[i];
      const parentOne = raw[i + 1];
      const name = sliceBytes(proj.sourceBytes, raw[i + 2], raw[i + 3]) || '<unnamed>';
      const range = makeRange(raw[i + 4], raw[i + 5], raw[i + 6], raw[i + 7]);
      const selectionRange = makeRange(raw[i + 8], raw[i + 9], raw[i + 10], raw[i + 11]);
      const sym = {
        name,
        kind: declKindToSymbolKind(kind),
        range,
        selectionRange,
        children: [],
      };
      if (parentOne > 0 && containers.length > 0) {
        const parent = containers[containers.length - 1];
        parent.children.push(sym);
      } else {
        roots.push(sym);
        if (kind === 2 || kind === 3 || kind === 9) {
          containers.push(sym);
        }
      }
    }
    return roots;
  }

  function handleSignatureHelp(params) {
    const proj = assembleProject(params.textDocument.uri);
    const res = dew.query_signature_help(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found) return null;
    const name = sliceBytes(proj.sourceBytes, res.name_start, res.name_end);
    let label = sliceBytes(proj.sourceBytes, res.sig_start, res.sig_end);
    let docStr = '';
    if (!label && name) {
      label = BUILTIN_SIGNATURES[name] || '';
      docStr = BUILTIN_DOCS[name] || '';
    }
    if (!label) return null;
    const paramLabels = splitSignatureParams(label);
    const sigInfo = {
      label,
      parameters: paramLabels.map((p) => ({ label: p })),
    };
    if (docStr) {
      sigInfo.documentation = { kind: 'markdown', value: docStr };
    }
    return {
      signatures: [sigInfo],
      activeSignature: 0,
      activeParameter: Math.min(res.active_param, Math.max(0, paramLabels.length - 1)),
    };
  }

  function handleTypeDefinition(params) {
    const proj = assembleProject(params.textDocument.uri);
    const res = dew.query_type_definition(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found || res.file_idx >= proj.uris.length) return null;
    return {
      uri: proj.uris[res.file_idx],
      range: makeRange(res.start_line, res.start_col, res.end_line, res.end_col),
    };
  }

  function handleDocumentHighlight(params) {
    const proj = assembleProject(params.textDocument.uri);
    const raw = dew.query_document_highlights(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    const out = [];
    for (let i = 0; i + 4 < raw.length; i += 5) {
      out.push({
        range: makeRange(raw[i], raw[i + 1], raw[i + 2], raw[i + 3]),
        kind: raw[i + 4], // 2=Read, 3=Write
      });
    }
    return out;
  }

  function collectWorkspaceUris() {
    const uris = [];
    const seen = new Set();
    const addUri = (u) => {
      const nu = normalizeUri(u);
      if (!seen.has(nu)) {
        seen.add(nu);
        uris.push(nu);
      }
    };
    for (const u of openDocs.keys()) {
      for (const pu of discoverProjectUris(u)) addUri(pu);
    }
    const rootFs = uriToFsPath(workspaceRootUri);
    if (rootFs && fs.existsSync(rootFs)) {
      const stack = [rootFs];
      while (stack.length > 0 && uris.length < MAX_DISCOVERED_FILES) {
        const cur = stack.pop();
        let entries;
        try { entries = fs.readdirSync(cur, { withFileTypes: true }); } catch { continue; }
        entries.sort((a, b) => a.name.localeCompare(b.name));
        for (const ent of entries) {
          if (ent.name === '.git' || ent.name === 'build' || ent.name === 'node_modules' || ent.name === 'target') continue;
          const full = path.join(cur, ent.name);
          if (ent.isDirectory()) {
            stack.push(full);
          } else if (ent.isFile() && (ent.name.endsWith('.dew') || ent.name.endsWith('.dw'))) {
            addUri(pathToFileURL(full).href);
            if (uris.length >= MAX_DISCOVERED_FILES) break;
          }
        }
      }
    }
    return uris;
  }

  function handleWorkspaceSymbol(params) {
    const query = String(params?.query || '').trim().toLowerCase();
    const uris = collectWorkspaceUris();
    if (uris.length === 0) return [];
    const parts = [];
    const fileStarts = [];
    const fileEnds = [];
    let byteOffset = 0;
    for (const u of uris) {
      let text = '';
      if (openDocs.has(u)) {
        text = openDocs.get(u).text;
      } else {
        const p = uriToFsPath(u);
        if (p && fs.existsSync(p)) {
          try { text = fs.readFileSync(p, 'utf8'); } catch { text = ''; }
        }
      }
      const byteLen = Buffer.byteLength(text, 'utf8');
      fileStarts.push(byteOffset);
      fileEnds.push(byteOffset + byteLen);
      parts.push(text);
      byteOffset += byteLen + 1;
    }
    const source = parts.join('\n');
    const sourceBytes = Buffer.from(source, 'utf8');
    const raw = dew.query_workspace_symbols(source, fileStarts, fileEnds);
    const results = [];
    for (let i = 0; i + 9 < raw.length; i += 10) {
      const fidx = raw[i];
      if (fidx >= uris.length) continue;
      const name = sliceBytes(sourceBytes, raw[i + 2], raw[i + 3]);
      if (!name) continue;
      const lower = name.toLowerCase();
      let score = 0;
      if (query) {
        if (lower === query) score = 3;
        else if (lower.startsWith(query)) score = 2;
        else if (lower.includes(query)) score = 1;
        else continue;
      }
      const sym = {
        name,
        kind: declKindToSymbolKind(raw[i + 1]),
        location: {
          uri: uris[fidx],
          range: makeRange(raw[i + 6], raw[i + 7], raw[i + 8], raw[i + 9]),
        },
      };
      const container = sliceBytes(sourceBytes, raw[i + 4], raw[i + 5]);
      if (container) sym.containerName = container;
      results.push({ score, sym });
    }
    results.sort((a, b) => b.score - a.score || a.sym.name.localeCompare(b.sym.name));
    return results.slice(0, 200).map((r) => r.sym);
  }

  function handleFoldingRange(params) {
    const proj = assembleProject(params.textDocument.uri);
    let raw = proj.cache.foldingRangesByFile.get(proj.targetIndex);
    if (!raw) {
      raw = dew.query_folding_ranges(proj.source, proj.fileStarts, proj.fileEnds, proj.targetIndex);
      proj.cache.foldingRangesByFile.set(proj.targetIndex, raw);
    }
    const out = [];
    for (let i = 0; i + 2 < raw.length; i += 3) {
      out.push({
        startLine: raw[i],
        endLine: raw[i + 1],
        kind: raw[i + 2] === 1 ? 'comment' : 'region',
      });
    }
    return out;
  }

  function handleInlayHint(params) {
    const proj = assembleProject(params.textDocument.uri);
    const startLine = params.range?.start?.line ?? 0;
    const endLine = params.range?.end?.line ?? 0x7fffffff;
    const raw = dew.query_inlay_hints(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: startLine,
      col: endLine,
    });
    const hints = [];
    for (let i = 0; i + 4 < raw.length; i += 5) {
      const line = raw[i];
      const col = raw[i + 1];
      const kind = raw[i + 2]; // 1=Type, 2=Parameter
      const text = sliceBytes(proj.sourceBytes, raw[i + 3], raw[i + 4]);
      if (!text) continue;
      hints.push({
        position: { line, character: col },
        label: kind === 1 ? `: ${text}` : `${text}:`,
        kind,
        paddingLeft: kind === 1,
        paddingRight: kind === 2,
      });
    }
    return hints;
  }

  function handleCodeAction(params) {
    const uri = normalizeUri(params.textDocument.uri);
    const proj = assembleProject(uri);
    const docText = sliceBytes(proj.sourceBytes, proj.fileStarts[proj.targetIndex], proj.fileEnds[proj.targetIndex]);
    const lines = docText.split(/\r?\n/);
    const diagnostics = params.context?.diagnostics || [];
    const actions = [];

    for (const diag of diagnostics) {
      const code = String(diag.code || '');
      if (code === 'E009' && diag.range) {
        actions.push({
          title: 'Replace `,` with `;`',
          kind: 'quickfix',
          diagnostics: [diag],
          isPreferred: true,
          edit: {
            changes: {
              [uri]: [{ range: diag.range, newText: ';' }],
            },
          },
        });
      } else if (code === 'E007' && diag.range) {
        const ln = diag.range.start.line;
        const lineText = lines[ln] || '';
        const closeParen = lineText.indexOf(')', diag.range.end.character);
        if (closeParen >= 0) {
          const insertPos = { line: ln, character: closeParen + 1 };
          actions.push({
            title: 'Insert explicit `-> Unit` return type',
            kind: 'quickfix',
            diagnostics: [diag],
            isPreferred: true,
            edit: {
              changes: {
                [uri]: [{ range: { start: insertPos, end: insertPos }, newText: ' -> Unit' }],
              },
            },
          });
        }
      } else if (code === 'E005' && diag.range) {
        const ln = diag.range.start.line;
        const nextLine = Math.min(lines.length, ln + 1);
        actions.push({
          title: 'Remove unsupported `import` statement',
          kind: 'quickfix',
          diagnostics: [diag],
          edit: {
            changes: {
              [uri]: [{
                range: { start: { line: ln, character: 0 }, end: { line: nextLine, character: 0 } },
                newText: '',
              }],
            },
          },
        });
      } else if (code === 'E016' && diag.range) {
        const ln = diag.range.start.line;
        const lineText = lines[ln] || '';
        const ident = lineText.slice(diag.range.start.character, diag.range.end.character);
        if (ident) {
          const upper = ident.toUpperCase();
          actions.push({
            title: `Rename constant to \`${upper}\``,
            kind: 'quickfix',
            diagnostics: [diag],
            isPreferred: true,
            edit: {
              changes: {
                [uri]: [{ range: diag.range, newText: upper }],
              },
            },
          });
        }
      } else if (code === 'E020' && diag.range) {
        actions.push({
          title: 'Replace `panic` with `return` for freestanding module',
          kind: 'quickfix',
          diagnostics: [diag],
          isPreferred: true,
          edit: {
            changes: {
              [uri]: [{ range: diag.range, newText: 'return' }],
            },
          },
        });
      }
    }
    return actions;
  }

  function decodeCallHierarchyItem(proj, raw, offset) {
    const fidx = raw[offset];
    if (fidx >= proj.uris.length) return null;
    const name = sliceBytes(proj.sourceBytes, raw[offset + 3], raw[offset + 4]) || '<unnamed>';
    return {
      name,
      kind: declKindToSymbolKind(raw[offset + 2]),
      uri: proj.uris[fidx],
      range: makeRange(raw[offset + 5], raw[offset + 6], raw[offset + 7], raw[offset + 8]),
      selectionRange: makeRange(raw[offset + 9], raw[offset + 10], raw[offset + 11], raw[offset + 12]),
      data: {
        uri: proj.uris[fidx],
        line: raw[offset + 9],
        character: raw[offset + 10],
      },
    };
  }

  function handlePrepareCallHierarchy(params) {
    const proj = assembleProject(params.textDocument.uri);
    const raw = dew.query_call_hierarchy(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    }, 0);
    if (raw.length < 14 || raw[0] !== 1) return [];
    const item = decodeCallHierarchyItem(proj, raw, 1);
    return item ? [item] : [];
  }

  function handleCallHierarchyEdges(params, mode) {
    const item = params?.item;
    if (!item?.uri) return [];
    const pos = item.data || item.selectionRange?.start || { line: 0, character: 0 };
    const proj = assembleProject(item.uri);
    const raw = dew.query_call_hierarchy(proj.source, proj.fileStarts, proj.fileEnds, {
      file_idx: proj.targetIndex,
      line: pos.line,
      col: pos.character,
    }, mode);
    const grouped = new Map();
    for (let i = 0; i + 16 < raw.length; i += 17) {
      const target = decodeCallHierarchyItem(proj, raw, i);
      if (!target) continue;
      const callRange = makeRange(raw[i + 13], raw[i + 14], raw[i + 15], raw[i + 16]);
      const key = `${target.uri}:${target.selectionRange.start.line}:${target.selectionRange.start.character}`;
      if (!grouped.has(key)) {
        grouped.set(key, { item: target, fromRanges: [] });
      }
      grouped.get(key).fromRanges.push(callRange);
    }
    const out = [];
    for (const entry of grouped.values()) {
      out.push(mode === 1
        ? { from: entry.item, fromRanges: entry.fromRanges }
        : { to: entry.item, fromRanges: entry.fromRanges });
    }
    return out;
  }

  function handleSelectionRange(params) {
    const proj = assembleProject(params.textDocument.uri);
    const positions = params.positions || [];
    const out = [];
    for (const pos of positions) {
      const raw = dew.query_selection_ranges(proj.source, proj.fileStarts, proj.fileEnds, {
        file_idx: proj.targetIndex,
        line: pos.line,
        col: pos.character,
      });
      let current = null;
      for (let i = raw.length - 4; i >= 0; i -= 4) {
        const range = makeRange(raw[i], raw[i + 1], raw[i + 2], raw[i + 3]);
        current = current ? { range, parent: current } : { range };
      }
      out.push(current || { range: makeRange(pos.line, pos.character, pos.line, pos.character) });
    }
    return out;
  }

  function handleCodeLens(params) {
    const proj = assembleProject(params.textDocument.uri);
    let raw = proj.cache.codeLensesByFile.get(proj.targetIndex);
    if (!raw) {
      raw = dew.query_code_lenses(proj.source, proj.fileStarts, proj.fileEnds, proj.targetIndex);
      proj.cache.codeLensesByFile.set(proj.targetIndex, raw);
    }
    const lenses = [];
    const targetUri = proj.uris[proj.targetIndex];
    for (let i = 0; i + 7 < raw.length; i += 8) {
      const kind = raw[i];
      const sl = raw[i + 3];
      const sc = raw[i + 4];
      const el = raw[i + 5];
      const ec = raw[i + 6];
      const count = raw[i + 7];
      if (kind === 6) {
        const name = sliceBytes(proj.sourceBytes, raw[i + 1], raw[i + 2]);
        const lineText = sliceBytes(proj.sourceBytes, proj.fileStarts[proj.targetIndex], raw[i + 1]);
        const isBench = /\bbench\s*$/.test(lineText);
        lenses.push({
          range: makeRange(sl, sc, el, ec),
          command: {
            title: isBench ? 'Run Bench' : 'Run Test',
            command: isBench ? 'dewdrop.runBench' : 'dewdrop.runTest',
            arguments: [targetUri, name],
          },
        });
      } else {
        lenses.push({
          range: makeRange(sl, sc, el, ec),
          command: {
            title: count === 1 ? '1 reference' : `${count} references`,
            command: 'editor.action.showReferences',
            arguments: [targetUri, { line: sl, character: sc }],
          },
        });
      }
    }
    return lenses;
  }

  function handleSemanticTokens(params) {
    const proj = assembleProject(params.textDocument.uri);
    let data = proj.cache.semanticTokensByFile.get(proj.targetIndex);
    if (!data) {
      data = dew.query_semantic_tokens(proj.source, proj.fileStarts, proj.fileEnds, proj.targetIndex);
      proj.cache.semanticTokensByFile.set(proj.targetIndex, data);
    }
    return { data };
  }

  function handlePrepareRename(params) {
    const proj = assembleProject(params.textDocument.uri);
    const raw = dew.query_rename(
      proj.source,
      proj.fileStarts,
      proj.fileEnds,
      {
        file_idx: proj.targetIndex,
        line: params.position.line,
        col: params.position.character,
      },
      '',
    );
    if (raw.length < 6 || raw[0] !== 10) return null;
    return makeRange(raw[2], raw[3], raw[4], raw[5]);
  }

  function handleRename(params) {
    const proj = assembleProject(params.textDocument.uri);
    const raw = dew.query_rename(
      proj.source,
      proj.fileStarts,
      proj.fileEnds,
      {
        file_idx: proj.targetIndex,
        line: params.position.line,
        col: params.position.character,
      },
      params.newName ?? '',
    );
    if (raw.length === 0 || raw[0] !== 0) {
      const status = raw[0] ?? 1;
      const errMsg =
        status === 2 ? `Invalid Dew identifier: "${params.newName}"`
          : status === 3 ? `Cannot rename to reserved Dew keyword or built-in type: "${params.newName}"`
            : status === 4 ? `Name collision: "${params.newName}" is already declared in this scope`
              : 'Symbol at cursor cannot be renamed';
      const err = new Error(errMsg);
      err.code = -32602;
      throw err;
    }
    const changes = {};
    for (let i = 1; i + 4 < raw.length; i += 5) {
      const fidx = raw[i];
      if (fidx < proj.uris.length) {
        const u = proj.uris[fidx];
        if (!changes[u]) changes[u] = [];
        changes[u].push({
          range: makeRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
          newText: params.newName,
        });
      }
    }
    return { changes };
  }

  function handleFormatting(params) {
    const uri = normalizeUri(params.textDocument.uri);
    let text = '';
    if (openDocs.has(uri)) {
      text = openDocs.get(uri).text;
    } else {
      const p = uriToFsPath(uri);
      if (p && fs.existsSync(p)) text = fs.readFileSync(p, 'utf8');
    }
    const tabSize = Number.isInteger(params.options?.tabSize) ? params.options.tabSize : 4;
    const ops = dew.format_plan(text, tabSize);
    const formatted = applyFormatPlan(text, ops);
    if (!formatted.changed) return [];
    return [
      {
        range: { start: { line: 0, character: 0 }, end: endPositionOfText(text) },
        newText: formatted.text,
      },
    ];
  }

  let shutdownRequested = false;

  function handleMessage(msg) {
    const { method, params } = msg;
    switch (method) {
      case 'initialize':
        workspaceRootUri = params?.rootUri || params?.workspaceFolders?.[0]?.uri || null;
        return {
          capabilities: {
            positionEncoding: 'utf-16',
            textDocumentSync: {
              openClose: true,
              change: 2, // Incremental
              save: { includeText: false },
            },
            hoverProvider: true,
            definitionProvider: true,
            typeDefinitionProvider: true,
            referencesProvider: true,
            documentHighlightProvider: true,
            completionProvider: { triggerCharacters: ['.', ':', '#'] },
            documentSymbolProvider: true,
            workspaceSymbolProvider: true,
            signatureHelpProvider: { triggerCharacters: ['(', ','] },
            documentFormattingProvider: true,
            foldingRangeProvider: true,
            inlayHintProvider: true,
            codeActionProvider: { codeActionKinds: ['quickfix'] },
            callHierarchyProvider: true,
            selectionRangeProvider: true,
            codeLensProvider: { resolveProvider: false },
            semanticTokensProvider: {
              legend: {
                tokenTypes: SEMANTIC_TOKEN_TYPES,
                tokenModifiers: SEMANTIC_TOKEN_MODIFIERS,
              },
              full: true,
            },
            renameProvider: { prepareProvider: true },
          },
          serverInfo: { name: 'dewdrop-language-service', version: '0.2.0' },
        };
      case 'initialized':
        return undefined;
      case 'shutdown':
        shutdownRequested = true;
        return null;
      case 'exit':
        process.exit(shutdownRequested ? 0 : 1);
        return undefined;
      case 'textDocument/didOpen': {
        const uri = normalizeUri(params.textDocument.uri);
        invalidateCacheForUri(uri);
        openDocs.set(uri, {
          gen: nextDocGen++,
          version: params.textDocument.version ?? 0,
          text: params.textDocument.text ?? '',
        });
        publishDiagnosticsFor(uri);
        return undefined;
      }
      case 'textDocument/didChange': {
        const uri = normalizeUri(params.textDocument.uri);
        const existing = openDocs.get(uri) || { gen: 0, version: 0, text: '' };
        const updated = applyContentChanges(existing.text, params.contentChanges || []);
        openDocs.set(uri, {
          gen: nextDocGen++,
          version: params.textDocument.version ?? existing.version + 1,
          text: updated,
        });
        publishDiagnosticsFor(uri);
        return undefined;
      }
      case 'textDocument/didSave': {
        const uri = normalizeUri(params.textDocument.uri);
        invalidateCacheForUri(uri);
        publishDiagnosticsFor(uri);
        return undefined;
      }
      case 'textDocument/didClose': {
        const uri = normalizeUri(params.textDocument.uri);
        openDocs.delete(uri);
        invalidateCacheForUri(uri);
        notify('textDocument/publishDiagnostics', { uri, diagnostics: [] });
        return undefined;
      }
      case 'textDocument/hover':
        return handleHover(params);
      case 'textDocument/definition':
        return handleDefinition(params);
      case 'textDocument/typeDefinition':
        return handleTypeDefinition(params);
      case 'textDocument/references':
        return handleReferences(params);
      case 'textDocument/documentHighlight':
        return handleDocumentHighlight(params);
      case 'textDocument/completion':
        return handleCompletion(params);
      case 'textDocument/documentSymbol':
        return handleDocumentSymbol(params);
      case 'workspace/symbol':
        return handleWorkspaceSymbol(params);
      case 'textDocument/signatureHelp':
        return handleSignatureHelp(params);
      case 'textDocument/semanticTokens/full':
        return handleSemanticTokens(params);
      case 'textDocument/prepareRename':
        return handlePrepareRename(params);
      case 'textDocument/rename':
        return handleRename(params);
      case 'textDocument/formatting':
        return handleFormatting(params);
      case 'textDocument/foldingRange':
        return handleFoldingRange(params);
      case 'textDocument/inlayHint':
        return handleInlayHint(params);
      case 'textDocument/codeAction':
        return handleCodeAction(params);
      case 'textDocument/prepareCallHierarchy':
        return handlePrepareCallHierarchy(params);
      case 'callHierarchy/incomingCalls':
        return handleCallHierarchyEdges(params, 1);
      case 'callHierarchy/outgoingCalls':
        return handleCallHierarchyEdges(params, 2);
      case 'textDocument/selectionRange':
        return handleSelectionRange(params);
      case 'textDocument/codeLens':
        return handleCodeLens(params);
      case 'dewdrop/wasmStatus':
        return {
          languageService: true,
          compilerWasm: resolveCompilerWasmPath(),
          dewbugWasm: resolveDewbugWasmPath(),
        };
      case 'dewdrop/compileCheck': {
        const uri = params?.textDocument?.uri ? normalizeUri(params.textDocument.uri) : null;
        const target = params?.target || 'wasm32-wasi';
        const extraArgs = Array.isArray(params?.args) ? params.args : [];
        const virtualFiles = {};
        const fileArgs = [];
        let preopenDir;
        if (uri) {
          const pkg = getPackage(uri);
          if (pkg && pkg.files.length > 0) {
            const firstPath = uriToPath(pkg.files[0].uri);
            if (firstPath) preopenDir = path.dirname(firstPath);
            for (const f of pkg.files) {
              const fp = uriToPath(f.uri);
              const name = fp ? path.basename(fp) : `file_${fileArgs.length}.dew`;
              virtualFiles[name] = f.text;
              fileArgs.push(name);
            }
          }
        }
        if (fileArgs.length === 0 && typeof params?.source === 'string') {
          const name = params.fileName || 'input.dew';
          virtualFiles[name] = params.source;
          fileArgs.push(name);
        }
        return compileWithWasm({
          args: [`-Dtarget=${target}`, ...extraArgs, ...fileArgs],
          files: virtualFiles,
          preopenDir,
        }).then((res) => ({
          exitCode: res.exitCode,
          bytes: res.artifact.length,
          elapsedMs: Number(res.elapsedMs.toFixed(2)),
          stderr: res.stderr,
          diagnostics: res.diagnostics,
        }));
      }
      default:
        if (msg.id !== undefined) {
          const err = new Error(`Method not found: ${method}`);
          err.code = -32601;
          throw err;
        }
        return undefined;
    }
  }

  return { handleMessage, openDocs };
}

export async function startStdioServer(explicitModulePath) {
  const dew = await loadDewEngine(explicitModulePath);

  function send(payload) {
    const body = Buffer.from(JSON.stringify(payload), 'utf8');
    const header = Buffer.from(`Content-Length: ${body.length}\r\n\r\n`, 'ascii');
    process.stdout.write(header);
    process.stdout.write(body);
  }

  const service = createLanguageService(dew, (method, params) => {
    send({ jsonrpc: '2.0', method, params });
  });

  let buffer = Buffer.alloc(0);
  process.stdin.on('data', (chunk) => {
    buffer = Buffer.concat([buffer, chunk]);
    for (;;) {
      const headerEnd = buffer.indexOf('\r\n\r\n');
      if (headerEnd < 0) break;
      const headerText = buffer.subarray(0, headerEnd).toString('ascii');
      const match = /Content-Length:\s*(\d+)/i.exec(headerText);
      if (!match) {
        buffer = buffer.subarray(headerEnd + 4);
        continue;
      }
      const contentLength = Number(match[1]);
      const messageStart = headerEnd + 4;
      if (buffer.length < messageStart + contentLength) break;
      const bodyText = buffer.subarray(messageStart, messageStart + contentLength).toString('utf8');
      buffer = buffer.subarray(messageStart + contentLength);
      let msg;
      try {
        msg = JSON.parse(bodyText);
      } catch (err) {
        send({ jsonrpc: '2.0', id: null, error: { code: -32700, message: err.message } });
        continue;
      }
      try {
        const result = service.handleMessage(msg);
        if (result && typeof result.then === 'function') {
          result.then(
            (resolved) => {
              if (msg.id !== undefined) {
                send({ jsonrpc: '2.0', id: msg.id, result: resolved === undefined ? null : resolved });
              }
            },
            (err) => {
              if (msg.id !== undefined) {
                send({
                  jsonrpc: '2.0',
                  id: msg.id,
                  error: { code: err.code || -32603, message: err.message || String(err) },
                });
              }
            },
          );
        } else if (msg.id !== undefined) {
          send({ jsonrpc: '2.0', id: msg.id, result: result === undefined ? null : result });
        }
      } catch (err) {
        if (msg.id !== undefined) {
          send({
            jsonrpc: '2.0',
            id: msg.id,
            error: { code: err.code || -32603, message: err.message || String(err) },
          });
        } else {
          process.stderr.write(
            `dewdrop-language-service notification error (${msg.method || 'unknown'}): ${err && err.stack ? err.stack : String(err)}\n`
          );
        }
      }
    }
  });
}

// Run stdio server when invoked directly as a script
const isMain = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  startStdioServer().catch((err) => {
    process.stderr.write(`dewdrop-language-service startup failed: ${err.message}\n`);
    process.exit(1);
  });
}
