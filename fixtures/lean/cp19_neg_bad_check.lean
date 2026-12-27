-- Phase 5 Negative Fixture: Ill-typed `#check` command
-- MUST fail closed (exit 4) when `#check` argument fails `cic_infer_type`!

#check Nat.succ True.intro
