"""Certify named U32 record operations against production checked Wasm."""

import argparse
import ast
import json
from pathlib import Path
import re
import subprocess
import tempfile

from check_lean_wasm import byte_array, compile_source, replace_once


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/proofs/record-update.dew"
IDENTIFIER = r"([A-Za-z_][A-Za-z_0-9]*)"
WORD = re.compile(r"\b([0-9]+)u32\b")
OPERATIONS = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul"}


def quote(value):
    return json.dumps(value)


def expression(source, arguments, fields, scalars, records):
    def term(node):
        if isinstance(node, ast.Name):
            if node.id in scalars:
                return f".bound ⟨{scalars.index(node.id)}, by decide⟩"
            if node.id in arguments:
                return f".arg ⟨{arguments.index(node.id)}, by decide⟩"
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.value.id in records and node.attr in fields:
                return f".project ⟨{records.index(node.value.id)}, by decide⟩ ⟨{fields.index(node.attr)}, by decide⟩"
        if isinstance(node, ast.Constant) and type(node.value) is int and 0 <= node.value < 2**32:
            return f".literal {node.value}"
        if isinstance(node, ast.BinOp) and (op := OPERATIONS.get(type(node.op))):
            return f".binary .{op} ({term(node.left)}) ({term(node.right)})"
        raise ValueError(f"unsupported record expression {source!r}")

    try:
        return term(ast.parse(WORD.sub(r"\1", source), mode="eval").body)
    except SyntaxError as error:
        raise ValueError(f"unsupported record expression {source!r}") from error


def body_term(lines, schema, fields, args, scalars=None, records=None):
    if not lines:
        raise ValueError("a record function needs a final expression")
    scalars = scalars or []
    records = records or []
    line, *rest = lines

    def expr(text):
        return expression(text, args, fields, scalars, records)

    def follows(new_scalars=scalars, new_records=records):
        return body_term(rest, schema, fields, args, new_scalars, new_records)

    if not rest:
        return f".ret ({expr(line)})"
    constructor = re.fullmatch(rf"(let|var) {IDENTIFIER} = {schema}::\{{ (.*); \}};", line)
    if constructor:
        binding, name, members = constructor.groups()
        initializers = []
        for member in members.split("; "):
            key, separator, value = member.partition(": ")
            if not separator or key not in fields:
                raise ValueError(f"unknown initializer {member!r}")
            initializers.append(f"(⟨{fields.index(key)}, by decide⟩, {expr(value)})")
        writable = "true" if binding == "var" else "false"
        entries = ", ".join(initializers)
        return f".construct {quote(name)} {writable} [{entries}]\n    ({follows(new_records=[name, *records])})"
    if binding := re.fullmatch(rf"let {IDENTIFIER} = (.*);", line):
        name, value = binding.groups()
        return f".bind {quote(name)} ({expr(value)})\n    ({follows(new_scalars=[name, *scalars])})"
    if assignment := re.fullmatch(rf"{IDENTIFIER}\.{IDENTIFIER} = (.*);", line):
        record, field, value = assignment.groups()
        if record in records and field in fields:
            return (f".assign ⟨{records.index(record)}, by decide⟩ ⟨{fields.index(field)}, by decide⟩ "
                    f"({expr(value)})\n    ({follows()})")
    raise ValueError(f"unsupported record statement {line!r}")


def candidate_terms(source):
    """Propose typed terms; the kernel checks their exact source spelling."""
    lines = iter(source.decode("ascii").splitlines())
    header = re.fullmatch(rf"struct {IDENTIFIER} \{{", next(lines, ""))
    if not header:
        raise ValueError("expected a named U32 record declaration")
    schema = header[1]
    fields = []
    field_terms = []
    for line in lines:
        if line == "}":
            break
        field = re.fullmatch(rf"    (mut )?{IDENTIFIER}: U32;", line)
        if not field:
            raise ValueError(f"unsupported field declaration {line!r}")
        mutable, name = field.groups()
        fields.append(name)
        field_terms.append(f"⟨{quote(name)}, {'true' if mutable else 'false'}⟩")
    definitions = [f"private def schema : RecordSource.Schema := ⟨{quote(schema)}, [{', '.join(field_terms)}]⟩"]
    names = []
    for line in lines:
        header = re.fullmatch(rf"export fn {IDENTIFIER}\((.*)\) -> U32 \{{", line)
        if not header:
            raise ValueError(f"unsupported declaration {line!r}")
        name, params = header.groups()
        args = []
        for param in params.split(", ") if params else []:
            match = re.fullmatch(rf"{IDENTIFIER}: U32", param)
            if not match:
                raise ValueError(f"unsupported argument {param!r}")
            args.append(match[1])
        contents = []
        for item in lines:
            if item == "}":
                break
            if not item.startswith("    "):
                raise ValueError(f"expected an indented record statement: {item!r}")
            contents.append(item[4:])
        else:
            raise ValueError(f"unterminated function {name}")
        index = len(names)
        names.append(name)
        body = body_term(contents, schema, fields, args)
        definitions.append(f"private def body{index} : RecordSource.Body {len(args)} {len(fields)} 0 0 :=\n  {body}")
        definitions.append(f"private def fn{index} : RecordSource.Function schema :=\n"
                           f"  ⟨.named {quote(name)} (by decide), ⟨{len(args)}, by decide⟩, body{index}⟩")
    if not names:
        raise ValueError("expected at least one record export")
    functions = ", ".join(f"fn{i}" for i in range(len(names)))
    definitions.append(f"private def program : RecordSource.Module := ⟨schema, [{functions}]⟩")
    return "\n\n".join(definitions), names


