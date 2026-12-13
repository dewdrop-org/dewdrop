import Std

namespace Dewdrop.Relation

/-!
This models the mask operations and early returns in `relation_test` in
`self_host/10_frontend/range_proofs.dew`. The inputs are the normalized integer comparisons
for the queried operand pair, in scope-chain order. The model assumes that the
tape walker identifies the correct pair, direction, branch truth and integer
order for each fact.
-/

inductive Comparison where
  | eq | ne | lt | le | gt | ge

def Comparison.holds (op : Comparison) (order : Ordering) : Bool :=
  match op, order with
  | .eq, .eq | .ne, .lt | .ne, .gt | .lt, .lt | .le, .lt
  | .le, .eq | .gt, .gt | .ge, .eq | .ge, .gt => true
  | _, _ => false

def reverseOrder : Ordering → Ordering
  | .lt => .gt
  | .eq => .eq
  | .gt => .lt

def Comparison.reverse : Comparison → Comparison
  | .eq => .eq
  | .ne => .ne
  | .lt => .gt
  | .le => .ge
  | .gt => .lt
  | .ge => .le

theorem Comparison.reverse_holds (op : Comparison) (order : Ordering) :
    op.reverse.holds order = op.holds (reverseOrder order) := by
  cases op <;> cases order <;> rfl

abbrev Mask := BitVec 32

def Comparison.mask : Comparison → Mask
  | .eq => 2
  | .ne => 5
  | .lt => 1
  | .le => 3
  | .gt => 4
  | .ge => 6

def allows (mask : Mask) : Ordering → Bool
  | .lt => mask.getLsbD 0
  | .eq => mask.getLsbD 1
  | .gt => mask.getLsbD 2

theorem allows_comparison_mask (op : Comparison) (order : Ordering) :
    allows op.mask order = op.holds order := by
  cases op <;> cases order <;> rfl

theorem allows_intersection (left right : Mask) (order : Ordering) :
    allows (left &&& right) order = (allows left order && allows right order) := by
  cases order <;> exact BitVec.getLsbD_and

