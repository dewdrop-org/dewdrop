-- Lean 4 `Init.Control.Except` — `Except ε α` / `ExceptT ε m α` error monad & bind laws.

inductive Except (ε : Type) (α : Type) where
  | error : ε → Except ε α
  | ok : α → Except ε α

def Except.pure {ε α : Type} (a : α) : Except ε α :=
  Except.ok a

def Except.bind {ε α β : Type} (ma : Except ε α) (f : α → Except ε β) : Except ε β :=
  match ma with
  | Except.error e => Except.error e
  | Except.ok a => f a

def Except.map {ε α β : Type} (f : α → β) (ma : Except ε α) : Except ε β :=
  match ma with
  | Except.error e => Except.error e
  | Except.ok a => Except.ok (f a)

def ExceptT (ε : Type) (m : Type → Type) (α : Type) : Type := m (Except ε α)

theorem Except.bind_ok {ε α β : Type} (a : α) (f : α → Except ε β) :
    Except.bind (@Except.ok ε α a) f = f a := rfl

theorem Except.bind_error {ε α β : Type} (e : ε) (f : α → Except ε β) :
    Except.bind (@Except.error ε α e) f = @Except.error ε β e := rfl

inductive CtrlExcept (ε : Type) (α : Type) where
  | error : ε → CtrlExcept ε α
  | ok : α → CtrlExcept ε α

def CtrlExcept.bind {ε α β : Type} (ma : CtrlExcept ε α) (f : α → CtrlExcept ε β) : CtrlExcept ε β :=
  match ma with
  | CtrlExcept.error e => CtrlExcept.error e
  | CtrlExcept.ok a => f a

theorem Init.Control.Except.bind_ok {ε α β : Type} (a : α) (f : α → CtrlExcept ε β) :
    CtrlExcept.bind (@CtrlExcept.ok ε α a) f = f a := rfl

theorem Init.Control.Except.bind_error {ε α β : Type} (e : ε) (f : α → CtrlExcept ε β) :
    CtrlExcept.bind (@CtrlExcept.error ε α e) f = @CtrlExcept.error ε β e := rfl
