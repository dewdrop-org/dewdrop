-- Corpus 16: HashMap Specification Algebra & Linear-Probing Safety
-- Verifies persistent map laws (read-after-write, frame, overwrite, commutativity)
-- and open-addressing probe/load-factor arithmetic invariants.

theorem map_empty_missing (k : Nat) :
    Map.contains (Map.empty : HashMap Nat Nat) k = false := by
  simp

theorem map_get_set_same (m : HashMap Nat Nat) (k v : Nat) :
    Map.get (Map.set m k v) k = v := by
  simp

theorem map_get_set_other (m : HashMap Nat Nat) (k1 k2 v : Nat) (h : k1 ≠ k2) :
    Map.get (Map.set m k1 v) k2 = Map.get m k2 := by
  simp

theorem map_overwrite_wins (m : HashMap Nat Nat) (k v1 v2 : Nat) :
    Map.get (Map.set (Map.set m k v1) k v2) k = v2 := by
  simp

theorem map_set_comm_distinct (m : HashMap Nat Nat) (k1 k2 v1 v2 : Nat) (h : k1 ≠ k2) :
    Map.get (Map.set (Map.set m k1 v1) k2 v2) k1 = v1 := by
  have h1 : Map.get (Map.set (Map.set m k1 v1) k2 v2) k1 = Map.get (Map.set m k1 v1) k1 := by simp
  have h2 : Map.get (Map.set m k1 v1) k1 = v1 := by simp
  omega

theorem map_probe_always_in_bounds (slot cap : Nat) (hcap : cap > 0) :
    (if slot + 1 < cap then slot + 1 else 0) < cap := by
  omega

theorem map_load_factor_free_slot (count cap : Nat) (hcap : cap > 0) (hlf : count * 4 ≤ cap * 3) :
    count < cap ∧ cap - count ≥ 1 := by
  omega
