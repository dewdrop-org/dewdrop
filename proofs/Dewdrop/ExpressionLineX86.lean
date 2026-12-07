import Dewdrop.ELFText
import Dewdrop.ExpressionLineResult
import Dewdrop.X86Scalar

/-!
The x86-64 ELF counterpart to ExpressionLineResult. The sole exported
function covers the executable section and contains MOV EAX, imm32,
RET, and optional INT3 padding. Signed I32 observation uses the low EAX
word. The loaded model requires the exact executable symbol bytes and a
readable, executable caller return address under the ordinary long-mode
near-return assumptions used by X86Scalar.
-/
namespace Dewdrop.ExpressionLineX86

open ExpressionLineResult (Form recognize)
open ELFText (Bytes Object Export Slice)
open X86Scalar (State Memory ReturnObservation fetchRegion stackReturnAddress)

structure Selected (file : Bytes) where
  object : Object file
  symbol : Export object.textSection.header.size
  parsed : ELFText.extract .x86_64 file = some object
  onlyExport : object.exports = [symbol]
  name : symbol.name = "value"
  startsText : symbol.offset = 0
  coversText : symbol.size = object.textSection.header.size

def Selected.body {file : Bytes} (selected : Selected file) : Slice file :=
  selected.symbol.body selected.object.text

/-- The body is an in-bounds object substring fixed by the actual ELF
section header and the sole global function symbol. -/
theorem Selected.body_exact {file : Bytes} (selected : Selected file) :
    let text := selected.object.textSection.header
    text.offset + text.size ≤ file.length ∧
      selected.body.bytes = (file.drop text.offset).take text.size := by
  obtain ⟨fits, exactBytes, _⟩ := selected.object.export_exact selected.symbol
  simp only [selected.startsText, Nat.add_zero, selected.coversText] at fits exactBytes
  exact ⟨fits, exactBytes⟩

/-- RELA, REL, and RELR sections have empty payloads in accepted objects. -/
theorem Selected.relocations_empty {file : Bytes} (selected : Selected file)
    {entry : ELFText.NamedSection} (listed : entry ∈ selected.object.sections)
    (kind : entry.header.kind = 4 ∨ entry.header.kind = 9 ∨ entry.header.kind = 19) :
    entry.header.size = 0 :=
  ELFText.no_nonempty_relocations selected.object listed kind

def selectValue (file : Bytes) : Option (Selected file) :=
  match parsed : ELFText.extract .x86_64 file with
  | none => none
  | some object =>
    match exported : object.exports with
    | [symbol] =>
      if profile : symbol.name = "value" ∧ symbol.offset = 0 ∧ symbol.size = object.textSection.header.size then
        some ⟨object, symbol, parsed, exported, profile.1, profile.2.1, profile.2.2⟩
      else none
    | _ => none

/-- Decode the complete symbol extent. Padding follows the near return. -/
def decodeValue : Bytes → Option UInt32
  | 0xb8 :: a :: b :: c :: d :: 0xc3 :: padding =>
    if padding.all (· == 0xcc) then
      some (UInt32.ofNat (a.toNat + 256 * b.toNat + 65536 * c.toNat + 16777216 * d.toNat))
    else none
  | _ => none

theorem decodeValue_exact {body : Bytes} {value : UInt32} (decoded : decodeValue body = some value) :
    ∃ a b c d padding,
      body = [0xb8, a, b, c, d, 0xc3] ++ padding ∧
      (∀ byte ∈ padding, byte = 0xcc) ∧
      value = UInt32.ofNat (a.toNat + 256 * b.toNat + 65536 * c.toNat + 16777216 * d.toNat) := by
  revert decoded
  fun_cases decodeValue body with
  | case1 a b c d padding padded =>
    intro decoded
    simp only [Option.some.injEq] at decoded
    exact ⟨a, b, c, d, padding, rfl, by simpa [List.all_eq_true] using padded, decoded.symm⟩
  | _ =>
    intro decoded
    simp at decoded

def objectValue (elf : ByteArray) : Option UInt32 := do
  let selected ← selectValue elf.data.toList
  decodeValue selected.body.bytes

def observed (elf : ByteArray) : Option Int :=
  (objectValue elf).map fun value => value.toBitVec.toInt

