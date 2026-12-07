import Dewdrop.ControlTape

namespace Dewdrop.ControlLoopFamily

/-!
The control tape printed by Dewdrop for a freestanding U32 function using
`--dump-ir --no-optimize`, with this body:

```
var i = start;
while i < n {
  i = i + 1u32;
}
i
```

The bound is parameter zero. The start is a U32 literal or parameter one.
The template has the five blocks of the emitted tape: entry, loop header,
exit edge, increment, and return. Block labels and SSA identifiers may be
renamed independently within their respective namespaces.
-/

open ControlTape

/-- The unsigned `<` guard ensures the next U32 increment cannot wrap. -/
theorem increment_toNat (index bound : UInt32) (continues : index < bound) :
    (index + 1).toNat = index.toNat + 1 := by
  have before := UInt32.lt_iff_toNat_lt.mp continues
  have limit := UInt32.toNat_lt_size bound
  simpa using Nat.mod_eq_of_lt (show index.toNat + 1 < UInt32.size by omega)

def tripCount (start bound : UInt32) : Nat := bound.toNat - start.toNat

private def sourceLoop (bound : UInt32) : Nat → UInt32 → UInt32
  | 0, index => index
  | fuel + 1, index =>
    if index < bound then sourceLoop bound fuel (index + 1) else index

/-- Interpret the Dew loop from any start. The unsigned distance to the
    bound is a sufficient iteration budget. -/
def evalSource (start bound : UInt32) : UInt32 := sourceLoop bound (tripCount start bound) start

private theorem sourceLoop_toNat (bound : UInt32) (fuel : Nat) (index : UInt32)
    (enough : tripCount index bound ≤ fuel) :
    (sourceLoop bound fuel index).toNat = max index.toNat bound.toNat := by
  induction fuel generalizing index with
  | zero =>
    simp only [sourceLoop, tripCount] at *
    omega
  | succ fuel ih =>
    by_cases continues : index < bound
    · have next := increment_toNat index bound continues
      have before := UInt32.lt_iff_toNat_lt.mp continues
      simp only [sourceLoop, ite_eq_left continues]
      rw [ih (index + 1) (by unfold tripCount at *; omega), next]
      omega
    · have ordered : bound.toNat ≤ index.toNat := by simpa [UInt32.lt_iff_toNat_lt] using continues
      simp only [sourceLoop, ite_eq_right continues, Nat.max_eq_left ordered]

theorem evalSource_toNat (start bound : UInt32) :
    (evalSource start bound).toNat = max start.toNat bound.toNat :=
  sourceLoop_toNat bound (tripCount start bound) start (Nat.le_refl _)

theorem evalSource_eq (start bound : UInt32) :
    evalSource start bound = if start < bound then bound else start := by
  apply UInt32.toNat_inj.mp
  rw [evalSource_toNat]
  by_cases continues : start < bound
  · have ordered := Nat.le_of_lt (UInt32.lt_iff_toNat_lt.mp continues)
    simp [continues, Nat.max_eq_right ordered]
  · have ordered : bound.toNat ≤ start.toNat := by simpa [UInt32.lt_iff_toNat_lt] using continues
    simp [continues, Nat.max_eq_left ordered]

theorem tripCount_step (index bound : UInt32) (continues : index < bound) :
    tripCount index bound = tripCount (index + 1) bound + 1 := by
  have before := UInt32.lt_iff_toNat_lt.mp continues
  simp only [tripCount, increment_toNat index bound continues]
  omega

theorem evalSource_step (index bound : UInt32) (continues : index < bound) :
    evalSource (index + 1) bound = evalSource index bound := by
  have before := UInt32.lt_iff_toNat_lt.mp continues
  apply UInt32.toNat_inj.mp
  rw [evalSource_toNat, evalSource_toNat, increment_toNat index bound continues]
  omega

