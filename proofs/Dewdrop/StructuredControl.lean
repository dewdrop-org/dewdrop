import Dewdrop.ScalarSource

/-! Structured U32 locals, sequencing, conditional branches, and while loops.
The source semantics evaluates typed expressions using ScalarSource. Layout
certificates allow arbitrary block labels. A separate executable compiler
constructs a contiguous layout and a proof that it meets the same rules. -/

namespace Dewdrop.StructuredControl
open ScalarSource

inductive Command (n : Nat) where
  | skip
  | assign (slot : Fin n) (value : Expr n .u32)
  | seq (first second : Command n)
  | branch (test : Expr n .bool) (yes no : Command n)
  | loop (test : Expr n .bool) (body : Command n)

inductive Result (n : Nat) where
  | done (env : Env n)
  | trapped (reason : Trap)

/-- Ordinary terminating and trapping source evaluations. The loop rules
require an actual derivation for each taken iteration. -/
inductive Executes : Command n → Env n → Result n → Prop where
  | skip : Executes .skip env (.done env)
  | assign (value : eval env expr = .ok v) :
    Executes (.assign slot expr) env (.done (env.set slot.val v slot.isLt))
  | assignTrap (fault : eval env expr = .error reason) : Executes (.assign slot expr) env (.trapped reason)
  | seq (first : Executes a env (.done middle)) (second : Executes b middle out) : Executes (.seq a b) env out
  | seqTrap (first : Executes a env (.trapped reason)) : Executes (.seq a b) env (.trapped reason)
  | branchTrue {conditionExpr : Expr n .bool} (test : eval env conditionExpr = .ok true) (taken : Executes yes env out) :
    Executes (.branch conditionExpr yes no) env out
  | branchFalse {conditionExpr : Expr n .bool} (test : eval env conditionExpr = .ok false) (taken : Executes no env out) :
    Executes (.branch conditionExpr yes no) env out
  | branchTrap {conditionExpr : Expr n .bool} (fault : eval env conditionExpr = .error reason) : Executes (.branch conditionExpr yes no) env (.trapped reason)
  | loopStop {conditionExpr : Expr n .bool} (test : eval env conditionExpr = .ok false) : Executes (.loop conditionExpr body) env (.done env)
  | loopStep {conditionExpr : Expr n .bool} (test : eval env conditionExpr = .ok true) (iteration : Executes body env (.done middle))
      (rest : Executes (.loop conditionExpr body) middle out) : Executes (.loop conditionExpr body) env out
  | loopBodyTrap {conditionExpr : Expr n .bool} (test : eval env conditionExpr = .ok true) (iteration : Executes body env (.trapped reason)) :
    Executes (.loop conditionExpr body) env (.trapped reason)
  | loopTestTrap {conditionExpr : Expr n .bool} (fault : eval env conditionExpr = .error reason) : Executes (.loop conditionExpr body) env (.trapped reason)

inductive Op (n : Nat) where
  | jump (dest : Nat)
  | assign (slot : Fin n) (value : Expr n .u32) (next : Nat)
  | branch (test : Expr n .bool) (yes no : Nat)
  | finish

abbrev Graph (n : Nat) := Nat → Option (Op n)

inductive Cursor (n : Nat) where
  | running (pc : Nat) (env : Env n)
  | stopped (out : Result n)

def step (g : Graph n) : Cursor n → Option (Cursor n)
  | .stopped _ => none
  | .running pc env => do
    match ← g pc with
    | .finish => return .stopped (.done env)
    | .jump next => return .running next env
    | .assign slot expr next =>
      match eval env expr with
      | .ok v => return .running next (env.set slot.val v slot.isLt)
      | .error reason => return .stopped (.trapped reason)
    | .branch test yes no =>
      match eval env test with
      | .ok b => return .running (if b then yes else no) env
      | .error reason => return .stopped (.trapped reason)

/-- The continuation at the end of a command only runs after normal completion. -/
@[simp] def resume (pc : Nat) : Result n → Cursor n
  | .done env => .running pc env
  | .trapped reason => .stopped (.trapped reason)

inductive Steps (next : σ → Option σ) : σ → σ → Prop where
  | refl : Steps next a a
  | cons (head : next a = some b) (tail : Steps next b c) : Steps next a c

