import Std

/-! Canonical core-Wasm containers for scalar translation validation. At the
file boundary each byte is converted to a natural number without truncation.
Section sizes and vector counts are unsigned LEB128; a reader consumes at
most five bytes for a u32 and checks truncation and the upper four bits. -/
namespace Dewdrop.WasmModule

abbrev Bytes := List Nat

def uleb (n : Nat) : Bytes :=
  if n < 128 then [n] else (128 + n % 128) :: uleb (n / 128)
termination_by n
decreasing_by omega

def readSize : Nat → Bytes → Option (Nat × Bytes)
  | 0, _ | _, [] => none
  | fuel + 1, b :: rest =>
    if b < 128 then some (b, rest)
    else if b < 256 then do
      let (upper, tail) ← readSize fuel rest
      return (b - 128 + 128 * upper, tail)
    else none

theorem readSize_uleb (fuel value : Nat) (tail : Bytes) (positive : 0 < fuel) (fits : value < 128^fuel) :
    readSize fuel (uleb value ++ tail) = some (value, tail) := by
  induction fuel generalizing value with
  | zero => omega
  | succ fuel ih =>
    rw [uleb]
    split
    · rename_i small
      simp [readSize, small]
    · rename_i large
      simp only [List.cons_append, readSize]
      have cont : ¬128 + value % 128 < 128 := by omega
      have byte : 128 + value % 128 < 256 := by omega
      have more : 0 < fuel := by
        cases fuel with
        | zero => simp at fits; omega
        | succ => omega
      rw [ite_eq_right cont, ite_eq_left byte, ih (value / 128) more (by
        rw [Nat.pow_succ] at fits
        omega)]
      change some ((128 + value % 128 - 128) + 128 * (value / 128), tail) = some (value, tail)
      rw [Nat.add_sub_cancel_left, Nat.mod_add_div]

def takePayload (bytes : Bytes) : Option (Bytes × Bytes) := do
  let (n, rest) ← readSize 5 bytes
  if n < 2^32 && n ≤ rest.length then
    return (rest.take n, rest.drop n)
  else none

def frame (payload : Bytes) : Bytes := uleb payload.length ++ payload

theorem takePayload_frame (p tail : Bytes) (fits : p.length < 2^32) :
    takePayload (frame p ++ tail) = some (p, tail) := by
  unfold takePayload frame
  rw [List.append_assoc, readSize_uleb (positive := by decide) (fits := by omega)]
  simp [fits]

structure Section where
  id : Nat
  payload : Bytes
  deriving DecidableEq, Repr

def sectionBytes (s : Section) : Bytes := s.id :: frame s.payload

def readLayout : List Nat → Bytes → Option (List Section)
  | [], rest => if rest.isEmpty then some [] else none
  | _ :: _, [] => none
  | tag :: tags, b :: rest => do
    if b != tag then none else
      let (payload, tail) ← takePayload rest
      let sections ← readLayout tags tail
      return ⟨tag, payload⟩ :: sections

theorem readLayout_sections (sections : List Section)
    (fits : ∀ s ∈ sections, s.payload.length < 2^32) :
    readLayout (sections.map Section.id) (sections.flatMap sectionBytes) = some sections := by
  induction sections with
  | nil => rfl
  | cons s rest ih =>
    simp only [List.map_cons, List.flatMap_cons, sectionBytes, List.cons_append, readLayout,
      bne_self_eq_false, Bool.false_eq_true, ↓reduceIte]
    rw [takePayload_frame _ _ (fits s (by simp))]
    simp [ih (fun t h => fits t (by simp [h]))]

def magic : Bytes := [0, 97, 115, 109, 1, 0, 0, 0]

def vector (items : List Bytes) : Bytes := uleb items.length ++ items.flatten

def nameBytes (s : String) : Bytes := frame (s.toUTF8.data.toList.map UInt8.toNat)

def funcType (arity : Nat) : Bytes :=
  [0x60] ++ vector (List.replicate arity [0x7f]) ++ [1, 0x7f]

def funcImport (name : String) (typeIdx : Nat) : Bytes :=
  nameBytes "rt" ++ nameBytes name ++ [0] ++ uleb typeIdx

def exportEntry (name : String) (kind index : Nat) : Bytes :=
  nameBytes name ++ [kind] ++ uleb index

structure ExportedBody where
  name : String
  typeIdx : Nat
  body : Bytes

def scalarSections (arities : List Nat) (imports memory memExports : List Bytes)
    (functions : List ExportedBody) : List Section :=
  let exports := functions.zipIdx.map fun (f, i) => exportEntry f.name 0 (imports.length + i)
  [⟨1, vector (arities.map funcType)⟩, ⟨2, vector imports⟩,
   ⟨3, vector (functions.map fun f => uleb f.typeIdx)⟩, ⟨5, vector memory⟩,
   ⟨7, vector (exports ++ memExports)⟩, ⟨10, vector (functions.map fun f => frame f.body)⟩]

