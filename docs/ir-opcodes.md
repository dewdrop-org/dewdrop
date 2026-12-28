# Dewdrop IR SSA Tape Opcodes

Dewdrop lowers Dew source directly into a flat, function-local 7-word SSA tape (`self_host/10_frontend/scalar_tape.dew`). Every row occupies 7 `U32` words `[op, a, b, c, d, e, ty]`, and its SSA value ID in disassembled IR is `$id` where `id = row / 7`.

Row `0` is the tape header / scope anchor. Live instructions start at row `7` (`$1`).

All numeric opcode constants are defined centrally in [`self_host/00_schema/ir_opcodes.dew`](../self_host/00_schema/ir_opcodes.dew), and the human-readable tape disassembler lives in [`self_host/20_midend/ir_dump.dew`](../self_host/20_midend/ir_dump.dew).

> **Post-normalization invariants (`self_host/00_schema/tape_normalize.dew`, `self_host/00_schema/verify_ir.dew`):**
> - **Parallel debug side-table:** The frontend emits `OP_DEBUG` (`16`) inline, then `normalize_tape_with_debug` extracts every `OP_DEBUG` record into a separate parallel side-table (`self_host/00_schema/debug_tape.dew`: 4-word header, 3-word scope entries, 7-word records keyed by SSA row ID), leaving **zero** `OP_DEBUG` rows in the normalized SSA tape (`VERIFY_STAGE_NO_DEBUG`). Mid-end and backend passes update the side-table via `debug_side_remap`, ensuring `--opt=release --debug-info=full` emits byte-identical `.text` to `--opt=release`.
> - **Preserved `c`-word immediates:** Opcodes with an immediate payload in word `c` (`+3`) pre-liveness (`op_has_c_imm`: `OP_SELECT`, `OP_BYTES_COUNT`, `OP_VEC_REPLACE`, `OP_VEC_SHUFFLE`) have `(row, c)` extracted into a sorted `imms` side-table (`tape_imm_lookup`) immediately before `demand` writes liveness use-counts into `+3`.

## Disassembling IR

```sh
build/dew dump ir path/to/file.dew
build/dew dump ir --no-optimize path/to/file.dew
build/dew dump ir --guards path/to/file.dew
build/dew dump ir --file out.ir path/to/file.dew
build/dew --dump-ir --guards path/to/file.dew
```

Pass `--guards` to annotate explicit SSA guards with their trap reasons, emit implicit checked-runtime/prologue guards (`guard.recursion`, `guard.frame`, `guard.scratch`, `guard.handle`, `guard.bounds`, `guard.capacity`, `guard.ref`, `guard.task_limit`, `guard.task_join`), and append a per-function `;; guards:` count summary.

## Core, Aggregate, Control, Guard & Metadata Opcodes (`0..64`)

