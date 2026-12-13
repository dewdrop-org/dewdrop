import Dewdrop.TapeSpecial

/-! Relocation by `compact_cached_tape` in `self_host/40_driver/module.dew`. A
certificate partitions the original body into individual rows and long
runs of unreferenced, zero-payload tombstones. Word zero of the tape is
the start of its separate seven-word header. -/
namespace Dewdrop.TapeCompaction

open TapeSpecial (Row emptyRow)

inductive Piece where
  | keep (row : Row)
  | gap (extra : Nat)
  deriving Repr, DecidableEq

def Piece.source : Piece → List Row
  | .keep row => [row]
  | .gap n => List.replicate (n + 5) (emptyRow 27)

def Piece.out : Piece → Row
  | .keep row => row
  | .gap _ => emptyRow 59

abbrev Plan := List Piece

def original (p : Plan) : List Row := p.flatMap Piece.source

/-- Maps a body-relative row ordinal, including the one-past-end ordinal. -/
def dest : Plan → Nat → Nat
  | [], i => i
  | part :: rest, i =>
    if i < part.source.length then 0 else dest rest (i - part.source.length) + 1

/-- An index into a singleton piece, including an explicitly pinned tombstone. -/
def kept : Plan → Nat → Bool
  | [], _ => false
  | part :: rest, i =>
    if i < part.source.length then match part with | .keep _ => true | .gap _ => false
    else kept rest (i - part.source.length)

theorem dest_le (p : Plan) (i : Nat) : dest p i ≤ i := by
  induction p generalizing i with
  | nil => exact Nat.le_refl _
  | cons part rest ih =>
    simp only [dest]; split
    · omega
    · have := ih (i - part.source.length)
      cases part <;> simp [Piece.source] at * <;> omega

private theorem original_cons (part : Piece) (rest : Plan) :
    original (part :: rest) = part.source ++ original rest := rfl

theorem dest_end (p : Plan) : dest p (original p).length = p.length := by
  induction p with
  | nil => rfl
  | cons part rest ih =>
    have large : ¬part.source.length + (original rest).length < part.source.length := by omega
    simp [original_cons, dest, large, ih]

/-- If an old row survived, its relocated index fetches exactly that row
before link rewriting. This holds for both forward and backward links. -/
theorem retained_fetch {p : Plan} {i : Nat} {r : Row} (h : kept p i = true)
    (read : (original p)[i]? = some r) :
    (p.map Piece.out)[dest p i]? = some r := by
  induction p generalizing i with
  | nil => simp [kept] at h
  | cons part rest ih =>
    by_cases inside : i < part.source.length
    · cases part with
      | gap => simp [kept, inside] at h
      | keep row =>
        have : i = 0 := by simpa [Piece.source] using inside
        subst i
        simpa [original, dest, Piece.source, Piece.out] using read
    · have tail := ih (i := i - part.source.length) (by simpa [kept, inside] using h)
        (by simpa [original, List.getElem?_append_right (by omega : part.source.length ≤ i)] using read)
      simpa [dest, inside] using tail

theorem kept_bound {p : Plan} {i : Nat} (h : kept p i = true) : i < (original p).length := by
  induction p generalizing i with
  | nil => simp [kept] at h
  | cons part rest ih =>
    simp only [original_cons, List.length_append]
    by_cases inside : i < part.source.length
    · omega
    · have := ih (by simpa [kept, inside] using h); omega

theorem kept_order {p : Plan} {i j : Nat} (hi : kept p i = true) (hj : kept p j = true)
    (before : i < j) : dest p i < dest p j := by
  induction p generalizing i j with
  | nil => simp [kept] at hi
  | cons part rest ih =>
    by_cases early : i < part.source.length
    · by_cases same : j < part.source.length
      · cases part with
        | keep => simp [Piece.source] at early same; omega
        | gap => simp [kept, early] at hi
      · simp [dest, early, same]
    · have late : ¬j < part.source.length := by omega
      have lt := ih (by simpa [kept, early] using hi) (by simpa [kept, late] using hj)
        (show i - part.source.length < j - part.source.length by omega)
      simpa [dest, early, late] using lt

def address (index : Nat) : Nat := (index + 1) * 7

def relocate (p : Plan) (word : Nat) : Nat :=
  if 7 ≤ word ∧ word ≤ address (original p).length ∧ word % 7 = 0 then
    address (dest p (word / 7 - 1))
  else word

