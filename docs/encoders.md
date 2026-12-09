# Binary encoders

Dewdrop has a small Goose encoder used by the existing compiler backends, plus broader standalone encoding APIs. The standalone checks build the encoders and their fixtures without compiling Dew source or running the compiler suite.

```sh
just check-encoders
```

This uses upstream Goose v2026.5, Python, Cargo, LLVM MC and objcopy, wasm-tools, and WABT. Cargo downloads the locked iced-x86 crates on the first build if its cache is empty. The suite writes its summary to `build/encoders/encoder-report.txt`, along with lists of AArch64 and RISC-V forms without a unique check and LLVM vectors that could not be matched or re-encoded.

## Opcode coverage and entry points

| Architecture | Broad API | Coverage |
| --- | --- | --- |
| x86 | The Rust crate at `encoders/x86_full` exposes `Writer`, `Code`, `Instruction`, and operand types. `Writer::write` appends one typed instruction at a caller-supplied IP or leaves the output unchanged on error. | iced-x86 1.21.0 exposes 4,690 x86-64 forms in its mode metadata. The writer also supports 16-bit and 32-bit x86. Its opcode support includes legacy integer and x87, SSE, VEX, and EVEX forms. |
| AArch64 | Load `encoders/tables/aarch64.dec` with the Goose `encoding_catalog` module. Use `machine_named` or find a form once and reuse it with `machine_word` or `machine`. | 3,525 encoding diagrams from the local archive. Includes scalar, system, floating-point, Advanced SIMD, SVE, SVE2, and SME diagrams. |
| RISC-V | The same Goose machine encoder reads `encoders/tables/riscv.dec`. Extension-qualified keys separate encodings with different operand fields. | 1,068 forms from the pinned standard extension directory, including compressed encodings, float, atomics, vector, bit manipulation, CSR, and selected aliases. |
| WebAssembly | The Goose `encoding_catalog` module reads `encoders/tables/wasm.dec`. Call `wasm_named` with a mnemonic and its encoded immediates. | 574 opcode entries including Core, bulk memory, SIMD, relaxed SIMD, atomics, exception handling, and the Core GC opcodes. |

The typed Goose scalar APIs in `x86_encoder.goose`, `riscv_encoder.goose`, and `aarch64_encoder.goose` remain available. The `wasm_encoder` module writes ordered module sections and provides helpers for function signatures, imports, exports, code, data segments, canonical integer encodings, float bits, heap types, memory32 and memory64 operands, and SIMD lanes. A caller can supply encoded section payloads for other core sections. The module writer checks framing. A Wasm validator checks type rules, index spaces, and relationships between sections.

## Native SIMD inventory

The small typed native encoders cover the shared arithmetic core used by the compiler. AArch64 Advanced SIMD and RVV 1.0 provide typed integer add/subtract, 16- and 32-bit lane multiply, bitwise AND/OR/XOR, and F32/F64 add/subtract/multiply/divide. AArch64 takes the lane width on each operation. RVV uses `vector_shape` to select the lane width and a VLEN-independent 128-bit `m1` extent before the operation. The production foreign backends call these typed APIs rather than duplicating their instruction words.

The x86-64 backend has the same arithmetic surface through its packed helpers. It additionally synthesizes 64-bit integer vector multiply. The AArch64 production backend synthesizes that operation with scalar lane multiplies, while RVV has it directly. FP16 arithmetic, splat/insert/extract, reductions, and vector loads/stores remain backend-local. Typed lane and memory APIs are therefore the principal remaining encoder gap; arbitrary shuffles are also still x86-specific.

`simd-encoder-gaps.dew` executes every shared typed arithmetic operation and lane-width variant, plus U64x2 multiply through the AArch64 scalar fallback and native RVV path. The cross-target suite writes each result as two little-endian 64-bit halves, runs the AArch64 and RV64 objects under QEMU (including RVV VLEN 128 and 256), and byte-compares their output with an x86-64 Linux execution. The x86-64 oracle runs directly on a matching Linux host and uses configurable QEMU user mode elsewhere.

## Working with machine catalogs

A catalog is a versioned, sorted table of fixed bits and operand fields. `encoding_catalog::open` checks record bounds, record order, field widths, and overlapping masks before accepting it. `form` and `next_operand` expose field names and bit masks. `machine` checks operand count, width, and directly encoded forbidden values, then appends two or four little-endian bytes.

For example, `rv_i:add` takes three field values in the order `rd, rs1, rs2`. `add_addsub_imm` takes AArch64's `sf, sh, imm12, Rn, Rd`. A suffix such as `#2` selects a second diagram or repeated name on the source page. These APIs take encoded field values. The caller splits signed or scaled immediates where the form uses multiple fields, chooses an instruction supported by the selected CPU, and checks cross-field architectural constraints. Wasm opcode lookup writes the opcode and preserves the supplied immediate bytes.

