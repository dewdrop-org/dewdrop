import Std

/-! The high word of a checked reference and the token stored at scratch-slot
offset 8, as constructed by `array_reference` in runtime/checked/references.dew.
All operands have the runtime's U32 width. -/
namespace Dewdrop.ReferenceEncoding

abbrev Word := BitVec 32

def identity (generation handle : Word) : Word :=
  (generation <<< 8) ||| handle

def token (id : Word) : Word := id ^^^ 0xffffffff

private theorem identity_toNat (generation handle : Word) (h : handle < 256) :
    (identity generation handle).toNat =
      generation.toNat % 16777216 * 256 + handle.toNat := by
  change handle.toNat < 256 at h
  have low : handle.toNat < 2 ^ 8 := by omega
  rw [identity, BitVec.toNat_or, BitVec.toNat_shiftLeft]
  have shift : (generation.toNat <<< 8) % 2 ^ 32 =
      (generation.toNat % 16777216) <<< 8 := by
    simp only [Nat.shiftLeft_eq]
    omega
  rw [shift, ← Nat.shiftLeft_add_eq_or_of_lt low, Nat.shiftLeft_eq]

/-- Every live scratch handle fits the eight bits examined by reference_slot. -/
theorem decode_handle (generation handle : Word) (h : handle < 256) :
    identity generation handle &&& 255 = handle := by
  apply BitVec.toNat_eq.mpr
  rw [BitVec.toNat_and, identity_toNat generation handle h]
  change (_ &&& (2 ^ 8 - 1)) = handle.toNat
  rw [Nat.and_two_pow_sub_one_eq_mod]
  change handle.toNat < 256 at h
  omega

theorem decode_generation (generation handle : Word)
    (hg : generation ≤ 0xffffff) (hh : handle < 256) :
    identity generation handle >>> 8 = generation := by
  apply BitVec.toNat_eq.mpr
  rw [BitVec.toNat_ushiftRight, identity_toNat generation handle hh, Nat.shiftRight_eq_div_pow]
  change generation.toNat ≤ 16777215 at hg
  change handle.toNat < 256 at hh
  omega

/-- Equality against the slot's stored token tests both parts of the identity. -/
theorem token_eq_iff (g₁ h₁ g₂ h₂ : Word)
    (hg₁ : g₁ ≤ 0xffffff) (hh₁ : h₁ < 256)
    (hg₂ : g₂ ≤ 0xffffff) (hh₂ : h₂ < 256) :
    token (identity g₁ h₁) = token (identity g₂ h₂) ↔ g₁ = g₂ ∧ h₁ = h₂ := by
  rw [token, token, BitVec.xor_left_inj]
  constructor
  · intro same
    constructor
    · calc
        g₁ = identity g₁ h₁ >>> 8 := (decode_generation g₁ h₁ hg₁ hh₁).symm
        _ = identity g₂ h₂ >>> 8 := by rw [same]
        _ = g₂ := decode_generation g₂ h₂ hg₂ hh₂
    · calc
        h₁ = identity g₁ h₁ &&& 255 := (decode_handle g₁ h₁ hh₁).symm
        _ = identity g₂ h₂ &&& 255 := by rw [same]
        _ = h₂ := decode_handle g₂ h₂ hh₂
  · rintro ⟨rfl, rfl⟩
    rfl

/-- A released scratch slot stores zero at offset 8. Live generations are capped
at `0xfffffe`, so no valid reference can produce an all-ones identity whose
bitwise complement collides with the cleared-slot sentinel. -/
theorem cleared_token_rejects (generation handle : Word)
    (hg : generation ≤ 0xfffffe) (h : handle < 256) :
    token (identity generation handle) ≠ 0 := by
  intro cleared
  have allOnes := BitVec.xor_eq_zero_iff.mp cleared
  have hg' : generation ≤ 0xffffff := by
    change generation.toNat ≤ 16777214 at hg
    change generation.toNat ≤ 16777215
    omega
  have high := congrArg (fun id : Word => id >>> 8) allOnes
  rw [decode_generation generation handle hg' h] at high
  change generation = 0xffffff at high
  subst generation
  contradiction

end Dewdrop.ReferenceEncoding
