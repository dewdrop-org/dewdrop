import Std

/-!
# Native callable-value provenance

A model of selected seven-word tape rows from `self_host/10_frontend/native_ptr.dew`,
`self_host/10_frontend/records.dew`, and `self_host/10_frontend/control.dew`. The checker tracks the
original declaration row of an address, including the checked entry of a
guarded function. It uses a conservative open result for parameters, foreign
returns, memory loads and unmodeled operations. It does not establish a
whole-program invariant, devirtualize calls, or validate an address from the
native ABI. Actual symbol addresses and correctly decoded niche metadata are
inputs.
-/

namespace Dewdrop.CallableProvenance

abbrev TypeId := Nat
abbrev RowId := Nat
abbrev Declaration := Nat
abbrev Address := UInt64
abbrev Symbols := Declaration → Address

/-- Address provenance of the nonzero word. Zero is represented separately by
the niche test; an indirect call still needs a nonzero address. -/
abbrev Targets := Option (List Declaration)

def Covers (symbols : Symbols) (targets : Targets) (address : Address) : Prop :=
  match targets with
  | none => True
  | some decls => address = 0 ∨ ∃ decl ∈ decls, symbols decl = address

def merge : Targets → Targets → Targets
  | some left, some right => some (left ++ right)
  | _, _ => none

theorem merge_left (covered : Covers symbols left address) :
    Covers symbols (merge left right) address := by
  cases left <;> cases right <;> simp_all [merge, Covers, List.mem_append]
  rename_i left right
  rcases covered with zero | ⟨decl, member, addressEq⟩
  · exact Or.inl zero
  · exact Or.inr ⟨decl, Or.inl member, addressEq⟩

theorem merge_right (covered : Covers symbols right address) :
    Covers symbols (merge left right) address := by
  cases left <;> cases right <;> simp_all [merge, Covers, List.mem_append]
  rename_i left right
  rcases covered with zero | ⟨decl, member, addressEq⟩
  · exact Or.inl zero
  · exact Or.inr ⟨decl, Or.inr member, addressEq⟩

/-- Edge inputs are covered by their own incoming fact or by any merge
containing it. An unresolved predecessor makes the whole merge open. -/
def joinTargets (incoming : List Targets) : Targets :=
  incoming.foldr merge (some [])

theorem join_covers {incoming : List Targets} {one : Targets}
    (member : one ∈ incoming) (covered : Covers symbols one address) :
    Covers symbols (joinTargets incoming) address := by
  induction incoming with
  | nil => simp at member
  | cons first rest ih =>
    rcases List.mem_cons.mp member with rfl | later
    · exact merge_left covered
    · exact merge_right (ih later)

theorem join_open {incoming : List Targets} (unresolved : none ∈ incoming) :
    joinTargets incoming = none := by
  induction incoming with
  | nil => simp at unresolved
  | cons first rest ih =>
    rcases List.mem_cons.mp unresolved with rfl | later
    · rfl
    · change merge first (joinTargets rest) = none
      rw [ih later]
      cases first <;> rfl

/-- Decoded words of a `[op,a,b,c,d,e,type]` tape row. Offsets are tape word
offsets, rather than row ordinals. -/
structure Row where
  op : Nat
  a : Nat
  b : Nat
  c : Nat
  d : Nat
  e : Nat
  ty : TypeId
  deriving Repr

abbrev Tape := RowId → Option Row

def pointerType (ty : TypeId) : Bool :=
  0x60000000 ≤ ty && ty < 0x80000000

/-- Supplied from the representation check: the exact fnptr payload type of a
zero-niche wrapper. Integer types and other erased types have no entry. -/
abbrev NichePayload := TypeId → Option TypeId

def callableId (payload : NichePayload) (ty : TypeId) : Option TypeId :=
  if pointerType ty then some ty else
    (payload ty).filter pointerType

/-- Opcode 64 is also used for the unsafe USize conversion and generic
rebrands. Only a proved identity of callable descriptors through the niche
representation permits a closed origin to propagate. -/
def preserveCallable (payload : NichePayload) (source dest : TypeId) : Bool :=
  match callableId payload source, callableId payload dest with
  | some sourceId, some destId => sourceId == destId
  | _, _ => false

/-- The fixed incoming value on a primary edge uses words 1 and 6.
An additional edge move (36) uses the same lanes. Association with the
actual incoming edge list remains the CFG checker's obligation. -/
def phiInput (row : Row) (phi : RowId) : Option RowId :=
  if (row.op == 23 || row.op == 36) && row.ty == phi && row.a > 1
  then some row.a else none

def phiInputs (rows : Tape) (phi : RowId) (edges : List RowId) : Option (List RowId) := do
  let destination ← rows phi
  if destination.op != 24 && destination.op != 38 then none
  else edges.mapM fun edge => do
    let move ← rows edge
    phiInput move phi

