import Std

/-! The local effect test used by `guard_row_is_pure`, together with bounded
    traversal of retained helper bodies. Direct calls are checked by resolving
    their callees. The optimizer's proven-total shortcut uses a separate
    whitelist. Trusted intrinsic identities are outside both body checks. -/
namespace Dewdrop.GuardPurity

structure Row where
  op : Nat
  index : Nat := 0
  service : Nat := 0
  target : Nat := 0
  otherwise : Nat := 0

def nativeEffect (op : Nat) : Bool := decide (600 ≤ op ∧ op ≤ 612)

def readOnlyService (service : Nat) : Bool :=
  [5, 9, 12, 13, 19, 20, 21, 22, 27, 29].contains service

def packedWrite (op : Nat) : Bool := decide ((586 ≤ op ∧ op ≤ 588) ∨ (592 ≤ op ∧ op ≤ 594))

private def forward (origin target : Nat) : Bool := decide (target = 0 ∨ origin < target)

def rowPure (row : Row) : Bool :=
  if nativeEffect row.op then row.op == 608 || row.op == 610
  else if [8, 12, 14, 18, 19, 20, 42, 43, 47, 56].contains row.op || packedWrite row.op then false
  else if row.op == 22 then forward row.index row.target && forward row.index row.otherwise
  else if row.op == 23 then forward row.index row.target
  else if row.op == 28 then readOnlyService row.service else true

def expressionRowPure (row : Row) : Bool := row.op != 25 && rowPure row

/-- The native opcode range contains two value-only address operations.
The indirect call, native memory operations, and fences remain effects. -/
theorem native_row_rejected (row : Row) (range : 600 ≤ row.op ∧ row.op ≤ 612)
    (notStatic : row.op ≠ 608) (notFunction : row.op ≠ 610) : rowPure row = false := by
  simp [rowPure, nativeEffect, range, notStatic, notFunction]

theorem indirect_rejected (row : Row) (indirect : row.op = 609) : expressionRowPure row = false := by
  simp [expressionRowPure, rowPure, nativeEffect, indirect]

theorem read_only_address_allowed (row : Row) (address : row.op = 608 ∨ row.op = 610) :
    expressionRowPure row = true := by
  rcases address with staticAddr | functionAddr <;>
    simp_all [expressionRowPure, rowPure, nativeEffect]

theorem native_scan_threshold_covers (op : Nat) (nativeTarget : Bool)
    (range : nativeEffect op = true) : (if nativeTarget then 146 else 600) ≤ op := by
  have lower := (of_decide_eq_true range).1
  cases nativeTarget <;> simp <;> omega

theorem packed_write_rejected (row : Row) (write : packedWrite row.op = true) : rowPure row = false := by
  have range : (586 ≤ row.op ∧ row.op ≤ 588) ∨ (592 ≤ row.op ∧ row.op ≤ 594) := of_decide_eq_true write
  have notNative : ¬ (600 ≤ row.op ∧ row.op ≤ 612) := by omega
  simp [rowPure, nativeEffect, notNative, write]

theorem backward_edge_rejected (row : Row) (edge : row.op = 23)
    (resolved : row.target ≠ 0) (earlier : row.target ≤ row.index) : rowPure row = false := by
  simp [rowPure, nativeEffect, packedWrite, forward, edge, resolved, Nat.not_lt_of_ge earlier]

structure Body where
  rows : List Row
  callees : List Nat

/-- The retained-body case of the compiler's bounded purity check. A missing
    helper or an exhausted recursion budget cannot establish purity. -/
def check (bodies : List Body) : Nat → Nat → Bool
  | 0, _ => false
  | budget + 1, index =>
    match bodies[index]? with
    | none => false
    | some body => body.rows.all rowPure && body.callees.all (check bodies budget)

inductive Reachable (bodies : List Body) : Nat → Nat → Prop where
  | here (index : Nat) : Reachable bodies index index
  | via {start first last : Nat} {body : Body} (found : bodies[start]? = some body)
      (calls : first ∈ body.callees) (rest : Reachable bodies first last) : Reachable bodies start last

