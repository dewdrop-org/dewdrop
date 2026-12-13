import Dewdrop.Lexer

/-!
The portable `quote_end` and `char_end` loops in `self_host/10_frontend/lexer.dew`.
The caller has consumed the opening delimiter. The paired result is the
byte offset after a closing delimiter, or the stopping boundary on error,
and a bit saying whether a delimiter closed the token.

String scanning skips an ordinary byte run with the driver's bounded
`source_quote_special`; character scanning takes one byte cursor a time.
The content of an escape remains opaque to the lexer. Parsing Unicode,
escape spellings, and character-literal arity are subsequent operations.
-/

namespace Dewdrop.LexerQuotes

open Lexer (Byte ByteSource runEnd)

def newline (byte : Byte) : Bool := byte == 10 || byte == 13

def ordinary (delimiter byte : Byte) : Bool :=
  (byte != delimiter) && (byte != 92) && !newline byte

/-- The little-endian stop bytes of the portable driver call
`source_until(start, limit, 1545735434)`. -/
theorem driver_quote_stop_bytes :
    (List.range 4).map (fun i => UInt8.ofNat (1545735434 / 256 ^ i)) = [10, 13, 34, 92] := by
  decide

theorem driver_quote_ordinary (byte : Byte) :
    ordinary 34 byte = true ↔
      byte ∉ (List.range 4).map (fun i => UInt8.ofNat (1545735434 / 256 ^ i)) := by
  rw [driver_quote_stop_bytes]
  simp [ordinary, newline, and_assoc, and_comm]

private def skipEscape (source : ByteSource) (limit cursor : Nat) : Bool :=
  source cursor == 92 && decide (cursor + 1 < limit) && !newline (source (cursor + 1))

/-- The next unescaped cursor, with a single lookahead for a backslash.
A physical newline is never part of the escape. -/
def advance (source : ByteSource) (limit cursor : Nat) : Nat :=
  if skipEscape source limit cursor then cursor + 2 else cursor + 1

theorem advance_escaped (source : ByteSource) (limit cursor : Nat)
    (slash : source cursor = 92) (room : cursor + 1 < limit)
    (sameLine : newline (source (cursor + 1)) = false) :
    advance source limit cursor = cursor + 2 := by
  simp [advance, skipEscape, slash, room, sameLine]

theorem advance_escaped_at_boundary (source : ByteSource) (limit cursor : Nat)
    (boundary : limit ≤ cursor + 1 ∨ newline (source (cursor + 1)) = true) :
    advance source limit cursor = cursor + 1 := by
  rcases boundary with bound | line
  · simp [advance, skipEscape, Nat.not_lt.mpr bound]
  · simp [advance, skipEscape, line]

private theorem advance_plain {source : ByteSource} {limit cursor : Nat} (plain : source cursor ≠ 92) :
    advance source limit cursor = cursor + 1 := by
  simp [advance, skipEscape, plain]

private theorem advance_gt (source : ByteSource) (limit cursor : Nat) : cursor < advance source limit cursor := by
  unfold advance
  split <;> omega

private theorem advance_bound (source : ByteSource) (limit cursor : Nat) (inside : cursor < limit) :
    advance source limit cursor ≤ limit := by
  unfold advance
  split
  · rename_i skip
    have room : cursor + 1 < limit := by
      simp only [skipEscape, Bool.and_eq_true, decide_eq_true_eq] at skip
      exact skip.1.2
    omega
  · omega

private theorem advance_congr (left right : ByteSource) (limit cursor : Nat)
    (same : left cursor = right cursor)
    (following : cursor + 1 < limit → left (cursor + 1) = right (cursor + 1)) :
    advance left limit cursor = advance right limit cursor := by
  by_cases room : cursor + 1 < limit
  · simp [advance, skipEscape, same, room, following room]
  · simp [advance, skipEscape, room]

/-- A path through the interior records exactly the cursors cursor which a
delimiter or physical newline can stop the scan. Escaped bytes are skipped
as part of their preceding step. -/
inductive Reachable (source : ByteSource) (delimiter : Byte) (limit : Nat) : Nat → Nat → Prop
  | here (cursor : Nat) : Reachable source delimiter limit cursor cursor
  | step {cursor stop : Nat} (inside : cursor < limit) (noClose : source cursor ≠ delimiter)
      (sameLine : newline (source cursor) = false)
      (rest : Reachable source delimiter limit (advance source limit cursor) stop) :
      Reachable source delimiter limit cursor stop

