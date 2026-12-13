import Dewdrop.LexerComplete
import Dewdrop.LexerFast

/-!
The compiler-host `scan_range` call in `self_host/10_frontend/lexer.dew`. The enabled
Linux wrappers supply the fast token or a sentinel. The fallback handles
comments, quotes, directives, and tokens crossing a source window. The
sentinel is interpreted on the hook result alone. An EOF span is returned
as an ordinary packed span by the caller.
-/
namespace Dewdrop.LexerHost

open Lexer (ByteSource pack unpack)
open LexerFast (corpusView decodeResult encodeResult scanWindow slowSentinel)
open SourceWindow (Corpus Window)

/-- The unchecked hook's U64 result, before the caller tests its low word. -/
def fastRaw (wrapped : Bool) (source : ByteSource) (window : Window)
    (start limit : Nat) : UInt64 :=
  if wrapped then encodeResult (scanWindow source window start limit) else slowSentinel

/-- The caller returns the original fast word when its low half is not the
sentinel. Otherwise it completes layout and lexeme scanning over the source. -/
def scanRange (wrapped : Bool) (source : ByteSource) (window : Window)
    (start limit : Nat) : UInt64 :=
  let raw := fastRaw wrapped source window start limit
  match decodeResult raw with
  | some _ => raw
  | none => pack (LexerComplete.scanRange source start limit)

theorem scanRange_window_miss (wrapped : Bool) (source : ByteSource) (window : Window)
    (start limit : Nat) (miss : ¬ window.hit start) :
    scanRange wrapped source window start limit = pack (LexerComplete.scanRange source start limit) := by
  cases wrapped <;> simp [scanRange, fastRaw, LexerFast.window_miss source window start limit miss]

/-- Within a representable range, the hook's successful span round-trips
through its low-word tag check. A window miss or refusal emits the sentinel. -/
theorem fastRaw_decodes (corpus : Corpus) (window : Window)
    (start limit : Nat) (sound : window.Sound corpus)
    (fits : corpus.lastStop < 2^32) (within : limit ≤ corpus.lastStop) :
    decodeResult (fastRaw true (corpusView corpus) window start limit) =
      scanWindow (corpusView corpus) window start limit := by
  simp only [fastRaw, ite_true]
  cases found : scanWindow (corpusView corpus) window start limit with
  | none => exact LexerFast.decode_sentinel
  | some span =>
    unfold scanWindow at found
    split at found
    · rename_i accepted
      obtain ⟨pending, hit⟩ := accepted
      dsimp only at found
      have windowEnd := Nat.lt_of_le_of_lt sound.1 fits
      have hitStart := (Window.hit_iff (by omega) windowEnd).mp hit
      have ordered : start ≤ min (window.start + window.size) limit := by omega
      have wordLimit : limit ≤ 4294967295 := by omega
      have packed := LexerFast.packed_success _ _ _ _ _ ordered (Nat.min_le_right _ _) wordLimit found
      simpa only [found] using packed
    · contradiction

/-- For all token heads, an enabled or disabled host hook yields the same
packed U64 span as complete portable scanning on the coherent corpus. -/
theorem scanRange_correct (wrapped : Bool) (corpus : Corpus) (window : Window)
    (start limit : Nat) (ordered : start ≤ limit) (sound : window.Sound corpus)
    (fits : corpus.lastStop < 2^32) (within : limit ≤ corpus.lastStop) :
    scanRange wrapped (corpusView corpus) window start limit =
      pack (LexerComplete.scanRange (corpusView corpus) start limit) := by
  cases wrapped with
  | false => simp [scanRange, fastRaw]
  | true =>
    have decoded := fastRaw_decodes corpus window start limit sound fits within
    have ordinary := LexerFast.dispatch_correct true corpus window start limit sound fits within
    unfold scanRange
    dsimp only
    rw [decoded]
    cases found : scanWindow (corpusView corpus) window start limit with
    | none => rfl
    | some span =>
      have oldOk : Lexer.scanRange (corpusView corpus) start limit = some span := by
        simpa [LexerFast.dispatch, found] using ordinary.symm
      rw [LexerComplete.ordinary_agrees (corpusView corpus) ordered oldOk]
      simp [fastRaw, found, encodeResult]

theorem platform_scan_correct (linux compilerHost tasks inspect : Bool) (target : LexerFast.Target)
    (corpus : Corpus) (window : Window) (start limit : Nat) (ordered : start ≤ limit)
    (sound : window.Sound corpus) (fits : corpus.lastStop < 2^32) (within : limit ≤ corpus.lastStop) :
    scanRange (LexerFast.enabled linux compilerHost tasks inspect target)
      (corpusView corpus) window start limit =
      pack (LexerComplete.scanRange (corpusView corpus) start limit) :=
  scanRange_correct _ corpus window start limit ordered sound fits within

