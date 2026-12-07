import Dewdrop.Lexer
import Dewdrop.SourceNameHash

/-!
# Driver source searches

The scalar and eight-byte loops follow driver_word_end, source_until, and
dh_source_brace_special in runtime/driver/scanner.dew. A raw U64 load reads
eight little-endian bytes, with unaligned access supported by the platform.
SourceWindow supplies stable selected windows, U32 positions, and successful
refills under the positioned-read contract.
-/

namespace Dewdrop.LexerSearch

open Lexer (Byte ByteSource MaximalRun)
open SourceWindow (Corpus State Reply Selection Window)

private def pack : (bytes : List (BitVec 8)) → BitVec (8 * bytes.length)
  | [] => 0
  | byte :: rest => pack rest ++ byte

private def pack8 (a b c d e f g h : BitVec 8) : BitVec 64 :=
  pack [a, b, c, d, e, f, g, h]

def loadWord (buffer : ByteSource) (first : Nat) : BitVec 64 :=
  pack8 (buffer first).toBitVec (buffer (first + 1)).toBitVec
    (buffer (first + 2)).toBitVec (buffer (first + 3)).toBitVec
    (buffer (first + 4)).toBitVec (buffer (first + 5)).toBitVec
    (buffer (first + 6)).toBitVec (buffer (first + 7)).toBitVec

