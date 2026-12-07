import Dewdrop.Relation

namespace Dewdrop.ScopeFacts

open Dewdrop.Relation

/-!
Model of the scope-head word and packed rows read by `range_scope`,
`assume_integer_range`, `relation_test`, and `restore_scope`. The array is a
snapshot containing the old rows and both arms' rows. The head is supplied
separately, as it changes while the compiler lowers the arms. Row offsets are
natural numbers. Valid seven-word rows make their reads in bounds and avoid
offset wrap for a U32-sized tape.

The reachability judgment below covers directly tested integer comparisons,
with an optional materialized range fact. It uses a common mathematical
integer interpretation for comparison operands. Establishing this
interpretation, preservation of existing rows during lowering, the production
eligibility and flag checks, decomposition of Boolean proof wrappers, and the
other effects of restoration (binding hash buckets) are outside the model.
-/

abbrev Tape := Array UInt32
abbrev Values := Nat → Int

def word (tape : Tape) (offset : Nat) : Nat :=
  (tape[offset]?.getD 0).toNat

def ValidRow (tape : Tape) (row : Nat) : Prop :=
  0 < row ∧ row % 7 = 0 ∧ row + 6 < tape.size

def IsFact (tape : Tape) (row : Nat) : Bool :=
  word tape row == 57 || word tape row == 58

/-- The field that caches the previous fact head, excluding the current row. -/
def previousFact (tape : Tape) (row : Nat) : Nat :=
  word tape (row + if IsFact tape row || word tape row == 52 then 6 else 5)

def rangeScope (tape : Tape) (scope : Nat) : Nat :=
  if scope = 0 then 0
  else if IsFact tape scope then scope
  else previousFact tape scope

/-- A scope extension records the ordinary predecessor and the cached fact
    predecessor in the slot selected by its opcode. A zero cache before the
    first range or nonnull fact satisfies the same invariant. -/
structure ScopeStep (tape : Tape) (parent row : Nat) : Prop where
  valid : ValidRow tape row
  older : parent < row
  kind : word tape row = 2 ∨ word tape row = 52 ∨ word tape row = 57 ∨ word tape row = 58
  link : word tape (row + 4) = parent
  cache : previousFact tape row = rangeScope tape parent

inductive ScopeChain (tape : Tape) : Nat → List Nat → Prop where
  | empty : ScopeChain tape 0 []
  | push {parent row rows} :
      ScopeChain tape parent rows → ScopeStep tape parent row →
      ScopeChain tape row (row :: rows)

/-- Iterate the loop's +6 link. The finite fuel bounds the number of reads in
    Lean. The next theorem shows that valid scope chains reach the zero sentinel
    before this bound can truncate the result. -/
def factWalk (tape : Tape) : Nat → Nat → List Nat
  | 0, _ => []
  | fuel + 1, row =>
    if row = 0 then []
    else row :: factWalk tape fuel (word tape (row + 6))

theorem factWalk_eq_scope_filter {tape : Tape} {head : Nat} {rows : List Nat}
    (chain : ScopeChain tape head rows) {fuel : Nat} (enough : rows.length < fuel) :
    factWalk tape fuel (rangeScope tape head) = rows.filter (IsFact tape) := by
  induction chain generalizing fuel with
  | empty => cases fuel <;> simp [factWalk, rangeScope]
  | @push parent row rows chain step ih =>
    have nonzero : row ≠ 0 := by have := step.older; omega
    cases hfact : IsFact tape row with
    | false =>
      rw [show rangeScope tape row = previousFact tape row by simp [rangeScope, nonzero, hfact],
        step.cache]
      simpa [hfact] using ih (by simpa using Nat.lt_of_succ_lt enough)
    | true =>
      have cache : word tape (row + 6) = rangeScope tape parent := by
        simpa [previousFact, hfact] using step.cache
      cases fuel with
      | zero => simp at enough
      | succ fuel =>
        simp only [List.length_cons, Nat.succ_lt_succ_iff] at enough
        rw [show rangeScope tape row = row by simp [rangeScope, nonzero, hfact]]
        simp [hfact, factWalk, nonzero, cache, ih enough]

private theorem scope_length_le_head {tape : Tape} {head : Nat} {rows : List Nat}
    (chain : ScopeChain tape head rows) : rows.length ≤ head := by
  induction chain with
  | empty => simp
  | push _ step ih => have := step.older; simp only [List.length_cons]; omega

