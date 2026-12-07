import Dewdrop.SourceWindow
import Dewdrop.ScalarTapeDump
import Dewdrop.IdentifierHash

/-!
# FNV-1a over production source windows

The model follows dh_source_name_hash64 in runtime/driver/scanner.dew.
Its accumulator starts at the U64 FNV offset basis. A selected window
supplies min(window_remaining, limit-position) bytes, each read in order
and zero-extended before XOR and multiplication. UInt64 multiplication
keeps the low 64 bits. The x86-64 and RV64 Linux wrappers use the same
fold when the current window contains the whole span, and use the Dew
path otherwise. Their machine instructions are outside this model.

File fills use the SourceWindow positional-read contracts. Identifier
collisions below are existential results about UTF-8 names and a model of
an ordered live bucket.
-/

namespace Dewdrop.SourceNameHash

open SourceWindow (Byte Buffer Corpus Reply State Selection)
open ScalarTapeDump (foldFingerprint foldFingerprint_append)

def offsetBasis : UInt64 := 14695981039346656037

def prime : UInt64 := 1099511628211

def step (hash : UInt64) (byte : Byte) : UInt64 :=
  (hash ^^^ byte.toUInt64) * prime

/-- A byte read is zero-extended and XORed before the product is reduced
modulo the U64 range. This is the production FNV-1a step. -/
theorem step_exact (hash : UInt64) (byte : Byte) :
    (step hash byte).toNat = ((hash.toNat ^^^ byte.toNat) * 1099511628211) % 2^64 := by
  rw [step, UInt64.toNat_mul, UInt64.toNat_xor]
  rfl

theorem byte_zero_extend (byte : Byte) : byte.toUInt32.toUInt64 = byte.toUInt64 := by
  exact UInt64.toNat_inj.mp rfl

def rangeBytes (byteAt : Buffer) (first : Nat) : Nat → List Byte
  | 0 => []
  | count + 1 => byteAt first :: rangeBytes byteAt (first + 1) count

/-- With a valid scanner limit, every offset in the modeled span has a byte.
The default is only to make the mathematical byte function total. -/
def immutableByte (sources : Corpus) (position : Nat) : Byte :=
  (sources.byte position).getD 0

def immutableSpan (sources : Corpus) (first limit : Nat) : List Byte :=
  rangeBytes (immutableByte sources) first (limit - first)

theorem immutableByte_defined {sources : Corpus} {position : Nat}
    (wellFormed : sources.WellFormed) (inScope : position < sources.lastStop) :
    sources.byte position = some (immutableByte sources position) := by
  have bounds := Corpus.sourceAt_bounds wellFormed.2.1
    (by rw [wellFormed.1]; omega) (Nat.le_of_lt inScope)
  by_cases separator : position = (sources.sourceAt position).stop
  · have byte := Corpus.byte_separator separator inScope
    simp [immutableByte, byte]
  · have inside : (sources.sourceAt position).start ≤ position ∧
        position < (sources.sourceAt position).stop := ⟨bounds.1, by have := bounds.2; omega⟩
    have byte := Corpus.byte_file wellFormed.2.1 inside
    simp [immutableByte, byte]

private theorem rangeBytes_append (byteAt : Buffer) (first count rest : Nat) :
    rangeBytes byteAt first (count + rest) =
      rangeBytes byteAt first count ++ rangeBytes byteAt (first + count) rest := by
  induction count generalizing first with
  | zero => simp [rangeBytes]
  | succ count ih =>
    rw [show count + 1 + rest = count + rest + 1 by omega]
    simp only [rangeBytes, ih, List.cons_append]
    rw [show first + 1 + count = first + (count + 1) by omega]

private theorem rangeBytes_congr {left right : Buffer} {atLeft atRight count : Nat}
    (same : ∀ i, i < count → left (atLeft + i) = right (atRight + i)) :
    rangeBytes left atLeft count = rangeBytes right atRight count := by
  induction count generalizing atLeft atRight with
  | zero => rfl
  | succ count ih =>
    have first := same 0 (Nat.zero_lt_succ _)
    simp only [Nat.add_zero] at first
    simp only [rangeBytes, first, List.cons.injEq, true_and]
    apply ih
    intro i fits
    simpa [Nat.add_assoc, Nat.add_comm 1 i] using same (i + 1) (by omega)

