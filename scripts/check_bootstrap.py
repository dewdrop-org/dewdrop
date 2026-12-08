"""Compare the Dew bootstrap lexer and scalar Wasm slice with the Goose compiler."""

if not __debug__:
    raise SystemExit("check_bootstrap.py requires assertions; do not run Python with -O")

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))
from wasm_host import Host, U32_MAX, trap
from build_self_host import combined_source
from check_self_host_native import fold_oracle_local_pairs
from link_wasm import COMPILER_HOST
from self_host_matrix import native_host_arch, native_host_os


PRELUDE = (
    b"enum Option<t> {\n  None\n  Some(t)\n}\n",
    b"enum Result<t, e> {\n  Ok(t)\n  Err(e)\n}\n",
)


PROBES = """
extern fn compile_warning(first: U32, end: U32, limit: U32) -> U32;
extern fn compiler_phase(phase: U32) -> U32;
extern fn token_seen(first: U32, stop: U32, kind: U32, line_break: Bool) -> U32;
fn observed_kind(token: Token) -> U32 {
    let first = u32_low(token);
    let stop = u32_high(token);
    if first == stop { return 4; }
    let head = source_byte(first);
    if feature_token(token) { return 8; }
    if locality_token(token) { return 9; }
    if head == 34 { return 5; }
    if head == 39 { return 10; }
    if name_token(token) || import_spelling(token) || guard_spelling(first, stop) || opaque_spelling(first, stop) { return 1; }
    if head == 98 { return 6; }
    if head == 119 { return 11; }
    if digit(head) {
        let tail = source_digit_end(first + 1, stop);
        if tail < stop {
            let suffix = source_byte(tail);
            if suffix == 46 || suffix == 101 || suffix == 69 { return 7; }
        }
        return 2;
    }
    3
}
export fn lex_probe(at: U32, limit: U32) -> U32 {
    let token = scan_range(at, limit);
    token_seen(u32_low(token), u32_high(token), observed_kind(token), line_before(at, token));
    u32_high(token)
}
export fn brace_probe(at: U32, limit: U32) -> U32 {
    match brace_end(at, limit) {
        Closed(stop) => { token_seen(at, stop, 1, false) };
        Unclosed => { token_seen(at, limit, 2, false) };
        UnterminatedQuote(opening) => { token_seen(opening, 0, 3, false) };
    }
}
export fn location_probe(at: U32) -> U32 {
    let (line, column) = token_location(at);
    token_seen(line, column, 0, false)
}
"""


