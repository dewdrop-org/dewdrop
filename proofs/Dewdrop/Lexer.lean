import Dewdrop.SourceWindow

/-! Offset-only model of the ordinary `scan_range` fallback in
`self_host/10_frontend/lexer.dew` and the matching loops in `runtime/driver/scanner.dew`.
The production driver's fast-token hook returns its fallback sentinel. Byte
access is abstracted as a coherent view of the source. All callers supply
`start ≤ limit`; the machine implementation additionally uses U32 offsets.
Quoted tokens, comment layout, and directive recognition are outside this
model. Numeric scanning determines extent, before the parser checks meaning
or validates a literal's spelling. -/
namespace Dewdrop.Lexer

abbrev Byte := UInt8
abbrev ByteSource := Nat → Byte

structure Span where
  first : Nat
  stop : Nat
  deriving DecidableEq, Repr

def digit (byte : Byte) : Bool := decide (48 ≤ byte ∧ byte ≤ 57)

def letter (byte : Byte) : Bool :=
  let lower := byte ||| 32
  decide (97 ≤ lower ∧ lower ≤ 122) || byte == 95

def digitByte (byte : Byte) : Bool := digit byte || byte == 95

def wordByte (byte : Byte) : Bool := digitByte byte || letter byte

def whitespace (byte : Byte) : Bool := byte == 10 || byte == 13 || byte == 32 || byte == 9

/-- The exact U32 continuation test of `driver_word_end` after negating its
break condition. The raw load zero-extends the byte. -/
def driverWordByte (letters : Bool) (byte : Byte) : Bool :=
  let value := byte.toUInt32
  decide (value - 48 ≤ 9) || value == 95 ||
    (letters && decide ((value ||| 32) - 97 ≤ 25))

private theorem allBytes (check : Byte → Bool)
    (verified : (List.range 256).all (fun n => check (UInt8.ofNat n)) = true)
    (byte : Byte) : check byte = true := by
  have inRange : byte.toNat ∈ List.range 256 := by
    exact List.mem_range.mpr byte.toBitVec.isLt
  have equal := List.all_eq_true.mp verified byte.toNat inRange
  simpa using equal

/-- The prose byte classes coincide with the production U32 subtraction
checks for each possible loaded byte. -/
theorem driver_word_class (letters : Bool) (byte : Byte) :
    driverWordByte letters byte = if letters then wordByte byte else digitByte byte := by
  cases letters
  · have h := allBytes (fun b => driverWordByte false b == digitByte b) (by decide +kernel) byte
    exact beq_iff_eq.mp h
  · have h := allBytes (fun b => driverWordByte true b == wordByte b) (by decide +kernel) byte
    exact beq_iff_eq.mp h

private def runFrom (source : ByteSource) (accept : Byte → Bool) : Nat → Nat → Nat
  | 0, first => first
  | left + 1, first =>
    if accept (source first) then runFrom source accept left (first + 1) else first

/-- Endpoint of the consecutive accepted bytes, clipped to the source limit. -/
def runEnd (source : ByteSource) (accept : Byte → Bool) (first limit : Nat) : Nat :=
  runFrom source accept (limit - first) first

structure MaximalRun (source : ByteSource) (accept : Byte → Bool)
    (first limit stop : Nat) : Prop where
  lower : first ≤ stop
  upper : stop ≤ limit
  accepted : ∀ i, first ≤ i → i < stop → accept (source i) = true
  stopped : stop < limit → accept (source stop) = false

