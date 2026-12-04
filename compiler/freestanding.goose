// The raw declarations stay effectful Call nodes through SSA optimization.
// Only machine emission replaces them, so unused loads may still fault.
var freestanding = false;
let RawCallU32 = 273;
let RawHardwareTrap = 274;
let RawSymbolAddress = 283;
let RawUnsignedDivide = 284;
let RawUnsignedRemainder = 285;
let RawLinuxThreadKey = 286;

fn raw_address_type() -> i64 { return if native_target { UInt64 } else { Int }; }

fn raw_opcode(name: const u8[:]) -> i64 {
    if name == "load8" { return 0x2d; }
    if name == "load16" { return 0x2f; }
    if name == "load32" { return 0x28; }
    if name == "load64" { return 0x29; }
    if name == "store8" { return 0x3a; }
    if name == "store16" { return 0x3b; }
    if name == "store32" { return 0x36; }
    if name == "store64" { return 0x37; }
    if name == "memory_size" { return 0x3f; }
    if name == "memory_grow" { return 0x40; }
    if name == "move" { return 0x100; }
    if name == "fill" { return 0x101; }
    if name == "copy_from_application" { return 0x102; }
    if name == "copy_to_application" { return 0x103; }
    if name == "application_load8" { return 0x104; }
    if name == "application_store8" { return 0x105; }
    if name == "application_size" { return 0x106; }
    if name == "application_grow" { return 0x107; }
    if name == "atomic_load32_relaxed" { return 264; }
    if name == "atomic_load32_acquire" { return 265; }
    if name == "atomic_load64_acquire" { return 266; }
    if name == "atomic_store32_relaxed" { return 267; }
    if name == "atomic_store32_release" { return 268; }
    if name == "atomic_store64_release" { return 269; }
    if name == "atomic_exchange32_acquire" { return 270; }
    if name == "atomic_exchange32_release" { return 271; }
    if name == "atomic_compare_exchange32_acquire" { return 272; }
    if name == "call_u32" { return RawCallU32; }
    if name == "hardware_trap" { return 274; }
    if name == "i32_bits" { return 275; }
    if name == "i64_bits" { return 276; }
    if name == "i32_from_bits" { return 277; }
    if name == "i64_from_bits" { return 278; }
    if name == "f32_bits" { return 279; }
    if name == "f64_bits" { return 280; }
    if name == "f32_from_bits" { return 281; }
    if name == "f64_from_bits" { return 282; }
    if name == "u32_div_nonzero" { return RawUnsignedDivide; }
    if name == "u32_rem_nonzero" { return RawUnsignedRemainder; }
    if name == "linux_thread_key" { return RawLinuxThreadKey; }
    return 0;
}

fn raw_memory_width(op: i64) -> i64 {
    return match op {
        0x2d, 0x3a => 1, 0x2f, 0x3b => 2, 0x28, 0x36 => 4, 0x29, 0x37 => 8, _ => 0
    };
}

fn raw_scalar(ty: i64) -> bool {
    let eff = repr_type(ty);
    return integer_type(eff) || float_type(eff) || eff == Bool || eff == Unit;
}

