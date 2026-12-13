import Dewdrop.LexerLayout

/-!
Byte coordinates in `self_host/10_frontend/lexer.dew`. The source passed to
`token_location` is the whole joined package, beginning at zero.
The diagnostic and debugger paths instead locate a file and compute
file-relative columns with additional UTF-8 behavior.
-/
namespace Dewdrop.LexerLocation

open Lexer (Byte ByteSource Span)

def newline (byte : Byte) : Bool := byte == 13 || byte == 10

structure Summary where
  breaks : Nat
  lastStart : Option Nat
  deriving DecidableEq, Repr

private def empty : Summary := ⟨0, none⟩

/-- Prepend a potential line-start event to the already scanned suffix. -/
private def before (tail : Summary) (more : Bool) (start : Option Nat) : Summary :=
  ⟨tail.breaks + more.toNat, tail.lastStart.or start⟩

/-- In the production loop a CRLF pair wholly within the input prefix is
    consumed in one iteration. A terminal CR has its own endpoint. -/
def scan (source : ByteSource) (position limit : Nat) : Summary :=
  if position < limit then
    let ch := source position
    if ch = 13 ∧ position + 1 < limit ∧ source (position + 1) = 10 then
      before (scan source (position + 2) limit) true (some (position + 2))
    else if newline ch then
      before (scan source (position + 1) limit) true (some (position + 1))
    else scan source (position + 1) limit
  else empty
termination_by limit - position

/-- Independent bytewise rule. Every CR or LF updates the last line start.
    Only LF immediately following CR suppresses a line increment. -/
def normalizedScan (source : ByteSource) (position limit : Nat) (previousCR : Bool) : Summary :=
  if position < limit then
    let byte := source position
    let increment := byte == 13 || (byte == 10 && !previousCR)
    let start := if newline byte then some (position + 1) else none
    before (normalizedScan source (position + 1) limit (byte == 13)) increment start
  else empty
termination_by limit - position

private theorem before_none (tail : Summary) : before tail false none = tail := by
  cases tail with
  | mk count start => cases start <;> rfl

private theorem before_crlf (tail : Summary) (position : Nat) :
    before (before tail false (some (position + 2))) true (some (position + 1)) =
      before tail true (some (position + 2)) := by
  cases tail with
  | mk count start => cases start <;> rfl

/-- The preceding-byte flag matters only when this byte is an LF that is
    actually in range. -/
private theorem normalizedScan_flag (source : ByteSource) (position limit : Nat)
    (same : position < limit → source position ≠ 10) :
    normalizedScan source position limit true = normalizedScan source position limit false := by
  rw [normalizedScan.eq_1 source position limit true, normalizedScan.eq_1 source position limit false]
  by_cases inside : position < limit
  · have noLF : (source position == (10 : Byte)) = false := by simpa using same inside
    simp [inside, noLF]
  · simp [inside]

theorem scan_normalized (source : ByteSource) (position limit : Nat) :
    scan source position limit = normalizedScan source position limit false := by
  rw [scan.eq_1 source position limit, normalizedScan.eq_1 source position limit false]
  by_cases inside : position < limit
  · by_cases cr : source position = 13
    · by_cases pair : position + 1 < limit ∧ source (position + 1) = 10
      · simp [inside, cr, pair.1, pair.2, newline]
        rw [normalizedScan.eq_1 source (position + 1) limit true]
        simp [pair.1, pair.2, newline]
        rw [scan_normalized source (position + 2) limit]
        exact (before_crlf _ _).symm
      · have tail := scan_normalized source (position + 1) limit
        have noLF : position + 1 < limit → source (position + 1) ≠ 10 :=
          fun fits lf => pair ⟨fits, lf⟩
        have flags := normalizedScan_flag source (position + 1) limit noLF
        simp [inside, cr, pair, newline, tail, flags]
    · by_cases lf : source position = 10
      · have tail := scan_normalized source (position + 1) limit
        simp [inside, lf, newline, tail]
      · have tail := scan_normalized source (position + 1) limit
        have noCR : (source position == (13 : Byte)) = false := by simpa using cr
        have noLF : (source position == (10 : Byte)) = false := by simpa using lf
        simp [inside, cr, noCR, noLF, newline, tail, before_none]
  · simp [inside]
termination_by limit - position

