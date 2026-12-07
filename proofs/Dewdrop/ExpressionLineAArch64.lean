import Dewdrop.ExpressionLineResult
import Dewdrop.NativeArtifactWords
import Dewdrop.NativeLeafRegisters

/-!
Certificate for the AArch64 ELF form of the signed line-break fixture. The
verified ELF profile must expose only `value`, covering all of `.text` with
no nonempty relocations. The modeled leaf materializes the 32-bit I32 word
into `w0` (zero-extending into `x0`) and returns through `x30` (LR).

The entry point reads no argument registers. Execution assumes the checked
body is fetched sequentially at an executable, four-byte-aligned address,
the incoming `x30` is four-byte aligned and executable, and the AAPCS64
integer register convention is in force. Signed I32 observation reads the
low 32 bits of `x0`. Loading executable memory and transferring into the
caller are platform contracts.
-/

namespace Dewdrop.ExpressionLineAArch64

open ExpressionLineResult (Form)
open NativeArtifactWords (decodeWords encodeWords)

def body (word : AArch64.Word) : List AArch64.Word :=
  AArch64.materialize false 0#5 (word.zeroExtend 64)

def code (word : AArch64.Word) : List AArch64.Word :=
  body word ++ [NativeLeaf.AArch64Fixture.ret]

def expectedSummary (word : AArch64.Word) : ELFText.Bytes × List (String × Nat × Nat) :=
  (encodeWords (code word), [("value", 0, 4 * (code word).length)])

def objectWords (elf : ByteArray) : Option (List AArch64.Word) := do
  let (text, symbols) ← ELFText.extractSummary .aarch64 elf.data.toList
  let [(name, offset, size)] := symbols | none
  if name == "value" && offset == 0 && size == text.length then decodeWords text else none

def runObject (elf : ByteArray) (state : AArch64.Registers) : Option NativeLeaf.Observation := do
  let instructions ← objectWords elf
  NativeLeaf.runLeaf AArch64.runWords NativeLeaf.AArch64Fixture.finish instructions state

