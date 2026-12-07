import Dewdrop.CallGraphTermination

/-! Replay the routine roots and packed edge lists captured at the entry
to the production recursion checker. Only reads from the captured module
are used to reconstruct the call relation. -/
namespace Dewdrop.CallGraph

private def extraRoots (words : Array UInt32) : Nat → Row → Option (List Row)
  | 0, next => if next = 0 then some [] else none
  | fuel + 1, next => do
    if next = 0 then return []
    let following ← words[next + 26]?
    return next :: (← extraRoots words fuel following.toNat)

def snapshotRoots (words : Array UInt32) (extraFuel : Nat) : Option (List Row) := do
  let stop := (← words[0]?).toNat
  let info := stop + (← words[1]?).toNat
  guard (2 ≤ stop && stop ≤ words.size && (stop - 2) % 23 == 0 && words.size < 2^32)
  let base := (List.range ((stop - 2) / 23)).map (fun i => 2 + 23 * i)
  let ordinary ← base.filterM fun r => do return (← words[r + 3]?) < 2
  let extra ← words[info + 11]?
  return ordinary ++ (← extraRoots words extraFuel extra.toNat)

private def boundedEdges (words : Array UInt32) : Nat → UInt32 → Option (List Row)
  | 0, head => if head = 0 then some [] else none
  | fuel + 1, head =>
    if head = 0 then some []
    else if head != 1 && head != maximumWord then
      match words[head.toNat]?, words[(head + 1).toNat]? with
      | some target, some next => (boundedEdges words fuel next).map (target.toNat :: ·)
      | _, _ => none
    else none

/-- Every successful bounded decode agrees with the model of the
production two-word linked list for any extension of the captured array. -/
theorem boundedEdges_agree {words : Array UInt32} {extend : Nat → UInt32}
    (agrees : ∀ i w, words[i]? = some w → extend i = w)
    {fuel : Nat} {head : UInt32} {targets : List Row}
    (decoded : boundedEdges words fuel head = some targets) :
    readEdges extend fuel head = some targets := by
  induction fuel generalizing head targets with
  | zero => simpa [boundedEdges, readEdges] using decoded
  | succ n ih =>
    by_cases zero : head = 0
    · simpa [zero, boundedEdges, readEdges] using decoded
    rw [boundedEdges, ite_eq_right zero] at decoded
    by_cases valid : head != 1 && head != maximumWord
    · have notActive : head ≠ 1 := by simpa using (Bool.and_eq_true_iff.mp valid).1
      rw [ite_eq_left valid] at decoded
      cases target : words[head.toNat]? with
      | none => simp only [target, reduceCtorEq] at decoded
      | some t =>
        rw [target] at decoded
        cases next : words[(head + 1).toNat]? with
        | none => simp only [next, reduceCtorEq] at decoded
        | some k =>
          rw [next] at decoded
          cases tail : boundedEdges words n k with
          | none => simp [tail] at decoded
          | some rest =>
            simp [tail] at decoded
            subst targets
            exact readEdges_link zero notActive (agrees _ _ target) (agrees _ _ next) (ih tail)
    · simp only [ite_eq_right valid, reduceCtorEq] at decoded

def tableCalls : List (Row × List Row) → Calls
  | [], _ => []
  | (owner, deps) :: rest, row => if row = owner then deps else tableCalls rest row

theorem table_supports (table : List (Row × List Row)) :
    Supports (tableCalls table) (table.map Prod.fst) := by
  intro row
  induction table with
  | nil => simp [tableCalls]
  | cons item tail ih =>
    obtain ⟨owner, targets⟩ := item
    by_cases same : row = owner
    · simp [same]
    · simpa [tableCalls, same] using ih

def readTable (words : Array UInt32) (fuel : Nat) (vertices : List Row) : Option (List (Row × List Row)) :=
  vertices.mapM fun row => do
    let head ← words[row + 10]?
    return (row, ← boundedEdges words fuel head)

/-- Every outgoing edge of an auxiliary vertex leads to a declaration.
Rows absent from the captured table have no outgoing modeled edges. -/
def signatureEdgesToRoots (table : List (Row × List Row)) (roots : List Row) : Bool :=
  table.all fun (row, targets) => roots.contains row || targets.all roots.contains

private theorem table_targets {table : List (Row × List Row)} {roots : List Row}
    (checked : signatureEdgesToRoots table roots = true) {r t : Row}
    (aux : r ∉ roots) (edge : Edge (tableCalls table) r t) : t ∈ roots := by
  induction table with
  | nil => simp [Edge, tableCalls] at edge
  | cons item rest ih =>
    rcases item with ⟨row, targets⟩
    simp only [signatureEdgesToRoots, List.all_cons, Bool.and_eq_true] at checked
    by_cases same : r = row
    · subst row
      have member : t ∈ targets := by simpa [Edge, tableCalls] using edge
      have all : ∀ v ∈ targets, v ∈ roots := by
        simpa [aux, List.all_eq_true] using checked.1
      exact all t member
    · exact ih checked.2 (by simpa [Edge, tableCalls, same] using edge)

/-- Acceptance from the actual declaration roots covers every row of a
table whose auxiliary vertices point only to declarations. -/
theorem checked_table_acyclic {table : List (Row × List Row)} {roots : List Row} {fuel : Nat}
    (layout : signatureEdgesToRoots table roots = true)
    (accepted : run (tableCalls table) fuel (initial roots) = some .accept) :
    Acyclic (tableCalls table) := by
  have decl := run_accepts_accessible_at_roots accepted
  have wellFounded : WellFounded (CallStep (tableCalls table)) := by
    constructor
    intro row
    by_cases root : row ∈ roots
    · exact decl row root
    · exact Acc.intro row fun child edge => decl child (table_targets layout root edge)
  exact fun row => accessible_no_cycle (wellFounded.apply row)

end Dewdrop.CallGraph
