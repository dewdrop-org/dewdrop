import Dewdrop.CallGraph

/-! A finite graph supplies enough fuel for the iterative recursion check.
Each unvisited row reserves one step for leaving and one per outgoing edge.
Entering it transfers this reserve to the explicit DFS stack. -/
namespace Dewdrop.CallGraph

private def seen (s : State) : List Row := s.active.map Frame.row ++ s.cleared

private def reserve (calls : Calls) (visited : List Row) : List Row → Nat
  | [] => 0
  | row :: rest => (if row ∈ visited then 0 else (calls row).length + 1) +
    reserve calls visited rest

private def stackCost : List Frame → Nat
  | [] => 0
  | f :: fs => f.todo.length + 1 + stackCost fs

private def cost (calls : Calls) (vertices : List Row) (s : State) : Nat :=
  s.roots.length + stackCost s.active + reserve calls (seen s) vertices

private theorem reserve_mono (calls : Calls) {a b : List Row}
    (more : ∀ r ∈ a, r ∈ b) (vs : List Row) :
    reserve calls b vs ≤ reserve calls a vs := by
  induction vs with
  | nil => simp [reserve]
  | cons r rs ih =>
    by_cases ha : r ∈ a
    · simp [reserve, ha, more r ha, ih]
    · by_cases hb : r ∈ b <;> simp [reserve, ha, hb] <;> omega

private theorem reserve_congr (calls : Calls) {a b : List Row}
    (same : ∀ r, r ∈ a ↔ r ∈ b) (vs : List Row) :
    reserve calls a vs = reserve calls b vs :=
  Nat.le_antisymm (reserve_mono _ (fun r => (same r).mpr) _) (reserve_mono _ (fun r => (same r).mp) _)

private theorem reserve_spend (calls : Calls) (visited vertices : List Row) {r : Row}
    (fresh : r ∉ visited) (present : r ∈ vertices) :
    reserve calls (r :: visited) vertices + (calls r).length + 1 ≤
      reserve calls visited vertices := by
  induction vertices with
  | nil => simp at present
  | cons v vs ih =>
    by_cases same : r = v
    · subst v
      have monotone := reserve_mono calls (a := visited) (b := r :: visited)
        (fun _ => List.mem_cons_of_mem _) vs
      simp [reserve, fresh]
      omega
    · have rest := ih ((List.mem_cons.mp present).resolve_left same)
      by_cases old : v ∈ visited <;> simp [reserve, old, Ne.symm same] <;> omega

/-- The support list need only include rows with outgoing edges. Its order,
duplicates, and extra rows cannot invalidate the bound. -/
def Supports (calls : Calls) (vertices : List Row) : Prop :=
  ∀ r, calls r ≠ [] → r ∈ vertices

private theorem advances_decrease {calls : Calls} {vertices : List Row} (support : Supports calls vertices)
    {s next : State} (progress : advance calls s = .next next) :
    cost calls vertices next < cost calls vertices s := by
  rcases s with ⟨roots, cleared, active⟩
  cases active with
  | nil =>
    cases roots with
    | nil => simp [advance] at progress
    | cons r rs =>
      by_cases skip : r ∈ cleared ∨ calls r = []
      · have eq : (⟨rs, cleared, []⟩ : State) = next := by
          simpa [advance, State.headState, Bool.or_eq_true, skip] using progress
        subst next
        simp [cost, seen, stackCost]
      · have fresh : r ∉ cleared := fun h => skip (.inl h)
        have nonempty : calls r ≠ [] := fun h => skip (.inr h)
        have eq : (⟨rs, cleared, [⟨r, calls r⟩]⟩ : State) = next := by
          simpa [advance, State.headState, fresh, nonempty] using progress
        subst next
        have saved := reserve_spend calls cleared vertices fresh (support r nonempty)
        simp [cost, seen, stackCost]
        omega
  | cons frame fs =>
    rcases frame with ⟨r, todo⟩
    cases todo with
    | nil =>
      have eq : (⟨roots, r :: cleared, fs⟩ : State) = next := by simpa [advance] using progress
      subst next
      have perm := reserve_congr calls (a := fs.map Frame.row ++ r :: cleared)
        (b := r :: (fs.map Frame.row ++ cleared)) (by intro x; simp [or_left_comm]) vertices
      simp [cost, stackCost, seen, perm]
    | cons t ts =>
      let visited := r :: (fs.map Frame.row ++ cleared)
      have activeTest :
          (((⟨r, t :: ts⟩ : Frame) :: fs).any (fun f => f.row == t) = true) ↔
            t = r ∨ t ∈ fs.map Frame.row := by
        simp only [List.any_eq_true, beq_iff_eq, List.mem_map]
        constructor
        · rintro ⟨f, member, eq⟩
          rcases List.mem_cons.mp member with rfl | tail
          · exact Or.inl eq.symm
          · exact Or.inr ⟨_, tail, eq⟩
        · rintro (rfl | ⟨f, member, eq⟩)
          · exact ⟨_, List.mem_cons_self, rfl⟩
          · exact ⟨_, List.mem_cons_of_mem _ member, eq⟩
      by_cases live : t = r ∨ t ∈ fs.map Frame.row
      · have test : ((⟨r, t :: ts⟩ : Frame) :: fs).any (fun f => f.row == t) = true := by
          exact activeTest.mpr live
        simp [advance, State.headState, test] at progress
      · have test : ((⟨r, t :: ts⟩ : Frame) :: fs).any (fun f => f.row == t) = false := by
          exact Bool.eq_false_iff.mpr (fun h => live (activeTest.mp h))
        by_cases skip : t ∈ cleared ∨ calls t = []
        · have eq : (⟨roots, cleared, ⟨r, ts⟩ :: fs⟩ : State) = next := by
            simpa [advance, State.headState, test, skip] using progress
          subst next
          simp [cost, stackCost, seen]
        · have old : t ∉ cleared := fun h => skip (.inl h)
          have nonempty : calls t ≠ [] := fun h => skip (.inr h)
          have eq : (⟨roots, cleared, ⟨t, calls t⟩ :: ⟨r, ts⟩ :: fs⟩ : State) = next := by
            simpa [advance, State.headState, test, old, nonempty] using progress
          subst next
          have fresh : t ∉ visited := by simpa [visited, List.mem_append, old] using live
          have saved := reserve_spend calls visited vertices fresh (support t nonempty)
          simp [cost, stackCost, seen]
          simp [visited] at saved
          omega

