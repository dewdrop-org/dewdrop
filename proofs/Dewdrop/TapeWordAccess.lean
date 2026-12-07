import Dewdrop.ReferenceStorage
import Dewdrop.TapePacking

/-!
Byte access for the retained tape in `runtime/linux/compiler_hot_paths.S`
and `runtime/driver/tape.dew`. Natural-number addresses model the nonwrapping
mapped slots supplied by the driver. The two short-row cases start after tag
dispatch and consumption of the tag byte. Their logical input ends at the byte
count in the header, even when the word view contains additional padding.
-/
namespace Dewdrop.TapeWordAccess

open ReferenceStorage (Memory Byte)

inductive Kind where
  | zero | byte | half | word
  deriving DecidableEq, Repr

/-- Widths in `.Lload_widths` and in the Dew driver's packed width table. -/
def Kind.width : Kind → Nat
  | .zero => 0
  | .byte => 1
  | .half => 2
  | .word => 4

/-- The four 32-bit masks in `.Lload_widths`. -/
def Kind.mask : Kind → Nat
  | .zero => 0
  | .byte => 255
  | .half => 65535
  | .word => 4294967295

theorem Kind.width_le (kind : Kind) : kind.width ≤ 4 := by cases kind <;> decide

def readLE (memory : Memory) (address : Nat) : Nat → Nat
  | 0 => 0
  | width + 1 => (memory address).toNat + 256 * readLE memory (address + 1) width

theorem readLE_fits (memory : Memory) (address width : Nat) :
    readLE memory address width < 256 ^ width := by
  induction width generalizing address with
  | zero => simp [readLE]
  | succ width ih =>
    have byte := (memory address).isLt
    change (memory address).toNat < 256 at byte
    have rest := ih (address + 1)
    simp only [readLE, Nat.pow_succ]
    omega

theorem readLE_append (memory : Memory) (address width rest : Nat) :
    readLE memory address (width + rest) =
      readLE memory address width + 256 ^ width * readLE memory (address + width) rest := by
  induction width generalizing address with
  | zero => simp [readLE]
  | succ width ih =>
    have lengths : width + 1 + rest = (width + rest) + 1 := by omega
    rw [lengths]
    simp only [readLE, ih (address + 1), Nat.pow_succ, Nat.mul_add]
    rw [show address + 1 + width = address + (width + 1) by omega]
    ac_rfl

/-- A 4-byte load followed by the production mask observes precisely its
logical field. The high bytes may have arbitrary values. -/
theorem andMask_exact (memory : Memory) (address : Nat) (kind : Kind) :
    readLE memory address 4 &&& kind.mask = readLE memory address kind.width := by
  have mask : kind.mask = 2 ^ (8 * kind.width) - 1 := by cases kind <;> decide
  have pow : 2 ^ (8 * kind.width) = 256 ^ kind.width := by cases kind <;> decide
  rw [mask, Nat.and_two_pow_sub_one_eq_mod, pow]
  conv => lhs; lhs; rw [← Nat.add_sub_of_le kind.width_le]
  rw [readLE_append, Nat.mul_comm (256 ^ kind.width), Nat.add_mul_mod_self_right,
    Nat.mod_eq_of_lt (readLE_fits _ _ _)]

/-- An actual memory operand in a load schedule. -/
structure Access where
  address : Nat
  width : Nat
  deriving Repr

def Within (base bodyEnd : Nat) (reads : List Access) : Prop :=
  ∀ read ∈ reads, base ≤ read.address ∧ read.address + read.width ≤ bodyEnd

def scalarReads (p : Nat) (left right : Kind) : List Access :=
  [⟨p, 1⟩, ⟨p + 1, 4⟩, ⟨p + 1 + left.width, 4⟩,
    ⟨p + 1 + left.width + right.width, 1⟩]

