import Dewdrop.LexerComplete
import Dewdrop.LexerLocation

/-!
The continuation boundaries for infix and postfix dispatch in the
self-hosted expression parser and the bootstrap parser, including the
separate conditional-pattern entry. The model starts after a complete
left operand, at a primary suffix, or immediately before an operand.
Typing, AST and SSA construction, member and pattern bodies, the
bootstrap operator stack, and malformed-layout diagnostics are outside
its scope.
-/
namespace Dewdrop.ExpressionBoundary

open Lexer (ByteSource Span)
open LexerLocation (lineBefore newline)

/-- The self-hosted parser can avoid a bounded gap scan for adjacent
tokens and test a single omitted byte directly. -/
def gapBreak (source : ByteSource) (cursor : Nat) (token : Span) : Bool :=
  if cursor = token.first then false
  else if token.first - cursor = 1 then newline (source cursor)
  else LexerLayout.lineEnd source cursor token.first != token.first

theorem gapBreak_eq (source : ByteSource) (cursor : Nat) (token : Span) (ordered : cursor ≤ token.first) :
    gapBreak source cursor token = lineBefore source cursor token := by
  unfold gapBreak
  split
  · simp [lineBefore, *]
  · split
    · apply Bool.eq_iff_iff.mpr
      rw [LexerLocation.lineBefore_forward source cursor token ordered]
      exact ⟨fun h => ⟨cursor, Nat.le_refl _, by omega, h⟩,
        fun ⟨i, lo, hi, h⟩ => by rwa [show i = cursor by omega] at h⟩
    · simp [lineBefore, *]

theorem gap_word_sub {cursor next : Nat} (ordered : cursor ≤ next) (bounded : next < UInt32.size) :
    (UInt32.ofNat next - UInt32.ofNat cursor).toNat = next - cursor := by
  have h1 := UInt32.toNat_ofNat_of_lt' (Nat.lt_of_le_of_lt ordered bounded)
  have h2 := UInt32.toNat_ofNat_of_lt' bounded
  rw [UInt32.toNat_sub_of_le _ _ (by rw [UInt32.le_iff_toNat_le, h1, h2]; exact ordered), h1, h2]

theorem scanned_gap (source : ByteSource) (cursor limit : Nat) (ordered : cursor ≤ limit) :
    let token := LexerComplete.scanRange source cursor limit
    gapBreak source cursor token = true ↔
      ∃ i, cursor ≤ i ∧ i < token.first ∧ newline (source i) = true := by
  dsimp only
  have forward := (LexerComplete.scan_bounds source cursor limit ordered).1
  rw [gapBreak_eq _ _ _ forward, LexerLocation.lineBefore_forward _ _ _ forward]

/-- The bootstrap stores a layout line-break flag on the current token.
`new_line()` additionally requires a previous token. -/
def bootstrapNewLine (hasPrevious layoutLineBreak : Bool) : Bool :=
  hasPrevious && layoutLineBreak

def bootstrapAllows (soft hasPrevious layoutLineBreak : Bool) : Bool :=
  soft || !(bootstrapNewLine hasPrevious layoutLineBreak)

private def breakIn (source : ByteSource) (first stop : Nat) : Bool :=
  (List.range (stop - first)).any fun i => newline (source (first + i))

private theorem breakIn_iff (source : ByteSource) (first stop : Nat) :
    breakIn source first stop = true ↔
      ∃ i, first ≤ i ∧ i < stop ∧ newline (source i) = true := by
  simp only [breakIn, List.any_eq_true, List.mem_range]
  exact ⟨fun ⟨i, hi, h⟩ => ⟨first + i, by omega, by omega, h⟩,
    fun ⟨i, lo, hi, h⟩ => ⟨i - first, by omega, by rwa [Nat.add_sub_of_le lo]⟩⟩

/-- Bootstrap layout handles whitespace individually, skips a line
comment up to its first delimiter, and scans a block comment's body
through the closing star. The closing slash is outside that byte scan. -/
private def itemFlag (source : ByteSource) (first stop : Nat) : Bool :=
  if Lexer.whitespace (source first) then newline (source first)
  else if source (first + 1) = 42 then breakIn source (first + 2) (stop - 1)
  else false

