import Dewdrop.AxiomAudit

/-!
Argument setup for scalar indirect calls emitted by opcode 609. The register
numbers follow the internal Dew ABI (including SysV on x86-64 Windows). FP
registers inhabit a separate bank. An immutable source represents a constant
or a frame load from a frame pointer disjoint from the outgoing area.

The direct path checks sources against registers already written. A possible
large-frame address computation is accounted for even when a particular read
does not use it. The fallback saves the original target and address scratch
registers, captures the callee and every argument, then reads the captures
into the ABI locations. This model starts with correctly allocated homes and
assumes instruction execution implements the emitter's scalar register and
frame-access primitives. It covers call setup and stack restoration.
-/
namespace Dewdrop.IndirectCallArguments

inductive Arch where
  | x86 | arm | rv
  deriving DecidableEq

abbrev Register := Nat
abbrev Word := BitVec 64
abbrev Registers := Register → Word

def gp (index : Nat) : Register := index
def fp (index : Nat) : Register := 32 + index

def Arch.gpArg : Arch → Nat → Register
  | .x86, n => gp ([7, 6, 2, 1, 8, 9][n]?.getD 0)
  | .arm, n => gp n
  | .rv, n => gp (10 + n)

def Arch.fpArg : Arch → Nat → Register
  | .rv, n => fp (10 + n)
  | _, n => fp n

def Arch.target : Arch → Register
  | .x86 => gp 11
  | .arm => gp 16
  | .rv => gp 5

def Arch.address : Arch → List Register
  | .x86 => []
  | .arm => [gp 11]
  | .rv => [gp 29]

def layoutFrom (arch : Arch) : Nat → Nat → List Bool → List Register
  | _, _, [] => []
  | ints, fps, false :: rest => arch.gpArg ints :: layoutFrom arch (ints + 1) fps rest
  | ints, fps, true :: rest => arch.fpArg fps :: layoutFrom arch ints (fps + 1) rest

def layout (arch : Arch) (fpArgs : List Bool) : List Register := layoutFrom arch 0 0 fpArgs

@[simp] theorem layoutFrom_length (arch : Arch) (ints fps : Nat) (kinds : List Bool) :
    (layoutFrom arch ints fps kinds).length = kinds.length := by
  induction kinds generalizing ints fps with
  | nil => rfl
  | cons kind rest ih => cases kind <;> simp [layoutFrom, ih]

private def layouts : Nat → List (List Bool)
  | 0 => [[]]
  | n + 1 => [] :: (layouts n).flatMap (fun rest => [false :: rest, true :: rest])

private theorem mem_layouts (kinds : List Bool) (n : Nat) (bound : kinds.length ≤ n) :
    kinds ∈ layouts n := by
  induction n generalizing kinds with
  | zero => cases kinds <;> simp_all [layouts]
  | succ n ih =>
    cases kinds with
    | nil => simp [layouts]
    | cons kind rest =>
      simp only [layouts, List.mem_cons, List.mem_flatMap]
      exact Or.inr ⟨rest, ih rest (by simpa using bound), by cases kind <;> simp⟩

theorem layout_disjoint (arch : Arch) (kinds : List Bool) (bound : kinds.length ≤ 6) :
    (layout arch kinds).Nodup ∧ arch.target ∉ layout arch kinds ∧
    ∀ addr ∈ arch.address, addr ∉ layout arch kinds := by
  let good := fun l => decide ((layout arch l).Nodup ∧ arch.target ∉ layout arch l ∧
    (arch.address.all fun addr => !(layout arch l).contains addr) = true)
  have table : (layouts 6).all good = true := by
    cases arch <;> decide +kernel
  have ⟨unique, target, address⟩ := of_decide_eq_true (List.all_eq_true.mp table kinds (mem_layouts kinds 6 bound))
  refine ⟨unique, target, fun addr member overlap => ?_⟩
  have miss := List.all_eq_true.mp address addr member
  simp [overlap] at miss

inductive Source where
  | immutable (word : Word)
  | register (id : Register) (readView : Word → Word)

