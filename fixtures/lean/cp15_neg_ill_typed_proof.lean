-- Phase 1 Adversarial Negative 4: Ill-typed term-mode proof for a TRUE proposition.
-- Must fail closed in `cic_kernel.dew` (`P` is not definitionally equal to `False`)!
theorem bad_modus_tollens (P Q : Prop) (hpq : P → Q) (hnq : ¬Q) : ¬P :=
  fun hp => hp
