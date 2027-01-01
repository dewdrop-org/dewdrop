-- Wave 8 regression fixture:
-- Covers upstream Mathlib Relator patterns (`⦃...⦄`, `↦`, `Type*`/`Sort*`, `∘`,
-- Prop cdot sections, `Exists.imp` & user-def dot-methods, lambda & nested `let ⟨a, b⟩`),
-- axiom-free kernel-verified `Nat` arithmetic/order + Peano `Nat.pow`, `cases <expr> with | inl/inr`
-- with nested tactic `match | ⟨d, e⟩ =>`, anonymous `have : P := ...` / `this`,
-- `Option.map` + bare `none`/`some`, `Eq.mp`/`Eq.mpr` + `.mp`/`.mpr`,
-- 16-ctor inductives + 16-subgoal `<;>` + wildcard `| _ => ...` arms,
-- and recursive nested constructor & struct `⟨...⟩` pattern-tree compilation.

namespace Wave8

-- 1. Mathlib Relator idioms: `Sort*`/`Type*`, `⦃...⦄`, `↦`, `∘`, Prop cdot, user-def dot-methods,
--    lambda destructuring, and nested `let ⟨a, b⟩`.
section RelatorIdioms
variable {α : Sort*} {β : Sort*} {γ : Sort*} {δ : Sort*}

def LiftFun (r : α → β → Prop) (s : γ → δ → Prop) (f : α → γ) (g : β → δ) : Prop :=
  ∀ ⦃a b⦄, r a b → s (f a) (g b)

def LeftTotal (r : α → β → Prop) : Prop := ∀ a, ∃ b, r a b
def RightTotal (r : α → β → Prop) : Prop := ∀ b, ∃ a, r a b
def BiTotal (r : α → β → Prop) : Prop := LeftTotal r ∧ RightTotal r

theorem LeftTotal.symm {r : α → β → Prop} (h : LeftTotal r) : RightTotal (Function.flip r) := h

theorem RightTotal.symm {r : α → β → Prop} (h : RightTotal r) : LeftTotal (Function.flip r) := h

theorem BiTotal.symm {r : α → β → Prop} (h : BiTotal r) : BiTotal (Function.flip r) :=
  ⟨h.2.symm, h.1.symm⟩

theorem LeftTotal.trans_rel {r₁₂ : α → β → Prop} {r₂₃ : β → γ → Prop} {r₁₃ : α → γ → Prop}
    (hr : ∀ (a : α) (b : β) (c : γ), r₁₂ a b → r₂₃ b c → r₁₃ a c) :
    LeftTotal r₁₂ → LeftTotal r₂₃ → LeftTotal r₁₃ :=
  fun h₁ h₂ a =>
    let ⟨b, hab⟩ := h₁ a
    let ⟨c, hbc⟩ := h₂ b
    ⟨c, hr a b c hab hbc⟩

theorem RightTotal.trans_rel {r₁₂ : α → β → Prop} {r₂₃ : β → γ → Prop} {r₁₃ : α → γ → Prop}
    (hr : ∀ (a : α) (b : β) (c : γ), r₁₂ a b → r₂₃ b c → r₁₃ a c) :
    RightTotal r₁₂ → RightTotal r₂₃ → RightTotal r₁₃ :=
  fun h₁ h₂ c =>
    let ⟨b, hbc⟩ := h₂ c
    let ⟨a, hab⟩ := h₁ b
    ⟨a, hr a b c hab hbc⟩

theorem BiTotal.trans_rel {r₁₂ : α → β → Prop} {r₂₃ : β → γ → Prop} {r₁₃ : α → γ → Prop}
    (hr : ∀ (a : α) (b : β) (c : γ), r₁₂ a b → r₂₃ b c → r₁₃ a c) :
    BiTotal r₁₂ → BiTotal r₂₃ → BiTotal r₁₃ :=
  fun h₁ h₂ => ⟨h₁.1.trans_rel hr h₂.1, h₁.2.trans_rel hr h₂.2⟩

theorem LeftTotal.trans {r : α → β → Prop} {s : β → γ → Prop}
    (h₁ : LeftTotal r) (h₂ : LeftTotal s) : LeftTotal (fun (a : α) (c : γ) ↦ ∃ b, r a b ∧ s b c) :=
  fun a =>
    let ⟨b, hab⟩ := h₁ a
    let ⟨c, hbc⟩ := h₂ b
    ⟨c, b, hab, hbc⟩