def witness(source, wasm, candidate, accepted):
    wasm_result = "true" if accepted else "false"
    if accepted:
        result = """theorem certified :
    (∃ text, RecordSource.ModuleSpells program text ∧ sourceBytes.data.toList = text.toUTF8.data.toList) ∧
    ∀ position (fn : RecordSource.Function program.schema), program.functions[position]? = some fn →
      ∀ (args : ScalarSource.Env fn.arity.val) (scratchTop : Nat), scratchTop < 256 →
        RecordArtifact.invoke wasmBytes program position args.toList scratchTop =
          some ⟨RecordSource.eval fn args, scratchTop⟩ :=
  RecordArtifact.checkPair_sound (Bool.and_eq_true_iff.mpr ⟨sourceChecked, wasmChecked⟩)

theorem certifiedScratch (position : Nat) (fn : RecordSource.Function program.schema)
    (selected : program.functions[position]? = some fn) (args : ScalarSource.Env fn.arity.val)
    (hook : ScratchRestore.ReleaseHook) (before : ScratchRestore.State) (context : ScratchRestore.Address) :
    let run := RecordScratch.invoke wasmBytes program position args.toList hook before context
    (∀ room : before.top.toNat < 256,
      (before.slots (RecordScratch.localSlot before room)).extent = 0 →
      ¬ RecordScratch.exhausted (before.slots (RecordScratch.localSlot before room)) →
      ∃ after, run = some (.returned (RecordSource.eval fn args) after) ∧ RecordScratch.Restored before after) ∧
    (before.top.toNat = 256 → run = some (.trapped 7 before)) ∧
    (∀ room : before.top.toNat < 256,
      RecordScratch.exhausted (before.slots (RecordScratch.localSlot before room)) →
      run = some (.trapped 0 before)) :=
  ⟨RecordScratch.checked_returns wasmChecked position fn selected args hook before context,
    RecordScratch.checked_full wasmChecked position fn selected args hook before context,
    RecordScratch.checked_exhausted wasmChecked position fn selected args hook before context⟩"""
    else:
        result = """theorem envelopeMatched : (RecordArtifact.extract wasmBytes program).isSome = true :=
  by decide +kernel

theorem rejected : RecordArtifact.checkPair sourceBytes wasmBytes program = false :=
  by simp [RecordArtifact.checkPair, sourceChecked, wasmChecked]"""
    return f"""import Dewdrop.RecordScratch
import Dewdrop.AxiomAudit

namespace Dewdrop.RecordWitness

set_option maxRecDepth 8192
set_option maxHeartbeats 3000000

private def sourceBytes : ByteArray := {byte_array(source)}
private def wasmBytes : ByteArray := {byte_array(wasm)}

{candidate}

private theorem sourceChecked : RecordSource.checkModule sourceBytes.data.toList program = true :=
  by decide +kernel

private theorem wasmChecked : RecordArtifact.checkWasm wasmBytes program = {wasm_result} :=
  by decide +kernel

{result}

/-- Bind the kernel-checked literals to the input files supplied to this run. -/
def validateFiles (sourcePath wasmPath : String) : IO Unit := do
  let source ← IO.FS.readBinFile sourcePath
  let wasm ← IO.FS.readBinFile wasmPath
  unless source.data == sourceBytes.data && wasm.data == wasmBytes.data do
    throw (IO.userError "input bytes differ from the kernel witness")

end Dewdrop.RecordWitness

#audit_dewdrop_proofs Dewdrop.RecordArtifact
#audit_dewdrop_proofs Dewdrop.RecordWasm
#audit_dewdrop_proofs Dewdrop.RecordScratch
#audit_dewdrop_proofs Dewdrop.RecordWitness

def main : List String → IO Unit
  | [source, wasm] => Dewdrop.RecordWitness.validateFiles source wasm
  | _ => throw (IO.userError "expected source and Wasm paths")
"""


def check(source_path, wasm_path, proof, accepted=True):
    source = source_path.read_bytes()
    wasm = wasm_path.read_bytes()
    candidate, names = candidate_terms(source)
    proof.write_text(witness(source, wasm, candidate, accepted), encoding="utf-8")
    subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", "--run", proof, source_path, wasm_path],
        cwd=ROOT / "proofs", check=True,
    )
    if accepted:
        print(f"Lean verified {len(names)} checked record exports: {', '.join(names)}", flush=True)
    else:
        print("Lean proved the mismatched record source and Wasm were rejected", flush=True)


def emit(compiler, source, artifact):
    artifact.write_bytes(compile_source(compiler, source))
    return artifact


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="canonical record source; default runs the fixture and rejection checks")
    parser.add_argument("--wasm", type=Path, help="existing Wasm object for --source")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    if args.wasm and not args.source:
        parser.error("--wasm requires --source")
    source = args.source.resolve() if args.source else FIXTURE
    compiler = args.compiler.resolve()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=build, prefix="lean-records-") as directory:
            stage = Path(directory)
            wasm = args.wasm.resolve() if args.wasm else emit(compiler, source, stage / "record.wasm")
            check(source, wasm, stage / "RecordWitness.lean")
            if args.source is None:
                changed = stage / "record-changed.dew"
                changed.write_bytes(replace_once(source.read_bytes(), b"pair.left * pair.right", b"pair.left * pair.left"))
                changed_wasm = emit(compiler, changed, stage / "changed.wasm")
                if changed_wasm.read_bytes() == wasm.read_bytes():
                    raise ValueError("the changed source emitted identical Wasm bytes")
                check(changed, changed_wasm, stage / "ChangedWitness.lean")
                check(source, changed_wasm, stage / "ChangedWasmWitness.lean", accepted=False)
                check(changed, wasm, stage / "ChangedSourceWitness.lean", accepted=False)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
