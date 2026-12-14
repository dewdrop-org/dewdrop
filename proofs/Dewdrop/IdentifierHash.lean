import Dewdrop.Lexer
import Dewdrop.ScalarSourceText

namespace Dewdrop.IdentifierHash

/-!
`bind_scalar` in `self_host/10_frontend/scalar_tape.dew` saves source offsets in the binding
row, hashes the name, and prepends a link when its bucket is occupied.
`local_binding_hash` checks the bucket generation. Previously both the direct
entry and `local_binding_chain` selected the first stored 64-bit hash equal to
the query hash. The repaired lookup also checks the spelling of that entry.

The model below takes a correctly selected live bucket, with candidates in
lookup order and stored hashes equal to the hashes of their names. Equal full
hashes choose the same bucket because `binding_bucket` uses their low word
with the same generation and mask. The proof applies to any 64-bit hash.
-/

open ScalarSourceText (isExportIdentifier)

private def digit (bit : Bool) : Char := if bit then '1' else '0'

private theorem digit_eq {left right : Bool} (same : digit left = digit right) : left = right := by
  cases left <;> cases right <;> simp_all [digit]

private def digits (index : Fin (2 ^ 65)) : List Char :=
  List.ofFn fun position : Fin 65 => digit ((BitVec.ofFin index).getLsbD position.val)

/-- Every index spells a name with prefix `v` and exactly 65 binary digits. -/
def identifier (index : Fin (2 ^ 65)) : String := String.ofList ('v' :: digits index)

theorem identifier_length (index : Fin (2 ^ 65)) : (identifier index).length = 66 := by
  rw [← String.length_toList, identifier, String.toList_ofList]
  simp [digits]

theorem identifier_injective {left right : Fin (2 ^ 65)}
    (same : identifier left = identifier right) : left = right := by
  have spelling := congrArg String.toList same
  simp only [identifier, String.toList_ofList, List.cons.injEq, true_and] at spelling
  have word : BitVec.ofFin left = BitVec.ofFin right := by
    apply BitVec.eq_of_getLsbD_eq
    intro position inRange
    have lhs : position < (digits left).length := by simpa only [digits, List.length_ofFn] using inRange
    have rhs : position < (digits right).length := by simpa only [digits, List.length_ofFn] using inRange
    have atPosition := congrArg (fun letters : List Char => letters[position]?) spelling
    rw [List.getElem?_eq_getElem lhs, List.getElem?_eq_getElem rhs] at atPosition
    have sameDigit := Option.some.inj atPosition
    simp only [digits, List.getElem_ofFn] at sameDigit
    exact digit_eq sameDigit
  exact Fin.ext (congrArg BitVec.toNat word)

private theorem digits_alnum (index : Fin (2 ^ 65)) :
    (digits index).all (fun character => character.isAlphanum || character == '_') = true := by
  rw [List.all_eq_true]
  intro character member
  obtain ⟨position, rfl⟩ := List.mem_ofFn.mp member
  generalize (BitVec.ofFin index).getLsbD position.val = bit
  cases bit <;> decide

private theorem long_name_absent (index : Fin (2 ^ 65)) (names : List String)
    (short : ∀ name ∈ names, name.length < 66) : names.contains (identifier index) = false := by
  rw [List.contains_eq_mem, decide_eq_false_iff_not]
  intro member
  have fewer := short _ member
  rw [identifier_length] at fewer
  exact Nat.lt_irrefl _ fewer

theorem identifier_valid (index : Fin (2 ^ 65)) : isExportIdentifier (identifier index) = true := by
  have spelling : (identifier index).toList = 'v' :: digits index := String.toList_ofList
  have lowercase : String.ofList ('v'.toLower :: digits index) = identifier index := rfl
  have initial : ('v'.isAlpha || 'v' == '_') = true := by decide
  have excluded (bit : Bool) : (!bit) = true ↔ bit = false := by cases bit <;> decide
  simp only [isExportIdentifier, spelling, lowercase, digits_alnum, initial, Bool.and_true, Bool.true_and,
    excluded, Bool.or_eq_false_iff]
  repeat' apply And.intro
  all_goals apply long_name_absent
  all_goals decide +kernel

private theorem digits_spelling (index : Fin (2 ^ 65)) (c : Char) (present : c ∈ digits index) :
    c = '0' ∨ c = '1' := by
  obtain ⟨position, rfl⟩ := List.mem_ofFn.mp present
  generalize (BitVec.ofFin index).getLsbD position.val = bit
  cases bit <;> simp [digit]