/-- The host result has two exact U32 endpoints, including the largest
representable end position. It is read as a token, rather than as a new hook
response. -/
theorem scanRange_endpoints (wrapped : Bool) (corpus : Corpus) (window : Window)
    (start limit : Nat) (ordered : start ≤ limit) (sound : window.Sound corpus)
    (fits : corpus.lastStop < 2^32) (within : limit ≤ corpus.lastStop) :
    unpack (scanRange wrapped (corpusView corpus) window start limit) =
      LexerComplete.scanRange (corpusView corpus) start limit := by
  rw [scanRange_correct wrapped corpus window start limit ordered sound fits within]
  have bounds := LexerComplete.scan_bounds (corpusView corpus) start limit ordered
  dsimp only at bounds
  exact Lexer.unpack_pack _ (by omega) (by omega)

/-- At the requested limit the fast hook refuses, and the actual packed
caller result is the empty span at that limit. -/
theorem scanRange_eof (wrapped : Bool) (source : ByteSource) (window : Window) (limit : Nat) :
    scanRange wrapped source window limit limit = pack ⟨limit, limit⟩ := by
  have bounds := LexerComplete.scan_bounds source limit limit (Nat.le_refl _)
  dsimp only at bounds
  have empty : LexerComplete.scanRange source limit limit = ⟨limit, limit⟩ := by
    cases span : LexerComplete.scanRange source limit limit with
    | mk first stop =>
      rw [span] at bounds
      simp only at bounds
      congr 1 <;> omega
  cases wrapped <;> simp [scanRange, fastRaw, scanWindow, encodeResult, empty]

/-- One call's platform configuration and current coherent source window.
The next call may choose a different window and configuration. -/
structure HostChoice (corpus : Corpus) where
  linux : Bool
  compilerHost : Bool
  tasks : Bool
  inspect : Bool
  target : LexerFast.Target
  window : Window
  sound : window.Sound corpus

def HostChoice.scan {corpus : Corpus} (choice : HostChoice corpus) (start limit : Nat) : UInt64 :=
  scanRange (LexerFast.enabled choice.linux choice.compilerHost choice.tasks choice.inspect choice.target)
    (corpusView corpus) choice.window start limit

theorem HostChoice.scan_correct {corpus : Corpus} (choice : HostChoice corpus)
    (start limit : Nat) (ordered : start ≤ limit) (fits : corpus.lastStop < 2^32)
    (within : limit ≤ corpus.lastStop) :
    choice.scan start limit = pack (LexerComplete.scanRange (corpusView corpus) start limit) :=
  platform_scan_correct choice.linux choice.compilerHost choice.tasks choice.inspect choice.target
    corpus choice.window start limit ordered choice.sound fits within

theorem HostChoice.scan_endpoints {corpus : Corpus} (choice : HostChoice corpus)
    (start limit : Nat) (ordered : start ≤ limit) (fits : corpus.lastStop < 2^32)
    (within : limit ≤ corpus.lastStop) :
    unpack (choice.scan start limit) = LexerComplete.scanRange (corpusView corpus) start limit :=
  scanRange_endpoints _ corpus choice.window start limit ordered choice.sound fits within

private theorem complete_eof {source : ByteSource} {cursor limit : Nat} (ordered : cursor ≤ limit)
    (noProgress : ¬ (LexerComplete.scanRange source cursor limit).first <
      (LexerComplete.scanRange source cursor limit).stop) :
    LexerComplete.scanRange source cursor limit = ⟨limit, limit⟩ := by
  have bounds := LexerComplete.scan_bounds source cursor limit ordered
  have empty : (LexerComplete.scanRange source cursor limit).first =
      (LexerComplete.scanRange source cursor limit).stop :=
    Nat.le_antisymm bounds.2.1 (Nat.le_of_not_gt noProgress)
  have atLimit := (LexerComplete.empty_iff source cursor limit ordered).mp empty
  cases shape : LexerComplete.scanRange source cursor limit with
  | mk first stop =>
    rw [shape] at empty atLimit
    simp only at empty atLimit
    rw [← empty, atLimit]

/-- A call either yields the packed caller's EOF span, or moves the next
call's cursor strictly forward from the current cursor. -/
theorem HostChoice.token_or_eof {corpus : Corpus} (choice : HostChoice corpus)
    (start limit : Nat) (ordered : start ≤ limit) (fits : corpus.lastStop < 2^32)
    (within : limit ≤ corpus.lastStop) :
    let raw := choice.scan start limit
    let span := unpack raw
    raw = pack ⟨limit, limit⟩ ∨ (start ≤ span.first ∧ span.first < span.stop ∧ span.stop ≤ limit) := by
  dsimp only
  rw [choice.scan_endpoints start limit ordered fits within]
  have bounds := LexerComplete.scan_bounds (corpusView corpus) start limit ordered
  by_cases progress : (LexerComplete.scanRange (corpusView corpus) start limit).first <
      (LexerComplete.scanRange (corpusView corpus) start limit).stop
  · exact Or.inr ⟨bounds.1, progress, bounds.2.2.1⟩
  · exact Or.inl ((choice.scan_correct start limit ordered fits within).trans
      (congrArg pack (complete_eof ordered progress)))

structure ScanStream where
  words : List UInt64
  eof : Option UInt64
  deriving DecidableEq, Repr