inductive Initial where
  | literal (value : UInt32)
  | parameter
  deriving DecidableEq, Repr

def Initial.resolve (initial : Initial) (arg : UInt32) : UInt32 :=
  match initial with
  | .literal value => value
  | .parameter => arg

def Initial.inputs (initial : Initial) (bound arg : UInt32) : List Value :=
  match initial with
  | .literal _ => [.u32 bound]
  | .parameter => [.u32 bound, .u32 arg]

/-- The independent block and SSA identifier assignments read from the dump. -/
structure Ids where
  entry : Nat
  header : Nat
  leave : Nat
  increment : Nat
  finish : Nat
  bound : Nat
  start : Nat
  one : Nat
  index : Nat
  condition : Nat
  next : Nat
  result : Nat
  deriving DecidableEq, Repr

def Ids.blocks (ids : Ids) : List Nat := [ids.entry, ids.header, ids.leave, ids.increment, ids.finish]

def Ids.registers (ids : Ids) : List Nat :=
  [ids.bound, ids.start, ids.one, ids.index, ids.condition, ids.next, ids.result]

def Ids.Distinct (ids : Ids) : Prop := ids.blocks.Nodup ∧ ids.registers.Nodup

private def initialInstr (initial : Initial) (dst : Nat) : Instr :=
  match initial with
  | .literal value => .const dst (.u32 value)
  | .parameter => .param dst 1

private def entryBlock (ids : Ids) (initial : Initial) : Block :=
  ⟨ids.entry, [], [.param ids.bound 0, initialInstr initial ids.start, .const ids.one (.u32 1)],
    .jump ⟨ids.header, [ids.start]⟩⟩

private def headerBlock (ids : Ids) : Block :=
  ⟨ids.header, [ids.index], [.bin ids.condition .ltU ids.index ids.bound],
    .branch ids.condition ⟨ids.increment, []⟩ ⟨ids.leave, []⟩⟩

private def leaveBlock (ids : Ids) : Block :=
  ⟨ids.leave, [], [], .jump ⟨ids.finish, [ids.index]⟩⟩

private def incrementBlock (ids : Ids) : Block :=
  ⟨ids.increment, [], [.bin ids.next .add ids.index ids.one], .jump ⟨ids.header, [ids.next]⟩⟩

private def finishBlock (ids : Ids) : Block :=
  ⟨ids.finish, [ids.result], [], .ret ids.result⟩

def loop (ids : Ids) (initial : Initial) : Program :=
  ⟨ids.entry, [entryBlock ids initial, headerBlock ids, leaveBlock ids, incrementBlock ids, finishBlock ids]⟩

/-- Executing the entry costs one block. Each backedge costs a header and
    increment block. Exiting costs the final header, exit edge and return. -/
def fuelNeeded (start bound : UInt32) : Nat := 2 * tripCount start bound + 4

/-- Registers used by the header and the increment block. Other SSA values
    may be present in the environment. -/
structure HeaderRegisters (ids : Ids) (regs : Registers) (index bound : UInt32) : Prop where
  indexValue : lookup regs ids.index = some (.u32 index)
  boundValue : lookup regs ids.bound = some (.u32 bound)
  oneValue : lookup regs ids.one = some (.u32 1)

private structure BlockLookups (ids : Ids) (initial : Initial) : Prop where
  entry : findBlock (loop ids initial) ids.entry = some (entryBlock ids initial)
  header : findBlock (loop ids initial) ids.header = some (headerBlock ids)
  leave : findBlock (loop ids initial) ids.leave = some (leaveBlock ids)
  increment : findBlock (loop ids initial) ids.increment = some (incrementBlock ids)
  finish : findBlock (loop ids initial) ids.finish = some (finishBlock ids)

