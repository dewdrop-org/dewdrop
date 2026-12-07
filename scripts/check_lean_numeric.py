"""Compare the Lean numeric-token model with fresh, unoptimized Dew IR."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

CASES = [
    ("hexadecimal", "U32", "0XCAFE_BABEu32", None),
    ("binary", "U16", "0B1111_0000u16", None),
    ("signed8", "I8", "-128i8", None),
    ("unsigned8", "U8", "-255u8", None),
    ("signed16", "I16", "-32_768i16", None),
    ("unsigned32", "U32", "-4_294_967_295U", None),
    ("signed32", "I32", "-2_147_483_648i32", None),
    ("signed64", "I64", "-9_223_372_036_854_775_808i64", None),
    ("wide", "U64", "0xffff_ffff_ffff_ffffu64", None),
    ("targetsize", "USize", "4_294_967_295usize", None),
    ("signed_size", "ISize", "-0b1_000isize", None),
    ("hinted", "U32", "42", "u32"),
    ("decimal", "I32", "42", None),
]

INVALID = [
    ("U32", "0b2u32"),
    ("U32", "0x_FFu32"),
    ("U32", "1__0u32"),
    ("U32", "1_u32"),
    ("U32", "0x"),
    ("U32", "42U32"),
    ("U64", "18446744073709551616u64"),
    ("U64", "0x1_0000_0000_0000_0000u64"),
    ("U64", "0b1" + "0" * 64 + "u64"),
    ("I8", "128i8"),
    ("I8", "-129i8"),
]

CONST = re.compile(r"^  \$\d+ = ([a-z0-9]+)\.const (0x[0-9a-f]+|-?[0-9]+)$", re.MULTILINE)


def compile_ir(compiler, target, source):
    return subprocess.run(
        [compiler, "--dump-ir", "--no-optimize", f"-Dtarget={target}", source],
        capture_output=True,
        text=True,
    )


def decoder(width, spelling, hint):
    signed = "true" if spelling.startswith("-") else "false"
    hint_term = "none" if hint is None else f"(some .{hint})"
    token = spelling.removeprefix("-")
    # A trailing operator must stay outside the numeric token.
    return f'decodeNumber .{width} {hint_term} {signed} (bytes "{token}+")'


def check(compiler, directory):
    source = directory / "numeric.dew"
    witness = directory / "NumericWitness.lean"
    lines = [
        "import Dewdrop.NumericLiteral",
        "import Dewdrop.AxiomAudit",
        "namespace Dewdrop.NumericWitness",
        "open Dewdrop.NumericLiteral",
        "private def bytes (text : String) : Bytes := text.toUTF8.data.toList",
    ]
    accepted = rejected = 0
    for target, width in [("wasm32-unknown", "w32"), ("x86_64", "w64")]:
        cases = CASES if width == "w32" else CASES + [("widesize", "USize", "4_294_967_296usize", None)]
        definitions = []
        for name, ty, spelling, _ in cases:
            expression = f"let x = {spelling}; x" if name == "decimal" else spelling
            definitions.append(f"export fn {name}() -> {ty} {{ {expression} }}\n")
        source.write_text("".join(definitions))
        artifact = compile_ir(compiler, target, source)
        artifact.check_returncode()
        functions = dict(re.findall(r"^func (\w+):\n(.*?)(?=^func |\Z)",
                                    artifact.stdout, re.MULTILINE | re.DOTALL))
        for name, ty, spelling, hint in cases:
            rows = CONST.findall(functions[name])
            if len(rows) != 1:
                raise ValueError(f"{target} {name}: expected one constant row, found {rows}")
            [(type_name, printed)] = rows
            if type_name != ty.lower():
                raise ValueError(f"{target} {name}: expected {ty}, compiler printed {type_name}")
            bits = int(printed, 0)
            if bits < 0:
                bits %= 1 << {"i32": 32, "i64": 64}[type_name]
            expression = decoder(width, spelling, hint)
            lines.append(f"theorem {name}_{width} : ({expression}).map")
            lines.append("    (fun (literal, rest) => (literal.type, literal.bits, rest)) =")
            lines.append(f'    some (.{type_name}, {bits}, bytes "+") := by decide +kernel')
            accepted += 1
        invalid = INVALID + ([("USize", "4294967296usize")] if width == "w32" else [])
        for index, (ty, spelling) in enumerate(invalid):
            source.write_text(f"export fn invalid_literal() -> {ty} {{ {spelling} }}\n")
            artifact = compile_ir(compiler, target, source)
            if artifact.returncode != 1 or "invalid integer literal" not in artifact.stderr:
                raise ValueError(f"{target} {spelling}: expected invalid integer literal\n{artifact.stderr}")
            expression = decoder(width, spelling, None)
            lines.append(f"theorem invalid{index}_{width} : {expression} = none := by decide +kernel")
            rejected += 1
    lines.extend([
        'theorem fractionExponentBoundary : (scanNumber (bytes "1.2_3e-4f64;")).map',
        '    (fun cut => (cut.token, cut.rest)) = some (bytes "1.2_3e-4f64", bytes ";") := by decide +kernel',
        'theorem punctuationBoundary : (scanNumber (bytes "1..3")).map',
        '    (fun cut => (cut.token, cut.rest)) = some (bytes "1", bytes "..3") := by decide +kernel',
        'theorem separateMinus : (scanNumber (bytes "-3")).isNone = true := by decide +kernel',
        "end Dewdrop.NumericWitness",
        "#audit_dewdrop_proofs Dewdrop.NumericLiteral",
        "#audit_dewdrop_proofs Dewdrop.NumericWitness",
    ])
    witness.write_text("\n".join(lines) + "\n")
    subprocess.run(["lake", "env", "lean", "-DwarningAsError=true", witness],
                   cwd=ROOT / "proofs", check=True)
    print(f"Numeric literals: {accepted} fresh IR constants, {rejected} compiler rejections, 3 scanner boundaries")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-numeric-") as directory:
        check(args.compiler.resolve(), Path(directory))


if __name__ == "__main__":
    main()
