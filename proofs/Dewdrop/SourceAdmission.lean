import Dewdrop.SourceSearch
import Dewdrop.LexerComplete

/-!
Admission of seekable inputs and embedded preludes in the compiler driver.
The allocation, descriptor and file-size operations are assumed to succeed.
The arithmetic here retains the U64 extent and the U32 offsets used by
`open_source`, `dh_source_prelude` and the stdin path.
-/
namespace Dewdrop.SourceAdmission

open SourceWindow (Word Corpus Source)

def nextBegin (first : Bool) (previous : Word) : BitVec 64 :=
  if first then 0 else previous.setWidth 64 + 1

def fileAccepted (first : Bool) (previous : Word) (extent : BitVec 64) : Prop :=
  extent < 4294967295#64 ∧ extent + nextBegin first previous < 4294967295#64

def preludeAccepted (index previous bytes : Word) : Prop :=
  index < 2#32 ∧ previous < 4294967294#32 - bytes

theorem nextBegin_exact (first : Bool) (previous : Word) :
    (nextBegin first previous).toNat = if first then 0 else previous.toNat + 1 := by
  cases first
  · simp only [nextBegin, Bool.false_eq_true, ↓reduceIte, BitVec.toNat_add, BitVec.toNat_setWidth]
    have bounded := previous.isLt
    change (previous.toNat % 2^64 + 1) % 2^64 = _
    omega
  · rfl

/-- Even an error value such as all-ones from driver_size cannot slip through
    a wrapping addition. The extent test precedes the sum test. -/
theorem fileAccepted_iff (first : Bool) (previous : Word) (extent : BitVec 64) :
    fileAccepted first previous extent ↔
      extent.toNat + (if first then 0 else previous.toNat + 1) < 4294967295 := by
  let begin := nextBegin first previous
  have beginFits : begin.toNat ≤ 2^32 := by
    rw [show begin = nextBegin first previous from rfl, nextBegin_exact]
    have h := previous.isLt
    split <;> omega
  change extent.toNat < 4294967295 ∧ (extent + begin).toNat < 4294967295 ↔ _
  rw [← nextBegin_exact, BitVec.toNat_add]
  change _ ↔ extent.toNat + begin.toNat < 4294967295
  constructor
  · rintro ⟨small, sum⟩
    rwa [Nat.mod_eq_of_lt (by omega)] at sum
  · intro sum
    exact ⟨by omega, by rwa [Nat.mod_eq_of_lt (by omega)]⟩

/-- Narrowing both `set_source` offsets loses no bits on admission. -/
theorem file_stored_bounds {first : Bool} {previous : Word} {extent : BitVec 64}
    (accepted : fileAccepted first previous extent) :
    ((nextBegin first previous).setWidth 32).toNat = (nextBegin first previous).toNat ∧
    ((nextBegin first previous + extent).setWidth 32).toNat =
      (nextBegin first previous).toNat + extent.toNat := by
  have bound := (fileAccepted_iff ..).mp accepted
  rw [← nextBegin_exact] at bound
  simp only [BitVec.toNat_setWidth, BitVec.toNat_add]
  constructor
  · exact Nat.mod_eq_of_lt (by omega)
  · rw [Nat.mod_eq_of_lt (show (nextBegin first previous).toNat + extent.toNat < 2^64 by omega),
      Nat.mod_eq_of_lt (by omega)]

theorem stdin_accepted (previous : Word) (extent : BitVec 64) :
    fileAccepted true previous extent ↔ extent.toNat < 4294967295 := by
  simp [fileAccepted_iff]

