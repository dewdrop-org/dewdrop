import Dewdrop.Lexer

/-! Common control-flow model of the `dh_source_scan_token` wrappers in
`runtime/linux/compiler_hot_paths.S` and `compiler_hot_paths_riscv64.S`.
The linker's compiler-host conditions select these wrappers. The unwrapped
Dew hook returns the slow sentinel, and `scan_range` performs layout and
lexeme scanning itself. This file models the wrappers' branch conditions and
byte accesses. It does not model execution of the assembly instructions. -/
namespace Dewdrop.LexerFast

open Dewdrop.Lexer

inductive Target where
  | x86_64 | riscv64 | other
  deriving DecidableEq

/-- The Linux compiler-host links wrap this hook on x86-64 and RV64 unless
runtime tasks or native debug inspection is enabled. -/
def enabled (linux compilerHost tasks inspect : Bool) (target : Target) : Bool :=
  linux && compilerHost && !tasks && !inspect &&
    (decide (target = .x86_64) || decide (target = .riscv64))

/-- Both wrappers and the unwrapped Dew hook use the same slow result. -/
def slowSentinel : UInt64 := 4294967295

def encodeResult (token : Option Span) : UInt64 := token.elim slowSentinel pack

/-- The `scan_range` caller distinguishes the sentinel by its low U32 half. -/
def decodeResult (raw : UInt64) : Option Span :=
  let span := unpack raw
  if span.first = 4294967295 then none else some span

@[simp] theorem decode_sentinel : decodeResult slowSentinel = none := by decide +kernel

private def whitespaceMask : Nat := (1 <<< 9) ||| (1 <<< 10) ||| (1 <<< 13) ||| (1 <<< 32)

private def maskedWhitespace (byte : Byte) : Bool :=
  decide (byte ≤ 32) && whitespaceMask.testBit byte.toNat

/-- The assembly shift/bit-test accepts exactly the fallback layout bytes. -/
theorem masked_whitespace (byte : Byte) : maskedWhitespace byte = whitespace byte := by
  have checked : (List.range 256).all (fun n =>
      maskedWhitespace (UInt8.ofNat n) == whitespace (UInt8.ofNat n)) = true := by decide +kernel
  have inRange : byte.toNat ∈ List.range 256 := List.mem_range.mpr byte.toBitVec.isLt
  have tested := List.all_eq_true.mp checked byte.toNat inRange
  exact beq_iff_eq.mp (by simpa using tested)

private def assemblyDigit (byte : Byte) : Bool := decide (byte.toUInt32 - 48 ≤ 9)

private def assemblyLetter (byte : Byte) : Bool :=
  decide ((byte.toUInt32 ||| 32) - 97 ≤ 25) || byte == 95

/-- Both assemblies use a U32 subtraction followed by an unsigned bound
check. In RV64 this is expressed by zero-extending the low word. -/
theorem assembly_head_classes (byte : Byte) :
    assemblyDigit byte = digit byte ∧ assemblyLetter byte = letter byte := by
  have checked : (List.range 256).all (fun n =>
      let b := UInt8.ofNat n
      (assemblyDigit b == digit b) && (assemblyLetter b == letter b)) = true := by decide +kernel
  have inRange : byte.toNat ∈ List.range 256 := List.mem_range.mpr byte.toBitVec.isLt
  have tested := List.all_eq_true.mp checked byte.toNat inRange
  simpa using tested

private def pairMask : Nat :=
  (1 <<< 33) ||| (1 <<< 38) ||| (1 <<< 42) ||| (1 <<< 45) ||| (1 <<< 46) |||
  (1 <<< 58) ||| (1 <<< 60) ||| (1 <<< 61) ||| (1 <<< 62)

private def paired (byte : Byte) : Bool :=
  byte == 124 || (decide (byte < 64) && pairMask.testBit byte.toNat)

private def bw (byte : Byte) : Bool := byte == 98 || byte == 119

private def rejectHead (byte : Byte) : Bool :=
  byte == 47 || byte == 39 || byte == 34 || byte == 35

private def finishRun (stop edge limit : Nat) : Option Nat :=
  if stop < edge ∨ edge = limit then some stop else none

private def prefixedLit (source : ByteSource) (first edge : Nat) : Bool :=
  (bw (source first) && decide (first + 1 < edge) && source (first + 1) == 34) ||
    (source first == 98 && decide (first + 1 < edge) && source (first + 1) == 39)

private def fastName (source : ByteSource) (first edge limit : Nat) : Option Nat :=
  if prefixedLit source first edge then none else
  finishRun (runEnd source wordByte (first + 1) edge) edge limit

private def numericSuffix (byte : Byte) : Bool := byte == 117 || byte == 105

private def complexNumeric (byte : Byte) : Bool := byte == 46 || byte == 95 || letter byte

private def fastNumber (source : ByteSource) (first edge limit : Nat) : Option Nat :=
  let stop := runEnd source digit (first + 1) edge
  if stop = edge then finishRun stop edge limit else
  let next := source stop
  if numericSuffix next then
    finishRun (runEnd source wordByte (stop + 1) edge) edge limit
  else if complexNumeric next then none
  else some stop