theorem liftFun_imp :
    LiftFun (· → ·) (LiftFun (· → ·) (· → ·)) (· ∧ ·) (· ∧ ·) :=
  fun _ _ h₁ _ _ h₂ ⟨ha, hb⟩ => ⟨h₁ ha, h₂ hb⟩

theorem comp_dot_exists_imp {r : α → β → Prop} {s : β → Prop}
    (h : ∀ a, ∃ b, r a b) (k : ∀ b, s b) :
    ∀ a, ∃ b, r a b ∧ s b :=
  fun a => (h a).imp fun b hab => ⟨hab, k b⟩

theorem lam_destr_pair {p q : Prop} : p ∧ q → q ∧ p :=
  fun ⟨hp, hq⟩ => ⟨hq, hp⟩

theorem comp_assoc_id {A B C : Type*} (f : B → C) (g : A → B) (x : A) :
    (f ∘ g) x = f (g x) := rfl

end RelatorIdioms

-- 2. Axiom-free Peano `Nat.pow`, `Nat.le`/`Nat.lt`, `cases <expr> with | inl/inr`,
--    nested tactic `match | ⟨d, e⟩ =>`, and anonymous `have : P := ...` / `this`.
theorem pow_two_sq (a : Nat) : a ^ 2 = a * a := by
  rw [Nat.pow_succ, Nat.pow_succ, Nat.pow_zero, Nat.one_mul]

theorem amgm_aux (p d : Nat) : 2 * (p * (p + d)) ≤ p * p + (p + d) * (p + d) := by
  have hsq : (p + d) * (p + d) = p * p + 2 * (p * d) + d * d := by
    rw [Nat.mul_add, Nat.add_mul p d p, Nat.add_mul p d d, Nat.two_mul (p * d), Nat.mul_comm d p]
    rw [Nat.add_assoc (p * p) (p * d) (p * d + d * d),
      ← Nat.add_assoc (p * d) (p * d) (d * d),
      ← Nat.add_assoc (p * p) (p * d + p * d) (d * d)]
  rw [hsq, Nat.mul_add p p d, Nat.mul_add 2 (p * p) (p * d),
    ← Nat.add_assoc (p * p) (p * p + 2 * (p * d)) (d * d),
    ← Nat.add_assoc (p * p) (p * p) (2 * (p * d)),
    ← Nat.two_mul (p * p)]
  exact Nat.le_add_right _ _

theorem amgm (p q : Nat) : 2 * (p * q) ≤ p * p + q * q := by
  cases Nat.le_total p q with
  | inl h =>
    match Nat.le.dest h with
    | ⟨d, e⟩ =>
      rw [← e]
      exact amgm_aux p d
  | inr h =>
    match Nat.le.dest h with
    | ⟨d, e⟩ =>
      rw [← e, Nat.mul_comm (q + d) q, Nat.add_comm ((q + d) * (q + d)) (q * q)]
      exact amgm_aux q d

theorem anon_have_pow_le (b x : Nat) (h : b * b ≤ x) : b ^ 2 ≤ x := by
  have : b ^ 2 = b * b := pow_two_sq b
  rw [this]
  exact h

-- 3. 16-ctor inductive, nested constructor & struct `⟨...⟩` pattern-tree defs,
--    `Option.map` + bare `none`/`some`, `Eq.mp`/`Eq.mpr`, wildcard `| _ => ...`, `<;>` up to 16 ctors.
inductive Nib where
  | n0 | n1 | n2 | n3 | n4 | n5 | n6 | n7
  | n8 | n9 | na | nb | nc | nd | ne | nf

inductive Bit2 where
  | b0 | b1

inductive Inner where
  | lo (x : Bit2)
  | hi (n : Nib) (x : Bit2)

inductive Tag where
  | z0 | z1 | z2 | z3 | z4 | z5 | z6 | z7 | z8
  | wrap (k : Inner)

structure PairCell where
  hi : Nib
  lo : Bit2

