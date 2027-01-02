-- B09 regression: trivial Lean program must build, prove, and run cleanly
-- under both `--opt=debug --prove-strict` and `--opt=release --prove-strict`.

theorem b09_one_plus_one : 1 + 1 = 2 := by rfl

def main : UInt32 := 0