private theorem normalizedScan_congr (left right : ByteSource) (position limit : Nat) (previousCR : Bool)
    (agree : ∀ i, position ≤ i → i < limit → left i = right i) :
    normalizedScan left position limit previousCR = normalizedScan right position limit previousCR := by
  rw [normalizedScan.eq_1 left position limit previousCR, normalizedScan.eq_1 right position limit previousCR]
  by_cases remaining : position < limit
  · have head := agree position (Nat.le_refl _) remaining
    simp only [remaining, head, ↓reduceIte]
    rw [normalizedScan_congr left right (position + 1) limit (right position == 13)
      fun i lo hi => agree i (by omega) hi]
  · simp only [remaining, ↓reduceIte]
termination_by limit - position

theorem scan_congr (left right : ByteSource) (first limit : Nat)
    (agree : ∀ i, first ≤ i → i < limit → left i = right i) :
    scan left first limit = scan right first limit := by
  rw [scan_normalized, scan_normalized]
  exact normalizedScan_congr left right first limit false agree

/-- View one file with its absolute position translated to relative bytes. -/
def relativeSource (source : ByteSource) (base : Nat) : ByteSource := fun i => source (base + i)

private def translate (base : Nat) (summary : Summary) : Summary :=
  ⟨summary.breaks, summary.lastStart.map (base + ·)⟩

private theorem translate_before (base : Nat) (tail : Summary) (more : Bool) (first : Option Nat) :
    translate base (before tail more first) =
      before (translate base tail) more (first.map (base + ·)) := by
  cases tail with
  | mk count last => cases last <;> cases first <;> rfl

private theorem normalizedScan_shift (source : ByteSource) (base position limit : Nat) (cr : Bool) :
    normalizedScan source (base + position) (base + limit) cr =
      translate base (normalizedScan (relativeSource source base) position limit cr) := by
  rw [normalizedScan.eq_1 source (base + position) (base + limit) cr,
    normalizedScan.eq_1 (relativeSource source base) position limit cr]
  by_cases remaining : position < limit
  · have shifted : base + position < base + limit := by omega
    simp only [remaining, shifted, ↓reduceIte, relativeSource, translate_before, Nat.add_assoc]
    rw [normalizedScan_shift source base (position + 1) limit]
    by_cases nl : newline (source (base + position)) = true <;> simp [nl]
  · have shifted : ¬base + position < base + limit := by omega
    simp only [remaining, shifted, ↓reduceIte]
    rfl
termination_by limit - position

private theorem scan_shift (source : ByteSource) (base position limit : Nat) :
    scan source (base + position) (base + limit) =
      translate base (scan (relativeSource source base) position limit) := by
  rw [scan_normalized, scan_normalized]
  exact normalizedScan_shift source base position limit false

private def prevCR (source : ByteSource) (base position : Nat) : Bool :=
  decide (base < position) && source (position - 1) == 13

/-- A CR counts, as does an LF unless the previous byte within this file
    or prefix was CR. This is a pointwise predicate on absolute offsets. -/
def startsLine (source : ByteSource) (base position : Nat) : Bool :=
  source position == 13 || (source position == 10 && !prevCR source base position)

