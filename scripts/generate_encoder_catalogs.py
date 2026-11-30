"""Build Dewdrop's compact opcode catalogs from pinned architecture data."""

import argparse
import csv
import html
from pathlib import Path
import re
import struct
import subprocess
from dataclasses import dataclass, replace


RISCV_REVISION = "0d854ad60bdd23ddbd13986563005a7187313e78"
WABT_REVISION = "b861f1099288f3daeadd831f9434a8cab9bea298"
HEADER = struct.Struct("<4sI")
FORM = struct.Struct("<HBBII")
FIELD = struct.Struct("<BBII")

# WebAssembly Core GC opcodes. The binary instruction grammar assigns these
# consecutive subopcodes except for the separately listed i31 shared proposal.
GC = """struct.new struct.new_default struct.get struct.get_s struct.get_u struct.set
array.new array.new_default array.new_fixed array.new_data array.new_elem array.get
array.get_s array.get_u array.set array.len array.fill array.copy array.init_data
array.init_elem ref.test ref.test_null ref.cast ref.cast_null br_on_cast br_on_cast_fail
any.convert_extern extern.convert_any ref.i31 i31.get_s i31.get_u""".split()


@dataclass(frozen=True)
class Operand:
    name: str
    mask: int
    forbidden: int | None = None


@dataclass(frozen=True)
class Form:
    name: str
    width: int
    value: int
    fixed: int
    fields: tuple[Operand, ...] = ()


def require_revision(path, expected):
    observed = subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
    if observed != expected:
        raise ValueError(f"{path} revision {observed}; expected {expected}")


def read_columns(row):
    if not row:
        return []
    columns = []
    for attributes, contents in re.findall(r"<td([^>]*)>(.*?)</td>", row, re.S):
        length = re.search(r'colspan="(\d+)"', attributes)
        value = html.unescape(re.sub(r"<[^>]+>", "", contents)).strip()
        columns.extend([(int(length[1]) if length else 1, value)])
    return columns


def bit_mask(high, low):
    return ((1 << (high - low + 1)) - 1) << low


def arm_forms(root):
    tables = sorted(root.iterdir())
    for path in tables:
        source = path.read_text(encoding="utf-8")
        diagrams = re.findall(r'<table class="regdiagram">.*?</table>', source, re.S)
        for index, diagram in enumerate(diagrams):
            row = re.search(r'<tr class="firstrow">(.*?)</tr>', diagram, re.S)
            if not row:
                continue
            other = re.search(r'<tr class="secondrow">(.*?)</tr>', diagram, re.S)
            field_names = {}
            remaining = 32
            if other:
                for width, cell in read_columns(other[1]):
                    remaining -= width
                    if cell:
                        field_names[remaining] = cell
            remaining = 32
            fields = []
            counts = {}
            fixed = value = 0
            for width, cell in read_columns(row[1]):
                remaining -= width
                mask = bit_mask(remaining + width - 1, remaining)
                bits = re.fullmatch(r"\(?([01]+)\)?", cell)
                if bits and len(bits[1]) == width:
                    fixed |= mask
                    value |= int(bits[1], 2) << remaining
                    continue
                if not cell or re.fullmatch(r"x+", cell):
                    fixed |= mask
                    continue
                forbidden = re.fullmatch(r"!=\s*([01]+)", cell)
                name = field_names.get(remaining, f"bits{remaining}") if forbidden else cell
                counts[name] = counts.get(name, 0) + 1
                if counts[name] > 1:
                    name += f"#{counts[name]}"
                fields.append(Operand(name, mask, int(forbidden[1], 2) if forbidden else None))
            if remaining != 0:
                raise ValueError(f"unexpected diagram width in {path}")
            key = path.name if index == 0 else f"{path.name}#{index + 1}"
            yield Form(key, 4, value, fixed, tuple(fields))