private theorem itemFlag_iff {source : ByteSource} {limit first stop : Nat}
    (item : LexerLayout.LayoutItem source limit first stop) :
    itemFlag source first stop = true ↔
      ∃ i, first ≤ i ∧ i < stop ∧ newline (source i) = true := by
  cases item with
  | space bound white =>
    simp only [itemFlag, white, ↓reduceIte]
    exact ⟨fun h => ⟨first, Nat.le_refl _, by omega, h⟩,
      fun ⟨i, lo, hi, h⟩ => by rwa [show i = first by omega] at h⟩
  | line room slash slash2 body =>
    rw [show itemFlag source first stop = false by simp [itemFlag, Lexer.whitespace, slash, slash2]]
    refine ⟨by simp, fun ⟨i, lo, hi, h⟩ => ?_⟩
    have past : first + 2 ≤ i := Nat.le_of_not_lt fun hlt => by
      rcases (by omega : i = first ∨ i = first + 1) with rfl | rfl <;> simp [slash, slash2, newline] at h
    have acc := body.accepted i past hi
    simp [LexerLayout.lineByte, newline] at acc h
    exact False.elim (h.elim acc.2 acc.1)
  | block room slash star body =>
    cases body with
    | closed closeAt lower _ pair _ =>
      have endSlash : source (closeAt + 1) = 47 := beq_iff_eq.mp (Bool.and_eq_true_iff.mp pair).2
      have white : Lexer.whitespace (source first) = false := by rw [slash]; decide
      simp only [itemFlag, white, Bool.false_eq_true, ↓reduceIte, star, breakIn_iff]
      refine ⟨fun ⟨i, lo, hi, h⟩ => ⟨i, by omega, by omega, h⟩, fun ⟨i, lo, hi, h⟩ => ⟨i, ?_, ?_, h⟩⟩
      · exact Nat.le_of_not_lt fun hlt => by
          rcases (by omega : i = first ∨ i = first + 1) with rfl | rfl <;> simp [slash, star, newline] at h
      · exact Nat.lt_of_le_of_ne (by omega) fun eq => by
          have : i = closeAt + 1 := by omega
          simp [this, endSlash, newline] at h

/-- The flag accumulated by the bootstrap across complete layout items. -/
def layoutFlag (source : ByteSource) (limit first : Nat) : Bool :=
  match step : LexerLayout.layoutStep source first limit with
  | none => false
  | some stop =>
    have _progress := (LexerLayout.layoutStep_bounds step).1
    have _bound := (LexerLayout.layoutStep_bounds step).2
    itemFlag source first stop || layoutFlag source limit stop
termination_by limit - first

theorem layoutFlag_iff (source : ByteSource) (limit first : Nat) :
    layoutFlag source limit first = true ↔
      ∃ i, first ≤ i ∧ i < LexerLayout.layoutEnd source first limit ∧ newline (source i) = true := by
  rw [layoutFlag]
  split
  · rename_i step
    rw [LexerLayout.layoutEnd_stops step]
    exact ⟨by simp, fun ⟨_, lo, hi, _⟩ => by omega⟩
  · rename_i stop step
    have advance := LexerLayout.layoutStep_bounds step
    have ordered := LexerLayout.layoutEnd_bounds source stop limit advance.2
    rw [Bool.or_eq_true, itemFlag_iff (LexerLayout.layoutStep_item.mp step),
      layoutFlag_iff source limit stop, LexerLayout.layoutEnd_step step]
    exact ⟨fun h => h.elim (fun ⟨i, lo, hi, p⟩ => ⟨i, lo, by omega, p⟩)
        (fun ⟨i, lo, hi, p⟩ => ⟨i, by omega, hi, p⟩),
      fun ⟨i, lo, hi, p⟩ => if h : i < stop then .inl ⟨i, lo, h, p⟩ else .inr ⟨i, by omega, hi, p⟩⟩
termination_by limit - first

theorem layoutFlag_eq_lineBefore (source : ByteSource) (cursor limit : Nat) (ordered : cursor ≤ limit) :
    layoutFlag source limit cursor = lineBefore source cursor (LexerComplete.scanRange source cursor limit) :=
  Bool.eq_iff_iff.mpr <| (layoutFlag_iff source limit cursor).trans
    (LexerLocation.lineBefore_after_layout source cursor limit _ ordered rfl).symm

/-- The ordinary binary continuation after precedence eligibility.
A soft context skips the gap test. -/
def selfHostAllows (soft : Bool) (source : ByteSource) (cursor : Nat) (token : Span) : Bool :=
  soft || !(gapBreak source cursor token)

theorem allows_eq_bootstrap (soft : Bool) (source : ByteSource) (cursor : Nat) (token : Span)
    (ordered : cursor ≤ token.first) (layoutLineBreak : Bool)
    (layoutExact : layoutLineBreak = lineBefore source cursor token) :
    selfHostAllows soft source cursor token = bootstrapAllows soft true layoutLineBreak := by
  simp [selfHostAllows, bootstrapAllows, bootstrapNewLine, layoutExact, gapBreak_eq _ _ _ ordered]

