-- Regression test for GitHub issue #255:
-- `<|` (and `$`) application operator in expressions, types, tactics, and prelude `id`.

def inc (x : Nat) : Nat := x + 1
def add (a b : Nat) : Nat := a + b

-- 1. Prelude `id` standalone (juxtaposition, `<|`, `$`, and `|>`)
def h_id_pipe : Nat := id <| 3
def h_id_jux : Nat := id 3
def h_id_dollar : Nat := id $ 3

-- 2. Right-associative `<|` and `$` chains + partial application
def h_chain : Nat := inc <| inc <| 3
def h_add : Nat := add 1 <| 2 + 3
def h_dollar : Nat := inc $ inc $ 3

-- 3. General expression LHS for `<|` (typed/nested lambdas, parenthesized callees, local lambdas)
def h_lam : Nat := (fun x : Nat => x) <| 3
def h_lam_nested : Nat := ((fun x : Nat => x + 1)) <| 3
def h_paren_fn : Nat := (inc) <| 3
def h_paren_part : Nat := (add 1) <| 2 + 3
def h_paren_id : Nat := (id) <| 3
def h_let_lam : Nat :=
  let f := fun x : Nat => x + 1
  f <| 3

-- 4. Type-level `<|` in `abbrev` (single, right-associative chains, `×`, and monad transformer stacks)
def MyId (a : Type) : Type := a
def MyF (a : Type) : Type := a
def MyG (a : Type) : Type := a

abbrev T1 := MyId <| Nat
abbrev T2 := MyF <| MyG <| Nat
abbrev T3 := List <| Nat × Int
abbrev T4 := id <| Nat

structure ReaderT (ρ : Type) (m : Type → Type) (α : Type) where
  run : ρ → m α

structure StateT (σ : Type) (m : Type → Type) (α : Type) where
  run : σ → m (α × σ)

inductive Except (ε : Type) (α : Type) where
  | error : ε → Except ε α
  | ok : α → Except ε α

structure Context where
  x : Nat

structure State where
  y : Nat

abbrev AxiomsM := ReaderT Context <| StateT State <| Except String

-- 5. Kernel-checked theorems and tactics (`exact`, `apply`, `rfl`) with `<|`, `$`, and `id`
theorem thm_id_pipe : (id <| 3) = 3 := by rfl
theorem thm_chain : (inc <| inc <| 3) = 5 := by rfl
theorem thm_lam : ((fun x : Nat => x) <| 3) = 3 := by rfl
theorem thm_dollar : (inc $ inc $ 3) = 5 := by rfl
theorem thm_type_abbrev : T2 = Nat := by rfl
theorem thm_exact_refl : inc 3 = 4 := by exact Eq.refl <| 4
theorem thm_exact_pipe (P Q : Prop) (f : P → Q) (hp : P) : Q := by exact f <| hp
theorem thm_apply_pipe (P Q : Prop) (f : P → Q) (hp : P) : Q := by
  apply id <| f
  exact hp

-- 6. Native execution check
def inc64 (x : UInt64) : UInt64 := x + 1
def add64 (a b : UInt64) : UInt64 := a + b

def main : IO UInt32 := do
  let a : UInt64 := id <| 3
  let b : UInt64 := inc64 <| inc64 <| 3
  let c : UInt64 := (fun x : UInt64 => x + 2) <| 4
  let d : UInt64 := (add64 1) <| 2 + 3
  let e : UInt64 := (inc64) <| 4
  let f : UInt64 := inc64 $ inc64 $ 1
  let g : UInt64 := 7 |> id
  if a == 3 && b == 5 && c == 6 && d == 6 && e == 5 && f == 3 && g == 7 then
    return 0
  else
    return 1
