import Dewdrop.NativeSpillMemory

/-! The SP, FP, and memory projection of self_host/30_backends/aarch64.dew's
arm_stack_probe, entered after stp x29,x30,[sp,#-16]! and mov x29,sp.
Counter setup, SUBS, and B.NE leave these three components unchanged.
The dynamic trace below expands the taken page loop and the optional tail.
The entered frame is already mapped, so this model has no OS fault handler. -/
namespace Dewdrop.ArmStackProbe

open ReferenceStorage (Memory)
open NativeSpillMemory (read write)

def pageCount (extent : BitVec 32) : Nat := (extent >>> (12 : Nat)).toNat

def remainder (extent : BitVec 32) : Nat := (extent &&& 4095#32).toNat

theorem pageCount_eq (extent : BitVec 32) : pageCount extent = extent.toNat / 4096 := by
  simp [pageCount, Nat.shiftRight_eq_div_pow]

theorem remainder_eq (extent : BitVec 32) : remainder extent = extent.toNat % 4096 := by
  unfold remainder
  rw [BitVec.toNat_and]
  exact Nat.and_two_pow_sub_one_eq_mod extent.toNat 12

theorem pageCount_positive {extent : BitVec 32} (called : 4096 ≤ extent.toNat) :
    0 < pageCount extent := by
  rw [pageCount_eq]
  omega

/-- A positive W16 counter decrements without wrapping, and the emitted B.NE
returns to the page subtraction exactly when another iteration remains. -/
theorem counter_step (count : BitVec 32) (positive : 0 < count.toNat) :
    (count - 1).toNat = count.toNat - 1 ∧
      (count - 1 ≠ 0 ↔ 1 < count.toNat) := by
  have one : (1 : BitVec 32) ≤ count := by change 1 ≤ count.toNat; omega
  have next : (count - 1).toNat = count.toNat - 1 := BitVec.toNat_sub_of_le one
  refine ⟨next, ?_⟩
  simp only [ne_eq, ← BitVec.toNat_inj, next]
  change count.toNat - 1 ≠ 0 ↔ 1 < count.toNat
  omega

theorem aligned_tail {extent : BitVec 32} (aligned : extent.toNat % 16 = 0)
    (present : remainder extent ≠ 0) :
    16 ≤ remainder extent ∧ remainder extent < 4096 ∧ remainder extent % 16 = 0 := by
  rw [remainder_eq] at *
  omega

inductive Instruction where
  | subSP (amount : Nat)
  | storeZero
  | control
  deriving DecidableEq

private def tail (amount : Nat) : List Instruction :=
  if amount = 0 then [] else [.subSP amount, .storeZero]

def pageLoop : Nat → List Instruction → List Instruction
  | 0, rest => rest
  | pages + 1, rest => [.subSP 4096, .storeZero, .control, .control] ++ pageLoop pages rest

/-- One emitted backedge unfolds exactly one page iteration at a positive count. -/
theorem pageLoop_unfold (counter : BitVec 32) (positive : 0 < counter.toNat)
    (rest : List Instruction) :
    pageLoop counter.toNat rest = [.subSP 4096, .storeZero, .control, .control] ++
      (if counter - 1 ≠ 0 then pageLoop (counter - 1).toNat rest else rest) := by
  obtain ⟨stepped, backedge⟩ := counter_step counter positive
  have unfoldCount : counter.toNat = (counter.toNat - 1) + 1 := by omega
  conv => lhs; rw [unfoldCount, pageLoop]
  rw [stepped]
  split
  · rfl
  · rename_i exit
    have last : counter.toNat - 1 = 0 := by
      have := mt backedge.mpr exit
      omega
    rw [last, pageLoop]

/-- Header MOVZ and optional MOVK, then one SUB/STR/SUBS/B.NE group per page,
then SUB/STR for a nonzero remainder. -/
def schedule (extent : BitVec 32) : List Instruction :=
  let pages := pageCount extent
  let body := pageLoop pages (tail (remainder extent))
  .control :: if pages < 65536 then body else .control :: body

def Instruction.cost : Instruction → Nat
  | .subSP amount => amount
  | _ => 0

def distance : List Instruction → Nat
  | [] => 0
  | insn :: rest => insn.cost + distance rest

private theorem pageLoop_distance (pages : Nat) (rest : List Instruction) :
    distance (pageLoop pages rest) = 4096 * pages + distance rest := by
  induction pages with
  | zero => simp [pageLoop]
  | succ pages ih =>
    simp only [pageLoop, List.cons_append, List.nil_append, distance, Instruction.cost, ih]
    omega

theorem schedule_distance (extent : BitVec 32) : distance (schedule extent) = extent.toNat := by
  have rest : distance (tail (remainder extent)) = remainder extent := by
    unfold tail
    split <;> simp_all [distance, Instruction.cost]
  unfold schedule
  simp only [distance, Instruction.cost, Nat.zero_add]
  split <;> simp only [distance, Instruction.cost, Nat.zero_add, pageLoop_distance, rest] <;>
    rw [pageCount_eq, remainder_eq] <;> omega

structure State where
  sp : Nat
  fp : Nat
  memory : Memory

def step (state : State) : Instruction → State
  | .subSP amount => { state with sp := state.sp - amount }
  | .storeZero => { state with memory := write state.memory state.sp .wide 0 }
  | .control => state

theorem subSP_word {sp amount : Nat} (room : amount ≤ sp) (addressFit : sp < 2^64) :
    (BitVec.ofNat 64 sp - BitVec.ofNat 64 amount).toNat = sp - amount := by
  have spWord : (BitVec.ofNat 64 sp).toNat = sp := Nat.mod_eq_of_lt addressFit
  have amountWord : (BitVec.ofNat 64 amount).toNat = amount :=
    Nat.mod_eq_of_lt (Nat.lt_of_le_of_lt room addressFit)
  rw [BitVec.toNat_sub_of_le (by rwa [BitVec.le_def, amountWord, spWord]), spWord, amountWord]

def run (state : State) : List Instruction → State
  | [] => state
  | insn :: rest => run (step state insn) rest

/-- Every store touches eight mapped bytes. Each subtraction also has enough
address space below SP to execute without a 64-bit wrap. -/
def safeSteps (mapped : Nat → Prop) (state : State) : List Instruction → Prop
  | [] => True
  | insn :: rest =>
    insn.cost ≤ state.sp ∧ state.sp < 2^64 ∧
      (insn = .storeZero → ∀ i < 8, mapped (state.sp + i)) ∧
      safeSteps mapped (step state insn) rest

/-- The frame starts after the caller's FP/LR pair was pushed. The available
frame and the saved pair are contiguous, mapped, and in the 64-bit address
space. Entry is the probe branch, which handles extents of at least a page. -/
structure Frame (mapped : Nat → Prop) (fp : Nat) (extent : BitVec 32) : Prop where
  page : 4096 ≤ extent.toNat
  allocated : extent.toNat ≤ fp
  addressFit : fp + 16 < 2^64
  fpAligned : fp % 16 = 0
  extentAligned : extent.toNat % 16 = 0
  available : ∀ addr, fp - extent.toNat ≤ addr → addr < fp + 16 → mapped addr

private def Instruction.allowedAt (spent : Nat) : Instruction → Prop
  | .subSP amount => amount % 16 = 0
  | .storeZero => 16 ≤ spent
  | .control => True

private def wellPlaced (spent : Nat) : List Instruction → Prop
  | [] => True
  | insn :: rest => insn.allowedAt spent ∧ wellPlaced (spent + insn.cost) rest

private theorem pageLoop_placed (pages spent : Nat) (rest : List Instruction)
    (endPlaced : wellPlaced (spent + 4096 * pages) rest) :
    wellPlaced spent (pageLoop pages rest) := by
  induction pages generalizing spent with
  | zero => simpa [pageLoop] using endPlaced
  | succ pages ih =>
    simp only [pageLoop, List.cons_append, List.nil_append, wellPlaced, Instruction.allowedAt,
      Instruction.cost, Nat.add_zero]
    refine ⟨by decide, by omega, trivial, trivial, ih (spent + 4096) ?_⟩
    rw [show spent + 4096 + 4096 * pages = spent + 4096 * (pages + 1) by omega]
    exact endPlaced

private theorem schedule_placed (extent : BitVec 32) (aligned : extent.toNat % 16 = 0) :
    wellPlaced 0 (schedule extent) := by
  have lowAligned : remainder extent % 16 = 0 := by rw [remainder_eq]; omega
  have body : wellPlaced 0 (pageLoop (pageCount extent) (tail (remainder extent))) := by
    apply pageLoop_placed
    unfold tail
    split
    · trivial
    · rename_i present
      have low := (aligned_tail aligned present).1
      exact ⟨lowAligned, by change 16 ≤ (0 + 4096 * pageCount extent) + remainder extent; omega,
        trivial⟩
  unfold schedule
  simp only [wellPlaced, Instruction.allowedAt, Instruction.cost, Nat.add_zero, true_and]
  split
  · exact body
  · exact ⟨trivial, body⟩

private theorem take_placed {instructions : List Instruction} {spent : Nat}
    (placed : wellPlaced spent instructions) (count : Nat) :
    wellPlaced spent (instructions.take count) := by
  induction instructions generalizing spent count with
  | nil => simp [wellPlaced]
  | cons insn rest ih =>
    cases count with
    | zero => trivial
    | succ count => exact ⟨placed.1, ih placed.2 count⟩

private theorem distance_take (instructions : List Instruction) (count : Nat) :
    distance (instructions.take count) ≤ distance instructions := by
  induction instructions generalizing count with
  | nil => simp [distance]
  | cons insn rest ih =>
    cases count with
    | zero => exact Nat.zero_le _
    | succ count => exact Nat.add_le_add_left (ih count) insn.cost

private theorem run_invariant {mapped fp extent} (frame : Frame mapped fp extent)
    (instructions : List Instruction) (spent : Nat) (state : State)
    (placed : wellPlaced spent instructions) (bounded : spent + distance instructions ≤ extent.toNat)
    (aligned : spent % 16 = 0) (current : state.sp = fp - spent) :
    let endState := run state instructions
    endState.sp = fp - (spent + distance instructions) ∧
      endState.sp % 16 = 0 ∧ endState.fp = state.fp ∧
      (∀ addr, fp ≤ addr → endState.memory addr = state.memory addr) ∧
      safeSteps mapped state instructions := by
  induction instructions generalizing spent state with
  | nil =>
    have fpAligned := frame.fpAligned
    exact ⟨by simpa [run, distance] using current, by change state.sp % 16 = 0; omega,
      rfl, fun _ _ => rfl, trivial⟩
  | cons insn rest ih =>
    let next := step state insn
    have allocated := frame.allocated
    have spend : spent + insn.cost + distance rest ≤ extent.toNat := by
      unfold distance at bounded
      omega
    have below (touch : insn = .storeZero) : state.sp + 8 ≤ fp := by
      subst insn
      have minimum : 16 ≤ spent := placed.1
      omega
    have nextSP : next.sp = fp - (spent + insn.cost) := by
      cases insn <;> simp [next, step, Instruction.cost, current, Nat.sub_sub]
    have nextAligned : (spent + insn.cost) % 16 = 0 := by
      cases insn with
      | subSP amount =>
        have multiple : amount % 16 = 0 := placed.1
        change (spent + amount) % 16 = 0
        omega
      | storeZero | control => exact aligned
    have unchanged (addr : Nat) (saved : fp ≤ addr) : next.memory addr = state.memory addr := by
      cases insn with
      | subSP | control => rfl
      | storeZero =>
        have limit := below rfl
        exact ReferenceStorage.store_unchanged_outside _ _ _ _ _ (.inr (by
          change state.sp + 8 ≤ addr
          omega))
    have nextFP : next.fp = state.fp := by cases insn <;> rfl
    obtain ⟨spEq, spAligned, fpEq, bytes, accesses⟩ :=
      ih (spent + insn.cost) next placed.2 spend nextAligned nextSP
    refine ⟨?_, spAligned, fpEq.trans nextFP,
      fun addr saved => (bytes addr saved).trans (unchanged addr saved), ?_⟩
    · simpa only [run, distance, Nat.add_assoc, next] using spEq
    · have addressFit := frame.addressFit
      refine ⟨by omega, by omega, ?_, accesses⟩
      intro isStore i inside
      have limit := below isStore
      exact frame.available _ (by omega) (by omega)

/-- All instruction prefixes, including the cut between a SUB and STR,
preserve both the frame-pointer register and every byte at or above FP. -/
theorem run_prefix (frame : Frame mapped fp extent) (before : Memory) (count : Nat) :
    let instructions := (schedule extent).take count
    let endState := run ⟨fp, fp, before⟩ instructions
    endState.sp = fp - distance instructions ∧ endState.sp % 16 = 0 ∧ endState.fp = fp ∧
      (∀ addr, fp ≤ addr → endState.memory addr = before addr) ∧
      safeSteps mapped ⟨fp, fp, before⟩ instructions := by
  have bound := distance_take (schedule extent) count
  rw [schedule_distance] at bound
  simpa only [Nat.zero_add] using
    run_invariant frame ((schedule extent).take count) 0 ⟨fp, fp, before⟩
      (take_placed (schedule_placed extent frame.extentAligned) count)
      (by simpa only [Nat.zero_add]) rfl (by simp)

theorem full_sp (frame : Frame mapped fp extent) (before : Memory) :
    (run ⟨fp, fp, before⟩ (schedule extent)).sp = fp - extent.toNat := by
  have final := (run_prefix frame before (schedule extent).length).1
  rwa [List.take_length, schedule_distance] at final

structure Restored where
  sp : Nat
  fp : BitVec 64
  lr : BitVec 64

/-- MOV SP,X29 followed by LDP X29,X30,[SP],#16. -/
def recover (state : State) : Restored :=
  ⟨state.fp + 16, read state.memory state.fp .wide, read state.memory (state.fp + 8) .wide⟩

/-- The set-FP recovery is independent of the amount already subtracted or
touched. The restored pair equals the words saved at probe entry. -/
theorem recover_prefix (frame : Frame mapped fp extent) (before : Memory) (count : Nat) :
    recover (run ⟨fp, fp, before⟩ ((schedule extent).take count)) =
      ⟨fp + 16, read before fp .wide, read before (fp + 8) .wide⟩ := by
  obtain ⟨_, _, fpEq, bytes, _⟩ := run_prefix frame before count
  let after := run ⟨fp, fp, before⟩ ((schedule extent).take count)
  have readSaved (addr : Nat) (saved : fp ≤ addr) :
      read after.memory addr .wide = read before addr .wide := by
    unfold NativeSpillMemory.read
    congr 1
    funext index
    exact bytes _ (by omega)
  have stable : after.fp = fp := fpEq
  change Restored.mk (after.fp + 16) (read after.memory after.fp .wide)
    (read after.memory (after.fp + 8) .wide) = _
  rw [stable, readSaved _ (Nat.le_refl _), readSaved _ (Nat.le_add_right _ _)]

end Dewdrop.ArmStackProbe