theorem scanned_allows_eq_bootstrap (soft : Bool) (source : ByteSource) (cursor limit : Nat)
    (ordered : cursor ≤ limit) :
    selfHostAllows soft source cursor (LexerComplete.scanRange source cursor limit) =
      bootstrapAllows soft true (layoutFlag source limit cursor) :=
  allows_eq_bootstrap soft source cursor _ (LexerComplete.scan_bounds source cursor limit ordered).1 _
    (layoutFlag_eq_lineBefore source cursor limit ordered)

structure Frame where
  minimum : Nat
  soft : Bool
  deriving DecidableEq, Repr

/-- The self-hosted binary and logical RHS calls use the tighter minimum
and inherit the parent's line policy. The bootstrap's logical RHS also
uses that minimum, while ordinary operators use its pending stack. -/
def Frame.rhs (frame : Frame) (grade : Nat) : Frame :=
  ⟨grade + 1, frame.soft⟩

def Frame.delimited (minimum : Nat) : Frame := ⟨minimum, true⟩

def nestingOf (depth : UInt32) : Nat := (depth &&& 2147483647).toNat

def softOf (depth : UInt32) : Bool := (depth &&& 2147483648) != 0

def minimumOf (mode : UInt32) : Nat :=
  let floor := (mode &&& 15).toNat
  if floor = 0 then 1 else floor

def Frame.ofWords (mode depth : UInt32) : Frame := ⟨minimumOf mode, softOf depth⟩

private theorem leastBits (word : UInt32) : (word &&& 15).toNat = word.toNat % 16 := by
  rw [UInt32.toNat_and]
  exact Nat.and_two_pow_sub_one_eq_mod _ 4

/-- The hint or logical-kind bits are all above the four-bit precedence
floor. The RHS floor is positive and fits in those four bits. -/
theorem rhsMode_minimum (grade : Nat) (upper : grade ≤ 10) (other : UInt32)
    (aligned : other.toNat % 16 = 0) :
    minimumOf (UInt32.ofNat (grade + 1) ||| other) = grade + 1 := by
  have fits : grade + 1 < UInt32.size := by change grade + 1 < 2 ^ 32; omega
  simp only [minimumOf, leastBits, UInt32.toNat_or, UInt32.toNat_ofNat_of_lt' fits,
    show (16 : Nat) = 2 ^ 4 by rfl, Nat.or_mod_two_pow, aligned, Nat.or_zero,
    Nat.mod_eq_of_lt (show grade + 1 < 2 ^ 4 by omega)]
  exact ite_eq_right (by omega)

theorem shiftedHint_aligned (hint : UInt32) : (hint <<< (4 : UInt32)).toNat % 16 = 0 := by
  rw [UInt32.toNat_shiftLeft]
  change ((hint.toNat <<< 4) % 2 ^ 32) % 16 = 0
  rw [Nat.shiftLeft_eq]
  omega

theorem nestingOf_eq (depth : UInt32) : nestingOf depth = depth.toNat % 2 ^ 31 := by
  unfold nestingOf
  rw [UInt32.toNat_and]
  exact Nat.and_two_pow_sub_one_eq_mod _ 31

private theorem softMask (depth : UInt32) :
    (depth &&& (2147483648 : UInt32)).toNat = 2 ^ 31 * (depth.toNat / 2 ^ 31) := by
  rw [UInt32.toNat_and]
  have size : depth.toNat < 2 ^ 32 := depth.toNat_lt
  have lo : (depth.toNat &&& 2 ^ 31) % 2 ^ 31 = 0 := by rw [Nat.and_mod_two_pow]; simp
  have hi : (depth.toNat &&& 2 ^ 31) / 2 ^ 31 = depth.toNat / 2 ^ 31 := by
    rw [Nat.and_div_two_pow, Nat.div_self (by decide : 0 < 2 ^ 31)]
    exact Nat.and_two_pow_sub_one_of_lt_two_pow (by omega : depth.toNat / 2 ^ 31 < 2 ^ 1)
  change depth.toNat &&& 2 ^ 31 = _
  omega

theorem softOf_iff (depth : UInt32) : softOf depth = true ↔ depth.toNat / 2 ^ 31 ≠ 0 := by
  rw [softOf, bne_iff_ne, ne_eq, ← UInt32.toNat_inj, softMask]
  change 2 ^ 31 * (depth.toNat / 2 ^ 31) ≠ 0 ↔ _
  omega