def Source.read (regs : Registers) : Source → Word
  | .immutable word => word
  | .register id readView => readView (regs id)

def Source.unclobbered (writes : List Register) : Source → Bool
  | .immutable _ => true
  | .register id _ => !writes.contains id

/-- The emitter puts GP reads in the low 32 bits, FP reads in the high 32 bits. -/
def writeMask : List Register → BitVec 64
  | [] => 0
  | reg :: rest => ((1 : BitVec 64) <<< reg) ||| writeMask rest

theorem writeMask_get (writes : List Register) (id : Register) (valid : id < 64) :
    (writeMask writes).getLsbD id = writes.contains id := by
  induction writes with
  | nil => simp [writeMask]
  | cons head rest ih =>
    have shift : (((1 : BitVec 64) <<< head).getLsbD id) = (id == head) := by
      by_cases same : head = id
      · simp [same, valid]
      · by_cases lower : head ≤ id
        · have positive : id - head ≠ 0 := by unfold Register at *; omega
          simp [valid, Ne.symm same, positive]
        · have above : id < head := Nat.lt_of_not_ge lower
          have distinct : id ≠ head := Nat.ne_of_lt above
          simp [valid, above, distinct]
    change (((1 : BitVec 64) <<< head) ||| writeMask rest).getLsbD id = (head :: rest).contains id
    rw [BitVec.getLsbD_or, shift, ih]
    by_cases same : id = head <;> simp [same]

theorem writeMask_disjoint (writes : List Register) (id : Register) (valid : id < 64) :
    (writeMask writes &&& writeMask [id]) = 0 ↔ id ∉ writes := by
  rw [BitVec.eq_of_getLsbD_eq_iff]
  constructor
  · intro bits member
    have selected := bits id valid
    rw [BitVec.getLsbD_and, writeMask_get writes id valid, writeMask_get [id] id valid] at selected
    simp [member] at selected
  · intro miss bit inRange
    rw [BitVec.getLsbD_and, writeMask_get writes bit inRange, writeMask_get [id] bit inRange]
    by_cases same : bit = id <;> simp [same, miss]

inductive Kind where
  | gp | f32 | f64
  deriving DecidableEq

def Kind.fp : Kind → Bool
  | .gp => false
  | _ => true

def Kind.abiWord (arch : Arch) : Kind → Word → Word
  | .f32, value => (value &&& 0x00000000ffffffff) ||| (if arch = .rv then 0xffffffff00000000 else 0)
  | _, value => value

structure Operand where
  kind : Kind
  source : Source

structure Move where
  dst : Register
  operand : Operand

def write (regs : Registers) (id : Register) (value : Word) : Registers :=
  fun reg => if reg = id then value else regs reg

@[simp] theorem write_self (regs : Registers) (id : Register) (value : Word) :
    write regs id value id = value := by simp [write]

theorem write_other (regs : Registers) (id reg : Register) (value : Word) (distinct : reg ≠ id) :
    write regs id value reg = regs reg := by simp [write, distinct]

def writeAddress (arch : Arch) (regs : Registers) (scratch : Word) : Registers :=
  arch.address.foldl (fun state id => write state id scratch) regs

def Move.extras (arch : Arch) (move : Move) : List Register :=
  (if move.operand.kind.fp then [arch.target] else []) ++ arch.address

def Move.writes (arch : Arch) (move : Move) : List Register := move.dst :: move.extras arch

def Move.result (arch : Arch) (move : Move) (value : Word) : Word := move.operand.kind.abiWord arch value

/-- `scratch` supplies an arbitrary value for an address-scratch clobber. -/
def install (arch : Arch) (scratch : Word) (regs : Registers) (move : Move) (word : Word) : Registers :=
  let loaded := writeAddress arch regs scratch
  let staged := if move.operand.kind.fp then write loaded arch.target word else loaded
  write staged move.dst (move.result arch word)

