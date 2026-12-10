import Dewdrop.ReferenceEncoding
import Dewdrop.References

/-! Relate the scratch lifetime model to the high-word comparison performed by
`reference_slot`. The selected owner, the slot's storage metadata, and the
logical element index are inputs to this refinement. -/
namespace Dewdrop.ReferenceLookup

open References ReferenceEncoding

def slotToken (generation : Generation) (slot : SlotId) : Word :=
  token (identity (BitVec.ofNat 32 generation.val) (BitVec.ofNat 32 slot.val))

private theorem asWord_toNat {n : Nat} (h : n < 2^32) :
    (BitVec.ofNat 32 n).toNat = n := Nat.mod_eq_of_lt h

private theorem generationFits (g : Generation) : BitVec.ofNat 32 g.val ≤ 0xfffffe := by
  have hg := g.isLt
  change (BitVec.ofNat 32 g.val).toNat ≤ 16777214
  rw [asWord_toNat (by omega)]
  omega

private theorem generationFits24 (g : Generation) : BitVec.ofNat 32 g.val ≤ 0xffffff := by
  have hg := g.isLt
  change (BitVec.ofNat 32 g.val).toNat ≤ 16777215
  rw [asWord_toNat (by omega)]
  omega

private theorem slotFits (slot : SlotId) : BitVec.ofNat 32 slot.val < 256 := by
  have hs := slot.isLt
  change (BitVec.ofNat 32 slot.val).toNat < 256
  rwa [asWord_toNat (by omega)]

private theorem slotToken_eq (a b : Generation) (slot : SlotId) :
    slotToken a slot = slotToken b slot ↔ a = b := by
  have ha := a.isLt
  have hb := b.isLt
  simp only [slotToken, token_eq_iff _ _ _ _ (generationFits24 a) (slotFits slot)
    (generationFits24 b) (slotFits slot),
    and_true, BitVec.toNat_eq, asWord_toNat (n := a.val) (by omega),
    asWord_toNat (n := b.val) (by omega), Fin.ext_iff]

private theorem slotToken_ne_zero (generation : Generation) (slot : SlotId) :
    slotToken generation slot ≠ 0 := by
  exact cleared_token_rejects _ _ (generationFits generation) (slotFits slot)

/-- Model the word at slot offset 8 after observation, release or renewal. -/
def storedToken (s : Slot) (slot : SlotId) : Word :=
  if s.storage.isSome && s.observed then slotToken s.generation slot else 0

def lookup (c : Context) (r : Reference) : Option Location :=
  let s := c.slots r.slot
  if storedToken s r.slot = slotToken r.generation r.slot then
    s.storage.bind fun storage =>
      if r.index < storage.length then some ⟨storage.base, r.index⟩ else none
  else none

theorem lookup_eq_resolve (c : Context) (r : Reference) :
    lookup c r = c.resolve r := by
  have cleared : 0#32 ≠ slotToken r.generation r.slot :=
    Ne.symm (slotToken_ne_zero r.generation r.slot)
  by_cases same : (c.slots r.slot).generation = r.generation <;>
    cases h : (c.slots r.slot).storage <;>
    cases obs : (c.slots r.slot).observed <;>
    simp [lookup, Context.resolve, Slot.resolve, storedToken, h, obs, slotToken_eq, same, cleared]

/-- The concrete token test rejects a released reference after any successful
sequence of the modeled scratch operations. -/
theorem restored_lookup_stays_stale {c next : Context} {r : Reference} {loc : Location}
    {mark : Nat} (valid : lookup c r = some loc)
    (released : mark ≤ r.slot.val ∧ r.slot.val < c.top)
    (later : Context.History (c.restore mark) next) : lookup next r = none := by
  rw [lookup_eq_resolve] at valid ⊢
  exact Context.restored_reference_stays_stale valid released later

end Dewdrop.ReferenceLookup
