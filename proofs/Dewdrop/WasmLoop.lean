import Dewdrop.ProductionWasm

namespace Dewdrop.WasmLoop

open ProductionWasm (Flow Op State)

inductive Instruction where
  | core (op : Op)
  | i32Add

inductive Code where
  | done
  | next (op : Instruction) (rest : Code)
  | block (body rest : Code)
  | loop (body rest : Code)

structure Function where
  localCount : Nat
  code : Code

private def readIndex (make : UInt32 → Op) (bytes : List Nat) : Option (Instruction × List Nat) :=
  match bytes with
  | n :: rest => if n < 128 then some (.core (make (UInt32.ofNat n)), rest) else none
  | [] => none

private def readOp (opcode : Nat) (rest : List Nat) : Option (Instruction × List Nat) :=
  match opcode with
  | 0x00 => some (.core .unreachable, rest)
  | 0x0c => readIndex .br rest
  | 0x0d => readIndex .brIf rest
  | 0x0f => some (.core .ret, rest)
  | 0x20 => readIndex .localGet rest
  | 0x21 => readIndex .localSet rest
  | 0x22 => readIndex .localTee rest
  | 0x41 =>
    match rest with
    | n :: tail =>
      if n < 128 then
        let value := if n < 64 then n else 2 ^ 32 + n - 128
        some (.core (.i32Const (UInt32.ofNat value)), tail)
      else none
    | [] => none
  | 0x49 => some (.core .i32LtU, rest)
  | 0x6a => some (.i32Add, rest)
  | _ => none

private def readCode : Nat → List Nat → Option (Code × List Nat)
  | _ + 1, 0x0b :: rest => some (.done, rest)
  | budget + 1, 0x02 :: 0x40 :: rest => do
    let (body, afterBody) ← readCode budget rest
    let (tail, remaining) ← readCode budget afterBody
    return (.block body tail, remaining)
  | budget + 1, 0x03 :: 0x40 :: rest => do
    let (body, afterBody) ← readCode budget rest
    let (tail, remaining) ← readCode budget afterBody
    return (.loop body tail, remaining)
  | budget + 1, opcode :: rest => do
    let (op, afterOp) ← readOp opcode rest
    let (tail, remaining) ← readCode budget afterOp
    return (.next op tail, remaining)
  | _, _ => none

/-- Read the counted-loop subset, including a single run of i32 locals,
    empty-type block/loop labels, one-byte immediates and the final end. -/
def decodeBody : List Nat → Option Function
  | 1 :: count :: 0x7f :: bytes => do
    if count = 0 || 128 ≤ count then none else
      let (code, rest) ← readCode bytes.length bytes
      match rest with
      | [] => some ⟨count, code⟩
      | _ :: _ => none
  | _ => none

private def step (op : Instruction) (state : State) : Flow :=
  match op with
  | .core op => ProductionWasm.step op state
  | .i32Add =>
    match state.stack with
    | right :: left :: rest => .normal { state with stack := (left + right) :: rest }
    | _ => .trapped .invalidState state

private def restoreStack (saved : List UInt32) (state : State) : Flow :=
  if state.stack.isEmpty then .normal { state with stack := saved }
  else .trapped .invalidState state

private def leaveBlock (saved : List UInt32) : Flow → Flow
  | .normal state => restoreStack saved state
  | .branch 0 state => .normal { state with stack := saved }
  | .branch (depth + 1) state => .branch depth state
  | other => other

private abbrev Run := Option (Flow × Nat)

private def following (first : Run) (rest : State → Run) : Run := do
  let (flow, firstEdges) ← first
  match flow with
  | .normal next =>
    let (result, restEdges) ← rest next
    return (result, firstEdges + restEdges)
  | other => return (other, firstEdges)

/-- A depth-zero branch to a loop restarts the body on an empty stack.
    An outward branch loses one label while passing through the loop. The
    count records taken back edges, including those of nested loops. -/
private def repeatLoop (body : State → Run) (saved : List UInt32) : Nat → State → Run
  | 0, _ => none
  | budget + 1, state => do
    let (flow, nestedEdges) ← body { state with stack := [] }
    match flow with
    | .branch 0 next =>
      let (exit, restEdges) ← repeatLoop body saved budget next
      return (exit, nestedEdges + 1 + restEdges)
    | .branch (depth + 1) next => return (.branch depth next, nestedEdges)
    | .normal next => return (restoreStack saved next, nestedEdges)
    | other => return (other, nestedEdges)

private def run (budget : Nat) : Code → State → Run
  | .done, state => some (.normal state, 0)
  | .next op rest, state => following (some (step op state, 0)) (run budget rest)
  | .block body rest, state =>
    let nested := run budget body { state with stack := [] }
    following (nested.map fun (flow, edges) => (leaveBlock state.stack flow, edges)) (run budget rest)
  | .loop body rest, state =>
    following (repeatLoop (run budget body) state.stack budget state) (run budget rest)

private def execute (function : Function) (n : UInt32) : Option (UInt32 × Nat) := do
  let initial : State := ⟨[], n :: List.replicate function.localCount 0, 0, []⟩
  let (flow, edges) ← run (n.toNat + 1) function.code initial
  match ProductionWasm.finish flow with
  | .returned result _ => some (result, edges)
  | .trapped .. => none

