import Dewdrop.ScalarSource

/-!
The checker takes a candidate typed module and compares its canonical spelling
with every input byte. `ModuleSpells` describes the restricted Dew grammar
used by this checker. It accepts one exported declaration per line, with an LF
after every declaration. Grouping preserves the supplied expression tree.
-/

namespace Dewdrop.ScalarSourceText

open ScalarSource

private def keywords : List String :=
  ["pub", "opaque", "mut", "impl", "recursive", "enum", "match", "type", "is",
    "true", "false", "let", "var", "return", "if", "else", "while", "break", "continue",
    "for", "in", "const", "native", "record", "struct", "root", "fn", "extern", "export",
    "import", "callback", "ref", "null", "guard", "panic", "freestanding", "static", "unsafe",
    "test", "bench", "spawn", "join", "uninit", "zeroed"]

private def numericAndBoolTypes : List String :=
  ["u8", "i8", "u16", "i16", "i32", "u32", "i64", "u64", "f32", "f64", "bool",
    "v128", "i8x16", "u8x16", "i16x8", "u16x8", "i32x4", "u32x4", "i64x2", "u64x2", "f16x8",
    "f32x4", "f64x2", "u8x32", "i32x8", "u32x8", "u64x4", "f64x4"]

private def builtins : List String :=
  ["array", "array_get", "array_set", "array_push", "array_length", "array_ref", "ref_get", "ref_set",
    "append", "load", "borrow", "read", "length", "emit", "size", "align", "offset",
    "assert", "black_box", "depth", "share", "signed_less", "u32_pair", "u32_low", "u32_high",
    "code_alloc", "code_write_stub", "code_publish", "code_call", "code_unlease", "code_release",
    "simd_v128", "simd_u32x4", "simd_splat", "simd_extract", "simd_replace", "simd_add", "simd_sub",
    "simd_mul", "simd_div", "simd_sum", "simd_and", "simd_or", "simd_xor", "simd_andnot", "simd_cmpeq",
    "simd_lt", "simd_le", "simd_movemask", "simd_sqrt", "simd_shl", "simd_shr", "simd_rotl", "reinterpret",
    "simd_load_f64x4", "simd_load_u32x8", "simd_load_u64x4", "simd_load_u8x32", "simd_store_f64x4",
    "simd_store_u32x8", "simd_store_u64x4", "packed_get_u8", "packed_get_u32", "packed_get_u64",
    "packed_set_u8", "packed_set_u32", "packed_set_u64", "f32_sqrt", "f64_sqrt",
    "u32_from_u8", "u32_from_u16", "i32_from_i8", "i32_from_i16", "u64_from_u8", "u64_from_u16",
    "u64_from_u32", "i64_from_i8", "i64_from_i16", "i64_from_i32", "usize_from_u8", "usize_from_u16",
    "usize_from_u32", "isize_from_i8", "isize_from_i16", "isize_from_i32", "u64_from_usize",
    "i64_from_isize", "usize_from_u64", "isize_from_i64", "u32_from_usize", "i32_from_isize",
    "u8_from_u32", "u8_from_usize", "i8_from_i32", "u16_from_u32", "u16_from_usize", "i16_from_i32",
    "usize_from_isize", "isize_from_usize", "usize_from_u64_trunc", "isize_from_i64_trunc",
    "u32_from_usize_trunc", "i32_from_isize_trunc", "u8_from_u32_trunc", "u8_from_u64_trunc",
    "u8_from_usize_trunc", "i8_from_i32_trunc", "u16_from_u32_trunc", "u16_from_usize_trunc",
    "i16_from_i32_trunc", "usize_from_isize_bits", "isize_from_usize_bits",
    "sizeof", "alignof", "strideof", "paddingof", "offsetof", "field_alignof", "target_pointer_width",
    "target_is_little_endian", "raw_read", "raw_write", "raw_read_unaligned", "raw_write_unaligned",
    "raw_read_volatile", "raw_write_volatile", "raw_mem_copy", "raw_mem_move", "raw_mem_set", "addr_of",
    "addr_of_mut", "fn_ptr_addr", "fn_ptr_from_addr", "atomic_load", "atomic_store", "atomic_xchg",
    "atomic_fetch_add", "atomic_fetch_sub", "atomic_fetch_and", "atomic_fetch_or", "atomic_fetch_xor",
    "atomic_cas", "compiler_fence", "memory_fence", "cpu_pause", "cpu_halt", "irq_disable", "irq_enable",
    "port_in8", "port_in16", "port_in32", "port_out8", "port_out16", "port_out32", "read_cr2", "read_cr3",
    "write_cr3", "invlpg", "rdmsr", "wrmsr"]