/-- `.Lload_short_scalar` and the corresponding Dew path read the byte
opcode, two masked operands and byte type inside the logical body. -/
theorem scalarReads_safe (p bodyEnd : Nat) (left right : Kind)
    (guard : p + 10 ≤ bodyEnd) : Within p bodyEnd (scalarReads p left right) := by
  have hl := left.width_le
  have hr := right.width_le
  intro access member
  simp only [scalarReads, List.mem_cons, List.not_mem_nil, or_false] at member
  rcases member with rfl | rfl | rfl | rfl <;>
    simp only <;> constructor <;> omega

def threeReads (p : Nat) (a b c : Kind) (extra : Bool) : List Access :=
  let fourth := p + a.width + b.width + c.width
  [⟨p, 4⟩, ⟨p + a.width, 4⟩, ⟨p + a.width + b.width, 4⟩] ++
    (if extra then [⟨fourth, 1⟩] else []) ++ [⟨fourth + extra.toNat, 1⟩]

/-- `.Lload_short_3field` can read four bytes even at a zero-width field. Its
14-byte gate covers all three wide reads, the optional fourth byte and type. -/
theorem threeReads_safe (p bodyEnd : Nat) (a b c : Kind) (extra : Bool)
    (guard : p + 14 ≤ bodyEnd) : Within p bodyEnd (threeReads p a b c extra) := by
  have ha := a.width_le
  have hb := b.width_le
  have hc := c.width_le
  cases extra <;> intro access member <;>
    simp [threeReads] at member
  · rcases member with rfl | rfl | rfl | rfl <;>
      dsimp only <;> constructor <;> omega
  · rcases member with rfl | rfl | rfl | rfl | rfl <;>
      dsimp only <;> constructor <;> omega

/-- Actual cursor advancement depends on the encoded widths, never on the
four-byte access size. -/
def scalarNext (p : Nat) (left right : Kind) :=
  p + 1 + left.width + right.width + 1

def threeNext (p : Nat) (a b c : Kind) (extra : Bool) :=
  p + a.width + b.width + c.width + extra.toNat + 1

def scalarValues (memory : Memory) (p : Nat) (left right : Kind) (wide : Bool) : List Nat :=
  let x := p + 1
  let y := x + left.width
  let z := y + right.width
  let read := fun addr kind => if wide then readLE memory addr 4 &&& Kind.mask kind
    else readLE memory addr (Kind.width kind)
  [readLE memory p 1, read x left, read y right, 0, 0, 0, readLE memory z 1]

def threeValues (memory : Memory) (p : Nat) (a b c : Kind) (extra wide : Bool) : List Nat :=
  let q := p + a.width
  let r := q + b.width
  let s := r + c.width
  let read := fun addr kind => if wide then readLE memory addr 4 &&& Kind.mask kind
    else readLE memory addr (Kind.width kind)
  [read p a, read q b, read r c, readLE memory s extra.toNat, 0, 0,
    readLE memory (s + extra.toNat) 1]

def scalarLoad (memory : Memory) (p bodyEnd : Nat) (left right : Kind) :
    Option (List Nat × Nat) :=
  if p + 10 ≤ bodyEnd then
    some (scalarValues memory p left right true, scalarNext p left right)
  else if scalarNext p left right ≤ bodyEnd then
    some (scalarValues memory p left right false, scalarNext p left right)
  else none

def threeLoad (memory : Memory) (p bodyEnd : Nat) (a b c : Kind) (extra : Bool) :
    Option (List Nat × Nat) :=
  if p + 14 ≤ bodyEnd then
    some (threeValues memory p a b c extra true, threeNext p a b c extra)
  else if threeNext p a b c extra ≤ bodyEnd then
    some (threeValues memory p a b c extra false, threeNext p a b c extra)
  else none

/-- Includes the final row: when its exact payload fits but fewer than ten
bytes remain, the generic field loads produce the same seven words. -/
theorem scalarLoad_exact (memory : Memory) (p bodyEnd : Nat) (left right : Kind) :
    scalarLoad memory p bodyEnd left right =
      if scalarNext p left right ≤ bodyEnd then
        some (scalarValues memory p left right false, scalarNext p left right)
      else none := by
  unfold scalarLoad
  split
  · rename_i guard
    have hl := left.width_le
    have hr := right.width_le
    have fits : scalarNext p left right ≤ bodyEnd := by unfold scalarNext; omega
    simp [fits, scalarValues, andMask_exact]
  · rfl

