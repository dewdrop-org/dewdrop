import Dewdrop.LexerComplete
import Dewdrop.NumericLiteral
import Dewdrop.MultiArtifact
import Dewdrop.AxiomAudit

/-!
Token parsing for a scalar Dew module, using the source spans produced by the
complete lexer. Layout belongs to the lexer. The parser builds a typed expression
while consuming exact tokens and never compares the source to a rendered module.
Parameters use the names of `ScalarSourceText`, compound infix operands must be
grouped, and all numeric operands have an explicit U32 type. The productions
below are a subset of the self-hosted signatures and `expression` parser. Fuel
restricts expression nesting. The admitted layout puts an outer infix operator
on the same line as its left operand. Inside a parenthesized expression the
operator may start a new line, as in the production parser's nested mode. The
test and arms of a conditional start their own expression contexts.
-/
namespace Dewdrop.LexerScalarSource

open ScalarSource ScalarSourceText

abbrev Token := List UInt8
abbrev Tokens := List Token
abbrev Typed (arity : Nat) := Sigma (Expr arity)

def spelling (s : String) : Token := s.toUTF8.data.toList

def sourceBytes (source : ByteArray) : Lexer.ByteSource := fun index => source.data[index]?.getD 0

def sourceSpans (source : ByteArray) : List Lexer.Span := LexerComplete.tokens (sourceBytes source) 0 source.size

def lex (source : ByteArray) : Tokens := LexerComplete.tokenSpellings (sourceBytes source) 0 source.size

private def names (tokens : List String) : Tokens := tokens.map spelling

structure Parsed (rule : α → Tokens → Prop) (input : Tokens) where
  value : α
  rest : Tokens
  parsed : ∃ consumed, input = consumed ++ rest ∧ rule value consumed

structure Tail (wanted input : Tokens) where
  rest : Tokens
  exactTokens : input = wanted ++ rest

private def take (wanted input : Tokens) : Option (Tail wanted input) :=
  if same : input.take wanted.length = wanted then
    some ⟨input.drop wanted.length, by
      calc
        input = input.take wanted.length ++ input.drop wanted.length := (List.take_append_drop _ _).symm
        _ = wanted ++ input.drop wanted.length := by rw [same]⟩
  else none

inductive Infix where
  | arithmetic (op : Arithmetic)
  | divide
  | compare (op : Comparison)

def Infix.token : Infix → Token
  | .arithmetic op => spelling (arithmeticSymbol op)
  | .divide => spelling "/"
  | .compare op => spelling (comparisonSymbol op)

def Infix.apply (op : Infix) (left right : Expr arity .u32) : Typed arity :=
  match op with
  | .arithmetic operation => ⟨.u32, .binary operation left right⟩
  | .divide => ⟨.u32, .divide left right⟩
  | .compare operation => ⟨.bool, .compare operation left right⟩

private def operators : List Infix :=
  [.arithmetic .add, .arithmetic .sub, .arithmetic .mul, .divide,
    .compare .eq, .compare .ne, .compare .lt, .compare .le, .compare .gt, .compare .ge]

def isInfixToken (token : Token) : Bool := operators.any (fun op => op.token == token)

def parenStep (depth : Nat) (token : Token) : Nat :=
  if token == spelling "(" then depth + 1
  else if token == spelling ")" then depth - 1
  else depth

inductive ConditionalPart where
  | test | thenArm | betweenArms | elseArm

structure LayoutState where
  depth : Nat
  pending : List (ConditionalPart × Nat)

/-- The grammar consumes `if … { … } else { … }` as one expression. Its
test and arms use fresh nesting, and the last brace resumes the caller. -/
def layoutStep (state : LayoutState) (token : Token) : LayoutState :=
  if token == spelling "if" then
    ⟨0, (.test, state.depth) :: state.pending⟩
  else if token == spelling "{" then
    match state.pending with
    | (.test, saved) :: rest => ⟨0, (.thenArm, saved) :: rest⟩
    | (.betweenArms, saved) :: rest => ⟨0, (.elseArm, saved) :: rest⟩
    | _ => state
  else if token == spelling "}" then
    match state.pending with
    | (.thenArm, saved) :: rest => ⟨0, (.betweenArms, saved) :: rest⟩
    | (.elseArm, saved) :: rest => ⟨saved, rest⟩
    | _ => state
  else { state with depth := parenStep state.depth token }

