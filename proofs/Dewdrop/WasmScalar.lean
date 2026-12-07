import Std

/-!
The i32 operand-stack fragment used by the scalar expression compiler. A list
of instructions describes a function's expression before its explicit return.
The supported result-valued `if` has no block parameters, so an arm starts
with an empty operand stack and must produce one i32 result.
-/

namespace Dewdrop.WasmScalar

inductive Instr where
  | localGet (index : Nat)
  | const (value : UInt32)
  | eq | ne | ltU | leU | gtU | geU | eqz
  | add | sub | mul | divU
  | select
  | unreachable
  | ifElse (yes no : List Instr)
  /-- A void `if` whose body calls a host import of type `i32 → i32` and
      then executes `unreachable`. The import itself may also trap. -/
  | guardTrap (reason : UInt32) (trapFunc : Nat)
  deriving Repr, BEq

inductive Result (α : Type) where
  | ok (value : α)
  | trap
  | invalid
  deriving Repr, DecidableEq

def Result.bind (result : Result α) (next : α → Result β) : Result β :=
  match result with
  | .ok value => next value
  | .trap => .trap
  | .invalid => .invalid

@[simp] theorem Result.bind_assoc (result : Result α) (first : α → Result β)
    (second : β → Result γ) :
    (result.bind first).bind second = result.bind (fun value => (first value).bind second) := by
  cases result <;> rfl

@[simp] theorem Result.bind_ok (value : α) (next : α → Result β) :
    (Result.ok value).bind next = next value := rfl

def boolWord (condition : Bool) : UInt32 := if condition then 1 else 0

def binary (f : UInt32 → UInt32 → Result UInt32) (stack : List UInt32) :
    Result (List UInt32) :=
  match stack with
  | right :: left :: rest => (f left right).bind (fun value => .ok (value :: rest))
  | _ => .invalid

def divWord (left right : UInt32) : Result UInt32 :=
  if right = 0 then .trap else .ok (left / right)

def singleResult (stack : List UInt32) : Result UInt32 :=
  match stack with
  | [value] => .ok value
  | _ => .invalid

mutual
  /-- Run the instruction list with the top of the operand stack first.
      For code in this fragment, failed dynamic checks trap. A missing local,
      absent operand, or incorrect result stack gives `invalid`. -/
  def eval (locals : List UInt32) (code : List Instr) (stack : List UInt32) :
      Result (List UInt32) :=
    match code with
    | [] => .ok stack
    | instr :: rest => (step locals instr stack).bind (eval locals rest)
  termination_by sizeOf code

  def step (locals : List UInt32) (instr : Instr) (stack : List UInt32) :
      Result (List UInt32) :=
    match instr with
    | .localGet index =>
      match locals[index]? with
      | some value => .ok (value :: stack)
      | none => .invalid
    | .const value => .ok (value :: stack)
    | .eq => binary (fun a b => .ok (boolWord (a == b))) stack
    | .ne => binary (fun a b => .ok (boolWord (a != b))) stack
    | .ltU => binary (fun a b => .ok (boolWord (decide (a < b)))) stack
    | .leU => binary (fun a b => .ok (boolWord (decide (a ≤ b)))) stack
    | .gtU => binary (fun a b => .ok (boolWord (decide (b < a)))) stack
    | .geU => binary (fun a b => .ok (boolWord (decide (b ≤ a)))) stack
    | .eqz =>
      match stack with
      | value :: rest => .ok (boolWord (value == 0) :: rest)
      | [] => .invalid
    | .add => binary (fun a b => .ok (a + b)) stack
    | .sub => binary (fun a b => .ok (a - b)) stack
    | .mul => binary (fun a b => .ok (a * b)) stack
    | .divU => binary divWord stack
    | .select =>
      match stack with
      | condition :: no :: yes :: rest => .ok ((if condition = 0 then no else yes) :: rest)
      | _ => .invalid
    | .unreachable => .trap
    | .ifElse yes no =>
      match stack with
      | condition :: rest =>
        let arm := if condition = 0 then eval locals no [] else eval locals yes []
        (arm.bind singleResult).bind (fun value => .ok (value :: rest))
      | [] => .invalid
    | .guardTrap _ _ =>
      match stack with
      | condition :: rest => if condition = 0 then .ok rest else .trap
      | [] => .invalid
  termination_by sizeOf instr
