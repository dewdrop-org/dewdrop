import Dewdrop.Lexer

/-!
# Hash directive extents and name-token classification

This models the hash branch of `lexeme_end` and the token predicates in
`self_host/10_frontend/lexer.dew`. The matching word's byte-by-byte comparison is
`feature_word` in `self_host/10_frontend/features.dew`. Offset arithmetic assumes the
caller's ordered, representable range. Parsing directive arguments and the
parser's other reserved identifiers are separate.
-/

namespace Dewdrop.LexerDirectives

open Lexer

private def spelling (source : ByteSource) (span : Span) (width : Nat) (word : String) : Bool :=
  decide (span.stop - span.first = width) && spells source span word

def importSpelling (source : ByteSource) (span : Span) : Bool :=
  spelling source span 6 "import"

def guardSpelling (source : ByteSource) (span : Span) : Bool :=
  spelling source span 5 "guard"

def opaqueSpelling (source : ByteSource) (span : Span) : Bool :=
  spelling source span 6 "opaque"

private def featureTail (source : ByteSource) (start stop : Nat) : Bool :=
  spelling source ⟨start + 1, stop⟩ 7 "feature"

private def localityTail (source : ByteSource) (start stop : Nat) : Bool :=
  spelling source ⟨start + 1, stop⟩ 8 "locality"

/-- The hash branch consumes the whole following word only if its complete
spelling is a recognized directive. Otherwise it consumes the hash alone.
Use this branch at a hash head. At EOF the cursor is unchanged. -/
def directiveEnd (source : ByteSource) (start limit : Nat) : Nat :=
  if start < limit then
    if source start = 35 ∧ start + 8 ≤ limit then
      let stop := runEnd source wordByte (start + 1) limit
      if featureTail source start stop || localityTail source start stop then stop else start + 1
    else start + 1
  else start

theorem directiveEnd_bounds (source : ByteSource) (start limit : Nat) (valid : start < limit) :
    start + 1 ≤ directiveEnd source start limit ∧ directiveEnd source start limit ≤ limit := by
  have scan := runEnd_correct source wordByte (start + 1) limit (by omega)
  simp only [directiveEnd, valid, ite_true]
  split
  · split
    · exact ⟨scan.lower, scan.upper⟩
    · exact ⟨Nat.le_refl _, by omega⟩
  · exact ⟨Nat.le_refl _, by omega⟩

theorem directiveEnd_eof (source : ByteSource) (limit : Nat) :
    directiveEnd source limit limit = limit := by simp [directiveEnd]

theorem short_hash (source : ByteSource) (start limit : Nat) (valid : start < limit)
    (short : limit < start + 8) : directiveEnd source start limit = start + 1 := by
  simp [directiveEnd, valid, Nat.not_le.mpr short]

private theorem feature_width {source : ByteSource} {start stop : Nat}
    (matched : featureTail source start stop = true) : stop = start + 8 := by
  simp only [featureTail, spelling, Bool.and_eq_true, decide_eq_true_eq] at matched
  omega

private theorem locality_width {source : ByteSource} {start stop : Nat}
    (matched : localityTail source start stop = true) : stop = start + 9 := by
  simp only [localityTail, spelling, Bool.and_eq_true, decide_eq_true_eq] at matched
  omega

/-- The only endpoint lengths a hash-headed token can have. -/
theorem directiveEnd_length (source : ByteSource) (start limit : Nat) (valid : start < limit) :
    let stop := directiveEnd source start limit
    stop = start + 1 ∨ stop = start + 8 ∨ stop = start + 9 := by
  simp only [directiveEnd, valid, ite_true]
  split
  · split
    · rename_i matched
      simp only [Bool.or_eq_true] at matched
      rcases matched with feat | site
      · exact Or.inr (Or.inl (feature_width feat))
      · exact Or.inr (Or.inr (locality_width site))
    · exact Or.inl rfl
  · exact Or.inl rfl