private theorem runFrom_correct (source : ByteSource) (accept : Byte → Bool)
    (fuel first : Nat) :
    MaximalRun source accept first (first + fuel) (runFrom source accept fuel first) := by
  induction fuel generalizing first with
  | zero =>
    refine ⟨by simp [runFrom], by simp [runFrom], ?_, ?_⟩
    · intro i lo hi
      simp only [runFrom] at hi
      omega
    · simp [runFrom]
  | succ fuel ih =>
    cases next : accept (source first)
    · simp only [runFrom, next, Bool.false_eq_true, ite_false]
      refine ⟨Nat.le_refl _, by omega, ?_, fun _ => next⟩
      intro i lo hi
      omega
    · let stop := runFrom source accept fuel (first + 1)
      have tail := ih (first + 1)
      have lower := tail.lower
      have upper := tail.upper
      simp only [runFrom, next, ite_true]
      change MaximalRun source accept first (first + (fuel + 1)) stop
      refine ⟨by omega, by omega, ?_, ?_⟩
      · intro i lo hi
        by_cases initial : i = first
        · simpa [initial] using next
        · exact tail.accepted i (by omega) hi
      · intro within
        exact tail.stopped (by omega)

theorem runEnd_correct (source : ByteSource) (accept : Byte → Bool) (first limit : Nat)
    (valid : first ≤ limit) : MaximalRun source accept first limit (runEnd source accept first limit) := by
  have sum : first + (limit - first) = limit := by omega
  have checked := runFrom_correct source accept (limit - first) first
  rw [sum] at checked
  exact checked

/-- A different accepted span starting at the same byte cannot go farther. -/
theorem MaximalRun.longest {source accept first limit stop candidate}
    (maximal : MaximalRun source accept first limit stop) (bound : candidate ≤ limit)
    (accepted : ∀ i, first ≤ i → i < candidate → accept (source i) = true) : candidate ≤ stop := by
  by_cases covered : candidate ≤ stop
  · exact covered
  · have bad := maximal.stopped (by omega)
    have good := accepted stop maximal.lower (by omega)
    rw [bad] at good
    contradiction

private def hasBasePrefix (source : ByteSource) (start limit : Nat) : Bool :=
  source start == 48 && decide (start + 1 < limit) &&
    ((source (start + 1) ||| 32) == 120 || (source (start + 1) ||| 32) == 98)

private def hasFraction (source : ByteSource) (position limit : Nat) : Bool :=
  decide (position + 1 < limit) && source position == 46 && digit (source (position + 1))

private def hasExponent (source : ByteSource) (position limit : Nat) : Bool :=
  decide (position < limit) && (source position == 101 || source position == 69)

private def hasSign (source : ByteSource) (position limit : Nat) : Bool :=
  decide (position < limit) && (source position == 43 || source position == 45)

/-- Start of the final `source_word_end` call in production `numeric_end`.
An exponent marker belongs to the extent even if later validation fails. -/
def numericTail (source : ByteSource) (start limit : Nat) : Nat :=
  if hasBasePrefix source start limit then start + 2 else
  let integerStop := runEnd source digitByte (start + 1) limit
  let mantissaStop := if hasFraction source integerStop limit then
      runEnd source digitByte (integerStop + 1) limit else integerStop
  if hasExponent source mantissaStop limit then
    if hasSign source (mantissaStop + 1) limit then mantissaStop + 2 else mantissaStop + 1
  else mantissaStop

def numericEnd (source : ByteSource) (start limit : Nat) : Nat :=
  runEnd source wordByte (numericTail source start limit) limit

