import Dewdrop.NumericLiteral

/-!
The ordinary direct scalar call in `self_host/30_backends/scalar_wasm.dew` (`invocation`)
checks the resolved declaration's arity and each expression node's source
type before handing the links to `lower_call`. The node's type is word 6 of
its tape row. Source signatures and result types come from `module.dew`.
The argument stream below supplies each successful expression's typed node,
with the punctuation following it; argument expressions remain opaque.

The result check models a reachable non-Unit return (`prepare_return`) or
an exact-type argument consumption. A call has the callee's declared result
type independent of the surrounding hint. Erasing a thin type to its
representation is subsequent to source type checking. Name resolution,
valid signature storage, expression typing, inlining, and ABI placement
are inputs or separate contracts. Generic calls, methods, function pointers,
Unit/foreign-void returns, and aggregate ABI lowering are outside this model.
-/

namespace Dewdrop.CallSignature

abbrev Code := UInt32

structure Signature where
  parameters : List Code
  result : Code
  deriving DecidableEq, Repr

/-- The arity and descriptor words at declaration offsets 2, 15, 18, 19,
with the resolved type vector read from its validated backing storage. -/
structure StoredSignature where
  arity : Nat
  packed : UInt32
  result : Code
  resolved : List Code
  deriving Repr

def compactTag (type : Code) : Code := if type ≤ 6 then type else 7

def packedTag (word : UInt32) (ordinal : Nat) : Code :=
  (word >>> UInt32.ofNat (ordinal * 3)) &&& 7

def parameterType (stored : StoredSignature) (ordinal : Nat) : Option Code :=
  if ordinal < 6 then
    let tag := packedTag stored.packed ordinal
    if tag = 7 then stored.resolved[ordinal]? else some tag
  else stored.resolved[ordinal]?

/-- The analyzer has synchronized the inline tags and resolved vector with
the declaration. A resolved word is needed only for an extended argument. -/
structure WellStored (stored : StoredSignature) (signature : Signature) : Prop where
  arity : stored.arity = signature.parameters.length
  result : stored.result = signature.result
  tags : ∀ ordinal (inside : ordinal < signature.parameters.length), ordinal < 6 →
    packedTag stored.packed ordinal = compactTag signature.parameters[ordinal]
  table : ∀ ordinal (inside : ordinal < signature.parameters.length),
    (6 ≤ ordinal ∨ compactTag signature.parameters[ordinal] = 7) →
    stored.resolved[ordinal]? = some signature.parameters[ordinal]

theorem parameterType_exact (stored : StoredSignature) (signature : Signature)
    (valid : WellStored stored signature) (ordinal : Nat) (inside : ordinal < signature.parameters.length) :
    parameterType stored ordinal = some signature.parameters[ordinal] := by
  by_cases compact : ordinal < 6
  · rw [parameterType, ite_eq_left compact, valid.tags ordinal inside compact]
    by_cases extended : signature.parameters[ordinal] ≤ 6
    · have notSentinel : signature.parameters[ordinal] ≠ 7 := by
        intro wrong
        rw [wrong] at extended
        exact (by decide : ¬ (7 : UInt32) ≤ 6) extended
      simp [compactTag, extended, notSentinel]
    · simpa [compactTag, extended] using valid.table ordinal inside (.inr (by simp [compactTag, extended]))
  · simp [parameterType, compact, valid.table ordinal inside (.inl (by omega))]

def StoredSignature.decode (stored : StoredSignature) : Option Signature := do
  if stored.arity > 32 then none else
    let parameters ← (List.range stored.arity).mapM (parameterType stored)
    return ⟨parameters, stored.result⟩

theorem StoredSignature.decode_exact (stored : StoredSignature) (signature : Signature)
    (valid : WellStored stored signature) (supported : signature.parameters.length ≤ 32) :
    stored.decode = some signature := by
  have equal : (List.range stored.arity).map (parameterType stored) = signature.parameters.map some := by
    apply List.ext_getElem
    · simp [valid.arity]
    · intro ordinal left right
      have inside : ordinal < signature.parameters.length := by simpa using right
      simp only [List.getElem_map, List.getElem_range]
      exact parameterType_exact stored signature valid ordinal inside
  have gather (codes : List Code) : (codes.map (some : Code → Option Code)).mapM id = some codes := by
    induction codes with
    | nil => rfl
    | cons head tail ih => simp [List.mapM_cons, ih]
  have within : ¬ stored.arity > 32 := by rw [valid.arity]; omega
  unfold StoredSignature.decode
  simp only [within, ite_false]
  have decoded : (List.range stored.arity).mapM (parameterType stored) = some signature.parameters := by
    change (List.range stored.arity).mapM (id ∘ parameterType stored) = some signature.parameters
    rw [← List.mapM_map (g := id) (f := parameterType stored), equal, gather]
  rw [decoded, valid.result]
  cases signature
  rfl