private def fastPunctuation (source : ByteSource) (first edge limit : Nat) : Option Nat :=
  let head := source first
  if paired head then
    if first + 1 < edge then
      let next := source (first + 1)
      if head == 46 && next == 46 then none else
      some (if pairPunctuation head next then first + 2 else first + 1)
    else if first + 1 = limit then some (first + 1) else none
  else some (first + 1)

/-- The two wrappers scan only to `edge = min windowEnd limit`. -/
def scanInside (source : ByteSource) (start edge limit : Nat) : Option Span :=
  let first := runEnd source whitespace start edge
  if first = edge ∨ rejectHead (source first) then none else
  (if letter (source first) then fastName source first edge limit
    else if digit (source first) then fastNumber source first edge limit
    else fastPunctuation source first edge limit).map fun stop => ⟨first, stop⟩

private theorem sameMaximal {source : ByteSource} {accept : Byte → Bool} {first limit a b : Nat}
    (one : MaximalRun source accept first limit a) (two : MaximalRun source accept first limit b) : a = b :=
  Nat.le_antisymm (two.longest one.upper one.accepted) (one.longest two.upper two.accepted)

/-- Once the clipped run observes a delimiter, extending the source range
cannot change its endpoint. -/
theorem runEnd_past_delimiter (source : ByteSource) (accept : Byte → Bool) (first edge limit : Nat)
    (ordered : first ≤ edge) (clipped : edge ≤ limit)
    (delimiter : runEnd source accept first edge < edge) :
    runEnd source accept first edge = runEnd source accept first limit := by
  have localRun := runEnd_correct source accept first edge ordered
  have fullRun := runEnd_correct source accept first limit (by omega)
  exact sameMaximal
    ⟨localRun.lower, Nat.le_trans localRun.upper clipped, localRun.accepted,
      fun _ => localRun.stopped delimiter⟩ fullRun

private theorem finishRun_correct (source : ByteSource) (accept : Byte → Bool)
    (first edge limit stop : Nat) (ordered : first ≤ edge) (clipped : edge ≤ limit)
    (found : finishRun (runEnd source accept first edge) edge limit = some stop) :
    runEnd source accept first limit = stop := by
  unfold finishRun at found
  split at found
  · rename_i allowed
    simp only [Option.some.injEq] at found
    rcases allowed with delimiter | atEOF
    · exact (runEnd_past_delimiter source accept first edge limit ordered clipped delimiter).symm.trans found
    · simpa [atEOF] using found
  · contradiction

private theorem checkedByte (property : Byte → Prop) [DecidablePred property]
    (checked : (List.range 256).all (fun n => decide (property (UInt8.ofNat n))) = true)
    (byte : Byte) : property byte := by
  have inRange : byte.toNat ∈ List.range 256 := List.mem_range.mpr byte.toBitVec.isLt
  exact of_decide_eq_true (by simpa using List.all_eq_true.mp checked byte.toNat inRange)

private def baseMarker (byte : Byte) : Bool :=
  (byte ||| 32) == 120 || (byte ||| 32) == 98

private theorem digit_no_base (byte : Byte) (head : digit byte = true) : baseMarker byte = false :=
  checkedByte (fun b => digit b = true → baseMarker b = false) (by decide +kernel) byte head

private theorem digit_head (byte : Byte) (head : digit byte = true) :
    letter byte = false ∧ rejectHead byte = false ∧ bw byte = false :=
  checkedByte (fun b => digit b = true → letter b = false ∧ rejectHead b = false ∧ bw b = false)
    (by decide +kernel) byte head

private theorem suffix_is_word (byte : Byte) (suffix : numericSuffix byte = true) : wordByte byte = true :=
  checkedByte (fun b => numericSuffix b = true → wordByte b = true) (by decide +kernel) byte suffix

private theorem accepted_numeric_follower (byte : Byte)
    (allowed : numericSuffix byte = true ∨ complexNumeric byte = false) :
    baseMarker byte = false ∧ byte ≠ 95 ∧ byte ≠ 46 ∧ byte ≠ 101 ∧ byte ≠ 69 :=
  checkedByte (fun b => (numericSuffix b = true ∨ complexNumeric b = false) →
    baseMarker b = false ∧ b ≠ 95 ∧ b ≠ 46 ∧ b ≠ 101 ∧ b ≠ 69)
    (by decide +kernel) byte allowed

private theorem runEnd_stops (source : ByteSource) (accept : Byte → Bool) (first limit : Nat)
    (ordered : first ≤ limit) (noByte : first = limit ∨ accept (source first) = false) :
    runEnd source accept first limit = first := by
  have run := runEnd_correct source accept first limit ordered
  apply Nat.le_antisymm _ run.lower
  rcases noByte with eof | delimiter
  · simpa only [← eof] using run.upper
  · have noMore : ¬ first < runEnd source accept first limit := by
      intro more
      simpa only [delimiter, Bool.false_eq_true] using run.accepted first (Nat.le_refl first) more
    omega

