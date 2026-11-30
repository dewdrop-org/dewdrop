"""Extract fixed-byte LLVM MC known answers and ARM diagram mnemonic indexes."""

import argparse
import gzip
import html
import json
from pathlib import Path
import re

from generate_encoder_catalogs import require_revision


LLVM_REVISION = "0d261d1ca552c95a8f007e061c787ac7132fbcbc"
CHECK = re.compile(r"^\s*(?://|#|;+)\s*(?:[A-Z0-9][A-Z0-9-]*):\s*(.*)$")
ENCODING = re.compile(r"(?:\bencoding:\s*)?\[(0x[0-9a-fA-F]{2}(?:\s*,\s*0x[0-9a-fA-F]{2})*)\]")
MNEMONIC = re.compile(r"^([a-z][a-z0-9.]*)\b")
ASM_CODE = re.compile(r'<p class="asm-code">(.*?)</p>', re.S)
DIAGRAM = re.compile(r'<table class="regdiagram">.*?</table>', re.S)
ARM_BRANCH = re.compile(r"^b\.(?:eq|ne|cs|hs|cc|lo|mi|pl|vs|vc|hi|ls|ge|lt|gt|le|al|nv|<cond>)$")
ARM_VECTOR_SUFFIX = re.compile(r"\.(?:1d|2d|2s|4s|4h|8h|8b|16b|1q|[bhsdq])$")
RV_SEGMENT = re.compile(r"v([ls])(s|ux|ox)?seg[2-8](ei?)(8|16|32|64)\.v")


def arm_mnemonic(name):
    # Apple's syntax puts the vector arrangement on the instruction mnemonic.
    return "b.cond" if ARM_BRANCH.fullmatch(name) else ARM_VECTOR_SUFFIX.sub("", name)


def rv_mnemonic(name):
    # Zalasr encodes one ordering bit in the opcode and the other as an operand.
    if re.fullmatch(r"l[bhwd]\.aq(?:rl)?", name):
        return name.removesuffix("rl")
    if re.fullmatch(r"s[bhwd]\.(?:aq)?rl", name):
        return name.replace(".aqrl", ".rl")
    for suffix in (".aqrl", ".aq", ".rl"):
        if name.endswith(suffix):
            return name.removesuffix(suffix)
    segment = RV_SEGMENT.fullmatch(name)
    if segment:
        direction, addressing, element, width = segment.groups()
        return f"v{direction}{addressing or ''}{element}{width}.v"
    return name


def arm_indexes(arm):
    records = {}
    for path in sorted(arm.iterdir()):
        text = path.read_text(encoding="utf-8")
        diagrams = list(DIAGRAM.finditer(text))
        for index, diagram in enumerate(diagrams):
            stop = diagrams[index + 1].start() if index + 1 < len(diagrams) else len(text)
            names = set()
            for assembly in ASM_CODE.findall(text[diagram.end():stop]):
                spelling = html.unescape(re.sub(r"<[^>]+>", "", assembly)).strip().split()
                if spelling:
                    names.add(arm_mnemonic(spelling[0].lower()))
            if not names:
                # Some alias pages inherit assembly syntax from their heading.
                names.add(arm_mnemonic(path.name.split("_", 1)[0].lower()))
            key = path.name if index == 0 else f"{path.name}#{index + 1}"
            records[key] = sorted(names)
    return records


def amd64_only(text):
    if re.search(r"(?m)^\s*\.code(?:16|32)\b", text):
        return False
    targets = re.findall(r"-triple(?:=|\s+)([\w-]+)", text)
    return bool(targets) and all(target.startswith(("x86_64", "amd64")) for target in targets)


def llvm_cases(root, arch):
    width = {"AArch64": (4,), "RISCV": (2, 4)}.get(arch, tuple(range(1, 16)))
    normal = {"AArch64": arm_mnemonic, "RISCV": rv_mnemonic}.get(arch, lambda text: text)
    records = {}
    for path in sorted(root.rglob("*.s")):
        text = path.read_text(encoding="utf-8")
        if arch == "X86" and not amd64_only(text):
            continue
        previous = None
        for line_no, line in enumerate(text.splitlines(), 1):
            check = CHECK.match(line)
            if not check:
                previous = None
                continue
            content = check[1].strip()
            data = ENCODING.search(content)
            mnemonic = MNEMONIC.match(content)
            name = mnemonic[1] if mnemonic and mnemonic[1] != "encoding" else None
            if not data:
                previous = name
                continue
            # RISC-V often puts the mnemonic and byte vector on adjacent checks.
            name = name or previous
            previous = None
            if not name and arch != "X86":
                continue
            encoded = bytes(int(piece, 16) for piece in data[1].split(","))
            if len(encoded) not in width:
                continue
            key = (normal(name) if name else "unknown", encoded.hex())
            records.setdefault(key, f"{path.relative_to(root)}:{line_no}")
    return [(*key, source) for key, source in sorted(records.items())]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--llvm", type=Path, required=True)
    parser.add_argument("--arm", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("encoders/tables/native-llvm-known-answers.json.gz"))
    args = parser.parse_args()
    require_revision(args.llvm, LLVM_REVISION)
    root = args.llvm / "llvm/test/MC"
    anchors = {arch: llvm_cases(root / folder, folder) for arch, folder in (
        ("aarch64", "AArch64"), ("riscv", "RISCV"), ("x86_64", "X86")
    )}
    result = {"llvm": LLVM_REVISION, "arm_mnemonics": arm_indexes(args.arm), "vectors": anchors}
    args.out.write_bytes(gzip.compress(json.dumps(result, separators=(",", ":")).encode(), compresslevel=9, mtime=0))
    print(", ".join(f"{arch}: {len(cases)} known answers" for arch, cases in anchors.items()))


if __name__ == "__main__":
    main()