end

def run (locals : List UInt32) (code : List Instr) : Result UInt32 :=
  (eval locals code []).bind singleResult

theorem eval_append (locals : List UInt32) (code tail : List Instr) (stack : List UInt32) :
    eval locals (code ++ tail) stack = (eval locals code stack).bind (eval locals tail) := by
  induction code generalizing stack with
  | nil => simp [eval]
  | cons instr rest ih =>
    simp only [List.cons_append, eval, Result.bind_assoc]
    cases step locals instr stack <;> simp [Result.bind, ih]

theorem run_divU (locals : List UInt32) (left right : UInt32) :
    run locals [.const left, .const right, .divU] = divWord left right := by
  simp only [run, eval, step, binary, Result.bind_ok]
  cases divWord left right <;> simp [eval, Result.bind, singleResult]

theorem run_guardedDivU (locals : List UInt32) (left right reason : UInt32) (trapFunc : Nat) :
    run locals
      [.const right, .eqz, .guardTrap reason trapFunc, .const left, .const right, .divU] =
      divWord left right := by
  by_cases zero : right = 0 <;>
    simp [run, eval, step, binary, boolWord, divWord, zero, Result.bind, singleResult]

def encodeULEB (value : Nat) : List UInt8 :=
  if value < 128 then [UInt8.ofNat value]
  else UInt8.ofNat (value % 128 + 128) :: encodeULEB (value / 128)
termination_by value
decreasing_by exact Nat.div_lt_self (by omega) (by decide)

private def encodeSLEB (fuel : Nat) (value : Int) : List UInt8 :=
  match fuel with
  | 0 => []
  | fuel + 1 =>
    let low := (value % 128).toNat
    let high := value / 128
    if (high = 0 ∧ low < 64) ∨ (high = -1 ∧ 64 ≤ low) then [UInt8.ofNat low]
    else UInt8.ofNat (low + 128) :: encodeSLEB fuel high

def encodeI32 (value : UInt32) : List UInt8 :=
  encodeSLEB 5 value.toInt32.toInt

mutual
  def encode (code : List Instr) : List UInt8 :=
    match code with
    | [] => []
    | instr :: rest => encodeInstr instr ++ encode rest
  termination_by sizeOf code

  def encodeInstr (instr : Instr) : List UInt8 :=
    match instr with
    | .localGet index => 0x20 :: encodeULEB index
    | .const value => 0x41 :: encodeI32 value
    | .eqz => [0x45]
    | .eq => [0x46]
    | .ne => [0x47]
    | .ltU => [0x49]
    | .gtU => [0x4b]
    | .leU => [0x4d]
    | .geU => [0x4f]
    | .add => [0x6a]
    | .sub => [0x6b]
    | .mul => [0x6c]
    | .divU => [0x6e]
    | .select => [0x1b]
    | .unreachable => [0x00]
    | .ifElse yes no => [0x04, 0x7f] ++ encode yes ++ [0x05] ++ encode no ++ [0x0b]
    | .guardTrap reason trapFunc =>
      [0x04, 0x40, 0x41] ++ encodeI32 reason ++ [0x10] ++ encodeULEB trapFunc ++
        [0x1a, 0x00, 0x0b]
  termination_by sizeOf instr
end

/-- The body has zero declared local groups and finishes with `return; end`. -/
def encodeBody (code : List Instr) : List UInt8 :=
  [0x00] ++ encode code ++ [0x0f, 0x0b]

theorem encode_append (code tail : List Instr) :
    encode (code ++ tail) = encode code ++ encode tail := by
  induction code with
  | nil => simp [encode]
  | cons instr rest ih => simp [encode, ih, List.append_assoc]