private theorem ScopeChain.head_fits {tape : Tape} {head : Nat} {rows : List Nat}
    (chain : ScopeChain tape head rows) : head < tape.size + 1 := by
  cases chain with
  | empty => simp
  | push _ step => have := step.valid.2.2; omega

def factRows (tape : Tape) (head : Nat) : List Nat :=
  factWalk tape (tape.size + 1) (rangeScope tape head)

theorem factRows_eq_scope_filter {tape : Tape} {head : Nat} {rows : List Nat}
    (chain : ScopeChain tape head rows) :
    factRows tape head = rows.filter (IsFact tape) := by
  apply factWalk_eq_scope_filter chain
  have lengthBound := scope_length_le_head chain
  have headFits := chain.head_fits
  omega

theorem factRows_push {tape : Tape} {parent row : Nat} {rows : List Nat}
    (chain : ScopeChain tape parent rows) (step : ScopeStep tape parent row) :
    factRows tape row =
      if IsFact tape row then row :: factRows tape parent else factRows tape parent := by
  rw [factRows_eq_scope_filter (.push chain step), factRows_eq_scope_filter chain]
  cases h : IsFact tape row <;> simp [h]

/-- `ds_compiler_unalias` iterates aliases 3 and 51 through +1, then may return
    the low 31 bits of a non-vector call's +5 home without iterating again. -/
def followsAlias (tape : Tape) (row : Nat) : Bool :=
  decide (1 < row) && (word tape row == 3 || word tape row == 51)

def aliasWalk (tape : Tape) : Nat → Nat → Nat
  | 0, row => row
  | fuel + 1, row =>
    if followsAlias tape row then aliasWalk tape fuel (word tape (row + 1)) else row

def callHome (tape : Tape) (row : Nat) : Nat :=
  if word tape row = 4 ∧ 2 ^ 31 ≤ word tape (row + 5) ∧
      (word tape (row + 6) < 32 ∨ 48 < word tape (row + 6)) then
    word tape (row + 5) % (2 ^ 31)
  else row

def unalias (tape : Tape) (row : Nat) : Nat :=
  callHome tape (aliasWalk tape (tape.size + 1) row)

/-- Representation and semantics of alias rows for one interpretation of the
    integer values. Type-preserving interpretation of narrow aliases and the
    call-home rewrite is a premise about the tape's values. -/
structure AliasesSound (tape : Tape) (values : Values) : Prop where
  step : ∀ row, ValidRow tape row → followsAlias tape row = true →
    let target := word tape (row + 1)
    ValidRow tape target ∧ target < row ∧ values target = values row
  home : ∀ row, ValidRow tape row → followsAlias tape row = false →
    ValidRow tape (callHome tape row) ∧ values (callHome tape row) = values row

theorem aliasWalk_complete {tape : Tape} {values : Values}
    (aliases : AliasesSound tape values) {fuel row : Nat}
    (valid : ValidRow tape row) (enough : row < fuel) :
    let root := aliasWalk tape fuel row
    ValidRow tape root ∧ followsAlias tape root = false ∧ values root = values row := by
  induction fuel generalizing row with
  | zero => omega
  | succ fuel ih =>
    cases found : followsAlias tape row with
    | false => simp [aliasWalk, found, valid]
    | true =>
      obtain ⟨targetValid, older, equal⟩ := aliases.step row valid found
      have complete := ih targetValid (by omega)
      simpa [aliasWalk, found, equal] using complete

theorem unalias_preserves {tape : Tape} {values : Values}
    (aliases : AliasesSound tape values) {row : Nat} (valid : ValidRow tape row) :
    ValidRow tape (unalias tape row) ∧ values (unalias tape row) = values row := by
  have enough : row < tape.size + 1 := by have := valid.2.2; omega
  obtain ⟨rootValid, terminal, equal⟩ := aliasWalk_complete aliases valid enough
  obtain ⟨homeValid, homeEqual⟩ := aliases.home _ rootValid terminal
  exact ⟨homeValid, homeEqual.trans equal⟩

/-- The comparison subset of `integer_tape_operator`. The 81–90 encodings
    map back to the 70–79 encodings before selecting the operator. -/
