import Dewdrop.NativeLeaf
import Dewdrop.X86Scalar

namespace Dewdrop.NativeSource

/-!
Canonical Dew source for native integer leaves. The checked RISC profile uses
public functions with at most two `I32`, `U32`, or `U64` parameters and a
single value expression. It accepts decimal and hexadecimal literals with
contextual types or explicit suffixes, signed negative literals, named
parameters, and wrapping same-width arithmetic. The source evaluator has no
instruction or object dependency. Register number and result extension are
separate ABI operations.
-/

inductive Ty where
  | i32 | u32 | u64
  deriving DecidableEq, Repr

def Ty.width : Ty → Nat
  | .u64 => 64
  | _ => 32

def Ty.spelling : Ty → String
  | .i32 => "I32"
  | .u32 => "U32"
  | .u64 => "U64"

def Ty.suffix : Ty → String
  | .i32 => "i32"
  | .u32 => "u32"
  | .u64 => "u64"

inductive Arithmetic where
  | add | sub | mul

def Arithmetic.spelling : Arithmetic → String
  | .add => "+"
  | .sub => "-"
  | .mul => "*"

def Arithmetic.eval (op : Arithmetic) (left right : BitVec width) : BitVec width :=
  match op with
  | .add => left + right
  | .sub => left - right
  | .mul => left * right

inductive SurfaceExpr where
  | identifier (name : String)
  | literal (token : String)
  | binary (op : Arithmetic) (left right : SurfaceExpr)

structure Parameter where
  name : String
  ty : Ty

structure Declaration where
  name : String
  params : List Parameter
  result : Ty
  body : SurfaceExpr

def renderExpr (operand : Bool) : SurfaceExpr → String
  | .identifier name => name
  | .literal token => token
  | .binary op left right =>
    let text := renderExpr true left ++ " " ++ op.spelling ++ " " ++ renderExpr true right
    if operand then "(" ++ text ++ ")" else text

def renderDeclaration (decl : Declaration) : String :=
  let params := String.intercalate ", " (decl.params.map fun p => p.name ++ ": " ++ p.ty.spelling)
  "pub fn " ++ decl.name ++ "(" ++ params ++ ") -> " ++ decl.result.spelling ++
    " { " ++ renderExpr false decl.body ++ " }\n"

def renderModule (declarations : List Declaration) : String :=
  String.join (declarations.map renderDeclaration)

private def hexDigit (digit : Char) : Nat :=
  if digit.isDigit then digit.toNat - '0'.toNat else digit.toLower.toNat - 'a'.toNat + 10

private def magnitude : List Char → Option Nat
  | '0' :: 'x' :: digits | '0' :: 'X' :: digits =>
    if !digits.isEmpty && digits.all Char.isHexDigit then
      some (digits.foldl (fun value digit => 16 * value + hexDigit digit) 0)
    else none
  | digits =>
    if !digits.isEmpty && digits.all Char.isDigit then
      some (digits.foldl (fun value digit => 10 * value + (digit.toNat - '0'.toNat)) 0)
    else none

/-- Decode the spelling before converting it to bits. The signed minimum
    has magnitude 2^31, whereas a positive I32 literal is strictly smaller. -/
def parseLiteral (ty : Ty) (token : String) : Option (BitVec ty.width) := do
  let numeral := if token.endsWith ty.suffix then (token.dropEnd ty.suffix.length).toString else token
  let (negative, digits) := match numeral.toList with
    | '-' :: rest => (true, rest)
    | rest => (false, rest)
  if negative && ty != .i32 then none else
    let number ← magnitude digits
    let limit := if ty = .i32 then (if negative then 2 ^ 31 + 1 else 2 ^ 31) else 2 ^ ty.width
    if number < limit then
      let bits := BitVec.ofNat ty.width number
      some (if negative then -bits else bits)
    else none

inductive Expr (ty : Ty) where
  | parameter (position : Nat)
  | literal (bits : BitVec ty.width)
  | binary (op : Arithmetic) (left right : Expr ty)