private def parseULEB : Nat → List UInt8 → Option (Nat × List UInt8)
  | fuel + 1, byte :: rest =>
    let payload := byte.toNat % 128
    if byte < 128 then some (payload, rest)
    else do
      let (high, tail) ← parseULEB fuel rest
      return (payload + 128 * high, tail)
  | _, _ => none

private def parseSLEB : Nat → List UInt8 → Option (Int × List UInt8)
  | fuel + 1, byte :: rest =>
    let payload : Int := byte.toNat % 128
    if byte < 128 then some (if payload < 64 then payload else payload - 128, rest)
    else do
      let (high, tail) ← parseSLEB fuel rest
      return (payload + 128 * high, tail)
  | _, _ => none

private def parseIndex (bytes : List UInt8) : Option (Nat × List UInt8) := do
  let (value, rest) ← parseULEB 5 bytes
  if value < 2 ^ 32 then some (value, rest) else none

private def parseI32 (bytes : List UInt8) : Option (UInt32 × List UInt8) := do
  let (value, rest) ← parseSLEB 5 bytes
  if -(2 ^ 31 : Int) ≤ value ∧ value < (2 ^ 31 : Int) then
    some (Int32.ofInt value |>.toUInt32, rest)
  else none

private def takeByte (expected : UInt8) (bytes : List UInt8) : Option (List UInt8) :=
  match bytes with
  | byte :: rest => if byte = expected then some rest else none
  | [] => none

private def parseGuard (bytes : List UInt8) : Option (Instr × List UInt8) := do
  let afterConst ← takeByte 0x41 bytes
  let (reason, afterReason) ← parseI32 afterConst
  let afterCall ← takeByte 0x10 afterReason
  let (trapFunc, afterIndex) ← parseIndex afterCall
  let afterDrop ← takeByte 0x1a afterIndex
  let afterUnreachable ← takeByte 0x00 afterDrop
  let afterEnd ← takeByte 0x0b afterUnreachable
  return (.guardTrap reason trapFunc, afterEnd)

private def simpleOpcode (opcode : UInt8) : Option Instr :=
  match opcode.toNat with
  | 0x00 => some .unreachable
  | 0x1b => some .select
  | 0x45 => some .eqz
  | 0x46 => some .eq
  | 0x47 => some .ne
  | 0x49 => some .ltU
  | 0x4b => some .gtU
  | 0x4d => some .leU
  | 0x4f => some .geU
  | 0x6a => some .add
  | 0x6b => some .sub
  | 0x6c => some .mul
  | 0x6e => some .divU
  | _ => none

/-- Parse up to and consume a single expected delimiter. The byte count
    budgets recursion, including recursion through nested `if` arms. -/
private def parseCode : Nat → UInt8 → List UInt8 → Option (List Instr × List UInt8)
  | fuel + 1, delimiter, opcode :: rest =>
    if opcode = delimiter then some ([], rest)
    else do
      let parsed : Option (Instr × List UInt8) :=
        match opcode.toNat with
        | 0x04 =>
          match rest with
          | blockType :: afterType =>
            match blockType.toNat with
            | 0x7f => do
              let (yes, afterElse) ← parseCode fuel 0x05 afterType
              let (no, afterEnd) ← parseCode fuel 0x0b afterElse
              return (.ifElse yes no, afterEnd)
            | 0x40 => parseGuard afterType
            | _ => none
          | [] => none
        | 0x20 => do
          let (index, tail) ← parseIndex rest
          return (.localGet index, tail)
        | 0x41 => do
          let (value, tail) ← parseI32 rest
          return (.const value, tail)
        | _ => do
          let simple ← simpleOpcode opcode
          return (simple, rest)
      let (instr, afterInstr) ← parsed
      let (code, tail) ← parseCode fuel delimiter afterInstr
      return (instr :: code, tail)
  | _, _, _ => none

private def parseBody (body : List UInt8) : Option (List Instr) := do
  let afterLocals ← takeByte 0x00 body
  let (code, afterReturn) ← parseCode afterLocals.length 0x0f afterLocals
  let remaining ← takeByte 0x0b afterReturn
  if remaining.isEmpty then some code else none

