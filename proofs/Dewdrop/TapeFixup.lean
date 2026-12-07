import Dewdrop.TapeCompactionCopy

/-!
Word stores after the forward copy in `compact_cached_tape`. The body
loop saves the mask and opcode before its first store, then reads the
current fifth field for the tagged call-result case.
-/
namespace Dewdrop.TapeFixup

open TapeSpecial (Row)
open TapeCompaction
open TapeCompactionCopy (Memory readRow rowWord RowsAt readRows)

private def store (mem : Memory) (target value : Nat) : Memory :=
  fun word => if word = target then value else mem word

private theorem row_congr {before after : Memory} {base : Nat}
    (agrees : ∀ field < 7, after (base + field) = before (base + field)) :
    readRow after base = readRow before base := by
  simp only [readRow, agrees 0 (by decide), agrees 1 (by decide), agrees 2 (by decide),
    agrees 3 (by decide), agrees 4 (by decide), agrees 5 (by decide), agrees 6 (by decide)]

private theorem rowWord_read (mem : Memory) {base field : Nat} (valid : field < 7) :
    rowWord (readRow mem base) field = mem (base + field) := by
  have cases : field = 0 ∨ field = 1 ∨ field = 2 ∨ field = 3 ∨ field = 4 ∨ field = 5 ∨ field = 6 := by omega
  rcases cases with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> rfl

private theorem store_five (mem : Memory) (base value : Nat) :
    readRow (store mem (base + 5) value) base = {readRow mem base with f5 := value} := by
  simp [store, readRow]

/-- The bound limits the number of iterations. On each iteration the
relocation reads the current memory at exactly the address it writes. -/
private def fields (relocation : Nat → Nat) (base : Nat) (continues selected : Nat → Bool) :
    Nat → Nat → Memory → Memory
  | 0, _, mem => mem
  | fuel + 1, field, mem =>
    if continues field then
      let next := if selected field then
        store mem (base + field) (relocation (mem (base + field))) else mem
      fields relocation base continues selected fuel (field + 1) next
    else mem

private theorem fields_outside (relocation : Nat → Nat) (base : Nat) (continues selected : Nat → Bool)
    (fuel first : Nat) (mem : Memory) (word : Nat)
    (outside : word < base + first ∨ base + first + fuel ≤ word) :
    fields relocation base continues selected fuel first mem word = mem word := by
  induction fuel generalizing first mem with
  | zero => rfl
  | succ fuel ih =>
    have tail : word < base + (first + 1) ∨ base + (first + 1) + fuel ≤ word := by
      rcases outside with before | after
      · exact Or.inl (by omega)
      · exact Or.inr (by omega)
    have different : word ≠ base + first := by omega
    by_cases proceed : continues first = true
    · rw [fields, ite_eq_left proceed, ih _ _ tail]
      by_cases chosen : selected first = true <;> simp [chosen, store, different]
    · simp [fields, proceed]

private theorem fields_inside (relocation : Nat → Nat) (base : Nat) (continues selected : Nat → Bool)
    (stop : ∀ i j, i ≤ j → continues i ≠ true → selected j = false)
    (fuel first : Nat) (mem : Memory) (field : Nat)
    (atOrAfter : first ≤ field) (before : field < first + fuel) :
    fields relocation base continues selected fuel first mem (base + field) =
      if selected field then relocation (mem (base + field)) else mem (base + field) := by
  induction fuel generalizing first mem with
  | zero => omega
  | succ fuel ih =>
    by_cases proceed : continues first = true
    · rw [fields, ite_eq_left proceed]
      by_cases same : field = first
      · subst field
        rw [fields_outside _ _ _ _ _ _ _ _ (Or.inl (by omega))]
        by_cases chosen : selected first = true <;> simp [chosen, store]
      · rw [ih _ _ (by omega) (by omega)]
        by_cases chosen : selected first = true
        · simp [chosen, store, same]
        · simp [chosen]
    · simp [fields, proceed, stop first field atOrAfter proceed]

private theorem mask_select (links field : Nat) :
    ((links &&& (1 <<< field)) != 0) = links.testBit field := by
  rw [Nat.one_shiftLeft]
  have bit : links &&& 2 ^ field = if links.testBit field then 2 ^ field else 0 := by
    apply Nat.eq_of_testBit_eq
    intro i
    by_cases same : field = i
    · subst i
      cases selected : links.testBit field <;> simp [selected, Nat.testBit_two_pow_self]
    · rw [Nat.testBit_and, Nat.testBit_two_pow_of_ne same]
      split <;> simp [Nat.testBit_two_pow_of_ne same]
  rw [bit]
  cases links.testBit field <;> simp

