import Dewdrop.LexerLocation

/-!
Terminal diagnostic coordinates and caret padding in
`runtime/driver/artifact.dew`. The successful reporter scans a coherent
prefix of the selected file, carrying the CR flag across read chunks.
The column counts non-continuation bytes after the last physical newline.
It counts tabs once, while caret padding emits the original tab. This
classification also describes arbitrary malformed UTF-8. The UTF-16 debug
index in `runtime/driver/debug_source.dew` is a separate coordinate system.

The model assumes the diagnostic buffer and positioned reads succeed and
supply the selected file's bytes. Error fallback and output formatting
around the location, excerpt and marker rows are outside this model.
-/

namespace Dewdrop.LexerDisplayLocation

open Lexer (Byte ByteSource)
open LexerLocation (newline Summary)

def continuation (byte : Byte) : Bool := (byte &&& 192) == 128

def characterStart (byte : Byte) : Bool := !continuation byte

theorem continuation_iff (byte : Byte) :
    continuation byte = true ↔ 128 ≤ byte.toNat ∧ byte.toNat < 192 := by
  let check : Byte → Bool := fun b => continuation b == decide (128 ≤ b.toNat ∧ b.toNat < 192)
  have all : (List.range 256).all (fun n => check (UInt8.ofNat n)) = true := by decide +kernel
  have member : byte.toNat ∈ List.range 256 := List.mem_range.mpr (UInt8.toNat_lt_size byte)
  have verified := beq_iff_eq.mp (List.all_eq_true.mp all byte.toNat member)
  rw [UInt8.ofNat_toNat] at verified
  change continuation byte = decide (128 ≤ byte.toNat ∧ byte.toNat < 192) at verified
  rw [verified]
  simp

