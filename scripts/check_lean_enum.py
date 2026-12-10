"""Certify fresh checked enum match Wasm and reject changed dispatch."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from check_lean_wasm import FIXTURES, ROOT, byte_array, change_export_index, replace_once


def check(compiler, work):
    source = (FIXTURES / "enum-match.dew").read_bytes()
    staged = work / "enum-match.dew"
    staged.write_bytes(source)
    wasm = subprocess.run(
        [compiler, "-Dtarget=wasm32-unknown", staged],
        check=True,
        stdout=subprocess.PIPE,
    ).stdout
    limit = bytes.fromhex("22 06 41 0a 49")
    tag_store = bytes.fromhex("41 00 41 02 10 04")
    mutations = {
        "changedGuard": replace_once(wasm, limit, bytes.fromhex("22 06 41 0b 49")),
        "changedTag": replace_once(wasm, tag_store, bytes.fromhex("41 00 41 00 10 04")),
        "changedExport": change_export_index(wasm, b"dense", 0),
    }
    changed_source = replace_once(source, b"value < 10u32", b"value < 11u32")
    lines = [
        "import Dewdrop.EnumArtifact",
        "import Dewdrop.AxiomAudit",
        "",
        "namespace Dewdrop.EnumWitness",
        "open EnumArtifact",
        "set_option maxRecDepth 16000",
        "set_option maxHeartbeats 5000000",
        "",
        f"private def source : ByteArray := {byte_array(source)}",
        f"private def original : ByteArray := {byte_array(wasm)}",
        f"private def changedSource : ByteArray := {byte_array(changed_source)}",
        "",
        "theorem accepted : accepts fixture source original = true := by decide +kernel",
        "theorem sourceBound : source = (sourceText fixture).toUTF8 :=",
        "  (accepted_pair_sound accepted).1",
        "theorem matchesAllInputs (selector payload top : UInt32) (room : top < 256) :",
        "    invoke original exportName selector payload top =",
        "      (sourceEval fixture selector payload).map (fun value => ⟨value, top, [.mark top, .restore top]⟩) ∧",
        "    (sourceEval fixture selector payload).isSome = true :=",
        "  (accepted_pair_sound accepted).2 selector payload top room",
        "theorem otherExportRejected : invoke original \"Choice\" 0 0 0 = none := by decide +kernel",
        "theorem changedSourceRejected : accepts fixture changedSource original = false := by decide +kernel",
    ]
    for name, altered in mutations.items():
        lines.extend([
            f"private def {name} : ByteArray := {byte_array(altered)}",
            f"theorem {name}Rejected : accepts fixture source {name} = false := by decide +kernel",
        ])
    lines.extend([
        "theorem mutationsChangeResults :",
        "    invoke original exportName 2 10 0 = some ⟨60, 0, [.mark 0, .restore 0]⟩ ∧",
        "    invoke changedGuard exportName 2 10 0 = some ⟨80, 0, [.mark 0, .restore 0]⟩ ∧",
        "    invoke changedTag exportName 2 10 0 = some ⟨40, 0, [.mark 0, .restore 0]⟩ := by decide +kernel",
        "",
        "end Dewdrop.EnumWitness",
        "#audit_dewdrop_proofs Dewdrop.EnumWitness",
    ])
    witness = work / "EnumWitness.lean"
    witness.write_text("\n".join(lines) + "\n", encoding="utf-8")
    subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", witness],
        cwd=ROOT / "proofs",
        check=True,
    )
    print(f"enum-match.dew: kernel-certified {len(wasm)} emitted bytes and {len(mutations) + 1} rejections", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-enum-") as directory:
        check(args.compiler.resolve(), Path(directory))


if __name__ == "__main__":
    main()