class Stage(Host):
    def __init__(self, path):
        self.source = b""
        self.prelude_ends = {}
        self.output_bytes = bytearray()
        self.token = None
        super().__init__(path)

    def __getattr__(self, name):
        if name.startswith("rt_dh_"):
            return getattr(self, "host_" + name.removeprefix("rt_dh_"))
        if name.startswith("host_debug_") and name.removeprefix("host_") in COMPILER_HOST:
            return self.debug_disabled
        raise AttributeError(name)

    @staticmethod
    def debug_disabled(_caller, *_arguments):
        trap("release bootstrap unexpectedly called a debug host function")

    def rt_ds_compiler_save_tape(self, caller, cache, tape, result, count):
        output = self.slot(self.rt_open_array(caller, cache)).words
        source = self.slot(self.rt_open_array(caller, tape)).words
        start = len(output)
        if output is source or not count or count % 7 or count > len(source) or start + 2 + count > U32_MAX:
            trap("invalid compiler copy range")
        # The bootstrap oracle keeps the private cache uncompressed.
        output.extend((result, count))
        output.extend(source[:count])
        for row in range(start + 9, len(output), 7):
            if output[row] in (2, 37, 39, 45, 57, 58, 59):
                for field in range(1, 7):
                    output[row + field] = 0
        return start

    def rt_ds_compiler_load_tape(self, caller, cache, start, tape):
        source = self.slot(self.rt_open_array(caller, cache)).words
        output = self.slot(self.rt_open_array(caller, tape)).words
        if output is source or start + 2 > len(source):
            trap("invalid compiler copy range")
        result, count = source[start:start + 2]
        end = start + 2 + count
        if not count or count % 7 or end > len(source) or len(output) + count > U32_MAX:
            trap("invalid compiler copy range")
        output.extend(source[start + 2:end])
        return (end << 32) | result

    def rt_ds_compiler_reset_words(self, caller, words, count):
        slot = self.slot(self.rt_open_array(caller, words)).words
        if count > len(slot):
            trap("invalid compiler reset length")
        del slot[count:]
        return 0

    def rt_ds_compiler_unalias(self, caller, tape, row):
        words = self.slot(self.rt_open_array(caller, tape)).words
        n = len(words)
        value = row
        if value >= n:
            trap("invalid unalias row")
        op = words[value]
        if op not in (3, 51, 4):
            return value
        while value > 1 and op in (3, 51):
            if value + 1 >= n:
                trap("invalid unalias link")
            value = words[value + 1]
            if value >= n:
                trap("invalid unalias target")
            op = words[value]
        if op == 4:
            if value + 6 >= n:
                trap("invalid unalias call")
            home = words[value + 5]
            if home >= 0x80000000:
                ty = words[value + 6]
                if ty < 32 or ty > 48:
                    return home & 0x7fffffff
        return value

    def rt_ds_compiler_clean_tape(self, caller, tape):
        words = self.slot(self.rt_open_array(caller, tape)).words
        end = len(words)
        if end < 7 or end % 7 != 0:
            trap("invalid clean_tape length")
        has_ctrl = (words[6] & 1) != 0
        has_edge_move = False
        for row in range(7, end, 7):
            op = words[row]
            if op == 27:
                for i in range(1, 7):
                    words[row + i] = 0
            elif op == 3:
                for i in range(2, 6):
                    words[row + i] = 0
            elif has_ctrl:
                if op == 36:
                    has_edge_move = True
                elif op == 23:
                    move = words[row + 3]
                    if move:
                        head = tail = 0
                        while move:
                            nxt = words[move + 2]
                            if words[words[move + 6]] == 38:
                                words[move + 2] = 0
                                words[move + 3] = tail
                                if tail:
                                    words[tail + 2] = move
                                else:
                                    head = move
                                tail = move
                            move = nxt
                        words[row + 3] = head
                        words[row + 5] = tail
                elif op == 38:
                    move = words[row + 1]
                    if move:
                        head = tail = 0
                        while move:
                            nxt = words[move + 5]
                            if words[words[move + 4]] == 23:
                                words[move + 5] = 0
                                if tail:
                                    words[tail + 5] = move
                                else:
                                    head = move
                                tail = move
                            move = nxt
                        words[row + 1] = head
        if has_edge_move:
            for row in range(7, end, 7):
                if words[row] == 36:
                    edge = words[row + 4]
                    phi = words[row + 6]
                    if not edge or not phi or edge >= end or phi >= end or words[edge] != 23 or words[phi] != 38:
                        for i in range(1, 7):
                            words[row + i] = 0
        return 0

    def host_compile_warning(self, _caller, first, _end, limit):
        print(f"argument register limit {limit} exceeded at byte {first}", file=sys.stderr)
        return 0

    def host_compile_spill_warning(self, _caller, _first, _end, _loads, _stores):
        return 0

    def host_compiler_phase(self, _caller, _phase):
        return 0

    def host_source_byte(self, _caller, offset):
        return self.source[offset]

    def host_feature_lookup(self, _caller, first, end):
        return 0

    def host_feature_byte(self, _caller, feature, index):
        return 256

    def host_source_digit_end(self, _caller, start, limit):
        while start < limit and self.source[start] in b"0123456789_":
            start += 1
        return start

    def host_source_word_end(self, _caller, start, limit):
        while start < limit and (self.source[start:start + 1].isalnum() or self.source[start] == 95):
            start += 1
        return start

    def host_source_layout_end(self, _caller, start, limit):
        while start < limit:
            if self.source[start] in b"\r\n \t":
                start += 1
            elif start + 1 < limit and self.source[start:start + 2] == b"//":
                start = self.host_source_line_end(_caller, start + 2, limit)
            elif start + 1 < limit and self.source[start:start + 2] == b"/*":
                close = self.source.find(b"*/", start + 2, limit)
                if close < 0:
                    break
                start = close + 2
            else:
                break
        return start

    def host_source_scan_token(self, _caller, _start, _limit):
        return 0xffffffff

    def host_source_short_key(self, _caller, start, limit):
        if not 0 < limit - start <= 8:
            return 0
        return int.from_bytes(self.source[start:limit].ljust(8, b"\0"), "little", signed=True)

    def host_source_name_hash(self, _caller, start, limit):
        value = 2166136261
        for byte in self.source[start:limit]:
            value = ((value ^ byte) * 16777619) & 0xffffffff
        return value

    def host_source_name_hash64(self, _caller, start, limit):
        value = 0xcbf29ce484222325
        for byte in self.source[start:limit]:
            value = ((value ^ byte) * 0x100000001b3) & 0xffffffffffffffff
        return value - (1 << 64) if value >= (1 << 63) else value

    def host_source_name_equal(self, _caller, first, other, length):
        return int(self.source[first:first + length] == self.source[other:other + length])

    def host_source_file_end(self, _caller, first):
        return self.prelude_ends.get(first, -1)

    def host_source_module_id(self, _caller, _first):
        return 0

    def host_source_prelude(self, _caller, index):
        if index >= len(PRELUDE):
            return 0
        first = len(self.source) + 1
        self.source += b"\n" + PRELUDE[index]
        self.prelude_ends[first] = len(self.source)
        return first

    def host_source_line_end(self, _caller, start, limit):
        return min((i if i >= 0 else limit) for i in
                   (self.source.find(b"\r", start, limit), self.source.find(b"\n", start, limit)))

    def host_source_quote_special(self, _caller, start, limit):
        return min((i if i >= 0 else limit) for i in
                   (self.source.find(b"\r", start, limit), self.source.find(b"\n", start, limit),
                    self.source.find(b'"', start, limit), self.source.find(b"\\", start, limit)))

    def host_source_brace_special(self, _caller, start, limit):
        return min((i if i >= 0 else limit) for i in
                   (self.source.find(byte, start, limit) for byte in (b"{", b"}", b'"', b"/", b"'")))

    def host_artifact_word(self, _caller, byte):
        self.output_bytes.append(byte)
        return 0

    host_artifact_byte = host_artifact_word

    def host_artifact_source(self, _caller, start, count):
        self.output_bytes.extend(self.source[start:start + count])
        return 0

    def host_artifact_chunk(self, _caller, bits, count):
        self.output_bytes.extend(bits.to_bytes(8, "little")[:count])
        return 0

    def rt_ds_compiler_emit_packed(self, caller, reference, first, count):
        data = self.slot(self.rt_open_array(caller, reference)).words
        stop = first + (count + 3) // 4
        if stop > len(data):
            raise ValueError("invalid compiler output range")
        packed = b"".join(word.to_bytes(4, "little") for word in data[first:stop])
        self.output_bytes.extend(packed[:count])
        return stop

    def rt_ds_compiler_pack_source_name(self, caller, module, word, first, count):
        words = self.slot(self.rt_open_array(caller, module)).words
        needed = (count + 3) // 4
        if word + needed > len(words) or first + count > len(self.source):
            trap("invalid packed source name range")
        buf = bytearray(b"".join(w.to_bytes(4, "little") for w in words[word:word + needed]))
        buf[:count] = self.source[first:first + count]
        for i in range(needed):
            words[word + i] = int.from_bytes(buf[4 * i:4 * i + 4], "little")
        return count

    def rt_ds_compiler_compare_source_name(self, caller, module, word, first, count):
        words = self.slot(self.rt_open_array(caller, module)).words
        needed = (count + 3) // 4
        if word + needed > len(words) or first + count > len(self.source):
            trap("invalid packed source name range")
        packed = b"".join(w.to_bytes(4, "little") for w in words[word:word + needed])
        return int(packed[:count] == self.source[first:first + count])

    def host_token_seen(self, _caller, first, stop, kind, line_break):
        self.token = first, stop, kind, line_break
        return 0

    def call(self, name, *args):
        result = self.instance.exports(self.store)[name](self.store, *args)
        assert self.top == 0 and not self.armed and self.recursion == 0
        return result

    def compile(self, source):
        self.source = source
        self.prelude_ends.clear()
        self.output_bytes.clear()
        status = self.call("compile_scalar", len(source))
        return status, bytes(self.output_bytes)