structure Argument where
  node : UInt32
  type : Code
  deriving DecidableEq, Repr

inductive Token where
  | argument (value : Argument)
  | comma
  | close
  | other
  deriving DecidableEq, Repr

inductive Reject where
  | signature
  | expression
  | argument
  | punctuation
  | result
  deriving DecidableEq, Repr

def Argument.fits (expected : Code) (value : Argument) : Bool :=
  decide (1 < value.node) && value.type == expected

private def separator (needComma : Bool) (tokens : List Token) : Except Reject (List Token) :=
  if needComma then
    match tokens with
    | .comma :: tail => .ok tail
    | _ => .error .punctuation
  else .ok tokens

private theorem separator_sound (needComma : Bool) (tokens tail : List Token)
    (accepted : separator needComma tokens = .ok tail) :
    tokens = (if needComma then [.comma] else []) ++ tail := by
  cases needComma with
  | false => simpa [separator] using accepted
  | true =>
    cases tokens with
    | nil => simp [separator] at accepted
    | cons token rest => cases token <;> simp_all [separator]

private def checkEnd : Bool → List Token → Except Reject (List Argument × List Token)
  | _, .close :: rest => .ok ([], rest)
  | true, .comma :: .close :: rest => .ok ([], rest)
  | _, _ => .error .punctuation

private def checkArgumentsFrom : Bool → List Code → List Token → Except Reject (List Argument × List Token)
  | afterArgument, [], tokens => checkEnd afterArgument tokens
  | _, expected :: parameters, .argument value :: rest =>
    if !value.fits expected then .error .argument else
      match separator (!parameters.isEmpty) rest with
      | .error failure => .error failure
      | .ok remaining =>
        match checkArgumentsFrom true parameters remaining with
        | .error failure => .error failure
        | .ok (arguments, tail) => .ok (value :: arguments, tail)
  | _, _ :: _, _ => .error .expression

/-- Consume one argument per declared parameter, then a closing parenthesis.
Only a nonempty argument list accepts one trailing comma. -/
def checkArguments : List Code → List Token → Except Reject (List Argument × List Token) :=
  checkArgumentsFrom false

/-- Canonical argument/separator stream after the opening parenthesis. -/
def argumentTokens : List Argument → Bool → List Token
  | [], trailing => if trailing then [.comma, .close] else [.close]
  | value :: arguments, trailing =>
    [.argument value] ++ (if !arguments.isEmpty then [.comma] else []) ++ argumentTokens arguments trailing

private theorem checkEnd_sound (afterArgument : Bool) (tokens : List Token)
    (arguments : List Argument) (rest : List Token) (accepted : checkEnd afterArgument tokens = .ok (arguments, rest)) :
    arguments = [] ∧ ∃ trailing, (trailing = true → afterArgument = true) ∧
      tokens = argumentTokens [] trailing ++ rest := by
  cases tokens with
  | nil => cases afterArgument <;> simp [checkEnd] at accepted
  | cons token tail =>
    cases token with
    | close =>
      simp [checkEnd] at accepted
      obtain ⟨rfl, rfl⟩ := accepted
      exact ⟨rfl, false, by simp, rfl⟩
    | argument | other => cases afterArgument <;> simp [checkEnd] at accepted
    | comma =>
      cases afterArgument with
      | false => simp [checkEnd] at accepted
      | true =>
        cases tail with
        | nil => simp [checkEnd] at accepted
        | cons token suffix =>
          cases token <;> simp [checkEnd] at accepted
          obtain ⟨rfl, rfl⟩ := accepted
          exact ⟨rfl, true, by simp, rfl⟩

