import Dewdrop.LexerComplete
import Dewdrop.LexerLocation
import Dewdrop.NumericLiteral
import Dewdrop.WasmModule
import Dewdrop.WasmScalar

/-!
A source-to-artifact certificate for the ambiguous outer minus in a
freestanding `export fn value() -> I32 { A - B }`. The source grammar
requires exactly this token sequence with whitespace in the gaps and two
nonnegative I32 literals. Full lexer spans locate the preceding gap.
An outer line break ends the first expression item, leaving unary minus
as the final block item. On the same line the minus is a subtraction.

The artifact must be the complete freestanding scalar layout for this
single export. The executable body checker covers WasmScalar's fragment.
The proof validates pairs of exact source and Wasm bytes.
-/

namespace Dewdrop.ExpressionLineResult

open Lexer (ByteSource Span)
open NumericLiteral (IntType WordWidth Literal decodeToken)
open WasmModule (Bytes Section)

def sourceBytes (raw : ByteArray) : ByteSource := NumericLiteral.byteAt raw.data.toList

def sourceTokens (raw : ByteArray) : List Span :=
  LexerComplete.tokens (sourceBytes raw) 0 raw.size

private def header : List (List UInt8) :=
  ["freestanding", ";", "export", "fn", "value", "(", ")", "->", "I32", "{"].map
    (fun spelling => spelling.toUTF8.data.toList)

private def whiteGaps (source : ByteSource) (limit : Nat) : Nat → List Span → Bool
  | cursor, [] => Lexer.runEnd source Lexer.whitespace cursor limit == limit
  | cursor, span :: rest =>
    (Lexer.runEnd source Lexer.whitespace cursor span.first == span.first) &&
      whiteGaps source limit span.stop rest

private def readI32 (source : ByteSource) (span : Span) : Option Nat := do
  let literal ← decodeToken .w32 (some .i32) false (Lexer.tokenBytes source span)
  if literal.type = .i32 then some literal.magnitude else none

theorem readI32_sound {source : ByteSource} {span : Span} {value : Nat}
    (read : readI32 source span = some value) :
    ∃ literal, decodeToken .w32 (some .i32) false (Lexer.tokenBytes source span) = some literal ∧
      literal.type = .i32 ∧ literal.magnitude = value ∧ value < 2^31 := by
  cases decoded : decodeToken .w32 (some .i32) false (Lexer.tokenBytes source span) with
  | none => simp [readI32, decoded] at read
  | some literal =>
    by_cases typed : literal.type = .i32
    · have magnitude : literal.magnitude = value := by simpa [readI32, decoded, typed] using read
      obtain ⟨_, _, _, _, _, _, _, _, _, bound, _⟩ :=
        NumericLiteral.decodeToken_sound .w32 (some .i32) false (Lexer.tokenBytes source span) literal decoded
      simp [typed, NumericLiteral.numericLimit, IntType.signed, IntType.bits] at bound
      exact ⟨literal, rfl, typed, magnitude, by omega⟩
    · simp [readI32, decoded, typed] at read

structure Form (raw : ByteArray) where
  lhs : Span
  minus : Span
  rhs : Span
  close : Span
  left : Nat
  right : Nat
  bodySpans : (sourceTokens raw).drop 10 = [lhs, minus, rhs, close]
  headerSpelling : ((sourceTokens raw).take 10).map (Lexer.tokenBytes (sourceBytes raw)) = header
  closeSpelling : Lexer.tokenBytes (sourceBytes raw) close = [125]
  minusSpelling : Lexer.tokenBytes (sourceBytes raw) minus = [45]
  layout : whiteGaps (sourceBytes raw) raw.size 0 (sourceTokens raw) = true
  readLeft : readI32 (sourceBytes raw) lhs = some left
  readRight : readI32 (sourceBytes raw) rhs = some right

/-- A supplied token list can be used only with evidence that it is exactly
the full lexer output. The ordinary entry point computes that list. -/
def recognizeTokens (raw : ByteArray) (spans : List Span) (exactSpans : sourceTokens raw = spans) :
    Option (Form raw) := by
  let source := sourceBytes raw
  match remainder : spans.drop 10 with
  | [lhs, minus, rhs, close] =>
    if grammar : (spans.take 10).map (Lexer.tokenBytes source) = header ∧
        Lexer.tokenBytes source close = [125] ∧ Lexer.tokenBytes source minus = [45] ∧
        whiteGaps source raw.size 0 spans = true then
      match leftRead : readI32 source lhs, rightRead : readI32 source rhs with
      | some left, some right =>
        exact some ⟨lhs, minus, rhs, close, left, right,
          by rw [exactSpans]; exact remainder, by rw [exactSpans]; exact grammar.1,
          grammar.2.1, grammar.2.2.1, by rw [exactSpans]; exact grammar.2.2.2, leftRead, rightRead⟩
      | _, _ => exact none
    else exact none
  | _ => exact none

