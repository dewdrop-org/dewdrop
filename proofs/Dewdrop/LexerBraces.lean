import Dewdrop.LexerLayout
import Dewdrop.LexerQuotes

/-!
Brace matching in `self_host/10_frontend/lexer.dew`. The fast driver search is
compared with a byte-by-byte projection of visible braces. An opaque
literal or comment advances the cursor past its span in both models.
-/
namespace Dewdrop.LexerBraces

open Lexer

def special (byte : Byte) : Bool :=
  byte == 123 || byte == 125 || byte == 34 || byte == 39 || byte == 47

def braceSpecial (source : ByteSource) (first limit : Nat) : Nat :=
  runEnd source (fun byte => !special byte) first limit

theorem braceSpecial_correct (source : ByteSource) (first limit : Nat) (valid : first ≤ limit) :
    MaximalRun source (fun byte => !special byte) first limit (braceSpecial source first limit) :=
  runEnd_correct _ _ _ _ valid

/-- These are the end finders called after seeing a quote or comment.
Their absolute endpoints are within the bounded source view. -/
structure Ends where
  literal : Byte → ByteSource → Nat → Nat → Nat × Bool
  line : ByteSource → Nat → Nat → Nat
  block : ByteSource → Nat → Nat → Nat × Bool
  literal_bounds : ∀ byte source first limit, first < limit →
    first < (literal byte source first limit).1 ∧ (literal byte source first limit).1 ≤ limit
  line_bounds : ∀ source first limit, first ≤ limit →
    first ≤ line source first limit ∧ line source first limit ≤ limit
  block_bounds : ∀ source first limit, first ≤ limit →
    first ≤ (block source first limit).1 ∧ (block source first limit).1 ≤ limit

inductive Part (source : ByteSource) (first limit : Nat) where
  | opening (brace : source first = 123)
  | closing (brace : source first = 125)
  | skip (next : Nat) (advance : first < next) (bounded : next ≤ limit)
  | malformed

/-- Classify one byte at a visible position. The slash is consumed by
itself when the following in-range byte does not start a comment. -/
def bytePart (ends : Ends) (source : ByteSource) (first limit : Nat) (valid : first < limit) :
    Part source first limit :=
  if opened : source first = 123 then .opening opened
  else if closed : source first = 125 then .closing closed
  else if source first = 34 ∨ source first = 39 then
    let result := ends.literal (source first) source first limit
    if result.2 then
      .skip result.1 (ends.literal_bounds _ _ _ _ valid).1 (ends.literal_bounds _ _ _ _ valid).2
    else .malformed
  else if comment : source first = 47 ∧ first + 1 < limit then
    if source (first + 1) = 47 then
      let bounds := ends.line_bounds source (first + 2) limit (by omega)
      .skip (ends.line source (first + 2) limit) (by have := bounds.1; omega) bounds.2
    else if source (first + 1) = 42 then
      let result := ends.block source (first + 2) limit
      let bounds := ends.block_bounds source (first + 2) limit (by omega)
      if result.2 then
        .skip result.1 (by
          have lower : first + 2 ≤ result.1 := bounds.1
          omega) bounds.2
      else .malformed
    else .skip (first + 1) (by omega) (by omega)
  else .skip (first + 1) (by omega) (by omega)

theorem bytePart_plain (ends : Ends) (source : ByteSource) (first limit : Nat) (valid : first < limit)
    (plain : special (source first) = false) :
    bytePart ends source first limit valid = .skip (first + 1) (by omega) (by omega) := by
  simp [special] at plain
  simp [bytePart, plain]

