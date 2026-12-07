import Dewdrop.ScalarParse
import Dewdrop.X86Scalar

namespace Dewdrop.X86Translation

open X86Scalar

/-!
Translation validation for straight-line x86-64 SysV integer leaves. Arguments
are the low words of the six integer argument registers. Results are observed as
a full zero-extended U32 or Bool in RAX. The checker decodes the whole symbol,
including its RET and padding, and permits writes only to caller-saved registers.

Symbolic machine values are immutable terms. Moving a register shares its term,
and an arithmetic instruction links the two existing input terms. Byte writes
retain a link to the rest of the old register. Matching the result against a
source term only visits the structure demanded by that source term.
-/

def argumentRegister : Nat → Reg
  | 0 => 7
  | 1 => 6
  | 2 => 2
  | 3 => 1
  | 4 => 8
  | _ => 9

private def flagWord (flag : Bool) : UInt32 :=
  if flag then 1 else 0

private inductive Op where
  | add | sub | mul | below | addCarry | mulCarry | replaceByte
  deriving DecidableEq

private def Op.eval : Op → UInt32 → UInt32 → UInt32
  | .add, left, right => left + right
  | .sub, left, right => left - right
  | .mul, left, right => left * right
  | .below, left, right => flagWord (left < right)
  | .addCarry, left, right => flagWord (left + right < left)
  | .mulCarry, left, right =>
    flagWord (left.toInt32.toInt64 * right.toInt32.toInt64 != (left * right).toInt32.toInt64)
  | .replaceByte, left, right => (left &&& 0xffffff00) ||| right.toUInt8.toUInt32

private inductive Term where
  | input (reg : Reg)
  | literal (value : UInt32)
  | carry
  | binary (op : Op) (left right : Term)
  | truncateByte (value : Term)
  deriving DecidableEq

private def Term.eval (initial : State) : Term → UInt32
  | .input reg => (initial.regs reg).toUInt32
  | .literal value => value
  | .carry => flagWord initial.carry
  | .binary op left right => op.eval (left.eval initial) (right.eval initial)
  | .truncateByte value => (value.eval initial).toUInt8.toUInt32

private inductive Flag where
  | incoming
  | below (left right : Term)
  | addCarry (left right : Term)
  | mulCarry (left right : Term)

private def Flag.word : Flag → Term
  | .incoming => .carry
  | .below left right => .binary .below left right
  | .addCarry left right => .binary .addCarry left right
  | .mulCarry left right => .binary .mulCarry left right

private def Flag.eval (initial : State) : Flag → Bool
  | .incoming => initial.carry
  | .below left right => left.eval initial < right.eval initial
  | .addCarry left right => left.eval initial + right.eval initial < left.eval initial
  | .mulCarry left right =>
    let left := left.eval initial
    let right := right.eval initial
    left.toInt32.toInt64 * right.toInt32.toInt64 != (left * right).toInt32.toInt64

private theorem Flag.word_eval (flag : Flag) (initial : State) :
    flag.word.eval initial = flagWord (flag.eval initial) := by
  cases flag <;> rfl

private inductive Register where
  | incoming (reg : Reg)
  | zeroExtended (word : Term)
  | setByte (old : Register) (flag : Flag)

private def Register.eval (initial : State) : Register → UInt64
  | .incoming reg => initial.regs reg
  | .zeroExtended word => (word.eval initial).toUInt64
  | .setByte old flag =>
    (old.eval initial &&& 0xffffffffffffff00) ||| (flag.word.eval initial).toUInt64

private def Register.word : Register → Term
  | .incoming reg => .input reg
  | .zeroExtended word => word
  | .setByte old flag => .binary .replaceByte old.word flag.word

private def Register.byte : Register → Term
  | .setByte _ flag => flag.word
  | reg => .truncateByte reg.word

private theorem Register.word_eval (reg : Register) (initial : State) :
    reg.word.eval initial = (reg.eval initial).toUInt32 := by
  induction reg with
  | incoming | zeroExtended => simp [Register.word, Register.eval, Term.eval]
  | setByte old flag ih =>
    have mask : (0xffffffffffffff00 : UInt64).toUInt32 = 0xffffff00 := by decide
    simp only [Register.word, Register.eval, Term.eval, Op.eval, ih, Flag.word_eval,
      UInt64.toUInt32_or, UInt64.toUInt32_and, UInt32.toUInt32_toUInt64, mask]
    cases flag.eval initial <;> rfl

