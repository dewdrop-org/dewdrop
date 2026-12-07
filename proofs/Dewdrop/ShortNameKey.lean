import Dewdrop.Lexer
import Dewdrop.SourceNameEqual

/-! Candidate encoding for ordinary source identifiers. A nonempty short
spelling occupies the low bytes of a U64, least significant byte first.
Zero padding separates lengths because ordinary identifier bytes are
nonzero. The high bit distinguishes short spellings from hash candidates.
A hash candidate still requires exact spelling comparison. -/
namespace Dewdrop.ShortNameKey

open SourceWindow (Byte Buffer Corpus Window)
open SourceNameHash (rangeBytes immutableSpan immutableByte)
open SourceNameEqual (loadLE load64 rangeBytes_eq_iff)

abbrev Key := BitVec 64

def ByteInvariant (name : List Byte) : Prop :=
  ∀ byte ∈ name, 0 < byte.toNat ∧ byte.toNat < 128

theorem lexical_byte (byte : Byte) (accepted : Lexer.wordByte byte = true) :
    0 < byte.toNat ∧ byte.toNat < 128 := by
  have check : ∀ index : Fin 256, Lexer.wordByte (UInt8.ofNat index.val) = true →
      0 < index.val ∧ index.val < 128 := by decide +kernel
  exact check ⟨byte.toNat, byte.toBitVec.isLt⟩ (by simpa using accepted)

theorem lexical_bytes (name : List Byte) (accepted : name.all Lexer.wordByte = true) :
    ByteInvariant name := fun byte member => lexical_byte byte (List.all_eq_true.mp accepted byte member)

def packedNat : List Byte → Nat
  | [] => 0
  | first :: rest => first.toNat + 256 * packedNat rest

def pack (name : List Byte) : Key := BitVec.ofNat 64 (packedNat name)

theorem packed_bound (name : List Byte) : packedNat name < 256^name.length := by
  induction name with
  | nil => decide
  | cons first rest ih =>
    have byte : first.toNat < 256 := first.toBitVec.isLt
    simp only [packedNat, List.length_cons, Nat.pow_succ]
    omega

theorem pack_exact (name : List Byte) (fits : name.length ≤ 8) : (pack name).toNat = packedNat name := by
  have bound := packed_bound name
  have wide : 256^name.length ≤ 2^64 :=
    Nat.pow_le_pow_right (show 0 < 256 by decide) fits
  exact Nat.mod_eq_of_lt (Nat.lt_of_lt_of_le bound wide)

private theorem packed_nonzero (name : List Byte) (valid : ByteInvariant name) (nonempty : name ≠ []) :
    0 < packedNat name := by
  cases name with
  | nil => contradiction
  | cons first rest =>
    have positive := (valid first (List.mem_cons_self ..)).1
    simp only [packedNat]
    omega

theorem pack_nonzero {name : List Byte} (valid : ByteInvariant name) (nonempty : name ≠ [])
    (fits : name.length ≤ 8) : pack name ≠ 0#64 := by
  intro same
  have asNat := congrArg BitVec.toNat same
  rw [pack_exact name fits] at asNat
  have positive := packed_nonzero name valid nonempty
  change packedNat name = 0 at asNat
  omega

private theorem packed_injective {left right : List Byte}
    (leftValid : ByteInvariant left) (rightValid : ByteInvariant right)
    (equal : packedNat left = packedNat right) : left = right := by
  induction left generalizing right with
  | nil =>
    cases right with
    | nil => rfl
    | cons first rest =>
      have nonzero := packed_nonzero (first :: rest) rightValid (by simp)
      change 0 = packedNat (first :: rest) at equal
      omega
  | cons first rest ih =>
    cases right with
    | nil =>
      have nonzero := packed_nonzero (first :: rest) leftValid (by simp)
      change packedNat (first :: rest) = 0 at equal
      omega
    | cons other tail =>
      have lowLeft : first.toNat < 256 := first.toBitVec.isLt
      have lowRight : other.toNat < 256 := other.toBitVec.isLt
      simp only [packedNat] at equal
      have firstEqual : first = other := UInt8.toNat_inj.mp (by omega)
      have restEqual : packedNat rest = packedNat tail := by omega
      have restValid : ByteInvariant rest := fun byte member => leftValid byte (by simp [member])
      have tailValid : ByteInvariant tail := fun byte member => rightValid byte (by simp [member])
      rw [firstEqual, ih restValid tailValid restEqual]