theorem threeLoad_exact (memory : Memory) (p bodyEnd : Nat) (a b c : Kind) (extra : Bool) :
    threeLoad memory p bodyEnd a b c extra =
      if threeNext p a b c extra ≤ bodyEnd then
        some (threeValues memory p a b c extra false, threeNext p a b c extra)
      else none := by
  unfold threeLoad
  split
  · rename_i guard
    have ha := a.width_le
    have hb := b.width_le
    have hc := c.width_le
    have fits : threeNext p a b c extra ≤ bodyEnd := by
      cases extra <;> simp [threeNext] <;> omega
    simp [fits, threeValues, andMask_exact]
  · rfl

def fieldBytes : List Kind → Nat
  | [] => 0
  | kind :: rest => kind.width + fieldBytes rest

/-- Physical accesses of the generic loop, which emits zero for kind 0
without reading from the packed input. -/
def fieldReads (p : Nat) : List Kind → List Access
  | [] => []
  | kind :: rest =>
    (if kind.width = 0 then [] else [⟨p, kind.width⟩]) ++ fieldReads (p + kind.width) rest

theorem fieldReads_safe (p bodyEnd : Nat) (kinds : List Kind)
    (fits : p + fieldBytes kinds ≤ bodyEnd) : Within p bodyEnd (fieldReads p kinds) := by
  induction kinds generalizing p with
  | nil => simp [Within, fieldReads]
  | cons kind rest ih =>
    have tailFits : p + kind.width + fieldBytes rest ≤ bodyEnd := by
      simp only [fieldBytes] at fits
      omega
    have tailSafe := ih (p + kind.width) tailFits
    intro access member
    simp only [fieldReads, List.mem_append] at member
    rcases member with head | tail
    · split at head
      · simp at head
      · simp only [List.mem_singleton] at head
        subst access
        constructor
        · exact Nat.le_refl _
        · dsimp only
          omega
    · obtain ⟨lower, upper⟩ := tailSafe access tail
      exact ⟨by omega, upper⟩

def scalarKinds (left right : Kind) : List Kind :=
  [.byte, left, right, .zero, .zero, .zero, .byte]

def threeKinds (a b c : Kind) (extra : Bool) : List Kind :=
  [a, b, c, if extra then .byte else .zero, .zero, .zero, .byte]

/-- The assembly branch and the generic fallback both stay within the
declared byte count whenever the scalar row is successfully read. -/
theorem scalarLoad_footprint (memory : Memory) (p bodyEnd : Nat) (left right : Kind)
    {result : List Nat × Nat} (success : scalarLoad memory p bodyEnd left right = some result) :
    Within p bodyEnd
      (if p + 10 ≤ bodyEnd then scalarReads p left right else fieldReads p (scalarKinds left right)) := by
  split
  · exact scalarReads_safe _ _ _ _ (by assumption)
  · rw [scalarLoad_exact] at success
    split at success
    · rename_i fits
      apply fieldReads_safe
      simp [scalarKinds, fieldBytes, Kind.width, scalarNext] at fits ⊢
      omega
    · contradiction

theorem threeLoad_footprint (memory : Memory) (p bodyEnd : Nat) (a b c : Kind) (extra : Bool)
    {result : List Nat × Nat} (success : threeLoad memory p bodyEnd a b c extra = some result) :
    Within p bodyEnd
      (if p + 14 ≤ bodyEnd then threeReads p a b c extra else fieldReads p (threeKinds a b c extra)) := by
  split
  · exact threeReads_safe _ _ _ _ _ _ (by assumption)
  · rw [threeLoad_exact] at success
    split at success
    · rename_i fits
      apply fieldReads_safe
      cases extra <;> simp [threeKinds, fieldBytes, Kind.width, threeNext] at * <;> omega
    · contradiction