private theorem run_total {calls : Calls} {vertices : List Row} (support : Supports calls vertices)
    (fuel : Nat) (s : State) (enough : cost calls vertices s < fuel) :
    ∃ verdict, run calls fuel s = some verdict := by
  induction fuel generalizing s with
  | zero => omega
  | succ n ih =>
    cases step : advance calls s with
    | accept => exact ⟨.accept, by simp [run, step]⟩
    | reject r => exact ⟨.reject r, by simp [run, step]⟩
    | next next =>
      have decrease := advances_decrease support step
      obtain ⟨v, found⟩ := ih next (by omega)
      exact ⟨v, by simpa [run, step] using found⟩

/-- One root visit, one charge per vertex and per listed edge, and a final
verdict step suffice for every finite graph, including cyclic graphs. -/
def traversalBound (calls : Calls) (vertices roots : List Row) : Nat :=
  roots.length + (vertices.map (fun r => (calls r).length + 1)).sum + 1

theorem traversal_terminates {calls : Calls} {vertices : List Row} (support : Supports calls vertices)
    (roots : List Row) :
    ∃ verdict, run calls (traversalBound calls vertices roots) (initial roots) = some verdict := by
  have full (vs : List Row) :
      reserve calls [] vs = (vs.map (fun r => (calls r).length + 1)).sum := by
    induction vs with
    | nil => rfl
    | cons r rs ih => simp [reserve, ih]
  apply run_total support
  simp [traversalBound, cost, initial, seen, stackCost, full]

/-- Scanning the finite support decides acyclicity. Rejection reports a row
that lies on an actual cycle; no recovery from an exhausted bound is needed. -/
theorem traversal_accept_iff {calls : Calls} {vertices : List Row} (support : Supports calls vertices) :
    run calls (traversalBound calls vertices vertices) (initial vertices) = some .accept ↔
      Acyclic calls := by
  constructor
  · intro accepted
    apply accepted_ordinary_acyclic (pending := calls) (certified := fun _ => False)
      (rank := fun _ => 0) (roots := vertices) (fuel := traversalBound calls vertices vertices)
    · intro _ impossible
      exact impossible.elim
    · exact fun _ _ edge => .inl edge
    · exact fun _ _ edge => edge
    · intro r
      by_cases ends : calls r = []
      · exact .inr ends
      · exact .inl (support r ends)
    · exact accepted
  · intro acyclic
    obtain ⟨verdict, result⟩ := traversal_terminates support vertices
    cases verdict with
    | accept => exact result
    | reject r => exact False.elim (acyclic r (run_rejects_cycle (initial_valid calls vertices) result))

theorem traversal_rejects_iff_cycle {calls : Calls} {vertices : List Row} (support : Supports calls vertices) :
    (∃ r, run calls (traversalBound calls vertices vertices) (initial vertices) = some (.reject r)) ↔
      ∃ r, CycleAt calls r := by
  constructor
  · rintro ⟨r, rejected⟩
    exact ⟨r, run_rejects_cycle (initial_valid calls vertices) rejected⟩
  · rintro ⟨r, cycle⟩
    obtain ⟨verdict, result⟩ := traversal_terminates support vertices
    cases verdict with
    | accept => exact False.elim (traversal_accept_iff support |>.mp result r cycle)
    | reject culprit => exact ⟨culprit, result⟩

end Dewdrop.CallGraph