/-- A live expression frame passes its packed depth word plus one for
ordinary, logical, and unary recursive operands. The low masked depth
increments without carrying into the line-policy bit. -/
theorem rhsDepth (depth : UInt32) (admitted : nestingOf depth < 128) :
    nestingOf (depth + 1) = nestingOf depth + 1 ∧ softOf (depth + 1) = softOf depth := by
  rw [nestingOf_eq] at admitted
  have limit : depth.toNat < 2 ^ 32 := depth.toNat_lt
  have exactWord : (depth + 1).toNat = depth.toNat + 1 := by
    rw [UInt32.toNat_add, show (1 : UInt32).toNat = 1 from rfl, Nat.mod_eq_of_lt (by omega)]
  refine ⟨by rw [nestingOf_eq, nestingOf_eq, exactWord]; omega, Bool.eq_iff_iff.mpr ?_⟩
  rw [softOf_iff, softOf_iff, exactWord]; omega

theorem rhsWords (mode depth : UInt32) (admitted : nestingOf depth < 128)
    (grade : Nat) (upper : grade ≤ 10) (other : UInt32) (aligned : other.toNat % 16 = 0) :
    Frame.ofWords (UInt32.ofNat (grade + 1) ||| other) (depth + 1) =
      (Frame.ofWords mode depth).rhs grade := by
  simp only [Frame.ofWords, Frame.rhs, rhsMode_minimum grade upper other aligned, (rhsDepth depth admitted).2]

theorem delimitedDepth (nesting : UInt32) :
    nestingOf (nesting ||| 2147483648) = nestingOf nesting ∧ softOf (nesting ||| 2147483648) = true := by
  rw [nestingOf_eq, nestingOf_eq, softOf_iff, UInt32.toNat_or]
  change (nesting.toNat ||| 2 ^ 31) % 2 ^ 31 = _ ∧ (nesting.toNat ||| 2 ^ 31) / 2 ^ 31 ≠ 0
  rw [Nat.or_mod_two_pow, Nat.or_div_two_pow, Nat.div_self (by decide : 0 < 2 ^ 31)]
  exact ⟨by simp, by have := @Nat.right_le_or (nesting.toNat / 2 ^ 31) 1; omega⟩

def eligible (frame : Frame) (grade : Nat) : Bool := decide (frame.minimum ≤ grade)

def nextRhs (frame : Frame) (source : ByteSource) (cursor : Nat) (operator : Span) (grade : Nat) :
    Option Frame :=
  if eligible frame grade then
    if selfHostAllows frame.soft source cursor operator then some (frame.rhs grade) else none
  else none

theorem nextRhs_below_minimum (frame : Frame) (source : ByteSource) (cursor : Nat) (operator : Span)
    (grade : Nat) (smaller : grade < frame.minimum) : nextRhs frame source cursor operator grade = none := by
  simp [nextRhs, eligible, Nat.not_le_of_gt smaller]

theorem nextRhs_same_line (frame : Frame) (source : ByteSource) (cursor : Nat) (operator : Span) (grade : Nat)
    (ordered : cursor ≤ operator.first) (same : lineBefore source cursor operator = false) :
    nextRhs frame source cursor operator grade =
      (if eligible frame grade then some (frame.rhs grade) else none) := by
  simp [nextRhs, selfHostAllows, gapBreak_eq _ _ _ ordered, same]

theorem nextRhs_soft (frame : Frame) (source : ByteSource) (cursor : Nat) (operator : Span) (grade : Nat)
    (soft : frame.soft = true) :
    nextRhs frame source cursor operator grade =
      (if eligible frame grade then some (frame.rhs grade) else none) := by
  simp [nextRhs, selfHostAllows, soft]

theorem nextRhs_hard_break (frame : Frame) (source : ByteSource) (cursor : Nat) (operator : Span) (grade : Nat)
    (hard : frame.soft = false) (ordered : cursor ≤ operator.first)
    (physical : ∃ i, cursor ≤ i ∧ i < operator.first ∧ newline (source i) = true) :
    nextRhs frame source cursor operator grade = none := by
  have found := (LexerLocation.lineBefore_forward source cursor operator ordered).mpr physical
  simp [nextRhs, selfHostAllows, hard, gapBreak_eq _ _ _ ordered, found]

theorem nextRhs_propagates {frame next : Frame} {source : ByteSource} {cursor grade : Nat} {operator : Span}
    (entered : nextRhs frame source cursor operator grade = some next) :
    frame.minimum ≤ grade ∧ next.minimum = grade + 1 ∧ next.soft = frame.soft := by
  unfold nextRhs at entered
  split at entered <;> try contradiction
  split at entered <;> try contradiction
  cases Option.some.inj entered
  exact ⟨of_decide_eq_true ‹_›, rfl, rfl⟩