theorem fieldBytes_bound (kinds : List Kind) : fieldBytes kinds ≤ 4 * kinds.length := by
  induction kinds with
  | nil => decide
  | cons kind rest ih =>
    have width := kind.width_le
    simp only [fieldBytes, List.length_cons]
    omega

theorem generic_row_reservation {kinds : List Kind} {tagBytes : Nat}
    (cells : kinds.length = 7) (tagBound : tagBytes ≤ 3) :
    tagBytes + fieldBytes kinds ≤ 31 := by
  have width := fieldBytes_bound kinds
  omega

def bytesAt (memory : Memory) (p : Nat) : Nat → List Nat
  | 0 => []
  | n + 1 => (memory p).toNat :: bytesAt memory (p + 1) n

/-- The byte-memory reads implement the existing abstract tape codec's
little-endian `loadBytes` primitive. -/
theorem loadBytes_bytesAt (memory : Memory) (p width : Nat) (suffix : List Nat) :
    TapePacking.loadBytes width (bytesAt memory p width ++ suffix) =
      some (readLE memory p width, suffix) := by
  induction width generalizing p with
  | zero => rfl
  | succ width ih =>
    simp only [bytesAt, List.cons_append, TapePacking.loadBytes, ih, readLE]
    rfl

def payloadWords (byteCount : Nat) : Nat := (byteCount + 3) / 4

def cacheWords (byteCount : Nat) : Nat := 3 + payloadWords byteCount

/-- The assembly header and Dew `tape_cache_words` use the same rounding.
Padding provides up to three allocated bytes, but does not extend bodyEnd. -/
theorem cache_extent {slotWords start byteCount : Nat}
    (header : start + cacheWords byteCount ≤ slotWords) :
    byteCount ≤ 4 * payloadWords byteCount ∧
    4 * payloadWords byteCount - byteCount < 4 ∧
    4 * start + 12 + byteCount ≤ 4 * slotWords := by
  unfold cacheWords payloadWords at *
  omega


/-- One-, two- and four-byte little-endian stores used by the packer. The
footprint is independent of address alignment. -/
def writeLE (memory : Memory) (address width value : Nat) : Memory := fun i =>
  if address ≤ i ∧ i < address + width then
    BitVec.ofNat 8 (value / 256 ^ (i - address))
  else memory i

theorem writeLE_outside (memory : Memory) (address width value : Nat) {i : Nat}
    (outside : i < address ∨ address + width ≤ i) :
    writeLE memory address width value i = memory i := by
  simp [writeLE, show ¬(address ≤ i ∧ i < address + width) by omega]

theorem writeLE_byte (memory : Memory) (address width value : Nat) {i : Nat}
    (inRange : i < width) :
    writeLE memory address width value (address + i) =
      BitVec.ofNat 8 (value / 256 ^ i) := by
  simp [writeLE, show address + i < address + width by omega]

structure Chunk where
  logical : Nat
  physical : Nat
  value : Nat
  deriving Repr

def logicalSize (pieces : List Chunk) : Nat := (pieces.map Chunk.logical).sum

def emitChunks (wide : Bool) (memory : Memory) (p : Nat) : List Chunk → Memory
  | [] => memory
  | part :: rest =>
      emitChunks wide (writeLE memory p (if wide then part.physical else part.logical) part.value)
        (p + part.logical) rest