def breakCount (source : ByteSource) (base limit : Nat) : Nat :=
  ((List.range' base (limit - base)).filter (startsLine source base)).length

private theorem normalizedScan_count (source : ByteSource) (base position limit : Nat)
    (inPrefix : base ≤ position) :
    (normalizedScan source position limit (prevCR source base position)).breaks =
      ((List.range' position (limit - position)).filter (startsLine source base)).length := by
  rw [normalizedScan.eq_1 source position limit (prevCR source base position)]
  by_cases remaining : position < limit
  · rw [ite_eq_left remaining]
    have length : limit - position = (limit - (position + 1)) + 1 := by omega
    have next : prevCR source base (position + 1) = (source position == 13) := by
      simp [prevCR, show base < position + 1 by omega]
    change (normalizedScan source (position + 1) limit (source position == 13)).breaks +
      (startsLine source base position).toNat = _
    rw [← next, normalizedScan_count source base (position + 1) limit (by omega), length, List.range'_succ]
    cases counted : startsLine source base position <;> simp [counted, Nat.add_comm]
  · rw [ite_eq_right remaining, show limit - position = 0 by omega]
    rfl
termination_by limit - position

theorem scan_break_count (source : ByteSource) (base limit : Nat) :
    (scan source base limit).breaks = breakCount source base limit := by
  have noPrevious : prevCR source base base = false := by simp [prevCR]
  rw [scan_normalized, ← noPrevious]
  exact normalizedScan_count source base base limit (Nat.le_refl _)

inductive LastBreak (source : ByteSource) (first limit : Nat) : Option Nat → Prop where
  | absent (missing : ∀ i, first ≤ i → i < limit → newline (source i) = false) :
      LastBreak source first limit none
  | present (start : Nat) (lower : first < start) (upper : start ≤ limit)
      (newlineByte : newline (source (start - 1)) = true)
      (greatest : ∀ i, first ≤ i → i < limit → newline (source i) = true → i + 1 ≤ start) :
      LastBreak source first limit (some start)

private theorem normalizedScan_last (source : ByteSource) (first limit : Nat) (previousCR : Bool) :
    LastBreak source first limit (normalizedScan source first limit previousCR).lastStart := by
  rw [normalizedScan.eq_1 source first limit previousCR]
  by_cases remaining : first < limit
  · rw [ite_eq_left remaining]
    change LastBreak source first limit (((normalizedScan source (first + 1) limit
      (source first == 13)).lastStart).or (if newline (source first) then some (first + 1) else none))
    have tail := normalizedScan_last source (first + 1) limit (source first == 13)
    generalize (normalizedScan source (first + 1) limit (source first == 13)).lastStart = found at tail ⊢
    cases tail with
    | absent missing =>
      change LastBreak source first limit (if newline (source first) then some (first + 1) else none)
      cases head : newline (source first)
      · refine .absent ?_
        intro i lo hi
        by_cases initial : i = first
        · simpa only [initial] using head
        · exact missing i (by omega) hi
      · refine .present (first + 1) (by omega) (by omega) (by simpa using head) ?_
        intro i lo hi isBreak
        by_cases initial : i = first
        · omega
        · have exclude := missing i (by omega) hi
          simp [isBreak] at exclude
    | present last lower upper byte greatest =>
      change LastBreak source first limit (some last)
      refine .present last (by omega) upper byte ?_
      intro i lo hi isBreak
      by_cases initial : i = first
      · omega
      · exact greatest i (by omega) hi isBreak
  · rw [ite_eq_right remaining]
    exact .absent (fun _ lo hi => by omega)
termination_by limit - first

theorem scan_last_break (source : ByteSource) (base limit : Nat) :
    LastBreak source base limit (scan source base limit).lastStart := by
  rw [scan_normalized]
  exact normalizedScan_last source base limit false

/-- Package coordinates use base zero. File-relative byte coordinates use
    the selected file's start as their base. Both are one-based. -/
def locationFrom (source : ByteSource) (base position : Nat) : Nat × Nat :=
  let summary := scan source base position
  (summary.breaks + 1, position - summary.lastStart.getD base + 1)

def tokenLocation (source : ByteSource) (position : Nat) : Nat × Nat :=
  locationFrom source 0 position

theorem locationFrom_congr (left right : ByteSource) (base position : Nat)
    (agree : ∀ i, base ≤ i → i < position → left i = right i) :
    locationFrom left base position = locationFrom right base position := by
  simp only [locationFrom, scan_congr left right base position agree]

theorem locationFrom_translate (source : ByteSource) (base position : Nat) :
    locationFrom source base (base + position) = tokenLocation (relativeSource source base) position := by
  have same := scan_shift source base 0 position
  rw [Nat.add_zero] at same
  unfold tokenLocation locationFrom
  rw [same]
  generalize scan (relativeSource source base) 0 position = summary
  obtain ⟨count, last⟩ := summary
  cases last <;> simp [translate] <;> omega

/-- The producer's carried line number and absolute start of the current
    line. Its terminal column uses the requested exclusive prefix end. -/
def locationLoop (source : ByteSource) (position limit line lineStart : Nat) : Nat × Nat :=
  if position < limit then
    let ch := source position
    if ch = 13 ∧ position + 1 < limit ∧ source (position + 1) = 10 then
      locationLoop source (position + 2) limit (line + 1) (position + 2)
    else if newline ch then
      locationLoop source (position + 1) limit (line + 1) (position + 1)
    else locationLoop source (position + 1) limit line lineStart
  else (line, limit - lineStart + 1)
termination_by limit - position

private theorem locationLoop_more (tail : Summary) (limit line oldStart newStart : Nat) :
    (line + 1 + tail.breaks, limit - tail.lastStart.getD newStart + 1) =
      (line + (before tail true (some newStart)).breaks,
        limit - (before tail true (some newStart)).lastStart.getD oldStart + 1) := by
  cases tail with
  | mk count last => cases last <;> simp [before] <;> omega

theorem locationLoop_summary (source : ByteSource) (position limit line lineStart : Nat) :
    let summary := scan source position limit
    locationLoop source position limit line lineStart =
      (line + summary.breaks, limit - summary.lastStart.getD lineStart + 1) := by
  dsimp only
  rw [locationLoop.eq_1 source position limit line lineStart, scan.eq_1 source position limit]
  by_cases remaining : position < limit
  · simp only [remaining, ↓reduceIte]
    by_cases pair : source position = 13 ∧ position + 1 < limit ∧ source (position + 1) = 10
    · simp only [pair]
      rw [locationLoop_summary source (position + 2) limit (line + 1) (position + 2)]
      exact locationLoop_more _ _ _ _ _
    · simp only [pair, ↓reduceIte]
      cases white : newline (source position)
      · simp only [Bool.false_eq_true, ↓reduceIte]
        exact locationLoop_summary source (position + 1) limit line lineStart
      · simp only [↓reduceIte]
        rw [locationLoop_summary source (position + 1) limit (line + 1) (position + 1)]
        exact locationLoop_more _ _ _ _ _
  · simp [remaining, empty]
termination_by limit - position

theorem tokenLocation_loop (source : ByteSource) (position : Nat) :
    tokenLocation source position = locationLoop source 0 position 1 0 := by
  rw [locationLoop_summary]
  simp [tokenLocation, locationFrom, Nat.add_comm]

theorem locationFrom_spec (source : ByteSource) (base position : Nat) :
    (locationFrom source base position).1 = breakCount source base position + 1 ∧
      let last := (scan source base position).lastStart
      LastBreak source base position last ∧
        (locationFrom source base position).2 = position - last.getD base + 1 := by
  exact ⟨congrArg (· + 1) (scan_break_count _ _ _), scan_last_break _ _ _, rfl⟩

theorem locationFrom_bounds (source : ByteSource) (base position : Nat) :
    1 ≤ (locationFrom source base position).1 ∧
    (locationFrom source base position).1 ≤ position - base + 1 ∧
    1 ≤ (locationFrom source base position).2 ∧
    (locationFrom source base position).2 ≤ position - base + 1 := by
  have count : breakCount source base position ≤ position - base := by
    simpa [breakCount] using List.length_filter_le (startsLine source base)
      (List.range' base (position - base))
  obtain ⟨number, last, column⟩ := locationFrom_spec source base position
  generalize (scan source base position).lastStart = found at last column
  cases last with
  | absent _ => simp only [Option.getD_none] at column; omega
  | present _ lower _ _ _ => simp only [Option.getD_some] at column; omega

/-- The one-based coordinates fit U32 even after a last-byte line break,
    because the driver reserves U32_MAX as a source offset sentinel. -/
theorem locationFrom_wordFits (source : ByteSource) (base position : Nat)
    (admitted : position < 2^32 - 1) :
    (locationFrom source base position).1 < 2^32 ∧
      (locationFrom source base position).2 < 2^32 := by
  obtain ⟨_, line, _, column⟩ := locationFrom_bounds source base position
  omega

/-- The actual helper tests the gap before the token's first offset. On
    inverted inputs its portable line helper returns the starting offset. -/
def lineBefore (source : ByteSource) (start : Nat) (token : Span) : Bool :=
  start != token.first && LexerLayout.lineEnd source start token.first != token.first

theorem lineBefore_forward (source : ByteSource) (start : Nat) (token : Span)
    (ordered : start ≤ token.first) :
    lineBefore source start token = true ↔
      ∃ i, start ≤ i ∧ i < token.first ∧ newline (source i) = true := by
  have line := LexerLayout.lineEnd_correct source start token.first ordered
  constructor
  · intro found
    have parts : start ≠ token.first ∧ LexerLayout.lineEnd source start token.first ≠ token.first := by
      simpa [lineBefore] using found
    have unequal := parts.2
    have inside : LexerLayout.lineEnd source start token.first < token.first := by
      have := line.upper
      omega
    have stop := line.stopped inside
    refine ⟨_, line.lower, inside, ?_⟩
    by_cases lf : source (LexerLayout.lineEnd source start token.first) = 10
    · simp [newline, lf]
    · have cr : source (LexerLayout.lineEnd source start token.first) = 13 := by
        simpa [LexerLayout.lineByte, lf] using stop
      simp [newline, cr]
  · rintro ⟨i, lower, upper, isBreak⟩
    have startDiff : start ≠ token.first := by omega
    have stopDiff : LexerLayout.lineEnd source start token.first ≠ token.first := by
      intro equal
      have accepted := line.accepted i lower (by omega)
      simp [newline, LexerLayout.lineByte] at accepted isBreak
      rcases accepted with ⟨noLf, noCr⟩
      exact isBreak.elim noCr noLf
    simp [lineBefore, startDiff, stopDiff]

theorem lineBefore_reversed (source : ByteSource) (start : Nat) (token : Span)
    (reversed : token.first < start) : lineBefore source start token = true := by
  have unchanged : LexerLayout.lineEnd source start token.first = start := by
    unfold LexerLayout.lineEnd Lexer.runEnd
    rw [show token.first - start = 0 by omega]
    rfl
  simp [lineBefore, unchanged, show start ≠ token.first by omega]

theorem lineBefore_iff (source : ByteSource) (start : Nat) (token : Span) :
    lineBefore source start token = true ↔ token.first < start ∨
      ∃ i, start ≤ i ∧ i < token.first ∧ newline (source i) = true := by
  by_cases reversed : token.first < start
  · simp [reversed, lineBefore_reversed source start token reversed]
  · simp [reversed, lineBefore_forward source start token (by omega)]

theorem lineBefore_congr (left right : ByteSource) (start : Nat) (token : Span)
    (agree : ∀ i, start ≤ i → i < token.first → left i = right i) :
    lineBefore left start token = lineBefore right start token := by
  simp only [lineBefore, LexerLayout.lineEnd_congr left right start token.first agree]

/-- The parser detects newlines in the skipped bytes, including bytes
    inside a multiline comment. The half-open interval excludes the token
    head, so a newline there does not count as a preceding separator. -/
theorem lineBefore_after_layout (source : ByteSource) (start limit : Nat)
    (token : Span) (range : start ≤ limit) (laidOut : token.first = LexerLayout.layoutEnd source start limit) :
    lineBefore source start token = true ↔
      ∃ i, start ≤ i ∧ i < LexerLayout.layoutEnd source start limit ∧ newline (source i) = true := by
  have forward := (LexerLayout.layoutEnd_bounds source start limit range).1
  rw [lineBefore_forward source start token (laidOut.symm ▸ forward), laidOut]

/-- The location applies to either byte endpoint of any token span,
    independent of the lexeme and the layout that preceded it. -/
theorem tokenSpan_coordinates (source : ByteSource) (token : Span) :
    let begin := tokenLocation source token.first
    let endPosition := tokenLocation source token.stop
    begin.1 = breakCount source 0 token.first + 1 ∧
    endPosition.1 = breakCount source 0 token.stop + 1 ∧
    LastBreak source 0 token.first (scan source 0 token.first).lastStart ∧
    LastBreak source 0 token.stop (scan source 0 token.stop).lastStart := by
  exact ⟨(locationFrom_spec _ _ _).1, (locationFrom_spec _ _ _).1,
    scan_last_break _ _ _, scan_last_break _ _ _⟩

private theorem scan_at_limit (source : ByteSource) (position : Nat) :
    scan source position position = empty := by
  rw [scan.eq_1 source position position]
  simp

/-- A sole CR or LF, including the CR of a pair clipped at this end,
    starts line two, column one. The following byte is outside the prefix. -/
theorem locationFrom_single_newline (source : ByteSource) (position : Nat)
    (endsLine : newline (source position) = true) :
    locationFrom source position (position + 1) = (2, 1) := by
  unfold locationFrom
  rw [scan.eq_1 source position (position + 1)]
  simp [endsLine, scan_at_limit, empty, before]

/-- With both bytes available, the same CRLF counts as one line break,
    and moves the absolute line origin past the LF. -/
theorem locationFrom_crlf_clip (source : ByteSource) (position : Nat)
    (cr : source position = 13) (lf : source (position + 1) = 10) :
    locationFrom source position (position + 1) = (2, 1) ∧
      locationFrom source position (position + 2) = (2, 1) := by
  refine ⟨locationFrom_single_newline source position (by simp [newline, cr]), ?_⟩
  unfold locationFrom
  rw [scan.eq_1 source position (position + 2)]
  have first : position < position + 2 := by omega
  have room : position + 1 < position + 2 := by omega
  simp [first, room, cr, lf, scan_at_limit, empty, before]

def corpusBytes (corpus : SourceWindow.Corpus) : ByteSource := fun i => (corpus.byte i).getD 0

def packageLocation (corpus : SourceWindow.Corpus) (position : Nat) : Nat × Nat :=
  tokenLocation (corpusBytes corpus) position

/-- File-relative byte coordinates, with the virtual separator excluded
    from the file content and EOF retaining its exclusive offset. -/
def fileLocation (corpus : SourceWindow.Corpus) (position : Nat) : Nat × Nat :=
  let file := corpus.sourceAt position
  tokenLocation file.content (position - file.start)

theorem fileLocation_from_package_bytes (corpus : SourceWindow.Corpus) (position : Nat)
    (wellFormed : corpus.WellFormed) (within : position ≤ corpus.lastStop) :
    fileLocation corpus position = locationFrom (corpusBytes corpus) (corpus.sourceAt position).start position := by
  let file := corpus.sourceAt position
  have bounds := SourceWindow.Corpus.sourceAt_bounds wellFormed.2.1
    (by rw [wellFormed.1]; omega) within
  have location : file.start + (position - file.start) = position := by
    change file.start ≤ position ∧ position ≤ file.stop at bounds
    omega
  calc
    fileLocation corpus position =
        tokenLocation (relativeSource (corpusBytes corpus) file.start) (position - file.start) := by
      apply locationFrom_congr
      intro i _ beforeEOF
      change i < position - file.start at beforeEOF
      have prior : file.start + i < file.stop := by
        change file.start ≤ position ∧ position ≤ file.stop at bounds
        omega
      have fileByte := SourceWindow.Corpus.byte_file (position := position) wellFormed.2.1
        (show file.start ≤ file.start + i ∧ file.start + i < file.stop from ⟨by omega, prior⟩)
      simp [relativeSource, corpusBytes, fileByte, file]
    _ = locationFrom (corpusBytes corpus) file.start position := by
      rw [← locationFrom_translate, location]

theorem terminal_newline_column (source : ByteSource) (base position : Nat)
    (inside : base ≤ position) (atBreak : newline (source position) = true) :
    (locationFrom source base (position + 1)).2 = 1 := by
  obtain ⟨_, last, column⟩ := locationFrom_spec source base (position + 1)
  generalize (scan source base (position + 1)).lastStart = found at last column
  cases last with
  | absent missing =>
    have excluded := missing position inside (by omega)
    simp [atBreak] at excluded
  | present start _ upper _ greatest =>
    have right := greatest position inside (by omega) atBreak
    simp only [Option.getD_some] at column
    omega

theorem packageColumn_after_separator (corpus : SourceWindow.Corpus) (separator : Nat)
    (atBoundary : separator = (corpus.sourceAt separator).stop) (within : separator < corpus.lastStop) :
    (packageLocation corpus (separator + 1)).2 = 1 := by
  have lf := SourceWindow.Corpus.byte_separator atBoundary within
  apply terminal_newline_column _ _ _ (by omega)
  simp [corpusBytes, lf, newline]

/-- Virtual LF is a normal byte of the package scanner. It contributes a
    break unless the preceding package byte was CR. -/
theorem separator_starts_line (corpus : SourceWindow.Corpus) (separator : Nat)
    (atBoundary : separator = (corpus.sourceAt separator).stop) (within : separator < corpus.lastStop) :
    startsLine (corpusBytes corpus) 0 separator =
      !(decide (0 < separator) && corpusBytes corpus (separator - 1) == 13) := by
  have lf := SourceWindow.Corpus.byte_separator atBoundary within
  have byte : corpusBytes corpus separator = 10 := by simp [corpusBytes, lf]
  simp [startsLine, byte, prevCR]

end Dewdrop.LexerLocation