def containsZero (word : BitVec 64) : Bool :=
  ((word - 0x0101010101010101#64) &&& (word ^^^ 0xffffffffffffffff#64)
    &&& 0x8080808080808080#64) != 0

private def byteDecrement (borrow : Bool) : BitVec 8 := if borrow then 2 else 1

private def byteBorrows (byte : BitVec 8) (borrow : Bool) : Bool :=
  decide (byte.toNat < (byteDecrement borrow).toNat)

private def decrement (lanes : Nat) (borrow : Bool) : BitVec (8 * lanes) :=
  BitVec.ofNat _ ((2^(8 * lanes) - 1) / 255 + if borrow then 1 else 0)

private def highBits : (lanes : Nat) → BitVec (8 * lanes)
  | 0 => 0
  | lanes + 1 => highBits lanes ++ 128#8

private def swarMark {lanes : Nat} (word : BitVec (8 * lanes)) (borrow : Bool) : BitVec (8 * lanes) :=
  (word - decrement lanes borrow) &&& (~~~word) &&& highBits lanes

private def byteMark (byte : BitVec 8) (borrow : Bool) : BitVec 8 :=
  (byte - byteDecrement borrow) &&& (~~~byte) &&& 128#8

/-- Mixed-radix subtraction of the low byte propagates into the upper part.
The only upper widths used by the driver are zero through seven bytes. -/
private theorem subtract_append {lanes : Nat} (width : lanes ≤ 7)
    (high : BitVec (8 * lanes)) (low : BitVec 8) (borrow : Bool) :
    (high ++ low) - decrement (lanes + 1) borrow =
      (high - decrement lanes (byteBorrows low borrow)) ++ (low - byteDecrement borrow) := by
  have cases : lanes = 0 ∨ lanes = 1 ∨ lanes = 2 ∨ lanes = 3 ∨
      lanes = 4 ∨ lanes = 5 ∨ lanes = 6 ∨ lanes = 7 := by omega
  rcases cases with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> cases borrow <;>
    apply BitVec.eq_of_toNat_eq <;>
    have highFits := high.isLt <;> have lowFits := low.isLt <;>
    simp only [BitVec.toNat_sub, BitVec.toNat_append_eq_mul_add] <;>
    simp [decrement, byteDecrement, byteBorrows] <;>
    split <;> simp_all <;> omega

private theorem swarMark_append {lanes : Nat} (width : lanes ≤ 7)
    (high : BitVec (8 * lanes)) (low : BitVec 8) (borrow : Bool) :
    swarMark (lanes := lanes + 1) (high ++ low) borrow =
      swarMark high (byteBorrows low borrow) ++ byteMark low borrow := by
  unfold swarMark byteMark
  rw [subtract_append width, BitVec.not_append, highBits, BitVec.and_append, BitVec.and_append]

private theorem append_nonzero {width : Nat} (high : BitVec width) (low : BitVec 8) :
    (high ++ low != 0) = (high != 0 || low != 0) := by
  apply Bool.eq_iff_iff.mpr
  simp only [Bool.or_eq_true, bne_iff_ne, ne_eq, ← BitVec.toNat_inj, BitVec.toNat_append_eq_mul_add]
  change high.toNat * 256 + low.toNat ≠ 0 ↔ high.toNat ≠ 0 ∨ low.toNat ≠ 0
  omega

private def validByte (borrow : Bool) (byte : BitVec 8) : Bool :=
  ((byteMark byte borrow != 0) == (byte == 0 || (borrow && byte == 1))) &&
    (byteBorrows byte borrow == (byte == 0 || (borrow && byte == 1)))

private theorem byte_swar_exact (borrow : Bool) (byte : BitVec 8) :
    (byteMark byte borrow != 0) = (byte == 0 || (borrow && byte == 1)) ∧
      byteBorrows byte borrow = (byte == 0 || (borrow && byte == 1)) := by
  have checked : (List.range 256).all (fun n =>
      let b := BitVec.ofNat 8 n
      validByte false b && validByte true b) = true := by decide +kernel
  have h := List.all_eq_true.mp checked byte.toNat (List.mem_range.mpr byte.isLt)
  cases borrow <;> simp_all [validByte]

private theorem swarMark_exact (bytes : List (BitVec 8)) (width : bytes.length ≤ 8) (borrow : Bool) :
    (swarMark (pack bytes) borrow != 0) =
      (bytes.any (· == 0) || (borrow && ((bytes.head?).getD 0 == 1))) := by
  induction bytes generalizing borrow with
  | nil => simp [pack, swarMark, highBits]
  | cons byte rest ih =>
    have supported : rest.length ≤ 7 := by simp at width; omega
    have ⟨mark, borr⟩ := byte_swar_exact borrow byte
    simp only [pack, swarMark_append supported, append_nonzero, ih (by omega), mark, borr,
      List.any_cons, List.head?_cons, Option.getD_some]
    cases borrow <;> cases (byte == 0) <;> cases (byte == 1) <;> simp

private theorem containsZero_pack8 (a b c d e f g h : BitVec 8) :
    containsZero (pack8 a b c d e f g h) = [a, b, c, d, e, f, g, h].any (· == 0) := by
  have checked := swarMark_exact [a, b, c, d, e, f, g, h] (by simp) false
  have eq : containsZero (pack8 a b c d e f g h) =
      (swarMark (lanes := 8) (pack8 a b c d e f g h) false != 0) := by
    simp only [containsZero, swarMark, BitVec.not_def, BitVec.xor_comm]; rfl
  rw [eq]
  simpa [pack8] using checked

def repeatByte (byte : BitVec 8) : BitVec 64 :=
  byte.setWidth 64 * 0x0101010101010101#64

private theorem repeatByte_exact (byte : BitVec 8) :
    repeatByte byte = pack8 byte byte byte byte byte byte byte byte := by
  have checked : (List.range 256).all (fun n =>
      let b := BitVec.ofNat 8 n
      repeatByte b == pack8 b b b b b b b b) = true := by decide +kernel
  simpa using List.all_eq_true.mp checked byte.toNat (List.mem_range.mpr byte.isLt)

private theorem word_contains (a b c d e f g h needle : BitVec 8) :
    containsZero (pack8 a b c d e f g h ^^^ repeatByte needle) =
      [a, b, c, d, e, f, g, h].any (· == needle) := by
  have xor8 : pack8 a b c d e f g h ^^^ pack8 needle needle needle needle needle needle needle needle =
      pack8 (a ^^^ needle) (b ^^^ needle) (c ^^^ needle) (d ^^^ needle)
        (e ^^^ needle) (f ^^^ needle) (g ^^^ needle) (h ^^^ needle) := by
    dsimp only [pack8, pack]
    repeat rw [BitVec.xor_append]
    rfl
  have xorTest (x y : BitVec 8) : (x ^^^ y == 0) = (x == y) :=
    Bool.eq_iff_iff.mpr (by simp [BitVec.xor_eq_zero_iff])
  rw [repeatByte_exact, xor8, containsZero_pack8]
  simp only [List.any_cons, List.any_nil, xorTest]

theorem word_contains_iff (buffer : ByteSource) (first : Nat) (needle : Byte) :
    containsZero (loadWord buffer first ^^^ repeatByte needle.toBitVec) = true ↔
      ∃ i, i < 8 ∧ buffer (first + i) = needle := by
  rw [loadWord, word_contains]
  change ((List.range 8).map fun i => (buffer (first + i)).toBitVec).any (· == needle.toBitVec) = true ↔ _
  simp only [List.any_map, List.any_eq_true, List.mem_range, Function.comp_apply, beq_iff_eq,
    UInt8.toBitVec_inj]

def blockHasNeedle (buffer : ByteSource) (needles : List Byte) (first : Nat) : Bool :=
  needles.any fun needle => containsZero (loadWord buffer first ^^^ repeatByte needle.toBitVec)

def acceptsUntil (needles : List Byte) (byte : Byte) : Bool := !needles.contains byte

theorem block_has_needle_iff (buffer : ByteSource) (needles : List Byte) (first : Nat) :
    blockHasNeedle buffer needles first = true ↔
      ∃ i, i < 8 ∧ buffer (first + i) ∈ needles := by
  rw [blockHasNeedle, List.any_eq_true]
  constructor
  · rintro ⟨needle, member, equalLane⟩
    obtain ⟨i, within, same⟩ := (word_contains_iff buffer first needle).mp equalLane
    exact ⟨i, within, by simpa only [same] using member⟩
  · rintro ⟨i, within, member⟩
    exact ⟨buffer (first + i), member, (word_contains_iff buffer first _).mpr ⟨i, within, rfl⟩⟩

theorem block_without_needle (buffer : ByteSource) (needles : List Byte) (first : Nat)
    (clear : blockHasNeedle buffer needles first = false) (i : Nat) (within : i < 8) :
    acceptsUntil needles (buffer (first + i)) = true := by
  have h : buffer (first + i) ∉ needles := fun mem => by
    have := (block_has_needle_iff buffer needles first).mpr ⟨i, within, mem⟩
    simp [clear] at this
  simp [acceptsUntil, h]

def packedNeedles (needles : UInt32) : List Byte :=
  let a := needles.toUInt8
  let b := (needles >>> 8).toUInt8
  let c := (needles >>> 16).toUInt8
  let d := (needles >>> 24).toUInt8
  if c == 0 then [a, b] else [a, b, c, d]

def lineNeedles : List Byte := packedNeedles 3338
def quoteNeedles : List Byte := packedNeedles 1545735434
def braceNeedles : List Byte := [123, 125, 34, 47, 39]

theorem line_needles : lineNeedles = [10, 13] := by decide +kernel
theorem quote_needles : quoteNeedles = [10, 13, 34, 92] := by decide +kernel

structure Access where
  offset : Nat
  width : Nat
  deriving DecidableEq, Repr

structure ChunkResult where
  stop : Nat
  reads : List Access
  deriving DecidableEq, Repr

def ChunkResult.record (result : ChunkResult) (offset width : Nat) : ChunkResult :=
  { result with reads := ⟨offset, width⟩ :: result.reads }

def ReadsWithin (reads : List Access) (first limit : Nat) : Prop :=
  ∀ access ∈ reads, first ≤ access.offset ∧ (access.width = 1 ∨ access.width = 8) ∧
    access.offset + access.width ≤ limit

private theorem reads_prepend {result : ChunkResult} {first limit offset width tailStart : Nat}
    (bound : ReadsWithin result.reads tailStart limit)
    (rangeStart : first ≤ tailStart) (inRange : first ≤ offset)
    (size : width = 1 ∨ width = 8) (room : offset + width ≤ limit) :
    ReadsWithin (result.record offset width).reads first limit := by
  intro access read
  rcases List.mem_cons.mp read with rfl | later
  · exact ⟨inRange, size, room⟩
  · obtain ⟨lower, size, upper⟩ := bound access later
    exact ⟨by omega, size, upper⟩

private theorem prepend_run {source : ByteSource} {accept : Byte → Bool}
    {first mid limit stop : Nat} (before : first ≤ mid)
    (head : ∀ i, first ≤ i → i < mid → accept (source i) = true)
    (tail : MaximalRun source accept mid limit stop) :
    MaximalRun source accept first limit stop := by
  refine ⟨Nat.le_trans before tail.lower, tail.upper, ?_, tail.stopped⟩
  intro i lo hi
  by_cases preceding : i < mid
  · exact head i lo preceding
  · exact tail.accepted i (by omega) hi

private theorem empty_run {source : ByteSource} {accept : Byte → Bool} (pos : Nat) :
    MaximalRun source accept pos pos pos :=
  ⟨Nat.le_refl _, Nat.le_refl _, fun _ lo hi => absurd (Nat.lt_of_le_of_lt lo hi) (Nat.lt_irrefl _),
    fun h => absurd h (Nat.lt_irrefl _)⟩

private theorem extend_stop {source : ByteSource} {accept : Byte → Bool}
    {first mid limit stop : Nat} (run : MaximalRun source accept first mid stop)
    (stopped : stop < mid) (within : mid ≤ limit) :
    MaximalRun source accept first limit stop :=
  ⟨run.lower, Nat.le_trans run.upper within, run.accepted, fun _ => run.stopped stopped⟩

private theorem maximal_unique {source : ByteSource} {accept : Byte → Bool}
    {first limit left right : Nat}
    (l : MaximalRun source accept first limit left) (r : MaximalRun source accept first limit right) :
    left = right :=
  Nat.le_antisymm (r.longest l.upper l.accepted) (l.longest r.upper r.accepted)

def scalarChunk (buffer : ByteSource) (accept : Byte → Bool) (first : Nat) : Nat → ChunkResult
  | 0 => ⟨first, []⟩
  | count + 1 =>
    if accept (buffer first) then
      (scalarChunk buffer accept (first + 1) count).record first 1
    else ⟨first, [⟨first, 1⟩]⟩

theorem scalarChunk_correct (buffer : ByteSource) (accept : Byte → Bool) (first count : Nat) :
    let result := scalarChunk buffer accept first count
    MaximalRun buffer accept first (first + count) result.stop ∧
      ReadsWithin result.reads first (first + count) := by
  induction count generalizing first with
  | zero => exact ⟨empty_run first, by simp [scalarChunk, ReadsWithin]⟩
  | succ count ih =>
    by_cases next : accept (buffer first) = true
    · have ⟨tail, bounds⟩ := ih (first + 1)
      rw [show first + 1 + count = first + (count + 1) by omega] at tail bounds
      rw [scalarChunk, ite_eq_left next]
      exact ⟨prepend_run (by omega) (fun i lo hi => by rwa [show i = first by omega]) tail,
        reads_prepend bounds (by omega) (Nat.le_refl _) (.inl rfl) (by omega)⟩
    · have rejected := Bool.eq_false_iff.mpr next
      rw [scalarChunk, ite_eq_right next]
      refine ⟨⟨Nat.le_refl _, by dsimp; omega,
        fun _ lo hi => absurd (Nat.lt_of_le_of_lt lo hi) (Nat.lt_irrefl _), fun _ => rejected⟩, ?_⟩
      intro access read
      cases List.mem_singleton.mp read
      exact ⟨Nat.le_refl _, .inl rfl, by dsimp; omega⟩

/-- At a hit, the first scalar load starts at the same cursor as the last
word probe. With fewer than eight bytes, only scalar loads occur. -/
def untilChunk (buffer : ByteSource) (needles : List Byte) (first count : Nat) : ChunkResult :=
  if 8 ≤ count then
    if blockHasNeedle buffer needles first then
      (scalarChunk buffer (acceptsUntil needles) first count).record first 8
    else (untilChunk buffer needles (first + 8) (count - 8)).record first 8
  else scalarChunk buffer (acceptsUntil needles) first count
termination_by count
decreasing_by omega

theorem untilChunk_correct (buffer : ByteSource) (needles : List Byte) (first count : Nat) :
    let result := untilChunk buffer needles first count
    MaximalRun buffer (acceptsUntil needles) first (first + count) result.stop ∧
      ReadsWithin result.reads first (first + count) := by
  induction count using Nat.strongRecOn generalizing first with
  | ind count ih =>
    rw [untilChunk]
    split
    · split
      · have ⟨scalar, bounds⟩ := scalarChunk_correct buffer (acceptsUntil needles) first count
        exact ⟨scalar, reads_prepend bounds (Nat.le_refl _) (Nat.le_refl _) (.inr rfl) (by omega)⟩
      · rename_i wide hit
        have ⟨tail, bounds⟩ := ih (count - 8) (by omega) (first + 8)
        rw [show first + 8 + (count - 8) = first + count by omega] at tail bounds
        refine ⟨prepend_run (by omega) (fun i lo hi => ?_) tail,
          reads_prepend bounds (by omega) (Nat.le_refl _) (.inr rfl) (by omega)⟩
        simpa only [show first + (i - first) = i by omega] using
          block_without_needle buffer needles first (Bool.eq_false_iff.mpr hit) (i - first) (by omega)
    · exact scalarChunk_correct buffer (acceptsUntil needles) first count

inductive Helper where
  | word (letters : Bool)
  | special (needles : List Byte)

def Helper.accepts : Helper → Byte → Bool
  | .word letters, byte => if letters then Lexer.wordByte byte else Lexer.digitByte byte
  | .special needles, byte => acceptsUntil needles byte

def Helper.chunk (helper : Helper) (buffer : ByteSource) (count : Nat) : ChunkResult :=
  match helper with
  | .word letters => scalarChunk buffer (Lexer.driverWordByte letters) 0 count
  | .special needles => untilChunk buffer needles 0 count

theorem Helper.chunk_correct (helper : Helper) (buffer : ByteSource) (count : Nat) :
    let result := helper.chunk buffer count
    MaximalRun buffer helper.accepts 0 count result.stop ∧ ReadsWithin result.reads 0 count := by
  cases helper with
  | word letters =>
    have same : Lexer.driverWordByte letters = (Helper.word letters).accepts :=
      funext (Lexer.driver_word_class letters)
    rw [Helper.chunk, ← same]
    simpa only [Nat.zero_add] using scalarChunk_correct buffer (Lexer.driverWordByte letters) 0 count
  | special needles =>
    have same : (Helper.special needles).accepts = acceptsUntil needles := rfl
    rw [Helper.chunk, same]
    simpa only [Nat.zero_add] using untilChunk_correct buffer needles 0 count

def selectedWindow (selected : Selection) : Window :=
  selected.state.windows selected.index

def chunkCount (selected : Selection) (position limit : Nat) : Nat :=
  SourceWindow.scanCount (selectedWindow selected) position limit

def chunkOffset (selected : Selection) (position : Nat) : Nat :=
  SourceWindow.wordOffset position (selectedWindow selected).start

def scanChunkWith (scanner : ByteSource → Nat → ChunkResult)
    (selected : Selection) (position limit : Nat) : ChunkResult :=
  scanner ((selectedWindow selected).buffer ∘ (chunkOffset selected position + ·))
    (chunkCount selected position limit)

def scanChunk (helper : Helper) := scanChunkWith helper.chunk

structure WindowRead where
  index : Bool
  window : Window
  absolute : Nat
  offset : Nat
  width : Nat

def WindowRead.Safe (read : WindowRead) (sources : Corpus) (first limit : Nat) : Prop :=
  first ≤ read.absolute ∧ read.absolute + read.width ≤ limit ∧
    (read.width = 1 ∨ read.width = 8) ∧ read.offset + read.width ≤ read.window.size ∧
    read.window.size ≤ SourceWindow.windowBytes ∧
    ∀ i, i < read.width → sources.byte (read.absolute + i) = some (read.window.buffer (read.offset + i))

def locateReads (selected : Selection) (position : Nat) (reads : List Access) : List WindowRead :=
  reads.map fun read => ⟨selected.index, selectedWindow selected, position + read.offset,
    chunkOffset selected position + read.offset, read.width⟩

private theorem scanChunkWith_correct {sources : Corpus} {accept : Byte → Bool}
    {scanner : ByteSource → Nat → ChunkResult} {selected : Selection} {position limit : Nat}
    (correct : ∀ buffer count, MaximalRun buffer accept 0 count (scanner buffer count).stop ∧
      ReadsWithin (scanner buffer count).reads 0 count)
    (wellFormed : sources.WellFormed)
    (sound : selected.state.Sound sources) (pending : position < limit)
    (limitFits : limit ≤ sources.lastStop) (hit : (selectedWindow selected).hit position) :
    let count := chunkCount selected position limit
    let scanned := scanChunkWith scanner selected position limit
    0 < count ∧ position + count ≤ limit ∧
      MaximalRun (SourceNameHash.immutableByte sources) accept position
        (position + count) (position + scanned.stop) ∧
      ∀ read ∈ locateReads selected position scanned.reads, read.Safe sources position limit := by
  dsimp only [scanChunkWith, chunkCount, chunkOffset, selectedWindow] at *
  let window := selected.state.windows selected.index
  let count := SourceWindow.scanCount window position limit
  let byteAt := window.buffer ∘ (SourceWindow.wordOffset position window.start + ·)
  have wordFits := wellFormed.2.2
  have windowSound := sound selected.index
  have ⟨positive, extent, inLimit, bytes⟩ :=
    SourceWindow.scan_chunk_correct wordFits windowSound (by omega) pending hit
  have ⟨maximal, within⟩ := correct byteAt count
  have coherent : ∀ i, i < count → SourceNameHash.immutableByte sources (position + i) = byteAt i :=
    fun i hi => by
      simpa only [SourceNameHash.immutableByte, Option.getD_some, byteAt, Function.comp_apply] using
        congrArg (·.getD 0) (bytes i hi)
  dsimp only [window, count, byteAt] at maximal within coherent
  refine ⟨positive, inLimit, ⟨Nat.le_add_right _ _, Nat.add_le_add_left maximal.upper _, ?_, ?_⟩, ?_⟩
  · intro i lo hi
    rw [← Nat.add_sub_of_le lo, coherent (i - position) (by have := maximal.upper; omega)]
    exact maximal.accepted (i - position) (Nat.zero_le _) (by omega)
  · intro hi
    exact (congrArg accept (coherent _ (by omega))).trans (maximal.stopped (by omega))
  · intro read member
    obtain ⟨access, observed, rfl⟩ := List.mem_map.mp member
    obtain ⟨_, size, bounds⟩ := within access observed
    dsimp only [WindowRead.Safe, selectedWindow, chunkOffset]
    exact ⟨Nat.le_add_right _ _, by omega, size, by omega, windowSound.2.1, fun i hi => by
      simpa only [Nat.add_assoc] using bytes (access.offset + i) (by omega)⟩

theorem scanChunk_correct {sources : Corpus} {helper : Helper} {selected : Selection}
    {position limit : Nat} (wellFormed : sources.WellFormed)
    (sound : selected.state.Sound sources) (pending : position < limit)
    (limitFits : limit ≤ sources.lastStop) (hit : (selectedWindow selected).hit position) :
    let count := chunkCount selected position limit
    let scanned := scanChunk helper selected position limit
    0 < count ∧ position + count ≤ limit ∧
      MaximalRun (SourceNameHash.immutableByte sources) helper.accepts position
        (position + count) (position + scanned.stop) ∧
      ∀ read ∈ locateReads selected position scanned.reads, read.Safe sources position limit :=
  scanChunkWith_correct helper.chunk_correct wellFormed sound pending limitFits hit

structure SearchResult where
  stop : Nat
  state : State
  unused : List Reply
  reads : List WindowRead

def searchLoop (sources : Corpus) (helper : Helper) (limit : Nat) :
    Nat → Nat → State → List Reply → Option SearchResult
  | 0, position, state, replies =>
    if position < limit then none else some ⟨position, state, replies, []⟩
  | fuel + 1, position, state, replies =>
    if position < limit then do
      let selected ← SourceWindow.select sources position state replies
      let count := chunkCount selected position limit
      let scanned := scanChunk helper selected position limit
      let reads := locateReads selected position scanned.reads
      if scanned.stop < count then
        return ⟨position + scanned.stop, selected.state, selected.unused, reads⟩
      else
        let tail ← searchLoop sources helper limit fuel (position + count) selected.state selected.unused
        return { tail with reads := reads ++ tail.reads }
    else some ⟨position, state, replies, []⟩

/-- Every visited window must have a successful selection and refill
contract. A stop inside a window requires no further I/O replies. -/
inductive Plan (sources : Corpus) (helper : Helper) (limit : Nat) : Nat → State → List Reply → Prop where
  | done {position state replies} (finished : limit ≤ position) :
      Plan sources helper limit position state replies
  | stop {position state replies selected}
      (pending : position < limit) (ready : SourceWindow.ReadReady sources position state replies)
      (picked : SourceWindow.select sources position state replies = some selected)
      (found : (scanChunk helper selected position limit).stop < chunkCount selected position limit) :
      Plan sources helper limit position state replies
  | next {position state replies selected}
      (pending : position < limit) (ready : SourceWindow.ReadReady sources position state replies)
      (picked : SourceWindow.select sources position state replies = some selected)
      (exhausted : (scanChunk helper selected position limit).stop = chunkCount selected position limit)
      (tail : Plan sources helper limit (position + chunkCount selected position limit)
        selected.state selected.unused) : Plan sources helper limit position state replies

theorem WindowRead.Safe.widen {read : WindowRead} {sources : Corpus} {first later limit : Nat}
    (safe : read.Safe sources later limit) (lower : first ≤ later) : read.Safe sources first limit :=
  ⟨Nat.le_trans lower safe.1, safe.2⟩

private theorem select_scan_step {sources : Corpus} {helper : Helper}
    {position limit : Nat} {state : State} {replies : List Reply} {selected : Selection}
    (wellFormed : sources.WellFormed) (sound : state.Sound sources)
    (pending : position < limit) (limitFits : limit ≤ sources.lastStop)
    (ready : SourceWindow.ReadReady sources position state replies)
    (picked : SourceWindow.select sources position state replies = some selected) :
    let count := chunkCount selected position limit
    let scanned := scanChunk helper selected position limit
    selected.state.Sound sources ∧ 0 < count ∧ position + count ≤ limit ∧
      MaximalRun (SourceNameHash.immutableByte sources) helper.accepts position
        (position + count) (position + scanned.stop) ∧
      ∀ read ∈ locateReads selected position scanned.reads, read.Safe sources position limit := by
  obtain ⟨checked, chosen, nextSound, _, hit, _⟩ :=
    SourceWindow.select_sound wellFormed sound (by omega) ready
  cases Option.some.inj (picked.symm.trans chosen)
  exact ⟨nextSound, scanChunk_correct wellFormed nextSound pending limitFits hit⟩

theorem searchLoop_correct {sources : Corpus} {helper : Helper} {position limit : Nat}
    {state : State} {replies : List Reply} (plan : Plan sources helper limit position state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources) (ordered : position ≤ limit)
    (limitFits : limit ≤ sources.lastStop) (fuel : Nat) (enough : limit - position ≤ fuel) :
    ∃ result, searchLoop sources helper limit fuel position state replies = some result ∧
      MaximalRun (SourceNameHash.immutableByte sources) helper.accepts position limit result.stop ∧
      result.state.Sound sources ∧
      ∀ read ∈ result.reads, read.Safe sources position limit := by
  induction plan generalizing fuel with
  | @done position state replies finished =>
    obtain rfl : position = limit := by omega
    exact ⟨⟨position, state, replies, []⟩, by cases fuel <;> simp [searchLoop],
      empty_run position, sound, by simp⟩
  | @stop position state replies selected pending ready picked found =>
    obtain ⟨nextSound, _, within, maximal, bounded⟩ :=
      select_scan_step wellFormed sound pending limitFits ready picked
    cases fuel with
    | zero => omega
    | succ fuel =>
      let scanned := scanChunk helper selected position limit
      refine ⟨⟨position + scanned.stop, selected.state, selected.unused,
          locateReads selected position scanned.reads⟩, ?_,
        extend_stop maximal (Nat.add_lt_add_left found _) within, nextSound, bounded⟩
      simp [searchLoop, pending, picked, found, scanned]
  | @next position state replies selected pending ready picked exhausted _ ih =>
    obtain ⟨nextSound, positive, within, maximal, bounded⟩ :=
      select_scan_step wellFormed sound pending limitFits ready picked
    cases fuel with
    | zero => omega
    | succ fuel =>
      obtain ⟨result, completed, tail, finalSound, tailReads⟩ := ih nextSound within fuel (by omega)
      let here := locateReads selected position (scanChunk helper selected position limit).reads
      refine ⟨{ result with reads := here ++ result.reads }, ?_,
        prepend_run (Nat.le_add_right _ _) (fun i lo hi => maximal.accepted i lo (by rwa [exhausted])) tail,
        finalSound, ?_⟩
      · simp [searchLoop, pending, picked, exhausted, completed, here]
      · intro read member
        rcases List.mem_append.mp member with fromHere | fromTail
        · exact bounded read fromHere
        · exact (tailReads read fromTail).widen (Nat.le_add_right _ _)

def search (sources : Corpus) (helper : Helper) (first limit : Nat) (state : State)
    (replies : List Reply) : Option SearchResult :=
  searchLoop sources helper limit (limit - first) first state replies

theorem search_correct {sources : Corpus} {helper : Helper} {first limit : Nat}
    {state : State} {replies : List Reply} (plan : Plan sources helper limit first state replies)
    (wellFormed : sources.WellFormed) (sound : state.Sound sources) (ordered : first ≤ limit)
    (limitFits : limit ≤ sources.lastStop) :
    ∃ result, search sources helper first limit state replies = some result ∧
      result.stop = Lexer.runEnd (SourceNameHash.immutableByte sources) helper.accepts first limit ∧
      result.state.Sound sources ∧
      ∀ read ∈ result.reads, read.Safe sources first limit := by
  obtain ⟨result, completed, maximal, finalSound, bounded⟩ :=
    searchLoop_correct plan wellFormed sound ordered limitFits _ (Nat.le_refl _)
  exact ⟨result, completed, maximal_unique maximal (Lexer.runEnd_correct _ _ _ _ ordered), finalSound, bounded⟩

theorem WindowRead.Safe.address_extent {read : WindowRead} {sources : Corpus} {first limit : Nat}
    (safe : read.Safe sources first limit) {workspace addressWidth : Nat}
    (mapped : workspace + 65536 ≤ 2^addressWidth) :
    let pointer := workspace + SourceWindow.bufferOffset read.index + read.offset
    pointer + read.width ≤ workspace + 65536 ∧ pointer + read.width ≤ 2^addressWidth := by
  have ⟨_, _, _, fits, capacity, _⟩ := safe
  have windowFits : SourceWindow.bufferOffset read.index + SourceWindow.windowBytes ≤ 65536 := by
    cases read.index <;> decide
  dsimp; omega

theorem scanner_span_end {window : Window} {position limit : Nat}
    (ordered : position ≤ limit) (positionFits : position < 2^32)
    (windowFits : window.start + window.size < 2^32) (hit : window.hit position) :
    position + SourceWindow.scanCount window position limit = min (window.start + window.size) limit := by
  have covered := (SourceWindow.Window.hit_iff positionFits windowFits).mp hit
  unfold SourceWindow.scanCount
  rw [SourceWindow.Window.offset_eq_on_hit positionFits windowFits hit]
  omega

theorem scanner_cursor_arithmetic {position count cursor : Nat}
    (cursorFits : cursor ≤ count) (endFits : position + count < 2^32) :
    (BitVec.ofNat 32 count - BitVec.ofNat 32 cursor).toNat = count - cursor ∧
    (BitVec.ofNat 32 position + BitVec.ofNat 32 cursor).toNat = position + cursor := by
  refine ⟨(SourceWindow.wordOffset_eq_runtime (by omega) (by omega)).trans
    (by unfold SourceWindow.wordOffset; omega), ?_⟩
  rw [← BitVec.ofNat_add, BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega)]

/-- Address formed by the x86-64/RV64 scanner_span macro. The biased base
can wrap as a machine integer before adding the logical source offset. -/
theorem biased_window_address (base : BitVec 64) {position start : Nat} (within : start ≤ position) :
    base - BitVec.ofNat 64 start + BitVec.ofNat 64 position =
      base + BitVec.ofNat 64 (position - start) := by
  rw [show BitVec.ofNat 64 position = BitVec.ofNat 64 start + BitVec.ofNat 64 (position - start) by
    rw [← BitVec.ofNat_add, Nat.add_sub_of_le within], ← BitVec.add_assoc, BitVec.sub_add_cancel]

inductive NativeHelper where
  | word (letters : Bool)
  | brace

def NativeHelper.portable : NativeHelper → Helper
  | .word letters => .word letters
  | .brace => .special braceNeedles

def NativeHelper.accepts : NativeHelper → Byte → Bool
  | .word letters, byte => Lexer.driverWordByte letters byte
  | .brace, byte => acceptsUntil braceNeedles byte

def NativeHelper.chunk (helper : NativeHelper) (buffer : ByteSource) (count : Nat) : ChunkResult :=
  scalarChunk buffer helper.accepts 0 count

private theorem NativeHelper.chunk_correct (helper : NativeHelper) (buffer : ByteSource) (count : Nat) :
    let scanned := helper.chunk buffer count
    MaximalRun buffer helper.portable.accepts 0 count scanned.stop ∧ ReadsWithin scanned.reads 0 count := by
  have same : helper.portable.accepts = helper.accepts := funext fun byte => by
    cases helper with
    | word letters => exact (Lexer.driver_word_class letters byte).symm
    | brace => rfl
  rw [same]
  simpa only [NativeHelper.chunk, Nat.zero_add] using scalarChunk_correct buffer helper.accepts 0 count

/-- Both Linux wrappers scan the most recent window one byte at a time.
A miss goes directly to the portable helper. An exhausted prefix advances
the first argument to the clipped end before that tail call. -/
theorem native_current_window {sources : Corpus} {helper : NativeHelper} {state : State}
    {position limit : Nat} {replies : List Reply} (wellFormed : sources.WellFormed)
    (sound : state.Sound sources) (pending : position < limit) (limitFits : limit ≤ sources.lastStop)
    (hit : (state.windows state.recent).hit position) :
    let selected : Selection := ⟨state, state.recent, replies⟩
    let count := chunkCount selected position limit
    let scanned := scanChunkWith helper.chunk selected position limit
    let source := SourceNameHash.immutableByte sources
    let portable := Lexer.runEnd source helper.portable.accepts
    (if scanned.stop < count then position + scanned.stop
     else if position + count < limit then portable (position + count) limit else limit) =
      portable position limit ∧
      ∀ read ∈ locateReads selected position scanned.reads, read.Safe sources position limit := by
  dsimp only
  have ⟨_, prefixFits, scannedPrefix, bounded⟩ := scanChunkWith_correct
    (selected := ⟨state, state.recent, replies⟩) helper.chunk_correct wellFormed sound pending limitFits hit
  refine ⟨?_, bounded⟩
  have complete := Lexer.runEnd_correct (SourceNameHash.immutableByte sources)
    helper.portable.accepts position limit (by omega)
  have upper := scannedPrefix.upper
  split
  · exact maximal_unique (extend_stop scannedPrefix (by omega) prefixFits) complete
  · have exhausted : (scanChunkWith helper.chunk ⟨state, state.recent, replies⟩ position limit).stop =
        chunkCount ⟨state, state.recent, replies⟩ position limit := by omega
    have accepted : ∀ i, position ≤ i →
        i < position + chunkCount ⟨state, state.recent, replies⟩ position limit →
        helper.portable.accepts (SourceNameHash.immutableByte sources i) = true :=
      fun i lo hi => scannedPrefix.accepted i lo (by rwa [exhausted])
    split
    · exact maximal_unique (prepend_run (Nat.le_add_right _ _) accepted
        (Lexer.runEnd_correct _ _ _ _ prefixFits)) complete
    · exact maximal_unique ⟨by omega, Nat.le_refl _,
        by rwa [show position + _ = limit by omega] at accepted, fun h => absurd h (Nat.lt_irrefl _)⟩ complete

private def boundarySources : Corpus :=
  .more ⟨0, 32770, .embedded, fun i => if i = 32769 then 34 else 97⟩
    (.last ⟨32771, 2, .embedded, fun _ => 97⟩)

private def boundaryProbe (helper : Helper) (start : Nat) :
    Option (Nat × List (Nat × Nat)) :=
  (search boundarySources helper start 32773 State.initial []).map fun result =>
    (result.stop, result.reads.map fun read => (read.absolute, read.width))

theorem unaligned_quote_at_window_boundary :
    boundaryProbe (.special quoteNeedles) 32759 =
      some (32769, [(32759, 8), (32767, 1), (32768, 1), (32769, 1)]) := by decide +kernel

theorem line_stops_at_source_separator :
    boundaryProbe (.special lineNeedles) 32769 =
      some (32770, [(32769, 1), (32770, 1)]) := by decide +kernel

theorem word_stops_at_eof :
    boundaryProbe (.word true) 32771 = some (32773, [(32771, 1), (32772, 1)]) := by decide +kernel

end Dewdrop.LexerSearch