theorem Steps.trans (first : Steps next a b) (second : Steps next b c) : Steps next a c := by
  induction first with
  | refl => exact second
  | cons h _ ih => exact .cons h (ih second)

theorem Steps.final_unique {next : σ → Option σ} (left : Steps next a b) (right : Steps next a c)
    (leftDone : next b = none) (rightDone : next c = none) : b = c := by
  induction left generalizing c with
  | refl =>
    cases right with
    | refl => rfl
    | cons h _ => simp [leftDone] at h
  | cons h _ ih =>
    cases right with
    | refl => simp [rightDone] at h
    | cons h' tail =>
      obtain rfl := Option.some.inj (h.symm.trans h')
      exact ih tail leftDone rightDone

/-- A checkable local correspondence between each structured construct and
its outgoing jumps. Neither reachability nor execution is a premise. -/
inductive Layout (g : Graph n) : Command n → Nat → Nat → Prop where
  | skip (op : g pc = some (.jump k)) : Layout g .skip pc k
  | assign (op : g pc = some (.assign slot expr k)) : Layout g (.assign slot expr) pc k
  | seq (first : Layout g a pc middle) (second : Layout g b middle k) : Layout g (.seq a b) pc k
  | branch (op : g pc = some (.branch conditionExpr l r)) (yes : Layout g a l k) (no : Layout g b r k) :
    Layout g (.branch conditionExpr a b) pc k
  | loop (op : g pc = some (.branch conditionExpr l k)) (body : Layout g a l pc) : Layout g (.loop conditionExpr a) pc k

theorem layout_executes {cmd : Command n} (source : Executes cmd env out)
    (layout : Layout g cmd pc k) : Steps (step g) (.running pc env) (resume k out) := by
  induction source generalizing pc k with
  | skip => cases layout with | skip h => exact .cons (by simp [step, h]) .refl
  | assign val => cases layout with | assign h => exact .cons (by simp [step, h, val]) .refl
  | assignTrap fault => cases layout with | assign h => exact .cons (by simp [step, h, fault]) .refl
  | seq _ _ ih₁ ih₂ =>
    cases layout with | seq l r => exact (ih₁ l).trans (ih₂ r)
  | seqTrap _ ih => cases layout with | seq l _ => simpa using ih l
  | branchTrue test _ ih =>
    cases layout with | branch h l _ => exact .cons (by simp [step, h, test]) (ih l)
  | branchFalse test _ ih =>
    cases layout with | branch h _ r => exact .cons (by simp [step, h, test]) (ih r)
  | branchTrap fault => cases layout with | branch h _ _ => exact .cons (by simp [step, h, fault]) .refl
  | loopStop test => cases layout with | loop h _ => exact .cons (by simp [step, h, test]) .refl
  | loopStep test _ _ ih₁ ih₂ =>
    cases layout with | loop h body =>
      exact .cons (by simp [step, h, test]) ((ih₁ body).trans (ih₂ (.loop h body)))
  | loopBodyTrap test _ ih =>
    cases layout with | loop h body =>
      have back := ih body
      refine Steps.cons ?_ (show Steps _ _ (Cursor.stopped _) from back)
      simp [step, h, test]
  | loopTestTrap fault => cases layout with | loop h _ => exact .cons (by simp [step, h, fault]) .refl

def span : Command n → Nat
  | .skip | .assign .. => 1
  | .seq a b => span a + span b
  | .branch _ a b => 1 + span a + span b
  | .loop _ body => 1 + span body

def emit : (cmd : Command n) → (base exit : Nat) → List (Op n)
  | .skip, _, k => [.jump k]
  | .assign slot expr, _, k => [.assign slot expr k]
  | .seq a b, base, k =>
    let middle := base + span a
    emit a base middle ++ emit b middle k
  | .branch conditionExpr a b, base, k =>
    let left := base + 1
    let right := left + span a
    .branch conditionExpr left right :: (emit a left k ++ emit b right k)
  | .loop conditionExpr body, base, k =>
    .branch conditionExpr (base + 1) k :: emit body (base + 1) base

theorem emit_length (cmd : Command n) (base k : Nat) : (emit cmd base k).length = span cmd := by
  induction cmd generalizing base k <;> simp [emit, span, *] <;> omega

def Installed (g : Graph n) (base : Nat) (ops : List (Op n)) : Prop :=
  ∀ (i : Nat) (op : Op n), ops[i]? = some op → g (base + i) = some op

private theorem Installed.left {ops tail : List (Op n)} (h : Installed g base (ops ++ tail)) :
    Installed g base ops := by
  intro i op member
  exact h i op (by rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp member).1]; exact member)