private theorem runEnd_consumes (source : ByteSource) (accept : Byte → Bool) (first limit : Nat)
    (room : first < limit) (head : accept (source first) = true) :
    runEnd source accept first limit = runEnd source accept (first + 1) limit := by
  have tail := runEnd_correct source accept (first + 1) limit (by omega)
  refine sameMaximal (runEnd_correct source accept first limit (by omega))
    ⟨by have := tail.lower; omega, tail.upper, ?_, tail.stopped⟩
  intro i lower upper
  by_cases atHead : i = first
  · simpa only [atHead] using head
  · exact tail.accepted i (by omega) upper

/-- If a decimal digit run ends at EOF or an admitted follower, none of
the fallback lexer's base, separator, fractional or exponent branches can
change the start of its final word run. -/
private theorem numericTail_of_digits (source : ByteSource) (first limit stop : Nat)
    (room : first < limit) (digits : MaximalRun source digit (first + 1) limit stop)
    (follower : stop < limit →
      numericSuffix (source stop) = true ∨ complexNumeric (source stop) = false) :
    numericTail source first limit = stop := by
  have integerStop : runEnd source digitByte (first + 1) limit = stop := by
    refine sameMaximal (runEnd_correct source digitByte (first + 1) limit (by omega))
      ⟨digits.lower, digits.upper, ?_, ?_⟩
    · intro i lo hi
      simp [digitByte, digits.accepted i lo hi]
    · intro present
      have clean := accepted_numeric_follower _ (follower present)
      simp [digitByte, digits.stopped present, clean.2.1]
  have noBase : (source first == 48 && decide (first + 1 < limit) &&
      baseMarker (source (first + 1))) = false := by
    by_cases next : first + 1 < limit
    · by_cases same : first + 1 = stop
      · have clean := accepted_numeric_follower _ (follower (by omega))
        simp [same, clean.1]
      · have lower := digits.lower
        have marker := digit_no_base _ (digits.accepted (first + 1) (by omega) (by omega))
        simp [marker]
    · simp [next]
  have noFraction : (decide (stop + 1 < limit) && source stop == 46 &&
      digit (source (stop + 1))) = false := by
    by_cases next : stop + 1 < limit
    · have clean := accepted_numeric_follower _ (follower (by omega))
      simp [clean.2.2.1]
    · simp [next]
  have noExponent : (decide (stop < limit) &&
      (source stop == 101 || source stop == 69)) = false := by
    by_cases next : stop < limit
    · have clean := accepted_numeric_follower _ (follower next)
      simp [clean.2.2.2.1, clean.2.2.2.2]
    · simp [next]
  change (if source first == 48 && decide (first + 1 < limit) && baseMarker (source (first + 1))
    then first + 2 else
    let i := runEnd source digitByte (first + 1) limit
    let m := if decide (i + 1 < limit) && source i == 46 && digit (source (i + 1))
      then runEnd source digitByte (i + 1) limit else i
    if decide (m < limit) && (source m == 101 || source m == 69) then
      if decide (m + 1 < limit) && (source (m + 1) == 43 || source (m + 1) == 45)
      then m + 2 else m + 1
    else m) = stop
  simp only [noBase, Bool.false_eq_true, ite_false, integerStop, noFraction, noExponent]

/-- Successful numeric branches have the same extent as `numeric_end`,
even when a suffix contains text the parser will subsequently reject. -/
theorem fastNumber_correct (source : ByteSource) (first edge limit stop : Nat)
    (room : first < edge) (clipped : edge ≤ limit)
    (found : fastNumber source first edge limit = some stop) :
    numericEnd source first limit = stop := by
  let cut := runEnd source digit (first + 1) edge
  have localRun : MaximalRun source digit (first + 1) edge cut :=
    runEnd_correct source digit (first + 1) edge (by omega)
  have upper := localRun.upper
  change (if cut = edge then finishRun cut edge limit else
    if numericSuffix (source cut) then finishRun (runEnd source wordByte (cut + 1) edge) edge limit
    else if complexNumeric (source cut) then none else some cut) = some stop at found
  by_cases atEdge : cut = edge
  · have atEOF : edge = limit := by
      by_cases same : edge = limit
      · exact same
      · simp [atEdge, finishRun, same] at found
    have endpoint : edge = stop := by
      simpa [atEdge, finishRun, atEOF] using found
    have digits : MaximalRun source digit (first + 1) limit limit := by
      simpa only [atEdge, atEOF] using localRun
    have tail := numericTail_of_digits source first limit limit (by omega) digits (by
      intro impossible
      omega)
    rw [numericEnd, tail, runEnd_stops _ _ _ _ (Nat.le_refl _) (.inl rfl)]
    omega
  · have delimiter : cut < edge := by omega
    have digits : MaximalRun source digit (first + 1) limit cut :=
      ⟨localRun.lower, Nat.le_trans upper clipped, localRun.accepted,
        fun _ => localRun.stopped delimiter⟩
    by_cases suffix : numericSuffix (source cut) = true
    · have accepted : finishRun (runEnd source wordByte (cut + 1) edge) edge limit = some stop := by
        simpa [atEdge, suffix] using found
      rw [numericEnd, numericTail_of_digits source first limit cut (by omega) digits (fun _ => .inl suffix),
        runEnd_consumes _ _ _ _ (by omega) (suffix_is_word _ suffix)]
      exact finishRun_correct source wordByte (cut + 1) edge limit stop (by omega) clipped accepted
    · have clean : complexNumeric (source cut) = false := by
        cases complex : complexNumeric (source cut)
        · rfl
        · simp [atEdge, suffix, complex] at found
      have endpoint : cut = stop := by
        simpa [atEdge, suffix, clean] using found
      have notWord : wordByte (source cut) = false := by
        unfold complexNumeric at clean
        simp only [Bool.or_eq_false_iff, beq_eq_false_iff_ne] at clean
        simp [wordByte, digitByte, digits.stopped (by omega), clean.1.2, clean.2]
      rw [numericEnd, numericTail_of_digits source first limit cut (by omega) digits (fun _ => .inr clean),
        runEnd_stops _ _ _ _ (by omega) (.inr notWord), endpoint]