/-- Ordinary binary operator tags from `operator_tag`. The special
postfix and pattern-test branches precede this infix loop. -/
def operatorTag (source : ByteSource) (operator : Span) : Nat :=
  let first := (source operator.first).toNat
  if operator.stop - operator.first = 1 then
    if first = 60 then 258 else if first = 62 then 260 else first
  else if operator.stop - operator.first = 2 then
    let second := (source (operator.first + 1)).toNat
    if second = 61 ∧ first = 61 then 256
    else if second = 61 ∧ first = 33 then 257
    else if second = 61 ∧ first = 60 then 259
    else if second = 61 ∧ first = 62 then 261
    else if (first = 60 ∨ first = 62) ∧ second = first then first
    else if first = 38 ∧ second = 38 then 262
    else if first = 124 ∧ second = 124 then 263
    else 0
  else 0

def binaryGrade (op : Nat) : Nat :=
  if op = 263 then 1 else if op = 262 then 2 else if op = 124 then 3
  else if op = 94 then 4 else if op = 38 then 5
  else if op = 256 ∨ op = 257 then 6
  else if 256 ≤ op ∧ op ≤ 261 then 7
  else if op = 60 ∨ op = 62 then 8
  else if op = 43 ∨ op = 45 then 9
  else if op = 42 ∨ op = 47 ∨ op = 37 then 10 else 0

theorem binaryGrade_bound (op : Nat) : binaryGrade op ≤ 10 := by
  unfold binaryGrade
  repeat' first | split | decide

/-- Look ahead from the previous operand's stop. A refused operator
leaves that stop as the end of the completed expression. -/
def scanInfix (frame : Frame) (source : ByteSource) (cursor limit : Nat) : Option Frame :=
  let operator := LexerComplete.scanRange source cursor limit
  nextRhs frame source cursor operator (binaryGrade (operatorTag source operator))

/-- With the ordinary operator eligibility supplied, the positions of the
line guard and the eligibility guard give the same admission decision. -/
theorem scanInfix_eq_bootstrap (frame : Frame) (source : ByteSource) (cursor limit : Nat)
    (ordered : cursor ≤ limit) :
    let operator := LexerComplete.scanRange source cursor limit
    let grade := binaryGrade (operatorTag source operator)
    (scanInfix frame source cursor limit).isSome =
      (bootstrapAllows frame.soft true (layoutFlag source limit cursor) && eligible frame grade) := by
  simp only [scanInfix, nextRhs, scanned_allows_eq_bootstrap frame.soft source cursor limit ordered]
  cases eligible frame _ <;> cases bootstrapAllows frame.soft true (layoutFlag source limit cursor) <;> rfl

theorem scanInfix_unchanged (frame : Frame) (source : ByteSource) (cursor limit : Nat)
    (ordered : cursor ≤ limit) (allows : frame.soft = true ∨ layoutFlag source limit cursor = false) :
    let operator := LexerComplete.scanRange source cursor limit
    let grade := binaryGrade (operatorTag source operator)
    scanInfix frame source cursor limit = (if eligible frame grade then some (frame.rhs grade) else none) := by
  rcases allows with soft | same
  · exact nextRhs_soft frame source cursor _ _ soft
  · rw [layoutFlag_eq_lineBefore source cursor limit ordered] at same
    exact nextRhs_same_line frame source cursor _ _ (LexerComplete.scan_bounds _ _ _ ordered).1 same

theorem scanInfix_hard_break (frame : Frame) (source : ByteSource) (cursor limit : Nat)
    (ordered : cursor ≤ limit) (hard : frame.soft = false)
    (physical : ∃ i, cursor ≤ i ∧ i < LexerLayout.layoutEnd source cursor limit ∧
      newline (source i) = true) :
    scanInfix frame source cursor limit = none :=
  nextRhs_hard_break frame source cursor _ _ hard (LexerComplete.scan_bounds _ _ _ ordered).1 physical

/-- At an operand entry the parser begins by scanning the next token.
This is the initial unary call in the bootstrap and the initial scan in
the self-hosted recursive expression call. -/
def operandHead (source : ByteSource) (cursor limit : Nat) : Span :=
  LexerComplete.scanRange source cursor limit

def rhsHead (source : ByteSource) (operator : Span) (limit : Nat) : Span :=
  operandHead source operator.stop limit

