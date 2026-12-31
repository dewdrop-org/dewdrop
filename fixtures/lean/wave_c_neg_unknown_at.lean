-- Wave C Negative Fixture: explicit `@fn` referencing an unknown symbol MUST fail closed.

def bad_at : Nat := @nonexistent_wave_c_fn 1