private def slowUnsupported (source : ByteSource) (first limit : Nat) : Bool :=
  source first == 39 || source first == 34 ||
    ((source first == 98 || source first == 119) && decide (first + 1 < limit) && source (first + 1) == 34) ||
    (source first == 98 && decide (first + 1 < limit) && source (first + 1) == 39) ||
    (source first == 35 && decide (first + 8 ≤ limit))

private theorem allowedBytes (source : ByteSource) (first edge limit : Nat)
    (notRejected : rejectHead (source first) = false)
    (noQuote : prefixedLit source first edge = false)
    (look : first + 1 < limit → bw (source first) = true → first + 1 < edge) :
    slowUnsupported source first limit = false := by
  have head : source first ≠ 39 ∧ source first ≠ 34 ∧ source first ≠ 35 := by
    simp [rejectHead] at notRejected
    exact ⟨notRejected.1.1.2, notRejected.1.2, notRejected.2⟩
  by_cases room : first + 1 < limit
  · by_cases bwHead : bw (source first) = true
    · have edgeRoom := look room bwHead
      simp only [prefixedLit, bwHead, edgeRoom, decide_true, Bool.true_and,
        Bool.or_eq_false_iff, Bool.and_eq_false_iff, beq_eq_false_iff_ne] at noQuote
      have notQuote : source (first + 1) ≠ 34 := noQuote.1
      by_cases isB : source first = 98
      · have notChar : source (first + 1) ≠ 39 := by
          simpa [isB] using noQuote.2
        simp [slowUnsupported, head, notQuote, notChar]
      · simp [slowUnsupported, head, notQuote, isB]
    · simp [bw] at bwHead
      simp [slowUnsupported, head, bwHead]
  · simp [slowUnsupported, head, room]

private theorem fastName_correct (source : ByteSource) (first edge limit stop : Nat)
    (nonempty : first < edge) (clipped : edge ≤ limit)
    (notRejected : rejectHead (source first) = false)
    (head : letter (source first) = true)
    (found : fastName source first edge limit = some stop) :
    Lexer.lexemeEnd source first limit = some stop := by
  unfold fastName at found
  split at found
  · contradiction
  · rename_i notQuote
    have noQuote : prefixedLit source first edge = false :=
      Bool.eq_false_iff.mpr notQuote
    have admitted : first + 1 < edge ∨ edge = limit := by
      unfold finishRun at found
      split at found
      · rename_i checked
        have lower := (runEnd_correct source wordByte (first + 1) edge (by omega)).lower
        omega
      · contradiction
    have ordinary := allowedBytes source first edge limit notRejected noQuote (by
      intro actual _
      omega)
    have word := (lexeme_word source first limit (by omega) ordinary head).1
    rw [word, finishRun_correct source wordByte (first + 1) edge limit stop (by omega) clipped found]

private theorem fastNumericLexeme_correct (source : ByteSource) (first edge limit stop : Nat)
    (nonempty : first < edge) (clipped : edge ≤ limit)
    (head : digit (source first) = true)
    (found : fastNumber source first edge limit = some stop) :
    Lexer.lexemeEnd source first limit = some stop := by
  have facts := digit_head _ head
  have notB : source first ≠ 98 := by
    have h := facts.2.2
    simp [bw] at h
    exact h.1
  have noQuote : prefixedLit source first edge = false := by
    simp [prefixedLit, facts.2.2, notB]
  have supported := allowedBytes source first edge limit facts.2.1 noQuote
    (by simp [facts.2.2])
  unfold Lexer.lexemeEnd
  change (if first = limit then some first else if slowUnsupported source first limit then none else
    if digit (source first) then some (numericEnd source first limit) else _) = _
  simp [show first ≠ limit by omega, supported, head,
    fastNumber_correct source first edge limit stop nonempty clipped found]

private def slowPairAt (source : ByteSource) (first limit : Nat) : Bool :=
  paired (source first) && decide (first + 1 < limit) &&
    pairPunctuation (source first) (source (first + 1))