| ID | Constant | Row Layout (`a, b, c, d, e, ty`) | Disassembly |
| --- | --- | --- | --- |
| `0` | `OP_CONST` | `a`=lo32, `b`=hi32, `ty`=type | `$id = <ty>.const <val>` |
| `1` | `OP_PARAM` | `a`=ordinal, `ty`=type | `$id = param <ord>` |
| `2` | `OP_BINDING` | scope/binding metadata | *(metadata)* |
| `3` | `OP_ALIAS` | `a`=target row, `ty`=type | *(unaliased to target)* |
| `4` | `OP_CALL` | `a`=callee decl row, `b`=arg list, `e`=opt folded const `\| 2^31`, `ty`=result type or `0` | `$id = call.direct <name>, ...` or `raw.<op> ...` |
| `5` | `OP_ARG_LINK` | `a`=arg value, `b`=next link | *(consumed by `OP_CALL`/`OP_RUNTIME_CALL`)* |
| `6` | `OP_OBJECT_ELIDED` | `a`=0, `ty`=type | `object.alloc.elided` |
| `8` | `OP_OBJECT_ALLOC` | `a`=words `\|` (`recursive << 9`), `ty`=type | `$id = object.alloc <ty> words <w> [recursive]` |
| `9` | `OP_U32_LOW` | `a`=u64, `ty`=u32 | `$id = u32.wrap_u64 $a` |
| `10` | `OP_U32_HIGH` | `a`=u64, `ty`=u32 | `$id = u32.high_u64 $a` |
| `11` | `OP_U32_PAIR` | `a`=lo, `b`=hi, `ty`=u64 | `$id = u64.pair $a, $b` |
| `12` | `OP_OBJECT_STORE` | `a`=owner, `b`=value, `ty`=word offset | `object.store $a, $b, offset <off>` |
| `13` | `OP_OBJECT_LOAD` | `a`=owner, `b`=word offset, `ty`=type | `$id = <ty>.object.load $a, offset <off>` |
| `14` | `OP_OBJECT_REPLACE` | `a`=dest, `b`=src, `ty`=0 | `object.replace $a, $b` |
| `15` | `OP_PARAM_U8` | `a`=ordinal, `ty`=u8 | `$id = param <ord>` |
| `16` | `OP_DEBUG` | frontend debug metadata record (extracted to parallel side-table by `tape_normalize.dew`) | *(metadata)* |
| `17` | `OP_U8_SHR_IMM` | `a`=val, `b`=shift const, `ty`=u8 | `$id = u8.shr_u $a, $b` |
| `18` | `OP_SCRATCH_MARK` | `ty`=u32 | `$id = scratch.mark` |
| `19` | `OP_OBJECT_COPY` | `a`=owner, `ty`=type | `$id = object.copy $a` |
| `20` | `OP_SCRATCH_RESTORE` | `a`=mark, `ty`=0 | `scratch.restore $a` |
| `21` | `OP_BLOCK` | basic block header | `block-<N>: [($p0, ...)]` |
| `22` | `OP_BRANCH` | `a`=cond, `b`=yes_block, `ty`=no_block | `branch $a, block-<Y>, block-<N> ;; $id` |
| `23` | `OP_EDGE` | `b`=target block, `c`=move list head, `e`=move list tail (`ty`=0) | `jump block-<T>[, $v0, ...] ;; $id` |
| `24` | `OP_RETIRED_PHI` | *(retired; unified into `OP_PHI` = 38 + `OP_EDGE_MOVE`)* | *(rejected by verifier)* |
| `25` | `OP_RETURN` | `a`=value, `ty`=0 | `return $a ;; $id` |
| `26` | `OP_SELECT` | `a`=yes, `b`=no, `c`=cond (extracted to `imms` pre-liveness), `ty`=result type | `$id = select $cond, $yes, $no` |
| `27` | `OP_TOMBSTONE` | retired row | *(metadata)* |
| `28` | `OP_RUNTIME_CALL` | `a`=service ID, `b`=arg list, `ty`=type | `$id = runtime.<name> ...` |
| `29` | `OP_BYTES_LITERAL` | `a`=literal entry, `ty`=type | `$id = bytes.const "<escaped>"` |
| `30` | `OP_GUARD_NULL` | `a`=val, `ty`=0 | `guard.null $a` |
| `31` | `OP_BYTES_LEN` | `a`=val, `ty`=u32 | `$id = bytes.len $a` |
| `32` | `OP_GUARD_BOUNDS` | `a`=index, `b`=len, `ty`=0 | `guard.bounds $a, $b` |
| `33` | `OP_BYTES_ADDR` | `a`=base, `b`=index, `ty`=u32 | `$id = bytes.addr $a, $b` |
| `34` | `OP_BYTES_LOAD8` | `a`=addr, `ty`=u8 | `$id = bytes.load8_u $a` |
| `35` | `OP_BYTES_IS_NULL` | `a`=val, `ty`=bool | `$id = bytes.is_null $a` |
| `36` | `OP_EDGE_MOVE` | `a`=val, `b`=next move on edge, `c`=prev move, `d`=edge, `e`=next move on phi, `ty`=phi (`OP_PHI`) | *(consumed by `OP_EDGE`)* |
| `37` | `OP_MUTABLE_SNAPSHOT` | parser mutable snapshot | *(metadata)* |
| `38` | `OP_PHI` | `a`=move list head, `b`=owner `OP_BLOCK`, `ty`=type | block parameter `($id)` |
| `39` | `OP_LOOP_CONTEXT` | parser loop context | *(metadata)* |
| `40` | `OP_GUARD_ZERO` | `a`=divisor, `ty`=0 | `guard.zero $a` |
| `41` | `OP_GUARD_DIV_OVERFLOW` | `a`=lhs, `b`=rhs, `ty`=0 | `guard.div $a, $b` |
| `42` | `OP_GUARD_TRUE` | `a`=cond, `ty`=0 | `guard.true $a` |
| `43` | `OP_BLACK_BOX` | `a`=val, `ty`=type | `$id = black_box $a` |
| `44` | `OP_PATTERN_STATE` | parser pattern state | *(metadata)* |
| `45` | `OP_PATTERN_BINDING` | parser pattern binding | *(metadata)* |
| `46` | `OP_UNREACHABLE` | dead/pruned unreachable block marker | *(metadata)* |
| `47` | `OP_OBJECT_REGION` | `a`=dest, `b`=src, `ty`=packed `(dst \| src<<9 \| words<<18)` | `object.region $a, $b, dst <d> src <s> words <n>` |
| `48` | `OP_OBJECT_SLICE` | `a`=owner, `b`=offset, `ty`=type | `$id = object.slice $a, offset <off>` |
| `49..52` | `OP_GENERIC_BINDINGS`, `OP_GENERIC_ALIAS`, `OP_BOOL_PROOF`, `OP_TAG_FACT` | parser metadata | *(metadata)* |
| `53` | `OP_DEFERRED_LOAD` | `a`=owner, `b`=slot, `ty`=type | `$id = <ty>.object.load $a, offset <off>` |
| `54` | `OP_DEFERRED_SLICE` | `a`=owner, `b`=packed, `ty`=type | `$id = object.slice $a, offset <off> words <w>` |
| `55` | `OP_PATTERN_SLOT` | parser pattern slot | *(metadata)* |
| `56` | `OP_TRAP` | `a`=reason (`0..4` traps; `5..6` native recur enter/leave guards), `ty`=0 | `trap <reason> ;; $id` |
| `57..59` | `OP_RANGE_FACT`, `OP_RANGE_SCOPE`, `OP_PLANNER_BARRIER` | parser/planner metadata | *(metadata)* |
| `60` | `OP_MATCH_TABLE` | `a`=index, `b`=table row (`OP_MATCH_ENTRY`), `ty`=u32 | `$id = match.table $a, [v0, ...], default <d>` |
| `61` | `OP_MATCH_ENTRY` | dense match table header/entry | *(consumed by `OP_MATCH_TABLE`)* |
| `62` | `OP_REDUCE_START` | `a`=start offset | *(consumed by byte reduction)* |
| `63` | `OP_U32_FROM_U8` | `a`=val, `ty`=u32 | `$id = u32.extend_u8 $a` |
| `64` | `OP_REBRAND` | `a`=val, `ty`=new nominal/thin-newtype ID | *(zero-cost type rebrand; preserves value bits)* |

