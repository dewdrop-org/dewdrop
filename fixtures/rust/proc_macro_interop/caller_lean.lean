-- 6-Language Proc-Macro Interop — Lean 4 Side
-- Calls Rust proc-macro-generated functions directly at compile time.

def lean_pm_check (x : Int64) : Int64 :=
  compute_base_doubled x + scale_by_7 6