theorem parenthesis_layout (state : LayoutState) :
    let grouped := layoutStep state (spelling "(")
    grouped.depth = state.depth + 1 ∧ layoutStep grouped (spelling ")") = state := by
  cases state
  exact ⟨rfl, rfl⟩

theorem conditional_layout (state : LayoutState) :
    let test := layoutStep state (spelling "if")
    let yes := layoutStep test (spelling "{")
    let afterYes := layoutStep (layoutStep yes (spelling "}")) (spelling "else")
    let no := layoutStep afterYes (spelling "{")
    test.depth = 0 ∧ yes.depth = 0 ∧ no.depth = 0 ∧ layoutStep no (spelling "}") = state :=
  ⟨rfl, rfl, rfl, rfl⟩

private def spanStep (source : Lexer.ByteSource) (state : LayoutState) (span : Lexer.Span) : LayoutState :=
  layoutStep state (Lexer.tokenBytes source span)

def layoutAfter (source : Lexer.ByteSource) (start : LayoutState) (spans : List Lexer.Span) : LayoutState :=
  spans.foldl (spanStep source) start

def parenDepth (source : Lexer.ByteSource) (start : Nat) (spans : List Lexer.Span) : Nat :=
  (layoutAfter source ⟨start, []⟩ spans).depth

private def layoutPair (source : Lexer.ByteSource) (depth : Nat) (left right : Lexer.Span) : Bool :=
  depth != 0 || !isInfixToken (Lexer.tokenBytes source right) ||
    LexerLayout.lineEnd source left.stop right.first == right.first

private def layoutFrom (source : Lexer.ByteSource) : LayoutState → List Lexer.Span → Bool
  | state, left :: right :: rest =>
    let next := spanStep source state left
    layoutPair source next.depth left right && layoutFrom source next (right :: rest)
  | _, _ => true

def layoutAllowed (source : Lexer.ByteSource) (spans : List Lexer.Span) : Bool := layoutFrom source ⟨0, []⟩ spans

private theorem layout_tail {source : Lexer.ByteSource} {state : LayoutState}
    {span : Lexer.Span} {tail : List Lexer.Span}
    (allowed : layoutFrom source state (span :: tail) = true) :
    layoutFrom source (spanStep source state span) tail = true := by
  cases tail with
  | nil => rfl
  | cons next rest => exact (Bool.and_eq_true_iff.mp allowed).2

private theorem layout_pair {source : Lexer.ByteSource} {state : LayoutState}
    (leading : List Lexer.Span) {left right : Lexer.Span} {rest : List Lexer.Span}
    (allowed : layoutFrom source state (leading ++ left :: right :: rest) = true) :
    layoutPair source (layoutAfter source state (leading ++ [left])).depth left right = true := by
  induction leading generalizing state with
  | nil => exact (Bool.and_eq_true_iff.mp allowed).1
  | cons first tail ih => exact ih (layout_tail allowed)

private theorem layout_from_pairs (source : Lexer.ByteSource) (state : LayoutState) (spans : List Lexer.Span)
    (pairs : ∀ leading left right rest, spans = leading ++ left :: right :: rest →
      layoutPair source (layoutAfter source state (leading ++ [left])).depth left right = true) :
    layoutFrom source state spans = true := by
  match spans with
  | [] | [_] => rfl
  | left :: right :: rest =>
    refine Bool.and_eq_true_iff.mpr ⟨pairs [] left right rest rfl, ?_⟩
    apply layout_from_pairs source (spanStep source state left) (right :: rest)
    intro leading prev next tail matched
    apply pairs (left :: leading) prev next tail
    exact congrArg (List.cons left) matched

