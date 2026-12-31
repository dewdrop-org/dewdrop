// Homepage "Call [callee] from [caller]" switcher data.
//
// GENERATED + VERIFIED: every pair below was compiled and run with the real
// self-hosted `dew` (cross-language type bridge, PR #270) by executing the exact
// `command` string; `output` is the captured stdout. Zig and Lean entry points
// cannot print to stdout yet, so their `main` returns the value as the exit
// status and the command echoes `$?`.

export type InteropLang = 'dew' | 'rust' | 'zig' | 'c' | 'lean';
export interface InteropLangInfo { id: InteropLang; label: string; ext: string; }
export interface InteropFile { name: string; lang: InteropLang; code: string; }
export interface InteropPair {
  caller: InteropLang;
  callee: InteropLang;
  caller_file: InteropFile; // contains main / entry
  callee_file: InteropFile; // defines the function being called
  command: string;
  output: string; // exact verified stdout (trimmed)
}

export const INTEROP_LANGS: InteropLangInfo[] = [
  { id: 'rust', label: "Rust", ext: '.rs' },
  { id: 'zig', label: "Zig", ext: '.zig' },
  { id: 'c', label: "C", ext: '.c' },
  { id: 'lean', label: "Lean", ext: '.lean' },
  { id: 'dew', label: "Dew", ext: '.dew' },
];