theorem operand_after_break (source : ByteSource) (cursor limit : Nat) (ordered : cursor ≤ limit)
    (hasToken : (LexerLayout.layoutEnd source cursor limit) < limit)
    (physical : ∃ i, cursor ≤ i ∧ i < LexerLayout.layoutEnd source cursor limit ∧
      newline (source i) = true) :
    let operand := operandHead source cursor limit
    lineBefore source cursor operand = true ∧ cursor < operand.first ∧
      operand.first < operand.stop ∧ operand.stop ≤ limit := by
  have bounds := LexerComplete.scan_bounds source cursor limit ordered
  have first := (LexerLocation.lineBefore_after_layout source cursor limit
    (LexerComplete.scanRange source cursor limit) ordered rfl).mpr physical
  obtain ⟨_, lo, hi, _⟩ := physical
  exact ⟨first, by change cursor < LexerLayout.layoutEnd source cursor limit; omega,
    bounds.2.2.2 hasToken, bounds.2.2.1⟩

theorem rhs_operand_after_break (source : ByteSource) (operator : Span) (limit : Nat)
    (ordered : operator.stop ≤ limit)
    (hasToken : LexerLayout.layoutEnd source operator.stop limit < limit)
    (physical : ∃ i, operator.stop ≤ i ∧ i < LexerLayout.layoutEnd source operator.stop limit ∧
      newline (source i) = true) :
    let operand := rhsHead source operator limit
    lineBefore source operator.stop operand = true ∧ operator.stop < operand.first ∧
      operand.first < operand.stop ∧ operand.stop ≤ limit :=
  operand_after_break source operator.stop limit ordered hasToken physical

inductive Sign where
  | plus | minus
  deriving DecidableEq, Repr

/-- Only one-byte sign tokens have the ambiguous prefix/infix role.
The ordinary infix grade for either sign is 9. -/
def prefixSign (source : ByteSource) (token : Span) : Option Sign :=
  if token.stop - token.first = 1 then
    if source token.first = 43 then some .plus
    else if source token.first = 45 then some .minus
    else none
  else none

theorem prefixSign_grade {source : ByteSource} {token : Span} {sign : Sign}
    (signedHead : prefixSign source token = some sign) :
    binaryGrade (operatorTag source token) = 9 := by
  unfold prefixSign at signedHead
  split at signedHead <;> try contradiction
  split at signedHead
  · simp [operatorTag, binaryGrade, *]
  · split at signedHead <;> try contradiction
    simp [operatorTag, binaryGrade, *]

theorem signed_hard_break (frame : Frame) (source : ByteSource) (cursor limit : Nat)
    (ordered : cursor ≤ limit) (hard : frame.soft = false) (sign : Sign)
    (signedHead : prefixSign source (operandHead source cursor limit) = some sign)
    (physical : ∃ i, cursor ≤ i ∧ i < LexerLayout.layoutEnd source cursor limit ∧
      newline (source i) = true) :
    let following := LexerComplete.scanRange source cursor limit
    scanInfix frame source cursor limit = none ∧ prefixSign source following = some sign :=
  ⟨scanInfix_hard_break frame source cursor limit ordered hard physical, signedHead⟩

theorem signed_continues (frame : Frame) (source : ByteSource) (cursor limit : Nat)
    (ordered : cursor ≤ limit) (admitted : frame.minimum ≤ 9) (sign : Sign)
    (signedHead : prefixSign source (operandHead source cursor limit) = some sign)
    (layout : frame.soft = true ∨ layoutFlag source limit cursor = false) :
    let following := LexerComplete.scanRange source cursor limit
    scanInfix frame source cursor limit = some (frame.rhs 9) ∧
      prefixSign source following = some sign := by
  have h := scanInfix_unchanged frame source cursor limit ordered layout
  dsimp only at h
  rw [show binaryGrade (operatorTag source (LexerComplete.scanRange source cursor limit)) = 9 from
    prefixSign_grade signedHead] at h
  exact ⟨by simpa [eligible, admitted] using h, signedHead⟩

/-- These production branches use the ordinary line helper directly. -/
def followingAllows (soft : Bool) (source : ByteSource) (cursor : Nat) (token : Span) : Bool :=
  soft || !(lineBefore source cursor token)

theorem following_eq_bootstrap (soft : Bool) (source : ByteSource) (cursor limit : Nat)
    (ordered : cursor ≤ limit) :
    followingAllows soft source cursor (LexerComplete.scanRange source cursor limit) =
      bootstrapAllows soft true (layoutFlag source limit cursor) := by
  simp [followingAllows, bootstrapAllows, bootstrapNewLine, layoutFlag_eq_lineBefore _ _ _ ordered]

theorem following_after_hard_break (source : ByteSource) (cursor limit : Nat) (ordered : cursor ≤ limit)
    (physical : ∃ i, cursor ≤ i ∧ i < LexerLayout.layoutEnd source cursor limit ∧ newline (source i) = true) :
    followingAllows false source cursor (LexerComplete.scanRange source cursor limit) = false := by
  have found := (LexerLocation.lineBefore_after_layout source cursor limit
    (LexerComplete.scanRange source cursor limit) ordered rfl).mpr physical
  simp [followingAllows, found]