/-- The line check at a token pair uses the exact parenthesis count after
its entire leading span sequence, including the token on the left. -/
theorem layoutAllowed_iff (source : Lexer.ByteSource) (spans : List Lexer.Span) :
    layoutAllowed source spans = true ↔
      ∀ leading left right rest, spans = leading ++ left :: right :: rest →
        parenDepth source 0 (leading ++ [left]) = 0 →
        isInfixToken (Lexer.tokenBytes source right) = true →
        LexerLayout.lineEnd source left.stop right.first = right.first := by
  constructor
  · intro allowed leading left right rest matched outer operator
    have pair := layout_pair leading (left := left) (right := right) (rest := rest) (state := ⟨0, []⟩)
      (show layoutFrom source ⟨0, []⟩ (leading ++ left :: right :: rest) = true from matched ▸ allowed)
    change parenDepth source 0 (leading ++ [left]) = 0 at outer
    change layoutPair source (parenDepth source 0 (leading ++ [left])) left right = true at pair
    simpa [layoutPair, outer, operator] using pair
  · intro exactLayout
    apply layout_from_pairs
    intro leading left right rest matched
    change layoutPair source (parenDepth source 0 (leading ++ [left])) left right = true
    by_cases outer : parenDepth source 0 (leading ++ [left]) = 0
    · by_cases operator : isInfixToken (Lexer.tokenBytes source right) = true
      · simp [layoutPair, outer, operator, exactLayout leading left right rest matched outer operator]
      · simp [layoutPair, operator]
    · simp [layoutPair, outer]

inductive AtomToken (arity : Nat) : Typed arity → Token → Prop where
  | argument (index : Fin arity) : AtomToken arity ⟨.u32, .arg index⟩ (spelling (parameterName index.val))
  | literal {literal : NumericLiteral.Literal} {token : Token}
      (decoded : NumericLiteral.decodeToken .w32 none false token = some literal)
      (unsigned : literal.type = .u32) : AtomToken arity ⟨.u32, .literal literal.bits.toUInt32⟩ token
  | truth : AtomToken arity ⟨.bool, .truth true⟩ (spelling "true")
  | falsity : AtomToken arity ⟨.bool, .truth false⟩ (spelling "false")

