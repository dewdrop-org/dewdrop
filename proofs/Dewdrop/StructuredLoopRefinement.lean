import Dewdrop.StructuredControl
import Dewdrop.ControlLoopFamily

namespace Dewdrop.StructuredLoopRefinement

open ScalarSource StructuredControl
open ControlLoopFamily (Initial Ids tripCount fuelNeeded evalSource)

/-!
The source command for the emitted scalar loop family. Source slot zero holds
the bound, slot one holds the optional start argument, and slot two is the
mutable counter. The literal and argument variants share the same loop
condition and increment. The result projection reads the counter, as the
source function's final expression does.
-/

def boundSlot : Fin 3 := ⟨0, by decide⟩
def argumentSlot : Fin 3 := ⟨1, by decide⟩
def counterSlot : Fin 3 := ⟨2, by decide⟩

def sourceEnv (bound arg index : UInt32) : Env 3 :=
  #v[bound, arg, index]

def initialEnv (bound arg : UInt32) : Env 3 :=
  sourceEnv bound arg 0

def finalEnv (initial : Initial) (bound arg : UInt32) : Env 3 :=
  sourceEnv bound arg (evalSource (initial.resolve arg) bound)

def counter (env : Env 3) : UInt32 :=
  env[counterSlot.val]

def startExpr : Initial → Expr 3 .u32
  | .literal value => .literal value
  | .parameter => .arg argumentSlot

def condition : Expr 3 .bool :=
  .compare .lt (.arg counterSlot) (.arg boundSlot)

def nextCounter : Expr 3 .u32 :=
  .binary .add (.arg counterSlot) (.literal 1)

def increment : Command 3 :=
  .assign counterSlot nextCounter

def whileCounter : Command 3 :=
  .loop condition increment

def command (initial : Initial) : Command 3 :=
  .seq (.assign counterSlot (startExpr initial)) whileCounter

private theorem set_counter (bound arg index new : UInt32) :
    (sourceEnv bound arg index).set counterSlot.val new counterSlot.isLt = sourceEnv bound arg new := by
  apply Vector.ext
  intro slot fits
  have valid : slot = 0 ∨ slot = 1 ∨ slot = 2 := by omega
  rcases valid with rfl | rfl | rfl <;> rfl

@[simp] theorem counter_sourceEnv (bound arg index : UInt32) :
    counter (sourceEnv bound arg index) = index := rfl

theorem eval_condition (bound arg index : UInt32) :
    eval (sourceEnv bound arg index) condition = .ok (decide (index < bound)) := rfl

theorem eval_nextCounter (bound arg index : UInt32) :
    eval (sourceEnv bound arg index) nextCounter = .ok (index + 1) := rfl

private theorem eval_startExpr (initial : Initial) (bound arg : UInt32) :
    eval (initialEnv bound arg) (startExpr initial) = .ok (initial.resolve arg) := by
  cases initial <;> rfl

theorem increment_executes (bound arg index : UInt32) :
    Executes increment (sourceEnv bound arg index) (.done (sourceEnv bound arg (index + 1))) := by
  have update := Executes.assign (slot := counterSlot) (eval_nextCounter bound arg index)
  rw [set_counter] at update
  exact update

/-- A true source loop test guarantees that the following increment is the
    mathematical successor of the current index, inside the U32 domain. -/
theorem taken_increment_no_wrap (bound arg index : UInt32)
    (test : eval (sourceEnv bound arg index) condition = .ok true) :
    (index + 1).toNat = index.toNat + 1 ∧ (index + 1).toNat ≤ bound.toNat := by
  have continues : index < bound := by simpa [eval_condition] using test
  have next := ControlLoopFamily.increment_toNat index bound continues
  have before := UInt32.lt_iff_toNat_lt.mp continues
  exact ⟨next, by omega⟩

/-- With a false initial test, the source loop returns the initial state
    without running the increment. -/
theorem whileCounter_zero_trip (bound arg index : UInt32) (stops : ¬ index < bound) :
    Executes whileCounter (sourceEnv bound arg index) (.done (sourceEnv bound arg index)) :=
  Executes.loopStop (by simp [eval_condition, stops])

