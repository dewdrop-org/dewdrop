# Binary encoders

Dewdrop's self-hosted compiler owns native instruction emitters for x86-64 (`self_host/x86.dew`), AArch64 (`self_host/aarch64.dew`), RISC-V 64 (`self_host/riscv64.dew`), and WebAssembly (`self_host/scalar_wasm.dew`). The standalone encoder suite directly compiles and links `self_host/x86.dew` into a zero-libc native Dew test runner and cross-checks its emitted machine code against LLVM MC and the pinned x86 known-answer corpus with zero Rust or Cargo dependencies.

```sh
just check-encoders
```

This builds and executes `scripts/dew/check_x86_encoder.dew` with `build/dewdrop-dew`, using Python, `llvm-mc`, and `llvm-objcopy`. The suite writes its summary report to `build/encoders/encoder-report.txt`.

## Compiler encoder entry points

| Architecture | Compiler emitter | Verification |
| --- | --- | --- |
| x86-64 | `self_host/x86.dew` (x86-64-v3 scalar, BMI1/BMI2, SSE/AVX scalar FP, AVX2/FMA3 128/256-bit SIMD, SIB/RIP/stack addressing, branches and fixups) | `just check-encoders` compiles `scripts/dew/check_x86_encoder.dew` directly against `self_host/x86.dew` and cross-checks 21 constructed-operand/atomic-failure cases, an exhaustive 32,453-instruction LLVM MC matrix, and `encoders/tables/x86-known-answers.csv.gz` (decompressed in pure Dew via `stdlib/compress.dew`). |
| AArch64 | `self_host/aarch64.dew` and `self_host/aarch64_vec_loops.dew` (scalar + 128-bit NEON) | Verified end-to-end by `just check-cross`, `just check-proof-artifacts` (Lean `check_lean_aarch64`), and `just check-cli` (`scripts/check_dewdis.py`). |
| RISC-V 64 | `self_host/riscv64.dew` and `self_host/rv64_vec_loops.dew` (RV64GC + VLEN-agnostic RVV 1.0) | Verified end-to-end by `just check-cross`, `just check-proof-artifacts` (Lean `check_lean_rv64`), and `just check-cli` (`scripts/check_dewdis.py`). |
| WebAssembly | `self_host/scalar_wasm.dew` (Core, SIMD, WASI Preview 1 / 0.2, `wasm32-js`) | Verified by `just check`, `just check-wasm-runtime`, `just check-wasm-js`, and `just check-proof-artifacts` (`check_lean_wasm`). |

## Native SIMD inventory

The typed native emitters cover the shared arithmetic core used by the compiler. AArch64 Advanced SIMD and RVV 1.0 provide typed integer add/subtract, 16- and 32-bit lane multiply, bitwise AND/OR/XOR, and F32/F64 add/subtract/multiply/divide. AArch64 takes the lane width on each operation; RVV sets `vsetvli` for the lane width and VLEN-independent vector operations.

The x86-64 backend has the same arithmetic surface through its VEX/AVX2/FMA helpers in `self_host/x86.dew`, plus synthesized 64-bit integer vector multiply and specialized vector loop helpers (`self_host/native_vec_loops.dew`).

`simd-encoder-gaps.dew` executes every shared typed arithmetic operation and lane-width variant, plus U64x2 multiply through the AArch64 scalar fallback and native RVV path. `just check-cross` runs the AArch64 and RV64 objects under QEMU (including RVV VLEN 128 and 256) and compares results against native x86-64 execution.

## Test coverage in `just check-encoders`

1. **Constructed operands & atomic-failure checks (`--unit`):** Directly invokes `self_host/x86.dew` on SIB+disp8 (`movq -128(%r13,%r10,4), %r15`), 256-bit VEX (`vpaddd %ymm13, %ymm12, %ymm11`), `jne .+4096` jump patching, `x86_call` fixups, self-move zero-extension vs no-op, exact `x86_prologue` stack-probe bytes, `x86_short_backedge`/`x86_patch_rel8`, and verifies that rejected encodes (out-of-range rel8 backedges, out-of-range 64-bit immediates, invalid ALU opcodes, div/rem-by-zero) return `false` without mutating the packed code buffer (21 checks).
2. **Exhaustive `self_host/x86.dew` vs live LLVM MC matrix (`--emit-matrix`):** Emits 29,381 instructions (136,405 bytes) across full 16×16 GP/XMM/YMM register matrices, 32- and 64-bit widths, BMI1/BMI2, SSE and AVX (`X86_FLAG_V3`) scalar FP, AVX2/FMA3, SIB/RSP/RBP/R12/R13 addressing, and displacement/immediate boundaries, comparing byte-for-byte against `llvm-mc -triple=x86_64 -filetype=obj` + `llvm-objcopy`, plus 3,072 `r,rm` ALU register-register instructions (`add`/`sub`/`and`/`or`/`xor`/`cmp`) verified via `llvm-mc --disassemble --show-encoding -triple=x86_64` (32,453 total instructions).
3. **Pinned `x86-known-answers.csv.gz` corpus check (`--known-answers`):** Reads and decompresses `encoders/tables/x86-known-answers.csv.gz` in pure Dew via `stdlib/compress.dew` (`gzip_decompress`), structurally parses and hex-validates all 67,427 rows (`[18955, 18956, 29516]` across 16-, 32-, and 64-bit modes, 0 skipped), and re-encodes every supported 64-bit x86-64-v3 vector (1,479 vectors across 218 distinct forms) directly through `self_host/x86.dew`, checking byte-identical (`1,396`) and canonical VEX3→VEX2 (`83`) equivalence.

## Reference tables and regeneration

The checked-in reference archives in `encoders/tables/` (`x86-known-answers.csv.gz`, `native-llvm-known-answers.json.gz`, `aarch64.dec`, `riscv.dec`, `wasm.dec`, and their license files) remain preserved for deterministic offline verification and regeneration:

- The Arm Architecture Reference Manual A64 instruction-set XML/HTML reference (version 2026.09) supplies `aarch64.dec`.
- `riscv-opcodes` at `0d854ad60bdd23ddbd13986563005a7187313e78` supplies `riscv.dec`. [RISC-V opcode repository](https://github.com/riscv/riscv-opcodes)
- WABT's opcode table at `b861f1099288f3daeadd831f9434a8cab9bea298` and Core GC assignments supply `wasm.dec`. [WABT opcode table](https://github.com/WebAssembly/wabt/blob/b861f1099288f3daeadd831f9434a8cab9bea298/include/wabt/opcode.def)
- The pinned x86 known-answer corpus `x86-known-answers.csv.gz` is extracted from MIT-licensed `iced` revision `c50f29b7bc305696895c075f3fc7719751426b12` via `scripts/extract_x86_encoder_corpus.py`.
- The pinned LLVM MC corpus `native-llvm-known-answers.json.gz` is extracted from LLVM MC revision `0d261d1ca552c95a8f007e061c787ac7132fbcbc` via `scripts/extract_native_encoder_corpus.py`.

```sh
python3 scripts/generate_encoder_catalogs.py \
  --arm /path/to/arm-reference/html/latest_aarch64 \
  --riscv /path/to/riscv-opcodes --wabt /path/to/wabt
python3 scripts/extract_x86_encoder_corpus.py /path/to/iced
python3 scripts/extract_native_encoder_corpus.py \
  --llvm /path/to/llvm-project --arm /path/to/arm-reference/html/latest_aarch64
```
