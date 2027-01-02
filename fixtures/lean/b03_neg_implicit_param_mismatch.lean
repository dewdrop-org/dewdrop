def pick {α : Type} (x : α) (b : Bool) : α := x
def bad : Nat := pick 2 1