private def slowDotsAt (source : ByteSource) (first limit : Nat) : Bool :=
  source first == 46 && decide (first + 2 < limit) &&
    source (first + 1) == 46 && source (first + 2) == 46

private theorem punctuation_split (source : ByteSource) (first limit : Nat) :
    Lexer.punctuationEnd source first limit =
      if slowPairAt source first limit then first + 2 else
      if slowDotsAt source first limit then first + 3 else first + 1 := rfl

private theorem fastPunctuation_end (source : ByteSource) (first edge limit stop : Nat)
    (nonempty : first < edge) (clipped : edge ≤ limit)
    (found : fastPunctuation source first edge limit = some stop) :
    Lexer.punctuationEnd source first limit = stop := by
  rw [punctuation_split]
  by_cases pp : paired (source first) = true
  · by_cases room : first + 1 < edge
    · have look : first + 1 < limit := by omega
      by_cases dot : (source first == 46 && source (first + 1) == 46) = true
      · simp [fastPunctuation, pp, room, dot] at found
      · have noDots : slowDotsAt source first limit = false := by
          apply Bool.eq_false_iff.mpr
          intro actual
          simp [slowDotsAt] at actual
          apply dot
          simp [actual.1.1.1, actual.1.2]
        simpa [fastPunctuation, pp, room, dot, slowPairAt, look, noDots] using found
    · by_cases eof : first + 1 = limit
      · have noRoom : ¬ limit < edge := by omega
        have noThird : ¬ first + 2 < limit := by omega
        simpa [fastPunctuation, pp, noRoom, eof, slowPairAt, slowDotsAt, noThird] using found
      · simp [fastPunctuation, pp, room, eof] at found
  · have notDot : source first ≠ 46 := by
      intro dot
      apply pp
      rw [dot]
      decide
    simpa [fastPunctuation, pp, slowPairAt, slowDotsAt, notDot] using found

private theorem fastPunctuation_correct (source : ByteSource) (first edge limit stop : Nat)
    (nonempty : first < edge) (clipped : edge ≤ limit)
    (notRejected : rejectHead (source first) = false) (notLetter : letter (source first) = false)
    (notDigit : digit (source first) = false)
    (found : fastPunctuation source first edge limit = some stop) :
    Lexer.lexemeEnd source first limit = some stop := by
  have noBW : bw (source first) = false := by
    apply Bool.eq_false_iff.mpr
    intro head
    simp [bw] at head
    rcases head with eq | eq <;> simp [eq, letter] at notLetter
  have notB : source first ≠ 98 := by
    have h := noBW
    simp [bw] at h
    exact h.1
  have ordinary := allowedBytes source first edge limit notRejected
    (by simp [prefixedLit, noBW, notB]) (by intro _ bound; simp [noBW] at bound)
  have endpoint := fastPunctuation_end source first edge limit stop nonempty clipped found
  unfold Lexer.lexemeEnd
  change (if first = limit then some first else if slowUnsupported source first limit then none else
    if digit (source first) then some (numericEnd source first limit) else
    if letter (source first) then some (runEnd source wordByte (first + 1) limit) else
    some (punctuationEnd source first limit)) = _
  simp [show first ≠ limit by omega, ordinary, notLetter, notDigit, endpoint]

private def slowComment (source : ByteSource) (first limit : Nat) : Bool :=
  decide (first + 1 < limit) && source first == 47 &&
    (source (first + 1) == 47 || source (first + 1) == 42)

/-- Every fast success, including a numeric head, has the exact fallback span. -/
theorem scanInside_correct (source : ByteSource) (start edge limit : Nat) (span : Span)
    (ordered : start ≤ edge) (clipped : edge ≤ limit)
    (found : scanInside source start edge limit = some span) :
    Lexer.scanRange source start limit = some span := by
  let first := runEnd source whitespace start edge
  have bound : first ≤ edge := (runEnd_correct source whitespace start edge ordered).upper
  unfold scanInside at found
  change (if first = edge ∨ rejectHead (source first) then none else _) = some span at found
  split at found
  · contradiction
  · rename_i notRejected
    change (if letter (source first) then fastName source first edge limit
      else if digit (source first) then fastNumber source first edge limit
      else fastPunctuation source first edge limit).map (fun stop => ⟨first, stop⟩) = some span at found
    have quit : first ≠ edge ∧ rejectHead (source first) = false := by simpa using notRejected
    have before : first < edge := by omega
    have layout : first = runEnd source whitespace start limit :=
      runEnd_past_delimiter source whitespace start edge limit ordered clipped before
    have notSlash : source first ≠ 47 := by
      have head := quit.2
      simp [rejectHead] at head
      exact head.1.1.1
    have noComment : slowComment source first limit = false := by simp [slowComment, notSlash]
    unfold Lexer.scanRange
    rw [← layout]
    change (if start > limit then none else if slowComment source first limit then none else
      (Lexer.lexemeEnd source first limit).map fun stop => ⟨first, stop⟩) = some span
    simp only [show ¬ start > limit by omega, ite_false, noComment, Bool.false_eq_true]
    by_cases letterHead : letter (source first) = true
    · simp only [letterHead, ite_true] at found
      cases token : fastName source first edge limit with
      | none => simp [token] at found
      | some stop =>
        simp [token] at found
        subst span
        rw [fastName_correct source first edge limit stop before clipped quit.2 letterHead token]
        rfl
    · have notLetter := Bool.eq_false_iff.mpr letterHead
      simp only [notLetter, Bool.false_eq_true, ite_false] at found
      by_cases digitHead : digit (source first) = true
      · simp only [digitHead, ite_true] at found
        cases token : fastNumber source first edge limit with
        | none => simp [token] at found
        | some stop =>
          simp [token] at found
          subst span
          rw [fastNumericLexeme_correct source first edge limit stop before clipped digitHead token]
          rfl
      · have notDigit := Bool.eq_false_iff.mpr digitHead
        simp only [notDigit, Bool.false_eq_true, ite_false] at found
        cases token : fastPunctuation source first edge limit with
        | none => simp [token] at found
        | some stop =>
          simp [token] at found
          subst span
          rw [fastPunctuation_correct source first edge limit stop before clipped quit.2 notLetter notDigit token]
          rfl