theorem relocate_address {p : Plan} {i : Nat} (ok : i ≤ (original p).length) :
    relocate p (address i) = address (dest p i) := by
  simp [relocate, address, Nat.add_mul]; omega

theorem relocate_end (p : Plan) : relocate p (address (original p).length) = address p.length := by
  rw [relocate_address (Nat.le_refl _), dest_end]

theorem relocate_external {p : Plan} {w : Nat}
    (external : w < 7 ∨ address (original p).length < w ∨ w % 7 ≠ 0) : relocate p w = w := by
  unfold relocate
  split <;> omega

private def binary (op : Nat) : Bool :=
  if op < 140 then true
  else if op < 512 then !([140,145,154,159,172,173].contains op || (188 ≤ op && op ≤ 191))
  else if op ≤ 581 then (515 ≤ op && op ≤ 525) || (544 ≤ op && op ≤ 559) || op == 579 || op == 580
  else !((582 ≤ op && op ≤ 594) || (600 ≤ op && op ≤ 612))

def mask (r : Row) : Nat :=
  if r.op == 16 then
    if (3 ≤ r.left && r.left ≤ 6) || r.left == 12 then 112
    else if r.left == 7 || r.left == 8 then 80 else if r.left == 10 then 96 else 64
  else if (582 ≤ r.op && r.op ≤ 594) || (600 ≤ r.op && r.op ≤ 612) then 4
  else if [3,9,10,13,19,20,25,30,31,34,35,40,42,43,48,51,53,54,63,64].contains r.op then 2
  else if [4,28].contains r.op then 4
  else if [5,11,12,14,17,32,33,38,41,47,60].contains r.op then 6
  else if r.op == 22 then 70 else if r.op == 23 || r.op == 36 then 126
  else if r.op == 24 then 38 else if r.op == 26 then 78
  else if 65 ≤ r.op then if binary r.op then 6 else 2 else 0

theorem relocate_le (p : Plan) (word : Nat) : relocate p word ≤ word := by
  unfold relocate; split
  · have := dest_le p (word / 7 - 1); unfold address; omega
  · exact Nat.le_refl _

def fixField (p : Plan) (r : Row) (field w : Nat) : Nat :=
  if (mask r).testBit field then relocate p w else w

theorem fixField_le (p : Plan) (r : Row) (field w : Nat) : fixField p r field w ≤ w := by
  unfold fixField
  split <;> first | exact relocate_le _ _ | exact Nat.le_refl _

def fixRow (p : Plan) (r : Row) : Row :=
  let adjust := fixField p r
  let fifth := if r.op = 4 ∧ 2^31 ≤ r.f5 then 2^31 + relocate p (r.f5 % 2^31) else adjust 5 r.f5
  ⟨r.op, adjust 1 r.left, adjust 2 r.right, adjust 3 r.f3, adjust 4 r.f4, fifth, adjust 6 r.ty⟩

def compact (p : Plan) := p.map (fixRow p ∘ Piece.out)

def fixHeader (p : Plan) (r : Row) : Row :=
  ⟨r.op, relocate p r.left, relocate p r.right, relocate p r.f3,
   relocate p r.f4, relocate p r.f5, r.ty⟩

theorem compact_fetch {p : Plan} {i : Nat} {r : Row} (h : kept p i = true)
    (read : (original p)[i]? = some r) :
    (compact p)[dest p i]? = some (fixRow p r) := by
  simpa [compact, Function.comp_def] using congrArg (Option.map (fixRow p)) (retained_fetch h read)

/-- Relocating a retained operand gives the physical word address of the
same defining row after all of its own links have been rewritten. -/
theorem relocated_definition {p : Plan} {i : Nat} {r : Row} (h : kept p i = true)
    (read : (original p)[i]? = some r) :
    relocate p (address i) = address (dest p i) ∧
    (compact p)[dest p i]? = some (fixRow p r) :=
  ⟨relocate_address (Nat.le_of_lt (kept_bound h)), compact_fetch h read⟩

/-- Row-address demands recorded by the actual pin pass. Call result hints use
the high bit to distinguish an embedded row address. -/
def links (r : Row) : List Nat :=
  let fields := [r.left, r.right, r.f3, r.f4, r.f5, r.ty]
  let masked := fields.zipIdx.filterMap fun (w, i) =>
    if (mask r).testBit (i+1) then some w else none
  if r.op = 4 ∧ 2^31 ≤ r.f5 then r.f5 % 2^31 :: masked else masked

