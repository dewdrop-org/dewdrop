import Dewdrop.Lexer
import Dewdrop.ScalarSource

/-!
The portable lexer's numeric-token boundary (`self_host/10_frontend/lexer.dew`,
`numeric_end`) and integer literal decoding (`integer_literal` in
`self_host/30_backends/scalar_wasm.dew`). Input to the scanner starts at the token, after
layout. Unary `-` is a separate token and supplies the decoder's sign flag.
The scanner consumes decimal fraction and exponent syntax where the compiler
does. Floating-point decoding and type inference for floating contexts are
outside the integer model.
-/

namespace Dewdrop.NumericLiteral

abbrev Bytes := List UInt8

def byteAt (input : Bytes) : Lexer.ByteSource := fun index => input[index]?.getD 0

/-- A consumed byte prefix, together with its exact remaining input. -/
structure Cut (input : Bytes) where
  token : Bytes
  rest : Bytes
  exactBytes : token ++ rest = input

private def isBinaryPrefix (byte : UInt8) : Bool := byte == 98 || byte == 66
private def isHexPrefix (byte : UInt8) : Bool := byte == 120 || byte == 88

/-- Consume the numeric lexeme at the current input position. An invalid
    integer can still be a numeric lexeme, such as `0b2u8` or `42wrong`. -/
def scanNumber (input : Bytes) : Option (Cut input) :=
  if Lexer.digit (byteAt input 0) then
    let stop := Lexer.numericEnd (byteAt input) 0 input.length
    some ⟨input.take stop, input.drop stop, List.take_append_drop stop input⟩
  else none

theorem scanNumber_span (input : Bytes) (cut : Cut input) (accepted : scanNumber input = some cut) :
    Lexer.digit (byteAt input 0) = true ∧ 0 < cut.token.length ∧
      cut.token.length = Lexer.numericEnd (byteAt input) 0 input.length := by
  by_cases head : Lexer.digit (byteAt input 0) = true
  · have nonempty : 0 < input.length := by
      cases input with
      | nil => simp [byteAt, Lexer.digit] at head
      | cons => simp
    obtain ⟨progress, span⟩ := Lexer.numericEnd_correct (byteAt input) 0 input.length nonempty
    simp [scanNumber, head] at accepted
    subst cut
    simp [head, List.length_take, Nat.min_eq_left span.upper, progress]
  · simp [scanNumber, head] at accepted

inductive Radix where
  | binary | decimal | hexadecimal
  deriving DecidableEq, Repr

def Radix.base : Radix → Nat
  | .binary => 2
  | .decimal => 10
  | .hexadecimal => 16

def splitRadix (token : Bytes) : Radix × Bytes :=
  match token with
  | 48 :: marker :: rest =>
    if isHexPrefix marker then (.hexadecimal, rest)
    else if isBinaryPrefix marker then (.binary, rest) else (.decimal, token)
  | _ => (.decimal, token)

def Digit (radix : Radix) (byte : UInt8) (value : Nat) : Prop :=
  value < radix.base ∧ ((value < 10 ∧ byte.toNat = 48 + value) ∨
    (radix = .hexadecimal ∧ 10 ≤ value ∧ (byte.toNat = 55 + value ∨ byte.toNat = 87 + value)))

def digitValue (radix : Radix) (byte : UInt8) : Option Nat :=
  let n := byte.toNat
  if 48 ≤ n ∧ n ≤ 57 then
    let value := n - 48
    if value < radix.base then some value else none
  else if radix = .hexadecimal ∧ 65 ≤ n ∧ n ≤ 70 then some (n - 55)
  else if radix = .hexadecimal ∧ 97 ≤ n ∧ n ≤ 102 then some (n - 87)
  else none

