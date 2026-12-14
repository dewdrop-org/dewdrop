import Dewdrop.LexerFast
import Dewdrop.LexerQuotes
import Dewdrop.LexerLayout
import Dewdrop.LexerDirectives

/-! Complete lexer spans, including closed and malformed literals. Token
boundaries are determined before spelling, type or grammar validation. -/
namespace Dewdrop.LexerComplete

open Lexer (ByteSource Span)

/-- Branches delegated by the ordinary extent model. In the final branch
the rejected head is b or w followed by a double quote, or b followed by a single quote. -/
private def specialEnd (source : ByteSource) (first limit : Nat) : Nat :=
  if first = limit then first
  else if source first = 39 then (LexerQuotes.charEnd source first limit).1
  else if source first = 34 then (LexerQuotes.quoteEnd source first limit).1
  else if source first = 35 then LexerDirectives.directiveEnd source first limit
  else if first + 1 < limit then
    if source (first + 1) = 39 then (LexerQuotes.charEnd source (first + 1) limit).1
    else (LexerQuotes.quoteEnd source (first + 1) limit).1
  else first + 1

def lexemeEnd (source : ByteSource) (first limit : Nat) : Nat :=
  match Lexer.lexemeEnd source first limit with
  | some stop => stop
  | none => specialEnd source first limit

def scanRange (source : ByteSource) (start limit : Nat) : Span :=
  let first := LexerLayout.layoutEnd source start limit
  ⟨first, lexemeEnd source first limit⟩

theorem lexeme_bounds (source : ByteSource) (first limit : Nat) (valid : first ≤ limit) :
    first ≤ lexemeEnd source first limit ∧ lexemeEnd source first limit ≤ limit ∧
    (first < limit → first < lexemeEnd source first limit) := by
  unfold lexemeEnd
  split
  · next stop h => exact Lexer.lexeme_bounds source first limit stop valid h
  · unfold specialEnd
    split
    · omega
    · split
      · have := LexerQuotes.charEnd_bounds source first limit (by omega)
        omega
      · split
        · have := LexerQuotes.quoteEnd_bounds source first limit (by omega)
          omega
        · split
          · have := LexerDirectives.directiveEnd_bounds source first limit (by omega)
            omega
          · split
            · next fits =>
                split
                · have := LexerQuotes.charEnd_bounds source (first+1) limit fits
                  omega
                · have := LexerQuotes.quoteEnd_bounds source (first+1) limit fits
                  omega
            · omega

theorem scan_bounds (source : ByteSource) (start limit : Nat) (valid : start ≤ limit) :
    let span := scanRange source start limit
    start ≤ span.first ∧ span.first ≤ span.stop ∧ span.stop ≤ limit ∧
      (span.first < limit → span.first < span.stop) := by
  have layout := LexerLayout.layoutEnd_bounds source start limit valid
  have token := lexeme_bounds source _ limit layout.2
  exact ⟨layout.1, token⟩

theorem empty_iff (source : ByteSource) (start limit : Nat) (valid : start ≤ limit) :
    let span := scanRange source start limit
    span.first = span.stop ↔ span.first = limit := by
  have bounds := scan_bounds source start limit valid
  dsimp only at bounds ⊢
  omega

theorem lexeme_congr_slice (left right : ByteSource) (first limit : Nat) (valid : first ≤ limit)
    (agree : ∀ i, first ≤ i → i < limit → left i = right i) :
    lexemeEnd left first limit = lexemeEnd right first limit := by
  have ordinary := Lexer.lexemeEnd_congr_slice left right first limit valid agree
  unfold lexemeEnd
  rw [ordinary]
  split
  · rfl
  · by_cases eof : first = limit
    · simp [specialEnd, eof]
    · by_cases fits : first + 1 < limit
      · simp only [specialEnd, eof, fits, ↓reduceIte,
          agree first (Nat.le_refl _) (by omega),
          agree (first + 1) (by omega) fits,
          LexerQuotes.charEnd_congr left right first limit (fun i lo hi => agree i (by omega) hi),
          LexerQuotes.quoteEnd_congr left right first limit (fun i lo hi => agree i (by omega) hi),
          LexerDirectives.directiveEnd_congr left right first limit (fun i lo hi => agree i (by omega) hi),
          LexerQuotes.charEnd_congr left right (first+1) limit (fun i lo hi => agree i (by omega) hi),
          LexerQuotes.quoteEnd_congr left right (first+1) limit (fun i lo hi => agree i (by omega) hi)]
      · simp only [specialEnd, eof, fits, ↓reduceIte,
          agree first (Nat.le_refl _) (by omega),
          LexerQuotes.charEnd_congr left right first limit (fun i lo hi => agree i (by omega) hi),
          LexerQuotes.quoteEnd_congr left right first limit (fun i lo hi => agree i (by omega) hi),
          LexerDirectives.directiveEnd_congr left right first limit (fun i lo hi => agree i (by omega) hi)]

