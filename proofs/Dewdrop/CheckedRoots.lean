import Std
import Dewdrop.AxiomAudit

/-!
# Checked root tapes and staged output emission

Models `runtime/checked/roots.dew` (`root_at`, `round_root_pages`, `dd_reserve`, `dd_check`,
`record_offset`, `dd_length`, `dd_emit`) and the 8-slot root table + staged output buffer
(`runtime/checked/layout.md`) under explicit `Host` contracts and ordered `Event` logs.
-/

namespace Dewdrop.CheckedRoots

def rootCount : Nat := 8
def rootTableOffset : Nat := 128
def rootEntryBytes : Nat := 32
def pageSize : Nat := 65536
def pageMask : UInt32 := 4294901760
def maxRootBytes : Nat := 1073741824

inductive Outcome (α : Type) where
  | ok (value : α)
  | trap (code : Nat)
  deriving DecidableEq, Repr

def root_at (context : UInt64) (index : UInt32) : Outcome UInt64 :=
  if index ≥ 8 then .trap 20 else .ok (context + (128 : UInt64) + (index.toUInt64 <<< 5))
def round_root_pages (bytes : UInt32) : UInt32 := (bytes + 65535) &&& pageMask

structure RootTape where
  base : UInt64
  count : UInt32
  stride : UInt32
  capacity : UInt32
  committed : UInt32
  reserved : UInt32
  bytes : Nat → UInt8
def RootTape.empty : RootTape :=
  { base := 0, count := 0, stride := 0, capacity := 0, committed := 0, reserved := 0, bytes := fun _ => 0 }

structure OutputBuffer where
  output : UInt64
  written : UInt32
  outCapacity : UInt32
  bytes : Nat → UInt8
def OutputBuffer.empty : OutputBuffer := { output := 0, written := 0, outCapacity := 0, bytes := fun _ => 0 }

structure State where
  tapes : Fin 8 → RootTape
  output : OutputBuffer
def State.empty : State := { tapes := fun _ => RootTape.empty, output := OutputBuffer.empty }
def State.setTape (st : State) (idx : Fin 8) (tape : RootTape) : State :=
  { st with tapes := fun j => if j = idx then tape else st.tapes j }

structure Host where
  reserveRoot : Fin 8 → UInt32 → Option UInt64
  commitRoot : Fin 8 → UInt64 → UInt32 → UInt32 → Bool
  resizeScratch : UInt64 → UInt64 → UInt64 → UInt64
  takeScratch : UInt64 → UInt64

inductive Event where
  | reserveRoot (root : Fin 8) (reserved : UInt32) (base : UInt64)
  | commitRoot (root : Fin 8) (base : UInt64) (committed next : UInt32)
  | clearRoot (root : Fin 8) (base : UInt64) (position stride committed countBefore : UInt32)
  | publishCount (root : Fin 8) (newCount : UInt32)
  | resizeOutput (oldOutput newOutput : UInt64) (oldCapacity nextCapacity : UInt32)
  | takeOutput (newOutput : UInt64) (nextCapacity : UInt32)
  | copyOutputPrefix (dest src : UInt64) (written : UInt32)
  | releaseOutput (oldOutput : UInt64) (oldCapacity : UInt32)
  | copyRootToOutput (root : Fin 8) (base : UInt64) (position : UInt32)
      (dest : UInt64) (written stride committed outCapacity : UInt32)
  | publishWritten (newWritten : UInt32)
  deriving DecidableEq, Repr

structure Result (α : Type) where
  outcome : Outcome α
  state : State
  events : List Event

def clearRange (mem : Nat → UInt8) (position len : Nat) : Nat → UInt8 :=
  fun i => if position ≤ i ∧ i < position + len then 0 else mem i
def copyRange (dst src : Nat → UInt8) (dstPos srcPos len : Nat) : Nat → UInt8 :=
  fun i => if dstPos ≤ i ∧ i < dstPos + len then src (srcPos + (i - dstPos)) else dst i

/-! ### `root_at` and `round_root_pages` -/

theorem root_at_trap20_iff (context : UInt64) (index : UInt32) :
    root_at context index = .trap 20 ↔ 8 ≤ index.toNat := by
  unfold root_at; by_cases h : index ≥ 8
  · exact ⟨fun _ => h, fun _ => by simp [h]⟩
  · have : index.toNat < 8 := Nat.lt_of_not_ge h; simp [h]; omega
