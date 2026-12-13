import Dewdrop.RegionCopy
import Dewdrop.RecordOverwrite
import Dewdrop.RecordStorage

/-! The observed interval of a scratch-to-scratch region copy in
`self_host/10_frontend/records.dew:observed_region_extent`. Offsets are in U32 words;
`copyPrefix` models the corresponding snapshot of the bytes. The tape pass
only narrows private initialized objects. Its lowering obligations include
complete operand masks, non-aliasing of distinct scratch owners, and
completeness of the listed reads for all later observations. -/
namespace Dewdrop.RegionObservation

open ScopeFacts (Tape word)
open ReferenceStorage (Memory copyPrefix)
open RegionCopy (Extent)

structure Bounds where
  first : Nat
  past : Nat
  deriving DecidableEq, Repr

def InCopy (start width slot : Nat) := start ≤ slot ∧ slot < start + width

instance : Decidable (InCopy start width slot) := inferInstanceAs (Decidable (_ ∧ _))

/-- Under the compiler's 256-word limit, a below-start U32 subtraction
wraps to a large value and cannot be mistaken for an observed word. -/
theorem unsigned_range (slot start width : UInt32) (fits : start.toNat + width.toNat ≤ 256) :
    (slot - start).toNat < width.toNat ↔ InCopy start.toNat width.toNat slot.toNat := by
  rw [UInt32.toNat_sub]
  unfold InCopy
  have bound := slot.toNat_lt
  change slot.toNat < 4294967296 at bound
  change (4294967296 - start.toNat + slot.toNat) % 4294967296 < width.toNat ↔ _
  omega

def note (start width slot : Nat) (b : Bounds) : Bounds :=
  if InCopy start width slot then
    ⟨min b.first (slot-start), max b.past (slot-start+1)⟩ else b

def collect (start width : Nat) (slots : List Nat) : Bounds :=
  slots.foldl (fun b s => note start width s b) ⟨width,0⟩

def Valid (width : Nat) (b : Bounds) := b.first ≤ width ∧ b.past ≤ width

def Covers (start slot : Nat) (b : Bounds) := b.first ≤ slot-start ∧ slot-start < b.past

private theorem note_valid (h : Valid width b) : Valid width (note start width s b) := by
  unfold note
  split
  · rename_i fits
    obtain ⟨_, _⟩ := fits
    obtain ⟨_, _⟩ := h
    constructor <;> dsimp <;> omega
  · exact h

private theorem note_keeps (h : Covers start s b) : Covers start s (note start width r b) := by
  unfold note
  split
  · obtain ⟨_, _⟩ := h
    constructor <;> dsimp <;> omega
  · exact h

private theorem note_covers (h : InCopy start width s) : Covers start s (note start width s b) := by
  simp only [note, h, reduceIte, Covers]
  omega

theorem collected (start width : Nat) (slots : List Nat) :
    Valid width (collect start width slots) ∧
      ∀ s ∈ slots, InCopy start width s → Covers start s (collect start width slots) := by
  have go (rest : List Nat) (b : Bounds) (valid : Valid width b) :
      let final := rest.foldl (fun b s => note start width s b) b
      Valid width final ∧ ∀ s, (Covers start s b ∨ s ∈ rest ∧ InCopy start width s) →
        Covers start s final := by
    induction rest generalizing b with
    | nil =>
      exact ⟨valid, fun s h => h.elim id (fun h => False.elim (List.not_mem_nil h.1))⟩
    | cons r rest ih =>
      obtain ⟨final, all⟩ := ih (note start width r b) (note_valid valid)
      refine ⟨final, fun s h => all s ?_⟩
      rcases h with previous | ⟨member, inside⟩
      · exact .inl (note_keeps previous)
      · rcases List.mem_cons.mp member with rfl | later
        · exact .inl (note_covers inside)
        · exact .inr ⟨later, inside⟩
  obtain ⟨valid, all⟩ := go slots ⟨width,0⟩ ⟨Nat.le_refl _, Nat.zero_le _⟩
  exact ⟨valid, fun s member inside => all s (.inr ⟨member, inside⟩)⟩

def full (m : Memory) (src dst origin start width : Nat) : Memory :=
  copyPrefix m (src + 4*origin) (dst + 4*start) (4*width)

def narrow (m : Memory) (src dst origin start : Nat) (b : Bounds) : Memory :=
  full m src dst (origin+b.first) (start+b.first) (b.past-b.first)