theorem bytePart_fault {ends : Ends} {source : ByteSource} {first limit : Nat} (valid : first < limit) :
    bytePart ends source first limit valid = .malformed ↔
      ((source first = 34 ∨ source first = 39) ∧
        (ends.literal (source first) source first limit).2 = false) ∨
      (source first = 47 ∧ first + 1 < limit ∧ source (first + 1) = 42 ∧
        (ends.block source (first + 2) limit).2 = false) := by
  by_cases opening : source first = 123
  · simp [bytePart, opening]
  by_cases closing : source first = 125
  · simp [bytePart, closing]
  by_cases quoted : source first = 34 ∨ source first = 39
  · have slash : source first ≠ 47 := by rcases quoted with h | h <;> simp [h]
    cases ended : (ends.literal (source first) source first limit).2 <;>
      simp [bytePart, opening, closing, quoted, slash, ended]
  by_cases comment : source first = 47 ∧ first + 1 < limit
  · by_cases line : source (first + 1) = 47
    · simp [bytePart, comment, line]
    by_cases block : source (first + 1) = 42
    · cases ended : (ends.block source (first + 2) limit).2 <;>
        simp [bytePart, comment, block, ended]
    · simp [bytePart, comment, line, block]
  · have impossible : ¬ (source first = 47 ∧ first + 1 < limit ∧
        source (first + 1) = 42 ∧ (ends.block source (first + 2) limit).2 = false) :=
      fun h => comment ⟨h.1, h.2.1⟩
    simp [bytePart, opening, closing, quoted, comment, impossible]

inductive Visible where
  | eof
  | fault (opening : Nat)
  | opening (offset : Nat) (rest : Visible)
  | closing (offset : Nat) (rest : Visible)
  deriving DecidableEq, Repr

/-- Reference projection. It inspects ordinary bytes one by one and
records braces only outside the opaque spans. -/
def project (ends : Ends) (source : ByteSource) (limit first : Nat) : Visible :=
  if valid : first < limit then
    match bytePart ends source first limit valid with
    | .opening _ => .opening first (project ends source limit (first + 1))
    | .closing _ => .closing first (project ends source limit (first + 1))
    | .skip next _ _ => project ends source limit next
    | .malformed => .fault first
  else .eof
termination_by limit - first
decreasing_by all_goals omega

theorem project_skip_plain (ends : Ends) (source : ByteSource) (limit first stop : Nat)
    (ordered : first ≤ stop) (bounded : stop ≤ limit)
    (plain : ∀ i, first ≤ i → i < stop → special (source i) = false) :
    project ends source limit first = project ends source limit stop := by
  by_cases equal : first = stop
  · rw [equal]
  · have valid : first < limit := by omega
    rw [project, dite_eq_left valid, bytePart_plain _ _ _ _ valid (plain first (by omega) (by omega))]
    exact project_skip_plain ends source limit (first + 1) stop (by omega) bounded
      (fun i lo hi => plain i (by omega) hi)
termination_by stop - first

inductive Result where
  | closed (endByte : Nat)
  | unclosed
  | unterminatedQuote (opening : Nat)
  deriving DecidableEq, Repr

/-- Consume the visible events independently of the source scanner.
An error following the matching close has no effect on the result. -/
def balance : Nat → Visible → Result
  | _, .eof => .unclosed
  | _, .fault opening => .unterminatedQuote opening
  | depth, .opening _ rest => balance (depth + 1) rest
  | depth, .closing offset rest => if depth - 1 = 0 then .closed (offset + 1) else balance (depth - 1) rest

/-- A first matching close consumes any nested opens and closes without
crossing depth zero. The terminal rule leaves the rest of the trace
unconstrained. No lexical fault can occur before the matched close. -/
inductive FirstClose : Nat → Visible → Nat → Prop where
  | here (offset : Nat) (rest : Visible) : FirstClose 1 (.closing offset rest) (offset + 1)
  | push {depth offset rest stop} :
    FirstClose (depth + 1) rest stop → FirstClose depth (.opening offset rest) stop
  | pop {depth offset rest stop} :
    1 < depth → FirstClose (depth - 1) rest stop → FirstClose depth (.closing offset rest) stop

theorem balance_closed_iff (visible : Visible) (depth stop : Nat) (positive : 0 < depth) :
    balance depth visible = .closed stop ↔ FirstClose depth visible stop := by
  induction visible generalizing depth with
  | eof =>
    constructor
    · intro closed; contradiction
    · intro closed; cases closed
  | fault fault =>
    constructor
    · intro closed; contradiction
    · intro closed; cases closed
  | opening offset rest ih =>
    rw [balance, ih _ (by omega)]
    exact ⟨FirstClose.push, fun h => by cases h; assumption⟩
  | closing offset rest ih =>
    by_cases last : depth - 1 = 0
    · have one : depth = 1 := by omega
      subst depth
      constructor
      · intro closed
        change Result.closed (offset + 1) = .closed stop at closed
        cases closed
        exact .here offset rest
      · intro matched
        cases matched with
        | here => rfl
        | pop deep _ => omega
    · have deep : 1 < depth := by omega
      rw [balance, ite_eq_right last, ih _ (by omega)]
      constructor
      · exact FirstClose.pop deep
      · intro matched
        cases matched with
        | here => omega
        | pop _ inner => exact inner

