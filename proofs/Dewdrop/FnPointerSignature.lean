import Dewdrop.CallSignature
import Dewdrop.GenericTypes

/-!
The function pointer signature path in `self_host/10_frontend/native_ptr.dew`.
Module info words 57–59 locate the active index, live count, and capacity.
Each live cell points at the signature prefix `[arity, result, flags] ++ parameters`.
Interning searches the live index from ordinal zero, comparing all these
words in order, and appends one descriptor only on a miss. Growth publishes
a new index containing the same descriptor addresses in the same order.

Type words are exact source codes; representation erasure is subsequent to
indirect-call type checking. The model assumes coherent, allocated module
words and resolved type codes. U32 identifier and capacity arithmetic
requires the explicit bounds below. Actual pointer provenance and validity
are the caller's responsibility at the unsafe address boundary.
-/

namespace Dewdrop.FnPointerSignature

open CallSignature (Argument Token Reject)

abbrev Word := UInt32

@[ext] structure Signature where
  parameters : List Word
  result : Word
  flags : Word
  deriving DecidableEq, Repr

def Signature.wellSized (signature : Signature) : Prop :=
  signature.parameters.length ≤ 6

/-- The signature prefix written by `intern_fnptr_type`. Graph metadata, when
present after the parameters, is outside the signature comparison. -/
def Signature.words (signature : Signature) : List Word :=
  [UInt32.ofNat signature.parameters.length, signature.result, signature.flags] ++ signature.parameters

theorem Signature.arity_word (signature : Signature) :
    signature.words[0]? = some (UInt32.ofNat signature.parameters.length) := rfl

theorem Signature.result_word (signature : Signature) :
    signature.words[1]? = some signature.result := rfl

theorem Signature.flags_word (signature : Signature) :
    signature.words[2]? = some signature.flags := rfl

theorem Signature.parameter_word (signature : Signature) (ordinal : Nat) :
    signature.words[3 + ordinal]? = signature.parameters[ordinal]? := by
  rw [Signature.words, List.getElem?_append_right (by simp)]
  simp

/-- `fnptr_type_range` passes the optional unsafe qualifier and
`fnptr_type_of_decl` passes the declaration's unsafe bit. Exposure is checked
on the representation. The key stores the original type words. -/
def resolveSignature (exposed : Word → Bool) (repr : Word → Word)
    (parameters : List Word) (result : Word) (unsafeFlag : Bool) : Option Signature :=
  if parameters.length ≤ 6 && exposed (repr result) && parameters.all (exposed ∘ repr) then
    some ⟨parameters, result, if unsafeFlag then 1 else 0⟩
  else none

theorem resolveSignature_sound (exposed : Word → Bool) (repr : Word → Word)
    (parameters : List Word) (result : Word) (unsafeDecl : Bool) (signature : Signature)
    (accepted : resolveSignature exposed repr parameters result unsafeDecl = some signature) :
    signature.wellSized ∧ signature.parameters = parameters ∧ signature.result = result ∧
    signature.flags = (if unsafeDecl then 1 else 0) ∧
    exposed (repr result) = true ∧ ∀ t ∈ parameters, exposed (repr t) = true := by
  unfold resolveSignature at accepted
  split at accepted
  next good =>
    have same := Option.some.inj accepted
    subst signature
    obtain ⟨⟨arity, ret⟩, args⟩ :
      (parameters.length ≤ 6 ∧ exposed (repr result) = true) ∧
        ∀ t ∈ parameters, exposed (repr t) = true := by
      simpa [Bool.and_eq_true, List.all_eq_true] using good
    exact ⟨arity, rfl, rfl, rfl, ret, args⟩
  next => contradiction

/-- The descriptor comparison, including the arity word before walking
the parameter run. -/
def keyMatches (query stored : Signature) : Bool :=
  (UInt32.ofNat stored.parameters.length == UInt32.ofNat query.parameters.length) &&
  (stored.result == query.result) && (stored.flags == query.flags) &&
  GenericTypes.sameArguments stored.parameters query.parameters

private theorem length_word_exact (signature : Signature) (bounded : signature.wellSized) :
    (UInt32.ofNat signature.parameters.length).toNat = signature.parameters.length := by
  unfold Signature.wellSized at bounded
  apply UInt32.toNat_ofNat_of_lt'
  change signature.parameters.length < 4294967296
  omega

