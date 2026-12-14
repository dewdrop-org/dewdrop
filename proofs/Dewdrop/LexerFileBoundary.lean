import Dewdrop.LexerPriority
import Dewdrop.LexerHost

/-!
Token spans contain no CR or LF, including when the extent scanner finds
a malformed literal. Joined source records have one LF separator, so an
emitted nonempty span belongs to one physical record. Layout is permitted
to span the separator.
-/
namespace Dewdrop.LexerFileBoundary

open Lexer (Byte ByteSource Span MaximalRun digit digitByte letter wordByte runEnd)
open LexerQuotes (newline)

/-- All bytes in a half-open extent are on the same physical line. -/
def OnLine (source : ByteSource) (first stop : Nat) : Prop :=
  ∀ i, first ≤ i → i < stop → newline (source i) = false

private theorem OnLine.one {source : ByteSource} {first : Nat} (clean : newline (source first) = false) :
    OnLine source first (first + 1) := by
  intro i lower upper
  have equal : i = first := by omega
  simpa [equal] using clean

private theorem OnLine.append {source : ByteSource} {first middle stop : Nat}
    (head : OnLine source first middle) (tail : OnLine source middle stop) : OnLine source first stop :=
  fun i lower upper =>
    if reaches : middle ≤ i then tail i reaches upper else head i lower (Nat.lt_of_not_ge reaches)

private theorem OnLine.empty (source : ByteSource) (first : Nat) : OnLine source first first := by
  intro i lower upper
  omega

private theorem rejects_newlines {accept : Byte → Bool} (lf : accept 10 = false)
    (cr : accept 13 = false) {byte : Byte} (selected : accept byte = true) : newline byte = false := by
  by_cases onLF : byte = 10
  · simp [onLF, lf] at selected
  by_cases onCR : byte = 13
  · simp [onCR, cr] at selected
  simp [newline, onLF, onCR]

private theorem run_onLine {source : ByteSource} {accept : Byte → Bool} {first limit stop : Nat}
    (span : MaximalRun source accept first limit stop) (lf : accept 10 = false)
    (cr : accept 13 = false) : OnLine source first stop :=
  fun i lo hi => rejects_newlines lf cr (span.accepted i lo hi)

private theorem literalBody_onLine {source : ByteSource} {delimiter : Byte} {first limit : Nat}
    {result : Nat × Bool} (found : LexerQuotes.FirstStop source delimiter first limit result)
    (delimiterLine : newline delimiter = false) : OnLine source first result.1 := by
  obtain ⟨_, reached, finished⟩ := found
  cases finished with
  | boundary => exact reached.noNewline
  | closing inside matched => exact OnLine.append reached.noNewline (.one (by rw [matched]; exact delimiterLine))
  | line inside notClose newlineHere => exact reached.noNewline

private theorem char_onLine (source : ByteSource) (first limit : Nat) (valid : first < limit)
    (head : source first = 39) : OnLine source first (LexerQuotes.charEnd source first limit).1 :=
  OnLine.append (.one (by simp [head, newline]))
    (literalBody_onLine (LexerQuotes.charEnd_correct source first limit valid) (by decide))

private theorem quote_onLine (source : ByteSource) (first limit : Nat) (valid : first < limit)
    (head : source first = 34) : OnLine source first (LexerQuotes.quoteEnd source first limit).1 :=
  OnLine.append (.one (by simp [head, newline]))
    (literalBody_onLine (LexerQuotes.quoteEnd_correct source first limit valid) (by decide))

