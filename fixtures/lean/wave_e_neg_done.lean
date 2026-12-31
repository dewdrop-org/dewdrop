-- Wave E Negative: `done` called while active goal remains -> MUST fail with exit code 4
theorem we_neg_done (P Q : Prop) : P → Q := by
  intro hp
  done
