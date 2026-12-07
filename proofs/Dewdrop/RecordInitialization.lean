import Dewdrop.RecordSource

/-! Named record initialization at the resolved field boundary. In
`records.dew`, `member_value` lowers each initializer as it is encountered
and records the resulting value row in the declaration's payload slot.
`finish_payload` visits those slots without lowering the expressions again.
The object allocation and per-field storage operations are separate from
this model of initializer effects and choice of stored values. -/
namespace Dewdrop.RecordInitialization

inductive Rejection where
  | missing | excess | duplicate
  deriving DecidableEq, Repr

/-- The scan starts with an empty list of filled slots. Each index is the
result of `declared_field`; at that point unknown names have been rejected.
The closing brace checks the count, and the per-field slot detects duplicates. -/
def validate (seen : List (Fin fields)) : List (Fin fields) → Except Rejection Unit
  | [] => if seen.length = fields then .ok () else .error .missing
  | field :: rest =>
    if seen.length = fields then .error .excess
    else if field ∈ seen then .error .duplicate
    else validate (field :: seen) rest

theorem missing_at_close (seen : List (Fin fields)) (short : seen.length ≠ fields) :
    validate seen [] = .error .missing := by simp [validate, short]

theorem duplicate_at_member (seen : List (Fin fields)) (field : Fin fields)
    (rest : List (Fin fields)) (room : seen.length ≠ fields) (filled : field ∈ seen) :
    validate seen (field :: rest) = .error .duplicate := by simp [validate, room, filled]

private theorem validate_spec (seen pending : List (Fin fields)) (distinct : seen.Nodup) :
    validate seen pending = .ok () ↔
      (seen.reverse ++ pending).Nodup ∧ seen.length + pending.length = fields := by
  induction pending generalizing seen with
  | nil =>
    have reverseDistinct := distinct.perm (List.reverse_perm seen).symm
    simp [validate, reverseDistinct]
  | cons field rest ih =>
    by_cases full : seen.length = fields
    · simp [validate, full]
    · by_cases filled : field ∈ seen
      · have repeated : ¬ (seen.reverse ++ field :: rest).Nodup := by
          intro unique
          have separate := (List.nodup_append.mp unique).2.2
          exact separate field (by simpa using filled) field (List.mem_cons_self ..) rfl
        simp [validate, full, filled, repeated]
      · simp only [validate, full, filled, ↓reduceIte]
        rw [ih (field :: seen) (by simp [filled, distinct])]
        simp only [List.reverse_cons, List.append_assoc, List.singleton_append,
          List.length_cons, and_congr_right_iff]
        intro _
        omega

abbrev Members (fields : Nat) (α : Type) := List (Fin fields × α)

/-- Four words per declaration field and seven words per reserved tape row.
The descriptor selected by name and the declaration-order payload walk use
the same index. This is the offset calculation before machine word truncation. -/
theorem payload_slot (fieldBase tapeBase : Nat) (field : Fin fields) :
    tapeBase + ((fieldBase + 4 * field.val - fieldBase) / 4) * 7 =
      tapeBase + 7 * field.val := by
  omega

private theorem nodup_full_has_field {order : List (Fin fields)} (unique : order.Nodup)
    (full : order.length = fields) (field : Fin fields) : field ∈ order := by
  by_cases found : field ∈ order
  · exact found
  · have all : field :: order ⊆ List.finRange fields := fun index _ => List.mem_finRange index
    have bound := (List.nodup_cons.mpr ⟨found, unique⟩).length_le_of_subset all
    simp [full] at bound
    omega

theorem complete_permutation (members : Members fields α) :
    RecordSource.complete members = true ↔ (members.map Prod.fst).Perm (List.finRange fields) := by
  rw [List.perm_iff_count]
  constructor
  · intro complete field
    rw [RecordSource.complete_exactly_once complete, (List.nodup_finRange fields).count_of_mem
      (List.mem_finRange field)]
  · intro counts
    apply List.all_eq_true.mpr
    intro field _
    exact beq_iff_eq.mpr ((counts field).trans ((List.nodup_finRange fields).count_of_mem
      (List.mem_finRange field)))

