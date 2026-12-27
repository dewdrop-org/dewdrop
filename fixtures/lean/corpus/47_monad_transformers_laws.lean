-- Corpus 47: Monad Laws for `StateM`, `ReaderM`, `Except`, and `Option`

def M47State (σ α : Type) : Type := σ → Prod α σ
def M47State.pure {σ α : Type} (a : α) : M47State σ α := fun s => Prod.mk a s
def M47State.bind {σ α β : Type} (ma : M47State σ α) (f : α → M47State σ β) : M47State σ β :=
  fun s => match ma s with | Prod.mk a s1 => f a s1

theorem c47_state_left_id {σ α β : Type} (a : α) (f : α → M47State σ β) (s : σ) :
    M47State.bind (@M47State.pure σ α a) f s = f a s := rfl

def M47Reader (ρ α : Type) : Type := ρ → α
def M47Reader.pure {ρ α : Type} (a : α) : M47Reader ρ α := fun _ => a
def M47Reader.bind {ρ α β : Type} (ma : M47Reader ρ α) (f : α → M47Reader ρ β) : M47Reader ρ β :=
  fun r => f (ma r) r

theorem c47_reader_left_id {ρ α β : Type} (a : α) (f : α → M47Reader ρ β) (r : ρ) :
    M47Reader.bind (@M47Reader.pure ρ α a) f r = f a r := rfl

theorem c47_reader_right_id {ρ α : Type} (ma : M47Reader ρ α) (r : ρ) :
    M47Reader.bind ma (@M47Reader.pure ρ α) r = ma r := rfl

theorem c47_reader_assoc {ρ α β γ : Type}
    (ma : M47Reader ρ α) (f : α → M47Reader ρ β) (g : β → M47Reader ρ γ) (r : ρ) :
    M47Reader.bind (M47Reader.bind ma f) g r =
    M47Reader.bind ma (fun a => M47Reader.bind (f a) g) r := rfl
