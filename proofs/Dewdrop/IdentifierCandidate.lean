import Dewdrop.PackedSourceTable

/-! The occupied ordinary-name branch of `probe_symbol`. The symbol table
provides the occupied bucket and declaration row. Both cached hash words
filter candidates before any source comparison. The packed-name table and
source-window models establish exact byte comparison for the remaining
branches. Quoted names and selection of the next bucket have separate rules. -/
namespace Dewdrop.IdentifierCandidate

open SourceWindow (Corpus Word Buffer State Reply)
open SourceNameHash (immutableSpan)
open SourceNameEqual (CompareResult)
open PackedSourceTable (Decl Image Layout Sound)
open PackedSourceName (ModuleWords cappedNameEqual)

structure HashWords where
  low : Word
  high : Word

def splitHash (hash : UInt64) : HashWords :=
  ⟨hash.toBitVec.extractLsb' 0 32, hash.toBitVec.extractLsb' 32 32⟩

def hashMatches (stored : HashWords) (query : UInt64) : Bool :=
  stored.low == (splitHash query).low && stored.high == (splitHash query).high

theorem hash_matches_exact (stored query : UInt64) :
    hashMatches (splitHash stored) query = true ↔ stored = query := by
  constructor
  · intro hit
    simp only [hashMatches, Bool.and_eq_true, beq_iff_eq] at hit
    have assembled : (splitHash stored).high ++ (splitHash stored).low =
        (splitHash query).high ++ (splitHash query).low := by
      rw [hit.1, hit.2]
    apply UInt64.toBitVec_inj.mp
    simpa only [splitHash, BitVec.extractLsb'_append_extractLsb'] using assembled
  · rintro rfl
    simp [hashMatches]

private def whenHashMatches (stored : HashWords) (queryHash : UInt64) (state : State)
    (replies : List Reply) (compare : Unit → Option CompareResult) : Option CompareResult :=
  if hashMatches stored queryHash then compare () else some ⟨false, state, replies⟩

def hashIndex (layout : Layout) (bucket : Fin layout.capacity) : Word :=
  BitVec.ofNat 32 layout.hashBase + (BitVec.ofNat 32 bucket.val <<< (1 : Nat))