theorem digitValue_sound {radix : Radix} {byte : UInt8} {value : Nat}
    (decoded : digitValue radix byte = some value) : Digit radix byte value := by
  dsimp only [digitValue] at decoded
  split at decoded
  · rename_i span
    split at decoded
    · rename_i fits
      injection decoded with equal
      subst value
      exact ⟨fits, .inl ⟨by omega, by omega⟩⟩
    · cases decoded
  · split at decoded
    · rename_i span
      obtain ⟨hex, lower, upper⟩ := span
      injection decoded with equal
      subst value radix
      exact ⟨by change byte.toNat - 55 < 16; omega, .inr ⟨rfl, by omega, .inl (by omega)⟩⟩
    · split at decoded
      · rename_i span
        obtain ⟨hex, lower, upper⟩ := span
        injection decoded with equal
        subst value radix
        exact ⟨by change byte.toNat - 87 < 16; omega, .inr ⟨rfl, by omega, .inr (by omega)⟩⟩
      · cases decoded

theorem digitValue_complete {radix : Radix} {byte : UInt8} {value : Nat}
    (valid : Digit radix byte value) : digitValue radix byte = some value := by
  obtain ⟨fits, decimal | ⟨hex, minHex, spelling⟩⟩ := valid
  · rcases decimal with ⟨below, text⟩
    simp [digitValue, text, fits, show 48 + value ≤ 57 by omega]
  · subst radix
    change value < 16 at fits
    rcases spelling with text | text
    · simp [digitValue, text, show ¬55 + value ≤ 57 by omega,
        show 65 ≤ 55 + value by omega, show 55 + value ≤ 70 by omega,
        show 55 + value - 55 = value by omega]
    · simp [digitValue, text, show ¬87 + value ≤ 57 by omega,
        show ¬87 + value ≤ 70 by omega, show 97 ≤ 87 + value by omega,
        show 87 + value ≤ 102 by omega, show 87 + value - 87 = value by omega]

/-- A greedy run of radix digits. The state is true exactly when it is legal
    to stop or to consume a separator. A separator requires another digit. -/
inductive Reading (radix : Radix) : Bool → Bytes → Bytes → List Nat → Prop where
  | stopped : Reading radix true [] [] []
  | digit : Digit radix byte value → Reading radix true rest suffix digits →
    Reading radix ready (byte :: rest) suffix (value :: digits)
  | separator : Reading radix false rest suffix digits → Reading radix true (95 :: rest) suffix digits
  | stopAtSuffix : byte ≠ 95 → (∀ value, ¬ Digit radix byte value) →
    Reading radix true (byte :: rest) (byte :: rest) []

def readDigits (radix : Radix) (ready : Bool) : Bytes → Option (List Nat × Bytes)
  | [] => if ready then some ([], []) else none
  | byte :: rest =>
    if byte = 95 then
      if ready then readDigits radix false rest else none
    else
      match digitValue radix byte with
      | some digit => (readDigits radix true rest).map fun (digits, suffix) => (digit :: digits, suffix)
      | none => if ready then some ([], byte :: rest) else none

theorem readDigits_sound (radix : Radix) (input : Bytes) (ready : Bool)
    (accepted : readDigits radix ready input = some (digits, suffix)) : Reading radix ready input suffix digits := by
  induction input generalizing ready digits suffix with
  | nil =>
    cases ready <;> simp [readDigits] at accepted
    obtain ⟨rfl, rfl⟩ := accepted
    exact .stopped
  | cons byte rest ih =>
    by_cases separator : byte = 95
    · subst byte
      cases ready <;> simp [readDigits] at accepted
      exact .separator (ih false accepted)
    · cases decoded : digitValue radix byte with
      | none =>
        cases ready <;> simp [readDigits, separator, decoded] at accepted
        obtain ⟨rfl, rfl⟩ := accepted
        exact .stopAtSuffix separator fun value valid => by
          have impossible := digitValue_complete valid
          rw [decoded] at impossible
          cases impossible
      | some digit =>
        cases followed : readDigits radix true rest with
        | none => simp [readDigits, separator, decoded, followed] at accepted
        | some tail =>
          rcases tail with ⟨digits', suffix'⟩
          have equal : digit :: digits' = digits ∧ suffix' = suffix := by
            simpa [readDigits, separator, decoded, followed] using accepted
          rw [← equal.1, ← equal.2]
          exact .digit (digitValue_sound decoded) (ih true followed)

