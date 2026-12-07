import Dewdrop.ScopeFacts

namespace Dewdrop.RelationLowering

open Dewdrop.Relation Dewdrop.ScopeFacts

/-!
The relation path in `lower_operation` folds two nonconstant integer operands
to a Bool literal when `relation_test` returns 1 or 2. This file follows that
literal into two consumers: the local opcode-22 to opcode-23 rewrite in
`prune_folded_branches`, and the removal or opcode-56 trap in `emit_guard_panic`.
The Bool comparison itself is pure and reads values already available in the
SSA interpretation from `ScopeFacts`.

The branch model covers the choice of successor and its observable result. It
abstracts predecessor counts, dead-row cleanup, phi rewrites, and emitter
behavior. Guard instruction execution abstracts the dynamic inverse opcode
as Boolean negation. Neither model interprets unrelated folds in
`lower_operation` or proves when row and scope invariants hold in production.
-/

def integerType (ty : Nat) : Prop :=
  (1 ≤ ty ∧ ty ≤ 4) ∨ ty = 6 ∨ (11 ≤ ty ∧ ty ≤ 15) ∨ ty = 18 ∨ ty = 19

instance (ty : Nat) : Decidable (integerType ty) :=
  inferInstanceAs (Decidable ((1 ≤ ty ∧ ty ≤ 4) ∨ ty = 6 ∨
    (11 ≤ ty ∧ ty ≤ 15) ∨ ty = 18 ∨ ty = 19))

/-- The relation-specific gate in `lower_operation`. Its operator is already
    a source comparison, so an unknown result leaves this fold inapplicable. -/
def lowerRelation (tape : Tape) (head : Nat) (test : Test) : Result :=
  if word tape 6 &&& 1048576 ≠ 0 ∧ word tape test.left ≠ 0 ∧
      word tape test.right ≠ 0 ∧ integerType (word tape (test.left + 6)) then
    relationAt tape head test.left test.right test.op
  else .unknown

theorem lowerRelation_sound {tape : Tape} {values : Values} {head : Nat} {test : Test}
    (aliases : AliasesSound tape values) (reachable : AtScope tape values head)
    (valid : test.Valid tape) :
    (lowerRelation tape head test).Sound (test.op.holdsOn (values test.left) (values test.right)) := by
  unfold lowerRelation
  split
  · exact relationAt_sound test.op aliases reachable valid.1 valid.2
  · trivial

/-- The Bool constant node contains `proof - 1` in its first data word. -/
def boolLiteral : Result → Option Nat
  | .unknown => none
  | .provenFalse => some 0
  | .provenTrue => some 1

def evalComparison (values : Values) (test : Test) : Bool :=
  test.op.holds (intOrder (values test.left) (values test.right))

def readComparisonBool (tape : Tape) (values : Values) (row : Nat) : Bool :=
  ((decodeTest tape (unalias tape row)).map (evalComparison values)).getD false

private theorem boolLiteral_matches {values : Values} {test : Test} {result : Result}
    (sound : result.Sound (test.op.holdsOn (values test.left) (values test.right)))
    {bits : Nat} (literal : boolLiteral result = some bits) :
    decide (bits ≠ 0) = evalComparison values test := by
  have agrees := test.op.holds_intOrder (values test.left) (values test.right)
  cases result with
  | unknown => cases literal
  | provenFalse =>
    cases literal
    have isFalse : evalComparison values test = false :=
      Bool.eq_false_iff.mpr (fun result => sound (agrees.mp result))
    simp [isFalse]
  | provenTrue =>
    cases literal
    have isTrue : evalComparison values test = true := agrees.mpr sound
    simp [isTrue]

inductive Outcome (α : Type) where
  | returned (value : α)
  | trapped (reason : Nat)
  | diverged

/-- The four words of a branch/edge row used for choosing a successor. -/
structure Transfer where
  opcode : Nat
  input : Nat
  offset2 : Nat
  offset6 : Nat

def readTransfer (tape : Tape) (row : Nat) : Transfer :=
  ⟨word tape row, word tape (row + 1), word tape (row + 2), word tape (row + 6)⟩

structure DirectBranch (tape : Tape) (row : Nat) (test : Test) : Prop where
  valid : ValidRow tape row
  opcode : word tape row = 22
  condition : DirectComparison tape (word tape (row + 1)) test

def Transfer.successor (transfer : Transfer) (readBool : Nat → Bool) : Option Nat :=
  if transfer.opcode = 22 then
    some (if readBool transfer.input then transfer.offset2 else transfer.offset6)
  else if transfer.opcode = 23 then some transfer.offset2
  else none

def Transfer.run (transfer : Transfer) (readBool : Nat → Bool) (runBlock : Nat → Outcome α) :
    Option (Outcome α) :=
  (transfer.successor readBool).map runBlock

/-- A literal supplied here is the new opcode-0 Bool row that would meet the
    constant test in `prune_folded_branches`. These are its four branch writes. -/
