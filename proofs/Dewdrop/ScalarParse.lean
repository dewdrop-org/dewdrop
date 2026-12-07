import Dewdrop.ScalarSourceText

/-!
The elaborator builds a typed candidate from UTF-8 source. Acceptance also
checks the spelling of the whole candidate against the original bytes. The
soundness theorems use that check to connect the parser output to `ModuleSpells`.
-/

namespace Dewdrop.ScalarParse

open ScalarSource ScalarSourceText

private def wordCharacter (character : Char) : Bool :=
  character.isAlphanum || character == '_'

private def punctuation : List Char → Option (String × List Char)
  | '-' :: '>' :: rest => some ("->", rest)
  | '=' :: '=' :: rest => some ("==", rest)
  | '!' :: '=' :: rest => some ("!=", rest)
  | '<' :: '=' :: rest => some ("<=", rest)
  | '>' :: '=' :: rest => some (">=", rest)
  | character :: rest =>
    if "(){}:,;+-*/<>".contains character then some (String.singleton character, rest) else none
  | [] => none

private def lex : Nat → List Char → List String → Option (List String)
  | _, [], tokens => some tokens.reverse
  | 0, _ :: _, _ => none
  | fuel + 1, character :: rest, tokens => do
    if character.isWhitespace then
      lex fuel rest tokens
    else if wordCharacter character then
      let (word, tail) := rest.span wordCharacter
      lex fuel tail (String.ofList (character :: word) :: tokens)
    else
      let (token, tail) ← punctuation (character :: rest)
      lex fuel tail (token :: tokens)

private def expect (token : String) : List String → Option (List String)
  | actual :: rest => if actual == token then some rest else none
  | [] => none

private def parseName (token : String) : Option ExportName :=
  match token with
  | "quotient" => some .quotient
  | "unsigned_lt" => some .unsignedLt
  | "divide" => some .divide
  | _ => do
    if valid : isExportIdentifier token = true then
      let exportPrefix := "proof_export"
      if token.startsWith exportPrefix then
        if let some number := (token.drop exportPrefix.length).toString.toNat? then
          if (ExportName.numbered number).spelling == token then
            return .numbered number
      return .named token valid
    else
      none

private def parseParameters : Nat → Nat → List String → Option (Nat × List String)
  | _, count, ")" :: rest => some (count, rest)
  | fuel + 1, count, name :: ":" :: "U32" :: tail =>
    if name == parameterName count then
      match tail with
      | ")" :: rest => some (count + 1, rest)
      | "," :: rest => parseParameters fuel (count + 1) rest
      | _ => none
    else
      none
  | _, _, _ => none

private abbrev TypedExpr (arity : Nat) := Sigma (Expr arity)

private def expectType (result : Ty) (expression : TypedExpr arity) : Option (Expr arity result) :=
  match result, expression with
  | .u32, ⟨.u32, expression⟩ => some expression
  | .bool, ⟨.bool, expression⟩ => some expression
  | _, _ => none

private def parseAtom (arity : Nat) (token : String) : Option (TypedExpr arity) := do
  if token == "true" then
    return ⟨.bool, .truth true⟩
  else if token == "false" then
    return ⟨.bool, .truth false⟩
  else if token.endsWith "u32" then
    let digits := (token.dropEnd 3).toString
    if digits.length > 10 then none else
      let value ← digits.toNat?
      if value < UInt32.size then some ⟨.u32, .literal (UInt32.ofNat value)⟩ else none
  else
    let index ← (List.finRange arity).find? fun index => parameterName index.val == token
    return ⟨.u32, .arg index⟩

private def infixOperator (operator : String) :
    Option (Expr arity .u32 → Expr arity .u32 → TypedExpr arity) :=
  match operator with
  | "+" => some fun left right => ⟨.u32, .binary .add left right⟩
  | "-" => some fun left right => ⟨.u32, .binary .sub left right⟩
  | "*" => some fun left right => ⟨.u32, .binary .mul left right⟩
  | "/" => some fun left right => ⟨.u32, .divide left right⟩
  | "==" => some fun left right => ⟨.bool, .compare .eq left right⟩
  | "!=" => some fun left right => ⟨.bool, .compare .ne left right⟩
  | "<" => some fun left right => ⟨.bool, .compare .lt left right⟩
  | "<=" => some fun left right => ⟨.bool, .compare .le left right⟩
  | ">" => some fun left right => ⟨.bool, .compare .gt left right⟩
  | ">=" => some fun left right => ⟨.bool, .compare .ge left right⟩
  | _ => none

/-- Compound infix operands have parentheses in canonical source, so only one
    infix operator may occur at the current level of an expression. -/