/-- Decode a canonical body of this fragment, with no trailing bytes.
    Module signatures, imports, and local bounds are checked separately. -/
def decodeBody (body : List UInt8) : Option (List Instr) := do
  let code ← parseBody body
  if encodeBody code = body then some code else none

theorem decodeBody_sound {body : List UInt8} {code : List Instr}
    (decoded : decodeBody body = some code) : encodeBody code = body := by
  simp only [decodeBody, bind, Option.bind] at decoded
  cases h : parseBody body <;> simp [h] at decoded
  obtain ⟨h, rfl⟩ := decoded
  exact h

private structure StackShape where
  height : Nat
  unreachable : Bool := false

/-- An unreachable control frame has polymorphic operands below its explicit
    pushes. Extra explicit pushes still have to be consumed. -/
private def StackShape.apply (state : StackShape) (inputs outputs : Nat) :
    Option StackShape :=
  if inputs ≤ state.height || state.unreachable then
    some { state with height := state.height - inputs + outputs }
  else none

private def StackShape.hasResult (state : StackShape) : Bool :=
  state.height == 1 || (state.unreachable && state.height == 0)

mutual
  private def validateCode (arity : Nat) (trapImport : Option Nat) (code : List Instr)
      (state : StackShape) : Option StackShape :=
    match code with
    | [] => some state
    | instr :: rest => do
      let next ← validateInstr arity trapImport instr state
      validateCode arity trapImport rest next
  termination_by sizeOf code

  private def validateInstr (arity : Nat) (trapImport : Option Nat) (instr : Instr)
      (state : StackShape) : Option StackShape :=
    match instr with
    | .localGet index =>
      if index < arity then state.apply 0 1 else none
    | .const _ => state.apply 0 1
    | .add | .sub | .mul | .divU | .eq | .ne | .ltU | .leU | .gtU | .geU =>
      state.apply 2 1
    | .eqz => state.apply 1 1
    | .select => state.apply 3 1
    | .unreachable => some ⟨0, true⟩
    | .ifElse yes no => do
      let yesResult ← validateCode arity trapImport yes ⟨0, false⟩
      let noResult ← validateCode arity trapImport no ⟨0, false⟩
      if yesResult.hasResult && noResult.hasResult then state.apply 1 1 else none
    | .guardTrap _ trapFunc =>
      if trapImport == some trapFunc then state.apply 1 0 else none
  termination_by sizeOf instr
end

/-- Check operand use and the one-result discipline, assuming a module
    envelope with `arity` i32 parameters and the nominated `i32 → i32`
    trap import, if present. -/
def validate (arity : Nat) (trapImport : Option Nat) (code : List Instr) : Bool :=
  match validateCode arity trapImport code ⟨0, false⟩ with
  | some shape => shape.hasResult
  | none => false

private def StackShape.Accepts (shape : StackShape) : Result (List UInt32) → Prop
  | .ok stack => shape = ⟨stack.length, false⟩
  | .trap => True
  | .invalid => False

private theorem acceptsBinary (op : UInt32 → UInt32 → Result UInt32)
    (okOp : ∀ a b, op a b ≠ .invalid) (stack : List UInt32) (next : StackShape)
    (valid : (⟨stack.length, false⟩ : StackShape).apply 2 1 = some next) :
    next.Accepts (binary op stack) := by
  match stack with
  | [] | [_] => simp [StackShape.apply] at valid
  | b :: a :: rest =>
    simp [StackShape.apply] at valid; subst valid
    cases h : op a b with
    | ok _ | trap => simp [binary, h, Result.bind, StackShape.Accepts]
    | invalid => exact False.elim (okOp a b h)

private theorem acceptsArm (shape : StackShape) (result : Result (List UInt32))
    (stack : List UInt32) (valid : shape.hasResult = true) (exec : shape.Accepts result) :
    (⟨stack.length + 1, false⟩ : StackShape).Accepts
      ((result.bind singleResult).bind (fun value => .ok (value :: stack))) := by
  cases result with
  | ok output =>
    subst exec
    match output with
    | [_] => rfl
    | [] | _ :: _ :: _ => simp [StackShape.hasResult] at valid
  | trap => trivial
  | invalid => exact False.elim exec

