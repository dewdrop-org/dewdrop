-- Wave 12 P0 soundness regression: a higher-order `Prop` theorem with an invalid proof
-- must fail closed (exit 4) even when Stage 1 scalar Dew lowering skips the theorem.
theorem bad_ho_prop (P : Prop → Prop) (h : P True) : P False := h