/-- Starting from empty payload slots, the production scan accepts exactly
the complete permutations already admitted by the typed source model. -/
theorem validate_complete (members : Members fields α) :
    validate [] (members.map Prod.fst) = .ok () ↔ RecordSource.complete members = true := by
  rw [validate_spec [] _ (by simp)]
  simp only [List.reverse_nil, List.nil_append, List.length_nil, Nat.zero_add]
  constructor
  · rintro ⟨unique, full⟩
    apply List.all_eq_true.mpr
    intro field _
    exact beq_iff_eq.mpr (unique.count_of_mem (nodup_full_has_field unique full field))
  · intro complete
    have perm := (complete_permutation members).mp complete
    exact ⟨perm.nodup_iff.mpr (List.nodup_finRange fields), by simpa using perm.length_eq⟩

/-- One initializer can make observations, mutate the abstract state, and
return a value or a trap. Observations and committed effects survive a trap. -/
structure Effect (State Event Error Value : Type) where
  state : State
  events : List Event
  result : Except Error Value

/-- Entered records the initializer calls independently of their own visible
effects, so even a pure call can be counted and ordered. -/
structure Execution (fields : Nat) (State Event Error Value : Type) where
  state : State
  entered : List (Fin fields)
  events : List Event
  result : Except Error Value

variable {fields : Nat} {σ event error expr α β : Type}

def Execution.map (f : α → β) (run : Execution fields σ event error α) :
    Execution fields σ event error β :=
  ⟨run.state, run.entered, run.events, run.result.map f⟩

def Execution.bind (run : Execution fields σ event error α)
    (next : σ → α → Execution fields σ event error β) :
    Execution fields σ event error β :=
  match run.result with
  | .error reason => ⟨run.state, run.entered, run.events, .error reason⟩
  | .ok value =>
    let following := next run.state value
    ⟨following.state, run.entered ++ following.entered, run.events ++ following.events,
      following.result⟩

def Execution.pure (state : σ) (value : α) : Execution fields σ event error α :=
  ⟨state, [], [], .ok value⟩

def enter (field : Fin fields) (effect : Effect σ event error α) :
    Execution fields σ event error α :=
  ⟨effect.state, [field], effect.events, effect.result⟩

abbrev Evaluator (Expr State Event Error Value : Type) := Expr → State → Effect State Event Error Value

/-- Source semantics collects the completed values in textual order. -/
def evaluateAll (evaluate : Evaluator expr σ event error α) :
    Members fields expr → σ → Execution fields σ event error (Members fields α)
  | [], state => Execution.pure state []
  | (field, initializer) :: rest, state =>
    (enter field (evaluate initializer state)).bind fun next value =>
      (evaluateAll evaluate rest next).map ((field, value) :: ·)

abbrev Slots (fields : Nat) (α : Type) := Fin fields → Option α

def writeSlot (slots : Slots fields α) (field : Fin fields) (value : α) : Slots fields α :=
  fun index => if index = field then some value else slots index

/-- The tape payload records the produced value in its declaration slot
as soon as that initializer has completed. -/
def collect (evaluate : Evaluator expr σ event error α) :
    Members fields expr → Slots fields α → σ → Execution fields σ event error (Slots fields α)
  | [], slots, state => Execution.pure state slots
  | (field, initializer) :: rest, slots, state =>
    (enter field (evaluate initializer state)).bind fun next value =>
      collect evaluate rest (writeSlot slots field value) next

def place (slots : Slots fields α) (values : Members fields α) : Slots fields α :=
  values.foldl (fun current (field, value) => writeSlot current field value) slots

