import Dewdrop.Lexer

/-!
The byte-level layout fallback in `runtime/driver/scanner.dew` and the
block comment scan in `self_host/10_frontend/lexer.dew`. Positions are relative to one
coherent source. Source-window refills and the assembly entry wrappers are
separate from these loops.
-/
namespace Dewdrop.LexerLayout

open Lexer (Byte ByteSource Span whitespace)

/-- A line comment stops before the first CR or LF. -/
def lineByte (byte : Byte) : Bool := byte != 10 && byte != 13

def lineEnd (source : ByteSource) (start limit : Nat) : Nat :=
  Lexer.runEnd source lineByte start limit

theorem lineEnd_correct (source : ByteSource) (start limit : Nat) (ordered : start ≤ limit) :
    Lexer.MaximalRun source lineByte start limit (lineEnd source start limit) :=
  Lexer.runEnd_correct source lineByte start limit ordered

theorem lineEnd_congr (left right : ByteSource) (start limit : Nat)
    (agree : ∀ i, start ≤ i → i < limit → left i = right i) :
    lineEnd left start limit = lineEnd right start limit := by
  by_cases ordered : start ≤ limit
  · have a := lineEnd_correct left start limit ordered
    have b := lineEnd_correct right start limit ordered
    apply Nat.le_antisymm
    · apply b.longest a.upper
      intro i lo hi
      rw [← agree i lo (Nat.lt_of_lt_of_le hi a.upper)]
      exact a.accepted i lo hi
    · apply a.longest b.upper
      intro i lo hi
      rw [agree i lo (Nat.lt_of_lt_of_le hi b.upper)]
      exact b.accepted i lo hi
  · unfold lineEnd Lexer.runEnd
    rw [show limit - start = 0 by omega]
    rfl

def closesAt (source : ByteSource) (position : Nat) : Bool :=
  source position == 42 && source (position + 1) == 47

/-- `start` points after the opening delimiter. Report the first closing
    pair, without tracking nested openers. Failure returns the limit. -/
def blockEnd (source : ByteSource) (start limit : Nat) : Nat × Bool :=
  if start + 1 < limit then
    if closesAt source start then (start + 2, true)
    else blockEnd source (start + 1) limit
  else (limit, false)
termination_by limit - start

inductive BlockResult (source : ByteSource) (start limit : Nat) : Nat × Bool → Prop where
  | closed (closeAt : Nat) (lower : start ≤ closeAt) (complete : closeAt + 1 < limit)
      (pair : closesAt source closeAt = true)
      (earliest : ∀ i, start ≤ i → i < closeAt → closesAt source i = false) :
      BlockResult source start limit (closeAt + 2, true)
  | unclosed (absent : ∀ i, start ≤ i → i + 1 < limit → closesAt source i = false) :
      BlockResult source start limit (limit, false)

theorem blockEnd_correct (source : ByteSource) (start limit : Nat) :
    BlockResult source start limit (blockEnd source start limit) := by
  rw [blockEnd]
  by_cases room : start + 1 < limit
  · rw [ite_eq_left room]
    cases close : closesAt source start
    · simp only [Bool.false_eq_true, ↓reduceIte]
      have summary := blockEnd_correct source (start + 1) limit
      generalize blockEnd source (start + 1) limit = found at summary ⊢
      cases summary with
      | closed closeAt lower complete pair earliest =>
        refine .closed closeAt (by omega) complete pair ?_
        intro i lo hi
        by_cases atStart : i = start
        · simpa [atStart] using close
        · exact earliest i (by omega) hi
      | unclosed absent =>
        refine .unclosed ?_
        intro i lo fits
        by_cases atStart : i = start
        · simpa [atStart] using close
        · exact absent i (by omega) fits
    · simp only [↓reduceIte]
      exact .closed start (by omega) room close fun _ lo hi => by omega
  · rw [ite_eq_right room]
    exact .unclosed fun _ lo fits => by omega
termination_by limit - start