/-- Every byte outside the original target remains unchanged. -/
theorem outside (m : Memory) (src dst origin start width p : Nat) (b : Bounds)
    (valid : Valid width b) (away : p < dst + 4*start ∨ dst + 4*(start+width) ≤ p) :
    narrow m src dst origin start b p = full m src dst origin start width p := by
  obtain ⟨first, past⟩ := valid
  have old : ¬(dst+4*start ≤ p ∧ p < dst+4*start + 4*width) := by omega
  have new : ¬(dst+4*(start+b.first) ≤ p ∧
    p < dst+4*(start+b.first) + 4*(b.past-b.first)) := by omega
  simp [narrow, full, copyPrefix, old, new]

/-- For each reported read, the two snapshots agree at all four byte lanes,
including reads outside the original copy or narrower bounding interval. -/
theorem read_preserved (m : Memory) (src dst origin start width : Nat)
    (slots : List Nat) (slot : Nat) (member : slot ∈ slots) (lane : Fin 4) :
    narrow m src dst origin start (collect start width slots) (dst+4*slot+lane) =
      full m src dst origin start width (dst+4*slot+lane) := by
  let b := collect start width slots
  obtain ⟨valid, covered⟩ := collected start width slots
  change narrow _ _ _ _ _ b _ = _
  have small := lane.isLt
  by_cases inside : InCopy start width slot
  · obtain ⟨lo, hi⟩ := covered slot member inside
    change b.first ≤ slot-start at lo
    change slot-start < b.past at hi
    obtain ⟨_, _⟩ := inside
    have new : dst+4*(start+b.first) ≤ dst+4*slot+lane.val ∧
      dst+4*slot+lane.val < dst+4*(start+b.first)+4*(b.past-b.first) := by omega
    have old : dst+4*start ≤ dst+4*slot+lane.val ∧
      dst+4*slot+lane.val < dst+4*start+4*width := by omega
    unfold narrow full copyPrefix
    rw [ite_eq_left new, ite_eq_left old]
    apply congrArg m
    omega
  · apply outside _ _ _ _ _ _ _ _ valid
    unfold InCopy at inside
    omega

theorem word_preserved (m : Memory) (src dst origin start width : Nat)
    (slots : List Nat) (slot : Nat) (member : slot ∈ slots) :
    ReferenceStorage.load (narrow m src dst origin start (collect start width slots)) (dst+4*slot) .word =
      ReferenceStorage.load (full m src dst origin start width) (dst+4*slot) .word := by
  funext lane
  exact read_preserved _ _ _ _ _ _ _ _ member lane

def rows (t : Tape) := (List.range ((t.size-1)/7)).map (fun i => (i+1)*7)

def unusedProjection (t : Tape) (p result : Nat) : Bool :=
  p != result && (rows t).all fun r => r == p || !RecordOverwrite.usesOwner t RecordOverwrite.cachedMask r p

/-- Outer none declines trimming, inner none denotes an allowed non-read. -/
def access (t : Tape) (copy dest source result r : Nat) : Option (Option Nat) := Id.run do
  if r == copy || r == dest || !RecordOverwrite.usesOwner t RecordOverwrite.cachedMask r dest then return some none
  let op := word t r
  if word t (r+1) != dest then return none
  if op == 48 then return if unusedProjection t r result then some none else none
  if op == 13 || op == 53 then
    if dest == source || (word t 6 &&& 1) != 0 then return none
    return some (some (word t (r+2)))
  return if op == 12 && word t (r+2) != dest then some none else none

private def gather (f : Nat → Option (Option Nat)) : List Nat → Option (List Nat)
  | [] => some []
  | r :: rs => do
    let observed ← f r
    let remaining ← gather f rs
    return observed.toList ++ remaining

private theorem gather_member {f : Nat → Option (Option Nat)} {rs xs : List Nat}
    (result : gather f rs = some xs) (member : r ∈ rs) (load : f r = some (some slot)) :
    slot ∈ xs := by
  induction rs generalizing xs with
  | nil => simp at member
  | cons a tail ih =>
    cases h : f a with
    | none => simp [gather, h] at result
    | some observed =>
      cases g : gather f tail with
      | none => simp [gather, h, g] at result
      | some remaining =>
        have eq : observed.toList ++ remaining = xs := by simpa [gather, h, g] using result
        rw [← eq, List.mem_append]
        rcases List.mem_cons.mp member with rfl | later
        · rw [load] at h
          cases h
          exact .inl (by simp)
        · exact .inr (ih g later)