private theorem mask_stops (links i j : Nat) (ordered : i ≤ j)
    (zero : ((links >>> i) != 0) ≠ true) :
    ((links &&& (1 <<< j)) != 0) = false := by
  rw [mask_select]
  have shifted : links >>> i = 0 := by simpa using zero
  have bit := Nat.testBit_shiftRight (i := i) (j := j - i) links
  rw [shifted, Nat.add_sub_of_le ordered] at bit
  simpa using bit.symm

private theorem call_mask {row : Row} (isCall : row.op = 4) : mask row = 4 := by
  simp [mask, isCall]

theorem mask_limit (row : Row) : mask row < 2 ^ 7 := by
  unfold mask
  repeat' first | split | decide

theorem mask_loop_stops (row : Row) : mask row >>> 7 = 0 :=
  Nat.shiftRight_eq_zero _ _ (mask_limit row)

theorem mask_u32 (row : Row) (field : Nat) (fits : field < 32) :
    let saved := UInt32.ofNat (mask row)
    let shift := UInt32.ofNat field
    (saved >>> shift).toNat = mask row >>> field ∧
      (saved &&& ((1 : UInt32) <<< shift)).toNat = mask row &&& (1 <<< field) := by
  have maskFits : mask row < UInt32.size := Nat.lt_trans (mask_limit row) (by decide)
  have fieldFits : field < UInt32.size := Nat.lt_trans fits (by decide)
  have bitFits : (1 : Nat) <<< field < 2 ^ 32 := by
    rw [Nat.one_shiftLeft]
    exact Nat.pow_lt_pow_right (by decide) fits
  simp only [UInt32.toNat_shiftRight, UInt32.toNat_and, UInt32.toNat_shiftLeft,
    UInt32.toNat_ofNat_of_lt' maskFits, UInt32.toNat_ofNat_of_lt' fieldFits,
    Nat.mod_eq_of_lt fits, show (1 : UInt32).toNat = 1 from rfl, Nat.mod_eq_of_lt bitFits, and_self]

private def masked (relocation : Nat → Nat) (links : Nat) (mem : Memory) (base : Nat) : Memory :=
  fields relocation base (fun i => (links >>> i) != 0) (fun i => (links &&& (1 <<< i)) != 0) 6 1 mem

private theorem masked_field (p : Plan) (mem : Memory) (base field : Nat)
    (present : 1 ≤ field ∧ field ≤ 6) :
    masked (relocate p) (mask (readRow mem base)) mem base (base + field) =
      fixField p (readRow mem base) field (mem (base + field)) := by
  unfold masked
  rw [fields_inside _ _ _ _ (mask_stops _) _ _ _ _ present.1 (by omega), mask_select]
  rfl

private theorem masked_op (relocation : Nat → Nat) (mem : Memory) (base links : Nat) :
    masked relocation links mem base (base + 0) = mem (base + 0) :=
  fields_outside _ _ _ _ _ _ _ _ (Or.inl (by omega))

private def maskRow (p : Plan) (row : Row) : Row :=
  ⟨row.op, fixField p row 1 row.left, fixField p row 2 row.right, fixField p row 3 row.f3,
    fixField p row 4 row.f4, fixField p row 5 row.f5, fixField p row 6 row.ty⟩

private theorem masked_reads (p : Plan) (mem : Memory) (base : Nat) :
    readRow (masked (relocate p) (mask (readRow mem base)) mem base) base = maskRow p (readRow mem base) := by
  have w1 := masked_field p mem base 1 (by decide)
  have w2 := masked_field p mem base 2 (by decide)
  have w3 := masked_field p mem base 3 (by decide)
  have w4 := masked_field p mem base 4 (by decide)
  have w5 := masked_field p mem base 5 (by decide)
  have w6 := masked_field p mem base 6 (by decide)
  change _ = maskRow p (readRow mem base)
  simp only [readRow] at w1 w2 w3 w4 w5 w6 ⊢
  rw [masked_op, w1, w2, w3, w4, w5, w6]
  rfl