private theorem numericTail_bounds (source : ByteSource) (start limit : Nat) (valid : start < limit) :
    start < numericTail source start limit ∧ numericTail source start limit ≤ limit := by
  have whole := runEnd_correct source digitByte (start + 1) limit (by omega)
  let integerStop := runEnd source digitByte (start + 1) limit
  have integerLower : start + 1 ≤ integerStop := whole.lower
  have integerUpper : integerStop ≤ limit := whole.upper
  by_cases base : hasBasePrefix source start limit = true
  · have next : start + 1 < limit := by
      simp [hasBasePrefix] at base
      exact base.1.2
    simp [numericTail, base, show start + 2 ≤ limit by omega]
  · let mantissaStop := if hasFraction source integerStop limit then
        runEnd source digitByte (integerStop + 1) limit else integerStop
    have mantissa : start < mantissaStop ∧ mantissaStop ≤ limit := by
      unfold mantissaStop
      split
      · rename_i fraction
        have next : integerStop + 1 < limit := by
          simp [hasFraction] at fraction
          exact fraction.1.1
        have fractional := runEnd_correct source digitByte (integerStop + 1) limit (by omega)
        exact ⟨by have := fractional.lower; omega, fractional.upper⟩
      · omega
    unfold numericTail
    simp only [base]
    let tail := if hasExponent source mantissaStop limit then
        if hasSign source (mantissaStop + 1) limit then mantissaStop + 2 else mantissaStop + 1
      else mantissaStop
    change start < tail ∧ tail ≤ limit
    unfold tail
    by_cases exp : hasExponent source mantissaStop limit = true
    · have next : mantissaStop < limit := by
        simp [hasExponent] at exp
        exact exp.1
      by_cases sign : hasSign source (mantissaStop + 1) limit = true
      · have signByte : mantissaStop + 1 < limit := by
          simp [hasSign] at sign
          exact sign.1
        simp [exp, sign] <;> omega
      · simp [exp, sign] <;> omega
    · simp [exp, mantissa]

/-- A numeric extent always consumes its first byte. Its final word run is
maximal, including base digits, underscores, suffixes, and invalid suffix text. -/
theorem numericEnd_correct (source : ByteSource) (start limit : Nat) (valid : start < limit) :
    start < numericEnd source start limit ∧
      MaximalRun source wordByte (numericTail source start limit) limit (numericEnd source start limit) := by
  have tail := numericTail_bounds source start limit valid
  have maximal := runEnd_correct source wordByte _ _ tail.2
  exact ⟨Nat.lt_of_lt_of_le tail.1 maximal.lower, maximal⟩

/-- The `pair_punctuation` table, including operators used by control flow. -/
def pairPunctuation (first second : Byte) : Bool :=
  if first == 45 then second == 62 else
  if first == 61 then second == 62 || second == 61 else
  if first == 33 then second == 61 else
  if first == 60 || first == 62 then second == first || second == 61 else
  (first == 58 || first == 38 || first == 124 || first == 42) && second == first

private def pairMask : Nat :=
  (1 <<< 33) ||| (1 <<< 38) ||| (1 <<< 42) ||| (1 <<< 45) ||| (1 <<< 46) |||
  (1 <<< 58) ||| (1 <<< 60) ||| (1 <<< 61) ||| (1 <<< 62)

private def pairedCandidate (byte : Byte) : Bool :=
  byte == 124 || (decide (byte < 64) && pairMask.testBit byte.toNat)

private def pairAt (source : ByteSource) (start limit : Nat) : Bool :=
  pairedCandidate (source start) && decide (start + 1 < limit) &&
    pairPunctuation (source start) (source (start + 1))

private def dotsAt (source : ByteSource) (start limit : Nat) : Bool :=
  source start == 46 && decide (start + 2 < limit) &&
    source (start + 1) == 46 && source (start + 2) == 46

def punctuationEnd (source : ByteSource) (start limit : Nat) : Nat :=
  if pairAt source start limit then start + 2 else
  if dotsAt source start limit then start + 3 else start + 1

/-- The mask lets every punctuation pair reach the two-byte branch. -/
theorem pair_candidate (first second : Byte) (pair : pairPunctuation first second = true) :
    pairedCandidate first = true := by
  unfold pairPunctuation at pair
  split at pair
  · rename_i h
    have eq : first = 45 := beq_iff_eq.mp h
    subst first
    decide
  · split at pair
    · rename_i h
      have eq : first = 61 := beq_iff_eq.mp h
      subst first
      decide
    · split at pair
      · rename_i h
        have eq : first = 33 := beq_iff_eq.mp h
        subst first
        decide
      · split at pair
        · rename_i lessGreater
          simp only [Bool.or_eq_true, beq_iff_eq] at lessGreater
          rcases lessGreater with eq | eq <;> subst first <;> decide
        · simp only [Bool.and_eq_true, Bool.or_eq_true, beq_iff_eq] at pair
          rcases pair.1 with ((eq | eq) | eq) | eq <;> subst first <;> decide