theorem Reachable.lower {source delimiter limit first stop}
    (path : Reachable source delimiter limit first stop) : first ≤ stop := by
  induction path with
  | here => exact Nat.le_refl _
  | @step cursor stop inside noClose sameLine rest ih =>
    have forward := advance_gt source limit cursor
    omega

theorem Reachable.upper {source delimiter limit first stop}
    (path : Reachable source delimiter limit first stop) (initial : first ≤ limit) : stop ≤ limit := by
  induction path with
  | here => exact initial
  | @step cursor stop inside noClose sameLine rest ih =>
    exact ih (advance_bound source limit cursor inside)

theorem Reachable.trans {source delimiter limit first middle stop}
    (left : Reachable source delimiter limit first middle)
    (right : Reachable source delimiter limit middle stop) :
    Reachable source delimiter limit first stop := by
  induction left with
  | here => exact right
  | step inside noClose sameLine rest ih => exact .step inside noClose sameLine (ih right)

/-- Every byte passed by the interior scan is on the same physical line,
including the second byte of an escape that advances the cursor twice. -/
theorem Reachable.noNewline {source delimiter limit first stop}
    (path : Reachable source delimiter limit first stop) :
    ∀ i, first ≤ i → i < stop → newline (source i) = false := by
  induction path with
  | here cursor => intro i lo hi; omega
  | @step cursor stop inside noClose sameLine rest ih =>
    intro i lo hi
    by_cases past : advance source limit cursor ≤ i
    · exact ih i past hi
    · by_cases start : i = cursor
      · simpa [start] using sameLine
      · unfold advance at past
        split at past
        · rename_i skip
          have next : i = cursor + 1 := by omega
          simp only [skipEscape, Bool.and_eq_true] at skip
          simpa [next] using skip.2
        · omega

theorem Reachable.congr_prefix {left right : ByteSource} {delimiter : Byte} {limit first stop : Nat}
    (path : Reachable left delimiter limit first stop)
    (coherent : ∀ i, first ≤ i → i ≤ stop → i < limit → left i = right i) :
    Reachable right delimiter limit first stop := by
  induction path with
  | here cursor => exact .here cursor
  | @step cursor stop inside noClose sameLine rest ih =>
    have forward := advance_gt left limit cursor
    have remaining := rest.lower
    have same := coherent cursor (by omega) (by omega) inside
    have step := advance_congr left right limit cursor same
      (fun room => coherent (cursor + 1) (by omega) (by omega) room)
    refine .step inside (by rw [← same]; exact noClose) (by rw [← same]; exact sameLine) ?_
    rw [← step]
    exact ih (fun i lo bound hi => coherent i (by omega) bound hi)

private theorem ordinary_parts {delimiter byte : Byte} (accepted : ordinary delimiter byte = true) :
    byte ≠ delimiter ∧ byte ≠ 92 ∧ newline byte = false := by
  simpa [ordinary, Bool.and_eq_true, and_assoc] using accepted

private theorem run_reachable (source : ByteSource) (delimiter : Byte) (first stop limit : Nat)
    (bounds : first ≤ stop ∧ stop ≤ limit)
    (accepted : ∀ i, first ≤ i → i < stop → ordinary delimiter (source i) = true) :
    Reachable source delimiter limit first stop := by
  by_cases exhausted : first = stop
  · subst stop
    exact .here first
  · obtain ⟨noClose, noSlash, sameLine⟩ := ordinary_parts (accepted first (by omega) (by omega))
    refine .step (by omega) noClose sameLine ?_
    rw [advance_plain noSlash]
    exact run_reachable source delimiter (first + 1) stop limit (by omega)
      (fun i lo hi => accepted i (by omega) hi)
termination_by stop - first

private def special (bulk : Bool) (source : ByteSource) (delimiter : Byte) (cursor limit : Nat) : Nat :=
  if bulk then runEnd source (ordinary delimiter) cursor limit else cursor

