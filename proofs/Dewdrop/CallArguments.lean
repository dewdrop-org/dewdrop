import Dewdrop.CallSignature
import Dewdrop.NativeCallingConvention

/-!
# Production argument links

The ordinary positional path in scalar_wasm.dew invocation appends one
OP_ARG_LINK row per operand. The next field is word 2 and the value is
word 1. It patches the previous tail after each successful expression.
The ordinary lower_call branch publishes opcode 4, the callee declaration
and the head at word 2. Native scan, stack-store and register passes all
advance through that same next field. ir_dump_call_args does so as well.

Expression compilation supplies the operand row and a fresh aligned row
for its link. Those links can have unrelated rows between them. Source
typechecking, specialization and the choice to keep a direct call have
separate contracts. The scalar ABI bridge assumes no hidden result
argument, omission or alternate foreign calling convention. The reverse
physical writer models the tail-first OP_ARG_LINK construction used by
runtime_two/runtime_three and native-effect operand builders.
-/

namespace Dewdrop.CallArguments

structure Row where
  op : Nat
  first : Nat
  next : Nat
  demand : Nat := 0
  lastUse : Nat := 0
  home : Nat := 0
  type : Nat := 0
  deriving DecidableEq

abbrev Tape := Nat → Row

def argumentRow (value next : Nat) : Row := ⟨5, value, next, 0, 0, 0, 0⟩

def callRow (callee head resultType : Nat) : Row := ⟨4, callee, head, 0, 0, 0, resultType⟩

structure Item where
  link : Nat
  value : Nat
  deriving DecidableEq

def Item.Valid (item : Item) : Prop :=
  7 ≤ item.value ∧ item.value % 7 = 0 ∧ item.value < item.link ∧ item.link % 7 = 0

theorem Item.rows_fit {item : Item} {call : Nat} (valid : item.Valid)
    (prior : item.link < call) (aligned : call % 7 = 0) :
    item.value + 6 < item.link ∧ item.link + 6 < call := by
  unfold Item.Valid at valid
  omega

theorem offsetWord_exact {row field : Nat} (within : row + field < 2^32) :
    (BitVec.ofNat 32 row + BitVec.ofNat 32 field).toNat = row + field := by
  rw [BitVec.toNat_add, BitVec.toNat_ofNat, BitVec.toNat_ofNat,
    Nat.mod_eq_of_lt (by omega : row < 2^32), Nat.mod_eq_of_lt (by omega : field < 2^32),
    Nat.mod_eq_of_lt within]

def headLink : List Item → Nat
  | [] => 0
  | item :: _ => item.link

def lastLink : List Item → Nat
  | [] => 0
  | [item] => item.link
  | _ :: next :: rest => lastLink (next :: rest)

private theorem lastLink_mem (item : Item) (rest : List Item) :
    ∃ last, last ∈ item :: rest ∧ last.link = lastLink (item :: rest) := by
  induction rest generalizing item with
  | nil => exact ⟨item, by simp, rfl⟩
  | cons next rest ih =>
    obtain ⟨last, contained, exactLink⟩ := ih next
    exact ⟨last, List.mem_cons_of_mem item contained, exactLink⟩

def setRow (tape : Tape) (offset : Nat) (row : Row) : Tape :=
  fun atRow => if atRow = offset then row else tape atRow

/-- Projection of the two actual writes after the compiler has allocated
the operand's new link row. The first item has no preceding tail. -/
def appendLink (tape : Tape) (oldTail : Nat) (item : Item) : Tape :=
  let linked := setRow tape item.link (argumentRow item.value 0)
  if oldTail = 0 then linked
  else setRow linked oldTail { linked oldTail with next := item.link }

def Packed (tape : Tape) : List Item → Prop
  | [] => True
  | item :: rest =>
    tape item.link = argumentRow item.value (headLink rest) ∧ Packed tape rest