/-- The inner loop, starting at the byte offset returned by window_pointer.
Each recursive step corresponds to one increment of the byte cursor. -/
def hashChunk (buffer : Buffer) (offset : Nat) (hash : UInt64) : Nat → UInt64
  | 0 => hash
  | count + 1 => hashChunk buffer (offset + 1) (step hash (buffer offset)) count

theorem hashChunk_eq_fold (buffer : Buffer) (offset count : Nat) (hash : UInt64) :
    hashChunk buffer offset hash count = foldFingerprint hash (rangeBytes buffer offset count) := by
  induction count generalizing offset hash with
  | zero => rfl
  | succ count ih =>
    rw [hashChunk, ih, rangeBytes]
    rfl

def Selection.window (selected : Selection) : SourceWindow.Window :=
  selected.state.windows selected.index

private def chunkLength (selected : Selection) (position limit : Nat) : Nat :=
  SourceWindow.scanCount (Selection.window selected) position limit

private def chunkOffset (selected : Selection) (position : Nat) : Nat :=
  SourceWindow.wordOffset position (Selection.window selected).start

private theorem chunkBytes_exact {sources : Corpus} {selected : Selection}
    {position limit : Nat} (wellFormed : sources.WellFormed)
    (sound : selected.state.Sound sources) (limitFits : limit ≤ sources.lastStop)
    (pending : position < limit) (hit : (Selection.window selected).hit position) :
    let count := chunkLength selected position limit
    0 < count ∧ position + count ≤ limit ∧
      rangeBytes (Selection.window selected).buffer (chunkOffset selected position) count =
        rangeBytes (immutableByte sources) position count := by
  have wordFits := wellFormed.2.2
  have posFits : position < 2^32 := by omega
  obtain ⟨positive, _, limitBound, exactBytes⟩ :=
    SourceWindow.scan_chunk_correct wordFits (sound selected.index) posFits pending hit
  refine ⟨positive, limitBound, rangeBytes_congr ?_⟩
  intro i within
  simp only [immutableByte, exactBytes i within, Option.getD_some]
  rfl

/-- The loop increment is exact in U32 because the clipped chunk does not
advance past the caller's (representable) exclusive limit. -/
theorem chunk_position_word_exact {position count limit : Nat}
    (within : position + count ≤ limit) (limitFits : limit < 2^32) :
    (BitVec.ofNat 32 position + BitVec.ofNat 32 count).toNat = position + count := by
  rw [BitVec.toNat_add]
  change ((position % 2^32 + count % 2^32) % 2^32) = position + count
  rw [Nat.mod_eq_of_lt (by omega : position < 2^32),
    Nat.mod_eq_of_lt (by omega : count < 2^32),
    Nat.mod_eq_of_lt (by omega : position + count < 2^32)]

structure Result where
  hash : UInt64
  state : State
  unused : List Reply

/-- Fuel only makes the outer model structural. A valid chunk consumes at
least one byte, so the original span length suffices. -/
def hashLoop (sources : Corpus) (limit : Nat) :
    Nat → Nat → State → List Reply → UInt64 → Option Result
  | 0, position, state, replies, hash =>
    if position < limit then none else some ⟨hash, state, replies⟩
  | fuel + 1, position, state, replies, hash =>
    if position < limit then do
      let selected ← SourceWindow.select sources position state replies
      let count := chunkLength selected position limit
      if 0 < count then
        let next := hashChunk (Selection.window selected).buffer (chunkOffset selected position) hash count
        hashLoop sources limit fuel (position + count) selected.state selected.unused next
      else none
    else some ⟨hash, state, replies⟩

/-- A finite sequence of successful window selections, with the refill
contract checked at each miss. On a hit the read plan need not consume any
external replies. The constructors follow the outer loop's cursor. -/
inductive ScanPlan (sources : Corpus) (limit : Nat) : Nat → State → List Reply → Prop where
  | done {position state replies} (finished : limit ≤ position) :
      ScanPlan sources limit position state replies
  | chunk {position state replies selected}
      (pending : position < limit) (ready : SourceWindow.ReadReady sources position state replies)
      (picked : SourceWindow.select sources position state replies = some selected)
      (rest : ScanPlan sources limit (position + chunkLength selected position limit)
        selected.state selected.unused) :
      ScanPlan sources limit position state replies

