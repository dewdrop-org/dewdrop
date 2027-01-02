-- Issue #295 B03 Negative: equality between Bool and Int -> MUST fail
theorem b03_bad_eq : (true : Bool) = (1 : Int) := by rfl