private theorem checkArgumentsFrom_sound (parameters : List Code) (afterArgument : Bool) (tokens : List Token)
    (arguments : List Argument) (rest : List Token)
    (accepted : checkArgumentsFrom afterArgument parameters tokens = .ok (arguments, rest)) :
    arguments.map Argument.type = parameters ∧
      (∀ value ∈ arguments, 1 < value.node) ∧
      ∃ trailing, (trailing = true → afterArgument = true ∨ arguments ≠ []) ∧
        tokens = argumentTokens arguments trailing ++ rest := by
  induction parameters generalizing afterArgument tokens arguments rest with
  | nil =>
    obtain ⟨rfl, trailing, allowed, exact⟩ := checkEnd_sound afterArgument tokens arguments rest accepted
    exact ⟨rfl, by simp, trailing, fun h => .inl (allowed h), exact⟩
  | cons expected parameters ih =>
    cases tokens with
    | nil => simp [checkArgumentsFrom] at accepted
    | cons token tail =>
      cases token with
      | comma | close | other => simp [checkArgumentsFrom] at accepted
      | argument value =>
        by_cases fits : value.fits expected = true
        · cases separated : separator (!parameters.isEmpty) tail with
          | error failure => simp [checkArgumentsFrom, fits, separated] at accepted
          | ok remaining =>
            cases checked : checkArgumentsFrom true parameters remaining with
            | error failure => simp [checkArgumentsFrom, fits, separated, checked] at accepted
            | ok pair =>
              obtain ⟨more, suffix⟩ := pair
              have same : value :: more = arguments ∧ suffix = rest := by
                simpa [checkArgumentsFrom, fits, separated, checked] using accepted
              rcases same with ⟨rfl, rfl⟩
              obtain ⟨types, nodes, trailing, _, exact⟩ := ih true remaining more suffix checked
              have tag : 1 < value.node ∧ value.type = expected := by simpa [Argument.fits] using fits
              have punctuation := separator_sound (!parameters.isEmpty) tail remaining separated
              have empty : parameters.isEmpty = more.isEmpty := by rw [← types]; simp
              refine ⟨by simp [tag.2, types], ?_, trailing, by simp, ?_⟩
              · intro argument member
                rcases List.mem_cons.mp member with rfl | later
                · exact tag.1
                · exact nodes argument later
              · rw [punctuation, exact, empty]
                simp [argumentTokens, List.append_assoc]
        · simp [checkArgumentsFrom, fits] at accepted

theorem checkArguments_sound (parameters : List Code) (tokens : List Token)
    (arguments : List Argument) (rest : List Token) (accepted : checkArguments parameters tokens = .ok (arguments, rest)) :
    arguments.map Argument.type = parameters ∧
      (∀ value ∈ arguments, 1 < value.node) ∧
      ∃ trailing, (trailing = true → arguments ≠ []) ∧ tokens = argumentTokens arguments trailing ++ rest := by
  simpa using checkArgumentsFrom_sound parameters false tokens arguments rest accepted

private theorem checkArgumentsFrom_complete (arguments : List Argument) (rest : List Token)
    (afterArgument trailing : Bool) (allowed : trailing = true → afterArgument = true ∨ arguments ≠ [])
    (nodes : ∀ value ∈ arguments, 1 < value.node) :
    checkArgumentsFrom afterArgument (arguments.map Argument.type) (argumentTokens arguments trailing ++ rest) =
      .ok (arguments, rest) := by
  induction arguments generalizing afterArgument with
  | nil => cases afterArgument <;> cases trailing <;> simp_all [argumentTokens, checkArgumentsFrom, checkEnd]
  | cons head tail ih =>
    have tailNodes : ∀ value ∈ tail, 1 < value.node := fun value member => nodes value (by simp [member])
    have typed : head.fits head.type = true := by simp [Argument.fits, nodes head (by simp)]
    have separated :
        separator (!(tail.map Argument.type).isEmpty)
          ((if !tail.isEmpty then [.comma] else []) ++ (argumentTokens tail trailing ++ rest)) =
          .ok (argumentTokens tail trailing ++ rest) := by
      cases tail <;> rfl
    simp only [argumentTokens, List.map_cons, List.cons_append, List.nil_append, List.append_assoc,
      checkArgumentsFrom, typed, Bool.not_true, Bool.false_eq_true, ite_false, separated, ih true (by simp) tailNodes]

theorem checkArguments_complete (arguments : List Argument) (rest : List Token) (trailing : Bool)
    (allowed : trailing = true → arguments ≠ []) (nodes : ∀ value ∈ arguments, 1 < value.node) :
    checkArguments (arguments.map Argument.type) (argumentTokens arguments trailing ++ rest) =
      .ok (arguments, rest) :=
  checkArgumentsFrom_complete arguments rest false trailing (fun h => .inr (allowed h)) nodes

