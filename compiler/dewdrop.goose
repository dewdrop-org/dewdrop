import os;
import dictionary;
import binary;
import lexer;
import source;
import byte_sequences;
import model;
import parser;
import vector_ir;
import float_literals;
import aggregates;
import generics;
import methods;
import collections;
import control;
import loop_rewrites;
import verify;
import effect_proofs;
import folding;
import peepholes;
import value_rewrites;
import flow;
import module_flow;
import argument_flow;
import module_reachability;
import bytes;
import native;
import native_simd;
import risc_machine;
import risc_registers;
import risc_lowering;
import risc_vectors;
import aarch64_encoder;
import riscv_encoder;
import wasm;
import wasm_simd;
import wasm_values;
import wasm_cfg;

var artifact: u8[>..] = [];

fn main() {
    if arg_count() < 3 || arg_count() > 4 { usage(); }
    var target: u8[>..] = [];
    var input: u8[>..] = [];
    var output: u8[>..] = [];
    arg(1, target);
    arg(2, input);
    signed_literals = input.len >= 4 && input[(input.len - 4)..] == ".dew";
    let wasm_emitting = target == "wasm32" || target == "wasm32-fp16";
    let x64_half = target == "x86_64-fp16";
    let arm_half = target == "aarch64-fp16" || target == "arm64-fp16";
    let rv_half = target == "riscv64-fp16" || target == "rv64-fp16";
    let arm = target == "aarch64" || target == "arm64" || arm_half;
    let rv = target == "riscv64" || target == "rv64" || rv_half;
    let native_emitting = target == "x86_64" || x64_half || arm || rv;
    let emitting = native_emitting || wasm_emitting;
    if arg_count() != (if emitting { 4 } else { 3 }) { usage(); }
    if emitting { arg(3, output); }
    let check_arm_half = target == "check-aarch64-fp16" || target == "check-arm64-fp16";
    let check_rv_half = target == "check-riscv64-fp16" || target == "check-rv64-fp16";
    let check_arm = target == "check-aarch64" || target == "check-arm64" || check_arm_half;
    let check_rv = target == "check-riscv64" || target == "check-rv64" || check_rv_half;
    let check_x64_half = target == "check-x86_64-fp16";
    native_target = native_emitting || target == "check-x86_64" || check_x64_half || check_arm || check_rv;
    native_arch = if arm || check_arm { NativeAArch64 } else if rv || check_rv { NativeRV64 } else { NativeX64 };
    native_fp16 = x64_half || arm_half || rv_half || check_x64_half || check_arm_half || check_rv_half;
    wasm_fp16 = target == "wasm32-fp16" || target == "check-wasm32-fp16";
    if !native_target && !wasm_emitting && target != "check-wasm32" && target != "check-wasm32-fp16" {
        print("unknown target: ", target);
        exit(2);
    }
    if !open_source(input) {
        print("cannot read ", input);
        exit(2);
    }
    start_lexer(0, source_length());
    install_runtime();
    declarations();
    if emitting {
        bodies(AnalyzeBodies);
        verify_recursion();
        solve_module_flow();
        solve_argument_flow();
        literal_data.resize(0);
        start_reachability();
        bodies(PlanBodies);
    } else {
        bodies(CheckBodies);
        verify_recursion();
    }
    if native_emitting { native_object(); }
    if wasm_emitting { initialize_wasm_indices(); wasm_module(); }
    if emitting {
        if !write_file_atomic(output, artifact) {
            print("cannot write ", output);
            exit(2);
        }
    }
    dewdrop_close_source();
    print("checked ", functions.len, " signatures, ", total_blocks, " blocks, ",
          total_values, " SSA values, ", total_instructions, " instructions");
    let node_size = bytes_of([InstructionNode { op: 0, count: 0, a: 0, b: 0, c: 0 }]).len;
    print("parser lookahead ", maximum_lookahead, ", lexer state ", bytes_of([lexer]).len,
          " B, node size ", node_size, " B, peak function IR ", peak_function_ir, " B, source ", source_length(), " B");
}

fn usage() {
    print("usage: dewdrop (x86_64|aarch64|riscv64|wasm32)[-fp16] SOURCE OUTPUT");
    print("       dewdrop check-TARGET SOURCE");
    exit(2);
}