theorem characterStart_iff (byte : Byte) :
    characterStart byte = true ↔ byte.toNat < 128 ∨ 192 ≤ byte.toNat := by
  simp only [characterStart, Bool.not_eq_true']
  rw [Bool.eq_false_iff]
  change (¬ continuation byte = true) ↔ _
  rw [not_congr (continuation_iff byte)]
  omega

private def slice (source : ByteSource) (first limit : Nat) : List Byte :=
  (List.range' first (limit - first)).map source

/-- Count the bytes for which the terminal reporter increases its column
when no line break intervenes. -/
def countStarts (source : ByteSource) (first limit : Nat) : Nat :=
  ((slice source first limit).filter characterStart).length

theorem countStarts_bound (source : ByteSource) (first limit : Nat) :
    countStarts source first limit ≤ limit - first := by
  simpa [countStarts, slice] using List.length_filter_le characterStart (slice source first limit)

private theorem countStarts_at_limit (source : ByteSource) (limit : Nat) :
    countStarts source limit limit = 0 := by
  simp [countStarts, slice]

private theorem countStarts_step (source : ByteSource) (first limit : Nat) (inside : first < limit) :
    countStarts source first limit =
      (characterStart (source first)).toNat + countStarts source (first + 1) limit := by
  have length : limit - first = (limit - (first + 1)) + 1 := by omega
  unfold countStarts slice
  rw [length, List.range'_succ]
  cases byte : characterStart (source first) <;> simp [byte, Nat.add_comm]

structure State where
  line : Nat
  column : Nat
  lineStart : Nat
  prevCR : Bool
  deriving DecidableEq, Repr

/-- The bytewise state update of the nested diagnostic prefix loop. -/
def step (initial : State) (position : Nat) (byte : Byte) : State :=
  if initial.prevCR && byte == 10 then
    ⟨initial.line, 1, position + 1, false⟩
  else if byte == 10 then
    ⟨initial.line + 1, 1, position + 1, false⟩
  else if byte == 13 then
    ⟨initial.line + 1, 1, position + 1, true⟩
  else
    ⟨initial.line, initial.column + (characterStart byte).toNat, initial.lineStart, false⟩

private theorem step_summary (initial : State) (position : Nat) (byte : Byte) :
    step initial position byte =
      ⟨initial.line + (byte == 13 || (byte == 10 && !initial.prevCR)).toNat,
        if newline byte then 1 else initial.column + (characterStart byte).toNat,
        if newline byte then position + 1 else initial.lineStart, byte == 13⟩ := by
  cases initial with
  | mk line col start cr =>
    by_cases isCR : byte = 13
    · subst byte
      cases cr <;> rfl
    · by_cases isLF : byte = 10
      · subst byte
        cases cr <;> rfl
      · simp [step, newline, isCR, isLF]

def runBytes (source : ByteSource) : Nat → Nat → State → State
  | 0, _, state => state
  | fuel + 1, position, state =>
    runBytes source fuel (position + 1) (step state position (source position))

def run (source : ByteSource) (first limit : Nat) (state : State) : State :=
  runBytes source (limit - first) first state

def display (source : ByteSource) (base position : Nat) : State :=
  run source base position ⟨1, 1, base, false⟩

private theorem runBytes_append (source : ByteSource) (firstFuel secondFuel first : Nat) (state : State) :
    runBytes source (firstFuel + secondFuel) first state =
      runBytes source secondFuel (first + firstFuel) (runBytes source firstFuel first state) := by
  induction firstFuel generalizing first state with
  | zero => simp [runBytes]
  | succ fuel ih =>
    rw [show fuel + 1 + secondFuel = (fuel + secondFuel) + 1 by omega]
    simpa only [runBytes, show first + (fuel + 1) = first + 1 + fuel by omega] using
      ih (first + 1) (step state first (source first))

/-- The reporter carries all the state, including CR pending its possible
LF, when switching its read buffer to the following chunk. -/
theorem run_split (source : ByteSource) (first middle limit : Nat) (state : State)
    (lower : first ≤ middle) (upper : middle ≤ limit) :
    run source first limit state = run source middle limit (run source first middle state) := by
  unfold run
  rw [show limit - first = (middle - first) + (limit - middle) by omega, runBytes_append,
    show first + (middle - first) = middle by omega]

private theorem runBytes_congr (left right : ByteSource) (fuel first : Nat) (state : State)
    (agree : ∀ i, first ≤ i → i < first + fuel → left i = right i) :
    runBytes left fuel first state = runBytes right fuel first state := by
  induction fuel generalizing first state with
  | zero => rfl
  | succ fuel ih =>
    have same := agree first (by omega) (by omega)
    simp only [runBytes, same]
    exact ih (first + 1) _ (fun i lo hi => agree i (by omega) (by omega))

theorem run_congr (left right : ByteSource) (first limit : Nat) (state : State)
    (agree : ∀ i, first ≤ i → i < limit → left i = right i) :
    run left first limit state = run right first limit state := by
  unfold run
  apply runBytes_congr
  intro i lo hi
  exact agree i lo (by omega)

private theorem normalized_step (source : ByteSource) (first limit : Nat) (previous : Bool)
    (inside : first < limit) :
    LexerLocation.normalizedScan source first limit previous =
      let head := source first
      let tail := LexerLocation.normalizedScan source (first + 1) limit (head == 13)
      ⟨tail.breaks + (head == 13 || (head == 10 && !previous)).toNat,
        tail.lastStart.or (if newline head then some (first + 1) else none)⟩ := by
  rw [LexerLocation.normalizedScan, ite_eq_left inside]
  rfl

private theorem runBytes_exact (source : ByteSource) (fuel first : Nat) (state : State) :
    let limit := first + fuel
    let summary := LexerLocation.normalizedScan source first limit state.prevCR
    let final := runBytes source fuel first state
    final.line = state.line + summary.breaks ∧
    final.lineStart = summary.lastStart.getD state.lineStart ∧
    final.column = (if summary.lastStart.isSome then 1 else state.column) +
      countStarts source (summary.lastStart.getD first) limit := by
  induction fuel generalizing first state with
  | zero =>
    have empty : LexerLocation.normalizedScan source first first state.prevCR = ⟨0, none⟩ := by
      rw [LexerLocation.normalizedScan, ite_eq_right (Nat.lt_irrefl _)]
      rfl
    simp [runBytes, empty, countStarts_at_limit]
  | succ fuel ih =>
    let limit := first + (fuel + 1)
    let head := source first
    let next := step state first head
    have inside : first < limit := by omega
    have endEq : first + 1 + fuel = limit := by omega
    let tail := LexerLocation.normalizedScan source (first + 1) limit (head == 13)
    let done := runBytes source fuel (first + 1) next
    have body := ih (first + 1) next
    dsimp only at body
    rw [endEq, show next.prevCR = (head == 13) by simp [next, step_summary]] at body
    change done.line = next.line + tail.breaks ∧ done.lineStart = tail.lastStart.getD next.lineStart ∧
      done.column = (if tail.lastStart.isSome then 1 else next.column) +
        countStarts source (tail.lastStart.getD (first+1)) limit at body
    dsimp only
    rw [normalized_step source first limit state.prevCR inside]
    change done.line = state.line + (tail.breaks + (head == 13 || (head == 10 && !state.prevCR)).toNat) ∧
      done.lineStart = (tail.lastStart.or (if newline head then some (first+1) else none)).getD state.lineStart ∧
      done.column = (if (tail.lastStart.or (if newline head then some (first+1) else none)).isSome
        then 1 else state.column) +
        countStarts source ((tail.lastStart.or (if newline head then some (first+1) else none)).getD first) limit
    have stepLine : next.line = state.line + (head == 13 || (head == 10 && !state.prevCR)).toNat :=
      congrArg State.line (step_summary state first head)
    have stepLineStart : next.lineStart = if newline head then first + 1 else state.lineStart :=
      congrArg State.lineStart (step_summary state first head)
    have stepColumn : next.column = if newline head then 1 else state.column + (characterStart head).toNat :=
      congrArg State.column (step_summary state first head)
    refine ⟨body.1.trans (by rw [stepLine]; omega), ?_, ?_⟩
    · rw [body.2.1, stepLineStart]
      cases tail.lastStart <;> cases newline head <;> rfl
    · rw [body.2.2, stepColumn]
      cases last : tail.lastStart with
      | some start => rfl
      | none =>
        cases line : newline head
        · simp [head, countStarts_step source first limit inside, Nat.add_assoc]
        · rfl

theorem display_exact (source : ByteSource) (base position : Nat) (inside : base ≤ position) :
    let summary := LexerLocation.scan source base position
    let result := display source base position
    result.line = (LexerLocation.locationFrom source base position).1 ∧
    result.lineStart = summary.lastStart.getD base ∧
    result.column = 1 + countStarts source result.lineStart position := by
  have exactRun := runBytes_exact source (position - base) base ⟨1, 1, base, false⟩
  dsimp only at exactRun
  rw [show base + (position - base) = position by omega] at exactRun
  change _ ∧ _ ∧ _ at exactRun
  rw [← LexerLocation.scan_normalized] at exactRun
  obtain ⟨line, start, column⟩ := exactRun
  refine ⟨by simpa [display, run, LexerLocation.locationFrom, Nat.add_comm] using line,
    start, ?_⟩
  unfold display run
  rw [start]
  simpa using column


theorem display_line_range (source : ByteSource) (base position : Nat) (inside : base ≤ position) :
    let start := (display source base position).lineStart
    base ≤ start ∧ start ≤ position ∧
      ∀ i, start ≤ i → i < position → newline (source i) = false := by
  dsimp only
  have start := (display_exact source base position inside).2.1
  have last := LexerLocation.scan_last_break source base position
  generalize (LexerLocation.scan source base position).lastStart = found at start last
  cases last with
  | absent clear => simpa [start] using And.intro (Nat.le_refl base) (And.intro inside clear)
  | present last lower upper newlineByte greatest =>
    simp only [Option.getD_some] at start
    rw [start]
    refine ⟨by omega, upper, ?_⟩
    intro i lo hi
    apply Bool.eq_false_iff.mpr
    intro newlineHere
    have before := greatest i (by omega) hi newlineHere
    omega

theorem display_bounds (source : ByteSource) (base position : Nat) (inside : base ≤ position) :
    let result := display source base position
    1 ≤ result.line ∧ result.line ≤ position - base + 1 ∧
    1 ≤ result.column ∧ result.column ≤ (LexerLocation.locationFrom source base position).2 := by
  have ⟨line, start, column⟩ := display_exact source base position inside
  have ⟨atLeast, atMost, _, _⟩ := LexerLocation.locationFrom_bounds source base position
  have count := countStarts_bound source (display source base position).lineStart position
  have byteColumn : (LexerLocation.locationFrom source base position).2 =
      position - (display source base position).lineStart + 1 := by
    rw [start]
    rfl
  exact ⟨line.symm ▸ atLeast, line.symm ▸ atMost, by omega, by omega⟩

/-- The input admission check reserves U32_MAX, so the one-based line and
column also fit at EOF. -/
theorem display_wordFits (source : ByteSource) (base position : Nat) (inside : base ≤ position)
    (admitted : position < 2^32 - 1) :
    (display source base position).line < 2^32 ∧ (display source base position).column < 2^32 := by
  obtain ⟨_, line, _, column⟩ := display_bounds source base position inside
  have byteColumn := (LexerLocation.locationFrom_bounds source base position).2.2.2
  omega

private theorem lineEnd_clear (source : ByteSource) (start position : Nat) (inside : start ≤ position)
    (clear : ∀ i, start ≤ i → i < position → newline (source i) = false) :
    LexerLayout.lineEnd source start position = position := by
  have read := LexerLayout.lineEnd_correct source start position inside
  apply Nat.le_antisymm read.upper
  apply read.longest (Nat.le_refl _)
  intro i lo hi
  simpa [LexerLayout.lineByte, newline, and_comm] using clear i lo hi

/-- One padding byte for a counted source byte, retaining a tab where
the reporter writes it instead of a space. -/
def padByte (byte : Byte) : Option Byte :=
  if characterStart byte then some (if byte == 9 then 9 else 32) else none

theorem tab_counted : characterStart 9 = true ∧ padByte 9 = some 9 := by decide

theorem padByte_driver (byte : Byte) :
    padByte byte = if byte == 9 then some 9 else if (byte &&& 192) != 128 then some 32 else none := by
  by_cases tab : byte = 9
  · subst byte
    rfl
  · simp [padByte, characterStart, continuation, tab]

def padding (source : ByteSource) (start target : Nat) : List Byte :=
  (slice source start (LexerLayout.lineEnd source start target)).filterMap padByte

private theorem paddingBytes_length (bytes : List Byte) :
    (bytes.filterMap padByte).length = (bytes.filter characterStart).length := by
  induction bytes with
  | nil => rfl
  | cons head tail ih =>
    cases counted : characterStart head <;> simp [padByte, counted, ih]

theorem display_padding_length (source : ByteSource) (base position : Nat) (inside : base ≤ position) :
    let result := display source base position
    (padding source result.lineStart position).length + 1 = result.column := by
  obtain ⟨_, ordered, clear⟩ := display_line_range source base position inside
  have line := lineEnd_clear source (display source base position).lineStart position ordered clear
  have column := (display_exact source base position inside).2.2
  simp [padding, line, paddingBytes_length, countStarts, column, Nat.add_comm]

/-- The underlined extent stops at a physical newline. A missing span
or a span containing only continuation bytes still prints one caret. -/
def spanCarets (source : ByteSource) (target targetEnd : Nat) : Nat :=
  max 1 (countStarts source target (LexerLayout.lineEnd source target targetEnd))

theorem spanCarets_bound (source : ByteSource) (target targetEnd : Nat) (ordered : target ≤ targetEnd) :
    1 ≤ spanCarets source target targetEnd ∧ spanCarets source target targetEnd ≤ max 1 (targetEnd - target) := by
  have line := (LexerLayout.lineEnd_correct source target targetEnd ordered).upper
  have counted := countStarts_bound source target (LexerLayout.lineEnd source target targetEnd)
  unfold spanCarets
  exact ⟨Nat.le_max_left _ _, Nat.max_le.mpr
    ⟨Nat.le_max_left _ _, Nat.le_trans (by omega) (Nat.le_max_right _ _)⟩⟩

def fileTarget (file : SourceWindow.Source) (position : Nat) : Nat :=
  min (position - file.start) file.length

def fileTargetEnd (file : SourceWindow.Source) (position spanEnd : Nat) : Nat :=
  if spanEnd ≤ position then fileTarget file position else fileTarget file spanEnd

theorem fileTarget_driver (file : SourceWindow.Source) (position : Nat) :
    fileTarget file position =
      (if position ≤ file.start then 0 else
        if position - file.start > file.length then file.length else position - file.start) := by
  by_cases before : position ≤ file.start
  · simp [fileTarget, before, show position - file.start = 0 by omega]
  · by_cases after : position - file.start > file.length
    · simp [fileTarget, before, after, Nat.min_eq_right (by omega : file.length ≤ position - file.start)]
    · simp [fileTarget, before, after, Nat.min_eq_left (by omega : position - file.start ≤ file.length)]

theorem fileTargetEnd_bounds (file : SourceWindow.Source) (position spanEnd : Nat) :
    fileTarget file position ≤ fileTargetEnd file position spanEnd ∧
      fileTargetEnd file position spanEnd ≤ file.length := by
  unfold fileTargetEnd fileTarget
  split
  · exact ⟨Nat.le_refl _, Nat.min_le_right _ _⟩
  · have lower := Nat.min_le_left (position - file.start) file.length
    exact ⟨Nat.le_min.mpr ⟨by omega, Nat.min_le_right _ _⟩, Nat.min_le_right _ _⟩

theorem fileTargetEnd_driver (file : SourceWindow.Source) (position spanEnd : Nat) :
    fileTargetEnd file position spanEnd =
      (if spanEnd ≤ position then fileTarget file position
        else if spanEnd - file.start > file.length then file.length else spanEnd - file.start) := by
  by_cases reversed : spanEnd ≤ position
  · simp [fileTargetEnd, reversed]
  · by_cases clipped : spanEnd - file.start > file.length
    · simp [fileTargetEnd, fileTarget, reversed, clipped,
        Nat.min_eq_right (by omega : file.length ≤ spanEnd - file.start)]
    · simp [fileTargetEnd, fileTarget, reversed, clipped,
        Nat.min_eq_left (by omega : spanEnd - file.start ≤ file.length)]

def fileDisplay (corpus : SourceWindow.Corpus) (position : Nat) : State :=
  let file := corpus.sourceAt position
  display file.content 0 (fileTarget file position)

theorem fileDisplay_line (corpus : SourceWindow.Corpus) (position : Nat)
    (wellFormed : corpus.WellFormed) (within : position ≤ corpus.lastStop) :
    (fileDisplay corpus position).line = (LexerLocation.fileLocation corpus position).1 := by
  let file := corpus.sourceAt position
  have selected := SourceWindow.Corpus.sourceAt_bounds wellFormed.2.1 (position := position)
    (by rw [wellFormed.1]; omega) within
  have target : fileTarget file position = position - file.start := by
    change file.start ≤ position ∧ position ≤ file.start + file.length at selected
    exact Nat.min_eq_left (by omega)
  change (display file.content 0 (fileTarget file position)).line =
    (LexerLocation.locationFrom file.content 0 (position - file.start)).1
  rw [target]
  exact (display_exact _ _ _ (Nat.zero_le _)).1

theorem fileDisplay_from_package (corpus : SourceWindow.Corpus) (position : Nat)
    (chain : corpus.Chained) :
    let file := corpus.sourceAt position
    fileDisplay corpus position =
      display (LexerLocation.relativeSource (LexerLocation.corpusBytes corpus) file.start)
        0 (fileTarget file position) := by
  let file := corpus.sourceAt position
  change display file.content 0 (fileTarget file position) = _
  unfold display
  apply run_congr
  intro i _ hi
  have clipped : fileTarget file position ≤ file.length := Nat.min_le_right _ _
  have atFile : file.start ≤ file.start + i ∧ file.start + i < file.stop := by
    unfold SourceWindow.Source.stop
    omega
  have byte := SourceWindow.Corpus.byte_file (position := position) chain atFile
  simp [LexerLocation.relativeSource, LexerLocation.corpusBytes, file, byte]

theorem fileDisplay_at_stop (corpus : SourceWindow.Corpus) (position : Nat)
    (stop : position = (corpus.sourceAt position).stop) :
    let file := corpus.sourceAt position
    fileDisplay corpus position = display file.content 0 file.length := by
  let file := corpus.sourceAt position
  change display file.content 0 (fileTarget file position) = display file.content 0 file.length
  have size : position - file.start = file.length := by
    change position = file.start + file.length at stop
    omega
  simp [fileTarget, size]

theorem fileDisplay_wordFits (corpus : SourceWindow.Corpus) (position : Nat)
    (chain : corpus.Chained) (admitted : corpus.lastStop < 2^32 - 1) :
    (fileDisplay corpus position).line < 2^32 ∧ (fileDisplay corpus position).column < 2^32 := by
  let file := corpus.sourceAt position
  have clipped : fileTarget file position ≤ file.length := Nat.min_le_right _ _
  have stop := SourceWindow.Corpus.sourceAt_stop_le_last position chain
  change file.start + file.length ≤ corpus.lastStop at stop
  exact display_wordFits file.content 0 (fileTarget file position) (Nat.zero_le _) (by omega)

end Dewdrop.LexerDisplayLocation
