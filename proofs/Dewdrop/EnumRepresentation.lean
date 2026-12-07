import Std

/-! Representation of checked enum values after variant metadata and payload
types have been resolved. `records.dew` chooses the representation,
`enums.dew` constructs it, `match.dew` tests and projects it, and
`module.dew` erases scalar rebrands. The tagged model uses inline word
positions. Native byte layout, parsing, heap objects and pointer validity
apart from the nonzero bit-pattern invariant are outside this model. -/
namespace Dewdrop.EnumRepresentation

inductive BaseRepr where
  | integer
  | functionPointer
  | otherScalar
  | inlineAggregate
  deriving DecidableEq, Repr

/-- A resolved payload type and its chain of thin single-tuple wrappers.
Other nominal or structural types are classified by their base representation. -/
inductive PayloadType where
  | base (repr : BaseRepr)
  | thin (nonZero : Bool) (inner : PayloadType)
  deriving DecidableEq, Repr

def PayloadType.repr : PayloadType → BaseRepr
  | .base repr => repr
  | .thin _ inner => inner.repr

/-- `type_has_zero_niche` recursively sees through thin wrappers.
A `#non_zero` wrapper must have an integer representation. -/
def PayloadType.hasZeroNiche : PayloadType → Bool
  | .base .functionPointer => true
  | .base _ => false
  | .thin nonZero inner => nonZero || inner.hasZeroNiche

def PayloadType.admissible : PayloadType → Prop
  | .base _ => True
  | .thin nonZero inner => inner.admissible ∧ (nonZero = true → inner.repr = .integer)

theorem niche_has_scalar_repr (payload : PayloadType) (valid : payload.admissible)
    (niche : payload.hasZeroNiche = true) :
    payload.repr = .integer ∨ payload.repr = .functionPointer := by
  induction payload with
  | base repr => cases repr <;> simp_all [PayloadType.hasZeroNiche, PayloadType.repr]
  | thin nonZero inner ih =>
    cases nonZero
    · exact ih valid.1 (by simpa [PayloadType.hasZeroNiche] using niche)
    · exact Or.inl (valid.2 rfl)

inductive Variant where
  | unit
  | tuple (fields : List PayloadType)
  | named (fields : List PayloadType)
  deriving DecidableEq, Repr

inductive NicheOrder where
  | emptyFirst
  | payloadFirst
  deriving DecidableEq, Repr

def NicheOrder.emptyTag : NicheOrder → Fin 2
  | .emptyFirst => 0
  | .payloadFirst => 1

def NicheOrder.payloadTag : NicheOrder → Fin 2
  | .emptyFirst => 1
  | .payloadFirst => 0

theorem NicheOrder.distinct (order : NicheOrder) : order.payloadTag ≠ order.emptyTag := by
  cases order <;> decide +kernel

theorem NicheOrder.exhaustive (order : NicheOrder) (tag : Fin 2) :
    tag = order.emptyTag ∨ tag = order.payloadTag := by
  cases order <;> revert tag <;> decide +kernel

inductive Layout where
  | tagged
  | thin (payload : PayloadType)
  | zeroNiche (order : NicheOrder) (payload : PayloadType)
  deriving DecidableEq, Repr

private def nicheLayout (order : NicheOrder) (payload : PayloadType) : Layout :=
  if payload.hasZeroNiche && decide (payload.repr ≠ .inlineAggregate)
  then .zeroNiche order payload
  else .tagged

/-- The tuple/named distinction is kept from the declaration metadata.
The two tags are zero-based source ordinals. -/
def chooseLayout : List Variant → Layout
  | [.tuple [payload]] => .thin payload
  | [.unit, .tuple [payload]] => nicheLayout .emptyFirst payload
  | [.tuple [payload], .unit] => nicheLayout .payloadFirst payload
  | _ => .tagged

theorem choose_thin (payload : PayloadType) :
    chooseLayout [.tuple [payload]] = .thin payload := rfl