private theorem punct_bounds (source : ByteSource) (start limit : Nat) (valid : start < limit) :
    start < punctuationEnd source start limit ∧ punctuationEnd source start limit ≤ limit := by
  unfold punctuationEnd
  split
  · rename_i pair
    simp [pairAt] at pair
    have := pair.1.2
    omega
  · split
    · rename_i dots
      simp [dotsAt] at dots
      have := dots.1.1.2
      omega
    · omega

/-- When the next two source bytes form a production pair, neither truncation
nor a competing ellipsis branch changes its extent. -/
theorem punctuation_pair (source : ByteSource) (start limit : Nat) (room : start + 1 < limit)
    (pair : pairPunctuation (source start) (source (start + 1)) = true) :
    punctuationEnd source start limit = start + 2 := by
  simp [punctuationEnd, pairAt, room, pair, pair_candidate _ _ pair]

/-- A run of at least three dots starts with exactly one three-byte ellipsis. -/
theorem punctuation_ellipsis (source : ByteSource) (start limit : Nat) (room : start + 2 < limit)
    (first : source start = 46) (second : source (start + 1) = 46) (third : source (start + 2) = 46) :
    punctuationEnd source start limit = start + 3 := by
  simp [punctuationEnd, pairAt, dotsAt, pairPunctuation, room, first, second, third]

private def unsupportedStart (source : ByteSource) (start limit : Nat) : Bool :=
  let first := source start
  first == 39 || first == 34 ||
    ((first == 98 || first == 119) && decide (start + 1 < limit) && source (start + 1) == 34) ||
    (first == 98 && decide (start + 1 < limit) && source (start + 1) == 39) ||
    (first == 35 && decide (start + 8 ≤ limit))

/-- The ordinary branches of `lexeme_end` in the original priority order. -/
def lexemeEnd (source : ByteSource) (start limit : Nat) : Option Nat :=
  if start = limit then some start else
  if unsupportedStart source start limit then none else
  if digit (source start) then some (numericEnd source start limit) else
  if letter (source start) then some (runEnd source wordByte (start + 1) limit) else
  some (punctuationEnd source start limit)

private theorem letter_not_digit (byte : Byte) (head : letter byte = true) : digit byte = false := by
  have different := allBytes (fun b => !(letter b && digit b)) (by decide +kernel) byte
  simpa [head] using different

/-- Ordinary names, including words which the parser later recognizes as
keywords, consume the complete word rather than a keyword prefix. -/
theorem lexeme_word (source : ByteSource) (start limit : Nat) (valid : start < limit)
    (ordinary : unsupportedStart source start limit = false) (head : letter (source start) = true) :
    lexemeEnd source start limit = some (runEnd source wordByte (start + 1) limit) ∧
      MaximalRun source wordByte (start + 1) limit (runEnd source wordByte (start + 1) limit) := by
  refine ⟨?_, runEnd_correct source wordByte _ _ (by omega)⟩
  simp [lexemeEnd, Nat.ne_of_lt valid, ordinary, head, letter_not_digit _ head]

theorem lexeme_bounds (source : ByteSource) (start limit stop : Nat) (valid : start ≤ limit)
    (found : lexemeEnd source start limit = some stop) :
    start ≤ stop ∧ stop ≤ limit ∧ (start < limit → start < stop) := by
  unfold lexemeEnd at found
  split at found
  · simp_all
  · have strict : start < limit := by omega
    split at found
    · contradiction
    · split at found
      · have numeric := numericEnd_correct source start limit strict
        simp only [Option.some.injEq] at found
        subst stop
        exact ⟨Nat.le_of_lt numeric.1, numeric.2.upper, fun _ => numeric.1⟩
      · split at found
        · have word := runEnd_correct source wordByte (start + 1) limit (by omega)
          simp only [Option.some.injEq] at found
          subst stop
          exact ⟨by have := word.lower; omega, word.upper, by have := word.lower; omega⟩
        · have punct := punct_bounds source start limit strict
          simp only [Option.some.injEq] at found
          subst stop
          exact ⟨Nat.le_of_lt punct.1, punct.2, fun _ => punct.1⟩