def action(*args):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=90)
    if result.returncode:
        raise AssertionError(f"{args!r} failed: {(result.stdout + result.stderr).decode(errors='replace')}")
    return result.stdout


def check_lexer(stage, oracle, directory):
    edge = directory / "tokens.dew"
    edge.write_bytes(b'var _first = 123_000u32; 1.5e-20F64 ... .. :: -> => == != <= >= << >> '
                     b'&& || ** // } { "\r\n b"sl\\\"ash" "unterminated\rbranch\n'
                     + b" " * 65520 + b"token_crossing_the_window /* punctuation */\r\n"
                     b'#feature(mode == "fast") #features #feature2\n')
    corpus = (*sorted((ROOT / "fixtures").glob("*.dew")), ROOT / "fixtures/hard_slice.dw", edge)
    for source in corpus:
        stage.source = source.read_bytes()
        original = action(oracle, source).splitlines()
        offset = 0
        for line in original:
            expected = tuple(map(int, line.split()))
            offset = stage.call("lex_probe", offset, len(stage.source))
            assert stage.token == expected, (source, stage.token, expected)
        assert stage.token[2] == 4 and offset == len(stage.source)

    # A slash just beyond the bounded view must not turn the last visible slash
    # into a comment opener.
    stage.source = b"//"
    stage.call("lex_probe", 0, 1)
    assert stage.token == (0, 1, 3, 0), stage.token

    for source, expected in (
        (b'{a { b"\\\"}" } // }\n }tail', (1, 21, 1, 0)),
        (b'{ { }', (1, 5, 2, 0)),
        (b'{ "unterminated\r}', (2, 0, 3, 0)),
    ):
        stage.source = source
        stage.call("brace_probe", 1, len(source))
        assert stage.token == expected, (source, stage.token, expected)
    stage.source = b"a\r\nb\rc\nxyz"
    for offset, expected in ((0, (1, 1)), (3, (2, 1)), (5, (3, 1)), (10, (4, 4))):
        stage.call("location_probe", offset)
        assert stage.token == (*expected, 0, 0)
    return len(corpus) + 1