private theorem Register.byte_eval (reg : Register) (initial : State) :
    reg.byte.eval initial = (reg.eval initial).toUInt8.toUInt32 := by
  cases reg with
  | incoming | zeroExtended => simp [Register.byte, Term.eval, Register.word_eval]
  | setByte old flag =>
    have mask : (0xffffffffffffff00 : UInt64).toUInt8 = 0 := by decide
    simp only [Register.byte, Register.eval, Flag.word_eval, UInt64.toUInt8_or, UInt64.toUInt8_and,
      mask, UInt8.and_zero, UInt8.zero_or, UInt32.toUInt8_toUInt64]
    cases flag.eval initial <;> rfl

private structure Symbolic where
  regs : Reg → Register
  carry : Flag

private def Symbolic.initial : Symbolic := ⟨Register.incoming, .incoming⟩

private def Symbolic.interpret (state : Symbolic) (initial : State) : State :=
  ⟨fun reg => (state.regs reg).eval initial, state.carry.eval initial⟩

private def Symbolic.write (state : Symbolic) (dst : Reg) (value : Register) : Symbolic :=
  { state with regs := fun reg => if reg = dst then value else state.regs reg }

private def Symbolic.step (state : Symbolic) : Instr → Symbolic
  | .mov64 dst src => state.write dst (state.regs src)
  | .mov32 dst src => state.write dst (.zeroExtended (state.regs src).word)
  | .add32 dst src =>
    let left := (state.regs dst).word
    let right := (state.regs src).word
    { state with carry := .addCarry left right }.write dst (.zeroExtended (.binary .add left right))
  | .sub32 dst src =>
    let left := (state.regs dst).word
    let right := (state.regs src).word
    { state with carry := .below left right }.write dst (.zeroExtended (.binary .sub left right))
  | .imul32 dst src =>
    let left := (state.regs dst).word
    let right := (state.regs src).word
    { state with carry := .mulCarry left right }.write dst (.zeroExtended (.binary .mul left right))
  | .cmp32 left right =>
    { state with carry := .below (state.regs left).word (state.regs right).word }
  | .setBelow dst => state.write dst (.setByte (state.regs dst) state.carry)
  | .movzx32 dst src => state.write dst (.zeroExtended (state.regs src).byte)

private def writeMachine (state : State) (dst : Reg) (value : UInt64) : State :=
  { state with regs := fun reg => if reg = dst then value else state.regs reg }

private theorem Symbolic.interpret_write (state : Symbolic) (initial : State) (dst : Reg)
    (value : Register) :
    (state.write dst value).interpret initial = writeMachine (state.interpret initial) dst (value.eval initial) := by
  unfold Symbolic.write Symbolic.interpret writeMachine
  congr
  funext reg
  by_cases eq : reg = dst <;> simp [eq]

private theorem Symbolic.interpret_carry (state : Symbolic) (initial : State) (flag : Flag) :
    ({ state with carry := flag } : Symbolic).interpret initial =
      { state.interpret initial with carry := flag.eval initial } := rfl

private theorem flagWord_extend (flag : Bool) :
    (flagWord flag).toUInt64 = (if flag then (1 : UInt8) else 0).toUInt64 := by
  cases flag <;> rfl

private theorem Symbolic.step_sound (state : Symbolic) (initial : State) (instruction : Instr) :
    (state.step instruction).interpret initial = X86Scalar.step (state.interpret initial) instruction := by
  cases instruction <;> simp only [Symbolic.step, Symbolic.interpret_write, Register.eval,
    Symbolic.interpret_carry, Term.eval, Op.eval, Flag.word_eval, Flag.eval,
    Register.word_eval, Register.byte_eval, flagWord_extend]
  all_goals rfl

private theorem Symbolic.execute_sound (initial : State) (state : Symbolic) (code : List Instr) :
    (code.foldl Symbolic.step state).interpret initial = finishCode (state.interpret initial) code := by
  induction code generalizing state with
  | nil => rfl
  | cons instruction tail ih =>
    simp only [List.foldl_cons, finishCode] at *
    rw [ih, Symbolic.step_sound]