theorem appended_packed {tape : Tape} {items : List Item} {new : Item}
    (packed : Packed tape items)
    (positive : ∀ i ∈ items, 0 < i.link)
    (ordered : items.Pairwise (fun a b => a.link < b.link))
    (fresh : ∀ i ∈ items, i.link < new.link) :
    Packed (appendLink tape (lastLink items) new) (items ++ [new]) := by
  induction items with
  | nil => simp [Packed, appendLink, lastLink, headLink, setRow]
  | cons first rest ih =>
    have firstBeforeNew := fresh first (by simp)
    have different : first.link ≠ new.link := by omega
    cases rest with
    | nil =>
      have nonzero : first.link ≠ 0 := Nat.ne_of_gt (positive first (by simp))
      have old := packed.1
      simp [Packed, appendLink, lastLink, headLink, setRow, nonzero, different, Ne.symm different, old, argumentRow]
    | cons second rest =>
      have initial := List.pairwise_cons.mp ordered
      obtain ⟨last, contained, exactLink⟩ := lastLink_mem second rest
      have firstBeforeLast := initial.1 last contained
      have distinctLast : first.link ≠ lastLink (second :: rest) := by omega
      have lastNonzero : lastLink (second :: rest) ≠ 0 := by
        have p := positive last (List.mem_cons_of_mem first contained)
        omega
      have old : tape first.link = argumentRow first.value second.link := packed.1
      refine ⟨?_, ?_⟩
      · simp [appendLink, lastLink, setRow, different, distinctLast, lastNonzero, headLink, old]
      · exact ih packed.2 (fun i member => positive i (List.mem_cons_of_mem first member))
          initial.2 (fun i member => fresh i (List.mem_cons_of_mem first member))

/-- Successful writer history. The supplied row numbers are the positions
after the preceding expression has allocated its own tape rows. -/
inductive Built : List Item → Tape → Prop where
  | start (tape : Tape) : Built [] tape
  | next {tape : Tape} {items : List Item} (previous : Built items tape) (item : Item)
      (valid : item.Valid) (fresh : ∀ earlier ∈ items, earlier.link < item.link) :
      Built (items ++ [item]) (appendLink tape (lastLink items) item)

theorem Built.packed {items : List Item} {tape : Tape} (built : Built items tape) :
    Packed tape items ∧ items.Pairwise (fun a b => a.link < b.link) ∧
      ∀ i ∈ items, i.Valid := by
  induction built with
  | start => exact ⟨trivial, List.Pairwise.nil, by simp⟩
  | @next tape items _ item valid fresh ih =>
    obtain ⟨packed, order, checked⟩ := ih
    have positive : ∀ (i : Item), i ∈ items → 0 < i.link := by
      intro i member
      have prior := checked i member
      unfold Item.Valid at prior
      omega
    refine ⟨appended_packed packed positive order fresh, ?_, ?_⟩
    · rw [List.pairwise_append]
      refine ⟨order, by simp, ?_⟩
      intro old member new single
      have same := List.mem_singleton.mp single
      subst new
      exact fresh old member
    · intro i member
      rcases List.mem_append.mp member with earlier | current
      · exact checked i earlier
      · have same := List.mem_singleton.mp current
        subst i
        exact valid

/-- A tail-first builder allocates the suffix first and uses its head as
the next field of the newly allocated row. -/
def writeTailFirst (tape : Tape) : List Item → Tape
  | [] => tape
  | item :: rest =>
    setRow (writeTailFirst tape rest) item.link (argumentRow item.value (headLink rest))

theorem Packed.set_other {tape : Tape} {items : List Item} {link : Nat} (packed : Packed tape items)
    (different : ∀ i ∈ items, i.link ≠ link) (written : Row) :
    Packed (setRow tape link written) items := by
  induction items with
  | nil => trivial
  | cons item rest ih =>
    have same : (setRow tape link written) item.link = tape item.link := ite_eq_right
      (different item (by simp))
    refine ⟨same.trans packed.1, ih packed.2 ?_⟩
    exact fun i member => different i (List.mem_cons_of_mem item member)

theorem tail_first_packed (tape : Tape) {items : List Item}
    (descending : items.Pairwise (fun a b => b.link < a.link)) :
    Packed (writeTailFirst tape items) items := by
  induction items with
  | nil => trivial
  | cons item rest ih =>
    have parts := List.pairwise_cons.mp descending
    refine ⟨by simp [writeTailFirst, setRow], ?_⟩
    exact (ih parts.2).set_other (fun i member => Nat.ne_of_lt (parts.1 i member)) _

/-- Fuel bounds the modeled linked loop. The compiler knows by its
producer invariants that valid chains always reach a zero next field. -/
def collect (tape : Tape) : Nat → Nat → Option (List Nat)
  | 0, item => if item = 0 then some [] else none
  | fuel + 1, item =>
    if item = 0 then some []
    else (collect tape fuel (tape item).next).map ((tape item).first :: ·)

