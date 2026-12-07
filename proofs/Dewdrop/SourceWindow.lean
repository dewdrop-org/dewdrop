import Std

/-!
# Compiler source windows

The Dew refill and selection code in runtime/driver/scanner.dew uses two
32768-byte buffers. The first source starts at zero and each later source
starts one byte after the preceding source's exclusive stop, as constructed
by open_source and dh_source_prelude in runtime/driver/sources.dew. The gap
contains a synthesized newline; the final stop is EOF.

Source bytes are immutable over the lifetime of the modeled workspace. A
platform read supplies a chunk at the requested file-relative offset. This
is the pread contract of Linux and WASI and the positioned read contract of
the macOS and Windows adapters (Windows implements it with seek plus read).
The Windows contract assumes the handle's seek/read pair has no intervening
operation changing its position. Interrupted reads write no bytes. The
embedded path copies from the immutable linked prelude bytes.
-/

namespace Dewdrop.SourceWindow

abbrev Byte := UInt8
abbrev Buffer := Nat → Byte
abbrev Word := BitVec 32

def windowBytes : Nat := 32768

inductive SourceKind where
  | file
  | embedded
  deriving DecidableEq

structure Source where
  start : Nat
  length : Nat
  kind : SourceKind
  content : Buffer

def Source.stop (source : Source) : Nat := source.start + source.length

inductive Corpus where
  | last (source : Source)
  | more (source : Source) (tail : Corpus)

def Corpus.first : Corpus → Source
  | .last source | .more source _ => source

def Corpus.lastStop : Corpus → Nat
  | .last source => source.stop
  | .more _ tail => tail.lastStop

def Corpus.multiple : Corpus → Bool
  | .last _ => false
  | .more _ _ => true

def Corpus.records : Corpus → List Source
  | .last source => [source]
  | .more source tail => source :: tail.records

def Corpus.Chained : Corpus → Prop
  | .last _ => True
  | .more source tail => tail.first.start = source.stop + 1 ∧ tail.Chained

def Corpus.WellFormed (sources : Corpus) : Prop :=
  sources.first.start = 0 ∧ sources.Chained ∧ sources.lastStop < 2^32

/-- First record with stop at or after position, clamped to the final record.
This is the lower-bound selection of source_at in runtime/driver/sources.dew. -/
def Corpus.sourceAt (position : Nat) : Corpus → Source
  | .last source => source
  | .more source tail => if position ≤ source.stop then source else tail.sourceAt position

theorem Corpus.sourceAt_lowerBound (sources : Corpus) (position : Nat) :
    ∃ earlier later, sources.records = earlier ++ sources.sourceAt position :: later ∧
      (∀ record ∈ earlier, record.stop < position) ∧
      (position ≤ (sources.sourceAt position).stop ∨ later = []) := by
  induction sources with
  | last => exact ⟨[], [], rfl, by simp, Or.inr rfl⟩
  | more source tail ih =>
    by_cases first : position ≤ source.stop
    · exact ⟨[], tail.records, by simp [Corpus.records, Corpus.sourceAt, first],
        by simp, Or.inl (by simp [Corpus.sourceAt, first])⟩
    · obtain ⟨earlier, later, records, passed, bounded⟩ := ih
      refine ⟨source :: earlier, later, by simp [Corpus.records, Corpus.sourceAt, first, records],
        ?_, by simpa [Corpus.sourceAt, first] using bounded⟩
      intro record member
      rcases List.mem_cons.mp member with rfl | member
      · exact Nat.lt_of_not_ge first
      · exact passed record member

theorem Corpus.first_stop_le_last {sources : Corpus} (chain : sources.Chained) :
    sources.first.stop ≤ sources.lastStop := by
  induction sources with
  | last => exact Nat.le_refl _
  | more _ _ ih =>
    have := ih chain.2
    have := chain.1
    dsimp [Corpus.first, Corpus.lastStop, Source.stop] at *
    omega

