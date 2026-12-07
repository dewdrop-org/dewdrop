import Lean

open Lean Elab Command

/-- Check the transitive dependencies of all public theorems in the selected
namespace. Also reject an explicitly declared axiom in that namespace. -/
elab "#audit_dewdrop_proofs " ns:ident : command => do
  let scope := ns.getId
  let foundational := [``propext, ``Classical.choice, ``Quot.sound]
  let mut checked : Nat := 0
  for (name, info) in (← getEnv).constants.toList do
    if scope.isPrefixOf name then
      if let .axiomInfo _ := info then throwError "Unexpected axiom {name}"
      if info.isTheorem then
        for axiomName in ← collectAxioms name do
          unless foundational.contains axiomName do
            throwError "{name} depends on an unexpected axiom: {axiomName}"
        checked := checked + 1
  if checked == 0 then throwError "No theorem declarations found in {scope}"
  logInfo m!"Checked axiom dependencies of {checked} {scope} theorem declarations"
