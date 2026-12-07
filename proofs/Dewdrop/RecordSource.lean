import Dewdrop.ScalarSourceText

namespace Dewdrop.RecordSource

/-!
A canonical checked Dew fragment with one nominal record type, up to 32 U32
fields, fresh local constructors, immutable scalar bindings, field projection
and update, and a scalar return. Arithmetic is total and wrapping. Each
constructor creates a separate local record. Its expressions are evaluated
in written order against the pre-construction store, then installed at their
declared field positions. Assignment reads the pre-update store. Runtime
allocation and storage bounds belong to the artifact semantics.
-/

open ScalarSourceText

structure Field where
  name : String
  mutable : Bool

structure Schema where
  name : String
  fields : List Field

/-- Indices for a local binding start with the most recently introduced one.
Field indices always refer to their positions in the declaration. -/
inductive Expr (arity fields scalars records : Nat) where
  | arg (index : Fin arity)
  | literal (value : UInt32)
  | bound (index : Fin scalars)
  | project (record : Fin records) (field : Fin fields)
  | binary (op : ScalarSource.Arithmetic) (left right : Expr arity fields scalars records)

inductive Body (arity fields : Nat) : Nat → Nat → Type where
  | ret (value : Expr arity fields scalars records) : Body arity fields scalars records
  | bind (name : String) (value : Expr arity fields scalars records)
      (rest : Body arity fields (scalars + 1) records) : Body arity fields scalars records
  | construct (name : String) (mutable : Bool)
      (initializers : List (Fin fields × Expr arity fields scalars records))
      (rest : Body arity fields scalars (records + 1)) : Body arity fields scalars records
  | assign (record : Fin records) (field : Fin fields)
      (value : Expr arity fields scalars records)
      (rest : Body arity fields scalars records) : Body arity fields scalars records

structure Function (schema : Schema) where
  name : ExportName
  arity : Fin 33
  body : Body arity.val schema.fields.length 0 0

structure Module where
  schema : Schema
  functions : List (Function schema)

private def push (value : α) (previous : Fin n → α) : Fin (n + 1) → α :=
  Fin.cases value previous

private def replace (previous : Fin n → α) (position : Fin n) (value : α) : Fin n → α :=
  fun index => if index = position then value else previous index

private def renderExpr (schema : Schema) (scalars : Fin locals → String) (records : Fin objects → String)
    (nested : Bool) : Expr arity schema.fields.length locals objects → String
  | .arg index => parameterName index.val
  | .literal value => toString value.toNat ++ "u32"
  | .bound index => scalars index
  | .project record field => records record ++ "." ++ schema.fields[field.val].name
  | .binary op left right =>
    let text := renderExpr schema scalars records true left ++ " " ++ arithmeticSymbol op ++ " " ++
      renderExpr schema scalars records true right
    if nested then "(" ++ text ++ ")" else text

private def renderBody (schema : Schema) :
    Body arity schema.fields.length locals objects →
    (Fin locals → String) → (Fin objects → String) → String
  | .ret value, scalars, records =>
    "    " ++ renderExpr schema scalars records false value ++ "\n"
  | .bind name value rest, scalars, records =>
    "    let " ++ name ++ " = " ++ renderExpr schema scalars records false value ++ ";\n" ++
      renderBody schema rest (push name scalars) records
  | .construct name mutable initializers rest, scalars, records =>
    let entries := initializers.map fun (field, value) =>
      schema.fields[field.val].name ++ ": " ++ renderExpr schema scalars records false value ++ "; "
    "    " ++ (if mutable then "var " else "let ") ++ name ++ " = " ++ schema.name ++
      "::{ " ++ String.join entries ++ "};\n" ++ renderBody schema rest scalars (push name records)
  | .assign record field value rest, scalars, records =>
    "    " ++ records record ++ "." ++ schema.fields[field.val].name ++ " = " ++
      renderExpr schema scalars records false value ++ ";\n" ++ renderBody schema rest scalars records