theorem matches_iff (query stored : Signature) (queryBound : query.wellSized)
    (storedBound : stored.wellSized) : keyMatches query stored = true ↔ stored = query := by
  simp only [keyMatches, Bool.and_eq_true, beq_iff_eq]
  constructor
  · rintro ⟨⟨⟨arity, result⟩, flags⟩, args⟩
    have lengths := congrArg UInt32.toNat arity
    rw [length_word_exact stored storedBound, length_word_exact query queryBound] at lengths
    exact Signature.ext ((GenericTypes.sameArguments_iff _ _ lengths).mp args) result flags
  · rintro rfl
    simp [(GenericTypes.sameArguments_iff _ _ rfl).2 rfl]

abbrev Catalog := List Signature

def find (entries : Catalog) (query : Signature) : Option Nat :=
  entries.findIdx? (keyMatches query)

def intern (entries : Catalog) (query : Signature) : Nat × Catalog :=
  match find entries query with
  | some index => (index, entries)
  | none => (entries.length, entries ++ [query])

theorem find_hit (entries : Catalog) (query : Signature) (index : Nat)
    (valid : ∀ key ∈ entries, key.wellSized) (queryBound : query.wellSized)
    (hit : find entries query = some index) :
    entries[index]? = some query ∧ ∀ earlier, earlier < index → entries[earlier]? ≠ some query := by
  obtain ⟨inside, hitKey, first⟩ := List.findIdx?_eq_some_iff_getElem.mp hit
  have same := (matches_iff query entries[index] queryBound (valid _ (List.getElem_mem inside))).mp hitKey
  refine ⟨by simpa [inside] using same, ?_⟩
  intro earlier before notFirst
  have earlierInside := Nat.lt_trans before inside
  have sameEarlier : entries[earlier] = query := by simpa [earlierInside] using notFirst
  exact first earlier before ((matches_iff query entries[earlier] queryBound
    (valid _ (List.getElem_mem earlierInside))).mpr sameEarlier)

theorem find_miss_iff (entries : Catalog) (query : Signature)
    (valid : ∀ key ∈ entries, key.wellSized) (queryBound : query.wellSized) :
    find entries query = none ↔ query ∉ entries := by
  rw [find, List.findIdx?_eq_none_iff]
  constructor
  · intro miss present
    exact Bool.noConfusion ((miss query present).symm.trans
      ((matches_iff _ _ queryBound queryBound).mpr rfl))
  · intro absent key member
    apply Bool.eq_false_iff.mpr
    intro matched
    have same := (matches_iff query key queryBound (valid key member)).mp matched
    exact absent (same ▸ member)

theorem intern_reads (entries : Catalog) (query : Signature)
    (valid : ∀ key ∈ entries, key.wellSized) (queryBound : query.wellSized) :
    (intern entries query).2[(intern entries query).1]? = some query := by
  unfold intern
  split
  next index hit => exact (find_hit entries query index valid queryBound hit).1
  next =>
    rw [List.getElem?_append_right (by simp)]
    simp

theorem intern_preserves (entries : Catalog) (query : Signature) (index : Nat)
    (live : index < entries.length) :
    (intern entries query).2[index]? = entries[index]? := by
  unfold intern
  split
  · rfl
  · exact List.getElem?_append_left live

theorem intern_valid (entries : Catalog) (query : Signature)
    (valid : ∀ key ∈ entries, key.wellSized) (queryBound : query.wellSized) :
    ∀ key ∈ (intern entries query).2, key.wellSized := by
  unfold intern
  split
  · exact valid
  · intro key member
    rcases List.mem_append.mp member with present | new
    · exact valid key present
    · simpa [List.mem_singleton.mp new] using queryBound

theorem intern_unique (entries : Catalog) (query : Signature) (unique : entries.Nodup)
    (valid : ∀ key ∈ entries, key.wellSized) (queryBound : query.wellSized) :
    (intern entries query).2.Nodup := by
  unfold intern
  split
  · exact unique
  · next miss =>
    have absent := (find_miss_iff entries query valid queryBound).mp miss
    refine List.nodup_append.mpr ⟨unique, by simp, ?_⟩
    intro key member last inserted equal
    exact absent (by simpa [equal, List.mem_singleton.mp inserted] using member)

/-- The first match is unchanged by append, including all later growth. -/
theorem find_stable (entries later : Catalog) (query : Signature) (index : Nat)
    (hit : find entries query = some index) : find (entries ++ later) query = some index := by
  simp [find, show entries.findIdx? (keyMatches query) = some index from hit]

