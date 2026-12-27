-- Wave 8 Adversarial Negative 3: Unfolding an `opaque` definition by `rfl` MUST fail closed!
opaque secretVal : Nat := 42
theorem leak_secret : secretVal = 42 := rfl
