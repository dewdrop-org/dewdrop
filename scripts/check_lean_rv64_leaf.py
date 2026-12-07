#!/usr/bin/env python3
"""Verify RV64 ELF leaf code against canonical freestanding Dew scalar source."""

import argparse
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def _find_repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "proofs").is_dir() and (parent / "scripts").is_dir():
            return parent
    return here.parents[1]


ROOT = _find_repo_root()
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from check_lean_tape import lean_bytes as lean_byte_array  # noqa: E402
from lean_native_elf import EM_RISCV, Symbol, extract_object, lean_bytes  # noqa: E402


DECLARATION = re.compile(r"export fn ([A-Za-z_][A-Za-z0-9_]*)\(([^)]*)\) -> (U32|Bool) \{ (.*) \}")
WORD_LITERAL = re.compile(r"\b([0-9]+)u32\b")
ARITHMETIC = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul"}
COMPARISON = {
    ast.Eq: "eq",
    ast.NotEq: "ne",
    ast.Lt: "lt",
    ast.LtE: "le",
    ast.Gt: "gt",
    ast.GtE: "ge",
}


def candidate_expression(expr: ast.expr, params: list[str], result: str) -> str:
    if result == "U32":
        if isinstance(expr, ast.Name) and expr.id in params:
            return f"(.arg ⟨{params.index(expr.id)}, by decide⟩)"
        if isinstance(expr, ast.Constant) and type(expr.value) is int and 0 <= expr.value < 2**32:
            return f"(.literal {expr.value})"
        if isinstance(expr, ast.BinOp) and (op := ARITHMETIC.get(type(expr.op))):
            lhs = candidate_expression(expr.left, params, "U32")
            rhs = candidate_expression(expr.right, params, "U32")
            return f"(.binary .{op} {lhs} {rhs})"
    else:
        if isinstance(expr, ast.Name) and expr.id in {"true", "false"}:
            return f"(.truth {expr.id})"
        if isinstance(expr, ast.Compare) and len(expr.ops) == 1 and (op := COMPARISON.get(type(expr.ops[0]))):
            lhs = candidate_expression(expr.left, params, "U32")
            rhs = candidate_expression(expr.comparators[0], params, "U32")
            return f"(.compare .{op} {lhs} {rhs})"
    raise ValueError("expected a supported leaf expression over U32 parameters")


def candidate_declarations(source: bytes) -> dict[str, str]:
    """Propose typed terms. Lean compares their complete spelling to the original bytes."""
    lines = source.decode("ascii").splitlines()
    if not lines or lines[0] != "freestanding;":
        raise ValueError("expected a canonical freestanding Dew source file")
    declarations = {}
    for line in lines[1:]:
        match = DECLARATION.fullmatch(line)
        if match is None:
            raise ValueError(f"unsupported declaration spelling: {line}")
        name, parameters, result, expression = match.groups()
        arity = len(parameters.split(", ")) if parameters else 0
        params = (["n", "d"] + [f"proof_arg{i}" for i in range(6)])[:arity]
        if arity > 8 or parameters != ", ".join(f"{param}: U32" for param in params):
            raise ValueError(f"unsupported parameters in {name}")
        if name in declarations:
            raise ValueError(f"duplicate declaration {name}")
        try:
            parsed = ast.parse(WORD_LITERAL.sub(r"\1", expression), mode="eval").body
            term = candidate_expression(parsed, params, result)
        except SyntaxError as error:
            raise ValueError(f"unsupported expression spelling in {name}") from error
        ty = "u32" if result == "U32" else "bool"
        declarations[name] = f"⟨.named {json.dumps(name)} (by decide), ⟨{arity}, by decide⟩, .{ty}, {term}⟩"
    return declarations


def leaf_witness(index: int, declaration_index: int, code: bytes) -> str:
    return f"""private theorem declaration{index}Exact :
    declarationByName symbol{index}.name = some declaration{declaration_index} := rfl

private def body{index} : List UInt8 := {lean_bytes(code)}

private theorem exactBytes{index} : symbolBytes textBytes symbol{index} = body{index} :=
  by decide +kernel

private theorem leaf{index}Accepted :
    RV64Translation.accepts declaration{declaration_index} body{index} = true :=
  by decide +kernel

private def checked{index} : CheckedLeaf :=
  ⟨symbol{index}, declaration{declaration_index}, declaration{index}Exact,
    by simp [symbols], by rw [exactBytes{index}]; exact leaf{index}Accepted⟩
"""