def decodeComparison (opcode : Nat) : Option Comparison :=
  if 70 ≤ opcode ∧ opcode ≤ 90 then
    match if 81 ≤ opcode then opcode - 11 else opcode with
    | 70 => some .eq
    | 71 => some .ne
    | 72 | 73 => some .lt
    | 74 | 75 => some .gt
    | 76 | 77 => some .le
    | 78 | 79 => some .ge
    | _ => none
  else none

structure Test where
  op : Comparison
  left : Nat
  right : Nat

def decodeTest (tape : Tape) (row : Nat) : Option Test :=
  (decodeComparison (word tape row)).map
    (fun op => ⟨op, word tape (row + 1), word tape (row + 2)⟩)

def Test.Valid (tape : Tape) (test : Test) : Prop :=
  ValidRow tape test.left ∧ ValidRow tape test.right

/-- The semantics of a taken direct comparison edge, before alias-normalized
    pair matching and independently of the consumer's requested comparison. -/
def Test.Taken (test : Test) (values : Values) (truth : Bool) : Prop :=
  let result := test.op.holdsOn (values test.left) (values test.right)
  if truth then result else ¬ result

theorem Test.split (test : Test) (values : Values) :
    test.Taken values true ∨ test.Taken values false := by
  simpa [Test.Taken] using Classical.em (test.op.holdsOn (values test.left) (values test.right))

structure DirectComparison (tape : Tape) (condition : Nat) (test : Test) : Prop where
  conditionValid : ValidRow tape condition
  decoded : decodeTest tape (unalias tape condition) = some test
  inputs : test.Valid tape

/-- One recorded integer edge on a modeled path. The fact row's +3 operand
    identifies the normalized condition and +5 records the edge's polarity. -/
structure RecordedComparison (tape : Tape) (row condition : Nat) (truth : Bool) : Prop where
  opcode : word tape row = 57
  source : word tape (row + 3) = unalias tape condition
  polarity : word tape (row + 5) = (if truth then 1 else 0)

def rowTruth (tape : Tape) (row : Nat) : Bool :=
  word tape (row + 5) != 0

theorem RecordedComparison.truth_eq {tape : Tape} {row condition : Nat} {truth : Bool}
    (record : RecordedComparison tape row condition truth) : rowTruth tape row = truth := by
  cases truth <;> simp [rowTruth, record.polarity]

/-- A concrete interpretation reaches a scope by taking its comparison edges.
    Bindings, pattern rows and nonnull rows add no integer comparison.
    An unrecorded edge can keep the same scope head. -/
inductive AtScope (tape : Tape) (values : Values) : Nat → Prop where
  | entry : AtScope tape values 0
  | other {parent row} :
      AtScope tape values parent → ScopeStep tape parent row → word tape row ≠ 57 →
      AtScope tape values row
  | comparison {parent row condition truth test} :
      AtScope tape values parent → ScopeStep tape parent row →
      DirectComparison tape condition test → RecordedComparison tape row condition truth →
      test.Taken values truth →
      AtScope tape values row

private def RowHolds (tape : Tape) (values : Values) (row : Nat) : Prop :=
  word tape row = 57 → ∃ test, decodeTest tape (word tape (row + 3)) = some test ∧
    test.Valid tape ∧ test.Taken values (rowTruth tape row)

private theorem AtScope.chain {tape : Tape} {values : Values} {head : Nat}
    (reachable : AtScope tape values head) :
    ∃ rows, ScopeChain tape head rows ∧ ∀ row ∈ rows, RowHolds tape values row := by
  induction reachable with
  | entry => exact ⟨[], .empty, by simp⟩
  | @other parent row _ step notRange ih =>
    obtain ⟨rows, chain, holds⟩ := ih
    refine ⟨row :: rows, .push chain step, ?_⟩
    intro member present
    rcases List.mem_cons.mp present with rfl | old
    · exact fun range => (notRange range).elim
    · exact holds member old
  | @comparison parent row condition truth test _ step direct writes taken ih =>
    obtain ⟨rows, chain, holds⟩ := ih
    refine ⟨row :: rows, .push chain step, ?_⟩
    intro member present
    rcases List.mem_cons.mp present with rfl | old
    · intro _
      exact ⟨test, writes.source.symm ▸ direct.decoded, direct.inputs,
        writes.truth_eq.symm ▸ taken⟩
    · exact holds member old

/-- Project opcode-57 records whose normalized operands match the requested
    pair. When both tests match (the requested operands coincide), the forward
    case wins, exactly as in `relation_test`. -/
