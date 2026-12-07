import Dewdrop.Range

/-!
These theorems cover the interval updates and the final `range_implies` check
in `range_test`. They take an ordered list of facts already selected for a
single SSA value and assume those facts hold for its concrete U64 key.
-/

namespace Dewdrop

/-- The closed interval maintained by `range_test`, in U64 key order. -/
structure RangeInterval where
  lower : UInt64
  upper : UInt64

def RangeInterval.Contains (interval : RangeInterval) (value : UInt64) : Prop :=
  interval.lower.toNat ≤ value.toNat ∧ value.toNat ≤ interval.upper.toNat

/-- A selected comparison (opcode 256–261) after `range_test` normalizes it
    for branch truth and operand order and computes the constant's ordered key. -/
structure RangeFact where
  op : UInt32
  point : UInt64

def RangeFact.Holds (fact : RangeFact) (value : UInt64) : Prop :=
  rangeComparison fact.op value fact.point

/-- The bound updates in `range_test` for one selected fact. `maximum` is the
    `value_mask` for the type. Other opcodes leave the interval unchanged. -/
def narrowRange (maximum : UInt64) (interval : RangeInterval) (fact : RangeFact) : RangeInterval :=
  match fact.op.toNat with
  | 256 =>
    ⟨if interval.lower < fact.point then fact.point else interval.lower,
      if fact.point < interval.upper then fact.point else interval.upper⟩
  | 257 =>
    if interval.lower < interval.upper then
      if fact.point = interval.lower then { interval with lower := interval.lower + 1 }
      else if fact.point = interval.upper then { interval with upper := interval.upper - 1 }
      else interval
    else interval
  | 258 =>
    if fact.point ≠ 0 ∧ fact.point - 1 < interval.upper then
      { interval with upper := fact.point - 1 }
    else interval
  | 259 =>
    if fact.point < interval.upper then { interval with upper := fact.point } else interval
  | 260 =>
    if fact.point < maximum ∧ interval.lower < fact.point + 1 then
      { interval with lower := fact.point + 1 }
    else interval
  | 261 =>
    if interval.lower < fact.point then { interval with lower := fact.point } else interval
  | _ => interval

private theorem toNat_add_one_of_lt {key upper : UInt64} (below : key < upper) :
    (key + 1).toNat = key.toNat + 1 := by
  rw [UInt64.toNat_add]
  change (key.toNat + 1) % 2 ^ 64 = key.toNat + 1
  apply Nat.mod_eq_of_lt
  have upperFits := UInt64.toNat_lt_size upper
  have keyBelow := UInt64.lt_iff_toNat_lt.mp below
  change upper.toNat < 2 ^ 64 at upperFits
  omega

private theorem toNat_sub_one_of_pos {key : UInt64} (positive : 0 < key.toNat) :
    (key - 1).toNat = key.toNat - 1 := by
  have enough : (1 : UInt64) ≤ key := by
    rw [UInt64.le_iff_toNat_le]
    exact positive
  rw [UInt64.toNat_sub_of_le _ _ enough]
  rfl

/-- A selected comparison that holds for an included value preserves its membership.
    The execution path must justify the fact for this concrete value. -/
theorem narrowRange_sound (maximum : UInt64) (interval : RangeInterval) (fact : RangeFact)
    (value : UInt64) (inside : interval.Contains value) (holds : fact.Holds value) :
    (narrowRange maximum interval fact).Contains value := by
  unfold RangeFact.Holds rangeComparison at holds
  unfold narrowRange
  split <;> simp_all only
  · simp only [RangeInterval.Contains] at inside ⊢
    constructor <;> split <;> omega
  · split
    · rename_i nonempty
      split
      · rename_i atLower
        have increment := toNat_add_one_of_lt nonempty
        simp only [RangeInterval.Contains] at inside ⊢
        rw [increment]
        rw [atLower] at holds
        omega
      · split
        · rename_i atUpper
          have ordered := UInt64.lt_iff_toNat_lt.mp nonempty
          have decrement := toNat_sub_one_of_pos (key := interval.upper) (by omega)
          simp only [RangeInterval.Contains] at inside ⊢
          rw [decrement]
          rw [atUpper] at holds
          omega
        · exact inside
    · exact inside
  · split
    · rename_i update
      have positive : 0 < fact.point.toNat := by
        have nonzero := update.1
        by_cases pointZero : fact.point.toNat = 0
        · exact False.elim (nonzero (UInt64.toNat_inj.mp pointZero))
        · omega
      simp only [RangeInterval.Contains] at inside ⊢
      rw [toNat_sub_one_of_pos positive]
      omega
    · exact inside
  · split
    · exact ⟨inside.1, holds⟩
    · exact inside
  · split
    · rename_i update
      simp only [RangeInterval.Contains] at inside ⊢
      rw [toNat_add_one_of_lt update.1]
      omega
    · exact inside
  · split
    · exact ⟨holds, inside.2⟩
    · exact inside

/-- Apply the chosen facts in the order `range_test` visits them. -/
def narrowRanges (maximum : UInt64) (interval : RangeInterval) (facts : List RangeFact) :
    RangeInterval :=
  facts.foldl (narrowRange maximum) interval

theorem narrowRanges_sound (maximum : UInt64) (interval : RangeInterval)
    (facts : List RangeFact) (value : UInt64) (inside : interval.Contains value)
    (holds : ∀ fact ∈ facts, fact.Holds value) :
    (narrowRanges maximum interval facts).Contains value := by
  induction facts generalizing interval with
  | nil => exact inside
  | cons fact rest ih =>
    exact ih (narrowRange maximum interval fact)
      (narrowRange_sound maximum interval fact value inside (holds fact (by simp)))
      (fun other member => holds other (List.mem_cons_of_mem fact member))

/-- A successful final implication test after the interval updates is sound
    for any concrete value that satisfies the chosen facts and fits the type. -/
theorem rangeImplies_after_narrowing_sound (maximum : UInt64) (facts : List RangeFact)
    (op : UInt32) (bound value : UInt64) (fits : value.toNat ≤ maximum.toNat)
    (holds : ∀ fact ∈ facts, fact.Holds value)
    (implies : let interval := narrowRanges maximum ⟨0, maximum⟩ facts
               rangeImplies op bound interval.lower interval.upper = true) :
    rangeComparison op value bound := by
  let interval := narrowRanges maximum ⟨0, maximum⟩ facts
  have inside : interval.Contains value :=
    narrowRanges_sound maximum ⟨0, maximum⟩ facts value ⟨Nat.zero_le _, fits⟩ holds
  exact rangeImplies_sound op bound interval.lower interval.upper value implies inside.1 inside.2

end Dewdrop