/-- Production order: find the next special byte, dispatch it, and stop
immediately when the nesting counter becomes zero. -/
def scan (ends : Ends) (source : ByteSource) (limit first depth : Nat) : Result :=
  if valid : first < limit then
    let offset := braceSpecial source first limit
    if inside : offset < limit then
      have lower : first ≤ offset := (braceSpecial_correct source first limit (by omega)).lower
      match bytePart ends source offset limit inside with
      | .opening _ => scan ends source limit (offset + 1) (depth + 1)
      | .closing _ =>
        if depth - 1 = 0 then .closed (offset + 1)
        else scan ends source limit (offset + 1) (depth - 1)
      | .skip next _ _ => scan ends source limit next depth
      | .malformed => .unterminatedQuote offset
    else .unclosed
  else .unclosed
termination_by limit - first
decreasing_by all_goals omega

theorem scan_project (ends : Ends) (source : ByteSource) (limit first depth : Nat) :
    scan ends source limit first depth = balance depth (project ends source limit first) := by
  by_cases valid : first < limit
  · let offset := braceSpecial source first limit
    have span := braceSpecial_correct source first limit (by omega)
    have lower : first ≤ offset := span.lower
    have upper : offset ≤ limit := span.upper
    have same := project_skip_plain ends source limit first offset lower upper
      (fun i lo hi => by simpa using span.accepted i lo hi)
    rw [scan, dite_eq_left valid, same]
    change (if inside : offset < limit then _ else Result.unclosed) = _
    by_cases inside : offset < limit
    · rw [dite_eq_left inside, project, dite_eq_left inside]
      cases bytePart ends source offset limit inside with
      | opening _ =>
        exact scan_project ends source limit (offset + 1) (depth + 1)
      | closing _ =>
        simp only [balance]
        by_cases matched : depth - 1 = 0
        · simp [matched, offset]
        · rw [ite_eq_right matched, ite_eq_right matched]
          exact scan_project ends source limit (offset + 1) (depth - 1)
      | skip next advance bounded =>
        exact scan_project ends source limit next depth
      | malformed => rfl
    · rw [dite_eq_right inside, project, dite_eq_right inside, balance]
  · rw [scan, dite_eq_right valid, project, dite_eq_right valid, balance]
termination_by limit - first
decreasing_by all_goals omega

theorem scan_firstClose (ends : Ends) (source : ByteSource) (limit first depth stop : Nat)
    (positive : 0 < depth) :
    scan ends source limit first depth = .closed stop ↔
      FirstClose depth (project ends source limit first) stop := by
  rw [scan_project, balance_closed_iff _ _ _ positive]

/-- Every recorded brace is the actual byte at its absolute position.
Faults carry the offset of the failed lexical extent, before advancing
past the opening delimiter. -/
def Located (ends : Ends) (source : ByteSource) (limit first : Nat) : Visible → Prop
  | .eof => True
  | .fault offset =>
    first ≤ offset ∧ ∃ valid : offset < limit, bytePart ends source offset limit valid = .malformed
  | .opening offset rest =>
    first ≤ offset ∧ offset < limit ∧ source offset = 123 ∧ Located ends source limit (offset + 1) rest
  | .closing offset rest =>
    first ≤ offset ∧ offset < limit ∧ source offset = 125 ∧ Located ends source limit (offset + 1) rest

theorem Located.weaken {ends source limit first next visible}
    (proof : Located ends source limit next visible) (ordered : first ≤ next) :
    Located ends source limit first visible := by
  cases visible with
  | eof => trivial
  | fault offset => exact ⟨Nat.le_trans ordered proof.1, proof.2⟩
  | opening offset rest => exact ⟨Nat.le_trans ordered proof.1, proof.2⟩
  | closing offset rest => exact ⟨Nat.le_trans ordered proof.1, proof.2⟩