theorem intern_idempotent (entries : Catalog) (query : Signature)
    (queryBound : query.wellSized) :
    intern (intern entries query).2 query = intern entries query := by
  unfold intern
  match h : find entries query with
  | some i => simp [h]
  | none =>
    have self : keyMatches query query = true := (matches_iff _ _ queryBound queryBound).mpr rfl
    have appended : find (entries ++ [query]) query = some entries.length := by
      have miss : entries.findIdx? (keyMatches query) = none := h
      simp [find, miss, self]
    simp [appended]

def internAll (entries : Catalog) : List Signature → Catalog
  | [] => entries
  | key :: rest => internAll (intern entries key).2 rest

def typeBase : Nat := 0x60000000
def typeLimit : Nat := 0x80000000
def maxCount : Nat := typeLimit - typeBase

def typeWord (index : Nat) : Word := UInt32.ofNat (typeBase + index)

def typeIndex (word : Word) : Option Nat :=
  if typeBase ≤ word.toNat && word.toNat < typeLimit then some (word.toNat - typeBase) else none

theorem typeIndex_typeWord (index : Nat) (fits : index < maxCount) :
    typeIndex (typeWord index) = some index := by
  unfold maxCount typeLimit typeBase at fits
  have bounded : 0x60000000 + index < 4294967296 := by omega
  have lower : (0x60000000 : Nat) ≤ 0x60000000 + index := by omega
  have upper : 0x60000000 + index < 0x80000000 := by omega
  unfold typeIndex typeWord typeBase typeLimit
  rw [UInt32.toNat_ofNat_of_lt' bounded]
  simp [lower, upper]

def signatureAt (entries : Catalog) (word : Word) : Option Signature :=
  (typeIndex word).bind fun index => entries[index]?

theorem intern_typeWord_reads (entries : Catalog) (query : Signature)
    (valid : ∀ key ∈ entries, key.wellSized) (queryBound : query.wellSized)
    (space : entries.length < maxCount) :
    signatureAt (intern entries query).2 (typeWord (intern entries query).1) = some query := by
  have encoded : (intern entries query).1 < maxCount := by
    unfold intern
    split
    · next index hit =>
      obtain ⟨inside, _, _⟩ := List.findIdx?_eq_some_iff_getElem.mp hit
      exact Nat.lt_trans inside space
    · exact space
  simpa [signatureAt, typeIndex_typeWord _ encoded] using intern_reads entries query valid queryBound

theorem typeWord_inj (left right : Nat) (leftFits : left < maxCount) (rightFits : right < maxCount)
    (same : typeWord left = typeWord right) : left = right := by
  have equal := congrArg typeIndex same
  simpa [typeIndex_typeWord left leftFits, typeIndex_typeWord right rightFits] using equal

/-- Decoder for a descriptor word at a given physical index base. -/
def descriptorWord (backing : List Word) (base : Nat) (ty : Word) (offset : Nat) : Option Word := do
  let index ← typeIndex ty
  let pointer ← backing[base + index]?
  backing[pointer.toNat + offset]?

/-- A live index entry and its coherent, allocated descriptor prefix. -/
def Stores (backing : List Word) (base index : Nat) (signature : Signature) : Prop :=
  ∃ pointer : Word, backing[base + index]? = some pointer ∧
    ∀ offset, offset < signature.words.length →
      backing[pointer.toNat + offset]? = signature.words[offset]?

theorem descriptorWord_exact (backing : List Word) (base index offset : Nat) (signature : Signature)
    (allocated : Stores backing base index signature) (fits : index < maxCount)
    (field : offset < signature.words.length) :
    descriptorWord backing base (typeWord index) offset = signature.words[offset]? := by
  obtain ⟨pointer, cell, words⟩ := allocated
  simp [descriptorWord, typeIndex_typeWord _ fits, cell, words _ field]

theorem descriptor_access (backing : List Word) (base index : Nat) (signature : Signature)
    (allocated : Stores backing base index signature) (fits : index < maxCount) :
    descriptorWord backing base (typeWord index) 0 = some (UInt32.ofNat signature.parameters.length) ∧
    descriptorWord backing base (typeWord index) 1 = some signature.result ∧
    descriptorWord backing base (typeWord index) 2 = some signature.flags ∧
    ∀ ordinal (live : ordinal < signature.parameters.length),
      descriptorWord backing base (typeWord index) (3 + ordinal) = some signature.parameters[ordinal] := by
  have prefixLength : signature.words.length = 3 + signature.parameters.length := by
    simp [Signature.words]
    omega
  refine ⟨?_, ?_, ?_, ?_⟩
  · exact (descriptorWord_exact _ _ _ _ _ allocated fits (by omega)).trans signature.arity_word
  · exact (descriptorWord_exact _ _ _ _ _ allocated fits (by omega)).trans signature.result_word
  · exact (descriptorWord_exact _ _ _ _ _ allocated fits (by omega)).trans signature.flags_word
  · intro ordinal live
    rw [descriptorWord_exact _ _ _ _ _ allocated fits (by omega), signature.parameter_word]
    simp [live]

/-- Append the copied live pointer words and zero-initialized spare cells.
Previously allocated descriptor words and inactive indices remain in backing. -/
def growBacking (backing : List Word) (old count capacity : Nat) : List Word :=
  let enlarged := if capacity = 0 then 16 else 2 * capacity
  backing ++ ((backing.drop old).take count ++ List.replicate (enlarged - count) 0)

theorem grow_preserves_backing (backing : List Word) (old count capacity position : Nat)
    (allocated : position < backing.length) :
    (growBacking backing old count capacity)[position]? = backing[position]? :=
  List.getElem?_append_left allocated

theorem grow_copies_live_pointer (backing : List Word) (old count capacity position : Nat)
    (allocated : old + count ≤ backing.length) (live : position < count) :
    (growBacking backing old count capacity)[backing.length + position]? = backing[old + position]? := by
  rw [growBacking, List.getElem?_append_right (by omega)]
  simp only [Nat.add_sub_cancel_left]
  rw [List.getElem?_append_left, List.getElem?_take_of_lt live, List.getElem?_drop]
  simp only [List.length_take, List.length_drop]
  omega

/-- Both indirections after growth resolve to the original words. Descriptor
addresses are stable because only a copy of the index is appended. -/
theorem grow_preserves_descriptor (backing : List Word) (old count capacity index : Nat)
    (signature : Signature) (allocated : Stores backing old index signature)
    (oldIndex : old + count ≤ backing.length) (live : index < count) :
    Stores (growBacking backing old count capacity) backing.length index signature := by
  obtain ⟨pointer, cell, words⟩ := allocated
  refine ⟨pointer, (grow_copies_live_pointer _ _ _ _ _ oldIndex live).trans cell, ?_⟩
  intro offset inside
  obtain ⟨present, _⟩ := List.getElem?_eq_some_iff.mp (by simpa [inside] using words offset inside)
  rw [grow_preserves_backing _ _ _ _ _ present, words offset inside]

theorem grow_has_spare (count capacity : Nat) (full : count = capacity) (fits : capacity < 2147483648) :
    count < (if capacity = 0 then 16 else 2 * capacity) ∧
      (if capacity = 0 then 16 else 2 * capacity) < 4294967296 := by
  split <;> omega

def requiresUnsafe (signature : Signature) : Bool :=
  (signature.flags &&& 1) != 0

def checkIndirect (signature : Signature) (unsafeContext : Bool) (tokens : List Token) :
    Except Reject (List Argument × Word × List Token) :=
  if requiresUnsafe signature && !unsafeContext then .error .signature else
    (CallSignature.checkArguments signature.parameters tokens).map fun (args, rest) =>
      (args, signature.result, rest)

theorem checkIndirect_sound (signature : Signature) (unsafeContext : Bool) (tokens : List Token)
    (args : List Argument) (result : Word) (rest : List Token)
    (accepted : checkIndirect signature unsafeContext tokens = .ok (args, result, rest)) :
    args.map Argument.type = signature.parameters ∧ args.length = signature.parameters.length ∧
    result = signature.result ∧ (requiresUnsafe signature = true → unsafeContext = true) ∧
      ∀ value ∈ args, 1 < value.node := by
  unfold checkIndirect at accepted
  split at accepted
  next => contradiction
  next permitted =>
    cases h : CallSignature.checkArguments signature.parameters tokens with
    | error err => simp [h, Except.map] at accepted
    | ok pair =>
      obtain ⟨parsed, tail⟩ := pair
      have same : parsed = args ∧ signature.result = result ∧ tail = rest := by
        simpa [h, Except.map] using accepted
      rcases same with ⟨rfl, rfl, rfl⟩
      obtain ⟨types, nodes, _⟩ := CallSignature.checkArguments_sound _ _ _ _ h
      refine ⟨types, by simpa using congrArg List.length types, rfl, ?_, nodes⟩
      intro unsafeFlag
      cases unsafeContext <;> simp_all

structure AddressOperand where
  argument : Argument
  bits : UInt64

/-- The unsafe raw-address conversion checks the source tag and that the
destination descriptor exists. The fresh or reused SSA node for a
representation-preserving rebrand is supplied by the caller. -/
def fromAddress (entries : Catalog) (unsafeContext : Bool) (usize target : Word)
    (address : AddressOperand) (rebrandedNode : Word) : Option AddressOperand :=
  if unsafeContext && address.argument.fits usize && (signatureAt entries target).isSome then
    some ⟨⟨rebrandedNode, target⟩, address.bits⟩
  else none

theorem fromAddress_sound (entries : Catalog) (unsafeContext : Bool) (usize target : Word)
    (address pointer : AddressOperand) (rebrandedNode : Word)
    (accepted : fromAddress entries unsafeContext usize target address rebrandedNode = some pointer) :
    unsafeContext = true ∧ address.argument.type = usize ∧ 1 < address.argument.node ∧
      pointer.bits = address.bits ∧ pointer.argument.type = target ∧
      ∃ signature, signatureAt entries target = some signature := by
  unfold fromAddress at accepted
  split at accepted
  next good =>
    have same := Option.some.inj accepted
    subst pointer
    obtain ⟨⟨scope, valid, tag⟩, live⟩ :
      (unsafeContext = true ∧ (1 < address.argument.node ∧ address.argument.type = usize)) ∧
      (signatureAt entries target).isSome = true := by simpa [Argument.fits] using good
    refine ⟨scope, tag, valid, rfl, rfl, ?_⟩
    cases h : signatureAt entries target with
    | none => simp [h] at live
    | some key => exact ⟨key, rfl⟩
  next => contradiction

inductive Target where
  | x86_64
  | aarch64
  | riscv64
  | wasm32
  deriving DecidableEq, Repr

inductive PointerLowering where
  | nativeIndirect
  | rejected
  deriving DecidableEq, Repr

/-- Function-pointer operations require a native target. The Wasm backend
has no indirect function table for these operations. Layout of the pointer
type by itself is separate from the operation gate. -/
def indirectLowering : Target → PointerLowering
  | .wasm32 => .rejected
  | .x86_64 | .aarch64 | .riscv64 => .nativeIndirect

theorem indirectLowering_native (target : Target) :
    indirectLowering target = .nativeIndirect ↔ target ≠ .wasm32 := by
  cases target <;> simp [indirectLowering]

/-- Check the target and live signature before checking supplied expressions. -/
def invoke (target : Target) (entries : Catalog) (callee : Argument) (unsafeContext : Bool)
    (tokens : List Token) : Except Reject (List Argument × Word × List Token) :=
  match indirectLowering target, signatureAt entries callee.type with
  | .nativeIndirect, some key => checkIndirect key unsafeContext tokens
  | _, _ => .error .signature

theorem invoke_sound (target : Target) (entries : Catalog) (callee : Argument) (unsafeContext : Bool)
    (tokens : List Token) (args : List Argument) (result : Word) (rest : List Token)
    (accepted : invoke target entries callee unsafeContext tokens = .ok (args, result, rest)) :
    target ≠ .wasm32 ∧ ∃ signature, signatureAt entries callee.type = some signature ∧
      args.map Argument.type = signature.parameters ∧ args.length = signature.parameters.length ∧
      result = signature.result ∧ (requiresUnsafe signature = true → unsafeContext = true) := by
  cases lowering : indirectLowering target with
  | rejected => simp [invoke, lowering] at accepted
  | nativeIndirect =>
    cases ready : signatureAt entries callee.type with
    | none => simp [invoke, lowering, ready] at accepted
    | some signature =>
      obtain ⟨types, length, resultType, permission, _⟩ :=
        checkIndirect_sound signature unsafeContext tokens args result rest
          (by simpa [invoke, lowering, ready] using accepted)
      exact ⟨(indirectLowering_native target).mp lowering, signature, rfl, types, length, resultType, permission⟩

end Dewdrop.FnPointerSignature