private theorem blockLookups (ids : Ids) (initial : Initial) (distinct : Ids.Distinct ids) :
    BlockLookups ids initial := by
  have unique := distinct.1
  simp [Ids.blocks, List.nodup_cons, not_or] at unique
  obtain ⟨⟨eh, el, ei, ef⟩, ⟨hl, hi, hf⟩, ⟨li, lf⟩, inf⟩ := unique
  constructor <;>
    simp [findBlock, loop, entryBlock, headerBlock, leaveBlock, incrementBlock, finishBlock,
      eh, el, ei, ef, hl, hi, hf, li, lf, inf]

private def initializedRegisters (ids : Ids) (start bound : UInt32) : Registers :=
  set (set (set (set [] ids.bound (.u32 bound)) ids.start (.u32 start)) ids.one (.u32 1))
    ids.index (.u32 start)

private theorem initializedRegisters_live (ids : Ids) (distinct : Ids.Distinct ids) (start bound : UInt32) :
    HeaderRegisters ids (initializedRegisters ids start bound) start bound := by
  have unique := distinct.2
  simp [Ids.registers, List.nodup_cons, not_or] at unique
  obtain ⟨⟨boundStart, boundOne, boundIndex, _, _, _⟩, _, ⟨oneIndex, _, _, _⟩, _, _, _⟩ := unique
  exact ⟨by simp [initializedRegisters], by simp [initializedRegisters, lookup_set, boundIndex, boundOne, boundStart],
    by simp [initializedRegisters, lookup_set, oneIndex]⟩

private theorem entry_step (ids : Ids) (initial : Initial) (distinct : Ids.Distinct ids)
    (blocks : BlockLookups ids initial) (bound arg : UInt32) :
    step (loop ids initial) (initial.inputs bound arg) ⟨ids.entry, []⟩ =
      .next ⟨ids.header, initializedRegisters ids (initial.resolve arg) bound⟩ := by
  have unique := distinct.2
  simp [Ids.registers, List.nodup_cons, not_or] at unique
  have startOne : ids.start ≠ ids.one := unique.2.1.1
  cases initial <;>
    simp [step, blocks.entry, entryBlock, initialInstr, Initial.inputs, Initial.resolve, evalBody, evalInstr,
      evalTerm, transfer, blocks.header, headerBlock, readArgs, writeParams, initializedRegisters,
      lookup_set, startOne]

private def conditionRegisters (ids : Ids) (regs : Registers) (index bound : UInt32) : Registers :=
  set regs ids.condition (.bool (decide (index < bound)))

private theorem conditionRegisters_live (ids : Ids) (distinct : Ids.Distinct ids)
    (regs : Registers) (index bound : UInt32) (live : HeaderRegisters ids regs index bound) :
    HeaderRegisters ids (conditionRegisters ids regs index bound) index bound := by
  have unique := distinct.2
  simp [Ids.registers, List.nodup_cons, not_or] at unique
  obtain ⟨⟨_, _, _, boundCondition, _, _⟩, _, ⟨_, oneCondition, _, _⟩, ⟨indexCondition, _, _⟩, _, _⟩ := unique
  exact ⟨by simpa [conditionRegisters, lookup_set, indexCondition] using live.indexValue,
    by simpa [conditionRegisters, lookup_set, boundCondition] using live.boundValue,
    by simpa [conditionRegisters, lookup_set, oneCondition] using live.oneValue⟩

private theorem header_step (ids : Ids) (initial : Initial) (blocks : BlockLookups ids initial)
    (args : List Value) (regs : Registers) (index bound : UInt32)
    (live : HeaderRegisters ids regs index bound) :
    step (loop ids initial) args ⟨ids.header, regs⟩ =
      .next ⟨if index < bound then ids.increment else ids.leave, conditionRegisters ids regs index bound⟩ := by
  by_cases continues : index < bound <;>
    simp [step, blocks.header, headerBlock, evalBody, evalInstr, evalBin, evalTerm, transfer,
      blocks.increment, blocks.leave, incrementBlock, leaveBlock, readArgs, writeParams,
      conditionRegisters, live.indexValue, live.boundValue, continues]