def riscv_forms(root):
    with (root / "arg_lut.csv").open() as source:
        lut = {name.strip(): (int(high), int(low)) for name, high, low in csv.reader(source)}
    constants = (root / "src/riscv_opcodes/constants.py").read_text()
    for name, high, low in re.findall(r'^arg_lut\["(\w+)"\] = \((\d+), (\d+)\)', constants, re.M):
        lut[name] = (int(high), int(low))
    for extension in sorted((root / "extensions").glob("rv*")):
        seen_names = {}
        for raw in extension.read_text().splitlines():
            parts = raw.split("#", 1)[0].split()
            if not parts or parts[0] == "$import":
                continue
            if parts[0] == "$pseudo_op":
                parts = parts[2:]
            name, *args = parts
            if any("=" in arg and arg.split("=")[1] in lut for arg in args):
                continue  # Aliases with tied operands use their underlying form.
            fixed = value = 0
            fields = []
            for arg in args:
                if "=" not in arg:
                    high, low = lut[arg]
                    fields.append(Operand(arg, bit_mask(high, low)))
                    continue
                span, literal = arg.split("=")
                if span in lut:
                    high, low = lut[span]
                elif ".." in span:
                    high, low = map(int, span.split(".."))
                else:
                    high = low = int(span)
                mask = bit_mask(high, low)
                n = int(literal, 0)
                if n < 0 or n >= (1 << (high - low + 1)):
                    raise ValueError(f"unexpected fixed field in {extension.name}: {raw}")
                if fixed & mask and ((value ^ (n << low)) & (fixed & mask)):
                    raise ValueError(f"contradictory field in {extension.name}: {raw}")
                fixed |= mask
                value |= n << low
            # Some pseudoinstructions constrain the same field more than once.
            fields = [Operand(field.name, field.mask & ~fixed) for field in fields if field.mask & ~fixed]
            seen = fixed
            unique = []
            for field in fields:
                mask = field.mask & ~seen
                if mask:
                    unique.append(Operand(field.name, mask))
                    seen |= mask
            width = 2 if fixed & 3 == 3 and value & 3 != 3 else 4
            key = f"{extension.name}:{name}"
            seen_names[key] = seen_names.get(key, 0) + 1
            if seen_names[key] > 1:
                key += f"#{seen_names[key]}"
            yield Form(key, width, value, fixed, tuple(unique))


def wasm_forms(root):
    pattern = re.compile(
        r'^WABT_OPCODE\((?:[^,]+,){6}\s*(\w+),\s*(\w+),\s*(\w+),\s*"([^"]+)"',
        re.M,
    )
    data = (root / "include/wabt/opcode.def").read_text()
    forms = {}
    for prefix, opcode, identifier, name in pattern.findall(data):
        if identifier.startswith("Interp"):
            continue
        p, op = int(prefix, 0), int(opcode, 0)
        form = Form(name, 0, op, p)
        if name in forms and forms[name] != form:
            # Typed select has a distinct encoding and shares the WAT mnemonic.
            key = f"{name}:{identifier}"
            forms[key] = replace(form, name=key)
            continue
        forms[name] = form
    for number, name in enumerate(GC):
        forms.setdefault(name, Form(name, 0, number, 0xFB))
    yield from forms.values()


def emit(forms, destination):
    named = {}
    for form in forms:
        if form.name in named:
            if named[form.name] == form:
                continue
            raise ValueError(f"duplicate form {form.name}")
        named[form.name] = form
    ordered = sorted(named.values(), key=lambda form: form.name.encode())
    offset = HEADER.size + 4 * len(ordered)
    indexes, records = bytearray(), bytearray()
    for form in ordered:
        name = form.name.encode()
        indexes.extend(struct.pack("<I", offset + len(records)))
        records.extend(FORM.pack(len(name), form.width, len(form.fields), form.value, form.fixed))
        records.extend(name)
        for field in form.fields:
            field_name = field.name.encode()
            records.extend(FIELD.pack(len(field_name), field.forbidden is not None, field.mask,
                                      field.forbidden or 0))
            records.extend(field_name)
    destination.write_bytes(HEADER.pack(b"DEC\x01", len(ordered)) + indexes + records)
    print(f"{destination.name}: {len(ordered)} forms")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", type=Path, required=True, help="directory containing AArch64 HTML pages")
    parser.add_argument("--riscv", type=Path, required=True, help="pinned riscv-opcodes repository")
    parser.add_argument("--wabt", type=Path, required=True, help="pinned WABT repository")
    parser.add_argument("--out", type=Path, default=Path("encoders/tables"))
    args = parser.parse_args()
    require_revision(args.riscv, RISCV_REVISION)
    require_revision(args.wabt, WABT_REVISION)
    args.out.mkdir(parents=True, exist_ok=True)
    emit(arm_forms(args.arm), args.out / "aarch64.dec")
    emit(riscv_forms(args.riscv), args.out / "riscv.dec")
    emit(wasm_forms(args.wabt), args.out / "wasm.dec")


if __name__ == "__main__":
    main()
