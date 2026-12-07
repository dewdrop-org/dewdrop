import Std

/-!
# ELF64 native text extraction

The native scalar fixtures use a little-endian ELF64 relocatable object with
one executable .text section, one symbol table, and no nonempty relocation
section. This module decodes raw object bytes for that profile. Offsets and
sizes are decoded into naturals so file-range checks cannot wrap. SHT_NOBITS
does not occupy a byte range in the object.
-/

namespace Dewdrop.ELFText

abbrev Bytes := List UInt8

inductive Target where
  | x86_64
  | aarch64
  | riscv64
  deriving DecidableEq, Repr

def Target.machine : Target → Nat
  | .x86_64 => 62
  | .aarch64 => 183
  | .riscv64 => 243

def Target.flags : Target → Nat
  | .riscv64 => 4
  | _ => 0

def Target.firstGlobal : Target → Nat
  | .aarch64 => 2
  | _ => 1

structure Slice (file : Bytes) where
  offset : Nat
  size : Nat
  fits : offset + size ≤ file.length

def Slice.bytes {file : Bytes} (slice : Slice file) : Bytes :=
  (file.drop slice.offset).take slice.size

def checkedSlice (file : Bytes) (offset size : Nat) : Option (Slice file) :=
  if fits : offset + size ≤ file.length then some ⟨offset, size, fits⟩ else none

theorem checkedSlice_exact {file : Bytes} {offset size : Nat} {slice : Slice file}
    (accepted : checkedSlice file offset size = some slice) :
    offset + size ≤ file.length ∧ slice.offset = offset ∧ slice.size = size ∧
      slice.bytes = (file.drop offset).take size := by
  by_cases fits : offset + size ≤ file.length
  · simp only [checkedSlice, dite_eq_left fits, Option.some.injEq] at accepted
    subst slice
    exact ⟨fits, rfl, rfl, rfl⟩
  · simp [checkedSlice, fits] at accepted

theorem Slice.bytes_length {file : Bytes} (slice : Slice file) :
    slice.bytes.length = slice.size := by
  rw [Slice.bytes, List.length_take, List.length_drop, Nat.min_eq_left]
  have fits := slice.fits
  omega

/-- The checked slice is an exact contiguous substring of the input. -/
theorem Slice.partition {file : Bytes} (slice : Slice file) :
    file.take slice.offset ++ slice.bytes ++ file.drop (slice.offset + slice.size) = file := by
  rw [List.append_assoc, ← List.drop_drop, Slice.bytes, List.take_append_drop,
    List.take_append_drop]

def Slice.subslice {file : Bytes} (slice : Slice file) (offset size : Nat)
    (fits : offset + size ≤ slice.size) : Slice file :=
  ⟨slice.offset + offset, size, by
    have outer := slice.fits
    omega⟩

theorem Slice.subslice_exact {file : Bytes} (slice : Slice file) (offset size : Nat)
    (fits : offset + size ≤ slice.size) :
    (slice.subslice offset size fits).bytes = (slice.bytes.drop offset).take size := by
  change (file.drop (slice.offset + offset)).take size =
    (((file.drop slice.offset).take slice.size).drop offset).take size
  rw [List.drop_take, List.drop_drop, List.take_take, Nat.min_eq_left (by omega)]

private def readLE (bytes : Bytes) (offset width : Nat) : Nat :=
  ((bytes.drop offset).take width).foldr (fun byte rest => byte.toNat + 256 * rest) 0

private def ensure (condition : Bool) : Option Unit :=
  if condition then some () else none

structure Header where
  sectionOffset : Nat
  sectionCount : Nat
  namesIndex : Nat
  deriving Repr

def decodeHeader (target : Target) (file : Bytes) : Option Header := do
  let head ← checkedSlice file 0 64
  let bytes := head.bytes
  ensure (bytes.take 7 == [0x7f, 0x45, 0x4c, 0x46, 2, 1, 1])
  ensure (readLE bytes 16 2 == 1 && readLE bytes 18 2 == target.machine &&
    readLE bytes 20 4 == 1)
  ensure (readLE bytes 24 8 == 0 && readLE bytes 32 8 == 0 &&
    readLE bytes 56 2 == 0 && readLE bytes 48 4 == target.flags)
  ensure (readLE bytes 52 2 == 64 && readLE bytes 58 2 == 64)
  let namesIndex := readLE bytes 62 2
  let sectionCount := readLE bytes 60 2
  ensure (0 < namesIndex && namesIndex < sectionCount)
  return ⟨readLE bytes 40 8, sectionCount, namesIndex⟩

structure Section where
  nameIndex : Nat
  kind : Nat
  flags : Nat
  address : Nat
  offset : Nat
  size : Nat
  link : Nat
  info : Nat
  entrySize : Nat
  deriving Repr

private def Section.decode (table : Bytes) (index : Nat) : Section :=
  let bytes := (table.drop (index * 64)).take 64
  ⟨readLE bytes 0 4, readLE bytes 4 4, readLE bytes 8 8, readLE bytes 16 8,
    readLE bytes 24 8, readLE bytes 32 8, readLE bytes 40 4, readLE bytes 44 4,
    readLE bytes 56 8⟩

