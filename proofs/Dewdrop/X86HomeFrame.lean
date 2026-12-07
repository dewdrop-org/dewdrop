import Dewdrop.X86HomeCache
import Dewdrop.NativeSpillMemory

/-! Connect the register-cache proof to little-endian frame bytes. -/
namespace Dewdrop.X86HomeFrame

open NativeSpill
open NativeSpillMemory (read write)
open ReferenceStorage (Memory)
open X86HomeCache (Config Cache Home Reg Kind Sound)

def slots (memory : Memory) (fp homes : Nat) (h : Home) : UInt64 :=
  if h.toNat < homes then UInt64.ofBitVec (read memory (homeAddress fp h.toNat) .wide) else 0

theorem narrow_from_wide (memory : Memory) (addr : Nat) :
    read memory addr .narrow = ((read memory addr .wide).setWidth 32).setWidth 64 := by
  simp only [NativeSpillMemory.read, NativeSpillMemory.decode, NativeSpillMemory.assemble4,
    ReferenceStorage.load, BitVec.setWidth_append_eq_right]
  rfl

theorem slots_write (memory : Memory) {fp homes : Nat} (allocated : extent homes 0 ≤ fp) (h : Home)
    (active : h.toNat < homes) (v : UInt64) :
    slots (write memory (homeAddress fp h.toNat) .wide v.toBitVec) fp homes =
      X86HomeCache.setAt (slots memory fp homes) h v := by
  funext j
  by_cases same : j = h
  · subst j
    simp [slots, active, X86HomeCache.setAt, NativeSpillMemory.reload, NativeSpillMemory.loaded]
  · by_cases live : j.toNat < homes
    · have distinct : j.toNat ≠ h.toNat := fun eq => same (UInt32.toNat_inj.mp eq)
      simp only [slots, live, reduceIte, X86HomeCache.setAt, same]
      exact congrArg UInt64.ofBitVec (NativeSpillMemory.different_home allocated live active distinct
        memory .wide .wide v.toBitVec)
    · simp [slots, live, X86HomeCache.setAt, same]

theorem load_from_frame {c : Config} {cache : Cache} {s : X86Scalar.State} {memory : Memory}
    {fp homes : Nat} (sound : Sound c cache s (slots memory fp homes))
    (r : Reg) (h : Home) (wide : Bool) (active : h.toNat < homes) :
    (X86HomeCache.run (X86HomeCache.plan c cache r h wide) wide r h s (slots memory fp homes)).regs r =
      UInt64.ofBitVec (read memory (homeAddress fp h.toNat) (if wide then .wide else .narrow)) := by
  rw [X86HomeCache.load_value sound]
  cases wide
  · simpa [X86HomeCache.value, X86HomeCache.low, slots, active] using
      (congrArg UInt64.ofBitVec (narrow_from_wide memory (homeAddress fp h.toNat))).symm
  · simp [X86HomeCache.value, slots, active]

theorem store_to_frame {c : Config} {cache : Cache} {s : X86Scalar.State} {memory : Memory}
    {fp homes : Nat} (sound : Sound c cache s (slots memory fp homes)) (allocated : extent homes 0 ≤ fp)
    (r : Reg) (h : Home) (active : h.toNat < homes) (k : Option Kind)
    (normalized : ∀ kind, k = some kind → X86HomeCache.Claims kind (s.regs r) (s.regs r)) :
    Sound c (X86HomeCache.store c cache r h k) s
      (slots (write memory (homeAddress fp h.toNat) .wide (s.regs r).toBitVec) fp homes) := by
  rw [slots_write memory allocated h active]
  exact X86HomeCache.store_sound sound r h k normalized

end Dewdrop.X86HomeFrame
