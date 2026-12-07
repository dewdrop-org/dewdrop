import Dewdrop.NativeLeaf
import Dewdrop.NativeCallingConvention

/-! Register effects of decoded straight-line RV64 and AArch64 leaves. The
    final return word is checked separately, since it is outside `runWords`.
    It writes no GP registers, and the RV64 form discards its link via x0.

    The AArch64 move-wide and copy encodings use WZR/XZR for register 31.
    The only admitted ADD/SUB-immediate forms use w0/x0 in both operands.
    Actual SP is therefore an implicit unchanged component of this subset
    and is never modeled as register 31. -/
namespace Dewdrop.NativeLeafRegisters

open NativeCallingConvention

private def rv64Dest : RV64.Instruction → RV64.Reg
  | .addi rd _ _ | .addiw rd _ _ | .slli rd _ _ | .lui rd _
  | .add rd _ _ | .sub rd _ _ | .addw rd _ _ | .subw rd _ _ => rd

private def aarch64Dest : AArch64.Instruction → AArch64.Reg
  | .moveWide _ _ _ _ rd | .copy _ rd _ => rd
  | .addSub _ _ _ _ => 0#5

private def writable (target : Target) (zero reg : BitVec 5) : Bool :=
  (reg == zero) || decide (reg.toNat ∈ callerSavedGP target)

private def checkWord (decode : NativeLeaf.Word → Option α) (destination : α → BitVec 5)
    (target : Target) (zero : BitVec 5) (word : NativeLeaf.Word) : Bool :=
  match decode word with
  | some instruction => writable target zero (destination instruction)
  | none => false

/-- The whole leaf ends with `jalr x0, 0(ra)`. The body may write ordinary
    caller-saved GP registers and may discard results in x0. -/