structure Call where
  arguments : List Argument
  result : Code
  rest : List Token
  deriving DecidableEq, Repr

def invoke (signature : Signature) (tokens : List Token) : Except Reject Call :=
  match checkArguments signature.parameters tokens with
  | .error failure => .error failure
  | .ok (arguments, rest) => .ok ⟨arguments, signature.result, rest⟩

def invokeStored (stored : StoredSignature) (tokens : List Token) : Except Reject Call :=
  match stored.decode with
  | some signature => invoke signature tokens
  | none => .error .signature

theorem invoke_sound (signature : Signature) (tokens : List Token) (call : Call)
    (accepted : invoke signature tokens = .ok call) :
    call.arguments.map Argument.type = signature.parameters ∧ call.arguments.length = signature.parameters.length ∧
      (∀ value ∈ call.arguments, 1 < value.node) ∧ call.result = signature.result ∧
      ∃ trailing, (trailing = true → call.arguments ≠ []) ∧
        tokens = argumentTokens call.arguments trailing ++ call.rest := by
  cases checked : checkArguments signature.parameters tokens with
  | error failure => simp [invoke, checked] at accepted
  | ok pair =>
    obtain ⟨arguments, rest⟩ := pair
    have equal : ⟨arguments, signature.result, rest⟩ = call := by
      simpa [invoke, checked] using accepted
    subst call
    obtain ⟨tags, nodes, punctuation⟩ := checkArguments_sound signature.parameters tokens arguments rest checked
    exact ⟨tags, by simpa using congrArg List.length tags, nodes, rfl, punctuation⟩

theorem invokeStored_exact (stored : StoredSignature) (signature : Signature)
    (valid : WellStored stored signature) (supported : signature.parameters.length ≤ 32) (tokens : List Token) :
    invokeStored stored tokens = invoke signature tokens := by
  rw [invokeStored, stored.decode_exact signature valid supported]

/-- A scalar-consuming context (such as a reachable non-Unit return) uses
the declared source tag, not the representation width. -/
def prepareResult (expected : Code) (value : Argument) : Except Reject Argument :=
  if value.fits expected then .ok value else .error .result

theorem prepareResult_exact (expected : Code) (value accepted : Argument)
    (valid : prepareResult expected value = .ok accepted) :
    accepted = value ∧ accepted.type = expected ∧ 1 < accepted.node := by
  by_cases fits : value.fits expected = true
  · have equal : value = accepted := by simpa [prepareResult, fits] using valid
    subst accepted
    have tag : 1 < value.node ∧ value.type = expected := by simpa [Argument.fits] using fits
    exact ⟨rfl, tag.2, tag.1⟩
  · simp [prepareResult, fits] at valid

theorem call_result_exact (signature : Signature) (tokens : List Token) (call : Call) (node : UInt32)
    (expected : Code) (result : Argument) (invoked : invoke signature tokens = .ok call)
    (used : prepareResult expected ⟨node, call.result⟩ = .ok result) :
    signature.result = expected ∧ result.type = expected := by
  have declared := (invoke_sound signature tokens call invoked).2.2.2.1
  obtain ⟨actual, tag, _⟩ := prepareResult_exact expected _ result used
  have usesCallType := congrArg Argument.type actual
  exact ⟨declared.symm.trans (usesCallType.symm.trans tag), tag⟩

/-- The layout representation word at shape offset 10 is consulted only for
a nominal type ID. A zero word leaves the original type untouched. -/
def reprType (readModule : UInt32 → UInt32) (type : Code) : Code :=
  if 16384 ≤ type ∧ type < 0x02000000 then
    let repr := readModule (type - 16384 + 10)
    if repr = 0 then type else repr
  else type

/-- The Wasm ABI tag of the integer, Bool, Unit and float representations
in this model. Other representations have separate production branches. -/
def scalarWasmType (type : Code) : UInt8 :=
  if type = 8 then 0x7d else if type = 9 then 0x7c else
  if type = 3 ∨ type = 4 ∨ type = 14 ∨ type = 15 then 0x7e else 0x7f

theorem result_rejects_different_source_type (expected : Code) (value : Argument)
    (different : value.type ≠ expected) : prepareResult expected value = .error .result := by
  simp [prepareResult, Argument.fits, different]

theorem equal_abi_allows_distinct_source_types :
    scalarWasmType 1 = scalarWasmType 2 ∧ prepareResult 1 ⟨7, 2⟩ = .error .result := by
  exact ⟨rfl, rfl⟩

