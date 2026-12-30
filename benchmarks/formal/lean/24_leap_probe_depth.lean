set_option maxRecDepth 6300
set_option maxHeartbeats 1000000

def offset (x : Nat) := x - 1400

/-- Comparing the first arguments avoids reducing a long chain of predecessors. -/
theorem depthControl (x y : Nat) :
    Nat.sub (offset x + y + 7 * 0) 107100 = Nat.sub (offset x + y) 107100 :=
  Eq.refl (Nat.sub (offset x + y) 107100)

theorem depthControlSwapped (x y : Nat) :
    Nat.sub (offset x + y) 107100 = Nat.sub (offset x + y + 7 * 0) 107100 :=
  Eq.refl (Nat.sub (offset x + y + 7 * 0) 107100)