def Transfer.prune (transfer : Transfer) (literal : Option Nat) : Transfer :=
  if transfer.opcode = 22 then
    match literal with
    | none => transfer
    | some bits => ⟨23, 0, if bits ≠ 0 then transfer.offset2 else transfer.offset6, 0⟩
  else transfer

/-- Equality is at successor execution, so reaching a trap block is preserved
    along with returns and divergence of the selected successor. -/
theorem prune_relation_branch_preserves {tape : Tape} {values : Values} {head row : Nat}
    {test : Test} (aliases : AliasesSound tape values) (reachable : AtScope tape values head)
    (branch : DirectBranch tape row test) (runBlock : Nat → Outcome α) :
    let transfer := readTransfer tape row
    let readBool := readComparisonBool tape values
    (transfer.prune (boolLiteral (lowerRelation tape head test))).run readBool runBlock =
      transfer.run readBool runBlock := by
  have sound := lowerRelation_sound aliases reachable branch.condition.inputs
  have readTest : readComparisonBool tape values (word tape (row + 1)) =
      evalComparison values test := by
    simp [readComparisonBool, branch.condition.decoded]
  dsimp only
  cases found : boolLiteral (lowerRelation tape head test) with
  | none => simp [Transfer.prune, readTransfer, branch.opcode]
  | some bits =>
    have literalAgrees := boolLiteral_matches sound found
    simp [Transfer.prune, Transfer.run, Transfer.successor, readTransfer, branch.opcode,
      readTest, ← literalAgrees]

inductive PanicRow where
  | absent
  | guard42
  | trap56 (reason : Nat)

def emitPanicGuard : Option Nat → PanicRow
  | none => .guard42
  | some bits => if bits = 0 then .absent else .trap56 4

def PanicRow.run (row : PanicRow) (condition : Bool) (next : Outcome α) : Outcome α :=
  match row with
  | .absent => next
  | .guard42 => if !condition then next else .trapped 4
  | .trap56 reason => .trapped reason

def runSourceGuard (condition : Bool) (next : Outcome α) : Outcome α :=
  if condition then .trapped 4 else next

theorem lower_relation_guard_preserves {tape : Tape} {values : Values} {head : Nat} {test : Test}
    (aliases : AliasesSound tape values) (reachable : AtScope tape values head)
    (valid : test.Valid tape) (next : Outcome α) :
    (emitPanicGuard (boolLiteral (lowerRelation tape head test))).run
      (evalComparison values test) next =
    runSourceGuard (evalComparison values test) next := by
  have sound := lowerRelation_sound aliases reachable valid
  cases found : boolLiteral (lowerRelation tape head test) with
  | none => cases evalComparison values test <;> simp [emitPanicGuard, PanicRow.run, runSourceGuard]
  | some bits =>
    have literalAgrees := boolLiteral_matches sound found
    by_cases zero : bits = 0
    · subst bits
      simp [emitPanicGuard, PanicRow.run, runSourceGuard, ← literalAgrees]
    · have isTrue : evalComparison values test = true := by simpa [zero] using literalAgrees.symm
      simp [emitPanicGuard, PanicRow.run, runSourceGuard, isTrue, zero]

/-- At the join an emitted guard must agree with the source guard for every
    incoming execution, regardless of which arm it took. The two arms may have
    separate fact rows and further scope extensions. A trap in the guard or
    its continuation is preserved. -/
theorem restored_join_guard_preserves {tape : Tape} {values : Values}
    {saved condition yes no yesEnd noEnd : Nat} {splitTest guardTest : Test}
    (aliases : AliasesSound tape values) (incoming : AtScope tape values saved)
    (direct : DirectComparison tape condition splitTest)
    (yesArm : ComparisonArm tape saved condition true yes)
    (noArm : ComparisonArm tape saved condition false no)
    (yesExtension : ScopeExtension tape yes yesEnd) (noExtension : ScopeExtension tape no noEnd)
    (guardValid : guardTest.Valid tape) (next : Outcome α) :
    let fromYes := restoreWalk tape saved (tape.size + 1) yesEnd
    let fromNo := restoreWalk tape saved (tape.size + 1) noEnd
    let guardAfter := fun head => (emitPanicGuard (boolLiteral (lowerRelation tape head guardTest))).run
      (evalComparison values guardTest) next
    guardAfter fromYes = runSourceGuard (evalComparison values guardTest) next ∧
    guardAfter fromNo = runSourceGuard (evalComparison values guardTest) next := by
  obtain ⟨_, restore⟩ := direct_conditional aliases incoming direct yesArm noArm
    guardValid.1 guardValid.2 guardTest.op
  obtain ⟨yesRestore, noRestore, _⟩ := restore yesEnd noEnd yesExtension noExtension
  dsimp only
  rw [yesRestore, noRestore]
  exact ⟨lower_relation_guard_preserves aliases incoming guardValid next,
    lower_relation_guard_preserves aliases incoming guardValid next⟩