/-- Resolve names by their source parameter position. Each operand and any
    suffix must agree with the expected Dew integer type. -/
def elaborate (params : List Parameter) (ty : Ty) : SurfaceExpr → Option (Expr ty)
  | .identifier name => do
    let (parameter, position) ← params.zipIdx.find? (fun pair => pair.1.name == name)
    if parameter.ty = ty then some (.parameter position) else none
  | .literal token => (parseLiteral ty token).map .literal
  | .binary op left right => do
    let left ← elaborate params ty left
    let right ← elaborate params ty right
    return .binary op left right

def eval (arguments : Nat → BitVec 64) : Expr ty → BitVec ty.width
  | .parameter position => (arguments position).truncate ty.width
  | .literal bits => bits
  | .binary op left right => op.eval (eval arguments left) (eval arguments right)

def validSignature (decl : Declaration) : Bool :=
  ScalarSourceText.isExportIdentifier decl.name &&
    decl.params.all (fun p => ScalarSourceText.isExportIdentifier p.name) &&
    decide ((decl.params.map Parameter.name).Nodup) && decide (decl.params.length ≤ 2)

def wellFormed (decl : Declaration) : Bool :=
  validSignature decl && (elaborate decl.params decl.result decl.body).isSome

/-- A candidate uses the canonical spelling and every declaration admits a
    typed elaboration under its own parameter list. -/
structure ModuleSpells (declarations : List Declaration) (text : String) : Prop where
  spelling : text = renderModule declarations
  uniqueNames : (declarations.map Declaration.name).Nodup
  elaborated : ∀ decl ∈ declarations,
    validSignature decl = true ∧ ∃ expr, elaborate decl.params decl.result decl.body = some expr

def checkModule (source : List UInt8) (declarations : List Declaration) : Bool :=
  decide (source = (renderModule declarations).toUTF8.data.toList) &&
    decide ((declarations.map Declaration.name).Nodup) && declarations.all wellFormed