theorem choose_named_single (fields : List PayloadType) :
    chooseLayout [.named fields] = .tagged := rfl

theorem choose_only_unit : chooseLayout [.unit] = .tagged := rfl

theorem choose_niche (order : NicheOrder) (payload : PayloadType)
    (valid : payload.admissible) (niche : payload.hasZeroNiche = true) :
    chooseLayout (match order with
      | .emptyFirst => [.unit, .tuple [payload]]
      | .payloadFirst => [.tuple [payload], .unit]) = .zeroNiche order payload := by
  have scalar : payload.repr ≠ .inlineAggregate := by
    rcases niche_has_scalar_repr payload valid niche with h | h <;> simp [h]
  cases order <;> simp [chooseLayout, nicheLayout, niche, scalar]

theorem choose_two_without_niche (payload : PayloadType) (plain : payload.hasZeroNiche = false) :
    chooseLayout [.unit, .tuple [payload]] = .tagged ∧
    chooseLayout [.tuple [payload], .unit] = .tagged := by
  simp [chooseLayout, nicheLayout, plain]

/-- Type and syntax checking are assumed. Opacity is a source access rule
shared by constructor and pattern syntax, using the declared module identity. -/
def visibleVariant (isOpaque sameModule : Bool) : Bool := !isOpaque || sameModule

inductive Operand (width : Nat) where
  | literal (value : BitVec width)
  | dynamic (value : BitVec width)

def Operand.bits : Operand width → BitVec width
  | .literal value | .dynamic value => value

def Operand.literalZero : Operand width → Bool
  | .literal value => decide (value = 0)
  | .dynamic _ => false

/-- Model the semantic result of rebranding and the additional source gate in
`newtype_literal`. Here a literal means any zero known at the unaliased
constant node, not a new dynamic comparison. None represents rejection
during compilation. -/
def constructThin (isOpaque sameModule nonZero unsafeContext : Bool)
    (input : Operand width) : Option (BitVec width) :=
  if visibleVariant isOpaque sameModule && (!nonZero || (unsafeContext && !input.literalZero))
  then some input.bits
  else none

/-- A pattern at relative position zero rebrands the word to the payload
type. Projection observes the opacity gate but needs no unsafe constructor. -/
def projectThin (isOpaque sameModule : Bool) (word : BitVec width) : Option (BitVec width) :=
  if visibleVariant isOpaque sameModule then some word else none

theorem thin_project_construct (isOpaque sameModule nonZero unsafeContext : Bool)
    (input : Operand width) (word : BitVec width)
    (accepted : constructThin isOpaque sameModule nonZero unsafeContext input = some word) :
    projectThin isOpaque sameModule word = some input.bits := by
  cases visible : visibleVariant isOpaque sameModule
  · simp [constructThin, visible] at accepted
  · simp [constructThin, visible] at accepted
    simp [projectThin, visible, ← accepted.2]

theorem opaque_access_rejected (nonZero unsafeContext : Bool) (input : Operand width)
    (word : BitVec width) :
    constructThin true false nonZero unsafeContext input = none ∧
      projectThin true false word = none := by
  simp [constructThin, projectThin, visibleVariant]

theorem nonzero_requires_unsafe (input : Operand width) :
    constructThin false true true false input = none := by
  simp [constructThin, visibleVariant]

theorem known_zero_rejected (width : Nat) :
    constructThin false true true true (.literal (0 : BitVec width)) = none := by
  simp [constructThin, visibleVariant, Operand.literalZero]