private theorem Installed.right {ops tail : List (Op n)} (h : Installed g base (ops ++ tail)) :
    Installed g (base + ops.length) tail := by
  intro i op member
  rw [Nat.add_assoc]
  apply h
  rw [List.getElem?_append_right (by omega), Nat.add_sub_cancel_left]
  exact member

private theorem Installed.head (h : Installed g base (op :: rest)) : g base = some op := by
  simpa using h 0 op rfl

private theorem Installed.tail (h : Installed g base (op :: rest)) : Installed g (base + 1) rest := by
  intro i el member
  simpa [Nat.add_assoc, Nat.add_comm 1 i] using h (i+1) el member

theorem emit_layout (cmd : Command n) {g : Graph n} {base k : Nat}
    (installed : Installed g base (emit cmd base k)) : Layout g cmd base k := by
  induction cmd generalizing base k with
  | skip => exact .skip installed.head
  | assign => exact .assign installed.head
  | seq a b ih₁ ih₂ =>
    apply Layout.seq (ih₁ installed.left)
    exact ih₂ (by simpa only [emit_length] using installed.right)
  | branch _ a b ih₁ ih₂ =>
    apply Layout.branch installed.head (ih₁ installed.tail.left)
    exact ih₂ (by simpa only [emit_length] using installed.tail.right)
  | loop _ body ih => exact .loop installed.head (ih installed.tail)

def code (cmd : Command n) : List (Op n) := emit cmd 0 (span cmd) ++ [.finish]

def compiled (cmd : Command n) : Graph n := fun pc => (code cmd)[pc]?

theorem compiled_layout (cmd : Command n) : Layout (compiled cmd) cmd 0 (span cmd) := by
  apply emit_layout
  intro i op member
  unfold compiled code
  simpa only [Nat.zero_add, List.getElem?_append_left (List.getElem?_eq_some_iff.mp member).1] using member

theorem compiled_exit (cmd : Command n) : compiled cmd (span cmd) = some .finish := by
  simp [compiled, code, emit_length]

/-- Every terminating or trapping source derivation produces precisely its
outcome in the flat executable control graph, through its real entry/exit. -/
theorem compile_correct {cmd : Command n} {env : Env n} {out : Result n} (source : Executes cmd env out) :
    Steps (step (compiled cmd)) (.running 0 env) (.stopped out) := by
  have run := layout_executes source (compiled_layout cmd)
  cases out with
  | trapped => exact run
  | done _ => exact run.trans (.cons (by simp [resume, step, compiled_exit]) .refl)

theorem source_deterministic (first : Executes cmd env left) (second : Executes cmd env right) :
    left = right :=
  Cursor.stopped.inj ((compile_correct first).final_unique (compile_correct second) rfl rfl)


/-- The source treatment of sequencing is structural: it schedules the
right operand after the left without consuming a control transition. Every
assignment, branch decision, and loop test consumes one transition. -/
inductive SourceState (n : Nat) where
  | running (todo : List (Command n)) (env : Env n)
  | stopped (out : Result n)

def advanceHead (cmd : Command n) (rest : List (Command n)) (env : Env n) : SourceState n :=
  match cmd with
  | .skip => .running rest env
  | .assign slot value =>
    match eval env value with
    | .ok v => .running rest (env.set slot.val v slot.isLt)
    | .error fault => .stopped (.trapped fault)
  | .seq a b => advanceHead a (b :: rest) env
  | .branch t a b =>
    match eval env t with
    | .ok yes => .running ((if yes then a else b) :: rest) env
    | .error fault => .stopped (.trapped fault)
  | .loop t a =>
    match eval env t with
    | .ok true => .running (a :: .loop t a :: rest) env
    | .ok false => .running rest env
    | .error fault => .stopped (.trapped fault)

inductive Pending (g : Graph n) (exit : Nat) : List (Command n) → Nat → Prop where
  | nil : Pending g exit [] exit
  | cons (here : Layout g cmd pc next) (tail : Pending g exit rest next) :
    Pending g exit (cmd :: rest) pc