private def advancedRegisters (ids : Ids) (regs : Registers) (index : UInt32) : Registers :=
  set (set regs ids.next (.u32 (index + 1))) ids.index (.u32 (index + 1))

private theorem advancedRegisters_live (ids : Ids) (distinct : Ids.Distinct ids)
    (regs : Registers) (index bound : UInt32) (live : HeaderRegisters ids regs index bound) :
    HeaderRegisters ids (advancedRegisters ids regs index) (index + 1) bound := by
  have unique := distinct.2
  simp [Ids.registers, List.nodup_cons, not_or] at unique
  obtain ⟨⟨_, _, boundIndex, _, boundNext, _⟩, _, ⟨oneIndex, _, oneNext, _⟩, _, _, _⟩ := unique
  exact ⟨by simp [advancedRegisters],
    by simpa [advancedRegisters, lookup_set, boundIndex, boundNext] using live.boundValue,
    by simpa [advancedRegisters, lookup_set, oneIndex, oneNext] using live.oneValue⟩

private theorem increment_step (ids : Ids) (initial : Initial) (blocks : BlockLookups ids initial)
    (args : List Value) (regs : Registers) (index bound : UInt32)
    (live : HeaderRegisters ids regs index bound) :
    step (loop ids initial) args ⟨ids.increment, regs⟩ =
      .next ⟨ids.header, advancedRegisters ids regs index⟩ := by
  simp [step, blocks.increment, incrementBlock, evalBody, evalInstr, evalBin, evalTerm,
    transfer, blocks.header, headerBlock, readArgs, writeParams, advancedRegisters,
    live.indexValue, live.oneValue]

private theorem leave_step (ids : Ids) (initial : Initial) (blocks : BlockLookups ids initial)
    (args : List Value) (regs : Registers) (index bound : UInt32)
    (live : HeaderRegisters ids regs index bound) :
    step (loop ids initial) args ⟨ids.leave, regs⟩ =
      .next ⟨ids.finish, set regs ids.result (.u32 index)⟩ := by
  simp [step, blocks.leave, leaveBlock, evalBody, evalTerm, transfer, blocks.finish,
    finishBlock, readArgs, writeParams, live.indexValue]

private theorem finish_step (ids : Ids) (initial : Initial) (blocks : BlockLookups ids initial)
    (args : List Value) (regs : Registers) (index : UInt32) :
    step (loop ids initial) args ⟨ids.finish, set regs ids.result (.u32 index)⟩ = .ret (.u32 index) := by
  simp [step, blocks.finish, finishBlock, evalBody, evalTerm]

/-- A counted sequence of actual header-to-increment-to-header transitions. -/
inductive Backedges (program : Program) (args : List Value) (header increment : Nat) :
    Nat → Registers → Registers → Prop where
  | zero (regs : Registers) : Backedges program args header increment 0 regs regs
  | succ {count : Nat} {incoming body next outgoing : Registers}
      (enter : step program args ⟨header, incoming⟩ = .next ⟨increment, body⟩)
      (backedge : step program args ⟨increment, body⟩ = .next ⟨header, next⟩)
      (rest : Backedges program args header increment count next outgoing) :
      Backedges program args header increment (count + 1) incoming outgoing

theorem entry_state (ids : Ids) (initial : Initial) (distinct : Ids.Distinct ids) (bound arg : UInt32) :
    ∃ regs : Registers,
      step (loop ids initial) (initial.inputs bound arg) ⟨ids.entry, []⟩ = .next ⟨ids.header, regs⟩ ∧
      HeaderRegisters ids regs (initial.resolve arg) bound :=
  ⟨_, entry_step ids initial distinct (blockLookups ids initial distinct) bound arg,
    initializedRegisters_live ids distinct (initial.resolve arg) bound⟩

