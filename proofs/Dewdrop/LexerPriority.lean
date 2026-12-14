import Dewdrop.LexerComplete

/-!
# Source order of the lexeme scanner

The direct definition follows the guard order in `self_host/10_frontend/lexer.dew` after
layout is skipped. The composed lexer dispatches through an ordinary scanner
first and uses its fallback for literals and directives. The two orders
produce the same exclusive end for every byte head and ordered source range.
-/

namespace Dewdrop.LexerPriority

open Lexer (ByteSource digit letter numericEnd wordByte runEnd punctuationEnd)

/-- The next quote is looked up only when the prefix and byte are inside the
current source range. The two recognized prefix bytes are lowercase b and w. -/
def prefixedQuote (source : ByteSource) (first limit : Nat) : Bool :=
  (source first == 98 || source first == 119) && decide (first + 1 < limit) &&
    source (first + 1) == 34

/-- Byte-character literal prefix: lowercase `b` followed by an in-range `'`. -/
def prefixedChar (source : ByteSource) (first limit : Nat) : Bool :=
  source first == 98 && decide (first + 1 < limit) && source (first + 1) == 39

/-- The branch order of Dew's `lexeme_end`, reusing the established readers
for each branch. Literal readers return a closure flag, while this scanner
returns only the token's extent. -/
def lexemeEnd (source : ByteSource) (first limit : Nat) : Nat :=
  if first = limit then first
  else if source first = 39 then (LexerQuotes.charEnd source first limit).1
  else if prefixedChar source first limit then (LexerQuotes.charEnd source (first + 1) limit).1
  else if (source first == 34 || prefixedQuote source first limit) then
    let opening := if prefixedQuote source first limit then first + 1 else first
    (LexerQuotes.quoteEnd source opening limit).1
  else if digit (source first) then numericEnd source first limit
  else if letter (source first) then runEnd source wordByte (first + 1) limit
  else if source first = 35 ∧ 8 ≤ limit - first then LexerDirectives.directiveEnd source first limit
  else punctuationEnd source first limit

private theorem ordinary_equation (source : ByteSource) (first limit : Nat) :
    Lexer.lexemeEnd source first limit =
      if first = limit then some first else
      if (source first == 39 || source first == 34 || prefixedQuote source first limit ||
        prefixedChar source first limit ||
        (source first == 35 && decide (first + 8 ≤ limit))) then none else
      if digit (source first) then some (numericEnd source first limit) else
      if letter (source first) then some (runEnd source wordByte (first + 1) limit) else
      some (punctuationEnd source first limit) :=
  rfl

private theorem complete_equation (source : ByteSource) (first limit : Nat) :
    LexerComplete.lexemeEnd source first limit =
      match Lexer.lexemeEnd source first limit with
      | some stop => stop
      | none =>
        if first = limit then first
        else if source first = 39 then (LexerQuotes.charEnd source first limit).1
        else if source first = 34 then (LexerQuotes.quoteEnd source first limit).1
        else if source first = 35 then LexerDirectives.directiveEnd source first limit
        else if first + 1 < limit then
          if source (first + 1) = 39 then (LexerQuotes.charEnd source (first + 1) limit).1
          else (LexerQuotes.quoteEnd source (first + 1) limit).1
        else first + 1 :=
  rfl

theorem prefixedQuote_iff (source : ByteSource) (first limit : Nat) :
    prefixedQuote source first limit = true ↔
      (source first = 98 ∨ source first = 119) ∧ first + 1 < limit ∧ source (first + 1) = 34 := by
  simp [prefixedQuote, and_assoc]

theorem prefixedChar_iff (source : ByteSource) (first limit : Nat) :
    prefixedChar source first limit = true ↔
      source first = 98 ∧ first + 1 < limit ∧ source (first + 1) = 39 := by
  simp [prefixedChar, and_assoc]

theorem prefixedQuote_past_limit (source : ByteSource) (first limit : Nat) (blocked : limit ≤ first + 1) :
    prefixedQuote source first limit = false := by
  simp [prefixedQuote, Nat.not_lt_of_ge blocked]

