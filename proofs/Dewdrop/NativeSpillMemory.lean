import Dewdrop.NativeSpill
import Dewdrop.ReferenceStorage

namespace Dewdrop.NativeSpillMemory

open NativeSpill
open ReferenceStorage (Memory Layout Payload load store)

/-- Payloads are in increasing address order, for the three little-endian targets. -/
def layout : Width → Layout
  | .narrow => .word
  | .wide => .pair

theorem layout_bytes (w : Width) : (layout w).width = w.bytes := by cases w <;> rfl

def encode (w : Width) (v : BitVec 64) : Payload (layout w) :=
  fun i => v.extractLsb' (8 * i.val) 8

def assemble4 (a b c d : BitVec 8) := d ++ c ++ b ++ a

def decode (w : Width) : Payload (layout w) → BitVec 64 :=
  match w with
  | .narrow => fun data =>
    let b : Fin 4 → BitVec 8 := data
    (assemble4 (b 0) (b 1) (b 2) (b 3)).setWidth 64
  | .wide => fun data =>
    let b : Fin 8 → BitVec 8 := data
    assemble4 (b 4) (b 5) (b 6) (b 7) ++ assemble4 (b 0) (b 1) (b 2) (b 3)

def loaded : Width → BitVec 64 → BitVec 64
  | .narrow, v => (v.setWidth 32).setWidth 64
  | .wide, v => v

private theorem assemble4_extract (v : BitVec 64) (start : Nat) :
    assemble4 (v.extractLsb' start 8) (v.extractLsb' (start + 8) 8)
      (v.extractLsb' (start + 16) 8) (v.extractLsb' (start + 24) 8) = v.extractLsb' start 32 := by
  unfold assemble4
  rw [BitVec.extractLsb'_append_extractLsb'_eq_extractLsb' (x := v)
        (start₁ := start + 16) (len₁ := 8) (len₂ := 8) (start₂ := start + 24) rfl,
      BitVec.extractLsb'_append_extractLsb'_eq_extractLsb' (x := v)
        (start₁ := start + 8) (len₁ := 8) (len₂ := 16) (start₂ := start + 16) rfl,
      BitVec.extractLsb'_append_extractLsb'_eq_extractLsb' (x := v)
        (start₁ := start) (len₁ := 8) (len₂ := 24) (start₂ := start + 8) rfl]

theorem decode_encode (w : Width) (v : BitVec 64) : decode w (encode w v) = loaded w v := by
  cases w with
  | narrow =>
    change (assemble4 (v.extractLsb' 0 8) (v.extractLsb' 8 8)
      (v.extractLsb' 16 8) (v.extractLsb' 24 8)).setWidth 64 = (v.setWidth 32).setWidth 64
    rw [assemble4_extract v 0, BitVec.setWidth_eq_extractLsb' (by decide : 32 ≤ 64)]
  | wide =>
    change assemble4 (v.extractLsb' 32 8) (v.extractLsb' 40 8) (v.extractLsb' 48 8) (v.extractLsb' 56 8) ++
      assemble4 (v.extractLsb' 0 8) (v.extractLsb' 8 8) (v.extractLsb' 16 8) (v.extractLsb' 24 8) = v
    rw [assemble4_extract v 32, assemble4_extract v 0]
    exact BitVec.extractLsb'_append_extractLsb'

def read (m : Memory) (addr : Nat) (w : Width) := decode w (load m addr (layout w))

def write (m : Memory) (addr : Nat) (w : Width) (v : BitVec 64) :=
  store m addr (layout w) (encode w v)

theorem reload (m : Memory) (addr : Nat) (w : Width) (v : BitVec 64) :
    read (write m addr w v) addr w = loaded w v := by
  simp only [read, write, ReferenceStorage.load_store_same, decode_encode]

theorem disjoint {m : Memory} {a b : Nat} {wa wb : Width} (v : BitVec 64)
    (apart : Separate a wa.bytes b wb.bytes) :
    read (write m b wb v) a wa = read m a wa := by
  unfold read write
  rw [ReferenceStorage.load_store_disjoint]
  simpa only [layout_bytes, Separate] using apart

/-- A home number live in the allocation survives a spill to any other home. -/
theorem different_home {fp homes padding i j : Nat} (allocated : extent homes padding ≤ fp)
    (liveI : i < homes) (liveJ : j < homes) (different : i ≠ j)
    (m : Memory) (wi wj : Width) (v : BitVec 64) :
    read (write m (homeAddress fp j) wj v) (homeAddress fp i) wi =
      read m (homeAddress fp i) wi :=
  disjoint v (homes_separate allocated liveI liveJ different wi wj)

structure Spill (homes : Nat) where
  home : Fin homes
  width : Width
  bits : BitVec 64

def writeSpills (fp : Nat) (m : Memory) (writes : List (Spill homes)) :=
  writes.foldl (fun mem spill => write mem (homeAddress fp spill.home) spill.width spill.bits) m

/-- Every permitted sequence of ordinary spill writes leaves each saved
Windows AArch64 callee register intact, including when the last home is used. -/
theorem saved_after_spills {fp homes r : Nat} (allocated : extent homes (armPadding homes) ≤ fp)
    (saved : r < armSavedCount homes) (before : Memory) (original : BitVec 64)
    (writes : List (Spill homes)) :
    let slot := armSaveAddress fp homes (armPadding homes) r
    read (writeSpills fp (write before slot .wide original) writes) slot .wide = original := by
  let slot := armSaveAddress fp homes (armPadding homes) r
  have unchanged (m : Memory) :
      read (writeSpills fp m writes) slot .wide = read m slot .wide := by
    induction writes generalizing m with
    | nil => rfl
    | cons head tail ih =>
      rw [writeSpills, List.foldl_cons]
      rw [← writeSpills, ih]
      exact disjoint _ (arm_windows_save_separate allocated saved head.home.isLt head.width)
  exact (unchanged _).trans (reload before slot .wide original)

end Dewdrop.NativeSpillMemory