private theorem scanInside_before_edge (source : ByteSource) (start edge limit : Nat) (span : Span)
    (ordered : start ≤ edge) (found : scanInside source start edge limit = some span) : span.first < edge := by
  let first := runEnd source whitespace start edge
  have bound : first ≤ edge := (runEnd_correct source whitespace start edge ordered).upper
  unfold scanInside at found
  change (if first = edge ∨ rejectHead (source first) then none else _) = some span at found
  split at found
  · contradiction
  · rename_i notRejected
    have before : first < edge := by have := (not_or.mp notRejected).1; omega
    let token := if letter (source first) then fastName source first edge limit
      else if digit (source first) then fastNumber source first edge limit
      else fastPunctuation source first edge limit
    change token.map (fun stop => ⟨first, stop⟩) = some span at found
    cases accepted : token with
    | none => simp [accepted] at found
    | some stop => simp [accepted] at found; simpa [← found] using before

/-- Packed successes survive the exact low-word sentinel check and
round-trip to the fallback's endpoints. -/
theorem packed_success (source : ByteSource) (start edge limit : Nat) (span : Span)
    (ordered : start ≤ edge) (clipped : edge ≤ limit) (wordLimit : limit ≤ 4294967295)
    (found : scanInside source start edge limit = some span) :
    decodeResult (encodeResult (scanInside source start edge limit)) = some span := by
  have before := scanInside_before_edge source start edge limit span ordered found
  have fallback := scanInside_correct source start edge limit span ordered clipped found
  have stop := (Lexer.scanRange_correct source start limit span fallback).2.2.1
  have roundTrip := unpack_pack span (by omega) (by omega)
  simp [found, encodeResult, decodeResult, roundTrip, show span.first ≠ 4294967295 by omega]

/-- Logical source bytes on either side of the clipped span are irrelevant to
the wrapper. Within the span the wrapper addresses the current window using
its 32-bit offset. -/
def scanView (source : ByteSource) (window : SourceWindow.Window) (start edge : Nat) : ByteSource :=
  fun i => if start ≤ i ∧ i < edge then window.buffer (SourceWindow.wordOffset i window.start) else source i

def corpusView (corpus : SourceWindow.Corpus) : ByteSource := fun i => (corpus.byte i).getD 0

def scanWindow (source : ByteSource) (window : SourceWindow.Window) (start limit : Nat) : Option Span :=
  if start < limit ∧ window.hit start then
    let edge := min (window.start + window.size) limit
    scanInside (scanView source window start edge) start edge limit
  else none

private theorem scanView_sound (corpus : SourceWindow.Corpus) (window : SourceWindow.Window)
    (start limit : Nat) (sound : window.Sound corpus) (fits : corpus.lastStop < 2^32)
    (within : limit ≤ corpus.lastStop) (pending : start < limit) (hit : window.hit start) :
    scanView (corpusView corpus) window start (min (window.start + window.size) limit) = corpusView corpus := by
  have windowEnd : window.start + window.size < 2^32 := Nat.lt_of_le_of_lt sound.1 fits
  have windowStart := (SourceWindow.Window.hit_iff (by omega) windowEnd).mp hit
  funext i
  unfold scanView
  split
  · rename_i inside
    have belowWindow := Nat.lt_of_lt_of_le inside.2 (Nat.min_le_left _ _)
    have belowLimit := Nat.lt_of_lt_of_le inside.2 (Nat.min_le_right _ _)
    have iFits : i < 2^32 := by omega
    have hitI := (SourceWindow.Window.hit_iff iFits windowEnd).mpr ⟨by omega, belowWindow⟩
    have same := SourceWindow.Window.read_correct sound fits iFits hitI
    simp [corpusView, same]
  · rfl

/-- The wrapper's packed sentinel leads to the same fallback even when the
current source window misses the starting byte. -/
theorem window_miss (source : ByteSource) (window : SourceWindow.Window) (start limit : Nat)
    (miss : ¬ window.hit start) : encodeResult (scanWindow source window start limit) = slowSentinel := by
  simp [scanWindow, miss, encodeResult]

