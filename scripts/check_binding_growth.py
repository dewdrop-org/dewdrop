#!/usr/bin/env python3
"""Check nested local-binding growth in the production compiler."""

import argparse
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
# index_symbols starts with 1024 buckets. bind_scalar grows past half full.
LIVE_LIMIT = 1024 // 2
EXPORT = "binding_growth"


def bindings(count: int, indent: str) -> str:
    return "".join(f"{indent}let item_{i} = {i}u32\n" for i in range(count))


def caller(call: str) -> str:
    return f"""freestanding;

export fn {EXPORT}() -> U32 {{
    let keep = 7u32
    let reply = {call}
    keep + reply
}}

"""


def forward(count: int) -> str:
    return (
        caller("callee()") + "fn callee() -> U32 {\n"
        + bindings(count, "    ") + f"    item_{count - 1}\n}}\n"
    )


def guarded(count: int, tail: str) -> str:
    return (
        caller("callee(true)") + "fn callee(gate: Bool) -> U32 {\n"
        "    guard gate return if true {\n" + bindings(count, "        ")
        + f"        {tail}\n    }} else {{ 0u32 }}\n    0u32\n}}\n"
    )


def cases():
    for extra in (0, 1):
        count = LIVE_LIMIT + extra
        yield f"forward-{count}", forward(count), 7 + count - 1

        # The guard inliner enters its own generation with one parameter.
        guard_locals = count - 1
        yield f"guarded-{guard_locals}", guarded(guard_locals, f"item_{guard_locals - 1}"), 7 + guard_locals - 1
        yield (
            f"guarded-caller-shadow-{guard_locals}",
            guarded(guard_locals, "keep()") + "\nfn keep() -> U32 { 123u32 }\n",
            130,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--wasmtime", default="wasmtime", help="Wasmtime executable")
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    failures = []
    with tempfile.TemporaryDirectory(prefix="binding-growth-", dir=build) as temp:
        directory = Path(temp)
        for name, program, expected in cases():
            source = directory / f"{name}.dew"
            wasm = directory / f"{name}.wasm"
            source.write_text(program, encoding="utf-8")
            with wasm.open("wb") as output:
                compiled = subprocess.run(
                    [compiler, "--target", "wasm32-unknown", source],
                    cwd=ROOT, stdout=output, stderr=subprocess.PIPE, text=True,
                )
            if compiled.returncode:
                failures.append(f"{name}: compiler failed\n{compiled.stderr.rstrip()}")
                continue
            executed = subprocess.run(
                [args.wasmtime, "run", "--invoke", EXPORT, wasm],
                cwd=ROOT, capture_output=True, text=True,
            )
            if executed.returncode:
                failures.append(f"{name}: Wasmtime failed\n{executed.stderr.rstrip()}")
            elif executed.stdout.strip() != str(expected):
                failures.append(f"{name}: expected {expected}, got {executed.stdout.strip()!r}")
            else:
                print(f"{name} => {expected}", flush=True)

    if failures:
        raise SystemExit("\n\n".join(failures))
    print("Checked six nested local-binding growth cases")


if __name__ == "__main__":
    main()