def phiTargets (rows : Tape) (known : RowId → Targets)
    (phi : RowId) (edges : List RowId) : Targets :=
  (phiInputs rows phi edges).bind fun incoming => joinTargets (incoming.map known)

theorem phi_covers (decoded : phiInputs rows phi edges = some incoming)
    (selected : input ∈ incoming) (covered : Covers symbols (known input) address) :
    Covers symbols (phiTargets rows known phi edges) address := by
  simp only [phiTargets, decoded, Option.bind_some]
  exact join_covers (List.mem_map.mpr ⟨input, selected, rfl⟩) covered

/-- Closed rules for the selected local rows. In particular an unproved
rebrand, even if it has result type `fn(...)`, is an opaque boundary. -/
inductive Producer where
  | address (decl : Declaration)
  | nicheZero
  | copy (input : RowId)
  | opaque
  deriving DecidableEq, Repr

/-- `declType` supplies addressable source definitions (kind 0 or 1) with their
exact interned descriptors, using the original entry for guarded definitions. -/
def producer (rows : Tape) (payload : NichePayload)
    (declType : Declaration → Option TypeId) (row : Row) : Producer :=
  if row.op == 610 && row.b == 0 && pointerType row.ty && declType row.a == some row.ty then
    .address row.a
  else if row.op == 0 && row.a == 0 && row.b == 0 &&
      !pointerType row.ty && (callableId payload row.ty).isSome then
    .nicheZero
  else if row.op == 3 || row.op == 64 then
    match rows row.a with
    | some input => if row.a > 1 && preserveCallable payload input.ty row.ty
        then .copy row.a else .opaque
    | none => .opaque
  else .opaque

def Producer.targets (known : RowId → Targets) : Producer → Targets
  | .address decl => some [decl]
  | .nicheZero => some []
  | .copy input => known input
  | .opaque => none

def Producer.read (symbols : Symbols) (regs : RowId → Address)
    (unresolved : Address) : Producer → Address
  | .address decl => symbols decl
  | .nicheZero => 0
  | .copy input => regs input
  | .opaque => unresolved

theorem producer_covers (p : Producer)
    (inputs : ∀ input, Covers symbols (known input) (regs input)) :
    Covers symbols (p.targets known) (p.read symbols regs unresolved) := by
  cases p
  · simp [Producer.targets, Producer.read, Covers]
  · simp [Producer.targets, Producer.read, Covers]
  · exact inputs _
  · trivial

/-- A formal value, call result, or memory load cannot mint a closed origin in
this local checker, even when the language assigns it a function-pointer type. -/
theorem abi_or_memory_open (origin :
    row.op = 1 ∨ row.op = 4 ∨ row.op = 600 ∨ row.op = 602 ∨ row.op = 609) :
    producer rows payload declType row = .opaque := by
  rcases origin with h | h | h | h | h <;> simp [producer, h]

theorem raw_rebrand_open (op : row.op = 64)
    (source : rows row.a = some input)
    (noCallableIdentity : callableId payload input.ty = none) :
    producer rows payload declType row = .opaque := by
  simp [producer, op, source, preserveCallable, noCallableIdentity]

/-- `609` reads the function pointer from the first `5` (argument link).
The call row's word 1 is its function-pointer descriptor, while word 6 is the
call result type. Arity, argument types and descriptor internment can be
checked independently. -/
def indirectCallee (rows : Tape) (row : Row) : Option RowId :=
  if row.op = 609 ∧ pointerType row.a = true ∧ 1 < row.b then
    match rows row.b with
    | some head =>
      if head.op = 5 ∧ 1 < head.a then
        match rows head.a with
        | some value => if value.ty = row.a then some head.a else none
        | none => none
      else none
    | none => none
  else none

theorem indirectCallee_desc (checked : indirectCallee rows row = some input) :
    row.op = 609 ∧ pointerType row.a = true ∧
      ∃ head value, rows row.b = some head ∧ head.op = 5 ∧
        head.a = input ∧ rows input = some value ∧ value.ty = row.a := by
  unfold indirectCallee at checked
  split at checked
  · rename_i call
    refine ⟨call.1, call.2.1, ?_⟩
    cases hhead : rows row.b with
    | none => simp [hhead] at checked
    | some head =>
      simp only [hhead] at checked
      split at checked
      · rename_i link
        cases hvalue : rows head.a with
        | none => simp [hvalue] at checked
        | some value =>
          simp only [hvalue] at checked
          split at checked
          · rename_i ty
            simp only [Option.some.injEq] at checked
            subst input
            exact ⟨head, value, rfl, link.1, rfl, hvalue, ty⟩
          · simp at checked
      · simp at checked
  · simp at checked