private def parseAtom (arity : Nat) (token : Token) : Option {value : Typed arity // AtomToken arity value token} := do
  if found : token = spelling "true" then
    return ⟨⟨.bool, .truth true⟩, by rw [found]; exact .truth⟩
  else if found : token = spelling "false" then
    return ⟨⟨.bool, .truth false⟩, by rw [found]; exact .falsity⟩
  else
    match decoded : NumericLiteral.decodeToken .w32 none false token with
    | some literal =>
      if unsigned : literal.type = .u32 then
        return ⟨⟨.u32, .literal literal.bits.toUInt32⟩, .literal decoded unsigned⟩
      else none
    | none => do
      let index ← (List.finRange arity).find? fun index => token == spelling (parameterName index.val)
      if found : token = spelling (parameterName index.val) then
        return ⟨⟨.u32, .arg index⟩, by rw [found]; exact .argument index⟩
      else none

/-- The false mode reads a single operand. Grouping permits an entire
expression in that position without depending on production precedence. -/
inductive ExprTokens (arity : Nat) : Bool → Typed arity → Tokens → Prop where
  | atom : AtomToken arity value token → ExprTokens arity false value [token]
  | group : ExprTokens arity true value inside →
      ExprTokens arity false value ([spelling "("] ++ inside ++ [spelling ")"])
  | single : ExprTokens arity false value input → ExprTokens arity true value input
  | infix (op : Infix) :
      ExprTokens arity false ⟨.u32, left⟩ leftTokens →
      ExprTokens arity false ⟨.u32, right⟩ rightTokens →
      ExprTokens arity true (op.apply left right) (leftTokens ++ [op.token] ++ rightTokens)
  | conditional :
      ExprTokens arity true ⟨.bool, condition⟩ conditionTokens →
      ExprTokens arity true ⟨ty, yes⟩ yesTokens → ExprTokens arity true ⟨ty, no⟩ noTokens →
      ExprTokens arity true ⟨ty, .ite condition yes no⟩
        ([spelling "if"] ++ conditionTokens ++ [spelling "{"] ++ yesTokens ++ names ["}", "else", "{"] ++
          noTokens ++ [spelling "}"])

local instance : DecidableEq Ty := fun a b => by
  cases a <;> cases b <;> first | exact isTrue rfl | exact isFalse (by intro h; cases h)

private def asType (parsed : Parsed (ExprTokens arity mode) input) (ty : Ty) :
    Option { typed : Parsed (fun (expr : Expr arity ty) => ExprTokens arity mode ⟨ty, expr⟩) input //
      typed.rest = parsed.rest } :=
  match parsed with
  | ⟨⟨found, expr⟩, rest, evidence⟩ =>
    if equal : found = ty then some ⟨⟨equal ▸ expr, rest, by subst ty; exact evidence⟩, rfl⟩ else none

private def widen (parsed : Parsed (ExprTokens arity false) input) : Parsed (ExprTokens arity true) input :=
  ⟨parsed.value, parsed.rest, by
    obtain ⟨front, split, evidence⟩ := parsed.parsed
    exact ⟨front, split, .single evidence⟩⟩

private def parseExpr (arity : Nat) : (fuel : Nat) → (mode : Bool) → (tokens : Tokens) →
    Option (Parsed (ExprTokens arity mode) tokens)
  | 0, _, _ | _ + 1, _, [] => none
  | fuel + 1, mode, head :: tail => do
    if conditional : mode = true ∧ head = spelling "if" then
      let parsedCond ← parseExpr arity fuel true tail
      let conditionTyped ← asType parsedCond .bool
      let condition := conditionTyped.val
      let yesOpen ← take [spelling "{"] condition.rest
      let yes ← parseExpr arity fuel true yesOpen.rest
      let noOpen ← take (names ["}", "else", "{"]) yes.rest
      let parsedNo ← parseExpr arity fuel true noOpen.rest
      let noTyped ← asType parsedNo yes.value.1
      let no := noTyped.val
      let endBlock ← take [spelling "}"] no.rest
      return ⟨⟨yes.value.1, .ite condition.value yes.value.2 no.value⟩, endBlock.rest, by
        obtain ⟨condTokens, condSplit, condRule⟩ := condition.parsed
        obtain ⟨yesTokens, yesSplit, yesRule⟩ := yes.parsed
        obtain ⟨noTokens, noSplit, noRule⟩ := no.parsed
        refine ⟨[spelling "if"] ++ condTokens ++ [spelling "{"] ++ yesTokens ++
          names ["}", "else", "{"] ++ noTokens ++ [spelling "}"], ?_, ?_⟩
        · simp only [conditional.2, condSplit, yesOpen.exactTokens, yesSplit, noOpen.exactTokens,
            noSplit, endBlock.exactTokens, List.append_assoc, List.cons_append, List.nil_append]
        · rw [conditional.1]
          exact ExprTokens.conditional condRule yesRule noRule⟩
    else
      let left : Parsed (ExprTokens arity false) (head :: tail) ←
        if grouped : head = spelling "(" then do
          let inner ← parseExpr arity fuel true tail
          let close ← take [spelling ")"] inner.rest
          pure ⟨inner.value, close.rest, by
            obtain ⟨inside, split, rule⟩ := inner.parsed
            refine ⟨[spelling "("] ++ inside ++ [spelling ")"], ?_, ExprTokens.group rule⟩
            simp only [grouped, split, close.exactTokens, List.append_assoc, List.cons_append, List.nil_append]⟩
        else do
          let atom ← parseAtom arity head
          pure ⟨atom.val, tail, ⟨[head], rfl, .atom atom.property⟩⟩
      if whole : mode = true then
        match next : left.rest with
        | [] => return (by rw [whole]; exact widen left)
        | token :: remaining =>
          match operators.find? (fun op => op.token == token) with
          | none => return (by rw [whole]; exact widen left)
          | some op => do
            if recognized : token = op.token then
              let typedLeft ← asType left .u32
              let leftWord := typedLeft.val
              let parsedRight ← parseExpr arity fuel false remaining
              let typedRight ← asType parsedRight .u32
              let right := typedRight.val
              return ⟨op.apply leftWord.value right.value, right.rest, by
                obtain ⟨leftTokens, leftSplit, leftRule⟩ := leftWord.parsed
                obtain ⟨rightTokens, rightSplit, rightRule⟩ := right.parsed
                refine ⟨leftTokens ++ [op.token] ++ rightTokens, ?_, ?_⟩
                · have align : leftWord.rest = left.rest := typedLeft.property
                  simp only [leftSplit, align, next, recognized, rightSplit, List.append_assoc,
                    List.cons_append, List.nil_append]
                · rw [whole]
                  exact ExprTokens.infix op leftRule rightRule⟩
            else none
      else
        have atomic : mode = false := by cases mode <;> simp_all
        return (by rw [atomic]; exact left)

private def parseName (token : Token) : Option {name : ExportName // token = spelling name.spelling} := do
  let text ← String.fromUTF8? ⟨token.toArray⟩
  if valid : isExportIdentifier text = true then
    if exactBytes : token = spelling text then return ⟨.named text valid, exactBytes⟩ else none
  else none

/-- The canonical parameter names are resolved positionally after this
signature grammar has checked them against the original tokens. -/
def parameterTokens (arity : Nat) : Tokens :=
  List.intercalate [spelling ","] <|
    (List.range arity).map fun index => names [parameterName index, ":", "U32"]

def signatureTokens (arity : Fin 33) (result : Ty) : Tokens :=
  parameterTokens arity.val ++ names [")", "->", typeName result, "{"]

private def parseSignature (input : Tokens) :
    Option (Parsed (fun (signature : Fin 33 × Ty) consumed =>
      consumed = signatureTokens signature.1 signature.2) input) :=
  let candidates := (List.finRange 33).flatMap fun arity => [(arity, Ty.u32), (arity, Ty.bool)]
  candidates.findSome? fun signature => do
    let cut ← take (signatureTokens signature.1 signature.2) input
    return ⟨signature, cut.rest, ⟨_, cut.exactTokens, rfl⟩⟩

def declarationHead (name : ExportName) : Tokens := names ["export", "fn", name.spelling, "("]

inductive DeclarationTokens : Declaration → Tokens → Prop where
  | export (d : Declaration) : ExprTokens d.arity.val true ⟨d.result, d.body⟩ body →
      DeclarationTokens d (declarationHead d.name ++ signatureTokens d.arity d.result ++ body ++ [spelling "}"])

private def parseDeclaration (input : Tokens) : Option (Parsed DeclarationTokens input) := do
  let leading ← take (names ["export", "fn"]) input
  match peek : leading.rest with
  | [] => none
  | nameToken :: tail => do
    let name ← parseName nameToken
    let openArgs ← take [spelling "("] tail
    let signature ← parseSignature openArgs.rest
    let parsed ← parseExpr signature.value.1.val 32 true signature.rest
    let typed ← asType parsed signature.value.2
    let body := typed.val
    let close ← take [spelling "}"] body.rest
    let declaration : Declaration := ⟨name.val, signature.value.1, signature.value.2, body.value⟩
    return ⟨declaration, close.rest, by
      obtain ⟨headerTokens, headerSplit, headerRule⟩ := signature.parsed
      obtain ⟨bodyTokens, bodySplit, bodyRule⟩ := body.parsed
      refine ⟨_, ?_, DeclarationTokens.export declaration bodyRule⟩
      simp only [leading.exactTokens, peek, openArgs.exactTokens, headerSplit, headerRule,
        bodySplit, close.exactTokens, name.property, declarationHead, names, List.map_cons,
        List.map_nil, List.append_assoc, List.cons_append, List.nil_append, declaration]⟩

inductive ModuleTokens : List Declaration → Tokens → Prop where
  | empty : ModuleTokens [] []
  | declaration : DeclarationTokens d first → ModuleTokens rest tail → ModuleTokens (d :: rest) (first ++ tail)

private def parseDeclarations : Nat → (input : Tokens) → Option {ds : List Declaration // ModuleTokens ds input}
  | _, [] => some ⟨[], .empty⟩
  | 0, _ :: _ => none
  | fuel + 1, token :: tail => do
    let declaration ← parseDeclaration (token :: tail)
    let rest ← parseDeclarations fuel declaration.rest
    return ⟨declaration.value :: rest.val, by
      obtain ⟨front, split, rule⟩ := declaration.parsed
      have complete := ModuleTokens.declaration rule rest.property
      rwa [← split] at complete⟩

def preamble (freestanding : Bool) : Tokens := if freestanding then names ["freestanding", ";"] else []

def ParsedModule (freestanding : Bool) (tokens : Tokens) (ds : List Declaration) : Prop :=
  (∃ body, tokens = preamble freestanding ++ body ∧ ModuleTokens ds body) ∧ (exportNames ds).Nodup

private def parseTokenModule (freestanding : Bool) (tokens : Tokens) :
    Option {ds : List Declaration // ParsedModule freestanding tokens ds} := do
  let after ← take (preamble freestanding) tokens
  let declarations ← parseDeclarations after.rest.length after.rest
  if unique : (exportNames declarations.val).Nodup then
    return ⟨declarations.val, ⟨⟨_, after.exactTokens, declarations.property⟩, unique⟩⟩
  else none

def parseTokens (freestanding : Bool) (tokens : Tokens) : Option (List Declaration) :=
  (parseTokenModule freestanding tokens).map Subtype.val

/-- Build typed declarations by parsing the entire complete lexer stream. -/
def parse (freestanding : Bool) (source : ByteArray) : Option (List Declaration) :=
  if layoutAllowed (sourceBytes source) (sourceSpans source) then
    parseTokens freestanding (lex source)
  else none

theorem parse_tokenized (freestanding : Bool) (source : ByteArray) (spans : List Lexer.Span)
    (scanned : sourceSpans source = spans) : parse freestanding source =
      if layoutAllowed (sourceBytes source) spans then parseTokens freestanding (spans.map (Lexer.tokenBytes (sourceBytes source)))
      else none := by
  have exactTokens : lex source = spans.map (Lexer.tokenBytes (sourceBytes source)) :=
    congrArg (List.map (Lexer.tokenBytes (sourceBytes source))) scanned
  simp only [parse, scanned, exactTokens]

theorem parse_layout {freestanding : Bool} {source : ByteArray} {declarations : List Declaration}
    (accepted : parse freestanding source = some declarations) :
    layoutAllowed (sourceBytes source) (sourceSpans source) = true := by
  by_cases layout : layoutAllowed (sourceBytes source) (sourceSpans source) = true
  · exact layout
  · simp [parse, layout] at accepted

theorem parse_sound {freestanding : Bool} {source : ByteArray} {declarations : List Declaration}
    (accepted : parse freestanding source = some declarations) :
    ParsedModule freestanding (LexerComplete.tokenSpellings (sourceBytes source) 0 source.size) declarations := by
  have layout := parse_layout accepted
  cases parsed : parseTokenModule freestanding (lex source) with
  | none => simp [parse, parseTokens, layout, parsed] at accepted
  | some candidate =>
    have same : candidate.val = declarations := by simpa [parse, parseTokens, layout, parsed] using accepted
    exact same ▸ candidate.property

theorem parse_source_spans {freestanding : Bool} {source : ByteArray} {declarations : List Declaration}
    (accepted : parse freestanding source = some declarations) :
    ∃ spans, LexerComplete.Covers (sourceBytes source) source.size 0 spans ∧
      layoutAllowed (sourceBytes source) spans = true ∧
      ParsedModule freestanding (spans.map (Lexer.tokenBytes (sourceBytes source))) declarations :=
  ⟨LexerComplete.tokens (sourceBytes source) 0 source.size, LexerComplete.tokens_cover _ _ _ (Nat.zero_le _),
    parse_layout accepted, parse_sound accepted⟩

private def artifactCheck (freestanding : Bool) (wasm : ByteArray) (declarations : List Declaration) : Bool :=
  if freestanding then MultiArtifact.checkFreeDeclarations wasm declarations
  else MultiArtifact.checkCheckedDeclarations wasm declarations

def validateTokens (freestanding : Bool) (tokens : Tokens) (wasm : ByteArray) : Option (List Declaration) := do
  let declarations ← parseTokens freestanding tokens
  if artifactCheck freestanding wasm declarations then some declarations else none

def validate (freestanding : Bool) (source wasm : ByteArray) : Option (List Declaration) := do
  let declarations ← parse freestanding source
  if artifactCheck freestanding wasm declarations then some declarations else none

theorem validate_tokenized (freestanding : Bool) (source wasm : ByteArray) (spans : List Lexer.Span)
    (scanned : sourceSpans source = spans) : validate freestanding source wasm =
      if layoutAllowed (sourceBytes source) spans then
        validateTokens freestanding (spans.map (Lexer.tokenBytes (sourceBytes source))) wasm
      else none := by
  unfold validate
  rw [parse_tokenized freestanding source spans scanned]
  split
  · rfl
  · rfl

private theorem validate_checks {freestanding : Bool} {source wasm : ByteArray} {ds : List Declaration}
    (success : validate freestanding source wasm = some ds) :
    parse freestanding source = some ds ∧ artifactCheck freestanding wasm ds = true := by
  cases parsed : parse freestanding source with
  | none => simp [validate, parsed] at success
  | some proposed =>
    by_cases checked : artifactCheck freestanding wasm proposed = true
    · have equal : proposed = ds := by simpa [validate, parsed, checked] using success
      subst ds
      exact ⟨rfl, checked⟩
    · simp [validate, parsed, checked] at success

theorem validate_source_spans {freestanding : Bool} {source wasm : ByteArray} {ds : List Declaration}
    (accepted : validate freestanding source wasm = some ds) :
    ∃ spans, LexerComplete.Covers (sourceBytes source) source.size 0 spans ∧
      layoutAllowed (sourceBytes source) spans = true ∧
      ParsedModule freestanding (spans.map (Lexer.tokenBytes (sourceBytes source))) ds :=
  parse_source_spans (validate_checks accepted).1

theorem validateFree_sound {source wasm : ByteArray} {ds : List Declaration}
    (accepted : validate true source wasm = some ds) :
    ParsedModule true (lex source) ds ∧
      ∀ (position : Nat) (d : Declaration), ds[position]? = some d →
        ∀ args : Env d.arity.val, MultiArtifact.invokeFree wasm ds position args.toList =
          some (ScalarCompilation.observe (ScalarSource.eval args d.body)) := by
  obtain ⟨parsed, artifact⟩ := validate_checks accepted
  exact ⟨parse_sound parsed, MultiArtifact.checkFreeDeclarations_sound artifact⟩

theorem validateChecked_sound {source wasm : ByteArray} {ds : List Declaration}
    (accepted : validate false source wasm = some ds) :
    ParsedModule false (lex source) ds ∧
      ∀ (position : Nat) (d : Declaration), ds[position]? = some d →
        ∀ (args : Env d.arity.val) (scratchTop : UInt32),
          MultiArtifact.invokeChecked wasm ds position args.toList scratchTop =
            some (MultiArtifact.checkedExpected d args scratchTop) := by
  obtain ⟨parsed, artifact⟩ := validate_checks accepted
  exact ⟨parse_sound parsed, MultiArtifact.checkCheckedDeclarations_sound artifact⟩

end Dewdrop.LexerScalarSource

#audit_dewdrop_proofs Dewdrop.LexerScalarSource