mutual
  private theorem validateCode_sound (locals : List UInt32) (trapImport : Option Nat)
      (code : List Instr) (stack : List UInt32) (next : StackShape)
      (valid : validateCode locals.length trapImport code ⟨stack.length, false⟩ = some next) :
      next.Accepts (eval locals code stack) := by
    cases code with
    | nil =>
      simp only [validateCode, Option.some.injEq] at valid
      simpa [eval, StackShape.Accepts] using valid.symm
    | cons instr rest =>
      simp only [validateCode, bind, Option.bind] at valid
      split at valid
      · cases valid
      · rename_i mid hmid
        have exec := validateInstr_sound locals trapImport instr stack mid hmid
        rw [eval]
        cases hstep : step locals instr stack with
        | invalid => simp [hstep, StackShape.Accepts] at exec
        | trap => trivial
        | ok middle =>
          have : mid = ⟨middle.length, false⟩ := by simpa [hstep, StackShape.Accepts] using exec
          exact validateCode_sound locals trapImport rest middle next (this ▸ valid)
  termination_by sizeOf code

  private theorem validateInstr_sound (locals : List UInt32) (trapImport : Option Nat)
      (instr : Instr) (stack : List UInt32) (next : StackShape)
      (valid : validateInstr locals.length trapImport instr ⟨stack.length, false⟩ = some next) :
      next.Accepts (step locals instr stack) := by
    cases instr with
    | localGet index =>
      simp [validateInstr, StackShape.apply] at valid
      obtain ⟨bound, rfl⟩ := valid
      simp [step, List.getElem?_eq_getElem bound, StackShape.Accepts]
    | const _ =>
      simp [validateInstr, StackShape.apply] at valid; subst valid
      simp [step, StackShape.Accepts]
    | eq | ne | ltU | leU | gtU | geU | add | sub | mul =>
      rw [step]
      exact acceptsBinary _ (by simp) stack next (by simpa only [validateInstr] using valid)
    | divU =>
      rw [step]
      exact acceptsBinary divWord (by intro _ b; unfold divWord; split <;> simp) stack next
        (by simpa only [validateInstr] using valid)
    | eqz =>
      cases stack with
      | nil => simp [validateInstr, StackShape.apply] at valid
      | cons _ _ =>
        simp [validateInstr, StackShape.apply] at valid; subst valid
        simp [step, StackShape.Accepts]
    | select =>
      match stack with
      | [] | [_] | [_, _] => simp [validateInstr, StackShape.apply] at valid
      | _ :: _ :: _ :: _ =>
        simp [validateInstr, StackShape.apply] at valid; subst valid
        simp [step, StackShape.Accepts]
    | unreachable => rw [step]; trivial
    | ifElse yes no =>
      simp only [validateInstr, bind, Option.bind] at valid
      split at valid; · cases valid
      rename_i yesShape hy; dsimp only at valid
      split at valid; · cases valid
      rename_i noShape hn
      cases stack with
      | nil => simp [StackShape.apply] at valid
      | cons _ rest =>
        simp [StackShape.apply] at valid
        obtain ⟨⟨hyR, hnR⟩, rfl⟩ := valid
        simp only [step]; split
        · exact acceptsArm noShape _ rest hnR (validateCode_sound locals trapImport no [] noShape hn)
        · exact acceptsArm yesShape _ rest hyR (validateCode_sound locals trapImport yes [] yesShape hy)
    | guardTrap _ _ =>
      cases stack with
      | nil => simp [validateInstr, StackShape.apply] at valid
      | cons _ _ =>
        simp [validateInstr, StackShape.apply] at valid
        obtain ⟨_, rfl⟩ := valid
        simp only [step]; split <;> simp [StackShape.Accepts]
  termination_by sizeOf instr
