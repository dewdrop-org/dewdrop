"""Boundary and deterministic random tests for the Wasm LEB128 emitters."""

import random
import struct


def boundaries(bits, signed):
    minimum = -(1 << (bits - 1)) if signed else 0
    maximum = (1 << (bits - int(signed))) - 1
    points = {minimum, minimum + 1, maximum - 1, maximum, 0, 1}
    for shift in range(6 if signed else 7, bits, 7):
        value = 1 << shift
        points.update((value - 1, value, value + 1, -value - 1, -value, -value + 1))
    return minimum, maximum, sorted(v for v in points if minimum <= v <= maximum)


def canonical(value, signed):
    # Compute minimal width first, independently of the encoder's termination loop.
    significant = (value if value >= 0 else ~value).bit_length() + int(signed)
    groups = max(1, (significant + 6) // 7)
    residue = value % (1 << (groups * 7))
    return bytes(
        (residue >> (i * 7) & 127) | (128 if i < groups - 1 else 0)
        for i in range(groups)
    )


def expected(kind, value):
    if kind == 0:
        return b"\x20" + canonical(value, False)
    if kind == 1:
        signed = value - (1 << 32) if value >= (1 << 31) else value
        return b"\x41" + canonical(signed, True)
    if kind == 2:
        return b"\x42" + canonical(value, True)
    if kind == 3:
        return b"\xd0" + canonical(value, True)
    if kind == 4:
        return b"\x29\x03" + canonical(value, False)
    if kind == 5:
        return b"\x28\x42\x01" + canonical(value, False)
    raise ValueError(kind)


def wat_instruction(kind, value):
    if kind == 0:
        return f"local.get {value}"
    if kind == 1:
        return f"i32.const {value}"
    if kind == 2:
        return f"i64.const {value}"
    if kind == 3:
        return f"ref.null {value if value >= 0 else 'eq'}"
    if kind == 4:
        return f"i64.load offset={value}"
    if kind == 5:
        return f"i32.load 1 offset={value}"
    raise ValueError(kind)


def check_wasm_leb(args, directory, run, wasm_body):
    tool = directory / "leb-check"
    run(args.goose, "build", "compiler/check_wasm_leb.goose", "-O2", "-o", tool)

    def produce(name, cases):
        vectors = directory / (name + ".bin")
        output = directory / (name + ".out")
        vectors.write_bytes(b"".join(struct.pack("<BQ", k, v % (1 << 64)) for k, v in cases))
        run(tool, vectors, output)
        return output.read_bytes()

    def compare(actual, wanted, cases, oracle):
        if actual == wanted:
            return
        offset = 0
        for kind, value in cases:
            width = len(expected(kind, value))
            if actual[offset:offset + width] != wanted[offset:offset + width]:
                raise AssertionError(f"{oracle}: LEB kind {kind}, value {value}, byte {offset}")
            offset += width
        raise AssertionError(f"{oracle}: LEB output lengths differ")

    rng = random.Random(0xCAFE3380)
    cases = []
    for kind, bits, signed in ((0, 32, False), (1, 32, True), (2, 64, True),
                               (3, 33, True), (4, 64, False), (5, 32, False)):
        minimum, maximum, edges = boundaries(bits, signed)
        values = edges + [rng.randint(minimum, maximum) for _ in range(16384)]
        if kind == 1:
            values += [0x80000000, 0xFFFFFFFF]
            values += [rng.randint(0x80000000, 0xFFFFFFFF) for _ in range(1024)]
        cases.extend((kind, value) for value in values)
    compare(produce("leb-arithmetic", cases), b"".join(expected(k, v) for k, v in cases), cases, "arithmetic")

    # Type-index implementation limits in wasm-tools are lower than the
    # binary s33 range. Use representable concrete indexes and one abstract
    # type for that oracle, and cover the full range with the arithmetic oracle.
    external = [(kind, value) for kind, value in cases if kind != 3]
    external += [(3, v) for v in (0, 1, 63, 64, 127, 128, 8191, 8192, 65535, -19)]
    external += [(3, rng.randrange(65536)) for _ in range(16384)]
    wat = "(module (memory i64 0) (memory 0) (func\n"
    wat += "\n".join(wat_instruction(k, v) for k, v in external) + "))"
    oracle = wasm_body(run(args.wasm_tools, "parse", "-", stdin=wat.encode()))
    compare(produce("leb-wasm-tools", external), oracle, external, "wasm-tools")
    return (
        f"Wasm LEB128: {len(cases)} minimal-width checks, {len(external)} wasm-tools byte checks "
        "and 9 invalid-input/no-write checks"
    )
