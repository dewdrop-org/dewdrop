import Dewdrop.SourceNameHash

namespace Dewdrop.QuotedSymbol

open SourceWindow (Byte Buffer)
open SourceNameHash (rangeBytes)
open ScalarTapeDump (foldFingerprint)

/-!
Quoted branch of `host_name_extent`, `raw_symbol_hash64`, and
`raw_symbol_matches_source` in the self-hosted compiler. `quotedByte` models
the successful `u32_pair(byte,next)` and the failed escape sentinel in
`quoted_byte`. Cursor arithmetic uses natural numbers. The public quote
check supplies the U32 exclusive stop bound, and candidate spans have an
explicit bound. The source byte functions represent immutable scanner bytes
at the modeled offsets. This model assumes that the scanner supplied the
token's span and establishes the byte semantics of probing a candidate.
Provision of source bytes, declaration-table storage, and platform symbol
linkage are separate obligations.
-/

def hexDigit (byte : Byte) : Option Nat :=
  let n := byte.toNat
  if 48 ≤ n ∧ n ≤ 57 then some (n - 48)
  else
    let lower := n ||| 32
    if 97 ≤ lower ∧ lower ≤ 102 then some (lower - 97 + 10) else none

theorem hexDigit_lt {byte : Byte} {digit : Nat} (parsed : hexDigit byte = some digit) :
    digit < 16 := by
  simp only [hexDigit] at parsed
  split at parsed
  · injection parsed
    omega
  · split at parsed
    · injection parsed
      omega
    · contradiction

def escapedByte (byte : Byte) : Option Byte :=
  match byte.toNat with
  | 110 => some 10
  | 114 => some 13
  | 116 => some 9
  | 48 => some 0
  | 92 => some 92
  | 34 => some 34
  | 39 => some 39
  | _ => none

/-- Parse a raw byte or a two-byte or four-byte escape. The caller uses this
step only while there are bytes inside the quotes. -/
def quotedByte (source : Buffer) (cursor limit : Nat) : Option (Byte × Nat) :=
  if limit ≤ cursor then none
  else
    let raw := source cursor
    if raw ≠ 92 then some (raw, cursor + 1)
    else if limit - cursor < 2 then none
    else
      let escaped := source (cursor + 1)
      if escaped = 120 then
        if limit - cursor < 4 then none
        else
          match hexDigit (source (cursor + 2)), hexDigit (source (cursor + 3)) with
          | some high, some low => some (UInt8.ofNat (high * 16 + low), cursor + 4)
          | _, _ => none
      else (escapedByte escaped).map (fun byte => (byte, cursor + 2))

theorem quotedByte_progress {source : Buffer} {cursor limit next : Nat} {byte : Byte}
    (parsed : quotedByte source cursor limit = some (byte, next)) :
    cursor < next ∧ next ≤ limit ∧ (next = cursor + 1 ∨ next = cursor + 2 ∨ next = cursor + 4) := by
  simp only [quotedByte] at parsed
  split at parsed
  · contradiction
  · split at parsed
    · have cursorEq := congrArg Prod.snd (Option.some.inj parsed)
      dsimp only at cursorEq
      omega
    · split at parsed
      · contradiction
      · split at parsed
        · split at parsed
          · contradiction
          · split at parsed
            · have cursorEq := congrArg Prod.snd (Option.some.inj parsed)
              dsimp only at cursorEq
              omega
            · contradiction
        · cases decoded : escapedByte (source (cursor + 1)) with
          | none => simp [decoded] at parsed
          | some result =>
            have pair : result = byte ∧ cursor + 2 = next := by simpa [decoded] using parsed
            omega

theorem quotedByte_cursor_word_exact {source : Buffer} {cursor limit next : Nat} {byte : Byte}
    (parsed : quotedByte source cursor limit = some (byte, next)) (limitFits : limit < 2 ^ 32) :
    (BitVec.ofNat 32 cursor + BitVec.ofNat 32 (next - cursor)).toNat = next := by
  have advances := quotedByte_progress parsed
  have atNext : cursor + (next - cursor) = next := by omega
  rw [SourceNameHash.chunk_position_word_exact (by omega : cursor + (next - cursor) ≤ limit)
    limitFits, atNext]