def check_scalar(stage, compiler, directory):
    inputs = ("0", "63", "64", "127", "128", "8_191", "8192u32", "16_383U", "16384",
              "0u32 - 1", "0 - 63", "0 - 64", "0 - 65", "2147483647", "2147483648u32",
              "4294967295", "4294967295u32 + 1", "2 + 3 * 9", "(2 + 3) * 9",
              "91 % 17 + 89 / 5", "64 >> 33 | 12 ^ 1 & 7", "3 << (2 + 1)", "1 / 0")
    rng = random.Random(30401)
    inputs += tuple(f"{rng.getrandbits(32)}u32 {rng.choice(('+', '-', '*', '^', '|', '&'))} "
                    f"{rng.getrandbits(32)}u32" for _ in range(40))
    source = directory / "scalar.dew"
    object_path = directory / "expected.wasm"
    header = "pub fn main() -> U32 {\r\n  // expression\r\n  return "
    cases = [(header + expression + ";\n}\n").encode() for expression in inputs]
    long_name = "variable_length_symbol_" * 7
    cases.extend((
        b"export fn run(mode:U32)->u32 { return 42; }",
        b"pub fn arithmetic()->u32 { (7 + 3) * 2 }",
        f"export fn {long_name}(input:U32)->U32 {{ 3 + 65_536 }}".encode(),
    ))
    for case in cases:
        source.write_bytes(case)
        action(compiler, "-Dtarget=wasm32-unknown", source, object_path)
        fold_oracle_local_pairs(object_path)
        assert stage.compile(case) == (0, object_path.read_bytes()), case
    for expression in ("1__2", "12_u32", "4294967296", "1i32", "1.5", "(1", ""):
        status, output = stage.compile((header + expression + ";\n}\n").encode())
        assert status and not output, expression
    return len(cases)