private def headTag (source : ByteSource) (token : Span) : Nat :=
  if token.first = token.stop then 0 else (source token.first).toNat

inductive PrimaryHead where
  | functionPointer
  | identifier (typedVector : Bool)
  deriving DecidableEq, Repr

inductive PrimarySuffix where
  | indirectCall | namedCall | typedVector | qualified
  deriving DecidableEq, Repr

/-- The primary dispatch has already recognized a local function-pointer
binding or reached the ordinary unbound identifier branch. The Boolean
argument there is the pre-existing typed-vector kind check. Qualification
is dispatched before looking up the selected qualified operation. -/
def primaryDispatch (head : PrimaryHead) (soft : Bool) (source : ByteSource) (cursor : Nat)
    (token : Span) : Option PrimarySuffix :=
  let tag := headTag source token
  match head with
  | .functionPointer =>
    if tag == 40 && followingAllows soft source cursor token then some .indirectCall else none
  | .identifier typedVector =>
    if tag == 40 && followingAllows soft source cursor token then some .namedCall
    else if tag == 60 && token.stop - token.first == 1 && typedVector &&
        followingAllows soft source cursor token then some .typedVector
    else if tag == 58 && token.stop - token.first == 2 && source (token.stop - 1) == 58 &&
        followingAllows soft source cursor token then some .qualified
    else none

theorem primaryDispatch_filter (head : PrimaryHead) (soft : Bool) (source : ByteSource)
    (cursor : Nat) (token : Span) :
    primaryDispatch head soft source cursor token =
      (if followingAllows soft source cursor token then primaryDispatch head true source cursor token else none) := by
  cases soft with
  | true => rfl
  | false =>
    cases head <;> cases blocked : lineBefore source cursor token <;>
      simp [primaryDispatch, followingAllows, blocked]

def scanPrimary (head : PrimaryHead) (soft : Bool) (source : ByteSource) (cursor limit : Nat) :
    Option PrimarySuffix :=
  primaryDispatch head soft source cursor (LexerComplete.scanRange source cursor limit)

/-- Apply the bootstrap line policy to the same recognized primary suffix.
Suffix and callee lookup remain the work of their respective parsers. -/
theorem scanPrimary_eq_bootstrap (head : PrimaryHead) (soft : Bool) (source : ByteSource) (cursor limit : Nat)
    (ordered : cursor ≤ limit) :
    scanPrimary head soft source cursor limit =
      (if bootstrapAllows soft true (layoutFlag source limit cursor) then
        scanPrimary head true source cursor limit else none) := by
  unfold scanPrimary
  rw [primaryDispatch_filter, following_eq_bootstrap _ _ _ _ ordered]

theorem scanPrimary_hard_break (head : PrimaryHead) (source : ByteSource) (cursor limit : Nat)
    (ordered : cursor ≤ limit)
    (physical : ∃ i, cursor ≤ i ∧ i < LexerLayout.layoutEnd source cursor limit ∧ newline (source i) = true) :
    scanPrimary head false source cursor limit = none := by
  unfold scanPrimary
  rw [primaryDispatch_filter, following_after_hard_break _ _ _ ordered physical]
  rfl

inductive Postfix where
  | index | member
  deriving DecidableEq, Repr

def postfixKind (op : Nat) : Option Postfix :=
  if op = 91 then some .index else if op = 46 then some .member else none

def isSpelling (source : ByteSource) (token : Span) : Bool :=
  decide (token.stop - token.first = 2) && source token.first == 105 && source (token.first + 1) == 115

