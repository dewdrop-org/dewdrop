-- Wave 3 CP5 E2E fixture: `import Init` and `import Std.Data.HashMap`.
-- Exercises prelude definitions, structures, inductives, namespace imports,
-- and theorem reuse across `Init`, `Init.Data.Nat`, `Init.Data.Int`,
-- `Init.Data.BitVec`, `Init.Data.List`, `Init.Data.Array`, and `Std.Data.HashMap`.
-- Verified under `./build/dew lean --prove-strict fixtures/lean/cp5_prelude_imports.lean`.

import Init
import Std.Data.HashMap

-- --- Reusing theorems from `Init.Data.Nat` ---

theorem cp5_uses_nat_add_comm (a b : Nat) : a + b = b + a := by
  exact Nat.add_comm a b

theorem cp5_uses_nat_add_assoc (a b c : Nat) : (a + b) + c = a + (b + c) := by
  exact Nat.add_assoc a b c

theorem cp5_uses_nat_mul_comm (a b : Nat) : a * b = b * a := by
  rw [Nat.mul_comm]
  ring

theorem cp5_uses_nat_sub_self (n : Nat) : n - n = 0 := by
  exact Nat.sub_self n

theorem cp5_uses_nat_le_trans (a b c : Nat) (h1 : a ≤ b) (h2 : b ≤ c) : a ≤ c := by
  have h : a ≤ b := Nat.le_refl a
  omega

-- --- Reusing theorems from `Init.Data.Int` ---

theorem cp5_uses_int_add_neg_cancel (a : Int) : a + (-a) = 0 := by
  exact Int.add_neg_cancel a

theorem cp5_uses_int_diff_squares (a b : Int) : (a + b) * (a - b) = a * a - b * b := by
  rw [Int.diff_squares]
  ring

theorem cp5_uses_int_le_refl (a : Int) : a ≤ a := by
  exact Int.le_refl a

-- --- Reusing theorems from `Init.Data.BitVec` ---

theorem cp5_uses_bv_xor_self (x : BitVec 32) : x ^^^ x = 0 := by
  exact BitVec.xor_self x

theorem cp5_uses_bv_and_comm (x y : BitVec 32) : (x &&& y) = (y &&& x) := by
  exact BitVec.and_comm x y

theorem cp5_uses_bv_add_sub_cancel (x y : BitVec 32) : (x + y) - y = x := by
  exact BitVec.add_sub_cancel x y

-- --- Reusing theorems from `Init.Data.List` & `Init.Data.Array` ---

theorem cp5_uses_list_length_cons (a : Nat) (xs : List Nat) :
    List.length (List.cons a xs) = List.length xs + 1 := by
  exact List.length_cons a xs

theorem cp5_uses_list_seq_push_get_last (s : Seq Nat) (v : Nat) :
    Seq.get (Seq.push s v) (Seq.len s) = v := by
  exact List.seq_push_get_last s v

theorem cp5_uses_array_size_push (a : Array Nat) (v : Nat) :
    Seq.len (Seq.push a v) = Seq.len a + 1 := by
  exact Array.size_push a v

theorem cp5_uses_array_bounds_clamp (idx len : Nat) (h : len > 0) :
    (if idx < len then idx else len - 1) < len := by
  have h0 : len - 1 < len := Array.bounds_pred_lt len h
  omega

-- --- Reusing theorems from `Std.Data.HashMap` ---

theorem cp5_uses_hashmap_get_insert_self (m : HashMap Nat Nat) (k v : Nat) :
    Map.get (Map.set m k v) k = v := by
  exact Std.HashMap.get_insert_self m k v

theorem cp5_uses_hashmap_contains_insert_self (m : HashMap Nat Nat) (k v : Nat) :
    Map.contains (Map.set m k v) k = true := by
  exact Std.HashMap.contains_insert_self m k v

theorem cp5_uses_hashmap_get_insert_ne (m : HashMap Nat Nat) (k1 k2 v : Nat) (h : k1 ≠ k2) :
    Map.get (Map.set m k1 v) k2 = Map.get m k2 := by
  simp

theorem cp5_uses_hashmap_load_factor (count cap : Nat) (hcap : cap > 0) (hlf : count * 4 ≤ cap * 3) :
    count < cap := by
  omega

-- --- Reusing theorems from `Init` core ---

theorem cp5_uses_bool_not_not (b : Bool) : (!(!b)) = b := by
  exact Init.Bool.not_not b

theorem cp5_uses_prod_fst_mk (a b : Nat) : Prod.fst (Prod.mk a b) = a := by
  exact Init.Prod.fst_mk a b

-- --- Namespace `open` test ---

section OpenPreludeCheck
open Nat
open Std.HashMap

theorem cp5_open_nat_add_comm (x y : Nat) : x + y = y + x := by
  exact add_comm x y

theorem cp5_open_hashmap_get (m : HashMap Nat Nat) (k v : Nat) :
    Map.get (Map.set m k v) k = v := by
  exact get_insert_self m k v

end OpenPreludeCheck

-- --- Calling prelude runtime definitions across all imported modules ---

def cp5_compute : UInt32 :=
  let a : UInt64 := Nat.subU64 50 8
  let b : UInt64 := Nat.divU64 42 0
  let c : UInt64 := Nat.minU64 a 100
  let d : Int64 := Int.absI64 (-10)
  let rot : BitVec 64 := BitVec.rotr64 (BitVec.rotl64 42 7) 7
  let masked : BitVec 32 := BitVec.maskLow8 298
  let idx : UInt32 := Array.clampIndexU32 10 5
  let ord : Init.Ordering := Init.Ordering.swap (Init.Ordering.compareU64 1 2)
  let ord_ok : Bool := Init.Ordering.isGt ord
  let ent : Std.HashMap.Entry := Std.HashMap.mkEntry 7 42
  let slot : UInt64 := Std.HashMap.probeNext 3 4
  let pair : Init.PairU64 := Init.PairU64.makeSwapped 10 20
  if a == 42 && b == 0 && c == 42 && d == 10 && rot == 42 &&
     masked == 42 && idx == 4 && ord_ok && ent.occupied &&
     ent.val == 42 && slot == 0 && pair.fst == 20 && pair.snd == 10 then
    42
  else
    1

def main : UInt32 :=
  cp5_compute