FEATURE_SOURCE = r"""
pub fn fallback() -> U32 { 1 }

#feature(mode == "fast")
type ResultWord =
    U32

#feature(mode == "fast")
fn choose() -> ResultWord { 42 }
#feature(mode == "safe")
fn choose() -> U32 { 12 }

#feature(mode == "fast")
pub fn selected() -> U32 { choose() }
#feature(mode == "safe")
pub fn selected() -> U32 { choose() }

#feature(mode == "f\x61st") #feature(extra == "a=b")
pub fn both() -> U32 { 7 }
#feature(empty == "")
pub fn empty_flag() -> U32 { 9 }
#feature(mode != "FAST")
pub fn not_uppercase() -> U32 { 13 }
#feature((mode == "fast" || mode == "safe") && extra == "a=b")
pub fn with_extra() -> U32 { 14 }
#feature(mode == "fast" || mode == "safe" && extra == "different")
pub fn precedence() -> U32 { 15 }

#feature(disabled == "yes")
pub fn invalid(value: Unknown) -> U32 {
    missing(1); let s = "{ } //"; // } #feature(ignored)
    if true { missing_again() }
}
#feature(disabled == "yes")
extern "unused" {
    fn bad(value: Unknown) -> Unknown = "bad"
}
#feature(disabled == "yes")
extern fn absent(
    value: Unknown
) ->
    Unknown;
#feature(disabled == "yes")
pub extern fn public_absent(value: Unknown) -> Unknown;
#feature(disabled == "yes")
pub extern callback fn callback_absent(value: Unknown) -> Unknown;
#feature(disabled == "yes")
type Broken =
    Unknown<
        Other<
            U32
        >>
"""


FEATURE_FIELDS = """
struct Packet<t> {
    #feature(mode == "fast") #feature(extra == "on") mut head: t;
    #feature(mode != "fast" || extra != "on") head: U32
    #feature(disabled == "yes") skipped:
        Missing<Other<(U32, [U8; 2])>> // nested delimiters and semicolon
    tail: U32
}

enum Reply {
    Data {
        #feature(mode == "fast" && extra == "on") bonus: U32;
        common: U32
        #feature(disabled == "yes") skipped: Unknown
    }
}

#feature(mode == "fast" && extra == "on")
pub fn field_selection() -> U32 {
    let packet: Packet<U64> = Packet::{head: 0; tail: 40};
    packet.head = 42u64;
    let reply = Reply::Data::{common: packet.tail; bonus: 2};
    match reply { Data {common: value; bonus: extra} => if packet.head == 42u64 { value + extra } else { 0 } }
}

#feature(mode != "fast" || extra != "on")
pub fn field_selection() -> U32 {
    let packet: Packet<U64> = Packet::{head: 10; tail: 2};
    let reply = Reply::Data::{common: packet.tail};
    match reply { Data {common: value} => value + packet.head }
}
"""


def check_feature_fields(directory, compile_source):
    source = directory / "feature-fields.dew"
    artifact = directory / "feature-fields.wasm"
    source.write_text(FEATURE_FIELDS)
    for flags, expected in (((), 12), (("-Dmode=fast",), 12), (("-Dmode=fast", "-Dextra=on"), 42)):
        assert compile_source(source, artifact, flags) == 0, flags
        program = Host(artifact)
        assert program.instance.exports(program.store)["field_selection"](program.store) == expected, flags

    assert compile_source(source, artifact, ("-Ddisabled=yes",)) == 1
    source.write_text('struct Empty { #feature(extra == "on") value: U32 }\n'
                      'pub fn field_selection() -> U32 { let empty = Empty::{}; 42 }\n')
    assert compile_source(source, artifact, ()) == 0
    for invalid in (
        'struct Bad { #feature(mode == "fast") }',
        'struct Bad { #feature(mode == "fast") field: }',
        'struct Bad { #feature(mode == "fast") #feature(mode = "safe") field: U32 }',
        'struct Bad { #feature(mode == "fast") field: Outer<Inner<U32> }',
        'struct Bad { #feature(mode == "fast") field: "unclosed\nother: U32 }',
        'struct Bad { #feature(mode == "fast") field: U32 other: U32 }',
        'struct Bad { #feature(mode == "fast") field: U32 #feature(mode != "fast") other: U32 }',
        'struct Bad { field: U32; #feature(mode != "fast") field: U32 }',
        'struct Packet { #feature(mode == "fast") absent: U32; present: U32 }\n'
        'pub fn main() -> U32 { let packet = Packet::{absent: 1; present: 2}; packet.present }',
        'struct Packet { #feature(mode == "fast") absent: U32; present: U32 }\n'
        'pub fn main() -> U32 { let packet = Packet::{present: 2}; packet.absent }',
    ):
        source.write_text(invalid + "\n")
        assert compile_source(source, artifact, ()) == 1, invalid
        assert not artifact.exists() or not artifact.stat().st_size