theorem hashLoop_exact {sources : Corpus} {position limit : Nat} {state : State}
    {replies : List Reply} (plan : ScanPlan sources limit position state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (limitFits : limit ≤ sources.lastStop) (fuel : Nat) (enough : limit - position ≤ fuel)
    (hash : UInt64) :
    ∃ result, hashLoop sources limit fuel position state replies hash = some result ∧
      result.hash = foldFingerprint hash (immutableSpan sources position limit) ∧
      result.state.Sound sources := by
  induction plan generalizing fuel hash with
  | @done position state replies finished =>
    have noBytes : limit - position = 0 := Nat.sub_eq_zero_of_le finished
    refine ⟨⟨hash, state, replies⟩, ?_, ?_, sound⟩
    · cases fuel <;> simp [hashLoop, Nat.not_lt_of_ge finished]
    · simp [immutableSpan, noBytes, rangeBytes, foldFingerprint]
  | @chunk position state replies selected pending ready picked _ ih =>
    obtain ⟨checked, chosen, nextSound, _, hit, _⟩ :=
      SourceWindow.select_sound wellFormed sound (by omega) ready
    have same := Option.some.inj (picked.symm.trans chosen)
    subst checked
    obtain ⟨positive, inLimit, exactBytes⟩ :=
      chunkBytes_exact wellFormed nextSound limitFits pending hit
    cases fuel with
    | zero => omega
    | succ fuel =>
      let count := chunkLength selected position limit
      let next := hashChunk (Selection.window selected).buffer (chunkOffset selected position) hash count
      have restFuel : limit - (position + count) ≤ fuel := by
        change 0 < count at positive
        omega
      obtain ⟨result, completed, exactHash, finalSound⟩ := ih nextSound fuel restFuel next
      refine ⟨result, ?_, ?_, finalSound⟩
      · rw [hashLoop, ite_eq_left pending, picked]
        change (if 0 < count then
          hashLoop sources limit fuel (position + count) selected.state selected.unused next
          else none) = _
        rw [ite_eq_left positive]
        exact completed
      · have split : limit - position = count + (limit - (position + count)) := by
          change position + count ≤ limit at inLimit
          omega
        have nextHash : next = foldFingerprint hash (rangeBytes (immutableByte sources) position count) := by
          dsimp only [next]
          rw [hashChunk_eq_fold, exactBytes]
        rw [exactHash, nextHash, immutableSpan, immutableSpan, split, rangeBytes_append,
          foldFingerprint_append]

def hash64 (sources : Corpus) (first limit : Nat) (state : State)
    (replies : List Reply) : Option Result :=
  hashLoop sources limit (limit - first) first state replies offsetBasis

theorem hash64_exact {sources : Corpus} {first limit : Nat} {state : State} {replies : List Reply}
    (plan : ScanPlan sources limit first state replies) (wellFormed : sources.WellFormed)
    (sound : state.Sound sources) (limitFits : limit ≤ sources.lastStop) :
    ∃ result, hash64 sources first limit state replies = some result ∧
      result.hash = foldFingerprint offsetBasis (immutableSpan sources first limit) ∧
      result.state.Sound sources :=
  hashLoop_exact plan wellFormed sound limitFits _ (Nat.le_refl _) offsetBasis

theorem successfulHash64_exact {sources : Corpus} {first limit : Nat} {state : State}
    {replies : List Reply} {result : Result}
    (plan : ScanPlan sources limit first state replies) (wellFormed : sources.WellFormed)
    (sound : state.Sound sources) (limitFits : limit ≤ sources.lastStop)
    (finished : hash64 sources first limit state replies = some result) :
    result.hash = foldFingerprint offsetBasis (immutableSpan sources first limit) ∧
      result.state.Sound sources := by
  obtain ⟨checked, ran, exactHash, finalSound⟩ := hash64_exact plan wellFormed sound limitFits
  have same := Option.some.inj (finished.symm.trans ran)
  subst checked
  exact ⟨exactHash, finalSound⟩

/-- The single-window branch used by the Linux wrappers has the same result
as the full immutable fold whenever the current window covers the limit. -/
theorem currentWindow_hash_exact {sources : Corpus} {first limit : Nat} {state : State}
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (pending : first < limit) (limitFits : limit ≤ sources.lastStop)
    (hit : (state.windows state.recent).hit first)
    (covered : limit - first ≤ (state.windows state.recent).size -
      SourceWindow.wordOffset first (state.windows state.recent).start) :
    let window := state.windows state.recent
    hashChunk window.buffer (SourceWindow.wordOffset first window.start) offsetBasis (limit - first) =
      foldFingerprint offsetBasis (immutableSpan sources first limit) := by
  let selected : Selection := ⟨state, state.recent, []⟩
  obtain ⟨_, _, bytes⟩ := chunkBytes_exact (selected := selected)
    wellFormed sound limitFits pending hit
  have unclipped : chunkLength selected first limit = limit - first := Nat.min_eq_right covered
  rw [unclipped] at bytes
  change hashChunk (Selection.window selected).buffer (chunkOffset selected first) offsetBasis
    (limit - first) = _
  rw [hashChunk_eq_fold, bytes]
  rfl

theorem hash64_empty (sources : Corpus) (first limit : Nat) (state : State) (replies : List Reply)
    (empty : limit ≤ first) :
    hash64 sources first limit state replies = some ⟨offsetBasis, state, replies⟩ := by
  simp [hash64, Nat.sub_eq_zero_of_le empty, hashLoop, Nat.not_lt_of_ge empty]

def identifierHash (name : String) : UInt64 :=
  foldFingerprint offsetBasis name.toUTF8.data.toList

/-- If the immutable span spells this UTF-8 name, the compiler's window
hash returns exactly the identifier hash used below. -/
theorem hash64_identifier {sources : Corpus} {first limit : Nat} {state : State}
    {replies : List Reply} {name : String}
    (plan : ScanPlan sources limit first state replies) (wellFormed : sources.WellFormed)
    (sound : state.Sound sources) (limitFits : limit ≤ sources.lastStop)
    (spelling : immutableSpan sources first limit = name.toUTF8.data.toList) :
    ∃ result, hash64 sources first limit state replies = some result ∧
      result.hash = identifierHash name := by
  obtain ⟨result, ran, exactHash, _⟩ := hash64_exact plan wellFormed sound limitFits
  exact ⟨result, ran, by rw [exactHash, spelling]; rfl⟩

theorem identifier_hash_collision :
    ∃ left right : String,
      ScalarSourceText.isExportIdentifier left = true ∧
      ScalarSourceText.isExportIdentifier right = true ∧
      left ≠ right ∧ identifierHash left = identifierHash right :=
  IdentifierHash.valid_identifier_collision identifierHash

/-- A same-hash candidate can hide the requested UTF-8 name in an ordered
live bucket. This is an existence theorem, with no exhibited collision or
executed source program. -/
theorem identifier_hash_wrong_binding :
    ∃ earlier requested : IdentifierHash.Binding Nat,
      ScalarSourceText.isExportIdentifier earlier.name = true ∧
      ScalarSourceText.isExportIdentifier requested.name = true ∧
      earlier.name ≠ requested.name ∧ earlier.value ≠ requested.value ∧
      IdentifierHash.hashLookup identifierHash requested.name [earlier, requested] = some earlier ∧
      IdentifierHash.filteredLookup identifierHash requested.name [earlier, requested] = some requested :=
  IdentifierHash.hashLookup_wrong_binding identifierHash

private def boundarySource : Corpus :=
  .last ⟨0, 32770, .embedded, fun i => if i = 32767 then 97 else if i = 32768 then 98 else 255⟩

/-- Two bytes in two windows, with the final byte in the second window
excluded by the exclusive hash limit. -/
theorem hash_boundary_example :
    (hash64 boundarySource 32767 32769 State.initial []).map Result.hash =
      some (identifierHash "ab") := by decide

end Dewdrop.SourceNameHash