/-- Exact feature spelling at the bounded, maximal following word. -/
theorem directiveEnd_feature_iff (source : ByteSource) (start limit : Nat) (valid : start < limit)
    (hash : source start = 35) :
    directiveEnd source start limit = start + 8 ↔
      spells source ⟨start + 1, runEnd source wordByte (start + 1) limit⟩ "feature" = true := by
  let stop := runEnd source wordByte (start + 1) limit
  have scan := runEnd_correct source wordByte (start + 1) limit (by omega)
  have exactWidth (matched : spells source ⟨start + 1, stop⟩ "feature" = true) :
      stop = start + 8 := by
    have length : stop - (start + 1) = 7 := spelling_width source _ "feature" matched
    omega
  constructor
  · intro result
    simp only [directiveEnd, valid, hash, true_and, ite_true] at result
    split at result
    · split at result
      · rename_i accepted
        simp only [Bool.or_eq_true] at accepted
        rcases accepted with feat | site
        · exact (Bool.and_eq_true_iff.mp feat).2
        · have length := locality_width site
          omega
      · omega
    · omega
  · intro matched
    have width := exactWidth matched
    have room : start + 8 ≤ limit := by have upper := scan.upper; omega
    have feat : featureTail source start stop = true := by
      exact Bool.and_eq_true_iff.mpr ⟨decide_eq_true (show stop - (start + 1) = 7 by omega), matched⟩
    rw [directiveEnd, ite_eq_left valid, ite_eq_left (And.intro hash room)]
    change (if featureTail source start stop || localityTail source start stop then stop else start + 1) = _
    simp only [feat, Bool.true_or, ite_true]
    exact width

/-- Exact locality spelling at the bounded, maximal following word. -/
theorem directiveEnd_locality_iff (source : ByteSource) (start limit : Nat) (valid : start < limit)
    (hash : source start = 35) :
    directiveEnd source start limit = start + 9 ↔
      spells source ⟨start + 1, runEnd source wordByte (start + 1) limit⟩ "locality" = true := by
  let stop := runEnd source wordByte (start + 1) limit
  have scan := runEnd_correct source wordByte (start + 1) limit (by omega)
  have exactWidth (matched : spells source ⟨start + 1, stop⟩ "locality" = true) :
      stop = start + 9 := by
    have length : stop - (start + 1) = 8 := spelling_width source _ "locality" matched
    omega
  constructor
  · intro result
    simp only [directiveEnd, valid, hash, true_and, ite_true] at result
    split at result
    · split at result
      · rename_i accepted
        simp only [Bool.or_eq_true] at accepted
        rcases accepted with feat | site
        · have length := feature_width feat
          omega
        · exact (Bool.and_eq_true_iff.mp site).2
      · omega
    · omega
  · intro matched
    have width := exactWidth matched
    have room : start + 8 ≤ limit := by have upper := scan.upper; omega
    have site : localityTail source start stop = true := by
      exact Bool.and_eq_true_iff.mpr ⟨decide_eq_true (show stop - (start + 1) = 8 by omega), matched⟩
    rw [directiveEnd, ite_eq_left valid, ite_eq_left (And.intro hash room)]
    change (if featureTail source start stop || localityTail source start stop then stop else start + 1) = _
    simp only [site, Bool.or_true, ite_true]
    exact width

theorem unrecognized_hash (source : ByteSource) (start limit : Nat) (valid : start < limit)
    (hash : source start = 35)
    (notFeature : spells source ⟨start + 1, runEnd source wordByte (start + 1) limit⟩ "feature" = false)
    (notLocality : spells source ⟨start + 1, runEnd source wordByte (start + 1) limit⟩ "locality" = false) :
    directiveEnd source start limit = start + 1 := by
  rcases directiveEnd_length source start limit valid with one | eight | nine
  · exact one
  · have matched := (directiveEnd_feature_iff source start limit valid hash).mp eight
    rw [notFeature] at matched
    contradiction
  · have matched := (directiveEnd_locality_iff source start limit valid hash).mp nine
    rw [notLocality] at matched
    contradiction