private def parseExpr (arity : Nat) : Nat → Bool → List String →
    Option (TypedExpr arity × List String)
  | 0, _, _ => none
  | fuel + 1, allowInfix, tokens => do
    let (left, rest) ← match tokens with
      | "if" :: tail => do
        let (condition, tail) ← parseExpr arity fuel true tail
        let condition ← expectType .bool condition
        let tail ← expect "{" tail
        let (yes, tail) ← parseExpr arity fuel true tail
        let tail ← expect "}" tail
        let tail ← expect "else" tail
        let tail ← expect "{" tail
        let (no, tail) ← parseExpr arity fuel true tail
        let tail ← expect "}" tail
        let no ← expectType yes.1 no
        pure (⟨yes.1, .ite condition yes.2 no⟩, tail)
      | "(" :: tail => do
        let (expression, tail) ← parseExpr arity fuel true tail
        pure (expression, ← expect ")" tail)
      | token :: tail => do
        pure (← parseAtom arity token, tail)
      | [] => none
    if allowInfix then
      match rest with
      | operator :: tail =>
        match infixOperator operator with
        | none => some (left, rest)
        | some combine => do
          let left ← expectType .u32 left
          let (right, tail) ← parseExpr arity fuel false tail
          let right ← expectType .u32 right
          return (combine left right, tail)
      | [] => some (left, rest)
    else
      some (left, rest)

private def parseResult : List String → Option (Ty × List String)
  | "->" :: "U32" :: "{" :: rest => some (.u32, rest)
  | "->" :: "Bool" :: "{" :: rest => some (.bool, rest)
  | _ => none

private def parseDeclaration (fuel : Nat) : List String → Option (Declaration × List String)
  | "export" :: "fn" :: name :: "(" :: tokens => do
    let name ← parseName name
    let (count, rest) ← parseParameters 32 0 tokens
    if fits : count < 33 then
      let arity : Fin 33 := ⟨count, fits⟩
      let (result, rest) ← parseResult rest
      let (expression, rest) ← parseExpr arity.val fuel true rest
      let body ← expectType result expression
      return (⟨name, arity, result, body⟩, ← expect "}" rest)
    else
      none
  | _ => none

private def parseDeclarations : Nat → List String → List Declaration → Option (List Declaration)
  | _, [], declarations => some declarations.reverse
  | 0, _ :: _, _ => none
  | fuel + 1, tokens, declarations => do
    let (declaration, tail) ← parseDeclaration (fuel + 1) tokens
    parseDeclarations fuel tail (declaration :: declarations)

private def candidate (freestanding : Bool) (source : ByteArray) : Option (List Declaration) := do
  let text ← String.fromUTF8? source
  let chars := text.toList
  let tokens ← lex chars.length chars []
  let tokens ← if freestanding then expect "freestanding" tokens >>= expect ";" else some tokens
  parseDeclarations tokens.length tokens []

private def checked (accepts : List Declaration → Bool) : Option (List Declaration) →
    Option (List Declaration)
  | none => none
  | some declarations => if accepts declarations then some declarations else none

private theorem checked_sound (accepts : List Declaration → Bool)
    {proposedModule : Option (List Declaration)}
    (success : checked accepts proposedModule = some declarations) : accepts declarations = true := by
  cases proposedModule with
  | none => simp [checked] at success
  | some proposed =>
    by_cases matchesProposed : accepts proposed = true
    · have equal : proposed = declarations := by simpa [checked, matchesProposed] using success
      simpa [← equal] using matchesProposed
    · simp [checked, matchesProposed] at success

/-- Parse and type-check a module written in the canonical scalar grammar. -/
def parseModule (source : ByteArray) : Option (List Declaration) :=
  checked (sourceMatches source) (candidate false source)

theorem parseModule_sound (success : parseModule source = some declarations) :
    sourceMatches source declarations = true :=
  checked_sound (sourceMatches source) success

def freestandingPrefix : String := "freestanding;\n"

private def matchesFreestanding (source : ByteArray) (declarations : List Declaration) : Bool :=
  decide (source.data = (freestandingPrefix ++ renderModule declarations).toUTF8.data) &&
    decide (exportNames declarations).Nodup

/-- Parse the same grammar after the exact `freestanding;` line. -/
def parseFreestanding (source : ByteArray) : Option (List Declaration) :=
  checked (matchesFreestanding source) (candidate true source)

theorem parseFreestanding_sound (success : parseFreestanding source = some declarations) :
    ∃ text, ModuleSpells declarations text ∧ (freestandingPrefix ++ text).toUTF8 = source ∧
      (exportNames declarations).Nodup := by
  have matched := checked_sound (matchesFreestanding source) success
  simp only [matchesFreestanding, Bool.and_eq_true, decide_eq_true_eq] at matched
  obtain ⟨bytes, names⟩ := matched
  refine ⟨renderModule declarations, renderModule_spells declarations, ?_, names⟩
  cases source
  generalize (freestandingPrefix ++ renderModule declarations).toUTF8 = rendered at bytes ⊢
  cases rendered
  exact congrArg ByteArray.mk bytes.symm

end Dewdrop.ScalarParse