private theorem numericTail_onLine (source : ByteSource) (first limit : Nat) (valid : first < limit)
    (head : digit (source first) = true) :
    Lexer.numericTail source first limit ≤ limit ∧ OnLine source first (Lexer.numericTail source first limit) := by
  have headLine : OnLine source first (first + 1) := .one (rejects_newlines (by decide) (by decide) head)
  unfold Lexer.numericTail
  split
  · rename_i base
    change (source first == 48 && decide (first + 1 < limit) &&
      ((source (first + 1) ||| 32) == 120 || (source (first + 1) ||| 32) == 98)) = true at base
    simp only [Bool.and_eq_true] at base
    obtain ⟨⟨_, inside⟩, marker⟩ := base
    have markerLine : newline (source (first + 1)) = false :=
      rejects_newlines (accept := fun b => (b ||| 32) == 120 || (b ||| 32) == 98) (by decide) (by decide) marker
    exact ⟨Nat.succ_le_of_lt (of_decide_eq_true inside), headLine.append (.one markerLine)⟩
  · let intStop := runEnd source digitByte (first + 1) limit
    let fraction := decide (intStop + 1 < limit) && source intStop == 46 && digit (source (intStop + 1))
    let mantissa := if fraction then runEnd source digitByte (intStop + 1) limit else intStop
    let exponent := decide (mantissa < limit) && (source mantissa == 101 || source mantissa == 69)
    let sign := decide (mantissa + 1 < limit) &&
      (source (mantissa + 1) == 43 || source (mantissa + 1) == 45)
    let tail := if exponent then (if sign then mantissa + 2 else mantissa + 1) else mantissa
    change tail ≤ limit ∧ OnLine source first tail
    have whole : MaximalRun source digitByte (first + 1) limit intStop :=
      Lexer.runEnd_correct source digitByte _ _ (by omega)
    have wholeLine : OnLine source first intStop :=
      headLine.append (run_onLine whole (by decide) (by decide))
    have mantissaLine : mantissa ≤ limit ∧ OnLine source first mantissa := by
      by_cases fractional : fraction = true
      · have guard : (decide (intStop + 1 < limit) = true ∧ source intStop = 46) ∧
            digit (source (intStop + 1)) = true := by
          simpa only [fraction, Bool.and_eq_true, beq_iff_eq] using fractional
        have inside : intStop + 1 < limit := of_decide_eq_true guard.1.1
        have dot : OnLine source intStop (intStop + 1) := .one (by simp [guard.1.2, newline])
        have frac := Lexer.runEnd_correct source digitByte (intStop + 1) limit (Nat.le_of_lt inside)
        simpa only [mantissa, ite_eq_left fractional] using
          And.intro frac.upper (wholeLine.append (dot.append (run_onLine frac (by decide) (by decide))))
      · simpa only [mantissa, ite_eq_right fractional] using And.intro whole.upper wholeLine
    by_cases hasExp : exponent = true
    · have guard := hasExp
      simp only [exponent, Bool.and_eq_true] at guard
      obtain ⟨bound, marker⟩ := guard
      have expBound : mantissa < limit := of_decide_eq_true bound
      have expLine : OnLine source first (mantissa + 1) :=
        mantissaLine.2.append (.one (rejects_newlines (accept := fun b => b == 101 || b == 69)
          (by decide) (by decide) marker))
      by_cases signed : sign = true
      · have guard := signed
        simp only [sign, Bool.and_eq_true] at guard
        obtain ⟨bound, marker⟩ := guard
        have signBound : mantissa + 1 < limit := of_decide_eq_true bound
        have signLine : OnLine source (mantissa + 1) (mantissa + 2) :=
          .one (rejects_newlines (accept := fun b => b == 43 || b == 45) (by decide) (by decide) marker)
        simpa only [tail, ite_eq_left hasExp, ite_eq_left signed] using
          And.intro (Nat.succ_le_of_lt signBound) (expLine.append signLine)
      · simpa only [tail, ite_eq_left hasExp, ite_eq_right signed] using
          And.intro (Nat.succ_le_of_lt expBound) expLine
    · simpa only [tail, ite_eq_right hasExp] using mantissaLine

private theorem number_onLine (source : ByteSource) (first limit : Nat) (valid : first < limit)
    (head : digit (source first) = true) : OnLine source first (Lexer.numericEnd source first limit) :=
  (numericTail_onLine source first limit valid head).2.append
    (run_onLine (Lexer.numericEnd_correct source first limit valid).2 (by decide) (by decide))

private theorem word_onLine (source : ByteSource) (first limit : Nat) (valid : first < limit)
    (head : newline (source first) = false) :
    OnLine source first (runEnd source wordByte (first + 1) limit) :=
  OnLine.append (.one head)
    (run_onLine (Lexer.runEnd_correct source wordByte (first + 1) limit (by omega))
      (by decide) (by decide))

private theorem directive_onLine (source : ByteSource) (first limit : Nat) (valid : first < limit)
    (head : newline (source first) = false) :
    OnLine source first (LexerDirectives.directiveEnd source first limit) := by
  unfold LexerDirectives.directiveEnd
  rw [ite_eq_left valid]
  split
  · dsimp only
    split
    · exact word_onLine source first limit valid head
    · exact .one head
  · exact .one head

private theorem pair_second_onLine {first second : Byte} (head : newline first = false)
    (pair : Lexer.pairPunctuation first second = true) : newline second = false := by
  by_cases same : second = first
  · simpa [same] using head
  unfold Lexer.pairPunctuation at pair
  repeat' split at pair
  all_goals simp_all [newline]