theorem scanRange_congr_slice (left right : ByteSource) (start limit : Nat) (valid : start ≤ limit)
    (agree : ∀ i, start ≤ i → i < limit → left i = right i) :
    scanRange left start limit = scanRange right start limit := by
  have first := LexerLayout.layoutEnd_congr left right start limit (fun i lo hi => agree i (by omega) hi)
  have b := LexerLayout.layoutEnd_bounds right start limit valid
  simp only [scanRange, first, lexeme_congr_slice left right _ limit b.2
    (fun i lo hi => agree i (Nat.le_trans b.1 lo) hi)]

theorem scanRange_congr (left right : ByteSource) (start limit : Nat) (valid : start ≤ limit)
    (agree : ∀ i < limit, left i = right i) :
    scanRange left start limit = scanRange right start limit :=
  scanRange_congr_slice left right start limit valid (fun i _ hi => agree i hi)

theorem ordinary_agrees (source : ByteSource) {start limit : Nat} {span : Span} (valid : start ≤ limit)
    (ordinary : Lexer.scanRange source start limit = some span) : scanRange source start limit = span := by
  have layout := LexerLayout.scanRange_agrees source start limit span ordinary
  simp only [Lexer.scanRange, Nat.not_lt_of_ge valid, ↓reduceIte] at ordinary
  split at ordinary
  · contradiction
  · obtain ⟨stop, found, eq⟩ := Option.map_eq_some_iff.mp ordinary
    subst span
    simp only [scanRange, layout, lexemeEnd, found]

private def walk (source : ByteSource) (limit : Nat) : Nat → Nat → List Span
  | 0, _ => []
  | fuel + 1, cursor =>
    let span := scanRange source cursor limit
    if span.first < span.stop then span :: walk source limit fuel span.stop else []

def tokens (source : ByteSource) (start limit : Nat) : List Span :=
  walk source limit (limit - start) start

def tokenSpellings (source : ByteSource) (start limit : Nat) : List (List UInt8) :=
  (tokens source start limit).map (Lexer.tokenBytes source)

/-- Each emitted span follows exactly one maximal layout scan. The remaining
bytes after the final token must also be layout. No emitted token is empty. -/
inductive Covers (source : ByteSource) (limit : Nat) : Nat → List Span → Prop where
  | done {cursor} : cursor ≤ limit → LexerLayout.layoutEnd source cursor limit = limit →
      Covers source limit cursor []
  | next {cursor span rest} : cursor ≤ limit → scanRange source cursor limit = span →
      span.first < span.stop → Covers source limit span.stop rest →
      Covers source limit cursor (span :: rest)

private theorem walk_covers (source : ByteSource) (limit fuel cursor : Nat)
    (ordered : cursor ≤ limit) (enough : limit - cursor ≤ fuel) :
    Covers source limit cursor (walk source limit fuel cursor) := by
  induction fuel generalizing cursor with
  | zero =>
    have endOfInput : cursor = limit := by omega
    exact .done ordered (by have := LexerLayout.layoutEnd_bounds source cursor limit ordered; omega)
  | succ fuel ih =>
    let span := scanRange source cursor limit
    have bounds := scan_bounds source cursor limit ordered
    change cursor ≤ span.first ∧ span.first ≤ span.stop ∧ span.stop ≤ limit ∧ _ at bounds
    by_cases nonempty : span.first < span.stop
    · change Covers source limit cursor (if span.first < span.stop then _ else _)
      rw [ite_eq_left nonempty]
      exact .next ordered rfl nonempty (ih span.stop bounds.2.2.1 (by omega))
    · change Covers source limit cursor (if span.first < span.stop then _ else _)
      rw [ite_eq_right nonempty]
      apply Covers.done ordered
      change span.first = limit
      exact (empty_iff source cursor limit ordered).mp (by change span.first = span.stop; omega)