theorem hash_index_exact {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {cursor : Nat} {image : Image} (table : Sound sources layout decls cursor image)
    (bucket : Fin layout.capacity) :
    (hashIndex layout bucket).toNat = layout.hashBase + 2 * bucket.val ∧
      (hashIndex layout bucket + 1#32).toNat = layout.hashBase + 2 * bucket.val + 1 := by
  have before := (layout.insertion_below_table table.separated bucket.isLt).2
  have tableFits : layout.tableBase ≤ image.words := by
    have extent := table.separated.2
    have size := table.tail
    omega
  have wordFits := table.wordFits
  have hashFits : layout.hashBase < 2^32 := by omega
  have bucketFits : bucket.val < 2^32 := by omega
  have shiftFits : bucket.val * 2 < 2^32 := by omega
  have first : (hashIndex layout bucket).toNat = layout.hashBase + 2 * bucket.val := by
    simp only [hashIndex, BitVec.toNat_add, BitVec.toNat_ofNat, BitVec.toNat_shiftLeft,
      Nat.shiftLeft_eq, Nat.mod_eq_of_lt hashFits, Nat.mod_eq_of_lt bucketFits]
    change (layout.hashBase + (bucket.val * 2) % 2^32) % 2^32 = layout.hashBase + 2 * bucket.val
    rw [Nat.mod_eq_of_lt shiftFits, Nat.mod_eq_of_lt (by omega)]
    omega
  refine ⟨first, ?_⟩
  rw [BitVec.toNat_add, first]
  change (layout.hashBase + 2 * bucket.val + 1) % 2^32 = _
  exact Nat.mod_eq_of_lt (by omega)

def loadHash (layout : Layout) (image : Image) (bucket : Fin layout.capacity) : HashWords :=
  let index := hashIndex layout bucket
  ⟨image.wordAt index.toNat, image.wordAt (index + 1#32).toNat⟩

def packedIndex (layout : Layout) (ordinal : Fin layout.count) : Word :=
  let packedOffsets := BitVec.ofNat 32 layout.hashBase + (BitVec.ofNat 32 layout.capacity <<< (1 : Nat))
  let declaration := BitVec.ofNat 32 (PackedSourceTable.row ordinal)
  packedOffsets + ((declaration - 2#32) / 23#32)

/-- Test a single occupied slot in the unquoted branch. On a hash miss the
scanner state and reply stream are returned unchanged. -/
def probe (sources : Corpus) (layout : Layout) (image : Image) (bucket : Fin layout.capacity)
    (ordinal : Fin layout.count) (decl : Decl) (query queryStop : Word) (queryHash : UInt64)
    (windows : State) (replies : List Reply) : Option CompareResult :=
  whenHashMatches (loadHash layout image bucket) queryHash windows replies fun _ =>
    let word := image.wordAt (packedIndex layout ordinal).toNat
    cappedNameEqual sources image.view word query queryStop decl.first decl.stop windows replies
      (image.spelling word.toNat)

/-- For any fingerprint function, a valid occupied ordinary candidate hits
exactly when the immutable spellings agree. The two physical hash words and
the packed offset come from the same current module image. For production,
instantiate `fingerprint` with the FNV fold from `SourceNameHash.hash64_exact`. -/
theorem probe_exact {sources : Corpus} {layout : Layout} {decls : Fin layout.count → Decl}
    {cursor : Nat} {image : Image} {bucket : Fin layout.capacity} {i : Fin layout.count}
    {query queryStop : Word} {queryHash : UInt64} {windows : State} {replies : List Reply}
    (table : Sound sources layout decls cursor image)
    (processed : i.val < cursor) (ordinary : (decls i).special = false) (valid : (decls i).Valid sources)
    (queryOrdered : query ≤ queryStop) (queryFits : queryStop.toNat ≤ sources.lastStop)
    (wellFormed : sources.WellFormed) (windowSound : windows.Sound sources)
    (fingerprint : List UInt8 → UInt64)
    (stored : loadHash layout image bucket =
      splitHash (fingerprint (immutableSpan sources (decls i).first.toNat (decls i).stop.toNat)))
    (queried : queryHash = fingerprint (immutableSpan sources query.toNat queryStop.toNat))
    (longReady : queryStop - query = (decls i).count → 64 < (decls i).count.toNat →
      SourceNameEqual.SpanPlan sources query.toNat (decls i).first.toNat (decls i).count.toNat 0 windows replies)
    (shortReady : queryStop - query = (decls i).count → (decls i).count ≠ 0 →
      query ≠ (decls i).first → (decls i).count.toNat ≤ 64 →
      PackedSourceName.CompareReady sources query (decls i).count
        (image.spelling (image.wordAt (layout.slot i)).toNat) windows replies) :
    ∃ result, probe sources layout image bucket i (decls i) query queryStop queryHash windows replies =
      some result ∧ result.state.Sound sources ∧
      (result.equal = true ↔ immutableSpan sources query.toNat queryStop.toNat =
        immutableSpan sources (decls i).first.toNat (decls i).stop.toNat) := by
  by_cases hit : hashMatches (loadHash layout image bucket) queryHash = true
  · obtain ⟨result, ran, sound, exact⟩ :=
      table.probe_exact (i := i) processed ordinary valid queryOrdered queryFits
        wellFormed windowSound longReady shortReady
    have index : (packedIndex layout i).toNat = layout.slot i := table.slot_word_exact i
    exact ⟨result, by simpa only [probe, whenHashMatches, hit, ↓reduceIte, index] using ran,
      sound, exact⟩
  · have different : immutableSpan sources query.toNat queryStop.toNat ≠
        immutableSpan sources (decls i).first.toNat (decls i).stop.toNat := by
      intro equal
      apply hit
      rw [stored, queried, equal]
      exact (hash_matches_exact _ _).mpr rfl
    exact ⟨⟨false, windows, replies⟩, by simp [probe, whenHashMatches, hit],
      windowSound, by simp [different]⟩

private def capTrial (count : Word) (different hasBacking : Bool) : Option Bool :=
  let source : Corpus := .last ⟨0, 2 * count.toNat, .embedded,
    fun i => if different && i == count.toNat - 1 then 98 else 97⟩
  let module : ModuleWords := if hasBacking then ⟨0, 16, true⟩ else ⟨0, 0, false⟩
  let hash : UInt64 := 0x123456789abcdef0
  (whenHashMatches (splitHash hash) hash State.initial [] fun _ =>
    cappedNameEqual source module 0 0 count count (count + count) State.initial [] (fun _ => 97)).map
      (·.equal)

/-- At 64 bytes use the sixteen-word packed view, including for a collision
whose spelling differs only at the final byte. -/
theorem exactly_at_cap :
    capTrial 64 false true = some true ∧ capTrial 64 true true = some false ∧
      capTrial 64 false false = none := by
  decide +kernel

/-- At 65 bytes the comparison uses the declaration source even though the
trial has no valid packed view. The same full-hash collision misses. -/
theorem exactly_above_cap :
    capTrial 65 false false = some true ∧ capTrial 65 true false = some false := by
  decide +kernel

/-- A miss in either hash half leaves the comparator uncalled. -/
theorem either_half_miss :
    (whenHashMatches (splitHash 0x123456789abcdef0) 0x123456799abcdef0
      State.initial [] (fun _ => none)).map (·.equal) = some false ∧
    (whenHashMatches (splitHash 0x123456789abcdef0) 0x123456789abcdef1
      State.initial [] (fun _ => none)).map (·.equal) = some false := by
  decide +kernel

/-- Equal source positions with equal lengths accept even without a packed
view. Source position alone cannot accept a length mismatch. -/
theorem equal_position_requires_equal_length :
    let source : Corpus := .last ⟨0, 65, .embedded, fun _ => 97⟩
    let module : ModuleWords := ⟨0, 0, false⟩
    (cappedNameEqual source module 0 0 64 0 64 State.initial [] (fun _ => 0)).map
      (·.equal) = some true ∧
    (cappedNameEqual source module 0 0 65 0 64 State.initial [] (fun _ => 0)).map
      (·.equal) = some false := by
  decide +kernel

end Dewdrop.IdentifierCandidate
