import Dewdrop.ELFText

namespace Dewdrop.NativeArtifactWords

abbrev Word := BitVec 32

private def wordBytes (word : Word) : List UInt8 :=
  [UInt8.ofNat word.toNat, UInt8.ofNat (word.toNat / 256),
    UInt8.ofNat (word.toNat / 65536), UInt8.ofNat (word.toNat / 16777216)]

def encodeWords (words : List Word) : List UInt8 := words.flatMap wordBytes

private def fromBytes (a b c d : UInt8) : Word :=
  BitVec.ofNat 32 (a.toNat + 256 * b.toNat + 65536 * c.toNat + 16777216 * d.toNat)

/-- Decode complete little-endian instruction words. A partial word rejects
    the entire symbol, including any otherwise valid prefix. -/
def decodeWords : List UInt8 → Option (List Word)
  | [] => some []
  | a :: b :: c :: d :: rest => (decodeWords rest).map (fromBytes a b c d :: ·)
  | _ => none

private theorem word_roundtrip (word : Word) :
    fromBytes (UInt8.ofNat word.toNat) (UInt8.ofNat (word.toNat / 256))
      (UInt8.ofNat (word.toNat / 65536)) (UInt8.ofNat (word.toNat / 16777216)) = word := by
  apply BitVec.eq_of_toNat_eq
  simp only [fromBytes, BitVec.toNat_ofNat, UInt8.toNat_ofNat', Nat.reducePow]
  have width := word.isLt
  change word.toNat < 4294967296 at width
  have first := Nat.mod_add_div word.toNat 256
  have second := Nat.mod_add_div (word.toNat / 256) 256
  have third := Nat.mod_add_div (word.toNat / 65536) 256
  simp only [Nat.div_div_eq_div_mul, Nat.reduceMul] at second third
  have last : word.toNat / 16777216 % 256 = word.toNat / 16777216 :=
    Nat.mod_eq_of_lt (by omega)
  rw [last]
  rw [Nat.mod_eq_of_lt (by omega)]
  omega

theorem decode_encode (words : List Word) : decodeWords (encodeWords words) = some words := by
  induction words with
  | nil => rfl
  | cons word rest ih =>
    change decodeWords (wordBytes word ++ encodeWords rest) = some (word :: rest)
    simp [wordBytes, decodeWords, word_roundtrip, ih]

theorem encodeWords_length (words : List Word) : (encodeWords words).length = 4 * words.length := by
  induction words with
  | nil => rfl
  | cons word rest ih =>
    change (wordBytes word ++ encodeWords rest).length = 4 * (rest.length + 1)
    rw [List.length_append, ih]
    change 4 + 4 * rest.length = 4 * (rest.length + 1)
    omega

structure Function where
  name : String
  instructions : List Word

def Function.size (function : Function) : Nat := 4 * function.instructions.length

def expectedSymbols : List Function → Nat → List (String × Nat × Nat)
  | [], _ => []
  | function :: tail, offset =>
    ("dw_" ++ function.name, offset, function.size) ::
      expectedSymbols tail (offset + function.size)

def expectedText (functions : List Function) : List UInt8 :=
  functions.flatMap (fun function => encodeWords function.instructions)

private theorem symbol_substring (functions : List Function) (function : Function)
    (listed : function ∈ functions) (base : Nat) :
    ∃ relative, ("dw_" ++ function.name, base + relative, function.size) ∈ expectedSymbols functions base ∧
      ((expectedText functions).drop relative).take function.size = encodeWords function.instructions := by
  induction functions generalizing base with
  | nil => simp at listed
  | cons first rest ih =>
    rcases List.mem_cons.mp listed with rfl | later
    · refine ⟨0, by simp [expectedSymbols], ?_⟩
      simpa only [expectedText, List.flatMap_cons, List.drop_zero] using
        (List.take_left' (l₂ := expectedText rest)
          (show (encodeWords function.instructions).length = function.size from encodeWords_length _))
    · obtain ⟨relative, symbol, slice⟩ := ih later (base + first.size)
      refine ⟨first.size + relative, ?_, ?_⟩
      · exact List.mem_cons_of_mem _ (by simpa only [Nat.add_assoc] using symbol)
      · have headLength : (encodeWords first.instructions).length = first.size := encodeWords_length _
        simpa only [expectedText, List.flatMap_cons, ← List.drop_drop, List.drop_left' headLength]
          using slice

/-- Exact ELF extraction gives an in-bounds function slice whose independently
    decoded words are those of the selected source-named function model. -/
theorem emittedWords {target : ELFText.Target} {file : List UInt8} {functions : List Function}
    (accepted : ELFText.extractSummary target file =
      some (expectedText functions, expectedSymbols functions 0))
    (function : Function) (listed : function ∈ functions) :
    ∃ textOffset relative,
      ("dw_" ++ function.name, relative, function.size) ∈ expectedSymbols functions 0 ∧
      textOffset + relative + function.size ≤ file.length ∧
      decodeWords ((file.drop (textOffset + relative)).take function.size) = some function.instructions := by
  obtain ⟨relative, symbol, body⟩ := symbol_substring functions function listed 0
  obtain ⟨textOffset, _, _, _, _, _, each⟩ := ELFText.extractSummary_substrings accepted
  rw [Nat.zero_add] at symbol
  obtain ⟨_, fits, slice⟩ := each ("dw_" ++ function.name) relative function.size symbol
  exact ⟨textOffset, relative, symbol, fits, by rw [← slice, body, decode_encode]⟩

end Dewdrop.NativeArtifactWords