The compiler uses Goose emitters for x86-64, AArch64, RV64, and Wasm. The full x86 writer is a separate Rust API. Lowering owns each target's calling convention, instruction selection, and object emission.

## Test coverage

- The catalog field matrix uses every form and every operand bit with both low and high peer fields, plus deterministic randomized combinations. It checks rejected field values, operand overflow, wrong arity, corrupt catalogs, and unknown names. Its expected bytes come from the catalog, so it measures field packing.
- The typed Goose native APIs use explicit operands and compare their output with LLVM MC. These cases exercise registers, displacement and immediate boundaries, fixups, addressing forms, and error paths that preserve the output buffer. Separate explicit-operand catalog cases cover selected scalar, floating-point, atomic, vector, and compressed instructions.
- The pinned LLVM MC corpus checks AArch64 and RISC-V encoding layouts using fixed byte vectors. The suite matches the mnemonic and fixed bits, then extracts operand fields from those bytes. It counts ambiguous aliases separately and lists forms with neither a unique corpus match nor an explicit-operand case. Cross-field architectural constraints and CPU execution have no exhaustive check.
- The Rust x86 writer is tested against the pinned iced corpus in 16-, 32-, and 64-bit modes. It also re-encodes a live LLVM MC matrix and a pinned LLVM x86-64 corpus. The report distinguishes byte-identical encodings, equivalent canonical encodings, and vectors the pinned decoder cannot read, including newer APX and AVX10.2 forms.
- wasm-tools supplies the expected opcode bytes for all 574 Wasm catalog entries. For those tests, it also supplies the raw immediates that the catalog writer appends. Separate tests check the typed immediate helpers and compare a validated, complete module containing all supported standard section types and custom-section length boundaries. The original standalone module goes through WABT validation.
- The LEB128 matrix checks every byte-width transition and integer range endpoint with a minimal-width arithmetic oracle. It also uses deterministic random values and byte comparisons against wasm-tools for indices, signed constants, heap types, and memory offsets. The arithmetic check covers the full signed 33-bit heap-type range. wasm-tools comparisons stay within the tool's concrete type-index limit.

## Source data and regeneration

- The Arm Architecture Reference Manual A64 instruction-set XML/HTML reference (from Arm's official A-profile Architecture Exploration Tools, version 2026.09) supplies the AArch64 instruction diagrams. The generator extracts encoding fields from a local unpacked AArch64 HTML directory.
- RISC-V fields and fixed bits come from `riscv-opcodes` at `0d854ad60bdd23ddbd13986563005a7187313e78`. [RISC-V opcode repository](https://github.com/riscv/riscv-opcodes)
- Wasm entries use WABT's opcode table at `b861f1099288f3daeadd831f9434a8cab9bea298` and the Core GC opcode assignments. [WABT opcode table](https://github.com/WebAssembly/wabt/blob/b861f1099288f3daeadd831f9434a8cab9bea298/include/wabt/opcode.def) · [Wasm binary instructions](https://webassembly.github.io/spec/core/binary/instructions.html)
- The typed x86 writer and its corpus use iced-x86 1.21.0. The corpus generator reads source revision `c50f29b7bc305696895c075f3fc7719751426b12`. [iced-x86 encoder](https://docs.rs/iced-x86/1.21.0/iced_x86/struct.Encoder.html)
- The independent native corpus uses fixed-byte checks from LLVM MC at `0d261d1ca552c95a8f007e061c787ac7132fbcbc`. A sparse checkout of `llvm/test/MC/AArch64`, `llvm/test/MC/RISCV`, and `llvm/test/MC/X86` is sufficient. [LLVM MC tests](https://github.com/llvm/llvm-project/tree/0d261d1ca552c95a8f007e061c787ac7132fbcbc/llvm/test/MC)

```sh
python3 scripts/generate_encoder_catalogs.py \
  --arm /path/to/arm-reference/html/latest_aarch64 \
  --riscv /path/to/riscv-opcodes --wabt /path/to/wabt
python3 scripts/extract_x86_encoder_corpus.py /path/to/iced
python3 scripts/extract_native_encoder_corpus.py \
  --llvm /path/to/llvm-project --arm /path/to/arm-reference/html/latest_aarch64
```

The generators verify source revisions where a Git revision is available. The checked-in catalogs and compressed known answers let the tests run without fetching these source repositories. License files accompany the imported opcode data and test vectors.
