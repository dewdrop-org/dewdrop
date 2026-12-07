import Std

/-! The high word of a checked reference and the token stored at scratch-slot
offset 8, as constructed by `array_reference` in runtime/checked/references.dew.
All operands have the runtime's U32 width. -/
namespace Dewdrop.ReferenceEncoding

abbrev Word := BitVec 32

def identity (generation handle : Word) : Word :=
  (generation <<< 7) ||| handle

def token (id : Word) : Word := id ^^^ 0xffffffff

private theorem identity_toNat (generation handle : Word) (h : handle < 80) :
    (identity generation handle).toNat =
      generation.toNat % 33554432 * 128 + handle.toNat := by
  change handle.toNat < 80 at h
  have low : handle.toNat < 2 ^ 7 := by omega
  rw [identity, BitVec.toNat_or, BitVec.toNat_shiftLeft]
  have shift : (generation.toNat <<< 7) % 2 ^ 32 =
      (generation.toNat % 33554432) <<< 7 := by
    simp only [Nat.shiftLeft_eq]
    omega
  rw [shift, ← Nat.shiftLeft_add_eq_or_of_lt low, Nat.shiftLeft_eq]

/-- Every live scratch handle fits the seven bits examined by reference_slot. -/
theorem decode_handle (generation handle : Word) (h : handle < 80) :
    identity generation handle &&& 127 = handle := by
  apply BitVec.toNat_eq.mpr
  rw [BitVec.toNat_and, identity_toNat generation handle h]
  change (_ &&& (2 ^ 7 - 1)) = handle.toNat
  rw [Nat.and_two_pow_sub_one_eq_mod]
  change handle.toNat < 80 at h
  omega

theorem decode_generation (generation handle : Word)
    (hg : generation ≤ 0x1ffffff) (hh : handle < 80) :
    identity generation handle >>> 7 = generation := by
  apply BitVec.toNat_eq.mpr
  rw [BitVec.toNat_ushiftRight, identity_toNat generation handle hh, Nat.shiftRight_eq_div_pow]
  change generation.toNat ≤ 33554431 at hg
  change handle.toNat < 80 at hh
  omega

/-- Equality against the slot's stored token tests both parts of the identity. -/
theorem token_eq_iff (g₁ h₁ g₂ h₂ : Word)
    (hg₁ : g₁ ≤ 0x1ffffff) (hh₁ : h₁ < 80)
    (hg₂ : g₂ ≤ 0x1ffffff) (hh₂ : h₂ < 80) :
    token (identity g₁ h₁) = token (identity g₂ h₂) ↔ g₁ = g₂ ∧ h₁ = h₂ := by
  rw [token, token, BitVec.xor_left_inj]
  constructor
  · intro same
    constructor
    · calc
        g₁ = identity g₁ h₁ >>> 7 := (decode_generation g₁ h₁ hg₁ hh₁).symm
        _ = identity g₂ h₂ >>> 7 := by rw [same]
        _ = g₂ := decode_generation g₂ h₂ hg₂ hh₂
    · calc
        h₁ = identity g₁ h₁ &&& 127 := (decode_handle g₁ h₁ hh₁).symm
        _ = identity g₂ h₂ &&& 127 := by rw [same]
        _ = h₂ := decode_handle g₂ h₂ hh₂
  · rintro ⟨rfl, rfl⟩
    rfl

/-- A released scratch slot stores zero at offset 8. Even the highest
representable generation cannot make that token match a valid handle. -/
theorem cleared_token_rejects (generation handle : Word) (h : handle < 80) :
    token (identity generation handle) ≠ 0 := by
  intro cleared
  have allOnes := BitVec.xor_eq_zero_iff.mp cleared
  have low := congrArg (fun id : Word => id &&& 127) allOnes
  rw [decode_handle generation handle h] at low
  change handle = 127 at low
  subst handle
  contradiction

end Dewdrop.ReferenceEncoding
