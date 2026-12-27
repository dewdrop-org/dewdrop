-- Lean 4 `Init.Control.Reader` — `ReaderM ρ α` environment monad & monad laws.

def CtrlReaderM (ρ α : Type) : Type := ρ → α

def CtrlReaderM.pure {ρ α : Type} (a : α) : CtrlReaderM ρ α :=
  fun _ => a

def CtrlReaderM.bind {ρ α β : Type} (ma : CtrlReaderM ρ α) (f : α → CtrlReaderM ρ β) : CtrlReaderM ρ β :=
  fun r => f (ma r) r

def CtrlReaderM.read {ρ : Type} : CtrlReaderM ρ ρ :=
  fun r => r

theorem Init.Control.Reader.left_id {ρ α β : Type} (a : α) (f : α → CtrlReaderM ρ β) (r : ρ) :
    CtrlReaderM.bind (@CtrlReaderM.pure ρ α a) f r = f a r := rfl

theorem Init.Control.Reader.right_id {ρ α : Type} (ma : CtrlReaderM ρ α) (r : ρ) :
    CtrlReaderM.bind ma (@CtrlReaderM.pure ρ α) r = ma r := rfl

theorem Init.Control.Reader.assoc {ρ α β γ : Type}
    (ma : CtrlReaderM ρ α) (f : α → CtrlReaderM ρ β) (g : β → CtrlReaderM ρ γ) (r : ρ) :
    CtrlReaderM.bind (CtrlReaderM.bind ma f) g r =
    CtrlReaderM.bind ma (fun a => CtrlReaderM.bind (f a) g) r := rfl