theorem tokens_cover (source : ByteSource) (start limit : Nat) (valid : start ≤ limit) :
    Covers source limit start (tokens source start limit) :=
  walk_covers source limit _ start valid (Nat.le_refl _)

theorem Covers.unique {source : ByteSource} {limit cursor : Nat} {xs ys : List Span}
    (first : Covers source limit cursor xs) (second : Covers source limit cursor ys) : xs = ys := by
  induction first generalizing ys with
  | done valid last =>
    cases second with
    | done => rfl
    | next _ scanned nonempty _ =>
      have b := scan_bounds source _ limit valid
      rw [← scanned] at nonempty
      unfold scanRange at nonempty b
      rw [last] at nonempty b
      dsimp only at nonempty b
      omega
  | next valid scanned nonempty _ ih =>
    cases second with
    | done _ last =>
      have b := scan_bounds source _ limit valid
      rw [← scanned] at nonempty
      unfold scanRange at nonempty b
      rw [last] at nonempty b
      dsimp only at nonempty b
      omega
    | next _ read _ tail =>
      have eq := scanned.symm.trans read
      cases eq
      exact congrArg (List.cons _) (ih tail)

theorem tokens_next {source : ByteSource} {start limit : Nat} {span : Span} (valid : start ≤ limit)
    (read : scanRange source start limit = span) (progress : span.first < span.stop) :
    tokens source start limit = span :: tokens source span.stop limit := by
  have b := scan_bounds source start limit valid
  dsimp only at b
  rw [read] at b
  exact (tokens_cover source start limit valid).unique
    (.next valid read progress (tokens_cover source span.stop limit b.2.2.1))

theorem tokens_done {source : ByteSource} {start limit : Nat} (valid : start ≤ limit)
    (endOfInput : LexerLayout.layoutEnd source start limit = limit) :
    tokens source start limit = [] :=
  (tokens_cover source start limit valid).unique (.done valid endOfInput)

theorem Covers.congr_slice {left right : ByteSource} {start limit : Nat} {xs : List Span}
    (covered : Covers left limit start xs) (agree : ∀ i, start ≤ i → i < limit → left i = right i) :
    Covers right limit start xs := by
  induction covered with
  | done valid eof =>
    exact .done valid ((LexerLayout.layoutEnd_congr left right _ limit agree).symm.trans eof)
  | next valid scanned progress _ ih =>
    have b := scan_bounds left _ limit valid
    dsimp only at b
    rw [scanned] at b
    exact .next valid ((scanRange_congr_slice left right _ limit valid agree).symm.trans scanned) progress
      (ih (fun i lo hi => agree i (by omega) hi))

theorem tokens_congr_slice (left right : ByteSource) (start limit : Nat) (valid : start ≤ limit)
    (agree : ∀ i, start ≤ i → i < limit → left i = right i) :
    tokens left start limit = tokens right start limit :=
  ((tokens_cover left start limit valid).congr_slice agree).unique (tokens_cover right start limit valid)

theorem tokens_congr (left right : ByteSource) (start limit : Nat) (valid : start ≤ limit)
    (agree : ∀ i < limit, left i = right i) : tokens left start limit = tokens right start limit :=
  tokens_congr_slice left right start limit valid (fun i _ hi => agree i hi)

theorem Covers.span_bounds {source : ByteSource} {limit start : Nat} {xs : List Span}
    (covered : Covers source limit start xs) (span : Span) (member : span ∈ xs) :
    start ≤ span.first ∧ span.first < span.stop ∧ span.stop ≤ limit := by
  induction covered with
  | done => contradiction
  | next valid read progress _ ih =>
    have b := scan_bounds source _ limit valid
    dsimp only at b
    rw [read] at b
    rcases List.mem_cons.mp member with rfl | later
    · exact ⟨b.1, progress, b.2.2.1⟩
    · obtain ⟨after, strict, inside⟩ := ih later
      exact ⟨by omega, strict, inside⟩