theorem Reading.readDigits (reading : Reading radix ready input suffix digits) :
    readDigits radix ready input = some (digits, suffix) := by
  induction reading with
  | stopped => rfl
  | separator _ ih => simp [NumericLiteral.readDigits, ih]
  | @digit byte value rest suffix digits ready valid _ ih =>
    have decoded := digitValue_complete valid
    have notSeparator : byte ≠ 95 := by
      intro equal
      subst byte
      have invalid : digitValue radix 95 = none := by cases radix <;> decide
      rw [invalid] at decoded
      cases decoded
    simp [NumericLiteral.readDigits, notSeparator, decoded, ih]
  | @stopAtSuffix byte rest notSeparator noDigit =>
    have invalid : digitValue radix byte = none := by
      cases decoded : digitValue radix byte with
      | none => rfl
      | some value => exact False.elim (noDigit value (digitValue_sound decoded))
    simp [NumericLiteral.readDigits, notSeparator, invalid]

theorem Reading.digitsInRange (reading : Reading radix ready input suffix digits) :
    ∀ digit ∈ digits, digit < radix.base := by
  induction reading with
  | stopped | stopAtSuffix => simp
  | separator _ ih => exact ih
  | digit valid _ ih =>
    intro digit present
    rw [List.mem_cons] at present
    rcases present with rfl | later
    · exact valid.1
    · exact ih digit later

def wordModulus : Nat := 2 ^ 64

def extend (radix : Radix) (value digit : Nat) : Nat := value * radix.base + digit

def magnitude (radix : Radix) (initial : Nat) (digits : List Nat) : Nat :=
  digits.foldl (extend radix) initial

/-- The compiler's overflow test before accepting the next digit. Hex and
    binary test the upper bits that a shift would discard. -/
def stepFits (radix : Radix) (value digit : Nat) : Prop :=
  match radix with
  | .binary => value < 2 ^ 63
  | .decimal => value ≤ (wordModulus - 1 - digit) / 10
  | .hexadecimal => value < 2 ^ 60

instance (radix : Radix) (value digit : Nat) : Decidable (stepFits radix value digit) :=
  match radix with
  | .binary => inferInstanceAs (Decidable (value < 2 ^ 63))
  | .decimal => inferInstanceAs (Decidable (value ≤ (wordModulus - 1 - digit) / 10))
  | .hexadecimal => inferInstanceAs (Decidable (value < 2 ^ 60))

theorem stepFits_iff (radix : Radix) (value digit : Nat) (valid : digit < radix.base) :
    stepFits radix value digit ↔ extend radix value digit < wordModulus := by
  cases radix with
  | binary | hexadecimal => simp [stepFits, extend, Radix.base, wordModulus] at valid ⊢; omega
  | decimal =>
    simp only [stepFits, extend, Radix.base] at valid ⊢
    rw [Nat.le_div_iff_mul_le (by decide)]
    unfold wordModulus
    omega

/-- For a radix digit, the bitwise operation used for the shifted forms is
    the same as a Horner step on natural numbers. -/
theorem binary_shift (value digit : Nat) (fits : digit < 2) :
    (value <<< 1) ||| digit = extend .binary value digit := by
  rw [← Nat.shiftLeft_add_eq_or_of_lt (i := 1) fits, Nat.shiftLeft_eq]
  rfl

theorem hexadecimal_shift (value digit : Nat) (fits : digit < 16) :
    (value <<< 4) ||| digit = extend .hexadecimal value digit := by
  rw [← Nat.shiftLeft_add_eq_or_of_lt (i := 4) fits, Nat.shiftLeft_eq]
  rfl

def checkedMagnitude (radix : Radix) : Nat → List Nat → Option Nat
  | initial, [] => some initial
  | initial, digit :: rest =>
    if stepFits radix initial digit then checkedMagnitude radix (extend radix initial digit) rest else none