theorem isSpelling_neither_infix_nor_postfix {source : ByteSource} {token : Span}
    (recognized : isSpelling source token = true) :
    operatorTag source token = 0 ∧ postfixKind (operatorTag source token) = none := by
  simp only [isSpelling, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at recognized
  obtain ⟨⟨width, first⟩, second⟩ := recognized
  simp [operatorTag, postfixKind, width, first, second]

inductive TailDispatch where
  | stop | postfix (kind : Postfix) | valueIs | infix
  deriving DecidableEq, Repr

private def stopAtBreak (soft : Bool) (source : ByteSource) (cursor : Nat) (token : Span)
    (continued : TailDispatch) : TailDispatch :=
  if !soft && lineBefore source cursor token then .stop else continued

private theorem stopAtBreak_eq (soft : Bool) (source : ByteSource) (cursor : Nat) (token : Span)
    (continued : TailDispatch) :
    stopAtBreak soft source cursor token continued =
      (if followingAllows soft source cursor token then continued else .stop) := by
  cases soft <;> cases blocked : lineBefore source cursor token <;>
    simp [stopAtBreak, followingAllows, blocked]

def floorOf (mode : UInt32) : Nat := (mode &&& 15).toNat

/-- Indexing and member selection run before the value-level is branch.
An ordinary infix candidate continues to the already modeled grade test.
The zero floor leaves is for the enclosing ungrouped conditional. -/
def tailDispatch (mode : UInt32) (soft : Bool) (source : ByteSource) (cursor : Nat) (token : Span) :
    TailDispatch :=
  let op := operatorTag source token
  match postfixKind op with
  | some kind => stopAtBreak soft source cursor token (.postfix kind)
  | none =>
    if op = 0 ∧ minimumOf mode ≤ 7 ∧ isSpelling source token = true then
      if floorOf mode = 0 then .stop else stopAtBreak soft source cursor token .valueIs
    else .infix

def scanTail (mode : UInt32) (soft : Bool) (source : ByteSource) (cursor limit : Nat) : TailDispatch :=
  tailDispatch mode soft source cursor (LexerComplete.scanRange source cursor limit)

theorem scanTail_postfix_eq_bootstrap (mode : UInt32) (soft : Bool) (source : ByteSource)
    (cursor limit : Nat) (ordered : cursor ≤ limit) (kind : Postfix)
    (candidate : postfixKind (operatorTag source (LexerComplete.scanRange source cursor limit)) = some kind) :
    scanTail mode soft source cursor limit =
      (if bootstrapAllows soft true (layoutFlag source limit cursor) then .postfix kind else .stop) := by
  simp only [scanTail, tailDispatch, candidate, stopAtBreak_eq, following_eq_bootstrap _ _ _ _ ordered]

theorem scanTail_valueIs_eq_bootstrap (mode : UInt32) (soft : Bool) (source : ByteSource)
    (cursor limit : Nat) (ordered : cursor ≤ limit) (ordinary : floorOf mode ≠ 0)
    (eligible : minimumOf mode ≤ 7)
    (recognized : isSpelling source (LexerComplete.scanRange source cursor limit) = true) :
    scanTail mode soft source cursor limit =
      (if bootstrapAllows soft true (layoutFlag source limit cursor) then .valueIs else .stop) := by
  have shape := isSpelling_neither_infix_nor_postfix recognized
  simp only [scanTail, tailDispatch, shape.1, show postfixKind 0 = none by rfl, eligible, recognized, ordinary,
    and_self, ↓reduceIte, stopAtBreak_eq, following_eq_bootstrap _ _ _ _ ordered]

/-- Both conditional parsers explicitly take a visible is token after
successful subject parsing. The returned cursor is the pattern entry. -/
def conditionalPattern (source : ByteSource) (subjectStop limit : Nat) : Option Nat :=
  let token := LexerComplete.scanRange source subjectStop limit
  if isSpelling source token then some token.stop else none

theorem conditional_is_dispatch (mode : UInt32) (soft : Bool) (source : ByteSource)
    (subjectStop limit : Nat) (reserved : floorOf mode = 0)
    (recognized : isSpelling source (LexerComplete.scanRange source subjectStop limit) = true) :
    scanTail mode soft source subjectStop limit = .stop ∧
      conditionalPattern source subjectStop limit = some (LexerComplete.scanRange source subjectStop limit).stop := by
  have shape := isSpelling_neither_infix_nor_postfix recognized
  have minimum : minimumOf mode = 1 := by simp [minimumOf, show (mode &&& 15).toNat = 0 from reserved]
  simp [scanTail, tailDispatch, shape.1, postfixKind, recognized, reserved, minimum, conditionalPattern]

/-- The dedicated pattern guard begins at precedence two in a hard
frame. Ordinary logical conjunction uses grade two and gives its RHS a
minimum of three. Here the parser just consumed the special separator. -/
def conditionalGuard (hasPattern : Bool) (source : ByteSource) (patternStop limit : Nat) :
    Option (Nat × Frame) :=
  let token := LexerComplete.scanRange source patternStop limit
  if hasPattern && operatorTag source token == 262 then some (token.stop, ⟨2, false⟩) else none

theorem conditional_guard_dispatch (source : ByteSource) (patternStop limit : Nat)
    (recognized : operatorTag source (LexerComplete.scanRange source patternStop limit) = 262) :
    conditionalGuard true source patternStop limit =
      some ((LexerComplete.scanRange source patternStop limit).stop, ⟨2, false⟩) := by
  simp [conditionalGuard, recognized]

end Dewdrop.ExpressionBoundary