theorem checkModule_sound {source : List UInt8} {declarations : List Declaration}
    (accepted : checkModule source declarations = true) :
    ∃ text, ModuleSpells declarations text ∧ source = text.toUTF8.data.toList := by
  simp only [checkModule, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at accepted
  obtain ⟨⟨bytes, names⟩, checked⟩ := accepted
  refine ⟨renderModule declarations, ⟨rfl, names, ?_⟩, bytes⟩
  intro decl listed
  have valid := Bool.and_eq_true_iff.mp (checked decl listed)
  cases elaborated : elaborate decl.params decl.result decl.body with
  | none => rw [elaborated] at valid; simp at valid
  | some expr => exact ⟨valid.1, expr, rfl⟩

private def rv64Word : (ty : Ty) → BitVec ty.width → BitVec 64
  | .u64, value => value
  | .i32, value | .u32, value => value.signExtend 64

private def aarch64Word : (ty : Ty) → BitVec ty.width → BitVec 64
  | .u64, value => value
  | .i32, value | .u32, value => value.zeroExtend 64

def evalDeclaration (decl : Declaration) (arguments : Nat → BitVec 64) : Option (BitVec decl.result.width) :=
  (elaborate decl.params decl.result decl.body).map (eval arguments)

def evalRV64 (decl : Declaration) (regs : NativeLeaf.Registers) : Option NativeLeaf.Value :=
  (evalDeclaration decl (fun index => RV64.read regs (BitVec.ofNat 5 (10 + index)))).map (rv64Word decl.result)

def evalAArch64 (decl : Declaration) (regs : NativeLeaf.Registers) : Option NativeLeaf.Value :=
  (evalDeclaration decl (fun index => AArch64.read regs (BitVec.ofNat 5 index))).map (aarch64Word decl.result)

private def literalDecl (name : String) (ty : Ty) (token : String) : Declaration :=
  ⟨name, [], ty, .literal token⟩

private def immediateDecl (name : String) (ty : Ty) (op : Arithmetic) (token : String) : Declaration :=
  ⟨name, [⟨"value", ty⟩], ty, .binary op (.identifier "value") (.literal token)⟩

private def registerDecl (name : String) (ty : Ty) (op : Arithmetic) : Declaration :=
  ⟨name, [⟨"lhs", ty⟩, ⟨"rhs", ty⟩], ty, .binary op (.identifier "lhs") (.identifier "rhs")⟩

private theorem eval_literal (name : String) (ty : Ty) (token : String) (value : BitVec ty.width)
    (arguments : Nat → BitVec 64) (parsed : parseLiteral ty token = some value) :
    evalDeclaration (literalDecl name ty token) arguments = some value := by
  simp [evalDeclaration, literalDecl, elaborate, parsed, eval]

private theorem eval_immediate (name : String) (ty : Ty) (op : Arithmetic) (token : String)
    (value : BitVec ty.width) (arguments : Nat → BitVec 64) (parsed : parseLiteral ty token = some value) :
    evalDeclaration (immediateDecl name ty op token) arguments =
      some (op.eval ((arguments 0).truncate ty.width) value) := by
  simp [evalDeclaration, immediateDecl, elaborate, parsed, eval]

def rv64 : NativeLeaf.RV64Fixture.Export → Declaration
  | .addImmediate => immediateDecl "rv64_add_immediate" .u64 .add "2047u64"
  | .subWordImmediate => immediateDecl "rv64_add_word_immediate" .u32 .sub "2048u32"
  | .addRegister => registerDecl "rv64_add_register" .u64 .add
  | .subWordRegister => registerDecl "rv64_sub_word_register" .u32 .sub
  | .smallLiteral => literalDecl "rv64_small_literal" .i32 "-2048"
  | .highLiteral => literalDecl "rv64_high_literal" .u32 "0x80000000"
  | .roundedLiteral => literalDecl "rv64_rounded_literal" .u32 "0x7fffffff"
  | .belowSmallLiteral => literalDecl "rv64_below_small_literal" .u32 "0xfffff7ff"
  | .wideLiteral => literalDecl "rv64_wide_literal" .u64 "0x0000000100000fff"
  | .zeroChunkLiteral => literalDecl "rv64_zero_chunk_literal" .u64 "0x0000000100000000"
  | .maxSignedLiteral => literalDecl "rv64_max_signed_literal" .u64 "0x7fffffffffffffff"
  | .minSignedLiteral => literalDecl "rv64_min_signed_literal" .u64 "0x8000000000000000"

def rv64Exports : List NativeLeaf.RV64Fixture.Export :=
  [.addImmediate, .subWordImmediate, .addRegister, .subWordRegister, .smallLiteral, .highLiteral,
    .roundedLiteral, .belowSmallLiteral, .wideLiteral, .zeroChunkLiteral, .maxSignedLiteral, .minSignedLiteral]

def aarch64 : NativeLeaf.AArch64Fixture.Export → Declaration
  | .zero => literalDecl "aarch64_zero" .u64 "0"
  | .oneHalfword => literalDecl "aarch64_one_halfword" .u64 "0xffff"
  | .wordLiteral => literalDecl "aarch64_word_literal" .u32 "0xffff0001"
  | .sparseLiteral => literalDecl "aarch64_sparse_literal" .u64 "0x8000000000000000"
  | .denseLiteral => literalDecl "aarch64_dense_literal" .u64 "0xabcd0123fffffedc"
  | .addImmediate => immediateDecl "aarch64_add_immediate" .u64 .add "4095u64"
  | .subShiftedImmediate => immediateDecl "aarch64_sub_shifted_immediate" .u32 .sub "0xfff000u32"

def aarch64Exports : List NativeLeaf.AArch64Fixture.Export :=
  [.zero, .oneHalfword, .wordLiteral, .sparseLiteral, .denseLiteral, .addImmediate, .subShiftedImmediate]

theorem rv64_result (kind : NativeLeaf.RV64Fixture.Export) (regs : NativeLeaf.Registers) :
    evalRV64 (rv64 kind) regs = some (NativeLeaf.RV64Fixture.result kind regs) := by
  have add : parseLiteral .u64 "2047u64" = some 2047 := by decide +kernel
  have sub : parseLiteral .u32 "2048u32" = some 2048 := by decide +kernel
  have small : parseLiteral .i32 "-2048" = some 0xfffff800 := by decide +kernel
  have high : parseLiteral .u32 "0x80000000" = some 0x80000000 := by decide +kernel
  have rounded : parseLiteral .u32 "0x7fffffff" = some 0x7fffffff := by decide +kernel
  have belowSmall : parseLiteral .u32 "0xfffff7ff" = some 0xfffff7ff := by decide +kernel
  have wide : parseLiteral .u64 "0x0000000100000fff" = some 0x0000000100000fff := by decide +kernel
  have zeroChunk : parseLiteral .u64 "0x0000000100000000" = some 0x0000000100000000 := by decide +kernel
  have maxSigned : parseLiteral .u64 "0x7fffffffffffffff" = some 0x7fffffffffffffff := by decide +kernel
  have minSigned : parseLiteral .u64 "0x8000000000000000" = some 0x8000000000000000 := by decide +kernel
  cases kind <;> first | rfl | (
    simp only [rv64, evalRV64, eval_immediate _ _ _ _ _ _ add, eval_immediate _ _ _ _ _ _ sub,
      eval_literal _ _ _ _ _ small, eval_literal _ _ _ _ _ high, eval_literal _ _ _ _ _ rounded,
      eval_literal _ _ _ _ _ belowSmall, eval_literal _ _ _ _ _ wide, eval_literal _ _ _ _ _ zeroChunk,
      eval_literal _ _ _ _ _ maxSigned, eval_literal _ _ _ _ _ minSigned]
    rfl)

theorem aarch64_result (kind : NativeLeaf.AArch64Fixture.Export) (regs : NativeLeaf.Registers) :
    evalAArch64 (aarch64 kind) regs = some (NativeLeaf.AArch64Fixture.result kind regs) := by
  have oneHalfword : parseLiteral .u64 "0xffff" = some 0xffff := by decide +kernel
  have wordLiteral : parseLiteral .u32 "0xffff0001" = some 0xffff0001 := by decide +kernel
  have sparse : parseLiteral .u64 "0x8000000000000000" = some 0x8000000000000000 := by decide +kernel
  have dense : parseLiteral .u64 "0xabcd0123fffffedc" = some 0xabcd0123fffffedc := by decide +kernel
  have add : parseLiteral .u64 "4095u64" = some 4095 := by decide +kernel
  have sub : parseLiteral .u32 "0xfff000u32" = some 0xfff000 := by decide +kernel
  cases kind <;> first | rfl | (
    simp only [aarch64, evalAArch64, eval_immediate _ _ _ _ _ _ add, eval_immediate _ _ _ _ _ _ sub,
      eval_literal _ _ _ _ _ oneHalfword, eval_literal _ _ _ _ _ wordLiteral,
      eval_literal _ _ _ _ _ sparse, eval_literal _ _ _ _ _ dense]
    rfl)

/-- The x86 fixture is already within the shared typed scalar source grammar. -/
theorem x86_spelling {source : List UInt8} (matched : source = X86Scalar.fixtureSource) :
    ∃ text, ScalarSourceText.ModuleSpells X86Scalar.fixtureDeclarations text ∧
      source = ("freestanding;\n" ++ text).toUTF8.data.toList :=
  ⟨_, ScalarSourceText.renderModule_spells X86Scalar.fixtureDeclarations, matched⟩

def evalX86 (decl : ScalarSourceText.Declaration) (args : ScalarSource.Env decl.arity.val) : Option UInt64 :=
  (ScalarSource.eval args decl.body).toOption.map
    (fun value => (ScalarSource.encodeValue (ty := decl.result) value).toUInt64)

theorem x86_result (op : X86Scalar.Operation) (left right : UInt32) :
    evalX86 op.declaration #v[left, right] = X86Scalar.observeSource op left right := rfl

end Dewdrop.NativeSource