## Numeric & Comparison Opcodes (`69..191`)

| Range | Constants | Disassembly |
| --- | --- | --- |
| `69` | `OP_I32_EQZ` | `$id = <ty>.cmp.eqz $a` |
| `70..79` | `OP_I32_EQ` .. `OP_I32_GE_U` | `$id = <ty>.cmp.<eq\|ne\|lt_s\|lt_u\|gt_s\|gt_u\|le_s\|le_u\|ge_s\|ge_u> $a, $b` |
| `80` | `OP_I64_EQZ` | `$id = <ty>.cmp.eqz $a` |
| `81..90` | `OP_I64_EQ` .. `OP_I64_GE_U` | `$id = <ty>.cmp.<eq\|ne\|lt_s\|lt_u\|gt_s\|gt_u\|le_s\|le_u\|ge_s\|ge_u> $a, $b` |
| `91..96` | `OP_F32_EQ` .. `OP_F32_GE` | `$id = f32.cmp.<eq\|ne\|lt\|gt\|le\|ge> $a, $b` |
| `97..102` | `OP_F64_EQ` .. `OP_F64_GE` | `$id = f64.cmp.<eq\|ne\|lt\|gt\|le\|ge> $a, $b` |
| `103..105` | `OP_I32_CLZ`, `OP_I32_CTZ`, `OP_I32_POPCNT` | `$id = <ty>.<clz\|ctz\|popcnt> $a` (32-bit; `clz(0) == 32`, `ctz(0) == 32`, range `[0, 32]`) |
| `106..120` | `OP_I32_ADD` .. `OP_I32_ROTR` | `$id = <ty>.<add\|sub\|mul\|div_s\|div_u\|rem_s\|rem_u\|and\|or\|xor\|shl\|shr_s\|shr_u\|rotl\|rotr> $a, $b` |
| `121..123` | `OP_I64_CLZ`, `OP_I64_CTZ`, `OP_I64_POPCNT` | `$id = <ty>.<clz\|ctz\|popcnt> $a` (64-bit; `clz(0) == 64`, `ctz(0) == 64`, range `[0, 64]`) |
| `124..138` | `OP_I64_ADD` .. `OP_I64_ROTR` | `$id = <ty>.<add\|sub\|mul\|div_s\|div_u\|rem_s\|rem_u\|and\|or\|xor\|shl\|shr_s\|shr_u\|rotl\|rotr> $a, $b` |
| `139`, `153` | `OP_F32_ABS`, `OP_F64_ABS` | `$id = <f32\|f64>.abs $a` (IEEE-754 sign-bit clear) |
| `140`, `154` | `OP_F32_NEG`, `OP_F64_NEG` | `$id = <f32\|f64>.neg $a` |
| `145`, `159` | `OP_F32_SQRT`, `OP_F64_SQRT` | `$id = <f32\|f64>.sqrt $a` |
| `146..149` | `OP_F32_ADD` .. `OP_F32_DIV` | `$id = f32.<add\|sub\|mul\|div> $a, $b` |
| `150..152` | `OP_F32_FMADD`, `OP_F32_FNMADD`, `OP_F32_FMSUB` | fused `F32` multiply-add/sub (`a`, `b`, `c` in row) |
| `160..163` | `OP_F64_ADD` .. `OP_F64_DIV` | `$id = f64.<add\|sub\|mul\|div> $a, $b` |
| `164..166` | `OP_F64_FMADD`, `OP_F64_FNMADD`, `OP_F64_FMSUB` | fused `F64` multiply-add/sub (`a`, `b`, `c` in row) |
| `172..173` | `OP_I64_EXTEND_I32_S`, `OP_I64_EXTEND_I32_U` | sign- / zero-extend 32-bit integer to 64-bit |
| `174` | `OP_I32_WRAP_I64` | wrap 64-bit integer to 32-bit |
| `175..176` | `OP_I64_TRUNC_SAT_F64_S`, `OP_I64_TRUNC_SAT_F64_U` | unchecked saturating F64 -> I64 / U64 truncation (NaN -> 0); emitted by `dew cc` on AArch64 only (`fcvtzs` / `fcvtzu`) |
| `178..187` | `OP_F32_CONVERT_I32_S` .. `OP_F64_PROMOTE_F32` | integer-to-float conversions (`178..181`, `183..186`), `f32.demote_f64` (`182`), `f64.promote_f32` (`187`) |
| `188..191` | `OP_I32_REINTERPRET_F32` .. `OP_F64_REINTERPRET_I64` | `$id = <dst_ty>.reinterpret_<src_ty> $a` |

