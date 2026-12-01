import os;

let DebugInfoOption = 1;
let DebugOptOption = 2;
let DebugRuntimeOption = 3;
let DebugPrefixMapOption = 4;
let DebugSourceMapOption = 5;

let DebugInfoLine = 1;
let DebugInfoFull = 2;
let DebugOpt = 4;
let DebugRuntimeInspect = 8;

struct DebugPathMap {
    first: i64,
    separator: i64,
    end: i64
}

var debug_profile = 0;
var debug_windows_output = false;
var seen_debug_options = 0;
var debug_path_maps: DebugPathMap[>..] = [];
var debug_path_map_text: u8[>..] = [];
var debug_source_map: u8[>..] = [];

fn debug_option(name: const u8[:]) -> i64 {
    if name == "--debug-info" { return DebugInfoOption; }
    if name == "--opt" { return DebugOptOption; }
    if name == "--debug-runtime" { return DebugRuntimeOption; }
    if name == "--debug-prefix-map" { return DebugPrefixMapOption; }
    if name == "--debug-source-map" { return DebugSourceMapOption; }
    return 0;
}

fn debug_option_error(message: const u8[:], argument: const u8[:]) {
    write_stderr("dewdrop: ");
    write_stderr(message);
    if argument.len != 0 { write_stderr(argument); }
    write_stderr("\n");
    exit(2);
}

fn debug_value_separator(argument: const u8[:]) -> i64 {
    for byte, index in argument {
        if byte == '=' { return index; }
    }
    return argument.len;
}

fn set_debug_option(option: i64, value: const u8[:]) {
    if option == DebugSourceMapOption {
        if debug_source_map.len != 0 { debug_option_error("duplicate compiler option: ", "--debug-source-map"); }
        if value.len == 0 { debug_option_error("missing debug source map path", ""); }
        debug_source_map.append(value);
        return;
    }
    if option == DebugPrefixMapOption {
        let separator = debug_value_separator(value);
        if separator == 0 || separator == value.len {
            debug_option_error("expected --debug-prefix-map OLD=NEW: ", value);
        }
        let first = debug_path_map_text.len;
        debug_path_map_text.append(value);
        debug_path_maps.push(DebugPathMap {
            first: first, separator: first + separator, end: debug_path_map_text.len
        });
        return;
    }
    let bit = 1 << option;
    if (seen_debug_options & bit) != 0 {
        let name = match option {
            DebugInfoOption => "--debug-info",
            DebugOptOption => "--opt",
            _ => "--debug-runtime"
        };
        debug_option_error("duplicate compiler option: ", name);
    }
    seen_debug_options |= bit;
    let selected = if option == DebugInfoOption {
        if value == "line" { DebugInfoLine } else if value == "full" { DebugInfoFull }
        else if value == "none" { 0 } else { -1 }
    } else if option == DebugOptOption {
        if value == "debug" { DebugOpt } else if value == "release" { 0 } else { -1 }
    } else {
        if value == "inspect" { DebugRuntimeInspect } else if value == "off" { 0 } else { -1 }
    };
    if selected < 0 { debug_option_error("invalid debug-profile option value: ", value); }
    debug_profile |= selected;
}

fn require_debug_output_available() {
    let node, slot = find_feature("os");
    let os_name = if node >= 0 { feature_value(feature_nodes[node].keys[slot]) } else { default_output_os };
    let native_linux = native_target && !native_fp16 && os_name == "linux";
    let native_desktop = native_target && !native_fp16 && native_arch != NativeRV64 &&
                         (os_name == "macos" || os_name == "windows");
    if (debug_inspection() && !(native_linux || native_desktop)) ||
       ((debug_profile & 3) != 0 && !(wasm_source_debug() || (debug_optimization() && (native_linux || native_desktop)))) {
        debug_option_error("requested debug profile is unavailable", "");
    }
    debug_windows_output = native_desktop && os_name == "windows" && (debug_profile & 3) != 0;
}

fn debug_optimization() -> bool { return (debug_profile & DebugOpt) != 0; }

fn debug_inspection() -> bool { return (debug_profile & DebugRuntimeInspect) != 0; }

fn wasm_source_debug() -> bool {
    return !native_target && !wasm_fp16 && default_output_os == "wasi" &&
           (debug_profile & 3) != 0 && debug_optimization();
}

fn wasm_value_debug() -> bool { return wasm_source_debug() && (debug_profile & 3) == DebugInfoFull; }
