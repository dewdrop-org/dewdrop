import Dewdrop.ScopeFacts

/-! The forward overwrite search in `self_host/10_frontend/records.dew`. A row address is a
word offset in a seven-word tape. We track one ordinary, in-bounds word of an
unescaped, nonrecursive object. Allocation has already initialized its full
word count. A direct store to this word succeeds and its row has no SSA users.

The state projection separates that word from all other state. An independent
instruction may update that other state or trap, and an opaque continuation
can observe both components. For a concrete execution this projection
requires distinct owners to denote disjoint storage, complete operand masks,
and ordinary scalar conditions and store operands. These are lowering and
runtime obligations. The model does not move evaluation of a store operand. -/
namespace Dewdrop.RecordOverwrite

open ScopeFacts (Tape word)

inductive Instruction where
  | overwrite
  | nop
  | independent (next : Nat)
  | branch (yes no : Nat)
  | stop
  deriving DecidableEq

abbrev Code := Nat → Instruction

/-- Move-list fuel is conservative. Malformed cyclic lists or truncated
rows cannot supply a certificate. A zero head is the end marker. -/
def safeMoves (t : Tape) (owner : Nat) : Nat → Nat → Bool
  | fuel, row => if row = 0 then true else match fuel with
    | 0 => false
    | n + 1 => row % 7 == 0 && row + 6 < t.size && word t (row+1) != owner &&
        safeMoves t owner n (word t (row+2))

/-- The operand bits of `cached_link_mask` used by this pass. Its
`binary_instruction` fallback is reached only at opcodes 65 or greater. -/
def cachedMask (op : Nat) : Nat :=
  if (582 ≤ op && op ≤ 594) || (600 ≤ op && op ≤ 612) then 4 else
  if [3,9,10,13,19,20,25,30,31,34,35,40,42,43,48,51,53,54,63,64].contains op then 2 else
  if op == 4 || op == 28 then 4 else
  if [5,11,12,14,17,32,33,38,41,47,60].contains op then 6 else
  if op == 22 then 70 else if op == 23 || op == 36 then 126 else
  if op == 24 then 38 else if op == 26 then 78 else
  if op < 65 then 0 else
  let binary := if op < 140 then true else if op < 512 then
    ![140,145,154,159,172,173,188,189,190,191].contains op else if op ≤ 581 then
    (515 ≤ op && op ≤ 525) || (544 ≤ op && op ≤ 559) || op == 579 || op == 580 else true
  if binary then 6 else 2

def usesOwner (t : Tape) (mask : Nat → Nat) (row owner : Nat) : Bool :=
  let op := word t row
  ((mask op &&& 2) != 0 && word t (row+1) == owner) ||
  ((mask op &&& 4) != 0 && word t (row+2) == owner) ||
  (op == 26 && word t (row+6) == owner)

def decode (t : Tape) (mask : Nat → Nat) (owner slot row : Nat) : Instruction := Id.run do
  if row == 0 || row % 7 != 0 || row + 6 ≥ t.size then return .stop
  let op := word t row
  let a := word t (row+1)
  let b := word t (row+2)
  let aux := word t (row+6)
  if [4,14,19,20,25,28].contains op then return .stop
  if op == 22 then
    if b > row && aux > row then return .branch (b+7) (aux+7)
    return .stop
  if op == 23 then
    if b > row && a != owner && safeMoves t owner (t.size / 7) (word t (row+3)) then
      return .independent (b+7)
    return .stop
  if op == 27 then return .nop
  if [37,38,39].contains op || !usesOwner t mask row owner then return .independent (row+7)
  if a != owner then return .stop
  if op == 12 && b != owner then
    return if aux == slot then .overwrite else .independent (row+7)
  if (op == 13 || op == 53) && b != slot then return .independent (row+7)
  return .stop