## Byte Reduction Opcodes (`192..197`)

*(Opcode range `256..511` was previously occupied by `OP_BYTES_COUNT_BASE + needle` and is now retired.)*

| ID / Range | Constant | Row Layout (`a, b, c, ty`) | Disassembly |
| --- | --- | --- | --- |
| `192` | `OP_BYTES_REDUCE_SUM` | `a`=owner, `b`=bound, `ty`=u8 | `$id = bytes.reduce.sum $a, $b[, start <s>]` |
| `193` | `OP_BYTES_REDUCE_AND` | `a`=owner, `b`=bound, `ty`=u8 | `$id = bytes.reduce.and $a, $b[, start <s>]` |
| `194` | `OP_BYTES_REDUCE_OR` | `a`=owner, `b`=bound, `ty`=u8 | `$id = bytes.reduce.or $a, $b[, start <s>]` |
| `195` | `OP_BYTES_REDUCE_XOR` | `a`=owner, `b`=bound, `ty`=u8 | `$id = bytes.reduce.xor $a, $b[, start <s>]` |
| `196` | `OP_BYTES_REDUCE_SUM_U64` | `a`=owner, `b`=bound, `ty`=u32 | `$id = bytes.reduce.sum_u64 $a, $b[, start <s>]` |
| `197` | `OP_BYTES_COUNT` | `a`=owner, `b`=bound, `c`=needle (`0..255`), `ty`=u32 | `$id = bytes.count $a, $b, needle <n>[, start <s>]` |

## Extended Scalar Bit-Manip, Math & Wide-Arithmetic Opcodes (`198..215`)

Pure, single-result SSA opcodes (eligible for compile-time constant folding, commutative GVN/CSE, and unsigned/known-bit range analysis):

| ID | Constant | Row Layout (`a, b, ty`) | Disassembly / Exact Semantics |
| --- | --- | --- | --- |
| `198` | `OP_I32_BSWAP` | `a`=i32/u32, `ty`=i32/u32 | `$id = <ty>.bswap $a` — reverse 4 bytes of low 32 bits |
| `199` | `OP_I64_BSWAP` | `a`=i64/u64, `ty`=i64/u64 | `$id = <ty>.bswap $a` — reverse 8 bytes of 64-bit integer |
| `200` | `OP_I32_MIN_S` | `a, b`=i32/u32, `ty`=i32/u32 | `$id = <ty>.min_s $a, $b` — signed 32-bit minimum (commutative) |
| `201` | `OP_I32_MIN_U` | `a, b`=i32/u32, `ty`=i32/u32 | `$id = <ty>.min_u $a, $b` — unsigned 32-bit minimum (commutative) |
| `202` | `OP_I32_MAX_S` | `a, b`=i32/u32, `ty`=i32/u32 | `$id = <ty>.max_s $a, $b` — signed 32-bit maximum (commutative) |
| `203` | `OP_I32_MAX_U` | `a, b`=i32/u32, `ty`=i32/u32 | `$id = <ty>.max_u $a, $b` — unsigned 32-bit maximum (commutative) |
| `204` | `OP_I64_MIN_S` | `a, b`=i64/u64, `ty`=i64/u64 | `$id = <ty>.min_s $a, $b` — signed 64-bit minimum (commutative) |
| `205` | `OP_I64_MIN_U` | `a, b`=i64/u64, `ty`=i64/u64 | `$id = <ty>.min_u $a, $b` — unsigned 64-bit minimum (commutative) |
| `206` | `OP_I64_MAX_S` | `a, b`=i64/u64, `ty`=i64/u64 | `$id = <ty>.max_s $a, $b` — signed 64-bit maximum (commutative) |
| `207` | `OP_I64_MAX_U` | `a, b`=i64/u64, `ty`=i64/u64 | `$id = <ty>.max_u $a, $b` — unsigned 64-bit maximum (commutative) |
| `208` | `OP_I32_ABS` | `a`=i32/u32, `ty`=i32/u32 | `$id = <ty>.abs $a` — wrapping two's-complement 32-bit abs (`abs(I32::MIN) == I32::MIN`) |
| `209` | `OP_I64_ABS` | `a`=i64/u64, `ty`=i64/u64 | `$id = <ty>.abs $a` — wrapping two's-complement 64-bit abs (`abs(I64::MIN) == I64::MIN`) |
| `210` | `OP_U64_MUL_HI` | `a, b`=u64/i64, `ty`=u64/i64 | `$id = <ty>.mul_wide_u $a, $b` — high 64 bits of unsigned 64x64->128 product (commutative) |
| `211` | `OP_I64_MUL_HI_S` | `a, b`=i64/u64, `ty`=i64/u64 | `$id = <ty>.mul_wide_s $a, $b` — high 64 bits of signed 64x64->128 product (commutative) |
| `212` | `OP_U32_ADD_CARRY` | `a, b`=u32/i32, `ty`=u32/i32/bool | `$id = <ty>.add_carry $a, $b` — unsigned 32-bit add carry-out (`0` or `1`, commutative) |
| `213` | `OP_U64_ADD_CARRY` | `a, b`=u64/i64, `ty`=u64/i64 | `$id = <ty>.add_carry $a, $b` — unsigned 64-bit add carry-out (`0` or `1`, commutative) |
| `214` | `OP_I32_ANDNOT` | `a, b`=i32/u32, `ty`=i32/u32 | `$id = <ty>.andnot $a, $b` — 32-bit `~a & b` (`andn` on x86-64 BMI1 / RV64 Zbb / AArch64 `bic`) |
| `215` | `OP_I64_ANDNOT` | `a, b`=i64/u64, `ty`=i64/u64 | `$id = <ty>.andnot $a, $b` — 64-bit `~a & b` (`andn` on x86-64 BMI1 / RV64 Zbb / AArch64 `bic`) |

