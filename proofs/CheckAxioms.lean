import Dewdrop
import Dewdrop.AxiomAudit

open Lean Elab Command in
run_cmd do
  let imports := (← getEnv).allImportedModuleNames
  for file in ← System.FilePath.readDir "Dewdrop" do
    if file.path.extension == some "lean" then
      let module := Name.str `Dewdrop (file.fileName.dropEnd 5).toString
      unless imports.contains module do
        throwError "Proof module {module} is missing from the Dewdrop import tree"

#audit_dewdrop_proofs Dewdrop
