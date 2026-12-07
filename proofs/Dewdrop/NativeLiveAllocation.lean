import Dewdrop.NativeAllocation
import Dewdrop.NativeLiveness
import Dewdrop.ScalarTapeDump

/-! Compose the recorded native reverse demand walk with ordered first-fit
register claims. This covers forward uses represented by the selected tape
range and scalar interval placement. Operand completeness outside the
modeled opcode set, CFG path liveness, phi aliases, and machine writes that
also touch scratch registers are separate obligations. -/
namespace Dewdrop.NativeLiveAllocation

open NativeAllocation (Coherent Decision Interval Lease Occupancy)
open NativeLiveness (Fields Frame LoopRange ScanOptions Use)

structure DemandRange where
  options : ScanOptions
  tape : ScopeFacts.Tape
  first : Nat
  count : Nat
  initial : Frame
  loops : List LoopRange := []
  loopFuel : Nat := 0

def DemandRange.rows (range : DemandRange) : List Nat :=
  NativeLiveness.reverseRows range.first range.count

def DemandRange.reads (range : DemandRange) : List Use :=
  NativeLiveness.scanReads range.options range.tape range.rows range.initial

def DemandRange.finalFields (range : DemandRange) : Fields :=
  (NativeLiveness.scanFrame range.options range.tape range.rows range.initial).fields

def DemandRange.Seeded (range : DemandRange) : Prop :=
  ∀ value, range.initial.fields.last value = 0 ∨
    range.first + 7 * range.count ≤ range.initial.fields.last value

/-- The closed interval starts at its definition. The final +4 field gives
its latest recorded use and loop widening only extends the high endpoint. -/
def DemandRange.lease (range : DemandRange) : Nat → Lease :=
  let fields := range.finalFields
  fun definition =>
    let raw := NativeLiveness.initialInterval fields definition
    ⟨⟨raw.lo, NativeLiveness.widenLoopEnd raw.lo range.loops range.loopFuel raw.hi⟩, false⟩

/-- The actual read may be later than the write being checked. This covers
every point after the definition and up to a forward use in the recorded walk. -/
def DemandRange.NeededAt (range : DemandRange) (value row : Nat) : Prop :=
  ∃ use ∈ range.reads, use.value = value ∧ value ≤ row ∧ row ≤ use.consumer

theorem DemandRange.needed_inLease (range : DemandRange) (seeded : range.Seeded) {value row : Nat}
    (needed : range.NeededAt value row) : (range.lease value).interval.LiveAt row := by
  obtain ⟨use, recorded, rfl, born, future⟩ := needed
  have atUse := NativeLiveness.reverseRange_contains_forward_use range.options range.tape
    range.first range.count range.initial seeded recorded (Nat.le_trans born future)
  have throughLoop := NativeLiveness.widenLoopEnd_preserves_point (fuel := range.loopFuel) range.loops atUse
  exact ⟨born, Nat.le_trans future throughLoop.2⟩

theorem DemandRange.forward_use_inLease (range : DemandRange) (seeded : range.Seeded) {use : Use}
    (recorded : use ∈ range.reads) (forward : use.value ≤ use.consumer) :
    (range.lease use.value).interval.LiveAt use.consumer :=
  range.needed_inLease seeded ⟨use, recorded, rfl, forward, Nat.le_refl _⟩

structure Allocation where
  choices : List (Nat × Decision)
  occupied : Occupancy

/-- Replay the allocator in a supplied priority order. Each definition has a
register predicate, e.g. the actual pass's reserved and clobbered registers. -/
def allocate (candidates : List Nat) (reservable : Nat → Nat → Bool) (lease : Nat → Lease) :
    List Nat → Occupancy → Allocation
  | [], occupancy => ⟨[], occupancy⟩
  | value :: tail, occupancy =>
    let placed := NativeAllocation.assign candidates (reservable value) occupancy (lease value)
    let rest := allocate candidates reservable lease tail placed.2
    ⟨(value, placed.1) :: rest.choices, rest.occupied⟩