def check_exact_record_feature_fields(directory, compile_source):
    source = directory / "feature-record-fields.dew"
    artifact = directory / "feature-record-fields.wasm"
    source.write_text("""
record Packed(8, 4) {
    #feature(mode == "wide") value: u32 @ 0
    #feature(mode != "wide") value: u16
        @
        2;
    tail: u32 @ 4
    #feature(overlap == "yes") overlap: u8 @ 7
}
root packets: Packed[1];

pub fn record_selection() -> U32 {
    let row = append(packets, 40, 2);
    load(packets, row, value) + load(packets, row, tail)
}
""")
    for flags in ((), ("-Dmode=wide",)):
        assert compile_source(source, artifact, flags) == 0, flags
        program = Host(artifact)
        assert program.instance.exports(program.store)["record_selection"](program.store) == 42, flags
    assert compile_source(source, artifact, ("-Doverlap=yes",)) == 1


def check_feature_flags(directory, compile_source):
    source = directory / "features.dew"
    artifact = directory / "features.wasm"
    source.write_text(FEATURE_SOURCE)
    for flags, expected in (
        ((), {"fallback": 1, "not_uppercase": 13}),
        (("-Dmode=fast", "-Dextra=a=b", "-Dempty="),
         {"fallback": 1, "selected": 42, "both": 7, "empty_flag": 9,
          "not_uppercase": 13, "with_extra": 14, "precedence": 15}),
        (("-Dmode=fast",),
         {"fallback": 1, "selected": 42, "not_uppercase": 13, "precedence": 15}),
        (("-Dmode=safe", "-Dextra=a=b"),
         {"fallback": 1, "selected": 12, "not_uppercase": 13, "with_extra": 14}),
        (("-Dmode=FAST",), {"fallback": 1}),
    ):
        assert compile_source(source, artifact, flags) == 0, flags
        program = Host(artifact)
        exports = program.instance.exports(program.store)
        functions = {key: exports[key](program.store) for key in exports if not key.startswith("$")}
        assert functions == expected, (flags, functions)

    for flags in (("-D",), ("-Dmode",), ("-D9mode=fast",), ("-Dmode=fast", "-Dmode=safe")):
        assert compile_source(source, artifact, flags) == 2, flags
        assert not artifact.exists() or not artifact.stat().st_size

    assert compile_source(source, artifact, ("-Ddisabled=yes",)) == 1
    for invalid in (
        '#feature(mode = "fast") fn fail() -> U32 { 1 }',
        '#feature(mode == "fast" && mode = "safe") fn fail() -> U32 { 1 }',
        '#feature(mode != "fast" || mode == ) fn fail() -> U32 { 1 }',
        '#feature((mode == "fast") fn fail() -> U32 { 1 }',
        "#feature(" + "(" * 32 + 'mode == "fast"' + ")" * 33 + " fn fail() -> U32 { 1 }",
        '#feature(mode == "fast")',
        '#feature(mode == "fast") fn unclosed() -> U32 {',
        r'#feature(mode == "\q") fn fail() -> U32 { 1 }',
        '#feature(mode == "fast") type Alias = U32\ninvalid_outside_the_declaration',
        'pub fn main() -> U32 { #feature(mode == "fast") 42 }',
    ):
        source.write_text(invalid + "\n")
        assert compile_source(source, artifact, ()) == 1, invalid
        assert not artifact.exists() or not artifact.stat().st_size

    # Exercise splits at several levels and closely related keys. Every
    # supplied flag must still be reachable after its node has moved.
    names = [f"flag{index}" for index in range(192)] + ["flag", "flagA", "flag_"]
    shuffled = names.copy()
    random.Random(687).shuffle(shuffled)
    flags = tuple(f"-D{name}={name}" for name in shuffled)
    comparisons = " &&\n    ".join(f'{name} == "{name}"' for name in names)
    source.write_text(f"#feature({comparisons})\npub fn all_flags() -> U32 {{ 42 }}\n")
    assert compile_source(source, artifact, flags) == 0
    program = Host(artifact)
    assert program.instance.exports(program.store)["all_flags"](program.store) == 42
    assert compile_source(source, artifact, (*flags, "-Dflag=duplicate")) == 2
    check_feature_fields(directory, compile_source)