theorem collect_packed {tape : Tape} {items : List Item} (packed : Packed tape items)
    (positive : ∀ i ∈ items, 0 < i.link) {fuel : Nat} (enough : items.length ≤ fuel) :
    collect tape fuel (headLink items) = some (items.map Item.value) := by
  induction items generalizing fuel with
  | nil => cases fuel <;> simp [collect, headLink]
  | cons item rest ih =>
    cases fuel with
    | zero => simp at enough
    | succ fuel =>
      have nonzero := Nat.ne_of_gt (positive item (by simp))
      have restPositive : ∀ i ∈ rest, 0 < i.link :=
        fun i member => positive i (List.mem_cons_of_mem item member)
      rw [headLink, collect, ite_eq_right nonzero, packed.1]
      change (collect tape fuel (headLink rest)).map (item.value :: ·) = _
      rw [ih packed.2 restPositive (by simpa using enough)]
      rfl

theorem Built.collect {items : List Item} {tape : Tape} (built : Built items tape)
    {arity : Nat} (arityExact : items.length = arity) :
    collect tape arity (headLink items) = some (items.map Item.value) := by
  have facts := built.packed
  apply collect_packed facts.1 _ (Nat.le_of_eq arityExact)
  intro i member
  have valid := facts.2.2 i member
  unfold Item.Valid at valid
  omega

theorem tail_first_collect (tape : Tape) {items : List Item}
    (descending : items.Pairwise (fun a b => b.link < a.link))
    (positive : ∀ i ∈ items, 0 < i.link) :
    collect (writeTailFirst tape items) items.length (headLink items) =
      some (items.map Item.value) :=
  collect_packed (tail_first_packed tape descending) positive (Nat.le_refl _)

/-- An accepted ordinary non-inlined call writes a fresh opcode-4 row
after its argument rows. That store preserves the entire operand chain. -/
theorem Built.direct_call {items : List Item} {tape : Tape}
    (built : Built items tape) (call callee resultType arity : Nat)
    (arityExact : items.length = arity) (fresh : ∀ i ∈ items, i.link < call) :
    let out := setRow tape call (callRow callee (headLink items) resultType)
    (out call).op = 4 ∧ (out call).first = callee ∧ (out call).type = resultType ∧
      CallArguments.collect out arity (out call).next = some (items.map Item.value) := by
  have facts := built.packed
  have chain := facts.1.set_other (fun i member => Nat.ne_of_lt (fresh i member))
    (callRow callee (headLink items) resultType)
  have positive : ∀ i ∈ items, 0 < i.link := by
    intro i member
    have valid := facts.2.2 i member
    unfold Item.Valid at valid
    omega
  let out := setRow tape call (callRow callee (headLink items) resultType)
  have atCall : out call = callRow callee (headLink items) resultType := ite_eq_left rfl
  change (out call).op = 4 ∧ (out call).first = callee ∧ (out call).type = resultType ∧
    CallArguments.collect out arity (out call).next = some (items.map Item.value)
  rw [atCall]
  exact ⟨rfl, rfl, rfl, collect_packed chain positive (Nat.le_of_eq arityExact)⟩

def Row.field (row : Row) : Nat → Nat
  | 0 => row.op
  | 1 => row.first
  | 2 => row.next
  | 3 => row.demand
  | 4 => row.lastUse
  | 5 => row.home
  | _ => row.type

def wordAt (tape : Tape) (index : Nat) : Nat :=
  (tape (index - index % 7)).field (index % 7)

theorem wordAt_field (tape : Tape) {row field : Nat}
    (aligned : row % 7 = 0) (inRow : field < 7) :
    wordAt tape (row + field) = (tape row).field field := by
  have index : (row + field) % 7 = field := by omega
  rw [wordAt, index]
  congr 2
  omega

def collectWords (readWord : Nat → Nat) : Nat → Nat → Option (List Nat)
  | 0, item => if item = 0 then some [] else none
  | fuel + 1, item =>
    if item = 0 then some []
    else (collectWords readWord fuel (readWord (item + 2))).map (readWord (item + 1) :: ·)