private theorem special_bounds (bulk : Bool) (source : ByteSource) (delimiter : Byte) (cursor limit : Nat)
    (inside : cursor ≤ limit) : cursor ≤ special bulk source delimiter cursor limit ∧
      special bulk source delimiter cursor limit ≤ limit := by
  cases bulk
  · exact ⟨Nat.le_refl _, inside⟩
  · exact ⟨(Lexer.runEnd_correct _ _ _ _ inside).lower, (Lexer.runEnd_correct _ _ _ _ inside).upper⟩

private theorem special_reachable (bulk : Bool) (source : ByteSource) (delimiter : Byte) (cursor limit : Nat)
    (inside : cursor ≤ limit) : Reachable source delimiter limit cursor (special bulk source delimiter cursor limit) := by
  cases bulk
  · exact .here cursor
  · have run := Lexer.runEnd_correct source (ordinary delimiter) cursor limit inside
    exact run_reachable _ _ _ _ _ ⟨run.lower, run.upper⟩ run.accepted

/-- The string loop is already at a special byte, while the character loop
can advance past an ordinary byte. Both branch orders match the portable
loops, including a backslash immediately before the limit. -/
private def advanceSpecial (bulk : Bool) (source : ByteSource) (limit cursor : Nat) : Nat :=
  if (bulk || source cursor == 92) && decide (cursor + 1 < limit) && !newline (source (cursor + 1)) then cursor + 2
  else cursor + 1

private theorem advanceSpecial_gt (bulk : Bool) (source : ByteSource) (limit cursor : Nat) :
    cursor < advanceSpecial bulk source limit cursor := by
  unfold advanceSpecial
  split <;> omega

private theorem advanceSpecial_exact (bulk : Bool) (source : ByteSource) (delimiter : Byte)
    (first limit : Nat) (inside : first ≤ limit)
    (within : special bulk source delimiter first limit < limit)
    (notClose : source (special bulk source delimiter first limit) ≠ delimiter)
    (notLine : newline (source (special bulk source delimiter first limit)) = false) :
    advanceSpecial bulk source limit (special bulk source delimiter first limit) =
      advance source limit (special bulk source delimiter first limit) := by
  cases bulk
  · rfl
  · have rejected := (Lexer.runEnd_correct source (ordinary delimiter) first limit inside).stopped within
    change ordinary delimiter (source (special true source delimiter first limit)) = false at rejected
    have slash : source (special true source delimiter first limit) = 92 := by
      simpa [ordinary, notClose, notLine] using rejected
    simp [advanceSpecial, advance, skipEscape, slash]

private def scanFrom (bulk : Bool) (source : ByteSource) (delimiter : Byte) (first limit : Nat) :
    Nat × Bool :=
  if inside : first < limit then
    let cursor := special bulk source delimiter first limit
    if within : cursor < limit then
      if source cursor = delimiter then (cursor + 1, true)
      else if newline (source cursor) then (cursor, false)
      else scanFrom bulk source delimiter (advanceSpecial bulk source limit cursor) limit
    else (cursor, false)
  else (first, false)
termination_by limit - first
decreasing_by
  have run := special_bounds bulk source delimiter first limit (by omega)
  have forward := advanceSpecial_gt bulk source limit (special bulk source delimiter first limit)
  omega

def quoteEnd (source : ByteSource) (opening limit : Nat) : Nat × Bool :=
  scanFrom true source 34 (opening + 1) limit

def charEnd (source : ByteSource) (opening limit : Nat) : Nat × Bool :=
  scanFrom false source 39 (opening + 1) limit

inductive Terminal (source : ByteSource) (delimiter : Byte) (limit : Nat) : Nat → Nat × Bool → Prop
  | boundary : Terminal source delimiter limit limit (limit, false)
  | closing {cursor : Nat} (inside : cursor < limit) (matched : source cursor = delimiter) :
      Terminal source delimiter limit cursor (cursor + 1, true)
  | line {cursor : Nat} (inside : cursor < limit) (notClose : source cursor ≠ delimiter)
      (newlineHere : newline (source cursor) = true) :
      Terminal source delimiter limit cursor (cursor, false)