/-- A directive's spelling followed by more identifier characters is an
ordinary hash token followed by a word, even when its initial bytes match. -/
theorem extended_hash (source : ByteSource) (start limit : Nat) (valid : start < limit)
    (hash : source start = 35) (long : start + 9 < runEnd source wordByte (start + 1) limit) :
    directiveEnd source start limit = start + 1 := by
  apply unrecognized_hash source start limit valid hash <;>
    apply proper_prefix_not_keyword <;> change _ < runEnd source wordByte (start + 1) limit - (start + 1)
  · exact show 7 < _ by omega
  · exact show 8 < _ by omega

private theorem wordRun_congr (left right : ByteSource) (first limit : Nat) (valid : first ≤ limit)
    (coherent : ∀ i, first ≤ i → i < limit → left i = right i) :
    runEnd left wordByte first limit = runEnd right wordByte first limit := by
  have lhs := runEnd_correct left wordByte first limit valid
  have rhs := runEnd_correct right wordByte first limit valid
  apply Nat.le_antisymm
  · apply rhs.longest lhs.upper
    intro i firstBound stopBound
    rw [← coherent i firstBound (Nat.lt_of_lt_of_le stopBound lhs.upper)]
    exact lhs.accepted i firstBound stopBound
  · apply lhs.longest rhs.upper
    intro i firstBound stopBound
    rw [coherent i firstBound (Nat.lt_of_lt_of_le stopBound rhs.upper)]
    exact rhs.accepted i firstBound stopBound

theorem tokenBytes_congr (left right : ByteSource) (span : Span)
    (coherent : ∀ i, span.first ≤ i → i < span.stop → left i = right i) :
    tokenBytes left span = tokenBytes right span := by
  unfold tokenBytes
  apply List.map_congr_left
  intro i included
  have bound := List.mem_range.mp included
  exact coherent _ (by omega) (by omega)

theorem directiveEnd_congr (left right : ByteSource) (start limit : Nat)
    (coherent : ∀ i, start ≤ i → i < limit → left i = right i) :
    directiveEnd left start limit = directiveEnd right start limit := by
  by_cases valid : start < limit
  · let stop := runEnd right wordByte (start + 1) limit
    have tail := wordRun_congr left right (start + 1) limit (by omega)
      (fun i lo hi => coherent i (by omega) hi)
    have bounded : stop ≤ limit := (runEnd_correct right wordByte (start + 1) limit (by omega)).upper
    have sameBytes := tokenBytes_congr left right ⟨start + 1, stop⟩ (by
      intro i lo hi
      change start + 1 ≤ i at lo
      change i < stop at hi
      exact coherent i (by omega) (by omega))
    simp [directiveEnd, valid, coherent start (Nat.le_refl _) valid, tail,
      featureTail, localityTail, spelling, spells, stop, sameBytes]
  · simp [directiveEnd, valid]

/-- The parser recognizes these two lengths only after scan_range has
validated the spelling and produced a hash-headed token. -/
def featureToken (source : ByteSource) (span : Span) : Bool :=
  decide (span.stop - span.first = 8) && source span.first == 35

def localityToken (source : ByteSource) (span : Span) : Bool :=
  decide (span.stop - span.first = 9) && source span.first == 35

inductive ReservedWord where
  | importWord | guardWord | opaqueWord
  deriving DecidableEq, Repr

def reservedWord (source : ByteSource) (span : Span) : Option ReservedWord :=
  let head := source span.first
  if head == 105 && importSpelling source span then some .importWord else
  if head == 103 && guardSpelling source span then some .guardWord else
  if head == 111 && opaqueSpelling source span then some .opaqueWord else none

def prefixedString (source : ByteSource) (span : Span) : Bool :=
  let head := source span.first
  ((head == 98 || head == 119) && decide (2 ≤ span.stop - span.first) && source (span.first + 1) == 34) ||
    (head == 98 && decide (2 ≤ span.stop - span.first) && source (span.first + 1) == 39)

private theorem reservedWord_congr (left right : ByteSource) (span : Span)
    (head : left span.first = right span.first)
    (bytes : tokenBytes left span = tokenBytes right span) :
    reservedWord left span = reservedWord right span := by
  simp [reservedWord, importSpelling, guardSpelling, opaqueSpelling, spelling, spells, head, bytes]