theorem collect_words_packed {tape : Tape} {items : List Item} (packed : Packed tape items)
    (valid : ∀ i ∈ items, i.Valid) {fuel : Nat} (enough : items.length ≤ fuel) :
    collectWords (wordAt tape) fuel (headLink items) = some (items.map Item.value) := by
  induction items generalizing fuel with
  | nil => cases fuel <;> simp [collectWords, headLink]
  | cons item rest ih =>
    cases fuel with
    | zero => simp at enough
    | succ fuel =>
      have ⟨base, _, prior, aligned⟩ := valid item (by simp)
      have nonzero : item.link ≠ 0 := by omega
      rw [headLink, collectWords, ite_eq_right nonzero,
        wordAt_field tape aligned (by decide : 2 < 7),
        wordAt_field tape aligned (by decide : 1 < 7), packed.1]
      change (collectWords (wordAt tape) fuel (headLink rest)).map (item.value :: ·) = _
      rw [ih packed.2 (fun i member => valid i (List.mem_cons_of_mem item member)) (by simpa using enough)]
      rfl

theorem Built.direct_call_words {items : List Item} {tape : Tape}
    (built : Built items tape) {call callee resultType arity : Nat}
    (aligned : call % 7 = 0) (arityExact : items.length = arity)
    (fresh : ∀ i ∈ items, i.link < call) :
    let out := setRow tape call (callRow callee (headLink items) resultType)
    wordAt out (call + 0) = 4 ∧ wordAt out (call + 1) = callee ∧
      wordAt out (call + 6) = resultType ∧
      collectWords (wordAt out) arity (wordAt out (call + 2)) =
        some (items.map Item.value) := by
  let out := setRow tape call (callRow callee (headLink items) resultType)
  have atCall : out call = callRow callee (headLink items) resultType := ite_eq_left rfl
  have facts := built.packed
  have chain := facts.1.set_other (fun i member => Nat.ne_of_lt (fresh i member))
    (callRow callee (headLink items) resultType)
  change wordAt out (call + 0) = 4 ∧ wordAt out (call + 1) = callee ∧
    wordAt out (call + 6) = resultType ∧
    collectWords (wordAt out) arity (wordAt out (call + 2)) = some (items.map Item.value)
  rw [wordAt_field out aligned (by decide : 0 < 7), wordAt_field out aligned (by decide : 1 < 7),
    wordAt_field out aligned (by decide : 6 < 7), wordAt_field out aligned (by decide : 2 < 7), atCall]
  exact ⟨rfl, rfl, rfl, collect_words_packed chain facts.2.2 (Nat.le_of_eq arityExact)⟩