def demands (header : Row) (result : Nat) (p : Plan) : List Nat :=
  [result, header.left, header.right, header.f3, header.f4, header.f5] ++ (original p).flatMap links

def keepsDemand (p : Plan) (w : Nat) : Bool :=
  if 7 ≤ w ∧ w < address (original p).length ∧ w % 7 = 0 then kept p (w / 7 - 1)
  else true

private def blankRun (used : Nat → Bool) (base : Nat) : List Row → Nat
  | [] => 0
  | r :: rs => if r = emptyRow 27 ∧ used base = false then
      blankRun used (base + 1) rs + 1 else 0

private theorem run_source (used : Nat → Bool) (base : Nat) (rows : List Row) :
    List.replicate (blankRun used base rows) (emptyRow 27) ++
      rows.drop (blankRun used base rows) = rows := by
  induction rows generalizing base with
  | nil => rfl
  | cons r rs ih =>
    by_cases good : r = emptyRow 27 ∧ used base = false <;>
      simp [blankRun, good, List.replicate_succ, ih]

private theorem run_unused {used : Nat → Bool} {base i : Nat} {rows : List Row}
    (inside : i < blankRun used base rows) : used (base + i) = false := by
  induction rows generalizing base i with
  | nil => simp [blankRun] at inside
  | cons r rs ih =>
    simp only [blankRun] at inside
    split at inside
    · rename_i good
      cases i with
      | zero => simpa using good.2
      | succ k =>
        simpa [Nat.add_assoc, Nat.add_comm, Nat.add_left_comm] using
          ih (base := base + 1) (i := k) (by omega)
    · omega

/-- Walk the body from left to right. A long unpinned run becomes one
barrier. Fuel counts iterations; one iteration consumes at least one row. -/
def planRows (used : Nat → Bool) : Nat → Nat → List Row → Plan
  | 0, _, rs => rs.map Piece.keep
  | _+1, _, [] => []
  | fuel+1, base, r :: rs =>
    let n := blankRun used base (r :: rs)
    if 5 ≤ n then .gap (n - 5) :: planRows used fuel (base + n) ((r :: rs).drop n)
    else .keep r :: planRows used fuel (base + 1) rs

/-- Pin values on non-tombstones cannot affect a run, even when their
    physical slots differ between two views of the same body. -/
private theorem blankRun_congr_zeroRows {left right : Nat → Bool} {base : Nat} {rows : List Row}
    (same : ∀ i, rows[i]? = some (emptyRow 27) → left (base + i) = right (base + i)) :
    blankRun left base rows = blankRun right base rows := by
  induction rows generalizing base with
  | nil => rfl
  | cons row tail ih =>
    by_cases blank : row = emptyRow 27
    · have headPin : left base = right base := by simpa using same 0 (by simpa using blank)
      have tailRun := ih (base := base + 1) fun i read => by
        simpa only [Nat.add_assoc, Nat.add_comm 1 i] using same (i + 1) (by simpa using read)
      simp only [blankRun, headPin, tailRun]
    · simp [blankRun, blank]

theorem planRows_congr_zeroRows {left right : Nat → Bool} (fuel : Nat) {base : Nat}
    {rows : List Row}
    (same : ∀ i, rows[i]? = some (emptyRow 27) → left (base + i) = right (base + i)) :
    planRows left fuel base rows = planRows right fuel base rows := by
  induction fuel generalizing base rows with
  | zero => rfl
  | succ fuel ih =>
    cases rows with
    | nil => rfl
    | cons row tail =>
      have runEq := blankRun_congr_zeroRows same
      simp only [planRows, runEq]
      split
      · refine congrArg (List.cons _) (ih fun i read => ?_)
        rw [List.getElem?_drop] at read
        simpa only [Nat.add_assoc] using same (_ + i) read
      · refine congrArg (List.cons _) (ih fun i read => ?_)
        simpa only [Nat.add_assoc, Nat.add_comm 1 i] using same (i + 1) (by simpa using read)

