-- Wave 7: Full Elaborator, Multi-Universe Inference, Named Args, Auto-Implicits,
-- Postponed Unification, Generalizing Match, and Structural Equation Compiler (`LBODY_EQ_ARMS`).

universe u v w

-- 1. Automatic multi-universe inference (no `.{u, v, w}` needed at call sites!)
def comp3 {α : Sort u} {β : Sort v} {γ : Sort w} (g : β → γ) (f : α → β) (x : α) : γ :=
  g (f x)

theorem comp3_auto_univ (n : Nat) :
    comp3 Nat.succ (fun k : Nat => Nat.add k 1) n = Nat.succ (Nat.add n 1) :=
  rfl

theorem comp3_mixed_prop (P Q R : Prop) (f : P → Q) (g : Q → R) (hp : P) : R :=
  comp3 g f hp

-- 2. Named arguments (in-order, out-of-order, mixed) + `@f` explicit application
def weightedSum (a b c : Nat) : Nat :=
  Nat.add a (Nat.mul b c)

theorem weighted_out_of_order :
    weightedSum (c := 4) (a := 2) (b := 3) = 14 :=
  rfl

theorem weighted_mixed :
    weightedSum 2 (c := 5) (b := 3) = 17 :=
  rfl

def polyId {α : Sort u} (x : α) : α := x

theorem polyId_explicit : @polyId.{1} Nat 42 = 42 := rfl

-- 3. Auto-implicit unbound type & Prop variables (`implicitAutoBound`)
def autoId (x : α) : α := x

def autoPair (x : α) (y : β) : Prod α β := Prod.mk x y

theorem autoMP (h : P → Q) (hp : P) : Q := h hp

theorem autoId_reduces : autoId 7 = 7 := rfl

theorem autoPair_fst : (autoPair 10 20).fst = 10 := rfl

-- 4. β-redexes in CIC
theorem beta_redex_nat : (fun x : Nat => Nat.add x 3) 4 = 7 := rfl

-- 5. Variable catch-all pattern and generalizing `match h : e with ...`
def nonZeroOrOne (n : Nat) : Nat :=
  match n with
  | 0 => 1
  | k => k

theorem nonZeroOrOne_0 : nonZeroOrOne 0 = 1 := rfl
theorem nonZeroOrOne_5 : nonZeroOrOne 5 = 5 := rfl

theorem match_generalize_eq (n : Nat) : n = 0 ∨ (∃ m : Nat, n = Nat.succ m) :=
  match h : n with
  | 0 => Or.inl h
  | m + 1 => Or.inr (Exists.intro m h)

-- 6. Structural Equation Compiler (`LBODY_EQ_ARMS`) with IH rewriting!
def myDouble : Nat → Nat
  | 0 => 0
  | n + 1 => Nat.succ (Nat.succ (myDouble n))

theorem myDouble_0 : myDouble 0 = 0 := rfl
theorem myDouble_4 : myDouble 4 = 8 := rfl

theorem add_zero_eq : ∀ n : Nat, Nat.add n 0 = n
  | 0 => rfl
  | n + 1 => congrArg Nat.succ (add_zero_eq n)

def listLen {α : Type} : List α → Nat
  | List.nil => 0
  | List.cons _ xs => Nat.succ (listLen xs)

theorem listLen_2 : listLen (List.cons 1 (List.cons 2 List.nil)) = 2 := rfl

def main : IO UInt32 := do
  return 0