fn check_raw_signature(id: i64) {
    let signature = functions[id];
    let token = signature.name;
    let address = signature.import_module == "dew.address";
    if (address || signature.import_module == "dew.raw" || signature.import_module == "dew.platform") && !freestanding {
        fail(token, "raw binding requires freestanding compilation");
    }
    if !freestanding { return; }
    if signature.recursive_entry || signature.kind == Callback || signature.kind == HostCallback {
        fail(token, "freestanding routine requires a checked recursion or callback gate");
    }
    if !raw_scalar(signature.result) { fail(token, "freestanding results must be scalar"); }
    for index in signature.parameter_count {
        if !raw_scalar(signature.parameter_types[index]) || repr_type(signature.parameter_types[index]) == Unit {
            fail(signature.parameter_names[index], "freestanding parameters must be machine scalars");
        }
    }
    if signature.kind != Host { return; }
    if address {
        if !native_target { fail(token, "symbol address is unsupported on this target"); }
        if signature.result != UInt64 || signature.parameter_count != 0 {
            fail(token, "symbol address requires () -> U64");
        }
        functions[id].raw_op = RawSymbolAddress;
        return;
    }
    if signature.import_module != "dew.raw" {
        let valid = if native_target { signature.import_module == "dew.platform" }
                    else { signature.import_module.len != 0 && signature.import_module != "rt" &&
                           signature.import_module != "host" && signature.import_module != "dew.platform" };
        if !valid { fail(token, "freestanding foreign call requires an explicit platform binding"); }
        if native_target {
            for candidate in functions {
                if exposed(candidate) && spelling(candidate.name) == signature.import_field {
                    fail(token, "platform symbol resolves back into this freestanding unit", signature.import_field);
                }
            }
        }
        return;
    }
    let op = raw_opcode(signature.import_field);
    if op == RawLinuxThreadKey {
        let node, slot = find_feature("os");
        let os = if node < 0 { default_output_os } else { feature_value(feature_nodes[node].keys[slot]) };
        if !native_target || os != "linux" { fail(token, "raw operation is unsupported on this target", signature.import_field); }
        if signature.result != UInt64 || signature.parameter_count != 0 {
            fail(token, "invalid raw operation signature", signature.import_field);
        }
        functions[id].raw_op = op;
        return;
    }
    if op == RawUnsignedDivide || op == RawUnsignedRemainder {
        if signature.result != Int || signature.parameter_count != 2 ||
            signature.parameter_types[0] != Int || signature.parameter_types[1] != Int {
            fail(token, "invalid raw operation signature", signature.import_field);
        }
        functions[id].raw_op = op;
        return;
    }
    if op >= 274 {
        let required = match op {
            274 => Unit,
            275 => Signed,
            276 => Int64,
            277 => Int,
            278 => UInt64,
            279 => Float32,
            280 => Float64,
            281 => Int,
            282 => UInt64,
            _ => 0
        };
        let result = match op {
            274 => Unit,
            275 => Int,
            276 => UInt64,
            277 => Signed,
            278 => Int64,
            279 => Int,
            280 => UInt64,
            281 => Float32,
            282 => Float64,
            _ => 0
        };
        let count = if required == Unit { 0 } else { 1 };
        if signature.result != result || signature.parameter_count != count ||
            (count != 0 && signature.parameter_types[0] != required) {
            fail(token, "invalid raw operation signature", signature.import_field);
        }
        functions[id].raw_op = op;
        return;
    }
    let width = raw_memory_width(op);
    let native_op = op >= 264;
    if op == 0 || (width == 0 && native_target != native_op) {
        fail(token, "raw operation is unsupported on this target", signature.import_field);
    }
    let store = (width != 0 && op >= 0x36) || op == 0x105;
    let size = op == 0x3f || op == 0x106;
    let bulk = op >= 0x100 && op <= 0x103;
    let word = if width == 8 || op == 266 || op == 269 { UInt64 } else { Int };
    let count = if size { 0 } else if bulk || op == 272 { 3 }
                else if store || op >= 267 { 2 } else { 1 };
    let result = if store || bulk || (op >= 267 && op <= 269) { Unit } else { word };
    if signature.parameter_count != count || signature.result != result {
        fail(token, "invalid raw operation signature", signature.import_field);
    }
    for index in count {
        let required = if index == 0 { raw_address_type() } else if store || op == 269 { word } else { Int };
        if signature.parameter_types[index] != required {
            fail(signature.parameter_names[index], "invalid raw operand type", signature.import_field);
        }
    }
    functions[id].raw_op = op;
}

fn verify_freestanding() {
    for node, index in tape {
        if node.op == DataAddress || node.op == ByteAddress {
            fail(instruction_info[index].source, "checked byte storage requires the checked runtime");
        }
        let callee = lowering_callee(node);
        if callee >= 0 && functions[callee].kind == Runtime {
            fail(instruction_info[index].source, "implicit checked-runtime dependency",
                 functions[callee].runtime_name);
        }
    }
}

// Retain small forward-only bodies for native inlining. Their only phi
// arguments are Unit and they have a single final return. The final block
// becomes the caller's continuation. The verifier checks the expanded tape.
let RawInlineRows = 64;
let RawInlineBlocks = 16;
struct RawInlineBody { first: i64 = 0, count: i64 = 0, blocks: i64 = 0 }
struct RawInlineStep {
    node: InstructionNode, result: i64, ty: i64, entry: i64 = -1,
    unit_phi: i64 = -1, arguments: i64[6] = [-1; 6]
}
var raw_inline_bodies: RawInlineBody[>..<] = [];
var raw_inline_steps: RawInlineStep[>..<] = [];