theorem header_backedges (ids : Ids) (initial : Initial) (distinct : Ids.Distinct ids)
    (args : List Value) (regs : Registers) (index bound : UInt32)
    (live : HeaderRegisters ids regs index bound) :
    ∃ outgoing : Registers,
      Backedges (loop ids initial) args ids.header ids.increment (tripCount index bound) regs outgoing ∧
      HeaderRegisters ids outgoing (evalSource index bound) bound := by
  have blocks := blockLookups ids initial distinct
  induction trips : tripCount index bound generalizing index regs with
  | zero =>
    have exhausted : ¬index < bound := by
      simp only [tripCount] at trips
      simpa [UInt32.lt_iff_toNat_lt] using (show bound.toNat ≤ index.toNat by omega)
    exact ⟨regs, .zero regs, by simpa [evalSource_eq, exhausted] using live⟩
  | succ iterations ih =>
    have continues : index < bound := by
      simp only [tripCount] at trips
      exact UInt32.lt_iff_toNat_lt.mpr (by omega)
    have nextTrips : tripCount (index + 1) bound = iterations := by
      rw [tripCount_step index bound continues] at trips
      omega
    have tested := header_step ids initial blocks args regs index bound live
    have testedLive := conditionRegisters_live ids distinct regs index bound live
    have advanced := increment_step ids initial blocks args _ index bound testedLive
    have advancedLive := advancedRegisters_live ids distinct _ index bound testedLive
    obtain ⟨outgoing, rest, finalLive⟩ := ih (index := index + 1)
      (regs := advancedRegisters ids (conditionRegisters ids regs index bound) index) advancedLive nextTrips
    exact ⟨outgoing, .succ (by simpa [continues] using tested) advanced rest,
      by simpa [evalSource_step index bound continues] using finalLive⟩

/-- The exact backedge path reaches a state whose next step returns the
    source result. This exposes the final block and its actual SSA bindings. -/
theorem exit_state (ids : Ids) (initial : Initial) (distinct : Ids.Distinct ids)
    (args : List Value) (regs : Registers) (index bound : UInt32)
    (live : HeaderRegisters ids regs index bound) :
    let program := loop ids initial
    ∃ headerRegs leaveRegs : Registers, ∃ terminal : State,
      Backedges program args ids.header ids.increment (tripCount index bound) regs headerRegs ∧
      step program args ⟨ids.header, headerRegs⟩ = .next ⟨ids.leave, leaveRegs⟩ ∧
      step program args ⟨ids.leave, leaveRegs⟩ = .next terminal ∧
      terminal.block = ids.finish ∧
      lookup terminal.regs ids.result = some (.u32 (evalSource index bound)) ∧
      step program args terminal = .ret (.u32 (evalSource index bound)) := by
  dsimp only
  have blocks := blockLookups ids initial distinct
  obtain ⟨headerRegs, backedges, finalLive⟩ := header_backedges ids initial distinct args regs index bound live
  have exhausted : ¬evalSource index bound < bound := by
    rw [UInt32.lt_iff_toNat_lt, evalSource_toNat]
    omega
  have tested := header_step ids initial blocks args headerRegs (evalSource index bound) bound finalLive
  have testedLive := conditionRegisters_live ids distinct headerRegs (evalSource index bound) bound finalLive
  exact ⟨headerRegs, _, _, backedges, by simpa [exhausted] using tested,
    leave_step ids initial blocks args _ (evalSource index bound) bound testedLive,
    rfl, by simp, finish_step ids initial blocks args _ (evalSource index bound)⟩

/-- From a live header state, the actual tape uses two blocks per taken
    backedge and three blocks to exit. The bound is exact. -/
