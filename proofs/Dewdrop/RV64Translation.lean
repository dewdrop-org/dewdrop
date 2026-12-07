import Dewdrop.AxiomAudit
import Dewdrop.ELFText
import Dewdrop.NativeArtifactWords
import Dewdrop.ScalarParse

namespace Dewdrop.RV64Translation

open ScalarSource ScalarSourceText

/-!
Translation validation for straight-line RV64IM LP64D integer leaves (frameless
and framed). Up to 8 `U32` arguments arrive canonically sign-extended in `a0..a7`
(`x10..x17`), results return canonically in `a0` (`x10`), `x0` is hardwired to 0,
and `ra`/`sp`/`gp`/`tp`/`s0..s11` are preserved.
-/

abbrev Reg := BitVec 5
abbrev Word := BitVec 32
/-- `jalr x0, 0(ra)` (`ret`). -/
def retWord : Word := 0x00008067#32
def signExtend32 (x : UInt32) : UInt64 := UInt64.ofBitVec (x.toBitVec.signExtend 64)
def signExtend12 (imm : BitVec 12) : UInt64 := UInt64.ofBitVec (imm.signExtend 64)
def signExtend12Word (imm : BitVec 12) : UInt32 := UInt32.ofBitVec (imm.signExtend 32)
def luiWord (imm : BitVec 20) : UInt32 := UInt32.ofBitVec ((imm.zeroExtend 32) <<< 12)

inductive Instr where
  | addi (rd rs1 : Reg) (imm : BitVec 12) | addiw (rd rs1 : Reg) (imm : BitVec 12)
  | sltiu (rd rs1 : Reg) (imm : BitVec 12) | xori (rd rs1 : Reg) (imm : BitVec 12)
  | lui (rd : Reg) (imm : BitVec 20)
  | add (rd rs1 rs2 : Reg) | sub (rd rs1 rs2 : Reg) | slt (rd rs1 rs2 : Reg)
  | sltu (rd rs1 rs2 : Reg) | xor (rd rs1 rs2 : Reg)
  | addw (rd rs1 rs2 : Reg) | subw (rd rs1 rs2 : Reg) | mulw (rd rs1 rs2 : Reg)
  | ld (rd rs1 : Reg) (imm : BitVec 12) | sd (rs2 rs1 : Reg) (imm : BitVec 12)
  deriving DecidableEq, Repr