/-- A relocated low-half address still fits 31 bits. Thus restoring the
tag with bitwise OR agrees with adding the high bit. -/
theorem tagged_value (p : Plan) (word : Nat) :
    2 ^ 31 ||| relocate p (word &&& (2 ^ 31 - 1)) =
      2 ^ 31 + relocate p (word % 2 ^ 31) := by
  rw [Nat.and_two_pow_sub_one_eq_mod]
  have below : relocate p (word % 2 ^ 31) < 2 ^ 31 :=
    Nat.lt_of_le_of_lt (relocate_le p _) (Nat.mod_lt _ (by decide))
  simpa only [Nat.mul_one] using (Nat.two_pow_add_eq_or_of_lt below 1).symm

theorem tagged_value_u32 (p : Plan) (word : UInt32) :
    ((2147483648 : UInt32) |||
      UInt32.ofNat (relocate p (word &&& (2147483647 : UInt32)).toNat)).toNat =
      2 ^ 31 + relocate p (word.toNat % 2 ^ 31) := by
  have low : (word &&& (2147483647 : UInt32)).toNat = word.toNat &&& (2 ^ 31 - 1) := by
    rw [UInt32.toNat_and]
    rfl
  have below : relocate p (word &&& (2147483647 : UInt32)).toNat < UInt32.size := by
    rw [low, Nat.and_two_pow_sub_one_eq_mod]
    have bound := Nat.lt_of_le_of_lt (relocate_le p (word.toNat % 2 ^ 31))
      (Nat.mod_lt word.toNat (by decide : 0 < 2 ^ 31))
    exact Nat.lt_trans bound (by decide)
  rw [UInt32.toNat_or, UInt32.toNat_ofNat_of_lt' below, low]
  exact tagged_value p word.toNat

/-- An OP_CALL never selects field 5 in the saved mask. Its hint is
therefore read unchanged before the separate tagged write. -/
theorem call_mask_fifth {row : Row} (isCall : row.op = 4) :
    (mask row).testBit 5 = false := by rw [call_mask isCall]; decide

def rewriteRow (relocation : Nat → Nat) (mem : Memory) (base : Nat) : Memory :=
  let saved := readRow mem base
  let next := masked relocation (mask saved) mem base
  let hint := next (base + 5)
  if saved.op = 4 ∧ 2 ^ 31 ≤ hint then
    store next (base + 5) (2 ^ 31 ||| relocation (hint &&& (2 ^ 31 - 1)))
  else next

theorem rewriteRow_reads (p : Plan) (mem : Memory) (base : Nat) :
    readRow (rewriteRow (relocate p) mem base) base = fixRow p (readRow mem base) := by
  let row := readRow mem base
  let next := masked (relocate p) (mask row) mem base
  have maskedRow : readRow next base = maskRow p row := masked_reads p mem base
  have hint : next (base + 5) = fixField p row 5 row.f5 := congrArg Row.f5 maskedRow
  change readRow (if row.op = 4 ∧ 2 ^ 31 ≤ next (base + 5) then
      store next (base + 5) (2 ^ 31 ||| relocate p (next (base + 5) &&& (2 ^ 31 - 1)))
    else next) base = fixRow p row
  by_cases call : row.op = 4
  · have unchanged : next (base + 5) = row.f5 := by simpa [fixField, call_mask_fifth call] using hint
    rw [unchanged]
    by_cases tagged : 2 ^ 31 ≤ row.f5
    · have hasTag : row.op = 4 ∧ 2 ^ 31 ≤ row.f5 := ⟨call, tagged⟩
      rw [ite_eq_left hasTag, store_five, maskedRow, tagged_value]
      simp only [maskRow, fixRow, ite_eq_left hasTag]
    · rw [ite_eq_right (fun h => tagged h.2), maskedRow]
      simp only [maskRow, fixRow, ite_eq_right (fun h : row.op = 4 ∧ 2 ^ 31 ≤ row.f5 => tagged h.2)]
  · rw [ite_eq_right (fun h => call h.1), maskedRow]
    simp only [maskRow, fixRow, ite_eq_right (fun h : row.op = 4 ∧ 2 ^ 31 ≤ row.f5 => call h.1)]

theorem rewriteRow_outside (relocation : Nat → Nat) (mem : Memory) (base word : Nat)
    (outside : word < base ∨ base + 7 ≤ word) : rewriteRow relocation mem base word = mem word := by
  have outsideFields : word < base + 1 ∨ base + 1 + 6 ≤ word := by omega
  have different : word ≠ base + 5 := by omega
  unfold rewriteRow
  split <;> simp only [store, different, ↓reduceIte, masked,
    fields_outside _ _ _ _ _ _ _ _ outsideFields]

theorem rewriteRow_unmasked (p : Plan) (mem : Memory) (base field : Nat) (valid : field < 7)
    (clear : (mask (readRow mem base)).testBit field = false)
    (noHintWrite : field ≠ 5 ∨ ¬((readRow mem base).op = 4 ∧ 2 ^ 31 ≤ (readRow mem base).f5)) :
    rewriteRow (relocate p) mem base (base + field) = mem (base + field) := by
  rw [← rowWord_read (rewriteRow (relocate p) mem base) valid, rewriteRow_reads,
    ← rowWord_read mem valid]
  have cases : field = 0 ∨ field = 1 ∨ field = 2 ∨ field = 3 ∨ field = 4 ∨ field = 5 ∨ field = 6 := by omega
  rcases cases with rfl | rfl | rfl | rfl | rfl | rfl | rfl
  · rfl
  · simp [rowWord, fixRow, fixField, clear]
  · simp [rowWord, fixRow, fixField, clear]
  · simp [rowWord, fixRow, fixField, clear]
  · simp [rowWord, fixRow, fixField, clear]
  · have untouched := noHintWrite.resolve_left (by simp)
    simp [rowWord, fixRow, fixField, clear, untouched]
  · simp [rowWord, fixRow, fixField, clear]

theorem rewriteRow_debug_kind (p : Plan) (mem : Memory) (base : Nat)
    (debug : (readRow mem base).op = 16) :
    rewriteRow (relocate p) mem base (base + 1) = mem (base + 1) := by
  apply rewriteRow_unmasked p mem base 1 (by decide) _ (Or.inl (by decide))
  simp only [mask, debug, beq_self_eq_true, ↓reduceIte]
  repeat' first | split | decide

theorem rewriteRow_untagged_hint (p : Plan) (mem : Memory) (base : Nat)
    (call : (readRow mem base).op = 4) (untagged : (readRow mem base).f5 < 2 ^ 31) :
    rewriteRow (relocate p) mem base (base + 5) = mem (base + 5) :=
  rewriteRow_unmasked p mem base 5 (by decide) (call_mask_fifth call)
    (Or.inr (fun tagged => (Nat.not_le_of_lt untagged) tagged.2))

def rewriteHeader (relocation : Nat → Nat) (mem : Memory) : Memory :=
  fields relocation 0 (fun _ => true) (fun _ => true) 5 1 mem

theorem rewriteHeader_outside (relocation : Nat → Nat) (mem : Memory) (word : Nat) (suffix : 6 ≤ word) :
    rewriteHeader relocation mem word = mem word :=
  fields_outside _ _ _ _ _ _ _ _ (Or.inr suffix)

theorem rewriteHeader_reads (p : Plan) (mem : Memory) :
    readRow (rewriteHeader (relocate p) mem) 0 = fixHeader p (readRow mem 0) := by
  have field (i : Nat) (active : 1 ≤ i ∧ i ≤ 5) :
      rewriteHeader (relocate p) mem (0 + i) = relocate p (mem (0 + i)) := by
    simpa only [rewriteHeader, ↓reduceIte] using
      fields_inside (relocate p) 0 (fun _ => true) (fun _ => true) (by simp) 5 1 mem i active.1 (by omega)
  have op : rewriteHeader (relocate p) mem 0 = mem 0 :=
    fields_outside _ _ _ _ _ _ _ _ (Or.inl (by decide))
  simp only [readRow, field 1 (by decide), field 2 (by decide), field 3 (by decide),
    field 4 (by decide), field 5 (by decide), Nat.zero_add, op,
    rewriteHeader_outside (relocate p) mem 6 (by decide), fixHeader]

/-- The body cursor advances by one seven-word row at a time. -/
def rewriteRows (relocation : Nat → Nat) : Nat → Nat → Memory → Memory
  | 0, _, mem => mem
  | count + 1, base, mem =>
    rewriteRows relocation count (base + 1) (rewriteRow relocation mem (address base))

theorem rewriteRows_outside (relocation : Nat → Nat) (count base : Nat) (mem : Memory)
    (word : Nat) (outside : word < address base ∨ address (base + count) ≤ word) :
    rewriteRows relocation count base mem word = mem word := by
  induction count generalizing base mem with
  | zero => rfl
  | succ count ih =>
    have tail : word < address (base + 1) ∨ address (base + 1 + count) ≤ word := by
      unfold address at *
      omega
    have head : word < address base ∨ address base + 7 ≤ word := by
      unfold address at *
      omega
    rw [rewriteRows, ih _ _ tail, rewriteRow_outside _ _ _ _ head]

theorem rewriteRows_read (p : Plan) (count base : Nat) (mem : Memory) {i : Nat} (inside : i < count) :
    readRow (rewriteRows (relocate p) count base mem) (address (base + i)) =
      fixRow p (readRow mem (address (base + i))) := by
  induction count generalizing base mem i with
  | zero => omega
  | succ count ih =>
    cases i with
    | zero =>
      rw [Nat.add_zero, rewriteRows, ← rewriteRow_reads]
      apply row_congr
      intro field fits
      apply rewriteRows_outside
      left
      unfold address
      omega
    | succ i =>
      have order : base + (i + 1) = base + 1 + i := by omega
      rw [rewriteRows, order, ih _ _ (by omega)]
      congr 1
      apply row_congr
      intro field _
      apply rewriteRow_outside
      right
      unfold address
      omega

def rewriteTape (relocation : Nat → Nat) (count : Nat) (mem : Memory) : Memory :=
  rewriteRows relocation count 0 (rewriteHeader relocation mem)

theorem rewriteTape_outside (relocation : Nat → Nat) (count : Nat) (mem : Memory)
    (word : Nat) (after : address count ≤ word) : rewriteTape relocation count mem word = mem word := by
  rw [rewriteTape, rewriteRows_outside _ _ _ _ _ (Or.inr (by simpa using after))]
  apply rewriteHeader_outside
  unfold address at after
  omega

theorem body_cursor_fits {i count field : Nat} (inside : i < count) (valid : field < 7)
    (endFits : address count < 2 ^ 32) :
    address i + field < address count ∧ address i + 7 ≤ address count ∧
      address i + field < 2 ^ 32 ∧ address i + 7 < 2 ^ 32 := by
  unfold address at *
  omega

/-- Relocation can be supplied by the stored offsets. Agreement for each
lookup suffices for the sequential stores to refine the plan's fixup. -/
theorem rewriteTape_correct {p : Plan} {header : Row} {mem : Memory} (relocation : Nat → Nat)
    (lookup : ∀ word, relocation word = relocate p word)
    (headerRead : readRow mem 0 = header) (source : RowsAt mem 0 (p.map Piece.out)) :
    let out := rewriteTape relocation p.length mem
    readRow out 0 = fixHeader p header ∧ readRows out 0 p.length = compact p := by
  have equal : relocation = relocate p := funext lookup
  subst relocation
  constructor
  · change readRow (rewriteRows (relocate p) p.length 0 (rewriteHeader (relocate p) mem)) 0 =
      fixHeader p header
    rw [← headerRead, ← rewriteHeader_reads]
    apply row_congr
    intro field within
    apply rewriteRows_outside
    exact Or.inl (by simpa [address] using within)
  · apply List.ext_getElem
    · simp [rewriteTape, readRows, compact]
    · intro i leftBound rightBound
      have inside : i < p.length := by simpa [compact] using rightBound
      have old := source i (p[i]'inside).out (by simp [inside])
      have stable : readRow (rewriteHeader (relocate p) mem) (address (0 + i)) =
          readRow mem (address (0 + i)) := by
        apply row_congr
        intro field _
        apply rewriteHeader_outside
        unfold address
        omega
      simp only [rewriteTape, readRows, compact, List.getElem_map, List.getElem_range,
        Function.comp_apply, rewriteRows_read p _ _ _ inside, stable, old]

theorem rewriteTape_correct_lookup {p : Plan} {header : Row} {mem : Memory}
    (lookup : Nat → Option Nat) (reads : ∀ word, lookup word = some (relocate p word))
    (headerRead : readRow mem 0 = header) (source : RowsAt mem 0 (p.map Piece.out)) :
    let out := rewriteTape (fun word => (lookup word).getD word) p.length mem
    readRow out 0 = fixHeader p header ∧ readRows out 0 p.length = compact p :=
  rewriteTape_correct _ (fun word => by rw [reads]; rfl) headerRead source

end Dewdrop.TapeFixup
