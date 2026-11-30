"""Extract encodable known-answer rows from the pinned MIT-licensed iced corpus."""

import argparse
import gzip
from pathlib import Path
import subprocess


REVISION = "c50f29b7bc305696895c075f3fc7719751426b12"


def extract(root):
    for mode in (16, 32, 64):
        source = root / "src" / "UnitTests" / "Intel" / "Decoder" / f"DecoderTest{mode}.txt"
        for row in source.read_text().splitlines():
            if not row or row.startswith("#"):
                continue
            encoded, form, _, _, options = row.split(",", 4)
            options = options.split()
            if form.strip() == "INVALID" or any(
                token == "noencode" or token.startswith("decopt=") for token in options
            ):
                continue
            encoded = "".join(encoded.split()).upper()
            expected = next((token[4:].upper() for token in options if token.startswith("enc=")), encoded)
            bytes.fromhex(encoded)
            bytes.fromhex(expected)
            yield f"{mode},{encoded},{form.strip()},{expected}\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("iced", type=Path)
    parser.add_argument("--out", type=Path, default=Path("encoders/tables/x86-known-answers.csv.gz"))
    args = parser.parse_args()
    revision = subprocess.check_output(
        ["git", "-C", str(args.iced), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != REVISION:
        raise ValueError(f"expected iced at {REVISION}, got {revision}")
    rows = list(extract(args.iced))
    args.out.write_bytes(gzip.compress("".join(rows).encode(), compresslevel=9, mtime=0))
    print(f"{len(rows)} encodable rows")


if __name__ == "__main__":
    main()
