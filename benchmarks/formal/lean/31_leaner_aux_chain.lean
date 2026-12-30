-- Formal Verification Benchmark 31 (Leaner Proof Terms aux32): 32-deep `as_aux_lemma` chain
-- Mirrors Uncharted-Intelligence/leaner tests/proof-terms-aux.jsonl (`aux32`)
theorem aux_chain_32 : True := by
  have h0 : True := by as_aux_lemma => trivial
  have h1 : True := by as_aux_lemma => exact h0
  have h2 : True := by as_aux_lemma => exact h1
  have h3 : True := by as_aux_lemma => exact h2
  have h4 : True := by as_aux_lemma => exact h3
  have h5 : True := by as_aux_lemma => exact h4
  have h6 : True := by as_aux_lemma => exact h5
  have h7 : True := by as_aux_lemma => exact h6
  have h8 : True := by as_aux_lemma => exact h7
  have h9 : True := by as_aux_lemma => exact h8
  have h10 : True := by as_aux_lemma => exact h9
  have h11 : True := by as_aux_lemma => exact h10
  have h12 : True := by as_aux_lemma => exact h11
  have h13 : True := by as_aux_lemma => exact h12
  have h14 : True := by as_aux_lemma => exact h13
  have h15 : True := by as_aux_lemma => exact h14
  have h16 : True := by as_aux_lemma => exact h15
  have h17 : True := by as_aux_lemma => exact h16
  have h18 : True := by as_aux_lemma => exact h17
  have h19 : True := by as_aux_lemma => exact h18
  have h20 : True := by as_aux_lemma => exact h19
  have h21 : True := by as_aux_lemma => exact h20
  have h22 : True := by as_aux_lemma => exact h21
  have h23 : True := by as_aux_lemma => exact h22
  have h24 : True := by as_aux_lemma => exact h23
  have h25 : True := by as_aux_lemma => exact h24
  have h26 : True := by as_aux_lemma => exact h25
  have h27 : True := by as_aux_lemma => exact h26
  have h28 : True := by as_aux_lemma => exact h27
  have h29 : True := by as_aux_lemma => exact h28
  have h30 : True := by as_aux_lemma => exact h29
  have h31 : True := by as_aux_lemma => exact h30
  exact h31