/-- Equality holds across all supported lengths. Zero padding cannot hide
an extra ordinary name byte. -/
theorem pack_injective {left right : List Byte}
    (leftValid : ByteInvariant left) (rightValid : ByteInvariant right)
    (leftFits : left.length ≤ 8) (rightFits : right.length ≤ 8)
    (equal : pack left = pack right) : left = right := by
  have words := congrArg BitVec.toNat equal
  rw [pack_exact left leftFits, pack_exact right rightFits] at words
  exact packed_injective leftValid rightValid words

private theorem packed_ascii_bound {name : List Byte} (valid : ByteInvariant name) (nonempty : name ≠ []) :
    packedNat name < 128 * 256^(name.length - 1) := by
  induction name with
  | nil => contradiction
  | cons first rest ih =>
    cases rest with
    | nil =>
      have high := (valid first (by simp)).2
      simpa [packedNat] using high
    | cons next tail =>
      have bytes : ByteInvariant (next :: tail) := fun byte member => valid byte (by simp [member])
      have high := ih bytes (by simp)
      have low : first.toNat < 256 := first.toBitVec.isLt
      simp only [packedNat, List.length_cons, Nat.add_sub_cancel, Nat.pow_succ] at high ⊢
      omega

theorem pack_msb_clear {name : List Byte} (valid : ByteInvariant name) (fits : name.length ≤ 8) :
    (pack name).msb = false := by
  rw [BitVec.msb_eq_decide, pack_exact name fits]
  apply decide_eq_false_iff_not.mpr
  change ¬ 2^63 ≤ packedNat name
  by_cases nonempty : name = []
  · simp [nonempty, packedNat]
  · have ascii := packed_ascii_bound valid nonempty
    have extent : 128 * 256^(name.length - 1) ≤ 2^63 :=
      Nat.mul_le_mul_left 128 (Nat.pow_le_pow_right (show 0 < 256 by decide) (show name.length - 1 ≤ 7 by omega))
    omega

def longTag : Key := 0x8000000000000000

def keyOf (fingerprint : List Byte → Key) (name : List Byte) : Key :=
  if name.length ≤ 8 then pack name else fingerprint name ||| longTag

theorem long_key_tagged (fingerprint : List Byte → Key) (name : List Byte) (long : 8 < name.length) :
    (keyOf fingerprint name).msb = true := by
  simp [keyOf, Nat.not_le.mpr long, show longTag.msb = true by decide]

theorem short_key_clear (fingerprint : List Byte → Key) (name : List Byte)
    (valid : ByteInvariant name) (short : name.length ≤ 8) :
    (keyOf fingerprint name).msb = false := by
  simpa [keyOf, short] using pack_msb_clear valid short

theorem short_hit_exact (fingerprint : List Byte → Key) {query stored : List Byte}
    (queryValid : ByteInvariant query) (storedValid : ByteInvariant stored)
    (queryShort : query.length ≤ 8) (sameKey : keyOf fingerprint query = keyOf fingerprint stored) :
    query = stored := by
  by_cases storedShort : stored.length ≤ 8
  · exact pack_injective queryValid storedValid queryShort storedShort
      (by simpa [keyOf, queryShort, storedShort] using sameKey)
  · have tags := congrArg BitVec.msb sameKey
    rw [short_key_clear fingerprint query queryValid queryShort,
      long_key_tagged fingerprint stored (by omega)] at tags
    contradiction

/-- A direct comparison against the packed keyword constant is exact for
both short and long input names. -/
theorem keyword_guard_exact (fingerprint : List Byte → Key) {query keyword : List Byte}
    (queryValid : ByteInvariant query) (keywordValid : ByteInvariant keyword)
    (short : keyword.length ≤ 8) :
    (keyOf fingerprint query == pack keyword) = true ↔ query = keyword := by
  have keywordKey : keyOf fingerprint keyword = pack keyword := by simp [keyOf, short]
  rw [beq_iff_eq, ← keywordKey]
  exact ⟨fun equal => (short_hit_exact fingerprint keywordValid queryValid short equal.symm).symm,
    fun equal => congrArg (keyOf fingerprint) equal⟩

def candidateHit (query stored : Key) (compare : Unit → Bool) : Bool :=
  query == stored && (if query.msb then compare () else true)

theorem long_hit_compares (fingerprint : List Byte → Key) {query stored : List Byte}
    (long : 8 < query.length) (equal : keyOf fingerprint query = keyOf fingerprint stored)
    (compare : Unit → Bool) :
    candidateHit (keyOf fingerprint query) (keyOf fingerprint stored) compare = compare () := by
  simp [candidateHit, equal.symm, long_key_tagged fingerprint query long]