/-- The ASCII identifier syntax and the reserved words, types, and intrinsics
    of the Dew language profile (`docs/dew-syntax.md` §§1.3, 3.1, 8, 14).
    Keywords and operation names are case-sensitive. -/
def isExportIdentifier (name : String) : Bool :=
  match name.toList with
  | [] => false
  | first :: rest =>
    let lowerInitial := String.ofList (first.toLower :: rest)
    (first.isAlpha || first == '_') && rest.all (fun character => character.isAlphanum || character == '_') &&
      !(keywords.contains name || numericAndBoolTypes.contains lowerInitial ||
        ["Unit", "Array", "Ref", "USize", "ISize", "usize", "isize"].contains name || builtins.contains name)

inductive ExportName where
  | quotient
  | unsignedLt
  | divide
  | numbered (number : Nat)
  | named (name : String) (valid : isExportIdentifier name = true)
  deriving DecidableEq

def ExportName.spelling : ExportName → String
  | .quotient => "quotient"
  | .unsignedLt => "unsigned_lt"
  | .divide => "divide"
  | .numbered number => "proof_export" ++ toString number
  | .named name _ => name

def parameterName : Nat → String
  | 0 => "n"
  | 1 => "d"
  | number + 2 => "proof_arg" ++ toString number

def parameterList (arity : Nat) : String :=
  String.intercalate ", " ((List.range arity).map fun index => parameterName index ++ ": U32")

def typeName : Ty → String
  | .u32 => "U32"
  | .bool => "Bool"

def arithmeticSymbol : Arithmetic → String
  | .add => "+"
  | .sub => "-"
  | .mul => "*"

def comparisonSymbol : Comparison → String
  | .eq => "=="
  | .ne => "!="
  | .lt => "<"
  | .le => "<="
  | .gt => ">"
  | .ge => ">="

/-- Operands of an infix expression are grouped if they are compound. A nested
    conditional in condition position is also grouped. -/
inductive Position where
  | expression
  | condition
  | operand
  deriving DecidableEq

private def infixText (position : Position) (left operator right : String) : String :=
  let text := left ++ " " ++ operator ++ " " ++ right
  if position = .operand then "(" ++ text ++ ")" else text

private def conditionalText (position : Position) (condition yes no : String) : String :=
  let text := "if " ++ condition ++ " { " ++ yes ++ " } else { " ++ no ++ " }"
  if position = .expression then text else "(" ++ text ++ ")"

def renderExpr (position : Position) : {ty : Ty} → Expr arity ty → String
  | _, .arg index => parameterName index.val
  | _, .literal value => toString value.toNat ++ "u32"
  | _, .truth value => if value then "true" else "false"
  | _, .binary op left right =>
    infixText position (renderExpr .operand left) (arithmeticSymbol op) (renderExpr .operand right)
  | _, .divide left right =>
    infixText position (renderExpr .operand left) "/" (renderExpr .operand right)
  | _, .compare op left right =>
    infixText position (renderExpr .operand left) (comparisonSymbol op) (renderExpr .operand right)
  | _, .ite condition yes no =>
    conditionalText position (renderExpr .condition condition)
      (renderExpr .expression yes) (renderExpr .expression no)

/-- The expression grammar relates each typing derivation to its concrete
    spelling. Infix operands are `U32`, conditions are `Bool`, and conditional
    alternatives have the same type. Parameter occurrences resolve by index
    in the canonical parameter list. -/
inductive ExprSpells (arity : Nat) : Position → {ty : Ty} → Expr arity ty → String → Prop where
  | argument (index : Fin arity) : ExprSpells arity position (.arg index) (parameterName index.val)
  | literal (value : UInt32) : ExprSpells arity position (.literal value) (toString value.toNat ++ "u32")
  | trueLiteral : ExprSpells arity position (.truth true) "true"
  | falseLiteral : ExprSpells arity position (.truth false) "false"
  | arithmetic (op : Arithmetic) :
    ExprSpells arity .operand left leftText → ExprSpells arity .operand right rightText →
    ExprSpells arity position (.binary op left right)
      (infixText position leftText (arithmeticSymbol op) rightText)
  | division :
    ExprSpells arity .operand left leftText → ExprSpells arity .operand right rightText →
    ExprSpells arity position (.divide left right) (infixText position leftText "/" rightText)
  | comparison (op : Comparison) :
    ExprSpells arity .operand left leftText → ExprSpells arity .operand right rightText →
    ExprSpells arity position (.compare op left right)
      (infixText position leftText (comparisonSymbol op) rightText)
  | conditional :
    ExprSpells arity .condition condition conditionText →
    ExprSpells arity .expression yes yesText → ExprSpells arity .expression no noText →
    ExprSpells arity position (.ite condition yes no)
      (conditionalText position conditionText yesText noText)