def candidate (t : Tape) (copy result : Nat) : Option (List Nat) := do
  let dest := word t (copy+1)
  let src := word t (copy+2)
  if word t dest != 8 || word t src != 8 || dest == result then none else
  let dw := word t (dest+1)
  let sw := word t (src+1)
  let ext := Extent.unpack ((t[copy+6]?.getD 0).toBitVec)
  let d := ext.position.toNat
  let s := ext.origin.toNat
  let w := ext.words.toNat
  if dw > 256 || sw > 256 || d+w > dw || s+w > sw then none else
  let safe := (rows t).all fun r =>
    !(min dest src < r && r < copy && [4,14,20,21,22,23,25,28].contains (word t r))
  if !safe then none else gather (access t copy dest src result) (rows t)

theorem candidate_reads {t : Tape} {copy result : Nat} {observed : List Nat}
    (accepted : candidate t copy result = some observed) {r slot : Nat} (member : r ∈ rows t)
    (load : access t copy (word t (copy+1)) (word t (copy+2)) result r = some (some slot)) :
    slot ∈ observed := by
  simp only [candidate] at accepted
  split at accepted <;> try contradiction
  split at accepted <;> try contradiction
  split at accepted <;> try contradiction
  exact gather_member accepted member load

def adjusted (ext : Extent) (b : Bounds) : Extent :=
  ⟨BitVec.ofNat 32 (ext.position.toNat+b.first), BitVec.ofNat 32 (ext.origin.toNat+b.first),
   BitVec.ofNat 32 (b.past-b.first)⟩

def packBounds (ext : Extent) (b : Bounds) : UInt32 :=
  if b.past == 0 then 0 else UInt32.ofBitVec (adjusted ext b).pack

def packedExtent (t : Tape) (copy result : Nat) : UInt32 :=
  let original := t[copy+6]?.getD 0
  match candidate t copy result with
  | none => original
  | some slots =>
    let ext := Extent.unpack original.toBitVec
    packBounds ext (collect ext.position.toNat ext.words.toNat slots)

def applyPacked (m : Memory) (src dst : Nat) (packed : UInt32) : Memory :=
  let e := Extent.unpack packed.toBitVec
  full m src dst e.origin.toNat e.position.toNat e.words.toNat

private theorem adjusted_exact (ext : Extent) (b : Bounds)
    (valid : Valid ext.words.toNat b) (dw : ext.position.toNat+ext.words.toNat ≤ 256)
    (sw : ext.origin.toNat+ext.words.toNat ≤ 256) :
    let a := adjusted ext b
    a.fits ∧ a.position.toNat = ext.position.toNat+b.first ∧
      a.origin.toNat = ext.origin.toNat+b.first ∧ a.words.toNat = b.past-b.first := by
  obtain ⟨lo, hi⟩ := valid
  have h₁ : ext.position.toNat+b.first < 2^32 := by omega
  have h₂ : ext.origin.toNat+b.first < 2^32 := by omega
  have h₃ : b.past-b.first < 2^32 := by omega
  change ((_ : BitVec 32).toNat < 512 ∧ (_ : BitVec 32).toNat < 512 ∧ (_ : BitVec 32).toNat < 512) ∧ _
  simp only [adjusted, BitVec.toNat_ofNat, Nat.mod_eq_of_lt h₁, Nat.mod_eq_of_lt h₂, Nat.mod_eq_of_lt h₃]
  have d := Nat.le_trans (Nat.add_le_add_left lo ext.position.toNat) dw
  have s := Nat.le_trans (Nat.add_le_add_left lo ext.origin.toNat) sw
  have n := Nat.le_trans (Nat.sub_le b.past b.first) (Nat.le_trans hi (Nat.le_trans (Nat.le_add_left _ _) dw))
  exact ⟨⟨by omega, by omega, by omega⟩, trivial, trivial, trivial⟩

theorem apply_packed_bounds (m : Memory) (src dst : Nat) (ext : Extent) (b : Bounds)
    (valid : Valid ext.words.toNat b) (dw : ext.position.toNat+ext.words.toNat ≤ 256)
    (sw : ext.origin.toNat+ext.words.toNat ≤ 256) :
    applyPacked m src dst (packBounds ext b) = narrow m src dst ext.origin.toNat ext.position.toNat b := by
  obtain ⟨fits, position, origin, count⟩ := adjusted_exact ext b valid dw sw
  by_cases zero : b.past = 0
  · funext p
    change applyPacked _ _ _ _ p = _
    simp [packBounds, zero, applyPacked, Extent.unpack, narrow, full, copyPrefix, show ∀ n : Nat, ¬(n ≤ p ∧ p < n) by omega]
  · simp only [packBounds, beq_iff_eq, zero, reduceIte, applyPacked, UInt32.toBitVec_ofBitVec,
      Extent.unpack_pack fits, position, origin, count, narrow]

