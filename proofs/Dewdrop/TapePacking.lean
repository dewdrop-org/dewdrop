import Std

/-!
The generic retained-row path in `runtime/driver/tape.dew`. The model treats a
byte read as fetching its corresponding natural number. The decoder models
the generic tag and field reads, including wide-tag escape dispatch. The
optimized short-row loads implement the same field layout and are outside the
model, along with special rows, cache headers, and raw memory operations.
-/

namespace Dewdrop.TapePacking

/-- The canonical 2-bit field kind selected by `tape_field_kind`. -/
def fieldKind (word : UInt32) : Nat :=
  if word.toNat = 0 then 0 else if word.toNat ≤ 255 then 1 else if word.toNat ≤ 65535 then 2 else 3

def fieldWidth (kind : Nat) : Nat := if kind = 3 then 4 else kind

private theorem fieldKind_lt (word : UInt32) : fieldKind word < 4 := by
  unfold fieldKind
  split
  · decide
  · split
    · decide
    · split <;> decide

private theorem fieldWidth_fits (word : UInt32) : word.toNat < 256 ^ fieldWidth (fieldKind word) := by
  have wordFits := UInt32.toNat_lt_size word
  change word.toNat < 4294967296 at wordFits
  unfold fieldKind
  split
  · simp [fieldWidth, *]
  · split
    · simp [fieldWidth]; omega
    · split <;> simp [fieldWidth] <;> omega

/-- The little-endian bytes written by the one-, two-, or four-byte stores. -/
def storeBytes : Nat → Nat → List Nat
  | 0, _ => []
  | width + 1, word => word % 256 :: storeBytes width (word / 256)

def loadBytes : Nat → List Nat → Option (Nat × List Nat)
  | 0, bytes => some (0, bytes)
  | _ + 1, [] => none
  | width + 1, low :: bytes => do
    let (high, rest) ← loadBytes width bytes
    pure (low + 256 * high, rest)

theorem loadBytes_storeBytes (width word : Nat) (suffix : List Nat)
    (fits : word < 256 ^ width) :
    loadBytes width (storeBytes width word ++ suffix) = some (word, suffix) := by
  induction width generalizing word with
  | zero =>
    have zero : word = 0 := by simpa using fits
    subst word
    rfl
  | succ width ih =>
    have highFits := (Nat.div_lt_iff_lt_mul (by decide : 0 < 256)).mpr
      (show word < 256 ^ width * 256 by simpa only [Nat.pow_succ] using fits)
    simp only [storeBytes, List.cons_append, loadBytes, ih (word / 256) highFits]
    change some (word % 256 + 256 * (word / 256), suffix) = some (word, suffix)
    rw [Nat.mod_add_div]

/-- Each field contributes two low-to-high bits to the row tag, and its little-
    endian bytes appear in the same order as the fields. -/
def packFields : List UInt32 → Nat × List Nat
  | [] => (0, [])
  | word :: words =>
    let (tag, bytes) := packFields words
    let kind := fieldKind word
    (kind + 4 * tag, storeBytes (fieldWidth kind) word.toNat ++ bytes)

def unpackFields : Nat → Nat → List Nat → Option (List UInt32 × List Nat)
  | 0, _, bytes => some ([], bytes)
  | count + 1, tag, bytes => do
    let (word, remaining) ← loadBytes (fieldWidth (tag % 4)) bytes
    let (words, suffix) ← unpackFields count (tag / 4) remaining
    pure (UInt32.ofNat word :: words, suffix)

theorem unpackFields_packFields (words : List UInt32) (suffix : List Nat) :
    unpackFields words.length (packFields words).1 ((packFields words).2 ++ suffix) =
      some (words, suffix) := by
  induction words with
  | nil => rfl
  | cons word words ih =>
    have kindFits := fieldKind_lt word
    have low : (fieldKind word + 4 * (packFields words).1) % 4 = fieldKind word := by omega
    have high : (fieldKind word + 4 * (packFields words).1) / 4 = (packFields words).1 := by omega
    simp only [packFields, List.length_cons, unpackFields, low, high, List.append_assoc,
      loadBytes_storeBytes _ _ _ (fieldWidth_fits word)]
    change (do
      let (tail, rest) ← unpackFields words.length (packFields words).1 ((packFields words).2 ++ suffix)
      pure (UInt32.ofNat word.toNat :: tail, rest)) = some (word :: words, suffix)
    rw [ih]
    change some (UInt32.ofNat word.toNat :: words, suffix) = some (word :: words, suffix)
    rw [UInt32.ofNat_toNat]

private theorem packFields_tag_fits (words : List UInt32) : (packFields words).1 < 4 ^ words.length := by
  induction words with
  | nil => decide
  | cons word words ih =>
    have kindFits := fieldKind_lt word
    simp only [packFields, List.length_cons, Nat.pow_succ]
    omega

def compactTag (tag : Nat) : Nat := (tag ^^^ 4096) + 4

def shortTag (tag : Nat) : Prop :=
  compactTag tag < 128 ∧ (compactTag tag % 4 ≠ 3 ∨ compactTag tag < 7)