def recognize (raw : ByteArray) : Option (Form raw) :=
  recognizeTokens raw (sourceTokens raw) rfl

theorem recognize_with_spans {raw : ByteArray} {spans : List Span}
    (exactSpans : sourceTokens raw = spans) :
    recognize raw = recognizeTokens raw spans exactSpans := by
  subst spans
  rfl

theorem Form.ordered {raw : ByteArray} (form : Form raw) : form.lhs.stop ≤ form.minus.first := by
  have all := (LexerComplete.tokens_cover (sourceBytes raw) 0 raw.size (by simp)).ordered
  change (sourceTokens raw).Pairwise (fun a b => a.stop ≤ b.first) at all
  have body := all.sublist (List.drop_sublist 10 (sourceTokens raw))
  rw [form.bodySpans] at body
  exact (List.pairwise_cons.mp body).1 form.minus (by simp)

def Form.split {raw : ByteArray} (form : Form raw) : Bool :=
  LexerLocation.lineBefore (sourceBytes raw) form.lhs.stop form.minus

theorem Form.split_iff {raw : ByteArray} (form : Form raw) :
    form.split = true ↔
      ∃ i, form.lhs.stop ≤ i ∧ i < form.minus.first ∧ LexerLocation.newline (sourceBytes raw i) = true :=
  LexerLocation.lineBefore_forward _ _ _ form.ordered

def Form.eval {raw : ByteArray} (form : Form raw) : Int :=
  if form.split then -(form.right : Int) else (form.left : Int) - (form.right : Int)

theorem Form.eval_fits {raw : ByteArray} (form : Form raw) :
    -(2^31 : Int) ≤ form.eval ∧ form.eval < (2^31 : Int) := by
  have left := (readI32_sound form.readLeft).choose_spec.2.2.2
  have right := (readI32_sound form.readRight).choose_spec.2.2.2
  unfold Form.eval
  split <;> omega

def Form.word {raw : ByteArray} (form : Form raw) : UInt32 :=
  UInt32.ofBitVec (BitVec.ofInt 32 form.eval)

theorem Form.word_signed {raw : ByteArray} (form : Form raw) :
    form.word.toBitVec.toInt = form.eval :=
  BitVec.toInt_ofInt_eq_self (by decide) form.eval_fits.1 form.eval_fits.2

private def sections (body : Bytes) : List Section := WasmModule.freeSections "value" 0 body

def findBody (wasm : ByteArray) : Option Bytes := do
  let [body] ← WasmModule.extractBodies wasm (sections []).dropLast 1 | none
  if WasmModule.matchesImage wasm (sections body) then some body else none

theorem findBody_image {wasm : ByteArray} {body : Bytes} (found : findBody wasm = some body) :
    wasm.data.toList.map UInt8.toNat = WasmModule.image (WasmModule.freeSections "value" 0 body) := by
  unfold findBody at found
  cases parsed : WasmModule.extractBodies wasm (sections []).dropLast 1 with
  | none => simp [parsed] at found
  | some bodies =>
    cases bodies with
    | nil => simp [parsed] at found
    | cons head more =>
      cases more with
      | cons next rest => simp [parsed] at found
      | nil =>
        by_cases exactImage : WasmModule.matchesImage wasm (sections head) = true
        · have equal : head = body := by simpa [parsed, exactImage] using found
          subst head
          exact WasmModule.matches_sound exactImage
        · simp [parsed, exactImage] at found

def runValue (body : Bytes) : WasmScalar.Result UInt32 :=
  WasmScalar.runBody [] none (body.map UInt8.ofNat)

def observed (wasm : ByteArray) : Option Int := do
  let body ← findBody wasm
  match runValue body with
  | .ok value => some value.toBitVec.toInt
  | _ => none

def checkForm {raw : ByteArray} (form : Form raw) (wasm : ByteArray) : Bool :=
  match findBody wasm with
  | none => false
  | some body => decide (runValue body = .ok form.word)

def accepts (raw wasm : ByteArray) : Bool :=
  match recognize raw with
  | none => false
  | some form => checkForm form wasm

theorem accepts_sound {raw wasm : ByteArray} (accepted : accepts raw wasm = true) :
    ∃ (form : Form raw) (body : Bytes),
      recognize raw = some form ∧
      wasm.data.toList.map UInt8.toNat = WasmModule.image (WasmModule.freeSections "value" 0 body) ∧
      runValue body = .ok form.word ∧ observed wasm = some form.eval := by
  cases source : recognize raw with
  | none => simp [accepts, source] at accepted
  | some form =>
    cases parsed : findBody wasm with
    | none => simp [accepts, source, checkForm, parsed] at accepted
    | some body =>
      have result : runValue body = .ok form.word := by
        simpa [accepts, source, checkForm, parsed] using accepted
      exact ⟨form, body, rfl, findBody_image parsed, result,
        by simp [observed, parsed, result, form.word_signed]⟩

end Dewdrop.ExpressionLineResult