/-- Six branch levels and a finite instruction budget. The latter suffices
for forward jumps on a well-formed production tape and fails closed otherwise. -/
def check (code : Code) : Nat → Nat → Nat → Bool
  | 0, _, _ | _+1, 0, _ => false
  | fuel+1, depth+1, pc =>
    match code pc with
    | .overwrite => true
    | .stop => false
    | .nop => check code fuel (depth+1) (pc+7)
    | .independent next => check code fuel (depth+1) next
    | .branch yes no => check code fuel depth yes && check code fuel depth no

/-- Interpreter for a projected execution. The opaque continuation can
observe the entire state, including the previous contents of the word. -/
structure Effects (A O : Type) where
  storeValue : Nat → A → UInt32
  advance : Nat → A → Except O A
  choose : Nat → A → Bool
  observe : Nat → Nat → A → UInt32 → O

def run (e : Effects A O) (code : Code) : Nat → Nat → A → UInt32 → Option O
  | 0, _, _, _ => none
  | n+1, pc, rest, cell =>
    match code pc with
    | .overwrite => run e code n (pc+7) rest (e.storeValue pc rest)
    | .nop => run e code n (pc+7) rest cell
    | .independent next =>
      match e.advance pc rest with
      | .error obs => some obs
      | .ok updated => run e code n next updated cell
    | .branch yes no => run e code n (if e.choose pc rest then yes else no) rest cell
    | .stop => some (e.observe n pc rest cell)

theorem checked_independent (code : Code) (e : Effects A O) (work depth pc : Nat)
    (success : check code work depth pc = true) (n : Nat) (rest : A) (v w : UInt32) :
    run e code n pc rest v = run e code n pc rest w := by
  induction work generalizing depth pc n rest with
  | zero => simp [check] at success
  | succ work ih =>
    cases depth with
    | zero => simp [check] at success
    | succ depth =>
      cases n with
      | zero => rfl
      | succ n =>
        cases op : code pc with
        | overwrite => simp [run, op]
        | stop => simp [check, op] at success
        | nop =>
          simp only [check, op] at success
          simpa only [run, op] using ih _ _ success n rest
        | independent next =>
          simp only [check, op] at success
          simp only [run, op]
          cases h : e.advance pc rest with
          | error obs => rfl
          | ok updated => exact ih _ _ success n updated
        | branch yes no =>
          simp only [check, op, Bool.and_eq_true] at success
          cases choice : e.choose pc rest
          · simpa [run, op, choice] using ih _ _ success.2 n rest
          · simpa [run, op, choice] using ih _ _ success.1 n rest

def tombstone (code : Code) (atRow pc : Nat) : Instruction :=
  if pc = atRow then .nop else code pc

/-- All starting PCs and observation budgets, including programs that
revisit this store. Each visit stutters for exactly one tape row. -/
theorem tombstone_preserves (code : Code) (e : Effects A O) (row : Nat)
    (store : code row = .overwrite) (checked : check code work depth (row+7) = true)
    (budget pc : Nat) (rest : A) (cell : UInt32) :
    run e (tombstone code row) budget pc rest cell = run e code budget pc rest cell := by
  induction budget generalizing pc rest cell with
  | zero => rfl
  | succ n ih =>
    by_cases here : pc = row
    · subst pc
      simp only [run, tombstone, store]
      exact (ih _ _ _).trans (checked_independent code e _ _ _ checked _ _ _ _)
    · have same : tombstone code row pc = code pc := ite_eq_right here
      simp only [run, same]
      cases op : code pc with
      | stop => rfl
      | independent next =>
        cases e.advance pc rest with
        | error obs => rfl
        | ok updated => exact ih _ _ _
      | _ => exact ih _ _ _

def eraseIfChecked (code : Code) (work depth row : Nat) : Code :=
  if code row = .overwrite ∧ check code work depth (row+7) then tombstone code row else code