def renderSchema (schema : Schema) : String :=
  "struct " ++ schema.name ++ " {\n" ++
    String.join (schema.fields.map fun field =>
      "    " ++ (if field.mutable then "mut " else "") ++ field.name ++ ": U32;\n") ++ "}\n"

def renderFunction (function : Function schema) : String :=
  "export fn " ++ function.name.spelling ++ "(" ++ parameterList function.arity.val ++ ") -> U32 {\n" ++
    renderBody schema function.body Fin.elim0 Fin.elim0 ++ "}\n"

def renderModule (program : Module) : String :=
  renderSchema program.schema ++ String.join (program.functions.map renderFunction)

private def validSchema (schema : Schema) : Bool :=
  isExportIdentifier schema.name &&
    (schema.name.toList.head?.map Char.isUpper).getD false &&
    !schema.fields.isEmpty && decide (schema.fields.length ≤ 32) &&
    schema.fields.all (fun field => isExportIdentifier field.name) &&
    decide ((schema.fields.map Field.name).Nodup)

private def newBinding (name : String) (used : List String) : Bool :=
  isExportIdentifier name && !used.contains name

def complete (entries : List (Fin fields × α)) : Bool :=
  (List.finRange fields).all fun field => (entries.map Prod.fst).count field == 1

theorem complete_exactly_once {entries : List (Fin fields × α)} (accepted : complete entries = true)
    (field : Fin fields) : (entries.map Prod.fst).count field = 1 := by
  exact beq_iff_eq.mp (List.all_eq_true.mp accepted field (List.mem_finRange field))

private def validBody (schema : Schema) :
    Body arity schema.fields.length locals objects → List String → (Fin objects → Bool) → Bool
  | .ret _, _, _ => true
  | .bind name _ rest, used, mutable =>
    newBinding name used && validBody schema rest (name :: used) mutable
  | .construct name writable initializers rest, used, mutable =>
    newBinding name used && complete initializers &&
      validBody schema rest (name :: used) (push writable mutable)
  | .assign object field _ rest, used, mutable =>
    mutable object && schema.fields[field.val].mutable && validBody schema rest used mutable

def wellFormed (program : Module) : Bool :=
  validSchema program.schema &&
    decide ((program.functions.map fun function => function.name.spelling).Nodup) &&
    program.functions.all fun function =>
      function.name.spelling != program.schema.name &&
      validBody program.schema function.body ((List.range function.arity.val).map parameterName) Fin.elim0

/-- A source spelling witness carries the checked scoping and mutation rules
in addition to its exact bytes. Finite indices enforce scope and field type. -/
structure ModuleSpells (program : Module) (text : String) : Prop where
  spelling : text = renderModule program
  wellFormed : RecordSource.wellFormed program = true

def checkModule (source : List UInt8) (program : Module) : Bool :=
  wellFormed program && decide (source = (renderModule program).toUTF8.data.toList)

theorem checked_schema_length {source : List UInt8} {program : Module}
    (checked : checkModule source program = true) : program.schema.fields.length ≤ 32 := by
  have wf := (Bool.and_eq_true_iff.mp checked).1
  simp only [wellFormed, validSchema, Bool.and_eq_true, decide_eq_true_eq] at wf
  exact wf.1.1.1.1.2