/-- The driver's embedded texts fit below the subtraction threshold. -/
theorem preludeAccepted_iff (index previous bytes : Word) (size : bytes.toNat ≤ 4294967294) :
    preludeAccepted index previous bytes ↔
      index.toNat < 2 ∧ previous.toNat + 1 + bytes.toNat < 4294967295 := by
  change index.toNat < 2 ∧ previous.toNat < (4294967294#32 - bytes).toNat ↔ _
  rw [BitVec.toNat_sub]
  change _ ∧ previous.toNat < (2^32 - bytes.toNat + 4294967294) % 2^32 ↔ _
  omega

theorem prelude_stored_bounds {index previous bytes : Word} (size : bytes.toNat ≤ 4294967294)
    (accepted : preludeAccepted index previous bytes) :
    (previous + 1#32).toNat = previous.toNat + 1 ∧
    (previous + 1#32 + bytes).toNat = previous.toNat + 1 + bytes.toNat := by
  have bound := ((preludeAccepted_iff _ _ _ size).mp accepted).2
  simp only [BitVec.toNat_add]
  change (previous.toNat + 1) % 2^32 = _ ∧ ((previous.toNat + 1) % 2^32 + bytes.toNat) % 2^32 = _
  omega

def appendRecord : Corpus → Source → Corpus
  | .last old, new => .more old (.last new)
  | .more head tail, new => .more head (appendRecord tail new)

@[simp] theorem append_first (corpus : Corpus) (new : Source) :
    (appendRecord corpus new).first = corpus.first := by cases corpus <;> rfl

@[simp] theorem append_stop (corpus : Corpus) (new : Source) :
    (appendRecord corpus new).lastStop = new.stop := by
  induction corpus with
  | last => rfl
  | more head tail ih => exact ih

@[simp] theorem append_records (corpus : Corpus) (new : Source) :
    (appendRecord corpus new).records = corpus.records ++ [new] := by
  induction corpus with
  | last => rfl
  | more head tail ih => simp [appendRecord, Corpus.records, ih]

theorem append_chained {corpus : Corpus} {new : Source} (chain : corpus.Chained)
    (adjacent : new.start = corpus.lastStop + 1) : (appendRecord corpus new).Chained := by
  induction corpus with
  | last => exact ⟨adjacent, trivial⟩
  | more head tail ih => exact ⟨by simpa using chain.1, ih chain.2 adjacent⟩

/-- The installed first record meets the binary-search and window contracts. -/
theorem first_file_wellFormed (previous : Word) (extent : BitVec 64) (content : SourceWindow.Buffer)
    (accepted : fileAccepted true previous extent) :
    (Corpus.last ⟨0, extent.toNat, .file, content⟩).WellFormed := by
  have bound := (stdin_accepted ..).mp accepted
  exact ⟨rfl, trivial, by change 0 + extent.toNat < 2^32; omega⟩

theorem append_wellFormed {corpus : Corpus} {new : Source} (formed : corpus.WellFormed)
    (adjacent : new.start = corpus.lastStop + 1) (fits : new.stop < 4294967295) :
    (appendRecord corpus new).WellFormed :=
  ⟨by simpa using formed.1, append_chained formed.2.1 adjacent, by rw [append_stop]; omega⟩

theorem append_file_wellFormed {corpus : Corpus} (formed : corpus.WellFormed)
    (extent : BitVec 64) (content : SourceWindow.Buffer)
    (accepted : fileAccepted false (BitVec.ofNat 32 corpus.lastStop) extent) :
    (appendRecord corpus ⟨corpus.lastStop + 1, extent.toNat, .file, content⟩).WellFormed := by
  have bound := (fileAccepted_iff ..).mp accepted
  simp only [Bool.false_eq_true, ↓reduceIte, BitVec.toNat_ofNat, Nat.mod_eq_of_lt formed.2.2] at bound
  apply append_wellFormed formed rfl
  change corpus.lastStop + 1 + extent.toNat < 4294967295
  omega

theorem append_prelude_wellFormed {corpus : Corpus} (formed : corpus.WellFormed)
    (index bytes : Word) (size : bytes.toNat ≤ 4294967294) (content : SourceWindow.Buffer)
    (accepted : preludeAccepted index (BitVec.ofNat 32 corpus.lastStop) bytes) :
    (appendRecord corpus ⟨corpus.lastStop + 1, bytes.toNat, .embedded, content⟩).WellFormed := by
  have bound := ((preludeAccepted_iff _ _ _ size).mp accepted).2
  simp only [BitVec.toNat_ofNat, Nat.mod_eq_of_lt formed.2.2] at bound
  exact append_wellFormed formed rfl bound

/-- The first record is inline. On admitting another record, the old
    extra-record count plus one is exactly the old total record count.
    Both the increment and the 32-byte-stride allocation size are exact. -/
theorem make_source_extent {corpus : Corpus} {new : Source} (formed : corpus.WellFormed)
    (adjacent : new.start = corpus.lastStop + 1) (fits : new.stop < 4294967295) :
    let used := BitVec.ofNat 32 (corpus.records.length - 1)
    (used + 1#32).toNat = corpus.records.length ∧
      ((used + 1#32).setWidth 64 * 32#64).toNat = corpus.records.length * 32 := by
  have card := SourceSearch.corpus_cardinality formed.2.1
  have nonempty : 0 < corpus.records.length := by cases corpus <;> simp [Corpus.records]
  unfold Source.stop at fits
  dsimp
  simp only [BitVec.toNat_add, BitVec.toNat_ofNat, BitVec.toNat_setWidth]
  change ((corpus.records.length - 1) % 2^32 + 1) % 2^32 = _ ∧
    ((((corpus.records.length - 1) % 2^32 + 1) % 2^32) % 2^64 * 32) % 2^64 = _
  omega

/-- Binary search in the extended table still selects every previous file
    at every byte or separator that it owned, including an empty file's stop. -/
theorem append_lookup_old {corpus : Corpus} {new old : Source} {position : Word}
    (formed : corpus.WellFormed) (adjacent : new.start = corpus.lastStop + 1)
    (fits : new.stop < 4294967295) (member : old ∈ corpus.records)
    (inside : old.start ≤ position.toNat ∧ position.toNat ≤ old.stop) :
    SourceSearch.runtimeSourceAt (appendRecord corpus new) position = some old :=
  SourceSearch.runtimeSourceAt_inclusive (append_wellFormed formed adjacent fits)
    (by simp [member]) inside

theorem append_lookup_new {corpus : Corpus} {new : Source} {position : Word}
    (formed : corpus.WellFormed) (adjacent : new.start = corpus.lastStop + 1)
    (fits : new.stop < 4294967295)
    (inside : new.start ≤ position.toNat ∧ position.toNat ≤ new.stop) :
    SourceSearch.runtimeSourceAt (appendRecord corpus new) position = some new :=
  SourceSearch.runtimeSourceAt_inclusive (append_wellFormed formed adjacent fits)
    (by simp) inside

theorem append_selection_prefix (corpus : Corpus) (new : Source) (position : Nat)
    (inside : position ≤ corpus.lastStop) :
    (appendRecord corpus new).sourceAt position = corpus.sourceAt position := by
  induction corpus with
  | last old =>
    change position ≤ old.stop at inside
    simp [appendRecord, Corpus.sourceAt, inside]
  | more head tail ih =>
    simp only [appendRecord, Corpus.sourceAt]
    rw [ih inside]

theorem append_byte_prefix {corpus : Corpus} {new : Source} {position : Nat}
    (adjacent : new.start = corpus.lastStop + 1) (inside : position < corpus.lastStop) :
    (appendRecord corpus new).byte position = corpus.byte position := by
  have extended : position < new.stop := by unfold Source.stop; omega
  simp [Corpus.byte, append_selection_prefix _ _ _ (Nat.le_of_lt inside), inside, extended]

theorem append_separator {corpus : Corpus} {new : Source} (formed : corpus.WellFormed)
    (adjacent : new.start = corpus.lastStop + 1) :
    corpus.byte corpus.lastStop = none ∧ (appendRecord corpus new).byte corpus.lastStop = some 10 := by
  refine ⟨Corpus.byte_eof (Nat.le_refl _), Corpus.byte_separator ?_ ?_⟩
  · rw [append_selection_prefix corpus new _ (Nat.le_refl _)]
    have start : corpus.first.start ≤ corpus.lastStop := by rw [formed.1]; omega
    exact Nat.le_antisymm (Corpus.sourceAt_bounds formed.2.1 start (Nat.le_refl _)).2
      (Corpus.sourceAt_stop_le_last _ formed.2.1)
  · rw [append_stop]
    unfold Source.stop
    omega

/-- Retokenizing any bounded slice from the old package after a file or
    prelude is admitted produces exactly the old spans. Layout and malformed
    literals are interpreted with the same exclusive upper bound. -/
theorem append_tokens_prefix {corpus : Corpus} {new : Source} {start limit : Nat}
    (adjacent : new.start = corpus.lastStop + 1) (valid : start ≤ limit) (within : limit ≤ corpus.lastStop) :
    LexerComplete.tokens (fun i => ((appendRecord corpus new).byte i).getD 0) start limit =
      LexerComplete.tokens (fun i => (corpus.byte i).getD 0) start limit := by
  apply LexerComplete.tokens_congr_slice _ _ _ _ valid
  intro i _ before
  rw [append_byte_prefix adjacent (Nat.lt_of_lt_of_le before within)]

/-- The file-end export returns the reserved all-ones word on an interior
    lookup. Its source-table selection and offset check are modeled separately. -/
def fileEnd (corpus : Corpus) (position : Word) : Option Word :=
  (SourceSearch.runtimeSourceAt corpus position).map fun record =>
    if position.toNat = record.start then BitVec.ofNat 32 record.stop else 4294967295#32

theorem fileEnd_at_start {corpus : Corpus} {record : Source} {position : Word}
    (formed : corpus.WellFormed) (member : record ∈ corpus.records)
    (atStart : position.toNat = record.start) :
    fileEnd corpus position = some (BitVec.ofNat 32 record.stop) := by
  have inside : record.start ≤ position.toNat ∧ position.toNat ≤ record.stop := by
    simp [atStart, Source.stop]
  simp [fileEnd, SourceSearch.runtimeSourceAt_inclusive formed member inside, atStart]

theorem fileEnd_inside {corpus : Corpus} {record : Source} {position : Word}
    (formed : corpus.WellFormed) (member : record ∈ corpus.records)
    (afterStart : record.start < position.toNat) (beforeEnd : position.toNat ≤ record.stop) :
    fileEnd corpus position = some 4294967295#32 := by
  simp [fileEnd, SourceSearch.runtimeSourceAt_inclusive formed member ⟨Nat.le_of_lt afterStart, beforeEnd⟩,
    Nat.ne_of_gt afterStart]

/-- Empty files own their start/stop. Even at the last admitted offset,
    their successful end report remains distinguishable from failure. -/
theorem fileEnd_distinguishes_success {corpus : Corpus} {record : Source} {position : Word}
    (formed : corpus.WellFormed) (member : record ∈ corpus.records)
    (atStart : position.toNat = record.start) (extent : record.stop < 4294967295) :
    fileEnd corpus position ≠ some 4294967295#32 := by
  rw [fileEnd_at_start formed member atStart]
  intro equal
  have same := congrArg BitVec.toNat (Option.some.inj equal)
  change record.stop % 2^32 = 4294967295 at same
  omega

end Dewdrop.SourceAdmission
