-- Wave A Negative 3: `attribute [irreducible]` must block `rfl` unfolding under `--prove-strict` (exit 4)
def hiddenSecret : Nat := 77
attribute [irreducible] hiddenSecret

theorem leakSecret : hiddenSecret = 77 := rfl