def rv64LeafSafe (words : List RV64.Word) : Bool :=
  (words.getLast? == some NativeLeaf.RV64Fixture.ret) &&
    words.dropLast.all (checkWord RV64.decode rv64Dest .rv64 0#5)

/-- The whole leaf ends with `ret x30`. The body may write ordinary
    caller-saved GP registers and may discard results in WZR/XZR. -/
def aarch64LeafSafe (words : List AArch64.Word) : Bool :=
  (words.getLast? == some NativeLeaf.AArch64Fixture.ret) &&
    words.dropLast.all (checkWord AArch64.decode aarch64Dest .aarch64 31#5)

private theorem checkWord_sound (decode : NativeLeaf.Word → Option α) (destination : α → BitVec 5)
    (target : Target) (zero : BitVec 5) (word : NativeLeaf.Word)
    (accepted : checkWord decode destination target zero word = true) :
    ∃ instruction, decode word = some instruction ∧ writable target zero (destination instruction) = true := by
  cases decoded : decode word with
  | none => simp [checkWord, decoded] at accepted
  | some instruction => exact ⟨instruction, rfl, by simpa [checkWord, decoded] using accepted⟩

private theorem cannotWrite {target : Target} {zero dest reg : BitVec 5}
    (allowed : writable target zero dest = true) (nonvolatile : reg.toNat ∉ callerSavedGP target) :
    ¬ (reg = dest ∧ dest ≠ zero) := by
  rintro ⟨rfl, nonzero⟩
  simp [writable, nonzero, nonvolatile] at allowed

private theorem rv64Body_sound (body : List RV64.Word)
    (accepted : body.all (checkWord RV64.decode rv64Dest .rv64 0#5) = true) (regs : RV64.Registers) :
    ∃ after, RV64.runWords body regs = some after ∧
      ∀ reg : RV64.Reg, reg.toNat ∉ callerSavedGP .rv64 → after reg = regs reg := by
  induction body generalizing regs with
  | nil => exact ⟨regs, rfl, fun _ _ => rfl⟩
  | cons head tail ih =>
    obtain ⟨headOK, tailOK⟩ := Bool.and_eq_true_iff.mp accepted
    obtain ⟨instruction, decoded, allowed⟩ := checkWord_sound _ _ _ _ _ headOK
    obtain ⟨after, ran, preserved⟩ := ih tailOK (RV64.execute instruction regs)
    refine ⟨after, by simpa [RV64.runWords, decoded] using ran, ?_⟩
    intro reg nonvolatile
    rw [preserved reg nonvolatile]
    have unchanged := cannotWrite allowed nonvolatile
    cases instruction <;> simp only [rv64Dest] at unchanged <;>
      simp [RV64.execute, RV64.write, unchanged]

private theorem aarch64Body_sound (body : List AArch64.Word)
    (accepted : body.all (checkWord AArch64.decode aarch64Dest .aarch64 31#5) = true)
    (regs : AArch64.Registers) :
    ∃ after, AArch64.runWords body regs = some after ∧
      ∀ reg : AArch64.Reg, reg.toNat ∉ callerSavedGP .aarch64 → after reg = regs reg := by
  induction body generalizing regs with
  | nil => exact ⟨regs, rfl, fun _ _ => rfl⟩
  | cons head tail ih =>
    obtain ⟨headOK, tailOK⟩ := Bool.and_eq_true_iff.mp accepted
    obtain ⟨instruction, decoded, allowed⟩ := checkWord_sound _ _ _ _ _ headOK
    obtain ⟨after, ran, preserved⟩ := ih tailOK (AArch64.execute instruction regs)
    refine ⟨after, by simpa [AArch64.runWords, decoded] using ran, ?_⟩
    intro reg nonvolatile
    rw [preserved reg nonvolatile]
    have unchanged := cannotWrite allowed nonvolatile
    cases instruction <;> simp only [aarch64Dest] at unchanged <;>
      simp only [AArch64.execute, AArch64.write, ite_eq_right unchanged]

theorem rv64LeafSafe_sound {words : List RV64.Word} (accepted : rv64LeafSafe words = true)
    (regs : RV64.Registers) :
    ∃ after, RV64.runWords words.dropLast regs = some after ∧
      ∀ reg : RV64.Reg, reg.toNat ∉ callerSavedGP .rv64 → after reg = regs reg :=
  rv64Body_sound _ (Bool.and_eq_true_iff.mp accepted).2 regs

theorem aarch64LeafSafe_sound {words : List AArch64.Word} (accepted : aarch64LeafSafe words = true)
    (regs : AArch64.Registers) :
    ∃ after, AArch64.runWords words.dropLast regs = some after ∧
      ∀ reg : AArch64.Reg, reg.toNat ∉ callerSavedGP .aarch64 → after reg = regs reg :=
  aarch64Body_sound _ (Bool.and_eq_true_iff.mp accepted).2 regs

/-- An A64 decoded arithmetic form never treats operand index 31 as zero.
    Both encoded register fields must be zero, excluding SP in either field. -/
theorem aarch64_addSub_uses_x0 {word : AArch64.Word} {subtract wide shifted : Bool} {imm : BitVec 12}
    (decoded : AArch64.decode word = some (.addSub subtract wide shifted imm)) :
    word.extractLsb' 0 10 = 0#10 := by
  unfold AArch64.decode at decoded
  dsimp only at decoded
  split at decoded
  · split at decoded <;> cases decoded
  · split at decoded
    · cases decoded
    · split at decoded
      · rename_i operands
        exact operands.2
      · cases decoded

/-- An ADD/SUB-immediate word with another operand, including an SP source
    or destination, cannot be accepted as a different decoded instruction. -/
theorem aarch64_rejects_other_immediate_operands (word : AArch64.Word)
    (arithmetic : word &&& 0x7f800000#32 = 0x11000000#32 ∨
      word &&& 0x7f800000#32 = 0x51000000#32)
    (notX0 : word.extractLsb' 0 10 ≠ 0#10) : AArch64.decode word = none := by
  have notMove : ¬ (word &&& 0x7f800000#32 = 0x52800000#32 ∨
      word &&& 0x7f800000#32 = 0x72800000#32) := by
    rcases arithmetic with add | sub
    · simp [add]
    · simp [sub]
  have bit : word.getLsbD 25 = false := by
    rcases arithmetic with add | sub
    · simpa using congrArg (fun bits : AArch64.Word => bits.getLsbD 25) add
    · simpa using congrArg (fun bits : AArch64.Word => bits.getLsbD 25) sub
  have notCopy : word &&& 0x7fe0ffe0#32 ≠ 0x2a0003e0#32 := by
    intro copy
    have set : word.getLsbD 25 = true := by
      simpa using congrArg (fun bits : AArch64.Word => bits.getLsbD 25) copy
    exact Bool.false_ne_true (bit.symm.trans set)
  unfold AArch64.decode
  dsimp only
  split
  · rename_i move
    exact False.elim (notMove move)
  · split
    · rename_i copy
      exact False.elim (notCopy copy)
    · split
      · rename_i operands
        exact False.elim (notX0 operands.2)
      · rfl

/-- Thread the real SP separately from the XZR slot in the register file.
    Every encoding handled by `AArch64.runWords` has no SP effect. -/
def aarch64RunWordsWithSP (words : List AArch64.Word) (regs : AArch64.Registers) (sp : AArch64.Value) :
    Option (AArch64.Registers × AArch64.Value) :=
  (AArch64.runWords words regs).map fun after => (after, sp)

theorem aarch64LeafSafe_preserves_sp {words : List AArch64.Word}
    (accepted : aarch64LeafSafe words = true) (regs : AArch64.Registers) (sp : AArch64.Value) :
    ∃ after, aarch64RunWordsWithSP words.dropLast regs sp = some (after, sp) ∧
      ∀ reg : AArch64.Reg, reg.toNat ∉ callerSavedGP .aarch64 → after reg = regs reg := by
  obtain ⟨after, ran, preserved⟩ := aarch64LeafSafe_sound accepted regs
  exact ⟨after, by simp [aarch64RunWordsWithSP, ran], preserved⟩

theorem rv64LeafSafe_preserves_sp {words : List RV64.Word} (accepted : rv64LeafSafe words = true)
    (regs : RV64.Registers) :
    ∃ after, RV64.runWords words.dropLast regs = some after ∧ after 2#5 = regs 2#5 := by
  obtain ⟨after, ran, preserved⟩ := rv64LeafSafe_sound accepted regs
  exact ⟨after, ran, preserved 2#5 (by decide)⟩

private theorem finishRun {words : List NativeLeaf.Word} {last : NativeLeaf.Word}
    (body : List NativeLeaf.Word → NativeLeaf.Registers → Option NativeLeaf.Registers)
    (finish : NativeLeaf.Word → NativeLeaf.Registers → Option NativeLeaf.Observation)
    {before after : NativeLeaf.Registers} (lastWord : words.getLast? = some last)
    (ran : body words.dropLast before = some after) :
    NativeLeaf.runLeaf body finish words before = finish last after := by
  obtain ⟨code, rfl⟩ := List.getLast?_eq_some_iff.mp lastWord
  simpa [NativeLeaf.runLeaf] using congrArg (fun state => state.bind (finish last)) ran

private theorem aligned_clears_low_bit {pc : NativeLeaf.Value} (aligned : NativeLeaf.aligned pc) :
    pc &&& ~~~(1#64) = pc := by
  have lowZero : pc &&& 1#64 = 0 := by
    calc
      pc &&& 1#64 = (pc &&& 3#64) &&& 1#64 := by rw [BitVec.and_assoc]; rfl
      _ = 0 := by rw [show pc &&& 3#64 = 0 from aligned]; rfl
  calc
    pc &&& ~~~(1#64) = (pc &&& 1#64) ||| (pc &&& ~~~(1#64)) := by simp [lowZero]
    _ = pc := by rw [← BitVec.and_or_distrib_left, BitVec.or_not_self, BitVec.and_allOnes]

/-- The checked leaf returns to its incoming RA and observes the same final
    register state used to establish preservation. -/
theorem rv64LeafSafe_returns {words : List RV64.Word} (accepted : rv64LeafSafe words = true)
    (regs : RV64.Registers) (aligned : NativeLeaf.aligned (RV64.read regs 1#5)) :
    ∃ after, RV64.runWords words.dropLast regs = some after ∧
      NativeLeaf.runLeaf RV64.runWords NativeLeaf.RV64Fixture.finish words regs =
        some (RV64.read regs 1#5, RV64.read after 10#5) ∧
      ∀ reg : RV64.Reg, reg.toNat ∉ callerSavedGP .rv64 → after reg = regs reg := by
  obtain ⟨after, ran, preserved⟩ := rv64LeafSafe_sound accepted regs
  have lastWord : words.getLast? = some NativeLeaf.RV64Fixture.ret :=
    beq_iff_eq.mp (Bool.and_eq_true_iff.mp accepted).1
  have ra : RV64.read after 1#5 = RV64.read regs 1#5 := by
    simpa [RV64.read] using preserved 1#5 (by decide)
  refine ⟨after, ran, ?_, preserved⟩
  rw [finishRun RV64.runWords NativeLeaf.RV64Fixture.finish lastWord ran]
  unfold NativeLeaf.RV64Fixture.finish
  rw [ra, aligned_clears_low_bit aligned]
  simp [aligned]

/-- The checked leaf returns to its incoming LR and observes the same final
    register state used to establish preservation. -/
theorem aarch64LeafSafe_returns {words : List AArch64.Word} (accepted : aarch64LeafSafe words = true)
    (regs : AArch64.Registers) (aligned : NativeLeaf.aligned (AArch64.read regs 30#5)) :
    ∃ after, AArch64.runWords words.dropLast regs = some after ∧
      NativeLeaf.runLeaf AArch64.runWords NativeLeaf.AArch64Fixture.finish words regs =
        some (AArch64.read regs 30#5, AArch64.read after 0#5) ∧
      ∀ reg : AArch64.Reg, reg.toNat ∉ callerSavedGP .aarch64 → after reg = regs reg := by
  obtain ⟨after, ran, preserved⟩ := aarch64LeafSafe_sound accepted regs
  have lastWord : words.getLast? = some NativeLeaf.AArch64Fixture.ret :=
    beq_iff_eq.mp (Bool.and_eq_true_iff.mp accepted).1
  have lr : AArch64.read after 30#5 = AArch64.read regs 30#5 := by
    simpa [AArch64.read] using preserved 30#5 (by decide)
  refine ⟨after, ran, ?_, preserved⟩
  rw [finishRun AArch64.runWords NativeLeaf.AArch64Fixture.finish lastWord ran]
  simp [NativeLeaf.AArch64Fixture.finish, lr, aligned]

end Dewdrop.NativeLeafRegisters
