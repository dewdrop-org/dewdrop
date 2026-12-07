import Dewdrop.SourceNameHash

namespace Dewdrop.KeywordDispatch

open ScalarTapeDump (foldFingerprint)
open SourceNameHash (offsetBasis)

/-- A candidate word has a precomputed FNV-1a key and an exact ASCII spelling. -/
structure Candidate where
  spelling : String
  key : UInt64
  deriving DecidableEq

def keyOf (bytes : List UInt8) : UInt64 := foldFingerprint offsetBasis bytes

def accepts (candidate : Candidate) (token : List UInt8) : Bool :=
  keyOf token == candidate.key && token == candidate.spelling.toUTF8.data.toList

theorem accepts_iff (candidate : Candidate) (token : List UInt8)
    (correct : candidate.key = keyOf candidate.spelling.toUTF8.data.toList) :
    accepts candidate token = true ↔ token = candidate.spelling.toUTF8.data.toList := by
  simp only [accepts, Bool.and_eq_true, beq_iff_eq]
  exact ⟨And.right, fun same => ⟨by rw [same, correct], same⟩⟩

/-- Correct keyword dispatch needs no assumption about the hash of any other spelling. -/
theorem classify_exact (candidates : List Candidate) (token : List UInt8)
    (correct : ∀ c ∈ candidates, c.key = keyOf c.spelling.toUTF8.data.toList) :
    candidates.find? (fun c => accepts c token) =
      candidates.find? (fun c => token == c.spelling.toUTF8.data.toList) := by
  induction candidates with
  | nil => rfl
  | cons c rest ih =>
    have same : accepts c token = (token == c.spelling.toUTF8.data.toList) := by
      apply Bool.eq_iff_iff.mpr
      simpa using accepts_iff c token (correct c (by simp))
    simp only [List.find?_cons, same]
    rw [ih (fun x hx => correct x (List.mem_cons_of_mem _ hx))]

end Dewdrop.KeywordDispatch