theorem root_at_offset (context : UInt64) (index : UInt32) (hlt : index.toNat < 8) :
    root_at context index = .ok (context + UInt64.ofNat (rootTableOffset + index.toNat * rootEntryBytes)) ∧
      rootTableOffset + index.toNat * rootEntryBytes + rootEntryBytes ≤ 384 := by
  refine ⟨?_, by unfold rootTableOffset rootEntryBytes; omega⟩
  have hng : ¬ (index ≥ 8) := Nat.not_le.mpr hlt
  unfold root_at; simp only [hng, ↓reduceIte]; congr 1; apply UInt64.toNat_inj.mp
  have hshl : (index.toUInt64 <<< 5).toNat = index.toNat * 32 := by
    rw [UInt64.toNat_shiftLeft, show (5 : UInt64).toNat % 64 = 5 by decide, Nat.shiftLeft_eq, UInt32.toNat_toUInt64]; exact Nat.mod_eq_of_lt (by omega)
  have hrhs : (UInt64.ofNat (rootTableOffset + index.toNat * rootEntryBytes)).toNat = 128 + index.toNat * 32 := by
    unfold rootTableOffset rootEntryBytes; rw [UInt64.toNat_ofNat']; exact Nat.mod_eq_of_lt (by omega)
  rw [UInt64.toNat_add, UInt64.toNat_add, UInt64.toNat_add, hshl, show (128 : UInt64).toNat = 128 by decide, hrhs, Nat.mod_add_mod]; congr 1; omega
private theorem and_pageMask_eq (x : Nat) (hx : x < 2 ^ 32) : x &&& pageMask.toNat = (x / 65536) * 65536 := by
  rw [show (x / 65536) * 65536 = (x >>> 16) <<< 16 by rw [Nat.shiftLeft_eq, Nat.shiftRight_eq_div_pow], show pageMask.toNat = (2 ^ 16 - 1) <<< 16 by decide]
  apply Nat.eq_of_testBit_eq; intro i
  rw [Nat.testBit_and, Nat.testBit_shiftLeft, Nat.testBit_shiftLeft, Nat.testBit_shiftRight, Nat.testBit_two_pow_sub_one]
  by_cases hi16 : 16 ≤ i
  · by_cases hi32 : i < 32
    · simp [hi16, show i - 16 < 16 by omega, show 16 + (i - 16) = i by omega]
    · have hx0 : x.testBit i = false := Nat.testBit_lt_two_pow (Nat.lt_of_lt_of_le hx (Nat.pow_le_pow_right (by decide) (by omega)))
      simp [hi16, show ¬(i - 16 < 16) by omega, show 16 + (i - 16) = i by omega, hx0]
  · simp [hi16]
theorem round_root_pages_no_overflow (bytes : UInt32) (h : bytes.toNat ≤ maxRootBytes) :
    bytes.toNat + 65535 < 2 ^ 32 ∧ (bytes + 65535).toNat = bytes.toNat + 65535 := by
  unfold maxRootBytes at h
  exact ⟨by omega, by rw [UInt32.toNat_add, show (65535 : UInt32).toNat = 65535 by decide]; exact Nat.mod_eq_of_lt (by omega)⟩
theorem round_root_pages_toNat (bytes : UInt32) (h : bytes.toNat ≤ maxRootBytes) :
    (round_root_pages bytes).toNat = ((bytes.toNat + 65535) / 65536) * 65536 := by
  obtain ⟨hlt, hadd⟩ := round_root_pages_no_overflow bytes h
  rw [round_root_pages, UInt32.toNat_and, hadd]; exact and_pageMask_eq _ hlt
theorem round_root_pages_dvd (bytes : UInt32) (h : bytes.toNat ≤ maxRootBytes) :
    pageSize ∣ (round_root_pages bytes).toNat :=
  round_root_pages_toNat bytes h ▸ ⟨(bytes.toNat + 65535) / 65536, by unfold pageSize; omega⟩
theorem round_root_pages_bounds (bytes : UInt32) (h : bytes.toNat ≤ maxRootBytes) :
    bytes.toNat ≤ (round_root_pages bytes).toNat ∧ (round_root_pages bytes).toNat ≤ maxRootBytes := by
  rw [round_root_pages_toNat bytes h]; unfold maxRootBytes at *; omega
theorem round_root_pages_mono (a b : UInt32) (hab : a.toNat ≤ b.toNat) (hb : b.toNat ≤ maxRootBytes) :
    (round_root_pages a).toNat ≤ (round_root_pages b).toNat := by
  rw [round_root_pages_toNat a (Nat.le_trans hab hb), round_root_pages_toNat b hb]
  exact Nat.mul_le_mul_right 65536 (Nat.div_le_div_right (by omega))
theorem round_root_pages_zero : round_root_pages 0 = 0 := by decide

/-! ### Output capacity growth loop (`dd_emit`) -/

private theorem ui32_ne_zero_of_pos {x : UInt32} (h : 0 < x.toNat) : x ≠ 0 :=
  fun h0 => by rw [h0] at h; exact Nat.lt_irrefl 0 h
private theorem uint32_shl1_toNat {x : UInt32} (hx : x.toNat ≤ maxRootBytes) : (x <<< 1).toNat = 2 * x.toNat := by
  rw [UInt32.toNat_shiftLeft, show (1 : UInt32).toNat % 32 = 1 by decide, Nat.shiftLeft_eq]
  unfold maxRootBytes at hx; rw [Nat.mod_eq_of_lt (by omega)]; omega
private theorem growOutput_decreasing {cap : UInt32} (hne : cap ≠ 0) (hle : cap.toNat ≤ maxRootBytes) :
    (maxRootBytes + 1) - (cap <<< 1).toNat < (maxRootBytes + 1) - cap.toNat := by
  have : 0 < cap.toNat := Nat.pos_of_ne_zero fun h0 => hne (UInt32.toNat_inj.mp h0)
  rw [uint32_shl1_toNat hle]; omega

def growOutputLoop (cap needed : UInt32) : UInt32 :=
  if cap < needed ∧ cap ≠ 0 ∧ cap.toNat ≤ maxRootBytes then growOutputLoop (cap <<< 1) needed else cap
termination_by (maxRootBytes + 1) - cap.toNat
decreasing_by rename_i h; exact growOutput_decreasing h.2.1 h.2.2
def growOutputSteps (cap needed : UInt32) : Nat :=
  if cap < needed ∧ cap ≠ 0 ∧ cap.toNat ≤ maxRootBytes then 1 + growOutputSteps (cap <<< 1) needed else 0
termination_by (maxRootBytes + 1) - cap.toNat
decreasing_by rename_i h; exact growOutput_decreasing h.2.1 h.2.2
def nextOutputCapacity (capacity needed : UInt32) : UInt32 :=
  growOutputLoop (if capacity < 65536 then 65536 else capacity) needed
def nextOutputSteps (capacity needed : UInt32) : Nat :=
  growOutputSteps (if capacity < 65536 then 65536 else capacity) needed

theorem growOutputLoop_unfold (cap needed : UInt32) (hpos : 0 < cap.toNat) (hneeded : needed.toNat ≤ maxRootBytes) :
    growOutputLoop cap needed = if cap < needed then growOutputLoop (cap <<< 1) needed else cap := by
  rw [growOutputLoop]; by_cases hlt : cap < needed
  · have : cap.toNat < needed.toNat := hlt; rw [ite_eq_left ⟨hlt, ui32_ne_zero_of_pos hpos, by omega⟩, ite_eq_left hlt]
  · rw [ite_eq_right fun h => hlt h.1, ite_eq_right hlt]
private theorem pow2_le_maxRootBytes {k : Nat} (hk : k ≤ 30) : 2 ^ k ≤ maxRootBytes := by
  simpa [maxRootBytes] using Nat.pow_le_pow_right (by decide : 0 < 2) hk
private theorem growOutputLoop_pow2_aux (rem k : Nat) (cap needed : UInt32) (hrem : 30 - k = rem)
    (hkLow : 16 ≤ k) (hkHigh : k ≤ 30) (hcap : cap.toNat = 2 ^ k) (hneeded : needed.toNat ≤ maxRootBytes) :
    (∃ k', k ≤ k' ∧ k' ≤ 30 ∧ (growOutputLoop cap needed).toNat = 2 ^ k') ∧
      needed.toNat ≤ (growOutputLoop cap needed).toNat ∧ (growOutputLoop cap needed).toNat ≤ maxRootBytes ∧
      growOutputSteps cap needed ≤ rem := by
  induction rem generalizing k cap with
  | zero =>
    have hmax : cap.toNat = maxRootBytes := by rw [hcap, show k = 30 by omega]; rfl
    have hnl : ¬ (cap < needed) := fun h => by have : cap.toNat < needed.toNat := h; omega
    rw [growOutputLoop, growOutputSteps, ite_eq_right fun h => hnl h.1, ite_eq_right fun h => hnl h.1]
    exact ⟨⟨k, Nat.le_refl _, hkHigh, hcap⟩, by omega, by omega, Nat.le_refl _⟩
  | succ rem ih =>
    rw [growOutputLoop, growOutputSteps]; by_cases hlt : cap < needed
    · have : cap.toNat < needed.toNat := hlt
      have hcond : cap < needed ∧ cap ≠ 0 ∧ cap.toNat ≤ maxRootBytes := ⟨hlt, ui32_ne_zero_of_pos (hcap ▸ Nat.two_pow_pos k), by omega⟩
      rw [ite_eq_left hcond, ite_eq_left hcond]
      have hkLt : k < 30 := Classical.byContradiction fun hge => by have : cap.toNat = maxRootBytes := (by rw [hcap, show k = 30 by omega]; rfl); omega
      obtain ⟨⟨k', _, _, _⟩, _, _, _⟩ := ih (k + 1) (cap <<< 1) (by omega) (by omega) (by omega) (by rw [uint32_shl1_toNat hcond.2.2, hcap, Nat.pow_succ]; omega)
      exact ⟨⟨k', by omega, by omega, ‹_›⟩, ‹_›, ‹_›, by omega⟩
    · rw [ite_eq_right fun h => hlt h.1, ite_eq_right fun h => hlt h.1]
      exact ⟨⟨k, Nat.le_refl _, hkHigh, hcap⟩, Nat.not_lt.mp hlt, hcap ▸ pow2_le_maxRootBytes hkHigh, Nat.zero_le _⟩

def ValidOutputCapacity (cap : UInt32) : Prop := cap = 0 ∨ ∃ k, 16 ≤ k ∧ k ≤ 30 ∧ cap.toNat = 2 ^ k
theorem validOutputCapacity_dvd (cap : UInt32) (h : ValidOutputCapacity cap) : pageSize ∣ cap.toNat := by
  rcases h with rfl | ⟨k, hkLow, _, hpow⟩
  · exact ⟨0, rfl⟩
  · exact ⟨2 ^ (k - 16), by rw [hpow, show 2 ^ k = 2 ^ (k - 16) * 2 ^ 16 by rw [← Nat.pow_add, Nat.sub_add_cancel hkLow]]; unfold pageSize; omega⟩
theorem validOutputCapacity_le (cap : UInt32) (h : ValidOutputCapacity cap) : cap.toNat ≤ maxRootBytes := by
  rcases h with rfl | ⟨_, _, hkHigh, hpow⟩
  · unfold maxRootBytes; decide
  · exact hpow ▸ pow2_le_maxRootBytes hkHigh
theorem nextOutputCapacity_spec (capacity needed : UInt32)
    (hcap : ValidOutputCapacity capacity) (hneeded : needed.toNat ≤ maxRootBytes) :
    (∃ k, 16 ≤ k ∧ k ≤ 30 ∧ (nextOutputCapacity capacity needed).toNat = 2 ^ k) ∧
      pageSize ∣ (nextOutputCapacity capacity needed).toNat ∧ needed.toNat ≤ (nextOutputCapacity capacity needed).toNat ∧
      (nextOutputCapacity capacity needed).toNat ≤ maxRootBytes ∧ nextOutputSteps capacity needed ≤ 15 := by
  unfold nextOutputCapacity nextOutputSteps
  have ⟨k, hkLow, hkHigh, hpow⟩ : ∃ k, 16 ≤ k ∧ k ≤ 30 ∧ (if capacity < 65536 then (65536 : UInt32) else capacity).toNat = 2 ^ k := by
    rcases hcap with rfl | ⟨k, hkLow, hkHigh, hpow⟩
    · exact ⟨16, Nat.le_refl _, by decide, by decide⟩
    · have hnl : ¬ (capacity < 65536) := fun h => by
        have : capacity.toNat < (65536 : UInt32).toNat := h; have : 2 ^ 16 ≤ 2 ^ k := Nat.pow_le_pow_right (by decide) hkLow
        have : (65536 : UInt32).toNat = 2 ^ 16 := (by decide); omega
      exact ⟨k, hkLow, hkHigh, by simpa [hnl] using hpow⟩
  obtain ⟨⟨k', _, _, hpow'⟩, hneed, hmax, _⟩ := growOutputLoop_pow2_aux (30 - k) k _ needed rfl hkLow hkHigh hpow hneeded
  exact ⟨⟨k', by omega, by omega, hpow'⟩, validOutputCapacity_dvd _ (Or.inr ⟨k', by omega, by omega, hpow'⟩), hneed, hmax, by omega⟩

/-! ### Root tape and state invariants -/

structure TapeValid (tape : RootTape) : Prop where
  uninit : tape.stride = 0 → tape.count = 0 ∧ tape.capacity = 0 ∧ tape.committed = 0 ∧ tape.reserved = 0
  initCap : tape.stride ≠ 0 → tape.capacity ≠ 0
  countLeCap : tape.count.toNat ≤ tape.capacity.toNat
  extentBound : tape.stride.toNat * tape.capacity.toNat ≤ maxRootBytes
  committedCovers : tape.count.toNat * tape.stride.toNat ≤ tape.committed.toNat
  committedLeReserved : tape.committed.toNat ≤ tape.reserved.toNat
  committedAligned : pageSize ∣ tape.committed.toNat
  reservedAligned : pageSize ∣ tape.reserved.toNat
  reservedExact : tape.reserved = round_root_pages (UInt32.ofNat (tape.stride.toNat * tape.capacity.toNat))
theorem TapeValid.reservedLeMax {tape : RootTape} (h : TapeValid tape) : tape.reserved.toNat ≤ maxRootBytes := by
  rw [h.reservedExact]
  have hof : (UInt32.ofNat (tape.stride.toNat * tape.capacity.toNat)).toNat = tape.stride.toNat * tape.capacity.toNat := by
    rw [UInt32.toNat_ofNat']; have := h.extentBound; unfold maxRootBytes at this; exact Nat.mod_eq_of_lt (by omega)
  exact (round_root_pages_bounds _ (by rw [hof]; exact h.extentBound)).2
theorem TapeValid.empty : TapeValid RootTape.empty :=
  ⟨fun _ => ⟨rfl, rfl, rfl, rfl⟩, fun h => False.elim (h rfl), by decide, by unfold maxRootBytes; decide,
   by decide, by decide, ⟨0, rfl⟩, ⟨0, rfl⟩, by decide⟩

structure OutputValid (out : OutputBuffer) : Prop where
  writtenLeCap : out.written.toNat ≤ out.outCapacity.toNat
  capValid : ValidOutputCapacity out.outCapacity
  ptrIffCap : out.output = 0 ↔ out.outCapacity = 0
theorem OutputValid.capLeMax {out : OutputBuffer} (h : OutputValid out) : out.outCapacity.toNat ≤ maxRootBytes :=
  validOutputCapacity_le out.outCapacity h.capValid
theorem OutputValid.writtenLeMax {out : OutputBuffer} (h : OutputValid out) : out.written.toNat ≤ maxRootBytes :=
  Nat.le_trans h.writtenLeCap h.capLeMax
theorem OutputValid.empty : OutputValid OutputBuffer.empty := ⟨by decide, Or.inl rfl, ⟨fun _ => rfl, fun _ => rfl⟩⟩

structure StateValid (st : State) : Prop where
  tapes : ∀ i : Fin 8, TapeValid (st.tapes i)
  output : OutputValid st.output
theorem StateValid.empty : StateValid State.empty := ⟨fun _ => TapeValid.empty, OutputValid.empty⟩

/-! ### Checked runtime root operations -/

def reserveInit (host : Host) (idx : Fin 8) (tape : RootTape) (stride capacity : UInt32) (bytes : UInt64) :
    Outcome (RootTape × List Event) :=
  if tape.stride = 0 then match host.reserveRoot idx (round_root_pages bytes.toUInt32) with
    | none => .trap 22
    | some base => .ok ({ tape with base := base, stride := stride, capacity := capacity, reserved := round_root_pages bytes.toUInt32 },
                        [.reserveRoot idx (round_root_pages bytes.toUInt32) base])
  else .ok (tape, [])
def reserveCommit (host : Host) (idx : Fin 8) (tape : RootTape) (next : UInt32) (ev : List Event) :
    Outcome (RootTape × List Event) :=
  if next > tape.committed then
    if !host.commitRoot idx tape.base tape.committed next then .trap 25
    else .ok ({ tape with committed := next }, ev ++ [.commitRoot idx tape.base tape.committed next])
  else .ok (tape, ev)
def dd_reserve (host : Host) (st : State) (root_index stride capacity : UInt32) : Result UInt32 :=
  if hidx : root_index.toNat < 8 then
    if stride = 0 ∨ capacity = 0 ∨ stride.toUInt64 * capacity.toUInt64 > UInt64.ofNat maxRootBytes then { outcome := .trap 21, state := st, events := [] }
    else match reserveInit host ⟨root_index.toNat, hidx⟩ (st.tapes ⟨root_index.toNat, hidx⟩) stride capacity (stride.toUInt64 * capacity.toUInt64) with
    | .trap code => { outcome := .trap code, state := st, events := [] }
    | .ok (tape1, ev1) =>
      if tape1.stride ≠ stride ∨ tape1.capacity ≠ capacity then { outcome := .trap 23, state := st.setTape ⟨root_index.toNat, hidx⟩ tape1, events := ev1 }
      else if tape1.count ≥ capacity then { outcome := .trap 24, state := st.setTape ⟨root_index.toNat, hidx⟩ tape1, events := ev1 }
      else match reserveCommit host ⟨root_index.toNat, hidx⟩ tape1 (round_root_pages (tape1.count * stride + stride)) ev1 with
      | .trap code => { outcome := .trap code, state := st.setTape ⟨root_index.toNat, hidx⟩ tape1, events := ev1 }
      | .ok (tape2, ev2) =>
        { outcome := .ok tape1.count
          state := st.setTape ⟨root_index.toNat, hidx⟩
            { tape2 with bytes := clearRange tape2.bytes (tape1.count * stride).toNat stride.toNat, count := tape1.count + 1 }
          events := ev2 ++ [.clearRoot ⟨root_index.toNat, hidx⟩ tape2.base (tape1.count * stride) stride tape2.committed tape1.count,
                            .publishCount ⟨root_index.toNat, hidx⟩ (tape1.count + 1)] }
  else { outcome := .trap 20, state := st, events := [] }

def dd_check (st : State) (root_index id : UInt32) : Outcome UInt32 :=
  if hidx : root_index.toNat < 8 then if id ≥ (st.tapes ⟨root_index.toNat, hidx⟩).count then .trap 26 else .ok id else .trap 20
def record_offset (tape : RootTape) (id stride : UInt32) : Outcome UInt32 :=
  if id ≥ tape.count then .trap 26 else if stride ≠ tape.stride then .trap 27 else .ok (id * stride)
def dd_length (st : State) (root_index : UInt32) : Outcome UInt32 :=
  if hidx : root_index.toNat < 8 then .ok (st.tapes ⟨root_index.toNat, hidx⟩).count else .trap 20

private def emitGrowTo (host : Host) (out : OutputBuffer) (nc : UInt32) : Outcome (OutputBuffer × List Event) :=
  if out.output ≠ 0 ∧ host.resizeScratch out.output out.outCapacity.toUInt64 nc.toUInt64 ≠ 0 then
    .ok ({ out with output := host.resizeScratch out.output out.outCapacity.toUInt64 nc.toUInt64, outCapacity := nc },
         [.resizeOutput out.output (host.resizeScratch out.output out.outCapacity.toUInt64 nc.toUInt64) out.outCapacity nc])
  else if host.takeScratch nc.toUInt64 = 0 then .trap 31
  else .ok ({ out with output := host.takeScratch nc.toUInt64, outCapacity := nc },
    if out.output ≠ 0 then [.takeOutput (host.takeScratch nc.toUInt64) nc, .copyOutputPrefix (host.takeScratch nc.toUInt64) out.output out.written,
      .releaseOutput out.output out.outCapacity] else [.takeOutput (host.takeScratch nc.toUInt64) nc])
def emitGrow (host : Host) (out : OutputBuffer) (needed : UInt32) : Outcome (OutputBuffer × List Event) :=
  if needed > out.outCapacity then emitGrowTo host out (nextOutputCapacity out.outCapacity needed) else .ok (out, [])
def dd_emit (host : Host) (st : State) (root_index id stride : UInt32) : Result UInt32 :=
  if hidx : root_index.toNat < 8 then match record_offset (st.tapes ⟨root_index.toNat, hidx⟩) id stride with
    | .trap code => { outcome := .trap code, state := st, events := [] }
    | .ok position =>
      if stride > UInt32.ofNat maxRootBytes - st.output.written then { outcome := .trap 30, state := st, events := [] }
      else match emitGrow host st.output (st.output.written + stride) with
      | .trap code => { outcome := .trap code, state := st, events := [] }
      | .ok (out1, ev1) =>
        { outcome := .ok 0
          state := { st with output := { out1 with bytes := copyRange out1.bytes (st.tapes ⟨root_index.toNat, hidx⟩).bytes st.output.written.toNat position.toNat stride.toNat, written := st.output.written + stride } }
          events := ev1 ++ [.copyRootToOutput ⟨root_index.toNat, hidx⟩ (st.tapes ⟨root_index.toNat, hidx⟩).base position (out1.output + st.output.written.toUInt64) st.output.written stride (st.tapes ⟨root_index.toNat, hidx⟩).committed out1.outCapacity,
            .publishWritten (st.output.written + stride)] }
  else { outcome := .trap 20, state := st, events := [] }

/-! ### Phase-level helper lemmas -/

private theorem u32_pair_mul_no_overflow (stride capacity : UInt32) :
    (stride.toUInt64 * capacity.toUInt64).toNat = stride.toNat * capacity.toNat := by
  have hmul : stride.toNat * capacity.toNat < 2 ^ 64 := by
    simpa using Nat.mul_lt_mul_of_lt_of_lt stride.toBitVec.isLt capacity.toBitVec.isLt
  rw [UInt64.toNat_mul, UInt32.toNat_toUInt64, UInt32.toNat_toUInt64]; exact Nat.mod_eq_of_lt hmul
private theorem reserveBad_iff (stride capacity : UInt32) :
    (stride = 0 ∨ capacity = 0 ∨ stride.toUInt64 * capacity.toUInt64 > UInt64.ofNat maxRootBytes) ↔
      (stride = 0 ∨ capacity = 0 ∨ maxRootBytes < stride.toNat * capacity.toNat) := by
  simp [show (stride.toUInt64 * capacity.toUInt64 > UInt64.ofNat maxRootBytes) ↔ maxRootBytes < stride.toNat * capacity.toNat by
    change (UInt64.ofNat maxRootBytes).toNat < (stride.toUInt64 * capacity.toUInt64).toNat ↔ _
    rw [u32_pair_mul_no_overflow, show (UInt64.ofNat maxRootBytes).toNat = maxRootBytes by unfold maxRootBytes; decide]]
private theorem reserveBad_ok {stride capacity : UInt32}
    (h : ¬ (stride = 0 ∨ capacity = 0 ∨ stride.toUInt64 * capacity.toUInt64 > UInt64.ofNat maxRootBytes)) :
    stride ≠ 0 ∧ capacity ≠ 0 ∧ stride.toNat * capacity.toNat ≤ maxRootBytes := by
  have hn := mt (reserveBad_iff stride capacity).mpr h
  exact ⟨fun e => hn (Or.inl e), fun e => hn (Or.inr (Or.inl e)), Nat.not_lt.mp fun e => hn (Or.inr (Or.inr e))⟩

private theorem record_mul_no_overflow (id stride cap : UInt32)
    (hid : id.toNat < cap.toNat) (hext : stride.toNat * cap.toNat ≤ maxRootBytes) :
    (id * stride).toNat = id.toNat * stride.toNat ∧ (id * stride + stride).toNat = (id.toNat + 1) * stride.toNat ∧
      (id.toNat + 1) * stride.toNat ≤ stride.toNat * cap.toNat := by
  have hbound : (id.toNat + 1) * stride.toNat ≤ stride.toNat * cap.toNat :=
    Nat.mul_comm cap.toNat stride.toNat ▸ Nat.mul_le_mul_right stride.toNat hid
  have hmax : (id.toNat + 1) * stride.toNat ≤ maxRootBytes := Nat.le_trans hbound hext
  have hprod : id.toNat * stride.toNat ≤ maxRootBytes := Nat.le_trans (Nat.mul_le_mul_right stride.toNat (Nat.le_succ _)) hmax
  have hmul : (id * stride).toNat = id.toNat * stride.toNat := by
    rw [UInt32.toNat_mul]; unfold maxRootBytes at hprod; exact Nat.mod_eq_of_lt (by omega)
  exact ⟨hmul, by
    rw [UInt32.toNat_add, hmul, show id.toNat * stride.toNat + stride.toNat = (id.toNat + 1) * stride.toNat by rw [Nat.succ_mul]]
    unfold maxRootBytes at hmax; exact Nat.mod_eq_of_lt (by omega), hbound⟩

private theorem setTape_valid {st : State} {idx : Fin 8} {tape : RootTape}
    (hst : StateValid st) (ht : TapeValid tape) : StateValid (st.setTape idx tape) :=
  ⟨fun j => by unfold State.setTape; dsimp only; split; exact ht; exact hst.tapes j, hst.output⟩

private theorem reserveInit_ok {host : Host} {idx : Fin 8} {tape0 tape1 : RootTape} {stride capacity : UInt32}
    {ev1 : List Event} (ht0 : TapeValid tape0) (hs : stride ≠ 0) (hc : capacity ≠ 0)
    (hext : stride.toNat * capacity.toNat ≤ maxRootBytes)
    (hok : reserveInit host idx tape0 stride capacity (stride.toUInt64 * capacity.toUInt64) = .ok (tape1, ev1)) :
    TapeValid tape1 ∧ tape1.count = tape0.count ∧ tape1.bytes = tape0.bytes := by
  unfold reserveInit at hok; (repeat' split at hok); all_goals try (cases hok; done)
  · rename_i hu _ base _; cases hok; obtain ⟨hcnt0, _, hcom0, _⟩ := ht0.uninit hu
    have hb32 : (stride.toUInt64 * capacity.toUInt64).toUInt32 = UInt32.ofNat (stride.toNat * capacity.toNat) :=
      UInt32.toNat_inj.mp (by rw [UInt64.toNat_toUInt32, u32_pair_mul_no_overflow, UInt32.toNat_ofNat'])
    have hbNat : (stride.toUInt64 * capacity.toUInt64).toUInt32.toNat = stride.toNat * capacity.toNat := by
      rw [hb32, UInt32.toNat_ofNat']; unfold maxRootBytes at hext; exact Nat.mod_eq_of_lt (by omega)
    exact ⟨⟨fun h => False.elim (hs h), fun _ => hc, by rw [hcnt0]; exact Nat.zero_le _, hext,
            by simp [hcnt0, hcom0], by rw [hcom0]; exact Nat.zero_le _, by rw [hcom0]; exact ⟨0, rfl⟩,
            round_root_pages_dvd _ (by rw [hbNat]; exact hext), by rw [hb32]⟩, rfl, rfl⟩
  · cases hok; exact ⟨ht0, rfl, rfl⟩

private theorem reserveCommit_ok {host : Host} {idx : Fin 8} {tape1 tape2 : RootTape} {next : UInt32}
    {ev1 ev2 : List Event} (hok : reserveCommit host idx tape1 next ev1 = .ok (tape2, ev2)) :
    tape2.base = tape1.base ∧ tape2.count = tape1.count ∧ tape2.stride = tape1.stride ∧
      tape2.capacity = tape1.capacity ∧ tape2.reserved = tape1.reserved ∧ tape2.bytes = tape1.bytes ∧
      next.toNat ≤ tape2.committed.toNat ∧ (tape2.committed = next ∨ tape2.committed = tape1.committed) := by
  unfold reserveCommit at hok; (repeat' split at hok); all_goals try (cases hok; done)
  · cases hok; exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, Nat.le_refl _, Or.inl rfl⟩
  · rename_i hng; cases hok; exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, Nat.not_lt.mp hng, Or.inr rfl⟩

private theorem reserveInit_trap {host : Host} {idx : Fin 8} {tape0 : RootTape} {stride capacity : UInt32}
    {bytes : UInt64} {code : Nat} (h : reserveInit host idx tape0 stride capacity bytes = .trap code) : code = 22 := by
  unfold reserveInit at h; (repeat' split at h); all_goals (cases h; try rfl)
private theorem reserveCommit_trap {host : Host} {idx : Fin 8} {tape1 : RootTape} {next : UInt32}
    {ev1 : List Event} {code : Nat} (h : reserveCommit host idx tape1 next ev1 = .trap code) : code = 25 := by
  unfold reserveCommit at h; (repeat' split at h); all_goals (cases h; try rfl)
private theorem emitGrow_trap {host : Host} {out0 : OutputBuffer} {needed : UInt32} {code : Nat}
    (h : emitGrow host out0 needed = .trap code) : code = 31 := by
  unfold emitGrow emitGrowTo at h; (repeat' split at h); all_goals (cases h; try rfl)
private theorem record_offset_trap {tape : RootTape} {id stride : UInt32} {code : Nat}
    (h : record_offset tape id stride = .trap code) : code = 26 ∨ code = 27 := by
  unfold record_offset at h; (repeat' split at h); all_goals (cases h; try omega)

private theorem reserveAppend_spec {host : Host} {idx : Fin 8} {tape1 tape2 : RootTape} {stride capacity : UInt32}
    {ev1 ev2 : List Event} (ht1 : TapeValid tape1) (hs : stride ≠ 0) (hc : capacity ≠ 0)
    (hext : stride.toNat * capacity.toNat ≤ maxRootBytes) (hstr : tape1.stride = stride)
    (hcap : tape1.capacity = capacity) (hcnt : tape1.count.toNat < capacity.toNat)
    (hcom : reserveCommit host idx tape1 (round_root_pages (tape1.count * stride + stride)) ev1 = .ok (tape2, ev2)) :
    TapeValid { tape2 with bytes := clearRange tape2.bytes (tape1.count * stride).toNat stride.toNat, count := tape1.count + 1 } ∧
      (tape1.count + 1).toNat = tape1.count.toNat + 1 ∧ (tape1.count * stride).toNat = tape1.count.toNat * stride.toNat ∧
      tape1.count.toNat * stride.toNat + stride.toNat ≤ tape2.committed.toNat ∧
      tape2.committed.toNat ≤ tape2.reserved.toNat ∧ tape2.reserved.toNat ≤ maxRootBytes ∧
      tape2.stride = stride ∧ tape2.capacity = capacity ∧ tape2.bytes = tape1.bytes := by
  obtain ⟨hposNat, hargNat, hleExt⟩ := record_mul_no_overflow tape1.count stride capacity hcnt hext
  have hargMax : (tape1.count * stride + stride).toNat ≤ maxRootBytes := hargNat ▸ Nat.le_trans hleExt hext
  have hnextLeRes : (round_root_pages (tape1.count * stride + stride)).toNat ≤ tape1.reserved.toNat := by
    rw [ht1.reservedExact, hstr, hcap]
    have hof : (UInt32.ofNat (stride.toNat * capacity.toNat)).toNat = stride.toNat * capacity.toNat := by
      rw [UInt32.toNat_ofNat']; unfold maxRootBytes at hext; exact Nat.mod_eq_of_lt (by omega)
    exact round_root_pages_mono _ _ (by rw [hargNat, hof]; exact hleExt) (by rw [hof]; exact hext)
  have hcnt1 : (tape1.count + 1).toNat = tape1.count.toNat + 1 := by
    rw [UInt32.toNat_add, show (1 : UInt32).toNat = 1 by decide]
    have : capacity.toNat < 2 ^ 32 := capacity.toBitVec.isLt; exact Nat.mod_eq_of_lt (by omega)
  obtain ⟨_, _, hst2, hcap2, hres2, hbytes2, hnextCom, hcomEq⟩ := reserveCommit_ok hcom
  have hcomRes : tape2.committed.toNat ≤ tape2.reserved.toNat := by
    rw [hres2]; rcases hcomEq with h | h <;> rw [h]; exact hnextLeRes; exact ht1.committedLeReserved
  have hcov : tape1.count.toNat * stride.toNat + stride.toNat ≤ tape2.committed.toNat := by
    rw [show tape1.count.toNat * stride.toNat + stride.toNat = (tape1.count.toNat + 1) * stride.toNat by rw [Nat.succ_mul], ← hargNat]
    exact Nat.le_trans (round_root_pages_bounds _ hargMax).1 hnextCom
  exact ⟨⟨fun h => False.elim (hs (by rw [← hstr, ← hst2]; exact h)), fun _ => by rw [hcap2, hcap]; exact hc,
    by rw [hcnt1, hcap2, hcap]; omega, by rw [hst2, hcap2]; exact ht1.extentBound,
    by rw [hcnt1, hst2, hstr, Nat.succ_mul]; exact hcov, hcomRes,
    by rcases hcomEq with h | h <;> rw [h]; exact round_root_pages_dvd _ hargMax; exact ht1.committedAligned,
    hres2 ▸ ht1.reservedAligned, by rw [hres2, hst2, hcap2]; exact ht1.reservedExact⟩,
    hcnt1, hposNat, hcov, hcomRes, hres2 ▸ ht1.reservedLeMax, hst2.trans hstr, hcap2.trans hcap, hbytes2⟩

/-! ### `dd_reserve` theorems -/

theorem dd_reserve_preserves_valid (host : Host) (st : State) (root_index stride capacity : UInt32) (hvalid : StateValid st) :
    StateValid (dd_reserve host st root_index stride capacity).state := by
  unfold dd_reserve; split
  · rename_i hidx; split; · exact hvalid
    rename_i hokBad; obtain ⟨hs, hc, hext⟩ := reserveBad_ok hokBad; split; · exact hvalid
    rename_i _ tape1 ev1 hinit
    have ht1 := (reserveInit_ok (hvalid.tapes ⟨root_index.toNat, hidx⟩) hs hc hext hinit).1
    have hst1 : StateValid (st.setTape ⟨root_index.toNat, hidx⟩ tape1) := setTape_valid hvalid ht1
    split; · exact hst1
    rename_i hmatch; split; · exact hst1
    rename_i hlt; split; · exact hst1
    rename_i _ tape2 ev2 hcom
    exact setTape_valid hvalid (reserveAppend_spec ht1 hs hc hext (Classical.not_not.mp fun h => hmatch (Or.inl h))
      (Classical.not_not.mp fun h => hmatch (Or.inr h)) (Nat.lt_of_not_ge hlt) hcom).1
  · exact hvalid
theorem dd_reserve_preserves_other_roots (host : Host) (st : State) (root_index stride capacity : UInt32) :
    (∀ j : Fin 8, j.val ≠ root_index.toNat → (dd_reserve host st root_index stride capacity).state.tapes j = st.tapes j) ∧
    (dd_reserve host st root_index stride capacity).state.output = st.output := by
  unfold dd_reserve; (repeat' split)
  all_goals first
    | exact ⟨fun _ _ => rfl, rfl⟩
    | exact ⟨fun j hne => by simp [State.setTape]; intro h; exact absurd (congrArg Fin.val h) hne, rfl⟩
theorem dd_reserve_preserves_initialized_layout (host : Host) (st : State) (root_index stride capacity : UInt32)
    (hidx : root_index.toNat < 8) (hinit : (st.tapes ⟨root_index.toNat, hidx⟩).stride ≠ 0) :
    let idx : Fin 8 := ⟨root_index.toNat, hidx⟩; let after := (dd_reserve host st root_index stride capacity).state.tapes idx
    after.stride = (st.tapes idx).stride ∧ after.capacity = (st.tapes idx).capacity ∧
      after.reserved = (st.tapes idx).reserved ∧ after.base = (st.tapes idx).base := by
  dsimp only; unfold dd_reserve; simp only [hidx, ↓reduceDIte]; split; · exact ⟨rfl, rfl, rfl, rfl⟩
  rw [show reserveInit host ⟨root_index.toNat, hidx⟩ (st.tapes ⟨root_index.toNat, hidx⟩) stride capacity (stride.toUInt64 * capacity.toUInt64) =
      .ok (st.tapes ⟨root_index.toNat, hidx⟩, []) by rw [reserveInit, ite_eq_right hinit]]
  dsimp only; (repeat' split); all_goals try simp [State.setTape]
  rename_i hcom; obtain ⟨hb, _, hs, hc, hr, _, _, _⟩ := reserveCommit_ok hcom; exact ⟨hs, hc, hr, hb⟩

theorem dd_reserve_trap20_iff (host : Host) (st : State) (root_index stride capacity : UInt32) :
    (dd_reserve host st root_index stride capacity).outcome = .trap 20 ↔ 8 ≤ root_index.toNat := by
  unfold dd_reserve; by_cases hidx : root_index.toNat < 8
  · simp only [hidx, ↓reduceDIte, show ¬(8 ≤ root_index.toNat) by omega, iff_false]; (repeat' split)
    all_goals first | (rename_i h; first | simp [reserveInit_trap h] | simp [reserveCommit_trap h]) | simp
  · simp [hidx, Nat.not_lt.mp hidx]
theorem dd_reserve_trap21_iff (host : Host) (st : State) (root_index stride capacity : UInt32) (hidx : root_index.toNat < 8) :
    (dd_reserve host st root_index stride capacity).outcome = .trap 21 ↔
      stride = 0 ∨ capacity = 0 ∨ maxRootBytes < stride.toNat * capacity.toNat := by
  unfold dd_reserve; simp only [hidx, ↓reduceDIte, ← reserveBad_iff]; split
  · rename_i h; simp [h]
  · rename_i h; simp only [h, iff_false]; (repeat' split)
    all_goals first | (rename_i h'; first | simp [reserveInit_trap h'] | simp [reserveCommit_trap h']) | simp
theorem dd_reserve_trap_codes (host : Host) (st : State) (root_index stride capacity : UInt32) (code : Nat)
    (htrap : (dd_reserve host st root_index stride capacity).outcome = .trap code) :
    code = 20 ∨ code = 21 ∨ code = 22 ∨ code = 23 ∨ code = 24 ∨ code = 25 := by
  unfold dd_reserve at htrap; (repeat' split at htrap); all_goals cases htrap
  all_goals first | omega | (rename_i h; first | (have := reserveInit_trap h; omega) | (have := reserveCommit_trap h; omega))

theorem dd_reserve_ok_spec (host : Host) (st : State) (root_index stride capacity id : UInt32)
    (hvalid : StateValid st) (hok : (dd_reserve host st root_index stride capacity).outcome = .ok id) :
    ∃ hidx : root_index.toNat < 8,
      let idx : Fin 8 := ⟨root_index.toNat, hidx⟩; let res := dd_reserve host st root_index stride capacity
      let before := st.tapes idx; let after := res.state.tapes idx
      id = before.count ∧ after.count = id + 1 ∧ after.count.toNat = id.toNat + 1 ∧
      after.stride = stride ∧ after.capacity = capacity ∧ (id * stride).toNat = id.toNat * stride.toNat ∧
      id.toNat * stride.toNat + stride.toNat ≤ after.committed.toNat ∧
      after.committed.toNat ≤ after.reserved.toNat ∧ after.reserved.toNat ≤ maxRootBytes ∧
      (∀ i, id.toNat * stride.toNat ≤ i → i < (id.toNat + 1) * stride.toNat → after.bytes i = 0) ∧
      (∀ i, i < id.toNat * stride.toNat ∨ (id.toNat + 1) * stride.toNat ≤ i → after.bytes i = before.bytes i) ∧
      (∃ prefixEv, res.events = prefixEv ++
        [.clearRoot idx after.base (id * stride) stride after.committed id, .publishCount idx (id + 1)]) := by
  have hok' := hok; unfold dd_reserve at hok'; (repeat' split at hok'); all_goals try (cases hok'; done)
  rename_i hidx hbad _ tape1 ev1 hinit hmatch hfull _ tape2 ev2 hcom
  have hid : id = tape1.count := (Outcome.ok.inj hok').symm; subst hid; refine ⟨hidx, ?_⟩
  obtain ⟨hs, hc, hext⟩ := reserveBad_ok hbad
  obtain ⟨ht1, hcnt1, hbytes1⟩ := reserveInit_ok (hvalid.tapes ⟨root_index.toNat, hidx⟩) hs hc hext hinit
  obtain ⟨_, hcntPlus1, hposNat, hcov, hcomRes, hresMax, hst2, hcap2, hbytes2⟩ :=
    reserveAppend_spec ht1 hs hc hext (Classical.not_not.mp fun h => hmatch (Or.inl h))
      (Classical.not_not.mp fun h => hmatch (Or.inr h)) (Nat.lt_of_not_ge hfull) hcom
  have hrange : tape1.count.toNat * stride.toNat + stride.toNat = (tape1.count.toNat + 1) * stride.toNat := by rw [Nat.succ_mul]
  dsimp only; unfold dd_reserve; simp only [hidx, ↓reduceDIte, hbad, ↓reduceIte, hinit, hmatch, hfull, hcom, State.setTape, ↓reduceIte]
  refine ⟨hcnt1, trivial, hcntPlus1, hst2, hcap2, hposNat, hcov, hcomRes, hresMax, ?_, ?_, ⟨ev2, rfl⟩⟩
  · intro i hlo hhi; simp [clearRange, hposNat, hrange, hlo, hhi]
  · intro i hout; simp only [clearRange, hposNat, hrange, hbytes2, hbytes1]; rw [ite_eq_right (by omega)]

/-! ### `dd_check`, `record_offset`, and `dd_length` -/

theorem dd_check_trap20_iff (st : State) (root_index id : UInt32) :
    dd_check st root_index id = .trap 20 ↔ 8 ≤ root_index.toNat := by
  unfold dd_check; split; · rename_i hidx; split <;> simp <;> omega
  · rename_i h; simp [Nat.not_lt.mp h]
theorem dd_check_trap26_iff (st : State) (root_index id : UInt32) (hidx : root_index.toNat < 8) :
    dd_check st root_index id = .trap 26 ↔ (st.tapes ⟨root_index.toNat, hidx⟩).count.toNat ≤ id.toNat := by
  unfold dd_check; simp only [hidx, ↓reduceDIte]; by_cases hge : id ≥ (st.tapes ⟨root_index.toNat, hidx⟩).count
  · exact ⟨fun _ => hge, fun _ => by simp [hge]⟩
  · have : id.toNat < (st.tapes ⟨root_index.toNat, hidx⟩).count.toNat := Nat.lt_of_not_ge hge; simp [hge]; omega
theorem dd_check_ok_iff (st : State) (root_index id : UInt32) :
    dd_check st root_index id = .ok id ↔ ∃ hidx : root_index.toNat < 8, id.toNat < (st.tapes ⟨root_index.toNat, hidx⟩).count.toNat := by
  unfold dd_check; by_cases hidx : root_index.toNat < 8
  · simp only [hidx, ↓reduceDIte]; by_cases hge : id ≥ (st.tapes ⟨root_index.toNat, hidx⟩).count
    · have : (st.tapes ⟨root_index.toNat, hidx⟩).count.toNat ≤ id.toNat := hge; simp [hge]; omega
    · have hlt : id.toNat < (st.tapes ⟨root_index.toNat, hidx⟩).count.toNat := Nat.lt_of_not_ge hge; simp [hge, hlt]
  · simp [hidx]

theorem record_offset_trap26_iff (tape : RootTape) (id stride : UInt32) :
    record_offset tape id stride = .trap 26 ↔ tape.count.toNat ≤ id.toNat := by
  unfold record_offset; by_cases hge : id ≥ tape.count
  · exact ⟨fun _ => hge, fun _ => by simp [hge]⟩
  · have : id.toNat < tape.count.toNat := Nat.lt_of_not_ge hge; by_cases hne : stride ≠ tape.stride <;> simp [hge, hne] <;> omega
theorem record_offset_trap27_iff (tape : RootTape) (id stride : UInt32) :
    record_offset tape id stride = .trap 27 ↔ id.toNat < tape.count.toNat ∧ stride ≠ tape.stride := by
  unfold record_offset; by_cases hge : id ≥ tape.count
  · have : tape.count.toNat ≤ id.toNat := hge; simp [hge]; omega
  · have hlt : id.toNat < tape.count.toNat := Nat.lt_of_not_ge hge; by_cases hne : stride ≠ tape.stride <;> simp [hge, hne, hlt]
theorem record_offset_ok_bounds (tape : RootTape) (id stride pos : UInt32)
    (hvalid : TapeValid tape) (hok : record_offset tape id stride = .ok pos) :
    id.toNat < tape.count.toNat ∧ stride = tape.stride ∧ 0 < stride.toNat ∧ pos = id * stride ∧
      pos.toNat = id.toNat * stride.toNat ∧ id.toNat * stride.toNat + stride.toNat ≤ tape.count.toNat * stride.toNat ∧
      tape.count.toNat * stride.toNat ≤ tape.committed.toNat ∧ tape.committed.toNat ≤ tape.reserved.toNat ∧
      tape.reserved.toNat ≤ maxRootBytes := by
  unfold record_offset at hok; (repeat' split at hok); all_goals try (cases hok; done)
  rename_i hge hne
  have hidLt : id.toNat < tape.count.toNat := Nat.lt_of_not_ge hge
  have hstr : stride = tape.stride := Classical.not_not.mp hne
  have hpos : pos = id * stride := (Outcome.ok.inj hok).symm
  have hstrNz : tape.stride ≠ 0 := fun hz => by rw [(hvalid.uninit hz).1] at hidLt; exact Nat.not_lt_zero _ hidLt
  obtain ⟨hmul, _, _⟩ := record_mul_no_overflow id stride tape.capacity (Nat.lt_of_lt_of_le hidLt hvalid.countLeCap) (hstr ▸ hvalid.extentBound)
  exact ⟨hidLt, hstr, hstr ▸ Nat.pos_of_ne_zero fun h0 => hstrNz (UInt32.toNat_inj.mp h0), hpos, hpos ▸ hmul,
    Nat.succ_mul id.toNat stride.toNat ▸ Nat.mul_le_mul_right stride.toNat hidLt,
    hstr ▸ hvalid.committedCovers, hvalid.committedLeReserved, hvalid.reservedLeMax⟩
theorem dd_length_spec (st : State) (root_index : UInt32) :
    (8 ≤ root_index.toNat → dd_length st root_index = .trap 20) ∧
    (∀ hidx : root_index.toNat < 8, dd_length st root_index = .ok (st.tapes ⟨root_index.toNat, hidx⟩).count) :=
  ⟨fun hge => by unfold dd_length; simp [Nat.not_lt.mpr hge], fun hidx => by unfold dd_length; simp [hidx]⟩

/-! ### `dd_emit` theorems -/

theorem emit_guard_iff (written stride : UInt32) (hw : written.toNat ≤ maxRootBytes) :
    (stride > UInt32.ofNat maxRootBytes - written) ↔ maxRootBytes < written.toNat + stride.toNat := by
  have hmax : (UInt32.ofNat maxRootBytes).toNat = maxRootBytes := by unfold maxRootBytes; decide
  have hle : written ≤ UInt32.ofNat maxRootBytes := by change written.toNat ≤ (UInt32.ofNat maxRootBytes).toNat; omega
  change (UInt32.ofNat maxRootBytes - written).toNat < stride.toNat ↔ _; rw [UInt32.toNat_sub_of_le _ _ hle, hmax]; omega

private theorem emitAppend_spec {host : Host} {out0 out1 : OutputBuffer} {stride : UInt32} {ev1 : List Event}
    (hvalid : OutputValid out0) (hstrPos : 0 < stride.toNat) (hovf : ¬ (stride > UInt32.ofNat maxRootBytes - out0.written))
    (hgrow : emitGrow host out0 (out0.written + stride) = .ok (out1, ev1)) :
    (∀ bytes, OutputValid { out1 with bytes := bytes, written := out0.written + stride }) ∧
      out1.bytes = out0.bytes ∧ out1.output ≠ 0 ∧ (out0.written + stride).toNat = out0.written.toNat + stride.toNat ∧
      (out0.written + stride).toNat ≤ out1.outCapacity.toNat ∧ out1.outCapacity.toNat ≤ maxRootBytes := by
  have hsumLeMax : out0.written.toNat + stride.toNat ≤ maxRootBytes := Nat.not_lt.mp fun h => hovf ((emit_guard_iff _ _ hvalid.writtenLeMax).mpr h)
  have hneededNat : (out0.written + stride).toNat = out0.written.toNat + stride.toNat := by
    rw [UInt32.toNat_add]; unfold maxRootBytes at hsumLeMax; exact Nat.mod_eq_of_lt (by omega)
  have ⟨hbytes1, hptr1, hleCap1, hcapValid1, hcapMax1⟩ :
      out1.bytes = out0.bytes ∧ out1.output ≠ 0 ∧ (out0.written + stride).toNat ≤ out1.outCapacity.toNat ∧
      ValidOutputCapacity out1.outCapacity ∧ out1.outCapacity.toNat ≤ maxRootBytes := by
    unfold emitGrow at hgrow; split at hgrow
    · obtain ⟨⟨k, hk1, hk2, hpow⟩, _, hge, hmax, _⟩ := nextOutputCapacity_spec out0.outCapacity (out0.written + stride) hvalid.capValid (hneededNat ▸ hsumLeMax)
      have hcv : ValidOutputCapacity (nextOutputCapacity out0.outCapacity (out0.written + stride)) := Or.inr ⟨k, hk1, hk2, hpow⟩
      unfold emitGrowTo at hgrow; split at hgrow
      · rename_i hres; cases hgrow; exact ⟨rfl, hres.2, hge, hcv, hmax⟩
      · split at hgrow; · cases hgrow
        · rename_i htake; cases hgrow; exact ⟨rfl, htake, hge, hcv, hmax⟩
    · rename_i hng; cases hgrow; have hleCap : (out0.written + stride).toNat ≤ out0.outCapacity.toNat := Nat.not_lt.mp hng
      exact ⟨rfl, fun h0 => ui32_ne_zero_of_pos (x := out0.outCapacity) (by omega) (hvalid.ptrIffCap.mp h0), hleCap, hvalid.capValid, hvalid.capLeMax⟩
  have hcapNz1 : out1.outCapacity ≠ 0 := ui32_ne_zero_of_pos (by omega)
  exact ⟨fun _ => ⟨hleCap1, hcapValid1, ⟨fun h => False.elim (hptr1 h), fun h => False.elim (hcapNz1 h)⟩⟩, hbytes1, hptr1, hneededNat, hleCap1, hcapMax1⟩

theorem dd_emit_preserves_tapes (host : Host) (st : State) (root_index id stride : UInt32) :
    (dd_emit host st root_index id stride).state.tapes = st.tapes := by
  unfold dd_emit; (repeat' split); all_goals rfl
theorem dd_emit_preserves_valid (host : Host) (st : State) (root_index id stride : UInt32) (hvalid : StateValid st) :
    StateValid (dd_emit host st root_index id stride).state := by
  unfold dd_emit; (repeat' split); all_goals try exact hvalid
  rename_i hidx _ _ hrec hovf _ _ _ hgrow
  exact ⟨hvalid.tapes, (emitAppend_spec hvalid.output
    (record_offset_ok_bounds _ _ _ _ (hvalid.tapes ⟨root_index.toNat, hidx⟩) hrec).2.2.1 hovf hgrow).1 _⟩
theorem dd_emit_trap30_iff (host : Host) (st : State) (root_index id stride pos : UInt32)
    (hvalid : StateValid st) (hidx : root_index.toNat < 8)
    (hrec : record_offset (st.tapes ⟨root_index.toNat, hidx⟩) id stride = .ok pos) :
    (dd_emit host st root_index id stride).outcome = .trap 30 ↔ maxRootBytes < st.output.written.toNat + stride.toNat := by
  unfold dd_emit; simp only [hidx, ↓reduceDIte, hrec, ← emit_guard_iff _ _ hvalid.output.writtenLeMax]; split
  · rename_i h; simp [h]
  · rename_i h; simp only [h, iff_false]; split; · rename_i h'; simp [emitGrow_trap h']
    · simp
theorem dd_emit_trap_codes (host : Host) (st : State) (root_index id stride : UInt32) (code : Nat)
    (htrap : (dd_emit host st root_index id stride).outcome = .trap code) :
    code = 20 ∨ code = 26 ∨ code = 27 ∨ code = 30 ∨ code = 31 := by
  unfold dd_emit at htrap; (repeat' split at htrap); all_goals cases htrap
  all_goals first | omega | (rename_i h; first | (have := record_offset_trap h; omega) | (have := emitGrow_trap h; omega))

theorem dd_emit_ok_spec (host : Host) (st : State) (root_index id stride ret : UInt32)
    (hvalid : StateValid st) (hok : (dd_emit host st root_index id stride).outcome = .ok ret) :
    ∃ hidx : root_index.toNat < 8,
      let idx : Fin 8 := ⟨root_index.toNat, hidx⟩; let res := dd_emit host st root_index id stride; let tape := st.tapes idx
      ret = 0 ∧ res.state.tapes = st.tapes ∧ id.toNat < tape.count.toNat ∧ stride = tape.stride ∧
      (id * stride).toNat = id.toNat * stride.toNat ∧ id.toNat * stride.toNat + stride.toNat ≤ tape.committed.toNat ∧
      tape.committed.toNat ≤ tape.reserved.toNat ∧ tape.reserved.toNat ≤ maxRootBytes ∧ res.state.output.output ≠ 0 ∧
      res.state.output.written.toNat = st.output.written.toNat + stride.toNat ∧
      res.state.output.written.toNat ≤ res.state.output.outCapacity.toNat ∧ res.state.output.outCapacity.toNat ≤ maxRootBytes ∧
      (∀ i, i < st.output.written.toNat → res.state.output.bytes i = st.output.bytes i) ∧
      (∀ k, k < stride.toNat → res.state.output.bytes (st.output.written.toNat + k) = tape.bytes (id.toNat * stride.toNat + k)) ∧
      (∃ prefixEv, res.events = prefixEv ++
        [.copyRootToOutput idx tape.base (id * stride) (res.state.output.output + st.output.written.toUInt64)
            st.output.written stride tape.committed res.state.output.outCapacity,
         .publishWritten res.state.output.written]) := by
  have hok' := hok; unfold dd_emit at hok'; (repeat' split at hok'); all_goals try (cases hok'; done)
  rename_i hidx _ pos hrec hovf _ out1 ev1 hgrow; refine ⟨hidx, ?_⟩
  obtain ⟨hidLt, hstr, hstrPos, hposEq, hposNat, hstepCnt, hcntCom, hcomRes, hresMax⟩ :=
    record_offset_ok_bounds _ _ _ _ (hvalid.tapes ⟨root_index.toNat, hidx⟩) hrec
  obtain ⟨_, hbytes1, hptr1, hneededNat, hleCap1, hcapMax1⟩ := emitAppend_spec hvalid.output hstrPos hovf hgrow
  dsimp only; unfold dd_emit; simp only [hidx, ↓reduceDIte, hrec, hovf, ↓reduceIte, hgrow]
  refine ⟨(Outcome.ok.inj hok').symm, trivial, hidLt, hstr, hposEq ▸ hposNat,
    Nat.le_trans hstepCnt hcntCom, hcomRes, hresMax, hptr1, hneededNat, hleCap1, hcapMax1, ?_, ?_, ⟨ev1, by rw [hposEq]⟩⟩
  · intro i hilt; simp only [copyRange, hbytes1]; rw [ite_eq_right (by omega)]
  · intro k hklt; simp only [copyRange, hposNat]
    rw [ite_eq_left (by omega), show st.output.written.toNat + k - st.output.written.toNat = k by omega]

end Dewdrop.CheckedRoots

#audit_dewdrop_proofs Dewdrop.CheckedRoots