private theorem assign_preserves_resident (candidates : List Nat) (reservable : Nat → Bool)
    (before : Occupancy) (candidate old : Lease) (reg : Nat)
    (resident : old ∈ before reg) :
    old ∈ (NativeAllocation.assign candidates reservable before candidate).2 reg := by
  unfold NativeAllocation.assign
  split
  · rename_i chosen hit
    change old ∈ (if reg = chosen then candidate :: before reg else before reg)
    split <;> simp [resident]
  · exact resident

private theorem assign_records_claim (candidates : List Nat) (reservable : Nat → Bool)
    (before : Occupancy) (candidate : Lease) (reg : Nat)
    (claim : (NativeAllocation.assign candidates reservable before candidate).1 = .register reg) :
    candidate ∈ (NativeAllocation.assign candidates reservable before candidate).2 reg := by
  unfold NativeAllocation.assign at *
  split at claim
  · rename_i chosen hit
    simp only [Decision.register.injEq] at claim
    subst chosen
    change candidate ∈ (if reg = reg then candidate :: before reg else before reg)
    simp
  · contradiction

theorem allocate_coherent (candidates : List Nat) (reservable : Nat → Nat → Bool)
    (lease : Nat → Lease) (definitions : List Nat) (initial : Occupancy)
    (valid : Coherent initial) : Coherent (allocate candidates reservable lease definitions initial).occupied := by
  induction definitions generalizing initial with
  | nil => exact valid
  | cons value tail ih =>
    exact ih _ (NativeAllocation.assign_coherent candidates (reservable value) initial (lease value) valid)

theorem allocate_preserves_resident (candidates : List Nat) (reservable : Nat → Nat → Bool)
    (lease : Nat → Lease) (definitions : List Nat) (initial : Occupancy) (reg : Nat) (old : Lease)
    (resident : old ∈ initial reg) : old ∈ (allocate candidates reservable lease definitions initial).occupied reg := by
  induction definitions generalizing initial with
  | nil => exact resident
  | cons value tail ih =>
    exact ih _ (assign_preserves_resident candidates (reservable value) initial (lease value) old reg resident)

/-- A selected register remains represented in the full occupancy trace.
Later competing claims can use a disjoint interval or spill, but cannot
remove this claim. -/
theorem allocate_records_claim (candidates : List Nat) (reservable : Nat → Nat → Bool)
    (lease : Nat → Lease) (definitions : List Nat) (initial : Occupancy) (value reg : Nat)
    (claim : (value, .register reg) ∈ (allocate candidates reservable lease definitions initial).choices) :
    lease value ∈ (allocate candidates reservable lease definitions initial).occupied reg := by
  induction definitions generalizing initial with
  | nil => simp [allocate] at claim
  | cons definition tail ih =>
    rw [allocate, List.mem_cons] at claim
    rcases claim with equal | later
    · have name : value = definition := congrArg Prod.fst equal
      subst definition
      have chosen := (congrArg Prod.snd equal).symm
      exact allocate_preserves_resident candidates reservable lease tail _ reg _
        (assign_records_claim candidates (reservable value) initial (lease value) reg chosen)
    · exact ih _ later

private theorem pairwise_residents {leases : List Lease} {left right : Lease}
    (coherent : leases.Pairwise (fun a b => a.interval.Disjoint b.interval))
    (inLeft : left ∈ leases) (inRight : right ∈ leases) (distinct : left ≠ right) :
    left.interval.Disjoint right.interval ∨ right.interval.Disjoint left.interval := by
  induction coherent with
  | nil => simp at inLeft
  | @cons first tail related _ ih =>
    rcases List.mem_cons.mp inLeft with rfl | leftTail
    · rcases List.mem_cons.mp inRight with equal | rightTail
      · exact False.elim (distinct equal.symm)
      · exact .inl (related right rightTail)
    · rcases List.mem_cons.mp inRight with rfl | rightTail
      · exact .inr (related left leftTail)
      · exact ih leftTail rightTail

def DemandRange.assign (range : DemandRange) (registers : List Nat) (reservable : Nat → Nat → Bool)
    (definitions : List Nat) : Allocation :=
  allocate registers reservable range.lease definitions (fun _ => [])

