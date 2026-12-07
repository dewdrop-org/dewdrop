import Dewdrop.ScalarSourceText

/-!
Register-only x86-64 leaf code for the scalar fixture. Instruction formats
and visible register effects follow the Intel 64 instruction-set reference.
Only the carry flag is observed by this fragment. The loaded-leaf model also
reads the 64-bit near return address from the incoming stack and observes RIP,
RSP and RAX after the return. The caller supplies the return slot and loaded
code. The address-space model abstracts canonicality and permissions, and the
return assumes ordinary long mode without a shadow-stack check.
-/
namespace Dewdrop.X86Scalar

abbrev Reg := BitVec 4

inductive Instr where
  | mov64 (dst src : Reg)
  | mov32 (dst src : Reg)
  | add32 (dst src : Reg)
  | sub32 (dst src : Reg)
  | imul32 (dst src : Reg)
  | cmp32 (left right : Reg)
  | setBelow (dst : Reg)
  | movzx32 (dst src : Reg)
  deriving DecidableEq, Repr

private def rexWide (rex : UInt8) : Bool := rex &&& 8 != 0

private def modReg (rex modrm : UInt8) : Reg :=
  BitVec.ofNat 4 ((modrm.toNat / 8 % 8) + (if rex &&& 4 != 0 then 8 else 0))

private def modRM (rex modrm : UInt8) : Reg :=
  BitVec.ofNat 4 ((modrm.toNat % 8) + (if rex &&& 1 != 0 then 8 else 0))

private def modDirect (modrm : UInt8) : Bool := 0xc0 ≤ modrm

private def hasLowByte (rex modrm : UInt8) : Bool :=
  rex != 0 || modrm.toNat % 8 < 4

private def oneByte (rex opcode modrm : UInt8) : Option Instr :=
  if !modDirect modrm then none else
  let reg := modReg rex modrm
  let rm := modRM rex modrm
  if opcode = 0x89 then
    some (if rexWide rex then .mov64 rm reg else .mov32 rm reg)
  else if rexWide rex then none else
  match opcode.toNat with
  | 0x03 => some (.add32 reg rm)
  | 0x2b => some (.sub32 reg rm)
  | 0x3b => some (.cmp32 reg rm)
  | _ => none

private def twoByte (rex opcode modrm : UInt8) : Option Instr :=
  if !modDirect modrm || rexWide rex then none else
  let reg := modReg rex modrm
  let rm := modRM rex modrm
  match opcode.toNat with
  | 0xaf => some (.imul32 reg rm)
  | 0x92 => if reg = 0 && hasLowByte rex modrm then some (.setBelow rm) else none
  | 0xb6 => if hasLowByte rex modrm then some (.movzx32 reg rm) else none
  | _ => none

private def decodeWithRex (rex : UInt8) : List UInt8 → Option (Instr × List UInt8)
  | 0x0f :: opcode :: modrm :: tail => (twoByte rex opcode modrm).map (·, tail)
  | opcode :: modrm :: tail => (oneByte rex opcode modrm).map (·, tail)
  | _ => none

/-- Decode one register-only instruction and return the remaining bytes. -/
def decodeOne (bytes : List UInt8) : Option (Instr × List UInt8) :=
  match bytes with
  | head :: tail =>
    if 0x40 ≤ head && head < 0x50 then decodeWithRex head tail
    else decodeWithRex 0 bytes
  | [] => none

private theorem decodeWithRex_append {rex : UInt8} {bytes rest : List UInt8} {instruction : Instr}
    (decoded : decodeWithRex rex bytes = some (instruction, rest)) (suffix : List UInt8) :
    decodeWithRex rex (bytes ++ suffix) = some (instruction, rest ++ suffix) := by
  fun_cases decodeWithRex rex bytes <;> simp_all [decodeWithRex]
  next opcode modrm tail _ =>
    obtain ⟨_, single, rfl, rfl⟩ := decoded
    have notEscape : opcode ≠ 15 := by
      intro escape
      subst opcode
      simp [oneByte] at single
    change decodeWithRex rex (opcode :: modrm :: (tail ++ suffix)) = _
    rw [decodeWithRex.eq_2 rex opcode modrm _ (fun _ _ escape _ => notEscape escape)]
    simp [single]