def witness(source: bytes, object_data: bytes, text: bytes, exports: list[Symbol]) -> str:
    candidates = candidate_declarations(source)
    declarations = "\n".join(
        f"private def declaration{i} : Declaration := {term}" for i, term in enumerate(candidates.values())
    )
    declaration_indices = {name: i for i, name in enumerate(candidates)}
    declaration_names = ", ".join(f"declaration{i}" for i in range(len(candidates)))
    if set(candidates) != {symbol.name for symbol in exports}:
        raise ValueError("source declaration names differ from ELF export names")
    symbol_defs = "\n".join(
        f"private def symbol{i} : Symbol := ⟨{json.dumps(symbol.name)}, {symbol.offset}, {symbol.size}⟩"
        for i, symbol in enumerate(exports)
    )
    symbol_names = ", ".join(f"symbol{i}" for i in range(len(exports)))
    leaves = "\n".join(
        leaf_witness(i, declaration_indices[symbol.name], text[symbol.offset : symbol.offset + symbol.size])
        for i, symbol in enumerate(exports)
    )
    checked_names = ", ".join(f"checked{i}" for i in range(len(exports)))
    return f"""import Dewdrop.AxiomAudit
import Dewdrop.ELFText
import Dewdrop.ScalarParse
import Dewdrop.RV64Translation

namespace Dewdrop.RV64LeafWitness

open ScalarSourceText RV64Translation

set_option maxRecDepth 8192
set_option maxHeartbeats 3000000

private def sourceBytes : ByteArray := {lean_byte_array(source)}
private def fileBytes : List UInt8 := {lean_bytes(object_data)}
private def textBytes : List UInt8 := {lean_bytes(text)}

{symbol_defs}
private def symbols : List Symbol := [{symbol_names}]
private def symbolTriples : List (String × Nat × Nat) :=
  symbols.map fun symbol => (symbol.name, symbol.offset, symbol.size)

{declarations}
private def declarations : List Declaration := [{declaration_names}]

private theorem exactSourceBytes :
    (ScalarParse.freestandingPrefix ++ renderModule declarations).toUTF8 = sourceBytes := by
  rfl

theorem exactSource :
    ∃ text, ModuleSpells declarations text ∧
      (ScalarParse.freestandingPrefix ++ text).toUTF8 = sourceBytes ∧
      (exportNames declarations).Nodup :=
  ⟨renderModule declarations, renderModule_spells declarations, exactSourceBytes, by decide +kernel⟩

theorem exactObject :
    ELFText.extractSummary .riscv64 fileBytes = some (textBytes, symbolTriples) := by decide +kernel

theorem sameExports : (exportNames declarations).Perm (symbols.map Symbol.name) := by decide +kernel

private def declarationByName (name : String) : Option Declaration :=
  declarations.find? (fun declaration => declaration.name.spelling == name)

private structure CheckedLeaf where
  symbol : Symbol
  declaration : Declaration
  fromSource : declarationByName symbol.name = some declaration
  fromObject : symbol ∈ symbols
  accepted : RV64Translation.accepts declaration (symbolBytes textBytes symbol) = true

{leaves}
private def checkedLeaves : List CheckedLeaf := [{checked_names}]

private theorem checkedAllSymbols : checkedLeaves.map CheckedLeaf.symbol = symbols := rfl

theorem everySymbolReturns (symbol : Symbol) (present : symbol ∈ symbols) :
    ∃ declaration, declaration ∈ declarations ∧ declaration.name.spelling = symbol.name ∧
    ∃ textOffset,
      textOffset + symbol.offset + symbol.size ≤ fileBytes.length ∧
      let slice := (fileBytes.drop (textOffset + symbol.offset)).take symbol.size
      ∀ (initial : State),
        canonicalArgs declaration.arity.val initial →
        (usesFrame declaration.arity.val slice = true → aligned8 (readReg initial.regs 2#5)) →
        aligned4 (readReg initial.regs 1#5) →
        runReturning initial slice =
          (RV64Translation.observeSource declaration initial).map
            (fun value => ⟨readReg initial.regs 1#5, readReg initial.regs 2#5, value⟩) ∧
        ∃ final, runFunctionState initial slice = some final ∧
          (∀ r : Reg, preservedReg r = true →
            readReg final.regs r = readReg initial.regs r) ∧
          (usesFrame declaration.arity.val slice = false → final.mem = initial.mem) ∧
          (frameDepth declaration.arity.val slice ≤ (readReg initial.regs 2#5).toNat →
            ∀ addr : UInt64,
              addr.toNat < (readReg initial.regs 2#5).toNat - frameDepth declaration.arity.val slice ∨
              (readReg initial.regs 2#5).toNat ≤ addr.toNat →
              final.mem addr = initial.mem addr) := by
  rw [← checkedAllSymbols] at present
  obtain ⟨leaf, _, rfl⟩ := List.mem_map.mp present
  have sourceMember : leaf.declaration ∈ declarations :=
    List.mem_of_find?_eq_some leaf.fromSource
  have sourceName : leaf.declaration.name.spelling = leaf.symbol.name :=
    beq_iff_eq.mp (List.find?_some
      (p := fun (declaration : Declaration) => declaration.name.spelling == leaf.symbol.name)
      leaf.fromSource)
  have listed : (leaf.symbol.name, leaf.symbol.offset, leaf.symbol.size) ∈ symbolTriples :=
    List.mem_map.mpr ⟨leaf.symbol, leaf.fromObject, rfl⟩
  obtain ⟨offset, _, _, _, _, _, each⟩ := ELFText.extractSummary_substrings exactObject
  obtain ⟨_, fits, bytes⟩ := each _ _ _ listed
  refine ⟨leaf.declaration, sourceMember, sourceName, offset, fits, ?_⟩
  dsimp only
  intro initial canonical spOk raAligned
  have acc : RV64Translation.accepts leaf.declaration
      ((fileBytes.drop (offset + leaf.symbol.offset)).take leaf.symbol.size) = true := by
    rw [← bytes]
    exact leaf.accepted
  refine ⟨RV64Translation.accepts_returning_sound acc initial canonical spOk raAligned, ?_⟩
  obtain ⟨final, hState, _, hPres, hFrameless, hOutside⟩ :=
    RV64Translation.accepts_state_sound acc initial canonical spOk
  exact ⟨final, hState, hPres, hFrameless, hOutside⟩

end Dewdrop.RV64LeafWitness

#audit_dewdrop_proofs Dewdrop.RV64LeafWitness
"""


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Use one export per line with parameters n, d, proof_arg0 through proof_arg5. "
        "Expressions may use U32 arithmetic (+, -, *), unsigned comparisons (==, !=, <, <=, >, >=), "
        "and Bool or U32 literals. Parenthesize infix operands and use a trailing newline.",
    )
    parser.add_argument("source", type=Path, help="canonical freestanding Dew source")
    parser.add_argument("--object", type=Path, help="validate an existing object instead of compiling")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()

    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    try:
        source = args.source.read_bytes()
        with tempfile.TemporaryDirectory(dir=build, prefix="lean-rv64-leaf-") as directory:
            stage = Path(directory)
            if args.object is not None:
                object_data = args.object.read_bytes()
            else:
                staged_source = stage / args.source.name
                staged_source.write_bytes(source)
                object_data = subprocess.check_output(
                    [args.compiler.resolve(), "--target", "riscv64", "--os", "linux", staged_source],
                    cwd=ROOT,
                )
            text, exports = extract_object(object_data, EM_RISCV)
            if not exports:
                raise ValueError("expected at least one leaf export")
            proof = stage / "RV64LeafWitness.lean"
            proof.write_text(witness(source, object_data, text, exports), encoding="utf-8")
            checked = subprocess.run(
                ["lake", "env", "lean", "-DwarningAsError=true", proof],
                cwd=ROOT / "proofs",
            )
            if checked.returncode != 0:
                parser.exit(1, "Lean could not certify the supplied source and RV64 object.\n")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")

    print(f"Lean verified {len(exports)} RV64 leaf exports: {', '.join(symbol.name for symbol in exports)}")


if __name__ == "__main__":
    main()