private def destination : Instr → Option Reg
  | .mov64 dst _ | .mov32 dst _ | .add32 dst _ | .sub32 dst _ | .imul32 dst _
  | .setBelow dst | .movzx32 dst _ => some dst
  | .cmp32 _ _ => none

/-- The integer caller-saved registers in the x86-64 SysV ABI. -/
def callerSaved (reg : Reg) : Bool :=
  [0#4, 1#4, 2#4, 6#4, 7#4, 8#4, 9#4, 10#4, 11#4].contains reg

private def safeWrite (instruction : Instr) : Bool :=
  match destination instruction with
  | none => true
  | some reg => callerSaved reg

private theorem step_preserves (state : State) (instruction : Instr) (reg : Reg)
    (safe : safeWrite instruction = true) (notCallerSaved : callerSaved reg = false) :
    (X86Scalar.step state instruction).regs reg = state.regs reg := by
  have different : destination instruction ≠ some reg := by
    intro equal
    have := safe
    simp [safeWrite, equal, notCallerSaved] at this
  cases instruction <;> simp only [destination, ne_eq, Option.some.injEq] at different
  all_goals first | rfl | (change (if reg = _ then _ else state.regs reg) = _; simp [Ne.symm different])

private theorem finish_preserves (state : State) (code : List Instr) (reg : Reg)
    (safe : code.all safeWrite = true) (notCallerSaved : callerSaved reg = false) :
    (finishCode state code).regs reg = state.regs reg := by
  induction code generalizing state with
  | nil => rfl
  | cons instruction tail ih =>
    have parts := Bool.and_eq_true_iff.mp safe
    change (finishCode (X86Scalar.step state instruction) tail).regs reg = _
    rw [ih _ parts.2, step_preserves _ _ _ parts.1 notCallerSaved]

open ScalarSource ScalarSourceText

def sourceArguments (arity : Nat) (initial : State) : Env arity :=
  Vector.ofFn fun index => (initial.regs (argumentRegister index.val)).toUInt32

def observeArguments (decl : Declaration) (arguments : Env decl.arity.val) : Option UInt64 :=
  (ScalarSource.eval arguments decl.body).toOption.map
    (fun value => (encodeValue (ty := decl.result) value).toUInt64)

def observeSource (decl : Declaration) (initial : State) : Option UInt64 :=
  observeArguments decl (sourceArguments decl.arity.val initial)

private def argumentIndex (reg : Reg) : Option Nat :=
  match reg.toNat with
  | 7 => some 0
  | 6 => some 1
  | 2 => some 2
  | 1 => some 3
  | 8 => some 4
  | 9 => some 5
  | _ => none

private theorem argumentIndex_register (index : Nat) (bound : index < 6) :
    argumentIndex (argumentRegister index) = some index := by
  have possibilities : index = 0 ∨ index = 1 ∨ index = 2 ∨ index = 3 ∨ index = 4 ∨ index = 5 :=
    by omega
  rcases possibilities with rfl | rfl | rfl | rfl | rfl | rfl <;> rfl

/-- Load the low ABI words while retaining the caller's high halves, other
registers, and incoming carry. -/
def withSourceArguments (initial : State) (arguments : Env arity) : State :=
  { initial with regs := fun reg =>
      match argumentIndex reg with
      | some index =>
        if bound : index < arity then
          (initial.regs reg &&& 0xffffffff00000000) ||| arguments[index].toUInt64
        else initial.regs reg
      | none => initial.regs reg }

theorem sourceArguments_withSourceArguments (initial : State) (arguments : Env arity)
    (bound : arity ≤ 6) :
    sourceArguments arity (withSourceArguments initial arguments) = arguments := by
  ext index inBounds
  have indexBound : index < 6 := Nat.lt_of_lt_of_le inBounds bound
  have mask : (0xffffffff00000000 : UInt64).toUInt32 = 0 := by decide
  simp only [sourceArguments, Vector.getElem_ofFn, withSourceArguments, argumentIndex_register _ indexBound,
    dite_eq_left inBounds, UInt64.toUInt32_or, UInt64.toUInt32_and, UInt32.toUInt32_toUInt64,
    mask, UInt32.and_zero, UInt32.zero_or]

private def paired (op : Term → Term → Term) (left right : Option Term) : Option Term :=
  left.bind fun l => right.map (op l)

private def arithmeticOp : Arithmetic → Op
  | .add => .add
  | .sub => .sub
  | .mul => .mul

private def sourceTerm : Expr arity ty → Option Term
  | .arg index => some (.input (argumentRegister index.val))
  | .literal value => some (.literal value)
  | .truth value => some (.literal (flagWord value))
  | .binary op left right =>
    paired (.binary (arithmeticOp op)) (sourceTerm left) (sourceTerm right)
  | .compare .lt left right => paired (.binary .below) (sourceTerm left) (sourceTerm right)
  | .compare .gt left right => paired (fun l r => .binary .below r l) (sourceTerm left) (sourceTerm right)
  | _ => none

private theorem sourceWord {args : Env arity} {expression : Expr arity .u32} {word : UInt32}
    (encoded : (eval args expression).toOption.map encodeValue = some word) :
    eval args expression = .ok word := by
  cases h : eval args expression <;> simp [h, Except.toOption, encodeValue] at encoded ⊢
  exact encoded

private theorem sourceTerm_sound (initial : State) (expression : Expr arity ty) (term : Term)
    (translated : sourceTerm expression = some term) :
    (ScalarSource.eval (sourceArguments arity initial) expression).toOption.map encodeValue =
      some (term.eval initial) := by
  induction expression generalizing term with
  | arg index =>
    simp [sourceTerm] at translated
    subst term
    simp [ScalarSource.eval, Except.toOption, sourceArguments, encodeValue, Term.eval]
  | literal value =>
    simp [sourceTerm] at translated
    subst term
    rfl
  | truth value =>
    simp [sourceTerm] at translated
    subst term
    rfl
  | divide | ite => simp [sourceTerm] at translated
  | binary op left right ihL ihR =>
    simp only [sourceTerm, paired, Option.bind_eq_some_iff, Option.map_eq_some_iff] at translated
    obtain ⟨l, lOk, r, rOk, rfl⟩ := translated
    have lhs := sourceWord (ihL l lOk)
    have rhs := sourceWord (ihR r rOk)
    cases op <;> rw [eval, lhs, rhs] <;> rfl
  | compare op left right ihL ihR =>
    cases op <;>
      simp only [sourceTerm, paired, Option.bind_eq_some_iff, Option.map_eq_some_iff, reduceCtorEq] at translated
    all_goals
      obtain ⟨l, lOk, r, rOk, rfl⟩ := translated
      have lhs := sourceWord (ihL l lOk)
      have rhs := sourceWord (ihR r rOk)
      rw [eval, lhs, rhs] <;> rfl

private def resultTerm (code : List Instr) : Option Term :=
  match (code.foldl Symbolic.step Symbolic.initial).regs 0#4 with
  | .zeroExtended term => some term
  | _ => none

/-- Compare the expression computed by independently decoded register code with
the expression supplied by the typed source. -/
def accepts (decl : Declaration) (bytes : List UInt8) : Bool :=
  decl.arity.val ≤ 6 &&
    match decodeFunction bytes, sourceTerm decl.body with
    | some code, some expected =>
      code.all safeWrite && decide (resultTerm code = some expected)
    | _, _ => false

private theorem acceptedTerms {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) :
    ∃ code term, decodeFunction bytes = some code ∧ sourceTerm decl.body = some term ∧
      code.all safeWrite = true ∧ resultTerm code = some term := by
  simp only [accepts, Bool.and_eq_true, decide_eq_true_eq] at accepted
  cases decoded : decodeFunction bytes <;> cases source : sourceTerm decl.body <;>
    simp [decoded, source] at accepted
  exact ⟨_, _, rfl, rfl, List.all_eq_true.mpr accepted.2.1, accepted.2.2⟩

private theorem resultTerm_sound (initial : State) (code : List Instr) (term : Term)
    (result : resultTerm code = some term) :
    runCode initial code = (term.eval initial).toUInt64 := by
  have executed := Symbolic.execute_sound initial Symbolic.initial code
  change (code.foldl Symbolic.step Symbolic.initial).interpret initial = finishCode initial code at executed
  unfold runCode
  rw [← executed]
  change ((code.foldl Symbolic.step Symbolic.initial).regs 0#4).eval initial = _
  unfold resultTerm at result
  split at result <;> simp at result
  rename_i word equal
  rw [equal, result]
  rfl

theorem accepts_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) :
    runFunction initial bytes = observeSource decl initial := by
  obtain ⟨code, term, decoded, source, _, result⟩ := acceptedTerms accepted
  simp only [runFunction, decoded, Option.map_some, resultTerm_sound _ _ _ result]
  have observed := congrArg (Option.map UInt32.toUInt64) (sourceTerm_sound initial decl.body term source)
  simpa [observeSource, observeArguments, Option.map_map, Function.comp_def] using observed.symm

theorem accepts_inputs_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) (arguments : Env decl.arity.val) :
    runFunction (withSourceArguments initial arguments) bytes = observeArguments decl arguments := by
  have bound : decl.arity.val ≤ 6 := by
    simpa only [accepts, Bool.and_eq_true, decide_eq_true_eq] using (Bool.and_eq_true_iff.mp accepted).1
  rw [accepts_sound accepted, observeSource, sourceArguments_withSourceArguments _ _ bound]