private theorem prefixedString_congr (left right : ByteSource) (span : Span)
    (head : left span.first = right span.first)
    (coherent : ∀ i, span.first ≤ i → i < span.stop → left i = right i) :
    prefixedString left span = prefixedString right span := by
  by_cases room : 2 ≤ span.stop - span.first
  · simp [prefixedString, head, coherent (span.first + 1) (by omega) (by omega)]
  · simp [prefixedString, room]

/-- This is the lexer predicate. The parser also excludes additional
keywords or built-ins in positions requiring fresh identifiers. -/
def nameToken (source : ByteSource) (span : Span) : Bool :=
  if span.first = span.stop then false else
    letter (source span.first) && (reservedWord source span).isNone && !prefixedString source span

theorem reserved_not_name {source : ByteSource} {span : Span} {word : ReservedWord}
    (reserved : reservedWord source span = some word) : nameToken source span = false := by
  simp [nameToken, reserved]

theorem nameToken_iff (source : ByteSource) (span : Span) (nonempty : span.first ≠ span.stop) :
    nameToken source span = true ↔ letter (source span.first) = true ∧
      reservedWord source span = none ∧ prefixedString source span = false := by
  simp [nameToken, nonempty, and_assoc]

theorem nameToken_congr (left right : ByteSource) (span : Span) (ordered : span.first ≤ span.stop)
    (coherent : ∀ i, span.first ≤ i → i < span.stop → left i = right i) :
    nameToken left span = nameToken right span := by
  by_cases empty : span.first = span.stop
  · simp [nameToken, empty]
  · have head := coherent span.first (Nat.le_refl _) (by omega)
    have bytes := tokenBytes_congr left right span coherent
    simp [nameToken, head, reservedWord_congr left right span head bytes,
      prefixedString_congr left right span head coherent]

inductive TokenClass where
  | empty | feature | locality | hash | reserved (word : ReservedWord) | prefixedString | name | other
  deriving DecidableEq, Repr

/-- Classification of already scanned spans. Hash-headed spans of other
lengths can only arrive from a caller that did not run the hash scanner. -/
def classify (source : ByteSource) (span : Span) : TokenClass :=
  if span.first = span.stop then .empty else
  if featureToken source span then .feature else
  if localityToken source span then .locality else
  if span.stop = span.first + 1 ∧ source span.first = 35 then .hash else
  match reservedWord source span with
  | some word => .reserved word
  | none => if prefixedString source span then .prefixedString else
      if nameToken source span then .name else .other

theorem classify_congr (left right : ByteSource) (span : Span) (ordered : span.first ≤ span.stop)
    (coherent : ∀ i, span.first ≤ i → i < span.stop → left i = right i) :
    classify left span = classify right span := by
  by_cases empty : span.first = span.stop
  · simp [classify, empty]
  · have head := coherent span.first (Nat.le_refl _) (by omega)
    have bytes := tokenBytes_congr left right span coherent
    simp [classify, featureToken, localityToken, head, reservedWord_congr left right span head bytes,
      prefixedString_congr left right span head coherent, nameToken_congr left right span ordered coherent]

theorem classify_hash (source : ByteSource) (start limit : Nat) (valid : start < limit)
    (hash : source start = 35) :
    let stop := directiveEnd source start limit
    (stop = start + 1 ∧ classify source ⟨start, stop⟩ = .hash) ∨
    (stop = start + 8 ∧ classify source ⟨start, stop⟩ = .feature) ∨
    (stop = start + 9 ∧ classify source ⟨start, stop⟩ = .locality) := by
  rcases directiveEnd_length source start limit valid with one | eight | nine
  · rw [one]
    left
    exact ⟨rfl, by simp [classify, featureToken, localityToken, hash]⟩
  · rw [eight]
    right; left
    exact ⟨rfl, by simp [classify, featureToken, hash]⟩
  · rw [nine]
    right; right
    exact ⟨rfl, by simp [classify, featureToken, localityToken, hash]⟩

end Dewdrop.LexerDirectives
