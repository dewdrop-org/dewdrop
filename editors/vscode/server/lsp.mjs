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
  const openDocs = new Map(); // uri -> { gen, version, text, byteLen, sigText, sigByteLen }
  const warnedDirs = new Set();
  const MAX_DISCOVERED_FILES = 4096;
  const FS_CACHE_TTL_MS = 500;
  let workspaceRootUri = null;

  // Per-directory discovery cache (dir -> { uris, scannedAt }) and per-file disk cache
  // (uri -> { text, byteLen, sigText, sigByteLen, mtimeMs, size, checkedAt }) to eliminate
  // redundant fs.readdirSync / fs.statSync / fs.readFileSync syscalls on every request/keystroke.
  const dirCache = new Map();
  const fileCache = new Map();

  function stripBodiesPreservingLines(text) {
    const len = text.length;
    if (len < 128) return text;
    let out = '';
    let lastCopy = 0;
    let pos = 0;
    let braceDepth = 0;
    let skipFnBody = false;

    while (pos < len) {
      const ch = text.charCodeAt(pos);
      if (ch === 32 || ch === 9 || ch === 10 || ch === 13) {
        pos += 1;
        continue;
      }
      // Strip line/block comments in sibling stubs while preserving exact line count
      if (ch === 47 && pos + 1 < len) {
        const nx = text.charCodeAt(pos + 1);
        if (nx === 47) {
          const cStart = pos;
          pos += 2;
          while (pos < len && text.charCodeAt(pos) !== 10 && text.charCodeAt(pos) !== 13) pos += 1;
          out += text.slice(lastCopy, cStart);
          lastCopy = pos;
          continue;
        }
        if (nx === 42) {
          const cStart = pos;
          let nlCount = 0;
          pos += 2;
          while (pos + 1 < len && !(text.charCodeAt(pos) === 42 && text.charCodeAt(pos + 1) === 47)) {
            if (text.charCodeAt(pos) === 10) nlCount += 1;
            pos += 1;
          }
          pos = Math.min(len, pos + 2);
          out += text.slice(lastCopy, cStart) + (nlCount > 0 ? '\n'.repeat(nlCount) : ' ');
          lastCopy = pos;
          continue;
        }
      }
      // String / char literal
      if (ch === 34 || ch === 39) {
        const q = ch;
        pos += 1;
        while (pos < len) {
          const c = text.charCodeAt(pos);
          if (c === 92) { pos += 2; continue; }
          pos += 1;
          if (c === q || c === 10) break;
        }
        continue;
      }
      // '{'
      if (ch === 123) {
        if (braceDepth === 0 && skipFnBody) {
          const openPos = pos;
          let p = pos + 1;
          let d = 1;
          let nlCount = 0;
          while (p < len && d > 0) {
            const c = text.charCodeAt(p);
            if (c === 10) { nlCount += 1; p += 1; }
            else if (c === 123) { d += 1; p += 1; }
            else if (c === 125) {
              d -= 1;
              if (d === 0) break;
              p += 1;
            } else if (c === 47 && p + 1 < len) {
              const nx = text.charCodeAt(p + 1);
              if (nx === 47) {
                p += 2;
                while (p < len && text.charCodeAt(p) !== 10) p += 1;
              } else if (nx === 42) {
                p += 2;
                while (p + 1 < len && !(text.charCodeAt(p) === 42 && text.charCodeAt(p + 1) === 47)) {
                  if (text.charCodeAt(p) === 10) nlCount += 1;
                  p += 1;
                }
                p = Math.min(len, p + 2);
              } else {
                p += 1;
              }
            } else if (c === 34 || c === 39) {
              const q = c;
              p += 1;
              while (p < len) {
                const sc = text.charCodeAt(p);
                if (sc === 92) { p += 2; continue; }
                if (sc === 10) nlCount += 1;
                p += 1;
                if (sc === q || sc === 10) break;
              }
            } else {
              p += 1;
            }
          }
          if (d === 0) {
            // Strip multi-line bodies always, and single-line bodies when nothing else follows on the line
            let canStrip = nlCount > 0;
            if (!canStrip && p - openPos > 2) {
              let k = p + 1;
              while (k < len && (text.charCodeAt(k) === 32 || text.charCodeAt(k) === 9 || text.charCodeAt(k) === 13)) k += 1;
              if (k >= len || text.charCodeAt(k) === 10 || (text.charCodeAt(k) === 47 && k + 1 < len && text.charCodeAt(k + 1) === 47)) {
                canStrip = true;
              }
            }
            if (canStrip) {
              out += text.slice(lastCopy, openPos + 1) + (nlCount > 0 ? '\n'.repeat(nlCount) : '') + '}';
              lastCopy = p + 1;
            }
            pos = p + 1;
          } else {
            pos = len;
          }
          skipFnBody = false;
          continue;
        }
        braceDepth += 1;
        pos += 1;
        continue;
      }
      if (ch === 125) {
        if (braceDepth > 0) braceDepth -= 1;
        skipFnBody = false;
        pos += 1;
        continue;
      }
      if (ch === 59) {
        if (braceDepth === 0) skipFnBody = false;
        pos += 1;
        continue;
      }
      // Identifier / keyword
      if ((ch >= 65 && ch <= 90) || (ch >= 97 && ch <= 122) || ch === 95) {
        const start = pos;
        pos += 1;
        while (pos < len) {
          const c = text.charCodeAt(pos);
          if ((c >= 65 && c <= 90) || (c >= 97 && c <= 122) || (c >= 48 && c <= 57) || c === 95) {
            pos += 1;
          } else {
            break;
          }
        }
        if (braceDepth === 0) {
          const word = text.slice(start, pos);
          if (word === 'fn' || word === 'test' || word === 'bench') {
            skipFnBody = true;
          } else if (
            word === 'struct' || word === 'enum' || word === 'extern' ||
            word === 'impl' || word === 'type' || word === 'const' || word === 'static'
          ) {
            skipFnBody = false;
          }
        }
        continue;
      }
      pos += 1;
    }
    if (lastCopy === 0) return text;
    return out + text.slice(lastCopy);
  }

  function getDocRecord(u, now) {
    if (openDocs.has(u)) {
      const doc = openDocs.get(u);
      if (!doc.buf) {
        doc.buf = Buffer.from(doc.text, 'utf8');
        doc.byteLen = doc.buf.length;
      }
      return {
        isOpen: true,
        key: `${u}#g${doc.gen}:v${doc.version}:${doc.text.length}`,
        text: doc.text,
        buf: doc.buf,
        byteLen: doc.byteLen,
        getSig() {
          if (doc.sigText === null || doc.sigText === undefined) {
            doc.sigText = stripBodiesPreservingLines(doc.text);
            doc.sigBuf = Buffer.from(doc.sigText, 'utf8');
            doc.sigByteLen = doc.sigBuf.length;
          }
          return { text: doc.sigText, buf: doc.sigBuf, byteLen: doc.sigByteLen };
        },
      };
    }
    const existing = fileCache.get(u);
    if (existing && (now - existing.checkedAt) < FS_CACHE_TTL_MS) {
      return {
        isOpen: false,
        key: existing.key,
        text: existing.text,
        buf: existing.buf,
        byteLen: existing.byteLen,
        getSig() {
          if (existing.sigText === null) {
            existing.sigText = stripBodiesPreservingLines(existing.text);
            existing.sigBuf = Buffer.from(existing.sigText, 'utf8');
            existing.sigByteLen = existing.sigBuf.length;
          }
          return { text: existing.sigText, buf: existing.sigBuf, byteLen: existing.sigByteLen };
        },
      };
    }
    const p = uriToFsPath(u);
    if (!p) {
      const emptyBuf = Buffer.alloc(0);
      return {
        isOpen: false,
        key: `${u}#none`,
        text: '',
        buf: emptyBuf,
        byteLen: 0,
        getSig: () => ({ text: '', buf: emptyBuf, byteLen: 0 }),
      };
    }
    let st;
    try {
      st = fs.statSync(p);
    } catch {
      fileCache.delete(u);
      const emptyBuf = Buffer.alloc(0);
      return {
        isOpen: false,
        key: `${u}#missing`,
        text: '',
        buf: emptyBuf,
        byteLen: 0,
        getSig: () => ({ text: '', buf: emptyBuf, byteLen: 0 }),
      };
    }
    if (existing && existing.mtimeMs === st.mtimeMs && existing.size === st.size) {
      existing.checkedAt = now;
      return {
        isOpen: false,
        key: existing.key,
        text: existing.text,
        buf: existing.buf,
        byteLen: existing.byteLen,
        getSig() {
          if (existing.sigText === null) {
            existing.sigText = stripBodiesPreservingLines(existing.text);
            existing.sigBuf = Buffer.from(existing.sigText, 'utf8');
            existing.sigByteLen = existing.sigBuf.length;
          }
          return { text: existing.sigText, buf: existing.sigBuf, byteLen: existing.sigByteLen };
        },
      };
    }
    let text = '';
    try {
      text = fs.readFileSync(p, 'utf8');
    } catch {
      text = '';
    }
    const buf = Buffer.from(text, 'utf8');
    const cached = {
      key: `${u}#d${st.mtimeMs}:${st.size}`,
      text,
      buf,
      byteLen: buf.length,
      sigText: null,
      sigBuf: null,
      sigByteLen: 0,
      mtimeMs: st.mtimeMs,
      size: st.size,
      checkedAt: now,
    };
    fileCache.set(u, cached);
    return {
      isOpen: false,
      key: cached.key,
      text: cached.text,
      buf: cached.buf,
      byteLen: cached.byteLen,
      getSig() {
        if (cached.sigText === null) {
          cached.sigText = stripBodiesPreservingLines(cached.text);
          cached.sigBuf = Buffer.from(cached.sigText, 'utf8');
          cached.sigByteLen = cached.sigBuf.length;
        }
        return { text: cached.sigText, buf: cached.sigBuf, byteLen: cached.sigByteLen };
      },
    };
  }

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

  function discoverProjectUris(targetUri, now = Date.now()) {
    const normTarget = normalizeUri(targetUri);
    const fsPath = uriToFsPath(normTarget);
    if (!fsPath) {
      return [normTarget];
    }
    const resolvedTarget = path.resolve(fsPath);
    const dir = path.dirname(resolvedTarget);

    const cachedDir = dirCache.get(dir);
    if (cachedDir && (now - cachedDir.scannedAt) < FS_CACHE_TTL_MS) {
      if (cachedDir.uriSet.has(normTarget)) {
        return cachedDir.uris;
      }
      // Include newly opened unsaved file in this directory
      const uris = [...cachedDir.uris, normTarget];
      cachedDir.uris = uris;
      cachedDir.uriSet.add(normTarget);
      return uris;
    }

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
            dirCache.set(dir, { uris, uriSet: seen, scannedAt: now });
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

    // Sibling / recursive project discovery
    const SKIP_DIRS = new Set(['.git', 'node_modules', 'build', '.dew', 'dist', 'dist-docs', '.astro']);
    const scanDir = (d, recursive = false) => {
      const collected = [];
      const walk = (cur) => {
        if (collected.length > MAX_DISCOVERED_FILES) return;
        let entries;
        try {
          entries = fs.readdirSync(cur, { withFileTypes: true });
        } catch {
          return;
        }
        entries.sort((a, b) => a.name.localeCompare(b.name));
        for (const ent of entries) {
          if (collected.length > MAX_DISCOVERED_FILES) break;
          if (ent.isFile() && (ent.name.endsWith('.dew') || ent.name.endsWith('.dw'))) {
            collected.push(path.join(cur, ent.name));
          } else if (recursive && ent.isDirectory() && !SKIP_DIRS.has(ent.name)) {
            walk(path.join(cur, ent.name));
          }
        }
      };
      walk(d);
      const limit = Math.min(collected.length, MAX_DISCOVERED_FILES);
      for (let i = 0; i < limit; i += 1) {
        addPath(collected[i]);
      }
      if (collected.length > MAX_DISCOVERED_FILES && !warnedDirs.has(d)) {
        warnedDirs.add(d);
        notify('window/logMessage', {
          type: 2,
          message: `Dew LSP: directory ${d} contains more than ${MAX_DISCOVERED_FILES} Dew files; truncated discovery. Add a sources.txt manifest to control package membership.`,
        });
      }
    };
    if (packageRoot) {
      const srcDir = path.join(packageRoot, 'src');
      if (fs.existsSync(srcDir) && fs.statSync(srcDir).isDirectory()) {
        scanDir(srcDir, true);
      } else {
        scanDir(packageRoot, false);
      }
      if (dir !== packageRoot && !dir.startsWith(srcDir + path.sep) && dir !== srcDir) {
        scanDir(dir, false);
      }
    } else {
      scanDir(dir, false);
    }
    const openScopeDir = packageRoot || dir;
    for (const openUri of openDocs.keys()) {
      const op = uriToFsPath(openUri);
      if (!op) continue;
      const resolvedOpen = path.resolve(op);
      if (packageRoot) {
        const srcDir = path.join(packageRoot, 'src');
        const inSrc = fs.existsSync(srcDir) && (resolvedOpen.startsWith(srcDir + path.sep));
        if (inSrc || path.dirname(resolvedOpen) === openScopeDir) {
          addPath(resolvedOpen);
        }
      } else if (path.dirname(resolvedOpen) === dir) {
        addPath(resolvedOpen);
      }
    }
    addPath(resolvedTarget);
    dirCache.set(dir, { uris, uriSet: seen, scannedAt: now });
    return uris;
  }

  function findProjectRootForDir(startDir) {
    let cur = path.resolve(startDir);
    while (true) {
      if (fs.existsSync(path.join(cur, 'dew.json')) || fs.existsSync(path.join(cur, 'sources.txt'))) {
        return cur;
      }
      const parent = path.dirname(cur);
      if (parent === cur) break;
      cur = parent;
    }
    return path.resolve(startDir);
  }

  function collectWorkspaceProjectUris(startDir) {
    const root = findProjectRootForDir(startDir);
    const uris = [];
    const seen = new Set();
    const addPath = (p) => {
      const u = pathToFileURL(path.resolve(p)).href;
      if (!seen.has(u)) {
        seen.add(u);
        uris.push(u);
      }
    };
    const sourcesTxt = path.join(root, 'sources.txt');
    if (fs.existsSync(sourcesTxt)) {
      try {
        for (const rawLine of fs.readFileSync(sourcesTxt, 'utf8').split(/\r?\n/)) {
          const entry = rawLine.trim();
          if (!entry || entry.startsWith('#')) continue;
          const full = path.resolve(root, entry);
          if (openDocs.has(pathToFileURL(full).href) || fs.existsSync(full)) {
            addPath(full);
          }
        }
        if (uris.length > 0) return { root, uris };
      } catch {
        // fall through to directory scan
      }
    }
    const SKIP_DIRS = new Set(['.git', 'node_modules', 'build', '.dew', 'dist', 'dist-docs', '.astro']);
    const srcDir = path.join(root, 'src');
    const scanRoot = fs.existsSync(srcDir) && fs.statSync(srcDir).isDirectory() ? srcDir : root;
    const recursive = scanRoot === srcDir;
    const walk = (cur) => {
      if (uris.length >= MAX_DISCOVERED_FILES) return;
      let entries;
      try {
        entries = fs.readdirSync(cur, { withFileTypes: true });
      } catch {
        return;
      }
      entries.sort((a, b) => a.name.localeCompare(b.name));
      for (const ent of entries) {
        if (uris.length >= MAX_DISCOVERED_FILES) break;
        if (ent.isFile() && (ent.name.endsWith('.dew') || ent.name.endsWith('.dw'))) {
          addPath(path.join(cur, ent.name));
        } else if (recursive && ent.isDirectory() && !SKIP_DIRS.has(ent.name)) {
          walk(path.join(cur, ent.name));
        }
      }
    };
    walk(scanRoot);
    for (const openUri of openDocs.keys()) {
      const op = uriToFsPath(openUri);
      if (!op) continue;
      const resolvedOpen = path.resolve(op);
      if (recursive ? resolvedOpen.startsWith(scanRoot + path.sep) : path.dirname(resolvedOpen) === scanRoot) {
        addPath(resolvedOpen);
      }
    }
    return { root, uris };
  }

  // Bounded LRU cache keyed by ordered (URI, monotonic open-doc gen | disk mtime+size) tuples.
  const projectCache = new Map();
  const MAX_PROJECT_CACHE = 16;
  let nextDocGen = 1;
  let workspaceSymbolsCache = null; // { key, raw, uris, sourceBytes, builtAt }

  function invalidateCacheForUri(uri) {
    const fsPath = uriToFsPath(uri);
    if (fsPath) {
      dirCache.delete(path.dirname(path.resolve(fsPath)));
    }
    fileCache.delete(uri);
    workspaceSymbolsCache = null;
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

  const NL_BUF = Buffer.from('\n');

  function buildConcatView(records, fullIndicesSet) {
    const parts = new Array(records.length);
    const bufs = new Array(records.length);
    const fileStarts = new Array(records.length);
    const fileEnds = new Array(records.length);
    let byteOffset = 0;
    for (let i = 0; i < records.length; i += 1) {
      const rec = records[i];
      let text;
      let buf;
      let byteLen;
      if (fullIndicesSet === null || fullIndicesSet.has(i)) {
        text = rec.text;
        buf = rec.buf;
        byteLen = rec.byteLen;
      } else {
        const sig = rec.getSig();
        text = sig.text;
        buf = sig.buf;
        byteLen = sig.byteLen;
      }
      fileStarts[i] = byteOffset;
      fileEnds[i] = byteOffset + byteLen;
      parts[i] = text;
      bufs[i] = buf;
      byteOffset += byteLen + 1;
    }
    const source = parts.join('\n');
    let _sourceBytes = null;
    return {
      source,
      fileStarts,
      fileEnds,
      get sourceBytes() {
        if (!_sourceBytes) {
          const chunks = new Array(bufs.length * 2 - (bufs.length > 0 ? 1 : 0));
          for (let i = 0; i < bufs.length; i += 1) {
            chunks[i * 2] = bufs[i];
            if (i + 1 < bufs.length) chunks[i * 2 + 1] = NL_BUF;
          }
          _sourceBytes = Buffer.concat(chunks, Math.max(0, byteOffset - 1));
        }
        return _sourceBytes;
      },
    };
  }

  function assembleProject(targetUri) {
    const now = Date.now();
    const normTarget = normalizeUri(targetUri);
    const uris = discoverProjectUris(normTarget, now);
    let targetIndex = uris.indexOf(normTarget);
    if (targetIndex < 0) {
      uris.push(normTarget);
      targetIndex = uris.length - 1;
    }
    const records = new Array(uris.length);
    const keyParts = new Array(uris.length);
    for (let i = 0; i < uris.length; i += 1) {
      const rec = getDocRecord(uris[i], now);
      records[i] = rec;
      keyParts[i] = rec.key;
    }
    const cacheKey = keyParts.join('|');
    const cached = cacheGetProject(cacheKey);
    if (cached) {
      return { ...cached, targetIndex };
    }

    const entry = {
      uris,
      records,
      _fullView: null,
      _leanViews: new Map(),
      _singleViews: new Map(),
      getFullView() {
        if (!this._fullView) {
          this._fullView = buildConcatView(this.records, null);
        }
        return this._fullView;
      },
      getLeanView(idx) {
        let view = this._leanViews.get(idx);
        if (!view) {
          view = buildConcatView(this.records, new Set([idx]));
          this._leanViews.set(idx, view);
        }
        return view;
      },
      getSingleView(idx) {
        let view = this._singleViews.get(idx);
        if (!view) {
          const rec = this.records[idx];
          view = {
            source: rec.text,
            sourceBytes: rec.buf,
            fileStarts: [0],
            fileEnds: [rec.byteLen],
          };
          this._singleViews.set(idx, view);
        }
        return view;
      },
      cache: {
        diagnosticsRaw: null,
        diagnosticsByFile: new Map(),
        fileIndexByFile: new Map(),
        semanticTokensByFile: new Map(),
        docSymbolsByFile: new Map(),
        foldingRangesByFile: new Map(),
        codeLensesByFile: new Map(),
        hoverByKey: new Map(),
        defByKey: new Map(),
        typeDefByKey: new Map(),
        highlightsByKey: new Map(),
        inlayHintsByKey: new Map(),
      },
    };
    cacheSetProject(cacheKey, entry);
    return { ...entry, targetIndex };
  }

  function sliceBytes(sourceBytes, start, end) {
    if (end <= start || start >= sourceBytes.length) return '';
    return sourceBytes.subarray(start, Math.min(end, sourceBytes.length)).toString('utf8');
  }

  function decodeDiagnosticsForFile(raw, expectedFileIdx) {
    const out = [];
    for (let i = 0; i + 6 < raw.length; i += 7) {
      if (expectedFileIdx !== null && raw[i] !== expectedFileIdx) continue;
      const codeNum = raw[i + 6];
      const [codeStr, message] = DIAGNOSTIC_MESSAGES[codeNum] || [`E${String(codeNum).padStart(3, '0')}`, 'Analysis error'];
      out.push({
        range: makeRange(raw[i + 1], raw[i + 2], raw[i + 3], raw[i + 4]),
        severity: raw[i + 5],
        code: codeStr,
        source: 'dewdrop',
        message,
      });
    }
    return out;
  }

  const SCALAR_TYPE_SET = new Set([
    'U8', 'u8', 'I8', 'i8', 'U16', 'u16', 'I16', 'i16', 'I32', 'i32', 'U32', 'u32',
    'I64', 'i64', 'U64', 'u64', 'USize', 'usize', 'ISize', 'isize', 'F32', 'f32', 'F64', 'f64',
    'Bool', 'bool', 'Unit', 'String', 'string', 'Array', 'Ref', 'V128', 'v128',
    'I8x16', 'i8x16', 'U8x16', 'u8x16', 'U8x32', 'u8x32', 'I16x8', 'i16x8', 'U16x8', 'u16x8',
    'I32x4', 'i32x4', 'U32x4', 'u32x4', 'I32x8', 'i32x8', 'U32x8', 'u32x8',
    'I64x2', 'i64x2', 'U64x2', 'u64x2', 'U64x4', 'u64x4',
    'F16x8', 'f16x8', 'F32x4', 'f32x4', 'F64x2', 'f64x2', 'F64x4', 'f64x4',
  ]);
  const PRELUDE_SET = new Set(['Option', 'Result', 'Some', 'None', 'Ok', 'Err']);
  const HOVER_KEYWORD_SET = new Set([
    'guard', 'unsafe', 'static', 'const', 'opaque', 'uninit', 'zeroed',
    'recursive', 'extern', 'export', 'freestanding', 'spawn', 'join', 'match', 'while', 'for', 'test', 'bench',
  ]);
  const DIRECTIVE_SET = new Set(['#feature', '#locality', '#repr', '#align', '#non_zero', '#section']);

  function buildLineStartsBytes(buf, start, end) {
    const starts = [start];
    for (let i = start; i < end; i += 1) {
      const b = buf[i];
      if (b === 10) {
        starts.push(i + 1);
      } else if (b === 13) {
        if (i + 1 < end && buf[i + 1] === 10) i += 1;
        starts.push(i + 1);
      }
    }
    return starts;
  }

  function byteOffsetToPos(buf, lineStarts, fileEnd, targetOffset) {
    const off = Math.min(Math.max(targetOffset, lineStarts[0]), fileEnd);
    let lo = 0;
    let hi = lineStarts.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (lineStarts[mid] <= off) lo = mid;
      else hi = mid - 1;
    }
    const lineStart = lineStarts[lo];
    // Fast ASCII check; falls back to exact UTF-16 code-unit count on non-ASCII bytes
    let col = 0;
    for (let p = lineStart; p < off;) {
      const b = buf[p];
      if (b < 128) { p += 1; col += 1; }
      else if (b >= 194 && b <= 223) { p += 2; col += 1; }
      else if (b >= 224 && b <= 239) { p += 3; col += 1; }
      else if (b >= 240 && b <= 244) { p += 4; col += 2; }
      else { p += 1; col += 1; }
    }
    return { line: lo, character: col };
  }

  function posToByteOffset(buf, lineStarts, fileEnd, line, targetCol) {
    if (line < 0) return lineStarts[0];
    if (line >= lineStarts.length) return fileEnd;
    let p = lineStarts[line];
    const lineEnd = line + 1 < lineStarts.length ? lineStarts[line + 1] : fileEnd;
    let col = 0;
    while (p < lineEnd) {
      if (col >= targetCol) return p;
      const b = buf[p];
      if (b === 10 || b === 13) return p;
      let stepB = 1;
      let stepU = 1;
      if (b >= 194 && b <= 223 && p + 1 < lineEnd) stepB = 2;
      else if (b >= 224 && b <= 239 && p + 2 < lineEnd) stepB = 3;
      else if (b >= 240 && b <= 244 && p + 3 < lineEnd) { stepB = 4; stepU = 2; }
      if (col + stepU > targetCol) return p;
      p += stepB;
      col += stepU;
    }
    return p;
  }

  function findDocCommentBytes(buf, fileStart, declStart) {
    let lineStart = declStart;
    while (lineStart > fileStart && buf[lineStart - 1] !== 10 && buf[lineStart - 1] !== 13) {
      lineStart -= 1;
    }
    let docStart = 0;
    let docEnd = 0;
    let cur = lineStart;
    let sawDoc = false;
    while (cur > fileStart) {
      let prevEnd = cur;
      if (prevEnd > fileStart && buf[prevEnd - 1] === 10) prevEnd -= 1;
      if (prevEnd > fileStart && buf[prevEnd - 1] === 13) prevEnd -= 1;
      let prevStart = prevEnd;
      while (prevStart > fileStart && buf[prevStart - 1] !== 10 && buf[prevStart - 1] !== 13) {
        prevStart -= 1;
      }
      let p = prevStart;
      while (p < prevEnd && (buf[p] === 32 || buf[p] === 9)) p += 1;
      if (p + 1 < prevEnd && buf[p] === 47 && buf[p + 1] === 47) {
        if (!sawDoc) { docEnd = prevEnd; sawDoc = true; }
        docStart = prevStart;
        cur = prevStart;
      } else if (!sawDoc && p < prevEnd && buf[p] === 35) {
        // Skip leading #repr / #align / #feature / #locality / #section / #non_zero directive line
        cur = prevStart;
      } else {
        break;
      }
    }
    return sawDoc ? sliceBytes(buf, docStart, docEnd) : '';
  }

  function findDocCommentAtLine(origBuf, targetLine) {
    if (!origBuf || origBuf.length === 0 || targetLine <= 0) return '';
    let line = 0;
    let pos = 0;
    const len = origBuf.length;
    while (pos < len && line < targetLine) {
      const b = origBuf[pos];
      pos += 1;
      if (b === 10) line += 1;
      else if (b === 13) {
        if (pos < len && origBuf[pos] === 10) pos += 1;
        line += 1;
      }
    }
    return findDocCommentBytes(origBuf, 0, pos);
  }

  function getFileIndex(proj, fileIdx) {
    let idx = proj.cache.fileIndexByFile.get(fileIdx);
    if (idx) return idx;
    const view = proj.getLeanView(fileIdx);
    const raw = dew.analyze_file_index(view.source, view.fileStarts, view.fileEnds, fileIdx);
    const diagCount = raw[0] || 0;
    const declCount = raw[1] || 0;
    const bindCount = raw[2] || 0;
    const refCount = raw[3] || 0;

    const diagOff = 5;
    const declOff = diagOff + diagCount * 7;
    const bindOff = declOff + declCount * 10;
    const refOff = bindOff + bindCount * 10;

    const diagnostics = [];
    for (let i = 0; i < diagCount; i += 1) {
      const b = diagOff + i * 7;
      const codeNum = raw[b + 6];
      const [codeStr, message] = DIAGNOSTIC_MESSAGES[codeNum] || [`E${String(codeNum).padStart(3, '0')}`, 'Analysis error'];
      diagnostics.push({
        range: makeRange(raw[b + 1], raw[b + 2], raw[b + 3], raw[b + 4]),
        severity: raw[b + 5],
        code: codeStr,
        source: 'dewdrop',
        message,
      });
    }

    // Build sorted ref intervals for O(log R) lookup at any cursor position
    const refs = new Array(refCount);
    for (let i = 0; i < refCount; i += 1) {
      const b = refOff + i * 7;
      refs[i] = {
        s: raw[b + 1],
        e: raw[b + 2],
        role: raw[b + 3],
        td: raw[b + 4],
        tb: raw[b + 5],
        parent: raw[b + 6],
      };
    }
    refs.sort((a, b) => a.s - b.s || a.e - b.e);

    const lineStartsCache = new Map();
    function getLineStarts(fidx) {
      let ls = lineStartsCache.get(fidx);
      if (!ls) {
        ls = buildLineStartsBytes(view.sourceBytes, view.fileStarts[fidx], view.fileEnds[fidx]);
        lineStartsCache.set(fidx, ls);
      }
      return ls;
    }

    const topDeclCache = new Map();
    function findTopDeclByName(name) {
      if (!name) return 0;
      if (topDeclCache.has(name)) return topDeclCache.get(name);
      const buf = view.sourceBytes;
      const nlen = Buffer.byteLength(name, 'utf8');
      const b0 = name.charCodeAt(0);
      let found = 0;
      for (let i = 0; i < declCount; i += 1) {
        const b = declOff + i * 10;
        const k = raw[b + 1];
        if ((k >= 1 && k <= 5) || k === 10 || k === 11) {
          const ns = raw[b + 2];
          const ne = raw[b + 3];
          if (ne - ns === nlen && (b0 >= 128 || buf[ns] === b0)) {
            if (sliceBytes(buf, ns, ne) === name) {
              found = i + 1;
              break;
            }
          }
        }
      }
      topDeclCache.set(name, found);
      return found;
    }

    function resolveTypeNameToDecl(typeText) {
      let clean = typeText.trim();
      const refM = /^Ref\s*<\s*([A-Za-z_][A-Za-z0-9_]*)/.exec(clean);
      const baseName = refM ? refM[1] : (/^([A-Za-z_][A-Za-z0-9_]*)/.exec(clean)?.[1] || '');
      if (!baseName) return 0;
      let d1 = findTopDeclByName(baseName);
      for (let hops = 0; d1 > 0 && hops < 4; hops += 1) {
        const db = declOff + (d1 - 1) * 10;
        if (raw[db + 1] !== 4) break; // not type alias
        const sig = sliceBytes(view.sourceBytes, raw[db + 4], raw[db + 5]);
        const eqIdx = sig.indexOf('=');
        if (eqIdx < 0) break;
        const rhs = sig.slice(eqIdx + 1).trim();
        const rRef = /^Ref\s*<\s*([A-Za-z_][A-Za-z0-9_]*)/.exec(rhs);
        const rName = rRef ? rRef[1] : (/^([A-Za-z_][A-Za-z0-9_]*)/.exec(rhs)?.[1] || '');
        const nextD = rName ? findTopDeclByName(rName) : 0;
        if (!nextD || nextD === d1) break;
        d1 = nextD;
      }
      return d1;
    }

    function findRefAt(off) {
      // Binary search for strict interior [s, e) first, fallback to end boundary off === e
      let lo = 0;
      let hi = refs.length - 1;
      let upper = refs.length;
      while (lo <= hi) {
        const mid = (lo + hi) >> 1;
        if (refs[mid].s <= off) lo = mid + 1;
        else { upper = mid; hi = mid - 1; }
      }
      let endHit = null;
      for (let i = upper - 1; i >= 0; i -= 1) {
        const r = refs[i];
        if (r.e < off) {
          if (off - r.s > 256) break;
          continue;
        }
        if (off >= r.s && off < r.e) return r;
        if (off === r.e && !endHit) endHit = r;
      }
      return endHit;
    }

    idx = {
      fileIdx,
      view,
      raw,
      diagnostics,
      declOff,
      declCount,
      bindOff,
      bindCount,
      refs,
      getLineStarts,
      findRefAt,
      findTopDeclByName,
      resolveTypeNameToDecl,
      posToOffset(line, col) {
        return posToByteOffset(view.sourceBytes, getLineStarts(fileIdx), view.fileEnds[fileIdx], line, col);
      },
      offsetToRange(fidx, s, e) {
        const ls = getLineStarts(fidx);
        const fe = view.fileEnds[fidx];
        return {
          start: byteOffsetToPos(view.sourceBytes, ls, fe, s),
          end: byteOffsetToPos(view.sourceBytes, ls, fe, e),
        };
      },
    };
    proj.cache.fileIndexByFile.set(fileIdx, idx);
    proj.cache.diagnosticsByFile.set(fileIdx, diagnostics);
    return idx;
  }

  function publishDiagnosticsFor(uri, onlyTarget = false) {
    const proj = assembleProject(uri);
    const hasIndex = typeof dew.analyze_file_index === 'function';
    if (hasIndex) {
      if (onlyTarget) {
        const idx = getFileIndex(proj, proj.targetIndex);
        notify('textDocument/publishDiagnostics', { uri: proj.uris[proj.targetIndex], diagnostics: idx.diagnostics });
        return;
      }
      for (let i = 0; i < proj.uris.length; i += 1) {
        const docUri = proj.uris[i];
        if (!openDocs.has(docUri)) continue;
        const idx = getFileIndex(proj, i);
        notify('textDocument/publishDiagnostics', { uri: docUri, diagnostics: idx.diagnostics });
      }
      return;
    }
    const full = proj.getFullView();
    if (proj.cache.diagnosticsRaw === null) {
      proj.cache.diagnosticsRaw = dew.analyze_diagnostics(full.source, full.fileStarts, full.fileEnds);
    }
    const raw = proj.cache.diagnosticsRaw;
    for (let i = 0; i < proj.uris.length; i += 1) {
      const docUri = proj.uris[i];
      if (!openDocs.has(docUri)) continue;
      notify('textDocument/publishDiagnostics', { uri: docUri, diagnostics: decodeDiagnosticsForFile(raw, i) });
    }
  }

  function handleHover(params) {
    const proj = assembleProject(params.textDocument.uri);
    const key = `${proj.targetIndex}:${params.position.line}:${params.position.character}`;
    if (proj.cache.hoverByKey.has(key)) return proj.cache.hoverByKey.get(key);
    if (typeof dew.analyze_file_index === 'function') {
      const idx = getFileIndex(proj, proj.targetIndex);
      const off = idx.posToOffset(params.position.line, params.position.character);
      const buf = idx.view.sourceBytes;
      const fsOff = idx.view.fileStarts[proj.targetIndex];
      const feOff = idx.view.fileEnds[proj.targetIndex];
      const r = idx.findRefAt(off);
      let result = null;
      if (r && (r.tb > 0 || r.td > 0)) {
        const range = idx.offsetToRange(proj.targetIndex, r.s, r.e);
        if (r.tb > 0 && r.tb <= idx.bindCount) {
          const bb = idx.bindOff + (r.tb - 1) * 10;
          const bkind = idx.raw[bb + 7];
          const name = sliceBytes(buf, idx.raw[bb + 5], idx.raw[bb + 6]);
          const sig = sliceBytes(buf, idx.raw[bb + 8], idx.raw[bb + 9]);
          const prefix =
            bkind === 1 ? '(parameter) '
              : bkind === 3 ? 'var '
                : bkind === 4 ? '(task) let '
                  : bkind === 6 ? '(type param) '
                    : 'let ';
          const codeBlock = sig ? `${prefix}${name}: ${sig}` : `${prefix}${name}`;
          result = { contents: { kind: 'markdown', value: `\`\`\`dew\n${codeBlock}\n\`\`\`` }, range };
        } else if (r.td > 0 && r.td <= idx.declCount) {
          const db = idx.declOff + (r.td - 1) * 10;
          const df = idx.raw[db];
          const name = sliceBytes(buf, idx.raw[db + 2], idx.raw[db + 3]);
          const sig = sliceBytes(buf, idx.raw[db + 4], idx.raw[db + 5]);
          let rawDoc = '';
          if (df === proj.targetIndex) {
            rawDoc = findDocCommentBytes(buf, idx.view.fileStarts[df], idx.raw[db + 4]);
          } else if (df < proj.records.length) {
            const declLine = byteOffsetToPos(buf, idx.getLineStarts(df), idx.view.fileEnds[df], idx.raw[db + 4]).line;
            rawDoc = findDocCommentAtLine(proj.records[df].buf, declLine);
          }
          const doc = cleanDocComment(rawDoc);
          const parts = [`\`\`\`dew\n${sig || name}\n\`\`\``];
          if (doc) parts.push(doc);
          result = { contents: { kind: 'markdown', value: parts.join('\n\n') }, range };
        }
      } else {
        // Check keyword / builtin / scalar type / prelude / #directive under cursor in O(1)
        let ws = off;
        let we = off;
        const isWordB = (b) => (b >= 65 && b <= 90) || (b >= 97 && b <= 122) || (b >= 48 && b <= 57) || b === 95;
        while (ws > fsOff && isWordB(buf[ws - 1])) ws -= 1;
        while (we < feOff && isWordB(buf[we])) we += 1;
        if (ws > fsOff && buf[ws - 1] === 35) ws -= 1; // #directive
        if (we > ws) {
          const tok = sliceBytes(buf, ws, we);
          let codeBlock = '';
          let extraDoc = '';
          if (DIRECTIVE_SET.has(tok)) {
            codeBlock = `directive ${tok}`;
            extraDoc = BUILTIN_DOCS[tok] || '';
          } else if (SCALAR_TYPE_SET.has(tok)) {
            codeBlock = `type ${tok}`;
            extraDoc = BUILTIN_DOCS[tok] || '';
          } else if (PRELUDE_SET.has(tok)) {
            codeBlock = (tok === 'Option' || tok === 'Result') ? `prelude enum ${tok}` : `prelude variant ${tok}`;
            extraDoc = BUILTIN_DOCS[tok] || '';
          } else if (BUILTIN_SIGNATURES[tok] || BUILTIN_DOCS[tok]) {
            if (HOVER_KEYWORD_SET.has(tok)) {
              codeBlock = `keyword ${tok}`;
            } else {
              codeBlock = BUILTIN_SIGNATURES[tok] || `builtin fn ${tok}`;
            }
            extraDoc = BUILTIN_DOCS[tok] || '';
          } else if (HOVER_KEYWORD_SET.has(tok)) {
            codeBlock = `keyword ${tok}`;
          }
          if (codeBlock) {
            const parts = [`\`\`\`dew\n${codeBlock}\n\`\`\``];
            if (extraDoc) parts.push(extraDoc);
            result = {
              contents: { kind: 'markdown', value: parts.join('\n\n') },
              range: idx.offsetToRange(proj.targetIndex, ws, we),
            };
          }
        }
      }
      proj.cache.hoverByKey.set(key, result);
      return result;
    }
    const view = proj.getLeanView(proj.targetIndex);
    const res = dew.query_hover(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found) {
      proj.cache.hoverByKey.set(key, null);
      return null;
    }
    const name = sliceBytes(view.sourceBytes, res.name_start, res.name_end);
    const sig = sliceBytes(view.sourceBytes, res.sig_start, res.sig_end);
    const doc = cleanDocComment(sliceBytes(view.sourceBytes, res.doc_start, res.doc_end));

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
    const result = {
      contents: { kind: 'markdown', value: parts.join('\n\n') },
      range: makeRange(res.range_start_line, res.range_start_col, res.range_end_line, res.range_end_col),
    };
    proj.cache.hoverByKey.set(key, result);
    return result;
  }

  function handleDefinition(params) {
    const proj = assembleProject(params.textDocument.uri);
    const key = `${proj.targetIndex}:${params.position.line}:${params.position.character}`;
    if (proj.cache.defByKey.has(key)) return proj.cache.defByKey.get(key);
    if (typeof dew.analyze_file_index === 'function') {
      const idx = getFileIndex(proj, proj.targetIndex);
      const off = idx.posToOffset(params.position.line, params.position.character);
      const r = idx.findRefAt(off);
      let out = null;
      if (r) {
        if (r.tb > 0 && r.tb <= idx.bindCount) {
          const bb = idx.bindOff + (r.tb - 1) * 10;
          const ownerD = idx.raw[bb];
          const df = ownerD < idx.declCount ? idx.raw[idx.declOff + ownerD * 10] : proj.targetIndex;
          out = { uri: proj.uris[df], range: idx.offsetToRange(df, idx.raw[bb + 5], idx.raw[bb + 6]) };
        } else if (r.td > 0 && r.td <= idx.declCount) {
          const db = idx.declOff + (r.td - 1) * 10;
          const df = idx.raw[db];
          if (df < proj.uris.length) {
            out = { uri: proj.uris[df], range: idx.offsetToRange(df, idx.raw[db + 2], idx.raw[db + 3]) };
          }
        }
      }
      proj.cache.defByKey.set(key, out);
      return out;
    }
    const view = proj.getLeanView(proj.targetIndex);
    const res = dew.query_definition(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    const out = (!res.found || res.file_idx >= proj.uris.length)
      ? null
      : {
          uri: proj.uris[res.file_idx],
          range: makeRange(res.start_line, res.start_col, res.end_line, res.end_col),
        };
    proj.cache.defByKey.set(key, out);
    return out;
  }

  function handleReferences(params) {
    const proj = assembleProject(params.textDocument.uri);
    const view = proj.getFullView();
    const includeDecl = params.context?.includeDeclaration !== false;
    const raw = dew.query_references(
      view.source,
      view.fileStarts,
      view.fileEnds,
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
    const docText = proj.records[proj.targetIndex].text;
    const off = utf16PositionToOffset(docText, pos);
    let s = off;
    while (s > 0 && /[A-Za-z0-9_]/.test(docText[s - 1])) s -= 1;
    return docText.slice(s, off).toLowerCase();
  }

  function isWordByte(b) {
    return (b >= 65 && b <= 90) || (b >= 97 && b <= 122) || (b >= 48 && b <= 57) || b === 95;
  }

  function handleCompletion(params) {
    const proj = assembleProject(params.textDocument.uri);
    const prefixLower = extractPrefixAt(proj, params.position);

    if (typeof dew.analyze_file_index === 'function') {
      const idx = getFileIndex(proj, proj.targetIndex);
      const buf = idx.view.sourceBytes;
      const fsOff = idx.view.fileStarts[proj.targetIndex];
      const off = idx.posToOffset(params.position.line, params.position.character);
      let ws = off;
      while (ws > fsOff && isWordByte(buf[ws - 1])) ws -= 1;
      let p = ws;
      while (p > fsOff && (buf[p - 1] === 32 || buf[p - 1] === 9)) p -= 1;

      const items = [];
      const seen = new Set();
      const pushItem = (label, lspKind, detail, sortTier, docText) => {
        if (!label || seen.has(label)) return;
        if (prefixLower && !label.toLowerCase().startsWith(prefixLower)) return;
        seen.add(label);
        const item = { label, kind: lspKind, sortText: `${sortTier}${label}` };
        if (detail) item.detail = detail;
        if (docText) item.documentation = { kind: 'markdown', value: docText };
        items.push(item);
      };

      // Case 1: `#directive` completion
      if (ws > fsOff && buf[ws - 1] === 35) {
        for (let bid = 120; bid <= 125; bid += 1) {
          const entry = BUILTIN_COMPLETIONS[bid];
          if (entry) pushItem(entry[0], entry[1], entry[2], '0_', BUILTIN_DOCS[`#${entry[0]}`]);
        }
        return items;
      }

      // Case 2: `Enum::` variant completion
      if (p >= fsOff + 2 && buf[p - 1] === 58 && buf[p - 2] === 58) {
        let qEnd = p - 2;
        while (qEnd > fsOff && (buf[qEnd - 1] === 32 || buf[qEnd - 1] === 9)) qEnd -= 1;
        let qStart = qEnd;
        while (qStart > fsOff && isWordByte(buf[qStart - 1])) qStart -= 1;
        if (qEnd > qStart) {
          const qName = sliceBytes(buf, qStart, qEnd);
          if (qName === 'Option') {
            for (const bid of [110, 111]) {
              const e = BUILTIN_COMPLETIONS[bid];
              pushItem(e[0], e[1], e[2], '0_', BUILTIN_DOCS[e[0]]);
            }
            return items;
          }
          if (qName === 'Result') {
            for (const bid of [112, 113]) {
              const e = BUILTIN_COMPLETIONS[bid];
              pushItem(e[0], e[1], e[2], '0_', BUILTIN_DOCS[e[0]]);
            }
            return items;
          }
          const d1 = idx.findTopDeclByName(qName);
          if (d1 > 0) {
            for (let i = 0; i < idx.declCount; i += 1) {
              const db = idx.declOff + i * 10;
              if (idx.raw[db + 1] === 8 && idx.raw[db + 9] === d1) {
                const nm = sliceBytes(buf, idx.raw[db + 2], idx.raw[db + 3]);
                const sig = sliceBytes(buf, idx.raw[db + 4], idx.raw[db + 5]);
                pushItem(nm, declKindToCompletionKind(8), sig, '0_');
              }
            }
            return items;
          }
        }
      }

      // Case 3: `expr.` member completion (fast-path simple `ident.`, fallback to Wasm for chained exprs)
      if (p > fsOff && buf[p - 1] === 46) {
        let rEnd = p - 1;
        while (rEnd > fsOff && (buf[rEnd - 1] === 32 || buf[rEnd - 1] === 9)) rEnd -= 1;
        let rStart = rEnd;
        while (rStart > fsOff && isWordByte(buf[rStart - 1])) rStart -= 1;
        let beforeRecv = rStart;
        while (beforeRecv > fsOff && (buf[beforeRecv - 1] === 32 || buf[beforeRecv - 1] === 9)) beforeRecv -= 1;
        const isSimpleIdent = rEnd > rStart && (beforeRecv === fsOff || (buf[beforeRecv - 1] !== 46 && buf[beforeRecv - 1] !== 41 && buf[beforeRecv - 1] !== 93));
        if (isSimpleIdent) {
          const recvName = sliceBytes(buf, rStart, rEnd);
          let typeText = '';
          // Resolve local binding in scope
          let bestScopeSpan = 0xffffffff;
          for (let i = 0; i < idx.bindCount; i += 1) {
            const bb = idx.bindOff + i * 10;
            const ss = idx.raw[bb + 3];
            const se = idx.raw[bb + 4];
            if (rStart >= ss && rStart <= se) {
              const ns = idx.raw[bb + 5];
              const ne = idx.raw[bb + 6];
              if (ne - ns === rEnd - rStart && buf[ns] === buf[rStart] && sliceBytes(buf, ns, ne) === recvName) {
                if (se - ss <= bestScopeSpan) {
                  bestScopeSpan = se - ss;
                  typeText = sliceBytes(buf, idx.raw[bb + 8], idx.raw[bb + 9]);
                }
              }
            }
          }
          if (!typeText) {
            const gd = idx.findTopDeclByName(recvName);
            if (gd > 0) {
              const gdb = idx.declOff + (gd - 1) * 10;
              const dk = idx.raw[gdb + 1];
              if (dk === 10 || dk === 11) {
                const sig = sliceBytes(buf, idx.raw[gdb + 4], idx.raw[gdb + 5]);
                const ci = sig.indexOf(':');
                if (ci >= 0) typeText = sig.slice(ci + 1).trim();
              }
            }
          }
          if (typeText) {
            const ownerD1 = idx.resolveTypeNameToDecl(typeText);
            if (ownerD1 > 0) {
              for (let i = 0; i < idx.declCount; i += 1) {
                const db = idx.declOff + i * 10;
                if (idx.raw[db + 1] === 7 && idx.raw[db + 9] === ownerD1) {
                  const nm = sliceBytes(buf, idx.raw[db + 2], idx.raw[db + 3]);
                  const sig = sliceBytes(buf, idx.raw[db + 4], idx.raw[db + 5]);
                  pushItem(nm, declKindToCompletionKind(7), sig, '0_');
                }
              }
            }
            if (/\bArray\s*</.test(typeText)) {
              for (const bid of [101, 102]) {
                const e = BUILTIN_COMPLETIONS[bid];
                pushItem(e[0], e[1], e[2], '0_', BUILTIN_DOCS[e[0]]);
              }
            } else if (/\bString\b|\bstring\b/.test(typeText)) {
              const e = BUILTIN_COMPLETIONS[101];
              pushItem(e[0], e[1], e[2], '0_', BUILTIN_DOCS[e[0]]);
            }
            return items;
          }
          // Fall through to Wasm if type couldn't be resolved simply
        }
      } else {
        // Case 3b: Struct literal field completion inside `StructName::{ field: val; <cursor> }`
        let scanP = ws;
        let bDepth = 0;
        let sawColonBeforeSemi = false;
        let litOpen = -1;
        while (scanP > fsOff) {
          scanP -= 1;
          const c = buf[scanP];
          if (c === 125) bDepth += 1;
          else if (c === 123) {
            if (bDepth === 0) { litOpen = scanP; break; }
            bDepth -= 1;
          } else if (bDepth === 0 && c === 58) {
            sawColonBeforeSemi = true;
          } else if (bDepth === 0 && c === 59) {
            sawColonBeforeSemi = false;
          }
        }
        if (litOpen >= fsOff + 2 && !sawColonBeforeSemi) {
          let lp = litOpen;
          while (lp > fsOff && (buf[lp - 1] === 32 || buf[lp - 1] === 9 || buf[lp - 1] === 10 || buf[lp - 1] === 13)) lp -= 1;
          if (lp >= fsOff + 2 && buf[lp - 1] === 58 && buf[lp - 2] === 58) {
            lp -= 2;
            while (lp > fsOff && (buf[lp - 1] === 32 || buf[lp - 1] === 9)) lp -= 1;
            if (lp > fsOff && buf[lp - 1] === 62) {
              let g = lp - 1; let gd = 1;
              while (g > fsOff && gd > 0) { g -= 1; if (buf[g] === 62) gd += 1; else if (buf[g] === 60) gd -= 1; }
              if (gd === 0) {
                lp = g;
                while (lp > fsOff && (buf[lp - 1] === 32 || buf[lp - 1] === 9)) lp -= 1;
                if (lp >= fsOff + 2 && buf[lp - 1] === 58 && buf[lp - 2] === 58) lp -= 2;
              }
            }
            while (lp > fsOff && (buf[lp - 1] === 32 || buf[lp - 1] === 9)) lp -= 1;
            const sEnd = lp;
            while (lp > fsOff && isWordByte(buf[lp - 1])) lp -= 1;
            if (sEnd > lp) {
              const sName = sliceBytes(buf, lp, sEnd);
              const sd1 = idx.findTopDeclByName(sName);
              if (sd1 > 0) {
                for (let i = 0; i < idx.declCount; i += 1) {
                  const db = idx.declOff + i * 10;
                  if (idx.raw[db + 1] === 7 && idx.raw[db + 9] === sd1) {
                    const nm = sliceBytes(buf, idx.raw[db + 2], idx.raw[db + 3]);
                    const sig = sliceBytes(buf, idx.raw[db + 4], idx.raw[db + 5]);
                    pushItem(nm, declKindToCompletionKind(7), sig, '0_');
                  }
                }
                if (items.length > 0) return items;
              }
            }
          }
        }

        // Case 4: General identifier completion (in-scope bindings + top-level decls + builtins/keywords)
        // Find enclosing fn/test decl to filter local bindings
        let encDecl = -1;
        for (let i = 0; i < idx.declCount; i += 1) {
          const db = idx.declOff + i * 10;
          if (idx.raw[db] === proj.targetIndex) {
            const k = idx.raw[db + 1];
            if ((k === 1 || k === 6) && off >= idx.raw[db + 4] && off <= idx.raw[db + 7]) {
              encDecl = i;
              break;
            }
          }
        }
        if (encDecl >= 0) {
          for (let i = 0; i < idx.bindCount; i += 1) {
            const bb = idx.bindOff + i * 10;
            if (idx.raw[bb] === encDecl && off >= idx.raw[bb + 3] && off <= idx.raw[bb + 4]) {
              const ns = idx.raw[bb + 5];
              const ne = idx.raw[bb + 6];
              if (prefixLower && ne > ns && ((buf[ns] | 32) !== prefixLower.charCodeAt(0))) continue;
              const nm = sliceBytes(buf, ns, ne);
              const ty = sliceBytes(buf, idx.raw[bb + 8], idx.raw[bb + 9]) || undefined;
              pushItem(nm, declKindToCompletionKind(20 + idx.raw[bb + 7]), ty, '0_');
            }
          }
        }
        for (let i = 0; i < idx.declCount; i += 1) {
          const db = idx.declOff + i * 10;
          const k = idx.raw[db + 1];
          if ((k >= 1 && k <= 5) || k === 10 || k === 11) {
            const ns = idx.raw[db + 2];
            const ne = idx.raw[db + 3];
            if (prefixLower && ne > ns && ((buf[ns] | 32) !== prefixLower.charCodeAt(0))) continue;
            const nm = sliceBytes(buf, ns, ne);
            const sig = sliceBytes(buf, idx.raw[db + 4], idx.raw[db + 5]) || undefined;
            pushItem(nm, declKindToCompletionKind(k), sig, '1_');
          }
        }
        for (let bid = 1; bid <= 98; bid += 1) {
          const entry = BUILTIN_COMPLETIONS[bid];
          if (!entry) continue;
          pushItem(entry[0], entry[1], entry[2], '2_', BUILTIN_DOCS[entry[0]]);
        }
        return items;
      }
    }

    const view = proj.getLeanView(proj.targetIndex);
    const raw = dew.query_completions(view.source, view.fileStarts, view.fileEnds, {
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
        label = sliceBytes(view.sourceBytes, raw[i + 1], raw[i + 2]);
        detail = sliceBytes(view.sourceBytes, raw[i + 3], raw[i + 4]) || undefined;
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
    let cached = proj.cache.docSymbolsByFile.get(proj.targetIndex);
    if (cached) return cached;
    const single = proj.getSingleView(proj.targetIndex);
    const raw = dew.query_document_symbols(single.source, single.fileStarts, single.fileEnds, 0);
    const roots = [];
    const containers = [];
    for (let i = 0; i + 11 < raw.length; i += 12) {
      const kind = raw[i];
      const parentOne = raw[i + 1];
      const name = sliceBytes(single.sourceBytes, raw[i + 2], raw[i + 3]) || '<unnamed>';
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
    proj.cache.docSymbolsByFile.set(proj.targetIndex, roots);
    return roots;
  }

  function handleSignatureHelp(params) {
    const proj = assembleProject(params.textDocument.uri);
    if (typeof dew.analyze_file_index === 'function') {
      const idx = getFileIndex(proj, proj.targetIndex);
      const buf = idx.view.sourceBytes;
      const fsOff = idx.view.fileStarts[proj.targetIndex];
      const off = idx.posToOffset(params.position.line, params.position.character);
      // Scan backward for enclosing unmatched '(' while counting commas at depth 0
      let p = off;
      let pDepth = 0;
      let bDepth = 0;
      let cDepth = 0;
      let activeParam = 0;
      let openPos = -1;
      while (p > fsOff) {
        p -= 1;
        const c = buf[p];
        if (c === 34 || c === 39) {
          const q = c;
          while (p > fsOff) {
            p -= 1;
            if (buf[p] === q && (p === fsOff || buf[p - 1] !== 92)) break;
          }
          continue;
        }
        if (c === 41) pDepth += 1;
        else if (c === 40) {
          if (pDepth === 0 && bDepth === 0 && cDepth === 0) {
            openPos = p;
            break;
          }
          if (pDepth > 0) pDepth -= 1;
        } else if (c === 93) bDepth += 1;
        else if (c === 91) { if (bDepth > 0) bDepth -= 1; }
        else if (c === 125) cDepth += 1;
        else if (c === 123) {
          if (cDepth === 0) break;
          cDepth -= 1;
        } else if (c === 59 && pDepth === 0 && bDepth === 0 && cDepth === 0) {
          break;
        } else if (c === 44 && pDepth === 0 && bDepth === 0 && cDepth === 0) {
          activeParam += 1;
        }
      }
      if (openPos < 0) return null;
      let endId = openPos;
      while (endId > fsOff && (buf[endId - 1] === 32 || buf[endId - 1] === 9 || buf[endId - 1] === 10 || buf[endId - 1] === 13)) endId -= 1;
      // Skip optional turbofish `::<...>` or `<...>`
      if (endId > fsOff && buf[endId - 1] === 62) {
        let g = endId - 1;
        let gd = 1;
        while (g > fsOff && gd > 0) {
          g -= 1;
          if (buf[g] === 62) gd += 1;
          else if (buf[g] === 60) gd -= 1;
        }
        if (gd === 0) {
          endId = g;
          while (endId > fsOff && (buf[endId - 1] === 32 || buf[endId - 1] === 9)) endId -= 1;
          if (endId >= fsOff + 2 && buf[endId - 1] === 58 && buf[endId - 2] === 58) {
            endId -= 2;
            while (endId > fsOff && (buf[endId - 1] === 32 || buf[endId - 1] === 9)) endId -= 1;
          }
        }
      }
      let startId = endId;
      while (startId > fsOff && isWordByte(buf[startId - 1])) startId -= 1;
      if (endId <= startId) return null;
      const callee = sliceBytes(buf, startId, endId);
      let label = '';
      let docStr = '';
      const d1 = idx.findTopDeclByName(callee);
      if (d1 > 0) {
        const db = idx.declOff + (d1 - 1) * 10;
        const dk = idx.raw[db + 1];
        if (dk === 1 || dk === 5) {
          label = sliceBytes(buf, idx.raw[db + 4], idx.raw[db + 5]);
        }
      }
      if (!label) {
        label = BUILTIN_SIGNATURES[callee] || '';
        docStr = BUILTIN_DOCS[callee] || '';
      }
      if (!label) return null;
      const paramLabels = splitSignatureParams(label);
      const sigInfo = {
        label,
        parameters: paramLabels.map((pl) => ({ label: pl })),
      };
      if (docStr) sigInfo.documentation = { kind: 'markdown', value: docStr };
      return {
        signatures: [sigInfo],
        activeSignature: 0,
        activeParameter: Math.min(activeParam, Math.max(0, paramLabels.length - 1)),
      };
    }
    const view = proj.getLeanView(proj.targetIndex);
    const res = dew.query_signature_help(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    if (!res.found) return null;
    const name = sliceBytes(view.sourceBytes, res.name_start, res.name_end);
    let label = sliceBytes(view.sourceBytes, res.sig_start, res.sig_end);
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
    const key = `${proj.targetIndex}:${params.position.line}:${params.position.character}`;
    if (proj.cache.typeDefByKey.has(key)) return proj.cache.typeDefByKey.get(key);
    if (typeof dew.analyze_file_index === 'function') {
      const idx = getFileIndex(proj, proj.targetIndex);
      const off = idx.posToOffset(params.position.line, params.position.character);
      const r = idx.findRefAt(off);
      let targetD1 = 0;
      if (r) {
        if (r.tb > 0 && r.tb <= idx.bindCount) {
          const bb = idx.bindOff + (r.tb - 1) * 10;
          const tyText = sliceBytes(idx.view.sourceBytes, idx.raw[bb + 8], idx.raw[bb + 9]);
          if (tyText) targetD1 = idx.resolveTypeNameToDecl(tyText);
        } else if (r.td > 0 && r.td <= idx.declCount) {
          const db = idx.declOff + (r.td - 1) * 10;
          const dk = idx.raw[db + 1];
          if (dk === 2 || dk === 3 || dk === 4) {
            const nm = sliceBytes(idx.view.sourceBytes, idx.raw[db + 2], idx.raw[db + 3]);
            targetD1 = dk === 4 ? (idx.resolveTypeNameToDecl(nm) || r.td) : r.td;
          } else if (dk === 7 || dk === 10 || dk === 11) {
            const sig = sliceBytes(idx.view.sourceBytes, idx.raw[db + 4], idx.raw[db + 5]);
            const ci = sig.indexOf(':');
            if (ci >= 0) targetD1 = idx.resolveTypeNameToDecl(sig.slice(ci + 1));
          } else if (dk === 1 || dk === 5) {
            const sig = sliceBytes(idx.view.sourceBytes, idx.raw[db + 4], idx.raw[db + 5]);
            const ar = sig.lastIndexOf('->');
            if (ar >= 0) targetD1 = idx.resolveTypeNameToDecl(sig.slice(ar + 2));
          } else if (dk === 8) {
            targetD1 = idx.raw[db + 9];
          }
        }
      }
      let out = null;
      if (targetD1 > 0 && targetD1 <= idx.declCount) {
        const tdb = idx.declOff + (targetD1 - 1) * 10;
        const df = idx.raw[tdb];
        if (df < proj.uris.length) {
          out = { uri: proj.uris[df], range: idx.offsetToRange(df, idx.raw[tdb + 2], idx.raw[tdb + 3]) };
        }
      }
      proj.cache.typeDefByKey.set(key, out);
      return out;
    }
    const view = proj.getLeanView(proj.targetIndex);
    const res = dew.query_type_definition(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    });
    const out = (!res.found || res.file_idx >= proj.uris.length)
      ? null
      : {
          uri: proj.uris[res.file_idx],
          range: makeRange(res.start_line, res.start_col, res.end_line, res.end_col),
        };
    proj.cache.typeDefByKey.set(key, out);
    return out;
  }

  function handleDocumentHighlight(params) {
    const proj = assembleProject(params.textDocument.uri);
    const key = `${proj.targetIndex}:${params.position.line}:${params.position.character}`;
    if (proj.cache.highlightsByKey.has(key)) return proj.cache.highlightsByKey.get(key);
    if (typeof dew.analyze_file_index === 'function') {
      const idx = getFileIndex(proj, proj.targetIndex);
      const off = idx.posToOffset(params.position.line, params.position.character);
      const r = idx.findRefAt(off);
      const out = [];
      if (r && (r.td > 0 || r.tb > 0)) {
        for (let i = 0; i < idx.refs.length; i += 1) {
          const item = idx.refs[i];
          if ((r.td > 0 && item.td === r.td) || (r.tb > 0 && item.tb === r.tb)) {
            const hlKind = (item.role === 6 || item.role === 7 || item.role === 8) ? 3 : 2;
            out.push({ range: idx.offsetToRange(proj.targetIndex, item.s, item.e), kind: hlKind });
          }
        }
      }
      proj.cache.highlightsByKey.set(key, out);
      return out;
    }
    const view = proj.getLeanView(proj.targetIndex);
    const raw = dew.query_document_highlights(view.source, view.fileStarts, view.fileEnds, {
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
    proj.cache.highlightsByKey.set(key, out);
    return out;
  }

  function collectWorkspaceUris(now = Date.now()) {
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
      for (const pu of discoverProjectUris(u, now)) addUri(pu);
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
    const now = Date.now();
    const query = String(params?.query || '').trim().toLowerCase();
    let idx = workspaceSymbolsCache;
    if (!idx || (now - idx.builtAt) >= FS_CACHE_TTL_MS) {
      const uris = collectWorkspaceUris(now);
      if (uris.length === 0) return [];
      const records = uris.map((u) => getDocRecord(u, now));
      const view = buildConcatView(records, new Set()); // signature-only across every file
      const raw = dew.query_workspace_symbols(view.source, view.fileStarts, view.fileEnds);
      const allSyms = [];
      for (let i = 0; i + 9 < raw.length; i += 10) {
        const fidx = raw[i];
        if (fidx >= uris.length) continue;
        const name = sliceBytes(view.sourceBytes, raw[i + 2], raw[i + 3]);
        if (!name) continue;
        const sym = {
          name,
          kind: declKindToSymbolKind(raw[i + 1]),
          location: {
            uri: uris[fidx],
            range: makeRange(raw[i + 6], raw[i + 7], raw[i + 8], raw[i + 9]),
          },
        };
        const container = sliceBytes(view.sourceBytes, raw[i + 4], raw[i + 5]);
        if (container) sym.containerName = container;
        allSyms.push({ lower: name.toLowerCase(), sym });
      }
      idx = { allSyms, builtAt: now };
      workspaceSymbolsCache = idx;
    }
    const results = [];
    for (let i = 0; i < idx.allSyms.length; i += 1) {
      const { lower, sym } = idx.allSyms[i];
      let score = 0;
      if (query) {
        if (lower === query) score = 3;
        else if (lower.startsWith(query)) score = 2;
        else if (lower.includes(query)) score = 1;
        else continue;
      }
      results.push({ score, sym });
    }
    results.sort((a, b) => b.score - a.score || a.sym.name.localeCompare(b.sym.name));
    return results.slice(0, 200).map((r) => r.sym);
  }

  function handleFoldingRange(params) {
    const proj = assembleProject(params.textDocument.uri);
    let cached = proj.cache.foldingRangesByFile.get(proj.targetIndex);
    if (cached) return cached;
    const single = proj.getSingleView(proj.targetIndex);
    const raw = dew.query_folding_ranges(single.source, single.fileStarts, single.fileEnds, 0);
    const out = [];
    for (let i = 0; i + 2 < raw.length; i += 3) {
      out.push({
        startLine: raw[i],
        endLine: raw[i + 1],
        kind: raw[i + 2] === 1 ? 'comment' : 'region',
      });
    }
    proj.cache.foldingRangesByFile.set(proj.targetIndex, out);
    return out;
  }

  function handleInlayHint(params) {
    const proj = assembleProject(params.textDocument.uri);
    const startLine = params.range?.start?.line ?? 0;
    const endLine = params.range?.end?.line ?? 0x7fffffff;
    const key = `${proj.targetIndex}:${startLine}:${endLine}`;
    if (proj.cache.inlayHintsByKey.has(key)) return proj.cache.inlayHintsByKey.get(key);
    if (typeof dew.analyze_file_index === 'function') {
      const idx = getFileIndex(proj, proj.targetIndex);
      const buf = idx.view.sourceBytes;
      const fe = idx.view.fileEnds[proj.targetIndex];
      const ls = idx.getLineStarts(proj.targetIndex);
      const hints = [];

      // 1. Inferred type hints on unannotated let/var/task bindings
      for (let i = 0; i < idx.bindCount; i += 1) {
        const bb = idx.bindOff + i * 10;
        const enc = idx.raw[bb];
        const bk = idx.raw[bb + 7];
        if (enc < idx.declCount && idx.raw[idx.declOff + enc * 10] === proj.targetIndex && (bk === 2 || bk === 3 || bk === 4)) {
          const ts = idx.raw[bb + 8];
          const te = idx.raw[bb + 9];
          const ns = idx.raw[bb + 5];
          const ne = idx.raw[bb + 6];
          if (te > ts && ne > ns && !(ne - ns === 1 && buf[ns] === 95)) {
            let p = ne;
            while (p < fe && (buf[p] === 32 || buf[p] === 9 || buf[p] === 10 || buf[p] === 13)) p += 1;
            if (p < fe && buf[p] !== 58) { // no explicit `:` type annotation
              const pos = byteOffsetToPos(buf, ls, fe, ne);
              if (pos.line >= startLine && pos.line <= endLine) {
                const text = sliceBytes(buf, ts, te);
                if (text) {
                  hints.push({ position: pos, label: `: ${text}`, kind: 1, paddingLeft: true, paddingRight: false });
                }
              }
            }
          }
        }
      }

      // 2. Parameter name hints on call sites
      const paramNamesCache = new Map();
      const getParamNames = (td) => {
        if (paramNamesCache.has(td)) return paramNamesCache.get(td);
        const db = idx.declOff + (td - 1) * 10;
        const sig = sliceBytes(buf, idx.raw[db + 4], idx.raw[db + 5]);
        const rawParams = splitSignatureParams(sig);
        const names = rawParams.map((rp) => {
          const m = /^(?:mut\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*:/.exec(rp);
          return m ? m[1] : '';
        });
        paramNamesCache.set(td, names);
        return names;
      };

      const skipWsAndComments = (p) => {
        while (p < fe) {
          const b = buf[p];
          if (b === 32 || b === 9 || b === 10 || b === 13) { p += 1; continue; }
          if (b === 47 && p + 1 < fe) {
            if (buf[p + 1] === 47) { p += 2; while (p < fe && buf[p] !== 10 && buf[p] !== 13) p += 1; continue; }
            if (buf[p + 1] === 42) {
              p += 2;
              while (p + 1 < fe && !(buf[p] === 42 && buf[p + 1] === 47)) p += 1;
              p = Math.min(fe, p + 2);
              continue;
            }
          }
          break;
        }
        return p;
      };

      for (let i = 0; i < idx.refs.length; i += 1) {
        const r = idx.refs[i];
        if (r.role !== 2 || r.td === 0 || r.td > idx.declCount) continue;
        const db = idx.declOff + (r.td - 1) * 10;
        const dk = idx.raw[db + 1];
        if (dk !== 1 && dk !== 5) continue;
        let p = skipWsAndComments(r.e);
        // Skip optional `::<...>` or `<...>`
        if (p + 1 < fe && buf[p] === 58 && buf[p + 1] === 58) {
          const lt = skipWsAndComments(p + 2);
          if (lt < fe && buf[lt] === 60) {
            let g = lt + 1; let gd = 1;
            while (g < fe && gd > 0) { if (buf[g] === 60) gd += 1; else if (buf[g] === 62) gd -= 1; g += 1; }
            p = skipWsAndComments(g);
          }
        } else if (p < fe && buf[p] === 60) {
          let g = p + 1; let gd = 1;
          while (g < fe && gd > 0) { if (buf[g] === 60) gd += 1; else if (buf[g] === 62) gd -= 1; g += 1; }
          p = skipWsAndComments(g);
        }
        if (p >= fe || buf[p] !== 40) continue; // '('
        const pNames = getParamNames(r.td);
        if (pNames.length === 0) continue;
        p = skipWsAndComments(p + 1);
        let argIdx = 0;
        while (p < fe && buf[p] !== 41) {
          const argStart = p;
          let depth = 0;
          while (p < fe) {
            const c = buf[p];
            if (c === 34 || c === 39) {
              const q = c; p += 1;
              while (p < fe) { if (buf[p] === 92) { p += 2; continue; } const sc = buf[p++]; if (sc === q || sc === 10) break; }
              continue;
            }
            if (c === 40 || c === 91 || c === 123) depth += 1;
            else if (c === 41 || c === 93 || c === 125) {
              if (depth === 0) break;
              depth -= 1;
            } else if (c === 44 && depth === 0) {
              break;
            }
            p += 1;
          }
          const argEnd = p;
          const pName = argIdx < pNames.length ? pNames[argIdx] : '';
          if (pName) {
            // Skip redundant hint when argument is a plain ident with the exact same name
            let ae = argEnd;
            while (ae > argStart && (buf[ae - 1] === 32 || buf[ae - 1] === 9 || buf[ae - 1] === 10 || buf[ae - 1] === 13)) ae -= 1;
            const sameIdent = (ae - argStart === pName.length) && sliceBytes(buf, argStart, ae) === pName;
            if (!sameIdent) {
              const pos = byteOffsetToPos(buf, ls, fe, argStart);
              if (pos.line >= startLine && pos.line <= endLine) {
                hints.push({ position: pos, label: `${pName}:`, kind: 2, paddingLeft: false, paddingRight: true });
              }
            }
          }
          argIdx += 1;
          if (p < fe && buf[p] === 44) p = skipWsAndComments(p + 1);
        }
      }
      proj.cache.inlayHintsByKey.set(key, hints);
      return hints;
    }
    const view = proj.getLeanView(proj.targetIndex);
    const raw = dew.query_inlay_hints(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: startLine,
      col: endLine,
    });
    const hints = [];
    for (let i = 0; i + 4 < raw.length; i += 5) {
      const line = raw[i];
      const col = raw[i + 1];
      const kind = raw[i + 2]; // 1=Type, 2=Parameter
      const text = sliceBytes(view.sourceBytes, raw[i + 3], raw[i + 4]);
      if (!text) continue;
      hints.push({
        position: { line, character: col },
        label: kind === 1 ? `: ${text}` : `${text}:`,
        kind,
        paddingLeft: kind === 1,
        paddingRight: kind === 2,
      });
    }
    proj.cache.inlayHintsByKey.set(key, hints);
    return hints;
  }

  function handleCodeAction(params) {
    const uri = normalizeUri(params.textDocument.uri);
    const proj = assembleProject(uri);
    const docText = proj.records[proj.targetIndex].text;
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

  function decodeCallHierarchyItem(uris, sourceBytes, raw, offset) {
    const fidx = raw[offset];
    if (fidx >= uris.length) return null;
    const name = sliceBytes(sourceBytes, raw[offset + 3], raw[offset + 4]) || '<unnamed>';
    return {
      name,
      kind: declKindToSymbolKind(raw[offset + 2]),
      uri: uris[fidx],
      range: makeRange(raw[offset + 5], raw[offset + 6], raw[offset + 7], raw[offset + 8]),
      selectionRange: makeRange(raw[offset + 9], raw[offset + 10], raw[offset + 11], raw[offset + 12]),
      data: {
        uri: uris[fidx],
        line: raw[offset + 9],
        character: raw[offset + 10],
      },
    };
  }

  function handlePrepareCallHierarchy(params) {
    const proj = assembleProject(params.textDocument.uri);
    const view = proj.getLeanView(proj.targetIndex);
    const raw = dew.query_call_hierarchy(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: params.position.line,
      col: params.position.character,
    }, 0);
    if (raw.length < 14 || raw[0] !== 1) return [];
    const item = decodeCallHierarchyItem(proj.uris, view.sourceBytes, raw, 1);
    return item ? [item] : [];
  }

  function handleCallHierarchyEdges(params, mode) {
    const item = params?.item;
    if (!item?.uri) return [];
    const pos = item.data || item.selectionRange?.start || { line: 0, character: 0 };
    const proj = assembleProject(item.uri);
    const view = mode === 1 ? proj.getFullView() : proj.getLeanView(proj.targetIndex);
    const raw = dew.query_call_hierarchy(view.source, view.fileStarts, view.fileEnds, {
      file_idx: proj.targetIndex,
      line: pos.line,
      col: pos.character,
    }, mode);
    const grouped = new Map();
    for (let i = 0; i + 16 < raw.length; i += 17) {
      const target = decodeCallHierarchyItem(proj.uris, view.sourceBytes, raw, i);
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
    const single = proj.getSingleView(proj.targetIndex);
    const positions = params.positions || [];
    const out = [];
    for (const pos of positions) {
      const raw = dew.query_selection_ranges(single.source, single.fileStarts, single.fileEnds, {
        file_idx: 0,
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
    let cached = proj.cache.codeLensesByFile.get(proj.targetIndex);
    if (cached) return cached;
    const view = proj.getFullView();
    const raw = dew.query_code_lenses(view.source, view.fileStarts, view.fileEnds, proj.targetIndex);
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
        const name = sliceBytes(view.sourceBytes, raw[i + 1], raw[i + 2]);
        const lineText = sliceBytes(view.sourceBytes, view.fileStarts[proj.targetIndex], raw[i + 1]);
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
    proj.cache.codeLensesByFile.set(proj.targetIndex, lenses);
    return lenses;
  }

  const SEM_KEYWORDS = new Set([
    'fn', 'let', 'var', 'mut', 'const', 'static', 'struct', 'enum', 'type', 'pub', 'extern',
    'export', 'unsafe', 'opaque', 'recursive', 'if', 'else', 'while', 'for', 'in', 'match',
    'return', 'break', 'continue', 'true', 'false', 'as', 'is', 'guard', 'panic', 'uninit',
    'zeroed', 'impl', 'import', 'spawn', 'join', 'test', 'bench', 'freestanding',
  ]);

  function computeSemanticTokensFromIndex(idx, fileIdx) {
    const buf = idx.view.sourceBytes;
    const fsOff = idx.view.fileStarts[fileIdx];
    const feOff = idx.view.fileEnds[fileIdx];
    const refMap = new Map();
    for (let i = idx.refs.length - 1; i >= 0; i -= 1) {
      refMap.set(idx.refs[i].s, idx.refs[i]);
    }
    const out = [];
    let prevLine = 0;
    let prevCol = 0;
    let line = 0;
    let col = 0;
    let pos = fsOff;

    const emitTok = (sl, sc, lenU16, stype, smod) => {
      if (lenU16 <= 0) return;
      const dline = sl - prevLine;
      const dcol = dline === 0 ? sc - prevCol : sc;
      out.push(dline, dcol, lenU16, stype, smod);
      prevLine = sl;
      prevCol = sc;
    };

    const advanceUtf8To = (target) => {
      while (pos < target) {
        const b = buf[pos];
        if (b < 128) {
          if (b === 10) { line += 1; col = 0; pos += 1; }
          else if (b === 13) { if (pos + 1 < target && buf[pos + 1] === 10) pos += 2; else pos += 1; line += 1; col = 0; }
          else { pos += 1; col += 1; }
        } else if (b >= 194 && b <= 223) { pos += 2; col += 1; }
        else if (b >= 224 && b <= 239) { pos += 3; col += 1; }
        else if (b >= 240 && b <= 244) { pos += 4; col += 2; }
        else { pos += 1; col += 1; }
      }
    };

    while (pos < feOff) {
      const b = buf[pos];
      if (b === 32 || b === 9) { pos += 1; col += 1; continue; }
      if (b === 10) { pos += 1; line += 1; col = 0; continue; }
      if (b === 13) { pos += (pos + 1 < feOff && buf[pos + 1] === 10) ? 2 : 1; line += 1; col = 0; continue; }
      const sl = line;
      const sc = col;
      // Comments
      if (b === 47 && pos + 1 < feOff) {
        const nx = buf[pos + 1];
        if (nx === 47) {
          let end = pos + 2;
          while (end < feOff && buf[end] !== 10 && buf[end] !== 13) end += 1;
          advanceUtf8To(end);
          emitTok(sl, sc, col - sc, 0, 0);
          continue;
        }
        if (nx === 42) {
          let end = pos + 2;
          while (end + 1 < feOff && !(buf[end] === 42 && buf[end + 1] === 47)) end += 1;
          end = Math.min(feOff, end + 2);
          advanceUtf8To(end);
          if (line === sl) emitTok(sl, sc, col - sc, 0, 0);
          continue;
        }
      }
      // String / byte string / wide string / char literal
      const isPrefStr = (b === 98 || b === 119) && pos + 1 < feOff && buf[pos + 1] === 34;
      if (b === 34 || b === 39 || isPrefStr) {
        const q = isPrefStr ? 34 : b;
        let end = pos + (isPrefStr ? 2 : 1);
        while (end < feOff) {
          const c = buf[end];
          if (c === 92 && end + 1 < feOff) { end += 2; continue; }
          if (c === 10 || c === 13) break;
          end += 1;
          if (c === q) break;
        }
        advanceUtf8To(end);
        emitTok(sl, sc, col - sc, q === 39 ? 10 : 11, 0);
        continue;
      }
      // Number literal
      if (b >= 48 && b <= 57) {
        let end = pos + 1;
        while (end < feOff) {
          const c = buf[end];
          if (isWordByte(c) || (c === 46 && end + 1 < feOff && buf[end + 1] >= 48 && buf[end + 1] <= 57)) end += 1;
          else break;
        }
        const len = end - pos;
        pos = end; col += len;
        emitTok(sl, sc, len, 10, 0);
        continue;
      }
      // Directive `#...`
      if (b === 35) {
        let end = pos + 1;
        while (end < feOff && isWordByte(buf[end])) end += 1;
        const len = end - pos;
        pos = end; col += len;
        emitTok(sl, sc, len, 13, 0);
        continue;
      }
      // Identifier / keyword / type / builtin
      if ((b >= 65 && b <= 90) || (b >= 97 && b <= 122) || b === 95) {
        const start = pos;
        let end = pos + 1;
        while (end < feOff && isWordByte(buf[end])) end += 1;
        const len = end - start;
        pos = end; col += len;
        const r = refMap.get(start);
        let stype = -1;
        let smod = 0;
        if (r) {
          if (r.role === 7 || r.role === 8) smod |= 1;
          if (r.role === 6) smod |= 8;
          if (r.tb > 0 && r.tb <= idx.bindCount) {
            const bk = idx.raw[idx.bindOff + (r.tb - 1) * 10 + 7];
            if (bk === 1) stype = 7;
            else if (bk === 6) stype = 14;
            else { stype = 8; if (bk === 2) smod |= 2; }
          } else if (r.td > 0 && r.td <= idx.declCount) {
            const db = idx.declOff + (r.td - 1) * 10;
            const dk = idx.raw[db + 1];
            if (dk === 1 || dk === 5) stype = 6;
            else if (dk === 2) stype = 3;
            else if (dk === 3) stype = 4;
            else if (dk === 4) stype = 2;
            else if (dk === 7) stype = 9;
            else if (dk === 8) stype = 5;
            else if (dk === 10) { stype = 8; smod |= 2; }
            else if (dk === 11) { stype = 8; if ((idx.raw[db + 8] & 2) === 0) smod |= 2; }
          } else if (r.role === 4) stype = 9;
          else if (r.role === 5) stype = 5;
        } else {
          const word = sliceBytes(buf, start, end);
          if (SEM_KEYWORDS.has(word)) stype = 1;
          else if (SCALAR_TYPE_SET.has(word)) { stype = 2; smod = 4; }
          else if (BUILTIN_SIGNATURES[word]) { stype = 6; smod = 4; }
          else if (word === 'Option' || word === 'Result') { stype = 4; smod = 4; }
          else if (word === 'Some' || word === 'None' || word === 'Ok' || word === 'Err') { stype = 5; smod = 4; }
        }
        if (stype >= 0) emitTok(sl, sc, len, stype, smod);
        continue;
      }
      // Operators & punctuation
      let opLen = 1;
      let isOp = false;
      if (b === 46 && pos + 2 < feOff && buf[pos + 1] === 46 && buf[pos + 2] === 46) {
        opLen = 3; isOp = true;
      } else if (pos + 1 < feOff) {
        const b1 = buf[pos + 1];
        if ((b === 45 && b1 === 62) || (b === 61 && (b1 === 62 || b1 === 61)) || (b === 33 && b1 === 61) ||
            ((b === 60 || b === 62) && (b1 === b || b1 === 61)) ||
            ((b === 58 || b === 38 || b === 124 || b === 42) && b1 === b)) {
          opLen = 2; isOp = true;
        }
      }
      if (!isOp && (b === 43 || b === 45 || b === 42 || b === 47 || b === 37 || b === 61 ||
          b === 60 || b === 62 || b === 33 || b === 38 || b === 124 || b === 94 || b === 64)) {
        isOp = true;
      }
      if (b < 128) { pos += opLen; col += opLen; } else { advanceUtf8To(pos + 1); }
      if (isOp) emitTok(sl, sc, opLen, 12, 0);
    }
    return out;
  }

  function handleSemanticTokens(params) {
    const proj = assembleProject(params.textDocument.uri);
    let data = proj.cache.semanticTokensByFile.get(proj.targetIndex);
    if (!data) {
      if (typeof dew.analyze_file_index === 'function') {
        const idx = getFileIndex(proj, proj.targetIndex);
        data = computeSemanticTokensFromIndex(idx, proj.targetIndex);
      } else {
        const view = proj.getLeanView(proj.targetIndex);
        data = dew.query_semantic_tokens(view.source, view.fileStarts, view.fileEnds, proj.targetIndex);
      }
      proj.cache.semanticTokensByFile.set(proj.targetIndex, data);
    }
    return { data };
  }

  function handlePrepareRename(params) {
    const proj = assembleProject(params.textDocument.uri);
    const view = proj.getLeanView(proj.targetIndex);
    const raw = dew.query_rename(
      view.source,
      view.fileStarts,
      view.fileEnds,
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
    const view = proj.getFullView();
    const raw = dew.query_rename(
      view.source,
      view.fileStarts,
      view.fileEnds,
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
        const text = params.textDocument.text ?? '';
        const buf = Buffer.from(text, 'utf8');
        invalidateCacheForUri(uri);
        openDocs.set(uri, {
          gen: nextDocGen++,
          version: params.textDocument.version ?? 0,
          text,
          buf,
          byteLen: buf.length,
          sigText: null,
          sigBuf: null,
          sigByteLen: 0,
        });
        publishDiagnosticsFor(uri);
        return undefined;
      }
      case 'textDocument/didChange': {
        const uri = normalizeUri(params.textDocument.uri);
        const existing = openDocs.get(uri) || { gen: 0, version: 0, text: '', sigText: null };
        const oldSig = existing.sigText !== null && existing.sigText !== undefined
          ? existing.sigText
          : stripBodiesPreservingLines(existing.text);
        const updated = applyContentChanges(existing.text, params.contentChanges || []);
        const newSig = stripBodiesPreservingLines(updated);
        const sigUnchanged = oldSig === newSig;
        if (!sigUnchanged) {
          workspaceSymbolsCache = null;
        }
        const buf = Buffer.from(updated, 'utf8');
        const sigBuf = Buffer.from(newSig, 'utf8');
        openDocs.set(uri, {
          gen: nextDocGen++,
          version: params.textDocument.version ?? existing.version + 1,
          text: updated,
          buf,
          byteLen: buf.length,
          sigText: newSig,
          sigBuf,
          sigByteLen: sigBuf.length,
        });
        publishDiagnosticsFor(uri, sigUnchanged);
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
        const workspaceDir = typeof params?.workspaceDir === 'string' && params.workspaceDir
          ? path.resolve(params.workspaceDir)
          : (workspaceRootUri ? uriToFsPath(workspaceRootUri) : null);
        const target = params?.target || 'wasm32-wasi';
        const extraArgs = Array.isArray(params?.args) ? params.args : [];
        const virtualFiles = {};
        const fileArgs = [];
        let projectRoot;
        const addVirtualProject = (rootDir, uris, records) => {
          projectRoot = rootDir;
          const usedNames = new Set();
          for (let i = 0; i < uris.length; i += 1) {
            const fp = uriToFsPath(uris[i]);
            let rel = fp && rootDir ? path.relative(rootDir, fp).replace(/\\/g, '/') : '';
            if (!rel || rel.startsWith('..') || path.isAbsolute(rel)) {
              rel = fp ? path.basename(fp) : `file_${i}.dew`;
            }
            let uniqueName = rel;
            let suffix = 1;
            while (usedNames.has(uniqueName)) {
              uniqueName = `ext_${suffix++}/${path.basename(rel)}`;
            }
            usedNames.add(uniqueName);
            const text = records ? records[i].text : getDocRecord(uris[i], Date.now())?.text;
            if (typeof text === 'string') {
              virtualFiles[uniqueName] = text;
              fileArgs.push(uniqueName);
            }
          }
        };
        if (uri) {
          const proj = assembleProject(uri);
          if (proj && proj.uris.length > 0) {
            const anchorFs = uriToFsPath(uri) || uriToFsPath(proj.uris[0]);
            const rootDir = anchorFs ? findProjectRootForDir(path.dirname(anchorFs)) : workspaceDir;
            addVirtualProject(rootDir, proj.uris, proj.records);
          }
        }
        if (fileArgs.length === 0 && workspaceDir) {
          const found = collectWorkspaceProjectUris(workspaceDir);
          if (found.uris.length > 0) {
            addVirtualProject(found.root, found.uris, null);
          }
        }
        if (fileArgs.length === 0 && typeof params?.source === 'string') {
          const name = params.fileName || 'input.dew';
          virtualFiles[name] = params.source;
          fileArgs.push(name);
        }
        if (fileArgs.length === 0) {
          return {
            exitCode: 2,
            bytes: 0,
            elapsedMs: 0,
            stderr: 'No Dew source files found in the current project or workspace.',
            diagnostics: [],
            files: [],
            projectRoot: projectRoot || workspaceDir || null,
          };
        }
        return compileWithWasm({
          args: [`-Dtarget=${target}`, ...extraArgs, ...fileArgs],
          files: virtualFiles,
          preopenDir: projectRoot || workspaceDir || undefined,
        }).then((res) => ({
          exitCode: res.exitCode,
          bytes: res.artifact.length,
          elapsedMs: Number(res.elapsedMs.toFixed(2)),
          stderr: res.stderr,
          diagnostics: res.diagnostics,
          files: fileArgs,
          projectRoot: projectRoot || workspaceDir || null,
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