/-- Reaching the clipped limit while skipping whitespace always requests
fallback, even when the clip equals the complete source range. -/
theorem layout_reaches_clip (source : ByteSource) (start edge limit : Nat)
    (layout : runEnd source whitespace start edge = edge) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  simp [scanInside, layout, encodeResult]

/-- A slash, quote, or hash at the first non-layout byte always requests the
fallback. In particular the fast wrapper does not itself scan comments. -/
theorem rejected_head (source : ByteSource) (start edge limit : Nat)
    (rejected : rejectHead (source (runEnd source whitespace start edge)) = true) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  simp [scanInside, rejected, encodeResult]

/-- A word still accepting bytes at a genuine window split requests fallback.
The fallback is allowed to read the next window and finish the word there. -/
theorem word_reaches_split (source : ByteSource) (start edge limit : Nat)
    (split : edge < limit) (head : letter (source (runEnd source whitespace start edge)) = true)
    (tail : runEnd source wordByte (runEnd source whitespace start edge + 1) edge = edge) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  simp [scanInside, head, fastName, tail, finishRun, Nat.ne_of_lt split, encodeResult]

/-- If punctuation could combine with a byte hidden by the window edge, the
wrapper requests fallback instead of committing a one-byte token. -/
theorem punctuation_reaches_split (source : ByteSource) (start edge limit : Nat)
    (split : edge < limit) (candidate : paired (source (runEnd source whitespace start edge)) = true)
    (noName : letter (source (runEnd source whitespace start edge)) = false)
    (noNumber : digit (source (runEnd source whitespace start edge)) = false)
    (one : runEnd source whitespace start edge + 1 = edge) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  simp [scanInside, candidate, noName, noNumber, fastPunctuation, one, Nat.ne_of_lt split, encodeResult]

/-- Two visible dots go to the fallback, which decides whether a third dot
forms an ellipsis. -/
theorem double_dot_fallback (source : ByteSource) (start edge limit : Nat)
    (first : source (runEnd source whitespace start edge) = 46)
    (room : runEnd source whitespace start edge + 1 < edge)
    (second : source (runEnd source whitespace start edge + 1) = 46) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  have notEdge : runEnd source whitespace start edge ≠ edge := by omega
  have candidate : paired 46 = true := by decide
  simp [scanInside, notEdge, first, second, room, candidate, rejectHead, digit, letter,
    fastPunctuation, encodeResult]

/-- The visible `b"` and `w"` cases go to the fallback quote scanner. -/
theorem prefixed_quote_fallback (source : ByteSource) (start edge limit : Nat)
    (prefixByte : bw (source (runEnd source whitespace start edge)) = true)
    (room : runEnd source whitespace start edge + 1 < edge)
    (quote : source (runEnd source whitespace start edge + 1) = 34) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  have notEdge : runEnd source whitespace start edge ≠ edge := by omega
  simp [bw] at prefixByte
  rcases prefixByte with head | head <;>
    simp [scanInside, notEdge, head, room, quote, rejectHead, letter, bw, prefixedLit, fastName, encodeResult]

/-- The visible `b'` case goes to the fallback byte-char scanner. -/
theorem prefixed_byte_char_fallback (source : ByteSource) (start edge limit : Nat)
    (head : source (runEnd source whitespace start edge) = 98)
    (room : runEnd source whitespace start edge + 1 < edge)
    (quote : source (runEnd source whitespace start edge + 1) = 39) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  have notEdge : runEnd source whitespace start edge ≠ edge := by omega
  simp [scanInside, notEdge, head, room, quote, rejectHead, letter, bw, prefixedLit, fastName, encodeResult]

/-- A digit run that still reaches the edge of a partial window is not
committed, even if the next window starts with a delimiter. -/
theorem digits_reach_split (source : ByteSource) (start edge limit : Nat)
    (split : edge < limit)
    (headDigit : digit (source (runEnd source whitespace start edge)) = true)
    (tail : runEnd source digit (runEnd source whitespace start edge + 1) edge = edge) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  have head := digit_head _ headDigit
  simp [scanInside, headDigit, head.1, head.2.1, fastNumber, tail, finishRun,
    Nat.ne_of_lt split, encodeResult]

/-- The same split rule applies after the scanner has entered its lowercase
`u`/`i` suffix loop. -/
theorem suffix_reaches_split (source : ByteSource) (start edge limit : Nat)
    (split : edge < limit)
    (headDigit : digit (source (runEnd source whitespace start edge)) = true)
    (room : runEnd source digit (runEnd source whitespace start edge + 1) edge < edge)
    (suffix : let next := source (runEnd source digit (runEnd source whitespace start edge + 1) edge)
      (next == 117 || next == 105) = true)
    (tail : runEnd source wordByte
      (runEnd source digit (runEnd source whitespace start edge + 1) edge + 1) edge = edge) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  have head := digit_head _ headDigit
  by_cases atEdge : runEnd source whitespace start edge = edge
  · exact layout_reaches_clip source start edge limit atEdge
  · simp [scanInside, headDigit, head.1, head.2.1, atEdge, fastNumber,
      Nat.ne_of_lt room, numericSuffix, suffix, tail, finishRun, Nat.ne_of_lt split, encodeResult]