/-- Decode one RV64IM leaf-body word (rejecting `ret` and unknown encodings). -/
def decodeInstr (w : Word) : Option Instr :=
  let rd : Reg := w.extractLsb' 7 5; let rs1 : Reg := w.extractLsb' 15 5; let rs2 : Reg := w.extractLsb' 20 5
  let immI : BitVec 12 := w.extractLsb' 20 12; let immS : BitVec 12 := w.extractLsb' 25 7 ++ w.extractLsb' 7 5
  match (w.extractLsb' 0 7).toNat, (w.extractLsb' 12 3).toNat, (w.extractLsb' 25 7).toNat with
  | 3, 3, _ => some (.ld rd rs1 immI) | 19, 0, _ => some (.addi rd rs1 immI)
  | 19, 3, _ => some (.sltiu rd rs1 immI) | 19, 4, _ => some (.xori rd rs1 immI)
  | 27, 0, _ => some (.addiw rd rs1 immI) | 35, 3, _ => some (.sd rs2 rs1 immS)
  | 51, 0, 0 => some (.add rd rs1 rs2) | 51, 0, 32 => some (.sub rd rs1 rs2)
  | 51, 2, 0 => some (.slt rd rs1 rs2) | 51, 3, 0 => some (.sltu rd rs1 rs2)
  | 51, 4, 0 => some (.xor rd rs1 rs2) | 55, _, _ => some (.lui rd (w.extractLsb' 12 20))
  | 59, 0, 0 => some (.addw rd rs1 rs2) | 59, 0, 32 => some (.subw rd rs1 rs2)
  | 59, 0, 1 => some (.mulw rd rs1 rs2) | _, _, _ => none

/-- Decode a complete RV64 leaf symbol slice ending with `jalr x0, 0(ra)`. -/
def decodeFunction (bytes : List UInt8) : Option (List Instr) :=
  (NativeArtifactWords.decodeWords bytes).bind fun words =>
    match words.reverse with
    | last :: revBody => if last == retWord then revBody.reverse.mapM decodeInstr else none
    | [] => none

/-- Concrete RV64IM machine state (`x0` hardwired to 0 via `readReg`/`writeReg`). -/
structure State where
  regs : Reg → UInt64
  mem : UInt64 → UInt64

def readReg (regs : Reg → UInt64) (r : Reg) : UInt64 := if r = 0#5 then 0 else regs r
def writeReg (regs : Reg → UInt64) (rd : Reg) (value : UInt64) : Reg → UInt64 :=
  fun r => if r = rd ∧ rd ≠ 0#5 then value else regs r
def writeMem (mem : UInt64 → UInt64) (addr value : UInt64) : UInt64 → UInt64 :=
  fun a => if a = addr then value else mem a
def aligned4 (addr : UInt64) : Prop := (addr &&& 3) = 0
def aligned8 (addr : UInt64) : Prop := (addr &&& 7) = 0
instance (addr : UInt64) : Decidable (aligned4 addr) := inferInstanceAs (Decidable (_ = _))
instance (addr : UInt64) : Decidable (aligned8 addr) := inferInstanceAs (Decidable (_ = _))

/-- Architectural single-step semantics with 8-byte alignment for `ld`/`sd`. -/
def step (state : State) (instr : Instr) : Option State :=
  let get := readReg state.regs; let put rd val := some { state with regs := writeReg state.regs rd val }
  match instr with
  | .addi rd rs1 imm => put rd (get rs1 + signExtend12 imm)
  | .addiw rd rs1 imm => put rd (signExtend32 (get rs1 + signExtend12 imm).toUInt32)
  | .sltiu rd rs1 imm => put rd (if get rs1 < signExtend12 imm then 1 else 0)
  | .xori rd rs1 imm => put rd (get rs1 ^^^ signExtend12 imm)
  | .lui rd imm => put rd (signExtend32 (luiWord imm))
  | .add rd rs1 rs2 => put rd (get rs1 + get rs2)
  | .sub rd rs1 rs2 => put rd (get rs1 - get rs2)
  | .slt rd rs1 rs2 => put rd (if (get rs1).toBitVec.slt (get rs2).toBitVec then 1 else 0)
  | .sltu rd rs1 rs2 => put rd (if get rs1 < get rs2 then 1 else 0)
  | .xor rd rs1 rs2 => put rd (get rs1 ^^^ get rs2)
  | .addw rd rs1 rs2 => put rd (signExtend32 ((get rs1).toUInt32 + (get rs2).toUInt32))
  | .subw rd rs1 rs2 => put rd (signExtend32 ((get rs1).toUInt32 - (get rs2).toUInt32))
  | .mulw rd rs1 rs2 => put rd (signExtend32 ((get rs1).toUInt32 * (get rs2).toUInt32))
  | .ld rd rs1 imm =>
    let addr := get rs1 + signExtend12 imm; if (addr &&& 7) == 0 then put rd (state.mem addr) else none
  | .sd rs2 rs1 imm =>
    let addr := get rs1 + signExtend12 imm
    if (addr &&& 7) == 0 then some { state with mem := writeMem state.mem addr (get rs2) } else none

def runBody : List Instr → State → Option State
  | [], state => some state | i :: rest, state => (step state i).bind (runBody rest)

structure ReturnObservation where
  pc : UInt64
  sp : UInt64
  a0 : UInt64
  deriving DecidableEq, Repr

/-- Final `jalr x0, 0(ra)` transfer: clears bit 0 of `ra`, checks 4-byte alignment. -/
def finishReturn (state : State) : Option ReturnObservation :=
  let target := readReg state.regs 1#5 &&& ~~~(1 : UInt64)
  if (target &&& 3) == 0 then some ⟨target, readReg state.regs 2#5, readReg state.regs 10#5⟩ else none
def runFunctionState (initial : State) (bytes : List UInt8) : Option State :=
  (decodeFunction bytes).bind (runBody · initial)
def runFunction (initial : State) (bytes : List UInt8) : Option UInt64 :=
  (runFunctionState initial bytes).map (readReg ·.regs 10#5)
def runReturning (initial : State) (bytes : List UInt8) : Option ReturnObservation :=
  (runFunctionState initial bytes).bind finishReturn

/-! ### Bitvector lemmas for LP64D sign-extended 32-bit values -/

/-- Sign extension from 32 to 64 bits strictly preserves unsigned ordering. -/
theorem signExtend32_lt_iff (a b : BitVec 32) : (a.signExtend 64 < b.signExtend 64) ↔ (a < b) := by
  simp only [BitVec.lt_def, BitVec.toNat_signExtend, BitVec.toNat_setWidth, BitVec.msb_eq_decide]
  have := a.isLt; have := b.isLt
  by_cases ha : 2147483648 ≤ a.toNat <;> by_cases hb : 2147483648 ≤ b.toNat <;> simp [ha, hb] <;> omega

theorem signExtend32_lt_iff_u32 (a b : UInt32) : (signExtend32 a < signExtend32 b) ↔ (a < b) :=
  signExtend32_lt_iff a.toBitVec b.toBitVec

theorem signExtend32_toUInt32 (x : UInt32) : (signExtend32 x).toUInt32 = x := by
  apply UInt32.eq_of_toBitVec_eq; apply BitVec.eq_of_getLsbD_eq_iff.mpr; intro i hi
  simp only [UInt64.toBitVec_toUInt32, signExtend32, BitVec.getLsbD_setWidth,
    BitVec.getLsbD_signExtend, hi, show i < 64 by omega, decide_true, Bool.true_and, ↓reduceIte]

theorem signExtend32_injective {a b : UInt32} (h : signExtend32 a = signExtend32 b) : a = b := by
  simpa only [signExtend32_toUInt32] using congrArg UInt64.toUInt32 h

theorem signExtend32_xor (a b : UInt32) : signExtend32 a ^^^ signExtend32 b = signExtend32 (a ^^^ b) := by
  apply UInt64.eq_of_toBitVec_eq; apply BitVec.eq_of_getLsbD_eq_iff.mpr; intro i hi
  simp only [UInt64.toBitVec_xor, signExtend32, UInt64.toBitVec_ofBitVec, UInt32.toBitVec_xor,
    BitVec.getLsbD_xor, BitVec.getLsbD_signExtend, hi, decide_true, Bool.true_and]
  by_cases h : i < 32 <;> simp [h, BitVec.msb_xor]

theorem signExtend12_eq_signExtend32 (imm : BitVec 12) :
    signExtend12 imm = signExtend32 (signExtend12Word imm) := by
  apply UInt64.eq_of_toBitVec_eq; apply BitVec.eq_of_getLsbD_eq_iff.mpr; intro i hi
  simp only [signExtend12, signExtend32, signExtend12Word, UInt64.toBitVec_ofBitVec,
    UInt32.toBitVec_ofBitVec, BitVec.getLsbD_signExtend, hi, decide_true, Bool.true_and]
  by_cases h : i < 32
  · simp [h]
  · have hMsb : (imm.signExtend 32).msb = imm.msb := by
      rw [BitVec.msb_eq_getLsbD_last, BitVec.getLsbD_signExtend]; simp [BitVec.msb_eq_getLsbD_last]
    simp [h, show ¬ i < 12 by omega, hMsb]

theorem signExtend32_addiw (v : UInt64) (imm : BitVec 12) :
    signExtend32 (v + signExtend12 imm).toUInt32 = signExtend32 (v.toUInt32 + signExtend12Word imm) := by
  rw [UInt64.toUInt32_add, signExtend12_eq_signExtend32, signExtend32_toUInt32]

private theorem signExtend32_zero : signExtend32 0 = 0 := by decide
private theorem signExtend32_one : signExtend32 1 = 1 := by decide
private theorem aligned8_add {a b : UInt64} (ha : aligned8 a) (hb : aligned8 b) : aligned8 (a + b) := by
  have m : ∀ x : UInt64, aligned8 x ↔ x.toNat % 8 = 0 := fun x => by
    rw [aligned8, ← UInt64.toNat_inj, UInt64.toNat_and, UInt64.toNat_zero]; exact Nat.and_two_pow_sub_one_eq_mod x.toNat 3 ▸ Iff.rfl
  rw [m] at ha hb ⊢; rw [UInt64.toNat_add]; have := Nat.mod_mod_of_dvd (a.toNat + b.toNat) (show 8 ∣ 2 ^ 64 by decide); omega
private theorem aligned4_clears_low_bit {pc : UInt64} (ok : aligned4 pc) : pc &&& ~~~(1 : UInt64) = pc := by
  apply UInt64.eq_of_toBitVec_eq
  have h0 : pc.toBitVec &&& 3#64 = 0#64 := congrArg UInt64.toBitVec ok
  have h1 : pc.toBitVec &&& 1#64 = 0#64 := by
    rw [show (1#64 : BitVec 64) = 3#64 &&& 1#64 by rfl, ← BitVec.and_assoc, h0]; rfl
  change pc.toBitVec &&& ~~~1#64 = pc.toBitVec
  rw [← BitVec.zero_or (x := pc.toBitVec &&& ~~~1#64), ← h1, ← BitVec.and_or_distrib_left, BitVec.or_not_self, BitVec.and_allOnes]
private theorem u64_sub_eq_iff {sp a off : UInt64} : a = sp + off ↔ off = a - sp :=
  ⟨fun h => h ▸ UInt64.eq_of_toBitVec_eq (by change off.toBitVec = sp.toBitVec + off.toBitVec - sp.toBitVec; rw [BitVec.add_comm, BitVec.add_sub_cancel]),
   fun h => h ▸ UInt64.eq_of_toBitVec_eq (by change a.toBitVec = sp.toBitVec + (a.toBitVec - sp.toBitVec); rw [BitVec.add_comm, BitVec.sub_add_cancel])⟩
private theorem frameOffset_in_bounds {sp off : UInt64} {depth : Nat}
    (hneg : off ≠ 0) (hbound : (0 - off).toNat ≤ depth) (hroom : depth ≤ sp.toNat) :
    sp.toNat - depth ≤ (sp + off).toNat ∧ (sp + off).toNat < sp.toNat := by
  have hSub : sp + off = sp - (0 - off) := UInt64.eq_of_toBitVec_eq (by simp)
  have hPos : 0 < (0 - off).toNat := Nat.pos_of_ne_zero fun hz => hneg <| by
    have h1 := congrArg (· + off) (UInt64.toNat.inj hz : (0 : UInt64) - off = 0)
    rw [UInt64.sub_add_cancel, UInt64.zero_add] at h1; exact h1.symm
  rw [hSub, UInt64.toNat_sub_of_le _ _ (UInt64.le_iff_toNat_le.mpr (Nat.le_trans hbound hroom))]; omega

/-! ### LP64D ABI arguments and preserved registers -/

def argumentRegister (index : Nat) : Reg := BitVec.ofNat 5 (10 + index)
private def argumentIndex (reg : Reg) : Option Nat :=
  if 10 ≤ reg.toNat ∧ reg.toNat < 18 then some (reg.toNat - 10) else none
private theorem argumentIndex_register {index : Nat} (bound : index < 8) :
    argumentIndex (argumentRegister index) = some index := by
  have hNat : (argumentRegister index).toNat = 10 + index := by simp only [argumentRegister, BitVec.toNat_ofNat]; omega
  simp [argumentIndex, hNat, show 10 ≤ 10 + index ∧ 10 + index < 18 by omega]
private theorem argumentRegister_ne_zero {index : Nat} (bound : index < 8) :
    argumentRegister index ≠ 0#5 := fun h => by
  have := congrArg BitVec.toNat h; simp only [argumentRegister, BitVec.toNat_ofNat] at this; omega
/-- Non-caller-saved, non-zero GP registers: `ra`, `sp`, `gp`, `tp`, `s0..s11`. -/
def preservedRegList : List Reg :=
  [1#5, 2#5, 3#5, 4#5, 8#5, 9#5, 18#5, 19#5, 20#5, 21#5, 22#5, 23#5, 24#5, 25#5, 26#5, 27#5]
def preservedReg (reg : Reg) : Bool := preservedRegList.contains reg
def canonicalWord (value : UInt64) : Prop := signExtend32 value.toUInt32 = value
def canonicalArgs (arity : Nat) (initial : State) : Prop :=
  ∀ index, index < arity → canonicalWord (readReg initial.regs (argumentRegister index))
def sourceArguments (arity : Nat) (initial : State) : Env arity :=
  Vector.ofFn fun index => (readReg initial.regs (argumentRegister index.val)).toUInt32
def observeArguments (decl : Declaration) (arguments : Env decl.arity.val) : Option UInt64 :=
  (ScalarSource.eval arguments decl.body).toOption.map (fun v => signExtend32 (encodeValue (ty := decl.result) v))
def observeSource (decl : Declaration) (initial : State) : Option UInt64 :=
  observeArguments decl (sourceArguments decl.arity.val initial)
def withSourceArguments (initial : State) (arguments : Env arity) : State :=
  { initial with regs := fun reg => match argumentIndex reg with
      | some index => if bound : index < arity then signExtend32 arguments[index] else initial.regs reg
      | none => initial.regs reg }

theorem canonicalArgs_withSourceArguments (initial : State) (arguments : Env arity)
    (bound : arity ≤ 8) : canonicalArgs arity (withSourceArguments initial arguments) := fun _ h => by
  have idx8 := Nat.lt_of_lt_of_le h bound
  simp only [canonicalWord, readReg, argumentRegister_ne_zero idx8, ↓reduceIte, withSourceArguments,
    argumentIndex_register idx8, dite_eq_left h, signExtend32_toUInt32]

theorem sourceArguments_withSourceArguments (initial : State) (arguments : Env arity)
    (bound : arity ≤ 8) : sourceArguments arity (withSourceArguments initial arguments) = arguments := by
  ext _ h; have idx8 := Nat.lt_of_lt_of_le h bound
  simp only [sourceArguments, Vector.getElem_ofFn, readReg, argumentRegister_ne_zero idx8,
    ↓reduceIte, withSourceArguments, argumentIndex_register idx8, dite_eq_left h, signExtend32_toUInt32]

/-! ### Symbolic terms and executor -/

private def flagWord (flag : Bool) : UInt32 := if flag then 1 else 0
private inductive Op where | add | sub | mul | xor | below | eq | ne | le deriving DecidableEq
private def Op.eval : Op → UInt32 → UInt32 → UInt32
  | .add, l, r => l + r | .sub, l, r => l - r | .mul, l, r => l * r | .xor, l, r => l ^^^ r
  | .below, l, r => flagWord (decide (l < r)) | .eq, l, r => flagWord (decide (l = r))
  | .ne, l, r => flagWord (decide (l ≠ r)) | .le, l, r => flagWord (decide (l ≤ r))
private inductive Term where
  | input (reg : Reg) | literal (value : UInt32) | binary (op : Op) (left right : Term) deriving DecidableEq
private def Term.eval (initial : State) : Term → UInt32
  | .input reg => (readReg initial.regs reg).toUInt32 | .literal v => v
  | .binary op l r => op.eval (l.eval initial) (r.eval initial)
private def paired (op : Term → Term → Term) (left right : Option Term) : Option Term :=
  left.bind fun l => right.map (op l)

private theorem xor_zero_iff (a b : UInt32) : (a ^^^ b = 0) ↔ a = b :=
  ⟨fun h => UInt32.eq_of_toBitVec_eq (by simpa [BitVec.xor_assoc] using congrArg (· ^^^ b.toBitVec) (congrArg UInt32.toBitVec h)),
   fun h => h ▸ UInt32.eq_of_toBitVec_eq BitVec.xor_self⟩
private theorem zero_lt_u32_iff (x : UInt32) : ((0 : UInt32) < x) ↔ x ≠ 0 := by
  rw [UInt32.lt_iff_toNat_lt, UInt32.toNat_zero, ne_eq, ← UInt32.toNat_inj, UInt32.toNat_zero]; omega
private theorem lt_one_u32_iff (x : UInt32) : (x < (1 : UInt32)) ↔ x = 0 := by
  rw [UInt32.lt_iff_toNat_lt, ← UInt32.toNat_inj, UInt32.toNat_zero]; change x.toNat < 1 ↔ _; omega
private theorem signExtend32_lt_flag (a b : UInt32) :
    (if signExtend32 a < signExtend32 b then (1 : UInt64) else 0) = signExtend32 (flagWord (decide (a < b))) := by
  by_cases h : a < b <;> simp [h, signExtend32_lt_iff_u32, flagWord, signExtend32_one, signExtend32_zero]

private def addTerm (t : Term) (c : UInt32) : Term :=
  if c == 0 then t else match t with | .literal v => .literal (v + c) | _ => .binary .add t (.literal c)
private theorem addTerm_eval (initial : State) (t : Term) (c : UInt32) :
    (addTerm t c).eval initial = t.eval initial + c := by
  unfold addTerm; by_cases hc : c = 0
  · subst hc; simp
  · simp only [beq_false_of_ne hc, Bool.false_eq_true, ↓reduceIte]; cases t <;> rfl
private def sltuTerm : Term → Term → Term
  | .literal 0, .binary .xor a b => .binary .ne a b
  | .literal 0, a => .binary .ne a (.literal 0) | l, r => .binary .below l r
private theorem sltuTerm_eval (initial : State) (l r : Term) :
    (sltuTerm l r).eval initial = flagWord (decide (l.eval initial < r.eval initial)) := by
  unfold sltuTerm; split
  · simp only [Term.eval, Op.eval, zero_lt_u32_iff, ne_eq, xor_zero_iff]
  · simp only [Term.eval, Op.eval, zero_lt_u32_iff]; rfl
  · rfl
private def sltiuTerm : Term → BitVec 12 → Term
  | .binary .xor a b, 1#12 => .binary .eq a b
  | t, 1#12 => .binary .eq t (.literal 0) | t, imm => .binary .below t (.literal (signExtend12Word imm))
private theorem sltiuTerm_eval (initial : State) (t : Term) (imm : BitVec 12) :
    (sltiuTerm t imm).eval initial = flagWord (decide (t.eval initial < signExtend12Word imm)) := by
  unfold sltiuTerm; split
  · simp only [Term.eval, Op.eval, show signExtend12Word 1#12 = 1 by decide, lt_one_u32_iff, xor_zero_iff]
  · simp only [Term.eval, Op.eval, show signExtend12Word 1#12 = 1 by decide, lt_one_u32_iff]; rfl
  · rfl
private def xoriTerm : Term → UInt32 → Term
  | .binary .below a b, 1 => .binary .le b a | t, c => .binary .xor t (.literal c)
private theorem xoriTerm_eval (initial : State) (t : Term) (c : UInt32) :
    (xoriTerm t c).eval initial = t.eval initial ^^^ c := by
  unfold xoriTerm; split
  · rename_i a b
    have hle : (b.eval initial ≤ a.eval initial) ↔ ¬ (a.eval initial < b.eval initial) := by
      rw [UInt32.le_iff_toNat_le, UInt32.lt_iff_toNat_lt]; omega
    by_cases hlt : a.eval initial < b.eval initial <;> simp [Term.eval, Op.eval, hlt, hle, flagWord]
  · rfl

/-- Structural term equivalence allowing `x + (-c)` to match `x - c`. -/
private def termsMatch : Term → Term → Bool
  | .input r1, .input r2 => r1 == r2 | .literal v1, .literal v2 => v1 == v2
  | .binary .add l1 (.literal c), .binary .sub l2 (.literal c') => termsMatch l1 l2 && (c == (0 : UInt32) - c')
  | .binary op1 l1 r1, .binary op2 l2 r2 => op1 == op2 && termsMatch l1 l2 && termsMatch r1 r2
  | _, _ => false
private theorem termsMatch_sound (initial : State) (a b : Term) (h : termsMatch a b = true) :
    a.eval initial = b.eval initial := by
  unfold termsMatch at h; split at h
  · simp_all [Term.eval]
  · simp_all [Term.eval]
  · simp only [Bool.and_eq_true, beq_iff_eq] at h
    simp only [Term.eval, Op.eval, termsMatch_sound initial _ _ h.1, h.2]
    exact UInt32.eq_of_toBitVec_eq (by change _ + (0#32 - _) = _ - _; simp [BitVec.sub_eq_add_neg])
  · simp only [Bool.and_eq_true, beq_iff_eq] at h; obtain ⟨⟨rfl, hl⟩, hr⟩ := h
    simp only [Term.eval, termsMatch_sound initial _ _ hl, termsMatch_sound initial _ _ hr]
  · cases h

private inductive SymVal where
  | incoming (reg : Reg) | spOffset (offset : UInt64) | canonical (term : Term) | unknown deriving DecidableEq
private def SymVal.Refines (initial : State) : SymVal → UInt64 → Prop
  | .incoming reg, actual => actual = readReg initial.regs reg
  | .spOffset offset, actual => actual = readReg initial.regs 2#5 + offset
  | .canonical term, actual => actual = signExtend32 (term.eval initial)
  | .unknown, _ => True
private def SymVal.toWord : SymVal → Option Term
  | .canonical term => some term | .incoming reg => some (.input reg) | _ => none
private def SymVal.toCanonical (arity : Nat) : SymVal → Option Term
  | .canonical term => some term
  | .incoming reg => (argumentIndex reg).bind fun i => if i < arity then some (.input reg) else none
  | _ => none
private def SymVal.asSpOffset : SymVal → Option UInt64 | .spOffset off => some off | _ => none
private def ofOptTerm : Option Term → SymVal | some t => .canonical t | none => .unknown

private theorem SymVal.toWord_sound {initial : State} {sv : SymVal} {actual : UInt64} {t : Term}
    (ref : sv.Refines initial actual) (ok : sv.toWord = some t) : actual.toUInt32 = t.eval initial := by
  cases sv <;> cases ok; · rw [ref]; rfl
  · rw [ref, signExtend32_toUInt32]
private theorem SymVal.toCanonical_sound {arity : Nat} {initial : State} {sv : SymVal}
    {actual : UInt64} {t : Term} (can : canonicalArgs arity initial) (ref : sv.Refines initial actual)
    (ok : sv.toCanonical arity = some t) : actual = signExtend32 (t.eval initial) := by
  cases sv with
  | canonical _ => cases ok; exact ref
  | incoming reg =>
    obtain ⟨_, hIdx, hIf⟩ := Option.bind_eq_some_iff.mp ok; split at hIf <;> try cases hIf
    rename_i hLt; unfold argumentIndex at hIdx; split at hIdx <;> try cases hIdx
    have hReg : reg = argumentRegister (reg.toNat - 10) := BitVec.eq_of_toNat_eq (by simp [argumentRegister]; omega)
    rw [ref, hReg]; exact (can _ hLt).symm
  | spOffset _ | unknown => cases ok
private theorem SymVal.asSpOffset_sound {initial : State} {sv : SymVal} {actual offset : UInt64}
    (ref : sv.Refines initial actual) (ok : sv.asSpOffset = some offset) :
    actual = readReg initial.regs 2#5 + offset := by cases sv <;> cases ok; exact ref

private def slotDepth : List (UInt64 × SymVal) → Nat
  | [] => 0 | (off, _) :: rest => max (0 - off).toNat (slotDepth rest)
private theorem mem_le_slotDepth {s : List (UInt64 × SymVal)} {p : UInt64 × SymVal} (h : p ∈ s) :
    (0 - p.1).toNat ≤ slotDepth s := by
  induction s with
  | nil => cases h
  | cons _ _ ih =>
    rcases List.mem_cons.mp h with rfl | h
    · exact Nat.le_max_left _ _
    · exact Nat.le_trans (ih h) (Nat.le_max_right _ _)

private structure Symbolic where
  regs : Reg → SymVal
  slots : List (UInt64 × SymVal)
private def Symbolic.initial : Symbolic := ⟨fun r => if r = 2#5 then .spOffset 0 else .incoming r, []⟩
private def Symbolic.read (state : Symbolic) (r : Reg) : SymVal :=
  if r = 0#5 then .canonical (.literal 0) else state.regs r
private def Symbolic.write (state : Symbolic) (rd : Reg) (value : SymVal) : Symbolic :=
  if rd = 0#5 then state else { state with regs := fun r => if r = rd then value else state.regs r }
private def validFrameOffset (off : UInt64) : Bool :=
  (off &&& 7) == 0 && off != 0 && (0 - off).toNat ≤ 65536

private def Symbolic.step (arity : Nat) (state : Symbolic) : Instr → Option Symbolic
  | .addi rd rs1 imm => some <| state.write rd <|
      if rs1 = 0#5 then .canonical (.literal (signExtend12Word imm))
      else if imm = 0#12 then state.read rs1
      else match (state.read rs1).asSpOffset with
        | some baseOff => .spOffset (baseOff + signExtend12 imm) | none => .unknown
  | .addiw rd rs1 imm => some <| state.write rd <| ofOptTerm ((state.read rs1).toWord.map (addTerm · (signExtend12Word imm)))
  | .sltiu rd rs1 imm => some <| state.write rd <| ofOptTerm (((state.read rs1).toCanonical arity).map (sltiuTerm · imm))
  | .xori rd rs1 imm => some <| state.write rd <| ofOptTerm (((state.read rs1).toCanonical arity).map (xoriTerm · (signExtend12Word imm)))
  | .lui rd imm => some <| state.write rd (.canonical (.literal (luiWord imm)))
  | .add rd _ _ | .sub rd _ _ | .slt rd _ _ => some <| state.write rd .unknown
  | .sltu rd rs1 rs2 => some <| state.write rd <| ofOptTerm (paired sltuTerm ((state.read rs1).toCanonical arity) ((state.read rs2).toCanonical arity))
  | .xor rd rs1 rs2 => some <| state.write rd <| ofOptTerm (paired (.binary .xor) ((state.read rs1).toCanonical arity) ((state.read rs2).toCanonical arity))
  | .addw rd rs1 rs2 => some <| state.write rd <| ofOptTerm (paired (.binary .add) (state.read rs1).toWord (state.read rs2).toWord)
  | .subw rd rs1 rs2 => some <| state.write rd <| ofOptTerm (paired (.binary .sub) (state.read rs1).toWord (state.read rs2).toWord)
  | .mulw rd rs1 rs2 => some <| state.write rd <| ofOptTerm (paired (.binary .mul) (state.read rs1).toWord (state.read rs2).toWord)
  | .ld rd rs1 imm => (state.read rs1).asSpOffset.bind fun baseOff =>
      if ((baseOff + signExtend12 imm) &&& 7) == 0 then
        (state.slots.find? (·.1 == baseOff + signExtend12 imm)).map (fun p => state.write rd p.2) else none
  | .sd rs2 rs1 imm => (state.read rs1).asSpOffset.bind fun baseOff =>
      if validFrameOffset (baseOff + signExtend12 imm) then
        some { state with slots := (baseOff + signExtend12 imm, state.read rs2) :: state.slots } else none

private def Symbolic.run (arity : Nat) : List Instr → Symbolic → Option Symbolic
  | [], state => some state | i :: rest, state => (state.step arity i).bind (Symbolic.run arity rest)
private theorem Symbolic.write_slots (sym : Symbolic) (rd : Reg) (val : SymVal) :
    (sym.write rd val).slots = sym.slots := by by_cases z : rd = 0#5 <;> simp [Symbolic.write, z]

private theorem Symbolic.run_slots_mono {arity : Nat} {code : List Instr} {sym sym' : Symbolic}
    (ran : Symbolic.run arity code sym = some sym') (ne : sym.slots.isEmpty = false) :
    sym'.slots.isEmpty = false := by
  induction code generalizing sym with
  | nil => cases ran; exact ne
  | cons i _ ih =>
    obtain ⟨_, hS, hR⟩ := Option.bind_eq_some_iff.mp ran; apply ih hR
    cases i <;> simp only [Symbolic.step] at hS
    case ld => obtain ⟨_, _, h⟩ := Option.bind_eq_some_iff.mp hS; split at h <;> try cases h
               obtain ⟨_, _, rfl⟩ := Option.map_eq_some_iff.mp h; rw [Symbolic.write_slots]; exact ne
    case sd => obtain ⟨_, _, h⟩ := Option.bind_eq_some_iff.mp hS; split at h <;> cases h; rfl
    all_goals cases hS; rw [Symbolic.write_slots]; exact ne

private structure Symbolic.Refines (initial : State) (sym : Symbolic) (machine : State) : Prop where
  regs : ∀ r : Reg, (sym.read r).Refines initial (readReg machine.regs r)
  mem : ∀ addr : UInt64,
    match sym.slots.find? (·.1 == addr - readReg initial.regs 2#5) with
    | some p => p.2.Refines initial (machine.mem addr) | none => machine.mem addr = initial.mem addr
  validSlots : ∀ p ∈ sym.slots, p.1 ≠ 0 ∧ aligned8 p.1

private theorem Symbolic.initial_refines (initial : State) : Symbolic.initial.Refines initial initial :=
  ⟨fun r => by
    by_cases z : r = 0#5
    · subst z; simp [Symbolic.read, SymVal.Refines, readReg, Term.eval, signExtend32_zero]
    · by_cases sp : r = 2#5 <;> simp [Symbolic.read, Symbolic.initial, z, sp, SymVal.Refines],
   fun _ => rfl, fun _ h => by cases h⟩

private theorem Symbolic.write_refines {initial machine : State} {sym : Symbolic} {rd : Reg}
    {sv : SymVal} {actual : UInt64} (ref : sym.Refines initial machine) (valRef : sv.Refines initial actual) :
    (sym.write rd sv).Refines initial { machine with regs := writeReg machine.regs rd actual } := by
  by_cases rdz : rd = 0#5
  · subst rdz; simpa [Symbolic.write, show writeReg machine.regs 0#5 actual = machine.regs from funext fun _ => by simp [writeReg]] using ref
  · simp only [Symbolic.write, rdz, ↓reduceIte]; refine ⟨fun r => ?_, ref.mem, ref.validSlots⟩
    by_cases z : r = 0#5
    · subst z; simp [Symbolic.read, SymVal.Refines, readReg, Term.eval, signExtend32_zero]
    · by_cases eq : r = rd
      · subst eq; simpa [Symbolic.read, readReg, writeReg, z] using valRef
      · simpa [Symbolic.read, readReg, writeReg, z, eq] using ref.regs r

private theorem writeMap {initial machine : State} {sym : Symbolic} {rd : Reg} {ot : Option Term}
    {f : Term → Term} {actual : UInt64} (ref : sym.Refines initial machine)
    (h : ∀ t, ot = some t → actual = signExtend32 ((f t).eval initial)) :
    ∃ m', some { machine with regs := writeReg machine.regs rd actual } = some m' ∧
      (sym.write rd (ofOptTerm (ot.map f))).Refines initial m' :=
  ⟨_, rfl, Symbolic.write_refines ref (by cases ot with | none => trivial | some t => exact h t rfl)⟩
private theorem writePair {initial machine : State} {sym : Symbolic} {rd : Reg} {a b : Option Term}
    {f : Term → Term → Term} {actual : UInt64} (ref : sym.Refines initial machine)
    (h : ∀ l r, a = some l → b = some r → actual = signExtend32 ((f l r).eval initial)) :
    ∃ m', some { machine with regs := writeReg machine.regs rd actual } = some m' ∧
      (sym.write rd (ofOptTerm (paired f a b))).Refines initial m' :=
  ⟨_, rfl, Symbolic.write_refines ref (by cases a with | none => trivial | some l => cases b with | none => trivial | some r => exact h l r rfl rfl)⟩
private theorem frameAddr_sound {initial machine : State} {sym : Symbolic} {rs1 : Reg}
    {imm : BitVec 12} {baseOff : UInt64} (ref : sym.Refines initial machine)
    (hBase : (sym.read rs1).asSpOffset = some baseOff) (hSp : aligned8 (readReg initial.regs 2#5))
    (hOff : aligned8 (baseOff + signExtend12 imm)) :
    let a := readReg machine.regs rs1 + signExtend12 imm
    a = readReg initial.regs 2#5 + (baseOff + signExtend12 imm) ∧ ((a &&& 7) == 0) = true := by
  have hEq : readReg machine.regs rs1 + signExtend12 imm = readReg initial.regs 2#5 + (baseOff + signExtend12 imm) := by
    rw [SymVal.asSpOffset_sound (ref.regs rs1) hBase, UInt64.add_assoc]
  exact ⟨hEq, beq_iff_eq.mpr (hEq ▸ aligned8_add hSp hOff)⟩

private theorem Symbolic.step_sound {arity : Nat} {initial machine : State}
    {sym sym' : Symbolic} {instr : Instr} (canonical : canonicalArgs arity initial)
    (spOk : sym'.slots.isEmpty = false → aligned8 (readReg initial.regs 2#5))
    (ref : sym.Refines initial machine) (stepped : sym.step arity instr = some sym') :
    ∃ machine', RV64Translation.step machine instr = some machine' ∧ sym'.Refines initial machine' := by
  cases instr with
  | addi _ rs1 imm =>
    cases stepped; refine ⟨_, rfl, Symbolic.write_refines ref ?_⟩
    by_cases hZ : rs1 = 0#5
    · subst hZ; simpa [SymVal.Refines, readReg, Term.eval] using signExtend12_eq_signExtend32 imm
    · by_cases hI : imm = 0#12
      · subst hI; simpa [hZ, show signExtend12 0#12 = 0 by decide] using ref.regs rs1
      · simp only [hZ, hI, ↓reduceIte]
        cases hOff : (sym.read rs1).asSpOffset with
        | none => trivial | some _ => simp only [SymVal.Refines]; rw [SymVal.asSpOffset_sound (ref.regs rs1) hOff, UInt64.add_assoc]
  | addiw _ rs1 _ => cases stepped; exact writeMap ref fun _ h => by rw [signExtend32_addiw, SymVal.toWord_sound (ref.regs rs1) h, addTerm_eval]
  | sltiu _ rs1 _ => cases stepped; exact writeMap ref fun _ h => by rw [SymVal.toCanonical_sound canonical (ref.regs rs1) h, signExtend12_eq_signExtend32, sltiuTerm_eval, signExtend32_lt_flag]
  | xori _ rs1 _ => cases stepped; exact writeMap ref fun _ h => by rw [SymVal.toCanonical_sound canonical (ref.regs rs1) h, signExtend12_eq_signExtend32, signExtend32_xor, xoriTerm_eval]
  | lui _ _ => cases stepped; exact ⟨_, rfl, Symbolic.write_refines ref rfl⟩
  | add _ _ _ | sub _ _ _ | slt _ _ _ => cases stepped; exact ⟨_, rfl, Symbolic.write_refines ref trivial⟩
  | sltu _ rs1 rs2 => cases stepped; exact writePair ref fun _ _ hl hr => by rw [SymVal.toCanonical_sound canonical (ref.regs rs1) hl, SymVal.toCanonical_sound canonical (ref.regs rs2) hr, sltuTerm_eval, signExtend32_lt_flag]
  | xor _ rs1 rs2 => cases stepped; exact writePair ref fun _ _ hl hr => by rw [SymVal.toCanonical_sound canonical (ref.regs rs1) hl, SymVal.toCanonical_sound canonical (ref.regs rs2) hr, signExtend32_xor]; rfl
  | addw _ rs1 rs2 | subw _ rs1 rs2 | mulw _ rs1 rs2 => cases stepped; exact writePair ref fun _ _ hl hr => by rw [SymVal.toWord_sound (ref.regs rs1) hl, SymVal.toWord_sound (ref.regs rs2) hr]; rfl
  | ld rd rs1 imm =>
    obtain ⟨baseOff, hBase, hIf⟩ := Option.bind_eq_some_iff.mp stepped; split at hIf <;> try cases hIf
    rename_i hOffAlign; obtain ⟨p, hSlot, rfl⟩ := Option.map_eq_some_iff.mp hIf
    have hNE : (sym.write rd p.2).slots.isEmpty = false := by
      rw [Symbolic.write_slots]; cases hs : sym.slots <;> simp [hs] at hSlot ⊢
    obtain ⟨hAddrEq, hAddrBeq⟩ := frameAddr_sound ref hBase (spOk hNE) (beq_iff_eq.mp hOffAlign)
    have hMem := ref.mem (readReg machine.regs rs1 + signExtend12 imm)
    rw [← u64_sub_eq_iff.mp hAddrEq, hSlot] at hMem
    exact ⟨_, by simp [RV64Translation.step, hAddrBeq], Symbolic.write_refines ref hMem⟩
  | sd rs2 rs1 imm =>
    obtain ⟨baseOff, hBase, hIf⟩ := Option.bind_eq_some_iff.mp stepped; split at hIf <;> try cases hIf
    rename_i hValid; simp only [validFrameOffset, Bool.and_eq_true, beq_iff_eq, bne_iff_ne, decide_eq_true_eq] at hValid
    obtain ⟨⟨hOffAlign, hOffNe⟩, _⟩ := hValid
    obtain ⟨hAddrEq, hAddrBeq⟩ := frameAddr_sound ref hBase (spOk rfl) hOffAlign
    refine ⟨{ machine with mem := writeMem machine.mem (readReg machine.regs rs1 + signExtend12 imm) (readReg machine.regs rs2) },
      by simp [RV64Translation.step, hAddrBeq], ref.regs, fun addr => ?_, ?_⟩
    · simp only [List.find?_cons]
      by_cases h : baseOff + signExtend12 imm = addr - readReg initial.regs 2#5
      · rw [beq_iff_eq.mpr h]; simpa [writeMem, hAddrEq, u64_sub_eq_iff.mpr h] using ref.regs rs2
      · have hNe : addr ≠ readReg initial.regs 2#5 + (baseOff + signExtend12 imm) := fun heq => h (u64_sub_eq_iff.mp heq)
        simpa [beq_false_of_ne h, writeMem, hAddrEq, hNe] using ref.mem addr
    · intro p hp; rcases List.mem_cons.mp hp with rfl | hp
      · exact ⟨hOffNe, hOffAlign⟩
      · exact ref.validSlots _ hp

private theorem Symbolic.run_sound {arity : Nat} {initial machine : State}
    {sym sym' : Symbolic} {code : List Instr} (canonical : canonicalArgs arity initial)
    (spOk : sym'.slots.isEmpty = false → aligned8 (readReg initial.regs 2#5))
    (ref : sym.Refines initial machine) (ran : Symbolic.run arity code sym = some sym') :
    ∃ machine', runBody code machine = some machine' ∧ sym'.Refines initial machine' := by
  induction code generalizing sym machine with
  | nil => cases ran; exact ⟨machine, rfl, ref⟩
  | cons _ _ ih =>
    obtain ⟨_, hS, hR⟩ := Option.bind_eq_some_iff.mp ran
    obtain ⟨_, hM, hMid⟩ := Symbolic.step_sound canonical (fun hm => spOk (Symbolic.run_slots_mono hR hm)) ref hS
    obtain ⟨f, hMR, hF⟩ := ih hMid hR; exact ⟨f, by simp [runBody, hM, hMR], hF⟩

/-! ### Source expression lowering and validator -/

private def arithmeticOp : Arithmetic → Op | .add => .add | .sub => .sub | .mul => .mul
private def sourceTerm : Expr arity ty → Option Term
  | .arg index => some (.input (argumentRegister index.val))
  | .literal v => some (.literal v) | .truth v => some (.literal (flagWord v))
  | .binary op l r => paired (.binary (arithmeticOp op)) (sourceTerm l) (sourceTerm r)
  | .compare .eq l r => paired (.binary .eq) (sourceTerm l) (sourceTerm r)
  | .compare .ne l r => paired (.binary .ne) (sourceTerm l) (sourceTerm r)
  | .compare .lt l r => paired (.binary .below) (sourceTerm l) (sourceTerm r)
  | .compare .le l r => paired (.binary .le) (sourceTerm l) (sourceTerm r)
  | .compare .gt l r => paired (fun l r => .binary .below r l) (sourceTerm l) (sourceTerm r)
  | .compare .ge l r => paired (fun l r => .binary .le r l) (sourceTerm l) (sourceTerm r)
  | _ => none
private theorem sourceWord {args : Env arity} {expression : Expr arity .u32} {word : UInt32}
    (encoded : (ScalarSource.eval args expression).toOption.map encodeValue = some word) :
    ScalarSource.eval args expression = .ok word := by
  cases h : ScalarSource.eval args expression <;> simp [h, Except.toOption, encodeValue] at encoded ⊢; exact encoded

private theorem sourceTerm_sound (initial : State) (expression : Expr arity ty) (term : Term)
    (translated : sourceTerm expression = some term) :
    (ScalarSource.eval (sourceArguments arity initial) expression).toOption.map encodeValue = some (term.eval initial) := by
  induction expression generalizing term with
  | arg _ => cases translated; simp [ScalarSource.eval, Except.toOption, sourceArguments, encodeValue, Term.eval]
  | literal _ => cases translated; rfl
  | truth v => cases translated; cases v <;> rfl
  | divide | ite => cases translated
  | binary op _ _ ihL ihR =>
    simp only [sourceTerm, paired, Option.bind_eq_some_iff, Option.map_eq_some_iff] at translated
    obtain ⟨l, lOk, r, rOk, rfl⟩ := translated
    cases op <;> rw [ScalarSource.eval, sourceWord (ihL l lOk), sourceWord (ihR r rOk)] <;> rfl
  | compare op _ _ ihL ihR =>
    cases op <;> simp only [sourceTerm, paired, Option.bind_eq_some_iff, Option.map_eq_some_iff] at translated
    all_goals obtain ⟨l, lOk, r, rOk, rfl⟩ := translated; rw [ScalarSource.eval, sourceWord (ihL l lOk), sourceWord (ihR r rOk)]
              simp only [bind, Except.bind, pure, Except.pure, Except.toOption, Option.map_some, Comparison.eval, encodeValue, Term.eval, Op.eval, flagWord]

private def allPreserved (sym : Symbolic) : Bool :=
  preservedRegList.all fun r => sym.read r == if r = 2#5 then .spOffset 0 else .incoming r
private theorem allPreserved_sound {initial machine : State} {sym : Symbolic}
    (ref : sym.Refines initial machine) (ok : allPreserved sym = true)
    (r : Reg) (preserved : preservedReg r = true) : readReg machine.regs r = readReg initial.regs r := by
  have hReg : sym.read r = if r = 2#5 then .spOffset 0 else .incoming r :=
    beq_iff_eq.mp (List.all_eq_true.mp ok r (by simpa [preservedReg] using preserved))
  have hRef := ref.regs r; rw [hReg] at hRef; by_cases hSp : r = 2#5 <;> simpa [hSp, SymVal.Refines] using hRef

private def runSymbolic (arity : Nat) (bytes : List UInt8) : Option Symbolic :=
  (decodeFunction bytes).bind (Symbolic.run arity · Symbolic.initial)
def usesFrame (arity : Nat) (bytes : List UInt8) : Bool :=
  match runSymbolic arity bytes with | some final => !final.slots.isEmpty | none => true
def frameDepth (arity : Nat) (bytes : List UInt8) : Nat :=
  match runSymbolic arity bytes with | some final => slotDepth final.slots | none => 0
def accepts (decl : Declaration) (bytes : List UInt8) : Bool :=
  decl.arity.val ≤ 8 &&
    match runSymbolic decl.arity.val bytes, sourceTerm decl.body with
    | some final, some expected =>
      allPreserved final &&
        match (final.read 10#5).toCanonical decl.arity.val with
        | some actual => termsMatch actual expected | none => false
    | _, _ => false

private theorem acceptedState {decl : Declaration} {bytes : List UInt8} (accepted : accepts decl bytes = true) :
    decl.arity.val ≤ 8 ∧ ∃ final expected actual,
      runSymbolic decl.arity.val bytes = some final ∧ sourceTerm decl.body = some expected ∧
      allPreserved final = true ∧ (final.read 10#5).toCanonical decl.arity.val = some actual ∧
      termsMatch actual expected = true := by
  simp only [accepts, Bool.and_eq_true, decide_eq_true_eq] at accepted
  obtain ⟨hArity, rest⟩ := accepted; split at rest <;> try cases rest
  rename_i final expected hSym hSrc; simp only [Bool.and_eq_true] at rest; obtain ⟨hPres, hRes⟩ := rest
  split at hRes <;> try cases hRes
  exact ⟨hArity, final, expected, _, hSym, hSrc, hPres, ‹_›, hRes⟩

/-! ### Per-leaf soundness theorems -/

/-- Full state-level soundness for an accepted RV64 leaf. -/
theorem accepts_state_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) (canonical : canonicalArgs decl.arity.val initial)
    (spOk : usesFrame decl.arity.val bytes = true → aligned8 (readReg initial.regs 2#5)) :
    ∃ final, runFunctionState initial bytes = some final ∧
      some (readReg final.regs 10#5) = observeSource decl initial ∧
      (∀ r : Reg, preservedReg r = true → readReg final.regs r = readReg initial.regs r) ∧
      (usesFrame decl.arity.val bytes = false → final.mem = initial.mem) ∧
      (frameDepth decl.arity.val bytes ≤ (readReg initial.regs 2#5).toNat → ∀ addr : UInt64,
        addr.toNat < (readReg initial.regs 2#5).toNat - frameDepth decl.arity.val bytes ∨
        (readReg initial.regs 2#5).toNat ≤ addr.toNat → final.mem addr = initial.mem addr) := by
  obtain ⟨_, finalSym, expected, actual, hSym, hSrc, hPres, hCan, hMatch⟩ := acceptedState accepted
  obtain ⟨code, hDec, hRun⟩ := Option.bind_eq_some_iff.mp hSym
  simp only [usesFrame, frameDepth, hSym] at spOk ⊢
  obtain ⟨finalMach, hBody, hRef⟩ :=
    Symbolic.run_sound canonical (fun h => spOk (by simp [h])) (Symbolic.initial_refines initial) hRun
  have hObs : some (readReg finalMach.regs 10#5) = observeSource decl initial := by
    rw [SymVal.toCanonical_sound canonical (hRef.regs 10#5) hCan, termsMatch_sound initial actual expected hMatch]
    simpa [observeSource, observeArguments, Option.map_map, Function.comp_def] using
      (congrArg (Option.map signExtend32) (sourceTerm_sound initial decl.body expected hSrc)).symm
  refine ⟨finalMach, by simp [runFunctionState, hDec, hBody], hObs, allPreserved_sound hRef hPres, ?_, ?_⟩
  · intro hF; have hEmpty : finalSym.slots = [] := by cases hs : finalSym.slots <;> simp [hs] at hF ⊢
    funext addr; simpa [hEmpty] using hRef.mem addr
  · intro hRoom addr hOut; have hMem := hRef.mem addr
    cases hSlot : finalSym.slots.find? (·.1 == addr - readReg initial.regs 2#5) with
    | none => simpa [hSlot] using hMem
    | some p =>
      have hIn := List.mem_of_find?_eq_some hSlot
      have hEq := beq_iff_eq.mp (List.find?_some (p := fun q : UInt64 × SymVal => q.1 == addr - readReg initial.regs 2#5) hSlot)
      obtain ⟨hLo, hHi⟩ := frameOffset_in_bounds (hRef.validSlots p hIn).1 (mem_le_slotDepth hIn) hRoom
      rw [← u64_sub_eq_iff.mpr hEq] at hLo hHi; omega

theorem accepts_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) (canonical : canonicalArgs decl.arity.val initial)
    (spOk : usesFrame decl.arity.val bytes = true → aligned8 (readReg initial.regs 2#5)) :
    runFunction initial bytes = observeSource decl initial := by
  obtain ⟨_, hState, hA0, _, _, _⟩ := accepts_state_sound accepted initial canonical spOk; simp [runFunction, hState, hA0]
theorem accepts_frameless_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (frameless : usesFrame decl.arity.val bytes = false)
    (initial : State) (canonical : canonicalArgs decl.arity.val initial) :
    runFunction initial bytes = observeSource decl initial :=
  accepts_sound accepted initial canonical (fun h => by rw [frameless] at h; cases h)
theorem accepts_inputs_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) (arguments : Env decl.arity.val)
    (spOk : usesFrame decl.arity.val bytes = true → aligned8 (readReg initial.regs 2#5)) :
    runFunction (withSourceArguments initial arguments) bytes = observeArguments decl arguments := by
  obtain ⟨arityBound, _⟩ := acceptedState accepted
  have hSp : readReg (withSourceArguments initial arguments).regs 2#5 = readReg initial.regs 2#5 := by
    simp [withSourceArguments, readReg, argumentIndex]
  rw [accepts_sound accepted _ (canonicalArgs_withSourceArguments initial arguments arityBound) (hSp ▸ spOk),
    observeSource, sourceArguments_withSourceArguments initial arguments arityBound]
theorem accepts_preserves_register {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) (canonical : canonicalArgs decl.arity.val initial)
    (spOk : usesFrame decl.arity.val bytes = true → aligned8 (readReg initial.regs 2#5))
    (r : Reg) (preserved : preservedReg r = true) :
    ∃ final, runFunctionState initial bytes = some final ∧ readReg final.regs r = readReg initial.regs r := by
  obtain ⟨final, hState, _, hPres, _, _⟩ := accepts_state_sound accepted initial canonical spOk
  exact ⟨final, hState, hPres r preserved⟩
theorem accepts_returning_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) (canonical : canonicalArgs decl.arity.val initial)
    (spOk : usesFrame decl.arity.val bytes = true → aligned8 (readReg initial.regs 2#5))
    (raAligned : aligned4 (readReg initial.regs 1#5)) :
    runReturning initial bytes =
      (observeSource decl initial).map (fun v => ⟨readReg initial.regs 1#5, readReg initial.regs 2#5, v⟩) := by
  obtain ⟨final, hState, hA0, hPres, _, _⟩ := accepts_state_sound accepted initial canonical spOk
  have hT : readReg final.regs 1#5 &&& ~~~(1 : UInt64) = readReg initial.regs 1#5 := by
    rw [hPres 1#5 (by decide), aligned4_clears_low_bit raAligned]
  simp only [runReturning, hState, Option.bind_some, finishReturn, hT, beq_iff_eq.mpr raAligned, hPres 2#5 (by decide), ↓reduceIte]
  rw [← hA0]; rfl
theorem accepts_parsed_sound {source : ByteArray} {declarations : List Declaration}
    (parsed : ScalarParse.parseFreestanding source = some declarations) (bytes : Declaration → List UInt8)
    (accepted : ∀ decl ∈ declarations, accepts decl (bytes decl) = true) :
    ∃ text, ModuleSpells declarations text ∧ (ScalarParse.freestandingPrefix ++ text).toUTF8 = source ∧
      (exportNames declarations).Nodup ∧ ∀ decl ∈ declarations, ∀ initial,
        canonicalArgs decl.arity.val initial →
        (usesFrame decl.arity.val (bytes decl) = true → aligned8 (readReg initial.regs 2#5)) →
        runFunction initial (bytes decl) = observeSource decl initial := by
  obtain ⟨text, spells, exactSource, distinctNames⟩ := ScalarParse.parseFreestanding_sound parsed
  exact ⟨text, spells, exactSource, distinctNames, fun decl h => accepts_sound (accepted decl h)⟩

/-! ### Whole-module RV64 ELF validation -/

structure Symbol where
  name : String
  offset : Nat
  size : Nat
  deriving DecidableEq, Repr

def symbolBytes (text : List UInt8) (symbol : Symbol) : List UInt8 := (text.drop symbol.offset).take symbol.size
private def checkExports {file : ELFText.Bytes} (object : ELFText.Object file) (declarations : List Declaration) : Bool :=
  decide ((exportNames declarations).Perm (object.exports.map (·.name))) &&
  declarations.all fun decl => match object.exports.find? (·.name == decl.name.spelling) with
    | some sym => accepts decl (sym.body object.text).bytes | none => false

abbrev ObjectExportsSound {objectFile : ELFText.Bytes}
    (declarations : List Declaration) (object : ELFText.Object objectFile) : Prop :=
  (∀ entry ∈ object.sections,
    entry.header.kind = 4 ∨ entry.header.kind = 9 ∨ entry.header.kind = 19 → entry.header.size = 0) ∧
  (exportNames declarations).Perm (object.exports.map (·.name)) ∧
  ∀ decl ∈ declarations, ∃ sym ∈ object.exports, sym.name = decl.name.spelling ∧
    object.textSection.header.offset + sym.offset + sym.size ≤ objectFile.length ∧
    let slice := (objectFile.drop (object.textSection.header.offset + sym.offset)).take sym.size
    accepts decl slice = true ∧ ∀ initial, canonicalArgs decl.arity.val initial →
      (usesFrame decl.arity.val slice = true → aligned8 (readReg initial.regs 2#5)) →
      aligned4 (readReg initial.regs 1#5) →
      runReturning initial slice = (observeSource decl initial).map
        (fun value => ⟨readReg initial.regs 1#5, readReg initial.regs 2#5, value⟩) ∧
      ∃ final, runFunctionState initial slice = some final ∧
        (∀ r : Reg, preservedReg r = true → readReg final.regs r = readReg initial.regs r)

private theorem acceptsObject_sound {objectFile : ELFText.Bytes} {object : ELFText.Object objectFile}
    {declarations : List Declaration} (hCheck : checkExports object declarations = true) :
    ObjectExportsSound declarations object := by
  simp only [checkExports, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at hCheck
  obtain ⟨hPerm, hAll⟩ := hCheck
  refine ⟨fun _ hMem hRel => ELFText.no_nonempty_relocations object hMem hRel, hPerm, fun decl hDecl => ?_⟩
  have hChecked := hAll decl hDecl; split at hChecked <;> try cases hChecked
  rename_i sym hFind; obtain ⟨hFits, hSliceEq, _⟩ := object.export_exact sym
  have hAcc : accepts decl ((objectFile.drop (object.textSection.header.offset + sym.offset)).take sym.size) = true := by
    simpa only [← hSliceEq] using hChecked
  refine ⟨sym, List.mem_of_find?_eq_some hFind,
    beq_iff_eq.mp (List.find?_some (p := fun (s : ELFText.Export _) => s.name == decl.name.spelling) hFind),
    hFits, hAcc, fun initial hCan hSp hRa => ?_⟩
  obtain ⟨final, hState, _, hPres, _, _⟩ := accepts_state_sound hAcc initial hCan hSp
  exact ⟨accepts_returning_sound hAcc initial hCan hSp hRa, final, hState, hPres⟩

def acceptsDeclarations (declarations : List Declaration) (source : ByteArray) (objectFile : ELFText.Bytes) : Bool :=
  decide (source.data = (ScalarParse.freestandingPrefix ++ renderModule declarations).toUTF8.data) &&
  decide (exportNames declarations).Nodup &&
  match ELFText.extract .riscv64 objectFile with | some object => checkExports object declarations | none => false

theorem acceptsDeclarations_sound {declarations : List Declaration} {source : ByteArray}
    {objectFile : ELFText.Bytes} (accepted : acceptsDeclarations declarations source objectFile = true) :
    ∃ (text : String) (object : ELFText.Object objectFile),
      ModuleSpells declarations text ∧ (ScalarParse.freestandingPrefix ++ text).toUTF8 = source ∧
      (exportNames declarations).Nodup ∧ ELFText.extract .riscv64 objectFile = some object ∧
      ObjectExportsSound declarations object := by
  simp only [acceptsDeclarations, Bool.and_eq_true, decide_eq_true_eq] at accepted
  obtain ⟨⟨hBytes, hNodup⟩, hRest⟩ := accepted; split at hRest <;> try cases hRest
  rename_i object hElf
  have hSrc : (ScalarParse.freestandingPrefix ++ renderModule declarations).toUTF8 = source := by
    cases source; generalize (ScalarParse.freestandingPrefix ++ renderModule declarations).toUTF8 = r at hBytes ⊢; cases r; exact congrArg ByteArray.mk hBytes.symm
  exact ⟨renderModule declarations, object, renderModule_spells declarations, hSrc, hNodup, hElf, acceptsObject_sound hRest⟩

def acceptsModule (source : ByteArray) (objectFile : ELFText.Bytes) : Bool :=
  match ScalarParse.parseFreestanding source, ELFText.extract .riscv64 objectFile with
  | some declarations, some object => checkExports object declarations | _, _ => false

theorem acceptsModule_sound {source : ByteArray} {objectFile : ELFText.Bytes}
    (accepted : acceptsModule source objectFile = true) :
    ∃ (declarations : List Declaration) (text : String) (object : ELFText.Object objectFile),
      ScalarParse.parseFreestanding source = some declarations ∧
      ModuleSpells declarations text ∧ (ScalarParse.freestandingPrefix ++ text).toUTF8 = source ∧
      (exportNames declarations).Nodup ∧ ELFText.extract .riscv64 objectFile = some object ∧
      ObjectExportsSound declarations object := by
  unfold acceptsModule at accepted; split at accepted <;> try cases accepted
  rename_i declarations object hParse hElf
  obtain ⟨text, spells, exactSource, nodup⟩ := ScalarParse.parseFreestanding_sound hParse
  exact ⟨declarations, text, object, hParse, spells, exactSource, nodup, hElf, acceptsObject_sound accepted⟩

end Dewdrop.RV64Translation

#audit_dewdrop_proofs Dewdrop.RV64Translation