/-- The exact comparator is needed only for a tagged query with equal keys.
The theorem allows arbitrary collisions in the hash or the tagged key. -/
theorem candidate_exact (fingerprint : List Byte → Key) {query stored : List Byte}
    (queryValid : ByteInvariant query) (storedValid : ByteInvariant stored)
    (compare : Unit → Bool) (compareExact : 8 < query.length →
      keyOf fingerprint query = keyOf fingerprint stored → (compare () = true ↔ query = stored)) :
    candidateHit (keyOf fingerprint query) (keyOf fingerprint stored) compare = true ↔ query = stored := by
  by_cases sameKey : keyOf fingerprint query = keyOf fingerprint stored
  · by_cases short : query.length ≤ 8
    · have exact := short_hit_exact fingerprint queryValid storedValid short sameKey
      simp [candidateHit, short_key_clear fingerprint query queryValid short, sameKey.symm, exact]
    · have long : 8 < query.length := by omega
      rw [long_hit_compares fingerprint long sameKey]
      exact compareExact long sameKey
  · have different : query ≠ stored := fun eq => sameKey (congrArg (keyOf fingerprint) eq)
    simp [candidateHit, sameKey, different]

def shiftAmount (count : Nat) : Nat := 8 * (8 - count)

def clipShifts (word : Key) (count : Nat) : Key :=
  (word <<< shiftAmount count) >>> shiftAmount count

def clipMask (word : Key) (count : Nat) : Key :=
  word &&& BitVec.ofNat 64 (2^(8 * count) - 1)

theorem native_shift_count (count : Nat) (nonempty : 0 < count) :
    shiftAmount count < 64 ∧ shiftAmount count % 64 = shiftAmount count := by
  have fits : shiftAmount count < 64 := by unfold shiftAmount; omega
  exact ⟨fits, Nat.mod_eq_of_lt fits⟩

theorem clip_shifts_toNat (word : Key) (count : Nat) (fits : count ≤ 8) :
    (clipShifts word count).toNat = word.toNat % 2^(8 * count) := by
  have parts : 2^64 = 2^(8 * count) * 2^shiftAmount count := by
    rw [← Nat.pow_add]
    congr 1
    unfold shiftAmount
    omega
  simp only [clipShifts, BitVec.toNat_ushiftRight, BitVec.toNat_shiftLeft, Nat.shiftLeft_eq,
    Nat.shiftRight_eq_div_pow]
  rw [parts, Nat.mul_mod_mul_right]
  exact Nat.mul_div_cancel _ (Nat.two_pow_pos _)

theorem clip_mask_eq_shifts (word : Key) (count : Nat) (fits : count ≤ 8) :
    clipMask word count = clipShifts word count := by
  apply BitVec.eq_of_toNat_eq
  rw [clip_shifts_toNat word count fits, clipMask, BitVec.toNat_and, BitVec.toNat_ofNat]
  have extent : 2^(8 * count) ≤ 2^64 := Nat.pow_le_pow_right (by decide) (by omega)
  rw [Nat.mod_eq_of_lt (show 2^(8 * count) - 1 < 2^64 by
    have positive := Nat.two_pow_pos (8 * count)
    omega)]
  exact Nat.and_two_pow_sub_one_eq_mod _ _

private theorem range_length (memory : Buffer) (first count : Nat) :
    (rangeBytes memory first count).length = count := by
  induction count generalizing first with
  | zero => rfl
  | succ count ih => simp [rangeBytes, ih]

private def appendByte (key : Key) (byte : Byte) : Key :=
  (key <<< (8 : Nat)) ||| BitVec.ofNat 64 byte.toNat

private theorem appendByte_pack (name : List Byte) (byte : Byte) (room : name.length < 8) :
    appendByte (pack name) byte = pack (byte :: name) := by
  have bound := packed_bound name
  have power : 256^name.length ≤ 2^56 :=
    Nat.pow_le_pow_right (show 0 < 256 by decide) (show name.length ≤ 7 by omega)
  have byteFits : byte.toNat < 2^8 := byte.toBitVec.isLt
  have shifted : packedNat name <<< 8 < 2^64 := by
    rw [Nat.shiftLeft_eq]
    omega
  apply BitVec.eq_of_toNat_eq
  rw [appendByte, BitVec.toNat_or, BitVec.toNat_shiftLeft, pack_exact name (by omega),
    pack_exact (byte :: name) (by simp; omega), BitVec.toNat_ofNat, Nat.mod_eq_of_lt shifted,
    Nat.mod_eq_of_lt (show byte.toNat < 2^64 by omega), ← Nat.shiftLeft_add_eq_or_of_lt byteFits]
  rw [Nat.shiftLeft_eq]
  simp only [packedNat]
  omega

