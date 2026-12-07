import Dewdrop.SourceNameEqual

/-!
# Packed declaration spellings

This follows source_packed_name_buffer, ds_compiler_pack_source_name and
ds_compiler_compare_source_name in the packed declaration scanner. The
helpers validate a word slice once, keep its backing pointer, and walk
clipped source windows. The packer copies exactly the spelling bytes. The
comparator uses that same byte count even when the reserved last word has
padding.

We assume a live, typed whole-array borrow of the U32 module, a mapped
backing allocation independent of the two source windows, and no module
growth or relocation while either helper holds its pointer. Successful
memcpy copies the requested bytes and leaves other bytes alone. Source
refills satisfy the SourceWindow contract. Calls made later may reopen the
word offset against a new base, provided the module preserves the packed
bytes. Indexing the declaration table and maintaining the offset itself
are caller contracts.
-/

namespace Dewdrop.PackedSourceName

open SourceWindow (Corpus Word Buffer State Reply Selection)
open SourceNameHash (immutableByte immutableSpan rangeBytes)
open SourceNameEqual (driverEqual EqualBytes CompareResult)

def packedWordCount (bytes : Word) : Word :=
  (bytes >>> (2 : Nat)) + (if bytes &&& 3#32 = 0 then 0 else 1)

theorem packedWordCount_exact (bytes : Word) :
    (packedWordCount bytes).toNat = (bytes.toNat + 3) / 4 := by
  have size := bytes.isLt
  have low : bytes &&& 3#32 = 0 ↔ bytes.toNat % 4 = 0 := by
    rw [← BitVec.toNat_inj, BitVec.toNat_and]
    change bytes.toNat &&& (2^2 - 1) = 0 ↔ _
    rw [Nat.and_two_pow_sub_one_eq_mod]
  have div : (bytes >>> (2 : Nat)).toNat = bytes.toNat / 4 := by
    rw [BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow]
  by_cases whole : bytes.toNat % 4 = 0
  · have allWords : bytes &&& 3#32 = 0 := low.mpr whole
    rw [packedWordCount, ite_eq_left allWords, BitVec.toNat_add, div]
    change (bytes.toNat / 4 + 0) % 2^32 = _
    omega
  · have extra : bytes &&& 3#32 ≠ 0 := fun same => whole (low.mp same)
    rw [packedWordCount, ite_eq_right extra, BitVec.toNat_add, div]
    change (bytes.toNat / 4 + 1) % 2^32 = _
    omega

theorem packedWordCount_bounds (bytes : Word) :
    bytes.toNat ≤ 4 * (packedWordCount bytes).toNat ∧
      4 * (packedWordCount bytes).toNat < bytes.toNat + 4 := by
  rw [packedWordCount_exact]
  omega

theorem packedWordCount_cap {bytes : Word} (bounded : bytes.toNat ≤ 64) :
    (packedWordCount bytes).toNat ≤ 16 := by
  rw [packedWordCount_exact]
  omega

/-- The capped caller reserves (bytes+3)>>2 words. Its addition cannot wrap
and agrees with the division-and-remainder calculation in the driver. -/
theorem capped_reservation_agrees {bytes : Word} (bounded : bytes.toNat ≤ 64) :
    (bytes + 3#32) >>> (2 : Nat) = packedWordCount bytes := by
  apply BitVec.eq_of_toNat_eq
  rw [BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow, BitVec.toNat_add, packedWordCount_exact]
  change ((bytes.toNat + 3) % 2^32) / 4 = (bytes.toNat + 3) / 4
  rw [Nat.mod_eq_of_lt (by omega)]

/-- Appending the rounded reservation separates consecutive spellings,
even when the first leaves padding in its last word. -/
theorem next_name_disjoint (word : Nat) (bytes : Word) :
    4 * word + bytes.toNat ≤ 4 * (word + (packedWordCount bytes).toNat) := by
  have fits := (packedWordCount_bounds bytes).1
  omega

structure ModuleWords where
  base : Nat
  length : Word
  liveBorrow : Bool

def wordAddress (module : ModuleWords) (word : Word) : BitVec 64 :=
  BitVec.ofNat 64 module.base + (word.setWidth 64 <<< (2 : Nat))

/-- The checked helper first validates the whole-array borrow, then tests
first <= word_count and count <= word_count-first. -/
def checkedView (module : ModuleWords) (word bytes : Word) : Option (BitVec 64) :=
  if module.liveBorrow = true ∧ word ≤ module.length ∧
      packedWordCount bytes ≤ module.length - word then
    some (wordAddress module word)
  else none

private theorem subtract_exact {low high : Word} (ordered : low ≤ high) :
    (high - low).toNat = high.toNat - low.toNat := by
  change low.toNat ≤ high.toNat at ordered
  have lo := low.isLt
  have hi := high.isLt
  rw [BitVec.toNat_sub]
  omega

theorem checkedView_extent {module : ModuleWords} {word bytes : Word} {address : BitVec 64}
    (valid : checkedView module word bytes = some address) :
    module.liveBorrow = true ∧ address = wordAddress module word ∧
      word.toNat + (packedWordCount bytes).toNat ≤ module.length.toNat ∧
      4 * word.toNat + bytes.toNat ≤ 4 * module.length.toNat := by
  unfold checkedView at valid
  split at valid
  · rename_i guards
    have wordFits : word.toNat ≤ module.length.toNat := guards.2.1
    have countFits : (packedWordCount bytes).toNat ≤ (module.length - word).toNat := guards.2.2
    rw [subtract_exact guards.2.1] at countFits
    have packed := (packedWordCount_bounds bytes).1
    exact ⟨guards.1, (Option.some.inj valid).symm, by omega, by omega⟩
  · cases valid

theorem checkedView_reserved {module : ModuleWords} {word bytes : Word}
    (live : module.liveBorrow = true)
    (extent : word.toNat + (packedWordCount bytes).toNat ≤ module.length.toNat) :
    checkedView module word bytes = some (wordAddress module word) := by
  have inWords : word ≤ module.length := by change word.toNat ≤ module.length.toNat; omega
  have toEnd : packedWordCount bytes ≤ module.length - word := by
    change (packedWordCount bytes).toNat ≤ (module.length - word).toNat
    rw [subtract_exact inWords]
    omega
  have guard : module.liveBorrow = true ∧ word ≤ module.length ∧
      packedWordCount bytes ≤ module.length - word := ⟨live, inWords, toEnd⟩
  simp only [checkedView, ite_eq_left guard]

/-- A nonempty checked slice has an exact pointer after native or Wasm
address conversion. An empty slice can have a one-past pointer and makes
no memory access in either source-name loop. -/
theorem checkedView_address {module : ModuleWords} {word bytes : Word} {raw : BitVec 64}
    {addressWidth : Nat} (checked : checkedView module word bytes = some raw)
    (nonempty : 0 < bytes.toNat) (mapped : module.base + 4 * module.length.toNat ≤ 2^addressWidth)
    (widthFits : addressWidth ≤ 64) :
    module.base + 4 * word.toNat + bytes.toNat ≤ 2^addressWidth ∧
      (raw.setWidth addressWidth).toNat = module.base + 4 * word.toNat := by
  obtain ⟨_, rfl, _, inBounds⟩ := checkedView_extent checked
  have limit := Nat.pow_le_pow_right (show 0 < 2 by decide) widthFits
  have wordFits := word.isLt
  refine ⟨by omega, ?_⟩
  simp only [wordAddress, BitVec.toNat_setWidth, BitVec.toNat_add, BitVec.toNat_ofNat,
    BitVec.toNat_shiftLeft, Nat.shiftLeft_eq]
  change (((module.base % 2^64 + word.toNat % 2^64 * 4 % 2^64) % 2^64) %
    2^addressWidth) = _
  rw [Nat.mod_eq_of_lt (show module.base < 2^64 by omega),
    Nat.mod_eq_of_lt (show word.toNat < 2^64 by omega),
    Nat.mod_eq_of_lt (show word.toNat * 4 < 2^64 by omega),
    Nat.mod_eq_of_lt (show module.base + word.toNat * 4 < 2^64 by omega),
    Nat.mod_eq_of_lt (show module.base + word.toNat * 4 < 2^addressWidth by omega)]
  omega

private def selectedWindow (selected : Selection) : SourceWindow.Window :=
  selected.state.windows selected.index

private def chunkBytes (selected : Selection) (first count cursor : Nat) : Nat :=
  min (SourceNameEqual.windowRemaining (selectedWindow selected) (first + cursor)) (count - cursor)

private def windowPayload (selected : Selection) (position : Nat) : Buffer :=
  let window := selectedWindow selected
  fun i => window.buffer (SourceWindow.wordOffset position window.start + i)

private theorem chunk_exact {sources : Corpus} {first count cursor : Nat} {state : State}
    {replies : List Reply} {selected : Selection} (wellFormed : sources.WellFormed)
    (sound : state.Sound sources) (spanFits : first + count ≤ sources.lastStop)
    (pending : cursor < count) (ready : SourceWindow.ReadReady sources (first + cursor) state replies)
    (picked : SourceWindow.select sources (first + cursor) state replies = some selected) :
    let size := chunkBytes selected first count cursor
    selected.state.Sound sources ∧ 0 < size ∧ cursor + size ≤ count ∧
      SourceWindow.wordOffset (first + cursor) (selectedWindow selected).start + size ≤
        (selectedWindow selected).size ∧
      ∀ i, i < size → windowPayload selected (first + cursor) i =
        immutableByte sources (first + cursor + i) := by
  have endFits := wellFormed.2.2
  obtain ⟨chosen, result, nextSound, _, hit, _⟩ :=
    SourceWindow.select_sound wellFormed sound (by omega) ready
  have same := Option.some.inj (result.symm.trans picked)
  subst chosen
  have clipped :
      SourceWindow.scanCount (selectedWindow selected) (first + cursor) (first + count) =
        chunkBytes selected first count cursor := by
    unfold SourceWindow.scanCount chunkBytes SourceNameEqual.windowRemaining
    rw [show first + count - (first + cursor) = count - cursor by omega]
  have relevant := SourceWindow.scan_chunk_correct (limit := first + count)
    endFits (nextSound selected.index) (by omega) (by omega) hit
  have plainClipped :
      SourceWindow.scanCount (selected.state.windows selected.index) (first + cursor) (first + count) =
        chunkBytes selected first count cursor := clipped
  dsimp only at relevant
  rw [plainClipped] at relevant
  obtain ⟨positive, inBuffer, inSpan, sameByte⟩ := relevant
  refine ⟨nextSound, positive, by omega, inBuffer, ?_⟩
  intro i valid
  have byte := sameByte i valid
  simp only [windowPayload, immutableByte, byte, Option.getD_some]
  rfl

/-- The source-window selections whose chunks will actually be visited.
The packer's proceed predicate is always true. Comparison can stop at the
first mismatch, and its later refill contracts are needed only on a match. -/
inductive ScanPlan (sources : Corpus) (first count : Nat) (proceed : Selection → Nat → Bool) :
    Nat → State → List Reply → Prop where
  | done {cursor state replies} (finished : count ≤ cursor) :
      ScanPlan sources first count proceed cursor state replies
  | chunk {cursor state replies selected} (pending : cursor < count)
      (ready : SourceWindow.ReadReady sources (first + cursor) state replies)
      (picked : SourceWindow.select sources (first + cursor) state replies = some selected)
      (more : proceed selected cursor = true →
        ScanPlan sources first count proceed (cursor + chunkBytes selected first count cursor)
          selected.state selected.unused) :
      ScanPlan sources first count proceed cursor state replies

structure PackResult where
  data : Buffer
  windows : State
  unused : List Reply

def packLoop (sources : Corpus) (first count : Nat) :
    Nat → Nat → State → List Reply → Buffer → Option PackResult
  | 0, cursor, state, replies, data =>
    if cursor < count then none else some ⟨data, state, replies⟩
  | fuel + 1, cursor, state, replies, data =>
    if cursor < count then do
      let selected ← SourceWindow.select sources (first + cursor) state replies
      let size := chunkBytes selected first count cursor
      if 0 < size then
        let copied := SourceWindow.writeRange data cursor size (windowPayload selected (first + cursor))
        packLoop sources first count fuel (cursor + size) selected.state selected.unused copied
      else none
    else some ⟨data, state, replies⟩

theorem packLoop_exact {sources : Corpus} {first count cursor : Nat} {state : State}
    {replies : List Reply} (plan : ScanPlan sources first count (fun _ _ => true) cursor state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (spanFits : first + count ≤ sources.lastStop) (fuel : Nat) (enough : count - cursor ≤ fuel)
    (data : Buffer) (prior : ∀ i, i < cursor → data i = immutableByte sources (first + i)) :
    ∃ result, packLoop sources first count fuel cursor state replies data = some result ∧
      result.windows.Sound sources ∧
      (∀ i, i < count → result.data i = immutableByte sources (first + i)) ∧
      ∀ i, count ≤ i → result.data i = data i := by
  induction plan generalizing fuel data with
  | @done cursor state replies finished =>
    exact ⟨⟨data, state, replies⟩, by cases fuel <;> simp [packLoop, Nat.not_lt_of_ge finished],
      sound, fun i valid => prior i (by omega), fun _ _ => rfl⟩
  | @chunk cursor state replies selected pending ready picked _ ih =>
    obtain ⟨nextSound, positive, bounded, _, source⟩ :=
      chunk_exact wellFormed sound spanFits pending ready picked
    cases fuel with
    | zero => omega
    | succ fuel =>
      let size := chunkBytes selected first count cursor
      let copied := SourceWindow.writeRange data cursor size (windowPayload selected (first + cursor))
      have extended : ∀ i, i < cursor + size → copied i = immutableByte sources (first + i) := by
        intro i inside
        by_cases fresh : cursor ≤ i
        · have inWrite : cursor ≤ i ∧ i < cursor + size := ⟨fresh, inside⟩
          have atByte : first + cursor + (i - cursor) = first + i := by omega
          simpa [copied, SourceWindow.writeRange, inWrite, atByte] using source (i - cursor) (by omega)
        · have excluded : ¬(cursor ≤ i ∧ i < cursor + size) := fun case => fresh case.1
          simp [copied, SourceWindow.writeRange, excluded, prior i (by omega)]
      obtain ⟨result, ran, finalSound, complete, untouched⟩ :=
        ih rfl nextSound fuel (by omega) copied extended
      refine ⟨result, ?_, finalSound, complete, ?_⟩
      · rw [packLoop, ite_eq_left pending, picked]
        change (if 0 < size then
          packLoop sources first count fuel (cursor + size) selected.state selected.unused copied
          else none) = _
        rwa [ite_eq_left positive]
      · intro i beyond
        have outside : ¬(cursor ≤ i ∧ i < cursor + size) := by omega
        simpa [copied, SourceWindow.writeRange, outside] using untouched i beyond

def packName (sources : Corpus) (module : ModuleWords) (word first count : Word)
    (state : State) (replies : List Reply) (data : Buffer) : Option PackResult := do
  let _ ← checkedView module word count
  packLoop sources first.toNat count.toNat count.toNat 0 state replies data

theorem packName_exact {sources : Corpus} {module : ModuleWords} {word first count : Word}
    {state : State} {replies : List Reply} {data : Buffer} {raw : BitVec 64}
    (checked : checkedView module word count = some raw)
    (ready : ScanPlan sources first.toNat count.toNat (fun _ _ => true) 0 state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (spanFits : first.toNat + count.toNat ≤ sources.lastStop) :
    ∃ result, packName sources module word first count state replies data = some result ∧
      result.windows.Sound sources ∧
      (∀ i, i < count.toNat → result.data i = immutableByte sources (first.toNat + i)) ∧
      ∀ i, count.toNat ≤ i → result.data i = data i := by
  obtain ⟨result, ran, complete⟩ :=
    packLoop_exact ready wellFormed sound spanFits count.toNat (by omega) data (by simp)
  exact ⟨result, by simp [packName, checked, ran], complete⟩

def matchChunk (packed : Buffer) (first count : Nat) (selected : Selection) (cursor : Nat) : Bool :=
  driverEqual (windowPayload selected (first + cursor)) packed 0 cursor (chunkBytes selected first count cursor)

def compareLoop (sources : Corpus) (first count : Nat) (packed : Buffer) :
    Nat → Nat → State → List Reply → Option CompareResult
  | 0, cursor, state, replies =>
    if cursor < count then none else some ⟨true, state, replies⟩
  | fuel + 1, cursor, state, replies =>
    if cursor < count then do
      let selected ← SourceWindow.select sources (first + cursor) state replies
      let size := chunkBytes selected first count cursor
      if 0 < size then
        if matchChunk packed first count selected cursor then
          compareLoop sources first count packed fuel (cursor + size) selected.state selected.unused
        else some ⟨false, selected.state, selected.unused⟩
      else none
    else some ⟨true, state, replies⟩

private theorem compare_split (sources : Corpus) (packed : Buffer) (first count cursor size : Nat)
    (within : cursor + size ≤ count) :
    EqualBytes (immutableByte sources) packed (first + cursor) cursor (count - cursor) ↔
      EqualBytes (immutableByte sources) packed (first + cursor) cursor size ∧
      EqualBytes (immutableByte sources) packed (first + (cursor + size)) (cursor + size)
        (count - (cursor + size)) := by
  constructor
  · intro all
    exact ⟨fun i fits => all i (by omega), fun i fits => by
      simpa only [Nat.add_assoc] using all (size + i) (by omega)⟩
  · rintro ⟨head, tail⟩ i fits
    by_cases inHead : i < size
    · exact head i inHead
    · have offset : size + (i - size) = i := by omega
      simpa only [Nat.add_assoc, offset] using tail (i - size) (by omega)

theorem compareLoop_exact {sources : Corpus} {first count cursor : Nat} {state : State}
    {replies : List Reply} {packed : Buffer}
    (plan : ScanPlan sources first count (matchChunk packed first count) cursor state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (spanFits : first + count ≤ sources.lastStop) (fuel : Nat) (enough : count - cursor ≤ fuel) :
    ∃ result, compareLoop sources first count packed fuel cursor state replies = some result ∧
      result.state.Sound sources ∧
      (result.equal = true ↔ EqualBytes (immutableByte sources) packed (first + cursor) cursor (count - cursor)) := by
  induction plan generalizing fuel with
  | @done cursor state replies finished =>
    exact ⟨⟨true, state, replies⟩, by cases fuel <;> simp [compareLoop, Nat.not_lt_of_ge finished],
      sound, by simp [EqualBytes, Nat.sub_eq_zero_of_le finished]⟩
  | @chunk cursor state replies selected pending ready picked _ ih =>
    obtain ⟨nextSound, positive, bounded, _, source⟩ :=
      chunk_exact wellFormed sound spanFits pending ready picked
    let size := chunkBytes selected first count cursor
    have split := compare_split sources packed first count cursor size bounded
    have exact : matchChunk packed first count selected cursor = true ↔
        EqualBytes (immutableByte sources) packed (first + cursor) cursor size := by
      rw [matchChunk, SourceNameEqual.driverEqual_exact]
      constructor
      · intro agrees i valid
        exact (source i valid).symm.trans (by simpa only [Nat.zero_add] using agrees i valid)
      · intro agrees i valid
        simpa only [Nat.zero_add, source i valid] using agrees i valid
    cases fuel with
    | zero => omega
    | succ fuel =>
      have outer :
          compareLoop sources first count packed (fuel + 1) cursor state replies =
            if matchChunk packed first count selected cursor then
              compareLoop sources first count packed fuel (cursor + size) selected.state selected.unused
            else some ⟨false, selected.state, selected.unused⟩ := by
        rw [compareLoop, ite_eq_left pending, picked]
        change (if 0 < size then _ else _) = _
        rw [ite_eq_left positive]
      cases agrees : matchChunk packed first count selected cursor with
      | false =>
        refine ⟨⟨false, selected.state, selected.unused⟩, by rw [outer, agrees]; rfl, nextSound, ?_⟩
        constructor
        · intro impossible
          cases impossible
        · intro all
          have head := exact.mpr (split.mp all).1
          rw [agrees] at head
          cases head
      | true =>
        obtain ⟨result, ran, finalSound, exactTail⟩ := ih agrees nextSound fuel (by omega)
        refine ⟨result, by rw [outer, agrees]; exact ran, finalSound, ?_⟩
        constructor
        · intro complete
          exact split.mpr ⟨exact.mp agrees, exactTail.mp complete⟩
        · intro all
          exact exactTail.mpr (split.mp all).2

abbrev CompareReady (sources : Corpus) (first count : Word) (packed : Buffer)
    (state : State) (replies : List Reply) : Prop :=
  ScanPlan sources first.toNat count.toNat (matchChunk packed first.toNat count.toNat) 0 state replies

def compareName (sources : Corpus) (module : ModuleWords) (word first count : Word)
    (state : State) (replies : List Reply) (packed : Buffer) : Option CompareResult := do
  let _ ← checkedView module word count
  compareLoop sources first.toNat count.toNat packed count.toNat 0 state replies

theorem compareName_exact {sources : Corpus} {module : ModuleWords} {word first count : Word}
    {state : State} {replies : List Reply} {packed : Buffer} {raw : BitVec 64}
    (checked : checkedView module word count = some raw)
    (ready : CompareReady sources first count packed state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (spanFits : first.toNat + count.toNat ≤ sources.lastStop) :
    ∃ result, compareName sources module word first count state replies packed = some result ∧
      result.state.Sound sources ∧
      (result.equal = true ↔ EqualBytes (immutableByte sources) packed first.toNat 0 count.toNat) := by
  obtain ⟨result, ran, finalSound, exact⟩ :=
    compareLoop_exact ready wellFormed sound spanFits count.toNat (by omega)
  exact ⟨result, by simp [compareName, checked, ran], finalSound,
    by simpa only [Nat.add_zero, Nat.sub_zero] using exact⟩

/-- The query comparator reads only the exact packed prefix. Reopening a
declaration word offset whose prefix is preserved gives source-span equality
against the original declaration's spelling. -/
theorem compareName_matches_source {sources : Corpus} {module : ModuleWords}
    {word first storedAt count : Word} {state : State} {replies : List Reply}
    {packed : Buffer} {raw : BitVec 64}
    (checked : checkedView module word count = some raw)
    (ready : CompareReady sources first count packed state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (queryFits : first.toNat + count.toNat ≤ sources.lastStop)
    (stored : ∀ i, i < count.toNat → packed i = immutableByte sources (storedAt.toNat + i)) :
    ∃ result, compareName sources module word first count state replies packed = some result ∧
      result.state.Sound sources ∧
      (result.equal = true ↔ rangeBytes (immutableByte sources) first.toNat count.toNat =
        rangeBytes (immutableByte sources) storedAt.toNat count.toNat) := by
  obtain ⟨result, ran, finalSound, exact⟩ := compareName_exact checked ready wellFormed sound queryFits
  refine ⟨result, ran, finalSound, ?_⟩
  rw [exact, SourceNameEqual.rangeBytes_eq_iff]
  constructor
  · intro equal i fits
    have byte := equal i fits
    simpa only [Nat.zero_add, stored i fits] using byte
  · intro equal i fits
    simpa only [Nat.zero_add, stored i fits] using equal i fits

/-- The ordinary source-spelling branch of probe_symbol after a hash match.
Host-decoded quoted names use a separate comparator. -/
def cappedNameEqual (sources : Corpus) (module : ModuleWords) (word query queryStop first stop : Word)
    (state : State) (replies : List Reply) (packed : Buffer) : Option CompareResult :=
  let count := stop - first
  if queryStop - query ≠ count then some ⟨false, state, replies⟩
  else if count = 0 ∨ query = first then some ⟨true, state, replies⟩
  else if 64 < count.toNat then
    SourceNameEqual.sourceSpansEqual sources query.toNat first.toNat count.toNat state replies
  else compareName sources module word query count state replies packed

structure CandidateReady (sources : Corpus) (module : ModuleWords) (word query queryStop first stop : Word)
    (state : State) (replies : List Reply) (packed : Buffer) : Prop where
  long : queryStop - query = stop - first → 64 < (stop - first).toNat →
    SourceNameEqual.SpanPlan sources query.toNat first.toNat (stop - first).toNat 0 state replies
  short : queryStop - query = stop - first → stop - first ≠ 0 → query ≠ first →
    (stop - first).toNat ≤ 64 →
    ∃ raw, checkedView module word (stop - first) = some raw ∧
      CompareReady sources query (stop - first) packed state replies ∧
      ∀ i, i < (stop - first).toNat → packed i = immutableByte sources (first.toNat + i)

/-- With the caller's stored-offset and immutable-prefix invariant, the
packed path and the >64-byte fallback both refine exact name equality. -/
theorem cappedNameEqual_exact {sources : Corpus} {module : ModuleWords}
    {word query queryStop first stop : Word} {state : State} {replies : List Reply} {packed : Buffer}
    (ready : CandidateReady sources module word query queryStop first stop state replies packed)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (queryOrdered : query ≤ queryStop) (storedOrdered : first ≤ stop)
    (queryFits : queryStop.toNat ≤ sources.lastStop) (storedFits : stop.toNat ≤ sources.lastStop) :
    ∃ result, cappedNameEqual sources module word query queryStop first stop state replies packed =
      some result ∧ result.state.Sound sources ∧
      (result.equal = true ↔ immutableSpan sources query.toNat queryStop.toNat =
        immutableSpan sources first.toNat stop.toNat) := by
  have queryLength := subtract_exact queryOrdered
  have storedLength := subtract_exact storedOrdered
  have queryAsc : query.toNat ≤ queryStop.toNat := queryOrdered
  have storedAsc : first.toNat ≤ stop.toNat := storedOrdered
  by_cases lengths : queryStop - query = stop - first
  · have common := congrArg BitVec.toNat lengths
    have equalGuard : ¬queryStop - query ≠ stop - first := fun mismatch => mismatch lengths
    have querySpan : immutableSpan sources query.toNat queryStop.toNat =
        rangeBytes (immutableByte sources) query.toNat (stop - first).toNat := by
      rw [immutableSpan, ← queryLength, common]
    have storedSpan : immutableSpan sources first.toNat stop.toNat =
        rangeBytes (immutableByte sources) first.toNat (stop - first).toNat := by
      rw [immutableSpan, storedLength]
    have queryRoom : query.toNat + (stop - first).toNat ≤ sources.lastStop := by omega
    have storedRoom : first.toNat + (stop - first).toNat ≤ sources.lastStop := by omega
    by_cases trivial : stop - first = 0 ∨ query = first
    · refine ⟨⟨true, state, replies⟩, by
        simp only [cappedNameEqual, ite_eq_right equalGuard, ite_eq_left trivial], sound, ?_⟩
      rw [querySpan, storedSpan]
      rcases trivial with zero | same
      · rw [zero]
        simp [rangeBytes]
      · subst query
        simp
    · have nonzero : stop - first ≠ 0 := fun zero => trivial (.inl zero)
      have distinct : query ≠ first := fun same => trivial (.inr same)
      by_cases long : 64 < (stop - first).toNat
      · obtain ⟨result, compared, finalSound, exact⟩ :=
          SourceNameEqual.sourceSpansEqual_exact (ready.long lengths long) wellFormed sound
            queryRoom storedRoom
        exact ⟨result, by
          simpa only [cappedNameEqual, ite_eq_right equalGuard, ite_eq_right trivial, ite_eq_left long]
            using compared,
          finalSound, by rw [querySpan, storedSpan]; exact exact⟩
      · obtain ⟨raw, checked, plan, stored⟩ :=
          ready.short lengths nonzero distinct (Nat.le_of_not_gt long)
        obtain ⟨result, compared, finalSound, exact⟩ :=
          compareName_matches_source checked plan wellFormed sound queryRoom stored
        exact ⟨result, by
          simpa only [cappedNameEqual, ite_eq_right equalGuard, ite_eq_right trivial, ite_eq_right long]
            using compared,
          finalSound, by rw [querySpan, storedSpan]; exact exact⟩
  · have different : immutableSpan sources query.toNat queryStop.toNat ≠
        immutableSpan sources first.toNat stop.toNat := by
      intro same
      have lengthEq (f : Buffer) (start count : Nat) : (rangeBytes f start count).length = count := by
        induction count generalizing start with
        | zero => rfl
        | succ count ih => simp [rangeBytes, ih]
      have equalBytes := congrArg List.length same
      simp only [immutableSpan, lengthEq] at equalBytes
      exact lengths (BitVec.eq_of_toNat_eq (by rw [queryLength, storedLength, equalBytes]))
    exact ⟨⟨false, state, replies⟩, by simp [cappedNameEqual, lengths], sound, by simp [different]⟩

private def boundarySources : Corpus :=
  .more ⟨0, 32770, .embedded, fun i => if i = 32767 then 97 else if i = 32768 then 98 else 99⟩
    (.last ⟨32771, 4, .embedded, fun i => UInt8.ofNat (97 + i)⟩)

private def boundaryProbe : Option (List UInt8 × Bool × Bool) := do
  let module : ModuleWords := ⟨0, 5, true⟩
  let packed ← packName boundarySources module 4 32767 3 State.initial [] (fun _ => 255)
  let equal ← cappedNameEqual boundarySources module 4 32771 32774 32767 32770
    packed.windows packed.unused packed.data
  let unequal ← cappedNameEqual boundarySources module 4 32772 32775 32767 32770
    equal.state equal.unused packed.data
  return ([packed.data 0, packed.data 1, packed.data 2, packed.data 3], equal.equal, unequal.equal)

/-- The declaration spans two windows, occupies one word, and leaves its
padding intact. One query in another file matches and the other differs. -/
theorem packed_boundary_example : boundaryProbe = some ([97, 98, 99, 255], true, false) := by
  decide +kernel

private def longSource : Corpus := .last ⟨0, 130, .embedded, fun _ => 97⟩

/-- A 65-byte name uses source comparison even when no packed view exists. -/
theorem longer_fallback_example :
    (cappedNameEqual longSource ⟨0, 0, false⟩ 0 0 65 65 130 State.initial [] (fun _ => 0)).map
      (·.equal) = some true := by
  decide +kernel

end Dewdrop.PackedSourceName