## SIMD Vector Opcodes (`512..530`, `576..581`)

*(Opcode range `531..575` was previously occupied by per-lane `OP_VEC_EXTRACT`/`OP_VEC_REPLACE`/`OP_VEC_F16_EXTRACT` ranges and is now retired.)*

| ID / Range | Constant | Disassembly / Semantics |
| --- | --- | --- |
| `512` | `OP_VEC_SPLAT` | `$id = <vec>.splat $a` |
| `513` | `OP_VEC_REINTERPRET` | `$id = <vec>.reinterpret_<src_vec> $a` |
| `514` | `OP_VEC_SUM` | `$id = <src_vec>.sum $a` |
| `515..521` | `OP_VEC_ADD` .. `OP_VEC_XOR` | `$id = <vec>.<add\|sub\|mul\|div\|and\|or\|xor> $a, $b` |
| `522..525` | `OP_VEC_ANDNOT` .. `OP_VEC_LE` | `simd_andnot` (`522`), `simd_cmpeq` (`523`), `simd_lt` (`524`), `simd_le` (`525`) |
| `526` | `OP_VEC_MOVEMASK` | lane-MSB bitmask (`simd_movemask`) |
| `527` | `OP_VEC_SQRT` | lane-wise square root (`simd_sqrt`) |
| `528` | `OP_VEC_EXTRACT` | `a`=src_vec, `b`=lane (`0..15`), `ty`=lane_ty — `$id = <src_vec>.extract_lane $a, <lane>` |
| `529` | `OP_VEC_REPLACE` | `a`=src_vec, `b`=elem, `c`=lane (`0..15`), `ty`=vec_ty — `$id = <vec>.replace_lane $a, $b, <lane>` |
| `530` | `OP_VEC_F16_EXTRACT` | `a`=f16x8_vec, `b`=lane (`0..7`), `ty`=f32 — `$id = f16x8.extract_lane $a, <lane>` |
| `576..578` | `OP_VEC_SHL` .. `OP_VEC_ROTL` | `a`=src_vec, `b`=shift_imm — lane-wise `simd_shl` (`576`), `simd_shr` (`577`), `simd_rotl` (`578`) |
| `579..581` | `OP_VEC_FMADD`, `OP_VEC_FNMADD`, `OP_VEC_FMSUB` | fused vector multiply-add/sub (`a`, `b`, `c` in row) |

## Packed Memory & Vector Extension Opcodes (`582..599`)

Bounds-checked vector and scalar loads/stores over packed `Array<T>` storage (`packed_mem_op`, `OP_PACKED_MEM_FIRST = 582` .. `594`), plus vector min/max and permute ops (`595..599`):