/-- Re-check each row on the current tape. This also covers chains where
the overwrite justifying one removal is itself removed on a later iteration. -/
theorem sweep_preserves (e : Effects A O) (rows : List Nat) (code : Code)
    (work depth budget pc : Nat) (rest : A) (cell : UInt32) :
    run e (rows.foldl (fun c r => eraseIfChecked c work depth r) code) budget pc rest cell =
      run e code budget pc rest cell := by
  induction rows generalizing code with
  | nil => rfl
  | cons row tail ih =>
    rw [List.foldl_cons, ih]
    unfold eraseIfChecked
    split
    · rename_i h
      exact tombstone_preserves code e row h.1 h.2 _ _ _ _
    · rfl

/-- Changing an opcode in one aligned row leaves all linked move payloads intact. -/
private theorem word_other (t : Tape) {row i : Nat} (other : row ≠ i) :
    word (t.setIfInBounds row 27) i = word t i := by
  simp [word, other]

private theorem aux_unchanged (t : Tape) {row pc k : Nat}
    (aligned : row % 7 = 0) (valid : pc % 7 = 0) (low : 0 < k) (high : k < 7) :
    word (t.setIfInBounds row 27) (pc+k) = word t (pc+k) := by
  apply word_other
  omega

private theorem moves_unchanged (t : Tape) {row : Nat} (aligned : row % 7 = 0)
    (owner fuel pc : Nat) :
    safeMoves (t.setIfInBounds row 27) owner fuel pc = safeMoves t owner fuel pc := by
  induction fuel generalizing pc with
  | zero => rfl
  | succ n ih =>
    by_cases zero : pc = 0
    · simp [safeMoves, zero]
    · by_cases valid : pc % 7 = 0
      · simp [safeMoves, zero, valid, aux_unchanged t aligned valid (by decide : 0 < 1) (by decide),
          aux_unchanged t aligned valid (by decide : 0 < 2) (by decide), ih]
      · simp [safeMoves, zero, show (pc % 7 == 0) = false from beq_eq_false_iff_ne.mpr valid]

theorem decode_tombstone (t : Tape) (mask : Nat → Nat) (owner slot row : Nat)
    (valid : ScopeFacts.ValidRow t row) :
    decode (t.setIfInBounds row 27) mask owner slot = tombstone (decode t mask owner slot) row := by
  funext pc
  obtain ⟨positive, aligned, fits⟩ := valid
  by_cases same : pc = row
  · subst pc
    have atOp : word (t.setIfInBounds row 27) row = 27 := by
      rw [word, Array.getElem?_setIfInBounds_self_of_lt (by omega)]
      rfl
    simp [decode, tombstone, atOp, aligned, Nat.ne_of_gt positive, Nat.not_le_of_gt fits]
  · by_cases a : pc % 7 = 0
    · have unchanged := word_other t (Ne.symm same)
      have kept (k : Nat) (lo : 0 < k) (hi : k < 7) := aux_unchanged t aligned a lo hi
      simp [decode, usesOwner, tombstone, same, unchanged, kept 1 (by decide) (by decide),
        kept 2 (by decide) (by decide), kept 3 (by decide) (by decide), kept 6 (by decide) (by decide),
        moves_unchanged t aligned]
    · simp [decode, tombstone, same, a]

/-- This conclusion concerns the same packed array mutation as
`drop_overwritten_stores`: only the candidate opcode is set to 27. -/
theorem packed_store_erasure (t : Tape) (mask : Nat → Nat) (owner slot row : Nat)
    (valid : ScopeFacts.ValidRow t row) (e : Effects A O)
    (store : decode t mask owner slot row = .overwrite)
    (checked : check (decode t mask owner slot) (t.size / 7) 6 (row+7) = true)
    (budget pc : Nat) (rest : A) (cell : UInt32) :
    run e (decode (t.setIfInBounds row 27) mask owner slot) budget pc rest cell =
      run e (decode t mask owner slot) budget pc rest cell := by
  rw [decode_tombstone t mask owner slot row valid]
  exact tombstone_preserves _ _ _ store checked _ _ _ _

