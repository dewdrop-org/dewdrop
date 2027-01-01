-- Wave 9 Negative Soundness Fixture (Standalone `by decide`):
-- Even without any `inductive`/`def`/`instance`, `lean_cic_verify_module` MUST run
-- and reject a false standalone `by decide` theorem with exit 4 (never skipped as K_CORE-only).

theorem false_and_decide : True ∧ False := by decide