fn collect_raw_inline_body(id: i64) {
    if !native_target || native_arch != NativeX64 || functions[id].kind != Private ||
        tape.len == 0 || tape.len > RawInlineRows || blocks.len > RawInlineBlocks ||
        values.len > RawInlineRows || tape[tape.len - 1].op != Return { return; }
    var starts = [-1; RawInlineRows];
    var unit_phis = [-1; RawInlineRows];
    for entry, index in blocks {
        if entry.first < 0 || entry.phi_count > 1 { return; }
        if entry.phi_count == 1 {
            let value = phi_values[entry.phi_first];
            if values[value].ty != Unit { return; }
            unit_phis[entry.first] = value;
        }
        starts[entry.first] = index;
    }
    for node, index in tape {
        if node.op == Call && functions[node.a].raw_op == RawHardwareTrap { return; }
        if node.op == Branch || node.op == Jump {
            if blocks[node.a].first <= index || (node.op == Branch && blocks[node.b].first <= index) { return; }
        } else if node.op == Return || node.op == Unreachable {
            if index != tape.len - 1 { return; }
        } else if node.op != Parameter && node.op != Constant && node.op != Call &&
            node.op != Rebrand && node.op != ExtractLow32 && node.op != ExtractHigh32 &&
            node.op != Join64 && !cse_operation(node.op) { return; }
    }
    let first = raw_inline_steps.len;
    for node, index in tape {
        let result = instruction_info[index].result;
        var step = RawInlineStep { node: node, result: result,
            ty: if result >= 0 { values[result].ty } else { 0 }, entry: starts[index], unit_phi: unit_phis[index] };
        for arg in node.count { step.arguments[arg] = operand(node, arg); }
        raw_inline_steps.push(step);
    }
    if raw_inline_bodies.len <= id { raw_inline_bodies.resize(id + 1, RawInlineBody {}); }
    raw_inline_bodies[id] = RawInlineBody { first: first, count: tape.len, blocks: blocks.len };
}

fn raw_inline_candidate(id: i64) -> bool {
    return id < raw_inline_bodies.len && raw_inline_bodies[id].count != 0;
}

recursive fn emit_raw_inline_body(id: i64, args: const i64[6]&, token: i64, budget: i64) -> i64 {
    let body = raw_inline_bodies[id];
    var block_map = [-1; RawInlineBlocks];
    for entry in 1..body.blocks { block_map[entry] = new_block(); }
    var mapped = [-1; RawInlineRows];
    var remaining = budget - body.count;
    for offset in body.first..(body.first + body.count) {
        let step = raw_inline_steps[offset];
        let node = step.node;
        if step.entry > 0 { begin_block(block_map[step.entry]); }
        if step.unit_phi >= 0 { mapped[step.unit_phi] = unit_value(token); }
        if node.op == Parameter { mapped[step.result] = args[node.a]; continue; }
        if node.op == Return { return mapped[step.arguments[0]]; }
        var input = [0; 6];
        for arg in node.count { input[arg] = mapped[step.arguments[arg]]; }
        if node.op == Branch { branch(input[0], block_map[node.a], block_map[node.b], token); }
        else if node.op == Jump { plain_jump(block_map[node.a], token); }
        else {
            var result = -1;
            if node.op == Call && raw_inline_candidate(node.a) &&
                raw_inline_bodies[node.a].count <= remaining {
                let count = raw_inline_bodies[node.a].count;
                result = emit_raw_inline_body(node.a, input, token, count);
                remaining -= count;
            } else {
                result = append_instruction(node.op, step.ty, input[..node.count], node.a, node.b, token);
            }
            if step.result >= 0 { mapped[step.result] = result; }
        }
    }
    invariant(false);
    return -1;
}

