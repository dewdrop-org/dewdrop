"""Cross-check catalog layouts with an independent LLVM MC known-answer corpus."""

from collections import defaultdict
import gzip
import json


def load_corpus(table):
    return json.loads(gzip.decompress(table.read_bytes()))


def extract(word, mask):
    bits = [position for position in range(32) if mask >> position & 1]
    return sum((word >> source & 1) << target for target, source in enumerate(bits))


def match_known_answers(arch, corpus, forms, stream, encode_case, live_forms, reports):
    by_mnemonic = defaultdict(list)
    for index, form in enumerate(forms):
        if arch == "aarch64":
            names = corpus["arm_mnemonics"].get(form.name, ())
        else:
            names = (form.name.split(":", 1)[-1].split("#", 1)[0],)
        for name in names:
            by_mnemonic[name].append((index, form))

    ambiguous = 0
    matched = 0
    unknown = []
    unique = set()
    for name, hexadecimal, source in corpus["vectors"][arch]:
        expected = bytes.fromhex(hexadecimal)
        word = int.from_bytes(expected, "little")
        candidates = []
        for index, form in by_mnemonic[name]:
            if form.width != len(expected) or word & form.fixed != form.value:
                continue
            args = tuple(extract(word, field.mask) for field in form.fields)
            if any(arg == field.forbidden for arg, field in zip(args, form.fields)):
                continue
            # Exclude encodings that need any unnamed bit held at one.
            # Those bits default to zero in the standalone catalog API.
            covered = form.fixed
            for field in form.fields:
                covered |= field.mask
            if word & ~covered:
                continue
            candidates.append((index, form.name, args))
        if not candidates:
            unknown.append(f"{name}\t{hexadecimal}\t{source}")
            continue
        matched += 1
        if len(candidates) == 1:
            unique.add(candidates[0][1])
        else:
            ambiguous += 1
        # Even where alias diagrams overlap, validate every compatible encoder.
        for index, _, args in candidates:
            stream.write(encode_case(index, args, expected))

    all_names = {form.name for form in forms}
    independently_selected = unique | live_forms
    missing_forms = sorted(all_names - independently_selected)
    (reports / (arch + "-forms-without-unique-oracle.txt")).write_text("\n".join(missing_forms) + "\n")
    (reports / (arch + "-unmatched-llvm-vectors.tsv")).write_text("\n".join(unknown) + "\n")
    return (
        f"{arch} LLVM corpus: {matched} matched byte vectors, {ambiguous} ambiguous aliases, "
        f"{len(unknown)} unmatched; {len(independently_selected)}/{len(forms)} forms identified "
        f"uniquely by a vector or checked with explicit operands"
    ), len(independently_selected), matched