theorem Corpus.sourceAt_start_ge_first {sources : Corpus} (position : Nat)
    (chain : sources.Chained) : sources.first.start ≤ (sources.sourceAt position).start := by
  induction sources with
  | last => exact Nat.le_refl _
  | more _ _ ih =>
    unfold Corpus.sourceAt
    split
    · exact Nat.le_refl _
    · have := ih chain.2
      have := chain.1
      dsimp [Corpus.first, Source.stop] at *
      omega

theorem Corpus.sourceAt_stop_le_last {sources : Corpus} (position : Nat)
    (chain : sources.Chained) : (sources.sourceAt position).stop ≤ sources.lastStop := by
  induction sources with
  | last => exact Nat.le_refl _
  | more _ _ ih =>
    unfold Corpus.sourceAt
    split
    · exact Corpus.first_stop_le_last chain
    · exact ih chain.2

theorem Corpus.sourceAt_bounds {sources : Corpus} {position : Nat} (chain : sources.Chained)
    (startBound : sources.first.start ≤ position) (within : position ≤ sources.lastStop) :
    (sources.sourceAt position).start ≤ position ∧ position ≤ (sources.sourceAt position).stop := by
  induction sources with
  | last => exact ⟨startBound, within⟩
  | more _ _ ih =>
    obtain ⟨next, chained⟩ := chain
    simp only [Corpus.sourceAt]
    split
    · exact ⟨startBound, ‹_›⟩
    · exact ih chained (by omega) within

theorem Corpus.sourceAt_same {sources : Corpus} {position other : Nat} (chain : sources.Chained)
    (inside : (sources.sourceAt position).start ≤ other ∧ other ≤ (sources.sourceAt position).stop) :
    sources.sourceAt other = sources.sourceAt position := by
  induction sources with
  | last => rfl
  | more source tail ih =>
    obtain ⟨next, chained⟩ := chain
    by_cases inFirst : position ≤ source.stop
    · simp only [Corpus.sourceAt, ite_eq_left inFirst] at inside ⊢
      rw [ite_eq_left inside.2]
    · simp only [Corpus.sourceAt, ite_eq_right inFirst] at inside ⊢
      have starts := Corpus.sourceAt_start_ge_first position chained
      rw [ite_eq_right (show ¬other ≤ source.stop by omega), ih chained inside]

/-- An uncached view of the immutable virtual source, including separators. -/
def Corpus.byte (sources : Corpus) (position : Nat) : Option Byte :=
  let selected := sources.sourceAt position
  if position < sources.lastStop then
    if position = selected.stop then some 10
    else if selected.start ≤ position ∧ position < selected.stop then
      some (selected.content (position - selected.start))
    else none
  else none

theorem Corpus.byte_eof {sources : Corpus} {position : Nat}
    (eof : sources.lastStop ≤ position) : sources.byte position = none := by
  simp [Corpus.byte, Nat.not_lt_of_ge eof]

theorem Corpus.byte_file {sources : Corpus} {position other : Nat}
    (chain : sources.Chained)
    (inside : (sources.sourceAt position).start ≤ other ∧ other < (sources.sourceAt position).stop) :
    sources.byte other = some ((sources.sourceAt position).content
      (other - (sources.sourceAt position).start)) := by
  have stable := Corpus.sourceAt_same chain ⟨inside.1, Nat.le_of_lt inside.2⟩
  have stop := Corpus.sourceAt_stop_le_last position chain
  have within : other < sources.lastStop := by omega
  simp [Corpus.byte, stable, within, Nat.ne_of_lt inside.2, inside]

theorem Corpus.byte_separator {sources : Corpus} {position : Nat}
    (separator : position = (sources.sourceAt position).stop)
    (beforeEOF : position < sources.lastStop) : sources.byte position = some 10 := by
  simp only [Corpus.byte, ite_eq_left beforeEOF, ite_eq_left separator]

def alignedFirst (relative : Nat) : Nat := relative / windowBytes * windowBytes