fn emit_wasm_raw(op: i64) {
    if op == RawUnsignedDivide || op == RawUnsignedRemainder {
        w(if op == RawUnsignedDivide { 0x6e } else { 0x70 });
    } else if op >= 274 {
        if op == 274 { w(0); }
        else if op >= 279 { w(0xbc + op - 279); }
    } else if op >= 0x100 && op <= 0x103 {
        w(0xfc);
        w_index(if op == 0x101 { 11 } else { 10 });
        w_index(if op == 0x103 { 1 } else { 0 });
        if op != 0x101 { w_index(if op == 0x102 { 1 } else { 0 }); }
    } else if op == 0x3f || op == 0x40 || op == 0x106 || op == 0x107 {
        w(if op == 0x3f || op == 0x106 { 0x3f } else { 0x40 });
        w_index(if op >= 0x106 { 1 } else { 0 });
    } else {
        w(if op == 0x104 { 0x2d } else if op == 0x105 { 0x3a } else { op });
        invariant(wasm_encode::memarg32(wasm_body, if op >= 0x104 { 1 } else { 0 }, 0, 0));
    }
}


// These fixed sequences use the Dew integer ABI registers for both inputs
// and results. CAS returns the observed word and retries failed reservations.
fn emit_x64_raw(op: i64) {
    let width = raw_memory_width(op);
    if width != 0 {
        let store = op >= 0x36;
        invariant(x86::memory(native_text, if store { abi_arguments[1] } else { 0 },
                              abi_arguments[0], 0, width, store));
        return;
    }
    if op == 264 { native_text.append([0x8b, 0x07]); } // atomic_load32_relaxed
    else if op == 265 { native_text.append([0x8b, 0x07]); } // atomic_load32_acquire
    else if op == 266 { native_text.append([0x48, 0x8b, 0x07]); } // atomic_load64_acquire
    else if op == 267 { native_text.append([0x89, 0x37]); } // atomic_store32_relaxed
    else if op == 268 { native_text.append([0x89, 0x37]); } // atomic_store32_release
    else if op == 269 { native_text.append([0x48, 0x89, 0x37]); } // atomic_store64_release
    else if op == 270 { native_text.append([0x89, 0xf0, 0x87, 0x07]); } // atomic_exchange32_acquire
    else if op == 271 { native_text.append([0x89, 0xf0, 0x87, 0x07]); } // atomic_exchange32_release
    else if op == 272 { native_text.append([0x89, 0xf0, 0xf0, 0x0f, 0xb1, 0x17]); } // atomic_compare_exchange32_acquire
    else if op == RawCallU32 { native_text.append([0x48, 0x89, 0xf8, 0x89, 0xf7, 0xff, 0xd0]); }
    else if op == 274 { native_text.append([0x0f, 0x0b]); } // hardware_trap
    else if op == 275 { native_text.append([0x89, 0xf8]); } // i32_bits
    else if op == 276 { native_text.append([0x48, 0x89, 0xf8]); } // i64_bits
    else if op == 277 { native_text.append([0x89, 0xf8]); } // i32_from_bits
    else if op == 278 { native_text.append([0x48, 0x89, 0xf8]); } // i64_from_bits
    else if op == 279 { native_text.append([0x66, 0x0f, 0x7e, 0xc0]); } // f32_bits
    else if op == 280 { native_text.append([0x66, 0x48, 0x0f, 0x7e, 0xc0]); } // f64_bits
    else if op == 281 { native_text.append([0x66, 0x0f, 0x6e, 0xc7]); } // f32_from_bits
    else if op == 282 { native_text.append([0x66, 0x48, 0x0f, 0x6e, 0xc7]); } // f64_from_bits
    else if op == RawUnsignedDivide || op == RawUnsignedRemainder {
        native_text.append([0x89, 0xf8, 0x31, 0xd2, 0xf7, 0xf6]); // mov eax,edi; xor edx,edx; div esi
        if op == RawUnsignedRemainder { native_text.append([0x89, 0xd0]); }
    }
    else if op == RawLinuxThreadKey { native_text.append([0x64, 0x48, 0x8b, 0x04, 0x25, 0, 0, 0, 0]); }
    else { invariant(false); }
}

var rv_raw_atomic_extension = false;