theorem BlockResult.unique {source : ByteSource} {start limit : Nat} {left right : Nat × Bool}
    (a : BlockResult source start limit left) (b : BlockResult source start limit right) :
    left = right := by
  cases a with
  | closed closeA lowerA completeA pairA firstA =>
    cases b with
    | closed closeB lowerB _ pairB firstB =>
      have same : closeA = closeB := by
        rcases Nat.lt_trichotomy closeA closeB with before | equal | after
        · have excluded := firstB closeA lowerA before
          simp [pairA] at excluded
        · exact equal
        · have excluded := firstA closeB lowerB after
          simp [pairB] at excluded
      simp [same]
    | unclosed missing =>
      have excluded := missing closeA lowerA completeA
      simp [pairA] at excluded
  | unclosed missing =>
    cases b with
    | closed closeB lowerB completeB pairB _ =>
      have excluded := missing closeB lowerB completeB
      simp [pairB] at excluded
    | unclosed _ => rfl

theorem blockEnd_bounds (source : ByteSource) (start limit : Nat) (ordered : start ≤ limit) :
    start ≤ (blockEnd source start limit).1 ∧ (blockEnd source start limit).1 ≤ limit := by
  have summary := blockEnd_correct source start limit
  generalize blockEnd source start limit = found at summary ⊢
  cases summary with
  | closed closeAt lower complete _ _ => exact ⟨by simp; omega, by simp; omega⟩
  | unclosed _ => exact ⟨ordered, Nat.le_refl _⟩

theorem blockEnd_congr (left right : ByteSource) (start limit : Nat)
    (agree : ∀ i, start ≤ i → i < limit → left i = right i) :
    blockEnd left start limit = blockEnd right start limit := by
  by_cases room : start + 1 < limit
  · have same : closesAt left start = closesAt right start := by
      simp only [closesAt, agree start (by omega) (by omega), agree (start + 1) (by omega) room]
    rw [blockEnd.eq_1 left start limit, blockEnd.eq_1 right start limit]
    simp only [room, ↓reduceIte, same]
    split
    · rfl
    · exact blockEnd_congr left right (start + 1) limit fun i lo hi => agree i (by omega) hi
  · rw [blockEnd.eq_1 left start limit, blockEnd.eq_1 right start limit]
    simp only [room, ↓reduceIte]
termination_by limit - start

/-- A single complete item of layout. An unclosed block fails this step
    so that the outer driver returns the opening slash position. -/
def layoutStep (source : ByteSource) (start limit : Nat) : Option Nat :=
  if start < limit then
    if whitespace (source start) then some (start + 1)
    else if start + 1 < limit ∧ source start = 47 then
      if source (start + 1) = 47 then some (lineEnd source (start + 2) limit)
      else if source (start + 1) = 42 then
        let block := blockEnd source (start + 2) limit
        if block.2 then some block.1 else none
      else none
    else none
  else none

theorem layoutStep_bounds {source : ByteSource} {start limit next : Nat}
    (step : layoutStep source start limit = some next) : start < next ∧ next ≤ limit := by
  unfold layoutStep at step
  split at step
  · rename_i bounded
    split at step
    · simp only [Option.some.injEq] at step
      subst next
      omega
    · split at step
      · rename_i opens
        have lower : start + 2 ≤ limit := by have := opens.1; omega
        split at step
        · simp only [Option.some.injEq] at step
          subst next
          have line := lineEnd_correct source (start + 2) limit lower
          exact ⟨Nat.lt_of_lt_of_le (by omega) line.lower, line.upper⟩
        · split at step
          · dsimp only at step
            split at step
            · simp only [Option.some.injEq] at step
              subst next
              have block := blockEnd_bounds source (start + 2) limit lower
              omega
            · contradiction
          · contradiction
      · contradiction
  · contradiction

/-- Each skipped interval is a whitespace byte, a line comment ending at
    its first line delimiter, or a nonnested block with its first close. -/
inductive LayoutItem (source : ByteSource) (limit : Nat) : Nat → Nat → Prop where
  | space {start : Nat} (bound : start < limit) (spaceByte : whitespace (source start) = true) :
      LayoutItem source limit start (start + 1)
  | line {start stop : Nat} (room : start + 1 < limit)
      (slash : source start = 47) (slash2 : source (start + 1) = 47)
      (body : Lexer.MaximalRun source lineByte (start + 2) limit stop) :
      LayoutItem source limit start stop
  | block {start stop : Nat} (room : start + 1 < limit)
      (slash : source start = 47) (star : source (start + 1) = 42)
      (body : BlockResult source (start + 2) limit (stop, true)) :
      LayoutItem source limit start stop