def observed (elf : ByteArray) : Option Int :=
  (runObject elf (fun _ => 0#64)).map fun returned => (returned.2.truncate 32).toInt

def checkForm {raw : ByteArray} (form : Form raw) (elf : ByteArray) : Bool :=
  let word := form.word.toBitVec
  (ELFText.extractSummary .aarch64 elf.data.toList == some (expectedSummary word)) &&
    NativeLeafRegisters.aarch64LeafSafe (code word)

def accepts (raw elf : ByteArray) : Bool :=
  match ExpressionLineResult.recognize raw with
  | none => false
  | some form => checkForm form elf

private theorem truncate_zeroExtend_32 (word : AArch64.Word) :
    (word.zeroExtend 64).truncate 32 = word := by
  apply BitVec.eq_of_getLsbD_eq_iff.mpr
  intro i bound
  simp only [BitVec.truncate, BitVec.zeroExtend, BitVec.getLsbD_setWidth, bound,
    show i < 64 by omega, decide_true, Bool.true_and]

theorem body_runs (state : AArch64.Registers) (word : AArch64.Word) :
    AArch64.runWords (body word) state = some (AArch64.write state 0#5 (word.zeroExtend 64)) := by
  simpa [body, AArch64.widthValue, truncate_zeroExtend_32] using
    AArch64.materialize_correct false 0#5 (word.zeroExtend 64) state

private theorem object_decoded {elf : ByteArray} {word : AArch64.Word}
    (parsed : ELFText.extractSummary .aarch64 elf.data.toList = some (expectedSummary word)) :
    objectWords elf = some (code word) := by
  simp [objectWords, parsed, expectedSummary, NativeArtifactWords.encodeWords_length,
    NativeArtifactWords.decode_encode]

/-- Bind the decoded instructions to the original ELF file and to the
register state used by the return model. -/
structure Verified (elf : ByteArray) (word : AArch64.Word) : Prop where
  parsed : ELFText.extractSummary .aarch64 elf.data.toList = some (expectedSummary word)
  slice : ∃ fileOffset,
    fileOffset + 4 * (code word).length ≤ elf.size ∧
    decodeWords ((elf.data.toList.drop fileOffset).take (4 * (code word).length)) =
      some (code word)
  decoded : objectWords elf = some (code word)
  bodyResult : ∀ state, AArch64.runWords (code word).dropLast state =
    some (AArch64.write state 0#5 (word.zeroExtend 64))
  returns : ∀ state, NativeLeaf.aligned (AArch64.read state 30#5) →
    runObject elf state = some (AArch64.read state 30#5, word.zeroExtend 64)

theorem checkForm_sound {raw elf : ByteArray} {form : Form raw}
    (accepted : checkForm form elf = true) :
    observed elf = some form.eval ∧ Verified elf form.word.toBitVec := by
  let word := form.word.toBitVec
  obtain ⟨checked, safe⟩ := Bool.and_eq_true_iff.mp accepted
  have parsed : ELFText.extractSummary .aarch64 elf.data.toList = some (expectedSummary word) :=
    beq_iff_eq.mp checked
  obtain ⟨fileOffset, _, _, _, _, _, exactSymbols⟩ :=
    ELFText.extractSummary_substrings parsed
  obtain ⟨_, inside, slice⟩ := exactSymbols "value" 0 (4 * (code word).length) (by simp)
  have symbolSize : (encodeWords (code word)).length = 4 * (code word).length :=
    NativeArtifactWords.encodeWords_length _
  have decodedSlice : decodeWords ((elf.data.toList.drop fileOffset).take (4 * (code word).length)) =
      some (code word) := by
    simp only [List.drop_zero, Nat.add_zero] at slice
    rw [← slice, ← symbolSize, List.take_length, NativeArtifactWords.decode_encode]
  have decoded := object_decoded parsed
  have ran (state : AArch64.Registers) : AArch64.runWords (code word).dropLast state =
      some (AArch64.write state 0#5 (word.zeroExtend 64)) := by
    simpa [code] using body_runs state word
  have returned (state : AArch64.Registers) (aligned : NativeLeaf.aligned (AArch64.read state 30#5)) :
      runObject elf state = some (AArch64.read state 30#5, word.zeroExtend 64) := by
    obtain ⟨after, ranAfter, returned, _⟩ := NativeLeafRegisters.aarch64LeafSafe_returns safe state aligned
    have afterValue := Option.some.inj (ranAfter.symm.trans (ran state))
    rw [afterValue] at returned
    have x0 : AArch64.read (AArch64.write state 0#5 (word.zeroExtend 64)) 0#5 = word.zeroExtend 64 := by
      simp [AArch64.read, AArch64.write]
    rw [x0] at returned
    simpa [runObject, decoded] using returned
  refine ⟨?_, ⟨parsed, ⟨fileOffset, ?_, decodedSlice⟩, decoded, ran, returned⟩⟩
  · unfold observed
    rw [returned _ (by decide +kernel), Option.map_some, truncate_zeroExtend_32, form.word_signed]
  · simpa only [Nat.add_zero, Array.length_toList, ByteArray.size] using inside

theorem accepts_sound {raw elf : ByteArray} (accepted : accepts raw elf = true) :
    ∃ form : Form raw, ExpressionLineResult.recognize raw = some form ∧
      observed elf = some form.eval ∧ Verified elf form.word.toBitVec := by
  cases recognized : ExpressionLineResult.recognize raw with
  | none => simp [accepts, recognized] at accepted
  | some form =>
    have checked : checkForm form elf = true := by simpa [accepts, recognized] using accepted
    exact ⟨form, rfl, checkForm_sound checked⟩

end Dewdrop.ExpressionLineAArch64