instance (tag : Nat) : Decidable (shortTag tag) := by unfold shortTag; infer_instance

def deltaPrefix (firstRow : Bool) (byte : Nat) : Prop :=
  firstRow = false ∧ 128 ≤ byte ∧ byte % 4 = 3

instance (firstRow : Bool) (byte : Nat) : Decidable (deltaPrefix firstRow byte) := by
  unfold deltaPrefix
  infer_instance

/-- The `255` prefix protects a four-byte opcode width from delta dispatch. -/
def encodeGenericTag (firstRow : Bool) (tag : Nat) : List Nat :=
  if shortTag tag then [compactTag tag]
  else
    let longTag := [tag % 128 + 128, tag / 128]
    if firstRow = false ∧ tag % 4 = 3 then 255 :: longTag else longTag

private def decodeLongTag (low : Nat) (bytes : List Nat) : Option (Nat × List Nat) :=
  match bytes with
  | high :: rest => if high < 128 then some (low % 128 + high * 128, rest) else none
  | [] => none

/-- Dispatch and decode the generic tags. A run marker has a high byte of 128
    and is outside this branch. A real delta opcode has a different decoder. -/
def decodeGenericTag (firstRow : Bool) (bytes : List Nat) : Option (Nat × List Nat) :=
  match bytes with
  | [] => none
  | low :: rest =>
    if deltaPrefix firstRow low then
      if low = 255 then
        match rest with
        | low :: rest => if 128 ≤ low ∧ low % 4 = 3 then decodeLongTag low rest else none
        | [] => none
      else none
    else if 128 ≤ low then decodeLongTag low rest
    else if 4 ≤ low ∧ (low % 4 ≠ 3 ∨ low < 7) then some ((low - 4) ^^^ 4096, rest)
    else none

/-- The compact, long, and escaped long width tags recover all fourteen bits
    and consume precisely the emitted tag bytes. -/
theorem decodeGenericTag_encodeGenericTag (firstRow : Bool) (tag : Nat) (suffix : List Nat)
    (fits : tag < 16384) :
    decodeGenericTag firstRow (encodeGenericTag firstRow tag ++ suffix) = some (tag, suffix) := by
  by_cases short : shortTag tag
  · have low := short.1
    have min : 4 ≤ compactTag tag := by unfold compactTag; omega
    have original : (compactTag tag - 4) ^^^ 4096 = tag := by
      simp [compactTag, Nat.xor_assoc]
    simp [encodeGenericTag, short, decodeGenericTag, deltaPrefix, Nat.not_le_of_gt low,
      min, short.2, original]
  · have hi : tag / 128 < 128 := by omega
    have lo : 128 ≤ tag % 128 + 128 := by omega
    have kind : (tag % 128 + 128) % 4 = tag % 4 := by omega
    by_cases escaped : firstRow = false ∧ tag % 4 = 3
    · obtain ⟨rfl, wide⟩ := escaped
      simp [encodeGenericTag, short, wide, decodeGenericTag, deltaPrefix, lo, kind, decodeLongTag, hi]
      omega
    · have dispatch : ¬ deltaPrefix firstRow (tag % 128 + 128) :=
        fun h => escaped ⟨h.1, kind.symm.trans h.2.2⟩
      simp [encodeGenericTag, short, escaped, decodeGenericTag, dispatch, lo, decodeLongTag, hi]
      omega

/-- A seven-word row which takes the generic path round-trips, with its next
    unread byte at the original suffix. This includes a zero-width field and
    each one-, two-, or four-byte field, even at their width thresholds. -/
theorem genericRow_roundTrip (firstRow : Bool) (words : List UInt32) (suffix : List Nat)
    (seven : words.length = 7) :
    (do
      let (tag, bytes) ← decodeGenericTag firstRow
        (encodeGenericTag firstRow (packFields words).1 ++ (packFields words).2 ++ suffix)
      unpackFields 7 tag bytes) = some (words, suffix) := by
  have fits := packFields_tag_fits words
  rw [seven] at fits
  rw [List.append_assoc, decodeGenericTag_encodeGenericTag _ _ _ fits]
  change unpackFields 7 (packFields words).1 ((packFields words).2 ++ suffix) = some (words, suffix)
  simpa only [seven] using unpackFields_packFields words suffix

/-- The zero, byte, half-word, and full-word boundaries give the expected wire bytes. -/
theorem genericField_width_edges :
    packFields [0, 1, 255, 256, 65535, 65536, 4294967295] =
      (16020, [1, 255, 0, 1, 255, 255, 0, 0, 1, 0, 255, 255, 255, 255]) := by
  decide

/-- On the first row the maximum tag needs two bytes. After the first row it
    needs a `255` escape, even when the long tag's low byte is itself `255`. -/
theorem genericTag_escape_edges :
    encodeGenericTag true 16383 = [255, 127] ∧
      encodeGenericTag false 16383 = [255, 255, 127] ∧
      decodeGenericTag false [255, 255, 127, 128, 128, 255] = some (16383, [128, 128, 255]) := by
  decide

end Dewdrop.TapePacking