/-- Appending bytes after a successfully decoded instruction extends only
the trailing stream. -/
theorem decodeOne_append {bytes rest : List UInt8} {instruction : Instr}
    (decoded : decodeOne bytes = some (instruction, rest)) (suffix : List UInt8) :
    decodeOne (bytes ++ suffix) = some (instruction, rest ++ suffix) := by
  cases bytes with
  | nil => simp [decodeOne] at decoded
  | cons head tail =>
    by_cases prefixPresent : (0x40 ≤ head && head < 0x50) = true
    · have parsed : decodeWithRex head tail = some (instruction, rest) := by
        simpa [decodeOne, prefixPresent] using decoded
      simpa [decodeOne, prefixPresent] using decodeWithRex_append parsed suffix
    · have parsed : decodeWithRex 0 (head :: tail) = some (instruction, rest) := by
        simpa [decodeOne, prefixPresent] using decoded
      simpa [decodeOne, prefixPresent] using decodeWithRex_append parsed suffix

private def decodeToReturn : Nat → List UInt8 → Option (List Instr)
  | fuel + 1, bytes =>
    match bytes with
    | 0xc3 :: padding => if padding.all (· == 0xcc) then some [] else none
    | _ => do
      let (instruction, rest) ← decodeOne bytes
      let code ← decodeToReturn fuel rest
      return instruction :: code
  | 0, _ => none

/-- Require an explicit near return and consume the entire symbol extent.
    The only accepted bytes following the return are `int3` padding. -/
def decodeFunction (bytes : List UInt8) : Option (List Instr) :=
  decodeToReturn bytes.length bytes

structure State where
  regs : Reg → UInt64
  carry : Bool

private def read32 (state : State) (reg : Reg) : UInt32 := (state.regs reg).toUInt32

private def read8 (state : State) (reg : Reg) : UInt8 := (state.regs reg).toUInt8

private def write64 (state : State) (dst : Reg) (value : UInt64) : State :=
  { state with regs := fun reg => if reg = dst then value else state.regs reg }

private def write32 (state : State) (dst : Reg) (value : UInt32) : State :=
  write64 state dst value.toUInt64

private def write8 (state : State) (dst : Reg) (value : UInt8) : State :=
  write64 state dst ((state.regs dst &&& 0xffffffffffffff00) ||| value.toUInt64)

def step (state : State) : Instr → State
  | .mov64 dst src => write64 state dst (state.regs src)
  | .mov32 dst src => write32 state dst (read32 state src)
  | .add32 dst src =>
    let left := read32 state dst
    let value := left + read32 state src
    write32 { state with carry := value < left } dst value
  | .sub32 dst src =>
    let left := read32 state dst
    let right := read32 state src
    write32 { state with carry := left < right } dst (left - right)
  | .imul32 dst src =>
    let left := read32 state dst
    let right := read32 state src
    let low := left * right
    let signedProduct := left.toInt32.toInt64 * right.toInt32.toInt64
    write32 { state with carry := signedProduct != low.toInt32.toInt64 } dst low
  | .cmp32 left right => { state with carry := read32 state left < read32 state right }
  | .setBelow dst => write8 state dst (if state.carry then 1 else 0)
  | .movzx32 dst src => write32 state dst (read8 state src).toUInt32

def finishCode (initial : State) (code : List Instr) : State :=
  code.foldl step initial

def runCode (initial : State) (code : List Instr) : UInt64 :=
  (finishCode initial code).regs 0

def runFunction (initial : State) (bytes : List UInt8) : Option UInt64 :=
  (decodeFunction bytes).map (runCode initial)

/-- Byte availability and the valid executable addresses of the caller's
loaded address space. Executability includes the active canonical-address mode. -/
structure Memory where
  byteAt : UInt64 → Option UInt8
  executable : UInt64 → Bool

private def readBytes (readByte : UInt64 → Option UInt8) : Nat → UInt64 → Option (List UInt8)
  | 0, _ => some []
  | count + 1, address => do
    let byte ← readByte address
    let rest ← readBytes readByte count (address + 1)
    return byte :: rest

private def readRegion (readByte : UInt64 → Option UInt8) (base : UInt64)
    (size : Nat) : Option (List UInt8) :=
  if base.toNat + size ≤ UInt64.size then readBytes readByte size base else none

/-- Fetch the loaded symbol extent. Each address must be executable and its
byte present, including the checked padding at the end of the symbol. -/
def fetchRegion (memory : Memory) (entry : UInt64) (size : Nat) : Option (List UInt8) :=
  readRegion (fun address => if memory.executable address then memory.byteAt address else none)
    entry size

