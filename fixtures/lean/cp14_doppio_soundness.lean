-- CP14: Comprehensive positive Lean 4 verification suite (Doppio / Kernel Arena inspired)

-- 1. Nested `split <;> split <;> omega` + `unfold` + `simp only`
def clamp32 (x lo hi : UInt32) : UInt32 :=
  if x < lo then lo else if x > hi then hi else x

theorem clamp32_bounds (x lo hi : UInt32) (h : lo ≤ hi) :
    lo ≤ clamp32 x lo hi ∧ clamp32 x lo hi ≤ hi := by
  unfold clamp32
  split <;> split <;> omega

def absDiffNat (a b : Nat) : Nat :=
  if a ≥ b then a - b else b - a

theorem absDiffNat_symm_bound (a b : Nat) :
    absDiffNat a b = absDiffNat b a ∧ (absDiffNat a b ≤ a ∨ absDiffNat a b ≤ b) := by
  unfold absDiffNat
  split <;> split <;> omega

-- 2. Total division bound + `UInt64` relational `omega`
def safeDiv32 (a b : UInt32) (hb : b ≥ 1) : UInt32 := a / b

theorem safeDiv32_bound (a b : UInt32) (ha : a ≤ 1000) (hb1 : b ≥ 1) (hb2 : b ≤ 100) :
    safeDiv32 a b hb1 ≤ 1000 := by
  unfold safeDiv32
  simp only [UInt32.le_iff_toNat_le, UInt32.toNat_div, UInt32.reduceToNat] at ha hb1 hb2 ⊢
  exact Nat.le_trans (Nat.div_le_self a.toNat b.toNat) ha

def min64 (a b : UInt64) : UInt64 := if a < b then a else b
def max64 (a b : UInt64) : UInt64 := if a > b then a else b

theorem min64_le (a b : UInt64) : min64 a b ≤ a ∧ min64 a b ≤ b := by
  unfold min64
  split <;> omega

theorem max64_ge (a b : UInt64) : max64 a b ≥ a ∧ max64 a b ≥ b := by
  unfold max64
  split <;> omega

-- 3. Expression-level `have` (anonymous and named) + `termination_by`
def gcdNat2 (a b : Nat) : Nat :=
  if h : b > 0 then
    have : a % b < b := Nat.mod_lt a h
    gcdNat2 b (a % b)
  else
    a
termination_by b

-- 4. Recursive array loops, overflow-free midpoint binary search & interprocedural subtype returns
def bsearchLoop2 (xs : Array UInt32) (target : UInt32) (lo hi : Nat)
    (hlo : lo ≤ hi) (hhi : hi ≤ xs.size) : { idx : Nat // idx ≤ xs.size } :=
  if h : lo < hi then
    let mid := lo + (hi - lo) / 2
    have hmid : mid < xs.size := by omega
    let v := xs[mid]
    if v == target then ⟨mid, by omega⟩
    else if v < target then bsearchLoop2 xs target (mid + 1) hi (by omega) hhi
    else bsearchLoop2 xs target lo mid (by omega) (by omega)
  else
    ⟨xs.size, Nat.le_refl _⟩
termination_by hi - lo

def bsearch2 (xs : Array UInt32) (target : UInt32) : { idx : Nat // idx ≤ xs.size } :=
  bsearchLoop2 xs target 0 xs.size (Nat.zero_le _) (Nat.le_refl _)

-- 5. Ring/polynomial & bitvector XOR identities
theorem poly_sq_add (a b : Nat) :
    (a + b) * (a + b) = a * a + 2 * a * b + b * b := by
  have hcomm : b * a = a * b := Nat.mul_comm b a
  simp only [Nat.mul_add, Nat.add_mul, Nat.two_mul, hcomm]
  omega

theorem xor_involution (a b : UInt32) : ((a ^^^ b) ^^^ b) = a := by
  rw [UInt32.xor_assoc, UInt32.xor_self, UInt32.xor_zero]

-- 6. `let rec` concrete recursion + `by decide`
def factIter (n : Nat) : UInt32 :=
  let rec go (i : Nat) (acc : UInt32) : UInt32 :=
    match i with
    | 0 => acc
    | k + 1 => go k (acc * UInt32.ofNat (k + 1))
  go n 1

theorem fact_concrete :
    factIter 0 = 1 ∧ factIter 1 = 1 ∧ factIter 5 = 120 ∧ factIter 7 = 5040 := by decide

-- 7. Exhaustive bounded `(List.range N).all` + `decide +kernel`
def isPow2Mask (y : UInt32) : Bool := ((y + 1) &&& y) == 0

theorem range_mask_sound :
    (List.range 256).all (fun n =>
      let x := UInt32.ofNat n
      let m := x ||| (x >>> 1)
      let m := m ||| (m >>> 2)
      let m := m ||| (m >>> 4)
      m ≥ x && isPow2Mask m) = true := by decide +kernel
