-- Formal Verification Benchmark 28 (Leaner Lists): List length & reverse involution
-- Mirrors Uncharted-Intelligence/leaner examples/first-steps/lists.lean
example : [1, 2, 3].length = 3 := rfl

theorem reverse_twice (xs : List Nat) : xs.reverse.reverse = xs := by simp
