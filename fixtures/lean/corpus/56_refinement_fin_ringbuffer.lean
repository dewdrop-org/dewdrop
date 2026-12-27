-- Corpus 56: Ring Buffer Modular Index Safety & `Fin` Bounds

def rbNext (head cap : Nat) : Nat :=
  if head + 1 < cap then head + 1 else 0

def rbPrev (head cap : Nat) : Nat :=
  if head == 0 then cap - 1 else head - 1

theorem rb56_next_in_bounds (head cap : Nat) (hc : cap >= 1) :
    rbNext head cap < cap := by
  unfold rbNext
  omega

theorem rb56_prev_in_bounds (head cap : Nat) (hc : cap >= 1) (hh : head < cap) :
    rbPrev head cap < cap := by
  unfold rbPrev
  omega

theorem rb56_len_le_cap (len cap : Nat) (h : len < cap) :
    len + 1 <= cap := by
  omega

theorem rb56_fin_val_id (n i : Nat) (h : i < n) : Fin.val (Fin.mk i h) = i := rfl