/-- If two distinct definitions are both covered at a row, their selected
registers cannot agree. This also applies at touching interval endpoints. -/
theorem DemandRange.live_claims_separate (range : DemandRange) (registers : List Nat)
    (reservable : Nat → Nat → Bool) (definitions : List Nat) {left right leftReg rightReg row : Nat}
    (different : left ≠ right)
    (leftClaim : (left, .register leftReg) ∈ (range.assign registers reservable definitions).choices)
    (rightClaim : (right, .register rightReg) ∈ (range.assign registers reservable definitions).choices)
    (leftLive : (range.lease left).interval.LiveAt row)
    (rightLive : (range.lease right).interval.LiveAt row) : leftReg ≠ rightReg := by
  intro alias
  subst rightReg
  have base : Coherent (fun _ => []) := by intro r; exact .nil
  have all := allocate_coherent registers reservable range.lease definitions (fun _ => []) base
  have presentLeft := allocate_records_claim registers reservable range.lease definitions (fun _ => [])
    left leftReg leftClaim
  have presentRight := allocate_records_claim registers reservable range.lease definitions (fun _ => [])
    right leftReg rightClaim
  have distinct : range.lease left ≠ range.lease right :=
    fun equal => different (congrArg (fun lease : Lease => lease.interval.first) equal)
  rcases pairwise_residents (all leftReg) presentLeft presentRight distinct with ahead | behind
  · exact NativeAllocation.disjoint_live_impossible ahead leftLive rightLive
  · exact NativeAllocation.disjoint_live_impossible behind rightLive leftLive

/-- Two distinct values needed at the same row by actual forward uses in the
scan receive distinct registers whenever both claims succeed. -/
theorem DemandRange.needed_registers_separate (range : DemandRange) (registers : List Nat)
    (reservable : Nat → Nat → Bool) (definitions : List Nat) {left right leftReg rightReg row : Nat}
    (seeded : range.Seeded) (different : left ≠ right)
    (leftClaim : (left, .register leftReg) ∈ (range.assign registers reservable definitions).choices)
    (rightClaim : (right, .register rightReg) ∈ (range.assign registers reservable definitions).choices)
    (leftNeeded : range.NeededAt left row) (rightNeeded : range.NeededAt right row) : leftReg ≠ rightReg :=
  range.live_claims_separate registers reservable definitions different leftClaim rightClaim
    (range.needed_inLease seeded leftNeeded) (range.needed_inLease seeded rightNeeded)

def writeRegister (before : Nat → α) (destination : Nat) (value : α) : Nat → α :=
  fun reg => if reg = destination then value else before reg

/-- Writing the claimed destination at any row in its lease preserves the
bits of each different register-allocated value still needed by the tape.
The statement models a single register write, excluding other instruction
clobbers and values placed in memory. -/
theorem DemandRange.write_preserves_needed (range : DemandRange) (registers : List Nat)
    (reservable : Nat → Nat → Bool) (definitions : List Nat) (before : Nat → α) (result : α)
    {written live destination other row : Nat} (seeded : range.Seeded) (different : written ≠ live)
    (writer : (written, .register destination) ∈ (range.assign registers reservable definitions).choices)
    (reader : (live, .register other) ∈ (range.assign registers reservable definitions).choices)
    (writable : (range.lease written).interval.LiveAt row) (needed : range.NeededAt live row) :
    writeRegister before destination result other = before other := by
  have distinct := range.live_claims_separate registers reservable definitions different writer reader writable
    (range.needed_inLease seeded needed)
  simp [writeRegister, Ne.symm distinct]

/-! A narrow report adapter. The IR dump displays `row / 7`, resolves SSA
aliases, and omits metadata rows and demand fields. For a checked single
block of parameters, constants and U32 arithmetic we set the visible
opcode/operand columns at `7 * id` and zero the others. This is a projection
for modeled reads, not a reconstruction of all bits of the production tape
or of the compiler's final register assignments. A Boolean coverage check
requires every report-visible read to occur in the projected scan. -/