theorem layoutStep_item {source : ByteSource} {start limit stop : Nat} :
    layoutStep source start limit = some stop ↔ LayoutItem source limit start stop := by
  constructor
  · intro step
    unfold layoutStep at step
    split at step
    · rename_i inside
      split at step
      · rename_i white
        simp only [Option.some.injEq] at step
        subst stop
        exact .space inside white
      · split at step
        · rename_i openPair
          split at step
          · rename_i slash2
            simp only [Option.some.injEq] at step
            subst stop
            exact .line openPair.1 openPair.2 slash2 (lineEnd_correct _ _ _ (by have := openPair.1; omega))
          · split at step
            · rename_i star
              dsimp only at step
              split at step
              · rename_i closed
                simp only [Option.some.injEq] at step
                have pair : blockEnd source (start + 2) limit = (stop, true) :=
                  Prod.ext step closed
                exact .block openPair.1 openPair.2 star (pair ▸ blockEnd_correct _ _ _)
              · contradiction
            · contradiction
        · contradiction
    · contradiction
  · intro item
    cases item with
    | space bound white => simp [layoutStep, bound, white]
    | line room slash slash2 body =>
      have normal := lineEnd_correct source (start + 2) limit (by omega)
      have stopEq := Nat.le_antisymm (body.longest normal.upper normal.accepted)
        (normal.longest body.upper body.accepted)
      simp [layoutStep, show start < limit by omega, whitespace, room, slash, slash2, stopEq]
    | block room slash star body =>
      have ending := (blockEnd_correct source (start + 2) limit).unique body
      simp [layoutStep, show start < limit by omega, whitespace, room, slash, star, ending]

theorem layoutStep_congr (left right : ByteSource) (start limit : Nat)
    (agree : ∀ i, start ≤ i → i < limit → left i = right i) :
    layoutStep left start limit = layoutStep right start limit := by
  by_cases first : start < limit
  · have head := agree start (by omega) first
    by_cases second : start + 1 < limit
    · have tail := agree (start + 1) (by omega) second
      have line := lineEnd_congr left right (start + 2) limit fun i lo hi => agree i (by omega) hi
      have block := blockEnd_congr left right (start + 2) limit fun i lo hi => agree i (by omega) hi
      simp only [layoutStep, first, head, second, tail, line, block, true_and, ↓reduceIte]
    · simp [layoutStep, first, head, second]
  · simp [layoutStep, first]

def layoutEnd (source : ByteSource) (start limit : Nat) : Nat :=
  match _step : layoutStep source start limit with
  | none => start
  | some next => layoutEnd source next limit
termination_by limit - start
decreasing_by
  have := layoutStep_bounds _step
  omega

theorem layoutEnd_stops {source : ByteSource} {start limit : Nat}
    (stop : layoutStep source start limit = none) : layoutEnd source start limit = start := by
  rw [layoutEnd, stop]

theorem layoutEnd_step {source : ByteSource} {start limit next : Nat}
    (step : layoutStep source start limit = some next) :
    layoutEnd source start limit = layoutEnd source next limit := by
  rw [layoutEnd, step]

inductive LayoutPrefix (source : ByteSource) (limit : Nat) : Nat → Nat → Prop where
  | nil (position : Nat) : LayoutPrefix source limit position position
  | cons {start next stop : Nat} (step : layoutStep source start limit = some next)
      (later : LayoutPrefix source limit next stop) : LayoutPrefix source limit start stop

theorem LayoutPrefix.bounds {source : ByteSource} {start limit stop : Nat}
    (prefixRead : LayoutPrefix source limit start stop) (ordered : start ≤ limit) :
    start ≤ stop ∧ stop ≤ limit := by
  induction prefixRead with
  | nil => exact ⟨Nat.le_refl _, ordered⟩
  | cons step _ ih =>
    obtain ⟨progress, nextBound⟩ := layoutStep_bounds step
    obtain ⟨lower, upper⟩ := ih nextBound
    exact ⟨Nat.le_trans (Nat.le_of_lt progress) lower, upper⟩

