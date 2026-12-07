import Std

/-! The recursion lifecycle in `runtime/checked/lifecycle.dew`. The owner
or task lookup must select a mapped, exclusive context. Its U32 recursion
word is at offset 8. Scratch top, callback depth, and the code lease stay
separate. The model assumes initialized contexts, nonzero live native thread
keys, and thread-local task registrations already resolved by the scheduler.
The raw arithmetic still describes a counter read outside the invariant. -/
namespace Dewdrop.RecursionRuntime

abbrev Word := BitVec 32
abbrev Key := BitVec 64

def recursionOffset : Nat := 8

def callbackOffset : Nat := 12

def maxDepth : Nat := 256

inductive Trap where
  | noContext | exhausted | unmatched | commandLeaked | taskLeaked
  deriving DecidableEq, Repr

def Trap.code : Trap → Nat
  | .noContext => 19
  | .exhausted => 32
  | .unmatched => 33
  | .commandLeaked => 56
  | .taskLeaked => 64

def Trap.diagnostic : Trap → String
  | .noContext => "trap: no active context on this thread\n"
  | .exhausted => "trap: recursion limit exhausted\n"
  | .unmatched => "trap: unmatched recursive frame\n"
  | .commandLeaked => "trap: top-level activation leaked storage\n"
  | .taskLeaked => "trap: task activation leaked storage\n"

/-- Public process exit from the diagnostic path. -/
def Trap.observe (reason : Trap) : Nat × String := (70, reason.diagnostic)

inductive ContextId where
  | owner
  | activation (slot : Nat)
  deriving DecidableEq, Repr

structure TaskLocal where
  ownerLocal : Bool
  active : Option Nat
  deriving DecidableEq, Repr

inductive Access where
  | nativeLinux (owner current : Key)
  | nativeDesktop (owner current : Key)
  | wasm (ownerFlag : Key)
  | nativeTask (current : Key) (registration : Option TaskLocal)
  deriving DecidableEq, Repr

/-- Task registration represents the result of the owner/worker key lookup.
An idle owner can still select the command context. An idle worker cannot. -/
def Access.select : Access → Option ContextId
  | .nativeLinux owner current => if owner = current then some .owner else none
  | .nativeDesktop owner current => if owner ≠ 0#64 ∧ owner = current then some .owner else none
  | .wasm ownerFlag => if ownerFlag = 0#64 then none else some .owner
  | .nativeTask current registration =>
    if current = 0#64 then none else
      registration.bind fun entry =>
        match entry.active with
        | some slot => some (.activation slot)
        | none => if entry.ownerLocal then some .owner else none