private def startsComment (source : ByteSource) (start limit : Nat) : Bool :=
  decide (start + 1 < limit) && source start == 47 &&
    (source (start + 1) == 47 || source (start + 1) == 42)

/-- `scan_range` on the ordinary fallback paths. A comment at the first
non-layout byte or an unsupported lexeme yields `none`. The empty span at
`limit` is the successful EOF result. -/
def scanRange (source : ByteSource) (start limit : Nat) : Option Span :=
  if start > limit then none else
  let first := runEnd source whitespace start limit
  if startsComment source first limit then none else
  (lexemeEnd source first limit).map fun stop => ⟨first, stop⟩

/-- A successful scan skips precisely a whitespace run, returns an in-range
span, and advances at every token before EOF. -/
theorem scanRange_correct (source : ByteSource) (start limit : Nat) (span : Span)
    (found : scanRange source start limit = some span) :
    MaximalRun source whitespace start limit span.first ∧
      span.first ≤ span.stop ∧ span.stop ≤ limit ∧
      (span.first = span.stop ↔ span.first = limit) := by
  unfold scanRange at found
  by_cases valid : start ≤ limit
  · let first := runEnd source whitespace start limit
    have skipped : MaximalRun source whitespace start limit first := runEnd_correct _ _ _ _ valid
    simp only [show ¬ start > limit by omega, ite_false] at found
    change (if startsComment source first limit then none else
      (lexemeEnd source first limit).map fun stop => ⟨first, stop⟩) = some span at found
    by_cases comment : startsComment source first limit = true
    · simp [comment] at found
    · simp only [comment] at found
      cases ending : lexemeEnd source first limit with
      | none => simp [ending] at found
      | some stop =>
        simp [ending] at found
        subst span
        have firstBound := skipped.upper
        have bounds := lexeme_bounds source first limit stop firstBound ending
        obtain ⟨lower, upper, progress⟩ := bounds
        refine ⟨skipped, lower, upper, ?_⟩
        change (first = stop ↔ first = limit)
        constructor
        · intro equal
          by_cases endOfInput : first = limit
          · exact endOfInput
          · have := progress (by omega)
            omega
        · omega
  · have invalid : start > limit := by omega
    simp [invalid] at found

/-- Feeding the exclusive end back into `scan_range` cannot overlap the
previous token. -/
theorem subsequent_disjoint (source : ByteSource) (start limit : Nat) (first second : Span)
    (one : scanRange source start limit = some first)
    (next : scanRange source first.stop limit = some second) :
    first.first ≤ first.stop ∧ first.stop ≤ second.first ∧ second.first ≤ second.stop := by
  have a := scanRange_correct source start limit first one
  have b := scanRange_correct source first.stop limit second next
  exact ⟨a.2.1, b.1.lower, b.2.1⟩

/-- Materialization is only a mathematical view of a token's original bytes.
The production lexer stores the endpoints and compares spelling in place. -/
def tokenBytes (source : ByteSource) (span : Span) : List Byte :=
  (List.range (span.stop - span.first)).map fun i => source (span.first + i)

def spells (source : ByteSource) (span : Span) (word : String) : Bool :=
  tokenBytes source span == word.toUTF8.data.toList

/-- A spelling test recognizes the whole token. In particular, a longer
maximal word cannot match a shorter reserved-word spelling. -/
theorem spelling_width (source : ByteSource) (span : Span) (word : String)
    (matched : spells source span word = true) : span.stop - span.first = word.utf8ByteSize := by
  have equal : tokenBytes source span = word.toUTF8.data.toList := beq_iff_eq.mp matched
  have width := congrArg List.length equal
  simpa [tokenBytes] using width