private theorem initial_le_magnitude (radix : Radix) (initial : Nat) (digits : List Nat) :
    initial ≤ magnitude radix initial digits := by
  induction digits generalizing initial with
  | nil => exact Nat.le_refl _
  | cons digit rest ih =>
    change initial ≤ magnitude radix (extend radix initial digit) rest
    have nonzero : 0 < radix.base := by cases radix <;> decide
    have step : initial ≤ extend radix initial digit :=
      Nat.le_trans (Nat.le_mul_of_pos_right _ nonzero) (Nat.le_add_right _ _)
    exact Nat.le_trans step (ih _)

theorem checkedMagnitude_iff (radix : Radix) (initial : Nat) (digits : List Nat) (result : Nat)
    (initialFits : initial < wordModulus) (valid : ∀ digit ∈ digits, digit < radix.base) :
    checkedMagnitude radix initial digits = some result ↔
      result = magnitude radix initial digits ∧ result < wordModulus := by
  induction digits generalizing initial with
  | nil =>
    simp only [checkedMagnitude, magnitude, List.foldl_nil, Option.some.injEq]
    constructor
    · intro same
      subst result
      exact ⟨rfl, initialFits⟩
    · intro exact
      exact exact.1.symm
  | cons digit rest ih =>
    have digitValid := valid digit (by simp)
    have restValid : ∀ digit ∈ rest, digit < radix.base := fun d present => valid d (by simp [present])
    change (if stepFits radix initial digit then checkedMagnitude radix (extend radix initial digit) rest
      else none) = some result ↔
      result = magnitude radix (extend radix initial digit) rest ∧ result < wordModulus
    by_cases step : stepFits radix initial digit
    · rw [ite_eq_left step, ih _ ((stepFits_iff _ _ _ digitValid).mp step) restValid]
    · simp only [ite_eq_right step, reduceCtorEq, false_iff, not_and]
      intro exact
      rw [exact]
      have grows := initial_le_magnitude radix (extend radix initial digit) rest
      exact fun fits => step ((stepFits_iff _ _ _ digitValid).mpr (Nat.lt_of_le_of_lt grows fits))

inductive IntType where
  | u8 | i8 | u16 | i16 | u32 | i32 | u64 | i64 | usize | isize
  deriving DecidableEq, Repr

inductive WordWidth where
  | w32 | w64
  deriving DecidableEq, Repr

def WordWidth.bits : WordWidth → Nat
  | .w32 => 32
  | .w64 => 64

def IntType.bits (target : WordWidth) : IntType → Nat
  | .u8 | .i8 => 8
  | .u16 | .i16 => 16
  | .u32 | .i32 => 32
  | .u64 | .i64 => 64
  | .usize | .isize => target.bits

def IntType.signed : IntType → Bool
  | .i8 | .i16 | .i32 | .i64 | .isize => true
  | _ => false

def IntType.typeCode (target : WordWidth) : IntType → UInt32
  | .u32 => 1
  | .i32 => 2
  | .u64 => 3
  | .i64 => 4
  | .u8 => 6
  | .i8 => 11
  | .u16 => 12
  | .i16 => 13
  | .usize => if target = .w64 then 14 else 18
  | .isize => if target = .w64 then 15 else 19

def suffixType (spelling : Bytes) : Option IntType := do
  let text ← String.fromUTF8? ⟨spelling.toArray⟩
  match text with
  | "u8" => some .u8
  | "i8" => some .i8
  | "u16" => some .u16
  | "i16" => some .i16
  | "u32" | "U" => some .u32
  | "i32" => some .i32
  | "u64" => some .u64
  | "i64" => some .i64
  | "usize" => some .usize
  | "isize" => some .isize
  | _ => none

def selectType (hint : Option IntType) (suffix : Bytes) : Option IntType :=
  if suffix.isEmpty then some (hint.getD .i32) else suffixType suffix

