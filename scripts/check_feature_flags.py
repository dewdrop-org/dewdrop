"""Verify #feature(...) conditional compilation, target/OS flags, and field selection."""

if not __debug__:
    raise SystemExit("check_feature_flags.py requires assertions; do not run Python with -O")

import argparse
from pathlib import Path
import random
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))
from wasm_host import Host
from self_host_matrix import native_host_arch, native_host_os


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
    source.write_text(FEATURE_FIELDS, encoding="utf-8")
    for flags, expected in (((), 12), (("-Fmode=fast",), 12), (("-Fmode=fast", "-Fextra=on"), 42)):
        assert compile_source(source, artifact, flags) == 0, flags
        program = Host(artifact)
        assert program.instance.exports(program.store)["field_selection"](program.store) == expected, flags

    assert compile_source(source, artifact, ("-Fdisabled=yes",)) == 1
    source.write_text('struct Empty { #feature(extra == "on") value: U32 }\n'
                      'pub fn field_selection() -> U32 { let empty = Empty::{}; 42 }\n', encoding="utf-8")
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
        source.write_text(invalid + "\n", encoding="utf-8")
        assert compile_source(source, artifact, ()) == 1, invalid
        assert not artifact.exists() or not artifact.stat().st_size


def check_feature_flags(directory, compile_source):
    source = directory / "features.dew"
    artifact = directory / "features.wasm"
    source.write_text(FEATURE_SOURCE, encoding="utf-8")
    for flags, expected in (
        ((), {"fallback": 1, "not_uppercase": 13}),
        (("-Fmode=fast", "-Fextra=a=b", "-Fempty="),
         {"fallback": 1, "selected": 42, "both": 7, "empty_flag": 9,
          "not_uppercase": 13, "with_extra": 14, "precedence": 15}),
        (("-Fmode=fast",),
         {"fallback": 1, "selected": 42, "not_uppercase": 13, "precedence": 15}),
        (("-Fmode=safe", "-Fextra=a=b"),
         {"fallback": 1, "selected": 12, "not_uppercase": 13, "with_extra": 14}),
        (("-Fmode=FAST",), {"fallback": 1}),
    ):
        assert compile_source(source, artifact, flags) == 0, flags
        program = Host(artifact)
        exports = program.instance.exports(program.store)
        functions = {key: exports[key](program.store) for key in exports if not key.startswith("$")}
        assert functions == expected, (flags, functions)

    for flags in (("-F",), ("-F=fast",), ("-F9mode=fast",), ("-Fmode=fast", "-Fmode=safe")):
        assert compile_source(source, artifact, flags) == 2, flags
        assert not artifact.exists() or not artifact.stat().st_size

    assert compile_source(source, artifact, ("-Fdisabled=yes",)) == 1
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
        source.write_text(invalid + "\n", encoding="utf-8")
        assert compile_source(source, artifact, ()) == 1, invalid
        assert not artifact.exists() or not artifact.stat().st_size

    # Exercise splits at several levels and closely related keys. Every
    # supplied flag must still be reachable after its node has moved.
    names = [f"flag{index}" for index in range(192)] + ["flag", "flagA", "flag_"]
    shuffled = names.copy()
    random.Random(687).shuffle(shuffled)
    flags = tuple(f"-F{name}={name}" for name in shuffled)
    comparisons = " &&\n    ".join(f'{name} == "{name}"' for name in names)
    source.write_text(f"#feature({comparisons})\npub fn all_flags() -> U32 {{ 42 }}\n", encoding="utf-8")
    assert compile_source(source, artifact, flags) == 0
    program = Host(artifact)
    assert program.instance.exports(program.store)["all_flags"](program.store) == 42
    assert compile_source(source, artifact, (*flags, "-Fflag=duplicate")) == 2
    check_feature_fields(directory, compile_source)