private theorem punctuation_onLine (source : ByteSource) (first limit : Nat)
    (head : newline (source first) = false) :
    OnLine source first (Lexer.punctuationEnd source first limit) := by
  unfold Lexer.punctuationEnd
  split
  · rename_i paired
    have found : Lexer.pairPunctuation (source first) (source (first + 1)) = true := by
      change (_ && Lexer.pairPunctuation (source first) (source (first + 1))) = true at paired
      simp only [Bool.and_eq_true] at paired
      exact paired.2
    exact OnLine.append (.one head) (.one (pair_second_onLine head found))
  · split
    · rename_i dots
      change (source first == 46 && decide (first + 2 < limit) &&
        source (first + 1) == 46 && source (first + 2) == 46) = true at dots
      simp only [Bool.and_eq_true, beq_iff_eq] at dots
      exact OnLine.append (.one head) (OnLine.append (.one (by simp [dots.1.2, newline]))
        (.one (by simp [dots.2, newline])))
    · exact .one head

/-- Extent finding preserves the physical line even when the parser will
subsequently reject the token spelling. The input head is after layout. -/
theorem lexeme_onLine (source : ByteSource) (first limit : Nat) (ordered : first ≤ limit)
    (head : first < limit → newline (source first) = false) :
    OnLine source first (LexerComplete.lexemeEnd source first limit) := by
  rw [← LexerPriority.lexemeEnd_eq_complete source first limit ordered]
  unfold LexerPriority.lexemeEnd
  by_cases eof : first = limit
  · rw [ite_eq_left eof]
    exact .empty _ _
  · rw [ite_eq_right eof]
    have inside : first < limit := by omega
    split
    · rename_i char
      exact char_onLine source first limit inside char
    · split
      · rename_i prefChar
        have ⟨_, charInside, quote⟩ := (LexerPriority.prefixedChar_iff source first limit).mp prefChar
        exact OnLine.append (.one (head inside)) (char_onLine source (first + 1) limit charInside quote)
      · split
        · rename_i quoted
          dsimp only
          split
          · rename_i prefixed
            have ⟨_, quoteInside, quote⟩ := (LexerPriority.prefixedQuote_iff source first limit).mp prefixed
            exact OnLine.append (.one (head inside)) (quote_onLine source (first + 1) limit quoteInside quote)
          · rename_i plain
            have quote : source first = 34 := by simpa [plain] using quoted
            exact quote_onLine source first limit inside quote
        · split
          · rename_i number
            exact number_onLine source first limit inside number
          · split
            · exact word_onLine source first limit inside (head inside)
            · split
              · exact directive_onLine source first limit inside (head inside)
              · exact punctuation_onLine source first limit (head inside)

theorem scanRange_onLine (source : ByteSource) (start limit : Nat) (ordered : start ≤ limit) :
    let span := LexerComplete.scanRange source start limit
    OnLine source span.first span.stop := by
  let first := LexerLayout.layoutEnd source start limit
  change OnLine source first (LexerComplete.lexemeEnd source first limit)
  apply lexeme_onLine source first limit (LexerLayout.layoutEnd_bounds source start limit ordered).2
  intro inside
  have stopped : LexerLayout.layoutStep source first limit = none :=
    (LexerLayout.layoutEnd_correct source start limit).2
  have noWhite : Lexer.whitespace (source first) = false := by
    cases white : Lexer.whitespace (source first)
    · rfl
    · have step : LexerLayout.layoutStep source first limit = some (first + 1) :=
        LexerLayout.layoutStep_item.mpr (.space inside white)
      rw [stopped] at step
      contradiction
  by_cases lf : source first = 10
  · simp [Lexer.whitespace, lf] at noWhite
  by_cases cr : source first = 13
  · simp [Lexer.whitespace, cr] at noWhite
  simp [newline, lf, cr]

theorem covers_onLine {source : ByteSource} {start limit : Nat} {spans : List Span}
    (cover : LexerComplete.Covers source limit start spans) (span : Span) (member : span ∈ spans) :
    OnLine source span.first span.stop := by
  induction cover with
  | done => contradiction
  | next ordered scanned _ _ ih =>
    rcases List.mem_cons.mp member with rfl | later
    · have clean := scanRange_onLine source _ limit ordered
      simpa only [scanned] using clean
    · exact ih later

theorem tokens_onLine (source : ByteSource) (start limit : Nat) (ordered : start ≤ limit)
    (span : Span) (member : span ∈ LexerComplete.tokens source start limit) :
    OnLine source span.first span.stop :=
  covers_onLine (LexerComplete.tokens_cover source start limit ordered) span member