/-- Numbers with a dot, underscore, or a letter other than the immediate `u`
or `i` suffix branch request fallback when that byte is visible. This covers
base prefixes and exponent markers after the decimal-digit run. -/
theorem complex_numeric_fallback (source : ByteSource) (start edge limit : Nat)
    (headName : letter (source (runEnd source whitespace start edge)) = false)
    (headDigit : digit (source (runEnd source whitespace start edge)) = true)
    (headAllowed : rejectHead (source (runEnd source whitespace start edge)) = false)
    (room : runEnd source digit (runEnd source whitespace start edge + 1) edge < edge)
    (notSuffix : let next := source (runEnd source digit (runEnd source whitespace start edge + 1) edge)
      (next == 117 || next == 105) = false)
    (complex : let next := source (runEnd source digit (runEnd source whitespace start edge + 1) edge)
      (next == 46 || next == 95 || letter next) = true) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  have firstBefore : runEnd source whitespace start edge ≠ edge := by
    intro endOfLayout
    rw [endOfLayout] at room
    have endpoint : runEnd source digit (edge + 1) edge = edge + 1 := by
      unfold runEnd
      rw [show edge - (edge + 1) = 0 by omega]
      rfl
    rw [endpoint] at room
    omega
  simp [scanInside, firstBefore, headAllowed, headName, headDigit, fastNumber,
    Nat.ne_of_lt room, numericSuffix, complexNumeric, notSuffix, complex, encodeResult]

/-- A visible decimal point, separator, case-insensitive base marker or
exponent marker invokes the portable scanner after the initial digit run. -/
theorem visible_numeric_follower_fallback (source : ByteSource) (start edge limit : Nat)
    (headDigit : digit (source (runEnd source whitespace start edge)) = true)
    (room : runEnd source digit (runEnd source whitespace start edge + 1) edge < edge)
    (follower : source (runEnd source digit (runEnd source whitespace start edge + 1) edge) ∈
      ([46, 95, 88, 120, 66, 98, 69, 101] : List Byte)) :
    encodeResult (scanInside source start edge limit) = slowSentinel := by
  have head := digit_head _ headDigit
  have marker := checkedByte (fun b : Byte => b ∈ [46, 95, 88, 120, 66, 98, 69, 101] →
    numericSuffix b = false ∧ complexNumeric b = true) (by decide +kernel) _ follower
  exact complex_numeric_fallback source start edge limit head.1 headDigit head.2.1 room
    (by simpa only [numericSuffix] using marker.1)
    (by simpa only [complexNumeric] using marker.2)

/-- Both a same-window success and the split-window fallback take
the token span prescribed by the complete source view. -/
def dispatch (wrapped : Bool) (source : ByteSource) (window : SourceWindow.Window)
    (start limit : Nat) : Option Span :=
  if wrapped then (scanWindow source window start limit).orElse fun _ => Lexer.scanRange source start limit
  else Lexer.scanRange source start limit

theorem dispatch_correct (wrapped : Bool) (corpus : SourceWindow.Corpus) (window : SourceWindow.Window)
    (start limit : Nat) (sound : window.Sound corpus) (fits : corpus.lastStop < 2^32)
    (within : limit ≤ corpus.lastStop) :
    dispatch wrapped (corpusView corpus) window start limit = Lexer.scanRange (corpusView corpus) start limit := by
  cases wrapped
  · rfl
  · simp only [dispatch, ite_true]
    cases token : scanWindow (corpusView corpus) window start limit with
    | none => rfl
    | some span =>
      change some span = _
      unfold scanWindow at token
      split at token
      · rename_i accepted
        obtain ⟨pending, hit⟩ := accepted
        dsimp only at token
        rw [scanView_sound corpus window start limit sound fits within pending hit] at token
        have member := (SourceWindow.Window.hit_iff (by omega) (Nat.lt_of_le_of_lt sound.1 fits)).mp hit
        have startAtClip : start ≤ min (window.start + window.size) limit := by omega
        exact (scanInside_correct _ _ _ _ _ startAtClip (Nat.min_le_right _ _) token).symm
      · contradiction

/-- A wrapper disabled by the platform or compiler-host options simply uses
the fallback. The enabled compiler-host route is covered by the same proof. -/
theorem platform_dispatch_correct (linux compilerHost tasks inspect : Bool) (target : Target)
    (corpus : SourceWindow.Corpus) (window : SourceWindow.Window) (start limit : Nat)
    (sound : window.Sound corpus) (fits : corpus.lastStop < 2^32) (within : limit ≤ corpus.lastStop) :
    dispatch (enabled linux compilerHost tasks inspect target) (corpusView corpus) window start limit =
      Lexer.scanRange (corpusView corpus) start limit :=
  dispatch_correct _ corpus window start limit sound fits within

end Dewdrop.LexerFast