def check_target_flags(directory, compile_source, default_target, native_os):
    source = directory / "target-feature.dew"
    artifact = directory / "target-feature.out"
    cases = [(default_target, "wasi" if default_target == "wasm32-wasi" else native_os, ())]
    for suffix in ("", "-fp16"):
        wasi = f"wasm32-wasi{suffix}"
        unknown = f"wasm32-unknown{suffix}"
        cases.extend((
            (wasi, "wasi", (f"--target={wasi}",)),
            (unknown, "unknown", (f"--target={unknown}",)),
            (unknown, "facet", ("--os=facet", f"--target={unknown}")),
        ))
    cases.extend((target, native_os, (f"--target={target}",)) for target in ("x86_64", "aarch64"))
    cases.extend(("aarch64", os_name, ("--target=aarch64", f"--os={os_name}"))
                 for os_name in ("linux", "macos", "windows", "unknown"))
    cases.append(("wasm32-wasi", "wasi", ("--target=wasm32-wasi", "--os=wasi")))
    elf_machines = {"x86_64": 62, "aarch64": 183, "riscv64": 243}
    for target, os_name, flags in cases:
        source.write_text(
            f'#feature(target == "{target}" && os == "{os_name}")\npub fn main() -> U32 {{ 42 }}\n'
            f'#feature(target != "{target}" || os != "{os_name}")\npub fn invalid() -> U32 {{ unknown() }}\n',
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
        ("--target=",), ("--target=invalid",), ("--target=wasm32",), ("--target=wasm32-fp16",),
        ("--target=wasm32-unknown", "--target=wasm32-wasi"), ("--unknown-option=wasm32-wasi",),
        ("--os=",), ("--os=darwin",), ("--os=facet", "--os=unknown", "--target=wasm32-unknown"),
        ("--os=facet", "--target=wasm32-wasi"), ("--os=unknown", "--target=wasm32-wasi-fp16"),
        ("--os=wasi", "--target=wasm32-unknown"), ("--os=linux", "--target=wasm32-unknown"),
        ("--os=facet", "--target=x86_64"), ("--os=wasi", "--target=x86_64"),
    ):
        assert compile_source(source, artifact, flags) == 2, flags
        assert not artifact.exists() or not artifact.stat().st_size


def check_typed_features(directory, compile_wasm):
    source = directory / "typed-features.dew"
    artifact = directory / "typed-features.wasm"
    source.write_text(
        """
#feature(foo_bar && foo_bar == true && !(foo_bar == false) && foo_bar != "true" && foo_bar != 1)
pub fn bool_true() -> U32 { 11 }

#feature(!foo_bar && foo_bar == false)
pub fn bool_false() -> U32 { 12 }

#feature(!unset_flag && unset_flag != true && unset_flag != false && unset_flag != 0 && unset_flag != "")
pub fn unset_ok() -> U32 { 13 }

#feature(level == 1 && level > 0 && level >= 1 && level < 2 && level <= 1 && level != 2 && !level && level != "1")
pub fn int_one() -> U32 { 21 }

#feature(neg == -9223372036854775808 && neg < 0 && pos == 9223372036854775807 && pos > 0)
pub fn int_bounds() -> U32 { 22 }

#feature(label == "baz" && label != "qux" && !label && label != 0)
pub fn str_baz() -> U32 { 31 }

#feature(no_simd)
pub fn user_no_simd() -> U32 { 41 }

#feature(!no_simd)
pub fn user_no_simd() -> U32 { 40 }
""",
        encoding="utf-8",
    )

    # Bare -Ffoo-bar -> Bool(true), -Flevel=1 -> I64(1), -Flabel=baz -> String("baz"), -Fno-simd -> Bool(true)
    flags = (
        "-Ffoo-bar", "-Flevel=1",
        "-Fneg=-9223372036854775808", "-Fpos=9223372036854775807",
        "-Flabel=baz", "-Fno-simd",
    )
    assert compile_wasm(source, artifact, flags) == 0, flags
    program = Host(artifact)
    exports = program.instance.exports(program.store)
    got = {k: exports[k](program.store) for k in exports if not k.startswith("$")}
    assert got == {
        "bool_true": 11, "unset_ok": 13, "int_one": 21,
        "int_bounds": 22, "str_baz": 31, "user_no_simd": 41,
    }, got

    # Explicit -Ffoo-bar=false and --no-simd built-in Bool
    flags2 = ("-Ffoo-bar=false", "--no-simd")
    assert compile_wasm(source, artifact, flags2) == 0, flags2
    program = Host(artifact)
    exports = program.instance.exports(program.store)
    got2 = {k: exports[k](program.store) for k in exports if not k.startswith("$")}
    assert got2 == {"bool_false": 12, "unset_ok": 13, "user_no_simd": 41}, got2

    # Default (no --no-simd, no -Fno-simd) -> !no_simd is true
    assert compile_wasm(source, artifact, ()) == 0
    program = Host(artifact)
    exports = program.instance.exports(program.store)
    assert exports["user_no_simd"](program.store) == 40

    # Duplicate across hyphen / underscore normalization and reserved built-in -F keys -> exit 2
    for bad in (
        ("-Ffoo-bar", "-Ffoo_bar"),
        ("-Ffoo-bar=1", "-Ffoo_bar=2"),
        ("-Ftarget=x86_64",),
        ("-Fos=linux",),
        ("-Fprofile=kernel",),
        ("-Fper-hart=tp",),
        ("-Fcustom-caps",),
    ):
        assert compile_wasm(source, artifact, bad) == 2, bad

    # Ordering operators on string / bool literals are syntax errors (exit 1)
    for bad_src in (
        '#feature(mode < "b") pub fn bad() -> U32 { 1 }\n',
        '#feature(flag >= true) pub fn bad() -> U32 { 1 }\n',
    ):
        source.write_text(bad_src, encoding="utf-8")
        assert compile_wasm(source, artifact, ()) == 1, bad_src