/-- Acceptance checks every retained row in each reachable helper, including
    indirect calls that do not themselves appear in the direct-call graph. -/
theorem check_reaches_body {bodies : List Body} {budget start callee : Nat}
    (accepted : check bodies budget start = true) (reachable : Reachable bodies start callee)
    {body : Body} (found : bodies[callee]? = some body) : body.rows.all rowPure = true := by
  induction reachable generalizing budget with
  | here index =>
    cases budget with
    | zero => simp [check] at accepted
    | succ rest =>
      simp [check, found] at accepted
      exact List.all_eq_true.mpr accepted.1
  | via selected calls _ ih =>
    cases budget with
    | zero => simp [check] at accepted
    | succ rest =>
      simp [check, selected] at accepted
      exact ih (accepted.2 _ calls) found

theorem native_effect_unreachable {bodies : List Body} {budget start callee : Nat}
    (accepted : check bodies budget start = true) (reachable : Reachable bodies start callee)
    {body : Body} (found : bodies[callee]? = some body) (row : Row) (listed : row ∈ body.rows)
    (range : 600 ≤ row.op ∧ row.op ≤ 612) (notStatic : row.op ≠ 608) (notFunction : row.op ≠ 610) : False := by
  have pure := List.all_eq_true.mp (check_reaches_body accepted reachable found) row listed
  rw [native_row_rejected row range notStatic notFunction] at pure
  contradiction

/-- A row as seen by `body_is_total`. For a direct call the first operand
    names a callee whose total-leaf mark must already be present. -/
structure TotalRow where
  encoding : Row
  callee : Nat := 0

/-- The nonzero cases of `integer_tape_operator` in `scalar_tape.dew`.
    The second arithmetic range uses the same cases shifted by 18. -/
def totalIntegerOperator (op : Nat) : Bool :=
  decide ((70 ≤ op ∧ op ≤ 79) ∨ (81 ≤ op ∧ op ≤ 90)) ||
  [106, 107, 108, 113, 114, 115, 116, 117, 118,
   124, 125, 126, 131, 132, 133, 134, 135, 136].contains op

private def totalBaseOpcode (op : Nat) : Bool :=
  decide (op ≤ 3 ∨ op = 5 ∨ (9 ≤ op ∧ op ≤ 11) ∨ (15 ≤ op ∧ op ≤ 17) ∨
    (21 ≤ op ∧ op ≤ 27) ∨ op = 36 ∨ op = 38 ∨ op = 57 ∨ op = 58)

def totalRow (marked : Nat → Bool) (row : TotalRow) : Bool :=
  let op := row.encoding.op
  if op == 22 then decide (row.encoding.index < row.encoding.target ∧
    row.encoding.index < row.encoding.otherwise)
  else if op == 23 then decide (row.encoding.index < row.encoding.target)
  else if op == 4 then marked row.callee
  else totalBaseOpcode op || totalIntegerOperator op

/-- The result and parameter codes are already mapped through `repr_type`.
    The recursive flag is the compiler's `recursive_function` predicate. -/
structure TotalBody where
  kind : Nat
  recursive : Bool
  parameters : List Nat
  result : Nat
  rows : List TotalRow

def scalarLeafType (ty : Nat) : Bool :=
  decide ((1 ≤ ty ∧ ty ≤ 6) ∨ (11 ≤ ty ∧ ty ≤ 15) ∨ ty = 18 ∨ ty = 19)

def bodyIsTotal (marked : Nat → Bool) (body : TotalBody) : Bool :=
  (body.kind == 0 && !body.recursive && scalarLeafType body.result &&
    body.parameters.all scalarLeafType) && body.rows.all (totalRow marked)

theorem total_row_below_native {marked : Nat → Bool} {row : TotalRow}
    (accepted : totalRow marked row = true) : row.encoding.op < 600 := by
  by_cases below : row.encoding.op < 600
  · exact below
  exfalso
  have notBranch : row.encoding.op ≠ 22 := by omega
  have notEdge : row.encoding.op ≠ 23 := by omega
  have notCall : row.encoding.op ≠ 4 := by omega
  simp [totalRow, totalBaseOpcode, totalIntegerOperator, notBranch, notEdge, notCall] at accepted
  omega