@[simp] theorem install_at (arch : Arch) (scratch : Word) (regs : Registers) (move : Move) (word : Word) :
    install arch scratch regs move word move.dst = move.result arch word := by simp [install]

private theorem install_other (arch : Arch) (scratch : Word) (regs : Registers) (move : Move)
    (word : Word) (reg : Register) (outside : reg ∉ move.writes arch) :
    install arch scratch regs move word reg = regs reg := by
  cases arch <;> cases move with
  | mk dst operand =>
    cases operand with
    | mk kind source =>
      cases kind <;>
        simp_all [Move.writes, Move.extras, Kind.fp, writeAddress, Arch.address, install, write]

def unchanged (initial current : Registers) (writes : List Register) : Prop :=
  ∀ reg, reg ∉ writes → current reg = initial reg

private theorem Source.read_same (source : Source) {initial current : Registers} {writes : List Register}
    (agree : unchanged initial current writes) (available : source.unclobbered writes = true) :
    source.read current = source.read initial := by
  cases source with
  | immutable => rfl
  | register id view =>
    have miss : id ∉ writes := by simpa [Source.unclobbered] using available
    simp [Source.read, agree id miss]

def safeFrom (arch : Arch) : List Register → List Move → Bool
  | _, [] => true
  | written, move :: rest =>
    move.operand.source.unclobbered written && safeFrom arch (move.writes arch ++ written) rest

def direct (arch : Arch) (scratch : Word) : Registers → List Move → Registers
  | regs, [] => regs
  | regs, move :: rest => direct arch scratch (install arch scratch regs move (move.operand.source.read regs)) rest

def frozen (arch : Arch) (scratch : Word) (original : Registers) : Registers → List Move → Registers
  | regs, [] => regs
  | regs, move :: rest => frozen arch scratch original
      (install arch scratch regs move (move.operand.source.read original)) rest

theorem direct_eq_frozen (arch : Arch) (scratch : Word) (moves : List Move)
    {original regs : Registers} {writes : List Register}
    (agree : unchanged original regs writes) (safe : safeFrom arch writes moves = true) :
    direct arch scratch regs moves = frozen arch scratch original regs moves := by
  induction moves generalizing regs writes with
  | nil => rfl
  | cons move rest ih =>
    obtain ⟨available, safeRest⟩ := Bool.and_eq_true_iff.mp safe
    simp only [direct, frozen, move.operand.source.read_same agree available]
    apply ih _ safeRest
    intro reg outside
    simp only [List.mem_append, not_or] at outside
    rw [install_other _ _ _ _ _ _ outside.1, agree reg outside.2]

private theorem frozen_other (arch : Arch) (scratch : Word) (original regs : Registers)
    (moves : List Move) (reg : Register) (outside : ∀ move ∈ moves, reg ∉ move.writes arch) :
    frozen arch scratch original regs moves reg = regs reg := by
  induction moves generalizing regs with
  | nil => rfl
  | cons move rest ih =>
    rw [frozen, ih _ (fun m h => outside m (List.mem_cons_of_mem _ h)),
      install_other _ _ _ _ _ _ (outside move List.mem_cons_self)]

/-- ABI destinations survive all later installations in the same argument list. -/
theorem frozen_arguments (arch : Arch) (scratch : Word) (original regs : Registers) (moves : List Move)
    (unique : (moves.map Move.dst).Nodup)
    (extras : ∀ m ∈ moves, ∀ n ∈ moves, m.dst ∉ n.extras arch)
    (move : Move) (member : move ∈ moves) :
    frozen arch scratch original regs moves move.dst = move.result arch (move.operand.source.read original) := by
  induction moves generalizing regs with
  | nil => simp at member
  | cons first rest ih =>
    simp only [List.map_cons, List.nodup_cons] at unique
    rcases List.mem_cons.mp member with same | later
    · subst first
      rw [frozen, frozen_other, install_at]
      intro m hm
      simp only [Move.writes, List.mem_cons, not_or]
      exact ⟨fun same => unique.1 (List.mem_map.mpr ⟨m, hm, same.symm⟩),
        extras move List.mem_cons_self m (List.mem_cons_of_mem _ hm)⟩
    · exact ih _ unique.2
        (fun m hm n hn => extras m (List.mem_cons_of_mem _ hm) n (List.mem_cons_of_mem _ hn)) later