theorem accepts_preserves_register {decl : Declaration} {bytes : List UInt8} {code : List Instr}
    (accepted : accepts decl bytes = true) (decoded : decodeFunction bytes = some code)
    (initial : State) (reg : Reg) (notCallerSaved : callerSaved reg = false) :
    (finishCode initial code).regs reg = initial.regs reg := by
  obtain ⟨checked, _, checkedDecode, _, safe, _⟩ := acceptedTerms accepted
  rw [decoded] at checkedDecode
  cases checkedDecode
  exact finish_preserves initial code reg safe notCallerSaved

/-- Relate the exact accepted Dew source bytes, the typed declarations, and
each corresponding decoded leaf's return value. -/
theorem accepts_parsed_sound {source : ByteArray} {declarations : List Declaration}
    (parsed : ScalarParse.parseFreestanding source = some declarations)
    (bytes : Declaration → List UInt8)
    (accepted : ∀ decl ∈ declarations, accepts decl (bytes decl) = true) :
    ∃ text, ModuleSpells declarations text ∧ (ScalarParse.freestandingPrefix ++ text).toUTF8 = source ∧
      (exportNames declarations).Nodup ∧
      ∀ decl ∈ declarations, ∀ initial, runFunction initial (bytes decl) = observeSource decl initial := by
  obtain ⟨text, spells, exactSource, distinctNames⟩ := ScalarParse.parseFreestanding_sound parsed
  exact ⟨text, spells, exactSource, distinctNames, fun decl present => accepts_sound (accepted decl present)⟩

/-- The observations at a real RET use the incoming RSP and caller slot.
The executable-address and readable-slot premises use the loaded machine model. -/
theorem accepts_loaded_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) (memory : Memory)
    (entry caller : UInt64) (size : Nat)
    (loaded : fetchRegion memory entry size = some bytes)
    (returnSlot : stackReturnAddress memory (initial.regs 4#4) = some caller)
    (callerExecutable : memory.executable caller = true) :
    runLoadedFunction initial memory entry size =
      (observeSource decl initial).map (fun value => ⟨caller, initial.regs 4#4 + 8, value⟩) := by
  obtain ⟨code, _, decoded, _, safe, _⟩ := acceptedTerms accepted
  have stackPreserved := finish_preserves initial code 4#4 safe (by decide)
  have correctness := accepts_sound accepted initial
  simp only [runFunction, decoded, Option.map_some] at correctness
  unfold runLoadedFunction
  rw [loaded]
  change (decodeFunction bytes).bind _ = _
  rw [decoded]
  change (stackReturnAddress memory ((finishCode initial code).regs 4#4)).bind _ = _
  rw [stackPreserved, returnSlot, ← correctness]
  simp [callerExecutable, runCode]

end Dewdrop.X86Translation
