import Dewdrop.AxiomAudit
import Dewdrop.ELFText
import Dewdrop.NativeArtifactWords
import Dewdrop.ScalarParse

namespace Dewdrop.AArch64Translation

open ScalarSource ScalarSourceText NativeArtifactWords

/-!
Translation validation for straight-line AArch64 AAPCS64 integer leaves
(frameless or framed with `x29`/`x30`/callee-saved saves and `x29`-relative
64-bit/32-bit stack spills). Arguments are low 32-bit words of `x0..x7`;
results are zero-extended `U32` or `Bool` (`0`/`1`) in `x0`. The validator
decodes through `ret` (+ trailing `nop` padding), checks return agreement
with `ScalarSource.eval`, checks restoration of `x19..x29`, `x30` (LR), and
`sp`, and proves memory outside the validated frame is untouched.
-/

abbrev Reg := BitVec 5
abbrev Word := BitVec 32
abbrev Memory := UInt64 → UInt8

/-- AAPCS64 integer argument register `x0..x7`. -/
def argumentRegister (index : Nat) : Reg := BitVec.ofNat 5 index
/-- Callee-saved general-purpose registers `x19..x29` in AAPCS64. -/
def calleeSaved (reg : Reg) : Bool := 19 ≤ reg.toNat && reg.toNat ≤ 29
/-- Registers restored on return: callee-saved `x19..x29` and LR (`x30`). -/
def preservedOnReturn (reg : Reg) : Bool := 19 ≤ reg.toNat && reg.toNat ≤ 30

/-- NZCV condition flags relevant to unsigned 32-bit comparisons (`Z` and `C`). -/
structure Flags where
  z : Bool
  c : Bool
  deriving DecidableEq, Repr

/-- Unsigned condition codes for `cset`. -/
inductive Cond where | eq | ne | hs | lo | hi | ls deriving DecidableEq, Repr
def Cond.holds (flags : Flags) : Cond → Bool
  | .eq => flags.z | .ne => !flags.z | .hs => flags.c
  | .lo => !flags.c | .hi => flags.c && !flags.z | .ls => !flags.c || flags.z

/-- Concrete AArch64 leaf state: `31#5` is `xzr`/`wzr`; `sp` is tracked separately. -/
structure State where
  regs : Reg → UInt64
  sp : UInt64
  flags : Flags
  mem : Memory

