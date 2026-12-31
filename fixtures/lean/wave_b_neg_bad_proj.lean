-- Wave B Negative Fixture 3:
-- A dotted record projection whose field is not declared on any struct/class MUST fail closed.

theorem bad_record_proj (x : GhostRecord.NonExistentField) : 1 + 1 = 2 := by rfl