/-- All skipped bytes lie in complete layout items. The first reachable
    position with no complete item is the returned position. -/
theorem layoutEnd_correct (source : ByteSource) (start limit : Nat) :
    LayoutPrefix source limit start (layoutEnd source start limit) ∧
      layoutStep source (layoutEnd source start limit) limit = none := by
  cases step : layoutStep source start limit with
  | none =>
    rw [layoutEnd_stops step]
    exact ⟨.nil _, step⟩
  | some next =>
    rw [layoutEnd_step step]
    obtain ⟨progress, bound⟩ := layoutStep_bounds step
    obtain ⟨later, stop⟩ := layoutEnd_correct source next limit
    exact ⟨.cons step later, stop⟩
termination_by limit - start

theorem layoutEnd_bounds (source : ByteSource) (start limit : Nat) (ordered : start ≤ limit) :
    start ≤ layoutEnd source start limit ∧ layoutEnd source start limit ≤ limit :=
  (layoutEnd_correct source start limit).1.bounds ordered

theorem LayoutPrefix.same_end {source : ByteSource} {start limit position : Nat}
    (prefixRead : LayoutPrefix source limit start position) :
    layoutEnd source start limit = layoutEnd source position limit := by
  induction prefixRead with
  | nil => rfl
  | cons step _ ih => exact (layoutEnd_step step).trans ih

theorem earliest_stop {source : ByteSource} {start limit position : Nat}
    (prefixRead : LayoutPrefix source limit start position) (stuck : layoutStep source position limit = none) :
    layoutEnd source start limit = position :=
  prefixRead.same_end.trans (layoutEnd_stops stuck)

theorem layoutEnd_eq_limit_iff (source : ByteSource) (start limit : Nat) :
    layoutEnd source start limit = limit ↔ LayoutPrefix source limit start limit := by
  constructor
  · intro all
    simpa only [all] using (layoutEnd_correct source start limit).1
  · intro all
    exact earliest_stop all (by simp [layoutStep])

theorem whole_source_layout (source : ByteSource) (limit : Nat) :
    layoutEnd source 0 limit = limit ↔ LayoutPrefix source limit 0 limit :=
  layoutEnd_eq_limit_iff source 0 limit

theorem LayoutPrefix.covers {source : ByteSource} {start limit stop : Nat}
    (trace : LayoutPrefix source limit start stop) {position : Nat}
    (lower : start ≤ position) (upper : position < stop) :
    ∃ first next, start ≤ first ∧ next ≤ stop ∧ first ≤ position ∧ position < next ∧
      LayoutItem source limit first next := by
  induction trace with
  | nil => omega
  | @cons first next last step later ih =>
    have advance := layoutStep_bounds step
    by_cases inside : position < next
    · have right := (later.bounds advance.2).1
      exact ⟨first, next, Nat.le_refl _, right, lower, inside, layoutStep_item.mp step⟩
    · obtain ⟨itemStart, itemEnd, notBefore, notPast, beforeByte, afterByte, item⟩ := ih (by omega) upper
      exact ⟨itemStart, itemEnd, by omega, notPast, beforeByte, afterByte, item⟩

theorem whole_source_covered (source : ByteSource) (limit : Nat)
    (allLayout : layoutEnd source 0 limit = limit) {position : Nat} (beforeEOF : position < limit) :
    ∃ first next, next ≤ limit ∧ first ≤ position ∧ position < next ∧ LayoutItem source limit first next := by
  obtain ⟨first, next, _, bound, lower, upper, item⟩ :=
    ((whole_source_layout source limit).mp allLayout).covers (Nat.zero_le _) beforeEOF
  exact ⟨first, next, bound, lower, upper, item⟩

theorem layoutEnd_no_item (source : ByteSource) (start limit next : Nat) :
    ¬LayoutItem source limit (layoutEnd source start limit) next := by
  intro item
  have stop := (layoutEnd_correct source start limit).2
  rw [layoutStep_item.mpr item] at stop
  contradiction