theorem proper_prefix_not_keyword (source : ByteSource) (span : Span) (keyword : String)
    (longer : keyword.utf8ByteSize < span.stop - span.first) : spells source span keyword = false := by
  apply Bool.eq_false_iff.mpr
  intro matched
  have := spelling_width source span keyword matched
  omega

/-- A run depends only on the source bytes in its half-open input range. -/
theorem runEnd_congr_slice (left right : ByteSource) (accept : Byte → Bool) (first limit : Nat)
    (coherent : ∀ i, first ≤ i → i < limit → left i = right i) :
    runEnd left accept first limit = runEnd right accept first limit := by
  have go (fuel cursor : Nat) (lower : first ≤ cursor) (upper : cursor + fuel ≤ limit) :
      runFrom left accept fuel cursor = runFrom right accept fuel cursor := by
    induction fuel generalizing cursor with
    | zero => rfl
    | succ fuel ih =>
      have byte := coherent cursor lower (by omega)
      simp only [runFrom, byte]
      split
      · exact ih (cursor + 1) (by omega) (by omega)
      · rfl
  by_cases within : first ≤ limit
  · exact go _ _ (Nat.le_refl _) (by omega)
  · have empty : limit - first = 0 := by omega
    simp [runEnd, empty, runFrom]

theorem runEnd_congr (left right : ByteSource) (accept : Byte → Bool) (first limit : Nat)
    (coherent : ∀ i < limit, left i = right i) :
    runEnd left accept first limit = runEnd right accept first limit :=
  runEnd_congr_slice left right accept first limit (fun i _ hi => coherent i hi)

theorem numericTail_congr_slice (left right : ByteSource) (start limit : Nat) (valid : start < limit)
    (coherent : ∀ i, start ≤ i → i < limit → left i = right i) :
    numericTail left start limit = numericTail right start limit := by
  have first := coherent start (Nat.le_refl _) valid
  have baseEq : hasBasePrefix left start limit = hasBasePrefix right start limit := by
    by_cases room : start + 1 < limit
    · simp [hasBasePrefix, room, first, coherent _ (by omega : start ≤ start + 1) room]
    · simp [hasBasePrefix, room]
  by_cases based : hasBasePrefix right start limit = true
  · simp [numericTail, baseEq, based]
  · simp only [numericTail, baseEq, based]
    rw [runEnd_congr_slice left right digitByte (start + 1) limit
      (fun i lo hi => coherent i (by omega) hi)]
    let integerStop := runEnd right digitByte (start + 1) limit
    have integerLower : start + 1 ≤ integerStop :=
      (runEnd_correct right digitByte (start + 1) limit (by omega)).lower
    have fractionEq : hasFraction left integerStop limit = hasFraction right integerStop limit := by
      by_cases room : integerStop + 1 < limit
      · simp [hasFraction, room, coherent integerStop (by omega) (by omega : integerStop < limit),
          coherent (integerStop + 1) (by omega) room]
      · simp [hasFraction, room]
    rw [fractionEq, runEnd_congr_slice left right digitByte (integerStop + 1) limit
      (fun i lo hi => coherent i (by omega) hi)]
    let mantissaStop := if hasFraction right integerStop limit then
        runEnd right digitByte (integerStop + 1) limit else integerStop
    have mantissaLower : start ≤ mantissaStop := by
      unfold mantissaStop
      split
      · rename_i fraction
        have room : integerStop + 1 < limit := by
          simp [hasFraction] at fraction
          exact fraction.1.1
        have fractional := (runEnd_correct right digitByte (integerStop + 1) limit (by omega)).lower
        omega
      · omega
    have exponentEq : hasExponent left mantissaStop limit = hasExponent right mantissaStop limit := by
      by_cases room : mantissaStop < limit
      · simp [hasExponent, room, coherent mantissaStop mantissaLower room]
      · simp [hasExponent, room]
    have signEq : hasSign left (mantissaStop + 1) limit = hasSign right (mantissaStop + 1) limit := by
      by_cases room : mantissaStop + 1 < limit
      · simp [hasSign, room, coherent (mantissaStop + 1) (by omega) room]
      · simp [hasSign, room]
    rw [exponentEq, signEq]