private def scanSteps (corpus : Corpus) (choose : Nat → Nat → HostChoice corpus) (limit : Nat) :
    Nat → Nat → Nat → ScanStream
  | 0, _, _ => ⟨[], none⟩
  | fuel + 1, call, cursor =>
    let raw := (choose call cursor).scan cursor limit
    let span := unpack raw
    if span.first < span.stop then
      let rest := scanSteps corpus choose limit fuel (call + 1) span.stop
      ⟨raw :: rest.words, rest.eof⟩
    else ⟨[], some raw⟩

/-- Execute one actual packed scanner call per output token, followed by the
caller EOF result. Each choice sees the call index and current source offset. -/
def scanStream (corpus : Corpus) (choose : Nat → Nat → HostChoice corpus) (start limit : Nat) : ScanStream :=
  scanSteps corpus choose limit (limit - start + 1) 0 start

private theorem scanSteps_correct (corpus : Corpus) (choose : Nat → Nat → HostChoice corpus)
    (limit fuel call cursor : Nat) (ordered : cursor ≤ limit) (enough : limit - cursor < fuel)
    (fits : corpus.lastStop < 2^32) (within : limit ≤ corpus.lastStop) :
    scanSteps corpus choose limit fuel call cursor =
      ⟨(LexerComplete.tokens (corpusView corpus) cursor limit).map pack, some (pack ⟨limit, limit⟩)⟩ := by
  induction fuel generalizing call cursor with
  | zero => omega
  | succ fuel ih =>
    let source := corpusView corpus
    let span := LexerComplete.scanRange source cursor limit
    let raw := (choose call cursor).scan cursor limit
    have exactRaw : raw = pack span := (choose call cursor).scan_correct cursor limit ordered fits within
    have exactEndpoints : unpack raw = span := (choose call cursor).scan_endpoints cursor limit ordered fits within
    have bounds := LexerComplete.scan_bounds source cursor limit ordered
    change cursor ≤ span.first ∧ span.first ≤ span.stop ∧ span.stop ≤ limit ∧ _ at bounds
    change (if (unpack raw).first < (unpack raw).stop then
      ScanStream.mk (raw :: (scanSteps corpus choose limit fuel (call + 1) (unpack raw).stop).words)
        (scanSteps corpus choose limit fuel (call + 1) (unpack raw).stop).eof
      else ScanStream.mk [] (some raw)) =
      ScanStream.mk ((LexerComplete.tokens source cursor limit).map pack) (some (pack ⟨limit, limit⟩))
    rw [exactEndpoints]
    by_cases progress : span.first < span.stop
    · have read := LexerComplete.tokens_next (source := source) (span := span) ordered rfl progress
      have room : limit - span.stop < fuel := by omega
      rw [ite_eq_left progress, ih (call + 1) span.stop bounds.2.2.1 room, read, exactRaw]
      rfl
    · have terminal : span = ⟨limit, limit⟩ := complete_eof ordered progress
      have layoutEOF : LexerLayout.layoutEnd source cursor limit = limit := congrArg Lexer.Span.first terminal
      have read := LexerComplete.tokens_done (source := source) ordered layoutEOF
      rw [ite_eq_right progress, read, exactRaw, terminal]
      rfl

/-- Every schedule of coherent windows produces the exact packed portable
tokens in order and terminates on the exact packed EOF. -/
theorem scanStream_correct (corpus : Corpus) (choose : Nat → Nat → HostChoice corpus)
    (start limit : Nat) (ordered : start ≤ limit) (fits : corpus.lastStop < 2^32)
    (within : limit ≤ corpus.lastStop) :
    scanStream corpus choose start limit =
      ⟨(LexerComplete.tokens (corpusView corpus) start limit).map pack, some (pack ⟨limit, limit⟩)⟩ :=
  scanSteps_correct corpus choose limit _ 0 start ordered (by omega) fits within

theorem scanStream_endpoints (corpus : Corpus) (choose : Nat → Nat → HostChoice corpus)
    (start limit : Nat) (ordered : start ≤ limit) (fits : corpus.lastStop < 2^32)
    (within : limit ≤ corpus.lastStop) :
    let result := scanStream corpus choose start limit
    result.words.map unpack = LexerComplete.tokens (corpusView corpus) start limit ∧
      result.eof.map unpack = some ⟨limit, limit⟩ := by
  dsimp only
  rw [scanStream_correct corpus choose start limit ordered fits within]
  refine ⟨?_, ?_⟩
  · simp only [List.map_map]
    let tokens := LexerComplete.tokens (corpusView corpus) start limit
    calc
      tokens.map (unpack ∘ pack) = tokens.map id := by
        apply List.map_congr_left
        intro span listed
        have bounds := (LexerComplete.tokens_cover (corpusView corpus) start limit ordered).span_bounds span listed
        exact Lexer.unpack_pack span (by omega) (by omega)
      _ = tokens := List.map_id _
  · have bounded : limit < 4294967296 := by omega
    exact congrArg some (Lexer.unpack_pack ⟨limit, limit⟩ bounded bounded)

end Dewdrop.LexerHost