def selectFact (tape : Tape) (left right row : Nat) : Option Fact :=
  if word tape row = 57 then
    (decodeTest tape (word tape (row + 3))).bind fun test =>
      let a := unalias tape test.left
      let b := unalias tape test.right
      if a = left ∧ b = right then some ⟨test.op, rowTruth tape row, false⟩
      else if a = right ∧ b = left then some ⟨test.op, rowTruth tape row, true⟩
      else none
  else none

/-- On the condition's own operand pair, a new comparison record comes first
    with the exact edge polarity. The older selected facts retain their order. -/
theorem comparisonFact_prepended {tape : Tape} {parent row condition : Nat}
    {truth : Bool} {test : Test} {rows : List Nat}
    (chain : ScopeChain tape parent rows) (step : ScopeStep tape parent row)
    (direct : DirectComparison tape condition test)
    (record : RecordedComparison tape row condition truth) :
    let select := selectFact tape (unalias tape test.left) (unalias tape test.right)
    (factRows tape row).filterMap select =
      ⟨test.op, truth, false⟩ :: (factRows tape parent).filterMap select := by
  simp [factRows_push chain step, IsFact, selectFact, record.opcode, record.source,
    direct.decoded, record.truth_eq]

private theorem selectFact_sound {tape : Tape} {values : Values} {left right row : Nat}
    (aliases : AliasesSound tape values) (holds : RowHolds tape values row) {fact : Fact}
    (selected : selectFact tape left right row = some fact) :
    fact.holdsOn (values left) (values right) := by
  unfold selectFact at selected
  split at selected
  · rename_i range
    obtain ⟨test, decoded, valid, taken⟩ := holds range
    simp only [decoded, Option.bind_some] at selected
    have leftAlias := (unalias_preserves aliases valid.1).2
    have rightAlias := (unalias_preserves aliases valid.2).2
    split at selected
    · rename_i same
      cases selected
      rw [same.1] at leftAlias
      rw [same.2] at rightAlias
      simpa [Fact.holdsOn, Test.Taken, leftAlias, rightAlias] using taken
    · split at selected
      · rename_i reversed
        cases selected
        rw [reversed.1] at leftAlias
        rw [reversed.2] at rightAlias
        simpa [Fact.holdsOn, Test.Taken, leftAlias, rightAlias] using taken
      · contradiction
  · contradiction

def relationAt (tape : Tape) (head left right : Nat) (op : Comparison) : Result :=
  let lhs := unalias tape left
  let rhs := unalias tape right
  relationTest op ((factRows tape head).filterMap (selectFact tape lhs rhs))

/-- Every modeled execution reaching a scope agrees with any conclusion of
    the packed scope traversal and relation mask scan. -/
theorem relationAt_sound {tape : Tape} {values : Values} {head left right : Nat}
    (op : Comparison) (aliases : AliasesSound tape values)
    (reachable : AtScope tape values head) (validLeft : ValidRow tape left)
    (validRight : ValidRow tape right) :
    (relationAt tape head left right op).Sound (op.holdsOn (values left) (values right)) := by
  obtain ⟨rows, chain, holds⟩ := reachable.chain
  rw [← (unalias_preserves aliases validLeft).2, ← (unalias_preserves aliases validRight).2]
  apply relationTest_sound_on_integers
  intro fact present
  obtain ⟨row, member, selected⟩ := List.mem_filterMap.mp present
  rw [factRows_eq_scope_filter chain] at member
  exact selectFact_sound aliases (holds row (List.mem_filter.mp member).1) selected

/-- Following ordinary +4 links in `restore_scope`. Its final head assignment
    uses the saved offset. A valid extension reaches that offset as well. -/
def restoreWalk (tape : Tape) (saved : Nat) : Nat → Nat → Nat
  | 0, row => row
  | fuel + 1, row =>
    if row = saved ∨ row = 0 then row
    else restoreWalk tape saved fuel (word tape (row + 4))

inductive ScopeExtension (tape : Tape) (saved : Nat) : Nat → Prop where
  | same : ScopeExtension tape saved saved
  | push {parent row} :
      ScopeExtension tape saved parent → ScopeStep tape parent row → ScopeExtension tape saved row

private theorem ScopeExtension.trans {tape : Tape} {saved middle head : Nat}
    (before : ScopeExtension tape saved middle) (after : ScopeExtension tape middle head) :
    ScopeExtension tape saved head := by
  induction after with
  | same => exact before
  | push _ step ih => exact .push ih step