| ID | Constant | Intrinsic / Semantics |
| --- | --- | --- |
| `582` | `OP_PACKED_LOAD_F64X4` (`OP_PACKED_MEM_FIRST`) | `simd_load_f64x4` (256-bit `F64x4` load) |
| `583` | `OP_PACKED_LOAD_U32X8` | `simd_load_u32x8` (256-bit `U32x8` load) |
| `584` | `OP_PACKED_LOAD_U64X4` | `simd_load_u64x4` (256-bit `U64x4` load) |
| `585` | `OP_PACKED_LOAD_BYTES32` | `simd_load_u8x32` (256-bit `U8x32` load) |
| `586` | `OP_PACKED_STORE_F64X4` | `simd_store_f64x4` (256-bit `F64x4` store) |
| `587` | `OP_PACKED_STORE_U32X8` | `simd_store_u32x8` (256-bit `U32x8` store) |
| `588` | `OP_PACKED_STORE_U64X4` (`OP_PACKED_VEC_LAST`) | `simd_store_u64x4` (256-bit `U64x4` store) |
| `589` | `OP_PACKED_LOAD_U8` | `packed_get_u8` |
| `590` | `OP_PACKED_LOAD_U32` | `packed_get_u32` |
| `591` | `OP_PACKED_LOAD_U64` | `packed_get_u64` |
| `592` | `OP_PACKED_STORE_U8` | `packed_set_u8` |
| `593` | `OP_PACKED_STORE_U32` | `packed_set_u32` |
| `594` | `OP_PACKED_STORE_U64` | `packed_set_u64` |
| `595..598` | `OP_VEC_SMIN`, `OP_VEC_SMAX`, `OP_VEC_UMIN`, `OP_VEC_UMAX` | Signed/unsigned vector lane min/max |
| `599` | `OP_VEC_PERM4` | 4-lane vector permutation |

## Native Effect & Wasm Host Opcodes (`600..616`)

Low-level memory, atomic, stack, privileged, and Wasm host-stack operations (`OP_NATIVE_EFFECT_FIRST = 600` .. `OP_NATIVE_EFFECT_LAST = 615`), plus parser-only task-join metadata (`616`). `OP_ADDR_STATIC` (`608`) and `OP_ADDR_FUNC` (`610`) are classified as `IR_PROP_PURE`; the remaining `600..615` opcodes are `IR_PROP_EFFECT`, with `native_effect_pinned` permitting DCE of unused `OP_ADDR_STATIC`, `OP_ADDR_FUNC`, `OP_STACK_ALLOCA`, `OP_WASM_GLOBAL_GET`, and non-volatile `OP_MEM_LOAD` (`(mem_flags & 32) == 0`):

| ID | Constant | Disassembly | Semantics |
| --- | --- | --- | --- |
| `600` | `OP_MEM_LOAD` (`OP_NATIVE_EFFECT_FIRST`) | `$id = mem.load ...` | Direct-operand raw/volatile/unaligned load (zero `OP_ARG_LINK` chains: `a`=addr, `b`=mem_flags, `ty`=result_ty; volatile bit `32`) |
| `601` | `OP_MEM_STORE` | `mem.store ...` | Direct-operand raw/volatile/unaligned store (zero `OP_ARG_LINK` chains: `a`=addr, `b`=val, `d`=mem_flags, `ty`=`TY_UNIT`; volatile bit `32`) |
| `602` | `OP_ATOMIC_LOAD` | `$id = atomic.load ...` | Hardware atomic load with explicit ordering |
| `603` | `OP_ATOMIC_STORE` | `atomic.store ...` | Hardware atomic store with explicit ordering |
| `604` | `OP_ATOMIC_RMW` | `$id = atomic.rmw ...` | Atomic read-modify-write (exchange/add/sub/and/or/xor) |
| `605` | `OP_ATOMIC_CAS` | `$id = atomic.cas ...` | Atomic compare-and-exchange |
| `606` | `OP_MEM_FENCE` | `mem.fence` | Hardware or compiler memory barrier |
| `607` | `OP_STACK_ALLOCA` | `$id = stack.alloca` | Aligned stack-frame allocation (`uninit` / `zeroed` / address-taken local) |
| `608` | `OP_ADDR_STATIC` | `$id = addr.static` | Address of a `static` item (`IR_PROP_PURE`) |
| `609` | `OP_CALL_INDIRECT` | `$id = call.indirect ...` | Indirect call through a typed function pointer |
| `610` | `OP_ADDR_FUNC` | `$id = addr.func` | Address of a function declaration (`fn_ptr` / `fn_ptr_address`; `IR_PROP_PURE`) |
| `611` | `OP_MEM_BULK` | `mem.bulk ...` | Bulk raw `memcpy` / `memmove` / `memset` |
| `612` | `OP_CPU_PRIV` | `[$id = ]cpu.priv ...` | Privileged/kernel CPU intrinsics: x86-64 (`cpu_pause`, `cpu_halt`, `irq_*`, `port_in/out*`, `cr2`/`cr3`, `invlpg`, `rdmsr`/`wrmsr`) and RV64 S-mode (`csrrw`/`csrrs`/`csrrc`/`csrrwi`/`csrrsi`/`csrrci`, `sfence_vma`, `fence_i`, `wfi`, `sret`, `ecall`, `ebreak`) |
| `613` | `OP_WASM_GLOBAL_GET` | *(Wasm global load)* | Read a compiler-managed Wasm global |
| `614` | `OP_WASM_GLOBAL_SET` | *(Wasm global store)* | Write a compiler-managed Wasm global |
| `615` | `OP_HOST_STACK_OP` (`OP_NATIVE_EFFECT_LAST`) | *(Wasm host-stack op)* | Freestanding Wasm shadow/host stack maintenance |
| `616` | `OP_TASK_JOIN_CHECK` | *(metadata)* | Parser-only task join validation marker; retired to `OP_TOMBSTONE` by `validate_task_joins` |