/-- The hexadecimal payload is an exact byte, so the conversion to UInt8
neither narrows a valid payload nor changes its value. -/
theorem hex_payload_exact {hiByte loByte : Byte} {high low : Nat}
    (hi : hexDigit hiByte = some high) (lo : hexDigit loByte = some low) :
    (UInt8.ofNat (high * 16 + low)).toNat = high * 16 + low := by
  have hiBound := hexDigit_lt hi
  have loBound := hexDigit_lt lo
  rw [UInt8.toNat_ofNat']
  exact Nat.mod_eq_of_lt (by omega)

structure Utf8State where
  remaining : Nat := 0
  lower : Nat := 128
  upper : Nat := 191
  deriving DecidableEq

def initialUtf8 : Utf8State := {}

def checkUtf8Byte (state : Utf8State) (byte : Byte) : Option Utf8State :=
  let value := byte.toNat
  if value = 0 then none
  else if state.remaining = 0 then
    if value < 128 then some state
    else if 194 ≤ value ∧ value ≤ 223 then some { state with remaining := 1 }
    else if value = 224 then some { state with remaining := 2, lower := 160 }
    else if (225 ≤ value ∧ value ≤ 236) ∨ (238 ≤ value ∧ value ≤ 239) then
      some { state with remaining := 2 }
    else if value = 237 then some { state with remaining := 2, upper := 159 }
    else if value = 240 then some { state with remaining := 3, lower := 144 }
    else if 241 ≤ value ∧ value ≤ 243 then some { state with remaining := 3 }
    else if value = 244 then some { state with remaining := 3, upper := 143 }
    else none
  else if state.lower ≤ value ∧ value ≤ state.upper then
    some ⟨state.remaining - 1, 128, 191⟩
  else none

/-- Acceptance by the host-name UTF-8 byte state machine, including its
decoded-NUL check and the requirement to finish a pending sequence. -/
inductive AcceptsUtf8 : Utf8State → List Byte → Prop where
  | done {state} : state.remaining = 0 → AcceptsUtf8 state []
  | next {state after byte rest} : checkUtf8Byte state byte = some after →
      AcceptsUtf8 after rest → AcceptsUtf8 state (byte :: rest)

theorem AcceptsUtf8.no_nul {state : Utf8State} {bytes : List Byte} (accepted : AcceptsUtf8 state bytes) :
    (0 : Byte) ∉ bytes := by
  induction accepted with
  | done => simp
  | next checked _ nextValid =>
    intro member
    rcases List.mem_cons.mp member with zero | rest
    · simp [← zero, checkUtf8Byte] at checked
    · exact nextValid rest

inductive Decodes (source : Buffer) (limit : Nat) : Nat → List Byte → Prop where
  | done : Decodes source limit limit []
  | next {cursor after byte rest} : quotedByte source cursor limit = some (byte, after) →
      Decodes source limit after rest → Decodes source limit cursor (byte :: rest)

theorem Decodes.length_le {source : Buffer} {cursor limit : Nat} {decoded : List Byte}
    (valid : Decodes source limit cursor decoded) : decoded.length ≤ limit - cursor := by
  induction valid with
  | done => simp
  | next parsed _ ih =>
    have advances := quotedByte_progress parsed
    simp only [List.length_cons]
    omega

/-- Fuel bounds the number of byte-decoding iterations. The result counts
decoded bytes, rather than the source bytes consumed by escapes. -/
def extentWalk (source : Buffer) (limit : Nat) : Nat → Nat → Utf8State → Option Nat
  | 0, cursor, state =>
    if cursor = limit ∧ state.remaining = 0 then some 0 else none
  | fuel + 1, cursor, state =>
    if cursor = limit then
      if state.remaining = 0 then some 0 else none
    else
      match quotedByte source cursor limit with
      | none => none
      | some (byte, after) =>
        match checkUtf8Byte state byte with
        | none => none
        | some checked => (extentWalk source limit fuel after checked).map Nat.succ

theorem extentWalk_sound {source : Buffer} {limit fuel cursor : Nat} {state : Utf8State} {extent : Nat}
    (accepted : extentWalk source limit fuel cursor state = some extent) :
    ∃ decoded, Decodes source limit cursor decoded ∧
      AcceptsUtf8 state decoded ∧ decoded.length = extent := by
  induction fuel generalizing cursor state extent with
  | zero =>
    by_cases done : cursor = limit ∧ state.remaining = 0
    · have zero : 0 = extent := by simpa [extentWalk, done] using accepted
      obtain ⟨rfl, complete⟩ := done
      exact ⟨[], .done, .done complete, zero⟩
    · simp [extentWalk, done] at accepted
  | succ fuel ih =>
    by_cases done : cursor = limit
    · subst cursor
      by_cases complete : state.remaining = 0
      · have zero : 0 = extent := by simpa [extentWalk, complete] using accepted
        exact ⟨[], .done, .done complete, zero⟩
      · simp [extentWalk, complete] at accepted
    · cases parsed : quotedByte source cursor limit with
      | none => simp [extentWalk, done, parsed] at accepted
      | some read =>
        obtain ⟨byte, after⟩ := read
        cases checked : checkUtf8Byte state byte with
        | none => simp [extentWalk, done, parsed, checked] at accepted
        | some nextState =>
          cases walked : extentWalk source limit fuel after nextState with
          | none => simp [extentWalk, done, parsed, checked, walked] at accepted
          | some restCount =>
            have count : restCount + 1 = extent := by
              simpa [extentWalk, done, parsed, checked, walked] using accepted
            obtain ⟨rest, bytes, utf8, size⟩ := ih walked
            exact ⟨byte :: rest, .next parsed bytes, .next checked utf8, by simp [size, count]⟩

theorem extentWalk_eq_count {source : Buffer} {limit fuel cursor : Nat} {state : Utf8State} {bytes : List Byte}
    (decoded : Decodes source limit cursor bytes) (utf8 : AcceptsUtf8 state bytes)
    (enough : bytes.length ≤ fuel) :
    extentWalk source limit fuel cursor state = some bytes.length := by
  induction decoded generalizing fuel state with
  | done =>
    cases utf8 with
    | done complete =>
      cases fuel <;> simp [extentWalk, complete]
  | @next cursor after byte tail parsed _ ih =>
    have advances := quotedByte_progress parsed
    have pending : cursor ≠ limit := by omega
    cases utf8 with
    | next checked rest =>
      cases fuel with
      | zero => simp at enough
      | succ fuel =>
        simp only [List.length_cons, Nat.succ_le_succ_iff] at enough
        simp [extentWalk, pending, parsed, checked, ih rest enough]

def QuotedBounds (source : Buffer) (first stop : Nat) : Prop :=
  first + 2 ≤ stop ∧ stop < 2 ^ 32 ∧ source first = 34 ∧ source (stop - 1) = 34

instance (source : Buffer) (first stop : Nat) : Decidable (QuotedBounds source first stop) :=
  inferInstanceAs (Decidable
    (first + 2 ≤ stop ∧ stop < 2 ^ 32 ∧ source first = 34 ∧ source (stop - 1) = 34))

/-- The quoted case of the host extent check. None represents U32_MAX.
The scanner's cursor and count fit a word under the explicit stop bound. -/
def hostNameExtent (source : Buffer) (first stop : Nat) : Option Nat :=
  if QuotedBounds source first stop then
    (extentWalk source (stop - 1) (stop - 1 - (first + 1)) (first + 1) initialUtf8).filter (· != 0)
  else none

theorem hostNameExtent_sound {source : Buffer} {first stop extent : Nat}
    (accepted : hostNameExtent source first stop = some extent) :
    ∃ decoded,
      QuotedBounds source first stop ∧ Decodes source (stop - 1) (first + 1) decoded ∧
      AcceptsUtf8 initialUtf8 decoded ∧ decoded.length = extent ∧ 0 < extent ∧ extent < 2 ^ 32 := by
  unfold hostNameExtent at accepted
  split at accepted
  · rename_i bounds
    cases walked : extentWalk source (stop - 1) (stop - 1 - (first + 1)) (first + 1) initialUtf8 with
    | none => simp [walked] at accepted
    | some count =>
      obtain ⟨equal, nonzero⟩ : count = extent ∧ extent ≠ 0 := by simpa [walked] using accepted
      obtain ⟨decoded, correct, utf8, sized⟩ := extentWalk_sound walked
      have fits := correct.length_le
      have word := bounds.2.1
      exact ⟨decoded, bounds, correct, utf8, sized.trans equal, by omega, by omega⟩
  · contradiction

theorem hostNameExtent_eq_count {source : Buffer} {first stop : Nat} {decoded : List Byte}
    (bounds : QuotedBounds source first stop)
    (valid : Decodes source (stop - 1) (first + 1) decoded)
    (utf8 : AcceptsUtf8 initialUtf8 decoded)
    (nonempty : decoded.length ≠ 0) :
    hostNameExtent source first stop = some decoded.length := by
  simp [hostNameExtent, bounds, extentWalk_eq_count valid utf8 valid.length_le, nonempty]

/-- The quoted hash loop, with an explicit error on input outside decoding's
successful domain. Production reaches only the successful case in the
refinement theorem. -/
def hashWalk (source : Buffer) (limit : Nat) : Nat → Nat → UInt64 → Option UInt64
  | 0, cursor, hash => if cursor = limit then some hash else none
  | fuel + 1, cursor, hash =>
    if cursor = limit then some hash
    else
      match quotedByte source cursor limit with
      | none => none
      | some (byte, after) => hashWalk source limit fuel after (SourceNameHash.step hash byte)

theorem hashWalk_eq_fold {source : Buffer} {cursor limit fuel : Nat} {bytes : List Byte}
    (valid : Decodes source limit cursor bytes) (enough : bytes.length ≤ fuel) (hash : UInt64) :
    hashWalk source limit fuel cursor hash = some (foldFingerprint hash bytes) := by
  induction valid generalizing fuel hash with
  | done => cases fuel <;> simp [hashWalk, foldFingerprint]
  | @next cursor after byte rest parsed _ ih =>
    have advances := quotedByte_progress parsed
    have pending : cursor < limit := by omega
    have cursorBefore := Nat.ne_of_lt pending
    cases fuel with
    | zero => simp at enough
    | succ fuel =>
      simp only [List.length_cons, Nat.succ_le_succ_iff] at enough
      rw [hashWalk, ite_eq_right cursorBefore, parsed]
      change hashWalk source limit fuel after (SourceNameHash.step hash byte) = _
      rw [ih enough]
      rfl

def rawSymbolHash (source : Buffer) (first stop : Nat) : Option UInt64 :=
  hashWalk source (stop - 1) (stop - 1 - (first + 1)) (first + 1) SourceNameHash.offsetBasis

/-- The quoted comparison consumes precisely the caller-supplied extent.
The extra failure case is unreachable on a validated quote. -/
def matchWalk (source : Buffer) (limit : Nat) : Nat → Nat → Nat → Bool
  | 0, _, _ => true
  | count + 1, cursor, name =>
    match quotedByte source cursor limit with
    | none => false
    | some (byte, after) => byte == source name && matchWalk source limit count after (name + 1)

theorem matchWalk_eq_bytes {source : Buffer} {cursor limit : Nat} {bytes : List Byte}
    (valid : Decodes source limit cursor bytes) (name : Nat) :
    matchWalk source limit bytes.length cursor name = true ↔
      rangeBytes source name bytes.length = bytes := by
  induction valid generalizing name with
  | done => simp [matchWalk, rangeBytes]
  | next parsed _ ih =>
    simp only [List.length_cons, matchWalk, parsed, Bool.and_eq_true, beq_iff_eq, rangeBytes,
      List.cons.injEq, ih]
    rw [eq_comm (a := source name)]

def rawSymbolMatches (source : Buffer) (first stop name extent : Nat) : Bool :=
  matchWalk source (stop - 1) extent (first + 1) name

/-- Hashing and the comparison consume exactly the byte sequence used by the
successful extent check, including bytes created by escape sequences. -/
theorem quoted_symbol_passes_agree {source : Buffer} {first stop extent : Nat}
    (accepted : hostNameExtent source first stop = some extent) :
    ∃ decoded, decoded.length = extent ∧
      rawSymbolHash source first stop = some (foldFingerprint SourceNameHash.offsetBasis decoded) ∧
      ∀ name, rawSymbolMatches source first stop name extent = true ↔
        rangeBytes source name extent = decoded := by
  obtain ⟨decoded, _, valid, _, sized, _, _⟩ := hostNameExtent_sound accepted
  refine ⟨decoded, sized, hashWalk_eq_fold valid valid.length_le _, ?_⟩
  intro name
  unfold rawSymbolMatches
  rw [← sized]
  exact matchWalk_eq_bytes valid name

/-- The quoted branch of the symbol table's candidate test. The declaration
span and caller extent are U32-valid and the test compares the full name. -/
def probeCandidate (source : Buffer) (first stop extent : Nat) (fingerprint : UInt64)
    (declFirst declStop : Nat) (storedHash : UInt64) : Bool :=
  storedHash == fingerprint && decide (declStop - declFirst = extent) &&
    rawSymbolMatches source first stop declFirst extent

private theorem rangeBytes_length (source : Buffer) (start count : Nat) :
    (rangeBytes source start count).length = count := by
  induction count generalizing start with
  | zero => rfl
  | succ count ih => simp [rangeBytes, ih]

/-- The comparison cursor's addition is exact for all reads accepted by the
candidate's extent check. -/
theorem candidate_read_address {declFirst declStop extent atByte : Nat}
    (declRange : declFirst ≤ declStop) (declFits : declStop < 2 ^ 32)
    (dimension : declStop - declFirst = extent) (inside : atByte < extent) :
    declFirst + atByte < declStop ∧
      (BitVec.ofNat 32 declFirst + BitVec.ofNat 32 atByte).toNat = declFirst + atByte := by
  have before : declFirst + atByte < declStop := by omega
  exact ⟨before, SourceNameHash.chunk_position_word_exact (Nat.le_of_lt before) declFits⟩

/-- For a successful extent and hash pass, the packed-table candidate
predicate agrees with the abstract identifier probe's predicate on the
candidate's full immutable name bytes. The result places no injectivity
requirement on FNV and permits an arbitrary stored fingerprint. -/
theorem probeCandidate_eq_spelling_filter {source : Buffer} {first stop extent : Nat} {hash : UInt64}
    (accepted : hostNameExtent source first stop = some extent)
    (fingerprinted : rawSymbolHash source first stop = some hash) :
    ∃ decoded, decoded.length = extent ∧ hash = foldFingerprint SourceNameHash.offsetBasis decoded ∧
      ∀ (declFirst declStop : Nat) (storedHash : UInt64),
        declFirst ≤ declStop → declStop < 2 ^ 32 →
        probeCandidate source first stop extent hash declFirst declStop storedHash =
          (storedHash == hash && rangeBytes source declFirst (declStop - declFirst) == decoded) := by
  obtain ⟨decoded, sized, computed, compared⟩ := quoted_symbol_passes_agree accepted
  refine ⟨decoded, sized, Option.some.inj (fingerprinted.symm.trans computed), ?_⟩
  intro declFirst declStop storedHash _ _
  apply Bool.eq_iff_iff.mpr
  simp only [probeCandidate, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq, and_assoc,
    compared declFirst]
  constructor
  · rintro ⟨hashMatch, dimension, bytesMatch⟩
    exact ⟨hashMatch, dimension.symm ▸ bytesMatch⟩
  · rintro ⟨hashMatch, bytesMatch⟩
    have dimension := congrArg List.length bytesMatch
    rw [rangeBytes_length, sized] at dimension
    exact ⟨hashMatch, dimension, dimension ▸ bytesMatch⟩

theorem probeCandidate_matches_spelling {source : Buffer} {first stop extent : Nat} {hash : UInt64}
    {declFirst declStop : Nat} {storedHash : UInt64}
    (accepted : hostNameExtent source first stop = some extent)
    (fingerprinted : rawSymbolHash source first stop = some hash)
    (declRange : declFirst ≤ declStop) (declFits : declStop < 2 ^ 32)
    (hit : probeCandidate source first stop extent hash declFirst declStop storedHash = true) :
    ∃ decoded,
      decoded.length = extent ∧ hash = foldFingerprint SourceNameHash.offsetBasis decoded ∧
        rangeBytes source declFirst (declStop - declFirst) = decoded := by
  obtain ⟨decoded, sized, computed, agrees⟩ := probeCandidate_eq_spelling_filter accepted fingerprinted
  rw [agrees declFirst declStop storedHash declRange declFits, Bool.and_eq_true, beq_iff_eq] at hit
  exact ⟨decoded, sized, computed, beq_iff_eq.mp hit.2⟩

end Dewdrop.QuotedSymbol