/-- A local finite summary is sound for this call if the runtime word is
nonzero and the checked analysis covers that operand. An open ABI origin
cannot supply the finite-summary premise. -/
theorem closed_indirect_target {known : RowId → Targets} {regs : RowId → Address}
    (checked : indirectCallee rows row = some input)
    (knownInput : known input = some decls)
    (covered : ∀ i, Covers symbols (known i) (regs i)) (nonzero : regs input ≠ 0) :
    row.op = 609 ∧ ∃ decl ∈ decls, symbols decl = regs input := by
  have fact := covered input
  rw [knownInput] at fact
  exact ⟨(indirectCallee_desc checked).1, (show regs input = 0 ∨ _ from fact).resolve_left nonzero⟩

/-- Compose provenance of an actual incoming value with the post-edge phi and
the call that reads it. The edge checker supplies the executed predecessor and
the value copied into the phi; the other possible incoming values contribute
to the conservative finite summary. -/
theorem closed_phi_target {known : RowId → Targets} {regs : RowId → Address}
    (call : indirectCallee rows row = some phi)
    (decoded : phiInputs rows phi edges = some incoming)
    (selected : input ∈ incoming) (transfer : regs phi = regs input)
    (covered : Covers symbols (known input) (regs input))
    (closed : phiTargets rows known phi edges = some decls)
    (nonzero : regs phi ≠ 0) :
    row.op = 609 ∧ ∃ decl ∈ decls, symbols decl = regs phi := by
  have fact := phi_covers decoded selected covered
  rw [closed, ← transfer] at fact
  exact ⟨(indirectCallee_desc call).1, (show regs phi = 0 ∨ _ from fact).resolve_left nonzero⟩

/-- The parser checks the low descriptor flag at the call site. This
permission is independent of whether a target's provenance is open. -/
def permittedCall (flags : Nat) (inUnsafe : Bool) : Bool :=
  flags % 2 == 0 || inUnsafe

theorem safe_descriptor_permits_open_conversion (op : row.op = 64)
    (source : rows row.a = some input)
    (noCallableIdentity : callableId payload input.ty = none) :
    permittedCall 0 false = true ∧ producer rows payload declType row = .opaque :=
  ⟨rfl, raw_rebrand_open op source noCallableIdentity⟩

/-- Type 14 is native USize. The checked metadata has no niche entry for it;
opcode 64 alone cannot justify a closed target. -/
example :
    producer
       (fun _ => some ⟨1, 0, 0, 0, 0, 0, 14⟩) (fun _ => none) (fun _ => none)
       ⟨64, 7, 0, 0, 0, 0, 0x60000000⟩ = .opaque := by decide

/-- A concrete branch diamond preserves two local targets, and the first
argument link identifies their phi as the indirect callee. -/
private def diamond : Tape
  | 7 => some ⟨610, 25, 0, 0, 0, 0, 0x60000000⟩
  | 14 => some ⟨610, 48, 0, 0, 0, 0, 0x60000000⟩
  | 21 => some ⟨23, 7, 49, 0, 0, 0, 42⟩
  | 28 => some ⟨23, 14, 49, 0, 0, 0, 42⟩
  | 42 => some ⟨24, 0, 49, 0, 0, 0, 0x60000000⟩
  | 56 => some ⟨5, 42, 63, 0, 0, 0, 0⟩
  | _ => none

private def diamondKnown (i : RowId) : Targets :=
  (diamond i).bind fun row =>
    (producer diamond (fun _ => none) (fun _ => some 0x60000000) row).targets (fun _ => none)

example :
    phiTargets diamond diamondKnown 42 [21, 28] = some [25, 48] ∧
      indirectCallee diamond ⟨609, 0x60000000, 56, 0, 0, 0, 1⟩ = some 42 := by decide

example :
    indirectCallee diamond ⟨609, 0x60000001, 56, 0, 0, 0, 1⟩ = none ∧
    indirectCallee diamond ⟨609, 0x60000000, 42, 0, 0, 0, 1⟩ = none ∧
    indirectCallee diamond ⟨4, 0x60000000, 56, 0, 0, 0, 1⟩ = none ∧
    phiInputs diamond 42 [21, 14] = none := by decide

/-- The Option wrapper carries exactly the same interned callable
identity. A wrapper of the wrong fnptr descriptor is open. -/
example :
    (producer (fun _ => some ⟨610, 25, 0, 0, 0, 0, 0x60000000⟩)
       (fun ty => if ty = 16400 then some 0x60000000 else none) (fun _ => none)
       ⟨64, 7, 0, 0, 0, 0, 16400⟩).targets (fun _ => some [25]) = some [25] ∧
    (producer (fun _ => some ⟨610, 25, 0, 0, 0, 0, 0x60000000⟩)
       (fun ty => if ty = 16400 then some 0x60000001 else none) (fun _ => none)
       ⟨64, 7, 0, 0, 0, 0, 16400⟩).targets (fun _ => some [25]) = none := by decide

end Dewdrop.CallableProvenance
