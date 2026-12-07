import Dewdrop.Artifact

/-! Executable candidate producer for `scripts/check_lean_wasm.py`.
    Its output is untrusted. The gate checks its source spelling and Wasm
    bytes in a separate kernel proof. -/

open Dewdrop Dewdrop.ScalarSource Dewdrop.ScalarSourceText

private def arithmeticConstructor : Arithmetic → String
  | .add => ".add"
  | .sub => ".sub"
  | .mul => ".mul"

private def comparisonConstructor : Comparison → String
  | .eq => ".eq"
  | .ne => ".ne"
  | .lt => ".lt"
  | .le => ".le"
  | .gt => ".gt"
  | .ge => ".ge"

private def printExpression : Expr arity ty → String
  | .arg index => s!"(.arg ⟨{index.val}, by decide⟩)"
  | .literal word => s!"(.literal {word.toNat})"
  | .truth value => s!"(.truth {value})"
  | .binary op lhs rhs =>
    s!"(.binary {arithmeticConstructor op} {printExpression lhs} {printExpression rhs})"
  | .divide lhs rhs => s!"(.divide {printExpression lhs} {printExpression rhs})"
  | .compare op lhs rhs =>
    s!"(.compare {comparisonConstructor op} {printExpression lhs} {printExpression rhs})"
  | .ite condition yes no =>
    s!"(.ite {printExpression condition} {printExpression yes} {printExpression no})"

private def printName : ExportName → String
  | .quotient => ".quotient"
  | .unsignedLt => ".unsignedLt"
  | .divide => ".divide"
  | .numbered number => s!"(.numbered {number})"
  | .named name _ => s!"(.named {reprStr name} (by decide +kernel))"

private def printDeclaration (decl : Declaration) : String :=
  let result := match decl.result with | .u32 => ".u32" | .bool => ".bool"
  s!"⟨{printName decl.name}, ⟨{decl.arity.val}, by decide⟩, {result}, {printExpression decl.body}⟩"

private def printDeclarations (decls : List Declaration) : String :=
  "[" ++ String.intercalate ", " (decls.map printDeclaration) ++ "]"

private def printCandidate (profile : String) (matchesWasm : List Declaration → Bool) :
    Option (List Declaration) → String
  | none => "unsupported"
  | some decls =>
    if matchesWasm decls then profile ++ " " ++ printDeclarations decls else "mismatch"

private def candidate (source wasm : ByteArray) : String :=
  match Artifact.profile wasm with
  | none => "unsupported"
  | some profile =>
    match profile with
    | .free =>
      printCandidate "free" (MultiArtifact.checkFreeDeclarations wasm) (ScalarParse.parseFreestanding source)
    | .checked | .division =>
      if profile = .division ∧ CheckedArtifact.accepts source wasm = true then "division"
      else
        printCandidate "checked" (MultiArtifact.checkCheckedDeclarations wasm) (ScalarParse.parseModule source)

def main : List String → IO Unit
  | [] => pure ()
  | sourcePath :: wasmPath :: rest => do
    let source ← IO.FS.readBinFile sourcePath
    let wasm ← IO.FS.readBinFile wasmPath
    IO.println (candidate source wasm)
    main rest
  | _ => throw (IO.userError "expected source and Wasm path pairs")
