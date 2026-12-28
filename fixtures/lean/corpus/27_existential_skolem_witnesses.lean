-- Corpus 27: First-Order Logic & Existential Witness Elimination (`obtain`, `rcases`, `exists`)

theorem exists_mono (P Q : Nat → Prop) (h : ∀ x : Nat, P x → Q x) (hex : Exists P) : Exists Q := by
  obtain ⟨w, hw⟩ := hex
  exists w
  exact h w hw

theorem exists_and_left (P Q : Nat → Prop) (h : Exists (fun x : Nat => P x ∧ Q x)) : Exists P := by
  obtain ⟨w, hw⟩ := h
  rcases hw with ⟨hp, hq⟩
  exists w
  exact hp

theorem exists_and_right (P Q : Nat → Prop) (h : Exists (fun x : Nat => P x ∧ Q x)) : Exists Q := by
  obtain ⟨w, hw⟩ := h
  rcases hw with ⟨hp, hq⟩
  exists w
  exact hq

theorem exists_or_distrib (P Q : Nat → Prop)
    (h : Exists P ∨ Exists Q) : Exists (fun x : Nat => P x ∨ Q x) := by
  rcases h with hp | hq
  · obtain ⟨w, hw⟩ := hp; exists w; left; exact hw
  · obtain ⟨w, hw⟩ := hq; exists w; right; exact hw

theorem exists_witness_zero : Exists (fun n : Nat => n = 0) := by
  exists 0
  rfl

theorem exists_witness_succ (k : Nat) : Exists (fun n : Nat => n = Nat.succ k) := by
  exists (Nat.succ k)
  rfl