theorem numericEnd_congr_slice (left right : ByteSource) (start limit : Nat) (valid : start < limit)
    (coherent : ∀ i, start ≤ i → i < limit → left i = right i) :
    numericEnd left start limit = numericEnd right start limit := by
  unfold numericEnd
  rw [numericTail_congr_slice left right start limit valid coherent]
  have tail := (numericTail_bounds right start limit valid).1
  exact runEnd_congr_slice left right wordByte _ limit (fun i lo hi => coherent i (by omega) hi)

theorem punctuationEnd_congr_slice (left right : ByteSource) (start limit : Nat)
    (valid : start < limit) (coherent : ∀ i, start ≤ i → i < limit → left i = right i) :
    punctuationEnd left start limit = punctuationEnd right start limit := by
  have first := coherent start (Nat.le_refl _) valid
  have pairEq : pairAt left start limit = pairAt right start limit := by
    by_cases room : start + 1 < limit
    · simp [pairAt, room, first, coherent _ (by omega : start ≤ start + 1) room]
    · simp [pairAt, room]
  have dotsEq : dotsAt left start limit = dotsAt right start limit := by
    by_cases room : start + 2 < limit
    · simp [dotsAt, room, first, coherent (start + 1) (by omega) (by omega : start + 1 < limit),
        coherent (start + 2) (by omega) room]
    · simp [dotsAt, room]
  simp [punctuationEnd, pairEq, dotsEq]

theorem lexemeEnd_congr_slice (left right : ByteSource) (start limit : Nat)
    (valid : start ≤ limit) (coherent : ∀ i, start ≤ i → i < limit → left i = right i) :
    lexemeEnd left start limit = lexemeEnd right start limit := by
  by_cases eof : start = limit
  · simp [lexemeEnd, eof]
  · have nonempty : start < limit := by omega
    have first := coherent start (Nat.le_refl _) nonempty
    have ordinaryEq : unsupportedStart left start limit = unsupportedStart right start limit := by
      by_cases room : start + 1 < limit
      · simp [unsupportedStart, room, first, coherent _ (by omega : start ≤ start + 1) room]
      · simp [unsupportedStart, room, first]
    have wordEq := runEnd_congr_slice left right wordByte (start + 1) limit
      (fun i lo hi => coherent i (by omega) hi)
    simp [lexemeEnd, eof, ordinaryEq, first, wordEq,
      numericEnd_congr_slice left right start limit nonempty coherent,
      punctuationEnd_congr_slice left right start limit nonempty coherent]

theorem lexemeEnd_congr (left right : ByteSource) (start limit : Nat)
    (valid : start ≤ limit) (coherent : ∀ i < limit, left i = right i) :
    lexemeEnd left start limit = lexemeEnd right start limit :=
  lexemeEnd_congr_slice left right start limit valid (fun i _ hi => coherent i hi)

/-- Tokenization on the supported paths depends only on the bytes in the
bounded source view, including punctuation and numeric lookahead. A driver
whose windows supply those bytes therefore produces the same modeled scan
independently of window placement and contents beyond the source limit. -/
theorem scanRange_congr_slice (left right : ByteSource) (start limit : Nat)
    (coherent : ∀ i, start ≤ i → i < limit → left i = right i) :
    scanRange left start limit = scanRange right start limit := by
  by_cases valid : start ≤ limit
  · let first := runEnd right whitespace start limit
    have skipEq := runEnd_congr_slice left right whitespace start limit coherent
    have layout := runEnd_correct right whitespace start limit valid
    have lower : start ≤ first := layout.lower
    have commentEq : startsComment left first limit = startsComment right first limit := by
      by_cases room : first + 1 < limit
      · simp [startsComment, room, coherent first lower (by omega : first < limit),
          coherent (first + 1) (by omega) room]
      · simp [startsComment, room]
    have tokenEq := lexemeEnd_congr_slice left right first limit layout.upper
      (fun i lo hi => coherent i (Nat.le_trans lower lo) hi)
    simp [scanRange, show ¬ start > limit by omega, skipEq, commentEq, tokenEq, first]
  · simp [scanRange, show start > limit by omega]