def checkForm {raw : ByteArray} (form : Form raw) (elf : ByteArray) : Bool :=
  decide (objectValue elf = some form.word)

def accepts (raw elf : ByteArray) : Bool :=
  match recognize raw with
  | none => false
  | some form => checkForm form elf

theorem accepts_sound {raw elf : ByteArray} (accepted : accepts raw elf = true) :
    ∃ form : Form raw, recognize raw = some form ∧ observed elf = some form.eval := by
  cases source : recognize raw with
  | none => simp [accepts, source] at accepted
  | some form =>
    have decoded : objectValue elf = some form.word := by simpa [accepts, source, checkForm] using accepted
    exact ⟨form, rfl, by simp [observed, decoded, form.word_signed]⟩

theorem accepts_export {raw elf : ByteArray} (accepted : accepts raw elf = true) :
    ∃ (form : Form raw) (selected : Selected elf.data.toList), recognize raw = some form ∧
      selectValue elf.data.toList = some selected ∧ decodeValue selected.body.bytes = some form.word := by
  cases source : recognize raw with
  | none => simp [accepts, source] at accepted
  | some form =>
    have decoded : objectValue elf = some form.word := by simpa [accepts, source, checkForm] using accepted
    cases located : selectValue elf.data.toList with
    | none => simp [objectValue, located] at decoded
    | some selected => exact ⟨form, selected, rfl, rfl, by simpa [objectValue, located] using decoded⟩

/-- A 32-bit MOV into EAX zero-extends into RAX and leaves every other
register and the saved condition flag unchanged. -/
def movEax (state : State) (value : UInt32) : State :=
  { state with regs := fun reg => if reg = 0#4 then value.toUInt64 else state.regs reg }

/-- Run the two decoded instructions on the caller-supplied image. The
RET reads a near return address at incoming RSP and advances RSP by eight. -/
def runLoaded (initial : State) (memory : Memory) (entry : UInt64) (size : Nat) :
    Option ReturnObservation := do
  let bytes ← fetchRegion memory entry size
  let value ← decodeValue bytes
  let after := movEax initial value
  let rsp := after.regs 4#4
  let caller ← stackReturnAddress memory rsp
  if memory.executable caller then some ⟨caller, rsp + 8, after.regs 0#4⟩ else none

def returnI32 (value : ReturnObservation) : Int :=
  value.rax.toUInt32.toBitVec.toInt

theorem runLoaded_decoded {body : Bytes} {word : UInt32} (decoded : decodeValue body = some word)
    (initial : State) (memory : Memory) (entry caller : UInt64) (size : Nat)
    (loaded : fetchRegion memory entry size = some body)
    (returnSlot : stackReturnAddress memory (initial.regs 4#4) = some caller)
    (callerExecutable : memory.executable caller = true) :
    runLoaded initial memory entry size = some ⟨caller, initial.regs 4#4 + 8, word.toUInt64⟩ := by
  simp [runLoaded, loaded, decoded, movEax, returnSlot, callerExecutable]

/-- The exact ELF export returns the signed result of the recognized
source under ABI entry, loaded-code, and near-RET premises. The whole
RAX value is the zero-extension of the I32 word. -/
theorem accepts_loaded_sound {raw elf : ByteArray} (accepted : accepts raw elf = true) :
    ∃ (form : Form raw) (selected : Selected elf.data.toList), recognize raw = some form ∧
      selectValue elf.data.toList = some selected ∧
      ∀ (initial : State) (memory : Memory) (entry caller : UInt64),
        fetchRegion memory entry selected.body.size = some selected.body.bytes →
        stackReturnAddress memory (initial.regs 4#4) = some caller →
        memory.executable caller = true →
        let execution := runLoaded initial memory entry selected.body.size
        execution = some ⟨caller, initial.regs 4#4 + 8, form.word.toUInt64⟩ ∧
          execution.map returnI32 = some form.eval := by
  obtain ⟨form, selected, source, located, decoded⟩ := accepts_export accepted
  refine ⟨form, selected, source, located, fun initial memory entry caller loaded slot executable => ?_⟩
  have run := runLoaded_decoded decoded initial memory entry caller selected.body.size loaded slot executable
  exact ⟨run, by simp [run, returnI32, form.word_signed]⟩

end Dewdrop.ExpressionLineX86