/-- When the window cannot supply an eight-byte load, the driver reads
bytes from the end of the name toward its start. -/
def reverseByteKey (name : List Byte) : Key := name.reverse.foldl appendByte 0#64

theorem reverse_byte_key_exact (name : List Byte) (fits : name.length ≤ 8) :
    reverseByteKey name = pack name := by
  induction name with
  | nil => rfl
  | cons first rest ih =>
    have room : rest.length < 8 := by simp only [List.length_cons] at fits; omega
    simp only [reverseByteKey, List.reverse_cons, List.foldl_append, List.foldl_cons, List.foldl_nil]
    change appendByte (reverseByteKey rest) first = _
    rw [ih (by omega), appendByte_pack rest first room]

private theorem loadLE_packs (memory : Buffer) (first count : Nat) :
    loadLE memory first count = packedNat (rangeBytes memory first count) := by
  induction count generalizing first with
  | zero => rfl
  | succ count ih => simp [loadLE, packedNat, rangeBytes, ih]

private theorem loadLE_split (memory : Buffer) (first count rest : Nat) :
    loadLE memory first (count + rest) =
      loadLE memory first count + 256^count * loadLE memory (first + count) rest := by
  induction count generalizing first with
  | zero => simp [loadLE]
  | succ count ih =>
    rw [show count + 1 + rest = count + rest + 1 by omega]
    simp [loadLE, ih, Nat.pow_succ, Nat.mul_add, Nat.mul_assoc, Nat.mul_left_comm, Nat.add_assoc,
      Nat.add_comm 1 count]

/-- An eight-byte little-endian read, clipped by the native pair of shifts,
equals packing just the identifier bytes. The remaining loaded bytes can
have arbitrary values. -/
theorem clipped_load_exact (memory : Buffer) (first count : Nat) (fits : count ≤ 8) :
    clipShifts (load64 memory first).toBitVec count = pack (rangeBytes memory first count) := by
  have shortLength := range_length memory first count
  have loadFits (n : Nat) : loadLE memory first n < 256^n := by
    rw [loadLE_packs]
    simpa [range_length] using packed_bound (rangeBytes memory first n)
  have loaded : (load64 memory first).toBitVec.toNat = loadLE memory first 8 :=
    Nat.mod_eq_of_lt (loadFits 8)
  have split := loadLE_split memory first count (8 - count)
  rw [show count + (8 - count) = 8 by omega] at split
  apply BitVec.eq_of_toNat_eq
  rw [clip_shifts_toNat _ _ fits, loaded, pack_exact _ (by simpa [shortLength] using fits),
    ← loadLE_packs, split]
  rw [show 2^(8 * count) = 256^count from Nat.pow_mul 2 8 count]
  simp [Nat.add_mod, Nat.mod_eq_of_lt (loadFits count)]

/-- The active window must cover all eight loaded bytes. The clipped word
then encodes the immutable source span regardless of the trailing bytes. -/
theorem active_window_key {sources : Corpus} {window : Window} {first count : Nat}
    (sound : window.Sound sources) (addressable : sources.lastStop < 2^32)
    (limit : first + count ≤ sources.lastStop) (nonempty : 0 < count) (fits : count ≤ 8)
    (hit : window.hit first) (readable : SourceWindow.wordOffset first window.start + 8 ≤ window.size) :
    clipShifts (load64 window.buffer (SourceWindow.wordOffset first window.start)).toBitVec count =
      pack (immutableSpan sources first (first + count)) := by
  have firstFits : first < 2^32 := by omega
  have pending : first < first + count := by omega
  have checked := SourceWindow.scan_chunk_correct (limit := first + count)
    addressable sound firstFits pending hit
  have clip : SourceWindow.scanCount window first (first + count) = count := by
    unfold SourceWindow.scanCount
    rw [show first + count - first = count by omega, Nat.min_eq_right (by omega)]
  rw [clip] at checked
  rw [clipped_load_exact _ _ _ fits]
  congr 1
  rw [immutableSpan, show first + count - first = count by omega, rangeBytes_eq_iff]
  intro i inside
  simp [immutableByte, checked.2.2.2 i inside]

end Dewdrop.ShortNameKey