def image (sections : List Section) : Bytes := magic ++ sections.flatMap sectionBytes

def checkedSections (functions : List ExportedBody) : List Section :=
  scalarSections [0, 1, 2]
    [funcImport "mark" 0, funcImport "restore" 1, funcImport "numeric_trap" 1]
    [[1, 1, 1]] [exportEntry "$scratch" 2 0] functions

def freeSections (name : String) (arity : Nat) (body : Bytes) : List Section :=
  scalarSections [arity] [] [[0, 1], [0, 1]]
    [exportEntry "memory" 2 0, exportEntry "$application" 2 1] [⟨name, 0, body⟩]

/-- Exact comparison also rejects extra sections, extra functions, noncanonical
lengths, and bodies extending beyond their declared code section. -/
def matchesImage (actual : ByteArray) (sections : List Section) : Bool :=
  actual.data.toList.map UInt8.toNat == image sections

theorem matches_sound {actual : ByteArray} {sections : List Section}
    (accepted : matchesImage actual sections = true) :
    actual.data.toList.map UInt8.toNat = image sections := by
  simpa only [matchesImage, beq_iff_eq] using accepted


/-- Decode a code-section vector of exactly the declared number of bodies.
    Fuel is the number of bodies present in the expected function section. -/
def readBodies : Nat → Bytes → Option (List Bytes)
  | 0, rest => if rest.isEmpty then some [] else none
  | n + 1, rest => do
    let (body, tail) ← takePayload rest
    return body :: (← readBodies n tail)

theorem readBodies_frames (bodies : List Bytes) (fits : ∀ b ∈ bodies, b.length < 2^32) :
    readBodies bodies.length (bodies.flatMap frame) = some bodies := by
  induction bodies with
  | nil => rfl
  | cons b rest ih =>
    simp only [List.length_cons, List.flatMap_cons, readBodies]
    rw [takePayload_frame _ _ (fits b (by simp))]
    simp [ih (fun t h => fits t (by simp [h]))]

def readCode (count : Nat) (bytes : Bytes) : Option (List Bytes) := do
  let (declared, rest) ← readSize 5 bytes
  if declared = count ∧ declared < 2^32 then readBodies count rest else none

theorem readCode_vector (bodies : List Bytes) (countFits : bodies.length < 2^32)
    (fits : ∀ b ∈ bodies, b.length < 2^32) :
    readCode bodies.length (vector (bodies.map frame)) = some bodies := by
  have concat (bs : List Bytes) : (bs.map frame).flatten = bs.flatMap frame := by
    induction bs with
    | nil => rfl
    | cons b rest ih => simp [ih]
  simp only [readCode, vector, List.length_map, concat]
  rw [readSize_uleb (positive := by decide) (fits := by omega)]
  simp [countFits, readBodies_frames _ fits]

/-- The entire pre-code layout, including the bindings from names to indices
    and type signatures, must agree before any body is exposed. -/
def extractBodies (actual : ByteArray) (prefixSections : List Section) (count : Nat) :
    Option (List Bytes) := do
  let bytes := actual.data.toList.map UInt8.toNat
  if bytes.take 8 != magic then none else
    let all ← readLayout (prefixSections.map Section.id ++ [10]) (bytes.drop 8)
    if all.take prefixSections.length != prefixSections then none else
      let [code] := all.drop prefixSections.length | none
      readCode count code.payload

theorem extractBodies_image (actual : ByteArray) (pre : List Section) (bodies : List Bytes)
    (countFits : bodies.length < 2^32) (fits : ∀ b ∈ bodies, b.length < 2^32)
    (sectionFits : ∀ s ∈ pre ++ [⟨10, vector (bodies.map frame)⟩], s.payload.length < 2^32)
    (encoded : actual.data.toList.map UInt8.toNat =
      image (pre ++ [⟨10, vector (bodies.map frame)⟩])) :
    extractBodies actual pre bodies.length = some bodies := by
  let code : Section := ⟨10, vector (bodies.map frame)⟩
  have tags : (pre ++ [code]).map Section.id = pre.map Section.id ++ [10] := by simp [code]
  unfold extractBodies
  rw [encoded]
  change (if (magic ++ _).take magic.length != magic then _ else _) = _
  simp only [List.take_left, bne_self_eq_false, Bool.false_eq_true, ↓reduceIte]
  change (do
    let all ← readLayout (pre.map Section.id ++ [10])
      ((magic ++ (pre ++ [code]).flatMap sectionBytes).drop magic.length)
    if all.take pre.length != pre then none else
      let [last] := all.drop pre.length | none
      readCode bodies.length last.payload) = _
  rw [List.drop_left, ← tags, readLayout_sections _ sectionFits]
  simpa [code] using readCode_vector bodies countFits fits

end Dewdrop.WasmModule