private theorem hash_punctuation (source : ByteSource) (first limit : Nat) (hash : source first = 35) :
    punctuationEnd source first limit = first + 1 := by
  unfold punctuationEnd
  split
  · rename_i paired
    change ((source first == 124 || (decide (source first < 64) &&
      ((1 <<< 33) ||| (1 <<< 38) ||| (1 <<< 42) ||| (1 <<< 45) ||| (1 <<< 46) |||
       (1 <<< 58) ||| (1 <<< 60) ||| (1 <<< 61) ||| (1 <<< 62) : Nat).testBit (source first).toNat)) &&
      decide (first + 1 < limit) && Lexer.pairPunctuation (source first) (source (first + 1))) = true at paired
    simp [hash, Lexer.pairPunctuation] at paired
  · split
    · rename_i dots
      change (source first == 46 && decide (first + 2 < limit) &&
        source (first + 1) == 46 && source (first + 2) == 46) = true at dots
      simp [hash] at dots
    · rfl

/-- The completion fallback implements the source-order branches, including
the short hash case and the quote-prefix lookahead boundary. -/
theorem lexemeEnd_eq_complete (source : ByteSource) (first limit : Nat) (ordered : first ≤ limit) :
    lexemeEnd source first limit = LexerComplete.lexemeEnd source first limit := by
  rw [complete_equation, ordinary_equation]
  by_cases eof : first = limit
  · simp [lexemeEnd, eof]
  by_cases char : source first = 39
  · simp [lexemeEnd, eof, char]
  by_cases quote : source first = 34
  · simp [lexemeEnd, prefixedQuote, prefixedChar, eof, quote]
  cases charPrefix : prefixedChar source first limit
  · cases prefixCase : prefixedQuote source first limit
    · by_cases hash : source first = 35
      · have notDigit : digit 35 = false := by decide
        have notLetter : letter 35 = false := by decide
        by_cases enough : first + 8 ≤ limit
        · have enoughSub : 8 ≤ limit - first := by omega
          simp [lexemeEnd, eof, hash, charPrefix, prefixCase, notDigit, notLetter, enough, enoughSub]
        · have notEnoughSub : ¬ 8 ≤ limit - first := by omega
          simp [lexemeEnd, eof, hash, charPrefix, prefixCase, notDigit, notLetter, enough, notEnoughSub]
      · cases number : digit (source first) <;> cases word : letter (source first) <;>
          simp [lexemeEnd, eof, char, quote, charPrefix, prefixCase, hash, number, word]
    · obtain ⟨head, inside, nextByte⟩ := (prefixedQuote_iff source first limit).mp prefixCase
      rcases head with b | w
      · simp [lexemeEnd, eof, b, charPrefix, prefixCase, inside, nextByte]
      · simp [lexemeEnd, eof, w, charPrefix, prefixCase, inside, nextByte]
  · obtain ⟨head, inside, nextByte⟩ := (prefixedChar_iff source first limit).mp charPrefix
    simp [lexemeEnd, eof, head, charPrefix, inside, nextByte]

theorem short_hash (source : ByteSource) (first limit : Nat) (valid : first < limit)
    (hash : source first = 35) (short : limit < first + 8) : lexemeEnd source first limit = first + 1 := by
  have notDigit : digit 35 = false := by decide
  have notLetter : letter 35 = false := by decide
  simp [lexemeEnd, prefixedQuote, prefixedChar, Nat.ne_of_lt valid, hash, notDigit, notLetter,
    show ¬ 8 ≤ limit - first by omega, hash_punctuation source first limit hash]

/-- A b or w without an in-range quote is an ordinary word head. -/
theorem bare_prefix_word (source : ByteSource) (first limit : Nat) (valid : first < limit)
    (head : source first = 98 ∨ source first = 119)
    (bare : prefixedQuote source first limit = false)
    (bareChar : prefixedChar source first limit = false) :
    lexemeEnd source first limit = runEnd source wordByte (first + 1) limit := by
  have bDigit : digit 98 = false := by decide
  have wDigit : digit 119 = false := by decide
  have bLetter : letter 98 = true := by decide
  have wLetter : letter 119 = true := by decide
  rcases head with head | head
  · simp [lexemeEnd, Nat.ne_of_lt valid, head, bare, bareChar, bDigit, bLetter]
  · simp [lexemeEnd, Nat.ne_of_lt valid, head, bare, bareChar, wDigit, wLetter]

theorem scanRange_eq_complete (source : ByteSource) (start limit : Nat) (ordered : start ≤ limit) :
    (let first := LexerLayout.layoutEnd source start limit
     Lexer.Span.mk first (lexemeEnd source first limit)) = LexerComplete.scanRange source start limit := by
  have first := (LexerLayout.layoutEnd_bounds source start limit ordered).2
  simp only [LexerComplete.scanRange, lexemeEnd_eq_complete source _ limit first]

end Dewdrop.LexerPriority