## First-Class SIMD Shuffle, Select & 128-Bit Packed Memory Opcodes (`617..624`)

Cross-target first-class SSA opcodes for vector lane shuffle/swizzle, bitwise vector select, and bounds-checked 128-bit packed `Array<T>` / `&Array<T>` loads and stores:

| ID | Constant | Row Layout (`a, b, c, ty`) | Disassembly / Semantics |
| --- | --- | --- | --- |
| `617` | `OP_VEC_SHUFFLE` | `a`=vec_a, `b`=vec_b (or `idx` for `U8x16`/`I8x16`), `c`=nibble-packed lane mask (or `0` for dynamic byte swizzle; extracted into `imms` pre-liveness), `ty`=vec_ty | `$id = <vec>.shuffle $a, $b, [l0, ...]` (constant 2-input lane shuffle on 2/4/8-lane 128-bit vectors; nibble `k` in `0..2*lanes-1`), or `$id = <u8x16\|i8x16>.swizzle $a, $b` (dynamic 16-byte swizzle where `idx[i] >= 16` yields `0`) |
| `618` | `OP_VEC_SELECT` | `a`=0, `b`=`OP_ARG_LINK` list `[mask, true_vec, false_vec]`, `ty`=vec_ty | `$id = <vec>.select $mask, $true, $false` — exact bitwise select `(true & mask) \| (false & ~mask)` (pure; supports CSE/GVN and dead-lane propagation) |
| `619` | `OP_PACKED_LOAD_F64X2` | `a`=hoist flags, `b`=`OP_ARG_LINK` list `[arr, idx]`, `ty`=`F64x2` | `$id = packed.load_f64x2 $arr, $idx` (`Array<F64>`/`Array<U64>` + `&...`, checks `(u64)idx + 2 <= len`) |
| `620` | `OP_PACKED_LOAD_U32X4` | `a`=hoist flags, `b`=`OP_ARG_LINK` list `[arr, idx]`, `ty`=`U32x4` | `$id = packed.load_u32x4 $arr, $idx` (`Array<U32>` + `&...`, checks `(u64)idx + 4 <= len`) |
| `621` | `OP_PACKED_LOAD_U8X16` | `a`=hoist flags, `b`=`OP_ARG_LINK` list `[arr, idx]`, `ty`=`U8x16` | `$id = packed.load_u8x16 $arr, $idx` (`Array<U8>` + `&...`, checks `(u64)idx + 16 <= len`) |
| `622` | `OP_PACKED_STORE_F64X2` | `a`=hoist flags, `b`=`OP_ARG_LINK` list `[arr, idx, val]`, `ty`=`Unit` | `packed.store_f64x2 $arr, $idx, $val` (`Array<F64>`/`Array<U64>` + `&...`, checks `(u64)idx + 2 <= len` before storing) |
| `623` | `OP_PACKED_STORE_U32X4` | `a`=hoist flags, `b`=`OP_ARG_LINK` list `[arr, idx, val]`, `ty`=`Unit` | `packed.store_u32x4 $arr, $idx, $val` (`Array<U32>` + `&...`, checks `(u64)idx + 4 <= len` before storing) |
| `624` | `OP_PACKED_STORE_U8X16` | `a`=hoist flags, `b`=`OP_ARG_LINK` list `[arr, idx, val]`, `ty`=`Unit` | `packed.store_u8x16 $arr, $idx, $val` (`Array<U8>` + `&...`, checks `(u64)idx + 16 <= len` before storing) |

## Span Metadata, C99 Variadics & Formal Verification Opcodes (`625..639`)