/-- A derived total-leaf mark. Every direct call requires an already derived
    mark, so cycles or marks on foreign bodies cannot certify themselves. -/
inductive CertifiedTotal (bodies : Nat → Option TotalBody) : Nat → Prop where
  | intro {entry : Nat} {body : TotalBody} (found : bodies entry = some body)
      (localCheck : bodyIsTotal (fun _ => true) body = true)
      (calls : ∀ row ∈ body.rows, row.encoding.op = 4 → CertifiedTotal bodies row.callee) :
      CertifiedTotal bodies entry

/-- Running the production whitelist with previously established marks
    creates a certificate for the newly checked function. -/
theorem certify_total {bodies : Nat → Option TotalBody} {entry : Nat} {body : TotalBody}
    {marked : Nat → Bool} (found : bodies entry = some body)
    (prior : ∀ callee, marked callee = true → CertifiedTotal bodies callee)
    (accepted : bodyIsTotal marked body = true) : CertifiedTotal bodies entry := by
  have checks := Bool.and_eq_true_iff.mp accepted
  have rowChecks := List.all_eq_true.mp checks.2
  apply CertifiedTotal.intro found
  · apply Bool.and_eq_true_iff.mpr
    refine ⟨checks.1, List.all_eq_true.mpr ?_⟩
    intro row listed
    by_cases direct : row.encoding.op = 4
    · simp [totalRow, direct]
    · simpa [totalRow, direct] using rowChecks row listed
  · intro row listed direct
    apply prior
    simpa [totalRow, direct] using rowChecks row listed

inductive TotalReachable (bodies : Nat → Option TotalBody) : Nat → Nat → Prop where
  | here (entry : Nat) : TotalReachable bodies entry entry
  | via {entry last : Nat} {body : TotalBody} {row : TotalRow}
      (found : bodies entry = some body) (listed : row ∈ body.rows) (direct : row.encoding.op = 4)
      (rest : TotalReachable bodies row.callee last) : TotalReachable bodies entry last

theorem certified_total_reachable {bodies : Nat → Option TotalBody} {entry callee : Nat}
    (certified : CertifiedTotal bodies entry) (reachable : TotalReachable bodies entry callee) :
    CertifiedTotal bodies callee := by
  induction reachable with
  | here => exact certified
  | via found listed direct _ ih =>
    cases certified with
    | intro certifiedBody _ calls =>
      cases Option.some.inj (certifiedBody.symm.trans found)
      exact ih (calls _ listed direct)

/-- No body reached through the proven-total shortcut has a native-range row.
    In particular, a typed indirect call (609) cannot occur anywhere in the
    direct-call closure of an accepted total leaf. -/
theorem total_reachable_below_native {bodies : Nat → Option TotalBody} {entry callee : Nat}
    (certified : CertifiedTotal bodies entry) (reachable : TotalReachable bodies entry callee)
    {body : TotalBody} (found : bodies callee = some body) {row : TotalRow}
    (listed : row ∈ body.rows) : row.encoding.op < 600 := by
  cases certified_total_reachable certified reachable with
  | intro certifiedBody localCheck _ =>
    cases Option.some.inj (certifiedBody.symm.trans found)
    exact total_row_below_native (List.all_eq_true.mp (Bool.and_eq_true_iff.mp localCheck).2 row listed)

theorem total_indirect_unreachable {bodies : Nat → Option TotalBody} {entry callee : Nat}
    (certified : CertifiedTotal bodies entry) (reachable : TotalReachable bodies entry callee)
    {body : TotalBody} (found : bodies callee = some body) {row : TotalRow}
    (listed : row ∈ body.rows) : row.encoding.op ≠ 609 := by
  have below := total_reachable_below_native certified reachable found listed
  omega

end Dewdrop.GuardPurity
