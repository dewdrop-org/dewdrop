import Std

namespace Dewdrop

/-- The Boolean test in `self_host/10_frontend/range_proofs.dew`, including its raw opcode default. -/
def rangeImplies (op : UInt32) (bound lower upper : UInt64) : Bool :=
  if upper < lower then true
  else
    match op.toNat with
    | 256 => (lower == upper) && (lower == bound)
    | 257 => decide (bound < lower) || decide (upper < bound)
    | 258 => decide (upper < bound)
    | 259 => decide (upper ≤ bound)
    | 260 => decide (bound < lower)
    | _ => decide (bound ≤ lower)

/-- The comparison's meaning for one value, in natural-number order on the U64 keys.
    Opcode 261 and all other opcodes in the default branch mean greater than or equal. -/
def rangeComparison (op : UInt32) (value bound : UInt64) : Prop :=
  match op.toNat with
  | 256 => value.toNat = bound.toNat
  | 257 => value.toNat ≠ bound.toNat
  | 258 => value.toNat < bound.toNat
  | 259 => value.toNat ≤ bound.toNat
  | 260 => bound.toNat < value.toNat
  | _ => bound.toNat ≤ value.toNat

/-- The range test succeeds exactly when the comparison holds for every U64 key
    in the closed interval. A reversed interval has no members. -/
theorem rangeImplies_iff (op : UInt32) (bound lower upper : UInt64) :
    rangeImplies op bound lower upper = true ↔
      ∀ value : UInt64, lower.toNat ≤ value.toNat → value.toNat ≤ upper.toNat →
        rangeComparison op value bound := by
  by_cases empty : upper < lower
  · constructor
    · intro _ value fromLower toUpper
      have reversed := UInt64.lt_iff_toNat_lt.mp empty
      omega
    · intro _
      simp [rangeImplies, empty]
  · have ordered : lower.toNat ≤ upper.toNat := by
      rw [UInt64.lt_iff_toNat_lt] at empty
      omega
    unfold rangeImplies rangeComparison
    simp only [ite_eq_right empty]
    split <;> simp only [Bool.and_eq_true, Bool.or_eq_true, beq_iff_eq, decide_eq_true_eq,
      UInt64.lt_iff_toNat_lt, UInt64.le_iff_toNat_le, ← UInt64.toNat_inj]
    · constructor
      · intro endpoints value fromLower toUpper
        omega
      · intro holds
        have atLower := holds lower (Nat.le_refl _) ordered
        have atUpper := holds upper ordered (Nat.le_refl _)
        omega
    · constructor
      · intro outside value fromLower toUpper
        omega
      · intro holds
        by_cases below : bound.toNat < lower.toNat
        · exact Or.inl below
        · apply Or.inr
          by_cases above : upper.toNat < bound.toNat
          · exact above
          · have includesBound := holds bound (by omega) (by omega)
            exact False.elim (includesBound rfl)
    · constructor
      · intro test value fromLower toUpper
        omega
      · intro holds
        exact holds upper ordered (Nat.le_refl _)
    · constructor
      · intro test value fromLower toUpper
        omega
      · intro holds
        exact holds upper ordered (Nat.le_refl _)
    · constructor
      · intro test value fromLower toUpper
        omega
      · intro holds
        exact holds lower (Nat.le_refl _) ordered
    · constructor
      · intro test value fromLower toUpper
        omega
      · intro holds
        exact holds lower (Nat.le_refl _) ordered

theorem rangeImplies_sound (op : UInt32) (bound lower upper value : UInt64)
    (implies : rangeImplies op bound lower upper = true)
    (fromLower : lower.toNat ≤ value.toNat) (toUpper : value.toNat ≤ upper.toNat) :
    rangeComparison op value bound :=
  (rangeImplies_iff op bound lower upper).mp implies value fromLower toUpper

end Dewdrop