theorem OnLine.tokenBytes {source : ByteSource} {span : Span}
    (clean : OnLine source span.first span.stop) :
    ∀ byte ∈ Lexer.tokenBytes source span, byte ≠ 10 ∧ byte ≠ 13 := by
  intro byte member
  obtain ⟨i, inside, rfl⟩ := List.mem_map.mp member
  have bound := List.mem_range.mp inside
  simpa [newline] using clean (span.first + i) (by omega) (by omega)

theorem OnLine.no_separator {corpus : SourceWindow.Corpus} {span : Span} {i : Nat}
    (clean : OnLine (LexerFast.corpusView corpus) span.first span.stop)
    (lower : span.first ≤ i) (upper : i < span.stop) (beforeEOF : i < corpus.lastStop) :
    i ≠ (corpus.sourceAt i).stop := by
  intro atStop
  have separator := SourceWindow.Corpus.byte_separator atStop beforeEOF
  have accepted := clean i lower upper
  simp [LexerFast.corpusView, separator, newline] at accepted

structure WithinRecord (corpus : SourceWindow.Corpus) (span : Span)
    (record : SourceWindow.Source) : Prop where
  member : record ∈ corpus.records
  start : record.start ≤ span.first
  stop : span.stop ≤ record.stop

theorem within_record {corpus : SourceWindow.Corpus} {span : Span}
    (wellFormed : corpus.WellFormed) (nonempty : span.first < span.stop) (limit : span.stop ≤ corpus.lastStop)
    (clean : OnLine (LexerFast.corpusView corpus) span.first span.stop) :
    WithinRecord corpus span (corpus.sourceAt span.first) := by
  let record := corpus.sourceAt span.first
  have bounds := SourceWindow.Corpus.sourceAt_bounds wellFormed.2.1
    (position := span.first) (by rw [wellFormed.1]; omega) (by omega)
  have through : span.stop ≤ record.stop := by
    apply Nat.le_of_not_gt
    intro crosses
    have stable : corpus.sourceAt record.stop = record :=
      SourceWindow.Corpus.sourceAt_same wellFormed.2.1
        (position := span.first) ⟨by simp [record, SourceWindow.Source.stop], Nat.le_refl _⟩
    exact OnLine.no_separator clean bounds.2 crosses (Nat.lt_of_lt_of_le crosses limit)
      (congrArg SourceWindow.Source.stop stable.symm)
  obtain ⟨before, after, partition, _, _⟩ := corpus.sourceAt_lowerBound span.first
  refine ⟨?_, bounds.1, through⟩
  change corpus.sourceAt span.first ∈ corpus.records
  rw [partition]
  simp

/-- On a chained corpus, any byte strictly inside a listed record is
looked up in that very record. -/
theorem sourceAt_of_record {corpus : SourceWindow.Corpus} {record : SourceWindow.Source} {i : Nat}
    (chain : corpus.Chained) (member : record ∈ corpus.records)
    (inside : record.start ≤ i ∧ i < record.stop) : corpus.sourceAt i = record := by
  induction corpus with
  | last source =>
    have equal : record = source := by simpa [SourceWindow.Corpus.records] using member
    exact equal.symm
  | more source tail ih =>
    obtain ⟨next, chainTail⟩ := chain
    rcases List.mem_cons.mp member with rfl | tailMember
    · simp [SourceWindow.Corpus.sourceAt, Nat.le_of_lt inside.2]
    · have selected := ih chainTail tailMember
      have starts := SourceWindow.Corpus.sourceAt_start_ge_first i chainTail
      rw [selected, next] at starts
      have past : ¬i ≤ source.stop := by have := inside.1; omega
      simp [SourceWindow.Corpus.sourceAt, past, selected]

theorem WithinRecord.byte {corpus : SourceWindow.Corpus} {span : Span} {record : SourceWindow.Source}
    (one : WithinRecord corpus span record) (chained : corpus.Chained) {i : Nat}
    (lo : span.first ≤ i) (hi : i < span.stop) :
    corpus.byte i = some (record.content (i - record.start)) := by
  have inside : record.start ≤ i ∧ i < record.stop :=
    ⟨Nat.le_trans one.start lo, Nat.lt_of_lt_of_le hi one.stop⟩
  have selected := sourceAt_of_record chained one.member inside
  have file : (corpus.sourceAt i).start ≤ i ∧ i < (corpus.sourceAt i).stop := by
    rwa [selected]
  simpa only [selected] using SourceWindow.Corpus.byte_file chained (position := i) file