fn emit_risc_raw(op: i64) {
    let width = raw_memory_width(op);
    if width != 0 {
        let store = op >= 0x36;
        let base = risc_arg(0);
        let data = if store { risc_arg(1) } else { risc_work(1) };
        risc_memory_parts(data, base, 0, width, if arm_machine() { width } else { 1 }, !store);
        if !store { risc_move(base, data); }
        return;
    }
    if arm_machine() {
        if op == 264 { risc_word(0xb9400000); } // atomic_load32_relaxed
        else if op == 265 { risc_word(0x88dffc00); } // atomic_load32_acquire
        else if op == 266 { risc_word(0xc8dffc00); } // atomic_load64_acquire
        else if op == 267 { risc_word(0xb9000001); } // atomic_store32_relaxed
        else if op == 268 { risc_word(0x889ffc01); } // atomic_store32_release
        else if op == 269 { risc_word(0xc89ffc01); } // atomic_store64_release
        else if op == 270 { // atomic_exchange32_acquire
            risc_word(0x885ffc09);
            risc_word(0x880a7c01);
            risc_word(0x35ffffca);
            risc_word(0x2a0903e0);
        }
        else if op == 271 { // atomic_exchange32_release
            risc_word(0x885f7c09);
            risc_word(0x880afc01);
            risc_word(0x35ffffca);
            risc_word(0x2a0903e0);
        }
        else if op == 272 { // atomic_compare_exchange32_acquire
            risc_word(0x885ffc09);
            risc_word(0x6b01013f);
            risc_word(0x54000081);
            risc_word(0x880a7c02);
            risc_word(0x35ffff8a);
            risc_word(0x14000002);
            risc_word(0xd5033f5f);
            risc_word(0x2a0903e0);
        }
        else if op == RawCallU32 {
            risc_word(0xaa0003f0);
            risc_word(0x2a0103e0);
            risc_word(0xd63f0200);
        }
        else if op == 274 { risc_word(0xd4200000); } // hardware_trap
        else if op == 279 { risc_word(0x1e260000); } // f32_bits
        else if op == 280 { risc_word(0x9e660000); } // f64_bits
        else if op == 281 { risc_word(0x1e270000); } // f32_from_bits
        else if op == 282 { risc_word(0x9e670000); } // f64_from_bits
        else if op == RawUnsignedDivide { risc_word(0x1ac10800); } // udiv w0,w0,w1
        else if op == RawUnsignedRemainder {
            risc_word(0x1ac10809); // udiv w9,w0,w1
            risc_word(0x1b018120); // msub w0,w9,w1,w0
        }
        else if op == RawLinuxThreadKey { risc_word(0xd53bd040); } // mrs x0,tpidr_el0
        else if op >= 275 && op <= 278 { return; } // Integer reinterpretation keeps x0/a0.
        else { invariant(false); }
    } else {
        if op >= 270 && op <= 272 { rv_raw_atomic_extension = true; }
        if op == 264 { risc_word(0x00052503); } // atomic_load32_relaxed
        else if op == 265 { risc_word(0x00052503); risc_word(0x0230000f); } // atomic_load32_acquire
        else if op == 266 { risc_word(0x00053503); risc_word(0x0230000f); } // atomic_load64_acquire
        else if op == 267 { risc_word(0x00b52023); } // atomic_store32_relaxed
        else if op == 268 { risc_word(0x0310000f); risc_word(0x00b52023); } // atomic_store32_release
        else if op == 269 { risc_word(0x0310000f); risc_word(0x00b53023); } // atomic_store64_release
        else if op == 270 { risc_word(0x0cb5252f); } // atomic_exchange32_acquire
        else if op == 271 { risc_word(0x0ab5252f); } // atomic_exchange32_release
        else if op == 272 { // atomic_compare_exchange32_acquire
            risc_word(0x140522af);
            risc_word(0x00b29663);
            risc_word(0x18c5232f);
            risc_word(0xfe031ae3);
            risc_word(0x00028513);
        }
        else if op == RawCallU32 {
            risc_word(0x00050293);
            risc_word(0x00058513);
            risc_word(0x000280e7);
        }
        else if op == 274 { risc_word(0x00100073); } // hardware_trap
        else if op == 279 { risc_word(0xe0050553); } // f32_bits
        else if op == 280 { risc_word(0xe2050553); } // f64_bits
        else if op == 281 { risc_word(0xf0050553); } // f32_from_bits
        else if op == 282 { risc_word(0xf2050553); } // f64_from_bits
        else if op == RawUnsignedDivide { risc_word(0x02b5553b); } // divuw a0,a0,a1
        else if op == RawUnsignedRemainder { risc_word(0x02b5753b); } // remuw a0,a0,a1
        else if op == RawLinuxThreadKey { risc_word(0x00020513); } // mv a0,tp
        else if op >= 275 && op <= 278 { return; } // Integer reinterpretation keeps x0/a0.
        else { invariant(false); }
    }
}