/-- For every U32 counter and bound, the general source semantics has a
    finite evaluation derivation with the result computed by the loop family.
    The unsigned distance decreases once per taken iteration. -/
theorem whileCounter_executes (bound arg index : UInt32) :
    Executes whileCounter (sourceEnv bound arg index) (.done (sourceEnv bound arg (evalSource index bound))) := by
  induction trips : tripCount index bound generalizing index with
  | zero =>
    have stops : ¬ index < bound := by
      simp only [tripCount] at trips
      rw [UInt32.lt_iff_toNat_lt]
      omega
    simpa [ControlLoopFamily.evalSource_eq, stops] using whileCounter_zero_trip bound arg index stops
  | succ iterations ih =>
    have continues : index < bound := by
      simp only [tripCount] at trips
      exact UInt32.lt_iff_toNat_lt.mpr (by omega)
    have remaining : tripCount (index + 1) bound = iterations :=
      Nat.succ.inj ((ControlLoopFamily.tripCount_step index bound continues).symm.trans trips)
    rw [← ControlLoopFamily.evalSource_step index bound continues]
    exact .loopStep (by simp [eval_condition, continues]) (increment_executes bound arg index)
      (ih (index + 1) remaining)

theorem executes (initial : Initial) (bound arg : UInt32) :
    Executes (command initial) (initialEnv bound arg) (.done (finalEnv initial bound arg)) := by
  have assignment := Executes.assign (slot := counterSlot) (eval_startExpr initial bound arg)
  change Executes (.assign counterSlot (startExpr initial)) (initialEnv bound arg)
    (.done ((sourceEnv bound arg 0).set counterSlot.val (initial.resolve arg) counterSlot.isLt)) at assignment
  rw [set_counter] at assignment
  exact .seq assignment (whileCounter_executes bound arg (initial.resolve arg))

theorem compiled_reaches_finalEnv (initial : Initial) (bound arg : UInt32) :
    Steps (step (compiled (command initial))) (.running 0 (initialEnv bound arg))
      (.stopped (.done (finalEnv initial bound arg))) :=
  compile_correct (executes initial bound arg)

theorem counter_finalEnv (initial : Initial) (bound arg : UInt32) :
    counter (finalEnv initial bound arg) =
      if initial.resolve arg < bound then bound else initial.resolve arg := by
  exact ControlLoopFamily.evalSource_eq (initial.resolve arg) bound

/-- The general source derivation and actual emitted tape agree whenever the
    evaluator is given enough block fuel. This applies to literal starts and
    parameter starts, including starts at or above the bound. -/
theorem refines (ids : Ids) (initial : Initial) (distinct : ids.Distinct)
    (bound arg : UInt32) (fuel : Nat) (enough : fuelNeeded (initial.resolve arg) bound ≤ fuel) :
    Executes (command initial) (initialEnv bound arg) (.done (finalEnv initial bound arg)) ∧
      ControlTape.run (ControlLoopFamily.loop ids initial) (initial.inputs bound arg) fuel =
        .ret (.u32 (counter (finalEnv initial bound arg))) :=
  ⟨executes initial bound arg, ControlLoopFamily.run_loop_sufficient ids initial distinct bound arg fuel enough⟩

/-- The same correspondence with the emitted tape's exact fuel threshold.
    Fuel exhaustion is an evaluator outcome. The source command terminates
    for all starts and bounds. -/
theorem refines_exact (ids : Ids) (initial : Initial) (distinct : ids.Distinct)
    (bound arg : UInt32) (fuel : Nat) :
    Executes (command initial) (initialEnv bound arg) (.done (finalEnv initial bound arg)) ∧
      ControlTape.run (ControlLoopFamily.loop ids initial) (initial.inputs bound arg) fuel =
        if fuelNeeded (initial.resolve arg) bound ≤ fuel then
          .ret (.u32 (counter (finalEnv initial bound arg))) else .timeout :=
  ⟨executes initial bound arg, ControlLoopFamily.run_loop ids initial distinct bound arg fuel⟩

end Dewdrop.StructuredLoopRefinement
