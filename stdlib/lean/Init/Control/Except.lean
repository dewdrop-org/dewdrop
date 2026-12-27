-- Lean 4 `Init.Control.Except` — `Except ε α` error monad & bind laws.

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