end

theorem run_of_valid_ne_invalid (locals : List UInt32) (trapImport : Option Nat)
    (code : List Instr) (valid : validate locals.length trapImport code = true) :
    run locals code ≠ .invalid := by
  unfold validate at valid
  split at valid
  · rename_i shape checked
    have finished := acceptsArm shape (eval locals code []) [] valid
      (validateCode_sound locals trapImport code [] shape checked)
    intro failed
    rw [run] at failed; rw [failed] at finished
    exact finished
  · cases valid

/-- The number of explicit i32 operands after checking a code prefix with the
    supplied number of operands in scope. This count is exact if execution
    reaches the end of the prefix. -/
def stackHeightAfter (arity : Nat) (trapImport : Option Nat) (code : List Instr)
    (initialHeight : Nat) : Option Nat :=
  (validateCode arity trapImport code ⟨initialHeight, false⟩).map StackShape.height

theorem eval_of_stackHeightAfter (locals : List UInt32) (trapImport : Option Nat)
    (code : List Instr) (stack : List UInt32) (height : Nat)
    (checked : stackHeightAfter locals.length trapImport code stack.length = some height) :
    eval locals code stack = .trap ∨
      ∃ output, eval locals code stack = .ok output ∧ output.length = height := by
  simp only [stackHeightAfter, Option.map_eq_some_iff] at checked
  obtain ⟨shape, hshape, rfl⟩ := checked
  have sound := validateCode_sound locals trapImport code stack shape hshape
  cases h : eval locals code stack with
  | invalid => simp [h, StackShape.Accepts] at sound
  | trap => exact Or.inl rfl
  | ok output =>
    have : shape = ⟨output.length, false⟩ := by simpa [h, StackShape.Accepts] using sound
    exact Or.inr ⟨output, rfl, by simp [this]⟩

private theorem validateCode_append (arity : Nat) (trapImport : Option Nat)
    (code tail : List Instr) (initial : StackShape) :
    validateCode arity trapImport (code ++ tail) initial =
      (validateCode arity trapImport code initial).bind (validateCode arity trapImport tail) := by
  induction code generalizing initial with
  | nil => simp [validateCode]
  | cons instr rest ih =>
    simp only [List.cons_append, validateCode]
    cases validateInstr arity trapImport instr initial <;> simp [ih]

/-- Validation of a complete expression also checks every evaluation prefix. -/
theorem stackHeightAfter_of_valid_prefix (arity : Nat) (trapImport : Option Nat)
    (initial rest : List Instr) (valid : validate arity trapImport (initial ++ rest) = true) :
    ∃ height, stackHeightAfter arity trapImport initial 0 = some height := by
  unfold validate at valid
  rw [validateCode_append] at valid
  cases h : validateCode arity trapImport initial ⟨0, false⟩ with
  | none => simp [h] at valid
  | some shape => exact ⟨shape.height, by simp [stackHeightAfter, h]⟩

/-- Evaluate bytes after decoding and checking the scalar fragment. -/
def runBody (locals : List UInt32) (trapImport : Option Nat) (body : List UInt8) :
    Result UInt32 :=
  match decodeBody body with
  | some code => if validate locals.length trapImport code then run locals code else .invalid
  | none => .invalid

theorem runBody_of_valid_decode (locals : List UInt32) (trapImport : Option Nat)
    {body : List UInt8} {code : List Instr} (decoded : decodeBody body = some code)
    (valid : validate locals.length trapImport code = true) :
    runBody locals trapImport body = run locals code := by
  simp [runBody, decoded, valid]

theorem runBody_of_valid_decode_ne_invalid (locals : List UInt32) (trapImport : Option Nat)
    {body : List UInt8} {code : List Instr} (decoded : decodeBody body = some code)
    (valid : validate locals.length trapImport code = true) :
    runBody locals trapImport body ≠ .invalid := by
  rw [runBody_of_valid_decode locals trapImport decoded valid]
  exact run_of_valid_ne_invalid locals trapImport code valid

end Dewdrop.WasmScalar