private def Section.hasRelocations (entry : Section) : Bool :=
  (entry.kind == 4 || entry.kind == 9 || entry.kind == 19) && entry.size != 0

private def readName (table : Bytes) (offset : Nat) : Option String := do
  let tail := table.drop offset
  let name := tail.takeWhile (· != 0)
  ensure (name.length < tail.length && name.all (fun byte => byte.toNat < 128))
  return String.ofList (name.map fun byte => Char.ofNat byte.toNat)

structure NamedSection where
  index : Nat
  name : String
  header : Section
  deriving Repr

structure Export (textSize : Nat) where
  name : String
  offset : Nat
  size : Nat
  fits : offset + size ≤ textSize

def Export.summary {textSize : Nat} (symbol : Export textSize) : String × Nat × Nat :=
  (symbol.name, symbol.offset, symbol.size)

def Export.body {file : Bytes} (text : Slice file) (symbol : Export text.size) : Slice file :=
  text.subslice symbol.offset symbol.size symbol.fits

theorem Export.body_in_file {file : Bytes} (text : Slice file) (symbol : Export text.size) :
    text.offset + symbol.offset + symbol.size ≤ file.length ∧
      (symbol.body text).bytes =
        (file.drop (text.offset + symbol.offset)).take symbol.size ∧
      (symbol.body text).bytes = (text.bytes.drop symbol.offset).take symbol.size := by
  exact ⟨(symbol.body text).fits, rfl, text.subslice_exact symbol.offset symbol.size symbol.fits⟩

private structure SymbolRecord where
  nameIndex : Nat
  info : Nat
  visibility : Nat
  sectionIndex : Nat
  offset : Nat
  size : Nat
  deriving DecidableEq

private def SymbolRecord.decode (table : Bytes) (index : Nat) : SymbolRecord :=
  let bytes := (table.drop (index * 24)).take 24
  ⟨readLE bytes 0 4, readLE bytes 4 1, readLE bytes 5 1,
    readLE bytes 6 2, readLE bytes 8 8, readLE bytes 16 8⟩

private def asciiIdentStart (c : Char) : Bool :=
  ('a' ≤ c && c ≤ 'z') || ('A' ≤ c && c ≤ 'Z') || c == '_'

private def asciiIdentifier (name : String) : Bool :=
  match name.toList with
  | [] => false
  | first :: rest =>
    asciiIdentStart first && rest.all (fun c => asciiIdentStart c || ('0' ≤ c && c ≤ '9'))

private def decodeExport (target : Target) (text : NamedSection) (names : Bytes)
    (symbol : SymbolRecord) : Option (Option (Export text.header.size)) := do
  let name ← readName names symbol.nameIndex
  if target != .x86_64 && (name == "dd_mark" || name == "dd_restore") &&
      symbol.info == 0x12 && symbol.visibility == 0 && symbol.sectionIndex == 0 &&
      symbol.offset == 0 && symbol.size == 0 then
    return none
  ensure (symbol.info == 0x12 && symbol.visibility == 0 &&
    symbol.sectionIndex == text.index && asciiIdentifier name)
  if fits : symbol.offset + symbol.size ≤ text.header.size then
    return some ⟨name, symbol.offset, symbol.size, fits⟩
  else none

structure Object (file : Bytes) where
  sections : List NamedSection
  textSection : NamedSection
  textFits : textSection.header.offset + textSection.header.size ≤ file.length
  noRelocations : sections.all (fun entry => !entry.header.hasRelocations) = true
  exports : List (Export textSection.header.size)

def Object.text {file : Bytes} (object : Object file) : Slice file :=
  ⟨object.textSection.header.offset, object.textSection.header.size, object.textFits⟩

private def decodeSymbols (target : Target) (file : Bytes) (sections : Array Section)
    (text symbols : NamedSection) : Option (List (Export text.header.size)) := do
  let firstGlobal := target.firstGlobal
  let record := symbols.header
  ensure (record.kind == 2 && record.info == firstGlobal && 0 < record.link &&
    record.entrySize == 24 && firstGlobal * 24 ≤ record.size && record.size % 24 == 0)
  let stringSection ← sections[record.link]?
  ensure (stringSection.kind == 3)
  let symbolNames ← checkedSlice file stringSection.offset stringSection.size
  let table ← checkedSlice file record.offset record.size
  let bytes := table.bytes
  if SymbolRecord.decode bytes 0 = ⟨0, 0, 0, 0, 0, 0⟩ then pure () else none
  if target == .aarch64 then
    let mapping := SymbolRecord.decode bytes 1
    let name ← readName symbolNames.bytes mapping.nameIndex
    ensure (name == "$x" && mapping.info == 0 && mapping.visibility == 0 &&
      mapping.sectionIndex == text.index && mapping.offset == 0 && mapping.size == 0)
  let indices := List.range (record.size / 24 - firstGlobal)
  let exports ← indices.mapM fun index =>
    decodeExport target text symbolNames.bytes (SymbolRecord.decode bytes (index + firstGlobal))
  return exports.filterMap id