export const INTEROP_PAIRS: InteropPair[] = [
  {
    caller: 'dew',
    callee: 'rust',
    caller_file: {
      name: "main.dew",
      lang: 'dew',
      code: "pub fn main() -> I32 {\n    let out = Writer::stdout();\n    out.write_dec_i64(area(6i64, 7i64));\n    out.write_byte(b'\\n');\n    out.flush();\n    0i32\n}",
    },
    callee_file: {
      name: "area.rs",
      lang: 'rust',
      code: "#[no_mangle]\npub extern \"C\" fn area(w: i64, h: i64) -> i64 {\n    w * h\n}",
    },
    command: "dew run main.dew area.rs",
    output: "42",
  },
  {
    caller: 'dew',
    callee: 'zig',
    caller_file: {
      name: "main.dew",
      lang: 'dew',
      code: "pub fn main() -> I32 {\n    let out = Writer::stdout();\n    out.write_dec_i64(area(6i64, 7i64));\n    out.write_byte(b'\\n');\n    out.flush();\n    0i32\n}",
    },
    callee_file: {
      name: "area.zig",
      lang: 'zig',
      code: "export fn area(w: i64, h: i64) i64 {\n    return w * h;\n}",
    },
    command: "dew run main.dew area.zig",
    output: "42",
  },
  {
    caller: 'dew',
    callee: 'c',
    caller_file: {
      name: "main.dew",
      lang: 'dew',
      code: "pub fn main() -> I32 {\n    let out = Writer::stdout();\n    out.write_dec_i64(area(6i64, 7i64));\n    out.write_byte(b'\\n');\n    out.flush();\n    0i32\n}",
    },
    callee_file: {
      name: "area.c",
      lang: 'c',
      code: "#include <stdint.h>\n\nint64_t area(int64_t w, int64_t h) {\n    return w * h;\n}",
    },
    command: "dew run main.dew area.c",
    output: "42",
  },
  {
    caller: 'dew',
    callee: 'lean',
    caller_file: {
      name: "main.dew",
      lang: 'dew',
      code: "pub fn main() -> I32 {\n    let out = Writer::stdout();\n    out.write_dec_i64(area(6i64, 7i64));\n    out.write_byte(b'\\n');\n    out.flush();\n    0i32\n}",
    },
    callee_file: {
      name: "area.lean",
      lang: 'lean',
      code: "def area (w : Int64) (h : Int64) : Int64 :=\n  w * h",
    },
    command: "dew run main.dew area.lean",
    output: "42",
  },
  {
    caller: 'rust',
    callee: 'dew',
    caller_file: {
      name: "main.rs",
      lang: 'rust',
      code: "// `area` comes from the other file: one flat compilation unit, no extern block needed.\nfn main() {\n    println!(\"{}\", area(6, 7));\n}",
    },
    callee_file: {
      name: "area.dew",
      lang: 'dew',
      code: "pub fn area(w: I64, h: I64) -> I64 {\n    w * h\n}",
    },
    command: "dew run main.rs area.dew",
    output: "42",
  },
  {
    caller: 'rust',
    callee: 'zig',
    caller_file: {
      name: "main.rs",
      lang: 'rust',
      code: "// `area` comes from the other file: one flat compilation unit, no extern block needed.\nfn main() {\n    println!(\"{}\", area(6, 7));\n}",
    },
    callee_file: {
      name: "area.zig",
      lang: 'zig',
      code: "export fn area(w: i64, h: i64) i64 {\n    return w * h;\n}",
    },
    command: "dew run main.rs area.zig",
    output: "42",
  },
  {
    caller: 'rust',
    callee: 'c',
    caller_file: {
      name: "main.rs",
      lang: 'rust',
      code: "// `area` comes from the other file: one flat compilation unit, no extern block needed.\nfn main() {\n    println!(\"{}\", area(6, 7));\n}",
    },
    callee_file: {
      name: "area.c",
      lang: 'c',
      code: "#include <stdint.h>\n\nint64_t area(int64_t w, int64_t h) {\n    return w * h;\n}",
    },
    command: "dew run main.rs area.c",
    output: "42",
  },
  {
    caller: 'rust',
    callee: 'lean',
    caller_file: {
      name: "main.rs",
      lang: 'rust',
      code: "// `area` comes from the other file: one flat compilation unit, no extern block needed.\nfn main() {\n    println!(\"{}\", area(6, 7));\n}",
    },
    callee_file: {
      name: "area.lean",
      lang: 'lean',
      code: "def area (w : Int64) (h : Int64) : Int64 :=\n  w * h",
    },
    command: "dew run main.rs area.lean",
    output: "42",
  },
  {
    caller: 'zig',
    callee: 'dew',
    caller_file: {
      name: "main.zig",
      lang: 'zig',
      code: "extern fn area(w: i64, h: i64) i64;\n\npub fn main() u8 {\n    return @intCast(area(6, 7)); // exit status = 42\n}",
    },
    callee_file: {
      name: "area.dew",
      lang: 'dew',
      code: "pub fn area(w: I64, h: I64) -> I64 {\n    w * h\n}",
    },
    command: "dew run main.zig area.dew; echo $?",
    output: "42",
  },
  {
    caller: 'zig',
    callee: 'rust',
    caller_file: {
      name: "main.zig",
      lang: 'zig',
      code: "extern fn area(w: i64, h: i64) i64;\n\npub fn main() u8 {\n    return @intCast(area(6, 7)); // exit status = 42\n}",
    },
    callee_file: {
      name: "area.rs",
      lang: 'rust',
      code: "#[no_mangle]\npub extern \"C\" fn area(w: i64, h: i64) -> i64 {\n    w * h\n}",
    },
    command: "dew run main.zig area.rs; echo $?",
    output: "42",
  },
  {
    caller: 'zig',
    callee: 'c',
    caller_file: {
      name: "main.zig",
      lang: 'zig',
      code: "extern fn area(w: i64, h: i64) i64;\n\npub fn main() u8 {\n    return @intCast(area(6, 7)); // exit status = 42\n}",
    },
    callee_file: {
      name: "area.c",
      lang: 'c',
      code: "#include <stdint.h>\n\nint64_t area(int64_t w, int64_t h) {\n    return w * h;\n}",
    },
    command: "dew run main.zig area.c; echo $?",
    output: "42",
  },
  {
    caller: 'zig',
    callee: 'lean',
    caller_file: {
      name: "main.zig",
      lang: 'zig',
      code: "extern fn area(w: i64, h: i64) i64;\n\npub fn main() u8 {\n    return @intCast(area(6, 7)); // exit status = 42\n}",
    },
    callee_file: {
      name: "area.lean",
      lang: 'lean',
      code: "def area (w : Int64) (h : Int64) : Int64 :=\n  w * h",
    },
    command: "dew run main.zig area.lean; echo $?",
    output: "42",
  },
  {
    caller: 'c',
    callee: 'dew',
    caller_file: {
      name: "main.c",
      lang: 'c',
      code: "#include <stdio.h>\n#include <stdint.h>\n\nint64_t area(int64_t w, int64_t h);\n\nint main(void) {\n    printf(\"%lld\\n\", (long long)area(6, 7));\n    return 0;\n}",
    },
    callee_file: {
      name: "area.dew",
      lang: 'dew',
      code: "pub fn area(w: I64, h: I64) -> I64 {\n    w * h\n}",
    },
    command: "dew run main.c area.dew",
    output: "42",
  },
  {
    caller: 'c',
    callee: 'rust',
    caller_file: {
      name: "main.c",
      lang: 'c',
      code: "#include <stdio.h>\n#include <stdint.h>\n\nint64_t area(int64_t w, int64_t h);\n\nint main(void) {\n    printf(\"%lld\\n\", (long long)area(6, 7));\n    return 0;\n}",
    },
    callee_file: {
      name: "area.rs",
      lang: 'rust',
      code: "#[no_mangle]\npub extern \"C\" fn area(w: i64, h: i64) -> i64 {\n    w * h\n}",
    },
    command: "dew run main.c area.rs",
    output: "42",
  },
  {
    caller: 'c',
    callee: 'zig',
    caller_file: {
      name: "main.c",
      lang: 'c',
      code: "#include <stdio.h>\n#include <stdint.h>\n\nint64_t area(int64_t w, int64_t h);\n\nint main(void) {\n    printf(\"%lld\\n\", (long long)area(6, 7));\n    return 0;\n}",
    },
    callee_file: {
      name: "area.zig",
      lang: 'zig',
      code: "export fn area(w: i64, h: i64) i64 {\n    return w * h;\n}",
    },
    command: "dew run main.c area.zig",
    output: "42",
  },
  {
    caller: 'c',
    callee: 'lean',
    caller_file: {
      name: "main.c",
      lang: 'c',
      code: "#include <stdio.h>\n#include <stdint.h>\n\nint64_t area(int64_t w, int64_t h);\n\nint main(void) {\n    printf(\"%lld\\n\", (long long)area(6, 7));\n    return 0;\n}",
    },
    callee_file: {
      name: "area.lean",
      lang: 'lean',
      code: "def area (w : Int64) (h : Int64) : Int64 :=\n  w * h",
    },
    command: "dew run main.c area.lean",
    output: "42",
  },
  {
    caller: 'lean',
    callee: 'dew',
    caller_file: {
      name: "main.lean",
      lang: 'lean',
      code: "-- `area` comes from the other file in the same compilation unit.\ndef main : UInt32 :=\n  (area 6 7).toUInt32 -- exit status = 42",
    },
    callee_file: {
      name: "area.dew",
      lang: 'dew',
      code: "pub fn area(w: I64, h: I64) -> I64 {\n    w * h\n}",
    },
    command: "dew run main.lean area.dew; echo $?",
    output: "42",
  },
  {
    caller: 'lean',
    callee: 'rust',
    caller_file: {
      name: "main.lean",
      lang: 'lean',
      code: "-- `area` comes from the other file in the same compilation unit.\ndef main : UInt32 :=\n  (area 6 7).toUInt32 -- exit status = 42",
    },
    callee_file: {
      name: "area.rs",
      lang: 'rust',
      code: "#[no_mangle]\npub extern \"C\" fn area(w: i64, h: i64) -> i64 {\n    w * h\n}",
    },
    command: "dew run main.lean area.rs; echo $?",
    output: "42",
  },
  {
    caller: 'lean',
    callee: 'zig',
    caller_file: {
      name: "main.lean",
      lang: 'lean',
      code: "-- `area` comes from the other file in the same compilation unit.\ndef main : UInt32 :=\n  (area 6 7).toUInt32 -- exit status = 42",
    },
    callee_file: {
      name: "area.zig",
      lang: 'zig',
      code: "export fn area(w: i64, h: i64) i64 {\n    return w * h;\n}",
    },
    command: "dew run main.lean area.zig; echo $?",
    output: "42",
  },
  {
    caller: 'lean',
    callee: 'c',
    caller_file: {
      name: "main.lean",
      lang: 'lean',
      code: "-- `area` comes from the other file in the same compilation unit.\ndef main : UInt32 :=\n  (area 6 7).toUInt32 -- exit status = 42",
    },
    callee_file: {
      name: "area.c",
      lang: 'c',
      code: "#include <stdint.h>\n\nint64_t area(int64_t w, int64_t h) {\n    return w * h;\n}",
    },
    command: "dew run main.lean area.c; echo $?",
    output: "42",
  },
];

export const DEFAULT_PAIR: { caller: InteropLang; callee: InteropLang } = { caller: 'c', callee: 'zig' };

export function findPair(caller: InteropLang, callee: InteropLang): InteropPair | undefined {
  return INTEROP_PAIRS.find((p) => p.caller === caller && p.callee === callee);
}