/-- Both traversals have identical final state, call attempts, observations and
trap result. On success the tape slots contain the already evaluated values. -/
theorem collect_refines (evaluate : Evaluator expr σ event error α) (members : Members fields expr)
    (slots : Slots fields α) (state : σ) :
    collect evaluate members slots state = (evaluateAll evaluate members state).map (place slots) := by
  induction members generalizing slots state with
  | nil => rfl
  | cons head rest ih =>
    obtain ⟨field, initializer⟩ := head
    cases step : (evaluate initializer state).result with
    | error reason =>
      simp [collect, evaluateAll, enter, Execution.bind, Execution.map, Except.map, step]
    | ok value =>
      cases tail : (evaluateAll evaluate rest (evaluate initializer state).state).result <;>
        simp [collect, evaluateAll, enter, Execution.bind, Execution.map, Except.map, place, step, ih, tail]

/-- The successful result names the exact calls made and the produced value
rows in source order, including initializers that emit no events. -/
theorem evaluated_order (evaluate : Evaluator expr σ event error α) (members : Members fields expr)
    (state : σ) (values : Members fields α)
    (completed : (evaluateAll evaluate members state).result = .ok values) :
    (evaluateAll evaluate members state).entered = members.map Prod.fst ∧
      values.map Prod.fst = members.map Prod.fst := by
  induction members generalizing state values with
  | nil => simp [evaluateAll, Execution.pure] at completed; simp [evaluateAll, Execution.pure, ← completed]
  | cons head rest ih =>
    obtain ⟨field, initializer⟩ := head
    cases step : (evaluate initializer state).result with
    | error reason => simp [evaluateAll, enter, Execution.bind, step] at completed
    | ok value =>
      cases tail : (evaluateAll evaluate rest (evaluate initializer state).state).result with
      | error reason =>
        simp [evaluateAll, enter, Execution.bind, Execution.map, Except.map, step, tail] at completed
      | ok remaining =>
        have exactResult := ih _ remaining tail
        simp [evaluateAll, enter, Execution.bind, Execution.map, Except.map, step, tail] at completed
        subst values
        simp [evaluateAll, enter, Execution.bind, Execution.map, step, exactResult]

private theorem place_off (slots : Slots fields α) (values : Members fields α)
    (field : Fin fields) (absent : field ∉ values.map Prod.fst) :
    place slots values field = slots field := by
  induction values generalizing slots with
  | nil => rfl
  | cons head rest ih =>
    obtain ⟨index, value⟩ := head
    simp only [List.map_cons, List.mem_cons, not_or] at absent
    change place (writeSlot slots index value) rest field = slots field
    rw [ih _ absent.2]
    simp [writeSlot, absent.1]

theorem place_member (slots : Slots fields α) (values : Members fields α)
    (unique : (values.map Prod.fst).Nodup) (field : Fin fields) (value : α)
    (present : (field, value) ∈ values) : place slots values field = some value := by
  induction values generalizing slots with
  | nil => simp at present
  | cons head rest ih =>
    obtain ⟨index, prior⟩ := head
    obtain ⟨distinct, uniqueRest⟩ := List.nodup_cons.mp unique
    change place (writeSlot slots index prior) rest field = some value
    rcases List.mem_cons.mp present with same | later
    · obtain ⟨rfl, rfl⟩ := Prod.mk.inj same
      rw [place_off _ _ _ distinct]
      simp [writeSlot]
    · exact ih _ uniqueRest later

def installFields (slots : Slots fields α) : List (Fin fields) → Option (Members fields α)
  | [] => some []
  | field :: rest => do
    let value ← slots field
    let later ← installFields slots rest
    pure ((field, value) :: later)

/-- Field installation has no access to the expression evaluator or the
effect state. The traversal reads slots in declaration order. -/
def finish (slots : Slots fields α) : Option (Members fields α) :=
  installFields slots (List.finRange fields)