private def littleEndian64 : List UInt8 → UInt64
  | [] => 0
  | byte :: tail => byte.toUInt64 ||| (littleEndian64 tail <<< 8)

/-- The caller's readable eight-byte return slot at the incoming RSP. -/
def stackReturnAddress (memory : Memory) (rsp : UInt64) : Option UInt64 :=
  (readRegion memory.byteAt rsp 8).map littleEndian64

structure ReturnObservation where
  rip : UInt64
  rsp : UInt64
  rax : UInt64
  deriving DecidableEq, Repr

private def nearReturn (memory : Memory) (state : State) : Option ReturnObservation := do
  let rsp := state.regs 4#4
  let target ← stackReturnAddress memory rsp
  if memory.executable target then some ⟨target, rsp + 8, state.regs 0#4⟩ else none

/-- Execute the accepted register-only body and its explicit `RET` in the
supplied image. The straight-line body leaves memory untouched. -/
def runLoadedFunction (initial : State) (memory : Memory) (entry : UInt64)
    (size : Nat) : Option ReturnObservation := do
  let bytes ← fetchRegion memory entry size
  let instructions ← decodeFunction bytes
  nearReturn memory (finishCode initial instructions)

/-- The first two arguments are in RDI and RSI. The generated code must
    ignore the high halves for a U32 input. -/
def callState (initial : State) (left right : UInt64) : State :=
  write64 (write64 initial 7 left) 6 right

inductive Operation where
  | add | sub | mul | unsignedLt
  deriving DecidableEq, Repr

open ScalarSource ScalarSourceText

def Operation.index : Operation → Nat
  | .add => 0
  | .sub => 1
  | .mul => 2
  | .unsignedLt => 3

def Operation.result : Operation → Ty
  | .unsignedLt => .bool
  | _ => .u32

def Operation.expr : (op : Operation) → Expr 2 op.result
  | .add => .binary .add (.arg 0) (.arg 1)
  | .sub => .binary .sub (.arg 0) (.arg 1)
  | .mul => .binary .mul (.arg 0) (.arg 1)
  | .unsignedLt => .compare .lt (.arg 0) (.arg 1)

def Operation.declaration (op : Operation) : Declaration :=
  ⟨.numbered op.index, 2, op.result, op.expr⟩

def fixtureOperations : List Operation := [.add, .sub, .mul, .unsignedLt]

def fixtureDeclarations : List Declaration := fixtureOperations.map Operation.declaration

def fixtureSource : List UInt8 :=
  ("freestanding;\n" ++ renderModule fixtureDeclarations).toUTF8.data.toList

def Operation.code (op : Operation) : List Instr :=
  [.mov64 8 7, .mov64 9 6] ++
    match op with
    | .add => [.mov32 0 8, .add32 0 9]
    | .sub => [.mov32 0 8, .sub32 0 9]
    | .mul => [.mov32 0 8, .mov32 1 9, .imul32 0 1]
    | .unsignedLt => [.cmp32 8 9, .setBelow 0, .movzx32 0 0]