def numericLimit (target : WordWidth) (type : IntType) (negative : Bool) : Nat :=
  if type.signed then 2 ^ (type.bits target - 1) - (if negative then 0 else 1)
  else 2 ^ type.bits target - 1

/-- Source integer bits as stored by `constant_node`. Narrow signed negative
    constants are sign extended to the i32 storage width. -/
def literalBits (target : WordWidth) (type : IntType) (negative : Bool) (value : Nat) : UInt64 :=
  let width := if type.signed then max 32 (type.bits target) else type.bits target
  let modulus := 2 ^ width
  UInt64.ofNat (if negative then (modulus - value) % modulus else value)

structure Literal where
  type : IntType
  magnitude : Nat
  bits : UInt64
  deriving DecidableEq, Repr

def Literal.tapeWords (target : WordWidth) (literal : Literal) : UInt32 × UInt32 × UInt32 :=
  (literal.type.typeCode target, literal.bits.toUInt32, (literal.bits >>> 32).toUInt32)

/-- Decode a whole numeric token in the integer-expression path. Token start
    and end come from the scanner, so an unrecognized suffix rejects the whole
    token. The signed default is the self-hosted `.dew` default. -/
def decodeToken (target : WordWidth) (hint : Option IntType) (negative : Bool)
    (token : Bytes) : Option Literal := do
  let first :: _ := token | none
  if !Lexer.digit first then none else
    let (radix, body) := splitRadix token
    let (digits, suffix) ← readDigits radix false body
    let type ← selectType hint suffix
    let value ← checkedMagnitude radix 0 digits
    if value ≤ numericLimit target type negative then
      some ⟨type, value, literalBits target type negative value⟩
    else none

theorem decodeToken_sound (target : WordWidth) (hint : Option IntType) (negative : Bool)
    (token : Bytes) (literal : Literal) (accepted : decodeToken target hint negative token = some literal) :
    ∃ radix body digits suffix, splitRadix token = (radix, body) ∧ Reading radix false body suffix digits ∧
      selectType hint suffix = some literal.type ∧ literal.magnitude = magnitude radix 0 digits ∧
      literal.magnitude < wordModulus ∧ literal.magnitude ≤ numericLimit target literal.type negative ∧
      literal.bits = literalBits target literal.type negative literal.magnitude := by
  cases token with
  | nil => simp [decodeToken] at accepted
  | cons first rest =>
    by_cases begins : Lexer.digit first = true
    · rcases radixRead : splitRadix (first :: rest) with ⟨radix, body⟩
      cases digitRead : readDigits radix false body with
      | none => simp [decodeToken, begins, radixRead, digitRead] at accepted
      | some split =>
        rcases split with ⟨digits, suffix⟩
        cases chosen : selectType hint suffix with
        | none => simp [decodeToken, begins, radixRead, digitRead, chosen] at accepted
        | some type =>
          cases evaluated : checkedMagnitude radix 0 digits with
          | none => simp [decodeToken, begins, radixRead, digitRead, chosen, evaluated] at accepted
          | some value =>
            by_cases fits : value ≤ numericLimit target type negative
            · have equal : ⟨type, value, literalBits target type negative value⟩ = literal := by
                simpa [decodeToken, begins, radixRead, digitRead, chosen, evaluated, fits] using accepted
              subst literal
              have reads := readDigits_sound radix body false digitRead
              have computes := (checkedMagnitude_iff radix 0 digits value (by decide) reads.digitsInRange).mp evaluated
              exact ⟨radix, body, digits, suffix, rfl, reads, chosen, computes.1, computes.2, fits, rfl⟩
            · simp [decodeToken, begins, radixRead, digitRead, chosen, evaluated, fits] at accepted
    · simp [decodeToken, begins] at accepted