private theorem install_total (slots : Slots fields α) (order : List (Fin fields))
    (filled : ∀ field, field ∈ order → ∃ value, slots field = some value) :
    ∃ installed, installFields slots order = some installed ∧
      installed.map Prod.fst = order ∧
      ∀ field value, (field, value) ∈ installed ↔ field ∈ order ∧ slots field = some value := by
  induction order with
  | nil => exact ⟨[], rfl, rfl, by simp⟩
  | cons field rest ih =>
    obtain ⟨value, atHead⟩ := filled field (by simp)
    obtain ⟨later, atRest, orderRest, memberRest⟩ := ih (fun index mem => filled index (by simp [mem]))
    refine ⟨(field, value) :: later, by simp [installFields, atHead, atRest], by simp [orderRest], ?_⟩
    intro index actual
    simp only [List.mem_cons, Prod.mk.injEq, memberRest]
    by_cases same : index = field
    · subst index
      simp [atHead, eq_comm]
    · simp [same]

/-- Every produced value has a unique destination, and the destination order
is independent of the successful source permutation. -/
theorem finish_complete (values : Members fields α) (complete : RecordSource.complete values = true) :
    ∃ installed, finish (place (fun _ => none) values) = some installed ∧
      installed.map Prod.fst = List.finRange fields ∧
      values.Perm installed := by
  have perm := (complete_permutation values).mp complete
  have unique := perm.nodup_iff.mpr (List.nodup_finRange fields)
  have filled : ∀ field, ∃ value, place (fun _ => none) values field = some value := by
    intro field
    obtain ⟨item, present, same⟩ := List.mem_map.mp (perm.mem_iff.mpr (List.mem_finRange field))
    obtain ⟨index, value⟩ := item
    change index = field at same
    subst index
    exact ⟨value, place_member _ _ unique _ _ present⟩
  obtain ⟨installed, built, inOrder, item⟩ :=
    install_total _ (List.finRange fields) (fun field _ => filled field)
  refine ⟨installed, built, inOrder, ?_⟩
  have outUnique : (installed.map Prod.fst).Nodup := inOrder ▸ List.nodup_finRange fields
  have nodupValues : values.Nodup :=
    (List.pairwise_map.mp unique).imp (fun different equal => different (congrArg Prod.fst equal))
  have nodupInstalled : installed.Nodup :=
    (List.pairwise_map.mp outUnique).imp (fun different equal => different (congrArg Prod.fst equal))
  apply (List.perm_ext_iff_of_nodup nodupValues nodupInstalled).mpr
  intro entry
  obtain ⟨field, value⟩ := entry
  constructor
  · intro present
    exact (item field value).mpr ⟨List.mem_finRange field, place_member _ _ unique _ _ present⟩
  · intro present
    obtain ⟨⟨index, prior⟩, input, key⟩ := List.mem_map.mp (perm.mem_iff.mpr (List.mem_finRange field))
    change index = field at key
    subst index
    have before := place_member (fun _ => none) values unique field prior input
    have after := (item field value).mp present
    rw [before] at after
    cases Option.some.inj after.2
    exact input

def construct (evaluate : Evaluator expr σ event error α) (members : Members fields expr)
    (state : σ) : Except Rejection (Execution fields σ event error (Option (Members fields α))) :=
  (validate [] (members.map Prod.fst)).map fun _ =>
    (collect evaluate members (fun _ => none) state).map finish

theorem rejected_before_execution (evaluate : Evaluator expr σ event error α)
    (members : Members fields expr) (state : σ) (reason : Rejection)
    (invalid : validate [] (members.map Prod.fst) = .error reason) :
    construct evaluate members state = .error reason := by
  simp [construct, invalid, Except.map]

theorem construct_refines (evaluate : Evaluator expr σ event error α)
    (members : Members fields expr) (state : σ) (valid : RecordSource.complete members = true) :
    construct evaluate members state =
      .ok ((evaluateAll evaluate members state).map (fun values => finish (place (fun _ => none) values))) := by
  have checked := (validate_complete members).mpr valid
  cases outcome : (evaluateAll evaluate members state).result <;>
    simp [construct, checked, collect_refines, Execution.map, Except.map, outcome]

