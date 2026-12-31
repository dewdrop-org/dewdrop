-- Lean 4 `Init.Control.State` — `StateT σ m α` / `StateM σ α` state monad & laws.

def StateT (σ : Type) (m : Type → Type) (α : Type) : Type := σ → m (Prod α σ)

def StateM (σ α : Type) : Type := σ → Prod α σ

def StateM.pure {σ α : Type} (a : α) : StateM σ α :=
  fun s => Prod.mk a s

def StateM.bind {σ α β : Type} (ma : StateM σ α) (f : α → StateM σ β) : StateM σ β :=
  fun s => match ma s with
    | Prod.mk a s1 => f a s1

def StateM.get {σ : Type} : StateM σ σ :=
  fun s => Prod.mk s s

def StateM.set {σ : Type} (s1 : σ) : StateM σ Unit :=
  fun _ => Prod.mk Unit.unit s1

def StateM.run {σ α : Type} (ma : StateM σ α) (s : σ) : Prod α σ :=
  ma s

theorem StateM.pure_bind {σ α β : Type} (a : α) (f : α → StateM σ β) (s : σ) :
    StateM.bind (@StateM.pure σ α a) f s = f a s := rfl

def CtrlStateM (σ α : Type) : Type := σ → Prod α σ

def CtrlStateM.pure {σ α : Type} (a : α) : CtrlStateM σ α :=
  fun s => Prod.mk a s

def CtrlStateM.bind {σ α β : Type} (ma : CtrlStateM σ α) (f : α → CtrlStateM σ β) : CtrlStateM σ β :=
  fun s => match ma s with
    | Prod.mk a s1 => f a s1

def CtrlStateM.get {σ : Type} : CtrlStateM σ σ :=
  fun s => Prod.mk s s

def CtrlStateM.set {σ : Type} (s1 : σ) : CtrlStateM σ Unit :=
  fun _ => Prod.mk Unit.unit s1

theorem Init.Control.State.pure_bind {σ α β : Type} (a : α) (f : α → CtrlStateM σ β) (s : σ) :
    CtrlStateM.bind (@CtrlStateM.pure σ α a) f s = f a s := rfl

theorem Init.Control.State.get_run {σ : Type} (s : σ) :
    @CtrlStateM.get σ s = Prod.mk s s := rfl

theorem Init.Control.State.set_run {σ : Type} (s0 s1 : σ) :
    CtrlStateM.set s1 s0 = Prod.mk Unit.unit s1 := rfl
