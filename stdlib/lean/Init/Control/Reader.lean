-- Lean 4 `Init.Control.Reader` — `ReaderT ρ m α` / `ReaderM ρ α` environment monad & laws.

def ReaderT (ρ : Type) (m : Type → Type) (α : Type) : Type := ρ → m α

def ReaderM (ρ α : Type) : Type := ρ → α

def ReaderM.pure {ρ α : Type} (a : α) : ReaderM ρ α :=
  fun _ => a

def ReaderM.bind {ρ α β : Type} (ma : ReaderM ρ α) (f : α → ReaderM ρ β) : ReaderM ρ β :=
  fun r => f (ma r) r

def ReaderM.read {ρ : Type} : ReaderM ρ ρ :=
  fun r => r

def ReaderM.run {ρ α : Type} (ma : ReaderM ρ α) (r : ρ) : α :=
  ma r

theorem ReaderM.left_id {ρ α β : Type} (a : α) (f : α → ReaderM ρ β) (r : ρ) :
    ReaderM.bind (@ReaderM.pure ρ α a) f r = f a r := rfl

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
