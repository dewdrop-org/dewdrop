-- Lean 4 `Init.Control.Monad` — Functor / Applicative / Monad class hierarchy & laws.

class Functor (f : Type → Type) where
  map : ∀ {α β : Type}, (α → β) → f α → f β

class Pure (f : Type → Type) where
  pure : ∀ {α : Type}, α → f α

class Bind (m : Type → Type) where
  bind : ∀ {α β : Type}, m α → (α → m β) → m β

class Monad (m : Type → Type) extends Functor m, Pure m, Bind m where

class CtrlFunctor (F : Type → Type) where
  fmap : ∀ {α β : Type}, (α → β) → F α → F β

class CtrlPure (F : Type → Type) where
  cpure : ∀ {α : Type}, α → F α

class CtrlMonad (M : Type → Type) extends CtrlFunctor M, CtrlPure M where
  cbind : ∀ {α β : Type}, M α → (α → M β) → M β

def optMap {α β : Type} (f : α → β) (o : Option α) : Option β :=
  match o with
  | Option.none => Option.none
  | Option.some x => Option.some (f x)

def optBind {α β : Type} (o : Option α) (f : α → Option β) : Option β :=
  match o with
  | Option.none => Option.none
  | Option.some x => f x

theorem Init.Control.opt_map_none {α β : Type} (f : α → β) :
    optMap f (@Option.none α) = @Option.none β := rfl

theorem Init.Control.opt_map_some {α β : Type} (f : α → β) (x : α) :
    optMap f (Option.some x) = Option.some (f x) := rfl

theorem Init.Control.opt_bind_none {α β : Type} (f : α → Option β) :
    optBind (@Option.none α) f = @Option.none β := rfl

theorem Init.Control.opt_bind_some {α β : Type} (x : α) (f : α → Option β) :
    optBind (Option.some x) f = f x := rfl

theorem Init.Control.opt_bind_assoc_some {α β γ : Type} (x : α)
    (f : α → Option β) (g : β → Option γ) :
    optBind (optBind (Option.some x) f) g = optBind (f x) g := rfl