theorem checkModule_sound {source : List UInt8} {program : Module}
    (accepted : checkModule source program = true) :
    ∃ text, ModuleSpells program text ∧ source = text.toUTF8.data.toList := by
  simp only [checkModule, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact ⟨renderModule program, ⟨rfl, accepted.1⟩, accepted.2⟩

private structure Store (α : Type) (fields scalars records : Nat) where
  scalar : Fin scalars → α
  record : Fin records → Fin fields → α

private def Store.empty : Store α fields 0 0 := ⟨Fin.elim0, Fin.elim0⟩

private structure Algebra (arity : Nat) (α : Type) where
  argument : Fin arity → α
  literal : UInt32 → α
  binary : ScalarSource.Arithmetic → α → α → α

private def interpretExpr (ops : Algebra arity α) (store : Store α fields locals objects) :
    Expr arity fields locals objects → α
  | .arg index => ops.argument index
  | .literal value => ops.literal value
  | .bound index => store.scalar index
  | .project record field => store.record record field
  | .binary op left right =>
    let left := interpretExpr ops store left
    let right := interpretExpr ops store right
    ops.binary op left right

private def install (initial : Fin fields → α) (members : List (Fin fields × α)) :
    Fin fields → α :=
  members.foldl (fun slots (field, value) => replace slots field value) initial

private def interpretBody (ops : Algebra arity α) :
    Body arity fields locals objects → Store α fields locals objects → α
  | .ret value, store => interpretExpr ops store value
  | .bind _ value rest, store =>
    let value := interpretExpr ops store value
    interpretBody ops rest ⟨push value store.scalar, store.record⟩
  | .construct _ _ initializers rest, store =>
    let values := initializers.map fun (field, value) => (field, interpretExpr ops store value)
    let record := install (fun _ => ops.literal 0) values
    interpretBody ops rest ⟨store.scalar, push record store.record⟩
  | .assign record field value rest, store =>
    let value := interpretExpr ops store value
    let updated := replace (store.record record) field value
    interpretBody ops rest ⟨store.scalar, replace store.record record updated⟩

private structure Algebra.Related (rel : α → β → Prop)
    (left : Algebra arity α) (right : Algebra arity β) : Prop where
  argument : ∀ index, rel (left.argument index) (right.argument index)
  literal : ∀ value, rel (left.literal value) (right.literal value)
  binary : ∀ op {l l' r r'}, rel l l' → rel r r' → rel (left.binary op l r) (right.binary op l' r')

private structure Store.Related (rel : α → β → Prop)
    (left : Store α fields locals objects) (right : Store β fields locals objects) : Prop where
  scalar : ∀ index, rel (left.scalar index) (right.scalar index)
  record : ∀ record field, rel (left.record record field) (right.record record field)

private theorem push_related {rel : α → β → Prop} {x : α} {y : β}
    {left : Fin n → α} {right : Fin n → β}
    (first : rel x y) (previous : ∀ i, rel (left i) (right i)) :
    ∀ i, rel (push x left i) (push y right i) := by
  intro i
  refine Fin.cases ?_ (fun j => ?_) i
  · simpa [push] using first
  · simpa [push] using previous j

private theorem replace_related {rel : α → β → Prop} {x : α} {y : β}
    {left : Fin n → α} {right : Fin n → β} (index : Fin n)
    (changed : rel x y) (previous : ∀ i, rel (left i) (right i)) :
    ∀ i, rel (replace left index x i) (replace right index y i) := by
  intro i
  by_cases equal : i = index
  · simpa [replace, equal] using changed
  · simpa [replace, equal] using previous i

private theorem interpretExpr_related {rel : α → β → Prop}
    {ops : Algebra arity α} {ops' : Algebra arity β} (operations : ops.Related rel ops')
    {store : Store α fields locals objects} {store' : Store β fields locals objects}
    (stores : store.Related rel store') (expr : Expr arity fields locals objects) :
    rel (interpretExpr ops store expr) (interpretExpr ops' store' expr) := by
  induction expr with
  | arg index => exact operations.argument index
  | literal value => exact operations.literal value
  | bound index => exact stores.scalar index
  | project object field => exact stores.record object field
  | binary op _ _ lhs rhs => exact operations.binary op lhs rhs

private theorem install_related {rel : α → β → Prop}
    {ops : Algebra arity α} {ops' : Algebra arity β} (operations : ops.Related rel ops')
    {store : Store α fields locals objects} {store' : Store β fields locals objects}
    (stores : store.Related rel store') (entries : List (Fin fields × Expr arity fields locals objects))
    (left : Fin fields → α) (right : Fin fields → β) (related : ∀ i, rel (left i) (right i)) :
    ∀ i, rel
      (install left (entries.map fun (field, value) => (field, interpretExpr ops store value)) i)
      (install right (entries.map fun (field, value) => (field, interpretExpr ops' store' value)) i) := by
  induction entries generalizing left right with
  | nil => exact related
  | cons entry tail ih =>
    obtain ⟨field, value⟩ := entry
    exact ih _ _ (replace_related field (interpretExpr_related operations stores value) related)

private theorem interpretBody_related {rel : α → β → Prop}
    {ops : Algebra arity α} {ops' : Algebra arity β} (operations : ops.Related rel ops')
    (body : Body arity fields locals objects)
    (store : Store α fields locals objects) (store' : Store β fields locals objects)
    (stores : store.Related rel store') :
    rel (interpretBody ops body store) (interpretBody ops' body store') := by
  induction body with
  | ret value => exact interpretExpr_related operations stores value
  | bind _ value _ ih =>
    exact ih _ _ ⟨push_related (interpretExpr_related operations stores value) stores.scalar,
      stores.record⟩
  | construct _ _ entries _ ih =>
    have initialized := install_related operations stores entries _ _ (fun _ => operations.literal 0)
    exact ih _ _ ⟨stores.scalar, push_related (rel := fun (r : Fin fields → α) (r' : Fin fields → β) =>
      ∀ i, rel (r i) (r' i))
      initialized stores.record⟩
  | assign record field value _ ih =>
    have updated := replace_related field (interpretExpr_related operations stores value) (stores.record record)
    exact ih _ _ ⟨stores.scalar, replace_related (rel := fun (r : Fin fields → α) (r' : Fin fields → β) =>
      ∀ i, rel (r i) (r' i))
      record updated stores.record⟩

private def concrete (args : ScalarSource.Env arity) : Algebra arity UInt32 :=
  ⟨fun index => args[index.val], id, ScalarSource.Arithmetic.eval⟩

private def symbolic (arity : Nat) : Algebra arity (ScalarSource.Expr arity .u32) :=
  ⟨ScalarSource.Expr.arg, ScalarSource.Expr.literal, ScalarSource.Expr.binary⟩

def eval (function : Function schema) (args : ScalarSource.Env function.arity.val) : UInt32 :=
  interpretBody (concrete args) function.body Store.empty

/-- Scalarize every object into its symbolic fields, keeping a source binding
as an immutable expression for the value at the time it was evaluated. -/
def lowerExpr (function : Function schema) : ScalarSource.Expr function.arity.val .u32 :=
  interpretBody (symbolic function.arity.val) function.body Store.empty

def lower (function : Function schema) : Declaration :=
  ⟨function.name, function.arity, .u32, lowerExpr function⟩

theorem lowerExpr_sound (function : Function schema) (args : ScalarSource.Env function.arity.val) :
    ScalarSource.eval args (lowerExpr function) = .ok (eval function args) := by
  let relates (expression : ScalarSource.Expr function.arity.val .u32) (value : UInt32) : Prop :=
    ScalarSource.eval args expression = .ok value
  have operations : (symbolic function.arity.val).Related relates (concrete args) := by
    constructor
    · intro index
      rfl
    · intro value
      rfl
    · intro op left leftValue right rightValue lhs rhs
      change ScalarSource.eval args (.binary op left right) = .ok (op.eval leftValue rightValue)
      change ScalarSource.eval args left = .ok leftValue at lhs
      change ScalarSource.eval args right = .ok rightValue at rhs
      rw [ScalarSource.eval, lhs, rhs] <;> rfl
  have empty : (Store.empty (fields := schema.fields.length)).Related relates Store.empty :=
    ⟨fun index => Fin.elim0 index, fun record => Fin.elim0 record⟩
  exact interpretBody_related operations function.body Store.empty Store.empty empty

theorem lower_sound (function : Function schema) (args : ScalarSource.Env function.arity.val) :
    ScalarSource.eval args (lower function).body = .ok (eval function args) :=
  lowerExpr_sound function args

end Dewdrop.RecordSource