private theorem ScopeExtension.head_fits {tape : Tape} {saved head : Nat}
    (extension : ScopeExtension tape saved head) (savedFits : saved < tape.size + 1) :
    head < tape.size + 1 := by
  cases extension with
  | same => exact savedFits
  | push _ step => have := step.valid.2.2; omega

theorem restoreWalk_reaches_saved {tape : Tape} {saved head fuel : Nat}
    (extension : ScopeExtension tape saved head) (enough : head < fuel) :
    restoreWalk tape saved fuel head = saved := by
  induction extension generalizing fuel with
  | same => cases fuel <;> simp [restoreWalk]
  | @push parent row _ step ih =>
    cases fuel with
    | zero => omega
    | succ fuel =>
      by_cases atSaved : row = saved
      · simp [restoreWalk, atSaved]
      · have nonzero : row ≠ 0 := by have := step.older; omega
        have parentFits : parent < fuel := by have := step.older; omega
        simp [restoreWalk, atSaved, nonzero, step.link, ih parentFits]

/-- The scope change at the entry to one direct comparison arm. The production
    eligibility rules can skip recording an otherwise valid comparison. -/
inductive ComparisonArm (tape : Tape) (saved condition : Nat) (truth : Bool) : Nat → Prop where
  | unrecorded : ComparisonArm tape saved condition truth saved
  | recorded {head} :
      ScopeStep tape saved head → RecordedComparison tape head condition truth →
      ComparisonArm tape saved condition truth head

private theorem ComparisonArm.enter {tape : Tape} {values : Values}
    {saved condition head : Nat} {truth : Bool} {test : Test}
    (arm : ComparisonArm tape saved condition truth head)
    (incoming : AtScope tape values saved) (direct : DirectComparison tape condition test)
    (taken : test.Taken values truth) :
    AtScope tape values head := by
  cases arm with
  | unrecorded => exact incoming
  | recorded step record => exact .comparison incoming step direct record taken

private theorem ComparisonArm.extension {tape : Tape} {saved condition head : Nat} {truth : Bool}
    (arm : ComparisonArm tape saved condition truth head) : ScopeExtension tape saved head := by
  cases arm with
  | unrecorded => exact .same
  | recorded step _ => exact .push .same step

/-- Both alternatives of a direct conditional start from the saved scope.
    Taking an edge establishes its fact context, with or without recording a
    new fact. Restoring after either arm reaches the exact same scope, where
    relation lookup is sound using the incoming context. -/
theorem direct_conditional {tape : Tape} {values : Values}
    {saved condition yes no left right : Nat} {test : Test}
    (aliases : AliasesSound tape values) (incoming : AtScope tape values saved)
    (direct : DirectComparison tape condition test)
    (yesArm : ComparisonArm tape saved condition true yes)
    (noArm : ComparisonArm tape saved condition false no)
    (validLeft : ValidRow tape left) (validRight : ValidRow tape right) (op : Comparison) :
    (test.Taken values true ∧ AtScope tape values yes ∨
      test.Taken values false ∧ AtScope tape values no) ∧
    ∀ yesEnd noEnd, ScopeExtension tape yes yesEnd → ScopeExtension tape no noEnd →
      restoreWalk tape saved (tape.size + 1) yesEnd = saved ∧
      restoreWalk tape saved (tape.size + 1) noEnd = saved ∧
      (relationAt tape saved left right op).Sound (op.holdsOn (values left) (values right)) := by
  constructor
  · rcases test.split values with yesTaken | noTaken
    · exact .inl ⟨yesTaken, yesArm.enter incoming direct yesTaken⟩
    · exact .inr ⟨noTaken, noArm.enter incoming direct noTaken⟩
  · intro yesEnd noEnd yesExtension noExtension
    obtain ⟨_, incomingChain, _⟩ := incoming.chain
    have yesPath := yesArm.extension.trans yesExtension
    have noPath := noArm.extension.trans noExtension
    exact ⟨restoreWalk_reaches_saved yesPath (yesPath.head_fits incomingChain.head_fits),
      restoreWalk_reaches_saved noPath (noPath.head_fits incomingChain.head_fits),
      relationAt_sound op aliases incoming validLeft validRight⟩

end Dewdrop.ScopeFacts