def enc : Tag → PairCell
  | .z0 => ⟨.n0, .b0⟩
  | .z1 => ⟨.n0, .b1⟩
  | .z2 => ⟨.n1, .b0⟩
  | .z3 => ⟨.n1, .b1⟩
  | .z4 => ⟨.n2, .b0⟩
  | .z5 => ⟨.n2, .b1⟩
  | .z6 => ⟨.n3, .b0⟩
  | .z7 => ⟨.n3, .b1⟩
  | .z8 => ⟨.n4, .b0⟩
  | .wrap (.lo .b0) => ⟨.n5, .b0⟩
  | .wrap (.lo .b1) => ⟨.n5, .b1⟩
  | .wrap (.hi .n0 x) => ⟨.n6, x⟩
  | .wrap (.hi .n1 x) => ⟨.n7, x⟩
  | .wrap (.hi .n2 x) => ⟨.n8, x⟩
  | .wrap (.hi .n3 x) => ⟨.n9, x⟩
  | .wrap (.hi .n4 x) => ⟨.na, x⟩
  | .wrap (.hi .n5 x) => ⟨.nb, x⟩
  | .wrap (.hi .n6 x) => ⟨.nc, x⟩
  | .wrap (.hi .n7 x) => ⟨.nd, x⟩
  | .wrap (.hi .n8 x) => ⟨.ne, x⟩
  | .wrap (.hi .n9 x) => ⟨.nf, x⟩
  | .wrap (.hi .na x) => ⟨.n4, .b1⟩
  | .wrap (.hi .nb x) => ⟨.n4, .b1⟩
  | .wrap (.hi .nc x) => ⟨.n4, .b1⟩
  | .wrap (.hi .nd x) => ⟨.n4, .b1⟩
  | .wrap (.hi .ne x) => ⟨.n4, .b1⟩
  | .wrap (.hi .nf x) => ⟨.n4, .b1⟩

def dec : PairCell → Option Tag
  | ⟨.n0, .b0⟩ => some .z0
  | ⟨.n0, .b1⟩ => some .z1
  | ⟨.n1, .b0⟩ => some .z2
  | ⟨.n1, .b1⟩ => some .z3
  | ⟨.n2, .b0⟩ => some .z4
  | ⟨.n2, .b1⟩ => some .z5
  | ⟨.n3, .b0⟩ => some .z6
  | ⟨.n3, .b1⟩ => some .z7
  | ⟨.n4, .b0⟩ => some .z8
  | ⟨.n4, .b1⟩ => none
  | ⟨.n5, .b0⟩ => some (.wrap (.lo .b0))
  | ⟨.n5, .b1⟩ => some (.wrap (.lo .b1))
  | ⟨.n6, x⟩ => some (.wrap (.hi .n0 x))
  | ⟨.n7, x⟩ => some (.wrap (.hi .n1 x))
  | ⟨.n8, x⟩ => some (.wrap (.hi .n2 x))
  | ⟨.n9, x⟩ => some (.wrap (.hi .n3 x))
  | ⟨.na, x⟩ => some (.wrap (.hi .n4 x))
  | ⟨.nb, x⟩ => some (.wrap (.hi .n5 x))
  | ⟨.nc, x⟩ => some (.wrap (.hi .n6 x))
  | ⟨.nd, x⟩ => some (.wrap (.hi .n7 x))
  | ⟨.ne, x⟩ => some (.wrap (.hi .n8 x))
  | ⟨.nf, x⟩ => some (.wrap (.hi .n9 x))

theorem dec_enc_base (t : Tag) :
    dec (enc t) = some t ∨ (∃ k, t = Tag.wrap k) := by
  cases t with
  | wrap k => exact Or.inr ⟨k, rfl⟩
  | _ => exact Or.inl rfl

theorem dec_enc_lo (x : Bit2) : dec (enc (.wrap (.lo x))) = some (.wrap (.lo x)) := by
  cases x <;> rfl

theorem nib_refl_16 (n : Nib) : n = n := by
  cases n <;> rfl

theorem enc_dec_opt_map (c : PairCell) :
    (dec c).map enc = some c ∨ c = ⟨.n4, .b1⟩ := by
  cases c with
  | mk h l =>
    cases h with
    | n4 => cases l <;> first | exact Or.inl rfl | exact Or.inr rfl
    | _ => cases l <;> exact Or.inl rfl

def isSomeTag : Option Tag → Prop
  | some _ => True
  | none => False

theorem eq_mp_mpr_disjoint (h : dec (enc .z0) = none) : False := by
  have h1 : isSomeTag (dec (enc .z0)) :=
    Eq.mpr (congrArg isSomeTag (rfl : dec (enc .z0) = some .z0)) True.intro
  exact Eq.mp (congrArg isSomeTag h) h1

theorem eq_dot_mp_mpr {P Q : Prop} (h : P = Q) : P ↔ Q :=
  ⟨fun hp => h.mp hp, fun hq => h.mpr hq⟩

end Wave8
