-- Corpus 35: MetaM / TacticM Custom Automation (`synthInstance`, `try`/`catch`, `isProp`, `isDefEq`, `#check_failure`, `#guard_msgs`)

class CorpDefault (α : Type) where
  dval : α

instance : CorpDefault Nat where
  dval := 99

instance : CorpDefault Bool where
  dval := Bool.true

macro "corp_auto_close" : tactic => `(tactic| first | rfl | assumption | tauto)

elab "corp_synth_goal" : tactic => do
  let g ← getMainTarget
  let inst ← synthInstance g
  let inst2 ← instantiateMVars inst
  try throwError "probe" catch _ => closeMainGoal inst2

elab "corp_prop_dispatch" : tactic => do
  let g ← getMainTarget
  if ← isProp g then
    try throwError "try fallback" catch _ => evalTactic (← `(tactic| first | rfl | tauto))
  else
    throwError "not a Prop"

theorem meta_default_nat : CorpDefault Nat := by
  corp_synth_goal

theorem meta_default_bool : CorpDefault Bool := by
  corp_synth_goal

theorem meta_prop_rfl (n : Nat) : n = n := by
  corp_prop_dispatch

theorem meta_prop_peirce (P Q : Prop) : ((P → Q) → P) → P := by
  corp_prop_dispatch

theorem macro_auto_and (P Q : Prop) : (P ∧ Q) → (Q ∧ P) := by
  corp_auto_close

#check_failure (Nat.succ Bool.false)
#guard_msgs in #check CorpDefault
#guard_msgs in #guard Nat.add 20 22 == 42