private theorem ascii_bytes (chars : List Char)
    (ascii : ∀ c ∈ chars, c = '0' ∨ c = '1') :
    chars.flatMap String.utf8EncodeChar = chars.map Char.toUInt8 := by
  induction chars with
  | nil => rfl
  | cons c rest ih =>
    have encoded := ih (fun ch present => ascii ch (List.mem_cons_of_mem _ present))
    rcases ascii c (by simp) with rfl | rfl <;> simp [encoded, show String.utf8EncodeChar '0' = [48] by decide,
      show String.utf8EncodeChar '1' = [49] by decide] <;> decide

private theorem identifier_bytes (index : Fin (2 ^ 65)) :
    (identifier index).toUTF8.data.toList = 118 :: (digits index).map Char.toUInt8 := by
  simp [identifier, List.utf8Encode, ascii_bytes _ (digits_spelling index),
    show "v".toByteArray.data.toList = [118] by decide]

private theorem token_byte (source : Lexer.ByteSource) (start : Nat) (position : Nat) (inside : position < 66) :
    (Lexer.tokenBytes source ⟨start, start + 66⟩)[position]? = some (source (start + position)) := by
  have extent : start + 66 - start = 66 := by omega
  have withinRange : position < (List.range 66).length := by simpa using inside
  simp [Lexer.tokenBytes, extent, List.getElem?_eq_getElem withinRange]

/-- With a delimiter or EOF after its exact UTF-8 bytes, the family member
occupies one full word token at its source offset. -/
theorem identifier_lexeme (index : Fin (2 ^ 65)) (source : Lexer.ByteSource) (start limit : Nat)
    (room : start + 66 ≤ limit) (spelling : Lexer.spells source ⟨start, start + 66⟩ (identifier index) = true)
    (delimited : start + 66 < limit → Lexer.wordByte (source (start + 66)) = false) :
    Lexer.lexemeEnd source start limit = some (start + 66) := by
  have bytes : Lexer.tokenBytes source ⟨start, start + 66⟩ =
      118 :: (digits index).map Char.toUInt8 := (beq_iff_eq.mp spelling).trans (identifier_bytes index)
  have byteAt (position : Nat) (inside : position < 66) :=
    (token_byte source start position inside).symm.trans (congrArg (fun chars : List UInt8 => chars[position]?) bytes)
  have head : source start = 118 := by simpa using byteAt 0 (by decide)
  have body : ∀ i, start + 1 ≤ i → i < start + 66 → Lexer.wordByte (source i) = true := by
    intro i lower upper
    let position := i - (start + 1)
    have sum : start + (position + 1) = i := by dsimp [position]; omega
    have inside : position < (digits index).length := by simp [digits]; dsimp [position]; omega
    have bounded : position + 1 < 66 := by omega
    have byte := byteAt (position + 1) bounded
    rw [sum] at byte
    simp only [List.getElem?_cons_succ, List.getElem?_map, List.getElem?_eq_getElem inside,
      Option.map_some, Option.some.injEq] at byte
    rw [byte]
    rcases digits_spelling index _ (List.getElem_mem inside) with h | h <;> rw [h] <;> decide
  have maximal := Lexer.runEnd_correct source Lexer.wordByte (start + 1) limit (by omega)
  have endpoint : Lexer.runEnd source Lexer.wordByte (start + 1) limit = start + 66 := by
    apply Nat.le_antisymm _ (maximal.longest room body)
    apply Nat.le_of_not_gt
    intro tooLong
    have beforeLimit : start + 66 < limit := Nat.lt_of_lt_of_le tooLong maximal.upper
    have accepted := maximal.accepted (start + 66) (by omega) tooLong
    rw [delimited beforeLimit] at accepted
    contradiction
  have word := (Lexer.lexeme_word source start limit (by omega) (ordinary := by
    change ((source start == 39 || source start == 34 ||
      ((source start == 98 || source start == 119) && decide (start + 1 < limit) &&
        source (start + 1) == 34) ||
      (source start == 98 && decide (start + 1 < limit) &&
        source (start + 1) == 39)) ||
      (source start == 35 && decide (start + 8 ≤ limit))) = false
    simp [head]) (by rw [head]; decide)).1
  rw [word, endpoint]