def read64 (state : State) (reg : Reg) : UInt64 := if reg = 31#5 then 0 else state.regs reg
def read32 (state : State) (reg : Reg) : UInt32 := (read64 state reg).toUInt32
def write64 (state : State) (dst : Reg) (value : UInt64) : State :=
  { state with regs := fun reg => if reg = dst ∧ dst ≠ 31#5 then value else state.regs reg }
def write32 (state : State) (dst : Reg) (value : UInt32) : State := write64 state dst value.toUInt64
def writeByte (mem : Memory) (addr : UInt64) (val : UInt8) : Memory := fun a => if a = addr then val else mem a
def writeBytes (mem : Memory) (addr : UInt64) : List UInt8 → Memory
  | [] => mem | b :: rest => writeBytes (writeByte mem addr b) (addr + 1) rest
def readBytes (mem : Memory) (addr : UInt64) : Nat → List UInt8
  | 0 => [] | n + 1 => mem addr :: readBytes mem (addr + 1) n

def u32ToBytesLE (v : UInt32) : List UInt8 :=
  [v.toUInt8, (v >>> 8).toUInt8, (v >>> 16).toUInt8, (v >>> 24).toUInt8]
def u64ToBytesLE (v : UInt64) : List UInt8 :=
  [v.toUInt8, (v >>> 8).toUInt8, (v >>> 16).toUInt8, (v >>> 24).toUInt8,
   (v >>> 32).toUInt8, (v >>> 40).toUInt8, (v >>> 48).toUInt8, (v >>> 56).toUInt8]
def bytesToU32LE : List UInt8 → UInt32
  | [b0, b1, b2, b3] => b0.toUInt32 ||| (b1.toUInt32 <<< 8) ||| (b2.toUInt32 <<< 16) ||| (b3.toUInt32 <<< 24)
  | _ => 0
def bytesToU64LE : List UInt8 → UInt64
  | [b0, b1, b2, b3, b4, b5, b6, b7] =>
    b0.toUInt64 ||| (b1.toUInt64 <<< 8) ||| (b2.toUInt64 <<< 16) ||| (b3.toUInt64 <<< 24) |||
    (b4.toUInt64 <<< 32) ||| (b5.toUInt64 <<< 40) ||| (b6.toUInt64 <<< 48) ||| (b7.toUInt64 <<< 56)
  | _ => 0
def write32Mem (mem : Memory) (addr : UInt64) (val : UInt32) : Memory := writeBytes mem addr (u32ToBytesLE val)
def write64Mem (mem : Memory) (addr : UInt64) (val : UInt64) : Memory := writeBytes mem addr (u64ToBytesLE val)
def read32Mem (mem : Memory) (addr : UInt64) : UInt32 := bytesToU32LE (readBytes mem addr 4)
def read64Mem (mem : Memory) (addr : UInt64) : UInt64 := bytesToU64LE (readBytes mem addr 8)

/-! ### Little-endian memory roundtrip and address arithmetic -/

private theorem bv_byte_masked {w : Nat} (v : BitVec w) (k i : Nat) (hi : i < w) (hw : 8 < w) :
    (!decide (i < k) && ((v >>> k) % BitVec.ofNat w 256)[i - k]'(by omega)) =
      (decide (k ≤ i ∧ i < k + 8) && v[i]) := by
  by_cases hk : k ≤ i
  · have h256 : (BitVec.ofNat w 256).toNat = 2 ^ 8 := by
      simp [BitVec.toNat_ofNat, Nat.mod_eq_of_lt (Nat.pow_lt_pow_right (by omega : 1 < 2) hw)]
    simp only [show ¬ (i < k) by omega, decide_false, Bool.not_false, Bool.true_and,
      BitVec.getElem_eq_testBit_toNat, BitVec.toNat_umod, h256, Nat.testBit_mod_two_pow,
      BitVec.toNat_ushiftRight, Nat.testBit_shiftRight, show k + (i - k) = i by omega, hk, true_and]
    by_cases h : i < k + 8 <;> simp [h, show i - k < 8 ↔ i < k + 8 by omega]
  · simp [hk, show i < k by omega]

private theorem u32_le_roundtrip (v : UInt32) : bytesToU32LE (u32ToBytesLE v) = v := by
  apply UInt32.eq_of_toBitVec_eq; apply BitVec.eq_of_getLsbD_eq; intro i hi
  simp only [bytesToU32LE, u32ToBytesLE]; simp [hi]
  rw [show (v.toBitVec % 256#32)[i] = (decide (i < 8) && v.toBitVec[i]) by simpa using bv_byte_masked v.toBitVec 0 i hi (by omega),
      bv_byte_masked v.toBitVec 8 i hi (by omega), bv_byte_masked v.toBitVec 16 i hi (by omega), bv_byte_masked v.toBitVec 24 i hi (by omega)]
  cases v.toBitVec[i] <;> simp <;> omega

private theorem u64_le_roundtrip (v : UInt64) : bytesToU64LE (u64ToBytesLE v) = v := by
  apply UInt64.eq_of_toBitVec_eq; apply BitVec.eq_of_getLsbD_eq; intro i hi
  simp only [bytesToU64LE, u64ToBytesLE]; simp [hi]
  rw [show (v.toBitVec % 256#64)[i] = (decide (i < 8) && v.toBitVec[i]) by simpa using bv_byte_masked v.toBitVec 0 i hi (by omega),
      bv_byte_masked v.toBitVec 8 i hi (by omega), bv_byte_masked v.toBitVec 16 i hi (by omega), bv_byte_masked v.toBitVec 24 i hi (by omega),
      bv_byte_masked v.toBitVec 32 i hi (by omega), bv_byte_masked v.toBitVec 40 i hi (by omega), bv_byte_masked v.toBitVec 48 i hi (by omega),
      bv_byte_masked v.toBitVec 56 i hi (by omega)]
  cases v.toBitVec[i] <;> simp <;> omega

private theorem read32Mem_eq_read64Mem_toUInt32 (mem : Memory) (addr : UInt64) :
    read32Mem mem addr = (read64Mem mem addr).toUInt32 := by
  apply UInt32.eq_of_toBitVec_eq; apply BitVec.eq_of_getLsbD_eq; intro i hi
  simp [read32Mem, read64Mem, readBytes, bytesToU32LE, bytesToU64LE, hi]

private theorem uint64_ofNat_toBitVec (n : Nat) : (UInt64.ofNat n).toBitVec = BitVec.ofNat 64 n := rfl
private theorem uint64_add_ofNat_assoc (a : UInt64) (n m : Nat) : a + UInt64.ofNat n + UInt64.ofNat m = a + UInt64.ofNat (n + m) := by
  apply UInt64.eq_of_toBitVec_eq; simp only [UInt64.toBitVec_add, uint64_ofNat_toBitVec, BitVec.ofNat_add, BitVec.add_assoc]
private theorem uint64_add_succ (a : UInt64) (n : Nat) : (a + 1) + UInt64.ofNat n = a + UInt64.ofNat (n + 1) := by
  change a + UInt64.ofNat 1 + UInt64.ofNat n = _; rw [uint64_add_ofNat_assoc, Nat.add_comm]
private theorem uint64_sub_ofNat_add (a : UInt64) (n m : Nat) : a - UInt64.ofNat n - UInt64.ofNat m = a - UInt64.ofNat (n + m) := by
  apply UInt64.eq_of_toBitVec_eq
  simp only [UInt64.toBitVec_sub, uint64_ofNat_toBitVec, BitVec.ofNat_add, BitVec.sub_eq_add_neg, BitVec.neg_add, BitVec.add_assoc]
private theorem uint64_sub_ofNat_add_back (a : UInt64) (n m : Nat) (h : m ≤ n) : a - UInt64.ofNat n + UInt64.ofNat m = a - UInt64.ofNat (n - m) := by
  rw [show UInt64.ofNat n = UInt64.ofNat ((n - m) + m) from congrArg UInt64.ofNat (by omega), ← uint64_sub_ofNat_add]
  apply UInt64.eq_of_toBitVec_eq; simp only [UInt64.toBitVec_add, UInt64.toBitVec_sub, BitVec.sub_add_cancel]

private theorem writeBytes_lookup_outside (mem : Memory) (base addr : UInt64) (bs : List UInt8)
    (outside : ∀ i < bs.length, addr ≠ base + UInt64.ofNat i) : writeBytes mem base bs addr = mem addr := by
  induction bs generalizing mem base with
  | nil => rfl
  | cons b rest ih =>
    simp only [writeBytes]; rw [ih _ _ fun i hi => by rw [uint64_add_succ]; exact outside (i + 1) (by simp; omega)]
    simp [writeByte, show addr ≠ base by simpa using outside 0 (by simp)]

private theorem readBytes_writeBytes_same (mem : Memory) (base : UInt64) (bs : List UInt8) (hLen : bs.length ≤ 8) :
    readBytes (writeBytes mem base bs) base bs.length = bs := by
  induction bs generalizing mem base with
  | nil => rfl
  | cons b rest ih =>
    simp only [writeBytes, List.length_cons, readBytes]; congr 1
    · rw [writeBytes_lookup_outside]; · simp [writeByte]
      · intro i hi eq; rw [uint64_add_succ] at eq
        have h := congrArg (fun x : UInt64 => (x.toBitVec - base.toBitVec).toNat) eq
        simp only [BitVec.sub_self, BitVec.toNat_ofNat, UInt64.toBitVec_add, BitVec.add_comm base.toBitVec,
          BitVec.add_sub_cancel, uint64_ofNat_toBitVec, Nat.mod_eq_of_lt (by simp at hLen; omega : i + 1 < 2 ^ 64)] at h; omega
    · exact ih _ _ (by simp at hLen; omega)

private theorem readBytes_writeBytes_disjoint (mem : Memory) (a b : UInt64) (n : Nat) (bs : List UInt8)
    (disjoint : ∀ i < n, ∀ j < bs.length, a + UInt64.ofNat i ≠ b + UInt64.ofNat j) :
    readBytes (writeBytes mem b bs) a n = readBytes mem a n := by
  induction n generalizing a with
  | zero => rfl
  | succ k ih =>
    simp only [readBytes]; congr 1
    · exact writeBytes_lookup_outside _ _ _ _ (by simpa using disjoint 0 (by omega))
    · exact ih _ fun i hi j hj => by rw [uint64_add_succ]; exact disjoint (i + 1) (by omega) j hj

/-! ### Decoded AArch64 instruction subset -/

inductive Instr where
  | mov64 (dst src : Reg) | mov32 (dst src : Reg)
  | movz32 (dst : Reg) (hi : Bool) (imm : UInt16) | movk32 (dst : Reg) (hi : Bool) (imm : UInt16)
  | add32 (dst left right : Reg) | sub32 (dst left right : Reg) | mul32 (dst left right : Reg)
  | add32Imm (dst src : Reg) (imm : UInt32) | sub32Imm (dst src : Reg) (imm : UInt32)
  | cmp32 (left right : Reg) | cset32 (dst : Reg) (cond : Cond)
  | stpFpLr | ldpFpLr | movFpSp | movSpFp | subSp (imm : Nat) | addSp (imm : Nat)
  | sturFp (wide : Bool) (rt : Reg) (negOff : Nat) | ldurFp (wide : Bool) (rt : Reg) (negOff : Nat)
  deriving DecidableEq, Repr

def retWord : Word := 0xd65f03c0#32
def nopWord : Word := 0xd503201f#32
private def decodeCond : Nat → Option Cond
  | 0 => some .eq | 1 => some .ne | 2 => some .hs | 3 => some .lo | 8 => some .hi | 9 => some .ls | _ => none

/-- Decode a single non-return AArch64 instruction word from the verified leaf profile. -/
def decodeWord (w : Word) : Option Instr :=
  let n := w.toNat
  let rd : Reg := BitVec.ofNat 5 (n % 32); let rn : Reg := BitVec.ofNat 5 ((n / 32) % 32)
  let rm : Reg := BitVec.ofNat 5 ((n / 65536) % 32)
  let imm12s := let i := (n / 1024) % 4096; if (n / 4194304) % 2 == 1 then i * 4096 else i
  let hw := (n / 2097152) % 4; let imm16 := UInt16.ofNat ((n / 32) % 65536)
  match n with
  | 0xa9bf7bfd => some .stpFpLr | 0xa8c17bfd => some .ldpFpLr
  | 0x910003fd => some .movFpSp | 0x910003bf => some .movSpFp
  | _ =>
    if (n &&& 0x7fe0ffe0) == 0x2a0003e0 then some (if n >= 0x80000000 then .mov64 rd rm else .mov32 rd rm)
    else if (n &&& 0xff800000) == 0x52800000 then if hw < 2 then some (.movz32 rd (hw == 1) imm16) else none
    else if (n &&& 0xff800000) == 0x72800000 then if hw < 2 then some (.movk32 rd (hw == 1) imm16) else none
    else if (n &&& 0xffe0fc00) == 0x0b000000 then some (.add32 rd rn rm)
    else if (n &&& 0xffe0fc00) == 0x4b000000 then some (.sub32 rd rn rm)
    else if (n &&& 0xffe0fc00) == 0x1b007c00 then some (.mul32 rd rn rm)
    else if (n &&& 0xff800000) == 0x11000000 then if rd != 31#5 && rn != 31#5 then some (.add32Imm rd rn (UInt32.ofNat imm12s)) else none
    else if (n &&& 0xff800000) == 0x51000000 then if rd != 31#5 && rn != 31#5 then some (.sub32Imm rd rn (UInt32.ofNat imm12s)) else none
    else if (n &&& 0xffe0fc1f) == 0x6b00001f then some (.cmp32 rn rm)
    else if (n &&& 0xffff0fe0) == 0x1a9f07e0 then (decodeCond (((n / 4096) % 16) ^^^ 1)).map (.cset32 rd)
    else if (n &&& 0xff8003ff) == 0xd10003ff then some (.subSp imm12s)
    else if (n &&& 0xff8003ff) == 0x910003ff then some (.addSp imm12s)
    else if (n &&& 0xbfa00fe0) == 0xb80003a0 then
      let imm9 := (n / 4096) % 512; let wide := ((n / 1073741824) % 2) == 1
      if imm9 >= 256 then some (if ((n / 4194304) % 2) == 1 then .ldurFp wide rd (512 - imm9) else .sturFp wide rd (512 - imm9)) else none
    else none

private def decodeToReturn : List Word → Option (List Instr)
  | [] => none
  | word :: rest =>
    if word == retWord then if rest.all (· == nopWord) then some [] else none
    else do return (← decodeWord word) :: (← decodeToReturn rest)

/-- Decode an AArch64 function symbol through `ret` (+ optional `nop` padding). -/
def decodeFunction (bytes : List UInt8) : Option (List Instr) := (decodeWords bytes).bind decodeToReturn

/-! ### Concrete execution semantics and loaded-image model -/

private def flagWord (flag : Bool) : UInt32 := if flag then 1 else 0
private def applyMovz32 (hi : Bool) (imm : UInt16) : UInt32 := if hi then imm.toUInt32 <<< 16 else imm.toUInt32
private def applyMovk32 (old : UInt32) (hi : Bool) (imm : UInt16) : UInt32 :=
  if hi then (old &&& (0x0000ffff : UInt32)) ||| (imm.toUInt32 <<< 16) else (old &&& (0xffff0000 : UInt32)) ||| imm.toUInt32

def step (state : State) : Instr → State
  | .mov64 dst src => write64 state dst (read64 state src)
  | .mov32 dst src => write32 state dst (read32 state src)
  | .movz32 dst hi imm => write32 state dst (applyMovz32 hi imm)
  | .movk32 dst hi imm => write32 state dst (applyMovk32 (read32 state dst) hi imm)
  | .add32 dst l r => write32 state dst (read32 state l + read32 state r)
  | .sub32 dst l r => write32 state dst (read32 state l - read32 state r)
  | .mul32 dst l r => write32 state dst (read32 state l * read32 state r)
  | .add32Imm dst src imm => write32 state dst (read32 state src + imm)
  | .sub32Imm dst src imm => write32 state dst (read32 state src - imm)
  | .cmp32 l r => { state with flags := ⟨decide (read32 state l = read32 state r), decide (read32 state r ≤ read32 state l)⟩ }
  | .cset32 dst cond => write32 state dst (flagWord (cond.holds state.flags))
  | .stpFpLr =>
    let sp' := state.sp - 16
    { state with sp := sp', mem := write64Mem (write64Mem state.mem sp' (read64 state 29#5)) (sp' + 8) (read64 state 30#5) }
  | .ldpFpLr =>
    { write64 (write64 state 29#5 (read64Mem state.mem state.sp)) 30#5 (read64Mem state.mem (state.sp + 8)) with sp := state.sp + 16 }
  | .movFpSp => write64 state 29#5 state.sp
  | .movSpFp => { state with sp := read64 state 29#5 }
  | .subSp imm => { state with sp := state.sp - UInt64.ofNat imm }
  | .addSp imm => { state with sp := state.sp + UInt64.ofNat imm }
  | .sturFp wide rt negOff =>
    let addr := read64 state 29#5 - UInt64.ofNat negOff
    { state with mem := if wide then write64Mem state.mem addr (read64 state rt) else write32Mem state.mem addr (read32 state rt) }
  | .ldurFp wide rt negOff =>
    let addr := read64 state 29#5 - UInt64.ofNat negOff
    if wide then write64 state rt (read64Mem state.mem addr) else write32 state rt (read32Mem state.mem addr)

def finishCode (initial : State) (code : List Instr) : State := code.foldl step initial
def runCode (initial : State) (code : List Instr) : UInt64 := read64 (finishCode initial code) 0#5
def runFunction (initial : State) (bytes : List UInt8) : Option UInt64 := (decodeFunction bytes).map (runCode initial)

structure CodeMemory where
  byteAt : UInt64 → Option UInt8
  executable : UInt64 → Bool
structure ReturnObservation where
  pc : UInt64
  sp : UInt64
  x0 : UInt64
  deriving DecidableEq, Repr
structure Symbol where
  name : String
  offset : Nat
  size : Nat
  deriving DecidableEq, Repr

private def readCodeBytes (readByte : UInt64 → Option UInt8) : Nat → UInt64 → Option (List UInt8)
  | 0, _ => some []
  | count + 1, address => do return (← readByte address) :: (← readCodeBytes readByte count (address + 1))
def fetchRegion (memory : CodeMemory) (entry : UInt64) (size : Nat) : Option (List UInt8) :=
  if entry.toNat % 4 == 0 && entry.toNat + size ≤ UInt64.size then
    readCodeBytes (fun a => if memory.executable a then memory.byteAt a else none) size entry
  else none
def symbolBytes (text : List UInt8) (symbol : Symbol) : List UInt8 := (text.drop symbol.offset).take symbol.size
private def finishReturn (memory : CodeMemory) (state : State) : Option ReturnObservation :=
  let target := read64 state 30#5
  if target.toNat % 4 == 0 && memory.executable target then some ⟨target, state.sp, read64 state 0#5⟩ else none
/-- Execute a decoded AArch64 leaf at an executable aligned address through `RET` (`x30`). -/
def runLoadedFunction (initial : State) (memory : CodeMemory) (entry : UInt64) (size : Nat) : Option ReturnObservation := do
  finishReturn memory (finishCode initial (← decodeFunction (← fetchRegion memory entry size)))

/-! ### Symbolic execution with frame slot tracking -/

private inductive Op where | add | sub | mul | eq | ne | lt | le | gt | ge deriving DecidableEq
private def Op.isCommutative : Op → Bool | .add | .mul | .eq | .ne => true | _ => false
private def Op.eval : Op → UInt32 → UInt32 → UInt32
  | .add, l, r => l + r                    | .sub, l, r => l - r
  | .mul, l, r => l * r                    | .eq, l, r => flagWord (decide (l = r))
  | .ne, l, r => flagWord (decide (l ≠ r)) | .lt, l, r => flagWord (decide (l < r))
  | .le, l, r => flagWord (decide (l ≤ r)) | .gt, l, r => flagWord (decide (r < l))
  | .ge, l, r => flagWord (decide (r ≤ l))

private inductive Term where
  | input (reg : Reg) | literal (value : UInt32) | spLow (offset : Nat)
  | incomingCond (cond : Cond) | movk (hi : Bool) (imm : UInt16) (old : Term)
  | binary (op : Op) (left right : Term)
  deriving DecidableEq
private def Term.eval (initial : State) : Term → UInt32
  | .input reg => read32 initial reg | .literal value => value
  | .spLow offset => (initial.sp - UInt64.ofNat offset).toUInt32
  | .incomingCond cond => flagWord (cond.holds initial.flags)
  | .movk hi imm old => applyMovk32 (old.eval initial) hi imm
  | .binary op left right => op.eval (left.eval initial) (right.eval initial)

private inductive SymFlags where | incoming | cmp32 (left right : Term) deriving DecidableEq
private def SymFlags.eval (initial : State) : SymFlags → Flags
  | .incoming => initial.flags
  | .cmp32 l r => ⟨decide (l.eval initial = r.eval initial), decide (r.eval initial ≤ l.eval initial)⟩
private def SymFlags.condTerm (cond : Cond) : SymFlags → Term
  | .incoming => .incomingCond cond
  | .cmp32 l r => match cond with
    | .eq => .binary .eq l r | .ne => .binary .ne l r | .hs => .binary .ge l r
    | .lo => .binary .lt l r | .hi => .binary .gt l r | .ls => .binary .le l r
private theorem SymFlags.condTerm_eval (flags : SymFlags) (cond : Cond) (initial : State) :
    (flags.condTerm cond).eval initial = flagWord (cond.holds (flags.eval initial)) := by
  cases flags with
  | incoming => rfl
  | cmp32 l r =>
    cases cond <;> simp only [SymFlags.condTerm, Term.eval, Op.eval, SymFlags.eval, Cond.holds] <;>
      congr 1 <;> apply Bool.eq_iff_iff.mpr <;>
      simp only [Bool.not_eq_true', Bool.and_eq_true, Bool.or_eq_true, decide_eq_true_eq,
        decide_eq_false_iff_not, UInt32.lt_iff_toNat_lt, UInt32.le_iff_toNat_le, ← UInt32.toNat_inj] <;> omega

private inductive SymReg where | incoming (reg : Reg) | zeroExtended (word : Term) | spMinus (offset : Nat) deriving DecidableEq
private def SymReg.eval (initial : State) : SymReg → UInt64
  | .incoming reg => read64 initial reg | .zeroExtended word => (word.eval initial).toUInt64
  | .spMinus offset => initial.sp - UInt64.ofNat offset
private def SymReg.word : SymReg → Term
  | .incoming reg => if reg = 31#5 then .literal 0 else .input reg
  | .zeroExtended word => word | .spMinus offset => .spLow offset
private theorem SymReg.word_eval (reg : SymReg) (initial : State) : reg.word.eval initial = (reg.eval initial).toUInt32 := by
  cases reg with
  | incoming r => by_cases hr : r = 31#5 <;> simp [SymReg.word, SymReg.eval, Term.eval, read32, read64, hr]
  | zeroExtended _ => simp [SymReg.word, SymReg.eval, UInt32.toUInt32_toUInt64]
  | spMinus _ => rfl

private inductive SymSlot where | word64 (val : SymReg) | word32 (val : Term) deriving DecidableEq
private def validSlotDepth (d : Nat) : Bool := 8 ≤ d && d < 65536 && d % 8 == 0

private structure Symbolic where
  regs : Reg → SymReg
  spOffset : Nat
  maxFrame : Nat
  flags : SymFlags
  frame : List (Nat × SymSlot)

private def Symbolic.initial : Symbolic := ⟨SymReg.incoming, 0, 0, .incoming, []⟩
private def Symbolic.read (s : Symbolic) (reg : Reg) : SymReg := if reg = 31#5 then .zeroExtended (.literal 0) else s.regs reg
private def Symbolic.write (s : Symbolic) (dst : Reg) (val : SymReg) : Symbolic :=
  { s with regs := fun reg => if reg = dst ∧ dst ≠ 31#5 then val else s.regs reg }
private def Symbolic.writeW (s : Symbolic) (dst : Reg) (t : Term) : Symbolic := s.write dst (.zeroExtended t)
private def frameLookup (frame : List (Nat × SymSlot)) (depth : Nat) : Option SymSlot :=
  (frame.find? fun e => e.1 == depth).map Prod.snd
private def frameWrite (frame : List (Nat × SymSlot)) (depth : Nat) (slot : SymSlot) : List (Nat × SymSlot) :=
  (depth, slot) :: frame.filter (fun e => e.1 != depth)
private def Symbolic.put (s : Symbolic) (d : Nat) (slot : SymSlot) : Symbolic :=
  { s with maxFrame := max s.maxFrame d, frame := frameWrite s.frame d slot }

private def Symbolic.step (s : Symbolic) : Instr → Option Symbolic
  | .mov64 dst src => some (s.write dst (s.read src))
  | .mov32 dst src => some (s.writeW dst (s.read src).word)
  | .movz32 dst hi imm => some (s.writeW dst (.literal (applyMovz32 hi imm)))
  | .movk32 dst hi imm =>
    some (s.writeW dst (match (s.read dst).word with
      | .literal v => .literal (applyMovk32 v hi imm) | old => .movk hi imm old))
  | .add32 dst l r => some (s.writeW dst (.binary .add (s.read l).word (s.read r).word))
  | .sub32 dst l r => some (s.writeW dst (.binary .sub (s.read l).word (s.read r).word))
  | .mul32 dst l r => some (s.writeW dst (.binary .mul (s.read l).word (s.read r).word))
  | .add32Imm dst src imm => some (s.writeW dst (.binary .add (s.read src).word (.literal imm)))
  | .sub32Imm dst src imm => some (s.writeW dst (.binary .sub (s.read src).word (.literal imm)))
  | .cmp32 l r => some { s with flags := .cmp32 (s.read l).word (s.read r).word }
  | .cset32 dst cond => some (s.writeW dst (s.flags.condTerm cond))
  | .stpFpLr => let d1 := s.spOffset + 16; let d2 := s.spOffset + 8
    if validSlotDepth d1 && validSlotDepth d2 then
      some { (s.put d1 (.word64 (s.read 29#5))).put d2 (.word64 (s.read 30#5)) with spOffset := d1 } else none
  | .ldpFpLr => if 16 ≤ s.spOffset then match frameLookup s.frame s.spOffset, frameLookup s.frame (s.spOffset - 8) with
    | some (.word64 v29), some (.word64 v30) => some { (s.write 29#5 v29).write 30#5 v30 with spOffset := s.spOffset - 16 }
    | _, _ => none else none
  | .movFpSp => some (s.write 29#5 (.spMinus s.spOffset))
  | .movSpFp => match s.read 29#5 with | .spMinus d => some { s with spOffset := d } | _ => none
  | .subSp imm => if s.spOffset + imm < 65536 then some { s with spOffset := s.spOffset + imm } else none
  | .addSp imm => if imm ≤ s.spOffset then some { s with spOffset := s.spOffset - imm } else none
  | .sturFp wide rt negOff => match s.read 29#5 with
    | .spMinus fpDepth => let d := fpDepth + negOff
      if validSlotDepth d && d ≤ s.spOffset then
        some (s.put d (if wide then .word64 (s.read rt) else .word32 (s.read rt).word)) else none
    | _ => none
  | .ldurFp wide rt negOff => match s.read 29#5 with
    | .spMinus fpDepth => match frameLookup s.frame (fpDepth + negOff) with
      | some (.word64 v) => some (s.write rt (if wide then v else .zeroExtended v.word))
      | some (.word32 t) => if !wide then some (s.writeW rt t) else none
      | none => none
    | _ => none

private def Symbolic.run (state : Symbolic) : List Instr → Option Symbolic
  | [] => some state | instr :: rest => (state.step instr).bind fun next => next.run rest

/-! ### Symbolic execution soundness -/

private theorem slot_disjoint (sp : UInt64) (d1 d2 : Nat)
    (v1 : validSlotDepth d1 = true) (v2 : validSlotDepth d2 = true) (hne : d1 ≠ d2)
    (i j : Nat) (hi : i < 8) (hj : j < 8) :
    (sp - UInt64.ofNat d1) + UInt64.ofNat i ≠ (sp - UInt64.ofNat d2) + UInt64.ofNat j := by
  simp only [validSlotDepth, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at v1 v2
  rw [uint64_sub_ofNat_add_back sp d1 i (by omega), uint64_sub_ofNat_add_back sp d2 j (by omega)]
  have hcancel : ∀ x : BitVec 64, sp.toBitVec - (sp.toBitVec - x) = x := fun x => by
    simp only [BitVec.sub_eq_add_neg, BitVec.neg_add, BitVec.neg_neg, ← BitVec.add_assoc,
      show sp.toBitVec + -sp.toBitVec = 0#64 from by rw [← BitVec.sub_eq_add_neg, BitVec.sub_self], BitVec.zero_add]
  intro eq; have h := congrArg (fun x : UInt64 => (sp.toBitVec - x.toBitVec).toNat) eq
  simp only [UInt64.toBitVec_sub, hcancel, uint64_ofNat_toBitVec, BitVec.toNat_ofNat,
    Nat.mod_eq_of_lt (by omega : d1 - i < 2 ^ 64), Nat.mod_eq_of_lt (by omega : d2 - j < 2 ^ 64)] at h
  omega

private theorem outside_frame_disjoint (sp addr : UInt64) (maxFrame d i : Nat)
    (outside : ∀ k < maxFrame, addr ≠ sp - UInt64.ofNat (k + 1)) (hdLo : 8 ≤ d) (hdHi : d ≤ maxFrame) (hi : i < 8) :
    addr ≠ (sp - UInt64.ofNat d) + UInt64.ofNat i := by
  rw [uint64_sub_ofNat_add_back sp d i (by omega), show d - i = (d - i - 1) + 1 by omega]
  exact outside (d - i - 1) (by omega)

private def SlotMatches (initial : State) (mem : Memory) (depth : Nat) : SymSlot → Prop
  | .word64 val => read64Mem mem (initial.sp - UInt64.ofNat depth) = val.eval initial
  | .word32 val => read32Mem mem (initial.sp - UInt64.ofNat depth) = val.eval initial

private structure Matches (sym : Symbolic) (initial actual : State) : Prop where
  regsEq : ∀ r, read64 actual r = (sym.read r).eval initial
  spEq : actual.sp = initial.sp - UInt64.ofNat sym.spOffset
  flagsEq : actual.flags = sym.flags.eval initial
  frameValid : ∀ entry ∈ sym.frame,
    validSlotDepth entry.1 = true ∧ entry.1 ≤ sym.maxFrame ∧ SlotMatches initial actual.mem entry.1 entry.2
  outsideEq : ∀ addr, (∀ k < sym.maxFrame, addr ≠ initial.sp - UInt64.ofNat (k + 1)) → actual.mem addr = initial.mem addr

private theorem Matches.initial_ok (initial : State) : Matches Symbolic.initial initial initial where
  regsEq r := by by_cases hr : r = 31#5 <;> simp [Symbolic.initial, Symbolic.read, SymReg.eval, Term.eval, read64, hr]
  spEq := by simp [Symbolic.initial]
  flagsEq := rfl; frameValid _ h := by simp [Symbolic.initial] at h
  outsideEq _ _ := rfl

section
variable {sym : Symbolic} {initial actual : State} (m : Matches sym initial actual)
include m

private theorem Matches.read32Eq (r : Reg) : read32 actual r = (sym.read r).word.eval initial := by
  rw [SymReg.word_eval, ← m.regsEq r]; rfl
private theorem Matches.spSub (k : Nat) : actual.sp - UInt64.ofNat k = initial.sp - UInt64.ofNat (sym.spOffset + k) := by
  rw [m.spEq, uint64_sub_ofNat_add]
private theorem Matches.spAdd {k : Nat} (hk : k ≤ sym.spOffset) :
    actual.sp + UInt64.ofNat k = initial.sp - UInt64.ofNat (sym.spOffset - k) := by
  rw [m.spEq, uint64_sub_ofNat_add_back _ _ _ hk]
private theorem Matches.fpAddr {fpDepth : Nat} (hfp : sym.read 29#5 = .spMinus fpDepth) (negOff : Nat) :
    read64 actual 29#5 - UInt64.ofNat negOff = initial.sp - UInt64.ofNat (fpDepth + negOff) := by
  rw [m.regsEq 29#5, hfp, SymReg.eval, uint64_sub_ofNat_add]
private theorem Matches.withSp {off : Nat} {sp' : UInt64} (hsp : sp' = initial.sp - UInt64.ofNat off) :
    Matches { sym with spOffset := off } initial { actual with sp := sp' } := { m with spEq := hsp }
private theorem Matches.withFlags {f : SymFlags} {fl : Flags} (hf : fl = f.eval initial) :
    Matches { sym with flags := f } initial { actual with flags := fl } := { m with flagsEq := hf }

private theorem Matches.writeReg (dst : Reg) (val : SymReg) :
    Matches (sym.write dst val) initial (write64 actual dst (val.eval initial)) where
  regsEq r := by
    have h0 := m.regsEq r
    by_cases hr : r = 31#5 <;> by_cases hd : dst = 31#5 <;> by_cases eq : r = dst <;>
      simp_all [read64, write64, Symbolic.write, Symbolic.read, SymReg.eval, Term.eval]
  spEq := m.spEq; flagsEq := m.flagsEq; frameValid := m.frameValid; outsideEq := m.outsideEq

private theorem Matches.writeWord (dst : Reg) (t : Term) :
    Matches (sym.writeW dst t) initial (write32 actual dst (t.eval initial)) := m.writeReg dst (.zeroExtended t)

private theorem Matches.lookupSlot {d : Nat} {slot : SymSlot} (found : frameLookup sym.frame d = some slot) :
    SlotMatches initial actual.mem d slot := by
  obtain ⟨⟨k, s⟩, hf, rfl⟩ := Option.map_eq_some_iff.mp found
  have hk : k = d := beq_iff_eq.mp (List.find?_some (p := fun e : Nat × SymSlot => e.1 == d) hf)
  exact hk ▸ (m.frameValid _ (List.mem_of_find?_eq_some hf)).2.2

private theorem Matches.writeFrame (d : Nat) (vd : validSlotDepth d = true)
    (slot : SymSlot) (bs : List UInt8) (hlen : bs.length ≤ 8)
    (hsame : SlotMatches initial (writeBytes actual.mem (initial.sp - UInt64.ofNat d) bs) d slot) :
    Matches (sym.put d slot) initial { actual with mem := writeBytes actual.mem (initial.sp - UInt64.ofNat d) bs } where
  regsEq := m.regsEq; spEq := m.spEq; flagsEq := m.flagsEq
  frameValid entry hmem := by
    simp only [Symbolic.put, frameWrite, List.mem_cons, List.mem_filter, bne_iff_ne] at hmem
    rcases hmem with rfl | ⟨oldMem, hne⟩
    · exact ⟨vd, Nat.le_max_right _ _, hsame⟩
    · obtain ⟨vOld, boundOld, matchOld⟩ := m.frameValid entry oldMem
      refine ⟨vOld, Nat.le_trans boundOld (Nat.le_max_left _ _), ?_⟩
      cases hslot : entry.2 <;> simp only [SlotMatches, hslot, read64Mem, read32Mem] at matchOld ⊢
      all_goals rw [readBytes_writeBytes_disjoint _ _ _ _ _ fun i hi j hj =>
        slot_disjoint initial.sp entry.1 d vOld vd hne i j (by omega) (by omega)]; exact matchOld
  outsideEq addr outside := by
    have hdLo : 8 ≤ d := by simp only [validSlotDepth, Bool.and_eq_true, decide_eq_true_eq] at vd; exact vd.1.1
    dsimp only; rw [writeBytes_lookup_outside]
    · exact m.outsideEq addr fun k hk => outside k (Nat.lt_of_lt_of_le hk (Nat.le_max_left _ _))
    · intro i hi; exact outside_frame_disjoint initial.sp addr (max sym.maxFrame d) d i outside hdLo (Nat.le_max_right _ _) (by omega)

private theorem Matches.writeFrame64 (d : Nat) (vd : validSlotDepth d = true) (val : SymReg) :
    Matches (sym.put d (.word64 val)) initial { actual with mem := write64Mem actual.mem (initial.sp - UInt64.ofNat d) (val.eval initial) } :=
  m.writeFrame d vd (.word64 val) (u64ToBytesLE (val.eval initial)) (by simp [u64ToBytesLE]) (by
    rw [SlotMatches, read64Mem, show readBytes (writeBytes actual.mem (initial.sp - UInt64.ofNat d) (u64ToBytesLE (val.eval initial)))
      (initial.sp - UInt64.ofNat d) 8 = u64ToBytesLE (val.eval initial) from readBytes_writeBytes_same _ _ _ (Nat.le_refl 8)]
    exact u64_le_roundtrip _)

private theorem Matches.writeFrame32 (d : Nat) (vd : validSlotDepth d = true) (val : Term) :
    Matches (sym.put d (.word32 val)) initial { actual with mem := write32Mem actual.mem (initial.sp - UInt64.ofNat d) (val.eval initial) } :=
  m.writeFrame d vd (.word32 val) (u32ToBytesLE (val.eval initial)) (by simp [u32ToBytesLE]) (by
    rw [SlotMatches, read32Mem, show readBytes (writeBytes actual.mem (initial.sp - UInt64.ofNat d) (u32ToBytesLE (val.eval initial)))
      (initial.sp - UInt64.ofNat d) 4 = u32ToBytesLE (val.eval initial) from readBytes_writeBytes_same _ _ _ (by simp [u32ToBytesLE])]
    exact u32_le_roundtrip _)
end

private theorem Symbolic.step_sound {sym sym' : Symbolic} {initial actual : State} {instr : Instr}
    (m : Matches sym initial actual) (hstep : sym.step instr = some sym') :
    Matches sym' initial (AArch64Translation.step actual instr) := by
  cases instr with
  | mov64 dst src => cases hstep; simpa [AArch64Translation.step, m.regsEq] using m.writeReg dst (sym.read src)
  | mov32 dst src => cases hstep; simpa [AArch64Translation.step, m.read32Eq] using m.writeWord dst (sym.read src).word
  | movz32 dst hi imm => cases hstep; exact m.writeWord dst (.literal (applyMovz32 hi imm))
  | movk32 dst hi imm =>
    cases hstep; simp only [AArch64Translation.step, m.read32Eq]; cases (sym.read dst).word <;> exact m.writeWord dst _
  | add32 dst l r | sub32 dst l r | mul32 dst l r | add32Imm dst l r | sub32Imm dst l r =>
    cases hstep; simp only [AArch64Translation.step, m.read32Eq]; exact m.writeWord dst _
  | cmp32 l r => cases hstep; exact m.withFlags (by simp [SymFlags.eval, m.read32Eq])
  | cset32 dst c => cases hstep; simpa [AArch64Translation.step, m.flagsEq, ← SymFlags.condTerm_eval] using m.writeWord dst _
  | movFpSp => cases hstep; simpa [AArch64Translation.step, SymReg.eval, m.spEq] using m.writeReg 29#5 (.spMinus sym.spOffset)
  | movSpFp =>
    cases hfp : sym.read 29#5 <;> simp [Symbolic.step, hfp] at hstep; subst hstep
    exact m.withSp (by simpa [hfp, SymReg.eval] using m.regsEq 29#5)
  | subSp imm => simp only [Symbolic.step] at hstep; split at hstep <;> simp_all; subst hstep; exact m.withSp (m.spSub imm)
  | addSp imm => simp only [Symbolic.step] at hstep; split at hstep <;> simp_all; subst hstep; exact m.withSp (m.spAdd ‹_›)
  | stpFpLr =>
    simp only [Symbolic.step] at hstep; (split at hstep <;> try cases hstep)
    rename_i hvalid; obtain ⟨vd1, vd2⟩ := Bool.and_eq_true_iff.mp hvalid
    have hsp' : actual.sp - 16 = initial.sp - UInt64.ofNat (sym.spOffset + 16) := m.spSub 16
    have hsp2 : (initial.sp - UInt64.ofNat (sym.spOffset + 16)) + 8 = initial.sp - UInt64.ofNat (sym.spOffset + 8) := by
      rw [show (8 : UInt64) = UInt64.ofNat 8 from rfl, uint64_sub_ofNat_add_back _ _ 8 (by omega), show sym.spOffset + 16 - 8 = sym.spOffset + 8 by omega]
    simp only [AArch64Translation.step, hsp', hsp2, m.regsEq 29#5, m.regsEq 30#5]
    exact ((m.writeFrame64 _ vd1 (sym.read 29#5)).writeFrame64 _ vd2 (sym.read 30#5)).withSp rfl
  | ldpFpLr =>
    simp only [Symbolic.step] at hstep; (split at hstep <;> try cases hstep)
    rename_i hge; (split at hstep <;> try cases hstep); rename_i v29 v30 h1 h2
    have hv29 : read64Mem actual.mem actual.sp = v29.eval initial := by rw [m.spEq]; exact m.lookupSlot h1
    have hv30 : read64Mem actual.mem (actual.sp + 8) = v30.eval initial := by
      rw [show (8 : UInt64) = UInt64.ofNat 8 from rfl, m.spAdd (by omega)]; exact m.lookupSlot h2
    simp only [AArch64Translation.step, hv29, hv30]; exact ((m.writeReg 29#5 v29).writeReg 30#5 v30).withSp (m.spAdd hge)
  | sturFp wide rt negOff =>
    cases hfp : sym.read 29#5 <;> simp [Symbolic.step, hfp] at hstep; obtain ⟨⟨vd, _⟩, rfl⟩ := hstep
    cases wide <;> simp only [AArch64Translation.step, m.fpAddr hfp negOff, m.regsEq rt, m.read32Eq rt, Bool.false_eq_true, ↓reduceIte]
    · exact m.writeFrame32 _ vd (sym.read rt).word
    · exact m.writeFrame64 _ vd (sym.read rt)
  | ldurFp wide rt negOff =>
    cases hfp : sym.read 29#5 <;> simp [Symbolic.step, hfp] at hstep
    rename_i fpDepth; (split at hstep <;> try cases hstep)
    · rename_i v hslot; have hmem := m.lookupSlot hslot
      cases wide <;> simp only [AArch64Translation.step, m.fpAddr hfp negOff]
      · rw [read32Mem_eq_read64Mem_toUInt32, hmem, ← SymReg.word_eval]; exact m.writeWord rt v.word
      · rw [hmem]; exact m.writeReg rt v
    · rename_i t hslot; cases wide <;> simp at hstep; subst hstep
      simp only [AArch64Translation.step, m.fpAddr hfp negOff, Bool.false_eq_true, ↓reduceIte]; rw [m.lookupSlot hslot]; exact m.writeWord rt t

private theorem Symbolic.run_sound {sym sym' : Symbolic} {initial actual : State} {code : List Instr}
    (m : Matches sym initial actual) (hrun : sym.run code = some sym') :
    Matches sym' initial (finishCode actual code) := by
  induction code generalizing sym actual with
  | nil => cases hrun; exact m
  | cons instr rest ih =>
    simp only [Symbolic.run, Option.bind_eq_some_iff] at hrun
    obtain ⟨mid, hstep, hrest⟩ := hrun; exact ih (Symbolic.step_sound m hstep) hrest

/-! ### Source-to-machine correspondence -/

def sourceArguments (arity : Nat) (initial : State) : Env arity :=
  Vector.ofFn fun index => read32 initial (argumentRegister index.val)
def observeArguments (decl : Declaration) (arguments : Env decl.arity.val) : Option UInt64 :=
  (ScalarSource.eval arguments decl.body).toOption.map fun v => (encodeValue (ty := decl.result) v).toUInt64
def observeSource (decl : Declaration) (initial : State) : Option UInt64 :=
  observeArguments decl (sourceArguments decl.arity.val initial)

/-- Load low 32-bit AAPCS64 argument words into `x0..x7`, retaining high halves and other state. -/
def withSourceArguments (initial : State) (arguments : Env arity) : State :=
  { initial with regs := fun reg =>
      if h : reg.toNat < 8 ∧ reg.toNat < arity then
        (initial.regs reg &&& 0xffffffff00000000) ||| arguments[reg.toNat].toUInt64
      else initial.regs reg }

theorem sourceArguments_withSourceArguments (initial : State) (arguments : Env arity) (bound : arity ≤ 8) :
    sourceArguments arity (withSourceArguments initial arguments) = arguments := by
  ext index inBounds
  have hRegNat : (argumentRegister index).toNat = index := by
    simp [argumentRegister, BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega : index < 32)]
  have hNotZero : argumentRegister index ≠ 31#5 := fun eq => by
    have := congrArg BitVec.toNat eq; rw [hRegNat] at this; simp at this; omega
  have mask : (0xffffffff00000000 : UInt64).toUInt32 = 0 := by decide
  simp only [sourceArguments, Vector.getElem_ofFn, read32, read64, hNotZero, ↓reduceIte,
    withSourceArguments, hRegNat, Nat.lt_of_lt_of_le inBounds bound, inBounds, and_self, ↓reduceDIte,
    UInt64.toUInt32_or, UInt64.toUInt32_and, UInt32.toUInt32_toUInt64, mask, UInt32.and_zero, UInt32.zero_or]

private def paired (op : Term → Term → Term) (left right : Option Term) : Option Term :=
  left.bind fun l => right.map (op l)
private def sourceTerm : Expr arity ty → Option Term
  | .arg index => some (.input (argumentRegister index.val))
  | .literal value => some (.literal value)
  | .truth value => some (.literal (flagWord value))
  | .binary op l r => paired (.binary (match op with | .add => .add | .sub => .sub | .mul => .mul)) (sourceTerm l) (sourceTerm r)
  | .compare op l r =>
    paired (.binary (match op with | .eq => .eq | .ne => .ne | .lt => .lt | .le => .le | .gt => .gt | .ge => .ge))
      (sourceTerm l) (sourceTerm r)
  | _ => none

private theorem sourceWord {args : Env arity} {expression : Expr arity .u32} {word : UInt32}
    (encoded : (eval args expression).toOption.map encodeValue = some word) : eval args expression = .ok word := by
  cases h : eval args expression <;> simp [h, Except.toOption, encodeValue] at encoded ⊢; exact encoded

private theorem sourceTerm_sound (initial : State) (expression : Expr arity ty) (term : Term)
    (translated : sourceTerm expression = some term) :
    (ScalarSource.eval (sourceArguments arity initial) expression).toOption.map encodeValue = some (term.eval initial) := by
  induction expression generalizing term with
  | arg _ => cases translated; simp [ScalarSource.eval, Except.toOption, sourceArguments, encodeValue, Term.eval]
  | literal _ | truth _ => cases translated; rfl
  | divide | ite => simp [sourceTerm] at translated
  | binary op _ _ ihL ihR | compare op _ _ ihL ihR =>
    simp only [sourceTerm, paired, Option.bind_eq_some_iff, Option.map_eq_some_iff] at translated
    obtain ⟨l, lOk, r, rOk, rfl⟩ := translated
    cases op <;> rw [eval, sourceWord (ihL l lOk), sourceWord (ihR r rOk)] <;> rfl

/-- Term equivalence up to commutativity of `+`, `*`, `==`, `!=` and reflection of `<`/`>`, `<=`/`>=`. -/
private def termEquiv : Term → Term → Bool
  | .input r1, .input r2 => r1 == r2
  | .literal v1, .literal v2 => v1 == v2
  | .binary op1 l1 r1, .binary op2 l2 r2 =>
    if op1 == op2 then (termEquiv l1 l2 && termEquiv r1 r2) || (op1.isCommutative && termEquiv l1 r2 && termEquiv r1 l2)
    else match op1, op2 with | .lt, .gt | .gt, .lt | .le, .ge | .ge, .le => termEquiv l1 r2 && termEquiv r1 l2 | _, _ => false
  | _, _ => false

private theorem op_comm_eval {op : Op} (hcomm : op.isCommutative = true) (a b : UInt32) : op.eval a b = op.eval b a := by
  cases op <;> simp [Op.isCommutative, Op.eval, UInt32.add_comm, UInt32.mul_comm, eq_comm] at hcomm ⊢

private theorem termEquiv_sound (t1 t2 : Term) (heq : termEquiv t1 t2 = true) (initial : State) :
    t1.eval initial = t2.eval initial := by
  induction t1 generalizing t2 with
  | input _ | literal _ => cases t2 <;> simp [termEquiv] at heq; subst heq; rfl
  | spLow _ | incomingCond _ | movk _ _ _ => cases t2 <;> simp [termEquiv] at heq
  | binary op1 l1 r1 ihL ihR =>
    cases t2 <;> simp only [termEquiv] at heq <;> try contradiction
    rename_i op2 l2 r2; by_cases hop : op1 = op2
    · subst hop; simp only [beq_self_eq_true, ↓reduceIte, Bool.or_eq_true, Bool.and_eq_true] at heq
      rcases heq with ⟨hl, hr⟩ | ⟨⟨hcomm, hl⟩, hr⟩
      · simp only [Term.eval, ihL l2 hl, ihR r2 hr]
      · simp only [Term.eval, ihL r2 hl, ihR l2 hr, op_comm_eval hcomm]
    · simp only [beq_false_of_ne hop, Bool.false_eq_true, ↓reduceIte] at heq
      cases op1 <;> cases op2 <;> simp at heq
      all_goals obtain ⟨hl, hr⟩ := heq; simp only [Term.eval, ihL r2 hl, ihR l2 hr]; rfl

/-! ### Validator entry points and soundness theorems -/

private def preservedRegsList : List Reg := [19#5, 20#5, 21#5, 22#5, 23#5, 24#5, 25#5, 26#5, 27#5, 28#5, 29#5, 30#5]
private theorem mem_preservedRegsList (reg : Reg) (hp : preservedOnReturn reg = true) :
    reg ∈ preservedRegsList := by revert reg hp; decide
private def preservesABI (sym : Symbolic) : Bool :=
  sym.spOffset == 0 && preservedRegsList.all (fun reg => sym.read reg == .incoming reg)

/-- Validate one AArch64 leaf against its typed source declaration, returning max frame extent (`0` = frameless). -/
def acceptsWithFrame (decl : Declaration) (bytes : List UInt8) : Option Nat :=
  if decl.arity.val ≤ 8 then
    match decodeFunction bytes, sourceTerm decl.body with
    | some code, some expected => match Symbolic.initial.run code with
      | some final => match preservesABI final, final.read 0#5 with
        | true, .zeroExtended actual => if termEquiv actual expected then some final.maxFrame else none
        | _, _ => none
      | none => none
    | _, _ => none
  else none

/-- Boolean acceptance predicate matching `X86Translation.accepts`. -/
def accepts (decl : Declaration) (bytes : List UInt8) : Bool := (acceptsWithFrame decl bytes).isSome

private theorem acceptedWithFrameWitness {decl : Declaration} {bytes : List UInt8} {maxFrame : Nat}
    (h : acceptsWithFrame decl bytes = some maxFrame) :
    decl.arity.val ≤ 8 ∧
    ∃ code expected final actual,
      decodeFunction bytes = some code ∧ sourceTerm decl.body = some expected ∧
      Symbolic.initial.run code = some final ∧ preservesABI final = true ∧
      final.read 0#5 = .zeroExtended actual ∧ termEquiv actual expected = true ∧ final.maxFrame = maxFrame := by
  unfold acceptsWithFrame at h
  (split at h <;> try cases h); rename_i harity
  (split at h <;> try cases h); rename_i code expected hdec hsrc
  (split at h <;> try cases h); rename_i final hrun
  (split at h <;> try cases h); rename_i actual habi hret
  split at h
  · rename_i heq; cases h; exact ⟨harity, code, expected, final, actual, hdec, hsrc, hrun, habi, hret, heq, rfl⟩
  · cases h

theorem accepts_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) :
    runFunction initial bytes = observeSource decl initial := by
  obtain ⟨_, hwf⟩ := Option.isSome_iff_exists.mp accepted
  obtain ⟨_, code, expected, final, actual, hdec, hsrc, hrun, _, hret, heq, _⟩ := acceptedWithFrameWitness hwf
  have hx0 : runCode initial code = (expected.eval initial).toUInt64 := by
    simp only [runCode, (Symbolic.run_sound (Matches.initial_ok initial) hrun).regsEq 0#5, hret, SymReg.eval,
      termEquiv_sound actual expected heq initial]
  simpa [runFunction, hdec, hx0, observeSource, observeArguments, Option.map_map, Function.comp_def] using
    (congrArg (Option.map UInt32.toUInt64) (sourceTerm_sound initial decl.body expected hsrc)).symm

theorem accepts_inputs_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) (arguments : Env decl.arity.val) :
    runFunction (withSourceArguments initial arguments) bytes = observeArguments decl arguments := by
  obtain ⟨_, hwf⟩ := Option.isSome_iff_exists.mp accepted
  rw [accepts_sound accepted, observeSource, sourceArguments_withSourceArguments _ _ (acceptedWithFrameWitness hwf).1]

theorem accepts_preserves_abi {decl : Declaration} {bytes : List UInt8} {code : List Instr}
    (accepted : accepts decl bytes = true) (decoded : decodeFunction bytes = some code) (initial : State) :
    (finishCode initial code).sp = initial.sp ∧
    (∀ reg, preservedOnReturn reg = true → read64 (finishCode initial code) reg = read64 initial reg) := by
  obtain ⟨_, hwf⟩ := Option.isSome_iff_exists.mp accepted
  obtain ⟨_, _, _, final, _, hdec, _, hrun, habi, _, _, _⟩ := acceptedWithFrameWitness hwf
  rw [decoded] at hdec; cases hdec; have m := Symbolic.run_sound (Matches.initial_ok initial) hrun
  obtain ⟨hsp, hregs⟩ := Bool.and_eq_true_iff.mp habi
  refine ⟨by simpa [beq_iff_eq.mp hsp] using m.spEq, fun reg hpres => ?_⟩
  simpa [beq_iff_eq.mp (List.all_eq_true.mp hregs reg (mem_preservedRegsList reg hpres)), SymReg.eval] using m.regsEq reg

theorem accepts_preserves_outside_frame {decl : Declaration} {bytes : List UInt8}
    {code : List Instr} {maxFrame : Nat} (accepted : acceptsWithFrame decl bytes = some maxFrame)
    (decoded : decodeFunction bytes = some code) (initial : State) :
    ∀ addr, (∀ k < maxFrame, addr ≠ initial.sp - UInt64.ofNat (k + 1)) →
      (finishCode initial code).mem addr = initial.mem addr := by
  obtain ⟨_, _, _, final, _, hdec, _, hrun, _, _, _, hframeEq⟩ := acceptedWithFrameWitness accepted
  rw [decoded] at hdec; cases hdec; rw [← hframeEq]
  exact (Symbolic.run_sound (Matches.initial_ok initial) hrun).outsideEq

theorem accepts_frameless_preserves_memory {decl : Declaration} {bytes : List UInt8} {code : List Instr}
    (accepted : acceptsWithFrame decl bytes = some 0) (decoded : decodeFunction bytes = some code) (initial : State) :
    (finishCode initial code).mem = initial.mem :=
  funext fun addr => accepts_preserves_outside_frame accepted decoded initial addr (fun _ hk => by omega)

theorem accepts_parsed_sound {source : ByteArray} {declarations : List Declaration}
    (parsed : ScalarParse.parseFreestanding source = some declarations) (bytes : Declaration → List UInt8)
    (accepted : ∀ decl ∈ declarations, accepts decl (bytes decl) = true) :
    ∃ text, ModuleSpells declarations text ∧ (ScalarParse.freestandingPrefix ++ text).toUTF8 = source ∧
      (exportNames declarations).Nodup ∧
      ∀ decl ∈ declarations, ∀ initial, runFunction initial (bytes decl) = observeSource decl initial := by
  obtain ⟨text, spells, exactSource, distinctNames⟩ := ScalarParse.parseFreestanding_sound parsed
  exact ⟨text, spells, exactSource, distinctNames, fun decl present => accepts_sound (accepted decl present)⟩

theorem accepts_loaded_sound {decl : Declaration} {bytes : List UInt8}
    (accepted : accepts decl bytes = true) (initial : State) (memory : CodeMemory) (entry : UInt64) (size : Nat)
    (loaded : fetchRegion memory entry size = some bytes)
    (lrAligned : (read64 initial 30#5).toNat % 4 = 0)
    (lrExecutable : memory.executable (read64 initial 30#5) = true) :
    runLoadedFunction initial memory entry size =
      (observeSource decl initial).map (fun value => ⟨read64 initial 30#5, initial.sp, value⟩) := by
  obtain ⟨_, hwf⟩ := Option.isSome_iff_exists.mp accepted
  obtain ⟨_, code, _, _, _, decoded, _⟩ := acceptedWithFrameWitness hwf
  have ⟨spPres, regPres⟩ := accepts_preserves_abi accepted decoded initial
  have hret := accepts_sound accepted initial; simp only [runFunction, decoded, Option.map_some] at hret
  simp [runLoadedFunction, loaded, decoded, finishReturn, regPres 30#5 (by decide), spPres, lrAligned, lrExecutable, ← hret, runCode]

/-! ### Whole-module ELF validation -/

private def acceptsObject {elf : List UInt8} (declarations : List Declaration) (object : ELFText.Object elf) : Bool :=
  let sourceNames := exportNames declarations; let objectNames := object.exports.map (·.name)
  decide (sourceNames.length = objectNames.length) && objectNames.all (fun name => sourceNames.contains name) &&
    declarations.all fun decl => match object.exports.find? (·.name == decl.name.spelling) with
      | some sym => accepts decl (sym.body object.text).bytes | none => false

/-- Whole-object soundness property shared by `acceptsDeclaredModule_sound` and `acceptsModule_sound`. -/
abbrev ObjectExportsSound {elf : List UInt8} (declarations : List Declaration) (object : ELFText.Object elf) : Prop :=
  (∀ entry ∈ object.sections,
    (entry.header.kind = 4 ∨ entry.header.kind = 9 ∨ entry.header.kind = 19) → entry.header.size = 0) ∧
  (∀ sym ∈ object.exports, sym.name ∈ exportNames declarations) ∧
  (∀ decl ∈ declarations,
    ∃ sym ∈ object.exports, sym.name = decl.name.spelling ∧
      let bytes := (sym.body object.text).bytes
      (∀ initial, runFunction initial bytes = observeSource decl initial) ∧
      (∀ initial arguments, runFunction (withSourceArguments initial arguments) bytes = observeArguments decl arguments) ∧
      ∃ code maxFrame,
        decodeFunction bytes = some code ∧ acceptsWithFrame decl bytes = some maxFrame ∧
        (∀ initial, (finishCode initial code).sp = initial.sp) ∧
        (∀ initial reg, preservedOnReturn reg = true → read64 (finishCode initial code) reg = read64 initial reg) ∧
        (∀ initial addr, (∀ k < maxFrame, addr ≠ initial.sp - UInt64.ofNat (k + 1)) →
          (finishCode initial code).mem addr = initial.mem addr))

private theorem acceptsObject_sound {elf : List UInt8} {declarations : List Declaration}
    {object : ELFText.Object elf} (accepted : acceptsObject declarations object = true) :
    ObjectExportsSound declarations object := by
  simp only [acceptsObject, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at accepted
  obtain ⟨⟨_, hobjInSrc⟩, hdecls⟩ := accepted
  refine ⟨fun _ hmem hreloc => ELFText.no_nonempty_relocations object hmem hreloc,
    fun sym hsym => List.contains_iff_mem.mp (hobjInSrc sym.name (List.mem_map.mpr ⟨sym, hsym, rfl⟩)), fun decl hdecl => ?_⟩
  have hcheck := hdecls decl hdecl
  cases hfind : object.exports.find? (·.name == decl.name.spelling) with
  | none => simp [hfind] at hcheck
  | some sym =>
    simp only [hfind] at hcheck
    obtain ⟨maxFrame, hwf⟩ := Option.isSome_iff_exists.mp hcheck
    obtain ⟨_, code, _, _, _, hdec, _⟩ := acceptedWithFrameWitness hwf
    exact ⟨sym, List.mem_of_find?_eq_some hfind,
      beq_iff_eq.mp (List.find?_some (p := fun s : ELFText.Export object.textSection.header.size => s.name == decl.name.spelling) hfind),
      accepts_sound hcheck, accepts_inputs_sound hcheck, code, maxFrame, hdec, hwf,
      fun i => (accepts_preserves_abi hcheck hdec i).1, fun i => (accepts_preserves_abi hcheck hdec i).2,
      accepts_preserves_outside_frame hwf hdec⟩

/-- Kernel-reducible whole-module validator checking exact freestanding spelling and all ELF64 exports. -/
def acceptsDeclaredModule (source : ByteArray) (declarations : List Declaration) (elf : List UInt8) : Bool :=
  decide (source.data = (ScalarParse.freestandingPrefix ++ renderModule declarations).toUTF8.data) &&
    decide (exportNames declarations).Nodup &&
    match ELFText.extract .aarch64 elf with | some object => acceptsObject declarations object | none => false

theorem acceptsDeclaredModule_sound {source : ByteArray} {declarations : List Declaration} {elf : List UInt8}
    (accepted : acceptsDeclaredModule source declarations elf = true) :
    ∃ (text : String) (object : ELFText.Object elf),
      ModuleSpells declarations text ∧ (ScalarParse.freestandingPrefix ++ text).toUTF8 = source ∧
      (exportNames declarations).Nodup ∧ ELFText.extract .aarch64 elf = some object ∧
      ObjectExportsSound declarations object := by
  cases helf : ELFText.extract .aarch64 elf with
  | none => simp [acceptsDeclaredModule, helf] at accepted
  | some object =>
    simp only [acceptsDeclaredModule, helf, Bool.and_eq_true, decide_eq_true_eq] at accepted
    exact ⟨renderModule declarations, object, renderModule_spells declarations, ByteArray.ext accepted.1.1.symm,
      accepted.1.2, rfl, acceptsObject_sound accepted.2⟩

/-- Validate a canonical freestanding Dew module directly against an AArch64 ELF64 object. -/
def acceptsModule (source : ByteArray) (elf : List UInt8) : Bool :=
  match ScalarParse.parseFreestanding source, ELFText.extract .aarch64 elf with
  | some declarations, some object => acceptsObject declarations object | _, _ => false

theorem acceptsModule_sound {source : ByteArray} {elf : List UInt8}
    (accepted : acceptsModule source elf = true) :
    ∃ (declarations : List Declaration) (text : String) (object : ELFText.Object elf),
      ScalarParse.parseFreestanding source = some declarations ∧ ModuleSpells declarations text ∧
      (ScalarParse.freestandingPrefix ++ text).toUTF8 = source ∧ (exportNames declarations).Nodup ∧
      ELFText.extract .aarch64 elf = some object ∧ ObjectExportsSound declarations object := by
  cases hparse : ScalarParse.parseFreestanding source with
  | none => simp [acceptsModule, hparse] at accepted
  | some declarations => cases helf : ELFText.extract .aarch64 elf with
    | none => simp [acceptsModule, hparse, helf] at accepted
    | some object =>
      simp only [acceptsModule, hparse, helf] at accepted
      obtain ⟨text, spells, exactSource, distinctNames⟩ := ScalarParse.parseFreestanding_sound hparse
      exact ⟨declarations, text, object, rfl, spells, exactSource, distinctNames, rfl, acceptsObject_sound accepted⟩

end Dewdrop.AArch64Translation

#audit_dewdrop_proofs Dewdrop.AArch64Translation
