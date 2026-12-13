import Std

namespace Dewdrop.EnumMatch

/-!
Checked enum and Bool match coverage in self_host/10_frontend/match.dew. The compiler
stores complete-pattern constant rows in a linked list and increments a U32
count after rejecting duplicate constant bits. An arm commits all of its
complete alternatives together, only when it has no guard. The covered-rest
test controls omission of the last alternative's reject branch.

The model takes already resolved declaration tags in their real dense range
and takes payload predicates as inputs. It abstracts pattern construction,
name/type resolution, reachability of arbitrary lowered CFGs, payload loads,
and emission. The separate variant-fact model describes the tag byte and
polarity bit in `assume_pattern` and `known_variant`. Its soundness requires
the fact to hold on the path reaching the use.
-/

def constantTag (tag : Fin total) : UInt64 :=
  (UInt32.ofNat tag.val).toUInt64

theorem constantTag_toNat (tag : Fin total) (cap : total ≤ 256) :
    (constantTag tag).toNat = tag.val := by
  have fits := Nat.lt_of_lt_of_le tag.isLt cap
  rw [constantTag, UInt32.toNat_toUInt64, UInt32.toNat_ofNat_of_lt']
  change tag.val < 2 ^ 32
  omega

theorem constantTag_injective {total : Nat} (cap : total ≤ 256) :
    Function.Injective (constantTag (total := total)) := by
  intro left right same
  apply Fin.ext
  have wordEq := congrArg UInt64.toNat same
  simpa only [constantTag_toNat left cap, constantTag_toNat right cap] using wordEq

structure Subject (total : Nat) (Payload : Type) where
  tag : Fin total
  payload : Payload

inductive Label (total : Nat) (Payload : Type) where
  | complete (tag : Fin total)
  | restricted (tag : Fin total) (payloadMatches : Payload → Bool)
  | catchall

def Label.matches (subject : Subject total Payload) : Label total Payload → Bool
  | .complete tag => decide (subject.tag = tag)
  | .restricted tag check => decide (subject.tag = tag) && check subject.payload
  | .catchall => true

def Label.completeTag : Label total Payload → Option (Fin total)
  | .complete tag => some tag
  | _ => none

def completeTags (labels : List (Label total Payload)) : List (Fin total) :=
  labels.filterMap Label.completeTag

def labelsMatch (labels : List (Label total Payload)) (subject : Subject total Payload) : Bool :=
  labels.any (Label.matches subject)

theorem completeTag_matches {label : Label total Payload} {subject : Subject total Payload}
    (same : label.completeTag = some subject.tag) : label.matches subject = true := by
  cases label with
  | complete tag =>
    have eq : tag = subject.tag := Option.some.inj same
    subst tag
    simp [Label.matches]
  | restricted => contradiction
  | catchall => contradiction

private theorem completeTags_match {labels : List (Label total Payload)} {subject : Subject total Payload}
    (listed : subject.tag ∈ completeTags labels) : labelsMatch labels subject = true := by
  obtain ⟨label, member, same⟩ := List.mem_filterMap.mp listed
  exact List.any_eq_true.mpr ⟨label, member, completeTag_matches same⟩

structure Coverage (total : Nat) where
  seen : List (Fin total)
  count : UInt32

def Coverage.empty : Coverage total := ⟨[], 0⟩

def Coverage.Valid (coverage : Coverage total) : Prop :=
  coverage.seen.Nodup ∧ coverage.count.toNat = coverage.seen.length

theorem Coverage.empty_valid : (Coverage.empty : Coverage total).Valid := by
  simp [Coverage.Valid, Coverage.empty]

private theorem nodup_values {seen : List (Fin total)} (unique : seen.Nodup) :
    (seen.map Fin.val).Nodup := by
  induction seen with
  | nil => exact List.nodup_nil
  | cons tag rest ih =>
    obtain ⟨absent, restUnique⟩ := List.nodup_cons.mp unique
    refine List.nodup_cons.mpr ⟨?_, ih restUnique⟩
    intro present
    obtain ⟨other, member, equal⟩ := List.mem_map.mp present
    exact absent ((Fin.ext equal) ▸ member)

private theorem seen_values_subset (seen : List (Fin total)) :
    seen.map Fin.val ⊆ List.range total := by
  intro val belongs
  obtain ⟨tag, _, rfl⟩ := List.mem_map.mp belongs
  exact List.mem_range.mpr tag.isLt

theorem Coverage.Valid.length_le {coverage : Coverage total} (valid : coverage.Valid) :
    coverage.seen.length ≤ total := by
  have lengthBound := (nodup_values valid.1).length_le_of_subset (seen_values_subset coverage.seen)
  simpa using lengthBound

/-- One iteration of `remember_pattern`. Its equality test is on the full
constant bits, and the count update uses a native U32 addition. -/
def rememberPattern (coverage : Coverage total) (tag : Fin total) : Option (Coverage total) :=
  if coverage.seen.any (fun old => constantTag old == constantTag tag) then none
  else some ⟨tag :: coverage.seen, coverage.count + 1⟩

private theorem any_constantTag_iff (cap : total ≤ 256) (seen : List (Fin total)) (tag : Fin total) :
    seen.any (fun old => constantTag old == constantTag tag) = true ↔ tag ∈ seen := by
  simp only [List.any_eq_true, beq_iff_eq]
  constructor
  · rintro ⟨old, member, equal⟩
    have same := constantTag_injective cap equal
    exact same ▸ member
  · intro member
    exact ⟨tag, member, rfl⟩

theorem rememberPattern_duplicate {coverage : Coverage total} {tag : Fin total}
    (cap : total ≤ 256) :
    rememberPattern coverage tag = none ↔ tag ∈ coverage.seen := by
  unfold rememberPattern
  rw [← any_constantTag_iff cap]
  cases coverage.seen.any (fun old => constantTag old == constantTag tag) <;> simp

theorem rememberPattern_valid {coverage next : Coverage total} {tag : Fin total}
    (cap : total ≤ 256) (valid : coverage.Valid) (inserted : rememberPattern coverage tag = some next) :
    next.Valid ∧ next.seen = tag :: coverage.seen := by
  unfold rememberPattern at inserted
  split at inserted
  · contradiction
  · rename_i absent
    cases inserted
    have lengthBound := valid.length_le
    have newCount : (coverage.count + 1).toNat = coverage.count.toNat + 1 := by
      rw [UInt32.toNat_add]
      change (coverage.count.toNat + 1) % 2 ^ 32 = coverage.count.toNat + 1
      exact Nat.mod_eq_of_lt (by have := valid.2; omega)
    refine ⟨⟨List.nodup_cons.mpr ⟨fun mem => absent ((any_constantTag_iff cap _ _).mpr mem), valid.1⟩, ?_⟩, rfl⟩
    simp [newCount, valid.2]

def rememberPatterns (coverage : Coverage total) : List (Fin total) → Option (Coverage total)
  | [] => some coverage
  | tag :: rest => (rememberPattern coverage tag).bind (fun next => rememberPatterns next rest)

theorem rememberPatterns_valid {coverage next : Coverage total} {tags : List (Fin total)}
    (cap : total ≤ 256) (valid : coverage.Valid) (inserted : rememberPatterns coverage tags = some next) :
    next.Valid ∧ ∀ tag, tag ∈ next.seen ↔ tag ∈ coverage.seen ∨ tag ∈ tags := by
  induction tags generalizing coverage with
  | nil =>
    cases inserted
    exact ⟨valid, by simp⟩
  | cons tag rest ih =>
    cases first : rememberPattern coverage tag with
    | none => simp [rememberPatterns, first] at inserted
    | some updated =>
      obtain ⟨wellFormed, seen⟩ := rememberPattern_valid cap valid first
      simp only [rememberPatterns, first, Option.bind_some] at inserted
      obtain ⟨finalValid, includes⟩ := ih wellFormed inserted
      exact ⟨finalValid, fun key => by simp only [includes, seen, List.mem_cons, or_assoc, or_left_comm, or_comm]⟩

/-- One call to `match_labels` commits the new complete labels together.
A guard disables the whole commit, including any previous alternatives. -/
def commitArm (coverage : Coverage total) (guarded : Bool) (labels : List (Label total Payload)) :
    Option (Coverage total) :=
  if guarded then some coverage else rememberPatterns coverage (completeTags labels)

theorem commitArm_valid {coverage next : Coverage total} {guarded : Bool}
    {labels : List (Label total Payload)}
    (cap : total ≤ 256) (valid : coverage.Valid) (accepted : commitArm coverage guarded labels = some next) :
    next.Valid ∧ ∀ tag, tag ∈ next.seen ↔
      tag ∈ coverage.seen ∨ (guarded = false ∧ tag ∈ completeTags labels) := by
  cases guarded with
  | false =>
    simpa [commitArm] using
      (rememberPatterns_valid cap valid (show rememberPatterns coverage (completeTags labels) = some next
        from accepted))
  | true =>
    cases accepted
    exact ⟨valid, by simp⟩

theorem Coverage.Valid.full_iff {coverage : Coverage total} (valid : coverage.Valid) :
    coverage.count.toNat = total ↔ ∀ tag : Fin total, tag ∈ coverage.seen := by
  rw [valid.2]
  constructor
  · intro full tag
    by_cases present : tag ∈ coverage.seen
    · exact present
    · have absent : tag.val ∉ coverage.seen.map Fin.val := by
        intro member
        obtain ⟨other, inSeen, same⟩ := List.mem_map.mp member
        exact present (Fin.ext same ▸ inSeen)
      have distinct := List.nodup_cons.mpr ⟨absent, nodup_values valid.1⟩
      have subset : tag.val :: coverage.seen.map Fin.val ⊆ List.range total := by
        intro value member
        rcases List.mem_cons.mp member with rfl | other
        · exact List.mem_range.mpr tag.isLt
        · exact seen_values_subset _ other
      have bound := distinct.length_le_of_subset subset
      simp only [List.length_cons, List.length_map, List.length_range] at bound
      omega
  · intro all
    have subset : List.range total ⊆ coverage.seen.map Fin.val := by
      intro value inside
      exact List.mem_map_of_mem (all ⟨value, List.mem_range.mp inside⟩)
    have enough := (List.nodup_range).length_le_of_subset subset
    simp only [List.length_range, List.length_map] at enough
    exact Nat.le_antisymm valid.length_le enough

def coversRest (more guarded : Bool) (total count : UInt32) : Bool :=
  !more && !guarded && total != 0 && count == total

/-- With well-formed complete coverage, equality of the native U32 count
with the declared variant count is exactly full coverage. -/
theorem coversRest_iff {coverage : Coverage total} (cap : total ≤ 256) (valid : coverage.Valid) :
    coversRest false false (UInt32.ofNat total) coverage.count = true ↔
      total ≠ 0 ∧ ∀ tag : Fin total, tag ∈ coverage.seen := by
  have totalWord : (UInt32.ofNat total).toNat = total :=
    UInt32.toNat_ofNat_of_lt' (by change total < 2 ^ 32; omega)
  have zero : UInt32.ofNat total = 0 ↔ total = 0 := by
    rw [← UInt32.toNat_inj, totalWord]
    rfl
  have nonzero : UInt32.ofNat total ≠ 0 ↔ total ≠ 0 := not_congr zero
  have all : coverage.count = UInt32.ofNat total ↔ ∀ tag : Fin total, tag ∈ coverage.seen := by
    rw [← UInt32.toNat_inj, totalWord, valid.full_iff]
  simp [coversRest, nonzero, all]

structure Arm (total : Nat) (Payload : Type) where
  labels : List (Label total Payload)
  guard : Option (Subject total Payload → Bool)

def Arm.accepts (arm : Arm total Payload) (subject : Subject total Payload) : Bool :=
  labelsMatch arm.labels subject && (arm.guard.map (fun test => test subject)).getD true

/-- Runtime failure of an earlier arm rules out all its recorded tags.
A guarded arm records none, even if one of its labels is complete. -/
theorem rejected_arm_keeps_subject_uncovered {coverage next : Coverage total}
    {arm : Arm total Payload} {subject : Subject total Payload}
    (cap : total ≤ 256) (valid : coverage.Valid)
    (commit : commitArm coverage arm.guard.isSome arm.labels = some next)
    (earlier : subject.tag ∉ coverage.seen) (rejected : arm.accepts subject = false) :
    subject.tag ∉ next.seen := by
  obtain ⟨_, seen⟩ := commitArm_valid cap valid commit
  intro present
  rcases (seen subject.tag).mp present with old | ⟨unguarded, complete⟩
  · exact earlier old
  · have matched := completeTags_match complete
    cases guard : arm.guard with
    | none => simp [Arm.accepts, matched, guard] at rejected
    | some test => simp [guard] at unguarded

inductive RejectedPrefix (subject : Subject total Payload) :
    Coverage total → List (Arm total Payload) → Coverage total → Prop where
  | empty : RejectedPrefix subject state [] state
  | next {state after result : Coverage total} {arm : Arm total Payload}
      {rest : List (Arm total Payload)} :
      commitArm state arm.guard.isSome arm.labels = some after →
      arm.accepts subject = false →
      RejectedPrefix subject after rest result →
      RejectedPrefix subject state (arm :: rest) result

theorem RejectedPrefix.uncovered {subject : Subject total Payload} {state result : Coverage total}
    {arms : List (Arm total Payload)} (cap : total ≤ 256) (valid : state.Valid)
    (uncovered : subject.tag ∉ state.seen) (traversed : RejectedPrefix subject state arms result) :
    result.Valid ∧ subject.tag ∉ result.seen := by
  induction traversed with
  | empty => exact ⟨valid, uncovered⟩
  | next committed rejected _ ih =>
    exact ih (commitArm_valid cap valid committed).1
      (rejected_arm_keeps_subject_uncovered cap valid committed uncovered rejected)

/-- The last alternative's reject branch can be omitted when the arm's
commit fills the count and control reaches that alternative. Earlier
unguarded coverage and earlier alternatives cannot have covered its tag.
This also proves why a restricted last alternative cannot take such a path
unless its match actually holds. -/
theorem omit_last_test_sound {state result : Coverage total}
    {previous : List (Arm total Payload)} {alternatives : List (Label total Payload)}
    {last : Label total Payload} {subject : Subject total Payload}
    (cap : total ≤ 256) (earlier : RejectedPrefix subject Coverage.empty previous state)
    (missedAlternatives : labelsMatch alternatives subject = false)
    (commit : commitArm state false (alternatives ++ [last]) = some result)
    (full : coversRest false false (UInt32.ofNat total) result.count = true) :
    last.matches subject = true := by
  obtain ⟨stateValid, stillUncovered⟩ := earlier.uncovered cap Coverage.empty_valid (by simp [Coverage.empty])
  obtain ⟨resultValid, seen⟩ := commitArm_valid cap stateValid commit
  have isSeen := ((coversRest_iff cap resultValid).mp full).2 subject.tag
  rcases (seen subject.tag).mp isSeen with old | ⟨_, current⟩
  · exact (stillUncovered old).elim
  · rw [completeTags, List.filterMap_append, List.mem_append] at current
    rcases current with otherAlt | lastAlt
    · have matched : labelsMatch alternatives subject = true := completeTags_match otherAlt
      simp [missedAlternatives] at matched
    · obtain ⟨label, inLast, tag⟩ := List.mem_filterMap.mp lastAlt
      have same : label = last := List.mem_singleton.mp inLast
      subst label
      exact completeTag_matches tag

/-- `variant_matches` adds one to a seven-word tape row offset for an
irrefutable payload. `arm_pattern` recovers both fields with U32 remainder
and subtraction. Offset zero is included, as used by a newtype without a
discriminant test. -/
def packPatternTest (row : UInt32) (complete : Bool) : UInt32 :=
  row + if complete then 1 else 0

theorem unpackPatternTest {row : UInt32} (aligned : row.toNat % 7 = 0)
    (fitsSuccessor : row.toNat + 1 < 2 ^ 32) (complete : Bool) :
    (packPatternTest row complete) % 7 = (if complete then 1 else 0) ∧
    packPatternTest row complete - (packPatternTest row complete) % 7 = row := by
  cases complete with
  | false =>
    have remainder : row % 7 = 0 := by
      apply UInt32.toNat_inj.mp
      simpa [UInt32.toNat_mod] using aligned
    simp [packPatternTest, remainder]
  | true =>
    have successor : (row + 1).toNat = row.toNat + 1 := by
      rw [UInt32.toNat_add]
      exact Nat.mod_eq_of_lt fitsSuccessor
    have remainder : (row + 1) % 7 = 1 := by
      apply UInt32.toNat_inj.mp
      rw [UInt32.toNat_mod, successor]
      change (row.toNat + 1) % 7 = 1
      simp [Nat.add_mod, aligned]
    have oneLe : (1 : UInt32) ≤ row + 1 := by
      rw [UInt32.le_iff_toNat_le, successor]
      change 1 ≤ row.toNat + 1
      omega
    have recover : (row + 1) - 1 = row := by
      apply UInt32.toNat_inj.mp
      rw [UInt32.toNat_sub_of_le _ _ oneLe, successor]
      rfl
    simp [packPatternTest, remainder, recover]

/-! The proof byte used by scope rows 51 and 52. -/

def proofMarker (marked : Bool) : UInt32 :=
  (if marked then (1 : UInt32) else 0) <<< 8

def proofWord (tag : UInt32) (marked : Bool) : UInt32 :=
  (tag &&& 255) ||| proofMarker marked

def proofTag (word : UInt32) : UInt32 := word &&& 255
def proofMark (word : UInt32) : Bool := (word &&& 256) != 0

private theorem tagMask_eq {tag : UInt32} (fits : tag.toNat < 256) : tag &&& 255 = tag := by
  apply UInt32.toNat_inj.mp
  rw [UInt32.toNat_and]
  change tag.toNat &&& (2 ^ 8 - 1) = tag.toNat
  rw [Nat.and_two_pow_sub_one_eq_mod, Nat.mod_eq_of_lt fits]

theorem proofTag_masked (tag : UInt32) (marked : Bool) :
    proofTag (proofWord tag marked) = tag &&& 255 := by
  apply UInt32.toNat_inj.mp
  simp only [proofTag, proofWord, UInt32.toNat_and, UInt32.toNat_or]
  cases marked with
  | false =>
    change ((tag.toNat &&& 255) ||| 0) &&& 255 = tag.toNat &&& 255
    simp [Nat.and_assoc]
  | true =>
    change ((tag.toNat &&& 255) ||| 256) &&& 255 = tag.toNat &&& 255
    simp [Nat.and_or_distrib_right, Nat.and_assoc, show (256 &&& 255 : Nat) = 0 by decide]

theorem proofMark_exact (tag : UInt32) (marked : Bool) :
    proofMark (proofWord tag marked) = marked := by
  have bit : proofWord tag marked &&& 256 = proofMarker marked := by
    apply UInt32.toNat_inj.mp
    simp only [proofWord, UInt32.toNat_and, UInt32.toNat_or]
    cases marked with
    | false =>
      change ((tag.toNat &&& 255) ||| 0) &&& 256 = 0
      simp [Nat.and_assoc, show (255 &&& 256 : Nat) = 0 by decide]
    | true =>
      change ((tag.toNat &&& 255) ||| 256) &&& 256 = 256
      simp [Nat.and_or_distrib_right, Nat.and_assoc, show (255 &&& 256 : Nat) = 0 by decide]
  rw [proofMark, bit]
  cases marked <;> rfl

theorem proofTag_exact {tag : UInt32} (fits : tag.toNat < 256) (marked : Bool) :
    proofTag (proofWord tag marked) = tag := by
  rw [proofTag_masked, tagMask_eq fits]

theorem proofWord_negative {tag : UInt32} (fits : tag.toNat < 256) :
    proofWord tag false = tag := by
  simpa [proofWord, show proofMarker false = 0 by rfl] using tagMask_eq fits

/-- With a valid tag byte, the pattern producer can OR in completeness
unmasked. This is the op-51 layout `tag | (complete << 8)`. -/
theorem packedPattern_eq_proofWord {tag : UInt32} (fits : tag.toNat < 256) (complete : Bool) :
    tag ||| ((if complete then (1 : UInt32) else 0) <<< 8) = proofWord tag complete := by
  change tag ||| proofMarker complete = proofWord tag complete
  rw [proofWord, tagMask_eq fits]

def recordPatternFact (pattern : UInt32) (truth : Bool) : Option UInt32 :=
  if truth || proofMark pattern then some (proofWord (proofTag pattern) truth) else none

/-- A true observation records equality even for a restricted pattern. A
false observation rules out a variant only for a complete pattern. -/
theorem recordPatternFact_eq {tag : UInt32} (fits : tag.toNat < 256) (complete truth : Bool) :
    recordPatternFact (proofWord tag complete) truth =
      if truth || complete then some (proofWord tag truth) else none := by
  simp [recordPatternFact, proofMark_exact, proofTag_exact fits]

/-- The matching-subject case of `known_variant`. Production uses numeric
answers 0/1/2 for none/false/true. -/
def knownVariant (proof query : UInt32) : Option Bool :=
  if proofMark proof then some (proofTag proof == query)
  else if proof = query then some false else none

theorem knownVariant_sound {tag actual query : UInt32} {truth answer : Bool}
    (fits : tag.toNat < 256) (validFact : (actual == tag) = truth)
    (result : knownVariant (proofWord tag truth) query = some answer) :
    (actual == query) = answer := by
  cases truth with
  | true =>
    obtain rfl := beq_iff_eq.mp validFact
    simpa [knownVariant, proofMark_exact, proofTag_exact fits] using result
  | false =>
    have mark : proofMark tag = false :=
      proofWord_negative fits ▸ proofMark_exact tag false
    by_cases same : tag = query
    · subst query
      have answerFalse : false = answer := by
        simpa [knownVariant, proofWord_negative fits, mark] using result
      exact validFact.trans answerFalse
    · simp [knownVariant, proofWord_negative fits, mark, same] at result

inductive Layout where
  | tagWord
  | thin
  | zeroNiche (emptyTag : UInt32)

def Layout.Represents (layout : Layout) (variants : Nat) (stored : UInt64) (tag : UInt32) : Prop :=
  tag.toNat < variants ∧
    match layout with
    | .tagWord => stored = tag.toUInt64
    | .thin => variants = 1
    | .zeroNiche emptyTag =>
      variants = 2 ∧ emptyTag.toNat < 2 ∧ (stored = 0 ↔ tag = emptyTag)

def variantTest (layout : Layout) (stored : UInt64) (tag : UInt32) : Bool :=
  match layout with
  | .tagWord => stored == tag.toUInt64
  | .thin => true
  | .zeroNiche emptyTag => if tag = emptyTag then stored == 0 else stored != 0

/-- The tag or zero-niche test succeeds exactly on the requested semantic
variant. Thin single-variant layouts need no discriminant test. -/
theorem variantTest_exact {layout : Layout} {variants : Nat} {stored : UInt64}
    {actual query : UInt32} (representation : layout.Represents variants stored actual)
    (validQuery : query.toNat < variants) :
    variantTest layout stored query = true ↔ actual = query := by
  obtain ⟨actualBound, layoutRep⟩ := representation
  cases layout with
  | tagWord =>
    change stored = actual.toUInt64 at layoutRep
    simp [variantTest, layoutRep, ← UInt64.toNat_inj, UInt32.toNat_toUInt64, UInt32.toNat_inj]
  | thin =>
    have one : variants = 1 := layoutRep
    have same : actual = query := UInt32.toNat_inj.mp (by omega)
    simp [variantTest, same]
  | zeroNiche emptyTag =>
    obtain ⟨two, emptyFits, isEmpty⟩ := layoutRep
    by_cases emptyQuery : query = emptyTag
    · subst query
      simpa [variantTest] using isEmpty
    · have valuesMatch : actual ≠ emptyTag ↔ actual = query := by
        simp only [ne_eq, ← UInt32.toNat_inj] at emptyQuery ⊢
        omega
      simp [variantTest, emptyQuery, isEmpty, valuesMatch]

end Dewdrop.EnumMatch
