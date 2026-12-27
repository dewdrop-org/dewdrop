-- 6-Language Cargo Crate Interop — Lean 4 Side
-- Calls Cargo crate `cargo-hash` public functions directly at compile time.

def lean_cargo_hash_check (x : UInt64) : UInt64 :=
  cargo_hash__mix_scalar x

def lean_cargo_bonus (dummy : UInt32) : UInt32 :=
  cargo_hash__feature_bonus + dummy