theorem allows_complement (mask : Mask) (order : Ordering) :
    allows (mask ^^^ 7#32) order = !(allows mask order) := by
  cases order <;> simp only [allows, BitVec.getLsbD_xor] <;> exact Bool.xor_true _

private theorem allows_all (order : Ordering) : allows 7 order = true := by
  cases order <;> rfl

private theorem allows_none (order : Ordering) : allows 0#32 order = false := by
  cases order <;> rfl

structure Fact where
  op : Comparison
  truth : Bool
  reversed : Bool

def Fact.holds (fact : Fact) (order : Ordering) : Prop :=
  fact.op.holds (if fact.reversed then reverseOrder order else order) = fact.truth

def Fact.mask (fact : Fact) : Mask :=
  let ordered := if fact.reversed then fact.op.reverse else fact.op
  if fact.truth then ordered.mask else ordered.mask ^^^ 7

theorem Fact.mask_allows (fact : Fact) (order : Ordering) :
    allows fact.mask order = true ↔ fact.holds order := by
  rcases fact with ⟨op, truth, reversed⟩
  cases reversed <;> cases truth <;>
    simp [Fact.mask, Fact.holds, allows_complement, allows_comparison_mask,
      Comparison.reverse_holds]

/-- The outcomes of `relation_test` in numeric return-code order. -/
inductive Result where
  | unknown
  | provenFalse
  | provenTrue

def Result.Sound (result : Result) (test : Prop) : Prop :=
  match result with
  | .unknown => True
  | .provenFalse => ¬ test
  | .provenTrue => test

def scan (wanted possible : Mask) : List Fact → Result
  | [] => .unknown
  | fact :: rest =>
    let next := possible &&& fact.mask
    let overlap := next &&& wanted
    if overlap = 0 then .provenFalse
    else if overlap = next then .provenTrue
    else scan wanted next rest

def relationTest (op : Comparison) (facts : List Fact) : Result :=
  scan op.mask 7 facts

private theorem excludes_of_disjoint {possible wanted : Mask} {order : Ordering}
    (disjoint : possible &&& wanted = 0) (present : allows possible order = true) :
    ¬ allows wanted order = true := by
  intro allowed
  have overlap := congrArg (fun mask => allows mask order) disjoint
  simp [allows_none, allows_intersection, present, allowed] at overlap

private theorem includes_of_subset {possible wanted : Mask} {order : Ordering}
    (subset : possible &&& wanted = possible) (present : allows possible order = true) :
    allows wanted order = true := by
  have overlap := congrArg (fun mask => allows mask order) subset
  simpa [allows_intersection, present] using overlap

private theorem scan_sound (wanted possible : Mask) (order : Ordering) (facts : List Fact)
    (present : allows possible order = true)
    (satisfied : ∀ fact ∈ facts, fact.holds order) :
    (scan wanted possible facts).Sound (allows wanted order = true) := by
  induction facts generalizing possible with
  | nil => trivial
  | cons fact rest ih =>
    have factPresent := (fact.mask_allows order).2 (satisfied fact (by simp))
    have nextPresent : allows (possible &&& fact.mask) order = true := by
      simp [allows_intersection, present, factPresent]
    simp only [scan]
    split
    · rename_i disjoint
      exact excludes_of_disjoint disjoint nextPresent
    · split
      · rename_i subset
        exact includes_of_subset subset nextPresent
      · exact ih _ nextPresent (fun other mem => satisfied other (by simp [mem]))

/-- Every order satisfying the supplied branch facts agrees with a proved result. -/
theorem relationTest_sound (op : Comparison) (order : Ordering) (facts : List Fact)
    (satisfied : ∀ fact ∈ facts, fact.holds order) :
    (relationTest op facts).Sound (op.holds order = true) := by
  simpa only [relationTest, allows_comparison_mask] using
    scan_sound op.mask 7 order facts (allows_all order) satisfied

def intOrder (left right : Int) : Ordering :=
  if left < right then .lt else if left = right then .eq else .gt

def Comparison.holdsOn (op : Comparison) (left right : Int) : Prop :=
  match op with
  | .eq => left = right
  | .ne => left ≠ right
  | .lt => left < right
  | .le => left ≤ right
  | .gt => left > right
  | .ge => left ≥ right

def Fact.holdsOn (fact : Fact) (left right : Int) : Prop :=
  let test := if fact.reversed then fact.op.holdsOn right left else fact.op.holdsOn left right
  if fact.truth then test else ¬ test

private theorem reverse_intOrder (left right : Int) :
    reverseOrder (intOrder left right) = intOrder right left := by
  unfold intOrder
  split
  · rename_i hlt
    simp [reverseOrder, show ¬ right < left by omega, show ¬ right = left by omega]
  · rename_i hnlt
    split
    · rename_i heq
      subst right
      simp [reverseOrder]
    · rename_i hne
      simp [reverseOrder, show right < left by omega]

theorem Comparison.holds_intOrder (op : Comparison) (left right : Int) :
    op.holds (intOrder left right) = true ↔ op.holdsOn left right := by
  by_cases hlt : left < right
  · have hne : left ≠ right := by omega
    have hnge : ¬ right ≤ left := by omega
    have hngt : ¬ right < left := by omega
    have hle : left ≤ right := by omega
    cases op <;> simp [intOrder, Comparison.holds, Comparison.holdsOn, hlt, hne, hnge, hngt, hle]
  · by_cases heq : left = right
    · subst right
      cases op <;> simp [intOrder, Comparison.holds, Comparison.holdsOn]
    · have hgt : right < left := by omega
      have hge : right ≤ left := by omega
      have hnle : ¬ left ≤ right := by omega
      cases op <;> simp [intOrder, Comparison.holds, Comparison.holdsOn, hlt, heq, hgt, hge, hnle]

private theorem Fact.holds_intOrder (fact : Fact) (left right : Int) :
    fact.holds (intOrder left right) ↔ fact.holdsOn left right := by
  rcases fact with ⟨op, truth, reversed⟩
  cases reversed <;> cases truth <;>
    simp [Fact.holds, Fact.holdsOn, reverse_intOrder, ← Comparison.holds_intOrder]

/-- Soundness for a common mathematical integer interpretation of the two operands. -/
theorem relationTest_sound_on_integers (op : Comparison) (left right : Int) (facts : List Fact)
    (satisfied : ∀ fact ∈ facts, fact.holdsOn left right) :
    (relationTest op facts).Sound (op.holdsOn left right) := by
  simpa only [Comparison.holds_intOrder] using
    relationTest_sound op (intOrder left right) facts
      (fun fact mem => (fact.holds_intOrder left right).2 (satisfied fact mem))

end Dewdrop.Relation