/-- Decode the native proof fixture profile from the object bytes. -/
def extract (target : Target) (file : Bytes) : Option (Object file) := do
  let header ← decodeHeader target file
  let table ← checkedSlice file header.sectionOffset (header.sectionCount * 64)
  let sections := (List.range header.sectionCount).map (Section.decode table.bytes)
  ensure (sections.all fun entry =>
    entry.kind == 8 || entry.offset + entry.size ≤ file.length)
  let namesSection ← sections[header.namesIndex]?
  ensure (namesSection.kind == 3)
  let sectionNames ← checkedSlice file namesSection.offset namesSection.size
  let named ← sections.zipIdx.mapM fun (entry, index) => do
    let name ← readName sectionNames.bytes entry.nameIndex
    return (⟨index, name, entry⟩ : NamedSection)
  let [text] := named.filter (fun entry => entry.name == ".text") | none
  let [symbols] := named.filter (fun entry => entry.name == ".symtab") | none
  ensure ((sections.filter (fun entry => entry.flags &&& 4 != 0)).length == 1 &&
    text.header.kind == 1 && text.header.flags == 6 && text.header.address == 0)
  if noRelocations : named.all (fun entry => !entry.header.hasRelocations) = true then
    if fits : text.header.offset + text.header.size ≤ file.length then
      let exports ← decodeSymbols target file sections.toArray text symbols
      return ⟨named, text, fits, noRelocations, exports⟩
    else none
  else none

def extractSummary (target : Target) (file : Bytes) :
    Option (Bytes × List (String × Nat × Nat)) :=
  (extract target file).map fun object => (object.text.bytes, object.exports.map Export.summary)

/-- The decoded text header fixes the offset and size of an exact substring
of the original object. -/
theorem Object.text_exact {file : Bytes} (object : Object file) :
    let text := object.textSection.header
    text.offset + text.size ≤ file.length ∧
      object.text.bytes = (file.drop text.offset).take text.size ∧
      object.text.bytes.length = text.size ∧
      file.take text.offset ++ object.text.bytes ++ file.drop (text.offset + text.size) = file :=
  ⟨object.textFits, rfl, object.text.bytes_length, object.text.partition⟩

theorem Object.export_exact {file : Bytes} (object : Object file)
    (symbol : Export object.textSection.header.size) :
    let text := object.textSection.header
    text.offset + symbol.offset + symbol.size ≤ file.length ∧
      (symbol.body object.text).bytes =
        (file.drop (text.offset + symbol.offset)).take symbol.size ∧
      (symbol.body object.text).bytes = (object.text.bytes.drop symbol.offset).take symbol.size :=
  symbol.body_in_file object.text

theorem extractSummary_sound {target : Target} {file text : Bytes}
    {exports : List (String × Nat × Nat)}
    (accepted : extractSummary target file = some (text, exports)) :
    ∃ object : Object file, extract target file = some object ∧
      text = object.text.bytes ∧ exports = object.exports.map Export.summary := by
  cases decoded : extract target file with
  | none => simp [extractSummary, decoded] at accepted
  | some object =>
    simp only [extractSummary, decoded, Option.map_some, Option.some.injEq, Prod.mk.injEq]
      at accepted
    exact ⟨object, rfl, accepted.1.symm, accepted.2.symm⟩

/-- A caller that uses the executable summary receives an exact in-bounds
substring and exact in-bounds bodies for all returned export descriptors. -/
theorem extractSummary_substrings {target : Target} {file text : Bytes}
    {exports : List (String × Nat × Nat)}
    (accepted : extractSummary target file = some (text, exports)) :
    ∃ offset size, offset + size ≤ file.length ∧ text.length = size ∧
      text = (file.drop offset).take size ∧
      file.take offset ++ text ++ file.drop (offset + size) = file ∧
      ∀ name relative count, (name, relative, count) ∈ exports →
        relative + count ≤ size ∧ offset + relative + count ≤ file.length ∧
          (text.drop relative).take count = (file.drop (offset + relative)).take count := by
  obtain ⟨object, _, rfl, rfl⟩ := extractSummary_sound accepted
  obtain ⟨fits, bytes, length, partition⟩ := object.text_exact
  refine ⟨object.textSection.header.offset, object.textSection.header.size, fits, length,
    bytes, partition, ?_⟩
  intro name relative count member
  obtain ⟨symbol, _, fields⟩ := List.mem_map.mp member
  simp only [Export.summary, Prod.mk.injEq] at fields
  obtain ⟨rfl, rfl, rfl⟩ := fields
  obtain ⟨inFile, body, inText⟩ := object.export_exact symbol
  exact ⟨symbol.fits, inFile, inText.symm.trans body⟩

theorem no_nonempty_relocations {file : Bytes} (object : Object file)
    {entry : NamedSection} (member : entry ∈ object.sections)
    (reloc : entry.header.kind = 4 ∨ entry.header.kind = 9 ∨ entry.header.kind = 19) :
    entry.header.size = 0 := by
  have absent := List.all_eq_true.mp object.noRelocations _ member
  rcases reloc with kind | kind | kind <;> simpa [Section.hasRelocations, kind] using absent

end Dewdrop.ELFText
