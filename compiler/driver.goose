import os;

extern fn dewdrop_host_target() -> i64;
extern fn dewdrop_host_os() -> i64;

var artifact: u8[>..] = [];
var default_output_os: const u8[:] = "unknown";

fn default_compile_target() -> const u8[:] {
    let host = dewdrop_host_target();
    if host == 0 { return "wasm32-unknown"; }
    if host == 1 { return "x86_64"; }
    if host == 2 { return "aarch64"; }
    if host == 3 { return "riscv64"; }
    if host == 4 { return "wasm32-wasi"; }
    return "";
}

fn native_output_os() -> const u8[:] {
    let host = dewdrop_host_os();
    if host == 1 { return "linux"; }
    if host == 2 { return "macos"; }
    if host == 3 { return "windows"; }
    return "unknown";
}

fn configure_output_os(target: const u8[:], wasi: bool) {
    default_output_os = if native_target { native_output_os() } else if wasi { "wasi" } else { "unknown" };
    let node, slot = find_feature("os");
    if node < 0 { return; }
    let value = feature_value(feature_nodes[node].keys[slot]);
    let compatible = if value == "linux" || value == "macos" || value == "windows" { native_target }
        else if value == "unknown" { !wasi }
        else if value == "wasi" { wasi }
        else if value == "facet" { !native_target && !wasi }
        else {
            print("unknown os: ", value);
            exit(2);
            false
        };
    if !compatible {
        print("os ", value, " is incompatible with target ", target);
        exit(2);
    }
}

fn command_line() {
    var input: u8[>..] = [];
    var output: u8[>..] = [];
    var argument: u8[>..] = [];
    var positionals = 0;
    var checking = false;
    var pending_debug_option = 0;
    for index in 1..arg_count() {
        argument.resize(0);
        arg(index, argument);
        if pending_debug_option != 0 {
            set_debug_option(pending_debug_option, argument);
            pending_debug_option = 0;
        } else if argument == "-g" {
            set_debug_option(DebugInfoOption, "full");
        } else if argument.len > 2 && argument[..2] == "--" {
            let separator = debug_value_separator(argument);
            let option = debug_option(argument[..separator]);
            if option != 0 {
                if separator < argument.len { set_debug_option(option, argument[(separator + 1)..]); }
                else { pending_debug_option = option; }
            } else if argument == "--check" && !checking {
                checking = true;
            } else { usage(); }
        } else if argument.len >= 2 && argument[..2] == "-D" {
            add_feature(argument[2..]);
        } else {
            if argument.len == 0 || argument[0] == '-' { usage(); }
            if positionals == 0 { input.append(argument); }
            else if positionals == 1 { output.append(argument); }
            else { usage(); }
            positionals++;
        }
    }
    if pending_debug_option != 0 { debug_option_error("missing debug-profile option value", ""); }
    if debug_source_map.len != 0 && (debug_profile & 3) == 0 {
        debug_option_error("--debug-source-map requires static debug information", "");
    }
    let emitting = !checking;
    if positionals != (if emitting { 2 } else { 1 }) { usage(); }
    let node, slot = find_feature("target");
    let target = if node >= 0 { feature_value(feature_nodes[node].keys[slot]) } else { default_compile_target() };
    if node < 0 && target.len == 0 {
        print("no default target for this host, specify -Dtarget=TARGET");
        exit(2);
    }
    signed_literals = input.len >= 4 && input[(input.len - 4)..] == ".dew";
    let wasi = target == "wasm32-wasi" || target == "wasm32-wasi-fp16";
    wasm_fp16 = target == "wasm32-unknown-fp16" || target == "wasm32-wasi-fp16";
    let wasm = target == "wasm32-unknown" || wasi || wasm_fp16;
    let x64_half = target == "x86_64-fp16";
    let arm_half = target == "aarch64-fp16" || target == "arm64-fp16";
    let rv_half = target == "riscv64-fp16" || target == "rv64-fp16";
    let arm = target == "aarch64" || target == "arm64" || arm_half;
    let rv = target == "riscv64" || target == "rv64" || rv_half;
    native_target = target == "x86_64" || x64_half || arm || rv;
    native_arch = if arm { NativeAArch64 } else if rv { NativeRV64 } else { NativeX64 };
    native_fp16 = x64_half || arm_half || rv_half;
    if !native_target && !wasm {
        print("unknown target: ", target);
        exit(2);
    }
    configure_output_os(target, wasi);
    if emitting { require_debug_output_available(); }
    if !open_source(input) {
        print("cannot read ", input);
        exit(2);
    }
    if emitting && output_is_source(output) {
        dewdrop_close_source();
        print("input and output paths must differ");
        exit(2);
    }
    let input_size = source_length();
    if (debug_profile & 3) != 0 { index_debug_sources(input, input_size); }
    start_lexer(0, input_size);
    install_runtime();
    declarations();
    if emitting && native_target && (native_debug_enabled() || debug_inspection()) { native_debug_header(); }
    if emitting {
        bodies(AnalyzeBodies);
        verify_recursion();
        solve_total_leaves();
        solve_scratch_dependencies();
        solve_module_flow();
        solve_argument_flow();
        literal_data.resize(0);
        for index in const_decls.len { const_decls[index].data_offset = -1; }
        start_reachability();
        bodies(PlanBodies);
    } else {
        bodies(CheckBodies);
        verify_recursion();
    }
    if emitting {
        if native_target { native_object(); }
        else { initialize_wasm_indices(); wasm_module(); }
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
          " B, node size ", node_size, " B, peak function IR ", peak_function_ir, " B, source ", input_size, " B");
}

fn usage() {
    print("usage: dewdrop [-Dtarget=TARGET] [-Dname=value] SOURCE OUTPUT");
    print("       dewdrop --check [-Dtarget=TARGET] [-Dname=value] SOURCE");
    exit(2);
}
