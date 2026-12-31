-- Issue #258 NEGATIVE: heterogeneous list literal `[1, "a"]` must be rejected
def bad : List Nat := [1, "a"]