theorem project_located (ends : Ends) (source : ByteSource) (limit first : Nat) :
    Located ends source limit first (project ends source limit first) := by
  rw [project]
  by_cases valid : first < limit
  · rw [dite_eq_left valid]
    cases action : bytePart ends source first limit valid with
    | opening brace => exact ⟨Nat.le_refl _, valid, brace, project_located ends source limit (first + 1)⟩
    | closing brace => exact ⟨Nat.le_refl _, valid, brace, project_located ends source limit (first + 1)⟩
    | skip next advance _ => exact (project_located ends source limit next).weaken (Nat.le_of_lt advance)
    | malformed => exact ⟨Nat.le_refl _, valid, action⟩
  · rw [dite_eq_right valid]
    trivial
termination_by limit - first
decreasing_by all_goals omega

def Result.located (ends : Ends) (source : ByteSource) (limit first : Nat) : Result → Prop
  | .unclosed => True
  | .closed stop => first < stop ∧ stop ≤ limit ∧ source (stop - 1) = 125
  | .unterminatedQuote offset =>
    first ≤ offset ∧ ∃ valid : offset < limit, bytePart ends source offset limit valid = .malformed

theorem Result.located_weaken {ends source limit first next result}
    (proof : Result.located ends source limit next result) (ordered : first ≤ next) :
    Result.located ends source limit first result := by
  cases result with
  | unclosed => trivial
  | closed stop => exact ⟨Nat.lt_of_le_of_lt ordered proof.1, proof.2⟩
  | unterminatedQuote offset => exact ⟨Nat.le_trans ordered proof.1, proof.2⟩

theorem balance_located {ends source limit first visible}
    (trace : Located ends source limit first visible) (depth : Nat) :
    Result.located ends source limit first (balance depth visible) := by
  induction visible generalizing first depth with
  | eof => trivial
  | fault offset => exact trace
  | opening offset rest ih =>
    exact Result.located_weaken (ih trace.2.2.2 (depth + 1)) (by have := trace.1; omega)
  | closing offset rest ih =>
    rw [balance]
    split
    · obtain ⟨lower, upper, brace, _⟩ := trace
      exact ⟨by omega, by omega, by simpa using brace⟩
    · exact Result.located_weaken (ih trace.2.2.2 (depth - 1)) (by have := trace.1; omega)

theorem scan_located (ends : Ends) (source : ByteSource) (limit first depth : Nat) :
    Result.located ends source limit first (scan ends source limit first depth) := by
  rw [scan_project]
  exact balance_located (project_located ends source limit first) depth

theorem scan_fault {ends source limit first depth offset}
    (failed : scan ends source limit first depth = .unterminatedQuote offset) :
    first ≤ offset ∧ offset < limit ∧
      (((source offset = 34 ∨ source offset = 39) ∧
        (ends.literal (source offset) source offset limit).2 = false) ∨
      (source offset = 47 ∧ offset + 1 < limit ∧ source (offset + 1) = 42 ∧
        (ends.block source (offset + 2) limit).2 = false)) := by
  have found := scan_located ends source limit first depth
  rw [failed] at found
  obtain ⟨lower, upper, malformed⟩ := found
  exact ⟨lower, upper, (bytePart_fault upper).mp malformed⟩

/-- With a real opening byte already read, the nesting counter is at
most the current cursor. Each active iteration can increment or decrement
it in U32 when the bounded source extent fits. -/
theorem cursor_step_u32 {first offset limit depth : Nat}
    (lower : first ≤ offset) (upper : offset < limit) (extent : limit < 2 ^ 32)
    (nesting : 0 < depth ∧ depth ≤ first) :
    0 < depth + 1 ∧ depth + 1 ≤ offset + 1 ∧ depth + 1 < 2 ^ 32 ∧
      depth - 1 ≤ offset + 1 ∧ offset + 1 < 2 ^ 32 := by omega