theorem scanRange_congr (left right : ByteSource) (start limit : Nat)
    (coherent : ∀ i < limit, left i = right i) :
    scanRange left start limit = scanRange right start limit :=
  scanRange_congr_slice left right start limit (fun i _ hi => coherent i hi)

/-- `Token = U64` puts the starting offset in its low half and the exclusive
end in its high half. -/
def pack (span : Span) : UInt64 := UInt64.ofNat (span.first + 4294967296 * span.stop)

def unpack (token : UInt64) : Span :=
  ⟨token.toNat % 4294967296, token.toNat / 4294967296⟩

/-- Neither endpoint is truncated when the driver supplies U32 offsets. -/
theorem unpack_pack (span : Span) (firstFits : span.first < 4294967296)
    (stopFits : span.stop < 4294967296) : unpack (pack span) = span := by
  have combined : span.first + 4294967296 * span.stop < UInt64.size := by
    change span.first + 4294967296 * span.stop < 18446744073709551616
    omega
  have value : (pack span).toNat = span.first + 4294967296 * span.stop := by
    simp [pack, Nat.mod_eq_of_lt combined]
  cases span with
  | mk first stop =>
    change first < 4294967296 at firstFits
    change stop < 4294967296 at stopFits
    unfold unpack
    rw [value]
    change (⟨(first + 4294967296 * stop) % 4294967296,
      (first + 4294967296 * stop) / 4294967296⟩ : Span) = ⟨first, stop⟩
    congr 1 <;> omega

/-- The production `guard_spelling` check is a whole-token comparison with
these five bytes, without relying on a separate keyword token class. -/
theorem guard_spelling (source : ByteSource) (span : Span) :
    spells source span "guard" =
      (decide (span.stop - span.first = 5) && source span.first == 103 &&
        source (span.first + 1) == 117 && source (span.first + 2) == 97 &&
        source (span.first + 3) == 114 && source (span.first + 4) == 100) := by
  by_cases length : span.stop - span.first = 5
  · have bytes : "guard".toUTF8.data.toList = [103, 117, 97, 114, 100] := by decide +kernel
    unfold spells tokenBytes
    rw [bytes, length]
    simp [List.range_succ, Bool.and_assoc]
  · have notSpelled : spells source span "guard" = false := by
      apply Bool.eq_false_iff.mpr
      intro matched
      exact length (spelling_width _ _ _ matched)
    simp [length, notSpelled]

/-- Connect the lexer view to the source-window model. Each lookup can start
from a different sound two-window state. Successful refill/read plans supply
the same byte as the logical corpus, so replacement and refills cannot change
this supported scan. -/
theorem scanRange_window_reads (corpus : SourceWindow.Corpus) (start limit : Nat)
    (state : Nat → SourceWindow.State) (replies : Nat → List SourceWindow.Reply)
    (wellFormed : corpus.WellFormed) (within : limit ≤ corpus.lastStop)
    (sound : ∀ i < limit, (state i).Sound corpus)
    (ready : ∀ i < limit, SourceWindow.ReadReady corpus i (state i) (replies i)) :
    scanRange (fun i => ((SourceWindow.read corpus i (state i) (replies i)).map
      SourceWindow.ReadResult.byte).getD 0) start limit =
      scanRange (fun i => (corpus.byte i).getD 0) start limit := by
  apply scanRange_congr
  intro i beforeLimit
  have beforeEOF : i < corpus.lastStop := Nat.lt_of_lt_of_le beforeLimit within
  obtain ⟨result, read, exactByte, _⟩ :=
    SourceWindow.read_correct wellFormed (sound i beforeLimit) beforeEOF (ready i beforeLimit)
  simp [read, exactByte]

end Dewdrop.Lexer