def FirstStop (source : ByteSource) (delimiter : Byte) (first limit : Nat)
    (result : Nat × Bool) : Prop :=
  ∃ cursor, Reachable source delimiter limit first cursor ∧ Terminal source delimiter limit cursor result

private theorem scanFrom_correct (bulk : Bool) (source : ByteSource) (delimiter : Byte)
    (first limit : Nat) (initial : first ≤ limit) :
    FirstStop source delimiter first limit (scanFrom bulk source delimiter first limit) := by
  rw [scanFrom]
  split
  · rename_i inside
    let cursor := special bulk source delimiter first limit
    have reached : Reachable source delimiter limit first cursor := special_reachable _ _ _ _ _ initial
    change FirstStop source delimiter first limit
      (if within : cursor < limit then
        if source cursor = delimiter then (cursor + 1, true)
        else if newline (source cursor) then (cursor, false)
        else scanFrom bulk source delimiter (advanceSpecial bulk source limit cursor) limit
      else (cursor, false))
    split
    · rename_i within
      split
      · rename_i matched
        exact ⟨cursor, reached, .closing within matched⟩
      · rename_i notClose
        split
        · rename_i newlineHere
          exact ⟨cursor, reached, .line within notClose newlineHere⟩
        · rename_i notNewline
          have sameLine : newline (source cursor) = false := Bool.eq_false_iff.mpr notNewline
          have step : advanceSpecial bulk source limit cursor = advance source limit cursor :=
            advanceSpecial_exact _ _ _ _ _ initial within notClose sameLine
          have bound := advance_bound source limit cursor within
          have forward := advance_gt source limit cursor
          obtain ⟨stop, rest, terminal⟩ :=
            scanFrom_correct bulk source delimiter (advanceSpecial bulk source limit cursor) limit (by omega)
          rw [step] at rest
          exact ⟨stop, reached.trans (.step within notClose sameLine rest), terminal⟩
    · rename_i past
      have exactEnd : cursor = limit := by have := reached.upper initial; omega
      have finish : Terminal source delimiter limit cursor (cursor, false) := by
        rw [exactEnd]
        exact .boundary
      exact ⟨cursor, reached, finish⟩
  · rename_i past
    have exactEnd : first = limit := by omega
    subst first
    exact ⟨limit, .here _, .boundary⟩
termination_by limit - first
decreasing_by
  have lower := (special_bounds bulk source delimiter first limit initial).1
  have progress := advanceSpecial_gt bulk source limit (special bulk source delimiter first limit)
  omega

theorem quoteEnd_correct (source : ByteSource) (opening limit : Nat) (valid : opening < limit) :
    FirstStop source 34 (opening + 1) limit (quoteEnd source opening limit) :=
  scanFrom_correct true source 34 (opening + 1) limit (by omega)

theorem charEnd_correct (source : ByteSource) (opening limit : Nat) (valid : opening < limit) :
    FirstStop source 39 (opening + 1) limit (charEnd source opening limit) :=
  scanFrom_correct false source 39 (opening + 1) limit (by omega)


private theorem Terminal.bounds {source delimiter limit cursor result}
    (finished : Terminal source delimiter limit cursor result) :
    cursor ≤ result.1 ∧ result.1 ≤ limit := by
  cases finished <;> simp <;> omega

theorem FirstStop.bounds {source delimiter first limit result}
    (found : FirstStop source delimiter first limit result) :
    first ≤ result.1 ∧ result.1 ≤ limit := by
  obtain ⟨_, reached, finished⟩ := found
  exact ⟨Nat.le_trans reached.lower finished.bounds.1, finished.bounds.2⟩

theorem quoteEnd_bounds (source : ByteSource) (opening limit : Nat) (valid : opening < limit) :
    opening < (quoteEnd source opening limit).1 ∧ (quoteEnd source opening limit).1 ≤ limit :=
  (quoteEnd_correct source opening limit valid).bounds

theorem charEnd_bounds (source : ByteSource) (opening limit : Nat) (valid : opening < limit) :
    opening < (charEnd source opening limit).1 ∧ (charEnd source opening limit).1 ≤ limit :=
  (charEnd_correct source opening limit valid).bounds