def check_target_flags(directory, compile_source, default_target, native_os):
    source = directory / "target-feature.dew"
    artifact = directory / "target-feature.out"
    cases = [(default_target, "wasi" if default_target == "wasm32-wasi" else native_os, ())]
    for suffix in ("", "-fp16"):
        wasi = f"wasm32-wasi{suffix}"
        unknown = f"wasm32-unknown{suffix}"
        cases.extend((
            (wasi, "wasi", (f"-Dtarget={wasi}",)),
            (unknown, "unknown", (f"-Dtarget={unknown}",)),
            (unknown, "facet", ("-Dos=facet", f"-Dtarget={unknown}")),
        ))
    cases.extend((target, native_os, (f"-Dtarget={target}",)) for target in ("x86_64", "aarch64"))
    cases.extend(("aarch64", os, ("-Dtarget=aarch64", f"-Dos={os}"))
                 for os in ("linux", "macos", "windows", "unknown"))
    cases.append(("wasm32-wasi", "wasi", ("-Dtarget=wasm32-wasi", "-Dos=wasi")))
    elf_machines = {"x86_64": 62, "aarch64": 183, "riscv64": 243}
    for target, os, flags in cases:
        source.write_text(
            f'#feature(target == "{target}" && os == "{os}")\npub fn main() -> U32 {{ 42 }}\n'
            f'#feature(target != "{target}" || os != "{os}")\npub fn invalid() -> U32 {{ unknown() }}\n',
            encoding="utf-8",
        )
        assert compile_source(source, artifact, flags) == 0, flags
        data = artifact.read_bytes()
        if target.startswith("wasm32-"):
            assert data.startswith(b"\x00asm"), flags
            program = Host(artifact)
            assert program.instance.exports(program.store)["main"](program.store) == 42
        else:
            assert data.startswith(b"\x7fELF") and int.from_bytes(data[18:20], "little") == elf_machines[target], flags

    for flags in (
        ("-Dtarget=",), ("-Dtarget=invalid",), ("-Dtarget=wasm32",), ("-Dtarget=wasm32-fp16",),
        ("-Dtarget=wasm32-unknown", "-Dtarget=wasm32-wasi"), ("--unknown-option=wasm32-wasi",),
        ("-Dos=",), ("-Dos=darwin",), ("-Dos=facet", "-Dos=unknown", "-Dtarget=wasm32-unknown"),
        ("-Dos=facet", "-Dtarget=wasm32-wasi"), ("-Dos=unknown", "-Dtarget=wasm32-wasi-fp16"),
        ("-Dos=wasi", "-Dtarget=wasm32-unknown"), ("-Dos=linux", "-Dtarget=wasm32-unknown"),
        ("-Dos=facet", "-Dtarget=x86_64"), ("-Dos=wasi", "-Dtarget=x86_64"),
    ):
        assert compile_source(source, artifact, flags) == 2, flags
        assert not artifact.exists() or not artifact.stat().st_size