def earlierSafe (t : Tape) (owner earlier : Nat) : Bool :=
  let op := word t earlier
  ![4,19,20,21,22,23,25,28].contains op &&
    (!usesOwner t cachedMask earlier owner ||
      (word t (earlier+1) == owner && [12,13,53].contains op &&
        !(op == 12 && word t (earlier+2) == owner)))

/-- A single visit by the ascending production pass. `ValidRow` and
the row budget make out-of-range or malformed snapshots fail closed. -/
def eligible (t : Tape) (row : Nat) : Bool :=
  let owner := word t (row+1)
  let slot := word t (row+6)
  let code := decode t cachedMask owner slot
  decide (0 < row ∧ row % 7 = 0 ∧ row+6 < t.size) &&
    word t row == 12 && word t owner == 8 && word t (owner+1) ≤ 256 &&
    word t (row+2) != owner && owner < row && owner % 7 == 0 &&
    (List.range ((row-owner)/7-1)).all (fun i => earlierSafe t owner (owner+7*(i+1))) &&
    decide (code row = .overwrite) && check code (t.size/7) 6 (row+7)

def visit (t : Tape) (row : Nat) : Tape :=
  if eligible t row then t.setIfInBounds row 27 else t

def packedPass (t : Tape) : Tape :=
  if t.size > 1799 then t else
    (List.range ((t.size-1)/7)).foldl (fun tape i => visit tape ((i+1)*7)) t

theorem eligible_facts {t : Tape} {row : Nat} (ok : eligible t row = true) :
    let code := decode t cachedMask (word t (row+1)) (word t (row+6))
    ScopeFacts.ValidRow t row ∧ code row = .overwrite ∧ check code (t.size/7) 6 (row+7) = true := by
  simp only [eligible, Bool.and_eq_true, decide_eq_true_eq] at ok
  exact ⟨ok.1.1.1.1.1.1.1.1.1, ok.1.2, ok.2⟩

theorem visit_preserves (t : Tape) (row : Nat) (e : Effects A O)
    (budget pc : Nat) (rest : A) (cell : UInt32) :
    let project := fun program => decode program cachedMask (word t (row+1)) (word t (row+6))
    run e (project (visit t row)) budget pc rest cell =
      run e (project t) budget pc rest cell := by
  unfold visit
  split
  · rename_i h
    obtain ⟨valid, store, checked⟩ := eligible_facts h
    exact packed_store_erasure _ _ _ _ _ valid _ store checked _ _ _ _
  · rfl

/-- Lift per-word simulation to the full pass on programs implementing
the state projection for each removed store. The two sides use identical
effects, inputs and continuation budget. -/
theorem packedPass_preserves {A O : Type} (observe : Tape → Option O)
    (realizes : ∀ (t : Tape) (row : Nat), eligible t row = true →
      ∃ (e : Effects A O) (budget pc : Nat) (rest : A) (cell : UInt32),
        ∀ p ∈ [t, visit t row], observe p = run e
          (decode p cachedMask (word t (row+1)) (word t (row+6))) budget pc rest cell)
    (t : Tape) : observe (packedPass t) = observe t := by
  have one (p : Tape) (r : Nat) : observe (visit p r) = observe p := by
    cases h : eligible p r with
    | false => simp [visit, h]
    | true =>
      obtain ⟨e, budget, pc, rest, cell, impl⟩ := realizes p r h
      rw [impl (visit p r) (by simp), impl p (by simp)]
      exact visit_preserves p r e budget pc rest cell
  have many (is : List Nat) (p : Tape) :
      observe (is.foldl (fun tape i => visit tape ((i+1)*7)) p) = observe p := by
    induction is generalizing p with
    | nil => rfl
    | cons i tail ih => exact (ih _).trans (one _ _)
  unfold packedPass
  split
  · rfl
  · exact many _ _

end Dewdrop.RecordOverwrite