theorem cursor_step_words {first offset limit depth : Nat}
    (lower : first ≤ offset) (upper : offset < limit) (extent : limit < 2 ^ 32)
    (nesting : 0 < depth ∧ depth ≤ first) :
    (UInt32.ofNat depth + 1).toNat = depth + 1 ∧
      (UInt32.ofNat depth - 1).toNat = depth - 1 ∧
      (UInt32.ofNat offset + 1).toNat = offset + 1 := by
  have bounds := cursor_step_u32 lower upper extent nesting
  have depthFits : depth < UInt32.size := by change depth < 2 ^ 32; omega
  have offsetFits : offset < UInt32.size := by change offset < 2 ^ 32; omega
  have notZero : (1 : UInt32) ≤ UInt32.ofNat depth := by
    rw [UInt32.le_iff_toNat_le, UInt32.toNat_ofNat_of_lt' depthFits]
    exact nesting.1
  simp only [UInt32.toNat_add, UInt32.toNat_sub_of_le _ _ notZero,
    UInt32.toNat_ofNat_of_lt' depthFits, UInt32.toNat_ofNat_of_lt' offsetFits,
    show (1 : UInt32).toNat = 1 from rfl,
    Nat.mod_eq_of_lt bounds.2.2.1, Nat.mod_eq_of_lt bounds.2.2.2.2, and_self]

def productionEnds : Ends where
  literal byte := if byte = 34 then LexerQuotes.quoteEnd else LexerQuotes.charEnd
  line := LexerLayout.lineEnd
  block := LexerLayout.blockEnd
  literal_bounds := by
    intro byte source first limit valid
    by_cases quote : byte = 34
    · simpa only [ite_eq_left quote] using LexerQuotes.quoteEnd_bounds source first limit valid
    · simpa only [ite_eq_right quote] using LexerQuotes.charEnd_bounds source first limit valid
  line_bounds := fun source first limit valid =>
    let span := LexerLayout.lineEnd_correct source first limit valid
    ⟨span.lower, span.upper⟩
  block_bounds := LexerLayout.blockEnd_bounds

/-- The first byte of the source view passed to the loop is immediately
after the opening brace. All offsets refer to the same bounded source. -/
def braceEnd (source : ByteSource) (afterOpening limit : Nat) : Result :=
  scan productionEnds source limit afterOpening 1

theorem braceEnd_project (source : ByteSource) (afterOpening limit : Nat) :
    braceEnd source afterOpening limit = balance 1 (project productionEnds source limit afterOpening) :=
  scan_project _ _ _ _ _

theorem braceEnd_closed_iff (source : ByteSource) (afterOpening limit stop : Nat) :
    braceEnd source afterOpening limit = .closed stop ↔
      FirstClose 1 (project productionEnds source limit afterOpening) stop :=
  scan_firstClose _ _ _ _ _ _ (by decide)

theorem braceEnd_closed_bounds {source : ByteSource} {afterOpening limit stop : Nat}
    (closed : braceEnd source afterOpening limit = .closed stop) :
    afterOpening < stop ∧ stop ≤ limit ∧ source (stop - 1) = 125 := by
  have found := scan_located productionEnds source limit afterOpening 1
  unfold braceEnd at closed
  rwa [closed] at found

/-- The same production constructor reports a failed double quote,
character quote, or block comment. Its field is always the opening
byte offset, even when the inner scanner first fails later. -/
theorem braceEnd_error {source : ByteSource} {afterOpening limit offset : Nat}
    (failed : braceEnd source afterOpening limit = .unterminatedQuote offset) :
    afterOpening ≤ offset ∧ offset < limit ∧
      ((source offset = 34 ∧ (LexerQuotes.quoteEnd source offset limit).2 = false) ∨
       (source offset = 39 ∧ (LexerQuotes.charEnd source offset limit).2 = false) ∨
       (source offset = 47 ∧ offset + 1 < limit ∧ source (offset + 1) = 42 ∧
          (LexerLayout.blockEnd source (offset + 2) limit).2 = false)) := by
  obtain ⟨lower, upper, cause⟩ := scan_fault failed
  refine ⟨lower, upper, ?_⟩
  rcases cause with (⟨quote | char, stopped⟩ | comment)
  · exact Or.inl ⟨quote, by simpa [productionEnds, quote] using stopped⟩
  · exact Or.inr (Or.inl ⟨char, by simpa [productionEnds, char] using stopped⟩)
  · exact Or.inr (Or.inr comment)

end Dewdrop.LexerBraces