theorem candidate_bounds {t : Tape} {copy result : Nat} {slots : List Nat}
    (ok : candidate t copy result = some slots) :
    let ext := Extent.unpack (t[copy+6]?.getD 0).toBitVec
    ext.position.toNat+ext.words.toNat ≤ 256 ∧ ext.origin.toNat+ext.words.toNat ≤ 256 := by
  simp only [candidate] at ok
  split at ok <;> try contradiction
  split at ok <;> try contradiction
  rename_i good
  simp only [Bool.or_eq_true, decide_eq_true_eq, not_or, Nat.not_lt] at good
  exact ⟨Nat.le_trans good.1.2 good.1.1.1, Nat.le_trans good.2 good.1.1.2⟩

/-- A word read from an accepted tape sees exactly the bytes of the full
runtime copy, after decoding the actual descriptor returned by the pass. -/
theorem packed_read_preserved {t : Tape} {copy result r slot : Nat} {slots : List Nat}
    (ok : candidate t copy result = some slots) (listed : r ∈ rows t)
    (load : access t copy (word t (copy+1)) (word t (copy+2)) result r = some (some slot))
    (m : Memory) (src dst : Nat) :
    ReferenceStorage.load (applyPacked m src dst (packedExtent t copy result)) (dst+4*slot) .word =
      ReferenceStorage.load (applyPacked m src dst (t[copy+6]?.getD 0)) (dst+4*slot) .word := by
  let ext := Extent.unpack (t[copy+6]?.getD 0).toBitVec
  have size := candidate_bounds ok
  have valid := (collected ext.position.toNat ext.words.toNat slots).1
  simp only [packedExtent, ok]
  rw [apply_packed_bounds _ _ _ ext _ valid size.1 size.2]
  exact word_preserved _ _ _ _ _ _ _ _ (candidate_reads ok listed load)

/-- A private object may subsequently be mutated and read under control
flow that depends on previous reads. Only the bytes of skipped words can
differ. The operations below model U32 loads and stores; `choose` describes
all other deterministic scalar computation between them. -/
def Visible (dst start width : Nat) (slots : List Nat) (p : Nat) : Prop :=
  p < dst+4*start ∨ dst+4*(start+width) ≤ p ∨
    ∃ slot ∈ slots, ∃ lane : Fin 4, p = dst+4*slot+lane

def Agree (visible : Nat → Prop) (before after : Memory) :=
  ∀ p, visible p → before p = after p

theorem agree_copies (m : Memory) (src dst origin start width : Nat) (slots : List Nat) :
    Agree (Visible dst start width slots)
      (narrow m src dst origin start (collect start width slots)) (full m src dst origin start width) := by
  intro p visible
  have valid := (collected start width slots).1
  rcases visible with lower | upper | ⟨slot, member, lane, rfl⟩
  · exact outside _ _ _ _ _ _ _ _ valid (.inl lower)
  · exact outside _ _ _ _ _ _ _ _ valid (.inr upper)
  · exact read_preserved _ _ _ _ _ _ _ _ member lane

private theorem agree_store {visible : Nat → Prop} {m n : Memory} (same : Agree visible m n)
    (address : Nat) (value : BitVec 32) :
    Agree visible (RecordStorage.storeWord m address value) (RecordStorage.storeWord n address value) := by
  intro p seen
  by_cases inside : address ≤ p ∧ p < address+4
  · let lane : Fin 4 := ⟨p-address, by omega⟩
    have equal : p = address+lane := by dsimp [lane]; omega
    rw [equal, RecordStorage.storeWord_byte, RecordStorage.storeWord_byte]
  · have away : p < address ∨ address+4 ≤ p := by omega
    rw [RecordStorage.storeWord_outside _ _ _ away, RecordStorage.storeWord_outside _ _ _ away]
    exact same p seen

inductive Access (A O : Type) where
  | load (address : Nat) (resume : BitVec 32 → A)
  | store (address : Nat) (value : BitVec 32) (next : A)
  | finish (observation : O)

def follow (choose : A → Access A O) : Nat → A → Memory → Option O
  | 0, _, _ => none
  | n+1, state, m =>
    match choose state with
    | .load address resume => follow choose n (resume (RecordStorage.loadWord m address)) m
    | .store address value next => follow choose n next (RecordStorage.storeWord m address value)
    | .finish observation => some observation

