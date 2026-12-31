-- Regression test for GitHub issue #256:
-- Lean frontend higher-kinded type variable applications (`m Nat`, `f a b`, `f (List Nat)`).

-- 1. Auto-bound implicit type constructor from `[Monad m]` / `[Functor f]` / `[Applicative f]`
def k [Monad m] (x : m Nat) : m Nat := x

def k3 [Functor f] (x : f (List Nat)) : f (List Nat) := x

def ka [Applicative f] (x : f Nat) : f Nat := x

def ks [MonadState s m] (x : m s) : m s := x

def kr [MonadReader r m] (x : m r) : m r := x

def ke [MonadExcept e m] (x : m e) : m e := x

-- 2. Explicit and implicit higher-kinded binders `(f : Type -> Type)` / `{m : Type -> Type}`
def k2 (f : Type -> Type) (x : f Nat) : f Nat := x

def k4 (f : Type -> Type -> Type) (x : f Nat Bool) : f Nat Bool := x

def k5 {m : Type -> Type} (x : m Nat) : m Nat := x

def karrow (f : Type -> Type) (g : f Nat -> f Bool) (x : f Nat) : f Bool := g x

-- 3. Auto-bound higher-kinded type variables without typeclass binders
def kauto (x : f a b) : f a b := x

def knest [Monad m] (x : m (List a)) : m (List a) := x

def knest2 (x : f (g a) b) : f (g a) b := x

-- 4. `abbrev`, `theorem`, `lemma` with higher-kinded type variable applications
abbrev WrapNat (f : Type -> Type) := f Nat

def useWrapNat (f : Type -> Type) (x : WrapNat f) : f Nat := x

theorem hkt_thm_explicit (f : Type -> Type) (x : f Nat) : x = x := rfl

lemma hkt_lemma_monad [Monad m] (x : m Nat) : x = x := rfl

theorem hkt_thm_symm [Functor f] (x y : f (List Nat)) (h : x = y) : y = x :=
  Eq.symm h

-- 5. Type annotations in `let` / `fun` / expressions
def hkt_let_fun (f : Type -> Type) (x : f Nat) : f Nat :=
  let y : f Nat := x
  (fun (z : f Nat) => (z : f Nat)) y

def hkt_let_monad [Monad m] (x : m Nat) : m Nat :=
  let y : m Nat := x
  (fun (z : m Nat) => (z : m Nat)) y

-- 6. `structure`, `inductive`, and `class` field types with higher-kinded type vars
structure HktWrap (f : Type -> Type) where
  val : f Nat
  nested : f (List Nat)

def hkt_unwrap (f : Type -> Type) (w : HktWrap f) : f Nat := w.val

structure HktMonadWrap [Monad m] where
  run : m Nat

inductive HktBox (f : Type -> Type -> Type) where
  | mk (x : f Nat Bool) : HktBox f

def hkt_mkBox (f : Type -> Type -> Type) (x : f Nat Bool) : HktBox f := HktBox.mk x

class HktFunctor (f : Type -> Type) where
  fmap : ∀ {α β : Type}, (α → β) → f α → f β

def hkt_useClass [HktFunctor f] (x : f Nat) : f Nat := x