def observeSource (op : Operation) (left right : UInt32) : Option UInt64 :=
  (ScalarSource.eval #v[left, right] op.expr).toOption.map
    (fun value => (encodeValue (ty := op.result) value).toUInt64)

private theorem read8_write8 (state : State) (dst : Reg) (value : UInt8) :
    read8 (write8 state dst value) dst = value := by
  simp [read8, write8, write64]
  change (state.regs dst).toUInt8 &&& 0 ||| value = value
  simp

private theorem mod_mod (value modulus : UInt64) :
    value % modulus % modulus = value % modulus :=
  UInt64.toNat.inj (by simp)

theorem runCode_fixture (op : Operation) (initial : State) (left right : UInt64) :
    some (runCode (callState initial left right) op.code) =
      observeSource op left.toUInt32 right.toUInt32 := by
  cases op <;>
    simp [runCode, finishCode, Operation.code, callState, step, read32, write32, write64,
      observeSource, Operation.expr, Operation.result, ScalarSource.eval, Arithmetic.eval,
      Comparison.eval, encodeValue, read8_write8, Except.toOption]
  all_goals change _ = some _
  all_goals simp [mod_mod]
  by_cases below : left % 4294967296 < right % 4294967296 <;> simp [below]

/-- The observed leaf bodies write only RAX, RCX, R8, and R9. The proof
    includes the incoming stack pointer up to the modeled return boundary. -/
theorem fixture_preserves_register (op : Operation) (initial : State) (reg : Reg)
    (notRax : reg ≠ 0#4) (notRcx : reg ≠ 1#4) (notR8 : reg ≠ 8#4) (notR9 : reg ≠ 9#4) :
    (finishCode initial op.code).regs reg = initial.regs reg := by
  cases op <;>
    simp [finishCode, Operation.code, step, write8, write32, write64, notRax, notRcx, notR8, notR9]

structure Symbol where
  name : String
  offset : Nat
  size : Nat
  deriving DecidableEq, Repr

def Operation.symbol (op : Operation) : Symbol :=
  ⟨op.declaration.name.spelling, 32 * op.index, 32⟩

def fixtureSymbols : List Symbol := fixtureOperations.map Operation.symbol

def symbolBytes (text : List UInt8) (symbol : Symbol) : List UInt8 :=
  (text.drop symbol.offset).take symbol.size

/-- Check exact source, ELF symbol extents, and every byte of the text section.
    The extraction step checks the ELF target and absence of text relocations. -/
def acceptsFixture (source text : List UInt8) (symbols : List Symbol) : Bool :=
  decide (source = fixtureSource) && decide (symbols = fixtureSymbols) &&
    decide (text.length = 32 * fixtureOperations.length) &&
    fixtureOperations.all (fun op =>
      decide (decodeFunction (symbolBytes text op.symbol) = some op.code))

theorem acceptsFixture_sound (source text : List UInt8) (symbols : List Symbol)
    (accepted : acceptsFixture source text symbols = true) :
    source = fixtureSource ∧ symbols = fixtureSymbols ∧
      (∀ op : Operation, decodeFunction (symbolBytes text op.symbol) = some op.code) := by
  simp only [acceptsFixture, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at accepted
  obtain ⟨⟨⟨sourceMatches, symbolsMatch⟩, _⟩, codeMatches⟩ := accepted
  refine ⟨sourceMatches, symbolsMatch, ?_⟩
  intro op
  apply codeMatches op
  cases op <;> simp [fixtureOperations]

theorem runFixture_sound (source text : List UInt8) (symbols : List Symbol)
    (accepted : acceptsFixture source text symbols = true)
    (op : Operation) (initial : State) (left right : UInt64) :
    runFunction (callState initial left right) (symbolBytes text op.symbol) =
      observeSource op left.toUInt32 right.toUInt32 := by
  unfold runFunction
  rw [(acceptsFixture_sound source text symbols accepted).2.2 op]
  exact runCode_fixture op initial left right

/-- Every accepted fixture export returns to the address read from its caller
slot and pops eight bytes. The loaded bytes are those of this ELF symbol, and
the caller return address is executable in the same image. -/
theorem runLoadedFixture_sound (source text : List UInt8) (symbols : List Symbol)
    (accepted : acceptsFixture source text symbols = true) (op : Operation)
    (initial : State) (left right : UInt64) (memory : Memory) (entry caller : UInt64)
    (loaded : fetchRegion memory entry op.symbol.size = some (symbolBytes text op.symbol))
    (returnSlot : stackReturnAddress memory (initial.regs 4#4) = some caller)
    (callerExecutable : memory.executable caller = true) :
    runLoadedFunction (callState initial left right) memory entry op.symbol.size =
      (observeSource op left.toUInt32 right.toUInt32).map
        (fun value => ⟨caller, initial.regs 4#4 + 8, value⟩) := by
  have decoded := (acceptsFixture_sound source text symbols accepted).2.2 op
  have stackPreserved : (finishCode (callState initial left right) op.code).regs 4#4 =
      initial.regs 4#4 := by
    rw [fixture_preserves_register op _ _ (by decide) (by decide) (by decide) (by decide)]
    simp [callState, write64]
  unfold runLoadedFunction
  rw [loaded]
  change (decodeFunction (symbolBytes text op.symbol)).bind
    (fun code => nearReturn memory (finishCode (callState initial left right) code)) = _
  rw [decoded]
  change nearReturn memory (finishCode (callState initial left right) op.code) = _
  unfold nearReturn
  rw [stackPreserved]
  dsimp only
  rw [returnSlot]
  change (if memory.executable caller then
    some (ReturnObservation.mk caller (initial.regs 4#4 + 8) (runCode (callState initial left right) op.code))
    else none) = _
  rw [← runCode_fixture op initial left right]
  simp [callerExecutable]

end Dewdrop.X86Scalar