/-- The fallback snapshots a source, then reloads the saved target and address registers. -/
def capture (arch : Arch) (scratch : Word) (regs : Registers) (source : Source) : Registers × Word :=
  let staged := write (writeAddress arch regs scratch) arch.target (source.read regs)
  let saved := staged arch.target
  let restoredTarget := write staged arch.target (regs arch.target)
  let restored := arch.address.foldl (fun state id => write state id (regs id)) restoredTarget
  (restored, saved)

@[simp] theorem capture_correct (arch : Arch) (scratch : Word) (regs : Registers) (source : Source) :
    capture arch scratch regs source = (regs, source.read regs) := by
  simp only [capture, write_self, Prod.mk.injEq, and_true]
  funext id
  cases arch <;> simp [writeAddress, Arch.address, Arch.target, write] <;> split <;> simp_all

/-- Captures are consecutive stack slots, starting with the call target at slot zero. -/
def captureAll (arch : Arch) (scratch : Word) : Registers → List Source → Registers × List Word
  | regs, [] => (regs, [])
  | regs, source :: rest =>
    let (restored, word) := capture arch scratch regs source
    let (after, words) := captureAll arch scratch restored rest
    (after, word :: words)

theorem captureAll_correct (arch : Arch) (scratch : Word) (regs : Registers) (sources : List Source) :
    captureAll arch scratch regs sources = (regs, sources.map (Source.read regs)) := by
  induction sources with
  | nil => rfl
  | cons head tail ih => simp [captureAll, ih, capture_correct]

def movesFrom (arch : Arch) : Nat → Nat → List Operand → List Move
  | _, _, [] => []
  | ints, fps, head :: tail =>
    if head.kind.fp then ⟨arch.fpArg fps, head⟩ :: movesFrom arch ints (fps + 1) tail
    else ⟨arch.gpArg ints, head⟩ :: movesFrom arch (ints + 1) fps tail

def moves (arch : Arch) (args : List Operand) : List Move := movesFrom arch 0 0 args

private theorem movesFrom_layout (arch : Arch) (ints fps : Nat) (args : List Operand) :
    (movesFrom arch ints fps args).map Move.dst = layoutFrom arch ints fps (args.map (·.kind.fp)) := by
  induction args generalizing ints fps with
  | nil => rfl
  | cons head tail ih =>
    cases head with
    | mk kind source => cases kind <;> simp [movesFrom, layoutFrom, Kind.fp, ih]

private def calleeMove (arch : Arch) (callee : Source) : Move := ⟨arch.target, ⟨.gp, callee⟩⟩

private def installCaptured (arch : Arch) (scratch : Word) : Registers → List Move → List Word → Registers
  | regs, move :: rest, word :: words => installCaptured arch scratch (install arch scratch regs move word) rest words
  | regs, _, _ => regs

private theorem installCaptured_frozen (arch : Arch) (scratch : Word) (original regs : Registers) (moveList : List Move) :
    installCaptured arch scratch regs moveList (moveList.map (fun m => m.operand.source.read original)) =
    frozen arch scratch original regs moveList := by
  induction moveList generalizing regs with
  | nil => rfl
  | cons head tail ih => exact ih _

private theorem frozen_finish (arch : Arch) (scratch : Word) (original regs : Registers)
    (moveList : List Move) (last : Move) :
    frozen arch scratch original regs (moveList ++ [last]) =
    install arch scratch (frozen arch scratch original regs moveList) last (last.operand.source.read original) := by
  induction moveList generalizing regs with
  | nil => rfl
  | cons head tail ih => exact ih _