private def scalarSupported : ScalarTape.Op → Bool
  | .param _ | .literal _ | .truth _ | .binary _ _ _ => true
  | .compare _ _ _ => false

private def arithmeticCode : ScalarSource.Arithmetic → UInt32
  | .add => 106
  | .sub => 107
  | .mul => 108

private def wordOffset (id : Nat) : UInt32 := UInt32.ofNat (7 * id)

private def rowColumn (row : ScalarTape.Row) (column : Nat) : UInt32 :=
  match row.operation, column with
  | .param _, 0 => 1
  | .param ordinal, 1 => UInt32.ofNat ordinal
  | .literal value, 1 => value
  | .truth value, 1 => if value then 1 else 0
  | .binary op _ _, 0 => arithmeticCode op
  | .binary _ left _, 1 => wordOffset left
  | .binary _ _ right, 2 => wordOffset right
  | _, _ => 0

/-- Construct the liveness projection at the original displayed row IDs.
Gaps remain gaps instead of renumbering operand references. -/
def projectTape (tape : ScalarTape.Tape) : ScopeFacts.Tape :=
  Array.ofFn fun index : Fin (7 * (tape.returnId + 1)) =>
    let id := index.val / 7
    let column := index.val % 7
    if id = tape.returnId then
      if column = 0 then 25 else if column = 1 then wordOffset tape.resultId else 0
    else match tape.rows.find? (fun row => row.id == id) with
      | some row => rowColumn row column
      | none => 0

/-- Demand is zero before scanning the straight-line report from its return. -/
def projectedRange (tape : ScalarTape.Tape) : DemandRange where
  options := ⟨0, fun _ => true, fun _ _ => []⟩
  tape := projectTape tape
  first := 7
  count := tape.returnId
  initial := ⟨⟨fun _ => 0, fun _ => 0⟩, ⟨7, 7 * (tape.returnId + 1)⟩⟩

theorem projected_seeded (tape : ScalarTape.Tape) : (projectedRange tape).Seeded := fun _ => .inl rfl

/-- Read pairs in packed word offsets, directly from the printed operands
and the returned value. -/
def visibleUses (tape : ScalarTape.Tape) : List (Nat × Nat) :=
  (tape.rows.flatMap fun row => row.operation.operands.map fun value => (7 * value, 7 * row.id)) ++
    [(7 * tape.resultId, 7 * tape.returnId)]

def coversVisible (tape : ScalarTape.Tape) : Bool :=
  let recorded := (projectedRange tape).reads
  (visibleUses tape).all fun (value, consumer) =>
    decide (value ≤ consumer) && recorded.any (fun use => use.value == value && use.consumer == consumer)

theorem visible_needed (tape : ScalarTape.Tape) (covered : coversVisible tape = true)
    {value consumer point : Nat} (ref : (value, consumer) ∈ visibleUses tape)
    (born : value ≤ point) (future : point ≤ consumer) : (projectedRange tape).NeededAt value point := by
  have checked := List.all_eq_true.mp covered (value, consumer) ref
  simp only [Bool.and_eq_true] at checked
  obtain ⟨use, inTrace, matched⟩ := List.any_eq_true.mp checked.2
  have equal : use.value = value ∧ use.consumer = consumer := by simpa using matched
  exact ⟨use, inTrace, equal.1, by omega, by omega⟩

theorem visible_registers_separate (tape : ScalarTape.Tape) (covered : coversVisible tape = true)
    (registers : List Nat) (reservable : Nat → Nat → Bool) (definitions : List Nat)
    {first second firstRegister secondRegister row firstConsumer secondConsumer : Nat}
    (different : first ≠ second)
    (firstClaim : (first, .register firstRegister) ∈
      ((projectedRange tape).assign registers reservable definitions).choices)
    (secondClaim : (second, .register secondRegister) ∈
      ((projectedRange tape).assign registers reservable definitions).choices)
    (firstUse : (first, firstConsumer) ∈ visibleUses tape) (firstBorn : first ≤ row)
    (firstFuture : row ≤ firstConsumer)
    (secondUse : (second, secondConsumer) ∈ visibleUses tape) (secondBorn : second ≤ row)
    (secondFuture : row ≤ secondConsumer) : firstRegister ≠ secondRegister :=
  (projectedRange tape).needed_registers_separate registers reservable definitions
    (projected_seeded tape) different firstClaim secondClaim
    (visible_needed tape covered firstUse firstBorn firstFuture)
    (visible_needed tape covered secondUse secondBorn secondFuture)

