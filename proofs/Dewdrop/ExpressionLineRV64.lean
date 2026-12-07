import Dewdrop.ExpressionLineResult
import Dewdrop.NativeArtifactWords
import Dewdrop.NativeLeafRegisters

/-!
Certificate for the RV64 ELF form of the signed line-break fixture. The
verified ELF profile must expose only `value`, covering all of `.text`
with no nonempty relocations. The modeled leaf materializes the signed
I32, canonicalizes it with ADDIW, and returns through RA.

The entry point reads no argument registers. Execution assumes the checked
body is fetched sequentially at an executable, four-byte-aligned address,
the incoming RA is four-byte aligned and executable, and the RV64 integer
register convention is in force. The theorem models the return PC and GP
registers. Loading executable memory and transferring into the caller are
platform contracts.
-/

namespace Dewdrop.ExpressionLineRV64

open ExpressionLineResult (Form)
open NativeArtifactWords (decodeWords encodeWords)

def body (word : RV64.Word) : List RV64.Word :=
  RV64.materialize32 10#5 word ++ [RV64.addiw 10#5 10#5 0#32]

def code (word : RV64.Word) : List RV64.Word :=
  body word ++ [NativeLeaf.RV64Fixture.ret]

def expectedSummary (word : RV64.Word) : ELFText.Bytes × List (String × Nat × Nat) :=
  (encodeWords (code word), [("value", 0, 4 * (code word).length)])

def objectWords (elf : ByteArray) : Option (List RV64.Word) := do
  let (text, symbols) ← ELFText.extractSummary .riscv64 elf.data.toList
  let [(name, offset, size)] := symbols | none
  if name == "value" && offset == 0 && size == text.length then decodeWords text else none

def runObject (elf : ByteArray) (state : RV64.Registers) : Option NativeLeaf.Observation := do
  let instructions ← objectWords elf
  NativeLeaf.runLeaf RV64.runWords NativeLeaf.RV64Fixture.finish instructions state

def observed (elf : ByteArray) : Option Int :=
  (runObject elf (fun _ => 0#64)).map fun returned => returned.2.toInt

def checkForm {raw : ByteArray} (form : Form raw) (elf : ByteArray) : Bool :=
  let word := form.word.toBitVec
  (ELFText.extractSummary .riscv64 elf.data.toList == some (expectedSummary word)) &&
    NativeLeafRegisters.rv64LeafSafe (code word)

def accepts (raw elf : ByteArray) : Bool :=
  match ExpressionLineResult.recognize raw with
  | none => false
  | some form => checkForm form elf

private theorem run_append (left right : List RV64.Word) (state : RV64.Registers) :
    RV64.runWords (left ++ right) state =
      (RV64.runWords left state).bind (RV64.runWords right) := by
  induction left generalizing state with
  | nil => rfl
  | cons word rest ih =>
    cases decoded : RV64.decode word <;> simp [RV64.runWords, decoded, ih]

theorem body_runs (state : RV64.Registers) (word : RV64.Word) :
    RV64.runWords (body word) state = some (RV64.write state 10#5 (word.signExtend 64)) := by
  have canonical : (word.signExtend 64).setWidth 32 = word := by
    apply BitVec.eq_of_getLsbD_eq_iff.mpr
    intro i bound
    simp only [BitVec.getLsbD_setWidth, BitVec.getLsbD_signExtend, bound,
      show i < 64 by omega, decide_true, Bool.true_and, ite_true]
  simp [body, run_append, RV64.materialize32_correct, RV64.runWords, RV64.execute,
    RV64.add_word_value, RV64.read_write, RV64.write_write, canonical]

private theorem object_decoded {elf : ByteArray} {word : RV64.Word}
    (parsed : ELFText.extractSummary .riscv64 elf.data.toList = some (expectedSummary word)) :
    objectWords elf = some (code word) := by
  simp [objectWords, parsed, expectedSummary, NativeArtifactWords.encodeWords_length,
    NativeArtifactWords.decode_encode]

/-- Bind the decoded instructions to the original ELF file and to the
register state used by the return model. -/
structure Verified (elf : ByteArray) (word : RV64.Word) : Prop where
  parsed : ELFText.extractSummary .riscv64 elf.data.toList = some (expectedSummary word)
  slice : ∃ fileOffset,
    fileOffset + 4 * (code word).length ≤ elf.size ∧
    decodeWords ((elf.data.toList.drop fileOffset).take (4 * (code word).length)) =
      some (code word)
  decoded : objectWords elf = some (code word)
  bodyResult : ∀ state, RV64.runWords (code word).dropLast state =
    some (RV64.write state 10#5 (word.signExtend 64))
  returns : ∀ state, NativeLeaf.aligned (RV64.read state 1#5) →
    runObject elf state = some (RV64.read state 1#5, word.signExtend 64)

theorem checkForm_sound {raw elf : ByteArray} {form : Form raw}
    (accepted : checkForm form elf = true) :
    observed elf = some form.eval ∧ Verified elf form.word.toBitVec := by
  let word := form.word.toBitVec
  obtain ⟨checked, safe⟩ := Bool.and_eq_true_iff.mp accepted
  have parsed : ELFText.extractSummary .riscv64 elf.data.toList = some (expectedSummary word) :=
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
  have ran (state : RV64.Registers) : RV64.runWords (code word).dropLast state =
      some (RV64.write state 10#5 (word.signExtend 64)) := by
    simpa [code] using body_runs state word
  have returned (state : RV64.Registers) (aligned : NativeLeaf.aligned (RV64.read state 1#5)) :
      runObject elf state = some (RV64.read state 1#5, word.signExtend 64) := by
    obtain ⟨after, ranAfter, returned, _⟩ := NativeLeafRegisters.rv64LeafSafe_returns safe state aligned
    have afterValue := Option.some.inj (ranAfter.symm.trans (ran state))
    rw [afterValue, RV64.read_write _ _ _ (by decide)] at returned
    simpa [runObject, decoded] using returned
  refine ⟨?_, ⟨parsed, ⟨fileOffset, ?_, decodedSlice⟩, decoded, ran, returned⟩⟩
  · unfold observed
    rw [returned _ (by decide +kernel), Option.map_some,
      BitVec.toInt_signExtend_of_le (by decide : 32 ≤ 64), form.word_signed]
  · simpa only [Nat.add_zero, Array.length_toList, ByteArray.size] using inside

theorem accepts_sound {raw elf : ByteArray} (accepted : accepts raw elf = true) :
    ∃ form : Form raw, ExpressionLineResult.recognize raw = some form ∧
      observed elf = some form.eval ∧ Verified elf form.word.toBitVec := by
  cases recognized : ExpressionLineResult.recognize raw with
  | none => simp [accepts, recognized] at accepted
  | some form =>
    have checked : checkForm form elf = true := by simpa [accepts, recognized] using accepted
    exact ⟨form, rfl, checkForm_sound checked⟩

end Dewdrop.ExpressionLineRV64