theorem tokens_within_record (corpus : SourceWindow.Corpus) (wellFormed : corpus.WellFormed)
    (start limit : Nat) (ordered : start ≤ limit) (within : limit ≤ corpus.lastStop)
    (span : Span) (member : span ∈ LexerComplete.tokens (LexerFast.corpusView corpus) start limit) :
    WithinRecord corpus span (corpus.sourceAt span.first) := by
  have cover := LexerComplete.tokens_cover (LexerFast.corpusView corpus) start limit ordered
  have bounds := cover.span_bounds span member
  exact within_record wellFormed bounds.2.1 (Nat.le_trans bounds.2.2 within)
    (covers_onLine cover span member)

theorem tokens_unique_record (corpus : SourceWindow.Corpus) (wellFormed : corpus.WellFormed)
    (start limit : Nat) (ordered : start ≤ limit) (within : limit ≤ corpus.lastStop)
    (span : Span) (member : span ∈ LexerComplete.tokens (LexerFast.corpusView corpus) start limit)
    (record : SourceWindow.Source) :
    WithinRecord corpus span record ↔ record = corpus.sourceAt span.first := by
  have cover := LexerComplete.tokens_cover (LexerFast.corpusView corpus) start limit ordered
  have nonempty := (cover.span_bounds span member).2.1
  constructor
  · intro one
    exact (sourceAt_of_record wellFormed.2.1 one.member
      ⟨one.start, Nat.lt_of_lt_of_le nonempty one.stop⟩).symm
  · rintro rfl
    exact tokens_within_record corpus wellFormed start limit ordered within span member

theorem host_within_record (wrapped : Bool) (corpus : SourceWindow.Corpus) (window : SourceWindow.Window)
    (wellFormed : corpus.WellFormed) (sound : window.Sound corpus)
    (start limit : Nat) (ordered : start ≤ limit) (within : limit ≤ corpus.lastStop) :
    let span := Lexer.unpack (LexerHost.scanRange wrapped (LexerFast.corpusView corpus) window start limit)
    span.first < span.stop → WithinRecord corpus span (corpus.sourceAt span.first) := by
  dsimp only
  rw [LexerHost.scanRange_endpoints wrapped corpus window start limit ordered sound wellFormed.2.2 within]
  intro nonempty
  have bounds := LexerComplete.scan_bounds (LexerFast.corpusView corpus) start limit ordered
  exact within_record wellFormed nonempty (Nat.le_trans bounds.2.2.1 within)
    (scanRange_onLine _ _ _ ordered)

theorem host_stream_unique_record (corpus : SourceWindow.Corpus) (wellFormed : corpus.WellFormed)
    (choose : Nat → Nat → LexerHost.HostChoice corpus)
    (start limit : Nat) (ordered : start ≤ limit) (within : limit ≤ corpus.lastStop)
    (raw : UInt64) (member : raw ∈ (LexerHost.scanStream corpus choose start limit).words)
    (record : SourceWindow.Source) :
    let span := Lexer.unpack raw
    WithinRecord corpus span record ↔ record = corpus.sourceAt span.first := by
  have endpoints := (LexerHost.scanStream_endpoints corpus choose start limit ordered wellFormed.2.2 within).1
  have emitted : Lexer.unpack raw ∈ LexerComplete.tokens (LexerFast.corpusView corpus) start limit := by
    rw [← endpoints]
    exact List.mem_map.mpr ⟨raw, member, rfl⟩
  exact tokens_unique_record corpus wellFormed start limit ordered within _ emitted record

private def crossFileComment : SourceWindow.Corpus :=
  .more ⟨0, 2, .file, fun i => ([47, 42] : List UInt8)[i]?.getD 0⟩
    (.last ⟨3, 3, .file, fun i => ([42, 47, 120] : List UInt8)[i]?.getD 0⟩)

/-- A block comment can begin in one record and close in the next.
Here the comment consumes the virtual LF, and only the final x is a token. -/
theorem block_comment_can_cross_separator :
    ∃ corpus : SourceWindow.Corpus, corpus.WellFormed ∧ corpus.byte 2 = some 10 ∧
      LexerLayout.layoutStep (LexerFast.corpusView corpus) 0 6 = some 5 ∧
      LexerComplete.tokens (LexerFast.corpusView corpus) 0 6 = [⟨5, 6⟩] := by
  refine ⟨crossFileComment, ?_, by decide +kernel, by decide +kernel, by decide +kernel⟩
  simp [crossFileComment, SourceWindow.Corpus.WellFormed, SourceWindow.Corpus.first,
    SourceWindow.Corpus.Chained, SourceWindow.Corpus.lastStop, SourceWindow.Source.stop]

end Dewdrop.LexerFileBoundary