def check_define_constants(directory, compile_wasm, compiler):
    source = directory / "defines.dew"
    artifact = directory / "defines.wasm"
    source.write_text(
        """
pub fn get_count() -> I32 { COUNT }
pub fn get_bare() -> I32 { BARE_FLAG }
pub fn get_u32() -> U32 { UNSIGNED + HEX + lower_name }
pub fn get_i64() -> I64 { WIDE }
pub fn get_u8() -> U32 { u32_from_u8(BIN) }
pub fn get_bool() -> U32 { if ENABLED && !DISABLED { 1u32 } else { 0u32 } }
pub fn get_f64() -> U32 { if RATIO > 3.25 && RATIO < 3.75 { 1u32 } else { 0u32 } }
pub fn get_f32() -> U32 { if FLOAT32 > 2.0f32 && FLOAT32 < 2.5f32 { 1u32 } else { 0u32 } }
pub fn get_str_lens() -> U32 { APP_NAME.len * 100u32 + SEMVER.len * 10u32 + QUOTED_NUM.len }

// Strict separation: -D COUNT=42 must NOT populate #feature(COUNT == 42)
#feature(COUNT == 42)
pub fn leaked_define() -> U32 { 999u32 }
""",
        encoding="utf-8",
    )
    flags = (
        "-DCOUNT=42",
        "-DBARE_FLAG",
        "-D", "UNSIGNED=100u32",
        "-DHEX=0x10u32",
        "-Dlower_name=7u32",
        "-DWIDE=-9000000000i64",
        "-DBIN=0b1010u8",
        "-DENABLED=true",
        "-DDISABLED=false",
        "-DRATIO=3.5",
        "-DFLOAT32=2.25f32",
        "-DAPP_NAME=dewdrop",
        "-DSEMVER=0.3.1",
        '-DQUOTED_NUM="42"',
    )
    assert compile_wasm(source, artifact, flags) == 0, flags
    program = Host(artifact)
    exports = program.instance.exports(program.store)
    assert "leaked_define" not in exports
    assert exports["get_count"](program.store) == 42
    assert exports["get_bare"](program.store) == 1
    assert exports["get_u32"](program.store) == 123
    assert exports["get_i64"](program.store) == -9000000000
    assert exports["get_u8"](program.store) == 10
    assert exports["get_bool"](program.store) == 1
    assert exports["get_f64"](program.store) == 1
    assert exports["get_f32"](program.store) == 1
    assert exports["get_str_lens"](program.store) == 752  # 7*100 + 5*10 + 2

    # Verify -D works in freestanding units and with --debug-info=full on native x86_64
    fs_src = directory / "freestanding-defines.dew"
    fs_src.write_text("freestanding;\nexport fn magic() -> U32 { MAGIC_NUM }\n", encoding="utf-8")
    fs_out = directory / "freestanding-defines.o"
    r_fs = subprocess.run(
        (compiler, "--target=x86_64", "--os=linux", "--debug-info=full", "-DMAGIC_NUM=77u32", fs_src),
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90,
    )
    assert r_fs.returncode == 0 and r_fs.stdout.startswith(b"\x7fELF"), r_fs.stderr

    # Strict separation: -F BAR=1 must NOT expose const BAR
    sep_src = directory / "sep.dew"
    sep_src.write_text("pub fn main() -> I32 { BAR }\n", encoding="utf-8")
    assert compile_wasm(sep_src, artifact, ("-FBAR=1",)) == 1

    # Invalid -D forms and ALL legacy reserved targeting/compiler keys must be rejected with exit 2
    for bad in (
        ("-D",), ("-D=1",), ("-D9BAD=1",), ("-Dfoo-bar=1",),
        ("-DFOO=1", "-DFOO=2"),
        ("-Dtarget=x86_64",), ("-Dos=linux",), ("-Druntime=native",),
        ("-Dprofile=kernel",), ("-Dmax_specializations=64",),
        ("-Dmax_scratch_slots=64",), ("-Dmax_recursion_depth=64",),
        ("-Dper_hart=tp",), ("-Dno_simd=true",), ("-Dsimd=false",),
        ("-Drvv=true",), ("-Dzba=false",), ("-Dzbb=false",),
        ("-Dclobber=true",), ("-Dspills=true",),
        ("-Dlifetime_window=false",), ("-Dalign_loops=auto",),
    ):
        assert compile_wasm(sep_src, artifact, bad) == 2, bad

    # End-to-end execution via both native build/dew and Python ./dew
    cli_src = directory / "cli_const_feat.dew"
    cli_src.write_text(
        '#feature(use_fast && tier >= 2 && tag == "prod")\n'
        'pub fn main() -> I32 { if FLAG && NAME.len == 3u32 { VAL } else { 1 } }\n',
        encoding="utf-8",
    )
    for cli in (str(ROOT / "build" / "dew"), str(ROOT / "dew")):
        if not Path(cli).exists():
            continue
        r = subprocess.run(
            [cli, "run", "--no-cache", "--no-simd", "-Fuse-fast", "-Ftier=2", "-Ftag=prod",
             "-DVAL=0", "-DFLAG=true", "-DNAME=dew", str(cli_src)],
            cwd=ROOT, capture_output=True, text=True, timeout=90,
        )
        assert r.returncode == 0, (cli, r.returncode, r.stdout, r.stderr)
        r_bad = subprocess.run(
            [cli, "check", "-Dtarget=x86_64", str(cli_src)],
            cwd=ROOT, capture_output=True, text=True, timeout=90,
        )
        assert r_bad.returncode == 2, (cli, r_bad.returncode, r_bad.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    def compile_native(source, artifact, flags):
        artifact.unlink(missing_ok=True)
        with artifact.open("wb") as output:
            result = subprocess.run((compiler, *flags, source), cwd=ROOT, stdout=output, stderr=subprocess.PIPE, timeout=90)
        if result.returncode not in (0, 1, 2):
            raise AssertionError((result.returncode, result.stderr))
        return result.returncode

    def compile_wasm(source, artifact, flags):
        return compile_native(source, artifact, ("--target=wasm32-unknown", *flags))

    with tempfile.TemporaryDirectory(prefix="dewdrop-features-") as temporary:
        directory = Path(temporary)
        check_feature_flags(directory, compile_wasm)
        check_typed_features(directory, compile_wasm)
        check_define_constants(directory, compile_wasm, compiler)
        check_target_flags(directory, compile_native, native_host_arch(), native_host_os())
    print("Feature, define-const, target, and OS flags passed.")


if __name__ == "__main__":
    main()