/-- If a store writes extra high bytes, the following store starts at its
logical end. All published payload bytes agree with narrow stores. This also
handles zero-width operands and the final store of the final row. -/
theorem emitChunks_prefix (pieces : List Chunk) (before exact : Memory) (p : Nat)
    (widths : ∀ part ∈ pieces, part.logical ≤ part.physical)
    (prefixEq : ∀ i < p, before i = exact i) :
    ∀ i < p + logicalSize pieces,
      emitChunks true before p pieces i = emitChunks false exact p pieces i := by
  induction pieces generalizing before exact p with
  | nil => simpa [emitChunks, logicalSize] using prefixEq
  | cons part rest ih =>
    have partFits := widths part (.head _)
    have remaining : ∀ chunk ∈ rest, chunk.logical ≤ chunk.physical :=
      fun chunk mem => widths chunk (.tail _ mem)
    have agree : ∀ i < p + part.logical,
        writeLE before p part.physical part.value i =
          writeLE exact p part.logical part.value i := by
      intro i within
      by_cases pastStart : p ≤ i
      · have inBoth : i < p + part.physical := by omega
        simp [writeLE, pastStart, within, inBoth]
      · have prev : i < p := by omega
        rw [writeLE_outside _ _ _ _ (.inl prev), writeLE_outside _ _ _ _ (.inl prev)]
        exact prefixEq i prev
    intro i within
    simp only [logicalSize, List.map_cons, List.sum_cons] at within
    exact ih _ _ _ remaining agree i (by
      simp only [logicalSize]
      omega)

def Kind.tag : Kind → Nat
  | .zero => 0
  | .byte => 1
  | .half => 2
  | .word => 3

/-- `.Lsave_common_row` and the matching Dew path, including its zero-type
long tag. This branch is entered only after the opcode/type/zero-fields tests. -/
def commonChunks (op ty left right : Nat) (a b : Kind) : List Chunk :=
  let fields := 1 + 4 * a.tag + 16 * b.tag
  let tag := if ty = 0 then fields + 128 else fields + 4
  let tagWidth := if ty = 0 then 2 else 1
  [⟨tagWidth, tagWidth, tag⟩, ⟨1, 1, op⟩, ⟨a.width, 4, left⟩, ⟨b.width, 4, right⟩] ++
    (if ty = 0 then [] else [⟨1, 1, ty⟩])

def writes (p : Nat) : List Chunk → List Access
  | [] => []
  | head :: tail => ⟨p, head.physical⟩ :: writes (p + head.logical) tail

/-- The widest actual common-row write operand ends at most eleven bytes
after the row start. This bound is independent of field alignment. -/
theorem commonWrites_safe (p op ty left right : Nat) (a b : Kind) :
    Within p (p + 11) (writes p (commonChunks op ty left right a b)) := by
  have ha := a.width_le
  have hb := b.width_le
  intro access member
  by_cases tyZero : ty = 0
  · simp [commonChunks, tyZero, writes] at member
    rcases member with rfl | rfl | rfl | rfl <;> dsimp only <;> constructor <;> omega
  · simp [commonChunks, tyZero, writes] at member
    rcases member with rfl | rfl | rfl | rfl | rfl <;> dsimp only <;> constructor <;> omega

theorem commonSave_exact (memory : Memory) (p op ty left right : Nat) (a b : Kind)
    (i : Nat) (inPrefix : i < p + logicalSize (commonChunks op ty left right a b)) :
    emitChunks true memory p (commonChunks op ty left right a b) i =
      emitChunks false memory p (commonChunks op ty left right a b) i := by
  apply emitChunks_prefix _ _ _ _ _ (fun _ _ => rfl) _ inPrefix
  intro part member
  have ha := a.width_le
  have hb := b.width_le
  by_cases tyZero : ty = 0
  · simp [commonChunks, tyZero] at member
    rcases member with rfl | rfl | rfl | rfl <;> simp_all
  · simp [commonChunks, tyZero] at member
    rcases member with rfl | rfl | rfl | rfl | rfl <;> simp_all

/-- The 31-byte per-row reservation is three tag bytes (including a possible
escape) and up to seven four-byte fields. This is the prefix invariant used
for both the assembly capacity check and the Dew growth request. -/
theorem row_reservation {previous next emitted bodyBase capacity extent : Nat}
    (bytesBefore : emitted ≤ 31 * previous) (rowPresent : previous < next)
    (rowFootprint : extent ≤ 31)
    (reserved : bodyBase + 4 * payloadWords (31 * next) ≤ capacity) :
    bodyBase + emitted + extent ≤ capacity := by
  unfold payloadWords at reserved
  omega