theorem decodeToken_complete (target : WordWidth) (hint : Option IntType) (negative : Bool)
    (first : UInt8) (rest : Bytes) (begins : Lexer.digit first = true)
    (radixRead : splitRadix (first :: rest) = (radix, body))
    (reads : Reading radix false body suffix digits) (chosen : selectType hint suffix = some type)
    (withinWord : magnitude radix 0 digits < wordModulus)
    (fits : magnitude radix 0 digits ≤ numericLimit target type negative) :
    decodeToken target hint negative (first :: rest) =
      some ⟨type, magnitude radix 0 digits, literalBits target type negative (magnitude radix 0 digits)⟩ := by
  have decoded := (checkedMagnitude_iff radix 0 digits (magnitude radix 0 digits)
    (by decide) reads.digitsInRange).mpr ⟨rfl, withinWord⟩
  simp [decodeToken, begins, radixRead, reads.readDigits, chosen, decoded, fits]

/-- The scanner and integer decoder share the exact same consumed token. -/
def decodeNumber (target : WordWidth) (hint : Option IntType) (negative : Bool)
    (source : Bytes) : Option (Literal × Bytes) := do
  let scanned ← scanNumber source
  let literal ← decodeToken target hint negative scanned.token
  return (literal, scanned.rest)

theorem decodeNumber_scanned (target : WordWidth) (hint : Option IntType) (negative : Bool)
    (source : Bytes) (accepted : decodeNumber target hint negative source = some (literal, remainder)) :
    ∃ cut, scanNumber source = some cut ∧
      cut.rest = remainder ∧ decodeToken target hint negative cut.token = some literal := by
  cases scanned : scanNumber source with
  | none => simp [decodeNumber, scanned] at accepted
  | some split =>
    cases decoded : decodeToken target hint negative split.token with
    | none => simp [decodeNumber, scanned, decoded] at accepted
    | some value =>
      simp [decodeNumber, scanned, decoded] at accepted
      obtain ⟨rfl, rfl⟩ := accepted
      exact ⟨split, rfl, rfl, decoded⟩

theorem decodeNumber_sound (target : WordWidth) (hint : Option IntType) (negative : Bool)
    (source : Bytes) (accepted : decodeNumber target hint negative source = some (literal, remainder)) :
    ∃ token, token ++ remainder = source ∧
      token.length = Lexer.numericEnd (byteAt source) 0 source.length ∧
      decodeToken target hint negative token = some literal := by
  obtain ⟨cut, scanned, rfl, decoded⟩ := decodeNumber_scanned target hint negative source accepted
  exact ⟨cut.token, cut.exactBytes, (scanNumber_span source cut scanned).2.2, decoded⟩

def Literal.lowerU32 (literal : Literal) : Option (ScalarSource.Expr arity .u32) :=
  if literal.type = .u32 then some (.literal literal.bits.toUInt32) else none

theorem lowerU32_sound (literal : Literal) (expression : ScalarSource.Expr arity .u32)
    (accepted : literal.lowerU32 = some expression) (args : ScalarSource.Env arity) :
    literal.type = .u32 ∧ ScalarSource.eval args expression = .ok literal.bits.toUInt32 := by
  by_cases correct : literal.type = .u32
  · simp [Literal.lowerU32, correct] at accepted
    subst expression
    exact ⟨correct, rfl⟩
  · simp [Literal.lowerU32, correct] at accepted

theorem decodeNumber_lowerU32_sound (target : WordWidth) (hint : Option IntType) (negative : Bool)
    (source : Bytes) (decoded : decodeNumber target hint negative source = some (literal, remainder))
    (expression : ScalarSource.Expr arity .u32) (lowered : literal.lowerU32 = some expression)
    (args : ScalarSource.Env arity) :
    ∃ token, token ++ remainder = source ∧
      token.length = Lexer.numericEnd (byteAt source) 0 source.length ∧
      decodeToken target hint negative token = some literal ∧
      literal.type = .u32 ∧ ScalarSource.eval args expression = .ok literal.bits.toUInt32 := by
  obtain ⟨token, exactBytes, scanned, tokenDecoded⟩ := decodeNumber_sound target hint negative source decoded
  exact ⟨token, exactBytes, scanned, tokenDecoded, lowerU32_sound literal expression lowered args⟩

end Dewdrop.NumericLiteral