inductive Related (g : Graph n) (exit : Nat) : SourceState n → Cursor n → Prop where
  | running (layout : Pending g exit todo pc) : Related g exit (.running todo env) (.running pc env)
  | stopped : Related g exit (.stopped out) (.stopped out)

theorem head_simulates {cmd : Command n} (here : Layout g cmd pc k)
    (tail : Pending g exit rest k) (env : Env n) :
    ∃ target, step g (.running pc env) = some target ∧ Related g exit (advanceHead cmd rest env) target := by
  induction here generalizing rest with
  | skip op => exact ⟨_, by simp [step, op], .running tail⟩
  | @assign pc slot expr k op =>
    cases result : eval env expr with
    | ok v => exact ⟨.running k (env.set slot.val v slot.isLt), by simp [step, op, result], by simpa [advanceHead, result] using
        (Related.running (env := env.set slot.val v slot.isLt) tail)⟩
    | error e => exact ⟨.stopped (.trapped e), by simp [step, op, result], by simp [advanceHead, result, Related.stopped]⟩
  | seq _ right ih _ => exact ih (.cons right tail)
  | @branch pc t l r a b k op yes no _ _ =>
    cases result : eval env t with
    | error e => exact ⟨.stopped (.trapped e), by simp [step, op, result], by simp [advanceHead, result, Related.stopped]⟩
    | ok v => cases v with
      | true => exact ⟨.running l env, by simp [step, op, result], by simpa [advanceHead, result] using
          (Related.running (env := env) (.cons yes tail))⟩
      | false => exact ⟨.running r env, by simp [step, op, result], by simpa [advanceHead, result] using
          (Related.running (env := env) (.cons no tail))⟩
  | @loop pc t l k a op body _ =>
    cases result : eval env t with
    | error e => exact ⟨.stopped (.trapped e), by simp [step, op, result], by simp [advanceHead, result, Related.stopped]⟩
    | ok v => cases v with
      | true => exact ⟨.running l env, by simp [step, op, result], by simpa [advanceHead, result] using
          (Related.running (env := env) (.cons body (.cons (.loop op body) tail)))⟩
      | false => exact ⟨.running k env, by simp [step, op, result], by simpa [advanceHead, result] using
          (Related.running (env := env) tail)⟩

inductive Observation (n : Nat) where
  | timeout
  | invalid
  | stopped (result : Result n)
  deriving Inhabited

def runSource : Nat → SourceState n → Observation n
  | _, .stopped result => .stopped result
  | 0, .running .. => .timeout
  | _+1, .running [] env => .stopped (.done env)
  | fuel+1, .running (cmd :: rest) env => runSource fuel (advanceHead cmd rest env)

def runGraph (g : Graph n) : Nat → Cursor n → Observation n
  | _, .stopped result => .stopped result
  | 0, .running .. => .timeout
  | fuel+1, .running pc env =>
    match step g (.running pc env) with
    | none => .invalid
    | some next => runGraph g fuel next

theorem related_runs (fuel : Nat) (finished : g exit = some .finish) (related : Related g exit src dst) :
    runGraph g fuel dst = runSource fuel src := by
  induction fuel generalizing src dst with
  | zero => cases related <;> rfl
  | succ fuel ih =>
    cases related with
    | stopped => rfl
    | @running todo pc env pending =>
      cases pending with
      | nil => simp [runGraph, runSource, step, finished]
      | cons here tail =>
        obtain ⟨next, tookStep, rel⟩ := head_simulates here tail env
        simp only [runGraph, runSource, tookStep]
        exact ih rel

/-- Equality for every finite observation includes arbitrary loop bounds,
traps in conditions, and programs that never terminate. -/
theorem compile_all_fuel (cmd : Command n) (env : Env n) (fuel : Nat) :
    runGraph (compiled cmd) fuel (.running 0 env) = runSource fuel (.running [cmd] env) :=
  related_runs fuel (compiled_exit cmd) (.running (.cons (compiled_layout cmd) .nil))

theorem compile_diverges_iff (cmd : Command n) (env : Env n) :
    (∀ fuel, runGraph (compiled cmd) fuel (.running 0 env) = .timeout) ↔
      (∀ fuel, runSource fuel (.running [cmd] env) = .timeout) := by
  simp only [compile_all_fuel]

end Dewdrop.StructuredControl
