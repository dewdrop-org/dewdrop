import Dewdrop.SourceNameEqual
import Dewdrop.IdentifierIndex

/-! Open addressing for the named-field and variant collectors. A source span
denotes its immutable bytes. Field rows may store its two words in reverse
order to carry the mutable flag. Variants store them in forward order. -/
namespace Dewdrop.MemberNames

open SourceWindow (Word Corpus State Reply)
open SourceNameEqual (SpanPlan CompareResult sameName)
open SourceNameHash (immutableSpan)

abbrev Span := Word × Word
abbrev Cell := Option Span × Nat

def encode (span : Span) (mutableFlag : Bool) : Span :=
  if mutableFlag then (span.2, span.1) else span

def decode (row : Span) : Span := if row.1 > row.2 then (row.2, row.1) else row

theorem decode_encode (s : Span) (nonempty : s.1 < s.2) (mutableFlag : Bool) :
    decode (encode s mutableFlag) = s ∧
      decide ((encode s mutableFlag).1 > (encode s mutableFlag).2) = mutableFlag := by
  have ordered : s.1 ≤ s.2 := by change s.1.toNat ≤ s.2.toNat; exact Nat.le_of_lt nonempty
  have forward : ¬s.2 < s.1 := by change ¬s.2.toNat < s.1.toNat; exact Nat.not_lt.mpr ordered
  cases mutableFlag <;> simp [decode, encode, nonempty, forward]

def home (hash : Word) : Nat := ((hash ^^^ (hash >>> 16)) &&& 511).toNat

theorem home_eq_mod (hash : Word) :
    home hash = (hash ^^^ (hash >>> 16)).toNat % 512 := by
  simp only [home, BitVec.toNat_and]
  exact Nat.and_two_pow_sub_one_eq_mod _ 9

def layout (table : Nat → Option Span) (hash : Word) : List Cell :=
  (IdentifierIndex.slots 512 (home hash)).map fun slot => (table slot, slot)

theorem visits_every_slot (table : Nat → Option Span) (hash : Word) (slot : Nat) :
    (table slot, slot) ∈ layout table hash ↔ slot < 512 := by
  have order : (IdentifierIndex.slots 512 (home hash)).Perm (List.range 512) := by
    unfold IdentifierIndex.slots
    exact (List.perm_append_comm).trans (by rw [List.take_append_drop])
  simp [layout, order.mem_iff]

def spelling (sources : Corpus) (s : Span) := immutableSpan sources s.1.toNat s.2.toNat

/-- Specification: stop at the first empty slot or duplicate spelling. -/
def exactProbe (sources : Corpus) (query : Span) : List Cell → Option (Nat × Bool)
  | [] => none
  | (none, slot) :: _ => some (slot, false)
  | (some row, slot) :: tail =>
    if spelling sources query = spelling sources (decode row) then some (slot, true)
    else exactProbe sources query tail

theorem stops_at_or_before_hole (sources : Corpus) (query : Span) (cells : List Cell)
    (hole : (none, slot) ∈ cells) : (exactProbe sources query cells).isSome := by
  induction cells with
  | nil => simp at hole
  | cons head tail ih =>
    obtain ⟨row, idx⟩ := head
    cases row with
    | none => rfl
    | some row =>
      simp only [List.mem_cons, Prod.mk.injEq, reduceCtorEq, false_and, false_or] at hole
      simp only [exactProbe]
      split <;> first | rfl | exact ih hole

/-- The physical walk threads the scanner's two windows and unread replies
through each unsuccessful comparison, using the original extent pair. -/
def scan (sources : Corpus) (q : Span) : List Cell → State → List Reply → Option (Nat × Bool)
  | [], _, _ => none
  | (none, slot) :: _, _, _ => some (slot, false)
  | (some row, slot) :: tail, st, replies => do
    let s := decode row
    let result ← sameName sources q.1 q.2 s.1 s.2 st replies
    if result.equal then return (slot, true)
    scan sources q tail result.state result.unused

def Fits (sources : Corpus) (s : Span) := s.1 ≤ s.2 ∧ s.2.toNat ≤ sources.lastStop

/-- A read plan is needed only for occupied slots actually visited. -/
def Ready (sources : Corpus) (q : Span) : List Cell → State → List Reply → Prop
  | [], _, _ | (none, _) :: _, _, _ => True
  | (some row, _) :: tail, st, replies =>
    let s := decode row
    Fits sources s ∧
    (q.2 - q.1 = s.2 - s.1 → q.1 ≠ s.1 →
      SpanPlan sources q.1.toNat s.1.toNat (q.2 - q.1).toNat 0 st replies) ∧
    ∀ result, sameName sources q.1 q.2 s.1 s.2 st replies = some result →
      result.equal = false → Ready sources q tail result.state result.unused

theorem scan_exact {sources : Corpus} (wf : sources.WellFormed) (q : Span) (qFits : Fits sources q)
    (cells : List Cell) (st : State) (replies : List Reply) (sound : st.Sound sources)
    (ready : Ready sources q cells st replies) :
    scan sources q cells st replies = exactProbe sources q cells := by
  induction cells generalizing st replies with
  | nil => rfl
  | cons head tail ih =>
    obtain ⟨row, slot⟩ := head
    cases row with
    | none => rfl
    | some row =>
      obtain ⟨fits, plan, rest⟩ := ready
      obtain ⟨result, ran, nextSound, eq⟩ := SourceNameEqual.sameName_exact
        wf sound qFits.1 fits.1 qFits.2 fits.2 plan
      change (result.equal = true ↔ spelling sources q = spelling sources (decode row)) at eq
      cases hit : result.equal with
      | true => simp [scan, ran, hit, exactProbe, eq.mp hit]
      | false =>
        have miss : spelling sources q ≠ spelling sources (decode row) := fun h => by
          have := eq.mpr h
          simp_all
        simp [scan, ran, hit, exactProbe, miss, ih _ _ nextSound (rest result ran hit)]

/-- Both collectors accept at most 256 entries in their 512-cell table.
If every occupied slot was filled by one of those entries, an empty slot
exists and the production-shaped scanner walk returns a decision. -/
theorem collector_stops {sources : Corpus} (wf : sources.WellFormed) (q : Span) (qFits : Fits sources q)
    (table : Nat → Option Span) (hash : Word) (occupied : List Nat) (limit : occupied.length ≤ 256)
    (tracked : ∀ i < 512, table i ≠ none → i ∈ occupied)
    (st : State) (replies : List Reply) (sound : st.Sound sources)
    (ready : Ready sources q (layout table hash) st replies) :
    (scan sources q (layout table hash) st replies).isSome := by
  have hole : ∃ slot < 512, table slot = none := by
    apply Classical.byContradiction
    intro full
    have sub : List.range 512 ⊆ occupied := by
      intro i inRange
      have lt := List.mem_range.mp inRange
      exact tracked i lt (fun empty => full ⟨i, lt, empty⟩)
    have enough := List.nodup_range.length_le_of_subset sub
    simp at enough
    omega
  obtain ⟨slot, lt, empty⟩ := hole
  have member := (visits_every_slot table hash slot).mpr lt
  rw [empty] at member
  rw [scan_exact wf q qFits _ st replies sound ready]
  exact stops_at_or_before_hole _ _ _ member

end Dewdrop.MemberNames