private def exampleTape : Tape := #[
  0, 0, 0, 0, 0, 0, 1048576,
  1, 0, 0, 0, 0, 0, 1,
  1, 1, 0, 0, 0, 0, 1,
  73, 7, 14, 0, 0, 0, 5,
  57, 0, 0, 21, 0, 1, 0,
  22, 21, 42, 0, 0, 0, 49,
  21, 0, 0, 0, 0, 0, 0,
  21, 0, 0, 0, 0, 0, 0,
  57, 0, 0, 21, 0, 0, 0]

private def exampleTest : Test := ⟨.lt, 7, 14⟩

private theorem example_direct : DirectComparison exampleTape 21 exampleTest := by
  refine ⟨⟨by decide, by decide, by decide⟩, rfl, ?_⟩
  exact ⟨⟨by decide, by decide, by decide⟩, ⟨by decide, by decide, by decide⟩⟩

private theorem example_yes : ComparisonArm exampleTape 0 21 true 28 :=
  .recorded ⟨⟨by decide, by decide, by decide⟩, by decide, .inr (.inr (.inl rfl)), rfl, rfl⟩
    ⟨rfl, rfl, rfl⟩

private theorem example_no : ComparisonArm exampleTape 0 21 false 56 :=
  .recorded ⟨⟨by decide, by decide, by decide⟩, by decide, .inr (.inr (.inl rfl)), rfl, rfl⟩
    ⟨rfl, rfl, rfl⟩

private theorem example_aliases (values : Values) : AliasesSound exampleTape values := by
  have fixed : ∀ row, ValidRow exampleTape row →
      followsAlias exampleTape row = false ∧ callHome exampleTape row = row := by
    intro row valid
    obtain ⟨nonzero, aligned, fits⟩ := valid
    change row + 6 < 63 at fits
    have possible : row = 7 ∨ row = 14 ∨ row = 21 ∨ row = 28 ∨ row = 35 ∨
        row = 42 ∨ row = 49 ∨ row = 56 := by omega
    rcases possible with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> decide
  constructor
  · intro row valid follows
    rw [(fixed row valid).1] at follows
    contradiction
  · intro row valid _
    rw [(fixed row valid).2]
    exact ⟨valid, rfl⟩

private def exampleValues (left right : Int) : Values :=
  fun row => if row = 7 then left else right

private def exampleGuard (head : Nat) (values : Values) : Outcome Nat :=
  (emitPanicGuard (boolLiteral (lowerRelation exampleTape head exampleTest))).run
    (evalComparison values exampleTest) (.returned 9)

/-- In this finite tape the two arms contain opposite facts about the same
    pair. At either restored head the later guard still tests the comparison.
    A concrete execution from each arm yields the original trap or return. -/
theorem opposed_edge_facts_keep_join_trap :
    boolLiteral (lowerRelation exampleTape 28 exampleTest) = some 1 ∧
    boolLiteral (lowerRelation exampleTape 56 exampleTest) = some 0 ∧
    boolLiteral (lowerRelation exampleTape 0 exampleTest) = none ∧
    exampleGuard (restoreWalk exampleTape 0 (exampleTape.size + 1) 28) (exampleValues 1 2) =
      .trapped 4 ∧
    exampleGuard (restoreWalk exampleTape 0 (exampleTape.size + 1) 56) (exampleValues 2 1) =
      .returned 9 := by
  have preserve (values : Values) := restored_join_guard_preserves
    (example_aliases values) .entry example_direct example_yes example_no
      .same .same example_direct.inputs (.returned (9 : Nat))
  exact ⟨rfl, rfl, rfl, (preserve (exampleValues 1 2)).1, (preserve (exampleValues 2 1)).2⟩

private def exampleBlock (row : Nat) : Outcome Nat :=
  if row = 42 then .trapped 11 else .returned row

/-- The decoded comparison in the true arm proves the branch to offset 42,
    which traps. Replacing the conditional transfer preserves that trap. -/
theorem folded_branch_keeps_trapping_target :
    ((readTransfer exampleTape 35).prune (boolLiteral (lowerRelation exampleTape 28 exampleTest))).run
      (readComparisonBool exampleTape (exampleValues 1 2)) exampleBlock = some (.trapped 11) := by
  have reached : AtScope exampleTape (exampleValues 1 2) 28 := by
    cases example_yes with
    | recorded step record =>
      apply AtScope.comparison .entry step example_direct record
      change (1 : Int) < 2
      decide
  have branch : DirectBranch exampleTape 35 exampleTest :=
    ⟨⟨by decide, by decide, by decide⟩, rfl, example_direct⟩
  rw [prune_relation_branch_preserves (example_aliases _) reached branch exampleBlock]
  rfl

end Dewdrop.RelationLowering