theorem Covers.ordered {source : ByteSource} {limit start : Nat} {xs : List Span}
    (covered : Covers source limit start xs) :
    xs.Pairwise (fun a b => a.stop ≤ b.first) := by
  induction covered with
  | done => exact .nil
  | next _ _ _ rest ih =>
    exact .cons (fun span present => (rest.span_bounds span present).1) ih

theorem token_count (source : ByteSource) (start limit : Nat) :
    (tokens source start limit).length ≤ limit - start := by
  unfold tokens
  generalize limit - start = fuel
  induction fuel generalizing start with
  | zero => simp [walk]
  | succ f ih =>
    simp only [walk]
    split
    · simp only [List.length_cons]
      exact Nat.succ_le_succ (ih _)
    · simp

private theorem append_bytes (source : ByteSource) {a b c : Nat} (first : a ≤ b) (second : b ≤ c) :
    Lexer.tokenBytes source ⟨a,b⟩ ++ Lexer.tokenBytes source ⟨b,c⟩ = Lexer.tokenBytes source ⟨a,c⟩ := by
  have n : c - a = (b - a) + (c - b) := by omega
  simp only [Lexer.tokenBytes, n, List.range_add, List.map_append, List.map_map]
  congr 1
  apply List.map_congr_left
  intro i _
  simp only [Function.comp_apply]
  congr 1
  omega

/-- Reconstruct the input bytes using the emitted token spans and the separate
gaps skipped as layout, including any trailing layout at EOF. -/
def reconstruct (source : ByteSource) (limit cursor : Nat) : List Span → List UInt8
  | [] => Lexer.tokenBytes source ⟨cursor,limit⟩
  | span :: rest =>
    Lexer.tokenBytes source ⟨cursor, span.first⟩ ++ Lexer.tokenBytes source span ++
      reconstruct source limit span.stop rest

theorem Covers.reconstruct_exact {source : ByteSource} {limit cursor : Nat} {xs : List Span}
    (covered : Covers source limit cursor xs) :
    reconstruct source limit cursor xs = Lexer.tokenBytes source ⟨cursor,limit⟩ := by
  induction covered with
  | done => rfl
  | next valid read nonempty _ ih =>
    have b := scan_bounds source _ limit valid
    dsimp only at b
    rw [read] at b
    simp only [reconstruct, ih]
    rw [append_bytes source b.1 b.2.1, append_bytes source (Nat.le_trans b.1 b.2.1) b.2.2.1]

theorem tokens_reconstruct (source : ByteSource) (start limit : Nat) (valid : start ≤ limit) :
    reconstruct source limit start (tokens source start limit) = Lexer.tokenBytes source ⟨start,limit⟩ :=
  (tokens_cover source start limit valid).reconstruct_exact

/-- Replacing or refilling the driver windows cannot change the full token
sequence when their reads are coherent with the joined package. -/
theorem tokens_window_reads (corpus : SourceWindow.Corpus) (start limit : Nat)
    (state : Nat → SourceWindow.State) (replies : Nat → List SourceWindow.Reply)
    (wellFormed : corpus.WellFormed) (valid : start ≤ limit) (within : limit ≤ corpus.lastStop)
    (sound : ∀ i < limit, (state i).Sound corpus)
    (ready : ∀ i < limit, SourceWindow.ReadReady corpus i (state i) (replies i)) :
    tokens (fun i => ((SourceWindow.read corpus i (state i) (replies i)).map
      SourceWindow.ReadResult.byte).getD 0) start limit =
      tokens (fun i => (corpus.byte i).getD 0) start limit := by
  apply tokens_congr _ _ _ _ valid
  intro i inside
  obtain ⟨result, read, exactByte, _⟩ := SourceWindow.read_correct wellFormed (sound i inside)
    (Nat.lt_of_lt_of_le inside within) (ready i inside)
  simp [read, exactByte]

end Dewdrop.LexerComplete
