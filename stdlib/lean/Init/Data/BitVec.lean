-- Lean 4 `Init.Data.BitVec` prelude module for Dewdrop.
-- Verified under `dew lean --prove-strict` with zero `sorry` or `assume`.

-- --- Executable BitVec helpers ---

def BitVec.zero32 : BitVec 32 := 0

def BitVec.zero64 : BitVec 64 := 0

def BitVec.maskLow8 (x : BitVec 32) : BitVec 32 :=
  x &&& 255

def BitVec.maskLow16 (x : BitVec 32) : BitVec 32 :=
  x &&& 65535

def BitVec.clearLowBit64 (x : BitVec 64) : BitVec 64 :=
  x &&& (x - 1)

def BitVec.toggleMask64 (x m : BitVec 64) : BitVec 64 :=
  x ^^^ m

def BitVec.rotl64 (x : BitVec 64) (r : UInt32) : BitVec 64 :=
  LeanBitVec.rotate_left 64 x r

def BitVec.rotr64 (x : BitVec 64) (r : UInt32) : BitVec 64 :=
  LeanBitVec.rotate_right 64 x r

def BitVec.rotl32 (x : BitVec 32) (r : UInt32) : BitVec 32 :=
  let s := r % 32
  if s == 0 then x else (x <<< s) ||| (x >>> (32 - s))

def BitVec.rotr32 (x : BitVec 32) (r : UInt32) : BitVec 32 :=
  let s := r % 32
  if s == 0 then x else (x >>> s) ||| (x <<< (32 - s))

-- --- XOR algebraic identities ---

theorem BitVec.xor_self (x : BitVec 32) : x ^^^ x = 0 := by
  bv_decide

theorem BitVec.xor_self64 (x : BitVec 64) : x ^^^ x = 0 := by
  bv_decide

theorem BitVec.xor_self8 (x : BitVec 8) : x ^^^ x = 0 := by
  bv_decide

theorem BitVec.xor_comm (x y : BitVec 32) : (x ^^^ y) = (y ^^^ x) := by
  bv_decide

theorem BitVec.xor_comm64 (x y : BitVec 64) : (x ^^^ y) = (y ^^^ x) := by
  bv_decide

theorem BitVec.xor_assoc (x y z : BitVec 32) : ((x ^^^ y) ^^^ z) = (x ^^^ (y ^^^ z)) := by
  bv_decide

theorem BitVec.xor_cancel_right (x y : BitVec 32) : ((x ^^^ y) ^^^ y) = x := by
  bv_decide

theorem BitVec.xor_cancel_right64 (x y : BitVec 64) : ((x ^^^ y) ^^^ y) = x := by
  bv_decide

theorem BitVec.xor_zero (x : BitVec 32) : (x ^^^ 0) = x := by
  bv_decide

theorem BitVec.zero_xor (x : BitVec 32) : ((0 : BitVec 32) ^^^ x) = x := by
  bv_decide

-- --- AND / OR lattice identities ---

theorem BitVec.and_comm (x y : BitVec 32) : (x &&& y) = (y &&& x) := by
  bv_decide

theorem BitVec.and_comm16 (x y : BitVec 16) : (x &&& y) = (y &&& x) := by
  bv_decide

theorem BitVec.and_comm64 (x y : BitVec 64) : (x &&& y) = (y &&& x) := by
  bv_decide

theorem BitVec.and_assoc (x y z : BitVec 32) : ((x &&& y) &&& z) = (x &&& (y &&& z)) := by
  bv_decide

theorem BitVec.and_self (x : BitVec 32) : (x &&& x) = x := by
  bv_decide

theorem BitVec.and_zero (x : BitVec 32) : (x &&& 0) = 0 := by
  bv_decide

theorem BitVec.and_le_left (x y : BitVec 32) : (x &&& y) ≤ x := by
  bv_decide

theorem BitVec.and_le_right (x y : BitVec 32) : (x &&& y) ≤ y := by
  bv_decide

theorem BitVec.and_le_left64 (x y : BitVec 64) : (x &&& y) ≤ x := by
  bv_decide

theorem BitVec.or_comm (x y : BitVec 32) : (x ||| y) = (y ||| x) := by
  bv_decide

theorem BitVec.or_comm64 (x y : BitVec 64) : (x ||| y) = (y ||| x) := by
  bv_decide

theorem BitVec.or_assoc (x y z : BitVec 32) : ((x ||| y) ||| z) = (x ||| (y ||| z)) := by
  bv_decide

theorem BitVec.or_self (x : BitVec 32) : (x ||| x) = x := by
  bv_decide

theorem BitVec.or_zero (x : BitVec 32) : (x ||| 0) = x := by
  bv_decide

theorem BitVec.le_or_left (x y : BitVec 32) : x ≤ (x ||| y) := by
  bv_decide

theorem BitVec.le_or_right (x y : BitVec 32) : y ≤ (x ||| y) := by
  bv_decide

theorem BitVec.and_or_absorb (x y : BitVec 32) : (x &&& (x ||| y)) = x := by
  bv_decide

theorem BitVec.or_and_absorb (x y : BitVec 32) : (x ||| (x &&& y)) = x := by
  bv_decide

-- --- Modular arithmetic & masking theorems ---

theorem BitVec.add_comm (x y : BitVec 32) : x + y = y + x := by
  bv_decide

theorem BitVec.add_comm64 (x y : BitVec 64) : x + y = y + x := by
  bv_decide

theorem BitVec.add_zero (x : BitVec 32) : x + 0 = x := by
  bv_decide

theorem BitVec.sub_self (x : BitVec 32) : x - x = 0 := by
  bv_decide

theorem BitVec.add_sub_cancel (x y : BitVec 32) : (x + y) - y = x := by
  ring

theorem BitVec.mask8_le (x : BitVec 64) : (x &&& 255) ≤ 255 := by
  bv_decide

theorem BitVec.mask8_idemp (x : BitVec 64) : ((x &&& 255) &&& 255) = (x &&& 255) := by
  bv_decide

theorem BitVec.mask16_le (x : BitVec 32) : (x &&& 65535) ≤ 65535 := by
  bv_decide