theorem run_header (ids : Ids) (initial : Initial) (distinct : Ids.Distinct ids)
    (args : List Value) (regs : Registers) (index bound : UInt32) (fuel : Nat)
    (live : HeaderRegisters ids regs index bound) :
    runFuel fuel (loop ids initial) args ⟨ids.header, regs⟩ =
      if 2 * tripCount index bound + 3 ≤ fuel then .ret (.u32 (evalSource index bound)) else .timeout := by
  have blocks := blockLookups ids initial distinct
  induction trips : tripCount index bound generalizing index regs fuel with
  | zero =>
    have exhausted : ¬index < bound := by
      simp only [tripCount] at trips
      simpa [UInt32.lt_iff_toNat_lt] using (show bound.toNat ≤ index.toNat by omega)
    have tested := header_step ids initial blocks args regs index bound live
    have testedLive := conditionRegisters_live ids distinct regs index bound live
    have left := leave_step ids initial blocks args _ index bound testedLive
    have finished := finish_step ids initial blocks args (conditionRegisters ids regs index bound) index
    match fuel with
    | 0 | 1 | 2 | _ + 3 =>
      simp [runFuel, tested, exhausted, left, finished, evalSource_eq]
  | succ iterations ih =>
    have continues : index < bound := by
      simp only [tripCount] at trips
      exact UInt32.lt_iff_toNat_lt.mpr (by omega)
    have nextTrips : tripCount (index + 1) bound = iterations := by
      rw [tripCount_step index bound continues] at trips
      omega
    have tested := header_step ids initial blocks args regs index bound live
    have testedLive := conditionRegisters_live ids distinct regs index bound live
    have advanced := increment_step ids initial blocks args _ index bound testedLive
    have advancedLive := advancedRegisters_live ids distinct _ index bound testedLive
    match fuel with
    | 0 | 1 => simp [runFuel, tested, continues]
    | budget + 2 =>
      simp only [runFuel, tested, ite_eq_left continues, advanced]
      rw [ih (index := index + 1) (regs := advancedRegisters ids (conditionRegisters ids regs index bound) index)
        (fuel := budget) advancedLive nextTrips, evalSource_step index bound continues]
      have threshold : (2 * iterations + 3 ≤ budget) ↔ (2 * (iterations + 1) + 3 ≤ budget + 2) := by omega
      simp only [threshold]

/-- Run the visible emitted loop tape from its entry. The exact required fuel
    includes the entry, every header and increment, and the exit edge and return. -/
theorem run_loop (ids : Ids) (initial : Initial) (distinct : Ids.Distinct ids)
    (bound arg : UInt32) (fuel : Nat) :
    run (loop ids initial) (initial.inputs bound arg) fuel =
      if fuelNeeded (initial.resolve arg) bound ≤ fuel then
        .ret (.u32 (evalSource (initial.resolve arg) bound)) else .timeout := by
  have blocks := blockLookups ids initial distinct
  have entry : (loop ids initial).entry = ids.entry := rfl
  simp only [run, entry, blocks.entry, entryBlock, List.isEmpty_nil, ite_true]
  cases fuel with
  | zero => simp [runFuel, fuelNeeded]
  | succ fuel =>
    simp only [runFuel, entry_step ids initial distinct blocks bound arg]
    rw [run_header ids initial distinct _ _ _ _ _ (initializedRegisters_live ids distinct _ _)]
    have threshold : (2 * tripCount (initial.resolve arg) bound + 3 ≤ fuel) ↔
        (fuelNeeded (initial.resolve arg) bound ≤ fuel + 1) := by simp only [fuelNeeded]; omega
    simp only [threshold]

theorem run_loop_sufficient (ids : Ids) (initial : Initial) (distinct : Ids.Distinct ids)
    (bound arg : UInt32) (fuel : Nat) (enough : fuelNeeded (initial.resolve arg) bound ≤ fuel) :
    run (loop ids initial) (initial.inputs bound arg) fuel =
      .ret (.u32 (evalSource (initial.resolve arg) bound)) := by
  simp [run_loop ids initial distinct, enough]

end Dewdrop.ControlLoopFamily