theorem follow_agree (choose : A → Access A O) (visible : Nat → Prop)
    (reads : ∀ state addr k, choose state = .load addr k → ∀ lane < 4, visible (addr+lane))
    (n : Nat) (state : A) (m m' : Memory) (same : Agree visible m m') :
    follow choose n state m = follow choose n state m' := by
  induction n generalizing state m m' with
  | zero => rfl
  | succ n ih =>
    cases op : choose state with
    | finish obs => simp [follow, op]
    | store addr value next =>
      simpa only [follow, op] using ih next _ _ (agree_store same addr value)
    | load addr k =>
      have equal : RecordStorage.loadWord m addr = RecordStorage.loadWord m' addr := by
        apply RecordStorage.loadWord_congr
        exact fun lane fits => same _ (reads state addr k op lane fits)
      simpa only [follow, op, equal] using ih (k (RecordStorage.loadWord m' addr)) m m' same

theorem packed_follow_preserved {t : Tape} {copy result : Nat} {slots : List Nat}
    (ok : candidate t copy result = some slots) (m : Memory) (src dst : Nat)
    (choose : A → Access A O) (n : Nat) (state : A)
    (reads : let ext := Extent.unpack (t[copy+6]?.getD 0).toBitVec
      ∀ s addr k, choose s = .load addr k → ∀ lane < 4,
        Visible dst ext.position.toNat ext.words.toNat slots (addr+lane)) :
    follow choose n state (applyPacked m src dst (packedExtent t copy result)) =
      follow choose n state (applyPacked m src dst (t[copy+6]?.getD 0)) := by
  let ext := Extent.unpack (t[copy+6]?.getD 0).toBitVec
  have size := candidate_bounds ok
  simp only [packedExtent, ok]
  rw [apply_packed_bounds _ _ _ ext _ (collected _ _ _).1 size.1 size.2]
  exact follow_agree _ _ reads _ _ _ _ (agree_copies _ _ _ _ _ _ _)

/-- Check only the accesses on this execution of the original program. A
    successful store makes all four bytes available to subsequent reads. -/
def safeFollow (choose : A → Access A O) : Nat → (Nat → Prop) → A → Memory → Prop
  | 0, _, _, _ => True
  | n+1, visible, state, m =>
    match choose state with
    | .load addr resume =>
      (∀ lane < 4, visible (addr+lane)) ∧
        safeFollow choose n visible (resume (RecordStorage.loadWord m addr)) m
    | .store addr value next =>
      safeFollow choose n (fun p => visible p ∨ addr ≤ p ∧ p < addr+4) next
        (RecordStorage.storeWord m addr value)
    | .finish _ => True

theorem follow_safe (choose : A → Access A O) (n : Nat) (visible : Nat → Prop)
    (state : A) (original optimized : Memory) (agree : Agree visible optimized original)
    (safe : safeFollow choose n visible state original) :
    follow choose n state optimized = follow choose n state original := by
  induction n generalizing visible state original optimized with
  | zero => rfl
  | succ n ih =>
    cases op : choose state with
    | finish obs => simp [follow, op]
    | load addr k =>
      simp only [safeFollow, op] at safe
      have word : RecordStorage.loadWord optimized addr = RecordStorage.loadWord original addr := by
        apply RecordStorage.loadWord_congr
        exact fun lane h => agree _ (safe.1 lane h)
      simpa only [follow, op, word] using ih _ _ _ _ agree safe.2
    | store addr value next =>
      simp only [safeFollow, op] at safe
      simp only [follow, op]
      apply ih _ _ _ _ _ safe
      intro p seen
      rcases seen with old | ⟨lower, upper⟩
      · exact agree_store agree addr value p old
      · let lane : Fin 4 := ⟨p-addr, by omega⟩
        have atByte : p = addr + lane := by dsimp [lane]; omega
        rw [atByte, RecordStorage.storeWord_byte, RecordStorage.storeWord_byte]

theorem packed_follow_safe {t : Tape} {copy result : Nat} {slots : List Nat}
    (ok : candidate t copy result = some slots) (m : Memory) (src dst : Nat)
    (choose : A → Access A O) (n : Nat) (state : A)
    (safe : let raw := t[copy+6]?.getD 0
      let ext := Extent.unpack raw.toBitVec
      safeFollow choose n (Visible dst ext.position.toNat ext.words.toNat slots) state
        (applyPacked m src dst raw)) :
    follow choose n state (applyPacked m src dst (packedExtent t copy result)) =
      follow choose n state (applyPacked m src dst (t[copy+6]?.getD 0)) := by
  let ext := Extent.unpack (t[copy+6]?.getD 0).toBitVec
  apply follow_safe choose n (Visible dst ext.position.toNat ext.words.toNat slots) _ _ _ _ safe
  have size := candidate_bounds ok
  simp only [packedExtent, ok]
  rw [apply_packed_bounds _ _ _ ext _ (collected _ _ _).1 size.1 size.2]
  exact agree_copies _ _ _ _ _ _ _

end Dewdrop.RegionObservation
