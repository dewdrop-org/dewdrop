import Std

/-!
# Native scoped task handles

Model the non-debug executor in `runtime/checked/tasks.dew` within one
initialized task pool. Queue selection, worker execution, and result
publication are abstracted as serial record transitions. Locking, memory
ordering, wakeups, and the language's scoped single-join discipline are
premises of that abstraction.

The phases correspond to the record's phase word. Free and retired records
both have phase zero and differ in their free/retired mask membership.
Inline handles carry only a result. An inline handle can be read again by
the runtime if the caller supplies a nonzero outstanding count.
-/

namespace Dewdrop.TaskHandle

abbrev Word := BitVec 32
abbrev Handle := BitVec 64
abbrev Slot := Fin 64

inductive Decoded where
  | inline (result : Word)
  | queued (slot : Slot) (generation : Word)

def encodeInline (result : Word) : Handle :=
  (0#31 ++ result) ++ 1#1

def encodeQueued (slot : Slot) (generation : Word) : Handle :=
  generation ++ BitVec.ofNat 32 ((slot.val + 1) * 2)

theorem encodeInline_eq_runtime (result : Word) :
    encodeInline result = (result.setWidth 64 <<< (1 : Nat)) ||| 1#64 := by
  apply BitVec.eq_of_toNat_eq
  rw [BitVec.toNat_or, BitVec.toNat_shiftLeft, BitVec.toNat_setWidth_of_le (by decide)]
  have fits : result.toNat <<< 1 < 2^64 := by
    rw [Nat.shiftLeft_eq]
    have size := result.isLt
    omega
  rw [Nat.mod_eq_of_lt fits]
  change (encodeInline result).toNat = (result.toNat <<< 1) ||| 1
  rw [← Nat.shiftLeft_add_eq_or_of_lt (show 1 < 2^1 by decide)]
  rw [encodeInline, BitVec.toNat_append_eq_mul_add, BitVec.toNat_append_eq_mul_add]
  simp [Nat.shiftLeft_eq]

theorem encodeQueued_eq_runtime (slot : Slot) (generation : Word) :
    encodeQueued slot generation =
      generation ++ ((BitVec.ofNat 32 slot.val + 1#32) <<< (1 : Nat)) := by
  have low : BitVec.ofNat 32 ((slot.val + 1) * 2) =
      ((BitVec.ofNat 32 slot.val + 1#32) <<< (1 : Nat)) := by
    apply BitVec.eq_of_toNat_eq
    have fits := slot.isLt
    simp only [BitVec.toNat_ofNat, BitVec.toNat_shiftLeft, BitVec.toNat_add, Nat.shiftLeft_eq]
    omega
  rw [encodeQueued, low]

def decode (handle : Handle) : Option Decoded :=
  if handle.getLsbD 0 then
    some (.inline (handle.extractLsb' 1 32))
  else
    let slotWord := (handle.extractLsb' 0 32).toNat
    let generation := handle.extractLsb' 32 32
    if checked : 0 < slotWord ∧ slotWord ≤ 128 ∧ generation ≠ 0 then
      some (.queued ⟨slotWord / 2 - 1, by omega⟩ generation)
    else none

/-- The tag test and field extraction in `dd_task_join` have these bit-level readings. -/
theorem runtime_tag_and_fields (handle : Handle) :
    ((handle &&& 1#64) ≠ 0 ↔ handle.getLsbD 0 = true) ∧
      handle.setWidth 32 = handle.extractLsb' 0 32 ∧
      ((handle >>> (32 : Nat)).setWidth 32) = handle.extractLsb' 32 32 ∧
      ((handle >>> (1 : Nat)).setWidth 32) = handle.extractLsb' 1 32 := by
  refine ⟨?_, rfl, BitVec.setWidth_ushiftRight_eq_extractLsb,
    BitVec.setWidth_ushiftRight_eq_extractLsb⟩
  rw [ne_eq, ← BitVec.toNat_inj, BitVec.toNat_and]
  change ¬(handle.toNat &&& (2^1 - 1)) = 0 ↔ handle.toNat.testBit 0 = true
  rw [Nat.and_two_pow_sub_one_eq_mod, ← Nat.mod_two_eq_one_iff_testBit_zero]
  omega

/-- For an accepted even slot word, the U32 subtraction used to index the
record agrees with the abstract slot index without underflow. -/
theorem runtime_slot_index (slotWord : Word) (positive : 0 < slotWord.toNat)
    (atMost : slotWord.toNat ≤ 128) (even : slotWord.toNat % 2 = 0) :
    (((slotWord >>> (1 : Nat)) - 1#32).toNat) = slotWord.toNat / 2 - 1 := by
  rw [BitVec.toNat_sub, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow]
  change (2^32 - 1 + slotWord.toNat / 2) % 2^32 = slotWord.toNat / 2 - 1
  omega

private theorem inline_tag (result : Word) : (encodeInline result).getLsbD 0 = true := by
  rw [encodeInline, BitVec.getLsbD_append]
  change (1#1).getLsbD 0 = true
  decide

private theorem inline_result (result : Word) :
    (encodeInline result).extractLsb' 1 32 = result := by
  rw [encodeInline, BitVec.extractLsb'_append_eq_of_le (by decide)]
  exact BitVec.extractLsb'_append_eq_right

theorem decode_inline (result : Word) : decode (encodeInline result) = some (.inline result) := by
  simp [decode, inline_tag, inline_result]

private theorem queue_tag (slot : Slot) (generation : Word) :
    (encodeQueued slot generation).getLsbD 0 = false := by
  rw [encodeQueued_eq_runtime, BitVec.getLsbD_append]
  simp only [show 0 < 32 by decide, ite_true, BitVec.getLsbD_shiftLeft]
  rfl

private theorem queue_words (slot : Slot) (generation : Word) :
    (encodeQueued slot generation).extractLsb' 0 32 =
        BitVec.ofNat 32 ((slot.val + 1) * 2) ∧
      (encodeQueued slot generation).extractLsb' 32 32 = generation := by
  exact ⟨BitVec.extractLsb'_append_eq_right, BitVec.extractLsb'_append_eq_left⟩

theorem decode_queued (slot : Slot) (generation : Word) (nonzero : generation ≠ 0) :
    decode (encodeQueued slot generation) = some (.queued slot generation) := by
  obtain ⟨low, high⟩ := queue_words slot generation
  have fits := slot.isLt
  have word : (BitVec.ofNat 32 ((slot.val + 1) * 2)).toNat = (slot.val + 1) * 2 :=
    Nat.mod_eq_of_lt (by omega)
  have checked : 0 < (slot.val + 1) * 2 ∧ (slot.val + 1) * 2 ≤ 128 ∧ generation ≠ 0 :=
    ⟨by omega, by omega, nonzero⟩
  simp only [decode, queue_tag, Bool.false_eq_true, ↓reduceIte, low, high, word,
    dite_eq_left checked]
  have same : ∀ h : (slot.val + 1) * 2 / 2 - 1 < 64,
      (⟨(slot.val + 1) * 2 / 2 - 1, h⟩ : Slot) = slot := by
    intro h
    apply Fin.ext
    change (slot.val + 1) * 2 / 2 - 1 = slot.val
    omega
  rw [same]

theorem decode_queued_zero (slot : Slot) : decode (encodeQueued slot 0) = none := by
  obtain ⟨_, high⟩ := queue_words slot 0
  simp only [decode, queue_tag, Bool.false_eq_true, ↓reduceIte, high, ne_eq, not_true_eq_false,
    and_false, dite_false]

theorem inline_ne_queued (result : Word) (slot : Slot) (generation : Word) :
    encodeInline result ≠ encodeQueued slot generation := by
  intro same
  have tag := congrArg (fun h : Handle => h.getLsbD 0) same
  simp only [inline_tag, queue_tag, Bool.true_eq_false] at tag

theorem inline_identity {a b : Word} : encodeInline a = encodeInline b ↔ a = b := by
  constructor
  · intro same
    have parts := congrArg (fun h : Handle => h.extractLsb' 1 32) same
    simpa [inline_result] using parts
  · rintro rfl
    rfl

theorem queued_identity {a b : Slot} {g h : Word} :
    encodeQueued a g = encodeQueued b h ↔ a = b ∧ g = h := by
  constructor
  · intro same
    have low := congrArg (fun x : Handle => x.extractLsb' 0 32) same
    have high := congrArg (fun x : Handle => x.extractLsb' 32 32) same
    obtain ⟨aLow, aHigh⟩ := queue_words a g
    obtain ⟨bLow, bHigh⟩ := queue_words b h
    rw [aLow, bLow] at low
    rw [aHigh, bHigh] at high
    have values := congrArg BitVec.toNat low
    have aFits := a.isLt
    have bFits := b.isLt
    simp [Nat.mod_eq_of_lt (show (a.val + 1) * 2 < 2^32 by omega),
      Nat.mod_eq_of_lt (show (b.val + 1) * 2 < 2^32 by omega)] at values
    exact ⟨Fin.ext (by omega), high⟩
  · rintro ⟨rfl, rfl⟩
    rfl

inductive Phase where
  | free
  | queued
  | running
  | completed (result : Word)
  | waiting
  | retired
  deriving DecidableEq

def Phase.active : Phase → Bool
  | .free | .retired => false
  | _ => true

def Phase.word : Phase → Word
  | .free | .retired => 0
  | .queued => 1
  | .running => 2
  | .completed _ => 3
  | .waiting => 4

theorem Phase.active_iff_word_nonzero (phase : Phase) :
    phase.active = true ↔ phase.word ≠ 0 := by
  cases phase <;> simp [Phase.active, Phase.word]

def lastLive : Nat := 4294967293
def retirementGeneration : Nat := 4294967294

structure Record where
  generation : Nat
  phase : Phase

namespace Record

def initial : Record := ⟨0, .free⟩

def invariant (r : Record) : Prop :=
  match r.phase with
  | .free => r.generation % 2 = 0 ∧ r.generation < lastLive
  | .retired => r.generation = retirementGeneration
  | _ => r.generation % 2 = 1 ∧ r.generation ≤ lastLive

def spawned (r : Record) : Record := ⟨r.generation + 1, .queued⟩

def collected (r : Record) : Record :=
  if lastLive ≤ r.generation then ⟨retirementGeneration, .retired⟩
  else ⟨r.generation + 1, .free⟩

inductive Step : Record → Record → Prop where
  | unchanged (r : Record) : Step r r
  | spawn {r : Record} (free : r.phase = .free) : Step r r.spawned
  | claim (generation : Nat) :
      Step ⟨generation, .queued⟩ ⟨generation, .running⟩
  | park (generation : Nat) :
      Step ⟨generation, .running⟩ ⟨generation, .waiting⟩
  | finish {r : Record} (executing : r.phase = .running ∨ r.phase = .waiting)
      (result : Word) : Step r { r with phase := .completed result }
  | collect {r : Record} {result : Word} (done : r.phase = .completed result) :
      Step r r.collected

theorem initial_invariant : initial.invariant := by
  change 0 % 2 = 0 ∧ 0 < 4294967293
  decide

theorem spawn_advances {r : Record} (inv : r.invariant) (free : r.phase = .free) :
    r.spawned.generation = r.generation + 1 ∧
      (BitVec.ofNat 32 r.spawned.generation).toNat = r.spawned.generation ∧
      BitVec.ofNat 32 r.spawned.generation = BitVec.ofNat 32 r.generation + 1#32 ∧
      0 < r.spawned.generation ∧ r.spawned.generation ≤ lastLive := by
  simp only [invariant, free] at inv
  have fits : r.generation + 1 < 2^32 := by
    unfold lastLive at inv
    omega
  refine ⟨rfl, Nat.mod_eq_of_lt fits, ?_, by simp [spawned], ?_⟩
  · apply BitVec.eq_of_toNat_eq
    simp only [spawned, BitVec.toNat_add, BitVec.toNat_ofNat]
    omega
  · have below := inv.2
    change r.generation + 1 ≤ lastLive
    omega

theorem collect_retires_at_limit {r : Record} (atLimit : lastLive ≤ r.generation) :
    r.collected = ⟨retirementGeneration, .retired⟩ := by
  simp [collected, atLimit]

theorem step_preserves {r next : Record} (step : Step r next) (inv : r.invariant) :
    next.invariant := by
  cases step with
  | unchanged | claim | park => exact inv
  | spawn free =>
    simp only [invariant, free] at inv
    change (r.generation + 1) % 2 = 1 ∧ r.generation + 1 ≤ lastLive
    omega
  | finish executing result =>
    rcases executing with phase | phase <;> simpa [invariant, phase] using inv
  | collect done =>
    simp only [invariant, done] at inv
    by_cases retire : lastLive ≤ r.generation
    · rw [collect_retires_at_limit retire]
      rfl
    · simp only [collected, retire, ↓reduceIte, invariant]
      unfold lastLive at *
      omega

theorem collect_advances {r : Record} {result : Word}
    (inv : r.invariant) (done : r.phase = .completed result) :
    r.generation < r.collected.generation := by
  simp only [invariant, done] at inv
  by_cases retire : lastLive ≤ r.generation
  · rw [collect_retires_at_limit retire]
    unfold lastLive at inv
    change r.generation < 4294967294
    omega
  · simp [collected, retire]

theorem collect_runtime_generation {r : Record} {result : Word}
    (inv : r.invariant) (done : r.phase = .completed result) :
    let current := BitVec.ofNat 32 r.generation
    BitVec.ofNat 32 r.collected.generation =
      if 4294967293#32 ≤ current then 4294967294#32 else current + 1#32 := by
  simp only [invariant, done] at inv
  have fits : r.generation < 2^32 := by
    have bound := inv.2
    unfold lastLive at bound
    omega
  have word : (BitVec.ofNat 32 r.generation).toNat = r.generation :=
    Nat.mod_eq_of_lt fits
  have checked : (4294967293#32 ≤ BitVec.ofNat 32 r.generation) ↔ lastLive ≤ r.generation := by
    change 4294967293 ≤ (BitVec.ofNat 32 r.generation).toNat ↔ lastLive ≤ r.generation
    rw [word]
    rfl
  dsimp only
  by_cases retires : lastLive ≤ r.generation
  · rw [ite_eq_left (checked.mpr retires), collect_retires_at_limit retires]
    rfl
  · rw [ite_eq_right (fun test => retires (checked.mp test))]
    apply BitVec.eq_of_toNat_eq
    simp only [collected, ite_eq_right retires, BitVec.toNat_add, word, BitVec.toNat_ofNat]

theorem step_generation_monotone {r next : Record} (step : Step r next) (inv : r.invariant) :
    r.generation ≤ next.generation := by
  cases step with
  | unchanged | claim | park | finish => exact Nat.le_refl _
  | spawn => exact Nat.le_succ _
  | collect done => exact Nat.le_of_lt (collect_advances inv done)

theorem retired_step {r next : Record} (step : Step r next) (retired : r.phase = .retired) :
    next = r := by
  cases step with
  | unchanged => rfl
  | spawn free => simp [retired] at free
  | claim | park => contradiction
  | finish executing _ => simp [retired] at executing
  | collect done => simp [retired] at done

end Record

structure Pool where
  records : Slot → Record

namespace Pool

def initial : Pool := ⟨fun _ => Record.initial⟩

def update (p : Pool) (slot : Slot) (record : Record) : Pool :=
  ⟨fun i => if i = slot then record else p.records i⟩

def invariant (p : Pool) : Prop := ∀ slot, (p.records slot).invariant

inductive Step : Pool → Pool → Prop where
  | atSlot {p : Pool} {slot : Slot} {next : Record} (step : Record.Step (p.records slot) next) :
      Step p (p.update slot next)
  | inline (p : Pool) : Step p p

inductive History : Pool → Pool → Prop where
  | nil (p : Pool) : History p p
  | append {start mid finish : Pool} (prior : History start mid) (step : Step mid finish) :
      History start finish

theorem projects {p next : Pool} (step : Step p next) (slot : Slot) :
    Record.Step (p.records slot) (next.records slot) := by
  cases step with
  | inline => exact .unchanged _
  | @atSlot target next change =>
    by_cases same : slot = target
    · subst target
      simpa [update] using change
    · simp [update, same, Record.Step.unchanged]

theorem history_preserves {p next : Pool} (history : History p next) (inv : p.invariant) :
    next.invariant := by
  induction history with
  | nil => exact inv
  | append _ step ih => exact fun slot => Record.step_preserves (projects step slot) (ih slot)

theorem reachable_invariant {p : Pool} (history : History initial p) : p.invariant :=
  history_preserves history (fun _ => Record.initial_invariant)

theorem history_generation_monotone {p next : Pool} (history : History p next)
    (inv : p.invariant) (slot : Slot) :
    (p.records slot).generation ≤ (next.records slot).generation := by
  induction history with
  | nil => exact Nat.le_refl _
  | append prior step ih =>
    exact Nat.le_trans ih
      (Record.step_generation_monotone (projects step slot) (history_preserves prior inv slot))

theorem history_retired {p next : Pool} (history : History p next) (slot : Slot)
    (retired : (p.records slot).phase = .retired) : next.records slot = p.records slot := by
  induction history with
  | nil => rfl
  | append _ step ih =>
    rw [Record.retired_step (projects step slot) (ih ▸ retired), ih]

section Join

inductive JoinEntry where
  | noOutstanding
  | inline (result : Word)
  | queued (slot : Slot) (generation : Word)

/-- The early outstanding check and the handle and record checks in
`dd_task_join`. Failure is the handle/identity trap, code 66. -/
def checkJoin (p : Pool) (handle : Handle) (outstanding : Word) : Option JoinEntry :=
  if outstanding = 0 then some .noOutstanding
  else
    (decode handle).bind fun entry =>
      match entry with
      | .inline result => some (.inline result)
      | .queued slot generation =>
        let record := p.records slot
        if record.phase.active = true ∧ record.generation = generation.toNat then
          some (.queued slot generation)
        else none

/-- The final, completed-record branch of join. The generation comparison
belongs to the join caller's check, while `task_collect` itself is trusted. -/
def collect (p : Pool) (slot : Slot) (generation : Word) : Option (Pool × Word) :=
  let r := p.records slot
  if r.generation = generation.toNat then
    match r.phase with
    | .completed result => some (p.update slot r.collected, result)
    | _ => none
  else none

theorem no_outstanding (p : Pool) (handle : Handle) :
    p.checkJoin handle 0 = some .noOutstanding := by
  simp [checkJoin]

theorem inline_result_available (p : Pool) (result outstanding : Word)
    (positive : outstanding ≠ 0) :
    p.checkJoin (encodeInline result) outstanding = some (.inline result) := by
  simp only [checkJoin, ite_eq_right positive, decode_inline, Option.bind_some]

theorem spawned_queued_handle {p : Pool} {slot : Slot} (inv : p.invariant)
    (free : (p.records slot).phase = .free) {outstanding : Word} (positive : outstanding ≠ 0) :
    let spawned := (p.records slot).spawned
    let generation := BitVec.ofNat 32 spawned.generation
    (p.update slot spawned).checkJoin (encodeQueued slot generation) outstanding =
      some (.queued slot generation) := by
  obtain ⟨_, exactWord, _, nonzero, _⟩ := Record.spawn_advances (inv slot) free
  have nonzeroWord : BitVec.ofNat 32 (p.records slot).spawned.generation ≠ 0 := by
    intro zero
    rw [zero] at exactWord
    change 0 = _ at exactWord
    omega
  dsimp only
  rw [checkJoin, ite_eq_right positive, decode_queued _ _ nonzeroWord, Option.bind_some]
  have checked :
      ((p.update slot (p.records slot).spawned).records slot).phase.active = true ∧
      ((p.update slot (p.records slot).spawned).records slot).generation =
        (BitVec.ofNat 32 (p.records slot).spawned.generation).toNat := by
    simpa only [update, ↓reduceIte] using
      And.intro (show (p.records slot).spawned.phase.active = true from rfl) exactWord.symm
  dsimp only
  rw [ite_eq_left checked]

theorem collect_success {p next : Pool} {slot : Slot} {generation result : Word}
    (ok : p.collect slot generation = some (next, result)) :
    (p.records slot).generation = generation.toNat ∧
      (p.records slot).phase = .completed result ∧
      next = p.update slot (p.records slot).collected := by
  by_cases same : (p.records slot).generation = generation.toNat
  · cases phase : (p.records slot).phase <;> simp [collect, same, phase] at ok
    obtain ⟨rfl, rfl⟩ := ok
    exact ⟨same, rfl, rfl⟩
  · simp [collect, same] at ok

theorem last_collection_permanently_retires {p collected next : Pool} {slot : Slot}
    {result : Word} (ok : p.collect slot 4294967293#32 = some (collected, result))
    (later : History collected next) :
    next.records slot = ⟨retirementGeneration, .retired⟩ := by
  obtain ⟨last, _, rfl⟩ := collect_success ok
  have limit : lastLive ≤ (p.records slot).generation := by
    rw [last]
    decide
  have retired : (p.update slot (p.records slot).collected).records slot =
      ⟨retirementGeneration, .retired⟩ := by
    simp [update, Record.collect_retires_at_limit limit]
  rw [history_retired later slot (congrArg Record.phase retired), retired]

theorem collected_handle_stays_stale {p collected next : Pool} {slot : Slot}
    {generation result outstanding : Word} (positive : outstanding ≠ 0)
    (inv : p.invariant) (ok : p.collect slot generation = some (collected, result))
    (later : History collected next) :
    next.checkJoin (encodeQueued slot generation) outstanding = none ∧
      next.collect slot generation = none := by
  obtain ⟨same, done, rfl⟩ := collect_success ok
  have step : Step p (p.update slot (p.records slot).collected) :=
    .atSlot (.collect done)
  have advance := Record.collect_advances (inv slot) done
  have laterGen := history_generation_monotone later
    (history_preserves (.append (.nil p) step) inv) slot
  simp only [update, ↓reduceIte] at laterGen
  have different : (next.records slot).generation ≠ generation.toNat := by omega
  constructor
  · by_cases zero : generation = 0
    · simp only [zero, checkJoin, ite_eq_right positive, decode_queued_zero, Option.bind_none]
    · simp only [checkJoin, ite_eq_right positive, decode_queued _ _ zero, Option.bind_some,
        different, and_false, ↓reduceIte]
  · simp [collect, different]

end Join
end Pool

end Dewdrop.TaskHandle