theorem planRows_source (used : Nat → Bool) (fuel base : Nat) (rs : List Row) :
    original (planRows used fuel base rs) = rs := by
  induction fuel generalizing base rs with
  | zero => simp [planRows, original, List.flatMap_map, Piece.source]
  | succ f ih =>
    cases rs with
    | nil => rfl
    | cons r rs =>
      simp only [planRows]
      split
      · rename_i big
        simp only [original_cons, Piece.source, Nat.sub_add_cancel big, ih]
        exact run_source _ _ _
      · simp [original_cons, Piece.source, ih]

private theorem keptPlan_keeps {rs : List Row} {i : Nat} (inRange : i < rs.length) :
    kept (rs.map Piece.keep) i = true := by
  induction rs generalizing i with
  | nil => simp at inRange
  | cons r rs ih =>
    cases i with
    | zero => rfl
    | succ i => simpa [kept, Piece.source] using ih (i := i) (by simpa using inRange)

theorem planRows_keeps {used : Nat → Bool} (fuel : Nat) {base i : Nat} {rows : List Row}
    (inRange : i < rows.length) (pin : used (base + i) = true) :
    kept (planRows used fuel base rows) i = true := by
  induction fuel generalizing base i rows with
  | zero => exact keptPlan_keeps inRange
  | succ f ih =>
    cases rows with
    | nil => simp at inRange
    | cons r rs =>
      simp only [planRows]
      split
      · rename_i big
        have outside : ¬i < blankRun used base (r :: rs) := fun h => by
          have := run_unused h; simp [pin] at this
        simp only [kept, Piece.source, List.length_replicate, Nat.sub_add_cancel big,
          outside, ↓reduceIte]
        apply ih (by simp only [List.length_drop]; omega)
        simpa only [show base + blankRun used base (r :: rs) + (i - blankRun used base (r :: rs)) =
          base + i by omega] using pin
      · cases i with
        | zero => rfl
        | succ i =>
          simp only [kept, Piece.source, List.length_singleton, Nat.succ_lt_succ_iff,
            Nat.not_lt_zero, ↓reduceIte, Nat.add_one_sub_one]
          exact ih (by simpa using inRange)
            (by simpa [Nat.add_assoc, Nat.add_comm, Nat.add_left_comm] using pin)

def inputDemands (header : Row) (result : Nat) (rows : List Row) : List Nat :=
  [result, header.left, header.right, header.f3, header.f4, header.f5] ++ rows.flatMap links

def build (header : Row) (result : Nat) (rows : List Row) : Plan :=
  let names := inputDemands header result rows
  planRows (fun i => names.contains (address i)) rows.length 0 rows

theorem build_source (header : Row) (result : Nat) (rows : List Row) :
    original (build header result rows) = rows := planRows_source _ _ _ _

theorem build_keeps_input {header : Row} {result i : Nat} {rows : List Row}
    (inRange : i < rows.length) (pin : address i ∈ inputDemands header result rows) :
    kept (build header result rows) i = true :=
  planRows_keeps _ inRange (by simpa using pin)

theorem build_fetch {header : Row} {result i : Nat} {rows : List Row} {r : Row}
    (read : rows[i]? = some r) (pin : address i ∈ inputDemands header result rows) :
    let p := build header result rows
    relocate p (address i) = address (dest p i) ∧ (compact p)[dest p i]? = some (fixRow p r) := by
  obtain ⟨lt, _⟩ := List.getElem?_eq_some_iff.mp read
  exact relocated_definition (build_keeps_input lt pin) (by rwa [build_source])

/-- Every aligned in-body demand in a checked plan resolves to the relocated
definition, including when the referenced original row was a tombstone. -/
theorem demand_fetch {p : Plan} {header r : Row} {result i : Nat}
    (pins : (demands header result p).all (keepsDemand p) = true)
    (used : address i ∈ demands header result p) (read : (original p)[i]? = some r) :
    relocate p (address i) = address (dest p i) ∧
    (compact p)[dest p i]? = some (fixRow p r) := by
  obtain ⟨lt, _⟩ := List.getElem?_eq_some_iff.mp read
  have keptRow := List.all_eq_true.mp pins _ used
  have inside : 7 ≤ address i ∧ address i < address (original p).length ∧ address i % 7 = 0 := by
    simp [address, Nat.add_mul]; omega
  rw [keepsDemand, ite_eq_left inside] at keptRow
  exact relocated_definition (by simpa [address] using keptRow) read

end Dewdrop.TapeCompaction