theorem layoutEnd_congr (left right : ByteSource) (start limit : Nat)
    (agree : ∀ i, start ≤ i → i < limit → left i = right i) :
    layoutEnd left start limit = layoutEnd right start limit := by
  have shared := layoutStep_congr left right start limit agree
  cases step : layoutStep left start limit with
  | none =>
    rw [layoutEnd_stops step, layoutEnd_stops (shared.symm.trans step)]
  | some next =>
    rw [layoutEnd_step step, layoutEnd_step (shared.symm.trans step)]
    obtain ⟨progress, bound⟩ := layoutStep_bounds step
    exact layoutEnd_congr left right next limit fun i lo hi => agree i (by omega) hi
termination_by limit - start

private theorem block_closed_extend {source : ByteSource} {start lower upper stop : Nat}
    (extend : lower ≤ upper) (body : BlockResult source start lower (stop, true)) :
    BlockResult source start upper (stop, true) := by
  cases body with
  | closed closeAt left complete pair earliest =>
    exact .closed closeAt left (Nat.lt_of_lt_of_le complete extend) pair earliest

private theorem layoutStep_extend {source : ByteSource} {start lower upper stop : Nat}
    (extend : lower ≤ upper) (step : layoutStep source start lower = some stop) :
    ∃ next, layoutStep source start upper = some next ∧ (next = stop ∨ lower ≤ next) := by
  cases layoutStep_item.mp step with
  | space valid white =>
    exact ⟨_, layoutStep_item.mpr (.space (Nat.lt_of_lt_of_le valid extend) white), Or.inl rfl⟩
  | block room slash star body =>
    exact ⟨_, layoutStep_item.mpr (.block (Nat.lt_of_lt_of_le room extend) slash star
      (block_closed_extend extend body)), Or.inl rfl⟩
  | line room slash slash2 body =>
    have more : start + 1 < upper := Nat.lt_of_lt_of_le room extend
    by_cases ended : stop < lower
    · have preserved : Lexer.MaximalRun source lineByte (start + 2) upper stop :=
        ⟨body.lower, Nat.le_trans body.upper extend, body.accepted, fun _ => body.stopped ended⟩
      exact ⟨_, layoutStep_item.mpr (.line more slash slash2 preserved), Or.inl rfl⟩
    · have larger := lineEnd_correct source (start + 2) upper (by omega)
      have atLeast := larger.longest (Nat.le_trans body.upper extend) body.accepted
      exact ⟨_, layoutStep_item.mpr (.line more slash slash2 larger), Or.inr (by omega)⟩

/-- A larger input limit cannot move the endpoint backwards. An already
    closed comment keeps its endpoint. A line ending at the old limit
    may only extend into the additional bytes. -/
theorem layoutEnd_limit_mono (source : ByteSource) (start lower upper : Nat)
    (valid : start ≤ lower) (extend : lower ≤ upper) :
    layoutEnd source start lower ≤ layoutEnd source start upper := by
  cases step : layoutStep source start lower with
  | none =>
    rw [layoutEnd_stops step]
    exact (layoutEnd_bounds source start upper (Nat.le_trans valid extend)).1
  | some next =>
    have ranges := layoutStep_bounds step
    obtain ⟨extended, more, same | past⟩ := layoutStep_extend extend step
    · subst extended
      rw [layoutEnd_step step, layoutEnd_step more]
      exact layoutEnd_limit_mono source next lower upper ranges.2 extend
    · have original := layoutEnd_bounds source start lower valid
      have later := layoutEnd_bounds source extended upper (layoutStep_bounds more).2
      rw [layoutEnd_step more]
      omega
termination_by lower - start

theorem layoutEnd_unterminated_block {source : ByteSource} {start limit : Nat}
    (room : start + 1 < limit) (slash : source start = 47) (star : source (start + 1) = 42)
    (unclosed : (blockEnd source (start + 2) limit).2 = false) :
    layoutEnd source start limit = start := by
  apply layoutEnd_stops
  simp [layoutStep, show start < limit by omega, room, slash, star, whitespace, unclosed]