private theorem Terminal.blocks {source delimiter limit cursor result}
    (finished : Terminal source delimiter limit cursor result) :
    ¬ (cursor < limit ∧ source cursor ≠ delimiter ∧ newline (source cursor) = false) := by
  intro ready
  cases finished with
  | boundary => exact Nat.lt_irrefl _ ready.1
  | closing _ matched => exact ready.2.1 matched
  | line _ _ line => simp [line] at ready

/-- Any other unescaped cursor reached from the same starting point is no
later than a terminal cursor. In particular an escaped delimiter cannot
compete with the first reachable closing delimiter. -/
theorem Reachable.le_terminal {source delimiter limit first stop result}
    (path : Reachable source delimiter limit first stop)
    (finished : Terminal source delimiter limit stop result)
    {other : Nat} (alternative : Reachable source delimiter limit first other) :
    other ≤ stop := by
  induction path generalizing other with
  | here cursor =>
    cases alternative with
    | here => exact Nat.le_refl _
    | step inside noClose sameLine _ => exact False.elim (finished.blocks ⟨inside, noClose, sameLine⟩)
  | @step cursor stop inside noClose sameLine rest ih =>
    cases alternative with
    | here => exact Nat.le_trans (Nat.le_of_lt (advance_gt source limit cursor)) rest.lower
    | step _ _ _ alternative => exact ih finished alternative

private theorem Terminal.unique {source delimiter limit cursor left right}
    (a : Terminal source delimiter limit cursor left) (b : Terminal source delimiter limit cursor right) :
    left = right := by
  cases a <;> cases b <;> simp_all

theorem FirstStop.unique {source delimiter first limit left right}
    (a : FirstStop source delimiter first limit left)
    (b : FirstStop source delimiter first limit right) : left = right := by
  obtain ⟨firstStop, firstReached, firstFinal⟩ := a
  obtain ⟨secondStop, secondReached, secondFinal⟩ := b
  have equal := Nat.le_antisymm
    (secondReached.le_terminal secondFinal firstReached)
    (firstReached.le_terminal firstFinal secondReached)
  rw [equal] at firstFinal
  exact firstFinal.unique secondFinal

/-- An accepted cursor is the first unescaped closing delimiter because a
reachable closing byte blocks every later cursor. -/
theorem FirstStop.closing_iff {source delimiter first limit result}
    (found : FirstStop source delimiter first limit result) (closing : Nat) :
    result = (closing + 1, true) ↔
      closing < limit ∧ Reachable source delimiter limit first closing ∧ source closing = delimiter := by
  constructor
  · rintro rfl
    obtain ⟨position, path, ending⟩ := found
    cases ending
    exact ⟨‹_ < limit›, path, ‹source _ = delimiter›⟩
  · rintro ⟨inside, reachable, matched⟩
    exact found.unique ⟨closing, reachable, .closing inside matched⟩

theorem FirstStop.failure_iff {source delimiter first limit result}
    (found : FirstStop source delimiter first limit result) (stop : Nat) :
    result = (stop, false) ↔
      Reachable source delimiter limit first stop ∧
        (stop = limit ∨ (stop < limit ∧ source stop ≠ delimiter ∧ newline (source stop) = true)) := by
  constructor
  · rintro rfl
    obtain ⟨position, path, ending⟩ := found
    cases ending with
    | boundary => exact ⟨path, .inl rfl⟩
    | line inside noClose line => exact ⟨path, .inr ⟨inside, noClose, line⟩⟩
  · rintro ⟨path, atEnd | ⟨inside, noClose, line⟩⟩
    · subst stop
      exact found.unique ⟨limit, path, .boundary⟩
    · exact found.unique ⟨stop, path, .line inside noClose line⟩

theorem FirstStop.failure_no_close {source delimiter first limit stop}
    (failed : FirstStop source delimiter first limit (stop, false))
    {closing : Nat} (reachable : Reachable source delimiter limit first closing)
    (inside : closing < limit) : source closing ≠ delimiter := by
  intro matched
  have impossible := (failed.closing_iff closing).mpr ⟨inside, reachable, matched⟩
  cases impossible