/-- In the snapshot branch, `install` permits the same address scratch write as direct
placement. Actual outgoing-slot loads can retain that register's incoming value. -/
def setup (arch : Arch) (scratch : Word) (regs : Registers) (args : List Operand) (callee : Source) : Registers :=
  let moveList := moves arch args
  let last := calleeMove arch callee
  if safeFrom arch [] (moveList ++ [last]) then direct arch scratch regs (moveList ++ [last])
  else
    let (after, words) := captureAll arch scratch regs (callee :: moveList.map (·.operand.source))
    match words with
    | target :: values => install arch scratch (installCaptured arch scratch after moveList values) last target
    | [] => after

private theorem setup_frozen (arch : Arch) (scratch : Word) (regs : Registers)
    (args : List Operand) (callee : Source) :
    setup arch scratch regs args callee =
    install arch scratch (frozen arch scratch regs regs (moves arch args)) (calleeMove arch callee) (callee.read regs) := by
  unfold setup
  dsimp only
  split
  · rw [direct_eq_frozen arch scratch _ (fun _ _ => rfl) (by assumption), frozen_finish]
    rfl
  · simp only [captureAll_correct, List.map_cons, List.map_map, Function.comp_def]
    rw [installCaptured_frozen]

/-- Every scalar argument and the target contain the value read from its original home,
for all supported six-or-fewer argument layouts and arbitrary register/constant aliases. -/
theorem setup_correct (arch : Arch) (scratch : Word) (regs : Registers) (args : List Operand)
    (callee : Source) (bound : args.length ≤ 6) :
    setup arch scratch regs args callee arch.target = callee.read regs ∧
    ∀ move ∈ moves arch args,
      setup arch scratch regs args callee move.dst = move.result arch (move.operand.source.read regs) := by
  have dsts : (moves arch args).map Move.dst = layout arch (args.map (·.kind.fp)) :=
    movesFrom_layout arch 0 0 args
  obtain ⟨unique, target, address⟩ := layout_disjoint arch (args.map (·.kind.fp)) (by simpa using bound)
  rw [← dsts] at unique target address
  have targetOK : ∀ m ∈ moves arch args, m.dst ≠ arch.target := by
    intro m hm same
    exact target (List.mem_map.mpr ⟨m, hm, same⟩)
  have addressOK : ∀ m ∈ moves arch args, m.dst ∉ arch.address := by
    intro m hm overlaps
    exact address m.dst overlaps (List.mem_map_of_mem hm)
  rw [setup_frozen]
  refine ⟨by change install arch scratch _ (calleeMove arch callee) _ (calleeMove arch callee).dst = _
             rw [install_at]
             rfl, ?_⟩
  intro move member
  rw [install_other _ _ _ _ _ _ ?_]
  · apply frozen_arguments arch scratch regs regs _ unique _ _ member
    intro m hm n _
    simp only [Move.extras, List.mem_append, not_or]
    exact ⟨by split <;> simp [targetOK m hm], addressOK m hm⟩
  · simp [calleeMove, Move.writes, Move.extras, Kind.fp, targetOK move member, addressOK move member]

def extent (arity : Nat) : Nat := ((arity + 3) * 8 + 15) / 16 * 16

/-- Argument slots, saved target, and saved address scratch are in one aligned call area. -/
theorem stack_layout (arity : Nat) (bound : arity ≤ 6) :
    extent arity ≤ 80 ∧ extent arity % 16 = 0 ∧
    (∀ slot, slot ≤ arity + 2 → 8 * slot + 8 ≤ extent arity) ∧
    (∀ slot, slot ≤ arity → 8 * slot + 8 ≤ 8 * (arity + 1)) := by
  unfold extent
  refine ⟨by omega, by omega, ?_, ?_⟩
  · intro slot h
    omega
  · intro slot h
    omega

theorem restore_stack (arity sp : Nat) (aligned : sp % 16 = 0) (space : extent arity ≤ sp) :
    (sp - extent arity) % 16 = 0 ∧ sp - extent arity + extent arity = sp := by
  unfold extent at *
  omega

end Dewdrop.IndirectCallArguments

#audit_dewdrop_proofs Dewdrop.IndirectCallArguments