theorem renderExpr_spells (position : Position) (expression : Expr arity ty) :
    ExprSpells arity position expression (renderExpr position expression) := by
  induction expression generalizing position with
  | arg index => exact .argument index
  | literal value => exact .literal value
  | truth value => cases value <;> constructor
  | binary op _ _ left right => exact .arithmetic op (left _) (right _)
  | divide _ _ left right => exact .division (left _) (right _)
  | compare op _ _ left right => exact .comparison op (left _) (right _)
  | ite _ _ _ condition yes no => exact .conditional (condition _) (yes _) (no _)

theorem ExprSpells.spelling (derivation : ExprSpells arity position expression text) :
    text = renderExpr position expression := by
  induction derivation <;> simp [renderExpr, *]

structure Declaration where
  name : ExportName
  arity : Fin 33
  result : Ty
  body : Expr arity.val result

private def declarationText (name : ExportName) (arity : Nat) (result : Ty) (body : String) : String :=
  "export fn " ++ name.spelling ++ "(" ++ parameterList arity ++ ") -> " ++
    typeName result ++ " { " ++ body ++ " }\n"

def renderDeclaration (declaration : Declaration) : String :=
  declarationText declaration.name declaration.arity.val declaration.result
    (renderExpr .expression declaration.body)

def renderModule : List Declaration → String
  | [] => ""
  | declaration :: rest => renderDeclaration declaration ++ renderModule rest

inductive ModuleSpells : List Declaration → String → Prop where
  | empty : ModuleSpells [] ""
  | declaration (declaration : Declaration) :
    ExprSpells declaration.arity.val .expression declaration.body body →
    ModuleSpells rest tail →
    ModuleSpells (declaration :: rest)
      (declarationText declaration.name declaration.arity.val declaration.result body ++ tail)

theorem renderModule_spells (declarations : List Declaration) :
    ModuleSpells declarations (renderModule declarations) := by
  induction declarations with
  | nil => exact .empty
  | cons declaration _ rest => exact .declaration declaration (renderExpr_spells _ _) rest

theorem ModuleSpells.spelling (derivation : ModuleSpells declarations text) :
    text = renderModule declarations := by
  induction derivation with
  | empty => rfl
  | declaration declaration body _ rest =>
    simp only [renderModule, renderDeclaration, body.spelling, rest]

def exportNames (declarations : List Declaration) : List String :=
  declarations.map fun declaration => declaration.name.spelling

/-- Recognize a candidate typed module against the entire source file. Comparing
    byte arrays also excludes trailing text and alternate line endings. -/
def sourceMatches (source : ByteArray) (declarations : List Declaration) : Bool :=
  decide (source.data = (renderModule declarations).toUTF8.data) &&
    decide (exportNames declarations).Nodup

theorem sourceMatches_iff (source : ByteArray) (declarations : List Declaration) :
    sourceMatches source declarations = true ↔
      ∃ text, ModuleSpells declarations text ∧ text.toUTF8 = source ∧
        (exportNames declarations).Nodup := by
  simp only [sourceMatches, Bool.and_eq_true, decide_eq_true_eq]
  constructor
  · intro ⟨bytes, names⟩
    refine ⟨renderModule declarations, renderModule_spells declarations, ?_, names⟩
    cases source
    generalize (renderModule declarations).toUTF8 = rendered at bytes ⊢
    cases rendered
    exact congrArg ByteArray.mk bytes.symm
  · intro ⟨text, grammar, bytes, names⟩
    refine ⟨?_, names⟩
    rw [← grammar.spelling, bytes]

theorem sourceMatches_sound (source : ByteArray) (declarations : List Declaration)
    (accepted : sourceMatches source declarations = true) :
    ∃ text, ModuleSpells declarations text ∧ text.toUTF8 = source ∧
      (exportNames declarations).Nodup :=
  (sourceMatches_iff source declarations).mp accepted

end Dewdrop.ScalarSourceText