theorem owner_modes_agree (owner current : Key) (live : current ≠ 0#64) :
    (Access.nativeLinux owner current).select = (Access.nativeDesktop owner current).select := by
  by_cases same : owner = current
  · subst owner
    simp [Access.select, live]
  · simp [Access.select, same]

theorem task_active (current : Key) (live : current ≠ 0#64) (isOwner : Bool) (slot : Nat) :
    (Access.nativeTask current (some ⟨isOwner, some slot⟩)).select = some (.activation slot) := by
  simp [Access.select, live]

theorem task_idle_worker (current : Key) :
    (Access.nativeTask current (some ⟨false, none⟩)).select = none := by
  by_cases live : current = 0#64 <;> simp [Access.select, live]

theorem task_idle_owner (current : Key) (live : current ≠ 0#64) :
    (Access.nativeTask current (some ⟨true, none⟩)).select = some .owner := by
  simp [Access.select, live]

structure Activation where
  scratchTop : Word
  recursion : Word
  callbacks : Word
  codeAddress : Key
  deriving DecidableEq, Repr

abbrev Store := ContextId → Activation

inductive Hook where
  | enter | leave
  deriving DecidableEq, Repr

/-- The runtime checks exact equality with 256 before entering, and exact
equality with zero before leaving. It returns the word written on success. -/
def updateDepth (hook : Hook) (depth : Word) : Except Trap Word :=
  match hook with
  | .enter => if depth = 256#32 then .error .exhausted else .ok (depth + 1#32)
  | .leave => if depth = 0#32 then .error .unmatched else .ok (depth - 1#32)

inductive Outcome where
  | returned (value : Word) (store : Store)
  | trapped (reason : Trap) (atTrap : Store)

def writeDepth (store : Store) (context : ContextId) (depth : Word) : Store :=
  fun query => if query = context then { store query with recursion := depth } else store query

def runHook (access : Access) (hook : Hook) (store : Store) : Outcome :=
  match access.select with
  | none => .trapped .noContext store
  | some context =>
    match updateDepth hook (store context).recursion with
    | .error reason => .trapped reason store
    | .ok depth => .returned depth (writeDepth store context depth)

theorem no_context_traps_first (access : Access) (hook : Hook) (store : Store)
    (absent : access.select = none) :
    runHook access hook store = .trapped .noContext store := by simp [runHook, absent]

theorem at_limit_traps (access : Access) (store : Store) (context : ContextId)
    (selected : access.select = some context) (full : (store context).recursion = 256#32) :
    runHook access .enter store = .trapped .exhausted store := by
  simp [runHook, selected, updateDepth, full]

theorem unmatched_leave_traps (access : Access) (store : Store) (context : ContextId)
    (selected : access.select = some context) (empty : (store context).recursion = 0#32) :
    runHook access .leave store = .trapped .unmatched store := by
  simp [runHook, selected, updateDepth, empty]

theorem write_frame (store : Store) (context : ContextId) (value : Word) :
    (writeDepth store context value context).recursion = value ∧
    (writeDepth store context value context).scratchTop = (store context).scratchTop ∧
    (writeDepth store context value context).callbacks = (store context).callbacks ∧
    (writeDepth store context value context).codeAddress = (store context).codeAddress ∧
    ∀ other, other ≠ context → writeDepth store context value other = store other := by
  refine ⟨by simp [writeDepth], by simp [writeDepth], by simp [writeDepth], by simp [writeDepth], ?_⟩
  intro other separate
  simp [writeDepth, separate]

def Bounded (store : Store) : Prop := ∀ context, (store context).recursion.toNat ≤ maxDepth

theorem next_depth (depth : Word) (below : depth.toNat < maxDepth) :
    updateDepth .enter depth = .ok (depth + 1#32) ∧
      (depth + 1#32).toNat = depth.toNat + 1 := by
  have notFull : depth ≠ 256#32 := by intro same; subst depth; contradiction
  refine ⟨by simp [updateDepth, notFull], ?_⟩
  rw [BitVec.toNat_add]
  change (depth.toNat + 1) % 2^32 = depth.toNat + 1
  unfold maxDepth at below
  exact Nat.mod_eq_of_lt (by omega)

theorem previous_depth (depth : Word) (active : 0 < depth.toNat) :
    updateDepth .leave depth = .ok (depth - 1#32) ∧
      (depth - 1#32).toNat = depth.toNat - 1 := by
  have nonzero : depth ≠ 0#32 := by intro same; subst depth; contradiction
  refine ⟨by simp [updateDepth, nonzero], ?_⟩
  rw [BitVec.toNat_sub]
  have range := depth.isLt
  change (2^32 - 1 + depth.toNat) % 2^32 = depth.toNat - 1
  omega

private theorem update_bound (hook : Hook) (depth after : Word) (bounded : depth.toNat ≤ maxDepth)
    (completed : updateDepth hook depth = .ok after) : after.toNat ≤ maxDepth := by
  cases hook with
  | enter =>
    by_cases full : depth = 256#32
    · simp [updateDepth, full] at completed
    · have below : depth.toNat < maxDepth := by
        have notFull : depth.toNat ≠ 256 :=
          fun h => full (BitVec.eq_of_toNat_eq h)
        unfold maxDepth at *
        omega
      obtain ⟨changed, exact⟩ := next_depth depth below
      rw [changed] at completed
      rw [← Except.ok.inj completed, exact]
      omega
  | leave =>
    by_cases empty : depth = 0#32
    · simp [updateDepth, empty] at completed
    · have active : 0 < depth.toNat := by
        exact Nat.pos_of_ne_zero (fun h => empty (BitVec.eq_of_toNat_eq h))
      obtain ⟨changed, exact⟩ := previous_depth depth active
      rw [changed] at completed
      rw [← Except.ok.inj completed, exact]
      omega

theorem run_hook_preserves_bound (access : Access) (hook : Hook) (store : Store)
    (bounded : Bounded store) :
    match runHook access hook store with
    | .returned _ after | .trapped _ after => Bounded after := by
  cases selected : access.select with
  | none => simpa [runHook, selected] using bounded
  | some context =>
    cases updated : updateDepth hook (store context).recursion with
    | error reason => simpa [runHook, selected, updated] using bounded
    | ok result =>
      simp only [runHook, selected, updated, Bounded]
      intro other
      by_cases same : other = context
      · subst other
        simpa [writeDepth] using update_bound hook (store context).recursion result (bounded context) updated
      · simpa [writeDepth, same] using bounded other

/-- The x86-64 task-free fast path checks the owner and the same sentinel.
Its cold branch calls the ordinary hook before any counter write. The
returned depth here represents the hook's resulting counter value. -/
def inlineHook (owner current : Key) (hook : Hook) (store : Store) : Outcome :=
  let slow := fun () => runHook (.nativeLinux owner current) hook store
  if owner ≠ current then slow () else
    let depth := (store .owner).recursion
    match hook with
    | .enter =>
      if depth = 256#32 then slow ()
      else .returned (depth + 1#32) (writeDepth store .owner (depth + 1#32))
    | .leave =>
      if depth = 0#32 then slow ()
      else .returned (depth - 1#32) (writeDepth store .owner (depth - 1#32))

theorem inline_hook_refines (owner current : Key) (hook : Hook) (store : Store) :
    inlineHook owner current hook store = runHook (.nativeLinux owner current) hook store := by
  by_cases same : owner = current
  · cases hook with
    | enter =>
      by_cases full : (store .owner).recursion = 256#32 <;>
        simp [inlineHook, runHook, Access.select, updateDepth, same, full]
    | leave =>
      by_cases empty : (store .owner).recursion = 0#32 <;>
        simp [inlineHook, runHook, Access.select, updateDepth, same, empty]
  · simp [inlineHook, same]

/-- A corrupt raw word above the invariant does not satisfy the runtime's
exact limit test. The preservation theorem uses initialized legal depth. -/
theorem raw_counter_wraps_outside_invariant :
    updateDepth .enter 0xffffffff#32 = .ok 0#32 := rfl

/-- A sequence of nested marked calls on one selected context, with
normal returns in reverse order. Each failed hook stops the sequence. -/
def nest : Nat → Word → Except Trap Word
  | 0, depth => .ok depth
  | entries + 1, depth =>
    (updateDepth .enter depth).bind fun entered =>
      (nest entries entered).bind (updateDepth .leave)

theorem nest_exact (entries : Nat) (depth : Word) (bounded : depth.toNat ≤ maxDepth) :
    nest entries depth =
      if depth.toNat + entries ≤ maxDepth then .ok depth else .error .exhausted := by
  induction entries generalizing depth with
  | zero => simp [nest, bounded]
  | succ entries ih =>
    by_cases room : depth.toNat < maxDepth
    · obtain ⟨entered, plusOne⟩ := next_depth depth room
      have nextBound : (depth + 1#32).toNat ≤ maxDepth := by omega
      have conditions : (depth + 1#32).toNat + entries ≤ maxDepth ↔
          depth.toNat + (entries + 1) ≤ maxDepth := by omega
      have nonzero : depth + 1#32 ≠ 0#32 := by
        intro zero
        rw [zero] at plusOne
        change 0 = depth.toNat + 1 at plusOne
        omega
      by_cases fits : depth.toNat + (entries + 1) ≤ maxDepth
      · have smaller := conditions.mpr fits
        simp only [nest, entered, Except.bind, ih _ nextBound, smaller, fits, ↓reduceIte]
        simp [updateDepth, nonzero, BitVec.add_sub_cancel]
      · have smaller : ¬ (depth + 1#32).toNat + entries ≤ maxDepth :=
          fun h => fits (conditions.mp h)
        simp only [nest, entered, Except.bind, ih _ nextBound, smaller, fits, ↓reduceIte]
    · have full : depth = 256#32 := by
        apply BitVec.eq_of_toNat_eq
        change depth.toNat = 256
        unfold maxDepth at *
        omega
      subst depth
      have exhausted : ¬ (256#32).toNat + (entries + 1) ≤ maxDepth := by
        change ¬ 256 + (entries + 1) ≤ 256
        omega
      simp only [nest, show updateDepth .enter 256#32 = .error .exhausted from rfl,
        Except.bind, ite_eq_right exhausted]

theorem exact_limit_returns : nest 256 0#32 = .ok 0#32 := by
  exact (nest_exact 256 0#32 (by decide)).trans (ite_eq_left (by decide))

theorem next_at_limit_has_public_trap :
    (nest 257 0#32).mapError Trap.observe = .error (70, "trap: recursion limit exhausted\n") := by
  have stopped := (nest_exact 257 0#32 (by decide)).trans (ite_eq_right (by decide))
  exact congrArg (Except.mapError Trap.observe) stopped

/-- A task starts with a copy of the parent's depth in its private context.
Completion requires the child to restore that inherited level. -/
def inheritDepth (parent child : Activation) : Activation :=
  { child with recursion := parent.recursion }

def taskFinish (inherited : Word) (child : Activation) : Except Trap Unit :=
  if child.scratchTop ≠ 0#32 ∨ child.recursion ≠ inherited ∨ child.callbacks ≠ 0#32
  then .error .taskLeaked else .ok ()

theorem inherited_depth_returns (parent child : Activation) (entries : Nat)
    (bounded : parent.recursion.toNat ≤ maxDepth)
    (room : parent.recursion.toNat + entries ≤ maxDepth)
    (scratchEmpty : child.scratchTop = 0#32) (callbacksEmpty : child.callbacks = 0#32) :
    (nest entries (inheritDepth parent child).recursion).bind
      (fun returned => taskFinish parent.recursion { child with recursion := returned }) = .ok () := by
  change (nest entries parent.recursion).bind _ = _
  rw [nest_exact entries parent.recursion bounded]
  simp [room, Except.bind, taskFinish, scratchEmpty, callbacksEmpty]

def commandFinish (command : Activation) : Except Trap Unit :=
  if command.scratchTop ≠ 0#32 ∨ command.recursion ≠ 0#32 ∨ command.callbacks ≠ 0#32 ∨
      command.codeAddress ≠ 0#64 then .error .commandLeaked else .ok ()

theorem leaked_depth_fails_completion (command : Activation) (inherited : Word) :
    (command.recursion ≠ 0#32 → commandFinish command = .error .commandLeaked) ∧
    (command.recursion ≠ inherited → taskFinish inherited command = .error .taskLeaked) := by
  constructor
  · intro leaked; simp [commandFinish, leaked]
  · intro leaked; simp [taskFinish, leaked]

end Dewdrop.RecursionRuntime