/-- Decode and run with enough room to compare once for every possible value
    from 0 through n. Exhausting the input-derived bound gives none. -/
def executeWithTrips (raw : List Nat) (n : UInt32) : Option (UInt32 × Nat) :=
  (decodeBody raw).bind fun function => execute function n

def executeBody (raw : List Nat) (n : UInt32) : Option UInt32 :=
  (executeWithTrips raw n).map Prod.fst

private def instructions (ops : List Op) (rest : Code := .done) : Code :=
  ops.foldr (fun op => .next (.core op)) rest

private def loopCode : Code :=
  .block
    (instructions [.localGet 1, .localGet 0, .i32LtU, .localTee 3, .brIf 0,
      .localGet 1, .localSet 2, .br 2])
    (instructions [.localGet 1, .i32Const 1]
      (.next .i32Add (instructions [.localTee 3, .localSet 1, .br 0])))

def counted : Function :=
  ⟨3, .block (instructions [.i32Const 0, .localSet 1] (.loop loopCode .done))
    (instructions [.localGet 2, .ret, .unreachable])⟩

def loopBytes : List Nat := [
  0x01, 0x03, 0x7f, 0x02, 0x40, 0x41, 0x00, 0x21, 0x01, 0x03, 0x40, 0x02, 0x40, 0x20, 0x01,
  0x20, 0x00, 0x49, 0x22, 0x03, 0x0d, 0x00, 0x20, 0x01, 0x21, 0x02, 0x0c, 0x02, 0x0b, 0x20,
  0x01, 0x41, 0x01, 0x6a, 0x22, 0x03, 0x21, 0x01, 0x0c, 0x00, 0x0b, 0x0b, 0x20, 0x02, 0x0f,
  0x00, 0x0b]

theorem decode_loopBytes : decodeBody loopBytes = some counted := rfl

private def frame (n i result temp : UInt32) : State := ⟨[], [n, i, result, temp], 0, []⟩

private theorem iteration (budget : Nat) (n i result temp : UInt32) :
    run budget loopCode (frame n i result temp) =
      if i < n then some (.branch 0 (frame n (i + 1) result (i + 1)), 0)
      else some (.branch 1 (frame n i i 0), 0) := by
  by_cases continues : i < n <;>
    simp [loopCode, run, following, leaveBlock, step, instructions, frame, ProductionWasm.step,
      ProductionWasm.writeLocal, ProductionWasm.push, ProductionWasm.boolWord, continues]

/-- A taken back edge increments the unsigned counter without wrapping, even
    when n is the largest representable U32. -/
theorem increment_toNat (i n : UInt32) (continues : i < n) :
    (i + 1).toNat = i.toNat + 1 := by
  have below := UInt32.lt_iff_toNat_lt.mp continues
  have nFits := UInt32.toNat_lt_size n
  change n.toNat < 2 ^ 32 at nFits
  rw [UInt32.toNat_add]
  change (i.toNat + 1) % 2 ^ 32 = i.toNat + 1
  exact Nat.mod_eq_of_lt (by omega)

private theorem loopProgress (budget remaining : Nat) (n i result temp : UInt32)
    (le : i.toNat ≤ n.toNat) (distance : n.toNat - i.toNat = remaining) :
    repeatLoop (run budget loopCode) [] (remaining + 1) (frame n i result temp) =
      some (.branch 0 (frame n n n 0), remaining) := by
  induction remaining generalizing i temp with
  | zero =>
    have same : i = n := UInt32.toNat_inj.mp (by omega)
    subst i
    rw [repeatLoop]
    simp only [show { frame n n result temp with stack := [] } = frame n n result temp from rfl, iteration]
    simp
  | succ before ih =>
    have continues : i < n := UInt32.lt_iff_toNat_lt.mpr (by omega)
    have next := increment_toNat i n continues
    have after := ih (i + 1) (i + 1) (by omega) (by omega)
    rw [repeatLoop]
    simp only [show { frame n i result temp with stack := [] } = frame n i result temp from rfl,
      iteration, ite_eq_left continues]
    simp [after, Nat.add_comm]

private theorem execute_counted (n : UInt32) : execute counted n = some (n, n.toNat) := by
  have loop := loopProgress (n.toNat + 1) n.toNat n 0 0 0 (by simp) (by simp)
  change repeatLoop (run (n.toNat + 1) loopCode) [] (n.toNat + 1)
    (⟨[], [n, 0, 0, 0], 0, []⟩ : State) = _ at loop
  unfold execute
  simp [counted, instructions, run, following, step, ProductionWasm.step, ProductionWasm.writeLocal,
    ProductionWasm.push, loop, frame, leaveBlock, ProductionWasm.finish]

/-- The decoded body terminates after exactly n back edges and returns n. -/
theorem loopBytes_tripCount (n : UInt32) : executeWithTrips loopBytes n = some (n, n.toNat) := by
  simp only [executeWithTrips, decode_loopBytes, Option.bind_some, execute_counted]

theorem loopBytes_correct (n : UInt32) : executeBody loopBytes n = some n := by
  simp only [executeBody, loopBytes_tripCount, Option.map_some]

end Dewdrop.WasmLoop
