-- Lean 4 `Init.Data.List` prelude module for Dewdrop.
-- Verified under `dew lean --prove-strict` with zero `sorry` or `assume`.

-- --- List & sequence definitions ---

abbrev List.NatSeq := Seq Nat

abbrev List.IntSeq := Seq Int

def List.isEmptyLen (n : Nat) : Bool :=
  n == 0

def List.takeLen (count len : Nat) : Nat :=
  if count ≤ len then count else len

def List.dropLen (count len : Nat) : Nat :=
  len - count

def List.singletonNat (x : Nat) : Seq Nat :=
  Seq.push Seq.empty x

def List.pairNat (x y : Nat) : Seq Nat :=
  Seq.push (Seq.push Seq.empty x) y

-- --- List / Seq length & push theorems ---

@[simp] theorem List.length_nil : List.length (List.nil : List Nat) = 0 := by
  simp

theorem List.length_cons (a : Nat) (xs : List Nat) :
    List.length (List.cons a xs) = List.length xs + 1 := by
  simp

theorem List.length_cons_pos (a : Nat) (xs : List Nat) :
    List.length (List.cons a xs) > 0 := by
  omega

theorem List.length_cons_gt (a : Nat) (xs : List Nat) :
    List.length xs < List.length (List.cons a xs) := by
  omega

theorem List.length_cons_two (a b : Nat) (xs : List Nat) :
    List.length (List.cons a (List.cons b xs)) = List.length xs + 2 := by
  have h1 : List.length (List.cons a (List.cons b xs)) = List.length (List.cons b xs) + 1 := by simp
  have h2 : List.length (List.cons b xs) = List.length xs + 1 := by simp
  omega

@[simp] theorem List.seq_empty_len : Seq.len (Seq.empty : Seq Nat) = 0 := by
  simp

theorem List.seq_push_len (s : Seq Nat) (v : Nat) :
    Seq.len (Seq.push s v) = Seq.len s + 1 := by
  simp

theorem List.seq_push_len_gt (s : Seq Nat) (v : Nat) :
    Seq.len s < Seq.len (Seq.push s v) := by
  omega

theorem List.seq_push_get_last (s : Seq Nat) (v : Nat) :
    Seq.get (Seq.push s v) (Seq.len s) = v := by
  simp

theorem List.seq_push_get_prev (s : Seq Nat) (v : Nat) (i : Nat) (h : i < Seq.len s) :
    Seq.get (Seq.push s v) i = Seq.get s i := by
  simp

theorem List.seq_push_two_len (s : Seq Nat) (a b : Nat) :
    Seq.len (Seq.push (Seq.push s a) b) = Seq.len s + 2 := by
  have h1 : Seq.len (Seq.push (Seq.push s a) b) = Seq.len (Seq.push s a) + 1 := by simp
  have h2 : Seq.len (Seq.push s a) = Seq.len s + 1 := by simp
  omega

theorem List.seq_int_push_len (s : Seq Int) (v : Int) :
    Seq.len (Seq.push s v) = Seq.len s + 1 := by
  simp

theorem List.seq_int_push_get_last (s : Seq Int) (v : Int) :
    Seq.get (Seq.push s v) (Seq.len s) = v := by
  simp

theorem List.seq_int_push_get_prev (s : Seq Int) (v : Int) (i : Nat) (h : i < Seq.len s) :
    Seq.get (Seq.push s v) i = Seq.get s i := by
  simp

-- --- Take / drop / append length arithmetic lemmas ---

theorem List.take_drop_length (count len : Nat) :
    (if count ≤ len then count else len) + (len - count) = len := by
  omega

theorem List.take_length_le (count len : Nat) :
    (if count ≤ len then count else len) ≤ len := by
  omega

theorem List.drop_length_le (count len : Nat) :
    len - count ≤ len := by
  omega

theorem List.append_length_assoc (na nb nc : Nat) :
    (na + nb) + nc = na + (nb + nc) := by
  omega