/-- The native fast saver checks a 32-bit truncation and zero extension of
`31 * rows` before any writes. Accepted calls can store the actual byte count
in the header without loss, even at the last row's worst-case size. -/
theorem saved_bytes_exact (rows bytes : Nat)
    (guard : (UInt32.ofNat (31 * rows)).toNat = 31 * rows)
    (logicalBound : bytes ≤ 31 * rows) :
    (UInt32.ofNat bytes).toNat = bytes := by
  have limit := UInt32.toNat_lt_size (UInt32.ofNat (31 * rows))
  rw [guard] at limit
  exact UInt32.toNat_ofNat_of_lt (Nat.lt_of_le_of_lt logicalBound limit)

/-- Exactly the enumerated 32-bit range passes the `mov %eax,%r11d; cmp`
guard. Larger reservations continue through the Dew saver, which checks the
actual byte count rather than committing a truncated count. -/
theorem reservation_guard_iff (rows : Nat) :
    (UInt32.ofNat (31 * rows)).toNat = 31 * rows ↔ 31 * rows < UInt32.size := by
  constructor
  · intro guard
    have limit := UInt32.toNat_lt_size (UInt32.ofNat (31 * rows))
    rwa [guard] at limit
  · intro limit
    exact UInt32.toNat_ofNat_of_lt limit

/-- The three header words and the padded reserved payload fit the writable
slot. In particular a common-row wide store is safe on the final row. -/
theorem final_common_writes {slotWords start lastRow emitted op ty left right : Nat}
    (a b : Kind) (bytesBefore : emitted ≤ 31 * lastRow)
    (reserved : start + cacheWords (31 * (lastRow + 1)) ≤ slotWords) :
    Within (4 * start + 12 + emitted) (4 * slotWords)
      (writes (4 * start + 12 + emitted) (commonChunks op ty left right a b)) := by
  have bound : 4 * start + 12 + emitted + 11 ≤ 4 * slotWords :=
    row_reservation (next := lastRow + 1) (bodyBase := 4 * start + 12) bytesBefore (Nat.lt_succ_self _) (by decide) (by
      unfold cacheWords at reserved
      omega)
  intro access member
  have safe := commonWrites_safe _ op ty left right a b access member
  exact ⟨safe.1, Nat.le_trans safe.2 bound⟩

/-- Every four-byte field read from the uncompressed input fits within its
28-byte row, including the last field of the last row. -/
theorem source_field_in_slot {slotWords rows row field : Nat}
    (input : 7 * rows ≤ slotWords) (rowExists : row < rows) (fieldExists : field < 7) :
    28 * row + 4 * field + 4 ≤ 4 * slotWords := by omega

/-- The common row's two-word zero test loads eight bytes at offset 16.
The other 64-bit test used for argument links loads at offset 20. -/
theorem source_pair_in_slot {slotWords rows row field : Nat}
    (input : 7 * rows ≤ slotWords) (rowExists : row < rows) (pairExists : field + 2 ≤ 7) :
    28 * row + 4 * field + 8 ≤ 4 * slotWords := by omega

/-- Only word-rounding padding is zeroed at commit. This may overwrite the
extra high bytes of the final common-row store inside the published word
view. Any extra writes after that view remain in the reserved allocation. -/
def finishPadding (memory : Memory) (bodyBase bytes : Nat) : Memory :=
  writeLE memory (bodyBase + bytes) (4 * payloadWords bytes - bytes) 0

theorem finishPadding_payload (memory : Memory) (bodyBase bytes i : Nat)
    (payload : i < bodyBase + bytes) : finishPadding memory bodyBase bytes i = memory i :=
  writeLE_outside _ _ _ _ (.inl payload)

theorem finishPadding_zero (memory : Memory) (bodyBase bytes i : Nat)
    (padding : bodyBase + bytes ≤ i ∧ i < bodyBase + 4 * payloadWords bytes) :
    finishPadding memory bodyBase bytes i = 0 := by
  unfold finishPadding writeLE
  simp [padding.1, show i < bodyBase + bytes + (4 * payloadWords bytes - bytes) by omega]

end Dewdrop.TapeWordAccess