/-- Successful scans include the delimiter in their extent. A failed scan
may also have read the byte that stopped it, unless it stopped at EOF. -/
def observedEnd (result : Nat × Bool) : Nat :=
  if result.2 then result.1 else result.1 + 1

private theorem Terminal.congr {left right : ByteSource} {delimiter : Byte} {limit cursor : Nat}
    {result : Nat × Bool} (finished : Terminal left delimiter limit cursor result)
    (coherent : cursor < limit → left cursor = right cursor) :
    Terminal right delimiter limit cursor result := by
  cases finished with
  | boundary => exact .boundary
  | closing inside matched => exact .closing inside ((coherent inside).symm.trans matched)
  | line inside noClose line =>
    exact .line inside (by rw [← coherent inside]; exact noClose)
      (by rw [← coherent inside]; exact line)

theorem FirstStop.congr_prefix {left right : ByteSource} {delimiter : Byte} {first limit : Nat}
    {result : Nat × Bool} (found : FirstStop left delimiter first limit result)
    (coherent : ∀ i, first ≤ i → i < limit → i < observedEnd result → left i = right i) :
    FirstStop right delimiter first limit result := by
  obtain ⟨cursor, path, terminal⟩ := found
  have observed : cursor < observedEnd result := by
    cases terminal <;> simp [observedEnd]
  exact ⟨cursor, path.congr_prefix (fun i lo bound inside => coherent i lo inside (by omega)),
    terminal.congr (fun inside => coherent cursor path.lower inside observed)⟩

theorem FirstStop.congr {left right : ByteSource} {delimiter : Byte} {first limit : Nat}
    {result : Nat × Bool} (found : FirstStop left delimiter first limit result)
    (coherent : ∀ i, first ≤ i → i < limit → left i = right i) :
    FirstStop right delimiter first limit result :=
  found.congr_prefix (fun i lo hi _ => coherent i lo hi)

private theorem scanFrom_congr (bulk : Bool) (left right : ByteSource) (delimiter : Byte)
    (first limit : Nat) (coherent : ∀ i, first ≤ i → i < limit → left i = right i) :
    scanFrom bulk left delimiter first limit = scanFrom bulk right delimiter first limit := by
  by_cases initial : first ≤ limit
  · exact ((scanFrom_correct bulk left delimiter first limit initial).congr coherent).unique
      (scanFrom_correct bulk right delimiter first limit initial)
  · rw [scanFrom, scanFrom, dite_eq_right (by omega : ¬ first < limit), dite_eq_right (by omega : ¬ first < limit)]

theorem quoteEnd_congr (left right : ByteSource) (opening limit : Nat)
    (coherent : ∀ i, opening < i → i < limit → left i = right i) :
    quoteEnd left opening limit = quoteEnd right opening limit :=
  scanFrom_congr true left right 34 (opening + 1) limit (fun i lo hi => coherent i (by omega) hi)

theorem charEnd_congr (left right : ByteSource) (opening limit : Nat)
    (coherent : ∀ i, opening < i → i < limit → left i = right i) :
    charEnd left opening limit = charEnd right opening limit :=
  scanFrom_congr false left right 39 (opening + 1) limit (fun i lo hi => coherent i (by omega) hi)

theorem quoteEnd_congr_prefix (left right : ByteSource) (opening limit : Nat) (valid : opening < limit)
    (coherent : ∀ i, opening < i → i < limit → i < observedEnd (quoteEnd left opening limit) →
      left i = right i) :
    quoteEnd left opening limit = quoteEnd right opening limit :=
  ((quoteEnd_correct left opening limit valid).congr_prefix
    (fun i lo hi seen => coherent i (by omega) hi seen)).unique (quoteEnd_correct right opening limit valid)

theorem charEnd_congr_prefix (left right : ByteSource) (opening limit : Nat) (valid : opening < limit)
    (coherent : ∀ i, opening < i → i < limit → i < observedEnd (charEnd left opening limit) →
      left i = right i) :
    charEnd left opening limit = charEnd right opening limit :=
  ((charEnd_correct left opening limit valid).congr_prefix
    (fun i lo hi seen => coherent i (by omega) hi seen)).unique (charEnd_correct right opening limit valid)

end Dewdrop.LexerQuotes
