-- Lean 4 `Std.Data.HashMap` standard library module for Dewdrop.
-- Verified under `dew lean --prove-strict` with zero `sorry` or `assume`.

-- --- Type abbreviations & runtime table entry helpers ---

abbrev Std.HashMap.NatMap := HashMap Nat Nat

abbrev Std.HashMap.IntMap := HashMap Int Int

structure Std.HashMap.Entry where
  key : UInt64
  val : UInt64
  occupied : Bool

def Std.HashMap.mkEntry (k v : UInt64) : Std.HashMap.Entry :=
  Std.HashMap.Entry.mk k v true

def Std.HashMap.emptyEntry : Std.HashMap.Entry :=
  Std.HashMap.Entry.mk 0 0 false

def Std.HashMap.bucketIndex (hash cap : UInt64) : UInt64 :=
  if cap == 0 then 0 else hash % cap

def Std.HashMap.probeNext (slot cap : UInt64) : UInt64 :=
  if cap == 0 then 0 else if slot + 1 < cap then slot + 1 else 0

def Std.HashMap.loadFactorOk (count cap : Nat) : Bool :=
  count * 4 ≤ cap * 3

-- --- Spec-level HashMap operations (backed by Dewdrop `MathMap`) ---

def Std.HashMap.emptyNat : HashMap Nat Nat :=
  Map.empty

def Std.HashMap.insertNat (m : HashMap Nat Nat) (k v : Nat) : HashMap Nat Nat :=
  Map.set m k v

def Std.HashMap.getNat (m : HashMap Nat Nat) (k : Nat) : Nat :=
  Map.get m k

def Std.HashMap.containsNat (m : HashMap Nat Nat) (k : Nat) : Bool :=
  Map.contains m k

-- --- HashMap insert / lookup / contains specification theorems ---

@[simp] theorem Std.HashMap.contains_empty (k : Nat) :
    Map.contains (Map.empty : HashMap Nat Nat) k = false := by
  simp

theorem Std.HashMap.contains_insert_self (m : HashMap Nat Nat) (k v : Nat) :
    Map.contains (Map.set m k v) k = true := by
  simp

theorem Std.HashMap.get_insert_self (m : HashMap Nat Nat) (k v : Nat) :
    Map.get (Map.set m k v) k = v := by
  simp

theorem Std.HashMap.get_insert_ne (m : HashMap Nat Nat) (k1 k2 v : Nat) (h : k1 ≠ k2) :
    Map.get (Map.set m k1 v) k2 = Map.get m k2 := by
  simp

theorem Std.HashMap.get_insert_overwrite (m : HashMap Nat Nat) (k v1 v2 : Nat) :
    Map.get (Map.set (Map.set m k v1) k v2) k = v2 := by
  simp

theorem Std.HashMap.get_insert_comm (m : HashMap Nat Nat) (k1 k2 v1 v2 : Nat) (h : k1 ≠ k2) :
    Map.get (Map.set (Map.set m k1 v1) k2 v2) k1 = v1 := by
  have h1 : Map.get (Map.set (Map.set m k1 v1) k2 v2) k1 = Map.get (Map.set m k1 v1) k1 := by simp
  have h2 : Map.get (Map.set m k1 v1) k1 = v1 := by simp
  omega

-- --- Int-keyed HashMap theorems ---

@[simp] theorem Std.HashMap.int_contains_empty (k : Int) :
    Map.contains (Map.empty : HashMap Int Int) k = false := by
  simp

theorem Std.HashMap.int_contains_insert_self (m : HashMap Int Int) (k v : Int) :
    Map.contains (Map.set m k v) k = true := by
  simp

theorem Std.HashMap.int_get_insert_self (m : HashMap Int Int) (k v : Int) :
    Map.get (Map.set m k v) k = v := by
  simp

theorem Std.HashMap.int_get_insert_ne (m : HashMap Int Int) (k1 k2 v : Int) (h : k1 ≠ k2) :
    Map.get (Map.set m k1 v) k2 = Map.get m k2 := by
  simp

-- --- Probing & load-factor arithmetic invariants ---

theorem Std.HashMap.probe_wrap_lt (slot cap : Nat) (hcap : cap > 0) :
    (if slot + 1 < cap then slot + 1 else 0) < cap := by
  omega

theorem Std.HashMap.load_factor_lt_cap (count cap : Nat) (hcap : cap > 0) (hlf : count * 4 ≤ cap * 3) :
    count < cap := by
  omega

theorem Std.HashMap.empty_load_factor_ok (cap : Nat) :
    0 * 4 ≤ cap * 3 := by
  omega