theorem thin_scalar_repr (readModule : UInt32 → UInt32) (nominal inner : Code)
    (validId : 16384 ≤ nominal ∧ nominal < 0x02000000)
    (stored : readModule (nominal - 16384 + 10) = inner) (nonzero : inner ≠ 0) :
    reprType readModule nominal = inner := by
  simp [reprType, validId, stored, nonzero]

open NumericLiteral (IntType WordWidth)

/-- A representative subset of the integer conversion dispatch in
`int_conversion_kind`: zero/sign-extension, truncation, bit reinterpretation
and checked pointer-sized narrowing. -/
inductive Cast where
  | u64FromU32 | i64FromI32 | u32FromU64Trunc
  | u32FromI32Bits | i32FromU32Bits | u32FromUSize
  deriving DecidableEq, Repr

def Cast.source : Cast → IntType
  | .u64FromU32 | .i32FromU32Bits => .u32
  | .i64FromI32 | .u32FromI32Bits => .i32
  | .u32FromU64Trunc => .u64
  | .u32FromUSize => .usize

def Cast.target : Cast → IntType
  | .u64FromU32 => .u64
  | .i64FromI32 => .i64
  | .i32FromU32Bits => .i32
  | .u32FromU64Trunc | .u32FromI32Bits | .u32FromUSize => .u32

/-- The intrinsic checks its source type and produces a destination type.
A checked narrowing may still trap when evaluated. -/
def Cast.typecheck (cast : Cast) (width : WordWidth) (sourceType : Code) : Option Code :=
  if sourceType = cast.source.typeCode width then some (cast.target.typeCode width) else none

theorem Cast.typecheck_exact (cast : Cast) (width : WordWidth) (sourceType resultType : Code) :
    cast.typecheck width sourceType = some resultType ↔
      sourceType = cast.source.typeCode width ∧ resultType = cast.target.typeCode width := by
  by_cases sourceMatches : sourceType = cast.source.typeCode width
  · simp [Cast.typecheck, sourceMatches, eq_comm]
  · simp [Cast.typecheck, sourceMatches]

def Cast.resultBits (cast : Cast) (value : UInt64) : UInt64 :=
  if cast = .i64FromI32 then UInt64.ofBitVec ((value.toBitVec.setWidth 32).signExtend 64)
  else value.toUInt32.toUInt64

def Cast.fitsRange (cast : Cast) (width : WordWidth) (bits : UInt64) : Bool :=
  if cast = .u32FromUSize ∧ width = .w64 then decide (bits.toNat < 2 ^ 32) else true

structure TypedBits where
  type : Code
  bits : UInt64
  deriving DecidableEq, Repr

inductive CastFailure where
  | sourceType
  | numericTrap
  deriving DecidableEq, Repr

/-- Evaluation on a scalar value in canonical SSA storage. In particular
32-bit pointer values have already been zero extended to this UInt64 view. -/
def Cast.evaluate (cast : Cast) (width : WordWidth) (value : TypedBits) : Except CastFailure TypedBits :=
  match cast.typecheck width value.type with
  | none => .error .sourceType
  | some type =>
    if cast.fitsRange width value.bits then .ok ⟨type, cast.resultBits value.bits⟩ else .error .numericTrap

theorem Cast.evaluate_exact (cast : Cast) (width : WordWidth) (value result : TypedBits) :
    cast.evaluate width value = .ok result ↔
      value.type = cast.source.typeCode width ∧ cast.fitsRange width value.bits = true ∧
        result = ⟨cast.target.typeCode width, cast.resultBits value.bits⟩ := by
  by_cases sourceMatches : value.type = cast.source.typeCode width
  · by_cases fits : cast.fitsRange width value.bits = true
    · simp [Cast.evaluate, Cast.typecheck, sourceMatches, fits, eq_comm]
    · simp [Cast.evaluate, Cast.typecheck, sourceMatches, fits]
  · simp [Cast.evaluate, Cast.typecheck, sourceMatches]

theorem checked_usize_narrowing_traps (bits : UInt64) (overflow : 2 ^ 32 ≤ bits.toNat) :
    Cast.u32FromUSize.evaluate .w64 ⟨14, bits⟩ = .error .numericTrap := by
  have tooWide : ¬ bits.toNat < 2 ^ 32 := by omega
  simp [Cast.evaluate, Cast.typecheck, Cast.source, Cast.fitsRange, IntType.typeCode, tooWide]

end Dewdrop.CallSignature