theorem alignedFirst_eq_runtime {relative : Nat} (fits : relative < 2^32) :
    (BitVec.ofNat 32 relative &&& (0#32 - 32768#32)).toNat = alignedFirst relative := by
  have mask : 0#32 - 32768#32 = BitVec.allOnes 32 <<< (15 : Nat) := by decide
  have alignedFits : relative / 32768 * 32768 < 2^32 := by omega
  rw [mask, ← BitVec.shiftLeft_ushiftRight]
  simp only [BitVec.toNat_shiftLeft, BitVec.toNat_ushiftRight, BitVec.toNat_ofNat,
    Nat.mod_eq_of_lt fits, Nat.shiftRight_eq_div_pow, Nat.shiftLeft_eq, alignedFirst, windowBytes]
  exact Nat.mod_eq_of_lt alignedFits

def fillLength (source : Source) (position : Nat) : Nat :=
  min windowBytes (source.length - alignedFirst (position - source.start))

theorem fill_geometry {source : Source} {position : Nat}
    (inside : source.start ≤ position ∧ position < source.stop) :
    let first := alignedFirst (position - source.start)
    let count := fillLength source position
    0 < count ∧ count ≤ windowBytes ∧ first + count ≤ source.length ∧
      source.start + first ≤ position ∧ position < source.start + first + count := by
  simp only [Source.stop, fillLength, alignedFirst, windowBytes] at inside ⊢
  omega

def writeRange (buffer : Buffer) (start count : Nat) (payload : Buffer) : Buffer :=
  fun offset =>
    if start ≤ offset ∧ offset < start + count then payload (offset - start)
    else buffer offset

inductive Reply where
  | interrupted
  | chunk (count : Nat) (payload : Buffer)
  | failure

/-- The finite trace of driver_read replies. The buffer is not exposed as a
window until the requested prefix is complete. -/
def fileFill (limit : Nat) : List Reply → Nat → Buffer → Option (Buffer × List Reply)
  | [], done, buffer => if done = limit then some (buffer, []) else none
  | reply :: tail, done, buffer =>
    if done = limit then some (buffer, reply :: tail)
    else match reply with
      | .interrupted => fileFill limit tail done buffer
      | .failure => none
      | .chunk count payload =>
        if 0 < count ∧ count ≤ limit - done then
          fileFill limit tail (done + count) (writeRange buffer done count payload)
        else none

/-- Successful positioned-read contract, including retries at the unchanged
cursor. Unconsumed replies need not describe this source or window. -/
inductive ReadPlan (source : Source) (first limit : Nat) : Nat → List Reply → Prop where
  | complete (unused : List Reply) : ReadPlan source first limit limit unused
  | interrupted {done : Nat} {replies : List Reply} (pending : done < limit)
      (retry : ReadPlan source first limit done replies) :
      ReadPlan source first limit done (.interrupted :: replies)
  | chunk {done count : Nat} {payload : Buffer} {replies : List Reply}
      (positive : 0 < count) (fits : count ≤ limit - done)
      (positioned : ∀ offset, offset < count →
        payload offset = source.content (first + done + offset))
      (rest : ReadPlan source first limit (done + count) replies) :
      ReadPlan source first limit done (.chunk count payload :: replies)

theorem pending_read_request_bounds {source : Source} {first limit done : Nat}
    (inFile : first + limit ≤ source.length) (windowFits : limit ≤ windowBytes)
    (pending : done < limit) :
    0 < limit - done ∧ done + (limit - done) ≤ windowBytes ∧
      first + done + (limit - done) ≤ source.length := by omega

theorem fileFill_exact {source : Source} {first limit done : Nat} {replies : List Reply}
    (plan : ReadPlan source first limit done replies) (buffer : Buffer)
    (written : ∀ offset, offset < done → buffer offset = source.content (first + offset)) :
    ∃ next unused, fileFill limit replies done buffer = some (next, unused) ∧
      (∀ offset, offset < limit → next offset = source.content (first + offset)) ∧
      (∀ offset, limit ≤ offset → next offset = buffer offset) := by
  induction plan generalizing buffer with
  | complete unused =>
    exact ⟨buffer, unused, by cases unused <;> simp [fileFill], written, fun _ _ => rfl⟩
  | interrupted pending _ ih =>
    obtain ⟨next, unused, filled, exactBytes, untouched⟩ := ih buffer written
    exact ⟨next, unused, by simpa [fileFill, Nat.ne_of_lt pending] using filled,
      exactBytes, untouched⟩
  | @chunk done count payload replies positive fits positioned _ ih =>
    have extended : ∀ offset, offset < done + count →
        writeRange buffer done count payload offset = source.content (first + offset) := by
      intro offset within
      unfold writeRange
      split
      · simpa [show first + done + (offset - done) = first + offset by omega] using
          positioned (offset - done) (by omega)
      · exact written offset (by omega)
    obtain ⟨next, unused, filled, exactBytes, untouched⟩ := ih _ extended
    refine ⟨next, unused, by simpa [fileFill, show done ≠ limit by omega, positive, fits] using filled,
      exactBytes, fun offset outside => ?_⟩
    simpa [writeRange, show ¬(done ≤ offset ∧ offset < done + count) by omega] using
      untouched offset outside

theorem fileFill_rejects_bad_count {limit done count : Nat} (payload buffer : Buffer)
    (pending : done < limit) (invalid : count = 0 ∨ limit - done < count)
    (replies : List Reply) :
    fileFill limit (.chunk count payload :: replies) done buffer = none := by
  have excluded : ¬(0 < count ∧ count ≤ limit - done) := by omega
  simp [fileFill, Nat.ne_of_lt pending, excluded]

structure Window where
  start : Nat
  size : Nat
  buffer : Buffer

def Window.empty : Window := ⟨0, 0, fun _ => 0⟩

def Window.Sound (window : Window) (sources : Corpus) : Prop :=
  window.start + window.size ≤ sources.lastStop ∧ window.size ≤ windowBytes ∧
    ∀ offset, offset < window.size →
      sources.byte (window.start + offset) = some (window.buffer offset)

def wordOffset (position start : Nat) : Nat := (2^32 - start + position) % 2^32

theorem wordOffset_eq_runtime {position start : Nat} (positionFits : position < 2^32)
    (startFits : start < 2^32) :
    (BitVec.ofNat 32 position - BitVec.ofNat 32 start).toNat = wordOffset position start := by
  rw [BitVec.toNat_sub]
  simp only [BitVec.toNat_ofNat, Nat.mod_eq_of_lt positionFits, Nat.mod_eq_of_lt startFits,
    wordOffset]

def Window.hit (window : Window) (position : Nat) : Prop :=
  wordOffset position window.start < window.size

instance (window : Window) (position : Nat) : Decidable (window.hit position) := by
  unfold Window.hit
  infer_instance

theorem Window.hit_iff {window : Window} {position : Nat}
    (positionFits : position < 2^32) (windowFits : window.start + window.size < 2^32) :
    window.hit position ↔ window.start ≤ position ∧ position < window.start + window.size := by
  unfold Window.hit wordOffset
  omega

theorem Window.read_correct {window : Window} {position : Nat} {sources : Corpus}
    (sound : window.Sound sources) (wordFits : sources.lastStop < 2^32)
    (positionFits : position < 2^32) (hit : window.hit position) :
    sources.byte position = some (window.buffer (wordOffset position window.start)) := by
  obtain ⟨span, _, bytes⟩ := sound
  have := (Window.hit_iff positionFits (by omega)).mp hit
  simpa only [show window.start + wordOffset position window.start = position by unfold wordOffset; omega]
    using bytes _ hit

theorem Window.offset_eq_on_hit {window : Window} {position : Nat}
    (positionFits : position < 2^32) (windowFits : window.start + window.size < 2^32)
    (hit : window.hit position) :
    wordOffset position window.start = position - window.start := by
  have live := (Window.hit_iff positionFits windowFits).mp hit
  unfold wordOffset
  omega

/-- The offsets used by options.dew for the two descriptors and buffers.
Both buffers fit in the first 65536 bytes of the 131072-byte workspace. -/
def descriptorOffset (index : Bool) : Nat := if index then 112 else 96

def bufferOffset (index : Bool) : Nat := if index then windowBytes else 0

theorem window_descriptor_runtime (index : Bool) :
    (96#64 + ((if index then 1#64 else 0#64) <<< (4 : Nat))).toNat = descriptorOffset index := by
  cases index <;> decide

theorem workspace_buffers_disjoint :
    bufferOffset false + windowBytes = bufferOffset true ∧
      bufferOffset true + windowBytes = 65536 := by decide

theorem workspace_byte_address {window : Window} {workspace position : Nat} {index : Bool}
    {addressWidth : Nat} (windowCapacity : window.size ≤ windowBytes)
    (hit : window.hit position) (workspaceFits : workspace + 65536 ≤ 2^addressWidth)
    (addressWidthFits : addressWidth ≤ 64) :
    let offset := wordOffset position window.start
    let buffer := workspace + bufferOffset index
    let raw := BitVec.ofNat 64 buffer + BitVec.ofNat 64 offset
    buffer + offset < workspace + 65536 ∧
      (raw.setWidth addressWidth).toNat = buffer + offset := by
  have slotRoom : bufferOffset index + windowBytes ≤ 65536 := by cases index <;> decide
  have byteRoom : wordOffset position window.start < windowBytes := Nat.lt_of_lt_of_le hit windowCapacity
  have limit64 : 2^addressWidth ≤ 2^64 := Nat.pow_le_pow_right (by decide) addressWidthFits
  refine ⟨by omega, ?_⟩
  simp only [BitVec.toNat_setWidth, BitVec.toNat_add, BitVec.toNat_ofNat]
  rw [Nat.mod_eq_of_lt (by omega), Nat.mod_eq_of_lt (by omega),
    Nat.mod_eq_of_lt (by omega), Nat.mod_eq_of_lt (by omega)]

def scanCount (window : Window) (position limit : Nat) : Nat :=
  min (window.size - wordOffset position window.start) (limit - position)

/-- Bounds and byte identity for the clipped span shared by the word, line,
quote/brace, layout, and hash loops in scanner.dew. -/
theorem scan_chunk_correct {sources : Corpus} {window : Window} {position limit : Nat}
    (wordFits : sources.lastStop < 2^32) (sound : window.Sound sources)
    (positionFits : position < 2^32) (pending : position < limit) (hit : window.hit position) :
    let count := scanCount window position limit
    let offset := wordOffset position window.start
    0 < count ∧ offset + count ≤ window.size ∧ position + count ≤ limit ∧
      ∀ i, i < count → sources.byte (position + i) = some (window.buffer (offset + i)) := by
  obtain ⟨span, _, exactBytes⟩ := sound
  have := Window.offset_eq_on_hit positionFits (by omega) hit
  have := (Window.hit_iff positionFits (by omega)).mp hit
  have : wordOffset position window.start < window.size := hit
  refine ⟨by unfold scanCount; omega, by unfold scanCount; omega, by unfold scanCount; omega,
    fun i inside => ?_⟩
  unfold scanCount at inside
  simpa only [show window.start + (wordOffset position window.start + i) = position + i by omega]
    using exactBytes (wordOffset position window.start + i) (by omega)

theorem scan_word_read_fits {window : Window} {position limit cursor : Nat}
    (checked : cursor + 8 ≤ scanCount window position limit) :
    wordOffset position window.start + cursor + 8 ≤ window.size := by
  unfold scanCount at checked
  have positive : 0 < window.size - wordOffset position window.start := by omega
  omega

def RefillReady (sources : Corpus) (position : Nat) (replies : List Reply) : Prop :=
  let source := sources.sourceAt position
  position < source.stop → source.kind = .file →
    ReadPlan source (alignedFirst (position - source.start)) (fillLength source position) 0 replies

def refill (sources : Corpus) (position : Nat) (old : Window) (replies : List Reply) :
    Option (Window × List Reply) :=
  let source := sources.sourceAt position
  if source.stop ≤ position then
    if position = source.stop ∧ sources.multiple = true ∧ position < sources.lastStop then
      some (⟨position, 1, writeRange old.buffer 0 1 (fun _ => 10)⟩, replies)
    else none
  else
    let first := alignedFirst (position - source.start)
    let count := fillLength source position
    match source.kind with
    | .embedded =>
      some (⟨source.start + first, count,
        writeRange old.buffer 0 count (fun i => source.content (first + i))⟩, replies)
    | .file => do
      let (buffer, unused) ← fileFill count replies 0 old.buffer
      return (⟨source.start + first, count, buffer⟩, unused)

private theorem data_window_sound {sources : Corpus} {position : Nat} {buffer : Buffer}
    (wellFormed : sources.WellFormed)
    (inside : (sources.sourceAt position).start ≤ position ∧ position < (sources.sourceAt position).stop)
    (exactBytes : ∀ offset, offset < fillLength (sources.sourceAt position) position →
      buffer offset = (sources.sourceAt position).content
        (alignedFirst (position - (sources.sourceAt position).start) + offset)) :
    let source := sources.sourceAt position
    let window : Window :=
      ⟨source.start + alignedFirst (position - source.start), fillLength source position, buffer⟩
    window.Sound sources ∧ window.hit position := by
  obtain ⟨_, capacity, within, before, after⟩ := fill_geometry inside
  have stop := sources.sourceAt_stop_le_last position wellFormed.2.1
  have lastFits := wellFormed.2.2
  dsimp only [Window.Sound, Source.stop] at stop within before after ⊢
  refine ⟨⟨by omega, capacity, fun offset valid => ?_⟩,
    (Window.hit_iff (by omega) (by dsimp only; omega)).mpr ⟨before, after⟩⟩
  have live : (sources.sourceAt position).start ≤
      (sources.sourceAt position).start + alignedFirst (position - (sources.sourceAt position).start) + offset ∧
      (sources.sourceAt position).start + alignedFirst (position - (sources.sourceAt position).start) + offset <
      (sources.sourceAt position).stop := by
    unfold Source.stop; omega
  rw [Corpus.byte_file wellFormed.2.1 live, exactBytes offset valid]
  congr 2; omega

theorem refill_sound {sources : Corpus} {position : Nat} {old : Window} {replies : List Reply}
    (wellFormed : sources.WellFormed) (beforeEOF : position < sources.lastStop)
    (ready : RefillReady sources position replies) :
    ∃ window unused, refill sources position old replies = some (window, unused) ∧
      window.Sound sources ∧ window.hit position ∧
      ∀ offset, window.size ≤ offset → window.buffer offset = old.buffer offset := by
  have selected := Corpus.sourceAt_bounds wellFormed.2.1
    (by rw [wellFormed.1]; omega) (Nat.le_of_lt beforeEOF)
  have wordFits := wellFormed.2.2
  by_cases body : position < (sources.sourceAt position).stop
  · have notEnd : ¬(sources.sourceAt position).stop ≤ position := Nat.not_le_of_gt body
    cases mode : (sources.sourceAt position).kind with
    | embedded =>
      let buf := writeRange old.buffer 0 (fillLength (sources.sourceAt position) position)
        (fun i => (sources.sourceAt position).content
          (alignedFirst (position - (sources.sourceAt position).start) + i))
      have ⟨sound, hit⟩ := data_window_sound (buffer := buf) wellFormed ⟨selected.1, body⟩
        (fun offset within => by simp [buf, writeRange, within])
      exact ⟨_, replies, by simp [refill, notEnd, mode, buf], sound, hit,
        fun offset outside => by simp [buf, writeRange, Nat.not_lt_of_ge outside]⟩
    | file =>
      obtain ⟨buffer, unused, filled, bytes, untouched⟩ :=
        fileFill_exact (ready body mode) old.buffer (by simp)
      have ⟨sound, hit⟩ := data_window_sound wellFormed ⟨selected.1, body⟩ bytes
      exact ⟨_, unused, by simp [refill, notEnd, mode, filled], sound, hit, untouched⟩
  · have atEnd : position = (sources.sourceAt position).stop :=
      Nat.le_antisymm selected.2 (Nat.le_of_not_gt body)
    have multiple : sources.multiple = true := by
      cases sources with
      | more => rfl
      | last last =>
        simp only [Corpus.sourceAt, Corpus.lastStop] at atEnd beforeEOF
        omega
    refine ⟨⟨position, 1, writeRange old.buffer 0 1 (fun _ => 10)⟩, replies, ?_,
      ⟨by dsimp only; omega, by dsimp only; decide, fun offset within => ?_⟩,
      (Window.hit_iff (by omega) (by dsimp only; omega)).mpr (by dsimp only; omega),
      fun offset outside => by dsimp only at outside ⊢; simp [writeRange, show ¬offset < 1 by omega]⟩
    · simp only [refill, ite_eq_left (Nat.le_of_not_gt body)]
      exact ite_eq_left ⟨atEnd, multiple, beforeEOF⟩
    · dsimp only at within ⊢
      have : offset = 0 := by omega
      subst offset
      simpa [writeRange] using Corpus.byte_separator atEnd beforeEOF

theorem refill_eof {sources : Corpus} {position : Nat} (old : Window) (replies : List Reply)
    (chain : sources.Chained) (eof : sources.lastStop ≤ position) :
    refill sources position old replies = none := by
  have past := Nat.le_trans (sources.sourceAt_stop_le_last position chain) eof
  simp [refill, past, Nat.not_lt_of_ge eof]

structure State where
  recent : Bool
  windows : Bool → Window

def State.initial : State := ⟨false, fun _ => Window.empty⟩

def State.Sound (state : State) (sources : Corpus) : Prop :=
  ∀ index, (state.windows index).Sound sources

theorem State.initial_sound (sources : Corpus) : State.initial.Sound sources := by
  intro index
  simp [State.initial, Window.empty, Window.Sound]

structure Selection where
  state : State
  index : Bool
  unused : List Reply

def select (sources : Corpus) (position : Nat) (state : State) (replies : List Reply) :
    Option Selection :=
  let recent := state.recent
  let previous := !recent
  if (state.windows recent).hit position then some ⟨state, recent, replies⟩
  else if (state.windows previous).hit position then
    some ⟨{ state with recent := previous }, previous, replies⟩
  else do
    let (window, unused) ← refill sources position (state.windows previous) replies
    return ⟨⟨previous, fun i => if i = previous then window else state.windows i⟩, previous, unused⟩

def ReadReady (sources : Corpus) (position : Nat) (state : State) (replies : List Reply) : Prop :=
  ¬(state.windows state.recent).hit position →
    ¬(state.windows (!state.recent)).hit position →
      RefillReady sources position replies

theorem select_preserves_current {sources : Corpus} {position : Nat} {state : State}
    {replies : List Reply} {selected : Selection}
    (picked : select sources position state replies = some selected) :
    selected.state.recent = selected.index ∧
      selected.state.windows state.recent = state.windows state.recent := by
  unfold select at picked
  dsimp only at picked
  split at picked
  · cases picked; exact ⟨rfl, rfl⟩
  · split at picked
    · cases picked; exact ⟨rfl, rfl⟩
    · cases h : refill sources position (state.windows (!state.recent)) replies with
      | none => simp [h] at picked
      | some out =>
        simp [h] at picked
        subst picked
        exact ⟨rfl, by cases state.recent <;> simp⟩

/-- source_spans_equal may keep the first buffer address while selecting the
second span. The second selection can refill only the other buffer. -/
theorem second_selection_preserves_left {sources : Corpus} {leftPos rightPos : Nat}
    {state : State} {leftInput rightInput : List Reply} {left right : Selection}
    (pickedLeft : select sources leftPos state leftInput = some left)
    (pickedRight : select sources rightPos left.state rightInput = some right) :
    right.state.windows left.index = left.state.windows left.index := by
  have leftRecent := (select_preserves_current pickedLeft).1
  have rightKeeps := (select_preserves_current pickedRight).2
  simpa only [leftRecent] using rightKeeps

theorem select_sound {sources : Corpus} {position : Nat} {state : State} {replies : List Reply}
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (beforeEOF : position < sources.lastStop) (ready : ReadReady sources position state replies) :
    ∃ selected, select sources position state replies = some selected ∧
      selected.state.Sound sources ∧ selected.state.recent = selected.index ∧
      (selected.state.windows selected.index).hit position ∧
      selected.state.windows state.recent = state.windows state.recent := by
  by_cases current : (state.windows state.recent).hit position
  · exact ⟨⟨state, state.recent, replies⟩, by simp [select, current], sound, rfl, current, rfl⟩
  · by_cases previous : (state.windows (!state.recent)).hit position
    · exact ⟨⟨{ state with recent := !state.recent }, !state.recent, replies⟩,
        by simp [select, current, previous], sound, rfl, previous, rfl⟩
    · obtain ⟨window, unused, filled, filledSound, hit, _⟩ :=
        refill_sound (old := state.windows (!state.recent)) wellFormed beforeEOF (ready current previous)
      refine ⟨⟨⟨!state.recent, fun i => if i = !state.recent then window else state.windows i⟩,
        !state.recent, unused⟩, by simp [select, current, previous, filled], fun i => ?_, rfl,
        by simpa using hit, by cases state.recent <;> simp⟩
      dsimp only
      split
      · exact filledSound
      · exact sound i

structure ReadResult where
  state : State
  byte : Byte
  unused : List Reply

def read (sources : Corpus) (position : Nat) (state : State) (replies : List Reply) :
    Option ReadResult := do
  let selected ← select sources position state replies
  let window := selected.state.windows selected.index
  return ⟨selected.state, window.buffer (wordOffset position window.start), selected.unused⟩

theorem read_correct {sources : Corpus} {position : Nat} {state : State} {replies : List Reply}
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (beforeEOF : position < sources.lastStop) (ready : ReadReady sources position state replies) :
    ∃ result, read sources position state replies = some result ∧
      sources.byte position = some result.byte ∧ result.state.Sound sources := by
  obtain ⟨selected, chosen, nextSound, _, hit, _⟩ := select_sound wellFormed sound beforeEOF ready
  obtain ⟨_, _, wordFits⟩ := wellFormed
  have exactByte := Window.read_correct (nextSound selected.index) wordFits (by omega) hit
  let window := selected.state.windows selected.index
  exact ⟨⟨selected.state, window.buffer (wordOffset position window.start), selected.unused⟩,
    by simp [read, chosen, window], exactByte, nextSound⟩

theorem read_eof {sources : Corpus} {state : State} {position : Nat}
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (positionFits : position < 2^32) (eof : sources.lastStop ≤ position)
    (replies : List Reply) : read sources position state replies = none := by
  have noHit : ∀ i, ¬(state.windows i).hit position := fun i inside => by
    have := (sound i).1; have := wellFormed.2.2
    have := (Window.hit_iff positionFits (by omega)).mp inside
    omega
  simp [read, select, noHit, refill_eof _ _ wellFormed.2.1 eof]

private def boundarySources : Corpus :=
  .more ⟨0, 32769, .embedded, fun i => if i = 32767 then 17 else 23⟩
    (.last ⟨32770, 1, .embedded, fun _ => 42⟩)

private def boundaryProbe : Option (List Byte × List Nat × Bool) := do
  let a ← read boundarySources 32767 State.initial []
  let b ← read boundarySources 32768 a.state []
  let c ← read boundarySources 32767 b.state []
  let d ← read boundarySources 32769 c.state []
  let e ← read boundarySources 32770 d.state []
  return ([a.byte, b.byte, c.byte, d.byte, e.byte],
    [a.state.windows a.state.recent |>.size, b.state.windows b.state.recent |>.size,
      c.state.windows c.state.recent |>.size, d.state.windows d.state.recent |>.size],
    (read boundarySources 32771 e.state []).isNone)

/-- Boundary, previous-window hit, separator, and final EOF in one execution. -/
theorem window_boundary_example :
    boundaryProbe = some ([17, 23, 17, 10, 42], [32768, 1, 32768, 1], true) := by decide

end Dewdrop.SourceWindow