theorem admissible_nonzero_construction (word : BitVec width) (nonZero : word ≠ 0#width) :
    constructThin true true true true (.literal word) = some word ∧
      constructThin true true true true (.dynamic word) = some word := by
  simp [constructThin, visibleVariant, Operand.literalZero, Operand.bits, nonZero]

/-- A compiler-accepted dynamic operand can violate the caller's unsafe
precondition. The modeled rebrand leaves even this bit pattern untouched. -/
theorem dynamic_zero_is_not_a_runtime_check (width : Nat) :
    constructThin false true true true (.dynamic (0 : BitVec width)) = some 0 := by
  simp [constructThin, visibleVariant, Operand.literalZero, Operand.bits]

/-- Thin constructors and position-zero projections produce aliases that
carry these same bits after erasure, irrespective of wrapper depth. -/
def eraseWrappers : Nat → BitVec width → BitVec width
  | 0, word => word
  | depth + 1, word => eraseWrappers depth word

theorem nested_thin_preserves_word (depth : Nat) (word : BitVec width) :
    eraseWrappers depth word = word := by
  induction depth with
  | zero => rfl
  | succ _ ih => exact ih

abbrev NonzeroWord (width : Nat) := {word : BitVec width // word ≠ 0#width}

def encodeNiche : Option (NonzeroWord width) → BitVec width
  | none => 0
  | some payload => payload.val

def decodeNiche (word : BitVec width) : Option (NonzeroWord width) :=
  if isZero : word = 0#width then none else some ⟨word, isZero⟩

theorem decode_encode_niche (value : Option (NonzeroWord width)) :
    decodeNiche (encodeNiche value) = value := by
  cases value with
  | none => simp [decodeNiche, encodeNiche]
  | some payload =>
    obtain ⟨word, nonZero⟩ := payload
    simp [decodeNiche, encodeNiche, nonZero]

theorem encode_decode_niche (word : BitVec width) :
    encodeNiche (decodeNiche word) = word := by
  by_cases zero : word = 0#width <;> simp [decodeNiche, encodeNiche, zero]

theorem niche_encode_injective {left right : Option (NonzeroWord width)}
    (equal : encodeNiche left = encodeNiche right) : left = right := by
  simpa [decode_encode_niche] using congrArg decodeNiche equal

/-- `variant_test` lowers to equality for the empty tag and inequality for
the payload tag. A typed function pointer is compared at pointer width. -/
def testNiche (order : NicheOrder) (expected : Fin 2) (word : BitVec width) : Bool :=
  if expected = order.emptyTag then decide (word = 0#width) else decide (word ≠ 0#width)

def sourceNicheTag (order : NicheOrder) : Option (NonzeroWord width) → Fin 2
  | none => order.emptyTag
  | some _ => order.payloadTag

theorem niche_test_correct (order : NicheOrder) (expected : Fin 2)
    (value : Option (NonzeroWord width)) :
    testNiche order expected (encodeNiche value) = decide (expected = sourceNicheTag order value) := by
  rcases order.exhaustive expected with empty | payload
  · subst expected
    cases value with
    | none => simp [testNiche, encodeNiche, sourceNicheTag]
    | some word => simp [testNiche, encodeNiche, sourceNicheTag, word.property, Ne.symm order.distinct]
  · subst expected
    cases value with
    | none => simp [testNiche, encodeNiche, sourceNicheTag, order.distinct]
    | some word => simp [testNiche, encodeNiche, sourceNicheTag, word.property, order.distinct]

/-- Follow the first arm by source ordinal. On a payload arm its word is
projected at position zero, without a second read or check. -/
def matchNiche (order : NicheOrder) (word : BitVec width) (empty : α)
    (present : BitVec width → α) : α :=
  match order with
  | .emptyFirst => if testNiche order order.emptyTag word then empty else present word
  | .payloadFirst => if testNiche order order.payloadTag word then present word else empty

theorem niche_match_correct (order : NicheOrder) (value : Option (NonzeroWord width))
    (empty : α) (present : BitVec width → α) :
    matchNiche order (encodeNiche value) empty present =
      value.elim empty (fun payload => present payload.val) := by
  cases order <;> cases value with
  | none => simp [matchNiche, testNiche, encodeNiche, NicheOrder.emptyTag, NicheOrder.payloadTag]
  | some word =>
    simp [matchNiche, testNiche, encodeNiche, NicheOrder.emptyTag, NicheOrder.payloadTag, word.property]

theorem niche_zero_selects_empty (order : NicheOrder) (empty : α) (present : BitVec width → α) :
    matchNiche order (0 : BitVec width) empty present = empty :=
  niche_match_correct order none empty present

/-- A valid nonzero construction followed by a niche match runs the payload
arm on the original word for either declaration order. -/
theorem nonzero_constructor_match (order : NicheOrder) (input : Operand width)
    (valid : input.bits ≠ 0#width) (empty : α) (present : BitVec width → α) :
    (constructThin true true true true input).map (fun word => matchNiche order word empty present) =
      some (present input.bits) := by
  have constructed : constructThin true true true true input = some input.bits := by
    cases input with
    | literal word => exact (admissible_nonzero_construction word valid).1
    | dynamic word => exact (admissible_nonzero_construction word valid).2
  have observed := niche_match_correct order (some ⟨input.bits, valid⟩) empty present
  simpa [constructed, encodeNiche] using congrArg some observed

/-- The tag at offset zero is distinct from the first payload slot at offset
one. The active variant's inline payload words are abstracted by the tail. -/
def encodeTagged (tag : Fin variantCount) (payload : List (BitVec width)) :
    List (BitVec width) :=
  BitVec.ofNat width tag.val :: payload

theorem tagged_offsets (tag : Fin variantCount) (payload : List (BitVec width)) (field : Nat) :
    (encodeTagged tag payload)[0]? = some (BitVec.ofNat width tag.val) ∧
      (encodeTagged tag payload)[field + 1]? = payload[field]? := by
  simp [encodeTagged]

private theorem tag_bits_injective {variantCount width : Nat} (capacity : variantCount ≤ 2^width)
    {left right : Fin variantCount} (same : BitVec.ofNat width left.val = BitVec.ofNat width right.val) :
    left = right := by
  apply Fin.ext
  have raw := congrArg BitVec.toNat same
  simpa [Nat.mod_eq_of_lt (Nat.lt_of_lt_of_le left.isLt capacity),
    Nat.mod_eq_of_lt (Nat.lt_of_lt_of_le right.isLt capacity)] using raw

/-- The production tag counter stops at 256 variants. Any word of at least
eight bits can store every such tag without wraparound. -/
theorem enum_tag_capacity {variantCount width : Nat} (bound : variantCount ≤ 256)
    (wide : 8 ≤ width) : variantCount ≤ 2^width :=
  Nat.le_trans bound (Nat.pow_le_pow_right (show 0 < (2 : Nat) by decide) wide)

/-- Dispatch a variant arm using the stored tag. The matching arm can
project its payload. The model leaves boxed payload encoding abstract. -/
def matchTagged (expected : Fin variantCount) (words : List (BitVec width)) (mismatch : α)
    (readPayload : List (BitVec width) → α) : α :=
  match words with
  | [] => mismatch
  | tag :: payload =>
    if tag = BitVec.ofNat width expected.val then readPayload payload else mismatch

theorem tagged_match_correct {width variantCount : Nat} (bound : variantCount ≤ 256)
    (wide : 8 ≤ width) (actual expected : Fin variantCount) (payload : List (BitVec width))
    (mismatch : α) (readPayload : List (BitVec width) → α) :
    matchTagged expected (encodeTagged actual payload) mismatch readPayload =
      if actual = expected then readPayload payload else mismatch := by
  by_cases equal : actual = expected
  · subst expected
    simp [matchTagged, encodeTagged]
  · have different : BitVec.ofNat width actual.val ≠ BitVec.ofNat width expected.val :=
      fun h => equal (tag_bits_injective (enum_tag_capacity bound wide) h)
    simp [matchTagged, encodeTagged, equal, different]

end Dewdrop.EnumRepresentation