| ID / Range | Constant | Classification | Disassembly / Semantics |
| --- | --- | --- | --- |
| `625` | `OP_SPAN_MAKE` | `IR_PROP_META` | Frontend-only `StrView` `(ptr, len)` pairing metadata; stripped to `OP_TOMBSTONE` by `tape_normalize.dew` |
| `626` | `OP_VA_START` (`OP_VA_FIRST`) | `IR_PROP_EFFECT` (pinned) | `va.start ...` — C99 variadic `va_list` initialization (`OP_ARG_LINK` list) |
| `627` | `OP_VA_ARG` | `IR_PROP_EFFECT` (pinned) | `$id = va.arg ...` — C99 variadic argument read (`OP_ARG_LINK` list) |
| `628` | `OP_VA_END` | `IR_PROP_EFFECT` (pinned) | `va.end ...` — C99 variadic `va_list` teardown |
| `629` | `OP_VA_COPY` (`OP_VA_LAST`) | `IR_PROP_EFFECT` (pinned) | `va.copy ...` — C99 variadic `va_list` copy |
| `630..639` | `OP_PROOF_REQUIRES` (`OP_PROOF_FIRST=630`), `OP_PROOF_RETURNS` (`631`), `OP_PROOF_INVARIANT` (`632`), `OP_PROOF_DECREASES` (`633`), `OP_PROOF_ASSERT` (`634`), `OP_PROOF_ASSUME` (`635`), `OP_PROOF_BEGIN` (`636`), `OP_PROOF_END` (`637`), `OP_PROOF_FORALL` (`638`), `OP_PROOF_BY` (`OP_PROOF_LAST=639`) | `IR_PROP_META` | Frontend-only `--prove` formal verification rows emitted by `proof_lower.dew` and extracted into the parallel per-function `proof_side` side-table by `tape_normalize.dew` (zero surviving rows in the normalized SSA tape) |

### Proof Tape (`PROOF_TAPE`) & Verified Fact Bit

Under `--prove`, `self_host/00_schema/proof_tape.dew` and `self_host/00_schema/ir_opcodes.dew` define the flat 4-word `PROOF_TAPE` (`PF_STRIDE = 4`: `[pf_op, dst_fact, a1, a2]`, opcodes `PF_CONST..PF_DISCHARGE = 1..17`), fact kinds (`PFACT_* = 1..13`), obligation kinds (`POB_* = 0..11`), and verdicts (`PVERDICT_* = 0..2`) checked linearly by `proof_check.dew`. Once verified, `proof_opt_bridge.dew` marks proven bounds-checked runtime calls with `RUNTIME_SVC_PROVEN_BOUNDS_BIT = 512` so backends elide redundant bounds checks (see [docs/formal-verification.md](formal-verification.md)).

## Multi-Language Fat Pointers, Saturating/Bitrev & SSA-Tape Borrow-Checking Opcodes (`216..226`)

Shared DewIR extended primitives lowered across all 4 targets (`x86_64`, `aarch64`, `riscv64`, `wasm32`) and used by the zero-AST Rust frontend (`self_host/10_frontend/rs_*.dew`) and SSA-tape NLL borrow checker (`self_host/20_midend/borrow_check.dew`):

| ID | Constant | Classification | Disassembly / Semantics |
| --- | --- | --- | --- |
| `216` | `OP_FAT_PTR_MAKE` | `IR_PROP_PURE` | `$id = fat_ptr.make $data, $meta` — pair `{data_ptr, meta_word}` (slice len or `dyn Trait` vtable ptr) |
| `217` | `OP_FAT_PTR_DATA` | `IR_PROP_PURE` | `$id = fat_ptr.data $fp` — extract data pointer (folds to `$data` on `OP_FAT_PTR_MAKE`) |
| `218` | `OP_FAT_PTR_META` | `IR_PROP_PURE` | `$id = fat_ptr.meta $fp` — extract metadata word (folds to `$meta` on `OP_FAT_PTR_MAKE`) |
| `219` | `OP_ARITH_SAT` | `IR_PROP_PURE` | `$id = <ty>.sat_{add,sub}_{u,s} $a, $b` — saturating unsigned/signed add & sub (`SAT_*` subops) |
| `220` | `OP_BIT_REV` | `IR_PROP_PURE` | `$id = <ty>.bitrev $val` — bit-reversal (`u8`/`u16`/`u32`/`u64`) |
| `222` | `OP_ASSUME_HINT` | `IR_PROP_META` | Non-trapping optimizer/niche assumption hint; erased in `ir_legalize.dew` |
| `223` | `OP_BORROW_LOAN` (`OP_BORROW_FIRST`) | `IR_PROP_EFFECT` | `$id = borrow.loan $place, <flags>` — create shared/mut/two-phase/reborrow/raw loan on byte range `[off, off+len)` |
| `224` | `OP_BORROW_MOVE` | `IR_PROP_EFFECT` | `borrow.move $place, <flags>` — mark whole or partial byte range `[off, off+len)` moved |
| `225` | `OP_BORROW_USE` | `IR_PROP_EFFECT` | `borrow.use $place, <flags>` — read/write/reinit/drop conflict & move-state check on `[off, off+len)` |
| `226` | `OP_BORROW_END` (`OP_BORROW_LAST`) | `IR_PROP_EFFECT` | `borrow.end $loan` — explicit lexical loan release |

After `borrow_check_module` verifies a function's borrow graph and promotes non-escaping `&mut` loads/stores to `MEM_FLAG_RESTRICT` (`noalias`), it rewrites `OP_BORROW_LOAN -> OP_ALIAS` and `OP_BORROW_MOVE/USE/END -> OP_TOMBSTONE` (unless `--dump-ir` is active) so downstream `mem2reg` promotes Rust locals directly to SSA registers with zero runtime cost.