theorem visible_write_preserves (tape : ScalarTape.Tape) (covered : coversVisible tape = true)
    (registers : List Nat) (reservable : Nat → Nat → Bool) (definitions : List Nat)
    (before : Nat → α) (result : α) {written live destination other row consumer : Nat}
    (different : written ≠ live)
    (writer : (written, .register destination) ∈
      ((projectedRange tape).assign registers reservable definitions).choices)
    (reader : (live, .register other) ∈
      ((projectedRange tape).assign registers reservable definitions).choices)
    (writable : ((projectedRange tape).lease written).interval.LiveAt row)
    (ref : (live, consumer) ∈ visibleUses tape) (born : live ≤ row) (future : row ≤ consumer) :
    writeRegister before destination result other = before other :=
  (projectedRange tape).write_preserves_needed registers reservable definitions before result
    (projected_seeded tape) different writer reader writable
    (visible_needed tape covered ref born future)

/-- Check the complete report and source with the canonical scalar reader,
select its named export, and verify the projected operand trace. The
retained description can be supplied directly to `projectedRange.assign`. -/
def certifyCanonical (source report : ByteArray) (name : String) : Option ScalarTape.Tape := do
  let checked ← ScalarTapeDump.checkModule source report
  let selected ← checked.find? (fun checked => checked.entry.name == name)
  let tape := selected.entry.tape
  if decide (7 * (tape.returnId + 1) ≤ UInt32.size) &&
      tape.rows.all (fun row => scalarSupported row.operation) && coversVisible tape then some tape
  else none

theorem certifyCanonical_covers (source report : ByteArray) (name : String) (tape : ScalarTape.Tape)
    (accepted : certifyCanonical source report name = some tape) : coversVisible tape = true := by
  unfold certifyCanonical at accepted
  cases module : ScalarTapeDump.checkModule source report with
  | none => simp [module] at accepted
  | some checked =>
    rw [module] at accepted
    change (checked.find? (fun checked => checked.entry.name == name)).bind _ = some tape at accepted
    cases exportFound : checked.find? (fun checked => checked.entry.name == name) with
    | none => simp [exportFound] at accepted
    | some selected =>
      simp only [exportFound, Option.bind_some] at accepted
      split at accepted
      · rename_i check
        have valid : coversVisible selected.entry.tape = true := by
          simp only [Bool.and_eq_true] at check
          exact check.2
        cases accepted
        exact valid
      · contradiction

/-- On an accepted report, even a write earlier than the protected value's
next visible consumer preserves its assigned register contents. -/
theorem certified_write_preserves (source report : ByteArray) (name : String) (tape : ScalarTape.Tape)
    (accepted : certifyCanonical source report name = some tape)
    (registers : List Nat) (reservable : Nat → Nat → Bool) (definitions : List Nat)
    (before : Nat → α) (result : α) {written live destination other row consumer : Nat}
    (different : written ≠ live)
    (writer : (written, .register destination) ∈
      ((projectedRange tape).assign registers reservable definitions).choices)
    (reader : (live, .register other) ∈
      ((projectedRange tape).assign registers reservable definitions).choices)
    (writable : ((projectedRange tape).lease written).interval.LiveAt row)
    (ref : (live, consumer) ∈ visibleUses tape) (born : live ≤ row) (future : row ≤ consumer) :
    writeRegister before destination result other = before other :=
  visible_write_preserves tape (certifyCanonical_covers source report name tape accepted)
    registers reservable definitions before result different writer reader writable ref born future

end Dewdrop.NativeLiveAllocation