private theorem whitespace_prefix (source : ByteSource) (start stop limit : Nat)
    (lower : start ≤ stop) (upper : stop ≤ limit)
    (white : ∀ i, start ≤ i → i < stop → whitespace (source i) = true) :
    LayoutPrefix source limit start stop := by
  by_cases done : start = stop
  · subst stop
    exact .nil _
  · have head := white start (by omega) (by omega)
    have step : layoutStep source start limit = some (start + 1) := by
      simp [layoutStep, show start < limit by omega, head]
    exact .cons step (whitespace_prefix source (start + 1) stop limit (by omega) upper
      fun i lo hi => white i (by omega) hi)
termination_by stop - start

/-- A successful ordinary lexer scan has already ruled out a comment
    opener after its whitespace. Enabling comment layout leaves its start
    offset unchanged for every such scan. -/
theorem scanRange_agrees (source : ByteSource) (start limit : Nat) (span : Span)
    (found : Lexer.scanRange source start limit = some span) :
    layoutEnd source start limit = span.first := by
  have scan := (Lexer.scanRange_correct source start limit span found).1
  have ordered := Nat.le_trans scan.lower scan.upper
  have whitespaceRun := Lexer.runEnd_correct source whitespace start limit ordered
  have first : Lexer.runEnd source whitespace start limit = span.first :=
    Nat.le_antisymm (scan.longest whitespaceRun.upper whitespaceRun.accepted)
      (whitespaceRun.longest scan.upper scan.accepted)
  have skipped := whitespace_prefix source start span.first limit scan.lower scan.upper scan.accepted
  apply earliest_stop skipped
  let position := span.first
  let comment := decide (position + 1 < limit) && source position == 47 &&
    (source (position + 1) == 47 || source (position + 1) == 42)
  unfold Lexer.scanRange at found
  simp only [show ¬start > limit by omega, ↓reduceIte, first] at found
  change (if comment then none else (Lexer.lexemeEnd source position limit).map
    (fun stop => ⟨position, stop⟩)) = some span at found
  have ordinary : comment = false := by
    cases head : comment
    · rfl
    · simp [head] at found
  by_cases stillInput : position < limit
  · have ordinaryByte := scan.stopped stillInput
    by_cases possible : position + 1 < limit ∧ source position = 47
    · have follows : source (position + 1) ≠ 47 ∧ source (position + 1) ≠ 42 := by
        simpa [comment, possible.1, possible.2] using ordinary
      simp [layoutStep, stillInput, possible, follows.1, follows.2, position, whitespace]
    · simp [layoutStep, stillInput, ordinaryByte, possible, position]
  · simp [layoutStep, stillInput, position]

/-- Source files and synthetic prelude extents reserve the U32 sentinel,
    so even a comment body starting at the limit may test one more word
    offset without U32 addition wrapping. -/
theorem lookahead_word (position limit : Nat) (bounded : position ≤ limit)
    (admitted : limit < 2^32 - 1) :
    (BitVec.ofNat 32 position + 1).toNat = position + 1 := by
  rw [BitVec.toNat_add, BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega : position < 2^32)]
  change (position + 1) % 2^32 = position + 1
  exact Nat.mod_eq_of_lt (by omega)

/-- Window placement and refill history do not affect the layout endpoint
    when every requested byte can be obtained from the coherent corpus. -/
theorem layoutEnd_window_reads (corpus : SourceWindow.Corpus) (start limit : Nat)
    (state : Nat → SourceWindow.State) (replies : Nat → List SourceWindow.Reply)
    (wellFormed : corpus.WellFormed) (within : limit ≤ corpus.lastStop)
    (sound : ∀ i, start ≤ i → i < limit → (state i).Sound corpus)
    (ready : ∀ i, start ≤ i → i < limit → SourceWindow.ReadReady corpus i (state i) (replies i)) :
    layoutEnd (fun i => ((SourceWindow.read corpus i (state i) (replies i)).map
      SourceWindow.ReadResult.byte).getD 0) start limit =
      layoutEnd (fun i => (corpus.byte i).getD 0) start limit := by
  apply layoutEnd_congr
  intro i lo hi
  have beforeEOF := Nat.lt_of_lt_of_le hi within
  obtain ⟨looked, read, byte, _⟩ :=
    SourceWindow.read_correct wellFormed (sound i lo hi) beforeEOF (ready i lo hi)
  simp [read, byte]

end Dewdrop.LexerLayout