def check_frontend_regressions(directory, compiler):
    source = directory / "frontend-regressions.dew"
    artifact = directory / "frontend-regressions.wasm"
    source.write_text("""
struct Box {}
impl Box { fn Option(self: Self) -> U32 { 1u32 } }
struct Bytes { items: Array<U8> }
impl Array<U8> { fn first(self: Self) -> U8 { self[0] } }
enum Choice { Left(U32, U32); Empty; }
fn optional(value: Option<U32>) -> U32 { match value { Some(item) => item; None => 0u32 } }
fn overlap(value: Choice) -> U32 {
    match value { Left(x, _), Left(_, x) if x == 42u32 => x; _ => 0u32 }
}
pub fn main() -> U32 {
    let wrapped: Bytes = Bytes([1u8])
    let values: Array<U8> = [42u8]
    if u32_from_u8(wrapped.items[0]) == 1u32 &&
       u32_from_u8(values.first()) == 42u32 && optional(Option::Some(42u32)) == 42u32 &&
       overlap(Choice::Left(42u32, 0u32)) == 42u32 {
        42u32
    } else { 0u32 }
}
""")
    action(compiler, "-Dtarget=wasm32-unknown", source, artifact)
    program = Host(artifact)
    assert program.instance.exports(program.store)["main"](program.store) == 42

    legacy = directory / "method.dw"
    legacy.write_text("struct Box { value:U32; } "
                      "impl Box { fn get(self:Self)->U32 { self.value } } "
                      "pub fn main()->U32 { let b:Box=Box::{value:42}; b.get() }")
    action(compiler, "--check", legacy)
    piped = subprocess.run((compiler, "--check", "/dev/stdin"), input=legacy.read_bytes(),
                           cwd=ROOT, capture_output=True, timeout=90)
    assert piped.returncode == 0, piped.stdout + piped.stderr

    deep = directory / "deep-type.dew"
    deep.write_text("pub fn main()->U32 { let x:" + "(" * 129 + "U32" + ")" * 129 + "=0u32; x }")
    rejected = subprocess.run((compiler, "--check", deep), cwd=ROOT, capture_output=True, timeout=90)
    assert rejected.returncode == 1 and b"type is nested too deeply" in rejected.stdout + rejected.stderr

    aliases = directory / "aliases.dew"
    aliases.write_text("type T0=U32\n" + "".join(f"type T{i}=T{i-1}\n" for i in range(1, 1000)) +
                       "pub fn main()->U32 { let x:T999=42u32; x }\n")
    action(compiler, "--check", aliases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--goose", default="goose")
    parser.add_argument("--compiler", default=ROOT / "build" / "dewdrop")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-bootstrap-") as temporary:
        directory = Path(temporary)
        source = directory / "stage1.dew"
        output = directory / "stage1.wasm"
        oracle = directory / "lexer"
        source.write_text(combined_source() + PROBES)
        def compile_features(source, artifact, flags):
            artifact.unlink(missing_ok=True)
            result = subprocess.run((args.compiler, *flags, source, artifact),
                                    cwd=ROOT, capture_output=True, timeout=90)
            if result.returncode not in (0, 1, 2):
                raise AssertionError((result.returncode, result.stdout, result.stderr))
            return result.returncode

        def compile_wasm_features(source, artifact, flags):
            return compile_features(source, artifact, ("-Dtarget=wasm32-unknown", *flags))

        def subdir(name):
            path = directory / name
            path.mkdir()
            return path

        def build_stage_and_check_aliases():
            action(args.compiler, "-Dtarget=wasm32-unknown", source, output)
            original = source.read_bytes()
            same = subprocess.run((args.compiler, source, source), cwd=ROOT, capture_output=True, timeout=90)
            assert same.returncode == 2 and source.read_bytes() == original
            alias = directory / "stage1-alias.dew"
            alias.hardlink_to(source)
            linked = subprocess.run((args.compiler, source, alias), cwd=ROOT, capture_output=True, timeout=90)
            assert linked.returncode == 2 and source.read_bytes() == original and alias.read_bytes() == original

        workers = min(6, max(1, os.cpu_count() or 4))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            oracle_future = pool.submit(
                action, args.goose, "build", "compiler/check_bootstrap_lexer.goose", "-O2", "-o", oracle
            )
            stage_future = pool.submit(build_stage_and_check_aliases)
            side_futures = [
                pool.submit(check_feature_flags, subdir("features"), compile_wasm_features),
                pool.submit(check_exact_record_feature_fields, subdir("record-features"), compile_wasm_features),
                pool.submit(check_target_flags, subdir("target-flags"), compile_features,
                            native_host_arch(), native_host_os()),
                pool.submit(check_frontend_regressions, subdir("frontend"), args.compiler),
            ]
            stage_future.result()
            oracle_future.result()
            stage = Stage(output)
            lexed = check_lexer(stage, oracle, subdir("lexer-cases"))
            binaries = check_scalar(stage, args.compiler, subdir("scalar-cases"))
            for future in side_futures:
                future.result()
    print(f"Dew bootstrap parity passed for {lexed} lexer inputs and {binaries} scalar Wasm modules. "
          "Feature, target, and OS flags passed.")


if __name__ == "__main__":
    main()
