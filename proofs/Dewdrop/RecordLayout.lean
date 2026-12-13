import Std

/-! The checked scalar-word branch of `field_layout` and its callers in
`self_host/10_frontend/records.dew`. Inputs are the fields selected by collection and
classified by resolution, including each already laid-out child's word count.
The model does not perform type resolution or verify the legality of recursive
backedges. Native repr/padding and fixed inline array layouts are separate. -/
namespace Dewdrop.RecordLayout

abbrev Word := BitVec 32

def targetScalar (flags ty : Word) : Word :=
  if flags &&& 3#32 = 0 then
    if ty = 14 then 18 else if ty = 15 then 19 else ty
  else ty

def arrayReference (ty : Nat) : Bool :=
  decide (129 ≤ ty ∧ ty ≤ 134) || decide (96 < ty ∧ ty ≤ 109)

def functionPointer (ty : Nat) : Bool := decide (0x60000000 ≤ ty ∧ ty < 0x80000000)

def wide (ty : Word) : Bool :=
  let n := ty.toNat
  ([3, 4, 9, 14, 15] : List Nat).contains n || arrayReference n || functionPointer n

def scalarWidth (ty : Word) : Nat := if wide ty then 2 else 1

theorem pointer_widths (flags : Word) :
    scalarWidth (targetScalar flags 14) = (if flags &&& 3#32 = 0 then 1 else 2) ∧
      scalarWidth (targetScalar flags 15) = (if flags &&& 3#32 = 0 then 1 else 2) := by
  unfold targetScalar
  by_cases wasm32 : flags &&& 3#32 = 0
  · simp only [wasm32, ite_true]
    decide
  · simp only [wasm32, ite_false]
    decide

theorem scalar_width_range (ty : Word) : scalarWidth ty = 1 ∨ scalarWidth ty = 2 := by
  unfold scalarWidth
  split <;> simp

/-- The classification produced by the field type branches. A scalar code is
the effective code, while Field.ty retains the resolved code before repr_type.
For a flattened nominal child, snapshots records child +16. For a tuple it
is false. A validated recursive backedge occupies one snapshot handle word. -/
inductive Representation where
  | scalar (effective : Word)
  | flattened (words : Nat) (snapshots : Bool := false)
  | boxed
  deriving DecidableEq, Repr

def Representation.width : Representation → Nat
  | .scalar effective => scalarWidth effective
  | .flattened words _ => words
  | .boxed => 1

def Representation.boxedSlot : Representation → Bool
  | .boxed => true
  | _ => false

def Representation.hasSnapshots : Representation → Bool
  | .flattened _ snapshots => snapshots
  | .boxed => true
  | .scalar _ => false

structure Field where
  ty : Word
  repr : Representation
  deriving DecidableEq, Repr

def Field.width (field : Field) : Nat := field.repr.width

/-- The per-field layout writes the resolved type code to +2 and the slot
offset, with the optional recursive-box bit, to +3. Width is separate. -/
def packSlot (offset : Nat) (boxed : Bool) : Word :=
  if boxed then BitVec.ofNat 32 offset ||| 512#32 else BitVec.ofNat 32 offset

def slotOffset (slot : Word) : Nat := (slot &&& 511#32).toNat

def slotBoxed (slot : Word) : Bool := (slot &&& 512#32) != 0

private theorem slot_toNat {offset : Nat} (fits : offset < 512) (boxed : Bool) :
    (packSlot offset boxed).toNat = offset + (if boxed then 512 else 0) := by
  have word : (BitVec.ofNat 32 offset).toNat = offset := Nat.mod_eq_of_lt (by omega)
  cases boxed
  · simp [packSlot, word]
  · simp only [packSlot, ite_true, BitVec.toNat_or, word]
    change offset ||| 512 = offset + 512
    rw [Nat.or_comm, show 512 = 1 <<< 9 from rfl, ← Nat.shiftLeft_add_eq_or_of_lt fits]
    omega

private theorem mask9 (word : Word) : (word &&& 511#32).toNat = word.toNat % 512 := by
  rw [BitVec.toNat_and]
  exact Nat.and_two_pow_sub_one_eq_mod word.toNat 9

private theorem maskBox (word : Word) : (word &&& 512#32).toNat = 512 * (word.toNat / 512 % 2) := by
  rw [BitVec.toNat_and]
  change word.toNat &&& 512 = 512 * (word.toNat / 512 % 2)
  have low := Nat.and_mod_two_pow (a := word.toNat) (b := 512) (n := 9)
  have high := Nat.and_div_two_pow (a := word.toNat) (b := 512) (n := 9)
  change (word.toNat &&& 512) % 512 = word.toNat % 512 &&& 0 at low
  rw [Nat.and_zero] at low
  change (word.toNat &&& 512) / 512 = word.toNat / 512 &&& 1 at high
  rw [Nat.and_two_pow_sub_one_eq_mod (n := 1) (x := word.toNat / 512)] at high
  omega

theorem decode_slot {offset : Nat} (fits : offset < 512) (boxed : Bool) :
    slotOffset (packSlot offset boxed) = offset ∧ slotBoxed (packSlot offset boxed) = boxed := by
  constructor
  · rw [slotOffset, mask9, slot_toNat fits]
    cases boxed <;> simp <;> omega
  · have masked : (packSlot offset boxed &&& 512#32) = (if boxed then 512#32 else 0) := by
      apply BitVec.eq_of_toNat_eq
      rw [maskBox, slot_toNat fits]
      cases boxed
      · change 512 * ((offset + 0) / 512 % 2) = 0
        omega
      · change 512 * ((offset + 512) / 512 % 2) = 512
        omega
    unfold slotBoxed
    rw [masked]
    cases boxed <;> decide

/-- Payload consumed by the tape's region-copy instruction, matching
append_region. Its two offsets and word count each have nine bits. -/
def packRegion (destination source count : Nat) : Word :=
  BitVec.ofNat 32 destination ||| (BitVec.ofNat 32 source <<< (9 : Nat)) |||
    (BitVec.ofNat 32 count <<< (18 : Nat))

def regionSource (region : Word) : Nat := slotOffset (region >>> (9 : Nat))

def regionCount (region : Word) : Nat := (region >>> (18 : Nat)).toNat

private theorem region_toNat {destination source count : Nat}
    (destFits : destination < 512) (sourceFits : source < 512) (countFits : count < 512) :
    (packRegion destination source count).toNat = destination + source * 512 + count * 262144 := by
  have destWord : (BitVec.ofNat 32 destination).toNat = destination :=
    Nat.mod_eq_of_lt (by omega)
  have fromWord : ((BitVec.ofNat 32 source) <<< (9 : Nat)).toNat = source <<< 9 := by
    rw [BitVec.toNat_shiftLeft, show (BitVec.ofNat 32 source).toNat = source from
      Nat.mod_eq_of_lt (by omega), Nat.mod_eq_of_lt (by rw [Nat.shiftLeft_eq]; omega)]
  have widthWord : ((BitVec.ofNat 32 count) <<< (18 : Nat)).toNat = count <<< 18 := by
    rw [BitVec.toNat_shiftLeft, show (BitVec.ofNat 32 count).toNat = count from
      Nat.mod_eq_of_lt (by omega), Nat.mod_eq_of_lt (by rw [Nat.shiftLeft_eq]; omega)]
  have lowerFits : (source <<< 9) + destination < 2^18 := by rw [Nat.shiftLeft_eq]; omega
  simp only [packRegion, BitVec.toNat_or, destWord, fromWord, widthWord]
  rw [Nat.or_comm destination, ← Nat.shiftLeft_add_eq_or_of_lt destFits,
    Nat.or_comm ((source <<< 9) + destination), ← Nat.shiftLeft_add_eq_or_of_lt lowerFits]
  simp only [Nat.shiftLeft_eq]
  omega

theorem decode_region {destination source count : Nat}
    (destFits : destination < 512) (sourceFits : source < 512) (countFits : count < 512) :
    let packed := packRegion destination source count
    slotOffset packed = destination ∧ regionSource packed = source ∧ regionCount packed = count := by
  have bits := region_toNat destFits sourceFits countFits
  simp only [slotOffset, regionSource, regionCount, mask9, BitVec.toNat_ushiftRight,
    Nat.shiftRight_eq_div_pow, bits]
  omega

structure Entry where
  field : Field
  offset : Nat
  deriving DecidableEq, Repr

def Entry.finish (entry : Entry) : Nat := entry.offset + entry.field.width

def Entry.slot (entry : Entry) : Word := packSlot entry.offset entry.field.repr.boxedSlot

def Entry.occupies (entry : Entry) (word : Nat) : Prop := entry.offset ≤ word ∧ word < entry.finish

structure Layout where
  entries : List Entry
  words : Nat
  deriving DecidableEq, Repr

def widthSum : List Field → Nat
  | [] => 0
  | field :: fields => field.width + widthSum fields

/-- This is the ordinary-layout cursor loop, starting at zero for structs.
An initial offset of one reserves the checked enum variant tag word. -/
def layoutFrom (start : Nat) : List Field → Option Layout
  | [] => some ⟨[], start⟩
  | field :: fields => do
    let next := start + field.width
    if next > 256 then none
    else
      let rest ← layoutFrom next fields
      pure ⟨⟨field, start⟩ :: rest.entries, rest.words⟩

def layout (fields : List Field) : Option Layout := layoutFrom 0 fields

/-- Collection rejects the 257th selected declaration even when its width
is zero. After collection the independent cursor check bounds the words. -/
def checkedRecord (fields : List Field) : Option Layout :=
  if fields.length ≤ 256 then layout fields else none

/-- Every cursor/width pair from an already checked record or child has this
bound, so the production U32 addition is exact even on the rejection branch. -/
theorem wordStep_exact {cursor width : Nat} (atMost : cursor ≤ 256) (childFits : width ≤ 256) :
    let next := BitVec.ofNat 32 cursor + BitVec.ofNat 32 width
    next.toNat = cursor + width ∧ (256#32 < next ↔ 256 < cursor + width) := by
  have natNext : (BitVec.ofNat 32 cursor + BitVec.ofNat 32 width).toNat = cursor + width := by
    simp only [BitVec.toNat_add, BitVec.toNat_ofNat]
    rw [Nat.mod_eq_of_lt (by omega : cursor < 2^32),
      Nat.mod_eq_of_lt (by omega : width < 2^32),
      Nat.mod_eq_of_lt (by omega : cursor + width < 2^32)]
  exact ⟨natNext, by rw [BitVec.lt_def, natNext]; rfl⟩

theorem accepts_exact {start : Nat} (startFits : start ≤ 256) (fields : List Field) :
    (layoutFrom start fields).isSome = true ↔ start + widthSum fields ≤ 256 := by
  induction fields generalizing start with
  | nil => simp [layoutFrom, widthSum, startFits]
  | cons field fields ih =>
    by_cases rejected : 256 < start + field.width
    · have bad : ¬ (start + (field.width + widthSum fields) ≤ 256) := by omega
      simp [layoutFrom, widthSum, rejected, bad]
    · have room : start + field.width ≤ 256 := by omega
      simp only [layoutFrom, rejected, ↓reduceIte, widthSum]
      cases rest : layoutFrom (start + field.width) fields with
      | none =>
        have bad : ¬ (start + field.width + widthSum fields ≤ 256) := by
          have iff := ih room
          simp [rest] at iff
          omega
        simpa [rest, ← Nat.add_assoc] using bad
      | some value =>
        have good := (ih room).mp (by simp [rest])
        simpa [rest, ← Nat.add_assoc] using good

theorem checkedRecord_accepts (fields : List Field) :
    (checkedRecord fields).isSome = true ↔ fields.length ≤ 256 ∧ widthSum fields ≤ 256 := by
  by_cases fits : fields.length ≤ 256
  · simpa [checkedRecord, fits, layout] using accepts_exact (Nat.zero_le 256) fields
  · simp [checkedRecord, fits]

/-- Field order, exact final word count, and ordered disjoint intervals for
every successful pass. Empty flattened fields may share an offset and
occupy no words. -/
theorem layout_bounds {start : Nat} {fields : List Field} {result : Layout}
    (startFits : start ≤ 256) (success : layoutFrom start fields = some result) :
    result.words = start + widthSum fields ∧ result.words ≤ 256 ∧
      result.entries.map Entry.field = fields ∧
      (∀ entry ∈ result.entries, start ≤ entry.offset ∧ entry.finish ≤ result.words) ∧
      result.entries.Pairwise (fun earlier later => earlier.finish ≤ later.offset) := by
  induction fields generalizing start result with
  | nil =>
    cases success
    simp [widthSum, startFits]
  | cons field fields ih =>
    by_cases rejected : 256 < start + field.width
    · simp [layoutFrom, rejected] at success
    · have room : start + field.width ≤ 256 := by omega
      cases rest : layoutFrom (start + field.width) fields with
      | none => simp [layoutFrom, rejected, rest] at success
      | some value =>
        obtain ⟨total, limit, order, bounds, pairs⟩ := ih room rest
        have equal : ⟨⟨field, start⟩ :: value.entries, value.words⟩ = result := by
          simpa [layoutFrom, rejected, rest] using success
        subst result
        refine ⟨by simpa [widthSum, Nat.add_assoc] using total, limit, by simp [order], ?_, ?_⟩
        · intro entry occurs
          rcases List.mem_cons.mp occurs with same | later
          · subst entry
            exact ⟨Nat.le_refl _, by unfold Entry.finish; simp; omega⟩
          · obtain ⟨lo, hi⟩ := bounds entry later
            exact ⟨by omega, hi⟩
        · exact .cons (fun later occurs => (bounds later occurs).1) pairs

theorem decoded_bounds {fields : List Field} {result : Layout} {entry : Entry}
    (success : layout fields = some result) (member : entry ∈ result.entries) :
    slotOffset entry.slot = entry.offset ∧ slotBoxed entry.slot = entry.field.repr.boxedSlot ∧
      slotOffset entry.slot + entry.field.width ≤ result.words ∧ result.words ≤ 256 := by
  have bounds := layout_bounds (Nat.zero_le 256) success
  have inside := (bounds.2.2.2.1 entry member).2
  have limit := bounds.2.1
  have offsetFits : entry.offset < 512 := by unfold Entry.finish at inside; omega
  obtain ⟨offset, flag⟩ := decode_slot offsetFits entry.field.repr.boxedSlot
  exact ⟨offset, flag, by rw [Entry.slot, offset]; exact inside, limit⟩

private theorem pairwise_separate {entries : List Entry}
    (ordered : entries.Pairwise (fun early late => early.finish ≤ late.offset))
    {first second : Entry} (a : first ∈ entries) (b : second ∈ entries) (different : first ≠ second) :
    first.finish ≤ second.offset ∨ second.finish ≤ first.offset := by
  induction ordered with
  | nil => simp at a
  | cons related _ ih =>
    rcases List.mem_cons.mp a with same | left
    · subst first
      rcases List.mem_cons.mp b with same | right
      · exact False.elim (different same.symm)
      · exact .inl (related _ right)
    · rcases List.mem_cons.mp b with same | right
      · subst second
        exact .inr (related _ left)
      · exact ih left right

theorem no_shared_word {fields : List Field} {result : Layout}
    (success : layout fields = some result) {first second : Entry} (different : first ≠ second)
    (a : first ∈ result.entries) (b : second ∈ result.entries) (word : Nat) :
    ¬ (first.occupies word ∧ second.occupies word) := by
  have ordered := (layout_bounds (Nat.zero_le 256) success).2.2.2.2
  rcases pairwise_separate ordered a b different with before | after <;>
    simp only [Entry.occupies] <;> omega

theorem no_shared_word_at {fields : List Field} {result : Layout}
    (success : layout fields = some result) {i j : Nat}
    (hi : i < result.entries.length) (hj : j < result.entries.length) (earlier : i < j)
    (word : Nat) : ¬ (result.entries[i].occupies word ∧ result.entries[j].occupies word) := by
  have ordered := (layout_bounds (Nat.zero_le 256) success).2.2.2.2
  have separated := List.pairwise_iff_getElem.mp ordered i j hi hj earlier
  simp only [Entry.occupies]
  omega

/-- Flat child offsets remain within the enclosing record when translated to
the parent's word cursor. A zero-width child has no addressable words. -/
theorem flattened_word {fields : List Field} {result : Layout} {entry : Entry}
    (success : layout fields = some result) (entryHere : entry ∈ result.entries)
    {childWords childWord : Nat} {snapshot : Bool}
    (flattened : entry.field.repr = .flattened childWords snapshot) (inChild : childWord < childWords) :
    entry.occupies (entry.offset + childWord) ∧ entry.offset + childWord < result.words := by
  have bounds := (layout_bounds (Nat.zero_le 256) success).2.2.2.1 entry entryHere
  have width : entry.field.width = childWords := by simp [Field.width, flattened, Representation.width]
  unfold Entry.occupies Entry.finish at *
  omega

/-- Shape word 16 accumulates the snapshot requirement of the selected,
checked fields. A child needing snapshots does not box its enclosing field. -/
def snapshots (fields : List Field) : Bool := fields.any (·.repr.hasSnapshots)

theorem snapshots_exact (fields : List Field) :
    snapshots fields = true ↔
      ∃ field ∈ fields, field.repr = .boxed ∨ ∃ words, field.repr = .flattened words true := by
  simp only [snapshots, List.any_eq_true]
  constructor <;> rintro ⟨field, present, shape⟩ <;> refine ⟨field, present, ?_⟩
  · cases kind : field.repr with
    | scalar => simp [kind, Representation.hasSnapshots] at shape
    | flattened words flag =>
      have yes : flag = true := by simpa [kind, Representation.hasSnapshots] using shape
      exact .inr ⟨words, congrArg (fun flag => Representation.flattened words flag) yes⟩
    | boxed => exact .inl rfl
  · rcases shape with boxed | ⟨words, child⟩ <;> simp [*, Representation.hasSnapshots]

end Dewdrop.RecordLayout