/-- Once a complete source permutation has evaluated successfully, the
installation order is canonical and the fields carry the same captured values. -/
theorem construct_success (evaluate : Evaluator expr σ event error α)
    (members : Members fields expr) (state : σ) (valid : RecordSource.complete members = true)
    (values : Members fields α) (done : (evaluateAll evaluate members state).result = .ok values) :
    ∃ installed, installed.map Prod.fst = List.finRange fields ∧ values.Perm installed ∧
      construct evaluate members state =
        .ok ⟨(evaluateAll evaluate members state).state, members.map Prod.fst,
          (evaluateAll evaluate members state).events, .ok (some installed)⟩ := by
  have order := evaluated_order evaluate members state values done
  have evaluated : RecordSource.complete values = true := by
    simpa only [RecordSource.complete, order.2] using valid
  obtain ⟨installed, built, declarationOrder, sameValues⟩ := finish_complete values evaluated
  refine ⟨installed, declarationOrder, sameValues, ?_⟩
  rw [construct_refines evaluate members state valid]
  simp [Execution.map, Except.map, order.1, done, built]

theorem evaluate_append (evaluate : Evaluator expr σ event error α)
    (earlierMembers suffix : Members fields expr) (state : σ) :
    evaluateAll evaluate (earlierMembers ++ suffix) state =
      (evaluateAll evaluate earlierMembers state).bind
        (fun next earlier => (evaluateAll evaluate suffix next).map (earlier ++ ·)) := by
  induction earlierMembers generalizing state with
  | nil =>
    simp only [List.nil_append, evaluateAll, Execution.pure, Execution.bind]
    cases evaluateAll evaluate suffix state with
    | mk after entered events result =>
      cases result <;> rfl
  | cons head rest ih =>
    obtain ⟨field, initializer⟩ := head
    cases step : (evaluate initializer state).result with
    | error reason =>
      simp [evaluateAll, enter, Execution.bind, step]
    | ok value =>
      cases earlier : (evaluateAll evaluate rest (evaluate initializer state).state).result with
      | error reason =>
        simp [evaluateAll, enter, Execution.bind, Execution.map, Except.map, step, ih, earlier,
          List.cons_append]
      | ok captured =>
        cases later : (evaluateAll evaluate suffix
          (evaluateAll evaluate rest (evaluate initializer state).state).state).result <;>
          simp [evaluateAll, enter, Execution.bind, Execution.map, Except.map, step, ih, earlier,
            later, List.cons_append]

/-- A trap keeps the completed prefix's effects and the trapping expression's
effects. The evaluation has neither a suffix call nor a field installation. -/
theorem construct_trap (evaluate : Evaluator expr σ event error α)
    (earlierMembers suffix : Members fields expr) (trapping : Fin fields × expr) (state : σ)
    (valid : RecordSource.complete (earlierMembers ++ trapping :: suffix) = true)
    (values : Members fields α) (prefixOK : (evaluateAll evaluate earlierMembers state).result = .ok values)
    (reason : error)
    (traps : (evaluate trapping.2 (evaluateAll evaluate earlierMembers state).state).result = .error reason) :
    let before := evaluateAll evaluate earlierMembers state
    let failed := evaluate trapping.2 before.state
    construct evaluate (earlierMembers ++ trapping :: suffix) state =
      .ok ⟨failed.state, earlierMembers.map Prod.fst ++ [trapping.1], before.events ++ failed.events,
        .error reason⟩ := by
  have prior := (evaluated_order evaluate earlierMembers state values prefixOK).1
  obtain ⟨field, initializer⟩ := trapping
  simp [construct_refines evaluate _ state valid, evaluate_append, evaluateAll, Execution.map,
    Execution.bind, Except.map, enter, prefixOK, traps, prior]

end Dewdrop.RecordInitialization