theorem Built.operand_fields_fit {items : List Item} {tape : Tape} (built : Built items tape)
    {i : Item} (member : i ∈ items) {call : Nat} (prior : i.link < call) (aligned : call % 7 = 0)
    (representable : call + 6 < 2^32) :
    (BitVec.ofNat 32 i.link + 1#32).toNat = i.link + 1 ∧
    (BitVec.ofNat 32 i.link + 2#32).toNat = i.link + 2 ∧
    (BitVec.ofNat 32 i.value + 6#32).toNat = i.value + 6 ∧
    (BitVec.ofNat 32 call + 2#32).toNat = call + 2 := by
  have ranges := Item.rows_fit (built.packed.2.2 i member) prior aligned
  exact ⟨offsetWord_exact (by omega), offsetWord_exact (by omega),
    offsetWord_exact (by omega), offsetWord_exact (by omega)⟩

/-- The successful positional checker supplies the typed operand nodes.
The writer records those nodes at their own positions and publishes the
declared result type in the ordinary direct-call row. -/
theorem Built.accepted_call {items : List Item} {tape : Tape} (built : Built items tape)
    {signature : CallSignature.Signature} {tokens : List CallSignature.Token}
    {checked : CallSignature.Call} (accepted : CallSignature.invoke signature tokens = .ok checked)
    (nodes : items.map Item.value = checked.arguments.map (fun argument => argument.node.toNat))
    {call callee : Nat} (aligned : call % 7 = 0) (fresh : ∀ i ∈ items, i.link < call) :
    let out := setRow tape call (callRow callee (headLink items) checked.result.toNat)
    wordAt out (call + 6) = signature.result.toNat ∧
      collectWords (wordAt out) signature.parameters.length (wordAt out (call + 2)) =
        some (checked.arguments.map fun argument => argument.node.toNat) := by
  have validity := CallSignature.invoke_sound signature tokens checked accepted
  have length : items.length = signature.parameters.length := by
    have equal := congrArg List.length nodes
    simpa [validity.2.1] using equal
  have direct := built.direct_call_words (call := call) (callee := callee) (resultType := checked.result.toNat)
    aligned length fresh
  exact ⟨direct.2.2.1.trans (congrArg UInt32.toNat validity.2.2.2.1),
    direct.2.2.2.trans (congrArg some nodes)⟩

open NativeCallingConvention (Target Location TransferState Word registerCount callerLocation
  calleeLocation caller_location_injective caller_callee_location outgoingBytes)

/-- The native implementation has a stack-store pass and then a register
pass. Each pass visits every logical operand ordinal and writes only those
assigned to its kind of location. -/
def placeWhen (target : Target) (arity before : Nat) (argument : Nat → Word)
    (selected : Nat → Bool) (initial : TransferState) : Nat → TransferState
  | 0 => initial
  | count + 1 =>
    let prior := placeWhen target arity before argument selected initial count
    if selected count then NativeCallingConvention.write prior
      (callerLocation target arity before count) (argument count)
    else prior

theorem placeWhen_at (target : Target) (arity before : Nat) (argument : Nat → Word)
    (selected : Nat → Bool) (initial : TransferState) (count ordinal : Nat) :
    placeWhen target arity before argument selected initial count
      (callerLocation target arity before ordinal) =
    if ordinal < count ∧ selected ordinal = true then argument ordinal
    else initial (callerLocation target arity before ordinal) := by
  induction count with
  | zero => simp [placeWhen]
  | succ count ih =>
    by_cases same : count = ordinal
    · subst count
      cases keep : selected ordinal <;> simp [placeWhen, keep, ih, NativeCallingConvention.write]
    · have distinct : callerLocation target arity before ordinal ≠ callerLocation target arity before count :=
        fun equal => same (caller_location_injective target arity before equal).symm
      have prior : ordinal < count + 1 ↔ ordinal < count := by omega
      cases keep : selected count <;> simp [placeWhen, keep, distinct, ih, prior, NativeCallingConvention.write]

def placeScalarArguments (target : Target) (arity before : Nat) (argument : Nat → Word)
    (initial : TransferState) : TransferState :=
  let onStack := placeWhen target arity before argument (fun ordinal => decide (registerCount target ≤ ordinal))
    initial arity
  placeWhen target arity before argument (fun ordinal => decide (ordinal < registerCount target)) onStack arity

theorem native_two_pass_recovers (target : Target) (arity before : Nat) (argument : Nat → Word)
    (initial : TransferState) {ordinal : Nat} (active : ordinal < arity)
    (allocated : outgoingBytes target arity + 16 ≤ before) :
    placeScalarArguments target arity before argument initial
      (calleeLocation target arity before ordinal) = argument ordinal := by
  rw [caller_callee_location target arity before ordinal allocated, placeScalarArguments, placeWhen_at]
  by_cases inRegs : ordinal < registerCount target
  · simp [active, inRegs]
  · have onStack : registerCount target ≤ ordinal := by omega
    simp [active, inRegs, placeWhen_at, onStack]

theorem Built.native_scalar {items : List Item} {tape : Tape} (built : Built items tape)
    {call callee resultType arity before : Nat} (target : Target)
    (aligned : call % 7 = 0) (arityExact : items.length = arity) (supported : arity ≤ 32)
    (fresh : ∀ i ∈ items, i.link < call) (value : Nat → Word) (initial : TransferState)
    (allocated : outgoingBytes target arity + 16 ≤ before) :
    let out := setRow tape call (callRow callee (headLink items) resultType)
    ∃ operands, collectWords (wordAt out) arity (wordAt out (call + 2)) = some operands ∧
      operands = items.map Item.value ∧ operands.length = arity ∧
      outgoingBytes target arity ≤ 208 ∧
      ∀ ordinal, ordinal < arity →
        placeScalarArguments target arity before (fun i => value (operands[i]?.getD 0)) initial
          (calleeLocation target arity before ordinal) = value ((items.map Item.value)[ordinal]?.getD 0) := by
  have direct := built.direct_call_words (call := call) (callee := callee) (resultType := resultType)
    aligned arityExact fresh
  have outgoing := (NativeCallingConvention.outgoing_rounding_fits target arity supported).2
  exact ⟨_, direct.2.2.2, rfl, by simpa using arityExact, outgoing,
    fun _ active => native_two_pass_recovers target arity before _ initial active allocated⟩

end Dewdrop.CallArguments