private theorem fin_injective_length {m n : Nat} (f : Fin m → Fin n)
    (injective : ∀ ⦃left right⦄, f left = f right → left = right) : m ≤ n := by
  have distinct : ((List.finRange m).map f).Nodup :=
    List.Pairwise.map f (fun _ _ different same => different (injective same)) (List.nodup_finRange m)
  have contained : (List.finRange m).map f ⊆ List.finRange n := fun {value} _ => List.mem_finRange value
  simpa using distinct.length_le_of_subset contained

private theorem fin_collision {m n : Nat} (tooMany : n < m) (f : Fin m → Fin n) :
    ∃ left right, left ≠ right ∧ f left = f right := by
  classical
  apply Classical.byContradiction
  intro missing
  have injective : ∀ ⦃left right⦄, f left = f right → left = right := by
    intro left right same
    apply Classical.byContradiction
    intro different
    exact missing ⟨left, right, different, same⟩
  exact Nat.not_le_of_lt tooMany (fin_injective_length f injective)

/-- An existential collision among the identifier family for any U64 hash. -/
theorem hash_collision (hash : String → UInt64) :
    ∃ left right : Fin (2 ^ 65), identifier left ≠ identifier right ∧
      hash (identifier left) = hash (identifier right) := by
  let key (index : Fin (2 ^ 65)) : Fin (2 ^ 64) :=
    ⟨(hash (identifier index)).toNat, UInt64.toNat_lt_size _⟩
  obtain ⟨left, right, different, collision⟩ := fin_collision (by decide : 2 ^ 64 < 2 ^ 65) key
  exact ⟨left, right, fun same => different (identifier_injective same),
    UInt64.toNat_inj.mp (congrArg Fin.val collision)⟩

theorem valid_identifier_collision (hash : String → UInt64) :
    ∃ left right : String, isExportIdentifier left = true ∧ isExportIdentifier right = true ∧
      left ≠ right ∧ hash left = hash right := by
  obtain ⟨left, right, different, collision⟩ := hash_collision hash
  exact ⟨identifier left, identifier right, identifier_valid left, identifier_valid right, different, collision⟩

structure Binding (α : Type) where
  name : String
  value : α

def hashLookup (hash : String → UInt64) (query : String) (bucket : List (Binding α)) : Option (Binding α) :=
  bucket.find? fun binding => hash binding.name == hash query

def exactLookup (query : String) (bucket : List (Binding α)) : Option (Binding α) :=
  bucket.find? fun binding => binding.name == query

def filteredLookup (hash : String → UInt64) (query : String) (bucket : List (Binding α)) :
    Option (Binding α) :=
  bucket.find? fun binding => hash binding.name == hash query && binding.name == query

/-- Hash prefiltering preserves the first exact match in lookup order. -/
theorem filteredLookup_eq (hash : String → UInt64) (query : String) (bucket : List (Binding α)) :
    filteredLookup hash query bucket = exactLookup query bucket := by
  induction bucket with
  | nil => rfl
  | cons binding rest ih =>
    by_cases same : binding.name = query
    · simp [filteredLookup, exactLookup, same]
    · simpa [filteredLookup, exactLookup, same] using ih

theorem filteredLookup_name (hash : String → UInt64) (query : String) (bucket : List (Binding α))
    (binding : Binding α) (found : filteredLookup hash query bucket = some binding) : binding.name = query := by
  rw [filteredLookup_eq, exactLookup] at found
  simpa using List.find?_some found

/-- In a bucket with both visible entries, the earlier equal hash can hide a
    differently spelled later binding. The exact lookup selects the latter. -/
theorem hashLookup_wrong_binding (hash : String → UInt64) :
    ∃ earlier requested : Binding Nat,
      isExportIdentifier earlier.name = true ∧ isExportIdentifier requested.name = true ∧
      earlier.name ≠ requested.name ∧ earlier.value ≠ requested.value ∧
      hashLookup hash requested.name [earlier, requested] = some earlier ∧
      filteredLookup hash requested.name [earlier, requested] = some requested := by
  obtain ⟨left, right, leftValid, rightValid, different, collision⟩ := valid_identifier_collision hash
  refine ⟨⟨left, 0⟩, ⟨right, 1⟩, leftValid, rightValid, different, Nat.zero_ne_one, ?_, ?_⟩
  · simp [hashLookup, collision]
  · simp [filteredLookup_eq, exactLookup, different]

end Dewdrop.IdentifierHash
